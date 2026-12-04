# Ngăn truy cập chéo tenant khi token vẫn hợp lệ

Trong một hệ thống multi-tenant, nhiều tổ chức cùng sử dụng một ứng dụng và một hạ tầng API. Access token của người dùng có thể được ký hợp lệ, chưa hết hạn và có scope phù hợp, nhưng request vẫn không được phép đọc dữ liệu của tenant khác. Chữ ký token chứng minh token được phát hành bởi issuer tin cậy và chưa bị thay đổi; nó không tự chứng minh người gọi được truy cập mọi tenant hoặc mọi bản ghi.

Với OAuth 2.0 và OpenID Connect (OIDC), hệ thống cần kết hợp xác minh token với kiểm tra tenant context, membership, quyền nghiệp vụ và quyền trên từng đối tượng. Bài học tập trung vào cách ràng buộc token với tenant đang hoạt động và giữ ranh giới tenant xuyên suốt API, cơ sở dữ liệu, cache, hàng đợi và tác vụ nền.

## 1. Vì sao token hợp lệ vẫn có thể gây truy cập chéo tenant?

Giả sử người dùng `user-17` là thành viên của hai tenant `northwind` và `contoso`. Ứng dụng đăng nhập thành công và nhận access token có chữ ký hợp lệ. Khi người dùng đang làm việc trong `northwind`, frontend gửi request lấy đơn hàng. Nếu API chỉ xác minh chữ ký, thời hạn và scope `orders:read`, rồi truy vấn `GET /orders/contoso-order-91` mà không kiểm tra tenant sở hữu đơn hàng, người dùng có thể đọc dữ liệu của `contoso`.

Đây là lỗi phân quyền ở cấp tenant hoặc đối tượng, thường liên quan đến Insecure Direct Object Reference (IDOR) hay Broken Object Level Authorization (BOLA). Token hợp lệ chỉ xác thực credential và một số quyền tổng quát; ứng dụng vẫn phải xác định tài nguyên thuộc tenant nào và principal có quyền trên tài nguyên đó hay không.

Một số nguyên nhân phổ biến:

- API tin `tenant_id` do frontend gửi trong query, path hoặc header mà không đối chiếu với ngữ cảnh đã xác minh.
- Token chỉ có scope chung như `orders:read`, không gắn với tenant cụ thể; API dùng scope như bằng chứng đủ để truy cập mọi tenant.
- Người dùng là thành viên nhiều tenant nhưng ứng dụng không ràng buộc request với tenant đã được chọn.
- Truy vấn dữ liệu theo `resource_id` mà quên điều kiện tenant.
- Cache, queue hoặc tác vụ nền dùng khóa không bao gồm tenant ID, khiến dữ liệu hoặc công việc của tenant này bị dùng nhầm cho tenant khác.
- Dịch vụ nội bộ tin header tenant do gateway hoặc client truyền mà không xác minh nguồn và tính toàn vẹn.

## 2. Các lớp danh tính và quyền trong hệ thống multi-tenant

Một request multi-tenant có nhiều khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Issuer (`iss`) | Authorization server phát hành token | `https://identity.example.com/` |
| Subject (`sub`) | Người dùng hoặc workload mà token đại diện | `user-17` |
| Client (`client_id`) | Ứng dụng yêu cầu token | `web-console` |
| Tenant | Tổ chức hoặc vùng dữ liệu mà request đang thao tác | `northwind` |
| Audience (`aud`) | Resource server được phép nhận token | `https://api.example.com/orders` |
| Scope/permission | Loại thao tác được cấp | `orders:read` |
| Resource/object | Bản ghi hoặc tài nguyên cụ thể | `order-91` thuộc `northwind` |

Không nên đồng nhất các giá trị này. `sub` định danh chủ thể trong phạm vi issuer; tenant định danh không gian dữ liệu; `client_id` định danh ứng dụng; `aud` xác định API nhận token; scope mô tả quyền ở mức API. Quyền truy cập cuối cùng còn phụ thuộc membership và chính sách đối với đối tượng cụ thể.

Ví dụ, `user-17` có thể là thành viên của cả `northwind` và `contoso`, nhưng token hiện tại chỉ được cấp cho tenant `northwind`. API không được tự chuyển tenant sang `contoso` chỉ vì người dùng có membership ở đó. Người dùng phải thực hiện quy trình chọn/chuyển tenant đã được ứng dụng và authorization server hỗ trợ, sau đó API phải kiểm tra tenant context của token mới.

## 3. Xác minh token trước khi đọc tenant claim

Tenant claim chỉ đáng tin sau khi resource server xác minh token theo đúng profile. Với JWT access token, API cần kiểm tra tối thiểu:

1. Chữ ký hợp lệ bằng khóa của issuer đã cấu hình tin cậy.
2. Thuật toán ký thuộc allowlist; không lấy nguồn khóa tùy ý từ header token.
3. `iss` khớp chính xác issuer dự kiến.
4. `aud` chứa resource server hiện tại.
5. `exp`, `nbf` nếu có và các quy tắc thời gian được thỏa mãn.
6. Token là access token theo profile mà API chấp nhận, không phải ID Token được gửi nhầm.
7. Scope hoặc permission cần thiết cho endpoint được cấp.

Sau các bước này, API mới đọc claim tenant đã được ký và xác minh. Không giải mã payload rồi dùng `tenant_id` trước khi xác minh chữ ký. Một JWT có thể được tạo tùy ý; Base64URL decoding không phải xác thực.

Nếu dùng token opaque, resource server cần introspection hoặc cơ chế tra cứu tin cậy để xác nhận token active và lấy metadata được phép. `active: true` vẫn không tự cấp quyền truy cập tenant. API phải kiểm tra audience, scope, tenant context và quyền đối tượng theo hợp đồng riêng.

## 4. Ràng buộc token với tenant context

Hệ thống cần một quy tắc rõ ràng để xác định token đại diện cho tenant nào trong request hiện tại. Có thể sử dụng một claim riêng được authorization server phát hành, ví dụ `tenant_id` hoặc claim có namespace:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-17",
  "aud": "https://api.example.com/orders",
  "client_id": "web-console",
  "scope": "orders:read orders:create",
  "https://api.example.com/claims/tenant_id": "northwind",
  "exp": 1796386600
}
```

Đây là ví dụ claim mở rộng, không phải tên claim tiêu chuẩn OAuth/OIDC. Issuer và resource server phải thống nhất tên, kiểu dữ liệu, ý nghĩa và phạm vi của claim trong hợp đồng. Không tự suy tenant từ email domain, tên hiển thị hoặc một header chưa được xác thực.

Một tenant context an toàn cần trả lời:

- Tenant nào được token đại diện trong giao dịch này?
- Subject có membership còn hiệu lực trong tenant đó không?
- Client hoặc workload này có được phép hoạt động trong tenant đó không?
- Scope và quyền có cho phép thao tác đang yêu cầu không?
- Đối tượng cụ thể có thuộc tenant context đó không?

API có thể nhận tenant ID trong route, ví dụ `/tenants/northwind/orders`, để chỉ rõ tài nguyên được yêu cầu. Tuy nhiên, giá trị trong route là input do client cung cấp, không phải bằng chứng quyền truy cập. API phải so sánh nó với tenant context đã xác minh và kiểm tra membership/policy. Nếu route tenant khác tenant được ràng buộc trong token, request phải bị từ chối trừ khi mô hình authorization cho phép rõ ràng một phạm vi đa tenant.

### Tenant claim đơn và token đa tenant

Với nhiều ứng dụng, cách đơn giản và dễ kiểm soát là mỗi access token gắn với một tenant context. Khi người dùng chuyển tenant, client thực hiện quy trình cấp token phù hợp để nhận token có tenant context mới. Điều này giảm sự mơ hồ khi resource server xử lý request.

Một số hệ thống có thể cấp token chứa danh sách tenant hoặc quyền đa tenant. Nếu chọn mô hình đó, token phải biểu diễn rõ tập tenant được phép và phạm vi quyền cho từng tenant. API phải kiểm tra tenant đích nằm trong tập được cấp và không được suy ra rằng membership ở một tenant đồng nghĩa quyền ở tất cả tenant. Token đa tenant cũng làm tăng tác động khi bị lộ và khiến cache, audit, thu hồi phức tạp hơn.

## 5. Membership và quyền phải được kiểm tra theo tenant

Một subject có thể có vai trò khác nhau ở từng tenant. Ví dụ, cùng một người dùng là `tenant_admin` trong `northwind`, `viewer` trong `contoso` và không có quyền trong `fabrikam`. Vì vậy, role toàn cục trong token không đủ để quyết định quyền trong từng tenant nếu hệ thống có membership theo tenant.

Mô hình dữ liệu membership minh họa:

| user_id | tenant_id | role | status |
|---|---|---|---|
| `user-17` | `northwind` | `tenant_admin` | `active` |
| `user-17` | `contoso` | `viewer` | `active` |
| `user-17` | `fabrikam` | `editor` | `suspended` |

Khi nhận request trong tenant `northwind`, API phải xác định principal từ token đã xác minh, sau đó kiểm tra membership của `(issuer, subject, tenant)` và trạng thái hiện tại theo chính sách. Không lấy role do frontend gửi hoặc chỉ kiểm tra một role toàn cục trong token.

Có thể dùng role/scope trong token để giảm số lần tra cứu, nhưng cần cân nhắc độ trễ khi quyền thay đổi. Nếu một người dùng vừa bị gỡ khỏi tenant hoặc bị hạ quyền, token cũ có thể vẫn chứa claim trước đó cho đến khi hết hạn. Với thao tác nhạy cảm, hệ thống có thể cần kiểm tra membership hiện tại, version quyền, introspection, revocation hoặc TTL ngắn để giảm cửa sổ sử dụng quyền cũ.

Quy tắc quyết định nên kết hợp:

```text
allow(request) =
    valid_access_token
    AND expected_issuer
    AND expected_audience
    AND token_tenant == requested_tenant
    AND active_membership(subject, requested_tenant)
    AND required_scope_granted
    AND object_belongs_to_tenant(resource, requested_tenant)
    AND business_policy_allows(subject, action, resource)
```

Đây là mô hình logic khái niệm. Tùy hệ thống, có thể có thêm actor/workload policy, điều kiện thiết bị, consent, thời gian hoặc sender constraint. Mọi điều kiện bắt buộc phải được đánh giá tại phía tin cậy.

## 6. Kiểm tra tenant ở cấp đối tượng: chống IDOR/BOLA

Lỗi cross-tenant thường xảy ra khi API kiểm tra quyền ở cấp endpoint nhưng quên kiểm tra bản ghi cụ thể. Ví dụ endpoint yêu cầu `orders:read`, sau đó thực hiện:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id;
```

Truy vấn này chỉ lọc theo `order_id`. Nếu người dùng thay ID trong URL thành đơn hàng của tenant khác, API có thể trả dữ liệu dù token hoàn toàn hợp lệ.

Truy vấn an toàn hơn phải ràng buộc tenant ngay trong điều kiện truy xuất:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :authorized_tenant_id;
```

`authorized_tenant_id` phải được lấy từ tenant context đã xác minh và policy đã kiểm tra, không lấy trực tiếp từ body hoặc query string. Việc lọc ngay trong truy vấn giúp tránh tình huống tải bản ghi trước rồi quên kiểm tra tenant ở một nhánh xử lý khác.

Khi tạo dữ liệu, tenant ID cũng phải được gán từ context đáng tin cậy:

```text
function createOrder(request, principal, tenantContext):
    require(principal.hasScope("orders:create"))
    require(tenantContext.isActiveMember(principal.subject))

    order = new Order(
        tenant_id = tenantContext.tenantId,
        customer_id = validateCustomerInTenant(request.customerId, tenantContext),
        items = validateItemsInTenant(request.items, tenantContext)
    )
    save(order)
```

Không nhận `tenant_id` từ payload rồi lưu thẳng. Nếu API cần client chỉ định tenant, phải kiểm tra tenant đó được phép theo token và membership trước khi tạo bản ghi. Mọi quan hệ như customer, product, invoice và attachment cũng cần được kiểm tra cùng tenant; một order thuộc tenant đúng nhưng tham chiếu customer ở tenant khác vẫn là lỗi cô lập dữ liệu.

## 7. Giữ tenant boundary ở database

Kiểm tra ở tầng API là cần thiết nhưng có thể bị bỏ sót khi thêm endpoint hoặc truy vấn mới. Database có thể cung cấp lớp bảo vệ bổ sung.

### Shared database, shared schema

Nhiều tenant dùng chung bảng và mỗi bảng dữ liệu tenant-scoped có `tenant_id`. Cách này tiết kiệm hạ tầng nhưng đòi hỏi mọi truy vấn đọc/ghi đều có điều kiện tenant. Nên:

- Có `tenant_id` trong mọi bảng chứa dữ liệu tenant-scoped.
- Tạo index kết hợp phù hợp, ví dụ `(tenant_id, order_id)`.
- Dùng foreign key hoặc constraint để quan hệ giữa các bản ghi không nối nhầm tenant.
- Áp dụng Row-Level Security (RLS) nếu database hỗ trợ và mô hình vận hành phù hợp.
- Đặt tenant context theo transaction và reset context khi connection được trả về connection pool.
- Kiểm thử truy vấn raw SQL, batch job, migration và báo cáo ngoài ORM.

### Shared database, schema riêng

Mỗi tenant có schema riêng trong cùng database. Cách này tạo một mức phân tách namespace, nhưng ứng dụng vẫn cần xác định đúng schema từ tenant context đáng tin cậy. Không ghép schema name từ input chưa xác thực; dùng mapping cấu hình và kiểm tra quyền trước khi chọn schema.

### Database riêng cho từng tenant

Mỗi tenant có database hoặc cluster riêng, tạo ranh giới mạnh hơn nhưng tăng chi phí vận hành, migration, backup, monitoring và quản lý kết nối. Service phải xác định đúng database từ mapping đáng tin cậy, không để client chỉ định connection string hoặc database tùy ý.

Không có một mô hình lưu trữ duy nhất phù hợp mọi hệ thống. Dù chọn mô hình nào, API vẫn phải xác minh principal, tenant context và quyền nghiệp vụ; database isolation là lớp bổ sung, không thay thế xác thực và authorization.

## 8. Row-Level Security và transaction context

Với shared schema, Row-Level Security có thể buộc mọi truy vấn chỉ nhìn thấy các hàng thuộc tenant context hiện tại. Ví dụ khái niệm trong PostgreSQL:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_orders
ON orders
USING (tenant_id = current_setting('app.tenant_id')::text)
WITH CHECK (tenant_id = current_setting('app.tenant_id')::text);
```

Ứng dụng thiết lập `app.tenant_id` sau khi xác minh token và membership, trong cùng transaction với các truy vấn nghiệp vụ. Đây là ví dụ minh họa; cần cấu hình role database, quyền owner/bypass RLS, xử lý khi setting chưa được đặt và reset context đúng cách. Một role có quyền bypass RLS hoặc bảng không bật policy có thể làm mất lớp bảo vệ.

Với connection pool, một kết nối có thể được tái sử dụng cho request của tenant khác. Nếu session variable còn sót lại, request sau có thể chạy dưới tenant context trước. Hãy dùng transaction-scoped setting hoặc cơ chế reset chắc chắn khi kết thúc transaction; nếu không thiết lập được tenant context, truy vấn phải thất bại an toàn.

Không cho phép một request tự đặt database session variable thành tenant tùy ý trước khi authorization hoàn tất. Giá trị phải được tạo từ context đã xác minh ở backend, không phải từ header hoặc body do client kiểm soát.

## 9. Tenant isolation trong cache, queue và tác vụ nền

Ranh giới tenant không kết thúc ở database. Nhiều lỗi cross-tenant xuất hiện ở cache, object storage, message broker, search index và background worker.

### Cache

Cache key phải chứa tenant context khi dữ liệu phụ thuộc tenant. Ví dụ:

```text
orders:{tenant_id}:{order_id}
tenant-config:{tenant_id}
permissions:{issuer}:{subject}:{tenant_id}:{policy_version}
```

Nếu cache chỉ dùng `order_id`, hai tenant có thể vô tình đọc cùng entry khi ID bị trùng hoặc khi namespace không toàn cục. Cache permission cũng cần tính đến tenant, issuer, subject và phiên bản policy. Khi membership hoặc quyền thay đổi, phải có chiến lược invalidation phù hợp.

Không dùng tenant ID do client gửi làm cache namespace trước khi xác minh quyền. Nếu cache key được tạo từ tenant context chưa tin cậy, attacker có thể thử truy cập key của tenant khác.

### Queue và event

Message hoặc event nội bộ cần mang tenant context đã được xác minh cùng correlation ID và định danh nghiệp vụ cần thiết. Consumer phải xác minh nguồn message, schema và tenant/resource mapping; không tin `tenant_id` trong payload chỉ vì message đến từ broker.

Ví dụ event:

```json
{
  "event_type": "order.created",
  "tenant_id": "northwind",
  "order_id": "order-91",
  "correlation_id": "txn-7f31a2c9"
}
```

Consumer cần kiểm tra `order_id` thực sự thuộc `tenant_id` trong event và chỉ truy cập tài nguyên tenant đó. Quyền publish/consume của workload cũng cần được giới hạn theo topic, queue hoặc tenant partition phù hợp.

### Background job và scheduler

Job chạy sau request có thể không còn access token gốc. Hãy lưu tenant context đã được authorization tại thời điểm tạo job cùng actor, mục đích và quyền tối thiểu cần thiết. Worker cần xác minh job đến từ queue tin cậy, kiểm tra trạng thái tenant và thực hiện thao tác trong transaction được gắn đúng tenant.

Không dùng một biến tenant toàn cục trong worker đa luồng. Mỗi job phải có context riêng, được truyền rõ ràng và xóa sau khi xử lý. Nếu một batch job xử lý nhiều tenant, cần lặp qua từng tenant với context riêng và ranh giới transaction rõ ràng.

### Object storage và search

Object key, bucket, prefix và search index cần được namespace theo tenant hoặc có policy kiểm tra tenant ở mỗi thao tác. Không cho client tự tạo key tùy ý để đọc file của tenant khác. URL ký trước (pre-signed URL) cũng là credential: cần giới hạn object, thao tác và thời hạn, đồng thời chỉ phát hành sau khi kiểm tra quyền trên object thuộc tenant.

## 10. Chuyển tenant và cấp token mới

Người dùng nhiều tenant thường cần chuyển tenant trong cùng một ứng dụng. Quy trình này phải thay đổi tenant context một cách có kiểm soát.

Một luồng tham khảo:

1. Người dùng chọn tenant trong danh sách mà hệ thống cho phép.
2. Backend kiểm tra membership hiện tại của `(issuer, subject, tenant)` và trạng thái tài khoản/tenant.
3. Ứng dụng yêu cầu token phù hợp với tenant context đã chọn theo cơ chế authorization server hỗ trợ. Có thể là authorization request mới, Token Exchange hoặc một cơ chế cấp token riêng đã được đặc tả.
4. Authorization server xác minh client, subject, quyền chọn tenant và chính sách; phát hành token có audience/scope/tenant context thích hợp.
5. Client thay token/session context cũ bằng context mới theo cách tránh trộn lẫn request đang chạy.
6. API xác minh token mới và kiểm tra tenant context ở mọi request.

Không chỉ đổi header `X-Tenant-ID` ở frontend trong khi tiếp tục dùng token cũ mà API không kiểm tra ràng buộc. Nếu token gắn với `northwind`, request có header `X-Tenant-ID: contoso` phải bị từ chối hoặc yêu cầu một quy trình cấp quyền rõ ràng.

Khi chuyển tenant, cần xử lý các request đồng thời, tab khác, cache phía client và dữ liệu đang hiển thị. Một request cũ của tenant trước không được ghi dữ liệu vào state hoặc cache của tenant mới. Có thể gắn tenant context/version vào client state và hủy request đang chờ khi chuyển tenant.

## 11. Các trường hợp nhiều issuer hoặc federation

Một hệ thống có thể tin cậy nhiều identity provider. Subject ID không nhất thiết duy nhất trên toàn hệ thống; cùng `sub` từ hai issuer có thể đại diện cho hai danh tính khác nhau. Khóa principal nên bao gồm `(iss, sub)`.

Tenant mapping cần được quản lý theo nguồn danh tính và chính sách federation. Không suy ra tenant từ `iss` nếu một issuer phục vụ nhiều tổ chức. Cũng không coi email domain là bằng chứng membership, vì domain có thể được chia sẻ, thay đổi hoặc chưa được xác minh.

Nếu nhiều issuer phát hành claim tenant riêng, resource server cần quy định issuer nào được phép phát hành claim đó và cách ánh xạ claim vào tenant nội bộ. Claim cùng tên từ issuer không tin cậy không được chấp nhận. Khi chuyển đổi issuer hoặc liên kết tài khoản, phải kiểm tra xung đột subject và membership trước khi hợp nhất dữ liệu.

## 12. Audit và telemetry không làm lộ dữ liệu tenant

Audit log cần cho biết ai đã làm gì trong tenant nào, nhưng không nên ghi token hoặc toàn bộ dữ liệu nghiệp vụ. Một event có thể gồm:

```json
{
  "event": "order.read.denied",
  "issuer_alias": "primary-idp",
  "subject_ref": "pseudonymous-user-ref",
  "tenant_id": "northwind",
  "resource_type": "order",
  "resource_ref": "order-91",
  "decision": "deny",
  "reason_code": "tenant_mismatch",
  "correlation_id": "txn-7f31a2c9"
}
```

Event trên là ví dụ; `subject_ref` cần được tạo theo chính sách pseudonymization và không nên là email hoặc access token. Quyền đọc audit log cũng phải được giới hạn theo tenant và vai trò vận hành. Nhân viên hỗ trợ một tenant không mặc nhiên được xem log chứa dữ liệu của tenant khác.

Không dùng tenant ID hoặc subject tùy ý làm metric label có cardinality cao. Metrics có thể dùng `tenant_tier`, `client_class`, `decision` hoặc nhóm lỗi có tập giá trị giới hạn. Khi cần điều tra một request, dùng correlation ID trong hệ thống log/trace có phân quyền và retention phù hợp.

## 13. Kiểm thử ngăn truy cập chéo tenant

Kiểm thử phải chứng minh request tenant A không thể đọc hoặc thay đổi dữ liệu tenant B ngay cả khi access token của người dùng A còn hợp lệ.

### Kiểm thử API và object-level authorization

- Dùng hai tenant thử nghiệm với dữ liệu có ID dễ nhận biết nhưng không trùng lẫn.
- Tạo người dùng chỉ thuộc tenant A, người dùng thuộc cả A và B với role khác nhau, và người dùng đã bị gỡ membership.
- Dùng token hợp lệ của A để truy cập resource ID thuộc B; kỳ vọng bị từ chối hoặc trả kết quả không tiết lộ sự tồn tại theo chính sách API.
- Thử thay tenant trong path, query, body và header; không giá trị nào được vượt qua tenant context đã xác minh.
- Kiểm tra cả read, create, update, delete, export, download và bulk operations.
- Kiểm tra quan hệ lồng nhau: order, customer, invoice, attachment và owner phải cùng tenant hoặc có quan hệ chia sẻ được ủy quyền rõ.

### Kiểm thử dữ liệu và hạ tầng

- Chạy truy vấn trực tiếp, ORM, raw SQL, stored procedure, báo cáo và batch job với context tenant khác nhau.
- Kiểm tra RLS khi context chưa đặt, bị đặt sai, connection được tái sử dụng và role database có quyền đặc biệt.
- Dùng cùng resource ID giả định ở hai tenant để kiểm tra cache key luôn bao gồm tenant.
- Gửi message có `tenant_id` bị sửa hoặc resource ID không thuộc tenant; consumer phải từ chối.
- Kiểm tra worker chạy đồng thời nhiều job tenant khác nhau không chia sẻ context.
- Thử object storage key và pre-signed URL thuộc tenant khác.
- Kiểm tra search index, export file và bản sao lưu theo ranh giới tenant.

### Kiểm thử thay đổi quyền

- Gỡ membership hoặc hạ role trong lúc access token cũ vẫn còn hạn.
- Xác minh API nhạy cảm phản ánh thay đổi theo SLA đã định, thông qua tra cứu membership, version policy, revocation hoặc TTL.
- Chuyển tenant khi request đang chạy và xác minh kết quả cũ không bị gắn vào context mới.
- Thử token có issuer, audience, tenant claim hoặc scope sai.

## 14. Những lỗi thiết kế thường gặp

- **Tin tenant ID từ frontend:** client có thể sửa header/path/body. Tenant context phải được kiểm tra với token và membership.
- **Chỉ kiểm tra chữ ký và scope:** token hợp lệ không chứng minh resource thuộc tenant hiện tại. Phải kiểm tra object-level authorization.
- **Dùng role toàn cục cho mọi tenant:** cùng một người dùng có thể có vai trò khác nhau theo tenant. Quyền phải được đánh giá trong tenant context.
- **Chỉ lọc tenant ở một số endpoint:** endpoint export, bulk, download hoặc background job dễ bị bỏ sót. Cần policy dùng chung và kiểm thử toàn bộ đường truy cập.
- **Truy vấn theo ID đơn lẻ:** dễ dẫn đến IDOR/BOLA. Gắn tenant vào điều kiện truy vấn và quan hệ dữ liệu.
- **Cache key thiếu tenant:** có thể trả dữ liệu từ tenant khác. Namespace cache theo tenant và subject/resource khi phù hợp.
- **Tin message nội bộ tuyệt đối:** queue có thể chứa message sai hoặc từ workload bị xâm nhập. Xác thực nguồn và kiểm tra tenant-resource mapping ở consumer.
- **Không cập nhật quyền khi token còn hạn:** membership cũ trong claim có thể tiếp tục được chấp nhận. Xác định TTL và cơ chế phản ánh thay đổi quyền.
- **Dùng `sub` làm định danh toàn cục:** nhiều issuer có thể phát hành cùng giá trị. Dùng cặp `(iss, sub)`.
- **Dùng email domain để suy tenant:** domain không phải bằng chứng ủy quyền. Dùng membership và mapping đã xác minh.

## 15. Checklist thiết kế và vận hành

Trước khi đưa API multi-tenant vào vận hành, nhóm phát triển nên xác nhận:

- [ ] Access token được xác minh đầy đủ: chữ ký/active, issuer, audience, thời hạn và loại token.
- [ ] Tenant context được lấy từ claim hoặc mapping tin cậy sau xác minh; không tin tenant ID từ client.
- [ ] Subject được định danh theo issuer và subject; membership được kiểm tra trong tenant đang hoạt động.
- [ ] Scope/role được đánh giá theo tenant và thao tác cụ thể.
- [ ] Mọi truy vấn dữ liệu tenant-scoped đều có điều kiện tenant hoặc lớp RLS tương đương.
- [ ] Tạo/cập nhật bản ghi gán tenant từ context đã xác minh; các quan hệ liên bản ghi cũng được kiểm tra tenant.
- [ ] Cache key, queue message, event, search index, object storage và background job giữ tenant boundary.
- [ ] Gateway/proxy không cho client giả mạo tenant header; backend chỉ tin metadata từ nguồn đã xác thực.
- [ ] Thay đổi membership/role có thời gian phản ánh rõ ràng và được kiểm thử khi token cũ còn hiệu lực.
- [ ] Quy trình chuyển tenant cấp hoặc chọn token/context phù hợp, xử lý request đồng thời và cache phía client.
- [ ] Audit log ghi tenant và quyết định cần thiết nhưng không ghi token hoặc dữ liệu cá nhân không cần thiết.
- [ ] Có kiểm thử âm tính cross-tenant cho read/write/delete/export/download, cache, queue và job.
- [ ] Có cảnh báo cho các lần từ chối do tenant mismatch và hành vi truy cập chéo bất thường.

Ranh giới tenant phải được duy trì ở mọi nơi dữ liệu và quyền đi qua. Token hợp lệ là điều kiện cần để xác thực request, còn quyền truy cập tenant đòi hỏi tenant context đáng tin cậy, membership còn hiệu lực, scope phù hợp và kiểm tra tài nguyên thuộc đúng tenant. Khi API, database, cache, queue và worker cùng thực thi các điều kiện đó, hệ thống mới ngăn được truy cập chéo tenant một cách nhất quán.
