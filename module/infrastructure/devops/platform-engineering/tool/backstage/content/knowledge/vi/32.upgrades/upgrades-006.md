# Kiểm thử migration cơ sở dữ liệu, auth và permission policy

Một lần nâng cấp Backstage có thể thay đổi đồng thời backend framework, plugin, database schema, authentication provider, sign-in resolver, permission policy và các tích hợp DevOps. Portal khởi động thành công chưa chứng minh upgrade an toàn: migration có thể làm mất dữ liệu hoặc kéo dài lock; người dùng có thể đăng nhập được nhưng bị ánh xạ sai identity; permission policy có thể vô tình cho phép rộng hơn hoặc từ chối các thao tác hợp lệ.

Bài học này thuộc chương **Nâng cấp** của module **DEVOPS_BACKSTAGE**. Module hướng dẫn xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Bài này trình bày cách kiểm thử ba vùng có tác động lớn nhất khi nâng cấp: database migration, auth flow và permission policy; kết hợp kiểm thử tương thích, rollout gate, phục hồi và bằng chứng nghiệm thu.

## 1. Mục tiêu và nguyên tắc

Sau bài này, người học có thể:

1. Lập inventory các plugin, database, auth provider, resolver và permission policy trước upgrade.
2. Kiểm thử migration trên database clone có schema và dữ liệu đại diện.
3. Đánh giá schema compatibility, data integrity, lock, thời gian migration và khả năng rollback.
4. Kiểm thử login, callback, token validation, sign-in resolver, session và group mapping sau upgrade.
5. So sánh quyết định permission trước/sau upgrade theo user, group, action và resource.
6. Phát hiện regression bảo mật như quyền admin ngoài ý muốn, policy fail-open hoặc endpoint không kiểm tra permission.
7. Đặt release gate, canary/rolling plan và recovery path phù hợp.
8. Lưu bằng chứng đủ để quyết định tiếp tục, pause hoặc rollback/forward-fix.

**Nguyên tắc:** kiểm thử database, auth và permission độc lập trước, sau đó kiểm thử end-to-end khi chúng hoạt động cùng nhau. Một bài test “portal mở được” chỉ xác minh một phần rất nhỏ của upgrade.

Không chạy migration thử trên production, không dùng dữ liệu cá nhân/credential thật trong test report, không tắt token validation hoặc permission policy để làm test pass. Mọi test phá hủy dữ liệu, thử ghi bị từ chối hoặc kiểm tra quyền phải chạy trên clone/staging hoặc fixture cô lập.

## 2. Xác định phạm vi và baseline trước upgrade

Trước khi thay đổi phiên bản, ghi nhận trạng thái hiện tại. Đây là baseline để so sánh và để biết chính xác điều gì đã đổi.

### 2.1. Inventory phiên bản và thành phần

Ghi:

- Backstage release/version và commit/build identifier.
- Phiên bản các package @backstage/* và plugin bên thứ ba.
- Backend architecture đang dùng và plugin/module được đăng ký.
- Node.js/runtime, container base image và package manager version.
- Database engine/version, database/schema name, extension, collation và migration state.
- Catalog providers, locations, entity processors và refresh configuration.
- TechDocs generator/publisher/storage backend.
- Scaffolder actions và credential SCM/CI.
- Auth providers, IdP application, resolver và callback URI.
- Permission framework, policy implementation, policy config và custom rules.
- Ingress/base URL, TLS, secret references, service account và network policy.
- Tích hợp Git, CI/CD, Kubernetes API, object storage và internal APIs.

Không chỉ ghi package trực tiếp trong package.json; lockfile và dependency tree mới cho biết phiên bản thực tế đã được resolve. Giữ lại image digest và lockfile của release đang chạy.

### 2.2. Baseline chức năng

Chọn một tập thao tác đại diện và ghi kết quả hiện tại:

| Vùng | Baseline cần ghi |
|---|---|
| Database/Catalog | Số entity theo kind, processing errors, refresh age, owner/group relationships |
| Database/plugin | Kích thước bảng quan trọng, migration state, connection pool, query latency |
| Auth | Login success theo provider, callback error, resolver match/not-found, session behavior |
| Permission | Allow/deny theo action/resource và nhóm user đại diện |
| Scaffolder | Tỷ lệ task thành công, step failure, repository/pipeline được tạo |
| TechDocs | Build/publish/read success, storage latency và document coverage |
| Runtime | Request rate, error rate, latency p50/p95/p99, restart, CPU/memory |

Các con số baseline phải gắn với thời điểm, môi trường và cách đo. Không dùng một snapshot metric thiếu traffic làm tiêu chuẩn duy nhất cho production peak.

### 2.3. Xác định phạm vi thay đổi

Lập change matrix:

| Thành phần | Trước upgrade | Sau upgrade | Rủi ro cần kiểm thử |
|---|---|---|---|
| Backend framework | Phiên bản hiện tại | Phiên bản đích | Plugin registration, API/extension point, startup |
| Catalog plugin | Phiên bản hiện tại | Phiên bản đích | Schema, entity processing, provider refresh |
| Auth plugin/provider | Cấu hình hiện tại | Cấu hình mới | Callback, token claims, resolver, session |
| Permission | Policy hiện tại | Policy mới | Default decision, conditions, ownership |
| Database | Schema hiện tại | Schema mới | Migration, lock, data compatibility |
| Custom plugin | API cũ | API mới | Build/runtime compatibility và permissions |
| External integration | Contract hiện tại | Contract mới | Credential scope, API version, timeout |

Mỗi dòng cần owner và test evidence. Nếu một thành phần không thay đổi trực tiếp nhưng phụ thuộc vào API/schema của thành phần thay đổi, vẫn đưa vào regression scope.

## 3. Thiết kế môi trường kiểm thử an toàn

Môi trường test cần giống production ở các đặc điểm ảnh hưởng tới kết quả, nhưng dữ liệu và credential phải được cô lập.

### 3.1. Database clone hoặc snapshot

Tạo database clone từ backup/snapshot đại diện, sau đó:

- Mask/anonymize PII, token và thông tin bí mật.
- Giữ phân bố dữ liệu và các quan hệ cần thiết cho test.
- Giữ schema, index, constraint, extension, collation và migration history.
- Giữ quy mô dữ liệu đủ đại diện để đo thời gian migration/lock.
- Cô lập network và credential; không cho test workload ghi production.
- Ghi snapshot ID, thời điểm snapshot và thao tác masking.

Một database rỗng chỉ kiểm tra được đường migration từ schema mới hoàn toàn. Nó không phát hiện các lỗi phụ thuộc dữ liệu cũ, duplicate, NULL, giá trị enum cũ, index lớn hoặc constraint bị vi phạm.

### 3.2. Identity provider test tenant/application

Ưu tiên IdP test tenant hoặc application riêng với:

- Client ID và secret riêng.
- Redirect URI riêng cho staging.
- User test theo các vai trò và group khác nhau.
- Claim/profile tương tự production nhưng không chứa dữ liệu nhạy cảm thật.
- Signing key/certificate và JWKS test.
- Quy trình reset/revoke test credential.

Không trỏ staging tới production IdP app chỉ để tiết kiệm cấu hình. Nếu buộc phải kiểm tra integration thật, giới hạn tài khoản, scope, thời gian và quyền; không ghi token hoặc secret vào test output.

### 3.3. Permission fixture

Chuẩn bị các danh tính có chủ đích:

- User là owner của component.
- User thuộc group được phép.
- User thuộc group khác.
- User đã xác thực nhưng không có membership.
- User không tồn tại hoặc bị disable/offboard.
- Service identity dùng cho automation.
- Guest/anonymous identity nếu portal có hỗ trợ và đã được phê duyệt.

Chuẩn bị các entity fixture với owner, group, namespace và relationship rõ ràng. Test phải phân biệt “không có identity”, “identity không được resolve” và “identity hợp lệ nhưng không có quyền”.

### 3.4. Tích hợp ngoài ở chế độ sandbox

Scaffolder, Git, CI/CD, notification và webhook có thể tạo side effect. Dùng repository/project sandbox, fake provider hoặc tài nguyên có prefix test. Xác định cleanup owner và TTL. Không retry task khi chưa xác minh lần chạy trước đã tạo tài nguyên gì.

## 4. Kiểm thử database migration

Database migration có thể thêm/bỏ bảng, đổi kiểu cột, tạo index, thay constraint, backfill dữ liệu hoặc đổi cấu trúc mà plugin phụ thuộc. Cần kiểm tra cả schema lẫn dữ liệu và thời gian vận hành.

### 4.1. Các loại migration và rủi ro

| Loại thay đổi | Ví dụ | Rủi ro chính |
|---|---|---|
| Additive schema | Thêm nullable column hoặc table | Lock, dung lượng, default và index build |
| Constraint | Thêm NOT NULL/unique/foreign key | Dữ liệu cũ không đạt constraint |
| Type/semantic change | Đổi kiểu, enum hoặc ý nghĩa field | Code cũ/mới đọc ghi khác nhau |
| Rename/drop | Đổi tên hoặc xóa column/table | Phiên bản cũ không còn hoạt động |
| Backfill | Tính giá trị mới cho hàng triệu record | Tải database, lock, timeout và dữ liệu thiếu |
| Index migration | Tạo/drop index | Lock và ảnh hưởng query planner |
| Plugin schema change | Plugin thêm bảng hoặc thay quan hệ | Plugin version và migration order |
| Data cleanup | Xóa record cũ/duplicate | Khó khôi phục, ảnh hưởng ownership/history |

Không coi mọi migration là reversible. Down migration có thể không tồn tại, không khôi phục được dữ liệu đã drop hoặc không đảo được side effect bên ngoài.

### 4.2. Kiểm tra migration state

Trên clone, ghi migration history trước khi chạy upgrade. Dùng migration runner và công cụ database phù hợp với phiên bản Backstage/plugin đang dùng. Xác định:

- Migration nào đã được áp dụng.
- Migration nào sẽ chạy.
- Thứ tự migration theo plugin/database.
- Migration có transactional hay không với database engine.
- Có thao tác lock hoặc rewrite bảng lớn không.
- Migration có phụ thuộc extension, quyền DDL hoặc owner không.
- Startup của nhiều backend replica có thể đồng thời khởi chạy migration không.

Backstage và các plugin có thể quản lý migration theo database/plugin riêng. Không tự giả định một lệnh CLI chung áp dụng cho mọi thế hệ backend; xác minh cơ chế migration của đúng phiên bản và plugin trong repository/build hiện tại.

### 4.3. Chạy migration trên clone

Quy trình kiểm thử:

1. Restore snapshot vào môi trường cô lập.
2. Xác minh engine/version, extension, schema và migration state khớp baseline.
3. Chạy migration bằng đúng artifact/config dự kiến phát hành.
4. Thu thời gian từng migration, lock wait, query latency, CPU, I/O và log.
5. Xác minh schema sau migration.
6. Chạy query/constraint checks và so sánh dữ liệu.
7. Khởi động backend mới và chạy test Catalog/plugin.
8. Lưu kết quả, log và snapshot identifier.

Ví dụ truy vấn PostgreSQL để kiểm tra phiên bản và schema; điều chỉnh theo quyền truy cập và database thực tế:

~~~sql
SELECT version();
SELECT current_database(), current_schema();

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;

SELECT table_schema, table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Các truy vấn này chỉ đọc metadata. Không dùng output có dữ liệu nhạy cảm làm bằng chứng công khai; chỉ lưu schema metadata cần thiết.

### 4.4. Kiểm tra data integrity sau migration

Tối thiểu kiểm tra:

- Row count của bảng quan trọng, giải thích mọi chênh lệch.
- Primary key và unique constraint.
- Foreign key và orphan reference.
- NULL/default của field mới.
- Enum/value mapping.
- Quan hệ User/Group, ownership và entity references.
- Catalog entity count theo kind và processing status.
- Plugin record liên kết tới entity còn hợp lệ.
- Index tồn tại và query quan trọng không suy giảm bất thường.
- Timestamp/version/sequence không bị reset ngoài dự kiến.

Ví dụ kiểm tra duplicate key:

~~~sql
SELECT entity_id, COUNT(*)
FROM catalog_entities
GROUP BY entity_id
HAVING COUNT(*) > 1;
~~~

Tên bảng chỉ là ví dụ. Catalog schema nội bộ thay đổi theo phiên bản; lấy tên bảng/column từ migration và schema thực tế của plugin, không sao chép query mẫu mù quáng.

### 4.5. Kiểm tra dữ liệu biên

Tạo fixture cho:

- Field NULL hoặc thiếu.
- Entity không có owner.
- Owner/group đã bị xóa hoặc đổi tên.
- Entity reference ở namespace khác.
- Unicode, ký tự đặc biệt và tên dài.
- Record cũ có format/enum đã deprecated.
- Duplicate từ nguồn ingest khác nhau.
- Record lớn hoặc quan hệ nhiều cấp.
- Data vừa được ghi bởi phiên bản trước.

Một migration có thể thành công trên record thông thường nhưng thất bại khi gặp giá trị cũ hoặc quan hệ không còn hợp lệ.

### 4.6. Kiểm tra lock và hiệu năng

Đo:

- Thời gian migration.
- Thời gian lock wait và loại lock.
- Query latency p50/p95/p99 trước/sau.
- Connection pool usage.
- CPU, memory, IOPS và replication lag.
- Error/timeout của API trong lúc migration.
- Tác động tới các plugin dùng chung database.

Với bảng lớn, đánh giá chiến lược tạo index online/concurrently hoặc backfill theo batch theo khả năng database. Không tự thêm cú pháp migration của một engine sang engine khác. Nếu migration có thể block request, cần maintenance window hoặc kế hoạch chuyển đổi phù hợp.

## 5. Schema compatibility và chiến lược expand–migrate–contract

Khi cần thay đổi phá tương thích, chia thành nhiều bước để code cũ và mới cùng hoạt động trong cửa sổ chuyển đổi.

Ví dụ đổi owner_email sang owner_ref:

1. **Expand:** thêm owner_ref, giữ owner_email.
2. **Compatible release:** code đọc owner_ref nếu có, fallback owner_email.
3. **Dual-write có kiểm soát:** cập nhật hai field trong cùng transaction nếu phù hợp.
4. **Backfill:** chuyển dữ liệu cũ theo batch, có checkpoint.
5. **Verify:** đối chiếu số lượng, uniqueness và relationship.
6. **Switch reads:** code mới dùng owner_ref làm nguồn chính.
7. **Observe:** giữ field cũ trong rollback window.
8. **Contract:** xóa field cũ trong release riêng sau khi mọi consumer không còn phụ thuộc.

Không dual-write qua hai hệ thống độc lập mà không có cơ chế consistency/reconciliation. Nếu một lần ghi thành công ở field mới nhưng thất bại ở field cũ, dữ liệu sẽ lệch.

### 5.1. Kiểm thử mixed-version

Trong rolling deployment, có thể tồn tại Pod cũ và Pod mới cùng truy cập database. Test:

| Application | Schema | Kỳ vọng |
|---|---|---|
| Cũ | Cũ | Hành vi baseline |
| Mới | Sau expand | Hoạt động đúng |
| Cũ | Sau expand | Vẫn hoạt động trong compatibility window |
| Mới | Sau backfill | Đọc/ghi theo schema mới đúng |
| Cũ | Sau contract | Không còn được phép chạy nếu còn phụ thuộc field cũ |

Nếu không thể chạy phiên bản cũ với schema mới, không giả định rolling update hoặc rollback image là an toàn. Cần thay đổi rollout order, maintenance window hoặc forward-fix plan.

### 5.2. Kiểm tra migration rollback

Trên clone, kiểm tra:

- Có migration down/reverse thực sự không?
- Có dữ liệu nào bị drop hoặc transform mất thông tin không?
- Có thể khôi phục dữ liệu từ snapshot/PITR không?
- Phiên bản ứng dụng cũ có đọc schema hiện tại không?
- Có event/side effect đã phát ra ngoài database không?
- Restore có làm mất giao dịch mới hợp lệ không?

Nếu migration destructive hoặc không reversible, đánh dấu rollback application-only là không đủ. Chuẩn bị forward-fix hoặc data recovery có kiểm soát.

## 6. Kiểm thử auth sau upgrade

Auth có thể thay đổi khi nâng cấp auth backend, provider plugin, identity API, sign-in resolver, session mechanism hoặc config schema. Một login thành công ở IdP chỉ là một phần của test.

### 6.1. Ma trận provider và flow

Với mỗi provider đang dùng, kiểm tra:

| Thành phần | Test |
|---|---|
| Provider discovery | Metadata/discovery endpoint truy cập được và issuer đúng |
| Authorization redirect | Client ID, redirect URI, scope và response type đúng |
| Callback | Path, host, scheme, state và code handling đúng |
| Token exchange | Client authentication, PKCE và token endpoint |
| Token validation | Issuer, audience, signature, JWKS, expiry, nonce |
| Profile/claims | Claim username/email/subject/group có và đúng |
| Sign-in resolver | Ánh xạ tới đúng User entity |
| Session | Cookie, expiry, refresh và nhiều replica |
| Logout | Session kết thúc theo thiết kế, không để session cũ tiếp tục dùng |
| Failure behavior | User không tồn tại/disabled/ambiguous bị xử lý đúng |

OIDC, OAuth 2.0 và SAML có semantics khác nhau. Test từng flow đang được triển khai; không suy ra một provider pass là mọi provider pass.

### 6.2. Test redirect URI và callback

Dùng IdP test app để xác minh callback URL thực tế khớp chính xác app registration. Kiểm tra:

- Public host/scheme/path.
- Ingress TLS termination và forwarded headers.
- Callback route sau nâng cấp.
- CORS và cookie behavior nếu frontend/backend khác origin.
- State/nonce/PKCE không bị mất giữa các replica.
- Authorization code dùng một lần và không bị retry sai.

Không thêm wildcard redirect URI hoặc tắt state validation để test pass. Không lưu authorization code hoặc callback URL có giá trị state/code vào test artifact.

### 6.3. Test token validation và key rotation

Tạo test case cho:

- Token hợp lệ.
- Sai issuer.
- Sai audience.
- Sai signature/kid.
- Token hết hạn hoặc chưa tới nbf.
- Nonce mismatch.
- JWKS endpoint unavailable hoặc key vừa rotate.
- Clock skew ngoài ngưỡng được hỗ trợ.
- Token sai loại (access token thay ID token hoặc opaque token bị xử lý như JWT).

Test phải chứng minh backend từ chối token không hợp lệ. Không chỉ test happy path.

### 6.4. Test sign-in resolver và User entity

Chuẩn bị user fixture và kiểm tra:

- User có claim username/subject khớp.
- User có email verified.
- User thiếu email.
- Email đổi hoặc alias.
- Username khác case/domain.
- Không có User entity.
- Có hai User entity cùng thuộc tính match.
- User bị disable/offboard.
- Group membership có nhiều nhóm hoặc thiếu group claim.

Resolver phải chọn đúng entity theo identity source có thẩm quyền. Không dùng display name hoặc email chưa xác minh làm khóa liên kết duy nhất nếu rủi ro account takeover không được kiểm soát.

### 6.5. Test session trên nhiều replica

Nếu backend chạy nhiều replica:

- Tất cả replica có cùng cấu hình provider và key/session compatibility không?
- State/nonce/PKCE verifier có được giữ qua callback không?
- Session tạo ở Pod A có được xác minh ở Pod B không?
- Key rotation có overlap và kế hoạch hết hạn session không?
- Cookie Secure/HttpOnly/SameSite/Domain/Path phù hợp với portal URL không?
- Clock các node/container có đồng bộ không?

Chạy test với callback được route qua load balancer nhiều lần, không chỉ gọi trực tiếp một Pod. Nếu flow yêu cầu state store dùng chung, xác minh store và permission của nó.

## 7. Kiểm thử permission policy sau upgrade

Permission policy quyết định user/service identity được phép thực hiện action nào trên resource nào. Một thay đổi nhỏ ở policy framework, condition, catalog ownership hoặc identity mapping có thể làm tăng quyền ngoài ý muốn hoặc chặn workflow hợp lệ.

### 7.1. Xác định policy contract

Ghi rõ:

- Các permission/action được định nghĩa.
- Resource type và resource reference.
- Policy implementation và default behavior.
- Group/role/ownership source.
- Conditional rule và input attributes.
- Plugin/API nào thực thi permission check.
- Hành vi khi policy service hoặc identity data unavailable.

Không giả định mọi API đều tự động được bảo vệ chỉ vì UI ẩn nút. Test trực tiếp API endpoint bằng user không có quyền.

### 7.2. Lập permission matrix

Ví dụ minh họa cho portal nội bộ:

| Principal | View Catalog | Create component | Read private TechDocs | Run production template |
|---|---:|---:|---:|---:|
| Platform admin | Allow | Allow | Allow | Allow theo approval |
| Component owner | Allow | Deny hoặc theo policy | Allow cho resource thuộc quyền | Deny |
| Developer | Allow | Allow trong namespace được phép | Theo ownership/group | Deny |
| Read-only user | Allow | Deny | Theo policy | Deny |
| Unauthenticated | Deny hoặc public subset | Deny | Deny | Deny |
| Automation identity | Theo scope | Theo service policy | Theo scope | Chỉ workflow được cấp |

Bảng này chỉ là ví dụ. Permission matrix thực tế phải xuất phát từ business/security requirements của tổ chức và các action thực sự được cài đặt.

### 7.3. Test allow và deny

Mỗi permission cần ít nhất:

- Principal được phép với resource đúng.
- Principal không thuộc group.
- Principal không phải owner.
- Principal authenticated nhưng không có role.
- Unauthenticated/guest nếu có.
- Resource không tồn tại hoặc metadata thiếu.
- Group/ownership source không khả dụng.
- Condition attribute bị thiếu hoặc sai kiểu.

Kiểm tra cả positive và negative. Chỉ test user admin là không đủ vì admin có thể vượt qua mọi policy và che lỗi.

### 7.4. Fail closed hay fail open

Với hành động nhạy cảm, nếu policy engine hoặc identity data không thể đánh giá, hệ thống cần có hành vi từ chối an toàn theo thiết kế. Kiểm tra rõ:

- Policy service timeout.
- Không resolve được group.
- Catalog ownership chưa tải.
- Condition evaluator lỗi.
- Permission endpoint trả lỗi.
- Policy config không hợp lệ.

Không biến lỗi policy thành allow-all để giữ portal hoạt động. Nếu một chức năng phụ thuộc policy không khả dụng, có thể degrade chức năng đó trong khi các chức năng độc lập vẫn chạy.

### 7.5. Condition và ownership

Nếu policy dùng ownership conditions, kiểm tra:

- Entity có owner đúng và owner ref tồn tại.
- Namespace/case của entity ref nhất quán.
- Group membership được ingest.
- Condition được áp dụng trên đúng resource type.
- Plugin backend thực thi condition, không chỉ frontend.
- Resource metadata thiếu owner có được xử lý theo default deny hay quy tắc đã định.

Một migration Catalog làm thay đổi entity ref hoặc group relationship có thể khiến permission policy thay đổi dù policy code không đổi. Do đó phải test database/catalog và permission cùng nhau.

### 7.6. So sánh quyết định trước và sau upgrade

Tạo một corpus gồm các cặp principal/action/resource và lưu quyết định baseline. Chạy cùng corpus trên release mới, sau đó diff:

| Trước | Sau | Cách xử lý |
|---|---|---|
| Allow | Allow | Kết quả ổn định; vẫn kiểm tra response và audit |
| Deny | Deny | Kết quả ổn định |
| Allow | Deny | Regression chức năng hoặc policy thay đổi có chủ đích; cần review |
| Deny | Allow | Security-sensitive; cần phê duyệt và bằng chứng yêu cầu |
| Error | Allow | Có thể là fail-open; cần điều tra ngay |
| Error | Deny | Có thể là fail-closed; kiểm tra tác động và alert |

Mọi chuyển đổi Deny → Allow phải được giải thích bằng requirement, review và test. Không coi “nhiều user dùng được hơn” là bằng chứng policy tốt hơn.

## 8. Test tích hợp giữa migration, auth và permission

Ba vùng này liên kết với nhau. Một migration thay đổi User/Group entity có thể làm resolver hoặc permission condition đổi kết quả. Auth upgrade có thể thay identity reference; permission policy vẫn compile nhưng không nhận đúng principal.

### 8.1. Ma trận end-to-end

| Database/Catalog | Auth | Permission | Kết quả cần kiểm tra |
|---|---|---|---|
| Migration thành công | Login pass | Policy baseline | User entity và quyền giữ đúng |
| Migration thành công | Resolver not found | Không đánh giá được | Dừng release; kiểm tra user/group data |
| Group mapping thay đổi | Login pass | Owner condition | Quyền của owner/group đúng theo mapping mới |
| Catalog entity thiếu owner | Login pass | Ownership policy | Default behavior an toàn |
| Database chậm | Login/callback chậm | Permission timeout | Phân biệt dependency saturation với auth regression |
| Policy config invalid | Login pass | Policy error | Hành vi fail-safe và alert |
| Backend mixed-version | Login callback qua nhiều replica | Policy đồng nhất | Không có session/state hoặc decision lệch giữa replica |

### 8.2. Kịch bản xuyên suốt

Một User entity đổi namespace sau migration. User vẫn login qua OIDC nhưng resolver tạo identity reference theo namespace cũ. Catalog owner relationship không còn khớp, dẫn đến component owner bị coi là không có quyền. Test cần kiểm tra cả:

1. Migration có thay entity ref như dự kiến không?
2. Resolver có trả đúng User entity ref mới không?
3. Group membership và ownership relationships có được cập nhật không?
4. Permission condition có dùng ref mới không?
5. API trực tiếp có allow/deny đúng không?
6. Audit log có ghi principal/resource/decision phù hợp không?

Không chỉ sửa policy để cho user qua; cần xác định dữ liệu identity và ownership có đúng hay không.

## 9. Test suite và automation

Tổ chức test theo nhiều lớp để feedback nhanh nhưng vẫn bao phủ workflow thực tế.

### 9.1. Unit tests

- Migration helper/data transformation thuần nếu có.
- Resolver logic với claim fixture.
- Permission policy decision cho action/resource.
- Condition evaluator và default behavior.
- Custom plugin compatibility và config validation.

Unit test không thay thế migration trên database engine thật hoặc login end-to-end với IdP.

### 9.2. Integration tests

- Chạy migration trên DB ephemeral/clone.
- Khởi động backend mới với plugin thật.
- Kiểm tra Catalog query, entity refresh và ownership.
- Kiểm tra auth provider callback/token validation trong test tenant hoặc mocked provider đúng contract.
- Kiểm tra permission backend với policy implementation thật.
- Kiểm tra Scaffolder action với SCM sandbox.
- Kiểm tra TechDocs publisher/storage test bucket.

### 9.3. End-to-end tests

Các workflow tối thiểu:

1. Developer login và được resolve đúng user.
2. Developer xem component và owner/group chính xác.
3. User được phép tạo component qua template sandbox.
4. User không có quyền bị từ chối khi gọi trực tiếp API.
5. Owner đọc được tài liệu được cấp quyền.
6. User ngoài phạm vi không đọc được tài liệu riêng tư.
7. Service identity chỉ thực hiện automation đã được cấp.
8. Logout/expiry khiến session cũ không còn dùng được theo policy.

### 9.4. Migration test pipeline

Pipeline minh họa:

~~~text
Resolve dependency lockfile
        |
        v
Build backend and plugins
        |
        v
Validate config and deprecations
        |
        v
Restore masked database snapshot
        |
        v
Run database migrations
        |
        v
Check schema + data integrity
        |
        v
Start upgraded backend
        |
        v
Run auth provider/resolver tests
        |
        v
Run permission allow/deny corpus
        |
        v
Run plugin end-to-end smoke tests
        |
        v
Publish evidence and release decision
~~~

Không cho pipeline tiếp tục chỉ vì một job trả exit code 0 nếu test report bị thiếu, test bị skip ngoài dự kiến hoặc không có dữ liệu đầu vào đại diện.

### 9.5. Ví dụ test permission theo bảng quyết định

Pseudocode:

~~~typescript
type PermissionCase = {
  principal: string;
  permission: string;
  resourceRef: string;
  expected: "ALLOW" | "DENY";
};

const cases: PermissionCase[] = [
  {
    principal: "user:default/platform-admin",
    permission: "catalog.entity.read",
    resourceRef: "component:default/orders-api",
    expected: "ALLOW"
  },
  {
    principal: "user:default/guest-developer",
    permission: "scaffolder.task.create",
    resourceRef: "template:default/production-service",
    expected: "DENY"
  },
  {
    principal: "user:default/other-team",
    permission: "catalog.entity.read",
    resourceRef: "component:payments/private-api",
    expected: "DENY"
  }
];

for (const testCase of cases) {
  const decision = await evaluatePermission(testCase);
  assert.equal(decision.result, testCase.expected);
}
~~~

Đây là pseudocode mô tả contract test. API cụ thể của permission framework thay đổi theo Backstage version và custom policy. Thay evaluatePermission bằng test harness thật của portal; không giả định đoạn code có thể chạy nguyên trạng.

## 10. Rollout gate và chiến lược triển khai

Không đưa upgrade lên toàn bộ portal chỉ dựa trên build pass. Chia gate theo rủi ro:

### Gate A — Artifact và cấu hình

- Lockfile đã review.
- Plugin package tương thích.
- Backend/frontend build thành công.
- Config schema/deprecation đã kiểm tra.
- Secret references và permissions hợp lệ.
- Image digest được cố định và lưu lại.

### Gate B — Database

- Backup/snapshot có thể restore.
- Migration trên clone thành công.
- Schema và data integrity pass.
- Lock/duration nằm trong budget.
- Compatibility giữa app version và schema đã được xác minh.
- Recovery path được ghi rõ.

### Gate C — Auth

- Provider redirect/callback pass.
- Token validation pass cả happy và negative cases.
- Resolver map đúng User entity.
- Session/multi-replica test pass.
- Logout và expiry hoạt động theo yêu cầu.

### Gate D — Permission

- Allow/deny corpus pass.
- Không có unexpected Deny → Allow.
- Policy error không fail-open.
- Direct API test pass.
- Ownership/group conditions đúng sau migration.

### Gate E — End-to-end và vận hành

- Catalog, TechDocs, Scaffolder và plugin đại diện hoạt động.
- External integration sandbox pass.
- Dashboard/alert và runbook sẵn sàng.
- On-call owner và rollback/forward-fix decision maker đã xác định.

### 10.1. Chọn rollout phù hợp

| Cách rollout | Khi phù hợp | Điều cần bảo đảm |
|---|---|---|
| Recreate/maintenance | Có maintenance window và downtime chấp nhận được | Backup, thời gian migration, thông báo và smoke test |
| Rolling Update | App/schema tương thích khi mixed-version | Expand migration, readiness, version skew và capacity |
| Blue-Green | Có thể chạy hai backend pool và kiểm tra candidate riêng | Shared DB compatibility, auth/session keys và cutover |
| Canary | Có metric theo version và khả năng giới hạn user/cohort | Permission/auth correctness, data writes, rollback compatibility |

Database migration thường có phạm vi dùng chung và không tự rollback khi traffic quay về backend cũ. Với Blue-Green hoặc Canary, kiểm tra cả hai version cùng truy cập schema trong thời gian overlap. Không giả định route-back làm database trở lại schema cũ.

### 10.2. Promotion criteria

Định nghĩa trước các ngưỡng:

- Login success và resolver match rate.
- Callback/token validation failure.
- Permission deny/error và số quyết định Allow mới.
- Catalog entity processing errors.
- Database query latency, pool, lock và replication lag.
- Scaffolder task success/failure và side effects.
- TechDocs publish/read success.
- API error rate và latency theo release.
- Business workflow hoàn thành.

Ngưỡng cụ thể dựa trên baseline/SLO. Bất kỳ dấu hiệu privilege escalation, token validation bypass hoặc data corruption nào cũng là hard stop, không chờ hết observation window.

## 11. Recovery: rollback, forward-fix và data restore

Không gộp ba hành động này thành một nút “rollback”.

### 11.1. Application rollback

Dùng khi lỗi gắn với binary/plugin release và phiên bản trước tương thích với schema, config, auth provider và policy hiện tại. Đổi image không tự reverse database migration hoặc thay đổi IdP app.

### 11.2. Forward-fix

Dùng khi migration đã tiến tới trạng thái mới, data mới đã được ghi hoặc phiên bản cũ không đọc được schema hiện tại. Một hotfix tương thích có thể an toàn hơn downgrade binary.

### 11.3. Data restore

Chỉ dùng khi đã xác định recovery point, RPO/RTO, dữ liệu sẽ mất và cách replay giao dịch hợp lệ. Cần cô lập writer, kiểm tra snapshot consistency, xử lý queue/outbox/side effects và đối soát sau restore.

### 11.4. Auth và permission recovery

Nếu auth config sai, tạo recovery revision tương thích với provider hiện tại; không khôi phục secret đã revoke hoặc tắt signature validation. Nếu policy sai, khôi phục policy revision đã kiểm thử và xác minh allow/deny corpus. Nếu identity mapping sai do Catalog migration, sửa dữ liệu/ingestion theo nguồn có thẩm quyền trước khi nới permission.

## 12. Runbook kiểm thử trước release

### Giai đoạn 1 — Chuẩn bị

1. Ghi baseline version, image digest, lockfile và config revision.
2. Xác định migration/plugin/auth/policy changes.
3. Tạo DB clone đã mask.
4. Chuẩn bị IdP test app và user/group fixture.
5. Chuẩn bị permission corpus và sandbox tích hợp.
6. Xác nhận backup restore drill gần nhất và owner.

### Giai đoạn 2 — Database

1. Chạy migration trên clone.
2. Ghi duration, lock, error và migration state.
3. Kiểm tra schema, index, constraint và data integrity.
4. Chạy compatibility tests với app version cũ/mới nếu cần.
5. Restore snapshot thử nếu migration có rủi ro không reversible.

### Giai đoạn 3 — Auth

1. Chạy login flow cho từng provider.
2. Kiểm tra callback, token validation và session.
3. Test resolver cho user tồn tại, thiếu, duplicate và disabled.
4. Test group claim và multi-replica behavior.
5. Kiểm tra negative token cases.

### Giai đoạn 4 — Permission

1. Chạy allow/deny corpus trên release cũ để lưu baseline.
2. Chạy lại trên release mới.
3. Diff mọi quyết định thay đổi.
4. Review đặc biệt Deny → Allow, error → Allow và policy timeout.
5. Test trực tiếp API, không chỉ UI.

### Giai đoạn 5 — End-to-end và quyết định

1. Chạy Catalog, TechDocs, Scaffolder và integration smoke tests.
2. Kiểm tra audit, metrics và logs không chứa secret.
3. Xác minh side effects chỉ tới sandbox.
4. Review residual risk, capacity và recovery plan.
5. Đưa ra quyết định Go, Hold hoặc No-Go có owner.

## 13. Kịch bản thực hành

### Kịch bản A — Migration thêm field owner mới

**Bối cảnh:** bản nâng cấp thêm owner_ref để thay thế owner_email. Catalog có hàng trăm nghìn entity, một số entity thiếu email hoặc có email duplicate.

**Nhiệm vụ:**

1. Tạo clone có dữ liệu đại diện.
2. Chạy expand migration.
3. Viết kiểm tra backfill, duplicate và orphan owner reference.
4. Kiểm tra code cũ vẫn chạy sau expand.
5. Kiểm tra code mới đọc owner_ref.
6. Đề xuất thời điểm contract/drop field cũ.

**Kết quả cần có:** migration không làm mất ownership, dữ liệu ngoại lệ được xử lý và rollback window được xác định.

### Kịch bản B — OIDC resolver đổi claim

**Bối cảnh:** phiên bản mới chuyển resolver từ email sang immutable subject ID. Một nhóm user chưa được provision User entity mapping.

**Nhiệm vụ:**

1. Chuẩn bị IdP test tenant và user fixture.
2. Test token có/thiếu subject claim.
3. Test resolver với User entity có mapping và không có mapping.
4. Test duplicate mapping và user disabled.
5. Xác minh session và user identity sau login.
6. Xác định hành vi an toàn khi mapping chưa có.

**Kết quả cần có:** user được map đúng theo nguồn định danh có thẩm quyền; user không đủ điều kiện bị từ chối có kiểm soát.

### Kịch bản C — Permission policy vô tình mở quyền

**Bối cảnh:** policy mới dùng group membership sau khi Catalog provider được nâng cấp. Một số user ngoài group Platform bất ngờ được phép chạy production template.

**Nhiệm vụ:**

1. Tạo permission corpus trước/sau.
2. Xác định các case Deny → Allow.
3. Kiểm tra group entity, membership và owner relationship.
4. Test direct API bằng user ngoài group.
5. Sửa mapping/policy và chạy lại toàn bộ corpus.
6. Xác minh policy lỗi không fail-open.

**Kết quả cần có:** chỉ user/role được duyệt chạy được production template; audit có principal, resource và decision.

### Kịch bản D — Database migration thành công nhưng rollback image lỗi

**Bối cảnh:** migration đã đổi kiểu dữ liệu và ghi value mới. Phiên bản backend cũ không hiểu value mới.

**Nhiệm vụ:**

1. Chứng minh application rollback không tương thích.
2. Kiểm tra migration có down/reverse thực sự không.
3. Đề xuất forward-fix/adapter hoặc data recovery.
4. Xác định RPO/RTO và side effects nếu restore.
5. Viết gate trước khi route traffic trở lại.

**Kết quả cần có:** recovery plan không giả định đổi image là đảo được database state.

## 14. Mẫu báo cáo upgrade test

~~~text
Upgrade ID:
Environment / database clone:
Backstage old version / target version:
Image digest / lockfile revision:
Plugin and custom extension changes:
Database engine / schema baseline:
Migration IDs and execution time:
Schema/data integrity results:
Lock / latency / replication observations:
Auth providers and test accounts:
Callback/token validation results:
Resolver match / not-found / ambiguous results:
Session / multi-replica results:
Permission corpus version:
Allow/Deny diff:
Unexpected privilege changes:
Catalog / TechDocs / Scaffolder smoke results:
External sandbox side effects:
Recovery path and owner:
Residual risks:
Decision: GO / HOLD / NO-GO
Approvers / timestamp:
~~~

Không lưu raw token, secret, password, SAML assertion hoặc dữ liệu cá nhân vào báo cáo. Dùng test principal ID, entity ref và request correlation ID đã được phê duyệt.

## 15. Checklist nghiệm thu

### Database migration

- [ ] Backup/snapshot đã xác định và có bằng chứng restore.
- [ ] Clone đại diện về engine, schema, migration state và quy mô dữ liệu.
- [ ] Migration chạy đúng artifact/config release.
- [ ] Migration order và ownership được kiểm tra.
- [ ] Schema, index, constraint và data integrity pass.
- [ ] NULL, duplicate, orphan và legacy values được xử lý.
- [ ] Lock, duration, pool và query latency nằm trong budget.
- [ ] Mixed-version compatibility được xác minh.
- [ ] Down migration/forward-fix/restore path được ghi rõ.

### Authentication

- [ ] Từng provider có login/callback test.
- [ ] Redirect URI, state, nonce và PKCE đúng.
- [ ] Issuer, audience, signature, JWKS và expiry được xác minh.
- [ ] Resolver ánh xạ đúng User entity.
- [ ] User thiếu/duplicate/disabled có hành vi an toàn.
- [ ] Session/cookie và multi-replica test pass.
- [ ] Logout/expiry được kiểm tra.
- [ ] Không có token/secret trong logs hoặc artifacts.

### Permission policy

- [ ] Permission matrix được review.
- [ ] Allow và deny test cho user/group/resource đại diện.
- [ ] Direct API test xác nhận backend enforcement.
- [ ] Ownership/group conditions đúng sau migration.
- [ ] Deny → Allow được giải thích và phê duyệt.
- [ ] Policy timeout/error không fail-open.
- [ ] Guest/unauthenticated behavior đúng policy.
- [ ] Audit principal/action/resource/decision có đủ metadata.

### End-to-end và release

- [ ] Catalog, TechDocs, Scaffolder và plugin đại diện pass.
- [ ] External integration dùng sandbox hoặc fixture.
- [ ] Side effects và cleanup được đối soát.
- [ ] Dashboard/alert và runbook đã sẵn sàng.
- [ ] Rollout gate và stop condition được xác định.
- [ ] Có owner cho migration, auth, permission và recovery.
- [ ] Go/Hold/No-Go có bằng chứng và người phê duyệt.

## 16. Ghi nhớ

Một Backstage upgrade chỉ an toàn khi database state, identity và authorization cùng tương thích. Migration cần được chạy thử trên clone đại diện và kiểm tra schema, dữ liệu, lock, hiệu năng cùng mixed-version behavior. Auth cần kiểm tra toàn bộ flow từ redirect/callback tới token validation, resolver, session và group mapping. Permission cần so sánh allow/deny trước và sau, đặc biệt mọi thay đổi có thể mở rộng quyền.

Hãy giữ các test độc lập để khoanh vùng nhanh, sau đó chạy end-to-end để phát hiện tương tác giữa Catalog ownership, sign-in resolver và permission conditions. Định nghĩa hard gate, recovery path và owner trước rollout. Nếu schema đã tiến về phía trước hoặc credential/policy đã thay đổi, đừng giả định rollback image sẽ khôi phục toàn bộ hệ thống; chọn forward-fix hoặc data recovery có kiểm soát và chỉ tiếp tục khi có bằng chứng nghiệm thu.
