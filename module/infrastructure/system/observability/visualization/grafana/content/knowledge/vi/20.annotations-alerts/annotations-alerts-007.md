# Dùng Alert list để hiển thị trạng thái cảnh báo liên quan

## 1. Mục tiêu: đặt trạng thái cảnh báo cạnh dữ liệu dùng để quyết định

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các nguồn tương thích. Người học dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Ở chương **Chú thích và cảnh báo**, bài này giải quyết một nhiệm vụ trực ca cụ thể: **dùng visualization Alert list để nhìn thấy những cảnh báo liên quan đến dashboard đang xem mà không phải tự tìm qua toàn bộ danh sách alert rules**.

Một dashboard checkout có thể cho thấy **5xx rate = 6%**, **p95 latency = 930 ms** và **RPS vẫn ổn định**. Nếu cạnh những biểu đồ đó có Alert list hiển thị **Checkout 5xx high — Firing (prod/ap)** và **Checkout p95 high — Pending (prod/ap)**, người trực ca biết thêm:
- Rule nào đã vượt điều kiện và đang phát cảnh báo.
- Rule nào mới vượt điều kiện nhưng chưa hoàn thành **pending period**.
- Những **service/region/environment** nào được rule theo dõi.
- Cần mở rule hay dashboard nào để xem biểu thức, lịch đánh giá và bằng chứng.
- Có phải một tình huống **No Data/Error** cần điều tra chất lượng telemetry thay vì đọc là khỏe.

**Alert list không tự phát hiện vấn đề**: nó hiển thị trạng thái từ các rule/alert instances mà hệ thống giám sát đã cấu hình và mà panel có thể truy cập. Nếu không có rule tương ứng, panel có thể trống ngay khi dịch vụ đang lỗi.

Sau bài học, bạn có thể:
1. Giải thích **alert rule**, **alert instance**, **rule evaluation**, **notification**, **annotation** và **Alert list panel** khác nhau thế nào.
2. Tạo một Alert list trên dashboard, chọn **phạm vi rule/instance** và **trạng thái cần xem** theo chức năng phiên bản.
3. Đọc các trạng thái **Normal, Pending, Firing/Alerting, Recovering** và các tình huống **No Data/Error** mà không suy diễn sai.
4. Lọc cảnh báo theo **folder, dashboard association, alert labels** hoặc khả năng tương đương để không trộn production, staging hay những service khác.
5. Thiết kế vị trí, thứ tự, giới hạn số dòng, refresh và liên kết sao cho người trực ca tìm được cảnh báo quan trọng.
6. Dùng **metrics Prometheus, logs Loki, traces Tempo, Explore** để kiểm chứng tín hiệu cảnh báo; hiểu vì sao panel hiển thị và notifications có thể khác nhau.
7. Thực hành trên các trường hợp **rule đang Firing, Pending, Normal, thiếu dữ liệu, bị silence và list rỗng**.

> **Lưu ý về phiên bản và quyền:** Tên tùy chọn của **Alert list visualization**, trạng thái mà nó hiển thị, việc liệt kê rule do Grafana quản lý hay datasource quản lý, chế độ **Current/Recent**, bộ lọc folder/labels, link chi tiết và quyền RBAC có thể thay đổi. Bài học dùng hành vi và ý nghĩa phổ biến, nhưng **không coi một tùy chọn UI là chắc chắn có** nếu phiên bản Grafana đang chạy không cung cấp.

## 2. Alert list là gì và không phải là gì?

**Alert list** là một **visualization panel** đặt trên dashboard để hiển thị **danh sách alerts/alert instances và trạng thái của chúng** theo phạm vi, bộ lọc và chế độ xem mà hệ thống hỗ trợ.

| Thành phần | Chức năng | Ví dụ | Không nên nhầm với |
| --- | --- | --- | --- |
| **Alert rule** | Định nghĩa query, biểu thức, điều kiện và lịch đánh giá | `checkout_5xx_high` | Một sự cố đã được xác nhận |
| **Alert instance** | Một thực thể trạng thái do một rule tạo, thường theo bộ labels | `checkout_5xx_high{region="ap"}` | Một rule khác chỉ vì khác region |
| **Alert list panel** | Hiển thị alerts/instances phù hợp bộ lọc | Dòng `Firing · checkout · ap` | Engine đánh giá rule |
| **Grafana Alerting** | Quản trị rules, evaluation, labels, policies và trạng thái | Rule group, contact point | Chỉ là một biểu đồ |
| **Notification** | Thông báo được gửi theo routing/grouping/timing | Email, webhook, on-call integration | Mỗi dòng Alert list luôn tạo một thông báo |
| **Annotation** | Đánh dấu một mốc/khoảng sự kiện trên time series | Deploy lúc 14:00 | Trạng thái alert đang Firing |
| **Explore** | Kiểm tra trực tiếp query và dữ liệu liên quan | PromQL 5xx, LogQL timeout, trace Tempo | Nơi thay thế mọi alert evaluation |

**Điểm phân biệt chính:** một rule có thể tạo **nhiều alert instances** theo service/region. Một Alert list có thể hiển thị một số hoặc nhiều instances, có thể giới hạn số lượng. **Số dòng trong list không tự bằng số rule, số thông báo, số incident hoặc số request lỗi.**

### 2.1. Luồng dữ liệu từ query đến danh sách

```mermaid
flowchart TD
    A["Prometheus/Loki/datasource: dữ liệu quan sát"] --> B["Alert rule queries và expressions"]
    B --> C["Evaluation group/schedule"]
    C --> D["Alert instances theo labels và trạng thái"]
    D --> E["Grafana Alerting API/state backend"]
    E --> F["Alert list visualization với filters"]
    D --> G["Notification policies và contact points"]
    F --> H["Người trực ca xem danh sách và mở rule"]
    H --> I["Dashboard metrics, Explore Loki, Tempo"]
    G --> J["Notifications theo routing/timing"]
```

Các đường **Alert list** và **notification** cùng sử dụng trạng thái cảnh báo nhưng phục vụ những tác vụ khác nhau. Thay đổi kiểu sắp xếp của Alert list **không** đổi notification policy; tăng auto-refresh của dashboard **không** tăng tần suất evaluation rule.

## 3. Khi nào Alert list thực sự có ích trên dashboard?

Một panel Alert list hợp lý khi người xem cần trả lời:

1. **Những cảnh báo nào đang liên quan đến service tôi xem?**
2. **Rule nào đã Firing và rule nào vẫn Pending/Recovering?**
3. **Ảnh hưởng đang xuất hiện ở region, cluster, instance hoặc route nào?**
4. **Một số đo bất thường đã được rule giám sát hay chưa?**
5. **Có tình huống No Data/Error cần điều tra thay vì tin số 0 hoặc ô màu xanh?**
6. **Có thể mở trang rule, panel liên quan và tài liệu xử lý từ danh sách không?**

Không nên dùng Alert list như:
- **Bảng tỷ lệ lỗi 5xx**: cần PromQL/metrics để định lượng tác động.
- **Nguồn chân lý duy nhất cho trạng thái dịch vụ**: rule có thể thiếu hoặc cấu hình sai.
- **Danh sách tất cả events trong lịch sử**: chế độ hiện tại thường là một snapshot; lịch sử/notification log cần công cụ thích hợp.
- **Cách tạo hoặc tắt alert rules**: panel hiển thị, không phải nơi áp dụng mọi sửa đổi quản trị.
- **Hệ thống quản lý incident**: một alert Firing có thể là tín hiệu điều tra; đánh giá severity, người phụ trách và closure còn phụ thuộc quy trình vận hành.

## 4. Vòng đời alert instance: đọc trạng thái có điều kiện

Trạng thái có thể được gọi là **Normal**, **Pending**, **Alerting/Firing**, **Recovering** trong một số phiên bản hoặc giao diện. **No Data** và **Error** còn có thể là trạng thái chất lượng thực thi, tình huống special alert instances hoặc được xử lý theo chính sách khác. Không giả định mọi từ ngữ là một enum giống nhau giữa các phiên bản.

| Trạng thái/nhóm trạng thái | Điều thường có nghĩa | Người trực ca nên kiểm tra |
| --- | --- | --- |
| **Normal/OK** | Điều kiện alert không còn thỏa tại lần đánh giá liên quan | Có dữ liệu mới không? Rule có đúng scope và mẫu số không? |
| **Pending** | Điều kiện đã thỏa nhưng chưa đủ thời gian chờ `for`/pending period để Firing | Mức vi phạm, độ dài, có đang kéo dài? |
| **Firing/Alerting** | Alert instance thỏa điều kiện phát cảnh báo theo rule | Severity, ảnh hưởng thực, runbook, metrics và mốc bắt đầu |
| **Recovering** nếu có | Điều kiện đã hết nhưng rule còn trong thời gian giữ firing hoặc giai đoạn chuyển tiếp | Keep firing for, telemetry có ổn định không? |
| **No Data** | Query không có dữ liệu theo điều kiện xử lý No Data | Selector, scrape, service tồn tại, time range, pipeline |
| **Error** | Rule evaluation/query lỗi | Datasource, timeout, syntax, permissions, backend health |
| **Resolved** trong lịch sử/notification | Một alert đã chuyển khỏi trạng thái firing theo cơ chế tương ứng | Mốc giải quyết của rule khác mốc phục hồi toàn bộ hệ thống |

### 4.1. Normal không chứng minh dịch vụ khỏe

Ví dụ rule chỉ giám sát `5xx rate > 5%` có thể là **Normal** vì:
- Tỷ lệ lỗi thật sự thấp hơn 5%.
- Traffic bằng 0 nên không có tỷ lệ hợp lệ.
- Numerator 5xx không có series, query không trả dữ liệu.
- Rule bị loại khỏi phạm vi Alert list vì filter hoặc quyền.
- Rule đang bị pause/không được đánh giá như người xem tưởng.

Chỉ khi biết rule còn hoạt động, có dữ liệu đúng, mẫu số dương, phạm vi và điều kiện đúng thì **Normal** mới là tín hiệu hỗ trợ đánh giá.

### 4.2. Pending không phải “chưa có vấn đề”

Một rule có điều kiện `5xx rate > 5%` và pending period 5 phút có thể **Pending** trong vài phút đầu của lỗi, dù người dùng đã thấy giao dịch thất bại. Đặt một list chỉ hiển thị Firing mà giấu Pending có thể làm người trực ca tưởng sự cố chưa bắt đầu. Việc có hiển thị Pending phải căn cứ **tác vụ trực ca và nhiễu mong muốn**.

## 5. No Data và Error là trạng thái chất lượng dữ liệu, không phải số 0

Một query Prometheus thiếu series **không đồng nghĩa** metric bằng 0. Khi rule evaluation không có dữ liệu hoặc gặp lỗi, Grafana có thể áp chính sách **No Data/Error handling** riêng hoặc tạo trạng thái/alert instances phản ánh tình trạng đó theo phiên bản và cấu hình.

Ví dụ:

| Tình huống | Ý nghĩa thực | Không nên kết luận |
| --- | --- | --- |
| `rate(requests_total[5m]) = 0` nhưng có samples mới | Tốc độ request quan sát bằng 0 | Dịch vụ khỏe hay đang chết |
| Query không trả series của checkout | Có thể thiếu metric, selector sai hoặc mất telemetry | 0 requests/giây đã được xác nhận |
| `up{job="checkout"}=0` được scrape | Target được quan sát là scrape thất bại | 0 lỗi ứng dụng |
| Datasource Prometheus timeout | Evaluation Error | Rule Normal hoặc 5xx bằng 0 |
| Loki chưa ingest log trong 5 phút | Có thể không có log hoặc pipeline trễ | Không có lỗi HTTP |
| Không có trace Tempo | Có thể sampling/retention/search lag | Không có request chậm |

**Thiết kế Alert list an toàn** phải cho phép người vận hành phát hiện **sự thiếu dữ liệu đáng quan tâm**, hoặc phải có panel/alert bổ sung cho telemetry health. Nếu chỉ lọc Firing và bỏ các dạng No Data/Error khỏi phạm vi quan sát, một danh sách trống có thể gây cảm giác an toàn giả.

## 6. Alert rule và alert instance: vì sao một rule có nhiều dòng?

Giả định rule **Checkout 5xx high** tính tỷ lệ lỗi theo `service` và `region`. Trong một lần đánh giá nó có ba series:

| Rule | Label service | Label region | Query result | Instance state |
| --- | --- | --- | ---: | --- |
| checkout_5xx_high | checkout | ap | 6,0% | Firing |
| checkout_5xx_high | checkout | eu | 0,7% | Normal |
| checkout_5xx_high | checkout | us | 5,5% | Pending |

Đây có thể là **ba instances của cùng một rule**, không nhất thiết ba rule khác nhau. Một Alert list lọc chỉ Firing sẽ có thể hiển thị **ap** nhưng không hiển thị **us** đang Pending. Một list lọc trạng thái khác hoặc giới hạn số dòng có thể cho hình ảnh không đầy đủ.

### 6.1. Labels là chìa khóa lọc và định danh

Labels thường có hai nguồn:
- Labels cố định gắn trên **rule** như `team=payments`, `severity=page`, `environment=prod`.
- Labels của **query result/series** như `service=checkout`, `region=ap` nếu chúng được giữ qua evaluation/expressions và được rule sử dụng làm dimensions.

Các giá trị thực tế phụ thuộc cách thiết kế rule, query, biểu thức và engine. Không mặc định alert instance có mọi label từ Prometheus nếu rule đã dùng phép aggregate loại mất nhãn.

**Không lạm dụng high-cardinality labels** như request ID, raw URL chứa tham số cá nhân hoặc trace ID trong mỗi alert instance. Một rule có thể tạo quá nhiều instances, gây nhiễu Alert list và hệ thống notification. Dùng labels ổn định cho định danh; lưu chi tiết động trong dashboard/traces theo cơ chế phù hợp.

## 7. Phạm vi “liên quan” phải được định nghĩa trước khi cấu hình list

Từ **liên quan** trong tiêu đề bài học cần có ý nghĩa rõ:

- **Cùng service:** dashboard checkout chỉ hiển thị alerts checkout và các dependency ảnh hưởng đến checkout.
- **Cùng môi trường:** production không lẫn staging.
- **Cùng region/cluster:** nếu dashboard đang khoanh vùng `ap`, có cần loại alerts `eu` không?
- **Cùng đội:** trực ca payments quan tâm rules thuộc team payments và các hạ tầng phụ thuộc.
- **Cùng mục đích:** trang tổng quan có thể cần Firing/Pending/No Data, trong khi trang chi tiết cần cả Normal/Recovering và lịch sử gần đây.

| Dashboard | Bộ lọc alert phù hợp | Điều phải ghi rõ |
| --- | --- | --- |
| `Checkout overview` | Service checkout + prod, các rule SLI và telemetry | Có bao gồm DB/pool dependency alerts? |
| `Payments on-call` | Team payments + prod, mức severity cần trực | Có bị giới hạn theo folder tạo rule không? |
| `Region ap incident` | Env prod + region ap + một số global dependency rules | Global rules không có label region phải xử lý riêng |
| `All services status` | Nhóm rules rộng, có sorting và giới hạn thiết kế | Một list Top N không phải toàn bộ |
| `Checkout history review` | Trạng thái gần đây và time range phù hợp nếu tính năng có | Recent events không tương đương toàn bộ incident history |

**Không chỉ dựa vào tên dashboard** để cho rằng Grafana tự biết những alert nào “liên quan”. Cần chọn phạm vi bằng cấu hình có hỗ trợ, hoặc thiết kế labels/folders/rules để list có thể lọc một cách đáng tin cậy.

## 8. Folder và dashboard association: hai khái niệm khác label service

Tùy phiên bản, Alert list có thể cho lọc theo **folder**, những alerts liên quan tới **dashboard hiện tại**, một danh sách rule hoặc các **alert instance labels**. Ý nghĩa chúng không giống nhau.

| Cách lọc | Giúp trả lời | Rủi ro |
| --- | --- | --- |
| **Folder** chứa alert rules | Những rules thuộc một miền quản trị? | Rule liên quan có thể đặt ở folder khác |
| **Chỉ alerts gắn với dashboard** (nếu có) | Những rules đã liên kết/dashboard-associated? | Rule chưa liên kết đúng có thể bị bỏ dù thực sự liên quan |
| **Labels `service=checkout`** | Những instances nào tự nhận là checkout? | Label bị thiếu/khác tên sẽ làm mất alerts |
| **Labels `team=payments`** | Alerts do đội nào sở hữu? | Không bao gồm shared DB/dependency rules nếu team khác |
| **State filter** | Chỉ Firing, Pending hoặc trạng thái khác? | Có thể giấu No Data/Error hoặc alerts vừa Resolved |
| **Limit/Sort** | Những alerts được ưu tiên xem trước? | Một danh sách ngắn có thể ẩn alerts quan trọng |

**Chú ý:** mối liên kết alert rule với dashboard/panel có thể cần cấu hình trong rule hoặc metadata; việc chỉ đặt Alert list trong một dashboard **không tự đăng ký tất cả rules trong folder** là “associated with dashboard” theo mọi phiên bản.

### 8.1. Quy tắc chọn phạm vi không phụ thuộc UI

Nếu phiên bản không có một bộ lọc cần thiết, đừng tự khẳng định nó hoạt động. Có thể:
- Chuẩn hóa **rule labels** để lọc theo tập được hỗ trợ.
- Đặt rules vào **folders** có cấu trúc nhất quán khi có quyền và nhu cầu.
- Tạo **hai Alert lists** với phạm vi khác nhau (dịch vụ và shared dependencies) nếu khả thi.
- Sử dụng trang **Alerting → Alert rules** hoặc dashboard điều tra riêng để xem tập rộng hơn.

Không nên copy một Alert list “global all alerts” vào mọi dashboard rồi trông chờ người trực phân biệt hàng trăm dòng không liên quan.

## 9. Dashboard variables có tự lọc Alert list không?

Dashboard có thể chọn `environment=prod`, `service=checkout`, `region=ap`. Điều này **không bảo đảm** Alert list được lọc bởi cùng variables như các PromQL panels.

Một Time series có thể chạy:

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Trong khi Alert list có cơ chế lấy dữ liệu **từ hệ thống alert state**, với các bộ lọc riêng. Không thể mặc định vì PromQL dùng `$service` nên Alert list cũng dùng được `$service` theo cùng cú pháp.

**Kiểm thử bắt buộc:**
1. Chọn `service=checkout`, xem những alert instances nào hiện.
2. Đổi `service=catalog`, kiểm tra list có thật sự đổi không.
3. Nếu không đổi, xem bộ lọc Alert list có **hỗ trợ nội suy dashboard variables** trong phiên bản hiện tại hay không.
4. Nếu chưa hỗ trợ, đặt **nhãn/tiêu đề rõ** (“Alert list: tất cả payments production”) hoặc dùng giải pháp phân nhóm hợp lý; không nói list đang theo service nếu không đúng.
5. Test `All`, multi-select và các label values chứa ký tự đặc biệt.

Một bộ lọc “service=checkout” được **hard-code** trên Alert list có thể đúng cho dashboard chuyên biệt checkout, nhưng không đúng cho dashboard người dùng chuyển service tùy ý. **Cấu hình phải nhất quán với lời hứa của giao diện**.

## 10. Xây quy ước labels để Alert list hữu dụng lâu dài

Một quy ước minh họa cho các rules payments:

| Label | Ví dụ | Phù hợp dùng để |
| --- | --- | --- |
| `environment` | `prod` | Phân biệt production/staging |
| `service` | `checkout` | Lọc theo ứng dụng |
| `team` | `payments` | Ownership/routing |
| `severity` | `page`, `ticket` | Ưu tiên hiển thị và routing theo chính sách |
| `region` | `ap`, `eu` | Khoanh vùng nếu rule có dimension region |
| `alertname` hoặc tên rule | `checkout_5xx_high` | Nhận diện loại điều kiện |
| `cluster` | `payments-a` | Scope hạ tầng khi cần |

**Đừng giả định tất cả labels trên có sẵn** trong Grafana. Chúng cần được định nghĩa thực sự ở rule hoặc được giữ từ query.

### 10.1. Tên nhất quán để filter không bị rỗng

Một rule dùng `service_name=checkout`, rule khác dùng `service=checkout`; Alert list lọc theo `service=checkout` có thể bỏ mất rule đầu. Một rule dùng `env=production`, rule khác dùng `environment=prod` gây tình trạng tương tự.

Nếu đang di chuyển giữa labels conventions:
- Kiểm kê những labels thật trong **Alerting → Alert rules** và alert instances có quyền.
- Chuẩn hóa theo quy trình quản trị rules, không sửa tùy tiện các labels có ảnh hưởng routing.
- Trong quá trình chuyển tiếp, ghi rõ **phạm vi lọc không đầy đủ** trên dashboard.
- Kiểm tra hệ thống notification policies và silences dựa trên labels trước khi đổi tên: một thay đổi label có thể đổi route thông báo.

### 10.2. Label severity là phân loại, không phải con số đo

Một instance `severity=page` có thể Normal; một instance `severity=ticket` có thể Firing. Label severity xác định **mức ưu tiên theo chính sách**, còn state cho biết **điều kiện hiện tại**. Sắp xếp list chỉ theo severity mà không xét Firing/Pending có thể làm người xem bỏ qua một vấn đề đang diễn ra.

## 11. Current state, Recent changes và độ dài lịch sử

Một số phiên bản Alert list có cách chọn **trạng thái hiện tại (Current)** hoặc **các cảnh báo/trạng thái gần đây (Recent)**, hay tùy chọn tương tự. Cần biết câu hỏi mà mỗi chế độ trả lời:

| Mục đích | Kiểu xem thích hợp | Không được suy |
| --- | --- | --- |
| “Hiện tại có cảnh báo nào đang hoạt động?” | Current/Firing/Pending, nếu được hỗ trợ | Không có dòng nghĩa chưa từng có sự cố |
| “Vừa có alert nào đổi trạng thái?” | Recent/recent changes nếu có | Tất cả alert events trong quá khứ đều được giữ |
| “Vì sao một alert đã resolved?” | Alert rule state history, event history, Explore | Current list kể toàn bộ diễn biến |
| “Có alert nào mất dữ liệu?” | Filter/state/health thích hợp hoặc view riêng | Chỉ xem Firing là đủ |
| “Mỗi team nhận mấy notifications?” | Notification history/receiver system | Đếm rows Alert list bằng số notification |

**Dashboard time picker** và **thời gian mà Alert list sử dụng** không nhất thiết có cùng semantics. Một panel Current phản ánh lần đánh giá mới nhất, không có nghĩa nó liệt kê mọi alert Firing trong “Last 30 minutes”. Một chế độ Recent có thể dùng phạm vi/lịch sử riêng tùy phiên bản và retention. **Hãy kiểm tra trên UI** thay vì dựa vào nhãn time picker của dashboard.

### 11.1. Khi điều tra sự cố đã qua

Nếu incident xảy ra hôm qua và alert đã Resolved, list Current có thể không cho thấy nó như khi Firing. Đừng chuyển dashboard time range sang hôm qua rồi giả định Current list sẽ “quay ngược trạng thái”. Hãy dùng **rule state history** hoặc nguồn sự kiện lịch sử được hệ thống hỗ trợ, kèm logs/metrics theo khoảng thời gian đó.

## 12. Refresh Alert list khác thời gian đánh giá rule

Một dashboard có thể refresh mỗi **30 giây**, trong khi alert rule được đánh giá mỗi **1 phút**, có pending period **5 phút** và data ingest lag **45 giây**.

Một luồng thời gian minh họa:

```text
14:00:00  Mức lỗi bắt đầu vượt ngưỡng thực tế
14:00:45  Mẫu mới đến datasource sau ingest lag
14:01:00  Evaluation đầu tiên thấy điều kiện đúng → Pending
14:06:00  Đủ pending period, điều kiện vẫn đúng → Firing
14:06:30  Dashboard refresh và Alert list phản ánh Firing
```

Các thời điểm chỉ minh họa; lịch thực, evaluation và trạng thái có thể khác. **Điểm chính:** tăng refresh của Alert list từ 30 giây xuống 5 giây không làm rule Firing sớm hơn nếu rule vẫn đánh giá mỗi phút với pending 5 phút.

### 12.1. Phân biệt ít nhất bốn độ trễ

1. **Telemetry delay:** scrape, batch, remote-write, Loki/Tempo ingestion.
2. **Query/evaluation window:** `rate(...[5m])`, step, aggregation.
3. **Alert lifecycle delay:** evaluation interval, pending/keep-firing period, state transition.
4. **UI delay:** dashboard auto-refresh, network và browser render.

Đừng diễn giải mốc “Firing” trên Alert list là **thời điểm đầu tiên khách hàng bị lỗi**. Có thể cần dashboard metrics và annotations để xác định lúc bắt đầu thực.

## 13. Cấu hình một Alert list trên dashboard

Thực hiện trong **dashboard được cấp quyền sửa hoặc bản sao thực hành**. Tên menu có thể khác theo phiên bản.

1. Mở dashboard `Checkout overview` và xác định **đối tượng sử dụng**: người trực ca production.
2. Thêm panel/visualization mới, chọn **Alert list** trong danh sách visualization được cài.
3. Xác định muốn xem **Current** hay **Recent** khi phiên bản hỗ trợ lựa chọn đó. Với dashboard trực ca, ưu tiên tình trạng hiện tại; nếu điều tra lịch sử, dùng nguồn lịch sử thích hợp.
4. Cấu hình **rule/instance scope**: folder, dashboard-associated alerts, labels `service=checkout`, `environment=prod` hoặc filters được phiên bản hỗ trợ.
5. Chọn **những trạng thái cần hiển thị** theo mục tiêu: thường Firing/Alerting, Pending, và tín hiệu No Data/Error; có thể đưa Recovering nếu có. Normal dùng khi cần tổng quan độ bao phủ rules, nhưng dễ làm list dài.
6. Đặt **sort order và limit** nếu có: người xem cần thấy alerts quan trọng ở đầu; đảm bảo limit không che một instance critical.
7. Đặt **panel title** thể hiện phạm vi thật, ví dụ `Checkout production — relevant alerts`. Không đặt `All checkout alerts` nếu bạn chỉ lọc một folder hoặc Top 10.
8. Điều chỉnh **kích thước và vị trí** đủ đọc tên rule, trạng thái và labels, không ép list thành một ô Stat quá nhỏ.
9. Lưu, chuyển sang **View**, kiểm tra các dòng hiện, đường mở rule/dashboard và cách cập nhật.
10. Thử thay **environment/service variables**, thay quyền người dùng, so với trang Alerting để xác nhận không bỏ sót alerts liên quan.

Nếu phiên bản yêu cầu cấu hình query/filter bằng cách khác, dùng cơ chế tương ứng; **đừng tạo một Prometheus query trong panel rồi cho rằng nó thay thế engine Alert list**.

## 14. Đặt Alert list ở đâu để hỗ trợ luồng điều tra?

Một bố cục gợi ý cho dashboard checkout:

```text
[Environment: prod] [Service: checkout] [Region: All] [Last 30m] [Refresh: 30s]

TÌNH HÌNH CHUNG
[5xx rate (%)] [p95 latency (ms)] [Requests/s] [Telemetry freshness]

CẢNH BÁO LIÊN QUAN
[Alert list: checkout prod — Firing / Pending / No Data/Error]

DIỄN BIẾN VÀ PHẠM VI
[5xx and traffic timelines] [p95 timeline] [Top affected routes / regions]

BẰNG CHỨNG
[Open Loki logs] [Open Tempo traces] [Runbook / incident link]
```

**Vì sao cạnh metrics?** Người trực ca có thể đối chiếu:
- Một alert Firing với **chính giá trị metric** và time range.
- Một alert Pending với **xu hướng đang xấu dần**.
- Một alert No Data/Error với **sample age** hoặc target scrape health.
- Một alert vừa Resolved với **traffic/latency/5xx có thực sự phục hồi**.

Không đặt Alert list quá sâu sau hàng chục biểu đồ vì nó mất tác dụng nhận biết nhanh. Ngược lại, nếu dashboard là TV theo dõi SLO với hàng trăm rules, có thể tách **Alert list cấp đội** sang dashboard chuyên biệt để tránh che các SLI cốt lõi.

### 14.1. Nhiều list nhỏ hay một list dài?

Hai panel có thể dễ dùng hơn một danh sách 200 dòng:
- **Customer impact:** 5xx, latency, availability, request success SLO.
- **Observability/dependencies:** scrape/ingest health, queue, DB pool, upstream outages.

Tuy nhiên, hai lists có thể trùng instances; nếu áp dụng, **ghi tiêu chí và xử lý trùng**. Không coi “tổng số dòng ở hai list” là số cảnh báo duy nhất.

## 15. Sắp xếp, giới hạn số dòng và tránh giấu cảnh báo nghiêm trọng

Một Alert list có thể cung cấp sort order, giới hạn hàng hoặc cách nhóm/sắp thứ tự theo trạng thái/thời gian tùy phiên bản. Người thiết kế phải trả lời:

- **Sort theo gì?** State, time of last change, tên rule hay một lựa chọn khác được UI hỗ trợ.
- **Limit = bao nhiêu?** Một giới hạn `10` có thể che Firing thứ 11.
- **Những trạng thái nào đã bị loại?** Normal? Pending? No Data/Error?
- **Một rule với 100 instances** có thể chiếm toàn bộ list, giấu rules khác không?
- **Có đường mở danh sách đầy đủ** ở trang Alerting hoặc dashboard chuyên sâu không?

### 15.1. Không tự hứa “sort theo severity” nếu UI không hỗ trợ

Severity thường là label do tổ chức đặt, không phải lúc nào cũng là tùy chọn sort gốc của Alert list. Nếu không thể sort theo label đó, **không đặt tiêu đề `Priority sorted`**. Có thể dùng filter/folder hoặc thiết kế các lists khác nhau, hay điều hướng đến trang có tính năng hỗ trợ.

### 15.2. Một rule nhiều instances và hạn chế Top N

Ví dụ `Pod restart high` tạo 50 instances theo pod; list giới hạn 20. Nếu 20 dòng đầu là các pod của cùng một service, người trực có thể không thấy một alert `DB unavailable` khác.

Cách xử lý:
1. Thiết kế label dimensions của alert rules có mục đích.
2. Ưu tiên **team/service dashboards** với scope rõ.
3. Khi phù hợp, tạo một rule tổng hợp service-level cho trực ca và giữ pod-level ở phần điều tra sâu.
4. Hiển thị/ghi rõ **list có giới hạn**, có link tới Alerting đầy đủ.
5. Đánh giá cardinality và notification grouping, không chỉ sửa UI limit.

## 16. Cảnh báo Firing, silence, mute và notification: các trạng thái khác nhau

Một alert instance có thể **Firing** trong khi **không gửi thông báo** vì đã được silence, mute timing, cấu hình routing hoặc gộp notification. Khi đó Alert list có thể vẫn cho thấy trạng thái Firing, tùy cách phiên bản biểu diễn suppression.

| Khía cạnh | Câu hỏi | Hệ thống cấu hình |
| --- | --- | --- |
| **State** | Điều kiện có đang Firing? | Alert rule evaluation |
| **Silence** | Có tạm ngăn notification cho labels/instance? | Silence/Alertmanager hoặc tính năng tương ứng |
| **Mute timing** | Có lịch ngăn gửi ở một khoảng? | Notification policy/timing |
| **Grouping** | Nhiều instances có được nhóm thành một message? | Notification routing |
| **Contact point** | Message gửi đi đâu? | Email, webhook, on-call system |
| **Alert list filter** | Có hiển thị instance này trên dashboard? | Visualization config |

**Không kết luận** “không có notification” đồng nghĩa alert Normal. Cũng không kết luận một dòng Firing chắc chắn đã được gửi đến người trực. Nếu cần xác minh thông báo, xem **notification routing/delivery history** theo quyền, không chỉ quan sát panel.

### 16.1. Paused rule khác silenced alert

- **Paused/disabled evaluation**: rule có thể không được đánh giá theo lịch; trạng thái/hiển thị phụ thuộc phiên bản.
- **Silence**: thường nhằm chặn thông báo cho các matches, không sửa bản thân kết quả metric.
- **Mute timing**: quy định khi nào notifications được gửi hoặc bị chặn.
- **Alert list filter**: chỉ chọn gì hiển thị trên dashboard.

Bốn điều này **không nên dùng thay cho nhau**. Đặc biệt, ẩn một alert khỏi Alert list **không** phải thao tác xử lý sự cố hay tắt cảnh báo.

## 17. Prometheus: xây tín hiệu nền để hiểu vì sao rule Firing

Ví dụ minh họa hệ thống có counter `http_requests_total` với labels `environment`, `service`, `region`, `status` và histogram `http_request_duration_seconds_bucket`. Đây là **tên metric giả định**, cần thay bằng instrumentation thật.

### 17.1. Tổng requests/giây

```promql
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Query này trả **requests/giây theo service và region**. Nếu rate bằng 0 nhưng samples vẫn mới, đó là **traffic quan sát bằng 0**; không tự là dịch vụ khỏe.

### 17.2. HTTP 5xx rate (%)

```promql
100 *
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    environment="prod",
    service="checkout"
  }[5m])
)
```

Nếu numerator và denominator hiện diện, cùng scope/window và mẫu số dương, kết quả là **phần trăm 0–100**. Nhưng:
- Khi **không có series 5xx**, tử có thể rỗng và không cho tỷ lệ 0.
- Khi denominator **bằng 0**, ratio không xác định hoặc không hữu hạn.
- Khi query thiếu samples, rule có thể đi vào xử lý No Data/Error thay vì trạng thái Normal tùy cấu hình.
- Nếu query ở rule giữ `region` mà dashboard metric tổng hợp bỏ `region`, hãy kiểm tra hai phép đo có cùng grain không trước khi so.

### 17.3. p95 latency

```promql
histogram_quantile(
  0.95,
  sum by (le, service, region) (
    rate(http_request_duration_seconds_bucket{
      environment="prod",
      service="checkout"
    }[5m])
  )
)
```

Với **classic histogram** metric đo seconds, p95 ở đơn vị **giây**. Đừng so giá trị `0.93` giây trong rule với threshold `900` milliseconds mà không chuyển đơn vị. Các loại histogram/instrumentation khác có thể cần cú pháp khác.

**Alert list không hiển thị đầy đủ các phép kiểm tra này như một biểu đồ.** Hãy đặt các Time series/Stat kề bên để người trực có thể xác minh thực tế.

## 18. Mô hình rule: condition, pending period và labels

Giả sử đội payments thiết kế rule cho checkout. Một **đặc tả khái niệm** (không phải YAML provisioning chạy trực tiếp) như sau:

```yaml
rule_name: checkout_5xx_high
data_source: Prometheus
scope:
  environment: prod
  service: checkout
group_by:
  - service
  - region
signal: 5xx_rate_percent_over_5m
condition: value > 5
evaluation_interval: 1m
pending_period: 5m
labels:
  team: payments
  severity: page
  environment: prod
annotations:
  summary: "Checkout 5xx high for an evaluated region"
  runbook: "Internal approved runbook reference"
```

Điều cần đọc và kiểm chứng:
- **Signal** có mẫu số dương, labels đúng và xử lý missing data có chủ đích.
- **Condition > 5** tương ứng thang **% 0–100**, không nhầm tỷ lệ 0–1.
- **Evaluation interval 1m** khác **dashboard refresh**.
- **Pending period 5m** tạo giai đoạn Pending trước Firing khi điều kiện duy trì theo quy tắc.
- **Labels** `team`, `severity`, `environment` giúp filter/routing; `region` có thể đến từ series nếu rule giữ dimension.
- **Annotations của alert rule** như summary/runbook mô tả instance khi có alert. Chúng **không đồng nhất** với dashboard time-series annotation đánh dấu deploy.

Nếu metric p95 có quá ít mẫu trong 5 phút, rule cần policy cho **insufficient samples** và No Data. Một alert rule “có cấu hình” không đồng nghĩa kết quả luôn đáng tin.

## 19. Một ví dụ Alert list có ý nghĩa cho checkout production

Tại thời điểm minh họa 14:12, dashboard đang chọn production checkout. Alert list được thiết kế để theo dõi SLI, dependency và observability health:

| Alert instance hiển thị | Scope | Trạng thái ví dụ | Diễn giải ban đầu |
| --- | --- | --- | --- |
| `checkout_5xx_high` | prod / ap | **Firing** | Tỷ lệ 5xx vượt rule đủ thời gian |
| `checkout_p95_high` | prod / ap | **Pending** | Latency mới vượt điều kiện, cần xem xu hướng |
| `checkout_5xx_high` | prod / eu | **Normal** nếu được cấu hình hiển thị | Region eu chưa vượt threshold tương ứng |
| `checkout_db_pool_pending` | prod / payments-a | **Firing** | Manh mối saturation, chưa chứng minh root cause |
| `checkout_scrape_health` | prod / target-b | **No Data/Error hoặc alert tương ứng** | Cần kiểm tra telemetry/evaluation, phụ thuộc policy |
| `checkout_queue_depth` | prod / ap | **Normal** nếu hiển thị | Chưa vượt rule; không chứng minh queue không có vấn đề |

**Lưu ý:** các hàng trên là **số liệu và rule names minh họa**, không mô tả một hệ thống đang chạy. Một Alert list thật có thể ẩn Normal hoặc không có tùy chọn hiển thị trạng thái health riêng. Đừng cho rằng chính xác sáu dòng sẽ xuất hiện chỉ vì rule đã tồn tại.

### 19.1. Đọc cùng RPS, p95, 5xx và freshness

- Nếu 5xx Firing, kiểm tra **lượng request lỗi tuyệt đối** và traffic.
- Nếu p95 Pending, xem **cửa sổ 5 phút và histogram** của rule.
- Nếu DB pool Firing, xem **pending connections, throughput, timeout logs**.
- Nếu scrape health có vấn đề, kiểm tra **sample age và `up`** trước khi kết luận dịch vụ đã hồi phục.
- Nếu một alert Normal nhưng panel metric lại xấu, kiểm tra **rule evaluation, condition, time windows, labels và filter** thay vì chọn một nguồn làm “đúng” theo cảm giác.

## 20. Scrape health và telemetry: nên có cảnh báo độc lập

Một rủi ro phổ biến là chỉ tạo alert `5xx rate high`. Khi service mất scrape, query 5xx ratio có thể không có kết quả. Nếu Alert list chỉ hiển thị Firing của error-rate rule và bỏ trạng thái No Data/Error, nó sẽ trông rỗng/khỏe trong lúc giám sát bị mù.

Ví dụ một tín hiệu Prometheus về **scrape thất bại**:

```promql
up{job="checkout"} == 0
```

Nếu một target có series `up=0`, biểu thức có thể trả thông tin scrape failure theo labels. Nhưng khi **series `up` hoàn toàn không tồn tại**, biểu thức này không tự tạo một phần tử target đã biến mất.

Một cách kiểm tra **vắng toàn bộ series phù hợp trong cửa sổ**:

```promql
absent_over_time(up{job="checkout"}[10m])
```

Đây là ví dụ về sự vắng **mọi series khớp selector** trong khoảng; nó **không phải detector đầy đủ cho mỗi target biến mất** khi các target khác cùng job vẫn còn. Muốn phát hiện thiếu từng target, cần inventory/target discovery hoặc cách thiết kế expected-series phù hợp. Một rule có thể dùng metric ingest/scrape health riêng với query và labels thật của hệ thống.

### 20.1. Quy tắc trình bày an toàn

- Một Alert list về **sức khỏe telemetry** nên có phạm vi rõ và không bị ẩn như “chỉ lỗi phụ”.
- Thể hiện trạng thái No Data/Error hoặc alert health tương ứng **nếu được cấu hình thực sự**.
- Đặt traffic và sample-age cạnh các SLI.
- Đừng chuyển No Data thành 0% hoặc dùng value mapping làm toàn bộ bảng xanh.
- Khi nguồn giám sát có vấn đề, xử lý observability trước khi dùng kết quả vắng mặt để kết luận vận hành.

## 21. Loki và Tempo: Alert list là điểm bắt đầu, không là bằng chứng cuối

Một alert instance `checkout_5xx_high{region="ap"}` có thể dẫn đến chuỗi điều tra:

```mermaid
flowchart TD
    A["Alert list: checkout 5xx Firing ở prod/ap"]
    B["Time series Prometheus: 5xx, RPS, p95"]
    C["Explore Loki: logs timeout và HTTP errors"]
    D["Tempo: trace ID có thật hoặc TraceQL search"]
    E["Đối chiếu deploy annotation, dependency, DB queue"]
    F["Phân loại nguyên nhân và xác minh phục hồi"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

### 21.1. Logs Loki minh họa

Nếu Loki có labels `service_name` và `environment`:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

LogQL này trả **log entries chứa timeout**, không phải tỷ lệ HTTP 5xx. Query label khác Prometheus: `service_name` không đồng nhất `service` nếu không có mapping.

Nếu logs không có vì retention, sampling, batch lag hoặc sai labels, **không kết luận** alert Firing là false positive.

### 21.2. Traces Tempo minh họa

Nếu Tempo có instrumentation `resource.service.name`:

```traceql
{ resource.service.name = "checkout" && duration > 500ms }
```

Kết quả TraceQL là những traces/spans thỏa điều kiện query, **không tự là mẫu số toàn hệ thống**. Chỉ mở trace cụ thể qua trace ID thực, exemplar hoặc correlation đã được cấu hình.

**Thời gian:** alert Firing có thể trễ hơn spike metrics do pending period; khi mở Loki/Tempo, nên dùng **incident window** dựa trên biến động metrics và annotation, không chỉ một phút đúng lúc alert chuyển Firing.

## 22. Liên kết, quyền xem và phân quyền sửa alerts

Một Alert list có thể cung cấp các tương tác mở **alert rule details, alert instances, dashboard liên quan hoặc source** tùy phiên bản. Khi người dùng nhấp một dòng, cần kiểm tra **đích thực tế**:

- Đích có phải **đúng rule/instance**, không chỉ một rule cùng tên trong folder khác?
- Link có giữ **service, region, environment, time range** cần thiết cho điều tra?
- Người xem có quyền đọc rule/datasource/dashboard đích không?
- Nếu rule có **runbook URL hoặc panel/dashboard association**, nó có đáng tin và được cập nhật không?
- Nếu muốn xem logs/traces, có đường drilldown tiếp theo không, hay đang cố mở Tempo từ alert mà **không có trace ID**?

**Tách quyền rõ ràng:**
- Người trực có thể chỉ cần **xem Alert list và rule details**.
- Người tạo/chỉnh rule cần quyền riêng theo **folder/RBAC**.
- Người quản lý notifications/silences có thể cần quyền khác.
- Người xem logs/traces còn phụ thuộc **datasource và tenant permissions**.

Không nhúng API tokens, secrets, dữ liệu cá nhân hoặc raw log nhạy cảm trong alert labels/annotations/link. Việc một Alert list mở đúng URL **không** thay cho kiểm tra quyền và cô lập tenant ở đích.

## 23. Provisioning và thay đổi rule: panel không phải nguồn cấu hình

Trong môi trường thực, dashboard và alert rules có thể được quản lý bằng **Git/provisioning, UI hoặc API**. Một số Grafana-managed alert rules có thể được provision từ files hoặc hệ thống triển khai theo quy trình.

**Nguyên tắc quản trị:**
1. Nếu dashboard được quản lý từ Git/provisioning, thay đổi Alert list **ở nguồn quản lý** theo quy trình; sửa trực tiếp trên UI có thể bị ghi đè.
2. Nếu alert rule được provision, không sửa ngưỡng/evaluation/labels tùy tiện trên UI trái với quyền/source-of-truth.
3. Nếu đổi label `service` hoặc `severity` để lọc Alert list, kiểm tra tác động đến **notification policy, silences và routing**.
4. Nếu đổi folder/rule name, xác minh bộ lọc Alert list còn chọn đúng.
5. Sau thay đổi, làm kiểm tra **Save/reload/readback** dashboard và xem danh sách alerts thực, không chỉ thấy editor không báo lỗi.
6. Tạo test rule và dữ liệu minh họa **trong môi trường thực hành**, không gửi notification giả tới on-call production.

**Quan trọng:** thêm Alert list không tự tạo mới alert rules và không tự cập nhật contact points. Nếu list rỗng vì không có rule liên quan, phải thiết kế rules qua workflow riêng có quyền, không coi panel như rule editor.

## 24. Case study: Alert list rỗng khiến ca trực tưởng checkout khỏe

Một nhóm trực ca dùng dashboard `Checkout overview`. Lúc 14:10, người dùng báo lỗi thanh toán. Panel error rate hiển thị đường 5xx tăng, nhưng Alert list trống. Người trực kết luận “không có alert nên hệ thống chắc chưa nghiêm trọng”.

### 24.1. Bốn nguyên nhân được điều tra

| Khả năng | Dấu hiệu | Cách kiểm chứng |
| --- | --- | --- |
| **Filter sai scope** | Alert rule có `service_name=checkout` nhưng Alert list lọc `service=checkout` | Mở Alerting xem labels thật, so bộ lọc panel |
| **Rule chưa Firing** | Đang Pending do pending period 5 phút | Hiển thị Pending hoặc xem rule details |
| **Rule không có dữ liệu** | `rate()` mất series do scrape problem | Kiểm tra No Data/Error policy, `up`, sample age |
| **Không gắn dashboard/folder đúng** | Panel chỉ chọn alerts associated with dashboard, rule chưa liên kết | Kiểm tra association/folder/filter của bản Grafana |

Người trực mở trang Alerting và thấy `checkout_5xx_high` **Pending** với `region=ap`, trong khi panel lọc chỉ Firing và rule còn nằm ngoài folder được chọn. Bên cạnh đó, rule `checkout_scrape_health` có vấn đề query nhưng cũng không nằm trong scope list.

### 24.2. Sửa bố cục và cơ chế xác minh

1. Ghi rõ mục tiêu list: **relevant prod checkout rules**.
2. Kiểm tra labels convention, folder và dashboard association theo quy trình quản trị.
3. Đổi bộ lọc trạng thái để hiện **Pending** và những tình huống **No Data/Error** khi phiên bản hỗ trợ, hoặc thêm view health riêng.
4. Đặt list cạnh **RPS, 5xx, p95 và sample age** để panel rỗng không tự được diễn giải là khỏe.
5. Thêm đường mở **Alerting full list/rule details** nếu các dòng bị limit.
6. Test với một rule thật đang Firing/Pending trong môi trường thực hành, rồi test lại khi nó Normal/Resolved.
7. Kiểm tra notifications riêng: list hiển thị Firing không chứng minh notification đã được gửi.

**Kết luận:** Alert list rỗng có thể nghĩa là **không có instance thỏa bộ lọc**, chứ không phải “mọi hệ thống đều bình thường”. Một dashboard đáng tin phải cho người dùng biết **phạm vi bộ lọc và độ bao phủ alerting** của nó.

## 25. Bài thực hành: cấu hình và kiểm chứng Alert list có chủ đích

Làm trong **dashboard thực hành/bản sao được phép sửa**; chỉ chỉnh rule ở môi trường học tập nếu có quyền và tránh gửi thông báo tới receiver production.

### Bước 1 — Xác định đối tượng và alert coverage

Chọn service `checkout` trong `prod`. Viết ra các rule kỳ vọng: `5xx_high`, `p95_high`, `no_traffic` hoặc `scrape_health`, `DB_pool_pending`. Kiểm tra rule nào **thật sự tồn tại** trong trang Alerting; không tự giả định từ tên bài.

### Bước 2 — Phân biệt rule và instances

Chọn một rule giữ label `region`. Ghi:
- **Tên rule**, folder, rule group.
- Các **instance labels** `service`/`environment`/`region` có thật.
- State của từng instance.
- Ngưỡng và pending/evaluation interval nếu có quyền đọc.

Giải thích vì sao một rule có thể tạo **2–3 dòng/instances** theo các regions.

### Bước 3 — Tạo Alert list panel

Thêm visualization **Alert list**, đặt tiêu đề `Checkout production — relevant alerts`. Chọn phạm vi folder/dashboard/labels **được phiên bản hỗ trợ**. Ghi cụ thể bạn đã chọn cách nào, tránh đặt nhãn hứa nhiều hơn scope thực.

### Bước 4 — Chọn trạng thái

Trên một rule test hoặc instances hiện có, thử cách list hiển thị **Normal, Pending, Firing**, và tình huống **No Data/Error** nếu mô hình rule hỗ trợ. Ghi rõ trạng thái nào đã lọc/ẩn, có xem được Recovering/recent changes hay không.

### Bước 5 — Thử filter và limit

Thử service checkout, catalog, region ap/eu, và `All` nếu hỗ trợ. Đặt limit thấp trong bản thực hành để quan sát một instance có thể biến mất; sau đó chọn giá trị phù hợp và bổ sung đường mở danh sách đầy đủ.

### Bước 6 — So Alert list với trang Alerting

Mở **Alerting → Alert rules** và đối chiếu:
- Số rules/instances trong scope kỳ vọng.
- State thực của một instance cụ thể.
- Lý do một instance không có trong list: filter/state/limit/quyền/nguồn.
- Cách list cập nhật sau một lần evaluation.

Đừng chỉ nhìn nội dung panel rồi tự khẳng định nó đầy đủ.

### Bước 7 — Đối chiếu metric bằng Explore

Chạy PromQL 5xx/traffic/p95 với **cùng service, region và window** mà rule đang dùng. Ghi chênh lệch giữa dashboard time range, `rate[5m]`, rule evaluation interval và pending period. Khi numerator thiếu hoặc mẫu số 0, ghi ý nghĩa No Data, không điền 0 tùy tiện.

### Bước 8 — Đi sâu Logs/Traces

Nếu có Loki, mở logs liên quan `checkout` trong incident window, tìm timeout/HTTP errors. Nếu có Tempo, mở trace ID thật hoặc truy vấn TraceQL phù hợp. Phân biệt log lines, sampled traces với số request lỗi dùng để kích hoạt alert.

### Bước 9 — Kiểm tra notification và silences riêng

Nếu môi trường test có rule Firing nhưng không có notification, kiểm tra **silence, mute timing, routing, contact point, grouping** theo quyền. Xác nhận list vẫn phản ánh **state** theo hành vi phiên bản; không coi không nhận email là rule Normal.

### Bước 10 — Quyền và môi trường

Mở bằng tài khoản Viewer có quyền tương ứng, kiểm tra danh sách và link rule details có hoạt động không. Đừng sửa RBAC hoặc gắn token vào URL để khiến bảng xuất hiện đầy đủ.

### Bước 11 — Lưu và readback

Save dashboard theo quyền, reload, kiểm tra filter/state/sort/limit và tiêu đề. Nếu dashboard được provisioning/Git quản lý, làm thay đổi tại nguồn hoặc bản sao theo quy trình. Chụp/ghi lại **scope có thể quan sát được** để người đánh giá biết list đại diện cho tập alerts nào.

## 26. Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân có thể | Kiểm tra/sửa |
| --- | --- | --- |
| Alert list hoàn toàn trống | Không có rule/instance khớp, filter sai, quyền hạn chế | Đối chiếu trang Alerting và scope |
| Dashboard có 5xx cao nhưng list không có Firing | Rule Pending, No Data, threshold/window khác hoặc chưa có rule | Xem rule state/condition và metrics gốc |
| List chỉ có Normal | Đang bao gồm Normal hoặc không có rule vi phạm; có thể thiếu telemetry | Kiểm tra RPS/freshness và policy No Data |
| Không thấy alert của region eu | Label region bị aggregate mất hoặc filter đang ap | Xem instance labels và query group by |
| List hiện staging alert trên prod dashboard | Filter environment sai/thiếu | Đối chiếu labels/rule folder và variables |
| Service variable đổi nhưng list không đổi | Alert list filter không dùng/interpolate variable | Kiểm tra hỗ trợ phiên bản, không quảng bá list scoped nếu chưa đúng |
| Một rule xuất hiện nhiều dòng | Nhiều alert instances theo labels | Phân biệt rule count với instance count |
| Alert Firing nhưng không có email | Silence/mute/routing/delivery issue | Kiểm tra notification policies và lịch sử gửi |
| Có email nhưng không thấy alert trên list | Bộ lọc list khác notification scope, resolved/limit/quyền | Xem instance state, filter và lịch sử |
| List phản ánh trạng thái cũ | Rule evaluation chậm, UI refresh hoặc backend/query lag | Đối chiếu evaluation timestamp và refresh |
| Alert vừa Resolved nhưng metric chưa tốt | Rule window/condition khác chỉ số đang xem | Kiểm tra ngưỡng, traffic và state history |
| Alert list giới hạn 10, mất instance quan trọng | Limit/sort, nhiều instances chiếm list | Chọn scope/limit hợp lý và đường xem đầy đủ |
| No Data không xuất hiện | Chính sách No Data, state filter hoặc phiên bản | Đọc rule details/health; làm alert health riêng |
| Scrape target biến mất nhưng `up==0` không báo | Không còn series `up`, không phải sample bằng 0 | Kiểm tra absent/inventory/target discovery |
| Viewer không thấy rule mà editor thấy | Folder/RBAC/datasource permission | Kiểm tra quyền đọc bằng tài khoản Viewer |
| Sau reload mất cấu hình list | Dashboard chưa lưu, provisioning ghi đè | Kiểm tra nguồn quản lý và Save/readback |
| Alert name hoặc severity thay đổi làm list trống | Filters dựa trên labels/rules cũ | Cập nhật naming/label convention có kiểm soát |

## 27. Checklist trước khi đưa Alert list vào dashboard trực ca

- [ ] Tôi xác định **người dùng và phạm vi cảnh báo liên quan** của dashboard.
- [ ] Alert list là **visualization hiển thị trạng thái**, không phải rule evaluator hoặc notification system.
- [ ] Tôi hiểu **một rule có thể tạo nhiều instances** theo labels.
- [ ] Các labels `environment`, `service`, `region`, `team`, `severity` được xác minh là **có thật**.
- [ ] Tôi đã kiểm tra **folder, dashboard association và label filters** theo tính năng phiên bản.
- [ ] Nếu dashboard có variables, tôi đã xác nhận Alert list **có/không tự dùng chúng**.
- [ ] Panel title phản ánh đúng **scope và trạng thái đã lọc**, không hứa “All” khi list có limit.
- [ ] Tôi biết list đang dùng **Current hay Recent**, và biết giới hạn lịch sử của chế độ đó.
- [ ] Các trạng thái **Pending/Firing/Recovering/No Data/Error** quan trọng không bị giấu vô tình.
- [ ] Tôi không dùng một list trống để kết luận service khỏe.
- [ ] Tôi không coi **Normal** là bằng chứng chắc chắn có traffic và telemetry hợp lệ.
- [ ] Tôi biết **refresh dashboard, evaluation interval và pending period** là ba thiết lập khác nhau.
- [ ] Tôi đã kiểm tra **sort, limit và các instances bị loại**.
- [ ] Alert list đặt gần **metrics RPS, 5xx, p95 và sample age** để có thể đối chiếu.
- [ ] Tôi phân biệt **alert state**, **silence/mute**, **notification** và **annotation**.
- [ ] Có đường điều tra **Prometheus/Explore, Loki, Tempo hoặc runbook** khi cần.
- [ ] Truy cập theo **folder RBAC, datasource permissions, tenant isolation** được kiểm tra.
- [ ] Dashboard/provisioned source được lưu và **readback** sau thay đổi.
- [ ] Tôi đã thử bằng ít nhất một alert instance **Pending hoặc Firing** trong môi trường được phép.

## 28. Bài tập tự đánh giá và đáp án định hướng

**Câu hỏi 1 — định nghĩa:** Alert list khác Alerting rule editor và notification history ở đâu? Vì sao tăng auto-refresh của Alert list không làm rule chuyển sang Firing sớm hơn?

**Câu hỏi 2 — rule và instance:** Một rule `checkout_5xx_high` trả kết quả cho ba regions: ap Firing, eu Normal, us Pending. Nếu Alert list chỉ lọc Firing, có thể thấy bao nhiêu dòng? Điều đó nói được gì về sự hiện diện của us?

**Câu hỏi 3 — filtering:** Dashboard đặt `environment=prod, service=checkout` nhưng Alert list hiển thị alert staging của catalog. Bạn sẽ kiểm tra những thuộc tính và filters nào trước khi chỉnh rules?

**Câu hỏi 4 — No Data:** Một rule error rate không có series 5xx, total rate vẫn có series. Có thể tự khẳng định error rate = 0% không? Còn nếu không có total-rate series thì sao?

**Câu hỏi 5 — notifications:** Alert list hiển thị Firing nhưng on-call không nhận notification. Nêu ít nhất bốn nơi cần kiểm tra mà không đổi threshold rule tùy tiện.

**Câu hỏi 6 — current versus recent:** Incident hôm qua đã Resolved. Vì sao đổi time picker của dashboard sang hôm qua chưa chắc khiến Alert list Current hiển thị lại trạng thái Firing lịch sử?

**Câu hỏi 7 — Alert list rỗng:** Nêu ít nhất năm nguyên nhân khiến danh sách trống dù hệ thống đang lỗi, và cách thiết kế dashboard hạn chế kết luận sai.

**Câu hỏi 8 — liên kết tín hiệu:** Một rule p95 latency Firing ở prod/ap. Vì sao không nên lấy một trace Tempo chậm để suy toàn bộ request traffic? Bạn sẽ đối chiếu những chỉ số và timestamps nào?

### 28.1. Đáp án định hướng

1. **Alert list** hiển thị trạng thái có thể truy vấn qua hệ thống alerting theo scope; **rule editor** định nghĩa/evaluate điều kiện; **notification history** phản ánh thông điệp/routing. Refresh UI không thay đổi lịch đánh giá hoặc pending period.
2. Có thể chỉ thấy **một instance ap** nếu filter Firing và việc hiển thị theo instance được hỗ trợ; **us vẫn có thể Pending** dù không xuất hiện. Không nên suy “không có cảnh báo ở us”.
3. Kiểm tra rule/instance labels `environment, service`, folder, dashboard association, state filters và dashboard variable interpolation có thực sự áp lên Alert list không.
4. Không; cần biết instrumentation có bảo đảm thiếu series 5xx nghĩa 0 lỗi hay không. Khi tổng requests không có series, càng không thể nói denominator 0; phải kiểm tra scrape/ingest và No Data.
5. Kiểm tra **silences**, **mute timings**, **notification policy match/routing**, **contact points**, **grouping/timing**, delivery/receiver integration và quyền xem cấu hình.
6. Current biểu diễn **trạng thái gần nhất**, không phải trạng thái ở mọi thời điểm lịch sử; cần rule state history/nguồn lịch sử phù hợp.
7. Không có rule; filter sai folder/labels/associated dashboard; chỉ xem Firing trong khi Pending; No Data/Error policy khác; rule paused; limit/sort; quyền; datasource hoặc UI cập nhật trễ. Đặt RPS/5xx/p95/freshness cạnh list và link tới Alerting đầy đủ.
8. Trace có thể bị **sampling** và chỉ phản ánh một request/span; phải so **histogram/p95, error rate, RPS**, labels service/region, thời gian biến động, logs và ingest lag trước khi kết luận.

**Ghi nhớ:** **Alert list giúp người trực ca nhìn thấy *những cảnh báo liên quan đang ở trạng thái gì*, ngay bên cạnh metrics dùng để đánh giá mức ảnh hưởng**. Giá trị của nó phụ thuộc **rule coverage, labels/filter đúng, trạng thái không bị giấu, độ mới đánh giá và đường điều tra tiếp theo**. Không xem một danh sách trống hoặc toàn Normal là bằng chứng tự động rằng hệ thống khỏe; hãy đối chiếu Prometheus, Loki, Tempo, Alerting và chất lượng telemetry trước khi ra quyết định.

