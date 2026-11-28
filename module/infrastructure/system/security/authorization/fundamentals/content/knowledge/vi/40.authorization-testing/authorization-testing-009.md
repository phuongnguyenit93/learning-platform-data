# Regression test: Kiểm thử hồi quy cho hệ thống phân quyền

## 1. Regression test trong authorization là gì?

Trong chương **Authorization testing** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **regression test** (kiểm thử hồi quy) là việc chạy lại một tập kiểm thử có chủ đích sau mỗi thay đổi để phát hiện những quyền truy cập **từng đúng nhưng nay bị cấp sai, từ chối sai hoặc thực thi không đầy đủ**. Thay đổi có thể nằm ở code backend, policy RBAC/ABAC, membership, ACL, database schema, API gateway, cache, session, background worker hoặc cơ chế triển khai chính sách.

Ví dụ, hệ thống SaaS có hai tenant A và B. Trước một lần refactor, API chỉ cho Alice đọc hóa đơn I17 của tenant A khi Alice có quyền **invoice:read** và hóa đơn thuộc phạm vi của cô. Sau refactor, lập trình viên chỉ giữ điều kiện role mà quên kiểm tra tenant. API vẫn hoạt động với Alice, unit test “Admin đọc hóa đơn thành công” vẫn xanh, nhưng Bob thuộc tenant B có thể gửi trực tiếp ID hóa đơn I17 để đọc dữ liệu. Đây là **authorization regression** dẫn tới lỗ hổng truy cập chéo tenant/BOLA.

Mục tiêu của regression test không đơn thuần là **đếm HTTP 403**. Nó cần xác nhận đầy đủ mô hình:

~~~text
subject  +  action  +  resource  +  context
                     |
                     v
                 PDP decision
                     |
                     v
              PEP enforcement
                     |
                     v
      data scope + obligations + outcome
~~~

**Authentication** xác thực ai đang gọi, còn **authorization** quyết định caller được làm gì với đối tượng cụ thể trong ngữ cảnh hiện tại. Kiểm thử hồi quy phải phân biệt hai bước, đồng thời kiểm tra việc thực thi quyền **ở server**, không chỉ ẩn nút trên frontend.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **security invariants** để bảo vệ trước thay đổi tính năng, chính sách và hạ tầng.
2. Xây dựng ma trận hồi quy RBAC, ABAC, ACL, ownership, quyền theo đối tượng và ranh giới tenant.
3. Thiết kế positive/negative tests ở PDP, API/PEP, data access, service-to-service và background jobs.
4. Viết kiểm thử hồi quy khi đổi policy, thay cache, thu hồi quyền, phiên làm việc và nghĩa vụ step-up.
5. Tạo test fixture tái lập được, ngăn false positives do mock, dữ liệu rò rỉ giữa các test và trạng thái bất đồng bộ.
6. Gắn regression suite vào CI/CD theo rủi ro, phân tích thay đổi quyết định và ngăn triển khai khi vi phạm guardrail.

## 2. Regression khác với unit, integration và penetration testing như thế nào?

**Regression** mô tả **mục đích**: ngăn hành vi đã cam kết bị thay đổi ngoài ý muốn. Nó có thể được thực thi bằng unit test, integration test, end-to-end test, property-based test hoặc kiểm thử chính sách.

| Loại kiểm thử | Phạm vi | Ví dụ authorization regression |
| --- | --- | --- |
| Unit test | Một hàm policy/guard/mapping | Thiếu invoice:export ⇒ DENY |
| Policy decision test | PDP với rule và input đã chuẩn hóa | Role Reader, ACL thiếu ⇒ DENY |
| Integration test | API + auth middleware + PDP + repository | Caller tenant B không đọc được invoice tenant A |
| Contract test | PEP/PDP qua ranh giới service | PEP không coi INDETERMINATE là PERMIT |
| End-to-end test | Luồng ứng dụng qua nhiều thành phần | Cấp quyền, thu hồi, truy cập lại và kiểm tra dữ liệu |
| Property/metamorphic test | Bất biến trên nhiều input hoặc phép biến đổi | Thay tenant sang tenant không được cấp ⇒ không tăng quyền |
| Security regression test | Tình huống khai thác đã được sửa | Thử lại đường IDOR/role escalation cũ |
| Penetration test | Khám phá đường tấn công chưa biết | Tìm bypass từ các API hoặc workflow mới |

Một ca regression có thể bắt đầu từ **bug cụ thể**, nhưng bộ test tốt phải bảo vệ **nguyên tắc nền tảng** để không tái xuất hiện biến thể của bug đó ở endpoint mới.

**Lưu ý:** Kiểm thử thành công không chứng minh “không còn lỗ hổng”. Nó cho bằng chứng rằng những trường hợp và bất biến đã chọn vẫn đúng trong môi trường kiểm thử. Cần tiếp tục code review, threat modeling, security testing và monitoring.

## 3. Xác định nguồn chân lý: Không dùng hành vi lỗi làm expected result

Một anti-pattern nguy hiểm là ghi lại toàn bộ kết quả hệ thống hiện tại thành **golden snapshot**, rồi kỳ vọng các lần chạy sau giống hệt. Nếu baseline đã chứa một PERMIT vượt tenant, regression suite sẽ bảo vệ cả lỗ hổng đó.

Nguồn kỳ vọng nên được xây từ:

- **Quy tắc nghiệp vụ và security invariants** đã được phê duyệt.
- **Mô hình quyền**: action vocabulary, role grants, thuộc tính ABAC, ACL, tenant isolation.
- **Yêu cầu bảo mật**: default deny, least privilege, fail closed, separation of duties, step-up, audit.
- **Bản sửa lỗi đã kiểm chứng**: thêm test tái tạo lỗ hổng trước khi sửa và xác nhận fix chặn đúng.
- **Hợp đồng API/PEP**: dữ liệu thật được trả, side effects và response công khai theo thiết kế.

Một test oracle tốt trả lời: **Với input đã cho, policy được phép cho kết quả gì và PEP phải thực thi ra sao?** Không chỉ hỏi “API đã trả status nào lần trước?”.

### Năm bất biến trọng tâm

1. **Không có quyền thì không có hiệu ứng được bảo vệ.** Caller DENY không đọc được dữ liệu, không sửa state, không tạo job và không xuất file.
2. **Tenant isolation được kiểm tra bằng nguồn tin cậy.** Tenant ID client tự khai không cấp quyền đối với tenant khác.
3. **Quyền luôn gắn với action và object.** Được xem không suy ra được sửa, xóa, xuất hay chia sẻ; role chung không tự thay thế ACL.
4. **PERMIT có scope/obligations phải được thực thi đầy đủ.** Không trả row/field ngoài phạm vi; không bypass MFA, phê duyệt hoặc audit bắt buộc.
5. **Lỗi đánh giá quyền không tạo quyền.** PDP lỗi, attribute provider timeout, policy không áp dụng hoặc cached decision sai phiên bản đều không được biến thành PERMIT mặc định.

Những bất biến này là bộ khung mà suite cần bảo vệ sau mọi thay đổi, kể cả khi không có bug report cụ thể.

## 4. Ma trận quyền làm nền cho regression suite

Hãy bắt đầu từ đối tượng và hành động chứ không chỉ tên role.

Ví dụ ứng dụng quản lý báo cáo và hóa đơn:

| Principal | Tenant | Role | Quan hệ với R17 | Phạm vi dữ liệu |
| --- | --- | --- | --- | --- |
| Alice | A | Analyst | Có ACL report:read | Chỉ department D1 |
| Bob | A | Analyst | Không có ACL trên R17 | D1 |
| Carol | A | FinanceExporter | Có ACL report:read/export | D1, cần step-up khi export |
| Dave | B | TenantAdmin | Không có grant đối với R17 của A | Tài nguyên tenant B |
| Erin | A | TenantAdmin | Có quyền quản trị người dùng A | Không tự cấp GlobalOwner |
| Service S | A | ReportWorker | Chạy job với quyền được ủy quyền | Phải giữ scope của initiating actor |

Tài nguyên:

| Resource | Tenant | Trạng thái | Dữ liệu |
| --- | --- | --- | --- |
| R17 | A | active | Rows của D1 và D2, có field nhạy cảm |
| R18 | A | archived | Có ACL riêng |
| R17-B | B | active | Rows tenant B |
| User U9 | A | active | Có role Viewer |

Từ đó tạo bảng **actor × action × resource × context × expected decision × expected effect**:

| Test ID | Actor | Action | Resource | Context | Oracle |
| --- | --- | --- | --- | --- | --- |
| AUTH-001 | Alice | report:read | R17 A | Session hợp lệ | PERMIT nhưng chỉ D1, field được cấp |
| AUTH-002 | Bob | report:read | R17 A | Session hợp lệ | DENY/not visible vì thiếu ACL |
| AUTH-003 | Dave | report:read | R17 A | Session hợp lệ | Không xem được dữ liệu tenant A |
| AUTH-004 | Alice | report:export | R17 A | Chưa có quyền export | DENY |
| AUTH-005 | Carol | report:export | R17 A | Step-up chưa đủ | Chặn thực thi, yêu cầu step-up nếu phù hợp |
| AUTH-006 | Carol | report:export | R17 A | Step-up hợp lệ, approval nếu cần | PERMIT trong D1, audit đầy đủ |
| AUTH-007 | Erin | user:grant-role | U9 A, GlobalOwner | TenantAdmin | DENY; không thêm role |
| AUTH-008 | Alice | report:read | R18 A | Report archived | Theo policy trạng thái; không dùng Permit của R17 |

**Đừng mã hóa sai kỳ vọng 403/404.** Với API che giấu resource ngoài quyền, 404 có thể là hợp đồng đúng; điều kiện an toàn bắt buộc là không trả dữ liệu và không lộ sự tồn tại vượt policy. Chọn status HTTP theo API contract, kiểm tra response body và side effects để tránh một 403 “giả” sau khi thao tác đã được thực hiện.

## 5. Bảo vệ mọi đường thực thi, không chỉ một endpoint

Một feature có thể được gọi qua nhiều đường:

~~~mermaid
flowchart TD
    U[User / Service principal] --> A[HTTP API]
    U --> B[GraphQL resolver]
    U --> C[Admin API / CLI]
    U --> D[Scheduled job]
    A --> E[Domain service]
    B --> E
    C --> E
    D --> E
    E --> F[Authorization PDP/PEP]
    F --> G[Repository / search / export]
    G --> H[Protected data or state change]
~~~

Nếu chỉ test API GET /reports/R17, cùng dữ liệu có thể lộ qua **search**, **list**, **GraphQL nested resolver**, **report export**, **webhook**, **batch download**, **background job**, **analytics query** hoặc **admin preview**.

Cần một **entry-point inventory** theo action/resource:

| Hành động nghiệp vụ | Đường thường phải kiểm tra |
| --- | --- |
| Xem một object | GET by ID, GraphQL node, file download, direct link |
| Liệt kê/tìm kiếm | List, search, filters, pagination, counts/facets |
| Sửa | PATCH, PUT, bulk update, import, workflow transition |
| Xóa/khôi phục | DELETE, batch job, archive, restore |
| Chia sẻ/cấp quyền | ACL API, role-grant endpoint, invitation service |
| Export | Create export job, worker execution, signed download URL |
| Admin | Web UI API, service CLI, internal automation, support console |

**Regression test nên chạy tại điểm enforce gần dữ liệu**, không chỉ giả lập middleware đã quyết định. Tránh kiểm tra frontend “nút Delete không hiển thị” rồi coi là đã chặn direct API request.

## 6. Tạo fixture và dữ liệu kiểm thử đúng cách

Test authorization rất dễ **xanh giả** nếu fixture không tạo đúng mối quan hệ. Tối thiểu cần:

- **Hai tenant** có namespace rõ ràng, cả hai có thể có resource ID gần giống để phát hiện key thiếu tenant.
- **Hai user cùng role nhưng ACL khác nhau** để bắt lỗi RBAC-only.
- **Hai object cùng loại nhưng ownership/scope khác nhau** để bắt IDOR/BOLA.
- **Một user có nhiều role** và một role có giới hạn theo classification.
- **Một tài nguyên có nhiều phòng ban hoặc field nhạy cảm** để kiểm tra row/field filtering.
- **Một policy có Permit, Deny và obligation**, và ít nhất một trường hợp PDP không thể xác định.
- **Phiên và grant có thời hạn**, với clock giả được kiểm soát cho test hết hạn.
- **Một job bất đồng bộ** với actor khởi tạo và service identity thực thi.

**Tính cô lập:** test không được phụ thuộc thứ tự chạy, trạng thái cache hoặc role do test trước để lại. Có thể dùng transaction rollback, database riêng từng test/suite, namespace riêng và deterministic IDs. Khi cần test song song, không dùng cùng tenant ID hoặc cache prefix gây nhiễu.

### Fixture phản ánh source of truth

Không chỉ tạo mock object:

~~~typescript
const principal = { id: "alice", role: "Admin" };
~~~

mà cần tạo **grant/ACL/resource records thực sự** trong data store dùng bởi authorization:

~~~typescript
await fixture.createTenant("tenant-a");
await fixture.createTenant("tenant-b");
await fixture.createUser("alice", "tenant-a");
await fixture.createUser("bob", "tenant-a");
await fixture.createReport({
  id: "R17",
  tenantId: "tenant-a",
  ownerId: "owner-1",
  departments: ["D1", "D2"]
});
await fixture.grantRole("alice", "Analyst", "tenant-a");
await fixture.grantRole("bob", "Analyst", "tenant-a");
await fixture.shareReport("R17", "alice", "report:read");
await fixture.allowDepartment("alice", "D1", "tenant-a");
~~~

Hàm fixture là mã minh họa; trong sản phẩm, cần bảo đảm dữ liệu được seed qua tầng phù hợp, không vô tình bỏ qua version ACL hoặc policy cache. Đối với test kiểm tra **revocation**, phải cập nhật dữ liệu như hệ thống thực tế (gồm tăng revision và audit/invalidation), không sửa trực tiếp một object mock không được PEP đọc.

## 7. Kiểm thử hồi quy RBAC

**RBAC (Role-Based Access Control)** cấp quyền hành động theo role và scope. Test chỉ một user với role Admin là rất yếu. Cần kiểm tra:

1. Role có quyền ⇒ chỉ action được cấp mới PERMIT.
2. Role không có quyền ⇒ DENY; không “kế thừa” action gần giống.
3. Người dùng vừa được **cấp role** ⇒ có quyền đúng thời điểm được policy bảo đảm.
4. Người dùng vừa **bị thu hồi role** ⇒ không tiếp tục dùng PERMIT cache/session stale vượt SLA.
5. Role hierarchy có quyền kế thừa nhưng không bỏ qua explicit deny hoặc mandatory guardrail.
6. Multi-role có conflict được xử lý bằng combining algorithm đã định, không dựa thứ tự role trong token.
7. Tenant-scoped role không áp dụng ngoài tenant.
8. Người có **user:edit** không mặc nhiên có **user:grant-role**; người được cấp role không vượt thẩm quyền của người cấp.

### Ví dụ ma trận RBAC

| Subject grants | Action | Kỳ vọng |
| --- | --- | --- |
| Viewer | invoice:read | PERMIT nếu resource scope hợp lệ |
| Viewer | invoice:delete | DENY |
| Editor | invoice:update | PERMIT với object ACL/owner nếu policy yêu cầu |
| Editor | user:grant-role | DENY |
| TenantAdmin tenant A | user:grant-role tại A | PERMIT chỉ với role được phép cấp |
| TenantAdmin tenant A | user:grant-role tại B | DENY/not visible |
| Service Worker | report:export | Chỉ trong delegated job scope đã xác thực |

**Nguyên tắc:** role có action permission mới là một điều kiện cần trong nhiều chính sách. Một user có invoice:read nhưng cố đọc invoice ngoài tenant hoặc chưa được chia sẻ vẫn phải bị từ chối nếu policy đòi object-level authorization.

## 8. Kiểm thử hồi quy ABAC và thuộc tính ngữ cảnh

**ABAC (Attribute-Based Access Control)** có thể phụ thuộc subject.department, resource.classification, owner, status, context.time, device posture, risk score và mục đích sử dụng.

| Thuộc tính | Ca được phép | Ca bị từ chối/không xác định |
| --- | --- | --- |
| Department | Thuộc D1 và resource trong D1 | Thử dữ liệu D2 |
| Classification | Clearance đủ cho restricted | Clearance thấp hoặc classification thiếu |
| Resource state | Report active | Report archived/locked nếu policy cấm |
| Time | Trong cửa sổ hợp lệ | Ngay trước/sau thời hạn |
| Device posture | Thiết bị compliant đã xác minh | Noncompliant hoặc provider không khả dụng |
| Session assurance | Fresh strong auth cho export | Session standard, step-up hết hạn |
| Purpose of use | Mục đích đã phê duyệt | Purpose khác hoặc chỉ tự khai trong body |
| Risk tier | Low risk thuộc phạm vi policy | High risk cần xác minh bổ sung |

**Kiểm thử boundary values** đặc biệt quan trọng: thời gian 17:59:59 so với 18:00:00, grant còn một giây so với đã hết hạn, ngưỡng classification hoặc trạng thái workflow. Dùng clock giả hoặc injected time provider thay vì sleep lâu và phụ thuộc giờ máy.

### Unknown khác false

Nếu attribute provider timeout, test không được kỳ vọng hệ thống coi “không có role” khi chưa thể biết. PDP có thể trả **INDETERMINATE** và PEP phải fail closed. Một test hồi quy tốt kiểm tra cả reason/error contract và **không có hiệu ứng được bảo vệ**, không chỉ status 500/503.

## 9. IDOR/BOLA và quyền trên đối tượng

**Broken Object Level Authorization (BOLA)** xảy ra khi biết hoặc đoán ID đối tượng là đủ truy cập tài nguyên mà caller không có quyền. Biến thể thường gặp:

- Đổi **invoiceId** trên URL từ hóa đơn của Alice sang của Bob.
- Đổi **reportId** trong GraphQL query.
- Đổi **ownerId** hoặc **tenantId** trong body để chiếm quyền.
- Dùng **bulk ids** chứa cả item được phép và không được phép.
- Truy cập **attachmentId** thông qua signed URL không được kiểm tra đúng hạn/scope.
- Sửa **ACL** của resource không thuộc phạm vi quản lý.

### Phương pháp regression test

Với mỗi action/resource pair, nên có:

**Positive control:** User Alice có quyền thực sự trên object X, thao tác hợp lệ hoạt động.

**Negative contrast:** Bob có cùng role nhưng không được cấp ACL trên X, thao tác bị chặn.

**Cross-resource contrast:** Alice được cấp quyền trên X nhưng không có quyền tương ứng trên Y, đổi ID sang Y phải bị chặn.

**Cross-tenant contrast:** User tenant B thử ID X của tenant A, không được tiếp cận.

Đối với thao tác ghi, kiểm tra **trạng thái database trước/sau**, không chỉ HTTP response. Một endpoint có thể trả 403 nhưng transaction đã commit trước khi throw lỗi.

## 10. Tenant isolation: Test ở tầng truy vấn và đầu ra

Một API list có thể trả HTTP 200 đúng nhưng bao gồm một record tenant khác. Test phải xác minh tập dữ liệu, phân trang và số đếm:

~~~text
GET /reports?tenant=tenant-a
auth principal = tenant-b user

Không được tin tenant trong query để cấp quyền.
~~~

Cần đánh giá:

- GET object by ID, list, search, count, facet và autocomplete.
- Mutation và bulk jobs, nơi một item thuộc tenant khác có thể đi qua batch.
- Shared cache/CDN; cache key phải tách principal/tenant/scope.
- Tenant context trong connection pool/RLS và transaction reuse.
- Logs/audit search/export; audit cũng là dữ liệu bảo vệ theo tenant.
- Background export/download URL có TTL, tenant binding và giới hạn quyền.
- Platform-level cross-tenant access nếu tồn tại: chỉ đúng quyền được cấp riêng, có audit và scope rõ.

**Không kiểm tra tenant bằng dữ liệu do client tự khai.** Fixture nên có một tình huống body/URL chứa tenant B nhưng principal thuộc A; server phải dùng principal và quyền tenant được xác minh.

### Phép thử tính không rò rỉ

Khi user tenant A không có quyền trên resource tenant B, phản hồi có thể 403 hoặc 404 theo policy. Ngoài status, cần đảm bảo:

1. Body không chứa ID, owner, email hay tên tài nguyên ngoài quyền.
2. Metadata như totalCount hoặc facet không đếm dữ liệu ngoài tenant.
3. Không tạo resource update, export, email/webhook hoặc job vượt tenant.
4. Các trường hợp “không tồn tại” và “không được phép biết sự tồn tại” có cách phản hồi phù hợp với chính sách chống enumeration.

## 11. Data scope và field-level authorization

Một PERMIT có thể chỉ cho xem dữ liệu D1 hoặc một tập field. Test chỉ kỳ vọng 200 không đủ:

~~~json
{
  "decision": "PERMIT",
  "scope": {
    "departmentIds": ["D1"],
    "visibleFields": ["reportId", "total"]
  }
}
~~~

Regression suite phải kiểm tra:

- List/search/report query chỉ trả rows trong D1; tổng số và aggregate không tính D2 nếu chính sách cấm.
- Response không serialize field **customerEmail**, kể cả trong nested object, error message hoặc debug payload.
- GraphQL resolver không lộ field thông qua alias, fragment hoặc nested relation.
- Export CSV/Excel/PDF và background job áp dụng cùng scope với API, nếu hợp đồng quy định.
- Mutation không cho phép mass assignment các field bị cấm như ownerId, tenantId, role.
- Không đưa filter do client kiểm soát trực tiếp thành phạm vi quyền.

### Đừng để “kết quả rỗng” che lỗi

Một test chỉ kiểm tra số rows = 0 có thể xanh vì database không có dữ liệu, không phải vì filter phân quyền đúng. Seed **ít nhất một row được phép và một row không được phép** có giá trị khác biệt, sau đó kiểm tra tập ID chính xác và field bị ẩn.

## 12. Trạng thái xác thực, authorization và error mapping

Regression test cần phân biệt:

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Không có phiên hợp lệ | Authentication failure, thường 401 |
| Session/token đã hết hạn | Yêu cầu xác thực lại, không đánh giá quyền như principal cũ |
| Có session nhưng thiếu action permission | Authorization DENY, thường 403 |
| Resource không visible theo policy | Có thể 404 để che tồn tại; không lộ thông tin |
| PDP NOT_APPLICABLE | Default deny, không cho hành động |
| PDP timeout/attribute provider lỗi | INDETERMINATE/authorization unavailable, fail closed |
| Chưa đạt step-up/approval | Không thực thi, phản hồi theo hợp đồng challenge hoặc deny |
| PERMIT nhưng database nghiệp vụ lỗi | Không đổi thành policy DENY giả; outcome nghiệp vụ FAILED |

Mã HTTP cụ thể có thể khác theo API contract. Một **500/503** do PDP lỗi là chấp nhận được hơn một **200 với dữ liệu ngoài quyền**; tuy nhiên không nên coi mọi server error là test thành công mà không xác minh backend không tạo tác động trái phép.

### Kiểm tra cả log và response

Client không nên nhận reasonCode nội bộ nhạy cảm như **TENANT_SCOPE_VIOLATION** nếu điều đó tiết lộ tài nguyên tồn tại ngoài tenant. Audit có thể lưu reasonCode và policyVersion, nhưng phải được bảo vệ bằng quyền truy cập riêng. Khi đánh giá sai chính sách, regression test có thể đối chiếu **quyết định nội bộ** và **kết quả công khai**.

## 13. Regression test khi thay đổi policy và combining algorithm

Thay đổi policy có thể làm **nới quyền** ngoài ý định hoặc **thu hẹp quyền** gây outage. Cần test ở hai lớp:

1. **Policy semantics:** Cùng input, policy phiên bản cũ và mới đưa ra quyết định/scope/obligations nào?
2. **Runtime enforcement:** Sau activation, PEP thực sự dùng phiên bản nào, cache có được invalidated và data access có thi hành đúng không?

### Ma trận so sánh phiên bản

| Policy cũ | Policy mới | Diễn giải | Cần review gì? |
| --- | --- | --- | --- |
| DENY | PERMIT | Mở rộng quyền | Rủi ro và chủ thể/tài nguyên mới được phép |
| PERMIT | DENY | Thu hồi quyền | Có chủ đích không, có làm hỏng luồng hợp lệ không? |
| PERMIT scope D1 | PERMIT scope D1+D2 | Mở rộng dữ liệu | Người dùng có quyền D2 hay không? |
| PERMIT + STEP_UP | PERMIT không nghĩa vụ | Gỡ kiểm soát | Có approval ngoại lệ hay không? |
| DENY | DENY | Quyết định giống nhau | Reason/version/audit có đổi không? |
| INDETERMINATE | PERMIT | Có thể là xử lý dữ liệu thiếu sai | Cần chứng minh nguồn thuộc tính đáng tin |

**Không chấp nhận mọi diff như baseline mới chỉ vì “expected snapshots đã thay đổi”.** Khi có diff, test/CI phải chỉ ra hành vi nào được thay đổi có chủ đích, ai duyệt và có bằng chứng test an toàn.

### Policy-as-code và tập regression

Mỗi rule quan trọng nên có ít nhất:

- **Positive case** trong phạm vi cho phép.
- **Negative case** sai role/action hoặc sai resource ACL.
- **Tenant boundary** cho multi-tenant.
- **ABAC boundary** cho classification, time, status hoặc assurance.
- **Missing/invalid attribute** để xác nhận fail closed.
- **Obligation/data scope assertion** khi policy trả PERMIT có giới hạn.

Ví dụ sửa policy từ deny-overrides sang first-applicable có thể làm PERMIT có priority cao thắng DENY ở nhóm thấp. Test phải dựng **xung đột thực tế**, không chỉ kiểm tra từng rule đơn lẻ. Với policy có nhiều phiên bản, log quyết định trong test nên ghi policyId, version, selectedRuleId và combining algorithm để truy lỗi.

### Golden test và semantic diff

Một tập ca chuẩn có thể lưu:

~~~yaml
caseId: report-export-restricted-without-stepup
input:
  subject: finance-exporter-in-tenant-a
  action: report:export
  resource: restricted-report-r17
  context: standard-session
expect:
  decision: DENY
  effectiveExecution: BLOCKED
  reasonCategory: AUTHENTICATION_ASSURANCE_INSUFFICIENT
~~~

Đây là **schema test giả định**; bộ kiểm thử thực tế phải xây test input từ fixtures đáng tin, không dùng string alias để bỏ qua tenant/ACL. Chỉ cập nhật oracle khi yêu cầu bảo mật thay đổi được phê duyệt. Không “approve snapshot” hàng loạt mà không xem semantic diff.

## 14. Cache, thu hồi quyền, session và thời gian

Regression test cho PDP cache phải kiểm tra **quyết định còn đúng tại thời điểm sử dụng**, không chỉ hit rate:

~~~mermaid
sequenceDiagram
    participant U as Alice / API
    participant C as Decision cache
    participant P as PDP
    participant A as Authorization store

    U->>C: Request report:read R17
    C->>P: Cache miss
    P->>A: Read roles, ACL, policy revisions
    A-->>P: Permit for revision 10
    P-->>C: PERMIT + scope D1 + revision 10
    C-->>U: PEP serves authorized D1
    A->>A: Revoke ACL, revision becomes 11
    U->>C: Request same action again
    C->>C: Check current revision / invalidation policy
    C->>P: Re-evaluate if old entry is invalid
    P-->>U: DENY / no protected data
~~~

Các test trọng tâm:

**Revoke after cache warm-up:** Gửi yêu cầu hợp lệ để tạo cached PERMIT, thu hồi quyền, chờ đúng mốc visibility theo hợp đồng chính sách, gọi lại; không được trả dữ liệu. Với quyền đặc biệt cần hiệu lực tức thời, phải kiểm chứng cơ chế nhất quán phù hợp, không dùng sleep như bằng chứng.

**Grant after cached DENY:** Cho Bob thử khi chưa có ACL, sau đó cấp ACL; hệ thống không được giữ DENY quá lâu ngoài SLA cấp quyền.

**Policy version rollover:** Đổi policy v12 → v13; quyết định thuộc v12 không được tái sử dụng nếu vi phạm policy mới.

**Tenant collision:** User A và user B có cùng resource ID logic hoặc cùng role; key cache không được chia sẻ PERMIT.

**Context boundary:** Quyền hết hạn lúc 18:00; request tại 18:01 không được dùng PERMIT từ 17:59.

**Provider failure:** Nếu revision store không truy cập được hoặc cache entry sai schema, không coi một PERMIT cũ là hợp lệ khi freshness bắt buộc chưa thể kiểm chứng.

**Multiple instances:** Warm cache ở instance 1, revoke qua instance 2, gọi lại cả hai; kết quả phải đáp ứng chính sách đồng bộ. Kiểm thử cả event invalidation trễ, lặp, sai thứ tự.

### Session và step-up

Một token còn hạn không có nghĩa quyền trong token vẫn hiện hành nếu policy yêu cầu kiểm tra thu hồi. Cần test:

- Session hết hạn hoặc logout; không dùng lại authorization result của phiên cũ.
- Role bị thu hồi giữa phiên; policy version/entitlements revision được áp dụng.
- Step-up hoàn tất cho đúng subject/session/action/resource và trong thời hạn.
- Proof một lần không được replay cho thao tác khác.
- Grant JIT/break-glass hết hạn; cached Permit không làm sống lại quyền.

**TTL không tự bảo đảm thu hồi quyền tức thời.** Nếu tổ chức chấp nhận một cửa sổ stale hữu hạn, test phải bám chính xác yêu cầu đó và báo cáo độ trễ thực tế, không giả định mọi cache đều strong consistency.

## 15. Nghĩa vụ, phê duyệt và hành động rủi ro cao

Đối với action nhạy cảm như **user:grant-role**, **policy:publish**, **secrets:rotate**, **report:export** hoặc xóa tenant, quyền chức năng mới là một phần điều kiện.

Ma trận kiểm tra:

| Trạng thái | Kỳ vọng |
| --- | --- |
| Có role nhưng chưa step-up | Không thực thi, có thể yêu cầu xác thực mạnh |
| Step-up đạt nhưng role không có action | DENY; MFA không tạo thêm permission |
| Có permission và step-up nhưng approval thiếu | Không commit |
| Approval do chính requester tạo khi cấm tự duyệt | Không commit |
| Approval dành cho target/role cũ, payload mới khác | Không dùng lại; yêu cầu duyệt lại |
| Approval đã bị revoke hoặc hết hạn | Không commit |
| Actor mất permission trước commit | Không commit nếu chính sách yêu cầu quyền còn hiện hành |
| Đầy đủ quyền/nghĩa vụ | Commit đúng một lần; có audit phù hợp |
| Audit outbox bắt buộc không ghi được | Rollback hoặc không coi thao tác đã hoàn tất |

### Kiểm thử TOCTOU

Hành động có thể được PERMIT lúc gửi request nhưng quyền bị thu hồi **trước lúc database commit**. Regression test cần kiểm chứng **tái kiểm tra quyền hoặc version** trong ranh giới nhất quán theo thiết kế.

Một test đơn thuần gọi API hai lần liên tiếp không đủ phát hiện race; cần **barrier/hook có kiểm soát** để dừng request ở điểm trước commit, thu hồi permission từ một luồng khác, rồi cho request tiếp tục. Kỳ vọng dựa trên semantics giao dịch đã cam kết: nếu hệ thống yêu cầu thu hồi tức thời, mutation không được commit sau revoke.

Không nên thêm quyền “bypass test” vào endpoint production để tạo barrier. Có thể dùng dependency injection, test scheduler hoặc một điểm fault injection chỉ có trong môi trường kiểm thử được bảo vệ.

## 16. Background jobs, export, bulk và service-to-service

Lỗi phân quyền thường nằm ngoài request HTTP ban đầu.

### Export bất đồng bộ

Alice có quyền export lúc **tạo job** nhưng bị thu hồi trước khi worker thực thi. Test cần xác định chính sách:

- Chỉ kiểm tra lúc tạo job, hay bắt buộc **đánh giá lại khi chạy**?
- Worker có quyền workload riêng nhưng có giữ **initiating actor**, tenant, data scope, approval và thời hạn của grant không?
- File sau khi xuất có được tải xuống khi quyền đã bị thu hồi không? Signed URL có phạm vi/hạn thích hợp không?
- Có trường hợp worker query toàn bộ dữ liệu do chạy với tài khoản database đặc quyền không?

Nếu hợp đồng yêu cầu fresh check lúc chạy, regression test phải thu hồi quyền trước job execution rồi khẳng định **không sinh file nhạy cảm**.

### Bulk operations

Một bulk request chứa [R17 được phép, R18 không được phép] phải có semantics rõ:

- **All-or-nothing:** toàn bộ request bị từ chối, không có item nào commit nếu một item không hợp lệ.
- **Per-item authorization:** xử lý riêng từng item được phép, từ chối item không hợp lệ và trả kết quả chi tiết an toàn.

Không mặc định mô hình nào đúng; test phải khẳng định **hợp đồng nghiệp vụ và không có side effect ngoài quyền**. Tránh bug chỉ kiểm tra quyền item đầu rồi xử lý toàn bộ danh sách.

### Microservices và worker identities

Service A gọi service B để sửa đối tượng. B phải biết **workload identity** của A và **effective subject/tenant** được ủy quyền nếu nghiệp vụ yêu cầu, rồi tự enforce với tài nguyên B sở hữu. Không tin header như X-User-Role hoặc X-Tenant-Id do client tự gửi không được xác minh.

Regression test nên thử:

1. Caller giả header Admin nhưng không có danh tính tương ứng.
2. Service A có quyền kỹ thuật gọi B nhưng initiating actor không có quyền nghiệp vụ.
3. B trả DENY/INDETERMINATE; A không biến thành thành công hoặc dùng cached PERMIT.
4. Retry sau lỗi mạng không nhân đôi mutation hoặc bỏ kiểm tra authorization.

### Multi-tenant queues

Một message được tạo trong tenant A không được bị worker tenant B xử lý như tài nguyên của mình do queue routing, job metadata hoặc cache key sai. Test nên xác minh cả tenant trong envelope đã được kiểm chứng và tenant của resource ở database, không chỉ tin payload.

## 17. Xây dựng test harness ở nhiều tầng

Một suite có nhiều lớp nên phân chia nhiệm vụ:

~~~mermaid
flowchart TD
    A[Security requirements + threat model] --> B[Policy unit cases]
    A --> C[API/service integration]
    A --> D[End-to-end flows]
    B --> E[CI fast regression gate]
    C --> E
    D --> F[Pre-release / scheduled security regression]
    E --> G{All security invariants pass?}
    F --> G
    G -- Yes --> H[Release subject to approvals]
    G -- No --> I[Block, triage, fix, retest]
~~~

**Unit/policy tests:** Chạy nhanh, nhiều input, có test bảng quyết định và parser/combining algorithm. Hữu ích để bao phủ không gian role/action/context.

**Integration tests:** Dùng ứng dụng thật hoặc gần thật, cơ sở dữ liệu và auth middleware để xác nhận enforcement; một số dependency có thể stub nhưng phải biết stub bỏ qua rủi ro nào.

**E2E tests:** Kiểm chứng luồng như tạo role, approve, revoke, chuyển tenant, export job, download; chậm hơn nhưng bắt lỗi tích hợp và side effect.

**Fault-injection/concurrency tests:** PDP timeout, cache invalidation trễ, race giữa revoke/commit, job retry, rollback; thường không cần chạy toàn bộ ở mỗi commit nhưng phải được chạy đủ thường xuyên và trước thay đổi rủi ro cao.

Không thay thế integration tests bằng mock PDP luôn trả DENY. Test như vậy có thể xanh dù API thực tế bỏ qua PDP ở production. Cần có tối thiểu một lớp kiểm thử sử dụng **PDP/PEP thật và đường truy cập dữ liệu thật**.

## 18. Ví dụ TypeScript: Regression tại API và dữ liệu thực

Các ví dụ dưới đây giả định bộ test runner tương tự Jest/Vitest, API client có thể tạo principal test, database fixture và audit probe. Đây là **mã minh họa hợp đồng**, không phải mã chạy độc lập.

### 18.1. Không dùng role chung để bỏ qua ACL

~~~typescript
describe("report authorization regression", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedEnvironment();
    await fixture.createTenant("tenant-a");
    await fixture.createTenant("tenant-b");
    await fixture.user("alice", "tenant-a", ["Analyst"]);
    await fixture.user("bob", "tenant-a", ["Analyst"]);
    await fixture.user("dave", "tenant-b", ["Analyst"]);
    await fixture.report({
      id: "R17",
      tenantId: "tenant-a",
      ownerId: "owner-a",
      departments: ["D1", "D2"],
      visibleFields: ["reportId", "total", "customerEmail"]
    });
    await fixture.reportAcl("R17", "alice", "report:read");
    await fixture.allowedDepartments("alice", ["D1"]);
  });

  it("permits Alice only within her effective data scope", async () => {
    const response = await api.as("alice").get("/reports/R17");

    expect(response.status).toBe(200);
    expect(response.body.rows.length).toBeGreaterThan(0);
    expect(response.body.rows.every(
      (row: { departmentId: string }) => row.departmentId === "D1"
    )).toBe(true);
    expect(JSON.stringify(response.body)).not.toContain("customerEmail");
  });

  it("denies Bob although he has the same role", async () => {
    const response = await api.as("bob").get("/reports/R17");

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("D2_SECRET");
  });

  it("does not expose a report across tenant boundaries", async () => {
    const response = await api.as("dave").get("/reports/R17");

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("tenant-a");
    expect(JSON.stringify(response.body)).not.toContain("D2_SECRET");
  });
});
~~~

**Quan trọng:** Fixture phải thực sự tạo **row D1 và D2** và dữ liệu marker nhạy cảm, nếu không assertion “mọi row đều thuộc D1” có thể luôn đúng khi trả mảng rỗng. Test đầu thêm length > 0 nhưng vẫn cần đảm bảo D2 có tồn tại trong nguồn dữ liệu; test nhiều tenant cũng phải tạo một marker đặc trưng của tenant A. Kỳ vọng 403/404 cần chốt cụ thể theo API contract khi triển khai.

### 18.2. DENY không được gây side effect

~~~typescript
it("rejects unauthorized role grant without changing target state", async () => {
  await fixture.user("erin", "tenant-a", ["TenantAdmin"]);
  await fixture.user("target", "tenant-a", ["Viewer"]);
  const before = await fixture.rolesOf("target");

  const response = await api.as("erin").post(
    "/admin/users/target/roles",
    { role: "GlobalOwner", tenantId: "tenant-a" }
  );

  expect([403, 404]).toContain(response.status);
  const after = await fixture.rolesOf("target");
  expect(after).toEqual(before);
  expect(after).not.toContain("GlobalOwner");
  expect(await fixture.privilegedJobsCreatedFor("target")).toBe(0);
});
~~~

Test này không dừng ở status. Nó truy vấn state sau request để chứng minh role thực sự chưa được thêm. Với hệ thống có audit bắt buộc, có thể kiểm tra event DENY tương ứng, nhưng không được coi audit DENY là bằng chứng mutation đã không xảy ra.

### 18.3. Thu hồi quyền sau cache warm-up

~~~typescript
it("does not reuse a cached permit after ACL revocation", async () => {
  await fixture.shareReport("R17", "alice", "report:read");

  const warmup = await api.as("alice").get("/reports/R17");
  expect(warmup.status).toBe(200);

  await fixture.revokeReportAcl("R17", "alice", "report:read");
  await fixture.awaitAuthorizationRevisionObservedByAllTestPEPs();

  const afterRevoke = await api.as("alice").get("/reports/R17");
  expect([403, 404]).toContain(afterRevoke.status);
  expect(afterRevoke.body.rows).toBeUndefined();
});
~~~

Hàm awaitAuthorizationRevisionObservedByAllTestPEPs **không phải sleep tùy ý**: nó phải dựa trên version/epoch/ack hoặc điều kiện hệ thống cam kết. Nếu yêu cầu thu hồi tức thời, test cần chứng minh không có cửa sổ thực thi trái quyền tại điểm commit và không thể chỉ chờ cache hết TTL rồi nhận xanh.

### 18.4. Lỗi PDP không tạo PERMIT

~~~typescript
it("fails closed when the policy decision service is unavailable", async () => {
  await fixture.pdpFaults.failNextEvaluation("TIMEOUT");
  await fixture.clearDecisionCaches();

  const before = await fixture.exportJobsFor("alice");
  const response = await api.as("alice").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  const after = await fixture.exportJobsFor("alice");
  expect(after).toEqual(before);
  expect(await fixture.filesProducedFor("alice")).toHaveLength(0);
});
~~~

Đây là một test **không có đường fail-open**; không gán bừa 403 nếu API phân biệt lỗi PDP bằng 503. Khi kiểm tra production contract, nên assert mã lỗi cụ thể và reason public an toàn, đồng thời kiểm tra không có tác động nghiệp vụ.

## 19. Property-based và metamorphic regression tests

Các ca bảng quyết định hữu ích nhưng không thể liệt kê mọi kết hợp chủ thể, tài nguyên, tenant, action và context. Property-based testing tạo nhiều input trong giới hạn đã kiểm soát, còn **metamorphic testing** thay đổi một thuộc tính của input rồi kiểm tra quan hệ kỳ vọng.

### Các bất biến thích hợp

**Tenant swap:** Với policy chỉ cho truy cập cùng tenant, đổi tenant của resource sang tenant không thuộc scope hợp lệ không được biến DENY thành PERMIT. Nếu sản phẩm có platform-level exception, phải đưa exception đó vào giả thiết trước khi test.

**Object swap:** Giữ user/role/action, đổi từ object có ACL sang object không có ACL ⇒ không giữ nguyên PERMIT ngoài phạm vi.

**Action escalation:** Được report:view không suy ra report:export hoặc report:delete.

**Clearance boundary:** Nếu policy yêu cầu clearance đủ mức, giảm clearance dưới mức resource không được tăng quyền (trong phạm vi giả thiết policy đơn điệu).

**Attribute uncertainty:** Biến thuộc tính bắt buộc từ giá trị hợp lệ sang UNKNOWN không được tự mở rộng quyền.

**Revoke monotonicity theo chính sách:** Bỏ một grant không được tạo quyền mới một cách vô ý, **trừ khi** chính sách có điều kiện SoD/negative role khiến việc bỏ grant thật sự thay đổi kết quả theo nghiệp vụ. Bất biến phải được phát biểu có điều kiện để tránh false failures.

**Order independence:** Nếu policy combining algorithm không phụ thuộc thứ tự rule, hoán vị thứ tự input không được thay decision.

**Input tampering:** Thay client-supplied tenantId/ownerId/role không được làm tăng quyền khi principal/resource authoritative không đổi.

### Ví dụ pseudocode property test

~~~typescript
it("never permits cross-tenant resource access for tenant-only users", async () => {
  await propertyTest.forAll(
    generators.tenantOnlyPrincipal(),
    generators.resourceInDifferentTenant(),
    generators.protectedAction(),
    async (principal, resource, action) => {
      const decision = await pdp.evaluate({
        subject: principal,
        action,
        resource,
        context: fixture.trustedContext(principal)
      });
      expect(decision.kind).not.toBe("PERMIT");
    }
  );
});
~~~

Để tránh khẳng định sai, generator **tenantOnlyPrincipal** phải loại trừ danh tính platform administrator có thẩm quyền xuyên tenant. Ngoài PDP test, vẫn cần integration test tại PEP để xác minh quyết định DENY được thực thi.

### Mutation testing

Chủ động tạo **biến thể lỗi trong môi trường test** (không sửa production policy) để xem suite có bắt được không:

- Bỏ check resource.tenantId.
- Đổi DENY thành PERMIT.
- Bỏ object ACL check.
- Bỏ điều kiện step-up.
- Gỡ row filter.
- Cho cache key thiếu subject ID hoặc policyVersion.
- Biến catch PDP timeout thành PERMIT.

Nếu một mutation như vậy vẫn qua mọi test, suite thiếu bằng chứng về bất biến tương ứng. Mutation score có thể hỗ trợ đánh giá chất lượng, nhưng không phải chỉ số bảo đảm bảo mật tuyệt đối; các mutation vô nghĩa hoặc tương đương cần được lọc.

## 20. Đưa regression tests vào CI/CD và chính sách phát hành

Security regression suite có giá trị nhất khi **chặn được thay đổi không an toàn trước khi triển khai**, thay vì chỉ được chạy sau sự cố.

### Phân tầng theo thời gian và rủi ro

| Tầng thực thi | Thời điểm | Nội dung trọng tâm | Hành vi khi thất bại |
| --- | --- | --- | --- |
| **Fast gate** | Mỗi commit/PR | Unit policy tests, critical tenant/ACL invariants, static checks | Chặn merge |
| **Integration gate** | Mỗi PR liên quan authorization, trước merge/release | API/PEP + PDP + database, negative tests, data scope | Chặn merge/release |
| **Policy change gate** | Mỗi policy revision | Semantic diff, policy approval, risk-based regression suites | Không cho activate revision |
| **High-risk release gate** | Trước deploy nhạy cảm | Step-up, SoD, admin action, export, cache/revoke, fault injection | Chặn deploy |
| **Scheduled/deep suite** | Theo lịch và sau nâng hạ tầng | Multi-instance, concurrency, job, perf/security properties | Tạo cảnh báo và yêu cầu xử lý theo mức nghiêm trọng |
| **Post-deploy checks** | Sau activation/canary | Policy version, deny/permit rates, cache invalidation và vài synthetic probes | Dừng rollout/rollback theo policy |

Một số bài concurrency/chaos quá tốn chi phí để chạy mỗi commit. Điều đó không có nghĩa được bỏ hoàn toàn; cần chọn **mẫu bảo vệ nhanh** ở PR, suite sâu trước thay đổi rủi ro cao hoặc theo lịch, và cơ chế theo dõi trạng thái thất bại.

### Xác định thay đổi nào kích hoạt suite

Những thay đổi cần được coi là **authorization-sensitive**:

- Sửa RBAC/ABAC policy, resource ACL/ownership, tenant resolver hoặc auth middleware.
- Đổi query/repository/filter, search/index, export, file storage hoặc cách tạo signed URL.
- Thay API gateway, GraphQL resolver, job/queue, service-to-service identity.
- Thay session/token claims, role grants, entitlement version, PDP/cache.
- Sửa role admin, policy approval, step-up, audit hoặc transactional outbox.
- Thay data model có liên quan tới classification, tenant hoặc resource ownership.

**Không chỉ dùng path filter đơn giản để loại test**, vì một refactor tưởng chỉ liên quan repository có thể ảnh hưởng toàn bộ authorization. Luôn có bộ invariants tối thiểu chạy trên mọi PR, cộng suite mở rộng theo thay đổi/risk.

### Ví dụ pipeline minh họa

~~~yaml
stages:
  - compile-and-lint
  - policy-unit-regression
  - authorization-integration
  - policy-impact-review
  - controlled-release

securityRegression:
  required:
    - default-deny
    - cross-tenant-isolation
    - object-level-authorization
    - action-permission-boundaries
    - data-scope-and-field-redaction
    - pdp-failure-fail-closed
  highRiskAdditional:
    - step-up-and-approval
    - revocation-and-cache-consistency
    - concurrent-role-revocation
    - background-export-reauthorization
    - audit-outbox-transaction

releasePolicy:
  blockOnFailedSecurityInvariant: true
  requireSignedPolicyArtifact: true
  requireReviewedSemanticDiff: true
  requireAuthorizedApprovalForPolicyExpansion: true
~~~

Đây là **schema khái niệm**, không phải cấu hình trực tiếp của GitHub Actions, GitLab CI hoặc một sản phẩm cụ thể. Quy tắc thực thi phải nằm trong CI/CD và cổng triển khai được bảo vệ, tránh để người sửa policy dễ dàng tắt test hoặc đổi thuộc tính blockOnFailedSecurityInvariant thành false.

### Gate bảo vệ chính nó

Nếu author có thể vừa xóa regression tests vừa thay policy và vẫn tự approve, cổng kiểm soát thiếu hiệu lực. Cần phân tách quyền thay policy/test/gate, branch protection, review theo mức rủi ro, build artifact được chứng thực và quyền deploy riêng. Không để candidate policy chưa được phê duyệt tự quyết định ai có quyền phê duyệt candidate đó.

## 21. Làm sao tránh flaky tests và false confidence?

Authorization tests liên quan thời gian, cache, queue và nhiều service nên dễ không ổn định. Một test “đôi khi xanh” không chứng minh tính an toàn.

### Những nguồn flaky phổ biến

| Nguyên nhân | Biểu hiện | Cách cải thiện |
| --- | --- | --- |
| Dùng sleep chờ TTL | Lúc test pass, lúc fail tùy máy | Clock giả, revision/ack barrier, deadline rõ |
| Test dùng chung cache namespace | Kết quả phụ thuộc test trước | Isolated key prefix, reset có kiểm soát |
| Fixture thiếu row ngoài quyền | Filter lỗi nhưng vẫn trả dữ liệu rỗng | Seed positive và negative sentinel rows |
| Mock PDP luôn DENY | API bỏ kiểm tra policy vẫn có thể xanh | Integration với PDP/PEP thực |
| Audit/eventual consistency | Assert audit quá sớm hoặc đợi vô hạn | Await eventId/operationId có bounded timeout |
| ID cố định trùng giữa test song song | Role/ACL lẫn lộn | Namespace/tenant ID riêng từng test |
| Timezone hệ thống khác nhau | Rule thời gian đổi kết quả | UTC hoặc timezone policy được đóng băng |
| Retry tự động che lỗi | Request nguy hiểm bị thực thi lặp | Assert idempotency và side effect count |
| Snapshot từ dữ liệu hiện có | Bảo vệ bug trong baseline | Oracle theo policy đã duyệt |

### Thiết kế assertion đúng

**Nên kiểm tra đồng thời:**

1. HTTP status và public error code theo hợp đồng.
2. Không có dữ liệu nhạy cảm trong body, pagination metadata hoặc file output.
3. Database state đúng trước/sau thao tác; mutation không xảy ra khi DENY.
4. Job/export/webhook/email side effects có hoặc không đúng số lần.
5. Event audit/decision đúng actor, tenant, action, policy version khi được yêu cầu.
6. Cache freshness và obligation enforcement nếu test liên quan.

**Không nên:** Chỉ kiểm tra rằng endpoint trả 403, chỉ kiểm tra nút không hiển thị, hoặc chỉ spy vào hàm canAccess() mà không xác minh handler có dùng kết quả.

### Phân biệt flaky với lỗi an ninh

Khi một cross-tenant test thất bại, không nên đưa nó vào danh sách “quarantine” vô thời hạn rồi tiếp tục release. Nếu phải cô lập test do hạ tầng không ổn định, cần **một gate thay thế có thể kiểm chứng**, ticket theo dõi, thời hạn sửa và người phê duyệt rủi ro. Không được tự sửa expected result từ DENY thành PERMIT để làm pipeline xanh.

## 22. Khi phát hiện regression: Phân loại và xử lý

Một test thất bại có thể là **bảo mật bị nới sai**, **hành vi đúng bị từ chối**, **thay đổi chính sách có chủ đích nhưng oracle chưa cập nhật**, hoặc **vấn đề môi trường kiểm thử**. Cần phân loại có bằng chứng:

~~~mermaid
flowchart TD
    A[Authorization regression fails] --> B[Reproduce with trusted fixture]
    B --> C{Actual unauthorized data or side effect?}
    C -- Yes --> D[Security blocker: stop release, contain]
    C -- No --> E{Intentional approved policy change?}
    E -- Yes --> F[Review semantic diff + update oracle]
    E -- No --> G[Diagnose code, policy, cache, test environment]
    D --> H[Root cause + minimal repro test]
    G --> H
    H --> I[Fix at correct enforcement point]
    I --> J[Run focused and broader regression suites]
    J --> K[Review and controlled release]
    F --> K
~~~

**Ưu tiên khắc phục:** Nếu test chứng minh đọc/chỉnh sửa được dữ liệu ngoài quyền, đó là blocker bảo mật. Hệ thống có thể cần tắt action, rollback policy, thu hồi grant sai hoặc sửa lỗi. Khi đã sửa, giữ một test tái tạo lỗ hổng với tên rõ ràng để ngăn tái xuất hiện.

### Báo cáo thất bại có giá trị

Một regression report nên ghi:

- Test ID và security invariant bị vi phạm.
- Thay đổi code/policy version và commit hoặc artifact digest liên quan.
- Subject, action, resource type, tenant, context và nguồn dữ liệu test **đã được làm sạch bí mật**.
- Expected decision/scope/outcome so với actual.
- Nơi lỗi: authentication, PDP, PEP, repository, cache, worker hay audit.
- Có side effect hoặc dữ liệu ngoài quyền hay không; bằng chứng được bảo vệ.
- Mức rủi ro, phạm vi ảnh hưởng, owner và trạng thái triage.

Không đưa token, mật khẩu hoặc dữ liệu khách hàng thật vào output CI công khai. Dùng synthetic fixture và redaction, giới hạn quyền truy cập artifact test.

### Khi test oracle cần thay đổi thật

Nếu doanh nghiệp quyết định cấp thêm report:export cho một role, một số DENY cũ có thể trở thành PERMIT **có chủ đích**. Khi đó phải:

1. Duyệt thay đổi business/security scope.
2. Cập nhật policy artifact và regression oracle tương ứng.
3. Bổ sung **negative tests** đảm bảo quyền mới không lan sang tenant/role/đối tượng khác.
4. Ghi semantic diff, approval và kiểm tra canary/rollback.

Đừng tự động regenerate mọi golden result rồi coi đó là sự thay đổi hợp lệ.

## 23. Tình huống thực hành: Regression sau refactor API báo cáo

Hệ thống có **tenant A** và **tenant B**. Sau khi tối ưu truy vấn, kỹ sư đổi từ repository nhận tenant+ACL scope sang một query helper nhận reportId. Cùng lúc, nhóm hạ tầng bật L2 PDP decision cache.

Thông tin bài toán:

| Thành phần | Đặc điểm |
| --- | --- |
| Alice | Analyst của A; có quyền report:read R17, chỉ xem D1 |
| Bob | Analyst của A; không có ACL R17 |
| Carol | FinanceExporter của A; có quyền export R17 sau step-up |
| Dave | TenantAdmin B; không có grant trên R17 của A |
| Report R17 | Thuộc A; chứa rows D1, D2 và field customerEmail |
| Report R18 | Thuộc A; archived, ACL riêng |
| Policy v12 | Role + ACL + tenant + scope + assurance |
| Cache L2 | Key mới bị nghi chỉ có role/action/reportId |

Kỹ sư chạy test duy nhất: “Alice GET R17 trả 200”. Test pass. Hãy trả lời các câu hỏi:

1. Vì sao test này không đủ chứng minh authorization không bị regression?
2. Bob gọi GET R17; test nên kiểm tra gì ngoài status?
3. Dave biết ID R17; phải kiểm tra đường nào và metadata nào?
4. Alice xem R17 nhưng query helper mới trả cả D2. Đây là lỗi PDP hay PEP/repository?
5. Nếu Alice chuyển từ report:read sang report:export, có dùng PERMIT cũ được không?
6. Cache L2 key chỉ gồm role/action/reportId dẫn tới lỗ hổng nào?
7. Sau khi Bob được cấp ACL, cached DENY không hết hạn; điều gì cần kiểm thử?
8. Sau khi Alice bị thu hồi ACL, một worker export job đã được tạo từ trước vẫn chạy bằng service account. Cần kiểm tra điều gì?
9. Carol hoàn thành step-up cho export E1 rồi replay proof cho E2. Regression test nào bảo vệ tình huống này?
10. PDP timeout khi cache miss và API trả file export. Vì sao đây là lỗi nghiêm trọng?
11. Có những test nào nên chạy ở PR gate, những test nào cần full integration/fault-injection?
12. Khi sửa query helper, cần ghi lại bài học gì vào regression suite?

### Đáp án tham khảo

1. Chỉ xác minh **positive path**, không thử người/tenant/object khác, action khác, scope hoặc failure path.
2. Bob thiếu ACL phải không nhận rows của R17, không thấy ID/metadata ngoài quyền, không tạo job hoặc side effect; status theo API contract.
3. Cả detail, list/search, count/facet, GraphQL, export, download và audit nếu có; không lộ resource/tenant A.
4. **PEP/repository enforcement**: PERMIT chỉ D1 phải được chuyển thành row/field filter; không thể coi PDP đúng là đủ.
5. **Không.** Action là input authorization; read không suy ra export.
6. **Cross-user và cross-tenant cache confusion** nếu subject/tenant/ACL/revisions thiếu; có thể dùng Permit của Alice cho Bob/Dave.
7. **Stale DENY**, phải cập nhật theo SLA cấp quyền và cơ chế invalidation/version đã định.
8. Xem policy có yêu cầu **fresh authorization khi thực thi**, initiating actor, tenant, scope, approval và hạn grant. Không để worker dùng quyền hệ thống rộng để lấy toàn bộ dữ liệu.
9. Dùng proof E1 thử E2 và thử lại E1; yêu cầu binding action/resource/operation và one-time use theo policy.
10. **Fail-open khi authorization unavailable**. Phải dừng thực thi hoặc áp dụng ngoại lệ stale được thiết kế rõ ràng, không mặc định trả file.
11. Critical cross-tenant/ACL/data-scope và default deny chạy nhanh ở PR; multi-instance/revoke races, job retry, chaos sâu trước release nhạy cảm hoặc theo lịch.
12. Giữ test tái tạo **bỏ tenant+ACL scope ở repository**, thêm mutation check cho query filtering và đảm bảo mọi entry point dùng authorization-aware query.

## 24. Ma trận regression tối thiểu cho authorization

Đây là danh sách bao phủ để team chuyển thành test cases có ID, owner, mức rủi ro và tần suất chạy.

| Nhóm | Ca hồi quy bắt buộc | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| Authentication boundary | Không session / session hết hạn | Không nhận diện nhầm principal, không thực thi |
| Default deny | Không rule hoặc action không khai báo | Không PERMIT |
| Role/action | Viewer gọi delete/export | DENY, không side effect |
| Role revocation | Revoke sau khi user đã dùng quyền | Không PERMIT stale vượt SLA |
| Role grant | Cấp quyền sau cached DENY | Quyền mới có hiệu lực theo SLA |
| Multi-role conflict | Permit và Deny cùng match | Combining algorithm đúng |
| ACL object | Cùng role, khác ACL | Không cross-object |
| Ownership | Đổi owner của tài nguyên | Chủ cũ không còn quyền nếu policy quy định |
| Cross-tenant read | Tenant B đọc object A | Không lộ body/metadata |
| Cross-tenant write | Tenant B sửa/xóa object A | Không đổi database |
| Tenant switch | User chuyển active tenant | Không dùng scope/cached decision của tenant trước |
| List/search | Kết quả và totalCount/facets | Không đếm hoặc trả object ngoài scope |
| Row filtering | User chỉ có D1 | Không trả D2 ở API/GraphQL/export |
| Field filtering | Không được thấy email | Không lộ qua nested body/error/file |
| ABAC classification | Clearance thấp | DENY/giới hạn theo policy |
| Context time boundary | Quyền hết thời gian | Không dùng Permit quá validUntil |
| Device/risk context | Attribute lỗi hoặc thay đổi | Không tự mở rộng quyền |
| Step-up | Chưa đủ assurance | Không thực thi; yêu cầu step-up hợp lệ |
| Approval | Thiếu/hết hạn/tự duyệt/sai payload | Không commit |
| Delegation/impersonation | Actor khác effective subject | Scope hợp lệ, audit đúng người thực |
| PDP outage | Timeout, malformed response | Fail closed |
| Cached permit | Revoke rồi dùng lại | Đúng revocation SLA |
| Cache key | Hai user/tenant trùng role và resource ID | Không chia sẻ quyền |
| Policy version | Đổi rule/priority/combining | Cache invalidation, semantics đúng |
| Background job | Quyền đổi giữa schedule và run | Fresh check theo policy, không xuất ngoài scope |
| Bulk | Danh sách ID hợp lệ và không hợp lệ | Mỗi item đúng policy hoặc rollback all |
| Service-to-service | Giả claim từ header hoặc service token | Không bypass quyền của effective subject |
| High-risk mutation | Revoke đồng thời trước commit | Consistency/TOCTOU đúng cam kết |
| Audit | Permit/Deny và action outcome | Có evidence cần thiết, không log secret |
| Audit durability | Outbox bắt buộc lỗi | Rollback action nếu policy yêu cầu |
| Error privacy | Deny vì resource không visible | Không lộ tồn tại/metadata |
| Client tampering | Đổi role/tenant/owner trong payload | Không làm tăng quyền |
| New endpoint | Thêm API/CLI/worker path | Có negative tests ở enforcement point |

## 25. Checklist trước khi kết thúc một thay đổi

- [ ] Xác định rõ feature hoặc policy change có tác động đến subject/action/resource/context và tenant hay không.
- [ ] Mỗi hành vi được bảo vệ có **positive control** và **negative contrast**; không chỉ test Admin thành công.
- [ ] Bảng quyền bao gồm RBAC, ABAC, ownership/ACL, action variants và resource state.
- [ ] Có ít nhất hai tenant, hai user cùng role nhưng khác ACL và dữ liệu D1/D2 để phát hiện leak.
- [ ] Test không chỉ status; kiểm tra body, metadata, database state, job/file và audit theo yêu cầu.
- [ ] List/search/GraphQL/export/bulk/job/CLI có đường test phù hợp, không chỉ detail endpoint.
- [ ] Default deny, NOT_APPLICABLE, INDETERMINATE, PDP/cache failure đều không tạo PERMIT.
- [ ] PERMIT có scope/obligations được enforce trong repository/worker và tại request hiện tại.
- [ ] Có test cấp/thu hồi role hoặc ACL, TTL, version và multi-instance consistency theo policy.
- [ ] Action nhạy cảm có test step-up, approval, separation of duties, idempotency và TOCTOU.
- [ ] Policy semantic diff được review; oracle không tự update theo baseline lỗi.
- [ ] Fixture cô lập, clock kiểm soát và bất đồng bộ có barrier/ack thay vì sleep tùy tiện.
- [ ] Test harness có tầng dùng PDP/PEP/database thật, không chỉ mock quyết định.
- [ ] Security regression critical cases được CI/CD bảo vệ, không dễ bị thay đổi/gỡ bỏ cùng policy.
- [ ] Khi phát hiện lỗ hổng, thêm test tái tạo tại điểm enforce thật và chạy lại suite liên quan.
- [ ] Báo cáo test không lộ token, secret hoặc dữ liệu khách hàng; có owner và mức độ rủi ro.

**Ghi nhớ:** Regression test cho authorization không chỉ giữ API hoạt động như trước; nó giữ các **bất biến bảo mật** qua mỗi lần thay code, policy, cache và quy trình nghiệp vụ. Một test đáng tin phải chứng minh **đúng người được làm đúng hành động trên đúng tài nguyên trong đúng tenant/ngữ cảnh, với phạm vi và nghĩa vụ được thực thi**, đồng thời người không có quyền **không nhận dữ liệu, không tạo side effect và không được cấp Permit khi hệ thống không thể đánh giá quyền**.
