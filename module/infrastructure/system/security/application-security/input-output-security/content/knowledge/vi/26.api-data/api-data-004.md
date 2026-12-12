# Response filtering không trả field nội bộ

API response là một ranh giới bảo mật: bất kỳ field nào được gửi tới client đều có thể được đọc, lưu lại, chia sẻ hoặc phân tích bằng công cụ của người nhận. Việc giao diện không hiển thị một field không có nghĩa field đó được giữ kín. Nếu server serialize trực tiếp entity, record database hoặc object nội bộ, các thuộc tính như passwordHash, resetToken, internalNote, riskScore, permission flags hay dữ liệu của tenant khác có thể vô tình xuất hiện trong JSON.

Response filtering là quá trình chọn chính xác những field được phép trả về cho một endpoint, một loại người nhận và một đối tượng cụ thể. Cách an toàn là tạo response DTO hoặc projection bằng allowlist, áp dụng quyền đọc ở cấp object và property, rồi serialize DTO đó. Không nên dựa vào việc xóa vài field nhạy cảm khỏi object đầy đủ, vì model có thể phát triển và thêm field mới mà bộ lọc cũ không biết.

Bài học này thuộc phạm vi bảo vệ dữ liệu không tin cậy khi vào và ra khỏi ứng dụng. Trọng tâm là ngăn rò rỉ field nội bộ qua API, xử lý nested object và collection, áp dụng field-level authorization, và kiểm thử response thực tế ở mọi đường trả dữ liệu.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích vì sao response body là một ranh giới bảo mật.
- Phân biệt database entity, domain model và response DTO.
- Dùng allowlist để chọn field được phép trả về.
- Áp dụng authorization ở cấp object và property.
- Lọc nested object, collection và dữ liệu mở rộng.
- Tránh serialize trực tiếp ORM entity hoặc object nội bộ.
- Xử lý response khác nhau theo vai trò, chủ sở hữu và tenant.
- Ngăn rò rỉ qua error response, debug metadata, GraphQL và cache.
- Kiểm thử field bị cấm vắng mặt trong mọi response path.

## 1. Vì sao phải lọc response?

Một object nội bộ thường chứa nhiều dữ liệu hơn client cần. Ví dụ record người dùng có thể gồm:

~~~json
{
  "id": "usr_1042",
  "displayName": "An",
  "email": "an@example.test",
  "passwordHash": "$argon2id$...",
  "resetToken": "opaque-secret",
  "role": "admin",
  "riskScore": 87,
  "internalNote": "Manual review required",
  "createdAt": "2026-10-03T08:00:00Z"
}
~~~

Trang hồ sơ công khai có thể chỉ cần id, displayName và ảnh đại diện. Endpoint hồ sơ của chính người dùng có thể được phép trả email. Endpoint quản trị có thể cần thêm trạng thái tài khoản. Không có lý do để gửi passwordHash, resetToken hoặc internalNote trong bất kỳ response nào.

Nếu server trả toàn bộ object rồi trông chờ frontend chỉ hiển thị vài field, dữ liệu đã rời khỏi server. Người dùng có thể xem Network panel, gọi API bằng HTTP client hoặc đọc state của ứng dụng.

### 1.1 Rò rỉ field nội bộ có thể gây hậu quả gì?

- Lộ credential hash hoặc token có thể hỗ trợ chiếm tài khoản.
- Lộ permission, role hoặc cờ nội bộ giúp attacker hiểu cơ chế phân quyền.
- Lộ internalNote, riskScore hoặc trạng thái kiểm duyệt có thể ảnh hưởng quyết định hoặc quyền riêng tư.
- Lộ tenantId, ownerId hoặc metadata nội bộ có thể hỗ trợ dò tìm tài nguyên.
- Lộ dữ liệu cá nhân vượt quá mục đích sử dụng vi phạm nguyên tắc tối thiểu hóa dữ liệu.
- Lộ quan hệ nội bộ hoặc object lồng nhau có thể mở rộng bề mặt tấn công.
- Lộ stack trace, query metadata hoặc đường dẫn triển khai giúp nhận diện cấu trúc hệ thống.

Response filtering cần được xem là kiểm soát bảo mật, không chỉ là tối ưu payload hoặc định dạng giao diện.

## 2. Entity, domain model và response DTO

Ba loại object này có mục đích khác nhau:

| Loại | Mục đích | Có nên serialize trực tiếp ra API? |
|---|---|---|
| Database entity | Ánh xạ record, quan hệ và trạng thái lưu trữ | Không |
| Domain model | Thể hiện quy tắc nghiệp vụ và trạng thái nội bộ | Thường không |
| Response DTO | Mô tả chính xác dữ liệu endpoint được phép trả | Có, sau khi kiểm tra quyền và schema |

DTO là hợp đồng output của endpoint. DTO nên chỉ chứa field cần thiết cho use case và audience cụ thể.

Ví dụ:

~~~ts
type PublicUserResponse = {
  id: string;
  displayName: string;
  avatarUrl: string | null;
};

function toPublicUserResponse(user: UserEntity): PublicUserResponse {
  return {
    id: user.id,
    displayName: user.displayName,
    avatarUrl: user.avatarUrl
  };
}
~~~

Mapper tạo object mới chỉ chứa field được phép. Những thuộc tính khác của entity không được copy sang response.

### 2.1 Dùng allowlist thay vì denylist

Cách nguy hiểm là sao chép mọi field rồi xóa những field đã biết là nhạy cảm:

~~~ts
// Không an toàn: entity có thể được thêm field nội bộ trong tương lai.
const response = { ...user };
delete response.passwordHash;
delete response.resetToken;
delete response.internalNote;
~~~

Cách này dễ bỏ sót field mới như recoveryCode, mfaSecret hoặc fraudSignals. Khi model thay đổi, response có thể vô tình mở rộng.

Dùng allowlist rõ ràng:

~~~ts
const response = {
  id: user.id,
  displayName: user.displayName,
  avatarUrl: user.avatarUrl
};
~~~

Nếu entity thêm field mới, mapper không tự động trả field đó. Đây là đặc tính an toàn khi schema nội bộ thay đổi.

### 2.2 Không dựa vào tên field có vẻ vô hại

Một field có thể không mang tên secret nhưng vẫn nhạy cảm trong ngữ cảnh cụ thể. Ví dụ:

- accountStatus có thể tiết lộ điều tra nội bộ.
- lastLoginAt có thể tiết lộ thói quen hoạt động.
- organizationId có thể làm lộ cấu trúc tenant.
- isUnderReview có thể ảnh hưởng quyết định của người dùng.
- featureFlags có thể bật các chức năng chưa công bố.

Mỗi endpoint cần xác định mục đích, audience và tập field thực sự cần thiết. Không có danh sách field công khai dùng chung cho mọi API chỉ dựa trên tên.

## 3. Authorization ở cấp object và property

Response filtering phải trả lời hai câu hỏi riêng:

1. Caller có được đọc object này không?
2. Nếu được đọc object, caller được đọc những property nào?

Ví dụ người dùng có thể được phép xem hồ sơ của đồng nghiệp nhưng không được xem email cá nhân hoặc ghi chú hỗ trợ. Quản trị viên có thể xem thêm một số field phục vụ nhiệm vụ. Quyền đọc object không tự động cấp quyền đọc mọi property.

### 3.1 Kiểm tra object trước

Trước khi tạo response, xác định caller có quyền đọc tài nguyên:

- Xác thực danh tính.
- Kiểm tra tenant hoặc organization scope.
- Kiểm tra owner, relationship hoặc policy.
- Kiểm tra trạng thái tài nguyên.
- Áp dụng quyền theo endpoint và hành động.

Không chỉ kiểm tra user có đăng nhập. Một user đã xác thực vẫn có thể yêu cầu object của tenant hoặc người khác.

### 3.2 Kiểm tra property theo policy

Sau khi object được phép đọc, chọn field theo quyền:

~~~ts
type Viewer = {
  userId: string;
  tenantId: string;
  permissions: Set<string>;
};

type AccountResponse = {
  id: string;
  displayName: string;
  email?: string;
  accountStatus?: "active" | "suspended";
};

function toAccountResponse(
  account: AccountEntity,
  viewer: Viewer
): AccountResponse {
  const isOwner = viewer.userId === account.userId;
  const canReadEmail =
    isOwner || viewer.permissions.has("account:read-email");
  const canReadStatus =
    viewer.permissions.has("account:read-status");

  const result: AccountResponse = {
    id: account.id,
    displayName: account.displayName
  };

  if (canReadEmail) {
    result.email = account.email;
  }

  if (canReadStatus) {
    result.accountStatus = account.status;
  }

  return result;
}
~~~

Ví dụ minh họa policy ở mức property. Trong hệ thống thực tế, cần kiểm tra tenant và quyền đọc object trước khi gọi mapper. Quyền nên được đánh giá từ server-side identity và policy đã xác thực, không lấy từ role hoặc permission do client gửi.

### 3.3 Field bị ẩn, null hay bị từ chối?

Hợp đồng cần xác định cách biểu diễn property caller không được phép đọc:

- Bỏ field khỏi response.
- Trả null nếu null có nghĩa nghiệp vụ rõ ràng và không làm lộ thông tin.
- Trả lỗi nếu endpoint yêu cầu field đó để hoàn tất thao tác.
- Dùng một DTO khác cho audience hoặc quyền khác.

Không tùy tiện đổi giữa missing và null. Client có thể diễn giải hai trạng thái khác nhau; đôi khi việc biết field tồn tại nhưng bị ẩn cũng tiết lộ metadata. Với field nhạy cảm, bỏ field hoàn toàn thường phù hợp hơn nếu hợp đồng cho phép.

Không trả placeholder như "***" cho secret nếu client không cần biết secret field tồn tại. Không trả giá trị đã mask nhưng vẫn lộ độ dài hoặc một phần nội dung trừ khi sản phẩm có yêu cầu rõ.

## 4. Nested object và collection cũng phải được lọc

Một response có thể không lộ field nhạy cảm ở root nhưng lại lộ qua object lồng nhau.

Ví dụ:

~~~json
{
  "id": "order_100",
  "status": "paid",
  "customer": {
    "id": "usr_1042",
    "displayName": "An",
    "email": "an@example.test",
    "internalRiskScore": 87
  },
  "items": [
    {
      "productId": "prd_7",
      "name": "Keyboard",
      "supplierCost": 42
    }
  ]
}
~~~

Endpoint chi tiết đơn hàng có thể cần customer displayName và product name, nhưng không cần internalRiskScore hoặc supplierCost.

Quy tắc:

- Mỗi nested object có DTO riêng.
- Mỗi phần tử trong collection phải qua mapper/policy tương ứng.
- Không serialize quan hệ ORM tự động.
- Không trả toàn bộ child entity vì parent đã được phép đọc.
- Kiểm tra field trong pagination metadata, aggregate và expanded relation.
- Giới hạn depth và số lượng quan hệ được expand.

### 4.1 Mapper cho nested response

~~~ts
type OrderResponse = {
  id: string;
  status: string;
  customer: {
    id: string;
    displayName: string;
  };
  items: Array<{
    productId: string;
    name: string;
    quantity: number;
  }>;
};

function toOrderResponse(order: OrderEntity): OrderResponse {
  return {
    id: order.id,
    status: order.status,
    customer: {
      id: order.customer.id,
      displayName: order.customer.displayName
    },
    items: order.items.map((item) => ({
      productId: item.product.id,
      name: item.product.name,
      quantity: item.quantity
    }))
  };
}
~~~

Ví dụ này không trả supplierCost, customer email hoặc các field nội bộ. Nếu một số caller được phép xem thêm field, dùng policy và DTO variant có tên rõ thay vì serialize entity.

### 4.2 Collection và pagination

Response list cần lọc từng item trước khi serialize. Không chỉ lọc một record mẫu hoặc field root.

Ngoài items, xem xét:

- totalCount có tiết lộ số lượng tài nguyên của tenant khác không?
- nextCursor có chứa ID hoặc metadata nội bộ không?
- facets và aggregate có phản ánh dữ liệu mà caller không được phép xem không?
- error item trong bulk response có chứa raw input hoặc internal key không?
- include/expand có mở rộng quan hệ ngoài quyền không?

Pagination query và aggregate phải áp dụng cùng tenant/authorization scope với danh sách item. Không lọc item sau khi đã tính totalCount trên toàn bộ dữ liệu nếu count đó cũng nhạy cảm.

## 5. Không serialize trực tiếp ORM entity

Nhiều ORM hoặc framework có thể tự serialize enumerable properties, relation, getter hoặc field được đánh dấu expose. Hành vi phụ thuộc thư viện và cấu hình.

Các rủi ro:

- Field mới tự xuất hiện khi entity được mở rộng.
- Lazy relation gây truy vấn ngoài dự kiến hoặc lộ thêm object.
- Getter thực hiện tính toán hoặc truy cập dữ liệu nội bộ.
- Decorator hoặc serialization group cấu hình sai.
- Entity chứa circular reference hoặc metadata ORM.
- Field có thể bị thêm vào JSON qua toJSON hoặc custom serializer.
- Object spread copy cả thuộc tính không cần thiết.

Cách an toàn là map sang DTO tường minh trước khi gọi response serializer. Nếu dùng serializer framework có groups/expose decorators, coi cấu hình đó là security policy và kiểm thử ở runtime. Không dựa vào decorator đơn lẻ mà không kiểm tra inheritance, nested transformation và default exposure.

### 5.1 Projection ngay từ database

Nếu endpoint chỉ cần ba field, có thể chọn đúng ba field trong query:

~~~ts
const user = await prisma.user.findUnique({
  where: { id: userId },
  select: {
    id: true,
    displayName: true,
    avatarUrl: true
  }
});
~~~

Projection giảm dữ liệu nội bộ được tải vào tầng response và giảm nguy cơ vô tình trả field khác. Tuy nhiên, query projection không thay authorization. Điều kiện truy vấn vẫn phải giới hạn tenant/owner và caller phải được phép đọc tài nguyên.

Không chọn field nhạy cảm rồi hy vọng mapper sẽ luôn bỏ nó nếu không có lý do nghiệp vụ. Data minimization ở database, service và response giúp giảm sai sót.

## 6. Field-level authorization không phải chỉ là role check

Một role có thể chứa nhiều quyền khác nhau. Nếu code chỉ kiểm tra role === "admin", policy dễ trở nên thô và khó mở rộng.

Ưu tiên quyền theo hành động hoặc policy:

- account:read-public-profile
- account:read-email
- account:read-security-state
- order:read-financial-details
- support:read-internal-note

Tên quyền là ví dụ; mô hình thực tế cần phù hợp với hệ thống. Quyền có thể phụ thuộc:

- Vai trò.
- Chủ sở hữu.
- Tenant hoặc organization.
- Quan hệ giữa viewer và object.
- Trạng thái tài nguyên.
- Mục đích sử dụng.
- Ngữ cảnh hỗ trợ hoặc điều tra được cấp quyền.
- Thời hạn và phạm vi của quyền tạm thời.

Không cho client truyền permissions hoặc roles để quyết định response. Server lấy identity từ session/token đã xác thực và tính policy từ nguồn đáng tin cậy.

### 6.1 Tránh quyền quá rộng cho endpoint quản trị

Endpoint quản trị có thể cần field nội bộ, nhưng không có nghĩa mọi admin đều cần mọi field. Chia quyền theo nhiệm vụ và chỉ trả field tối thiểu.

Ví dụ:

- Support agent có thể xem trạng thái giao hàng và email đã mask.
- Fraud analyst có thể xem risk indicator theo case được phân công.
- System administrator có thể quản lý cấu hình nhưng không cần xem nội dung riêng tư.
- Auditor có thể xem audit metadata nhưng không cần secret hoặc credential.

Tách quyền xem field khỏi quyền thay đổi field. Có quyền cập nhật trạng thái không nhất thiết có quyền đọc toàn bộ metadata nhạy cảm.

## 7. Response filtering trong multi-tenant system

Trong hệ thống multi-tenant, mỗi object và property có thể thuộc phạm vi tenant. Rò rỉ thường xảy ra khi response lấy relation hoặc aggregate ngoài tenant hiện tại.

Cần bảo đảm:

- Query lọc theo tenant scope đã xác thực.
- Nested relation cũng được giới hạn tenant.
- Không dùng tenantId từ request làm bằng chứng caller thuộc tenant đó.
- DTO không chứa internal tenant metadata nếu client không cần.
- Search result, count, export và bulk response dùng cùng policy.
- Cache key và ETag không trộn dữ liệu giữa tenant.
- Background job và webhook cũng áp dụng output filtering.

Một query lấy order theo ID rồi serialize cả customer và supplier có thể kéo dữ liệu từ quan hệ khác tenant nếu quan hệ không được kiểm tra. Authorization phải đi theo toàn bộ object graph mà response mở rộng.

### 7.1 Không biến ẩn field thành rò rỉ existence

Có trường hợp caller không được biết một object hoặc property có tồn tại hay không. Nếu API trả lỗi khác nhau cho object không tồn tại và object tồn tại nhưng bị cấm, response có thể tạo oracle để dò ID hoặc trạng thái.

Theo threat model, có thể dùng phản hồi thống nhất như 404 cho tài nguyên không được phép tiết lộ. Quyết định này cần nhất quán với hợp đồng API, audit và UX. Không dùng một quy tắc chung cho mọi hệ thống mà không đánh giá thông tin bị lộ.

## 8. Response schema và hợp đồng API

Mỗi endpoint nên có response schema rõ ràng. Schema mô tả field, kiểu, nullability, format và quan hệ lồng nhau được phép trả.

Ví dụ:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "displayName"],
  "properties": {
    "id": {
      "type": "string"
    },
    "displayName": {
      "type": "string",
      "maxLength": 80
    },
    "avatarUrl": {
      "type": ["string", "null"],
      "format": "uri"
    }
  }
}
~~~

Schema strict với additionalProperties false giúp phát hiện field ngoài hợp đồng trong test hoặc contract validation. Tuy nhiên, schema không tự lọc dữ liệu nếu ứng dụng vẫn serialize entity rồi bỏ qua validation. Tạo DTO trước, sau đó kiểm tra response theo schema.

### 8.1 Versioning và thay đổi response

Khi thêm field mới:

- Xác định field có công khai cho mọi caller hay chỉ một số quyền.
- Cập nhật DTO và schema theo version.
- Đánh giá backward compatibility.
- Không vô tình mở rộng field trong response chung.
- Kiểm thử client cũ và client mới.
- Không đưa field nội bộ vào response chỉ vì model database vừa thêm thuộc tính.

Field mới không mặc nhiên an toàn để công khai. Review bảo mật cần xem data classification, audience và purpose.

## 9. Serialization không phải response filtering

JSON.stringify hoặc serializer framework chuyển object thành JSON. Nó không tự biết field nào được phép tiết lộ.

Các cơ chế có thể gây hiểu nhầm:

- JSON.stringify bỏ qua một số giá trị như undefined, nhưng không phải policy bảo mật.
- toJSON có thể thay đổi representation, nhưng không nên là lớp duy nhất quyết định quyền.
- Decorator exclude/expose phụ thuộc cấu hình và inheritance.
- ORM select chỉ có tác dụng nếu query thật sự giới hạn field.
- Field private trong TypeScript không có nghĩa dữ liệu không thể xuất hiện trong object runtime.
- Minification không làm field biến mất khỏi response.

Thứ tự đúng:

1. Xác thực caller.
2. Lấy object trong tenant/owner scope.
3. Kiểm tra quyền đọc object.
4. Chọn field theo policy.
5. Tạo DTO mới.
6. Kiểm tra response schema nếu có.
7. Serialize bằng JSON serializer chuẩn.
8. Gửi response với header và cache policy phù hợp.

Không serialize entity rồi dùng một bộ lọc chuỗi JSON để xóa tên field. Filtering phải diễn ra trên cấu trúc dữ liệu trước serialization.

## 10. Các đường rò rỉ ngoài response body chính

Field nội bộ có thể lộ qua nhiều response path:

- Error response và validation detail.
- Debug endpoint, health endpoint hoặc diagnostics.
- Header như Location, Link hoặc custom metadata.
- GraphQL resolver và nested field.
- WebSocket message hoặc server-sent event.
- Export CSV/PDF.
- Webhook payload.
- Bulk operation result.
- Pagination cursor và aggregate.
- Cache response, ETag hoặc metadata.
- Search suggestion và autocomplete.
- File metadata và Content-Disposition filename.

Lập danh sách mọi đường xuất dữ liệu, không chỉ REST JSON endpoint. Cùng một DTO có thể được tái sử dụng ở nhiều transport nhưng policy audience cần được đánh giá cho từng nơi.

### 10.1 Error response

Không trả stack trace, SQL, filesystem path, token hoặc object nội bộ trong lỗi.

Ví dụ response lỗi an toàn:

~~~json
{
  "code": "request_failed",
  "message": "Không thể hoàn tất yêu cầu.",
  "requestId": "req_82b1d4"
}
~~~

Chi tiết kỹ thuật được ghi trong log nội bộ có kiểm soát, gắn requestId. Không nhúng nguyên exception object vào response.

### 10.2 Export và webhook

Export thường chứa nhiều record và field hơn API màn hình. Dùng export DTO riêng, kiểm tra quyền cho từng cột và áp dụng tenant scope trước khi tạo file.

Webhook payload cũng là output gửi tới hệ thống khác. Chỉ gửi field được thỏa thuận trong event schema. Không serialize nguyên database entity vào webhook chỉ vì consumer là hệ thống nội bộ hoặc đối tác tin cậy.

## 11. GraphQL và field selection

GraphQL cho phép client chọn field trong query, nhưng selection set không phải authorization policy. Nếu resolver trả object nội bộ hoặc nested resolver không kiểm tra quyền, client có thể yêu cầu field nhạy cảm.

Cần:

- Kiểm tra quyền ở resolver hoặc data access layer theo object/property.
- Không expose field nhạy cảm chỉ vì nó có trong model.
- Kiểm tra nested relation và resolver riêng.
- Giới hạn depth, complexity và số lượng item.
- Không cho alias hoặc fragment bypass policy.
- Giữ tenant scope trong data loader và batch resolver.
- Kiểm thử introspection/schema exposure theo policy.

Nếu field chỉ dành cho admin, resolver phải kiểm tra quyền của caller ngay cả khi client tự viết query. Ẩn field khỏi UI hoặc không dùng field trong frontend không phải biện pháp bảo vệ.

## 12. Cache, ETag và response variation

Response khác nhau theo user, role hoặc tenant có thể bị rò rỉ nếu cache không phân tách đúng.

Ví dụ user A được phép xem email, user B chỉ được xem tên. Nếu CDN hoặc reverse proxy cache response của A rồi trả cho B theo cùng URL mà không có cache key phù hợp, email có thể bị lộ.

Quy tắc:

- Response cá nhân hoặc phụ thuộc quyền thường cần private hoặc no-store theo yêu cầu.
- Không dùng shared cache cho response có dữ liệu theo user nếu cache key không phân tách an toàn.
- Vary header phải phản ánh các yếu tố thực sự làm thay đổi representation nếu dùng shared cache.
- Không dựa vào Vary: Cookie một cách máy móc mà không hiểu cache/CDN behavior.
- ETag phải gắn với representation và quyền phù hợp.
- Khi quyền thay đổi, cache cần được vô hiệu hóa hoặc hết hạn theo policy.
- Không để conditional request tiết lộ representation mà caller không còn quyền đọc.

Kiểm thử qua CDN/reverse proxy, không chỉ test trực tiếp application server. Cache có thể là một đường rò rỉ dù mapper đã đúng.

## 13. Log, telemetry và tracing cũng là output

Response filtering không kết thúc ở HTTP body. Dữ liệu có thể được gửi sang logging, monitoring, analytics hoặc tracing.

Không log mặc định:

- Password, password hash hoặc reset token.
- Session cookie, bearer token hoặc API key.
- Payment credential hoặc dữ liệu nhạy cảm.
- Internal note hoặc risk indicator không cần cho vận hành.
- Toàn bộ request/response body.
- Field cá nhân vượt quá mục đích quan sát.

Dùng allowlist field log, redaction và retention policy. Structured logging giúp kiểm soát từng thuộc tính. Kiểm tra cả trace attributes, exception context và telemetry exporter.

Không cho client tự gửi field có tên giống internal log metadata rồi ghi thẳng vào log. Dữ liệu log cũng cần giới hạn kích thước và xử lý control characters.

## 14. Ví dụ endpoint dùng DTO allowlist

Giả sử endpoint trả hồ sơ tài khoản. Chủ tài khoản được xem email; người xem công khai chỉ được xem tên và avatar.

~~~ts
type UserEntity = {
  id: string;
  tenantId: string;
  displayName: string;
  avatarUrl: string | null;
  email: string;
  passwordHash: string;
  resetToken: string | null;
  internalNote: string | null;
};

type PublicProfileResponse = {
  id: string;
  displayName: string;
  avatarUrl: string | null;
};

type OwnProfileResponse = PublicProfileResponse & {
  email: string;
};

async function getProfile(
  targetUserId: string,
  viewer: AuthenticatedViewer
): Promise<PublicProfileResponse | OwnProfileResponse> {
  const user = await userRepository.findById(targetUserId);

  if (!user || user.tenantId !== viewer.tenantId) {
    throw new NotFoundError();
  }

  const canReadObject =
    viewer.userId === user.id ||
    viewer.permissions.has("profile:read");

  if (!canReadObject) {
    throw new NotFoundError();
  }

  const base: PublicProfileResponse = {
    id: user.id,
    displayName: user.displayName,
    avatarUrl: user.avatarUrl
  };

  if (viewer.userId === user.id) {
    return {
      ...base,
      email: user.email
    };
  }

  return base;
}
~~~

Trong ví dụ:

- Tenant scope được kiểm tra trước khi trả dữ liệu.
- Object-level authorization được đánh giá.
- Response được tạo từ allowlist.
- passwordHash, resetToken và internalNote không bao giờ được copy.
- Email chỉ xuất hiện trong response của chính chủ tài khoản.

Nếu endpoint cần trả nhiều loại response, có thể dùng mapper riêng cho từng audience. Không trả một object lớn rồi yêu cầu frontend tự ẩn field.

## 15. Kiểm thử response filtering

Kiểm thử phải chứng minh field bị cấm không xuất hiện ở mọi cấp và mọi đường response.

### 15.1 Ma trận theo caller và field

| Caller | Public profile | Email | Internal note | Security metadata |
|---|---|---|---|---|
| Anonymous | Có thể xem | Không | Không | Không |
| User là owner | Có | Có nếu hợp đồng cho phép | Không | Chỉ field được phép |
| User cùng tenant | Theo policy | Thường không | Không | Không |
| User tenant khác | Không | Không | Không | Không |
| Support agent | Theo nhiệm vụ | Có thể masked | Chỉ khi được cấp quyền | Theo case |
| Security admin | Theo quyền chuyên biệt | Theo policy | Theo policy | Theo quyền chuyên biệt |

Ma trận thực tế phải lấy từ policy của sản phẩm. Không dùng role name làm bằng chứng duy nhất; cần test ownership, tenant và resource state.

### 15.2 Test field absence

Không chỉ kiểm tra field được phép có mặt. Cần assert field cấm vắng mặt:

~~~ts
expect(response.body).toEqual({
  id: "usr_1042",
  displayName: "An",
  avatarUrl: null
});

expect(response.body).not.toHaveProperty("passwordHash");
expect(response.body).not.toHaveProperty("resetToken");
expect(response.body).not.toHaveProperty("internalNote");
~~~

Với nested object:

~~~ts
expect(response.body.customer).not.toHaveProperty("riskScore");
expect(response.body.items[0]).not.toHaveProperty("supplierCost");
~~~

Kiểm tra cả trường hợp null, undefined, field mới được thêm vào entity và relation được lazy-load.

### 15.3 Integration và contract test

- Gọi endpoint thật với từng role/owner/tenant.
- Kiểm tra response sau middleware, interceptor và serializer.
- Kiểm tra error response, pagination, export và bulk endpoint.
- Kiểm tra GraphQL nested resolver nếu có.
- Kiểm tra cache/CDN không trộn representation.
- Kiểm tra webhook và event schema.
- So sánh response với JSON Schema/OpenAPI contract.
- Dùng fixture có secret giả để phát hiện accidental exposure.
- Chạy test khi entity được thêm field mới.
- Đảm bảo không có response nào chứa token hoặc credential pattern.

Snapshot test có thể hữu ích nhưng không thay thế assertion bảo mật. Snapshot cập nhật tự động có thể vô tình chấp nhận field nhạy cảm mới. Cần test cấm field rõ ràng và review mọi thay đổi schema.

## 16. Các lỗi triển khai thường gặp

- **Serialize trực tiếp entity:** field nội bộ tự xuất hiện trong JSON.
- **Dùng denylist rồi xóa vài field:** bỏ sót thuộc tính mới.
- **Ẩn field ở frontend:** dữ liệu vẫn đã gửi tới browser.
- **Cho rằng JSON.stringify tự lọc:** serializer chỉ chuyển object thành JSON.
- **Chỉ kiểm tra root object:** nested relation vẫn rò rỉ.
- **Cho phép đọc object rồi trả mọi property:** bỏ qua field-level authorization.
- **Tin role do client gửi:** caller có thể tự nâng quyền.
- **Chỉ lọc list item nhưng không lọc totalCount/facets:** aggregate có thể lộ dữ liệu.
- **Dùng cùng DTO cho public và admin:** dễ trả quá nhiều hoặc thiếu policy.
- **Dựa vào decorator mà không test:** inheritance và nested serialization có thể khác dự kiến.
- **Không giới hạn GraphQL resolver:** client có thể yêu cầu field ẩn.
- **Không phân tách cache theo quyền:** response của user này có thể được trả cho user khác.
- **Log toàn bộ response:** field nhạy cảm vẫn rời khỏi service.
- **Không test error/export/webhook:** các đường output phụ có thể bỏ qua mapper chính.

## 17. Checklist trước khi phát hành

- [ ] Mỗi endpoint có response DTO hoặc projection rõ ràng.
- [ ] Không serialize trực tiếp database entity/domain object.
- [ ] Mapper dùng allowlist, không copy-all rồi delete field.
- [ ] Object-level authorization được kiểm tra trước khi trả dữ liệu.
- [ ] Property-level authorization được áp dụng theo caller và mục đích.
- [ ] Roles/permissions lấy từ server-side identity và policy đáng tin cậy.
- [ ] Nested object, array item và expanded relation có DTO riêng.
- [ ] Pagination metadata, aggregate và cursor không lộ dữ liệu ngoài scope.
- [ ] Query projection chỉ lấy field cần thiết khi phù hợp.
- [ ] JSON Schema/OpenAPI mô tả response contract và được kiểm thử.
- [ ] Serializer, decorator và toJSON không tự mở rộng field.
- [ ] Error response không chứa stack trace, SQL, token hoặc internal path.
- [ ] GraphQL, WebSocket, export và webhook có output policy riêng.
- [ ] Cache/ETag/CDN không trộn response theo user, role hoặc tenant.
- [ ] Log, tracing và analytics dùng allowlist/redaction.
- [ ] Có test field absence ở root và nested object.
- [ ] Có test role, owner, tenant và trạng thái tài nguyên.
- [ ] Có regression test khi entity/schema thêm field mới.
- [ ] Không có credential hoặc internal field trong response thực tế.

## Kết luận

Response filtering ngăn dữ liệu nội bộ rời khỏi server bằng cách chọn rõ field được phép trả cho từng endpoint và caller. Hãy tạo DTO mới theo allowlist, kiểm tra quyền đọc object và property, lọc nested object/collection, rồi mới serialize. Không serialize trực tiếp entity, không dựa vào frontend để ẩn field và không dùng denylist dễ lỗi thời. Kiểm tra cả response phụ như error, export, GraphQL, webhook, cache và log. Test phải xác nhận field nhạy cảm vắng mặt ở mọi cấp, kể cả khi model được mở rộng. Giữ output tối thiểu theo mục đích giúp giảm rò rỉ dữ liệu và làm hợp đồng API rõ ràng hơn.
