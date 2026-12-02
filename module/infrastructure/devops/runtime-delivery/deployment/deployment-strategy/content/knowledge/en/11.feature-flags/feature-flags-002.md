# Phân biệt cờ phát hành, cờ vận hành, thử nghiệm và phân quyền

> **Chương: Cờ tính năng.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này phân biệt bốn loại feature flag theo mục đích: **release flag điều khiển thời điểm đưa chức năng ra mắt; ops flag điều khiển hành vi vận hành; experiment flag phân nhóm để đo tác động; permission flag biểu diễn quyền sử dụng tính năng**.

## 1. Feature flag là gì?

Feature flag (cờ tính năng, feature toggle) là một cơ chế cho phép ứng dụng quyết định có bật một hành vi hoặc nhánh chức năng tại thời điểm chạy hay không. Quyết định có thể dựa trên cấu hình, môi trường, user, tenant, vùng địa lý, phiên bản, tỷ lệ phân bổ hoặc điều kiện nghiệp vụ.

Ví dụ, cùng một image ứng dụng có thể:

- Giữ màn hình thanh toán mới tắt trong production dù code đã được deploy.
- Tạm tắt chức năng xuất báo cáo khi hệ thống lưu trữ gặp sự cố.
- Cho 10% người dùng vào trải nghiệm mới để đo tỷ lệ hoàn tất.
- Chỉ cho tenant có gói Enterprise dùng một tính năng nâng cao.

Feature flag tách **việc triển khai code** khỏi **việc kích hoạt hành vi**. CI/CD có thể đưa code lên môi trường trước; đội sản phẩm/vận hành bật chức năng sau khi đã kiểm tra điều kiện. Tuy nhiên, flag không thay thế deployment strategy, health check, data migration, access control hay rollback.

Một feature flag thường có:

- **Key:** định danh ổn định, ví dụ `checkout.new_flow`.
- **Type/purpose:** release, ops, experiment hoặc permission.
- **Default/fallback:** giá trị khi không lấy được cấu hình hoặc không có rule phù hợp.
- **Targeting rules:** điều kiện theo môi trường, user, tenant, region hoặc thuộc tính khác.
- **Variation/value:** kết quả có thể là boolean, string, number hoặc cấu trúc được schema kiểm soát.
- **Owner:** nhóm/người chịu trách nhiệm.
- **Lifecycle metadata:** ngày tạo, ngày review/expiry, trạng thái và kế hoạch xóa.
- **Audit history:** ai thay đổi, lúc nào, giá trị trước/sau và lý do.

Không phải flag nào cũng nên là boolean. Experiment có thể có các biến thể A/B/C; permission có thể cần entitlement; ops flag có thể điều khiển ngưỡng hoặc chế độ suy giảm. Hãy dùng kiểu dữ liệu rõ ràng và schema được kiểm tra thay vì nhồi nhiều ý nghĩa vào một chuỗi tùy ý.

## 2. Bốn loại flag có mục tiêu khác nhau

| Loại flag | Câu hỏi chính | Ví dụ | Vòng đời thường gặp |
| --- | --- | --- | --- |
| **Release flag** | Khi nào và cho ai chức năng mới được phát hành? | Bật luồng checkout mới cho 5% rồi tăng dần | Tạm thời; thường xóa sau khi phát hành hoàn tất |
| **Ops flag** | Khi nào cần thay đổi hành vi để bảo vệ độ ổn định? | Tắt xuất PDF khi dịch vụ render quá tải | Có thể tạm thời hoặc dài hạn; cần owner/on-call và kiểm thử |
| **Experiment flag** | Biến thể nào được phân cho nhóm thử nghiệm để đo tác động? | A/B hai cách trình bày nút đăng ký | Có thời hạn theo experiment; cần phân nhóm và phân tích |
| **Permission flag** | Ai/tenant nào được phép sử dụng năng lực này? | Tenant có entitlement `advanced_analytics` | Có thể lâu dài; cần đồng bộ với hệ thống quyền và hợp đồng |

Tên gọi giữa các nền tảng có thể khác nhau. Một số hệ thống gọi permission flag là entitlement hoặc feature access; một số gộp release và experiment vào nhóm rollout. Điều quan trọng là phân loại theo mục đích, rủi ro và trách nhiệm vận hành.

## 3. Release flag — kiểm soát thời điểm phát hành chức năng

Release flag cho phép deploy code mới nhưng chưa bật hành vi mới cho toàn bộ người dùng. Nhóm có thể bật nội bộ, cho một số tenant thử, sau đó mở rộng theo tỷ lệ hoặc cohort.

### 3.1. Khi nào dùng?

- Tách merge/deploy khỏi thời điểm launch sản phẩm.
- Giảm blast radius bằng cách bật cho nhóm nhỏ.
- Kết hợp với Canary để kiểm tra metric và nghiệp vụ.
- Chuẩn bị chức năng trước ngày ra mắt.
- Tắt nhanh chức năng mới nếu phát hiện lỗi, trong khi giữ phần ứng dụng còn lại hoạt động.

### 3.2. Ví dụ

```typescript
if (flags.isEnabled("checkout.new_flow", {
  userId: user.id,
  tenantId: user.tenantId,
  environment: "production"
})) {
  return renderNewCheckout();
}

return renderLegacyCheckout();
```

Ví dụ chỉ minh họa cách rẽ nhánh. Trong ứng dụng thực tế, SDK phải được khởi tạo có fallback rõ, context được lấy từ danh tính đã xác thực, và cả hai nhánh cần được kiểm thử.

### 3.3. Điều cần chú ý

- Hai nhánh phải cùng tồn tại an toàn trong thời gian rollout.
- Database schema/API/event phải tương thích với cả nhánh mới và cũ.
- Flag tắt không có nghĩa code mới chưa được deploy hoặc chưa thể bị gọi qua endpoint khác.
- Cần xác định ai có quyền bật flag ở production và ai chịu trách nhiệm rollback.
- Khi launch hoàn tất, xóa nhánh cũ và flag để tránh giữ hai đường code mãi mãi.

Release flag là cơ chế điều khiển hành vi ứng dụng. Canary traffic routing là cơ chế định tuyến request tới các phiên bản khác nhau. Có thể kết hợp hai cơ chế, nhưng chúng không đồng nghĩa: một request có thể đến cùng một image mới nhưng flag vẫn tắt; hoặc request được route tới Canary nhưng flag nội bộ chưa bật.

## 4. Ops flag — bảo vệ hệ thống khi vận hành

Ops flag (operational toggle) cho phép đội vận hành thay đổi hành vi của hệ thống khi tải, dependency hoặc sự cố vượt giới hạn. Mục tiêu chính là duy trì dịch vụ ở mức chấp nhận được.

Ví dụ:

- Tắt tạo thumbnail kích thước lớn khi CPU image processing quá tải.
- Chuyển báo cáo sang chế độ chỉ đọc khi database đang phục hồi.
- Giảm số worker xử lý tác vụ nền để bảo vệ database.
- Tạm tắt gợi ý sản phẩm nếu dịch vụ recommendation không đáp ứng.
- Bật chế độ degraded response để API cốt lõi tiếp tục hoạt động khi dịch vụ phụ trợ lỗi.

### 4.1. Ops flag nên có hành vi an toàn rõ ràng

| Thuộc tính | Câu hỏi cần xác định |
| --- | --- |
| Trigger | Ai hoặc metric nào kích hoạt flag? |
| Scope | Ảnh hưởng endpoint, tenant, region hay toàn hệ thống? |
| Default | Khi flag service mất kết nối, ứng dụng chọn hành vi nào? |
| Duration | Flag được giữ bao lâu và ai phải xem xét tắt? |
| Recovery | Điều kiện nào cho phép bật lại chức năng? |
| Observability | Metric nào xác nhận chế độ degraded đang có tác dụng? |
| Authority | On-call, SRE hay hệ thống tự động có quyền thay đổi? |

Ops flag thường cần thao tác nhanh và có thể cần quyền on-call riêng. Tuy nhiên, không nên để một cờ tùy ý tắt kiểm tra bảo mật, audit hoặc các invariant dữ liệu. Ops flag phải có phạm vi giới hạn, log thay đổi và quy trình khôi phục.

### 4.2. Ví dụ circuit breaker/degraded mode

```typescript
const recommendationsEnabled =
  flags.isEnabled("ops.recommendations.enabled", {
    environment: "production"
  });

if (!recommendationsEnabled) {
  return {
    items: popularItems,
    recommendationMode: "degraded"
  };
}

return recommendationService.getFor(user.id);
```

Đây là ví dụ về tắt một chức năng phụ trợ để giữ luồng chính. Với dependency quan trọng, nên dùng circuit breaker, timeout, bulkhead và retry policy phù hợp; một ops flag thủ công không thay thế các cơ chế phục hồi tự động.

### 4.3. Ops flag không phải nút chữa mọi sự cố

Nếu flag tắt không được truyền tới tất cả instance, một số Pod vẫn có thể chạy chức năng cũ. Nếu cache cấu hình lâu, thời gian phản ứng có thể chậm. Nếu nhánh tắt làm ứng dụng mất dữ liệu cần thiết, sự cố có thể nặng hơn. Hãy diễn tập flag trong tình huống mất kết nối tới flag provider, restart Pod và rollout.

## 5. Experiment flag — phân nhóm để đo tác động

Experiment flag (cờ thử nghiệm) gán người dùng hoặc đơn vị phân tích vào các biến thể để đo ảnh hưởng của một thay đổi. Ví dụ:

- A: nút đăng ký ở vị trí hiện tại.
- B: nút đăng ký ở vị trí mới.
- C: cùng giao diện B nhưng thay đổi nội dung hướng dẫn.

Mục tiêu không chỉ là “bật cho một số người”, mà là tạo một phép so sánh có thiết kế: giả thuyết, đơn vị randomization, metric chính, guardrail, thời gian chạy và quy tắc kết luận.

### 5.1. Các thành phần cần có

1. **Hypothesis:** thay đổi dự kiến ảnh hưởng chỉ số nào và theo hướng nào.
2. **Randomization unit:** user, tenant, session hoặc account; chọn theo đơn vị chịu tác động.
3. **Variants:** control và treatment, có định nghĩa rõ.
4. **Assignment:** phân nhóm ổn định để cùng một đơn vị không nhảy variant.
5. **Primary metric:** chỉ số chính dùng đánh giá giả thuyết.
6. **Guardrails:** lỗi, latency, refund, churn hoặc chỉ số bảo vệ.
7. **Sample size/duration:** đủ dữ liệu và bao phủ chu kỳ sử dụng phù hợp.
8. **Analysis plan:** cách xử lý outlier, multiple testing, missing data và segment.

### 5.2. Ví dụ phân nhóm

```text
Experiment: signup_button_copy
Randomization unit: authenticated user

Control (A): 50% -> "Đăng ký"
Treatment (B): 50% -> "Bắt đầu miễn phí"

Primary metric:
  signup_completed / eligible_users

Guardrails:
  signup_error_rate
  p95_latency
  account_duplicate_rate
```

Không nên kết luận B tốt hơn chỉ vì tỷ lệ click cao hơn. Nếu metric mục tiêu là hoàn tất đăng ký, cần đo từ đầu đến cuối. Cũng phải kiểm tra guardrail để tránh tăng conversion nhưng đồng thời tăng tài khoản lỗi hoặc gian lận.

### 5.3. Experiment flag khác release flag

Release flag thường trả lời “có nên bật chức năng mới cho nhóm này không?” và có thể được mở rộng cho tất cả khi launch thành công.

Experiment flag trả lời “biến thể nào tạo ra kết quả tốt hơn?” và cần giữ assignment, control/treatment, metric, phân tích và quy tắc dừng. Kết thúc thí nghiệm không tự động có nghĩa variant thắng; kết quả có thể inconclusive hoặc gây hại guardrail.

Không thay đổi assignment giữa experiment chỉ để tăng tỷ lệ một variant. Nếu cần thay đổi phân bổ, ghi rõ protocol change và đánh giá ảnh hưởng đến tính hợp lệ thống kê.

## 6. Permission flag — quyền sử dụng tính năng

Permission flag (feature permission/entitlement) xác định một user hoặc tenant có quyền dùng một năng lực sản phẩm hay không.

Ví dụ:

- Tenant có gói Enterprise được sử dụng analytics nâng cao.
- Tài khoản đã mua add-on được phép export dữ liệu.
- Một tổ chức được cấp quyền dùng API tích hợp riêng.
- Người dùng có vai trò phù hợp được truy cập chức năng quản trị.

Permission flag thường gắn với subscription, entitlement, role hoặc policy. Nó có thể tồn tại lâu hơn release flag và cần đồng bộ với hệ thống billing, identity hoặc authorization.

### 6.1. Permission flag không thay thế authorization

Đây là ranh giới bảo mật quan trọng:

- Feature permission cho biết năng lực có được cấp cho tenant/user hay không.
- Authentication xác định danh tính.
- Authorization quyết định danh tính đó có được phép thực hiện hành động cụ thể trên tài nguyên cụ thể hay không.

Một flag như `tenant.has_advanced_analytics = true` không đủ để cho phép bất kỳ user nào trong tenant đọc mọi báo cáo. Server vẫn phải kiểm tra role, scope, ownership, resource-level policy và các quy tắc truy cập.

Không dựa vào flag ở frontend để bảo vệ API. UI có thể ẩn nút, nhưng endpoint server vẫn phải thực hiện authorization ở mỗi request. Client có thể sửa JavaScript, cookie hoặc request body.

### 6.2. Ví dụ kiểm tra entitlement và quyền

```typescript
async function exportReport(request, principal) {
  const tenantHasExport =
    await entitlements.has(principal.tenantId, "report_export");

  if (!tenantHasExport) {
    throw new ForbiddenError("Feature not included in plan");
  }

  const allowed = await authorization.can(
    principal,
    "report:export",
    request.reportId
  );

  if (!allowed) {
    throw new ForbiddenError("Not allowed to export this report");
  }

  return reportService.export(request.reportId);
}
```

Ở đây entitlement kiểm tra tenant được cấp tính năng; authorization kiểm tra người dùng hiện tại có quyền export report cụ thể hay không. Hai kiểm tra cùng cần thiết.

### 6.3. Quy tắc khi entitlement không truy cập được

Với quyền sử dụng tính năng, cần chọn chính sách rõ:

- Nếu không xác minh được entitlement, mặc định từ chối thao tác nhạy cảm (fail closed) hoặc dùng bản cache còn hiệu lực theo policy.
- Không dùng cache vô thời hạn cho quyền có thể bị thu hồi.
- Có version, timestamp và TTL cho entitlement snapshot.
- Ghi audit khi cấp, thu hồi hoặc thay đổi gói.
- Phân biệt lỗi provider với trường hợp user thực sự không có quyền.

Đối với authorization bảo vệ dữ liệu nhạy cảm, không được fail open chỉ vì flag service lỗi. Có thể cần cache ngắn có kiểm soát hoặc policy engine cục bộ, nhưng quyết định phải dựa trên mô hình đe dọa và quy định của hệ thống.

## 7. Bảng so sánh sâu bốn loại flag

| Tiêu chí | Release | Ops | Experiment | Permission |
| --- | --- | --- | --- | --- |
| Mục tiêu | Kiểm soát launch | Bảo vệ vận hành | Đo tác động biến thể | Cấp quyền dùng năng lực |
| Đơn vị targeting | User, tenant, region, % | Môi trường, service, endpoint, scope sự cố | User/tenant/session theo randomization | User, tenant, plan, role/entitlement |
| Người sở hữu | Product + Engineering | SRE/On-call/Service owner | Product/Experiment owner + Data | Product/Commercial + Security/Identity |
| Thời gian sống | Thường ngắn | Tùy tình huống; cần review | Theo thời hạn experiment | Thường dài hạn, gắn vòng đời gói/quyền |
| Giá trị điển hình | Boolean/variant | Boolean hoặc ngưỡng/chế độ | Variant A/B/C | Entitlement/policy |
| Rủi ro chính | Hai nhánh code tồn tại lâu, launch sai nhóm | Tắt nhầm chức năng, degraded mode gây lỗi phụ | Bias, sample sai, kết luận sai | Lộ dữ liệu hoặc cấp quyền vượt phạm vi |
| Cần audit? | Có | Có, đặc biệt thay đổi khẩn cấp | Có, gồm assignment và protocol | Bắt buộc theo chính sách quyền |
| Khi kết thúc | Xóa flag và code path cũ | Tắt, giữ nếu là control vận hành có owner | Chốt kết quả, archive và dọn | Thu hồi theo entitlement lifecycle |

Một flag có thể mang nhiều đặc tính. Ví dụ, release flag có thể dùng để experiment; ops flag có thể có targeting theo region. Tuy nhiên, nên có một mục đích chính và metadata thể hiện trách nhiệm. Tránh tái sử dụng cùng một key cho launch, emergency kill switch và quyền truy cập vì quy tắc default, owner và audit của chúng khác nhau.

## 8. Chọn default và hành vi khi flag provider lỗi

Ứng dụng có thể đánh giá flag từ SDK local cache, remote provider, file cấu hình hoặc service nội bộ. Khi provider không kết nối được, phải xác định hành vi cho từng loại:

| Loại flag | Fallback thường cân nhắc | Lý do |
| --- | --- | --- |
| Release | Giữ nhánh ổn định/tắt tính năng mới | Tránh vô tình phát hành chức năng chưa được phê duyệt |
| Ops | Chọn chế độ an toàn đã định nghĩa cho từng chức năng | Một số ops flag bật là bảo vệ, một số flag tắt mới là bảo vệ; không có default chung |
| Experiment | Giữ assignment đã lưu hoặc dùng control | Tránh user đổi variant và làm sai dữ liệu đo |
| Permission | Dùng entitlement cache còn hiệu lực theo policy hoặc từ chối | Tránh cấp quyền chỉ vì không kiểm tra được |

Không áp dụng quy tắc “mọi flag đều false khi lỗi”. Với ops flag `payments.read_only_mode`, false có thể cho phép ghi trong lúc provider lỗi; true có thể an toàn hơn. Default phải được định nghĩa theo ý nghĩa từng flag và kiểm thử trong tình huống outage.

### 8.1. Cache và cập nhật cấu hình

Nếu SDK cache flag:

- Xác định TTL và thời gian tối đa cấu hình cũ có thể còn hiệu lực.
- Xử lý event cập nhật bị mất hoặc đến sai thứ tự.
- Có cách refresh/reconcile sau khi kết nối trở lại.
- Ghi nhận version/config revision được mỗi instance dùng.
- Tránh mỗi request gọi remote provider đồng bộ nếu gây tăng latency hoặc tạo điểm lỗi mới.

Với kill switch cần phản ứng nhanh, phải đo end-to-end propagation từ lúc bật tới khi mọi instance áp dụng. Không chỉ dựa vào việc dashboard hiển thị trạng thái mới.

### 8.2. Thay đổi flag phải có kiểm soát

Một thay đổi production nên ghi:

- Flag key và environment.
- Giá trị trước/sau, targeting rule và phạm vi ảnh hưởng.
- Người hoặc automation thực hiện.
- Lý do/ticket/incident.
- Thời gian áp dụng và thời hạn review.
- Kết quả quan sát sau thay đổi.

Quyền thay đổi release, ops, experiment và permission flag có thể khác nhau. Đặc biệt, permission flag không được phép cấp quyền rộng chỉ qua một dashboard mà thiếu phê duyệt/authorization phù hợp.

## 9. Quản lý vòng đời và technical debt của flag

Flag tạm thời nếu không được dọn sẽ làm tăng số nhánh code và số tổ hợp cần kiểm thử. Với (n) flag boolean độc lập, số tổ hợp lý thuyết là (2^n). Mười flag có thể tạo 1.024 tổ hợp; thực tế có thể giảm bằng ràng buộc nhưng độ phức tạp vẫn tăng nhanh.

### 9.1. Vòng đời release flag

1. Tạo flag có owner, purpose, default và ngày review.
2. Deploy code chứa cả nhánh mới và cũ.
3. Kiểm thử hai nhánh và tương thích dữ liệu.
4. Bật nội bộ, sau đó rollout theo cohort/traffic.
5. Theo dõi guardrail và rollback nếu cần.
6. Khi launch hoàn tất, chuyển mặc định sang nhánh mới.
7. Xóa flag, code path cũ, test và cấu hình không còn dùng.

### 9.2. Vòng đời ops flag

Ops flag có thể là control lâu dài, ví dụ giới hạn tính năng phụ trợ. Nếu giữ lâu, cần tài liệu về trigger, owner, default, runbook, metric và diễn tập. Nếu là flag tạm thời để xử lý một incident, cần ticket và thời hạn dọn sau incident.

### 9.3. Vòng đời experiment flag

Kết thúc experiment cần:

- Chốt metric và kết luận: thắng, thua hoặc inconclusive.
- Ghi variant được chọn và lý do.
- Chuyển code sang hành vi cuối cùng.
- Archive assignment/result theo retention.
- Xóa flag và nhánh variant không dùng.

Không để experiment hết hạn nhưng vẫn âm thầm phân nhóm người dùng.

### 9.4. Vòng đời permission flag

Permission/entitlement thường không xóa theo ngày launch. Cần quản lý theo vòng đời gói, hợp đồng, user lifecycle và chính sách thu hồi. Khi tenant hủy gói, entitlement phải được cập nhật và cache phải hết hiệu lực trong thời gian cam kết.

## 10. Kiểm thử các loại flag

### 10.1. Test theo loại

| Loại | Ca kiểm thử cần có |
| --- | --- |
| Release | Flag off/on, targeting đúng nhóm, fallback, hai nhánh code, migration compatibility |
| Ops | Kích hoạt khi dependency lỗi, propagation, restart, provider outage, recovery |
| Experiment | Assignment ổn định, sample ratio, không đổi variant giữa phiên, event/metric đúng |
| Permission | Không có entitlement, có entitlement, role thiếu, tenant khác, thu hồi quyền, provider lỗi |

### 10.2. Test tổ hợp có chủ đích

Không cần kiểm thử mọi tổ hợp nếu số flag lớn, nhưng phải xác định các tổ hợp quan trọng:

- Release flag on trong khi ops flag đang degraded.
- Permission flag on nhưng user không có role phù hợp.
- Experiment treatment kết hợp với release flag off.
- Provider mất kết nối trong khi ops kill switch vừa được thay đổi.
- Một Pod dùng config revision cũ trong lúc Pod khác đã nhận revision mới.
- Rollback code nhưng flag state vẫn giữ giá trị của release mới.

Flag state có thể thay đổi độc lập với image. Khi rollback image, cần quyết định flag nào giữ nguyên, flag nào phải đảo lại và ai chịu trách nhiệm. Đừng giả định rollback deployment tự rollback remote flag configuration.

### 10.3. Kiểm tra targeting và quyền riêng tư

- Không dùng dữ liệu nhạy cảm làm targeting attribute nếu không có cơ sở hợp lệ.
- Chuẩn hóa giá trị tenant/region/plan để tránh rule không khớp.
- Không tin context do client tự khai báo.
- Kiểm tra user không thể tự sửa header/cookie để bật flag hoặc đổi permission.
- Giới hạn log để không ghi PII/token.

## 11. Ví dụ cấu hình flag có metadata

Một cấu trúc nội bộ có thể lưu metadata như sau:

```yaml
flags:
  checkout.new_flow:
    type: release
    owner: checkout-team
    default: false
    targeting:
      environment: production
      rolloutPercent: 10
    expiresAt: "2026-12-15"
    fallback: false

  ops.recommendations.enabled:
    type: ops
    owner: recommendation-oncall
    default: true
    fallback: false
    runbook: "runbooks/recommendations-degraded-mode"
    reviewInterval: "30d"

  signup.copy_experiment:
    type: experiment
    owner: growth-team
    assignmentUnit: user
    variants:
      control: 50
      treatment: 50
    primaryMetric: signup_completed_rate
    guardrails:
      - signup_error_rate
      - p95_latency
    endsAt: "2026-12-10"

  analytics.advanced:
    type: permission
    owner: entitlements-team
    source: subscription-entitlements
    default: deny
    cacheTtlSeconds: 60
    auditChanges: true
```

Đây là schema minh họa, không phải định dạng chuẩn của mọi flag provider. Trong production, cần schema validation, quyền thay đổi theo loại, audit và cơ chế rollout config. Trường `default`/`fallback` phải được diễn giải nhất quán bởi SDK; permission `default: deny` không thay thế authorization trên từng tài nguyên.

## 12. Feature flag và chiến lược deployment phối hợp ra sao?

| Chiến lược deployment | Vai trò của flag | Ví dụ phối hợp |
| --- | --- | --- |
| Recreate | Có thể giữ chức năng mới tắt trong lúc bảo trì và bật sau khi smoke test | Deploy image mới trong cửa sổ bảo trì, xác minh rồi bật release flag |
| Rolling Update | Cho phép code mới đã nằm trên một số Pod nhưng chưa mở hành vi mới | Kiểm tra tương thích trước, rollout Pod, bật flag theo môi trường/cohort |
| Blue-Green | Cho phép kiểm thử Green với feature mới tắt trước cutover | Deploy Green, kiểm tra, chuyển routing, bật flag theo release gate |
| Canary | Có thể bật tính năng mới cho cohort Canary hoặc kết hợp routing theo version | Route một phần traffic tới Canary và chỉ bật feature flag cho cohort tương ứng |
| Traffic mirroring | Shadow có thể chạy code mới ở chế độ read-only để so sánh | Mirror request, tắt side effect bằng ops/release flag và quyền DB |

Lưu ý: flag và router là hai lớp điều khiển khác nhau. Nếu request được route vào Canary nhưng flag release tắt, code mới có thể vẫn chạy nhánh cũ. Nếu router đưa request về Stable nhưng user vẫn có permission flag, Stable phải có khả năng xử lý hoặc trả lỗi rõ ràng. Cần quản lý compatibility giữa routing, flag state và schema.

## 13. Bài thực hành: phân loại và quản lý bốn flag

### Bối cảnh

Một nền tảng SaaS chuẩn bị triển khai:

1. Luồng thanh toán mới được bật dần cho 5% user.
2. Chức năng xuất báo cáo nặng có thể tắt khi database quá tải.
3. Hai nội dung nút đăng ký cần thử nghiệm A/B trong hai tuần.
4. Tính năng phân tích nâng cao chỉ dành cho tenant có gói Enterprise.

### Nhiệm vụ

1. Phân loại từng flag theo release, ops, experiment và permission.
2. Xác định owner, default, fallback và thời hạn review.
3. Chọn targeting unit phù hợp: user, tenant hay environment.
4. Định nghĩa metric/guardrail cho từng flag.
5. Xác định hành vi khi flag provider mất kết nối.
6. Giải thích vì sao permission flag ở frontend không đủ bảo vệ API.
7. Lập kế hoạch xóa release/experiment flag sau khi kết thúc.

### Gợi ý lời giải

| Tính năng | Loại | Owner gợi ý | Fallback/điều kiện |
| --- | --- | --- | --- |
| Thanh toán mới 5% | Release | Checkout team | Tắt nhánh mới; rollout theo cohort, có metric thanh toán |
| Tắt export khi DB quá tải | Ops | SRE/Reporting on-call | Chế độ degraded/read-only đã thử nghiệm |
| A/B nội dung nút | Experiment | Growth + Data | Giữ assignment ổn định, control khi không xác định được variant |
| Analytics Enterprise | Permission | Entitlements + Security | Không xác minh được entitlement thì từ chối hoặc dùng cache còn hiệu lực theo policy; server vẫn kiểm tra authorization |

Với thanh toán, cần tương thích dữ liệu và idempotency trước khi mở rộng. Với export, ops flag phải giảm tải thật và không làm mất yêu cầu đã được xác nhận. Với A/B, randomization unit nên là user hoặc tenant tùy workflow; không đổi variant giữa phiên. Với Analytics, kiểm tra entitlement và authorization tách biệt.

## 14. Checklist trước khi tạo hoặc thay đổi flag

### Thiết kế

- [ ] Mục đích chính được phân loại: release, ops, experiment hay permission.
- [ ] Có owner và người phê duyệt.
- [ ] Key, type, data type, default và fallback rõ ràng.
- [ ] Targeting unit và context có nguồn đáng tin cậy.
- [ ] Có ngày review/expiry nếu flag tạm thời.

### Vận hành và an toàn

- [ ] Biết propagation/cache TTL tới từng instance.
- [ ] Đã thử provider outage và restart.
- [ ] Có audit trail và quyền thay đổi phù hợp.
- [ ] Ops flag có runbook, trigger và recovery condition.
- [ ] Permission flag được kiểm tra ở server; authorization vẫn thực hiện theo tài nguyên/hành động.
- [ ] Không dùng flag thay thế security policy hoặc data invariant.

### Đo lường và bảo trì

- [ ] Release flag có metric/guardrail và rollback path.
- [ ] Experiment có hypothesis, assignment unit, primary metric và duration.
- [ ] Có test cho hai nhánh và các tổ hợp quan trọng.
- [ ] Có kế hoạch xóa flag/nhánh code hoặc review định kỳ.
- [ ] Flag state được quản lý riêng với image deployment và được ghi revision.

## Ghi nhớ

Hãy chọn loại flag theo câu hỏi mà nó giải quyết: **release** kiểm soát thời điểm launch, **ops** bảo vệ hệ thống khi vận hành, **experiment** phân nhóm để đo tác động, còn **permission** xác định entitlement sử dụng tính năng. Mỗi loại có owner, vòng đời, fallback và yêu cầu audit khác nhau.

Đặc biệt, permission flag không thay thế authentication/authorization; ops flag không thay thế circuit breaker; experiment flag không thay thế thiết kế thống kê; release flag không thay thế deployment và data compatibility. Khi quản lý đúng mục đích và dọn flag đúng hạn, feature flag giúp triển khai linh hoạt mà không tạo một mạng lưới nhánh code và quyền truy cập khó kiểm soát.
