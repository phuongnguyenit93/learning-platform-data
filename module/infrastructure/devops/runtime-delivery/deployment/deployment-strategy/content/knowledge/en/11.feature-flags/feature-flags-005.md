# Chọn giá trị mặc định an toàn khi dịch vụ quản lý cờ không truy cập được

> **Chương:** Cờ tính năng  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dịch vụ quản lý cờ (control plane) với thành phần đánh giá cờ tại ứng dụng (evaluation/data plane).
2. Chọn giá trị fallback dựa trên tác động khi một tính năng được bật hoặc tắt, thay vì mặc định mọi cờ đều false.
3. Phân biệt fail-open, fail-closed, last-known-good và code default.
4. Thiết kế cache, TTL, bootstrap và hành vi khi cấu hình cờ cũ hoặc không tồn tại.
5. Bảo đảm ứng dụng tiếp tục phục vụ an toàn khi không kết nối được dịch vụ quản lý cờ.
6. Xây dựng telemetry, kiểm thử lỗi mạng và runbook cho sự cố feature flag.
7. Nhận biết khi nào feature flag không phù hợp để thay thế cơ chế phân quyền hoặc công tắc khẩn cấp độc lập.

## 1. Vấn đề: dịch vụ quản lý cờ có thể không truy cập được

Feature flag cho phép thay đổi hành vi ứng dụng mà không cần phát hành lại binary/image. Nhóm vận hành có thể bật một tính năng mới cho một cohort, tắt một luồng gây lỗi hoặc thay đổi hành vi theo môi trường.

Tuy nhiên, dịch vụ quản lý cờ cũng là một dependency. Nó có thể gặp sự cố do:

- Mất kết nối mạng, DNS hoặc route.
- TLS certificate hết hạn hoặc lỗi xác thực.
- Dịch vụ quản lý cờ quá tải, rate limit hoặc timeout.
- SDK không tải được cấu hình lúc khởi động.
- Cache cục bộ bị mất sau khi Pod restart.
- Snapshot cấu hình bị lỗi định dạng hoặc không tương thích schema.
- Quy trình cập nhật cấu hình bị gián đoạn giữa chừng.

Nếu ứng dụng gọi dịch vụ quản lý cờ đồng bộ cho mọi request, sự cố ở dependency này có thể lan thành lỗi toàn bộ API. Nếu ứng dụng đánh giá cờ tại chỗ nhưng không có fallback, cache hoặc quy tắc an toàn, hành vi khi mất kết nối có thể khó dự đoán.

**Câu hỏi thiết kế cốt lõi:** khi không thể lấy trạng thái cờ mới nhất, ứng dụng nên tiếp tục với cấu hình nào để giảm rủi ro cho người dùng, dữ liệu và hệ thống?

Không có một giá trị mặc định đúng cho tất cả cờ. Tắt tính năng thường an toàn với một tính năng thử nghiệm tùy chọn, nhưng có thể gây hại nếu cờ đang điều khiển một quy trình bắt buộc. Bật cờ có thể duy trì nghiệp vụ, nhưng cũng có thể kích hoạt thao tác ghi dữ liệu hoặc tác dụng phụ chưa được kiểm soát.

## 2. Phân biệt control plane và evaluation plane

### 2.1. Dịch vụ quản lý cờ không nên nằm trên đường xử lý request

Một kiến trúc thường gặp gồm:

- **Control plane:** giao diện/API quản lý flag, rule, targeting, rollout percentage, audit và phân phối cấu hình.
- **SDK hoặc evaluator trong ứng dụng:** nhận snapshot cấu hình, cache và đánh giá cờ tại chỗ theo context của request/user/tenant.
- **Ứng dụng:** dùng kết quả evaluation để chọn code path.

Sơ đồ:

```mermaid
flowchart TD
    O[Operator / Release pipeline] --> CP[Feature flag control plane]
    CP -->|Config update / stream / polling| SDK[SDK và local evaluator]
    SDK --> Cache[Snapshot cache]
    R[Request + user/tenant context] --> APP[Application]
    Cache --> SDK
    SDK -->|Flag value + reason| APP
    APP --> DEP[Database / Queue / Services]
    CP -. unavailable .-> SDK
    SDK -. last-known-good / default .-> APP
```

Khi control plane mất kết nối, SDK có thể tiếp tục đánh giá bằng snapshot cục bộ. Điều này giúp giảm phụ thuộc mạng trong đường xử lý request.

Nếu mỗi request phải gọi API quản lý cờ để hỏi giá trị, độ trễ và khả năng sẵn sàng của ứng dụng sẽ phụ thuộc trực tiếp vào dịch vụ đó. Với các cờ cần đánh giá thường xuyên, nên ưu tiên local evaluation hoặc cơ chế cache có giới hạn rõ ràng.

### 2.2. Hai loại lỗi cần xử lý riêng

| Tình huống | Ảnh hưởng | Cách xử lý thường phù hợp |
|---|---|---|
| Control plane không truy cập được, SDK vẫn có snapshot | Không nhận được thay đổi mới; evaluation tại chỗ vẫn chạy | Dùng last-known-good theo chính sách tuổi dữ liệu |
| SDK chưa từng tải được cấu hình | Không có snapshot để đánh giá | Dùng code default đã khai báo hoặc chặn khởi động nếu cấu hình là bắt buộc |
| Cache bị mất sau restart | Pod mới không có dữ liệu gần nhất | Bootstrap từ snapshot an toàn hoặc code defaults |
| Cấu hình tải về không hợp lệ | Có nguy cơ áp dụng trạng thái dở dang | Giữ snapshot hợp lệ gần nhất, từ chối snapshot lỗi |
| Evaluation SDK lỗi | Ứng dụng không xác định được kết quả cờ | Dùng fallback theo từng flag và ghi nhận evaluation error |
| Control plane hoạt động nhưng dữ liệu flag sai | Ứng dụng nhận giá trị hợp lệ về cú pháp nhưng nguy hiểm về nghiệp vụ | Validation, review, audit và rollback cấu hình |

**Không đồng nhất “không kết nối được” với “flag=false”.** Đó là hai trạng thái khác nhau và nên được quan sát riêng.

## 3. Chọn default theo rủi ro của từng cờ

### 3.1. Quy tắc đầu tiên: định nghĩa rõ ý nghĩa của cờ

Trước khi chọn default, cần trả lời:

1. Cờ bật thì hệ thống làm gì?
2. Cờ tắt thì hệ thống làm gì?
3. Nếu dùng giá trị sai trong 30 phút, hậu quả lớn nhất là gì?
4. Hành vi nào giữ được dữ liệu, quyền truy cập và khả năng phục vụ an toàn?
5. Có thể khôi phục bằng cách đổi cờ, hay đã phát sinh tác dụng phụ không thể đảo ngược?

Tránh đặt tên mơ hồ như **new_behavior** hoặc dùng cờ phủ định kép. Tên nên mô tả hành vi được bật, ví dụ **enable_new_checkout**, **use_new_search_index** hoặc **enable_bulk_export**.

### 3.2. Ma trận chọn giá trị fallback

| Loại cờ | Khi bật | Khi tắt | Fallback thường cân nhắc | Lý do |
|---|---|---|---|---|
| Tính năng mới chưa ổn định | Chạy code path mới | Giữ hành vi cũ | Tắt | Giảm phạm vi ảnh hưởng khi không biết trạng thái mới nhất |
| Tối ưu hiệu năng tùy chọn | Dùng cache/algorithm mới | Dùng đường xử lý ổn định | Tắt nếu đường cũ còn an toàn | Ưu tiên tính đúng đắn hơn tối ưu chưa xác minh |
| Tác vụ tốn tài nguyên | Cho phép export/batch lớn | Từ chối hoặc trì hoãn tác vụ | Tắt hoặc giới hạn | Tránh làm cạn tài nguyên |
| Tính năng cần thiết cho nghiệp vụ | Cho phép quy trình chính | Quy trình bị vô hiệu | Có thể bật nếu đã được chứng minh an toàn | Tắt có thể gây gián đoạn nghiệp vụ |
| Kill switch để ngừng một hoạt động nguy hiểm | Cho phép hoạt động (nếu cờ đặt theo hướng enable) | Dừng hoạt động | Chọn hướng biểu diễn rõ; cần đường điều khiển khẩn cấp độc lập | Khi control plane mất kết nối, không thể nhận lệnh tắt mới |
| Quy tắc truy cập/bảo mật | Cho phép truy cập | Từ chối truy cập | Từ chối khi không xác định | Không được mở quyền chỉ vì dependency lỗi |
| Migration hoặc ghi dữ liệu mới | Ghi schema/format mới | Giữ định dạng cũ | Thường tắt nếu code cũ còn tương thích | Tránh ghi dữ liệu mà bản cũ không đọc được |
| Thử nghiệm giao diện | Hiển thị biến thể mới | Hiển thị trải nghiệm hiện tại | Tắt biến thể mới | Giữ trải nghiệm ổn định |

Bảng là định hướng, không phải luật cứng. Giá trị an toàn phụ thuộc hậu quả cụ thể và khả năng duy trì hành vi cũ.

### 3.3. Không phải lúc nào false cũng là fail-safe

Ví dụ:

- **enable_new_payment_flow=false** có thể đưa người dùng về luồng thanh toán cũ đã được kiểm chứng.
- **disable_recommendation_engine=false** có thể khiến engine tiếp tục chạy và làm quá tải hệ thống. Tên phủ định khiến việc chọn default dễ nhầm.
- **allow_sensitive_export=true** có thể mở một hành động nhạy cảm khi evaluator gặp lỗi.
- **enable_legacy_writer=false** có thể vô tình tắt đường ghi duy nhất đang hoạt động.

Hãy mô tả **hành vi cuối cùng** của mỗi giá trị, không chỉ ghi true/false. Trong tài liệu cờ, nên có owner, mục đích, trạng thái mặc định, hậu quả khi bật/tắt và thời hạn tồn tại.

### 3.4. Tách feature flag khỏi authorization

Feature flag dùng để điều khiển phát hành hoặc hành vi sản phẩm. Nó không nên là cơ chế duy nhất để quyết định người dùng có quyền đọc, sửa, xuất hoặc xóa dữ liệu hay không.

Nếu dịch vụ quản lý cờ lỗi:

- Quyết định phân quyền phải tiếp tục dựa trên authorization policy đáng tin cậy.
- Khi không thể xác minh quyền, thường phải từ chối thao tác nhạy cảm (fail-closed).
- Không đặt mặc định “cho phép” chỉ để ứng dụng tiếp tục hoạt động.
- Có thể dùng flag để bật/tắt một tính năng sau khi authorization đã thành công, nhưng flag không thay thế kiểm tra quyền.

## 4. Fail-open và fail-closed

### 4.1. Định nghĩa theo hành động

- **Fail-open:** khi không xác định được trạng thái, hệ thống cho phép hành động hoặc tiếp tục theo hướng ít hạn chế hơn.
- **Fail-closed:** khi không xác định được trạng thái, hệ thống từ chối hoặc vô hiệu hóa hành động đang xét.

Hai cách này không đồng nghĩa với true/false trong mọi hệ thống. Cần xác định hành động được bảo vệ là gì.

Ví dụ với cờ **enable_bulk_export**:

- Fail-open: evaluator lỗi thì cho phép export.
- Fail-closed: evaluator lỗi thì không cho phép export.

Với cờ **enable_legacy_read_path**, fail-closed theo nghĩa “tắt flag” có thể làm mất đường đọc ổn định. Vì vậy phải đánh giá ngữ nghĩa cờ trước khi gán nhãn.

### 4.2. Chọn theo mức độ nhạy cảm

| Hành động | Hướng xử lý khi không xác định được cờ |
|---|---|
| Truy cập dữ liệu nhạy cảm | Authorization độc lập; từ chối nếu không xác minh được quyền |
| Ghi dữ liệu theo schema mới | Không bật đường ghi mới nếu chưa xác minh compatibility |
| Gửi email, webhook hoặc thanh toán | Tránh tạo tác dụng phụ ngoài ý muốn; dùng idempotency và quy tắc nghiệp vụ |
| Tính năng UI tùy chọn | Giữ giao diện/hành vi ổn định |
| Tính năng tiêu tốn tài nguyên | Giới hạn hoặc tắt chức năng bổ sung |
| Quy trình cốt lõi có fallback đã kiểm chứng | Có thể tiếp tục qua đường cũ |
| Công tắc dừng khẩn cấp | Cần kênh điều khiển độc lập, không phụ thuộc duy nhất vào control plane đang lỗi |

### 4.3. Thiết kế theo từng flag, không dùng một default chung

Một ứng dụng có thể có nhiều cờ với mức rủi ro khác nhau. Nếu SDK có một giá trị fallback chung cho mọi cờ, một sự cố có thể khiến toàn bộ ứng dụng rơi vào hành vi sai.

Nên định nghĩa fallback ngay tại nơi khai báo/evaluate flag:

- Giá trị mặc định an toàn được review cùng code.
- Có thể khác nhau giữa các flag.
- Khi config không tồn tại hoặc evaluation lỗi, SDK trả fallback đã khai báo.
- Ghi lại reason để phân biệt giá trị từ remote config, cache hay default.
- Không để caller tùy ý chọn default khác nhau cho cùng một flag mà không có quy ước.

## 5. Last-known-good: dùng cấu hình hợp lệ gần nhất

### 5.1. Khái niệm

**Last-known-good (LKG)** là snapshot cấu hình cờ gần nhất đã được tải, xác thực và chấp nhận hợp lệ. Khi control plane không truy cập được, SDK tiếp tục dùng snapshot này thay vì lập tức chuyển mọi flag về code default.

Ví dụ:

1. Lúc 10:00, SDK tải snapshot revision 42 thành công.
2. Lúc 10:05, control plane mất kết nối.
3. Ứng dụng vẫn đánh giá flag bằng revision 42.
4. Khi kết nối phục hồi, SDK tải revision mới, validate rồi chuyển sang snapshot mới.

LKG giảm tác động của một outage ngắn. Tuy nhiên, snapshot có thể chứa quyết định cũ: ví dụ một flag đã được bật trước sự cố nhưng sau đó nhóm vận hành muốn tắt vì phát hiện lỗi. Nếu SDK không nhận được cập nhật mới, flag vẫn ở trạng thái cũ.

Vì vậy LKG phải có **giới hạn tuổi dữ liệu** và chính sách riêng cho cờ quan trọng.

### 5.2. TTL và max staleness

Phân biệt:

- **Refresh interval:** tần suất SDK cố lấy cấu hình mới.
- **TTL/freshness:** khoảng thời gian snapshot được xem là mới.
- **Max staleness:** tuổi tối đa cho phép tiếp tục dùng snapshot cũ khi control plane không truy cập được.

Không nhất thiết TTL của cache bằng max staleness. Có thể refresh mỗi 30 giây nhưng chấp nhận LKG tối đa 30 phút; sau đó dùng fallback theo từng flag hoặc chuyển sang degraded mode.

| Tuổi snapshot | Hành vi gợi ý |
|---|---|
| Còn mới | Dùng snapshot hiện tại, tiếp tục refresh nền |
| Quá refresh interval nhưng chưa quá max staleness | Tiếp tục LKG, ghi cảnh báo và retry có backoff |
| Vượt max staleness | Áp dụng fallback theo từng flag; có thể hạn chế một số chức năng |
| Không có snapshot hợp lệ | Dùng code default; nếu config bắt buộc cho an toàn, không nhận traffic nghiệp vụ liên quan |

Giá trị thời gian phải dựa trên mức độ rủi ro và tốc độ thay đổi cờ. Cờ giao diện có thể chấp nhận snapshot cũ lâu hơn một cờ điều khiển ghi dữ liệu hoặc giới hạn truy cập.

### 5.3. Cập nhật snapshot nguyên tử

Không ghi đè cache từng flag một cách tùy tiện. Nếu quá trình tải bị ngắt giữa chừng, ứng dụng có thể đánh giá một tập flag gồm giá trị cũ và mới không nhất quán.

Một quy trình an toàn:

1. Tải toàn bộ snapshot hoặc một phiên bản delta có đủ thông tin.
2. Kiểm tra schema, version, chữ ký/integrity nếu có và thời gian phát hành.
3. Validate kiểu dữ liệu, targeting rule và giá trị flag.
4. Đưa snapshot vào vùng tạm.
5. Chỉ khi tất cả kiểm tra đạt mới swap sang snapshot mới một cách nguyên tử.
6. Giữ snapshot trước đó để phục hồi nếu evaluation sau cập nhật phát hiện lỗi.

Không áp dụng snapshot rỗng hoặc lỗi như thể đó là cấu hình hợp lệ.

### 5.4. Lưu cache ở đâu?

| Cách lưu | Ưu điểm | Rủi ro/điểm cần xét |
|---|---|---|
| In-memory trong SDK | Đánh giá nhanh, không phụ thuộc mạng | Mất khi process restart |
| File snapshot cục bộ | Có thể tồn tại qua restart trên cùng filesystem | Pod ephemeral có thể mất file; cần atomic write và quyền file |
| Volume bền vững | Có thể giữ snapshot qua restart/reschedule tùy storage | Cần quản lý consistency, mount và quyền |
| Sidecar/agent local | Tách việc refresh khỏi request path | Thêm dependency và lifecycle cần theo dõi |
| Config bootstrap đóng gói cùng release | Có sẵn khi khởi động lần đầu | Có thể cũ; phải version và review cùng release |

Không lưu secret hoặc dữ liệu nhạy cảm không cần thiết trong snapshot flag. Snapshot nên chứa đúng dữ liệu evaluation cần thiết, có kiểm soát quyền truy cập và thời hạn.

## 6. Chính sách fallback theo vòng đời ứng dụng

### 6.1. Khi khởi động lần đầu

Nếu SDK chưa có snapshot:

1. Khởi tạo evaluator với code defaults đã khai báo.
2. Bắt đầu tải cấu hình từ control plane theo cơ chế retry.
3. Chỉ áp dụng snapshot sau khi validate thành công.
4. Phát readiness theo khả năng phục vụ thực tế.
5. Ghi nhận ứng dụng đang dùng code defaults, không giả vờ rằng remote config đã tải thành công.

Nếu một cờ là điều kiện bắt buộc để phục vụ an toàn và không có fallback hợp lệ, ứng dụng có thể không Ready cho luồng liên quan hoặc không hoàn tất startup. Không nên chặn toàn bộ service chỉ vì một cờ UI tùy chọn không tải được.

### 6.2. Khi đang chạy và mất kết nối

- Tiếp tục evaluation cục bộ bằng LKG trong giới hạn chính sách.
- Không gọi remote service đồng bộ trên từng request để cố lấy lại giá trị.
- Retry với exponential backoff và jitter để tránh tạo retry storm.
- Theo dõi tuổi snapshot và trạng thái kết nối.
- Khi vượt max staleness, áp dụng fallback theo từng flag.
- Nếu cần tắt khẩn cấp một tính năng, dùng cơ chế điều khiển độc lập đã được diễn tập.

### 6.3. Khi kết nối phục hồi

- Xác thực lại danh tính kết nối.
- Tải snapshot/version mới.
- Validate toàn bộ trước khi áp dụng.
- Chuyển snapshot nguyên tử.
- Ghi revision, thời điểm và source của config.
- Theo dõi lỗi sau khi thay đổi giá trị cờ.
- Không phát lại các tác dụng phụ chỉ vì flag chuyển trạng thái, trừ khi workflow được thiết kế idempotent.

### 6.4. Khi snapshot mới lỗi

Nếu snapshot mới có schema không hỗ trợ, flag sai kiểu hoặc rule không hợp lệ:

- Từ chối snapshot lỗi.
- Giữ LKG còn hợp lệ trong max staleness.
- Báo lỗi rõ ràng kèm revision/source.
- Không xóa cache hợp lệ chỉ vì refresh thất bại.
- Nếu LKG hết hạn, chuyển về code default hoặc degraded mode theo chính sách.

## 7. Ví dụ khai báo fallback rõ ràng

### 7.1. Bảng policy flag

Ví dụ cấu hình tài liệu hóa trong repository (giá trị minh họa):

```yaml
flags:
  enable_new_checkout:
    default: false
    stale_policy: last_known_good
    max_staleness: 15m
    owner: payments
    impact: high
    fallback_reason: keep_legacy_checkout

  enable_bulk_export:
    default: false
    stale_policy: default_after_max_staleness
    max_staleness: 5m
    owner: data-platform
    impact: high
    fallback_reason: avoid_resource_exhaustion

  enable_recommendations:
    default: false
    stale_policy: last_known_good
    max_staleness: 60m
    owner: discovery
    impact: low
    fallback_reason: keep_optional_feature_disabled
```

Đây là mẫu tài liệu hóa, không phải schema chuẩn chung của mọi nhà cung cấp. Các trường owner, impact và fallback_reason giúp review; evaluator cần được triển khai để hiểu đúng policy hoặc hệ thống quản lý policy tương ứng.

### 7.2. Evaluation có default tại caller

Pseudocode:

```text
result = flags.evaluate(
    key = "enable_new_checkout",
    context = request_context,
    default = false
)

if result.source == "code_default":
    emit_counter("flag_fallback_total", flag="enable_new_checkout")

if result.value:
    run_new_checkout()
else:
    run_legacy_checkout()
```

Ý nghĩa:

- Caller khai báo default đã được review.
- Evaluation trả cả value và source/reason.
- Ứng dụng biết đang dùng remote snapshot, LKG hay code default.
- Đường legacy chỉ được dùng nếu còn tương thích và đã được duy trì.

Tên API và trường result tùy SDK. Hãy kiểm tra hợp đồng của SDK đang sử dụng; pseudocode không phải cú pháp của một vendor cụ thể.

### 7.3. Không dùng fallback để che lỗi cấu hình

Không nên viết logic kiểu:

```text
try:
    value = remote_flag_service.get("enable_new_checkout")
except:
    value = false
```

rồi bỏ qua mọi thông tin lỗi. Cách này có thể khiến hệ thống âm thầm chạy sai hành vi, khó phân biệt cờ thực sự false với lỗi kết nối.

Nếu dùng fallback, cần trả hoặc ghi nhận tối thiểu:

- Giá trị được chọn.
- Nguồn giá trị: remote, cache/LKG, code default hoặc emergency override.
- Revision và tuổi snapshot nếu có.
- Lý do fallback: timeout, connection refused, invalid config, unknown flag hoặc SDK error.
- Số lần và thời gian kéo dài của trạng thái degraded.

## 8. Cờ khẩn cấp và vấn đề stale configuration

### 8.1. Vì sao kill switch cần đường điều khiển độc lập?

Giả sử một tính năng mới đang gây lỗi dữ liệu và operator cần tắt ngay. Nếu ứng dụng chỉ nhận thay đổi qua control plane nhưng control plane đang mất kết nối, các instance đang dùng LKG có thể tiếp tục giữ cờ bật.

Vì vậy với hành động có tác động lớn, cần cân nhắc một **emergency override** có kênh phân phối độc lập, chẳng hạn:

- Cấu hình vận hành tại từng vùng/cluster được kiểm soát và audit.
- Cơ chế local admin/agent có xác thực mạnh và quyền giới hạn.
- Một kill switch ở tầng gateway hoặc dependency có thể ngăn tác dụng phụ.
- Cơ chế dừng consumer/worker hoặc chặn route độc lập với flag control plane.

Kênh độc lập phải được bảo vệ, có audit và được diễn tập. Không tạo endpoint public không xác thực chỉ để có thể tắt flag khẩn cấp.

### 8.2. Thứ tự ưu tiên khi đánh giá cờ

Một thứ tự thường dùng:

1. **Emergency override hợp lệ:** lệnh khẩn cấp được xác thực, có phạm vi và thời hạn.
2. **Snapshot mới đã validate:** cấu hình hiện tại từ control plane.
3. **Last-known-good:** snapshot hợp lệ gần nhất, còn trong max staleness.
4. **Code default:** fallback được review cùng ứng dụng.
5. **Restricted/degraded mode:** khi không có lựa chọn an toàn để tiếp tục một nghiệp vụ cụ thể.

Thứ tự này phải được định nghĩa rõ. Ví dụ emergency override “disable” nên có quyền ưu tiên cao hơn một snapshot cũ đang bật tính năng. Nhưng không nên để một override cũ vô thời hạn; cần TTL, owner và audit.

### 8.3. Không biến cờ thành công tắc duy nhất bảo vệ dữ liệu

Nếu tính năng có thể xóa dữ liệu, gửi thanh toán hoặc thực hiện thao tác không thể đảo ngược, hãy dùng nhiều lớp bảo vệ:

- Authorization và validation độc lập.
- Idempotency key, transaction và constraint.
- Rate limit hoặc quota.
- Circuit breaker và kill switch ở tầng phù hợp.
- Audit log và khả năng đối soát.
- Backup/restore hoặc quy trình compensation.

Feature flag giúp chọn code path, nhưng không thay thế các cơ chế bảo vệ dữ liệu và nghiệp vụ.

## 9. Tác động đến readiness, liveness và khả năng phục vụ

### 9.1. Không để control plane lỗi kéo sập liveness

Nếu liveness probe gọi dịch vụ quản lý cờ, khi control plane mất kết nối, mọi Pod có thể bị restart dù process và snapshot cục bộ vẫn hoạt động bình thường.

Thông thường:

- Liveness kiểm tra tiến trình có thể tiếp tục chạy hay không.
- Readiness phản ánh ứng dụng có thể phục vụ các luồng được phép hay không.
- Trạng thái flag provider nên có metric/health riêng.
- Mất control plane không nên tự động làm liveness fail nếu local evaluation còn hoạt động.

### 9.2. Readiness phụ thuộc tính thiết yếu của cờ

| Loại cờ | Hành vi khi provider down | Readiness gợi ý |
|---|---|---|
| UI/feature tùy chọn | Dùng fallback hoặc LKG | Service vẫn Ready |
| Luồng mới có legacy fallback | Dùng đường legacy đã kiểm chứng | Service vẫn Ready nếu fallback khỏe |
| Quy trình cốt lõi không có fallback an toàn | Không thực hiện nghiệp vụ liên quan | Có thể chỉ đánh dấu component/route liên quan không Ready hoặc trả lỗi có kiểm soát |
| Quyền truy cập nhạy cảm | Authorization độc lập; từ chối khi không xác minh quyền | Service có thể vẫn Ready nhưng thao tác bị từ chối |
| Cờ điều khiển migration ghi dữ liệu | Không mở đường ghi mới khi không xác minh được trạng thái | Giữ luồng ghi an toàn đã được phê duyệt |

Không nên đưa trạng thái control plane vào readiness của toàn bộ service nếu phần lớn request vẫn có thể được xử lý an toàn bằng LKG/default.

## 10. Quan sát và cảnh báo khi đang dùng fallback

Ứng dụng cần cho người vận hành biết không chỉ giá trị flag mà còn **vì sao** giá trị đó được chọn.

### 10.1. Các metric nên có

| Metric | Ý nghĩa |
|---|---|
| flag_evaluation_total | Số lần evaluation theo flag và kết quả |
| flag_fallback_total | Số lần dùng fallback |
| flag_provider_connected | Trạng thái kết nối control plane |
| flag_snapshot_age_seconds | Tuổi snapshot đang được sử dụng |
| flag_snapshot_revision | Revision cấu hình hiện tại |
| flag_config_rejected_total | Snapshot bị từ chối do validation |
| flag_evaluation_error_total | Lỗi evaluation theo loại lỗi |
| flag_emergency_override_active | Có emergency override đang hiệu lực |

Giới hạn label ở những chiều có cardinality phù hợp như service, environment, flag key đã kiểm soát và source. Không gắn user ID, tenant ID hoặc request ID làm label metric. Dùng log/trace có kiểm soát nếu cần điều tra cohort cụ thể.

### 10.2. Cảnh báo gợi ý

- Control plane mất kết nối quá thời gian cho phép.
- Snapshot age vượt ngưỡng warning hoặc max staleness.
- Tỷ lệ evaluation dùng code default tăng đột biến.
- Snapshot mới bị reject.
- Flag quan trọng đang dùng LKG quá lâu.
- Emergency override được bật hoặc sắp hết hạn.
- Các instance trong cùng service đang dùng revision khác nhau ngoài kế hoạch.

### 10.3. Log evaluation có thể giải thích

Một log record hữu ích có thể chứa:

```json
{
  "service": "catalog-api",
  "flag_key": "enable_new_search",
  "value": false,
  "source": "last_known_good",
  "reason": "provider_timeout",
  "snapshot_revision": 42,
  "snapshot_age_seconds": 180,
  "environment": "production"
}
```

Đây là dữ liệu minh họa. Không ghi thông tin cá nhân hoặc secret vào log. Flag evaluation có tần suất cao nên cần sampling hoặc aggregate phù hợp để tránh tăng chi phí và tạo log noise.

## 11. Kiểm thử sự cố và tình huống biên

Không chỉ kiểm thử khi control plane hoạt động bình thường. Hãy mô phỏng các tình huống lỗi trước khi phụ thuộc vào fallback trong production.

| Tình huống thử | Kết quả mong đợi |
|---|---|
| Control plane timeout trong vài phút | Evaluation local tiếp tục từ LKG |
| DNS không phân giải được | Retry có backoff; không chặn request path |
| SDK khởi động khi không có mạng | Code default hoặc bootstrap snapshot được dùng theo policy |
| Pod restart khi control plane vẫn down | Khôi phục snapshot hợp lệ nếu có; nếu không, dùng default đã review |
| Snapshot mới sai schema | Từ chối snapshot, giữ LKG hợp lệ |
| Một flag không tồn tại | Trả default riêng của flag và ghi reason unknown_flag |
| Snapshot vượt max staleness | Áp dụng fallback hoặc degraded mode đã định nghĩa |
| Control plane phục hồi sau outage | Tải, validate và swap snapshot nguyên tử |
| Refresh đồng thời nhiều lần | Không áp dụng snapshot cũ hơn hoặc trạng thái bị trộn |
| Emergency override được bật | Override hợp lệ có ưu tiên và audit |
| Clock skew | Không chấp nhận snapshot/override chỉ dựa vào timestamp sai lệch mà không có kiểm tra |
| Evaluation SDK phát sinh exception | Caller nhận fallback đã khai báo và metric error tăng |

### 11.1. Kiểm thử startup không có control plane

1. Chặn kết nối từ Pod tới control plane.
2. Khởi động Pod mới không có cache.
3. Xác nhận các flag quan trọng trả đúng code defaults.
4. Kiểm tra readiness theo khả năng phục vụ thực tế.
5. Gửi request cho cả luồng legacy và tính năng tùy chọn.
6. Xác minh log cho biết source là code default.
7. Khôi phục mạng và xác nhận snapshot mới được áp dụng sau validation.

### 11.2. Kiểm thử stale cache

1. Tải snapshot revision N.
2. Tắt kết nối control plane.
3. Thay đổi giá trị flag ở môi trường test để mô phỏng operator cần rollback.
4. Quan sát ứng dụng tiếp tục dùng revision N.
5. Đo thời gian tới max staleness.
6. Xác nhận fallback sau max staleness theo từng flag.
7. Kiểm tra cảnh báo và emergency override.

Bài test này đặc biệt quan trọng với kill switch: nếu không có đường điều khiển độc lập, một flag đang bật có thể tiếp tục được áp dụng dù operator đã muốn tắt nó.

## 12. Runbook khi dịch vụ quản lý cờ mất kết nối

### Bước 1 — Xác định phạm vi

- Control plane down toàn vùng hay chỉ một cluster?
- SDK nào bị ảnh hưởng?
- Instance nào còn snapshot và snapshot revision/age là bao nhiêu?
- Evaluation có tiếp tục local hay request đang gọi remote?
- Có flag quan trọng nào đang dùng LKG/default không?

### Bước 2 — Đánh giá hành vi đang chạy

- So sánh source/revision của flag giữa các instance.
- Xác định các flag ảnh hưởng đến ghi dữ liệu, thanh toán, export và quyền.
- Kiểm tra flag nào vượt max staleness.
- Xác nhận fallback có đưa ứng dụng về code path tương thích hay không.

### Bước 3 — Giảm rủi ro

- Dừng mở rộng rollout nếu candidate phụ thuộc flag chưa cập nhật.
- Tắt hoặc giới hạn tác vụ rủi ro qua emergency override đã được phê duyệt.
- Giữ các luồng cũ đã được kiểm chứng.
- Hạn chế thao tác không thể đảo ngược nếu trạng thái flag không xác minh được.
- Không thay default hàng loạt nếu chưa hiểu tác động của từng cờ.

### Bước 4 — Khôi phục control plane

- Kiểm tra DNS/TLS/authentication/network.
- Xác nhận control plane và nguồn cấu hình có revision nhất quán.
- Cho SDK refresh với retry có backoff.
- Validate snapshot trước khi áp dụng.
- Theo dõi revision và source trên các instance.
- Kiểm tra lại business metrics sau khi flag thay đổi.

### Bước 5 — Kết thúc sự cố

- Xác nhận không còn instance dùng snapshot quá hạn ngoài policy.
- Xác nhận emergency override đã được xử lý hoặc hết hạn.
- Đối soát thao tác phát sinh trong thời gian degraded.
- Ghi timeline, nguyên nhân, tác động và hành động phòng ngừa.
- Bổ sung kiểm thử fault injection nếu sự cố chưa được bao phủ.

## 13. Các lỗi thiết kế thường gặp

1. **Mọi flag đều mặc định false.** Một số cờ tắt có thể làm hỏng luồng nghiệp vụ hoặc loại bỏ đường fallback duy nhất; chọn theo hành vi và rủi ro.
2. **Gọi control plane đồng bộ trên mỗi request.** Outage biến thành lỗi diện rộng và tăng latency; ưu tiên local evaluation/cache.
3. **Không giới hạn tuổi LKG.** Cấu hình cũ có thể giữ một tính năng nguy hiểm bật vô thời hạn.
4. **Xóa cache khi refresh lỗi.** Một lỗi mạng ngắn làm ứng dụng mất snapshot tốt; chỉ thay snapshot sau validation.
5. **Áp dụng snapshot từng phần.** Instance có thể dùng các flag thuộc nhiều revision khác nhau; dùng snapshot nguyên tử.
6. **Không phân biệt unknown flag với false.** Lỗi tên key hoặc deploy thiếu config bị che giấu; ghi reason riêng.
7. **Đưa provider health vào liveness.** Control plane lỗi làm Pod restart hàng loạt dù local evaluation còn hoạt động.
8. **Dùng feature flag làm authorization.** Giá trị fallback có thể mở quyền ngoài ý muốn; phân quyền phải độc lập.
9. **Kill switch phụ thuộc đúng control plane đang lỗi.** Không thể truyền lệnh tắt khi cần khẩn cấp; chuẩn bị đường override độc lập.
10. **Không quan sát source của giá trị.** Người vận hành tưởng cờ lấy từ remote nhưng thực tế đang dùng default/LKG.
11. **Không thử startup khi mất mạng.** Pod mới có thể hành xử khác Pod cũ đang giữ cache.
12. **Để flag tồn tại vĩnh viễn.** Càng nhiều flag, càng khó đánh giá tương tác và fallback; đặt owner, ngày hết hạn và kế hoạch dọn.

## 14. Checklist thiết kế fallback cho từng flag

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Cờ điều khiển hành vi nào? | Mô tả rõ enabled/disabled |
| Tác động khi bật là gì? | Data side effect, tải, dependency, user impact |
| Tác động khi tắt là gì? | Legacy path, degraded behavior hoặc nghiệp vụ bị dừng |
| Code default là gì? | Giá trị được review và test |
| LKG tối đa bao lâu? | max staleness theo mức rủi ro |
| Khi hết hạn thì làm gì? | Default, restricted mode hoặc readiness policy |
| Có cần emergency override không? | Kênh độc lập, quyền, audit và TTL |
| Snapshot được validate thế nào? | Schema/version/integrity và atomic swap |
| Có metric và alert không? | Provider status, snapshot age, fallback count |
| Đã test outage chưa? | Startup offline, stale cache, refresh recovery |
| Owner và thời hạn cờ? | Người chịu trách nhiệm và ngày review/remove |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Dịch vụ quản lý cờ bị down nhưng SDK còn snapshot hợp lệ. Ứng dụng có cần chuyển tất cả flag về false ngay không?

*Gợi ý trả lời:* Không. Có thể tiếp tục dùng last-known-good trong giới hạn max staleness. Sau giới hạn đó, áp dụng fallback riêng cho từng flag.

**Câu 2.** Vì sao một tính năng tùy chọn thường có default false nhưng không thể áp dụng quy tắc đó cho mọi flag?

*Gợi ý trả lời:* Tắt tính năng tùy chọn thường giảm rủi ro, nhưng một số flag điều khiển đường nghiệp vụ cốt lõi hoặc fallback. Phải đánh giá hậu quả của cả hai trạng thái.

**Câu 3.** Fail-closed có nghĩa luôn đặt flag=false không?

*Gợi ý trả lời:* Không. Fail-closed mô tả việc từ chối hành động khi không xác định được trạng thái. Cần hiểu flag đang bảo vệ hành động nào và false có thật sự từ chối hành động đó không.

**Câu 4.** Vì sao authorization không nên phụ thuộc vào feature flag service?

*Gợi ý trả lời:* Feature flag phục vụ điều khiển phát hành/hành vi; phân quyền cần policy riêng và phải từ chối khi không thể xác minh quyền. Flag không thay thế kiểm tra access control.

**Câu 5.** LKG giúp gì và có rủi ro gì?

*Gợi ý trả lời:* LKG cho phép ứng dụng tiếp tục evaluation khi control plane lỗi. Rủi ro là giá trị cũ có thể giữ tính năng nguy hiểm bật; cần max staleness và emergency override phù hợp.

**Câu 6.** Vì sao phải cập nhật snapshot nguyên tử?

*Gợi ý trả lời:* Tránh một instance dùng các flag thuộc nhiều revision khác nhau khi refresh bị gián đoạn; chỉ swap sau khi toàn bộ snapshot đã được validate.

**Câu 7.** Liveness probe có nên fail khi feature flag control plane mất kết nối?

*Gợi ý trả lời:* Không nếu process vẫn hoạt động và local evaluation còn phục vụ được. Provider health nên được quan sát riêng; readiness chỉ phụ thuộc provider khi nghiệp vụ thực sự không thể phục vụ an toàn.

**Câu 8.** Nếu cần tắt khẩn cấp một tính năng trong lúc control plane down, cần chuẩn bị gì?

*Gợi ý trả lời:* Một emergency override có kênh độc lập, xác thực, audit, phạm vi và thời hạn; đồng thời kiểm tra các tác dụng phụ/dữ liệu đã phát sinh.

## Kết luận

Khi dịch vụ quản lý cờ không truy cập được, ứng dụng cần một chính sách fallback **theo từng flag và theo mức độ rủi ro**. Ưu tiên đánh giá cục bộ bằng snapshot hợp lệ gần nhất, giới hạn tuổi LKG, rồi chuyển sang code default hoặc degraded mode đã được review. Không mặc định mọi flag đều false và không gọi control plane đồng bộ trên từng request.

Các cờ bảo vệ dữ liệu, quyền truy cập hoặc tác dụng phụ cần fail-safe rõ ràng; authorization phải độc lập với feature flag. Với công tắc khẩn cấp, chuẩn bị kênh override riêng để vẫn có thể giảm rủi ro khi control plane mất kết nối. Kiểm thử startup offline, cache cũ, snapshot lỗi và phục hồi kết nối trước khi dựa vào chính sách này trong production.

