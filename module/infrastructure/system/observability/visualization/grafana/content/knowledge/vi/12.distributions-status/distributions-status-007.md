# Dùng Status history cho trạng thái tại từng thời điểm quan sát

## 1. Đặt vấn đề: cần thấy trạng thái **ở mỗi lần quan sát**, không chỉ giá trị hiện tại

Trong một ca trực vận hành dịch vụ `checkout`, panel Stat cho biết `up=1` ở thời điểm gần nhất. Tuy nhiên, người trực còn muốn biết: **“Trong 30 phút vừa qua, đã có lần nào việc thu thập dữ liệu thất bại không, và thất bại xuất hiện ở target nào?”** Một con số “1” gần hiện tại không trả lời được câu hỏi về lịch sử.

Biểu đồ đường Time series có thể cho thấy chuỗi 0/1, nhưng khi nhiều target cùng xuất hiện, rất khó đọc nhanh hàng nào chuyển trạng thái. **Status history** của Grafana giải quyết nhu cầu này bằng cách đặt **mỗi field/series trên một hàng** và biểu diễn các **giá trị tại từng thời điểm quan sát** thành những ô trạng thái có màu. Nhìn dọc trục thời gian, người học thấy chuỗi lần quan sát và dễ khoanh vùng những thời điểm bất thường.

Bài học thuộc chương **Phân bố và trạng thái** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module tập trung thiết kế dashboards Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; kết hợp Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning nhằm phân tích sự cố hệ thống.

Ở đây, trọng tâm là **dùng Status history đúng nghĩa: trạng thái được ghi nhận tại từng điểm thời gian**, cách chuẩn bị dữ liệu, cấu hình màu/nhãn, đọc khoảng trống và chuyển từ một ô bất thường sang bằng chứng liên quan.

Sau khi học, bạn có thể:

1. Phân biệt **Status history** với **State timeline**, Time series và Stat.
2. Chuẩn bị dữ liệu dạng `time + series/field + giá trị trạng thái` từ nguồn phù hợp.
3. Đọc đúng tín hiệu nhị phân 0/1, nhiều trạng thái và trường hợp thiếu dữ liệu.
4. Cấu hình Value mappings, thresholds, colors, row labels, tooltip và mật độ hiển thị.
5. Điều tra trạng thái bất thường bằng Explore, Loki logs và Tempo traces mà không đánh mất mốc thời gian.
6. Giải thích giới hạn về sampling, retention, thứ tự, cardinality và quy tắc tổng hợp theo service.

> **Mấu chốt:** Một ô trạng thái đại diện cho **giá trị dữ liệu mà query trả về tại một thời điểm đánh giá**. Việc hai ô liên tiếp cùng màu **không tự chứng minh** hệ thống giữ nguyên trạng thái trong từng mili giây giữa chúng.

## 2. Status history hiển thị điều gì?

Giả sử một phép kiểm tra hệ thống trả ba mã:

| Mã minh họa | Trạng thái | Diễn giải |
| ---: | --- | --- |
| `0` | DOWN | Phép kiểm tra báo không đạt tại thời điểm quan sát |
| `1` | HEALTHY | Phép kiểm tra báo đạt tại thời điểm quan sát |
| `2` | DEGRADED | Phép kiểm tra báo suy giảm, nhưng chưa thất bại hoàn toàn |

Mã `0/1/2` là **quy ước minh họa cho metric trạng thái nhiều mức**; không phải định nghĩa mặc định của metric Prometheus `up`. Với `up` thực tế, ý nghĩa thông thường chỉ có **0 = scrape thất bại** và **1 = scrape thành công**, không có trạng thái `2`.

Giả sử mỗi phút có một quan sát:

| Time | checkout | payment | catalog |
| --- | ---: | ---: | ---: |
| 10:00 | 1 | 1 | 1 |
| 10:01 | 1 | 2 | 1 |
| 10:02 | 0 | 2 | null |
| 10:03 | 0 | 1 | 1 |
| 10:04 | 1 | 1 | 1 |
| 10:05 | 1 | 1 | 1 |

Status history có thể thể hiện thành ba hàng, mỗi hàng gồm những ô tương ứng các thời điểm:

```text
            10:00  10:01  10:02  10:03  10:04  10:05
checkout      OK     OK    DOWN   DOWN    OK     OK
payment       OK     WARN  WARN    OK     OK     OK
catalog       OK     OK     --     OK     OK     OK
```

Trong ví dụ, `catalog` thiếu quan sát ở 10:02; dấu `--` có nghĩa **thiếu giá trị**, không phải trạng thái HEALTHY hoặc DOWN. Cách Grafana thể hiện ô thiếu (trống, gap, màu đặc biệt) còn phụ thuộc dữ liệu và cấu hình của phiên bản đang dùng.

### 2.1. Cấu trúc đầu vào tối thiểu

Một bảng kiểu “mỗi service là một cột số” có thể chứa:

- **Time**: các timestamp có thứ tự.
- **Numeric field/series**: giá trị trạng thái ở các thời điểm.
- **Labels**: `service`, `environment`, `instance` khi cần phân biệt các hàng.

Một data source query dạng time series trả **một series trên mỗi đối tượng** là đầu vào tự nhiên. Nếu dữ liệu là bảng sự kiện “mỗi hàng = một lần đổi trạng thái”, phải xem xét cách chuyển đổi thành chuỗi quan sát và mục tiêu thực tế; không nên mặc định Status history sẽ suy ra thời gian duy trì trạng thái từ bản ghi sự kiện.

### 2.2. Trục X và hàng trạng thái

- **Trục X**: thời gian quan sát của kết quả query, bị ảnh hưởng bởi dashboard time range và query step.
- **Một hàng**: thường ứng với một field hoặc một series được Grafana nhận diện.
- **Một ô**: giá trị tại một thời điểm đánh giá, được format/mapping thành tên và màu.
- **Tooltip**: nơi kiểm tra giá trị gốc, tên series và timestamp khi được hỗ trợ.
- **Legend và tên hàng**: giúp phân biệt target hoặc service, đặc biệt khi nhiều series.

Không đánh đồng chiều rộng ô vẽ với **thời lượng thực tế** của trạng thái nếu nguồn chỉ cung cấp các mẫu rời rạc.

## 3. Phân biệt Status history, State timeline, Time series và Stat

Đây là lựa chọn quan trọng nhất của bài. Hai visualization đầu đều dùng màu cho trạng thái theo thời gian, nhưng mô hình trình bày khác nhau.

| Visualization | Đặc điểm | Câu hỏi phù hợp |
| --- | --- | --- |
| **Status history** | Hiển thị các **trạng thái rời rạc tại từng thời điểm quan sát**, thường là từng ô liên tiếp | “Mỗi lần kiểm tra target trả trạng thái gì? Có mẫu nào thất bại?” |
| **State timeline** | Trình bày các **giai đoạn/trạng thái dọc thời gian**, có thể nối các giá trị liên tiếp giống nhau thành vùng liên tục theo tùy chọn | “Một thiết bị hoặc tiến trình đã ở trạng thái X trong khoảng nào?” |
| **Time series** | Vẽ số theo thời gian bằng đường/điểm/cột | “Error rate, p95 latency, RPS thay đổi thế nào?” |
| **Stat** | Tóm tắt một hoặc vài giá trị đại diện | “Trạng thái mới nhất là gì?” |
| **Table** | Liệt kê các bản ghi/fields kèm ngữ cảnh | “Lần kiểm tra nào thất bại, lúc nào, với thông điệp gì?” |

**Khác biệt nổi bật:** Trong mô hình phổ biến của Grafana, **Status history không gộp những giá trị giống nhau liên tiếp thành một vùng trạng thái liền mạch** như State timeline có thể làm; nó chú trọng **các mẫu quan sát riêng**. Hành vi chi tiết về gaps, độ rộng ô và tùy chọn hiển thị phụ thuộc phiên bản và loại dữ liệu, nên cần kiểm chứng bằng bảng dữ liệu.

### 3.1. Ví dụ cùng dữ liệu nhưng câu hỏi khác nhau

Với checkout có các mẫu:

```text
10:00  OK
10:01  OK
10:02  DOWN
10:03  DOWN
10:04  OK
```

Status history giúp thấy **hai lần đo xuống trạng thái DOWN** tại 10:02 và 10:03. Nếu dùng State timeline với dữ liệu trạng thái thích hợp, người dùng có thể nhìn được một **đoạn DOWN**. Nhưng nếu nguồn chỉ đo mỗi phút, cả hai cách đều **không chứng minh thời điểm chính xác khi sự cố bắt đầu hoặc kết thúc** giữa các mẫu.

Ví dụ DOWN ở 10:02 và OK ở 10:04 không có nghĩa sự cố bắt đầu đúng 10:02 và kết thúc đúng 10:04. Hệ thống có thể đổi trạng thái giữa hai lần scrape. Để tìm thời điểm thực tế, cần logs, traces hoặc nguồn event chi tiết hơn.

### 3.2. Khi nào không nên dùng Status history?

- Cần so sánh **độ lớn liên tục** của latency từ 50 ms lên 500 ms: dùng Time series.
- Cần một **con số hiện tại nổi bật** cho tổng thể: dùng Stat hoặc Gauge, có xử lý dữ liệu cũ.
- Cần một **danh sách log đầy đủ có thông điệp**: dùng Logs hoặc Table.
- Cần đo **thời gian mỗi trạng thái kéo dài** từ các sự kiện bắt đầu/kết thúc đã được ghi đúng: State timeline hoặc xử lý duration theo định nghĩa rõ ràng có thể phù hợp hơn.
- Có hàng nghìn series/người dùng: không nên vẽ hàng nghìn rows trước khi lọc/topology; dùng cách tổng hợp hoặc phân trang theo mục tiêu điều tra.

## 4. Chọn trạng thái có ngữ nghĩa xác định từ nguồn

Giá trị trạng thái cần phản ánh **một phép đo hoặc quy tắc phân loại đã xác định**, không chỉ là màu trang trí.

### 4.1. Metric Prometheus `up`: trạng thái scrape

Query minh họa:

```promql
up{job="checkout", environment="prod"}
```

Đây là **metric Prometheus phổ biến**: tại một thời điểm, `up=1` nghĩa là Prometheus scrape target đó thành công; `up=0` nghĩa là scrape target thất bại. Nó **không chứng minh** ứng dụng đáp ứng SLO, HTTP 5xx thấp hay toàn bộ chức năng nghiệp vụ thành công.

Nếu query trả:

| Time | instance=checkout-01 | instance=checkout-02 |
| --- | ---: | ---: |
| 14:00 | 1 | 1 |
| 14:01 | 1 | 0 |
| 14:02 | 1 | 0 |
| 14:03 | 1 | 1 |

Status history hiển thị **checkout-02 có hai lần scrape thất bại**. Câu kết luận đúng là “Prometheus không thu thập được dữ liệu từ checkout-02 tại hai lần đánh giá đó”, không tự động là “toàn hệ thống checkout đã down”.

**Lưu ý về nhãn:** `environment` không tự tồn tại trong mọi thiết lập Prometheus; nó có thể là label do hạ tầng gắn. Nếu không có, dùng đúng nhãn thực tế trong Explore.

### 4.2. Metric `probe_success`: trạng thái phép thử chủ động

Nếu môi trường dùng **blackbox exporter** hoặc nguồn tương đương, có thể có:

```promql
probe_success{job="blackbox-checkout"}
```

Giá trị 1/0 phản ánh **thành công/thất bại của phép probe đã cấu hình**, không nhất thiết là tính sẵn sàng của mọi giao dịch người dùng. Ví dụ chỉ gọi `GET /health` có thể trả 200 trong khi `POST /checkout` gặp timeout tới hệ thống thanh toán.

Nên đặt tiêu đề theo điều đo thật:

- “Scrape status — checkout targets” cho `up`.
- “Health endpoint probe — checkout” cho `probe_success`.
- “Checkout SLO status” chỉ khi truy vấn thực sự mã hóa đúng chỉ số, phạm vi và ngưỡng SLO.

### 4.3. Metric trạng thái ứng dụng nhiều mức

Một số ứng dụng có thể phát ra gauge tự thiết kế như:

```text
app_health_state{
  service="checkout",
  environment="prod",
  instance="checkout-01"
} 2
```

Giả sử **hợp đồng metric của ứng dụng** quy định 0=DOWN, 1=HEALTHY, 2=DEGRADED. Đây chỉ là ví dụ; thứ tự 0/1/2 và ý nghĩa phải do **instrumentation** xác định. Nếu ứng dụng thực tế dùng 0=HEALTHY, 1=DEGRADED, 2=DOWN, mapping ngược sẽ biến dashboard thành nguồn thông tin sai.

Trước khi cấu hình colors, hãy xem documentation của phép đo hoặc kiểm tra code/instrumentation trong phạm vi quyền của nhóm. **Không suy ra semantic chỉ từ giá trị số**.

## 5. Chuẩn bị query dạng Range, không phải chỉ một mẫu Instant

Status history cần dữ liệu **có nhiều thời điểm** để hiển thị lịch sử. Trong một Prometheus data source query:

- **Range query** lấy các giá trị tại nhiều thời điểm đánh giá trong khoảng From/To, thích hợp cho Status history.
- **Instant query** chỉ đánh giá tại một thời điểm. Nó có thể chỉ cung cấp một mẫu cho mỗi series; không đủ để thấy chuỗi quan sát qua 30 phút.

### 5.1. Thiết lập thời gian của panel

Bắt đầu với khoảng `Last 30 minutes` hoặc khoảng **tuyệt đối** có sự cố đã biết. Một ví dụ minh họa:

```text
Dashboard range: 14:00–14:30 (múi giờ theo dashboard)
Query: up{job="checkout", environment="prod"}
Query type: Range
Step dự kiến: 1 phút
Rows: mỗi instance một hàng
```

Nếu `step=1m`, mỗi phút có một **thời điểm đánh giá query**. Tuy nhiên, **điểm đánh giá không đồng nghĩa một lần scrape mới đúng tại phút đó**. Prometheus có cơ chế chọn mẫu gần nhất phù hợp lookback, và các nguồn khác có logic khác. Cần phân biệt query evaluation cadence, scrape interval, thời gian mẫu thực và thời điểm sự cố thật.

### 5.2. Step, max data points và độ dày của ô

Giả sử dashboard hiển thị 6 giờ với độ phân giải 1 phút: khoảng 360 thời điểm đánh giá cho mỗi series. Nếu mở 7 ngày nhưng vẫn muốn hiển thị trên màn hình rộng 1.000 px, mỗi series có thể tạo quá nhiều ô nhỏ, khó đọc.

Các thông số cần chú ý:

| Thiết lập | Tác động | Rủi ro |
| --- | --- | --- |
| **Time range** | Khoảng thời gian quan sát | Quá rộng có thể che hiện tượng ngắn |
| **Query step/interval** | Khoảng giữa các thời điểm đánh giá | Có thể không bắt được thay đổi ngắn |
| **Max data points** | Gợi ý mức số điểm cho panel | Không phải giới hạn tuyệt đối số sự kiện ở nguồn |
| **Min interval** | Bước tối thiểu khi truy vấn/hiển thị | Nếu quá lớn, chi tiết ngắn có thể biến mất |
| **Scrape interval** | Chu kỳ thu thập metrics tại nguồn | Không trùng với chu kỳ đánh giá nếu cấu hình khác |
| **Retention** | Tuổi dữ liệu còn truy vấn được | Kéo time range không khôi phục dữ liệu đã xóa |

Một ô màu phủ rộng không nhất thiết là một lần kiểm tra kéo dài lâu; trong Status history, hãy đọc nó theo **mốc mẫu được hiển thị**.

### 5.3. Dùng khoảng tuyệt đối để tái hiện sự cố

Nếu người trực ca phát hiện hai ô DOWN lúc 14:01 và 14:02, hãy cố định khoảng như `14:00–14:05` cùng ngày/timezone để trao đổi với đồng nghiệp. Nếu người khác mở “Last 5 minutes” sau một giờ, dữ liệu sẽ khác. Trước khi chia sẻ liên kết, kiểm tra **From/To thực tế** và timezone.

## 6. Các bước dựng một Status history panel

**Mục tiêu:** hiển thị lịch sử scrape của các targets checkout trên từng hàng, 1=Scrape OK, 0=Scrape failed. Các bước nêu tên giao diện thường gặp; phiên bản và plugin có thể đổi vị trí tùy chọn.

### Bước 1 — Kiểm chứng nguồn trong Explore

Mở Explore → chọn đúng Prometheus data source → chọn một khoảng có dữ liệu → chạy:

```promql
up{job="checkout", environment="prod"}
```

Kiểm tra có series cho từng instance và giá trị 0/1. Nếu query không có dữ liệu, xem tên `job`/`environment`/quyền và nguồn thật trước khi tạo panel.

### Bước 2 — Tạo panel và chọn visualization

Mở dashboard → Add visualization hoặc Edit panel → chọn **Status history**. Trong query editor:

- Chọn đúng Prometheus data source.
- Dùng query `up{job="checkout", environment="prod"}` hoặc selector thực tế.
- Dùng **Range query**.
- Đặt time range có đủ các lần đánh giá để phân biệt ô trạng thái.

Không ép một panel chỉ có một số instant thành “lịch sử 30 phút” bằng cách đổi tên.

### Bước 3 — Giữ tên hàng phân biệt

Một job có nhiều instances, nên legend/field display name cần thể hiện **instance** (và service/namespace khi cần). Nếu mọi hàng đều mang tên “checkout”, người trực ca không biết target nào thất bại.

Tên hàng gợi ý:

```text
checkout-01 · prod
checkout-02 · prod
checkout-03 · prod
```

Nếu data source trả labels dài, dùng display name/legend format được plugin hỗ trợ để rút gọn nhưng **không loại mất thông tin phân biệt**. Kiểm tra hai instances có tên khác nhau trên bảng.

### Bước 4 — Đặt Value mappings

Tại field configuration/overrides, cấu hình mapping:

| Giá trị `up` | Nhãn hiển thị | Màu gợi ý |
| ---: | --- | --- |
| `1` | Scrape OK | Xanh |
| `0` | Scrape failed | Đỏ |
| `null` hoặc No data | Unknown / Missing | Xám/trung tính nếu có biểu diễn phù hợp |

Nên dùng **Value mappings** vì 0/1 mang ý nghĩa trạng thái rời rạc. Có thể dùng thresholds/Color scheme tùy phiên bản nhưng phải kiểm tra rằng màu cuối cùng khớp semantic.

**Tránh lỗi đảo chiều:** nếu bạn tái sử dụng mapping từ metric khác có 0=Healthy và 1=Unhealthy, nó sẽ **sai với `up`**.

### Bước 5 — Cấu hình giá trị hiển thị và kích thước

Status history có thể có các lựa chọn như **Show values** (Auto/Always/Never), **row height**, **line width**, **fill opacity** và các tùy chọn màu. Chúng là tùy chọn presentation, có thể khác theo phiên bản:

- Nếu khoảng thời gian dài và ô hẹp, chọn không hiển thị text trong từng ô để tránh chồng chữ.
- Nếu chỉ có 3–5 ô rộng, bật hiển thị nhãn trạng thái giúp dễ đọc.
- Đặt chiều cao hàng đủ để xem rõ màu và tên hàng.
- Đảm bảo tooltip/legend giúp truy xuất **giá trị gốc và timestamp**.
- Giữ màu và nhãn nhất quán giữa các dashboards.

**Không đặt chiều cao hoặc độ rộng ô như một cách suy ra thời lượng downtime** nếu metric chỉ cho biết thời điểm được quan sát.

### Bước 6 — Kiểm tra tương ứng ô ↔ thời gian ↔ giá trị

Chọn một ô đã biết có giá trị 0 trong Explore. Trên Status history, di chuột/xem tooltip để kiểm tra:

1. Tên series/target có khớp không?
2. Timestamp của ô có tương ứng khoảng đánh giá không?
3. Raw value có là 0 không?
4. Mapping có hiển thị “Scrape failed” đúng màu không?
5. Có ô bị mất/được vẽ liền gây hiểu nhầm không?

Nếu không tìm thấy giá trị 0 trong lab, không được tuyên bố đã kiểm thử tình huống failed; dùng một khoảng lịch sử có dữ liệu hoặc mô tả đây là tình huống giả định.

### Bước 7 — Save và xác minh

Lưu dashboard, tải lại, kiểm tra query, time range/step, mappings, màu và labels còn nguyên. Nếu dashboard được quản lý bằng **provisioning**, cập nhật nguồn dashboard JSON/YAML theo quy trình của nhóm; thay đổi UI có thể bị file cấu hình ghi đè khi đồng bộ.

## 7. Màu sắc, Value mappings và thresholds

### 7.1. State codes khác giá trị đo liên tục

Với trạng thái rời rạc 0/1/2, **Value mappings** thường rõ nghĩa hơn việc tô mọi số bằng một thang màu liên tục. Chúng giúp biến 0 thành “DOWN”, 1 thành “HEALTHY”, 2 thành “DEGRADED”, kèm màu khi phiên bản hỗ trợ.

Với một số đo liên tục như latency (seconds) hoặc error ratio (0–1), có thể:

1. Giữ nguyên giá trị và dùng thresholds để phân loại khi hiển thị.
2. **Hoặc tạo một series trạng thái riêng** bằng query/expression với ngưỡng được định nghĩa rõ, rồi dùng Value mappings.

Hai cách có ý nghĩa khác nhau. Trong cách 1, tooltip nên vẫn thể hiện số liệu gốc; trong cách 2, giá trị đã là một **mã trạng thái dẫn xuất**, phải ghi rõ quy tắc phân loại.

### 7.2. Ví dụ trạng thái ứng dụng ba mức

Giả sử `app_health_state` theo quy ước minh họa trả:

| Raw value | Text | Màu gợi ý | Chú giải |
| ---: | --- | --- | --- |
| 0 | DOWN | Đỏ | Phép kiểm tra thất bại |
| 1 | HEALTHY | Xanh | Phép kiểm tra đạt |
| 2 | DEGRADED | Cam | Đạt một phần/giảm chất lượng |
| Null / No data | UNKNOWN | Xám | Chưa có đủ dữ liệu |

Trạng thái `DEGRADED` không tự định nghĩa: cần mô tả trong instrumentation rằng nó đến từ p95 latency vượt ngưỡng, dependency timeout, error ratio hay một chính sách khác.

### 7.3. Phân biệt threshold số đo và ý nghĩa màu

Ví dụ metric p95 latency tính bằng **seconds**, ngưỡng minh họa:

- p95 dưới 0.5 s: ổn định theo tiêu chí lab.
- 0.5–1.0 s: cần chú ý.
- lớn hơn 1.0 s: cảnh báo độ trễ cao.

Nếu tạo mã trạng thái từ các ngưỡng này, phải giữ rõ phép phân loại. Không đổi một giá trị `0.8 s` thành “DOWN” chỉ vì một mapping mặc định từng dùng cho `up=0`.

**Thresholds trên panel là trực quan hóa, không tự tạo Alerting rule.** Grafana Alerting sử dụng query, điều kiện, khoảng đánh giá và quản lý trạng thái riêng; đừng coi hai hệ thống là một.

### 7.4. Khả năng đọc và người dùng không phân biệt màu

Luôn cung cấp **tên trạng thái** hoặc legend có ý nghĩa, không chỉ một màu đỏ/vàng/xanh. Người xem có thể dùng theme sáng/tối, màn hình nhỏ hoặc không phân biệt được các màu. Tên hàng, tooltip và mô tả semantic quan trọng ngang màu.

## 8. Diễn giải đúng “từng thời điểm quan sát” và khoảng trống dữ liệu

Đây là phần cốt lõi để tránh suy luận quá mức từ Status history.

### 8.1. Một mẫu 0 không cho biết downtime dài bao lâu

Giả sử Prometheus scrape mỗi 30 giây, còn query biểu đồ đánh giá mỗi phút:

```text
14:00:00  up=1
14:01:00  up=0
14:02:00  up=1
```

Từ ba ô này, có thể kết luận target **được quan sát có lần scrape thất bại quanh 14:01**. Không đủ chứng cứ để tuyên bố “downtime kéo dài đúng 60 giây”. Sự cố có thể xảy ra và phục hồi giữa các lần quan sát; scrape lỗi còn có thể do kết nối exporter hoặc hệ thống giám sát thay vì lỗi ứng dụng.

Nếu downtime duration là một chỉ tiêu vận hành, cần **định nghĩa phương pháp tính từ chuỗi mẫu/sự kiện**, xử lý gaps, độ trễ và sai số. Status history giúp xem lịch sử, không tự là phép đo uptime chính xác.

### 8.2. Phân biệt 0 với vắng dữ liệu

| Tình huống | Ý nghĩa có thể | Không được mặc định |
| --- | --- | --- |
| `up=1` | Scrape thành công ở mẫu được chọn | Ứng dụng hoàn toàn khỏe |
| `up=0` | Scrape thất bại | Tất cả request của dịch vụ thất bại |
| Không có series/No data | Target biến mất, selector không khớp, retention/quyền/nguồn lỗi | Scrape thành công hoặc thất bại |
| `null` ở một điểm | Không có giá trị dùng được ở điểm đó | Giá trị bằng 0 |
| Query lỗi timeout/403 | Không lấy được dữ liệu | Target đang ở trạng thái DOWN |

Một lỗi nghiêm trọng là map `No data` thành **HEALTHY**, làm một nguồn đã ngừng thu thập trông bình thường. Trong panel phải giữ được khả năng phân biệt **thiếu thông tin** và **phép kiểm tra thất bại**.

### 8.3. Cơ chế lookback và tính cũ của mẫu

Các nguồn dữ liệu kiểu Prometheus có thể trả mẫu còn hợp lệ theo lookback khi đánh giá tại một timestamp mới hơn mốc thu thập cuối. Vì vậy, ngay cả khi không có scrape đúng từng thời điểm trên trục X, query vẫn có thể trả giá trị được chọn từ mẫu gần đó.

Để xác định **độ tươi của dữ liệu**, kiểm tra timestamps gốc hoặc truy vấn chuyên biệt theo khả năng của Prometheus, chứ không chỉ đếm số ô xanh. Khi target ngừng xuất hiện trong service discovery, có thể series biến mất; nó không nhất thiết chuyển thành `up=0` mãi mãi.

### 8.4. Khoảng trống là tín hiệu cần điều tra

Nếu một series mất dữ liệu lúc 14:02–14:04:

- Có thể hệ thống thu thập lỗi, network partition hoặc exporter bị gỡ khỏi cấu hình.
- Có thể bộ lọc nhãn thay đổi sau deploy.
- Có thể bị retention hoặc timeout.
- Có thể visualization đang nối/điền khoảng trống theo cách cấu hình.

Đừng tự “lấp” bằng 1 hay 0 để làm biểu đồ đẹp hơn. Muốn phân loại `UNKNOWN` thành trạng thái riêng, cần **quy tắc và phép đo missingness rõ ràng**, tránh ngộ nhận dữ liệu đã được quan sát.

## 9. Đặt một hàng cho từng instance hay một hàng cho cả service?

Một trong những quyết định thiết kế quan trọng là **mức độ chi tiết của hàng** (*granularity*).

### 9.1. Mỗi instance một hàng

Query:

```promql
up{job="checkout", environment="prod"}
```

Khi có `instance` riêng, Status history có thể hiển thị nhiều hàng checkout-01, checkout-02, checkout-03. Hữu ích khi hỏi: “Target cụ thể nào mất scrape lúc 14:01?”

**Ưu điểm:** giữ chi tiết để điều tra một máy/container. **Giới hạn:** nếu có hàng trăm targets, biểu đồ sẽ quá dài; cần filters, variables hoặc chọn một phạm vi cụ thể.

### 9.2. Một hàng/service với quy tắc “mọi target phải scrape được”

Nếu source có label `service`, có thể thử:

```promql
min by (service) (
  up{environment="prod"}
)
```

Trong tập **các targets hiện có trong kết quả**, phép `min` cho giá trị 0 nếu **có ít nhất một target đang trả `up=0`**, và 1 nếu **tất cả targets hiện diện trong tập đang trả `up=1`**.

**Giới hạn rất quan trọng:** Nếu một target bị mất hẳn khỏi service discovery và **không còn series**, `min by(service)` không tự biết rằng target đó lẽ ra phải tồn tại. Vì vậy, “mọi target đã biết scrape OK” không bằng “mọi bản sao của service đều khỏe”. Muốn kiểm tra số replica dự kiến và target discovery cần chỉ số/nguồn kiểm soát số lượng đối tượng riêng.

### 9.3. Quy tắc tổng hợp khác trả lời câu hỏi khác

| Aggregation trên `up` | Nghĩa trong tập targets có dữ liệu | Rủi ro |
| --- | --- | --- |
| `min by(service)(up)` | 1 chỉ khi **mọi target trong tập** có 1 | Bỏ sót targets không còn xuất hiện |
| `max by(service)(up)` | 1 nếu **ít nhất một target** có 1 | Che target khác scrape thất bại |
| `sum by(service)(up)` | Số targets scrape thành công | Không phải trạng thái 0/1 nếu có nhiều targets |
| `avg by(service)(up)` | Tỷ lệ targets scrape thành công trong tập | Không tự là tỷ lệ availability của ứng dụng |

Khi dùng `sum` hoặc `avg`, **không giữ nguyên Value mapping 0=DOWN,1=HEALTHY** mà chưa thiết kế lại ngưỡng. Với ba targets, `sum=2` nghĩa là hai targets scrape thành công, không mặc định là mã `DEGRADED=2` của ứng dụng.

### 9.4. Nhãn và cardinality

Nếu có labels `cluster`, `namespace`, `service`, `instance`, quyết định rõ hàng nào cần hiển thị. Đổi query từ mỗi instance sang mỗi service làm **mất chi tiết instance**, dù panel trông gọn. Trong điều tra, có thể dùng một panel tổng quan theo service kết hợp drilldown sang panel theo instance.

Không đưa `request_id` hoặc `trace_id` thành label Prometheus cho Status history: cardinality có thể tăng rất lớn; metrics cần nhãn ổn định ở mức phục vụ tổng hợp.

## 10. Chuyển số đo liên tục thành trạng thái có kiểm soát

Status history thích hợp nhất với các **giá trị trạng thái rời rạc**. Nếu nguồn chỉ có error ratio hoặc latency liên tục, bạn có thể dùng thresholds trực tiếp ở visualization hoặc tạo một metric/biểu thức phân loại minh bạch.

### 10.1. Ví dụ nhị phân: error ratio vượt ngưỡng

Giả sử bài thực hành quy định **error ratio > 1%** là “vượt ngưỡng”. Có thể biểu diễn bằng PromQL với toán tử so sánh `bool`:

```promql
(
  sum by (service) (
    rate(
      http_requests_total{
        environment="prod",
        status=~"5.."
      }[5m]
    )
  )
  /
  sum by (service) (
    rate(
      http_requests_total{
        environment="prod"
      }[5m]
    )
  )
) > bool 0.01
```

Khi có các series tương ứng và mẫu số hợp lệ, kết quả so sánh `> bool 0.01` cho **1 nếu tỷ lệ lớn hơn 1%**, **0 nếu không**, phù hợp để map:

| Raw value | Nhãn | Diễn giải đúng |
| ---: | --- | --- |
| 0 | Không vượt ngưỡng | Giá trị quan sát **không vượt 1%** |
| 1 | Vượt ngưỡng | Tỷ lệ lỗi quan sát **lớn hơn 1%** |
| No data | Không đủ dữ liệu | Chưa thể phân loại |

**Quan trọng:** Đây là so sánh **`>`**, không phải `>=`. Ở đúng 1%, kết quả là 0. Cần quy định rõ ngưỡng và quy tắc biên trong bảng mô tả.

### 10.2. Bẫy về tử/mẫu và không có traffic

Query trên không tự biến trường hợp “không có HTTP 5xx series” hoặc “không có tổng traffic” thành số 0 đúng nghĩa. Một số phép chia có thể không trả kết quả, hoặc sinh NaN/Inf khi mẫu số không hợp lệ. Điều đó **phải được giữ là thiếu/không xác định**, hoặc được xử lý bằng chính sách dữ liệu đã được thiết kế và kiểm chứng.

Nếu muốn Status history hiển thị trạng thái “No traffic”, hãy tạo **phép đo trạng thái riêng** hoặc quy tắc phân loại có xét request rate, tính tươi dữ liệu và fallback có chủ đích. Không chỉ dùng mapping `No data → HEALTHY`.

### 10.3. Cửa sổ tính toán khác thời gian biểu đồ

Trong query ở trên, `[5m]` của `rate()` là **cửa sổ năm phút tại mỗi lần đánh giá**, không có nghĩa panel chỉ quan sát năm phút. Dashboard `Last 6 hours` có thể tạo nhiều ô trạng thái, mỗi ô dựa trên rate trong **năm phút liên quan tới thời điểm đó**.

Do vậy, không thể đọc một ô vượt ngưỡng như “toàn bộ 5 phút trước đó đều có error ratio > 1%”. Đây là **giá trị được tính theo cửa sổ**, không phải biên bản trạng thái liên tục từng giây.

## 11. Từ Status history sang logs Loki và traces Tempo

Status history là điểm phát hiện **đối tượng và thời điểm bất thường**. Nó không tự xác định nguyên nhân gốc. Khi có ô đỏ ở checkout-02 lúc 14:01, quy trình điều tra phù hợp:

```mermaid
flowchart LR
  S["Status history<br/>checkout-02 = Scrape failed"] --> M["Explore Prometheus<br/>Kiểm tra up + metrics liên quan"]
  M --> L["Loki Explore<br/>Logs đúng instance + time range"]
  L --> T["Tempo Explore<br/>Traces theo trace_id nếu có"]
  T --> N["Ghi chú điều tra<br/>Bằng chứng, giả thuyết, bước tiếp theo"]
```

### 11.1. Mở Explore với đúng phạm vi

Nếu lỗi xuất hiện ở khoảng 14:01, nên xác định một **khoảng tuyệt đối lân cận** như 13:58–14:05 và kiểm tra:

- Data source Prometheus có đúng tenant/environment không?
- Instance hoặc service có đúng như **hàng của Status history** không?
- Tại mốc đó có target `up=0` hay series vắng?
- Cùng thời điểm traffic/error rate/latency có bất thường không?

Nếu panel có **Time shift**, đích Explore có thể chỉ nhận time range của dashboard chứ không phải thời gian hiệu lực của ô trong panel. Không mặc định link đã bảo toàn chính xác mốc thời gian; hãy **xác nhận From/To tại trang đích**.

### 11.2. Tìm logs Loki trong khoảng liên quan

Ví dụ LogQL minh họa:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Nếu log có label `instance` khớp với Prometheus, có thể lọc thêm. Tuy nhiên, bộ labels của Loki và Prometheus **không nhất thiết giống nhau**; hãy xem label và field thực tế. Không tìm thấy log timeout cũng không có nghĩa scrape chưa từng lỗi, vì scrape có thể thất bại do mạng hoặc hạ tầng giám sát.

Muốn đếm log phù hợp qua cửa sổ năm phút:

```logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Kết quả là **số dòng log khớp trong mỗi cửa sổ**; không tự bằng số HTTP requests lỗi. Nó là một metric dẫn xuất từ logs, có thể dùng để quan sát xu hướng nhưng cần xác định quy tắc nếu chuyển thành trạng thái.

### 11.3. Theo dấu Tempo

Nếu một log lỗi có `trace_id` và Tempo có trace tương ứng, mở trace để xem các spans, thời gian và dependency chậm. Traces có thể bị sampling, hết retention hoặc thiếu instrumentation. **Một trace** chỉ là bằng chứng ở cấp yêu cầu/đường thực thi, không chứng minh toàn bộ service down.

**Không dùng một TraceQL search trả về danh sách traces như thể đó đã là chuỗi trạng thái định kỳ.** Muốn Status history từ traces, cần một pipeline/quy tắc chuyển dữ liệu thành metrics hoặc series trạng thái có thời điểm và nhãn rõ ràng.

### 11.4. Link từ một ô nên mang những gì?

Tùy Grafana và plugin, có thể cấu hình data links hoặc mở Explore từ panel. Khi link từ một ô, cố gắng mang theo **service**, **instance**, **environment**, **time range** và thời điểm sự kiện nếu tính năng hỗ trợ. Không giả định một biến time range toàn dashboard luôn là timestamp của ô được click.

Bên cạnh link, hãy có một cách đọc tooltip hoặc data table để người vận hành **ghi lại mốc giá trị** trước khi mở nguồn khác.

## 12. Status history không phải Alert state history

Grafana có các tính năng liên quan tới **alert rules** với các trạng thái như Normal, Pending, Alerting, No Data hoặc Error theo hệ thống đánh giá cảnh báo và phiên bản. Chúng không đồng nghĩa một row do Status history lấy từ metric `up`.

| Ý nghĩa | Status history panel | Alerting / Alert state history |
| --- | --- | --- |
| Nguồn trạng thái | Kết quả query mà panel nhận | Kết quả đánh giá alert rule và logic alerting |
| Màu và nhãn | Value mappings/thresholds/field config | Cấu hình và trạng thái alerting riêng |
| Chu kỳ | Query/scrape/evaluation của dữ liệu hiển thị | Evaluation interval của alert rule |
| Gián đoạn dữ liệu | Cần định nghĩa và trình bày No data | Alert rule có quy tắc xử lý No Data/Error |
| Hành động | Quan sát, drilldown | Có thể kết hợp contact points, notifications tùy cấu hình |

**Một ô đỏ trên Status history không tự phát cảnh báo**, và một alert đang Alerting không có nghĩa query `up` phải là 0. Khi so sánh, hãy kiểm tra thời điểm đánh giá, quy tắc SLO, data source và hành vi thiếu dữ liệu của từng hệ thống.

## 13. Bài thực hành A: giám sát từng lần scrape của checkout

**Mục tiêu:** tạo Status history có một hàng mỗi instance, map `up=0/1`, phát hiện những lần scrape thất bại và mở đúng thời điểm trong Explore.

**Điều kiện:** Grafana có data source Prometheus truy cập được, ít nhất một target thật và time range có dữ liệu. Các tên `checkout`, `prod` dưới đây chỉ minh họa. Không tạo kết quả giả hoặc tự tuyên bố đã có scrape failed nếu lab chưa có.

### Bước 1 — Kiểm tra dữ liệu gốc

Trong Explore, chọn Prometheus và chạy:

```promql
up{job="checkout", environment="prod"}
```

Thử bộ lọc đã được xác minh với môi trường của bạn. Chọn **Range query**, time range khoảng 30 phút. Xem số series và labels `job`, `instance`, `service` nếu có. Ghi lại target nào đang `1`, có target nào `0` không.

Nếu không có dữ liệu, điều chỉnh selector theo labels thật. Không tự thay `No data` bằng 0 để bài tập trông có lỗi.

### Bước 2 — Tạo Status history

Tạo dashboard hoặc panel mới, chọn **Status history**. Dùng query từ bước 1, cùng data source. Đảm bảo panel nhận nhiều điểm theo thời gian, không phải một instant sample. Đặt title:

**Checkout targets — scrape status (0=failed, 1=OK)**

Tên này mô tả đúng phép đo, tránh gây hiểu lầm đây là trạng thái sẵn sàng của ứng dụng.

### Bước 3 — Tạo mapping và bố cục

Đặt **Value mappings**:

- 1 → Scrape OK, xanh.
- 0 → Scrape failed, đỏ.
- Null/No data → Missing/Unknown, trung tính nếu hỗ trợ.

Giữ **instance** trong tên hàng. Điều chỉnh Show values/row height/line width/fill opacity khi phiên bản có tùy chọn tương ứng. Cố gắng để một phần màu, nhãn và tooltip đều giúp phân biệt trạng thái.

### Bước 4 — Kiểm tra bằng dữ liệu thô

Chọn một ô, đối chiếu timestamp và raw value với Explore hoặc Panel inspect/Table view. Nếu tồn tại mẫu `up=0`, ghi instance và mốc. Nếu không có `up=0`, ghi “chưa quan sát failure trong khoảng lab”, không đánh dấu PASS cho phép thử màu đỏ bằng dữ liệu thật.

### Bước 5 — Dùng hai khung thời gian

Quan sát `Last 30 minutes` và một khoảng tuyệt đối có dữ liệu. So sánh số lượng ô, độ rộng và mức chi tiết. Nếu mở khoảng dài như 24 giờ, kiểm tra step và ô có trở nên quá nhỏ hay không. Chỉ kết luận tỷ lệ thất bại sau khi xác định cách lấy mẫu và khoảng thời gian; không suy ra downtime duration từ số ô đỏ một cách máy móc.

### Bước 6 — Lưu và bàn giao

Save dashboard, reload, kiểm tra mappings/series labels/time range còn đúng. Ghi tên data source, query, phạm vi thời gian, các mẫu failure đã kiểm chứng và giới hạn dữ liệu. Nếu dashboard do provisioning quản lý, yêu cầu cập nhật cấu hình nguồn đúng quy trình để thay đổi không bị ghi đè.

## 14. Bài thực hành B: Status history nhiều trạng thái và điều tra một ô bất thường

**Mục tiêu:** hiểu Status history với ba trạng thái `DOWN / HEALTHY / DEGRADED` và biết nối một thời điểm bất thường với logs/traces phù hợp.

**Điều kiện:** nguồn dữ liệu phải có một field/series phản ánh trạng thái ba mức theo quy ước thật, chẳng hạn gauge `app_health_state` mà nhóm đã instrument. Nếu lab không có, bạn có thể dùng **bảng giá trị giả định mục 2 để lập thiết kế và diễn giải trên giấy**, nhưng không báo đã chạy thành công trong Grafana.

### Bước 1 — Xác định semantic nguồn

Ghi hợp đồng metric:

| Mã | Nghĩa do ứng dụng định nghĩa | Tín hiệu đầu vào |
| ---: | --- | --- |
| 0 | DOWN | Ví dụ: phép kiểm tra chủ động không đạt |
| 1 | HEALTHY | Ví dụ: kiểm tra đạt |
| 2 | DEGRADED | Ví dụ: lỗi tăng hoặc dependency chậm |

Không đặt ngưỡng hoặc mapping khi chưa có nguồn xác nhận ý nghĩa từng mã.

### Bước 2 — Đưa dữ liệu vào Status history

Nếu nguồn trả một series per service:

```promql
app_health_state{environment="prod"}
```

Hãy xem query trả **nhiều timestamp**, các series được nhận diện bằng `service` và không bị thiếu các labels cần cho tên hàng. Đặt Value mappings 0/1/2 theo quy ước đã xác minh.

Nếu dữ liệu đã ở dạng nhiều cột số theo timestamp (ví dụ qua nguồn SQL), chọn data frame/transformations phù hợp để mỗi cột số mang trạng thái một đối tượng. Cần kiểm tra output thực trong Panel inspect trước khi cấu hình.

### Bước 3 — Tìm một chuỗi trạng thái bất thường

Trên mẫu minh họa mục 2:

- checkout DOWN lúc 10:02 và 10:03.
- payment DEGRADED lúc 10:01 và 10:02.
- catalog thiếu dữ liệu lúc 10:02.

Đáp án đúng là ba loại quan sát **khác nhau**: failure được báo, degraded được báo và missing sample. Không gộp “missing” vào DOWN/HEALTHY.

### Bước 4 — Dùng Explore để điều tra

Cố định time range lân cận ô lỗi rồi:

1. Kiểm tra metric trạng thái và một SLI liên quan như error ratio, latency.
2. Mở Loki với service/environment và thời gian tương ứng; tìm log bất thường nếu nguồn có.
3. Nếu log có `trace_id`, mở Tempo trace phù hợp, xem spans và dependency.
4. Viết quan sát và giả thuyết riêng biệt: “status=DOWN trong hai lần đánh giá” khác “payment là nguyên nhân gốc”.
5. Nếu trace không tìm được, kiểm tra sampling/retention/quyền; không đánh đồng với không có lỗi.

### Bước 5 — Chứng minh giới hạn về thời lượng

Giải thích tại sao hai ô DOWN liền nhau **không đủ** để nói hệ thống đã down chính xác hai phút. Nêu rõ scrape/evaluation interval, sampling và việc không có giá trị trung gian. Nếu cần duration, đề xuất một nguồn event bắt đầu/kết thúc hoặc quy tắc tính khoảng với sai số đã công bố.

### Bước 6 — Nộp kết quả

| Hạng mục | Bằng chứng | Kết quả |
| --- | --- | --- |
| Quy ước trạng thái | Tài liệu/định nghĩa metric | PASS / N/A / FAIL |
| Truy vấn nguồn | Query, data source, labels | PASS / N/A / FAIL |
| Các hàng series | Một hàng/đối tượng cần quan sát | PASS / N/A / FAIL |
| Value mappings | 0, 1, 2 và missing phân biệt | PASS / N/A / FAIL |
| Time range và step | Mốc tuyệt đối, timezone, khoảng đánh giá | PASS / N/A / FAIL |
| Đối chiếu giá trị | Tooltip ↔ Explore/Table data | PASS / N/A / FAIL |
| Liên kết logs/traces | Đúng thời gian, service, trace ID nếu có | PASS / N/A / FAIL |
| Giới hạn kết luận | Nêu rõ không tự suy downtime duration | PASS / FAIL |
| Save/reload | Cấu hình còn nguyên hoặc provisioning quản lý | PASS / N/A / FAIL |

**Tiêu chí đạt:** người học nhìn đúng trạng thái tại **từng điểm đo**, phân biệt thiếu dữ liệu với các mã trạng thái, xác minh được ít nhất một ô với nguồn và ghi đúng giới hạn của phép quan sát. Những phần tích hợp không có trong lab phải ghi **N/A** kèm lý do.

## 15. Các lỗi thường gặp và cách gỡ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| Status history chỉ có một ô/hàng | Truy vấn Instant, hoặc khoảng xem chỉ có một mẫu | Dùng Range query và time range có dữ liệu |
| Không có ô đỏ dù có sự cố ứng dụng | `up` chỉ đo scrape; sự cố HTTP vẫn có thể scrape OK | Xem error rate, probe, logs và metric ứng dụng |
| Có ô đỏ nhưng app vẫn trả request | Lỗi scrape target/network hoặc exporter | Kiểm tra scrape/target và SLI, không suy app down |
| Hàng “checkout” lặp khó phân biệt | Display name đã bỏ `instance` | Giữ labels hoặc legend phân biệt target |
| `up=0` lại hiện màu xanh | Mapping bị đảo theo metric khác | Kiểm tra raw value, sửa 0=Scrape failed |
| Trạng thái “2” bị gọi “Healthy” | Dùng chung mapping không đúng hợp đồng metric | Viết lại mapping cho metric 0/1/2 |
| Ô ở time range dài quá dày, khó đọc | Nhiều thời điểm và nhiều series, step nhỏ | Thu hẹp range, giảm series, xem cấu hình step |
| Ô mất hoặc gap xuất hiện | No data, nhãn đổi, nguồn lỗi hoặc retention | Kiểm tra query inspector/Explore, không ép missing thành OK |
| Các ô liền màu bị hiểu là uptime liên tục | Mô hình rời rạc bị đọc như khoảng thời lượng | Ghi chú per-sample, kiểm tra sampling |
| Aggregation `min by(service)` vẫn xanh khi mất instance | Instance biến mất khỏi tập series hiện có | Đối chiếu expected replicas và service discovery |
| `sum by(service)(up)` trả 3 nhưng panel hiện DEGRADED | Lấy mapping 0/1/2 sai cho phép đếm targets | Đổi tên metric/field và quy tắc phân loại |
| Không thấy spike dưới một phút | Step quá thưa hoặc nguồn lấy mẫu ít | Zoom, thay độ phân giải, kiểm tra logs/events |
| Data link mở log sai giờ | Time range dashboard khác time range hiệu lực | Xác minh From/To thực ở Explore và event time |
| Trace không tìm thấy | Trace ID sai, sampling, retention hoặc quyền | Đối chiếu ID, Tempo source và thời gian |
| Đã Save nhưng mất mappings sau redeploy | Provisioning ghi đè bản UI | Cập nhật đúng file cấu hình và xác minh đồng bộ |
| Viewer thấy No data, editor thấy bình thường | Quyền data source/tenant, biến khác hoặc time range | Kiểm tra organization, quyền, source và filters |

## 16. Thiết kế dashboard dễ đọc, an toàn và có khả năng tái hiện

Một Status history panel chỉ hữu ích khi người xem biết **trạng thái nào của đối tượng nào**:

- **Tiêu đề thể hiện phép đo:** “Scrape status — checkout targets” thay cho “Service Health” nếu chỉ dùng `up`.
- **Tên hàng có định danh:** service + instance/cluster hoặc tên target cần thiết. Tránh dùng cùng tên cho nhiều hàng.
- **Màu và chữ nhất quán:** Scrape OK, Scrape failed, Unknown phải có legend/value mapping rõ.
- **Trục thời gian đúng ngữ cảnh:** giới hạn time range hợp lý, tránh trộn hiện tại và dữ liệu đã Time shift mà không ghi chú.
- **Không che thiếu dữ liệu:** giữ phân biệt null/No data với 0 và 1.
- **Giảm cardinality:** dùng variables/filter hoặc tổng hợp có nghĩa thay vì hiển thị mọi pod/instance của toàn hệ thống.
- **Dùng data links có kiểm chứng:** link tới Explore phải giữ đúng service, instance, environment và thời gian, không tự tạo trace ID.
- **Kiểm soát quyền:** viewer chỉ thấy nguồn mà họ được phép truy cập; dashboard variable không phải cơ chế phân quyền. Không đưa token/secret vào link.
- **Lưu cấu hình bền vững:** với provisioning, sửa nguồn quản lý dashboard và xác minh sau khi áp dụng, không chỉ sửa UI.
- **Phân tách alert:** Status history hỗ trợ quan sát; alert rules và notifications là cấu hình khác.

### 16.1. Một panel cho tổng quan và một đường tới chi tiết

Khi có nhiều targets, có thể dùng:

1. **Panel tổng quan**: trạng thái đã tổng hợp theo service với quy tắc được nêu rõ.
2. **Panel chi tiết**: trạng thái mỗi instance qua thời gian.
3. **Panel metrics liên quan**: error rate và p95 latency để xác định tác động tới request.
4. **Liên kết điều tra**: mở logs/traces ở đúng mốc và labels.

Mục tiêu không phải càng nhiều ô càng tốt, mà là để người trực ca **chuyển từ “đã thấy gì” sang “xác minh bằng chứng nào”**.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Metric `up` trả 1, nhưng người dùng báo checkout trả HTTP 500. Có mâu thuẫn không?

*Trả lời:* Không nhất thiết. `up=1` cho biết Prometheus scrape target thành công; request của ứng dụng vẫn có thể lỗi. Phải xem error rate/logs/traces.

**Câu 2.** Status history có hai ô đỏ ở 10:02 và 10:03, bước truy vấn 1 phút. Có được nói downtime chính xác 2 phút không?

*Trả lời:* Không. Đó là hai **thời điểm quan sát** thất bại. Không biết chính xác lúc bắt đầu/kết thúc giữa các mẫu.

**Câu 3.** Query `min by(service)(up)` trả 1. Có chắc tất cả replicas dự kiến đã tồn tại và khỏe không?

*Trả lời:* Không. Nó chỉ xét các targets/series có trong dữ liệu. Một replica biến mất khỏi discovery có thể không được nhận diện; cần thông tin expected replicas và phép đo phù hợp.

**Câu 4.** Vì sao một panel Status history từ Instant query không mô tả được lịch sử 30 phút?

*Trả lời:* Instant chỉ có một thời điểm đánh giá; phải dùng Range query và nhiều điểm thời gian.

**Câu 5.** `No data` và `up=0` có giống nhau?

*Trả lời:* Không. `up=0` là một phép đo scrape thất bại đối với target được quan sát; `No data` nghĩa là không nhận được giá trị/series phù hợp và có nhiều nguyên nhân khác.

**Câu 6.** Có thể dùng màu của Status history để thay thế một alert rule không?

*Trả lời:* Không. Màu thuộc lớp hiển thị; Alerting có lịch đánh giá, điều kiện, trạng thái và thông báo được cấu hình riêng.

**Câu 7.** Khi nên dùng State timeline thay vì Status history?

*Trả lời:* Khi cần tập trung vào **những khoảng/giai đoạn mang trạng thái** và dữ liệu có đủ ngữ nghĩa thời gian liên tục hoặc sự kiện chuyển trạng thái để diễn giải; Status history hợp khi cần nhìn **các giá trị tại từng lần quan sát**.

## 18. Checklist và tổng kết

Trước khi công bố một Status history panel, hãy tự kiểm tra:

1. **Ngữ nghĩa:** trạng thái đo điều gì — scrape, probe, trạng thái app, SLO hay alert?
2. **Dạng dữ liệu:** có Time và các numeric/string fields phù hợp theo thời gian hay mới chỉ một instant value?
3. **Mức độ chi tiết:** hàng theo instance, service hay cluster; có tổng hợp làm mất target không?
4. **Giá trị:** mapping 0/1/2 dựa trên hợp đồng metric thật, không phải đoán?
5. **Mất mẫu:** `No data`, null và lỗi truy vấn khác `DOWN`/`HEALTHY`?
6. **Tần suất:** scrape interval, query step, retention và thời gian hiện trên trục có phù hợp?
7. **Diễn giải:** đã tránh suy ra downtime duration chính xác chỉ bằng số ô không?
8. **Trình bày:** rows, labels, colors, tooltip và legend có dễ đọc, kể cả khi không phân biệt màu?
9. **Kiểm chứng:** chọn được ít nhất một ô rồi đối chiếu giá trị và timestamp trong Explore/Panel inspect?
10. **Điều tra:** có mở đúng service/time trong Loki, Tempo hoặc dashboard chi tiết nếu có tích hợp?
11. **Quyền và lưu trữ:** data source có đúng quyền, panel đã Save/reload và cấu hình provisioning có bền vững?
12. **Alerting:** có phân biệt giá trị màu trên panel với trạng thái alert rule?

**Tổng kết:** Status history là cách trực quan hóa **chuỗi trạng thái được quan sát theo thời gian**: mỗi đối tượng được đặt trên một hàng, các giá trị ở từng lần đánh giá hiển thị thành các ô màu và nhãn. Công dụng lớn nhất của nó là cho thấy **khi nào, đối tượng nào, trong lần quan sát nào đã trả trạng thái gì**. Dùng đúng Status history nghĩa là biết khác biệt với State timeline, làm rõ metric `up` không thay cho sức khỏe ứng dụng, giữ sự khác nhau giữa giá trị 0 và thiếu dữ liệu, và kiểm chứng một ô bất thường qua nguồn metrics, logs, traces trước khi kết luận nguyên nhân sự cố.
