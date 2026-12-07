# Chuẩn bị nhật ký, giám sát và cơ chế dừng quét khẩn cấp

## 1. Tại sao một đợt quét bảo mật cần khả năng quan sát và dừng khẩn cấp?

Giả sử nhóm DevSecOps quét DAST trên môi trường staging bằng OWASP ZAP. Trong vài phút đầu, ứng dụng trả về bình thường. Sau đó độ trễ API tăng mạnh, nhiều request trả `429` hoặc `503`, hàng đợi xử lý email phình to và một số bản ghi thử nghiệm bị thay đổi. Nếu chỉ đợi công cụ hoàn tất rồi đọc báo cáo, nhóm có thể phát hiện sự cố quá muộn.

Quét bảo mật chủ động là một dạng **tạo lưu lượng có chủ đích lên ứng dụng đang chạy**. Payload có thể kích hoạt các nhánh code hiếm, tạo tác dụng phụ, khiến cơ sở dữ liệu hoặc dịch vụ phụ thuộc quá tải, và làm nhiễu nhật ký vận hành. Ngay cả quá trình spider hoặc passive scanning thông qua các URL được khám phá vẫn có thể phát sinh HTTP request và chạm tới chức năng có tác dụng phụ nếu ứng dụng thiết kế không đúng.

Trong module **DEVSECOPS_SAST_DAST**, người học tìm hiểu cách phối hợp **SAST** (phân tích tĩnh mã nguồn) và **DAST** (kiểm thử động ứng dụng đang chạy), đọc và xác minh cảnh báo, xử lý false positive, rồi tích hợp các công cụ như **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài thuộc chương **Môi trường an toàn** này tập trung vào điều kiện vận hành để bài quét có thể giám sát, kiểm soát tác động và dừng nhanh khi phát sinh rủi ro.

Ba năng lực cần chuẩn bị **trước** khi bắt đầu:

1. **Nhật ký (logging):** ghi lại ai thực hiện bài quét, request nào đi tới tầng nào, hệ thống đã trả lời gì và có thay đổi dữ liệu nào.
2. **Giám sát và cảnh báo (monitoring/alerting):** nhận ra dấu hiệu bất thường đủ sớm, như tải tăng, lỗi tăng, tác vụ phát sinh ngoài dự kiến hoặc chức năng nghiệp vụ bị ảnh hưởng.
3. **Cơ chế dừng khẩn cấp (emergency stop/kill switch):** người trực hoặc hệ thống tự động có cách ngăn *request mới*, chặn nguồn quét khi cần và xác minh các tác động còn tồn tại đã kết thúc.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định thông tin tối thiểu cần có trong nhật ký của scanner, reverse proxy/API gateway/WAF và ứng dụng.
- Lựa chọn chỉ số về lưu lượng, độ trễ, lỗi, tài nguyên và tác dụng phụ của nghiệp vụ để giám sát.
- Đề xuất ngưỡng cảnh báo và điều kiện tự động dừng dựa trên **baseline** của môi trường.
- Thực hiện quy trình dừng có thứ tự: ngừng gửi mới, khóa các nguồn tự khởi động lại, bảo vệ đích, theo dõi yêu cầu đã vào hệ thống và xác minh phục hồi.
- Xây dựng checklist, runbook và chính sách CI/CD để mỗi bài quét SAST/DAST có bằng chứng và người chịu trách nhiệm.

## 2. Phân biệt mức độ tác động của SAST và DAST

SAST và DAST có mô hình rủi ro vận hành khác nhau.

| Khía cạnh | SAST với Semgrep/CodeQL | DAST với ZAP hoặc công cụ tương tự |
|---|---|---|
Đối tượng làm việc | Mã nguồn, dependency và biểu diễn chương trình trong quá trình phân tích. | Ứng dụng đang chạy qua HTTP/API/UI. |
Nguồn tiêu thụ tài nguyên chính | CPU, RAM, disk, thời gian build, giới hạn runner. | Tài nguyên scanner **và** web/app/database/network/dịch vụ phụ thuộc tại đích. |
Tác động nghiệp vụ trực tiếp | Thường thấp khi chỉ phân tích code; quy trình build/script đi kèm vẫn có rủi ro riêng. | Có thể tạo, sửa, hủy bản ghi; gửi email/SMS; gọi thanh toán; tăng hàng đợi; làm thay đổi session. |
Tín hiệu cần theo dõi | Thời gian scan, CPU/RAM/disk của runner, lỗi extractor, log pipeline, số finding. | Request rate, 4xx/5xx, latency, tài nguyên backend, database, queue, các hiệu ứng nghiệp vụ và log WAF/gateway. |
Biện pháp dừng chính | Hủy tiến trình/job phân tích, giới hạn tài nguyên, giữ kết quả hiện có. | Dừng phát sinh request, ngăn job chạy lại, giới hạn hoặc chặn nguồn scan ở điểm vào và xác minh hậu quả phía đích. |

**SAST không mặc nhiên “không có rủi ro”:** một số phân tích cần biên dịch hoặc chạy thành phần của quy trình build. Vì vậy phải coi mã nguồn, script build và dependency chưa tin cậy là yếu tố cần cô lập trên runner. Tuy nhiên, trọng tâm bài này là các tác động trực tiếp lên hệ thống đang chạy do DAST.

## 3. Chuẩn bị bản đồ quan sát trước khi chạy

Một bài quét có thể đi qua CDN/WAF, reverse proxy, API gateway và nhiều service. Nếu chỉ xem log của ZAP, ta biết scanner đã nhận gì nhưng chưa biết request có đến backend hay không. Nếu chỉ xem log service, có thể bỏ sót những request bị chặn ở WAF.

```mermaid
flowchart LR
    CI["CI / người điều hành"] --> SC["ZAP scanner"]
    SC --> EDGE["WAF / proxy / gateway"]
    EDGE --> APP["Ứng dụng staging"]
    APP --> DB[("Database test")]
    APP --> Q["Queue / external sandbox"]
    SC -. "scan_id + request" .-> OBS["Logs, metrics, traces"]
    EDGE -. "HTTP + policy" .-> OBS
    APP -. "business events" .-> OBS
    DB -. "health / changes" .-> OBS
    Q -. "side effects" .-> OBS
    OBS --> ALERT["Cảnh báo + quyết định dừng"]
    ALERT -. "kill switch" .-> CI
```

Khi lập bản đồ, ghi rõ:

- **Điểm vào:** URL, môi trường, DNS, public route, host/proxy, endpoint API.
- **Đường đi:** các tầng có thể trả response độc lập, rewrite, redirect, cache hoặc rate-limit.
- **Hệ thống phụ thuộc:** database, cache, message queue, email/SMS, webhook, thanh toán, hệ thống đối tác.
- **Nguồn dữ liệu giám sát:** metrics, log ứng dụng, proxy, WAF, API gateway, trace, audit/ledger nghiệp vụ.
- **Điểm dừng:** người hoặc job có quyền dừng scanner, hủy trigger CI và áp chính sách giới hạn trên môi trường test.

Đối với backend xử lý bất đồng bộ, request HTTP trả `200` có thể chỉ mang nghĩa *đã nhận vào hàng đợi*. Cần theo dõi độ dài hàng đợi và số tác vụ đã hoàn thành/thất bại để biết tác động cuối cùng của một đợt quét.

## 4. Nhật ký cần lưu gì để điều tra chính xác?

### 4.1. Nhật ký ở phía bộ quét

Mỗi lượt quét nên được định danh bằng một **scan ID** riêng và liên kết với phiên bản ứng dụng đang kiểm tra. Metadata gợi ý:

| Trường | Tác dụng |
|---|---|
`scan_id` | Gom tất cả dữ liệu phát sinh từ cùng một lượt quét. |
`target_environment`, `base_url` | Xác định môi trường và bề mặt được phép kiểm tra. |
`build_sha`, `scanner_version` | Biết bản ứng dụng và công cụ thực sự được dùng. |
`scan_mode` | Phân biệt passive/baseline, active, authenticated scan và API workflow tests. |
`scope_policy` | Phạm vi URL, method, chức năng đã loại trừ và giới hạn tải đã phê duyệt. |
`started_at`, `finished_at` | Đối chiếu sự kiện và khoảng thời gian có ảnh hưởng. |
`operator` hoặc `run_owner` | Người chịu trách nhiệm quyết định dừng, điều tra và xác nhận phục hồi. |
`job_id`, `runner_id` | Định danh CI runner/container/tiến trình. |
`stop_reason`, `stop_actor` | Ghi rõ trường hợp dừng khẩn cấp, dừng theo cảnh báo hoặc kết thúc bình thường. |

Sử dụng thời gian **UTC với múi giờ rõ ràng** và đồng bộ đồng hồ giữa các thành phần; nếu không, việc ghép request giữa WAF, gateway và app dễ sai thứ tự. Khi hiển thị cho vận hành địa phương có thể quy đổi sang giờ Việt Nam, nhưng dữ liệu lưu trữ cần nhất quán.

Một bản ghi cấp lượt quét minh họa:

```json
{
  "event": "security_scan_started",
  "scan_id": "stg-scan-20261207-01",
  "target_environment": "staging",
  "base_url": "https://staging.example.test",
  "build_sha": "abc1234",
  "scanner": "OWASP ZAP",
  "scan_mode": "baseline",
  "run_owner": "devsecops-oncall",
  "started_at": "2026-12-07T10:00:00Z",
  "request_budget": 500,
  "max_requests_per_second": 2
}
```

Các giá trị `500` request và `2` request/s chỉ là **tham số minh họa**, không phải ngưỡng an toàn chung. Chúng cần được chọn theo năng lực và baseline của môi trường. `request_budget` và `max_requests_per_second` là metadata/chính sách vận hành do nhóm triển khai: không có nghĩa một lệnh ZAP bất kỳ tự thực thi các giới hạn này.

### 4.2. Nhật ký phía WAF, proxy, gateway và backend

Ghi tối thiểu các trường hữu ích cho việc đối chiếu:

- Thời điểm, `request_id` hoặc `trace_id`, phương thức, route chuẩn hóa, status và thời gian xử lý.
- Nguồn request đã xác định ở **tầng được tin cậy**; account/role test hoặc ID đã được băm khi cần.
- Tầng xử lý và policy/rule áp dụng, ví dụ WAF cho phép/chặn, gateway từ chối xác thực, ứng dụng trả lỗi.
- Tên service/instance, backend build/version, upstream status và latency nếu proxy có thể ghi nhận.
- Loại sự kiện nghiệp vụ đã kích hoạt, như `order_created`, `payment_requested`, `message_queued`, `object_deleted`.

Một dòng log JSON **đã lược bỏ thông tin nhạy cảm** có thể như sau:

```json
{
  "timestamp": "2026-12-07T10:00:02.460Z",
  "environment": "staging",
  "scan_id": "stg-scan-20261207-01",
  "request_id": "req-2048",
  "component": "api-gateway",
  "route": "/api/orders/{id}",
  "method": "GET",
  "status": 403,
  "duration_ms": 18,
  "decision": "authorization_denied",
  "upstream_reached": false
}
```

Không phải sản phẩm nào cũng tự gắn `scan_id` vào log. Nhóm cần thiết kế cơ chế tương quan đáng tin: ví dụ runner quét gửi một **header nhận diện không chứa secret**, điểm vào đã xác thực/chuẩn hóa header, sau đó chuyển thành nhãn quan sát nội bộ. Nếu cho client tự ý gắn nhãn mà không kiểm soát, lưu lượng khác có thể giả danh scanner và làm sai số liệu; không sử dụng scan ID do client cung cấp làm cơ sở **vượt quyền, miễn WAF hoặc miễn rate limit**.

### 4.3. Không ghi dữ liệu nhạy cảm vượt nhu cầu điều tra

Quét DAST có thể đi qua token, session cookie, thông tin người dùng hoặc dữ liệu đầu vào giống payload. Nếu ghi nguyên request/response vào CI artifacts, các tệp này có thể trở thành nguồn rò rỉ.

Nên áp dụng:

1. **Mask/redact** `Authorization`, `Cookie`, API key, secret, session ID và dữ liệu cá nhân trước khi lưu log/báo cáo.
2. Ưu tiên ghi **route template** (ví dụ `/users/{id}`) thay cho URL chứa định danh nhạy cảm; không lưu request body trọn vẹn khi không cần.
3. Tách **audit log nghiệp vụ** khỏi log debug có thời hạn lưu ngắn; giới hạn người được truy cập theo vai trò.
4. Đặt chính sách lưu trữ, mã hóa, phân quyền và xóa artifacts phù hợp với dữ liệu và yêu cầu của tổ chức.
5. Kiểm soát cả log scanner: SARIF/JSON/HTML từ Semgrep, CodeQL hoặc ZAP đôi khi chứa đoạn code, địa chỉ nội bộ, URL, bằng chứng request hoặc các giá trị cần bảo vệ.

Khi cần giữ bằng chứng thô để điều tra một lỗi nghiêm trọng, lưu tại kho có bảo vệ phù hợp và chỉ chia sẻ phần đã ẩn dữ liệu nhạy cảm trong ticket.

## 5. Nên giám sát những gì trong lúc quét?

Đừng chỉ theo dõi tình trạng của scanner. Cần giám sát **nguồn phát, điểm vào, backend và tác dụng phụ**.

| Nhóm chỉ số | Ví dụ cần quan sát | Ý nghĩa đối với đợt quét |
|---|---|---|
**Lưu lượng** | Request/s theo nguồn quét, số kết nối đồng thời, số endpoint, request body size | Xác định mức tải thực tế và thay đổi đột ngột. |
**Độ trễ** | p50/p95/p99 latency của endpoint chính và luồng nghiệp vụ | Phát hiện suy giảm trải nghiệm hoặc quá tải. |
**Lỗi HTTP** | Tỷ lệ 5xx, timeout, 502/503/504, 401/403/429 theo endpoint và nguồn | Phân biệt lỗi dịch vụ với chặn WAF, auth hoặc rate-limit. |
**Tài nguyên** | CPU, RAM, số connection, database pool, I/O, disk, số replica lỗi | Biết hệ thống có chạm giới hạn tài nguyên không. |
**Database** | Slow query, lock wait, deadlock, transaction retry, write count | Nhận diện tác động lên xử lý dữ liệu. |
**Bất đồng bộ** | Queue depth, consumer lag, message retry, dead-letter, email/SMS job count | Phát hiện tác động tiếp tục sau khi HTTP request đã kết thúc. |
**Bảo mật tầng ngoài** | WAF block/challenge, gateway auth denial, rate-limit hits | Biết scanner có đang bị chặn và mất độ bao phủ hay không. |
**Nghiệp vụ** | Đơn được tạo/hủy, giao dịch giả lập, sự kiện gửi thông báo, bản ghi xóa | Phát hiện tác dụng phụ không mong đợi dù hệ thống vẫn trả 2xx. |
**Tình trạng kiểm thử** | Số request đã gửi, thời gian chạy, endpoint được bao phủ, request lỗi/skip | Tránh nhầm “quét hoàn tất” với “đã kiểm tra đủ”. |

Ví dụ một response `429` từ gateway có thể là **biện pháp giới hạn tải đang hoạt động**, không phải 5xx của ứng dụng. Nhưng nếu 80% request của scanner bị 429 thì độ bao phủ DAST có thể thấp. Cần theo dõi hai câu hỏi riêng: *môi trường có an toàn không?* và *kết quả quét còn đủ ý nghĩa không?*

### 5.1. Chọn baseline và ngưỡng cảnh báo

**Baseline** là trạng thái bình thường của môi trường trong điều kiện tương đồng: cùng cấu hình, phiên bản, dữ liệu và tải nền. Trước scan, đo các chỉ số một khoảng thời gian đủ đại diện và ghi lại sự kiện bất thường đã có sẵn.

Không có ngưỡng toàn cục “p95 dưới 500 ms” hay “5xx dưới 1%” phù hợp mọi ứng dụng. Xây dựng ngưỡng theo **SLO**, khả năng chịu tải, mức độ quan trọng của hành động, và khác biệt giữa staging với production.

Nên định nghĩa ít nhất ba mức:

| Mức | Dấu hiệu ví dụ | Hành động |
|---|---|---|
**Thông tin (observe)** | Lượng request tăng đúng kế hoạch, tỷ lệ block WAF tăng ở các case thử nghiệm | Ghi nhận, tiếp tục theo dõi. |
**Cảnh báo (warning)** | p95 tăng đáng kể so với baseline, queue tăng liên tục, request sắp vượt ngân sách | Giảm tải hoặc tạm dừng để điều tra; không tự tăng cường mức quét. |
**Dừng ngay (stop)** | Mất khả năng phục vụ của endpoint trọng yếu, dữ liệu bị thay đổi ngoài phạm vi, tác vụ thanh toán/notification thật phát sinh, guardrail bị vượt ngưỡng | Kích hoạt kill switch, giữ bằng chứng và theo dõi phục hồi. |

Ngưỡng dừng nên viết thành biểu thức kiểm chứng được với **cửa sổ thời gian** để tránh phản ứng theo một mẫu số quá nhỏ. Ví dụ minh họa chính sách, chỉ áp dụng khi đã hiệu chỉnh:

```yaml
# Ví dụ chính sách vận hành; không phải cú pháp cấu hình của ZAP.
scan_guardrails:
  max_duration_minutes: 20
  max_total_requests: 500
  max_rps: 2
  warning:
    p95_latency_ms_over_baseline_multiplier: 2.0
    duration_seconds: 60
  stop:
    critical_endpoint_unavailable: true
    unexpected_external_side_effects: true
    database_connections_over_safe_limit: true
    sustained_server_error_rate_over_approved_threshold: true
```

Các giá trị chỉ minh họa cách **diễn đạt chính sách**. Các cờ và khóa YAML này sẽ **không tự được thực thi** nếu không có bộ điều phối/giám sát triển khai tương ứng. Những tác dụng phụ nguy hiểm có thể cần dừng **ngay khi có một sự kiện đã xác minh**, trong khi latency hoặc 5xx thường cần cửa sổ quan sát và ngưỡng đã thống nhất.

### 5.2. Phân biệt ảnh hưởng của scan và lỗi có sẵn

Nếu staging đã có 5xx trước khi scan, không thể quy toàn bộ lỗi cho ZAP. Điều tra theo thời gian:

- So sánh baseline trước/during/after và mức thay đổi khi giảm hoặc dừng request.
- Tách metrics theo source/scan ID hoặc account test khi có thể; đừng lấy tổng hệ thống rồi suy ra nguyên nhân ngay.
- Kiểm tra deploy, cron job, batch task hoặc sự cố phụ thuộc xảy ra cùng lúc.
- Dùng log/traces để xem endpoint và service thực sự bị ảnh hưởng.

Mục tiêu của giám sát là **phát hiện và phản ứng an toàn**, không cần chứng minh nguyên nhân hoàn toàn trước khi dừng nếu xuất hiện dấu hiệu ảnh hưởng nghiêm trọng.

## 6. Thiết kế cơ chế dừng quét khẩn cấp

Một kill switch tốt phải rõ **ai có quyền kích hoạt**, **nút/command ở đâu**, **làm sao biết đã hiệu lực**, và **đợt quét có thể tự khởi động lại hay không**.

### 6.1. Các lớp dừng và thứ tự sử dụng

```mermaid
flowchart TD
    A["Phát hiện nguy cơ hoặc quyết định dừng"] --> B["Ghi scan ID, thời gian, lý do"]
    B --> C["Dừng job / tiến trình scanner"]
    C --> D["Ngăn retry, schedule và workflow tái khởi động"]
    D --> E{"Request mới vẫn xuất hiện?"}
    E -- "Có" --> F["Chặn riêng nguồn scan ở entry point theo runbook"]
    E -- "Không" --> G["Theo dõi in-flight request và side effects"]
    F --> G
    G --> H{"Hệ thống ổn định và không còn tác dụng phụ?"}
    H -- "Chưa" --> I["Ứng phó sự cố, phục hồi dữ liệu/queue nếu cần"]
    I --> G
    H -- "Có" --> J["Lưu bằng chứng, đóng incident và điều kiện mở lại"]
```

**Lớp 1 — Dừng tại nguồn:** hủy job CI, dừng tiến trình scanner/container hoặc bật trạng thái “paused/stopped” trong bộ điều phối. Đây là bước nhanh và thường có phạm vi tác động nhỏ nhất.

**Lớp 2 — Ngăn tái khởi động:** tắt schedule/automation liên quan, hủy các job đang chờ, kiểm tra cấu hình retry và runner khác. Chỉ dừng một container không đủ nếu CI ngay lập tức tạo lại job.

**Lớp 3 — Chặn riêng lưu lượng scanner:** nếu nguồn vẫn gửi request hoặc mất quyền điều khiển runner, bộ phận vận hành có thể áp dụng rule tạm thời ở gateway/WAF/firewall hoặc vô hiệu hóa test credential *chỉ cho danh tính của đợt quét*, theo runbook đã chuẩn bị. Cần tránh chặn toàn bộ hệ thống hay ảnh hưởng người dùng thật.

**Lớp 4 — Kiểm tra hậu quả:** yêu cầu đã được backend nhận có thể còn đang chạy; transaction, hàng đợi hoặc webhook đã phát có thể tiếp tục tạo tác dụng phụ. Dừng scanner **không hoàn tác request đã được xử lý**.

**Lớp 5 — Phục hồi và cho phép chạy lại:** chỉ khởi động lại khi đã xác minh nguyên nhân, khôi phục dữ liệu thử nghiệm cần thiết, điều chỉnh scope/limit và có người chịu trách nhiệm phê duyệt theo chính sách nhóm.

### 6.2. Runbook không được phụ thuộc vào một người

Đội trực cần có ít nhất:

- **Chủ sở hữu đợt quét:** người theo dõi dashboard và có quyền bấm dừng.
- **Người vận hành môi trường:** có quyền khóa job, giới hạn lưu lượng scanner, kiểm tra service/DB/queue.
- **Kênh liên lạc:** nơi báo dừng và incident, danh sách thay thế khi người chính không có mặt.
- **Runbook có lệnh cụ thể:** command/UI để dừng scanner, disable trigger, vô hiệu hóa credential test, xác minh dòng request mới đã về 0.
- **Tiêu chí không tự khởi động lại:** sự cố còn mở hoặc guardrail chưa trở lại bình thường thì không resume.

Không đặt kill switch duy nhất trong một dashboard không thể truy cập khi hệ thống đang lỗi. Nên có lệnh/đường điều khiển độc lập với chính ứng dụng đang bị kiểm thử.

### 6.3. Ví dụ dừng một container ZAP

Giả sử nhóm tạo container ZAP có tên cố định trong môi trường test được phép:

```bash
# Chỉ là ví dụ Baseline Scan trên staging riêng được cấp phép.
docker run --rm --name zap-scan-lab \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

Từ terminal điều hành khác, có thể dừng **container scanner này**:

```bash
# Dừng container được định danh của chính bài scan.
docker stop zap-scan-lab

# Xác minh container không còn chạy (có thể đã bị xóa bởi --rm).
docker ps --filter "name=zap-scan-lab"
```

Các lệnh này cần quyền truy cập Docker host đang chạy scanner. `docker stop` gửi tín hiệu dừng có thời gian chờ rồi có thể kết thúc tiến trình; nó **không hủy request đã đến server, không dừng job ở runner khác và không ngăn CI retry**. Nếu container được chạy với `--rm`, khi dừng xong container có thể không còn xuất hiện trong danh sách.

Tương đương trong một pipeline dùng job container hoặc Kubernetes, người vận hành cần chuẩn bị **công cụ dừng job/workload cụ thể của hệ thống đó**; không suy ra rằng `docker stop` ở máy cá nhân có thể dừng pod chạy từ xa. Thực hành nên diễn tập lệnh dừng trên môi trường nhỏ trước.

### 6.4. “Dừng an toàn” khác “dừng toàn bộ”

Kill switch có thể ảnh hưởng các thành phần:

| Phạm vi | Hành động mong muốn | Rủi ro nếu làm quá rộng |
|---|---|---|
Scanner | Ngừng phát request từ bài scan hiện tại. | Mất log chưa flush hoặc bỏ qua trạng thái kết thúc nếu xử lý đột ngột. |
CI/scheduler | Hủy job chờ và vô hiệu hóa retry liên quan. | Chặn nhầm những workflow build bình thường. |
Gateway/WAF | Chặn danh tính/source của scanner khi không điều khiển được nguồn. | Chặn nhầm traffic hợp lệ nếu rule dựa vào IP dùng chung. |
Credential test | Thu hồi token/key của tài khoản scanner. | Ảnh hưởng các tác vụ test khác nếu chia sẻ credential. |
Ứng dụng/DB/queue | Giám sát và xử lý tác dụng phụ có chọn lọc theo runbook. | Hủy dữ liệu, mất thông điệp hoặc phá vỡ trạng thái nếu xóa toàn bộ queue/DB. |

**Không dùng phương án xóa DB, xóa queue hoặc tắt mọi dịch vụ làm “nút dừng quét” mặc định.** Nếu phát sinh sự cố thật cần phục hồi, làm theo quy trình incident response và kế hoạch backup/rollback đã kiểm chứng.

## 7. Cơ chế tự động dừng trong CI/CD

Trong pipeline, dừng thủ công là cần thiết nhưng chưa đủ. Một lần quét chạy ban đêm hoặc trong đợt release có thể diễn ra khi không ai đang nhìn dashboard.

### 7.1. Guardrail tối thiểu cho mọi job DAST

1. **Scope allowlist:** chỉ URL, môi trường, account và method được phép; loại trừ endpoint có side effect không phù hợp.
2. **Timeout:** thời gian chạy tối đa của job và giới hạn cho từng bước kết nối.
3. **Request budget và concurrency:** giới hạn số request/tốc độ dựa trên năng lực hệ thống; việc này phải được cấu hình ở công cụ hoặc lớp điều phối thực thi.
4. **Health check:** trước khi chạy và trong quá trình quét, kiểm tra những service/endpoint trọng yếu.
5. **Circuit breaker:** khi metric vượt điều kiện dừng đã được duyệt, hủy scan và ngăn job retry.
6. **Không phụ thuộc kết quả scanner để xác định an toàn tải:** một file báo cáo hoàn thành không chứng minh ứng dụng ổn định.
7. **Artifact và audit:** lưu thông tin bắt đầu, kết thúc, nguyên nhân dừng, số request, coverage và báo cáo đã xử lý secret.

### 7.2. Pseudocode bộ điều phối có nút dừng

Đây là **pseudocode**, không phải API của ZAP hay script chạy trực tiếp:

```text
load approved_scope, scan_limits, monitor_queries
assert target == approved_staging
assert health_checks_pass()
ensure scan_id and stop_owner are recorded

start_scanner(scan_id, scope, request_budget, rate_limit)

while scanner_is_running():
    metrics = observe_target_and_scanner(scan_id)
    if unexpected_real_world_side_effect(metrics):
        emergency_stop("unexpected side effect")
        break
    if critical_health_failure(metrics):
        emergency_stop("critical health failure")
        break
    if limits_exceeded_for_required_window(metrics):
        emergency_stop("guardrail exceeded")
        break

emergency_stop(reason):
    cancel_scanner_and_queued_jobs()
    disable_automatic_retries_for_scan(scan_id)
    if requests_continue_from_scan_source():
        invoke_preapproved_edge_block_for_scan_source()
    record_stop_and_preserve_sanitized_evidence(reason)
    verify_no_new_scan_requests()
    verify_inflight_work_and_business_side_effects()
    alert_owner_and_environment_operator()
```

Độ tin cậy của vòng điều phối phụ thuộc vào **độ trễ metrics**, khả năng hủy job thực tế và quyền điều khiển nguồn. Monitoring chỉ cảnh báo mà không nối tới lệnh dừng thì không phải một *automatic kill switch*. Nếu mất dữ liệu giám sát quan trọng, chính sách an toàn nên quyết định trước xem có cần tạm dừng/không cho chạy tiếp hay không.

### 7.3. Phân biệt ba kết quả quan trọng

| Trạng thái | Ý nghĩa | Pipeline nên làm gì? |
|---|---|---|
`SCAN_COMPLETED` | Scanner kết thúc theo kế hoạch, guardrail và coverage được đánh giá. | Triage findings theo chính sách. |
`SCAN_ABORTED_SAFETY` | Bài quét bị dừng do ảnh hưởng hoặc nghi vấn ảnh hưởng hệ thống. | Đánh dấu kết quả *không đầy đủ*, mở điều tra và kiểm tra phục hồi. |
`SCAN_ERROR_OR_NOT_COVERED` | Scanner lỗi, hết token, WAF/429 che khuất phần lớn target hoặc thiếu dữ liệu. | Xử lý lỗi/coverage; không tự ghi “không có lỗ hổng”. |

Một lệnh `docker stop` có thể làm job trả mã exit khác 0. Pipeline cần lưu và gắn nhãn nguyên nhân dừng từ **bộ điều phối hoặc người trực**, không suy đoán mọi exit code khác 0 đều là lỗi bảo mật của ứng dụng.

## 8. Quy trình vận hành từ trước quét đến sau quét

### 8.1. Trước khi chạy: preflight

| Câu hỏi phải trả lời | Điều kiện chấp nhận |
|---|---|
Đây có phải môi trường được phép quét? | URL/route, phạm vi, account và loại scan được chủ sở hữu xác nhận. |
Dữ liệu có an toàn? | Dữ liệu giả lập, backup/restore phù hợp; email/SMS/thanh toán dùng sandbox/mock nếu có. |
Giám sát đã chạy? | Dashboard/log/metrics/traces truy cập được, có baseline. |
Có người trực và lối dừng? | Owner, người dự phòng và runbook có thể thao tác ngay. |
Lệnh dừng có được thử? | Có buổi diễn tập dừng job nhỏ và xác nhận nguồn ngừng gửi request. |
Có giới hạn scan? | Budget, concurrency, timeout, rate và loại endpoint bị loại trừ được thiết lập đúng nơi thực thi. |
Có bằng chứng đối chiếu? | Scan ID, build SHA, phiên bản scanner, đồng hồ đồng bộ và log được gắn nhãn. |
Có tiêu chí dừng? | Thời gian/cửa sổ đo, cảnh báo và hành động dừng rõ ràng. |

Nếu chưa xác định được cách ngừng scanner hoặc không quan sát được tác dụng phụ quan trọng, không nên bắt đầu bài DAST chủ động có khả năng thay đổi trạng thái.

### 8.2. Trong khi chạy: theo dõi và ra quyết định

1. **Ghi thời gian bắt đầu, người chịu trách nhiệm và baseline**. Đảm bảo tín hiệu scanner và metrics từ target đang xuất hiện.
2. **Quan sát liên tục** request rate, lỗi, latency, tài nguyên, database/queue và các sự kiện nghiệp vụ nhạy cảm.
3. **So sánh đúng ngữ cảnh**: 403 do WAF khác 500 do backend, 429 cho thấy giới hạn có thể làm giảm coverage, health endpoint thành công không chứng minh luồng thanh toán ổn định.
4. **Phản ứng theo policy**: giảm tốc khi chạm ngưỡng cảnh báo; kích hoạt dừng ngay nếu có điều kiện dừng an toàn.
5. **Lưu trạng thái dừng rõ ràng**: scan ID, thời gian, nguyên nhân, ai kích hoạt, những bước đã thực hiện.

### 8.3. Sau khi dừng: xác minh hệ thống thực sự an toàn

- Kiểm tra **request mới từ scanner** đã về 0 ở ingress, không chỉ tiến trình trên máy điều hành đã tắt.
- Kiểm tra job/runner/retry/schedule không còn tạo lại lưu lượng.
- Theo dõi request **đã vào backend** và hàng đợi đang xử lý đến khi ổn định hoặc được xử lý theo runbook.
- Kiểm tra số bản ghi, transaction, message/email/SMS sandbox và các side effect liên quan.
- Đối chiếu metrics trước/trong/sau: latency, lỗi, CPU/RAM, DB connections, queue depth có trở về mức chấp nhận được không?
- Lưu báo cáo đã ẩn dữ liệu nhạy cảm, ghi ticket nếu có sự cố, xác định người cho phép chạy lại.

Nếu vẫn còn tác động từ tác vụ bất đồng bộ sau khi scanner dừng, trạng thái đúng là **“đã ngừng tạo request mới, vẫn đang xử lý hậu quả”**, không phải “đã phục hồi hoàn toàn”.

## 9. Tình huống thực hành: phát hiện hàng đợi email tăng khi ZAP quét

### 9.1. Bối cảnh

Một ứng dụng quản lý tài khoản chạy tại `https://staging.example.test`. Nó có endpoint `POST /api/accounts/send-invitation`, nhận đầu vào hợp lệ sẽ tạo message gửi email. Hệ thống test dùng email sandbox nhưng vẫn có giới hạn số message và queue worker.

Nhóm DevSecOps chạy ZAP trong môi trường được phép. Sau khi bắt đầu:

| Mốc minh họa | Quan sát | Hành động dự kiến |
|---|---|---|
Trước scan | Queue depth gần 0; tỷ lệ 5xx, latency ổn định theo baseline. | Lưu baseline, xác minh kill switch. |
Phút 1 | Scanner khám phá thêm endpoint, tốc độ còn trong giới hạn. | Theo dõi request và log sự kiện. |
Phút 3 | Queue tăng liên tục; xuất hiện hàng chục `invitation_queued` từ tài khoản test. | Cảnh báo vì có side effect ngoài kế hoạch; dừng scan theo chính sách. |
Sau stop | Scanner không gửi request mới; worker vẫn xử lý message đã xếp hàng. | Theo dõi queue/worker và sandbox để đánh giá hậu quả. |
Sau điều tra | Xác định endpoint gửi lời mời chưa được loại trừ, dữ liệu test tạo nhiều nhiệm vụ. | Sửa scope, cập nhật fixture/guardrail, chạy lại bài thử nhỏ có kiểm soát. |

### 9.2. Các bước xử lý

1. **Ghi scan ID và mốc thời gian**, bấm dừng tại runner/ZAP.
2. **Khóa trigger liên quan**, xác minh CI không retry; nếu lưu lượng vẫn đến, người vận hành áp dụng giới hạn/chặn riêng danh tính scanner đã chuẩn bị.
3. **Kiểm tra log tương quan** để phân biệt message do scan tạo với job nền có sẵn.
4. **Xác minh queue**, các email sandbox đã được xử lý và tình trạng dịch vụ phụ thuộc; không xóa queue bừa bãi.
5. **Xác định nguyên nhân gốc**: route chưa bị loại trừ, giới hạn request chưa thực thi hoặc chức năng tạo tác dụng phụ thiếu kiểm soát phù hợp.
6. **Cập nhật kế hoạch**: loại trừ endpoint gửi email khỏi active scan tổng quát, thay bằng kiểm thử API chuyên biệt có giới hạn và dữ liệu sandbox; diễn tập kill switch trước khi quét lại.

**Điểm học:** chỉ nhìn HTTP status có thể không phát hiện sự cố, vì endpoint có thể trả `200/202` bình thường trong khi hàng đợi tiếp tục tăng. Cần giám sát cả **hậu quả nghiệp vụ ngoài request**.

### 9.3. Bảng đánh giá phát hiện và coverage

| Tình huống | Trạng thái đúng | Điều cần làm |
|---|---|---|
Scanner quét hết scope, target ổn định | Hoàn thành theo phạm vi được xác nhận. | Xử lý findings và đánh giá độ bao phủ. |
WAF chặn nhiều request, báo cáo 0 lỗ hổng | Chưa đủ coverage cho backend qua đường quét này. | Tương quan WAF, xem rule và mục tiêu kiểm thử; bổ sung SAST/test được phép. |
Job ZAP bị dừng vì queue tăng | Dừng vì an toàn, kết quả quét chưa đầy đủ. | Xử lý tác dụng phụ, cập nhật scope và guardrail. |
Scanner thoát nhưng ingress vẫn có request mang scan ID | Chưa ngăn được toàn bộ nguồn phát hoặc có job khác. | Kiểm tra retry, runner khác và biện pháp chặn riêng nguồn. |
Log có token hoặc dữ liệu thật | Vi phạm yêu cầu quản lý bằng chứng. | Hạn chế quyền truy cập artifact, xử lý rò rỉ và điều chỉnh logging. |

## 10. Thực hành cho SAST: nhật ký và khả năng dừng trên runner

SAST thường không gửi request tới app, nhưng vẫn cần theo dõi **tính sẵn sàng và an toàn tài nguyên của CI**.

Với Semgrep, nhật ký nên lưu phiên bản CLI/rule, commit, thời gian, CPU/RAM của runner, exit status và số findings. Với CodeQL, cần thêm thông tin tạo database, ngôn ngữ, build/extractor, dung lượng database, query suite và kết quả SARIF.

Ví dụ luồng kiểm soát:

```text
PR -> Runner cách ly -> Semgrep/CodeQL -> Báo cáo -> Triage
         |
         +--> time limit / memory limit / disk budget
         |
         +--> cancel job khi vượt tài nguyên hoặc quá thời gian
```

Không lưu secret trong log build hoặc kết quả findings. Nếu job phân tích bị dừng vì out-of-memory, không nên coi là “0 findings”; đánh dấu là **scan failed**, sửa giới hạn hoặc phạm vi theo chính sách và chạy lại.

## 11. Checklist vận hành mẫu có thể tái sử dụng

| Giai đoạn | Công việc bắt buộc | Bằng chứng |
|---|---|---|
**Trước quét** | Phạm vi và loại scan được xác nhận. | Scan plan và target allowlist. |
**Trước quét** | Dữ liệu test/sandbox, tài khoản test, giới hạn tải đã chuẩn bị. | Fixture, scope exclusions, guardrail config. |
**Trước quét** | Log, metrics, trace và cảnh báo hoạt động; có baseline. | Dashboard và mốc bắt đầu. |
**Trước quét** | Có người trực, quyền dừng và diễn tập cơ chế dừng. | Runbook, kết quả dry run. |
**Trong quét** | Theo dõi traffic và health của các tầng, side effects. | Scan ID và đồ thị thời gian. |
**Trong quét** | Dừng khi vi phạm ngưỡng, lưu reason/actor. | Event dừng và log liên quan. |
**Sau quét** | Xác minh không còn request mới và job retry. | Ingress metrics/CI queue. |
**Sau quét** | Đối chiếu tác vụ tồn đọng, dữ liệu và mức phục hồi. | Queue/DB/audit checks. |
**Sau quét** | Đánh giá kết quả, độ bao phủ, findings và ngoại lệ. | Báo cáo đã ẩn dữ liệu nhạy cảm. |
**Sau sự cố** | Khắc phục nguyên nhân, cập nhật runbook và điều kiện chạy lại. | Incident record và quyết định resume. |

## 12. Câu hỏi tự đánh giá

1. Vì sao `docker stop` hoàn tất không chứng minh ứng dụng đã hết tác động của đợt quét?
2. Cần những trường dữ liệu nào để nối một request từ ZAP tới WAF, gateway và service?
3. Nếu số lượng `429` tăng nhưng tỷ lệ `5xx` không đổi, bạn đánh giá **độ bao phủ** và **sức khỏe target** như thế nào?
4. Tại sao không nên dùng một ngưỡng cố định cho mọi staging và mọi endpoint?
5. Nếu scanner tạo hàng nghìn email sandbox nhưng HTTP đều trả `202`, chỉ số nào có thể phát hiện sớm vấn đề?
6. Khi job quét bị dừng vì sự cố, kết quả đó khác như thế nào với việc quét hoàn tất và không tìm ra cảnh báo?
7. Cơ chế nào giúp ngăn CI runner hoặc lịch nightly tự động khởi chạy lại scan sau khi người vận hành đã dừng?

## 13. Tổng kết

Một bài quét bảo mật an toàn phải **quan sát được, kiểm soát được và dừng được**. Nhật ký giúp xác định scanner đã làm gì và request đi tới đâu; giám sát giúp nhận ra tải, lỗi và tác động nghiệp vụ đang xảy ra; cơ chế dừng khẩn cấp giúp ngăn request mới trước khi sự cố lan rộng. Dừng ở nguồn vẫn cần đi kèm kiểm soát retry/scheduler, quan sát các request đã vào hệ thống và xác minh hậu quả ở database, queue hoặc dịch vụ phụ thuộc.

Đối với **SAST** như Semgrep/CodeQL, bảo vệ runner, giới hạn tài nguyên, lưu bằng chứng và phân biệt lỗi scan với kết quả không có findings. Đối với **DAST** như ZAP, cần có scope staging được cấp phép, dữ liệu test, baseline, chỉ số runtime, giám sát tác dụng phụ và runbook dừng được thử nghiệm. Khi đưa vào **CI/CD**, kết quả “hoàn tất”, “thiếu độ bao phủ” và “dừng vì an toàn” phải được báo cáo riêng. Cách tổ chức này giúp nhóm DevSecOps vừa phát hiện lỗ hổng có ý nghĩa, vừa bảo vệ môi trường kiểm thử và xác minh kết quả có căn cứ.
