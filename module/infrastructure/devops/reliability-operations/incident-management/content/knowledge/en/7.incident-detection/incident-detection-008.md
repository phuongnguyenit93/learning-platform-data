# Nhận diện trường hợp hệ thống giám sát cũng bị ảnh hưởng

> **Chương:** Phát hiện sự cố  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Trọng tâm:** Phát hiện khi hệ thống quan sát và cảnh báo bị suy giảm hoặc mất khả năng hoạt động, đặc biệt khi sự cố dịch vụ và sự cố giám sát xảy ra cùng lúc. Biết cách kiểm chứng độc lập, phân cấp tác động, tổ chức Incident Command, giảm thiểu, truyền thông và xác nhận khôi phục mà không ngộ nhận “không có cảnh báo nghĩa là không có sự cố”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dịch vụ khỏe**, **dịch vụ lỗi**, **giám sát lỗi**, **cả hai cùng lỗi** và trạng thái **chưa đủ bằng chứng**.
2. Vẽ được đường đi của telemetry từ ứng dụng tới dashboard, rule cảnh báo và thông báo cho người trực; nhận biết những điểm có thể gây mất hoặc sai lệch dữ liệu.
3. Thiết kế cách phát hiện **mất mẫu, mẫu quá cũ, sai nguồn dữ liệu, kết quả query trống, rule không chạy, cảnh báo không gửi** và trường hợp đường truyền cảnh báo bị cắt.
4. Kết hợp kiểm tra từ bên ngoài, heartbeat/dead-man's switch, phép thử end-to-end và nguồn nghiệp vụ để tránh phụ thuộc hoàn toàn vào chính hệ giám sát đang hỏng.
5. Xây dựng runbook triage khi mất khả năng quan sát, bao gồm phương án kiểm chứng tạm thời, quản lý sự không chắc chắn và escalation.
6. Xác nhận khôi phục **cả năng lực quan sát lẫn dịch vụ người dùng**, xử lý khoảng dữ liệu bị mất và cải tiến hệ thống qua postmortem không đổ lỗi, runbook và diễn tập.

## 2. Nghịch lý: dashboard xanh khi hệ thống thực ra đang gặp sự cố

Giả sử một dịch vụ checkout bị lỗi xác nhận thanh toán sau khi API trả HTTP 202. Cùng thời điểm, exporter của consumer dừng phát metrics vì cấu hình collector lỗi. Dashboard hiển thị đồ thị thành công cũ hoặc không còn dữ liệu; quy tắc error-rate không tạo alert. Một số người dùng gửi ticket “đã thanh toán nhưng đơn vẫn pending”, nhưng on-call nhìn dashboard tưởng hệ thống vẫn bình thường.

Vấn đề không chỉ là lỗi ứng dụng: **khả năng phát hiện và kiểm chứng sự cố đã bị suy giảm**.

Một hệ thống giám sát có thể bị ảnh hưởng theo nhiều cách:

- **Mất hoàn toàn:** collector, máy chủ metrics hoặc dịch vụ truy vấn không hoạt động.
- **Mất một phần:** chỉ thiếu metrics của một vùng, một version, một tenant group hay một pipeline.
- **Dữ liệu cũ:** dashboard không cập nhật, cache vẫn hiển thị giá trị xanh từ 20 phút trước.
- **Dữ liệu sai:** nhãn bị đổi, counter bị đếm thiếu, clock lệch hoặc định nghĩa thành công không còn đúng.
- **Đường cảnh báo lỗi:** rule vẫn đánh giá đúng nhưng Alertmanager/router, kênh chat, SMS, email hoặc paging provider không giao thông báo.
- **Quan sát bị thiên lệch:** query lỗi, rule bị disable, silence quá rộng, quyền truy cập bị thu hồi, dữ liệu bị giảm retention hoặc sampling.
- **Lỗi đồng thời:** dịch vụ và giám sát dùng chung dependency, nên cùng mất khi vùng mạng, DNS hoặc hạ tầng đó hỏng.

**Nguyên tắc vận hành:** “Không nhìn thấy lỗi” chỉ có ý nghĩa nếu chúng ta xác minh được **dữ liệu quan sát đủ mới, đủ bao phủ và đường cảnh báo đang hoạt động**.

### 2.1. Bốn trạng thái và một trạng thái cần giữ riêng

| Tình trạng dịch vụ | Tình trạng giám sát | Diễn giải đúng | Hành động chính |
| --- | --- | --- | --- |
| Khỏe | Khỏe | Có bằng chứng chất lượng dịch vụ đạt và hệ đo tin cậy | Theo dõi thông thường |
| Lỗi | Khỏe | Có tác động người dùng, telemetry hỗ trợ điều tra | Incident cho dịch vụ; dùng SLI, logs/traces, synthetic |
| Khỏe | Lỗi | Dịch vụ có vẻ bình thường qua **nguồn độc lập**, nhưng đang mất khả năng quan sát | Sửa giám sát; duy trì kiểm chứng ngoài và đánh giá rủi ro |
| Lỗi | Lỗi | Sự cố dịch vụ đi kèm sự cố giám sát | Điều phối hai luồng việc; ưu tiên bảo vệ người dùng và dựng nguồn quan sát thay thế |
| **Chưa xác định** | Lỗi hoặc chưa xác minh | Không đủ dữ liệu khẳng định dịch vụ khỏe hay lỗi | Đánh dấu **unknown**, khẩn trương kiểm chứng độc lập và giao owner |

“Khỏe” không phải trạng thái suy ra từ việc không có alert. Trong bảng trên, “khỏe” phải được chứng minh bằng phép kiểm tra thích hợp: synthetic ngoài vào, kết quả nghiệp vụ, phản ánh người dùng hoặc số liệu độc lập còn mới.

## 3. Sơ đồ các tầng của hệ thống giám sát

```mermaid
flowchart TB
    U[Người dùng / đối tác] --> S[Dịch vụ ứng dụng]
    S --> I[Instrumentation / exporter]
    I --> C[Collector / agent / scrape]
    C --> T[Truyền telemetry / queue / remote write]
    T --> B[Kho metrics, logs, traces]
    B --> Q[Query / recording rules / dashboard]
    B --> R[Evaluation rules]
    R --> A[Alert router / Alertmanager]
    A --> P[Paging / chat / email]
    P --> O[On-call / Incident Commander]

    X[Synthetic hoặc business reconciliation độc lập] --> E[Đường giám sát ngoài băng]
    E --> O
    W[Watchdog heartbeat của đường cảnh báo chính] --> E
```

Sơ đồ mang tính khái niệm: triển khai thực tế có thể push thay vì scrape, log và trace dùng backend khác, rule chạy bên ngoài kho dữ liệu hoặc dashboard truy vấn nhiều nguồn. **Mỗi mũi tên là một điểm cần được kiểm chứng, không chỉ mỗi thành phần.**

### 3.1. Đường dữ liệu và đường điều khiển

- **Đường dữ liệu (data plane):** phát sinh telemetry, gom, truyền, lưu, truy vấn. Dữ liệu có thể bị mất, trễ, thiếu một cohort hoặc sai nhãn.
- **Đường đánh giá (evaluation plane):** rule lấy dữ liệu, chạy đúng lịch và tạo trạng thái firing/resolved. Rule có thể lỗi vì query, cấu hình, evaluator quá tải hoặc phiên bản thay đổi.
- **Đường thông báo (notification plane):** router phân nhóm, silence/inhibit, gửi paging/chat và bảo đảm on-call nhận được. Rule firing không bảo đảm con người được đánh thức.
- **Đường quản trị (control plane):** cấu hình collection, quyền truy cập, service discovery, secret, deploy, DNS, certificate, quota và lịch trực. Sai cấu hình có thể khiến toàn hệ thống “mù”.
- **Đường kiểm chứng độc lập:** phép thử dịch vụ và watchdog không phụ thuộc cùng toàn bộ tập thành phần với hệ giám sát chính.

Một dashboard hoạt động và hiển thị số liệu chỉ chứng minh **một phần** của chuỗi. Nó không chứng minh paging provider đang giao thông báo, rule còn được bật hay mọi service/region đều có telemetry.

## 4. Phân loại lỗi theo từng tầng

| Tầng | Cơ chế lỗi | Triệu chứng dễ thấy | Kiểm chứng phù hợp |
| --- | --- | --- | --- |
| **Instrumentation** | Exporter chết, thay tên metric, label mất, counter ngừng tăng | SLI của một phiên bản trống dù service còn nhận request | Kiểm tra contract instrument, metric inventory, heartbeat, lưu lượng độc lập |
| **Service discovery / scrape** | Target mất khỏi danh sách hoặc scrape timeout | `up=0` với target còn tồn; hoặc series `up` biến mất khi target mất khỏi discovery | So sánh expected targets, `up`, logs scrape và danh sách dịch vụ dự kiến |
| **Agent / collector** | Buffer đầy, CPU/throttling, cấu hình sai, exporter pipeline lỗi | Mất telemetry của nhiều service cùng collector | Queue/backpressure, drop counters, log collector và backend độc lập |
| **Network / transport** | DNS, TLS, firewall, remote-write queue bị kẹt | Dữ liệu đến chậm theo vùng, backlog tăng | Độ trễ vận chuyển, queue pending, network path, timestamp mẫu |
| **Storage / ingest** | Backend đầy dung lượng, quá cardinality, lỗi replication hoặc retention | Mẫu mới không query được, query trả thiếu | Ingestion health, storage quota, dữ liệu đầu vào và quy tắc retention |
| **Query / dashboard** | Query sai nhãn, cache, datasource lỗi, time range lệch | Dashboard trống/xanh giả, bảng giữa đội trực mâu thuẫn | Mở query gốc, kiểm tra thời điểm mẫu, so sánh backend và datasource |
| **Rules** | Rule bị disable, lỗi evaluation, thiếu recording rule, mất series | Không có page dù dữ liệu thật đã vượt ngưỡng | Health và thời điểm evaluation, thử rule với dữ liệu test, kiểm tra cấu hình |
| **Routing / silence** | Alertmanager/router lỗi, silence quá rộng, inhibit sai | Alert firing nhưng không có notification | Kiểm tra active alert, routing tree, silences, notification delivery |
| **Paging provider / người nhận** | Token hết hạn, quota, API lỗi, lịch trực sai | Dữ liệu và alert tốt nhưng không ai được báo | Canary thông báo thực, kiểm tra xác nhận nhận và tuyến dự phòng |
| **Quyền/đồng hồ/cấu hình** | IAM mất quyền đọc, certificate hết hạn, clock skew, rollout cấu hình hỏng | Chỉ một nhóm/dashboard bị ảnh hưởng; timeline lệch | Audit change, clock sync, secret/certificate và kiểm thử trên quyền thực |

Lỗi một tầng có thể phát sinh tín hiệu ở tầng khác. Ví dụ collector quá tải làm backend không nhận metric; nếu chỉ giám sát backend “server up” thì vẫn bỏ sót. Vì vậy cần **kiểm tra chất lượng dữ liệu lẫn khả năng giao cảnh báo**, không chỉ endpoint `/health` của stack quan sát.

## 5. Ba thuộc tính nền tảng của telemetry khỏe

### 5.1. Presence — nguồn dữ liệu có xuất hiện không?

Một metric mong đợi của service critical phải có chuỗi dữ liệu khi exporter và scrape được thiết kế hoạt động. Nếu một vùng có 5 target dự kiến mà dashboard chỉ hiển thị 4 target, trung bình từ 4 target còn lại có thể trông tốt hơn thực tế.

Cần theo dõi **expected inventory**: dịch vụ, vùng, instance, loại pipeline và điểm synthetic **được kỳ vọng tồn tại**. So sánh tập “đang được phát hiện” với tập “phải có”, bao gồm target biến mất khỏi service discovery.

### 5.2. Freshness — mẫu gần nhất có đủ mới không?

Một exporter sống nhưng chỉ phát giá trị cũ vẫn có thể làm dashboard xanh giả. Với nguồn phải gửi heartbeat mỗi phút, lần heartbeat cuối cách hiện tại 15 phút là dấu hiệu bất thường.

Cần biết:

- Tần suất scrape/export kỳ vọng.
- Thời điểm mẫu phát sinh so với thời điểm ingest.
- Độ trễ backend và hiệu ứng cache/dashboard refresh.
- Trường hợp dữ liệu **hợp lệ đứng yên**: counter không tăng khi không có request không phải dấu hiệu exporter hỏng.
- Dữ liệu metric bị đánh dấu stale hoặc không còn hiện diện sẽ có hành vi khác nhau tùy backend và query.

Không đồng nhất **giá trị không đổi** với **mẫu cũ**. Một gauge hàng đợi bằng 0 được scrape mới mỗi 15 giây có thể hoàn toàn bình thường; một số 0 giữ trên dashboard từ 30 phút trước thì không.

### 5.3. Completeness — dữ liệu có bao phủ đủ phạm vi không?

Một rule kiểm tra tỷ lệ lỗi của `region-a` chỉ hữu ích nếu:

- Cả tử số và mẫu số được đo đúng cho vùng đó.
- Các series `good` và `bad` có quy ước xuất bản rõ.
- Không bị mất một shard, endpoint, phiên bản hoặc client mà không tạo cảnh báo.
- Những thao tác thất bại **trước khi đến server** được phát hiện bởi nguồn khác (RUM/synthetic).
- Sampling, filter và retention không tạo khoảng trống không được công bố.

Ví dụ: 9/10 consumer vẫn gửi metrics, nhưng consumer thứ 10 xử lý sai 100% request rồi ngừng exporter. Aggregation trên 9 consumer còn lại sẽ báo tỷ lệ lỗi thấp. Cần kiểm tra **completeness theo expected targets và cohort** trước khi tin vào SLI.

## 6. Phân biệt lỗi giám sát với sự cố dịch vụ thật

Một alert về mất telemetry là **tín hiệu suy giảm khả năng quan sát**, không tự chứng minh khách hàng bị outage. Quy trình phải phân biệt ít nhất bốn giả thuyết.

| Quan sát | Các giả thuyết hợp lý | Phép thử để phân biệt |
| --- | --- | --- |
| `up=0` cho một target | Service/exporter không trả lời, network scrape lỗi hoặc target cấu hình sai | Truy cập dịch vụ từ điểm đo khác, kiểm tra synthetic, health, network path và logs |
| Series `up` của một vùng biến mất | Target bị xóa khỏi discovery, Prometheus thiếu target, cấu hình selector bị đổi | So sánh inventory kỳ vọng và discovery; kiểm tra vùng khác |
| Không có metric checkout mới | Không có traffic, exporter/collector hỏng, người dùng không thể tới server | Synthetic E2E, số request từ CDN/gateway, business events và telemetry health |
| Dashboard hiển thị 100% success | Dịch vụ thật khỏe hoặc chỉ những request thành công được ghi nhận | Kiểm tra mẫu số, client timeout, pending quá hạn, timestamp và cohort |
| Synthetic fail nhưng SLI server bình thường | Lỗi client/CDN/DNS, probe lỗi, hoặc service fail theo cohort nhỏ | Probe từ vị trí thứ hai, RUM, request từ cùng vùng và fixture |
| Rule đang firing nhưng không có page | Alert routing, silence, notification provider hay lịch trực lỗi | Kiểm tra evaluation → router → delivery → ack, dùng kênh dự phòng |

**Không dùng “đã phát hiện monitoring outage” làm lý do đóng incident dịch vụ.** Nếu người dùng đang bị tác động, phải duy trì ứng phó kể cả khi dashboard không hoạt động; dựng đường quan sát tạm và giữ timeline những gì còn biết.

## 7. Dùng PromQL để phát hiện mất khả năng quan sát

Các ví dụ dưới đây giả định hệ dùng Prometheus hoặc PromQL tương thích; metric và label thực tế khác nhau theo triển khai. Rule sản xuất cần được kiểm tra bằng dữ liệu thực, bao gồm các vùng, target và thời gian đánh giá mong đợi.

### 7.1. Target có trong discovery nhưng scrape thất bại

```promql
# Target còn được khám phá nhưng không scrape thành công.
up{job="checkout-api"} == 0
```

`up=0` có thể do lỗi exporter/đường scrape; không chứng minh bản thân hành trình checkout thất bại. Nếu target **biến mất khỏi service discovery**, chuỗi `up` có thể không tồn tại nên biểu thức trên không phát hiện. Cần alert riêng cho expected inventory.

### 7.2. Một chuỗi được kỳ vọng nhưng không có mẫu

```promql
# Kiểm tra chuỗi up của đúng target/vùng mong đợi
# hoàn toàn không xuất hiện trong 5 phút.
absent_over_time(
  up{job="checkout-api",region="region-c"}[5m]
)
```

Truy vấn này chỉ phát hiện khi **không có chuỗi nào** khớp bộ lọc. Nếu region-c dự kiến 4 target nhưng chỉ còn 3 target, biểu thức có thể không firing vì vẫn còn dữ liệu. Hãy so sánh số target thực với một danh sách/metric **target inventory** độc lập, hoặc tạo rule cho từng nhóm target mong đợi. Với `up=0` tồn tại, `absent_over_time` **không** báo mất chuỗi: cần cả hai loại kiểm tra.

### 7.3. Tuổi lần heartbeat thành công

Giả sử exporter xuất gauge `telemetry_heartbeat_timestamp_seconds` chứa **thời điểm Unix do process cập nhật mới mỗi phút**, không phải timestamp của giao dịch cuối:

```promql
# Heartbeat đã không được process cập nhật quá 5 phút.
(
  time() -
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker"
  }
) > 300
```

Điểm quan trọng:

- Giá trị gauge **phải thực sự được cập nhật** sau mỗi nhịp heartbeat, không chỉ export lại timestamp cũ.
- Truy vấn dựa vào đồng hồ của process; cần đồng bộ thời gian và xử lý clock skew.
- Nếu metric biến mất hoàn toàn, phép trừ trên không trả chuỗi để báo lỗi; cần kiểm tra absent/expected inventory riêng.
- Một heartbeat hợp lệ ở exporter không chứng minh **business events** của consumer đang được phát đầy đủ. Nên kết hợp kiểm tra hành trình và tác động.

### 7.4. Phát hiện mẫu có timestamp cũ

Với một metric luôn được scrape và xuất mẫu mới khi khỏe, `timestamp(metric)` cho biết timestamp của mẫu gần nhất được PromQL chọn; có thể dùng để phát hiện dữ liệu bất thường nếu backend còn trả một mẫu đủ cũ:

```promql
# Chỉ minh họa khi một chuỗi cũ vẫn còn được chọn ở query.
time() - timestamp(
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker"
  }
)
```

Tuy nhiên, trong Prometheus, cơ chế lookback và staleness có thể khiến **mẫu quá cũ không còn được chọn**; biểu thức có thể biến mất thay vì trả tuổi lớn. Vì vậy không xây toàn bộ kế hoạch phát hiện mất dữ liệu dựa vào phép trừ `timestamp()`. Kết hợp `absent_over_time`, `up`, heartbeat theo hợp đồng và giám sát ingestion/retention.

### 7.5. Mất hoàn toàn chuỗi trong một cửa sổ

```promql
absent_over_time(
  telemetry_heartbeat_timestamp_seconds{
    service="checkout-worker",
    region="region-c"
  }[10m]
)
```

Rule cần biết **region-c thực sự được kỳ vọng tồn tại**. Nếu có hàng chục vùng/tenant thay đổi động, hãy quản lý inventory và thiết kế biểu thức group matching hoặc recording rule theo inventory; không coi truy vấn absent trên toàn hệ thống là đủ phát hiện từng vùng mất dữ liệu.

### 7.6. Các metric tự giám sát hạ tầng observability

Nhóm metric hữu ích tùy backend:

| Nhóm | Nên theo dõi gì? | Phát hiện kiểu lỗi |
| --- | --- | --- |
| Scrape / target health | `up`, tỷ lệ scrape failure, số target hiện tại/dự kiến | Target hỏng hoặc mất discovery |
| Collector/exporter | Queue depth, số telemetry bị drop, lần gửi lỗi, buffer quá hạn | Backpressure và mất dữ liệu trước backend |
| Remote write / ingestion | Dữ liệu chờ gửi, độ trễ ingest, reject/quota, tốc độ nhận mẫu | Backend không nhận đủ hoặc nhận chậm |
| Query / rule evaluation | Rule evaluation failure, duration vượt interval, rule group bỏ chạy | Cảnh báo không được đánh giá đúng |
| Alert router | Alert nhận vào, silences, lỗi notification, retry, queue | Cảnh báo bị nuốt hoặc không phát ra |
| Synthetic scheduler | Probe completion, probe age, kết quả probe từ các vùng | Probe ngừng chạy hoặc chỉ một vị trí lỗi |
| Truy cập / storage | Authentication/authorization failure, quota, disk/retention | Dashboard không truy vấn được, dữ liệu bị rút ngắn |

Tên metric cụ thể thay đổi theo phiên bản và sản phẩm. Không sao chép một tên “có vẻ hợp lý” thành rule production khi chưa kiểm tra nó được exporter thực tế phát ra và có nhãn đúng.

## 8. Watchdog, heartbeat và dead-man's switch

### 8.1. Vì sao rule “monitoring down” trong chính hệ monitoring có thể không đủ?

Nếu toàn bộ Prometheus/Alertmanager mất, các rule bên trong có thể **không chạy**. Vì vậy cảnh báo “Prometheus đang hỏng” cấu hình ngay trong Prometheus sẽ mất cơ hội gửi đi đúng lúc cần thiết.

Một mô hình chống điểm mù là **dead-man's switch**: hệ thống cảnh báo chính gửi một tín hiệu định kỳ qua đường thông báo tới một dịch vụ kiểm tra **độc lập hơn**; nếu tín hiệu không đến đúng hạn, dịch vụ ngoài phát cảnh báo.

```mermaid
flowchart LR
    A[Hệ giám sát chính] --> B[Watchdog alert định kỳ]
    B --> C[Alert router chính]
    C --> D[Endpoint kiểm tra bên ngoài]
    D --> E{Heartbeat có đến đúng hạn?}
    E -- Không --> F[Kênh paging dự phòng / đội trực]
    E -- Có --> G[Theo dõi tiếp]
```

Cần nhấn mạnh hai giới hạn:

1. Nếu rule watchdog vẫn chạy nhưng **collector dịch vụ chính đã hỏng**, heartbeat vẫn đến và watchdog ngoài vẫn xanh. Vì vậy watchdog kiểm tra **đường cảnh báo**, không kiểm tra toàn bộ chất lượng telemetry.
2. Nếu hệ ngoài dùng cùng DNS, vùng cloud, credential, mạng hoặc paging provider với đường chính, cả hai có thể **cùng thất bại**. Độc lập thực chất quan trọng hơn việc chỉ có hai công cụ.

### 8.2. Ví dụ watchdog alert trong Prometheus

```yaml
groups:
  - name: monitoring-watchdog
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Heartbeat của đường cảnh báo chính"
```

Đây là ví dụ **khái niệm**: rule luôn firing để một router/receiver phù hợp gửi nhịp lặp đến endpoint kiểm tra ngoài. Cần cấu hình cụ thể **repeat interval, group/routing, receiver, nhịp được kỳ vọng và timeout**; nếu hệ gửi lại chậm, endpoint ngoài có thể báo giả. Không để rule này đánh thức on-call liên tục. Bản thân `vector(1)` không kiểm chứng các SLI, exporter hay khả năng người trực xác nhận page.

### 8.3. Heartbeat đúng nghĩa là bài kiểm tra có đầu cuối

Một mức kiểm tra cao hơn chỉ “server alive” là tạo một **canary telemetry**:

1. Một nguồn độc lập phát một sự kiện/metric có giá trị và timestamp được biết trước.
2. Collector và pipeline ingest dữ liệu canary.
3. Backend trả về đúng giá trị trong cửa sổ kỳ vọng.
4. Một rule kiểm tra canary phát trạng thái mong đợi.
5. Alert router giao canary tới receiver/test endpoint.
6. Bộ kiểm chứng bên ngoài xác nhận cả **giá trị, độ trễ và việc nhận notification**.

Canary cần được cách ly để không tạo page hoặc chi phí giao dịch thật. Có thể dùng tài khoản/tenant kiểm thử, giới hạn tần suất, nội dung không nhạy cảm và cơ chế tránh side effect.

## 9. Tách đường giám sát ngoài băng (out-of-band)

### 9.1. Giám sát từ nhiều vị trí

Một phép thử tại cùng data center với ứng dụng có thể bị ảnh hưởng chung bởi mạng nội bộ; một phép thử từ bên ngoài có thể phát hiện lỗi DNS/CDN/TLS mà server metrics không thấy.

Các nguồn đối chứng thực tế:

- Synthetic từ **ít nhất một vị trí/mạng độc lập phù hợp** với đường của người dùng.
- Sự kiện nghiệp vụ từ hệ thống lưu trữ/cổng thanh toán khác đường thu metrics chính.
- Báo cáo đối tác hoặc support khi một chức năng quan trọng bị lỗi.
- Trạng thái collector/backend ở một vùng khác hoặc nhà cung cấp khác nếu yêu cầu độ tin cậy cao.
- Health của paging provider hoặc canary thông báo tới **receiver thực**.
- Kiểm thử dịch vụ qua đường truy cập công khai, xác nhận nội dung chứ không chỉ TCP 443 trả lời.

**Đa vùng không tự đồng nghĩa độc lập:** hai probe cùng sử dụng một tài khoản đã hết hạn hoặc cùng nhà cung cấp DNS vẫn có thể cùng thất bại vì một nguyên nhân không liên quan đến hệ thống người dùng. Thiết kế phải chú ý **failure domain** (vùng, mạng, dependency, credential, control plane).

### 9.2. Chọn mức độc lập phù hợp

| Cách kiểm chứng | Giảm được rủi ro | Chưa giải quyết hết |
| --- | --- | --- |
| Hai Prometheus trong cùng cluster | Một instance hỏng | Cluster/control plane/network chung vẫn là điểm lỗi |
| Prometheus khác vùng | Lỗi một vùng hạ tầng | Có thể chung IAM, DNS, storage/quota hoặc pager |
| Black-box probe ngoài cloud chính | Lỗi scrape/exporter, mạng nội bộ, frontend | Probe có thể lỗi fixture hoặc chỉ kiểm tra một hành trình |
| Domain reconciliation dùng nguồn giao dịch độc lập | Dữ liệu HTTP xanh nhưng nghiệp vụ sai | Nguồn đối soát có thể trễ, cần cutoff và phiên bản |
| Watchdog do dịch vụ ngoài nhận | Alert router/rule chính mất nhịp | Không phát hiện mọi mất metrics nếu watchdog còn chạy |
| Kênh liên hệ dự phòng với on-call | Paging provider chính mất hoặc lịch trực sai | Cần diễn tập để biết con người thực sự nhận được |

Mục tiêu không phải tăng số lượng công cụ vô hạn, mà là **loại bỏ những phụ thuộc chung nguy hiểm** cho các hành trình, môi trường và kênh cảnh báo trọng yếu.

## 10. Tín hiệu mất telemetry phải là trạng thái riêng

### 10.1. Không ép kết quả quan sát vào xanh/đỏ

Một dashboard thường gắn trạng thái:

- **GOOD:** có mẫu mới, đủ bao phủ và SLI đáp ứng điều kiện.
- **BAD:** có mẫu đáng tin và SLI không đạt.
- **UNKNOWN:** không có dữ liệu đủ mới/đủ phạm vi hoặc pipeline đo đang hỏng.
- **NOT_APPLICABLE:** không có đối tượng/phạm vi phải đo theo lịch hợp lệ, ví dụ không có batch dự kiến trong ngày.

Không nên dùng `coalesce(..., 0)` hoặc cấu hình “no data = OK” một cách vô điều kiện cho những SLI quan trọng. Phép điền số 0 có thể biến **lỗi bị mất mẫu thành thành công giả**. Nếu hệ hiển thị ba trạng thái, `UNKNOWN` vẫn cần owner, trigger escalation và kiểm chứng độc lập.

### 10.2. Mất metrics không có nghĩa mất logs/traces

Nếu chỉ hệ metrics hỏng, logs, traces, RUM hoặc business events có thể còn dùng được. Hãy xác định ranh giới hỏng thay vì tuyên bố “mất tất cả observability”:

| Nguồn còn hoạt động | Có thể làm gì? | Không được suy điều gì? |
| --- | --- | --- |
| Logs | Lọc lỗi, phiên bản, thời điểm, message retry/DLQ | Log volume không tự tạo tỷ lệ lỗi toàn dịch vụ |
| Traces | Xem request chậm/lỗi và dependency liên quan | Sampling không đảm bảo đo quy mô |
| Synthetic | Kiểm tra khả dụng/hành trình từ ngoài vào | Một probe không đại diện mọi client |
| RUM | Theo dõi nhóm client thật và lỗi tải trang | Trang không tải được có thể không gửi telemetry |
| Domain events | Đối soát giao dịch, kết quả cuối, backlog | Sự kiện có thể đến chậm; cần kiểm tra cutoff |
| Support/đối tác | Thu triệu chứng và mức tác động định tính | Ticket không phải mẫu ngẫu nhiên để tính SLI |

Trong thời gian monitoring outage, dashboard tạm có thể được dựng từ một nguồn còn lại; phải ghi rõ **độ tin cậy, phạm vi và thời gian đo**. Không biến một số liệu tạm thành báo cáo SLO chính thức nếu nó không cùng định nghĩa.

## 11. Triage khi bảng điều khiển đột nhiên không còn dữ liệu

```mermaid
flowchart TD
    A[Dashboard trống / alert không tới / telemetry chậm] --> B[Kiểm tra đồng hồ, phạm vi query và phiên đăng nhập]
    B --> C{Có lỗi người dùng được báo hoặc probe fail?}
    C -- Có --> D[Mở tuyến ứng phó dịch vụ dựa trên tác động]
    C -- Chưa rõ --> E[Chạy phép thử ngoài băng]
    D --> F[Khoanh ranh giới giám sát bị ảnh hưởng]
    E --> F
    F --> G{Lỗi ở thu thập, lưu trữ, rule hay thông báo?}
    G --> H[Kiểm tra inventory, up/absent, heartbeat và ingestion]
    G --> I[Kiểm tra evaluator, router, silence, delivery, on-call]
    H --> J[Khôi phục đường đo và tránh mất chứng cứ]
    I --> J
    J --> K[Kiểm thử end-to-end; đối chiếu người dùng và tồn đọng]
    K --> L[Khôi phục có xác nhận / hậu kiểm]
```

### 11.1. Những bước trong giai đoạn đầu

1. **Đánh dấu “visibility degraded/unknown”** cho nhóm SLI không còn đủ dữ liệu. Ghi thời điểm cuối thấy mẫu đáng tin và những vùng/luồng bị mất.
2. **Kiểm chứng từ phía người dùng:** synthetic E2E, nguồn nghiệp vụ, support/partner và RUM còn hoạt động. Nếu có tác động thật hoặc rủi ro cao, mở incident phù hợp ngay cả khi không có metric.
3. **Kiểm tra query và giao diện:** time range, timezone, datasource, permission, caching, label selector, dashboard version và những thay đổi gần đây.
4. **Kiểm tra target inventory:** những exporter/instance/vùng nào phải tồn tại, cái nào `up=0`, cái nào mất khỏi service discovery.
5. **Kiểm tra collector/transport:** agent, queue, drop, buffer, network/TLS, remote-write lag, ingestion/backpressure và quota.
6. **Kiểm tra backend/rule:** dữ liệu đã ingest hay chưa, recording rules có chạy đúng, rule evaluation có lỗi, alert firing có hiện ở backend không.
7. **Kiểm tra thông báo:** router, silence/inhibit, receiver token, paging delivery, lịch trực và xác nhận người nhận.
8. **Chọn biện pháp giảm thiểu:** chuyển đường giám sát dự phòng, khôi phục collector/quota/config, tạm dùng synthetic/domain outcomes và thiết lập nhịp kiểm tra thủ công.
9. **Ghi bằng chứng và hành động:** thay đổi cấu hình, khoảng dữ liệu mất, owner và phép xác minh kế tiếp.
10. **Định nghĩa tiêu chí phục hồi:** nguồn telemetry đã gửi mới, đầy đủ; rule và thông báo hoạt động; chất lượng dịch vụ được đo lại và hậu quả tồn đã xử lý.

Đây là **trình tự khái niệm**, không phải yêu cầu phải hoàn thành đủ 10 bước trước khi đánh thức on-call. Với nghi ngờ giao dịch trùng, mất dữ liệu hoặc sai quyền truy cập, ưu tiên tuyến ứng phó khẩn theo chính sách ngay.

### 11.2. Khi người trực chỉ có quyền truy cập hạn chế

Có thể xảy ra lỗi IAM hoặc công cụ truy vấn khiến chính người trực không mở được dashboard. Hãy bảo đảm runbook có:

- Kênh xem trạng thái tổng hợp dự phòng với quyền tối thiểu.
- Cơ chế phân công một người được phép kiểm tra backend/log và người phê duyệt quyền khẩn theo chính sách.
- Thông tin liên hệ owner hạ tầng giám sát và on-call dự phòng.
- Quy tắc **không chia sẻ credential hoặc token qua chat incident** chỉ để mở dashboard.
- Cách nhận thông tin từ synthetic, support/partner và bảng đối soát có kiểm soát quyền.

Một đường break-glass access nếu có phải được kiểm soát, ghi audit và thu hồi đúng quy trình.

## 12. Những anti-pattern tạo “xanh giả”

| Anti-pattern | Kết quả nguy hiểm | Cách thay đổi |
| --- | --- | --- |
| Dashboard dùng giá trị cuối làm “hiện tại” | SLI trông đạt khi metric đã ngừng gửi | Hiển thị timestamp, freshness và trạng thái unknown |
| Tự coi query rỗng bằng 0 lỗi | Metric `bad` biến mất tạo tỷ lệ lỗi 0% | Kiểm tra đủ series, mẫu số, inventory và absent |
| Chỉ cảnh báo `up=0` | Target biến mất khỏi discovery không được phát hiện | So sánh expected targets và missing series |
| Chỉ giám sát chính Prometheus bằng chính Prometheus đó | Khi Prometheus hỏng, alert nội bộ không chạy | Watchdog ngoài và kiểm thử ngoài băng |
| Hai bản sao cùng cluster, cùng mạng và paging provider | Một failure domain làm cả hai im lặng | Phân tích phụ thuộc chung, chia failure domain cho luồng quan trọng |
| Rule luôn firing nhưng notification bị silence | Watchdog hiển thị firing mà người trực không biết | Kiểm tra receiver ngoài và toàn tuyến delivery |
| Synthetic chỉ gọi `/health` | Không thấy sai nghiệp vụ hoặc dữ liệu cũ | E2E kiểm tra kết quả cuối, fixture và deadline |
| Bị giảm retention/quota mà không báo | Mất số liệu lịch sử cần tái dựng sự cố | Theo dõi dung lượng, ingest reject/drop và retention thực |
| Đổi metric name/labels không cập nhật rule | Alert âm thầm hết dữ liệu | Contract tests và kiểm tra rule sau deploy |
| Thử nghiệm alert bằng cách tắt dịch vụ thật | Có thể gây gián đoạn khách hàng không cần thiết | Dùng canary/rule test cô lập và diễn tập có kiểm soát |
| Cảnh báo trùng lặp sau failover | Pager storm và on-call bỏ lỡ tín hiệu thực | Deduplicate, group và kiểm thử đường primary/secondary |
| Xem “collector hồi phục” là “dịch vụ hồi phục” | Backlog telemetry và giao dịch người dùng còn lỗi | Kiểm tra riêng chất lượng dịch vụ và giám sát |

## 13. Thiết kế HA và bảo vệ đường cảnh báo

### 13.1. Chọn điểm bảo vệ phù hợp với mức độ quan trọng

Một mô hình độ tin cậy cao có thể gồm:

- **Collector dự phòng** hoặc pipeline được phân tách theo vùng, với khả năng buffer/retry có giới hạn.
- **Giám sát backend** từ một thành phần khác hoặc một vùng ngoài failure domain chính.
- **Synthetic độc lập** chạy hành trình người dùng quan trọng từ nhiều mạng/địa điểm.
- **Watchdog ngoài** kiểm tra việc rule/alert router gửi nhịp đều.
- **Paging dự phòng** và lịch trực được kiểm thử thực, không chỉ cấu hình trên giấy.
- **Phép đo kết quả nghiệp vụ** từ nguồn có thẩm quyền để đối chiếu khi metrics thiếu.
- **Runbook giảm chế độ hoạt động** khi observability gián đoạn: không tiếp tục rollout rủi ro cao nếu không đủ điều kiện giám sát.

Các lựa chọn dự phòng phải cân đối chi phí, độ phức tạp và yêu cầu của hệ thống. Việc thêm nhiều thành phần đôi khi tạo thêm đường lỗi cấu hình hoặc alert trùng; điều quan trọng là **kiểm thử toàn tuyến**, không chỉ đếm số instance.

### 13.2. Bảo vệ khả năng phát hiện của rollout

Trước khi tăng canary/rollout của thay đổi lớn, cần kiểm tra:

1. SLI chính và nhóm canary có **dữ liệu mới**.
2. Logs/traces hoặc nguồn chẩn đoán phù hợp vẫn có thể truy vấn.
3. Rule và kênh page cho chức năng trọng yếu còn hoạt động.
4. Synthetic E2E và trạng thái user journey có thể phân biệt bản mới/bản cũ.
5. Nếu telemetry critical mất, rollout nên **tạm dừng theo quy tắc kiểm soát rủi ro**, thay vì coi “không có lỗi” là quyền tiếp tục.

Không tắt cảnh báo hoặc nới rule vô hạn để cho deploy qua. Nếu cần maintenance window/silence, phải có thời hạn, phạm vi, owner và phép kiểm chứng thay thế.

## 14. Kế hoạch tạm thời khi observability đang hỏng

Nếu không thể khôi phục telemetry ngay, đội ứng phó cần dựng một **bức tranh tối thiểu có căn cứ**:

| Nhu cầu | Cách duy trì tạm thời | Giới hạn |
| --- | --- | --- |
| Biết dịch vụ còn truy cập được | Synthetic API/browser từ vùng ngoài | Không bao phủ mọi cohort |
| Biết giao dịch quan trọng thành công | Đối soát từ ledger/domain events | Có độ trễ, cần cutoff nhất quán |
| Biết lỗi ở một dependency | Logs từ backend còn hoạt động, trang trạng thái/đầu mối đối tác | Không tự định lượng tác động người dùng |
| Biết frontend có lỗi | RUM còn lại, synthetic browser, phản ánh support | RUM có thể thiếu khi trang không tải |
| Biết hệ giám sát hồi phục | Test canary ingest→query→rule→receiver và kiểm tra mẫu timestamp | Một canary không bảo đảm mọi region |
| Đảm bảo người trực cập nhật | Nhịp kiểm chứng thủ công có người chịu trách nhiệm và kênh dự phòng | Không bền vững, cần thay bằng tự động khi khôi phục |

Cần ghi **nguồn, thời gian, mức chắc chắn, phạm vi và owner** trong mọi báo cáo thay thế. Không công bố rằng SLO đang đạt dựa trên phép đo tạm không cùng định nghĩa hoặc dữ liệu thiếu mẫu. Thay vào đó nói rõ trạng thái chất lượng **đang kiểm chứng** và nguồn đã dùng.

### 14.1. Sự không chắc chắn ảnh hưởng trực tiếp tới quyết định

Khi observability bị suy giảm, cần thận trọng hơn với các thao tác có thể mở rộng blast radius, ví dụ deploy lớn, thay đổi cơ sở dữ liệu, xóa DLQ, replay thanh toán hoặc failover hàng loạt. Một quyết định vận hành hợp lý có thể là:

- Tạm dừng rollout cho đến khi có đường kiểm chứng đủ tin cậy.
- Duy trì nguồn trạng thái service từ ngoài vào.
- Ưu tiên khôi phục khả năng đo cho hành trình trọng yếu, trước các dashboard ít cấp thiết.
- Giảm tốc thay đổi rủi ro cao; không mặc định phải dừng mọi công việc không liên quan.
- Giữ nhịp cập nhật và đường escalation rõ trong khi còn khoảng mù.

## 15. Kết nối với Incident Command và truyền thông

### 15.1. Khi nào mở incident về hệ giám sát?

Không có ngưỡng severity chung cho mọi tổ chức. Đánh giá:

- Bao nhiêu dịch vụ/hành trình trọng yếu đang **mất khả năng được quan sát**?
- Mất riêng dashboard, mất ingestion, rule không đánh giá hay **pager không giao thông báo**?
- Có kiểm chứng ngoài băng đủ độ tin cậy không?
- Monitoring outage kéo dài bao lâu; có trùng một sự cố dịch vụ hay rollout rủi ro không?
- Có nguy cơ mất dữ liệu audit hoặc bằng chứng cần thiết không?
- Nếu xảy ra sự cố dịch vụ mới, đội trực có thể phát hiện và phản ứng đúng hạn không?

Một hệ thống có thể bị suy giảm giám sát nghiêm trọng **ngay cả khi chưa thấy người dùng lỗi**, vì khả năng phát hiện đang mất. Severity do policy xác định, không chỉ từ % thiếu metrics.

### 15.2. Hai luồng công việc song song khi cả dịch vụ và giám sát cùng lỗi

| Nhóm | Đầu ra cần chịu trách nhiệm |
| --- | --- |
| **Incident Commander** | Một mục tiêu điều phối chung, severity, owner, quyết định và nhịp cập nhật |
| **Service investigation/mitigation** | Dùng nguồn hiện có để xác minh tác động, giảm thiểu lỗi dịch vụ |
| **Observability restoration** | Khôi phục collection/query/rules/notification và đảm bảo dữ liệu tin cậy |
| **SLI/impact owner** | Xác định phần đo được, phần mất dữ liệu, khả năng ước lượng tác động |
| **Support/partner liaison** | Ghi triệu chứng, phạm vi, giao dịch tồn và thông điệp người dùng |
| **Communications lead** | Phân biệt trạng thái dịch vụ với trạng thái khả năng giám sát, không khẳng định quá mức |

Tổ chức nhỏ có thể gộp vai trò, nhưng cần **tránh mọi kỹ sư chỉ tập trung sửa Prometheus trong khi giao dịch khách hàng vẫn sai** hoặc chỉ sửa dịch vụ rồi bỏ quên pager chưa hoạt động.

### 15.3. Mẫu thông điệp nội bộ

```text
Trạng thái quan sát:
- Telemetry metrics của checkout-worker tại region-c không cập nhật
  từ khoảng 10:07 UTC; dashboard SLI cohort này chưa đáng tin.
- Đường cảnh báo chính cho nhóm metric liên quan đang được kiểm tra.

Tác động dịch vụ:
- Synthetic checkout từ ngoài vào thất bại ở bước xác nhận trong
  2/3 lần thử gần nhất tại region-c.
- Tổng số giao dịch bị ảnh hưởng chưa xác định; đội điều tra đang
  đối soát dữ liệu nghiệp vụ và thông tin hỗ trợ khách hàng.

Hành động:
- On-call checkout xử lý triệu chứng người dùng; observability owner
  kiểm tra collector/remote-write và notification; IC điều phối.

Cập nhật tiếp theo: [thời điểm, timezone].
```

Thông điệp tới khách hàng nên tập trung vào **triệu chứng đã xác nhận và hành động hỗ trợ**; không cần liệt kê cấu trúc Prometheus trừ khi có ảnh hưởng tới cam kết báo cáo. Không tuyên bố tất cả dịch vụ khỏe hoặc outage toàn phần khi chưa có chứng cứ.

## 16. Case study: lỗi checkout và mất metrics ở cùng một vùng

### 16.1. Bối cảnh giả định

Hệ thống checkout gồm gateway, API, queue, consumer thanh toán, Prometheus/collector và Alertmanager. Đội trực dùng SLI completion: đơn hàng phải được xác nhận trong 2 phút. Một lần thay đổi cấu hình vùng `region-c` làm collector không gửi được telemetry từ consumer, trong khi cũng có lỗi callback ở provider B.

Toàn bộ mốc thời gian, con số và tên vùng dưới đây là **giả định phục vụ học tập**.

| Mốc | Triệu chứng từ các nguồn | Diễn giải và quyết định |
| --- | --- | --- |
| **10:00** | SLI checkout toàn dịch vụ đạt mục tiêu, các vùng đều có mẫu mới | Baseline |
| **10:05** | Triển khai cấu hình collector và consumer tại region-c | Change marker, chưa kết luận hai lỗi có chung nguyên nhân |
| **10:07** | Metrics checkout-worker region-c ngừng cập nhật; dashboard vẫn hiển thị đồ thị xanh trước đó | Cần kiểm tra freshness và expected inventory |
| **10:09** | Rule `up=0` không firing vì target bị xóa khỏi discovery; collector không còn forwarding | Tổ hợp monitoring failure; cần absent/inventory alert |
| **10:11** | Synthetic E2E từ ngoài vào: 2/3 lần fail khi xác nhận checkout qua provider B | Có dấu hiệu tác động người dùng, cần kiểm chứng |
| **10:13** | Support báo 6 khách hàng có đơn pending, không đủ để tính tổng quy mô | Bổ sung triệu chứng ở người dùng thật |
| **10:16** | Bộ đối soát độc lập thấy 120/4.000 checkout hợp lệ quá hạn ở cohort liên quan: 3% | Xác nhận tác động nghiệp vụ bằng nguồn độc lập |
| **10:18** | IC được kích hoạt theo chính sách; giao hai owner service/observability | Bảo vệ người dùng trước, đồng thời dựng giám sát tạm |
| **10:24** | Phát hiện config collector sai endpoint; logs consumer có lỗi xác thực callback | Hai giả thuyết riêng cần xác minh |
| **10:30** | Khôi phục config collector, metrics bắt đầu xuất hiện; vẫn có pending checkout | Giám sát phục hồi nhưng dịch vụ chưa hoàn tất |
| **10:36** | Sửa callback/rollback có kiểm soát, synthetic checkout thành công | Giảm lỗi mới, vẫn phải đối soát backlog |
| **10:50** | SLI mới và canary telemetry ổn; rule test qua đến receiver độc lập | Xác nhận các nhánh quan sát chính đã hoạt động |
| **11:05** | Các giao dịch pending được xử lý/đối soát, support nhận kết quả | Xác nhận khôi phục nghiệp vụ và hậu quả tồn |

### 16.2. Phân tích điểm mù

**Điểm mù thứ nhất:** target biến mất khỏi service discovery nên query `up=0` không cho biết target đó **đáng lẽ tồn tại**. Cần inventory hoặc expected-series check.

**Điểm mù thứ hai:** dashboard giữ số liệu xanh cũ, không hiển thị trạng thái telemetry mất. Cần check timestamp và trình bày unknown rõ ràng.

**Điểm mù thứ ba:** API trả HTTP 202, nên không thể dùng tỷ lệ HTTP 5xx để xác nhận checkout hoàn tất. Cần SLI từ domain outcome, có đường đối soát đủ độc lập.

**Điểm mù thứ tư:** khi metrics phục hồi lúc 10:30, một số giao dịch vẫn pending. Không được đóng incident chỉ vì collector đã nhận mẫu.

**Điểm mù thứ năm:** một alert watchdog định kỳ có thể vẫn gửi bình thường nếu Alertmanager không hỏng, dù collector mất. Phải kiểm tra **năng lực đo từ đầu vào tới backend** và **đường notification** bằng các bài test riêng.

### 16.3. Hành động sau sự cố

Một postmortem không đổ lỗi có thể tạo các action item:

1. Quản lý inventory target theo vùng; cảnh báo khi target bị xóa khỏi discovery.
2. Bổ sung data freshness/completeness panel và trạng thái unknown, không render dữ liệu cũ như current health.
3. Tách canary telemetry qua collector, query backend và test rule.
4. Xác nhận watchdog alert router qua receiver ngoài và kênh paging dự phòng.
5. Định nghĩa SLI checkout theo kết quả cuối và đối soát nếu đường metrics chính thiếu.
6. Thêm kiểm tra thay đổi cấu hình collector/consumer trong canary với khả năng tự dừng rollout khi giám sát mất.
7. Diễn tập ca “dịch vụ lỗi + monitoring lỗi đồng thời”, có owner và thời hạn nghiệm thu.

## 17. Xác nhận hệ giám sát đã khôi phục đúng nghĩa

### 17.1. Không chỉ kiểm tra backend đã lên

Sau khắc phục, cần chứng minh:

| Lớp phục hồi | Kiểm tra cần có |
| --- | --- |
| **Data generation** | Exporter của những service/region kỳ vọng tạo mẫu **mới** |
| **Collection** | Scrape/collector thành công, target inventory đủ và không còn nhánh bị mất |
| **Transport** | Backpressure giảm, buffer/queue không tiếp tục tích tụ, số drop/reject trong giới hạn |
| **Ingest/storage** | Backend nhận mẫu mới với timestamp hợp lý, dữ liệu được truy vấn đầy đủ theo cohort |
| **Query/dashboard** | Dashboard hiển thị dữ liệu hiện hành, no-data có trạng thái đúng, không còn cache xanh giả |
| **Rule evaluation** | Rule đang enable, thực sự evaluate, error-free với dữ liệu thử thích hợp |
| **Routing/notification** | Test alert qua router đến receiver dự phòng/đích thực tế và được xác nhận nhận |
| **User journey** | Synthetic/domain outcomes/SLI của dịch vụ liên quan đã trở về mức chấp nhận |
| **Residual impact** | Backlog, DLQ, giao dịch pending hoặc dữ liệu sai được xử lý hoặc có owner theo dõi |

**Alert firing trong giao diện không đủ xác nhận notification đã tới con người**. Cần kiểm thử đường gửi phù hợp và, khi cần, kiểm tra acknowledgment ở kênh trực. Không phát page thật hàng loạt chỉ để thử; dùng test receiver/nhịp có kiểm soát.

### 17.2. Dữ liệu trong khoảng mù có thể không khôi phục được

Một sự cố observability để lại khoảng trống lịch sử. Cần phân biệt:

- **Dữ liệu đến muộn nhưng còn lưu trong buffer:** có thể ingest lại nếu backend hỗ trợ và timestamp hợp lệ.
- **Dữ liệu chưa từng phát hoặc đã bị drop:** không thể tự tạo dữ liệu đã mất từ hư không.
- **Có nguồn khác còn lưu:** logs, sự kiện nghiệp vụ, synthetic, đối soát đối tác; có thể tái dựng một phần timeline và tác động.
- **Chỉ có ước lượng:** phải ghi rõ sai số, phương pháp và phần không quan sát được.

Không điền khoảng trống bằng số 0 rồi báo SLI đạt. Nếu SLO được đo từ dữ liệu không hoàn chỉnh, báo cáo phải phân biệt **không xác định** với **đạt/không đạt**, làm theo quy tắc báo cáo đã thỏa thuận. Retrospective reconstruction từ nguồn khác cần xác minh khác biệt định nghĩa và ngăn đếm trùng.

### 17.3. Hai mốc thời gian quan trọng

Ghi riêng:

1. **Visibility restored at:** khi năng lực đo, rule và notification đã được kiểm tra lại đáng tin.
2. **Service impact ended at:** khi trải nghiệm người dùng thực sự trở lại mức chấp nhận.
3. **Residual impact cleared at:** khi backlog/giao dịch tồn/dữ liệu sai được đối soát hoàn tất, nếu khác hai mốc trên.

Không dùng một mốc duy nhất “resolved” cho cả ba nếu thực tế khác nhau.

## 18. Bài thực hành: chỉ một vùng mất giám sát trong lúc thanh toán suy giảm

### 18.1. Đề bài

Hệ thống gồm `region-a`, `region-b`, `region-c`. Mỗi vùng có các checkout worker, collector và metrics backend chung. Một đối tác thanh toán đang gặp lỗi callback ở `region-c`. Dữ liệu trong 15 phút gần nhất:

| Phép đo | region-a | region-b | region-c |
| --- | --- | --- | --- |
| Expected checkout worker targets | 4 | 4 | 4 |
| Target còn thấy trong discovery | 4 | 4 | **2** |
| `up=0` trong các target còn thấy | 0 | 0 | **0** |
| Tuổi heartbeat telemetry cuối | 30 giây | 25 giây | **18 phút** với 2 worker mất |
| SLI checkout theo metrics chính | 99,9% | 99,8% | **Không có đủ mẫu** |
| Synthetic checkout E2E | Pass 4/4 | Pass 4/4 | **Fail 3/4** |
| Đối soát domain outcomes | 1 lỗi/2.000 | 3 lỗi/2.000 | **90 lỗi/3.000** |
| Support tickets liên quan | 0 | 1 | **7**, chưa khử trùng |

Đội trực đang thấy một trang dashboard có tổng SLI 99,85%, nhưng trang này không hiện số target mong đợi và không có indicator cho region-c mất mẫu.

**Yêu cầu:**

1. Tại sao `up=0` không phát hiện lỗi trong region-c và query nào có thể giúp bổ sung?
2. Chỉ ra sự khác biệt giữa **monitoring failure** và **service impact** trong số liệu hiện có.
3. Có thể kết luận tổng SLI 99,85% phản ánh toàn hệ thống không? Vì sao?
4. Đề xuất ít nhất ba kiểm chứng độc lập để đánh giá trạng thái của region-c.
5. Phân chia trách nhiệm cho on-call dịch vụ, owner observability và Incident Commander; nêu quyết định khi có rủi ro thanh toán trùng.
6. Nêu biện pháp giảm thiểu an toàn và tiêu chí đóng incident.
7. Viết hai action item postmortem và một kịch bản diễn tập định kỳ.

### 18.2. Gợi ý lời giải

**Câu 1:** `up=0` chỉ khớp những target vẫn tồn tại trong service discovery nhưng scrape thất bại. Hai worker đã **biến mất khỏi discovery** nên không còn chuỗi để so sánh. Cần inventory expected 4 target và một rule tính số target thực; `absent_over_time` cho một target cụ thể hoặc nhóm series được kỳ vọng chỉ hữu ích khi biết chính xác selector và trường hợp **cả nhóm không có mẫu**. Không thể dùng một query absent chung để phát hiện thiếu 2/4 target nếu 2 target khác còn phát dữ liệu.

**Câu 2:** Heartbeat telemetry quá cũ và thiếu target là bằng chứng **mất khả năng quan sát**. Synthetic fail 3/4, 90/3.000 thao tác không đạt qua đối soát và ticket từ người dùng là bằng chứng **tác động checkout đang xảy ra**, cần kiểm tra tính độc lập, cutoff và chống duplicate.

**Câu 3:** Không. Nếu region-c thiếu một phần lớn dữ liệu mà không báo unknown, tổng SLI đo từ các vùng còn lại có thể xanh giả. Phải nêu rõ phần đo được, phần không đo được và nguồn độc lập đang chỉ ra vấn đề ở region-c.

**Câu 4:** Kiểm tra synthetic từ vùng/mạng ngoài, domain outcomes/ledger đã chốt, thông tin đối tác và support, logs/traces từ backend còn hoạt động, CDN/gateway request count hoặc client RUM. Nên chú ý nguồn nào chia sẻ phụ thuộc, nguồn nào thực sự độc lập.

**Câu 5:** Service on-call đánh giá checkout, pending, retry và giảm thiểu callback. Observability owner kiểm tra collector/discovery/ingest/rule/notification. IC thống nhất tác động, mức khẩn, owner và nhịp cập nhật. Nếu có nguy cơ tính phí trùng, escalate theo policy và tạm chặn retry không an toàn; không chờ đủ metric mới hành động.

**Câu 6:** Có thể rollback config hoặc điều hướng luồng theo runbook nếu kiểm tra capacity, trạng thái dữ liệu và idempotency; xử lý pending theo đối soát. Chỉ đóng khi worker inventory và telemetry đầy đủ trở lại, canary ingest–query–alert–notification qua, checkout SLI cùng synthetic ổn định và giao dịch tồn đã được xác nhận an toàn.

**Câu 7:** Action item 1: expected-target inventory và cảnh báo thiếu worker theo region, có owner và test. Action item 2: trạng thái unknown khi SLI không đủ mẫu và watchdog/telemetry canary ngoài băng. Diễn tập: đồng thời bỏ một vùng khỏi discovery và gây timeout callback trên tài khoản kiểm thử, kiểm tra khả năng nhận biết tác động mà không dựa vào dashboard chính.

## 19. Runbook mẫu: mất quan sát hoặc nghi ngờ đường cảnh báo bị hỏng

```text
TRIGGER
- Dashboard thiếu dữ liệu, dữ liệu quá cũ hoặc SLI trống
- Expected target / region / pipeline không còn xuất telemetry
- Exporter, collector, ingest, evaluation, routing hoặc notification lỗi
- Watchdog ngoài không nhận heartbeat đúng hạn
- User/partner báo lỗi dù monitoring chính đang xanh

INITIAL RESPONSE
1. Ghi thời điểm last-known-good và phạm vi dữ liệu không tin cậy.
2. Đánh dấu affected SLI = UNKNOWN; không coi no-data là 0 lỗi.
3. Kiểm chứng tác động bằng synthetic, domain outcomes, support/partner.
4. Escalate nếu có tác động dịch vụ/rủi ro cao; phân công người điều phối.
5. Xác định ranh giới hỏng: source -> scrape -> collector -> transport
   -> storage -> query -> rule -> routing -> page acknowledgment.
6. Kiểm tra target inventory, up=0, expected series absent, heartbeat.
7. Kiểm tra recent deploy, IAM, DNS, TLS, storage quota, silence.
8. Giao owner monitoring và owner impact; lưu timeline và evidence.

MITIGATION
9. Dùng đường giám sát ngoài băng, kênh page dự phòng.
10. Khôi phục collector/config/network/ingestion theo thay đổi an toàn.
11. Với sự cố người dùng: giảm thiểu chức năng bị ảnh hưởng riêng.
12. Dừng hoặc thu hẹp rollout rủi ro cao khi chưa có tín hiệu đáng tin.

RECOVERY
13. Xác minh target expected, telemetry freshness, completeness.
14. Chạy canary ingest -> query -> rule -> notification -> receipt.
15. Xác minh SLI user journey và domain outcomes theo cohort.
16. Kiểm tra queue, DLQ, pending, dữ liệu bị mất hoặc đến trễ.
17. Ghi rõ visibility restored, impact ended, residual impact cleared.

AFTERWARD
18. Rà soát alert không gửi, false green, khoảng mất dữ liệu và độ trễ.
19. Postmortem không đổ lỗi, action item có owner và điều kiện nghiệm thu.
20. Diễn tập tình huống monitoring độc lập hỏng và monitoring+service cùng hỏng.
```

## 20. Checklist sẵn sàng vận hành

- [ ] Có danh sách các dịch vụ, exporter, target, vùng và synthetic quan trọng **được kỳ vọng tồn tại**.
- [ ] Đã phân biệt alert `up=0`, thiếu series, heartbeat cũ và không có traffic hợp lệ.
- [ ] Dashboard SLI hiển thị freshness, số mẫu và trạng thái **UNKNOWN**, không giữ dữ liệu cũ như current health.
- [ ] Có metrics cho collector, backlog, drop/reject, remote write/ingestion, rule evaluation và notification.
- [ ] Có kiểm tra từ ngoài vào và domain outcome cho những hành trình người dùng thiết yếu.
- [ ] Watchdog/dead-man's switch có receiver ngoài đủ độc lập và kênh liên hệ dự phòng.
- [ ] Đã kiểm tra end-to-end **source → collector → backend → rule → router → notification**.
- [ ] Có quy tắc routing/silence/inhibit và kiểm thử lịch trực, secret, certificate, quyền truy cập.
- [ ] Monitoring chính và đường dự phòng không chia sẻ mọi failure domain quan trọng.
- [ ] Có runbook xử lý no-data, thiếu region/target, dữ liệu sai nhãn, dashboard lỗi và alert không giao.
- [ ] Có cơ chế giảm thay đổi rủi ro cao khi mất khả năng quan sát.
- [ ] Incident Command phân biệt nhóm khôi phục observability và nhóm bảo vệ dịch vụ người dùng.
- [ ] Khi monitoring phục hồi, đã đối soát **khoảng dữ liệu bị mất**, backlog và SLO chưa xác định.
- [ ] Tiêu chí đóng incident xác minh cả monitoring, user journey và hậu quả tồn, không chỉ endpoint `/health`.
- [ ] Postmortem không đổ lỗi có action item cải thiện expected inventory, canary, watchdog và diễn tập.

## 21. Ghi nhớ

**Hệ thống giám sát là một hệ thống sản xuất cần được giám sát, kiểm thử và có phương án dự phòng.** Khi dữ liệu mất, cũ, thiếu cohort hoặc đường alert bị ngắt, kết luận đúng thường là **“chưa biết”**, không phải “dịch vụ khỏe”. Hãy kiểm tra *presence, freshness, completeness* của telemetry; giám sát cả đường đánh giá rule và giao notification; sử dụng watchdog và nguồn ngoài băng có failure domain phù hợp. Khi dịch vụ cùng lúc gặp sự cố, Incident Commander cần điều phối khôi phục khả năng quan sát **song song** với giảm thiểu tác động người dùng. Chỉ xác nhận phục hồi khi có dữ liệu đo mới đáng tin, cảnh báo đã đi hết đường đến người nhận và kết quả nghiệp vụ, các giao dịch tồn cùng khoảng dữ liệu bị mất đã được xử lý hoặc quản lý minh bạch.
