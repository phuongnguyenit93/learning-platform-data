# Sử dụng $__interval, $__range và biến thời gian đúng ngữ cảnh

Khi xem dashboard Grafana trong 15 phút, 6 giờ hay 7 ngày, người dùng thường kỳ vọng cùng một panel vẫn trả lời đúng câu hỏi vận hành. Tuy nhiên, **cửa sổ thời gian được chọn**, **độ phân giải khi lấy dữ liệu** và **độ dài cửa sổ mà một hàm truy vấn dùng để tính toán** là ba khái niệm khác nhau. Nếu nhầm chúng, biểu đồ có thể biến mất khi zoom, tỷ lệ lỗi bị làm mượt quá mức hoặc một ô Stat báo “tổng trong kỳ” nhưng thực chất chỉ là giá trị cuối cùng của chuỗi.

Bài này thuộc chương **Thời gian và độ phân giải** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong phạm vi module, Grafana truy vấn và trực quan hóa metrics, logs và traces qua Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Chủ đề trọng tâm là sử dụng đúng các biến thời gian như `$__interval`, `$__range`, `$__from`, `$__to` và `$__rate_interval` trong từng hoàn cảnh.

Sau bài học, bạn có thể:

- Phân biệt time range, query step/resolution, scrape interval, độ rộng cửa sổ `rate` hoặc `count_over_time` và độ trễ thu thập.
- Giải thích Grafana nội suy `$__interval`, `$__range` cùng các biến liên quan và biết khi nào **không** nên dùng chúng.
- Viết PromQL cho xu hướng request/s, tỷ lệ lỗi và tổng request của khoảng đang chọn; tránh nhầm `$__interval` với `$__rate_interval`.
- Chọn độ dài cửa sổ LogQL phù hợp để đếm logs mà không diễn giải một điểm trống thành hệ thống khỏe.
- Xác minh kết quả khi zoom, thay đổi kích thước panel, đổi time picker, dùng panel time override hoặc nối sang Explore.
- Chẩn đoán truy vấn thưa mẫu, kết quả bị mất khi zoom, sai đơn vị thời gian và phép tổng hợp không cùng cửa sổ.

## 1. Bốn khái niệm thời gian dễ bị đánh đồng

Giả sử một panel tên **Checkout request rate** đang hiển thị từ 10:00 đến 11:00:

| Khái niệm | Câu hỏi được trả lời | Ví dụ | Do đâu quyết định? |
| --- | --- | --- | --- |
| **Time range** | Xem dữ liệu từ lúc nào đến lúc nào? | 10:00–11:00, dài 1 giờ | Dashboard time picker, URL hoặc panel override |
| **Query step / resolution** | Tính và trả điểm dữ liệu cách nhau bao xa? | Mỗi 15 giây hoặc 1 phút | Query range của backend, cấu hình panel/data source |
| **Scrape / ingest cadence** | Nguồn quan sát gửi hoặc thu thập dữ liệu thường xuyên thế nào? | Prometheus scrape mỗi 15 giây | Instrumentation, collector, scrape config |
| **Calculation window** | Mỗi giá trị kết quả dựa trên dữ liệu kéo dài bao lâu? | `rate(requests[1m])` | Toán tử/hàm trong query, ví dụ `[1m]` |

Những khoảng này có quan hệ nhưng không thay thế nhau. Một query trả điểm mỗi 30 giây **không có nghĩa** Prometheus chỉ thu thập mẫu mỗi 30 giây, cũng không có nghĩa hàm `rate` nhìn đúng 30 giây lịch sử.

```mermaid
flowchart TB
    T["Time picker: 10:00 - 11:00 (1 giờ)"]
    T --> I["Grafana tính interval / đề xuất step"]
    T --> R["Dashboard query dùng $__range = 1h"]
    I --> Q["Prometheus range query: điểm đánh giá theo step"]
    S["Scrape: mẫu gốc mỗi 15 giây"] --> Q
    W["Cửa sổ rate: [$__rate_interval] hoặc [5m]"] --> Q
    Q --> P["Panel vẽ các kết quả theo thời gian"]
```

Khi đổi dashboard từ 1 giờ sang 24 giờ, time range thay đổi. Grafana cũng thường đề xuất một interval lớn hơn để số điểm hiển thị không quá nhiều. Scrape interval của Prometheus **không vì thế mà đổi**. Cửa sổ `rate` chỉ đổi nếu bạn gắn nó với một biến động như `$__rate_interval`.

## 2. Bản đồ các biến thời gian thường gặp

Grafana có các **built-in variables** do ứng dụng nội suy khi tạo truy vấn hoặc liên kết. Chúng không phải nhãn dữ liệu, không phải biến môi trường hệ điều hành và không phải ký hiệu PromQL gốc.

| Biến | Ý nghĩa | Ví dụ khi đang xem 1 giờ | Tình huống sử dụng |
| --- | --- | --- | --- |
| `$__interval` | Khoảng thời gian Grafana tính để giới hạn độ phân giải theo range, kích thước panel và cấu hình | Có thể là vài giây đến vài phút | Window/bucket động, step tùy plugin |
| `$__interval_ms` | Cùng interval nhưng biểu diễn bằng số **mili giây** | Nếu interval = 30s thì là 30000 | Query/API yêu cầu đơn vị ms |
| `$__range` | Độ dài toàn khoảng được chọn, dạng duration | `1h` | Tính tổng/cộng dồn toàn cửa sổ đã chọn |
| `$__range_s` | Độ dài toàn khoảng, dạng số **giây** | `3600` | Phép chia hoặc tính toán yêu cầu số giây |
| `$__range_ms` | Độ dài toàn khoảng, dạng số **mili giây** | `3600000` | Truy vấn/API yêu cầu số ms |
| `$__from` và `$__to` | Ranh giới đầu/cuối khoảng thời gian | Timestamp epoch **mili giây** theo định dạng mặc định | Liên kết, query cần giới hạn thời gian tuyệt đối |
| `$__rate_interval` | Khoảng cửa sổ chuyên cho `rate`/`increase` trong Prometheus | Phụ thuộc interval và scrape interval | Range selector cho counter Prometheus |

Các giá trị là ví dụ; **không có một giá trị `$__interval` cố định cho mọi dashboard 1 giờ**. Tính khả dụng và cách nội suy của biến còn tùy loại data source, query editor và phiên bản Grafana. Hãy quan sát truy vấn đã nội suy trong Query Inspector thay vì giả định mọi backend đều hiểu biến theo cùng cú pháp.

### Các ký hiệu nhìn giống nhau nhưng khác vai trò

| Ký hiệu | Bản chất | Lưu ý |
| --- | --- | --- |
| `$__interval` | Built-in variable của Grafana | Thường thay đổi khi time range/kích thước panel thay đổi |
| `$interval` hoặc `$window` | Dashboard variable do người tạo tự khai báo, nếu có | Chỉ có giá trị khi được cấu hình; không tự là built-in |
| `[5m]` trong PromQL | Range selector của Prometheus | Cửa sổ tính toán cố định 5 phút tại mỗi thời điểm đánh giá |
| `step=30s` của API query range | Bước đánh giá truy vấn theo thời gian | Không phải scrape interval hay độ dài `rate` |
| `$__timeFilter(...)` | Macro chuyên biệt của một số SQL data source | Không đồng nghĩa `$__range`; cú pháp tùy plugin |

Một query chạy trong Grafana có thể dùng `$__interval` vì Grafana sẽ thay biến trước khi gửi xuống backend. Sao chép nguyên văn query có biến này vào giao diện Prometheus độc lập có thể gây lỗi vì PromQL không tự biết biến Grafana.

## 3. Cách Grafana tính $__interval

Về mặt ý tưởng, interval được ước lượng theo công thức:

```text
interval  ≈  (to - from) / resolution
resolution  ≈  số điểm hiển thị mong muốn
```

`resolution` thường liên quan đến chiều rộng panel và **Max data points**; Grafana làm tròn interval về các mốc dễ dùng và tôn trọng các giới hạn cấu hình thích hợp, như **Min interval**. Công thức là mô hình tư duy; thuật toán/điều chỉnh cụ thể phụ thuộc data source, query options và phiên bản.

Giả sử panel đủ chỗ cho khoảng 600 điểm:

| Time range | Phép chia sơ bộ | Interval có thể được làm tròn |
| --- | --- | --- |
| 15 phút = 900 giây | 900 / 600 = 1,5 giây | Vài giây |
| 1 giờ = 3600 giây | 3600 / 600 = 6 giây | Khoảng 5–10 giây |
| 24 giờ = 86400 giây | 86400 / 600 = 144 giây | Khoảng vài phút |
| 7 ngày = 604800 giây | 604800 / 600 = 1008 giây | Khoảng vài chục phút |

Đây là **ước lượng minh họa**, không phải các con số Grafana cam kết trả về. Ví dụ, đặt Min interval là 30 giây sẽ khiến panel không yêu cầu một interval nhỏ hơn giới hạn này trong những ngữ cảnh mà tùy chọn được áp dụng.

**Điều `$__interval` không có nghĩa:**

- Không có nghĩa Grafana đã thu thập được một phép đo gốc trong mỗi interval.
- Không có nghĩa Prometheus đổi lịch scrape khi bạn zoom.
- Không phải mặc định là một độ dài cửa sổ đủ mẫu cho `rate` hoặc `increase`.
- Không phải thời lượng toàn bộ dashboard range.
- Không chứng minh query vừa được thực thi ở mức chính xác đến mili giây.

### Max data points, Min interval và Min step

Trong **Query options**, Grafana có thể cho điều chỉnh Max data points và Min interval; các tùy chọn cụ thể phụ thuộc loại query/data source. Ở tích hợp Prometheus còn có khái niệm **Min step/scrape interval** được dùng trong ngữ cảnh riêng. Chúng không nên bị gọi chung là “tốc độ lấy dữ liệu”.

- **Max data points** ảnh hưởng số điểm mục tiêu của một kết quả, từ đó ảnh hưởng độ phân giải yêu cầu.
- **Min interval** giới hạn khoảng chia nhỏ cho những truy vấn áp dụng nó, để tránh tạo quá nhiều bucket hoặc gọi backend quá dày.
- **Min step / scrape interval** trong tích hợp Prometheus liên quan nhịp nguồn được lấy mẫu và có thể ảnh hưởng giá trị `$__rate_interval`.
- **Scrape interval thực tế** do phía Prometheus xác định; không thể đổi bằng cách kéo rộng panel.

Một điều chỉnh đúng ở dashboard chưa chắc giải quyết việc metric vốn được scrape quá thưa. Khi `rate` không có đủ mẫu, cần xem cấu hình scrape/target và cách chọn cửa sổ trước khi chỉnh Max data points.

## 4. Dùng $__range khi muốn nói về toàn khoảng người dùng chọn

`$__range` biểu diễn **độ dài time range hiện hành**, ví dụ `15m`, `1h` hoặc `7d`. Nó thích hợp khi câu hỏi là **“Trong toàn bộ khoảng đang xem, đã xảy ra bao nhiêu sự kiện?”**, chứ không chỉ muốn xem diễn biến tại từng điểm thời gian.

Giả sử Prometheus có counter minh họa `http_requests_total` với labels `service`, `environment`, `status`. Tên metric và labels là giả định của bài lab, không phải metric mặc định của Grafana.

Để xem **ước lượng số request tăng trong toàn khoảng được chọn**:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__range]
  )
)
```

Đặt query ở dạng **Instant** và dùng Stat khi muốn một giá trị được đánh giá tại điểm cuối range. Khi dashboard chọn 1 giờ, biểu thức sẽ tương đương ý nghĩa tính `increase(...[1h])` tại thời điểm đánh giá. Khi đổi thành 24 giờ, cửa sổ tính cũng đổi thành 24 giờ. Hàm `increase` có thể ước lượng bằng ngoại suy theo dữ liệu mẫu, nên kết quả của counter không nhất thiết là số nguyên tuyệt đối.

Nếu chạy cùng biểu thức ở dạng **Range**, mỗi điểm trên đồ thị là một giá trị tính qua cửa sổ nhìn lùi có độ dài **bằng toàn dashboard range**. Nó **không** tạo ra “tổng cộng dồn từ đầu dashboard đến mỗi điểm” theo cách nhiều người nhầm. Vì vậy, hãy nêu rõ truy vấn đang ở Instant hay Range.

### Tổng lỗi trong khoảng và tỷ lệ lỗi toàn khoảng

Tổng HTTP 5xx ước tính trong khoảng:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab",
      status=~"5.."
    }[$__range]
  )
)
```

Tỷ lệ lỗi **toàn khoảng**:

```promql
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab",
      status=~"5.."
    }[$__range]
  )
)
/
sum(
  increase(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[$__range]
  )
)
```

Đây là tỷ lệ có trọng số theo **lưu lượng request**, được tính từ tử và mẫu trên cùng cửa sổ. Nó có thể khác **trung bình của các tỷ lệ lỗi theo phút** nếu lưu lượng thay đổi nhiều giữa các phút.

**Trường hợp biên:** nếu tổng request bằng 0 hoặc thiếu sample, tỷ lệ có thể không xác định hoặc không có dữ liệu. Không tự biến thành `0%` mà không có chính sách SLI rõ ràng.

### $__range_s và $__range_ms dùng để làm gì?

`$__range_s` là độ dài khoảng tính bằng **số giây**, còn `$__range_ms` là số **mili giây**. Chẳng hạn với khoảng 1 giờ, hai giá trị tương ứng `3600` và `3600000`.

Nếu có một số đếm tin cậy của toàn khoảng, chia cho `$__range_s` có thể tạo tốc độ trung bình trên một giây. Tuy nhiên, không được tự đưa giá trị dạng giây vào một biểu thức yêu cầu duration dạng `5m` hoặc đặt số mili giây vào chỗ đơn vị giây.

| Ngữ cảnh | Cần kiểu dữ liệu gì? | Chọn biến phù hợp |
| --- | --- | --- |
| Range selector PromQL `[... ]` | Duration, ví dụ `1h` | `$__range` |
| Phép tính chia theo số giây | Số, ví dụ `3600` | `$__range_s` |
| API yêu cầu số mili giây | Số, ví dụ `3600000` | `$__range_ms` |

Biến toàn khoảng không thích hợp thay cho cửa sổ ngắn trong một đồ thị xu hướng yêu cầu phát hiện đỉnh lỗi theo phút. Càng zoom xa, dùng `rate(metric[$__range])` sẽ càng làm mượt kết quả trên khoảng dài và có thể che bất thường ngắn.

## 5. $__rate_interval: cửa sổ chuyên cho Prometheus rate và increase

Trong Prometheus, các hàm như `rate()` và `increase()` cần đủ **mẫu counter** trong cửa sổ. Dùng trực tiếp `$__interval` làm range selector dễ gặp tình huống khoảng này quá ngắn so với scrape interval.

Giả sử Prometheus scrape mỗi **15 giây**, trong khi sau khi zoom Grafana tính `$__interval = 5s`:

```promql
rate(http_requests_total{service="checkout"}[$__interval])
```

Sau nội suy, ý tưởng truy vấn thành `rate(...[5s])`. Cửa sổ 5 giây có thể không chứa đủ hai mẫu để tính tốc độ tăng counter; kết quả bị thiếu hoặc thưa không đồng nghĩa 0 request.

Với Prometheus data source, Grafana cung cấp `$__rate_interval` để chọn cửa sổ phù hợp hơn. Theo quy tắc thường dùng, nó dựa trên giá trị lớn hơn giữa:

```text
4 x scrape_interval
interval + scrape_interval
```

Giá trị cụ thể phụ thuộc scrape interval mà Grafana **biết qua cấu hình data source/Min step**, không tự dò lịch scrape thực tế cho từng series. Vì vậy cấu hình sai nhịp scrape vẫn có thể khiến `$__rate_interval` không thích hợp.

Với scrape interval 15 giây, mức tối thiểu theo quy tắc bốn lần là khoảng 60 giây. Nếu `$__interval = 5s` thì cửa sổ `$__rate_interval` thường gần 60 giây; nếu `$__interval = 2m` thì cửa sổ có thể dài hơn, khoảng 2m15s. Đây là ví dụ cách tính, không phải giá trị bắt buộc trong mọi phiên bản/cấu hình.

### Query được khuyến nghị cho xu hướng request/s

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Trong Grafana, query này cần có dashboard variables `service` và `environment`; chọn regex matcher `=~` phù hợp cho lựa chọn nhiều giá trị/All khi biến được định dạng `:regex`. Đơn vị là **request/giây**, không phải tổng request trong mỗi bucket.

Để vẽ tỷ lệ HTTP 5xx theo thời gian, dùng cùng cửa sổ ở tử và mẫu:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Đặt panel unit **Percent (0.0–1.0)** nếu kết quả dạng `0.05` tương ứng 5%. Khi muốn điều tra lỗi tăng ở một vùng, thêm `region` đúng cách ở **cả hai** phần tử số và mẫu số. Nếu chỉ thêm nhãn lọc vào một vế thì tỷ lệ có thể sai nghĩa.

### Phân biệt ba kiểu cửa sổ bằng một câu hỏi

| Câu hỏi | Query gợi ý | Diễn giải |
| --- | --- | --- |
| Tốc độ request đang biến động thế nào theo thời gian? | `rate(counter[$__rate_interval])`, dạng Range | Mỗi điểm dựa trên một cửa sổ đủ dài theo scrape |
| Tổng request trong **toàn khoảng người dùng chọn** là bao nhiêu? | `increase(counter[$__range])`, dạng Instant | Một số ước tính cho toàn khoảng |
| Tốc độ trung bình trong 5 phút gần nhất là bao nhiêu? | `rate(counter[5m])`, dạng Instant | Một cửa sổ cố định 5 phút, không tự đổi khi zoom |

`$__rate_interval` chủ yếu dành cho ngữ cảnh truy vấn Prometheus hỗ trợ biến này; không giả định có thể thay trực tiếp vào mọi ngôn ngữ của data source khác.

## 6. $__interval trong LogQL: bucket động và cửa sổ đếm log

Trong Loki, LogQL có thể đếm số log khớp bộ lọc trong một **cửa sổ thời gian**. Dùng `$__interval` làm cửa sổ giúp đồ thị đếm log thay đổi độ mịn theo phạm vi dashboard:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [$__interval]
  )
)
```

Đây là **số bản ghi log khớp trong cửa sổ nhìn lùi ở mỗi điểm đánh giá**, không phải tổng số log toàn dashboard range. Các cửa sổ giữa các điểm có thể chồng lên nhau nếu step nhỏ hơn chiều dài cửa sổ; không nên cộng tất cả các điểm đó để suy thành tổng log, vì có thể đếm trùng.

### Khi interval động quá ngắn

Nếu lượng log lỗi thưa và `$__interval` chỉ vài giây, nhiều cửa sổ không có bản ghi. Một biểu đồ có thể xuất hiện thưa hoặc trống ngay cả khi trong 15 phút vẫn có một số lỗi. Ngược lại, cửa sổ quá dài sẽ làm mờ thời điểm tăng đột biến.

Bạn có thể chọn cố định `[5m]` nếu mục tiêu là so sánh tốc độ lỗi trên cùng cửa sổ 5 phút trong mọi mức zoom:

```logql
sum(
  rate(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
```

LogQL `rate` trên log-range phù hợp trả **số log khớp mỗi giây** theo cửa sổ tính; nó không phải `rate` của một counter Prometheus. Khi đếm **tổng log khớp trong toàn khoảng đã chọn**, với kiểu truy vấn metric Instant được backend hỗ trợ:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [$__range]
  )
)
```

Kết quả trống có thể do không có stream/bản ghi trong cửa sổ hoặc do selector, ingest, retention, quyền truy cập. Không tự đồng nhất “không có log chứa timeout” với “không có request timeout”, trừ khi ứng dụng và pipeline đảm bảo có log tương ứng.

### Chọn khoảng nào cho logs?

| Mục đích | Window hợp lý để thử | Lưu ý |
| --- | --- | --- |
| Nhìn hình dạng biến động logs trên cả ngày | `[$__interval]` nếu khoảng đủ ý nghĩa | Theo kích thước panel; phải kiểm tra không quá ngắn |
| So sánh tần suất timeout từng 5 phút | `[5m]` | Cùng cửa sổ qua nhiều lần zoom |
| Đếm tổng log lỗi của khoảng được chọn | `[$__range]` với Instant | Không phải tổng nhiều điểm Range bị chồng cửa sổ |
| Tìm sự kiện cụ thể và dấu vết request | Log stream query + time picker | Không cần ép raw log lines thành metric |

Tên labels `service_name` và `environment` ở ví dụ chỉ là giả định; sử dụng nhãn thực tế của Loki.

## 7. $__from, $__to và biến thời gian theo nguồn dữ liệu

`$__from` và `$__to` biểu diễn **hai ranh giới tuyệt đối** của time range. Ở dạng mặc định, Grafana thường nội suy chúng thành **Unix epoch milliseconds**. Một số cách định dạng cho phép biểu diễn chúng thành chuỗi ngày hoặc giây, ví dụ dạng `${__from:date:iso}`, nhưng cú pháp hỗ trợ cần được kiểm tra theo phiên bản và loại query.

### Chọn duration hay mốc thời gian tuyệt đối?

| Câu hỏi | Cần giá trị | Dùng |
| --- | --- | --- |
| “Đang xem trong bao lâu?” | Duration | `$__range` |
| “Từ thời điểm nào tới thời điểm nào?” | Hai mốc timestamp | `$__from`, `$__to` hoặc time macros của plugin |
| “Mỗi bucket khoảng bao lâu?” | Interval / step | `$__interval` |
| “Mỗi điểm rate nhìn lại bao lâu?” | Range selector đủ mẫu | `$__rate_interval` hoặc cửa sổ cố định |

Với các SQL data sources, Grafana thường cung cấp **macros chuyên biệt theo plugin**, chẳng hạn `$__timeFilter(column)` hoặc các macro time group. Những macro này có thể tạo điều kiện và định dạng đúng kiểu timestamp cho SQL backend, khác với việc chèn số mili giây thô. Cú pháp và phạm vi hỗ trợ khác nhau giữa PostgreSQL, MySQL, Microsoft SQL Server và plugin khác; **không ghép tùy tiện `$__from` vào câu SQL nếu chưa xác định đơn vị, kiểu timestamp và macro được plugin hỗ trợ**.

Với Prometheus và Loki, Grafana thường truyền thời gian bắt đầu/kết thúc và step qua request/query context của data source. Không nhất thiết phải nhét `$__from` và `$__to` vào nội dung PromQL/LogQL chỉ để lọc time range; time picker đã điều khiển khoảng truy vấn.

Với Tempo, khoảng tìm trace và thời gian hiển thị waterfall thường được điều khiển bởi UI/query request. Không mặc định rằng mọi toán tử TraceQL đều chấp nhận `$__interval` hoặc `$__range` dưới dạng thay thế giống PromQL; hãy kiểm tra tính năng search, trace lookup và giới hạn phiên bản/backend thực tế.

### Vấn đề đơn vị và timezone

Unix timestamp **milliseconds** khác Unix timestamp **seconds** theo hệ số 1000. Ví dụ thời điểm được biểu diễn là `1700000000000` ms tương ứng `1700000000` s. Nếu chèn nhầm ms vào API cần s, bộ lọc thời gian có thể trỏ tới tương lai xa hoặc hoàn toàn không có dữ liệu.

Dashboard time picker có thể hiển thị theo giờ địa phương hoặc UTC. **Timezone hiển thị không tự thay đổi thời điểm tuyệt đối**: luôn dùng timestamp với timezone rõ ràng khi đối chiếu deploy, logs và traces. Nếu bảng hiển thị giờ địa phương nhưng log gốc ở UTC, chênh lệch múi giờ có thể bị hiểu nhầm thành độ trễ thu thập.

## 8. Khi zoom hoặc đổi kích thước panel, kết quả nào nên thay đổi?

Một dashboard tốt có thể co giãn theo thời gian, nhưng cần biết **những gì được phép thay đổi**.

Giả sử có cùng metric counter request trong lab và cùng khoảng đang chọn:

| Thao tác | `$__range` | `$__interval` | `$__rate_interval` | Điều cần chú ý |
| --- | --- | --- | --- | --- |
| Đổi 1h thành 24h | Tăng từ 1h lên 24h | Thường tăng | Thường có thể tăng | Các đỉnh rất ngắn dễ bị làm mượt |
| Zoom từ 24h xuống 15m | Giảm | Thường giảm | Không nhỏ hơn giới hạn theo scrape phù hợp | `rate` phải còn đủ mẫu |
| Chỉ kéo panel rộng hơn | Không đổi nếu time picker giữ nguyên | Có thể giảm | Có thể giảm theo interval | Tăng số điểm nhưng không tăng số mẫu gốc |
| Giảm Max data points | Không đổi | Thường tăng | Có thể tăng | Đường có ít điểm hơn |
| Đặt Min interval lớn | Không đổi | Bị giới hạn theo cấu hình | Có thể bị tác động | Không giải quyết mọi vấn đề scrape |
| Chọn query Instant thay vì Range | Không nhất thiết đổi | Không còn là bước vẽ nhiều điểm | Window vẫn cần đủ mẫu | Chỉ còn giá trị ở thời điểm đánh giá |

Nếu một panel vẽ ratio bằng `rate(counter[$__rate_interval])`, việc zoom thường làm thay đổi **độ mịn và cửa sổ làm mượt** của biểu đồ, nhưng câu hỏi vẫn là tốc độ request qua thời gian. Nếu panel Stat dùng `increase(counter[$__range])` Instant, việc đổi từ 1h sang 24h **thay đổi định nghĩa cửa sổ tổng** — đây là hành vi có chủ ý.

### Panel time overrides và time shift

Grafana cho phép một số panel dùng **Relative time** hoặc **Time shift**, tùy trường hợp và phiên bản. Khi đó panel có thể truy vấn một khoảng khác với time picker chung; variables dạng thời gian được nội suy theo query context có thể tạo kết quả không giống panel bên cạnh.

Một điểm dễ nhầm là **queries của dashboard variables** có thể dùng ngữ cảnh thời gian toàn dashboard thay vì panel-specific override. Vì vậy, không giả định dropdown variable và từng panel luôn được tính trên cùng time range. Hãy kiểm tra trong panel **Query Inspector** và nội dung URL/drilldown.

Nếu dựng panel “tuần trước” cạnh “tuần này”, ghi rõ time shift, timezone, đơn vị, query window và cách so sánh. Không dùng hai đường trông khớp trục thời gian rồi suy ra chúng thuộc cùng mốc tuyệt đối.

## 9. Time range, resolution và mối liên hệ khi điều tra sự cố

Kịch bản minh họa: từ 10:17 đến 10:21 dịch vụ `checkout` có lỗi 5xx tăng cao. Người trực bắt đầu xem dashboard trong 24 giờ và nhận thấy một đỉnh lỗi nhỏ, sau đó zoom vào 30 phút để kiểm tra log và trace.

### Tầng 1 — Nhìn toàn ngày

Time picker là `Last 24 hours`. Grafana có thể tính `$__interval` ở mức vài phút tùy panel. Nếu query request/s dùng `$__rate_interval`, cửa sổ rate có thể cũng tăng. Đỉnh lỗi dài 4 phút có thể **bị làm mượt**, khiến độ cao khác khi so với đồ thị zoom vào 30 phút.

Không kết luận rằng dữ liệu mâu thuẫn chỉ vì đỉnh sau khi zoom cao hơn; cần đối chiếu **cửa sổ tính và step**, không chỉ đường vẽ.

### Tầng 2 — Zoom quanh đỉnh

Đổi time picker sang 10:00–10:45 và kiểm tra:

- Request/s, error rate và latency trên **cùng khoảng tuyệt đối**.
- Khoảng tính `rate` có đủ mẫu so với scrape interval.
- Dấu mốc deploy/alert đúng timezone và timestamp.
- Query labels `service`, `environment`, `region` không đổi khi zoom.

Ở bước này, query thời gian thích hợp cho đồ thị lỗi là `rate(...[$__rate_interval])` với cấu hình scrape đúng, hoặc một cửa sổ cố định có chủ đích nếu cần so sánh nhất quán.

### Tầng 3 — Xem logs và traces

Mở Loki Explore với range hẹp bao quanh 10:17–10:21 để tìm dòng lỗi. Query log stream nên dựa vào time picker và labels; nếu tạo log metric để nhìn trend thì chọn window đếm rõ ý nghĩa, ví dụ `[1m]` hay `[5m]`.

Nếu log có trace ID, mở trace trong Tempo. Một trace có thể đến trễ hoặc bị sampling; **không thấy trace tại cùng timestamp** chưa đủ kết luận lỗi không xảy ra. Duy trì service/environment/time range và lưu ý chênh lệch ingestion time giữa nguồn.

### Tầng 4 — Xem tổng tác động

Quay lại dashboard, đặt khoảng sự cố 10:17–10:21 và dùng một truy vấn Instant `increase(...[$__range])` để ước tính **số request lỗi trong khoảng**. So sánh với tổng requests cùng cửa sổ để tính tỷ lệ lỗi toàn khoảng.

Kết quả này trả lời câu hỏi **“bao nhiêu request bị ảnh hưởng trong thời gian sự cố?”**, khác với `rate` trên Time series trả lời **“tốc độ lỗi thay đổi lúc nào?”**. Cả hai cần thiết nhưng không thay thế nhau.

## 10. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| `rate` biến mất khi zoom vào | `[$__interval]` ngắn hơn khoảng đủ mẫu | Dùng `$__rate_interval` với Prometheus; kiểm tra scrape |
| Đỉnh lỗi thấp hơn ở time range dài | Interval/step/window làm mượt quá rộng | So sánh query đã nội suy và cửa sổ ở cùng điểm |
| Stat tổng request đổi bất thường | Dùng `increase(...[$__range])` nhưng chạy Range hoặc reduce sai | Dùng Instant cho tổng toàn cửa sổ; so sánh numerator/denominator |
| Tỷ lệ lỗi trống trong giờ không traffic | Mẫu số 0 hoặc thiếu series | Phân biệt 0/0 với mất telemetry; hiển thị traffic |
| LogQL đếm nhiều hơn dự kiến khi cộng các điểm | Các cửa sổ `count_over_time` chồng nhau | Dùng Instant `[$__range]` nếu cần tổng trong kỳ |
| Query SQL không trả dữ liệu | Nhầm `$__from` ms và Unix seconds hoặc timezone | Dùng macro time filter phù hợp plugin, xem request nội suy |
| Hai panel “cùng lúc” nhưng lệch nhau | Panel time override, time shift, query step hoặc ingest delay | Xem Query Inspector và timestamp thực tế |
| Grafana hiển thị No data khi chọn All | Sai interpolation và regex matcher | Xem query đã thay variables, nhãn thực tế |
| Query hoạt động trong Grafana nhưng lỗi ở Prometheus UI | Dán nguyên ký hiệu `$__rate_interval` hoặc `$__range` | Thay bằng duration cụ thể khi thử ngoài Grafana |
| Một panel rộng hơn trông khác panel nhỏ | `$__interval` thay theo resolution | Cố định calculation window khi cần đối chiếu chính xác |
| Khoảng 7 ngày rất chậm | Too many points, quá nhiều series, window lớn/scan logs | Lọc nhãn, điều chỉnh step/window hợp lý, drilldown |

### Công thức kiểm tra nhanh

Trước khi thay truy vấn, đặt bốn câu hỏi:

1. **Khoảng truy vấn thực sự là gì?** Từ/to tuyệt đối và timezone nào?
2. **Mỗi điểm cần phản ánh điều gì?** Tốc độ theo giây, số đếm trong bucket hay tổng toàn kỳ?
3. **Nguồn thực sự có mẫu với nhịp nào?** Scrape interval, ingest delay, sampling, retention?
4. **Grafana đã nội suy biến thành giá trị nào?** Interval, rate interval, query step, dashboard variables và panel time override?

Khi cả bốn câu hỏi có câu trả lời, hãy quyết định thay `$__interval`, `$__range`, `$__rate_interval` hay một cửa sổ cố định.

## 11. Thực hành có kiểm chứng trên Grafana

### Chuẩn bị

Sử dụng Grafana có Prometheus trong lab và một counter request phù hợp, ví dụ `http_requests_total`. Nếu có Loki/Tempo, kết hợp thực hành logs và traces; nếu không, phần đó có thể dùng truy vấn mẫu và ghi rõ chưa thực thi trên backend. Không cần thay đổi nhịp scrape hoặc tạo sự cố trên production.

### Phần A — Quan sát biến thời gian

1. Tạo một Time series panel với truy vấn metrics đơn giản có dữ liệu trong lab.
2. Ghi time range hiện tại, Max data points, Min interval và nhịp scrape được cấu hình.
3. Thử time picker 15 phút, 1 giờ, 24 giờ; quan sát **Query Inspector** hoặc thông tin query để ghi `$__interval` và step được nội suy trong từng lần.
4. Giữ nguyên time picker, đổi độ rộng panel hoặc Max data points; ghi xem interval có thay đổi không.
5. Thử ghi chú vì sao interval nhỏ hơn scrape không đồng nghĩa có thêm phép đo gốc.

### Phần B — So sánh $__interval và $__rate_interval

6. Viết hai query PromQL thử nghiệm trên **cùng counter**, một query dùng `rate(metric[$__interval])`, query còn lại dùng `rate(metric[$__rate_interval])`. Chỉ thực hiện trên lab và ghi rõ tên metric thật.
7. Zoom rất gần thời điểm có dữ liệu. So sánh thời điểm query rỗng/thưa với nhịp scrape; không xem rỗng là 0.
8. Ghi nhịp scrape, giá trị interval và rate interval đã nội suy; giải thích vì sao cửa sổ thứ hai thường an toàn hơn cho rate.
9. Nếu không thấy sự khác biệt, giải thích điều kiện khiến cả hai cùng có đủ sample thay vì cố tạo lỗi để đạt một hình mẫu.

### Phần C — So sánh xu hướng và tổng toàn khoảng

10. Tạo panel Range hiển thị `rate(http_requests_total[$__rate_interval])` theo thời gian.
11. Tạo một Stat dùng Instant `increase(http_requests_total[$__range])`, có tổng hợp phù hợp để trả một giá trị.
12. Đổi time range 1 giờ sang 6 giờ: ghi thay đổi của Stat và hình dạng Time series.
13. Viết rõ trong mô tả panel: “request/s theo thời gian” và “ước tính số request trong khoảng đang chọn”; đừng đặt cùng tên **Requests** cho cả hai.
14. Nếu query không có đủ mẫu, ghi trạng thái No data và nguyên nhân khả dĩ; không ép 0 để có hình minh họa.

### Phần D — Logs, time macros và drilldown

15. Với Loki, chạy `count_over_time(log-selector[$__interval])` rồi thử `[5m]`; giải thích sự khác nhau giữa đếm theo window động và window cố định.
16. Chọn cùng time range, thử Instant `count_over_time(log-selector[$__range])` để trả lời tổng log khớp trong kỳ, nếu backend/plugin hỗ trợ.
17. Nếu chuyển từ panel metrics sang logs/traces, kiểm tra link giữ đúng time range và nhãn environment/service; đối chiếu timestamp và timezone.
18. Nếu có SQL data source, xác định macro lọc thời gian của chính plugin, thử một điều kiện hợp lệ ở lab và ghi kiểu timestamp được dùng.

### Mẫu phiếu kết quả

| Time range | Panel width / Max data points | `$__interval` | `$__rate_interval` | Scrape interval | Ghi nhận |
| --- | --- | --- | --- | --- | --- |
| 15 phút | … | … | … | … | Có đủ mẫu `rate` không? |
| 1 giờ | … | … | … | … | Đỉnh lỗi có bị làm mượt? |
| 24 giờ | … | … | … | … | Số điểm và tốc độ tải? |

**Tiêu chí đạt:** người học giải thích được vì sao time range, step, scrape và calculation window khác nhau; sử dụng đúng `$__rate_interval` cho rate Prometheus, `$__range` cho tổng của cửa sổ được chọn và `$__interval` khi thực sự cần độ phân giải động. Họ kiểm tra được query nội suy và nhận diện sai khác do zoom hoặc kích thước panel.

## 12. Câu hỏi tự kiểm tra

**1. `$__interval` bằng 10 giây có nghĩa Prometheus thu thập metric 10 giây một lần không?**  
Không. Nó là khoảng được Grafana tính trong ngữ cảnh hiển thị/query. Nhịp thu thập gốc do scrape config quyết định.

**2. Có nên dùng `rate(counter[$__interval])` trên mọi dashboard Prometheus không?**  
Không. Khi interval quá ngắn so với scrape, `rate` có thể không đủ mẫu. `$__rate_interval` được thiết kế để giúp chọn cửa sổ phù hợp hơn khi cấu hình scrape đúng.

**3. `$__range` và `$__interval` có cùng thay đổi khi kéo rộng panel không?**  
Thông thường không. Nếu time picker giữ nguyên, `$__range` không đổi; `$__interval` có thể nhỏ đi khi panel rộng hơn.

**4. Dùng `increase(counter[$__range])` trên Time series có cho tổng cộng dồn từ đầu màn hình tới mỗi điểm không?**  
Không. Tại mỗi điểm, nó nhìn ngược lại một cửa sổ có độ dài bằng range được chọn. Để lấy tổng trong kỳ tại điểm cuối, dùng Instant với định nghĩa tổng hợp phù hợp.

**5. Khi nào nên dùng `$__range_s` thay vì `$__range`?**  
Khi query/API hoặc phép tính cần **số giây**, thay vì duration như `1h`. Phải phân biệt giây và mili giây.

**6. Vì sao cần kiểm tra time picker khi mở logs từ panel metrics?**  
Vì cần so sánh sự kiện cùng thời điểm thực. Nếu link làm mất khoảng thời gian hoặc đổi timezone/ngữ cảnh, việc không thấy log có thể chỉ do lọc sai.

**7. Biểu đồ 24 giờ phẳng hơn 30 phút; dữ liệu có sai không?**  
Chưa chắc. Interval, step và cửa sổ tính có thể làm mượt. Kiểm tra query đã nội suy, nguồn gốc mẫu và cùng timestamp trước khi kết luận.

## Ghi nhớ

**`$__range` nói “xem trong bao lâu”; `$__interval` nói “lấy độ phân giải nào cho kết quả”; `$__rate_interval` giúp chọn cửa sổ rate đủ mẫu trong Prometheus; `$__from`/`$__to` chỉ mốc đầu và cuối tuyệt đối.** Chúng phục vụ những mục tiêu khác nhau. Khi thiết kế dashboard Grafana, hãy xác định câu hỏi cần trả lời trước: xu hướng theo thời gian, tổng trong khoảng, tần suất sự kiện, hay một dấu vết đúng thời điểm. Sau đó kiểm tra query đã nội suy, cadence của nguồn, units, time range và dữ liệu thiếu để việc zoom hay drilldown hỗ trợ điều tra sự cố thay vì làm sai ý nghĩa phép đo.
