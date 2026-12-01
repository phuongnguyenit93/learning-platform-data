# Hoàn nguyên cấu hình và kiểm chứng phạm vi áp dụng

Lúc 09:13, tỷ lệ giao dịch thanh toán thất bại tăng đột ngột sau một đợt chỉnh timeout. Trên giao diện quản lý cấu hình, kỹ sư trực chọn revision trước đó rồi bấm **Revert**. Giao diện trả về “Success”. Năm phút sau, dashboard tổng thể đã xanh nhưng khách hàng tại một vùng vẫn phản ánh timeout. Một số Pod chưa tải revision cũ; nhóm người dùng khác tiếp tục được nhắm bởi feature flag mới; một giá trị environment variable còn ghi đè tham số vừa hoàn nguyên.

**Cấu hình đã được hoàn nguyên ở đâu? Và dựa vào điều gì để biết người dùng thực sự đã nhận cấu hình cũ?** Đây là hai câu hỏi khác nhau. Hoàn nguyên là một **thay đổi có kiểm soát** đưa một tập cấu hình về trạng thái mong muốn; kiểm chứng phạm vi áp dụng là quá trình xác nhận **thực thể nào đã tiếp nhận và thực thi** thay đổi, rồi đối chiếu kết quả nghiệp vụ và tác dụng phụ.

Trong chương **Ứng phó thay đổi** của module **DEVOPS_INCIDENT_MANAGEMENT**, bài này tập trung vào cách nhận diện, hoàn nguyên và xác nhận cấu hình gây rủi ro trong incident. Nội dung gắn với năng lực phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

> **Thông điệp trọng tâm:** “Revert thành công” chỉ là một mốc điều khiển. Muốn tuyên bố đã giảm thiểu hoặc phục hồi, phải chứng minh **revision hiệu lực**, **phạm vi thực tế** và **hành trình người dùng**. Cấu hình cũ cũng không mặc nhiên an toàn trong điều kiện hiện tại.

Các câu lệnh, truy vấn, phiên bản, thời điểm và số liệu ở bài là **ví dụ học tập**, không phải chỉ dẫn áp dụng trực tiếp lên production. Mọi thay đổi trong incident phải theo quyền vận hành, runbook và quy tắc bảo vệ dữ liệu của tổ chức.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Phân biệt **revert cấu hình**, rollback ứng dụng, revert Git/IaC, tắt feature flag, khôi phục bí mật và thay đổi nguồn quyền.
2. Mô tả đường đi **nguồn khai báo → cơ chế phân phối → cấu hình được nạp → cấu hình được thực thi → hành trình người dùng**.
3. Xác định revision hiệu lực theo môi trường, vùng, tenant, cohort, instance, tiến trình, client và thời điểm.
4. Phát hiện rủi ro từ **config precedence, override, drift, TTL, cache, restart, watcher, eventual consistency, reconcilers và nhắm mục tiêu feature flag**.
5. Lập kế hoạch hoàn nguyên có **phạm vi nhỏ nhất hữu ích**, người chịu trách nhiệm, điều kiện an toàn, bằng chứng dự kiến và phương án dừng.
6. Xác nhận tác động sau revert bằng SLI theo phân đoạn, traffic, end-to-end, trạng thái dữ liệu và các phụ thuộc liên quan.
7. Đánh giá tình huống **không nên revert nguyên bộ**, đặc biệt khi cấu hình cũ đã lỗi thời, làm yếu bảo mật hoặc không còn tương thích dữ liệu.
8. Tổ chức Incident Command, ghi decision log, truyền thông có mức chắc chắn, bàn giao hậu quả còn tồn.
9. Thiết kế runbook, tabletop, action items và guardrail để hoàn nguyên nhanh nhưng không tạo sự cố thứ hai.

## 2. Các khái niệm phải phân biệt trước thao tác

| Khái niệm | Ý nghĩa thực hành | Điều không nên mặc định |
|---|---|---|
| **Config change** | Thay một giá trị, tập quy tắc hoặc policy ảnh hưởng hành vi dịch vụ | Đó luôn là thay đổi nhỏ, ít rủi ro |
| **Config revision** | Định danh một phiên bản cấu hình trong hệ thống quản lý | Mọi tiến trình đều đã nhận revision mới |
| **Desired configuration** | Trạng thái được khai báo là mong muốn trong Git, IaC, config service | Đã trở thành trạng thái chạy thực tế |
| **Effective configuration** | Giá trị sau khi áp dụng precedence, override, targeting và cơ chế nạp tại một thực thể | Mọi thực thể có cùng giá trị |
| **Revert configuration** | Tạo thay đổi có kiểm soát nhằm đưa giá trị/quy tắc trở lại một revision được chọn | Tác dụng phụ quá khứ bị hoàn tác |
| **Rollback application** | Triển khai lại artifact/binary trước đó | Tự động thay environment, flag, policy hoặc dữ liệu về bản cũ |
| **Revert Git/IaC** | Đổi nguồn trạng thái mong muốn rồi để bộ điều phối áp dụng | Nhà cung cấp/cloud đã hội tụ xong và đúng quyền |
| **Feature flag off** | Chuyển nhánh hành vi theo rule/targeting đã thiết kế | Tất cả client nhận ngay và dữ liệu cũ được phục hồi |
| **Config drift** | Chênh lệch giữa nguồn quản lý và trạng thái thực | Luôn do thao tác thủ công sai của một cá nhân |
| **Propagation** | Quá trình truyền giá trị/rule tới các nút hoặc client | Thực hiện nguyên tử, không có độ trễ |
| **Mitigation** | Giảm tác động hoặc chặn rủi ro đang diễn ra | Đã sửa nguyên nhân gốc |
| **Restoration** | Hành trình dịch vụ trở về điều kiện phục vụ được xác nhận | Mọi hậu quả dữ liệu và ticket đã được đóng |

**Một “rollback cấu hình” thường là một thay đổi mới** trỏ tới giá trị/revision cũ. Nó không nhất thiết xóa lịch sử, không nhất thiết có hiệu lực ngay và thường **không thể hoàn tác** những giao dịch, email, webhook hoặc lệnh ghi bên ngoài đã xảy ra dưới cấu hình lỗi.

### 2.1. Ba câu hỏi về cấu hình

1. **Nguồn khai báo nói gì?** Git commit, configuration service revision, IaC plan hay một rule trên console?
2. **Đối tượng thực thi đang dùng gì?** Pod/process, gateway, database, client SDK hoặc edge node nào? Giá trị cuối sau override là bao nhiêu?
3. **Người dùng đang trải nghiệm gì?** Tỷ lệ hoàn tất hành trình, độ trễ, lỗi nghiệp vụ, tác động dữ liệu và phạm vi nào?

Mỗi câu cần một nguồn bằng chứng phù hợp. Không thay câu thứ ba bằng câu thứ nhất.

## 3. Bản đồ vòng đời cấu hình từ nguồn tới người dùng

~~~mermaid
flowchart LR
    A["Nguồn khai báo: Git / Config service / IaC / Console"] --> B["Review, approval và version"]
    B --> C["Phân phối: pipeline / reconciler / push / poll"]
    C --> D["Nạp: process / SDK / gateway / worker"]
    D --> E["Hợp nhất precedence / override / targeting"]
    E --> F["Hành vi chạy thực: request / job / transaction"]
    F --> G["Bằng chứng người dùng: SLI / synthetic / support"]
    H["Cache / TTL / retry / session"] -. "Làm chậm hoặc chia phân đoạn" .-> D
    I["Environment / secret / local override"] -. "Thay đổi giá trị cuối" .-> E
    J["Audit / change marker"] -. "Truy vết" .-> B
~~~

Một config revert đi qua nhiều lớp:

- **Control plane:** người vận hành chọn giá trị/revision và hệ thống ghi nhận quyết định.
- **Distribution plane:** các instance nhận thông báo, poll, rollout hoặc restart.
- **Data plane:** request, worker và giao dịch thực tế được xử lý theo cấu hình có hiệu lực.
- **Observation plane:** các phép đo chứng minh kết quả và phạm vi ảnh hưởng.

Các lớp có thể thất bại độc lập. Control plane báo thành công nhưng một node ngoại tuyến chưa nhận cấu hình; runtime nhận cấu hình nhưng do precedence vẫn dùng giá trị khác; tất cả Pod chuyển đúng revision nhưng giao dịch lỗi vẫn xảy ra vì provider đang suy giảm.

### 3.1. “Saved”, “Applied”, “Loaded”, “Effective” và “Verified”

| Trạng thái | Bằng chứng tối thiểu | Rủi ro khi hiểu nhầm |
|---|---|---|
| **Saved** | Revision mới được ghi trong hệ thống quản lý | Chưa chắc được phân phối |
| **Approved** | Thẩm quyền thay đổi xác nhận theo chính sách | Chưa chắc thao tác đã diễn ra |
| **Applied** | Pipeline/controller thực hiện thao tác trong phạm vi ghi nhận | Có thể chỉ áp dụng cho một phần resource |
| **Loaded** | Process/SDK xác nhận đã đọc revision | Có thể bị override sau bước nạp |
| **Effective** | Giá trị cuối và rule áp dụng vào đối tượng thực được xác nhận | Có thể chỉ một cohort/region |
| **Behavior verified** | Hành trình, dữ liệu và SLI cải thiện theo tiêu chí | Cần thời gian quan sát và xem tồn đọng |
| **Restored** | IC công bố phục hồi trong phạm vi được xác minh | Không tự đồng nghĩa permanent fix hay closed |

Dùng trạng thái chính xác để tránh câu “đã rollback xong” khi hệ thống chỉ báo *Saved*.

## 4. Những nguồn cấu hình và đường ghi đè dễ bị bỏ sót

Một ứng dụng có thể nhận cấu hình từ nhiều nơi cùng lúc:

| Nguồn | Ví dụ | Điểm kiểm tra |
|---|---|---|
| **Code defaults** | Timeout mặc định 5 giây | Version đang chạy và fallback value |
| **File được đóng gói** | app.yaml hoặc Helm values | File nào nằm trong artifact/container thực |
| **Environment variables** | PAYMENT_TIMEOUT_MS=1000 | Process/pod nào thực nhận biến, thời điểm restart |
| **CLI/startup arguments** | Tham số command-line override file | Quy tắc precedence của framework/runtime |
| **Config service** | Revision 42 trong service cấu hình | Revision SDK đã nạp, polling/push status |
| **Feature flag** | Tính năng bật cho tenant T | Targeting rule, exposure, SDK cache, default on failure |
| **Kubernetes/ConfigMap/Secret** | Key được mount hoặc inject env | Volume refresh khác env-at-start; Pod có restart chưa |
| **IaC/cloud resource** | LB timeout, WAF rule, IAM policy | Desired/observed state, propagation, audit |
| **Database parameter group** | max_connections, read replica setting | Dynamic hay cần restart, instance nào hiệu lực |
| **Service mesh/edge/CDN** | Retry, rate limit, route, cache TTL | Proxy/config generation, edge POP, sticky session |
| **Client/mobile SDK** | Local cache/config snapshot | App version, offline mode, TTL và cohort |
| **Manual override/emergency path** | Giá trị sửa qua console, hot override | Audit và drift; override có tồn tại sau revert không |

**Không có một thứ tự precedence phổ quát** cho mọi ngôn ngữ hoặc công cụ. Có framework ưu tiên environment variable, có runtime cho phép remote config đè file, có feature flag được áp cuối. Phải kiểm tra **quy tắc thực của ứng dụng**, không đoán từ kinh nghiệm ở stack khác.

### 4.1. Ví dụ precedence làm revert có vẻ không hiệu quả

Giả sử hệ thống được thiết kế với thứ tự ưu tiên:

~~~text
code default:                    timeout = 5000 ms
packaged config file:            timeout = 4000 ms
remote config revision 42:       timeout = 2000 ms
environment variable override:   timeout = 1000 ms
effective value for Pod P1:      timeout = 1000 ms
~~~

Một kỹ sư revert remote config từ 2.000 lên 4.000 ms, nhưng **P1 vẫn dùng 1.000 ms** vì biến môi trường còn hiệu lực. Pod P2 không có override có thể chuyển sang 4.000 ms, làm hành vi hai Pod khác nhau. Giải pháp không phải bấm revert nhiều lần; phải xác minh **nguồn giá trị thắng precedence** ở từng thực thể.

### 4.2. Default khi config service mất kết nối

Một SDK có thể sử dụng giá trị cache cuối, giá trị mặc định trong code hoặc fail-open/fail-closed khi không đọc được remote config. Trong incident, không chỉ kiểm tra revision còn phải biết **hành vi khi config service unavailable**. Đặc biệt với policy bảo mật, default “mở hết” có thể tạo nguy cơ nghiêm trọng.

### 4.3. Tài liệu phải chỉ rõ “source of truth”

Khi Git và console cho phép chỉnh song song, nên xác định:
- Nguồn nào quản lý trạng thái mong muốn.
- Thao tác khẩn nào được phép vượt quy trình và trong bao lâu.
- Ai đưa thay đổi khẩn trở lại Git/config-as-code.
- Cách phát hiện và xử lý drift.
- Quyền audit để biết giá trị nào **thật sự được dùng** tại runtime.

## 5. Các loại cấu hình và rủi ro riêng khi hoàn nguyên

| Loại thay đổi | Ví dụ gây incident | Rủi ro nếu hoàn nguyên toàn bộ |
|---|---|---|
| **Timeout** | Timeout ngắn hơn latency phụ thuộc | Giá trị cũ quá dài khiến saturation và request treo |
| **Retry/backoff** | Retry storm làm provider quá tải | Retry cũ có thể không idempotent hoặc tạo tải mới |
| **Connection pool** | Pool quá lớn làm DB chạm max connection | Pool cũ có thể quá nhỏ với tải hiện tại |
| **Rate limit / quota** | Chặn khách hàng hợp lệ, 429 tăng | Mở limit có thể làm backend quá tải hoặc vượt quota |
| **Routing/traffic split** | Chuyển tới pool lỗi hoặc region sai | Đích cũ thiếu capacity, dữ liệu/replication không đồng bộ |
| **Feature flag** | Bật flow lỗi cho cohort | Tắt không đảo side effects; bật lại flag khác trong revision |
| **Cache TTL/invalidation** | Dữ liệu cũ, stampede khi expire | Revert TTL không làm cache cũ tự mất |
| **Database parameter** | Thay đổi isolation, pool hoặc query timeout | Có thể cần restart; giá trị cũ không an toàn với schema/tải mới |
| **IAM/policy/secret** | Mất quyền đọc hoặc token rotation sai | Revert có thể mở quyền quá rộng, khôi phục secret đã lộ |
| **WAF/security control** | False positive chặn traffic tốt | Quay về rule cũ có thể mở lại nguy cơ bảo mật |
| **Business rule** | Sai giá, phí, khuyến mãi, eligibility | Cấu hình cũ có thể trái chính sách hiện tại và làm sai dữ liệu |
| **Observability config** | Telemetry bị lấy mẫu sai, thiếu alert | Revert có thể giảm khả năng phát hiện trong lúc incident |

Phân loại giúp kỹ sư không chọn một thao tác “Revert All” chỉ vì dễ bấm. Với hệ thống đang phục vụ giao dịch, **phạm vi hoàn nguyên nhỏ nhất đủ giảm hại** thường dễ kiểm soát hơn, nhưng vẫn cần xét quan hệ phụ thuộc giữa key.

## 6. Phạm vi áp dụng: không chỉ là môi trường production

Nói “đã áp dụng lên production” có thể che nhiều sai khác.

| Chiều phạm vi | Câu hỏi | Ví dụ |
|---|---|---|
| **Environment** | Prod, staging, DR hoặc canary environment nào? | Production region A, không phải sandbox |
| **Region/zone/cluster** | Vùng nào nhận revision? | A đã nhận, B chậm |
| **Service/component** | API, worker, gateway, scheduler, consumer nào? | Checkout API đổi, queue worker chưa đổi |
| **Instance/pod/process** | Những instance nào đã nạp giá trị? | 92/100 Pods nhận revision |
| **Traffic cohort** | Tỷ lệ người dùng/request đi qua nhánh mới? | 10% canary, sticky sessions |
| **Tenant/account** | Rule target cụ thể nhóm khách hàng nào? | Enterprise tenant T |
| **Client/device/app version** | Mobile SDK nào nhận flag? | Bản mobile cũ cache lâu hơn |
| **Time window** | Khi nào config được áp, hết TTL hoặc hết hiệu lực? | Effective sau poll 60s |
| **Operation path** | Read/write, GET/POST, sync/async, batch nào? | API đúng, worker retry vẫn sai |
| **Dependency/resource** | DB cluster, provider, LB hoặc secret scope nào? | DB dùng chung, gateway chỉ ở vùng A |

### 6.1. Effective scope và declared scope

**Declared scope** là đối tượng người vận hành đặt trên control plane. **Effective scope** là tập request và process thực sự chịu thay đổi trong thời gian nhất định.

Ví dụ: flag nhắm 10% users nhưng sticky session khiến số request trên nhánh mới lên tới 23% trong giờ cao điểm; vài edge node vẫn cache rule cũ. Nếu dùng “10%” để ước lượng số request lỗi mà không kiểm tra exposure thực, có thể đánh giá sai tác động.

### 6.2. Blast radius có thể lớn hơn phạm vi cấu hình

Một thay đổi retry chỉ áp trên checkout vẫn có thể làm database hoặc payment provider chung bị quá tải, kéo theo catalog, authentication hoặc các dịch vụ khác. Vì thế, khi kiểm tra hiệu quả revert, cần đo cả **hệ thống bị cấu hình trực tiếp** và **phụ thuộc có thể bị tác động gián tiếp**.

### 6.3. Phạm vi theo luồng nghiệp vụ

Một timeout giảm có thể chỉ ảnh hưởng yêu cầu thanh toán có provider trả lời chậm, không ảnh hưởng checkout có ví nội bộ. Một SLI toàn cục khỏe có thể che 100% lỗi trong một phân đoạn nhỏ. Phạm vi phải mô tả **người dùng, hành trình, điều kiện phát sinh** và không chỉ liệt kê tên service.

## 7. Timeline: một revert có nhiều thời điểm khác nhau

Khi đối chiếu với incident, phân biệt:

1. **Change proposed** — đề xuất thay đổi, lý do và rủi ro.
2. **Approved** — được phép theo chính sách thay đổi khẩn.
3. **Requested** — API/control plane nhận yêu cầu revert.
4. **Stored** — revision mới được lưu và kiểm tra hợp lệ.
5. **Distributed** — cấu hình được gửi hoặc có thể được poll tới node.
6. **Loaded** — process/SDK thực nhận và giải mã.
7. **Effective** — request/job cụ thể thực đi theo rule mới.
8. **Observed impact** — SLI/dữ liệu thay đổi.
9. **Verified** — đội xác nhận phạm vi và hậu quả đủ để quyết định trạng thái incident.

### 7.1. Dòng thời gian minh họa

~~~text
09:07:00+07:00  SLI checkout tại vùng A bắt đầu suy giảm
09:09:12+07:00  Alert page on-call
09:12:30+07:00  IC khai báo incident, phân vai
09:15:10+07:00  Revert config revision 42 -> revision 41 requested
09:15:13+07:00  Config control plane records revision 43 (values from 41)
09:16:00+07:00  60% application instances load revision 43
09:17:40+07:00  95% instances load revision 43
09:18:30+07:00  Mobile SDK group M still caches revision 42
09:20:00+07:00  Checkout SLI region A improves, region B still degraded
09:22:00+07:00  Runtime override found on some region B processes
09:26:00+07:00  Region B override safely corrected and reloaded
09:32:00+07:00  End-to-end checks pass; pending transactions remain
~~~

Một hệ thống có thể lưu giá trị cũ dưới một **revision mới (43)** để giữ lịch sử audit. Không mặc định “sau revert phải thấy revision number = 41”. Hãy kiểm tra **nội dung/nguồn dẫn và revision áp dụng** theo cách công cụ thực định nghĩa.

### 7.2. Clock skew và ingestion delay

Nếu logs từ config service đến chậm hoặc đồng hồ instance lệch, thứ tự hiển thị trên dashboard có thể khác thứ tự thực. Ghi giờ có timezone, nguồn, event time/ingest time và độ chắc chắn. Một kết luận “revert không có tác dụng vì dashboard vẫn đỏ lúc 09:16” có thể sai nếu SLI có độ trễ 5 phút.

## 8. Chẩn đoán: có thật cấu hình vừa đổi gây incident?

Thay đổi cấu hình gần lúc incident bắt đầu là **ứng viên điều tra**, không tự động là nguyên nhân.

### 8.1. Sáu tín hiệu tăng độ tin cậy

- **Thời gian phù hợp:** effective config xuất hiện trước hoặc cùng lúc triệu chứng, có xét TTL/cache.
- **Phạm vi phù hợp:** cohort/region/instance nhận revision có lỗi nhiều hơn nhóm chưa nhận.
- **Cơ chế hợp lý:** timeout nhỏ hơn phân bố latency, connection cap tạo waiting, policy chặn identity.
- **Bằng chứng runtime:** giá trị đúng là effective tại nơi lỗi, không chỉ tồn tại trong Git.
- **Thử can thiệp có kiểm soát:** sau revert hoặc flag-off, tín hiệu được dự đoán cải thiện theo phạm vi và độ trễ hợp lý.
- **Giả thuyết khác được xem xét:** deployment, provider, traffic burst, network, dữ liệu, thay đổi khác.

Ví dụ, sau khi tăng retry từ 2 lên 5, requests tới provider tăng mạnh và latency kéo dài. Nếu phục hồi retry về 2 giúp giảm attempts per transaction và SLI cải thiện, đó là bằng chứng hỗ trợ. Nhưng provider cũng có thể hồi phục đồng thời, hoặc một thay đổi rate limit khác đã làm khác traffic. **Không khẳng định một nguyên nhân duy nhất quá sớm.**

### 8.2. Bảng các candidate config

| Candidate | Phạm vi hiệu lực | Dấu hiệu ủng hộ | Dấu hiệu phản bác/chưa biết | Thử kiểm tra an toàn |
|---|---|---|---|---|
| Timeout 1 giây | Checkout API vùng A | Trace timeout ở 1s | Chưa biết override | Đọc effective value theo Pod, so với latency |
| Retry count 5 | Payment adapter vùng A/B | Attempts tăng, provider chậm | Có thể tải tự tăng | Đo attempts per business transaction theo revision |
| DB pool 400 | Workers vùng A | Connections/waiting tăng | DB connection cap chưa rõ | Đối chiếu pool/DB limit, không quét bảng nặng |
| Flag “new-approval” | Tenant T | Lỗi tập trung tenant T | TTL và exposure chưa rõ | Đọc flag evaluation events và per-tenant SLI |
| Gateway route change | Edge ở một vùng | Synthetic edge lỗi | Backend cũng có errors | So sánh routing thực và health theo target |

### 8.3. Khi cấu hình cũ đã không còn an toàn

Có thể có revision 41 từng tốt nhưng:
- Server/provider đã nâng API và timeout cũ không còn hợp lý.
- Lưu lượng đã tăng, connection pool cũ gây nghẽn.
- IAM/secret đã rotate, rule cũ thiếu quyền hoặc mở quyền quá rộng.
- Database/schema và feature đã thay đổi, policy cũ làm dữ liệu sai.
- Đối tác chuyển vùng hoặc đường routing cũ đã hết năng lực.

Khi ấy, **revert nguyên bộ revision 41 có thể thất bại hoặc nguy hiểm**. Technical lead cần cân nhắc revert một key, thêm override đã được thử, degraded mode hoặc fix-forward; không buộc dùng bản cũ vì nó “đã từng chạy”.

## 9. Quy trình chọn phương án hoàn nguyên và giới hạn blast radius

Trước khi thay đổi, nên có một phương án đủ ngắn để IC duyệt, technical lead thực hiện và scribe ghi lại.

| Thành phần phương án | Câu hỏi phải trả lời |
|---|---|
| **Mục tiêu** | Người dùng sẽ được giảm tác động gì? |
| **Nguồn và revision** | Từ revision/giá trị nào về revision/giá trị nào; nguồn sự thật nào? |
| **Phạm vi** | Key, service, instance, region, tenant, cohort, API/worker nào? |
| **Tính kết hợp** | Có key khác hoặc schema/data phụ thuộc cần đổi cùng không? |
| **Phân phối** | Push, poll, restart, mount update, CDN TTL, propagation khoảng nào? |
| **Quyền** | Ai đề xuất, phê duyệt theo chính sách, thực hiện và giám sát? |
| **Bằng chứng trước** | SLI/traffic, effective config, errors, data risk, load ở trạng thái gốc? |
| **Dấu hiệu mong đợi** | Revision áp dụng ở đâu; tín hiệu lỗi và nghiệp vụ cải thiện như thế nào? |
| **Stop condition** | Khi nào dừng, hoàn tác hoặc escalate vì có tác động ngoài dự kiến? |
| **Fallback** | Nếu config cũ không phù hợp, có thể điều chỉnh key/roll-forward/degrade không? |
| **Truyền thông** | Ai cần thông báo, ETA chỉ nên nói nếu có căn cứ gì? |
| **Khoảng quan sát** | Khi nào có đủ dữ liệu qua TTL, cache, job và traffic đại diện? |

### 9.1. Chọn phạm vi nhỏ nhất hữu ích

Trong incident, revert một cohort/canary trước có thể giảm rủi ro và cung cấp đối chứng. Nhưng nếu cấu hình tạo rủi ro mất dữ liệu diện rộng, **không nên cố tình giữ một nhóm người dùng tiếp tục chịu tác động chỉ để có đối chứng**. Khi có cách an toàn, ưu tiên bảo vệ người dùng; cần cân nhắc tốc độ lan và độ nghiêm trọng.

### 9.2. Không gom nhiều thao tác không liên quan

Nếu revert timeout, rollback code và đổi route đồng thời, khó xác định nguyên nhân cải thiện, đồng thời tạo nguy cơ tương tác mới. IC nên giữ **một change log chung** và phân vai cho các thao tác. Khi buộc hành động song song để giảm tác hại lớn, ghi rõ từng owner, phụ thuộc và tín hiệu riêng.

### 9.3. Đánh giá chi phí chờ

Nếu có 1.500 giao dịch hợp lệ/phút, tỷ lệ thất bại hiện 8% và nền bình thường 0,5%, trong 12 phút nếu lưu lượng và tỷ lệ giữ nguyên, số giao dịch lỗi **vượt nền** xấp xỉ:

\[
1\,500 \times (0{,}08-0{,}005) \times 12 = 1\,350.
\]

Đây là ví dụ ước lượng số giao dịch, không suy ra số khách hàng riêng biệt hoặc chi phí tài chính. Khi có nguy cơ thanh toán trùng/dữ liệu sai, rủi ro **không thể chỉ mô tả bằng tỷ lệ lỗi**. Mục tiêu của phép tính là thấy chi phí trì hoãn, không dùng để bỏ qua kiểm tra an toàn quan trọng.

## 10. Cổng an toàn trước revert cấu hình

Bốn nhóm điều kiện nên kiểm trước khi thực hiện:

### 10.1. An toàn nghiệp vụ và dữ liệu

- Cấu hình tác động tới **ghi dữ liệu, quyết định tính tiền, state machine, retry, idempotency** không?
- Giá trị cũ có còn đúng với schema, dữ liệu và hợp đồng dịch vụ hiện tại không?
- Việc tắt flag có để lại các job hoặc payment pending không?
- Có giao dịch đã gửi provider và không thể thu hồi bằng revert không?
- Cấu hình cũ có làm backend tăng tải hoặc làm mất tính nhất quán không?

### 10.2. An toàn hạ tầng và bảo mật

- Có thay IAM, WAF, network policy, chứng chỉ hoặc secret không?
- Revert có tạo quyền rộng hơn, hồi sinh credential đã lộ hoặc mở lại route nguy hiểm không?
- Có vùng dự phòng/replica chịu ảnh hưởng không, capacity có đủ?
- Automation nào có thể tự ghi đè thay đổi?
- Backup, audit, monitoring có tiếp tục hoạt động?

### 10.3. An toàn triển khai

- Revision cũ có sẵn, đã được thử trong điều kiện tương thích chưa?
- Công cụ thực hiện revert có ngữ nghĩa **atomic hay từng phần**?
- Có cần restart/reload và rủi ro gián đoạn trong lúc restart?
- Có canary hoặc scope có thể giới hạn không?
- Có cách dừng khi metrics xấu đi hoặc trạng thái không hội tụ?
- Các concurrent changes và manual override đã được kiểm kê?

### 10.4. An toàn bằng chứng

- Có nguồn đáng tin chứng minh giá trị **effective** trước/sau?
- Có SLI và traffic theo nhóm, không chỉ số toàn hệ thống?
- Có synthetic/end-to-end test và kiểm tra data integrity?
- Có đo time-to-effective và cửa sổ quan sát phù hợp với TTL/batch?
- Nếu telemetry mất, có nguồn khác để xác minh trước khi quyết định restored không?

> **Safety gate:** Nếu cấu hình cũ có khả năng tạo **mất dữ liệu, sai lệch nghiệp vụ hoặc rủi ro bảo mật không chấp nhận được**, không revert chỉ vì dễ thao tác. Đề xuất biện pháp giảm hại khác và gọi chủ dữ liệu/an ninh theo thẩm quyền.

## 11. Cây quyết định thực hành trong Incident Command

~~~mermaid
flowchart TD
    A["SLI hoặc người dùng cho thấy suy giảm"] --> B["Triage impact, SEV, phân vai IC/technical"]
    B --> C["Lập scope hiện tại và các config changes có liên quan"]
    C --> D{"Config mới đang mở rộng tác động?"}
    D -- "Có" --> E["Giữ promotion/rollout an toàn"]
    D -- "Không hoặc chưa rõ" --> F["Xác minh effective value và evidence"]
    E --> F
    F --> G{"Có revision/giá trị cũ còn an toàn?"}
    G -- "Có bằng chứng" --> H["Lập phương án revert theo key/cohort, expected signal"]
    G -- "Không/thiếu điều kiện bắt buộc" --> I["Chặn revert nguy hiểm, cân nhắc flag/degrade/fix-forward"]
    H --> J["Đúng quyền; thao tác có kiểm soát"]
    J --> K["Xác minh loaded/effective scope và propagation"]
    K --> L["Đối chiếu SLI, traffic, data và hành trình"]
    I --> L
    L --> M{"Đã giảm hại và phục hồi đúng phạm vi?"}
    M -- "Chưa" --> N["Dừng/escalate, cập nhật giả thuyết và phương án"]
    N --> F
    M -- "Có" --> O["Công bố mitigated/restored với bằng chứng, owner tồn đọng"]
    O --> P["Postmortem, runbook, guardrail và diễn tập"]
~~~

Sơ đồ không đặt thời gian chờ cứng: **nếu rủi ro người dùng rõ, IC có thể giới hạn blast radius ngay**; việc kiểm chứng độ an toàn và phê duyệt phải tương xứng với thao tác. Phải phân biệt “pause promotion” với “cấu hình lỗi không còn hiệu lực”: nhóm đã nhận revision xấu có thể vẫn chịu tác động.

## 12. Hoàn nguyên feature flag và quy tắc nhắm mục tiêu

Feature flag cho phép thay hành vi mà không cần deploy code, nhưng làm cho **thời điểm phát hành** và **thời điểm người dùng tiếp xúc** khác nhau. Khi nghi ngờ flag gây incident, cần kiểm tra cấu trúc rule và phạm vi thực thi.

### 12.1. Một flag có thể có nhiều lớp rule

Ví dụ một flag checkout-new-flow có thể được đánh giá theo thứ tự:

~~~text
Flag checkout-new-flow
  global enabled = true
  emergency off = false
  allowlist: internal users -> enabled
  target: enterprise tenant T -> enabled
  percentage rollout: 15% of remaining eligible users
  fallback on SDK/network error -> false
~~~

Khi revert rule, phải biết **hệ thống đánh giá thứ tự nhắm mục tiêu thế nào**. Nếu chỉ giảm rollout percentage từ 15% về 0%, allowlist hoặc tenant T vẫn có thể nhận tính năng. Nếu tắt global flag, nhóm nghiệp vụ phụ thuộc luồng mới có thể bị dừng. Một thay đổi có thể đạt mục tiêu kỹ thuật nhưng vẫn không phù hợp nghiệp vụ.

### 12.2. Những câu hỏi trước flag-off

1. Flag điều khiển **giao diện** hay **side effect dữ liệu**?
2. Có nhiều flag phụ thuộc nhau không? Tắt flag A có kích hoạt fallback B nguy hiểm?
3. Nhóm nào nhận flag bằng cách nào: tenant, region, version, random bucket, sticky session?
4. Khi tắt, session đang giữa quy trình dài sẽ xử lý ra sao?
5. Có khả năng flag thay đổi **format record/event** khiến bản đọc cũ không tương thích?
6. SDK sử dụng cache, streaming update, polling hay default on error?
7. Có thể đo **evaluation result/exposure** theo cohort không?
8. Nếu bật lại sau sự cố, cần canary và bảo đảm dữ liệu gì?

### 12.3. “Off” không hoàn tác side effects

Một feature flag bật thuật toán tính khuyến mãi có thể đã ghi đơn với mức tiền mới. Tắt flag không tự sửa những đơn này. Nếu client đã bắt đầu thanh toán nhưng chưa nhận kết quả, thay đổi rule giữa phiên có thể khiến cùng người dùng trải nghiệm hai phiên bản flow. Cần xem xét **state transition và idempotency** với Data Owner trước khi coi flag-off là biện pháp an toàn.

### 12.4. Kiểm chứng theo effective evaluation

Bằng chứng phù hợp có thể là:

| Lớp | Kiểm tra |
|---|---|
| **Control plane** | Revision/rule cũ hoặc emergency-off đã được lưu |
| **SDK/process** | Thời điểm client nhận revision và xác nhận load |
| **Evaluation** | Phần trăm/tenant nào được trả về true hoặc false thật |
| **Traffic** | Yêu cầu có exposure label phù hợp, không thiếu mẫu |
| **Business outcome** | Good/bad events và dữ liệu ở cohort bị ảnh hưởng |
| **Residual effects** | Session, pending jobs, record mới cũ và hỗ trợ khách hàng |

Không ép mọi request log một nhãn có cardinality cao hoặc thông tin riêng tư. Thiết kế telemetry đủ phân đoạn, đã kiểm soát chi phí và bảo mật.

## 13. Cấu hình ứng dụng: env, file, ConfigMap và restart/reload

**Chế độ nạp cấu hình** quyết định cách revert tới runtime.

### 13.1. Environment variable so với file được mount

Ví dụ một workload trên Kubernetes có thể lấy cấu hình từ ConfigMap:
- Nếu key được inject qua **environment variable khi Pod khởi động**, việc cập nhật ConfigMap **không tự thay giá trị biến môi trường trong process đang chạy**; thường cần rollout/restart theo quy trình.
- Nếu ConfigMap được **mount như volume thông thường**, dữ liệu file có thể được cập nhật sau một độ trễ, nhưng ứng dụng **phải tự đọc lại file** mới có hiệu lực. Các chế độ mount như subPath có hành vi cập nhật khác, cần kiểm chứng theo cách dùng thực.
- Nếu ứng dụng chỉ đọc config một lần lúc start, file đổi không đồng nghĩa process thay hành vi.
- Nếu có hot reload, cần kiểm tra validate/reload thất bại, atomicity của nhiều key và hành vi khi cấu hình không hợp lệ.

Đây là các nguyên tắc phổ biến; cách cài đặt cụ thể của framework, controller và orchestrator phải được xác minh theo hệ thống thật.

### 13.2. Nguy cơ restart để nạp cấu hình

Restart nhiều Pod trong incident có thể làm giảm capacity, mất session cục bộ, gây connection spike tới DB hoặc để worker đang chạy xử lý dở. Cần:

1. Xác nhận process nào cần restart và tại sao.
2. Xem readiness, termination grace period, connection draining và Pod disruption.
3. Đảm bảo còn năng lực phục vụ khi restart theo đợt.
4. Xác định job stateful và quy tắc retry/idempotency.
5. Quan sát phiên bản/config hiệu lực sau từng đợt.
6. Dừng nếu error rate, latency hoặc data risk tăng.

Nếu config có thể hot reload an toàn, không nhất thiết restart toàn bộ. Nếu không thể reload, cần thực hiện một **rolling restart có kiểm soát**, không “restart all” chỉ vì nút revert không làm metric thay đổi ngay.

### 13.3. Ví dụ kiểm tra version trên runtime

~~~text
Expected after revert:
  desired config revision: 43 (values restored from revision 41)
  app release: checkout-v2.8 (unchanged)
  region A: 100% healthy instances report effective revision 43
  region B: 100% healthy instances report effective revision 43
  no process-level override for payment timeout
  worker and scheduled jobs evaluated separately

Evidence sources:
  config service audit + runtime exposed revision + canary requests
  per-region SLI + synthetic checkout + transaction reconciliation
~~~

Tỷ lệ 100% của **những instance đã báo cáo** chưa đủ nếu inventory bị thiếu. Phải đối chiếu số instance mong đợi, autoscaling, node không truy cập được và xử lý yêu cầu qua endpoint cũ. Nên phân biệt **coverage** với **tỷ lệ pass trong nhóm được quan sát**.

## 14. GitOps, IaC và configuration drift

### 14.1. Revert Git khác trực tiếp thay runtime

Trong GitOps, quy trình có thể là:

~~~text
Git commit R42 -> desired config state -> GitOps reconciler
                                         |
                                         v
                                 runtime resources
                                         |
                                         v
                                  service behavior
~~~

Một revert có thể tạo commit R43 chứa giá trị của R41. Controller sau đó áp dụng R43. Nếu controller lỗi hoặc đang bị suspend, desired state sẽ không hội tụ. Ngược lại, nếu người trực sửa tay runtime nhưng Git vẫn giữ R42, reconciler có thể **đưa cấu hình lỗi trở lại**.

Khi điều tra:
- Git revision nào là nguồn sự thật?
- Sync/reconcile đang chạy hay bị pause?
- Controller báo lỗi/partial apply nào?
- Đối tượng runtime có generation/revision đúng?
- Có drift hoặc manual override tạm không?
- Ai chịu trách nhiệm hòa giải trạng thái sau emergency change?

### 14.2. Revert IaC cần xét observed state

Một thay đổi IaC có thể điều chỉnh DNS, database parameter, security group, IAM hoặc load balancer. Revert commit/plan **không phải reverse transaction**: tài nguyên đã apply từng phần, có phụ thuộc mới hoặc người khác đã sửa thêm.

Phải đối chiếu:
1. Plan dự kiến với audit apply thực.
2. Resource state hiện tại với desired state.
3. Thời điểm propagation ở cloud/control plane.
4. Tác động của quay về giá trị cũ tới kết nối, dữ liệu và bảo mật.
5. Nguồn ghi, replication và khả năng dự phòng khi đổi routing/stateful resource.
6. Điểm dừng và phương án sửa tới trạng thái ổn định nếu revert không thể tiến hành nguyên tử.

**Không tự apply “plan ngược” để khôi phục ngay** khi chưa có người sở hữu đánh giá; một revert rule IAM có thể vô tình mở lại quyền không hợp lệ.

### 14.3. Drift không có nghĩa quy lỗi người trực

Drift có thể do:
- Đội khác chỉnh qua console khi khẩn.
- Autoscaler/controller tự điều chỉnh.
- Thay đổi mặc định từ nhà cung cấp.
- Process chưa reload hoặc resource đang thiếu sẵn sàng.
- Quá trình áp dụng thất bại một phần.
- Quy tắc precedence giữa các hệ thống không được ghi rõ.

Postmortem nên xem điều kiện tổ chức và kỹ thuật khiến drift khó nhận diện: **không đủ audit, nguồn sự thật không rõ, thiếu reconciliation test hoặc runbook**, thay vì kết luận chung “người khác sửa tay sai”.

## 15. Cấu hình gateway, network, DNS và CDN

Những cấu hình ở cạnh hệ thống có thể thay đổi hành vi người dùng **trước khi request tới backend**. Vì vậy, revert backend config không nhất thiết tác động tới triệu chứng.

| Bề mặt | Ví dụ thay đổi | Bằng chứng cần kiểm |
|---|---|---|
| **API gateway** | Timeout, retry, rate limit, route, auth policy | Policy version, upstream target, request status theo đường đi |
| **Load balancer** | Target group, weights, health check, drain | Healthy target, real request distribution, capacity |
| **Service mesh** | Route percentage, retry budgets, mTLS policy | Proxy config generation, per-route metrics, cert identity |
| **DNS** | Record, TTL, weighted routing | Resolver response theo vùng, propagation, client cache |
| **CDN/edge** | Cache policy, WAF, origin selection | POP/region, cache status, origin response, WAF decisions |
| **Firewall/network policy** | Inbound/outbound allow rule | Effective policy, handshake, connection trace an toàn |

### 15.1. TTL và cache không đồng nhất

DNS TTL chỉ mô tả một phần thời gian cache; client OS, browser, resolver, proxy hoặc kết nối mở sẵn có thể giữ trạng thái lâu hơn theo chính sách và hành vi thật. CDN và SDK cũng có cơ chế riêng. Không dùng một giá trị TTL đơn lẻ làm **ETA chắc chắn toàn bộ user đã nhận revert**.

### 15.2. Traffic shift có thể cải thiện SLI giả

Sau khi đổi route, backend lỗi có thể nhận rất ít traffic nên tỷ lệ lỗi của nó giảm. Nhưng người dùng có thể vẫn không truy cập được ở DNS/edge. Kiểm tra:
- Tổng request từ client/ingress và từng backend.
- Success SLI ở tầng phục vụ người dùng.
- Phân bố traffic theo vùng/tenant/target.
- Synthetic probe từ vị trí đại diện.
- Session và data consistency sau chuyển vùng.

### 15.3. Hạn chế thay đổi đồng thời

Nếu nhóm gateway revert timeout trong lúc nhóm ứng dụng restart và nhóm cloud đổi DNS, khó biết yếu tố nào giúp phục hồi. IC cần thứ tự thao tác hoặc ít nhất decision log rõ các thay đổi bắt buộc song song, expected signal và rủi ro.

## 16. Database parameters và cấu hình liên quan dữ liệu

Revert một giá trị ở database đặc biệt nhạy cảm vì ảnh hưởng **toàn bộ client dùng chung** và đôi khi đòi restart/failover.

| Tham số | Tình huống | Kiểm tra an toàn |
|---|---|---|
| **Connection cap** | Giới hạn quá thấp gây connection refused/wait | Số kết nối thật, client pool, tài nguyên DB, khả năng restart |
| **Query/statement timeout** | Hủy query hợp lệ hoặc kéo dài lock | Phân bố query duration, giao dịch, lock và workload |
| **Isolation/transaction setting** | Hành vi đồng thời thay đổi | Data invariants, deadlock, phantom/lost update tùy engine |
| **Replication/consistency** | Lag hoặc stale read tăng | Replica state, nguồn đọc/ghi, RPO và correctness |
| **Checkpoint/buffer/cache** | Áp lực I/O hoặc eviction | Memory, disk, latency và rủi ro capacity |
| **Connection routing** | Read/write chuyển nhầm endpoint | Writer election/fencing, routing, transaction correctness |

Có tham số **dynamic**, có tham số **chỉ có hiệu lực sau restart**, và có khác biệt theo phiên bản database/dịch vụ managed. Trước revert phải hỏi **effective value trên từng instance và điều kiện restart**; không lấy giá trị trên console làm bằng chứng đã chạy.

### 16.1. Bài toán pool không chỉ có một giá trị

Giả sử mỗi Pod có connection pool tối đa 40, hệ thống scale từ 10 lên 30 Pods, còn database chỉ chấp nhận 500 connections. Nhu cầu tối đa tiềm năng:

\[
30 \times 40 = 1\,200\ \text{connections}.
\]

Con số này **không chứng minh có 1.200 kết nối thực** vì pool có thể mở động, có max idle khác và nhiều client không dùng hết. Nhưng nó cho thấy một cấu hình cũ từng an toàn ở 10 Pods có thể không còn an toàn khi Pod count tăng. Trước khi revert DB connection cap hoặc pool, cần quan sát **active/waiting connections, tổng client, autoscaling, workload và resource limits**.

### 16.2. Tránh dùng restart làm “thử nghiệm nguyên nhân”

Restart database trong incident có thể gây downtime, failover, rollback transaction hoặc replay workload. Nếu cần thiết theo phương án và quyền, phải đánh giá backup, replication, khả năng chấp nhận gián đoạn, transaction và kế hoạch kiểm chứng. Không mặc định “đã đổi config thì restart cho chắc”.

## 17. Hoàn nguyên secret, IAM và cấu hình bảo mật

Đây là nhóm **không được dùng quy tắc “quay về bản cũ” một cách máy móc**.

### 17.1. Revert secret khác rotate secret

Nếu secret mới làm kết nối lỗi, quay về secret cũ có thể chỉ phù hợp khi secret đó **chưa bị thu hồi, chưa lộ, còn được bên ngoài chấp nhận và được phép dùng**. Nếu credential cũ bị nghi xâm phạm, việc tái kích hoạt nó có thể làm tăng nguy cơ bảo mật. Cần phối hợp Security Lead, owner hệ thống và chính sách rotation.

### 17.2. IAM và least privilege

Giả sử policy mới vô tình bỏ quyền đọc object storage, gây 403. Có thể:
- Kiểm tra effective identity và denied action/resource.
- Khôi phục **quyền tối thiểu cụ thể** theo policy đã được phê duyệt.
- Tránh revert toàn bộ một policy cũ vốn có quyền admin quá rộng.
- Xác minh đọc đúng object qua luồng dịch vụ và audit không có truy cập ngoài ý muốn.

**Không đưa token, key, private certificate hoặc dữ liệu khách hàng vào incident chat/postmortem.** Ghi reference ID, version, thời điểm rotation, service identity và lỗi loại nào là đủ trong nhiều tình huống.

### 17.3. WAF/feature bảo vệ

Tắt hoặc revert WAF rule có thể làm khách hàng hợp lệ truy cập lại, nhưng cũng có thể mở lại đường bị khai thác. Khi nghi ngờ false positive:
- Thu loại rule, tần suất block và false positive evidence.
- Thử scope hẹp hoặc điều chỉnh exception theo nhóm hợp lệ.
- Phê duyệt bảo mật tương xứng rủi ro.
- Giám sát traffic bất thường, không chỉ SLI success.
- Lên kế hoạch sửa policy lâu dài sau mitigation.

Một sự cố độ tin cậy có thể đồng thời là sự cố bảo mật; cần mở đúng luồng phối hợp thay vì mặc định Incident Command vận hành có đủ thẩm quyền.

## 18. Client, offline SDK, batch, worker và long-lived session

Một số đối tượng áp dụng cấu hình **không nằm trong tập Pod đang chạy**.

### 18.1. Mobile/web client

- Client có thể dùng flag cache từ lần mở app trước.
- Thiết bị offline không thể nhận rule mới lập tức.
- Một phiên bản app cũ có default flag khác.
- Kết nối dài hoặc session đang xử lý có thể tiếp tục flow cũ.
- Client-side error telemetry có thể bị lấy mẫu hoặc gửi trễ.

Nếu backend đã revert mà client vẫn gửi payload theo nhánh cũ, cần kiểm tra **contract/backward compatibility** và phương án fallback. Không thể đảm bảo mọi thiết bị “đã cập nhật cấu hình” sau một thời gian cứng trong mọi điều kiện.

### 18.2. Worker và scheduled jobs

Một job có thể:
- Nạp config lúc bắt đầu và chạy nhiều giờ.
- Giữ config snapshot theo batch.
- Retry với tham số cũ dù API mới đã cập nhật.
- Tiếp tục ghi dữ liệu dưới rule sai sau khi UI/API có vẻ khỏe.
- Được scheduler hoặc queue khởi chạy ở thời điểm khác.

Trong kế hoạch revert, cần xác định **version/config tại worker**, trạng thái in-flight, checkpoint, DLQ và side effects. Đôi khi phải **drain đến điểm an toàn** hoặc ngừng nhận job mới trước khi restart worker; không kill tất cả tiến trình khi chưa hiểu tính đúng dữ liệu.

### 18.3. Dòng dữ liệu dài và TTL

Một cấu hình có thể được chọn lúc session bắt đầu và giữ cho cả phiên, kể cả khi control plane thay đổi giữa chừng. Nếu buộc áp rule mới ngay giữa quy trình, có thể tạo trạng thái nghiệp vụ hỗn hợp. Cần chính sách **session stickiness và change boundary**: dùng rule nào tới cuối transaction, hoặc cách di chuyển an toàn giữa các state.

## 19. Ma trận kiểm chứng phạm vi thực tế sau hoàn nguyên

Bảng dưới là một mẫu mà technical lead có thể dùng sau thao tác.

| Đối tượng | Declared scope | Effective revision/value | Mức phủ kiểm chứng | Tín hiệu nghiệp vụ | Trạng thái |
|---|---|---|---|---|---|
| Checkout API vùng A | 100% vùng A | Revision 43, timeout 4s | 20/20 Pods, gồm inventory hiện tại | SLI checkout vùng A phục hồi, traffic bình thường | **Đạt trong phạm vi** |
| Checkout API vùng B | 100% vùng B | 18 Pods rev43, 2 Pods env override 1s | 18/20 Pods | SLI theo instance còn timeout | **Chưa đạt** |
| Payment workers | Worker fleet | Config snapshot cũ trên 3 in-flight jobs | 37/40 workers; 3 jobs theo dõi riêng | Queue lag giảm, pending còn | **Đạt một phần** |
| Mobile clients | Cohort M | Một phần còn cached revision 42 | Exposure metrics chưa đầy đủ | Support vẫn có phản ánh | **Chưa đủ bằng chứng** |
| Gateway / edge | Không thay đổi theo plan | Generation hiện tại | Các vùng probe đã kiểm tra | Synthetic edge bình thường | **Không có bằng chứng là nguồn lỗi** |

Đây là ví dụ tổng hợp. Những tỷ lệ 20/20 hoặc 37/40 chỉ có nghĩa khi **inventory có căn cứ**. Nếu còn 5 node không báo telemetry, không được gọi “100% runtime đã nhận” chỉ vì các node còn lại đều có revision đúng.

### 19.1. Phân biệt ba loại phạm vi

- **Phạm vi được yêu cầu:** control plane targeting quy định.
- **Phạm vi đã tiếp nhận:** những node/SDK xác nhận nhận revision.
- **Phạm vi thực thi:** những request/job thực sự được đánh giá theo giá trị mới.

Có thể có điều kiện **loaded revision mới nhưng request đã bắt đầu theo revision cũ**. Với transaction dài, cần ghi mức độ này và kế hoạch xử lý, không nói “config hiệu lực toàn bộ” khi chỉ mới loaded.

### 19.2. Tiêu chí đánh giá đạt/không đạt

- **Đạt:** runtime và hành vi người dùng trong scope đã có bằng chứng đủ tin cậy, không có tín hiệu rủi ro dữ liệu chưa được xử lý.
- **Đạt một phần:** một tập đã áp dụng/khỏe; phần còn lại có danh sách, người sở hữu và giới hạn.
- **Chưa đủ bằng chứng:** telemetry hoặc inventory thiếu, không thể tự khẳng định thành công.
- **Không đạt:** revert chưa hiệu lực ở đối tượng cần thiết hoặc triệu chứng vẫn xảy ra.
- **Bị chặn:** phương án cũ không đạt safety gate hoặc cần authority chưa có.

Phân loại rõ giúp IC công bố **mitigated/restored đúng phạm vi**, tránh thổi phồng tiến độ.

## 20. Case study chính: revert timeout nhưng một vùng vẫn lỗi

**Kịch bản giả định:** dịch vụ checkout gọi payment adapter qua gateway. Config service lưu timeout theo revision; một nhóm Pod ở vùng B có environment override. Rollout chưa có công cụ hiển thị effective value theo instance.

### 20.1. Dữ kiện ban đầu

- Bình thường, tỷ lệ thanh toán thành công khoảng 99,6% trong cửa sổ ngắn được dùng để triage.
- Tại 09:07, checkout success ở vùng A/B cùng giảm, rõ nhất ở những giao dịch có provider latency dài.
- Revision 42 đổi timeout từ 4 giây xuống 1 giây cho production.
- Vùng A dùng remote config; vùng B phần lớn dùng remote config nhưng hai Pod có biến môi trường ghi đè từ thử nghiệm cũ.
- Mobile SDK có cache feature flag liên quan tới retry.

### 20.2. Timeline điều phối

| Giờ (UTC+7) | Bằng chứng / diễn biến | Quyết định và ý nghĩa |
|---|---|---|
| **08:58** | Revision 42 được lưu, targeting production | Chưa chắc runtime áp dụng ngay |
| **09:01** | Vùng A load rev42, vùng B cập nhật từng đợt | Ghi runtime effective time |
| **09:07** | Checkout SLI giảm, support nhận phản ánh | Triage impact, đánh giá SEV |
| **09:12** | IC mở incident, Technical Lead và config owner tham gia | Thiết lập kênh, nguồn trạng thái chung |
| **09:14** | Trace cho thấy timeout ở ngưỡng 1 giây | Giả thuyết có cơ chế hợp lý |
| **09:16** | Quyết định revert giá trị timeout tới 4 giây nếu compatibility đạt | Kiểm tra downstream capacity, retry/data risk |
| **09:17** | Config service lưu revision 43 chứa giá trị quay về từ rev41 | Revert control plane thành công |
| **09:19** | Vùng A gần hết Pod có effective rev43, SLI bắt đầu cải thiện | Không công bố toàn hệ thống restored |
| **09:22** | Vùng B còn hai Pod có override 1 giây; một số job vẫn giữ snapshot cũ | Kiểm tra precedence và in-flight work |
| **09:25** | Config owner chỉnh override theo nguồn sự thật, rolling reload theo runbook | Emergency change bổ sung có quyền/stop condition |
| **09:29** | Runtime revision và effective value vùng B đạt kiểm chứng | Tiếp tục theo dõi SLI và data invariants |
| **09:35** | Giao dịch mới phục hồi; 28 giao dịch client timeout cần đối soát | IC cân nhắc restored theo phạm vi, giao Data Owner xử lý |
| **10:00** | Các nhóm xác minh hệ quả còn tồn, báo cáo người dùng | Không tự replay giao dịch unknown |
| **Sau đó** | Postmortem về override, config telemetry và guardrail | Cải tiến hệ thống thay vì đổ lỗi |

Các thời điểm, số liệu và revision đều mang tính giả định, chỉ để đào tạo.

### 20.3. Vì sao lần revert đầu chưa đủ?

**Revision 43 ở control plane đã đúng**, nhưng hai Pod vùng B vẫn dùng 1 giây do **precedence của environment override**, trong khi một số worker in-flight giữ snapshot. Nếu chỉ dựa trên trang config service “Success”, đội sẽ không phát hiện vùng B chưa thực thi cùng hành vi.

### 20.4. Tại sao không restart tất cả ngay?

Một đợt restart toàn bộ có thể:
- Làm giảm capacity giữa lúc lỗi.
- Tạo connection spike tới provider/DB.
- Làm các job retry, gây tác dụng phụ trùng.
- Không giải quyết override nếu biến environment vẫn giữ 1 giây.
- Làm nhiễu bằng chứng về cơ chế lỗi.

Thay vì thế, kiểm tra effective source, sửa override tại nguồn phù hợp rồi reload theo từng đợt với tín hiệu trước/sau.

### 20.5. Kết luận nào có căn cứ?

- **Có bằng chứng config timeout góp phần:** effective value 1 giây tương ứng trace và nhóm lỗi, cải thiện sau revert.
- **Có bằng chứng propagation/override làm hiệu quả khác nhau:** vùng B còn instance chưa áp giá trị cũ.
- **Chưa đủ kết luận mọi giao dịch cũ đã xong:** giao dịch client timeout có thể provider đã xử lý.
- **Restored cho giao dịch mới** chỉ khi end-to-end, SLI theo vùng và data checks đạt, pending có owner.

### 20.6. Action items từ case

| Điều kiện góp phần | Cải tiến | Phép thử thành công |
|---|---|---|
| Không thấy effective config theo Pod | Telemetry revision + value hash không nhạy cảm | Drill tìm được node lệch trong thời gian xác định |
| Env override bị quên | Drift detection và precedence inventory | Cảnh báo khi override không còn được phê duyệt |
| Không có canary theo timeout | Config promotion gate theo checkout SLI từng vùng | Thử timeout 1s làm rollout tự dừng |
| Worker snapshot giữ cấu hình cũ | Handoff/checkpoint và telemetry theo job config version | Drill kiểm tra in-flight jobs và backlog |
| Client retry có trạng thái chưa rõ | Idempotency, transaction reconciliation | Test timeout không tạo thu trùng |
| Truyền thông chỉ nhìn dashboard global | SLI/support view phân đoạn theo region/cohort | Tabletop không công bố restored vội |

## 21. Case study đối chiếu: revert feature flag nhưng sai đối tượng

**Kịch bản giả định:** nhóm sản phẩm bật flag “express-checkout” cho một tenant doanh nghiệp và thêm 10% người dùng canary. Sau khi SLI checkout suy giảm, người trực giảm tỷ lệ rollout 10% xuống 0% rồi báo “đã tắt flag”.

Vấn đề: quy tắc **allowlist tenant doanh nghiệp có ưu tiên cao hơn percentage rollout**. Tenant này vẫn nhận express checkout, còn người dùng canary khác không nhận nữa.

### 21.1. Cách điều tra đúng

1. Đọc **toàn bộ rule evaluation order**, không chỉ percentage.
2. Xem targeting theo tenant, device/app version và region.
3. Kiểm tra exposure event hoặc effective evaluation thật theo cohort.
4. Đo SLI end-to-end cho tenant chịu tác động và nhóm đối chứng.
5. Xem feature có ghi dữ liệu/đơn theo định dạng mới không.
6. Nếu cần tắt thêm rule tenant, đánh giá quyền và tác dụng phụ trước.
7. Ghi tên rule/revision và thời điểm có hiệu lực; kiểm tra SDK TTL.
8. Không công bố toàn bộ user khỏe nếu tenant ưu tiên vẫn lỗi.

### 21.2. Khi không nên tắt global flag

Một số khách hàng có dữ liệu/trạng thái chỉ được hỗ trợ bởi flow mới. Tắt global flag có thể làm họ không thể hoàn tất phiên đang dở. Cần thiết kế fallback phù hợp và xác minh schema/data. Có thể ưu tiên **nhắm scope hẹp hơn** hoặc giữ flow đang hoàn tất transaction nhưng ngừng tạo transaction mới; quyết định thuộc chủ nghiệp vụ và technical lead.

## 22. Case study bổ sung: hoàn nguyên policy làm yếu bảo mật

**Kịch bản giả định:** một IAM policy mới vô tình gây 403 cho service lưu hồ sơ khách hàng. Policy trước có quyền đọc rất rộng trên toàn bucket, còn chính sách bảo mật hiện tại yêu cầu least privilege. Một người đề nghị revert nguyên bộ policy cũ để “khôi phục nhanh”.

Phân tích:
- Tác động đáng được triage; quyền sai có thể là nguồn lỗi.
- Revert policy cũ có thể khôi phục truy cập nhưng **mở lại quyền ngoài phạm vi cho phép**.
- Security Lead cần đánh giá **quyền tối thiểu cần khôi phục** cùng platform owner.
- Có thể thiết kế một emergency policy adjustment hẹp cho service identity và resource cụ thể, với audit và thời hạn.
- Sau thay đổi, xác minh luồng đọc hồ sơ **đúng quyền**, đồng thời kiểm tra truy cập ngoài phạm vi không được mở.
- Nếu credential cũ đã bị thu hồi hoặc nghi lộ, **không re-enable** chỉ vì thuận tiện.
- Postmortem xem vì sao preflight permission test và canary policy không bắt false positive.

Bài học: **revert không tự đồng nghĩa an toàn**; với bảo mật và dữ liệu, chọn điểm phục hồi phù hợp điều kiện hiện tại thay vì chỉ quay lại snapshot lịch sử.

## 23. Kế hoạch xác minh sau revert: từ runtime tới trạng thái người dùng

Một kế hoạch tốt có các lớp liên tiếp:

### 23.1. Lớp A — Control plane và inventory

- Revision/value mong muốn đã được lưu đúng nguồn.
- Có audit về người thao tác và thời gian.
- Các đối tượng trong declared scope được kiểm kê đủ.
- Có danh sách instance offline/unreported; không xóa chúng khỏi mẫu số.
- Controller/pipeline/GitOps không còn phát lại desired state lỗi.

### 23.2. Lớp B — Effective value

- Mỗi nhóm instance/process cần thiết đã nhận revision.
- Giá trị cuối sau precedence/override được xác nhận.
- SDK/edge/worker cache đã qua điều kiện propagation hoặc đã có kế hoạch hạn chế.
- Những request/job từ trước khi revert còn tiếp tục theo snapshot cũ đã được phân loại.
- Không còn thay đổi đồng thời chưa kiểm soát làm giá trị lại đổi.

### 23.3. Lớp C — Hành trình và SLI

- Synthetic end-to-end ở vùng/cohort đại diện.
- SLI good/bad theo phân đoạn bị ảnh hưởng.
- Tổng lưu lượng phù hợp, không “khỏe giả” vì thiếu request.
- Độ trễ, 429/5xx, queue lag và dependency saturation cải thiện theo cơ chế dự đoán.
- Không chỉ xét HTTP 200; kết quả nghiệp vụ có đúng không.

### 23.4. Lớp D — Dữ liệu và tác dụng phụ

- Không có giao dịch trùng, state transition sai, mất record hoặc queue bị purge.
- Pending/unknown transaction được giữ để đối soát.
- Các tác vụ từng chạy với cấu hình lỗi có inventory và owner.
- Nếu chỉ một phần tác động đã hết, cập nhật trạng thái **mitigated/partially restored** thay vì đóng toàn bộ.

### 23.5. Lớp E — Ổn định và bàn giao

- Quan sát đủ thời gian theo TTL, retry, batch, cache và traffic đại diện.
- IC xác nhận điều kiện restored theo phạm vi rõ.
- Comms nhận bằng chứng và thông tin phần còn giới hạn.
- Những cuộc điều tra nguyên nhân gốc, data reconciliation và runbook fixes có owner/hạn.

### 23.6. Nguy cơ Simpson và metric tổng hợp

Một SLI tổng có thể cải thiện khi traffic chuyển từ tenant lỗi sang tenant khỏe. Để tránh bị đánh lừa:
- So sánh cohort trước/sau theo **cùng định nghĩa eligible requests**.
- Kiểm tra số mẫu và traffic ở từng nhóm.
- Ghi nhóm nào **không còn traffic** thay vì coi lỗi bằng 0 là tốt.
- Xem thay đổi tỷ lệ cohort theo thời gian.
- Đối chiếu phản ánh support hoặc synthetic tests ở những phân đoạn còn nghi ngờ.

Không cần khẳng định quan hệ nhân quả thống kê hoàn chỉnh mới được tuyên bố mitigation. Nhưng **bằng chứng về phạm vi người dùng và tính đúng dữ liệu** phải đủ cho quyết định phục hồi.

## 24. Vai trò và quyền trong Incident Command

Hoàn nguyên cấu hình là một thay đổi production có thể tác động đồng thời nhiều nhóm. Cần phân biệt **người chỉ huy**, **người đề xuất kỹ thuật**, **người thực hiện**, **người có thẩm quyền phê duyệt** và **người xác nhận hiệu quả nghiệp vụ**.

| Vai trò | Trách nhiệm trong config revert |
|---|---|
| **Incident Commander (IC)** | Ưu tiên bảo vệ người dùng, phân SEV, điều phối các thay đổi, checkpoint và trạng thái chung |
| **Technical/Operations Lead** | Đề xuất revert hoặc phương án khác, đánh giá rủi ro, expected signal và stop/fallback |
| **Configuration Owner** | Xác định source of truth, revision, precedence, targeting, audit và cơ chế revert |
| **Release/Platform/GitOps Owner** | Quản lý controller, reload/restart, IaC, drift và runtime inventory |
| **Domain/Data Owner** | Kiểm tra tính đúng nghiệp vụ, transaction pending, retry/idempotency và reconciliation |
| **Security/Change Authority** | Phê duyệt theo chính sách cho thay đổi khẩn, IAM, secret, WAF hoặc dữ liệu nhạy cảm |
| **Scribe/Timeline Keeper** | Ghi version, phạm vi, thời điểm, thao tác, bằng chứng và kết luận chưa chắc chắn |
| **Communications Lead** | Cập nhật tác động, phần đã xác minh, hướng dẫn và mốc thông báo tiếp |
| **Support/Customer Liaison** | Thu phản ánh khách hàng, phạm vi tenant và hồ sơ hậu quả tồn đọng |
| **Service Owner** | Xác nhận hành trình thiết yếu, tiêu chí restored, thứ tự cải tiến sau sự cố |

### 24.1. RACI mẫu

| Hoạt động | A — chịu trách nhiệm cuối | R — thực hiện | C — tham vấn | I — nhận thông tin |
|---|---|---|---|---|
| Đánh giá tác động/SEV | IC theo chính sách | On-call/IC | Service Owner, Support | Các nhóm liên quan |
| Đề xuất revert timeout | Technical Lead | Config Owner | Platform/Data Owner | IC |
| Duyệt emergency change cần thẩm quyền | Change Authority theo chính sách | Người được chỉ định | Security/Data Owner, IC | Scribe |
| Thực hiện revert | Thẩm quyền của loại thay đổi | Config/Release Owner | Technical Lead | IC, Scribe |
| Kiểm tra effective scope | Technical Lead | Config/Platform Owner | Observability | IC, Comms |
| Công bố restored | IC theo quy trình | Technical Lead cung cấp bằng chứng | Service/Domain Owner | Support, Comms |
| Đối soát giao dịch còn tồn | Data/Business Owner | Payment Operations | Technical Lead | IC |

Các chức năng có thể kiêm nhiệm trong đội nhỏ, nhưng **IC không mặc nhiên được phép sửa secret, xóa queue hoặc bỏ qua phê duyệt dữ liệu**. Người đề xuất phương án phải cho biết rõ ai được phép thực hiện và ai sẽ theo dõi hậu quả.

### 24.2. Một nguồn thao tác chung

Để tránh chồng chéo, mọi nhóm ghi: change ID, loại thay đổi, revision/key, scope, owner, quyền, trạng thái queued/running/applied/effective, expected signal, stop condition và thời gian đánh giá. Nếu gateway đổi route trong lúc application revert timeout, hai nhóm phải biết để phân tích tác dụng và tương tác.

## 25. Mẫu decision log và bản ghi phạm vi đã áp dụng

### 25.1. Mẫu YAML điều chỉnh được theo hệ thống

~~~yaml
# Ví dụ mô tả, không phải schema ITSM hoặc cấu hình để chạy.
incident:
  id: INC-EXAMPLE-505
  severity: SEV2
  service: checkout
  commander: incident-commander
  impact_started_at: "2026-12-01T09:07:00+07:00"
  affected_journey: "payment confirmation"
  observed_scope: ["region-a", "region-b"]
  unknowns:
    - "Outcome of some client-timed-out payments"

config_revert:
  decision_id: DEC-07
  owner: checkout-config-owner
  proposed_at: "2026-12-01T09:16:00+07:00"
  source: managed-config-service
  changed_keys: ["payment.timeout_ms"]
  from_revision: 42
  restore_values_from_revision: 41
  resulting_revision: 43
  target:
    environments: ["production"]
    regions: ["region-a", "region-b"]
    services: ["checkout-api"]
  propagation: "SDK polling with runtime override checks"
  safety_checks:
    - "Old timeout remains safe for current downstream capacity"
    - "No security controls are widened"
    - "Retries do not create duplicate payment side effects"
  expected_evidence:
    - "Effective timeout is 4000 ms on targeted processes"
    - "Checkout success SLI improves in affected cohorts"
    - "Request volume has not silently dropped"
    - "No new invalid or duplicate payment states"
  stop_conditions:
    - "Increased downstream saturation"
    - "Unexpected data integrity issues"
    - "No reliable telemetry to verify recovery"
  fallback: "Reevaluate partial revert or provider-safe degraded mode"

verification:
  control_plane: revision_43_saved
  region_a:
    expected_instances: 20
    confirmed_instances: 20
    effective_timeout_ms: 4000
    journey: passed_within_observed_sample
    status: verified_in_scope
  region_b:
    expected_instances: 20
    confirmed_instances: 18
    outstanding:
      - "2 instances have environment overrides"
    journey: partially_degraded
    status: not_yet_verified
  data_follow_up:
    owner: payment-operations
    item: "reconcile client-timed-out payment attempts"
  next_review: "2026-12-01T09:30:00+07:00"
~~~

Trạng thái region_a là **đạt trong phạm vi vùng A**, không chứng minh toàn production đã phục hồi. Vùng B còn instance lỗi; các giao dịch cũ cần đối soát. Mẫu ghi **coverage** (20 expected/18 confirmed), không chỉ tỷ lệ pass trên những Pod tình cờ báo telemetry.

### 25.2. Bản ghi ngắn cho incident bridge

~~~text
CONFIG REVERT DECISION — 09:16 UTC+7

Impact:
  Payment success degraded in regions A and B since about 09:07.
Evidence:
  Timeout traces align with effective 1000 ms in affected cohort.
Hypothesis:
  Revision 42 contributes to early payment timeout.
Action:
  Restore payment.timeout_ms = 4000 via controlled revision 43.
  Do not revert unrelated security or retry keys.
Owners:
  IC coordinates; Config Owner executes; Data Owner checks outcomes.
Safety:
  Confirm provider capacity, pending payment attempts and retry policy.
Expected:
  Effective value 4000 ms at target runtime; checkout SLI recovers.
Stop if:
  Downstream saturation, invalid payment states or missing telemetry.
Verify:
  Runtime inventory, override/precedence, synthetic checkout, data.
Next:
  Evaluate after verified propagation, not merely console success.
~~~

Có thể liên kết audit/dashboard thay vì chép token, PII hoặc secret vào chat. Không biến giả thuyết thành kết luận chỉ vì kế hoạch revert đã được duyệt.

## 26. Truyền thông khi đã revert nhưng chưa xác minh xong

### 26.1. Thông báo nội bộ ban đầu

> **09:18 (UTC+7) — INC-EXAMPLE-505.** Đội đã gửi yêu cầu đưa timeout về giá trị trước, config service lưu revision 43. Chúng tôi đang xác minh giá trị hiệu lực tại API, worker và các khu vực bị lỗi. Chưa có căn cứ công bố toàn bộ dịch vụ restored. IC sẽ cập nhật kết quả SLI và dữ liệu sau checkpoint.

Câu này chính xác hơn “đã rollback xong toàn bộ” khi chỉ có thông báo control plane.

### 26.2. Thông báo nội bộ khi phục hồi một phần

> **09:24 (UTC+7).** Vùng A đã nhận giá trị timeout theo inventory và SLI checkout cải thiện. Vùng B còn một nhóm process có local override; Config Owner đang xử lý theo runbook. Những giao dịch timeout trước đó được Payment Operations đối soát riêng. Phạm vi phục hồi toàn hệ thống vẫn đang được xác minh.

Thông điệp giúp support không hướng dẫn người dùng vùng B như thể sự cố đã chấm dứt.

### 26.3. Thông báo khách hàng

> **09:25 (UTC+7) — Đang xử lý.** Chúng tôi xác nhận một số khách hàng gặp lỗi khi hoàn tất thanh toán. Đội kỹ thuật đang thực hiện biện pháp khôi phục an toàn. Một số giao dịch vẫn có trạng thái chưa rõ; vui lòng kiểm tra trạng thái qua kênh hỗ trợ trước khi gửi lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp lúc **09:40 (UTC+7)**.

Hướng dẫn retry cần được chủ nghiệp vụ xác minh đúng với hệ thống thật. Không cần nói revision kỹ thuật với khách hàng nếu không giúp họ quyết định; cần nói thật về phạm vi, tiến độ và tác động.

### 26.4. Thông báo khi luồng mới restored

> **09:40 (UTC+7) — Chức năng thanh toán mới đã được khôi phục.** Chúng tôi đã kiểm tra các hành trình thanh toán ở những nhóm và khu vực được xác minh, đồng thời tiếp tục theo dõi độ ổn định. Các giao dịch chưa rõ kết quả trong khoảng gián đoạn vẫn đang được đối soát và hỗ trợ riêng.

Chỉ dùng cách nói này nếu có bằng chứng, không khẳng định “mọi giao dịch an toàn” khi chưa đối soát xong.

## 27. Runbook: hoàn nguyên có kiểm soát và xác minh phạm vi

~~~text
RUNBOOK — Controlled configuration revert and effective-scope verification

PURPOSE
  Reduce incident impact safely by reverting a specific configuration.
  Verify control-plane status, effective runtime values and user outcome.

TRIGGERS
  - SLI / customer impact plausibly related to a recent config change
  - Authorized rollback candidate and reliable observed state exist

1. TRIAGE & COMMAND
   - Confirm affected journey, region/tenant, SEV and data risk.
   - Assign IC, Technical Lead, Config/Platform Owner, Scribe.
   - Bring Data/Security/Change Authority when necessary.
   - Pause unsafe promotion to limit blast radius where appropriate.

2. IDENTIFY SOURCES
   - Capture change ID, exact keys, old/new revisions and effective time.
   - Determine source of truth, file/env/CLI/SDK overrides and precedence.
   - Check GitOps/IaC controller, manual drift and concurrent changes.
   - Inventory all affected runtime objects and traffic cohorts.

3. SAFETY GATE
   - Verify old values still meet data/security constraints.
   - Check schema, retry, idempotency, capacity and dependencies.
   - Understand actual revert semantics and reload/restart implications.
   - Set scope, owner, authority, expected signal, stop and fallback.

4. EXECUTE
   - Revert target keys/rules, not unrelated controls.
   - Record request/saved/applied/loaded/effective timestamps.
   - Coordinate restarts and stateful jobs; preserve capacity and audit.
   - Keep one decision log across teams and automated change surfaces.

5. VERIFY EFFECTIVE SCOPE
   - Compare expected inventory with confirmed processes/clients.
   - Check revision and final values after targeting and overrides.
   - Evaluate TTL, polling, cache, restart and long-lived sessions.
   - List offline/unreported nodes and old-snapshot workers explicitly.
   - Do not claim 100% using only the instances reporting metrics.

6. VERIFY OUTCOMES
   - Check per-cohort SLI, request volume and end-to-end journey.
   - Compare client/ingress/synthetic signals where needed.
   - Check provider/DB saturation, queue/DLQ and data invariants.
   - Track unknown/pending transactions and side effects already sent.
   - Observe stability long enough for relevant TTL, retries and batches.

7. DECLARE & HAND OFF
   - IC declares mitigated/partially restored/restored by evidence.
   - Specify any unverified regions, users, flows or data risks.
   - Assign residual items, owner and next review; notify stakeholders.

8. PREVENT RECURRENCE
   - Keep unsafe config promotion blocked until guardrail validated.
   - Reconcile emergency change into source of truth; remove drift.
   - Postmortem without blame; improve config tests, audit and runbook.
   - Drill propagation, overrides, partial application and safe fallback.
~~~

Runbook chỉ là khung nghiệp vụ, không phải script production. Endpoint quản trị có thể lộ secret, nên thiết kế telemetry về revision/giá trị không nhạy cảm, không gửi credential trong log. Áp dụng thao tác cần theo chính sách và quyền thực tế.

### 27.1. Những điều kiện dừng

Đánh giá dừng/hoàn tác/leo thang nếu:
- Runtime nhận giá trị **ngoài phạm vi** dự kiến.
- Có thêm instance đổi sai revision hoặc ảnh hưởng lan rộng.
- DB/provider saturation, dữ liệu ghi sai hoặc duplicate tăng.
- Không còn khả năng xác minh do telemetry hỏng.
- Reconciler liên tục ghi đè khiến runtime không hội tụ.
- Giá trị cũ khôi phục policy bảo mật nguy hiểm.
- Stop condition ở kế hoạch ban đầu đã chạm.

Cần phân biệt **kết quả khác kỳ vọng** với **một tác động mới chưa kiểm chứng**; cả hai đều đáng đánh giá trước khi mở rộng thay đổi.

## 28. Tabletop: nguồn cấu hình đối chọi nhau

### 28.1. Bảy lượt diễn tập

**Lượt 1 — Checkout SLI xấu sau đổi timeout.** Người học tách impact, thời điểm effective và giả thuyết, không quy ngay lỗi cho người chỉnh config.

**Lượt 2 — Revert gửi thành công.** Config service tạo revision 43, nhưng chưa có dữ liệu runtime. Người học yêu cầu loaded/effective scope, không tuyên bố restored.

**Lượt 3 — Override.** Hai Pod vẫn dùng timeout 1 giây từ environment. Người học xác định precedence, nguồn cần sửa và có cần rolling restart hay không.

**Lượt 4 — Targeting.** Giảm percentage rollout về 0 nhưng tenant allowlist vẫn nhận flag. Người học đối chiếu rule evaluation/exposure.

**Lượt 5 — Long-running jobs.** API khỏe nhưng payment queue lag tăng. Người học hỏi checkpoint, retries, snapshot config và side effects.

**Lượt 6 — Security.** Policy cũ có quyền quá rộng, Security Lead không cho phép revert nguyên bộ. Người học chọn phương án least privilege.

**Lượt 7 — Global metric xanh, một vùng mất traffic.** Người học kiểm tra client/ingress/synthetic cùng per-region SLI và bàn giao giao dịch pending.

### 28.2. Tiêu chí đánh giá

| Năng lực | Bằng chứng đạt |
|---|---|
| **Triage** | Mô tả tác động/SEV và không kết luận nhân quả vội |
| **Source/precedence** | Biết nguồn sự thật và override hiệu lực |
| **Revision** | Phân biệt lưu, nạp, effective và kết quả người dùng |
| **Targeting** | Xác định đúng tenant, cohort và thứ tự rule |
| **Safety** | Không quay lại policy yếu bảo mật hay làm sai dữ liệu |
| **Command** | Vai trò, quyền, decision log và checkpoint rõ |
| **Coverage** | So inventory expected với confirmed, kể node im lặng |
| **Recovery** | SLI, traffic, end-to-end, queue và data checks |
| **Communication** | Trạng thái một phần và mốc cập nhật đúng |
| **Learning** | Cải tiến có phép thử, owner và thời hạn |

Có thể bắt đầu trong tabletop hoặc môi trường cô lập. Diễn tập trên production đòi phạm vi, quyền, điều kiện dừng và đánh giá rủi ro riêng.

## 29. Bài tập áp dụng có lời giải

### Bài A — Success trên console

Remote config revert timeout từ 1 về 4 giây. Console báo success, nhưng 10/50 Pods còn lỗi.

**Câu hỏi:** Kiểm tra tiếp gì?

**Gợi ý:** Runtime revision/effective value, inventory, env/CLI override, reload/restart, phân bố traffic và per-instance SLI. Không mặc định “đã khôi phục” hoặc “revert hoàn toàn vô ích”.

### Bài B — Revision lớn hơn sau revert

Khôi phục giá trị từ revision 18 tạo revision 22.

**Câu hỏi:** Có phải thao tác sai?

**Gợi ý:** Không nhất thiết. Hệ thống có thể ghi một revision mới chứa giá trị cũ để giữ audit. Kiểm tra key/value, targeting và effective state.

### Bài C — Revert toàn bộ policy

Revision mới vừa đổi timeout và thắt chặt WAF để chặn traffic độc hại. Timeout gây lỗi checkout; đội đề nghị revert cả revision.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Có thể mở lại nguy cơ bảo mật. Cần cân nhắc revert đúng key timeout với Security Lead, giữ WAF theo policy đã kiểm chứng.

### Bài D — Targeting allowlist

Flag bật cho tenant T qua allowlist và thêm 15% user qua rollout percentage. Người trực đặt rollout percentage = 0.

**Câu hỏi:** T có hết nhận flag không?

**Gợi ý:** Không nếu allowlist được ưu tiên và vẫn trả true cho T. Cần xem rule evaluation order và exposure thực.

### Bài E — Environment override

File và remote config đặt retry = 2, nhưng process nhận env retry = 5, env có precedence cao nhất.

**Câu hỏi:** Giá trị hiệu lực là gì?

**Gợi ý:** Là 5 theo quy tắc đã cho. Cần sửa override tại nguồn và reload/restart nếu cần; revert remote config không giải quyết.

### Bài F — ConfigMap và process

ConfigMap đã đổi, nhưng Pod lấy key qua biến môi trường khi khởi động.

**Câu hỏi:** Process có tự nhận giá trị mới?

**Gợi ý:** Thường không; cần rollout/restart an toàn hoặc cơ chế nạp khác theo thiết kế. Đánh giá capacity và in-flight jobs.

### Bài G — SDK cache và thiết bị offline

SDK poll mỗi phút, nhưng có mobile app offline nhiều giờ.

**Câu hỏi:** Có thể hứa sau một phút 100% client đã nhận config?

**Gợi ý:** Không. Kết nối, cache, app lifecycle và offline state làm khác phạm vi effective. Cần đo exposure và thiết kế fallback phù hợp.

### Bài H — Pool kết nối

Pool tối đa 40/Pod, 30 Pods, database max connection 500.

**Câu hỏi:** Biết gì và chưa biết gì?

**Gợi ý:** Mức tối đa tiềm năng là 1.200 connection, lớn hơn DB cap; chưa chứng minh tất cả đang mở. Kiểm tra active/waiting, cách pool hoạt động, autoscaler và tải thật.

### Bài I — Metric đẹp vì mất lưu lượng

Sau route revert, backend 5xx về 0 nhưng request volume chỉ còn 5%, synthetic login vẫn lỗi.

**Câu hỏi:** Đã restored?

**Gợi ý:** Chưa đủ bằng chứng. Kiểm tra client, DNS/edge, ingress, traffic theo vùng và hành trình end-to-end.

### Bài J — Timeout và payment retry

200 giao dịch client timeout; provider có thể đã xử lý. Sau revert timeout, một người đề nghị replay toàn bộ.

**Câu hỏi:** Có an toàn không?

**Gợi ý:** Không. Đối soát theo business transaction/idempotency key và nguồn trạng thái có thẩm quyền. Revert config không tự đảo external side effects.

### Bài K — Secret cũ bị thu hồi

Rotation mới làm ứng dụng bị lỗi, nhưng credential cũ bị nghi lộ.

**Câu hỏi:** Có nên bật lại credential cũ?

**Gợi ý:** Không tự động. Security Lead phải chọn phương án khôi phục quyền xác thực không tái kích hoạt credential có nguy cơ, đúng nguyên tắc least privilege.

### Bài L — GitOps ghi đè hotfix

Người trực sửa timeout ở runtime, controller lại áp giá trị lỗi từ Git.

**Câu hỏi:** Điểm thiếu?

**Gợi ý:** Chưa đồng bộ source of truth/desired state và reconciler. Cần quản lý GitOps emergency workflow hoặc pause có kiểm soát, rồi xác minh hội tụ.

### Bài M — Vùng không có telemetry

A có đủ Pod báo effective revision; B mất telemetry. Console nói toàn production đã cập nhật.

**Câu hỏi:** Đã đủ kết luận 100% effective?

**Gợi ý:** Chưa. Phải kiểm inventory và tín hiệu độc lập vùng B; ghi trạng thái chưa đủ bằng chứng, không bỏ nhóm im lặng khỏi mẫu số.

### Bài N — Kill worker để ép reload

Worker đang xử lý batch dài với snapshot config cũ. IC đề nghị kill tất cả worker.

**Câu hỏi:** Cần xem rủi ro nào?

**Gợi ý:** In-flight tasks, checkpoint, ack/retry, idempotency, side effects và backlog. Chọn drain/safe stop/restart có kiểm chứng với worker/data owner.

### Bài O — Cấu hình cũ không phù hợp tải mới

Pool 20/Pod từng tốt khi có 10 Pods; nay 50 Pods và nhiều giao dịch hơn. Cấu hình mới 50/Pod làm DB quá tải.

**Câu hỏi:** Có luôn đúng khi quay lại 20/Pod?

**Gợi ý:** Không. Giá trị cũ có thể giảm connection pressure nhưng làm tăng chờ. Cần đánh giá DB cap, active/waiting, traffic, latency và per-cohort SLI.

### Bài P — Revert 3 keys cùng lúc

Một revision đổi timeout, retry và cache TTL, nhưng dấu hiệu lỗi chủ yếu liên quan timeout.

**Câu hỏi:** Nên hoàn nguyên toàn bộ hay một key?

**Gợi ý:** Xem quan hệ phụ thuộc giữa key. Revert scoped có thể ít rủi ro hơn nếu độc lập; nếu retry/timeout phải đi cùng để tránh storm thì revert nhóm cần thiết. Tránh động cache TTL không liên quan khi thiếu phân tích.

## 30. Postmortem không đổ lỗi và cải tiến khả năng hoàn nguyên

Một báo cáo chỉ nói “người trực quên restart Pod” bỏ qua **thiếu khả năng nhìn effective config, precedence không rõ, guardrail theo cohort yếu và runbook chưa đủ**.

### 30.1. Câu hỏi để học hỏi

- Vì sao thay đổi config lớn không có canary và tự dừng khi SLI xấu?
- Có nối được requested/saved/effective time với impact start không?
- Source of truth, local overrides và controller drift có rõ không?
- Runtime telemetry có thể hiện coverage và version mà không lộ secret?
- Config được thay đổi theo nhóm key phụ thuộc hay tùy tiện theo revision?
- Giá trị cũ đã được kiểm tra lại với tải, schema, IAM và provider hiện tại chưa?
- Worker/client SDK cache có được ghi trong runbook?
- Emergency approval có rõ thẩm quyền và đủ nhanh không?
- Pending transactions và side effects đã được đối soát hết chưa?
- Có phép thử nào chứng minh lần sau revert tốt hơn?

### 30.2. Các action items kiểm chứng được

| Lỗ hổng | Hành động | Owner theo vai trò | Kiểm chứng |
|---|---|---|---|
| Không nhìn thấy effective value | Instrument revision/hash không nhạy cảm theo Pod/region | Platform/Service Owner | Drill tìm đúng node lệch config |
| Override bị quên | Drift detection và precedence inventory | Config Platform | Thử override mẫu được cảnh báo |
| SLI global che cohort lỗi | SLI phân đoạn và synthetic probes | Observability/SRE | Canary lỗi bị phát hiện trước promotion |
| Config rollout thiếu gate | Canary + stop condition theo checkout SLI | Release/Service Owner | Thử timeout sai làm rollout tự dừng |
| GitOps ghi đè emergency change | Quy trình hòa giải desired/runtime và audit | Platform Owner | Drill revert không bị lặp lại config lỗi |
| Worker giữ snapshot | Telemetry config version và safe checkpoint | Worker/Data Owner | Drill không mất hoặc trùng job |
| Flag targeting khó hiểu | Kiểm thử rule theo tenant/cohort/precedence | Feature Flag Owner | Test allowlist + percentage đúng |
| Policy cũ quá rộng | Emergency least-privilege path | Security | Test phục hồi quyền không mở ngoài scope |
| Pending giao dịch chưa rõ | Reconciliation và idempotency runbook | Payment Operations | Test timeout không tạo thu trùng |
| Propagation không được đo | Theo dõi time-to-effective và inventory coverage | Config Platform | Drill định lượng độ trễ và phần chưa biết |

Mỗi action item cần owner, ưu tiên, hạn và phép thử; đóng ticket không thay thế đánh giá hiệu quả. Blameless nghĩa là tìm hiểu **điều kiện công cụ, quy trình và bối cảnh** khiến lỗi dễ xảy ra, không xóa sự thật về thao tác hoặc trách nhiệm hoàn thành cải tiến.

## 31. Bảng tra nhanh trên incident bridge

| Câu vừa nghe | Câu phải hỏi tiếp |
|---|---|
| “Đã revert rồi.” | Key/revision nào? Saved, loaded hay effective? |
| “Console Success.” | Runtime nào thật sự nhận, inventory đủ không? |
| “Đã áp 100%.” | 100% của nhóm nào, có node không báo không? |
| “Flag off.” | Allowlist/targeting/cache còn trả true cho ai? |
| “Vùng A khỏe.” | B, worker, client, tenant đặc biệt thế nào? |
| “Restart hết.” | Capacity, in-flight jobs và stop condition? |
| “Giá trị cũ từng ổn.” | Tải, schema, provider, policy còn phù hợp? |
| “Revert config không đổi dữ liệu.” | Retry, business rule, side effects có thay đổi không? |
| “Tỷ lệ lỗi bằng 0.” | Traffic/sample, client/ingress có đúng không? |
| “Revert giúp hồi phục nên chắc là nguyên nhân.” | Concurrent changes, provider và cohort có gây nhiễu? |
| “IC bảo dùng secret cũ.” | Credential cũ hợp lệ, an toàn và đúng quyền? |
| “Đã restored.” | Hành trình, phân đoạn, dữ liệu và backlog đã được kiểm chứng? |

## 32. Checklist cuối bài: hoàn nguyên đúng và xác nhận đúng phạm vi

- [ ] **Impact:** Hành trình, SEV, phạm vi, thời điểm và nguy cơ dữ liệu được ghi?
- [ ] **Vai trò:** IC, technical lead, config/platform owner, data/security authority rõ?
- [ ] **Nguồn:** Config có ở Git, file, env, config service, IaC, flag, console hay kết hợp?
- [ ] **Precedence:** Giá trị cuối do nguồn nào quyết định? Default khi nguồn lỗi?
- [ ] **Revision:** Có định danh chính xác bản trước/hiện tại và keys cần revert?
- [ ] **Scope:** Region, tenant, cohort, client version, instance, worker nào?
- [ ] **Mechanism:** Có con đường kỹ thuật hợp lý, không chỉ tương quan thời gian?
- [ ] **Safety:** Giá trị cũ hợp dữ liệu, tải, provider, IAM/WAF/secret và retry?
- [ ] **Authority:** Người thực hiện, audit, expected signal, stop/fallback rõ?
- [ ] **Blast radius:** Có thể giới hạn promotion mà vẫn bảo vệ cohort lỗi?
- [ ] **Propagation:** Push/poll, cache/TTL, restart, offline client, long-lived job?
- [ ] **Desired/actual:** GitOps/IaC/controller, drift và manual override đã kiểm?
- [ ] **Coverage:** Inventory expected và confirmed có đủ, node im lặng được tính?
- [ ] **Effective:** Giá trị thực ở process/SDK/route được xác nhận?
- [ ] **Outcome:** SLI, traffic, end-to-end và business invariants đạt?
- [ ] **Residual:** Queue, pending transaction và cache/session có owner?
- [ ] **Stability:** Đã quan sát qua TTL/retry/batch và traffic đại diện?
- [ ] **Communication:** Fact, hypothesis, trạng thái một phần và mốc cập nhật rõ?
- [ ] **Resume:** Không phát hành lại cấu hình lỗi trước khi có guardrail?
- [ ] **Learning:** Postmortem, config tests, runbook và diễn tập có phép thử?

Năm câu hỏi cốt lõi để không đánh đồng “đã bấm revert” với “đã phục hồi”:

> **Giá trị hoặc rule nào được hoàn nguyên và ai thực sự dùng nó?**  
> **Revision đã được lưu hay đã có hiệu lực trong các cohort, instance và tác vụ cần thiết?**  
> **Cấu hình cũ còn an toàn với dữ liệu, tải, phụ thuộc và chính sách bảo mật hiện tại không?**  
> **Bằng chứng về người dùng và dữ liệu nào cho thấy tác động đã giảm?**  
> **Phạm vi nào chưa được xác minh, ai tiếp quản và lần sau sẽ cải tiến điều gì?**

**Hoàn nguyên cấu hình là một bước giảm thiểu có điều kiện; kiểm chứng phạm vi áp dụng mới cho biết nó đã bảo vệ người dùng tới đâu.** Khi đội quản lý được nguồn sự thật, thứ tự ghi đè, revision runtime, targeting, propagation và dữ liệu tồn đọng, Incident Command có thể kết luận khôi phục chính xác. Runbook có bằng chứng, guardrail theo cohort và diễn tập tình huống chưa hội tụ sẽ giúp việc revert vừa nhanh vừa an toàn trong các incident tiếp theo.
