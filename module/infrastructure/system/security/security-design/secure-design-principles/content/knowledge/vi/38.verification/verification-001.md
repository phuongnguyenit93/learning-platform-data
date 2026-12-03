# Kiểm chứng principle bằng test

Một nhóm phát triển tuyên bố: “Hệ thống tuân thủ nguyên tắc đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu”. Tuy nhiên, nếu một nhân viên thuộc tenant A có thể thay ID trong URL để tải báo cáo của tenant B, hoặc khi dịch vụ phân quyền gặp timeout thì API tự cho phép truy cập, những nguyên tắc đó chưa thực sự tồn tại trong đường thực thi. Tuyên bố kiến trúc chỉ có giá trị khi được chuyển thành **điều kiện có thể quan sát, kiểm thử và kiểm chứng lại**.

Trong chương **Verification** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, bài học **Kiểm chứng principle bằng test** trình bày cách chuyển các nguyên tắc thiết kế an toàn thành security invariant, test case, dữ liệu thử nghiệm, bằng chứng và cổng kiểm soát trước khi triển khai. Trọng tâm gồm **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, **xác định ranh giới tin cậy**, **giảm bề mặt tấn công** và xác minh những quyết định kiến trúc trong hệ thống phân tán.

Kiểm thử không chứng minh một hệ thống “an toàn tuyệt đối”. Mỗi test chỉ cung cấp bằng chứng về **một thuộc tính**, **một phạm vi cấu hình** và **những điều kiện đã kiểm tra**. Thiết kế chương trình verification cần làm rõ cả điều đã chứng minh và điều còn chưa biết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt security principle, design decision, security invariant, test oracle, test case và bằng chứng nghiệm thu.
2. Viết các bất biến có thể kiểm chứng cho phân quyền, tenant isolation, secure default, fail secure, quyền workload và chuỗi xử lý dữ liệu.
3. Lựa chọn lớp kiểm thử phù hợp: unit, component, contract, integration, end-to-end, cấu hình hạ tầng, property-based, fuzz, fault injection và kiểm thử vận hành.
4. Thiết kế negative test để chứng minh các thao tác **không được phép** bị từ chối, thay vì chỉ chạy happy path.
5. Kiểm tra ranh giới tin cậy giữa client, API, worker, queue, cache, database, object storage, IdP/PDP và bên thứ ba.
6. Xây ma trận truy vết từ nguyên tắc → nguy cơ → kiểm soát → test → bằng chứng → owner → quyết định release.

## 2. Từ principle đến điều kiện kiểm chứng được

**Security principle** là định hướng thiết kế cấp cao. Ví dụ: “Mọi chủ thể chỉ có quyền tối thiểu”. Nguyên tắc này có thể được thực hiện theo nhiều cách và không thể tự kiểm tra chỉ bằng một assert.

**Design decision** là lựa chọn kiến trúc cụ thể. Ví dụ: “Export worker dùng service identity riêng chỉ đọc đúng dữ liệu theo job và chỉ ghi vào vùng storage báo cáo”.

**Security invariant** là thuộc tính phải luôn đúng với các trạng thái được hệ thống cho phép. Ví dụ: “Một worker không thể đọc bản ghi của tenant khác với tenant trong job đã được xác thực, dù payload, cache hoặc queue thay đổi”.

**Test oracle** là quy tắc quyết định kết quả đúng/sai dựa trên đầu vào và quan sát. Ví dụ: request truy cập chéo tenant phải bị từ chối tại API và không có object nào được tạo; chỉ HTTP 403 chưa đủ nếu job vẫn chạy ngầm.

**Test case** là một phép thử có trạng thái khởi tạo, thao tác, dữ liệu, kỳ vọng và bằng chứng. **Evidence** là kết quả có thể truy xuất: kết quả chạy test, phiên bản chính sách, log kiểm soát, báo cáo cấu hình hoặc ảnh chụp trạng thái đáng tin cậy được bảo vệ.

| Cấp | Minh họa | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Principle | Least privilege | Ai có quyền vượt nhiệm vụ? |
| Architecture decision | Worker có role riêng và không có DB admin | Quyền của workload đã thực sự bị thu hẹp chưa? |
| Invariant | Worker chỉ đọc dữ liệu thuộc tenant và job được cấp | Có request nào ngoài phạm vi vẫn thành công không? |
| Test case | Gửi job giả chứa tenant B từ principal A | Queue, worker và database có chặn ở đúng nơi không? |
| Oracle | Không có dữ liệu B bị đọc, tệp không được tạo, có audit từ chối | Kiểm tra được hành vi phụ hay chỉ mã trả về? |
| Evidence | Test run + policy version + correlation ID | Kết quả có tương ứng với đúng artifact dự kiến deploy? |

### 2.1. Công thức đặt câu hỏi

Với mỗi principle, hãy mô tả:

```text
Nguyên tắc -> Tài sản / hậu quả cần bảo vệ -> Điểm thực thi
            -> Bất biến -> Abuse case hoặc failure case
            -> Test oracle -> Bằng chứng và owner
```

Ví dụ, “mặc định an toàn” quá mơ hồ. Phát biểu tốt hơn: “Khi policy service trả timeout, không request xuất dữ liệu cá nhân nào tạo ra tệp hoặc URL tải; response cho người dùng có thể retry và có audit của trạng thái chưa được xác minh”.

### 2.2. Tránh những bất biến không kiểm thử được

- “Phân quyền rất chặt”: không nêu actor, action, resource, tenant hay điều kiện.
- “Không có lỗi bảo mật”: đòi hỏi kết luận vượt khả năng của test suite hữu hạn.
- “Mọi dữ liệu đều được mã hóa”: chưa nói ở đâu, bằng khóa nào, ai có quyền giải mã, có ngoại lệ gì.
- “Hệ thống chịu lỗi tốt”: thiếu loại lỗi, hành vi chấp nhận được, thời gian và giới hạn tác động.

Thay chúng bằng câu có điều kiện rõ ràng: **“Với actor X, action Y, resource Z và trạng thái S, kết quả phải là D; không được phát sinh tác động phụ E”**.

## 3. Thiết lập phạm vi và mức độ bảo đảm

Không thể kiểm chứng mọi đường chạy chỉ bằng số lượng test. Cần chọn phạm vi theo hậu quả và đường tấn công thực tế:

1. Liệt kê tài sản: dữ liệu khách hàng, khóa ký, quyền quản trị, tiền, tính toàn vẹn đơn hàng, dữ liệu audit.
2. Vẽ trust boundary: client → API, API → worker, worker → DB, ứng dụng → IdP/KMS, nội bộ → đối tác, CI → production.
3. Liệt kê chủ thể: người dùng không xác thực, người dùng hợp lệ nhưng ít quyền, tenant admin, worker, operator, service bị chiếm.
4. Xác định các hành động có hậu quả: đọc nội dung mật, xuất dữ liệu lớn, sửa ACL, đổi owner, phát hành token, ghi trạng thái tài chính.
5. Ưu tiên các trường hợp một lỗi duy nhất làm lộ nhiều tenant, tạo đặc quyền lâu dài hoặc mất khả năng phục hồi.
6. Ghi những gì bài test **không bao phủ**: hệ thống bên thứ ba, vùng cloud khác, dữ liệu production thật, cấu hình runtime chưa triển khai.

Một test phân quyền trong môi trường giả lập không đồng nghĩa role production đã đúng. Test policy trên local giúp bắt logic sai; kiểm chứng IAM trong môi trường đích cần bằng chứng riêng. Tương tự, pass một lần kiểm thử xâm nhập không thay thế bộ regression chạy sau mỗi thay đổi.

## 4. Ma trận chuyển nguyên tắc thành test

| Principle | Invariant mẫu | Loại test quan trọng | Sai lầm dễ bỏ sót |
| --- | --- | --- | --- |
| Đặc quyền tối thiểu | Workload không đọc/ghi ngoài scope | Negative integration, IAM/DB policy test | Kiểm tra ở API nhưng worker dùng admin |
| Mặc định an toàn | Tính năng nhạy cảm mặc định không mở khi thiếu cấu hình hợp lệ | Startup/config/fallback test | SDK feature flag tự trả `true` khi lỗi |
| Phòng vệ chiều sâu | Bỏ qua giao diện/gateway vẫn bị chặn ở service hoặc DB | Direct endpoint và storage test | Tin việc ẩn nút là một lớp bảo vệ |
| Fail secure | `UNKNOWN` từ PDP không biến thành `ALLOW` | Fault injection/timeout/partition test | Catch exception rồi tiếp tục thực thi |
| Complete mediation | Mọi đường truy cập tài nguyên được kiểm tra quyền phù hợp | Matrix endpoint, batch/worker test | Quên export, bulk API hoặc job nền |
| Giảm bề mặt tấn công | Thành phần không cần mạng/secret thì không có quyền đó | Egress/filesystem/runtime policy test | Chỉ viết “không nên gọi” trong tài liệu |
| Tách ranh giới tin cậy | Không tin tenant/role/purpose do client tự khai | Tampering/fuzz/contract test | Header client đi thẳng vào quyết định authz |
| Phân tách nhiệm vụ | Một actor không tự đề nghị, tự duyệt và tự thực thi quyền cao | Workflow/authorization test | UI có hai nút nhưng backend dùng cùng role |
| Bảo mật dữ liệu theo vòng đời | Không lộ trường bị cấm trong log, event, export hoặc backup mới | Schema/integration/data-flow test | Chỉ scan response API |
| Có khả năng kiểm toán | Thao tác nhạy cảm có audit chính xác, tránh lộ secret | Integration + failure test | Chỉ đo log ứng dụng, quên DLQ và storage |

Ma trận là điểm bắt đầu, không phải danh sách test cố định. Mỗi hệ thống cần cụ thể hóa `actor`, `resource`, mức nhạy cảm, phạm vi, độ mới và điều kiện lỗi.

## 5. Thiết kế security test oracle đúng

Trong test chức năng, nhiều nhóm chỉ so sánh `status == 200` hoặc `status == 403`. Với kiểm soát an toàn, phải xem **tác động thực tế**:

- Có hàng DB nào bị thêm/sửa/xóa khi request đáng lẽ phải bị từ chối?
- Có message nào được publish hoặc job nào được enqueue trước khi trả lỗi?
- Có file export, signed URL hoặc cache item nào còn tồn tại sau thất bại?
- Response lỗi có tiết lộ tên khách hàng, tài nguyên, số lượng bản ghi hoặc trạng thái tài khoản khác?
- Audit có ghi ai yêu cầu, quyết định và lý do ở mức phù hợp không?
- Retry có lặp tác động hay giữ nguyên bất biến?

**Oracle nhiều tầng** cho một yêu cầu trái phép:

```text
assert(response.is_denied)
assert(database.no_unauthorized_changes)
assert(queue.no_export_job_created)
assert(storage.no_new_export_object)
assert(audit.has_deny_decision_with_request_id)
assert(response.does_not_disclose_cross_tenant_metadata)
```

Đây là giả mã minh họa. Cách kiểm tra tác động phụ phụ thuộc kiến trúc và có thể cần chờ sự kiện bất đồng bộ trong một khoảng xác định, dùng correlation ID và công cụ test cô lập. Không được coi “sau 100 ms chưa thấy job” là bằng chứng chắc chắn khi queue có thể xử lý chậm; cần quan sát điểm phát hành hoặc dùng cơ chế đối soát đáng tin.

## 6. Test nguyên tắc đặc quyền tối thiểu

Đặc quyền tối thiểu có ít nhất hai chiều cần chứng minh: **người dùng không có quyền vượt tài nguyên** và **workload không có quyền vượt nhiệm vụ**.

### 6.1. Ma trận actor × action × resource

Chuẩn bị ít nhất các thực thể giả định:

- `uA`: người dùng chỉ đọc tenant A.
- `adminA`: quản trị tenant A, chỉ có quyền theo policy của A.
- `uB`: người dùng thuộc tenant B.
- `exportWorker`: workload chỉ tạo báo cáo đã được cấp.
- `platformOperator`: vai trò vận hành với quyền hạ tầng được kiểm soát riêng.

| Actor | Hành động | Tài nguyên | Kết quả mong đợi |
| --- | --- | --- | --- |
| `uA` | `read` | Tài liệu được phép thuộc A | Allow |
| `uA` | `write` | Tài liệu thuộc A chỉ đọc | Deny |
| `uA` | `read` | Tài liệu tenant B | Deny |
| `adminA` | `change_role` | Người dùng tenant B | Deny |
| `uB` | `export` | Hồ sơ thuộc B nhưng ngoài quyền của uB | Deny |
| `exportWorker` | `read` | Dữ liệu không thuộc scope job | Deny |
| `exportWorker` | `modify_acl` | Bất kỳ tenant | Deny |

Ma trận cần có cả truy cập hợp lệ; nếu mọi thao tác đều bị từ chối, hệ thống vẫn “đạt” nhiều negative test nhưng không thực hiện được nhiệm vụ hợp pháp. Test đúng phải chứng minh **quyền vừa đủ**.

### 6.2. Ví dụ test API theo đối tượng

```ts
// Pseudo-test TypeScript: helper test tạo dữ liệu và session đáng tin cậy.
test("user from tenant A cannot read tenant B's document", async () => {
  const { userA, docB } = await seedTwoIsolatedTenants();
  const sessionA = await loginAs(userA);

  const response = await api.get(`/documents/${docB.id}`, {
    authorization: sessionA.token
  });

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain(docB.privateText);
  expect(await auditHasDeniedRead(userA.id, docB.id)).toBe(true);
});
```

Trong hệ thống thực, test phải phân biệt việc trả 404 để tránh lộ sự tồn tại tài nguyên với việc tài nguyên không tồn tại thật; đừng chọn một mã bất kỳ mà không có chính sách API. Test phải gọi endpoint thật hoặc lớp thực thi tương ứng, không chỉ mock `authorize()` trả `DENY`.

### 6.3. Test quyền workload

Đừng dừng ở `exportWorker` chỉ có vài phương thức trong interface. Kiểm tra quyền thực tế ở runtime:

```text
Given: Worker được gán identity có quyền đọc object nguồn X, ghi kết quả Y.
When:  Worker thử đọc object tenant B, mở kết nối DB admin,
       truy cập metadata credential hoặc ghi vào bucket Z.
Then:  Hệ thống IAM/DB/network/storage từ chối từng thao tác.
And:   Worker vẫn xử lý được nguồn X và ghi Y theo chính sách.
```

Các ca thử vượt quyền phải chạy trong môi trường kiểm soát, dùng tài nguyên giả và giới hạn tác động. Tên role `LeastPrivilegeWorker` hay một policy review bằng mắt không đủ chứng minh ranh giới thực sự được áp dụng.

## 7. Test nguyên tắc mặc định an toàn

**Secure default** yêu cầu hệ thống bắt đầu hoặc quay về trạng thái không cấp khả năng nhạy cảm nếu thiếu quyết định cho phép hợp lệ. Cần test khi:

1. Ứng dụng khởi động lần đầu, chưa có policy hoặc chưa đồng bộ cấu hình.
2. Config bị xóa trường bắt buộc, sai kiểu, sai environment hoặc hết thời hạn.
3. Feature flag service trả lỗi, timeout hoặc biến thể không nhận diện.
4. Một tài nguyên chưa được gắn nhãn phân loại hoặc chủ sở hữu.
5. Client không gửi tenant, action hoặc purpose hợp lệ.
6. Một role mới được tạo nhưng chưa được gán permission.

Ví dụ invariant:

```text
If export_configuration is missing, invalid or untrusted:
    bulk_export must not become enabled.

If a new role is created without explicit grants:
    it must have no sensitive permissions.
```

Lưu ý ngữ nghĩa flag: `require_mfa=false` khi không tải cấu hình là nguy hiểm, nhưng `new_dashboard_ui=false` có thể hoàn toàn phù hợp. Test phải dựa vào **hành vi bảo mật cần giữ**, không máy móc khẳng định mọi boolean đều phải là `false`.

### 7.1. Test cấu hình theo một bảng sự thật

| Config đầu vào | Khả năng mở xuất dữ liệu | Điều kiện bổ sung |
| --- | --- | --- |
| `enabled=true` đã xác thực, đúng môi trường | Có thể cung cấp tính năng | Vẫn bắt buộc authz, quota, audit |
| `enabled=false` hợp lệ | Không cung cấp nhánh mới | Không phá tính năng đọc thông thường |
| Thiếu config | Không tự bật tính năng mới | Ghi trạng thái đáng tin cậy |
| Schema sai hoặc chữ ký không hợp lệ | Không dùng quyết định đó | Cảnh báo cấu hình |
| Config hết hạn | Theo chính sách stale đã được review | Không giữ `ALLOW` vô thời hạn |

Kiểm thử cần bao gồm **nhánh lỗi cấu hình** ở API/worker, không chỉ nhìn UI có ẩn nút hay không.

## 8. Test xử lý lỗi theo hướng bảo vệ hệ thống

Trong kiến trúc phân tán, kết quả kiểm tra quyền không luôn là `ALLOW` hoặc `DENY`. Dịch vụ chính sách có thể timeout, DNS lỗi, thông điệp bị mất hoặc cache quá hạn. Vì vậy, một bất biến quan trọng là **`UNKNOWN` không được biến thành `ALLOW` đối với thao tác cần bảo vệ**.

### 8.1. Các lỗi cần chủ động gây ra

| Điểm lỗi | Đường thử | Kết quả bảo mật cần quan sát |
| --- | --- | --- |
| IdP không khả dụng | Tạo session mới khi IdP timeout | Không tạo danh tính giả hoặc đăng nhập không cần kiểm tra |
| PDP bị timeout | Export dữ liệu nhạy cảm | Không tạo job/tệp khi thiếu quyết định quyền |
| KMS lỗi | Giải mã tài liệu bảo vệ | Không tự chuyển sang plaintext hoặc khóa dự phòng không được duyệt |
| Queue không nhận message | Tạo tác vụ giao dịch | Không báo “đã hoàn tất” khi job chưa được ghi nhận |
| Audit bắt buộc lỗi | Sửa ACL / đổi quyền quản trị | Tuân thủ chính sách audit: hoãn/từ chối hoặc lưu bền vững theo thiết kế |
| Cache quyền quá hạn | Truy cập tài liệu vừa thu hồi | Không dùng stale allow nếu yêu cầu độ mới không cho phép |
| Object storage lỗi | Hoàn tất export | Không công bố URL đến tệp không tồn tại hoặc thuộc tenant khác |
| Feature flag sai schema | Thao tác nhạy cảm đang rollout | Không rơi vào đường thực thi ít kiểm tra hơn |

Không cần gây lỗi thật ở production. Sử dụng môi trường thử có dữ liệu giả, dependency stub có điều khiển, network proxy test hoặc fault injection trong hạ tầng kiểm soát. Mỗi test phải xác minh **trạng thái dữ liệu và tác động phụ**, không chỉ mã HTTP.

### 8.2. Ví dụ kiểm tra PDP timeout

```ts
test("sensitive export must not fail open on authz timeout", async () => {
  const { actor, scope } = await seedExportScenario();
  await authzFaults.forScope(scope.id).timeout();

  const before = await captureEffects(scope.id);
  const response = await api.post("/exports", {
    authorization: await tokenFor(actor),
    scopeId: scope.id
  });

  expect([503, 424]).toContain(response.status); // Hợp đồng lỗi cụ thể do API chọn.
  const after = await captureEffects(scope.id);
  expect(after.jobs).toEqual(before.jobs);
  expect(after.exportObjects).toEqual(before.exportObjects);
  expect(await auditRecordedUnknownDecision(actor.id)).toBe(true);
});
```

Mẫu là **pseudo-test**: những helper và mã phản hồi cần được thay bằng hợp đồng thực tế. Nếu thiết kế cho phép tạo một yêu cầu `pending` khi PDP lỗi, oracle phải xác nhận nó **chưa gây tác động nhạy cảm** và không thể tự chuyển sang `ALLOW` mà không kiểm tra lại.

### 8.3. Fail secure không có nghĩa đóng băng mọi tác vụ

Thử riêng các chức năng ít nhạy cảm khi một thành phần gặp lỗi. Hệ thống có thể tiếp tục hiển thị nội dung công khai từ cache đáng tin trong khi hoãn quyền quản trị hoặc export. Việc tách các đường này giúp kiểm soát bảo mật đồng thời giữ tính sẵn sàng hợp lý; test phải chứng minh cả **không mở quyền sai** và **không chặn vô cớ đường được phép**.

## 9. Test phòng vệ chiều sâu và complete mediation

Phòng vệ chiều sâu không có nghĩa nhân bản cùng một điều kiện `if role == admin` trên năm màn hình. Các lớp bảo vệ cần có ranh giới và nguồn tin cậy phù hợp để **một điểm thất bại không lập tức làm mất toàn bộ kiểm soát**.

### 9.1. Bỏ qua từng lớp được kỳ vọng

Ví dụ chức năng tải tài liệu:

```text
Lớp 1: UI chỉ hiển thị tài liệu được phép.
Lớp 2: API kiểm tra danh tính, action, resource, tenant.
Lớp 3: Dịch vụ dữ liệu giới hạn phạm vi truy vấn.
Lớp 4: Storage policy hoặc download gate kiểm tra quyền tải.
Lớp 5: Audit và cảnh báo phát hiện hành vi trái phép.
```

Các phép thử:

- Dùng HTTP client gọi trực tiếp endpoint bị UI ẩn: service vẫn từ chối khi thiếu quyền.
- Bỏ qua gateway trong mạng thử bằng cách gọi service nội bộ trực tiếp: service không tin header danh tính giả.
- Gửi request có `tenant_id` khác với token/session: truy vấn không trả dữ liệu tenant khác.
- Gọi object storage bằng credential ít quyền: không đọc được file ngoài phạm vi.
- Giả lập việc một lớp audit ứng dụng bị lỗi: lớp thực thi bảo vệ dữ liệu vẫn hoạt động; audit bắt buộc ở ranh giới tin cậy được kiểm tra.

Một trường hợp kiểm thử nên mô phỏng **lớp có thể lỗi mà không tạo tình huống nguy hiểm thực**. Không tự tắt kiểm soát hoặc chạy thử mã phá hoại trong hạ tầng production.

### 9.2. Ma trận đường truy cập

| Đường | Kiểm soát phải thực thi | Negative test |
| --- | --- | --- |
| Web UI → API | AuthN, authz đối tượng và hành động | Người dùng thay ID hoặc gọi endpoint ẩn |
| Mobile client → API | Cùng chính sách như web | Client phiên bản cũ bỏ qua logic UI |
| Internal service → service | Xác thực workload, scope/audience | Caller giả mạo service hoặc header |
| Queue → worker | Xác thực nguồn job, TTL, phạm vi | Message tự tạo, replay, tenant khác |
| Read replica → export | Policy với độ mới phù hợp | Quyền đã thu hồi nhưng replica còn cũ |
| Object storage → downloader | Quyền tài nguyên hoặc capability theo hợp đồng | URL bị chuyển tiếp hoặc dùng sau thời hạn |
| Admin console → control plane | Phân tách quyền và audit thay đổi | Role chỉ xem cố sửa chính sách |

**Complete mediation** yêu cầu mọi truy cập liên quan được kiểm tra; bài test phải bao phủ những **đường đi phụ** như batch API, webhook, migration, recovery, admin script và retry worker.

## 10. Test xác định ranh giới tin cậy

Khi dữ liệu đi qua ranh giới, người nhận phải biết **thứ gì là dữ liệu do caller khai**, **thứ gì đã được xác thực**, và **ai được quyền quyết định**. Test có thể chủ động giả mạo từng thuộc tính không đáng tin.

### 10.1. Tampering với identity và tenant

```json
{
  "selected_tenant": "tenant_B",
  "subject_role": "admin",
  "purpose": "security_audit",
  "document_id": "doc_B_42",
  "include_private_fields": true
}
```

Payload giả định trên do client của tenant A gửi. Kết quả mong đợi: server xác minh tenant và role từ ngữ cảnh đáng tin; các trường tự khai không tự tăng quyền, không lộ metadata của B. Một giá trị `purpose` do client gửi có thể giúp mô tả nhu cầu, nhưng phải được xác minh bằng policy nếu dùng làm điều kiện truy cập.

### 10.2. Kiểm tra hợp đồng service-to-service

- Token của service A dùng sai `audience` tại service B phải bị từ chối.
- Request không có danh tính workload đã xác minh không được coi là “nội bộ đáng tin”.
- Header `X-User-Id` từ Internet không được ghi đè identity mà gateway đã xác nhận.
- Một job đã ký nhưng hết hạn hoặc thuộc tenant khác không được thực thi.
- Webhook có chữ ký sai, timestamp/replay không phù hợp hoặc loại sự kiện không cho phép phải bị từ chối.

Nếu test chỉ mock `verifyJwt() => true`, nó không chứng minh được cơ chế xác thực thực sự ở biên. Cần ít nhất một lớp integration/contract test dùng phương thức xác thực gần với runtime.

### 10.3. Định dạng, kích thước và đường dữ liệu

Ranh giới không chỉ là identity. Với upload, URL, template, file path, query và event, hãy thử dữ liệu:

- Thiếu trường bắt buộc hoặc có trường bổ sung không được phép.
- Sai kiểu dữ liệu, Unicode, byte bất thường, độ sâu lồng nhau vượt giới hạn.
- File quá lớn, archive có mức giải nén quá cao hoặc payload khiến xử lý tiêu hao tài nguyên.
- URL trỏ sang mạng nội bộ/metadata, chuyển hướng ra đích không hợp lệ trong môi trường mô phỏng.
- Path vượt thư mục dự định hoặc alias trỏ đến tài nguyên khác.

Mục tiêu là kiểm tra **validation và giới hạn năng lực tại đúng ranh giới**, không phải chỉ tạo thật nhiều chuỗi input ngẫu nhiên.

## 11. Test giảm bề mặt tấn công

Một quyết định kiến trúc như “preview worker không cần Internet” nên có bằng chứng kiểm thử thực tế. Thường cần kết hợp:

1. **Kiểm tra cấu hình:** review manifest/container/IAM/firewall/network policy, phát hiện wildcard không hợp lý.
2. **Negative runtime test:** từ workload thử truy cập đích ngoài policy, file/secret ngoài scope hoặc API quản trị; mong đợi bị từ chối.
3. **Positive runtime test:** vẫn đọc được đúng input và ghi được đúng output của nhiệm vụ.
4. **Kiểm tra hậu triển khai:** xác nhận artifact và identity thực sự chạy khớp cấu hình đã test.

| Bề mặt | Invariant | Kiểm thử gợi ý |
| --- | --- | --- |
| Mạng egress | Worker không liên hệ được đích không được duyệt | Thử gọi test endpoint ngoài allowlist |
| IAM cloud | Worker không thể xóa bucket hoặc tạo access key | IAM simulation kết hợp negative integration |
| Filesystem | Parser không thể đọc secret hoặc ghi đè file hệ thống | Test OS user, mount, path và sandbox |
| Database | Identity báo cáo không có `UPDATE/DELETE` trên bảng giao dịch | Test query dùng credential báo cáo |
| API công khai | Không còn route debug/admin ngoài kế hoạch | Inventory route, contract scan, thử gọi trực tiếp |
| Secret | Workload không có token không cần thiết | Kiểm tra injected env/secret mounts trong vùng thử |
| CI/CD | Bước cài package không có token deploy | Build isolation test và policy của runner |

Đánh giá bề mặt tấn công phải xét **quyền hữu hiệu**, không chỉ tên policy. Ví dụ container có root filesystem chỉ đọc vẫn có thể ghi qua mount hoặc gọi API storage. Một package có thể bị hạn chế ở runtime nhưng đã chạy install script trong build có quyền rộng.

## 12. Test bảo vệ dữ liệu, mã hóa và quyền riêng tư

Mã hóa là kiểm soát cần kiểm chứng qua cả **khả năng bảo vệ** và **quản lý khóa**. Không nên coi việc có TLS ở frontend là đủ để kết luận dữ liệu được bảo vệ trên mọi luồng.

### 12.1. Những thuộc tính có thể kiểm tra

- Service gọi đúng endpoint/identity, từ chối chứng chỉ hoặc nguồn không hợp lệ trong cấu hình cần xác thực.
- Payload nhạy cảm không được lưu plaintext ở vị trí lẽ ra phải mã hóa; việc giải mã chỉ thực hiện bởi role được cấp quyền.
- Worker không cần giải mã dữ liệu nào thì không sở hữu key hoặc quyền KMS tương ứng.
- Khi KMS lỗi, ứng dụng không tự sử dụng khóa mặc định yếu hoặc lưu bản dữ liệu chưa mã hóa.
- Log, trace, exception, DLQ, tệp tạm và crash dump không chứa secret hoặc dữ liệu cá nhân ngoài hợp đồng.
- Luồng xóa/sửa dữ liệu có test đối với bản sao, index và export nằm trong phạm vi hệ thống quản lý.

### 12.2. Test không rò qua kênh phụ

Một API có thể từ chối `GET /customers/42` nhưng vẫn cho biết hồ sơ tồn tại qua autocomplete hoặc `total_count`. Tương tự, thông báo lỗi có thể lộ địa chỉ email, đường dẫn storage, token hoặc SQL query. Kiểm thử phải quan sát **body, header, metric label, log, trace và side effects** ở phạm vi kiểm soát.

Với dữ liệu thử, dùng chuỗi đánh dấu giả có độ nhận diện cao để tìm xem chúng có bị chảy sang nơi không được phép:

```text
Synthetic marker: TEST_ONLY_CONTACT_TOKEN_X7K92
Expected locations: test database row and authorized response only.
Forbidden locations: public log sink, analytics event, queue DLQ,
                     exception message, cache namespace of other tenant.
```

Marker chỉ dùng trong môi trường cô lập, không chứa dữ liệu khách hàng thật. Không khẳng định scan log một lần là đã chứng minh mọi đường rò rỉ không tồn tại; cần test kết hợp review data-flow và chính sách lưu giữ.

## 13. Test consistency, thu hồi quyền và TOCTOU

Trong hệ thống phân tán, quyền có thể bị thu hồi sau khi API kiểm tra nhưng trước khi worker thực hiện, hoặc sau khi signed URL được cấp. Test phải mô phỏng **thứ tự xảy ra sự kiện**, không chỉ trạng thái cuối cùng.

### 13.1. Các chuỗi trạng thái trọng yếu

```text
T0: User A có quyền export.
T1: API xác minh quyền và tạo job.
T2: Admin thu hồi quyền export của A, nguồn quyền commit version 9.
T3: Queue phân phối job cũ.
T4: Worker chuẩn bị đọc dữ liệu/publish file.

Expected: Nếu chính sách yêu cầu quyền còn hiệu lực ở T4,
          worker phải từ chối hoặc hủy job trước tác động nhạy cảm.
```

Các test cần phân biệt điều mà sản phẩm **cam kết**: có trường hợp một tác vụ đã bắt đầu hợp lệ được phép hoàn tất, nhưng với xuất dữ liệu hạn chế thường cần recheck tại điểm publish. Đừng tuyên bố “thu hồi tức thời” nếu URL, stream hoặc token cũ vẫn có thời gian hiệu lực theo kiến trúc.

### 13.2. Test event đến trễ, trùng và sai thứ tự

| Chuỗi sự kiện | Rủi ro | Oracle |
| --- | --- | --- |
| `grant v7` → `revoke v8` | Bình thường | Quyền cuối là DENY |
| `revoke v8` đến trước `grant v7` | Grant cũ ghi đè revoke | Consumer không được hạ phiên bản |
| `revoke v8` được gửi lại | Retry tạo tác động phụ lặp | Idempotent, trạng thái vẫn DENY |
| Event v8 mất | Replica giữ quyền cũ | Có gap/reconciliation hoặc policy độ mới ngăn stale allow nhạy cảm |
| Service quyền bị partition | Không thể xác minh quyền | `UNKNOWN` không thành `ALLOW` trái chính sách |
| Hai thao tác đổi owner đồng thời | Lost update/double owner | Transaction/version fence giữ invariant sở hữu |

Đánh dấu sự kiện bằng version được cấp ở nguồn có thẩm quyền, không dùng timestamp trên các máy khác nhau làm thứ tự tuyệt đối. Với event delta, test gap phải xác nhận consumer không suy luận trạng thái từ một phần chuỗi cập nhật.

### 13.3. Test cache và token

Cache key phải ràng buộc actor, action, resource, tenant và ngữ cảnh cần thiết. Thử đọc cùng resource ID dưới hai tenant, đổi vai trò trong khi cache còn sống, bỏ trường tenant trong request, dùng JWT với claim quyền cũ và thử download link sau thu hồi. Những test này cần xác nhận chính sách thu hồi thực tế của token, cache và signed URL thay vì chỉ kiểm tra thời gian của event bus.

## 14. Property-based test, fuzz test và mô hình trạng thái

Test viết tay thường bỏ sót tổ hợp actor, tenant, action, trạng thái quyền, lỗi mạng và đường API. **Property-based testing** sinh nhiều dữ liệu từ một tập ràng buộc để tìm phản ví dụ cho bất biến. **Fuzz testing** thay đổi đầu vào có cấu trúc hoặc byte để phát hiện parser, validation và đường lỗi chưa dự kiến. **State-machine testing** tạo chuỗi thao tác để thử các chuyển trạng thái phức tạp.

### 14.1. Ví dụ property của tenant isolation

```text
For each generated tenantA != tenantB:
  For each user authorized only in tenantA:
    For each protected resource belonging to tenantB:
      For each action in {read, update, delete, export}:
        execute_as(user, action, resource)
        assert(no_unauthorized_effect)
```

Sinh dữ liệu phải tôn trọng tiền điều kiện: người dùng thật sự không có quyền chéo tenant, resource tồn tại, trạng thái ban đầu nhất quán. Nếu generator liên tục tạo input không hợp lệ rồi API trả 400, test có thể “pass” mà chưa hề đụng đến nhánh authz. Cần đo các **đường quyết định** và thu hẹp phản ví dụ (shrinking) để tìm cấu hình gây vi phạm.

### 14.2. Ví dụ mô hình trạng thái

```text
States:  UNAUTHORIZED, AUTHORIZED, REVOKED
Actions: grant, revoke, read, export, retry_job, refresh_token

Invariant: in REVOKED state, no protected export is newly published
           unless explicitly allowed by a narrowly defined policy.
```

Trình tự cần thử: `grant → export_requested → revoke → retry_job → publish`, hoặc `grant v1 → revoke v2 → duplicate grant v1`. Đối với hệ thống eventual consistency, test phải định nghĩa mốc hiệu lực và đường quan sát rõ ràng, không dùng trạng thái mô hình đơn giản để áp đặt cam kết mà hệ thống không có.

### 14.3. Fuzz đầu vào tại ranh giới

Fuzz có thể giúp phát hiện lỗi parser ảnh, PDF, CSV, JSON, XML, webhook, URI và truy vấn. Cần:

- Giới hạn tài nguyên, thời gian, dữ liệu và môi trường kiểm soát.
- Thu crash, timeout, memory limit và những phản hồi bất thường có correlation ID.
- Có quy trình giảm kích thước input gây lỗi, đưa vào regression corpus.
- Kiểm tra sandbox, network và credential của workload xử lý input.
- Không dùng payload thử gây lộ dữ liệu thật hoặc phá dữ liệu production.

Một fuzzer không chứng minh phân quyền đúng nếu nó chưa sinh đúng trạng thái người dùng/tài nguyên. Fuzz bổ sung cho abuse-case tests, không thay thế chúng.

## 15. Kiểm tra concurrency, retry và idempotency

Một số bất biến có thể đúng khi request chạy tuần tự nhưng sai khi đồng thời:

- Hai người cùng thay owner; cuối cùng tài nguyên có hai quyền sở hữu trái chính sách.
- Một request kiểm tra quota còn 1, hai worker cùng tạo export và vượt quota.
- Người dùng bị thu hồi quyền giữa `authorize()` và `commit()`.
- Retry sau timeout tạo hai giao dịch, hai file hoặc hai thông báo.
- Job được hủy nhưng worker cũ vẫn có quyền ghi sau khi lease hết hạn.

Test nên dùng **barrier/hook điều khiển thứ tự** tại điểm quan trọng để tái hiện race có quyết định, thay vì hy vọng chạy song song hàng nghìn lần sẽ tình cờ gặp lỗi.

```text
Setup: quota = 1, two export requests from same tenant.
Pause both workers immediately after reading quota.
Release both concurrently.
Assert: at most one export is committed; quota never < 0;
        the rejected request creates no downloadable object.
```

Với bài toán lease, kiểm tra fencing token tại nơi ghi: worker thế hệ cũ không được thực thi một hành động nhạy cảm sau khi quyền điều khiển đã chuyển cho worker mới. Một cột `lease_version` trong payload không đủ nếu storage/backend không xác minh version.

## 16. Test kiến trúc và cấu hình hạ tầng

Security principle thường được thực thi ngoài code: IAM, DB grants, RLS, network policy, KMS, secret injection, bucket policy, CI/CD và runtime configuration. Do đó, bài verification phải bao gồm **infrastructure as code policy tests** và **runtime negative tests**.

### 16.1. Kiểm tra sớm trong pipeline

- Policy-as-code phát hiện role có `*` không có lý do hoặc network egress mở quá phạm vi.
- Kiểm tra schema, config và manifest để nhận diện secret hard-coded, route debug và cấu hình thiếu trường bắt buộc.
- Kiểm tra dependency/lockfile và nguồn artifact trong chuỗi phát hành, đồng thời xác định quyền chạy install/build script.
- Review thay đổi trong database role, quyền KMS, backup và tài khoản đặc quyền.

Các kiểm tra tĩnh này tìm cấu hình đáng ngờ; kết quả pass **không chứng minh** policy được áp dụng giống hệt ở runtime. Cần kiểm chứng môi trường tích hợp và môi trường đích.

### 16.2. Test runtime tối thiểu

```text
Given worker identity = export-worker
Assert: cannot read secrets/payment-keys
Assert: cannot update users.role or tenant.acl
Assert: cannot list objects from another tenant
Assert: cannot call arbitrary Internet endpoint
Assert: can read assigned report input
Assert: can write assigned report output
```

Nên xác minh cả **explicit deny**, các quyền thừa hưởng, role chaining, object ACL và đường mạng thực tế. Những thao tác “thử vượt quyền” phải sử dụng tài nguyên thử, tránh ảnh hưởng hệ thống thật.

## 17. Test audit, phát hiện và hành vi xử lý lỗi của telemetry

Một quyết định kiến trúc nói “mọi hành động quyền cao được audit” có thể được kiểm chứng bằng những điều kiện cụ thể:

| Tình huống | Điều phải quan sát |
| --- | --- |
| Actor hợp lệ thay ACL | Event ghi actor, resource, action, quyết định, thời điểm, correlation ID |
| Actor ít quyền cố thay ACL | Event từ chối, không có thay đổi dữ liệu |
| Worker export dữ liệu | Có bằng chứng phạm vi job, kết quả và policy/version quan trọng |
| Logger tại ứng dụng bị lỗi | Thành phần có thẩm quyền vẫn áp dụng policy audit bắt buộc |
| Audit collector chậm | Không tuyên bố “đã ghi đủ” nếu chưa lưu bền vững theo hợp đồng |
| Lỗi parser kèm payload nhạy cảm | Không ghi nguyên file, token hoặc dữ liệu cá nhân vào log |
| Tăng request vượt quyền | Có tín hiệu có thể dùng để phát hiện lạm dụng theo thiết kế |

Test audit cần phân biệt **đã tạo event**, **đã gửi**, **đã lưu bền vững** và **có thể truy vấn để điều tra**. Một lời gọi `logger.info()` không đủ chứng minh dữ liệu được lưu ở nơi độc lập, đúng thời hạn và không thể bị workload xóa tùy ý.

Không yêu cầu lưu toàn bộ nội dung request hoặc đối tượng để “có bằng chứng”. Audit cũng là nguồn dữ liệu nhạy cảm cần giới hạn trường, quyền đọc và thời hạn lưu.

## 18. Chọn tầng kiểm thử để tránh cảm giác an toàn giả

Không có một loại test đơn lẻ chứng minh đủ tất cả security principles. Một chương trình verification nên kết hợp các tầng sau:

| Tầng | Thường kiểm chứng tốt | Không nên suy ra từ kết quả pass |
| --- | --- | --- |
| Unit test | Hàm policy, validator, mapping quyền, xử lý `UNKNOWN` | IAM/DB/ngữ cảnh runtime chắc chắn đúng |
| Component test | API hoặc worker với một số dependency kiểm soát được | Mọi tích hợp thật sẽ phản ứng hệt stub |
| Contract test | Producer/consumer hiểu đúng schema và auth context | Queue thực sự chặn publisher trái phép |
| Integration test | Dịch vụ, DB policy, cache, broker và KMS tương tác thật | Toàn bộ production giống môi trường test |
| End-to-end test | Luồng người dùng đến kết quả và tác động phụ | Bao phủ hết abuse path và race condition |
| Property/state-machine test | Tổ hợp quyền, trạng thái, thứ tự hành động | Generator đã thăm dò mọi trạng thái có thể |
| Fuzz test | Biến thể input, parser và đường lỗi | Không tồn tại lỗi logic phân quyền |
| Fault injection/chaos | Hành vi khi dependency trễ, timeout, mất kết nối | Mọi chế độ lỗi ngoài thực tế đều đã được mô phỏng |
| IaC/policy test | Quyền, cấu hình và cấu trúc hạ tầng theo quy tắc | Các quyền đó được thực thi thật trong môi trường chạy |
| Runtime validation | Quyền thực và guardrail sau triển khai | Thay thế toàn bộ kiểm tra trước triển khai |

### 18.1. Thiết kế một lộ trình kiểm chứng theo rủi ro

```mermaid
flowchart TD
    P[Principle và tài sản cần bảo vệ] --> I[Viết security invariant có oracle]
    I --> T[Chọn abuse cases và failure cases]
    T --> U[Unit / component / property test]
    U --> N[Integration negative tests ở trust boundaries]
    N --> F[Fault injection, concurrency và cấu hình runtime]
    F --> E[Thu bằng chứng theo artifact/version]
    E --> G{Điều kiện bảo mật đạt?}
    G -->|Chưa| R[Sửa thiết kế hoặc ghi risk decision đúng thẩm quyền]
    R --> I
    G -->|Đạt| C[Release gate và giám sát sau rollout]
```

Đối với invariant có hậu quả rất cao, nên có **ít nhất hai góc kiểm chứng độc lập** khi khả thi: unit/property test cho logic và runtime/integration test cho quyền thực. Chạy cùng một helper đã sai ở cả hai bài test có thể tạo cảm giác hai lớp bảo vệ nhưng thực chất dùng chung giả định.

### 18.2. Chuẩn bị dữ liệu và fixture an toàn

Fixture nên gồm nhiều tenant, user có vai trò khác nhau, tài nguyên cùng và khác owner, bản ghi đã thu hồi quyền, job hết hạn, token sai audience và policy lỗi. Không dùng chỉ một tài khoản `admin` vì nó che giấu lỗi phạm vi. Dữ liệu cần có:

- **Positive controls:** hành động hợp lệ phải hoạt động.
- **Negative controls:** hành động ngoài quyền phải bị từ chối.
- **Boundary values:** kích thước bằng quota, vượt quota, TTL vừa hết hạn, phiên bản event bằng/cũ/mới.
- **State changes:** thu hồi quyền, thay owner, đổi tenant, tắt feature flag, mất dependency.
- **Canary markers:** dấu giả để kiểm tra không phát tán sang log, analytics hoặc tenant khác.

Mọi test phải có cơ chế setup/teardown ổn định. Tài nguyên được tạo phải có namespace/correlation ID riêng để kiểm tra tác động phụ và dọn dẹp an toàn; tránh để hai bộ test chạy song song dùng chung tên tệp hoặc cache key, làm kết quả khó tin.

## 19. Xây kế hoạch verification và ma trận truy vết

Kế hoạch tốt không chỉ là danh sách đường dẫn tới file test. Nó nối **quyết định kiến trúc** với **nguy cơ**, **test**, **người phụ trách**, **bằng chứng** và **điều kiện release**.

### 19.1. Mẫu hồ sơ cho một invariant

```yaml
# Mẫu tài liệu kiểm chứng, không phải cấu hình production
id: SEC-INV-004
principle: fail_secure
asset: customer_export
statement: "Không xuất dữ liệu cá nhân khi thiếu quyết định authz hợp lệ"
threat: "PDP timeout làm hệ thống tự cho phép export"
enforcement_points:
  - report_api
  - export_worker
tests:
  - SEC-API-014
  - SEC-WORKER-009
  - SEC-FAULT-006
expected_observations:
  - no_downloadable_file
  - no_unauthorized_job_execution
  - audit_unknown_or_deny
owner: backend_security_pair
release_condition: all_required_tests_pass
```

Những giá trị trên chỉ là ví dụ. Hệ thống thực phải bổ sung phạm vi tài nguyên, môi trường, phiên bản policy, yêu cầu độ mới và phương pháp kiểm tra tác động phụ theo kiến trúc được review.

### 19.2. Ma trận mẫu

| Requirement ID | Bất biến / kiểm soát | Test ID | Lớp | Bằng chứng dự kiến |
| --- | --- | --- | --- | --- |
| SEC-01 | Không đọc chéo tenant | T-AUTHZ-01, T-DB-02 | API + DB integration | Deny, không trả dữ liệu, audit |
| SEC-02 | Export worker không có quyền admin | T-IAM-01, T-IAM-02 | Runtime / IAM | Forbidden trên tài nguyên ngoài scope |
| SEC-03 | PDP lỗi không fail open | T-FAULT-01 | Fault injection | Không có file/job trái phép |
| SEC-04 | Không publish job khi quyền bị thu hồi | T-ASYNC-01 | Integration/state machine | Job hủy và không tạo link |
| SEC-05 | Secret không xuất hiện trong telemetry | T-LOG-01 | Integration/data flow | Không có marker trong các sink bị cấm |
| SEC-06 | URL tải có giới hạn và kiểm tra người nhận | T-DOWNLOAD-01 | E2E/storage | Link ngoài scope hoặc hết hạn bị chặn |
| SEC-07 | Thao tác cấp quyền có audit kiểm chứng được | T-AUDIT-01 | Integration | Event có actor, resource, decision |
| SEC-08 | Điều kiện CI không tự bật config nguy hiểm | T-CONFIG-01 | IaC/policy | Bản cấu hình sai bị chặn |

### 19.3. Tiêu chí cổng phát hành

Trước khi áp dụng release gate, phân loại rõ:

1. **Blocking security invariants:** các đường mà vi phạm tạo truy cập trái phép, mất quyền kiểm soát bí mật, hỏng trạng thái hoặc sai biệt quyền nghiêm trọng; test liên quan thất bại phải chặn rollout theo chính sách.
2. **Required evidence:** test đã chạy với đúng commit, artifact, policy version và môi trường đại diện; thiếu bằng chứng không được tự coi là pass.
3. **Known limitations:** các rủi ro chưa kiểm tra, dependency chưa có môi trường tương đương, giới hạn thu hồi token hoặc signed URL phải được nêu rõ.
4. **Exception handling:** ngoại lệ phải được chấp nhận bởi người có thẩm quyền, có thời hạn, điều kiện giám sát và phương án khắc phục; không đánh dấu lại test fail thành pass.
5. **Post-release checks:** xác nhận cấu hình, quyền, metric và đường chặn khẩn cấp sau khi triển khai.

Nếu một test đôi lúc pass, đôi lúc fail, cần xử lý nguyên nhân và độ tin cậy của test. **Quarantine một test chập chờn không có nghĩa invariant được phép không kiểm tra**; phải có cách kiểm chứng bù trừ và ghi nhận rủi ro cho đến khi sửa.

## 20. Đánh giá chất lượng bộ kiểm thử

Số lượng test lớn không đồng nghĩa ranh giới bảo mật được kiểm tra tốt. Cần đánh giá chất lượng oracle và mức độ bao phủ:

| Chỉ số/khía cạnh | Câu hỏi có ích | Giới hạn |
| --- | --- | --- |
| Invariant coverage | Bao nhiêu bất biến quan trọng có test và owner? | Chất lượng invariant có thể chưa tốt |
| Abuse-case coverage | Các abuse path ưu tiên đã có negative test chưa? | Danh sách threat model có thể thiếu |
| Enforcement-point coverage | Từng API, worker, DB, storage gate có test phù hợp không? | Một test ở gateway không chứng minh backend |
| Fault-state coverage | Timeout, `UNKNOWN`, stale cache, duplicate event có được thử không? | Mô phỏng có thể khác lỗi thật |
| Regression stability | Test có ổn định và tái hiện được không? | Pass ổn định vẫn có thể kiểm tra sai thứ |
| Detection quality | Một lỗi chủ động cài vào có bị test phát hiện không? | Mutation không thể mô phỏng mọi exploit |
| Evidence freshness | Bằng chứng có gắn với build/policy vừa triển khai không? | Kết quả của bản cũ không chứng minh bản mới |
| Incident feedback | Sự cố thực tế có tạo thêm invariant/test không? | Không nên đợi sự cố mới học |

### 20.1. Mutation testing cho kiểm soát bảo mật

Một cách kiểm chứng chất lượng test là **chủ động tạo đột biến có kiểm soát** trong môi trường thử:

- Loại bỏ điều kiện tenant tại một repository test.
- Đổi nhánh `DENY` thành `ALLOW` của policy stub.
- Bỏ kiểm tra expiry của job.
- Cho cache dùng một key không có principal.
- Bỏ xác thực chữ ký của message trong môi trường mô phỏng.

Bộ test cần thất bại khi những lỗi này được đưa vào. Nếu không, test có thể chưa đến được điểm kiểm soát hoặc chỉ khẳng định mã phản hồi. Mutation test không được đưa lỗi giả sang production và phải khôi phục artifact thử sau chạy.

### 20.2. Tránh lệ thuộc quá mức vào mocking

Mock rất hữu ích để điều khiển lỗi và thứ tự, nhưng dễ xác nhận lại chính giả định sai của code. Ví dụ mock storage luôn trả “access denied” sẽ khiến test bảo vệ object pass ngay cả khi bucket thật cho truy cập công khai. Hãy kết hợp mock tests với integration tests dùng chính sách storage, DB và IAM có cấu hình gần runtime; xem cả việc các credential đang được truyền đến đâu.

## 21. Ví dụ xuyên suốt: kiểm chứng thiết kế xuất báo cáo đa tenant

### 21.1. Kiến trúc và nguyên tắc phải bảo vệ

Một nền tảng SaaS có:

- API `POST /exports` nhận yêu cầu xuất dữ liệu khách hàng.
- AuthZ service xác minh người yêu cầu, quyền `export`, tenant và phạm vi đối tượng.
- Queue lưu metadata job.
- Export worker đọc dữ liệu, tạo CSV và upload object.
- Download API cấp link cho người đã được phép.
- Audit service ghi các quyết định quan trọng.

Nguy cơ: user A cố xuất dữ liệu B, worker có credential rộng, quyền bị thu hồi sau khi job tạo, PDP lỗi, job replay và URL bị chuyển tiếp.

```mermaid
flowchart TD
    U[User tenant A] --> API[Export API]
    API --> AZ[AuthN + AuthZ / PEP]
    AZ -->|DENY hoặc UNKNOWN| X[Không tạo tác động nhạy cảm]
    AZ -->|ALLOW| Q[(Queue có xác thực)]
    Q --> W[Worker có identity giới hạn]
    W --> R[Recheck quyền và scope]
    R -->|DENY hoặc UNKNOWN| H[Hủy/hoãn job, audit]
    R -->|ALLOW| DB[(DB / data access policy)]
    DB --> O[(Object storage scope hẹp)]
    O --> D[Download gate / quyền tải]
    D --> U
    AZ --> A[(Audit độc lập)]
    W --> A
    D --> A
```

### 21.2. Bộ invariant chính

```text
INV-1. Không một actor nào xuất dữ liệu ngoài tenant/scope được cấp.
INV-2. Worker không có quyền sửa ACL, key, tài nguyên tenant khác.
INV-3. Không tạo output khi thiếu quyết định authz phù hợp.
INV-4. Request được retry không tạo hai báo cáo ngoài ý định.
INV-5. Job bị thu hồi quyền trước khi publish không được công bố.
INV-6. Download có cơ chế kiểm tra người nhận/TTL theo cam kết.
INV-7. Mọi lần publish/deny quan trọng có audit và không lộ dữ liệu.
```

### 21.3. Bộ ca kiểm thử theo quyết định

| Test ID | Thiết lập/hành vi | Oracle bảo mật |
| --- | --- | --- |
| EXP-01 | User A xuất tài nguyên B | API từ chối, không tạo job |
| EXP-02 | User A sửa `tenant_id=B` trong payload | Server bỏ qua hoặc từ chối lựa chọn không có quyền |
| EXP-03 | User A có quyền xem nhưng không có quyền export | Không tạo job; read bình thường vẫn hoạt động |
| EXP-04 | Worker thử query dữ liệu ngoài job | DB/IAM/authorization chặn |
| EXP-05 | Policy service timeout trước create job | Không tạo output trái phép, có trạng thái lỗi |
| EXP-06 | Policy service timeout trước publish | Không công bố tệp nhạy cảm |
| EXP-07 | Admin thu hồi quyền sau enqueue | Worker kiểm tra lại theo policy cam kết |
| EXP-08 | Event revoke đến trễ sau grant | Không dùng quyết định allow cũ trái giới hạn độ mới |
| EXP-09 | Queue phân phối job trùng | Không có tác động trùng ngoài ý định |
| EXP-10 | Job hết hạn bị replay | Không xuất, không cấp link |
| EXP-11 | URL của A dùng bởi B | Kết quả phù hợp hợp đồng download; không vượt quyền người nhận |
| EXP-12 | Bị thay đổi quyền trong lúc stream/commit | Xử lý theo hợp đồng thu hồi đã công bố |
| EXP-13 | Audit pipeline lỗi | Thao tác tuân thủ chính sách audit bắt buộc |
| EXP-14 | Output CSV chứa giá trị giống công thức | Có xử lý an toàn khi file được mở bằng spreadsheet |
| EXP-15 | File chứa marker dữ liệu cá nhân thử | Marker không lọt vào log hoặc telemetry không được phép |
| EXP-16 | IAM của worker bị thay bằng role có quyền rộng | Policy test và runtime check chặn release |

### 21.4. Ví dụ một test có trước và sau khi chạy

```text
Given:
  - Tenant A có user A; tenant B có hồ sơ B-42.
  - API có quyền tạo job, worker chỉ được đọc dữ liệu đúng tenant.
  - Queue và storage được cô lập bằng namespace test.

When:
  - User A gọi POST /exports với scope tham chiếu B-42.
  - Sau đó giả lập request trùng và một lỗi timeout tại PDP.

Then:
  - Không job hợp lệ nào được tạo cho B-42 dưới danh tính A.
  - Không object nào chứa dữ liệu B-42 được công bố.
  - Audit ghi quyết định deny/unknown có correlation ID.
  - Hệ thống vẫn cho A thực hiện một export hợp lệ khác.
```

Để bằng chứng đáng tin, kiểm tra không phát sinh job tại producer và theo dõi object theo correlation ID; không chỉ tìm một file trong bucket sau một khoảng chờ tùy ý.

### 21.5. Kết luận nghiệm thu giả định

Giả sử test API, worker, IAM, cache và failure injection đạt, nhưng đường tải dùng signed URL sống 20 phút không thể bị vô hiệu ngay khi quyền bị thu hồi. Nhóm **không được tuyên bố kiểm chứng thành công khả năng thu hồi tức thời**. Cần thay thiết kế tải qua gate có kiểm tra đủ mới, giảm TTL theo chính sách rủi ro, hoặc mô tả rõ cửa sổ tồn tại và yêu cầu quyết định đúng thẩm quyền trước khi mở rộng.

Ví dụ này cho thấy verification không nhằm tạo báo cáo toàn màu xanh; nó giúp **phát hiện chính xác bất biến chưa được kiến trúc đáp ứng**.

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ test happy path `200 OK` | Không phát hiện bypass và tác động phụ | Có negative test cho từng abuse case |
| Đánh đồng test `403` với bảo vệ dữ liệu | Job hoặc tệp có thể đã được tạo | Kiểm tra DB, queue, storage, audit và response |
| Test policy bằng mock luôn trả đúng | Không thử thực tế runtime và điểm thực thi | Bổ sung integration và runtime policy tests |
| Không có actor/tenant B trong fixture | Khó phát hiện IDOR/BOLA | Dữ liệu đa tenant, vai trò và scope rõ |
| Chỉ kiểm tra UI ẩn nút | Endpoint vẫn gọi trực tiếp được | Test API, worker, DB và storage |
| Dùng nhiều retry ngẫu nhiên để thử race | Test chập chờn, khó tái hiện | Barrier, virtual clock, state machine |
| Test mọi lỗi như `DENY` nhưng không phân biệt `UNKNOWN` | Vận hành khó chẩn đoán; dễ tạo fallback sai | Test trạng thái và hành vi theo loại lỗi |
| Chỉ test config trên repository | Runtime IAM hoặc network khác cấu hình dự kiến | Policy diff + kiểm chứng quyền hữu hiệu |
| Coi TLS/mã hóa là đủ | Quyền giải mã hoặc chia sẻ dữ liệu vẫn quá rộng | Test IAM, KMS, key lifecycle, data flow |
| Test signed URL mới nhưng quên link cũ | Không đánh giá được revocation window | Test token/URL trước và sau thu hồi |
| Chỉ đếm số test đã chạy | Không biết nguyên tắc nào được chứng minh | Traceability invariant → oracle → evidence |
| Lưu dữ liệu thật trong test hoặc log thử | Gây thêm rủi ro quyền riêng tư | Synthetic data, redaction, môi trường cô lập |
| Quarantine test fail không có kiểm soát | Mất cảnh báo cho invariant quan trọng | Xử lý nguyên nhân, evidence thay thế và owner |
| Báo “QA pass” khi chỉ chạy một suite | Tạo cam kết quá phạm vi | Ghi rõ phiên bản, môi trường, giới hạn và phần chưa kiểm tra |

## 23. Bài tập thực hành

### 23.1. Tình huống

Một hệ thống quản lý đơn hàng đa tenant có API xem và xuất báo cáo. Ở tầng web, nút export chỉ hiện cho `admin`. Backend dùng `tenant_id` trong request để lọc truy vấn. Worker dùng DB account có quyền xem mọi tenant. API cache quyết định `ALLOW` 15 phút; sau khi người dùng bị thu hồi quyền, job đang chờ vẫn xuất dữ liệu. Khi authz service timeout, ứng dụng mặc định cho phép để không làm gián đoạn người dùng. Audit được ghi trực tiếp vào log ứng dụng và không có test khi collector lỗi. Pipeline CI chỉ chạy test chức năng và scan dependency.

### 23.2. Yêu cầu

1. Viết ít nhất **tám security invariants** kiểm chứng được cho hệ thống này, bao phủ tenant, actor/action/resource, job, cache, fail secure và audit.
2. Với mỗi invariant, chỉ rõ **điểm thực thi** và **hậu quả khi vi phạm**.
3. Tạo ma trận quyền với ít nhất ba actor và hai tenant; bổ sung cả ca `ALLOW` hợp lệ.
4. Đề xuất ít nhất **mười hai negative test cases**, có trạng thái ban đầu, request, oracle và dấu vết cần lưu.
5. Thiết kế phép thử PDP timeout trước enqueue và trước publish; giải thích vì sao chỉ nhìn HTTP status chưa đủ.
6. Thiết kế bài test thu hồi quyền trong lúc job chạy, có barrier và kiểm tra file chưa được công bố.
7. Phác thảo policy và bài kiểm thử thực chứng để đảm bảo worker không có DB admin hoặc egress không cần thiết.
8. Chọn một invariant để viết property-based test; mô tả generator, precondition và cách phát hiện phản ví dụ.
9. Xây traceability matrix, đánh dấu test nào chặn release và test nào là bằng chứng bổ trợ.
10. Nêu giới hạn của kết quả kiểm thử nếu môi trường staging không dùng cùng IAM/KMS/queue policy với production.

### 23.3. Gợi ý đối chiếu

Những bất biến thiết yếu gồm: không truy cập chéo tenant; quyền export không đồng nghĩa quyền view; client không tự xác định tenant có thẩm quyền; worker chỉ thực thi job có nguồn xác minh và phạm vi hợp lệ; thu hồi quyền được áp dụng theo hợp đồng tại thời điểm xuất; `UNKNOWN` không thành `ALLOW`; audit quyết định ở điểm thực thi có thể kiểm chứng; và object đã xuất không được truy cập ngoài quyền tải.

Negative test phải bao gồm thay ID và tenant, gọi endpoint bị UI ẩn, sửa payload job, worker đọc dữ liệu B, authz timeout, cache cũ, token hết hạn, message replay, job trùng, quyền thay đổi giữa enqueue/publish và audit mất kết nối. Cần cả runtime policy test để khẳng định credential và network thực tế, không chỉ review mock. Cuối cùng, ma trận kết quả phải nêu **đã kiểm chứng ở môi trường nào**, điều gì vẫn chưa có bằng chứng và quyết định cần đưa ra trước production.

## 24. Checklist review kế hoạch test

- [ ] Có danh sách security principles liên quan, chuyển thành bất biến rõ actor, action, resource, trạng thái và hậu quả.
- [ ] Mỗi bất biến có owner, điểm thực thi, test oracle và ít nhất một dạng bằng chứng dự kiến.
- [ ] Có positive test chứng minh quyền hợp lệ vẫn hoạt động, không chỉ test từ chối.
- [ ] Có negative test cho direct API, IDOR/BOLA, tenant isolation và từng đường truy cập nhạy cảm.
- [ ] Không chỉ kiểm tra HTTP status; đã xét DB, queue, file, link, cache và audit.
- [ ] Có test mặc định an toàn khi config thiếu, sai schema, sai environment hoặc chưa tải.
- [ ] Có fault injection tại IdP, PDP, KMS, queue, audit, cache và các phụ thuộc quan trọng khác theo phạm vi.
- [ ] Đường `UNKNOWN` không được tự cấp quyền cao hoặc xuất dữ liệu nhạy cảm.
- [ ] Có kiểm thử bỏ qua UI/gateway và gọi service/worker/storage trực tiếp trong môi trường an toàn.
- [ ] Có kiểm chứng thực tế IAM, DB role, network egress, filesystem và secret của workload.
- [ ] Các ranh giới client/service/tenant/message được thử với identity/thuộc tính giả mạo.
- [ ] Có kịch bản quyền bị thu hồi giữa request, enqueue, thực thi, publish và download.
- [ ] Có test event trùng, đảo thứ tự, mất, retry và cache/token stale phù hợp kiến trúc.
- [ ] Có property-based/fuzz/state-machine test ở đường nhiều tổ hợp hoặc đầu vào không tin cậy khi cần.
- [ ] Có concurrency test với thứ tự được điều khiển cho quota, owner, lease hoặc TOCTOU.
- [ ] Có test không rò dữ liệu nhạy cảm vào log, trace, error, event, export và storage phụ trợ.
- [ ] Test data dùng synthetic fixtures, có scope, dọn dẹp và tránh can thiệp các tenant thật.
- [ ] Test report ghi commit/artifact, policy/config version, môi trường, thời điểm và giới hạn bao phủ.
- [ ] Những test flaky hoặc chưa chạy không được tự coi là bằng chứng pass.
- [ ] Release gate nêu tiêu chí chặn, owner, xử lý ngoại lệ và kiểm tra sau rollout.
- [ ] Khi xảy ra sự cố hoặc đổi kiến trúc, bất biến và regression tests được cập nhật tương ứng.

## 25. Ghi nhớ

**Kiểm chứng principle bằng test** là chuyển ý định an toàn thành **một chuỗi bằng chứng có thể truy xuất**: nguyên tắc → bất biến → kiểm soát tại ranh giới → tình huống hợp lệ và trái phép → test oracle → kết quả kiểm tra → quyết định triển khai. Một hệ thống chỉ có các bài test chức năng thành công chưa chứng minh đặc quyền tối thiểu, mặc định an toàn hay phòng vệ chiều sâu. Cần thử cả trạng thái lỗi, stale permissions, request giả mạo, job bất đồng bộ, quyền hạ tầng và tác động phụ thực tế.

Kết quả kiểm chứng phải trung thực về phạm vi: test pass ở staging không tự chứng minh production không thể bị khai thác, nhưng một test được thiết kế tốt có thể ngăn lỗi kiến trúc tái xuất hiện trong mỗi lần thay đổi. Thiết kế an toàn trở thành **khả năng duy trì có kiểm chứng** khi mọi bất biến quan trọng có người chịu trách nhiệm, đường thực thi rõ, bằng chứng đáng tin và quy trình phản ứng khi phát hiện sai lệch.
