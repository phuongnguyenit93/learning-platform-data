# Dùng Annotations list để tổng hợp sự kiện cần xem

Một biểu đồ tỷ lệ HTTP 5xx của dịch vụ `checkout` tăng lúc 09:12. Cũng trong ca trực, hệ thống vừa triển khai phiên bản mới lúc 09:05 và rollback lúc 09:18. Nếu chỉ nhìn đồ thị, người trực biết **khi nào chỉ số thay đổi**, nhưng chưa có một danh sách gọn để nhắc lại **những sự kiện vận hành nào xảy ra gần thời điểm đó**. Grafana cung cấp visualization **Annotations list**: một panel liệt kê các annotations có thể truy cập, giúp người xem lọc sự kiện theo phạm vi dashboard, thời gian và tags, rồi mở ngữ cảnh của sự kiện để điều tra.

Điểm mấu chốt: **Annotations list tổng hợp dấu mốc/sự kiện đã được ghi nhận, không phải bảng cảnh báo đang firing và cũng không tự chứng minh nguyên nhân gốc của một sự cố**. Chúng ta dùng nó để sắp xếp bằng chứng, liên kết với metrics, logs, traces và tạo một lối quay lại thời điểm cần xem.

Bài học thuộc chương **Chú thích và cảnh báo** trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Phạm vi module là thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này tập trung vào **sử dụng Annotations list để tổng hợp, lọc, đọc và điều hướng qua các sự kiện quan trọng** trong quy trình ấy.

Sau bài học, bạn có thể:

- Giải thích annotation event là gì và vì sao panel **Annotations list** khác đường chú thích trên Time series, **Alert list** và một bảng logs.
- Chọn phạm vi sự kiện bằng **Query filter: This dashboard/All dashboards**, **Time range: This dashboard/None**, **Tags** và **Limit**.
- Quyết định nên hiển thị **user, time, tags**, chọn **Link target: Panel/Dashboard** và đặt **Time before/Time after** để điều tra.
- Xây quy ước tags, nội dung sự kiện, múi giờ và định danh dịch vụ giúp lọc chính xác và tránh nhầm nguồn.
- Liên hệ annotations triển khai, bảo trì, alert state, đổi cấu hình và incident với Prometheus, Loki, Tempo mà không khẳng định nhầm tương quan thành nguyên nhân.
- Chẩn đoán danh sách rỗng, thiếu sự kiện, nhiều bản ghi trùng, đường link sai đích, giới hạn kết quả và vấn đề quyền/retention.
- Tạo một Annotations list trong Grafana lab, thực hiện kịch bản sự cố có bằng chứng đối chứng và bàn giao cấu hình đủ để người khác tái hiện.

## 1. Annotation là sự kiện có ngữ cảnh, không phải số đo

Trong Grafana, **annotation** là một thông tin gắn với một thời điểm hoặc một khoảng thời gian để đánh dấu điều cần chú ý trên dữ liệu. Ví dụ:

- Triển khai bản `checkout v2.4.1` ở production.
- Bắt đầu một cửa sổ bảo trì database.
- Phát hiện một thay đổi cấu hình gateway.
- Ghi nhận một trạng thái alert được hệ thống đưa vào lịch sử annotations theo cơ chế tương ứng.
- Đánh dấu thời điểm ca trực xác minh một giả thuyết hoặc rollback.

Với dashboard metrics, annotation có thể hiện như **dấu mốc/đường thẳng đứng** hoặc **vùng khoảng thời gian** trên visualization hỗ trợ. Với **Annotations list**, các sự kiện được tập hợp thành một **danh sách** để tìm và mở nhanh ngữ cảnh.

### 1.1. Những thuộc tính cần quan tâm

| Thuộc tính | Ví dụ | Tại sao cần |
| --- | --- | --- |
| **Event time** | `2026-12-01 09:05:00 UTC` | Căn với điểm bất thường của telemetry |
| **Event end time** (nếu là vùng) | `09:20:00 UTC` | Biết sự kiện kéo dài bao lâu |
| **Text/description** | `Deploy checkout v2.4.1 hoàn tất` | Hiểu bản chất sự kiện |
| **Tags** | `deploy`, `service:checkout`, `env:prod` | Lọc có chủ đích |
| **Dashboard/panel association** | Dashboard dịch vụ checkout | Quyết định phạm vi truy vấn và link đích |
| **Creator/source** | Người trực, automation, hệ thống alert | Đánh giá nguồn gốc thông tin |
| **Context link** (khi có) | Runbook, deployment ID, incident ID | Mở bằng chứng chi tiết ở hệ thống phù hợp |

Không phải annotation nào cũng có đầy đủ các trường này. Một annotation tạo bằng tay có thể chỉ có thời gian, mô tả và tags; annotation từ nguồn khác có cấu trúc khác. **Các thuộc tính mà Annotations list thực sự nhận/hiển thị phải được kiểm tra trên phiên bản Grafana và nguồn annotations đang sử dụng.**

### 1.2. Điểm sự kiện và vùng sự kiện

| Loại | Minh họa | Cách đọc |
| --- | --- | --- |
| **Point annotation** | Deploy lúc `09:05` | Một mốc xảy ra sự kiện |
| **Region/range annotation** | Bảo trì từ `09:00` đến `09:30` | Một khoảng đang diễn ra tác động hoặc hoạt động |
| **Alert state annotation** (nếu có) | Firing/normal theo thời điểm ghi nhận | Dấu mốc lịch sử trạng thái, không phải trạng thái hiện hành |

Nếu event bắt đầu trước phạm vi dashboard và kết thúc trong phạm vi, cần kiểm tra cách phiên bản/nguồn xử lý **overlap của region với khoảng query**. Không được giả định mọi truy vấn đều có cùng quy tắc “chạm mép khoảng cũng được hiển thị”.

### 1.3. Sự kiện và phép đo trả lời hai câu hỏi khác nhau

```mermaid
flowchart TD
    D["Deploy v2.4.1 lúc 09:05"] --> A["Annotation event"]
    M["Prometheus: 5xx tăng từ 09:12"] --> G["Time series"]
    L["Loki: timeout logs 09:11–09:20"] --> E["Bằng chứng chi tiết"]
    T["Tempo: traces có dependency chậm"] --> E
    A --> Q["Annotations list: xem chuỗi sự kiện"]
    G --> Q
    Q --> H["Chọn mốc và mở panel/dashboard"]
    H --> E
    E --> C["Đối chiếu thời gian, labels, dữ liệu"]
    C --> R["Kết luận có căn cứ; chưa tự khẳng định nhân quả"]
```

Một deployment và một đợt lỗi xảy ra gần nhau **chỉ là tương quan theo thời gian**. Có thể do deploy, dependency, traffic, cấu hình mạng hoặc telemetry bị thiếu. Annotations list giúp đặt câu hỏi đúng, không trả lời thay quá trình điều tra.

## 2. Annotations list khác những panel có tên gần giống như thế nào?

| Thành phần | Nó hiển thị gì? | Dùng khi |
| --- | --- | --- |
| **Annotations list** | Danh sách các annotation events được truy vấn theo phạm vi, thời gian và tags | Cần mục lục các sự kiện vận hành để mở lại ngữ cảnh |
| **Dấu annotation trên Time series** | Mốc hoặc vùng sự kiện vẽ trên đường chỉ số | Muốn thấy sự kiện nằm ở đâu so với diễn biến metrics |
| **Alert list** | Các alert/rule instances theo trạng thái hiện hành và bộ lọc alert của visualization | Cần ưu tiên những alert đang cần xử lý |
| **Alert rule / notification** | Logic đánh giá ngưỡng và gửi thông báo theo chính sách | Cần phát hiện, định tuyến và thông báo sự cố |
| **Table/Logs panel** | Các rows từ query source như SQL/Loki | Muốn xem dữ liệu chi tiết hoặc tự thiết kế schema sự kiện |
| **Incident/change management** | Quy trình ghi nhận, phê duyệt, owner, timeline và trạng thái nghiệp vụ | Cần hệ thống ghi nhận chính thức và audit |

### 2.1. Annotations list không tự tạo alert

Một annotation ghi “5xx tăng” là **dữ liệu sự kiện**; nó không định nghĩa điều kiện `rate(errors)/rate(total) > threshold`, evaluation interval, pending period, contact point hay notification policy. Muốn có alert thật, cần cấu hình **Grafana Alerting hoặc hệ thống alert tương ứng**.

Ngược lại, việc một alert từng firing có thể tạo dấu mốc trong lịch sử annotation theo cơ chế/version được dùng, nhưng **không có nghĩa mọi alert trong toàn tổ chức tự xuất hiện trong Annotations list**. Cần xác minh loại annotation nào thực sự được lưu, phạm vi dashboard và chính sách lưu trữ.

### 2.2. Alert list không thay thế lịch sử sự kiện

Theo cách hoạt động của visualization Alert list trong Grafana hiện đại, mục tiêu chính là **trạng thái alert hiện tại**; nó không phải danh sách đầy đủ mọi alert lịch sử trong time range của dashboard. Vì vậy:

- Dùng **Alert list** để biết hệ thống đang có alert nào firing/pending/no data theo cấu hình.
- Dùng **Annotations list** để tìm các dấu mốc sự kiện đã ghi nhận trong một phạm vi/lịch sử thích hợp.
- Dùng **alert history/incident system** khi cần điều tra toàn bộ vòng đời của alert với độ đầy đủ và audit được đảm bảo.

**Không suy rằng Annotations list rỗng tức không có alert nào từng xảy ra.**

### 2.3. Annotations list khác annotation query

**Annotation query** ở cấp dashboard/nguồn xác định những events được lấy ra và dùng để vẽ dấu mốc trên visualizations hỗ trợ. **Annotations list** là một **visualization** hiển thị danh sách các annotations nó truy xuất theo các tùy chọn Query filter, Time range và Tags.

Một nguồn annotation query khác với các annotations được tạo và lưu trong Grafana có thể có phạm vi/đường truy xuất riêng. **Không mặc định Annotations list tự tổng hợp mọi event của mọi plugin data source chỉ vì trên một biểu đồ có vẽ dấu annotation.** Kiểm tra loại nguồn, cách lưu và những annotations thực sự xuất hiện trong panel phiên bản đang sử dụng.

## 3. Những nguồn sự kiện có thể đưa vào quy trình

### 3.1. Annotation thủ công trong dashboard

Grafana hỗ trợ tạo annotation trên visualizations tương thích khi dashboard đã được lưu và built-in annotation query đang bật. Trong phiên bản hỗ trợ, người có quyền có thể:

1. Mở dashboard đã lưu và xem một Time series hoặc panel có hỗ trợ annotation.
2. Chọn điểm/cử chỉ tạo annotation theo giao diện hiện có.
3. Nhập mô tả ngắn, tags và thời điểm; lưu.
4. Kiểm tra dấu mốc xuất hiện trên panel và annotation có mặt trong Annotations list khi phạm vi/query filter tương ứng.

Đừng thử sửa annotation trên production nếu quyền/tác động chưa rõ; dùng dashboard lab cho bài thực hành.

### 3.2. Annotation tạo qua API hoặc tự động hóa

Một pipeline CI/CD hoặc công cụ quản lý thay đổi có thể ghi sự kiện triển khai vào Grafana thông qua **API annotation được phiên bản cho phép**, với xác thực/ủy quyền phù hợp. Các trường phổ biến về mặt ý niệm:

```json
{
  "event_time_utc": "2026-12-01T09:05:00Z",
  "text": "checkout v2.4.1 deployed",
  "tags": [
    "deploy",
    "service:checkout",
    "env:prod",
    "team:orders"
  ],
  "deployment_id": "deploy-1234"
}
```

**Đây là bản ghi khái niệm, không phải JSON request hợp lệ dành cho một endpoint Grafana cụ thể.** Tên trường, định dạng timestamp, dashboard/panel association và API paths thay đổi theo API/version; không POST trực tiếp đoạn này. Xem tài liệu **Annotations HTTP API** của Grafana instance để biết schema chính xác. Thực hành an toàn với annotation thủ công trong lab trước.

Ưu điểm của tự động hóa là có thể giảm ghi chép thiếu nhất quán; nhược điểm là sự kiện trùng/lỗi thời gian/mapping service có thể được tạo hàng loạt. Cần chủ sở hữu nguồn, quy ước tags, quyền và cách phát hiện trùng.

### 3.3. Annotation từ nguồn telemetry hoặc alert

Một số data sources cung cấp **annotation query** dựa trên sự kiện được lưu tại nguồn. Ví dụ có thể dùng logs deploy hoặc record thay đổi để vẽ dấu mốc trên time-series, tùy plugin/version. Không giả định một LogQL/TraceQL query bình thường tự trở thành annotation; phải cấu hình đúng cơ chế annotation query và output theo yêu cầu của data source.

Nếu cần lịch sử alert, phải kiểm tra cơ chế ghi nhận alert state annotations hoặc hệ thống lịch sử của rule thực tế; không tự chuyển mỗi thay đổi giá trị metric thành một annotation “alert” nếu rule chưa đánh giá như vậy.

## 4. Bộ tùy chọn của Annotations list cần nắm chắc

Trong các phiên bản Grafana có visualization **Annotations list**, phần cấu hình chính có thể gồm:

| Nhóm | Tùy chọn | Tác dụng |
| --- | --- | --- |
| **Panel options** | Title, Description | Giải thích danh sách này dùng cho ca trực nào |
| **Annotation query** | **Query filter** | Chọn annotations của dashboard hiện tại hoặc mọi dashboard trong tổ chức |
| **Annotation query** | **Time range** | Có hay không giới hạn theo khoảng thời gian dashboard |
| **Annotation query** | **Tags** | Chỉ lấy annotations khớp tiêu chí tags |
| **Annotation query** | **Limit** | Giới hạn số kết quả; tài liệu hiện hành nêu giá trị mặc định **10** |
| **Display** | **Show user** | Hiện/ẩn thông tin người tạo |
| **Display** | **Show time** | Hiện/ẩn thông tin thời gian của annotation |
| **Display** | **Show tags** | Hiện/ẩn các tags; có thể hỗ trợ lọc trực tiếp trong panel |
| **Link behavior** | **Link target** | Chọn mở **Panel** hoặc **Dashboard** có sự kiện |
| **Link behavior** | **Time before/Time after** | Mở ngữ cảnh trước/sau mốc annotation; mặc định tài liệu nêu **10m** mỗi phía |

Các tên/nhóm menu có thể dịch chuyển giữa phiên bản, đặc biệt trên UI mới. Hãy xác minh thực tế trước khi viết runbook nội bộ. **Không nhầm Limit của Annotations list với Max items của Alert list**: hai panel phục vụ những dữ liệu khác nhau.

### 4.1. Một cấu hình mẫu dễ hiểu cho ca trực

```text
Panel title    : Sự kiện cần kiểm tra — checkout
Query filter   : This dashboard
Time range     : This dashboard
Tags           : service:checkout, env:prod
Limit          : 30
Show user      : On (nếu phù hợp chính sách)
Show time      : On
Show tags      : On
Link target    : Dashboard
Time before    : 15m
Time after     : 30m
```

Đây là **phương án đề xuất để thử trong lab**, không phải lựa chọn bắt buộc. Nếu annotations được ghi ở một dashboard triển khai riêng, **This dashboard** có thể không lấy được sự kiện đó; lúc ấy cần xem **All dashboards** trong cùng tổ chức, đi kèm tags, quyền và giới hạn phù hợp.

## 5. Query filter: sự kiện của dashboard hay toàn tổ chức?

Tùy chọn **Query filter** giải quyết câu hỏi **“cần tìm annotations ở phạm vi dashboard nào?”**. Theo giao diện được tài liệu Grafana mô tả, hai lựa chọn chính là:

| Query filter | Phạm vi | Ví dụ phù hợp | Điều cần nhớ |
| --- | --- | --- | --- |
| **This dashboard** | Annotations gắn với dashboard đang chứa panel Annotations list | Dashboard checkout có các ghi chú điều tra tự tạo | Không mặc định lấy annotations ghi trên dashboard khác |
| **All dashboards** | Annotations từ các dashboards trong **tổ chức Grafana hiện tại** | Dashboard SRE tổng hợp deploy và incidents nhiều dịch vụ | Không đồng nghĩa xuyên mọi org, tenant hoặc mọi external data source |

### 5.1. Khi nào chọn This dashboard?

Chọn khi người dùng muốn một danh sách **ngắn, có nghĩa riêng với dashboard**:

- Các mốc thay đổi mà nhóm phụ trách dashboard đã ghi nhận.
- Các ghi chú điều tra đặt ngay trên biểu đồ sức khỏe dịch vụ.
- Một khu vực dành cho ca trực xem các annotations tạo ở dashboard đó.

Điểm mạnh: phạm vi hẹp, dễ hiểu. Điểm yếu: người trực có thể **không thấy deployment được ghi ở dashboard CI/CD khác**, dù nó tác động tới service đang xem.

### 5.2. Khi nào chọn All dashboards?

Chọn khi cần một **mục lục sự kiện vận hành xuyên nhiều dashboard** của cùng tổ chức, ví dụ:

```text
Dashboard A — Checkout metrics:
  09:12  Investigating elevated 5xx

Dashboard B — Release operations:
  09:05  Deploy checkout v2.4.1
  09:18  Rollback checkout v2.4.1

Dashboard C — Platform maintenance:
  09:00–09:30  Database maintenance
```

Nếu Annotations list ở Dashboard A chọn **All dashboards**, có tags phù hợp và các bản ghi nằm trong phạm vi truy cập, người trực **có cơ hội** thấy các sự kiện ở B/C và đối chiếu thời gian.

Nhưng “All dashboards” **không phải truy vấn toàn bộ dữ liệu của công ty**:

- Nó có phạm vi **Grafana organization** hiện tại.
- Kết quả có thể chịu **quyền, tags, time range, limit, retention và loại annotation được lưu**.
- Nếu CI/CD không tạo annotation vào nguồn Grafana mà danh sách truy xuất, sẽ không có bản ghi để liệt kê.
- Không mặc định mọi event của Loki/Tempo/Prometheus biến thành annotation.

**Thử nghiệm đối chứng:** tạo một annotation ở Dashboard A và một ở Dashboard B trong **lab org**, rồi chuyển Query filter giữa This dashboard và All dashboards. Ghi lại **số kết quả và nguồn của từng bản ghi**, không dựa vào cảm giác vì danh sách trông dài hơn.

### 5.3. Phạm vi rộng phải đi cùng lọc đúng

Một panel All dashboards không có tags và time limit có thể trả nhiều sự kiện không liên quan tới ca trực. Không nên giải quyết chỉ bằng Limit nhỏ; vì Limit sẽ loại mất một số sự kiện dù bạn chưa biết **sự kiện nào quan trọng hơn**. Thay vào đó:

1. Xác định mục tiêu: checkout production, tất cả incidents của nhóm orders, hay mọi deploy gần đây?
2. Chọn Query filter phù hợp.
3. Chọn Time range, tags theo mục tiêu.
4. Đặt Limit đủ cho nhu cầu duyệt thực tế.
5. Kiểm tra không gian hiển thị, quyền và đường link.
6. Nếu cần báo cáo đầy đủ theo tháng, dùng nguồn/khả năng truy vấn lịch sử được hệ thống hỗ trợ thay vì xem Annotations list như export đầy đủ.

## 6. Time range: xem sự kiện quanh sự cố hay không giới hạn theo dashboard?

Tùy chọn **Time range** trong Annotations list thường có:

- **This dashboard**: giới hạn danh sách theo time range của dashboard chứa panel.
- **None**: không dùng dashboard time range làm giới hạn cho truy vấn danh sách.

### 6.1. This dashboard cho điều tra theo khoảng đã biết

Giả sử người trực chọn:

```text
Dashboard From: 2026-12-01T09:00:00Z
Dashboard To:   2026-12-01T09:40:00Z
Time zone: UTC
```

Nếu có sự kiện deploy lúc 09:05, rollback 09:18 và thay đổi config lúc 10:20, lựa chọn This dashboard nhằm hiển thị những annotations **thuộc khoảng query tương ứng**; sự kiện 10:20 ngoài phạm vi có thể không xuất hiện.

Điều này hữu ích khi cần đặt câu hỏi: **“Trong lúc 5xx tăng từ 09:12 tới 09:18, những thay đổi nào đã được ghi nhận gần đó?”**

### 6.2. None không có nghĩa toàn bộ lịch sử được tải

Với Time range = None, danh sách không bị giới hạn bởi time picker của dashboard theo tùy chọn này. Tuy vậy, kết quả **vẫn có thể bị giới hạn bởi**:

- **Limit** số kết quả.
- Tags và Query filter.
- Quyền truy cập và tổ chức.
- Chính sách retention/cleanup hoặc lịch sử chưa từng được ghi.
- Hành vi truy xuất, pagination và version của backend.

Không khẳng định rằng chọn None + Limit 100 là đã tìm thấy **toàn bộ annotations của mọi năm**.

### 6.3. Relative vs absolute time

| Time picker | Khi dùng | Rủi ro khi chia sẻ |
| --- | --- | --- |
| **Last 1 hour** | Trực hiện tại; tìm mốc thay đổi vừa xảy ra | Mở lại sau một ngày là khoảng khác |
| **Last 24 hours** | Xem thay đổi gần đây | Khó tái hiện chính xác khi sự cố đã qua |
| **Absolute From–To** | Incident review, hậu kiểm, bàn giao | Cần ghi timezone và mốc chính xác |

Với một incident có thời điểm rõ, dùng absolute From–To hoặc link do Grafana tạo cho đúng window. Nếu annotations được ghi bằng thời gian địa phương nhưng dashboard hiển thị UTC, **không đổi timestamp tùy ý**; xác minh event time gốc, timezone hiển thị và clock của hệ thống tạo annotation.

### 6.4. Region annotation cắt qua mép khoảng

Một vùng bảo trì từ **08:50–09:20**, trong khi dashboard chỉ xem **09:00–09:10**:

- **Về nghiệp vụ**, bảo trì có tác động trong khoảng quan sát.
- **Về cách query/list hiển thị**, cần kiểm tra liệu backend/version xét **start time**, **overlap** hay điều kiện khác đối với region annotation.

Nếu sự kiện không hiện, không lập tức kết luận “không có bảo trì”. Hãy thử nới From–To bao trọn vùng và đối chiếu bản ghi gốc.

## 7. Tags: bộ lọc dùng chung giữa các nhóm

Tags giúp danh sách không bị biến thành một hộp văn bản tùy hứng. Với quy ước ổn định, người trực có thể chọn đúng **loại sự kiện, service, môi trường và nhóm phụ trách**.

### 7.1. Một taxonomy thực tế

| Chiều phân loại | Ví dụ tags | Công dụng |
| --- | --- | --- |
| Loại sự kiện | `deploy`, `rollback`, `maintenance`, `incident` | Lọc chuỗi thay đổi |
| Dịch vụ | `service:checkout`, `service:inventory` | Chọn phạm vi service |
| Môi trường | `env:prod`, `env:staging` | Tránh trộn lab và production |
| Nhóm sở hữu | `team:orders`, `team:platform` | Truy vết người chịu trách nhiệm |
| Khu vực | `region:ap-southeast-1` | Phân biệt rollout theo region |
| Hệ thống | `component:gateway`, `component:database` | Điều tra phụ thuộc |
| Tham chiếu | `release:v2.4.1` | Kết nối lịch sử phiên bản |

Một annotation:

```text
Time: 2026-12-01T09:05:00Z
Text: Deployed checkout v2.4.1 to production
Tags:
  deploy
  service:checkout
  env:prod
  team:orders
  release:v2.4.1
```

Người trực chọn **service:checkout** và **env:prod** nhằm thu hẹp phạm vi. Tuy nhiên **cách kết hợp nhiều tags** (AND/OR, cách escape, hành vi khi click một tag trong view mode) cần được xác minh trên phiên bản đang dùng; không tự suy từ một thử nghiệm với duy nhất một tag.

### 7.2. Tags không phải dashboard variables

Dashboard có biến `service` chọn Value `checkout`. Điều này **không tự bảo đảm** Annotations list lọc theo tag `service:checkout` chỉ vì tên giống. Đây là hai cơ chế:

- **Dashboard variable** điều khiển truy vấn/hiển thị của những thành phần có tham chiếu nó.
- **Annotation tag filter** xác định tập annotations trong danh sách theo cấu hình.

Ở nơi Grafana hỗ trợ interpolation biến trong trường Tags của Annotations list, có thể cân nhắc dùng Value tương ứng, nhưng **phải thử cú pháp và kết quả thực tế**. Nếu phiên bản không hỗ trợ, dùng filter tĩnh, dashboard riêng hoặc cơ chế truy vấn được hỗ trợ thay vì giả vờ liên kết đã tự động hoạt động.

### 7.3. Tag chuẩn phải có nguyên tắc đặt tên

Không nên lẫn `production`, `prod`, `env:prod` và `environment:production` cho cùng ý nghĩa rồi kỳ vọng một filter sẽ tự nhận diện tất cả. Chọn một quy ước:

- Dùng key tiền tố `service:`, `env:`, `team:`, `region:` ổn định.
- Ghi rõ có phân biệt chữ hoa/thường hay không.
- Hạn chế nội dung tự do trong tags; để văn bản chi tiết ở description.
- Nếu ID giữa Loki/Prometheus/Tempo khác nhau, xây mapping chuẩn thay vì gọi mọi tên hiển thị là cùng service.
- Dùng release/deployment ID có nguồn gốc rõ; không đặt token, địa chỉ khách hàng, bí mật trong tags.

### 7.4. Tags có thể lọc ngay trong view mode

Tài liệu Grafana mô tả khả năng để trống bộ lọc Tags ở editor, rồi **chọn các tags hiển thị trong kết quả ngay trên panel** để lọc trong lúc xem. Điều này giúp người trực chuyển nhanh từ toàn bộ sự kiện gần đây sang chỉ `deploy` hoặc `service:checkout`.

Nhưng lọc tương tác ở view mode không có nghĩa đã thay query filter/lưu cấu hình dashboard cho người xem khác. Nếu muốn một danh sách **mặc định chỉ có sự kiện checkout production**, đặt điều kiện rõ trong cấu hình được lưu và kiểm tra sau reload.

### 7.5. Tags không cấp quyền

Gắn tag `env:prod` lên sự kiện **không** làm người xem có quyền production, cũng không ngăn người không có quyền xem nếu backend/organization đã cấp quá rộng. Quyền truy cập cần được cấu hình ở Grafana và các hệ thống liên quan, không dựa vào việc ẩn tags hoặc thiết kế dropdown.

## 8. Limit: số mục thấy được khác số sự kiện đã có

Theo tài liệu Annotations list, **Limit mặc định là 10**. Đây là giá trị dễ dẫn tới một sai lầm vận hành: khi danh sách hiển thị 10 annotations, người trực tưởng chỉ có 10 sự kiện.

Ví dụ, trong một khoảng 09:00–10:00 hệ thống ghi 26 annotations liên quan tới checkout. Nếu Limit = 10, panel có thể trả tối đa một tập con 10 kết quả. **Không được kết luận 16 sự kiện còn lại không tồn tại**. Cần xem thứ tự/điều kiện truy vấn, nới Limit và so với nguồn nếu muốn đánh giá độ đầy đủ.

### 8.1. Cách chọn Limit theo nhu cầu

| Tình huống | Hướng chọn |
| --- | --- |
| Dashboard ca trực cần 5–10 mốc đáng chú ý | Limit vừa phải, lọc cụ thể theo tags và thời gian |
| Incident review kéo dài nhiều giờ | Tăng Limit đủ bao phủ sự kiện của đúng service |
| Nhiều dashboards cùng org tạo nhiều annotations | Chọn tags/time filter trước, sau đó Limit |
| Cần export **toàn bộ** lịch sử phục vụ audit | Không dùng số dòng Annotations list làm bằng chứng đầy đủ; dùng nguồn/API/báo cáo có kiểm chứng |

### 8.2. Có phải Limit luôn lấy các sự kiện “quan trọng nhất”?

Không. **Limit giới hạn số kết quả**, không đồng nghĩa xếp theo severity, tác động khách hàng hay mức độ liên quan. Ngay cả khi backend trả theo một thứ tự thời gian, annotation được tạo muộn **không tự quan trọng hơn** deployment gây sự cố.

Nếu muốn danh sách “sự kiện cần xem” thật sự hữu ích:

1. Giới hạn nguồn và cửa sổ trước.
2. Chuẩn hóa tags phân loại.
3. Đặt Limit đủ để không mất sự kiện trọng yếu trong ca trực.
4. Khi cần ưu tiên theo mức độ ảnh hưởng, bổ sung runbook/incident management hoặc bảng sự kiện được phân loại, không kỳ vọng Limit tự làm điều đó.

### 8.3. Đừng dùng Limit để che dữ liệu lỗi hoặc trùng

Một automation tạo 200 bản sao cùng một deploy có thể làm Limit 10 chỉ hiển thị các bản trùng. Cách xử lý đúng là **tìm nguyên nhân tạo trùng**, chỉnh pipeline hoặc chính sách ghi annotation, rồi kiểm tra lại; không giảm Limit xuống 1 để dashboard trông sạch.

## 9. Display: Show user, Show time, Show tags

Tùy chọn Display của Annotations list giúp cân bằng **ngữ cảnh điều tra** và **mật độ thông tin**.

| Tùy chọn | Nên bật khi | Cần lưu ý |
| --- | --- | --- |
| **Show user** | Cần biết ai đã ghi nhận mốc hoặc nguồn được Grafana hiển thị | Có thể làm lộ định danh người dùng; tôn trọng quyền và chính sách nội bộ |
| **Show time** | Cần đối chiếu chính xác thứ tự deploy/alert/rollback | Kiểm tra timezone và ý nghĩa mốc thời gian được hiển thị |
| **Show tags** | Cần nhận biết loại sự kiện, service, environment và lọc trực tiếp | Tags quá dài hoặc không chuẩn làm panel khó đọc |

### 9.1. Event time và creation time có thể khác nhau

Ví dụ một người trực **đến 09:40 mới ghi annotation mô tả deployment đã xảy ra 09:05**. Vì thế có thể tồn tại:

- **Thời điểm sự kiện:** 09:05.
- **Thời điểm tạo bản ghi:** 09:40.
- **Thời điểm người trực xem:** 10:00.

Ở các phiên bản/API, những trường thời gian hiện ra hoặc cách tài liệu mô tả “Show time” cần kiểm tra cụ thể. Không lấy dấu thời gian hiển thị làm **thời điểm xảy ra sự kiện** khi annotation được tạo hồi tố nếu chưa xác minh trường nguồn.

### 9.2. Show user là metadata, không tự xác minh tính đúng

Một annotation được tạo bởi người dùng có quyền không có nghĩa nội dung chính xác. Một annotation do automation tạo cũng không bảo đảm deploy thành công; có thể đó chỉ là lúc job **bắt đầu**. Văn bản nên phân biệt:

- `Deployment started` — job bắt đầu.
- `Deployment completed` — pipeline báo hoàn tất.
- `Deployment validated` — các health checks đã được xác nhận.
- `Rollback started/completed` — hai mốc khác nhau.

Nếu annotations list hiện nhiều sự kiện, **chữ mô tả và provenance** quan trọng hơn việc chỉ thấy tên người tạo.

## 10. Link behavior: từ một dòng sự kiện trở lại dữ liệu

Một Annotations list không chỉ là bảng ghi chú; mỗi mục có thể dẫn người trực trở lại **panel** hoặc **dashboard** liên quan tới annotation, với cửa sổ thời gian bao quanh sự kiện.

### 10.1. Link target: Panel hay Dashboard?

Theo tài liệu Grafana, tùy chọn **Link target** trong Annotations list cho phép:

| Link target | Kết quả mong muốn | Khi nên dùng |
| --- | --- | --- |
| **Panel** | Mở chế độ xem panel liên quan tới annotation | Cần tập trung vào một chỉ số, ví dụ 5xx ratio |
| **Dashboard** | Mở sự kiện trong bối cảnh **toàn dashboard** | Cần cùng lúc xem RPS, lỗi, latency, saturation |

**Panel** là lựa chọn mặc định được tài liệu mô tả. Tuy nhiên, nếu annotation không có liên kết đến panel cụ thể (ví dụ bản ghi từ API không gắn đúng panel), đường mở hoặc khả năng định vị có thể khác; cần thử trên loại annotation thật trong môi trường đích. Không khẳng định mọi bản ghi đều dẫn tới panel riêng nếu nguồn không có thông tin association.

### 10.2. Time before và Time after

Hai tùy chọn đặt khoảng thời gian **trước/sau annotation** khi người xem chọn một mục:

```text
Annotation event:     09:05 UTC
Time before:          15m
Time after:           30m

Time range mục tiêu:  08:50 UTC → 09:35 UTC
```

Với point annotation, đây là cách xem “trước–trong–sau” một deployment. Tài liệu Grafana mô tả **Time before mặc định 10m, Time after mặc định 10m**; cho phép nhập duration strings như `10m` hay `1h`.

| Nhu cầu | Time before | Time after | Vì sao |
| --- | --- | --- | --- |
| Quan sát mốc deploy | `15m` | `30m` | Có baseline trước và phản ứng sau deploy |
| Xem thay đổi config nhanh | `5m` | `10m` | Đủ tập trung vào tác động gần mốc |
| Tìm hiện tượng trước alert | `30m` | `15m` | Có thời gian tiền triệu chứng |
| Incident kéo dài | `1h` | `1h` | Xem cả xu hướng dài, cân nhắc tải query |

Các con số là **gợi ý thiết kế**, không phải giá trị bắt buộc. Nếu cảnh báo bắt đầu 09:12 nhưng annotation chỉ đánh dấu lúc 09:30, cửa sổ mở theo sự kiện **09:30** có thể bỏ lỡ lúc triệu chứng khởi phát; cần biết annotation nói về thời điểm nào.

### 10.3. Không nhầm Time range filter với Time before/after

Hai nhóm tùy chọn khác nhiệm vụ:

- **Time range = This dashboard/None** quyết định **annotations nào đủ điều kiện xuất hiện trong danh sách**.
- **Time before/Time after** quyết định **cửa sổ thời gian được mở quanh sự kiện đã chọn**.

Ví dụ dashboard đang xem 09:00–09:20, panel lọc Annotations list theo dashboard range, có annotation 09:05. Khi người trực click annotation, Link behavior với before = 15m, after = 30m có thể mở ngữ cảnh 08:50–09:35. Việc mở rộng cửa sổ là **hành vi điều hướng**; nó không chứng minh annotation 08:50 hoặc 09:35 từng xuất hiện trong danh sách trước click.

### 10.4. Trường hợp region annotation

Nếu annotation biểu thị **khoảng** 09:00–09:30, đừng mặc định link behavior của mọi version chọn start, end hay toàn vùng theo cùng quy tắc. Khi vận hành cần:

1. Click region annotation từ Annotations list.
2. Quan sát From–To thực trên trang đích.
3. Xác minh toàn bộ khoảng bảo trì có nằm trong cửa sổ.
4. Nếu thiếu, điều chỉnh before/after hoặc dùng dashboard time picker để bao đủ vùng.

Đối với incident review, **URL time range thực tế sau khi click** mới là bằng chứng rằng người trực đang xem đúng khoảng.

### 10.5. Một link điều hướng không thay đổi nguồn dữ liệu

Annotations list mở đúng panel/dashboard không có nghĩa source đích vẫn khả dụng:

- Dashboard UID hoặc panel ID có thể thay sau provisioning.
- Metric đã hết retention.
- Data source UID/tenant đã chuyển.
- Người nhận không có quyền đọc dashboard hoặc source.
- Dashboard variable `service` không được đặt như khi annotation tạo.

Vì vậy sau khi mở, cần đối chiếu **tiêu đề, source, service, environment, time picker và query kết quả**, không dừng ở việc URL mở thành công.

## 11. Dựng Annotations list trong dashboard Grafana

Tên nút và bố cục editor thay đổi theo Grafana version; thứ tự dưới đây mô tả **các quyết định và kiểm tra phải hoàn thành**.

### 11.1. Bước 1 — Xác định danh sách này phục vụ ai

Trả lời rõ:

- Người dùng là ca trực một dịch vụ, nhóm platform hay team incident response?
- Cần xem **deploy/rollback gần metrics lỗi**, maintenance chung hay mọi ghi chú điều tra?
- Sự kiện được ghi trong **dashboard hiện tại**, các dashboard khác hay một nguồn ngoài?
- Cần xem trong **dashboard time range** hay tra cứu các mốc lịch sử rộng hơn?

Ví dụ mục tiêu: **“Liệt kê thay đổi của checkout production gần thời điểm 5xx tăng, cho phép mở dashboard 15 phút trước và 30 phút sau mỗi mốc.”**

### 11.2. Bước 2 — Đảm bảo có annotations thực trong lab

Trước khi cấu hình panel:

1. Lưu dashboard lab có Time series.
2. Xác minh built-in annotation query đang bật nếu dùng annotation thủ công.
3. Tạo một annotation lab có timestamp, mô tả và tags `deploy`, `service:checkout`, `env:lab`.
4. Tạo thêm một annotation `rollback` hoặc `maintenance` ở thời điểm khác để kiểm tra lọc.
5. Nếu cần thử All dashboards, tạo thêm annotation ở một dashboard lab **khác** trong cùng org và có quyền truy cập.

Không tạo annotation giả về một incident production thật; sự kiện học tập phải được nhận diện là **lab/simulated**.

### 11.3. Bước 3 — Tạo panel Annotations list

1. Mở dashboard lab ở chế độ chỉnh sửa.
2. Thêm panel/visualization, chọn loại **Annotations list** trong danh sách được version hỗ trợ.
3. Đặt **Title** rõ nghĩa như “Sự kiện triển khai & bảo trì — lab”.
4. Trong Description, nêu **nguồn, phạm vi và giới hạn**: “Danh sách annotation của dashboard này trong time range hiện tại; không phải danh sách alert đang firing”.
5. Chọn Query filter phù hợp, ban đầu thử **This dashboard**.
6. Chọn **Time range = This dashboard** và đặt time picker bao các sự kiện lab vừa tạo.
7. Để trống Tags lần đầu để kiểm tra nguồn, sau đó lọc theo `service:checkout`.
8. Đặt Limit đủ lớn để thấy toàn bộ tập mẫu, ví dụ **20**.
9. Bật Show time và Show tags; bật Show user nếu phù hợp chính sách.
10. Chọn Link target **Dashboard** nếu cần xem nhiều panels cùng lúc.
11. Đặt Time before = `15m`, Time after = `30m`.
12. Lưu dashboard, reload và kiểm tra danh sách còn hiện đúng số bản ghi.

Nếu Annotations list **không xuất hiện** trong danh sách visualization, kiểm tra phiên bản/plugin khả dụng, quyền và loại dashboard. Không tự thay bằng Alert list rồi đánh dấu lab đạt: hai visualization không cùng mục đích.

### 11.4. Bước 4 — Kiểm thử có đối chứng

Với ba annotations lab:

| Event time UTC | Event | Tags |
| --- | --- | --- |
| 09:05 | Deploy checkout | `deploy`, `service:checkout`, `env:lab` |
| 09:18 | Rollback checkout | `rollback`, `service:checkout`, `env:lab` |
| 09:25 | Deploy inventory | `deploy`, `service:inventory`, `env:lab` |

Thử:

1. **Không lọc tags**, time range bao 09:00–09:30: nên thấy các annotations phù hợp Query filter/limit.
2. Lọc `service:checkout`: mục inventory **không còn thuộc tập mong muốn**.
3. Chọn time range kết thúc trước 09:18: annotation rollback có thể bị loại khi filter theo event time.
4. Chuyển Time range = None: thử xem rollback có xuất hiện lại theo các bộ lọc còn lại.
5. Chuyển Query filter = All dashboards: thử bổ sung sự kiện từ dashboard lab thứ hai.
6. Đặt Limit = 1: xác minh panel chỉ trả một tập giới hạn, rồi trả về 20.
7. Click deploy checkout: xác minh mục tiêu Panel/Dashboard và From–To thực tế.

Ghi lại **số dòng và các Event IDs/timestamps được nhìn thấy** nếu có, không chỉ ghi “có dữ liệu”.

### 11.5. Bước 5 — Đặt panel bên cạnh biểu đồ cần đối chiếu

Một bố cục gọn cho dashboard:

```text
Dashboard: Checkout incident review
Time picker: 09:00 – 09:40 UTC

┌──────────────────────┬──────────────────────┐
│ Requests/s           │ HTTP 5xx ratio       │
├──────────────────────┼──────────────────────┤
│ p95 latency          │ Error logs summary   │
├──────────────────────┴──────────────────────┤
│ Annotations list: deploy / rollback / ops   │
└─────────────────────────────────────────────┘
```

Annotations list đóng vai trò **mục lục sự kiện**. Đường biểu đồ cho thấy **mức độ và thời gian biến động**, còn logs/traces cho thấy **bằng chứng ở request hoặc dependency cụ thể**. Đừng dùng danh sách annotations làm panel duy nhất của một dashboard incident.

## 12. Một kịch bản vận hành: Deploy → lỗi → Rollback

Giả định môi trường production có telemetry đáng tin; các thời điểm và con số dưới đây là **dữ liệu minh họa**, không phải số từ hệ thống thật.

### 12.1. Timeline được ghi nhận

| Thời điểm UTC | Loại | Nội dung annotation / quan sát | Nguồn |
| --- | --- | --- | --- |
| 09:05 | Deploy | `checkout v2.4.1 deployed` | Hệ thống release |
| 09:12 | Metrics | 5xx ratio bắt đầu tăng từ 0,3% lên 7% | Prometheus |
| 09:13 | Alert | Alert 5xx có thể vào trạng thái firing theo rule | Grafana/alert system |
| 09:15 | Incident | Người trực ghi “đang điều tra checkout timeouts” | Annotation thủ công |
| 09:18 | Rollback | `checkout v2.4.1 rollback completed` | Hệ thống release |
| 09:22 | Metrics | 5xx ratio giảm về gần baseline | Prometheus |
| 09:25 | Incident | Ghi “đã xác minh metric hồi phục” | Annotation thủ công |

Không phải mọi dòng trong bảng trên đều tự là một annotation: hàng **Metrics** là quan sát từ dữ liệu, hàng **Alert** có thể thành một lịch sử annotation tùy cách hệ thống ghi nhận, các hàng **Deploy/Rollback/Incident** chỉ xuất hiện nếu đã tạo annotations thực.

### 12.2. Tạo Annotations list “Sự kiện cần xem”

Đối với một dashboard checkout:

```text
Query filter: All dashboards
Time range: This dashboard
Tags: service:checkout, env:prod
Limit: 30
Show time: On
Show tags: On
Link target: Dashboard
Time before: 15m
Time after: 30m
```

Việc chọn **All dashboards** có chủ ý: annotations deploy được lưu ở dashboard release; annotations điều tra được ghi trong dashboard service. Các tags chuẩn giúp hạn chế sự kiện không liên quan. Nhưng nếu nguồn release nằm ở org khác hoặc không được lưu qua cơ chế annotations mà list truy xuất, **đừng tự tin rằng All dashboards sẽ bao phủ nó**.

### 12.3. Bước đọc dữ liệu quanh 09:05

Người trực click annotation Deploy trong list. Với before = 15m và after = 30m, cửa sổ mong muốn là **08:50–09:35 UTC**.

Trong dashboard đích:

- Kiểm tra `service=checkout`, `environment=prod` và source Prometheus đúng.
- So request rate, 5xx ratio, p95 latency **trước và sau deploy**.
- Kiểm tra 5xx tăng sau 09:12 có lặp nhiều lần hay chỉ một spike.
- Mở Loki với cùng service/environment/time range để tìm timeouts, errors và trace IDs.
- Nếu có trace ID thật, mở Tempo để thấy spans của những requests liên quan.

Không kết luận “deploy gây lỗi” chỉ vì 09:05 nằm trước 09:12. Cần thêm bằng chứng như thay đổi route, dependency behavior, rollback validation hoặc so nhóm service không đổi.

### 12.4. Bước đọc sự kiện rollback

Click annotation rollback 09:18, quan sát 5xx ratio giảm sau khi rollback. So:

- 5xx có bắt đầu giảm **trước**, **ngay sau** hay **lâu sau** rollback?
- Backend errors logs có giảm tương ứng không?
- Dependency có thay đổi cùng thời điểm không?
- Time picker/step/rate window có khiến đồ thị trông bị trễ so với event time không?
- Rollback được ghi là **started**, **completed** hay **validated**?

Nếu `rate(counter[5m])` được tính tại mốc 09:22, nó tổng hợp các samples trong cửa sổ nhìn lùi; đường chưa hạ ngay tại 09:18 không tự chứng minh rollback không hiệu quả. Xem phù hợp với scrape interval và tính chất rate.

### 12.5. Kết luận phân biệt được điều đã biết với giả thuyết

**Đã quan sát:** triển khai được ghi nhận 09:05; 5xx tăng gần 09:12; rollback được ghi nhận hoàn tất 09:18; metrics hồi phục sau đó.

**Giả thuyết cần xác minh:** bản triển khai mới gây lỗi do thay đổi lời gọi tới inventory.

**Cần thêm:** dữ liệu trace/log tương ứng, diff release, các tín hiệu dependency và trạng thái change system.

Annotations list hỗ trợ sắp xếp các mốc để điều tra có thứ tự, **không tự thay thế việc xác nhận nguyên nhân gốc**.

## 13. Liên kết Annotations list với Prometheus, Loki và Tempo

Một danh sách annotations có ích nhất khi mỗi sự kiện mở được một dashboard có **telemetry cùng phạm vi**, sau đó người trực đi sâu theo câu hỏi cụ thể.

### 13.1. Prometheus: xem mức biến động trước/sau sự kiện

Giả sử hệ thống có counter `http_requests_total{service,environment,status}`. Query PromQL minh họa 5xx ratio:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Unit kết quả là ratio thang **0–1** khi dữ liệu đầy đủ và mẫu số dương. Muốn hiển thị 5%, dùng Percent (0.0–1.0) khi raw ratio = 0.05. Khi Query Inspector cho kết quả rỗng, không tự cho rằng lỗi bằng 0: phải kiểm tra labels, status codes, rate window, scrape và quyền.

Với một annotation deploy, so **baseline trước** và **diễn biến sau** trên cùng query/time range, thay vì chỉ so hai số Stat hiện tại với lịch sử từ một time range khác.

### 13.2. Loki: sự kiện deploy và log lỗi không cùng loại dữ liệu

Một query Loki minh họa:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

Nếu 5xx tăng gần 09:12, mở Explore Loki với cùng service/environment và cửa sổ bao quanh sự kiện. Tìm:

- Các lỗi xuất hiện trước/sau deploy.
- Thông tin route/operation/dependency trong log fields được parse.
- `trace_id`, `request_id` có thể dẫn tới request cụ thể.
- Log ingestion delay, line limits và retention.

Một annotation “rollback completed” là **bản ghi về thao tác**, không đồng nghĩa có một dòng log rollback trong Loki. Ngược lại, một log chứa chữ “deploy” **không tự xuất hiện trong Annotations list** nếu chưa được hệ thống tạo/đưa vào annotations đúng cách.

### 13.3. Tempo: mở trace từ ID thật

Ví dụ TraceQL tìm traces của service trong môi trường hỗ trợ:

```traceql
{ resource.service.name = "checkout" }
```

Truy vấn này tìm một tập traces; nó **không tự xác định trace nào liên quan tới một annotation deploy**. Để xem một waterfall của request lỗi:

1. Tìm log/exemplar hoặc trace search result có **Trace ID** thật.
2. Mở Tempo trong đúng data source UID/tenant.
3. So start time/duration/status của trace với khoảng lỗi.
4. Kiểm tra sampling/retention trước khi suy từ một trace ra toàn dịch vụ.

Nếu dịch vụ chỉ dùng tên `checkout-api` trong Tempo nhưng `checkout` trong Prometheus, cần ánh xạ danh mục thay vì sửa annotation Text rồi mặc định ba nguồn tự đồng nhất.

### 13.4. Không phải mọi click phải mở API action

Trong Annotations list, link behavior **Panel/Dashboard** là **điều hướng đọc dữ liệu**. Nó không phải cơ chế restart dịch vụ, approve deployment, acknowledge incident ở hệ thống ngoài hoặc xóa alert. Nếu cần thực hiện thay đổi, hãy sử dụng công cụ quản lý thay đổi/incident có authentication, authorization và audit phù hợp. **Không đặt một action có side effect vào luồng điều tra chỉ để tiết kiệm cú click.**

## 14. Lọc sự kiện cần xem mà không làm mất lịch sử quan trọng

### 14.1. Mục tiêu “cần xem” phải được định nghĩa

Một Annotations list không có hệ thống ranking mặc định theo ảnh hưởng nghiệp vụ. Muốn người trực tìm đúng thứ cần xem, hãy chia các kiểu sự kiện:

| Nhóm | Câu hỏi điều tra | Mức hữu ích |
| --- | --- | --- |
| `deploy` / `rollback` | Có thay đổi phiên bản đúng lúc metric biến động không? | Ưu tiên khi điều tra lỗi sau release |
| `maintenance` | Có thời gian bảo trì hợp lệ gây dao động không? | Cần hiểu lịch tác động đã công bố |
| `incident` | Khi nào bắt đầu điều tra/đã xác nhận tình trạng? | Hữu ích cho bàn giao ca trực |
| `config-change` | Có thay đổi route/timeout/quota không? | Dấu mốc cho giả thuyết cấu hình |
| `alert-state` | Rule được ghi nhận chuyển trạng thái khi nào? | Tham chiếu lịch sử, không thay thế Alert list |
| `validation` | Đã kiểm tra sức khỏe hệ thống sau thay đổi chưa? | Giúp phân biệt “completed” với “healthy” |

Một quy ước ghi nhận tốt:

```text
[Loại] [Dịch vụ] [Môi trường] [Tác vụ] [Trạng thái] [ID]

[deploy] checkout prod v2.4.1 completed deploy-1234
[incident] checkout prod investigation started INC-204
[rollback] checkout prod v2.4.1 completed change-337
```

ID ở đây chỉ là **chuỗi minh họa**; không tạo hệ thống ticket giả hoặc ghi nhận nhầm như sự cố thật. Nếu có link tới hệ thống sự cố, người nhận vẫn phải có quyền đọc tại hệ thống đó.

### 14.2. Tránh bản ghi mơ hồ

| Text quá mơ hồ | Text có ích hơn |
| --- | --- |
| `Deploy` | `checkout v2.4.1 deploy completed in prod` |
| `Error happened` | `checkout 5xx investigation started, INC-204` |
| `Fixed` | `Rollback completed; metrics validation pending` |
| `Maintenance` | `Database failover maintenance started, cluster=db-a` |

Người tạo annotation có thể sai thời gian hoặc nội dung. Khuyến khích ghi **nguồn và mức xác nhận**, chẳng hạn “reported by pipeline” vs “verified by on-call”, không dùng chữ “resolved” nếu chưa có bằng chứng.

### 14.3. Tags quá nhiều hoặc quá ít

**Quá ít tags:** All dashboards chứa đầy ghi chú không phân biệt service/environment.

**Quá nhiều tags:** một annotation có nhiều biến thể version, pod, request ID sẽ khó lọc, tăng độ rối và có thể chạm giới hạn tài nguyên/cấu hình. Không dùng mỗi trace ID làm một tag chung của dashboard; trace IDs hợp lý hơn trong log/tracing hoặc đường link chi tiết.

**Tags không đồng nhất:** deploy có tag `service:checkout` nhưng rollback dùng `svc:checkout`, khiến filter bỏ sót rollback dù hai sự kiện liên quan.

Chọn tối thiểu **loại, service, môi trường**, thêm team/region khi cần. Ghi nội dung chi tiết và ID vào text hay hệ thống tham chiếu, không kỳ vọng tất cả đều phải là tags.

## 15. Quyền, retention và độ tin cậy của annotations

### 15.1. Quyền xem và quyền tạo/sửa annotations

Người xem dashboard, người tạo annotation và người được phép sửa/xóa annotation **không nhất thiết cùng quyền**. Quyền còn phụ thuộc vào role, organization, folder/dashboard và các chính sách RBAC của sản phẩm đang vận hành.

Khi thiết kế:

1. Phân biệt ai chỉ cần **xem** lịch sử vận hành và ai được **ghi** sự kiện.
2. Không để một thông tin chưa kiểm chứng từ người dùng tự do trở thành “bằng chứng chính thức” của incident.
3. Hạn chế sửa/xóa mốc quan trọng theo quy trình của tổ chức; nếu cần audit đầy đủ, dùng hệ thống chuyên trách.
4. Không đặt API credentials vào text/tags hoặc URL của annotation.
5. Kiểm thử tài khoản chỉ đọc: có mở đúng dashboard/panel đích được không?

### 15.2. All dashboards không thay thế ranh giới tổ chức

Một người có quyền trong organization A không thể mặc định nhìn thấy annotations ở organization B. Tags `team:platform` hoặc `env:prod` không tự cấp hoặc thu hồi quyền. Với hệ thống đa tenant, **danh sách sự kiện xuyên nguồn** cần được kiến trúc theo quyền/tenant riêng; không dùng Annotations list như cách vượt qua cơ chế truy cập dữ liệu.

### 15.3. Retention và cleanup quyết định lịch sử còn lại

Grafana có thể được cấu hình chính sách lưu trữ/cleanup annotations tùy loại và triển khai. Annotation tạo bằng tay ở dashboard, API annotation và annotations từ cơ chế khác có thể chịu những vòng đời khác nhau.

Vì vậy:

- **Danh sách trống** không chứng minh sự kiện chưa từng xảy ra.
- **Time range = None** không khôi phục annotations đã bị xóa hoặc hết hạn lưu.
- **Limit lớn** không tạo lại dữ liệu thiếu.
- Những mốc quan trọng phục vụ tuân thủ/audit phải có hệ thống lưu trữ và sao lưu theo chính sách, không chỉ phụ thuộc một panel.

Nếu phải đối chiếu kết quả, ghi **thời điểm kiểm tra, phiên bản Grafana, nguồn annotation, time range, org, filter, limit** và bản ghi mẫu.

### 15.4. Clock skew, timezone và dữ liệu ghi hồi tố

Nếu pipeline deploy dùng đồng hồ lệch 7 phút, annotation có thể xuất hiện trước/sau sai vị trí so với metrics. Người trực cần phân biệt:

- Event time được ghi bởi hệ thống deploy.
- Event time ghi thủ công.
- Created/updated time của annotation nếu được lưu.
- Timestamp từ Prometheus scrape, Loki logs, Tempo spans.
- Timezone được Grafana hiển thị.

Không “sửa” vấn đề bằng cách dịch mốc deploy cho trùng đường 5xx mà không có căn cứ. Hãy xác minh đồng bộ thời gian và provenance trước.

### 15.5. Annotations không phải kho dữ liệu nguyên bản

Một annotation tốt có thể là **chỉ mục tới bằng chứng**: deployment ID, change ticket, incident ID, runbook. Nhưng nó không chứa:

- Toàn bộ logs của thời gian xảy ra.
- Phân bố request latency.
- Trace waterfall cho mọi requests.
- Full audit trail của hệ thống change management.
- Bằng chứng rằng deployment hoặc rollback đã thành công nếu chỉ được ghi bằng tay.

Muốn kết luận kỹ thuật, quay lại dữ liệu gốc và hệ thống được coi là **nguồn sự thật** cho thao tác tương ứng.

## 16. Những vấn đề hay gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
| --- | --- | --- |
| Annotations list hoàn toàn rỗng | Chưa có annotations hoặc Query filter sai | Tạo 1 annotation lab, thử This dashboard trước |
| Dấu annotation thấy trên biểu đồ nhưng không thấy trong list | Nguồn annotation query khác, scope/tag/time/limit không khớp | Xem annotation source và phạm vi list thực sự truy xuất |
| Deploy ở Dashboard B không hiện trong Dashboard A | Query filter = This dashboard | Thử All dashboards trong cùng org và quyền hợp lệ |
| Đổi All dashboards nhưng vẫn thiếu event | Event thuộc org khác, nguồn không được list truy xuất, retention/permission | Kiểm tra bản ghi và nguồn, không đoán All là toàn cầu |
| Sự kiện hôm qua biến mất | Time range = This dashboard đang xem Last 1 hour | Chọn absolute range bao mốc cũ |
| Time range = None vẫn chỉ thấy vài mục | Limit, tags, quyền hoặc retention | Tăng Limit có kiểm soát và đối chiếu nguồn |
| Chỉ thấy 10 sự kiện | Limit mặc định 10 | Kiểm tra Limit và tổng sự kiện có thể có |
| Filter `service:checkout` không ra rollback | Tag rollback thiếu/khác quy ước | Kiểm tra tags của từng bản ghi |
| Filter nhiều tags quá hẹp | Cú pháp hoặc logic kết hợp tags khác dự kiến | Thử từng tag rồi tổ hợp trên instance thật |
| Click tag không thay đổi tập như mong muốn | Hành vi view-mode filter/version hoặc tag trùng | Kiểm tra tags hiển thị và danh sách thực |
| Show time có mốc khác hồ sơ deploy | Event time và creation time khác nhau, timezone/clock skew | Đối chiếu metadata thời gian gốc |
| Show user để trống | Metadata creator không có hoặc quyền/version | Kiểm tra nguồn annotations, không bịa tác giả |
| Click annotation không mở panel kỳ vọng | Annotation thiếu panel association hoặc panel ID đổi | Kiểm tra Link target và nguồn/ID |
| Click mở panel đúng nhưng metrics không còn | Retention, query, datasource UID hoặc quyền | Xem Query Inspector, From–To và backend |
| Click deploy, time range không bao thời điểm lỗi | Before/After quá ngắn hoặc annotation timestamp sai | Kiểm tra time picker của đích, nới window |
| Region maintenance bị thiếu khi zoom | Cách lọc overlap/giới hạn thời gian khác dự kiến | Nới range bao toàn region và xác minh nguồn |
| Các events bị nhân đôi | CI/CD ghi lặp hoặc nhiều nguồn ghi cùng deploy | Đối chiếu deployment ID, logic ghi, chống trùng |
| List có nhiều events nhưng không phân biệt prod/lab | Thiếu tags hoặc phạm vi quá rộng | Chuẩn hóa `env:prod` và lọc đúng |
| List chậm khi mở All dashboards | Phạm vi quá rộng, nhiều annotations, giới hạn/nguồn | Thu hẹp theo tags/time, kiểm tra server |
| Không tạo được annotation | Chưa lưu dashboard, built-in query tắt hoặc thiếu quyền | Kiểm tra quyền và cấu hình annotation |
| Alert đang firing nhưng list trống | Alert list và annotations history là hai cơ chế | Kiểm tra Alert list/rule history, nguồn annotation |
| Dashboard sau provisioning trống list | Query filter/UID/org, quyền hoặc migration | So JSON/export, source và lab đối chứng |

### 16.1. Checklist chẩn đoán theo lớp

1. **Đúng panel?** Xác nhận visualization là **Annotations list**, không phải Alert list.
2. **Có bản ghi?** Một annotation được xác minh tồn tại ở nguồn phù hợp chưa?
3. **Đúng scope?** This dashboard hay All dashboards, cùng Grafana org chưa?
4. **Đúng thời gian?** Time range = None/This dashboard, UTC/local và mốc sự kiện?
5. **Đúng tags?** Tag có thật, viết đúng, logic kết hợp đúng?
6. **Đúng Limit?** Có bị chặn ở 10 hoặc một con số thấp khác?
7. **Quyền/retention?** Người xem có quyền, event còn trong kho không?
8. **Đúng link?** Panel/Dashboard, Time before/after, UID và time picker sau click?
9. **Đúng telemetry?** Prometheus/Loki/Tempo đích có đúng service và khoảng thời gian?
10. **Kết luận có căn cứ?** Đã kiểm tra dữ liệu thay vì chỉ dựa vào thứ tự các sự kiện?

Khi lỗi, đổi **một bộ lọc mỗi lần** và ghi số mục trước/sau; nếu đổi đồng thời scope, tags, time và limit, rất khó xác định nguyên nhân thực sự.

## 17. Bố cục, hiệu năng và provisioning

### 17.1. Đặt danh sách ở nơi người trực dễ tìm

Một dashboard quan sát sản xuất có thể chứa nhiều panels. **Annotations list** nên ở gần các biểu đồ cần đối chiếu, nhưng không chiếm phần lớn diện tích màn hình.

| Cách bố cục | Khi phù hợp |
| --- | --- |
| Annotations list bên dưới RPS, 5xx, p95 | Một dashboard service health cần xem tín hiệu trước |
| Annotations list bên cạnh Time series | Sự kiện triển khai rất quan trọng trong ca trực |
| Một hàng riêng “Change timeline” có thể thu gọn | Dashboard dài, có nhiều sự kiện nhưng không phải lúc nào cũng cần |
| Dashboard incident review riêng | Phân tích hậu kiểm nhiều nguồn trong một time range |

Đặt **Description** nêu nguồn/phạm vi: “Sự kiện của dashboard này trong khoảng đang xem, lọc tags service:checkout; tối đa 30 mục.” Khi số events lớn, danh sách dễ khiến người xem tưởng hết mục; **mô tả Limit** giúp tránh suy luận sai.

### 17.2. Tốc độ tải phụ thuộc phạm vi dữ liệu

Annotations list thường nhẹ hơn một bảng log raw hàng triệu dòng, nhưng một cấu hình All dashboards/None/Limit rất cao có thể gây thêm truy vấn và làm giao diện rối. Kiểm tra:

- Số annotations thực được backend truy vấn.
- Query filter và time range có quá rộng không.
- Tags có thu hẹp đúng dataset không.
- Có quá nhiều annotations trùng từ pipeline triển khai không.
- Tốc độ tải và phản hồi khi đổi time range hoặc reload.

Không “tối ưu” bằng Limit = 5 nếu cần xem 30 thay đổi quan trọng trong incident. Ưu tiên **lọc đúng phạm vi, dữ liệu chuẩn, Limit vừa đủ**; với báo cáo dài hạn, dùng hệ thống truy vấn/export lịch sử riêng.

### 17.3. Hợp đồng khi dashboard được provisioned

Nếu dashboard được triển khai qua JSON, API hoặc provisioning, những thuộc tính cần được lưu và kiểm tra sau import:

| Thành phần | Cần kiểm chứng |
| --- | --- |
| Visualization type | Vẫn là **Annotations list**, không bị đổi sang panel khác |
| Query filter | This dashboard/All dashboards còn đúng mục tiêu |
| Time range | None/This dashboard có đúng chính sách |
| Tags | Giữ đúng tên chuẩn, không bị đổi theo môi trường |
| Limit | Không bị reset về 10 ngoài ý muốn |
| Show user/time/tags | Đủ metadata cho ca trực, đúng chính sách riêng tư |
| Link target | Panel hay Dashboard như thiết kế |
| Time before/after | Định dạng duration hợp lệ, đủ quan sát tác động |
| Dashboard/panel UIDs | Association và links còn đúng sau migration |
| Organization/RBAC | Sự kiện và dashboard đích vẫn có thể truy cập |

**Chỉ đổi một dashboard UID** có thể làm những annotations gắn với UID cũ không còn thuộc phạm vi This dashboard như kỳ vọng. Hãy kiểm tra bản ghi thực tế/association sau import, không đoán việc import tự di chuyển lịch sử annotations.

### 17.4. Cấu hình ví dụ là hợp đồng, không phải JSON schema cố định

```yaml
lesson_example_only:
  title: "Sự kiện cần xem — checkout"
  visualization: "Annotations list"
  query_filter: "This dashboard"
  time_range: "This dashboard"
  tags:
    - "service:checkout"
    - "env:prod"
  limit: 30
  show_time: true
  show_tags: true
  link_target: "Dashboard"
  time_before: "15m"
  time_after: "30m"
```

**Đây là YAML diễn giải lựa chọn, không phải schema provisioning Grafana và không được đưa thẳng vào dashboard JSON.** Cấu trúc nội bộ của panels, visualization options và annotation APIs có thể thay đổi theo phiên bản. Muốn tự động hóa, cấu hình trên instance lab, **export từ chính version sử dụng**, so sánh trường đầu ra, kiểm tra với tài liệu schema và thử import/lưu/đọc lại.

### 17.5. Alert list và notification không được “provision” thay cho list sự kiện

Một dashboard có thể có **Alert list** và **Annotations list** đồng thời:

```text
Alert list:
  Firing: CheckoutHigh5xx
  Pending: InventoryLatency

Annotations list:
  09:05 Deploy checkout
  09:15 Incident investigation started
  09:18 Rollback checkout
```

Nhưng nếu chưa tạo rules và nguồn annotations thực, chỉ provision hai panel trống không tạo nên lịch sử hay cảnh báo. Cần cấu hình nguồn đúng tầng: **alert rule** cho đánh giá trạng thái; **annotation events/source** cho mốc lịch sử; **panel** để hiển thị.

## 18. Bài thực hành: lập mục lục sự kiện trên dashboard lab

### Mục tiêu

Tạo được một panel **Annotations list** có ít nhất ba annotations được ghi trong lab, dùng các bộ lọc để chứng minh:

1. This dashboard khác All dashboards.
2. Time range = This dashboard khác None.
3. Tags và Limit quyết định tập kết quả nhìn thấy.
4. Link target + Time before/after giúp mở lại biểu đồ đúng ngữ cảnh.
5. Một annotation và một alert trạng thái hiện hành không phải cùng đối tượng.

### Chuẩn bị

Sử dụng **Grafana lab** có quyền sửa dashboard và tạo annotations trong một organization được phép. Nếu có Prometheus/Loki/Tempo lab, có thể mở rộng liên kết tín hiệu; nếu không, chỉ cần một Time series với dữ liệu thử nghiệm và hai dashboards đã lưu. Không tạo sự kiện giả mạo trong organization production.

Đặt hai dashboards:

```text
Dashboard A: Checkout metrics — LAB
Dashboard B: Release events — LAB
```

Chọn một ngày lab có dữ liệu; những mốc dưới đây là **mẫu tương đối theo UTC** và cần điều chỉnh thành mốc thuộc thời gian thực của lab.

### Phần A — Tạo sự kiện đối chứng

1. Xác minh phiên bản Grafana và quyền tạo annotation.
2. Tạo/lưu Dashboard A với một Time series đơn giản có trục Time.
3. Xác minh built-in annotation query của Dashboard A được bật nếu cần tạo annotation thủ công.
4. Tạo annotation A1: `09:05 Deploy checkout — lab`, tags `deploy`, `service:checkout`, `env:lab`.
5. Tạo annotation A2: `09:18 Rollback checkout — lab`, tags `rollback`, `service:checkout`, `env:lab`.
6. Lưu và reload; xác nhận A1, A2 xuất hiện tại các mốc trên visualization hỗ trợ.
7. Tạo/lưu Dashboard B trong **cùng organization**.
8. Tạo annotation B1: `09:25 Deploy inventory — lab`, tags `deploy`, `service:inventory`, `env:lab`.
9. Ghi lại event time, text, tags, dashboard association và người tạo (nếu metadata có).

**Bộ đối chứng tối thiểu** sau khi hoàn tất:

| ID trong bài | Dashboard | Event | Tags quan trọng |
| --- | --- | --- | --- |
| A1 | A | 09:05 Deploy checkout | `service:checkout`, `env:lab` |
| A2 | A | 09:18 Rollback checkout | `service:checkout`, `env:lab` |
| B1 | B | 09:25 Deploy inventory | `service:inventory`, `env:lab` |

Nếu môi trường không cho tạo annotation trong visualization hiện có, ghi **NOT_VERIFIED** với lý do và kiểm tra tính năng/version, thay vì chỉnh sửa dữ liệu ở hệ thống ngoài.

### Phần B — Tạo và lọc Annotations list

10. Trên Dashboard A, thêm panel **Annotations list**.
11. Đặt Title = `Sự kiện cần xem — LAB` và Description ghi rõ phạm vi lab.
12. Đặt Query filter = **This dashboard**.
13. Đặt Time range = **This dashboard**, dùng absolute time bao 09:00–09:30 của ngày lab.
14. Để trống Tags, đặt Limit = **20**.
15. Bật Show time, Show tags; tùy quyền riêng tư bật Show user.
16. Lưu/reload, kiểm tra A1/A2; B1 không nên nằm trong tập của dashboard A nếu bản ghi thực sự chỉ gắn Dashboard B.
17. Chuyển Query filter = **All dashboards**, giữ các điều kiện còn lại. Xác minh B1 có thể xuất hiện khi cùng org, nguồn và quyền hợp lệ.
18. Lọc tag `service:checkout`; xác minh A1/A2 thuộc tập mục tiêu còn B1 bị loại.
19. Thử lần lượt `deploy` và `rollback`; quan sát các kết quả.
20. Thử kết hợp hai tags, ghi lại cách phiên bản xử lý nhiều tags, không tự suy nghĩa AND/OR.
21. Đặt Limit = **1**, đối chiếu với số annotations thực đã tạo; trả về 20.

### Phần C — Thử phạm vi thời gian

22. Chọn From–To chỉ bao 09:00–09:10, vẫn dùng Time range = This dashboard; kiểm tra A1 và A2 có/không thuộc tập.
23. Chuyển Time range = **None**, giữ cùng Query filter/Tags/Limit. Kiểm tra sự kiện nằm ngoài time picker có xuất hiện lại không.
24. Khôi phục Time range = This dashboard và absolute range bao mọi sự kiện mẫu.
25. Ghi cách UI hiển thị timezone và so với timestamp lưu của bản ghi; nếu khác, xác minh UTC/local trước khi kết luận.

### Phần D — Thử Link target và cửa sổ sự kiện

26. Đặt Link target = **Panel**, Time before = `10m`, Time after = `10m`.
27. Click annotation A1, xác minh trang đích mở panel tương ứng (nếu annotation có panel association) và time picker bao quanh 09:05.
28. Đặt Link target = **Dashboard**, Time before = `15m`, Time after = `30m`.
29. Click A1 lần nữa, xác minh dashboard mở trong cửa sổ mong muốn **08:50–09:35 UTC**.
30. Click A2 tại 09:18, xác minh cửa sổ tương ứng **09:03–09:48 UTC**.
31. Nếu link không định vị đúng, kiểm tra dashboard/panel ID, annotation association và Grafana version; không coi click thành công là PASS khi time picker sai.

### Phần E — Đối chiếu telemetry và cảnh báo

32. Nếu có Prometheus lab, mở request rate, error rate hoặc p95 gần A1/A2; ghi rõ nguồn và cửa sổ tính.
33. Nếu có Loki lab, truy vấn logs theo service/environment/time range; đừng giả định annotation “deploy” phải tồn tại như một log line.
34. Nếu log có Trace ID thực và Tempo lab khả dụng, mở trace và đối chiếu timestamp; không tạo ID giả.
35. Nếu có Alert list trên lab, so nó với Annotations list: xác định cái nào đang thể hiện **current alert state**, cái nào là **mốc đã ghi**.
36. Chọn một trường hợp **No data** hoặc nguồn không khả dụng (nếu có sẵn), giải thích vì sao Annotations list vẫn có thể có sự kiện nhưng metrics panel không trả số.

### Phần F — Phát hiện thiếu, trùng và bàn giao

37. Tạo thêm nhiều annotations lab có cùng loại trong giới hạn được phép để kiểm tra hành vi Limit; không tạo số lượng lớn gây tải.
38. Nếu có annotation trùng hợp lệ, ghi lại ID/time/text và kiểm tra chúng có cùng deployment ID không; không xóa hàng loạt khi chưa hiểu nguồn.
39. Thử một bộ tags sai chính tả trong lab để chứng minh việc lọc có thể bỏ sót sự kiện.
40. Kiểm tra quyền của tài khoản chỉ đọc nếu có, đặc biệt link tới dashboard B và source dữ liệu liên quan.
41. Lưu/reload dashboard; kiểm tra Title, Query filter, Time range, Tags, Limit, Show/Link/Time before/after vẫn đúng.
42. Ghi kết quả vào phiếu dưới đây với trạng thái **PASS / FAIL / NOT_VERIFIED**, nêu rõ điều kiện lab và phiên bản.

### Phiếu kiểm chứng

| Mục | Kết quả cần ghi |
| --- | --- |
| Grafana version, organization, dashboard UID A/B | … |
| Vai trò/permission của người thao tác | … |
| Annotation IDs hoặc timestamps/text/tags làm đối chứng | … |
| Query filter = This dashboard: số/loại sự kiện | … |
| Query filter = All dashboards: số/loại sự kiện | … |
| Time range = This dashboard/None: khác biệt | … |
| Tag đơn và nhiều tags: kết quả | … |
| Limit = 1/20: số mục và tình huống thiếu | … |
| Show user/time/tags: thông tin quan sát | … |
| Link target Panel: đích và From–To | … |
| Link target Dashboard: đích và From–To | … |
| Time before 15m / after 30m: từ 09:05 mở ra? | … |
| Prometheus/Loki/Tempo liên kết đúng scope? | PASS / FAIL / NOT_VERIFIED |
| Alert list khác Annotations list rõ? | PASS / FAIL |
| Sau save/reload/provision: cấu hình có giữ? | PASS / FAIL / NOT_VERIFIED |
| Vấn đề quyền, retention, timezone, dữ liệu trùng | … |
| Kết quả bài lab | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học có thể giải thích Annotations list lấy sự kiện từ đâu, tạo được bộ dữ liệu đối chứng, chứng minh hiệu ứng của **Query filter/Time range/Tags/Limit**, click mở lại đúng panel/dashboard và cửa sổ thời gian, phân biệt chính xác annotation với alert. Phần chưa thể kiểm chứng do version/quyền/nguồn phải ghi **NOT_VERIFIED**, không tự nhận thành công.

## 19. Câu hỏi tự kiểm tra

**1. Annotations list trả lời câu hỏi nào?**  
Nó liệt kê các annotations trong **phạm vi, thời gian và tags** đã chọn, giúp người trực xem và mở lại ngữ cảnh của sự kiện. Nó không tự đánh giá điều kiện alert hoặc kết luận nguyên nhân gốc.

**2. Thấy “CheckoutHigh5xx” đang firing ở Alert list nhưng Annotations list rỗng. Có mâu thuẫn không?**  
Không nhất thiết. Alert list hiển thị trạng thái alert hiện hành, Annotations list liệt kê annotations có trong nguồn và phạm vi được truy vấn. Không phải mọi alert tự trở thành annotation nhìn thấy được trong danh sách.

**3. Query filter = This dashboard có lấy deploy được ghi trên dashboard CI/CD khác không?**  
Không nên mặc định có. Muốn xem sự kiện xuyên các dashboard trong cùng Grafana organization, cân nhắc **All dashboards** và kiểm chứng quyền/nguồn.

**4. All dashboards có nghĩa xem mọi annotations ở tất cả Grafana organizations không?**  
Không. Phạm vi được tài liệu mô tả là các dashboard trong **organization hiện tại**, còn chịu quyền và nguồn/trạng thái lưu trữ.

**5. Time range = None có nghĩa danh sách chắc chắn chứa toàn bộ lịch sử nhiều năm không?**  
Không. None không giới hạn theo dashboard time picker, nhưng **Limit, tags, quyền, retention và sự tồn tại của bản ghi** vẫn quyết định kết quả.

**6. Vì sao một panel chỉ hiển thị 10 annotations không đủ chứng minh chỉ có 10 sự kiện?**  
Vì **Limit mặc định 10** theo tài liệu Grafana; một tập lớn hơn có thể bị cắt, và các bộ lọc cũng có thể làm mất mục.

**7. Tags `service:checkout` và `env:prod` có tự liên kết với dashboard variables `service` và `environment` không?**  
Không mặc định. Tags của annotations và dashboard variables là hai cơ chế. Chỉ coi là liên kết khi cấu hình phiên bản hỗ trợ và đã kiểm chứng interpolation/filtering.

**8. Khi có nhiều tags, có thể mặc định logic là AND không?**  
Không nên đoán trước khi thử trên version thực tế. Kiểm tra từng tag và tổ hợp với dữ liệu đối chứng, rồi ghi rõ hành vi.

**9. Link target Panel và Dashboard khác gì?**  
Panel nhằm mở chế độ xem panel có annotation; Dashboard mở sự kiện trong bối cảnh toàn dashboard. Kết quả cụ thể còn phụ thuộc annotation có thông tin association hợp lệ hay không.

**10. Annotation lúc 09:05, Time before 15m và Time after 30m sẽ cho cửa sổ nào?**  
Đối với một point annotation được liên kết như kỳ vọng: **08:50–09:35** theo cùng timezone.

**11. Time range của list và Time before/after có giống nhau không?**  
Không. Time range lọc **mục nào được liệt kê**; Time before/after định **cửa sổ mở ra khi click một mục**.

**12. Một region maintenance từ 08:50–09:20 có bắt buộc hiện khi dashboard xem 09:00–09:10 không?**  
Không kết luận trước khi xác minh cách backend/version lọc region theo overlap hay timestamp khác. Nới range bao toàn vùng rồi kiểm tra bản ghi gốc.

**13. Một annotation ghi “rollback completed” có chứng minh hệ thống đã khỏe không?**  
Không. Nó mô tả trạng thái thao tác được ghi nhận; cần thêm metrics, logs, traces và kiểm tra sức khỏe để chứng minh hồi phục.

**14. Show user cho biết người tạo nhưng có làm annotation tự động đáng tin hơn không?**  
Không. Metadata creator/provenance giúp truy nguồn, không tự xác minh độ chính xác của mô tả hay event time.

**15. Vì sao dùng annotation list cùng Time series thay vì thay thế Time series bằng list?**  
List cung cấp chuỗi sự kiện; Time series cung cấp số liệu và diễn biến. Phối hợp cả hai mới giúp điều tra trước/sau sự kiện.

**16. Một log chứa chữ “deploy” ở Loki có tự xuất hiện trong Annotations list không?**  
Không mặc định. Phải có nguồn/cơ chế tạo hoặc truy vấn annotations tương thích; logs bình thường không tự biến thành Grafana annotation.

**17. Tại sao Click một annotation mở được URL vẫn có thể xem sai sự cố?**  
Vì time picker, data source UID, biến service/environment, dashboard/panel association hoặc quyền đích có thể sai. Phải đối chiếu sau click.

**18. Vì sao một annotation hôm qua không có trong list hôm nay?**  
Có thể do relative dashboard range, tags, scope, Limit, quyền, retention hoặc bản ghi bị sửa/xóa. Không đủ căn cứ để nói “không có sự kiện”.

**19. Cần làm gì nếu automation tạo nhiều bản ghi deploy trùng nhau?**  
Kiểm tra deployment/event ID, đường ghi, logic retry và cơ chế chống trùng của nguồn. Không chỉ giảm Limit để che lỗi.

**20. Có nên dùng Annotations list làm hệ thống audit duy nhất cho deploy/incident không?**  
Không nếu cần độ đầy đủ, bất biến, retention và trách nhiệm pháp lý/vận hành. List hỗ trợ điều tra; hệ thống change/incident/audit phải quản lý hồ sơ chính thức theo chính sách.

## 20. Mẫu bàn giao cấu hình Annotations list

Khi chuyển một dashboard cho nhóm trực, có thể ghi một đoạn mô tả ngắn:

```text
Tên panel: Sự kiện cần xem — checkout
Mục tiêu: Đối chiếu deploy/rollback/incident với biểu đồ 5xx, p95
Grafana version: [ghi phiên bản thật]
Organization: [org được phép]
Dashboard UID: [UID thật]
Annotation source: [manual / API / nguồn đã kiểm chứng]
Query filter: [This dashboard / All dashboards]
Time range: [This dashboard / None]
Tags: [service:checkout, env:prod, loại sự kiện...]
Limit: [30]
Show: [time, tags, user theo chính sách]
Link target: [Panel / Dashboard]
Time before / after: [15m / 30m]
Quyền: [ai xem, ai được tạo/sửa annotations]
Retention: [chính sách của triển khai]
Kiểm tra đối chứng: [mốc và ID một annotation đã thấy]
Giới hạn: [không phải lịch sử alert đầy đủ; không thay đổi hệ thống]
```

Với incident handoff, bổ sung **From–To tuyệt đối**, timezone, service/environment/region, nguồn metrics/logs/traces, những mốc đã xác minh và các giả thuyết còn mở. Không đưa token, tài khoản cá nhân hoặc nội dung nhạy cảm vào tài liệu chia sẻ rộng.

## 21. Tài liệu tham khảo và giới hạn phiên bản

Các tài liệu chính thức có thể dùng để kiểm tra tên tùy chọn và hành vi trong **Grafana version đang triển khai**:

1. [Grafana — Annotations list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/annotations/): Query filter, Time range, Tags, Limit, Display và Link behavior.
2. [Grafana — Annotate visualizations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/): tạo annotations, built-in query và annotation queries.
3. [Grafana — Alert list](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/alert-list/): phân biệt danh sách trạng thái alert với danh sách annotations.
4. [Grafana — Annotations HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/annotations/): kiểm tra endpoint/schema/permissions khi tạo hoặc tra annotations bằng API ở phiên bản tương ứng.

Đường dẫn `latest` có thể đổi khi Grafana phát hành phiên bản mới. Trong môi trường thật, đối chiếu **version của instance**, tính năng visualization/plugin, org, nguồn annotations và các giới hạn RBAC trước khi dựa vào tên menu hoặc API schema.

## Ghi nhớ

**Annotations list là mục lục các dấu mốc sự kiện để điều tra**, không phải bảng alert đang firing hay hệ thống incident/audit hoàn chỉnh. Chọn **Query filter** để quyết định phạm vi dashboard, **Time range** để quyết định khoảng truy vấn, **Tags** để lọc đúng loại/service/môi trường và **Limit** để kiểm soát số mục hiển thị — không lấy số mục này làm tổng số sự kiện đã xảy ra. Bật các metadata cần thiết, chọn **Panel** hay **Dashboard** và đặt **Time before/Time after** để mở được biểu đồ trước/sau một sự kiện cụ thể. Khi nhìn thấy deploy, cảnh báo, rollback gần nhau, dùng Prometheus, Loki, Tempo và hồ sơ thay đổi để kiểm chứng; **mốc thời gian gợi ý nơi cần xem, chứ không tự chứng minh nguyên nhân hay kết quả thao tác**.
