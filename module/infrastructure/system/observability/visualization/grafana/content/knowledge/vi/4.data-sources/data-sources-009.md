# Nhận diện dữ liệu thử, dữ liệu dựng sẵn và nguồn phát trực tiếp

> **Chương:** Nguồn dữ liệu  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Học cách phân biệt dữ liệu thử, dữ liệu đã chuẩn bị và telemetry trực tiếp khi dùng Grafana để truy vấn metrics từ Prometheus, logs từ Loki và traces từ Tempo hoặc các nguồn tương thích. Nội dung áp dụng cho Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning trong quá trình phân tích sự cố.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Truy ngược từ một panel Grafana về query, datasource, backend và thành phần thực sự phát ra dữ liệu.
2. Phân biệt **dữ liệu thử (synthetic)**, **dữ liệu dựng sẵn (fixture/historical snapshot)** và **telemetry phát sinh trực tiếp (live)**.
3. Giải thích vì sao “cập nhật theo thời gian thực” không đồng nghĩa “dữ liệu thật của khách hàng production”.
4. Kiểm tra nguồn gốc, nhãn môi trường, thời điểm mẫu và pipeline thu thập của Prometheus, Loki, Tempo.
5. Nhận biết sự khác nhau giữa giá trị **0**, **No data**, **dữ liệu cũ**, **pipeline mất mẫu** và **lỗi query**.
6. Ghi nhãn dashboard demo, fixture và live; chọn bằng chứng đủ tin cậy trước khi đưa ra quyết định vận hành.

**Câu hỏi trọng tâm:** “Giá trị tôi đang thấy do **ai tạo ra**, được **thu thập khi nào**, thuộc **môi trường nào**, và có phản ánh đúng hệ thống cần theo dõi hay không?”

## 2. Từ dữ liệu gốc đến panel Grafana

Một panel không tự chứa tất cả bằng chứng về nguồn phát. Thông thường, nó hiển thị kết quả cuối của một chuỗi xử lý:

~~~mermaid
flowchart LR
    A["Ứng dụng / exporter / agent / SDK"] --> B["Scrape / push / OTLP"]
    B --> C["Prometheus / Loki / Tempo"]
    C --> D["Grafana datasource"]
    D --> E["Query trong Explore hoặc panel"]
    E --> F["Transformations và hiển thị"]
    X["Script hoặc nguồn thử"] -.-> B
    Y["Dữ liệu fixture / replay"] -.-> B
    Z["TestData DB"] --> E
~~~

Phân biệt rõ các thành phần:

| Thành phần | Vai trò | Điều nó không tự chứng minh |
|---|---|---|
| **Producer** | Ứng dụng, exporter, agent, SDK hoặc generator tạo metric/log/span | Số liệu đại diện cho người dùng thật |
| **Pipeline** | Scrape, push, collector, OTLP, parsing và chuyển tiếp | Không mất mẫu, không bị trễ hoặc replay |
| **Backend** | Prometheus, Loki, Tempo lưu trữ và cho phép query | Có dữ liệu mới của service cần quan sát |
| **Grafana datasource** | Cấu hình plugin, endpoint, xác thực và quyền để query backend | Nguồn mang tên “Prod” chắc chắn kết nối production |
| **Panel / Explore** | Gửi query, áp dụng time range, variables và transformations | Số đang vẽ là bản ghi thô hoặc đến từ sự kiện hiện tại |

Ví dụ, Grafana truy vấn được Prometheus và trả về giá trị 1 của metric scrape nội bộ **không có nghĩa** checkout production đang khỏe mạnh. Nó chỉ xác nhận một phép đo của đối tượng được scrape.

## 3. Nhận diện ba nhóm dữ liệu

### 3.1. Dữ liệu thử (test/synthetic)

Dữ liệu thử được chủ ý tạo để thử khả năng hiển thị, tính toán và thu thập, không nhằm đại diện cho sự kiện sản xuất thực tế.

Ví dụ:

- Datasource **TestData DB** của Grafana, nếu phiên bản và chính sách cài đặt cho phép, sinh chuỗi số hoặc bảng thử.
- Kịch bản **Random Walk** tạo chuỗi dao động giúp thử Time series, ngưỡng, màu, legend, đơn vị và tooltip.
- Script tạo traffic giả cho demo service, mô phỏng HTTP 500, timeout hoặc latency cao.
- Bộ sinh log JSON và spans OpenTelemetry kiểm chứng pipeline Loki/Tempo.
- Service demo gắn bộ số liệu cố ý không giống thực tế để thử query và alert.

Điểm tinh tế: một demo service có thể đang hoạt động và xuất metrics **theo thời gian thực**, nhưng traffic đến từ load generator. Do đó nên mô tả đầy đủ là **telemetry live của demo service với workload synthetic**. Không đánh đồng với hành vi khách hàng thật.

### 3.2. Dữ liệu dựng sẵn (fixture/preloaded/historical)

Đây là dữ liệu được chuẩn bị trước để nhiều người có thể học hoặc kiểm thử cùng một tình huống:

- Bộ metrics, logs hoặc traces mẫu được nạp sẵn vào backend của lab.
- Một bản chụp sự cố cũ đã loại thông tin nhạy cảm.
- Một tập cố định gồm 100 request, trong đó có 5 request lỗi, để xác nhận phép tính.
- Bản ghi được **replay** vào hệ thống hôm nay nhằm tái hiện incident lịch sử.

Có hai cách xử lý thời gian khi replay:

1. **Giữ timestamp gốc:** người học phải chọn khoảng thời gian lịch sử phù hợp; mở “Last 15 minutes” có thể không thấy dữ liệu.
2. **Dịch timestamp sang hiện tại:** biểu đồ trông như đang chạy live, nhưng sự kiện vẫn xuất phát từ fixture, không phải hoạt động nghiệp vụ hiện tại.

Một **dashboard JSON dựng sẵn** khác với **dữ liệu dựng sẵn**. JSON chỉ chứa định nghĩa panel, query, variables và bố cục; backend vẫn cần có sample, log hoặc trace đúng schema để hiển thị.

### 3.3. Nguồn phát trực tiếp (live telemetry)

Dữ liệu live được tạo hoặc đo từ một thành phần đang hoạt động và được backend thu thập liên tục, ví dụ:

- Prometheus scrape counter request và histogram latency của checkout mỗi 15 giây.
- Agent nhận log mới của API đang xử lý request và chuyển tới Loki.
- OpenTelemetry SDK hoặc Collector gửi spans của request mới tới Tempo.
- Prometheus đang scrape metrics của chính Prometheus hoặc Grafana.

“Live” chỉ mô tả **quá trình phát/thu thập**, không khẳng định môi trường là production. Có thể là **live lab**, **live staging**, **live production** hoặc live metrics của chính hạ tầng observability.

Ngược lại, metrics thực được lưu từ production hôm qua có **nguồn gốc production** nhưng không phản ánh tình trạng production hiện tại.

### 3.4. So sánh nhanh

| Tiêu chí | Dữ liệu thử | Dữ liệu dựng sẵn | Dữ liệu live |
|---|---|---|---|
| Nguồn tạo | Generator, TestData, script, demo workload | Fixture, snapshot, lịch sử, replay | Ứng dụng, exporter, agent, SDK đang chạy |
| Mục đích | Thử query/panel/pipeline | Tái hiện bài lab hoặc incident | Quan sát trạng thái và điều tra sự cố |
| Có thể cập nhật sau Refresh? | Có, nếu generator đang hoạt động | Có thể, nếu replay hoặc gán timestamp mới | Có, nếu producer và pipeline tiếp tục phát dữ liệu |
| Có thể có timestamp hiện tại? | Có | Có, khi replay | Có, phụ thuộc độ trễ pipeline |
| Đủ để quyết định xử lý production? | Không | Không dùng như hiện trạng; có thể dùng làm bằng chứng lịch sử | Chỉ khi xác nhận đúng đối tượng, môi trường, freshness và độ phủ |
| Rủi ro chính | Nhầm số giả với trạng thái thật | Nhầm lịch sử với thời điểm hiện tại | Nhầm service/env, trễ, thiếu telemetry hoặc sai phép tính |

**Không ép mọi trường hợp vào đúng một nhãn.** Ví dụ “fixture được replay theo thời gian thực” phải được ghi cả **nguồn gốc fixture** và **cách thu thập replay**.

## 4. Dùng bảy chiều để mô tả xuất xứ

Để nhận diện một panel chính xác, ghi thông tin theo các chiều độc lập:

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Nguồn gốc** | Ai tạo sự kiện? | Checkout thật, demo app, TestData, fixture |
| **Môi trường** | Hệ thống nằm ở đâu? | prod, staging, lab, local |
| **Thời gian** | Sự kiện xảy ra lúc nào? Query xem thời gian nào? | Last 30m, khoảng incident cũ, replay |
| **Đường vào** | Dữ liệu tới backend bằng cách nào? | Scrape Prometheus, Loki push, OTLP, nhập fixture |
| **Biến đổi** | Có được tính lại/tổng hợp không? | rate 5m, histogram quantile, recording rule, transformation |
| **Chất lượng** | Có đủ mẫu, đủ nhãn, mới và chính xác không? | Stale target, sampling trace, dropped logs |
| **Quyền truy cập** | Ai được phép xem thông tin này? | Viewer lab, on-call production, log chứa dữ liệu nhạy cảm |

Đề xuất ghi nhãn trên dashboard:

- **DEMO / SYNTHETIC:** dữ liệu thử giao diện hoặc pipeline.
- **FIXTURE / HISTORICAL:** dữ liệu dựng sẵn; ghi thêm khoảng thời gian gốc.
- **LAB / LIVE:** dữ liệu trực tiếp từ hệ thống chạy trong lab; có thể dùng workload synthetic.
- **PRODUCTION / LIVE:** telemetry trực tiếp từ production đã được kiểm chứng.
- **UNKNOWN / VERIFY SOURCE:** chưa đủ bằng chứng; không dùng để ra quyết định quan trọng.

Các nhãn có thể đặt trong dashboard description, text panel, tags hoặc panel description. Cần nhất quán tên môi trường và đối tượng; nhãn “Prod” do người đặt không đủ để xác minh nguồn.

## 5. Quy trình kiểm tra nguồn từ Grafana

Đừng chỉ nhìn đường đồ thị. Bắt đầu từ panel đang gây nghi vấn và truy ngược:

1. **Dashboard context:** tên, folder, mô tả, tags, time range và variables có đúng service/env/region không?
2. **Query panel:** datasource nào, expression nào, các bộ lọc label/attribute nào, có nhiều query hay không?
3. **Datasource settings:** loại plugin, UID, URL backend, quyền truy cập và cách provision có khớp kỳ vọng không?
4. **Explore:** chạy lại query trong cùng time range; thu hẹp hoặc mở rộng filter có kiểm soát.
5. **Query inspector hoặc bảng dữ liệu trả về:** xem timestamps, series labels, fields, HTTP/query errors và dữ liệu thô được Grafana nhận.
6. **Backend và producer:** kiểm tra target scrape, agent, collector, OTLP receiver hoặc một sự kiện thử đã biết để xác minh luồng end-to-end.

Đường menu **Connections**, **Data sources**, **Explore**, **Inspect** và **Query inspector** có thể khác theo phiên bản/quyền Grafana; ưu tiên nguyên tắc truy ngược **panel → query → datasource → backend → producer**.

### 5.1. Những dấu hiệu dễ gây nhầm

| Điều nhìn thấy | Có thể nói | Chưa thể nói |
|---|---|---|
| Đồ thị dao động liên tục | Có nguồn sinh hoặc trả mẫu khác nhau | Có khách hàng production đang gửi request |
| Nhấn Refresh thấy số mới | Query/generator phản hồi | Dữ liệu là live của đúng service |
| Datasource tên “Prod” | Có cấu hình mang tên Prod | Backend thực sự là môi trường prod |
| Datasource “healthy” | Kết nối/query API phản hồi ở mức kiểm tra | Ứng dụng có logs/traces/metrics hợp lệ |
| Panel có màu xanh | Giá trị thỏa quy tắc hiển thị được thiết lập | Hệ thống chắc chắn khỏe mạnh |
| Query trả 0 | Một phép tính có thể bằng 0 | Không có lỗi, không thiếu dữ liệu |
| Traces có trace ID | Có trường nhận diện trace | ID khớp request thật và có thể truy xuất ở Tempo |

Nếu còn thiếu chứng cứ, ghi rõ **“chưa xác minh”** thay vì phỏng đoán.

## 6. Dữ liệu thử trong Grafana TestData và demo service

Ở các cài đặt hỗ trợ **TestData DB**, người học có thể chọn kịch bản chuỗi thử trong query editor. **Random Walk** là ví dụ điển hình để thực hành biểu đồ, legend, đơn vị, ngưỡng và transformations. Kịch bản khả dụng và cách bật datasource phụ thuộc phiên bản và cấu hình, nên không mặc định mọi hệ thống đều đã có TestData.

Một panel có thể được đặt tên **“Checkout error rate”** và vẽ đường từ TestData. Tên panel không tạo ra telemetry của checkout. Panel ấy chứng minh khả năng **hiển thị số**, chưa chứng minh backend và hệ thống phát dữ liệu.

Có thể dùng demo app tạo chuỗi end-to-end:

~~~text
Synthetic load generator
       ↓ HTTP requests
Demo application
       ├── metrics /metrics → Prometheus → Grafana
       ├── application logs → agent → Loki → Grafana
       └── spans → OTLP collector → Tempo → Grafana
~~~

Trong mô hình trên:

- Các metric/log/trace thật sự ghi nhận hoạt động của **demo application**.
- Workload do **generator** tạo; lỗi có thể do kịch bản cố ý kích hoạt.
- Nếu pipeline hoạt động, dữ liệu là **live trong lab**, đồng thời là **synthetic workload**.
- Chỉ nên dùng để thử ingestion, queries, drill-down, data links và alert trong môi trường không ảnh hưởng production.

Nếu dùng labels để phân loại, ưu tiên nhãn ổn định theo nhóm như **environment=lab**, **service=checkout-demo**, **source=synthetic**. Tránh nhãn biến thiên theo từng request như request_id, trace_id hoặc timestamp trên mọi series Prometheus vì gây cardinality cao.

## 7. Dữ liệu dựng sẵn và replay: cách kiểm chứng

Giả sử bộ fixture có 100 request checkout và 5 request HTTP 5xx. Tỷ lệ lỗi của **toàn bộ fixture** là 5/100 = **5%**. Khi phát lại các request theo thời gian, tỷ lệ được PromQL tính trong **mỗi cửa sổ 5 phút** có thể cao hoặc thấp hơn 5% vì thời gian phân bổ request không đồng đều.

Fixture hữu ích để:

- Nhiều người học cùng nhìn thấy tình huống lỗi và kết quả mong đợi.
- Kiểm thử cú pháp PromQL, LogQL, TraceQL, variables hoặc transformations.
- Luyện điều tra metrics → logs → traces có correlation ID được chuẩn bị.
- Tái hiện incident cũ mà không cần gây lỗi production.

Với mỗi bộ dữ liệu dựng sẵn, cần ghi:

| Thuộc tính | Ý nghĩa |
|---|---|
| **Fixture ID / mô tả** | Xác định bộ dữ liệu đang sử dụng |
| **Nguồn gốc** | Synthetic tự tạo hay snapshot đã được làm sạch từ hệ thống cũ |
| **Thời gian sự kiện gốc** | Thời điểm sự kiện thực hoặc mô phỏng |
| **Thời gian nạp/replay** | Khi backend nhận dữ liệu |
| **Quy tắc timestamp** | Giữ nguyên, dịch theo mốc hoặc phát lại với timestamp mới |
| **Nhãn cách ly** | lab, fixture, tenant riêng hoặc datasource riêng |
| **Giới hạn** | Không đại diện hiện trạng production, có thể thiếu sampling hoặc ngữ cảnh |

**Lưu ý:** Không đẩy fixture vào cùng stream/tenant sản xuất mà không cách ly và đánh dấu. Replay dữ liệu gây lỗi vào production có thể làm tăng biểu đồ lỗi hoặc kích hoạt cảnh báo sai.

### 7.1. Dashboard provisioned chưa chắc có dữ liệu

Một dashboard JSON được provision có thể mở ra với layout hoàn chỉnh, datasource và queries đã viết sẵn. Nó vẫn sẽ hiển thị **No data** nếu backend chưa có sample tương ứng, nhãn sai hoặc time range không phù hợp.

Đừng đánh đồng:

- **Có dashboard mẫu** với **có bộ dữ liệu mẫu**;
- **Có datasource** với **đã ingest telemetry**;
- **Có query hợp lệ** với **đang query đúng service và môi trường**;
- **Có logs/traces lịch sử** với **dịch vụ đang hoạt động hiện tại**.

## 8. Prometheus: kiểm tra tính live của metrics

### 8.1. Kiểm tra scrape target

Giả sử Prometheus scrape một job được cấu hình tên **checkout**:

~~~promql
up{job="checkout"}
~~~

Giải thích đúng:

- **1:** lần scrape được thể hiện trong sample trả về thành công.
- **0:** lần scrape không thành công.
- **No data:** có thể do target chưa được định nghĩa, sai bộ lọc, không có sample trong time range hoặc series stale.

**up=1 không chứng minh ứng dụng xử lý request thành công**. Nó chỉ báo scrape endpoint của target. Một exporter có thể vẫn trả metrics trong khi nghiệp vụ thất bại.

### 8.2. Kiểm tra độ mới sample

~~~promql
time() - timestamp(up{job="checkout"})
~~~

Với truy vấn **instant** ở thời điểm hiện tại, kết quả cho biết tuổi sample **up** được Prometheus trả về, theo giây. Do cơ chế staleness và lookback, nếu không còn mẫu được chọn thì biểu thức có thể trả **rỗng**, không phải một giá trị tuổi rất lớn. Khi nghi mất telemetry, kiểm tra thêm trạng thái target, lịch sử scrape và logs backend.

Một panel trình duyệt Refresh mỗi 5 giây **không tạo** sample Prometheus mới nếu scrape interval là 15 giây. Cũng không nên so thời điểm nhận query với thời điểm sự kiện ứng dụng nếu hai đồng hồ hoặc các tầng pipeline có độ trễ.

### 8.3. Kiểm tra có lưu lượng thật của đúng ứng dụng

Giả sử ứng dụng có counter **http_requests_total** với nhãn **service** và **environment**:

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout", environment="lab"
    }[5m]
  )
)
~~~

Tên metric và nhãn chỉ minh họa; cần thay theo instrumentation thực tế. Trong lab:

1. Mở Explore và xem giá trị trước khi gửi request.
2. Gửi một lượng request thử đã biết vào **demo checkout**.
3. Quan sát counter tăng sau lần scrape; query rate sẽ thay đổi theo cửa sổ.
4. So sánh nhãn service/environment và endpoint thực sự của demo app.

Nếu traffic rất ít, rate 5 phút có thể dao động hoặc trả No data khi không đủ ít nhất hai sample trong khoảng. Có thể xem counter thô tại hai thời điểm scrape hoặc chọn cửa sổ đủ dài. Phép tính hiện ra không thay thế việc xác minh producer.

### 8.4. Chú ý số liệu live của chính hệ thống observability

Trong nhiều lab, Prometheus tự scrape chính nó:

~~~promql
up{job="prometheus"}
~~~

Khi query này trả 1, có thể xác nhận Grafana truy vấn được datasource Prometheus và Prometheus scrape được target của chính nó. **Không được kết luận** checkout, API gateway hay các service ứng dụng đã được kết nối.

Các trường hợp thường gặp:

| Nguồn metric | Loại dữ liệu | Được dùng để kết luận gì? |
|---|---|---|
| Prometheus self metrics | Live hạ tầng observability | Tình trạng scrape/process của Prometheus |
| Grafana process metrics | Live hạ tầng Grafana | Hoạt động của Grafana nếu endpoint metrics được bật |
| Checkout demo với load generator | Live lab, workload synthetic | Đường ingest, truy vấn và biểu đồ của demo |
| Checkout production có traffic thật | Live ứng dụng production khi đã xác minh | Tác động vận hành trong phạm vi metric đo |
| Recording rule tổng hợp từ metric live | Live nhưng là dữ liệu đã xử lý | Tình trạng theo định nghĩa rule; phải truy về rule gốc khi cần |

Nếu dùng Prometheus-compatible remote backend, federation, remote-write hoặc recording rules, có thêm tầng xử lý và độ trễ. Đọc cấu hình và định nghĩa rule trước khi gọi mọi series là dữ liệu gốc trực tiếp từ target.

## 9. Loki: kiểm tra log mới hay log có sẵn

Một datasource Loki truy vấn được **không có nghĩa** đã có log của ứng dụng. Loki cần agent hoặc luồng push tương ứng.

### 9.1. Kiểm tra stream và nhãn

Giả sử trong lab log stream có nhãn **service_name=checkout** và **environment=lab**:

~~~logql
{service_name="checkout", environment="lab"}
~~~

Nếu nội dung là JSON và có trường **level**, có thể lọc log lỗi:

~~~logql
{service_name="checkout", environment="lab"}
| json
| level="error"
~~~

Phân biệt **label của Loki** với **field bên trong JSON**. Nếu log có field service trong nội dung nhưng agent không đưa nó vào labels, một bộ lọc label service_name có thể trả trống.

### 9.2. Phát một bản ghi có thể nhận diện

Trong lab, yêu cầu demo app phát một log marker an toàn, ví dụ **event=lab-check-001**, ghi lại thời gian phát rồi tìm trong Explore.

Bằng chứng cần có:

- Log xuất hiện ở đúng datasource/tenant, đúng service/environment.
- Timestamp tương ứng với sự kiện thử và độ trễ pipeline hợp lý.
- Nội dung marker khớp sự kiện vừa phát.
- Có thể giải thích đường đi từ ứng dụng/agent tới Loki.

Nếu nguồn là log fixture đã được phát lại vào hiện tại, cùng những dấu hiệu trên có thể xuất hiện, nên vẫn cần kiểm tra **nguồn gốc marker và lệnh/script replay**.

### 9.3. Đếm log không phải đếm request lỗi

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"}
    | json
    | level="error"
    [5m]
  )
)
~~~

Truy vấn đếm **log entries** khớp bộ lọc trong 5 phút; không nhất thiết bằng số request HTTP lỗi. Một request có thể ghi nhiều log hoặc không có log nào. Khi không có stream/sample, cách backend biểu diễn No data cũng cần phân biệt với một giá trị 0 hợp lệ.

## 10. Tempo: kiểm tra traces là live, fixture hay bị sampling

Tempo lưu và trả traces do hệ thống gửi spans tới ingestion pipeline, thường qua OTLP. Việc Grafana kết nối được Tempo query API không tạo trace mới.

### 10.1. Query minh họa

Giả sử resource của trace có thuộc tính **service.name=checkout**:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Có thể lọc trace có duration vượt 500 ms, nếu cấu hình/phiên bản Tempo hỗ trợ biểu thức phù hợp:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Để khẳng định trace thuộc request mới, cần xem **trace ID**, **start time**, **service/resource attributes**, spans, môi trường và thời gian xử lý. Một trace demo cũng có đầy đủ spans, lỗi và timeout; hình dáng trace không xác định nguồn gốc.

### 10.2. Kiểm chứng request thử

1. Chọn demo app có OpenTelemetry instrumentation và có thể quan sát trace ID.
2. Gửi một request thử; ghi lại thời gian, endpoint và trace ID nếu có.
3. Xác minh SDK/Collector đã gửi spans đến đúng Tempo receiver OTLP.
4. Trong Grafana Explore, chọn Tempo, tìm trace ID hoặc lọc theo service/time range.
5. Đối chiếu spans với thời điểm và request thử; liên kết log theo trace ID nếu hệ thống có instrumentation phù hợp.

Trace có thể không tồn tại vì **sampling**, exporter chưa gửi, receiver sai, network lỗi, attributes không khớp, time range sai hoặc retention đã xóa. **Không thấy trace không chứng minh request không xảy ra.**

### 10.3. Đọc ý nghĩa của một trace fixture

Nếu trace đã được dựng sẵn để tái hiện “payment timeout”, người học có thể luyện cách đọc các spans rất hiệu quả. Tuy vậy, cần ghi rõ kịch bản, timestamp gốc và giả định sampling. Không dùng tỷ lệ trace lỗi của bộ fixture để suy ra tỷ lệ lỗi thật của toàn bộ requests.

## 11. Thời gian phát, nhận và hiển thị có thể khác nhau

~~~text
T0  Producer tạo request / event
     ↓
T1  Exporter, agent hoặc SDK ghi nhận timestamp
     ↓
T2  Backend scrape/ingest, có thể batch hoặc buffer
     ↓
T3  Grafana gửi query vào datasource
     ↓
T4  Browser render panel
~~~

Giữa T0 và T4 có thể có độ trễ scrape, batch, mạng, backend indexing, query và browser. Do đó một log “vừa xuất hiện” có thể là sự kiện cũ mới được pipeline xả backlog.

| Trạng thái | Cách nhận biết | Hướng xử lý |
|---|---|---|
| **Dữ liệu mới, đúng nguồn** | Timestamp, labels và sự kiện kiểm soát được khớp | Dùng cho mục đích đã định nếu chất lượng đủ |
| **Giá trị bằng 0 hợp lệ** | Có traffic/số mẫu, phép tính trả 0 | Kiểm tra mẫu số và định nghĩa |
| **Không có sự kiện** | Không có request/log trong cửa sổ | Xác minh hệ thống thật sự không có traffic hay bị gián đoạn |
| **Mất hoặc cũ dữ liệu** | Target down, sample tuổi lớn, collector backlog | Kiểm tra scrape/pipeline/time range |
| **Query/source error** | Timeout, lỗi cú pháp, xác thực, backend không sẵn sàng | Xử lý query, datasource và hạ tầng |
| **Fixture ở thời gian hiện tại** | Replay hoặc thay timestamp | Truy ngược dữ liệu gốc và kịch bản nạp |

Không thay giá trị **No data** thành **0** chỉ để panel hiển thị xanh. Việc diễn giải “không có traffic” là bình thường hay sự cố phụ thuộc hành vi nghiệp vụ; phải kiểm tra pipeline trước.

## 12. Cẩn thận với phép tính, transformations và nhãn

Một panel Grafana có thể thể hiện dữ liệu đã qua nhiều lớp:

~~~mermaid
flowchart LR
    Raw["Samples / logs / spans"] --> Query["Query và tổng hợp<br/>rate, sum, histogram_quantile"]
    Query --> Frame["Data frame của Grafana"]
    Frame --> Transform["Transformations<br/>join, filter, reduce, calculate"]
    Transform --> Visual["Panel<br/>units, legend, thresholds"]
~~~

Ví dụ:

- **5 log error** không đồng nghĩa **5 request lỗi**, và càng không phải **5% error rate** nếu thiếu tổng request.
- Một counter được xử lý bằng **rate(...[5m])** là tốc độ trung bình trong cửa sổ tính, không phải số sự kiện tức thời.
- **Recording rule** có thể tạo series đã tổng hợp từ metrics live; cần kiểm tra rule nguồn khi xác minh ý nghĩa.
- **Variables** thay query chạy thực. Title ghi “Production” nhưng variable environment đang chọn **lab** có thể khiến quyết định sai.
- Với tỷ lệ trong khoảng **0–1**, đơn vị phần trăm của panel phải phù hợp; 0,05 tương ứng **5%**, không phải 0,05%.
- **Caching, downsampling, transformations** có thể khiến panel trông khác với mẫu gốc hoặc cập nhật chậm hơn mong đợi.
- Một bảng có dữ liệu ghép từ nhiều datasource cần xác định rõ mỗi cột lấy từ đâu, cùng time range và đơn vị hay không.

Khi cần đối chiếu, lưu **query gốc, UID datasource, giá trị variables, time range, đơn vị và phép biến đổi**. Ảnh chụp biểu đồ riêng lẻ thường không đủ để xác minh xuất xứ.

## 13. Phiếu xuất xứ dữ liệu cho một panel

Có thể dùng mẫu sau để thảo luận hoặc nghiệm thu một dashboard. Các dòng ở cột phải chỉ là giả định minh họa.

| Trường | Panel TestData | Panel Checkout 5xx |
|---|---|---|
| Mục đích | Thử Time series | Quan sát lỗi ứng dụng |
| Phân loại | DEMO / SYNTHETIC | PRODUCTION / LIVE nếu xác minh đạt |
| Producer | TestData scenario | Checkout instrumentation |
| Môi trường | Lab | Production |
| Đường đi | TestData DB → panel | Checkout → Prometheus → Grafana |
| Datasource | UID TestData theo cài đặt | UID Prometheus production |
| Query | Scenario trong query editor | Rate 5xx / rate tổng requests |
| Time range | 15 phút gần nhất | 1 giờ hoặc cửa sổ incident |
| Timestamp | Do scenario cung cấp | Timestamp sample từ Prometheus |
| Biến đổi | Theo panel | Ratio, đơn vị percent |
| Bằng chứng | TestData đã phản hồi đúng | Scrape target, counter và traffic được kiểm chứng |
| Giới hạn | Không đo ứng dụng | Chỉ đo request trong phạm vi instrumentation |

Không điền “PRODUCTION / LIVE” chỉ vì panel được xếp trong folder production. Thông tin môi trường, đường thu thập và độ mới cần có bằng chứng.

## 14. Quy trình lab: ba nguồn trên cùng dashboard

### 14.1. Điều kiện đầu vào

Giả định:

- Grafana đã được kết nối tới một Prometheus và có thể thêm/đọc datasource khác nếu được cấp quyền.
- Prometheus scrape chính nó; có thể có demo checkout cho phần kiểm thử ứng dụng.
- Nếu muốn kiểm chứng Loki/Tempo, cần **agent/Collector và demo app phát telemetry** tương ứng.
- Nếu bản Grafana không có TestData DB thì dùng generator lab khác đã được mô tả rõ.

Không yêu cầu tạo log/trace ở production. Mọi sự kiện thử phải phát trong môi trường lab với dữ liệu không nhạy cảm.

### 14.2. Trường hợp A: dữ liệu TestData

Mở Explore hoặc panel query, chọn TestData DB nếu có, chọn một scenario Time series khả dụng.

Ghi lại tên scenario, datasource UID, time range, các giá trị quan sát và phân loại **SYNTHETIC**. Thay đổi time range hoặc refresh. Dù đồ thị thay đổi, chỉ kết luận rằng **trình truy vấn/hiển thị dữ liệu thử hoạt động**.

### 14.3. Trường hợp B: live metrics của Prometheus

Chạy:

~~~promql
up{job="prometheus"}
~~~

Nếu có kết quả **1**, ghi lại job, instance, timestamp và nhãn **LIVE / INFRASTRUCTURE / LAB** (nếu thực sự là lab). Đây là metric live của hạ tầng thu thập, **không phải số liệu nghiệp vụ**.

Nếu demo checkout có target, chạy truy vấn cho đúng job và gửi request thử. So counter/rate trước và sau. Đặt nhãn **LAB / LIVE / SYNTHETIC WORKLOAD** nếu lưu lượng do generator tạo.

### 14.4. Trường hợp C: fixture

Nạp hoặc dùng bộ dữ liệu dựng sẵn đã được cung cấp trong lab theo kịch bản được giao. Ghi rõ nguồn gốc, timestamp gốc và cách nạp. Nếu không có fixture thực tế, có thể phân tích một bộ minh họa 100 request/5 lỗi và đánh dấu **chưa có data đã ingest**; không giả vờ rằng Loki/Tempo đã chứa bộ dữ liệu đó.

Trong Explore, so query và time range của fixture với dữ liệu live. Nếu sử dụng cùng datasource, cần filter label/source rõ để tránh trộn.

### 14.5. Tổng hợp so sánh

| Kiểm tra | A — TestData | B — Prometheus live | C — Fixture |
|---|---|---|---|
| Có thể biểu diễn bằng Time series? | Có | Có | Có khi fixture đã được ingest phù hợp |
| Có chứng minh ứng dụng hoạt động hiện tại? | Không | Chỉ khi đúng target ứng dụng và có bằng chứng | Không |
| Có thể hiện mẫu mới sau Refresh? | Có thể | Có thể sau scrape mới | Có thể khi replay |
| Cần kiểm tra nguồn phát? | Scenario | Target/producer/traffic | Tập dữ liệu và quy trình nạp |
| Nhãn nên dùng | DEMO/SYNTHETIC | LIVE + môi trường + producer | FIXTURE/HISTORICAL/REPLAY |

**Tiêu chí hoàn thành:** người học giải thích được **dữ liệu live của hệ thống nào**, không chỉ nói “real-time”, và đưa ra một bằng chứng truy ngược nguồn cho mỗi panel.

## 15. Tình huống phân tích: ba panel đều hiển thị 5% lỗi

Ba panel có tên tương tự nhưng ý nghĩa khác nhau:

1. **Panel A:** TestData sinh đường dao động quanh 5%, được đổi title thành “Checkout errors”.
2. **Panel B:** Bộ fixture có 5 request lỗi trên 100 request; truy vấn đúng kết quả 5% cho toàn bộ fixture.
3. **Panel C:** Prometheus đang scrape checkout production, tính tỷ lệ 5xx trên tổng request trong cửa sổ 5 phút, có đủ lưu lượng và timestamp/labels đã được xác minh.

Cả ba có thể cùng tô màu đỏ nếu ngưỡng panel là 3%. Tuy nhiên:

- **A** chỉ kiểm thử visualization.
- **B** kiểm thử query hoặc tái hiện kịch bản; không nói hiện trạng production.
- **C** có thể hỗ trợ ứng cứu, nhưng vẫn cần đối chiếu traffic, số lỗi tuyệt đối, p95 latency, phạm vi region/version và trạng thái telemetry.

Một dashboard dùng để ra quyết định cần trả lời thêm: **Ai bị ảnh hưởng? Bắt đầu lúc nào? Có thay đổi nào trùng thời điểm? Cần xem log/trace nào?** Không kết luận lỗi xuất phát từ deployment chỉ vì thời điểm hai sự kiện trùng nhau.

## 16. Lỗi thường gặp và cách chẩn đoán

| Ngộ nhận | Vì sao nguy hiểm | Kiểm tra phù hợp |
|---|---|---|
| “Đồ thị đang chạy nên là production live” | Generator và fixture replay cũng sinh điểm mới | Truy producer và môi trường |
| “Tên datasource là Production” | URL vẫn có thể trỏ tới lab | Xem endpoint, UID, quyền, labels |
| “Datasource healthy nghĩa là có dữ liệu” | Backend có thể trả API nhưng chưa ingest log/trace | Xác minh sample hoặc event marker |
| “Prometheus up=1 tức checkout không lỗi” | up đo scrape, không đo nghiệp vụ | Kiểm tra SLI lỗi, latency, traffic |
| “Loki ready nghĩa là có log ứng dụng” | Chưa chắc có agent gửi log | Query stream thật và phát marker lab |
| “Tempo ready nghĩa là có trace” | Cần instrumentation và OTLP ingestion | Gửi request thử, tìm trace ID |
| “No data tức không có lỗi” | Có thể pipeline hỏng hoặc filter sai | Kiểm tra staleness, target, thời gian |
| “Log error = request error” | Có thể một request nhiều log | Dùng counter request và correlation ID |
| “Không thấy trace nên request không có” | Sampling/retention có thể loại span | Kiểm tra SDK/collector/sampling |
| “Fixture replay là sự cố mới hôm nay” | Timestamp có thể được dịch sang hiện tại | Ghi sự kiện gốc và mốc replay |
| “Dashboard provisioned đã có dữ liệu” | JSON không tự ingest telemetry | Kiểm tra query và backend |
| “Refresh tạo sample mới” | Refresh chỉ gửi query | Đối chiếu chu kỳ scrape/ingest |

## 17. Bài tập áp dụng

### Bài tập 1 — Phân loại đa chiều

Hãy ghi **nguồn gốc, môi trường, thời gian, phương thức thu thập và nhãn phân loại** của từng trường hợp:

1. Grafana TestData DB tạo Random Walk, đổi sau refresh.
2. Prometheus đang scrape chính nó trong Docker Compose lab.
3. Một incident cũ đã được làm sạch, replay vào Loki hôm nay.
4. Checkout staging nhận traffic từ load generator, gửi metrics/logs/traces tới stack thật.
5. Dashboard có tên Production Summary nhưng filter môi trường đang là lab.

**Đối chiếu:** (1) synthetic; (2) live hạ tầng lab; (3) fixture lịch sử/replay; (4) live staging với synthetic workload; (5) phải xác minh lại URL, query và nhãn, không tin title.

### Bài tập 2 — No data không phải zero

Grafana báo datasource Prometheus kết nối được; query **up{job="prometheus"}** trả 1, nhưng panel error rate checkout trống. Hãy nêu các giả thuyết và thứ tự kiểm tra: scrape target, labels, metric name, time range, lượng mẫu cho rate, traffic bằng 0, mẫu số và phép chia, variables, quyền datasource.

**Đáp án không đạt:** “Điền 0 vào No data để panel không còn trống.”

### Bài tập 3 — Log có thực sự mới?

Loki có hai bản ghi **payment timeout**:

- A là một log trong fixture đã được chuẩn bị.
- B là log của demo app vừa tạo khi bạn gửi request lỗi.

Hãy ghi bằng chứng giúp phân biệt: producer, marker, thời điểm sự kiện gốc, thời gian ingest, labels, nguồn replay, và lý do không thể dùng B để kết luận production đang lỗi.

### Bài tập 4 — Metrics có, traces không

Một panel Prometheus p95 latency tăng nhưng query Tempo không trả trace tương ứng. Liệt kê ít nhất năm nguyên nhân có thể: request chưa có tracing, SDK export lỗi, OTLP endpoint sai, Collector drop, sampling, resource attribute khác, time range sai, trace hết retention, quyền datasource.

Giải thích vì sao metrics p95 vẫn có thể chính xác dù trace không xuất hiện.

### Bài tập 5 — Phiếu xuất xứ cho dashboard

Chọn một panel trong lab và điền:

| Trường bắt buộc | Nội dung người học cung cấp |
|---|---|
| Panel và datasource UID | Tên và UID thực tế |
| Producer và môi trường | Service / demo / fixture / TestData |
| Query, labels, time range | Ghi nguyên điều kiện lọc và thời gian |
| Timestamp và freshness | Mẫu mới nhất hoặc giới hạn kiểm tra |
| Phân loại | Synthetic / fixture / live lab / live production / unknown |
| Phép chứng minh | Ví dụ target scrape, request thử, log marker, trace ID |
| Giới hạn | Sampling, low traffic, transformations, retention hoặc dữ liệu thiếu |

**Tiêu chí đạt:** có bằng chứng truy về producer hoặc pipeline; không chỉ nói “biểu đồ cập nhật”.

## 18. Checklist trước khi tin vào dashboard

- [ ] Xác định được producer và đường dữ liệu qua backend.
- [ ] Phân loại đúng synthetic, fixture, replay hay live; ghi rõ môi trường.
- [ ] Kiểm tra datasource UID, endpoint và quyền truy cập.
- [ ] Kiểm tra query, variables, nhãn, thuộc tính, time range và units.
- [ ] Xem timestamp mới nhất và độ trễ hợp lý theo chu kỳ thu thập.
- [ ] Phân biệt số 0, No data, stale, query error và thiếu traffic.
- [ ] Biết dữ liệu đã qua recording rule, aggregation, transformation hay sampling chưa.
- [ ] Không nhầm metric của chính Prometheus với metric ứng dụng.
- [ ] Không nhầm log entries với số request lỗi hoặc số trace với tổng traffic.
- [ ] Với lab, có thể dùng event/request thử để xác minh ingestion end-to-end.
- [ ] Với fixture, ghi rõ thời gian gốc và cách replay.
- [ ] Dashboard demo không bị hiểu nhầm là bằng chứng sự cố production.
- [ ] Khi đưa ra quyết định vận hành, đã kiểm tra số mẫu, phạm vi và giới hạn nguồn.

## 19. Ghi nhớ

**Biểu đồ giống nhau không có nghĩa xuất xứ và độ tin cậy giống nhau.** Dữ liệu thử hỗ trợ kiểm tra giao diện và pipeline; dữ liệu dựng sẵn hỗ trợ tái hiện kịch bản có kết quả mong đợi; dữ liệu live hỗ trợ theo dõi hệ thống đang chạy nếu đã xác minh đúng đối tượng, môi trường, độ mới và chất lượng.

Khi gặp bất kỳ panel Grafana nào, hãy hỏi: **“Đây là dữ liệu của cái gì, được tạo khi nào, có phải sự kiện thật đang diễn ra không, và bằng chứng nào xác nhận?”** Cách kiểm chứng bền vững là đi từ **panel → query → datasource → backend → pipeline → producer**, dùng Explore và một sự kiện đối chiếu được để chứng minh các mắt xích.
