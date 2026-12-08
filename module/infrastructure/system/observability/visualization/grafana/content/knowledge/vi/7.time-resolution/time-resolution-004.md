# Thiết lập khoảng thời gian riêng và dịch thời gian cho panel

## 1. Vì sao một dashboard cần nhiều góc nhìn thời gian?

Khi điều tra dịch vụ `checkout` trong Grafana, người vận hành có thể muốn xem **lỗi HTTP 5xx trong 15 phút gần nhất**, **xu hướng độ trễ trong 6 giờ** và **lưu lượng cùng khung giờ tuần trước**. Nếu mọi panel bắt buộc dùng một khoảng thời gian, ít nhất một câu hỏi sẽ khó được trả lời: khoảng ngắn giúp phản ứng nhanh nhưng thiếu bối cảnh, còn khoảng dài giúp thấy xu hướng nhưng dễ làm mờ bất thường tức thời.

Grafana cho phép dùng **time range chung của dashboard** và, trong các tình huống phù hợp, thiết lập **Relative time** hoặc **Time shift** ở mức panel. Bài học thuộc chương **Thời gian và độ phân giải** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module sử dụng Grafana để truy vấn và trực quan hóa metrics, logs, traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích, qua Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning nhằm phân tích sự cố hệ thống.

Sau bài này, bạn có thể:

1. Phân biệt khoảng thời gian tương đối, tuyệt đối và thời gian thực tế mà từng panel truy vấn.
2. Đặt **Relative time** để một panel xem cửa sổ riêng.
3. Đặt **Time shift** để một panel xem giai đoạn trong quá khứ.
4. Phân biệt **Time shift của panel** với toán tử **`offset` trong PromQL**.
5. Giữ nhất quán mốc thời gian, timezone và độ phân giải khi so sánh dữ liệu.
6. Kiểm chứng cấu hình trên UI/Explore và chẩn đoán kết quả bất ngờ, kể cả `No data`.

> **Ý tưởng chính:** Khoảng thời gian của panel là một phần của **định nghĩa phép quan sát**. Hai panel dùng cùng một PromQL nhưng khác time range hoặc time shift đang trả lời những câu hỏi khác nhau.

## 2. Ba lớp thời gian cần phân biệt

| Lớp | Thiết lập thường gặp | Phạm vi tác động | Ví dụ |
| --- | --- | --- | --- |
| **Dashboard time range** | Time picker: `Last 6 hours` hoặc From/To tuyệt đối | Các panel thông thường trên dashboard | Toàn dashboard xem sáu giờ gần nhất |
| **Panel Relative time** | Query options → `Relative time` | Thay khoảng tương đối của một panel được cấu hình | Panel lỗi chỉ xem 15 phút gần nhất |
| **Panel Time shift** | Query options → `Time shift` | Dịch cửa sổ thời gian panel về một giai đoạn khác | Panel lưu lượng xem cùng khoảng tuần trước |

Các lớp này khác với **cửa sổ phép tính trong truy vấn**, như `[5m]` của PromQL `rate()`. Chẳng hạn:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

- `Last 6 hours` quyết định phạm vi các điểm trên biểu đồ trong sáu giờ.
- `[5m]` yêu cầu tính tốc độ bằng các mẫu trong cửa sổ **năm phút tại mỗi thời điểm đánh giá**.
- `Time shift = 1w` khiến panel truy vấn một giai đoạn đã lùi một tuần.
- **Độ phân giải/step** quyết định khoảng cách giữa những lần đánh giá tạo thành các điểm hiển thị.

Nếu chỉ nhìn `[5m]` rồi kết luận panel đang hiển thị năm phút gần nhất, bạn đã nhầm **cửa sổ tính toán** với **khoảng thời gian biểu đồ**.

### 2.1. Mô hình thời gian với ví dụ cụ thể

Giả sử đồng hồ hệ thống đang là **14:00 ngày 12/05** (mốc minh họa, không phải thời gian hiện tại).

| Cấu hình | Khoảng thời gian hiệu lực dự kiến |
| --- | --- |
| Dashboard `Last 6 hours`, panel không override | 08:00–14:00 ngày 12/05 |
| Panel `Relative time = 15m`, không shift | 13:45–14:00 ngày 12/05 |
| Panel `Relative time = 1h`, `Time shift = 1d` | 13:00–14:00 ngày 11/05 |
| Panel dùng dashboard `Last 6 hours` và `Time shift = 1w` | Cửa sổ 6 giờ tương ứng của tuần trước |

Các phép dịch trong ví dụ giả định cách hiểu khoảng cố định và múi giờ thống nhất. Khi so sánh theo *ngày lịch* qua thời điểm đổi giờ mùa hè (DST), “lùi 24 giờ” và “cùng giờ địa phương của ngày trước” có thể không hoàn toàn trùng nhau.

```mermaid
flowchart TD
  D["Dashboard range: Last 6 hours"] --> P1["Panel A: kế thừa Last 6 hours"]
  D --> P2["Panel B: Relative time 15m"]
  D --> P3["Panel C: Relative time 1h + Time shift 1d"]
  P1 --> E1["Xu hướng dài: phát hiện thời điểm bắt đầu"]
  P2 --> E2["Tình trạng gần hiện tại"]
  P3 --> E3["Cùng khung giờ ngày trước"]
```

## 3. Khoảng thời gian tương đối và tuyệt đối

### 3.1. Relative time: khoảng trượt theo hiện tại

Một khoảng **tương đối** được tính từ thời điểm đánh giá, thường như `Last 5 minutes`, `Last 1 hour` hoặc `Last 24 hours`. Khi dashboard tự refresh, cửa sổ này **trượt về phía trước** theo đồng hồ.

Ví dụ, panel giám sát tỷ lệ lỗi trong 15 phút gần nhất sẽ bỏ dần những điểm cũ và thêm điểm mới. Phù hợp với quan sát trực ca, nhưng hai lần mở cùng dashboard có thể cho số liệu khác nhau đơn giản vì chúng diễn ra ở hai thời điểm.

**Ưu điểm:** luôn theo sát hiện tại. **Giới hạn:** khó lặp lại phép kiểm chứng một sự cố lịch sử nếu không ghi lại mốc thời gian tuyệt đối.

### 3.2. Absolute time: cố định From và To

Khoảng **tuyệt đối** dùng mốc bắt đầu và kết thúc cụ thể, ví dụ từ **13:00 đến 14:00 ngày 12/05**. Khi cần điều tra lại một sự cố hoặc kiểm chứng kết quả trước/sau thay đổi cấu hình, hãy chọn khoảng tuyệt đối đã biết có dữ liệu.

**Điểm rất quan trọng trong Grafana:** cấu hình **Relative time** và **Time shift** của panel thông thường chỉ có hiệu lực khi **dashboard đang dùng khoảng thời gian tương đối**. Khi time picker của dashboard chuyển sang **khoảng tuyệt đối**, các time overrides ở cấp panel có thể **không được áp dụng**. Điều này là hành vi cần kiểm tra theo phiên bản và data source đang dùng, không phải bằng chứng panel bị hỏng.

Vì vậy:

- Muốn thử panel overrides, bắt đầu bằng dashboard `Last 6 hours` hoặc một khoảng tương đối khác.
- Muốn tái hiện chính xác sự cố lịch sử, dùng khoảng tuyệt đối và xác minh thời gian truy vấn thực tế; đừng mặc định `Time shift` vẫn đang hoạt động.
- Nếu cần lùi thời gian **ở mức truy vấn** khi dashboard dùng khoảng tuyệt đối, cân nhắc phép dịch được hỗ trợ bởi ngôn ngữ truy vấn (ví dụ `offset` của PromQL), và kiểm chứng mốc dữ liệu thực.

### 3.3. Múi giờ hiển thị và dấu thời gian

Grafana có thể trình bày thời gian theo timezone của browser, một timezone cấu hình hoặc UTC tùy dashboard và phiên bản. Trong khi đó, telemetry thường được lưu/truy vấn theo timestamp tuyệt đối.

Nếu người xem ở Việt Nam và đồng nghiệp ở UTC cùng mở biểu đồ, họ có thể thấy **nhãn giờ khác nhau cho cùng một timestamp**. Trước khi đối chiếu hai ảnh chụp hoặc kết luận “dịch 7 giờ”, hãy kiểm tra timezone dashboard, timezone của người dùng, query time range và time format.

Một số so sánh “cùng ngày tuần trước” chịu ảnh hưởng DST ở những khu vực có đổi giờ. Khi độ chính xác theo giờ địa phương quan trọng, ghi rõ **timezone** và xác minh ngày/giờ tuyệt đối ở hai đầu khoảng.

## 4. Thiết lập Relative time riêng cho một panel

**Tình huống:** Dashboard `Checkout Overview` đang xem sáu giờ gần nhất để hiểu xu hướng. Panel `5xx hiện tại` cần tập trung vào **15 phút cuối**.

Thực hiện theo giao diện Grafana thường gặp:

1. Mở dashboard và chọn khoảng thời gian chung **Last 6 hours**.
2. Chọn **Edit** cho panel cần cấu hình; bảo đảm bạn có quyền sửa dashboard.
3. Trong **Query options** hoặc phần thiết lập thời gian của panel tương ứng phiên bản, tìm **Relative time**.
4. Nhập `15m`.
5. Chạy/áp dụng query, quan sát **phạm vi thời gian của panel** và kết quả hiển thị.
6. Lưu panel/dashboard; tải lại dashboard để xác minh thiết lập đã được lưu.

Cú pháp khoảng thời gian thường sử dụng những đơn vị ngắn gọn như `m` (phút), `h` (giờ), `d` (ngày), `w` (tuần). Giá trị `15m` đại diện khoảng **15 phút gần nhất**. Khi thực hành với một phiên bản cụ thể, hãy dùng đúng cú pháp mà trường Relative time trong UI chấp nhận.

### 4.1. Relative time thay đổi điều gì?

Nếu panel dùng Prometheus:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

Khi Relative time đổi từ `6h` sang `15m`, **câu PromQL giữ nguyên**, nhưng Grafana yêu cầu các điểm ở **15 phút gần nhất** thay cho 6 giờ. `rate(...[5m])` vẫn sử dụng cửa sổ tính tốc độ năm phút tại mỗi thời điểm.

**Không nhầm:** đặt Relative time thành `15m` không có nghĩa mỗi điểm trên biểu đồ là tổng request trong 15 phút; phép đo vẫn là **requests/s** vì truy vấn dùng `rate()`.

### 4.2. Thiết lập theo mục đích vận hành

| Panel | Relative time gợi ý trong lab | Lý do |
| --- | --- | --- |
| Tỷ lệ lỗi gần hiện tại | `15m` | Nhìn nhanh đợt suy giảm mới |
| Xu hướng p95 | `6h` | Thấy thời điểm bắt đầu và kéo dài |
| RPS/traffic | Kế thừa dashboard | Đối chiếu với nhiều chỉ số trong cùng khung |
| Thống kê sử dụng theo tuần | `7d` nếu dữ liệu đủ | Quan sát xu hướng dài hơn |
| Logs sự cố đang diễn ra | Cửa sổ ngắn có ngữ cảnh | Giảm lượng log và tăng khả năng tìm liên quan |

Những khoảng trên là **ví dụ thiết kế**, không phải giá trị đúng cho mọi hệ thống. Tần suất scrape, tốc độ ingest, retention, SLO và loại sự cố quyết định khoảng nào phù hợp.

## 5. Thiết lập Time shift để nhìn về quá khứ

**Time shift** dịch cửa sổ thời gian của panel so với khoảng nó sẽ dùng nếu không dịch. Ví dụ, đặt `1w` thường phục vụ nhu cầu xem **cùng cửa sổ thời gian của tuần trước**.

### 5.1. Thao tác trên panel

1. Mở dashboard với **time range tương đối**, ví dụ `Last 1 hour`.
2. Chọn panel → **Edit**.
3. Trong **Query options**, tìm **Time shift**.
4. Nhập `1w` để lùi cửa sổ về tuần trước.
5. Xác minh nhãn thời gian/khung truy vấn và kết quả dữ liệu.
6. Đặt tiêu đề panel phản ánh giai đoạn đang quan sát, ví dụ **“Checkout RPS — cùng giờ tuần trước”**, rồi Save.

Một giá trị Time shift như `1d` hay `1w` **không tự tạo chuỗi thứ hai** trong panel. Nó thay đổi **cửa sổ truy vấn của panel đó**. Nếu muốn so sánh *hiện tại* và *tuần trước*, hãy tổ chức hai panel phù hợp hoặc sử dụng phép dịch trong **một truy vấn riêng** như `offset` của PromQL (mục 7).

### 5.2. Kết hợp Relative time và Time shift

Giả sử dashboard đang hiển thị `Last 6 hours` nhưng một panel được đặt:

```text
Relative time: 1h
Time shift:    1d
```

Panel này hướng tới **một giờ tương ứng của ngày trước**, chứ không còn là sáu giờ gần nhất. Nếu thay Time shift bằng `1w`, panel hướng tới **một giờ tương ứng của tuần trước**.

| Relative time | Time shift | Ý định |
| --- | --- | --- |
| `15m` | Không đặt | Quan sát tình trạng gần hiện tại |
| `1h` | `1d` | Xem một giờ tương ứng ngày trước |
| `6h` | `1w` | Xem sáu giờ tương ứng tuần trước |
| Kế thừa dashboard `Last 24h` | `1w` | Xem cửa sổ 24 giờ tương ứng tuần trước |

**Cảnh báo về diễn giải:** Nếu dashboard đã chuyển sang **From/To tuyệt đối**, time overrides cấp panel có thể bị bỏ qua. Kiểm tra **effective time range** thực tế trong Query inspector thay vì chỉ nhìn cấu hình đã nhập.

### 5.3. Time shift không làm tăng thời gian lưu dữ liệu

Nếu Prometheus chỉ lưu metrics trong 7 ngày, đặt Time shift `30d` không tạo ra dữ liệu 30 ngày trước. Panel có thể trả `No data` vì dữ liệu đã bị retention loại bỏ. Điều tương tự xảy ra với logs trong Loki và traces trong Tempo.

**No data** còn có thể xuất phát từ labels không khớp, nguồn ngừng hoạt động, sampling, quyền truy cập hoặc biến dashboard. Phải kiểm tra từng nguyên nhân trước khi cho rằng cách dịch thời gian sai.

## 6. Phân biệt Time shift của panel và `offset` trong PromQL

Hai cơ chế cùng được dùng để nghiên cứu quá khứ nhưng hoạt động ở lớp khác nhau.

| Tiêu chí | Panel Time shift | PromQL `offset` |
| --- | --- | --- |
| Nơi cấu hình | Query options của panel | Bên trong từng biểu thức PromQL |
| Tác động | Dịch khoảng thời gian được yêu cầu cho **panel** | Chỉ định đọc các mẫu ở thời điểm lùi so với lúc đánh giá biểu thức đó |
| Dùng với nhiều query | Các query trong panel có thể chịu cùng time override | Query nào có `offset` thì query đó được dịch |
| Dùng để so sánh hiện tại/quá khứ trong cùng panel | Không tự tạo hai chuỗi | Có thể viết A hiện tại, B `offset 1w` rồi hiển thị cùng trục thời gian đánh giá |
| Phụ thuộc nguồn | Cấp Grafana, cần source/plugin hỗ trợ range | Cú pháp riêng của PromQL |
| Khi dashboard dùng khoảng tuyệt đối | Panel time overrides thường không được áp dụng | Vẫn có thể áp dụng trong PromQL hợp lệ với mốc đánh giá đã chọn |

### 6.1. Ví dụ PromQL cho hiện tại và tuần trước

**Query A — hiện tại:**

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

**Query B — cùng khung đánh giá nhưng dùng mẫu một tuần trước:**

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m] offset 1w
  )
)
```

Prometheus tính hai biểu thức tại **các timestamp đánh giá giống nhau**, trong khi query B dùng mẫu đã lùi một tuần. Vì vậy, khi Grafana vẽ hai kết quả cùng panel, ta có thể so sánh **xu hướng tuần này** với **giá trị tuần trước được căn theo thời điểm đánh giá hiện tại**. Cần đặt legend rõ ràng, ví dụ **“Hiện tại”** và **“Tuần trước (offset 1w)”**.

Không nên hiểu điểm B gắn nhãn 14:00 trên trục biểu đồ là **quan sát phát sinh lúc 14:00 hôm nay**; đó là giá trị được lấy từ khung tương ứng một tuần trước. Nếu export kết quả sang báo cáo bên ngoài, cần giữ mô tả offset để không đánh tráo timestamp đánh giá với timestamp mẫu nguồn.

**Lưu ý về cú pháp:** `offset 1w` đặt **sau range vector selector** `[5m]` trong ví dụ, như `metric[5m] offset 1w`. Không chèn `offset` tùy tiện vào vị trí không được PromQL chấp nhận.

### 6.2. Khi nào nên dùng hai panel, khi nào dùng hai query?

- **Hai panel:** một panel hiện tại, một panel Time shift `1w`. Phù hợp khi muốn người xem biết rõ **mỗi panel lấy dữ liệu ở thời điểm nào**, tránh lẫn hai thời kỳ trên cùng một trục.
- **Một panel với A và B offset:** phù hợp khi muốn **so sánh đường biến động đã căn theo giờ trong ngày/tuần**, chẳng hạn xác định RPS lúc 14:00 thứ Ba này khác nhiều so với 14:00 thứ Ba tuần trước hay không.
- **Một panel với nhiều truy vấn khác nguồn:** chỉ làm khi các kết quả có ý nghĩa và kiểu dữ liệu tương thích; time shift không tự đồng bộ metrics, logs, traces thành một đại lượng.

## 7. Khoảng thời gian của panel và độ phân giải query

**Độ dài khoảng xem** và **độ phân giải điểm dữ liệu** liên quan nhưng không đồng nhất.

Giả sử một time series có khoảng xem `6h` và Grafana yêu cầu khoảng 720 điểm: bước lấy mẫu gợi ý vào khoảng 30 giây. Nếu đổi sang `24h` và giữ số điểm tương tự, bước có thể trở thành khoảng 120 giây. Đây là **minh họa phép chia đơn giản**; số điểm thực tế còn phụ thuộc data source, query options và cách backend xử lý.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Dashboard / panel time range** | Tổng cửa sổ dữ liệu cần xem | `Last 6h` |
| **Step / interval** | Khoảng giữa những thời điểm đánh giá | 30s, 1m, 2m |
| **Max data points** | Gợi ý số điểm phù hợp cho panel | 720 điểm |
| **Min interval** | Giới hạn bước tối thiểu được áp dụng theo nguồn/cấu hình | 15s, 1m |
| **Range selector trong PromQL** | Cửa sổ các mẫu dùng tính toán tại một điểm | `[5m]` |
| **`$__rate_interval`** | Macro Grafana hữu ích cho `rate()` Prometheus | Cửa sổ dựa vào cấu hình scrape/độ phân giải |

### 7.1. Vì sao biểu đồ “mượt” hơn khi kéo dài time range?

Khi mở từ `Last 15m` sang `Last 30d`, độ phân giải/step thường thay đổi; một số nguồn có thể downsample hoặc trả dữ liệu có độ thưa khác. Các đỉnh lỗi ngắn có thể khó nhìn thấy, nhất là nếu panel áp phép **average** hoặc những phép gộp làm mờ spike.

Đừng suy luận “sự cố biến mất” chỉ vì biểu đồ 30 ngày trông phẳng hơn. Hãy quay lại khoảng ngắn có độ phân giải phù hợp, kiểm tra các phép tổng hợp và đối chiếu logs/traces quanh thời điểm nghi ngờ.

### 7.2. `$__rate_interval` và cửa sổ `rate()`

Một truy vấn dùng trong Grafana có thể viết:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

Macro `$__rate_interval` giúp chọn khoảng tính `rate()` hợp lý theo cấu hình Grafana/Prometheus, thay vì cố định `[1m]` ngay cả khi scrape chậm. Tuy nhiên:

- Nó **không thay thế** time range của panel.
- Khoảng tính `rate()` vẫn ảnh hưởng độ nhạy với thay đổi đột ngột.
- Giá trị macro có thể khác khi độ phân giải hoặc thông số nguồn thay đổi.
- Khi đối chiếu tuần này/tuần trước, cần biết **hai biểu thức có cùng cửa sổ tính toán** hay không.

Với một dashboard dùng để giám sát triệu chứng ngắn, chọn time range nhỏ nhưng cửa sổ `rate()` quá dài có thể làm “loãng” một đỉnh lỗi; chọn cửa sổ quá ngắn so với chu kỳ scrape có thể khiến query thiếu mẫu.

## 8. Tác động tới Prometheus, Loki và Tempo

### 8.1. Prometheus: metrics theo thời gian

Với Prometheus, time range quyết định **những thời điểm đánh giá** mà Grafana yêu cầu. Time shift hoặc `offset` cho phép lấy dữ liệu trong các giai đoạn khác nhau. Truy vấn `rate()`, `increase()` và histogram quantile cần được hiểu theo **cửa sổ tính toán**, labels và đơn vị.

Ví dụ, cùng một metric `http_requests_total`:

- Panel “RPS 15 phút gần nhất” nhằm phát hiện bất thường mới.
- Panel “RPS sáu giờ” nhằm xác định lúc xu hướng thay đổi.
- Panel “RPS cùng giờ tuần trước” dùng để đối chiếu tính chu kỳ.

Việc request rate giữa hai ngày khác nhau **không tự chứng minh** một bản deploy gây lỗi; cần kiểm tra lưu lượng, lịch làm việc, các thay đổi khác và đặc điểm nguồn dữ liệu.

### 8.2. Loki: logs theo mốc sự kiện

Một truy vấn Loki trong Explore hoặc panel logs có thể là:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Nếu dashboard chỉ cho xem 15 phút gần đây, các timeout xảy ra hai giờ trước sẽ không xuất hiện, dù chúng vẫn còn trong Loki. Mở rộng hoặc dịch khoảng thời gian giúp tìm logs phù hợp với thời điểm metric báo lỗi.

Muốn đếm log theo cửa sổ, có thể dùng:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Giá trị này là **số dòng log khớp trong mỗi cửa sổ năm phút**, không phải số HTTP requests lỗi. Khi dịch thời gian, retention của Loki và nhãn log thực tế quyết định có dữ liệu hay không.

### 8.3. Tempo: traces và khoảng tìm kiếm

Traces có timestamp riêng của các spans. Khi truy tìm trace trong Tempo, khoảng thời gian phù hợp giúp **giới hạn phạm vi tìm kiếm**; với trace ID cụ thể có thể mở trực tiếp nếu dữ liệu còn được lưu và người dùng có quyền truy cập.

Một trace xảy ra lúc 13:10 không trở thành trace “hiện tại” chỉ vì panel/time range được time shift. Khi chuyển từ một panel metrics đã dịch thời gian tới Explore/Tempo, cần truyền **mốc thời gian của sự cố thực tế** và trace ID nếu có. Đặc biệt, data links tùy cấu hình có thể truyền khoảng dashboard thay vì khoảng override hiệu lực của panel; luôn **kiểm tra thời gian ở trang đích**.

### 8.4. Liên kết tín hiệu phải giữ đúng ngữ cảnh thời gian

```mermaid
flowchart LR
  A["Panel: Error rate<br/>Cùng giờ tuần trước"] --> B["Data link"]
  B --> C["Loki Explore<br/>Thời gian tuần trước"]
  C --> D["Tempo trace<br/>trace_id có thật"]
```

Bước chuyển đúng cần giữ **service**, **environment**, **time range hiệu lực** và định danh tương quan nếu có. Một liên kết mở Loki với “Last 15m” hiện tại trong khi biểu đồ nguồn đang xem tuần trước có thể trả `No data`, khiến người điều tra đưa ra kết luận sai.

## 9. Thực hành 1: ba panel với những cửa sổ khác nhau

**Giả định lab:** Grafana có data source Prometheus và metric counter `http_requests_total` với labels `service`, `environment`, `status`; có dữ liệu đủ cũ để thử dịch thời gian. Tên metric/nhãn chỉ minh họa, phải kiểm tra trong Explore và thay bằng dữ liệu của môi trường.

**Mục tiêu:** tạo dashboard có ba panel để trả lời ba câu hỏi khác nhau.

| Panel | Câu hỏi | Cấu hình thời gian |
| --- | --- | --- |
| **A — RPS xu hướng** | Lưu lượng thay đổi thế nào trong sáu giờ qua? | Kế thừa dashboard `Last 6h` |
| **B — 5xx gần đây** | Lỗi có tăng trong 15 phút cuối? | `Relative time = 15m` |
| **C — RPS hôm qua** | Cùng khung 1 giờ hôm qua có lượng truy cập thế nào? | `Relative time = 1h`, `Time shift = 1d` |

### Bước 1 — Tạo khoảng chung

Trong time picker, chọn `Last 6 hours`. Ghi rõ timezone đang dùng. Tắt hoặc giữ tự động refresh tùy lab; nếu tự refresh, các cửa sổ tương đối sẽ tiếp tục trượt theo hiện tại.

### Bước 2 — Panel A kế thừa dashboard

Tạo panel Time series với PromQL:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Đặt unit requests/s và tiêu đề **Checkout RPS — 6 giờ**. Không nhập Relative time hay Time shift. Kiểm tra đường biểu diễn có dữ liệu từ khung sáu giờ.

### Bước 3 — Panel B xem 15 phút gần nhất

Tạo panel Time series cho HTTP 5xx/s:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

Trong Query options, nhập `Relative time = 15m` và để trống Time shift. Đặt title **Checkout 5xx/s — 15 phút**. Nếu không có series 5xx, đừng tự đánh dấu “0 lỗi”; kiểm tra cách metric trả dữ liệu, nhãn và mốc thời gian.

### Bước 4 — Panel C xem một giờ của ngày trước

Sao chép query RPS của panel A vào panel C. Đặt `Relative time = 1h` và `Time shift = 1d`. Đổi tiêu đề **Checkout RPS — cùng giờ hôm qua**.

Đối chiếu thời điểm hiển thị/khung truy vấn: nó phải hướng tới một giờ tương ứng của ngày trước trong điều kiện dashboard đang dùng time range tương đối.

### Bước 5 — Lưu và kiểm chứng

Save dashboard, tải lại trang, kiểm tra từng panel giữ đúng Relative time/Time shift. Có thể dùng **Query inspector / Panel inspect** để xem thời gian request và dữ liệu trả về tùy phiên bản Grafana. Nếu đổi dashboard sang một khoảng **tuyệt đối**, ghi lại hành vi các panel overrides; đừng diễn giải khác biệt như lỗi dữ liệu mà chưa xem phạm vi query thực tế.

**Tiêu chí đạt:** A, B, C có câu hỏi và tiêu đề đúng; A dùng sáu giờ, B dùng 15 phút, C dùng một giờ của ngày trước; các query/units đúng và người học giải thích được vì sao ba panel có thể cho số khác nhau.

## 10. Thực hành 2: so sánh hiện tại với tuần trước trong một panel

**Mục tiêu:** hai đường time series trên cùng một trục thời gian đánh giá, một đường là lưu lượng hiện tại, đường còn lại dùng mẫu tuần trước.

### Bước 1 — Chọn dashboard time range

Chọn `Last 2 hours` với dữ liệu hiện tại và dữ liệu tương ứng một tuần trước đều có sẵn. Trong panel so sánh, **không bật Time shift cấp panel**, vì ta muốn hiển thị cả hai tập ngay trong một panel.

### Bước 2 — Tạo query A và B

Dùng **Query A** là PromQL tốc độ yêu cầu hiện tại:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

**Query B** cùng công thức, nhưng thêm `offset 1w`:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m] offset 1w
  )
)
```

Đặt legend A = **“Hiện tại”**, B = **“Tuần trước (dịch 1w)”**. Cùng một metric, cùng bộ lọc, cùng đơn vị requests/s và cùng cửa sổ `rate()` giúp so sánh có nghĩa.

### Bước 3 — Kiểm tra kết quả

Nếu A có dữ liệu, B trống, kiểm tra thời gian lưu của Prometheus: dữ liệu tuần trước có thể đã hết retention. Nếu hai đường gần giống nhau, chưa đủ kết luận không có sự cố; cần kiểm tra cả error rate, latency và tình trạng người dùng.

### Bước 4 — Diễn giải biểu đồ cho đúng

Đường B được **căn lên các thời điểm đánh giá hiện tại** bằng `offset`. Người đọc phải nhìn legend hoặc mô tả để biết B là dữ liệu cũ. Khi xuất biểu đồ vào báo cáo, luôn ghi rõ một đường là “tuần trước” để tránh coi cả hai là số đo phát sinh cùng ngày.

## 11. Kiểm chứng thời gian truy vấn bằng Explore và inspector

Khi chưa chắc panel đang dùng khoảng nào, kiểm tra bằng quan sát và dữ liệu hơn là chỉ dựa vào cảm giác về hình dáng biểu đồ.

### 11.1. Những thông tin nên ghi

| Hạng mục | Giá trị cần đối chiếu |
| --- | --- |
| Dashboard time picker | Relative hay absolute; From/To |
| Timezone | Browser/UTC hoặc timezone dashboard |
| Panel Relative time | Ví dụ `15m`, `1h` hoặc để trống |
| Panel Time shift | Ví dụ `1d`, `1w` hoặc để trống |
| Data source và query | PromQL/LogQL/TraceQL hoặc nguồn tương thích |
| Query interval / step | Độ phân giải đánh giá |
| Query range selector | Cửa sổ `rate()`, `count_over_time()` nếu có |
| Đầu mốc và cuối mốc query hiệu lực | Timestamp được gửi đến data source |
| Retention | Dữ liệu quá khứ còn tồn tại không? |

### 11.2. Quy trình kiểm tra

1. Mở panel có override và ghi lại cấu hình Relative time/Time shift.
2. Mở **Panel inspect / Query inspector** nếu phiên bản hỗ trợ để xem query/request, thời gian và trạng thái.
3. Dùng **Explore** với data source tương ứng, chọn **khoảng tuyệt đối bằng đúng khung thời gian hiệu lực của panel** rồi chạy cùng query để đối chiếu.
4. Nếu kết quả khác, so sánh kỹ **step**, **interval**, phép tổng hợp, biến, nhãn, kiểu **instant/range**, và các transformations/field options.
5. Kiểm tra dữ liệu cũ còn trong retention; một query trả `No data` tuần trước không chứng minh Time shift sai.

**Không mặc định Explore tự mang theo mọi time override của panel** khi mở từ liên kết hoặc chức năng điều hướng. Hãy kiểm tra From/To ở Explore trước khi so sánh.

## 12. Các lỗi hay gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Đã đặt `Relative time = 15m` nhưng thấy dữ liệu 6h | Dashboard đang chọn From/To tuyệt đối; thay đổi chưa Save; bản Grafana/plugin khác | Chuyển dashboard về relative range, đọc Query options và inspect |
| Đã đặt `Time shift = 1w` nhưng đồ thị trống | Dữ liệu quá cũ, hết retention, query không có mẫu | Kiểm tra đúng khung tuần trước trong Explore |
| Biểu đồ ngày trước trông như hiện tại | Chưa có shift hiệu lực, hoặc query kết quả không thay đổi nhiều | Xác minh timestamp truy vấn thay vì chỉ nhìn hình |
| So sánh hôm nay/tuần trước lệch một giờ | DST, timezone hoặc dùng khoảng cố định khác lịch địa phương | Ghi mốc tuyệt đối và timezone; xác định cần so sánh kiểu nào |
| Graph rất “mượt” khi xem một tuần | Step lớn, dữ liệu downsample hoặc phép tính cửa sổ quá dài | Thu hẹp time range, kiểm tra interval/step và query |
| Panel RPS thấp khác thường sau đổi range | Khác `rate()` window, thiếu mẫu, scrape gap | Kiểm tra `[5m]` hoặc `$__rate_interval` và chất lượng dữ liệu |
| Time series không thấy spike ngắn | Độ phân giải thấp, phép aggregate làm mờ | Zoom vào khoảng ngắn, kiểm tra logs và đơn vị |
| Panel có Time shift mở Loki Explore lại hiện logs bây giờ | Data link chỉ truyền dashboard range hoặc bỏ mất mốc hiệu lực | Kiểm tra liên kết và time range ở trang đích |
| PromQL offset trả số nhưng interpretation sai | Đọc timestamp đánh giá như thời điểm phát sinh dữ liệu tuần trước | Ghi rõ “offset 1w” trong legend/description |
| Cùng giờ hôm qua có ít traffic, hôm nay nhiều | Có thể khác lưu lượng thực hoặc điều kiện nghiệp vụ | So sánh cùng ngày làm việc, deploy, SLO và các tín hiệu khác |
| Người xem tưởng hai panel đang cùng khoảng | Tiêu đề không nói rõ override | Nêu “15 phút”, “hôm qua”, “tuần trước” trong title |
| Dashboard đã lưu nhưng override biến mất khi triển khai lại | Provisioning/file JSON chưa được cập nhật | Sửa nguồn cấu hình quản lý và xác minh sau đồng bộ |

## 13. Thiết kế dashboard dễ hiểu khi có nhiều khoảng thời gian

Khi dashboard có nhiều panel dùng time overrides, người xem có thể không biết tại sao đồ thị không trùng thời điểm với time picker chung. Một số nguyên tắc thiết kế:

- **Ghi phạm vi trong tiêu đề:** “HTTP 5xx — 15 phút”, “Checkout p95 — 6 giờ”, “RPS — cùng giờ tuần trước”.
- **Hạn chế override tùy tiện:** nếu hai chỉ số cần đối chiếu đồng thời, mặc định để cùng khoảng thời gian; chỉ dùng override khi có lý do rõ ràng.
- **Phân biệt so sánh và điều tra:** panel so sánh tuần trước phục vụ phát hiện khác biệt; điều tra một sự cố thật cần mở logs/traces đúng mốc xảy ra.
- **Giữ đơn vị phù hợp:** kết quả request rate vẫn là requests/s dù time range khác; tỷ lệ lỗi phải có mẫu số và cửa sổ tương ứng.
- **Giữ ngữ cảnh khi bấm liên kết:** truyền đúng service, environment và **mốc thời gian hiệu lực** để tránh sang Explore ở giai đoạn không liên quan.
- **Kiểm tra với người xem dashboard:** người vận hành có thể nói đúng hai panel đang mô tả cùng thời điểm hay hai thời điểm khác nhau không?
- **Cân nhắc quyền và provisioning:** người dùng cần có quyền xem nguồn telemetry trong khoảng đã dịch; khi dashboard được quản lý bằng file, chỉnh sửa trên UI có thể bị ghi đè khi đồng bộ lại.

Time shift **không phải alerting**. Một dashboard xem “cùng giờ tuần trước” không có nghĩa alert rule cũng so sánh tuần trước; alerting có query, điều kiện và cửa sổ đánh giá riêng cần được cấu hình và kiểm chứng độc lập.

## 14. Bài tập kiểm tra nhanh

**Tình huống A.** Dashboard đang ở `Last 24 hours`. Panel có `Relative time = 15m`, `Time shift` để trống. Hỏi panel muốn xem gì?

**Gợi ý trả lời:** 15 phút gần hiện tại, miễn là dashboard time range tương đối và override có hiệu lực. Nó không phải “15 phút đầu” của 24 giờ.

**Tình huống B.** Dashboard ở `Last 6 hours`. Panel có `Relative time = 1h` và `Time shift = 1w`. Hỏi panel muốn xem gì?

**Gợi ý trả lời:** khoảng một giờ tương ứng một tuần trước, không phải một giờ gần hiện tại. Cần xác minh thời gian gửi tới data source và retention.

**Tình huống C.** Người học muốn vẽ RPS hôm nay và RPS tuần trước trong **một panel** cùng trục giờ hiện tại. Chọn cách nào?

**Gợi ý trả lời:** viết hai PromQL cùng bộ lọc, trong đó query tuần trước dùng `offset 1w`; đặt legend rõ. Panel Time shift đơn lẻ sẽ không tự tạo hai series hiện tại/quá khứ.

**Tình huống D.** Dashboard đang dùng From/To tuyệt đối, người học sửa Time shift nhưng không thấy kết quả khác. Có phải lỗi Prometheus?

**Gợi ý trả lời:** chưa đủ bằng chứng. Time overrides của panel thường không tác dụng khi dashboard dùng range tuyệt đối. Trước hết xem Query inspector và thử với time picker tương đối.

**Tình huống E.** Panel xem `Last 7d` với rate `[5m]`; người học nói “vì chart bảy ngày nên rate được tính trên bảy ngày”. Đúng hay sai?

**Gợi ý trả lời:** sai. Range `Last 7d` chọn phạm vi thời điểm đánh giá; `[5m]` là cửa sổ tính rate ở từng điểm. Step/độ phân giải lại là một thông số khác.

## 15. Checklist trước khi lưu dashboard

1. Dashboard đang dùng **relative** hay **absolute** time range? Người xem có hiểu giới hạn của panel overrides không?
2. Relative time của panel có đúng câu hỏi cần trả lời không, ví dụ phát hiện tức thời hay quan sát xu hướng?
3. Time shift có được ghi rõ trong tiêu đề/mô tả; có đủ dữ liệu quá khứ để truy vấn không?
4. Có nhầm Time shift với `offset` của PromQL hay với cửa sổ `rate()[5m]` không?
5. Query đã thống nhất labels, environment, service, units và kiểu metric khi so sánh chưa?
6. Khi khoảng thời gian thay đổi, step, max data points và `$__rate_interval` có làm số đo thay đổi ý nghĩa không?
7. Khi bấm sang Loki/Tempo, time range có giữ **đúng giai đoạn đã dịch** không?
8. Timezone và DST có ảnh hưởng tới phép so sánh theo giờ địa phương không?
9. Kết quả `No data` đã được phân biệt với 0, mất nguồn và hết retention chưa?
10. Dashboard đã Save/reload hoặc được cập nhật đúng nguồn provisioning, có thể kiểm chứng lại bằng Explore/inspector chưa?

## 16. Tổng kết

Thiết lập **Relative time** giúp một panel xem một khoảng gần hiện tại khác với dashboard; **Time shift** giúp panel chuyển cửa sổ về một giai đoạn quá khứ; còn toán tử **`offset` trong PromQL** có thể dịch dữ liệu riêng cho từng truy vấn để so sánh hai thời kỳ trên cùng trục đánh giá.

Sử dụng hiệu quả các cơ chế này đòi hỏi phân biệt **khoảng thời gian**, **cửa sổ tính toán**, **độ phân giải** và **timezone**. Khi dashboard kết nối Prometheus, Loki, Tempo, việc mang đúng thời điểm từ panel metrics sang logs/traces quan trọng không kém việc vẽ đúng biểu đồ. Một dashboard đáng tin cậy luôn cho người vận hành biết **đang xem giai đoạn nào, dữ liệu có đủ để kết luận không và cần điều tra tiếp tại mốc nào**.
