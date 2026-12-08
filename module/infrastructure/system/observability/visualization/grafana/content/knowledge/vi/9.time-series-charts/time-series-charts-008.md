# Phân biệt xếp chồng giá trị với biểu đồ phần trăm

## 1. Mục tiêu: nhìn cùng một tập dữ liệu theo hai câu hỏi khác nhau

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; kết hợp Explore, panels, variables, transformations và liên kết giữa các tín hiệu để điều tra sự cố. Trong chương **Biểu đồ thời gian**, một lựa chọn tưởng như chỉ thuộc về giao diện nhưng ảnh hưởng trực tiếp đến kết luận vận hành là **xếp chồng giá trị tuyệt đối** (*normal stacking*) hay **xếp chồng theo phần trăm** (*100% stacking*).

Hãy xét dịch vụ checkout với số request/giây chia thành ba nhóm kết quả `2xx`, `4xx` và `5xx`. Một kỹ sư hỏi:

- **“Tổng lưu lượng đang tăng hay giảm? Có bao nhiêu request lỗi mỗi giây?”** → Cần thấy **giá trị tuyệt đối** và tổng của các nhóm, ví dụ normal stacked area với đơn vị `req/s`.
- **“Trong tổng request quan sát được, 5xx chiếm tỷ trọng bao nhiêu? Cơ cấu trạng thái thay đổi khi nào?”** → Cần thấy **tỷ trọng tương đối**, ví dụ 100% stacked area hoặc một series tỷ lệ lỗi được tính tường minh.

Hai biểu đồ có thể dùng **cùng query nguồn**, nhưng chúng **không trả lời cùng một câu hỏi**. Sau bài này, bạn sẽ:

1. Phân biệt **không xếp chồng**, **xếp chồng thường (Normal)** và **xếp chồng 100% (100%)** trong Time series panel.
2. Đọc được **độ cao tổng**, **độ dày từng dải** và **đơn vị** mà không nhầm giá trị tích lũy với giá trị riêng của series.
3. Tính tỷ lệ phần trăm từ dữ liệu gốc, hiểu vì sao **stacking 100% chỉ thay cách hiển thị** và không thay thế một truy vấn SLI/tỷ lệ lỗi đúng nghĩa.
4. Nhận biết các trường hợp **tổng bằng 0, mất series, thiếu timestamp, trộn đơn vị, số âm, thay đổi cardinality** làm biểu đồ phần trăm gây hiểu lầm.
5. Thực hành cấu hình Time series trên Grafana, đọc kết quả trong Explore/Inspect và liên kết Metrics → Logs → Traces khi điều tra sự cố.

> Vị trí nút và tên lựa chọn trong panel editor có thể thay đổi theo phiên bản Grafana, plugin và quyền truy cập. Các tên **Stack series**, **Normal**, **100%**, **Fill opacity**, **Tooltip** dùng để chỉ chức năng thường gặp; hãy kiểm tra giao diện đang dùng.

## 2. Ba chế độ hiển thị thường gặp

| Chế độ | Cách các series xuất hiện | Đọc trục Y | Phù hợp khi |
| --- | --- | --- | --- |
| **Không xếp chồng (Off)** | Mỗi đường/diện tích bắt đầu từ cùng hệ quy chiếu, có thể chồng lên nhau về mặt hình ảnh | Giá trị riêng của từng series theo đơn vị nguồn | So sánh xu hướng từng service, phát hiện series nào tăng trước |
| **Xếp chồng thường (Normal)** | Mỗi series được cộng lên trên phần bên dưới ở cùng thời điểm | Tổng chiều cao biểu diễn **tổng các giá trị được xếp chồng** | Quan sát **khối lượng tuyệt đối** và đóng góp của các thành phần |
| **Xếp chồng 100% (100%)** | Mỗi giá trị được biểu diễn thành **phần của tổng nhóm xếp chồng** tại thời điểm đó | Toàn bộ chiều cao được chuẩn hóa thành **100%** khi có tổng dương hợp lệ | So sánh **cơ cấu/tỷ trọng** qua thời gian, bất kể quy mô tổng thay đổi |

Với dữ liệu không âm, cùng đơn vị và các nhóm loại trừ nhau, hai công thức mô tả hình học của biểu đồ là:

**Normal stacking**, tại thời điểm `t`:

```text
T(t) = x_1(t) + x_2(t) + ... + x_n(t)
Chiều cao trên cùng = T(t) theo đơn vị gốc (req/s, bytes/s, cores...)
```

**100% stacking**, với `T(t) > 0`:

```text
p_i(t) = 100 * x_i(t) / T(t)
p_1(t) + p_2(t) + ... + p_n(t) = 100%
```

Ở đây `x_i(t)` là giá trị của series `i` tại thời điểm `t`; `T(t)` chỉ tổng của **những series thực sự được đưa vào cùng nhóm stacking**. Đó có thể là một **tập con** của lưu lượng hệ thống. Nếu query bỏ một status class, biến dashboard đang lọc một route, hoặc một series bị mất, “100%” vẫn có thể trông đầy dù mẫu số không còn là tổng mong muốn.

### 2.1. Xếp chồng không đồng nghĩa với cộng dữ liệu ở datasource

Stacking là **quy tắc trình bày** trên panel. Nó không yêu cầu Prometheus, Loki hay Tempo ghi lại series đã cộng, cũng không biến phép tính ở backend thành tổng hoặc tỷ lệ. Nếu cần một series tổng để so sánh, alert hoặc xuất dữ liệu, hãy tính nó ở query bằng phép tổng hợp thích hợp. Nếu cần tỷ lệ lỗi có ngưỡng, hãy xây **query tỷ lệ lỗi** riêng; không trông chờ việc một panel đã chọn 100% stacking để thay đổi ý nghĩa của dữ liệu gốc.

## 3. Bộ dữ liệu mẫu: khi 100% che mất sụt giảm lưu lượng

Giả sử ta đã tổng hợp các rate theo cửa sổ giống nhau và cùng mốc thời gian. Bộ dữ liệu sau **chỉ dùng để minh họa**:

| Thời gian | 2xx (req/s) | 4xx (req/s) | 5xx (req/s) | Tổng (req/s) |
| --- | ---: | ---: | ---: | ---: |
| 09:00 | 90 | 8 | 2 | **100** |
| 09:01 | 45 | 4 | 1 | **50** |
| 09:02 | 60 | 10 | 30 | **100** |
| 09:03 | 0 | 0 | 0 | **0** |

Nếu dùng **Normal stacking**, chiều cao tổng của các dải lần lượt là **100 → 50 → 100 → 0 req/s**. Từ đó nhận ra ngay lưu lượng tại 09:01 giảm một nửa, rồi phục hồi về 100 req/s lúc 09:02.

Nếu dùng **100% stacking**, tỷ trọng trong ba thời điểm có tổng dương là:

| Thời gian | Tỷ trọng 2xx | Tỷ trọng 4xx | Tỷ trọng 5xx | Tổng tỷ trọng |
| --- | ---: | ---: | ---: | ---: |
| 09:00 | 90% | 8% | 2% | 100% |
| 09:01 | 90% | 8% | 2% | 100% |
| 09:02 | 60% | 10% | 30% | 100% |
| 09:03 | Không xác định | Không xác định | Không xác định | **Không có mẫu số dương** |

Hai thời điểm **09:00 và 09:01 trông giống nhau** trên biểu đồ 100% dù lưu lượng tuyệt đối giảm từ 100 xuống 50 req/s. Trong khi đó, lúc 09:02 dải 5xx dày lên rõ rệt, từ **2% lên 30%**. Đây là lý do 100% stacked chart rất hữu ích để thấy **cơ cấu thay đổi**, nhưng không đủ để biết **mức ảnh hưởng theo số lượng**.

Tại 09:03, `0/0` **không phải 0% cũng không phải 100%**. Một số plugin/phiên bản có thể hiển thị khoảng trống, ngắt đường hoặc hành vi xử lý zero/null khác nhau. Người thiết kế phải kiểm tra giá trị nguồn, không đọc vùng trống trên biểu đồ 100% như bằng chứng hệ thống khỏe.

### 3.1. Cách đọc dải stacked area

Trong biểu đồ xếp chồng, mỗi series chiếm một **dải**; giá trị riêng của nó là **độ dày dải ở thời điểm xét**, không mặc nhiên là tọa độ Y tại **đường biên trên** của dải.

Ví dụ 09:02, nếu đặt 2xx dưới cùng, 4xx ở giữa và 5xx trên cùng:

- Dải 2xx chiếm từ `0` đến `60` req/s trong Normal; hoặc từ `0%` đến `60%` trong 100%.
- Dải 4xx chiếm phần từ `60` đến `70` req/s; hoặc từ `60%` đến `70%`. **Giá trị riêng của 4xx là 10 req/s hoặc 10%**, không phải 70.
- Dải 5xx chiếm phần từ `70` đến `100` req/s; hoặc từ `70%` đến `100%`.

**Biên trên của một dải là giá trị cộng dồn**, còn **độ dày của dải** mới phản ánh series đó. Khi màu khó phân biệt, dùng tooltip và legend thay vì nhìn duy nhất đường biên.

## 4. Minh họa lựa chọn khi thiết kế dashboard

```mermaid
flowchart TD
    A["Cần phân tích nhiều series cùng thời điểm"] --> B{"Câu hỏi chính là gì?"}
    B -->|"Mỗi series biến động ra sao?"| C["Không xếp chồng (Off)"]
    B -->|"Tổng khối lượng và phần đóng góp?"| D["Xếp chồng Normal"]
    B -->|"Tỷ trọng của các nhóm thay đổi?"| E["Xếp chồng 100%"]
    C --> F["Kiểm tra đơn vị, time range, labels và số series"]
    D --> F
    E --> G{"Các nhóm tạo thành tổng hợp lệ?"}
    G -->|"Có, cùng đơn vị, không âm"| F
    G -->|"Không hoặc thiếu nhóm"| H["Sửa query/chọn nhóm hoặc tính tỷ lệ đúng mẫu số"]
    F --> I["Inspect dữ liệu; xem panel tổng/traffic bên cạnh"]
```

Bất kể chọn chế độ nào, ưu tiên định nghĩa trước: **tập series nào được tính**, **đơn vị nào**, **một điểm đại diện cửa sổ thời gian bao lâu**, và **người xem cần đưa ra quyết định gì**.

## 5. Cấu hình trên Grafana Time series panel

Giả sử bạn đã có một dashboard thực hành, datasource Prometheus hoạt động và query trả ba series `2xx`, `4xx`, `5xx`. Các bước chung:

1. Mở dashboard dành cho thực hành; vào **Edit** → chọn panel → **Edit** hoặc thêm **Visualization** mới nếu có quyền.
2. Trong **Queries**, chọn đúng datasource, chạy query và kiểm tra preview; đặt time range như `Last 1 hour`. Đừng cấu hình stacking khi chưa chắc query trả đúng ba series.
3. Chọn visualization **Time series**. Kiểm tra tên series/legend và **unit** của dữ liệu gốc: với request rate là `requests/sec (req/s)`.
4. Tìm mục **Stack series/Stacking** trong cấu hình panel hoặc field options. Thử **Off**, rồi **Normal**. Với Area/Line, tăng **Fill opacity** ở mức dễ thấy nếu muốn quan sát diện tích đóng góp.
5. Dùng **Normal** để đọc tổng chiều cao bằng req/s; mở tooltip tại một timestamp và đối chiếu với từng giá trị gốc trong **Inspect → Data**.
6. Đổi chế độ sang **100%**. Kiểm tra trục tỷ lệ theo phần trăm và các dải ở cùng timestamp. **Không giả định tooltip luôn hiển thị giá trị đã chuẩn hóa**: cách hiển thị tooltip/legend và unit có thể phụ thuộc phiên bản, cấu hình field hoặc visualization; đối chiếu nguồn khi cần giá trị chính xác.
7. Lưu bản thực hành sau khi đã ghi rõ tên/mô tả panel, chẳng hạn `Checkout HTTP status share (100% of selected responses)`. Nếu muốn cả hai góc nhìn, tốt nhất **giữ hai panel riêng**: một Normal và một 100%.

Trong nhiều phiên bản Time series, stacking còn có thể được thiết lập theo **field override** và **nhóm stacking**. Nếu hai series nằm ở nhóm khác nhau, không được giả định mọi đường đều góp vào cùng một tổng. Việc đặt nhóm và override phải được kiểm tra thực tế trong panel editor vì giao diện thay đổi theo phiên bản.

### 5.1. Giữ đơn vị và mô tả nhất quán

- **Normal:** dữ liệu `req/s`, `bytes/s`, `cores`... nên dùng đúng **đơn vị giá trị tuyệt đối**; tránh ghi trục là phần trăm.
- **100%:** chiều cao biểu đồ mô tả **tỷ phần của tổng nhóm trong một thời điểm**, không phải đơn vị gốc. Hãy xác minh cách Grafana gắn nhãn trục khi dùng 100% stacking; không nhân 100 thêm ở query nếu đang dùng dữ liệu rate gốc rồi chuẩn hóa bằng display.
- **Tỷ lệ được tính bằng query:** giá trị sau tính toán có thể là `0–1` hoặc `0–100`. Chọn đúng kiểu đơn vị phần trăm tương ứng và **không nhân 100 hai lần**.
- **Legend/tooltip:** giữ nhãn rõ `2xx`, `4xx`, `5xx`; tránh dùng `Mean`, `Total` hay `Last` trong legend mà không biết đó là thống kê **qua time range**, không nhất thiết là tỷ trọng tại từng thời điểm.

Trong báo cáo sự cố, viết rõ “**2xx chiếm 60% các HTTP response đã được tính trong panel tại 09:02**” thay vì “2xx còn 60 request/giây” nếu đang đọc biểu đồ 100% mà chưa kiểm tra giá trị nguồn.

## 6. Prometheus: truy vấn đúng nhóm để xếp chồng

Giả sử exporter có counter `http_requests_total`, labels `service`, `environment`, `status_class`; `status_class` nhận đúng một giá trị cho mỗi HTTP response, ví dụ `1xx`/`2xx`/`3xx`/`4xx`/`5xx`. Đây là **giả định dữ liệu**, không phải mọi hệ thống đều có sẵn nhãn này.

Để vẽ request rate theo nhóm mã trạng thái:

```promql
sum by (status_class) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

**Giải thích:**

- `rate(counter[window])` tính tốc độ tăng trung bình theo giây của counter trên cửa sổ, xử lý counter reset; **rate trước rồi sum** là thứ tự thích hợp để tổng hợp counters.
- `sum by (status_class)` tạo một series cho mỗi nhóm response. Nếu thực sự đầy đủ và rời nhau, tổng các series là tổng request rate của checkout theo phạm vi query.
- `$__rate_interval` được Grafana tính cho Prometheus dựa trên các ràng buộc interval/scrape đã biết; nó **không phải** lịch auto-refresh của dashboard.
- Nếu không có label `status_class`, query có thể trả kết quả không như mong đợi. Phải dùng nhãn thực tế (`status`, `code`...) hoặc xây recording rule/biến đổi nhóm một cách minh bạch, không tự nhận rằng 4xx và 5xx đã có sẵn.

Để xác minh **tổng gốc** độc lập với stacking:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

Khi tất cả series được đưa vào biểu đồ và bộ lọc trùng nhau, tổng Normal stack tại mỗi timestamp phải khớp với query tổng gốc trong phạm vi dung sai tính toán. **Nếu không khớp, phải tìm nhóm thiếu, selector khác, series có nhãn không hợp lệ hoặc cách xếp chồng/transformations.**

### 6.1. Chọn nhóm status cẩn thận

Nếu query lọc `status_class=~"2xx|4xx|5xx"` nhưng còn `1xx` hoặc `3xx`, biểu đồ 100% sẽ chỉ thể hiện **cơ cấu trong tập 2xx/4xx/5xx đã chọn**, không phải toàn bộ HTTP responses. Tương tự, query lọc một route sẽ cho **100% của route đó**, không phải 100% lưu lượng toàn service.

Một dashboard thường cần variables như `$environment`, `$service`, `$route`. Khi chuyển biến từ một giá trị sang multi-select, hãy kiểm tra cách nội suy matcher `=~`/regex và liệu mỗi request có được tính đúng một lần hay không. Nếu một số service không có nhãn phân loại, series có thể bị gộp vào nhóm không tên hoặc mất khỏi phân tích.

## 7. Khi nào cần tính tỷ lệ bằng PromQL thay vì dùng 100% stacking?

**100% stacking** là công cụ trực quan để thấy thành phần của tổng. Nhưng để có một **SLI, threshold, alert rule, bảng số liệu hoặc liên kết ngữ nghĩa có thể kiểm chứng**, bạn cần xác định tử số và mẫu số ở backend.

Ví dụ **tỷ lệ HTTP 5xx** của checkout tính theo phần trăm, giả định label phân loại `status_class="5xx"` và metric counter được instrument nhất quán:

```promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[5m])
)
```

Ở đây tỷ lệ là:

```text
error_rate_pct(t) = 100 * 5xx_requests_per_second(t)
                         / all_requests_per_second(t)
```

Đây là **một series có đơn vị % (0–100)** khi cả tử và mẫu hiện diện, mẫu số dương. Nó khác với việc “dải 5xx chiếm bao nhiêu phần diện tích” chỉ bằng cấu hình display vì:

- Tử/mẫu được **định nghĩa rõ**, có thể kiểm tra cùng phạm vi service, environment, route và window.
- Có thể dùng để so với **ngưỡng SLO**, làm một panel **Time series/Stat** riêng và dùng trong evaluation/alerting khi datasource và cơ chế đánh giá hỗ trợ.
- Không phụ thuộc vào việc người xem vô tình ẩn 2xx trong legend, thay đổi stacking group, lọc panel hay một series khác không được đưa vào biểu đồ.
- Khi mẫu số bằng 0, **tỷ lệ không xác định**; không được mặc nhiên hiển thị 0% rồi cho là không lỗi.
- Nếu series 5xx hoàn toàn không tồn tại do exporter chỉ phát series sau khi có lỗi, một truy vấn PromQL chọn đúng label đó có thể trả **không có series** chứ không tự trả số 0. Cần thiết kế cách biểu diễn không lỗi nhưng có traffic **dựa trên instrumentation và no-data policy thực tế**; không điền 0 bừa bãi.

**Lưu ý phân loại:** 4xx thường thuộc về lỗi phía client hoặc nghiệp vụ tùy hệ thống, không mặc nhiên là “lỗi ứng dụng” theo SLI. Cách tính SLI phải dựa trên hợp đồng dịch vụ, không dựa vào việc mã nào được tô đỏ trong biểu đồ.

## 8. Vì sao không nên xếp chồng p95, tỷ lệ và throughput?

Stacking chỉ có ý nghĩa cộng dồn khi các series **cùng đại lượng và cùng đơn vị**, các thành phần có thể cộng hợp lý tại cùng timestamp.

| Ví dụ nhóm series | Có nên stack? | Lý do |
| --- | --- | --- |
| Request rate theo status class, các nhóm phân loại loại trừ nhau | **Có**, Normal hoặc 100% tùy câu hỏi | Các nhóm cộng thành tổng request rate nếu tập đầy đủ |
| CPU usage cores theo container trong một pod | **Có thể**, Normal | Các giá trị cùng `cores` và cộng có nghĩa khi cùng thời điểm, tránh đếm trùng |
| Tổng bytes/s theo các loại traffic rời nhau | **Có thể**, Normal hoặc 100% | Cùng đơn vị, nhưng cần xác định phân hoạch traffic |
| p95 latency của `api` và `worker` | **Không** | Phân vị latency không cộng được để tạo latency tổng hệ thống |
| Tỷ lệ lỗi `%` và request rate `req/s` | **Không** | Trộn đơn vị; tổng không có ý nghĩa |
| 80% CPU, 60% memory, 40% disk | **Không** | Mỗi tỷ lệ có mẫu số/công suất khác nhau; cộng thành 180% là sai |
| Gauge queue depth theo nhiều hàng đợi độc lập | **Có thể** | Hữu ích nếu mỗi hàng đợi rời nhau và tổng số job chờ có ý nghĩa |
| Số log lines/s theo level | **Có thể**, với chú thích đúng | Tập log records được phân loại theo level có thể cộng; không được gọi là request error rate |

**Đặc biệt:** “% mỗi service” không mặc nhiên nên đưa vào 100% stacked chart. Ví dụ hai instance mỗi instance có CPU utilization 80% và 90% tính trên **hai mức CPU limit khác nhau**. Chuẩn hóa tiếp bằng 100% stacking chỉ tạo **tỷ lệ giữa hai con số %**, không cho biết tổng mức sử dụng so với capacity. Nếu mục tiêu là CPU của cụm, hãy tính `used_cores / available_cores` hoặc đại lượng đúng trên toàn bộ capacity.

### 8.1. Tỷ trọng (share) khác tỷ lệ sử dụng (utilization)

Nếu một tenant dùng 20 CPU cores và tenant khác dùng 30 cores, một biểu đồ 100% stacked cho biết tenant thứ nhất chiếm **40% tổng 50 cores đang được quan sát**. Nó **không** nói hệ thống đang sử dụng 40% capacity. Nếu cluster có 200 cores khả dụng, tổng CPU sử dụng mới là **25% capacity**. Hai mẫu số khác nhau phải được thể hiện bằng hai phép đo hoặc hai panel riêng.

## 9. Mẫu số đổi hoặc thiếu series: bẫy lớn nhất của 100%

100% stacked chart **luôn được chuẩn hóa theo tổng các series hiện có trong nhóm**, nên có thể che đi thay đổi từ nguồn dữ liệu.

### 9.1. Lưu lượng sụt một nửa nhưng tỷ trọng không đổi

Ở 09:00 lưu lượng 100 req/s, 5xx 2 req/s; ở 09:01 lưu lượng 50 req/s, 5xx 1 req/s. Cả hai đều **2% lỗi 5xx** nhưng số lỗi tuyệt đối khác nhau. Bên ngoài biểu đồ 100%, bạn cần thêm panel **Total requests/s** hoặc Normal stack để nhìn thấy mức tải.

### 9.2. Series biến mất trong thời gian scrape/ingest bị lỗi

Giả sử các series 2xx và 4xx vẫn có dữ liệu, còn series 5xx đột nhiên **không trả mẫu** do nhãn thay đổi hoặc scrape thiếu. Dải 5xx có thể biến mất và 100% chart sẽ phân phối lại tỷ trọng cho các series còn lại. Điều đó **không chứng minh 5xx bằng 0**.

Dùng **Inspect → Data** và query tổng lưu lượng để so sánh. Nếu tổng các nhóm không khớp tổng gốc, phải điều tra labels, coverage và data quality. Không dùng interpolation hoặc nối null như bằng chứng chắc chắn về trạng thái của series bị mất.

### 9.3. Tổng bằng 0

Nếu `T(t)=0`, phép tính `x_i(t)/T(t)` không xác định. Hành vi render có thể khác giữa phiên bản hoặc khi missing values được xử lý. Không sử dụng vùng trống/số liệu 0 được fill để suy ra **0% lỗi**; đi kèm panel **traffic** và quy tắc no-data phù hợp.

### 9.4. Một nhóm được thêm mới

Giả sử từ 10:00 service bắt đầu phát sinh `3xx` nhưng trước đó query chỉ hiển thị 2xx, 4xx, 5xx. Khi thêm series 3xx, **tỷ trọng của các nhóm khác giảm** ngay cả khi các giá trị `req/s` tuyệt đối không đổi. Với dashboard so sánh trước/sau deploy, phải giữ nhất quán phạm vi phân nhóm, tập labels và query khi diễn giải biến động.

## 10. Timestamp, điểm thiếu và cách Grafana xử lý stacking

Xếp chồng đặt nhiều series cạnh nhau ở cùng **trục thời gian**. Trong dữ liệu thực, các series có thể có timestamp lệch hoặc cửa sổ tính toán khác nhau; Grafana plugin/transformations có thể căn chỉnh chúng thành frames/fields cho Time series.

- **Cùng time range:** một series truy vấn 5 phút gần nhất và series khác dùng toàn bộ 1 giờ không nên cộng vào một “tổng” mà không hiểu rõ từng timestamp.
- **Cùng ngữ nghĩa cửa sổ:** `rate(...[1m])` và `rate(...[15m])` cùng đơn vị req/s nhưng độ mượt khác nhau; so sánh tỷ trọng có thể gây hiểu lầm.
- **Cùng step/resolution:** giá trị hiển thị có thể được đánh giá ở các mốc khác nhau; hiểu rõ việc alignment trước khi tin tổng.
- **Không đánh đồng `null` với `0`:** thiếu mẫu không phải một giá trị đo bằng 0.
- **Không sửa mất mẫu bằng `connect null values` mà quên ngữ nghĩa:** tùy chọn trình bày đường nối có thể che khoảng trống dữ liệu.

Trong **Explore**, xác minh query cho từng nhóm có trả đúng số series và nhãn. Trong **Panel Inspect → Data**, xem frames/fields, timestamps và giá trị trước/sau transformations nếu phiên bản hỗ trợ. Nếu một panel stacked có diện tích lạ, hãy đổi tạm sang **Off** hoặc **Table** trong bản thực hành để đọc **giá trị thực** trước.

### 10.1. Dữ liệu dạng dài, dạng rộng và multi-frame

Một datasource có thể trả:

- **Dạng dài (long):** `time | status_class | requests_per_second`, mỗi hàng là một nhóm ở một thời điểm.
- **Dạng rộng (wide):** `time | 2xx | 4xx | 5xx`, mỗi cột numeric là một nhóm.
- **Multi-frame:** một frame cho mỗi `status_class` với time/value/labels riêng.

Grafana có thể hiển thị cùng hình học stacked area từ những hình dạng khác nhau nếu dữ liệu được chuẩn hóa đúng. **Stacking không phải phép pivot**; nếu thiếu series hoặc join sai khóa, chọn Normal hay 100% không sửa được lỗi mô hình dữ liệu.

## 11. Số âm, counter reset và giới hạn của cộng dồn

Các ví dụ request rate ở trên dùng **giá trị không âm**. Với một số dữ liệu thực (delta vào/ra, chênh lệch tồn kho, thay đổi cân bằng tài khoản), series có thể âm:

- Normal stacking có thể hiển thị các phần dương/âm ở hai phía trục 0; “chiều cao tổng” khi ấy **không được diễn giải giống tổng các phần dương**.
- Với 100% stacking, tỷ lệ giữa số âm và tổng đại số có thể không còn là “phần trăm của một tập hữu hạn” theo nghĩa thông thường. Cách xử lý dương/âm phụ thuộc thuật toán vẽ/phiên bản; **không dùng 100% composition cho dữ liệu mang dấu** nếu chưa xác minh ý nghĩa.
- Với counters Prometheus, dùng **`rate()` hoặc `increase()`** theo mục tiêu, không lấy hiệu số mẫu tùy ý rồi xếp chồng như throughput; cần xử lý **counter reset**.
- Với histogram bucket dạng tích lũy `le`, các bucket đã **bao gồm các giá trị của bucket trước**; **không xếp chồng trực tiếp** các bucket tích lũy vì sẽ đếm trùng. Cần tính histogram/quantile hoặc các khoảng không trùng nhau bằng phép toán phù hợp trước khi trình bày.

Khi biến “tổng” không có ý nghĩa toán học, điều chỉnh màu hoặc fill opacity không thể làm nó có ý nghĩa.

## 12. Có nên dùng 100% stacking với Loki và Tempo?

### 12.1. Loki: tỷ trọng số dòng log không phải tỷ trọng request lỗi

Nếu các log stream của Loki có nhãn `level` được gắn **một lần cho mỗi log record** và nhóm `info/warn/error` bao trùm tập dữ liệu muốn phân tích, một LogQL metric query có thể tính log lines/s theo level:

```logql
sum by (level) (
  rate(
    {service_name="checkout",level=~"info|warn|error"}[5m]
  )
)
```

Vẽ **Normal** để biết tổng log lines/s và số dòng lỗi/giây, hoặc **100%** để biết mức **tỷ trọng log lines** theo level. Nhưng:

- Đây là **log lines**, không tự là số request, vì một request có thể tạo nhiều log records, hoặc không có log.
- Các level bị loại (`debug`, `fatal`...) và stream thiếu nhãn `level` **không góp vào mẫu số**. Tổng 100% chỉ đúng cho tập đã chọn.
- Log sampling/retention và pipeline ingest có thể làm phân bố các level trong tập quan sát khác thực tế.

Dùng Explore để xem log cụ thể, không kết luận tỷ lệ lỗi SLO tăng chỉ vì phần màu đỏ của “error logs (%)” lớn hơn.

### 12.2. Tempo: trace sampling làm lệch tỷ trọng

Tempo lưu traces/spans, có thể được tìm kiếm trong Explore để điều tra. Nếu hệ thống cung cấp **span metrics** hoặc một nguồn metrics sinh từ traces, có thể vẽ số lượng spans theo `status`. Nhưng tỷ trọng ở biểu đồ 100% khi trace data có **sampling** chỉ nói về **các spans/traces được quan sát theo chính sách lấy mẫu**, không mặc nhiên đại diện cho tất cả request.

Đặc biệt, “30% sampled traces có lỗi” không đồng nghĩa “30% requests lỗi” nếu chính sách sampling giữ lại traces lỗi nhiều hơn traces thành công. Muốn đo request/error SLI, dùng nguồn metrics/phép đo có coverage và mẫu số đúng; dùng Tempo để mở một trace cụ thể, không để phần trăm stacking thay việc xem span và dependency.

## 13. Thiết kế dashboard hai panel bổ trợ nhau

Một cấu trúc dễ hiểu cho người trực ca:

| Panel | Dữ liệu | Hiển thị | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **HTTP requests/s by status** | Các rate `2xx`, `4xx`, `5xx` và các status class còn lại | Time series **Normal** | Tổng traffic và số request theo loại thay đổi ra sao? |
| **HTTP status composition (%)** | Cùng các rate theo status class | Time series **100%** | Tỷ trọng từng nhóm thay đổi lúc nào? |
| **Checkout 5xx error rate (%)** | Query tử = 5xx rate, mẫu = all request rate | Time series **không stack** hoặc Stat | SLI 5xx là bao nhiêu, có vượt ngưỡng đã định nghĩa không? |
| **Latency p95 (ms)** | Histogram quantile hoặc metric được tính đúng | Time series **không stack** | Độ trễ có tăng cùng lúc với lỗi không? |

Nếu diện tích màn hình hạn chế, ưu tiên **Normal + SLI tỷ lệ lỗi** hơn việc chỉ dùng 100% stacked panel. Panel 100% rất hữu ích khi câu hỏi chính liên quan cơ cấu như `status_class`, `region` hoặc `tenant`, nhưng **không bao giờ thay thế** một panel tổng traffic khi mục tiêu cần biết ảnh hưởng về số lượng.

**Đặt nhãn đúng phạm vi:** “100% of selected HTTP responses” hữu ích hơn “100% requests” khi query lọc một số route hoặc status class. Không đánh dấu vùng 100% như một dấu hiệu “all healthy”; đó chỉ là chuẩn hóa hình học.

## 14. Thực hành có hướng dẫn trong Grafana

Thực hiện trên dashboard thực hành hoặc bản sao được phép chỉnh sửa. Nếu không có Prometheus với metric `http_requests_total` phù hợp, có thể dùng datasource khác trả về ba series không âm theo time; giữ nguyên logic so sánh Normal với 100%.

### Bước 1 — Xác định dữ liệu nguồn

Trong **Explore**, chọn Prometheus, khoảng `Last 30 minutes`, query theo `status_class` ở phần 6. Kiểm tra số series, labels, đơn vị và dấu hiệu No data. Nếu không có nhãn này, dùng metric tương đương của môi trường hoặc dữ liệu minh họa ở phần 3 để phân tích lý thuyết; **đừng coi query ví dụ là metric chắc chắn có sẵn**.

### Bước 2 — Xác nhận phép cộng

Chạy query tổng request rate ở phần 6. Tại cùng timestamp, so sánh tổng các series theo status class với tổng request rate. Nếu chênh lệch lớn, kiểm tra thiếu nhóm, query filters, time range, step, label combinations hoặc missing values trước khi chọn 100%.

### Bước 3 — Tạo panel Normal

Thêm một panel **Time series**, đặt `Stack series = Normal`, bật fill ở mức nhìn rõ và gắn đúng unit `req/s`. Trong tooltip tại mốc có traffic cao, ghi lại từng giá trị và tổng. Hãy tự giải thích điều gì xảy ra nếu tổng giảm 50% nhưng tỷ trọng không đổi.

### Bước 4 — Tạo panel 100%

Nhân bản panel trong bản thực hành (nếu tính năng có), đổi tên thành **HTTP status composition (%)** và chọn `Stack series = 100%`. Không đổi query hoặc time range giữa hai panel; đối chiếu ở đúng timestamp. Xác minh tổng diện tích đã chuẩn hóa theo nhóm và nhận diện dải 5xx. Nếu ở một mốc không có dữ liệu, ghi là **thiếu/không xác định**, không tự gọi là 0% lỗi.

### Bước 5 — Tính tỷ lệ 5xx riêng

Dùng PromQL tỷ lệ ở phần 7 để tạo panel **5xx error rate (%)**; dùng unit dạng **Percent (0–100)** nếu query đã nhân 100. Quan sát trường hợp mẫu số bằng 0 hoặc series 5xx không tồn tại, kiểm tra trạng thái No data và traffic thay vì điền 0 vô điều kiện. So với phần 5xx của chart 100% khi dữ liệu đủ nhóm và cùng phạm vi; nếu khác, tìm lý do.

### Bước 6 — Kiểm tra legend, tooltip và Inspect

Mở **Panel Inspect → Data/Query** nếu có quyền. Xác nhận raw series không thay đổi giữa Normal và 100%, timestamps khớp, labels đúng, không có transformation bất ngờ. Thử ẩn một series bằng tương tác legend **chỉ trong bản thực hành**, xem biểu đồ có đổi mẫu số hiển thị không; hành vi có thể khác theo phiên bản. Đừng giả định các giá trị dùng cho SLI đã thay đổi theo giao diện.

### Bước 7 — Lưu và điều tra chéo

Lưu dashboard bằng **Save dashboard** sau khi áp dụng thay đổi ở editor. Từ thời điểm 5xx tăng, mở Explore với cùng time range để đối chiếu logs Loki và traces Tempo nếu môi trường có correlation. Để điều tra request lỗi, dùng trace ID/span cụ thể khi được cung cấp; không suy ra nguyên nhân gốc chỉ từ một vùng 100% stacked area. Nếu dashboard được provision bằng Git/file, cập nhật theo quy trình nguồn quản lý hoặc dùng bản sao có quyền lưu.

## 15. Case study: nhìn 100% và bỏ qua sự cố mất traffic

Lúc 09:00, dịch vụ checkout nhận **100 req/s**, trong đó **2 req/s** trả 5xx. Lúc 09:01, một upstream bị mất kết nối và một nửa request **không còn đến ứng dụng checkout**; metrics tại checkout chỉ còn **50 req/s**, trong đó **1 req/s** là 5xx. Hai thời điểm vẫn có **5xx chiếm 2% trong các request đến checkout**.

Nếu người trực ca chỉ xem **100% stacked status chart**, cơ cấu vẫn `90% 2xx, 8% 4xx, 2% 5xx` và có thể tưởng hệ thống ổn định. Nhưng trên **Normal stack**, chiều cao tổng đã giảm 100 → 50 req/s. Dù metric ở checkout không đủ chứng minh upstream hỏng, sự khác biệt gợi ý điều tra thêm traffic ở gateway/load balancer, logs kết nối và traces từ phía caller nếu có.

Đến 09:02, tổng traffic trở về **100 req/s** nhưng số 5xx tăng lên **30 req/s**. Lúc này 100% stacked chart cho thấy tỷ trọng 5xx **30%**, còn Normal cho thấy số request lỗi tuyệt đối **30 req/s**. Cả hai đều có giá trị, nhưng một trong hai đơn lẻ sẽ bỏ sót thông tin quan trọng.

**Kết luận điều tra đúng:**

1. Kiểm tra **total traffic** ở các điểm đo khác nhau: gateway, ứng dụng checkout và dependency; không giả định tất cả request đều đến được checkout.
2. Xác minh **5xx SLI** bằng tử/mẫu số thích hợp, không lấy tỷ trọng của tập series thiếu nhóm.
3. Đối chiếu **p95 latency, saturation, logs và traces** cùng khoảng thời gian để tìm nguyên nhân, như timeout hoặc connection pool cạn.
4. Khi tình trạng hồi phục, xác nhận **cả khối lượng phục vụ lẫn tỷ lệ lỗi** trở về mức mong đợi.

Bài học: **100% stacked chart có thể che mất sự suy giảm quy mô**, trong khi **Normal stacked chart có thể làm biến động cơ cấu khó nhận ra** khi tổng quá lớn. Hai góc nhìn bổ sung nhau, không loại trừ nhau.

## 16. Lỗi phổ biến và cách sửa

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Dùng 100% stack để kết luận request volume ổn định | Biểu đồ đã chuẩn hóa tổng thành 100% | Đặt panel total req/s hoặc Normal bên cạnh |
| Gọi biên trên dải 4xx là tỷ lệ 4xx | Biên trên là **tỷ lệ tích lũy** của các dải bên dưới | Đọc độ dày dải, tooltip và dữ liệu gốc |
| Stack p95 latency của nhiều instance | P95 không cộng được | Tính histogram quantile đúng nghĩa và hiển thị từng series |
| Stack CPU%, memory%, disk% thành 100% | Khác mẫu số/công suất; phần trăm không cộng được | Tính utilization theo từng tài nguyên với capacity đúng |
| Dùng 100% stack trên một tập status đã lọc thiếu nhóm | 100% chỉ phản ánh **tập con**, dễ bị gọi nhầm là tổng | Định nghĩa phạm vi và xác minh tổng gốc |
| Một series biến mất → nghĩ giá trị của nó bằng 0 | Mẫu số của các series còn lại đổi | Kiểm tra No data, labels, scrape, ingest, query |
| Tổng bằng 0 nhưng báo error rate 0% | 0/0 không xác định | Có panel traffic, xử lý no-traffic/no-data rõ ràng |
| Trộn `req/s` với `errors` đếm theo bucket | Cùng cách vẽ nhưng khác đơn vị và cửa sổ | Chuẩn hóa về cùng đơn vị/thời gian trước khi so |
| Biểu diễn counters thô dưới dạng stacking | Tổng counter tích lũy không phải throughput | Dùng `rate()`/`increase()` trước khi tổng hợp |
| Xếp chồng histogram buckets tích lũy | Đếm trùng do cấu trúc bucket `le` | Chuyển thành nhóm rời nhau hoặc tính histogram đúng |
| Dùng 100% stack của logs/traces sampled để suy SLO request | Mẫu số khác request thực tế | Dùng metrics/SLI phù hợp, hiểu sampling |
| Đổi cả query, time range và stacking một lúc | Không biết vì sao hình vẽ thay đổi | Thử từng thay đổi một và đối chiếu Inspect |

## 17. Checklist và bài tập tự kiểm tra

Trước khi dùng stacked Time series để ra quyết định vận hành, hãy đánh dấu:

- [ ] Mỗi series có **cùng đơn vị** và **có thể cộng có ý nghĩa** tại cùng timestamp.
- [ ] Tôi biết các nhóm có **rời nhau và bao phủ đúng tổng mong muốn** hay không.
- [ ] Tôi phân biệt được **Normal (giá trị tuyệt đối)** với **100% (tỷ trọng)**.
- [ ] Tôi đọc đúng **độ dày dải** thay vì nhầm với biên trên tích lũy.
- [ ] Tôi đã xác nhận **tổng gốc** bằng một query riêng, không chỉ tin hình vẽ.
- [ ] Tôi xử lý đúng **No data, null, tổng bằng 0, label bị thiếu và data gaps**.
- [ ] Tôi không trộn **rate, count, percentile, percent utilization** trong một nhóm stacking.
- [ ] Tôi dùng **SLI/tỷ lệ được tính ở query** cho threshold/alert, không dựa vào một phép normalize hiển thị.
- [ ] Tôi có panel **traffic/saturation** bổ trợ nếu biểu đồ 100% có thể che quy mô.
- [ ] Tôi đã kiểm tra Preview/Inspect và liên kết Explore → Loki/Tempo khi có sự cố.

**Bài tập 1 — tính bằng tay:** Một API có 200 req/s, gồm 160 req/s 2xx, 20 req/s 4xx và 20 req/s 5xx. Năm phút sau, lưu lượng còn 100 req/s với 80 req/s 2xx, 10 req/s 4xx và 10 req/s 5xx. Hãy tính chiều cao Normal stack và tỷ trọng 100% cho từng thời điểm. Giải thích vì sao biểu đồ 100% gần như không thay đổi dù hệ thống bị giảm tải.

**Bài tập 2 — tìm mẫu số đúng:** Trên dashboard, chỉ có 2xx và 5xx được đưa vào 100% stack; 4xx bị lọc ra. Lúc 10:00 có 90 req/s 2xx, 8 req/s 4xx, 2 req/s 5xx. Tỷ trọng 5xx **trong biểu đồ** là bao nhiêu? Tỷ lệ 5xx trên **tất cả HTTP responses** là bao nhiêu? (Gợi ý: hai mẫu số lần lượt là `92` và `100` req/s.) Nêu rõ tại sao hai câu trả lời khác nhau.

**Bài tập 3 — điều tra mất series:** Một panel 100% stacked đột ngột hiển thị dải 5xx biến mất trong khi traffic ở gateway ổn định. Nêu ba giả thuyết và những query/Inspect checks cần dùng để phân biệt **thật sự không còn lỗi** với **thiếu telemetry hoặc lọc sai**. Bạn sẽ dùng Loki và Tempo như thế nào để thu thập bằng chứng mà không nhầm log count/trace sampling với request-rate SLI?

**Ghi nhớ:** **Normal stacking trả lời “tổng là bao nhiêu, mỗi nhóm đóng góp bao nhiêu đơn vị?”**; **100% stacking trả lời “mỗi nhóm chiếm bao nhiêu phần của tổng đang được vẽ?”**. Luôn xác định **mẫu số, đơn vị, thời điểm và tính đầy đủ của các series**. Một biểu đồ đẹp chỉ hữu ích khi người xem không nhầm **tỷ trọng** với **lưu lượng hoặc độ tin cậy của dịch vụ**.

