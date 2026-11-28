# Policy rollback — khôi phục chính sách phân quyền an toàn

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **policy rollback** là gì, khi nào cần thực hiện và vì sao hoàn tác cấu hình không đồng nghĩa mọi quyết định phân quyền đã trở về trạng thái an toàn.
- Phân biệt phiên bản **chính sách phân quyền** với các thay đổi về role assignment, quyền cấp đối tượng (ACL), tenant, session/token và mã thực thi của policy engine.
- Thiết kế quy trình quay về một phiên bản chính sách đã kiểm chứng, có phê duyệt, kiểm tra tác động, kiểm soát đồng thời, triển khai và giám sát.
- Kiểm thử rollback trong hệ thống nhiều instance/tenant, đặc biệt là nguy cơ quyền cũ, cache lỗi thời và việc vô tình mở rộng quyền truy cập.

## 1. Policy rollback là gì?

Trong quản lý phân quyền (*policy management*), **policy** là tập quy tắc quyết định chủ thể (*subject*) có được thực hiện hành động (*action*) trên tài nguyên (*resource*) dưới ngữ cảnh (*context*) cụ thể hay không. Policy có thể biểu diễn dưới dạng RBAC, ABAC, biểu thức điều kiện, quan hệ với tài nguyên hoặc kết hợp nhiều mô hình.

**Policy rollback** là quá trình đưa **phiên bản policy đang có hiệu lực** trở lại một phiên bản đã được lưu và xác minh trước đó, hoặc triển khai một phiên bản khắc phục tương đương, sau khi bản cập nhật gây lỗi.

Ví dụ: phiên bản `v18` vô tình từ chối nhân viên hỗ trợ đọc ticket trong tenant của mình. Nhóm vận hành có thể quay về logic quyền của `v17` để khôi phục nghiệp vụ, **nếu** `v17` vẫn đáp ứng các yêu cầu bảo mật hiện tại.

Trong thực tế, rollback có thể mang hai mục tiêu khác nhau:

1. **Khôi phục khả dụng:** phiên bản mới gây từ chối nhầm (`DENY`), khiến tác vụ hợp lệ thất bại.
2. **Ngăn cấp quyền sai:** phiên bản mới vô tình cho phép (`ALLOW`) truy cập trái phép. Cần chặn luồng truy cập nguy hiểm càng sớm càng tốt và bảo đảm phiên bản quay về không tái tạo lỗ hổng khác.

Điểm quan trọng: **rollback không phải thao tác “undo” vô điều kiện**. Mọi phiên bản được kích hoạt lại đều phải được coi như **một lần triển khai chính sách mới**, cần kiểm tra phạm vi, điều kiện bảo mật và trạng thái hệ thống hiện tại.

## 2. Tình huống thực tế: rollback nhưng vẫn bị lọt quyền

Giả sử ứng dụng SaaS quản lý báo cáo tài chính theo tenant:

| Thời điểm | Sự kiện | Hậu quả nếu thiếu kiểm soát |
| --- | --- | --- |
| 09:00 | `v17` chỉ cho phép đọc báo cáo khi người dùng thuộc đúng tenant và có quyền `report:read` | Quyết định đúng |
| 09:10 | Triển khai `v18` với lỗi điều kiện `OR` thay vì `AND` | Người có role phù hợp nhưng **không thuộc tenant** có thể xem báo cáo |
| 09:15 | Phát hiện kiểm thử truy cập chéo tenant bị lỗi | Cần chặn ngay đường truy cập sai |
| 09:18 | Control plane đổi con trỏ policy về `v17` | Một số instance có thể vẫn sử dụng `v18` |
| 09:19 | Cache phân quyền còn mục `ALLOW` tạo bởi `v18` | Request vẫn có nguy cơ được cho phép |
| 09:25 | Kiểm tra toàn bộ instance đã nạp `v17` và không dùng cache `v18` | Mới có cơ sở xác nhận rollback đã có hiệu lực |

Đổi nhãn “current policy” về `v17` chỉ là **bước điều khiển**. Cần xác minh các điểm thực thi trên server thực sự sử dụng policy mới, xóa hoặc làm hết hiệu lực các quyết định đã cache, đồng thời ngăn truy cập nguy hiểm trong khoảng chuyển đổi.

Nếu dữ liệu đã bị lộ trong lúc `v18` có hiệu lực, rollback **không lấy lại dữ liệu đã lộ**. Hệ thống vẫn cần đánh giá tác động, kiểm toán truy cập, xử lý sự cố và các biện pháp khắc phục tiếp theo.

## 3. Cần xác định rõ thứ gì đang được rollback

“Quyền” thường được tạo từ nhiều thành phần:

~~~text
Yêu cầu = (subject, action, resource, context)
                         |
                         v
          Xác thực + trạng thái tài khoản
                         |
                         v
      Role / membership / ACL / thuộc tính
                         |
                         v
       Policy engine + policy đang active
                         |
                         v
                 ALLOW hoặc DENY
~~~

Các thành phần khác nhau có vòng đời thay đổi riêng:

| Thành phần | Ví dụ | Có được phục hồi khi rollback policy không? |
| --- | --- | --- |
| **Policy definition** | Quy tắc `report:read` cần đúng tenant | **Có**, nếu phiên bản mục tiêu chứa định nghĩa phù hợp |
| **Role assignment** | An được gán role `billing-admin` | **Không mặc định**; đây là dữ liệu phân quyền đang sống |
| **Tenant membership** | An bị loại khỏi tenant `org-a` | **Không mặc định**; rollback không được tự thêm lại thành viên |
| **Object ACL / ownership** | Chủ tài liệu thu hồi quyền chia sẻ | **Không mặc định**; phải tiếp tục tôn trọng ACL hiện tại |
| **Policy engine / code** | Nâng phiên bản engine làm đổi cách xử lý điều kiện | Có thể cần rollback **mã/runtime riêng**, theo quy trình phát hành tương ứng |
| **Session, token, cached decision** | JWT chứa role cũ, cache `ALLOW` từ `v18` | Không tự thay đổi; phải kiểm tra lại hiệu lực và vô hiệu hóa phù hợp |

Như vậy, mục tiêu là khôi phục **logic ra quyết định** nhưng vẫn đánh giá trên **dữ liệu quyền và ngữ cảnh hiện hành**. Chỉ khi kế hoạch thay đổi ban đầu thật sự bao gồm dữ liệu gán quyền thì mới cân nhắc quy trình phục hồi dữ liệu riêng, có đánh giá tác động và phê duyệt.

### Ví dụ về rollback nguy hiểm

Ngày thứ Hai, quản trị viên thu hồi vai trò `admin` của Bình vì đã chuyển nhóm. Ngày thứ Ba, nhóm phát triển rollback một policy do lỗi triển khai. Nếu hệ thống dùng snapshot cả role assignment từ Chủ nhật, Bình sẽ được cấp lại `admin` ngoài ý muốn.

**Không được lấy snapshot toàn bộ dữ liệu quyền cũ rồi khôi phục hàng loạt chỉ để rollback một rule.** Cần định nghĩa rõ phạm vi và bảo toàn các sự kiện thu hồi quyền xảy ra sau phiên bản policy mục tiêu.

## 4. Chuẩn bị khả năng rollback từ trước

### 4.1. Phiên bản bất biến và nguồn gốc rõ ràng

Mỗi lần phát hành policy nên có một **artifact bất biến** (không sửa nội dung sau khi phát hành), gắn:

- Mã phiên bản hoặc revision ID duy nhất, checksum/hash nội dung.
- Ngày tạo, người đề xuất, người duyệt, liên kết thay đổi và lý do triển khai.
- Phạm vi áp dụng: môi trường, tenant/nhóm tenant, tài nguyên và dịch vụ.
- Phiên bản schema, policy engine và các dependency cần tương thích.
- Kết quả kiểm thử phân quyền, đánh giá khác biệt quyết định (*decision diff*) và tiêu chí rollback.

Ví dụ metadata minh họa:

~~~yaml
revision: authz-policy-v18
bundleSha256: "<digest-from-build>"
engineCompatibility: "policy-engine-v3"
scope:
  environment: production
  tenantGroup: standard
review:
  changeRequest: CHG-2481
  approvedBy:
    - security-reviewer
    - service-owner
~~~

`bundleSha256` phải là digest thực tế sinh từ artifact trong pipeline; ví dụ trên là mô tả cấu trúc, không phải manifest có thể triển khai trực tiếp.

Không ghi đè nội dung `v17` bằng policy mới nhưng vẫn giữ tên `v17`. Một hệ thống quản lý tốt dùng **con trỏ active revision** hoặc tạo **revision phục hồi mới** tham chiếu nội dung đã kiểm chứng, để lịch sử luôn truy vết được.

### 4.2. Lưu bằng chứng của bản đã biết tốt

Một bản “đã từng hoạt động” chưa chắc là bản “an toàn hôm nay”. Trước khi cho phép rollback phải giữ test cases thể hiện các bất biến quan trọng:

- Không có truy cập **chéo tenant** nếu chủ thể không được cấp phép rõ ràng.
- Không có `ALLOW` khi chủ thể bị khóa, role bị thu hồi hoặc mất quyền trên tài nguyên.
- Quy tắc **deny by default** và **deny-overrides** (nếu hệ thống định nghĩa vậy) vẫn được áp dụng.
- Tác vụ nhạy cảm có kiểm tra MFA gần đây, separation of duties hoặc phê duyệt bắt buộc khi chính sách yêu cầu.
- Giới hạn scope của service account, delegation và impersonation không bị mở rộng.

Nếu `v17` có lỗ hổng từng được `v18` khắc phục, việc quay thẳng về `v17` là **không an toàn**. Cần tạo `v19` chứa phần logic ổn định của `v17` **và** giữ bản vá bảo mật cần thiết.

### 4.3. Thiết kế điểm thực thi nhận biết revision

Policy Decision Point (PDP) là nơi tính toán `ALLOW`/`DENY`. Policy Enforcement Point (PEP) là nơi thực thi kết quả tại server. Trong hệ thống phân tán, nhiều PEP/PDP có thể ở các phiên bản khác nhau.

Nên có:

- Cách biết **policy revision đang active** cho từng môi trường/tenant; không tin revision do client gửi.
- Cơ chế nạp, xác thực chữ ký/hash và kiểm tra tương thích trước khi kích hoạt.
- Khả năng báo revision đang dùng ở mỗi instance và đưa vào log/metrics.
- Cơ chế làm vô hiệu cache quyết định theo revision hoặc generation đáng tin cậy.
- Cách **chặn hoặc từ chối an toàn** các hành động rủi ro cao nếu instance chưa áp dụng revision an toàn bắt buộc.

## 5. Quy trình rollback an toàn

Quy trình dưới đây áp dụng cho rollback policy definition. Tùy mức độ khẩn cấp, có thể thực hiện các bước đánh giá trước trong pipeline và kích hoạt kế hoạch ứng phó đã chuẩn bị sẵn.

### Bước 1 — Phát hiện và khoanh vùng sự cố

Thu thập bằng chứng cụ thể: revision hiện tại, tenant/dịch vụ bị ảnh hưởng, quyết định thay đổi từ `DENY` sang `ALLOW` hoặc ngược lại, thời điểm bắt đầu, phạm vi request đã chạy.

Nếu có nghi ngờ **cấp quyền vượt phạm vi**, trước tiên hạn chế các endpoint hoặc hành động liên quan bằng deny rule/kill switch **được kiểm soát ở server**. Cơ chế chặn tạm thời phải đủ hẹp để giảm tác động nghiệp vụ và không tự tạo một đường đặc quyền mới.

### Bước 2 — Chọn revision mục tiêu

Xác minh revision cũ có đầy đủ:

1. Các quy tắc bảo vệ bắt buộc hiện hành.
2. Tương thích với policy engine, schema tài nguyên, tenant model và dữ liệu mới.
3. Các bản vá bảo mật đã phát hành sau revision đó.
4. Phạm vi áp dụng đúng. Rollback tenant `org-a` không được tác động nhầm tenant `org-b`.

Nếu không bảo đảm những điều kiện trên, cần **hotfix policy** hoặc tạm khóa hành động nguy hiểm thay vì kích hoạt revision cũ.

### Bước 3 — So sánh quyết định trước khi kích hoạt

Chạy kiểm tra `policy-as-code` với cả positive cases và negative cases. **Decision diff** phải nêu rõ những trường hợp bị thay đổi:

| Yêu cầu minh họa | `v18` (lỗi) | Revision mục tiêu | Kỳ vọng |
| --- | --- | --- | --- |
| Member `org-a` đọc báo cáo của `org-a` | ALLOW | ALLOW | Cho phép khi đủ role và điều kiện |
| Member `org-a` đọc báo cáo `org-b` | **ALLOW** | DENY | Ngăn cross-tenant |
| User bị thu hồi `report:export` thực hiện export | DENY | DENY | Không phục hồi quyền cũ |
| Viewer sửa báo cáo đã khóa | DENY | DENY | Bảo vệ trạng thái tài nguyên |
| Người duyệt hóa đơn của chính mình | DENY | DENY | Giữ separation of duties |

Kiểm thử với các thuộc tính và membership **hiện tại**; thêm ca biên cho group lồng nhau, role kế thừa, ABAC theo thời gian, tenant và resource ownership. Shadow evaluation có thể đối chiếu kết quả trên lưu lượng thật mà không thực thi quyết định của policy thử nghiệm.

### Bước 4 — Phê duyệt và kích hoạt có kiểm soát

Tùy mức độ rủi ro, cần ít nhất người chịu trách nhiệm dịch vụ và nhóm bảo mật xác nhận quyết định. Với sự cố khẩn cấp, dùng quy trình emergency change có thẩm quyền rõ ràng, giới hạn thời gian và bổ sung hậu kiểm.

Khi kích hoạt, cập nhật **con trỏ active policy** bằng cơ chế có kiểm soát đồng thời (ví dụ compare-and-swap hoặc transaction với expected revision), bảo đảm không ghi đè một bản sửa mới đã được người khác triển khai.

Một rollback có thể chuyển **từ `v18` về nội dung `v17`** nhưng vẫn tạo sự kiện phát hành mới `rollback-202` để phân biệt với lần chạy `v17` trước kia. Cách này giúp kiểm toán và theo dõi thời điểm hiệu lực.

### Bước 5 — Đồng bộ thực thi và vô hiệu hóa cache

Sau khi thay active revision:

- Buộc PDP/PEP nạp revision mới và xác nhận **thực sự đang dùng**.
- Tăng policy generation; không dùng lại quyết định cache phát sinh từ revision lỗi.
- Làm mới cache policy bundle, quyền suy diễn hoặc kết quả `ALLOW`/`DENY` tại từng instance/gateway.
- Đối với sự cố quyền vượt phạm vi, **từ chối hành động bị ảnh hưởng** tại các điểm thực thi chưa xác nhận revision an toàn.
- Xác định ngưỡng thời gian lan truyền cho phép và đường xử lý khi instance không thể nạp policy mới (ví dụ gỡ instance khỏi đường phục vụ hoặc fail closed).

**TTL ngắn không bảo đảm hiệu lực rollback ngay.** Nếu cache hoặc replica vẫn dùng phiên bản lỗi, quyền sai có thể tiếp tục tồn tại trong cửa sổ đồng bộ. Với hành động nhạy cảm, đường quyết định phải kiểm tra revision/generation tin cậy hoặc đánh giá trực tiếp theo policy hiện hành.

### Bước 6 — Xác nhận và theo dõi sau rollback

Thực hiện synthetic authorization checks qua API ở các tenant và vai trò đại diện; đo tỷ lệ lỗi, tỷ lệ `DENY`/`ALLOW` bất thường, revision đang dùng, cache hit theo revision và độ trễ lan truyền. So sánh kết quả với tiêu chí đã đặt ra.

Ghi audit: ai yêu cầu, ai duyệt, revision trước/sau, môi trường, tenant, thời điểm, lý do, kiểm thử, bằng chứng triển khai và kết quả xác nhận.

Nếu rollback không xử lý được lỗi, cần **mở một quyết định triển khai mới**: kích hoạt bản đã chứng minh an toàn khác, hotfix hoặc tiếp tục chặn chức năng bị ảnh hưởng. Không tự động chuyển qua lại giữa nhiều revision khi chưa xác định điều kiện dừng và nguyên nhân.

## 6. Mô hình triển khai với policy revision bất biến

Ví dụ bên dưới mô tả một service có Policy Registry và Policy Evaluator:

~~~mermaid
sequenceDiagram
    actor O as Người vận hành
    participant R as Policy Registry
    participant C as Active Policy Control
    participant E as PDP/PEP
    participant A as Audit Log
    O->>R: Chọn revision đã kiểm chứng
    R-->>O: Artifact, digest, test results
    O->>C: Đề nghị rollback (expectedCurrent, target)
    C->>C: Kiểm tra quyền, approvals và revision hiện tại
    C->>R: Xác thực artifact, compatibility
    R-->>C: Hợp lệ
    C->>C: Atomic switch + tăng generation
    C->>A: Ghi rollback event
    C-->>E: Revision/generation mới
    E->>R: Nạp và xác thực artifact
    E->>E: Loại bỏ cache revision cũ
    E-->>C: Báo revision áp dụng
    C-->>O: Báo trạng thái đã xác nhận
~~~

Ví dụ TypeScript sau minh họa **control plane**. Các hàm registry, transaction, audit và authorization là giao diện giả định; sản phẩm thực tế phải thực hiện kiểm tra thẩm quyền ở server và bảo đảm tính nguyên tử theo thiết kế lưu trữ:

~~~ts
type AuthenticatedActor = { id: string }; // Từ phiên đã xác thực ở server

type RollbackRequest = {
  environment: "production" | "staging";
  tenantScope: string;
  expectedActiveRevision: string;
  targetRevision: string;
  reason: string;
  changeId: string;
};

async function rollbackPolicy(
  actor: AuthenticatedActor,
  request: RollbackRequest
): Promise<void> {
  // Actor do middleware xác thực lấy từ server; tenantScope do
  // request chọn nhưng chỉ được dùng sau kiểm tra phạm vi của actor.
  await requireAuthorizedOperator(actor.id, {
    action: "policy:rollback",
    environment: request.environment,
    tenantScope: request.tenantScope
  });
  await requireApprovedChange(request.changeId, request);

  const target = await registry.getImmutableRevision(
    request.targetRevision
  );
  await registry.verifyDigestAndSignature(target);
  await assertEngineCompatible(target);
  await assertTargetMatchesScope(
    target,
    request.environment,
    request.tenantScope
  );
  await requireSecurityRegressionChecksPassed(target, request.tenantScope);

  await database.transaction(async (tx) => {
    const active = await tx.policyControl.getForUpdate(
      request.environment,
      request.tenantScope
    );

    if (active.revision !== request.expectedActiveRevision) {
      throw new Error("ACTIVE_REVISION_CHANGED");
    }

    // Chỉ thay con trỏ policy và generation, không phục hồi
    // role assignment, tenant membership hay ACL cũ.
    await tx.policyControl.setActive({
      environment: request.environment,
      tenantScope: request.tenantScope,
      revision: target.revision,
      generation: active.generation + 1
    });

    // Transactional outbox giữ sự kiện nếu broker tạm lỗi.
    await tx.outbox.add("policy.revision.changed", {
      environment: request.environment,
      tenantScope: request.tenantScope,
      fromRevision: active.revision,
      toRevision: target.revision,
      generation: active.generation + 1
    });
    await tx.audit.recordPolicyRollback({
      actorId: actor.id,
      changeId: request.changeId,
      reason: request.reason,
      before: active.revision,
      after: target.revision,
      tenantScope: request.tenantScope
    });
  });
}
~~~

**Đọc đúng giới hạn của mã minh họa:** function trên xác nhận control plane đã đổi revision, **chưa bảo đảm** mọi PDP/PEP đã chuyển phiên bản. Cần thêm quá trình xác nhận propagation và cơ chế chặn request nhạy cảm nếu revision tại điểm thực thi không đạt yêu cầu. Ngoài ra, rollout đa vùng có thể cần barrier/quorum hoặc cơ chế triển khai đồng bộ đủ mạnh với yêu cầu an toàn.

### PEP nên đối chiếu generation trước khi chấp nhận quyết định

Một cách tránh dùng quyết định cache sai revision là đưa policy generation vào khóa cache và buộc PEP lấy generation hiện hành từ nguồn đáng tin cậy:

~~~text
cache key:
  authz:<tenant>:<subject>:<action>:<resource>:<policyGeneration>

response metadata:
  decision = DENY | ALLOW
  evaluatedRevision = authz-policy-v17
  evaluatedGeneration = 203
~~~

Nếu request đang ở generation `204`, một `ALLOW` của generation `203` **không được tái sử dụng**. Nhưng policy generation **không thay thế** phiên bản role assignment, ACL và thuộc tính tài nguyên: các yếu tố này phải được đánh giá theo dữ liệu hiện tại hoặc được đưa vào cơ chế vô hiệu hóa riêng.

Nếu PDP không thể lấy revision/generation tin cậy hoặc nạp bundle hợp lệ, các hành động nhạy cảm phải **fail closed** (từ chối hoặc tạm ngừng), thay vì tự cho phép dựa trên quyết định lỗi thời.

## 7. Rollback trong môi trường nhiều tenant và triển khai phân tán

### Rollback theo tenant hoặc theo nhóm tenant

Một hệ thống SaaS có thể triển khai `v18` thử nghiệm ở `org-a` nhưng duy trì `v17` tại `org-b`. Khi rollback:

1. Định danh rõ phạm vi tenant và revision active của phạm vi đó.
2. Kiểm tra quy tắc chung vẫn có hiệu lực (ví dụ bắt buộc đúng tenant, account không bị khóa).
3. Chuyển revision **chỉ trong phạm vi được duyệt**.
4. Xác minh policy inheritance: rule global, tenant override và resource ACL được kết hợp theo thứ tự/quy tắc xác định.
5. Kiểm tra không có tenant khác nhận nhầm quyết định từ cache chung.

Không nên dùng cache key chỉ có `userId` và `action` trong hệ thống có tenant. Cùng một người có thể là quản trị viên ở tenant này nhưng chỉ là người xem ở tenant khác.

### Rollback và thay đổi quyền đồng thời

Trong thời gian rollback, quản trị viên vẫn có thể thu hồi quyền của một người dùng hoặc thay đổi ACL tài liệu. Vì vậy:

- Không khôi phục snapshot membership/ACL cũ cùng policy nếu không có kế hoạch riêng.
- Quyết định mới phải dùng nguồn quyền hiện hành và chính sách vừa kích hoạt.
- Khi yêu cầu ghi dữ liệu nhạy cảm và thay đổi quyền xảy ra đồng thời, sử dụng ràng buộc giao dịch/kiểm tra nhất quán để phòng lỗi *time-of-check to time-of-use* (TOCTOU).
- Tác vụ bất đồng bộ, export job và WebSocket/stream cần đánh giá lại hoặc dừng khi chính sách thay đổi; quyết định ban đầu không phải giấy phép vĩnh viễn.

### Khả dụng và tính nhất quán

Rollback phục vụ khôi phục hệ thống, nhưng **mức độ nhất quán cần thiết phụ thuộc hậu quả của việc cho phép nhầm**. Có thể chấp nhận lan truyền dần với giao diện đọc metadata ít nhạy cảm; với việc đổi quyền admin hoặc xuất dữ liệu bí mật, cần cơ chế nhất quán mạnh hơn hay chặn tạm thời khi đồng bộ. Khi policy service không sẵn sàng, không chuyển lỗi kết nối thành `ALLOW`.

## 8. Các lỗi rollback thường gặp

| Sai lầm | Tác hại | Biện pháp |
| --- | --- | --- |
| “Revision cũ từng tốt nên luôn an toàn” | Khôi phục lại lỗi bảo mật vừa sửa | Chạy lại security regression, tạo hotfix thay cho rollback khi cần |
| Rollback cả role/ACL/tenant membership | Vô tình cấp lại quyền đã thu hồi | Chỉ phục hồi policy definition thuộc phạm vi thay đổi |
| Sửa đè revision cũ | Mất lịch sử, checksum và khả năng kiểm toán | Dùng artifact bất biến, active pointer hoặc revision mới |
| Thay active pointer nhưng không xác minh các PDP | Một số máy vẫn dùng policy lỗi | Theo dõi revision, barrier khi cần, chặn instance lỗi |
| Giữ cache `ALLOW` của revision trước | Quyết định sai tồn tại sau rollback | Version/generation trong cache key; invalidation |
| Rollback toàn hệ thống khi lỗi chỉ ở một tenant | Tác động ngoài phạm vi, gây thay đổi quyền ngoài ý muốn | Scope theo tenant/environment và phê duyệt |
| Bỏ qua version conflict | Ghi đè bản hotfix mới do người khác vừa triển khai | Compare-and-swap với expected revision |
| Chỉ kiểm tra happy path | Lọt truy cập chéo tenant và quyền cấp đối tượng | Test negative cases, separation of duties, MFA |
| Tự động mở toàn bộ quyền khi PDP lỗi | Hạ tầng lỗi trở thành bypass phân quyền | Fail closed cho thao tác nhạy cảm |
| Coi rollback kết thúc khi lệnh deploy thành công | Không biết policy đã thực sự được thực thi hay chưa | Synthetic checks, metrics, audit và xác nhận propagation |

## 9. Bộ kiểm thử đề xuất

Kiểm thử rollback phải kiểm tra **quyết định ở điểm thực thi**, không chỉ cấu hình trong policy registry.

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Triển khai bản có lỗi cấp quyền, rồi rollback | API không còn trả `ALLOW` trái phép sau mốc hiệu lực bảo đảm |
| Thay role của một user sau phiên bản mục tiêu | Rollback không cấp lại role đã thu hồi |
| Thay ACL hoặc owner của tài nguyên | Policy cũ vẫn tôn trọng ACL/owner mới |
| Rollback cho tenant `org-a` | Tenant `org-b` vẫn giữ đúng revision và quyền truy cập |
| Nhiều PDP/PEP và cache Redis | Không dùng lại `ALLOW` từ revision lỗi trên bất kỳ instance nào |
| Một instance mất kết nối với registry | Request nhạy cảm bị từ chối/gỡ khỏi đường phục vụ đúng chính sách |
| Có deploy mới trong lúc rollback | Compare-and-swap báo conflict, không ghi đè revision mới |
| Revision cũ không tương thích schema/engine | Rollback bị chặn; hệ thống dùng bản khắc phục tương thích |
| Rollback bản đã từng chứa lỗ hổng | Security regression fail, không kích hoạt revision nguy hiểm |
| Export job được xếp hàng trước rollback | Worker kiểm tra lại policy trước khi thực thi |
| Rollback do người không có quyền yêu cầu | Backend từ chối, ghi audit theo mức cần thiết |
| Sự kiện invalidation tới muộn hoặc bị lặp | Generation và đường đánh giá mới vẫn bảo vệ truy cập |

Theo dõi thêm các chỉ số: tỷ lệ quyết định theo revision, số instance chưa đồng bộ, thời gian propagation, tỷ lệ `ALLOW` bất thường cho thao tác nhạy cảm, số lỗi `DENY` mới, và thời gian từ **quyết định rollback** đến khi **mọi điểm thực thi đã áp dụng an toàn**.

## 10. Bài tập tình huống

Nền tảng có 30 tenant và 12 API instance. Policy `v31` chứa thay đổi RBAC + ABAC mới, nhưng vô tình cho phép role `auditor` tải tập tin bí mật ở tenant khác. `v30` không có lỗi chéo tenant nhưng thiếu quy tắc MFA mới vừa bắt buộc cho thao tác export. Nhóm trực ca đề xuất rollback thẳng về `v30` và đợi cache hết hạn sau 20 phút.

Hãy thiết kế kế hoạch xử lý:

1. Có nên chuyển ngay về `v30` không? Điều kiện nào khiến việc này nguy hiểm?
2. Làm sao chặn kịp thời chức năng export bị ảnh hưởng trong khi sửa policy?
3. Nên tạo bản hotfix với các thuộc tính an toàn nào từ `v30` và `v31`?
4. Làm sao biết cả 12 instance đã dùng policy an toàn và không tái sử dụng `ALLOW` lỗi thời?
5. Hãy liệt kê các ca kiểm thử bắt buộc cho tenant, role, MFA, cache và thao tác export bất đồng bộ.
6. Những sự kiện nào cần ghi vào audit để phục vụ phân tích sự cố?

**Gợi ý đối chiếu:** không nên đơn giản chọn `v30` vì sẽ bỏ điều kiện MFA bắt buộc. Cần chặn tạm hành động export ở server, tạo revision khắc phục giữ cô lập tenant **và** MFA, chạy regression cả `ALLOW`/`DENY`, phê duyệt phát hành, triển khai theo chính sách nhất quán phù hợp, vô hiệu kết quả cache theo generation và xác nhận tại mọi PEP/PDP. Điều tra truy cập xảy ra trong thời gian `v31` có hiệu lực vẫn là công việc riêng sau rollback.

## 11. Ghi nhớ

Rollback chính sách phân quyền là **một lần thay đổi bảo mật có kiểm soát**: cần revision bất biến, bằng chứng kiểm thử, quyết định phê duyệt, giới hạn phạm vi, phát hành an toàn, làm mới cache và kiểm tra hiệu lực tại server.

**Không khôi phục quyền đã thu hồi, không tái sử dụng `ALLOW` cũ và không tự động quay về một bản có lỗ hổng bảo mật.** Khi không có revision cũ đáp ứng yêu cầu hiện hành, hãy dùng bản hotfix hoặc tạm chặn hành động nhạy cảm cho tới khi có chính sách an toàn.
