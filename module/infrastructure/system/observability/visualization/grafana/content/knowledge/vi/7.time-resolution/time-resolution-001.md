# Chọn khoảng thời gian tương đối hoặc tuyệt đối trong Grafana

## 1. Vì sao lựa chọn thời gian quyết định cách đọc dashboard?

Một dashboard Grafana có thể trả cùng một truy vấn nhưng cho kết quả rất khác khi người vận hành chọn **15 phút gần nhất**, **24 giờ gần nhất** hoặc **một khoảng giờ cố định của ngày xảy ra sự cố**. Điều đó không nhất thiết là do backend thay đổi: **phạm vi thời gian** quyết định dữ liệu nào được truy xuất, thời điểm nào được đánh giá và người xem có thể rút ra kết luận gì.

Trong chương **Thời gian và độ phân giải** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, mục tiêu là chọn đúng **khoảng thời gian tương đối (relative time range)** và **khoảng thời gian tuyệt đối (absolute time range)** trước khi phân tích metrics từ Prometheus, logs từ Loki, traces từ Tempo hoặc nguồn tương thích. Kỹ năng này tiếp tục được dùng trong Explore, panel, variables, transformations, data links và dashboard phục vụ điều tra sự cố.

Sau bài học, người học có thể:

1. Phân biệt khoảng thời gian **dịch chuyển theo “bây giờ”** với khoảng thời gian **cố định bằng hai mốc**.
2. Chọn khoảng trượt (rolling window) hoặc ranh giới theo ngày/tuần/tháng phù hợp câu hỏi vận hành.
3. Đọc và nhập thời gian đúng múi giờ; giải thích tại sao giá trị UTC và giờ trên màn hình có thể khác nhau.
4. Áp dụng thời gian chung vào các panel và Explore; phân biệt thời gian dashboard với cửa sổ tính `rate()` và độ phân giải.
5. Giữ được ngữ cảnh thời gian khi liên kết metrics → logs → traces, chia sẻ bằng chứng và tái hiện sự cố.

> **Nguyên tắc:** Để giám sát “ngay lúc này”, ưu tiên khoảng **tương đối**. Để xem lại, đối chiếu và báo cáo **một sự cố đã xảy ra**, ưu tiên khoảng **tuyệt đối** với ngày, giờ và múi giờ rõ ràng. Trong cả hai trường hợp, ghi nhận cửa sổ tính toán và độ tươi dữ liệu trước khi kết luận.

## 2. Hai loại khoảng thời gian và tác động của refresh

### 2.1. Khoảng thời gian tương đối

Khoảng tương đối dùng biểu thức phụ thuộc **thời điểm truy vấn** (thường là `now`). Ví dụ:

- `From: now-15m; To: now` — 15 phút gần nhất.
- `From: now-1h; To: now` — 1 giờ gần nhất.
- `From: now-24h; To: now` — 24 giờ gần nhất.

Nếu lần tải đầu vào lúc **10:00**, khoảng `now-1h → now` tương ứng **09:00–10:00**. Khi Grafana làm mới tại **10:05**, cùng lựa chọn đó được diễn giải thành **09:05–10:05**. Khoảng truy vấn **dịch chuyển** dù người dùng không đổi preset.

Khoảng tương đối phù hợp cho dashboard trực ca, kiểm tra hệ thống sau deploy, hoặc theo dõi số liệu gần hiện tại. Khi bật auto-refresh, Grafana tiếp tục cập nhật dữ liệu trong cửa sổ đang dịch chuyển. Khoảng tương đối không bảo đảm mẫu gần `now` đã có sẵn: độ trễ thu thập, ingest hoặc pipeline vẫn có thể làm xuất hiện vùng trống ở cuối biểu đồ.

### 2.2. Khoảng thời gian tuyệt đối

Khoảng tuyệt đối xác định **hai mốc cụ thể**: `From` và `To` có ngày giờ rõ ràng. Ví dụ, xem sự cố xảy ra ngày 08/12/2026 theo giờ Việt Nam (UTC+07:00):

```text
From: 2026-12-08 09:50:00  (Asia/Ho_Chi_Minh, UTC+07:00)
To:   2026-12-08 10:20:00  (Asia/Ho_Chi_Minh, UTC+07:00)

Tương đương UTC:
From: 2026-12-08T02:50:00Z
To:   2026-12-08T03:20:00Z
```

Khi người xem quay lại dashboard sau một giờ, khoảng này vẫn là **09:50–10:20 của ngày 08/12/2026**. Bấm refresh có thể chạy lại query trên **cùng hai mốc** và thấy dữ liệu backfill hoặc đến muộn, nhưng **không chuyển cửa sổ sang thời điểm hiện tại**.

Khoảng tuyệt đối phù hợp để:

- Tái hiện chính xác spike đã quan sát trong một ca trực.
- Đối chiếu biểu đồ trước/sau một deploy hoặc sự kiện có mốc giờ xác nhận.
- Chuyển một đoạn thời gian cố định từ metrics sang log và trace.
- Chia sẻ bằng chứng để đồng nghiệp xem cùng khung thời gian.
- Lập báo cáo sau sự cố mà kết quả không tự trôi sang ngày khác.

### 2.3. Hình dung sự khác biệt

```mermaid
flowchart TD
    Q{Câu hỏi thời gian}
    Q -->|Trong N phút/giờ gần nhất?| R[Relative: now-N → now]
    Q -->|Vào ngày/giờ đã xác định?| A[Absolute: From cố định → To cố định]
    R --> X[Refresh: cửa sổ tiến theo now]
    A --> Y[Refresh: truy vấn lại cùng cửa sổ]
    X --> M[Dashboard giám sát trực tiếp]
    Y --> I[Điều tra và tái hiện sự cố]
```

| Tiêu chí | Tương đối | Tuyệt đối |
|---|---|---|
| Cách khai báo | Biểu thức như `now-1h`, `now` | Ngày giờ đầy đủ hoặc mốc UTC tương ứng |
| Hai đầu khoảng có dịch chuyển? | Có nếu phụ thuộc `now` và được đánh giá lại | Không, trừ khi người dùng chủ động đổi |
| Auto-refresh | Thường dùng để giám sát dữ liệu mới | Chạy lại cùng khoảng, có thể nhận dữ liệu đến muộn |
| Khả năng tái hiện | Kém nếu chỉ lưu `now-1h` mà không ghi mốc thực | Tốt nếu ghi chính xác ngày giờ/múi giờ |
| Sử dụng điển hình | NOC, live dashboard, hậu deploy | Incident review, postmortem, đối chiếu log/trace |
| Điều cần lưu ý | “Gần nhất” thay đổi liên tục | Hai mốc cố định có thể nằm ngoài retention |

## 3. Cú pháp tương đối, khoảng trượt và ranh giới theo lịch

Grafana hỗ trợ nhập biểu thức thời gian tương đối kiểu `now-5m`, `now-1h` và các dạng làm tròn theo đơn vị lịch như `now/d`. Tùy phiên bản, nguồn, mục cấu hình và giao diện time picker, biểu thức có thể được chọn từ preset hoặc nhập trong chế độ tùy chỉnh.

### 3.1. Những khoảng trượt thông dụng

| From | To | Ý nghĩa | Khi dùng |
|---|---|---|---|
| `now-5m` | `now` | 5 phút gần nhất | Quan sát triệu chứng mới xuất hiện |
| `now-15m` | `now` | 15 phút gần nhất | Theo dõi sau restart/deploy |
| `now-1h` | `now` | 60 phút gần nhất | Xem toàn cảnh một ca xử lý ngắn |
| `now-6h` | `now` | 6 giờ gần nhất | Nhìn biến động tải trong ca |
| `now-24h` | `now` | Đúng 24 giờ gần nhất | So sánh diễn biến theo cửa sổ một ngày |
| `now-7d` | `now` | 7 × 24 giờ gần nhất | Phân tích lịch sử bảy ngày trượt |

**Ví dụ:** tại 10:30 ngày 08/12, chọn `now-24h → now` nghĩa là bắt đầu từ 10:30 ngày 07/12. Nó **không** có nghĩa “toàn bộ ngày hôm qua”. Nếu cần báo cáo theo ngày lịch, dùng ranh giới ngày.

### 3.2. Làm tròn theo ranh giới lịch

Các biểu thức có hậu tố `/d`, `/w`, `/M` được dùng để làm tròn về đầu ngày, đầu tuần, đầu tháng theo cách Grafana xử lý thời gian và múi giờ đã cấu hình. Cần xác nhận lựa chọn timezone và định nghĩa đầu tuần trong môi trường cụ thể khi so sánh báo cáo.

| From | To | Diễn giải |
|---|---|---|
| `now/d` | `now` | Từ đầu ngày hiện tại đến bây giờ |
| `now-1d/d` | `now/d` | Ngày lịch trước đó (hôm qua) |
| `now-7d/d` | `now/d` | Bảy ngày lịch trước đó, không gồm phần ngày hôm nay |
| `now/w` | `now` | Từ đầu tuần đang xét đến hiện tại |
| `now/M` | `now` | Từ đầu tháng hiện tại đến bây giờ |

Các mẫu trên mô tả **khoảng thời gian**; chính sách có bao gồm đúng một điểm dữ liệu nằm ở mốc kết thúc hay không còn phụ thuộc API/query cụ thể. Với báo cáo đếm sự kiện theo SQL, quy ước thực hành thường là nửa mở `[from, to)` để tránh đếm trùng sự kiện ở ranh giới.

**So sánh quan trọng:**

- `now-1d → now`: **24 giờ trượt** (có thể bắt đầu giữa ngày).
- `now-1d/d → now/d`: **ngày lịch hôm qua**.
- `now/d → now`: **ngày hôm nay tính đến hiện tại**, không phải một ngày đầy đủ.

Không coi các khoảng này tương đương chỉ vì cùng có chữ “day”. Ở múi giờ có daylight saving time (DST), một ngày lịch có thể dài **23 hoặc 25 giờ**; khoảng trượt 24 giờ vẫn là 24 giờ. Cần nhất quán múi giờ khi tính thống kê theo ngày.

## 4. Múi giờ: hiển thị cục bộ và thời điểm thực

Grafana thường lưu/truyền thời điểm theo mốc tuyệt đối có thể quy đổi sang UTC, trong khi time picker và trục biểu đồ có thể hiển thị theo **múi giờ của trình duyệt**, **múi giờ dashboard** hoặc **UTC**, tùy cấu hình. Cùng một timestamp có thể hiển thị bằng những giờ khác nhau mà vẫn chỉ là **một thời điểm**.

Ví dụ:

| Biểu diễn | Cùng một thời điểm |
|---|---|
| UTC | `2026-12-08T03:05:00Z` |
| Asia/Ho_Chi_Minh (UTC+07:00) | `2026-12-08 10:05:00` |

Đây là **chênh lệch hiển thị 7 giờ**, không phải metrics hoặc logs bị lệch dữ liệu. Tuy nhiên, nếu một collector, ứng dụng hoặc truy vấn SQL lưu timestamp sai múi giờ rồi gắn nhãn UTC, sai lệch đó là lỗi pipeline thực sự, không thể chữa bằng cách đổi timezone của dashboard.

### Quy trình kiểm tra múi giờ trước khi khóa khoảng tuyệt đối

1. Xem timezone đang dùng trong dashboard/time picker (browser, UTC hay timezone được đặt cụ thể).
2. Xác nhận giờ của sự cố trong nguồn tham chiếu: hệ thống deploy, thông báo incident hoặc log có offset rõ.
3. Chuyển đổi ít nhất một mốc sang UTC; kiểm chứng bằng log hoặc trace đã biết timestamp.
4. Nhập From/To vào time picker với múi giờ thống nhất; ghi rõ offset khi chia sẻ bản báo cáo.
5. Nếu so sánh hai người ở múi giờ khác nhau, ưu tiên **ISO 8601 có offset hoặc `Z`** để tránh mơ hồ.

**Lưu ý với SQL:** cột `timestamp without time zone` không tự mang thông tin offset. Phải thống nhất quy ước lưu dữ liệu và cách macro chuyển khoảng thời gian; đừng giả định mọi cơ sở dữ liệu luôn hiểu “2026-12-08 10:05” là UTC hay giờ Việt Nam.

## 5. Chọn trên giao diện Grafana: dashboard và Explore

Vị trí chính xác và nhãn nút có thể khác theo phiên bản Grafana, nhưng quy trình chung như sau.

### 5.1. Dùng khoảng tương đối trong dashboard

1. Mở dashboard có panel metrics/logs cần theo dõi.
2. Mở **time picker** (thường ở phía trên dashboard).
3. Chọn preset như **Last 15 minutes** hoặc nhập **From `now-15m`, To `now`**.
4. Áp dụng và xem các panel đã cập nhật theo khoảng mới chưa.
5. Chọn refresh interval khi cần dữ liệu mới; khoảng refresh phải phù hợp scrape/ingest và chi phí truy vấn.
6. Kiểm tra tiêu đề time picker và timezone; ghi nhận thời điểm quan sát nếu cần mở lại sự cố về sau.

### 5.2. Dùng khoảng tuyệt đối để điều tra

1. Biết mốc nghi ngờ, ví dụ lỗi xuất hiện **10:05, 08/12/2026, UTC+07:00**.
2. Mở time picker, chọn chế độ **Absolute time range** (hoặc phần nhập khoảng cụ thể).
3. Nhập **09:50–10:20 cùng ngày** theo timezone đang hiển thị; đây là cửa sổ 15 phút trước và sau mốc 10:05.
4. Áp dụng, kiểm tra đường metrics; nếu cần, thu hẹp bằng vùng chọn/zoom trên đồ thị rồi ghi lại From/To cuối.
5. Mở Explore với cùng khoảng để đối chiếu log và trace; không mặc định Explore đã nhận mọi điều chỉnh từ dashboard nếu không đi qua liên kết chuyển ngữ cảnh.
6. Lưu hai mốc và timezone vào ghi chú điều tra hoặc data link; bảo đảm đồng nghiệp có thể tái hiện cùng phạm vi.

### 5.3. Những điều khiển thời gian thường bị nhầm

| Điều khiển | Thay đổi gì? | Không tự thay đổi điều gì? |
|---|---|---|
| **Time picker của dashboard** | Khoảng From/To chung mà panel sử dụng theo cấu hình | Ngữ nghĩa `rate()`, retention backend, cách thu thập dữ liệu |
| **Auto-refresh** | Tần suất dashboard/query được làm mới | Không làm quá trình scrape/ingest chạy nhanh hơn |
| **Zoom/chọn vùng trên đồ thị** | Thu hẹp khoảng From/To để xem một đoạn | Không biến đoạn dữ liệu lỗi thành trace hoặc log tương ứng |
| **Explore time picker** | Khoảng tìm kiếm/truy vấn trong Explore | Không bảo đảm trùng dashboard nếu bạn đổi riêng |
| **Panel relative time / time shift** | Có thể ghi đè hoặc dịch cửa sổ của một panel | Không làm tất cả panel tự đồng bộ |
| **Query step / max data points** | Độ phân giải hoặc số điểm kết quả | Không đồng nghĩa với mở rộng/thu hẹp From/To |
| **Range selector trong PromQL/LogQL** | Cửa sổ dữ liệu để tính từng điểm | Không đồng nghĩa với khoảng dashboard đang hiển thị |

Nếu một panel hiển thị “Last 24 hours” trong khi dashboard đang “Last 1 hour”, hãy kiểm tra **panel time override** hoặc **time shift**. Cần đặc biệt chú ý: ở một số hành vi/phiên bản Grafana, **override thời gian tương đối của panel không áp dụng khi khoảng thời gian dashboard là tuyệt đối**. Vì vậy, luôn xác minh phạm vi query thực gửi thay vì suy đoán từ tiêu đề panel.

## 6. Phân biệt time range, cửa sổ thống kê và độ phân giải

Khi chọn “Last 1 hour”, người học dễ tưởng mỗi điểm trên đồ thị là tổng kết của cả một giờ. Thực tế, **ba khái niệm thời gian khác nhau** có thể cùng xuất hiện:

1. **Dashboard/Explore range (`From–To`):** phần lịch sử được hiển thị và truy vấn, ví dụ `09:00–10:00`.
2. **Cửa sổ tính toán trong query:** ví dụ `rate(counter[5m])` sử dụng dữ liệu trong **5 phút trước mỗi thời điểm đánh giá**.
3. **Step/độ phân giải:** số giây giữa các thời điểm đánh giá query, ví dụ khoảng 30 giây, tùy chiều dài khoảng và cấu hình panel/backend.

```mermaid
flowchart TB
    D[Dashboard range<br/>09:00 → 10:00]
    S[Query step<br/>09:00, 09:00:30, 09:01, ...]
    W[rate counter 5m<br/>cửa sổ nhìn ngược ở từng điểm]
    G[Time series<br/>các điểm kết quả theo timestamp]
    D --> S --> W --> G
```

Ví dụ Prometheus với counter `http_requests_total` (tên metric giả định):

```promql
sum(
  rate(
    http_requests_total{service="checkout",environment="prod"}
    [5m]
  )
)
```

- Nếu dashboard chọn **1 giờ**, Grafana có thể đánh giá query ở nhiều mốc trong giờ đó.
- Ở mốc **10:00**, `rate(...[5m])` ước lượng tốc độ request/giây từ các mẫu counter trong khoảng trước 10:00.
- Dữ liệu trước **From** vẫn có thể cần được backend xem xét để tính toán cửa sổ ở những điểm sát đầu phạm vi.
- Đổi dashboard sang **6 giờ** không biến `[5m]` thành `[6h]`; độ phân giải/step có thể thay đổi tùy quy tắc Grafana.

Grafana có các biến/macro hỗ trợ theo ngữ cảnh như `$__interval`, `$__range` và `$__rate_interval`. Khi viết PromQL dùng `rate()`, `$__rate_interval` thường phù hợp vì có xét yếu tố scrape interval và độ phân giải để tránh cửa sổ quá ngắn; song phải kiểm tra dữ liệu thực, cấu hình Min interval và mục tiêu thống kê. `$__range` mô tả độ dài phạm vi dashboard, không mặc nhiên là giá trị hợp lý để đặt vào mọi `rate()`.

### 6.1. Khoảng thời gian dài hơn không luôn cho số liệu “chính xác hơn”

Ví dụ khi chuyển từ **Last 30 minutes** sang **Last 30 days**, Grafana có thể giảm mật độ điểm hoặc backend dùng downsampling/retention tiers. Đồ thị trông mượt hơn vì mất chi tiết ngắn hạn; một spike 20 giây có thể khó nhận ra. Muốn điều tra một thời điểm cụ thể, hãy **thu hẹp bằng khoảng tuyệt đối** quanh mốc đó và kiểm tra xem backend còn giữ mẫu đủ mịn không.

### 6.2. Vì sao thay From/To đôi khi không thấy dữ liệu mới?

- **Scrape interval:** Prometheus chỉ có mẫu theo nhịp scrape; truy vấn quá sát `now` có thể chưa có mẫu mới nhất.
- **Ingestion delay:** log Loki hoặc trace Tempo có thể xuất hiện sau thời gian phát sinh sự kiện.
- **Retention:** phạm vi tuyệt đối quá cũ có thể đã ngoài thời hạn lưu trữ.
- **Sampling:** Tempo có thể không lưu tất cả request, kể cả khi khoảng tìm kiếm đúng.
- **Timezone/clock skew:** timestamp sự kiện từ host có đồng hồ lệch có thể nằm ngoài khoảng dự kiến.
- **Cardinality và filter:** query dùng label/tenant sai không trả kết quả dù thời gian hợp lệ.

Do đó, thay đổi time picker là một bước kiểm chứng, không phải cách sửa tất cả lỗi pipeline.

## 7. Áp dụng vào Prometheus, Loki và Tempo

### 7.1. Prometheus: metrics trong cửa sổ trượt hoặc mốc cố định

Một panel Time series hiển thị tỷ lệ lỗi 5xx của `checkout` có thể dùng:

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

Giả sử query và labels tồn tại, kết quả là **tỷ lệ 0–1** và panel đặt unit **Percent (0.0–1.0)**. Với khoảng tương đối `now-1h → now`, người trực theo dõi diễn biến tỷ lệ lỗi một giờ gần nhất. Khi phát hiện spike 10:05, chuyển sang khoảng tuyệt đối **09:50–10:20** để đối chiếu với log và traces.

**Chú ý loại query:** Prometheus **Range query** đánh giá biểu thức ở nhiều thời điểm để vẽ đường. **Instant query** đánh giá một lần tại một thời điểm; nó **không** tương đương truy vấn tất cả giá trị trong một khoảng. Nếu biểu thức Instant có `rate(...[5m])`, nó vẫn cần dữ liệu của cửa sổ 5 phút trước thời điểm đánh giá. Chọn From/To không tự làm một Instant query trở thành biểu đồ lịch sử.

Nếu mẫu số bằng 0 hoặc thiếu dữ liệu, tỷ lệ có thể không hữu dụng. **Không diễn giải No data như tỷ lệ lỗi 0%**.

### 7.2. Loki: dùng khoảng đủ bao phủ cả thời điểm phát log và thời gian ingest

Trong Explore, chọn Loki và tìm các log của `checkout`:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Khi điều tra spike 10:05, đặt khoảng tuyệt đối **09:50–10:20** giúp thấy log liên quan cùng giai đoạn. Query chỉ hoạt động nếu `service`, `environment` là **stream labels** đúng và nội dung log có chuỗi `timeout`. Nếu app ghi `Timeout` hoặc JSON có field khác, phải đổi filter. Timestamp log do pipeline cung cấp có thể khác thời điểm Loki nhận dữ liệu; không mặc định độ trễ ingest làm timestamp sự kiện tự dịch theo.

Loki cũng có thể trả chuỗi số từ log, ví dụ số dòng `timeout` mỗi giây:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Khoảng dashboard quyết định **các thời điểm đánh giá**; `[5m]` quyết định **cửa sổ tính tốc độ log** ở mỗi điểm. Đơn vị ở đây là **log lines/second**, không phải HTTP requests/second. Với phạm vi rất dài, truy vấn quét logs có thể nặng, vì vậy hãy chọn selector, time range và độ phân giải phù hợp.

### 7.3. Tempo: tìm trace theo giai đoạn sự cố hoặc trace ID

Một biểu thức TraceQL đơn giản để tìm trace có service phù hợp:

```traceql
{ resource.service.name = "checkout" }
```

Khi tìm kiếm traces bằng thuộc tính, **time range** giúp giới hạn giai đoạn cần quét trong dữ liệu còn được lưu. Tuy nhiên, kể cả khoảng chính xác, trace có thể không xuất hiện vì **sampling**, mất trace context, thiếu thuộc tính tìm kiếm hoặc hết retention. Nếu đã có **trace ID** từ một dòng log, hãy dùng chức năng truy vấn trace ID để kiểm tra trực tiếp theo khả năng của nguồn/plugin; không suy ra một trace nhất định phải xuất hiện trong mọi tìm kiếm theo thuộc tính.

**Thời gian của trace** có thể bao gồm nhiều span ở các dịch vụ khác nhau và kéo dài qua mốc biên; nên để **khoảng đệm** quanh giờ nghi ngờ thay vì chỉ truy vấn một phút chính xác. Mốc start/end của trace và timestamp các span cần được đối chiếu với metrics/logs trong cùng timezone.

### 7.4. SQL và nguồn khác

Với plugin SQL hỗ trợ macro Grafana, có thể dùng bộ lọc thời gian để truy vấn trong phạm vi được chọn. Ví dụ PostgreSQL:

```sql
SELECT
  $__timeGroupAlias(created_at, '5m'),
  COUNT(*) AS orders_in_bucket
FROM orders
WHERE $__timeFilter(created_at)
GROUP BY 1
ORDER BY 1;
```

Đây là ví dụ cho **nguồn PostgreSQL được Grafana hỗ trợ**, không phải cú pháp SQL chung cho Prometheus/Loki/Tempo. `$__timeFilter` đưa ngữ cảnh time picker vào query, còn `$__timeGroupAlias` tạo bucket 5 phút; cần kiểm tra kiểu timestamp, timezone và việc dùng cùng timezone ở mọi tầng. Cột `orders_in_bucket` là **số đơn trong mỗi bucket**, không phải đơn/giây.

## 8. Liên kết tín hiệu và giữ nguyên mốc điều tra

Một dashboard điều tra sự cố có giá trị khi người trực có thể đi từ biểu đồ bất thường đến log và trace **đúng thời điểm và đúng đối tượng**. Đó là lý do time range phải được truyền có kiểm soát khi thiết lập data links, derived fields và các liên kết Explore.

```mermaid
flowchart LR
    M[Prometheus<br/>5xx tăng lúc 10:05]
    T[Absolute window<br/>09:50 → 10:20<br/>UTC+07]
    L[Loki<br/>timeout logs]
    R[Tempo<br/>trace_id / span waterfall]
    M --> T --> L
    L -->|trace_id| R
```

Quy trình ví dụ:

1. Dashboard ban đầu chọn **Last 1 hour**, quan sát tỷ lệ lỗi `checkout` tăng lúc 10:05.
2. Chuyển sang **Absolute 09:50–10:20 (08/12/2026, UTC+07:00)**. Xác minh lại giờ và timezone.
3. Sang Explore, dùng **cùng hai mốc** để tìm logs liên quan; kiểm tra nhãn `service` và `environment` đúng với metrics.
4. Từ một log có `trace_id`, mở trace trong Tempo nếu đường liên kết, quyền và retention hỗ trợ.
5. Khi chia sẻ, ghi **From/To theo ISO 8601 hoặc UTC**, kèm thông tin hệ thống, query và những giới hạn (sampling, data lag).
6. Khi quay lại sự cố sau nhiều ngày, dùng cùng mốc tuyệt đối; nếu trace đã quá retention thì ghi nhận hạn chế thay vì điều chỉnh ngẫu nhiên để “tìm cho thấy”.

**Cẩn thận với link:** một URL dashboard có thể giữ khoảng tương đối (`now-1h`) hoặc khoảng tuyệt đối (mốc timestamp), tùy cách tạo và tùy chọn chia sẻ. Khi người nhận mở URL tương đối vào ngày khác, họ sẽ thấy **một giờ gần nhất của ngày họ mở**, không phải một giờ chứa sự cố ban đầu. Hãy kiểm tra URL/link thực tế trước khi đưa vào postmortem.

## 9. So sánh hai giai đoạn: cùng độ dài chưa đủ

Khi phân tích “trước và sau deploy”, ta thường cần hai cửa sổ có thể so sánh:

| Câu hỏi | Thiết kế thời gian phù hợp | Điều kiện bổ sung |
|---|---|---|
| Triệu chứng còn kéo dài trong 30 phút gần đây? | `now-30m → now` | Refresh, ingest lag, nhãn môi trường |
| Sự cố lúc 10:05 bắt đầu và kết thúc khi nào? | Absolute 09:50–10:20, có thể zoom thêm | Mốc sự kiện, timezone, retention |
| Hôm qua có bao nhiêu request? | `now-1d/d → now/d` theo timezone báo cáo | Chỉ số request count, ranh giới ngày |
| 24 giờ vừa qua có tải cao hơn không? | `now-24h → now` | Cùng cách tính, unit, độ phân giải |
| So trước/sau deploy 10:00 | Hai cửa sổ tuyệt đối trước và sau deploy | Cùng độ dài, traffic mix, ngày trong tuần, point of measurement |
| So cùng giờ tuần trước | Dải thời gian và time shift nếu plugin/panel hỗ trợ | Khác biệt theo thứ trong tuần, ngày nghỉ, DST |

**Không thể chỉ dựa vào độ dài thời gian** để kết luận nguyên nhân. So sánh error ratio trong giờ có 10.000 request với giờ chỉ có 10 request dễ làm hiểu sai độ tin cậy thống kê. Query có thể bị ảnh hưởng bởi thay đổi version, lưu lượng, labels, điểm instrument và retention; cần giữ các điều kiện đó nhất quán hoặc ghi rõ chênh lệch.

## 10. Các lỗi chọn thời gian và cách gỡ

| Triệu chứng | Khả năng cần kiểm tra | Cách xử lý |
|---|---|---|
| Dashboard không thấy spike lúc 10:05 | Đang xem khoảng tương đối sau vài giờ; spike đã nằm ngoài cửa sổ | Chuyển sang absolute quanh ngày giờ đã xác nhận |
| Log hiển thị lệch đúng 7 giờ so với metric | UTC so với Asia/Ho_Chi_Minh; hoặc timestamp pipeline sai | Quy đổi mốc chuẩn UTC và kiểm tra timezone nguồn |
| Relative “24h” khác báo cáo “hôm qua” | Rolling 24 giờ khác ngày lịch | Dùng ranh giới `now-1d/d → now/d` khi cần ngày trước |
| Refresh rồi không thấy giờ mới | Dashboard đang absolute, hoặc auto-refresh chưa được bật | Kiểm tra time picker và trạng thái refresh |
| Có gap sát `now` | Mẫu chưa scrape/ingest xong, đồng hồ lệch hoặc thiếu series | Kiểm tra pipeline, độ trễ, scrape và timestamp |
| Khoảng cũ không có logs/traces | Retention, sampling, tenant hoặc nhãn lọc | Kiểm tra phạm vi lưu trữ và trace ID/labels đúng |
| Kéo dài range làm mất spike nhỏ | Step/downsampling hoặc giới hạn điểm tăng | Thu hẹp absolute, xem resolution và retention |
| PromQL 1h hiển thị nhưng `rate` chập chờn | Cửa sổ `rate()` quá ngắn so với scrape, thiếu mẫu | Kiểm tra scrape interval, cân nhắc `$__rate_interval` |
| Hai panel cùng dashboard không khớp thời gian | Panel time override, time shift, query type riêng | Xem query inspector và time range thực gửi từng panel |
| Chia sẻ “Last hour” nhưng đồng nghiệp thấy khác | Link tương đối được mở ở thời điểm khác | Lưu/mở link tuyệt đối với hai mốc rõ ràng |
| Alert báo lúc 10:05 nhưng dashboard không thấy | Alert có lịch đánh giá/cửa sổ/nguồn khác, ingest lag | Đối chiếu rule, thời gian evaluate và query riêng của alert |

### Trình tự kiểm tra hiệu quả

1. Ghi rõ câu hỏi: **gần hiện tại** hay **đoạn lịch sử cố định**?
2. Xác minh **From/To hiện tại** và **timezone** trên dashboard.
3. Kiểm tra panel có **override, time shift hoặc Instant/Range** khác với kỳ vọng không.
4. Với metrics, tách **dashboard range / step / cửa sổ `rate()`** thành ba thông số.
5. Trong Explore, chạy query tối thiểu, dùng khoảng rộng vừa đủ rồi thu hẹp quanh timestamp đã biết.
6. Kiểm tra **scrape, ingest lag, sampling, retention** và đồng hồ hệ thống nếu vẫn thiếu dữ liệu.
7. Khi đã tìm được mốc, **khóa absolute** và chia sẻ cả query lẫn timezone để tái hiện.

## 11. Bài thực hành: từ dashboard trực ca đến báo cáo sự cố

**Bối cảnh giả định:** nhóm vận hành `checkout` ở môi trường `prod` dùng Grafana kết nối Prometheus, Loki và Tempo. Một ca trực phát hiện tỷ lệ lỗi tăng vào **10:05 ngày 08/12/2026 theo giờ Việt Nam (UTC+07:00)**; trước đó dashboard đang để **Last 30 minutes** và auto-refresh 1 phút. Một log lỗi có trace ID nhưng việc tìm trace chưa chắc thành công vì retention/sampling.

### Yêu cầu thực hành

1. Đặt `From=now-30m, To=now`. Giải thích khoảng này di chuyển thế nào khi refresh thêm 10 phút; nêu dữ liệu có thể chưa xuất hiện dù time picker đã bao phủ `now`.
2. Chuyển sang **From=2026-12-08 09:50, To=2026-12-08 10:20**, timezone `Asia/Ho_Chi_Minh`. Quy đổi hai mốc sang UTC; giải thích vì sao khoảng này phù hợp để tìm log/trace liên quan.
3. Trong Explore chọn Prometheus, chạy query `rate(http_requests_total[5m])` hoặc một metric thực tế tương ứng; cho biết đâu là **range 30 phút** và đâu là **cửa sổ thống kê 5 phút**.
4. Trong Loki, lọc log `checkout` cùng khoảng absolute. So sánh số log theo `count_over_time(...[5m])` và `rate(...[5m])`, ghi đúng đơn vị của mỗi kết quả.
5. Trong Tempo, tìm trace theo `trace_id` từ log hoặc theo service/time range tùy khả năng plugin; phân biệt “không thấy vì sai thời gian” với “không có dữ liệu do sampling/retention”.
6. Tạo hai link chia sẻ: một giữ `now-30m → now` và một lưu absolute. Giải thích tại sao link thứ hai thích hợp cho báo cáo sự cố, kiểm tra giờ hiển thị khi mở dưới múi giờ UTC.
7. Chọn ngày lịch hôm qua bằng `now-1d/d → now/d`; so sánh với `now-24h → now` và nêu tình huống hai cách chọn cho kết quả khác nhau.

### Tiêu chí hoàn thành

| Tiêu chí | Cần chứng minh |
|---|---|
| Relative và absolute | Giải thích đúng sự dịch chuyển theo `now` và hai mốc cố định |
| Cú pháp | Chọn đúng rolling window, today-to-date và yesterday theo lịch |
| Timezone | Đổi 09:50–10:20 UTC+07 thành **02:50–03:20 UTC** cùng ngày |
| Query semantics | Phân biệt From/To với `[5m]` trong PromQL/LogQL |
| Tín hiệu | Dùng cùng mốc để so metrics–logs–traces, hiểu ingest lag/sampling |
| Chia sẻ | Link báo cáo giữ mốc cố định, có ngày và timezone |
| Kiểm chứng | Biết khi nào cần xem step, refresh, retention và query inspector |

## 12. Ghi nhớ

**Khoảng thời gian tương đối** (`now-15m → now`) phù hợp khi muốn quan sát hệ thống đang diễn biến; **khoảng thời gian tuyệt đối** (From/To là hai ngày giờ cụ thể) phù hợp khi cần tái hiện và chia sẻ cùng một sự kiện. **Giờ hiển thị phụ thuộc timezone**, **refresh khác với độ phân giải**, còn **cửa sổ tính toán trong query khác với time range của dashboard**. Trong Grafana, muốn điều tra sự cố bằng Prometheus, Loki và Tempo, hãy chốt thời điểm xảy ra, chuyển thành một khoảng absolute có đệm phù hợp, xác minh các panel không dùng override bất ngờ, rồi đối chiếu metrics–logs–traces với cùng ngữ cảnh và hiểu rõ giới hạn ingest, sampling, retention.
