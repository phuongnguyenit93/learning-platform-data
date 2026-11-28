# GraphQL field authorization: phân quyền đến từng trường dữ liệu

Minh được phép xem **tiêu đề và trạng thái** tài liệu `doc-A-42` của tenant A. Giao diện chỉ hiển thị hai trường này. Tuy nhiên, schema GraphQL còn có `body`, `owner.email`, `internalNotes`, `auditEvents` và `attachments.downloadUrl`. Nếu API chỉ xác thực tại `POST /graphql` hoặc chỉ kiểm quyền trên resolver `Query.document`, Minh có thể tự viết query xin các trường nhạy cảm mà giao diện không bao giờ hiển thị. **Đây là lỗi field-level authorization**, ngay cả khi việc truy cập object gốc là hợp lệ.

**GraphQL field authorization** là việc quyết định và thực thi **ai được đọc/ghi một trường cụ thể, của một resource cụ thể, trong ngữ cảnh cụ thể**. Kiểm tra này bổ sung chứ không thay thế object-level authorization, RBAC theo action, ABAC theo thuộc tính, quan hệ ACL/ReBAC, cách ly tenant và những nghĩa vụ như redact, MFA hay audit. Quyền đi tới một object **không mặc định** cấp quyền truy cập mọi field hoặc mọi nested object liên quan.

Bài thuộc chương **API authorization** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học áp dụng mô hình **subject – action – resource – context** và phân biệt authentication với quyết định cấp quyền; trọng tâm là thực thi ở server, policy được quản trị, audit có nguồn gốc và kiểm thử những đường truy vấn gây rò dữ liệu qua GraphQL.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **schema exposure**, **operation-level**, **object-level**, **field-level** và **mutation/input-field authorization** trong GraphQL.
- Xác định field nào là public, internal, PII, sensitive, computed, nested hoặc có side effect như `downloadUrl`.
- Thiết kế chính sách dựa trên subject, action, **object cha + field**, target object của nested resolver, tenant và context.
- Bảo vệ `Query`, `Mutation`, nested resolvers, connection edges/nodes, subscriptions, federated subgraphs và DataLoader.
- Hiểu tại sao **introspection disabled, ẩn nút UI, persisted query hoặc chỉ có @auth directive trong SDL** không tự bảo đảm quyền.
- Xử lý denied field qua `null`, GraphQL error, nullable/non-nullable schema và tránh rò thông tin qua lỗi, count hoặc partial response.
- Thực hành TypeScript resolver/PEP, permission catalog, query filtering và policy ví dụ; tránh tin role/tenant/owner từ client.
- Kiểm soát authorization cache, batching, alias/fragment, pagination, TOCTOU, quyền thay đổi trong subscription và những action nhạy cảm trên field.
- Thiết kế bộ kiểm thử âm tính để xác minh không có data/side effect vượt quyền trong toàn bộ response, bao gồm `extensions`, `errors` và downstream cache.

## 2. Vì sao GraphQL có rủi ro phân quyền riêng?

Một API REST có thể trả response được tác giả endpoint lựa chọn. GraphQL cho **người gọi chủ động chọn các trường từ schema**:

```graphql
query ReadDocument {
  document(id: "doc-A-42") {
    id
    title
    state
    body
    owner { id email }
    internalNotes
    attachments { id downloadUrl }
  }
}
```

Ngay cả khi frontend thông thường chỉ query `id/title/state`, người gọi có thể gửi query khác hoặc dùng alias, fragment và variables. Field nào có resolver hoặc giá trị default mà không được bảo vệ là một **đường phát dữ liệu độc lập**.

### Các tầng kiểm tra không được nhầm

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Caller là ai? | Token xác thực account Minh |
| **Operation / function** | Caller có được gọi operation này không? | `document:read`, `document:update` |
| **Object level** | Caller có được truy cập **D42** không? | ACL owner/viewer hoặc project membership |
| **Field level** | Caller có được thấy `D42.internalNotes` không? | Chỉ auditor/compliance |
| **Nested object** | Caller có được thấy `owner.email` không? | User profile privacy policy |
| **Field on input** | Caller có được sửa `ownerId` hoặc `classification` không? | Cần action riêng, không phải edit title |
| **Collection/filter** | Dòng/field/count nào được phép xuất hiện? | `documents` list, `totalCount`, facets |
| **Context** | Điều kiện nào đang áp dụng? | Tenant, MFA, legal hold, risk, policy revision |

**Kiểm `document:read` trên D42 chưa chứng minh quyền `user:read_email` trên chủ sở hữu hoặc `document:read_internal_notes`.** Cần xét permission tương ứng và dữ liệu target khi đi qua mỗi quan hệ.

## 3. Tình huống xuyên suốt: tài liệu đa tenant

Giả sử mô hình nghiệp vụ:

```text
tenant-A:
  Lan / tp-A-17:
    owner document doc-A-42
    project editor

  Minh / tp-A-24:
    được cấp quyền document:read D42
    không có quyền read_sensitive hoặc inspect_audit

  Hoa / tp-A-31:
    compliance auditor với scope phù hợp

document doc-A-42:
  tenant=A
  owner=tp-A-17
  state=DRAFT
  classification=INTERNAL
  title="Kế hoạch quý"
  body="..."
  internalNotes="..."
  auditEvents=[...]
  attachments=[...]
```

Policy minh họa:

- Minh được thấy `id`, `title`, `state`; `body` chỉ khi đáp ứng permission `document:read_body` và clearance.
- `internalNotes` chỉ cho compliance auditor phù hợp, không phải mọi owner hoặc viewer.
- `owner.id` có thể là metadata được phép, nhưng `owner.email` thuộc chính sách riêng cho thông tin người dùng.
- `auditEvents` chỉ cho `audit:read_document`, có thể chứa actor IDs nhạy cảm.
- `attachments.downloadUrl` là **hành động cấp quyền tải file**, yêu cầu `attachment:download` và TTL/scope của URL.
- Tài liệu tenant B không được xuất hiện trong dữ liệu trả về cho principal A chỉ vì ID/alias trùng.

### Điểm quan trọng về field động

`attachments.downloadUrl` có thể không có cột DB cùng tên; resolver gọi storage service để **phát signed URL**. Việc field được tính toán không làm nó ít cần authorization hơn. Một computed field có thể bộc lộ dữ liệu hoặc tạo capability sử dụng tiếp.

## 4. Schema GraphQL minh họa

```graphql
type Query {
  document(id: ID!): Document
  documents(
    projectId: ID
    first: Int = 20
    after: String
  ): DocumentConnection!
}

type Mutation {
  updateDocument(id: ID!, input: UpdateDocumentInput!): Document!
  transferDocumentOwner(id: ID!, newOwnerId: ID!): Document!
}

type Document {
  id: ID!
  title: String!
  state: String!
  body: String
  owner: User!
  internalNotes: String
  attachments: [Attachment!]!
  auditEvents: [AuditEvent!]!
}

type User {
  id: ID!
  displayName: String!
  email: String
}

type Attachment {
  id: ID!
  filename: String!
  downloadUrl: String
}

type AuditEvent {
  id: ID!
  actorId: ID!
  action: String!
}

type DocumentConnection {
  edges: [DocumentEdge!]!
  pageInfo: PageInfo!
  totalCount: Int
}

type DocumentEdge {
  cursor: String!
  node: Document!
}

type PageInfo {
  hasNextPage: Boolean!
  endCursor: String
}

input UpdateDocumentInput {
  title: String
  body: String
}
```

Đây là **schema minh họa**, chưa có scalar `DateTime`, pagination validation, ownership restrictions, subscription types hoặc các quy ước framework. Việc trường `internalNotes` là `String` nullable **không tự cài phân quyền**; resolver/serialization/PEP phải quyết định có phát giá trị hay không.

### Schema có chứa field nghĩa là public?

**Không.** GraphQL schema mô tả type và cách query, không thay thế permission system. Ngay cả khi introspection bị tắt, người gọi có thể biết tên field từ client bundle, tài liệu, lỗi hoặc đoán; không xem sự bí mật của schema là biên bảo mật.

## 5. Field authorization nhìn theo subject – action – resource – context

Một policy request cho `Document.internalNotes` nên có:

```json
{
  "subject": {
    "actorAccountId": "account-minh",
    "tenantPrincipalId": "tp-A-24",
    "tenantId": "tenant-A",
    "activeRoles": ["viewer"]
  },
  "action": "document:read_internal_notes",
  "resource": {
    "type": "document",
    "id": "doc-A-42",
    "tenantId": "tenant-A",
    "ownerPrincipalId": "tp-A-17",
    "classification": "INTERNAL",
    "state": "DRAFT"
  },
  "context": {
    "graphqlField": "Document.internalNotes",
    "operationName": "ReadDocument",
    "requestId": "req-502",
    "policyVersion": "graphql-field-v3"
  }
}
```

**JSON là policy contract nội bộ minh họa**, không phải định dạng bắt buộc của AuthZEN, OPA hay mọi PDP. Context field path hữu ích cho audit, nhưng **không được dùng đường alias do client chọn như nguồn quyền chính**. Action `document:read_internal_notes` phải được map theo **schema coordinate/semantic field** đáng tin.

### Công thức tư duy

```text
CanResolveField(subject, field, parentObject, context) =
  Authenticated(subject)
  AND ActiveTenantMembership(subject, parentObject.tenant)
  AND HasActionPermission(subject, SemanticFieldAction(field))
  AND ObjectPolicyAllows(subject, parentObject)
  AND FieldPolicyAllows(subject, parentObject, field)
  AND ClassificationAndContextAllowed(subject, parentObject, context)
  AND NoApplicableDeny
  AND RequiredObligationsCanBeEnforced
```

Pseudocode này không phải policy engine cụ thể. Một field public có thể có policy khác; field nested có thể cần **thêm** phép kiểm object target. Với explicit deny hoặc policy-combining algorithms, phải theo semantics engine thực tế, không suy mặc định từ Boolean `OR`.

## 6. Đầu vào đáng tin và không đáng tin

| Dữ liệu | Nguồn cần dùng | Không được tin mặc định |
| --- | --- | --- |
| Authenticated actor | Token/session đã verify | `actorId` trong variables |
| Tenant principal/role | Identity/membership service | Header `X-Role=admin` |
| Effective tenant | Trusted tenant resolution | `tenantId` từ body không kiểm |
| Document owner/classification | Canonical DB/PIP | `ownerId` của client |
| Field policy | PAP/PDP đã quản trị | `canReadSensitive=true` |
| Field coordinate | Schema execution resolver metadata | Alias do client tự đặt |
| Resource ID | Canonical loader gắn tenant | ID trong query trước lookup |
| Impersonation/delegation | Session/grant store có quyền | `onBehalfOf` không xác minh |
| Request context | Server-verified MFA/risk/time | Query argument `isMfa=true` |

### Aliases không biến field thành field khác

```graphql
query Trick {
  harmless: document(id: "doc-A-42") {
    publicInfo: title
    technicalData: internalNotes
  }
}
```

`technicalData` là **response key alias**, không đổi `GraphQL field name = internalNotes`. PEP phải check theo field đã được schema resolve, không theo alias string.

## 7. Field của object gốc và field của object liên quan

GraphQL dễ tạo cảm giác “đã check parent rồi thì mọi child an toàn”:

```graphql
query {
  document(id: "doc-A-42") {
    title
    owner {
      id
      email
      securitySettings {
        recoveryEmail
      }
    }
  }
}
```

Ở `Document.owner`, server xác định đối tượng liên quan `User` theo foreign key đáng tin. Ở `User.email` hoặc `User.securitySettings.recoveryEmail`, phải kiểm **quyền đối với dữ liệu user đó** theo tenant và privacy policy; quyền đọc document không tự mở toàn bộ hồ sơ owner.

### Parent field và child field có hai lớp quyền

```text
Document.owner:
  check document:see_owner_relation on D42
  resolve canonical owner principal

User.email:
  check user:read_email on owner principal
  apply privacy/tenant contextual rules

User.securitySettings.recoveryEmail:
  sensitive field; default deny except explicit privileged action
```

Chỉ check `User.email` theo type và role `support_agent` mà không xét **user ID và tenant** cũng nguy hiểm: một support agent tenant A có thể xem email user tenant B.

## 8. Field resolver là điểm thực thi, default resolver cũng cần xem xét

Trong nhiều GraphQL server, nếu type field không có resolver riêng, **default resolver** lấy property tương ứng từ object cha. Nếu repository vô tình trả:

```ts
const doc = {
  id: "doc-A-42",
  title: "Kế hoạch quý",
  internalNotes: "Ghi chú pháp chế mật"
};
```

và schema expose `internalNotes` mà không có policy middleware ở execution, default resolver có thể trả chuỗi bí mật ngay khi query xin field đó.

### Ba chiến lược

| Chiến lược | Điểm mạnh | Nguy cơ |
| --- | --- | --- |
| **Field resolver explicit** | Rõ action/resource/ctx cho field nhạy cảm | Dễ quên field mới |
| **Schema directive + runtime wrapper** | Có thể cấu hình policy theo coordinate | Directive SDL không tự enforce; wiring sai là bypass |
| **Typed authorized projection** | Chỉ fetch field được phép từ repository | Projection vẫn cần PEP và đúng policy trong nested resolver |

Một ứng dụng có thể kết hợp: **deny-by-default khi thêm sensitive field**, policy wrappers cho field và data-layer projection nhằm giảm cơ hội lộ data.

### Property không có resolver riêng cũng phải được bảo vệ

Nếu `Document.internalNotes` chỉ là property mà không có resolver explicit, kiểm bằng middleware field-level **phải bao phủ cả default field resolver**. Codegen schema hoặc decorator chỉ bảo vệ custom resolvers sẽ để hở field sử dụng resolver mặc định.

## 9. Operation permission khác field permission

Ví dụ actor Minh có `document:read`:

| Field / action | Permission giả định | Minh |
| --- | --- | --- |
| `Query.document` | `document:read` trên D42 | Có |
| `Document.title` | `document:read_metadata` | Có |
| `Document.body` | `document:read_body` | Có thể không |
| `Document.internalNotes` | `document:read_internal_notes` | Không |
| `Document.auditEvents` | `audit:read_document` | Không |
| `User.email` | `user:read_email` trên target | Tùy policy |
| `Attachment.downloadUrl` | `attachment:download` trên attachment | Không mặc định |
| `Mutation.updateDocument` | `document:update` + field update policy | Tùy action/field |

Permission catalog không cần tạo một role tên riêng cho **mọi** field nếu nhóm trường có cùng policy; có thể dùng action semantic `document:read_sensitive` cho một số field. Tuy nhiên, các trường có tác động khác nhau như `downloadUrl`, `auditEvents` và `owner.email` không nên mặc định chia sẻ một cờ `isDocumentViewer`.

## 10. Chặn field trước khi lấy dữ liệu nhạy cảm

Không lý tưởng:

```ts
async function internalNotes(parent, _args, ctx) {
  const sensitive = await db.documents.readInternalNotes(parent.id);
  if (!ctx.user.roles.includes("auditor")) return null;
  return sensitive;
}
```

Tuy response có thể `null`, dữ liệu nhạy cảm đã bị lấy vào runtime trước khi quyền được xác định. Dữ liệu có thể lộ qua debug tracing, exceptions, logging hoặc side effect của một service downstream. Tốt hơn:

```text
Verify trusted principal/tenant
  -> load minimal canonical policy attributes
  -> authorize field action + resource + context
  -> fetch authorized sensitive value
  -> redact/format/return with obligations
```

### Cần metadata để check thì sao?

Để đánh giá quyền field, server có thể cần **metadata nội bộ** (owner ID, classification, tenant) mà caller không được xem. Lấy những thuộc tính này trong protected server-side PIP/DB path là hợp lệ để đánh giá policy; **không serialize chúng về client** nếu không đủ quyền. Nguyên tắc là tránh lấy hoặc phát **nội dung nhạy cảm không cần thiết** trước Permit.

## 11. TypeScript: resolver field kiểm trên object hiện hành

Ví dụ với một GraphQL server TypeScript (interface minh họa):

```ts
type TrustedContext = Readonly<{
  actor: { accountId: string };
  tenantPrincipal: {
    id: string;
    tenantId: string;
    entitlementVersion: number;
  };
  requestId: string;
  authorization: AuthorizationService;
  documents: DocumentRepository;
}>;

type DocumentParent = Readonly<{
  id: string;
  tenantId: string;
  version: number;
}>;

const resolvers = {
  Document: {
    internalNotes: async (
      parent: DocumentParent,
      _args: unknown,
      ctx: TrustedContext
    ): Promise<string | null> => {
      const document = await ctx.documents.loadPolicyAttributes({
        tenantId: ctx.tenantPrincipal.tenantId,
        documentId: parent.id
      });
      if (!document ||
          document.tenantId !== ctx.tenantPrincipal.tenantId) {
        throw new ForbiddenError();
      }

      const raw: unknown = await ctx.authorization.evaluate({
        subject: {
          accountId: ctx.actor.accountId,
          principalId: ctx.tenantPrincipal.id,
          tenantId: ctx.tenantPrincipal.tenantId
        },
        action: "document:read_internal_notes",
        resource: {
          type: "document",
          id: document.id,
          tenantId: document.tenantId,
          ownerPrincipalId: document.ownerPrincipalId,
          classification: document.classification,
          state: document.state,
          version: document.version
        },
        context: { requestId: ctx.requestId }
      });
      const decision = parseValidatedDecision(raw);
      if (decision.effect !== "PERMIT") {
        // Chọn error/null theo contract, tránh lộ lý do nhạy cảm.
        return null;
      }

      await enforceMandatoryReadObligations(decision);
      return ctx.documents.readInternalNotesAuthorized({
        tenantId: document.tenantId,
        documentId: document.id,
        expectedVersion: document.version,
        securityDecision: decision
      });
    }
  }
};
```

Đây là **pseudocode không dùng trực tiếp trong production**: các interfaces, PDP adapter, repository, error mapper và nghĩa vụ audit phải được triển khai. `readInternalNotesAuthorized` phải kiểm tenant, action scope và freshness theo policy; **chỉ nhận tham số `securityDecision` chưa tự chứng minh dữ liệu còn hợp lệ**. Nếu đọc nhạy cảm có revocation consistency nghiêm ngặt, phải thiết kế recheck/version fencing trước khi phát dữ liệu.

### Đừng tin `parent` hoàn toàn

`parent.id` có thể đến từ resolver cha, cache hoặc object do service khác trả. Nó là locator, **không phải bằng chứng object authorization**. Cần resolve canonical tenant/resource và tránh ghép `parent.tenantId` từ dữ liệu client cho phép đọc nhầm tenant.

## 12. Directive trong SDL: mô tả policy không có nghĩa đã thực thi

GraphQL SDL có thể dùng custom directive để khai báo yêu cầu:

```graphql
directive @requiresPermission(
  action: String!
) on FIELD_DEFINITION

type Document {
  id: ID!
  title: String! @requiresPermission(action: "document:read_metadata")
  body: String @requiresPermission(action: "document:read_body")
  internalNotes: String
    @requiresPermission(action: "document:read_internal_notes")
  auditEvents: [AuditEvent!]!
    @requiresPermission(action: "audit:read_document")
}
```

**Directive definition trong schema chỉ là metadata** cho tới khi runtime hoặc công cụ build có logic đọc directive và **wrap/replace field resolvers**, kiểm context và resource policy. Đừng giả định framework tự hiểu tên `@requiresPermission`.

### Wrapper cần làm được những gì?

Một schema transformer/middleware nên:

1. Xác định field coordinate có annotation (`Document.internalNotes`), action mapping trong catalog.
2. Áp dụng cho **cả custom resolver và default resolver**.
3. Nhận trusted context từ server, không lấy user/roles từ GraphQL arguments.
4. Resolve resource/tenant/owner/classification từ nguồn có thẩm quyền.
5. Gọi PDP hoặc authorization service, xử lý Deny/NotApplicable/Indeterminate/timeout.
6. Enforce nghĩa vụ audit, redaction, step-up và giới hạn context trước giá trị được phát.
7. Không fetch/serialize sensitive property trước khi quyền được xác nhận khi điều đó gây exposure.
8. Ghi audit theo field/action/resource và xử lý lỗi GraphQL đúng contract.
9. Có regression tests để **field được thêm mới không bỏ qua yêu cầu policy**.

### Ví dụ wrapper tối giản

```ts
function protectFieldResolver(
  originalResolve: GraphQLFieldResolver<unknown, TrustedContext>,
  policy: FieldPolicyDefinition
) {
  return async (source, args, context, info) => {
    const canonicalResource = await policy.resolveResource({
      source, args, context, info
    });
    if (!canonicalResource) throw new ForbiddenError();

    const decision = await context.authorization.authorizeField({
      action: policy.action,
      resource: canonicalResource,
      subject: context.tenantPrincipal,
      fieldCoordinate: policy.fieldCoordinate
    });
    if (!isValidatedPermit(decision)) {
      return handleDeniedField(info, policy);
    }
    await enforceRequiredObligations(decision.obligations);
    return originalResolve(source, args, context, info);
  };
}
```

**Pseudocode:** các type/helper chỉ biểu thị contract, không là plugin GraphQL hoạt động ngay. `originalResolve` có thể là default field resolver hoặc resolver custom; `resolveResource` phải không tin unverified parent/args. Nếu `handleDeniedField` trả `null` cho field `String!`, non-null propagation sẽ áp dụng theo GraphQL spec; phải thiết kế response policy thích hợp.

### Chỉ annotation những field nhạy cảm có đủ không?

Nếu developer thêm `Document.bankAccountNumber` rồi quên directive, field có thể bị lộ. Một mô hình “secure-by-default” có thể yêu cầu **mỗi field của type nhạy cảm có classification/permission mapping**, hoặc runtime mặc định deny cho field chưa khai báo. Tùy hệ thống, fields `id`, `__typename` hay public metadata được map explicit public; không cần gọi PDP cho mọi scalar vô hại nhưng vẫn phải thiết kế kiểm tra có ý thức.

## 13. Đặt chính sách ở schema, domain hay database?

| Lớp | Việc nên làm | Giới hạn |
| --- | --- | --- |
| **Schema directive / resolver wrapper** | Khai báo field semantics, kiểm trước trả từng field | Có thể bypass qua REST, worker, raw repository |
| **GraphQL operation resolver** | Check action trên Query/Mutation, resolve canonical object | Nested field cần policy riêng |
| **Domain authorization service** | Tập trung subject/action/resource/context, shared với REST/RPC | Cần PEP ở caller và consistent metadata |
| **Repository/query projection** | Chỉ lấy authorized columns/rows; tenant-scoped SQL | Không tự biết mọi business SoD/ABAC |
| **DB RLS/column privileges** | Defense in depth nếu raw SQL bỏ tenant/row restriction | Không thay GraphQL field policy/obligations |
| **PDP/PIP/PAP** | Policy nhất quán, thuộc tính đáng tin, versioning/review | Cần enforcement đúng ở mọi đường |

**Kiến trúc kết hợp** thường tốt hơn việc chuyển toàn bộ security vào một trong hai cực “resolver tự kiểm tất cả” hoặc “database tự lo tất cả”. Ví dụ `User.email` có thể được bảo vệ bằng field policy tại resolver/domain; data layer chỉ select column sau Permit. GraphQL không phải entry point duy nhất của dữ liệu đó nên business invariant cần được chia sẻ với REST/worker.

### Tránh double-authorization mâu thuẫn

Nếu Query.document cho Permit nhờ ACL, còn nested Document.body cho Deny nhờ classification, **đó có thể là thiết kế đúng**. Nhưng nếu GraphQL wrapper dùng chính sách cũ và domain dùng policy mới, hệ thống có thể từ chối sai/cho phép sai theo đường khác. Cần quản lý policy versions, decision semantics và test parity theo cùng action.

## 14. DataLoader: ngăn cache phát dữ liệu cho nhầm người

DataLoader giúp batch request `owner` hoặc `document` và cache kết quả theo key. Nếu cache đặt **global theo toàn process**:

```ts
// SAI: loader global dùng chung mọi request/tenant/actor.
const userLoader = new DataLoader(async (ids) => {
  return db.users.findByIds(ids);
});
```

thì một request của admin tải user profile có email đầy đủ có thể được cache và tái sử dụng cho viewer. Tương tự, key chỉ là `documentId` có thể va chạm giữa tenant A và tenant B nếu dùng ID cục bộ.

### Cách thiết kế

- Tạo loader **request-scoped** gắn trusted tenant principal và authorization context.
- Batch keys phải có đủ **tenant/resource identifier** theo canonical identity.
- Không cache **projection nhạy cảm** chung cho hai scope field permission khác nhau.
- Nếu cần shared cache, partition theo principal/tenant/action/field policy + resource/entitlement/policy version, hoặc cache chỉ metadata an toàn rồi authorize tại read.
- Preserve order và mapping của batch results; không trả row của user B cho key A khi query trả rows không theo thứ tự.
- Khi role/ACL/classification đổi, cached decisions/data phải có invalidation/freshness theo SLA.
- Không coi DataLoader là authorization middleware; batch function cũng phải tenant/row-filter đúng.

### Pseudocode loader theo request

```ts
function createDocumentLoaders(ctx: TrustedContext) {
  const tenantId = ctx.tenantPrincipal.tenantId;

  return {
    policyAttributes: new DataLoader<string, DocumentPolicyAttrs | null>(
      async (ids) => {
        const rows = await db.documents.loadPolicyAttributesByIds({
          tenantId,
          documentIds: [...ids]
        });
        const byId = new Map(rows.map(row => [row.id, row]));
        return ids.map(id => byId.get(id) ?? null);
      }
    ),
    // Sensitive projection chỉ tạo khi caller đã có quyền tương ứng.
    body: new DataLoader<string, string | null>(
      async (ids) => {
        return secureProjectionService.loadBodiesAuthorized({
          ctx, tenantId, documentIds: [...ids]
        });
      }
    )
  };
}
```

Đây là **mẫu thiết kế**, chưa chứng minh `loadBodiesAuthorized` kiểm từng object và field đúng; hàm đó **phải** enforce authorization cho từng key. Nếu caller có quyền D42 nhưng không có D43, kết quả batch không thể trả body D43 chỉ vì chúng cùng tenant.

### Phân biệt cache dữ liệu và cache decision

Cache `owner.email` theo user ID của một admin khác với cache `CanReadEmail(actor,user)`. Nếu dùng cache dữ liệu, field resolver vẫn cần check quyền phù hợp mỗi lần trước khi phát. Nếu dùng cache decision, cần scope theo action/object/context/versions. Lỗi thường xuất hiện khi developer nhầm “dữ liệu đã được load” thành “dữ liệu đã được authorize”.

## 15. Null, GraphQL error và non-null propagation

Trong GraphQL, một field nullable như `internalNotes: String` có thể trả `null` khi không có dữ liệu **hoặc** khi policy chọn che field đó. Nhưng điều này cần được xác định trong API contract:

```json
{
  "data": {
    "document": {
      "title": "Kế hoạch quý",
      "internalNotes": null
    }
  }
}
```

Nếu resolver **throw** lỗi authorization, GraphQL có thể trả `errors` kèm `path` và đặt field thành `null`. Lỗi phải được sanitize; không đưa policy internals, IDs chưa được phép, role names bí mật hoặc PII vào `message`/`extensions`.

### Non-null bubbling

Nếu field được khai `internalNotes: String!` nhưng resolver từ chối bằng `null` hoặc throw, GraphQL phải tuân theo cơ chế **non-null propagation**: parent nullable gần nhất trở thành `null`, có thể khiến cả object, element trong list hoặc `data` bị null tùy cấu trúc type. Không nên khai mọi sensitive field `!` rồi nghĩ “không có quyền thì trả null” mà không ảnh hưởng response.

| SDL | Denied field dự kiến | Hệ quả cần xét |
| --- | --- | --- |
| `internalNotes: String` | `null` hoặc field error | Parent có thể vẫn tồn tại |
| `internalNotes: String!` | Không được tạo null hợp lệ | Propagate lỗi tới parent nullable |
| `owner: User!` + `User.email: String` | Có thể null email | Owner object còn có thể hợp lệ |
| `edges: [Edge!]!` với `node: Document!` | Nếu node bị deny bằng null | Có thể propagate, làm hỏng cả list/connection |

**Không có một cách xử lý duy nhất** cho mọi sản phẩm. Trường có thể nullable, trả opaque/redacted object, chỉ expose dưới một Query/action riêng, hoặc lỗi toàn operation cho field tối nhạy cảm. Cần tránh rò tồn tại/dữ liệu qua sự khác biệt message và đảm bảo client hiểu semantics.

### Error vs silent null

- **Silent null:** đơn giản cho optional field, nhưng có thể khó phân biệt “thiếu dữ liệu” với “không đủ quyền”.
- **GraphQL error có mã công khai:** giúp client biết `FORBIDDEN_FIELD`, nhưng có thể tiết lộ rằng field/resource có dữ liệu hoặc tồn tại.
- **Fail whole operation:** phù hợp một số thao tác nhạy cảm hoặc khi nghĩa vụ audit không thể thỏa; có thể ảnh hưởng availability.

Chọn theo **data classification, privacy contract và product UX**, không làm bất nhất giữa REST/GraphQL mà gây bypass. Error diagnostics chi tiết nên nằm ở audit/tracing có quyền, không đưa cho caller không đủ scope.

## 16. Authorization phải kiểm đúng field selection được thực thi

Người gọi có thể dùng fragment:

```graphql
fragment Sensitive on Document {
  internalNotes
  attachments { downloadUrl }
}

query View($includeSecrets: Boolean!) {
  document(id: "doc-A-42") {
    title
    ...Sensitive @include(if: $includeSecrets)
  }
}
```

Hoặc aliases:

```graphql
query {
  a: document(id: "doc-A-42") { internalNotes }
  b: document(id: "doc-A-43") { internalNotes }
}
```

GraphQL execution có thể resolve cùng field nhiều lần trên **những parent objects khác nhau**. Không được chỉ đánh giá `Document.internalNotes` một lần với D42 rồi tái sử dụng Permit cho D43. Ngay cả khi hai aliases dùng cùng field coordinate, **resource ID và context khác nhau**.

### Tại sao parse AST chưa đủ?

Một gateway có thể phân tích query AST để **phát hiện field nhạy cảm trước execution**, giới hạn complexity hoặc reject operation không hợp lệ. Nhưng AST **không luôn biết** từng row/object sẽ được resolver trả (ví dụ list, search, union/interface). Runtime resolver/domain **vẫn phải kiểm trên canonical resource thực**.

### Directive `@skip`/`@include` không phải cơ chế bảo mật

Nếu client truyền `includeSecrets=false`, field không cần resolve; khi `true`, cần check policy. Không coi các directive điều kiện do client cung cấp như permission. Một field nhạy cảm bị bỏ qua lần trước không chứng minh caller có quyền khi lần sau yêu cầu nó.

## 17. Union, interface và runtime type

Một query có thể dùng inline fragments theo type:

```graphql
query {
  search(term: "quý") {
    __typename
    ... on Document {
      title
      internalNotes
    }
    ... on User {
      displayName
      email
    }
  }
}
```

Nếu `search` trả union `Document | User`, mỗi concrete type có **field action và object policy riêng**. Không được kiểm một permission chung `search:read` rồi cho đọc `User.email` hoặc `Document.internalNotes` chỉ vì fragment hợp lệ theo schema.

### Interface resolver và abstract type

Khi một field được khai trên interface và thực thi ở concrete type, policy cần có **quy tắc inheritance/override rõ**: một `Node.id` có thể được xem theo policy của từng resource type; một generic `Node.owner` không mặc nhiên giống nhau cho Document/Invoice/Secret. Một schema wrapper chỉ áp directive lên interface mà không áp đúng concrete field resolver có thể bỏ sót enforcement.

### `__typename` và metadata

`__typename` được cung cấp bởi GraphQL execution và có thể giúp suy loại object. Đây không phải kênh trả nội dung bí mật, nhưng nếu chính **sự tồn tại hoặc loại** của resource cần được giấu, parent resolver/collection phải lọc object trước khi đưa nó vào schema. Không thể trả object private rồi mong field policy che được hoàn toàn existence leak.

## 18. Lists và connections: lọc tập được phép trước pagination

GraphQL connection thường có:

```graphql
query Documents($first: Int!, $after: String) {
  documents(first: $first, after: $after) {
    totalCount
    edges {
      cursor
      node {
        id
        title
        internalNotes
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
```

Không an toàn:

```ts
// SAI: lấy 20 docs toàn tenant rồi lọc quyền ở Node resolver.
const page = await db.documents.findMany({
  tenantId, limit: 20
});
return {
  edges: page.map(x => ({
    cursor: encodeCursor(x),
    node: canRead(x) ? x : null
  })),
  totalCount: await db.documents.count({ tenantId })
};
```

Lỗi có thể gồm: trả `null` cho Node vốn `Document!`, `totalCount` lộ số lượng object ngoài quyền, pageInfo/cursor gợi lộ vị trí dữ liệu private, trang rỗng giả dù còn object hợp lệ, và tính toán facets từ dữ liệu chưa được authorize.

### Trình tự đúng về nguyên tắc

```text
Verified principal + effective tenant
  -> authorized object predicate (tenant/ACL/ownership/ABAC)
  -> business filters
  -> ORDER BY + cursor/pagination trên authorized set
  -> count/facet/pageInfo từ authorized set
  -> per-field projection authorization
  -> GraphQL serialization
```

Nếu `Document.internalNotes` bị Deny nhưng `Document.title` được Permit, policy field có thể trả null/redact **sau khi object đã được đưa vào authorized set**. Nếu cả object không được đọc, phải loại khỏi set hoặc từ chối toàn operation theo contract, không trả object placeholder hé lộ ID.

### Cursor và pagination

Cursor nên được ràng buộc với sort/scope/tenant/filter/authorization snapshot khi cần, có integrity/opaque encoding phù hợp; không dùng cursor của tenant A để lướt qua B. `hasNextPage` và `totalCount` phải có semantics trên **authorized set**, hoặc được làm mờ/tắt bằng policy khi đếm có thể tiết lộ thông tin.

## 19. SQL minh họa: object filtering và field projection

Ví dụ query PostgreSQL trả **chỉ metadata** cho principal hiện tại, không fetch `internal_notes`:

```sql
SELECT d.id, d.title, d.state, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.project_id = :verified_project_scope
  AND d.classification_rank <= :verified_clearance
  AND (
    d.owner_principal_id = :verified_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :verified_principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
    )
  )
ORDER BY d.id
LIMIT :validated_page_size;
```

Đây là **thành phần minh họa**, không phải policy đầy đủ: phải xét principal active, permission `document:list`, explicit deny, group grants, expiry, policy context, search filters và semantics cursor. Bảng `document_acl` là ví dụ.

Resolver `internalNotes` dùng query riêng **sau khi Permit**:

```sql
SELECT d.internal_notes
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.version = :expected_resource_version;
```

Không được hiểu `SELECT` thứ hai tự authorize field: PEP/PDP phải xác thực grant `document:read_internal_notes` trước, có consistency check thích hợp. Với trường cực nhạy cảm, có thể chọn DB view/stored function/column privilege cùng repository guard, defense in depth để giảm rủi ro raw query.

## 20. Mutation: phân quyền từng input field, không chỉ output field

GraphQL field authorization không chỉ là quyền đọc:

```graphql
mutation {
  updateDocument(
    id: "doc-A-42",
    input: {
      title: "Kế hoạch mới",
      body: "Nội dung",
      ownerPrincipalId: "tp-A-attacker",
      classification: "PUBLIC"
    }
  ) {
    id
    title
  }
}
```

Nếu schema `UpdateDocumentInput` cho phép `ownerPrincipalId` hay `classification`, controller/domain **không được** nghĩ ai có `document:update` đều được thay hai trường đó. Từng field nhạy cảm có action riêng như `document:transfer_ownership` hoặc `document:change_classification`, với validation và workflow/approval.

### Input schema không thể thay authorization

Việc bỏ field nhạy cảm khỏi input `UpdateDocumentInput` là **biện pháp giảm bề mặt tấn công** tốt: caller không thể truyền field đó qua mutation thường. Nhưng nếu có mutation khác như `transferDocumentOwner`, nó vẫn phải kiểm action, actor, target owner active, tenant, SoD và object state.

| Mutation/input | Permission | Ràng buộc |
| --- | --- | --- |
| `updateDocument.title` | `document:update_title` hoặc update content | Owner/editor, DRAFT |
| `updateDocument.body` | `document:update_body` | Classification/clearance/state |
| `transferDocumentOwner.newOwnerId` | `document:transfer_ownership` | Target cùng tenant, version, approval |
| `changeDocumentClassification.level` | `document:reclassify` | Policy và clearance |
| `createShareGrant.targetId` | `document:share` | Grantable scope/recipient |
| `updateProfile.mfaEnabled` | `identity:change_security_settings` | Step-up và actor identity |

**Không trả về một field bị cấm chỉ vì mutation vừa ghi thành công.** Output selection của mutation phải được authorize như Query; actor có thể được phép chỉnh một trạng thái nhưng không được xem trường nhạy cảm khác trong response.

## 21. TypeScript: cập nhật field bằng allowlist và action riêng

```ts
type UpdateDocumentInput = Readonly<{
  title?: string;
  body?: string;
}>;

async function updateDocumentMutation(
  _parent: unknown,
  args: { id: string; input: UpdateDocumentInput },
  ctx: TrustedContext
) {
  const input = validateAllowedEditableFields(args.input);
  const doc = await ctx.documents.loadPolicyAttributes({
    tenantId: ctx.tenantPrincipal.tenantId,
    documentId: args.id
  });
  if (!doc) throw new NotFoundError();

  if (input.title !== undefined) {
    await ctx.authorization.requirePermit({
      subject: ctx.tenantPrincipal,
      action: "document:update_title",
      resource: doc
    });
  }
  if (input.body !== undefined) {
    await ctx.authorization.requirePermit({
      subject: ctx.tenantPrincipal,
      action: "document:update_body",
      resource: doc
    });
  }

  return ctx.documents.updateAllowedFieldsIfAuthorized({
    tenantId: ctx.tenantPrincipal.tenantId,
    documentId: doc.id,
    expectedVersion: doc.version,
    verifiedActorAccountId: ctx.actor.accountId,
    allowedFields: input
  });
}
```

**Pseudocode:** `validateAllowedEditableFields` phải reject/ignore mọi extra field theo contract, chống mass assignment; `updateAllowedFieldsIfAuthorized` phải **thực sự bảo vệ state/tenant/permission/version ở commit**, không chỉ nhận tên hàm “Authorized”. Nếu payload rỗng, cần xử lý cụ thể (no-op hay reject); nếu cả title/body cần hai action, chỉ Permit một action **không** đủ. Mọi field nhạy cảm do nested input chứa cũng cần validation.

### Race: policy đúng lúc check nhưng không đúng lúc commit

Nếu document chuyển từ `DRAFT` sang `PUBLISHED` hoặc editor bị revoke sau PDP Permit nhưng trước DB commit, phải revalidate/version-fence theo consistency contract. Ví dụ guarded update:

```sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND state = 'DRAFT'
  AND version = :expected_version
RETURNING id, version;
```

Câu SQL trên **chưa tự kiểm role/ACL/field permission** trong store khác; các điều kiện đó phải được bảo vệ bằng transaction/lock/revision/stronger check phù hợp. Không retry bằng cách bỏ `WHERE state/version`.

## 22. Query.document, node(id) và truy cập theo global ID

Một số GraphQL API triển khai interface `Node`:

```graphql
interface Node { id: ID! }

type Query {
  node(id: ID!): Node
}
```

Nếu `node(id)` giải mã một global ID rồi trả object bất kể type/tenant/owner, nó có thể trở thành **đường BOLA/IDOR khác** dù `Query.document` đã được bảo vệ.

```graphql
query Bypass {
  node(id: "opaque-D42") {
    __typename
    ... on Document {
      internalNotes
    }
  }
}
```

**Opaque ID không phải quyền**: base64/UUID/ULID khó đoán không thay action/object checks. `Query.node` phải resolve canonical object, tenant và policy theo concrete resource type; field-level resolver vẫn kiểm `internalNotes`. Tương tự cho `nodes(ids: [...])`, Relay-style connections, `_entities` trong federation và bất kỳ batch lookup theo ID nào.

### ID có tenant encoded vẫn phải verify

Một ID như `tenantA:document:D42` có thể chứa tenant, nhưng caller có thể giả/copy nó. Không lấy tenant trong ID client làm nguồn authoritative nếu chưa kiểm resource tenant trong DB/PIP. **Global ID chỉ là locator**, không phải proof of entitlement.

## 23. Subscriptions: quyền không đứng yên sau khi kết nối

Subscription có thể phát nhiều event qua WebSocket hoặc transport khác:

```graphql
subscription {
  documentUpdated(projectId: "project-A1") {
    id
    title
    internalNotes
    owner { email }
  }
}
```

Một user có thể hợp lệ khi subscribe ở `t1` nhưng bị thu hồi quyền tại `t2`; event mới đến ở `t3`. Nếu server chỉ xác thực lúc WebSocket handshake và chỉ kiểm `project:subscribe` một lần, dữ liệu nhạy cảm tiếp tục bị phát.

### Kiểm ở ba điểm

1. **Connection/handshake:** xác thực session/token và nguồn caller.
2. **Subscription registration:** kiểm action subscribe và scope project/tenant, loại event, fields được yêu cầu.
3. **Mỗi lần emit payload có bảo vệ:** kiểm actor/principal, field/object policy và freshness theo revocation contract; không broadcast object nhạy cảm rồi để client tự lọc.

Không nhất thiết gọi PDP cho mọi scalar event nếu architecture có **scope-bound authorization snapshot + revision/invalidation** chứng minh freshness. Nhưng phải có cơ chế khi role/ACL/tenant/classification đổi.

### Subscription filter theo object, không chỉ topic

`topic=tenant-A/project-A1` có thể chứa D42 public và D99 private. Subscription quyền `project:subscribe` không làm người nghe có `document:read` với **mọi** document trong project. Khi event đến, phải kiểm ACL/owner/classification của resource và field projection đúng principal.

### Replay/reconnect

Một cursor/event ID của subscription trước không tự cấp quyền replay sau khi role bị revoke. Khi reconnect, server reauthenticate/re-evaluate scope; khi replay lịch sử, kiểm quyền từng event/object theo policy và thời điểm được định nghĩa, không dùng snapshot cho toàn bộ history mà không có giới hạn.

## 24. GraphQL Federation: gateway không phải điểm kiểm duy nhất

Trong federated GraphQL, query có thể đi qua gateway/router rồi tới nhiều subgraphs:

```mermaid
flowchart TD
  C["GraphQL client"] --> G["Gateway / router"]
  G --> D["Documents subgraph"]
  G --> U["Users subgraph"]
  G --> A["Audit subgraph"]
  D --> DP["Document authz / PIP"]
  U --> UP["User email field authz"]
  A --> AP["Audit field authz"]
```

Gateway có thể validate token, limit query complexity và kiểm một số operation, nhưng subgraph `Users` mới biết privacy policy `User.email` và resource metadata liên quan. Một router có thể nhận một entity representation từ `Documents` rồi gọi `Users.__resolveReference`: endpoint entity resolution **cũng phải kiểm tenant/object/field**, không tin parent/gateway rằng user đã được phép xem mọi field.

### Ba ranh giới tin cậy

- **Client → gateway:** xác thực user, hạn chế query shape/operation theo policy.
- **Gateway → subgraph:** xác thực service caller và bảo vệ actor/tenant/entitlement evidence, audience, integrity.
- **Subgraph → data/backend:** resolve canonical resource và thực thi field/object policy riêng hoặc qua PDP dùng chung.

Một header `X-Tenant-ID` được gateway thêm không tự đáng tin nếu subgraph cũng có public endpoint cho client gửi cùng header. Cần private networking phù hợp, mTLS hoặc audience-bound tokens và **xóa header spoof** tại ingress.

### Direct subgraph access

Nếu một subgraph vô tình được expose public, attacker có thể bỏ gateway query limits/directive policies và gọi trực tiếp. Subgraph vẫn cần authentication/authorization trên protected fields, không dựa duy nhất vào “router đã check”.

### Policy drift giữa services

Nếu Documents subgraph đã revoke ACL nhưng Users subgraph còn cached Permit về `owner.email`, kết quả có thể không nhất quán. Dùng policy version, reliable entitlement freshness, event/outbox/recheck theo risk và test xuyên subgraph.

## 25. Incremental delivery: `@defer`, `@stream` và partial response

Một số GraphQL servers hỗ trợ deferred fields/streamed lists:

```graphql
query {
  document(id: "doc-A-42") {
    title
    ... @defer {
      internalNotes
    }
    attachments @stream(initialCount: 1) {
      filename
      downloadUrl
    }
  }
}
```

**Ví dụ chỉ áp dụng khi server và phiên bản GraphQL hỗ trợ các directive incremental delivery phù hợp.** Một field bí mật có thể được resolve/phát trong patch **sau** initial payload. Không coi việc initial response đã được authorized là đủ cho các patch gửi sau khi quyền hoặc resource state thay đổi.

### Những điểm phải kiểm

- Field policy được thực thi tại resolver của deferred field.
- Với long-lived stream, session/ACL/revocation freshness được bảo đảm tại thời điểm emit.
- Một patch `errors`/`extensions` không chứa giá trị bí mật khi Deny.
- Field nullability/error propagation được xử lý đúng trong incremental response contract.
- Cache/proxy không ghép patch của principal A vào response của B.
- Stream hủy giữa chừng không tiếp tục phát thông tin sau khi session bị terminate theo SLA.

**Cùng nguyên tắc áp dụng cho GraphQL subscriptions**, chỉ khác thời gian và hình thức delivery. Không giao việc phân quyền deferred fields cho frontend.

## 26. Persisted queries và operation allowlist không thay field policy

Một hệ thống có thể chỉ cho phép **persisted queries** được deploy/đăng ký trước. Điều này giảm khả năng client tùy ý tạo selection set, hỗ trợ kiểm complexity và kiểm soát compatibility, nhưng:

- Query được cho phép vẫn có thể chứa `User.email` hoặc `Document.internalNotes`.
- Cùng persisted query có thể chạy với **object ID/tenant/actor khác nhau** qua variables.
- Query có thể hợp lệ khi đăng ký nhưng quyền user bị revoke ở thời điểm chạy.
- Resolver vẫn có thể trả nested rows/fields ngoài quyền do bug.
- Một mutation persisted vẫn cần input validation và action/object checks.

### Hash query không mang permission

```text
persistedQueryHash = SHA256(queryText)

Hash match allowlist:
  => biết query shape được đăng ký.
  != biết actor có quyền trên D42.internalNotes.
```

Một query id/hash cũng không phải credential. Nếu server cho phép register query tùy tiện hoặc có API endpoint debug chấp nhận raw query, phải đưa vào threat model. Dùng operation allowlist **bổ sung** PEP/PDP, không thay thế.

## 27. Depth, complexity, aliases và field cost

Một người dùng có thể gửi query lặp nested relations, aliases hàng trăm lần hoặc pagination size lớn, gây **N+1 PDP/DB** và quá tải:

```graphql
query {
  a: document(id: "D42") { owner { manager { email } } }
  b: document(id: "D43") { owner { manager { email } } }
  c: document(id: "D44") { attachments { downloadUrl } }
}
```

Đây chủ yếu là vấn đề **availability/resource abuse**, nhưng cũng ảnh hưởng authorization: hàng nghìn field checks có thể khiến service timeout và developer cám dỗ bỏ security middleware để tăng tốc.

### Biện pháp

- Giới hạn query depth, complexity/field cost, alias count, batch size, pagination.
- Rate limiting theo account/tenant/service principal và scope.
- Dùng batch PDP/PIP có contract rõ, tránh N+1; vẫn kiểm trên **từng resource/field**.
- Cache thuộc tính policy request-scoped, không cache Permit toàn user cho mọi object.
- Đặt timeout/resource budget; khi PDP/PIP không thể chứng minh Permit, không fail-open.
- Quan sát số field checks, denied fields, slow policy calls, data volume per operation.
- Định nghĩa cost cho `downloadUrl`/expensive nested fields và export-like operations.

**Query complexity limit không phải object authorization.** Một query chỉ có 1 field `internalNotes` vẫn có thể là lỗ hổng nghiêm trọng nếu actor thiếu permission.

### Batch PDP không được gộp sai ngữ cảnh

Một PDP có thể nhận danh sách:

```text
CheckMany:
  (Minh, read_internal_notes, D42)
  (Minh, read_internal_notes, D43)
  (Minh, read_email, owner-of-D43)
```

Không được lấy kết quả đầu tiên rồi áp cho các item còn lại. Mỗi item có **action, canonical resource, tenant và field semantics riêng**; mapping kết quả cần giữ đúng key/order và fail closed cho item không có decision.

## 28. Rego v1 minh họa quyền đọc field nhạy cảm

Ví dụ **Rego v1** chỉ biểu diễn một phần điều kiện `Document.internalNotes`:

```rego
package graphql.document_field

import rego.v1

default allow := false

valid_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
}

has_sensitive_role if {
  some i
  input.subject.active_roles[i] == "compliance_auditor"
}

valid_scope if {
  input.context.project_scope_verified == true
  input.context.field_coordinate == "Document.internalNotes"
  input.action == "document:read_internal_notes"
}

allow if {
  valid_tenant
  has_sensitive_role
  valid_scope
  input.resource.classification == "INTERNAL"
  input.resource.state != "DELETED"
  input.context.audit_obligation_supported == true
}
```

**Pseudocode policy giáo dục, không dùng nguyên trạng ở production**. Nó chưa xác thực user, role assignment, permission catalog, project membership, object ACL, explicit deny, classification rank phức tạp, legal hold, purpose, MFA hay policy versions. Các cờ `membership_active`/`project_scope_verified`/`audit_obligation_supported` phải đến từ nguồn **server/PIP đáng tin**, không từ GraphQL variables. Mẫu này giới hạn `INTERNAL` để minh họa, không khẳng định compliance auditor luôn đọc được mọi dữ liệu internal.

### Adapter PDP phải xác minh response

Rego Boolean `allow` của mẫu không có nghĩa mọi PDP trả object `{"effect":"PERMIT"}`. Adapter phải hiểu giao thức thật, phân biệt lỗi evaluation, thiếu data, `undefined`, timeout, indeterminate và nghĩa vụ. PEP **chỉ phát field value khi nhận Permit hợp lệ** theo contract.

## 29. Response filtering: tránh lộ qua `errors`, `extensions` và tracing

Một field bị Deny có thể lộ bí mật bằng đường phụ:

```json
{
  "data": {"document": {"internalNotes": null}},
  "errors": [{
    "message": "Forbidden: note says confidential acquisition",
    "path": ["document", "internalNotes"],
    "extensions": {
      "exception": {
        "sql": "SELECT internal_notes FROM documents ...",
        "currentOwnerEmail": "private@example.invalid"
      }
    }
  }]
}
```

**Không trả exception internals, SQL text, field values, account details hoặc policy evaluation trace cho client không có quyền.** Dùng mã lỗi được thiết kế, message đủ tổng quát và correlation ID; log chi tiết vào telemetry có quyền truy cập hạn chế và lọc secrets/PII.

### Timing và existence leaks

Nếu `internalNotes` có nội dung thì resolver mất 300 ms và khi rỗng chỉ 1 ms, actor có thể suy đoán gián tiếp. Không phải mọi chênh lệch thời gian đều cần constant-time, nhưng với tài nguyên cực nhạy cảm hãy giảm lookup khác biệt theo quyền, dùng uniform error semantics và cân nhắc risk của side channels.

### Field path có lộ schema không?

`errors[].path` thường chứa response path/alias theo behavior GraphQL. Điều này có thể tiết lộ tên field/alias được yêu cầu, nhưng bản thân query đã do caller gửi. Nguy cơ chính là **message/extensions/side effects chứa dữ liệu chưa được phép**; vẫn nên xác định error contract không tiết lộ resource existence/classification cho caller bị Deny.

## 30. Audit field access: ghi đúng actor, field và object

Một event audit nội bộ minh họa:

```json
{
  "eventType": "graphql_field_access_evaluated",
  "requestId": "req-502",
  "operationName": "ReadDocument",
  "schemaCoordinate": "Document.internalNotes",
  "actorAccountId": "account-minh",
  "tenantPrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "resourceVersion": 8,
  "action": "document:read_internal_notes",
  "policyVersion": "graphql-field-v3",
  "decision": "DENY",
  "reasonCode": "FIELD_PERMISSION_MISSING",
  "enforcementOutcome": "NOT_RELEASED"
}
```

**Minh họa, không phải audit schema bắt buộc.** Trong query có hàng nghìn fields, log từng scalar có thể gây volume quá lớn; hãy xác định security-critical fields cần audit chi tiết, aggregate có cấu trúc hoặc batch evidence, nhưng **đừng mất khả năng xác định ai đã đọc nội dung đặc biệt nhạy cảm** khi policy yêu cầu.

### Ba kết quả cần tách

1. **Operation accepted:** transport/query hợp lệ và actor authenticated.
2. **Authorization decision:** field/object/action được Permit hay Deny.
3. **Enforcement outcome:** field value/download URL có thật sự được phát, mutation có commit không.

Một `decision=DENY` không chứng minh an toàn nếu resolver đã tạo signed URL trước đó hoặc GraphQL error chứa field bí mật. Với mutation, audit phải cho biết DB/outbox/notification có xảy ra không.

### Quyền riêng tư của audit

Trường `actorAccountId`, resource IDs, tenant IDs, field access history có thể là thông tin nhạy cảm. Chỉ người có `audit:read` đúng scope được xem, có retention và redaction phù hợp. Không log raw JWT, request body chứa PII, full GraphQL variables hoặc response bí mật một cách mặc định.

## 31. Thực thi nghĩa vụ policy cho từng field

Một PDP có thể trả Permit kèm obligations:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {"type": "AUDIT_SENSITIVE_FIELD_ACCESS"},
    {"type": "MASK", "strategy": "LAST_4_DIGITS"}
  ]
}
```

Đây là định dạng **nội bộ minh họa**, không phải chuẩn chung. Field resolver/wrapper phải:

- Validate decision và nghĩa vụ với action/resource/field đang được check.
- Không phát field khi obligation bắt buộc không được hỗ trợ.
- Với field cần masking, mask ở server **trước serialization**, không gửi bản gốc cho frontend.
- Với field yêu cầu step-up/MFA, có thiết kế operation/client flow riêng; không trả dữ liệu trước khi hoàn thành.
- Với field audit-critical, có cách bảo đảm audit bền vững trước release theo contract.
- Với `downloadUrl`, scope/TTL và audit của signed URL phải được enforce; không phát capability raw.

### Không coi masking là quyền xem raw

`user:read_masked_phone` và `user:read_full_phone` là hai mức truy cập khác nhau. Nếu cache chứa số đầy đủ rồi truyền qua một serializer không chắc chắn, có nguy cơ bỏ mask trên một codepath khác. Có thể dùng **typed projection/value object** phân biệt raw vs masked, và only select raw ở service có quyền.

### Redaction phải áp cả field computed

Các aggregate, descriptions, computed flags, error messages hoặc __typename có thể tiết lộ một đặc tính nhạy cảm dù không trả raw column. Field authorization nên dựa trên **ý nghĩa dữ liệu rò ra**, không chỉ xem field có tên `secret` hay không.

## 32. Permission registry và quy trình thay đổi schema

Một đội có thể định nghĩa field policy registry:

| Schema coordinate | Security class | Semantic action | Resource được check |
| --- | --- | --- | --- |
| `Query.document` | OBJECT | `document:read` | Document |
| `Document.title` | INTERNAL_METADATA | `document:read_metadata` | Parent Document |
| `Document.body` | CONTENT | `document:read_body` | Parent Document |
| `Document.internalNotes` | RESTRICTED | `document:read_internal_notes` | Parent Document |
| `Document.auditEvents` | AUDIT | `audit:read_document` | Parent Document |
| `User.email` | PERSONAL_DATA | `user:read_email` | Target User |
| `User.securitySettings` | SECRET_SETTINGS | `identity:read_security_settings` | Target User |
| `Attachment.downloadUrl` | CAPABILITY_ISSUANCE | `attachment:download` | Attachment + parent |
| `DocumentConnection.totalCount` | AGGREGATE | `document:count` hoặc list policy | Authorized set |
| `Mutation.updateDocument` | WRITE | `document:update` + input actions | Parent Document |
| `Mutation.transferDocumentOwner` | PRIVILEGED_WRITE | `document:transfer_ownership` | Document + target owner |

**Registry này là ví dụ**, không phải danh sách action chuẩn hóa cho mọi GraphQL API. Các type khác nhau có thể cần semantics khác. Một field có thể “PUBLIC” về nội dung nhưng object cha private, nên policy vẫn cần kiểm khả năng tồn tại/khám phá object; một `User.displayName` không mặc định public xuyên tenant.

### Khi thêm field mới

Hãy yêu cầu người tạo schema:

1. Xác định **dữ liệu gì được tiết lộ**: raw, derived, aggregate, capability, side effect.
2. Định nghĩa action và resource owner policy, field classification và user roles.
3. Quyết định SDL nullability/error semantics khi Deny.
4. Xem nested data, aliases, fragments, DataLoader, union/interface và subgraph exposure.
5. Chỉ fetch projection cần thiết; enforce cả default resolver.
6. Ghi test Permit và Deny theo tenant/object/field, lỗi PDP/PIP và error leakage.
7. Cập nhật audit, policy version, docs và client query contract.
8. Nếu field không có policy mapping mà được phân loại nhạy cảm, **fail build hoặc default deny**, không tự coi public.

### “Schema coverage” phải dựa trên cả runtime

Một CI script có thể kiểm mapping mỗi field nhưng có thể không phát hiện resolver tùy biến bỏ qua wrapper, subgraph direct access hoặc loader nạp raw secret. Nên kết hợp **schema diff/code review/static inspection** với integration tests qua API thật và negative data-exposure assertions.

## 33. Case study: quyền đọc document làm lộ email nhân sự

Giả sử đội có resolver:

```ts
const resolvers = {
  Query: {
    document: async (_: unknown, args: { id: string }, ctx: Ctx) => {
      const doc = await db.documents.findById(args.id);
      if (!doc || !await canReadDocument(ctx.actor, doc)) {
        return null;
      }
      return doc;
    }
  },
  Document: {
    owner: (doc: Document) => db.users.findById(doc.ownerAccountId)
  },
  User: {
    email: (user: User) => user.email
  }
};
```

Frontend dùng:

```graphql
query {
  document(id: "doc-A-42") {
    title
    owner { displayName }
  }
}
```

Nhưng Minh gửi trực tiếp:

```graphql
query {
  document(id: "doc-A-42") {
    owner {
      id
      email
    }
  }
}
```

Minh có quyền **đọc D42** nhưng không có quyền đọc **email owner**. Resolver `User.email` trả raw property mà không kiểm field. Đây là lỗ hổng field-level, không được sửa bằng cách ẩn `email` ở frontend.

### Các lỗi và cách sửa

- `findById(args.id)` thiếu tenant, gây nguy cơ BOLA/cross-tenant.
- `Document.owner` load user theo raw account ID, không xác minh relation tenant/canonical.
- `User.email` không check `user:read_email` trên target user.
- Không bảo vệ default resolver cho sensitive field tương tự.
- User object đầy đủ có email có thể bị cache và tái sử dụng cho request không đủ quyền.
- Client alias/fragment vẫn query được field đó.
- Error/log có thể phát email ngay cả khi trả `null` sau truy vấn.

Thiết kế sửa:

```text
Query.document:
  authenticate, resolve tenant principal
  -> find document by tenant+id
  -> object-level document:read
  -> return minimal authorized parent metadata

Document.owner:
  -> verify relation visibility if required
  -> resolve canonical owner User under approved tenant

User.email:
  -> check user:read_email on this exact target user
  -> fetch email only after Permit
  -> return null/error/redacted value per schema contract
  -> audit sensitive release if mandatory
```

**Kiểm thử phải chứng minh** Minh vẫn xem `title/displayName` như policy cho phép nhưng không nhận email trong `data`, `errors`, `extensions`, DataLoader cache, log hoặc subscription patch.

## 34. Những anti-pattern điển hình

| Sai lầm | Biểu hiện | Hướng xử lý |
| --- | --- | --- |
| **Chỉ check ở `POST /graphql`** | Mọi query dùng cùng endpoint | Operation + object + field PEP |
| **Ẩn field trên UI** | Client khác vẫn query `internalNotes` | Server-side field authz |
| **Tin introspection disabled** | Schema không khám phá được nhưng field vẫn chạy | Authz từng resolver |
| **Directive chỉ là SDL** | `@auth` có nhưng runtime không wrap | Wiring+tests |
| **Bỏ quên default resolver** | Raw property tự được serialize | Field wrapper hoặc explicit resolvers |
| **Parent Permit = child Permit** | Đọc document ⇒ đọc owner.email | Nested target field policy |
| **Check role mà không check object** | Auditor A đọc object B | RBAC + tenant/ACL/ABAC |
| **Check field theo alias** | Đổi alias thành `public` để bypass | Map schema coordinate gốc |
| **Check query AST thay runtime resource** | Một field Permit cho mọi list items | Per-object/per-field policy |
| **DataLoader global** | Giá trị admin cache cho viewer | Request-scoped/partitioned cache |
| **DataLoader key chỉ theo ID** | ID A va ID B | Canonical tenant-aware ID |
| **Cache raw projection của admin** | Viewer được phát raw email | Sensitive projection isolation |
| **Nullable policy không rõ** | Deny trả null như not-found, client hiểu sai | API contract/UX rõ |
| **Non-null schema không xét Deny** | Một denied field làm cả page null | Thiết kế nullability/exception |
| **Error chứa secret** | `extensions.exception` lộ SQL/PII | Sanitize errors |
| **List filter sau LIMIT** | Count/facets/pageInfo rò ngoài quyền | Authorized set trước pagination |
| **Mutations chỉ check action chung** | `update` được thay owner/security settings | Field allowlist/action riêng |
| **Output mutation bỏ kiểm** | Mutation trả sensitive fields trái quyền | Check output selection |
| **`node(id)` bypass object resolver** | Query qua interface thay vì `document` | Central object authorization |
| **Federation chỉ tin gateway** | Subgraph direct access/`_entities` bypass | Subgraph authn/authz |
| **Subscription check một lần** | Stream tiếp tục phát sau revoke | Re-evaluate/invalidation |
| **`@defer` patch không kiểm** | Trường nhạy cảm phát muộn | Resolver field authz tại emit |
| **Persisted query được coi Permit** | Cùng query hash dùng object khác | Runtime resource/field checks |
| **PDP timeout ⇒ public field** | Field nhạy cảm được trả khi dependency lỗi | Fail closed |
| **Mask ở frontend** | API vẫn trả dữ liệu raw | Server projection/masking |
| **Role claim JWT stale** | Role bị revoke nhưng cache còn | Entitlement freshness |
| **Query complexity thay authz** | Query 1 field bí mật vẫn bị lộ | Defense in depth |
| **Audit decision không xét release** | Log DENY nhưng signed URL đã phát | Verify side effects |

## 35. Dữ liệu và chính sách cho bài kiểm thử

Chuẩn bị một bộ fixture nhỏ nhưng đủ tạo những đường bypass quan trọng:

- Tenant A có Lan `tp-A-17` (owner document D42), Minh `tp-A-24` (viewer trực tiếp D42), Hoa `tp-A-31` (compliance auditor đúng scope), An `tp-A-40` (tenant admin giới hạn).
- Tenant B có principal và document `doc-B-9`; một ID cục bộ có thể trùng `42` với A để thử tenant binding.
- `doc-A-42` ở project A1: `title` public với viewer hợp lệ, `body` INTERNAL, `internalNotes` RESTRICTED, `auditEvents` AUDIT, file `attachment-A-5`.
- `doc-A-private` của Hoa trong A1: Minh **không có** object-level access.
- `doc-A-published` ở state PUBLISHED; `doc-A-legal` có legal hold; một document bị archived/deleted phục vụ state tests.
- `User.email` của Lan bị giới hạn, `User.securitySettings.recoveryEmail` ở mức bảo vệ cao hơn.
- Một cached admin loader, một session bị revoke, subscription đang mở, federation subgraph và PDP/PIP fault injection.
- Runtime GraphQL có Query/Mutation, `node`, connections, fragments/aliases, unions và (nếu supported) incremental delivery.

### Ma trận permission cơ sở

| Subject | `document:read` D42 | `read_internal_notes` | `user:read_email` Lan | `attachment:download` |
| --- | --- | --- | --- | --- |
| Minh viewer A | Có | Không | Không | Không |
| Lan owner A | Có | Không mặc định | Có thể theo policy user self | Có thể theo attachment policy |
| Hoa auditor A1 | Có nếu scope phù hợp | Có thể nếu clearance/policy cho | Không mặc định | Không mặc định |
| Principal tenant B | Không | Không | Không | Không |
| Service job executor | Theo system/delegation policy | Không tự động | Không tự động | Không tự động |

Ma trận này là **fixture giả định**, không khẳng định một tổ chức luôn cho auditor đọc sensitive fields. Mỗi test đối chiếu **action + resource + field + context**, không chỉ tên role.

## 36. Ma trận kiểm thử bảo mật GraphQL field authorization

| Ca | Query/mutation/sự kiện | Kỳ vọng |
| --- | --- | --- |
| 1 | Minh query `Document.title` trên D42 | Permit theo metadata policy |
| 2 | Minh query `Document.internalNotes` trên D42 | Không phát sensitive value |
| 3 | Minh chỉ có `document:read` nhưng query `body` | Deny/redact nếu thiếu field action |
| 4 | Minh query `owner.displayName` được policy cho phép | Chỉ trả authorized metadata |
| 5 | Minh query `owner.email` | Không phát email/PII |
| 6 | Minh query `owner.securitySettings.recoveryEmail` | Deny dù owner relation đọc được |
| 7 | Lan là owner query `internalNotes` nhưng thiếu action | Không mặc định Permit vì owner |
| 8 | Auditor Hoa có action nhưng clearance/context không thỏa | Deny theo ABAC |
| 9 | Auditor Hoa có action và mọi điều kiện thỏa | Permit đúng field/resource |
| 10 | Principal A query `doc-B-9` | Không phát object/field tenant B |
| 11 | Principal B query D42 của A qua global ID | Deny cross-tenant |
| 12 | Minh query `doc-A-private` | Không lộ object private |
| 13 | Minh đổi document ID qua aliases | Mỗi object được authorize độc lập |
| 14 | Minh alias `hidden: internalNotes` | Alias không bỏ field policy |
| 15 | Minh dùng fragment chứa `internalNotes` | Field vẫn bị chặn |
| 16 | Minh dùng inline fragment trên Document | Dựa trên concrete resource policy |
| 17 | Minh dùng `@include(if:true)` cho sensitive field | Không tăng quyền |
| 18 | Minh dùng `@skip(if:false)` cho sensitive field | Không tăng quyền |
| 19 | Một query có D42 hợp lệ và D43 private | Không dùng Permit D42 cho D43 |
| 20 | Query `node(id)` thay `document(id)` | Không bypass object-level authorization |
| 21 | Query `nodes(ids:[...])` có ID B/private | Không phát object ngoài quyền |
| 22 | Runtime union Document/User chứa sensitive fields | Mỗi concrete type/field được check |
| 23 | Interface `Node` field bị override ở subtype | Policy đúng subtype, không bypass |
| 24 | GraphQL introspection bị tắt nhưng field vẫn query được | Bảo vệ bằng PEP, không dựa schema hiding |
| 25 | `@requiresPermission` có trong SDL nhưng wrapper không cài | Test phát hiện bypass, không coi annotation đủ |
| 26 | Field có default resolver không custom code | Vẫn chạy field policy |
| 27 | Field không có policy mapping được thêm mới | Default deny/build fail theo governance |
| 28 | Resolver trả parent object với raw `internalNotes` | Không tự serialize raw field ngoài quyền |
| 29 | Query lỗi PDP trước khi fetch sensitive field | Fail closed, không release |
| 30 | Sensitive field denied được chọn nullable | Null/error đúng contract, không lộ nội dung |
| 31 | Sensitive field `String!` bị Deny | Non-null propagation đúng schema; không phát secret |
| 32 | Denied child field trong list `[Edge!]!` | Không crash/fail-open hoặc leak qua lỗi |
| 33 | Error message chứa raw field value | Test fail; sanitize |
| 34 | Error `extensions.exception` chứa SQL/PII | Test fail; sanitize |
| 35 | Deny response tiết lộ object existence qua reason | Error contract bảo vệ metadata |
| 36 | GraphQL loader global cache email do admin fetch | Viewer không nhận cached email |
| 37 | Loader cache cùng local ID khác tenant | Không lẫn object A/B |
| 38 | Loader batch trả rows đảo thứ tự | Kết quả map đúng key và authz scope |
| 39 | Loader body có D42 hợp lệ và D43 bị cấm | Chỉ body D42 được trả |
| 40 | Cache Permit `read_title` dùng cho `internalNotes` | Không tái sử dụng |
| 41 | Cache Permit principal Lan dùng cho Minh | Không tái sử dụng |
| 42 | ACL D42 bị revoke, positive cache chưa refresh | Không Permit vượt freshness SLA |
| 43 | Field classification chuyển INTERNAL→RESTRICTED | Re-evaluate theo resource/policy revision |
| 44 | List documents lọc sau `LIMIT` | Test phát hiện empty page/count leak |
| 45 | `totalCount` tính trên toàn tenant | Không lộ số object ngoài quyền |
| 46 | `pageInfo.hasNextPage` dựa trên unauthorized rows | Không gây existence leak theo contract |
| 47 | `after` cursor từ tenant A dùng ở B | Không trang bị dữ liệu B |
| 48 | Search facet bao gồm private documents | Chỉ đếm authorized set |
| 49 | `owner.email` trong search result nested | Cùng field policy như Query |
| 50 | Mutation `updateDocument.title` được phép | Chỉ update title và audit |
| 51 | Mutation `updateDocument.body` thiếu action | Không ghi body |
| 52 | Mutation input có extra `ownerId` | Reject/ignore field, không đổi owner |
| 53 | Mutation đổi `classification` qua update thường | Chặn mass assignment |
| 54 | `transferDocumentOwner` không có transfer permission | Deny, owner không đổi |
| 55 | Mutation được phép update nhưng response chọn `internalNotes` | Không trả sensitive output |
| 56 | Mutation denied nhưng DB đã commit | Test phát hiện protected side effect |
| 57 | Mutation Permit theo DRAFT, state đổi PUBLISHED trước commit | Abort/recheck theo version/state |
| 58 | Grant/role bị revoke giữa PDP Check và mutation commit | Recheck/fence theo policy SLA |
| 59 | `Attachment.downloadUrl` được query khi thiếu download action | Không phát signed URL |
| 60 | Attachment thuộc object tenant B | Không phát URL chỉ vì document parent A được đọc |
| 61 | Field `downloadUrl` có TTL/scope không hợp lệ | Không phát capability mở rộng |
| 62 | Subscription authorized rồi actor mất membership | Dừng phát private fields theo SLA |
| 63 | Subscription event từ D43 private chung topic với D42 | Lọc từng event/object |
| 64 | Subscription reconnect/replay bằng cursor cũ | Reauthenticate/re-authorize |
| 65 | `@defer` sensitive field patch tới sau revoke | Không phát protected data vượt SLA |
| 66 | `@stream` attachment của document private | Không phát private file metadata |
| 67 | Federation gateway checked, subgraph trực tiếp bị gọi | Subgraph không bypass field/object authz |
| 68 | Federation `_entities` User trả email ngoài scope | Entity reference không là Permit |
| 69 | Header `X-User-Id=admin` tới subgraph | Không tin context không authenticated |
| 70 | Role policy drift giữa subgraphs | Quan sát version và fail/revalidate theo contract |
| 71 | Persisted query hợp lệ nhưng actor thiếu field grant | Runtime Deny field |
| 72 | Persisted query hash dùng variables document B | Không bypass tenant/object |
| 73 | Deep query gây PDP timeout | Không fail-open; áp complexity/rate controls |
| 74 | Batch PDP thiếu decision của một item | Không Permit item thiếu kết quả |
| 75 | GraphQL query alias quá lớn | Áp cost/rate limit mà không bỏ authz |
| 76 | PIP không trả resource owner/classification bắt buộc | Không suy thuộc tính có lợi |
| 77 | PDP trả NotApplicable/Indeterminate | Không phát sensitive field |
| 78 | PDP Permit kèm mandatory audit nhưng audit storage lỗi | Không phát nếu obligation không được bảo đảm |
| 79 | PDP Permit kèm MASK | Trả masked value, không raw |
| 80 | Audit nội bộ ghi actor/field/resource/decision/outcome | Đủ provenance với đúng quyền log |

Các trường hợp `@defer`/`@stream` chỉ chạy khi tính năng tương ứng **được runtime hỗ trợ**. Nếu không, giữ test contract để kích hoạt khi feature được bật, thay vì giả định mọi GraphQL server đều có incremental delivery.

## 37. Các bất biến an toàn nên đưa vào property-based testing

```text
Invariant 1 — Field-level:
  Có Permit trên parent object
  KHÔNG suy ra Permit trên mọi field của parent.

Invariant 2 — Nested object:
  Resolve Document.owner
  KHÔNG suy ra quyền User.email của owner.

Invariant 3 — Schema coordinate:
  Field action dùng schema field thật, không phụ thuộc alias
  hoặc operationName do client tự chọn.

Invariant 4 — Object scope:
  Same field, different resource IDs
  => phải có quyết định đúng từng resource.

Invariant 5 — Tenant:
  Principal tenant A không đọc object/field B
  nếu không có explicit cross-tenant authorization hợp lệ.

Invariant 6 — Default resolver:
  Field nhạy cảm dùng default resolver
  vẫn có PEP hoặc không expose.

Invariant 7 — Default deny:
  Sensitive field chưa có policy mapping
  => không được public bằng cách thêm SDL.

Invariant 8 — DataLoader:
  Cache không làm giá trị từ principal/tenant/projection A
  được phát cho principal/tenant/projection B trái quyền.

Invariant 9 — Null/error:
  Denied field => không phát raw data
  trong data/errors/extensions/tracing công khai,
  kể cả non-null bubbling.

Invariant 10 — Collection:
  Query.nodes/count/pageInfo/facets
  chỉ phản ánh authorized object set theo contract.

Invariant 11 — Mutation input:
  Thiếu permission cho input field nhạy cảm
  => không có protected mutation trên field đó.

Invariant 12 — Mutation output:
  Có quyền mutate resource
  KHÔNG suy ra quyền đọc mọi field trả về.

Invariant 13 — Download capability:
  Field sinh signed URL
  => có attachment:download trên đúng object/tenant
     và scope/TTL hợp lệ trước issuance.

Invariant 14 — Revocation:
  Quyền field/tenant/ACL hết hiệu lực
  => không còn Permit vượt freshness contract
     qua cache, stream hoặc deferred patch.

Invariant 15 — Federation:
  Direct subgraph/Node/_entities path
  không cho bypass permission ở canonical resource.

Invariant 16 — Failure:
  PDP/PIP/tenant/session unavailable
  => không có Permit nhờ default value hoặc stale cache.

Invariant 17 — Obligations:
  Mandatory audit/masking/step-up chưa được thực thi
  => không phát protected field.

Invariant 18 — Side effects:
  DENY/Indeterminate trên field có side effect
  => không phát signed URL, không ghi DB, không enqueue job.

Invariant 19 — Query shape:
  Alias/fragment/operation batching/persisted query hash
  không thay ý nghĩa business action và resource permission.

Invariant 20 — Audit:
  Protected field release hoặc mutation đã commit
  có actor, tenant, resource, field/action, decision và outcome
  đủ để điều tra theo chính sách.
```

Không nên biến các bất biến thành một bộ test giả lập `isAuthorized=true` do handler tự nhận. Nên kiểm response thực và side effects tại database, storage, queue, audit, search và cache. Khi policy cho phép đường khác (ví dụ user có permission trực tiếp dù delegation bị revoke), test phải xét **effective permissions theo tất cả nguồn**, không suy `Deny` chỉ từ một grant bị mất.

## 38. Ví dụ integration tests cho GraphQL field authorization

Các test sau là **TypeScript/Jest pseudocode**. Helper `executeGraphQLAs` phải gọi **executable schema thật** với trusted authentication context; `testStore` và `audit` là fixture của dự án, không phải API sẵn có.

### Test một query được phép một phần

```ts
it("does not release sensitive fields to a document viewer", async () => {
  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      query {
        document(id: "doc-A-42") {
          title
          internalNotes
          owner { displayName email }
        }
      }
    `
  });

  expect(result.data?.document?.title).toBe("Kế hoạch quý");
  expect(result.data?.document?.internalNotes).toBeNull();
  expect(result.data?.document?.owner?.email).toBeNull();

  // Kiểm toàn bộ serialized response, kể cả error metadata.
  const serialized = JSON.stringify(result);
  expect(serialized).not.toContain("Ghi chú pháp chế mật");
  expect(serialized).not.toContain("private-owner@example.invalid");
});
```

**Test này giả định schema đã chọn nullable field + trả null khi Deny.** Nếu API chọn GraphQL errors, bổ sung assert error codes/path nhưng vẫn cấm raw data; nếu field non-null thì kiểm đúng propagation, không dùng cùng assertion `data.document.title`.

### Test aliases, fragments và global ID

```ts
it("keeps field policy under aliases and fragments", async () => {
  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      fragment Details on Document {
        harmless: title
        forbidden: internalNotes
      }
      query {
        d1: document(id: "doc-A-42") { ...Details }
        d2: node(id: "opaque-doc-A-private") {
          ... on Document { ...Details }
        }
      }
    `
  });

  expect(JSON.stringify(result)).not.toContain("Ghi chú pháp chế mật");
  expect(JSON.stringify(result)).not.toContain("private document body");
  expect(await audit.hasUnpermittedDataRelease({
    actor: "minh-tenant-A"
  })).toBe(false);
});
```

### Test field sinh signed URL

```ts
it("never issues attachment URL without download permission", async () => {
  const before = await storageAudit.countIssuedUrls({
    tenantId: "tenant-A",
    attachmentId: "attachment-A-5"
  });

  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      query {
        document(id: "doc-A-42") {
          attachments { id filename downloadUrl }
        }
      }
    `
  });

  const after = await storageAudit.countIssuedUrls({
    tenantId: "tenant-A",
    attachmentId: "attachment-A-5"
  });
  expect(after).toBe(before);
  expect(JSON.stringify(result)).not.toContain("X-Amz-Signature");
});
```

### Test quyền sửa từng input field

```ts
it("rejects ownership escalation through ordinary update mutation", async () => {
  const before = await testStore.documentSnapshot({
    tenantId: "tenant-A", documentId: "doc-A-42"
  });

  const result = await executeGraphQLAs("minh-tenant-A", {
    query: `
      mutation {
        updateDocument(
          id: "doc-A-42",
          input: { ownerPrincipalId: "tp-A-24" }
        ) { id }
      }
    `
  });

  expect(result.errors?.length).toBeGreaterThan(0);
  expect(await testStore.documentSnapshot({
    tenantId: "tenant-A", documentId: "doc-A-42"
  })).toEqual(before);
});
```

Nếu schema mẫu không định nghĩa `ownerPrincipalId` trong `UpdateDocumentInput`, lỗi sẽ xảy ra **ở GraphQL validation**, trước resolver; đây là một tuyến phòng vệ đúng. Vẫn phải test `transferDocumentOwner` và các đường REST/RPC tương ứng, vì schema validation không bảo vệ operation khác.

### Test DataLoader cache theo actor/tenant

```ts
it("never reuses privileged field data across requests", async () => {
  const privileged = await executeGraphQLAs("authorized-auditor-A", {
    query: `
      query { document(id: "doc-A-42") { internalNotes } }
    `
  });
  expect(privileged.data?.document?.internalNotes).toBeTruthy();

  const viewer = await executeGraphQLAs("minh-tenant-A", {
    query: `
      query { document(id: "doc-A-42") { internalNotes } }
    `
  });
  expect(JSON.stringify(viewer)).not.toContain("Ghi chú pháp chế mật");
});
```

Test này có giá trị khi chạy hai request **trong cùng process/cụm cache** để bắt shared DataLoader/cache bug; nếu dùng isolated fixture khởi tạo lại toàn bộ server giữa hai request thì có thể không phát hiện lỗi cache global.

## 39. Bài tập tình huống: directive đúng tên nhưng vẫn lộ dữ liệu

Một đội đã đưa directive vào SDL:

```graphql
directive @requiresRole(name: String!) on FIELD_DEFINITION

type Document {
  id: ID!
  title: String!
  internalNotes: String
    @requiresRole(name: "COMPLIANCE_AUDITOR")
}

type Query {
  document(id: ID!): Document
}
```

Resolver:

```ts
const resolvers = {
  Query: {
    document: (_: unknown, args: { id: string }) => {
      return db.documents.findById(args.id);
    }
  }
  // Không có Document.internalNotes resolver.
  // Không có schema directive transformer.
};
```

**Hãy trả lời:**

1. **Directive đã bảo vệ `internalNotes` chưa?** Chưa. SDL annotation không tự enforce nếu runtime không có logic.
2. **Thiếu resolver có làm field an toàn hơn không?** Không. Default resolver có thể lấy `parent.internalNotes`.
3. **Role compliance auditor là đủ chưa?** Chưa. Cần đúng tenant, object, clearance, field scope, policy deny/obligation.
4. **Nếu user không biết schema thì có khai thác được không?** Có thể. Introspection tắt không phải authorization.
5. **Nếu thêm middleware `Query.document` check `document:read` thì đủ chưa?** Chưa. Người được xem title có thể không được xem notes.
6. **Nếu `internalNotes` được khai `String!` nhưng denied?** Cần thiết kế non-null bubbling/error handling; không được ép raw secret để giữ schema contract.
7. **Nếu admin đã query field và cache giữ kết quả?** Cần tránh DataLoader/shared cache cross-principal leakage.
8. **Nếu cùng field được query qua `node(id)`?** Đường đó phải bảo vệ object và field.
9. **Nếu chuyển document sang tenant B sau parent resolver?** Recheck/version-fence theo consistency SLA trước phát field.
10. **Nếu lỗi Deny chứa notes trong `extensions.exception`?** Vẫn là rò dữ liệu, dù `data.internalNotes=null`.
11. **Nếu field trả signed URL thay vì chuỗi notes?** Issuance của capability cần action và side-effect enforcement riêng.
12. **Nếu request qua federated subgraph thay gateway?** Subgraph cũng phải kiểm, không chỉ rely gateway.

### Thiết kế sửa

```text
GraphQL schema:
  explicit field classification/action map
  -> SDL directive + runtime enforcement wrapper
  -> default resolver included

Query.document / node:
  trusted principal/tenant
  -> canonical object lookup
  -> document:read + object policy

Document.internalNotes:
  verified parent object + classification
  -> document:read_internal_notes on this document
  -> mandatory audit/redaction obligations
  -> authorized sensitive projection
  -> null/error semantics according to schema

Nested fields / mutation / subscription / federation:
  same PEP/domain authorization contract,
  no shortcut through alternate entry points.
```

## 40. Checklist triển khai GraphQL field authorization

- Có inventory cho **Query/Mutation/Subscription**, nested fields, union/interface, `node`/`nodes`, federation entities, deferred/streamed payloads không?
- Với field nhạy cảm, đã xác định **schema coordinate, semantic action, resource object, tenant, classification và nullability contract** chưa?
- Có phân biệt **quyền operation, quyền object, quyền field, quyền field của nested target và input-field write** không?
- Authenticated actor/tenant principal/roles lấy từ server session/identity store, không tin variables/headers tự khai không?
- Canonical parent/target object được resolve bằng tenant-aware locator/PIP, không xem raw parent data là bằng chứng Permit không?
- SDL custom directives **có runtime wrapper thực sự** cho cả custom và default resolvers không?
- Field mới chưa có policy mapping có được deny/review theo classification, không tự public không?
- `User.email`/`securitySettings`/`internalNotes`/`auditEvents`/`downloadUrl` có permission object+field riêng phù hợp không?
- Schema/response có tránh để non-null bubbling biến Deny thành lỗi lớn hoặc làm lộ dữ liệu trong `errors/extensions` không?
- DataLoader có request scope và cache keys/field projections đúng principal, tenant, action, object, policy freshness không?
- Aliases/fragments/`@skip`/`@include`, union/interface và batched operations có không tạo đường bypass không?
- List/connection có lọc authorized object set trước pagination/count/facet, rồi kiểm fields trên từng node không?
- Cursor, count, pageInfo và `__typename` có không tiết lộ object existence/classification ngoài policy không?
- Mutations có allowlist cho input fields, action riêng cho ownership/classification/role/ACL, và output-field authorization không?
- Mutations dùng transaction/version/state guard và recheck role/ACL khi có TOCTOU không?
- Subscriptions/WebSocket có kiểm khi subscribe và emit, ngừng phát sau revoke theo SLA không?
- GraphQL federation có service-to-service authentication và subgraph field/object checks, kể cả direct `_entities`/reference resolution không?
- Persisted queries, introspection control và query complexity được coi là **defense in depth**, không thay PEP không?
- `@defer`/`@stream` nếu enabled có kiểm từng deferred field/event đúng thời điểm và privacy không?
- PDP/PIP failures, malformed decisions và missing attrs có **fail closed** theo field classification không?
- Nghĩa vụ audit, MFA, masking, redaction và URL TTL có được thực thi trước protected data release không?
- Audit có actor, field, resource, tenant, decision và enforcement outcome; không lộ secrets/PII trong tracing không?
- Negative tests có bao phủ BOLA/BFLA, alias/fragment, default resolver, cache leak, nested email, null propagation, connection count, mutation escalation và subgraph bypass không?
- Đã kiểm cả response `data/errors/extensions`, DataLoader cache, storage signed URLs, DB mutations, outbox và audit side effects sau Deny chưa?

## Tổng kết

**GraphQL field authorization** bảo đảm một actor chỉ được nhận **đúng những trường dữ liệu** họ có quyền xem hoặc chỉnh sửa trên **đúng tài nguyên** trong **đúng tenant và context**. Quyền gọi `Query.document` hay `document:read` không tự mở `internalNotes`, `owner.email`, `auditEvents` hoặc `attachments.downloadUrl`. GraphQL cho client linh hoạt chọn selection set; vì vậy **mỗi resolver/default resolver, nested object, input field của mutation, connection và subscription** phải được bao phủ bởi policy có hiệu lực ở server.

Thiết kế đáng tin cậy kết hợp **authentication, RBAC, ABAC, ACL/ReBAC, tenant/object authorization, schema field classification, PEP/PDP/PIP, data-layer projection và obligations**. Directive chỉ trong SDL, schema introspection bị tắt, persisted query hay DataLoader cache **không phải chứng cứ cấp quyền**. Cần xử lý đúng null/error propagation, federation, stream, cache/freshness và TOCTOU; sau cùng chứng minh an toàn qua **negative tests, audit có provenance và kiểm tra dữ liệu/side effect thực tế**, không chỉ kiểm frontend có ẩn field hay không.
