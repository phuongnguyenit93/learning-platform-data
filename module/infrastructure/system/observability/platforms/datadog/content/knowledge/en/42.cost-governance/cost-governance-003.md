# Theo dõi usage và estimated usage theo nguồn dữ liệu

Một bản phát hành vừa lên production. Lưu lượng request gần như không đổi, nhưng lượng dữ liệu quan sát tăng mạnh. Đội vận hành cần biết phần tăng đến từ logs, traces hay custom metrics; dịch vụ nào tạo ra nó; và đây là tín hiệu sớm hay lượng sử dụng đã được xử lý để đối soát. Chỉ nhìn tổng số tiền của tháng sẽ trả lời các câu hỏi này quá muộn.

Trong Datadog, theo dõi usage là nối ba loại thông tin: **lượng sử dụng theo đúng đơn vị**, **nguồn tạo dữ liệu** và **bối cảnh vận hành**. Bài học này xây dựng cách đọc các lớp usage, chọn truy vấn, phân rã theo nguồn và điều tra thay đổi. Các bảng số liệu tình huống là dữ liệu giả định để thực hành; tên dịch vụ, mức cảnh báo và tỷ lệ trong ví dụ cần được thay bằng dữ liệu của hệ thống khi áp dụng.

## 1. Xác định đang đọc lớp usage nào

Một báo cáo nên ghi rõ lớp dữ liệu trước khi đưa ra bất kỳ kết luận nào về chi phí.

| Lớp thông tin | Câu hỏi phù hợp | Cách dùng trong vận hành |
| --- | --- | --- |
| Estimated usage | Lượng sử dụng vừa tăng hoặc giảm ở đâu? | Phát hiện sớm thay đổi và khoanh vùng nguồn phát sinh |
| Finalized usage | Lượng sử dụng đã được hệ thống xử lý là bao nhiêu? | Đối chiếu lại tín hiệu sớm trên các khoảng thời gian đã đủ dữ liệu |
| Billable usage | Phần nào được đưa vào cách tính phí của tài khoản? | Kiểm tra theo sản phẩm, kỳ tính và hợp đồng |
| Cost và projected cost | Chi phí đang ở mức nào, có thể đi về đâu? | Đánh giá tác động ngân sách sau khi đã hiểu lượng sử dụng |

Estimated usage metrics được cập nhật gần thời gian thực và có thể dùng cho biểu đồ, monitor. Đây là ước tính; không bảo đảm trùng billable usage. Vì vậy, kết luận “estimated logs tăng” chỉ xác nhận một tín hiệu về lượng dữ liệu, chưa xác nhận hóa đơn tăng cùng tỷ lệ. [Tài liệu Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Finalized usage biểu diễn tổng lượng sử dụng đã xử lý theo giờ. Cách tổng hợp và cửa sổ tính theo hợp đồng có thể khiến số này khác phần được tính phí. Đọc được finalized usage cần quyền `usage_read`. [Tài liệu Finalized Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

Trong Usage Details, **All** có thể gồm lượng dùng không tính phí, chẳng hạn trial. Chế độ **Billable**, khi tài khoản có cung cấp, phân biệt phần liên quan đến commitment, allotment và on-demand. Khi đối chiếu hai màn hình, cần kiểm tra đang chọn cùng chế độ. [Tài liệu Usage Details](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/).

### 1.1. Viết câu hỏi trước khi mở dashboard

Câu hỏi “Datadog dùng nhiều quá phải không?” chưa xác định được phép đo. Một câu hỏi có thể kiểm chứng là:

> Trong hai giờ sau bản phát hành của `checkout-api`, estimated log bytes của organization hiện tại thay đổi bao nhiêu so với hai giờ trước đó, khi giữ cùng phạm vi dịch vụ và cùng cách tổng hợp?

Câu hỏi này đã chỉ ra sản phẩm, lớp dữ liệu, đơn vị, phạm vi và cửa sổ so sánh. Người khác có thể mở lại cùng truy vấn để kiểm tra. Nếu đổi sang indexed logs, cần lập một phép so sánh riêng vì đó là chiều sử dụng khác.

### 1.2. Lập từ điển cho từng phép đo

Trước khi dùng một metric để cảnh báo hoặc báo cáo, ghi lại các thông tin sau ngay trong mô tả dashboard hoặc notebook:

| Thuộc tính | Ví dụ cần ghi |
| --- | --- |
| Nguồn | Estimated metric hoặc sản phẩm trong nguồn Usage |
| Phạm vi | Datadog site, organization, sản phẩm, bộ lọc |
| Đơn vị | Bytes, events, spans, hosts, sessions hoặc đơn vị khác |
| Ý nghĩa mỗi điểm | Rate, số phát sinh trong khoảng, số lượng theo giờ hoặc giá trị lũy kế |
| Tổng hợp | Gộp giữa các series và gộp theo thời gian |
| Khoảng quan sát | Thời điểm bắt đầu, kết thúc, múi giờ, giờ đầy đủ cuối cùng |
| Phân rã | Những tag thực sự có trên nguồn được chọn |
| Trách nhiệm | Đội sở hữu dữ liệu và người tiếp nhận khi có bất thường |

Tên hiển thị như “Logs total” không đủ thay thế từ điển này. Hai widget cùng tên có thể một bên biểu diễn bytes/giây, bên kia biểu diễn tổng events trong ngày.

## 2. Chọn đơn vị riêng cho từng nguồn dữ liệu

Usage của nền tảng quan sát gồm nhiều chiều khác nhau. Tổng số hosts không thể cộng với GB logs; số spans không thể thay thế bytes của traces.

Một số estimated metrics thường dùng làm điểm bắt đầu:

| Nguồn | Metric | Ý nghĩa cơ bản |
| --- | --- | --- |
| Hạ tầng | `datadog.estimated_usage.hosts` | Hosts phân biệt thấy trong giờ gần nhất |
| Containers | `datadog.estimated_usage.containers` | Containers phân biệt thấy trong giờ gần nhất |
| Custom metrics | `datadog.estimated_usage.metrics.custom` | Indexed custom metrics phân biệt trong giờ gần nhất |
| Logs | `datadog.estimated_usage.logs.ingested_bytes` | Bytes logs được ingest |
| Logs | `datadog.estimated_usage.logs.ingested_events` | Events được ingest, gồm cả logs bị excluded |
| RUM | `datadog.estimated_usage.rum.sessions` | Số RUM sessions |

Tên và ý nghĩa trên được liệt kê trong [danh mục Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/). Trước khi dùng, kiểm tra metric có dữ liệu trong tài khoản và metadata của nó. Bộ lọc dùng cho log events chưa chắc dùng được cho host usage.

Đối với APM, cần tách lượng bytes ingest khỏi số spans indexed. Các estimated metrics liên quan gồm `datadog.estimated_usage.apm.ingested_bytes` và `datadog.estimated_usage.apm.indexed_spans`. Số traces hữu ích để điều tra nhưng không thay thế phép đo bytes ingest. [Tài liệu APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

### 2.1. Kiểm tra mô hình tính custom metrics của tài khoản

Không áp một giả định tính phí cho mọi organization. Datadog có mô hình Timeseries theo cardinality và mô hình Metric Name cho tổ chức chọn sử dụng, dựa trên tên metric cùng lượng datapoints. Hai nhóm SKU này loại trừ nhau. [Tài liệu Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Hệ quả khi thiết kế dashboard là phải chọn chiều phản ánh đúng mô hình đang áp dụng. Biểu đồ cardinality vẫn có thể giúp tìm tag bất thường, nhưng không tự giải thích toàn bộ hóa đơn của tổ chức dùng Metric Name pricing. Khi báo cáo, ghi mô hình đã xác nhận; nếu chưa biết thì giữ kết luận ở mức lượng dữ liệu và nguồn phát sinh.

### 2.2. Ghi rõ GB và GiB

Nếu quy đổi bytes, hãy công bố quy ước:

```text
GB  = bytes / 1 000 000 000
GiB = bytes / 1 073 741 824
```

Bài học dùng GB theo hệ thập phân cho các ví dụ số học. Khi so hai báo cáo, giữ cùng quy ước đơn vị. Một chênh lệch do quy đổi không phải bằng chứng có thêm nguồn ingest.

## 3. Phân biệt tổng hợp giữa series với tổng hợp theo thời gian

Một truy vấn có hai câu hỏi độc lập:

1. Trong cùng thời điểm, gộp các series như thế nào?
2. Trong một cửa sổ gồm nhiều thời điểm, rút ra đại lượng nào?

Datadog hướng dẫn dùng `sum` làm **space aggregator** cho estimated usage metrics, vì usage có thể được chia thành nhiều series theo tag hoặc child organization. [Hướng dẫn tổng hợp estimated usage](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Điều này không có nghĩa mọi giá trị đều nên được cộng theo thời gian. Xét ví dụ giả định đã chuẩn hóa về ba giờ đầy đủ:

| Giờ | Hosts của giờ | Log bytes phát sinh trong giờ |
| --- | ---: | ---: |
| 09:00–10:00 | 100 | 1 000 000 000 |
| 10:00–11:00 | 120 | 1 200 000 000 |
| 11:00–12:00 | 80 | 800 000 000 |

Tổng logs của ba khoảng là 3 GB vì mỗi ô bytes là phần phát sinh trong một khoảng riêng. Với hosts, `100 + 120 + 80 = 300` không phải số hosts phân biệt trong ba giờ; cùng một host có thể xuất hiện ở cả ba khoảng. Trung bình giờ là 100 hosts và đỉnh giờ là 120 hosts, mỗi đại lượng trả lời một câu hỏi khác nhau.

Trong báo cáo Usage Details, cách tổng hợp theo tháng cũng khác theo sản phẩm: ví dụ custom metrics dùng trung bình theo giờ, còn log bytes ingest được cộng theo các giờ. Không suy cách tính tháng từ một phép cộng chung cho tất cả sản phẩm. [Cách tính month-to-date usage](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/).

### 3.1. Rate, count và cumulative cần được đọc khác nhau

- **Rate**, chẳng hạn bytes/giây: muốn có tổng bytes trong khoảng phải tích hợp theo thời gian hoặc sử dụng phép chuyển đổi phù hợp mà trình truy vấn cung cấp.
- **Count theo khoảng**: có thể cộng các khoảng không chồng lấn sau khi đã kiểm tra ý nghĩa điểm dữ liệu.
- **Giá trị lũy kế từ đầu tháng**: cộng các điểm liên tiếp sẽ đếm lại phần đã tiêu thụ. Cần đọc giá trị tại mốc hoặc lấy chênh lệch giữa các mốc phù hợp.
- **Số lượng tài nguyên theo giờ**: cần chọn trung bình, đỉnh hoặc cách tổng hợp được định nghĩa cho câu hỏi đang xét.

Không tự thêm `.as_count()`, `rollup(sum, ...)` vào mọi truy vấn để ép ra một con số mong muốn. Trước hết kiểm tra type, unit, cadence, cách rollup và chuyển đổi mà nguồn đó hỗ trợ. Tiêu đề widget phải thể hiện kết quả cuối cùng, ví dụ “Estimated log bytes trong 2 giờ”, thay vì vẫn ghi bytes/giây sau khi đã tính tổng.

### 3.2. Tránh cộng hai góc nhìn của cùng dữ liệu

Nếu một bảng đã chia toàn bộ log usage theo `service`, còn bảng khác chia cùng tập dữ liệu theo `env`, hai bảng là hai góc nhìn. Không cộng tổng của chúng để ra “tổng usage”. Tương tự, cần tránh cộng tổng cấp organization với các dòng con đã nằm trong tổng đó.

Khi xuất dữ liệu để phân tích, giữ khóa gồm nguồn, organization, sản phẩm, thời gian, đơn vị và bộ chiều phân rã. Nếu trộn báo cáo theo giờ với báo cáo theo ngày mà không nhận biết phạm vi trùng nhau, dữ liệu sẽ bị đếm hai lần ngay cả khi từng file xuất riêng đều đúng.

## 4. Mở hai góc nhìn: tín hiệu sớm và usage đã xử lý

Một quy trình theo dõi hữu ích có hai góc nhìn cạnh nhau. Góc thứ nhất giúp người trực phát hiện thay đổi nhanh; góc thứ hai dùng dữ liệu đã đủ độ trễ để kiểm tra lại kết luận.

### 4.1. Xem estimated metric trong Metrics Explorer

Với một nguồn đã xác nhận tồn tại trong tài khoản:

1. Mở Metrics Explorer và chọn metric cần quan sát.
2. Bắt đầu bằng phạm vi toàn organization để biết tổng có dữ liệu.
3. Xác nhận đơn vị và ý nghĩa mỗi điểm.
4. Phân rã theo một chiều có sẵn trên metric, chẳng hạn `service` của log usage.
5. Chọn hai cửa sổ so sánh có cùng độ dài, cùng múi giờ và không chứa phần cuối chưa đầy đủ.
6. Đối chiếu với thời điểm deploy, đổi cấu hình hoặc tăng tải.

Bắt đầu rộng rồi thu hẹp giúp phân biệt “không có usage” với “bộ lọc không khớp”. Nếu biểu đồ tổng có dữ liệu nhưng sau khi thêm `team:payments` lại trống, cần kiểm tra tag của metric; chưa có cơ sở kết luận đội Payments không tạo dữ liệu.

Các truy vấn trong bài thể hiện **metric, scope và group by**. Khi đưa lên widget hoặc monitor, cần hoàn thiện cách tổng hợp thời gian theo metadata nguồn; riêng chuỗi truy vấn không xác định trọn vẹn ý nghĩa của con số trên dashboard.

### 4.2. Xem finalized usage từ nguồn Usage

Ở nơi có trình truy vấn, đổi nguồn từ **Metrics** sang **Usage**, chọn sản phẩm và các bộ lọc hoặc nhóm tag được hỗ trợ. Với finalized usage, tài liệu hiện nêu độ trễ 4–12 giờ cho nhóm Same Day và 16–24 giờ cho nhóm Next Day, tùy sản phẩm. Vì vậy, chọn cửa sổ đã đủ dữ liệu trước khi so sánh. [Cách xem và độ trễ Finalized Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

Ví dụ đang điều tra lúc 14:00, cửa sổ 12:00–14:00 có thể phù hợp để tìm tín hiệu từ estimated usage nhưng chưa phù hợp để chốt đối chiếu finalized usage. Hãy ghi “chờ dữ liệu hoàn tất” cùng thời điểm kiểm tra lại. Một điểm cuối chưa xuất hiện khác với một khoảng được đo đầy đủ và có giá trị bằng 0.

Không so tổng tháng của toàn tài khoản với một widget chỉ có `env:prod` trong một organization. Trước tiên đưa cả hai về cùng phạm vi, cùng đơn vị và cùng các giờ đã đầy đủ.

## 5. Phân tích theo từng nguồn dữ liệu

### 5.1. Logs: theo dõi bytes và events song song

Hai truy vấn khởi đầu:

```text
sum:datadog.estimated_usage.logs.ingested_bytes{*} by {service}
sum:datadog.estimated_usage.logs.ingested_events{*} by {service}
```

Dùng chúng trên cùng cửa sổ giúp đặt giả thuyết:

| Hiện tượng | Hướng điều tra |
| --- | --- |
| Bytes và events cùng tăng | Tải tăng, log level thay đổi, vòng lặp lỗi hoặc gửi trùng |
| Bytes tăng, events ổn định | Payload mỗi log lớn hơn, thêm stack trace hoặc trường dữ liệu dài |
| Tổng ingest ổn định, phần ước tính indexed tăng | Thay đổi routing hoặc exclusion có thể làm nhiều log được giữ lại |
| Một dịch vụ giảm, nhóm chưa rõ service tăng | Có thể mất định danh khi đổi pipeline hoặc format |
| Usage giảm đột ngột cùng lúc lỗi thu thập tăng | Cần kiểm tra pipeline; chưa thể coi là tối ưu thành công |

Đây là các giả thuyết, không phải kết luận chỉ từ hình dạng biểu đồ. Chẳng hạn bytes/event tăng có thể do một nhóm lỗi hiếm tạo stack trace rất dài; cần xem pattern và các log đại diện của đúng khoảng đó.

Log usage metrics có các tag `service`, `datadog_index`, `datadog_is_excluded`; metric ingested events còn có `status`. Giá trị `N/A` ở trường routing/exclusion cho biết logs đã ingest nhưng không khớp tiêu chí để định tuyến rõ vào index, không nên tự đổi thành nhãn “đã loại bỏ”. [Tài liệu Logs Usage Metrics](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/).

Để quan sát phần ước tính indexed theo hướng dẫn của Datadog, có thể bắt đầu với:

```text
sum:datadog.estimated_usage.logs.ingested_events{datadog_is_excluded:false} by {service,datadog_index}
```

Tài liệu hướng dẫn kết hợp bộ lọc này với cumulative evaluation window để theo dõi số lượng từ đầu tháng. Cần cấu hình cửa sổ trên monitor, không hiểu một biểu đồ time series thông thường là đã tự trở thành tổng tháng. [Hướng dẫn giám sát indexed logs từ đầu tháng](https://docs.datadoghq.com/logs/guide/best-practices-for-log-management/#alert-on-indexed-logs-volume-since-the-beginning-of-the-month).

Khi cần đối chiếu chi tiết, bảng **Logs Usage by Index** trong Usage Details tách indexed logs theo tên index và retention, đồng thời phân biệt live logs với rehydrated logs. [Tài liệu Logs Usage by Index](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/#logs-usage-by-index).

Một thay đổi retention hoặc rehydration có thể là đầu mối riêng cần xem xét. Không lấy “bytes ingest giảm” làm bằng chứng mọi chiều sử dụng của Logs đều giảm.

### 5.2. APM: tách nguồn phát span và nguồn quyết định sampling

Các truy vấn khởi đầu:

```text
sum:datadog.estimated_usage.apm.ingested_bytes{*} by {service,env}
sum:datadog.estimated_usage.apm.indexed_spans{*} by {service,env}
```

Với ingested bytes, các chiều `service`, `env`, `sampling_service` và `ingestion_reason` giúp điều tra nguồn tăng. `sampling_service` quy bytes về dịch vụ quyết định sampling. Nếu A quyết định giữ trace rồi gọi B và C, bytes của cả chuỗi có thể được quy về `sampling_service:A`. [Giải thích APM usage và sampling service](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Vì vậy, cần dùng hai câu hỏi riêng:

- **Theo `service`**: thành phần nào đóng góp dữ liệu span?
- **Theo `sampling_service`**: quyết định sampling ở đâu kéo theo lượng ingest của trace?

Hai phân rã này mô tả cùng tập bytes theo hai cách. Không cộng chúng với nhau. Trong một hệ thống nhiều dịch vụ, thay đổi sampling ở điểm đầu vào có thể kéo theo dữ liệu của nhiều dịch vụ phía sau.

Tiếp tục so với request rate, lỗi, độ trễ và bản phát hành liên quan. Nếu bytes tăng mà lượng request không tăng, kiểm tra mức instrumentation, số spans trên mỗi request và cấu hình thu thập. Nếu chỉ indexed spans tăng, kiểm tra chính sách retention/indexing tương ứng. Tài liệu APM phân biệt Ingestion Control cho phần ingest và Retention Filters cho phần indexed. [Tài liệu APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Sau khi giảm lượng dữ liệu bằng thay đổi cấu hình được phê duyệt, cần kiểm tra vẫn tìm được trace lỗi và trace chậm quan trọng. Biểu đồ usage chỉ xác nhận lượng thu thập; giá trị điều tra cần được kiểm chứng qua tình huống vận hành.

### 5.3. Custom metrics: tìm tên metric và tag gây tăng

Bắt đầu từ nhóm metric đóng góp lớn, rồi xem tag của từng tên metric. Datadog cung cấp Top Custom Metrics và Custom Metrics Tags Cardinality Explorer để tìm nguồn đóng góp và tag có cardinality tăng. [Hướng dẫn quản trị Custom Metrics](https://docs.datadoghq.com/metrics/guide/custom_metrics_governance/).

Ví dụ giả định: `checkout.request.duration` trước đây có các chiều `env`, `service`, `status_class`. Một bản phát hành thêm `request_id` với giá trị mới cho gần như mỗi request. Request rate có thể không đổi nhưng số tổ hợp tag tăng mạnh. Đây là đầu mối để xem lại thiết kế telemetry, đặc biệt khi tài khoản dùng mô hình Timeseries.

Lập bảng điều tra cho các tên metric nổi bật:

| Tên metric | Thay đổi được quan sát | Đội sở hữu | Câu hỏi tiếp theo |
| --- | --- | --- | --- |
| `checkout.request.duration` | Tăng nhiều giá trị tag | Payments | Tag mới có cần để truy vấn metric không? |
| `inventory.queue.depth` | Tăng nguồn gửi sau mở rộng worker | Inventory | Số instance tăng có đúng kế hoạch không? |
| `batch.job.duration` | Xuất hiện nhiều tên metric có hậu tố thay đổi | Data | Giá trị động có đang được ghép vào tên không? |

Với Metrics without Limits, ingestion và indexing được tách riêng; cấu hình tag quyết định những chiều còn truy vấn được. Vì thế, khi đánh giá kết quả, theo dõi cả chiều ingest và indexed phù hợp; giảm indexed không đồng nghĩa ứng dụng đã ngừng gửi dữ liệu. [Tài liệu Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Việc chọn giữ hay bỏ tag cần bám câu hỏi vận hành. Nếu `region` được dùng để tìm lỗi chỉ xảy ra ở một vùng, bỏ tag này chỉ để làm đường usage thấp xuống có thể làm mất khả năng điều tra. Ghi lại các dashboard, monitor và SLO phụ thuộc trước khi thay đổi.

### 5.4. Hạ tầng và containers: so với inventory cùng thời điểm

Với host hoặc container usage, đối chiếu lịch autoscaling, thay instance, mở rộng cluster và các môi trường tạm. Hãy hỏi “tài nguyên nào được quan sát trong giờ này?” trước khi hỏi “có bao nhiêu tài nguyên trong tháng?”. Snapshot số lượng hiện tại không đủ để tái tạo toàn bộ lịch sử tháng.

Một host chạy nhiều dịch vụ cũng tạo bài toán phân bổ nội bộ. Nếu nhiều đội cùng dùng tài nguyên đó, tag của host chưa tự định nghĩa được cách chia chi phí công bằng. Đội nền tảng cần thống nhất quy tắc, chẳng hạn theo phần tài nguyên được cấp hoặc một tỷ lệ quản trị đã chấp nhận, rồi ghi rõ đó là phương pháp nội bộ.

### 5.5. RUM và các nguồn khác: giữ đúng chiều sử dụng

Một RUM session là hành trình sử dụng có thể chứa nhiều page views và telemetry liên quan. Số sessions không phải số người dùng phân biệt hoặc số request backend. [Tài liệu định nghĩa RUM session](https://docs.datadoghq.com/account_management/billing/rum/).

Khi RUM usage tăng, đối chiếu lượng truy cập, thay đổi SDK, phạm vi ứng dụng và cấu hình thu thập. Với Session Replay, Synthetic tests, Database Monitoring hoặc các sản phẩm khác, bổ sung từng chiều vào từ điển usage sau khi kiểm tra tên nguồn, đơn vị và điều kiện áp dụng của sản phẩm trong tài khoản.

Giữ mỗi chiều trên biểu đồ riêng. Một luồng dữ liệu có thể đi qua nhiều chức năng quan sát; các chiều tương ứng có thể cùng tăng mà không phải lỗi đếm trùng. Cần phân biệt “đếm lại cùng một báo cáo” với “nhiều sản phẩm thực hiện công việc khác nhau trên cùng dữ liệu”.

## 6. Gắn lượng sử dụng với đội chịu trách nhiệm

Chọn các chiều ổn định như `team`, `service`, `env` hoặc `cost_center` theo nhu cầu tổ chức. Không mặc định mọi tag trong log, span hoặc host đều có trên mọi usage metric.

Usage Attribution cho phép cấu hình tối đa ba tag keys và không hỗ trợ mọi loại sản phẩm. Sau khi cấu hình, báo cáo đầu tiên có độ trễ; tài liệu nêu 24 giờ. [Tài liệu Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

Trước khi đưa một chiều vào báo cáo quản trị:

1. Kiểm tra sản phẩm có hỗ trợ phân bổ theo chiều đó không.
2. Kiểm tra tag đã được gắn tại nguồn phù hợp.
3. Kiểm tra báo cáo hoặc series thực sự có các giá trị mong đợi.
4. Giữ lại phần chưa phân bổ được để xử lý chất lượng dữ liệu.

Ví dụ giả định với một chiều đã phân bổ không chồng lấn:

| Nhóm | Usage trong khoảng |
| --- | ---: |
| `team:payments` | 40 GB |
| `team:catalog` | 25 GB |
| `team:platform` | 20 GB |
| Chưa phân bổ được | 15 GB |
| Tổng | 100 GB |

Nếu bỏ dòng chưa phân bổ, dashboard chỉ còn 85 GB và tạo cảm giác tổng usage đã thấp hơn. Tỷ lệ có owner trong ví dụ là `85 / 100 = 85%`; đây là chỉ số quản trị nội bộ được định nghĩa cho đúng chiều và phạm vi của bảng.

Usage Attribution phân biệt tài nguyên không có tag, tag có giá trị rỗng và tag được gán nhiều giá trị. Khi đổi tag cấu hình, báo cáo cũ giữ tag cũ; thay đổi giữa tháng có thể tạo báo cáo từng phần tháng. [Cách diễn giải và thay đổi tag trong Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/#interpreting-the-data).

Không tách một dòng có nhiều giá trị tag thành nhiều dòng rồi gán toàn bộ usage cho từng giá trị nếu chưa có quy tắc phân bổ. Cách đó có thể khiến tổng theo đội vượt tổng thật. Nếu một nguồn không thể phân bổ rõ, để nó trong nhóm dùng chung cùng phương pháp xử lý đã công bố.

## 7. Thiết kế dashboard dẫn được tới nguồn phát sinh

Một dashboard usage cần giúp người xem đi từ phát hiện tới giải thích. Có thể tổ chức thành các nhóm sau:

| Nhóm widget | Nội dung | Mục đích |
| --- | --- | --- |
| Phạm vi và độ mới | Organization, thời gian, lớp dữ liệu, giờ đầy đủ cuối cùng | Biết đang quan sát phần nào và dữ liệu đã đủ chưa |
| Tổng theo sản phẩm | Logs bytes, indexed log events, APM bytes, indexed spans, custom metrics, hosts | Phát hiện chiều sử dụng thay đổi |
| Xu hướng | So cùng giờ, cùng ngày trong tuần, có mốc deploy | Tách thay đổi có kế hoạch khỏi lệch bất thường |
| Nguồn đóng góp | Các service hoặc team nổi bật, phần chưa phân bổ | Đưa điều tra tới đúng owner |
| Hiệu suất thu thập | Bytes/request hoặc events/request theo phạm vi đã định nghĩa | Xem lượng telemetry có tăng nhanh hơn công việc thực tế không |
| Lối điều tra | Link sang logs, trace, metric catalog, bản phát hành | Mở bằng chứng trong cùng khoảng thời gian |

Giữ đơn vị trên từng trục và tiêu đề. Nếu xếp nhiều sản phẩm cạnh nhau, dùng các widget riêng; tránh một trục chung mang tên “usage” nhưng chứa đồng thời hosts, GB và sessions.

### 7.1. So sánh có ngữ cảnh

So hai cửa sổ bằng độ dài là cần thiết nhưng chưa đủ. Cần kiểm tra cả đặc điểm tải: giờ cao điểm, ngày làm việc, batch định kỳ hoặc sự kiện kinh doanh. Một batch chạy lúc 02:00 có thể làm logs tăng mỗi ngày và không xuất hiện trong cửa sổ 01:00.

Ví dụ, một lượng log tăng 60% cùng với request tăng 60% có ý nghĩa khác lượng log tăng 60% trong lúc request ổn định. Dùng chỉ số bổ sung:

```text
Log bytes trên request = tổng log bytes / tổng request
Log events trên request = tổng log events / tổng request
```

Chỉ tính khi tử số và mẫu số có cùng service, môi trường và cửa sổ đã đầy đủ. Mẫu số phải đến từ phép đếm request thích hợp. Nếu không có request hoặc mẫu số bằng 0, hiển thị “không xác định” thay vì tự tạo ra một tỷ lệ có vẻ hợp lệ.

Không đặt mục tiêu mọi tỷ lệ phải luôn giảm. Khi thêm telemetry cần thiết để điều tra lỗi, tỷ lệ tăng có thể được chấp nhận nếu đã có owner, mục đích và mức tăng dự kiến.

### 7.2. Theo dõi chất lượng của chính dữ liệu usage

Dashboard nên cho thấy cả những điều chưa biết: series bị mất, nguồn mới chưa có owner hoặc khoảng finalized chưa đủ độ trễ. Không biến dữ liệu thiếu thành 0 chỉ để biểu đồ liên tục. Nếu định danh service bị mất sau một thay đổi pipeline, phần chưa phân bổ cần tăng lên và thu hút điều tra thay vì biến mất khỏi báo cáo.

## 8. Đặt cảnh báo để có hành động cụ thể

Chọn loại cảnh báo theo câu hỏi và độ trễ chấp nhận được:

| Mục đích | Tín hiệu cần theo dõi | Hành động khi nhận cảnh báo |
| --- | --- | --- |
| Phát hiện sau deploy | Estimated usage tăng ngoài mức dự kiến | Mở service, deploy và dữ liệu đại diện |
| Phát hiện mất thu thập | Usage giảm cùng dấu hiệu pipeline lỗi | Kiểm tra Agent, collector, network và trạng thái gửi |
| Kiểm tra lượng dùng đã xử lý | Finalized usage lệch kế hoạch | Đối chiếu các giờ đầy đủ và owner |
| Theo dõi tích lũy | Chiều có phép cộng phù hợp từ đầu kỳ | Kiểm tra tốc độ tiêu thụ và dự báo trong kỳ |
| Cải thiện phân bổ | Phần chưa có owner tăng | Kiểm tra tag và nguồn mới |

Với finalized usage, Datadog có monitor nguồn **Usage** và các lựa chọn **Usage Threshold**, **Usage Change**. Cấu hình sản phẩm, scope, group by và điều kiện dựa trên câu hỏi quản trị đã chọn. [Tài liệu tạo Usage Monitor](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/#create-a-usage-monitor).

### 8.1. Kết hợp mức tăng tuyệt đối với phần trăm

Ví dụ giả định:

- Dịch vụ A tăng từ 10 lên 40 GB/ngày: tăng 300%, thêm 30 GB.
- Dịch vụ B tăng từ 400 lên 1 000 GB/ngày: tăng 150%, thêm 600 GB.

Chỉ xếp theo phần trăm có thể làm A nổi bật hơn B dù phần tăng tuyệt đối của B lớn hơn nhiều. Chỉ dùng ngưỡng tuyệt đối lại có thể bỏ qua một nguồn mới tăng rất nhanh. Khi định nghĩa quy tắc, ghi rõ baseline tối thiểu, mức tăng tuyệt đối, phần trăm, thời gian duy trì và cửa sổ quan sát.

Các con số trên minh họa cách đọc, không phải ngưỡng mặc định cho hệ thống khác. Một nguồn có tính chu kỳ mạnh cần baseline phù hợp với lịch của nó.

### 8.2. Nội dung thông báo phải dẫn tới điều tra

Một thông báo hữu ích có thể theo mẫu:

```text
Nguồn: estimated log ingest
Phạm vi: organization hiện tại, service checkout-api
Đơn vị và cửa sổ: tổng GB trong hai giờ đầy đủ
So sánh: cùng khoảng tham chiếu đã chọn
Mức thay đổi: số tuyệt đối và phần trăm
Bối cảnh: bản phát hành hoặc đổi cấu hình gần nhất
Owner: đội phụ trách service
Liên kết: dashboard, log patterns và lịch deploy cùng khoảng thời gian
Bước tiếp: kiểm tra event count, bytes/event và nguồn gửi trùng
```

Monitor usage là tín hiệu để hành động. Bản thân cảnh báo không tạo một hạn mức chi tiêu cứng, cũng không xác nhận mọi biện pháp giảm thu thập đều thích hợp. Nếu cần điều chỉnh sampling, indexing hoặc retention, thực hiện theo quy trình thay đổi của đội và kiểm tra tác động đến khả năng điều tra.

## 9. Tình huống: log bytes tăng sau bản phát hành

Giả sử hai cửa sổ đều dài hai giờ, cùng organization, cùng `checkout-api` trong production, và số liệu đã được chuyển về tổng của từng cửa sổ:

| Phép đo | Trước deploy | Sau deploy |
| --- | ---: | ---: |
| Requests | 5 000 000 | 5 000 000 |
| Ingested log events | 10 000 000 | 10 000 000 |
| Ingested log bytes | 20 GB | 50 GB |
| Ước tính indexed log events | 2 000 000 | 2 000 000 |
| APM ingested bytes | 30 GB | 30 GB |

### Bước 1: xác nhận thay đổi nằm ở chiều nào

Log bytes tăng 30 GB, tương đương 150%. Request và log event count không đổi. APM bytes và phần ước tính indexed events cũng không đổi trong bảng này.

Không thể kết luận “mọi dữ liệu Datadog tăng 150%”. Kết luận ban đầu chỉ là lượng bytes logs ingest của phạm vi đã chọn tăng 150%.

### Bước 2: tính các tỷ lệ hỗ trợ giả thuyết

Theo quy ước GB thập phân:

```text
Trước deploy:
20 000 000 000 bytes / 10 000 000 events = 2 000 bytes/event
20 000 000 000 bytes / 5 000 000 requests = 4 000 bytes/request

Sau deploy:
50 000 000 000 bytes / 10 000 000 events = 5 000 bytes/event
50 000 000 000 bytes / 5 000 000 requests = 10 000 bytes/request
```

Số events/request vẫn bằng 2. Mẫu hình nghiêng về payload logs lớn hơn, thay vì tăng số events cho mỗi request. Đây là suy luận từ số liệu giả định; cần kiểm tra logs thật để xác nhận nguyên nhân.

### Bước 3: tìm bằng chứng ở nguồn

Mở các pattern và log đại diện trong cửa sổ sau deploy. So với trước deploy để tìm trường mới, nội dung dài, stack trace hoặc payload được lặp lại. Đồng thời kiểm tra thay đổi cấu hình gửi dữ liệu để loại trừ các đầu mối khác.

Nếu phát hiện một trường debug chứa phản hồi rất dài vừa được thêm, ghi lại số lượng log mang trường đó và phần đóng góp dự kiến. Chỉ thời điểm trùng deploy chưa đủ chứng minh deploy là nguyên nhân; sự khác biệt trong nội dung và đường thu thập mới củng cố kết luận.

### Bước 4: đối chiếu lại khi dữ liệu đủ

Sau khi finalized usage của các giờ liên quan đã sẵn sàng, kiểm tra tổng cùng sản phẩm và phạm vi. Nếu có khác biệt đáng kể, rà lại cửa sổ, đơn vị, bộ lọc và giờ còn thiếu trước khi đưa ra một “hệ số hiệu chỉnh” tùy ý cho estimated usage.

Sau đó mới kiểm tra billable usage và chiều tính phí liên quan. Phần tăng 30 GB trong ví dụ chưa đủ để quy thành một khoản tiền nếu chưa biết allotment, commitment, hợp đồng và cách tính của tài khoản.

### Bước 5: đánh giá thay đổi sau xử lý

Giả sử đội sửa logging và bytes/event giảm trở lại. Kiểm tra đồng thời các logs quan trọng vẫn còn, monitor lỗi vẫn hoạt động và có thể điều tra một request chậm. Ghi riêng hai kết quả: lượng dữ liệu giảm bao nhiêu và khả năng điều tra đã được xác nhận như thế nào.

## 10. Đối soát usage với chi phí theo trình tự

Khi hai màn hình cho số khác nhau, thực hiện theo thứ tự sau:

1. **Phạm vi**: cùng site, organization hoặc tập child organizations, sản phẩm và bộ lọc chưa?
2. **Lớp dữ liệu**: estimated, finalized, All hay Billable?
3. **Đơn vị**: bytes, GB, events, spans hay một đại lượng tài nguyên?
4. **Thời gian**: cùng múi giờ, cùng các giờ đầy đủ và cùng kỳ chưa?
5. **Tổng hợp**: đang so tổng, trung bình, đỉnh hay lũy kế?
6. **Tính mới**: sản phẩm đã qua độ trễ xử lý tương ứng chưa?
7. **Cách tính phí**: hợp đồng quy định aggregation, allotment và commitment như thế nào?

Chỉ sau khi làm rõ các điểm trên mới cần điều tra tiếp một sai khác chưa giải thích được. Hồ sơ đối soát nên có truy vấn hoặc bộ lọc, ảnh chụp hoặc bản xuất, thời điểm lấy dữ liệu và câu hỏi cụ thể còn mở. Như vậy đội phụ trách tài khoản có thể tái hiện cùng phép so sánh.

Bill Overview có các bộ lọc theo sản phẩm, billing dimension, sub-organization và kỳ. Trang này đặt cost và usage cạnh nhau; **Projected total** là ước tính đến cuối tháng nếu mẫu sử dụng hiện tại tiếp diễn. [Tài liệu Bill Overview](https://docs.datadoghq.com/account_management/plan_and_usage/bill_overview/).

Dự báo đó cần được đọc cùng lịch thay đổi đã biết. Ví dụ batch chạy một lần trong tháng có thể tạo một đợt usage lớn nhưng không lặp lại hằng ngày. Ngược lại, một nguồn mới chỉ chạy vài giờ có thể chưa đại diện đầy đủ cho cả tháng. Ghi rõ giả định nào của dự báo có thể thay đổi khi đội triển khai kế hoạch tiếp theo.

Không lấy toàn bộ estimated bytes nhân với một đơn giá công khai rồi gọi đó là số tiền phải trả. Báo cáo lượng sử dụng có thể hoàn thành trước báo cáo tác động tài chính; ghi riêng mức đã xác nhận và phần còn chờ đối soát.

## 11. Bài thực hành và đầu ra cần đạt

Chọn hai nguồn dữ liệu thực sự có trong môi trường học, chẳng hạn Logs và APM. Nếu chưa có tài khoản, dùng bảng giả định ở mục 9 và ghi rõ đây là thực hành số học, không phải dữ liệu sản xuất.

### 11.1. Thực hành quan sát

1. Ghi tên organization, múi giờ, sản phẩm và lớp usage sẽ xem.
2. Chọn một phép đo chính cho mỗi nguồn; mô tả đơn vị và ý nghĩa mỗi điểm.
3. Tạo biểu đồ tổng trước, rồi phân rã theo chiều có dữ liệu.
4. Chọn hai cửa sổ đủ dữ liệu để so sánh, giữ cùng cách tổng hợp.
5. Ghi ba nguồn đóng góp lớn nhất và phần chưa phân bổ được nếu có.
6. Mở một nguồn đóng góp lớn, nối với request rate, lỗi, độ trễ hoặc lịch deploy.
7. Chọn một cửa sổ cũ hơn đã đủ độ trễ để đối chiếu với finalized usage.
8. Viết đề xuất cảnh báo gồm điều kiện, baseline, owner và bước điều tra.

Mục tiêu của bài thực hành là đọc và giải thích usage. Không cần thay đổi sampling, retention hay dừng thu thập để hoàn thành bài.

### 11.2. Ghi kết quả theo mẫu

```text
Câu hỏi điều tra:
Sản phẩm và lớp usage:
Organization / scope:
Đơn vị và phép tổng hợp:
Cửa sổ hiện tại / cửa sổ tham chiếu:
Các giờ chưa đầy đủ hoặc dữ liệu còn thiếu:
Mức thay đổi tuyệt đối / phần trăm:
Nguồn đóng góp chính:
Phần chưa có owner:
Bằng chứng liên quan từ logs, metrics, traces hoặc deploy:
Giả thuyết đang xét:
Điều đã xác nhận:
Điều còn chờ finalized hoặc billable usage:
Owner và thời điểm kiểm tra tiếp:
```

Một kết quả đạt yêu cầu giúp người khác mở lại cùng phạm vi và hiểu vì sao kết luận được đưa ra. Ví dụ: “Estimated log bytes của checkout-api tăng 150% trên hai cửa sổ hai giờ; log events và requests ổn định; bytes/event tăng từ 2 000 lên 5 000; đang kiểm tra trường debug mới và chờ đối chiếu finalized usage”.

Duy trì thói quen này trong vận hành: người trực xem tín hiệu sớm khi có bất thường, đội sở hữu giải thích nguồn tăng, còn người quản trị đối soát usage với kỳ tính phí. Mỗi quyết định giảm dữ liệu cần gắn với mục đích quan sát để chi phí và khả năng điều tra được đánh giá cùng nhau.