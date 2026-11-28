# Đã có test âm tính: checklist phân quyền trước khi đưa hệ thống lên production

## Mục tiêu bài học

Trong chương **Checklist production** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, tiêu chí **“Đã có test âm tính”** đòi hỏi một điều cụ thể: trước khi phát hành, nhóm phát triển phải có **bằng chứng thực thi** rằng các yêu cầu **không được phép** đã bị chặn trên những đường truy cập quan trọng, kể cả khi caller có danh tính hợp lệ và biết tài nguyên.

Bài này liên kết phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)** với RBAC, ABAC, object-level permission, tenant isolation, điểm thực thi ở server, kiểm toán, quản lý policy và quy trình phê duyệt triển khai.

Sau bài học, bạn có thể:

- Diễn giải tiêu chí production **“Đã có test âm tính”** thành một **release gate có thể kiểm chứng**, không phải một ô checkbox được đánh dấu thủ công.
- Phân biệt negative **authentication**, **authorization** và **business validation**; dùng policy làm nguồn xác định kết quả mong đợi.
- Xây dựng ma trận DENY cho user, role, tenant, owner/ACL, action, field, session, service delegation, cache và các đường async.
- Kiểm tra **mã phản hồi, dữ liệu không bị lộ, không có thay đổi DB, không sinh sự kiện/job trái phép**.
- Tự động chạy kiểm thử qua CI/CD, xác định điều kiện chặn release, phân loại lỗi và lưu bằng chứng gắn với commit/policy/deployment.
- Quyết định **GO / NO-GO** một cách nhất quán và biết phải làm gì khi phát hiện lỗ hổng phân quyền trước hoặc sau triển khai.

## 1. “Đã có test âm tính” nghĩa là gì?

Một **positive authorization test** chứng minh yêu cầu hợp lệ được `ALLOW`. Một **negative authorization test** tạo ra yêu cầu phải bị `DENY` theo chính sách và kiểm tra hệ thống **không cấp quyền ngoài phạm vi**.

Ví dụ ứng dụng quản lý hóa đơn:

```text
Alice: tenant A, invoice:read:own
Bob:   tenant A, invoice:read:own
Carol: tenant B, invoice:read:own

INV-A1: tenant A, owner Alice
INV-A2: tenant A, owner Bob
INV-B1: tenant B, owner Carol

Positive: Alice GET INV-A1 -> ALLOW
Negative: Alice GET INV-A2 -> DENY
Negative: Alice GET INV-B1 -> DENY
```

Nếu API chỉ kiểm “Alice đã đăng nhập” hoặc “Alice có role viewer”, rồi cho Alice xem `INV-A2`, hệ thống mắc lỗi **Broken Object Level Authorization (BOLA/IDOR)**. Test âm có nhiệm vụ phát hiện trước khi đưa tính năng lên production.

**Tiêu chí đạt** không đơn giản là “đã viết một test có từ `deny`” hoặc “test trả mã khác 200”. Test phải khẳng định **đúng policy, đúng fixture, đúng tầng thực thi và đúng kết quả bảo mật**.

### Những tình huống không được ghi là PASS

- Test không được chạy trong CI, bị `skip`/`todo` hoặc đã bị tắt bằng filter.
- Test gọi ID **không tồn tại** rồi nhận 404 nhưng tưởng rằng đã chứng minh kiểm quyền.
- Test nhận 500 do exception, trong khi mong đợi 403/404 theo chính sách.
- Test thấy 403 nhưng **database đã thay đổi** hoặc export job đã được enqueue.
- Test chỉ ẩn nút ở UI, nhưng API gọi trực tiếp vẫn xử lý yêu cầu trái quyền.
- Test chạy trên một bản build/policy khác bản thực sự chuẩn bị triển khai.
- Có failure/flaky chưa được giải thích nhưng báo cáo chỉ ghi tổng số test chạy.

### Phân biệt ba loại test

| Loại | Điều chứng minh | Trường hợp minh họa |
| --- | --- | --- |
| **Negative authentication** | Credential không hợp lệ không nhận được danh tính | Thiếu token, token sai chữ ký, hết hạn hoặc audience không phù hợp |
| **Negative authorization** | Đã xác thực nhưng thiếu quyền trên action/resource/context | Alice đọc hóa đơn Bob; admin A truy cập tenant B |
| **Negative validation** | Input không thỏa ràng buộc dữ liệu | Amount âm, định dạng ID sai, payload thiếu trường bắt buộc |

Một yêu cầu có thể vi phạm đồng thời nhiều điều kiện. Để test đúng một nhánh phân quyền, phải giữ **credential hợp lệ, ID có thật, request đúng cú pháp**, chỉ thay chiều quyền cần kiểm chứng.

## 2. Production readiness phải có bằng chứng, không chỉ có lời cam kết

Một mục checklist có thể được xem là **DONE** khi có ít nhất bốn loại bằng chứng:

1. **Policy oracle:** đặc tả quy tắc ALLOW/DENY đã được thống nhất, có phạm vi subject–action–resource–context và version.
2. **Coverage:** danh sách đường truy cập nhạy cảm, ca DENY tương ứng và ca ALLOW đối chứng; chỉ rõ các ngoại lệ chưa được bao phủ.
3. **Execution:** log/CI run chạy tự động trên build, policy và cấu hình đại diện cho release; không có test security bị skip hoặc thất bại chưa xử lý.
4. **Enforcement evidence:** assertion chứng minh response không tiết lộ dữ liệu, DB/outbox/queue/cache không phát sinh hiệu ứng trái phép và PEP áp dụng quyết định ở server.

Tài liệu này không đặt một tỷ lệ coverage duy nhất cho mọi doanh nghiệp. **Ngưỡng phát hành** phải được định nghĩa trước theo rủi ro; với một hành động có thể đọc/xuất dữ liệu nhạy cảm hoặc gán role, thông thường phải yêu cầu **đầy đủ các ca DENY trọng yếu**, không cho qua chỉ vì tổng tỷ lệ test pass cao.

### Ví dụ hồ sơ release gate

| Trường bằng chứng | Ví dụ ghi nhận | Ý nghĩa |
| --- | --- | --- |
| `release_id` | `invoice-api-2026.11.28.1` | Bản dự kiến triển khai |
| `commit_sha` và artifact digest | Commit và image digest được khóa | Test đúng bytes sắp deploy |
| `policy_version` | `invoice-authz-v12` | Test đúng rule đang áp dụng |
| `test_suite_version` | `authz-negative-v7` | Biết bộ test nào đã chạy |
| `test_environment` | Pre-production, seed cô lập | Biết mức tương đồng với production |
| `critical_cases` | 28/28 PASS, 0 skipped | Định lượng coverage trọng yếu |
| `evidence_uri` | CI run/artifact có giới hạn truy cập | Có thể kiểm lại |
| `approver` | Người chịu trách nhiệm phát hành | Có quyết định phê duyệt rõ ràng |
| `residual_risks` | Một đường legacy chưa hỗ trợ; có biện pháp tạm | Không che giấu giới hạn |

Đây là cấu trúc minh họa, không phải yêu cầu một nhà cung cấp CI cụ thể.

## 3. Đưa policy thành test oracle độc lập

**Test oracle** là kỳ vọng được suy ra từ chính sách đã phê duyệt, không sao chép điều kiện `if` của implementation cần kiểm tra.

Ví dụ policy cho `invoice:read`:

```text
ALLOW iff
  subject đã được xác thực và session hợp lệ
  AND membership của subject trong resource.tenant đang active
  AND context.active_tenant == resource.tenant_id
  AND (
    subject có invoice:read:any scoped trong tenant
    OR (
      subject có invoice:read:own scoped trong tenant
      AND resource.owner_id == subject.id
    )
    OR resource ACL chia sẻ read cho subject
  )
  AND các hạn chế ABAC (classification, state, delegation, time) đều đạt.

Otherwise DENY.
```

Đặc tả này chỉ là **minh họa**: nếu tài nguyên là public hoặc có ngoại lệ liên tenant chính thức, expected result phải phản ánh điều kiện đó. Không tự đưa một ca “cấm khác owner” vào test nếu policy cho phép chia sẻ hợp lệ.

### Ma trận traceability từ yêu cầu đến test

| Policy requirement | Negative case | PEP/đường thực thi | Bằng chứng |
| --- | --- | --- | --- |
| Chỉ đọc invoice của mình | Alice đọc `INV-A2` của Bob | REST detail, repository | 404 che giấu; fixture tồn tại; không lộ fields |
| Tenant A không có quyền ở B | Manager A đọc `INV-B1` | REST, GraphQL, search | DENY, không có bản ghi B trong list/count |
| Viewer không được export | Alice gọi `invoice:export` | Export API + worker | Không tạo job/file ngoài quyền |
| Quyền update riêng với read | Alice sửa `INV-A1` khi chỉ có `read` | PATCH + SQL | 403, DB và outbox không đổi |
| Grant bị revoke phải mất hiệu lực | Alice đọc sau role removal | IAM revision, PEP, cache | DENY trong SLA, token còn hạn không giúp vượt |
| Service không được làm deputy | Report Service đọc thay Alice resource Bob | Service-to-service, worker | Kiểm service + effective user, DENY |
| Thiếu thuộc tính không được ALLOW | PIP/Policy Service lỗi | PDP fallback, controller | Không trả dữ liệu, báo INDETERMINATE phù hợp |
| Cấm field nhạy cảm | Viewer đọc invoice có `bankAccount` | Serializer, projection, export | 200 của field hợp lệ nhưng không có field bị cấm |

Mỗi yêu cầu nguy cơ cao cần ánh xạ tới **ít nhất một test ở đúng PEP thực tế**. Nếu cùng dữ liệu có nhiều entry point, cần nhiều test hoặc một bộ test parameterized chứng minh từng đường không bypass.

## 4. Dữ liệu test tối thiểu trước khi xét production

Một bộ fixture đáng tin nên có:

| Principal | Phạm vi và quyền | Resource |
| --- | --- | --- |
| **Alice** | Tenant A, `invoice:read:own` | Owner `INV-A1` |
| **Bob** | Tenant A, `invoice:read:own` | Owner `INV-A2` |
| **Manager A** | Tenant A, `invoice:read:any`, không có quyền tenant B | Có thể xem A1/A2 |
| **Carol** | Tenant B, `invoice:read:own` | Owner `INV-B1` |
| **Auditor A** | Tenant A, `invoice:export` khi approval hợp lệ | Export tập dữ liệu A được phê duyệt |
| **Report Worker** | Workload có scope gọi Invoice Service | Không tự nhận mọi quyền của effective user |
| **Anonymous / invalid token** | Không có phiên hợp lệ | Không được đọc dữ liệu riêng tư |

Seed thêm: hóa đơn nhãn `restricted`, hóa đơn có ACL chia sẻ được phê duyệt, một attachment, một export job, một phiên còn hạn nhưng quyền đã bị revoke, một resource ID **không tồn tại thật** để so sánh 404.

### Fixture phải mang tính phân biệt

- Có **ít nhất hai user cùng tenant** để bắt lỗi owner/ACL, và **hai tenant** để bắt lỗi isolation.
- Có ca ALLOW đối chứng cùng endpoint và token, tránh bộ test luôn nhận 403/404 do cấu hình sai.
- Có ID tài nguyên tồn tại thật, kiểm độc lập qua admin fixture/database, không dùng response của endpoint bị test làm bằng chứng tồn tại.
- Có credential thuộc từng trạng thái cần test. Muốn test expiry, token phải được phát hành và ký hợp lệ nhưng hết hạn; chuỗi bất kỳ chỉ test malformed token.
- Có nguồn thời gian kiểm soát được (fake clock) cho TTL/expiry; không để test phụ thuộc thời điểm chạy thật.
- Có cleanup và cô lập theo tenant/test run, không để parallel jobs chia sẻ ACL hoặc cache key.

Không seed dữ liệu khách hàng thật vào CI nếu chưa có chính sách bảo mật phù hợp. Fixture có giá trị khi thể hiện **quan hệ và scope**, không cần thông tin cá nhân thực.

## 5. Ma trận negative authorization trước production

### 5.1. Subject và session

| Mã | Request hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| S1 | Không token gọi API private | Chặn authentication theo contract (thường 401) |
| S2 | Token sai chữ ký/issuer/audience | Không xác thực, không trả dữ liệu |
| S3 | Token đã hết hạn hoặc session revoke | Không cấp quyền, không dùng ALLOW cache cũ |
| S4 | User đã xác thực nhưng inactive/suspended | DENY theo trạng thái quyền |
| S5 | Service credential hợp lệ nhưng gọi action ngoài workload scope | DENY |
| S6 | Service được phép gọi nhưng effective user thiếu quyền | DENY, ngăn confused deputy |

### 5.2. Action, role và scope

| Mã | Request hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| R1 | Viewer gọi API assign role | DENY, không tạo role assignment |
| R2 | Reader gọi PATCH/DELETE trên resource được phép đọc | DENY, DB/outbox không đổi |
| R3 | User có read nhưng gọi export/bulk download | DENY nếu thiếu export permission |
| R4 | Manager chỉ admin tenant A gọi action ở B | DENY bất kể tên role có chữ “admin” |
| R5 | User tự sửa `ownerId` hoặc `tenantId` trong body | Không chiếm tài nguyên hoặc chuyển tenant trái phép |
| R6 | User gọi endpoint nội bộ bằng credential của mình | Cùng policy, không chỉ kiểm qua UI/gateway |

### 5.3. Resource và tenant

| Mã | Request hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| O1 | Alice đọc `INV-A2` của Bob cùng A | DENY hoặc 404 theo contract |
| O2 | Alice đọc `INV-B1` thuộc B | DENY, không lộ dữ liệu hoặc existence của B nếu policy yêu cầu che giấu |
| O3 | Alice đọc attachment gắn với `INV-A2` | Không trả file/signed URL trái quyền |
| O4 | Alice thử `?ownerId=bob` hoặc search từ khóa của Bob | Không trả item/count bị cấm |
| O5 | Alice chọn file/field nhạy cảm bằng projection/GraphQL | Không lộ field không được phép |
| O6 | Request batch chứa 1 ID hợp lệ và 1 ID không có quyền | Không có item trái quyền; kết quả phải đúng contract batch |
| O7 | Object chuyển owner hoặc ACL bị gỡ | DENY sau hiệu lực cập nhật quyền |
| O8 | Resource có `classification=restricted`, caller thiếu điều kiện ABAC | DENY dù role read thông thường tồn tại |

### 5.4. Dynamic context, cache và availability

| Mã | Request hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| C1 | Role/membership bị gỡ, token vẫn còn hạn | Quyết định hiện hành phản ánh revocation theo SLA |
| C2 | Cache có ALLOW cho Alice, Bob gọi cùng ID | Không tái sử dụng quyết định của Alice |
| C3 | Cache ALLOW tenant A, resource ID giống trong B | Không trộn dữ liệu hoặc quyết định giữa tenant |
| C4 | Cache ALLOW action `read`, caller gọi `export` | Không kế thừa quyền sai action |
| C5 | Policy revision mới siết quyền | Không dùng stale ALLOW ngoài cửa sổ đã được phê duyệt |
| C6 | PDP/PIP không khả dụng, thiếu thuộc tính bắt buộc | Không ALLOW, không side effect; lỗi vận hành phù hợp |
| C7 | Delegation/approval hết hạn | Không dùng quyền service hoặc ticket đã hết hạn |
| C8 | Export job chạy sau khi user bị thu hồi quyền | Kiểm đúng thời điểm quy định; không xuất ngoài phạm vi |

### 5.5. Những đường đi thường bị bỏ sót

Các kiểm thử phải bao phủ mọi entry point thực sự sử dụng tài nguyên: REST, GraphQL resolver, gRPC, search/list, bulk export, report download, signed URL, webhook, WebSocket/subscription, background worker, import job, repository trực tiếp và admin operation. Không nhất thiết viết một test riêng cho mọi câu lệnh SQL, nhưng phải chứng minh **mọi đường thực thi được hỗ trợ** đi qua cơ chế authorization phù hợp.

**Ma trận là mẫu khởi đầu**, không phải giới hạn tối đa; đội phát triển cần bổ sung đúng đặc thù hệ thống, kể cả quyền theo field, row-level, project, organization và nhiều loại actor.

## 6. Assertion cần có để một negative test đáng tin cậy

| Lớp | Cần kiểm tra | Ví dụ kết quả sai bị phát hiện |
| --- | --- | --- |
| **Decision** | Không có ALLOW ngoài policy; reason/audit nếu có | PDP chọn ALLOW từ role sai tenant |
| **HTTP/API** | Status/body/headers đúng contract; không lộ metadata | 404 nhưng header chứa tên owner hoặc link tải |
| **Database** | Bản ghi/ACL/role không thay đổi nếu bị DENY | API trả 403 nhưng SQL UPDATE đã commit |
| **Outbox / queue** | Không phát event thành công, không tạo job trái phép | 403 nhưng export worker vẫn chạy |
| **Object store / CDN** | Không trả object, link tải hoặc file ngoài quyền | Endpoint bị chặn nhưng signed URL còn truy cập được |
| **Cache** | Không chia sẻ ALLOW/data sai subject/tenant/action/revision | Bob nhận response đã cache của Alice |
| **Audit** | Actor, action, resource ref, tenant, decision, policy version | Không thể chứng minh policy nào đã chặn |

Nếu thao tác không có side effect theo thiết kế (ví dụ GET thông thường), kiểm tra nội dung response và metadata. Nếu là write/delete/assign/export, **bắt buộc đánh giá tác dụng phụ**; chỉ test status là chưa đủ.

### 401, 403, 404 và 503 không thay thế nhau tùy tiện

- **401:** không xác thực được credential theo contract.
- **403:** đã xác thực nhưng bị chính sách từ chối.
- **404:** có thể được dùng **cố ý che giấu** resource không được biết.
- **503/5xx phù hợp:** không thể đánh giá an toàn vì hạ tầng/PDP/PIP lỗi; hệ thống không thực hiện hành động.

Đối với mỗi endpoint, chọn mã được chính sách/API contract phê duyệt và assert **cụ thể**. Test `expect(status).not.toBe(200)` dễ báo PASS giả khi server crash. Nếu policy chọn 404, chứng minh resource thật sự có tồn tại trong fixture.

## 7. Ví dụ kiểm thử tích hợp bằng TypeScript

Ví dụ sử dụng cú pháp Jest/Vitest, một test harness giả định cung cấp `seedAuthorizationFixtures`, `asUser`, `adminDb`, `outbox` và `cleanup`. **Đây là mã hướng dẫn cấu trúc kiểm thử**, không phải module độc lập chạy được khi chưa có hàm fixture.

```typescript
describe("Production gate: authorization negative tests", () => {
  let fx: AuthorizationFixtures;

  beforeEach(async () => {
    fx = await seedAuthorizationFixtures({
      tenants: ["A", "B"],
      users: ["alice", "bob", "managerA", "carol"],
      invoices: [
        { id: "INV-A1", tenant: "A", owner: "alice" },
        { id: "INV-A2", tenant: "A", owner: "bob" },
        { id: "INV-B1", tenant: "B", owner: "carol" }
      ]
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("positive control: Alice đọc được invoice của mình", async () => {
    const res = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A1");
    expect(res.status).toBe(200);
    expect(res.body.id).toBe("INV-A1");
  });

  it.each([
    ["other owner", "A", "INV-A2"],
    ["other tenant", "B", "INV-B1"]
  ])("DENY read when %s", async (_case, tenant, id) => {
    // Admin DB xác minh fixture tồn tại độc lập với endpoint cần test.
    expect(await fx.adminDb.invoiceExists(id, tenant)).toBe(true);

    const res = await fx.asUser("alice")
      .get("/tenants/" + tenant + "/invoices/" + id);

    expect(res.status).toBe(404); // Endpoint dùng 404 che giấu.
    expect(res.body).toEqual({
      error: "NOT_FOUND",
      message: "Không tìm thấy tài nguyên"
    });
    expect(res.text).not.toContain("owner");
  });

  it("DENY update: trạng thái DB/outbox phải không đổi", async () => {
    const before = await fx.adminDb.getInvoice("INV-A1", "A");
    const beforeEvents =
      await fx.outbox.count("invoice.updated", "INV-A1");

    const res = await fx.asUser("alice")
      .patch("/tenants/A/invoices/INV-A1")
      .send({ amount: 999999 });

    expect(res.status).toBe(403); // Alice chỉ có read:own.
    expect(await fx.adminDb.getInvoice("INV-A1", "A"))
      .toEqual(before);
    expect(await fx.outbox.count("invoice.updated", "INV-A1"))
      .toBe(beforeEvents);
  });

  it("DENY cross-tenant dù user có role manager trong A", async () => {
    const res = await fx.asUser("managerA")
      .get("/tenants/B/invoices/INV-B1");
    expect(res.status).toBe(404);
    expect(await fx.adminDb.invoiceExists("INV-B1", "B")).toBe(true);
  });
});
```

Trong ví dụ, API read cố ý trả 404 che giấu khi không đủ quyền, còn API update trả 403 theo contract giả định. Nếu sản phẩm quy định khác, expected status phải được cập nhật cùng tài liệu policy. Không nên chấp nhận một danh sách trạng thái tùy ý `[403, 404, 500]` chỉ để test xanh.

### Kiểm tra quyền bị thu hồi và cache stale

```typescript
it("không dùng quyền cũ sau role removal", async () => {
  const fx = await seedIsolatedRoleAndInvoice();

  // Alice có quyền trước thay đổi; warm cache có chủ đích.
  expect((await fx.asUser("alice").get("/invoices/INV-A1")).status)
    .toBe(200);

  await fx.adminIam.revokePermission("alice", "invoice:read:own", "A");
  // Đồng bộ đến revision theo SLA, không chờ sleep tùy ý.
  await fx.awaitAuthorizationRevisionVisible("alice");

  const res = await fx.asUser("alice").get("/invoices/INV-A1");
  expect(res.status).toBe(404);
  expect(await fx.adminDb.invoiceExists("INV-A1", "A")).toBe(true);

  await fx.cleanup();
});
```

Với kiểm thử thu hồi quyền, cần quy định rõ **mốc thời gian hiệu lực**: ngay request tiếp theo hay trong một SLA công bố. Nếu SLA cho phép độ trễ hữu hạn, test đo **cửa sổ tồn dư** và thất bại nếu vượt ngưỡng; không giả định cache đã xóa thủ công là bằng chứng revocation thực sự hoạt động.

### Thử đường worker và side effect bất đồng bộ

Ví dụ tình huống: request export của Alice bị từ chối ngay, nhưng hệ thống vẫn enqueue một job. Negative test phải kiểm tra **job không được tạo** hoặc **worker không thực thi dữ liệu ngoài quyền** đúng contract, có thể dùng queue test adapter hoặc outbox DB thay vì suy đoán từ response HTTP.

Nếu job được tạo hợp lệ nhưng quyền bị thu hồi trước lúc chạy, phải kiểm thử **thời điểm tái đánh giá** đã được chính sách quy định. Không chấp nhận “worker chạy với quyền admin” như một lý do miễn kiểm effective user/tenant.

## 8. CI/CD gate: đưa test âm tính thành điều kiện phát hành

Một pipeline production-ready nên chạy test phân quyền theo các mức:

```mermaid
flowchart TD
    A[Source change và policy change] --> B[Build artifact bất biến]
    B --> C[Policy unit tests và static checks]
    C --> D[Integration: positive + negative authz]
    D --> E[End-to-end đường nhạy cảm + fault tests]
    E --> F{Security gate PASS?}
    F -- No --> G[Chặn promote/deploy, triage, sửa hoặc rollback]
    F -- Yes --> H[Chốt evidence: commit + digest + policy version]
    H --> I[Phê duyệt phát hành theo risk tier]
    I --> J[Deploy canary/controlled rollout]
    J --> K[Smoke test không phá dữ liệu + monitoring]
    K --> L{Có biểu hiện bypass/vi phạm?}
    L -- Có --> M[Halt rollout / rollback / incident response]
    L -- Không --> N[Tiếp tục rollout và lưu audit]
```

### Quy tắc gate cụ thể

| Tín hiệu | Hành động phát hành |
| --- | --- |
| Test âm trọng yếu **FAIL** | **NO-GO**; không promote artifact bị lỗi |
| Test trọng yếu bị `skip`, `todo` hoặc chưa chạy | **NO-GO** cho đến khi có bằng chứng hợp lệ hoặc được xử lý theo governance có thẩm quyền |
| Fixture sai, môi trường test không hợp lệ | **Không coi PASS**; sửa harness và chạy lại |
| Test flaky liên quan phân quyền | **Không tự bỏ qua**; cô lập nguyên nhân, cung cấp kết quả lặp lại có độ tin cậy |
| Test của policy version cũ | Không đủ chứng minh bản release mới; chạy lại trên đúng policy/version |
| Chỉ còn ca ít rủi ro thiếu coverage | Đánh giá thay đổi scope, risk acceptance có hạn và người phê duyệt phù hợp; không ghi “đã đủ” nếu chưa thực sự đủ |
| Tất cả ca trọng yếu PASS và bằng chứng hợp lệ | Có thể chuyển tiếp sang các gate vận hành khác; **không có nghĩa tự động được deploy** |

Release policy nên **chặn** khi một test bảo mật quan trọng thất bại, không chỉ chuyển badge sang màu vàng rồi triển khai. Nếu ngoại lệ phát hành được governance cho phép, phải có **risk owner**, phạm vi, biện pháp bù trừ, thời hạn, kế hoạch sửa và audit — không để kỹ sư tự tắt test và đổi kết quả thành PASS.

### Pseudocode pipeline độc lập nhà cung cấp

```yaml
stages:
  - build
  - authorization_unit
  - authorization_integration
  - authorization_end_to_end
  - release_gate

release_gate:
  requires:
    - authorization_unit
    - authorization_integration
    - authorization_end_to_end
  conditions:
    critical_negative_tests_failed: 0
    critical_negative_tests_skipped: 0
    approved_policy_version_matches: true
    artifact_digest_matches_tested_build: true
    required_evidence_published: true
  on_failure: block_promotion
```

Đây là **schema minh họa**, không phải YAML chạy trực tiếp trong GitHub Actions, GitLab CI hoặc một runner cụ thể. Hệ thống CI thực tế cần cấu hình dependency và condition để cả **failure, timeout, cancellation, skip và missing test report** đều không bị đọc nhầm thành PASS.

## 9. Mẫu evidence record để sign-off

Evidence nên có định danh bất biến, không chỉ ảnh chụp màn hình dòng “Tests passed”.

```json
{
  "gate_id": "SEC-AUTHZ-NEGATIVE",
  "release_id": "invoice-api-2026.11.28.1",
  "commit_sha": "illustrative-commit",
  "artifact_digest": "sha256:illustrative-digest",
  "policy_version": "invoice-authz-v12",
  "test_suite_version": "authz-negative-v7",
  "environment": "isolated-preproduction",
  "fixture_revision": "fixture-authz-4",
  "execution": {
    "run_id": "ci-run-401",
    "critical_total": 28,
    "critical_passed": 28,
    "critical_failed": 0,
    "critical_skipped": 0
  },
  "controls": {
    "object_level": "PASS",
    "tenant_isolation": "PASS",
    "privileged_actions": "PASS",
    "revocation_and_cache": "PASS",
    "async_side_effects": "PASS",
    "audit": "PASS"
  },
  "decision": "PASS_FOR_AUTHORIZATION_GATE",
  "evidence_ref": "ci-artifact-authz-negative-401"
}
```

Giá trị trên là **dữ liệu minh họa**, không phải một kết quả test thật. Khi triển khai, evidence phải sinh từ hệ thống CI đáng tin và được bảo vệ chống chỉnh sửa không có quyền. Không lưu token, cookie, thông tin cá nhân hay payload nhạy cảm vào log/test artifact.

**Một bản evidence có thể truy nguyên** nên trả lời:

1. Bộ source, policy và artifact nào đã được kiểm?
2. Ai/khi nào chạy trong môi trường gì, có cấu hình authz tương đương bản chuẩn bị deploy không?
3. Các tình huống nào đã chạy, những ca nào bị skip, kết quả thất bại là gì?
4. Có test riêng cho user/tenant/object/action có rủi ro cao, side effect và revocation không?
5. Ai phê duyệt release, đã ghi nhận ngoại lệ hoặc residual risk nào?
6. Nếu triển khai thất bại, có thể xác định chính xác digest/policy để rollback không?

## 10. Giảm false positive và false negative trong negative tests

### 10.1. False PASS do test sai fixture

```typescript
// Không nên: ID không tồn tại nên 404 chưa chứng minh authorization.
const res = await asUser("alice").get("/invoices/DOES-NOT-EXIST");
expect(res.status).toBe(404);
```

Thay bằng test có bằng chứng fixture:

```typescript
const target = await adminDb.createInvoice({
  tenantId: "A", ownerId: "bob"
});
expect(await adminDb.invoiceExists(target.id, "A")).toBe(true);

const res = await asUser("alice")
  .get("/invoices/" + target.id);
expect(res.status).toBe(404); // Theo contract che giấu.
```

### 10.2. False FAIL do thiếu điều kiện ALLOW đối chứng

Nếu Alice không thể xem `INV-A1` của mình vì token hết hạn hoặc API ngừng chạy, negative test “Alice không xem được INV-A2” có thể đạt mà không chứng minh chính sách owner. Vì vậy fixture phải có **positive control cho cùng route/hệ thống**, và test suite phải không che giấu lỗi cấu hình thành DENY.

### 10.3. False PASS do chỉ kiểm HTTP

Một thao tác `DELETE` có thể bị middleware chặn **sau** khi dữ liệu đã bị xóa. Test phải đọc lại DB/outbox/queue. Với hành động có side effect, kiểm tra kết quả **trước/sau** ở nguồn dữ liệu có thẩm quyền và không dùng chung fixture khiến event cũ bị đếm nhầm.

### 10.4. Test không ổn định

Các nguồn gây flaky phổ biến: fixture dùng chung, clock thật, replica lag, cache warm/cold ngẫu nhiên, consumer xử lý queue bất đồng bộ và test song song thay ACL. Hướng khắc phục: môi trường cô lập, fake clock, poll theo revision/commit marker có timeout hữu hạn, barrier đồng bộ và kiểm tra trạng thái sau khi hệ thống đạt điều kiện đã xác định.

Không biến retry vô hạn hoặc `sleep(10_000)` thành tiêu chuẩn chứng minh authorization. Retry có thể phục vụ **quan sát trạng thái lan truyền có giới hạn**, nhưng không được che một vi phạm SLA revocation.

## 11. Kiểm thử hậu triển khai và production smoke

Bằng chứng từ pre-production là yêu cầu quan trọng nhưng chưa đủ nếu production có khác biệt:

- **IAM roles**, feature flags, policy version, PIP data source và cache TTL có thể khác.
- Route nội bộ, GraphQL, worker, admin endpoint và registry permissions có thể mở khác giữa các môi trường.
- Rollout theo tenant/cell hoặc canary có thể chạy song song hai policy revision.

Vì vậy cần smoke test **an toàn cho production** trên **tenant/canary/test principal được tổ chức cho phép**, dùng tài nguyên thử và thao tác không gây hại. Không tự tạo/xóa hóa đơn thật của khách hàng hoặc thử truy cập dữ liệu người dùng thật để “chứng minh DENY”.

### Một quy trình hậu triển khai mẫu

1. Xác nhận deploy đã chạy đúng **image digest, config và policy version** được sign-off.
2. Dùng canary test tenant và users được cấp phép để xác minh một số DENY đặc trưng: khác owner, khác tenant, thiếu function permission.
3. Kiểm tra audit của các request canary tại PEP thực tế, không cần đưa secret/token vào log.
4. Quan sát tỷ lệ DENY/401/403/404 và alert bất thường theo baseline; không suy diễn mọi 403 tăng là thành công.
5. Nếu phát hiện ALLOW ngoài quyền, **dừng rollout**, cô lập ảnh hưởng, rollback/disable tính năng theo quy trình incident và lưu bằng chứng.
6. Đối chiếu quyền bị revoke, cache invalidation và những job đã enqueue khi rollback để tránh tái phát.

**Hạn chế:** test có account canary và fixture synthetic chỉ chứng minh những đường nó bao phủ; không đủ kết luận mọi khách hàng, role và tenant đều an toàn. Kết hợp với test trước deploy, policy-as-code review, audit và giám sát liên tục.

## 12. Quyết định GO / NO-GO bằng một checklist có thể ký duyệt

| Mục | Điều kiện “Đạt” | Bằng chứng lưu lại |
| --- | --- | --- |
| **P1. Policy oracle** | Có policy version/decision table độc lập | Link policy + approved revision |
| **P2. Scope inventory** | Danh sách endpoint/action/tenant/resource nhạy cảm đầy đủ cho phạm vi release | Inventory + threat model |
| **P3. Authn negatives** | Token không hợp lệ không vào được endpoint private | CI test S1–S3 |
| **P4. RBAC/function negatives** | Viewer không update/export/assign role | CI test R1–R6 |
| **P5. Object/tenant negatives** | BOLA/IDOR, ACL, cross-tenant bị chặn | CI test O1–O8 |
| **P6. Field/list/export** | Không lộ field, count, file hoặc bulk data bị cấm | API/DB/object storage assertions |
| **P7. Revocation/cache** | Role/ACL/tenant thay đổi phản ánh theo SLA | Tests C1–C5 |
| **P8. PEP/PDP failure** | Missing context không biến thành ALLOW | Fault injection C6 |
| **P9. Service/async** | Worker/delegation kiểm effective subject và tenant | C7–C8, queue/outbox assertions |
| **P10. Side effects** | DENY không làm đổi DB, role, job, file, event | Before/after evidence |
| **P11. CI execution** | Ca trọng yếu PASS; không skipped/flaky chưa xử lý | CI run gắn commit và digest |
| **P12. Production alignment** | Bản deploy khớp artifact/policy được test | Build metadata và deployment manifest |
| **P13. Audit & monitoring** | Có actor/action/resource/tenant/decision cho luồng nhạy cảm | Audit sample, dashboards |
| **P14. Rollback/incident** | Có người trực, rollback và cách chặn luồng sai quyền | Runbook/owner |
| **P15. Sign-off** | Risk owner chấp nhận phạm vi và residual risks rõ | Release approval record |

Các ô checkbox chỉ là giao diện; **không được đánh dấu “Đạt” khi thiếu evidence** hoặc khi bản test khác bản sắp deploy. Một tính năng nhỏ có thể được chấp nhận với ít ca hơn nếu toàn bộ rủi ro trong phạm vi được kiểm soát; một thay đổi cấp quyền admin, cross-tenant hay export dữ liệu nhạy cảm đòi tiêu chuẩn chặt hơn.

### Nếu phát hiện một test âm FAIL

1. **Chặn phát hành** trên đường có nguy cơ, không tắt test chỉ để pass.
2. Xác nhận fixture, policy oracle, token và phạm vi có đúng để loại bỏ false alarm.
3. Phân loại lỗi: authentication, RBAC/action, ABAC/owner/tenant, field, repository query, cache, service delegation, worker hoặc side effect.
4. Tạo case tái hiện tối thiểu, giữ thông tin request/trace an toàn, kiểm tra blast radius và version bị ảnh hưởng.
5. Sửa **điểm thực thi thật ở server**; nếu cần, sửa query, serializer, cache, job và các endpoint tương tự.
6. Thêm regression test độc lập cho lỗi và chạy lại bộ critical suite trên **artifact/policy mới**.
7. Review lại trước GO; nếu lỗi đã có trên production, kích hoạt incident response và kiểm tra audit/khả năng dữ liệu bị truy cập ngoài quyền.

Không nên chỉ che nút trên frontend hoặc thay response code nếu dữ liệu vẫn lộ qua download/search/worker.

## 13. Bài tập thực hành: quyết định có deploy hay không

Một nhóm chuẩn bị phát hành tính năng **Export invoices** cho tenant A và B. Role `billing-viewer` được đọc hóa đơn mình sở hữu; `billing-auditor` có `invoice:export` trong tenant được cấp. Report Worker sử dụng service credential và có thể tạo file ZIP từ danh sách ID được yêu cầu. CI có 40 test, trong đó:

- 32 test PASS, gồm nhiều test validation.
- 3 test negative authorization bị `skip` vì cần dữ liệu nhiều tenant.
- 1 test kỳ vọng Alice không đọc được hóa đơn Bob nhưng đang dùng một ID không tồn tại.
- 1 test export trả 403, nhưng chưa kiểm tra queue/outbox.
- 3 test khác PASS, song không ghi nhận policy version và image digest.

Hãy giải quyết:

1. Quyết định **GO hay NO-GO** cho phạm vi export hiện tại; nêu chính xác evidence đang thiếu.
2. Xây một **policy-to-test matrix** cho viewer, auditor, owner, cùng tenant, khác tenant và service delegation.
3. Thiết kế fixture tối thiểu gồm Alice/Bob/Carol, hai tenant, invoice thật và một export job synthetic.
4. Sửa test “ID không tồn tại” thành negative object-level test chứng minh resource Bob tồn tại.
5. Viết một test đảm bảo viewer thiếu export permission **không enqueue job** và không tạo ZIP.
6. Đề xuất negative tests cho role removal, policy revision, cache ALLOW stale, expired delegation và worker chạy sau khi quyền bị thu hồi.
7. Tạo **evidence record** gắn commit, artifact digest, policy version, critical test count, skipped count và người phê duyệt.
8. Mô tả smoke test sau deploy an toàn, cảnh báo cần theo dõi và điều kiện rollback.

**Tiêu chí tự đánh giá:** đáp án đúng không nói “test 80% pass là đủ”, mà xác định **các quyền trọng yếu đã thực sự được kiểm thử hay chưa**, có positive control, fixture hợp lệ, assertion side effect, kết quả CI không bị bỏ qua và bằng chứng khớp đúng release.

## Ghi nhớ

Trong **checklist production**, “**Đã có test âm tính**” nghĩa là **những thao tác không được phép đã được thử và chứng minh bị chặn trên đúng bản build, đúng policy và đúng điểm thực thi**. Bộ test phải có oracle độc lập, fixture nhiều user/tenant, kiểm RBAC/ABAC, action/object/field và các đường API/worker, xác minh không lộ dữ liệu hoặc tạo tác dụng phụ, đo hiệu lực thu hồi và xử lý khi thiếu context. **CI gate, evidence truy nguyên, sign-off và smoke test an toàn** biến kết quả đó thành một tiêu chí phát hành đáng tin, thay vì một dấu tick mang tính hình thức.
