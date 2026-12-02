# Chọn đơn vị phân nhóm là người dùng, phiên hoặc tenant

> **Chương: Thử nghiệm A/B.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn chọn **đơn vị randomization** phù hợp cho thử nghiệm: user, session hay tenant. Quyết định này ảnh hưởng trực tiếp tới tính nhất quán trải nghiệm, nguy cơ nhiễm chéo giữa các nhóm và độ tin cậy của kết luận.

## 1. Đơn vị phân nhóm là gì?

Trong A/B testing, đơn vị phân nhóm (randomization unit) là thực thể được gán vào một biến thể của thử nghiệm. Ví dụ:

- **User-level:** một người dùng được gán vào A hoặc B; các lần truy cập và thiết bị của người đó tiếp tục dùng cùng biến thể.
- **Session-level:** một phiên truy cập được gán vào A hoặc B; cùng người dùng có thể nhận biến thể khác ở phiên tiếp theo.
- **Tenant-level:** một tổ chức/tài khoản khách hàng được gán vào A hoặc B; mọi người dùng trong tenant đó cùng trải nghiệm một biến thể.

Đơn vị này phải được chọn dựa trên cách can thiệp tác động tới người dùng và cách kết quả có thể lan sang các thực thể khác. Đơn vị nhỏ nhất không phải lúc nào cũng tốt nhất. Nếu nhiều người dùng trong cùng tenant chia sẻ dữ liệu, quy trình hoặc quyền hạn, chia từng user vào hai biến thể có thể làm họ ảnh hưởng lẫn nhau.

### 1.1. Phân biệt ba khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Randomization unit | Thực thể được gán biến thể | Tenant |
| Observation/analysis unit | Đơn vị mà metric được ghi nhận hoặc phân tích | User, hóa đơn, tenant |
| Exposure unit | Thực thể thực sự nhìn thấy hoặc sử dụng biến thể | User đã mở trang có tính năng |

Ba đơn vị này có thể khác nhau. Ví dụ, tenant được randomize, nhưng metric được ghi theo từng user. Khi phân tích, các user trong cùng tenant có thể có kết quả tương quan; không được coi tất cả user là những quan sát độc lập hoàn toàn.

Trước khi chạy thử nghiệm, hãy ghi rõ:

1. Ai/cái gì được randomize?
2. Ai/cái gì nhận treatment?
3. Kết quả được tính trên mẫu số nào?
4. Những thực thể nào có thể ảnh hưởng lẫn nhau?

## 2. Chọn theo cách tác động lan truyền

Tiêu chí quan trọng nhất là **interference**: việc một thực thể nhận biến thể A có làm thay đổi kết quả của thực thể khác nhận biến thể B hay không.

Ví dụ:

- Hai user độc lập xem hai cách trình bày nút đăng ký thường có thể được phân nhóm riêng.
- Hai nhân viên trong cùng tenant cùng sửa một hóa đơn có thể cần dùng chung workflow và trạng thái. Nếu một người ở A, người kia ở B, dữ liệu hoặc quy trình có thể không nhất quán.
- Một user mở nhiều session trên cùng tài khoản có thể nhìn thấy hai giao diện khác nhau. Nếu user ghi nhớ, so sánh hoặc tiếp tục công việc qua các session, treatment bị nhiễm chéo.

Quy tắc thực tế: chọn đơn vị nhỏ nhất vẫn giữ được tính độc lập và nhất quán của trải nghiệm. Nếu can thiệp tác động ở cấp tổ chức, randomize theo tenant. Nếu tác động chỉ nằm trong từng phiên ẩn danh, session có thể phù hợp. Nếu hành vi và dữ liệu gắn với tài khoản cá nhân qua nhiều lần truy cập, user thường phù hợp hơn.

## 3. User-level randomization

### 3.1. Khi nào phù hợp?

Chọn user làm đơn vị phân nhóm khi:

- Chức năng được trải nghiệm chủ yếu bởi từng người.
- Người dùng đăng nhập hoặc có định danh bền vững.
- Cần giữ cùng biến thể qua nhiều session và thiết bị.
- Kết quả như tỷ lệ đăng ký, mua hàng hoặc hoàn tất tác vụ được đo theo user.
- User không gây ảnh hưởng đáng kể tới trải nghiệm của user khác.

Ví dụ: thử nghiệm hai cách bố trí trang hồ sơ cá nhân. Một user nên luôn thấy cùng bố cục A hoặc B khi đăng nhập trên laptop và điện thoại; nếu mỗi request lại randomize, giao diện có thể đổi giữa các lần tải.

### 3.2. Ưu điểm và giới hạn

| Ưu điểm | Giới hạn cần xử lý |
| --- | --- |
| Trải nghiệm nhất quán qua nhiều session | Cần identity ổn định và bảo vệ dữ liệu định danh |
| Phù hợp metric theo người dùng | Một user có thể có nhiều thiết bị hoặc tài khoản |
| Thường có số lượng đơn vị lớn hơn tenant-level | User hoạt động nhiều có thể tạo nhiều request hơn, làm traffic share lệch |
| Có thể giữ assignment bằng hash hoặc assignment store | Anonymous-to-login cần quy tắc hợp nhất |

### 3.3. Nhiều thiết bị và chuyển từ anonymous sang login

Một người có thể:

- Truy cập trước khi đăng nhập bằng cookie.
- Đăng nhập trên nhiều thiết bị.
- Xóa cookie hoặc dùng trình duyệt khác.
- Có nhiều tài khoản hoặc chuyển giữa tài khoản cá nhân và doanh nghiệp.

Nếu randomize theo cookie trước login rồi theo user ID sau login, người đó có thể đổi biến thể. Cần chọn chính sách từ trước:

1. **Authenticated-first:** chỉ bắt đầu assignment sau khi xác thực. Trước login hiển thị control mặc định hoặc không tính vào experiment.
2. **Anonymous assignment with merge:** gán anonymous ID, sau login liên kết assignment với user theo quy tắc ưu tiên rõ ràng.
3. **Stable account assignment:** khi đã có user ID, assignment theo user ID là nguồn chuẩn trên mọi thiết bị.

Nếu merge hai anonymous profile có assignment khác nhau, không thể âm thầm chọn một biến thể mà bỏ qua tác động phân tích. Ghi nhận trường hợp, quy định user nào được tính, và loại khỏi phân tích nhạy cảm nếu contamination không thể giải quyết.

Không dùng email, số điện thoại hoặc access token trực tiếp làm khóa hash công khai. Dùng ID nội bộ hoặc HMAC với secret được quản lý an toàn.

## 4. Session-level randomization

### 4.1. Khi nào phù hợp?

Session là một khoảng tương tác có ranh giới, thường được xác định bằng session ID/cookie và thời hạn hết hạn. Session-level phù hợp khi:

- Người dùng chưa đăng nhập và chưa có định danh bền vững.
- Tác động của biến thể chỉ kéo dài trong một phiên.
- Một phiên có thể được coi là đơn vị độc lập với phiên khác.
- Không có trạng thái hoặc quyết định trong session ảnh hưởng đáng kể đến session sau.

Ví dụ: thử nghiệm hai cách sắp xếp kết quả tìm kiếm cho người truy cập ẩn danh, khi mỗi session chỉ thực hiện một lượt tìm kiếm và không cần giữ biến thể qua lần quay lại.

### 4.2. Ưu điểm và rủi ro

| Ưu điểm | Rủi ro |
| --- | --- |
| Không cần tài khoản đăng nhập | Cùng người có thể nhận A ở session này và B ở session sau |
| Assignment có thể lưu trong cookie/session store | Xóa cookie hoặc đổi trình duyệt tạo assignment mới |
| Phù hợp tác động ngắn hạn theo phiên | Carryover effect: trải nghiệm trước ảnh hưởng hành vi phiên sau |
| Dễ đo session conversion | Một user có nhiều session, nên dữ liệu không độc lập ở cấp user |

### 4.3. Carryover và contamination

Giả sử một user thấy quy trình checkout B ở session đầu, học được vị trí nút mới, rồi quay lại ở session sau và được gán A. Hành vi ở session A có thể đã bị ảnh hưởng bởi B. Đây là carryover effect.

Nếu kết quả chính là hành vi của một phiên đơn lẻ và không có tác động kéo dài, session-level có thể chấp nhận được. Nếu cần đo tác động dài hạn, thói quen hoặc quyết định mua hàng qua nhiều phiên, user-level thường phù hợp hơn.

Không coi mỗi session là một người dùng độc lập khi tính độ tin cậy thống kê nếu một user tạo nhiều session. Cần phân tích theo user hoặc dùng phương pháp thống kê xử lý tương quan trong cùng user.

## 5. Tenant-level randomization

### 5.1. Khi nào phù hợp?

Chọn tenant làm đơn vị phân nhóm khi:

- Nhiều user trong cùng tổ chức chia sẻ dữ liệu, workflow hoặc tài nguyên.
- Tính năng ảnh hưởng tới cấu hình cấp tổ chức.
- Quy trình phối hợp giữa nhân viên cần nhất quán.
- API/schema hoặc trạng thái nghiệp vụ được dùng chung giữa các thành viên.
- Việc một user nhận treatment có thể làm thay đổi kết quả của đồng nghiệp.

Ví dụ: thử nghiệm workflow phê duyệt hóa đơn mới trong SaaS B2B. Nếu một người tạo hóa đơn ở A nhưng người duyệt cùng tenant thấy giao diện B, quy trình có thể không thống nhất. Gán cả tenant vào cùng một biến thể giảm nhiễm chéo.

### 5.2. Ưu điểm và giới hạn

| Ưu điểm | Giới hạn cần xử lý |
| --- | --- |
| Giữ trải nghiệm thống nhất trong tổ chức | Số tenant có thể nhỏ, cần nhiều thời gian thu thập mẫu |
| Giảm tác động chéo giữa user cùng tenant | Tenant có kích thước và lưu lượng rất khác nhau |
| Phù hợp tính năng cấp account/plan/workflow | Một tenant lớn có thể chiếm tỷ lệ traffic hoặc doanh thu rất cao |
| Dễ áp dụng policy cấp tổ chức | Cần quản lý tenant lifecycle, merge/split và đổi ownership |

### 5.3. Tenant size và phân tầng

Nếu randomize tenant đơn giản 50/50, một nhóm có thể tình cờ chứa nhiều tenant lớn hơn. Kết quả khi đó bị ảnh hưởng bởi kích thước và mức hoạt động của tenant.

Có thể phân tầng trước khi randomize theo:

- Số user trong tenant.
- Request hoặc giao dịch baseline.
- Gói sản phẩm.
- Region.
- Ngành hoặc loại workflow.
- Mức độ sử dụng tính năng hiện tại.

Sau đó randomize trong từng tầng để hai nhóm cân bằng hơn. Với tenant lớn hoặc đặc biệt quan trọng, có thể quy định nhóm riêng hoặc loại khỏi thử nghiệm theo tiêu chí xác định trước; không loại sau khi xem kết quả vì làm kết luận thiên lệch.

### 5.4. Tenant merge, split và chuyển ownership

Trong B2B, tenant có thể được hợp nhất, tách hoặc chuyển chủ sở hữu trong thời gian thử nghiệm. Cần quy tắc:

- Assignment có theo tenant ID ban đầu hay tenant ID sau merge?
- Hai tenant khác variant khi merge sẽ xử lý thế nào?
- Tenant mới tạo có được randomize theo cùng policy?
- Khi tách tenant, các tenant con có kế thừa variant hay randomize lại?

Ghi nhận thay đổi identity/assignment. Nếu một đơn vị chuyển variant giữa experiment, đánh dấu contamination và xử lý theo analysis plan.

## 6. Bảng quyết định chọn đơn vị

| Câu hỏi | User | Session | Tenant |
| --- | --- | --- | --- |
| Cần nhất quán qua nhiều lần truy cập? | Rất phù hợp | Không bảo đảm | Phù hợp cho cả tổ chức |
| Cần nhất quán qua nhiều thiết bị đăng nhập? | Phù hợp | Không | Có thể, nếu tenant là đơn vị |
| Người dùng ẩn danh, không có account? | Khó hơn | Phù hợp | Thường không |
| Nhiều người cùng thao tác trên dữ liệu chung? | Có nguy cơ nhiễm chéo | Có nguy cơ cao | Thường phù hợp |
| Tác động kéo dài qua phiên? | Phù hợp | Rủi ro carryover | Phù hợp nếu tác động ở cấp tổ chức |
| Số lượng đơn vị có thể rất lớn? | Thường có | Thường có | Có thể ít |
| Cần đo kết quả ở cấp tổ chức? | Cần tổng hợp | Không lý tưởng | Phù hợp |

Quyết định cuối cùng dựa trên giả thuyết và cách can thiệp, không dựa đơn thuần vào số lượng mẫu lớn nhất.

## 7. Randomization, assignment và giữ biến thể ổn định

### 7.1. Randomize một lần, reuse assignment

Không nên chọn A/B lại ở mỗi request. Với user-level, có thể dùng hash ổn định:

```text
bucket = HMAC-SHA256(experiment_secret, user_id) mod 10000

if bucket < 5000:
    variant = A
else:
    variant = B
```

Với tenant-level, thay `user_id` bằng `tenant_id`. Với session-level, dùng `session_id` và lưu assignment ít nhất trong thời hạn session.

Giữ nguyên secret, chuẩn hóa ID và bucket function trong suốt experiment. Nếu đổi salt giữa chừng, người dùng có thể đổi variant và làm nhiễm dữ liệu. Nếu cần tạo experiment mới, dùng experiment key/namespace riêng để không kế thừa assignment ngoài ý muốn.

### 7.2. Assignment store hay deterministic hashing?

| Cách | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Deterministic hash | Không cần lưu từng assignment; dễ tính nhất quán ở nhiều service | Thay secret/logic làm đổi nhóm; khó hỗ trợ override từng entity nếu không có lớp riêng |
| Assignment store | Có thể audit, override, giữ lịch sử và xử lý identity merge | Cần database/cache, TTL, consistency và bảo vệ quyền ghi |
| Kết hợp | Hash để phân nhóm mặc định, store để lưu override/assignment đặc biệt | Cần quy tắc ưu tiên và khả năng reconcile |

Assignment nên được ghi hoặc phát event trước khi entity nhận treatment. Ghi lại experiment ID, unit ID dạng pseudonymous, variant, policy version và thời điểm assignment. Tránh lưu dữ liệu cá nhân không cần thiết.

### 7.3. Mở rộng tỷ lệ mà không xáo trộn nhóm cũ

Với hash bucket 0–9.999:

- 10%: bucket dưới 1.000.
- 20%: bucket dưới 2.000.
- 30%: bucket dưới 3.000.

Giữ nguyên hash key và bucket mapping thì nhóm đã vào treatment vẫn nằm trong treatment khi tăng threshold. Cách này không tự bảo đảm cân bằng theo tenant size hoặc region; nếu cần stratified randomization, phải tính assignment trong từng tầng.

## 8. Đơn vị phân nhóm và đơn vị phân tích thống kê

Chọn đúng randomization unit nhưng phân tích sai vẫn tạo kết luận sai.

### 8.1. Phân tích ở đúng cấp

- Randomize user: metric có thể được tính theo user; nếu dùng nhiều event/request của một user, cần tổng hợp về user hoặc xử lý correlation.
- Randomize session: metric theo session, nhưng nhiều session từ cùng user có thể tương quan.
- Randomize tenant: metric có thể là tenant conversion, doanh thu/tenant hoặc user outcome tổng hợp trong tenant. Nếu phân tích từng user, phải điều chỉnh việc user cùng tenant thuộc một cluster.

Không dùng số request làm số lượng mẫu độc lập khi treatment được gán theo user hoặc tenant. 100.000 request từ 500 tenant không tương đương 100.000 đơn vị randomization.

### 8.2. Cluster effect và design effect

Khi randomize theo tenant, các user trong cùng tenant thường có hành vi tương quan. Kích thước mẫu hiệu dụng thấp hơn số quan sát thô.

Một công thức xấp xỉ cho design effect trong cluster có kích thước trung bình (m) và intraclass correlation (ho):

[
DE = 1 + (m - 1)ho
]

Kích thước mẫu hiệu dụng gần đúng:

[
n_{eff} approx rac{n_{observations}}{DE}
]

Ví dụ, nếu trung bình mỗi tenant có 20 user và intraclass correlation là 0,1:

[
DE = 1 + 19 	imes 0,1 = 2,9
]

10.000 quan sát user trong tenant-level experiment có thể chỉ mang lượng thông tin tương đương khoảng 3.448 quan sát độc lập, theo xấp xỉ này. Thiết kế cluster thực tế cần phương pháp phân tích phù hợp, nhất là khi kích thước tenant khác nhau nhiều.

Nếu số tenant ít, tăng số request trong cùng tenant không thay thế được việc có thêm tenant độc lập. Cần ước lượng power/sample size theo số cluster, biến thiên giữa cluster và metric chính.

### 8.3. Chọn metric và mẫu số

Định nghĩa metric trước khi chạy:

| Metric | Ví dụ định nghĩa |
| --- | --- |
| User conversion | Số user hoàn tất / số user đủ điều kiện được randomize |
| Session conversion | Số session có hoàn tất / số session đủ điều kiện |
| Tenant adoption | Số tenant có sử dụng tính năng / số tenant được randomize |
| Revenue per tenant | Doanh thu trong cửa sổ xác định / tenant được phân nhóm |
| Error rate | Số request lỗi / tổng request đủ điều kiện, phân tách theo variant |

Phân biệt **assigned** và **exposed**. Một user được gán B nhưng chưa từng nhìn thấy giao diện B không phải là user đã tiếp xúc với treatment. Có thể phân tích theo intention-to-treat (giữ mọi đơn vị theo nhóm đã gán) và phân tích exposure/treatment-on-treated như một phân tích bổ sung. Không tự ý loại các đơn vị không exposed khỏi primary analysis sau khi xem kết quả.

## 9. Sample Ratio Mismatch và kiểm tra chất lượng assignment

Sample Ratio Mismatch (SRM) xảy ra khi tỷ lệ đơn vị được quan sát trong các nhóm lệch đáng kể so với tỷ lệ dự kiến. Ví dụ experiment 50/50 nhưng dữ liệu assignment cho thấy 62/38.

Nguyên nhân có thể:

- Một variant lỗi trước khi phát event assignment/exposure.
- Một nhóm user bị lọc mất do điều kiện targeting.
- Assignment key không ổn định giữa các request.
- Bot, internal traffic hoặc duplicate ID phân bố không đều.
- Event tracking bị mất theo variant.
- Cache hoặc rollout config làm một số instance dùng policy khác.

SRM là tín hiệu cần điều tra, không phải bằng chứng tự động rằng treatment có hiệu quả. Trước khi đọc kết quả:

1. Kiểm tra số đơn vị randomize theo từng variant.
2. Kiểm tra tỷ lệ theo eligibility và strata.
3. Kiểm tra assignment event và exposure event bị mất.
4. Kiểm tra identity merge, duplicate và cohort churn.
5. Xác minh các service đang dùng cùng experiment policy version.
6. Tạm dừng kết luận nếu chưa giải thích được lệch mẫu.

Với tenant-level experiment, kiểm tra tỷ lệ theo số tenant và theo traffic/tenant size. Tỷ lệ tenant 50/50 có thể vẫn tạo traffic 80/20 nếu nhóm B có nhiều tenant lớn hơn.

## 10. Ví dụ cấu hình experiment

Một cấu hình nội bộ có thể mô tả:

```yaml
experiment:
  key: invoice_workflow_v2
  owner: billing-product
  status: running
  randomization:
    unit: tenant
    method: deterministic-hash
    hashKeyVersion: "v3"
    bucketCount: 10000
    assignment:
      control:
        minBucket: 0
        maxBucketExclusive: 5000
      treatment:
        minBucket: 5000
        maxBucketExclusive: 10000
  eligibility:
    environment: production
    plans:
      - business
      - enterprise
  metrics:
    primary: invoice_approval_completed_per_tenant
    guardrails:
      - invoice_error_rate
      - duplicate_invoice_rate
      - p95_latency
  analysis:
    unit: tenant
    window: 28d
    minimumClustersPerVariant: 100
  safety:
    killSwitch: invoice_workflow_v2.enabled
    stopOnDataInvariantViolation: true
```

Đây là schema minh họa, không phải định dạng chuẩn của một flag provider. Ngưỡng `minimumClustersPerVariant` phải được xác định bằng power analysis; con số 100 không phù hợp cho mọi metric hoặc mức hiệu ứng. Với experiment tenant-level, cần tính tới kích thước cluster và stratification.

## 11. Liên hệ với deployment và feature flags

Randomization unit của A/B test không nhất thiết là đơn vị traffic routing:

- Deployment có thể triển khai cùng image tới mọi Pod.
- Feature flag gán tenant vào treatment hoặc control.
- Router có thể weighted route giữa hai phiên bản cho một mục tiêu kỹ thuật khác.
- Canary release có thể phân nhóm theo request, trong khi experiment sản phẩm phân nhóm theo user/tenant.

Không trộn hai phép phân nhóm nếu chưa xác định rõ thứ tự. Ví dụ, tenant được gán treatment nhưng request của tenant lại randomize theo weight tới hai version; khi đó tenant không còn trải nghiệm nhất quán.

Trước khi bật experiment trên Canary:

- Đảm bảo Stable và Canary cùng hiểu assignment context.
- Chỉ bật treatment cho cohort hợp lệ.
- Đảm bảo schema/API tương thích trong thời gian hai version cùng chạy.
- Metric phải phân biệt release version và experiment variant.
- Kill switch phải đưa hành vi về trạng thái an toàn mà không làm mất assignment/audit.

## 12. Tình huống chọn đơn vị

### Tình huống A — Thử nghiệm nội dung trang đăng ký

Người dùng đăng nhập, thường quay lại nhiều lần và có thể dùng nhiều thiết bị. Nội dung nút đăng ký chỉ tác động đến từng cá nhân.

**Đề xuất:** user-level. Giữ assignment qua nhiều session/thiết bị; metric chính là tỷ lệ user hoàn tất đăng ký. Kiểm tra identity merge và tránh randomize lại ở mỗi page view.

### Tình huống B — Thử nghiệm bố cục tìm kiếm cho khách ẩn danh

Người dùng chỉ xem một phiên tìm kiếm, không có account và không có trạng thái được lưu qua phiên.

**Đề xuất:** session-level có thể phù hợp. Lưu variant trong session cookie; nếu user quay lại và tạo session mới, có thể nhận variant khác. Nếu mục tiêu đo tác động dài hạn hoặc người dùng thường quay lại, cần chuyển sang định danh user bền vững hoặc ghi rõ giới hạn.

### Tình huống C — Thử nghiệm quy trình phê duyệt hóa đơn SaaS

Nhiều nhân viên trong tenant cùng tạo, xem và duyệt một hóa đơn. Trạng thái workflow được chia sẻ.

**Đề xuất:** tenant-level. Tất cả nhân viên trong một tổ chức dùng cùng biến thể. Cần phân tầng tenant theo kích thước và plan; phân tích ở cấp tenant hoặc dùng phương pháp cluster-aware.

### Tình huống D — Thử nghiệm tính năng chat giữa hai người

Một cuộc hội thoại có hai bên. Nếu một bên dùng UI/protocol A và bên kia dùng B, trải nghiệm có thể không tương thích.

**Đề xuất:** randomize theo conversation/room hoặc nhóm liên quan nếu can thiệp ảnh hưởng cả hai phía. Đây là ví dụ cho thấy đơn vị phù hợp đôi khi không nằm trong ba lựa chọn user/session/tenant; hãy chọn đơn vị tương tác thực tế.

## 13. Bài thực hành: chọn đơn vị cho workflow hóa đơn

### Bối cảnh

Một SaaS B2B có 600 tenant và khoảng 18.000 user. Mỗi tenant có nhiều người tạo, xem và phê duyệt hóa đơn. Nhóm muốn thử nghiệm workflow mới:

- A: quy trình phê duyệt hiện tại.
- B: thêm bước review trước khi gửi thanh toán.
- Người tạo và người duyệt cùng thao tác trên một hóa đơn.
- Tenant có từ 5 đến 300 user.
- Một số tenant có khối lượng hóa đơn lớn hơn phần còn lại.

### Nhiệm vụ

1. Chọn user, session hay tenant làm randomization unit.
2. Giải thích rủi ro nếu randomize theo user.
3. Xác định metric chính và guardrail ở cấp tenant.
4. Đề xuất cách phân tầng tenant theo quy mô hoặc volume.
5. Giải thích vì sao 18.000 user không phải 18.000 đơn vị độc lập nếu randomize theo tenant.
6. Xác định cách xử lý tenant mới, tenant merge và assignment bị thay đổi.
7. Nêu điều kiện dừng nếu tỷ lệ hóa đơn lỗi hoặc duplicate tăng.

### Gợi ý lời giải

Tenant-level phù hợp vì workflow được chia sẻ giữa người tạo và người duyệt. Randomize theo user có thể khiến cùng một hóa đơn được tạo theo A nhưng duyệt theo B; session-level còn dễ thay đổi variant hơn. Chia tầng theo số user, volume baseline và plan rồi randomize tenant trong từng tầng. Metric chính có thể là tỷ lệ hóa đơn được phê duyệt và hoàn tất thanh toán trên tenant đủ điều kiện; guardrail gồm duplicate invoice, lỗi workflow, thời gian phê duyệt và p95 latency.

Phân tích cần tính tới 600 cluster tenant, kích thước không đều và tương quan giữa user cùng tenant. Không coi mỗi event/user là quan sát độc lập. Nếu SRM xuất hiện hoặc một nhóm có nhiều tenant lớn hơn, điều tra assignment/stratification trước khi kết luận. Dừng experiment nếu có duplicate payment hoặc vi phạm data invariant theo hard guardrail.

## 14. Checklist trước khi chạy A/B test

### Chọn đơn vị

- [ ] Đã mô tả thực thể chịu tác động của treatment.
- [ ] Đã xem xét interference giữa user, session, tenant hoặc nhóm tương tác.
- [ ] Đã chọn user/session/tenant hoặc đơn vị khác có lý do rõ.
- [ ] Đã định nghĩa xử lý nhiều thiết bị, anonymous-to-login và identity merge.
- [ ] Đã xem xét tenant size, shared workflow và cluster effect.

### Assignment và đo lường

- [ ] Assignment ổn định và không randomize lại mỗi request.
- [ ] Hash key/policy version được quản lý và audit.
- [ ] Định nghĩa assigned, exposed và analysis population.
- [ ] Metric chính, guardrail, mẫu số và cửa sổ đo đã chốt.
- [ ] Sample size/power tính theo randomization unit.
- [ ] Có kiểm tra SRM và cohort churn.
- [ ] Phân tích xử lý tương quan trong cùng user/tenant.

### An toàn và kết thúc

- [ ] Hai biến thể tương thích dữ liệu và API.
- [ ] Có kill switch và điều kiện dừng nghiêm trọng.
- [ ] Không để treatment làm sai quyền truy cập hoặc side effect.
- [ ] Có owner, thời hạn, kế hoạch phân tích và quyết định sau experiment.
- [ ] Có kế hoạch archive kết quả và dọn flag/code path.

## Ghi nhớ

Chọn randomization unit theo nơi tác động thực sự xảy ra: **user** khi cần nhất quán theo cá nhân qua nhiều lần truy cập; **session** khi tác động chỉ tồn tại trong một phiên và chấp nhận user có thể đổi variant giữa các phiên; **tenant** khi nhiều người trong một tổ chức chia sẻ dữ liệu hoặc workflow.

Sau khi chọn đơn vị, phải giữ assignment ổn định, đo đúng mẫu số, kiểm tra SRM và phân tích ở cấp phù hợp. Nếu randomize theo tenant, nhiều user trong cùng tenant là một cluster chứ không phải các mẫu độc lập. Một thử nghiệm có nhiều event vẫn có thể thiếu số đơn vị độc lập để kết luận. Thiết kế đúng đơn vị từ đầu giúp kết quả A/B phản ánh tác động thật thay vì sai lệch do nhiễm chéo hoặc cách đếm mẫu.
