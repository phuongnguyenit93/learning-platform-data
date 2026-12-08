# Annotation bổ sung ngữ cảnh cho biến động dữ liệu như thế nào

## 1. Mục tiêu: biến một đường biểu đồ thành câu chuyện điều tra có chứng cứ

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các nguồn tương thích. Người học dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Trong chương **Chú thích và cảnh báo**, *annotation* (chú thích) là cách bổ sung **mốc sự kiện và bối cảnh vận hành** bên cạnh các đường đo, giúp người trực ca hiểu **điều gì đã thay đổi gần thời điểm metric biến động**.

Giả sử dashboard `checkout` có p95 latency tăng từ **180 ms lên 920 ms** lúc 14:08 và 5xx rate tăng từ **0,2% lên 6%** lúc 14:10. Nhìn hai đường đo, ta thấy triệu chứng nhưng chưa biết liệu lúc đó có triển khai phiên bản mới, đổi cấu hình, chuyển traffic hay gặp sự cố cơ sở dữ liệu. Một annotation:

> **14:00 — Deploy checkout v2.14.0** · môi trường prod · cluster payments-a · liên kết change request CHG-42

giúp người xem đặt giả thuyết liên quan đợt deploy. Tuy nhiên, **mốc deploy đứng trước lỗi không chứng minh deploy gây lỗi**; cần tiếp tục kiểm tra logs, traces, thay đổi nguồn và các nhóm được/không được ảnh hưởng.

Sau bài này, bạn có thể:

1. Giải thích annotation khác **metric**, **log event**, **trace**, **dashboard variable** và **Grafana-managed alert** như thế nào.
2. Phân biệt annotation **mốc thời điểm** và **khoảng thời gian**, chọn cách biểu diễn phù hợp sự kiện.
3. Tạo, đọc và kiểm chứng annotation **thủ công** hoặc **từ truy vấn** khi phiên bản Grafana và datasource hỗ trợ.
4. Thiết kế **text, title, tags, nguồn sự kiện, thời gian, phạm vi service/environment/region, đường liên kết** để người khác dùng được.
5. Đối chiếu annotation với các panel RPS, error rate, p95, saturation, log Loki và trace Tempo mà không nhầm **tương quan thời gian** với **quan hệ nhân quả**.
6. Xử lý **timezone, ingestion lag, timestamps sai, annotation quá dày, tag không nhất quán, quyền chỉnh sửa và provenance**.
7. Làm bài thực hành đánh dấu deploy, incident, rollback và xác minh phục hồi trên dashboard thử nghiệm.

> **Giới hạn phiên bản:** Thao tác tạo annotation, tùy chọn query annotation, API, vị trí menu và cơ chế hiển thị **alert state history** có thể khác theo phiên bản Grafana, datasource và phân quyền. Hãy kiểm tra giao diện cùng dữ liệu của hệ thống đang học; không coi mọi cách tạo annotation là tự động có trên mọi dashboard.

## 2. Annotation trả lời câu hỏi nào?

Một dashboard thông thường trả lời “**giá trị gì, ở đâu, khi nào?**”. Annotation bổ sung câu hỏi “**có sự kiện vận hành gì đáng chú ý quanh thời điểm đó?**”.

| Lớp dữ liệu | Ví dụ | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- | --- |
| **Metric** từ Prometheus | 5xx rate, requests/s, p95, DB pool pending | Mức độ và xu hướng thay đổi? | Không tự giải thích tác nhân gây ra biến động |
| **Log** từ Loki | `connection pool exhausted` lúc 14:09:32 | Một sự kiện cụ thể đã được ghi là gì? | Có thể bị sampling, thiếu hoặc trùng lines |
| **Trace** từ Tempo | Span checkout→db chờ 780 ms | Request/span cụ thể mất thời gian ở đâu? | Một trace không đại diện mọi requests; sampling/retention |
| **Annotation** | Deploy v2.14.0 lúc 14:00; rollback 14:17 | Mốc thay đổi/điều tra nào trùng hoặc gần biến động? | Là **ngữ cảnh**, không tự chứng minh nguyên nhân |
| **Alert state/event** | Rule `checkout_5xx_high` vào Firing | Hệ thống giám sát đã đánh giá điều kiện nào? | Phụ thuộc rule, lịch đánh giá, trạng thái No Data/Error |
| **Dashboard variable** | `environment=prod`, `service=checkout` | Người xem đang chọn tập dữ liệu nào? | Không xác nhận annotation cũng đã được lọc đúng |

**Annotation không phải phép tính**. Thêm một vạch “Deploy” lên biểu đồ không thay query, không tạo series và không sửa một tỷ lệ lỗi có mẫu số sai. Nó cũng không tự kích hoạt notification hoặc incident workflow.

Một annotation có giá trị khi người khác có thể xác minh **nguồn sự kiện** và hiểu **phạm vi** của nó. Ghi `Something changed` mà không có service, môi trường, thời gian và chi tiết thường mang lại rất ít ích lợi.

## 3. Hai cách biểu diễn thời gian: mốc điểm và khoảng

Một **point annotation** gắn với **một thời điểm**, ví dụ deployment bắt đầu lúc 14:00 hoặc cảnh báo chuyển trạng thái lúc 14:10. Một **region/range annotation** gắn với **khoảng từ thời điểm bắt đầu đến kết thúc**, ví dụ maintenance window 14:00–14:20 hoặc khoảng thời gian tác động được xác nhận.

| Sự kiện | Cách biểu diễn phù hợp | Điều cần ghi |
| --- | --- | --- |
| Một release mới được deploy lúc 14:00 | **Mốc điểm** | Lúc thực sự hoàn tất/khởi động rollout? |
| Rollout kéo dài từ 14:00 tới 14:06 | **Khoảng** nếu hỗ trợ | Start/end thật, không đánh đồng thời điểm click nút deploy |
| Đổi feature flag có hiệu lực lúc 14:03 | **Mốc điểm** | Flag, scope, actor/change ID được phép công khai |
| Maintenance window 13:30–14:30 | **Khoảng** | Đây là lịch bảo trì, không chắc downtime toàn khoảng |
| Alert Firing 14:10, Resolved 14:22 | **Các mốc hoặc khoảng trạng thái** khi nguồn/tính năng hỗ trợ | State changes khác thời gian lỗi thực bắt đầu |
| Incident được phát hiện 14:12, xác nhận kết thúc 14:30 | **Khoảng có định nghĩa rõ** | Thời gian phát hiện khác thời gian ảnh hưởng thực tế |

**Không tạo khoảng bằng phỏng đoán** nếu chỉ biết một timestamp. Nếu biết deployment bắt đầu nhưng chưa có kết thúc, dùng point annotation hoặc trạng thái **ongoing** theo tính năng thích hợp, thay vì vẽ bừa một vùng 30 phút.

Tương tự, **đường thẳng đứng** cho sự kiện không ngụ ý metric sẽ đổi ngay tại cùng timestamp: request đang chạy, cache, queue, rolling pods và thời gian thu thập đều có thể tạo độ trễ.

## 4. Dòng thời gian minh họa: từ triệu chứng đến giả thuyết

Tình huống **giả định**, cùng timezone `Asia/Ho_Chi_Minh`, ngày 08-12-2026:

| Thời điểm | Sự kiện/quan sát | Nguồn | Ý nghĩa điều tra |
| --- | --- | --- | --- |
| 13:55 | 5xx khoảng 0,2%; p95 khoảng 180 ms | Prometheus | Mức nền trước thay đổi |
| 14:00 | Bắt đầu rollout `checkout v2.14.0` | CI/CD deployment event | Annotation thay đổi cấu hình/runtime |
| 14:06 | Rollout hoàn thành | CI/CD/Kubernetes | Đánh dấu vùng rollout 14:00–14:06 nếu có dữ liệu |
| 14:08 | DB pool pending tăng | Metrics | Manh mối về bão hòa |
| 14:09 | Một số logs ghi timeout DB | Loki | Bằng chứng cho một dạng lỗi |
| 14:10 | 5xx tăng lên 6%, p95 lên 920 ms | Prometheus | Triệu chứng và thời gian ảnh hưởng |
| 14:12 | Alert rule vào Firing | Grafana Alerting, nếu được cấu hình | Thời điểm hệ thống cảnh báo phát hiện |
| 14:17 | Bắt đầu rollback | Change event | Một thay đổi phục hồi có thể liên quan |
| 14:20 | Lỗi giảm và traffic trở lại tương đương | Prometheus | Kiểm tra hiệu quả sau can thiệp |
| 14:23 | Alert chuyển Resolved | Alert state history | Trạng thái rule đã trở về bình thường |

```mermaid
flowchart TD
    A["13:55: metrics nền ổn định"] --> B["14:00–14:06: rollout"]
    B --> C["14:08: DB pending tăng"]
    C --> D["14:09: Loki timeout events"]
    D --> E["14:10: 5xx và p95 tăng"]
    E --> F["14:12: alert Firing"]
    F --> G["14:17: rollback"]
    G --> H["14:20: metrics phục hồi"]
    H --> I["14:23: alert Resolved"]
```

Có thể đưa **mốc 14:00, 14:06, 14:17** lên biểu đồ với tags rõ; mốc Alert Firing/Resolved có thể hiện thêm nếu nguồn annotation hoặc tính năng lịch sử trạng thái hỗ trợ. Không cần annotate mọi datapoint như 5xx 6% vì **đó là số đo đã có trên biểu đồ**; tập trung vào các sự kiện **bổ sung ngữ cảnh**.

## 5. Cấu trúc một annotation có thể kiểm chứng

Một annotation vận hành có thể gồm các thuộc tính logic sau; cách lưu thực tế phụ thuộc Grafana/API/datasource:

| Thuộc tính | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| **Timestamp** | `2026-12-08T07:00:00Z` | Mốc chính xác cho 14:00 UTC+7 |
| **End timestamp** nếu là khoảng | `2026-12-08T07:06:00Z` | Không biến một rollout sáu phút thành một điểm duy nhất nếu cần so diễn biến |
| **Title/summary** | `Checkout rollout v2.14.0` | Hiển thị ngắn, người xem quét được |
| **Text/description** | `Deployment started in payments-a; change CHG-42` | Nêu sự kiện, không gán nguyên nhân khi chưa chứng minh |
| **Tags** | `deploy`, `service:checkout`, `env:prod` | Nhóm/lọc sự kiện nếu tính năng và quy ước hỗ trợ |
| **Scope** | service checkout, prod, cluster payments-a | Tránh hiện event staging trên dashboard prod |
| **Source** | CI/CD deployment event, change system hoặc người tạo | Biết bằng chứng xuất phát từ đâu |
| **Reference** | Change ID, runbook hoặc đường dẫn đã phê duyệt | Có thể đối chiếu sau sự cố |
| **Actor/provenance** | Pipeline ID hoặc người tạo được phép | Phục vụ audit, sửa annotation sai |
| **Validity** | Confirmed, provisional hoặc corrected (theo quy ước tổ chức) | Phân biệt dữ kiện với giả thuyết |

Ví dụ một **mô hình sự kiện khái niệm**, không phải payload dùng trực tiếp cho mọi Grafana API:

```json
{
  "event_time_utc": "2026-12-08T07:00:00Z",
  "event_end_utc": "2026-12-08T07:06:00Z",
  "event_type": "deploy",
  "title": "checkout v2.14.0 rollout",
  "text": "Rollout window in prod/payments-a; change CHG-42",
  "tags": ["deploy", "service:checkout", "env:prod"],
  "service": "checkout",
  "environment": "prod",
  "reference": "CHG-42",
  "source": "ci-cd"
}
```

**Không ghi secrets, access token, email khách hàng hoặc raw log nhạy cảm vào text/tags/URL**. Annotation có thể được chia sẻ với người xem dashboard và qua những API/nguồn tích hợp, nên cần tuân thủ phân quyền và chính sách dữ liệu.

## 6. Annotation trong Grafana được tạo từ đâu?

Thực tế có nhiều đường tạo/nghiên cứu annotation; cần phân biệt:

| Cách | Dữ liệu xuất phát từ | Phù hợp | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Annotation thủ công** | Người dùng có quyền tạo/chỉnh chú thích | Ghi mốc điều tra, triển khai ad hoc có bằng chứng | Quyền, thời gian chính xác, trách nhiệm chỉnh sửa |
| **Annotation từ query** | Datasource chứa deployment/incident/change events | Tự động hiển thị những sự kiện có cấu trúc theo time range | Query field mapping, refresh, biến scope, duplicates |
| **Annotations lưu trong Grafana** | Annotation store/API của Grafana nếu được cấu hình | Lưu mốc chung cho dashboard hoặc hệ thống | Dashboard/panel association, tags, RBAC, retention |
| **Alert state annotations/history** | Một số cơ chế lịch sử thay đổi alert state | Đối chiếu lúc rule Pending/Firing/Resolved | Không mặc định tự hiện trong mọi panel/version |
| **External change/incident system** | CI/CD, ticketing, GitOps hoặc event pipeline | Nguồn chân lý về thay đổi | Cần tích hợp có kiểm soát, timestamp và quyền truy cập |

Một **annotation query** được định nghĩa ở mức dashboard (nơi bản Grafana có hỗ trợ) có thể trả **nhiều events phù hợp time range**. Điều đó khác với việc một người tạo **một annotation thủ công** trực tiếp khi đang điều tra.

**Không đồng nhất “annotation xuất hiện trên đồ thị” với “Grafana đã gửi alert”**. Một deployment annotation có thể xuất hiện khi không có alert; một alert có thể được gửi đi mà dashboard không có annotation tương ứng.

## 7. Thao tác tạo annotation thủ công theo quy trình an toàn

Trên một dashboard thực hành mà bạn có quyền sửa hoặc thêm annotation:

1. Mở dashboard và chọn **time range** chứa sự kiện cần đánh dấu.
2. Xác định **timestamp gốc** từ CI/CD, change log, monitoring hoặc incident record. Nếu sự kiện có độ dài, xác định start/end trước.
3. Mở chức năng **Add annotation** từ tương tác trên biểu đồ, menu dashboard hoặc khu vực editor mà **phiên bản đang dùng** cung cấp.
4. Chọn **đúng mốc thời gian hoặc khoảng**; không dựa vào vị trí nhấp gần đúng nếu có timestamp chính xác.
5. Nhập **text/title ngắn**, ví dụ `Deploy checkout v2.14.0 – prod/payments-a`.
6. Thêm **tags có quy ước** (`deploy`, `service:checkout`, `env:prod`), nếu giao diện hỗ trợ.
7. Thêm **reference đến change ID/runbook** đã phê duyệt nếu nơi nhập text/link hỗ trợ an toàn.
8. Lưu annotation, xem **marker/region** trên biểu đồ và mở thông tin chi tiết để xác minh.
9. Thử đổi **time range và timezone**: sự kiện có xuất hiện đúng khoảng không?
10. Thử bằng tài khoản Viewer hoặc người có quyền phù hợp để biết annotation có được nhìn thấy và chỉnh sửa đúng phân quyền không.

**Lưu ý UI:** có phiên bản tạo annotation qua thao tác nhấp trên panel Time series, có phiên bản khác thông qua menu/toolbar. Không phải mọi visualization đều cho tạo/sửa annotation theo cùng cách. Nếu không có quyền tạo, **không sửa trực tiếp database hay dashboard JSON** để vượt quyền; dùng bản thực hành hoặc nhờ người có trách nhiệm.

### 7.1. Khi nào cần sửa thay vì thêm một annotation mới?

Nếu lần đầu ghi `Deploy completed 14:00` nhưng CI/CD xác nhận thời điểm hoàn thành là **14:06**, hãy **sửa annotation hoặc đánh dấu correction** theo quy trình audit; đừng thêm một bản trùng không giải thích. Hai marker cùng nội dung nhưng khác timestamp khiến người sau tưởng có hai deployments.

## 8. Đọc annotation đúng trong Time series

Một annotation được hiển thị dưới dạng **marker, vạch thời gian hoặc vùng** tùy visualization và cấu hình. Người xem nên:

1. Xác định **mốc nằm trên trục X** thuộc timezone nào.
2. Mở tooltip/detail để đọc **text và tags**, không suy toàn bộ ý nghĩa từ màu marker.
3. Kiểm tra **service/environment/cluster** của annotation có phù hợp query của panel không.
4. So thời điểm annotation với **bắt đầu biến động**, **đỉnh lỗi**, **thời điểm điều tra phát hiện** và **thời điểm phục hồi**; chúng không nhất thiết trùng nhau.
5. Nếu marker không hiện, kiểm tra query annotation có trả sự kiện, giới hạn time range, bộ lọc tags, quyền xem và loại panel.
6. So với raw change record nếu câu hỏi có tác động cao; annotation có thể do người nhập nhầm.

**Ví dụ:** marker deploy ở 14:00 và 5xx tăng ở 14:10 **không phải bằng chứng đầy đủ về nguyên nhân**. Nhưng nó cung cấp một giả thuyết: “Có rollout hoàn thành 14:06, lỗi tăng sau đó 4 phút; hãy so tỷ lệ theo phiên bản và traces/DB pool”.

### 8.1. Trục X khác trục Y

Annotation thường đánh dấu **thời gian sự kiện**, không biểu diễn một giá trị số của metric. Nếu marker nằm gần đỉnh p95 trên hình, đừng suy annotation có giá trị latency bằng số trên trục Y tại vị trí đó.

Các event `rollback started` hay `maintenance ended` là thông tin **hành động**, không tự là tín hiệu đo **mức phục hồi**.

## 9. Query-driven annotations: khi sự kiện thay đổi được lưu thành dữ liệu

Khi tổ chức có bảng hoặc datasource lưu **deployments, feature flag changes, incident windows**, tạo annotation từ query giúp **không phải nhập thủ công mỗi lần deploy**.

Một luồng minh họa:

```mermaid
flowchart LR
    A["CI/CD hoặc change system"] --> B["Nguồn event có timestamp + scope"]
    B --> C["Annotation query theo dashboard time range"]
    C --> D["Chuẩn hóa time, text, tags"]
    D --> E["Grafana overlay lên Time series"]
    E --> F["Điều tra metric cùng khoảng"]
    F --> G["Mở change record / Loki / Tempo để kiểm chứng"]
```

Điều kiện để cách này đáng tin:
- Event store chứa **thời gian sự kiện thật**, không chỉ thời gian dữ liệu được ingest.
- Có thể lọc **environment, service, cluster hoặc region** tương ứng dashboard.
- Dữ liệu được **deduplicate**, có ID và cách phân biệt start/end nếu là khoảng.
- Text/tags mô tả **sự kiện** chứ không kết luận nguyên nhân khi chưa có bằng chứng.
- Người dùng có quyền **xem event source** hoặc ít nhất được truy cập thông tin đủ kiểm chứng.

Nếu datasource không hỗ trợ định dạng annotation query hoặc mapping mong muốn, **không tự giả định query Table thông thường sẽ tự biến thành annotations**; cần chọn kiểu query/visualization/integration được phiên bản hỗ trợ.

## 10. SQL annotation query: ví dụ sự kiện triển khai có scope

Giả sử PostgreSQL có bảng minh họa:

```text
deployment_events (
  event_time       timestamptz,
  event_end_time   timestamptz NULL,
  environment      text,
  service          text,
  cluster          text,
  change_id        text,
  event_type       text,
  title            text,
  description      text,
  tags             text
)
```

Một truy vấn về **mốc bắt đầu hoặc hoàn thành** trong khoảng đang chọn:

```sql
SELECT
  event_time AS "time",
  title,
  description AS "text",
  tags
FROM deployment_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
  AND service = 'checkout'
ORDER BY event_time ASC;
```

Khi datasource/plugin hỗ trợ annotations từ SQL, kết quả thường cần **field thời gian** và **text/title/tags** theo contract của phiên bản/plugin. Các alias ở trên là ví dụ tổ chức dữ liệu, **không bảo đảm mọi phiên bản chấp nhận nguyên dạng**; hãy xem documentation và trường mapping thực tế trong annotation query editor.

### 10.1. Query annotation theo variables

Nếu dashboard dùng variables `environment` và `service`, query phải bám đúng lựa chọn đó. Ví dụ ý tưởng với PostgreSQL/Grafana interpolation khi biến là single-value hoặc hỗ trợ multi-select:

```sql
SELECT
  event_time AS "time",
  title,
  description AS "text",
  tags
FROM deployment_events
WHERE $__timeFilter(event_time)
  AND environment IN (${environment:sqlstring})
  AND service IN (${service:sqlstring})
ORDER BY event_time ASC;
```

**Đây là ví dụ tùy thuộc datasource và định nghĩa variables.** Nếu `All` được định nghĩa đặc biệt, nó có thể cần cách query khác; không tự giả định `IN ('All')` trả mọi environments. Khi truyền input text, cần dùng interpolation/escaping chính xác, không ghép chuỗi SQL tùy tiện.

### 10.2. Sự kiện có khoảng bắt đầu–kết thúc

Nếu muốn vẽ **rollout 14:00–14:06** dưới dạng vùng và plugin hỗ trợ **time end field**, có thể chuẩn bị thêm `event_end_time` từ nguồn. Đừng đổi dữ liệu thành hai annotation trùng nội dung nếu hệ thống hỗ trợ range event đúng nghĩa; ngược lại, không tự giả định trường `timeend`/`timeEnd` ở SQL luôn được plugin nhận nếu chưa thử.

**Quan trọng với event kéo dài:** truy vấn chỉ `WHERE $__timeFilter(event_time)` có thể bỏ mất một sự kiện **bắt đầu trước mép trái time range nhưng còn kéo dài vào khoảng đang xem**. Với bảng có start/end, dùng điều kiện **interval overlap** khi có yêu cầu hiển thị vùng:

```sql
SELECT
  event_time AS "time",
  event_end_time AS "timeend",
  title,
  description AS "text",
  tags
FROM deployment_events
WHERE environment = 'prod'
  AND service = 'checkout'
  AND event_time <= $__timeTo()
  AND COALESCE(event_end_time, event_time) >= $__timeFrom()
ORDER BY event_time ASC;
```

Các macro thời gian và tên field cần **được xác minh với PostgreSQL datasource/annotation editor thực tế**. Mục tiêu ở đây là làm rõ **logic giao nhau giữa hai khoảng**, không hứa đoạn SQL trên hoạt động nguyên dạng ở mọi hệ Grafana.

## 11. Event từ Prometheus: metric nói trạng thái khác timestamp của thay đổi

Một số hệ thống phát metric hoặc counter kiểu `deployment_events_total` để ghi lại số deploys, hoặc metrics `kube_deployment_status_*` nói trạng thái workload. Một query Prometheus có thể cho thấy **có tăng counter hoặc đổi trạng thái**:

```promql
increase(
  deployment_events_total{
    environment="prod",
    service="checkout"
  }[5m]
)
```

Nếu exporter thực sự phát counter này, nó có thể hữu ích để phát hiện một thay đổi trong cửa sổ 5 phút. Nhưng:
- **Đỉnh `increase()` không xác định chính xác thời điểm deploy xảy ra**: query được đánh giá theo step/cửa sổ và scrape cadence.
- **Kubernetes rollout trạng thái** khác **sự kiện release đã hoàn thành**.
- Series có thể thiếu, reset hoặc được instrument khác nhau.
- Query annotation dựa trên Prometheus có thể cần kiểu/mapping riêng hoặc plugin chỉ hỗ trợ một tập kết quả nhất định.
- `deployment_events_total` chỉ là **tên metric giả định**; phải xác nhận trong nguồn thực.

**Khuyến nghị:** khi cần **mốc deploy có độ chính xác sự kiện**, ưu tiên bản ghi từ CI/CD, Kubernetes event hoặc change system có timestamp/provenance rõ. Metrics Prometheus vẫn rất hữu ích để **kiểm chứng những gì xảy ra trước/sau mốc đó**.

### 11.1. Ba panel metrics nên đặt cạnh annotation

**Requests/s:**

```promql
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[$__rate_interval])
)
```

**Tỷ lệ 5xx (%) khi có mẫu số dương:**

```promql
100 *
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

**p95 độ trễ từ classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Tên metrics/labels là **giả định**. p95 ví dụ có đơn vị **giây** nếu histogram bucket đo seconds; cần định dạng/đổi unit đúng khi hiển thị milliseconds. Error rate không hợp lệ khi mẫu số 0; missing 5xx series có thể làm kết quả vắng chứ không tự thành 0%.

Mục tiêu của ba panel này là **định lượng thay đổi quanh annotation**; annotation không sửa công thức hoặc tính đầy đủ dữ liệu.

## 12. Loki: dùng log sự kiện thay đổi làm bằng chứng bổ sung

Nếu hệ thống CI/CD hoặc ứng dụng ghi log có cấu trúc, Loki có thể giúp tìm thông điệp liên quan deploy, cấu hình hoặc rollback.

Ví dụ LogQL trên hệ thống giả định có labels `service_name` và `environment`:

```logql
{service_name="checkout", environment="prod"} |= "deployment"
```

Ví dụ khi event được ghi dạng JSON:

```json
{
  "event_type": "deployment_complete",
  "service_name": "checkout",
  "version": "v2.14.0",
  "environment": "prod",
  "change_id": "CHG-42",
  "event_time": "2026-12-08T07:06:00Z"
}
```

Dòng log giúp kiểm tra **event thực sự đã được ghi gì**. Tuy nhiên:
- Log timestamp và `event_time` trong JSON có thể khác nhau do batching/forwarding/ingest delay.
- Một deploy có thể sinh **nhiều log lines**; không nên tạo mỗi dòng một marker nếu đó là bản sao cùng event.
- Một nguồn có thể drop logs hoặc giới hạn retention.
- Query Logs trong Explore **không mặc nhiên là query annotation đã được cấu hình**. Chỉ khi tính năng datasource/phiên bản hỗ trợ mới có thể dựng overlay bằng query thích hợp.

**Thực hành tốt:** annotation text chứa **event ID/change ID** để đối chiếu với log hoặc change record; đừng chuyển raw log chứa secret thành annotation hiển thị rộng rãi.

## 13. Tempo: liên kết từ mốc thay đổi tới trace cụ thể

Khi annotation chỉ ra “rollout v2.14.0 hoàn tất 14:06”, Tempo có thể giúp kiểm tra **traces trước và sau rollout**. Ví dụ TraceQL minh họa tìm traces của checkout lâu hơn 500 ms khi instrumentation có attributes tương ứng:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Đây là **truy vấn tìm trace** theo điều kiện, không phải cách tự động tạo deployment annotation, không phải SLI toàn hệ thống. Traces có thể bị sampling, retention và ingest/search lag.

Một đường điều tra hợp lý:

1. Chọn khoảng **14:00–14:20** có annotation deploy.
2. Nhìn Time series p95, 5xx và RPS để xác định **khi nào** có thay đổi.
3. Mở Explore Loki tìm timeout, error class và version trong cùng service/region/time range.
4. Mở Tempo bằng **trace ID có thật** hoặc truy vấn TraceQL phù hợp, xem span DB/network chậm.
5. So **phiên bản canary và stable** nếu labels cho phép, thay vì quy mọi lỗi cho deploy.
6. Kiểm chứng bằng thay đổi sau rollback hoặc phép thử có kiểm soát khi phù hợp quy trình.

**Không tạo link “Open trace” từ annotation chỉ có change ID** nếu không có trace ID hoặc truy vấn đích cụ thể được thiết kế. Có thể link tới dashboard điều tra với variables service/version/time, rồi người dùng mới chọn trace thực.

## 14. Timezone, clock skew và ingest lag: một phút lệch có thể đổi giả thuyết

Annotation phải được so theo **thời điểm sự kiện**, không chỉ theo giờ được hiển thị. Các nguồn khác nhau có thể dùng:

- CI/CD event time lưu ISO 8601 UTC.
- Grafana dashboard hiển thị timezone từ browser hoặc cấu hình dashboard.
- Prometheus sample timestamp từ quá trình scrape và evaluation step.
- Loki event timestamp hoặc ingest timestamp tùy pipeline.
- Tempo span start time theo đồng hồ service/collector.
- Ticket/incident record ghi thời điểm con người **phát hiện**, không phải thời điểm lỗi bắt đầu.

Ví dụ 14:00 `Asia/Ho_Chi_Minh` ngày 08-12-2026 tương ứng **07:00 UTC** cùng ngày:

```text
2026-12-08 14:00:00 +07:00
          =
2026-12-08T07:00:00Z
```

Nếu một marker xuất hiện lệch 7 giờ, kiểm tra **timezone/parse timestamp** trước khi kết luận deployment diễn ra vào thời điểm khác.

### 14.1. Event time và ingest time khác nhau

Giả sử deployment đã hoàn tất 14:06, nhưng log event vào Loki lúc 14:09 do queue. Nếu tạo annotation từ **thời điểm ingest**, mốc sẽ lệch 3 phút; p95 tăng 14:08 có vẻ diễn ra **trước deploy**, dẫn tới giả thuyết sai.

Với query-driven annotations, cần quyết định:
- Timestamp event gốc hay ingest time được dùng?
- Nếu event time bị thiếu hoặc không đáng tin, có hiển thị provenance/độ trễ?
- Hệ thống có đồng bộ NTP, hay đồng hồ ứng dụng lệch đáng kể?
- Khi xử lý lại event lịch sử, annotation có được đặt ở **thời điểm xảy ra** không?

### 14.2. Rate windows và sampling che thời gian chính xác

Một điểm `rate(...[5m])` tại 14:10 dùng dữ liệu của **một cửa sổ khoảng năm phút**, không phải số request chỉ tại đúng 14:10. Nếu biểu đồ có step 1 phút, annotation 14:06 nằm giữa các điểm đánh giá. **Không khẳng định độ trễ nguyên nhân chính xác tới giây** chỉ từ một biểu đồ đã smoothing/aggregate.

## 15. Scope và dashboard variables: annotation có thể thuộc nhầm đối tượng

Dashboard cho phép chọn `environment`, `service`, `region` và `cluster`. Điều kiện lọc này **không có nghĩa mọi annotation query tự dùng các biến đó**.

Ví dụ:
- Metrics panel chọn `environment=prod`, `service=checkout`.
- Annotation query không lọc environment nên hiện `checkout staging deploy`.
- Người xem thấy marker ngay trước 5xx prod và gán nhầm nguyên nhân.

**Cần xác minh hai luồng song song:**

```mermaid
flowchart TD
    A["Dashboard variables: env, service, region"] --> B["Metric queries"]
    A --> C["Annotation queries hoặc event scope"]
    B --> D["Prometheus metrics theo đúng scope"]
    C --> E["Change events theo đúng scope"]
    D --> F["Overlay và đối chiếu"]
    E --> F
    F --> G["Kiểm tra title/tags/time/provenance"]
```

### 15.1. Biến All/multi-select

Nếu `service=All`, một annotation chỉ cho checkout có thể xuất hiện trên biểu đồ tổng tất cả service. Điều này **có thể hữu ích** nếu dashboard cố ý kể chuyện thay đổi trong hạ tầng, nhưng phải rõ marker thuộc **checkout** chứ không phải mọi services.

Khi một link hay annotation query dùng multi-select:
- Kiểm tra cách interpolation biến và cú pháp filter của datasource.
- Đừng coi `All` là mọi tenants/environments nếu quyền hoặc query chỉ cho một tập.
- Với annotations theo service, gắn **service name trong text/tags** để marker không mất ý nghĩa trên biểu đồ tổng hợp.
- Nếu scope không thể ghép chính xác giữa metrics và event source, **ghi chú giới hạn** thay vì suy diễn.

### 15.2. Annotation query và panel time override

Dashboard dùng `Last 30m`, nhưng panel baseline dùng `Last 24h`. Annotation query có thể chạy theo time range dashboard hoặc cơ chế khác tùy cấu hình; không mặc định marker hiển thị đầy đủ trên mọi panel có override. Kiểm tra **phạm vi query annotation**, phạm vi panel và đường thời gian thực để biết tại sao marker vắng hoặc xuất hiện khác dự đoán.

## 16. Thiết kế taxonomy tags: ít nhưng có thể tìm và lọc

Tags hữu ích khi dashboard có nhiều sự kiện từ nhiều nguồn. Một quy ước đơn giản:

| Nhóm tag | Ví dụ | Mục đích |
| --- | --- | --- |
| **Loại sự kiện** | `deploy`, `rollback`, `config-change`, `incident`, `maintenance` | Lọc các loại thay đổi |
| **Service** | `service:checkout` | Phân biệt khi nhiều service chung dashboard |
| **Environment** | `env:prod` | Tránh lẫn staging và production |
| **Cluster/region** | `cluster:payments-a`, `region:ap` | Liên hệ phạm vi triển khai |
| **Team** | `team:payments` | Định hướng người chịu trách nhiệm |
| **Nguồn** | `source:ci-cd`, `source:manual` | Biết event được tạo thế nào |

Chọn **quy ước chính xác một kiểu đặt tên**; đừng trộn `production`/`prod`/`prd` hoặc `deploy`/`deployment` cho cùng một ý nghĩa nếu không có mapping. Tags nên **ổn định và hữu hạn**: không nên đưa unique request IDs hoặc hàng nghìn giá trị high-cardinality vào tags chỉ để lưu chi tiết mà có thể đặt trong event body/reference.

**Tags không phải cơ chế phân quyền**. Người có quyền xem một annotation có thể thấy tags; không ghi secret và không xem tag `team:payments` như ranh giới bảo vệ dữ liệu.

### 16.1. Đặt text phân biệt dữ kiện và giả thuyết

Tốt:
- `14:00 – rollout checkout v2.14.0 started, CI/CD CHG-42`.
- `14:17 – rollback started, incident INC-128`.
- `14:20 – 5xx rate observed below 0.5%, verification ongoing`.

Dễ gây hiểu sai:
- `14:00 – v2.14.0 broke production` khi chưa kiểm chứng.
- `14:17 – fixed` ngay lúc bắt đầu rollback.
- `14:20 – healthy` khi traffic bằng 0 hoặc telemetry đã stale.

**Ghi sự kiện trước, kết luận sau**, kèm nguồn bằng chứng.

## 17. Đặt liên kết trong annotation để người điều tra truy tới nguồn

Một annotation hữu ích có thể có **change ID, deployment URL, incident ticket hoặc runbook link** theo khả năng hiển thị của hệ thống. Khi người trực nhấp vào marker, họ cần biết:

- Release/feature flag/version cụ thể nào thay đổi.
- Ai/đội nào đã thực hiện theo dữ liệu audit được phép xem.
- Đối tượng nào nằm trong rollout.
- Đường tới changelog, CI/CD, incident timeline hoặc dashboard chi tiết.
- Thời gian phù hợp để so trước/sau.

Không mặc định annotation text luôn được render như **HTML có link bấm**; khả năng Markdown/URL linking tùy bản Grafana và chính sách sanitize. Nếu môi trường chỉ cho text, dùng **mã change/incident** để người xem tra cứu qua hệ thống chuẩn.

**An toàn đường dẫn:**
- Không đính API tokens, session cookies hoặc credentials vào query string.
- Không gắn thông tin khách hàng/PII không cần thiết.
- Kiểm tra domain đích được tổ chức cho phép; đừng tự tạo external URL chứa raw labels/log data.
- Không tin URL parameter để thực thi RBAC; người xem cần quyền thực tại hệ thống đích.

## 18. Annotation và Grafana Alerting: bổ trợ nhưng không thay thế nhau

Đây là điểm đặc biệt quan trọng trong chương **Chú thích và cảnh báo**:

| Khía cạnh | Annotation | Grafana-managed alert rule |
| --- | --- | --- |
| Mục tiêu chính | **Giải thích/đánh dấu ngữ cảnh theo thời gian** | **Đánh giá điều kiện và tạo trạng thái cảnh báo** |
| Đầu vào | Manual event, annotation query, hệ thống thay đổi, một số state-history | Metrics/queries, biểu thức, thresholds và lịch evaluation |
| Hành vi | Marker/region trên biểu đồ, thông tin sự kiện | Pending/Firing/Normal/No Data/Error và quy trình notification theo cấu hình |
| Gửi notification? | **Không tự động** chỉ vì xuất hiện annotation | Có thể qua contact points/routing nếu cấu hình |
| Có chứng minh nguyên nhân? | Không | Không; rule cho thấy điều kiện giám sát được thoả |
| Mốc thời gian | Event time/start-end | Thời điểm rule đánh giá/chuyển trạng thái |
| Quản trị | Quyền tạo/sửa/xem chú thích, provenance | Quyền sửa rules, contact points, policies, silences |
| Thiếu dữ liệu | Annotation có thể vắng hoặc query rỗng | Rule có chính sách No Data/Error riêng |

Một alert rule chuyển **Firing** lúc 14:12 không có nghĩa lỗi bắt đầu đúng 14:12. Rule có thể dùng evaluation interval, pending period, query window và thời gian ingest; biến động thực bắt đầu trước đó.

Tương tự, annotation `incident resolved` lúc 14:23 có thể do người vận hành ghi hoặc hệ thống incident cập nhật; cần biết đó là **quyết định quy trình** hay trạng thái rule. Không xem một annotation “Resolved” như bằng chứng mọi dịch vụ con đã phục hồi.

### 18.1. Khi cần cả hai

Một dashboard điều tra có thể vừa:
- Hiển thị **deployment/rollback annotations**.
- Hiển thị **alert state transitions** nếu tích hợp hỗ trợ.
- Có **metrics 5xx, p95, traffic, saturation** để đánh giá trạng thái thực.
- Có **links tới Logs/Traces** để kiểm tra nguyên nhân.

Mỗi lớp trả lời một câu hỏi khác; đặt chúng cạnh nhau giúp người dùng phân biệt **sự kiện**, **triệu chứng**, **cảnh báo** và **bằng chứng**.

## 19. Đọc chuỗi sự kiện mà không mắc ngụy biện tương quan

Một annotation gần điểm tăng latency khiến con người dễ kết luận “chính sự kiện đó gây ra lỗi”. Để kiểm chứng, cần ít nhất các góc nhìn sau:

1. **Thứ tự thời gian:** thay đổi có diễn ra **trước** triệu chứng theo event time đáng tin không?
2. **Phạm vi:** lỗi chỉ xảy ra ở **version, region hoặc cluster được deploy** hay lan sang cả nhóm không đổi?
3. **Cơ chế kỹ thuật:** logs/traces/metrics có cho thấy thay đổi đó gây ảnh hưởng đến DB pool, timeout, retry hoặc tài nguyên không?
4. **Nguyên nhân thay thế:** traffic surge, dependency outage, lỗi mạng, autoscaling, thay đổi quyền hoặc mất telemetry có thể giải thích triệu chứng không?
5. **Can thiệp/phục hồi:** sau rollback hoặc config revert, các SLI có cải thiện **trong khi traffic và mẫu số vẫn hợp lệ** không?
6. **Phản chứng:** cùng version đã chạy ở nơi khác không lỗi? Một phiên bản cũ có chịu chung dependency incident không?

Một deploy annotation **là gợi ý kiểm tra**, không là bản án. Ngay cả khi rollback xong và lỗi giảm, vẫn cần xét thời gian, traffic, cache và thay đổi đồng thời.

### 19.1. Tránh “post hoc” bằng bảng chứng cứ

| Giả thuyết | Tín hiệu ủng hộ | Tín hiệu phản bác | Thao tác tiếp theo |
| --- | --- | --- | --- |
| Deploy v2.14.0 gây timeout | Error chỉ tăng trên pods v2.14.0; traces chờ DB | Pods v2.13 cũng lỗi tương tự | Tách metrics theo version và region |
| Database pool cạn độc lập deploy | Pool pending tăng trước thời điểm rollout; DB logs cảnh báo | Chỉ v2.14 có connection leak | Kiểm tra số connection và stack traces |
| Traffic surge gây bão hòa | RPS tăng trước p95 | RPS ổn định, chỉ một route lỗi | Kiểm tra load theo route/version |
| Telemetry bị lỗi | Scrape health giảm, sample age tăng | Gateway metrics vẫn cho số liệu tươi | Kiểm tra pipeline và đối chiếu datasource |

**Không suy “không có annotation” là “không có thay đổi”**. Nguồn annotation có thể không bao phủ mọi hệ thống hoặc query không tải được event.

## 20. Quy tắc hiển thị để annotation hữu ích, không che khuất tín hiệu

Một dashboard có thể có hàng trăm sự kiện mỗi giờ. Nếu vẽ tất cả trên Time series, markers/regions chồng nhau gây nhiễu, thậm chí che những xu hướng quan trọng.

**Chọn theo câu hỏi:**
- Dashboard **tổng quan trực ca**: hiển thị deploy, rollback, incident/maintenance có ảnh hưởng lớn đến service.
- Dashboard **theo service**: thêm feature flag/config changes và rollout milestones.
- Dashboard **điều tra sâu**: có thể hiển thị event ở pod/cluster/route cụ thể.
- Dashboard **hạ tầng**: chỉ hiện change events thuộc cluster/node/dependency liên quan.

### 20.1. Cách giảm nhiễu

- Gắn tags nhất quán; dùng **enable/disable hoặc filter annotation queries** nếu tính năng hỗ trợ.
- Giới hạn event query theo **time range, environment, service**.
- Gộp duplicate events từ cùng deployment ID thay vì lặp từng log line.
- Giữ text ngắn ở marker; chi tiết trong change record.
- Ưu tiên biểu diễn **khoảng rollout** nếu biết start/end, không tạo hàng loạt marker từng pod khi mục tiêu là service-level.
- Không dựa vào **chỉ màu sắc** để phân biệt event type; dùng title/tags rõ.
- Kiểm tra Time series trên màn hình hẹp, nơi marker dày dễ chồng.

Một dashboard không nên cần người xem đóng hết annotations mới thấy đường 5xx. Annotation là lớp bổ sung, **không là nội dung chính che mất metrics**.

## 21. Query annotation: hiệu năng, tính toàn vẹn và phân quyền

Annotations từ datasource là **truy vấn bổ sung**. Khi nhiều dashboard/panels dùng query nặng với time range dài, chúng có thể tăng tải lên PostgreSQL, Loki hoặc hệ thống sự kiện.

### 21.1. Giữ query phù hợp

- **Lọc ở datasource** theo time range và scope trước khi trả dữ liệu lớn.
- Dùng **index trên thời gian và các khóa lọc** nếu phù hợp thiết kế nguồn và được quản trị phê duyệt.
- Tránh query toàn bộ log 90 ngày rồi parse event type ở UI.
- Có chính sách **retention/archival** cho events quan trọng; không giả định logs/traces giữ lâu bằng dashboard.
- Với multi-select hoặc All, kiểm tra **số events** và time-to-load để tránh hàng nghìn markers.
- Không dùng refresh 5s để dò một nguồn change record chỉ được cập nhật mỗi vài phút nếu không có lý do.

### 21.2. Nguồn sự kiện có thể bị trùng hoặc sửa

- Một CI/CD job có thể retry và gửi cùng event nhiều lần.
- Một change request có thể đổi trạng thái “approved → started → completed”.
- Một incident ticket có thể cập nhật thời gian bắt đầu sau khi điều tra.
- Một deployment có thể rollback giữa chừng; không gộp mọi lần retry thành một “completed” nếu semantics khác nhau.

Cần **stable event ID**, quy ước dedup/version và provenance. Nếu một marker được chỉnh thời gian, người điều tra lịch sử cần hiểu đó là **correction**, không phải hai sự kiện độc lập.

### 21.3. Quyền truy cập và tenant isolation

Query annotation chạy qua datasource có thể cần quyền khác metrics panel. Nếu dashboard Viewer thấy metrics nhưng không thấy annotation, có thể do **datasource permissions/tenant scope**, không phải do không có deploy.

**Không giải quyết bằng token nhúng trong URL hoặc annotation text**. Thực thi bảo mật ở datasource và hệ thống sự kiện, kiểm tra theo tài khoản có quyền thấp. Tags `env:prod` không phải cơ chế ngăn người staging đọc sự kiện prod.

## 22. Case study: deploy marker trùng với spike nhưng nguyên nhân là dependency

**Bối cảnh giả định:** Dashboard checkout prod có annotation “Deploy v2.14.0 started” lúc 14:00. Từ 14:08, p95 tăng và 14:10 5xx tăng lên 6%. Nhóm vận hành nghi deploy gây lỗi và chuẩn bị rollback ngay.

Tuy nhiên, kiểm tra bảng thời gian cho thấy **DB connection pool pending tăng từ 13:58** ở cả checkout v2.13 (stable) và v2.14 (canary). Loki ghi `database connection timeout` ở nhiều service dùng chung pool trước khi rollout checkout bắt đầu. Tempo có traces chờ kết nối DB từ cả hai phiên bản.

### 22.1. Phân tích theo từng bước

1. **Đọc annotation:** xác định chính xác `started 14:00` khác `completed 14:06`. Check CI/CD record `CHG-42`.
2. **Kiểm tra mốc sớm nhất:** DB pool pending tăng 13:58, tức trước deploy. Điều này làm giả thuyết “deploy là nguyên nhân khởi phát duy nhất” yếu đi.
3. **Kiểm tra nhóm đối chứng:** stable v2.13 cũng lỗi, nên rollout chưa đủ giải thích toàn bộ ảnh hưởng.
4. **Kiểm tra traffic:** RPS vẫn gần mức nền; 5xx denominator có dữ liệu tươi, không phải do mất scrape.
5. **Mở Loki và Tempo:** tìm timeout DB, so span durations, service/region và thời gian.
6. **Tạo annotation điều tra:** `13:58 – DB pool pending began rising (observed), investigation INC-128` với nguồn metrics, không ghi `DB root cause confirmed` khi chưa đủ bằng chứng.
7. **Xác nhận khắc phục dependency:** sau can thiệp theo runbook và quyền, pool pending, latency, 5xx đều giảm trong khi traffic còn bình thường.
8. **Ghi kết luận đã kiểm chứng:** nếu có root cause analysis, cập nhật incident record và các annotations liên quan, giữ mốc sự kiện gốc.

### 22.2. Bài học

Deploy marker **đã làm đúng nhiệm vụ**: thu hút sự chú ý đến một thay đổi gần spike. Sai lầm là xem annotation như **bằng chứng nhân quả duy nhất**. Annotation tốt giúp **đặt và loại bỏ giả thuyết có hệ thống**, không làm thay việc đọc metrics, logs, traces và đánh giá phạm vi.

## 23. Thực hành A: tạo annotation thủ công cho một rollout

Thực hành trên **dashboard học tập hoặc bản sao**, không ghi annotation giả vào production. Nếu không có quyền tạo annotation, hãy thiết kế bản mô phỏng và ghi nhận giới hạn.

### Bước 1 — Chuẩn bị dashboard

Tạo hoặc chọn dashboard có **Time series requests/s, 5xx rate và p95** cho service `checkout`. Chọn time range chứa sự kiện giả định 14:00–14:30 cùng ngày và timezone xác định. Đảm bảo panel thể hiện unit và dữ liệu mẫu hợp lệ.

### Bước 2 — Kiểm chứng nguồn thời gian

Dùng event demo `2026-12-08T07:00:00Z` = `14:00 UTC+7` và rollout end `2026-12-08T07:06:00Z`. Nếu dashboard dùng UTC, kiểm tra marker ở 07:00, không phải 14:00.

### Bước 3 — Tạo annotation

Thêm annotation `Checkout rollout v2.14.0 started` tại 14:00 với tags `deploy`, `service:checkout`, `env:prod`, nguồn `ci-cd-demo`. Nếu hỗ trợ range annotation, thêm/biểu diễn vùng rollout 14:00–14:06 với text rõ.

### Bước 4 — Thử biểu đồ

- Đổi giữa Last 30m và absolute time đúng incident.
- Thu nhỏ time range và thử timezone UTC/local.
- Mở tooltip/detail, kiểm tra title, time, tags và context.
- Nếu annotation xuất hiện ở staging dashboard, sửa scope/query/tag theo thiết kế.

### Bước 5 — Thêm mốc rollback

Đánh dấu `Rollback started 14:17` nhưng **không** ghi `Incident fixed 14:17`. Sau đó dùng các metrics xác nhận **phục hồi** khi lỗi giảm, p95 giảm, traffic và freshness vẫn hợp lệ.

### Bước 6 — Kiểm tra lưu và quyền

Lưu theo quyền, reload, mở bằng tài khoản Viewer nếu có. Ghi những marker Viewer thấy, những thao tác sửa/xóa Viewer không được phép, và có chỗ nào cần cập nhật nguồn quản lý dashboard.

## 24. Thực hành B: annotation từ truy vấn và đối chiếu ba tín hiệu

Nếu môi trường có PostgreSQL/nguồn change events với data phù hợp, làm thêm:

1. **Tạo bảng sự kiện demo** trong môi trường đã được cấp phép, hoặc sử dụng bảng có sẵn và được phép truy vấn. Không tạo dữ liệu giả trong nguồn vận hành thật.
2. Xây query annotation từ `event_time, title, text, tags` theo phần 10, xác minh mapping mà datasource/plugin hỗ trợ.
3. Cho hai events `deploy start 14:00`, `deploy complete 14:06` và `rollback start 14:17`. Nếu có range event, thử điều kiện overlap khi time range bắt đầu giữa rollout.
4. Kiểm tra đổi `environment=prod` sang staging có làm events prod biến mất hay không; nếu không, kiểm tra query annotation có dùng variable.
5. Thử `service=All` hoặc multi-select, đo số markers và phân biệt tags của từng service.
6. Mở Explore Prometheus và đọc error rate, RPS, p95 quanh các markers; không suy cause từ sự trùng thời gian.
7. Mở Explore Loki tìm log deployment/timeout cùng service/time range, xác minh event time khác ingest time nếu có.
8. Mở Tempo tìm traces chậm với trace ID/query hợp lệ; ghi hạn chế về sampling và khả năng truy vấn.
9. Thử **duplicate deployment ID** trong bản demo; mô tả cách phát hiện và loại bản sao ở nguồn/query thay vì ẩn thủ công từng marker.
10. Save/reload và kiểm tra annotation query còn hoạt động. Nếu dashboard được **provisioning/Git** quản lý, thay đổi thông qua nguồn được phép, không sửa thủ công rồi để bị ghi đè.

### 24.1. Tiêu chí nghiệm thu

| Hạng mục | Kết quả mong đợi |
| --- | --- |
| Event time | Marker đúng timestamp; timezone chuyển đổi nhất quán |
| Point/range | Deploy start là mốc, rollout window có start/end rõ nếu có dữ liệu |
| Nội dung | Title/text nêu sự kiện, service, environment và nguồn tham chiếu |
| Query filter | Metrics và annotation cùng scope/time; staging không lẫn prod |
| Tương quan | Người học nêu giả thuyết nhưng không khẳng định nhân quả khi chưa có bằng chứng |
| Cross-signal | Có đối chiếu Prometheus, Loki, Tempo theo dữ liệu/khả năng thực tế |
| Alerting | Phân biệt alert state transition với annotation change event |
| No data | Không coi marker vắng nghĩa không deploy hoặc telemetry khỏe |
| Bảo mật | Không có secret/PII, quyền Viewer và datasource phù hợp |
| Readback | Save/reload, marker và tags vẫn chính xác |

## 25. Sự cố thường gặp: vì sao annotation không hiện hoặc hiện sai?

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Có deploy nhưng không thấy marker | Time range không chứa event, annotation query disabled hoặc filter sai | Xem time picker, query và raw change record |
| Marker lệch 7 giờ | UTC/local timezone bị parse sai | Đối chiếu ISO timestamp với offset |
| Marker ở lúc log được ingest thay vì lúc deploy | Dùng ingest timestamp | Sử dụng event time có provenance |
| Có hai marker giống nhau | CI/CD retry, hai nguồn cùng ghi hoặc duplicated event | So change/deployment ID và nguồn |
| Dashboard prod có annotation staging | Annotation query không lọc environment | Xem variables và query được thực thi |
| Service=All làm rất nhiều marker | Query không giới hạn scope/Top events | Dùng tags/filters và phân lớp dashboard |
| Marker xuất hiện nhưng click không có chi tiết | Text/title/tags thiếu hoặc visualization hạn chế | Kiểm tra model annotation và khả năng UI |
| Người tạo thấy annotation, Viewer không thấy | Datasource permissions/tenant khác | Test bằng quyền Viewer |
| Point có trên dashboard nhưng mất khi zoom | Range/time query không giao nhau hoặc panel override | Kiểm tra from/to và event interval overlap |
| Vùng maintenance chưa kết thúc bị mất | Chỉ query theo start time hoặc end null | Định nghĩa ongoing/overlap cho nguồn |
| Alert Firing nhưng không có annotation tương ứng | Alert history/annotation query chưa được tích hợp | Xem alert state history và cấu hình dashboard |
| Marker hiển thị Resolved nhưng 5xx còn cao | Thời điểm rule/state khác service health | Kiểm tra rule conditions, RPS, p95, no-data |
| Có marker deploy gần spike nhưng version khác không lỗi | Correlation không đủ chứng minh cause | So cohorts theo version/region, logs/traces |
| Annotation query chậm | Event store không lọc time/scope, quá nhiều rows | Tối ưu query/index trong quy trình vận hành |
| Text chứa dữ liệu nhạy cảm | Sao chép raw log/CI token vào annotation | Loại thông tin ở nguồn, kiểm tra quyền và audit |
| Sau reload annotation biến mất | Chưa lưu đúng chỗ, query/provisioning đổi hoặc nguồn tạm thời lỗi | Phân biệt manual store, query và config nguồn |

## 26. Checklist và bài tập tự đánh giá

### 26.1. Checklist trước khi chia sẻ dashboard có annotations

- [ ] Tôi biết annotation biểu diễn **sự kiện nào**, không chỉ một đường thay đổi giá trị đã có.
- [ ] Đã chọn **point** hay **range** theo thời lượng sự kiện thật.
- [ ] Timestamp dùng **event time có timezone/provenance**, không vô tình dùng ingest time.
- [ ] Title và text có **service, environment, hành động, phiên bản/ID tham chiếu** khi phù hợp.
- [ ] Tags nhất quán, không chứa secret hoặc ID độ nhạy cao không cần thiết.
- [ ] Annotation query (nếu có) dùng **time range và variables** phù hợp với metrics.
- [ ] Các events từ **staging** không bị diễn giải như production changes.
- [ ] Query annotation không trả **nhiều bản trùng** cho một event ID.
- [ ] Người xem có thể **mở chi tiết, tìm nguồn hoặc change record** có quyền.
- [ ] Tôi phân biệt **thời điểm deploy started/completed** với **thời điểm metric biến động**.
- [ ] Tôi không dùng một annotation gần spike làm **bằng chứng nhân quả duy nhất**.
- [ ] Đã đọc **RPS, error rate, p95, saturation** để kiểm chứng xu hướng trước/sau.
- [ ] Nếu dùng Loki/Tempo, đã kiểm tra **labels, sampling, retention, ingest lag**.
- [ ] Đã phân biệt annotation thủ công/query-derived với **Grafana-managed alerting và notification**.
- [ ] Vắng marker không tự được hiểu là “không có thay đổi”.
- [ ] Đã kiểm tra UI trên màn hình hẹp, markers không che đồ thị.
- [ ] Đã xác minh **quyền Viewer, datasource permissions, tenant isolation**.
- [ ] Sau Save/reload hoặc provisioning đúng quy trình, annotations vẫn hiện như mong đợi.

### 26.2. Câu hỏi

**Câu hỏi 1 — định nghĩa:** Annotation bổ sung điều gì mà Time series 5xx rate không có? Vì sao nó không thay thế LogQL/TraceQL hoặc Alerting rule?

**Câu hỏi 2 — thời gian:** Deploy bắt đầu lúc `14:00+07:00`, hoàn tất `14:06+07:00`. Một marker lưu `2026-12-08T14:00:00Z` xuất hiện lệch thế nào? Cần sửa ở tầng nào?

**Câu hỏi 3 — tương quan:** Error rate tăng lúc 14:10, annotation deploy ở 14:00. Hãy nêu ít nhất ba loại bằng chứng bổ sung để kiểm tra giả thuyết deploy gây lỗi.

**Câu hỏi 4 — query-derived:** Một maintenance window bắt đầu 13:50 và kết thúc 14:20, nhưng dashboard đang xem 14:00–14:15. Vì sao query chỉ lọc `event_time BETWEEN 14:00 AND 14:15` làm mất sự kiện? Điều kiện tổng quát nào đúng hơn?

**Câu hỏi 5 — biến scope:** Dashboard `environment=prod` hiển thị marker deploy staging. Những nơi nào bạn cần kiểm tra trước khi xóa sự kiện?

**Câu hỏi 6 — alerting:** Alert Firing lúc 14:12, nhưng metric bắt đầu xấu lúc 14:08. Có bắt buộc dữ liệu sai không? Vì sao?

**Câu hỏi 7 — bảo mật và quản trị:** Một người sao chép raw CI/CD log chứa token vào annotation text. Vì sao đây là vấn đề ngay cả khi panel 5xx chỉ hiển thị số vô hại?

### 26.3. Đáp án định hướng

- **1:** Annotation ghi **mốc/sự kiện vận hành** như deploy, rollback, maintenance, incident; Time series đo số; logs/traces chứa sự kiện/chuỗi xử lý cụ thể; alert rule đánh giá điều kiện. Chúng bổ trợ nhau, không thay thế.
- **2:** `14:00Z` là **21:00 ở UTC+7**, lệch **7 giờ** so với ý định 14:00 tại Việt Nam. Lưu đúng `07:00Z` hoặc `14:00+07:00`, xác nhận cách parse/hiển thị timezone.
- **3:** So theo version/region/pod, kiểm tra DB/queue/saturation, logs Loki/traces Tempo, traffic và các nguyên nhân thay thế; theo dõi sau rollback với đủ dữ liệu.
- **4:** Event bắt đầu trước mép trái nhưng **vẫn đang diễn ra** trong khoảng. Dùng điều kiện overlap: `start <= view_end` và `end >= view_start`, với chính sách end null rõ.
- **5:** Kiểm tra annotation query có tham chiếu environment variable, tags/source event, scope dashboard/panel, quyền datasource và time range; không xóa một event đúng chỉ vì query hiển thị sai.
- **6:** Không; alert evaluation window, pending duration, scrape/ingest lag và lịch đánh giá có thể khiến Firing muộn hơn mốc biến động thực.
- **7:** Annotation là dữ liệu được hiển thị/lưu và có thể chia sẻ/API truy cập; text chứa token có thể làm lộ credential. Phải loại hoặc vô hiệu hóa token qua quy trình bảo mật, sửa nguồn và xem audit/phân quyền.

**Ghi nhớ:** **annotation thêm “điều gì đã diễn ra quanh thời điểm đó?” vào “số đo đã thay đổi ra sao?”**. Một chú thích có giá trị cần đúng thời gian, đúng phạm vi, đủ nguồn để kiểm chứng và không phán đoán nhân quả vượt quá chứng cứ. Hãy dùng annotation cùng Prometheus, Loki, Tempo và Alerting để tái dựng diễn biến sự cố, rồi đối chiếu trước–sau thay vì chỉ nhìn một marker gần đỉnh biểu đồ.

