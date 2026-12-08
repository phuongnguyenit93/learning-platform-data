# Lấy annotation từ nguồn truy vấn và lọc theo nhãn

## Mục tiêu bài học

Lúc 14:05, tỷ lệ lỗi HTTP 5xx của `checkout-api` tăng mạnh. Trên Grafana Time series, người trực ca nhìn thấy một đường dọc với chú thích **“Deploy checkout-api v2.14.0”** xuất hiện vài phút trước khi lỗi tăng. Chú thích này được lấy từ bảng sự kiện triển khai qua một **annotation query**, không phải người dùng vẽ tay trên biểu đồ.

Tuy nhiên, cùng dashboard có thể hiển thị hàng trăm deployment của mọi dịch vụ và mọi môi trường nếu annotation query hoặc bộ lọc nhãn chưa đúng. Một đường dọc ghi “Deploy payment-api staging” có thể xuất hiện cạnh biểu đồ checkout-api production và khiến nhóm vận hành điều tra sai hướng. Ngoài ra, nếu một annotation được tạo từ metric liên tục chứ không phải **sự kiện có thời điểm xác định**, Grafana có thể vẽ rất nhiều markers cho cùng trạng thái cảnh báo.

Vì vậy, kỹ năng cần học không chỉ là “bật annotations” mà là **lấy sự kiện từ nguồn phù hợp, chuẩn hóa timestamp/text/tags, lọc đúng đối tượng và kiểm tra annotation còn giữ ngữ nghĩa sự kiện**.

Bài thuộc chương **Chú thích và cảnh báo** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning khi phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt **annotation thủ công**, **annotation lưu trong Grafana**, **annotation được truy vấn từ data source** và **alert/alert state**.
2. Mô tả schema của một sự kiện: **time, timeEnd, text, tags**, nguồn, phạm vi và định danh.
3. Tạo annotation query ở dashboard khi data source và phiên bản Grafana hỗ trợ, thay vì nhầm với panel query.
4. Lọc annotation theo **tags** trên nguồn Grafana và theo **labels/fields** ở nguồn Prometheus, Loki, SQL.
5. Dùng biến dashboard `environment`, `service` và `region` một cách an toàn khi lọc sự kiện.
6. Phân biệt lọc **AND/OR** bằng tags với lọc query expression tại backend.
7. Dùng SQL lấy deployment/incidents; dùng Loki tìm event logs; hiểu giới hạn khi tạo markers từ Prometheus metrics hoặc trạng thái alert.
8. Phân biệt **mốc thời gian** và **vùng thời gian**, xử lý timezone, retention, late arrival và event kéo dài qua ranh giới time range.
9. Chẩn đoán annotation “không thấy”, “thấy quá nhiều”, “sai service”, “lặp marker” và “lệch giờ”.
10. Thiết kế dữ liệu sự kiện, quyền truy cập, liên kết drill-down, kiểm thử và provisioning có thể bảo trì.

> **Nguyên tắc:** Annotation là **ngữ cảnh thời gian để điều tra**, không tự chứng minh quan hệ nhân quả. Một deployment xuất hiện trước spike là **giả thuyết đáng kiểm tra**, không phải bằng chứng chắc chắn deployment gây ra spike.

---

## 1. Annotation là gì, và không phải là gì?

Trong Grafana, **annotation** thường là một dấu mốc hoặc một vùng trên trục thời gian, kèm text và metadata mô tả sự kiện. Ví dụ:

- Bắt đầu hoặc kết thúc triển khai phiên bản.
- Thay đổi cấu hình reverse proxy.
- Bắt đầu/hoàn thành migration database.
- Khoảng thời gian bảo trì có kế hoạch.
- Bắt đầu và kết thúc một incident.
- Chuyển trạng thái alert theo một nguồn event/history thích hợp.
- Một sự kiện nghiệp vụ quan trọng được ghi có timestamp rõ ràng.

### 1.1. Trực quan hóa một sự cố có annotation

```text
Error ratio
  12%  |                          /\        /\
       |                         /  \______/  \
   5%  |                 _______/              \__
       |
   0%  +----|--------------|------------------------- Time
            |              |
          Deploy         Rollback
          v2.14.0        v2.13.8
            13:58          14:17

Nhìn thấy các marker ≠ đã xác nhận nguyên nhân.
```

Annotation giúp người xem nhanh chóng tìm đúng **mốc cần soi** trong metrics, rồi mở Loki logs/Tempo traces để thu thập bằng chứng chi tiết.

### 1.2. Phân biệt annotation với những thành phần khác

| Thành phần | Vai trò | Điều không được suy diễn |
| --- | --- | --- |
| **Annotation** | Đánh dấu sự kiện hoặc khoảng thời gian trên dashboard | Không tự là alert, không tự chứng minh nguyên nhân |
| **Panel query** | Truy vấn metric/log/trace để vẽ hoặc hiển thị | Không mặc định tạo annotation |
| **Annotation query** | Truy vấn sự kiện từ nguồn để vẽ markers/vùng | Không nhất thiết là nguồn duy nhất của telemetry |
| **Alert rule** | Đánh giá điều kiện để xác định trạng thái cảnh báo | Không đồng nghĩa một marker trên dashboard |
| **Notification policy** | Điều phối cảnh báo tới người/kênh theo cấu hình | Không được tạo chỉ bằng annotation |
| **Alert state history** | Lưu/tra cứu các thay đổi trạng thái nếu được cấu hình | Không phải series metric `ALERTS` bất kỳ |
| **Data link** | Mở dashboard/Explore/runbook đích trong ngữ cảnh | Không biến annotation thành bằng chứng root cause |

### 1.3. Điểm và vùng thời gian

**Point annotation:** Có một thời điểm, ví dụ 13:58:30 UTC khi deployment bắt đầu.

**Region annotation:** Có thời điểm **bắt đầu** và **kết thúc**, ví dụ maintenance từ 13:00 đến 13:30 UTC.

Nếu nguồn chỉ biết `started_at` mà chưa có `ended_at`, không tự đặt vùng kéo dài đến giờ hiện tại rồi coi đó là thời gian maintenance đã diễn ra. Cần quy ước **event còn mở** hoặc chỉ tạo point tới khi nguồn xác nhận kết thúc.

### 1.4. Annotation không phải telemetry health

Không có annotation trong 15 phút **không có nghĩa không có deployment** nếu pipeline events hỏng, tags bị lọc sai hoặc data source không truy cập được. Tương tự, một marker “deploy success” không chứng minh service khỏe sau deploy. Cần kiểm tra metrics/logs/traces và nguồn events riêng.

---

## 2. Ba nguồn annotation cần phân biệt

### 2.1. Annotation được tạo/lưu trong Grafana

Grafana có hệ thống annotation tích hợp, cho phép lưu các markers/tags theo cấu hình và quyền được cấp. Tùy phiên bản và cơ chế, người dùng có thể tạo annotation thủ công hoặc qua API, với text/tags/time và thông tin liên kết dashboard/panel.

Dashboard có thể có annotation query dùng **Grafana built-in annotation source** để lấy lại các annotations đã lưu. Bộ lọc **Tags** ở nguồn này thường dành cho **annotation tags**, không phải Prometheus metric labels.

Ví dụ metadata:

```text
time: 2026-12-08T06:58:00Z
text: "Deploy checkout-api v2.14.0"
tags:
  - deploy
  - env:prod
  - service:checkout-api
  - team:checkout
```

Các tag `env:prod` và `service:checkout-api` là **chuỗi được quy ước**. Grafana không tự hiểu dấu `:` là cú pháp PromQL; ý nghĩa đó do đội thống nhất.

### 2.2. Annotation lấy trực tiếp từ data source

Một số Grafana data source plugins cho phép **annotation queries** trả những sự kiện từ SQL, logs hoặc dữ liệu khác. Nguồn đó có thể hỗ trợ chỉ định field time/text/tags hoặc một query type chuyên dụng.

Khả năng cụ thể phụ thuộc:

- Grafana version/edition.
- Plugin data source.
- Query editor dành cho annotations.
- Format của query response.
- Quyền truy vấn và schema dữ liệu.

**Không giả định mọi data source có annotation query giống nhau**. Việc SQL/LogQL truy vấn được từ Explore chưa bảo đảm plugin hiện tại sẽ render nó thành annotation nếu không có adapter/schema đúng.

### 2.3. Annotation phản ánh alert state

Một số workflow/phiên bản cung cấp nguồn hoặc tính năng để đưa **trạng thái alert** lên dashboard. Cần phân biệt:

- **Event “alert entered firing at 14:05”**: một mốc chuyển trạng thái.
- **Metric “alert is firing = 1” mỗi 30 giây**: nhiều samples trong suốt thời gian alert hoạt động.
- **Notification đến Slack/PagerDuty**: một hoạt động gửi thông báo, không đồng nhất với hai dữ liệu trên.

Nếu dùng một series liên tục như `ALERTS{alertstate="firing"}` để dựng markers, có thể xuất hiện **nhiều markers lặp lại cho cùng một giai đoạn firing**. Muốn đánh dấu chính xác thời điểm fired/resolved, cần nguồn **lịch sử chuyển trạng thái hoặc event log** phù hợp.

---

## 3. Luồng dữ liệu từ sự kiện đến marker

```mermaid
flowchart TD
  A["Nguồn sự kiện<br/>CI/CD, incident DB, logs, alert history"] --> B["Lưu/ingest event<br/>định danh, thời gian, phạm vi"]
  B --> C["Grafana annotation query<br/>time range + selectors/labels"]
  C --> D["Mapping kết quả<br/>time, timeEnd?, text, tags?"]
  D --> E["Filters<br/>tags / biến dashboard / quyền"]
  E --> F["Render marker hoặc vùng<br/>trên dashboard Time series"]
  F --> G["Người dùng mở annotation<br/>đọc text, tags và link"]
  G --> H["Đối chiếu metrics, Loki, Tempo,<br/>deploy/incident records"]

  C -.-> I["Explore / query test"]
  D -.-> J["Kiểm tra schema và timestamps"]
  E -.-> K["Kiểm tra kết quả có bị lọc hết?"]
```

Mỗi giai đoạn có thể khiến marker không xuất hiện. **Truy vấn thành công nhưng không có sự kiện khớp** khác với **query lỗi 403** hoặc **marker nằm ngoài time range**.

### 3.1. Hợp đồng sự kiện tối thiểu

| Field | Ý nghĩa | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| `event_id` | Định danh duy nhất | `deploy-9f31` | Dùng dedup, không mặc định Grafana luôn lưu field này |
| `time` | Mốc bắt đầu/điểm | `2026-12-08T06:58:00Z` | Timestamp có timezone rõ |
| `timeEnd` | Kết thúc vùng, nếu có | `2026-12-08T07:03:00Z` | Chỉ dùng khi sự kiện có duration đáng tin |
| `text` | Mô tả để người đọc hiểu | `Deploy checkout-api v2.14.0` | Không chứa secret hoặc dữ liệu nhạy cảm |
| `tags` | Nhóm/đối tượng/filter | `deploy,env:prod,service:checkout-api` | Quy ước ổn định, plugin parse đúng |
| `service` | Dịch vụ thực | `checkout-api` | Có thể là column/label nguồn, chưa chắc là annotation tag |
| `environment` | Phạm vi | `prod` | Đừng ghép staging với prod |
| `source` | Hệ thống tạo sự kiện | `ci-cd` | Giúp kiểm tra độ tin cậy |
| `url` | Drill-down | Link build/ticket | Cần quyền, encode và time context |

**Không phải plugin nào cũng tự dùng tất cả các fields trên.** Đây là mô hình thiết kế nội dung event; các fields bắt buộc và cách đặt tên của annotation query phải theo tài liệu plugin đang dùng.

### 3.2. Nguồn của text khác nguồn của tags

Ví dụ một SQL query trả `text` chứa “deploy checkout-api” nhưng không có field `tags`. Một bộ lọc annotation theo tag `service:checkout-api` **không nhất thiết** tìm được sự kiện này, vì chữ trong text không tự biến thành annotation tag.

Nếu muốn lọc theo service, phải:

- Trả tag đúng schema từ query, **hoặc**
- Lọc bằng `WHERE service = ...` ngay tại nguồn,
- Hoặc dùng bộ lọc labels/fields mà annotation query của plugin hỗ trợ.

---

## 4. Bộ dữ liệu mẫu để hiểu cách lọc

Giả sử nguồn triển khai có năm events:

| UTC time | Environment | Service | Kind | Text |
| --- | --- | --- | --- | --- |
| 06:58 | prod | checkout-api | deploy | Deploy v2.14.0 |
| 07:01 | staging | checkout-api | deploy | Deploy v2.15.0-rc |
| 07:06 | prod | payment-api | deploy | Deploy v1.44.2 |
| 07:12 | prod | checkout-api | config | Increase timeout |
| 07:21 | prod | checkout-api | rollback | Rollback v2.13.8 |

Tags minh họa:

```text
Event #1: kind:deploy,   env:prod,    service:checkout-api
Event #2: kind:deploy,   env:staging, service:checkout-api
Event #3: kind:deploy,   env:prod,    service:payment-api
Event #4: kind:config,   env:prod,    service:checkout-api
Event #5: kind:rollback, env:prod,    service:checkout-api
```

### 4.1. Lọc `env:prod` AND `service:checkout-api`

Kỳ vọng: **events #1, #4, #5**, không có staging, không có payment-api.

### 4.2. Lọc `kind:deploy` AND `env:prod`

Kỳ vọng: **events #1 và #3** — tất cả deployments prod, bất kể service.

### 4.3. Lọc `kind:deploy` OR `kind:rollback`

Kỳ vọng: **events #1, #2, #3, #5** nếu phạm vi đang xét bao gồm cả prod và staging.

### 4.4. Lọc `kind:deploy` AND `env:prod` AND `service:checkout-api`

Kỳ vọng: **chỉ event #1**.

**Chú ý:** Cách một UI thể hiện “match any”/“match all” có thể khác nhau theo Grafana version và loại source; luôn kiểm tra bằng một bộ dữ liệu biết trước như trên, thay vì suy đoán một ô Tags đang áp AND hay OR.

---

## 5. Cấu hình annotation query trong dashboard

Tên mục và vị trí thao tác có thể thay đổi theo Grafana version và loại dashboard, nhưng workflow chính thường như sau.

1. Mở dashboard cần đặt annotation trên Time series.
2. Vào **Dashboard settings → Annotations** hoặc khu vực **Annotations** của dashboard editor đang dùng.
3. Xem annotation query tích hợp **Grafana annotations** nếu dashboard có sẵn.
4. Chọn **Add annotation query** khi cần lấy từ data source khác.
5. Chọn **Data source**: Grafana built-in, PostgreSQL, Loki, Prometheus hoặc plugin thực sự có khả năng annotation query.
6. Đặt tên có ý nghĩa, ví dụ `Deployments — prod/checkout`.
7. Nhập query hoặc filters theo nguồn.
8. Nếu dùng nguồn SQL, bảo đảm query output có **time** và các trường **text/tags/timeEnd** đúng format adapter yêu cầu.
9. Kiểm tra time range/variables được nội suy.
10. Bật hiển thị query và chọn màu marker nếu tính năng đó có sẵn.
11. Mở rộng time range bao phủ một sự kiện đã biết; xác nhận marker hoặc vùng xuất hiện.
12. Click annotation kiểm tra text, tags, timestamps và các links.
13. Thử bộ lọc một service và nhiều services; so với dữ liệu nguồn.
14. Lưu dashboard và thử lại bằng quyền người xem thực tế.

**Mẹo:** Trước khi kết luận “Grafana không vẽ annotation”, hãy tạo một dataset/event có timestamp chắc chắn nằm trong **absolute time range**. Rất nhiều lỗi là do time window hoặc timezone, không phải lỗi visualization.

### 5.1. Cấu hình annotation query không phải panel query

Annotation query có thể được quản lý ở **cấp dashboard**. Một panel query trả metric không tự tạo annotation chỉ vì cả hai dùng chung Prometheus.

Khi cần debug:

- Xem cài đặt annotations của dashboard.
- Xem nguồn và query dùng cho annotations.
- Kiểm tra series/panel query riêng.
- Không giả định Query inspector của một panel metric luôn hiển thị toàn bộ requests annotation; tùy phiên bản cần thử query tương đương trong Explore hoặc query editor thích hợp.

### 5.2. Marker hiện trên panels nào?

Việc annotation xuất hiện trên các panels hỗ trợ trục thời gian hay một số visualizations cụ thể phụ thuộc dashboard và plugin. Không mặc định annotation sẽ hiển thị giống nhau trên **Table, Stat, Logs, Time series**. Khi một panel không thấy marker, xem thử Time series trong cùng dashboard và cấu hình annotation query.

---

## 6. Lấy annotation từ Grafana built-in và lọc theo Tags

Khi nguồn là **Grafana annotations**, một annotation được lưu có thể có:

- Timestamp của point.
- Timestamp kết thúc của region nếu được tạo như vùng.
- Text.
- **Tags**: danh sách chuỗi.
- Ngữ cảnh dashboard/panel nếu thuộc phạm vi tương ứng.
- Các metadata khác theo API/version.

Một annotation query ở dashboard có thể có các tùy chọn kiểu **Tags** và **Match any** hoặc tương đương, tùy phiên bản.

### 6.1. Match all và Match any

Giả sử một sự kiện có:

```text
tags = ["deploy", "env:prod", "service:checkout-api"]
```

Filter **Tags = deploy, env:prod**:

- **Match all**: chỉ chọn annotations có **cả** hai tags.
- **Match any**: chọn annotations có **ít nhất một** tag.

Nếu Match any bật trong khi dashboard cần “chỉ deployment của production”, kết quả có thể gồm:

- Deployments staging (vì có tag deploy).
- Maintenance prod (vì có tag env:prod).
- Deployments prod (vì có cả hai).

Do đó, **Match any làm tăng tập kết quả**, không nên coi là tương đương lọc điều kiện AND.

### 6.2. Tag không phải full-text search

Tìm text chứa “checkout-api” **không giống** lọc theo tag `service:checkout-api`. Một annotation có thể ghi text “Deployed checkout-api” nhưng tags chỉ có `deploy`; bộ lọc tag service sẽ không tự tìm thấy nó.

Cần thiết kế exporter/process tạo tags chính xác ngay từ đầu.

### 6.3. Dashboard annotations và global annotations

Tùy thiết lập và phiên bản, annotations lưu trong Grafana có thể gắn với dashboard/panel hoặc có những trường hợp global/truy vấn xuyên dashboard theo tags. Đừng mặc định rằng:

- Một annotation tạo ở dashboard A tự xuất hiện ở dashboard B.
- Annotation tồn tại trong Grafana đương nhiên là global.
- Tag `env:prod` đủ để vượt phạm vi dashboard.
- Người dùng có cùng quyền xem/tạo/sửa annotation trên mọi dashboards.

Phải kiểm tra **scope của built-in query** và quyền truy cập thực tế. Một bộ lọc đúng nhưng sai scope vẫn có thể trả rỗng.

### 6.4. Giữ tag vocabulary nhất quán

Ví dụ nên chọn một chuẩn:

```text
kind:deploy
kind:rollback
kind:config
env:prod
env:staging
service:checkout-api
region:ap-southeast-1
team:checkout
source:ci
```

Tránh cùng một ý nghĩa xuất hiện dưới nhiều dạng:

```text
prod
Prod
production
environment=prod
env:prod
```

Nếu dùng mọi biến thể song song, người tạo event không biết dùng cái nào, còn dashboard filter sẽ bỏ sót marker. Hãy định nghĩa bảng giá trị chuẩn và kiểm thử sự nhất quán.

---

## 7. Phân biệt tags của annotation và labels của Prometheus/Loki

**Tags** trong annotation và **labels** của telemetry có thể chứa cùng khái niệm `service` nhưng **không phải cùng một trường dữ liệu**.

| Tính chất | Annotation tags | Metric/log labels |
| --- | --- | --- |
| Nơi tồn tại | Metadata của annotation/event | Metadata của series/stream |
| Ví dụ | `service:checkout-api` | `service="checkout-api"` |
| Cách lọc | Tags/Match any hoặc theo adapter | PromQL/LogQL label matcher |
| Vai trò | Tổ chức/sàng lọc sự kiện | Định danh telemetry và chọn series/log streams |
| Độ ổn định | Do quy ước event schema | Do instrumentation/relabeling |
| Có tự đồng bộ? | **Không** | **Không** |

### 7.1. Cùng service nhưng hai bộ lọc

Prometheus query:

```promql
rate(http_requests_total{
  environment="prod",
  service="checkout-api"
}[5m])
```

Grafana annotation tags:

```text
env:prod
service:checkout-api
kind:deploy
```

Tuy cùng nhắc checkout-api prod, hai hệ thống dùng **cú pháp, nơi xử lý và phạm vi khác nhau**. Không nhập nguyên `service="checkout-api"` vào ô Tags rồi giả định nó tự khớp `service:checkout-api`.

### 7.2. SQL columns chưa phải annotation tags

Một bảng SQL có cột:

```text
environment = "prod"
service     = "checkout-api"
```

Nó không tự trở thành tags cho Grafana annotation nếu query/plugin cần field tên `tags` hoặc mapping riêng. Có hai lựa chọn:

- **Lọc tại SQL:** `WHERE environment = 'prod' AND service = 'checkout-api'`.
- **Tạo tags:** trả field `tags` đúng format plugin hỗ trợ, nếu muốn người dùng xem/lọc tags ở lớp annotations.

Tùy trường hợp, có thể dùng cả hai: SQL filter giới hạn dataset lớn, tags hỗ trợ tìm/chọn events trên giao diện.

### 7.3. Không dùng tags để thay bảo mật

Nếu sự kiện chứa thông tin nhạy cảm từ nhiều tenants, chọn `env:prod` trong UI **không phải cơ chế phân quyền**. Backend phải chỉ trả records mà người dùng được phép đọc. Tags là metadata để điều hướng và lọc, không phải authorization boundary.

---

## 8. Ví dụ hoàn chỉnh: PostgreSQL làm nguồn annotations triển khai

Đây là tình huống rõ nghĩa vì deployment là **event rời rạc**, có thời gian và version xác định.

### 8.1. Schema nguồn giả định

Một bảng `deployment_events`:

| Cột | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `event_id` | text | ID duy nhất |
| `started_at` | timestamptz | Bắt đầu triển khai |
| `finished_at` | timestamptz nullable | Kết thúc thực tế |
| `environment` | text | prod/staging |
| `service` | text | checkout-api/payment-api |
| `region` | text | Region |
| `version` | text | Release identifier |
| `event_type` | text | deploy/rollback |
| `result` | text | success/failure/in_progress |
| `pipeline_url` | text | Link CI/CD |
| `team` | text | Nhóm phụ trách |

Các cột là **thiết kế giả định cho bài học**, không có nghĩa Grafana tự tạo bảng này.

### 8.2. Query lấy point annotations

Ví dụ PostgreSQL:

```sql
SELECT
  started_at AS "time",
  CONCAT(
    UPPER(event_type), ' ',
    service, ' ',
    version,
    ' [', environment, '/', region, '] ',
    result
  ) AS "text",
  CONCAT_WS(
    ',',
    'kind:' || event_type,
    'env:' || environment,
    'service:' || service,
    'region:' || region,
    'team:' || team
  ) AS "tags"
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment IN (${environment:sqlstring})
  AND service IN (${service:sqlstring})
ORDER BY started_at;
```

**Giải thích:**

- `started_at` là nguồn thời gian sự kiện.
- Alias `time` thường được dùng trong kết quả annotation queries của SQL data sources; xác minh format/plugin thực tế.
- `text` là nội dung hover/click để người trực ca hiểu event.
- `tags` ở ví dụ này là **chuỗi các tags ngăn bằng dấu phẩy**, một dạng thường được SQL annotation adapter hỗ trợ; cần kiểm tra tài liệu của plugin/version đang triển khai.
- `$__timeFilter(started_at)` giới hạn theo khoảng dashboard.
- `${environment:sqlstring}` và `${service:sqlstring}` minh họa formatting SQL cho các biến dashboard có thể multi-select; bảo đảm SQL interpolation và lựa chọn All khớp contract.
- Truy vấn chỉ lấy events có **started_at nằm trong khoảng**, chưa bao gồm một vùng bắt đầu trước cửa sổ nhưng còn diễn ra.

**Quan trọng:** Tên cột `time`, `text`, `tags` và cơ chế map của SQL annotation query khác với query Table thông thường ở một số plugin. Đừng chỉ copy rồi giả định chạy được ở mọi Grafana version. Kiểm tra **annotation query editor** và sample output của chính PostgreSQL datasource.

### 8.3. Lọc theo nhiều dimensions ngay ở SQL

Giả sử muốn chỉ deployments prod của checkout-api:

```sql
SELECT
  started_at AS "time",
  CONCAT('Deploy ', version, ' — ', result) AS "text",
  CONCAT_WS(',', 'kind:deploy', 'env:prod', 'service:checkout-api') AS "tags"
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment = 'prod'
  AND service = 'checkout-api'
  AND event_type = 'deploy'
ORDER BY started_at;
```

Cách này minh bạch: **lọc theo fields có cấu trúc ở database**, không phụ thuộc chữ trong annotation text.

### 8.4. Lấy point hay region?

Nếu mỗi deployment có bắt đầu và kết thúc, muốn vẽ thời gian chạy:

```sql
SELECT
  started_at AS "time",
  CASE
    WHEN finished_at > started_at THEN finished_at
    ELSE NULL
  END AS "timeend",
  CONCAT(event_type, ' ', service, ' ', version) AS "text",
  CONCAT_WS(
    ',',
    'kind:' || event_type,
    'env:' || environment,
    'service:' || service
  ) AS "tags"
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment = 'prod'
ORDER BY started_at;
```

**Kiểm tra:** Adapter/plugin có nhận `timeend` hay muốn tên khác? Field kết thúc có cần kiểu epoch milliseconds hay timestamp? Chỉ khi schema được hỗ trợ mới nên kỳ vọng vùng thời gian. Nếu không, dùng point tại `started_at` và đặt thông tin kết thúc trong text/link.

### 8.5. Sự kiện kéo dài qua ranh giới time range

Một region annotation có:

```text
started_at  = 09:50
finished_at = 10:20
dashboard   = 10:00–10:10
```

Query `WHERE $__timeFilter(started_at)` sẽ **bỏ qua** sự kiện vì start=09:50 ngoài khoảng, dù deployment đang diễn ra trong cửa sổ.

Cần chọn chính sách query theo **overlap**:

\[
\text{event.start} \leq \text{range.end}
\quad\land\quad
\text{event.end} \geq \text{range.start}
\]

Với PostgreSQL và Grafana macros được plugin hỗ trợ, một biểu thức có thể là:

```sql
SELECT
  started_at AS "time",
  finished_at AS "timeend",
  CONCAT('Maintenance ', service) AS "text",
  CONCAT_WS(',', 'kind:maintenance', 'service:' || service) AS "tags"
FROM maintenance_windows
WHERE started_at <= $__timeTo()
  AND finished_at >= $__timeFrom()
  AND finished_at IS NOT NULL;
```

Đây là ví dụ **region đã đóng**. Các event còn mở (finished_at NULL) cần chính sách riêng, không được ngầm coi là đã kết thúc. Hãy kiểm tra macro `$__timeFrom()` và `$__timeTo()` trên SQL datasource thực. Hệ thống lưu region phải hỗ trợ render **overlapping regions** khi start ngoài màn hình; tránh kết luận chỉ từ query returning event.

### 8.6. SQL không phải nơi duy nhất để định nghĩa tags

Nếu hệ thống CI/CD đã ghi event với tags chuẩn, có thể lưu mảng/JSON tags tùy schema. Khi xuất cho Grafana plugin cụ thể, chuyển thành dạng field mà adapter yêu cầu. **Không giả định một JSON array tags tự được parse giống comma-separated text**.

---

## 9. Query variables: giữ annotation cùng phạm vi với metric panel

Dashboard có:

```text
environment = prod
service     = checkout-api
region      = ap-southeast-1
time range  = Last 1 hour
```

Metric query Prometheus và annotation query SQL phải cùng phạm vi **nếu mục tiêu là đánh dấu deploy ảnh hưởng đúng metric đang xem**.

### 9.1. Chained variables và multi-select

Một biến `service` được lọc theo `environment` có thể đổi danh sách lựa chọn. Khi người dùng chọn `All` hoặc nhiều services:

- Query metric có thể dùng `service=~"${service:regex}"`.
- Query SQL thường dùng `service IN (${service:sqlstring})`.
- Annotation built-in Tags có thể không hỗ trợ trực tiếp cùng logic multi-value như SQL/PromQL.

Đừng mang cú pháp của loại query này sang loại khác mà không kiểm tra. Đặc biệt, `:regex` thích hợp cho PromQL label matcher nhưng **không phải** danh sách string được quote cho SQL.

### 9.2. Custom All value

Nếu dashboard variable có `All` tương ứng một **custom all value** như `.*`:

- Trong PromQL, `=~".*"` có thể khớp nhiều label values.
- Trong SQL, `IN ('.*')` **không có nghĩa** “mọi service”.
- Trong annotation tag filter, chuỗi `.*` có thể được hiểu **literal tag** chứ không phải regex.

Cần thiết kế nhánh/query riêng cho All theo chính sách dashboard, hoặc sử dụng cách interpolation hợp lệ của plugin. Kiểm tra query text đã nội suy, không chỉ nhìn dropdown.

### 9.3. Giữ environment luôn rõ

Một lỗi gây ngộ nhận phổ biến:

- Metric panel: `environment="prod"`.
- Annotation query: không có environment filter.
- Marker staging deploy xuất hiện cạnh spike prod.

Do đó, mỗi annotation nên hiển thị hoặc mang tag **env**; tốt hơn nữa, lọc đúng environment tại nguồn.

### 9.4. Không tự suy ra service từ annotation text

Text “checkout-api deployment” có thể là chuỗi mô tả do con người viết. Nếu mục tiêu là lọc chính xác theo service, dùng structured field `service` hoặc tag `service:checkout-api` đã được thiết lập chuẩn.

---

## 10. Loki: lấy event annotations từ logs có cấu trúc

Một ứng dụng/CI pipeline có thể ghi **deployment events** vào Loki với nhãn stream và nội dung JSON.

### 10.1. Một log event mẫu

```json
{
  "event_time": "2026-12-08T06:58:00Z",
  "event_type": "deploy",
  "environment": "prod",
  "service": "checkout-api",
  "version": "v2.14.0",
  "result": "success",
  "event_id": "deploy-9f31"
}
```

Loki stream labels có thể gồm:

```text
{job="deployment-events",environment="prod",source="ci"}
```

Trong trường hợp này:

- `environment` nằm trong stream label (nếu pipeline cấu hình vậy).
- `service`/`event_type` có thể chỉ nằm trong JSON content.
- `event_id` cần được giữ để kiểm tra duplicate events nếu cần.

### 10.2. LogQL lọc sự kiện

```logql
{job="deployment-events",environment="prod"}
| json
| event_type="deploy"
| service="checkout-api"
```

Với Loki/LogQL hỗ trợ JSON parser và label filters, query này tìm các dòng có trường đã được parse thỏa điều kiện.

**Không phải mọi query có thể tự trở thành annotation.** Plugin annotation adapter còn phải biết dùng **timestamp**, **text** và metadata nào. Hãy kiểm tra trong dashboard annotation query editor, không chỉ Explore.

### 10.3. Timestamp của log và event time không luôn trùng

Một log event có:

```text
event_time  = 06:58
ingest_time = 07:04
```

Nếu Loki stream timestamp được đặt bằng thời điểm ingest 07:04 thay vì event time 06:58, marker có thể xuất hiện **sáu phút sau deployment thật**. Người xem sẽ dễ kết luận sai deployment xảy ra sau spike.

Cần xác minh:

1. Event timestamp do producer ghi.
2. Timestamp Loki dùng để index/query log entry.
3. Pipeline xử lý late arrivals và timestamp parsing.
4. Phạm vi retention/reorder.
5. Annotation adapter dùng timestamp nào.

Nếu cần độ chính xác cao của sự kiện, thiết kế ingestion đưa event timestamp vào log timestamp đúng schema, hoặc dùng nguồn SQL/event store có time rõ ràng.

### 10.4. Không tạo annotation từ mọi log error

Query:

```logql
{service="checkout-api"} |= "error"
```

có thể trả hàng nghìn log lines. Nếu mỗi dòng thành một marker, biểu đồ rối và làm che các deployment/incident markers quan trọng.

Nên phân loại event thích hợp:

- Deployment/rollback.
- Configuration change.
- Feature flag rollout.
- Incident start/end.
- Alert state transitions đã được dedup.

Đối với log errors liên tục, **Logs panel** hoặc LogQL metrics thường tốt hơn việc biến mọi dòng thành annotation.

### 10.5. Tags từ logs không tự có

Một log JSON chứa `service="checkout-api"` chưa chắc được chuyển thành annotation tag `service:checkout-api`. Plugin cần có cách map/sinh tag riêng; nếu không, lọc ngay trong LogQL theo fields/labels. Đừng dựa trên ô Tags của nguồn Grafana built-in để lọc một Loki log query mà không xem cách plugin thực hiện.

---

## 11. Prometheus: dùng metric làm ngữ cảnh sự kiện nhưng phải tránh marker lặp

Prometheus chủ yếu lưu **time series metrics**. Một series có giá trị tại mỗi evaluation step **không nhất thiết đại diện cho một event duy nhất**.

### 11.1. Ví dụ trạng thái alert đang firing

```promql
ALERTS{
  alertname="HighErrorRate",
  alertstate="firing",
  service="checkout-api"
}
```

Series này có thể cho biết trạng thái alert đang firing tại những thời điểm có sample, nhưng **không phải một bảng chính xác các lần chuyển trạng thái**. Nếu Grafana dựng annotation từ từng sample, mỗi bước query có thể tạo marker lặp liên tục trong cùng một đợt firing.

### 11.2. Query thay đổi generation deployment

Có thể thử phát hiện biến động trên metric gauge:

```promql
changes(
  kube_deployment_status_observed_generation{
    namespace="production",
    deployment="checkout-api"
  }[5m]
) > 0
```

Đây là **tín hiệu có thay đổi observed generation trong cửa sổ 5 phút**, **không phải một deployment event chuẩn**:

- Một thay đổi có thể xuất hiện trong nhiều evaluation steps vì cửa sổ trượt.
- Observed generation thay đổi không chắc tương đương rollout thành công.
- Không có metric không chứng minh không có deployment.
- Nếu muốn exact event time, dùng dữ liệu release/CI/CD hoặc sự kiện Kubernetes đã được ghi đúng dạng event.
- Khi Prometheus plugin hỗ trợ annotation query, kết quả vẫn phải được map và thử trên giao diện thực.

### 11.3. Khi nào dùng Prometheus phù hợp?

Có thể dùng khi mục tiêu là **dấu hiệu quan sát được về trạng thái** và đội chấp nhận cách thể hiện đó. Ví dụ ghi nhận một ngưỡng, thay đổi state hoặc availability signal.

Không nên dùng Prometheus range samples để thay một **audit log sự kiện triển khai** nếu dashboard cần text/version/actor/event ID chính xác hoặc cần phân biệt started/finished.

### 11.4. Giá trị metric 0 và không có series

- `0`: một giá trị số có thể đã được đo/tính.
- Empty vector: không có series khớp query tại thời điểm đánh giá.
- `up=0`: scrape target thất bại.
- Missing `up`: có thể target không còn discovery hoặc selectors không khớp.

Không tự tạo annotation “deployment succeeded” từ một metric rỗng hoặc fallback 0. Annotation phải dựa trên event/logic có định nghĩa.

---

## 12. Tempo: annotation, span events và liên kết signals

Tempo là nguồn truy vết, không phải một hệ thống annotation event store tổng quát.

### 12.1. Trace và span event khác nhau

Một trace có thể gồm nhiều spans, mỗi span có start/end và attributes. Một **span event** có timestamp riêng, nhưng không phải cứ có span là nên tạo marker trên dashboard chính.

Nếu một span event có ý nghĩa nghiệp vụ như “configuration change applied”, có thể xây dựng một pipeline/signal chuyên dụng để biểu diễn thành event annotation; việc plugin Tempo hiện tại có hỗ trợ truy vấn annotation trực tiếp hay không cần xác minh.

### 12.2. Liên kết từ annotation sang Tempo

Một annotation deployment có thể chứa:

```text
text: "Deploy checkout-api v2.14.0"
tags: ["kind:deploy", "service:checkout-api", "env:prod"]
link: deployment run / incident timeline
```

Thông thường deployment event không có một trace ID duy nhất đại diện cho toàn bộ release. Vì vậy một click annotation có thể:

1. Mở build/deploy record.
2. Mở dashboard service detail trong khoảng gần mốc deploy.
3. Mở Loki logs để xem error spikes.
4. Từ một log row có trace ID, mới mở Tempo trace cụ thể.

Đừng lấy annotation timestamp rồi giả định có một trace tương ứng. Các traces được sampling và có retention khác nhau.

### 12.3. Trace ID là String

Nếu annotation chứa link tới một trace đã biết, giữ trace ID nguyên vẹn dưới dạng String, không Convert Number, không cắt bằng dấu ellipsis, không làm thay đổi chữ số hex hoặc leading zeros.

---

## 13. Annotation tags, labels và quy tắc AND/OR

Người dùng thường nói “lọc theo nhãn” để chỉ nhiều cơ chế khác nhau. Cần xác định **nhãn nằm ở đâu**.

### 13.1. Ba hình thức lọc

| Cấp | Ví dụ | Cơ chế |
| --- | --- | --- |
| Annotation tag | `service:checkout-api` | Grafana built-in Tags filter |
| Metric/log label | `service="checkout-api"` | PromQL/LogQL selector |
| SQL field | `service = 'checkout-api'` | SQL `WHERE` |
| Dashboard variable | `$service = checkout-api` | Nội suy vào một trong các query/filter trên |

Không có một cú pháp chung cho cả bốn.

### 13.2. Ví dụ sai thường gặp

Metric panel filter:

```promql
http_requests_total{
  environment="prod",
  service="checkout-api"
}
```

Annotation Grafana built-in tag filter:

```text
service="checkout-api"
```

Nếu annotations thực tế có tag `service:checkout-api`, biểu thức thứ hai **không phải cùng chuỗi tag**. Kết quả có thể rỗng dù event vẫn có trong Grafana.

### 13.3. AND vs OR theo tình huống

Bạn muốn cả:

```text
env:prod
service:checkout-api
kind:deploy
```

Cần semantics **AND** nếu chỉ muốn deploy checkout-api prod.

Nếu chọn **Match any**, một annotation chỉ có `kind:deploy` vẫn đủ điều kiện — có thể kéo theo mọi deployment staging và service khác.

Khi muốn **(deploy OR rollback) AND prod AND checkout**, không phải mọi ô Tags UI đều hỗ trợ biểu thức boolean có ngoặc phức tạp. Cách an toàn:

- Lọc ở nguồn SQL/LogQL với điều kiện rõ, **hoặc**
- Tạo một tag chung như `category:release-change` cho deploy/rollback, rồi dùng Match all với env/service, **hoặc**
- Chia thành hai annotation queries được lọc riêng.

Đừng suy ra UI tag input hỗ trợ biểu thức tùy ý như `(A OR B) AND C` nếu không có bằng chứng.

### 13.4. Tags phân biệt môi trường

Đặt `env:prod` và `env:staging` là hai tags khác nhau. Một event không nên có cả hai nếu đó là deployment chỉ xảy ra trong một môi trường. Các sự kiện fan-out qua nhiều môi trường nên được biểu diễn thành **events riêng theo scope** hoặc một cấu trúc có định nghĩa, tránh marker “không biết xảy ra ở đâu”.

---

## 14. Event de-duplication: một sự kiện không nên thành nhiều marker

Nguồn sự kiện có thể bị ghi lặp vì retries của CI/CD hoặc message processing theo kiểu at-least-once.

### 14.1. Ví dụ bị trùng

```text
event_id = deploy-9f31
event_time = 06:58
text = Deploy checkout-api v2.14.0
```

Nếu pipeline ghi cùng event ba lần, Grafana có thể vẽ ba markers trùng time/text hoặc một marker chứa ba entry, tùy adapter/render. Điều này **không chứng minh có ba lần deploy**.

### 14.2. Khóa định danh sự kiện

Nên có `event_id` duy nhất hoặc khóa composite:

```text
(source, external_event_id)
```

Dùng event ID để dedup ở nguồn/ingestion khi có thể. Nếu không có ID, việc dedup theo `time+text` có rủi ro gộp nhầm hai sự kiện độc lập cùng nội dung hoặc khác timestamps do retries.

### 14.3. SQL kiểm tra duplicates

```sql
SELECT
  event_id,
  COUNT(*) AS duplicate_count
FROM deployment_events
GROUP BY event_id
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC;
```

Đây là bước kiểm tra chất lượng nguồn, không phải annotation query để vẽ trực tiếp.

### 14.4. Mỗi sample Prometheus có thể không phải event

Nếu dùng Range query cho một series trạng thái firing, nhiều samples được sinh là bình thường. “Dedup” chúng theo một khoảng cố định không tự tạo chính xác alert transition. Cần **nguồn sự kiện chuyển trạng thái** đáng tin hoặc logic phát hiện transition với các giới hạn được hiểu rõ.

---

## 15. Timestamps: event time, ingestion time và hiển thị

### 15.1. Bốn thời điểm thường gặp

| Mốc | Ý nghĩa |
| --- | --- |
| `event_time` | Sự kiện thực tế xảy ra |
| `emitted_at` | Producer gửi event |
| `ingested_at` | Hệ lưu trữ nhận/ghi event |
| `query_time` | Grafana truy vấn event |

Các mốc này có thể lệch nhau. Khi phân tích nguyên nhân, **event_time** thường là thời điểm mong muốn trên biểu đồ, trừ khi mục tiêu đặc biệt là theo dõi pipeline ingestion.

### 15.2. Timezone

```text
2026-12-08T06:58:00Z
2026-12-08T13:58:00+07:00
```

Hai chuỗi là **cùng một instant**. Dashboard timezone Asia/Ho_Chi_Minh có thể hiển thị 13:58, còn UTC hiển thị 06:58.

Không tạo annotation timestamp bằng chuỗi `"2026-12-08 13:58"` không có offset nếu nguồn không quy định timezone. Một lỗi UTC/UTC+07 có thể làm annotation lệch **bảy giờ**, tạo kết luận nhân quả sai.

### 15.3. Seconds, milliseconds, nanoseconds

- SQL `timestamptz`: biểu diễn instant theo kiểu database/driver.
- Grafana HTTP Annotation API thường dùng **epoch milliseconds** cho `time` và `timeEnd`.
- Loki logs thường dùng timestamp ở độ phân giải cao nội bộ, nhưng plugin/UI cần map đúng.
- Một trường Unix seconds không tự giống Unix milliseconds.

Nếu event API trả `time=1700000000` nhưng adapter kỳ vọng milliseconds, annotation có thể nằm gần năm 1970. Đừng sửa bằng cách thay time picker mở rộng tới năm 1970; phải sửa đơn vị timestamp theo schema.

### 15.4. Time range và điều kiện kiểm chứng

Một dashboard đang ở “Last 15 minutes” lúc 14:30 không nên kỳ vọng thấy event 13:58. Đầu tiên hãy dùng một khoảng **absolute** bao phủ event đã biết, rồi mới thử relative range và refresh.

### 15.5. Annotation region và thời điểm kết thúc

Vùng chỉ có ý nghĩa khi `end > start` theo định nghĩa:

```text
started_at = 13:58
finished_at = 14:03
```

Nếu `finished_at` NULL hoặc trước start, đừng tự hiển thị một vùng âm hoặc suy đoán duration. Có thể bỏ `timeEnd` và dùng point, đồng thời báo chất lượng dữ liệu.

---

## 16. Annotation query và Query inspector/Explore

Một annotation query thường chạy ở cấp dashboard, trong khi Query inspector thường được mở từ panel. Cách xem raw query **có thể khác theo plugin/version**.

### Quy trình có căn cứ

1. Mở dashboard và xem cấu hình annotation query.
2. Xác nhận **data source**, query và tags/variables.
3. Đặt absolute time range chứa một event đã biết.
4. Chạy câu SQL/LogQL/PromQL tương đương trong **Explore** hoặc công cụ query test thích hợp.
5. Kiểm tra có event/series trả về và field schema đúng.
6. Nếu dùng annotation source Grafana, đối chiếu với annotations đã lưu và phạm vi/tags theo UI/API được phép.
7. Kiểm tra response errors (403, timeout, parse error) khác với kết quả rỗng.
8. Kiểm tra tên trường `time`, `timeend`, `text`, `tags` với plugin adapter.
9. Thử bỏ lọc một bước để biết **điều kiện nào loại event**.
10. Bật lại lọc từng bước, kiểm tra kết quả cuối trên Time series.

Không khẳng định “Query inspector panel A không có request nên annotation không được truy vấn”. Nếu annotation có request riêng, nguồn được kiểm tra phải đúng query đó.

### 16.1. Thử bóc tách filter

Một quy trình hữu ích:

```text
(1) Chỉ theo time range
    ↓
(2) Thêm environment
    ↓
(3) Thêm service
    ↓
(4) Thêm kind/event_type
    ↓
(5) Thêm tag filter / Match all
```

Ở mỗi bước, ghi số sự kiện còn lại. Nếu từ 50 events → 0 ngay khi thêm `service`, kiểm tra tên label/tag, dashboard variable và dữ liệu nguồn thay vì sửa màu marker.

### 16.2. Kiểm tra schema sau query

Một SQL query trả:

| time | text | tags |
| --- | --- | --- |
| 2026-12-08 06:58 UTC | Deploy checkout-api v2.14.0 | kind:deploy,env:prod,service:checkout-api |

Nếu query chạy được trong Explore nhưng annotation không render, còn cần kiểm tra:

- Query format/adapter dành cho annotation.
- Field `time` có đúng type/alias không.
- Tags có đúng representation adapter yêu cầu không.
- Query annotation có enable không.
- Visualization có hỗ trợ hiện marker không.

---

## 17. Phân biệt chú thích và cảnh báo trong thực hành

### 17.1. Annotation không gửi cảnh báo cho on-call

Một marker “deployment” trên dashboard giúp giải thích spike, nhưng không tự thông báo cho người trực ca. **Alert rule** có evaluation, state, threshold/condition và routing riêng.

Không nói “đã cấu hình alerting” chỉ vì đã tạo annotation query.

### 17.2. Alert không tự là root cause

Một alert `HighErrorRate` firing lúc 14:05 là tín hiệu có vấn đề ở metric/khoảng đo. Một annotation deployment lúc 13:58 tạo ngữ cảnh. Muốn xác định quan hệ:

1. So metric trước/sau deployment.
2. So scope service, region, version.
3. Xem logs và traces ở khoảng lỗi.
4. Kiểm tra những thay đổi khác diễn ra đồng thời.
5. Xem rollback/recovery có làm metric trở về bình thường không.
6. Loại trừ vấn đề telemetry hoặc time alignment.

Ngay cả khi rollback trùng lúc recovery, vẫn cần xem dữ liệu và cơ chế lỗi, không tuyên bố nhân quả chỉ bằng hai markers.

### 17.3. Alert state history và annotation query

Một số môi trường cho phép hiển thị biến động alert state trên dashboard. Khi dùng, hãy kiểm tra:

- Nguồn lịch sử là Grafana alerting, Prometheus alert state hay hệ thống ngoài?
- Một row đại diện cho **transition** hay một **sample trạng thái**?
- Phạm vi labels (alertname, service, environment).
- Timestamp fired/resolved.
- Lịch sử có retention và quyền nào?
- Khi alert thay state nhiều lần (flapping), markers thể hiện mỗi transition ra sao?

Nếu chỉ có time series `ALERTS`, đừng xem nó như một bản ghi events fired/resolved hoàn chỉnh.

---

## 18. Liên kết từ annotation sang các tín hiệu

Một annotation tốt không chỉ có chữ mà còn giúp **điều hướng có ngữ cảnh**.

### 18.1. Deployment annotation nên dẫn đến đâu?

- Build/deploy pipeline run.
- Release commit/change log.
- Dashboard service detail với same service/environment.
- Logs trong cùng khoảng thời gian.
- Incident ticket nếu có.

### 18.2. Truyền time range đúng

Một deployment lúc 13:58 có thể cần xem metrics/logs 13:45–14:30. Không dùng một timestamp đơn lẻ làm toàn bộ window nếu dashboard đích cần from/to.

Tùy tính năng link:

- Giữ **current dashboard time range**.
- Truyền biến service/region/environment.
- Đặt custom window quanh event bằng cơ chế được hỗ trợ ở đích.
- Dùng timestamp có timezone hoặc epoch đúng đơn vị.

### 18.3. Không lấy metadata sai từ panel metric

Nếu dashboard variable `service=All` nhưng annotation tương ứng checkout-api, một link gắn vào annotation cần lấy **service của event**, không mặc định All. Nếu plugin không hỗ trợ nội suy tag event thành URL dynamic, dùng link đã được tạo từ event source hoặc một trang detail nhận event ID.

### 18.4. Quy tắc bảo mật URL

Không nhúng access token, secret, email người dùng hoặc dữ liệu nhạy cảm vào annotation text/tags/URL; URL có thể xuất hiện trong browser history, access logs và thông báo chia sẻ. Link phải tuân thủ quyền của backend đích.

---

## 19. Phân quyền và đa tenant

Annotations có thể làm lộ:

- Tên các dịch vụ chưa công khai.
- Thời điểm phát hành phiên bản.
- Sự cố và thời gian phục hồi.
- Tên nhóm chịu trách nhiệm.
- Liên kết nội bộ CI/CD.

Nếu nhiều teams/tenants dùng cùng Grafana, cần kiểm tra ba tầng:

1. **Dashboard/folder access**: ai được xem dashboard?
2. **Annotation source access**: ai được xem/tạo/sửa annotations đã lưu?
3. **Data source/backend permissions**: query SQL/Loki/Prometheus có bị giới hạn tenant đúng không?

### 19.1. UI tag filter không phải security boundary

Một người có quyền query dữ liệu ở backend có thể có cách truy vấn khác ngoài annotation UI. Nếu dữ liệu không được phép xem, phải chặn ở nguồn/role/tenant, không chỉ bỏ tag `team:finance` khỏi bộ lọc hiển thị.

### 19.2. Tài khoản dùng cho SQL query

Nếu annotation query đọc database triển khai:

- Dùng read-only credentials.
- Giới hạn schema/tables được đọc.
- Không đưa secrets vào query text/dashboard JSON.
- Sử dụng query parameterization/escaping đúng plugin.
- Không cho biến dashboard trực tiếp chèn cú pháp SQL tùy ý.

### 19.3. HTTP API annotations

Nếu pipeline CI/CD tạo annotation qua Grafana API, cần service account/token có scope phù hợp, bảo quản token trong secret manager và tránh ghi token vào log/link. Bài này tập trung vào **lấy annotation bằng query**; API push là một phương án nguồn khác, không thay thế việc kiểm tra quyền và chất lượng event.

---

## 20. Provisioning và thay đổi giữa phiên bản Grafana

Dashboard có thể được provision bằng JSON/IaC. Annotation queries là một phần cấu hình dashboard và có thể gồm data source UID, query model, enable/hidden flags, màu, tên, filters và các thông số riêng plugin.

### 20.1. Vì sao không nên tự viết schema JSON theo suy đoán?

Tên trường/phiên bản model của annotation query có thể khác nhau giữa:

- Grafana versions.
- Classic dashboards và các trải nghiệm dashboard/layout mới.
- Built-in Grafana datasource và PostgreSQL/Loki/Prometheus.
- Plugin-specific query formats.
- Export/import migrations.

Cách chắc chắn:

1. Cấu hình annotation query bằng **UI của Grafana phiên bản đích**.
2. Chạy thử ít nhất một event đúng và một event không khớp filter.
3. Export dashboard JSON.
4. Review phần annotation/data source UIDs.
5. Commit version control.
6. Apply tới staging.
7. Mở dashboard bằng quyền người xem thường và xác minh time/tags/render.
8. Deploy production, có rollback nếu query/schema thay đổi.

### 20.2. Contract nên lưu cùng dashboard

Ví dụ ghi trong mô tả/runbook:

```yaml
annotation_contract:
  source: deployment_events
  event_time: started_at_utc
  point_or_region: point
  tags:
    - kind:deploy
    - env:prod
    - service:checkout-api
  uniqueness_key: event_id
  refresh_expectation: within_5_minutes
  display_scope: matching_environment_and_service
  sensitive_data_allowed: false
```

Đây là **tài liệu contract minh họa**, không phải Grafana provisioning schema có thể import.

### 20.3. Cảnh báo về data source UID

Một dashboard chuyển từ staging sang production có thể tham chiếu data source UID không tồn tại hoặc trỏ nhầm backend. Khi marker biến mất sau import, kiểm tra UID, quyền và query model trước khi nghi ngờ nguồn events không có dữ liệu.

---

## 21. Hiệu năng và khả năng đọc dashboard

### 21.1. Quá nhiều markers cũng là một sự cố UX

Nếu một annotation query trả 10.000 events trong 24 giờ, Time series có thể rối hoặc khó click. Thay vì vẽ từng log error:

- Giới hạn loại event có ý nghĩa.
- Lọc environment/service tại nguồn.
- Chọn tags rõ ràng.
- Chỉ hiển thị các annotation queries thực sự cần thiết.
- Dùng dashboard detail hoặc logs Explore cho sự kiện chi tiết.
- Tùy plugin, giới hạn số kết quả được hỗ trợ và kiểm tra không làm mất các sự kiện quan trọng.

### 21.2. Chọn loại sự kiện theo tầng

| Dashboard | Loại annotation nên ưu tiên |
| --- | --- |
| Service Overview | Deployment, rollback, incident start/end |
| Kubernetes Cluster | Cluster upgrade, node changes, maintenance |
| Database Dashboard | Schema migration, failover, backup, maintenance |
| API Latency | Release/config changes, feature flag rollout |
| Incident Timeline | Alert transitions, mitigation actions, rollback |
| Team Detail | Events của team và services liên quan |

Không cố dùng một annotation query chung cho mọi dashboard mà bỏ qua service/tenant scope.

### 21.3. Query annotation có thể tốn tài nguyên

Lấy sự kiện từ SQL/logs có thể bị ảnh hưởng bởi:

- Time range dài.
- Query thiếu index/partition filter.
- Không lọc environment/service trước khi tải.
- Loki query quét quá nhiều streams.
- Query variables chọn All rồi mở rộng tất cả.
- Backend/event store ingestion delay.

Nên tối ưu tại source (indexed timestamp, filters, limit hợp lý), đồng thời bảo toàn event quality.

### 21.4. Lấy thiếu vì limit

Một datasource/plugin có thể giới hạn số rows trả về. Nếu annotation query chỉ lấy N sự kiện mới nhất nhưng mục tiêu là xem cả cửa sổ lịch sử, các events cũ có thể không hiện.

Cần phân biệt **thiếu do query limit** với **thiếu ở nguồn**. Khi dùng LIMIT, có tiêu chí chọn rõ và kiểm tra time window.

---

## 22. Case study 1 — Deployment staging xuất hiện trên production

### Bối cảnh

Dashboard checkout-api production cho thấy marker “Deploy checkout-api v2.15.0-rc”, trong khi thực tế đó là build staging.

### Nguyên nhân

Annotation query chỉ lọc `service=checkout-api`, không lọc environment; hoặc filter Tags dùng **Match any** cho `kind:deploy` và `env:prod` nên vẫn lấy staging deployment có tag deploy.

### Chẩn đoán

1. Xem query annotation/source.
2. Xem text, tags của marker lạ.
3. Xác minh event source: `environment=staging`.
4. Kiểm tra Match any/all nếu là Grafana annotations.
5. Nếu là SQL/Loki, thêm điều kiện `environment=prod` tại nguồn.
6. Đối chiếu với metric panel: prod cùng scope.
7. Thử cố ý tạo một event staging, đảm bảo không xuất hiện trên prod.

### Kết luận an toàn

“Marker staging nằm cạnh metric production vì bộ lọc annotation thiếu ràng buộc môi trường. Chưa có bằng chứng staging deployment tác động tới lỗi production.”

---

## 23. Case study 2 — Không thấy deployment dù event đã có

### Bối cảnh

CI/CD ghi nhận deployment checkout-api thành công lúc 13:58 UTC+07. Dashboard không có marker.

### Các khả năng cần tách

- Dashboard time range không bao phủ event.
- Event_time được lưu UTC nhưng người vận hành nhầm timezone.
- Annotation query bị disable.
- Data source UID/permission sai.
- Tags `service:checkout` khác `service:checkout-api`.
- SQL query dùng `WHERE started_at` ngoài khoảng.
- Grafana annotation built-in query chỉ lấy annotations gắn dashboard khác.
- Query chạy đúng nhưng `time` trả String không được adapter nhận.
- Plugin không hỗ trợ annotation query ở format hiện tại.

### Quy trình

1. Chọn absolute range bao phủ thời gian theo UTC.
2. Query event tại source; xác minh event ID/time/text/tags.
3. Bỏ filters từng bước.
4. Kiểm tra adapter mapping.
5. Xem marker trong Time series hỗ trợ annotations.
6. Sau khi marker xuất hiện, bật lại filters và xác nhận loại đúng những event không liên quan.

---

## 24. Case study 3 — Hàng trăm markers của một alert firing

### Bối cảnh

Một dashboard đưa `ALERTS{alertname="HighErrorRate",alertstate="firing"}` vào annotation query. Alert firing trong 20 phút và biểu đồ hiển thị dày các markers mỗi 30 giây.

### Phân tích

Series `ALERTS` chứa **samples trạng thái** qua thời gian, không nhất thiết là một event “alert entered firing”. Nếu mỗi sample tạo annotation, một incident có thể thành hàng chục markers.

### Khắc phục

- Xác định mục tiêu: muốn vẽ **khoảng trạng thái firing** hay **mốc firing/resolved**?
- Dùng nguồn alert state history/event transitions thích hợp khi có.
- Nếu chỉ có metric, tránh mô tả nó như một audit log fired/resolved chính xác.
- Không tùy tiện giảm step rồi gọi các markers còn lại là event transitions.
- Đối chiếu các mốc với logs/alert history.

### Bài học

**Time series trạng thái khác event log chuyển trạng thái.**

---

## 25. Case study 4 — Maintenance region không hiện khi bắt đầu trước range

### Bối cảnh

Maintenance database từ 09:50 đến 10:20. Dashboard đang xem 10:00–10:10, nhưng annotation query lọc `$__timeFilter(started_at)` và không trả row.

### Chẩn đoán

Đây là lỗi **lọc theo điểm bắt đầu**, không phải event không tồn tại.

### Sửa

- Đối với point annotations: lọc start trong range phù hợp.
- Đối với **region annotations**: xét **overlap** giữa `[event.start,event.end]` và `[range.start,range.end]`.
- Kiểm tra adapter có hỗ trợ timeEnd và cách xử lý start ngoài range.
- Xử lý region còn mở một cách tường minh.
- Test maintenance bắt đầu trước, kết thúc sau time range.

### Bài học

**Chọn query predicate theo loại annotation: point hay vùng.**

---

## 26. Case study 5 — Annotation xuất hiện lệch sáu phút

### Bối cảnh

Deployment thật diễn ra 13:58, Loki annotation lại hiện 14:04. Người trực ca nghĩ deployment xảy ra **sau** spike lỗi 14:00 nên loại bỏ giả thuyết ảnh hưởng của release.

### Điều tra

1. Đối chiếu `event_time` trong JSON với timestamp Loki entry.
2. Kiểm tra pipeline có dùng thời gian ingest 14:04 làm log timestamp không.
3. Kiểm tra timezone và epoch đơn vị.
4. Xác nhận data source annotation adapter chọn timestamp nào.
5. Nếu cần, sửa ingest timestamp hoặc chuyển nguồn annotation sang event store có timestamp đúng.

### Bài học

**Sai lệch thời gian marker có thể đảo ngược nhận định thứ tự sự kiện.**

---

## 27. Case study 6 — Trùng annotation do retry của CI/CD

### Bối cảnh

CI/CD gửi cùng deployment event ba lần vì retry. Dashboard có ba markers cùng thời điểm, đội vận hành tưởng đã deploy ba lần.

### Chẩn đoán

- So event IDs trong nguồn.
- Đếm số lần event ID xuất hiện.
- Kiểm tra pipeline idempotency.
- Đối chiếu số deployment executions thật.

### Sửa

- Áp cơ chế dedup/upsert theo `event_id` tại nguồn khi thiết kế cho phép.
- Tránh `COUNT(*)` log events như deployment count nếu một event có retries.
- Thêm source/run ID trong metadata phục vụ audit.

### Bài học

**Số markers không tự là số sự kiện thực.**

---

## 28. Case study 7 — Annotation query lỗi quyền nhưng dashboard báo “không có thay đổi”

### Bối cảnh

Người quản trị thấy các markers triển khai, người xem read-only không thấy. Họ kết luận production không có deployment mới.

### Kiểm tra

1. Hai người có mở cùng dashboard UID/time range/variables không?
2. Nguồn Grafana annotations có quyền xem theo phạm vi không?
3. SQL/Loki datasource có chạy dưới credentials/tenant nào?
4. Query annotation có bị từ chối 403 hoặc có error khác không?
5. Data source UID giữa staging/prod có bị mismatch không?

### Kết luận

“Không nhìn thấy annotation vì không truy xuất được nguồn” **khác** “nguồn trả một tập events rỗng”. Phải xử lý quyền theo chính sách, không coi nó là trạng thái healthy.

---

## 29. Case study 8 — Event đúng service nhưng filter text sai tag

### Bối cảnh

Source chứa text `“Deploy checkout-api v2.14.0”` và tag `kind:deploy`. Dashboard lọc `service:checkout-api` nên không thấy marker.

### Phân tích

Tên service chỉ xuất hiện **trong text**, không nằm ở tags. Lọc theo tag không thực hiện full-text search.

### Sửa

1. Bổ sung metadata tag `service:checkout-api` lúc tạo event.
2. Hoặc lọc theo structured field service ở SQL/LogQL.
3. Chuẩn hóa dữ liệu cũ nếu cần cho dashboard lịch sử.
4. Kiểm thử một event cùng text nhưng service khác để bảo đảm không false-positive.

### Bài học

**Text mô tả không thay thế schema tags/labels.**

---

## 30. Bài thực hành A — Annotation tags và Match all

**Chuẩn bị:** Dùng một dashboard thử nghiệm và vài annotations trong Grafana, có tags đúng như bộ dữ liệu ở phần 4.

**Nhiệm vụ:**

1. Thêm query nguồn Grafana annotations.
2. Lọc `env:prod` và `service:checkout-api`.
3. Ghi số markers trong hai chế độ Match all/Match any nếu UI có tùy chọn này.
4. So với tập expected #1, #4, #5.
5. Thêm `kind:deploy`; xác nhận chỉ còn #1 nếu AND.
6. Xem text/tags của những sự kiện bị loại.
7. Đổi time range cho event rơi ngoài cửa sổ, quan sát kết quả.

**Tiêu chí đạt:** Giải thích vì sao OR kéo thêm staging/deployment khác và vì sao tag filter không tìm theo substring trong text.

---

## 31. Bài thực hành B — SQL annotation từ CI/CD

**Chuẩn bị:** Một bảng `deployment_events` hoặc dataset staging có thể đọc bằng PostgreSQL data source, với timestamp, environment, service, version.

**Nhiệm vụ:**

1. Chạy SQL query trong Explore, ghi time/text/tags.
2. Thêm annotation query nếu PostgreSQL datasource/plugin hỗ trợ.
3. Chọn absolute range chứa sự kiện.
4. Lọc environment prod rồi service checkout-api.
5. Xác nhận staging deployment không xuất hiện.
6. Kiểm tra một event thiếu tags.
7. Thử một field `time` có sai timezone để nhận ra marker lệch.
8. Sửa query ở nguồn, kiểm tra lại marker.

**Tiêu chí đạt:** Annotation lấy đúng event từ SQL, không chỉ là một dòng trong Table query.

---

## 32. Bài thực hành C — Loki log event và nhãn

**Chuẩn bị:** Loki có log stream sự kiện CI/CD với JSON event_type, service và environment.

**Nhiệm vụ:**

1. Chạy LogQL để lấy tất cả deployment log events trong cửa sổ.
2. Lọc theo environment ở stream label.
3. Lọc theo event_type/service ở JSON fields.
4. Xác nhận event time và Loki entry time.
5. Dùng annotation query nếu plugin hỗ trợ, xem các markers.
6. Thêm một log error thông thường; xác nhận không được coi là deploy annotation.
7. Thử query rộng để quan sát nguy cơ marker overload.

**Tiêu chí đạt:** Phân biệt Loki stream label với extracted fields và annotation tags; không biến tất cả log lines thành markers.

---

## 33. Bài thực hành D — Alert state samples khác events

**Chuẩn bị:** Hệ thống thử nghiệm có alert state sample series hoặc bản ghi alert transition history theo chính sách.

**Nhiệm vụ:**

1. Chạy PromQL `ALERTS{alertstate="firing"}` trong cửa sổ có trạng thái firing.
2. Quan sát có bao nhiêu samples.
3. Giải thích vì sao nhiều samples không đồng nghĩa nhiều lần alert fired.
4. Nếu có nguồn transition history, đối chiếu số lần fired/resolved.
5. Thiết kế annotations cho những mốc transition nếu tính năng nguồn hỗ trợ.
6. Đặt description làm rõ nguồn dữ liệu annotation.

**Tiêu chí đạt:** Không xem sample trạng thái là event duy nhất; không khẳng định annotation tự tạo notification.

---

## 34. Bài thực hành E — Vùng thời gian và overlap

**Chuẩn bị:** Maintenance window 09:50–10:20, dashboard range 10:00–10:10.

**Nhiệm vụ:**

1. Thử filter theo `started_at` trong range; ghi kết quả.
2. Thử điều kiện overlap với `finished_at`.
3. Kiểm tra region annotation schema và rendering.
4. Thử event kết thúc trước range, đảm bảo không xuất hiện.
5. Thử event bắt đầu sau range, đảm bảo không xuất hiện.
6. Thử event chưa biết finish; quyết định dùng point hay open-region policy.

**Tiêu chí đạt:** Không loại nhầm vùng vẫn đang diễn ra chỉ vì start ngoài màn hình.

---

## 35. Bài thực hành F — Dashboard variables và All

**Chuẩn bị:** Dashboard có variables `environment` và `service`, có query annotations từ SQL hoặc Loki.

**Nhiệm vụ:**

1. Chọn một service và một environment.
2. Kiểm tra query text đã nội suy.
3. Chọn nhiều services.
4. Chọn All với custom all value nếu có.
5. Xác nhận query annotation vẫn trả đúng tập events.
6. So với metric panel filter scope.
7. Thử service không có event; phân biệt query rỗng với query lỗi.
8. Lưu dashboard và kiểm thử read-only role.

**Tiêu chí đạt:** Không dùng cùng syntax interpolation cho SQL, PromQL, LogQL và Tags khi ngữ nghĩa khác nhau.

---

## 36. Bài tập tự kiểm tra

### Câu 1 — Định nghĩa

Annotation có vai trò gì trong Grafana? Có tự gửi alert notifications không?

### Câu 2 — Point và region

Deployment bắt đầu 13:58, kết thúc 14:03. Khi nào nên dùng point, khi nào dùng region?

### Câu 3 — Source

Một annotation được tạo trong Grafana với tags `kind:deploy` và `env:prod`. Nó có tự trở thành label của mọi Prometheus series không?

### Câu 4 — Match any

Bạn lọc annotations bằng hai tags `kind:deploy` và `env:prod`, bật Match any. Có thể xuất hiện những loại events nào ngoài deploy prod?

### Câu 5 — Match all

Event có tags `kind:deploy,env:prod,service:checkout-api`. Filter theo cả ba tags với AND có khớp không?

### Câu 6 — Tag vs text

Text ghi “checkout-api deployed” nhưng tags chỉ có `kind:deploy`. Filter theo `service:checkout-api` có chắc thấy event không?

### Câu 7 — Label matcher

Prometheus có label `service="checkout-api"`. Cú pháp này có thể dùng nguyên như một tag string của Grafana built-in annotation filter không?

### Câu 8 — SQL

Một bảng có columns `started_at,service,environment`. Nếu muốn lọc service, nên đưa điều kiện vào `WHERE` hay lọc substring trong annotation text?

### Câu 9 — Tags output

SQL query trả cột `service` nhưng không có cột/mapping `tags`. Có chắc annotation tự có tag `service:checkout-api` không?

### Câu 10 — Time range

Event lúc 13:58, dashboard “Last 15 minutes” vào 14:30. Không thấy marker có đủ bằng chứng event không tồn tại không?

### Câu 11 — Timezone

`2026-12-08T06:58:00Z` và `2026-12-08T13:58:00+07:00` có cùng instant không?

### Câu 12 — Epoch

Một API dùng epoch milliseconds nhưng client gửi epoch seconds. Marker có thể sai thế nào?

### Câu 13 — Region overlap

Maintenance từ 09:50 đến 10:20, dashboard xem 10:00–10:10. Vì sao filter chỉ theo `$__timeFilter(started_at)` có thể làm event mất?

### Câu 14 — Prometheus

`ALERTS{alertstate="firing"}` trả một sample mỗi 30 giây trong 20 phút. Có thể đếm samples thành số lần alert fired không?

### Câu 15 — Deployment generation

`changes(kube_deployment_status_observed_generation[5m]) > 0` có chứng minh chính xác lúc rollout thành công không?

### Câu 16 — Loki

JSON log có `event_type="deploy"`, stream label có `environment="prod"`. Cần lọc thế nào để chỉ lấy checkout-api deploy prod?

### Câu 17 — Loki timestamp

Producer ghi event_time 13:58 nhưng log entry timestamp là 14:04. Annotation adapter dùng entry timestamp; marker ở đâu và nguy hiểm gì?

### Câu 18 — Duplicate

CI/CD retry ghi cùng `event_id` ba lần. Số markers có bằng số deployments thật không?

### Câu 19 — 403

Query annotation bị HTTP 403. Có thể tuyên bố “không có deployment” không?

### Câu 20 — Security

Tag filter `team:checkout` có thay thế quyền đọc SQL/Loki theo tenant không?

### Câu 21 — Variable All

`service=All` có custom all value `.*`. Có thể đưa trực tiếp `IN ('.*')` vào SQL và mong khớp mọi service không?

### Câu 22 — Alert

Annotation một deployment trước spike đã chứng minh deployment gây ra spike chưa?

### Câu 23 — Logs và traces

Một annotation deployment có timestamp. Có chắc có một trace ID duy nhất tương ứng để mở Tempo không?

### Câu 24 — Data source UID

Sau import dashboard, annotations biến mất. Source UID ở dashboard không tồn tại trong môi trường mới. Bạn nên làm gì?

### Câu 25 — SQL timeEnd

Một region event có `finished_at = NULL`. Có nên tự vẽ vùng kết thúc tại hiện tại và khẳng định event còn diễn ra không?

### Câu 26 — Raw schema

PostgreSQL query trả rows có `time`, `text` và `tags`, nhưng Grafana không hiện marker. Cần kiểm tra gì tiếp?

### Câu 27 — Lượng marker

LogQL trả 30.000 dòng chứa “error” trong một giờ. Có nên vẽ mỗi dòng thành một annotation trên dashboard overview?

### Câu 28 — Scope

Metric panel filter prod, annotation query trả cả prod/staging. Rủi ro là gì?

### Câu 29 — Ràng buộc lọc

Bạn muốn `(deploy OR rollback) AND prod AND checkout` nhưng UI Tags chỉ có Match any/all đơn giản. Giải pháp khả thi?

### Câu 30 — Kiểm chứng

Một dashboard không thấy marker. Hãy nêu trình tự kiểm tra từ thời gian và nguồn tới schema, filter, rendering và quyền.

---

## 37. Đáp án tham khảo

1. Annotation đánh dấu sự kiện hoặc vùng thời gian để cung cấp ngữ cảnh. **Không tự tạo alert rule hoặc gửi notification**.
2. Point khi muốn đánh dấu lúc bắt đầu; region khi cần thể hiện toàn bộ duration và có start/end đáng tin.
3. Không. Annotation tags và Prometheus labels là metadata của hai hệ thống khác nhau.
4. Có thể gồm staging deploy (khớp kind) hoặc config prod (khớp env), ngoài deploy prod.
5. Có. Event có đủ ba tags; điều kiện AND được đáp ứng.
6. Không. Text không tự tạo tag `service:checkout-api`.
7. Không mặc định. Prometheus label matcher khác literal annotation tag; cần map theo schema.
8. Lọc bằng `WHERE service = ...` hoặc query structured field; text substring không bảo đảm đúng identity.
9. Không. Cần mapping/trường tags phù hợp với plugin, hoặc lọc ngay tại SQL.
10. Không. Event nằm ngoài relative time range. Chọn absolute range có chứa event để kiểm tra.
11. Có. 06:58 UTC = 13:58 UTC+07 cùng instant.
12. Marker có thể rơi gần năm 1970 hoặc thời điểm sai do thiếu hệ số 1000.
13. Bởi started_at=09:50 ngoài khoảng, dù region vẫn overlap cửa sổ 10:00–10:10. Phải xét overlap theo start/end.
14. Không. Samples biểu diễn trạng thái qua thời gian, không phải từng sự kiện fired.
15. Không. Đó là tín hiệu metric có thay đổi observed generation trong cửa sổ; không phải audit event rollout completed.
16. Chọn stream label `environment="prod"`, parse JSON và lọc `event_type="deploy"`, `service="checkout-api"`; kiểm tra timestamp.
17. Marker ở 14:04 nếu adapter dùng entry time; có thể đảo thứ tự sự kiện so với spike 14:00, gây suy luận nguyên nhân sai.
18. Không. Retry có thể tạo duplicate markers; dùng event_id/idempotency và kiểm tra nguồn.
19. Không. 403 là lỗi quyền/truy cập; không thể suy luận nguồn rỗng.
20. Không. Tag filter là thao tác lọc, không phải authorization boundary.
21. Không. `'.*'` là literal SQL string, không phải match all. Cần xử lý All theo hợp đồng query/variable riêng.
22. Chưa. Cần đối chiếu metrics, logs, traces, phạm vi, những thay đổi khác và hậu quả rollback.
23. Không. Deployment không đồng nghĩa một trace; dùng link tới CI/CD/logs/metrics rồi mở trace cụ thể khi có ID.
24. Kiểm tra/cập nhật data source UID, permissions, plugin query model trong môi trường mới; test staging trước khi deploy.
25. Không mặc định. Cần quy ước open event rõ; có thể hiển thị point hoặc region còn mở khi nguồn xác nhận.
26. Kiểm tra annotation query editor/adapter, alias/type của time, format tags, enable flag, time range, panel hỗ trợ annotation, query errors và plugin.
27. Không nên. Quá nhiều markers gây nhiễu; dùng Logs panel/Explore và chỉ annotate các events có ý nghĩa.
28. Marker staging có thể bị hiểu là thay đổi production, dẫn tới điều tra sai. Lọc environment đồng nhất với metric panel.
29. Lọc tại SQL/LogQL bằng điều kiện boolean rõ, tạo tag chung `category:release-change` hoặc chia thành hai annotation queries.
30. Kiểm tra absolute time range/timezone → event source → query errors/data source UID → schema time/text/tags → filters/variables/tags scope → enable/visualization → quyền và source freshness.

---

## 38. Bảng xử lý sự cố nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hành động ưu tiên |
| --- | --- | --- |
| Không có markers | Time range không chứa event | Mở absolute range đã biết |
| Không có markers nhưng SQL có rows | Sai adapter/schema time, annotation query disabled | Kiểm tra field mapping và enable |
| Chỉ người quản trị thấy marker | Quyền source/tenant/dashboard khác nhau | Kiểm tra 403/role đúng chính sách |
| Marker staging ở panel prod | Thiếu environment filter | Thêm filter và tag env |
| Match any trả quá nhiều marker | OR thay vì AND | Kiểm tra Match all; lọc ở nguồn |
| Event có trong text nhưng tag filter không khớp | Không có annotation tag cần tìm | Tạo tags chuẩn hoặc lọc structured field |
| Event bị lặp ba lần | Retry/at-least-once ingestion | Dedup theo event ID |
| Alert firing có marker mỗi step | State samples bị dùng như events | Dùng transition history/event source |
| Region maintenance không hiện | Chỉ filter started_at | Query overlap start/end |
| Marker lệch 7 giờ | Sai timezone/offset | Chuẩn hóa ISO UTC/timestamptz |
| Marker lệch nhiều năm | Nhầm epoch seconds/ms | Sửa scale timestamp |
| Marker nằm sau spike dù event trước spike | Dùng ingestion timestamp | Kiểm tra producer/entry timestamp |
| Loki query chạy ở Explore nhưng không render | Plugin annotation adapter/field mapping khác | Kiểm tra annotation query mode |
| Chỉ thiếu một service | Labels/tags/variables không khớp | Bóc tách filter theo từng bước |
| All biến thành không có annotations ở SQL | `IN ('.*')` literal | Thiết kế xử lý All đúng |
| Marker không có link cần thiết | Event thiếu ID/link metadata | Bổ sung event schema/link được phép |
| Marker chứa secrets | Text/tags/URL đưa dữ liệu nhạy cảm | Xóa dữ liệu nhạy cảm khỏi luồng |
| Nguồn đổi field names | Provisioned query/schema cũ | Audit alias và staging validation |
| Dashboard chậm do annotations | Quá nhiều events/query rộng | Lọc tại nguồn và giới hạn hợp lý |
| Annotation query lỗi timeout | Backend/SQL/Loki quá tải | Tối ưu query, indexes và scope |
| Marker xuất hiện ở dashboard khác | Scope built-in/global không như dự kiến | Kiểm tra source query và dashboard scope |

---

## 39. Checklist trước khi xuất bản dashboard có annotations

- [ ] Đã xác định **mục đích của annotations**: deploy, rollback, incident, maintenance hoặc alert transitions.
- [ ] Đã phân biệt annotation **point** và **region**.
- [ ] Đã chọn **nguồn sự kiện** phù hợp, không nhầm metric samples với event log.
- [ ] Đã kiểm tra data source plugin thực sự hỗ trợ **annotation query**.
- [ ] Đã xác định schema time/text/tags/timeEnd theo adapter.
- [ ] Timestamp có timezone rõ; epoch scale đúng.
- [ ] Event time không bị thay bằng ingest time ngoài ý muốn.
- [ ] Một event có ID hoặc quy tắc dedup đáng tin.
- [ ] Tags có vocabulary chuẩn: `kind`, `env`, `service`, `region`.
- [ ] Đã phân biệt annotation tags với metric/log labels và SQL fields.
- [ ] Đã kiểm tra semantics **Match all/Match any** bằng dữ liệu mẫu.
- [ ] Với điều kiện phức tạp, đã lọc tại nguồn hoặc chia annotation queries hợp lý.
- [ ] Annotation query và metric panel có cùng environment/service/region scope khi mục tiêu yêu cầu.
- [ ] Multi-select và All variables đã được thử trên từng loại datasource.
- [ ] Đã thử ít nhất một sự kiện **khớp** và một sự kiện **không khớp** filter.
- [ ] Đã mở absolute time range chứa event đã biết.
- [ ] Với region, đã kiểm tra overlap khi start nằm ngoài range.
- [ ] Đã kiểm tra missing end/null, end trước start.
- [ ] Đã xác minh annotations không bị render thành marker lặp cho từng sample của một trạng thái.
- [ ] Đã phân biệt zero, empty query result, missing telemetry và query error.
- [ ] Đã kiểm tra source query trong Explore/editor và xem errors.
- [ ] Đã xác minh màu/enable/visibility ở dashboard và visualization.
- [ ] Đã kiểm tra annotation text/tags khi hover/click.
- [ ] Đã thêm drill-down link tới deploy log/runbook/metrics khi phù hợp.
- [ ] Links truyền time range, service/tenant và trace ID đúng.
- [ ] Annotation không chứa secrets/PII.
- [ ] Dashboard và data source permissions được áp đúng, không dựa vào tag filter như security.
- [ ] Query đủ hiệu quả khi time range dài hoặc chọn All.
- [ ] Sau thay đổi plugin/version, đã kiểm tra schema và behavior ở staging.
- [ ] Provisioning JSON/datasource UID và filter rules có version control.
- [ ] Người xem hiểu rằng **annotation tạo ngữ cảnh, không chứng minh nhân quả**.

---

## 40. Tổng kết và tài liệu tham khảo

Để **lấy annotation từ nguồn truy vấn và lọc theo nhãn** hiệu quả, hãy đi theo một chuỗi quyết định:

1. **Chọn đúng sự kiện.** Deployment, rollback, maintenance và alert transitions là các events có ý nghĩa; metric samples liên tục hoặc mọi log error không tự là annotations tốt.
2. **Chuẩn hóa sự kiện.** Biết event time, point/region, text, tags, scope, unique ID và độ tin cậy của nguồn.
3. **Truy vấn đúng source/plugin.** Grafana built-in annotation source dùng tag filters; SQL/Loki/Prometheus dùng query syntax và adapter riêng. Không trộn cú pháp tags với labels.
4. **Lọc đúng ngữ nghĩa.** Hiểu Match any (OR), Match all (AND), dashboard variables, custom All, environment/service scope và các giới hạn của UI.
5. **Xác minh đến tận marker.** Dùng absolute range, so event nguồn với query response, schema và render, rồi kiểm tra hover/click và quyền truy cập.
6. **Điều tra chứ không vội kết luận.** Đặt annotation cạnh metrics, logs, traces để hình thành giả thuyết về sự cố; xác nhận nguyên nhân bằng bằng chứng độc lập.

Một dashboard tốt không đơn thuần có nhiều đường dọc, mà có **đúng những markers cần thiết, đúng thời gian, đúng service, đúng môi trường và có đường đi tới bằng chứng**.

Tài liệu chính thức để tra cứu theo phiên bản triển khai:

- [Grafana — Annotate visualizations](https://grafana.com/docs/grafana/latest/dashboards/annotations/)
- [Grafana — Add or query annotations](https://grafana.com/docs/grafana/latest/dashboards/annotations/#add-an-annotation-query)
- [Grafana — Annotations HTTP API](https://grafana.com/docs/grafana/latest/developers/http_api/annotations/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Variable syntax and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/)
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/)
- [Grafana — PostgreSQL query editor](https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [PostgreSQL — Date/time functions and operators](https://www.postgresql.org/docs/current/functions-datetime.html)
