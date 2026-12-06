# Quan hệ giữa scrape_interval, scrape_timeout và evaluation_interval trong Prometheus

## 1. Ba tham số thời gian, ba câu hỏi vận hành khác nhau

Khi cấu hình Prometheus để thu thập metrics từ một ứng dụng, người vận hành thường gặp ba tham số:

- `scrape_interval`: **bao lâu Prometheus bắt đầu một lần thu thập** từ target?
- `scrape_timeout`: **một lần thu thập được phép chờ tối đa bao lâu** trước khi bị coi là thất bại?
- `evaluation_interval`: **bao lâu Prometheus đánh giá các recording/alerting rules**?

Ba tham số cùng dùng đơn vị thời gian, nhưng điều khiển những hoạt động khác nhau. Đặt chúng thiếu cân nhắc có thể dẫn đến dữ liệu ít điểm mẫu, target thường xuyên `DOWN`, rule phản ứng chậm hoặc hệ thống quá tải CPU, mạng và TSDB.

Ví dụ hệ thống thanh toán có 200 instance. Bạn cần phát hiện instance không scrape được trong vài phút, tính request rate năm phút gần nhất và cảnh báo khi tỷ lệ lỗi tăng. Một lựa chọn khởi đầu có thể là scrape mỗi 15 giây, giới hạn mỗi scrape trong 10 giây và đánh giá rules mỗi 30 giây. Những con số này là **ví dụ thiết kế**, không phải giá trị bắt buộc cho mọi hệ thống.

Bài học thuộc chương **Cấu hình** của module vận hành Prometheus. Nó kết nối các tham số thời gian với đường dữ liệu chuỗi thời gian, PromQL, recording/alerting rules, TSDB, Grafana và vấn đề hiệu năng/cardinality.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích ý nghĩa và phạm vi áp dụng của từng tham số.
2. Phân biệt chu kỳ scrape, thời hạn thực hiện scrape và chu kỳ rule evaluation.
3. Viết cấu hình `global`, ghi đè từng `scrape_config` và `rule group`.
4. Phát hiện cấu hình không hợp lệ khi `scrape_timeout` vượt `scrape_interval`.
5. Phân tích tác động của ba tham số đến `up`, `rate()`, `histogram_quantile()` và trạng thái alert `for`.
6. Ước lượng tải scrape và chọn thời gian phù hợp với nhu cầu vận hành.
7. Kiểm tra thực tế bằng `promtool`, trang Targets, PromQL và các metric tự giám sát.

## 2. Nhìn tổng thể: scrape và evaluation là hai lịch hoạt động riêng

```mermaid
flowchart LR
    A["Endpoint /metrics của exporter"] -->|"HTTP scrape mỗi scrape_interval"| B["Prometheus scrape loop"]
    C["scrape_timeout"] -->|"Giới hạn thời gian một scrape"| B
    B --> D["Chuỗi thời gian trong TSDB"]
    D --> E["PromQL"]
    F["evaluation_interval"] -->|"Lên lịch đánh giá rules"| G["Recording / Alerting Rules"]
    E --> G
    G --> H["Recording series / alert states"]
    E --> I["Grafana và truy vấn API"]
```

Bảng tóm tắt:

| Tham số | Đối tượng điều khiển | Phạm vi cấu hình | Ví dụ |
| --- | --- | --- | --- |
| `scrape_interval` | Khoảng thời gian dự kiến giữa các lần scrape của target | `global`, có thể ghi đè trong từng `scrape_configs` | `15s` |
| `scrape_timeout` | Giới hạn thời gian của **một** lần scrape | `global`, có thể ghi đè trong từng `scrape_configs` | `10s` |
| `evaluation_interval` | Chu kỳ mặc định để đánh giá rule groups | `global`; mỗi rule group có thể đặt `interval` riêng | `30s` |

**Điểm mấu chốt:** Prometheus không đợi một evaluation tick rồi mới scrape và không bắt buộc đánh giá rule ngay sau một lần scrape. Hai bộ lịch hoạt động độc lập. Vì vậy, lúc rule đánh giá, nó sử dụng các mẫu đã có trong TSDB theo ngữ nghĩa PromQL, có thể là mẫu của lần scrape trước đó.

Tham số `evaluation_interval` cũng **không điều khiển** chu kỳ tự làm mới của Grafana hoặc bước lấy mẫu `step` của một range query qua HTTP API; hai việc này có cơ chế riêng.

## 3. Giá trị mặc định và cấu hình phạm vi toàn cục

Một cấu hình tối thiểu có thể đặt rõ cả ba giá trị:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Ý nghĩa:

- Prometheus dự kiến scrape `127.0.0.1:9090/metrics` khoảng mỗi **15 giây**.
- Mỗi lần scrape có thời hạn tối đa **10 giây**.
- Các rule group không khai báo `interval` riêng được đánh giá theo chu kỳ **30 giây**.
- Nếu cấu hình chưa có `rule_files` hoặc rules, `evaluation_interval` chưa tạo ra công việc rule thực tế.

Trong cấu hình Prometheus lõi, giá trị mặc định thường dùng nếu không khai báo là:

| Thuộc tính | Mặc định |
| --- | --- |
| `scrape_interval` | `1m` |
| `scrape_timeout` | `10s` |
| `evaluation_interval` | `1m` |

Khi cần kiểm soát chính xác hành vi hệ thống hoặc tái hiện môi trường, nên khai báo tường minh các giá trị được lựa chọn. Tệp YAML có thể dùng các đơn vị thời gian được cấu hình Prometheus hỗ trợ như `s` (giây), `m` (phút), `h` (giờ). Trong những ví dụ sau, ta dùng `15s`, `30s`, `1m` và `2m`.

### 3.1. Thứ tự phạm vi áp dụng

Với chu kỳ scrape và timeout:

1. Giá trị trong `global` là mặc định.
2. `scrape_interval` và `scrape_timeout` của từng job, nếu có, **ghi đè** giá trị global cho chính job đó.
3. Target thuộc một job thừa hưởng chính sách scrape của job. Khi cần các chu kỳ khác nhau, cách dễ hiểu là chia chúng thành những job phù hợp.

Với rule evaluation:

1. `global.evaluation_interval` là mặc định.
2. Một **rule group** có thể khai báo `interval` riêng để ghi đè mặc định.
3. Các rules trong cùng nhóm được đánh giá theo chu kỳ của **nhóm** đó, không có `scrape_interval` riêng cho từng rule.

Không có khái niệm `evaluation_interval` nằm trong một `scrape_config` để điều khiển rule của riêng job scrape ấy.

## 4. scrape_interval: tần suất lấy điểm dữ liệu

`scrape_interval: 15s` nghĩa là Prometheus lập lịch thu thập target theo nhịp khoảng 15 giây. Nó **không** có nghĩa mọi ứng dụng chỉ cập nhật metric mỗi 15 giây: counter có thể tăng hàng nghìn lần mỗi giây, exporter tích lũy thay đổi và Prometheus đọc trạng thái ở mỗi lần scrape.

Ví dụ một counter từ ứng dụng:

```text
t=00s: http_requests_total = 100
t=15s: http_requests_total = 130
t=30s: http_requests_total = 174
t=45s: http_requests_total = 196
```

Bốn điểm là các quan sát cách nhau 15 giây, không phải mỗi request đều có một sample riêng. PromQL sử dụng nhiều điểm để ước lượng tốc độ tăng:

```promql
rate(http_requests_total{job="checkout-api"}[5m])
```

`rate` trên counter sử dụng các mẫu trong khoảng 5 phút, xử lý reset counter và ước lượng tốc độ mỗi giây. Số mẫu thực tế phụ thuộc chu kỳ scrape, thành công/thất bại, thời điểm query và thời gian target tồn tại.

### 4.1. Scrape nhanh hơn có lợi gì?

- Nhiều điểm quan sát hơn để xem biến đổi nhanh.
- Phát hiện target `up=0` sớm hơn trong điều kiện scrape được thực hiện.
- Có thêm điểm cho các truy vấn `rate`, `increase` và biểu thức phân phối qua histogram.
- Dễ phân tích sự kiện trong cửa sổ ngắn hơn nếu lưu lượng và độ ổn định mẫu đủ.

Nhưng scrape nhanh không biến metrics thành hệ thống lưu từng request. Một spike diễn ra giữa hai lần scrape có thể không được phản ánh trực tiếp trên một gauge nếu đã trở về bình thường trước lần đo tiếp theo. Counter tích lũy thường vẫn phản ánh số lần tăng, dù không cho biết thời điểm chính xác của từng request.

### 4.2. Scrape nhanh hơn tốn những gì?

Giảm `scrape_interval` thường tăng:

- Số HTTP requests giữa Prometheus và exporters.
- Công việc xuất metrics tại ứng dụng và tải trên mạng.
- Số sample được ingest vào head/WAL/TSDB trên mỗi đơn vị thời gian.
- Chi phí remote write nếu dữ liệu được gửi đi.
- Khối lượng dữ liệu cho một số truy vấn dài hạn.

Với cùng số target và số series mỗi target, đổi từ `60s` xuống `15s` làm số lần scrape theo lý thuyết **tăng bốn lần**. Đây là một đánh đổi thực tế cần đo sau khi áp dụng.

## 5. scrape_timeout: giới hạn chờ của mỗi lần scrape

`scrape_timeout` không phải chu kỳ định kỳ và cũng không phải độ trễ hệ thống nghiệp vụ được một histogram đo. Nó là **deadline của yêu cầu thu thập metrics** từ target.

Ví dụ:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
```

Nếu exporter trả về metrics và Prometheus xử lý lần scrape thành công trong thời hạn, lần scrape thành công. Nếu lần scrape vượt deadline, Prometheus coi lần scrape thất bại; series tự sinh `up` của target thường được ghi giá trị `0` cho lần đó.

Thời gian của một lần scrape còn chịu ảnh hưởng của DNS, kết nối, TLS, truyền dữ liệu, kích thước response, thời gian exporter tạo metrics và việc xử lý dữ liệu ở Prometheus. Vì vậy, một exporter trả lời rất nhanh khi kiểm tra thủ công chưa chắc mọi lần scrape của nó đều nhanh trong giờ cao điểm.

### 5.1. Ràng buộc cấu hình quan trọng

Đối với mỗi job, **`scrape_timeout` không được lớn hơn `scrape_interval`**. Prometheus kiểm tra ràng buộc này khi nạp cấu hình.

Ví dụ không hợp lệ:

```yaml
scrape_configs:
  - job_name: api
    scrape_interval: 15s
    scrape_timeout: 20s    # SAI: timeout > interval
    static_configs:
      - targets: ["api.internal:8080"]
```

Sửa bằng cách thiết kế lại chu kỳ và thời hạn:

```yaml
scrape_configs:
  - job_name: api
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["api.internal:8080"]
```

Để phát hiện lỗi trước khi reload:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Trong môi trường chạy từ bản binary giải nén, sử dụng `./promtool` thay cho `promtool` nếu binary chưa nằm trong `PATH`.

### 5.2. Timeout ngắn quá và dài quá

| Cấu hình/hiện tượng | Rủi ro | Cách xem xét |
| --- | --- | --- |
| Timeout quá ngắn so với thời gian scrape thực tế | Nhiều lần scrape thất bại, `up=0` gián đoạn, mất mẫu | Quan sát phân phối `scrape_duration_seconds`, kiểm tra đường mạng và exporter |
| Timeout dài gần bằng interval | Scrape chậm có thể giữ tài nguyên gần cả chu kỳ; nguy cơ áp lực đồng thời khi có nhiều target | Tối ưu exporter và giảm kích thước response trước khi tăng timeout |
| Tăng timeout chỉ để che exporter quá tải | Mất nhiều thời gian chờ, trì hoãn phát hiện lỗi và có thể tăng tải | Tìm nguyên nhân ở instrumentation, cardinality, CPU, network, TLS |
| Timeout không lớn hơn interval nhưng vẫn thường xuyên chạm deadline | Cấu hình hợp lệ, song vận hành chưa khỏe | Theo dõi `up`, log scrape và thời gian xử lý, rồi điều chỉnh phù hợp |

Không có một giá trị “tốt nhất” cho mọi exporter. Node exporter nhẹ có thể phản hồi nhanh, trong khi endpoint tạo dữ liệu qua nhiều bộ thu phức tạp hơn có thể cần tối ưu riêng. Tuy vậy, scrape endpoint nên được thiết kế để trả metrics nhanh và không làm các tác vụ nghiệp vụ tốn kém.

### 5.3. Timeout và lỗi scrape ảnh hưởng dữ liệu ra sao?

Các trường hợp:

1. **Scrape thành công:** `up=1`, các mẫu được ingest theo cấu hình.
2. **Scrape thất bại do timeout, lỗi HTTP hoặc parse:** `up=0` và không có lô dữ liệu exporter thành công cho lần scrape đó. Dữ liệu lịch sử không biến mất khỏi TSDB ngay, nhưng PromQL instant/range có thể chịu tác động của staleness và các khoảng thiếu mẫu.
3. **Target biến mất khỏi discovery:** không còn được scrape và cuối cùng không còn series `up` hiện hành; **không đồng nghĩa** tự động có `up=0`.

Đây là lý do alert `up == 0` và alert “thiếu target kỳ vọng” cần thiết kế riêng khi nghiệp vụ đòi hỏi phát hiện cả hai tình huống.

## 6. evaluation_interval: nhịp đánh giá recording và alerting rules

Khác với hai tham số scrape, `evaluation_interval` điều khiển **lịch đánh giá rule groups**. Khi đến lượt đánh giá, Prometheus thực thi các biểu thức PromQL trong nhóm rule, rồi ghi kết quả recording rule hoặc cập nhật trạng thái alerting rule.

Ví dụ:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

rule_files:
  - /etc/prometheus/rules/availability.yml
```

Giả sử `availability.yml` chứa:

```yaml
groups:
  - name: availability
    rules:
      - record: job:up:ratio
        expr: avg by (job) (up)

      - alert: PrometheusTargetDown
        expr: up == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: 'Không scrape được {{ $labels.job }} / {{ $labels.instance }}'
```

Mặc định nhóm `availability` được đánh giá khoảng mỗi **30 giây**. Ghi chú về ví dụ:

- `record: job:up:ratio` tạo series mới biểu diễn tỷ lệ target có lần scrape thành công gần nhất trong mỗi job có dữ liệu.
- `alert: PrometheusTargetDown` theo dõi target được scrape nhưng kết quả `up=0`.
- `for: 2m` yêu cầu điều kiện duy trì đủ khoảng thời gian trước khi chuyển thành firing.
- `for` không đặt tần suất scrape và không thay cho `evaluation_interval`.

Cần tạo file rule thực sự và đảm bảo Prometheus đọc được đường dẫn đã chỉ định. Nếu chưa có file này, không thêm `rule_files` vào một cấu hình bài thực hành tối thiểu, vì tham chiếu đến file không tồn tại sẽ gây lỗi nạp cấu hình.

### 6.1. Ghi đè chu kỳ trong một rule group

Một nhóm rules quan trọng có thể cần đánh giá nhanh hơn các nhóm còn lại:

```yaml
groups:
  - name: fast-target-alerts
    interval: 15s
    rules:
      - alert: ScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 1m

  - name: long-window-recordings
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total[5m])
          )
```

`interval` trong từng group ghi đè `global.evaluation_interval`. Cấu hình group cho phép tập trung rules có yêu cầu độ trễ và chi phí tương tự, nhưng vẫn cần theo dõi tổng thời gian thực thi để tránh đánh giá chồng chéo hoặc trễ.

### 6.2. Đánh giá nhiều lần trên cùng một mẫu có sao không?

Giả sử job scrape mỗi `60s` trong khi một nhóm rules đánh giá mỗi `15s`. Trong nhiều lần evaluation, instant-vector query có thể tiếp tục nhìn thấy cùng mẫu gần nhất cho tới khi có scrape mới hoặc sample không còn hiện hành theo quy tắc PromQL.

Điều này không có nghĩa 4 lần evaluation tạo ra 4 mẫu **scrape** mới. Nó chỉ là 4 lần chạy biểu thức dựa trên những mẫu sẵn có. Recording rules có thể ghi giá trị mới tại mỗi evaluation tick, nhưng dữ liệu đầu vào không vì thế được quan sát thường xuyên hơn.

Muốn giảm thời gian phát hiện một trạng thái được đo qua scrape, cần xem xét cả `scrape_interval` **và** `evaluation_interval`, thay vì chỉ giảm một tham số.

## 7. Dòng thời gian minh họa: vì sao kết quả rule có thể trễ?

Giả sử:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
```

Để dễ hiểu, giả sử lịch đã được sắp xếp như sau; lịch thực tế do Prometheus quản lý và **không bảo đảm các tick trùng đúng những mốc này**:

```text
Thời gian tương đối:
      0s      15s      30s      45s      60s      75s

Scrape:  S0-------S1-------S2-------S3-------S4-------S5---
         |< thời hạn tối đa 10s cho từng lần scrape >|

Eval:    E0----------------E1----------------E2---------
```

Một lần scrape bắt đầu ở mốc `30s` nhưng mất 8 giây để hoàn thành. Nếu rule đánh giá đúng tại `30s`, lần đánh giá đó có thể chỉ nhìn thấy dữ liệu đã có từ lần scrape trước, ví dụ `S1`. Sau khi `S2` hoàn thành, dữ liệu mới mới có thể được một evaluation tiếp theo nhìn thấy.

Điều này dẫn đến các kết luận:

- Không mặc định “scrape tại giây 30 → rule tại giây 30 sử dụng scrape ấy”.
- Độ trễ phát hiện thay đổi có thể gồm thời gian chờ đến lượt scrape, thời gian scrape diễn ra và thời gian chờ đến lượt rule evaluation.
- Trong lịch sử, chuỗi thời gian có timestamp riêng; biểu thức PromQL chọn mẫu theo thời điểm evaluation và các quy tắc lookback/staleness.
- Rules dùng nhiều series có thể kết hợp các mẫu mới nhất của những target được scrape không cùng lúc.

Một hệ thống có `scrape_interval=15s` và `evaluation_interval=30s` có thể hoạt động hoàn toàn hợp lý. Không có yêu cầu kỹ thuật tổng quát phải đặt hai giá trị bằng nhau, hoặc để chúng luôn khớp ranh giới thời gian.

## 8. Tương tác với cảnh báo có for: 2m

Xét rule:

```yaml
- alert: ExporterDown
  expr: up{job="node-exporter"} == 0
  for: 2m
```

Giả sử nhóm rules đánh giá mỗi `30s`. Khi `up==0` xuất hiện lần đầu trong một evaluation, alert bước vào trạng thái **pending**. Nếu điều kiện tiếp tục đúng ở các lần evaluation kế tiếp đủ 2 phút tính từ lần đầu pending, alert chuyển thành **firing** tại một evaluation tick phù hợp.

| Thời điểm minh họa | Kết quả biểu thức | Trạng thái |
| --- | --- | --- |
| `t=0s` | Lần đầu thấy `up==0` | Pending |
| `t=30s` | Vẫn đúng | Pending |
| `t=60s` | Vẫn đúng | Pending |
| `t=90s` | Vẫn đúng | Pending |
| `t=120s` | Vẫn đúng | Firing, nếu tiến trình đánh giá diễn ra đúng lịch |
| Sau đó | Biểu thức không còn trả series cảnh báo | Thường chuyển inactive, tùy các tùy chọn rule |

Bảng giả định mốc evaluation đều, không có lỗi hoặc trễ. Trong thực tế, firing có thể đến trễ hơn do sự thay đổi cần được một lần scrape nhận thấy trước và thời điểm đánh giá không đồng pha. Nếu điều kiện phục hồi trong lúc chờ và evaluation thấy nó không còn đúng, thời gian pending có thể bị đặt lại.

**Không nên diễn giải `for: 2m` là “hai phút kể từ khi exporter thực sự ngừng phục vụ”.** Đó là khoảng duy trì điều kiện được hệ thống **quan sát tại các lần evaluation**.

### 8.1. Vì sao evaluation_interval quá lớn gây chậm cảnh báo?

Nếu rules chỉ đánh giá mỗi 5 phút, một lỗi scrape xuất hiện ngay sau evaluation có thể không được rule nhìn thấy cho đến lần đánh giá tiếp theo. Đặt `for: 2m` lúc này không giúp cảnh báo phát ra sau hai phút kể từ sự cố.

Ngược lại, giảm `evaluation_interval` xuống 1 giây trong khi scrape mỗi 60 giây có thể tạo nhiều lần đánh giá trên cùng dữ liệu, tốn CPU mà không tăng tốc độ phát hiện **dữ liệu mới**.

Điều chỉnh chu kỳ đánh giá theo mục tiêu phát hiện sự cố, tần suất dữ liệu mới, thời gian chạy rules và chi phí tính toán.

## 9. Liên hệ với PromQL: rate(), increase() và cửa sổ quan sát

`scrape_interval` không phải là khoảng cửa sổ của `rate()`. Ví dụ:

```promql
rate(http_requests_total{job="checkout-api"}[5m])
```

- `scrape_interval=15s`: một cửa sổ 5 phút thông thường có khoảng 20 điểm mẫu nếu scrape ổn định.
- `scrape_interval=60s`: cùng cửa sổ chỉ có khoảng 5 điểm mẫu.
- `evaluation_interval=30s`: nếu biểu thức này nằm trong rule group mặc định, Prometheus tính lại `rate` mỗi 30 giây.
- `scrape_timeout=10s`: nếu một số lần scrape thất bại, cửa sổ có thể có ít mẫu thực tế hơn.

Các con số mẫu trên chỉ là ước lượng vì thời điểm cửa sổ bắt đầu/kết thúc và kết quả scrape ảnh hưởng số điểm thực có.

### 9.1. Ít nhất hai mẫu, nhưng thực tế nên có nhiều hơn

`rate()` cần đủ mẫu counter trong range để ước lượng độ dốc. Nếu cửa sổ quá ngắn so với chu kỳ scrape hoặc thường xuyên thiếu mẫu, truy vấn có thể không có kết quả hay kết quả biến động.

Ví dụ không nên xem là cấu hình ổn định để tính rate:

```yaml
global:
  scrape_interval: 1m
```

```promql
rate(http_requests_total[30s])
```

Với scrape mỗi phút, cửa sổ 30 giây thường chứa không quá một mẫu và không đủ cho `rate`.

Một quy tắc thực hành phổ biến là bắt đầu với range khoảng **ít nhất bốn lần scrape interval** cho rate trên counter, rồi điều chỉnh theo lưu lượng, mức nhiễu, yêu cầu phát hiện nhanh và số lần scrape có thể bị thiếu. Đây là hướng dẫn thiết kế, không phải ràng buộc cú pháp PromQL.

### 9.2. evaluation_interval không điều khiển cửa sổ rate

Một recording rule có:

```yaml
- record: job:http_requests:rate5m
  expr: sum by (job) (rate(http_requests_total[5m]))
```

Nếu rule chạy mỗi 30 giây, mỗi lần vẫn tính `rate` từ **cửa sổ 5 phút**, chỉ khác thời điểm kết thúc cửa sổ. Đổi `evaluation_interval` từ `30s` sang `1m` làm thay đổi tần suất **ghi kết quả recording**, không làm `[5m]` tự đổi thành `[1m]`.

### 9.3. Histogram cũng tuân theo quy tắc tương tự

Với classic histogram, p95 qua các instance:

```promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Nếu scrape bị timeout hoặc quá thưa, dữ liệu bucket trong khoảng sẽ ít hơn; ước lượng quantile có thể nhiễu hoặc không có kết quả. Đổi chu kỳ đánh giá rule sang nhanh hơn không khôi phục những bucket sample chưa được scrape.

## 10. Lookback, staleness và sự khác nhau giữa thiếu dữ liệu với target lỗi

Trong truy vấn instant vector, Prometheus thường chọn mẫu gần nhất không vượt thời điểm truy vấn và nằm trong giới hạn lookback (mặc định khoảng 5 phút), đồng thời áp dụng cơ chế staleness. Vì vậy, khi rule đánh giá ở mốc chưa có sample mới, nó có thể đọc sample trước đó.

Nhưng cần phân biệt:

| Tình huống | Dấu hiệu thường thấy | Ý nghĩa |
| --- | --- | --- |
| Target còn active, lần scrape gần nhất thành công | `up=1` | Endpoint được scrape thành công lần gần nhất |
| Target còn active, scrape timeout/lỗi | `up=0` | Lần scrape thất bại; có thể thiếu sample exporter |
| Target bị loại khỏi discovery hoặc không còn được scrape | Series `up` có thể stale và biến mất khỏi instant query | Không mặc nhiên phát sinh `up=0` cho target đã mất |
| Chưa đủ mẫu trong range để tính rate | `rate(...)` rỗng cho một số series | Cửa sổ quá ngắn, mới khởi chạy hoặc có khoảng thiếu dữ liệu |

Một alert:

```promql
up == 0
```

chỉ phát hiện các series `up` hiện có và mang giá trị `0`. Nó không phát hiện mọi target **được kỳ vọng phải tồn tại** nhưng đã biến mất.

Để phát hiện thiếu toàn bộ job:

```promql
absent(up{job="checkout-api"})
```

Biểu thức `absent` chỉ phát hiện không có **bất kỳ** series nào khớp job ấy. Nếu job còn một số target nhưng đã mất một replica quan trọng, cần so sánh số lượng/định danh target với nguồn inventory kỳ vọng hoặc tín hiệu độc lập phù hợp.

Điều này liên quan tới ba tham số: scrape nhanh không thể đo một target mà discovery đã loại bỏ; evaluation nhanh không thể báo lỗi nếu biểu thức không có tín hiệu về đối tượng thiếu.

## 11. Tính gần đúng chi phí khi thay đổi chu kỳ scrape

Giả sử một Prometheus thu thập:

- `T = 600` target.
- Mỗi target trả trung bình `M = 300` sample trong một lần scrape.
- Chưa tính series churn, sample bị drop, lỗi scrape, metric scrape tự sinh và quá trình nén/compaction.

Công thức ước lượng tải theo giây:

```text
scrapes_per_second ≈ T / scrape_interval_seconds

samples_per_second ≈
    (T × samples_per_scrape) / scrape_interval_seconds
```

Với `scrape_interval=15s`:

```text
600 / 15 = 40 lần scrape/giây
40 × 300 = 12.000 sample/giây
```

Với `scrape_interval=60s`:

```text
600 / 60 = 10 lần scrape/giây
10 × 300 = 3.000 sample/giây
```

Đây là **trung bình theo thời gian**, không phải yêu cầu số lượng request được khởi chạy đồng loạt mỗi giây. Prometheus có thể phân bổ pha thực thi giữa các target.

| Scrape interval | Scrapes/phút ước tính | Sample/phút ước tính | Nhận xét |
| --- | ---: | ---: | --- |
| `15s` | 2.400 | 720.000 | Độ phân giải cao hơn, ingest nhiều hơn |
| `30s` | 1.200 | 360.000 | Cân bằng tương đối |
| `60s` | 600 | 180.000 | Tải thấp hơn, dữ liệu thưa hơn |

Thời gian lưu TSDB, số series và nhãn vẫn rất quan trọng. `scrape_interval` giảm **số sample theo thời gian**, nhưng không tự giảm số labelset/cardinality nếu exporter vẫn tạo nhiều series mang `request_id`, `user_id` hay URL động.

### 11.1. Chi phí riêng của evaluation_interval

Giả sử có 40 rule groups và mỗi nhóm tốn khoảng 200 ms CPU wall-time để đánh giá, nhưng thực tế chi phí thay đổi theo truy vấn, số series và khả năng chạy song song.

- Nếu tất cả nhóm đánh giá mỗi 60 giây, tổng số lượt đánh giá theo phút khoảng 40.
- Nếu đánh giá mỗi 15 giây, tổng số lượt đánh giá theo phút khoảng 160.

Tăng tần suất đánh giá không làm tăng sample scrape, nhưng có thể tăng **CPU/query load** và số sample recording rules ghi ra. Với rules có truy vấn đắt trên hàng trăm nghìn series, tải này có thể lớn dù scrape_interval không đổi.

### 11.2. Timeout và năng lực xử lý song song

Một target phản hồi chậm giữ tài nguyên scrape lâu hơn. Nếu nhiều target chậm cùng lúc, số HTTP requests đang thực hiện có thể tăng. `scrape_timeout` giới hạn mỗi lần scrape, nhưng đặt timeout rất dài không cải thiện exporter đang quá tải. Cần xem cả kích thước endpoint, số series, tốc độ xử lý request và đường mạng.

## 12. Chọn tham số theo loại workload

Không có bộ ba giá trị tối ưu cho mọi target. Bảng sau là **điểm khởi đầu để thử nghiệm**, không phải ngưỡng tiêu chuẩn:

| Workload | Scrape | Timeout | Rule evaluation | Lý do |
| --- | --- | --- | --- | --- |
| Hạ tầng cần phát hiện nhanh | `15s` | `5s–10s` | `15s–30s` | Có thêm điểm mẫu và kiểm tra trạng thái thường xuyên |
| Ứng dụng API thông thường | `15s–30s` | `10s` nếu exporter đáp ứng | `30s` | Phù hợp dashboard latency, throughput và cảnh báo |
| Job ít biến động, số target lớn | `60s` hoặc lâu hơn theo yêu cầu | `10s–20s`, không vượt interval | `1m` hoặc riêng theo rules | Giảm tải scrape khi không cần độ phân giải cao |
| Recording rule tổng hợp dài hạn | Phụ thuộc dữ liệu đầu vào | Phụ thuộc target | `1m–5m` tùy nhu cầu | Tránh tính lại phép tổng hợp đắt quá thường xuyên |

Khi chọn, hỏi lần lượt:

1. **Mức độ trễ phát hiện có thể chấp nhận là bao nhiêu?** Từ sự cố → lần scrape nhìn thấy → lần evaluation tiếp theo → `for` nếu có.
2. **Metric thay đổi nhanh đến đâu?** Gauge thay đổi thoáng qua có thể bị bỏ sót nếu scrape quá thưa; counter cho phép tính tốc độ trên cửa sổ hợp lý.
3. **Exporter thực sự mất bao lâu để scrape?** Đo trước khi quyết định timeout.
4. **Có bao nhiêu target/series?** Ước tính tải ingest và ảnh hưởng remote write.
5. **Rule nào cần nhanh, rule nào đắt?** Dùng `group.interval` cho nhóm có yêu cầu khác nhau.
6. **Cửa sổ PromQL có đủ sample không?** Chọn khoảng `[5m]`, `[1h]`... phù hợp với scrape interval và độ ổn định.
7. **Có dấu hiệu cardinality cao?** Tối ưu nhãn và số sample mỗi target trước khi chỉ giảm nhịp scrape để che quá tải.

## 13. Ví dụ cấu hình nhiều job với lịch khác nhau

Giả sử một Prometheus thu thập chính nó, một ứng dụng web và một batch exporter ít thay đổi:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: checkout-api
    # Kế thừa scrape_interval=30s, scrape_timeout=10s.
    static_configs:
      - targets:
          - "checkout-01.internal:8080"
          - "checkout-02.internal:8080"

  - job_name: batch-exporter
    scrape_interval: 2m
    scrape_timeout: 20s
    static_configs:
      - targets: ["batch.internal:9101"]
```

Kết quả:

| Job | Scrape interval hiệu lực | Timeout hiệu lực |
| --- | --- | --- |
| `prometheus` | `15s` | `5s` |
| `checkout-api` | `30s` (global) | `10s` (global) |
| `batch-exporter` | `2m` | `20s` |

`evaluation_interval=30s` vẫn là cấu hình **cho rule groups mặc định của Prometheus**, chứ không tự động biến thành thời gian scrape của từng job.

Nếu chưa có exporters trên các địa chỉ minh họa, chúng sẽ không scrape thành công; để thử cài đặt thật, hãy thay bằng các endpoint `/metrics` có thể truy cập từ máy chạy Prometheus. Khi cấu hình target `checkout-api` trên HTTPS hoặc đường dẫn khác `/metrics`, cần bổ sung `scheme`, `metrics_path`, xác thực/TLS phù hợp.

### 13.1. Một rule group riêng cho batch

Nếu chỉ cần đánh giá tín hiệu batch mỗi hai phút, có thể tạo group:

```yaml
groups:
  - name: batch-checks
    interval: 2m
    rules:
      - alert: BatchScrapeDown
        expr: up{job="batch-exporter"} == 0
        for: 4m
```

Nhóm này kiểm tra định kỳ theo `2m`, nhưng mỗi evaluation vẫn chỉ nhìn thấy dữ liệu đã scrape. Một batch exporter được scrape mỗi `2m` và rule đánh giá mỗi `2m` có thể khiến phát hiện lỗi chậm đáng kể. Nếu job này cần cảnh báo sớm, hãy thiết kế lại cả chu kỳ scrape, group interval và `for` theo yêu cầu.

## 14. Kiểm tra cấu hình và theo dõi vận hành thực tế

### 14.1. Kiểm tra trước khi áp dụng

Sau khi lưu `prometheus.yml`:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Nếu tệp rules nằm ngoài cấu hình và cần kiểm tra riêng:

```bash
promtool check rules /etc/prometheus/rules/availability.yml
```

Nếu `scrape_timeout` vượt `scrape_interval` trong một job, Prometheus sẽ từ chối cấu hình không hợp lệ. Kiểm tra trước khi reload tránh gây lỗi và giúp xem nhanh đường dẫn, cú pháp YAML, tên job và rule.

Sau khi xác minh, reload qua cơ chế được quản lý (ví dụ `SIGHUP` hoặc HTTP `POST /-/reload` khi đã bật `--web.enable-lifecycle` và kiểm soát quyền truy cập), rồi xem log nạp cấu hình và trạng thái thực tế. Không mặc định chỉ sửa file là tiến trình tự nhận cấu hình mới.

### 14.2. Xem Targets và truy vấn các metric scrape

Mở trang **Status → Targets** (tên vị trí có thể thay đổi theo phiên bản). Chọn job đang điều tra và quan sát:

- URL scrape, labels `job` và `instance`.
- Trạng thái `UP` / `DOWN`, thời gian scrape gần nhất.
- Lỗi gần nhất, ví dụ timeout hoặc lỗi parse/HTTP.
- Thời gian thực hiện scrape và số sample, tùy giao diện.

Truy vấn:

```promql
up{job="checkout-api"}
```

```promql
scrape_duration_seconds{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
max_over_time(scrape_duration_seconds{job="checkout-api"}[10m])
```

Ý nghĩa: `up` cho biết kết quả scrape gần nhất; `scrape_duration_seconds` theo dõi thời gian scrape; `scrape_samples_scraped` hỗ trợ tìm endpoint tăng kích thước response. Lệnh `max_over_time` xem thời gian scrape lớn nhất trong cửa sổ 10 phút cho từng series, hữu ích trước khi quyết định timeout.

Nếu scrape thất bại liên tục, xem log và lỗi cụ thể trong Targets; không kết luận tất cả lỗi `up=0` đều do timeout.

### 14.3. Theo dõi lịch rule evaluation

Prometheus xuất metric tự giám sát thời gian chạy và trạng thái rule groups; tên và chi tiết có thể thay đổi theo phiên bản. Những metric thường hữu ích gồm:

- `prometheus_rule_group_last_duration_seconds`: thời gian thực thi lần đánh giá gần nhất của một rule group.
- `prometheus_rule_group_interval_seconds`: chu kỳ đã cấu hình cho nhóm.
- `prometheus_rule_evaluation_failures_total`: lỗi đánh giá rules.

Ví dụ một phép kiểm tra tỷ lệ thời gian thực thi so với khoảng lịch:

```promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
```

Nếu tỷ lệ tiến gần hoặc vượt `1` trong thời gian dài, nhóm rule có nguy cơ không kịp nhịp dự kiến. Kiểm tra thêm logs, số series nguồn, truy vấn đắt và khả năng chạy song song. Dữ liệu metric và labels thực tế phụ thuộc phiên bản đang chạy; hãy xác minh trên endpoint self-monitoring trước khi sử dụng cho alert chính thức.

### 14.4. Độ trễ query Grafana là vấn đề riêng

Một dashboard có thể refresh mỗi 10 giây dù Prometheus scrape 30 giây và rules đánh giá mỗi 1 phút. Khi đó dashboard có thể hiển thị cùng điểm scrape hoặc cùng giá trị recording rule ở nhiều lần refresh.

Giảm Grafana refresh interval không làm Prometheus thu thập thêm sample. Nếu dashboard cần dữ liệu gần thời gian thực hơn, đánh giá lại yêu cầu thực tế và tham số scrape/rule, đồng thời cân nhắc chi phí query Grafana.

## 15. Phân tích các cấu hình sai điển hình

| Hiện tượng | Nguyên nhân hoặc cơ chế | Hướng khắc phục |
| --- | --- | --- |
| `promtool` báo timeout vượt interval | `scrape_timeout` lớn hơn `scrape_interval` hiệu lực | Điều chỉnh timeout/interval ở đúng cấp `global` hoặc job |
| Target hay `DOWN` do `context deadline exceeded` | Timeout không đủ, exporter chậm hoặc mạng có vấn đề | Xem lỗi Targets, `scrape_duration_seconds`, tối ưu exporter/network |
| `rate(counter[30s])` không có kết quả | Scrape mỗi `1m`, cửa sổ quá ngắn | Tăng range hoặc giảm scrape interval khi thực sự cần |
| Alert `for: 1m` vẫn kích hoạt chậm | Rule group đánh giá quá thưa hoặc sự cố được scrape nhìn thấy muộn | Xem cả scrape interval, rule group interval và `for` |
| CPU Prometheus tăng khi giảm evaluation | Rules đắt được tính lại nhiều lần | Tối ưu PromQL, recording rules và group interval |
| TSDB/remote write tăng sau khi giảm scrape | Số sample trên đơn vị thời gian tăng | Ước tính chi phí, tăng interval nếu phù hợp và tối ưu metric/nhãn |
| Dashboard cứ lặp lại giá trị cũ | Refresh thường xuyên hơn scrape/rule | Điều chỉnh expectations, refresh hoặc chu kỳ dữ liệu |
| `up==0` không báo một replica đã biến mất | Target không còn trong discovery, không có series `up=0` | Bổ sung kiểm tra số lượng/định danh target kỳ vọng |
| Rules tính trên mẫu không mới như mong đợi | Lịch scrape và evaluation độc lập, scrape mất thời gian | Quan sát timestamp/sample, thời gian scrape và rule schedule |
| Đặt timeout dài nhưng vẫn lỗi | Vấn đề gốc là exporter/metric cardinality/network | Tìm nguyên nhân chậm thay vì chỉ tăng timeout |

### 15.1. Một quy trình chẩn đoán ngắn

Khi alert báo lỗi scrape nhưng dashboard vẫn còn các điểm dữ liệu cũ:

1. Kiểm tra `up` và thông báo lỗi trong Targets.
2. Đối chiếu `scrape_interval` và `scrape_timeout` hiệu lực của job.
3. Xem `scrape_duration_seconds` và kích thước/số series do exporter xuất.
4. Kiểm tra biểu thức PromQL dùng range bao nhiêu và có đủ mẫu không.
5. Kiểm tra `evaluation_interval` hoặc `group.interval` của alert cùng thời gian `for`.
6. Xác minh rule evaluation có thực hiện đúng lịch và không báo lỗi.
7. Nếu nghi thiếu target, kiểm tra danh sách active targets và discovery thay vì chỉ dùng `up==0`.

## 16. Bài thực hành: quan sát độc lập ba “đồng hồ”

Bài này có thể chạy trên một Prometheus cục bộ đã tự scrape chính nó, với endpoint `127.0.0.1:9090/metrics`.

### 16.1. Cấu hình xuất phát

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Kiểm tra `promtool check config`, chạy/reload Prometheus theo phương thức đang dùng. Chờ có một số lần scrape thành công, rồi xem:

```promql
up{job="prometheus"}
```

```promql
scrape_duration_seconds{job="prometheus"}
```

```promql
count_over_time(up{job="prometheus"}[2m])
```

Trong cửa sổ đủ dài, lệnh cuối cho biết số mẫu `up` có trong hai phút gần nhất. Với scrape `15s` ổn định, có thể thấy xấp xỉ tám mẫu, nhưng con số phụ thuộc điểm đánh giá và các lần scrape thực tế.

### 16.2. Thử thay đổi một tham số mỗi lần

Thực hiện trong môi trường thực hành, không làm gián đoạn monitoring production:

1. Giữ timeout và evaluation, đổi `scrape_interval` từ `15s` sang `30s`. Kiểm tra số mẫu `up` trong hai phút và số request scrape.
2. Giữ scrape `30s`, đổi `evaluation_interval` từ `30s` thành `15s`. Nếu chưa có rules, bạn sẽ không thấy tác dụng trực tiếp lên chuỗi `up`; hãy thêm một recording rule hợp lệ trong môi trường thử để quan sát tần suất kết quả recording.
3. Thử cấu hình `scrape_interval=15s`, `scrape_timeout=20s` bằng `promtool check config` mà **không reload** cấu hình lỗi. Quan sát kết quả kiểm tra và khôi phục cấu hình hợp lệ.
4. Với một exporter thử nghiệm có thể kiểm soát thời gian phản hồi, quan sát tình huống thời gian trả metrics vượt `scrape_timeout` và đối chiếu `up` với thông báo lỗi.
5. Nếu dùng alert có `for`, đo thời gian từ lần đánh giá đầu tiên cho kết quả đúng cho tới trạng thái firing, đồng thời ghi lại `group.interval`.

Sau mỗi lần sửa, xác minh lại bằng `promtool` và nạp cấu hình trước khi đánh giá hành vi thực tế. Chỉ thay file cấu hình trên đĩa chưa có nghĩa Prometheus đang sử dụng giá trị mới.

### 16.3. Câu hỏi tự đánh giá

**Câu 1.** Với `scrape_interval=30s` và `scrape_timeout=40s`, cấu hình có hợp lệ không?

*Đáp án:* Không. Timeout lớn hơn interval hiệu lực của job.

**Câu 2.** Prometheus scrape một target mỗi 60 giây, nhưng rule group đánh giá mỗi 10 giây. Điều đó có tạo sáu điểm scrape mỗi phút không?

*Đáp án:* Không. Rule chỉ truy vấn dữ liệu đã có; scrape vẫn theo 60 giây.

**Câu 3.** `rate(http_requests_total[20s])` không có kết quả ổn định khi scrape `30s`. Cần kiểm tra gì?

*Đáp án:* Range quá ngắn, thường không đủ hai mẫu; dùng cửa sổ dài hơn, kiểm tra thiếu scrape và cân nhắc chu kỳ thu thập theo nhu cầu.

**Câu 4.** Alert `up==0` đặt `for: 3m` và evaluation 1 phút. Tại sao không thể hứa nó firing đúng 3 phút sau sự cố thật?

*Đáp án:* Cần có scrape phát hiện lỗi, evaluation nhìn thấy điều kiện, rồi điều kiện duy trì đủ `for` trên các tick; các lịch không đồng pha và có thể trễ.

**Câu 5.** Cùng số target và series, khi giảm `scrape_interval` từ `60s` xuống `15s` thì ingest rate theo lý thuyết thay đổi thế nào?

*Đáp án:* Tăng xấp xỉ bốn lần, nếu các yếu tố khác và số sample mỗi scrape không đổi.

**Câu 6.** Khi muốn giảm cardinality do nhãn `request_id`, chỉ tăng `scrape_interval` có đủ không?

*Đáp án:* Không. Nó có thể giảm sample rate nhưng không loại bỏ số labelset khác nhau và churn do instrumentation; cần sửa thiết kế metric/nhãn.

## 17. Những điểm cần ghi nhớ

- **`scrape_interval`** quyết định tần suất bắt đầu thu thập; **`scrape_timeout`** giới hạn thời gian một lần thu thập; **`evaluation_interval`** quyết định tần suất mặc định đánh giá rule groups.
- **`scrape_timeout ≤ scrape_interval`** là ràng buộc bắt buộc theo cấu hình job hiệu lực. Dùng `promtool check config` để phát hiện sai trước khi áp dụng.
- Các lịch scrape và evaluation hoạt động độc lập. Một rule có thể nhìn thấy sample cũ nếu lần scrape mới chưa hoàn tất.
- **`for` của alert là khoảng duy trì điều kiện được đánh giá**, không phải độ trễ cố định tính từ sự cố ngoài đời thực.
- Range `[5m]` trong `rate()` quyết định cửa sổ tính toán; đổi evaluation interval không làm cửa sổ này tự thay đổi.
- Scrape nhanh tăng độ phân giải nhưng cũng tăng số sample, tải exporter, Prometheus, TSDB và remote write. Evaluation nhanh tăng số lượt truy vấn/rule, đôi khi trên cùng dữ liệu.
- Khi tuning, phải đo **tốc độ scrape, duration, số sample, tốc độ tạo series, thời gian đánh giá rules và mục tiêu cảnh báo**. Thiết kế nhãn/cardinality vẫn là một quyết định độc lập và quan trọng.
- Sự cố target biến mất khỏi discovery cần kiểm tra sự hiện diện; chỉ `up==0` chưa bao phủ mọi trường hợp.

### Tài liệu tham khảo

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): các trường `global`, `scrape_config`, timeout và chu kỳ scrape.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): nhóm rule và trường `interval`.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for` và trạng thái alert.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range query, lookback và staleness.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `count_over_time` và các hàm liên quan.
- [Prometheus — Best practices: Instrumentation](https://prometheus.io/docs/practices/instrumentation/): cách thiết kế metrics và cân nhắc nhãn.
