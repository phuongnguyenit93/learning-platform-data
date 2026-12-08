# Phân biệt chú thích điểm với vùng thời gian

Một dashboard Grafana hiển thị tỷ lệ lỗi HTTP 5xx của dịch vụ `checkout` tăng sau khi triển khai phiên bản mới. Người trực cần ghi lại: **09:10 UTC** bắt đầu deploy, **09:15–10:05 UTC** là khoảng ảnh hưởng tới người dùng, **09:52 UTC** thực hiện rollback và **10:05 UTC** xác nhận hết ảnh hưởng. Nếu đặt tất cả thành vạch dọc, người xem không thấy khoảng ảnh hưởng. Nếu tô toàn bộ 09:10–10:05 và gọi là cửa sổ deploy, người xem dễ tưởng rollout kéo dài 55 phút. Phải phân biệt hai loại chú thích theo **ngữ nghĩa thời gian**.

Bài thuộc chương **Chú thích và cảnh báo** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

**Chú thích điểm (point annotation)** trả lời: “Một sự kiện xảy ra lúc nào?”. **Chú thích vùng thời gian (region annotation)** trả lời: “Một sự kiện hoặc trạng thái kéo dài từ khi nào đến khi nào?”.

> **Lưu ý:** Annotation cung cấp ngữ cảnh, **không tự chứng minh nguyên nhân**. Deploy trước khi lỗi tăng là một mối tương quan thời gian đáng điều tra, không phải bằng chứng deploy gây lỗi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt point annotation và region annotation bằng **mốc thời gian, hình thức hiển thị và ý nghĩa vận hành**.
2. Chọn đúng loại cho deploy, rollback, maintenance, outage, incident và alert state transition.
3. Tạo point thủ công bằng **Ctrl/Cmd + click** và region thủ công bằng **Ctrl/Cmd + click-drag** trên panel được hỗ trợ.
4. Phân biệt **region một lần** với **Time regions lặp theo lịch**.
5. Hiểu các trường `time`, `timeEnd`, `text`, `tags`, `dashboardUID` và `panelId` trong dữ liệu annotation/API.
6. Sử dụng **built-in annotation query**, annotation query lấy dữ liệu từ nguồn, và hiểu giới hạn khi tạo qua HTTP API.
7. Phân biệt annotations với **Grafana Alerting rules, notification policies, alert state history, silence/mute và incident records**.
8. Đọc đúng timestamp **Unix milliseconds/seconds**, UTC/local timezone, khoảng xem và trường hợp event bắt đầu trước khung xem.
9. Giới hạn annotation theo **tags, service, environment, dashboard/panel** và hiểu quyền truy cập.
10. Liên kết mốc sự kiện với **Prometheus metrics, Loki logs và Tempo traces** mà không suy đoán quá mức.
11. Điều tra marker sai/mất/nhân đôi bằng **Explore, Query inspector, annotation query controls và kiểm tra nguồn**.
12. Nghiệm thu sau **Save/reload, thay dashboard variables và provisioning**.

## 2. Point và region khác nhau ở đâu?

| Tiêu chí | Point annotation | Region annotation |
|---|---|---|
| Số mốc thời gian | **Một** mốc `t` | **Hai** mốc `t_start`, `t_end` |
| Hình thức phổ biến | Vạch dọc/biểu tượng trên trục thời gian | Dải tô nền giữa hai mốc |
| Ý nghĩa | Một milestone/sự kiện được quan sát | Hoạt động, trạng thái hoặc ảnh hưởng có thời lượng |
| Ví dụ | Bật feature flag lúc 09:10 | Flag bật từ 09:10 đến 09:40 |
| Ví dụ incident | Alert chuyển Firing lúc 09:15 | User impact xác nhận 09:15–10:05 |
| Dữ liệu quan trọng | `time` | `time` và `timeEnd` |
| Câu hỏi | “Chuyện gì vừa xảy ra?” | “Chuyện gì kéo dài bao lâu?” |
| Rủi ro | Tưởng marker là thời điểm bắt đầu outage | Tưởng vùng đã xác nhận là nguyên nhân hoặc độ phủ 100% |
| Thao tác thủ công | Ctrl/Cmd + click | Ctrl/Cmd + kéo chuột |

Điều khác biệt **không nằm ở màu đỏ/xanh**, mà ở **một mốc so với một khoảng thời gian**. Cùng một incident có thể chứa các point annotations nằm trong một region.

### 2.1. Minh họa một cuộc điều tra

```text
UTC         09:00 09:10 09:15       09:52 10:05 10:15
            |-----|-----|-----------|-----|-----|
Deploy            ▲
                  Point: deploy started

User impact             ╔════════════════╗
                        ║ INC-1042       ║
                        ╚════════════════╝
                        Region: 09:15–10:05

Rollback                                  ▲
                                          Point: rollback started

Recovered                                       ▲
                                                Point: impact resolved
```

Nếu rollout diễn ra 09:10–09:25, có thể thêm **region rollout riêng**. Không nhập region rollout với region user impact, vì chúng diễn tả **hai khoảng khác ý nghĩa** dù giao nhau.

### 2.2. Point không chứng minh thời lượng bằng 0

Một point “deploy started” chỉ ghi mốc bắt đầu; nó không nói quá trình deploy lập tức hoàn tất. Một point “Alert Firing” không xác định thời lượng alert firing nếu không có mốc phục hồi hoặc lịch sử trạng thái tương ứng.

### 2.3. Region không tự là bằng chứng outage

Một vùng “maintenance 02:00–03:00” có thể là lịch bảo trì, không chứng minh người dùng đã bị ảnh hưởng trong toàn bộ giờ. Vùng “incident impact 09:15–10:05” cần được định nghĩa/kiểm chứng bằng incident timeline và telemetry, không phải kéo thước rồi tùy ý gọi là outage.

## 3. Ma trận chọn loại chú thích

| Dữ liệu cần biểu diễn | Chọn loại | Cơ sở |
|---|---|---|
| Bắt đầu deploy v2.4.1 | **Point** | Một milestone |
| Rollout có mốc bắt đầu/kết thúc | **Region** | Có duration thật |
| Feature flag được bật | **Point** | Mốc thay đổi |
| Feature flag bật 30 phút rồi tắt | **Region** | Trạng thái tồn tại trong khoảng |
| Đội trực bắt đầu rollback | **Point** | Một thao tác |
| Maintenance thực hiện từ 02:00–03:00 | **Region** | Khoảng được ghi nhận |
| Alert OK → Firing | **Point** | State transition |
| Alert Firing kéo dài tới Resolved | **Region nếu có nguồn interval tin cậy** | Cần start/end thực |
| Incident bắt đầu, chưa biết end | **Point + ghi ongoing** | Không tự tạo end giả |
| Incident đã có impact start/end | **Region** | Có thể tính duration |
| Maintenance window lặp mỗi tuần | **Recurring Time region** | Quy tắc lịch, không phải sự kiện đơn |
| Một dòng log ERROR | **Point nếu event timestamp đáng tin** | Một log event |
| Một trace duration 430ms | **Không tự biến thành impact region** | Span duration khác incident duration |
| Load test chạy 30 phút | **Region** | Có thời lượng |

**Quyết định theo câu hỏi vận hành**, không theo việc muốn vẽ nhiều màu trên biểu đồ.

## 4. Mô hình dữ liệu: time, timeEnd và thông tin đi kèm

| Trường | Vai trò | Ví dụ minh họa |
|---|---|---|
| `time` | Start timestamp; trong API tương ứng dùng epoch milliseconds | 1735689600000 |
| `timeEnd` | End timestamp của region | 1735691400000 |
| `text` | Nội dung giải thích | Incident checkout impact |
| `tags` | Phân loại/tìm kiếm | `incident`, `production` |
| `dashboardUID` | Dashboard gắn với annotation | `ops-demo` |
| `panelId` | Panel gắn với annotation nếu có | `2` |

Theo mô hình phổ biến, point có `time`, không cần end; region dùng `timeEnd` lớn hơn `time` để tạo một khoảng dương:

\[
\text{duration}=t_{\mathrm{end}}-t_{\mathrm{start}}>0.
\]

Hai mốc trong JSON ví dụ cách nhau `1.800.000` milliseconds, tức **30 phút**. Dữ liệu này chỉ để minh họa định dạng, không mô tả một incident thật.

### 4.1. Epoch seconds khác epoch milliseconds

```text
1735689600     // epoch seconds
1735689600000  // epoch milliseconds của cùng thời điểm
```

Những Annotations HTTP API được Grafana tài liệu hóa sử dụng **Unix milliseconds** cho `time`/`timeEnd`. Nếu gửi seconds vào trường cần milliseconds, marker sẽ trôi tới thời điểm rất xa với sự kiện dự định.

### 4.2. Phân loại các bản ghi

| Giá trị đầu vào | Ý nghĩa đề xuất | Điều cần kiểm tra |
|---|---|---|
| Có `time`, không có end | Point | Có đúng event time không? |
| Có start và end > start | Region | Hai mốc đo đúng chưa? |
| End = start | Không có duration dương | Không gọi thành “vùng 15 phút” |
| End trước start | **Dữ liệu sai** | Sửa thứ tự/timezone |
| End chưa biết | Ongoing hoặc dữ liệu thiếu | Không xác nhận resolved |
| Timezone chưa thống nhất | Nguy cơ lệch giờ | Chuẩn hóa UTC/offset |

**Không** dùng `timeEnd=now` trong bản ghi incident rồi ngầm coi đó là thời điểm khôi phục. Nếu muốn biểu diễn một incident **ongoing**, cần ký hiệu rõ đây là khoảng tạm thời hoặc dùng point với trạng thái ongoing cho đến khi có end chính thức.

### 4.3. Nội dung đủ để truy vết

Một point chất lượng:

```text
[DEPLOY] checkout v2.4.1 started
UTC: 2025-01-01 09:10
Scope: production / cluster-a
Change ID: CHG-2041
Owner: release engineering
```

Một region chất lượng:

```text
[INCIDENT] checkout elevated 5xx
Impact start: 2025-01-01 09:15 UTC
Impact end: 2025-01-01 10:05 UTC (confirmed)
Scope: production / checkout
Incident ID: INC-1042
Evidence: Prometheus 5xx, Loki error logs, Tempo sample traces
```

Không nhúng token, mật khẩu, thông tin khách hàng nhạy cảm hoặc secrets vào text/tags/link.

## 5. Annotation là overlay, không phải metric hoặc alert rule

```mermaid
flowchart LR
    A["Prometheus / Loki / Tempo queries"] --> B["Tín hiệu metrics/logs/traces"]
    C["Manual / API / annotation query"] --> D["Events/regions"]
    B --> E["Grafana panel hỗ trợ"]
    D --> E
    E --> F["Đối chiếu thứ tự/thời lượng"]
    F --> G["Điều tra nguyên nhân, không suy đoán"]
```

Annotation đặt sự kiện lên biểu đồ; nó **không đổi một sample** trong Prometheus, không chỉnh retention của Loki hay Tempo và không biến một điểm đo thành state transition. Cũng không tự tạo thông báo PagerDuty/Slack/email.

Theo tài liệu Grafana, các visualization hỗ trợ annotations gồm **Time series**, **State timeline** và **Candlestick** trong những phiên bản mới; không mặc định mọi **Stat, Table, Gauge, Logs/Trace view** có cùng thao tác tạo hoặc hiển thị annotation.

### 5.1. Ghi chú màu và tooltip

- Point thường có vạch đứng và marker có tooltip.
- Region thường là dải tô nền giữa start/end.
- Tooltip có thể chứa text/tags và link liên quan.
- Màu tùy annotation query hoặc cài đặt; **không phải nguồn sự thật về severity**.

Màu đỏ không tự chứng minh một alert đang Firing; màu xanh không tự chứng minh deployment thành công.

## 6. Tạo point annotation thủ công

Theo tài liệu Grafana:

1. Mở một dashboard **đã được Save**.
2. Nếu vừa Save dashboard lần đầu, **reload trang**.
3. Kiểm tra **Annotations & Alerts (Built-in)** đang **Enabled** và dùng special source `-- Grafana --` cho manual annotations.
4. Ở panel được hỗ trợ, **click một data point** để mở tooltip, chọn **Add annotation**.
5. Hoặc giữ **Ctrl/Cmd + click** tại một vị trí trên panel.
6. Nhập description và tags tùy chọn.
7. Click **Save**.
8. Hover marker để xác minh timestamp, nội dung, nhãn và phạm vi.

Ví dụ lab:

```text
Point: Deploy started
Time: 09:10 UTC
Text: [LAB DEPLOY] checkout v2.4.1
Tags: lab, deploy, production, checkout
```

Sau khi lưu, xác minh marker nằm **đúng 09:10**, không phải điểm dữ liệu gần nhất nếu thao tác click/tooltip đã chọn nhầm timestamp.

### 6.1. Không có quyền Edit không phải lỗi dữ liệu

Nếu không thấy tùy chọn Add annotation, cần kiểm tra quyền Grafana, built-in query, loại panel và dashboard đã Save. Không dùng cách gửi API có quyền cao hơn để vượt qua cơ chế tổ chức.

## 7. Tạo region annotation thủ công

1. Trên một panel hỗ trợ annotations, giữ **Ctrl/Cmd**.
2. **Click và kéo** từ điểm bắt đầu đến điểm kết thúc.
3. Xác nhận dialog **Add annotation** xuất hiện.
4. Nhập text/tags.
5. Click **Save**.
6. Kiểm tra dải tô và hai mốc thời gian trên tooltip/nguồn.
7. Save/reload để xác minh đã lưu đúng.

Ví dụ:

```text
Region: User-facing impact
Start: 09:15 UTC
End:   10:05 UTC
Text:  [LAB INCIDENT] checkout elevated 5xx
Tags:  lab, incident, production, checkout
```

Thời lượng mẫu:

\[
10{:}05-09{:}15=50\text{ phút}.
\]

Đây là thời lượng dựa trên **hai mốc được xác nhận**, không phải Grafana tự tính từ đường 5xx.

### 7.1. Đừng nhầm Ctrl/Cmd + drag với zoom

Kéo chuột thông thường trên Time series có thể zoom time range. Nếu chỉ thay đổi trục thời gian mà không mở dialog Add annotation, bạn chưa tạo region. Hãy thử thao tác theo UI/phiên bản và kiểm tra bản ghi sau Save.

### 7.2. Point có thể nằm trong region

Mốc rollback lúc 09:52 nằm **bên trong region impact 09:15–10:05**. Điều này hợp lý: point biểu diễn một hành động còn region biểu diễn một trạng thái ảnh hưởng. Không được tự thay mốc end của incident thành lúc rollback bắt đầu.

### 7.3. Edit, Delete và quyền

Grafana có thể cho hover annotation indicator rồi dùng biểu tượng **pencil** để sửa hoặc **trash** để xóa tùy quyền/phiên bản.

- Không xóa chú thích sự cố thật chỉ vì màu hiển thị không đẹp.
- Xác minh sửa gì: text/tags hay timestamp, vì legacy/new API có khả năng update khác nhau.
- Theo chính sách audit, có thể cần giữ dấu vết thay đổi incident record.
- Nếu cần sửa start/end thật, đối chiếu nguồn sự thật trước.

## 8. Built-in annotation query: hiển thị không đồng nghĩa lưu trữ

Grafana có built-in query **Annotations & Alerts (Built-in)**, mặc định dùng `-- Grafana --` để truy xuất manual annotations được lưu ở Grafana.

Nếu query bị tắt, marker có thể biến mất dù bản ghi còn trong Grafana database.

### 8.1. Kiểm tra query built-in

Với UI hiện hành, một quy trình là:

1. Dashboard → **Edit**.
2. **Dashboard options** → **Annotations**.
3. Mở phần **Hidden** nếu query nằm ở đó.
4. Chọn **Annotations & Alerts (Built-in)**.
5. Kiểm tra checkbox **Enabled**.
6. Save/reload rồi xem marker.

Menu có thể khác giữa phiên bản; phải theo giao diện thật.

### 8.2. Query có scope dashboard/panel

- Annotation gắn một dashboard không tự xuất hiện trên mọi dashboard.
- Annotation gắn panel có thể chỉ hiện ở panel tương ứng.
- Annotation cấp organization có thể được query bằng tags theo quyền.
- Sau **Save As** dashboard, dashboard ID/UID thay đổi; manual annotations gắn dashboard nguồn có thể **không tự hiện** trong bản sao.
- Có thể cấu hình tag query để lấy sự kiện từ nguồn khi đúng scope và quyền.

**Tắt query ≠ xóa annotation. Lọc khác đi ≠ dữ liệu biến mất.**

## 9. Annotation query từ data sources

Ngoài manual, Grafana có thể nhận các sự kiện từ một annotation query đọc SQL, Prometheus hoặc nguồn tương thích.

Theo UI:

1. Dashboard → **Edit** → **Add new element**.
2. Chọn **Annotation query**.
3. Đặt tên query và chọn **Enabled**.
4. Chọn màu, vị trí annotation toggle và những panel áp dụng.
5. Mở **query editor**, chọn data source và query.
6. Ánh xạ fields sự kiện sang time/timeend/text/tags khi plugin hỗ trợ.
7. **Test annotation query** nếu UI có chức năng.
8. Save, reload, kiểm tra marker/vùng.

### 9.1. Cấu hình hiển thị

| Tùy chọn | Tác dụng |
|---|---|
| Query Name | Tên toggle trên dashboard |
| Enabled | Có truy vấn/hiển thị hay không |
| Color | Màu marker/region |
| Show annotation controls in | Above dashboard, Controls menu hoặc Hidden |
| Show in | All panels, Selected panels hoặc All panels except |
| Filter by tags | Chọn đúng loại/scope sự kiện |
| Template variables | Có thể lọc theo service/environment khi nguồn hỗ trợ |

Những tùy chọn chỉ điều khiển **sự kiện nào hiện ở đâu**, không xác minh event timestamp thật đúng hay chưa.

### 9.2. Match all và Match any

Giả sử:

```text
A: tags = deploy, production, checkout
B: tags = deploy, staging, checkout
C: tags = incident, production, checkout
```

Khi chọn tags `production` và `checkout`:

- **Match all**: A và C.
- **Match any**: A, B và C.

Nếu query dùng service variable nhưng tag dữ liệu không đồng nhất giữa `checkout` và `checkout-api`, có thể hiển thị sai/mất markers. Tags là **metadata lọc**, không tự thay quyền backend.

### 9.3. External share có rủi ro lộ annotation text

Tài liệu Grafana cảnh báo rằng **tag-based annotation queries** trên dashboard được chia sẻ ngoài tổ chức có thể hiển thị những annotations cùng tag từ **các dashboard khác trong organization**, kể cả dashboard chưa được chia sẻ.

Vì vậy phải review **text, tags, nguồn, bộ lọc và quyền** trước external sharing. Không dùng annotations để lưu credentials, PII hoặc thông tin incident bí mật mà người xem không được phép biết.

## 10. Recurring Time regions khác one-off region

Trong annotation query, Grafana có **Query type: Time regions** để tô các vùng **lặp theo lịch**, với ngày trong tuần/khung giờ và timezone, tùy phiên bản còn có Cron advanced.

Ví dụ:

```text
Recurring Time region:
  Monday–Friday
  From 09:00
  To   10:00
  Timezone UTC
  Ý nghĩa: lịch kiểm tra vận hành
```

| Loại | Tính chất | Ví dụ |
|---|---|---|
| Point | Sự kiện tại một mốc | Deploy 09:10 |
| One-off region | Một sự kiện có duration | Incident 09:15–10:05 một ngày |
| Recurring Time region | Quy tắc lặp | Mỗi thứ Hai–Sáu 09:00–10:00 |

Một vùng lịch **không chứng minh** buổi maintenance đã diễn ra hay người dùng thực sự bị ảnh hưởng. Để ghi activity thực, cần event record có timestamp tương ứng.

### 10.1. Timezone và DST

Một region theo giờ địa phương có thể chuyển vị trí so với UTC khi vùng đó áp dụng daylight saving time. Kiểm tra timezone của dashboard, query, nguồn sự kiện và chính sách lịch. Một incident một lần nên có start/end **tuyệt đối với timezone rõ**, không ghi giờ local mơ hồ.

## 11. Quy ước mô tả và tags

Một bộ annotations dễ dùng cần thống nhất:

| Loại metadata | Ví dụ |
|---|---|
| Event type | `deploy`, `rollback`, `incident`, `maintenance` |
| Environment | `production`, `staging` |
| Service | `checkout`, `payment` |
| Cluster | `cluster-a` |
| Severity | `sev1`, `sev2` |
| Source | `manual`, `ci-cd` |
| Incident ID | `inc-1042` |

**Tên tag phải nhất quán**: `prod` và `production` không tự tương đương. Với multi-value/All, filter có thể mở rộng phạm vi quá mức nếu dùng Match any sai.

### 11.1. Màu chỉ là mã trình bày

Có thể quy định xanh cho deploy, cam cho maintenance, đỏ cho incident, xám cho rollback. Nhưng đây là quy ước nhóm; người dùng phải đọc **text/tags/time** chứ không dựa vào màu để biết nguyên nhân hoặc alert state.

### 11.2. Tránh annotation flood

- Không dùng một continuous metric làm annotation query nếu mỗi sample đều thành marker.
- Lọc service/environment/event type rõ ràng.
- Dùng Min step/aggregation phù hợp nhưng tránh bỏ mất event thật.
- Dedupe events bằng event ID khi nguồn hỗ trợ.
- Đặt query controls để tắt loại annotations ít cần.
- Dùng panel riêng/Annotations list khi đồ thị chính quá đông.
- Kiểm tra hiệu năng nếu có nhiều nguồn/series.
## 12. SQL annotation query: time và timeend

Grafana hỗ trợ annotation queries từ PostgreSQL và các nguồn SQL/plugin tương thích. Với PostgreSQL, một query annotation có thể trả các cột:

| Tên trường output | Bắt buộc? | Ý nghĩa |
|---|---|---|
| `time` | Có | Timestamp bắt đầu của point/region |
| `timeend` | Không | End timestamp của region, nếu có |
| `text` | Không | Mô tả hiển thị trong tooltip |
| `tags` | Không | Metadata phân loại |

Giả sử có một bảng sự kiện nghiệp vụ:

| event_start (UTC) | event_end (UTC) | text |
|---|---|---|
| 09:10 | null | Deploy checkout v2.4.1 |
| 09:15 | 10:05 | INC-1042 user impact |
| 09:52 | null | Rollback started |

Nếu source có đầy đủ start/end, có thể trả **point** và **region** đúng ngữ nghĩa.

### 12.1. SQL PostgreSQL minh họa

Giả sử bảng `ops_event_log` tồn tại với các cột `event_start`, `event_end` kiểu timestamptz và `summary`, `tags` phù hợp:

```sql
SELECT
  event_start AS time,
  event_end   AS timeend,
  summary     AS text,
  tags        AS tags
FROM ops_event_log
WHERE event_start <= $__timeTo()
  AND (
    event_end IS NULL
    OR event_end >= $__timeFrom()
  )
ORDER BY event_start;
```

Đây là **query minh họa**; schema `ops_event_log` không có sẵn mặc định trong Grafana. PostgreSQL query editor có các macros `$__timeFrom()` và `$__timeTo()` để lấy giới hạn time range và mở rộng thành SQL phù hợp. Hãy kiểm tra **Query inspector** để biết SQL thực được gửi tới backend.

### 12.2. Vì sao lọc event.start nằm trong range chưa đủ?

Một region:

```text
Sự kiện: 08:30------------------------10:30
Dashboard:       09:00----------10:00
```

Nếu query chỉ dùng:

```sql
WHERE $__timeFilter(event_start)
```

start 08:30 **nằm ngoài** dashboard range 09:00–10:00 nên region có thể bị loại, dù region đang chồng lấn toàn bộ khoảng xem.

Đối với interval, điều kiện giao nhau thường là:

\[
\text{event.start}\leq\text{view.end}
\quad\text{và}\quad
\text{event.end}\geq\text{view.start}.
\]

Biên inclusive/exclusive cần theo quy tắc nghiệp vụ. Với các sự kiện **ongoing** có end null, cần xác định rõ ý nghĩa null, thay vì mặc định nó là một point.

### 12.3. End null có nhiều nguyên nhân

Trong SQL, `event_end IS NULL` có thể là:

- Một event thực sự **tức thời**, như deploy started.
- Một incident **đang diễn ra** nên chưa có end.
- Một bản ghi event bị **thiếu end** do pipeline lỗi.

Chỉ nhìn null không biết đó là trường hợp nào. Nên có thêm `event_type` hoặc `status`, và quy tắc ánh xạ thành point/region rõ ràng.

Không tự dùng `COALESCE(event_end, now())` rồi tuyên bố incident đã resolved ở hiện tại. Nếu chỉ dùng now như **biên trình bày tạm của trạng thái ongoing**, phải ghi rõ đây không phải end đã xác nhận.

### 12.4. Timezone trong SQL

Một trường timestamptz có thể được chuyển đổi hiển thị theo timezone kết nối/UI. Khi tạo event, sử dụng timestamp có **offset/UTC**. Nếu dữ liệu được lưu local naive time, phải biết timezone gốc trước khi chuyển thành thời điểm tuyệt đối. Không cộng/trừ một số giờ tùy ý chỉ để marker “trùng” với spike.

## 13. HTTP API: cùng dữ liệu, khác timeEnd

Grafana cung cấp Annotations HTTP API. **Legacy API** thường dùng `POST /api/annotations`, còn các Grafana mới đang có cấu trúc API mới với resource annotation khác. Từ Grafana 13, một số endpoint legacy `/api` đi theo lộ trình deprecated, và API mới có thể là alpha/đang triển khai dần. Vì vậy cần **kiểm tra phiên bản và tài liệu API thật** trước khi tích hợp CI/CD hoặc event bot.

### 13.1. Payload cho point annotation

Ví dụ **legacy API** minh họa:

```http
POST /api/annotations HTTP/1.1
Content-Type: application/json
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
```

Body:

```json
{
  "dashboardUID": "ops-demo",
  "time": 1735689600000,
  "text": "[DEPLOY] checkout v2.4.1 started",
  "tags": ["deploy", "production", "checkout"]
}
```

Thời điểm ở đây chỉ để minh họa **epoch milliseconds**. Không chạy request trên production khi chưa được phê duyệt, không dùng token giả trong bài như credentials có thật.

### 13.2. Payload cho region annotation

```json
{
  "dashboardUID": "ops-demo",
  "time": 1735689600000,
  "timeEnd": 1735691400000,
  "text": "[INCIDENT] checkout elevated 5xx",
  "tags": ["incident", "production", "checkout"]
}
```

Hai mốc cách nhau:

\[
1735691400000-1735689600000=1800000\text{ ms}=30\text{ phút}.
\]

**Tạo region** khi có start/end đúng, không đặt timeEnd bằng bất kỳ mốc nào chỉ để Grafana tô màu.

### 13.3. Các trường phiên bản mới có thể khác

Tài liệu Annotations HTTP API mới mô tả resource với những thuộc tính như:

```text
kind: Annotation
apiVersion: annotation.grafana.app/v0alpha1
metadata: ...
spec:
  time: ...
  timeEnd: ...
  text: ...
  dashboardUID: ...
  tags: ...
```

Đây là **sơ đồ khái niệm**, không phải payload hoàn chỉnh cho API mới. Không trộn JSON legacy với cấu trúc resource mới hoặc tự đoán endpoint.

Một số trường được phép **update** cũng khác giữa APIs. Nếu cần chỉnh mốc thời gian annotation đã lưu, hãy kiểm tra API/version hiện hành thay vì cho rằng mọi endpoint hỗ trợ update start/end.

### 13.4. Checklist khi tạo tự động

1. Lấy timestamp start/end từ hệ thống event đáng tin.
2. Chuyển về **Unix milliseconds** đúng format API.
3. Kiểm tra start <= end và ý nghĩa end.
4. Gắn dashboardUID/panelId đúng phạm vi hoặc tạo organization annotation có kiểm soát.
5. Gắn text/tags hữu ích, không chứa dữ liệu nhạy cảm.
6. Xác nhận API version/endpoint/rate limits với instance.
7. Dùng service account có quyền **annotations:create/read/write** phù hợp.
8. Không nhúng bearer token trong URL/query string hoặc log.
9. Thiết kế idempotency/deduplication theo event ID để retry không tạo nhiều marker.
10. Readback từ UI/API và kiểm tra marker/region thật.

### 13.5. API annotation và provisioning khác nhau

Dashboard được provision từ JSON có thể chứa annotation **query configuration**, nhưng các manual/API annotations thường là những **bản ghi lưu riêng** trong Grafana database. Vì vậy export một dashboard JSON không mặc định backup toàn bộ lịch sử chú thích.

## 14. Prometheus annotation query: sample không phải event

Prometheus trả **time series**, khác SQL event records. Theo tài liệu Grafana Prometheus annotations:

- Annotation PromQL được thực thi dạng range query.
- **Mỗi data point trả về** có thể trở thành một marker.
- Grafana không tự lọc các mẫu bằng **0**.
- Nhiều series có thể sinh nhiều annotations.
- Có thể map các trường **Time, TimeEnd, Title, Text, Tags** khi data shape hỗ trợ.

Vì vậy không lấy một metric liên tục để đánh dấu “mỗi lần thay đổi trạng thái” một cách vô ý.

### 14.1. Ví dụ gây tràn markers

```promql
up{job="checkout"}
```

Đây là time series liên tục có giá trị 1 hoặc 0. Nếu annotation query trả đủ samples, Grafana có thể tạo marker **ở mọi step** — không phải chỉ khi target chuyển Up/Down.

### 14.2. Lọc các mẫu Down chỉ giảm mật độ

```promql
up{job="checkout"} == 0
```

Biểu thức không có `bool` lọc ra các mẫu không bằng 0. Nhưng nếu target down liên tục 10 phút, nó vẫn có thể trả **nhiều điểm 0** theo step. Đây **chưa phải edge detector**, cũng chưa là region outage.

Nếu cần một marker duy nhất mỗi lần chuyển trạng thái:

- Dùng nguồn event/state transition có timestamp đáng tin.
- Hoặc thiết kế expression phát hiện edge có kiểm chứng, chú ý resets/missing samples.
- Với interval, dùng nguồn có start/end thật hoặc logic tổng hợp state đã được nghiệm thu.
- Min step có thể giảm marker density, nhưng không thay việc mô hình hóa event.

### 14.3. Metric ALERTS cũng có thể lặp

Ví dụ:

```promql
ALERTS{alertstate="firing"} == 1
```

Trong cấu hình Prometheus có metric ALERTS, biểu thức trên có thể trả mẫu **trong suốt thời gian firing**, không tự tạo đúng một annotation tại thời điểm **chuyển Firing**. Không gọi mọi sample thành một alert mới.

### 14.4. Không dùng zero metric suy incident duration

Một khoảng `up=0` chỉ chứng minh **Prometheus quan sát target không up ở những mốc query**, chứ không tự chứng minh người dùng bị ảnh hưởng từ phút nào tới phút nào. Có thể do scrape/endpoint/exporter, routing, target selection hoặc thiếu telemetry.

Tạo region “user impact” cần định nghĩa impact và dữ liệu bổ sung.

## 15. Loki logs: mốc event và khoảng hoạt động

Loki ghi **log lines** có timestamp, labels và message. Ví dụ:

```json
{
  "timestamp": "2025-01-01T09:10:00Z",
  "service": "checkout",
  "event_type": "deploy_started",
  "release": "v2.4.1"
}
```

Một log event có mốc thời gian rõ có thể tạo **point** nếu annotation query/plugin hỗ trợ mapping, hoặc được hệ thống trung gian chuyển thành Grafana annotation qua API.

### 15.1. LogQL để tìm sự kiện

```logql
{service_name="checkout"} | json | event_type="deploy_started"
```

Query này trả **log lines**, không mặc định trả `timeEnd`. Nếu muốn biểu diễn khoảng rollout 09:10–09:25, cần:

- Một log/event `deploy_finished` được đối sánh với `deploy_started` theo deployment ID.
- Một bảng event có start/end sau xử lý.
- Một region API tạo từ nguồn CI/CD đáng tin.

**Không tự coi hai log gần nhau là hai đầu của cùng một incident** nếu thiếu khóa deployment/transaction.

### 15.2. Event time khác ingestion time

Log pipeline có thể ghi event lúc 09:10 nhưng Loki ingest lúc 09:12. Tùy cách thiết lập timestamp/parser, marker có thể lệch nếu dùng ingest time thay vì event time.

Khi điều tra, ghi:

1. Event timestamp bên ứng dụng.
2. Timestamp mà Loki đang index/query.
3. Timezone và clock skew.
4. Độ trễ ingest.
5. ID của deploy/request/trace để liên kết.

Nếu marker deploy lệch vài phút, không nên chỉnh thủ công nó theo đường 5xx chỉ để “trông hợp lý”.

### 15.3. Tạo region từ logs cần schema đúng

Một request có thể tạo nhiều dòng lỗi; số log lines không tự bằng số requests và cũng không tự suy ra thời lượng incident. Một nguồn đã tổng hợp events với start/end đáng tin sẽ phù hợp hơn với region.

## 16. Tempo traces và mốc sự cố

Tempo lưu **traces/spans**. Trace start và span duration là thông tin **một request/giao dịch được quan sát**, không tự là khoảng ảnh hưởng của cả service.

Ví dụ:

```text
trace_id: t-1042
service: checkout
root start: 09:17:12.100 UTC
duration: 430 ms
status: error
```

Có thể dùng liên kết để mở trace trong khi xem annotation incident, nhưng:

- 430 ms là duration **trace/span**, không phải 50 phút outage.
- Một trace sample không đại diện mọi requests.
- Span clocks có thể lệch và spans chồng lấn.
- Tempo sampling/retention khiến không phải mọi request đều còn được truy xuất.
- Annotation vẫn có thể tồn tại sau khi trace đã hết retention.

### 16.1. Đúng cấp độ thời gian

| Nguồn | Timestamp/duration | Chú thích phù hợp |
|---|---|---|
| Deploy event | Deploy start | Point |
| Deployment job | Job start/end | Region |
| HTTP 5xx metric | Samples theo query step | Không mặc định là event |
| Log line | Event timestamp | Point nếu sự kiện có nghĩa |
| Trace/span | Start + duration của request/span | Có thể link/marker mẫu, không tự là outage region |
| Incident record | Confirmed impact start/end | Region |

### 16.2. Liên kết metric/log/trace theo cùng scope

Khi click vào region incident:

1. Xác nhận service, environment, cluster, tenant.
2. Zoom time range đúng start/end và lấy thêm khoảng trước/sau.
3. Kiểm tra Prometheus error ratio và RPS trong Explore.
4. Tìm log sự kiện ở Loki theo cùng service/time range.
5. Nếu log có trace_id, mở trace ở Tempo bằng data link được phép.
6. Phân biệt **bằng chứng** với **giả thuyết** về nguyên nhân.
7. Nếu trace không có, kiểm tra sampling, retention và quyền, không kết luận hệ thống khỏe.

## 17. Chú thích và Grafana Alerting: không đồng nghĩa

| Thành phần | Mục đích | Tự gửi notification? | Có mặc định xác định impact duration? |
|---|---|---|---|
| Point annotation | Ghi một mốc | Không | Không |
| Region annotation | Ghi một khoảng | Không | Khoảng do nguồn cung cấp |
| Annotation query | Hiện events trên dashboard | Không | Theo data source |
| Grafana alert rule | Đánh giá điều kiện và quản lý alert instances | Có thể định tuyến notification | Không đồng nghĩa incident user impact |
| Alert state history | Ghi transitions của alert | Không phải notification action | Phản ánh trạng thái alert |
| Silence/mute | Điều chỉnh thông báo theo chính sách | Có thể giảm/chặn notification | Không chữa incident |
| Incident record | Lưu tác động/hành động/khôi phục | Tùy hệ thống | Có thể có confirmed duration |

### 17.1. Alert Firing là một điểm chuyển trạng thái

Một alert “CPU > 80%” đổi OK → Firing lúc 09:12, nhưng người dùng có thể chưa bị ảnh hưởng. Nó chỉ là timestamp của **alert state transition**.

Không lấy Firing làm start của region incident nếu chưa định nghĩa rằng alert này thực sự đo **user-facing impact**.

### 17.2. Alert Resolved không tự là lúc hồi phục

Một alert có evaluation interval, pending/recovery period hoặc thiếu dữ liệu. Thời điểm Resolved có thể **trễ hơn hoặc sớm hơn** mốc impact thực tế được xác nhận. Region của incident phải bám vào định nghĩa impact.

### 17.3. State history và backend

Grafana có trang **Alerting → History** để xem các sự kiện chuyển trạng thái. Với một số môi trường Grafana OSS/Enterprise, tài liệu nêu cần cấu hình **Loki alert state history** để dùng History page/State history view. RBAC, retention và cấu hình backend có thể giới hạn những gì nhìn thấy.

Nếu annotation không có alert transition, có thể do state history hoặc built-in query chứ không phải vì rule chưa từng firing.

### 17.4. Annotation không tạo hay tắt Alerting

Tô một region đỏ không gửi cảnh báo. Xóa marker không tắt alert rule. Silence/mute không tự làm dịch vụ hồi phục; nó chỉ tác động tới notification. Khi cần kiểm tra hoạt động Alerting, xem rule, contact points, policy và history riêng.

## 18. Timeline incident: đánh dấu đúng mà không suy đoán nguyên nhân

| Thời điểm | Sự kiện/quan sát | Loại |
|---|---|---|
| 09:10 | Deploy checkout v2.4.1 started | Point |
| 09:15 | User impact xác nhận bắt đầu | Point milestone + đầu region |
| 09:17 | Tempo trace lỗi mẫu | Link/point mẫu nếu cần |
| 09:20 | Rollout stopped | Point |
| 09:52 | Rollback started | Point |
| 10:03 | Một alert đổi trạng thái OK | Point |
| 10:05 | User impact confirmed resolved | Point milestone + cuối region |
| 09:15–10:05 | Incident impact | Region |

### 18.1. Ba trục thời gian có thể khác nhau

```text
Deploy:    start -------- end
Telemetry:    first 5xx ------- last 5xx
Impact:         confirmed start ------- confirmed recovery
Alert:             Firing ---------- Resolved
```

Mốc của bốn dòng không bắt buộc trùng nhau. Không đồng nhất độ dài region deploy với region impact, cũng không suy ảnh hưởng từ thời gian alert firing một cách máy móc.

### 18.2. Các câu hỏi cần điều tra

- Metric lỗi tăng trước hay sau deploy?
- Có thay đổi cùng thời điểm ở database, gateway hoặc cấu hình?
- Target Prometheus có scrape liên tục không?
- Loki có log errors đúng service/cluster và event time không?
- Tempo traces có cùng route/tenant và sampling policy không?
- Rollback đã thay đổi gì? Traffic mix trước/sau có tương đồng không?
- Có maintenance region chồng lấn nhưng không liên quan không?

**Annotation là bằng chứng về mốc thời gian của một event đã ghi, không phải bằng chứng chắc chắn về quan hệ nhân quả.**

## 19. Thời gian tuyệt đối, timezone và interval giao nhau

### 19.1. Ghi UTC hoặc offset tường minh

```text
start = 2025-01-01T09:15:00Z
end   = 2025-01-01T10:05:00Z
```

`Z` nghĩa UTC. Nếu dashboard hiển thị giờ ở timezone khác, con số trên đồng hồ khác nhưng **thời điểm tuyệt đối không đổi**. Không tự cộng một số giờ vào UTC timestamp để “sửa” theo screenshot local.

### 19.2. Relative range không tái hiện incident cũ

```text
from=now-1h
to=now
```

đổi nghĩa theo thời điểm mở. Đối với audit/postmortem, dùng **absolute range** và ghi incident ID, release ID.

### 19.3. Ba trường hợp giao interval

1. Region nằm hoàn toàn trong dashboard range.
2. Region start trước nhưng end nằm trong range.
3. Region start trước và end sau dashboard range.

Cả ba có thể cần hiển thị. Nếu một trường hợp không hiện, kiểm tra **time filtering/overlap logic** của annotation data source thay vì sửa timestamp event.

### 19.4. Không xóa mất trạng thái ongoing

Khi chưa có end:

- Có thể ghi point start và text `ONGOING`.
- Hoặc dùng nguồn/visualization biểu diễn open interval có quy ước rõ.
- Không lưu end là thời điểm hiện tại như sự kiện resolved thật.
- Khi đã chốt impact end, cập nhật nguồn sự thật theo quy trình được phép.

## 20. Dashboard variables, tag filters và phạm vi

Giả sử dashboard variables:

```text
$service=checkout
$environment=production
$cluster=prod-a
```

Nếu metric panel lọc checkout nhưng annotation query lấy deploy của mọi service trong production, người trực có thể thấy marker deploy payment và suy ra sai.

### 20.1. Giữ context nhất quán

- Prometheus metric query lọc service/environment/cluster đúng.
- Loki event query dùng label tương đương, ví dụ `service_name`.
- Tempo trace search dùng resource attributes đúng.
- Annotation query lọc tags/fields phù hợp với dashboard variables.
- Nếu variable Multi-value/All, phạm vi annotation được giải thích.

Grafana không tự hiểu `service` ở Prometheus giống `service_name` ở Loki hay `resource.service.name` ở Tempo. Cần quy tắc mapping chuẩn.

### 20.2. Khi đổi biến nhưng marker cũ vẫn còn

Kiểm tra:

1. Annotation query có dùng variable `$service` hay không?
2. Tag query scope organization hay dashboard?
3. Annotation có thật sự được gắn với panel hiện hành không?
4. Built-in query và custom query có lấy cùng một event không?
5. Dashboard đã refresh annotation query chưa?
6. Tên tag/label có khác naming convention không?

Không tự đổi timestamp của marker khi vấn đề là **filter**.
## 21. Troubleshooting: chú thích không thấy, sai thời gian hoặc quá dày

Khi point/region không hiển thị đúng, hãy kiểm tra **theo lớp** thay vì sửa timestamp hoặc tái tạo chú thích ngay.

### 21.1. Sơ đồ điều tra

```mermaid
flowchart TD
    A["Annotation bị mất/sai dạng"] --> B{"Time picker bao chứa/giao sự kiện?"}
    B -->|Không| C["Đặt absolute range; kiểm tra UTC, ms/seconds"]
    B -->|Có| D{"Built-in/query nguồn Enabled?"}
    D -->|Không| E["Bật query phù hợp, kiểm tra Save/reload"]
    D -->|Có| F{"Nguồn có event/time/timeEnd hợp lệ?"}
    F -->|Không| G["Xem API/SQL/PromQL/LogQL, RBAC, retention"]
    F -->|Có| H{"Tag/variable/panel scope đúng?"}
    H -->|Không| I["Sửa filter service/env/cluster, panel assignment"]
    H -->|Có| J{"TimeEnd hợp lệ và visual hỗ trợ?"}
    J -->|Không| K["Chỉnh schema/mapping, point vs region"]
    J -->|Có| L["Xem color/toggle/duplicate/density"]
    C --> M["So dữ liệu nguồn; Save và readback"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
```

### 21.2. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra ưu tiên |
|---|---|---|
| Point không thấy | Ngoài dashboard time range | Đặt absolute range quanh mốc |
| Region thành point | Thiếu `timeEnd` hoặc mapping sai | Xem event row/API payload |
| Region sai hướng | End trước start | Kiểm tra timestamps/UTC |
| Marker ở năm 1970 | Gửi epoch seconds thay milliseconds | So độ dài timestamp, convert đúng |
| Marker lệch vài giờ | Parse timezone/local giờ sai | So timestamp có `Z`/offset |
| Vùng bảo trì hiện mọi tuần | Time regions lịch lặp | Xem Query type và timezone |
| Vùng chỉ hiện nửa khung | Region giao mép time picker | Kiểm tra start/end thật |
| Region giao khung nhưng biến mất | Filter chỉ lấy start trong range | Kiểm tra interval overlap |
| Quá nhiều vạch đứng | Prometheus query trả mọi sample | Query event-oriented/dedupe |
| Không thấy trên Table/Stat | Panel không cùng hỗ trợ overlay | Chọn Time series/panel hỗ trợ |
| Chỉ một panel có annotation | `panelId`/Show in giới hạn | Kiểm tra panel scope |
| Manual annotations mất sau Save As | Dashboard UID/ID thay đổi | Xem built-in scope/tag query |
| Đổi service vẫn thấy deploy cũ | Tags/annotation query không theo variable | Kiểm tra service filter |
| Một event xuất hiện hai lần | Built-in + custom query hoặc API retry | So nguồn/ID, loại trùng |
| Marker đã xóa nhưng vẫn thấy | Event đến từ một nguồn khác | Kiểm tra query nguồn/retention |
| Viewer không thấy | Thiếu RBAC/query data source | Test tài khoản thực |
| Alert marker không đồng nghĩa notification | History khác routing | Kiểm tra Alerting rule/policy |
| End của incident là now dù chưa resolved | Nguồn đang dùng now() cho end tạm | Ghi rõ ongoing, không chốt end |
| Chú thích có nhưng không mở được trace | Tempo retention/quyền/sampling | Kiểm tra trace ID/tenant |
| Sau deploy dashboard mất query | Provisioning ghi đè cấu hình | Review source-of-truth và readback |

### 21.3. Xác minh bằng Explore và Query inspector

**Explore** giúp kiểm chứng dữ liệu gốc:

- Metric Prometheus có thực sự tăng ở thời gian marker?
- Query Loki có log event tương ứng và timestamp gì?
- Tempo có trace được phép truy xuất ở thời gian đó không?
- Data source/tenant/service và time range đã đúng chưa?

**Query inspector** giúp xem query thực, macros/variables đã nội suy, response/error và dữ liệu trả về khi plugin cho phép. Với annotation query chuyên biệt, có thể cần **Test annotation query** hoặc inspect source query theo chức năng UI. Không giả định Inspect Data của một **metric panel** luôn chứa raw annotation data, vì annotations là một **overlay/query riêng**.

### 21.4. Cách xác định nguồn của marker

Hỏi bốn câu:

1. Annotation được tạo **manual trong panel**, **qua API**, hay từ **annotation query**?
2. Nguồn là **Grafana database** hay data source ngoài?
3. Query/Tag filter nào đang khiến nó hiển thị?
4. Có phải cùng event xuất hiện qua cả built-in query và custom tag-based query?

Biết nguồn trước khi sửa sẽ tránh xóa nhầm một annotation lưu phục vụ audit.

## 22. Bảo mật, quyền và lifecycle của annotation

### 22.1. Quyền truy cập

Tùy phiên bản/ấn bản, Grafana hỗ trợ các quyền như `annotations:create`, `annotations:read` và `annotations:write`, kết hợp scope dashboard/folder/organization. Cần dùng service account hoặc người dùng được cấp quyền đúng.

Không dùng credentials admin để biến một yêu cầu chỉ được xem thành thao tác tạo/sửa/xóa annotation.

### 22.2. Chú thích có thể lộ thông tin vận hành

Text/tags có thể chứa:

- Tên customer/tenant.
- IDs hoặc URL của ticket nội bộ.
- Đường dẫn runbook.
- Tên dịch vụ và vùng production.
- Nội dung log có dữ liệu nhạy cảm.

Không đưa API key, access token, password, cookie, PII nhạy cảm vào chú thích hoặc data links. Với external sharing, kiểm tra cảnh báo **tag-based query có thể lộ annotations của dashboards khác cùng organization**.

### 22.3. Provisioning và backup

- Dashboard JSON lưu định nghĩa queries/toggles.
- Manual/API annotations thường lưu trong Grafana database, không tự nằm trong dashboard JSON.
- External event annotations phụ thuộc retention/source data.
- Save As/UID mới có thể không mang theo annotations của dashboard nguồn.
- Sau provisioning, kiểm tra UID, query configuration và marker visibility.
- Khi cần backup/migration, phải làm theo cơ chế backup/API được hỗ trợ và quyền tổ chức.

### 22.4. Không đồng nhất dữ liệu còn hiển thị với dữ liệu còn tồn tại

Nếu logs/traces đã hết retention nhưng annotation record còn, marker vẫn có thể xuất hiện. Ngược lại, annotation query external có thể không trả sự kiện vì retention dù metric panel vẫn có dữ liệu.

Một bài điều tra cần ghi lại **source, event ID, time, tags, references và retention caveats**, không dựa vào khả năng mở link mãi mãi.

## 23. Bài thực hành: point, region và recurring Time regions

### Điều kiện lab

Cần Grafana có quyền sửa một dashboard **thử nghiệm**, một panel Time series hợp lệ và một data source được phép xem. Prometheus là ví dụ cho metric, PostgreSQL/Loki/Tempo là phần mở rộng nếu đã được kết nối.

Không tạo incident hoặc tác động production thật chỉ để thực hành. Mọi dữ liệu minh họa được đánh dấu `lab`.

### Phần A — Khởi tạo dashboard

1. Tạo/mở dashboard thử nghiệm.
2. Có ít nhất một Time series panel với Time và field numeric hợp lệ.
3. Save dashboard, reload.
4. Mở **Annotations & Alerts (Built-in)**, xác nhận Enabled.
5. Đặt **absolute time range** cố định.
6. Ghi dashboard UID, timezone, source data và role của người thao tác.
7. Không giả định các panels khác đều hỗ trợ annotation.

### Phần B — Point annotation

1. Trên Time series, giữ Ctrl/Cmd + click.
2. Tạo annotation `[LAB DEPLOY] checkout v-test started`.
3. Gắn tags `lab`, `deploy`, `checkout`.
4. Save và hover marker.
5. Ghi thời gian thực mà Grafana lưu/hiển thị.
6. Thử click vào một data point để thêm annotation theo tooltip.
7. Đổi time range làm marker nằm ngoài, rồi đưa nó trở lại.
8. Giải thích vì sao marker không thấy **không tự là bị xóa**.

### Phần C — Region annotation

1. Trên cùng panel, giữ Ctrl/Cmd và kéo qua khoảng 10 phút.
2. Tạo region `[LAB INCIDENT] Elevated 5xx impact window`.
3. Gắn tags `lab`, `incident`, `checkout`.
4. Save, kiểm tra start/end và duration trên tooltip/nguồn.
5. Tạo thêm point `rollback started` **bên trong region**.
6. Đối chiếu ba thời điểm: start impact, rollback, end impact.
7. Giải thích vì sao rollback point không tự rút ngắn region.
8. Không gọi vùng lab là sự cố production thật.

### Phần D — Recurring Time regions

1. Tạo annotation query loại **Time regions** khi UI hỗ trợ.
2. Thiết lập lịch ngày thường 09:00–10:00 UTC trong dashboard lab.
3. Xem nhiều ngày để thấy vùng **lặp lại**.
4. So với region incident thủ công chỉ xuất hiện một lần.
5. Tắt annotation query lặp và bật lại.
6. Thử timezone khác nếu được phép, ghi sự thay đổi hiển thị.
7. Giải thích rằng lịch không tự xác nhận đã diễn ra maintenance thực.

### Phần E — Annotation query dùng nguồn bảng

1. Nếu có PostgreSQL hoặc nguồn bảng annotation tương thích, chuẩn bị ba sự kiện lab.
2. Trả các fields `time`, `timeend`, `text`, `tags`.
3. Kiểm tra hai points với end null và một region có end > start.
4. Thử một region bắt đầu **trước time range** và kết thúc trong time range.
5. So query chỉ lọc start với query dùng **overlap**.
6. Kiểm tra kết quả trên panel và bằng Test annotation query.
7. Nếu không có nguồn dữ liệu, ghi **NOT TESTED**, không bịa kết quả.

### Phần F — Prometheus annotation density

1. Nếu có Prometheus, thử query lab:
   ```promql
   up{job="checkout"}
   ```
2. Quan sát số marker khi có nhiều samples.
3. Thử query có filter:
   ```promql
   up{job="checkout"} == 0
   ```
4. Giải thích rằng nhiều samples 0 trong một khoảng Down vẫn sinh nhiều markers.
5. Thử Min step phù hợp trong lab, ghi giới hạn.
6. Vô hiệu/xóa query lab gây nhiễu sau khi quan sát.
7. Không gọi marker đầu tiên là incident start nếu chưa có impact evidence.

### Phần G — Alerting và correlation

1. Tìm một **alert state transition** mà tài khoản được phép xem.
2. Ghi trạng thái, timestamp, source.
3. Phân biệt thời điểm Firing với confirmed impact start.
4. Phân biệt Resolved với confirmed impact end.
5. Dùng Explore Prometheus xem metric trước/trong/sau region.
6. Nếu có Loki, đối chiếu log event times cùng service/environment.
7. Nếu có Tempo, xem trace mẫu và sampling/retention.
8. Ghi giả thuyết nguyên nhân riêng với bằng chứng.
9. Không tạo alert rule/notification thật chỉ để thêm annotation.

### Phần H — Save/readback

1. Save dashboard, reload, xác minh point/region đúng time.
2. Kiểm tra built-in annotation query Enabled.
3. Tắt/bật một annotation query để kiểm tra storage vs display.
4. Đổi service/environment variables khi có.
5. Đối chiếu quyền Viewer.
6. Nếu dùng provisioning/GitOps, kiểm tra cấu hình dashboard sau deploy.
7. Kiểm tra an toàn của tags/text khi chia sẻ dashboard.
8. Đánh dấu NOT TESTED cho bước thiếu data source/quyền.

### Phiếu nghiệm thu

| Mã | Tiêu chí hoàn thành |
|---|---|
| **AC-01** | Định nghĩa được point và region chính xác |
| **AC-02** | Tạo point bằng Ctrl/Cmd + click |
| **AC-03** | Tạo region bằng Ctrl/Cmd + drag |
| **AC-04** | Kiểm tra duration từ start/end được xác minh |
| **AC-05** | Không gọi point deploy là duration deploy |
| **AC-06** | Không gọi alert Firing là confirmed impact start khi chưa có bằng chứng |
| **AC-07** | Phân biệt one-off region và recurring Time regions |
| **AC-08** | Giải thích `time`, `timeEnd` và epoch milliseconds |
| **AC-09** | Phát hiện lỗi seconds/milliseconds/timezone |
| **AC-10** | Xác minh built-in query, Save và reload |
| **AC-11** | Nhận diện schema SQL annotation time/timeend/text/tags |
| **AC-12** | Lọc interval overlap đúng với time picker |
| **AC-13** | Nhận diện nguy cơ marker flood từ Prometheus continuous query |
| **AC-14** | Query tags/variables đúng service/environment |
| **AC-15** | Phân biệt annotation, alert rule, history và notification |
| **AC-16** | Xem Explore/Query inspector để xác nhận nguồn |
| **AC-17** | Không chốt end cho incident ongoing thiếu bằng chứng |
| **AC-18** | Không lộ dữ liệu nhạy cảm trong annotations/external share |
| **AC-19** | Save/reload/provisioning và quyền Viewer đã kiểm tra |
| **AC-20** | Có biên bản timestamp, source, text/tags, point/region output |

## 24. Checklist vận hành trước khi bàn giao

- [ ] Đã xác định câu hỏi điều tra mà annotation hỗ trợ.
- [ ] Point dành cho milestone; region có start/end đã kiểm chứng.
- [ ] Không tự đặt thời điểm end cho sự cố đang diễn ra.
- [ ] Không nhầm vùng bảo trì định kỳ với event đã xảy ra.
- [ ] UTC/local timezone và epoch unit đều rõ.
- [ ] Dashboard time range đủ để hiển thị event.
- [ ] Query interval chấp nhận region giao khung xem.
- [ ] Dashboard đã Save và built-in annotation query Enabled nếu dùng manual.
- [ ] Annotations không bị lọc nhầm bởi tag/variable/panel scope.
- [ ] Text/tags có service/environment/incident/change ID phù hợp.
- [ ] Không chứa token, secret, PII nhạy cảm hoặc link trái quyền.
- [ ] Annotation query từ Prometheus không làm dashboard tràn marker.
- [ ] Không có event trùng từ built-in + custom query/API retry.
- [ ] Màu, tags và mô tả có thể phân biệt trên giao diện.
- [ ] Không nhầm alert state change với user impact start/end.
- [ ] Không coi sự trùng thời gian là chứng cứ quan hệ nhân quả.
- [ ] Link sang metrics/logs/traces đúng service/tenant/time range.
- [ ] Traces sampling/retention được ghi khi dùng làm bằng chứng.
- [ ] Quyền RBAC và external sharing được review.
- [ ] Dashboard Save/reload và provisioning được readback.
- [ ] Có nguồn sự thật cho mốc start/end của sự kiện quan trọng.

## 25. Câu hỏi tự kiểm tra

1. Khi nào nên dùng point annotation thay vì region?
2. Một deployment start lúc 09:10 có chứng minh deploy kết thúc ngay lúc đó không?
3. Một incident 09:15–10:05 kéo dài bao nhiêu phút?
4. Vì sao không được tự coi marker deploy là impact start?
5. Thao tác Ctrl/Cmd + click khác Ctrl/Cmd + drag như thế nào?
6. Vì sao phải Save và reload dashboard trước khi tạo thủ công?
7. Built-in annotation query bị tắt có xóa manual annotations không?
8. `timeEnd` có vai trò gì trong region?
9. Lỗi nhập epoch seconds thay milliseconds khiến marker xuất hiện ở đâu?
10. Vì sao cần ghi timezone và không tự đổi UTC theo screenshot?
11. Một recurring Time region có chứng minh maintenance đã diễn ra không?
12. Tại sao query chỉ lọc event start có thể bỏ region đang giao khung xem?
13. Vì sao event_end null chưa đủ kết luận đó là point?
14. Query Prometheus `up` có thể làm dashboard đầy markers vì sao?
15. `up == 0` có tạo một marker duy nhất cho một outage không?
16. Vì sao LogQL log event không tự có mốc end của rollout?
17. Một span duration 430 ms có thể gọi là 50 phút outage không?
18. Điểm Alert Firing và incident impact start khác nhau thế nào?
19. Alert Resolved có chắc trùng confirmed impact end không?
20. Annotation màu đỏ có tự gửi notification không?
21. Tag filtering Match all khác Match any thế nào?
22. Nếu chọn checkout mà vẫn thấy deploy payment, nên kiểm tra điều gì?
23. Bản Save As có luôn mang manual annotations từ dashboard gốc không?
24. Tại sao API legacy và API mới cần kiểm tra phiên bản trước khi dùng?
25. Một region được lưu trong Grafana DB có tự xuất hiện trong dashboard JSON export không?
26. Vì sao Viewer có thể thấy metric nhưng không thấy annotations?
27. Tại sao externally shared dashboard dùng tag query có nguy cơ rò rỉ metadata?
28. Time picker relative có tái hiện chính xác incident tuần trước không?
29. Khi marker không khớp 5xx spike, Explore và Query inspector giúp tìm lỗi gì?
30. Điều kiện tối thiểu để kết luận một annotation region thể hiện thời lượng impact đáng tin là gì?

## Ghi nhớ

**Chú thích điểm** ghi một sự kiện tại một mốc. **Chú thích vùng** ghi một hoạt động hoặc trạng thái có start/end đáng tin. Cần tách thêm **Time regions định kỳ** khỏi region mô tả một incident thực, và tách **alert state transitions** khỏi confirmed user impact.

Grafana có thể lưu/hiển thị annotations qua manual built-in query, API và annotation queries từ Prometheus, Loki, PostgreSQL hoặc nguồn tương thích. Phải xác minh **định dạng timestamp, timeEnd, time range, labels, tags, quyền và loại panel**. Marker/trạng thái alert không tự chứng minh nguyên nhân, không sửa metric và không gửi notification.

Quy trình đáng tin là **ghi sự kiện đúng → chọn point/region theo ý nghĩa → xem timestamp/nguồn → hiển thị/lọc đúng → đối chiếu Prometheus/Loki/Tempo → Save/readback**. Nhờ đó đội vận hành đọc được **diễn biến** sự cố thay vì chỉ nhìn nhiều vạch màu rồi tự suy đoán.

## Tài liệu tham khảo

- [Grafana Docs — Annotate visualizations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/): point/region thủ công, built-in query, tag filters, Time regions định kỳ và cảnh báo external sharing.
- [Grafana Docs — Annotations HTTP API (legacy)](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/annotations/): endpoint legacy, `time`, `timeEnd`, dashboardUID, tags và RBAC.
- [Grafana Docs — Annotations HTTP API mới](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/annotations/): cấu trúc annotation resource và lưu ý phiên bản/API alpha.
- [Grafana Docs — PostgreSQL annotations](https://grafana.com/docs/grafana/latest/datasources/postgres/annotations/): columns `time`, `timeend`, `text`, `tags` cho point/region.
- [Grafana Docs — PostgreSQL query editor](https://grafana.com/docs/grafana/latest/datasources/postgres/query-editor/): macros `$__timeFrom()` và `$__timeTo()` để kiểm tra interval.
- [Grafana Docs — Prometheus annotations](https://grafana.com/docs/grafana/latest/datasources/prometheus/annotations/): query range, từng sample thành marker, Min step và field mappings.
- [Grafana Docs — View alert state history](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-alert-state-history/): trạng thái alert và phụ thuộc state-history backend.
- [Grafana Docs — Annotations list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/annotations/): danh sách annotations, metadata và điều hướng tới panel/dashboard.


