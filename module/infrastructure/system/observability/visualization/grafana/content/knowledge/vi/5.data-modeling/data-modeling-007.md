# Giá trị null, dữ liệu thiếu và giá trị bằng 0

Trong một dashboard Grafana, đường biểu diễn nằm ở mức **0**, một điểm dữ liệu **null**, và một khoảng **không có dữ liệu** có thể trông gần giống nhau nếu cấu hình hiển thị không phù hợp. Nhưng chúng có ý nghĩa vận hành rất khác nhau. Một phút có **0 request lỗi** khi hệ thống vẫn nhận request là dấu hiệu tích cực; một phút **không có phép đo nào** có thể là sự cố thu thập telemetry, lỗi truy vấn hoặc dịch vụ ngừng hoạt động. Nếu tự động chuyển mọi khoảng trống thành 0, người trực có thể bỏ sót một sự cố thực sự.

Bài học thuộc chương **Mô hình dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong module này, Grafana truy vấn và trực quan hóa metrics, logs và traces qua Prometheus, Loki, Tempo hoặc các nguồn tương thích; người học dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố. Muốn đưa ra kết luận đúng, trước hết phải hiểu **giá trị quan sát**, **giá trị chưa biết** và **sự vắng mặt của bản ghi** được biểu diễn ra sao trong từng nguồn.

Sau bài này, bạn có thể:

- Phân biệt `0`, `null`, chuỗi thời gian không có sample, series không tồn tại, `NaN` và trạng thái `No data`.
- Giải thích tác động của scrape/ingestion, nhãn, khoảng thời gian, sampling và phép tổng hợp đến dữ liệu trống.
- Thiết kế panel để khoảng trống, lỗi thu thập và giá trị 0 không bị đánh đồng.
- Đọc đúng kết quả PromQL, LogQL và traces khi một nguồn không trả dữ liệu.
- Chọn cách xử lý giá trị thiếu trong transformations, bảng, tính tỷ lệ và cảnh báo theo ngữ nghĩa của phép đo.

## 1. Sáu trạng thái cần phân biệt

Trước khi chọn màu, ngưỡng hoặc cách nối đường biểu diễn, hãy xác định trạng thái dữ liệu ở **tầng nguồn** và **tầng hiển thị**.

| Trạng thái | Ý nghĩa ví dụ | Diễn giải đúng |
| --- | --- | --- |
| **Số 0 được đo** | Counter lỗi không tăng trong khoảng có request; queue length bằng 0 | Có quan sát phù hợp để khẳng định giá trị đang bằng 0 |
| **Giá trị `null` trong một bản ghi** | Hàng dữ liệu vẫn có timestamp nhưng trường latency là null | Có bản ghi, nhưng trường này không có giá trị hữu dụng |
| **Thiếu sample ở một thời điểm** | Exporter không phát mẫu hoặc một lần scrape thất bại | Chưa biết giá trị tại thời điểm đó; nguyên nhân cần kiểm tra |
| **Thiếu cả series hoặc hàng** | Bộ lọc không khớp nhãn; target chưa từng được scrape | Truy vấn không trả đối tượng tương ứng; không thể tự suy ra 0 |
| **`NaN` / vô cực / giá trị không hữu hạn** | Phép tính không xác định, chia cho 0 trong một số trường hợp | Cần xem phép toán và dữ liệu nguồn; không tự coi là 0 |
| **`No data` trên giao diện** | Grafana không nhận được kết quả phù hợp với panel/query | Trạng thái của kết quả truy vấn/hiển thị, không phải phép đo bằng 0 |

**Ví dụ đối chiếu:** một panel “độ dài hàng đợi” hiển thị `0` khi exporter vừa đo được queue rỗng. Đây là quan sát hợp lệ. Nếu exporter bị mất kết nối và panel tự nối đường từ giá trị cũ hoặc điền 0 vào khoảng trống, người xem dễ tưởng hàng đợi đã rỗng dù thực tế không có thông tin.

Trong dữ liệu có cấu trúc, còn phải phân biệt:

- **Trường không có trong schema/bản ghi:** ví dụ một log JSON thiếu khóa `duration_ms`.
- **Trường có mặt với giá trị `null`:** ví dụ `"duration_ms": null`.
- **Trường có giá trị số `0`:** ví dụ `"duration_ms": 0`.
- **Trường có chuỗi `"0"`:** có thể cần chuyển kiểu trước khi dùng như số.

Những trạng thái này có thể được parser hoặc transformation biểu diễn khác nhau. Không nên suy đoán rằng một giá trị rỗng trong Table là một số 0.

## 2. Tại sao “thiếu dữ liệu” không có một nguyên nhân duy nhất?

Hãy xét đường đi của telemetry:

```mermaid
flowchart LR
    A["Workload / ứng dụng"] --> B["Instrumentation / exporter"]
    B --> C["Collector / scrape / agent"]
    C --> D["Prometheus, Loki, Tempo"]
    D --> E["Truy vấn và nhãn lọc"]
    E --> F["Grafana data frames"]
    F --> G["Panel / transformation / alert"]
    X["Không phát sinh sự kiện"] -.-> B
    Y["Scrape lỗi / ingest chậm"] -.-> C
    Z["Sai nhãn, phạm vi thời gian"] -.-> E
    W["Join hoặc fill dữ liệu"] -.-> F
```

Một khoảng trống trên panel có thể xuất hiện vì nhiều nguyên nhân:

1. **Không có hoạt động:** dịch vụ thật sự không nhận request hoặc không phát log trong cửa sổ đang chọn. Một số phép đo có thể ghi 0, trong khi một số phép đo khác hoàn toàn không có bản ghi mới.
2. **Mất quan sát:** exporter, collector, scrape hoặc mạng bị lỗi; backend không có sample mới dù workload có thể vẫn chạy.
3. **Không có đối tượng cần truy vấn:** target chưa được cấu hình, metric chỉ được tạo khi có sự kiện, label không khớp hoặc service bị xóa.
4. **Độ trễ ingest và lấy mẫu:** dữ liệu đến sau hoặc chỉ một phần traces được lưu; cửa sổ ngắn có thể không chứa bản ghi.
5. **Giới hạn truy vấn:** time range, step, điều kiện lọc, retention, quyền hoặc query timeout làm kết quả không như mong đợi.
6. **Biến đổi ở Grafana:** join thiếu khóa chung, reduce/aggregate, đổi kiểu dữ liệu hoặc cách điền giá trị làm xuất hiện/che đi các ô trống.

Do đó, câu hỏi đầu tiên khi gặp khoảng trống phải là **“mất dữ liệu ở lớp nào?”**, trước khi hỏi **“có nên điền giá trị 0 không?”**.

## 3. Mô hình hóa giá trị và trạng thái quan sát riêng biệt

Với các panel dùng để ra quyết định, nên tư duy theo cặp:

> **Giá trị của phép đo** và **trạng thái đủ tin cậy để diễn giải giá trị ấy**.

Ví dụ minh họa cho một metric traffic:

| Phút | Request được quan sát | Trạng thái target | Nhận định |
| --- | ---: | --- | --- |
| 10:00 | 120 | Scrape thành công | Có traffic thực sự được đo |
| 10:01 | 0 | Scrape thành công | Không có request được ghi nhận trong cửa sổ |
| 10:02 | — | Scrape thất bại | Chưa biết có bao nhiêu request; không được tự điền 0 |
| 10:03 | — | Target không còn trong cấu hình | Không có series tương ứng; chưa thể suy về trạng thái ứng dụng |
| 10:04 | 85 | Scrape thành công | Phép đo trở lại |

Dấu “—” trong bảng có nghĩa **không có giá trị để sử dụng**, không tương đương số 0. Tình trạng scrape chỉ là một chỉ báo về pipeline Prometheus, không phải bảo đảm rằng mọi phép đo ứng dụng đều đầy đủ.

Trong thực tế, việc khẳng định “0 request trong một phút” cần một phép đo có ngữ nghĩa rõ ràng, ví dụ counter request không tăng qua khoảng thời gian đủ mẫu. Nếu chỉ không tìm thấy log request, không thể tự kết luận có 0 request vì logger có thể bị tắt, lọc, sampling hoặc đến trễ.

## 4. Prometheus: 0, thiếu sample và chuỗi không tồn tại

Prometheus lưu các time series gắn nhãn và timestamp. Một instant vector có thể có series mang giá trị 0, hoặc **không có phần tử nào** khớp query. Hai kết quả này khác nhau.

### 4.1. Kiểm tra trạng thái scrape với `up`

```promql
up{job="checkout"}
```

Khi target `checkout` được cấu hình và đang được scrape, Prometheus thường ghi:

- `up = 1`: lần scrape tương ứng thành công.
- `up = 0`: lần scrape tương ứng thất bại.
- **Không có series `up{job="checkout"}`:** có thể chưa có target, target đã bị loại khỏi discovery, nhãn không khớp hoặc dữ liệu vượt giới hạn tra cứu/staleness. Không được diễn giải trạng thái này thành `up = 0`.

Lưu ý: `up = 1` chỉ chứng minh scrape thành công, **không chứng minh nghiệp vụ checkout hoạt động bình thường**. Nếu exporter trả được metric nhưng dịch vụ không xử lý request, `up` có thể vẫn bằng 1.

Nếu muốn tạo indicator bằng 1 khi một series đang tồn tại nhưng `up` bằng 0, có thể dùng phép so sánh bool:

```promql
up{job="checkout"} == bool 0
```

Với mỗi series `up` còn tồn tại, biểu thức cho kết quả `1` nếu `up = 0` và `0` nếu `up = 1`. **Nếu series `up` không tồn tại, kết quả vẫn không có series.** Cú pháp `bool` không tự biến sự vắng mặt thành 0 hay 1.

### 4.2. Tìm sự vắng mặt bằng `absent` và `absent_over_time`

PromQL có các hàm dành riêng cho việc kiểm tra không có series:

```promql
absent(up{job="checkout"})
```

Biểu thức này trả về vector có giá trị 1 khi không có series nào khớp selector tại thời điểm đánh giá; nếu có ít nhất một series khớp thì trả về vector rỗng. Với nhiều target cùng `job`, phép thử chỉ phát hiện **không có target nào**, không tự phát hiện từng target riêng lẻ bị mất.

Để kiểm tra một cửa sổ 10 phút:

```promql
absent_over_time(up{job="checkout"}[10m])
```

Hàm trả về giá trị 1 khi không có sample phù hợp trong toàn cửa sổ được xét; nếu có sample thì trả vector rỗng. Đây là câu hỏi **“có dữ liệu về target trong 10 phút vừa qua không?”**, khác với câu hỏi **“target có đang được scrape thành công tại thời điểm hiện tại không?”**. Với cửa sổ có sample `up = 0`, `absent_over_time` **không** báo thiếu, bởi sample vẫn hiện diện.

Khi dùng các biểu thức này để alert, cần biết danh sách target **đáng lẽ phải tồn tại** bằng một nguồn cấu hình/inventory đáng tin cậy. Nếu service hoàn toàn chưa được khai báo, `absent` có thể cho biết thiếu series nhưng không xác định được chính xác mục tiêu nào nên có.

### 4.3. `rate` trên counter và dữ liệu thiếu

Giả sử ứng dụng có counter `http_requests_total` với labels `service`, `environment`. Có thể xem tốc độ request như sau:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[5m]
  )
)
```

Nếu counter được lấy mẫu đủ và không tăng, `rate` có thể xấp xỉ 0. Nếu cửa sổ không có đủ sample hợp lệ để `rate` tính toán, kết quả có thể thiếu; không nên tự biến điều đó thành “dịch vụ có 0 request”. Hàm `rate` xử lý reset của counter, nhưng **không tái tạo được dữ liệu chưa từng thu thập**.

Khi dùng Grafana variables:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

Các variable `service` và `environment` phải tồn tại, có giá trị hợp lệ và được query theo đúng labels thực. `$__rate_interval` là biến khoảng truy vấn của Grafana dùng với Prometheus. Một bộ lọc không khớp sẽ tạo kết quả rỗng ngay cả khi hệ thống còn hoạt động.

### 4.4. Cẩn trọng với `or vector(0)`

Một cách hay gặp để tránh kết quả rỗng là:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[5m]
  )
) or vector(0)
```

Với truy vấn ví dụ này, `or vector(0)` có thể trả 0 khi vế trái không có kết quả. Điều đó **chỉ phù hợp khi bài toán đã quy định rõ “không có series” được phép hiểu là 0**, hoặc khi dựng một đồ thị minh họa với dữ liệu cố ý thưa.

Trong dashboard vận hành, áp dụng bừa có thể che mất exporter lỗi, target không tồn tại, nhãn sai hoặc sự cố ingest. Ngoài ra, `vector(0)` không giữ bộ nhãn của những series biến mất; nếu vế trái được nhóm theo `service` hoặc `instance` thì việc thêm một vector không nhãn **không tự tạo lại từng nhóm thiếu**.

**Quy tắc:** chỉ chuyển thiếu thành 0 khi có một *lý do nghiệp vụ và một nguồn kiểm chứng tính đầy đủ*. Ví dụ, sau khi xác minh bộ thu thập hoạt động, một phép đếm sự kiện theo cửa sổ có thể dùng 0 để biểu diễn không có sự kiện. Không dùng phép ép 0 để “sửa” mất telemetry.

### 4.5. Staleness và việc nối các mẫu cũ

Prometheus có cơ chế đánh dấu một số series là **stale** khi dữ liệu không còn được cập nhật; trong truy vấn instant, series có thể biến mất sau khi mất sample thay vì giữ vô hạn giá trị cũ. Chi tiết thời điểm đánh dấu stale và lookback phụ thuộc cách ingest và phiên bản/cấu hình. Vì vậy, một panel vẫn hiện đường từ trước **không bảo đảm có mẫu hiện tại**.

Khi tìm một khoảng trống, kiểm tra thêm:

- Mốc thời gian sample cuối cùng.
- Trạng thái scrape và danh sách target dự kiến.
- Khoảng scrape, step và time range đang được Grafana sử dụng.
- Lỗi kết nối hoặc thiếu metric cụ thể trong lúc `up` vẫn hiện diện.

## 5. Loki: không có log khác với log ghi giá trị 0

Loki lưu các dòng log theo thời gian; không có dòng log trong khoảng đã chọn **không đồng nghĩa** với việc không có request hoặc không có lỗi. Ứng dụng có thể không ghi log cho sự kiện đó, pipeline có thể lọc mẫu hoặc bị gián đoạn.

Ví dụ LogQL để tìm log lỗi của một ứng dụng nếu labels thực tế là `service_name` và `environment`:

```logql
{service_name="checkout", environment="lab"} |= "error"
```

Nếu Explore không trả bản ghi, có thể vì:

- Không phát sinh log chứa từ `error` trong thời gian truy vấn.
- Ứng dụng không ghi log hoặc log được lọc trước khi đến Loki.
- Selector không khớp labels; time range sai; dữ liệu đã hết retention.
- Loki, collector, quyền truy cập hoặc quá trình ingest có vấn đề.

Muốn vẽ số log phù hợp trong cửa sổ 5 phút, có thể dùng metric query:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "error" [5m]
  )
)
```

**Số log chứa chữ `error` không phải error rate của HTTP**, trừ khi có quy ước phát log rõ ràng. Khi không có stream phù hợp, query có thể trả kết quả rỗng thay vì một series 0 như người học mong đợi. Để xem xét ý nghĩa của 0, phải biết ứng dụng có ghi log đủ tất cả request/sự kiện và pipeline có đang hoạt động.

Với log JSON, phân biệt ba cấu trúc:

```json
{"service":"checkout","duration_ms":0}
{"service":"checkout","duration_ms":null}
{"service":"checkout","message":"request completed"}
```

Dòng thứ nhất có giá trị đo bằng 0, dòng thứ hai có trường nhưng không có giá trị, dòng thứ ba không có trường `duration_ms`. Khi parse với LogQL hoặc transformations, kiểm tra kiểu dữ liệu và lỗi parse. Đừng chuyển mọi dòng thiếu duration thành thời gian xử lý 0 ms: điều đó sẽ làm lệch phân bố latency.

## 6. Tempo: vắng trace không chứng minh request không tồn tại

Traces phản ánh một tập request hoặc hoạt động được instrument. Tùy cấu hình, hệ thống có thể chỉ giữ một phần traces qua sampling, hoặc spans đến trễ và không đầy đủ.

Khi có Trace ID, người trực có thể mở trực tiếp trace trong Tempo. Nếu không tìm được trace, cần phân biệt:

- Trace không được tạo vì ứng dụng/đường code chưa được instrument.
- Trace bị loại bởi sampling hoặc pipeline không gửi tới backend.
- Trace hết retention hoặc query chọn sai tenant/phạm vi.
- Trace ID sai, chưa propagate qua các dịch vụ hoặc được ghi log không đúng.
- Backend/query/plugin gặp lỗi truy cập.

Ví dụ truy vấn TraceQL tìm span của một dịch vụ (khi phiên bản Tempo hỗ trợ):

```traceql
{ resource.service.name = "checkout" }
```

Query rỗng chỉ nói rằng **không tìm thấy trace khớp tiêu chí trong tập dữ liệu có thể truy vấn**, không tự chứng minh checkout không có request. Các metric như request rate và error rate nên đến từ một nguồn đo phù hợp; **không lấy số trace lỗi chia số trace tìm được để suy thành error rate thực** khi chưa xác minh chính sách lấy mẫu và độ bao phủ.

Với correlation metrics–logs–traces, cần duy trì service, environment, trace ID và time range đúng. Một link không mở được trace có thể là lỗi ánh xạ nhãn hoặc thiếu dữ liệu, không phải bằng chứng cho thấy span không tồn tại trong ứng dụng.

## 7. Grafana panels: hiển thị 0 và khoảng trống trung thực

Grafana nhận dữ liệu từ plugin dưới dạng data frames; bản ghi có thể có trường null, một frame có thể rỗng, hoặc các series có timestamps không đồng đều. Sau đó panel và transformations sẽ quyết định **cách người xem nhìn thấy dữ liệu**.

### 7.1. Time series: giữ khoảng trống khi chưa biết

Trong Time series, các tùy chọn xử lý khoảng trống/`Connect null values` (tên UI và khả năng có thể khác theo phiên bản) quyết định cách đường vẽ đi qua điểm null:

| Cách hiển thị | Người xem nhìn thấy | Khi nào hợp lý |
| --- | --- | --- |
| Ngắt đường ở null | Khoảng hở thể hiện chỗ không có giá trị | Mặc định tốt cho metric sức khỏe và mất telemetry |
| Nối hai điểm qua null | Đường liên tục dù khoảng giữa không đo được | Dữ liệu thưa có kiểm soát, chỉ khi hiểu rõ ý nghĩa nội suy |
| Điền giá trị 0 | Đường rơi về 0 ở vị trí được điền | Phép đếm sự kiện và có bằng chứng thiếu thực sự mang nghĩa zero |
| Giữ giá trị trước | Đường phẳng kéo dài giá trị cũ | Một số trạng thái được thiết kế để giữ nguyên tới khi có sự kiện mới |

Đối với **CPU, latency, queue length, error rate và availability**, đừng mặc định kết nối hoặc điền 0 cho các khoảng trống. Đối với trạng thái được phát bằng sự kiện (event-driven), cách giữ giá trị cũ có thể hợp lý nếu nguồn bảo đảm thay đổi trạng thái luôn phát bản ghi mới; phải thể hiện rõ rằng đây là **giá trị suy diễn giữa các lần cập nhật**, không phải mẫu mới.

Đường biểu diễn nối liên tục không tự xác nhận có sample trong khoảng bị che. Khi cần chẩn đoán, hãy kiểm tra dữ liệu gốc trong **Inspect → Data** hoặc Explore và xem timestamps thực tế.

### 7.2. Stat, Gauge và hiển thị “No data”

Stat/Gauge thường giảm một chuỗi về một giá trị đại diện như `Last` hoặc `Last not null`. Với các series bị gián đoạn:

- **Last** có thể cho thấy trạng thái thiếu ở mẫu cuối nếu có null.
- **Last not null** có thể cho thấy số đo cũ dù hệ thống đã ngừng phát mẫu.
- **No data** biểu thị không có giá trị đầu vào phù hợp; đây không phải một chỉ số 0.

Không có một cấu hình reduce nào đúng cho mọi phép đo. Với dashboard trực vận hành, nếu sử dụng `Last not null`, cần đặt **độ mới của sample** bên cạnh hoặc dùng điều kiện freshness riêng, tránh biến giá trị quá khứ thành trạng thái hiện tại.

Một Stat hiển thị “0 errors” nên được đối chiếu với “requests > 0” và trạng thái ingest/target. Nếu cả tổng request và lỗi đều 0, phần trăm lỗi có thể **không xác định** (0/0), không nên hiển thị 0% mà không ghi rõ cơ sở tính.

### 7.3. Table: phân biệt hàng thiếu với ô null

Hãy tưởng tượng kết hợp hai truy vấn để lập bảng:

| Service | Request rate | Error rate |
| --- | ---: | ---: |
| checkout | 100 | 0 |
| catalog | 80 | — |
| payment | — | 5 |

Giả sử hai truy vấn được kết hợp theo trường `service`. Một **outer join** có thể giữ hàng catalog/payment và tạo ô null khi truy vấn bên kia không có hàng khớp. Một **inner join** có thể loại hoàn toàn các hàng thiếu đối ứng.

Vì vậy, trước khi biến null thành 0, cần trả lời:

- Có thật metric tương ứng được instrument cho service này không?
- Query dùng cùng nhãn và cửa sổ thời gian không?
- Phép join dựa trên khóa thật sự tương đương hay chỉ cùng tên hiển thị?
- Dữ liệu bị mất trước join hay do chiến lược join làm biến mất?

Transformations như `Join by field`, `Organize fields`, `Convert field type` hoặc các cách thay giá trị trống (tùy phiên bản) có thể thay đổi hình thức bảng. Chúng không bổ sung phép đo đã thiếu ở backend.

### 7.4. Đơn vị, phép tính và NaN

Một phép tính phân số `errors / requests` sẽ không xác định khi mẫu số bằng 0. Ví dụ:

| Request trong cửa sổ | Request lỗi | Tỷ lệ lỗi |
| ---: | ---: | --- |
| 100 | 0 | 0% |
| 100 | 5 | 5% |
| 0 | 0 | Không xác định vì không có request |
| Thiếu | Thiếu | Không có đủ dữ liệu |

Hai dòng cuối không được trình bày giống dòng đầu. Một số công cụ có thể biểu diễn phép chia không xác định bằng `NaN`, giá trị null, số vô cực hoặc kết quả trống; bạn cần kiểm tra kết quả thực từ backend và cách Grafana hiển thị.

Khi thiết kế SLI/alert, định nghĩa rõ cách xử lý cửa sổ **không có traffic** và **mất telemetry**. Chính sách này tùy SLO, không nên tự suy đoán rằng không có request tương đương 100% thành công.

## 8. Dữ liệu thiếu do thời gian và phép tổng hợp

Thời gian là một chiều dữ liệu quan trọng, không chỉ là bộ lọc giao diện.

### 8.1. Khoảng scrape, step và độ rộng cửa sổ

Nếu Prometheus scrape mỗi 30 giây nhưng panel hiển thị mỗi 5 giây, bạn không có một phép đo mới cho mọi điểm hiển thị. Backend có thể đánh giá query theo bước thời gian và dùng các mẫu gần nhất theo quy tắc lookback; thay đổi step cũng có thể làm đường biểu diễn khác nhau.

Với `rate(counter[5m])`, kết quả phụ thuộc các sample trong cửa sổ 5 phút. Cửa sổ quá ngắn so với nhịp thu thập có thể gây thiếu dữ liệu hoặc biến động khó diễn giải. Ngược lại, cửa sổ quá dài có thể làm mờ đỉnh sự cố.

### 8.2. Không đồng bộ nguồn

Metrics từ Prometheus, logs từ Loki và traces từ Tempo có thể đến backend theo các độ trễ khác nhau. Khi nhận được một đỉnh HTTP 5xx lúc 10:15 nhưng không thấy log lỗi, cần kiểm tra:

- Đồng hồ hệ thống và timestamp ứng dụng có đồng bộ không?
- Log hoặc trace có bị buffer/chờ ingest không?
- Có time shift/time override ở panel hay link sang Explore không?
- Có chính sách sampling/lọc log khác metric không?

Một kết quả trống ở nguồn thứ hai chỉ là **thiếu bằng chứng trong phạm vi hiện tại**, không tự bác bỏ bất thường ở nguồn thứ nhất.

### 8.3. Aggregate có thể che khoảng thiếu

Khi `sum()` các instance, một instance biến mất có thể làm tổng giảm dù tổng khối lượng công việc thực không giảm. Với latency histogram, nếu một số pod không còn phát bucket, percentile tính được chỉ đại diện cho những pod còn trong dữ liệu.

Do đó, panel tổng nên đi kèm khả năng drilldown theo instance/region và một chỉ báo **độ bao phủ telemetry** như số target còn scrape được so với danh sách kỳ vọng. Không tạo cảm giác chắc chắn bằng cách thêm phép tổng hợp lên dữ liệu chưa được xác minh đầy đủ.

## 9. Cảnh báo Grafana: “No Data” khác điều kiện bình thường

Trong Grafana-managed alerting, trạng thái **No Data** và **Error** liên quan đến việc đánh giá rule, khác với trạng thái **Normal** khi query có dữ liệu và điều kiện cảnh báo không thỏa. Cách đặt chính sách đối với No Data/Error phụ thuộc phiên bản và cấu hình rule; trong thực hành cần đọc cấu hình đang áp dụng.

| Tình huống | Phản ứng đúng cần cân nhắc |
| --- | --- |
| Query có số 0 hợp lệ | Đánh giá điều kiện theo giá trị 0 |
| Query không trả series | Kiểm tra No Data policy và nguyên nhân thiếu |
| Query lỗi kết nối/timeout | Xử lý theo Error policy; xem backend và kết nối |
| Một target còn dữ liệu, target khác mất | Cần đánh giá riêng theo nhãn/target và danh sách mục tiêu kỳ vọng |
| Phép tính 0/0 hoặc `NaN` | Kiểm tra kiểu dữ liệu, mẫu số và hành vi evaluation |

Ví dụ, rule “HTTP error rate vượt 5%” có thể không kích hoạt nếu query trả trống do exporter bị lỗi. Vì thế, bên cạnh cảnh báo về **chất lượng dịch vụ**, hệ thống nên có cách theo dõi **chất lượng thu thập telemetry**. Một số cách gồm cảnh báo về `up == 0` cho target đang được scrape và giám sát target kỳ vọng bị biến mất, dựa vào inventory hoặc quy tắc phát hiện nguồn đáng tin cậy.

Không cố ép `No Data` thành “Normal” cho mọi rule chỉ để giảm số cảnh báo: điều đó có thể che lỗi quan sát. Ngược lại, không phải mọi khoảng trống đều đáng gọi người trực; chính sách cần phù hợp với ý nghĩa dữ liệu và mức độ quan trọng của phép đo.

## 10. Cách quyết định có điền null bằng 0 hay không

Dùng chuỗi câu hỏi sau trước khi áp dụng transformations hoặc sửa query:

```mermaid
flowchart TD
    A["Panel có giá trị trống"] --> B{"Có bản ghi / sample gốc?"}
    B -->|Có| C{"Trường có giá trị null?"}
    C -->|Có| D["Tìm quy ước schema, lý do null"]
    C -->|Không| E["Kiểm tra parser, kiểu dữ liệu, join/reduce"]
    B -->|Không| F{"Nguồn thu thập và query có hoạt động?"}
    F -->|Chưa xác minh| G["Giữ unknown / No data; kiểm tra pipeline"]
    F -->|Có| H{"Nghiệp vụ quy định không có sự kiện nghĩa là 0?"}
    H -->|Có, đã xác nhận| I["Có thể điền 0, ghi rõ quy tắc"]
    H -->|Không / chưa rõ| J["Giữ khoảng trống; bổ sung tín hiệu kiểm chứng"]
    D --> K["Chỉ điền 0 nếu schema và nghiệp vụ cho phép"]
    E --> J
```

**Ví dụ hợp lý để điền 0:** tính số sự kiện đã được xác minh từ một nguồn phát sự kiện đầy đủ, theo từng phút; không có sự kiện trong một bucket được quy ước là đếm 0, và pipeline vẫn hoạt động.

**Ví dụ không hợp lý:** p95 latency null khi Prometheus mất bucket histogram, rồi biến thành 0 ms. Một p95 bằng 0 ms sẽ khiến người trực tưởng latency giảm mạnh trong lúc thực tế không có phép đo để tính.

Nếu chọn cách fill:

1. Ghi rõ điều kiện áp dụng và câu hỏi nghiệp vụ.
2. Giữ một dấu hiệu độ bao phủ dữ liệu hoặc trạng thái collector bên cạnh.
3. Kiểm tra ảnh hưởng lên trung bình, percentile, tổng và alerts.
4. Thử ít nhất hai trường hợp: không có sự kiện thật và mất telemetry.

## 11. Kịch bản điều tra mẫu: tưởng error rate trở về 0

Giả sử dashboard của `checkout` ở môi trường lab theo dõi tổng request và request lỗi theo từng phút. Bảng dưới là dữ liệu **minh họa**, đã được tổng hợp theo phút bằng phép đo phù hợp:

| Phút | Tổng request | Request lỗi | `up` target | Cách diễn giải |
| --- | ---: | ---: | ---: | --- |
| 10:00 | 120 | 0 | 1 | 0% lỗi với lưu lượng hiện diện |
| 10:01 | 100 | 5 | 1 | 5% lỗi |
| 10:02 | — | — | 0 | Scrape thất bại; chưa biết tỷ lệ lỗi |
| 10:03 | 0 | 0 | 1 | Không có traffic được ghi nhận; 0/0 không phải 0% |
| 10:04 | 80 | 4 | 1 | 5% lỗi |
| 10:05 | — | — | — | Không có series `up` phù hợp; cần kiểm tra target và query |

Nếu panel error rate dùng transformation “replace null with zero”, biểu đồ có thể vẽ 0% tại 10:02, 10:03 và 10:05. Người trực sẽ tưởng lỗi đã được xử lý, trong khi bằng chứng cho ba phút đó rất khác nhau:

- **10:02:** có bằng chứng scrape thất bại; phải kiểm tra exporter, mạng hoặc collector. Không được xem thiếu request là không có lỗi.
- **10:03:** hệ thống có phép đo cho thấy không có request trong phút này. Tỷ lệ `0/0` không xác định; cần hiển thị “không có traffic” và theo dõi tổng request, thay vì tự khẳng định 0% lỗi.
- **10:05:** không có series `up` trong kết quả. Có thể target đã bị loại, nhãn bị đổi, bộ lọc sai hoặc time range không có mẫu phù hợp; cần xác nhận trước khi kết luận.

**Thiết kế sửa:** giữ khoảng trống ở panel tỷ lệ lỗi khi không tính được; hiển thị panel traffic và trạng thái scrape ngay cạnh. Nếu muốn một ô “không có request” cho 10:03, hãy hiển thị riêng tình trạng traffic bằng 0. Khi điều tra, mở Explore để đối chiếu timestamps, nhãn, khoảng truy vấn và trạng thái ingest.

Lưu ý bảng tổng hợp theo phút này **không** phải một bảng giá trị counter thô: counter request thường tích lũy qua thời gian và cần xử lý như `rate`/`increase`. Nếu lấy counter thô rồi ghi 0 cho mọi phút không có request, ví dụ sẽ sai ngữ nghĩa metric.

## 12. Bài thực hành: dựng dashboard phân biệt 0 với thiếu dữ liệu

### Chuẩn bị

Sử dụng Grafana có Prometheus lab hoặc data source tương thích. Nếu chưa có hệ thống thật, có thể dùng bộ dữ liệu ví dụ do người hướng dẫn chuẩn bị và ghi rõ đây là dữ liệu mô phỏng. Không cần làm hỏng hoặc cố tình cắt kết nối hệ thống production để tạo tình huống mất dữ liệu.

### Yêu cầu

1. **Tạo panel traffic:** truy vấn rate của counter request trong môi trường lab; đặt đơn vị request/giây và tên metric/labels đúng với hệ thống có sẵn.
2. **Tạo panel scrape:** truy vấn `up{job="checkout"}` nếu có target; kiểm tra 0, 1 và trường hợp thiếu series.
3. **Tạo panel về dữ liệu thiếu:** thử query `absent_over_time(up{job="checkout"}[10m])` và so sánh với `up == bool 0`. Ghi giải thích tại sao hai kết quả không tương đương.
4. **Xem dữ liệu gốc:** dùng Explore hoặc Inspect Data để đối chiếu điểm có 0 với điểm null/không có sample.
5. **Thử chế độ hiển thị:** so sánh Time series ngắt ở null với cách nối hoặc điền 0 (nếu phiên bản hỗ trợ), ghi lại nguy cơ diễn giải sai.
6. **Xem trường hợp tính tỷ lệ:** dùng bảng ví dụ ở mục 11 để giải thích 0%, 5%, 0/0 và thiếu giá trị.
7. **Kiểm tra một nguồn phụ:** với Loki hoặc Tempo nếu có, chọn khoảng không trả dữ liệu và liệt kê ít nhất hai lời giải thích khác nhau ngoài “không có lỗi”.
8. **Đưa ra quyết định:** với mỗi panel, ghi rõ có cho phép fill zero, connect null hay last-not-null không, kèm lý do và điều kiện cần giám sát.

### Mẫu bảng báo cáo

| Panel / Query | Có giá trị 0 hợp lệ? | Khi không có dữ liệu biểu diễn thế nào? | Có nên điền 0? | Bằng chứng |
| --- | --- | --- | --- | --- |
| Traffic | Có, nếu counter được lấy mẫu đủ | Khoảng hở / No data | Chỉ khi xác minh ý nghĩa | Time range, scrape, metric |
| Error rate | Có nếu mẫu số dương, tử số 0 | Không xác định / No data | Không tự động | Request/error counts |
| `up` | 0 nghĩa scrape thất bại | Không có series | Không | Target và query |
| Log errors | 0 có thể là không có log khớp | Rỗng/No data tùy query | Chỉ khi pipeline đầy đủ | Log ingest và selector |
| Trace search | Không có “0 traces” theo nghĩa tỷ lệ lỗi | Không tìm thấy trace | Không | Sampling, Trace ID, retention |

**Tiêu chí hoàn thành:** người khác nhìn dashboard và phân biệt được **không phát sinh sự kiện**, **giá trị được đo bằng 0**, **mất dữ liệu thu thập** và **tỷ lệ không tính được**. Với bất kỳ phép fill/transform nào, phải có lý do được ghi rõ và một tình huống kiểm thử cho thấy nó không che mất lỗi thu thập.

## 13. Câu hỏi tự kiểm tra

**1. `up{job="checkout"}` trả 0. Có thể kết luận không có request không?**  
Không. Giá trị 0 của `up` nghĩa là lần scrape thất bại; ứng dụng có thể vẫn nhận request nhưng Prometheus không quan sát được.

**2. `up{job="checkout"}` không trả series. Trường hợp này có giống `up = 0` không?**  
Không. Query có thể không khớp target, nhãn khác, target không còn được cấu hình hoặc dữ liệu không còn trong phạm vi truy vấn. Cần kiểm tra danh sách mục tiêu kỳ vọng.

**3. Vì sao `absent_over_time(...[10m])` có thể không báo thiếu dù `up` liên tục bằng 0?**  
Vì các sample `up = 0` vẫn tồn tại trong khoảng thời gian đó. Hàm kiểm tra sự vắng mặt của sample, không phải chất lượng scrape.

**4. Khi tổng request bằng 0 và request lỗi bằng 0, tỷ lệ lỗi là bao nhiêu?**  
Không xác định theo công thức 0/0. Cần một chính sách SLI cho cửa sổ không traffic; không tự thay bằng 0% hoặc 100%.

**5. Vì sao một khoảng không có log lỗi chưa đủ để kết luận hệ thống khỏe?**  
Do ứng dụng có thể không ghi log, log bị lọc/đến trễ hoặc query sai nhãn/thời gian. Cần đối chiếu metrics và tình trạng ingest.

**6. Khi nào việc nối đường qua null là hợp lý?**  
Khi đã hiểu cách dữ liệu được tạo, giá trị giữa các mẫu có thể được suy diễn phù hợp và dashboard thể hiện rõ giới hạn. Không dùng tùy tiện cho các phép đo sức khỏe hay sự cố thu thập.

## Ghi nhớ

**Số 0 là một giá trị; null là một giá trị thiếu; không có sample/series là sự vắng mặt của dữ liệu; No Data là trạng thái kết quả truy vấn hoặc đánh giá.** Chúng có thể có cùng hình dạng trên một panel, nhưng dẫn đến những quyết định vận hành rất khác nhau. Với Grafana, luôn truy từ panel về truy vấn và nguồn Prometheus/Loki/Tempo, kiểm tra nhãn, thời gian, độ bao phủ và phép biến đổi trước khi điền 0, nối khoảng trống hoặc đưa dữ liệu vào alert. Một dashboard tốt giúp người trực nhận ra **khi nào hệ thống có giá trị bằng 0** và **khi nào hệ thống chưa được quan sát đủ để kết luận**.
