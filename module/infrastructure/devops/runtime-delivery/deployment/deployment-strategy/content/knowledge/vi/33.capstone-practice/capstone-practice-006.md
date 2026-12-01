# Tách phát hành tính năng bằng feature flag và diễn tập kill switch

> **Chương:** Thực hành tổng hợp  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một bản phát hành phần mềm thường chứa cả thay đổi kỹ thuật lẫn hành vi sản phẩm. Nếu bật hành vi mới ngay khi binary được triển khai, đội vận hành phải xử lý hai rủi ro cùng lúc: phiên bản mới có chạy ổn định không và tính năng mới có hoạt động đúng với người dùng không. Feature flag tách hai quyết định này. Đội phát triển có thể đưa code mới lên production nhưng giữ hành vi mới ở trạng thái tắt; sau khi xác minh runtime, họ mở tính năng cho một cohort nhỏ, quan sát kết quả rồi mở rộng dần.

Kill switch là một loại điều khiển vận hành cho phép tắt nhanh một hành vi hoặc đường xử lý đang gây tác động xấu. Nó có thể giảm blast radius nhanh hơn một lần rollback binary, nhưng không thay thế rollback artifact, khôi phục dữ liệu hoặc sửa dependency. Một kill switch chỉ có giá trị khi ứng dụng đọc được trạng thái của nó, áp dụng đúng phạm vi, có mặc định an toàn và được diễn tập trước.

Bài capstone này kết hợp feature flag với Recreate, Rolling Update, Blue-Green và Canary. Người học sẽ thiết kế flag, triển khai code ở trạng thái off, mở dần hành vi mới, đo SLO và business metric, kích hoạt kill switch trong một tình huống giả lập, xác minh tác động và quyết định có cần rollback phiên bản hay không.

Sau bài học, người học có thể:

- Phân biệt deploy, release và enablement của một tính năng.
- Chọn loại feature flag phù hợp với mục đích và thời hạn sử dụng.
- Thiết kế flag key, targeting rule, evaluation context và safe default.
- Tách kill switch vận hành khỏi release toggle hoặc experiment flag.
- Xác định cách ứng dụng nhận, cache và cập nhật trạng thái flag.
- Phối hợp feature flag với Canary, Rolling Update, Blue-Green và rollback.
- Giữ tương thích API, database, event, cache và session trong giai đoạn mixed-version.
- Thiết lập telemetry để biết ai nhận flag, phiên bản nào chạy và kết quả nghiệp vụ ra sao.
- Diễn tập kill switch, đo thời gian phát hiện/áp dụng và xác minh hệ thống phục hồi.
- Xây dựng runbook, quyền phê duyệt, audit và kế hoạch xóa flag sau khi hoàn tất.

## 1. Deploy, release và enablement là ba sự kiện khác nhau

- **Deploy:** đưa artifact, image hoặc binary tới môi trường chạy.
- **Release:** cho phép một phiên bản hoặc capability tham gia xử lý traffic.
- **Enablement:** bật hành vi mới cho một tập user, tenant, request hoặc workload.

Khi không có feature flag, ba sự kiện này thường xảy ra gần như cùng lúc. Với feature flag, code có thể được deploy trước nhưng hành vi mới vẫn off. Đội vận hành có thời gian kiểm tra image, startup, readiness, dependency và telemetry trước khi mở tính năng.

### 1.1. Vòng đời ví dụ

1. Phát triển code mới sau một flag.
2. Deploy phiên bản mới với flag off.
3. Xác minh các Pod/VM mới Ready, đúng artifact và không làm thay đổi hành vi hiện tại.
4. Bật flag cho internal cohort.
5. Mở flag cho một tỷ lệ nhỏ hoặc một số tenant.
6. Quan sát SLO, business metric và dependency.
7. Mở rộng theo từng stage nếu gate đạt.
8. Nếu có lỗi, tắt flag để giảm tác động.
9. Nếu code hoặc runtime vẫn lỗi, rollback/roll-forward artifact theo kế hoạch.
10. Khi tính năng ổn định, xóa nhánh flag và cấu hình cũ trong một release riêng.

### 1.2. Vì sao tách hai quyết định?

| Tình huống | Chỉ deploy không có flag | Deploy có flag |
|---|---|---|
| Startup thành công nhưng tính năng mới lỗi | Có thể phải rollback toàn artifact | Có thể tắt riêng hành vi mới |
| Cần thử nội bộ trước | Cần môi trường hoặc release riêng | Có thể target internal cohort |
| Cần mở dần theo tenant | Thường cần nhiều deployment/routing rule | Flag có thể điều khiển cohort |
| Cần emergency stop | Có thể cần rollback/redeploy | Kill switch có thể tắt behavior nhanh |
| Code mới chưa được dùng | Vẫn có thể ảnh hưởng nếu code path chạy mặc định | Flag off giúp giữ path cũ, nếu code được thiết kế đúng |

Flag off không tự đảm bảo code mới vô hại. Code vẫn có thể chạy khi khởi tạo, tạo connection, ghi dữ liệu hoặc thay đổi schema. Thiết kế phải bảo đảm side effect được bảo vệ bởi flag hoặc tương thích khi flag off.

## 2. Chọn đúng loại feature flag

Feature flag có nhiều mục đích. Không nên dùng một loại toggle chung cho mọi nhu cầu vì thời hạn, quyền điều khiển và tiêu chí cleanup khác nhau.

| Loại flag | Mục đích | Thời hạn thường gặp | Ví dụ |
|---|---|---|---|
| Release toggle | Ẩn tính năng đang phát triển hoặc mở dần release | Ngắn đến trung hạn | new-checkout-flow |
| Operational kill switch | Tắt hành vi gây tải/lỗi hoặc phụ thuộc không ổn định | Có thể cần giữ lâu, phải có owner | disable-recommendation-enrichment |
| Experiment flag | Phân nhóm để đo tác động sản phẩm | Có thời gian thí nghiệm rõ | checkout-layout-exp |
| Permission/entitlement flag | Kiểm soát quyền hoặc gói tính năng | Dài hạn, gắn với policy | advanced-export-enabled |
| Migration toggle | Chuyển dần giữa implementation/data path | Có thời hạn theo migration | use-new-search-index |

### 2.1. Release toggle

Release toggle cho phép deploy code trước khi công bố tính năng. Khi flag off, ứng dụng tiếp tục xử lý bằng path cũ. Khi flag on, path mới được sử dụng cho cohort đã chọn.

Release toggle nên có owner, ngày tạo, mục tiêu, tiêu chí promotion và hạn xóa. Nếu giữ quá lâu, codebase sẽ có nhiều nhánh điều kiện và khó kiểm thử.

### 2.2. Operational kill switch

Kill switch phục vụ phản ứng sự cố. Nó cần:

- Có tên thể hiện chính xác behavior được tắt.
- Có owner/on-call biết cách kích hoạt.
- Có safe default khi flag service không truy cập được.
- Có thời gian propagation được đo.
- Có audit log cho thay đổi.
- Có dashboard xác minh behavior đã dừng.
- Có runbook và bài diễn tập định kỳ.

Kill switch nên tác động tới một capability hoặc dependency cụ thể. Một nút “disable everything” quá rộng có thể làm mất cả chức năng thiết yếu và khiến việc phục hồi khó hơn.

### 2.3. Experiment flag

Experiment flag cần assignment ổn định để một user/tenant không đổi variant giữa các request. Phải ghi rõ hypothesis, primary metric, guardrail metric, sample size, thời gian kết thúc và quy tắc phân tích. Không dùng experiment flag để bỏ qua kiểm tra an toàn của release.

### 2.4. Permission flag không phải release flag

Quyền truy cập nên được quyết định bởi authorization/entitlement policy có kiểm soát. Không xem feature flag thông thường là cơ chế bảo mật. Client có thể sửa state phía browser hoặc gọi API trực tiếp; server phải xác minh quyền cho mọi thao tác nhạy cảm.

## 3. Thiết kế flag và evaluation context

### 3.1. Quy ước tên

Tên flag nên:

- Mô tả hành vi hoặc capability.
- Ổn định qua các phiên bản code.
- Không chứa tên cá nhân, email hoặc dữ liệu nhạy cảm.
- Tránh tên mơ hồ như new-feature, test-flag hoặc temp.
- Có namespace theo service/domain nếu tổ chức có nhiều team.

Ví dụ:

- checkout.new_payment_orchestration
- catalog.disable_personalized_enrichment
- search.use_v2_index

Tên flag cần dễ hiểu trong dashboard và incident log. Không tái sử dụng cùng key cho mục đích mới sau khi flag cũ đã được xóa.

### 3.2. Evaluation context

Flag engine cần context tối thiểu để đánh giá targeting:

| Field | Mục đích | Lưu ý |
|---|---|---|
| user_id hoặc tenant_id | Cohort ổn định | Dùng identifier nội bộ, hạn chế PII |
| region | Phân vùng traffic | Chuẩn hóa mã region |
| environment | Phân biệt staging/production | Không dùng flag production trong test mà không khai báo |
| service/version | Phân biệt runtime cohort | Gắn release và artifact digest |
| request_type | Target theo operation | Không đưa payload nhạy cảm vào context |
| plan/tier | Phân tầng entitlement/experiment | Xác minh nguồn dữ liệu đáng tin cậy |

Chỉ truyền field thực sự cần cho targeting. Context không được trở thành nơi sao chép toàn bộ hồ sơ người dùng.

### 3.3. Stable assignment

Nếu targeting dựa trên phần trăm, assignment nên ổn định theo một key đã chọn, ví dụ hash của tenant ID kết hợp flag key và salt. Cùng một tenant sẽ ở cùng cohort trong một stage, tránh đổi path giữa các request.

Một cách mô tả đơn giản:

\[
bucket = hash(flagKey, subjectId, salt) \bmod 10000
\]

Nếu bucket nhỏ hơn threshold, subject được đưa vào cohort. Với threshold 100 tương đương 1% trên 10.000 bucket. Cần dùng hash ổn định, phân phối tốt và không thể bị người dùng dễ dàng thao túng. Không dùng random mới cho từng request.

### 3.4. Targeting precedence

Quy tắc có thể gồm:

1. Emergency override/kill switch.
2. Explicit deny hoặc compliance restriction.
3. Explicit allow cho internal/pilot cohort.
4. Region/tenant targeting.
5. Percentage rollout.
6. Default value.

Thứ tự ưu tiên phải được định nghĩa và kiểm thử. Ví dụ, emergency kill switch phải thắng mọi allow rule để tắt behavior khi có sự cố.

### 3.5. Ví dụ cấu hình khái niệm

~~~yaml
flags:
  checkout.new_payment_orchestration:
    type: release
    owner: checkout-team
    default: false
    targeting:
      environments:
        staging: true
        production:
          allow_tenants:
            - internal-pilot
          percentage: 1
    expires_on: 2027-02-15

  catalog.disable_personalized_enrichment:
    type: operational-kill-switch
    owner: catalog-oncall
    default: false
    semantics:
      when_true: skip_personalized_enrichment
    emergency_override: true
~~~

Đây là ví dụ schema khái niệm, không phải định dạng chuẩn của một vendor. Với kill switch mang tên disable-..., giá trị true có nghĩa tắt phần enrichment; cần ghi semantics rõ để tránh nhầm chiều true/false. Giá trị default false trong cấu hình là trạng thái vận hành bình thường khi chưa kích hoạt kill switch. Giá trị fallback truyền vào SDK khi không thể evaluate có thể là true để tắt enrichment theo hướng an toàn; hai giá trị có vai trò khác nhau. Tên flag và giá trị phải nhất quán trong code, dashboard và runbook.

## 4. Evaluation trong ứng dụng

### 4.1. Đánh giá ở server-side

Với logic ảnh hưởng dữ liệu hoặc quyền, đánh giá flag ở server. Server nhận context đáng tin cậy, áp dụng policy và kiểm tra authorization độc lập.

Mẫu giả mã:

~~~text
function handleCheckout(request):
    context = trustedContext(
        tenantId = authenticatedTenant(request),
        region = servingRegion(),
        environment = runtimeEnvironment(),
        release = currentRelease()
    )

    enabled = flags.evaluate(
        key = "checkout.new_payment_orchestration",
        context = context,
        default = false
    )

    if enabled:
        return checkoutV2.execute(request)

    return checkoutV1.execute(request)
~~~

Hai implementation cần có contract tương thích về input/output, lỗi và side effect trong giai đoạn mixed-version. Nếu không thể bảo đảm, dùng API adapter hoặc rollout dependency theo thứ tự.

### 4.2. Đánh giá ở client-side

Client-side flag có thể điều khiển UI hoặc trải nghiệm không nhạy cảm. Không gửi secret hoặc rule bảo mật xuống client. API server vẫn phải kiểm tra quyền và feature availability; việc ẩn nút trên UI không phải authorization.

### 4.3. Không gọi flag service trên mỗi request nếu không cần

Một request path quan trọng không nên phụ thuộc vào network round trip tới flag service cho từng evaluation nếu latency/availability không cho phép. SDK thường giữ snapshot/cache hoặc nhận cập nhật qua stream/polling. Cần thiết kế:

- Startup behavior khi chưa tải được config.
- Cache TTL và thời gian tối đa dùng snapshot cũ.
- Cập nhật state khi flag thay đổi.
- Behavior khi stream/polling mất kết nối.
- Khả năng quan sát config version và last refresh time.
- Giới hạn số lần retry để tránh tạo retry storm.

### 4.4. Fail-open hay fail-closed?

Không có một mặc định đúng cho mọi flag. Chọn theo tác động:

| Flag behavior | Khi không đọc được flag service | Mặc định thường cân nhắc |
|---|---|---|
| Tính năng mới chưa được kiểm chứng | Không bật ngoài cohort đã xác minh | Fail closed về path cũ |
| Kill switch tắt enrichment tùy chọn | Không được mất khả năng tắt khi dependency lỗi | Local cached override hoặc safe fallback |
| Permission/authorization | Không thể xác minh quyền | Fail closed; dùng authorization service |
| UI experiment | Không có assignment mới | Giữ assignment/cache hoặc variant mặc định |
| Payment/write path | Flag service unavailable | Dùng path đã được xác minh; không tự bật path mới |

Đối với kill switch, nếu trạng thái off/on chỉ có ở control plane và SDK mất kết nối, ứng dụng có thể tiếp tục dùng snapshot cũ. Vì vậy phải có cơ chế emergency local override hoặc fallback phù hợp với mức rủi ro. Không tuyên bố kill switch “luôn tức thời” nếu propagation phụ thuộc polling/cache.

### 4.5. Snapshot và config version

Mỗi evaluation nên có thể truy vết được:

- Flag key và value đã áp dụng.
- Config revision/version.
- Evaluation reason hoặc rule đã match.
- Subject/cohort ở dạng identifier đã giảm nhạy cảm.
- Runtime release và region.
- Timestamp của lần refresh gần nhất.

Không ghi toàn bộ evaluation context hoặc secret vào log. Gắn sampling và cardinality control để tránh tạo metric label theo user ID.

## 5. Kill switch cần tắt chính xác điều gì?

Kill switch phải chỉ rõ behavior được vô hiệu hóa và behavior nào vẫn tiếp tục.

Ví dụ, tắt recommendation enrichment:

- Ngừng gọi service enrichment.
- Trả về kết quả catalog cơ bản.
- Giữ luồng đọc sản phẩm hoạt động.
- Không xóa cache hoặc dữ liệu recommendation.
- Không tắt toàn bộ catalog API.

Ví dụ, tắt payment provider mới:

- Ngừng route giao dịch mới tới provider mới.
- Chọn provider fallback đã được kiểm chứng nếu policy cho phép.
- Không tự retry giao dịch đã có trạng thái unknown sang provider khác nếu có nguy cơ charge trùng.
- Giữ idempotency key và reconciliation cho transaction đang xử lý.

### 5.1. Kill switch không phải circuit breaker

| Cơ chế | Mục đích | Phạm vi |
|---|---|---|
| Feature kill switch | Operator chủ động vô hiệu hóa behavior | Theo flag/cohort/service/region |
| Circuit breaker | Tự động ngừng gọi dependency khi lỗi vượt điều kiện | Theo dependency và cửa sổ quan sát |
| Rate limiter | Giới hạn tốc độ request | Theo identity/route/resource |
| Load shedding | Từ chối hoặc bỏ workload ít ưu tiên khi quá tải | Theo priority/capacity |
| Rollback | Chuyển artifact/config về phiên bản trước hoặc sửa tiến | Theo release |

Các cơ chế có thể phối hợp. Kill switch có thể buộc ứng dụng bỏ qua dependency; circuit breaker tự mở khi dependency timeout; rate limiter và load shedding giữ tải trong capacity. Không thay thế một cơ chế bằng cơ chế khác nếu failure mode khác nhau.

### 5.2. Side effect không thể đảo ngược

Tắt flag không hoàn tác:

- Payment đã được gửi.
- Email/SMS đã phát.
- Event đã publish.
- Record đã ghi.
- Migration đã chạy.
- Cache key đã đổi.
- External job đã được tạo.

Với side effect, cần idempotency, deduplication, outbox/inbox, reconciliation hoặc compensation workflow. Kill switch chỉ ngăn hành vi tiếp tục sau thời điểm áp dụng; nó không xóa lịch sử đã xảy ra.

### 5.3. Phạm vi điều khiển

Thiết kế rõ kill switch có scope nào:

- Toàn service.
- Một region.
- Một tenant/cohort.
- Một operation hoặc dependency.
- Một loại background job.

Ưu tiên scope nhỏ nhất đủ giảm rủi ro. Nếu incident có dấu hiệu toàn cục hoặc data corruption, mở rộng phạm vi theo incident commander.

## 6. Phối hợp feature flag với chiến lược triển khai

Feature flag điều khiển behavior; deployment strategy điều khiển cách binary/instance được đưa vào fleet. Hai lớp phải có kế hoạch riêng nhưng cùng release record.

### 6.1. Recreate

Recreate dừng phiên bản cũ rồi tạo phiên bản mới. Flag vẫn hữu ích:

- Deploy code mới với flag off để tránh kích hoạt behavior chưa kiểm chứng.
- Sau khi toàn bộ instance mới Ready, xác minh runtime/config.
- Bật flag trong một cohort nhỏ nếu routing cho phép.
- Nếu behavior lỗi, tắt flag; nếu binary/runtime lỗi, cần rollback artifact.

Recreate có thể tạo downtime hoặc mất capacity trong lúc thay thế. Feature flag không khắc phục downtime do không có instance phục vụ.

### 6.2. Rolling Update

Trong Rolling Update, version cũ và mới cùng tồn tại một thời gian:

- Code mới phải tương thích với request/data từ version cũ.
- Flag off giúp version mới tiếp tục path cũ trong khi rollout hoàn tất.
- Chỉ bật flag sau khi số replica mới Ready/Available và runtime release được xác minh.
- Nếu flag on gây regression, tắt behavior trước và giữ deployment nếu binary vẫn ổn định.
- Nếu binary có lỗi, rollback/roll-forward theo compatibility.

### 6.3. Blue-Green

Blue-Green có hai môi trường chạy song song:

- Deploy green với flag off.
- Chạy smoke/synthetic test trên green.
- Chuyển một phần traffic hoặc internal cohort tới green.
- Mở flag theo cohort sau khi xác minh routing.
- Khi cutover, kiểm tra cả artifact version lẫn flag config.
- Nếu behavior lỗi, tắt flag; nếu green không khỏe, chuyển traffic về blue.

Blue-Green chỉ rollback nhanh nếu blue còn chạy, còn capacity và tương thích với dữ liệu/config đã thay đổi.

### 6.4. Canary

Canary thường có hai trục độc lập:

1. Tỷ lệ traffic vào candidate artifact.
2. Tỷ lệ cohort được bật feature flag.

Ví dụ candidate artifact nhận 10% traffic nhưng feature flag chỉ bật cho 20% request trong candidate cohort. Tỷ lệ exposure toàn hệ thống lý thuyết khoảng 2% nếu routing độc lập và request mix đồng đều. Trong thực tế cần đo actual exposure, vì tenant/session affinity và request distribution có thể làm lệch.

Không đồng thời tăng cả hai trục nếu muốn xác định nguyên nhân regression. Tăng candidate traffic trước khi mở feature, hoặc mở feature trong một cohort ổn định trên candidate, rồi mới tăng chiều còn lại.

### 6.5. Bảng quyết định

| Chiến lược | Vai trò deployment | Vai trò feature flag | Khi lỗi |
|---|---|---|---|
| Recreate | Thay toàn bộ instance | Giữ behavior mới off trong lúc xác minh | Tắt flag nếu behavior lỗi; rollback nếu binary lỗi |
| Rolling Update | Thay theo batch | Tách enablement khỏi mixed-version rollout | Pause rollout, tắt flag, hoặc rollback theo nguyên nhân |
| Blue-Green | Chuẩn bị fleet mới song song | Test green và mở behavior theo cohort | Chuyển traffic về blue hoặc tắt behavior |
| Canary | Tăng exposure candidate dần | Điều khiển behavior độc lập với candidate traffic | Giảm weight/disable flag; rollback nếu cần |

## 7. Tương thích trong giai đoạn nhiều version cùng chạy

Feature flag có thể giữ path cũ và mới trong cùng binary, nhưng không tự bảo đảm các version khác nhau tương thích với nhau.

### 7.1. API contract

- Request/response field mới nên có default hoặc optional trong giai đoạn chuyển tiếp.
- Consumer cũ không được crash khi gặp field mới nếu contract cho phép mở rộng.
- Không đổi ý nghĩa field hiện có khi version cũ còn chạy.
- Version mới phải xử lý request do client/gateway cũ gửi.
- Contract test phải chạy với cả hai version.

### 7.2. Database expand-and-contract

1. Expand schema theo cách code cũ và mới cùng hoạt động.
2. Deploy code có khả năng đọc schema cũ/mới.
3. Chạy dual-read hoặc dual-write có kiểm soát nếu cần.
4. Canary feature path và so sánh dữ liệu.
5. Chờ mọi consumer cũ được loại bỏ.
6. Contract schema ở release riêng sau khi xác minh không còn dependency.

Tắt flag không đảo ngược migration. Rollback code cũ chỉ an toàn nếu schema và record do version mới tạo vẫn đọc được.

### 7.3. Event và queue

- Producer mới phải phát message tương thích consumer cũ trong mixed-version window.
- Consumer mới cần đọc được message cũ còn trong queue.
- Version schema được ghi rõ và kiểm tra tại boundary.
- Idempotency key không thay đổi giữa hai path.
- Kill switch có thể ngừng publish loại event mới nhưng phải xử lý event đã publish.

### 7.4. Cache và session

Nếu flag thay đổi format cache/session:

- Dùng versioned key hoặc backward-compatible serialization.
- Xác định TTL và invalidation.
- Tránh stable/candidate ghi đè dữ liệu không tương thích.
- Kiểm tra session sticky khi user đổi cohort.
- Có fallback nếu cache miss hoặc state không đọc được.

### 7.5. Feature flag và migration toggle

Một migration toggle chuyển traffic giữa hai data path cần có:

- Nguồn dữ liệu chuẩn (source of truth).
- Cơ chế dual-write/replication và reconciliation.
- So sánh dữ liệu theo key/range.
- Quy tắc xử lý conflict.
- Ngưỡng cho phép chuyển read path.
- Kế hoạch dừng dual-write và cleanup.

Không bật migration flag chỉ vì request success rate xanh. Cần kiểm tra tính đúng đắn dữ liệu.

## 8. Telemetry cho feature flag và kill switch

Khi điều tra incident, cần biết behavior nào đã được thực thi trên request nào và bởi release/config revision nào.

### 8.1. Metric vận hành

- Flag evaluation count theo key/value/reason.
- Flag config version và thời điểm refresh.
- Candidate/stable request share.
- Kill switch activation timestamp và propagation delay.
- Số instance đã nhận config mới.
- SDK refresh error/cache age.
- Error/timeout/latency theo flag state.
- Dependency call count và failure theo behavior.

### 8.2. Business metric

- Transaction success/failure.
- Payment authorization/capture/reconciliation.
- Checkout completion.
- Search/catalog result success.
- Queue completion/age.
- Duplicate operation và compensation count.
- Customer-impacting fallback rate.

Không chỉ dùng HTTP 200 làm tiêu chí thành công. Một API có thể trả 200 với fallback rỗng hoặc bỏ qua thao tác quan trọng.

### 8.3. Correlation

Gắn release ID, artifact digest, config revision, flag key/state, region và cohort vào trace/log context ở mức phù hợp. Tránh gắn raw user ID làm metric label có cardinality cao. Có thể dùng hashed/coarsened cohort ID cho phân tích.

### 8.4. Dashboard tối thiểu

1. Flag state hiện tại theo environment/region.
2. Tỷ lệ instance đã nhận config revision mới.
3. Actual feature exposure.
4. Error/latency/business success theo enabled/disabled.
5. Dependency call rate, timeout và circuit breaker state.
6. Kill switch activation và propagation time.
7. Cache age/refresh error.
8. SLO/error budget và incident annotation.

## 9. Quality gate trước khi mở tính năng

### 9.1. Deployment gate

- Artifact digest đúng.
- Tất cả target cần thiết Ready/Available.
- Startup/readiness và synthetic test đạt.
- CPU/memory/network/disk có headroom.
- Config/secret revision đúng.
- Không có rollout condition hoặc unhealthy target chưa giải thích.

### 9.2. Flag gate

- Flag off path đã được kiểm thử.
- Flag on path đã được kiểm thử ở staging.
- Targeting rule và default đúng.
- Emergency override thắng allow rule.
- SDK cache/refresh và failure behavior được kiểm thử.
- Audit log và owner được xác định.

### 9.3. Business gate

- Business success không regression so với control.
- Data invariant và idempotency đạt.
- Side effect và reconciliation hoạt động.
- Dependency capacity không vượt threshold.
- Sample size và bake window đủ.

### 9.4. Promotion rule

Chỉ promote khi cả ba gate đạt. Nếu deployment gate pass nhưng business gate fail, tắt feature flag hoặc giữ cohort ở mức hiện tại. Nếu deployment gate fail, không mở feature chỉ để “thử thêm” vì runtime chưa được xác minh.

## 10. Kill switch propagation và độ tin cậy

Kill switch chỉ hiệu quả khi tất cả instance xử lý behavior đều nhận và áp dụng trạng thái mới trong thời gian chấp nhận được.

### 10.1. Các đường cập nhật phổ biến

| Cơ chế | Đặc điểm | Rủi ro cần kiểm tra |
|---|---|---|
| Polling | SDK hỏi config theo chu kỳ | Có độ trễ tối đa gần chu kỳ polling cộng network/retry |
| Push/stream | Server gửi event cập nhật | Mất kết nối, reconnect, duplicate/out-of-order event |
| Local snapshot | Ứng dụng đọc file/config local | Cần phân phối, reload và xác minh revision |
| Central config API | Runtime đọc từ control plane | Control plane outage và cache behavior |

Không giả định push luôn tức thời hoặc polling luôn chậm. Đo thời gian thực tế từ lúc operator kích hoạt tới lúc từng instance áp dụng.

### 10.2. Propagation budget

Thời gian tắt behavior có thể gồm:

\[
T_{disable}=T_{operator}+T_{control-plane}+T_{delivery}+T_{evaluation}+T_{inflight}
\]

Trong đó:

- \(T_{operator}\): thời gian nhận biết và thực hiện thao tác.
- \(T_{control-plane}\): thời gian lưu/publish thay đổi.
- \(T_{delivery}\): thời gian config tới các instance.
- \(T_{evaluation}\): thời gian ứng dụng bắt đầu dùng state mới.
- \(T_{inflight}\): thời gian request/job đang chạy hoàn tất hoặc bị cancel an toàn.

Đo riêng từng thành phần trong drill. Nếu request dài hoặc job không thể cancel, thời gian dừng side effect có thể lớn hơn propagation của flag.

### 10.3. Stale cache

Nếu SDK tiếp tục dùng cache khi không kết nối flag service, cần biết:

- Cache có TTL bao lâu.
- Sau TTL có giữ state cũ hay chuyển default.
- Có local emergency override không.
- Operator có thể xác minh instance nào đang stale không.
- Restart ứng dụng có làm mất override không.

Với kill switch quan trọng, cân nhắc local fallback độc lập với control plane chính. Thiết kế phải tránh tạo một điểm lỗi duy nhất cho thao tác emergency.

### 10.4. Out-of-order và concurrent update

Config revision nên có sequence/version tăng đơn điệu. Instance không nên áp dụng revision cũ sau revision mới. Nếu nhiều operator thay đổi cùng flag, cần optimistic concurrency/version check hoặc lock/audit để tránh ghi đè.

### 10.5. Kill switch khi control plane hỏng

Nếu flag service không truy cập được:

- Dùng cached state theo policy đã định.
- Với behavior nguy hiểm, local override có thể buộc tắt.
- Ghi nhận trạng thái stale và cảnh báo.
- Không báo “đã tắt toàn fleet” nếu chưa xác minh từng cohort/instance.
- Nếu không thể xác minh, giới hạn traffic hoặc dừng path theo runbook.

## 11. Bảo mật và quản trị flag

Flag có thể điều khiển payment, data path hoặc feature entitlement; quyền thay đổi flag cần được bảo vệ như một thao tác production.

### 11.1. RBAC

- Developer có thể tạo flag trong môi trường dev/staging.
- Release owner có quyền promote theo quy trình.
- On-call có quyền kích hoạt kill switch được chỉ định.
- Thay đổi permission/entitlement cần owner policy/security.
- Global emergency action cần audit và thông báo theo incident process.

Vai trò cụ thể tùy tổ chức; không để mọi người có quyền sửa mọi flag production.

### 11.2. Audit log

Ghi:

- Ai thay đổi.
- Flag key và environment.
- Giá trị/rule trước và sau.
- Scope/cohort/region.
- Timestamp và reason/ticket.
- Config revision.
- Người phê duyệt nếu cần.
- Kết quả xác minh sau thay đổi.

### 11.3. Secret và PII

Không lưu secret, token, credential hoặc raw PII trong flag value/targeting rule. Dùng reference tới secret manager khi cần và giữ quyền truy cập riêng. Hạn chế export targeting data.

### 11.4. Emergency action

Kill switch cần đường thao tác đơn giản, ít phụ thuộc và có xác nhận scope. Với global kill switch, yêu cầu double-check hoặc approval theo mức rủi ro. Với incident đang gây tác động nghiêm trọng, quy trình emergency có thể cho phép on-call action ngay nhưng vẫn phải audit sau đó.

## 12. Diễn tập kill switch

Diễn tập phải chứng minh được cả thao tác điều khiển lẫn kết quả behavior. Một lần đổi flag trên dashboard mà không quan sát ứng dụng không phải là drill hoàn chỉnh.

### 12.1. Mục tiêu drill

- Đo thời gian từ quyết định tới khi flag state được publish.
- Đo propagation tới từng region/instance.
- Xác minh behavior mới thực sự dừng.
- Xác minh fallback path còn hoạt động.
- Đo tác động tới latency, error, throughput và business success.
- Kiểm tra flag service outage/stale cache behavior.
- Xác minh operator có thể khôi phục trạng thái bình thường.

### 12.2. Chuẩn bị

1. Chọn staging hoặc một cohort production đã được phê duyệt cho game day.
2. Chọn một behavior có fallback an toàn.
3. Xác định owner, observer và người có quyền dừng drill.
4. Ghi baseline SLO/business metric.
5. Xác minh rollback/compensation và test data.
6. Đặt hard stop cho error, latency và dependency saturation.
7. Thông báo change window và phạm vi tác động theo quy trình.

### 12.3. Thực hiện

1. Deploy candidate với feature flag off.
2. Xác minh runtime release và flag config revision.
3. Mở flag cho cohort nhỏ.
4. Xác minh actual exposure và metric.
5. Kích hoạt kill switch.
6. Ghi timestamp thao tác và timestamp từng instance áp dụng.
7. Xác minh behavior mới ngừng được gọi/ghi/publish.
8. Xác minh fallback path và business success.
9. Kiểm tra request/job đang in-flight.
10. Khôi phục flag theo change plan nếu drill yêu cầu.
11. Kiểm tra cache, stale state, audit và dashboard.
12. Viết report và action items.

### 12.4. Kịch bản drill

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| KS-01 | Kill switch bình thường | Candidate behavior dừng trong propagation budget |
| KS-02 | Một region mất kết nối flag service | Region báo stale; local fallback đúng policy |
| KS-03 | Một instance không nhận config update | Phát hiện instance stale và cô lập/khắc phục |
| KS-04 | Request đang chạy khi tắt flag | In-flight request hoàn tất/cancel theo contract |
| KS-05 | Retry storm sau khi tắt dependency path | Retry budget/circuit breaker ngăn khuếch đại tải |
| KS-06 | Operator bật nhầm scope | RBAC/approval/confirmation ngăn hoặc audit được thao tác |
| KS-07 | Candidate ghi dữ liệu trước khi kill | Reconciliation/compensation xử lý side effect |
| KS-08 | Control plane không khả dụng | Local override hoặc fallback theo policy hoạt động |

Không cần diễn tập mọi kịch bản cùng lúc. Bắt đầu với KS-01, sau đó tăng độ phức tạp trong môi trường kiểm soát.

## 13. Ví dụ cấu trúc code và cấu hình

### 13.1. Feature decision trong application service

~~~typescript
type CheckoutContext = {
  tenantId: string;
  region: string;
  releaseId: string;
};

async function createCheckout(
  request: CheckoutRequest,
  context: CheckoutContext
): Promise<CheckoutResult> {
  const newFlowEnabled = await flagClient.evaluateBoolean(
    "checkout.new_payment_orchestration",
    context,
    true
  );

  if (!newFlowEnabled) {
    return checkoutV1.create(request, context);
  }

  return checkoutV2.create(request, context);
}
~~~

Đây là ví dụ API giả định của SDK. Trong implementation thật, tránh await network call tới flag service trên mỗi request; SDK nên dùng evaluation cache/snapshot theo thiết kế. Nếu evaluate trả lỗi, default false ở đây chỉ phù hợp khi path cũ đã được xác minh.

### 13.2. Kill switch ở dependency boundary

~~~typescript
async function enrichCatalogItem(item: CatalogItem): Promise<EnrichedItem> {
  const disabled = await flagClient.evaluateBoolean(
    "catalog.disable_personalized_enrichment",
    runtimeContext(),
    true
  );

  if (disabled) {
    return catalogFallback.withoutPersonalizedData(item);
  }

  try {
    return await recommendationClient.enrich(item);
  } catch (error) {
    metrics.increment("recommendation_enrichment_failure");
    return catalogFallback.withoutPersonalizedData(item);
  }
}
~~~

Kill switch tắt enrichment tùy chọn, còn catalog cơ bản vẫn hoạt động. Trong ví dụ này, fallback true khi SDK không thể evaluate sẽ bỏ qua enrichment; khi SDK nhận được cấu hình bình thường false thì enrichment hoạt động. Circuit breaker/retry policy vẫn cần thiết cho lỗi dependency; kill switch không thay thế timeout hoặc circuit breaker.

### 13.3. Emergency local override

Một ứng dụng có thể hỗ trợ local override được bảo vệ bởi quyền vận hành và lưu audit. Ví dụ khái niệm:

~~~yaml
emergency_overrides:
  catalog.disable_personalized_enrichment:
    forced_value: true
    scope: region-a
    reason: incident-1234
    expires_at: 2026-11-30T18:00:00Z
    approved_by: oncall-lead
~~~

Đây là định dạng minh họa. Local override phải có expiry, owner và cơ chế xóa sau incident. Không đặt secret trong file và không cho process không đáng tin cậy sửa override.

### 13.4. Kubernetes và cloud

Feature flag có thể được phân phối qua SDK/control plane, config snapshot, sidecar hoặc config service. Kubernetes ConfigMap/Secret chỉ là một cách phân phối cấu hình; cập nhật file/env không đồng nghĩa ứng dụng tự reload. Cần xác minh:

- Cách config được mount/refresh.
- Ứng dụng có watch/reload hay cần restart.
- Rollout restart có làm tăng blast radius không.
- Config revision được gắn vào telemetry.
- RBAC và encryption của secret.

Trên VM/cloud, kiểm tra agent, local cache, config file reload, service restart policy và instance refresh. Không giả định flag change sẽ tự động tới mọi instance chỉ vì control plane đã lưu giá trị mới.

## 14. Quản lý vòng đời flag

Flag tồn tại lâu sẽ tạo technical debt và tăng số đường code cần test.

### 14.1. Metadata bắt buộc

Mỗi flag nên có:

- Key và mô tả behavior.
- Loại flag.
- Owner/team.
- Ngày tạo và ngày hết hạn dự kiến.
- Default theo environment.
- Targeting rule và precedence.
- Safe fallback.
- Runbook nếu là kill switch.
- Dashboard/metric liên quan.
- Ticket hoặc mục tiêu release.

### 14.2. Cleanup

Khi tính năng đã ổn định:

1. Xác nhận rollout hoàn tất ở mọi region.
2. Xác nhận không còn version cũ hoặc consumer cũ.
3. Chọn behavior mặc định chính thức.
4. Xóa nhánh code không còn dùng.
5. Xóa targeting rule và flag config.
6. Xóa dashboard/alert tạm nếu không còn cần.
7. Giữ audit history theo retention policy.
8. Chạy test và deploy cleanup.

Operational kill switch có thể cần tồn tại lâu hơn release toggle. Vẫn cần owner, review định kỳ và test khả năng hoạt động.

### 14.3. Tránh flag combination explosion

Nếu có \(n\) flag boolean độc lập, số tổ hợp lý thuyết là \(2^n\). Với 8 flag có thể có 256 tổ hợp. Không phải tổ hợp nào cũng cần test đầy đủ, nhưng phải xác định dependency/conflict giữa flag.

Ưu tiên:

- Test từng flag on/off.
- Test các tổ hợp có tương tác.
- Test default và failure mode của SDK.
- Test emergency override precedence.
- Test version cũ/mới với flag state tương ứng.
- Giới hạn số flag đồng thời trên một request path.

## 15. Runbook khi cần tắt tính năng mới

### 15.1. Triage

1. Xác định release ID, artifact digest, flag key và config revision.
2. Xác định region/cohort nào đang bật behavior.
3. Kiểm tra SLO, business metric, dependency và actual exposure.
4. Xác định lỗi nằm ở behavior mới, binary/runtime hay dependency.
5. Kiểm tra stable/fallback capacity trước khi tắt hoặc chuyển traffic.

### 15.2. Kích hoạt kill switch

1. Chọn scope nhỏ nhất đủ giảm tác động.
2. Ghi incident/reason và người thao tác.
3. Đặt kill switch theo runbook.
4. Xác minh config revision đã publish.
5. Xác minh instance/region đã nhận state mới.
6. Xác minh candidate behavior/dependency call đã giảm về mức mong đợi.
7. Theo dõi error, latency, business success và fallback path.

### 15.3. Quyết định sau khi tắt flag

| Quan sát sau kill switch | Hành động |
|---|---|
| SLO phục hồi, binary ổn định, fallback đúng | Giữ flag off, điều tra và sửa behavior |
| SLO không phục hồi, process/runtime vẫn lỗi | Pause rollout và cân nhắc rollback/roll-forward |
| Stable/fallback quá tải | Pre-scale, giới hạn load hoặc điều phối failback |
| Side effect đã xảy ra | Reconcile/compensate; không coi kill switch là undo |
| Một số instance vẫn bật behavior | Cô lập instance stale, kiểm tra SDK/config propagation |
| Flag service không khả dụng | Dùng local override/fallback và xác minh từng scope |

### 15.4. Khôi phục tính năng

Không bật lại chỉ vì metric trở về bình thường. Cần:

- Root cause đã được xác định.
- Fix đã được kiểm thử.
- Data/side effect đã reconcile.
- Capacity và dependency đủ.
- Canary cohort được xác định.
- Owner phê duyệt và bake window mới được đặt.

## 16. Capstone lab: triển khai checkout V2 và diễn tập kill switch

Thực hiện trong staging hoặc môi trường mô phỏng có dữ liệu thử nghiệm. Không kích hoạt thanh toán thật hoặc thay đổi production flag khi chưa có phê duyệt và runbook.

### 16.1. Bối cảnh

Một hệ thống checkout hiện dùng V1. Đội phát triển xây dựng V2 để gọi payment orchestration mới. V2 có thể tăng latency hoặc tạo lỗi ở một số provider. Mục tiêu là deploy V2, thử nội bộ, mở dần traffic, và có thể tắt V2 nhanh khi tỷ lệ lỗi tăng.

Giả định:

- 8 instance phục vụ 2.400 request/giây.
- Sustainable capacity của mỗi instance là 500 request/giây tại SLO.
- Checkout V1 đang hoạt động ổn định.
- V2 được deploy cùng binary nhưng mặc định flag off.
- Payment provider mới là dependency có thể bị tắt riêng.
- Stable path có đủ capacity cho 100% traffic, cần xác minh trong test.

Capacity sơ bộ của fleet là 8 × 500 = 4.000 req/s; offered load 2.400 req/s tương đương 60% tổng sustainable capacity. Nếu drain một instance, 7 instance còn lại có capacity 3.500 req/s và utilization xấp xỉ 68,6%. Nếu drain hai instance, utilization lên 80%. Nếu cần chịu thêm một instance failure khi đã drain một máy, chỉ còn 6 instance và utilization cũng lên 80%. Với rollout target 75% và yêu cầu N+1, cần pre-scale hoặc giảm offered load trước khi thực hiện batch đó.

### 16.2. Thiết kế flag

Tạo hai flag:

1. checkout.new_payment_orchestration — release toggle, mặc định false.
2. checkout.disable_provider_v2 — operational kill switch, khi true thì không gửi giao dịch mới tới provider V2.

Định nghĩa precedence: kill switch thắng release toggle và targeting allow rule. Nếu kill switch true, không request mới nào được gửi tới provider V2. Giao dịch đã gửi phải được reconciliation theo transaction state.

### 16.3. Chuẩn bị tương thích

- V1 và V2 dùng chung request/response contract.
- Database schema được expand trước, chưa xóa field V1 cần.
- Idempotency key giống nhau qua hai path.
- Event schema tương thích consumer cũ.
- V2 không tự chạy migration phá vỡ trong startup.
- Cache/session format có backward compatibility.
- Rollback V1 đã được thử với record do V2 tạo trong staging.

### 16.4. Deploy với flag off

1. Pin image digest và config revision.
2. Deploy theo Rolling Update với batch nhỏ.
3. Xác minh Pod/VM mới Ready/Available.
4. Xác minh runtime digest và flag state off.
5. Chạy smoke test cho V1 path.
6. Theo dõi SLO khi V2 code đã có mặt nhưng chưa enable.

Nếu SLO xấu ngay khi flag off, điều tra code startup, initialization hoặc side effect ngoài nhánh flag. Không bật V2 để tìm hiểu nguyên nhân.

### 16.5. Mở cohort và tăng traffic

Stage minh họa:

| Stage | Artifact rollout scope | Feature behavior exposure | Gate |
|---|---:|---:|---|
| 0 | 100% fleet đã deploy | 0% (off) | V1 ổn định, V2 off path đúng |
| 1 | 100% fleet đã deploy | Internal cohort | Smoke/business test đạt |
| 2 | 100% fleet đã deploy | 1% request/tenant cohort | Sample và SLO đạt |
| 3 | 100% fleet đã deploy | 5% | Dependency/capacity còn headroom |
| 4 | 100% fleet đã deploy | 20% | Business success không regression |
| 5 | 100% fleet đã deploy | 50% | Bake window và failback capacity đạt |
| 6 | 100% fleet đã deploy | 100% | Campaign gate và owner phê duyệt |

Trong capstone này, artifact đã được deploy toàn fleet ở stage 0, nên các stage sau chỉ tăng feature exposure. Bảng không mô tả tỷ lệ Pod mới. Nếu tổ chức chọn Canary artifact riêng, phải theo dõi hai trục độc lập: tỷ lệ request tới artifact candidate và tỷ lệ behavior được bật bên trong candidate cohort.

### 16.6. Diễn tập sự cố

Trong staging, mô phỏng provider V2 tăng timeout và error:

1. Tăng fault injection ở mức đã định.
2. Quan sát provider call rate, timeout, checkout success và p99.
3. Khi hard threshold vi phạm, on-call kích hoạt checkout.disable_provider_v2.
4. Xác minh config revision và propagation tới 8 instance.
5. Xác minh request mới không còn gọi provider V2.
6. Kiểm tra request in-flight và transaction unknown.
7. Xác minh V1 fallback xử lý request mới.
8. Theo dõi checkout success, retry, duplicate payment và reconciliation.
9. Nếu SLO phục hồi, giữ V2 off và tạo incident follow-up.
10. Nếu SLO không phục hồi, đánh giá rollback/roll-forward binary và dependency.

### 16.7. Bảng ghi nhận drill

| Mốc | Timestamp | Bằng chứng |
|---|---|---|
| Alert bắt đầu | … | Error/latency/provider metric |
| On-call nhận incident | … | Incident log |
| Kill switch được yêu cầu | … | Operator audit |
| Config publish | … | Config revision |
| Instance cuối cùng áp dụng | … | SDK refresh/runtime metric |
| Provider V2 call rate về mức mục tiêu | … | Dependency metric |
| Checkout success phục hồi | … | Business dashboard |
| Quyết định rollback/giữ flag off | … | Decision log |

Tính:

\[
T_{response}=T_{kill-request}-T_{alert}
\]

\[
T_{propagation}=T_{last-instance-applied}-T_{config-published}
\]

\[
T_{recovery}=T_{business-recovered}-T_{kill-request}
\]

Các mốc phải dùng cùng timezone và event timestamp. Nếu telemetry trễ, ghi cả event time và ingestion time.

### 16.8. Tình huống mở rộng

Chọn ít nhất hai tình huống:

- Một instance không nhận config update và tiếp tục gọi provider V2.
- Flag service mất kết nối nhưng SDK còn snapshot cũ.
- Stable V1 thiếu capacity khi toàn bộ traffic quay về.
- Transaction đã gửi tới provider nhưng response timeout, trạng thái thanh toán unknown.
- Kill switch bị bật nhầm ở toàn bộ region.
- Candidate artifact có lỗi dù feature flag off.
- Region B có latency cao hơn, propagation chậm hơn region A.

Với mỗi tình huống, ghi nguyên nhân, evidence, action, blast radius, thời gian phục hồi và prevention.

## 17. Deliverables và rubric đánh giá

### 17.1. Deliverables

Người học nộp:

1. Sơ đồ deploy/release/enablement và các thành phần điều khiển flag.
2. Flag catalog gồm key, type, owner, default, scope, expiry và safe fallback.
3. Targeting rule và precedence.
4. Deployment manifest hoặc release plan cho Kubernetes/cloud.
5. Compatibility matrix cho API, DB, event, cache và session.
6. Dashboard/metric design theo release, flag state, cohort và region.
7. Kill switch runbook và emergency override procedure.
8. Drill report với timestamps, propagation, business recovery và evidence.
9. Quyết định giữ flag off, promote, rollback hay roll-forward.
10. Cleanup plan và owner cho các flag sau release.

### 17.2. Rubric

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Flag design | 15% | Loại, key, owner, default và scope rõ |
| Deployment strategy | 15% | Tách runtime release khỏi feature enablement |
| Compatibility | 15% | Có kế hoạch API/DB/event/cache/session cho mixed-version |
| Observability/gates | 15% | Đo actual exposure, SLO, business outcome và dependency |
| Kill switch | 20% | Tắt đúng behavior, propagation được đo và fallback được xác minh |
| Incident decision | 10% | Phân biệt flag disable với rollback artifact/data |
| Governance/cleanup | 10% | RBAC, audit, expiry và cleanup có owner |

### 17.3. Mức chưa đạt

- Dùng client-side flag làm cơ chế authorization.
- Không có safe default hoặc không biết behavior khi flag service outage.
- Không xác minh tất cả instance đã nhận kill switch.
- Cho rằng tắt flag sẽ hoàn tác payment/event/data đã ghi.
- Không kiểm tra stable capacity trước failback.
- Chỉ xem HTTP status, bỏ qua business success.
- Không pin artifact/config revision.
- Không có owner hoặc audit cho emergency action.

## 18. Checklist production trước khi bật feature

- [ ] Binary đã deploy và runtime version/digest được xác minh.
- [ ] Flag mặc định off ở production.
- [ ] V1/fallback path đã được kiểm thử dưới tải.
- [ ] V2 path đã được kiểm thử ở staging.
- [ ] Flag key, type, owner, expiry và semantics rõ.
- [ ] Kill switch precedence cao hơn allow/percentage rule.
- [ ] Server-side authorization không phụ thuộc UI flag.
- [ ] SDK cache, refresh, stale state và outage behavior đã được kiểm tra.
- [ ] Propagation budget đã đo trên từng region/instance.
- [ ] Stable có capacity nhận lại traffic.
- [ ] API/schema/event/cache/session tương thích trong mixed-version.
- [ ] Side effect có idempotency/reconciliation/compensation.
- [ ] Dashboard tách stable/candidate, flag state, release và region.
- [ ] Business metric và SLO gate được định nghĩa trước.
- [ ] Sample size và bake window đủ.
- [ ] RBAC, audit và emergency owner được xác định.
- [ ] Kill switch drill đã thực hiện trong môi trường an toàn.
- [ ] Rollback/roll-forward và data recovery plan đã được đánh giá.
- [ ] Có cleanup date cho release/experiment/migration flag.

**Nguyên tắc vận hành:** deploy code và bật hành vi là hai quyết định khác nhau. Đưa code lên với default an toàn, xác minh runtime, mở cohort theo bằng chứng và giữ một đường tắt có thể tắt đúng behavior khi sự cố xảy ra. Kill switch chỉ dừng hành vi tương lai sau khi state đã tới ứng dụng; side effect đã phát sinh, dữ liệu đã ghi và lỗi binary vẫn cần quy trình reconciliation hoặc rollback riêng.
