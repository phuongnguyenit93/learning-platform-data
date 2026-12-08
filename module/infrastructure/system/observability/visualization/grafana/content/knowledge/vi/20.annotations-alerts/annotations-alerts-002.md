# Tạo mốc triển khai, thay đổi cấu hình và thời gian xảy ra sự cố trong Grafana

## 1. Vì sao biểu đồ metrics cần những mốc sự kiện?

Trong một ca trực, người vận hành mở dashboard Grafana và nhìn thấy tỷ lệ HTTP 5xx của `checkout` tăng từ khoảng 0,4% lên 4,3%. Time series cho biết **mức độ** và **thời điểm** tăng, nhưng không tự trả lời những câu hỏi quan trọng:

- Trước khi lỗi tăng, nhóm có **triển khai phiên bản** mới không?
- Có thay đổi **cấu hình, feature flag, quota, routing hoặc dependency** không?
- Sự cố được **phát hiện, tuyên bố, xử lý và kết thúc** lúc nào?
- Có alert nào chuyển sang trạng thái firing hoặc resolved trong khoảng đó không?
- Sau rollback, lỗi giảm do thay đổi vừa hoàn tác, hay vì nguyên nhân khác?

**Annotation (chú thích)** đặt một **mốc thời gian** hoặc **một khoảng thời gian** lên biểu đồ để đối chiếu những sự kiện vận hành với metrics, logs và traces. Một vạch đứng tại 10:05 có thể chỉ thời điểm deploy; một vùng từ 10:18 đến 10:46 có thể biểu diễn khoảng thời gian điều phối sự cố đã xác nhận.

Bài thuộc chương **Chú thích và cảnh báo** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn/trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Sau bài học, người học có thể

1. Phân biệt **annotation dạng điểm** và **annotation dạng khoảng**, biết dùng cho deploy, config change, incident, rollback và các mốc khác.
2. Thiết kế bản ghi sự kiện có **timestamp chuẩn, loại sự kiện, service/environment, nguồn xác thực, tags và liên kết bằng chứng**.
3. Tạo/hiển thị annotations thủ công hoặc từ **nguồn sự kiện** khi khả năng phiên bản/data source hỗ trợ; biết cách kiểm tra query, bộ lọc và quyền.
4. Hiểu ranh giới **dashboard annotation**, **metadata của alert rule**, **trạng thái cảnh báo**, **incident timeline** và **trạng thái dữ liệu thực**.
5. Đối chiếu deployment/configuration change với Prometheus metrics, Loki logs, Tempo traces **mà không nhầm tương quan thời gian với quan hệ nhân quả**.
6. Kiểm tra độ chính xác thời gian, timezone, sự kiện nhập trễ, đồng hồ lệch, retention, trùng lặp, bảo mật và provisioning.
7. Thực hiện bài tập từ tạo mốc đến xây timeline kiểm chứng được, đủ dùng trong postmortem.

> **Nguyên tắc quan trọng:** Annotation là **ngữ cảnh/bằng chứng về một sự kiện được ghi nhận**, không phải phép tính từ Time series và **không tự kích hoạt cảnh báo**. Mốc deploy nằm gần spike chỉ tạo **giả thuyết cần kiểm tra**, không đủ để kết luận deploy gây lỗi.

## 2. Phân biệt annotation, alert và sự kiện nguồn

Những khái niệm có thể xuất hiện gần nhau trên một dashboard nhưng không đồng nhất.

| Thành phần | Bản chất | Ví dụ | Điều **không** tự đảm bảo |
|---|---|---|---|
| **Dashboard annotation** | Dấu mốc/vùng thời gian có text/tags để người xem đối chiếu | “Deploy checkout v2.4.1 lúc 10:05” | Không tự là alert hoặc ghi vào backend metrics |
| **Sự kiện triển khai/audit** | Bản ghi do CI/CD, GitOps hoặc hệ thống cấu hình xác nhận | Deployment job thành công, thay đổi ConfigMap | Không tự xuất hiện trên Grafana nếu chưa kết nối |
| **Sự kiện incident** | Mốc theo quy trình ứng phó | Incident declared 10:18; resolved 10:46 | Không tự chứng minh dịch vụ phục hồi đúng tại mốc đóng ticket |
| **Alert rule** | Quy tắc đánh giá dữ liệu theo lịch, điều kiện và trạng thái | 5xx ratio vượt ngưỡng trong thời gian xác định | Không đồng nghĩa annotation thủ công |
| **Alert notification** | Thông điệp gửi tới contact point theo routing | Trang on-call hoặc tin nhắn sự cố | Không đảm bảo người nhận đã đọc hoặc đã xử lý |
| **Annotation metadata của alert rule** | Các trường như summary/description/runbook URL gắn với cảnh báo | “HTTP 5xx tăng trên checkout” | Không phải annotation time marker giống dashboard annotation |

**Lưu ý về thuật ngữ:** Trong **Grafana Alerting**, từ *annotations* cũng có thể chỉ **metadata dạng key/value của một alert rule**. Trong bài này, **“mốc annotation”** chủ yếu nói tới **sự kiện được hiển thị trên trục thời gian dashboard**. Tên giống nhau không có nghĩa chúng sử dụng cùng bản ghi, API hoặc vòng đời.

### 2.1. Alerting có thể xuất hiện trên trục thời gian như thế nào?

Tùy **phiên bản Grafana, data source, cấu hình annotation queries và cách lưu alert history**, một dashboard có thể hiển thị sự kiện trạng thái alert hoặc cần truy vấn từ một nguồn lưu lịch sử cảnh báo. **Không mặc định** mọi alert firing sẽ tự tạo một dashboard annotation cho mọi panel. Cần kiểm chứng trên đúng instance.

Khi điều tra, hãy phân biệt các thời điểm:

- **Metric bắt đầu xấu:** do nguồn telemetry, scrape/ingest và truy vấn xác định.
- **Alert rule chuyển firing:** phụ thuộc evaluation interval, pending period, điều kiện và dữ liệu.
- **Notification được gửi:** phụ thuộc routing, group wait, lịch và kết nối.
- **Người trực tuyên bố incident:** hành động nghiệp vụ được ghi nhận riêng.

Các mốc này có thể chênh nhau hợp lý; không được hợp nhất chúng thành “sự cố bắt đầu” nếu chưa xác định ý nghĩa.

## 3. Hai dạng mốc: sự kiện tức thời và khoảng thời gian

### 3.1. Annotation dạng điểm

Dùng khi sự kiện có **thời điểm xác định hoặc mốc đại diện hợp lý**:

- Deploy một image/version sang production.
- Áp dụng một thay đổi cấu hình đã được xác nhận.
- Bật/tắt feature flag.
- Bắt đầu rollback, khởi động lại một service hoặc chạy migration.
- Phát hiện/tuyên bố/đóng incident như những **mốc riêng**.

Trên biểu đồ tương thích, annotation thường được thấy như **một dấu/vạch đứng trên trục thời gian**, kèm tooltip text/tags khi tương tác. Không cần chỉ ghi “deploy”; cần nói rõ **service, environment, version/change ID** và nguồn dữ liệu.

### 3.2. Annotation dạng khoảng (region)

Dùng khi sự kiện có **thời điểm bắt đầu và kết thúc có nghĩa**:

- Khoảng **triển khai nhiều bước** từ lúc job bắt đầu đến khi rollout hoàn tất.
- Khoảng **maintenance window** được phê duyệt.
- Khoảng **incident active** theo mốc declared/resolved của quy trình.
- Khoảng rollback hoặc canary evaluation đã được ghi nhận.

Một region giúp người xem thấy **cả độ dài**, khác một vạch đơn. Nếu không biết thời điểm kết thúc, **không tự bịa duration**. Có thể ghi “đang diễn ra” ở nơi quản lý incident, hoặc dùng marker bắt đầu và cập nhật khi có kết quả, tùy khả năng của công cụ.

### 3.3. Phân biệt thời điểm mốc với phạm vi truy vấn

Một deploy xảy ra lúc 10:05 vẫn là **một event**. Dashboard hiển thị “Last 1h” hay “Last 24h” chỉ quyết định **có nhìn thấy event đó trong cửa sổ hay không**, không đổi timestamp event. Một incident region bắt đầu 09:50, kết thúc 10:30 có thể **cắt qua ranh giới time range** 10:00–10:15; hệ thống annotation query cần hỗ trợ lấy **những khoảng giao nhau**, không chỉ sự kiện có start nằm trong cửa sổ.

## 4. Thiết kế bản ghi sự kiện đủ tin cậy

Nếu chỉ tạo annotation text “Đã sửa”, một tuần sau khó xác định điều gì đã thực sự diễn ra. Nên chuẩn hóa một **hợp đồng sự kiện**.

| Field được khuyến nghị | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_id` | Định danh duy nhất để chống trùng và tra cứu | `deploy-checkout-20261208-042` |
| `event_type` | Loại sự kiện theo tập giá trị kiểm soát | `deployment`, `config_change`, `incident`, `rollback` |
| `occurred_at` | Thời điểm sự kiện **thực sự xảy ra**, chuẩn UTC | `2026-12-08T03:05:00Z` |
| `ended_at` | Thời điểm kết thúc nếu là vùng | `2026-12-08T03:46:00Z` |
| `recorded_at` | Khi hệ thống ghi nhận bản ghi | Có thể muộn hơn `occurred_at` |
| `environment` | Môi trường | `prod` |
| `service` / `cluster` | Phạm vi ảnh hưởng | `checkout` / `cluster-a` |
| `change_id` / `version` | Khóa nối đến release/config audit | `CHG-1234` / `v2.4.1` |
| `summary` | Tóm tắt ngắn, không kết luận quá mức | “Deploy checkout v2.4.1 hoàn tất” |
| `source` | Nguồn hệ thống tạo sự kiện | `ci_cd`, `gitops`, `incident_tool` |
| `reference_url` | Link bằng chứng/runbook/change record | URL tin cậy trong hệ thống của tổ chức |
| `tags` | Bộ lọc/nhận diện thống nhất | `deploy`, `service:checkout`, `env:prod` |
| `status` (nếu có) | Kết quả/tình trạng đã xác minh | `succeeded`, `failed`, `declared`, `resolved` |

**Không phải đây là schema bắt buộc của Grafana**: đó là mô hình **sự kiện nguồn** để bảo đảm dữ liệu đầy đủ. Một dashboard annotation có thể chỉ hỗ trợ các trường như **time/timeEnd, text, tags** cùng liên kết dashboard/panel; những field khác có thể nằm trong bảng sự kiện hoặc reference URL. Cách map phụ thuộc phiên bản và plugin.

### 4.1. Chuẩn hóa tags

Một quy ước có thể là:

```text
type:deploy
type:config
type:incident
service:checkout
environment:prod
cluster:cluster-a
change:CHG-1234
version:v2.4.1
```

Tags hỗ trợ tìm/lọc và đọc nhanh; không thay **quyền truy cập**. Nếu event `service:checkout` ở nhiều cluster mà chỉ chọn theo service, người trực có thể trộn sự kiện khác môi trường; vì vậy phạm vi tenant/environment/cluster phải được xử lý rõ trong nguồn và annotation query.

### 4.2. Thông tin nào không nên đưa vào annotation?

Hạn chế secrets, access tokens, cấu hình chứa mật khẩu, địa chỉ email cá nhân, payload log nhạy cảm hoặc dữ liệu khách hàng. Annotation thường được nhiều người xem dashboard đọc và có thể xuất hiện trong exports/API hoặc tài liệu chia sẻ. **Link tới change record có quyền kiểm soát** thường tốt hơn sao chép toàn bộ nội dung thay đổi vào text.

## 5. Kịch bản xuyên suốt: triển khai, thay cấu hình và xử lý sự cố

Giả sử dịch vụ `checkout` ở `prod` có quy trình CI/CD, nguồn audit cấu hình và on-call. Vào **ngày 08/12/2026**, tất cả giờ dưới đây là **Asia/Ho_Chi_Minh (UTC+07:00)**:

| Giờ địa phương | UTC | Sự kiện | Loại marker | Cách ghi đúng |
|---|---|---|---|---|
| **10:05** | 03:05Z | Deploy `checkout v2.4.1` hoàn tất | Điểm | “Deploy completed”, change ID và kết quả |
| **10:12** | 03:12Z | Thay config timeout của dependency payment | Điểm | “Config applied”, config version/source |
| **10:17** | 03:17Z | Metrics cho thấy 5xx ratio bắt đầu tăng | Dữ liệu đo/quan sát; có thể ghi marker phát hiện nếu cần | Không tự gọi là “deploy gây lỗi” |
| **10:18** | 03:18Z | On-call tuyên bố `INC-204` | Bắt đầu region incident | “Incident declared”, link incident |
| **10:19** | 03:19Z | Alert rule chuyển firing | Alert event (nếu có nguồn lịch sử) | Ghi đúng trạng thái alert, không thay declared |
| **10:35** | 03:35Z | Rollback cấu hình bắt đầu | Điểm/bắt đầu khoảng | “Rollback initiated” |
| **10:39** | 03:39Z | Số đo 5xx hạ xuống mức nền | Dữ liệu đo | Thêm bằng chứng query/histogram |
| **10:46** | 03:46Z | Incident được đánh dấu resolved | Kết thúc region incident | “Incident resolved” theo quy trình |

Các mốc và mã `INC-204`, `CHG-1234` là **giả định để học**, không phải sự cố thật. Trong thực tế **thứ tự có thể khác**, và các sự kiện nhập muộn cần giữ cả thời gian xảy ra lẫn thời gian ghi nhận.

### 5.1. Một timeline có thể trông như thế nào?

```mermaid
flowchart LR
    A["10:05<br/>Deploy v2.4.1"]
    B["10:12<br/>Config change"]
    C["10:17<br/>5xx spike"]
    D["10:18<br/>Incident declared"]
    E["10:35<br/>Rollback"]
    F["10:39<br/>Metrics recover"]
    G["10:46<br/>Incident resolved"]
    A --> B --> C --> D --> E --> F --> G
```

Trên biểu đồ Time series, các **vạch** đánh dấu deploy, config change, rollback; một **vùng** phủ 10:18–10:46 cho incident; đường metric thể hiện tỷ lệ lỗi qua thời gian. Sơ đồ trên chỉ thể hiện **trình tự đã ghi nhận**, không phải đồ thị nhân quả.

### 5.2. Đọc sự kiện mà không nhảy tới kết luận

Nếu 5xx tăng sau deploy 12 phút và sau config change 5 phút, ta có **ít nhất hai giả thuyết**. Để kết luận nguyên nhân phải có bằng chứng:

1. So sánh metrics giữa các version/pod và trước–sau mốc, loại trừ khác biệt lưu lượng.
2. Kiểm tra log lỗi theo `service, environment, route, dependency`.
3. Nếu có `trace_id` thật, xem Tempo trace để xác định chỗ timeout.
4. So change diff, config audit và rollout status; xác nhận thay đổi nào thực sự áp dụng trên các pod.
5. Nếu rollback giúp phục hồi, kiểm tra **các yếu tố đồng thời** (traffic, dependency, rate limit, scaling) và quan sát phục hồi có tái lập không.

**“Sau đó” không đồng nghĩa “do đó”.** Annotation giúp định hướng truy vấn và ghi nhận diễn biến, nhưng không tự là bằng chứng quan hệ nhân quả.

## 6. Chọn thời gian chuẩn: local, UTC, epoch milliseconds

### 6.1. Một thời điểm, nhiều cách biểu diễn

Ví dụ deploy **08/12/2026, 10:05 UTC+07:00** tương ứng:

```text
Giờ địa phương:  2026-12-08 10:05:00 Asia/Ho_Chi_Minh
ISO 8601 UTC:    2026-12-08T03:05:00Z
UTC offset ISO:  2026-12-08T10:05:00+07:00
```

Ba biểu diễn là **cùng một thời điểm**. Grafana có thể hiển thị trục theo browser timezone, UTC hoặc timezone được dashboard cấu hình; **nhãn giờ nhìn thấy khác không nhất thiết là sự kiện khác**.

Một số annotation API sử dụng timestamp **epoch milliseconds**. Để chuyển đổi, dùng cơ chế thời gian có timezone rõ, không ghép chuỗi “10:05” rồi xem như UTC.

```javascript
// Minh họa cách chuyển một mốc ISO UTC thành Unix epoch milliseconds.
const deployedAtMs = Date.parse("2026-12-08T03:05:00Z");
const incidentStartMs = Date.parse("2026-12-08T03:18:00Z");
const incidentEndMs = Date.parse("2026-12-08T03:46:00Z");
// Dùng kết quả số trong API/schema thực tế được Grafana hỗ trợ.
```

**Không nhầm giây với mili giây**: 1 giây = 1000 milliseconds. Nếu cung cấp epoch seconds cho API mong epoch milliseconds, marker có thể xuất hiện quanh năm 1970 hoặc ngoài time range hiện tại.

### 6.2. Bốn kiểu thời gian cần phân biệt

| Kiểu thời gian | Ý nghĩa | Ví dụ lỗi khi nhầm |
|---|---|---|
| **Event occurred_at** | Mốc thực sự của deploy/đổi config | Job hoàn tất 10:05 |
| **Recorded/ingested_at** | Hệ thống nhận event vào lúc nào | Audit log đến 10:08 |
| **Metric sample/event timestamp** | Thời điểm mà telemetry đại diện | Mẫu Prometheus scrape 10:17:30 |
| **Alert evaluated/notified_at** | Khi rule đánh giá hoặc thông báo được gửi | Alert firing 10:19 |

Nếu đồng hồ máy CI/CD lệch 4 phút, marker có thể không khớp spike dù thật sự là cùng một chuỗi sự kiện. Hãy kiểm tra đồng bộ thời gian, timezone và nguồn timestamp; không tự kéo marker tới spike cho “đẹp mắt”.

### 6.3. Incident region và truy vấn giao với cửa sổ

Một incident 10:18–10:46 phải hiện ngay cả khi dashboard chọn **10:30–10:40**. Nếu nguồn annotation chỉ lọc `start_time BETWEEN from AND to` thì sẽ **bỏ sót** incident đã bắt đầu trước from. Nguyên tắc lọc đúng khoảng giao nhau:

\[
\text{event.start}\le \text{view.end}
\quad\land\quad
\text{event.end}\ge \text{view.start}
\]

Điểm tức thời có thể xem như `end = start`. Với event chưa có end, phải xác định chính sách rõ: event vẫn active hay chỉ chưa có dữ liệu cập nhật.

## 7. Chọn cách tạo annotations: thủ công, truy vấn hoặc tự động hóa

| Cách tạo | Ưu điểm | Rủi ro/giới hạn | Tình huống |
|---|---|---|---|
| **Thủ công trong Grafana** | Nhanh, ghi nhận nhận xét của on-call | Dễ thiếu event, gõ sai giờ, khó thống nhất | Đánh dấu quyết định/nhận định trong điều tra |
| **Annotation query từ data source** | Tận dụng bản ghi event/audit nguồn có thẩm quyền | Cần query/schema/permissions phù hợp | Deploy, config change, incident feed |
| **Grafana HTTP API hoặc tích hợp** | CI/CD/incident tool có thể đẩy mốc tự động | Cần xác thực, kiểm soát quyền, tránh duplicate | Mốc deploy hoàn tất, incident start/end |
| **Alert state/event từ nguồn alerting** | Giữ mốc rule firing/resolved chính xác hơn ghi tay | Cách hiển thị khác theo version/config | Đối chiếu detection vs incident |

Các lựa chọn trên không phải luôn có ở mọi instance. **Kiểm tra khả năng của Grafana, loại dashboard, data source và phiên bản API** trước khi triển khai. Tên menu, dạng request và cơ chế hiển thị có thể thay đổi; một ví dụ schema không nên được import nguyên xi nếu chưa xác minh.

### 7.1. Sự kiện nào nên nhập thủ công?

Thích hợp với thông tin mang tính **quyết định của người trực**:

- “10:18 – Incident declared – INC-204”.
- “10:28 – Chuyển traffic sang dự phòng theo quyết định của incident commander”.
- “10:46 – Incident resolved; theo dõi thêm 30 phút”.

Thông tin **deploy/version/config hash** nên lấy từ CI/CD/audit nếu nguồn có sẵn, vì ghi tay “vừa deploy” dễ sai thời gian, thiếu bản build hoặc trùng sự kiện.

### 7.2. Khi nào cần automation?

Nếu mỗi ngày có hàng chục deploy, nhập tay không bền vững. Một pipeline lý tưởng:

```mermaid
flowchart TD
    C[CI/CD và GitOps<br/>sự kiện deploy/config]
    I[Incident tool<br/>declared/resolved]
    A[Alert state history<br/>firing/resolved]
    N[Chuẩn hóa event<br/>UTC, ID, type, tags, URL]
    D{Cách cung cấp<br/>annotations được hỗ trợ?}
    Q[Annotation query<br/>từ event store]
    P[Grafana API/integration<br/>đẩy annotation]
    G[Grafana dashboard<br/>Time series + event markers]
    C --> N
    I --> N
    A --> N
    N --> D
    D -->|Query data source| Q --> G
    D -->|API / tích hợp| P --> G
```

Sơ đồ là **kiến trúc tham khảo**. Đường đưa vào Grafana phải phù hợp **API, quyền, retention và schema** của hệ thống thật. Bản ghi nguồn cần độc lập đủ để kiểm toán và phục hồi nếu Grafana được migrate.

## 8. Tạo annotation thủ công trên dashboard

### 8.1. Quy trình chung

1. Mở dashboard có **Time series** với khoảng thời gian bao quanh event.
2. Kiểm tra **timezone của dashboard** và xác định timestamp chính xác từ nguồn (không chỉ nhìn vị trí con trỏ).
3. Tìm chức năng **Add annotation** hoặc thao tác tạo annotation trên graph/dashboard **nếu phiên bản và quyền hiện tại hỗ trợ**.
4. Chọn mốc **point** cho một event hoặc vùng **time range** khi giao diện hỗ trợ region.
5. Nhập text theo mẫu: **loại sự kiện – service/env – version/change ID – kết quả đã xác nhận**.
6. Gán tags thống nhất, ví dụ `type:deploy`, `service:checkout`, `environment:prod`.
7. Lưu và kiểm tra marker/tooltip trên biểu đồ; thử đổi time range để xác nhận timestamp không dịch sai.
8. Reload dashboard và thử bằng quyền người xem; kiểm tra ai được phép tạo/sửa/xóa annotation.

**Không quy định cố định phím tắt hoặc vị trí menu**: cách tạo annotation có thể khác theo bản Grafana và visualization. Nếu UI không hỗ trợ tạo region trực tiếp, có thể dùng sự kiện start/end theo quy trình hoặc một nguồn query được hỗ trợ thay vì tự sửa JSON tùy tiện.

### 8.2. Cách viết text để không gây hiểu lầm

**Nên viết:**

> Deploy completed: `checkout v2.4.1`, `prod`, `CHG-1234`; CI/CD báo thành công lúc 10:05 (UTC+07). Nguồn: change record được phê duyệt.

**Không nên viết:**

> “10:05 – Đã deploy gây lỗi 5xx” khi chưa có điều tra nguyên nhân.

Một text tốt mô tả **sự kiện đã xác nhận**, còn giả thuyết có thể đặt ở ticket/postmortem kèm trạng thái **đang kiểm tra**. Nếu cần ghi nhận “nghi do config”, hãy viết “Giả thuyết: config timeout; chưa xác nhận” thay vì biến giả thuyết thành fact marker.

### 8.3. Region incident có ý nghĩa nghiệp vụ

Vùng 10:18–10:46 có thể biểu diễn **khoảng incident được điều phối**. Nó không tự là khoảng lỗi metrics, bởi lỗi có thể bắt đầu từ 10:17 và phục hồi lúc 10:39. Đặt tên **“INC-204: declared → resolved”**, không “Tất cả requests bị lỗi trong 28 phút” nếu thực tế chỉ là khoảng quản lý sự cố.

## 9. Annotation query từ nguồn sự kiện

Nếu deploy/config/incident đã được lưu trong một hệ thống có timestamp, Grafana có thể hiển thị chúng qua **annotation query** ở những data source/plugin có hỗ trợ.

### 9.1. Sơ đồ ánh xạ

Nguồn sự kiện giả định có:

```text
event_id | occurred_at | ended_at | event_type | service |
environment | summary | version | change_id | reference_url
```

Tùy khả năng plugin, một annotation query có thể cần cấu hình field **time**, **timeEnd**, **title/text**, **tags**, **scope**. Không có một **schema SQL universal** cho mọi plugin hoặc version. Query bên dưới thể hiện **lọc đúng khoảng giao nhau**, không phải lời hứa rằng copy query vào bất cứ annotation editor nào cũng chạy.

### 9.2. Ví dụ PostgreSQL minh họa về logic event range

Giả sử bảng `observability_change_events` dùng `TIMESTAMPTZ` cho `occurred_at` và `ended_at`:

```sql
SELECT
  event_id,
  occurred_at AS event_start,
  ended_at AS event_end,
  event_type,
  service,
  environment,
  summary,
  change_id,
  reference_url
FROM observability_change_events
WHERE occurred_at <= $__timeTo()
  AND COALESCE(ended_at, occurred_at) >= $__timeFrom()
  AND environment = 'prod'
  AND service = 'checkout'
ORDER BY occurred_at;
```

Trong **plugin PostgreSQL của Grafana hỗ trợ các time macros này**, `$__timeFrom()` và `$__timeTo()` được thay bằng ranh giới thời gian. Cấu trúc bảng/field là **giả định học tập**. Phải kiểm chứng **mapping annotation fields và query mode** trong plugin/version thật; nếu chỉ hỗ trợ mốc điểm, có thể cần biểu diễn incident thành hai event start/end hoặc chọn cơ chế khác.

### 9.3. Lọc sai làm mất sự kiện

Điều kiện:

```sql
WHERE occurred_at BETWEEN $__timeFrom() AND $__timeTo()
```

có thể dùng với **point events**, nhưng **không đủ** khi cần hiển thị incident kéo dài bắt đầu trước cửa sổ và còn giao với khoảng xem. Nếu một region không hiện tại 10:30 vì bắt đầu từ 10:18, hãy kiểm tra **logic overlap**, không kết luận incident đã bị xóa.

### 9.4. Cách lấy sự kiện từ Loki/nguồn log

Một pipeline CI/CD có thể ghi structured logs cho `event_type=deploy`. Nếu Loki/Grafana plugin hỗ trợ dùng log result làm annotation query hoặc cơ chế correlation phù hợp, có thể tra các events như:

```logql
{job="deployment-events", environment="prod"} |= "checkout"
```

Đây là **LogQL đọc dòng log**, không phải cam kết mọi kết quả logs tự trở thành annotation. Cần cấu hình/ánh xạ time/text/tags theo chức năng data source đang có; ưu tiên **structured fields** như `service`, `event_type` và version thay vì tìm chuỗi con có thể trùng.

Nếu sự kiện CI/CD không xuất vào Loki hoặc plugin không hỗ trợ annotation query theo kiểu đó, dùng event store/API đã kiểm chứng. **Không nên tạo một annotation chỉ dựa vào một dòng log không rõ nguồn gốc**.

## 10. Đẩy annotation từ CI/CD hoặc incident tool qua API

Một số phiên bản Grafana cung cấp **Annotations HTTP API** để tạo, truy vấn hoặc quản lý annotations. Khi dùng automation, phải xác minh **endpoint, request schema, permissions, service account token và behavior thực tế** của phiên bản/instance.

### 10.1. Ví dụ body JSON cho một mốc deploy

Ví dụ dưới đây minh họa **các trường thường gặp** của API tạo annotation; các giá trị UID/version là giả định:

```json
{
  "dashboardUID": "checkout-ops-demo",
  "time": 1796699100000,
  "tags": [
    "type:deploy",
    "service:checkout",
    "environment:prod",
    "change:CHG-1234"
  ],
  "text": "Deploy completed: checkout v2.4.1; change CHG-1234."
}
```

Ở đây `time` là **epoch milliseconds UTC** của **03:05Z, 08/12/2026**. Một ví dụ endpoint thường thấy là `POST /api/annotations`; hãy dùng **tài liệu chính thức của bản Grafana đang triển khai** để xác định trường bắt buộc và quyền. Không gửi request tới production chỉ để thử một body minh họa.

### 10.2. Ví dụ body JSON cho incident region

```json
{
  "dashboardUID": "checkout-ops-demo",
  "time": 1796699880000,
  "timeEnd": 1796701560000,
  "tags": [
    "type:incident",
    "service:checkout",
    "environment:prod",
    "incident:INC-204"
  ],
  "text": "INC-204: declared 10:18; resolved 10:46 (UTC+07)."
}
```

Trường `timeEnd` dùng để mô tả mốc kết thúc **nếu endpoint và chức năng region của bản đó hỗ trợ**. Nếu API/renderer không biểu diễn vùng như mong muốn, có thể cần **event store annotation query** hoặc hai point markers theo contract được hỗ trợ.

### 10.3. Một quy trình tích hợp đúng phải xử lý idempotency

CI/CD có thể retry webhook sau timeout: một deploy sẽ tạo **hai hoặc ba annotations giống nhau** nếu integration chỉ gửi POST mỗi lần retry. Vì vậy:

1. Sử dụng **event ID ổn định** của deployment/config/incident.
2. Ghi nhận mapping event ID ↔ annotation ID ở nơi kiểm soát được, hoặc dùng một cơ chế upsert/query idempotent nếu được API hỗ trợ.
3. Xác nhận event source, environment, dashboard UID/organization trước khi ghi.
4. Chỉ gửi khi đã đạt đúng mốc nghiệp vụ: **job started**, **rollout completed**, **rollback initiated** là ba điều khác nhau.
5. Retry có giới hạn, log lỗi không chứa token, theo dõi tỷ lệ gửi thất bại.
6. Kiểm tra event đến muộn có được đặt ở **occurred_at** cũ chứ không phải thời gian POST hiện tại.

Không nên dùng một biến ngẫu nhiên `request_id` mới mỗi lần retry như khóa chống trùng; cần giữ ID của **cùng sự kiện nghiệp vụ**.

### 10.4. API không thay hệ thống kiểm toán

Việc đẩy marker sang Grafana không có nghĩa các bản ghi audit nguồn, deployment logs hay incident record đã được lưu dài hạn. **Nguồn có thẩm quyền** vẫn cần được duy trì; Grafana đóng vai trò hiển thị và điều tra. Khi chuyển instance, backup/import/provision annotations có thể cần quy trình riêng theo storage/phiên bản, **không mặc nhiên đi kèm dashboard JSON**.

## 11. Chọn dashboard, panel và phạm vi marker

### 11.1. Marker ở dashboard hay chỉ một panel?

Một deploy của checkout có thể liên quan **nhiều panel**: 5xx, p95 latency, throughput, pod restarts. Nếu annotation được gắn quá hẹp vào một panel, người trực có thể không thấy nó khi chuyển sang biểu đồ khác.

Ngược lại, deployment của một service ở staging không nên xuất hiện trên **mọi dashboard production** chỉ vì cùng tên `checkout`.

Chọn phạm vi dựa trên:

- **Service/namespace/environment** đúng;
- Dashboard UID và panel ID nếu cơ chế annotation hỗ trợ;
- Query tags và thời gian;
- Tổ chức/tenant/permissions;
- Khả năng visibility của annotation trong visualization cụ thể.

### 11.2. Một event có thể ảnh hưởng nhiều dịch vụ

Ví dụ nâng cấp shared ingress hoặc thay config service mesh là **sự kiện hạ tầng**; một marker chỉ gắn `service:checkout` có thể che mất ảnh hưởng tới `payment` và `catalog`. Khi event có phạm vi hệ thống, nên dùng **`scope:cluster` hoặc `component:ingress`** và có quy tắc liên kết các service liên quan, không tự nhân bản event thành nhiều “deploy service” sai bản chất.

### 11.3. Bộ lọc annotation query

Ví dụ dashboard có biến `environment` và `service`. Nếu annotation query được plugin hỗ trợ nội suy variables, cần đảm bảo:

- Value thực `checkout` khác text hiển thị “Checkout API”.
- Multi-value không bị truyền thành **một chuỗi literal** trong query.
- `Include All` không vô tình kéo sự kiện của tenant khác.
- Bộ lọc tags/labels không bị sai regex hoặc SQL escaping.
- Nếu cho phép nhiều environments trong cùng dashboard, annotation có nhãn phạm vi rõ.

**Variables và tags không phải phân quyền.** Backend/source phải tự chặn truy cập trái phép kể cả khi URL có `var-environment=prod`.

## 12. Đọc annotation trên biểu đồ Time series

### 12.1. Luôn phân biệt đường đo với dấu mốc

Một Time series của 5xx ratio có thể có:

- **Đường số:** giá trị raw của query (ví dụ `0.043`) được format thành **4,3%**;
- **Annotation vạch:** thời điểm deploy/config/rollback;
- **Annotation region:** khoảng declared→resolved;
- **Alert/event marker:** nếu cấu hình và phiên bản hỗ trợ;
- **Tooltip:** mô tả, tags và link tới change/incident.

Annotation **không tạo điểm dữ liệu** trong Prometheus, không điền một khoảng `No data` và không làm tự thay đổi thresholds. Nếu dashboard có region màu nổi bật, không nên diễn giải rằng toàn bộ vùng là lỗi 5xx liên tục; region có thể chỉ là **thời gian quy trình ứng phó**.

### 12.2. Khi marker không nằm đúng trên biểu đồ

1. Đối chiếu **timestamp gốc ở UTC** với time axis và timezone Grafana.
2. Kiểm tra API/plugin mong epoch **milliseconds** hay đơn vị khác.
3. Xem dashboard **From/To** có bao phủ marker không.
4. Kiểm tra annotation query và bộ lọc `service/environment/tags`.
5. Xác minh marker được gắn đúng dashboard UID/panel/scope.
6. Kiểm tra quyền xem annotation và nguồn dữ liệu.
7. Reload/refresh theo cơ chế có sẵn; lưu ý caching hoặc event ingestion delay.
8. Nếu là region, kiểm tra truy vấn có lấy **khoảng giao nhau** không.

**Không sửa timestamp chỉ để marker trùng đỉnh 5xx.** Nếu nguồn thời gian sai, hãy khắc phục đồng hồ/đường ghi sự kiện và lưu lại sai số đã xác nhận.

### 12.3. Nếu có nhiều marker gần nhau

Deploy, config change, alert firing và incident declared có thể chồng trên một phút. Nên:

- Sử dụng **tags/type** thống nhất và tooltip cụ thể;
- Chỉ giữ **các sự kiện quan trọng** ở màn hình tổng quan, còn chi tiết có view riêng;
- Giới hạn khối lượng query/number of events khi thời gian rộng;
- Có cách click/truy cập từng event thay vì dựa vào màu khó phân biệt;
- Không phụ thuộc **màu** làm tín hiệu duy nhất cho người dùng khiếm thị màu;
- Kiểm tra giao diện thực trên màn hình nhỏ/kiosk nếu dùng trong ca trực.

## 13. Đối chiếu annotation với Prometheus metrics

Giả sử Prometheus có counter `http_requests_total{service,environment,status}`. Trước tiên xác minh metric/labels trong Explore.

### 13.1. HTTP 5xx ratio theo thời gian

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Kết quả là **tỷ số 0–1** khi cùng population và mẫu số hợp lệ. Nếu raw là `0.043`, Grafana Unit **Percent (0.0–1.0)** hiển thị **4,3%**. Annotation deploy 10:05 không thay công thức này; nó chỉ cung cấp ngữ cảnh để so trước và sau mốc.

### 13.2. So với throughput và các nhãn version

Một spike 5xx ratio trên traffic rất thấp có thể không phản ánh cùng mức ảnh hưởng như spike trên traffic cao. Nên xem song song:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Nếu metric có label phiên bản/rollout đã instrument đúng, có thể tách theo version để xem canary hay old pods bị ảnh hưởng. **Không giả định** mọi metric đều có `version`: phải kiểm tra schema, tránh cardinality quá cao và trộn traffic giữa các quần thể khác nhau.

### 13.3. Cửa sổ rate làm spike trông lệch marker

`rate(counter[5m])` tạo giá trị dựa trên cửa sổ gồm **nhiều mẫu trước thời điểm đánh giá**, vì thế một thay đổi xảy ra lúc 10:12 có thể ảnh hưởng một chuỗi rate được vẽ mượt/chậm hơn. Ngoài ra còn có:

- Scrape interval, query step, downsampling;
- Độ trễ metrics ingest;
- Timezone/clock skew;
- Cách biểu đồ nối điểm và hiển thị tooltips.

Đừng ép marker dịch tới thời điểm đường cắt threshold nếu hai nguồn có semantics thời gian khác nhau.

## 14. Đối chiếu annotation với Loki logs và Tempo traces

### 14.1. Loki: tìm log sau một thay đổi

Giả sử Loki có stream labels `service` và `environment`:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Khoanh khoảng **10:05–10:46** và xem log events trước/sau mốc config change 10:12. Để đếm tốc độ log timeout:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Đầu ra là **log lines/second**, không phải HTTP requests/second. Một request có thể tạo nhiều dòng log; không được dùng cùng Unit/threshholds như HTTP 5xx ratio mà thiếu phép tính đúng.

Để tìm deployment event trong Loki, cần xác nhận event log có **timestamp và fields** đúng; dòng log ứng dụng “deploying” không nhất thiết chứng minh **deploy completed**. Nên lấy mốc hoàn tất từ CI/CD/GitOps audit.

### 14.2. Tempo: kiểm tra dependency và từng request

Một TraceQL minh họa tìm trace của checkout:

```traceql
{ resource.service.name = "checkout" }
```

Một log có `trace_id` hợp lệ có thể link sang Tempo Trace view nếu cấu hình Loki derived fields/Tempo và quyền cho phép. Cần nhớ:

- Trace ID là **định danh một trace**, khác annotation event ID.
- Một trace chậm là **bằng chứng của một request cụ thể**, không tự đại diện p95 toàn service.
- Traces có thể thiếu do sampling, retention, ingest delay hoặc lỗi propagation.
- Config change annotation chỉ hỗ trợ **đặt giả thuyết**: phải tìm span/dependency liên quan và đối chiếu với các request khác.

### 14.3. Một lộ trình điều tra gắn với mốc

```mermaid
flowchart TD
    A[Annotation: config change 10:12]
    B[Prometheus: 5xx ratio<br/>và requests/s 10:00-10:50]
    C{Có thay đổi phù hợp<br/>sau mốc?}
    D[So labels version/route/pod<br/>và dependency metrics]
    E[Loki: timeout/error logs<br/>cùng service/env/range]
    F[Tempo: trace_id thật<br/>và dependency spans]
    G[Change diff và rollback result<br/>+ giả thuyết đối chứng]
    H[Viết kết luận có bằng chứng<br/>hoặc ghi chưa xác định]
    A --> B --> C
    C -->|Có hoặc nghi vấn| D --> E --> F --> G --> H
    C -->|Không rõ| G --> H
```

Khi đường đo đã phục hồi trước khi incident resolved, không nên sửa annotation region để vùng incident khớp đường 5xx. Có thể ghi thêm **“metrics recovered 10:39”** như một marker sự kiện quan sát được, trong khi incident vẫn active để theo dõi hậu quả và xác minh phục hồi.

## 15. Alerting: từ detection đến incident và annotation

### 15.1. Các mốc alert có ngữ nghĩa riêng

Ví dụ một rule có điều kiện `5xx ratio > 3%` với pending period 2 phút (chỉ là ví dụ, không phải cấu hình mặc định):

1. Metric vượt threshold trong khoảng có dữ liệu.
2. Rule **đánh giá** theo evaluation interval.
3. Rule có thể chuyển qua trạng thái pending rồi firing khi điều kiện duy trì theo quy tắc.
4. Notification được gửi theo chính sách contact point, mute/silence, grouping và timing.
5. Người trực xác nhận và tuyên bố incident khi cần.
6. Rule resolved khi điều kiện không còn đúng theo cơ chế đánh giá; incident có thể còn mở.

Các thời điểm có thể khác nhau. Một marker **alert firing** được lấy từ trạng thái rule, không nên đổi tên thành **incident start**; tương tự một marker **alert resolved** không tự tương đương **incident resolved**.

### 15.2. Annotation text không gửi thông báo

Ghi “P1 5xx alert” dưới dạng dashboard annotation **không tạo rule**, không định kỳ đánh giá query, không routing tới người trực và không bảo đảm on-call nhận được tin.

Ngược lại, một alert rule có trường annotation `summary`, `description` hoặc `runbook_url` có thể giúp thông điệp rõ ràng, nhưng những trường đó **không tự là marker triển khai/config**. Muốn hiển thị alert state trên dashboard, phải cấu hình cách truy vấn/hiển thị được phiên bản hỗ trợ.

### 15.3. Không dùng màu panel làm lịch sử alert

Threshold ở Stat chỉ đổi cách biểu diễn màu khi giá trị vượt ngưỡng. Nó không chứng minh alert firing đã diễn ra, càng không chứng minh notification được gửi. Khi postmortem, cần đối chiếu **alert state history, notification logs, rule definition/evaluation timing** và incident timeline.

## 16. Tự động hóa tạo mốc deploy/config với nguồn xác thực

### 16.1. CI/CD: chọn mốc “bắt đầu” hay “hoàn tất”

Một pipeline có thể có các pha:

```text
10:02 Pipeline started
10:05 Image deployed / rollout completed
10:07 Readiness checks passed
10:12 Config change applied
```

Nếu annotation chỉ ghi **“deploy at 10:02”**, người trực có thể lầm tưởng toàn bộ traffic chuyển sang image mới lúc pipeline bắt đầu. Quy ước nên ghi chính xác:

- **deploy-start** khi bắt đầu rollout;
- **deploy-complete** khi deployment system xác nhận hoàn tất;
- **readiness-verified** khi điều kiện kiểm tra sức khỏe đạt;
- **rollback-start/rollback-complete** như những event riêng.

Không cần hiện tất cả ở overview nếu quá nhiễu; có thể chỉ hiện **completion** hoặc region rollout ở dashboard chi tiết.

### 16.2. Config change không chỉ là một commit

Một commit Git thay đổi timeout lúc 10:10 không chứng minh config đã **áp lên running pods** lúc 10:10. Cần phân biệt:

- `commit_created`: thay đổi trong source control;
- `change_approved`: được duyệt;
- `config_applied`: hệ thống triển khai xác nhận áp dụng;
- `process_reloaded`: ứng dụng đã tải lại config nếu cần;
- `effective_version`: giá trị thực đã có hiệu lực.

Marker để đối chiếu hành vi runtime nên dùng **mốc hiệu lực** được hệ thống xác thực, hoặc nói rõ giới hạn nếu chỉ có commit time. Tags/reference nên liên kết tới diff/manifest/version.

### 16.3. Incident tool là nguồn cho incident interval

Nếu incident tool lưu `declared_at` và `resolved_at`, đó thường là nguồn phù hợp để tạo incident region. Nếu người trực đổi trạng thái ticket vài phút sau khi sự cố thực tế phục hồi, giữ đúng cả **event thời gian nghiệp vụ** và **metrics recovery** trong timeline, không ghi đè một trong hai.

### 16.4. Điều chỉnh/sửa một mốc bị sai

Khi một event được nhập sai:

1. Xác minh nguồn có thẩm quyền và timestamp chính xác.
2. Sửa annotation hoặc bản ghi nguồn theo workflow/phân quyền.
3. Giữ dấu vết chỉnh sửa/audit nếu hệ thống hỗ trợ.
4. Tránh để **hai annotations cùng event ID** với hai giờ khác nhau mà không ghi rõ một bản bị superseded.
5. Kiểm tra các báo cáo hoặc incident links đã trỏ tới mốc cũ.

## 17. Vận hành dashboard: filters, phạm vi và độ nhiễu

### 17.1. Dashboard tổng quan và dashboard chi tiết nên hiện gì?

| Màn hình | Marker ưu tiên | Lý do |
|---|---|---|
| **Overview toàn hệ thống** | Incident nghiêm trọng, deploy/config thay đổi phạm vi lớn | Không lấp biểu đồ bằng deploy của hàng trăm pod |
| **Service Details** | Deploy/version, config change, rollback, incidents thuộc service/env | Gắn thay đổi cụ thể với SLI của service |
| **Infrastructure Details** | Network, cluster, mesh, node config/maintenance | Đặt mốc có phạm vi infra đúng |
| **Postmortem/incident review** | Tất cả mốc xác nhận, alert states, quyết định, rollback và phục hồi | Tái hiện trình tự rõ ràng |

### 17.2. Sự kiện nguồn và biến dashboard

Dashboard có `service=checkout` và `environment=prod`. Nếu người xem đổi sang `catalog`:

- Annotation query cần lọc đúng nguồn/labels;
- Các point annotations được tạo thủ công có thể có phạm vi cố định theo dashboard/panel, **không nhất thiết tự lọc theo service variable**;
- Không gọi annotation `checkout deploy` là `catalog deploy` chỉ vì dropdown đổi;
- Nếu dashboard cho Multi-value, cần định nghĩa hiện marker cho một, nhiều hay tất cả service;
- Giới hạn số event ở cửa sổ rộng, nhưng không loại các mốc incident quan trọng không có giải thích.

Đây là lý do **bản ghi event có service/environment/cluster** giúp một hệ thống annotations đáng tin hơn text tự do.

### 17.3. Quy tắc hiển thị không thay dữ liệu nguồn

Tắt/ẩn annotation query, lọc tags hoặc chuyển time range **không xóa** deploy/incident trong nguồn audit. Ngược lại, xóa một annotation Grafana bằng API/UI cũng không có nghĩa rollback hoặc incident bị xóa khỏi hệ thống có thẩm quyền.

## 18. Quyền truy cập, bảo mật và retention

### 18.1. Viewer, editor, service account

Người xem dashboard có thể chỉ cần **đọc annotations**; người tạo/sửa/xóa cần quyền phù hợp với tổ chức/Grafana version. Automation dùng service account/token theo **nguyên tắc ít quyền nhất**. Không dùng token admin chung chỉ để chèn mốc CI/CD.

Nếu annotation query đọc event store, quyền truy vấn chính **data source** cũng phải hạn chế theo môi trường/tenant. Tags `env:prod` hoặc `service:checkout` không ngăn người được phép sửa query đọc một tenant khác.

### 18.2. Nội dung mốc có thể nhạy cảm

Không đưa:

- Token/secret/config đầy đủ;
- Số đơn hàng, PII hoặc nội dung log khách hàng;
- Chi tiết khai thác lỗ hổng chưa được phép công bố;
- URL chứa credentials trong query string;
- Bản ghi thay đổi của tenant khác vào dashboard chia sẻ.

Thay vào đó, ghi **change ID/ticket ID** và link tới hệ thống có RBAC, với title/tags tối thiểu cần thiết. Khi nhấp link, hệ thống đích vẫn phải thực thi quyền độc lập.

### 18.3. Lưu trữ và kiểm toán

Retention của **annotation trong Grafana**, **audit records**, **Prometheus metrics**, **Loki logs**, **Tempo traces** có thể khác nhau. Một dashboard hôm nay thấy deploy marker không bảo đảm sáu tháng sau vẫn còn metric hoặc trace để điều tra. Khi lập postmortem, nên lưu:

- Khoảng absolute From/To và timezone;
- Change IDs, incident IDs, versions và nguồn event;
- Snapshot/số liệu hoặc query có thể tái hiện theo chính sách;
- Bằng chứng từ logs/traces còn trong retention;
- Sự thật đã xác minh và phần giả thuyết chưa đủ chứng cứ.

**Không coi annotation là bản sao lưu sự cố.** Phải tuân thủ quy trình lưu trữ/bảo toàn bằng chứng của tổ chức.

## 19. Provisioning, dashboard-as-code và kiểm thử phiên bản

### 19.1. Ba lớp cấu hình cần review

1. **Dashboard/panel:** time range, variables, visualization, cấu hình các annotation queries được dashboard hỗ trợ.
2. **Nguồn sự kiện/automation:** CI/CD, config audit, incident tool, API token, event schema, mapping và retry.
3. **Quyền/retention:** ai được tạo/sửa/xóa, data source tenant, lịch sử sự kiện, backup và lưu trữ.

Một dashboard JSON được provision có thể **mang cấu hình truy vấn annotations**, nhưng **không có gì bảo đảm mọi bản ghi annotation được tạo thủ công/API đều nằm trong JSON đó**. Tùy loại lưu trữ/phiên bản, cần kế hoạch backup/migrate riêng cho dữ liệu annotations.

### 19.2. Kiểm tra compatibility theo môi trường

| Thành phần | Cần xác minh |
|---|---|
| Grafana version | Có hỗ trợ UI manual annotation/region và endpoint cần dùng không |
| Dashboard schema | Annotation query config có export/import được không |
| Plugin/data source | SQL/Loki/Prometheus annotation query mode và field mapping được hỗ trợ không |
| API | Endpoint/body/status/auth có tương thích không |
| Alert state events | Có lịch sử trạng thái và cơ chế overlay theo version không |
| Provisioning | Có ghi đè thao tác UI hoặc làm mất annotation query không |
| UID/panel ID | Marker có gắn sai dashboard sau khi clone/import không |
| Permissions | Người trực/viewer và automation chỉ thấy/tạo đúng scope |

**Không thêm khóa JSON tự chế** để “bật” một chức năng chưa được schema hỗ trợ. Hãy cấu hình trên một dashboard thử nghiệm, export cấu hình từ **chính instance đích**, kiểm tra rồi mới provision vào production.

### 19.3. Tránh phụ thuộc duy nhất vào hệ thống annotation

Ngay cả khi dashboard annotations được tự động hóa, quy trình deploy/incident vẫn cần **hệ thống nguồn độc lập**. Nếu Grafana mất kết nối hoặc data source annotation lỗi, pipeline triển khai và incident record vẫn phải ghi nhận được thời gian/định danh để có thể nhập lại khi phục hồi.

## 20. Troubleshooting: vì sao mốc không hiển thị hoặc gây hiểu sai?

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm chứng |
|---|---|---|
| Deploy xảy ra nhưng không thấy vạch | Annotation chưa được tạo, query không bật, scope sai | Đối chiếu CI/CD event, annotation query/API, dashboard UID |
| Vạch xuất hiện lệch 7 giờ | Chuyển local time sang UTC sai | So `2026-12-08T03:05:00Z` với 10:05 +07 |
| Vạch ở năm 1970 | Epoch seconds bị dùng thay milliseconds | Kiểm tra đơn vị API và timestamp |
| Marker hiển thị ở staging thay vì prod | Tags/scope/annotation query không lọc env | Kiểm tra event source và selector |
| Incident 10:18–10:46 không hiện trong view 10:30–10:40 | Query chỉ lọc start nằm trong window | Sửa logic **interval overlaps** nếu nguồn/plugin hỗ trợ |
| Có ba deploy markers giống nhau | CI/CD retry tạo bản ghi trùng | Kiểm tra event ID, idempotency, API responses |
| Tooltip ghi “deploy completed” nhưng rollout còn chạy | Ghi từ pipeline started | Chọn mốc nghiệp vụ đúng, kiểm tra CI/CD phases |
| Spike trước marker config vài phút | Clock skew, ingest delay hoặc marker dùng recorded_at | So occurred_at với recorded_at và độ trễ nguồn |
| Alert fired nhưng không thấy annotation | Alert rule không tự map sang dashboard annotation ở cấu hình này | Xem alert history và annotation query/version |
| Mốc có nhưng query 5xx không thấy dữ liệu | Dashboard time range/scope, scrape, retention hoặc quyền | Kiểm tra Explore/query/raw data trước khi kết luận |
| Người xem không mở được change URL | RBAC của hệ thống đích | Kiểm tra link target và quyền, không bypass |
| Quá nhiều marker che biểu đồ | Event verbosity quá cao hoặc lọc tags sai | Phân nhóm loại/scope, giới hạn có chủ đích |
| Clone dashboard xong không thấy marker | UID/panel linkage hoặc provisioning khác | Kiểm tra UID/query config/data storage |
| Metric phục hồi lúc 10:39 nhưng region kéo đến 10:46 | Region biểu diễn **incident lifecycle**, không phải lỗi liên tục | Ghi đúng tên vùng và mốc “metrics recovered” |

### 20.1. Quy trình chẩn đoán theo lớp

```mermaid
flowchart TD
    A[Annotation thiếu, lệch hoặc trùng]
    B{Event nguồn có thật<br/>và timestamp chuẩn?}
    C[Kiểm tra CI/CD, config audit,<br/>incident tool, clock/UTC]
    D{Event đã vào Grafana<br/>hoặc query source chưa?}
    E[Kiểm tra API response, auth,<br/>annotation query, retries]
    F{Scope, time range<br/>và filter đúng?}
    G[Kiểm tra dashboard/panel UID,<br/>tags, region overlap, variables]
    H{Nguồn metric/log/trace<br/>cùng scope để đối chiếu?}
    I[Kiểm tra query/time semantics,<br/>sampling, freshness, retention]
    J[Đối chiếu timeline, link bằng chứng<br/>và ghi giả thuyết riêng]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

**Mục đích kiểm tra** là xác định annotation sai, nguồn telemetry thiếu hay thực sự không có liên hệ giữa sự kiện và spike. Không dùng một mốc bị thiếu làm bằng chứng “không có deploy”.

## 21. Ma trận kiểm thử trước khi áp production

| Trường hợp | Thao tác | Kết quả kỳ vọng |
|---|---|---|
| Point deploy | Tạo mốc 10:05 +07 | Vạch đúng 03:05Z trên trục tương ứng |
| Point config change | Tạo mốc 10:12 +07 | Có event ID, text và tags chuẩn |
| Incident region | Tạo vùng 10:18–10:46 | Vùng đúng hai mốc; không tự đồng nghĩa lỗi liên tục |
| View cắt region | Chọn 10:30–10:40 | Region vẫn được truy vấn/hiện nếu cơ chế hỗ trợ khoảng giao |
| Relative range trôi | Chuyển Last 1h sang absolute hôm trước | Marker giữ timestamp gốc |
| Viewer ở UTC | Người khác mở dashboard | Cùng thời điểm dù nhãn giờ khác |
| Multi-service | Đổi checkout sang catalog | Event không bị gán nhầm service |
| Multi-env | Đổi prod sang staging | Không hiện deploy prod ngoài phạm vi theo thiết kế |
| API retry | Gửi lại cùng sự kiện | Không có marker trùng ngoài mong muốn |
| Event đến muộn | POST lúc 11:00 cho event 10:05 | Marker vẫn đứng 10:05 nếu dùng occurred_at |
| Alert firing | Đối chiếu alert history | Không nhầm firing, notified, declared |
| Mất telemetry | Tạm thiếu scrape/log | Marker vẫn rõ là event, metric không bị gán 0 |
| Không đủ quyền | Dùng tài khoản viewer hạn chế | Không xem/sửa event vượt quyền |
| Clone/provision | Deploy dashboard sang instance test | Annotation query/UID/permission được kiểm tra |

## 22. Bài thực hành: từ sự kiện triển khai tới timeline postmortem

**Bối cảnh giả định:** `checkout` ở `prod` có Prometheus, Loki, Tempo và một nguồn deploy/config audit. Ngày **08/12/2026**, deployment `v2.4.1` hoàn tất lúc 10:05, thay đổi timeout lúc 10:12, 5xx tăng từ 10:17, incident `INC-204` declared 10:18, rollback 10:35, metrics phục hồi 10:39 và incident resolved 10:46 (mọi giờ UTC+07).

### Phần A — Chuẩn hóa sự kiện

1. Tạo bảng sự kiện gồm `event_id, occurred_at, ended_at, type, service, environment, summary, source, change_id`.
2. Chuyển tất cả mốc sang ISO UTC; xác minh deploy 10:05 +07 là `2026-12-08T03:05:00Z`.
3. Phân loại point events: deploy, config change, rollback; incident là interval declared→resolved.
4. Định nghĩa tags kiểu `type:deploy`, `service:checkout`, `environment:prod`, `incident:INC-204`.
5. Kiểm tra mọi event có nguồn bằng chứng, không chứa secret hoặc dữ liệu khách hàng.

### Phần B — Tạo annotations

6. Trên dashboard test, đặt một Time series `HTTP 5xx ratio` bao phủ 09:55–10:55 +07.
7. Thêm thủ công marker deploy 10:05 và config applied 10:12 **nếu UI hỗ trợ**.
8. Tạo incident region 10:18–10:46 hoặc hai point markers start/end nếu region không được hỗ trợ.
9. Gắn title/tags/link tới change record và incident record; xác nhận tooltip đúng.
10. Thử tắt/bật annotation query, đổi time range và reload dashboard; phân biệt event bị ẩn với bị xóa.
11. Nếu môi trường test có API, tạo một event deploy bằng body ví dụ đã điều chỉnh đúng version/schema; không dùng token thật trong tài liệu.

### Phần C — Đối chiếu tín hiệu

12. Trong Explore Prometheus, truy vấn ratio 5xx và throughput cùng `service/environment` và cửa sổ 5 phút.
13. Kiểm tra liệu spike bắt đầu 10:17 có liên quan thống kê với deploy/config không; nêu **hai giả thuyết cạnh tranh**.
14. Trong Loki, tìm logs timeout cùng khoảng, kiểm tra timestamps và nhãn.
15. Nếu log có trace ID, mở Tempo; ghi đúng nhận xét cho request cụ thể, không biến một trace thành p95 của toàn dịch vụ.
16. Đối chiếu rollback 10:35 với phục hồi metrics 10:39, kiểm tra thay đổi tải/traffic hoặc hệ thống khác trước khi khẳng định rollback là nguyên nhân.

### Phần D — Alerting, quyền và triển khai

17. So alert firing/notification với incident declared; giải thích vì sao các mốc có thể khác nhau.
18. Thử viewer không có quyền chỉnh sửa annotations; xác minh không vượt RBAC của dashboard/data source.
19. Giả lập một API retry cho event có cùng ID và giải thích cách tránh duplicate markers.
20. Thử dashboard được clone/import sang instance test; kiểm tra UID, annotation queries, event storage và hiển thị lại.
21. Chọn absolute From/To cho báo cáo; kiểm tra một tài khoản dùng timezone UTC.
22. Viết timeline postmortem tách **fact**, **hypothesis**, **decision**, **resolution** kèm link bằng chứng; ghi những chỗ chưa thể xác minh.

### Tiêu chí đạt

| Năng lực | Bằng chứng cần có |
|---|---|
| Point vs region | Deploy/config là điểm; incident declared→resolved là vùng |
| Thời gian | ISO UTC/offset đúng, không nhầm giây và mili giây |
| Event contract | Có source, ID, scope, type, tags và reference phù hợp |
| Dữ liệu nguồn | Phân biệt event occurred_at và recorded_at |
| Tích hợp | Biết manual, annotation query và API khác nhau |
| Alerting | Không coi annotation là alert firing/notification |
| Tương quan | Có nhiều giả thuyết; không khẳng định nhân quả chỉ theo thời gian |
| Multi-signal | Đối chiếu PromQL, LogQL, TraceQL theo đúng scope |
| Quyền và retention | Không lộ secrets; backend/incident tool thực thi quyền |
| Vận hành | Có test bộ lọc, overlap, duplicate, import/provision và postmortem |

## 23. Câu hỏi tự kiểm tra

1. Một annotation deploy khác một alert rule ở chức năng nào?
2. Tại sao **alert rule annotation metadata** không mặc nhiên là mốc trên biểu đồ?
3. Deployment bắt đầu 10:02, hoàn tất 10:05: mốc nào phù hợp để đối chiếu thay đổi ở runtime, và vì sao?
4. Incident declared 10:18, metrics recovered 10:39, ticket resolved 10:46: incident region nên dùng khoảng nào nếu định nghĩa là declared→resolved?
5. Tại sao region 10:18–10:46 có thể biến mất khi annotation query chỉ lọc start nằm trong 10:30–10:40?
6. `2026-12-08T03:05:00Z` tương ứng mấy giờ tại Asia/Ho_Chi_Minh?
7. Vì sao API mong epoch milliseconds mà lại nhận epoch seconds có thể đưa marker về năm 1970?
8. Khi CI/CD retry webhook, điều kiện nào giúp tránh ba markers cho một deploy?
9. Vì sao commit Git lúc 10:10 không chứng minh config đã có hiệu lực lúc 10:10?
10. Một vạch deploy ở 10:05, spike ở 10:17: có thể kết luận deploy là nguyên nhân không?
11. Vì sao một trace có latency 800 ms không tự chứng minh p95 của service đã đạt 800 ms?
12. Khi annotation bị ẩn do dashboard variable đổi, sự kiện có bị xóa khỏi hệ thống audit không?
13. Nếu alert firing lúc 10:19 nhưng on-call declared incident lúc 10:18, các mốc có mâu thuẫn không?
14. Tại sao không nên lưu access token hoặc config chứa secret trong text của annotation?
15. Khi clone dashboard sang UID khác, cần kiểm tra gì để markers tiếp tục xuất hiện?
16. Vì sao nên dùng absolute time range khi viết postmortem?

**Gợi ý:** (1) đánh dấu ngữ cảnh vs đánh giá điều kiện; (2) metadata của rule không phải event marker; (3) mốc runtime applied/complete đã xác thực, có thể bổ sung cả start; (4) 10:18–10:46; (5) điều kiện chưa tìm khoảng giao nhau; (6) 10:05 +07; (7) sai hệ số 1000; (8) event ID ổn định/idempotency; (9) commit khác applied/reloaded; (10) không, mới là tương quan; (11) một sample khác phân vị; (12) không; (13) không, nguồn và ý nghĩa khác; (14) thông tin có thể bị xem/export/chia sẻ; (15) scope/UID/query/storage/permissions; (16) để tái hiện cùng sự cố.

## 24. Ghi nhớ

**Tạo mốc triển khai, thay đổi cấu hình và thời gian xảy ra sự cố** giúp người trực nhìn **thời gian của thay đổi** cạnh **thời gian của triệu chứng**, chứ không biến Grafana thành hệ thống kết luận nguyên nhân. Dùng **point annotations** cho deploy, config, rollback và quyết định theo thời điểm; dùng **region annotations** cho incident/maintenance có start/end đáng tin. Chuẩn hóa **UTC/epoch milliseconds, event ID, occurred_at, source, service/environment, tags và reference**; phân biệt event nhập trễ với event xảy ra muộn. Có thể tạo annotations thủ công, truy vấn từ nguồn event hoặc tự động qua API **khi instance hỗ trợ**; không nhầm dashboard annotation với **alert rule annotations, alert firing hay notification**. Khi đối chiếu Prometheus, Loki và Tempo, phải giữ đúng dữ liệu, time range, sampling, quyền và ngữ nghĩa metrics/logs/traces; không coi sự kiện xảy ra trước spike là bằng chứng nhân quả. Một timeline tốt là timeline **tái hiện được, có nguồn, không lộ secrets và đủ để kiểm chứng**.
