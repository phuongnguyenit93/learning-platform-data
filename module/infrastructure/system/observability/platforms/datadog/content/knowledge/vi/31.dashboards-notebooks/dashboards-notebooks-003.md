# Kết hợp metrics, logs, traces và SLO trong cùng ngữ cảnh

Một biểu đồ lỗi tăng chỉ ra có điều bất thường. Logs giúp đọc sự kiện chi tiết; traces cho biết đường thực thi và dependency; SLO giúp đặt sự cố vào mục tiêu dịch vụ. Giá trị của dashboard đến từ việc các tín hiệu cùng nói về đúng hệ thống, phạm vi và thời gian.

Đặt bốn widgets cạnh nhau chưa tự tạo sự liên kết đó. Một widget có thể đang xem production, widget khác gồm cả staging; error count có thể là số log lines trong khi traffic là số requests; SLO có thể giữ cửa sổ 30 ngày còn biểu đồ đang zoom 15 phút.

Bài này xây dựng cách thiết kế dashboard điều tra một luồng checkout lab, có đường đi từ tổng quan tới log/trace cụ thể và ghi lại bằng chứng trong Notebook.

## 1. Định nghĩa ngữ cảnh cần giữ xuyên suốt

Ngữ cảnh gồm nhiều thành phần:

```text
Ứng dụng/dịch vụ và owner
Environment và phạm vi hành trình/endpoint
Khoảng thời gian, timezone và cách đồng bộ widgets
Version/region/host hoặc nhóm đang điều tra
Định nghĩa traffic, lỗi, latency và SLO
Nguồn dữ liệu, sampling, indexing và retention
Đường drill-down từ số liệu tới sự kiện/request
```

Ví dụ contract dashboard lab:

| Thành phần | Quy ước minh họa |
|---|---|
| Service | `checkout-api` |
| Environment mặc định | `lab` |
| Hành trình | `journey:checkout` |
| Câu hỏi chính | Luồng có lỗi hoặc chậm, phạm vi nào và tác động tới SLO ra sao? |
| Cửa sổ điều tra ban đầu | Một giờ gần nhất, sau đó chọn khoảng cố định khi phân tích |
| SLO | Availability theo eligible requests, cửa sổ dài hạn được ghi rõ |
| Owner | Nhóm chịu trách nhiệm checkout |

`journey` là tag tùy biến của ví dụ, cần được triển khai thật trên các nguồn liên quan. Không giả định Datadog tự gán nó từ tên dashboard.

### Vai trò từng tín hiệu

| Tín hiệu | Câu hỏi phù hợp | Giới hạn |
|---|---|---|
| Metrics | Bao nhiêu, nhanh/chậm tới mức nào, nhóm nào khác thường? | Tổng hợp không chứa toàn bộ câu chuyện của từng request |
| Logs | Sự kiện/lỗi cụ thể đã được ứng dụng ghi là gì? | Một request có thể tạo nhiều logs hoặc không được giữ log |
| Traces | Request đi qua thành phần nào và thời gian/lỗi nằm ở đâu? | Khả năng tìm ví dụ phụ thuộc instrumentation và retention |
| SLO | Dịch vụ đạt mục tiêu đã thống nhất ở cửa sổ nào? | Kết quả phụ thuộc định nghĩa good/total hoặc monitor được chọn |

Dashboard cần giúp đi qua các câu hỏi này theo trình tự, không chỉ trình bày mọi nguồn hiện có. Datadog widgets hỗ trợ nhiều data sources và cách hiển thị theo mục đích. [Dashboard widgets](https://docs.datadoghq.com/dashboards/widgets/).

## 2. Chuẩn hóa tags và đối chiếu schema trước

`env`, `service`, `version` theo Unified Service Tagging là nền tảng để nối metrics, logs và traces trong cùng phạm vi. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Một bảng ánh xạ cần có:

| Khái niệm | Metrics | Logs | Traces | SLO |
|---|---|---|---|---|
| Environment | Tag `env` | Reserved field/tag theo pipeline | Service/span tags | Scope trong SLI hoặc monitor nguồn |
| Service | Tag `service` | `service` đúng tên ứng dụng | Service được instrument | Đúng dịch vụ trong định nghĩa |
| Version | Tag nếu metric có dimension này | Release đã ghi/remap | Version của service/span | Chỉ lọc được khi dữ liệu/loại SLO hỗ trợ |
| Journey/endpoint | Tag hữu hạn của metric | Attribute/tag phù hợp | Resource hoặc custom attribute tương ứng | Tập requests/nhóm monitor đúng contract |
| Host/region | Tags thực có | Fields/tags được parse | Attributes có trong nguồn | Không suy rằng metadata SLO bằng telemetry scope |

Không phải mọi tag của raw spans đều có trên APM trace metrics. Không phải mọi log attribute đều dùng cùng cú pháp như metric tag. Khi schema khác nhau, cấu hình mapping/filter phù hợp và ghi rõ thay vì tạo một biến dùng cho tất cả nhưng chỉ hoạt động ở một số widgets.

### Cùng chữ nhưng khác nghĩa vẫn là sai ngữ cảnh

`service=checkout` ở logs và `service=checkout-api` ở metrics có thể là naming drift. `env=prod` và `env=production` cũng có thể chia dữ liệu thành hai nhóm. Nếu đó là tên của hai hệ thống khác nhau thì không được gom chúng chỉ để widget có dữ liệu.

Chọn một request lab và đối chiếu identity ở metrics phù hợp, log đã parse và trace. Nếu cần đổi pipeline hoặc instrumentation, đó là công việc nguồn dữ liệu cần giải quyết; dashboard query không nên che việc thiếu chuẩn hóa bằng một bộ filter khó hiểu.

### Gắn request-level correlation khi cần

Trace/span IDs do logging integration hoặc log injection ghi giúp đi từ log tới request trace. Cần bảo đảm fields được truyền, parse và nhận diện đúng theo SDK/pipeline, không chỉ xuất hiện như một chuỗi trong message. [Correlate logs and traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

Không dùng business user ID làm metric tag hoặc gán nó thay trace ID để tạo liên kết giả. Request IDs hỗ trợ tra cứu nhưng không tự tạo parent-child relationships của spans.

## 3. Bố trí dashboard theo câu hỏi điều tra

Một bố cục đề xuất:

```text
Header: owner, phạm vi, biến lọc và ghi chú định nghĩa

Hàng 1: SLO/cửa sổ dài hạn | Tổng traffic | Error ratio | Latency
Hàng 2: Traffic và lỗi theo thời gian | Latency theo nhóm phù hợp
Hàng 3: Logs liên quan | Traces lỗi/chậm và dependency
Hàng 4: Deploy/events, runbook và liên kết Notebook
```

Đây là cấu trúc học tập, không phải dashboard Datadog tạo sẵn. Chọn widgets tương ứng với dữ liệu thực:

| Mục | Widget/data source gợi ý |
|---|---|
| Traffic, errors, latency | Timeseries/Query Value dùng metrics đúng loại |
| Error messages | List hoặc bảng logs trong phạm vi chọn |
| Traces chậm/lỗi | Widget APM phù hợp và đường tới Trace Explorer |
| SLO | SLO widget hoặc SLO List tùy mục đích |
| Context và định nghĩa | Notes & Links |
| Deploy và thay đổi | Events/overlay hoặc link điều tra tương ứng |

Timeseries hỗ trợ metrics, log events và indexed spans; mỗi nguồn vẫn có query semantics và tập dữ liệu riêng. [Timeseries widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

Giữ traffic và error ratio cạnh nhau để người xem biết lỗi tăng vì volume tăng hay tỷ lệ xấu hơn. Giữ nhãn units và aggregation rõ; không để một biểu đồ latency không nói là average hay p95.

Nếu nhiều tín hiệu có units rất khác, có thể dùng widgets đồng bộ thời gian thay vì chồng tất cả lên một trục khiến hình trông tương quan. Các đường tăng cùng lúc là đầu mối, chưa tự chứng minh nguyên nhân.

## 4. Template variables phải thực sự lọc đúng widgets

Tạo biến theo tags/facets cần dùng, chẳng hạn:

| Tên biến | Tag/attribute | Giá trị mặc định lab |
|---|---|---|
| `env` | `env` | `lab` |
| `service` | `service` | `checkout-api` |
| `version` nếu cần | `version` | `*` |
| `region` nếu có trên nguồn cần dùng | `region` | `*` |

Không thêm biến chỉ để header trông đủ. Mỗi biến cần được kiểm tra trên các widgets mà nó được kỳ vọng điều khiển.

Datadog phân biệt biến đầy đủ với phần value. Với biến `env` gắn tag `env` và chọn `lab`, `$env` đại diện `env:lab`, còn `$env.value` là `lab`. Chọn cú pháp theo nơi dùng, tránh tạo thành `env:env:lab`. [Template variable syntax](https://docs.datadoghq.com/dashboards/template_variables/).

Trong query editor, dùng variable được đề xuất ở đúng filter/group field. Nếu cùng một biến không phù hợp schema của một nguồn, dùng mapping có chủ đích hoặc ghi rõ widget đó giữ phạm vi riêng.

### Kiểm tra bằng một lựa chọn có kết quả khác

Đổi `env` từ lab sang một môi trường khác đã có dữ liệu, rồi mở query của từng widget. Xác nhận biến thực sự nằm trong filter và dữ liệu thay đổi đúng phạm vi. Đừng chỉ thấy dropdown đổi màu là coi toàn dashboard đã đồng bộ.

Một widget không có dữ liệu sau filter có thể do nguồn thiếu tag, chưa ingest/index, retention, quyền hoặc phạm vi không có traffic. Không tự đổi kết quả trống thành 0 hay mở `*` toàn nguồn để che lỗi context.

## 5. Thiết kế metrics và mẫu số cho cùng một tập requests

Các metric names dưới đây là custom metrics của lab, không phải metric mặc định Datadog:

| Metric lab | Contract |
|---|---|
| `lab.checkout.requests` | Đếm eligible HTTP checkout responses |
| `lab.checkout.bad` | Đếm responses 5xx trong đúng tập eligible |
| `lab.checkout.good` | Đếm responses không phải 5xx trong cùng tập |
| `lab.checkout.duration` | Distribution duration của tập đã định nghĩa, unit milliseconds |

Mỗi eligible response thuộc good hoặc bad đúng một lần. SLO minh họa ở đây đo HTTP availability theo contract này, chưa phải tỷ lệ giao dịch nghiệp vụ thành công. Ví dụ 4xx có thể là good đối với contract HTTP này nhưng vẫn là checkout không hoàn tất ở góc nhìn sản phẩm.

Cần ghi giới hạn nguồn: responses counters chưa tự bao phủ mọi failure trước khi có response. Nếu mục tiêu cần đo cả những trường hợp đó, chọn nguồn/định nghĩa phù hợp thay vì giả định bộ counters đã đại diện đầy đủ.

### Ví dụ query khi chưa dùng biến

```text
Total:
sum:lab.checkout.requests{env:lab,service:checkout-api,journey:checkout}.as_count()

Bad:
sum:lab.checkout.bad{env:lab,service:checkout-api,journey:checkout}.as_count()

Good:
sum:lab.checkout.good{env:lab,service:checkout-api,journey:checkout}.as_count()
```

Các queries giả định metric type và tags phù hợp đã được gửi. Khi dùng biến `env` và `service` theo cấu hình ở trên, scope của ví dụ trở thành:

```text
sum:lab.checkout.requests{$env,$service,journey:checkout}.as_count()
```

Đọc expanded query để xác nhận filter thực, nhất là khi chọn nhiều values hoặc `*`. Không tự ghép prefix thêm lần nữa vào một variable đã chứa key:value.

### Error ratio và total phải cùng cách tổng hợp

Đặt query `a` là bad count, `b` là total count. Formula theo cùng buckets có thể là:

```text
100 * a / b
```

Với Query Value cho toàn cửa sổ, cần tỷ lệ của tổng bad trên tổng total trong cửa sổ, không phải trung bình đơn giản của các tỷ lệ từng host hoặc từng phút. Một host ít traffic không nên có trọng số ngang host phục vụ hầu hết requests nếu câu hỏi là tỷ lệ lỗi của toàn luồng.

Khi total bằng 0 hoặc thiếu dữ liệu, ghi đúng trạng thái/giới hạn. Không tự ép missing thành 0% lỗi để widget luôn xanh; “chưa có phép đo” khác với “đã đo và không có lỗi”.

### Latency phải có ý nghĩa nhất quán

Nếu `lab.checkout.duration` là distribution đã bật percentile aggregations phù hợp, p95 có thể được query theo scope tương ứng:

```text
p95:lab.checkout.duration{$env,$service,journey:checkout}
```

Đặt title và unit rõ, chẳng hạn “Checkout HTTP duration p95 (ms)”. Không đổi unit hiển thị sang seconds trong khi người đọc vẫn tưởng giá trị gốc là ms; cũng không lấy trung bình các p95 của hosts để gọi là p95 toàn service.

Nếu metric nguồn là average hoặc không có percentile aggregation, phải chọn cách đo khác phù hợp. Thêm tiền tố p95 vào một metric bất kỳ không tạo ra phân phối mà dữ liệu chưa thu.

## 6. Logs và traces cung cấp ví dụ, không tự là bộ đếm tương đương

Tạo một logs widget theo phạm vi dịch vụ/hành trình và một APM widget để xem requests lỗi/chậm. Dùng query editor của nguồn tương ứng; xác nhận fields đã được parse/index và giữ filters theo context đã chọn.

Một search scope lab khi expand có thể là:

```text
env:lab service:checkout-api journey:checkout
```

Logs lỗi có thể thêm `status:error` nếu pipeline map log level đúng. Với APM, chọn điều kiện lỗi/latency theo fields mà nguồn thực tế hỗ trợ, thay vì chép một log query có custom attributes sang và mặc định sẽ có cùng kết quả.

### Error logs không bằng failed requests

Một request có thể ghi log khi retry, log lỗi dependency và log lỗi handler, tạo ba dòng error cho một thất bại. Có request không log hoặc log đã bị loại khỏi index.

Vì vậy, không lấy số error log lines chia metric request count rồi gọi là request error rate, trừ khi đã có contract về ánh xạ và nguồn dữ liệu chứng minh cách tính đó đúng.

Traces cũng có nhiều spans cho một request. Một span dependency lỗi có thể được retry thành công; root request vẫn trả thành công. Đếm tất cả error spans sẽ trả lời câu hỏi khác với đếm requests thất bại.

### Hiểu trace metrics và indexed spans

Datadog APM trace metrics và tập spans được giữ để tìm kiếm có coverage khác nhau. Native trace metrics thường được tính từ traffic được instrument ở lớp metrics tương ứng; sampling phía SDK/OTel hoặc đường thu cụ thể có thể làm coverage khác. [Trace metrics and sampling](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

Một APM widget query indexed spans chịu retention/sampling của nguồn. Span-based custom metrics lại dựa trên dữ liệu ingested theo cấu hình của nó. Chọn nguồn phù hợp cho throughput/error ratio rồi dùng retained traces để đi sâu vào những ví dụ liên quan. [Metrics from ingested spans](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/).

Không thấy trace của một log có correlation không tự chứng minh ứng dụng tạo sai ID. Có thể trace không còn retained hoặc không thuộc tập có thể xem theo quyền/time range. Ghi rõ giới hạn trước khi sửa instrumentation.

### Không biến đặt cạnh nhau thành một join ngầm

Metrics, log aggregates và trace examples có thể cùng context nhưng chưa có quan hệ một-một. Nếu dùng tính năng joins của graph editor, cần xác định matching keys, độ duy nhất và cardinality của kết quả. Một join một-nhiều có thể nhân số dòng/giá trị và làm aggregate sai.

Dùng data preview để xem cấu trúc và matching fields trước khi dựa vào kết quả join. Không cần join mọi nguồn thành một bảng nếu mục tiêu đã được phục vụ bằng các widgets đồng bộ và context links. [Widget data preview and joins](https://docs.datadoghq.com/dashboards/widgets/configuration/#data-preview).

## 7. Đồng bộ thời gian và hiển thị phần ngoại lệ

Các widgets phục vụ cùng một câu hỏi cần dùng cùng khoảng thời gian hoặc có ghi chú rõ vì sao khác. Global Time đồng bộ những widgets được cấu hình dùng nó; một widget giữ local time vẫn có thể xem phạm vi khác. [Dashboard time configuration](https://docs.datadoghq.com/dashboards/widgets/configuration/#global-time-selector).

Khi điều tra incident, chuyển từ “Past 1 hour” sang khoảng cố định và ghi timezone. Nếu gửi link “Past 1 hour” cho người khác mở sau hai giờ, họ đang xem dữ liệu khác dù filters giống nhau.

Ví dụ khoảng lab:

```text
Bắt đầu: 2026-11-29 09:40 +07:00
Kết thúc: 2026-11-29 10:10 +07:00
Scope: env:lab, service:checkout-api, journey:checkout
```

Đây là mốc minh họa. Với dữ liệu thật, dùng thời gian của tình huống cần phân tích và đối chiếu UTC/local khi đọc logs hoặc events.

### Cùng cửa sổ vẫn có khác biệt về độ trễ và aggregation

Metrics có rollup, logs/traces có ingest/index latency, và bucket cuối có thể chưa hoàn tất. Một vài chênh lệch ở phần mới nhất chưa đủ để kết luận source nào sai.

Kiểm tra timestamps sự kiện so với lúc ingest, clock synchronization và đơn vị. Nhãn widget nên cho biết total/rate/percentile; hai đồ thị cùng trục thời gian nhưng aggregation khác vẫn có thể trả lời hai câu hỏi khác nhau.

### SLO giữ cửa sổ mục tiêu riêng khi cần

SLO 30 ngày và error ratio 15 phút là hai góc nhìn bổ sung. Không bắt buộc chúng có cùng cửa sổ mới gọi là cùng ngữ cảnh. Điều bắt buộc là người đọc biết phạm vi dịch vụ, loại SLI và cửa sổ nào đang được dùng.

Sự cố ngắn có thể làm error ratio tăng mạnh trong khi SLO dài hạn vẫn gần target. Ngược lại, service vừa hồi phục không có nghĩa error budget dài hạn đã được khôi phục ngay.

## 8. Đặt SLO đúng định nghĩa và đúng scope

Với contract metric-based lab:

```text
Good events = tổng lab.checkout.good trong scope/cửa sổ SLO
Total events = tổng lab.checkout.requests trong cùng scope/cửa sổ
SLI availability = Good events / Total events
Target minh họa = 99,9% trong 30 ngày
```

Metric-based SLO dùng tỷ lệ good/total events. Nguồn và filters của numerator/denominator cần tương thích với định nghĩa dịch vụ, không lấy numerator từ logs còn denominator từ requests metrics chỉ vì chúng cùng hiển thị được trên dashboard. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

Tại một snapshot giả định có 100.000 eligible responses và 40 bad responses, SLI là 99,96%. So với target 99,9%, bad events đã dùng 40% budget tương ứng với denominator tại snapshot đó. Đây không phải quota cố định “luôn còn 60 requests lỗi”, vì cửa sổ rolling và traffic tiếp theo sẽ thay đổi dữ liệu.

### Phân biệt ba cách lọc liên quan SLO

| Thao tác | Điều cần hiểu |
|---|---|
| Lọc SLO List theo tags | Chọn các đối tượng SLO có metadata phù hợp |
| Filter telemetry của SLO widget khi loại hỗ trợ | Tính phạm vi hiển thị từ SLI data tương ứng |
| Đổi định nghĩa SLO gốc | Thay contract/queries/monitors mà SLO thật sử dụng |

SLO List chọn các SLO bằng tags, không tự viết lại numerator/denominator của chúng. [SLO List widget](https://docs.datadoghq.com/dashboards/widgets/slo_list/).

SLO widget hiện hỗ trợ tag/template filters cho metric-based và Time Slice SLOs. Cần xem loại SLO và nguồn tags thực có; đừng áp cách lọc metric query cho monitor-based SLO một cách máy móc. [SLO widget filtering](https://docs.datadoghq.com/dashboards/widgets/slo/).

Additional filters của một metric-based SLO widget dùng để scope visualization, không thay định nghĩa SLO gốc. Nếu dashboard zoom theo version/region, ghi rõ đang xem lát cắt, nhất là khi original SLO vẫn đo toàn service. [Scope metric-based SLO queries](https://docs.datadoghq.com/dashboards/guide/slo_graph_query/).

Với monitor-based SLO, kiểm tra đúng monitors/groups nguồn và cách trạng thái của chúng được diễn giải. Chọn một tag trên dashboard chưa đủ chứng minh query/evaluation của monitor hoặc SLO đã đổi theo tag đó.

## 9. Tạo đường drill-down giữ filters và thời gian

Một dashboard hữu ích không dừng ở việc báo có spike. Người xem cần mở logs/traces đúng scope mà không nhập lại mọi tag và vô tình quay về “Past 15 minutes”.

Context links mặc định có thể mang theo filters, template variables, nhóm series được click và time context khi nguồn/widget hỗ trợ. Với timeseries, default link có thể tập trung vào bucket của điểm dữ liệu được chọn; với widgets khác, phạm vi có thể là toàn cửa sổ widget. [Context links](https://docs.datadoghq.com/dashboards/guide/context-links/).

Trước tiên dùng links mặc định tới Logs/APM nếu chúng đáp ứng nhu cầu. Nếu cần custom link, lấy URL đích từ giao diện cùng site/account rồi thay các phần biến bằng variable picker của widget.

### Ví dụ cấu hình logic cho link tới logs

```text
Đích: Log Explorer của Datadog site đang dùng
Query mong muốn:
  {{$env}} {{$service}} journey:checkout
Khoảng bắt đầu:
  {{timestamp_start}}
Khoảng kết thúc:
  {{timestamp_end}}
```

Đây là bản kê các phần cần gắn vào URL/query parameters phù hợp, không phải một URL hoàn chỉnh. Dùng URL đích thật được copy từ giao diện và kiểm tra tên parameters/runtime rendering trong editor.

| Biến của context link | Ý nghĩa |
|---|---|
| `{{$env}}` | Filter env đã gồm key:value |
| `{{$env.value}}` | Chỉ giá trị env, khi URL đích cần raw value |
| `{{timestamp_start}}`, `{{timestamp_end}}` | Mốc thời gian của widget theo cơ chế context link |
| Query/group variable từ picker | Nhóm dữ liệu người dùng click, nếu widget query có group |

Cú pháp context links khác cách dùng `$env` trực tiếp trong metric query. Không thay lẫn hai dạng rồi mặc định link sẽ render đúng. Datadog xử lý URL encoding cho context links; kiểm tra URL/query sau khi mở để tránh filter hoặc thời gian bị mất. [Context link variables and encoding](https://docs.datadoghq.com/dashboards/guide/context-links/#context-links-variables).

Nếu widget group theo `version` hoặc host, custom link chỉ dùng biến header có thể mất series cụ thể vừa click. Thêm group context phù hợp bằng helper và xác nhận query đích. Giữ một link tổng quan riêng nếu người dùng cần quay về toàn service.

### Kiểm chứng link như một phần dashboard

Thử link với environment khác, một group cụ thể và khoảng thời gian cố định. Ở trang đích, đọc expanded filters, start/end và timezone; xác nhận có dữ liệu thuộc nhóm mong đợi.

Không coi “đã mở được Log Explorer” là đủ. Một link mở đúng trang nhưng bỏ `service`, hoặc đổi từ lab sang mọi environment, có thể làm người điều tra ghép nhầm sự kiện.

Với runbook/tài liệu, Notes & Links widget có thể trình bày phạm vi và links. Biến ở widget này có cú pháp và giới hạn riêng; dùng loại link phù hợp thay vì mong mọi widget hỗ trợ cùng behavior. [Notes and Links widget](https://docs.datadoghq.com/dashboards/widgets/note/).

## 10. Một lượt điều tra xuyên các nguồn

Tình huống giả định: error ratio checkout tăng ở khoảng 10:00 trong môi trường lab. Dashboard có traffic, latency, logs, traces và SLO đã cấu hình như trên.

### Bước 1: chốt phạm vi của dấu hiệu

Chọn khoảng cố định chứa thời điểm bắt đầu và phần trước/sau, giữ `env=lab`, `service=checkout-api`, `journey=checkout`. Kiểm tra widgets đang dùng phạm vi nào và phần bucket mới nhất đã đủ dữ liệu chưa.

So traffic với bad/total ratio. Nếu bad count tăng cùng traffic nhưng ratio gần như cũ, đó khác với một regression làm tỷ lệ xấu tăng mạnh. Xem thêm latency distribution để biết có phần request chậm trước khi lỗi không.

### Bước 2: xác định nhóm khác biệt

Chia theo version/region/resource nếu metric và nguồn có dimensions đó. Đừng group theo host ở metrics rồi đối chiếu logs không có host/tag tương ứng và coi là cùng nhóm.

Nếu version mới tập trung vào một region, cần kiểm tra hai yếu tố thay vì quy nguyên nhân cho version ngay. Nếu group có volume rất nhỏ, ghi giới hạn của mẫu.

### Bước 3: mở logs và traces của cùng khoảng

Từ điểm lỗi hoặc widget liên quan, dùng context link. Đọc một error log có correlation và mở trace nếu dữ liệu được giữ và có quyền xem.

Ví dụ giả định logs báo timeout khi gọi database, còn trace tương ứng cho thấy span database kéo dài. Đây là bằng chứng mạnh hơn việc hai đồ thị tăng cùng lúc. Tiếp theo xem dependency metrics và các requests khác để biết phạm vi.

Không dùng một stack trace bất kỳ gần timestamp làm nguyên nhân cho mọi failed requests. Request-level correlation và những điểm lặp lại trong nhiều ví dụ phù hợp mới giúp củng cố giả thuyết.

### Bước 4: đặt vào SLO và thay đổi hệ thống

Đọc SLO đúng cửa sổ đã ghi và xem error budget. Một SLO vẫn đạt target không có nghĩa spike ngắn không cần xử lý; nó chỉ mô tả contract/cửa sổ đó.

Đối chiếu deployment/events để biết thay đổi nào xảy ra gần thời điểm bắt đầu. Tương quan thời gian là lý do để điều tra, chưa đủ gọi deploy là root cause. Ghi cần kiểm chứng gì, chẳng hạn chỉ version mới bị ảnh hưởng hay cùng lỗi xuất hiện ở version cũ.

### Bước 5: ghi điều đã biết và điều chưa rõ

Một ghi chú tốt có dạng:

```text
Đã quan sát: bad/total ratio tăng trong scope đã chốt.
Bằng chứng: query metrics, log có request context, trace dependency liên quan.
Phạm vi: các groups có dữ liệu phù hợp trong khoảng cố định.
Giả thuyết: dependency timeout hoặc thay đổi liên quan release.
Chưa xác nhận: mức ảnh hưởng ngoài nhóm đã kiểm tra và nguyên nhân gốc.
Bước tiếp: đối chiếu dependency/config và kiểm chứng theo quy trình lab.
```

Không để dashboard biến một giả thuyết thành kết luận chỉ vì các widgets đứng cạnh nhau.

## 11. Chuyển ngữ cảnh sang Notebook

Dashboard phù hợp để quan sát và điều hướng liên tục. Notebook phù hợp để lưu câu hỏi, query, bằng chứng, diễn biến và nhận định của một cuộc điều tra.

Có thể dùng thao tác lưu graph vào Notebook từ widget, rồi bổ sung phần giải thích. Kiểm tra lại scope và time của graph sau khi chuyển, không mặc định mọi filters đã được chuyển thành các controls dùng chung. [Widget sharing and Notebook export](https://docs.datadoghq.com/dashboards/widgets/configuration/).

Khung Notebook đề xuất:

```text
1. Câu hỏi và tác động cần kiểm tra
2. Scope: service/env/journey/groups và khoảng thời gian/timezone
3. Metrics: queries, units, aggregation và nhận xét
4. Logs/traces: examples có correlation, links và giới hạn retained data
5. SLO: định nghĩa, cửa sổ và trạng thái/budget ở phạm vi đã chọn
6. Deploy/events và các giả thuyết
7. Bằng chứng xác nhận/bác bỏ
8. Hành động, owner và phần còn mở
```

Notebook có global time và graphs có thể dùng local time riêng. Các phần Analysis cũng có giới hạn template-variable support; đọc lại từng graph/cell khi cần cùng context. [Notebook time controls](https://docs.datadoghq.com/notebooks/), [Analysis time and publishing behavior](https://docs.datadoghq.com/notebooks/advanced_analysis/).

### Lưu thời gian cố định cho bằng chứng

Chọn fixed range khi cần người khác xem lại cùng sự kiện. Lưu query/filters và timezone trong văn bản để người đọc hiểu ngay cả khi graph không còn truy vấn được raw data.

Notebooks hỗ trợ snapshots cho graphs có fixed time ranges. Snapshot giúp giữ góc nhìn nhưng không giữ lại toàn bộ raw logs/traces để truy vấn lại; chỉnh graph có thể cập nhật snapshot theo behavior của Notebook. Không dùng ảnh thay cho bằng chứng correlation đã ghi. [Notebook graph snapshots](https://docs.datadoghq.com/notebooks/#graph-snapshots).

Nếu dữ liệu đã vượt retention hoặc người đọc thiếu quyền, ghi rõ. Một Notebook có graph đẹp nhưng links tới log/trace không còn khả dụng cần phần mô tả bằng chứng và giới hạn tương ứng.

## 12. Kiểm tra những chỗ context hay bị lệch

| Triệu chứng | Kiểm tra |
|---|---|
| Đổi env nhưng một widget không đổi | Variable có thật trong query widget đó không? |
| Error logs nhiều hơn failed requests | Một request có nhiều logs, retry hoặc indexed data khác phạm vi? |
| Trace count nhỏ hơn throughput metric | Instrumentation, sampling, retention và đơn vị span/request? |
| Latency hai widgets khác nhau | Average/p95, units, population, rollup và time range? |
| SLO vẫn tốt khi lỗi ngắn tăng | Cửa sổ dài hạn, target và định nghĩa good/total? |
| SLO List đổi nhưng status không phản ánh filter | Đang lọc metadata SLO hay telemetry query của loại SLO hỗ trợ? |
| Link mở đúng trang nhưng dữ liệu lạ | Query, group, start/end, timezone và site/account ở đích? |
| Notebook không giống dashboard | Graph time/filter khác, variables không được chuyển như kỳ vọng? |
| Widget trống hoặc người khác không xem được | Có dữ liệu trong scope, tags/schema, quyền và retention? |

Khi sửa, giữ một ví dụ fixed scope/time để đối chiếu. Đừng mở toàn bộ filters hoặc fill 0 hàng loạt chỉ để mọi widget hiện số; điều đó có thể làm dashboard mất ý nghĩa điều tra.

## 13. Thực hành tạo một dashboard có đường điều tra

Dùng service lab đã có dữ liệu được phép xem. Các metric names trong bài chỉ dùng khi lab đã tạo đúng contract; nếu dùng APM metrics thực, chọn operation và tags thật rồi cập nhật định nghĩa tương ứng.

### A. Viết contract và chọn nguồn

Ghi service/env/journey, eligible events, good/bad và latency unit/type. Xác định metrics cho tỷ lệ/throughput, logs để đọc chi tiết, APM để mở ví dụ requests và SLO thật phù hợp.

Nếu một nguồn chưa có tags/correlation, ghi khoảng trống và xử lý ở nguồn trước hoặc giới hạn scope dashboard. Không thêm widget giả hoặc số mock vào dashboard vận hành để che dữ liệu chưa có.

### B. Tạo bố cục tối thiểu

Thêm traffic, error ratio, latency, logs, APM và SLO widgets. Ghi owner, units, aggregation, SLO window và contract bằng Notes & Links. Cấu hình env/service variables; chỉ thêm version/region nếu chúng có ý nghĩa trên các widgets cần dùng.

Chọn một khoảng có traffic và một khoảng/môi trường ít hoặc không có traffic để xem behavior dữ liệu trống. Phân biệt traffic bằng 0 với dữ liệu chưa được gửi/giữ.

### C. Xác minh filters và thời gian

Đổi từng variable và đọc expanded queries. Kiểm tra cả SLO: widget đang lọc telemetry hay chỉ chọn đối tượng, có cùng service/env theo contract không, và cửa sổ nào được trình bày.

Đặt một fixed range, đối chiếu tất cả local/global time settings. Ghi các ngoại lệ có chủ đích, chẳng hạn SLO 30 ngày đứng cạnh graph 30 phút.

### D. Thử đường đi tới log và trace

Chọn một request lab có lỗi hoặc latency đã biết. Từ dashboard mở logs/traces qua link, kiểm tra context đích và thử correlation giữa log với trace nếu được hỗ trợ.

Không cần gây lỗi trên production. Nếu lab không có request lỗi được bố trí, dùng ví dụ thành công để kiểm tra đường links và ghi phần failure chưa kiểm chứng.

### E. Lưu một Notebook điều tra

Chuyển các graphs cần thiết vào Notebook, giữ fixed range và thêm narrative: điều quan sát, query, bằng chứng, giả thuyết và giới hạn. Mở lại bằng quyền của nhóm sẽ dùng để kiểm tra việc bàn giao.

Record cuối của bài thực hành nên có:

```text
Dashboard/Notebook và owner:
Scope chuẩn và schema mapping:
Variables cùng widgets đã kiểm chứng:
Time ranges, timezone và các ngoại lệ:
Metrics contract, units, numerator/denominator:
Logs/traces coverage và correlation:
SLO loại gì, definition/window và visualization scope:
Context links đã thử:
Bằng chứng fixed-range:
Dữ liệu thiếu/quyền/retention cần lưu ý:
```

Bài thực hành đạt mục tiêu khi người học chọn một phạm vi, hiểu số liệu metrics/SLO và đi tới log/trace liên quan mà không đánh mất filters hoặc thời gian. Khi ngữ cảnh được giữ rõ như vậy, dashboard và Notebook giúp chuyển từ dấu hiệu tổng quan sang điều tra có bằng chứng và có thể bàn giao.