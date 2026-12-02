# Thiết kế nhóm đối tượng và tính nhất quán khi bật tính năng

> **Chương:** Cờ tính năng  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** thiết kế targeting theo người dùng, tài khoản và tenant; phân nhóm ổn định khi bật tính năng theo tỷ lệ; giữ nhất quán giữa request, session và nhiều service; kiểm soát cache, phiên bản cấu hình, độ trễ lan truyền và rollback trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt feature flag, rollout percentage, cohort, segment và quyền truy cập.
2. Chọn đơn vị phân nhóm phù hợp: user, account, tenant, organization, session hoặc request.
3. Thiết kế cách phân nhóm xác định (deterministic assignment) để cùng một đối tượng nhận cùng biến thể trong suốt đợt phát hành.
4. Giải thích cách xử lý khi nhiều service, worker và client cùng đánh giá một flag.
5. Quản lý cache, phiên bản cấu hình, độ trễ lan truyền và quyết định fallback khi flag provider tạm thời không truy cập được.
6. Triển khai targeting theo từng giai đoạn, quan sát metric theo cohort và tắt tính năng an toàn khi có sự cố.

## 2. Feature flag và bài toán “ai được bật tính năng?”

**Feature flag** là điều kiện điều khiển hành vi trong ứng dụng. Cùng một binary có thể chứa cả logic cũ và logic mới; flag quyết định nhánh nào được thực thi trong một ngữ cảnh cụ thể.

Ví dụ, flag **new-checkout-flow** có thể được bật cho nhân viên nội bộ, sau đó cho 5% tài khoản, rồi 25%, 50% và cuối cùng cho toàn bộ đối tượng đủ điều kiện. Trong suốt quá trình, các request còn lại tiếp tục dùng luồng checkout cũ.

Để làm điều đó chính xác, hệ thống cần trả lời:

- Đối tượng nào đang được đánh giá: user, account, tenant hay session?
- Những thuộc tính nào được dùng để đưa đối tượng vào segment?
- Tỷ lệ phần trăm được tính trên tập đối tượng nào?
- Một đối tượng có giữ nguyên nhóm khi đăng nhập lại hoặc gọi service khác không?
- Các service có cùng nhận một kết quả flag không?
- Khi cấu hình thay đổi hoặc flag provider tạm gián đoạn, ứng dụng xử lý thế nào?

Nếu chỉ viết điều kiện bật/tắt ở từng nơi mà không xác định ngữ cảnh và quy tắc phân nhóm, các service có thể cho cùng một người dùng trải nghiệm khác nhau. Một request tạo đơn có thể dùng logic mới, trong khi request tiếp theo đọc trạng thái đơn lại dùng logic cũ.

**Mục tiêu của targeting tốt** là lựa chọn đúng đối tượng, giữ phân nhóm ổn định, lan truyền quyết định nhất quán và giải thích được vì sao một đối tượng được bật hoặc chưa được bật.

## 3. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Feature flag | Điều kiện bật/tắt một nhánh hành vi | new-checkout-flow |
| Targeting rule | Quy tắc xác định đối tượng được bật | Tenant thuộc nhóm pilot và ở khu vực hỗ trợ |
| Segment | Tập đối tượng có chung thuộc tính | Nhân viên nội bộ, khách hàng enterprise |
| Cohort | Nhóm được phân vào cùng biến thể trong một thử nghiệm/rollout | 5% account thuộc variant B |
| Percentage rollout | Cách chọn một tỷ lệ đối tượng từ tập đủ điều kiện | 10% user đã xác thực |
| Variant | Giá trị hoặc nhánh được gán cho đối tượng | control, new_flow |
| Evaluation context | Các thuộc tính dùng khi đánh giá flag | user ID, tenant ID, plan, region |
| Assignment | Kết quả phân nhóm cụ thể của một đối tượng | User 123 luôn vào new_flow |
| Authorization | Quyết định đối tượng có được phép thực hiện hành động không | User có quyền hoàn tiền đơn hàng |

Feature flag không phải hệ thống phân quyền. Không dùng flag làm hàng rào bảo mật cho API hoặc dữ liệu. Server vẫn phải kiểm tra authorization độc lập, kể cả khi flag đang bật cho user đó.

## 4. Chọn đơn vị phân nhóm phù hợp

Đơn vị phân nhóm quyết định tính nhất quán của trải nghiệm và phạm vi ảnh hưởng nếu có lỗi.

### 4.1. User-based targeting

Phân nhóm theo user phù hợp khi tính năng mang tính cá nhân:

- Giao diện hoặc trải nghiệm cá nhân.
- Tùy chọn hiển thị và thao tác riêng.
- Thử nghiệm hành vi người dùng.
- Tính năng chỉ dành cho một nhóm tài khoản người dùng.

Ưu điểm là dễ phân phối cohort và đo adoption theo user. Rủi ro xuất hiện khi một user dùng nhiều thiết bị, nhiều session hoặc thuộc nhiều tenant; cần xác định user ID chuẩn và cách xử lý context khi chuyển tổ chức.

### 4.2. Account/tenant-based targeting

Với SaaS đa tenant, tính năng thường nên được bật ở cấp tenant hoặc account nếu các thành viên cần cùng hành vi:

- Một tổ chức cùng dùng quy trình phê duyệt mới.
- Một tenant được bật schema hoặc integration mới.
- Một khách hàng pilot cần được hỗ trợ và rollback đồng bộ.
- Tính năng ảnh hưởng dữ liệu hoặc workflow dùng chung trong tenant.

Nếu bật theo user trong cùng tenant, hai thành viên có thể nhìn thấy trạng thái khác nhau của một hồ sơ hoặc cùng chỉnh sửa một quy trình bằng hai phiên bản logic. Điều này chỉ an toàn khi ứng dụng được thiết kế hỗ trợ mixed cohort.

### 4.3. Session-based targeting

Phân nhóm theo session có thể hữu ích cho trải nghiệm tạm thời hoặc thử nghiệm giao diện. Tuy nhiên, cùng user có thể nhận hai variant ở hai thiết bị hoặc sau khi session hết hạn. Nếu thao tác nghiệp vụ kéo dài qua nhiều session, session assignment không đủ để giữ nhất quán.

### 4.4. Request-based targeting

Phân nhóm theo request thường không phù hợp với tính năng cần trải nghiệm ổn định. Mỗi request có thể rơi vào variant khác nhau, khiến một workflow đổi hành vi giữa chừng. Request-based decision chỉ nên dùng khi logic stateless, kết quả không cần giữ lâu và sự thay đổi giữa request không gây ảnh hưởng.

### Bảng chọn đơn vị phân nhóm

| Loại tính năng | Đơn vị nên cân nhắc | Lý do |
|---|---|---|
| Thử nghiệm bố cục trang cá nhân | User | Người dùng cần thấy cùng giao diện qua các lần truy cập |
| Quy trình phê duyệt của doanh nghiệp | Tenant/account | Thành viên trong tổ chức cần cùng quy tắc |
| Tính năng tính phí hợp đồng | Account/tenant | Tránh cùng hợp đồng bị xử lý theo hai chính sách |
| Thử nghiệm landing page ngắn hạn | Session hoặc user | Có thể giới hạn trong một phiên/trải nghiệm |
| API stateless, không có workflow kéo dài | Request hoặc user | Chỉ dùng nếu không tạo inconsistency giữa các lần gọi |
| Migration dữ liệu theo khách hàng | Tenant/account | Có thể bật, theo dõi và rollback theo từng khách hàng |

Không có đơn vị đúng cho mọi flag. Hãy chọn đơn vị nhỏ nhất vẫn giữ được invariant nghiệp vụ và tính nhất quán mà tính năng yêu cầu.

## 5. Thiết kế cohort ổn định bằng deterministic assignment

Nếu mỗi lần request lại chọn ngẫu nhiên 10% đối tượng, một user có thể lúc được bật, lúc bị tắt. Điều này gây khó hiểu và làm sai lệch kết quả thử nghiệm.

**Deterministic assignment** dùng một khóa ổn định và thuật toán xác định để cùng một đối tượng luôn nhận cùng bucket trong một đợt rollout.

### 5.1. Nguyên tắc phân nhóm

Một mô hình đơn giản:

```text
assignment_key = flag_key + ":" + stable_subject_id + ":" + rollout_salt
bucket = hash(assignment_key) mapped to [0, 9999]

enabled = bucket < rollout_percentage × 100
```

Ví dụ rollout 10%:

- Bucket có 10.000 giá trị từ 0 đến 9.999.
- Các đối tượng có bucket 0–999 được gán vào nhóm bật.
- Cùng flag key, stable subject ID và rollout salt sẽ cho cùng kết quả.
- Khi tăng tỷ lệ từ 10% lên 20%, nhóm cũ vẫn nằm trong tập được bật nếu cách mapping và salt không đổi.

Không dùng hàm hash không ổn định giữa runtime hoặc ngôn ngữ nếu các service tự tính assignment độc lập. Chọn thuật toán và chuẩn hóa input giống nhau, hoặc dùng một flag SDK/provider chung.

### 5.2. Ví dụ pseudocode

```javascript
function assignBucket(flagKey, subjectId, salt) {
  const input = flagKey + ":" + subjectId + ":" + salt;
  const digest = stableHash(input);
  return digest % 10000;
}

function isInRollout(flagKey, subjectId, salt, percentage) {
  const bucket = assignBucket(flagKey, subjectId, salt);
  const threshold = Math.floor(percentage * 100);
  return bucket < threshold;
}
```

stableHash ở đây là hàm hash xác định được chọn và chuẩn hóa cho mọi service; pseudocode không chỉ định thuật toán mật mã cụ thể. Với hệ thống phân tán, không tự viết nhiều phiên bản hash khác nhau rồi giả định kết quả giống nhau. Nếu cần chống người dùng cố tình chọn ID để vào cohort, dùng hash có secret salt/HMAC do server quản lý.

### 5.3. Salt và tính ổn định qua các lần release

Salt xác định ranh giới cohort. Nếu thay salt trong lúc rollout, nhiều đối tượng có thể đổi bucket dù tỷ lệ phần trăm không đổi. Vì vậy:

- Giữ salt ổn định trong vòng đời rollout/experiment.
- Version hóa assignment khi chủ động muốn phân nhóm lại.
- Lưu assignment hoặc cấu hình phiên bản nếu cần tái hiện chính xác quyết định lịch sử.
- Không dùng salt chứa dữ liệu cá nhân hoặc secret được ghi vào log.
- Không thay đổi thứ tự chuẩn hóa ID giữa các service.

Nếu mục tiêu là tăng từ 5% lên 10% mà giữ nguyên nhóm 5% ban đầu, dùng cùng thuật toán, khóa và salt; chỉ thay threshold. Nếu muốn tạo experiment cohort mới, tạo experiment ID/salt mới và ghi rõ đó là lần phân nhóm mới.

### 5.4. Lưu assignment hay tính lại mỗi lần?

**Tính lại xác định (stateless assignment):**

- Không cần lưu bản ghi cho từng user.
- Dễ mở rộng và nhất quán nếu mọi nơi dùng cùng thuật toán.
- Thay đổi salt, key hoặc context có thể làm assignment đổi.
- Cần identity ổn định và quy tắc chuẩn hóa giống nhau.

**Lưu assignment (persisted assignment):**

- Ghi user/account vào variant khi lần đầu được phân nhóm.
- Có thể giữ nguyên cohort dù thuật toán hoặc tỷ lệ thay đổi.
- Cần lưu trữ, xử lý race condition và chính sách khi user đổi tenant.
- Cần bảo vệ dữ liệu assignment và khả năng truy vấn/audit.

Một số hệ thống kết hợp: dùng deterministic bucketing để chọn nhóm ban đầu, sau đó lưu assignment để bảo đảm experiment không đổi giữa các lần đánh giá.

## 6. Xác định identity và bảo vệ targeting context

Targeting chỉ đúng khi identity đáng tin cậy.

### 6.1. Không tin ID do client tự khai báo

Client có thể gửi header hoặc body chứa user ID, tenant ID, plan hoặc thuộc tính nội bộ. Server phải lấy identity từ phiên đăng nhập/token đã xác thực và dữ liệu quyền hạn đáng tin cậy.

Không cho client tự gửi thuộc tính isInternal=true để được bật tính năng nội bộ. Không dùng email domain làm bằng chứng duy nhất cho quyền nội bộ nếu chưa xác thực domain và membership.

### 6.2. Chuẩn hóa evaluation context

Một evaluation context thường gồm:

- userId: ID ổn định từ identity provider.
- tenantId/accountId: tổ chức hoặc tài khoản đang thao tác.
- environment: development, staging hoặc production.
- region: khu vực được xác định từ dữ liệu đáng tin cậy.
- plan/entitlement: gói dịch vụ hoặc quyền sử dụng từ nguồn chính thức.
- appVersion/platform: phiên bản client nếu rule phụ thuộc khả năng hỗ trợ.

Không đưa access token, email, số điện thoại, địa chỉ hoặc dữ liệu nhạy cảm vào context nếu chỉ cần một ID giả danh. Chỉ gửi thuộc tính cần thiết cho rule và giới hạn retention/log theo chính sách dữ liệu.

### 6.3. Khi một user thuộc nhiều tenant

Cần xác định flag được đánh giá theo tenant hiện đang được chọn, account sở hữu resource, user toàn cục hay kết hợp nhiều context.

Ví dụ, user là thành viên tenant A đã bật tính năng nhưng tenant B chưa bật. Khi user chuyển tenant, kết quả phải thay đổi theo tenant đang hoạt động. Không cache flag chỉ theo user ID nếu rule còn phụ thuộc tenant ID.

Với thao tác trên resource, server nên lấy tenant từ quyền sở hữu resource đã kiểm tra, không chỉ dùng tenant ID trong query string.

## 7. Giữ nhất quán giữa nhiều request và service

Một hệ thống thường có Gateway, API, worker, notification service, reporting và mobile/web client. Nếu mỗi thành phần tự đánh giá flag với context khác nhau hoặc nhận config ở thời điểm khác nhau, cùng một workflow có thể bị chia thành nhiều hành vi.

### 7.1. Đánh giá một lần ở ranh giới workflow khi cần

Với workflow nghiệp vụ kéo dài, hãy đánh giá flag tại thời điểm bắt đầu và giữ kết quả trong context của workflow:

```text
Request bắt đầu
   |
   v
Xác thực user + tenant
   |
   v
Evaluate flags với context chuẩn
   |
   v
Tạo workflow context:
  flag_key -> variant
  config_version
  evaluated_at
   |
   +--> checkout service
   +--> pricing service
   +--> order service
   +--> event/worker
   |
   v
Các bước dùng cùng decision đã ghi nhận
```

Ví dụ, lúc tạo đơn hàng, hệ thống quyết định new-pricing-flow = variant_b. Kết quả này nên được gắn với order/workflow để các bước tính tiền, ghi order, xử lý retry và worker bất đồng bộ dùng cùng variant. Không nên để worker đánh giá lại flag sau 30 phút rồi áp dụng logic mới cho một workflow đã bắt đầu theo logic cũ.

### 7.2. Truyền context giữa service

Có thể truyền context nội bộ chứa:

- Flag key và variant cần thiết cho workflow.
- Version/revision của cấu hình.
- Workflow ID hoặc correlation ID.
- Thời điểm đánh giá.
- Nguồn quyết định hoặc experiment ID nếu cần audit.

Context này phải được tạo hoặc xác thực ở ranh giới tin cậy. Không tin header do client tự gửi; Gateway phải loại bỏ header giả mạo và chỉ chấp nhận metadata được ký hoặc truyền qua kênh service-to-service đã xác thực.

Không cần truyền toàn bộ flag của user tới mọi service. Chỉ truyền decision mà service đích cần, theo nguyên tắc tối thiểu.

### 7.3. Snapshot decision cho workflow quan trọng

Với giao dịch, đơn hàng hoặc quy trình phê duyệt, nên lưu snapshot:

```json
{
  "workflowId": "order-1001",
  "flagDecisions": {
    "new-pricing-flow": "variant_b",
    "tax-calculation-v2": "off"
  },
  "flagConfigVersion": "release-2026-11-30-03",
  "evaluatedAt": "2026-11-30T10:15:00Z"
}
```

Đây là cấu trúc minh họa. Không ghi thông tin nhạy cảm không cần thiết. Snapshot giúp retry và audit tái hiện quyết định đã dùng, kể cả khi cấu hình flag thay đổi sau đó.

### 7.4. Tránh đổi flag giữa transaction

Nếu flag được cập nhật trong khi một request đang thực hiện nhiều bước, các lần đọc flag có thể nhận kết quả khác nhau. Đối với workflow cần nhất quán:

- Evaluate một lần ở đầu request/workflow.
- Lưu kết quả trong request context.
- Dùng cùng variant cho toàn bộ transaction.
- Khi retry, dùng decision đã lưu nếu retry thuộc cùng workflow.
- Chỉ workflow mới mới áp dụng cấu hình mới, trừ khi có kill switch khẩn cấp được thiết kế riêng.

## 8. Cache, streaming và độ trễ lan truyền cấu hình

Flag provider thường dùng SDK có local cache, polling hoặc streaming để tránh gọi network mỗi lần evaluate. Điều đó cải thiện latency và khả năng hoạt động khi provider tạm gián đoạn, nhưng tạo ra khả năng các instance nhìn thấy cấu hình khác nhau trong một khoảng thời gian.

### 8.1. Các nguồn inconsistency

- Pod A đã nhận config mới, Pod B vẫn dùng cache cũ.
- Worker giữ process lâu và chưa refresh flag.
- Mobile app dùng config snapshot cũ nhiều giờ.
- Một service cache kết quả theo user nhưng bỏ sót tenant ID.
- Config update đến giữa workflow đang xử lý.
- Flag provider unavailable và SDK dùng fallback khác nhau giữa các service.

### 8.2. Chiến lược cache

| Cách cache | Ưu điểm | Rủi ro cần quản lý |
|---|---|---|
| Local in-memory cache | Nhanh, không phụ thuộc network cho mỗi request | Các Pod có thể cập nhật lệch thời điểm |
| Polling theo chu kỳ | Đơn giản, dễ kiểm soát tần suất | Có độ trễ tối đa theo chu kỳ polling |
| Streaming/push update | Cấu hình lan truyền nhanh | Cần xử lý reconnect, event mất và snapshot khởi tạo |
| Persisted assignment | Giữ cohort ổn định | Cần storage, migration và concurrency control |
| Workflow snapshot | Nhất quán cho một workflow | Workflow mới có thể dùng config khác |

Không có một TTL đúng cho mọi flag. Kill switch cần lan truyền nhanh và có đường điều khiển khẩn cấp. Flag giao diện ít rủi ro có thể chấp nhận cache lâu hơn. Cần đo độ trễ cập nhật thực tế, không chỉ dựa vào tài liệu SDK.

### 8.3. Cache key phải chứa đầy đủ context

Nếu flag phụ thuộc user và tenant, cache key cần phân biệt cả hai:

```text
cache_key = flag_key + environment + user_id + tenant_id + context_version
```

Nếu chỉ dùng flag key và user ID, user ở tenant A có thể nhận kết quả của tenant B. Nếu rule phụ thuộc plan/region, các thuộc tính đó cũng phải được phản ánh trong cache key hoặc cache phải được invalidation đúng cách.

Không cache kết quả nhạy cảm lâu hơn thời gian hiệu lực của entitlement hoặc quyền. Feature flag không thay thế authorization, nên cache permission phải tuân thủ chính sách bảo mật riêng.

### 8.4. Đo config propagation

Theo dõi:

- Config version đang dùng theo Pod/service.
- Thời điểm nhận update gần nhất.
- Số instance chưa đồng bộ.
- Evaluation error và fallback count.
- Thời gian từ lúc publish flag change tới lúc các service áp dụng.
- Số workflow còn dùng snapshot version cũ.

Khi bật tính năng theo tenant, dashboard nên hiển thị tenant nào đã được enable, version cấu hình và các service đang xử lý request của tenant đó.

## 9. Quyết định khi flag provider không truy cập được

Ứng dụng cần có hành vi rõ ràng khi SDK không lấy được config hoặc cache hết hạn.

### 9.1. Fail-safe theo loại flag

Không dùng một chính sách fallback cho mọi flag:

| Loại flag | Hành vi fallback thường cân nhắc | Lý do |
|---|---|---|
| Release flag cho logic mới | OFF hoặc variant cũ | Giữ hành vi ổn định khi không xác định được cấu hình |
| Kill switch bảo vệ tải | Duy trì trạng thái an toàn đã cache hoặc fallback được thiết kế | Tránh vô tình bật chức năng rủi ro |
| Experiment flag | Giữ assignment đã lưu hoặc control | Tránh đổi cohort và làm sai dữ liệu thử nghiệm |
| Permission/entitlement | Kiểm tra authorization từ nguồn chuyên dụng | Không dùng feature flag để cấp quyền |
| UI cosmetic flag | Có thể dùng default an toàn | Tác động nghiệp vụ thấp hơn |

Fail-closed có thể làm mất tính sẵn sàng của một tính năng; fail-open có thể kích hoạt logic chưa được phép. Quyết định phụ thuộc hậu quả của từng flag và cần được ghi trong thiết kế.

### 9.2. Phân biệt flag config và kill switch

Release flag thường dùng để kiểm soát phát hành một tính năng. Kill switch là công tắc vận hành để vô hiệu hóa nhanh một hành vi khi gây sự cố. Với chức năng có side effect quan trọng, nên có đường tắt để dừng mà không cần chờ rollout code mới.

Kill switch cần:

- Quyền thay đổi hạn chế và audit.
- Cách lan truyền ưu tiên.
- Trạng thái fallback rõ ràng.
- Kiểm thử định kỳ.
- Metric xác nhận các instance đã áp dụng trạng thái tắt.

## 10. Thứ tự rule và xử lý trường hợp chồng lấp

Một flag có thể có nhiều rule: nội bộ, tenant pilot, region, plan và percentage rollout. Cần định nghĩa thứ tự ưu tiên để cùng một context luôn cho kết quả dự đoán được.

Ví dụ:

1. Hard disable do incident.
2. Exclusion/deny list đã được phê duyệt.
3. Internal test group.
4. Tenant/account pilot.
5. Rule theo entitlement/region.
6. Percentage rollout trên tập còn đủ điều kiện.
7. Default variant.

Thứ tự cụ thể phụ thuộc hệ thống flag, nhưng phải rõ và được kiểm thử. Một đối tượng nằm trong allowlist không nên vô tình bị percentage rule phía sau ghi đè. Một exclusion do sự cố phải có mức ưu tiên cao hơn rule bật thông thường.

### Ví dụ rule minh họa

```json
{
  "flag": "new-checkout-flow",
  "environment": "production",
  "rules": [
    { "type": "kill_switch", "enabled": false },
    { "type": "exclude_tenant", "ids": ["tenant-blocked"] },
    { "type": "allow_tenant", "ids": ["tenant-pilot-a", "tenant-pilot-b"] },
    { "type": "segment", "name": "internal-users", "variant": "new" },
    { "type": "percentage", "subject": "tenantId", "value": 10 }
  ],
  "defaultVariant": "control",
  "saltVersion": "v3"
}
```

Cấu trúc trên là ví dụ logic, không phải schema chuẩn của một vendor. Cần xác định rõ rule kill switch OFF có nghĩa tắt toàn bộ flag, và exclude tenant có ưu tiên trước allowlist hay không. Với hệ thống thực tế, không để rule chồng lấp có thứ tự mơ hồ.

## 11. Rollout theo cohort và cách tăng phạm vi

Một kế hoạch triển khai tính năng có thể gồm:

| Giai đoạn | Đối tượng | Mục tiêu |
|---|---|---|
| Internal | Nhân viên/nhóm QA được xác thực | Kiểm tra luồng và thu phản hồi sớm |
| Pilot | Một vài tenant/account được chọn | Kiểm tra tích hợp và workflow thực tế |
| Small cohort | 1–5% user hoặc tenant đủ điều kiện | Phát hiện lỗi ở phạm vi nhỏ |
| Wider cohort | 10–25% | Xác nhận tải, adoption và metric nghiệp vụ |
| Majority | 50–75% | Đánh giá trên phần lớn traffic |
| General availability | 100% đối tượng đủ điều kiện | Hoàn tất release và lên kế hoạch xóa flag |

Các tỷ lệ là ví dụ. Nếu đơn vị phân nhóm là tenant, 5% tenant có thể đại diện cho tỷ lệ traffic rất khác 5% user. Chọn cohort sao cho có tính đại diện về plan, khu vực, quy mô dữ liệu và loại workflow.

### 11.1. Tăng tỷ lệ mà không đổi assignment cũ

Nếu dùng deterministic bucketing với cùng salt và bucket, tăng threshold từ 5% lên 10% sẽ giữ nhóm 5% cũ và thêm nhóm mới. Điều này giúp mở rộng đơn điệu (monotonic rollout).

Nếu provider thay đổi cách hash hoặc salt, tập user được bật có thể đổi hoàn toàn. Cần kiểm tra hành vi tăng tỷ lệ trong staging và ghi rõ assignment version.

### 11.2. Không để cohort chỉ gồm nhóm dễ dùng

Một nhóm pilot chỉ gồm nhân viên nội bộ hoặc tenant nhỏ có thể không đại diện cho:

- Tenant có hàng triệu record.
- Khách hàng dùng nhiều tích hợp.
- Khu vực có latency/network khác.
- Client cũ chưa cập nhật.
- Workflow có nhiều bước và retry.

Hãy phân tầng cohort theo thuộc tính liên quan đến rủi ro, nhưng chỉ dùng dữ liệu cần thiết và đáng tin cậy. Không đưa thuộc tính nhạy cảm vào targeting nếu không có căn cứ và phê duyệt phù hợp.

## 12. Feature flag qua nhiều service và worker

Một tính năng thường chạm nhiều service:

```text
Web / Mobile
    |
API Gateway
    |
Checkout API ---- Pricing Service
    |                  |
Order Service ---- Inventory Service
    |
Outbox / Event
    |
Background Worker
    |
Notification / Reporting
```

Cần quyết định nơi đánh giá flag:

- **Central evaluation:** một service hoặc flag provider quyết định, sau đó truyền variant/context.
- **Local evaluation:** mỗi service dùng SDK và context chuẩn để tự đánh giá.
- **Hybrid:** service đầu workflow đánh giá và lưu snapshot; các service downstream dùng decision đã truyền, trong khi một số flag vận hành riêng được đánh giá tại chỗ.

Với workflow quan trọng, hybrid thường dễ giữ nhất quán hơn. Tuy nhiên, snapshot cần gắn workflow ID, version và thời gian, đồng thời có chính sách khi kill switch được kích hoạt khẩn cấp.

### 12.1. Worker xử lý message đến muộn

Một event có thể được tạo khi flag ON nhưng tới worker sau khi flag OFF. Cần xác định semantics:

- Worker dùng decision đã lưu cùng event để hoàn tất workflow theo variant ban đầu.
- Hay worker đánh giá flag mới nhất để áp dụng hành vi vận hành hiện tại.
- Kill switch có quyền ghi đè snapshot hay không.

Với xử lý tiền hoặc dữ liệu, quyết định variant ban đầu thường cần được lưu để tính nhất quán. Kill switch có thể chặn side effect tiếp theo nếu có rủi ro, nhưng phải có quy trình xử lý workflow dở dang.

### 12.2. API client và mobile app

Client mobile có thể giữ config cũ do người dùng không cập nhật ứng dụng. Với logic bảo mật hoặc nghiệp vụ quan trọng, server là nơi quyết định cuối cùng. Client-side flag chỉ điều khiển hiển thị; API vẫn phải xác minh flag/entitlement theo context server.

Nếu API response thay đổi theo flag, cần bảo đảm client cũ xử lý được response hoặc dùng API versioning. Không bật flag cho client version không hỗ trợ contract mới.

## 13. Quan sát và đo hiệu quả theo cohort

Dashboard chỉ có tổng metric có thể che khuất regression trong một nhóm nhỏ. Cần phân biệt dữ liệu theo flag, variant, release và loại đối tượng:

- Exposure count: bao nhiêu user/tenant thực sự được evaluate và bật.
- Assignment count: bao nhiêu đối tượng được gán vào từng variant.
- Adoption: bao nhiêu đối tượng thực sự sử dụng tính năng.
- Error rate, latency và crash theo variant.
- Business outcome theo cohort: conversion, payment success, task completion.
- Flag evaluation error, fallback và config version.
- Số service/Pod chưa nhận config mới.
- Tỷ lệ workflow dùng snapshot cũ hoặc variant không đồng nhất.

Không dùng user ID hoặc tenant ID làm metric label có cardinality rất cao. Có thể dùng flag/variant/environment làm label metric và lưu cohort identifier trong event analytics có kiểm soát quyền truy cập.

### Phân biệt assignment và exposure

Một user được gán variant mới không có nghĩa họ đã nhìn thấy hoặc dùng tính năng. Chỉ ghi exposure khi code path thực sự được hiển thị hoặc thực thi theo định nghĩa sản phẩm. Nếu đo conversion, cần xác định denominator là toàn bộ assignment hay chỉ đối tượng exposed, tránh kết luận sai.

## 14. Rollback và tắt flag nhất quán

Khi phát hiện lỗi, tắt flag có thể nhanh hơn deploy lại image, nhưng hiệu quả phụ thuộc propagation và cache.

Một quy trình:

1. Xác định flag, environment, variant và cohort bị ảnh hưởng.
2. Kích hoạt kill switch hoặc đặt flag OFF theo quy trình có audit.
3. Theo dõi config version và xác nhận các Pod/service nhận trạng thái mới.
4. Xác minh request mới dùng nhánh an toàn.
5. Kiểm tra session/workflow đang chạy có snapshot cũ hay không.
6. Xử lý retry, queue, transaction dở dang và side effect đã phát sinh.
7. Nếu lỗi nằm ngoài nhánh flag, thực hiện application/traffic rollback.
8. Ghi lại số đối tượng đã exposed và dữ liệu cần đối soát.

Tắt flag không xóa dữ liệu đã ghi, không hoàn tiền, không thu hồi email và không hủy message đã phát. Nếu một workflow đang dùng variant mới cần được hoàn tất theo cùng logic, phải quyết định rõ tiếp tục, hủy hay chuyển đổi an toàn.

### 14.1. Kiểm tra tính nhất quán sau khi tắt

- Các service có cùng config version hoặc trạng thái fallback được chấp nhận?
- Cache cũ đã hết hạn hoặc được invalidation?
- Client/mobile có nhận config mới ở lần fetch tiếp theo?
- Worker đang chạy có tiếp tục dùng snapshot cũ theo thiết kế?
- Kill switch có override workflow mới hay chỉ ngăn workflow mới bắt đầu?
- Có metric xác nhận không còn exposure mới không?

Không chỉ nhìn giao diện quản trị flag hiển thị OFF. Cần đo kết quả evaluation thực tế từ các runtime.

## 15. Bài thực hành: bật tính năng checkout theo tenant mà vẫn nhất quán

**Bối cảnh:** SaaS có nhiều tenant. Tính năng new-checkout-flow thay đổi cách tính khuyến mãi và cần được bật dần. Một tenant có nhiều user, web/mobile client và worker xử lý order bất đồng bộ. Các service gồm Checkout API, Pricing Service, Order Service và Notification Worker.

### Nhiệm vụ

1. Chọn đơn vị rollout là user hay tenant; giải thích ảnh hưởng nếu các thành viên trong một tenant thấy variant khác nhau.
2. Xác định evaluation context đáng tin cậy: user ID, tenant ID, plan và client version.
3. Thiết kế deterministic assignment để tăng từ 5% lên 10% mà cohort 5% cũ không đổi.
4. Định nghĩa rule precedence cho kill switch, exclude list, pilot tenant và percentage rollout.
5. Xác định service nào đánh giá flag và cách truyền decision tới Pricing/Order/Worker.
6. Lưu snapshot flag decision trong order/workflow để retry dùng cùng variant.
7. Thiết kế cache key chứa đủ tenant context và kiểm tra propagation khi config đổi.
8. Định nghĩa fallback khi flag provider unavailable; phân biệt release flag với authorization.
9. Bật cho internal, hai pilot tenant, sau đó 5% tenant đủ điều kiện.
10. Theo dõi exposure, error rate, payment success, discount correctness và config version theo cohort.
11. Tắt flag trong staging khi một Pod còn cache cũ; xác minh cách xử lý request/workflow đang chạy.
12. Diễn tập kill switch, traffic rollback và đối soát đơn hàng đã xử lý bởi variant mới.

### Mẫu ma trận kiểm thử nhất quán

| Tình huống | Kết quả mong đợi | Bằng chứng |
|---|---|---|
| User cùng tenant gọi nhiều request | Cùng variant trong rollout | Assignment log/test |
| User chuyển tenant | Evaluation theo tenant đang thao tác | Context và response |
| Hai service đánh giá cùng workflow | Cùng variant/config snapshot | Correlation ID, decision version |
| Worker xử lý event trễ | Dùng decision đã lưu theo chính sách | Event/workflow snapshot |
| Tăng 5% lên 10% | Cohort 5% cũ vẫn được bật | Assignment comparison |
| Pod chưa nhận config mới | Giữ promotion nếu cần, theo dõi version | Config propagation metric |
| Flag provider mất kết nối | Fallback theo loại flag, không tự bật logic rủi ro | Evaluation error/fallback metric |
| Kill switch OFF | Ngừng exposure mới trong SLA propagation | Runtime evaluation và exposure count |

### Câu hỏi tự kiểm tra

1. **Vì sao nên dùng tenant thay vì user cho một workflow dùng chung?**  
   *Nếu các thành viên cần cùng quy tắc trên cùng dữ liệu, tenant-level assignment tránh hai người trong một tổ chức xử lý cùng workflow theo hai phiên bản.*

2. **Vì sao random 10% ở mỗi request gây inconsistency?**  
   *Một user có thể đổi variant liên tục giữa các request, làm trải nghiệm và workflow không nhất quán.*

3. **Tăng rollout từ 5% lên 10% có luôn giữ nhóm 5% cũ không?**  
   *Chỉ khi assignment key, hash, normalization và salt ổn định hoặc assignment được lưu.*

4. **Có thể dùng header X-Tenant-ID do client gửi để quyết định cohort không?**  
   *Không nếu chưa xác thực quyền truy cập tenant. Server phải lấy context từ identity và quyền sở hữu resource đã xác minh.*

5. **Vì sao worker nên dùng flag snapshot của workflow?**  
   *Worker có thể chạy sau khi config thay đổi; snapshot giữ các bước của cùng workflow dùng một quyết định nhất quán.*

6. **Tắt flag có đồng nghĩa rollback toàn bộ side effect không?**  
   *Không. Cần xử lý riêng dữ liệu, giao dịch, event và notification đã phát sinh.*

## 16. Checklist thiết kế targeting và consistency

**Targeting và identity**

- [ ] Đã chọn đơn vị phân nhóm phù hợp: user, account, tenant, session hay request.
- [ ] Identity và tenant context đến từ nguồn đã xác thực.
- [ ] Rule precedence và default variant được định nghĩa rõ.
- [ ] Flag không được dùng thay authorization hoặc entitlement check.
- [ ] Chỉ dùng thuộc tính cần thiết; hạn chế dữ liệu cá nhân trong context/log.

**Assignment và cohort**

- [ ] Assignment ổn định qua request và session theo yêu cầu.
- [ ] Hash/normalization/salt có version và được dùng nhất quán.
- [ ] Tăng percentage không làm cohort cũ đổi ngoài chủ đích.
- [ ] Đã quyết định có lưu assignment hay tính lại xác định.
- [ ] Cohort đại diện cho các loại tenant, plan, region và client liên quan.

**Consistency đa service**

- [ ] Các service dùng cùng evaluation context hoặc workflow snapshot.
- [ ] Flag decision được lưu cho workflow cần retry/audit.
- [ ] Cache key chứa đủ thuộc tính targeting.
- [ ] Đã đo độ trễ propagation và config version theo runtime.
- [ ] Worker/client cũ có chính sách xử lý rõ khi flag thay đổi.
- [ ] Kill switch có hành vi ưu tiên và được diễn tập.

**Quan sát và rollback**

- [ ] Dashboard phân biệt assignment, exposure và adoption.
- [ ] Metric kỹ thuật/nghiệp vụ được phân tầng theo variant.
- [ ] Fallback khi provider lỗi được xác định cho từng loại flag.
- [ ] Có thể xác nhận runtime đã áp dụng trạng thái OFF.
- [ ] Có runbook cho workflow dở dang, dữ liệu và side effect sau khi tắt flag.
- [ ] Có owner, ngày rà soát và kế hoạch xóa release flag tạm.

**Kết luận:** thiết kế nhóm đối tượng không chỉ là chọn phần trăm bật tính năng. Cần chọn đúng đơn vị user/account/tenant, dùng assignment ổn định, xác thực evaluation context và giữ cùng một quyết định qua request, service và worker. Cache, config propagation, workflow snapshot và kill switch phải có semantics rõ ràng. Khi kết hợp các nguyên tắc này với metric theo cohort và rollback đã diễn tập, đội vận hành có thể mở rộng tính năng từng bước mà vẫn giữ trải nghiệm nhất quán và kiểm soát phạm vi rủi ro.
