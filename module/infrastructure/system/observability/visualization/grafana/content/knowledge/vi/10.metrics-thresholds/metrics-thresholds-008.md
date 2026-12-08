# Biểu diễn không có dữ liệu và giá trị ngoài dự kiến

## 1. Mục tiêu: một con số “đẹp” chưa chắc là tín hiệu đáng tin

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố. Ở chương **Chỉ số và ngưỡng**, thiết kế cách biểu diễn **không có dữ liệu** và **giá trị ngoài dự kiến** quan trọng không kém chọn màu ngưỡng xanh–vàng–đỏ.

Hãy tưởng tượng một panel có tiêu đề **Checkout 5xx error rate**. Trong vài phút bình thường, panel hiện `0,2%` màu xanh. Sau một thay đổi mạng, series biến mất nhưng dashboard lại hiện `0%` màu xanh vì có quy tắc điền dữ liệu trống bằng 0. Người trực ca có thể kết luận lỗi đã hết, trong khi thực tế **hệ thống không còn quan sát được** checkout. Đây không phải lỗi làm đẹp: cách biểu diễn đã che một trạng thái cần được điều tra.

Bài học này hướng tới ba câu hỏi:

- **Tôi có thật sự nhận được dữ liệu không?** Phân biệt query thành công nhưng rỗng, giá trị thiếu trong một chuỗi, lỗi query và mất telemetry.
- **Dữ liệu có hợp lệ theo định nghĩa metric không?** Phân biệt số 0 hợp lệ, không xác định, vô hạn, giá trị âm bất thường, vượt ngưỡng vận hành và lỗi đơn vị.
- **Người xem phải thấy điều gì và làm gì tiếp?** Chọn cách hiển thị cho Time series, Stat, Table, Gauge; dùng value mappings, thresholds, Inspect/Explore và alerting đúng chức năng.

Sau bài, bạn có thể thiết kế panel hiển thị **đầy đủ bốn tình trạng**: *bình thường*, *vượt ngưỡng*, *chưa có/thiếu dữ liệu* và *không thể tính hoặc truy vấn lỗi*. Không phải tình trạng nào cũng nên được tô xanh hoặc đỏ như nhau.

> **Lưu ý phiên bản:** Tên tùy chọn như **No value**, **Value mappings**, **Thresholds**, **Connect null values**, **No Data** có thể khác đôi chút theo phiên bản Grafana, visualization và datasource plugin. Hãy kiểm tra **ngữ nghĩa dữ liệu sau query** trước khi áp dụng kiểu hiển thị.

## 2. Phân loại tình trạng dữ liệu trước khi chọn màu

Các trạng thái sau không được dùng thay thế nhau:

| Tình trạng | Bản chất | Ví dụ | Có thể gọi là “khỏe” không? |
| --- | --- | --- | --- |
| **Giá trị số `0`** | Một mẫu numeric thực sự bằng 0 | `0 req/s` khi metric còn được scrape và không có request | **Không tự động**; traffic bằng 0 cũng có thể là sự cố |
| **Giá trị numeric hợp lệ** | Một số nằm trong miền cho phép của metric | `120 ms` latency; `2%` lỗi | Chỉ sau khi so với mục tiêu/SLO và ngữ cảnh |
| **`null` hoặc ô thiếu** | Có cấu trúc thời gian/field nhưng không có giá trị ở vị trí đó | Series worker thiếu điểm tại 10:02 | **Không**; cần hiểu vì sao thiếu |
| **Không có series/hàng — `No data`** | Query không trả kết quả phù hợp cho phạm vi đang xem | Label `service` sai hoặc metric đã stale | **Không**; chưa có bằng chứng bằng 0 |
| **`NaN`** (*Not a Number*) | Kết quả tính toán không phải một số hữu hạn | `0 / 0` trong một phép chia | **Không**; phải kiểm tra mẫu số |
| **`+Inf`/`-Inf`** | Giá trị vô hạn của phép tính hoặc dữ liệu nguồn | Chia số dương cho 0 hoặc dữ liệu đặc biệt | **Không**; cần xem công thức và nguồn |
| **Query error** | Request/query thất bại | `401`, `timeout`, PromQL parse error | **Không**; dữ liệu không đáng tin để kết luận |
| **Số hữu hạn nhưng ngoài dự kiến** | Query trả số, nhưng vượt ngưỡng, miền hợp lệ hoặc quy luật vận hành | Error rate `150%`; latency âm; queue vượt capacity | Cần phân loại: sự cố thật hoặc lỗi đo/tính |

**`No data`** đôi khi là trạng thái chung của panel khi không có dữ liệu để hiển thị; **`null`** có thể nằm giữa một chuỗi vẫn có dữ liệu trước/sau. **Query error** lại khác: vấn đề không phải “trống” mà là một thao tác không thực thi thành công. Trong Grafana Alerting, **No Data** và **Error** còn có ý nghĩa riêng của **kết quả đánh giá rule**, không đơn thuần là màu panel.

### 2.1. “Giá trị ngoài dự kiến” có hai loại

1. **Ngoài ngưỡng vận hành nhưng vẫn hợp lệ về đo lường:** ví dụ p95 latency `800 ms` trong khi mục tiêu `500 ms`; đây có thể là tín hiệu suy giảm cần điều tra.
2. **Ngoài miền hợp lệ về toán học hoặc mô hình dữ liệu:** ví dụ tỷ lệ `150%` khi tử số phải là tập con của mẫu số, độ trễ `-30 ms` trong phép đo thời gian không âm, hoặc `NaN`. Đây có thể là lỗi truy vấn, dữ liệu trùng, clock skew, sai đơn vị hoặc định nghĩa phép đo.

Không nên trộn hai loại vào một nhãn `Critical` chung. **Vượt mục tiêu** nói về hành vi hệ thống; **dữ liệu không hợp lệ** nói về độ tin cậy của cách đo. Cả hai đều có thể nghiêm trọng nhưng cần bước điều tra khác nhau.

## 3. Ví dụ xuyên suốt: sáu phút của dịch vụ checkout

Giả sử hệ thống quan sát **số request/giây** và **số response 5xx/giây** của checkout. Hai series được tính theo cùng phạm vi service, environment, route và cùng cửa sổ rate. Đây là bộ số liệu **minh họa**, không phải số liệu của một hệ thống cụ thể.

| Thời gian | Tổng requests/s | 5xx/s | Tỷ lệ 5xx | Ý nghĩa cần hiển thị |
| --- | ---: | ---: | ---: | --- |
| 10:00 | 100 | 2 | 2% | Có traffic và có lỗi; so với ngưỡng |
| 10:01 | 100 | 0 | 0% | Có mẫu và tử số 0 hợp lệ, nếu instrumentation xác nhận |
| 10:02 | *Không có mẫu* | *Không có mẫu* | **Không có dữ liệu** | Không gán 0% rồi gọi là khỏe |
| 10:03 | 0 | 0 | **Không xác định** | `0/0`; có thể không có traffic hoặc mất quan sát một phần |
| 10:04 | 100 | 150 | **150% — bất hợp lý** | Tử/mẫu hoặc cửa sổ/nhãn có thể không đồng nhất |
| 10:05 | 100 | 1 | 1% | Có dữ liệu hợp lệ, đánh giá theo ngưỡng đã chọn |

Công thức cho các thời điểm có mẫu số dương và cùng phạm vi:

```text
5xx_error_rate_pct(t) = 100 × 5xx_requests_per_second(t)
                              / total_requests_per_second(t)

Chỉ định nghĩa tỷ lệ khi mẫu số > 0 và dữ liệu hợp lệ.
```

**Diễn giải:**

- `0%` tại 10:01 có thể là số liệu hợp lệ nếu exporter duy trì đúng counter series hoặc cách tính được thiết kế để phân biệt “không lỗi” với “không có telemetry”.
- 10:02 phải thể hiện **thiếu dữ liệu**, không nhất thiết là request rate `0`.
- 10:03 có tổng bằng 0. Nếu zero là số đo thật, tình trạng **không có traffic** vẫn khác việc tỷ lệ lỗi là 0%. Đặt panel traffic cạnh panel error rate.
- 10:04 là tín hiệu **chất lượng dữ liệu hoặc phép tính cần kiểm tra**. Một 5xx rate lớn hơn tổng response rate, khi đo đúng cùng tập và cửa sổ, không hợp lý; đừng chỉ mở rộng trục thành 150% để coi đó là bình thường.

Cách trực quan hóa tốt phải khiến người đọc **nhìn thấy sự khác nhau giữa các hàng**, chứ không làm cả ba thời điểm 10:01–10:03 trở thành cùng một ô xanh `0%`.

## 4. Vị trí lỗi trong đường đi quan sát

Dữ liệu đi qua nhiều tầng trước khi xuất hiện trên màn hình:

```mermaid
flowchart TD
    A["Ứng dụng: metrics, logs và traces"] --> B["Scrape / export / ingest"]
    B --> C["Datasource\nPrometheus / Loki / Tempo"]
    C --> D["Grafana query + variables + time range"]
    D --> E{"Query thành công?"}
    E -->|Không| F["Query error\nXem lỗi và kết nối"]
    E -->|Có| G{"Có mẫu hoặc hàng dữ liệu?"}
    G -->|Không| H["No data\nKiểm tra source / filter / thời gian"]
    G -->|Có| I["Data frame + transformations"]
    I --> J{"Giá trị hữu hạn, hợp lệ?"}
    J -->|Không| K["Null / NaN / Inf / sai miền\nKiểm tra tính toán và chất lượng"]
    J -->|Có| L{"Vượt ngưỡng vận hành?"}
    L -->|Có| M["Bất thường hợp lệ\nĐối chiếu SLI, logs và traces"]
    L -->|Không| N["Giá trị hợp lệ\nHiển thị đúng đơn vị và ngữ cảnh"]
```

**Query Inspector** và **Panel Inspect → Data/Query/Stats** giúp xác định bước nào xảy ra vấn đề. Tùy phiên bản Grafana hoặc plugin, bạn có thể xem dữ liệu trước/sau transformations; nếu không có lựa chọn đó, so sánh raw query trong **Explore** với cấu hình panel.

Ba nguyên tắc khi kiểm tra:

1. **Đọc query trước khi đọc màu:** sai label, tenant hoặc time range có thể làm query trả rỗng trong khi hệ thống vẫn có dữ liệu.
2. **Đọc kiểu và mẫu trước khi áp value mapping:** một `NaN` của tỷ lệ thường xuất phát từ công thức, không phải thiếu màu phù hợp.
3. **Đừng che dữ liệu xấu ở lớp presentation:** đổi `null` thành `0`, cắt số âm về 0 hoặc ép min/max có thể che sự cố thực hoặc hỏng pipeline.

## 5. Prometheus: phân biệt giá trị 0, missing series và scrape lỗi

Trong Prometheus, mỗi time series được định danh bởi **metric name + labels**. Query có thể trả một số, một vector nhiều series hoặc một vector rỗng. Những kết quả đó không đồng nghĩa.

### 5.1. Kiểm tra target bằng `up`

Trong Grafana **Explore**, chọn datasource Prometheus có dữ liệu và thử:

```promql
up{job="checkout"}
```

Với target được Prometheus scrape:

- `up = 1`: lần scrape tương ứng thành công.
- `up = 0`: lần scrape tương ứng thất bại.
- **Không có series**: selector không khớp, target không còn được quan sát, series đã stale hoặc dữ liệu chưa/không còn trong phạm vi truy vấn.

`up=1` **không bảo đảm** checkout đang trả request thành công; nó chỉ xác nhận đường scrape theo cơ chế của Prometheus. Môi trường có thể đặt tên job khác; thay `checkout` bằng tên thực có thay vì kết luận thiếu dữ liệu khi nhãn không khớp.

### 5.2. Đo tuổi mẫu nhưng không đánh đồng với kiểm tra mất series

Có thể dùng PromQL Instant:

```promql
time() - timestamp(up{job="checkout"})
```

Đơn vị kết quả là **giây**, với những series `up` còn hiện diện. Nếu series biến mất khỏi kết quả vì không có mẫu trong lookback/staleness, biểu thức cũng **không trả một tuổi mẫu lớn** cho series đó. Vì vậy nên có phép kiểm tra sự vắng mặt riêng nếu yêu cầu giám sát telemetry.

Ví dụ, nếu mục tiêu là biết có **bất kỳ mẫu `up`** nào của job đó trong 5 phút vừa qua:

```promql
absent_over_time(up{job="checkout"}[5m])
```

Biểu thức trả một phần tử giá trị `1` khi **không có mẫu khớp trong toàn bộ cửa sổ 5 phút**, và trả vector rỗng khi có ít nhất một mẫu. Nó **không** phát hiện target đã được scrape nhưng `up=0`; để nhận biết scrape thất bại, cần quan sát `up` riêng. Query cũng không bảo đảm đồng thời phát hiện thiếu **một instance** trong một job nhiều instance; phải thiết kế phép kiểm tra theo tập target dự kiến.

### 5.3. Một selector không có kết quả không phải lỗi mạng

Hãy thử một label không tồn tại trong môi trường thực hành:

```promql
up{job="__not_a_real_job__"}
```

Đây là **query hợp lệ** nhưng có thể trả **vector rỗng**. Trong Query Inspector, thấy query thành công và 0 series thì cần kiểm tra **selector/dữ liệu**, không phải tự kết luận Grafana mất kết nối.

Ngược lại, nếu datasource báo `no such host`, `401 Unauthorized` hoặc `timeout`, đó là vấn đề **thực thi/kết nối/quyền**, cần kiểm tra thông báo lỗi và đường Grafana backend → datasource.

## 6. Tỷ lệ lỗi: cẩn thận với mẫu số 0 và missing numerator

Giả sử ứng dụng có metric counter `http_requests_total`, label `service` và `status` chứa mã HTTP dạng chuỗi. Để tính tổng request rate và 5xx rate:

```promql
# Query A: tất cả HTTP responses của checkout (req/s)
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
```

```promql
# Query B: chỉ HTTP responses 5xx của checkout (req/s)
sum(
  rate(http_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
```

Các comment trên chỉ để diễn giải trong bài học; nếu editor/plugin không chấp nhận comment theo cách viết, bỏ các dòng comment. Điều kiện `status=~"5.."` chỉ đúng khi labels có đúng ba chữ số mã HTTP; không áp dụng nguyên trạng nếu nguồn dùng `status_code` hoặc `status_class`.

Một tỷ lệ lỗi minh họa:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout"
}[5m]))
```

**Không nên tự động đọc `No data` như `0%`.** Nếu chưa từng có response 5xx, một exporter có thể chưa tạo series counter cho status đó; tử số rỗng làm cả phép chia **không có kết quả** thay vì tạo 0. Nếu mẫu số bằng 0, kết quả có thể là `NaN` hoặc vô hạn tùy các toán hạng thực sự hiện diện. Nếu tất cả series mất do lỗi scrape hoặc ingest, ratio không thể được xem là đáng tin.

### 6.1. Vì sao `or vector(0)` dễ gây sai lệch?

Một mẹo thường thấy là ép mọi kết quả thiếu thành 0:

```promql
sum(rate(http_requests_total{
  service="checkout",
  status=~"5.."
}[5m])) or vector(0)
```

`or vector(0)` có thể giúp một biểu thức không trả series sinh ra mẫu bằng 0, nhưng **nó không tự phân biệt** “không có lỗi 5xx” với “không có telemetry”. Nếu dùng tùy tiện cho cả tỷ lệ lỗi, dashboard có thể chuyển sang màu xanh khi backend không còn thấy request nào.

Khi cần xử lý trường hợp **không có lỗi nhưng có traffic**, hãy thiết kế instrumentation/counters cho tình huống zero, kiểm tra sự hiện diện của **tổng traffic** và **tín hiệu scrape/ingest**, và đưa quy tắc thay thế vào logic có điều kiện rõ ràng. Không dùng một phép điền 0 chung làm giải pháp cho mọi trạng thái rỗng.

### 6.2. Công thức cần đúng ở cả tử số lẫn mẫu số

- Cùng **service, environment, route, tenant** và phạm vi thời gian.
- Cùng cửa sổ `rate(...[5m])` hoặc cách tổng hợp tương đương.
- Tử là tập con hợp lệ của mẫu. Nếu 5xx rate lớn hơn all responses rate, phải kiểm tra duplicate series, selectors hoặc hai metric đo khác nhau.
- Counter cần dùng `rate()`/`increase()` phù hợp; không cộng các raw counter như một rate.
- Nếu muốn báo cáo `0–100%`, dùng unit phù hợp với **giá trị sau khi nhân 100**.

**Kết luận:** trình bày không thể thay thế định nghĩa SLI đúng; một phép chia sai không trở nên đáng tin nhờ ngưỡng màu.

## 7. Hiển thị số đặc biệt trong Grafana Stat và Gauge

Một panel **Stat** thường hiển thị một giá trị được chọn từ chuỗi, ví dụ `Last` hoặc `Last (not null)`, tùy reducer và phiên bản. **Gauge** cũng thường hiển thị một số trên thang đo được cấu hình. Với dữ liệu thiếu, người thiết kế cần xác định **đang thiếu giá trị hay thiếu toàn bộ kết quả**.

### 7.1. Thiết lập field options theo ý nghĩa

Trong **panel editor** của bản thực hành, tìm các phần tương đương:

| Tùy chọn | Dùng để làm gì | Lưu ý |
| --- | --- | --- |
| **Unit** | Định nghĩa đơn vị để hiển thị | `Percent (0–100)` cho tỷ lệ đã nhân 100; `Percent (0.0–1.0)` khi dữ liệu là phần thập phân |
| **Decimals** | Kiểm soát chữ số thập phân | `0.04%` có thể bị làm tròn thành `0%` nếu đặt 0 decimals |
| **Min/Max** | Đặt giới hạn thang Gauge/đồ thị | Không nên làm mất cảnh báo về giá trị vượt giới hạn thực tế |
| **No value** | Chọn văn bản thay thế khi **không có một giá trị có thể hiển thị** trong trường hợp visualization hỗ trợ | Không phải giải pháp chữa lỗi query hay khôi phục dữ liệu |
| **Value mappings** | Ánh xạ một giá trị, khoảng hoặc giá trị đặc biệt thành nhãn/màu hiển thị | Chỉ thay cách trình bày; không thay số liệu gốc |
| **Thresholds** | Chọn ranh giới màu theo ngưỡng | Không đồng nghĩa tự tạo alert rule |
| **Reduce options** | Chọn phép rút chuỗi thành một số như Last/Mean | `Last (not null)` có thể cho thấy một giá trị cũ khi các mẫu gần đây đang thiếu |

Ví dụ với panel tỷ lệ lỗi checkout, nếu môi trường hỗ trợ **Special value mapping**, có thể đặt:

| Dữ liệu/hiện tượng | Nhãn hiển thị gợi ý | Mục đích |
| --- | --- | --- |
| Giá trị numeric `0` hợp lệ | `0%` hoặc `Không có 5xx trong mẫu quan sát` | Không làm người xem nhầm 0 với mất dữ liệu |
| `Null`/thiếu giá trị | **Chưa có số liệu** | Thông báo rằng tỷ lệ chưa xác định |
| `NaN` | **Không thể tính – kiểm tra mẫu số** | Cảnh báo phép tính không hữu hạn |
| `+Inf`/`-Inf` | **Kết quả không hợp lệ** | Cần kiểm tra phép toán và dữ liệu nguồn |
| Query error | **Lỗi truy vấn** từ trạng thái lỗi/query Inspector | Không cố biến lỗi thành một giá trị hợp lệ |

Các mục **Special** thực tế và cách áp dụng màu tùy visualization/phiên bản; không nên giả định Grafana luôn cho ánh xạ toàn bộ loại đặc biệt trong mọi panel. Panel `No data` hoặc query error có thể dùng **trạng thái hiển thị riêng**, không nhất thiết đi qua cơ chế field value mapping. Kiểm tra trong Preview bằng dữ liệu thử nghiệm thật.

### 7.2. Đừng để “last non-null” che việc mất mẫu gần đây

Giả sử Stat cho thấy `0,5%` từ 10:00, nhưng scrape ngừng sau 10:00. Nếu reducer lấy **giá trị không-null gần nhất**, panel có thể vẫn hiện `0,5%` dù bây giờ đã 10:10. Giá trị cũ không sai về quá khứ, nhưng **sai ngữ cảnh thời điểm hiện tại**.

Để tránh, cần kiểm tra **timestamp mẫu mới nhất**, phạm vi time picker và **data freshness**, hoặc bổ sung panel/tín hiệu nhận biết mất telemetry. Nếu có lựa chọn reducer `Last` so với `Last (not null)`, hiểu chúng khác nhau ra sao trên các null/series gaps của datasource bạn đang dùng; không dùng một lựa chọn mặc định như bảo đảm freshness.

## 8. Thiết kế ngưỡng: màu biểu diễn tình trạng vận hành, không xác định chất lượng dữ liệu

Ngưỡng (*thresholds*) giúp biểu đồ/Stat/Gauge chuyển màu khi giá trị **hợp lệ** vượt ranh giới. Ngưỡng phải gắn với định nghĩa SLI, SLO hoặc capacity, không chỉ chọn màu theo cảm tính.

Ví dụ giả định cho **5xx error rate (%)** đã nhân 100:

| Miền giá trị hợp lệ | Màu gợi ý | Diễn giải cần kiểm chứng |
| --- | --- | --- |
| `0% ≤ x < 1%` | Xanh | Trong mức mục tiêu thử nghiệm |
| `1% ≤ x < 5%` | Vàng | Bắt đầu suy giảm so với mục tiêu |
| `5% ≤ x ≤ 100%` | Đỏ | Vượt ngưỡng nghiêm trọng trong ví dụ |
| `x < 0%` hoặc `x > 100%` | **Dữ liệu bất hợp lý** | Không chỉ tô đỏ; phải kiểm tra phép đo |
| `null` / `No data` / `NaN` | **Không đủ dữ liệu hoặc không tính được** | Không coi như 0% hay màu xanh |

Các số **1% và 5% chỉ là ví dụ**; trong vận hành phải lấy ngưỡng từ SLO, traffic, error budget, mức độ rủi ro và thời gian đo của hệ thống.

Trong Grafana, ngưỡng thường có **Base** và các mốc giá trị. Khi dữ liệu query đã là phần trăm trên thang **0–100**, ưu tiên **threshold mode Absolute** với các mốc `1` và `5`. Nếu giao diện có mode **Percentage**, cần hiểu nó có thể là **vị trí tương đối so với min/max thang hiển thị**, không tự động là tỷ lệ lỗi thật. Không dùng “5% của thang Gauge” thay cho ngưỡng lỗi `5%` nếu cách tính không trùng.

**Một threshold hiển thị không phải alert rule.** Đặt nền Stat đỏ khi `x ≥ 5` chưa tự tạo cảnh báo gửi đến người trực ca; Grafana-managed alerting cần quy tắc, lịch đánh giá, xử lý no-data/error, notifications và quyền riêng.

### 8.1. Kiểm soát làm tròn và đổi đơn vị

Nếu backend trả `0.0009` dưới dạng tỷ lệ phần thập phân, giá trị tương ứng là **0,09%**. Gắn unit dạng `Percent (0–100)` cho số `0.0009` mà không nhân 100 sẽ tạo hiển thị sai về mức độ. Ngược lại, nếu query đã `100 * ...`, dùng unit percent kiểu 0–100; không yêu cầu plugin tự nhân thêm 100 lần.

Tương tự, độ trễ tính bằng **giây** nhưng panel được đặt unit **milliseconds** không có nghĩa số gốc đã được nhân 1.000 theo đúng toán học; hãy kiểm tra ý nghĩa của unit/scaling trong Grafana và truy vấn kết quả, nhất là khi đặt threshold ở `ms`.

## 9. Time series: khoảng trống nên được nhìn thấy

Trong **Time series**, thiếu mẫu tại một hoặc nhiều timestamps thường cần được hiển thị như **khoảng trống/gap**, đặc biệt khi sự thiếu dữ liệu là tín hiệu quan trọng.

Giả sử worker queue depth:

| Thời gian | Queue depth |
| --- | ---: |
| 11:00 | 5 |
| 11:01 | 9 |
| 11:02 | *null* |
| 11:03 | *null* |
| 11:04 | 25 |

Nếu bật kiểu **nối qua null**, đường có thể kéo liền từ 9 lên 25, khiến người đọc tưởng có quá trình tăng liên tục. Nhưng **không có mẫu tại 11:02 và 11:03**. Nếu có lựa chọn **Connect null values** hoặc cấu hình gap tương đương, phải quyết định dựa vào ngữ nghĩa metric và thời gian mất mẫu.

Các quy tắc thực hành:

- **Metric quan trọng cho phát hiện outage:** ưu tiên nhìn thấy gap hoặc có tín hiệu độc lập về telemetry freshness; không tùy tiện nối khoảng trống dài.
- **Dữ liệu cảm biến/metric có tần suất khác nhau:** xem độ phân giải và time alignment; gap ngắn có thể do lấy mẫu khác nhịp, không nhất thiết lỗi hệ thống.
- **Không tự điền `0`:** giữ missing nếu “chưa biết” khác “đo được 0”.
- **Không lạm dụng trục Y:** đặt Min=0 có thể hữu ích cho count/queue không âm, nhưng cũng có thể **che dữ liệu âm bất hợp lý** ở ngoài vùng hiển thị nếu không có kiểm tra khác.
- **Tooltip/legend:** đối chiếu điểm gần gap bằng Inspect; legend `Last` có thể khác timestamp mong muốn.

Đối với dữ liệu dạng **long/wide/multi-frame**, một field khác thiếu ở cùng mốc không tự nghĩa tổng của các fields phải bằng 0. Transformations như join/merge, `Fill missing values` hoặc các phép reduce có thể làm thay đổi ý nghĩa trước khi vẽ. Khi thấy đường đột ngột bằng 0, hãy kiểm tra **raw frame** trước và sau transformations.

## 10. Table: cho người vận hành thấy cả số đo lẫn chất lượng

**Table** phù hợp để liệt kê nhiều service/route/pod, mỗi hàng có **giá trị**, **độ mới**, **trạng thái dữ liệu** và **ngưỡng** rõ ràng. So với chỉ tô nền đỏ/xanh, một cột trạng thái giúp người trực ca thấy vì sao hàng đó đáng chú ý.

Ví dụ:

| service | requests/s | 5xx (%) | sample age (s) | data status |
| --- | ---: | ---: | ---: | --- |
| checkout | 100 | 2,0 | 20 | `VALID` |
| catalog | 0 | *không xác định* | 18 | `NO_TRAFFIC` |
| payment | *trống* | *trống* | *không rõ* | `NO_TELEMETRY` |
| gateway | 100 | 150 | 22 | `INVALID_RATIO` |

Các trạng thái này là **quy ước thiết kế của bảng minh họa**, không phải tên trạng thái tự sinh mặc định của Grafana. Ý nghĩa quan trọng là **tách giá trị số với chất lượng phép đo**.

### 10.1. Ví dụ SQL phân loại đầu ra một cách tường minh

Giả sử datasource PostgreSQL có bảng tổng hợp **minh họa** `service_windows`, mỗi hàng là một bucket đã lưu với các cột `window_start`, `service`, `samples_seen`, `requests`, `errors_5xx`. Đây không phải schema mặc định của Prometheus/Loki/Tempo.

```sql
SELECT
  window_start AS "time",
  service,
  requests,
  errors_5xx,
  CASE
    WHEN samples_seen > 0
      AND requests > 0
      AND errors_5xx BETWEEN 0 AND requests
    THEN ROUND(100.0 * errors_5xx / requests, 2)
    ELSE NULL
  END AS error_pct,
  CASE
    WHEN samples_seen IS NULL OR samples_seen = 0
      THEN 'NO_TELEMETRY'
    WHEN samples_seen < 0 OR requests IS NULL OR errors_5xx IS NULL
         OR requests < 0 OR errors_5xx < 0
         OR errors_5xx > requests
      THEN 'INVALID'
    WHEN requests = 0
      THEN 'NO_TRAFFIC'
    ELSE 'VALID'
  END AS data_status
FROM service_windows
WHERE $__timeFilter(window_start)
ORDER BY window_start ASC, service ASC;
```

Truy vấn cố ý giữ `error_pct = NULL` khi **không có mẫu**, **không có traffic**, hoặc **số liệu không hợp lệ**; cột `data_status` cho biết *vì sao*. Số mẫu âm được phân loại `INVALID`; nếu bảng nguồn có thêm các trạng thái bất thường khác, cần bổ sung quy tắc kiểm tra tương ứng.

**Giới hạn:** SQL chỉ phân loại **những hàng tồn tại**. Nếu hệ thống hoàn toàn không tạo hàng cho một service/window, truy vấn không tự sinh hàng `NO_TELEMETRY`; cần bảng service kỳ vọng, lịch bucket hoặc một phép kiểm tra sự hiện diện để phát hiện dịch vụ mất dữ liệu. Không thể chỉ dùng `CASE` trên những hàng đã mất để tìm hàng thiếu.

Từ một Table panel, bạn có thể dùng **value mappings** cho cột `data_status` (VALID, NO_TRAFFIC, NO_TELEMETRY, INVALID) và thresholds cho cột `error_pct` khi nó có giá trị hợp lệ. Đừng ép `NULL` thành 0 chỉ để bảng kín ô.

## 11. Giá trị hữu hạn nhưng ngoài dự kiến: kiểm tra phép đo trước khi kết luận

Một số bất thường là **sự cố thực**, một số là **vấn đề instrumentation hoặc truy vấn**. Trước khi dùng màu ngưỡng, xác định **miền giá trị hợp lệ** của metric:

| Metric/biểu thức | Miền hoặc giới hạn mong đợi | Nếu vượt ngoài |
| --- | --- | --- |
| Số request/giây | Thường không âm với rate của counter đúng | Xem counter semantics, reset, query và nhãn |
| Error rate 5xx (%) với tử là tập con của mẫu | `0–100%` khi mẫu dương và đồng nhất | Xem mẫu số, double counting, điều kiện lọc |
| Duration/latency của một request | Thường không âm | Xem units, đồng hồ, phép trừ timestamp |
| `up` của Prometheus | `0` hoặc `1` | Xem có đúng metric/query chưa |
| Queue depth | Thường không âm; có thể > capacity nếu capacity được định nghĩa khác | Kiểm tra definition, oversubscription và source |
| CPU utilization (%) | Giới hạn tùy mẫu số (1 core, quota, toàn node) | Không gắn mặc định 100% là “sai” nếu metric cho phép vượt quota do cách đo |
| Histogram quantile/p95 | Có ý nghĩa theo phân phối được đo | Không lấy trung bình các p95 từng instance để gọi là p95 toàn cụm |

### 11.1. Spike hợp lệ không phải luôn là lỗi dữ liệu

Một queue tăng từ 100 lên 20.000 có thể là **tình trạng bão hòa thật**. Không xóa outlier chỉ vì nó làm trục Y mất cân đối. Ngược lại, một error rate 150% trong định nghĩa tử nằm trong mẫu là tín hiệu phép tính/đo lường cần kiểm tra, không chỉ là “sự cố rất nghiêm trọng”.

Khi giá trị vượt dự kiến, thực hiện:

1. Xác nhận **unit, phép tổng hợp, rate window, time range** và tags/labels.
2. Mở **Explore/Inspect** để nhìn giá trị nguồn trước transformations.
3. Kiểm tra **độ mới**, missing samples, counter reset, thay đổi nhãn và scrape/export pipeline.
4. Đối chiếu một **tín hiệu độc lập**, ví dụ traffic tại gateway, logs lỗi hoặc trace duration.
5. Chỉ khi có bằng chứng mới sửa thresholds hoặc quy tắc loại outlier; không sửa để “màu xanh trở lại”.

### 11.2. Đừng dùng `clamp` để xóa dị thường khi chưa hiểu nguyên nhân

PromQL có những hàm như `clamp_min()`/`clamp_max()` để giới hạn giá trị. Chúng hữu ích khi giá trị vượt miền là một sai lệch nhỏ có lý do đã biết và được xử lý công khai. Nhưng nếu bạn tự `clamp_max(error_pct, 100)`, một giá trị bất hợp lý `150%` sẽ hiện thành **100%** và làm mất dấu hiệu sai mẫu số.

Tương tự, giới hạn hiển thị `max=100` không nên thay cho một bước kiểm tra data quality. Giữ một dấu hiệu hoặc panel về tính hợp lệ của phép đo khi ngoài miền là vấn đề quan trọng.

## 12. Logs và traces: không có sự kiện không phải không có lỗi

Khi điều tra dashboard với **Loki** và **Tempo**, cần hiểu hai nguồn này có đặc tính thiếu dữ liệu khác metrics.

### 12.1. Loki: không thấy log khớp query

Ví dụ LogQL minh họa:

```logql
{service_name="checkout"} |= "timeout"
```

Nếu query không trả dòng nào, có thể không phát sinh log timeout, nhưng cũng có thể:

- Stream dùng nhãn khác, ví dụ `service` thay vì `service_name`.
- Time range/tenant/environment sai, retention hoặc ingestion delay.
- Ứng dụng không ghi log timeout hoặc pipeline đã drop/sampling logs.
- Điều kiện `|= "timeout"` chỉ lọc chuỗi và bỏ qua thông điệp dùng cách diễn đạt khác.

Vì thế “**No logs found**” không phải bằng chứng tỷ lệ request lỗi bằng 0. Nếu cần đo xu hướng số dòng, dùng **LogQL metric query**, xác định đúng **log lines/s** thay vì tự gọi là failed requests/s.

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

Nếu query log là empty và cũng không có metric traffic, cần kiểm tra pipeline/correlation chứ không điền toàn bộ panel thành 0.

### 12.2. Tempo: không tìm thấy trace

Tempo có sampling, độ trễ export/ingest/search và retention; một trace không tìm được trong Explore không chứng minh request đó không xảy ra. Khi có trace ID từ logs hoặc exemplar, kiểm tra:

- ID và service/tenant có đúng?
- Trace còn trong retention và đã được ingest/searchable chưa?
- Sampling policy có giữ lại loại request đang điều tra?
- Quyền datasource và thời gian có phù hợp?

Traces giúp giải thích **vì sao một request chậm/lỗi** bằng spans và dependency; không thay mẫu số SLI request-level khi coverage/sampling chưa được hiểu. **Không dựng 100% tỷ lệ request lỗi từ tập traces sampled** rồi coi đó là toàn bộ traffic.

## 13. Panel thresholds khác Grafana Alerting No Data/Error

Một panel Stat hoặc Time series đổi màu theo ngưỡng là **gợi ý trực quan**. Grafana-managed alerting có quy tắc đánh giá chạy ở **backend** theo lịch riêng và thường có cấu hình xử lý **No Data** và **Error** theo rule hoặc phiên bản.

| Tình huống | Panel Grafana | Alert rule |
| --- | --- | --- |
| Giá trị hợp lệ vượt ngưỡng | Đổi màu hoặc hiển thị ngưỡng trên panel | Có thể phát cảnh báo **nếu** rule riêng đã được tạo, đáp ứng điều kiện và đánh giá |
| Query không trả dữ liệu | Hiển thị No data hoặc giá trị rỗng/mapping tùy panel | Cách xử lý No Data do rule/cấu hình quyết định, không tự là “OK” |
| Query bị lỗi | Hiển thị lỗi query/datasource | Cách xử lý Error do rule/cấu hình quyết định, không mặc nhiên giống No Data |
| Giá trị `NaN`/`Inf` | Có thể hiển thị giá trị đặc biệt hoặc trạng thái không mong muốn | Cần biết evaluator xử lý non-finite values thế nào và thử rule thực tế |
| Không có người mở dashboard | Không còn phiên tự refresh UI đang hoạt động | Backend alert rule vẫn có thể đánh giá theo lịch, nếu được cấu hình |

**Chính sách quan trọng:** không coi missing telemetry là tín hiệu “không có lỗi”. Với hệ thống quan trọng, có thể cần **cảnh báo về sự vắng mặt của series/scrape/heartbeat** ngoài cảnh báo về error rate và latency. Tuy nhiên, `No Data` không luôn tương đương outage của ứng dụng; có thể là service chủ động không gửi traffic, query filter sai hoặc backend lỗi.

Khi thiết kế alert, xác định riêng:

1. **Ngưỡng lỗi nghiệp vụ** (ví dụ error rate cao khi traffic đủ mẫu).
2. **Mất tín hiệu** (ví dụ target dự kiến không được scrape trong một cửa sổ, hoặc heartbeat dừng).
3. **Lỗi thực thi query/monitoring** (ví dụ backend datasource không truy cập được).
4. **Thời gian pending/evaluation**, tránh báo động vì một khoảng mất mẫu quá ngắn nhưng không trì hoãn phản ứng không cần thiết.

Cần thử rule trong môi trường phù hợp và đọc chính sách No Data/Error ở phiên bản Grafana đang chạy. **Value mapping “No data” trong panel không cấu hình cách alert gửi thông báo.**

## 14. Thực hành: dựng panel phân biệt bốn trạng thái

Làm trên dashboard thực hành hoặc bản sao được phép sửa. Có thể học các bước đọc dữ liệu trong Explore nếu không có quyền lưu dashboard. Những ví dụ Prometheus chỉ có tác dụng khi môi trường thật có metric/labels tương ứng.

### Bước 1 — Tìm dữ liệu thật và kiểm tra raw query

Mở **Explore → Prometheus**, chọn `Last 30 minutes`. Thử `up` và query tổng request rate ở phần 6 (điều chỉnh `service` thực tế). Kiểm tra có series nào, nhãn `job`/`instance`/`service` nào và timestamp mẫu gần nhất.

Ghi ít nhất một ví dụ về **0 có mẫu** và một trường hợp **không có series**, chẳng hạn query `up{job="__not_a_real_job__"}` trong môi trường thực hành.

### Bước 2 — Tạo panel Traffic riêng

Tạo **Time series** tên `Checkout requests/s`, unit `req/s` với query tổng request rate. Đây là tín hiệu bổ trợ bắt buộc khi diễn giải tỷ lệ lỗi: **0% lỗi với traffic 0** không đủ kết luận người dùng đang được phục vụ.

### Bước 3 — Tạo panel Error rate và đặt unit đúng

Tạo Stat hoặc Time series tên `Checkout 5xx error rate (%)`, dùng tỷ lệ `100 * tử / mẫu` ở phần 6. Chọn unit **Percent (0–100)**, decimals đủ nhìn thấy lỗi nhỏ. Đối chiếu giá trị query trong Explore trước khi dùng color thresholds.

### Bước 4 — Thiết kế trạng thái missing và invalid

Tìm **No value** và **Value mappings**. Nếu hỗ trợ, biểu diễn `null` thành `Chưa có số liệu` và `NaN` thành `Không thể tính`. Giữ query error là **lỗi**, không giả số 0. Nếu phiên bản Grafana không có mapping đặc biệt tương ứng, ghi rõ trạng thái trong mô tả/đặt thêm bảng data quality hoặc indicator; không bịa rằng chức năng đó chắc chắn có.

### Bước 5 — Áp ngưỡng cho giá trị hữu hạn

Đặt thresholds **Absolute** minh họa tại `1` và `5` (ứng với 1%, 5%) trên panel error rate có giá trị 0–100. Kiểm tra một giá trị hợp lệ trong miền, một giá trị vượt ngưỡng và cách render khi No data. Không đánh giá quy tắc alert từ màu panel.

### Bước 6 — Quan sát khoảng thiếu trong Time series

Dùng một series có khoảng trống thật hoặc một nguồn thử nghiệm được phép, so sánh đường có/không có **Connect null values** nếu bản Grafana hỗ trợ. Quan sát Inspect → Data và giải thích vì sao đường nối qua một khoảng trống không tạo ra mẫu mới.

### Bước 7 — Drill down để phân loại bất thường

Nếu một giá trị tăng mạnh, mở **Explore** với cùng time range và labels, đối chiếu traffic/error-rate; tra logs Loki và traces Tempo khi các datasource đã có. Với tỷ lệ >100%, ưu tiên kiểm tra query/mẫu số trước khi suy luận ứng dụng hỏng. Với No data, kiểm tra scrape/ingest/labels/query errors trước khi suy hệ thống hồi phục.

### Bước 8 — Lưu, đọc lại và kiểm chứng

Áp dụng thay đổi từ panel editor, **Save dashboard** và tải lại dashboard nếu có quyền; với dashboard do provisioning/Git quản lý, làm theo quy trình cập nhật nguồn hoặc dùng bản sao. Kiểm tra unit, thresholds, value mappings, time range, labels, gap display và liên kết điều tra vẫn đúng sau reload.

## 15. Case study: “0% lỗi” nhưng dịch vụ không thể phục vụ

Một nhóm vận hành quan sát checkout qua Grafana. Trước 10:00, error rate 5xx là `0,5%` với traffic `400 req/s`. Vào 10:01, một thay đổi network policy làm đường scrape hoặc truy vấn tới hệ thống metrics bị gián đoạn; trên dashboard, panel error rate xuất hiện `0%` xanh nhờ một phép ép **No data thành 0**. Đội vận hành tưởng dịch vụ đã phục hồi.

Tuy nhiên, khi kiểm tra:

- **Traffic panel** cũng không còn mẫu đúng với thời gian hiện tại; điều này không tương đương xác nhận `0 req/s`.
- **Query Inspector** cho thấy query không trả series hoặc báo lỗi kết nối, tùy đường dữ liệu bị ngắt.
- Biểu thức `up` ở datasource trực tiếp hoặc các tín hiệu scrape/ingest khác chỉ ra telemetry có vấn đề; cần phân biệt scrape thất bại `up=0` với query không thấy `up`.
- **Loki** có thể vẫn chứa log truy cập hoặc lỗi, nhưng logs cũng có thể đến muộn; **Tempo** có thể có trace hoặc bị sampling nên không được dùng một mình để chứng minh trạng thái toàn bộ request.

Nhóm thực hiện:

1. Gỡ bỏ quy tắc ép **mọi missing → 0** khỏi panel error rate.
2. Gắn tín hiệu mất telemetry riêng và kiểm tra routing/network policy của hệ thống observability.
3. Giữ panel **traffic** và **error rate** cùng time range, làm rõ trạng thái `NO_DATA`/`NO_TRAFFIC`/`INVALID`.
4. Kiểm tra ứng dụng bằng nguồn độc lập (ví dụ gateway metrics, logs hoặc synthetic check được hệ thống vận hành cho phép) trước khi kết luận có outage ứng dụng.
5. Chỉ sau khi nguồn dữ liệu trở lại mới kiểm tra tỷ lệ lỗi và SLO để xác minh phục hồi.

**Bài học:** một ô xanh có thể đang biểu diễn **thiếu bằng chứng**, không phải **bằng chứng không có lỗi**. Chất lượng telemetry phải được quan sát độc lập với chất lượng dịch vụ.

## 16. Bảng chẩn đoán nhanh cho “panel trông bất thường”

| Triệu chứng | Giả thuyết cần xét | Kiểm tra ưu tiên |
| --- | --- | --- |
| Stat hiển thị `0%` dù backend không trả series | Value mapping, `or vector(0)` hoặc fill zero | Mở Query/Inspect, bỏ phép thay thế thử trên bản thực hành |
| Stat vẫn hiện số cũ sau outage telemetry | Reduce `Last (not null)` hoặc cache | Xem timestamp mẫu mới nhất, cache và cảnh báo mất dữ liệu |
| Time series nối liền qua 10 phút thiếu mẫu | Connect null values/transformations | Đọc raw points và khoảng gap |
| Error rate >100% | Tử/mẫu khác phạm vi hoặc double counting | So counters, time windows, selectors, labels |
| Error rate âm | Toán học sai, metric type sai, timestamp/counter reset | Xem raw metric và phép rate/delta |
| Latency `+Inf` hoặc `NaN` | Phép tính không hữu hạn hoặc dữ liệu nguồn đặc biệt | Xem mẫu số, phân phối, metric query |
| Không thấy `up` | Target không có, stale, job sai hoặc datasource lỗi | Thử query rộng, kiểm tra discovery, Query Inspector và scrape |
| Logs Loki không có dòng `error` | Không có log thật, label sai, retention hoặc ingest delay | Xem stream selector và time range; không suy 0 request errors |
| Tempo không thấy trace | Sampling, search lag, trace ID sai, retention | Xác minh correlation, tenant và nguồn metric |
| Panel đỏ dù service có vẻ khỏe | Ngưỡng đặt sai đơn vị hoặc nguồn đo bất thường | Đối chiếu unit 0–1 với 0–100, SLO và ngữ nghĩa metric |
| Table toàn `No data` sau đổi variable | Filter `service`/`environment` sai hoặc query biến không tương thích | Mở Explore với cùng labels/time range |
| Vẫn lỗi query sau khi đổi visualization | Lỗi ở datasource/auth/SQL/PromQL/network | Đọc lỗi cụ thể; đổi màu không giải quyết |

## 17. Checklist và bài tập tự kiểm tra

### 17.1. Checklist trước khi xuất bản dashboard

- [ ] Mỗi metric có **định nghĩa rõ**, đơn vị, cửa sổ đo và miền giá trị hợp lệ.
- [ ] Tôi phân biệt **số 0, null, không có series, NaN/Inf và query error**.
- [ ] Panel thể hiện **No data/không thể tính** khác với trạng thái “đạt mục tiêu”.
- [ ] `No value`/value mappings chỉ thay trình bày; không làm sai dữ liệu gốc.
- [ ] Thresholds lấy từ **SLO/capacity/định nghĩa metric**, không chỉ từ màu sắc.
- [ ] Ngưỡng Absolute, unit percent 0–1 hay 0–100, decimals được kiểm tra chính xác.
- [ ] Tôi không dùng fill zero, nối gap, reducer last non-null hoặc clamp để che thiếu mẫu mà không có lý do rõ.
- [ ] Tỷ lệ có **mẫu số dương**, tử/mẫu đồng nhất, tín hiệu traffic đi kèm.
- [ ] Tôi đã kiểm tra raw query, timestamps và labels trong **Explore/Inspect**.
- [ ] Có đường điều tra bằng logs Loki/traces Tempo khi hệ thống đã cấu hình liên kết.
- [ ] Tôi hiểu **panel thresholds** khác **Grafana-managed alert rules** và cách xử lý No Data/Error.
- [ ] Tôi đã lưu và xác minh lại trên bản dashboard có quyền sửa; không sửa bừa dashboard do provisioning quản lý.

### 17.2. Bài tập

**Bài tập A — phân loại:** Với mỗi kết quả sau, hãy ghi `VALID_ZERO`, `NO_DATA`, `NO_TRAFFIC`, `NON_FINITE`, `INVALID_VALUE` hoặc `QUERY_ERROR` và bước kiểm tra tiếp theo:

1. PromQL `up{job="missing"}` trả vector rỗng, request thành công.
2. Dashboard có total request rate `0 req/s`, error rate là `NaN`.
3. Error rate = `125%` khi tử số phải là tập con của total.
4. Datasource trả HTTP `401 Unauthorized`.
5. Một counter rate được xác nhận hợp lệ bằng `0 req/s`, target `up=1`.
6. Stat hiện `0,5%` nhưng điểm cuối đã cũ 15 phút và không có mẫu mới.

**Bài tập B — tính toán:** Checkout có `500 requests/s`, `10 5xx/s`. Tính tỷ lệ lỗi theo thang 0–100; giải thích màu theo ngưỡng minh họa `1%` và `5%`. Sau đó giả định tổng requests/s về 0 và 5xx/s về 0: có thể giữ nguyên màu xanh “0% lỗi” không? Vì sao?

**Bài tập C — thực hành Grafana:** Tạo hai panels **Traffic (req/s)** và **5xx error rate (%)**; mở Explore với cùng service/time range để đối chiếu. Cấu hình No value/mapping theo khả năng phiên bản. Giải thích sự khác nhau giữa (a) query trả 0, (b) query trả rỗng, (c) query báo lỗi. Từ một bất thường, mô tả cách đối chiếu logs Loki và traces Tempo mà không coi vắng log/trace là bằng chứng hệ thống khỏe.

### 17.3. Hướng tự kiểm tra kết quả

- A1 là **NO_DATA**, A2 là **NO_TRAFFIC** đồng thời có phép chia **NON_FINITE**, A3 **INVALID_VALUE**, A4 **QUERY_ERROR**, A5 **VALID_ZERO** nếu điều kiện đo được xác nhận. A6 là **giá trị cũ/thiếu dữ liệu mới**, cần theo dõi freshness, không nên coi là phép đo hiện tại.
- B: `100 × 10 / 500 = 2%`, tương ứng **vùng cảnh báo trung gian** theo ngưỡng minh họa. Với `0/0`, tỷ lệ **không xác định**; cần biểu diễn tình trạng no-traffic/no-data thay vì tự ghi 0%.
- C: query thành công trả 0 là **một giá trị đo bằng không**, query thành công trả rỗng là **không có series**, còn query error là **thất bại thực thi**. Đối chiếu cùng ngữ cảnh trước khi kết luận từ các tín hiệu khác.

**Ghi nhớ:** trong Grafana, **thiếu dữ liệu không phải bằng 0**, **không thể tính không phải “đạt ngưỡng”**, và **vượt ngưỡng chưa chắc là lỗi đo lường**. Dashboard đáng tin phải cho thấy cả **giá trị**, **độ mới**, **tính hợp lệ** và **bước điều tra tiếp theo**, thay vì dùng màu xanh để che điều chưa biết.

