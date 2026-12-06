# for và keep_firing_for trong việc kiểm soát cảnh báo chập chờn

Một pod bị chậm trong 40 giây rồi hồi phục, sau đó lại chậm 20 giây. Nếu một cảnh báo Prometheus lập tức chuyển **Firing** rồi **Resolved** theo mọi biến động, người trực vận hành có thể nhận một chuỗi thông báo khó xử lý. Ngược lại, nếu cố định điều kiện phải tồn tại quá lâu, một sự cố nghiêm trọng có thể không được phát hiện đúng lúc. Hai thuộc tính <code>for</code> và <code>keep_firing_for</code> giải quyết **hai phía khác nhau** của vấn đề này: **đợi trước khi báo động** và **đợi trước khi kết luận đã hồi phục**.

Trong chương **Quy tắc cảnh báo** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này giải thích vòng đời alert từ PromQL, rule evaluation và trạng thái Pending/Firing đến Alertmanager, Grafana và runbook. Các ví dụ dùng service API, metrics scrape, Counter/rate, histogram, recording rules, nhãn và TSDB để bạn xác định chính xác khi nào cảnh báo mở, giữ, đóng và vì sao một đường đồ thị “đã xanh” chưa chắc alert đã Resolved.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác <code>for</code> và <code>keep_firing_for</code>, thời điểm bắt đầu tính và đối tượng áp dụng.
2. Phân biệt trạng thái **Inactive**, **Pending**, **Firing**, và giai đoạn **Firing được giữ** khi điều kiện vừa hết.
3. Tính tay timeline theo <code>evaluation_interval</code>, gồm tình huống điều kiện gián đoạn, tái xuất hiện và quá hạn giữ.
4. Biết rằng <code>for</code> không phải window của <code>rate()</code>, <code>keep_firing_for</code> không phải Alertmanager <code>repeat_interval</code>.
5. Thiết kế nhãn alert ổn định để tránh tạo alert mới chỉ vì instance/route/value thay đổi.
6. Nhận biết các trường hợp false resolution do mất scrape, staleness, vắng dữ liệu hoặc Counter cần đủ samples.
7. Viết và kiểm thử alerting rule với PromQL, <code>for</code>, <code>keep_firing_for</code>, labels và annotations.
8. Xem trạng thái bằng Prometheus UI/API, <code>ALERTS</code> và phát hiện lỗi khi rule không đánh giá đúng lịch.
9. Chọn các khoảng thời gian phù hợp mức độ sự cố, tránh alert fatigue nhưng không che mất lỗi thật.
10. Phân biệt trách nhiệm Prometheus với chính sách grouping, deduplication, inhibition, silence và notification của Alertmanager.

## 2. Định nghĩa ngắn gọn và cấu hình đầu tiên

Ví dụ rule YAML hợp lệ:

~~~yaml
groups:
  - name: api-latency
    interval: 1m
    rules:
      - alert: ApiMeanLatencyHigh
        expr: |
          service:http_request_duration_seconds:mean5m{
            service="checkout", environment="prod"
          } > 0.5
        for: 5m
        keep_firing_for: 3m
        labels:
          severity: warning
          owner_team: checkout
        annotations:
          summary: "Mean latency cao ở {{ $labels.service }}"
          description: "Kiểm tra dịch vụ checkout, dữ liệu nguồn và biến động gần đây."
~~~

Ở đây <code>service:http_request_duration_seconds:mean5m</code> **là recording metric giả định** đã được tạo sẵn để trả mean latency 5 phút theo giây; tên này **không tự tồn tại** trong Prometheus. Nếu chưa có recorded metric, thay bằng PromQL trực tiếp tính mean duration đúng cách như ở mục 13.

- <code>expr</code>: mỗi lần đánh giá, Prometheus nhận các **vector elements có mặt** sau khi áp điều kiện. Mỗi tập nhãn kết quả tương ứng một alert instance.
- <code>for: 5m</code>: một instance phải **còn xuất hiện đúng điều kiện qua những lần đánh giá** trong khoảng 5 phút trước khi thành Firing. Trong lúc chờ, nó ở **Pending**.
- <code>keep_firing_for: 3m</code>: **sau khi đã Firing**, nếu điều kiện không còn đúng, Prometheus **tiếp tục giữ trạng thái Firing** thêm một khoảng theo quy định. Prometheus hiện hành bắt đầu tính khoảng giữ ở **lần evaluation đầu tiên không còn thấy element ấy**; vì vậy mốc Resolved được lượng tử hóa theo lịch đánh giá, không nên cộng trừ thẳng từ raw sample cuối cùng.
- Nếu bỏ <code>for</code>, alert Firing từ **lần đánh giá đầu tiên thỏa điều kiện**.
- Nếu bỏ <code>keep_firing_for</code>, alert Firing sẽ kết thúc từ **lần đánh giá đầu tiên điều kiện không còn đúng**.

**Không được đảo vai trò:** <code>keep_firing_for</code> **không giúp alert đang Pending vượt qua yêu cầu <code>for</code>**. Nó chỉ áp dụng sau khi instance đã bước vào Firing.

Tài liệu chính thức: [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

## 3. Mô hình trạng thái của một alert instance

~~~mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: expr trả element / for > 0
    Inactive --> Firing: expr trả element / for = 0
    Pending --> Firing: element tồn tại đủ for
    Pending --> Inactive: element biến mất trước khi đủ for
    Firing --> Firing: expr vẫn đúng
    Firing --> Hold: expr không đúng / keep_firing_for > 0
    Firing --> Inactive: expr không đúng / keep_firing_for = 0
    Hold --> Firing: expr đúng lại trước hạn
    Hold --> Inactive: đã hết keep_firing_for và expr vẫn không đúng
    Hold --> Hold: expr vẫn không đúng, chưa hết hạn
~~~

**Lưu ý:** <code>Hold</code> trong sơ đồ là **tên minh họa để phân tích**. Prometheus **không có một giá trị <code>alertstate="hold"</code> riêng**; alert đang được giữ vẫn được nhìn thấy là <code>Firing</code>. Trạng thái hữu ích trên giao diện/series trạng thái thường là **Pending** và **Firing**; khi không hoạt động, instance không còn nằm trong tập alert active.

| Trạng thái | Điều kiện PromQL hiện tại | Tình trạng <code>for</code> | Trạng thái Prometheus có thể thấy |
|---|---|---|---|
| Inactive | Không có element phù hợp | Chưa/đã xóa tiến trình chờ | Không xuất hiện trong active alerts |
| Pending | Có element đúng | Chưa đủ thời gian | <code>pending</code> |
| Firing | Có element đúng | Đã đủ thời gian hoặc <code>for: 0s</code> | <code>firing</code> |
| Firing được giữ | Tạm không có element đúng | Trước đó đã Firing, còn trong hạn <code>keep_firing_for</code> | **Vẫn <code>firing</code>** |
| Resolved / không hoạt động | Điều kiện hết và đã qua thời gian giữ | Không còn active | Alertmanager có thể nhận sự kiện kết thúc |

“Resolved” ở Alertmanager hoặc Grafana là cách biểu diễn sự kết thúc một alert; nó **không** có nghĩa mọi raw samples đã bình thường hoặc được xác nhận hồi phục theo một health check độc lập.

## 4. Timeline thứ nhất: <code>for</code> chặn rung lúc bắt đầu

Giả định:

~~~yaml
global:
  evaluation_interval: 1m
~~~

Một alert:

~~~yaml
- alert: ApiLatencyTooHigh
  expr: service_latency_seconds{service="checkout"} > 0.5
  for: 3m
  labels:
    severity: warning
~~~

Metric <code>service_latency_seconds</code> là một Gauge minh họa. Một instance có nhãn <code>service="checkout"</code> được đánh giá **mỗi phút** và điều kiện vẫn đúng từ 12:00 đến 12:03:

| Thời điểm evaluate | Kết quả điều kiện | Thời gian từ lúc bắt đầu Pending | Trạng thái sau đánh giá |
|---|---|---|---|
| 11:59 | Sai | — | Inactive |
| 12:00 | Đúng, lần đầu | 0m | Pending |
| 12:01 | Đúng | 1m | Pending |
| 12:02 | Đúng | 2m | Pending |
| 12:03 | Đúng | 3m | **Firing** |
| 12:04 | Đúng | 4m | Firing |
| 12:05 | Sai | — | Inactive (không có thời gian giữ) |

Không phải “Prometheus đợi đúng 3 phút rồi tự gửi thông báo ở 12:03 theo đồng hồ độc lập”. **Trạng thái chỉ được cập nhật khi group đánh giá.** 12:03 là thời điểm Firing ở ví dụ vì đó là chu kỳ đầu tiên đạt ít nhất 3 phút tính từ 12:00; thời điểm thông báo thực tế còn phụ thuộc việc chuyển alert và cấu hình Alertmanager.

### Gián đoạn khi vẫn Pending

Giữ <code>for: 3m</code>, nhưng điều kiện sai ở 12:02:

| Thời điểm | Điều kiện | Trạng thái |
|---|---|---|
| 12:00 | Đúng | Pending, bắt đầu chu kỳ A |
| 12:01 | Đúng | Pending |
| 12:02 | **Sai** | **Inactive; hủy chu kỳ A** |
| 12:03 | Đúng | Pending, bắt đầu **chu kỳ B** |
| 12:04 | Đúng | Pending |
| 12:05 | Đúng | Pending |
| 12:06 | Đúng | **Firing** nếu liên tục qua các mốc |

**Một lần sai trước khi Firing làm mất tiến trình chờ của instance ấy.** <code>keep_firing_for</code> không cứu giai đoạn Pending; nếu muốn giải quyết scrape gaps ở giai đoạn này, cần cải thiện input và xác định tính liên tục phù hợp, thay vì chỉ kéo dài thời gian giữ.

## 5. Timeline thứ hai: <code>keep_firing_for</code> chặn rung lúc kết thúc

Giả sử alert **đã Firing** ở 12:03, từ rule:

~~~yaml
for: 3m
keep_firing_for: 2m
~~~

Tại 12:03 điều kiện còn đúng; **12:04** là lần đánh giá đầu tiên xác nhận điều kiện không còn đúng, nên engine bắt đầu tính khoảng giữ từ 12:04:

| Thời điểm | Điều kiện | Thời gian từ lần đầu không còn đúng | Trạng thái |
|---|---|---|---|
| 12:03 | Đúng | Chưa bắt đầu giữ | Firing |
| 12:04 | **Sai, lần đầu** | **0m** (bắt đầu giữ) | **Firing được giữ** |
| 12:05 | **Sai** | 1m | **Firing được giữ** |
| 12:06 | **Sai** | 2m | **Inactive/Resolved** khi hết hạn |

Một trường hợp khác: điều kiện đúng lại **trước khi hết thời gian giữ**:

| Thời điểm | Điều kiện | Trạng thái |
|---|---|---|
| 12:03 | Đúng | Firing |
| 12:04 | Sai | Firing được giữ; bắt đầu đếm từ 12:04 |
| 12:05 | **Đúng** | **Tiếp tục Firing**, xóa đồng hồ giữ cũ |
| 12:06 | Sai | Firing được giữ; bắt đầu đồng hồ giữ mới |
| 12:07 | Sai | Vẫn Firing được giữ |
| 12:08 | Sai | Inactive/Resolved nếu chưa có lần đúng mới |

Nếu điều kiện trở lại trong giai đoạn giữ, **không bắt đầu lại <code>for: 3m</code> từ đầu** cho cùng alert instance: nó vẫn ở trạng thái Firing. Điều này giảm chuỗi *Firing → Resolved → Pending → Firing* khi tín hiệu chỉ tụt ngưỡng chốc lát.

**Mốc thời gian thực tế được làm tròn theo lịch đánh giá**, vì Prometheus chỉ xác nhận trạng thái ở những evaluation timestamps. Với bản engine Prometheus được tham chiếu, đồng hồ giữ bắt đầu ở **lần đầu condition không còn match**; có thể trễ một tick so với diễn giải đời thường “tính từ lần cuối đúng”. Nếu một chu kỳ bị bỏ lỡ, không suy ra một thời điểm chuyển trạng thái chính xác theo giây chỉ từ công thức. Hãy dùng <code>promtool test rules</code> phù hợp phiên bản deploy để chốt hành vi của các mốc biên.

## 6. Timeline thứ ba: phối hợp cả hai, một bài tính tay

Một rule duy nhất:

~~~yaml
- alert: DemoFlappingSignal
  expr: demo_fault{service="checkout",environment="lab"} == 1
  for: 3m
  keep_firing_for: 2m
  labels:
    severity: warning
~~~

Giả sử group đánh giá mỗi phút, metric Gauge <code>demo_fault</code> có một series **cùng bộ nhãn** xuyên suốt:

| Phút | <code>demo_fault</code> | Expr có element? | Trạng thái và giải thích |
|---|---:|---|---|
| 0 | 1 | Có | Pending, bắt đầu lúc 0m |
| 1 | 1 | Có | Pending |
| 2 | 1 | Có | Pending |
| 3 | 1 | Có | **Firing** (đủ 3m) |
| 4 | 1 | Có | Firing |
| 5 | 1 | Có | Firing, lần cuối điều kiện đúng ở 5m |
| 6 | 0 | Không | **Firing được giữ**, bắt đầu đồng hồ giữ tại 6m |
| 7 | 0 | Không | **Firing được giữ**, đã 1m |
| 8 | 0 | Không | **Resolved**, đã 2m tính từ 6m |
| 9 | 1 | Có | Pending **mới** |
| 10 | 1 | Có | Pending |
| 11 | 1 | Có | Pending |
| 12 | 1 | Có | **Firing lần nữa** |
| 13 | 0 | Không | Firing được giữ, đồng hồ mới từ 13m |
| 14 | 0 | Không | Firing được giữ, đã 1m |
| 15 | 0 | Không | Resolved, đã 2m |

Mỗi chuyển trạng thái trong bảng là **sau lần đánh giá** ở phút tương ứng. Dữ liệu này phù hợp để chuyển thành unit test <code>promtool test rules</code> ở mục 27.

### Nếu không đặt <code>for</code> hoặc <code>keep_firing_for</code>?

| Rule | Đầu sự cố | Cuối sự cố |
|---|---|---|
| Không có hai trường | Firing từ lần đầu condition đúng | Resolved ở lần đầu condition không đúng |
| Chỉ <code>for: 3m</code> | Có Pending 3 phút | Kết thúc ngay lần condition sai |
| Chỉ <code>keep_firing_for: 2m</code> | Firing ngay khi đúng | Tiếp tục Firing tới hạn giữ |
| Cả hai | Pending đủ 3 phút rồi Firing | Giữ Firing qua các lần đánh giá sai; thời gian giữ đo từ lần đánh giá đầu tiên phát hiện điều kiện hết |

Hai cơ chế **không phải lựa chọn loại trừ**; chúng xử lý hai dạng nhiễu khác nhau của cùng signal.

## 7. Cảnh báo chập chờn (*flapping*) là gì?

Một alert bị flapping khi trạng thái giữa Firing và Resolved thay đổi nhiều lần trong thời gian ngắn, do:

- Dữ liệu thực dao động quanh một ngưỡng: CPU 79%, 81%, 78%, 83% với threshold 80%.
- Service tự hồi phục vài chục giây rồi lại lỗi.
- Scrape timeout làm series xuất hiện/vắng mặt bất thường.
- Một pod bị xóa/tạo, nhãn instance thay đổi.
- Một Counter mới chưa đủ samples để tính <code>rate()</code>; sau vài lần scrape mới có dữ liệu.
- Query dựa trên nhóm lưu lượng nhỏ, chỉ một vài HTTP errors khiến tỷ lệ nhảy từ 0% lên 100%.
- Recording rule evaluation quá chậm, bị bỏ chu kỳ hoặc kết quả mới chưa có mặt.
- Thay đổi nhãn alert trong <code>labels</code> khiến Prometheus xem như một **alert instance khác**.

Chỉ một phần các nguyên nhân trên là **nhiễu cần khử bằng thời gian**. Nếu nguyên nhân là mất scrape hoặc metadata sai, kéo dài <code>keep_firing_for</code> có thể **che hỏng hệ thống quan sát**. Cần biết vì sao điều kiện trở nên không đúng trước khi tăng thời gian chờ.

## 8. <code>for</code> hoạt động trên **kết quả biểu thức**, không trên từng raw sample

Ví dụ:

~~~yaml
- alert: CheckoutHighErrorRatio
  expr: |
    (
      sum by (service, environment) (
        rate(http_requests_total{code=~"5..",environment="prod"}[5m])
      )
      /
      sum by (service, environment) (
        rate(http_requests_total{environment="prod"}[5m])
      )
    ) > 0.05
  for: 10m
~~~

Giả sử biểu thức <code>rate(...[5m])</code> được đánh giá mỗi phút. Tại mỗi phút, engine tính tỷ lệ 5xx trong **cửa sổ 5 phút trượt**, rồi so với 5%. <code>for: 10m</code> yêu cầu **các kết quả biểu thức** tiếp tục thỏa điều kiện ở những lần đánh giá trong 10 phút. Nó **không** đòi 5xx xảy ra liên tục từng giây, cũng không tính tổng requests của 10 phút từ raw data.

### Ba thời lượng cần đọc đúng

~~~text
scrape_interval = 15s     → thu raw HTTP Counter samples mỗi 15s
rate(...[5m])             → mỗi lần query nhìn lại 5 phút Counter
evaluation_interval = 1m  → kiểm tra điều kiện mỗi 1 phút
for: 10m                  → duy trì tình trạng active đủ 10 phút
~~~

Nếu ngưỡng được vượt tại một thời điểm giữa hai lần evaluation, Prometheus chỉ nhận biết **khi tới lần đánh giá kế tiếp**. Tần suất scrape, số observations, cửa sổ rate và rule interval cùng ảnh hưởng độ trễ phát hiện.

## 9. <code>keep_firing_for</code> không thay thế logic hồi phục thực sự

Ví dụ CPU sử dụng gần 80%:

~~~yaml
- alert: WorkerCpuSaturation
  expr: worker_cpu_usage_ratio{environment="prod"} > 0.8
  for: 5m
  keep_firing_for: 3m
~~~

Khi CPU hạ còn 79%, alert có thể vẫn Firing thêm tối đa 3 phút. Đây **không** phải một phép đo “CPU thực tế vẫn >80%”, mà là **trạng thái điều hành được giữ lại để tránh thay đổi cảnh báo quá nhanh**.

Những phương án khác, có thể bổ sung:

1. Dùng cửa sổ đo thích hợp, ví dụ <code>avg_over_time(worker_cpu_usage_ratio[5m])</code> nếu metric là Gauge và mục tiêu thực sự là CPU trung bình.
2. Thiết kế hai ngưỡng mở/đóng (*hysteresis*) bằng một cơ chế có trạng thái được kiểm chứng, thay vì nghĩ <code>for</code> tự tạo một ngưỡng hồi phục khác.
3. Dùng <code>keep_firing_for</code> ngắn khi tỷ lệ vừa vượt ngưỡng rồi hạ chỉ trong một vài lần evaluate.
4. Dùng Alertmanager grouping/inhibition để giảm thông báo trùng, **không thay đổi điều kiện nguồn**.
5. Dùng sự kiện deploy/restart và metrics scrape để hiểu vì sao đồ thị chập chờn.

Không có giá trị <code>for</code> và <code>keep_firing_for</code> tối ưu cho mọi hệ thống. Chúng phải phù hợp SLO, chi phí bỏ sót sự cố và thời gian phản hồi của đội vận hành.

## 10. Vắng dữ liệu: False không giống 0

Một nhầm lẫn lớn trong PromQL:

~~~promql
# Đúng: chỉ trả target có up bằng 0 (khi series tồn tại).
up{job="api"} == 0

# Cảnh báo lỗi: bool trả 0/1 cho CẢ target up=1 và up=0.
# Đặt cả biểu thức này làm alert sẽ khiến các phần tử 0 vẫn ACTIVE.
up{job="api"} == bool 0
~~~

Trong alerting rule, Prometheus xem **bất kỳ phần tử nào còn hiện diện trong output vector** là một alert instance đang active, **kể cả giá trị sample bằng 0**. Vì vậy <code>expr: up == bool 0</code> là bẫy: nó giữ cả target UP dưới dạng giá trị 0 và có thể làm alert Pending/Firing không đúng. Dùng phép so sánh không có <code>bool</code> nếu mục tiêu là **lọc** những phần tử vi phạm.

### Khi target biến mất khỏi discovery

~~~promql
up{job="api"} == 0
~~~

chỉ phát hiện **target còn series <code>up</code> và lần scrape thất bại**. Nếu target bị xóa khỏi service discovery và series <code>up</code> trở nên stale/vắng mặt, query có thể **không trả phần tử cho target ấy**. Alert có thể ngừng đúng điều kiện dù chưa hề có bằng chứng instance phục hồi.

<code>keep_firing_for</code> có thể giữ alert Firing thêm một khoảng ngắn trong lúc mất samples, nhưng **không bảo đảm tự phát hiện target mất hẳn**. Hãy giám sát inventory/expected replicas, hoạt động service discovery, và job/target absence riêng.

~~~promql
# Khi toàn job api không còn series up ở thời điểm đánh giá.
absent(up{job="api"})

# Nếu muốn chỉ báo job vắng xuyên suốt 10 phút:
absent_over_time(up{job="api"}[10m])
~~~

Hai biểu thức trên **không chứng minh từng pod lẻ mất đi** khi vẫn còn các pod khác; cần đối chiếu expected target count/metadata. <code>absent_over_time</code> cũng là một phép tính độc lập: <code>for</code> bên ngoài sẽ **đợi thêm**, không tự bù vào cửa sổ 10 phút.

## 11. Tập nhãn định danh alert, và vì sao đổi nhãn làm mất thời gian chờ

Prometheus theo dõi alert instance theo **tên alert và bộ nhãn của output sau khi áp dụng các nhãn rule**. Hai phần tử có cùng giá trị số nhưng khác một nhãn có thể được xem là **hai instance độc lập**, mỗi instance có đồng hồ <code>for</code> riêng.

Ví dụ:

~~~text
{alertname="CheckoutHighErrors",service="checkout",environment="prod",instance="pod-a"}
{alertname="CheckoutHighErrors",service="checkout",environment="prod",instance="pod-b"}
~~~

Nếu expression để nguyên <code>instance</code>, Prometheus quản lý **hai** alerts. Pod-a hết lỗi trong lúc pod-b lỗi thì alert A có thể Resolved còn B mới Pending; một dashboard chỉ nhìn alert name có thể tưởng đây là chập chờn của **một** cảnh báo.

Muốn alert cấp service:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{job="api",code=~"5.."}[5m])
)
~~~

giúp loại nhãn instance trước khi đánh giá điều kiện, giữ tập nhãn alert ổn định ở cấp service/environment. Nhưng khi điều tra pod cụ thể, vẫn cần raw metrics hoặc dashboard drill-down vì nhãn đã bỏ không khôi phục được.

### Không đặt giá trị đang thay đổi vào <code>labels</code>

~~~yaml
# KHÔNG NÊN: mỗi lần số đo thay đổi có thể làm labels khác,
# tạo alert identity mới và khởi động lại for.
- alert: CheckoutHighErrors
  expr: checkout_error_ratio > 0.05
  for: 10m
  labels:
    severity: warning
    current_value: "{{ $value }}"
~~~

Đặt số đo động trong <code>annotations</code> để trình bày:

~~~yaml
- alert: CheckoutHighErrors
  expr: checkout_error_ratio > 0.05
  for: 10m
  keep_firing_for: 3m
  labels:
    severity: warning
  annotations:
    summary: "Error ratio tăng ở {{ $labels.service }}"
    observed_ratio: "{{ $value }}"
~~~

**Annotations là thông tin hiển thị; không dùng như khóa định danh alert.** Tránh đưa pod UID, restart timestamp, route raw path có ID hoặc <code>request_id</code> vào labels ở rule cấp service.

## 12. Vấn đề đồng hồ: hai trường có thể làm thông báo chậm hơn

Một sự cố bắt đầu ngay sau lần đánh giá lúc 12:00, nhưng group <code>interval: 1m</code> chỉ thấy điều kiện đúng vào 12:01. Với <code>for: 5m</code>, lúc 12:01 là Pending, và nếu mọi lần đánh giá sau đều thấy đúng thì đến **12:06** mới Firing. Tức là **thời gian chờ thực tế từ lúc lỗi bắt đầu có thể lớn hơn 5 phút** vì alignment/độ trễ của input.

Thời điểm người trực nhận notification còn bị ảnh hưởng bởi:

~~~text
Sự cố xảy ra
   ↓ thời gian cho scrape/metric xuất hiện
PromQL expr bắt đầu có element đúng
   ↓ cho tới lần rule evaluation tiếp theo
Pending (nếu for > 0)
   ↓ đủ for qua các lần đánh giá
Firing trong Prometheus
   ↓ gửi/đồng bộ trạng thái tới Alertmanager
Alertmanager grouping, group_wait, routing, inhibition, silence...
   ↓
Email / PagerDuty / Webhook / kênh cảnh báo
~~~

Không cộng <code>for</code> và <code>group_wait</code> rồi hứa thời gian thông báo chính xác đến từng giây. Độ trễ scrape, rule evaluation, mạng và lịch grouping thực tế có thể thay đổi.

## 13. Ví dụ sản xuất: HTTP 5xx ratio, traffic guard và cảnh báo Firing ổn định

Giả sử ứng dụng phát Counter <code>http_requests_total</code> có nhãn <code>service</code>, <code>environment</code>, <code>instance</code>, <code>code</code>. Muốn cảnh báo service khi tỷ lệ 5xx **trên 5%** với hơn **200 observations tăng trong 5 phút**, liên tục 10 phút và giữ Firing thêm 3 phút khi tín hiệu tạm hết:

~~~yaml
groups:
  - name: api-reliability
    interval: 30s
    rules:
      - alert: ApiHigh5xxRatio
        expr: |
          (
            (
              sum by (service, environment) (
                rate(http_requests_total{
                  job="api",environment="prod",code=~"5.."
                }[5m])
              )
              /
              sum by (service, environment) (
                rate(http_requests_total{
                  job="api",environment="prod"
                }[5m])
              )
            ) > 0.05
          )
          and on (service, environment)
          (
            sum by (service, environment) (
              increase(http_requests_total{
                job="api",environment="prod"
              }[5m])
            ) > 200
          )
        for: 10m
        keep_firing_for: 3m
        labels:
          severity: warning
        annotations:
          summary: "HTTP 5xx tăng ở {{ $labels.service }} / {{ $labels.environment }}"
          description: "Xác minh traffic, upstream, rollout và scrape health."
~~~

### Vì sao viết như vậy?

- <code>rate(...[5m])</code> tính tốc độ trên **từng Counter** trước khi tổng hợp, xử lý reset khi pod restart.
- Tử số 5xx là tập con của denominator mọi HTTP requests cùng job/environment.
- <code>sum by(service,environment)</code> áp ở **cả hai vế** nên binary vector matching nhất quán, tránh mất hoặc tạo sai nhóm.
- <code>increase(total[5m]) > 200</code> lọc nhóm traffic ít, nơi chỉ một vài lỗi có thể làm tỷ lệ biến động mạnh.
- <code>for: 10m</code> giúp hạn chế cảnh báo từ tỷ lệ 5xx chỉ tăng trong một vài lần đánh giá.
- <code>keep_firing_for: 3m</code> hạn chế một khoảng hồi phục ngắn lập tức đóng incident.

**Ngưỡng 5%, 200 observations, 10m, 3m đều là ví dụ**, không phải SLO toàn ngành. Nếu hệ thống có khách hàng khẩn cấp hoặc error-budget lớn/nhỏ khác, chọn threshold/cửa sổ theo chính sách riêng.

### Bẫy của traffic guard

Khi tổng requests mới trong cửa sổ tụt dưới 200, **toàn bộ expr có thể không còn element đúng**. Nếu alert đã Firing, nó sẽ bước vào giai đoạn giữ dù lỗi thực sự chưa được xử lý. Vì vậy cần alert riêng về **traffic collapse / data absence** nếu lưu lượng bất thường thấp cũng là dấu hiệu hỏng. Không coi low traffic luôn là bằng chứng khỏe mạnh.

## 14. Latency alert: lựa chọn từ mean, histogram và recording rule

Nếu ghi sẵn mean latency (giây/operation) theo service:

~~~promql
service:http_request_duration_seconds:mean5m{environment="prod"} > 0.4
~~~

thì một rule có thể:

~~~yaml
- alert: ApiMeanLatencyHigh
  expr: |
    service:http_request_duration_seconds:mean5m{
      environment="prod"
    } > 0.4
  for: 5m
  keep_firing_for: 2m
  labels:
    severity: warning
  annotations:
    summary: "Mean latency cao ở {{ $labels.service }}"
~~~

Với metric raw classic histogram (duration không âm), mean latency đúng trọng số có thể tính trực tiếp:

~~~promql
(
  sum by (service, environment) (
    rate(http_request_duration_seconds_sum[5m])
  )
  /
  sum by (service, environment) (
    rate(http_request_duration_seconds_count[5m])
  )
) > 0.4
~~~

Đừng lấy <code>avg by(service)</code> của mean từng pod làm mean toàn service nếu traffic mỗi pod khác nhau. Đừng dùng <code>for: 5m</code> như thay thế cho mức traffic tối thiểu: một service chỉ có một request chậm trong năm phút có thể khiến mean biến động và giữ một cảnh báo không có cơ sở thống kê tốt.

### p95 với classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.8
~~~

Nhãn <code>le</code> **phải** được giữ khi tổng hợp classic buckets. <code>histogram_quantile</code> ước lượng p95 của các observations dựa trên buckets; <code>for</code> chỉ điều khiển **trạng thái alert**, không làm ước lượng phân vị chính xác hơn. Nếu source là native histogram, PromQL cần sum/rate histogram samples theo service mà **không dùng <code>le</code>**.

## 15. Chọn <code>for</code> theo tín hiệu và mức nghiêm trọng

Gợi ý ra quyết định, không phải giá trị mặc định bắt buộc:

| Tình huống | Cách nghĩ về <code>for</code> | Rủi ro nếu đặt quá dài |
|---|---|---|
| Instance scrape down | Có thể chọn 1–5 phút để bỏ qua restart chớp nhoáng | Chậm phát hiện hạ tầng thực sự mất kết nối |
| Toàn service không còn endpoint hoạt động | Có thể chọn rất ngắn, hoặc Firing ngay tùy yêu cầu | Che outage ảnh hưởng người dùng |
| CPU/Gauge dao động quanh threshold | Dùng thời lượng đủ phân biệt spike ngắn với saturation | Miss sự cố ngắn nhưng phá latency |
| HTTP error ratio trên traffic lớn | Thường cần điều kiện duy trì, có thể kết hợp multi-window burn rate | Đốt error budget trước khi báo |
| HTTP error ratio trên traffic nhỏ | Đặt traffic guard/window hợp lý rồi mới tính <code>for</code> | Không báo ở nhóm ít traffic dù lỗi quan trọng |
| Disk gần đầy và tốc độ tăng nhanh | Có thể cần cảnh báo dự báo theo <code>predict_linear</code> với <code>for</code> ngắn | Hết dung lượng trước khi Firing |
| Security/safety-critical event | Cần chính sách riêng, có thể không trì hoãn | Sự kiện nghiêm trọng bị phát hiện trễ |

**Nguyên tắc:** <code>for</code> nên phản ánh “sự cố này cần kéo dài bao lâu mới đáng mở incident?”, không phải “người trực muốn nhận ít email hơn”. Nếu alert có tác động nghiêm trọng ngay tức thì, trì hoãn chỉ để giảm noise có thể không phù hợp.

## 16. Chọn <code>keep_firing_for</code> theo điều kiện hồi phục

<code>keep_firing_for</code> thích hợp khi:

- Metric tạm vắng 1–2 lần scrape nhưng hệ thống chưa có đủ bằng chứng hồi phục.
- Tỷ lệ lỗi hạ dưới threshold đúng một chu kỳ rồi trở lại.
- Nhóm pod được thay bằng replica mới làm nguồn dữ liệu tạm đứt.
- Cần tránh incident chập chờn mở/đóng trong khoảng ngắn mà không làm trễ lần Firing đầu tiên.

Không nên lạm dụng nếu:

- Alert là tín hiệu rất nghiêm trọng cần kết thúc ngay khi đã có xác nhận hồi phục độc lập.
- Thời gian giữ lớn hơn nhiều thời gian nhận biết sự cố, khiến dashboard luôn Firing rất lâu khi dữ liệu đã tốt.
- Alert có nhãn động khiến mỗi lần rung sinh **instance mới**: thời gian giữ trên instance cũ không khắc phục gốc rễ.
- Nguồn metrics có lỗi kéo dài: giữ Firing có thể che việc TSDB thực ra không còn dữ liệu mới.
- Đội vận hành nhầm thời gian giữ với thời gian thực sự vi phạm SLO.

### Tác động lên báo cáo duration

Nếu bạn dùng độ dài khoảng **Firing trong hệ thống alert** làm thời lượng outage, <code>keep_firing_for</code> sẽ **cố ý làm dài** khoảng đó so với những mốc PromQL còn vượt ngưỡng. Để phân tích SLO/error budget, tính từ metrics sự kiện/observations và contract SLO riêng, không suy trực tiếp rằng “Firing thêm 3 phút = có 3 phút lỗi thật”.

## 17. <code>for</code>/<code>keep_firing_for</code> khác Alertmanager timing

Alertmanager cũng có các khoảng thời gian:

~~~yaml
route:
  receiver: "oncall"
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Các tên này **không nằm trong alerting rule YAML của Prometheus** mà thuộc **cấu hình Alertmanager**. Cấu hình trên chỉ minh họa một route; phải có cấu hình receiver <code>oncall</code> phù hợp để triển khai thực tế.

| Thuộc tính | Thành phần | Công dụng |
|---|---|---|
| <code>for</code> | Prometheus alerting rule | Đợi điều kiện đúng đủ lâu **trước lần Firing đầu tiên** |
| <code>keep_firing_for</code> | Prometheus alerting rule | Giữ Firing sau khi điều kiện hết, hạn chế false resolve |
| <code>group_wait</code> | Alertmanager | Đợi trước notification **đầu tiên của một group** để gom alerts |
| <code>group_interval</code> | Alertmanager | Chu kỳ kiểm tra/thông báo thay đổi ở group đã có thông báo |
| <code>repeat_interval</code> | Alertmanager | Khoảng gửi thông báo nhắc lại cho alert/group vẫn active, khi phù hợp |
| Silence / inhibition | Alertmanager | Ngăn/giảm thông báo theo quy tắc, **không đổi điều kiện PromQL nguồn** |

Nếu Prometheus đã Firing nhưng Alertmanager đang trong <code>group_wait</code>, người trực có thể **chưa nhận notification**. Nếu Prometheus vẫn Firing do <code>keep_firing_for</code>, Alertmanager có thể **chưa thấy event resolved** dù metric đã hạ ngưỡng.

**Không dùng <code>repeat_interval: 4h</code> để thay <code>keep_firing_for: 3m</code>.** Một bên kiểm soát việc **gửi lại** thông báo; bên còn lại kiểm soát **trạng thái nguồn** của cảnh báo.

## 18. Bảng lựa chọn: dùng biện pháp nào cho vấn đề nào?

| Vấn đề quan sát | Biện pháp nên ưu tiên | Vì sao |
|---|---|---|
| Spike CPU 10 giây không đáng đánh thức trực | <code>for</code> ngắn hoặc metric trung bình cửa sổ thích hợp | Chặn cảnh báo chưa đủ bền vững |
| Alert đã Firing, dữ liệu tụt ngưỡng 1 chu kỳ rồi tăng lại | <code>keep_firing_for</code> ngắn | Tránh chuỗi resolved/reopen giả |
| Nhiều alerts của cùng service cùng lúc | Alertmanager <code>group_by</code>/<code>group_wait</code> | Gom notification, không đổi trạng thái nguồn |
| DatabaseDown làm nhiều app alerts phụ thuộc | Alertmanager inhibition | Giảm notification thứ cấp khi nguyên nhân chính đã biết |
| Bảo trì có kế hoạch | Silence hoặc mute policy đã phê duyệt | Không cần sửa PromQL để che một thay đổi đã lên lịch |
| Một alert lặp thông báo quá thường xuyên | Alertmanager <code>repeat_interval</code> | Điều khiển nhắc lại, không thay định nghĩa sự cố |
| App không có raw samples khi container chết | Alert riêng về scrape/discovery/absence | <code>keep_firing_for</code> chỉ kéo dài tạm thời, không thay thế đo availability |
| Cảnh báo biến thành nhiều identity khi metric thay đổi | Chuẩn hóa tập nhãn aggregation và alert labels | Không có timer nào hợp nhất các fingerprint khác nhau |
| Query tính trên 100.000 series làm rule missed cycles | Tối ưu query, cardinality hoặc recording rules | Không chữa bằng kéo dài <code>for</code> |
| Query dùng mẫu số 0, không đủ traffic | Traffic guard, kiểm tra no-data và thống kê phù hợp | Timer không tạo đủ observations |

Tình huống chập chờn thường cần **kết hợp nhiều lớp**: sửa chất lượng dữ liệu, thiết kế tín hiệu, chọn thời lượng của rule và sau đó tổ chức notification. Không nên biến <code>keep_firing_for</code> thành phương án duy nhất.

## 19. Recording rule có thể ảnh hưởng đến thời gian chuyển trạng thái

Giả sử một recorded metric:

~~~yaml
groups:
  - name: api-rate-records
    interval: 1m
    rules:
      - record: service:http_errors:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

Một alerting rule trong group khác:

~~~yaml
groups:
  - name: api-rate-alerts
    interval: 30s
    rules:
      - alert: Service5xxRateHigh
        expr: service:http_errors:rate5m{environment="prod"} > 5
        for: 5m
        keep_firing_for: 2m
~~~

Trong ví dụ:

1. Raw Counter được scrape theo lịch độc lập.
2. Recording rule chỉ **ghi kết quả mới mỗi phút**.
3. Alerting rule chạy mỗi 30 giây và đọc recorded series có mẫu gần nhất hợp lệ theo lookback.
4. Hai lần evaluate alert có thể cùng dựa trên **một recorded sample**, nên tăng tần suất alert không tự tạo dữ liệu mới.
5. Nếu recording group lỗi, thiếu dữ liệu hoặc load chậm, alert expression có thể vắng mặt hay dùng sample cũ; tùy trạng thái trước đó mà <code>for</code>/<code>keep_firing_for</code> phản ứng khác nhau.

Khi có phụ thuộc chặt giữa recording và alerting rule, cân nhắc đặt hai rules trong **cùng group theo thứ tự** nếu cách tổ chức/phạm vi phù hợp; Prometheus đánh giá các rules cùng group tuần tự với cùng evaluation timestamp. Không mặc định hai groups khác nhau luôn đồng bộ chính xác tại cùng giây.

### <code>query_offset</code> là một yếu tố thời gian khác

Một group có thể dùng <code>query_offset</code> để đánh giá ở timestamp lùi về quá khứ khi raw samples đến trễ. Điều này làm thay đổi **mốc dữ liệu được đọc**, không thay trực tiếp định nghĩa <code>for</code> hay <code>keep_firing_for</code>. Offset có thể tăng thời gian kể từ sự cố thực đến khi alert nhận thấy nó; phải kiểm thử cùng những lần evaluation của group.

## 20. Tư duy về nhãn: pod-level và service-level alerts

Cùng một lỗi HTTP 5xx có hai mục đích khác nhau:

~~~promql
# Pod-level: giữ instance.
sum by (service, environment, instance) (
  rate(http_requests_total{code=~"5.."}[5m])
)

# Service-level: gộp qua mọi pods.
sum by (service, environment) (
  rate(http_requests_total{code=~"5.."}[5m])
)
~~~

**Pod-level**:

- Có thể mở nhiều alert instances khi nhiều pods lỗi.
- Nếu pod-a bị thay bởi pod-b, identity mới cần đủ <code>for</code> từ đầu; alert cũ có thể được giữ Firing riêng trong <code>keep_firing_for</code>.
- Phù hợp chẩn đoán replica cụ thể, nhưng có thể gây nhiều notification khi rollout.

**Service-level**:

- Tập nhãn ổn định hơn trước thay thế pod, alert không chập chờn chỉ vì instance UID đổi.
- Phù hợp pagers của service owner, giảm notification trùng lặp.
- Có thể che một pod xấu khi các pods còn lại khỏe; cần dashboard/recording raw để drill-down.

Để chọn đúng, hỏi: “**Người trực phải hành động ở cấp độ nào?**” Nếu sự cố một pod được orchestrator tự hồi phục, một incident cho từng pod có thể quá nhiều. Nếu dịch vụ có một replica duy nhất, pod-level và service-level gần như tương đương, nhưng các nhãn metadata vẫn phải được giữ rõ.

### Tác động của <code>labels</code> trong rule

~~~yaml
- alert: CheckoutHigh5xx
  expr: sum by (service, environment) (rate(http_requests_total{code=~"5.."}[5m])) > 2
  for: 5m
  keep_firing_for: 3m
  labels:
    severity: warning
    owner_team: checkout
~~~

<code>owner_team</code> có thể là nhãn cố định **chỉ khi quy tắc áp dụng cho đúng đội**. Nếu nhiều services của nhiều teams được gộp, gán <code>owner_team: checkout</code> sẽ gây routing sai. Có thể giữ owner metadata ở PromQL nếu nó có nguồn tin cậy, hoặc chia rule theo phạm vi trách nhiệm.

## 21. Rung vì thay đổi nhóm/nhãn không giống rung giá trị

Giả sử trong một lần rollout, input thay:

~~~text
Trước: http_errors_total{service="checkout",pod="checkout-a",version="v1"}
Sau:   http_errors_total{service="checkout",pod="checkout-b",version="v2"}
~~~

Nếu alert expression giữ <code>pod</code>/<code>version</code>, Prometheus nhìn thấy **hai tập nhãn khác nhau**; đồng hồ Pending của v1 **không được chuyển sang** v2. Với <code>keep_firing_for</code>, alert v1 đã Firing có thể tiếp tục được giữ, trong khi v2 có thể bắt đầu Pending — nhìn trên UI có thể đồng thời thấy hai alerts dù cả hai phản ánh một lần thay thế replica.

Ngược lại, rule <code>sum by(service,environment)</code> có thể giữ identity qua rollout, nhưng không nên mặc định nó đúng trong mọi tình huống. Khi cần biết version nào gây lỗi, giữ dữ liệu chi tiết ở raw metrics hoặc triển khai một rule có nhãn version dành riêng cho chẩn đoán.

**Giải pháp trước tiên:** xác nhận labels output bằng Prometheus expression browser hoặc <code>data.result[].metric</code> của query API. <code>for</code> và <code>keep_firing_for</code> chỉ hiệu quả khi **cùng alert instance** tồn tại xuyên các chu kỳ mong muốn.

## 22. Observability của chính alerting rules

Prometheus xuất các series trạng thái alert (tổng hợp từ rule engine):

~~~promql
# Alert đang Pending có sample 1.
ALERTS{alertname="ApiHigh5xxRatio",alertstate="pending"}

# Alert đang Firing, kể cả khi được giữ bởi keep_firing_for.
ALERTS{alertname="ApiHigh5xxRatio",alertstate="firing"}

# Đếm alert instances đang Firing theo severity.
count by (severity) (ALERTS{alertstate="firing"})
~~~

**Không có** một <code>alertstate="keep_firing"</code> riêng để query như một trạng thái chính thức. Một phần tử Firing do giữ sau khi mất điều kiện có thể vẫn có <code>ALERTS{alertstate="firing"}</code> trong khi expression gốc **không trả phần tử tương ứng**.

Khi một alert rời trạng thái Pending/Firing, series trạng thái cũ được đánh dấu **stale**. Không dùng <code>sum_over_time(ALERTS[1h])</code> như cách đo chính xác số phút sự cố: đó là tổng samples trạng thái, phụ thuộc interval và retention, không phải tích phân thời gian.

### Endpoint kiểm tra trực tiếp

~~~bash
# Active alerts: thường gồm các instances Pending/Firing.
curl -fsS 'http://localhost:9090/api/v1/alerts'

# Danh sách alerting rules được load và thông tin trạng thái.
curl -fsS 'http://localhost:9090/api/v1/rules?type=alert'

# Alert active state trong PromQL.
curl -fsS --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=ALERTS{alertname="ApiHigh5xxRatio"}'
~~~

Với endpoint <code>/api/v1/rules</code>, xem query, labels, duration fields, state, health, evaluation timing và các alerts con (các trường cụ thể phụ thuộc phiên bản). **Rule health=ok không có nghĩa luôn có Firing**, và một rule chưa tạo alert vẫn có thể đang hoạt động chính xác.

Nếu alert **Firing trên Prometheus nhưng người trực không thấy notification**, tiếp tục kiểm tra trạng thái Alertmanager, route/receiver, silence/inhibition, group_wait và đường truyền từ Prometheus; không tự sửa <code>for</code> trước khi biết chỗ mất thông báo.

## 23. Tự giám sát rule evaluation và cảnh báo mất giám sát

Những tín hiệu thường có ích:

~~~promql
# Nếu Prometheus expose metric tự giám sát này,
# số chu kỳ đánh giá rule group bị bỏ lỡ trong 15 phút.
increase(prometheus_rule_group_iterations_missed_total[15m])

# Số lần lỗi đánh giá, kiểm tra tên nhãn/metric theo phiên bản.
increase(prometheus_rule_evaluation_failures_total[15m])

# Thời gian đánh giá group gần nhất, kiểm tra name/labels thực.
prometheus_rule_group_last_duration_seconds
~~~

Nếu một rule group có <code>interval: 30s</code> mà evaluation thường mất hơn 30 giây, Prometheus có thể bỏ lỡ các chu kỳ. **Không** lý luận rằng <code>for: 5m</code> tương ứng chính xác 10 lần đánh giá thành công trong mọi trường hợp; thời gian trạng thái và việc query được evaluate còn phụ thuộc scheduler.

### Tách cảnh báo ứng dụng với cảnh báo observability

Ví dụ tách ba lớp:

1. **Service health**: tỷ lệ lỗi, latency, saturation, throughput theo SLO.
2. **Target/scrape health**: <code>up==0</code>, target vắng mặt, exporter lỗi hoặc discovery sai.
3. **Prometheus/rule engine health**: missed evaluations, rule errors, TSDB/CPU/memory của chính Prometheus.

Nếu hệ thống quan sát không thu được dữ liệu, ứng dụng có thể vẫn hỏng hoặc vẫn khỏe — **không đủ bằng chứng** để kết luận từ một cảnh báo latency vừa Resolved. <code>keep_firing_for</code> chỉ giảm false resolution trong thời gian ngắn, không thiết kế được tính sẵn sàng end-to-end của observability.

## 24. Ví dụ tệp rule vận hành gồm availability và absence

Ví dụ <code>/etc/prometheus/rules/api.rules.yml</code> trên một môi trường lab:

~~~yaml
groups:
  - name: api-availability
    interval: 30s
    rules:
      # Target vẫn tồn tại nhưng scrape thất bại.
      - alert: ApiTargetScrapeDown
        expr: up{job="api"} == 0
        for: 2m
        keep_firing_for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được {{ $labels.instance }}"
          description: "Kiểm tra endpoint, network, timeout và service discovery."

      # Toàn bộ job api không có series up nào.
      # Không phát hiện một pod lẻ biến mất nếu job vẫn còn pod khác.
      - alert: ApiJobMetricsAbsent
        expr: absent(up{job="api"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Job api không còn metrics up"
          description: "Kiểm tra discovery, scrape config, TSDB và deployment."
~~~

Trong cấu hình Prometheus chính, rule files được nạp thông qua:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

rule_files:
  - /etc/prometheus/rules/*.rules.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

**Đây là ví dụ học tập, chưa phải cấu hình sản xuất đầy đủ.** <code>job="api"</code> phải khớp nhãn thực, và tệp rule phải tồn tại **trong filesystem mà tiến trình Prometheus thấy** (ví dụ mount vào container). Đường dẫn trong <code>rule_files</code> không phải đường dẫn tự động được tạo bởi Prometheus.

Chú ý hai alert phản ánh tình trạng khác nhau:

- <code>ApiTargetScrapeDown</code> chỉ có instance khi một target đang được giám sát có <code>up=0</code>.
- <code>ApiJobMetricsAbsent</code> có instance khi selector <code>up{job="api"}</code> **không trả series nào**.

Đừng giả định tất cả target mất hoàn toàn sẽ báo cả hai quy tắc: khi <code>up</code> biến mất, <code>up == 0</code> không còn element; chính quy tắc <code>absent(...)</code> mới xử lý trường hợp toàn job vắng mặt.

## 25. Validate cấu hình và tránh một lỗi phổ biến lúc reload

Prometheus cung cấp <code>promtool</code> để kiểm tra cú pháp rule và cấu hình chính:

~~~bash
promtool check rules /etc/prometheus/rules/api.rules.yml
promtool check config /etc/prometheus/prometheus.yml
~~~

Sau khi tệp đã được triển khai đến đúng đường dẫn, có thể reload theo runbook:

~~~bash
# Chỉ khi Prometheus đã bật --web.enable-lifecycle và endpoint được bảo vệ.
curl -fsS -X POST 'http://localhost:9090/-/reload'
~~~

Một cách khác là gửi <code>SIGHUP</code> tới tiến trình Prometheus hoặc dùng cơ chế reload của Prometheus Operator/Helm trong môi trường phù hợp. **Không bật lifecycle API công khai**; đây là endpoint quản trị làm thay đổi cấu hình.

### Validation chỉ là bước đầu

<code>promtool check rules</code> không chứng minh:

- Expression khớp metric/labels hiện diện trong TSDB.
- <code>for</code> và <code>keep_firing_for</code> cho ra timeline đúng mong muốn khi dữ liệu chập chờn.
- Alertmanager có route/receiver đúng cho labels đầu ra.
- Rule không bị lỗi do số alerts vượt <code>groups[].limit</code>, query timeout hoặc nhiều series.
- Dữ liệu raw histogram/Counter đã đo đúng semantics nghiệp vụ.

Phải bổ sung **unit test trạng thái**, query/API thực và kiểm thử notification riêng trên staging. Chỉ đổi rule YAML hợp lệ mà không reload thành công thì runtime có thể vẫn chạy rule cũ.

## 26. Unit test quan trọng nhất: kiểm tra cả Pending, Firing và giữ Firing

Prometheus hỗ trợ <code>promtool test rules</code> với dữ liệu mẫu không cần triển khai ứng dụng thật. Ví dụ bài thực hành gồm **hai tệp trong môi trường lab**. Chúng chỉ là nội dung được trình bày trong bài; worker không tạo tệp ngoài cặp Markdown/YAML được giao.

**Tệp <code>demo.rules.yml</code>:**

~~~yaml
groups:
  - name: demo-flapping
    interval: 1m
    rules:
      - alert: DemoFlappingSignal
        expr: demo_fault{service="checkout",environment="lab"} == 1
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Demo tín hiệu lỗi chập chờn"
~~~

**Tệp <code>demo.test.yml</code>:**

~~~yaml
rule_files:
  - demo.rules.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'demo_fault{service="checkout",environment="lab"}'
        # Giá trị ở phút 0..15:
        # 1 1 1 1 1 1 0 0 0 1 1 1 1 0 0 0
        values: '1 1 1 1 1 1 0 0 0 1 1 1 1 0 0 0'

    alert_rule_test:
      # Chưa đủ for: không có alert FIRING trong exp_alerts.
      - eval_time: 2m
        alertname: DemoFlappingSignal
        exp_alerts: []

      # Đã đủ 3m: firing đầu tiên.
      - eval_time: 3m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo tín hiệu lỗi chập chờn"

      # Điều kiện không đúng ở 6m, 7m nhưng vẫn trong thời gian giữ.
      - eval_time: 6m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo tín hiệu lỗi chập chờn"

      - eval_time: 7m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo tín hiệu lỗi chập chờn"

      # Đủ 2m kể từ lần đầu thấy điều kiện hết (6m).
      - eval_time: 8m
        alertname: DemoFlappingSignal
        exp_alerts: []

      # Điều kiện xuất hiện lại 9m: Pending mới, chưa firing tại 11m.
      - eval_time: 11m
        alertname: DemoFlappingSignal
        exp_alerts: []

      # Có mặt đủ 3m từ 9m: firing lần thứ hai.
      - eval_time: 12m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo tín hiệu lỗi chập chờn"

      - eval_time: 14m
        alertname: DemoFlappingSignal
        exp_alerts:
          - exp_labels:
              service: checkout
              environment: lab
              severity: warning
            exp_annotations:
              summary: "Demo tín hiệu lỗi chập chờn"

      # Hết thời gian giữ từ 13m tới 15m.
      - eval_time: 15m
        alertname: DemoFlappingSignal
        exp_alerts: []
~~~

Chạy trong thư mục chứa hai tệp của lab:

~~~bash
promtool check rules demo.rules.yml
promtool test rules demo.test.yml
~~~

**Chú ý:** <code>alert_rule_test</code> kiểm tra **những alert đang Firing**, không liệt kê Pending trong <code>exp_alerts</code>. Vì vậy <code>exp_alerts: []</code> tại phút 2 hoặc 11 **không có nghĩa nhất thiết đang Inactive**; để xác minh Pending cần thêm kiểm tra series <code>ALERTS{alertstate="pending"}</code> hoặc quan sát API/UI tương ứng trong môi trường thử nghiệm.

Mốc 6/7/8 và 13/14/15 cố tình kiểm tra hành vi giữ theo nhịp evaluate của phiên bản Prometheus hiện hành. Nếu chạy một phiên bản khác có thay đổi liên quan đến scheduling hoặc internal state, ghi nhận version và kết quả test; không chỉnh kết quả kỳ vọng theo cảm tính rồi coi hệ thống đã đúng.

### Bài thử mở rộng

Thay input thành:

~~~text
1 1 0 1 1 1 1
~~~

Với <code>for: 3m</code>, chu kỳ Pending bắt đầu từ 0m bị xóa ở 2m, bắt đầu lại ở 3m và Firing tại 6m nếu condition tiếp tục đúng. Thử thay <code>keep_firing_for: 2m</code> thành <code>0s</code>: alert Firing sẽ kết thúc ngay tại lần evaluation đầu tiên không có element đúng.

## 27. Lab thực hành: so ba chính sách thời gian trên cùng nguồn

Giả sử một môi trường lab có Gauge:

~~~text
demo_fault{service="checkout",environment="lab"} 0 hoặc 1
~~~

Tạo ba rule **khác tên**, cùng một expression:

~~~yaml
groups:
  - name: compare-alert-duration
    interval: 1m
    rules:
      - alert: DemoImmediate
        expr: demo_fault{service="checkout",environment="lab"} == 1
        labels:
          severity: info

      - alert: DemoForOnly
        expr: demo_fault{service="checkout",environment="lab"} == 1
        for: 3m
        labels:
          severity: info

      - alert: DemoForAndKeep
        expr: demo_fault{service="checkout",environment="lab"} == 1
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: info
~~~

Thử nguồn <code>demo_fault</code> trong môi trường staging có quyền thao tác, không thử điều chỉnh metric/endpoint production chỉ để học:

1. Cho condition đúng chỉ 1–2 chu kỳ, xem <code>DemoImmediate</code> đã Firing trong khi hai rule có <code>for</code> vẫn Pending.
2. Cho condition đúng hơn 3 phút, xác minh tất cả cuối cùng Firing.
3. Cho condition không đúng 1–2 chu kỳ, xác minh <code>DemoForAndKeep</code> tiếp tục Firing tạm thời.
4. Cho condition đúng lại **trước khi hết thời gian giữ**, kiểm tra <code>DemoForAndKeep</code> không bắt đầu lại chu kỳ Pending.
5. Cho condition sai đủ lâu, xác minh rule cũng Resolved; không có Firing vĩnh viễn.
6. So dữ liệu input, <code>ALERTS</code>, API Prometheus và lịch notification Alertmanager để thấy mỗi lớp có mốc thời gian riêng.

Tốt nhất thực hiện mô phỏng bằng <code>promtool test rules</code> trước, rồi thử staging nếu có hạ tầng. Không cần gửi notification thật tới người trực để chứng minh logic PromQL.

## 28. Tối ưu thời gian phát hiện thay vì kéo dài hai trường tùy tiện

Một alert có:

~~~text
scrape_interval = 30s
rate window     = 10m
rule interval   = 1m
for             = 15m
keep_firing_for = 10m
Alertmanager group_wait = 30s
~~~

không đơn giản tương đương “15 phút phát hiện, 10 phút hồi phục”. Cửa sổ rate 10 phút đã làm mượt tín hiệu; rule có thể chỉ bắt đầu Pending sau một số samples; <code>for: 15m</code> yêu cầu tiếp tục đúng; Alertmanager còn thêm lịch notification. Hệ quả là sự cố thật có thể bắt đầu khá lâu trước khi người trực nhận cảnh báo.

Hãy đo bằng ví dụ:

| Mốc giả định | Diễn giải |
|---|---|
| 12:00 | Tỷ lệ lỗi thực bắt đầu tăng |
| 12:03 | Expression <code>rate(...[10m]) > threshold</code> bắt đầu có element đúng |
| 12:03 | Alert Pending |
| 12:18 | Alert Firing nếu expression không gián đoạn trong 15m |
| Sau 12:18 | Alertmanager xử lý grouping/routing/notification theo cấu hình |

Con số 12:03 là giả định về khi biểu thức vượt ngưỡng, **không phải thời gian cố định** do <code>[10m]</code> tự quy định. Muốn phát hiện nhanh hơn, cân nhắc:

- Cửa sổ đo ngắn có đủ observations và đủ raw samples.
- Multi-window burn-rate alert theo error budget (nếu SLO yêu cầu).
- <code>for</code> ngắn hơn cho các tình huống nghiêm trọng.
- Rule group evaluation interval phù hợp với scrape interval và chi phí compute.
- Alertmanager route phù hợp mức severity thay vì dùng một chính sách paging cho mọi alerts.

Không tối ưu chỉ theo tiêu chí ít notification; cần so với **time-to-detect**, **time-to-triage**, error budget và khả năng bỏ sót sự cố.

## 29. Triển khai, kiểm chứng và rollback rule có giữ trạng thái

Một checklist theo giai đoạn:

| Giai đoạn | Việc làm | Cổng kiểm tra |
|---|---|---|
| Thiết kế | Định nghĩa ngưỡng, entity được cảnh báo, <code>for</code>, <code>keep_firing_for</code>, runbook | Người trực hiểu chính xác lúc mở và đóng |
| Dữ liệu nguồn | Kiểm tra metrics, labels, scrapes, staleness, traffic guard | Không nhầm missing với healthy |
| Unit tests | Mô phỏng chuỗi đúng/sai, gián đoạn, hồi phục ngắn | Kỳ vọng Pending/Firing/Resolved nhất quán |
| Cấu hình | <code>promtool check rules/config</code> | YAML/PromQL hợp lệ |
| Staging | Load rule, xem UI/API, thử Alertmanager receiver an toàn | Không paging production |
| Canary | So raw biểu thức với trạng thái alert sau deploy | Tập nhãn và thời gian đúng ý định |
| Rollout | Phát hành có owner, thay đổi thông qua GitOps/Operator nếu có | Alertmanager route/silence/inhibition đúng |
| Giám sát | Theo dõi alert chập chờn, missed evaluations, TSDB/cardinality | Không tăng noise hay load bất thường |
| Rollback | Khôi phục bản rule trước theo quy trình, kiểm tra active state | Không tuyên bố alert đã đổi nếu reload chưa áp dụng |

### Thay đổi <code>for</code> hoặc <code>keep_firing_for</code> giữa một incident

Không mặc định một thay đổi rule lúc alert đang Pending/Firing sẽ luôn giữ nguyên tiến trình chờ/trạng thái cũ trong mọi phiên bản hoặc cách reload. Engine có cơ chế quản lý trạng thái và khôi phục sau gián đoạn, nhưng nội dung/scheduling/nhãn thay đổi có thể ảnh hưởng identity và các mốc.

Với alert nghiêm trọng đang Firing, ghi lại trạng thái trước, kiểm tra logs/UI/API sau reload, và tránh chỉnh thời lượng chỉ để đóng ngay một incident chưa được xác minh. Nếu sự cố đang được xử lý, sử dụng quy trình silence/acknowledgment của Alertmanager để điều phối thông báo; đừng bóp méo biểu thức để làm dashboard “xanh”.

## 30. Bảng lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân hay gặp | Kiểm tra hoặc sửa |
|---|---|---|
| Alert không Firing dù metric đã vượt ngưỡng vài phút | <code>for</code> chưa đủ; điều kiện từng mất element; labels thay đổi | Xem trạng thái Pending và lịch evaluation/tập nhãn |
| Alert Firing dù metric hiện đã dưới ngưỡng | <code>keep_firing_for</code> đang giữ sau khi điều kiện hết | Đối chiếu last true/first false và thời lượng giữ |
| Một incident tạo nhiều alerts theo pod mới | Identity giữ <code>instance/pod</code> | Cân nhắc aggregate service-level hoặc Alertmanager grouping |
| <code>for</code> dường như bắt đầu lại liên tục | Templating <code>$value</code> ở <code>labels</code> hoặc nhãn động | Đưa giá trị động vào annotations, chuẩn hóa labels |
| <code>up == bool 0</code> báo cả target UP | Bool trả element giá trị 0 vẫn làm alert active | Dùng <code>up == 0</code> |
| Target mất khỏi discovery nhưng alert <code>up==0</code> hết | Series vắng mặt/stale | Dùng absence/expected inventory alerts riêng |
| Nhóm có traffic thấp cứ mở/đóng | Error ratio dao động với mẫu nhỏ | Thêm traffic guard, cửa sổ phù hợp, không chỉ kéo dài keep |
| Alert Resolved quá sớm sau mất scrape | Expr rỗng tạm thời; keep bằng 0 | Điều tra scrape, cân nhắc keep ngắn cùng data health alert |
| Alert vẫn Firing lâu sau khi hồi phục | Keep quá dài hoặc expr dùng cửa sổ trượt dài | Kiểm tra cả window, keep và raw dữ liệu |
| Prometheus Firing nhưng không có notification | Alertmanager group_wait, silence, inhibition, routing, network | Xem Alerts API cả hai phía, receiver và logs |
| Có notification lặp nhưng Prometheus không đổi trạng thái | Alertmanager repeat interval | Điều chỉnh notification policy, không sửa <code>for</code> |
| Unit test <code>exp_alerts: []</code> dù Alert Pending | <code>alert_rule_test</code> chỉ liệt kê Firing | Kiểm tra Pending qua <code>ALERTS</code>/API |
| Rule Health lỗi sau config thay đổi | YAML/PromQL invalid, vượt limit, timeout | <code>promtool</code>, logs, status/rules API |
| Firing/Resolved sau reload khó dự đoán | Scheduler/alert identity/khôi phục state | Reproduce theo version, test timeline và rollout |
| Alert outage duration dài hơn thời gian vi phạm metric | Keep giữ trạng thái thêm | Tính SLO từ raw data, không từ thời gian Firing |
| Cảnh báo thiếu <code>environment</code> để định tuyến | <code>by(service)</code> loại environment | Giữ environment hoặc bổ sung nguồn metadata hợp lệ |

## 31. Runbook khi cảnh báo “đỏ → xanh → đỏ” liên tục

Thực hiện các bước theo thứ tự có bằng chứng:

1. **Xác nhận alert name và label identity**: cùng <code>service/environment/region</code> hay hai pods khác nhau? Nếu nhãn đổi, đây có thể là hai alerts độc lập.
2. **Lấy biểu thức PromQL nguyên bản** từ <code>/api/v1/rules?type=alert</code> và query tại những mốc cụ thể trước/sau Firing.
3. **So trạng thái với metric**: alert đang Pending hay Firing? Có <code>keep_firing_for</code> và thời điểm first false không?
4. **Kiểm tra raw targets**: <code>up</code>, scrape errors, staleness, discovery và lần deploy gần nhất.
5. **Kiểm tra mức sample**: Counter <code>rate()</code> đủ samples chưa, denominator có traffic, histogram bucket đúng không?
6. **Kiểm tra lịch evaluation**: <code>scrape_interval</code>, rule group <code>interval</code>, window trong PromQL, <code>for</code>, <code>keep_firing_for</code>, query offset.
7. **Kiểm tra sức khỏe rule engine**: timeout, missed iterations, rule evaluation failures, series limit và TSDB pressure.
8. **Kiểm tra Alertmanager**: group_wait, group_interval, repeat_interval, route, receiver, silence/inhibition và mạng.
9. **Tái hiện bằng promtool**: tạo chuỗi dữ liệu đúng/sai tại những mốc có vấn đề; xác nhận mô hình Pending/Firing/Resolved.
10. **Chỉ sau khi có nguyên nhân**, điều chỉnh threshold, window, labels, timers hoặc notification policy. Gắn owner, test, rollout và rollback plan.

### Một nguyên tắc bảo vệ chất lượng SLO

Nếu tín hiệu phản ánh vấn đề thực mà lên/xuống do workload thay đổi, tăng <code>keep_firing_for</code> có thể giúp người trực theo dõi **một incident liên tục**. Nhưng không được xóa hay sửa dữ liệu để biến một chuỗi lỗi thực thành “không lỗi”. Incident workflow và SLO analytics là **hai lớp khác nhau**.

## 32. Bài tập tự đánh giá có đáp án

Các câu hỏi dưới đây dùng chính ngữ nghĩa <code>for</code>/<code>keep_firing_for</code> và những mốc đánh giá của bài, không đòi quyền truy cập production.

**1. Alert có <code>for: 5m</code> được đánh giá mỗi phút. Lần đầu điều kiện đúng lúc 12:00. Lúc nào có thể Firing sớm nhất?**

**Đáp án:** khoảng **12:05**, nếu điều kiện vẫn có cùng output element trong những lần đánh giá tới mốc ấy và không có lỗi. Lần đầu đúng lúc 12:00 chỉ tạo Pending.

**2. Điều kiện đúng 12:00, 12:01; sai 12:02; đúng lại 12:03. Với <code>for: 3m</code>, tính từ đâu?**

**Đáp án:** Pending chu kỳ đầu bị xóa ở 12:02; chu kỳ mới từ **12:03**, có thể Firing ở **12:06** nếu liên tục đúng.

**3. <code>keep_firing_for: 3m</code> có giữ một alert mới Pending được một phút rồi condition sai không?**

**Đáp án:** **không**. Nó chỉ giữ alert **đã Firing**; Pending chưa đủ <code>for</code> bị xóa khi element không còn.

**4. Alert đã Firing, <code>keep_firing_for: 2m</code>. Condition không match lần đầu ở phút 6, tiếp tục không match phút 7 và 8. Theo engine hiện hành, khi nào Resolved?**

**Đáp án:** Firing được giữ ở phút 6 và 7, **Resolved tại phút 8** nếu không match lại; đồng hồ giữ được bắt đầu từ evaluation đầu tiên không match ở phút 6.

**5. Điều kiện đúng lại ở phút 7 trước khi hết thời gian giữ. Có phải chờ <code>for: 3m</code> lại không?**

**Đáp án:** không, với **cùng alert instance** còn đang Firing được giữ. Condition trở lại xóa đồng hồ giữ, alert tiếp tục Firing.

**6. Có trạng thái <code>alertstate="holding"</code> riêng của metric <code>ALERTS</code> không?**

**Đáp án:** không. Alert đang được giữ vẫn có trạng thái **Firing**.

**7. Không cấu hình <code>for</code>. Alert bắt đầu Firing khi nào?**

**Đáp án:** ở lần đánh giá đầu tiên biểu thức trả element tương ứng, tương đương <code>for: 0s</code>.

**8. Không cấu hình <code>keep_firing_for</code>, Firing kết thúc khi nào?**

**Đáp án:** lần đánh giá đầu tiên điều kiện không còn trả element ấy, nếu không có chính sách giữ.

**9. Vì sao <code>expr: up == bool 0</code> có thể báo cả target UP?**

**Đáp án:** phép so sánh với <code>bool</code> giữ phần tử có giá trị **0**, và alerting rule vẫn xem phần tử ấy là active. Dùng <code>up == 0</code> để lọc target DOWN.

**10. <code>up{job="api"} == 0</code> có phát hiện mọi pod đã biến mất khỏi discovery không?**

**Đáp án:** không. Khi series <code>up</code> vắng/stale, biểu thức không còn phần tử. Dùng absence/expected inventory monitoring phù hợp.

**11. <code>for: 10m</code> trên <code>rate(errors_total[5m]) > 2</code> nghĩa là có lỗi liên tục từng giây trong 10 phút?**

**Đáp án:** không. Nó yêu cầu expression tiếp tục trả element vi phạm qua evaluations đủ 10 phút; mỗi lần rate nhìn lại cửa sổ 5 phút.

**12. Grafana hiện metric đã dưới threshold nhưng Prometheus vẫn Firing. Có chắc là bug?**

**Đáp án:** không. Có thể do <code>keep_firing_for</code>, timestamp query khác, cửa sổ trượt hoặc labels/data source khác.

**13. Có nên đặt <code>current_value: "{{ $value }}"</code> trong <code>labels</code> của alert?**

**Đáp án:** không. Giá trị động đổi **alert identity**, khiến đồng hồ <code>for</code> khởi động lại và tạo noise; dùng <code>annotations</code>.

**14. <code>group_wait: 30s</code> có dùng thay <code>for: 30s</code> không?**

**Đáp án:** không. Một trường gom notification trong Alertmanager, trường còn lại quyết định khi Prometheus Firing.

**15. <code>repeat_interval</code> khác <code>keep_firing_for</code> như thế nào?**

**Đáp án:** repeat điều khiển **nhắc lại notification**; keep điều khiển **giữ trạng thái Firing** sau khi điều kiện hết.

**16. Vì sao phải <code>rate()</code> trước <code>sum()</code> với Counter khi làm alert?**

**Đáp án:** Counter có thể reset riêng từng instance; tổng raw counters trước khi rate sẽ mất thông tin reset.

**17. Muốn alert cấp service thay vì từng pod, xác định nhãn ở đâu?**

**Đáp án:** aggregate đúng ở PromQL, ví dụ <code>sum by(service,environment)(...)</code>, rồi kiểm soát labels của rule và routing.

**18. Tăng <code>keep_firing_for</code> có sửa được exporter/scraper hỏng không?**

**Đáp án:** không. Nó không khôi phục raw samples, chỉ có thể trì hoãn Resolved của alert đã Firing.

**19. <code>for: 5m</code> cộng <code>group_wait: 30s</code> có bảo đảm notification đến đúng sau 5m30s kể từ sự cố thật?**

**Đáp án:** không. Scrape, window, rule scheduling, forwarding, Alertmanager và network đều có độ trễ.

**20. Trong unit test <code>exp_alerts: []</code> ở phút 2 có chứng minh Inactive không?**

**Đáp án:** không. <code>promtool alert_rule_test</code> kiểm tra alerts **Firing**; Pending không nằm trong <code>exp_alerts</code>.

**21. Số phút có <code>ALERTS{alertstate="firing"}</code> có bằng thời gian vi phạm SLO?**

**Đáp án:** không nhất thiết. <code>for</code> trì hoãn đầu và <code>keep_firing_for</code> giữ cuối. Tính SLO từ raw observations theo hợp đồng.

**22. Hai alerts cùng tên khác <code>instance</code> có chia sẻ đồng hồ <code>for</code> không?**

**Đáp án:** không. Bộ nhãn định danh khác nhau tạo hai alert instances độc lập.

**23. Có thể dùng <code>for</code> rất dài thay việc kiểm tra sample size của error ratio không?**

**Đáp án:** không. Với traffic nhỏ cần ngưỡng observations, cửa sổ thích hợp và chính sách no data; timer không tạo samples mới.

**24. Alert đánh giá mỗi 30s nhưng input là recorded rate mới mỗi phút. Dữ liệu có mới mỗi 30s không?**

**Đáp án:** không. Hai evaluations của alert có thể đọc cùng một recorded sample gần nhất còn hợp lệ.

## 33. Checklist trước khi phát hành cảnh báo

| Cần kiểm tra | Câu hỏi nghiệm thu |
|---|---|
| **Sự kiện** | Alert đại diện lỗi gì, người trực phải làm gì? |
| **Metric type** | Counter/Gauge/histogram đúng đơn vị và ngữ nghĩa? |
| **PromQL** | Khi hết điều kiện có **loại element** khỏi vector, không dùng nhầm <code>bool</code>? |
| **Alert identity** | Tập nhãn ổn định qua pod churn, giá trị thay đổi chỉ nằm trong annotations? |
| **Phạm vi** | Không gộp nhầm prod/staging, service, region, owner? |
| **Rate/ratio** | <code>rate</code> trước <code>sum</code>; mẫu số đủ traffic; tử/mẫu cùng nhãn? |
| **Scrape** | Raw samples đến đều, <code>up</code>/staleness/discovery được quan sát? |
| **Cửa sổ** | <code>[5m]</code> không bị nhầm với <code>for: 5m</code>? |
| **Rule interval** | Lịch evaluation phù hợp query cost, không bị missed cycles? |
| **<code>for</code>** | Đã kiểm tra Pending bị reset khi condition gián đoạn? |
| **<code>keep_firing_for</code>** | Chỉ áp dụng sau Firing, timeline first false/Resolved đã test? |
| **Hồi phục** | Khi điều kiện trở lại trong thời gian giữ, cùng identity có tiếp tục Firing? |
| **No data** | Phân biệt zero traffic, target <code>up=0</code> và series vắng/stale? |
| **SLO** | Không lấy thời gian Firing làm thời gian vi phạm SLI một cách máy móc? |
| **Alertmanager** | Grouping, repeat, inhibition, silence, route và receiver được kiểm tra riêng? |
| **Unit tests** | <code>promtool test rules</code> có các mốc Pending/Firing/Resolved và biên giữ? |
| **Runtime** | Alerts UI, <code>/api/v1/alerts</code>, <code>/api/v1/rules</code> và <code>ALERTS</code> khớp? |
| **Triển khai** | Reload/rollout/rollback có owner, được xác nhận ở phiên bản đang chạy? |

## 34. Tài liệu tham khảo chính thức

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): ý nghĩa <code>for</code>, <code>keep_firing_for</code>, Pending/Firing, labels, annotations và <code>ALERTS</code>.
- [Prometheus — Defining rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): YAML rule/group, interval, limit, query offset, mặc định hai thời lượng.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): <code>promtool test rules</code>, <code>input_series</code>, <code>alert_rule_test</code> và evaluation timestamps.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): thiết kế alert hữu ích và có ngữ cảnh xử lý.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): so sánh có/không <code>bool</code>, vector matching và aggregation.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): lookback, staleness, instant/range vectors và timestamp.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>absent</code>, <code>absent_over_time</code>, histogram functions.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/alerts</code>, <code>/api/v1/rules</code>, instant/range query.
- [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, deduplication, routing, silence và inhibition.
- [Prometheus — Alertmanager configuration](https://prometheus.io/docs/alerting/latest/configuration/): <code>group_wait</code>, <code>group_interval</code>, <code>repeat_interval</code>.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): reload cấu hình rule.
- [Prometheus — Rule engine implementation](https://github.com/prometheus/prometheus/blob/main/rules/alerting.go): nguồn tham khảo cho chi tiết tính khoảng giữ từ evaluation đầu tiên không match; phải đối chiếu version đang vận hành.

## 35. Kết luận

<code>for</code> và <code>keep_firing_for</code> là hai cơ chế thời gian **bất đối xứng**. <code>for</code> trì hoãn **lần Firing đầu tiên** cho tới khi cùng một alert instance tiếp tục trả kết quả vi phạm đủ lâu; nếu condition biến mất khi còn Pending, tiến trình chờ bị xóa. <code>keep_firing_for</code> chỉ phát huy tác dụng **sau khi đã Firing**, giữ trạng thái thêm một khoảng khi điều kiện tạm hết. Nếu cùng alert instance có điều kiện đúng lại trước khi hết thời gian giữ, nó tiếp tục Firing mà không cần đợi <code>for</code> lần nữa.

Hai trường này **không sửa lỗi scrape, không tạo dữ liệu đã mất, không ổn định một bộ nhãn thay đổi và không thay Alertmanager trong việc gửi notification**. Chúng hữu ích khi PromQL đo đúng tín hiệu, alert identity ổn định, rule engine đánh giá khỏe và timeline đã được kiểm tra. Hãy mô phỏng bằng <code>promtool test rules</code>, kiểm tra <code>ALERTS</code> và HTTP API, rồi xác minh no-data và chính sách thông báo trước khi phát hành. Như vậy cảnh báo giảm chập chờn nhưng vẫn phản ánh trung thực những sự cố cần người trực vận hành xử lý.
