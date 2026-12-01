# Thiết kế hành vi khi nguồn giám sát không khả dụng

Một hệ thống giám sát chỉ có ích khi dữ liệu của nó đến đúng lúc, đủ phạm vi và có thể diễn giải chính xác. Khi exporter dừng hoạt động, scrape thất bại, pipeline telemetry bị nghẽn hoặc dữ liệu đến quá muộn, dashboard có thể trống trong khi dịch vụ vẫn đang chạy hoặc đang gặp sự cố nghiêm trọng. Nếu coi dữ liệu bị thiếu là giá trị 0, hệ thống có thể kết luận sai rằng dịch vụ không có lỗi, không có tải hoặc đã phục hồi.

Thiết kế cảnh báo cần xác định rõ cách xử lý khi nguồn giám sát không khả dụng. Trạng thái này phải được nhận diện như một vấn đề riêng, có mức độ và đội sở hữu phù hợp. Người trực cần biết điều gì đang được quan sát, điều gì không thể xác minh, phạm vi dữ liệu bị mất và cách kiểm tra sức khỏe dịch vụ bằng nguồn khác.

Sau bài học này, bạn có thể:

- Phân biệt dữ liệu bằng 0, dữ liệu bị thiếu, dữ liệu cũ, dữ liệu đến trễ và dữ liệu không hợp lệ.
- Nhận diện các điểm hỏng từ exporter, scrape, collector, transport, storage đến rule evaluation và notification.
- Thiết kế tín hiệu freshness, completeness, availability và heartbeat cho nguồn giám sát.
- Xây dựng hành vi cảnh báo an toàn khi dữ liệu không có hoặc không đáng tin cậy.
- Tách cảnh báo sức khỏe dịch vụ khỏi cảnh báo sức khỏe hệ thống quan sát.
- Kiểm thử tình huống mất nguồn, mất pipeline, mất traffic và mất đường gửi notification.

## 1. Vì sao nguồn giám sát không khả dụng là một rủi ro riêng?

Giả sử dịch vụ checkout xuất metrics về số request thành công và thất bại. Nếu exporter ngừng hoạt động, truy vấn tỷ lệ lỗi có thể không trả về kết quả. Một dashboard có thể hiển thị khoảng trống; một rule có thể chuyển sang trạng thái không có dữ liệu hoặc không tạo alert instance. Người trực không thể kết luận rằng tỷ lệ lỗi bằng 0.

Có hai câu hỏi khác nhau:

1. **Dịch vụ có đang hoạt động đúng không?** Đây là sức khỏe của hệ thống được giám sát.
2. **Chúng ta có còn quan sát được dịch vụ một cách đáng tin cậy không?** Đây là sức khỏe của nguồn dữ liệu và hệ thống giám sát.

Hai câu hỏi này cần những tín hiệu và quy tắc riêng. Dịch vụ có thể khỏe nhưng telemetry bị mất; telemetry có thể đầy đủ nhưng dịch vụ đang lỗi. Cũng có thể cả hai cùng hỏng.

~~~mermaid
flowchart TD
    A["Dịch vụ được giám sát"] --> B["Exporter / instrumentation"]
    B --> C["Scrape hoặc collector"]
    C --> D["Transport / remote write"]
    D --> E["Storage và query"]
    E --> F["Rule evaluation"]
    F --> G["Alert manager"]
    G --> H["Notification receiver"]
    I["Health checks độc lập"] --> J["Giám sát sức khỏe telemetry"]
    B -.-> J
    C -.-> J
    D -.-> J
    E -.-> J
    G -.-> J
    H -.-> J
~~~

Một hệ thống giám sát có nhiều chặng. Nếu chỉ kiểm tra exporter, ta có thể bỏ sót lỗi remote write, storage, rule evaluation hoặc notification. Nếu chỉ kiểm tra đường gửi notification, ta không biết dữ liệu có đến từ nguồn đúng và đủ hay không.

## 2. Phân biệt các trạng thái dữ liệu

Không nên gộp mọi tình huống bất thường thành một khái niệm “no data”. Mỗi trạng thái có ý nghĩa và hành động khác nhau.

| Trạng thái | Ý nghĩa | Ví dụ | Cách diễn giải |
|---|---|---|---|
| Giá trị bằng 0 (zero) | Có mẫu hợp lệ và giá trị đo thực sự bằng 0. | Bộ đếm lỗi có tốc độ tăng bằng 0 trong cửa sổ đo. | Có thể là trạng thái bình thường, nếu phép đo và nguồn vẫn khỏe. |
| Không có mẫu (missing) | Không nhận được mẫu phù hợp trong khoảng cần quan sát. | Metric biến mất hoặc scrape không tạo được mẫu. | Không thể kết luận giá trị là 0. |
| Dữ liệu cũ (stale) | Có dữ liệu nhưng timestamp hoặc giá trị cập nhật gần nhất đã quá cũ. | Heartbeat vẫn mang timestamp từ 20 phút trước. | Nguồn có thể đã dừng hoặc pipeline đang giữ dữ liệu cũ. |
| Dữ liệu đến trễ (late) | Mẫu có thể hợp lệ nhưng đến sau thời điểm cần dùng. | Batch job gửi số liệu của giờ trước sau 30 phút. | Cần xét event time, ingest time và độ trễ cho phép. |
| Dữ liệu không hợp lệ (invalid) | Mẫu vi phạm kiểu, miền giá trị hoặc quy tắc chất lượng. | Latency âm, timestamp sai đơn vị, nhãn bắt buộc bị thiếu. | Không nên đưa vào tính SLI cho đến khi được xử lý. |
| Dữ liệu không đầy đủ (incomplete) | Chỉ một phần target, region, partition hoặc sự kiện được ghi nhận. | 2 trong 5 cluster không gửi telemetry. | Số liệu tổng hợp có thể làm nhẹ mức độ nghiêm trọng. |
| Dữ liệu không nhất quán (inconsistent) | Các nguồn hoặc chiều dữ liệu mâu thuẫn nhau. | Gateway ghi nhận request nhưng application không có trace tương ứng. | Cần kiểm tra ranh giới đo và pipeline trước khi kết luận. |

**Thiếu dữ liệu không phải là số 0.** Phép đo tỷ lệ lỗi có mẫu số bằng 0 cũng khác với phép đo không có mẫu. Trong trường hợp không có request, tỷ lệ lỗi có thể không xác định; hệ thống cần một tín hiệu riêng để xác định vì sao không có traffic và liệu điều đó có bình thường hay không.

### Những chiều chất lượng dữ liệu cần theo dõi

- **Availability:** nguồn hoặc target có thể được truy cập và lấy dữ liệu không?
- **Freshness:** mẫu mới nhất có nằm trong giới hạn thời gian cho phép không?
- **Completeness:** có đủ target, partition, region hoặc mẫu kỳ vọng không?
- **Validity:** giá trị, kiểu dữ liệu, timestamp và labels có hợp lệ không?
- **Consistency:** các nguồn liên quan có thể đối chiếu và giải thích được chênh lệch không?
- **Continuity:** dữ liệu có bị đứt quãng, reset hoặc mất đoạn không?

Không phải mọi metric đều cần tất cả các phép kiểm tra. Hãy chọn chiều chất lượng dựa trên cách metric được tạo và cách nó được dùng trong quyết định cảnh báo.

## 3. Các điểm hỏng trong đường truyền telemetry

Một nguồn giám sát có thể không khả dụng vì nhiều nguyên nhân. Phân loại theo chặng giúp chọn cách phát hiện và đội xử lý phù hợp.

| Chặng | Tình huống hỏng | Dấu hiệu có thể quan sát | Hướng kiểm tra |
|---|---|---|---|
| Ứng dụng / instrumentation | Metric không được cập nhật, endpoint metrics lỗi hoặc instrumentation bị loại bỏ sau deployment. | Heartbeat cũ, metric biến mất, số mẫu giảm đột ngột. | Kiểm tra ứng dụng, endpoint và thay đổi phiên bản. |
| Exporter / agent | Process chết, bị treo, hết tài nguyên hoặc mất quyền truy cập. | Target scrape thất bại, exporter không phản hồi. | Kiểm tra process, logs, tài nguyên và kết nối. |
| Service discovery | Target bị loại khỏi danh sách hoặc nhãn discovery thay đổi. | Số target giảm hoặc chuỗi up biến mất. | Đối chiếu inventory kỳ vọng với target đang được phát hiện. |
| Scrape / collector | Timeout, lỗi xác thực, cấu hình sai hoặc collector quá tải. | up bằng 0, scrape duration tăng, lỗi collector. | Kiểm tra scrape config, timeout, credentials và tải collector. |
| Transport / remote write | Mạng gián đoạn, queue gửi dữ liệu đầy hoặc endpoint nhận từ chối. | Samples bị dropped, retry tăng, remote write backlog tăng. | Kiểm tra mạng, queue, quota và dịch vụ nhận. |
| Storage / query | Storage không ghi được, query timeout hoặc dữ liệu chưa được index. | Ghi lỗi, query trả chậm, khoảng trống trong dữ liệu. | Kiểm tra dung lượng, compaction, retention và trạng thái query. |
| Rule evaluation | Scheduler chậm, rule lỗi hoặc evaluation bị bỏ qua. | Thời điểm đánh giá trễ, rule error, alert không cập nhật. | Kiểm tra lịch đánh giá, logs và độ trễ query. |
| Alert manager / receiver | Alert không được chuyển tiếp hoặc tích hợp đích lỗi. | Notification delivery error, retry hoặc queue gửi tăng. | Kiểm tra route, receiver, credentials và xác nhận nhận tin. |

Một target scrape thành công chỉ chứng minh rằng hệ thống lấy được dữ liệu từ endpoint tại thời điểm đó. Nó không chứng minh dữ liệu nghiệp vụ đúng, đầy đủ hoặc phản ánh được trải nghiệm người dùng. Tương tự, query chạy thành công không chứng minh toàn bộ partition đã được ghi nhận.

## 4. Thiết kế trạng thái khi không quan sát được

Nên biểu diễn rõ sự khác nhau giữa trạng thái dịch vụ và trạng thái quan sát. Một mô hình đơn giản:

| Trạng thái quan sát | Ý nghĩa | Cách trình bày / phản ứng |
|---|---|---|
| Healthy | Nguồn đang cập nhật trong giới hạn, độ phủ đủ và dữ liệu hợp lệ. | Cho phép diễn giải SLI và alert dựa trên nguồn đó. |
| Degraded | Một phần nguồn hoặc dữ liệu bị trễ, thiếu hoặc suy giảm chất lượng. | Nêu phạm vi thiếu; giảm mức tin cậy của số liệu tổng hợp; mở cảnh báo theo mức ảnh hưởng. |
| Unavailable | Không lấy được dữ liệu từ nguồn quan trọng hoặc đường truyền đã dừng. | Tạo alert riêng cho telemetry; thông báo rằng sức khỏe dịch vụ chưa thể xác minh từ nguồn này. |
| Unknown | Không đủ bằng chứng để xác định nguồn khỏe hay hỏng. | Không hiển thị như Healthy; yêu cầu kiểm tra nguồn hoặc đối chiếu bằng phương pháp độc lập. |

Không nên chuyển trạng thái dịch vụ thành “healthy” chỉ vì không có alert firing. Khi nguồn dữ liệu mất, trạng thái đúng có thể là “unknown / unobservable”. Đây là một khác biệt quan trọng trong dashboard, báo cáo SLO và thông báo cho người trực.

### Xác định hành vi theo mức độ quan trọng

Không phải nguồn nào mất cũng cần đánh thức người trực. Hãy xác định:

- Nguồn có phục vụ SLI/SLO quan trọng hay chỉ phục vụ một dashboard phụ?
- Có nguồn thay thế đủ độc lập và đáng tin không?
- Dữ liệu mất trong bao lâu thì quyết định vận hành bị ảnh hưởng?
- Phạm vi mất dữ liệu là một target, một cluster, một region hay toàn hệ thống?
- Có thể phục hồi dữ liệu sau đó hay đã mất vĩnh viễn?
- Đội nào sở hữu nguồn, pipeline và hệ thống cảnh báo?

Ví dụ, mất một exporter phụ trong staging có thể tạo ticket. Mất telemetry của SLI checkout production trên toàn bộ region có thể cần page đội observability vì đội checkout không còn khả năng xác minh sức khỏe dịch vụ. Nếu một synthetic check độc lập vẫn xác nhận checkout thất bại, đồng thời phát cảnh báo sự cố dịch vụ theo tuyến riêng.

## 5. Tạo tín hiệu sức khỏe cho nguồn giám sát

Một chiến lược tốt kết hợp nhiều loại kiểm tra. Không một phép đo đơn lẻ nào phát hiện mọi dạng mất dữ liệu.

### Kiểm tra target và scrape

Với Prometheus, metric up thường bằng 1 khi scrape target thành công và bằng 0 khi scrape thất bại. Đây là tín hiệu kiểm tra khả năng scrape, không phải chỉ số sức khỏe nghiệp vụ của ứng dụng.

~~~promql
# Target checkout đã được phát hiện nhưng scrape thất bại
up{job="checkout"} == 0
~~~

Ví dụ rule:

~~~yaml
groups:
  - name: telemetry-health
    rules:
      - alert: CheckoutScrapeFailed
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          service: checkout
          team: observability
          env: production
          severity: ticket
        annotations:
          summary: "Không scrape được target checkout"
          description: "Prometheus không lấy được metrics từ target checkout trong ít nhất 3 phút."
~~~

Nếu target bị xóa khỏi service discovery, chuỗi up của target đó có thể biến mất thay vì chuyển thành 0. Khi đó, up == 0 không đủ để phát hiện. Có thể dùng absent() hoặc absent_over_time() để phát hiện trường hợp không còn chuỗi nào khớp selector, hoặc đối chiếu số target đang thấy với inventory kỳ vọng.

~~~promql
# Không có mẫu up cho job trong 10 phút
absent_over_time(up{job="checkout"}[10m])
~~~

Biểu thức trên chỉ phát hiện khi không có chuỗi nào khớp selector trong cửa sổ. Nếu job có nhiều target và chỉ một target biến mất trong khi các target khác vẫn gửi mẫu, biểu thức có thể không phát hiện target bị thiếu đó. Để phát hiện thiếu một phần, cần biết tập target kỳ vọng hoặc số lượng tối thiểu, rồi so sánh với số target thực tế.

### Kiểm tra heartbeat và độ mới của dữ liệu

Một heartbeat là metric hoặc sự kiện được cập nhật đều đặn để chứng minh nguồn vẫn hoạt động. Với metric dạng timestamp, có thể tính độ cũ của lần cập nhật gần nhất:

~~~promql
# Heartbeat đã cũ hơn 2 phút
time() - service_heartbeat_timestamp_seconds > 120
~~~

Điều kiện này chỉ hoạt động khi series heartbeat còn tồn tại. Nếu series biến mất hoàn toàn, phép so sánh không trả về alert instance; cần một rule riêng dùng absent_over_time() hoặc một cơ chế inventory.

Heartbeat nên được tạo từ thành phần mà nó cần chứng minh. Nếu agent vẫn gửi heartbeat đều dù collector không thể chuyển dữ liệu, heartbeat đó chỉ xác nhận agent còn sống. Muốn kiểm tra cả pipeline, cần một tín hiệu được tạo ở đầu vào và được xác nhận tại đầu ra, hoặc một canary đi qua toàn bộ đường truyền.

### Kiểm tra freshness và độ trễ pipeline

Với dữ liệu có event timestamp và ingest timestamp, độ trễ có thể được tính gần đúng bằng:

\[
\text{ingestion lag} = \text{ingest time} - \text{event time}
\]

Nếu dữ liệu được ghi nhận theo timestamp cập nhật cuối cùng, freshness có thể được đo bằng:

\[
\text{age} = \text{current time} - \text{last update time}
\]

Hai phép đo trả lời hai câu hỏi khác nhau. Event đến trễ có thể mang timestamp cũ dù pipeline vẫn đang nhận dữ liệu; heartbeat mới có thể cho thấy pipeline còn hoạt động trong khi một partition nghiệp vụ bị thiếu. Hãy theo dõi cả freshness và completeness khi cả hai đều quan trọng.

Đối với pipeline batch, freshness cần tính theo lịch chạy dự kiến, thời gian hoàn tất và độ trễ chấp nhận được. Một job chạy mỗi giờ không nên bị đánh dấu unavailable chỉ vì không có mẫu trong 5 phút. Ngược lại, pipeline streaming cần cửa sổ ngắn hơn nếu SLI phụ thuộc vào dữ liệu gần thời gian thực.

### Kiểm tra completeness và coverage

Nếu có 10 target kỳ vọng nhưng chỉ 7 target gửi dữ liệu, phép tổng hợp toàn hệ thống có thể trông bình thường trong khi 30% phạm vi không được quan sát.

Các cách kiểm tra thường dùng:

- Đối chiếu số target đang scrape với inventory hoặc service discovery kỳ vọng.
- Kiểm tra số partition, shard hoặc region đã hoàn tất trong mỗi chu kỳ.
- Theo dõi số mẫu nhận được so với mức nền đã biết, có xét đến thay đổi traffic.
- Kiểm tra watermark hoặc offset cuối cùng đã xử lý của từng partition.
- Cảnh báo khi một vùng dữ liệu quan trọng không có cập nhật trong thời gian quy định.

Không dùng một con số kỳ vọng cố định nếu số target thay đổi hợp lệ theo autoscaling. Inventory cần phản ánh trạng thái mong muốn tại thời điểm đánh giá, hoặc dùng điều kiện tối thiểu có ý nghĩa.

## 6. Phân biệt mất telemetry với không có traffic

Đây là một trong những lỗi thiết kế dễ dẫn đến kết luận sai nhất.

| Quan sát | Có thể có nghĩa là | Cần xác minh |
|---|---|---|
| up = 0 | Prometheus không scrape được target. | Endpoint, mạng, exporter, xác thực và timeout. |
| Không có chuỗi metric nghiệp vụ | Không có event, metric chưa được khởi tạo, instrumentation mất hoặc pipeline lỗi. | Metric có được xuất liên tục không? Có traffic kỳ vọng không? |
| Request rate bằng 0 nhưng scrape thành công | Không có request trong cửa sổ hoặc traffic bị gián đoạn. | Đây có phải giờ thấp điểm? Gateway hoặc synthetic check có thấy request không? |
| Heartbeat cũ | Thành phần tạo heartbeat có thể dừng hoặc dữ liệu bị kẹt. | Timestamp, clock, collector và đường truyền. |
| Tổng số mẫu giảm | Traffic giảm, target giảm, sampling đổi hoặc dữ liệu bị mất. | So sánh với inventory, ingress và các nguồn độc lập. |

Với dịch vụ có traffic quan trọng, không có request trong thời gian dài có thể là một cảnh báo riêng. Nhưng không thể suy ra điều đó chỉ từ một metric nghiệp vụ không xuất hiện. Hãy kiểm tra nguồn scrape và một tín hiệu độc lập như gateway request count hoặc synthetic probe.

Nếu metric là counter chỉ tăng khi có sự kiện, việc không có sample mới trong thời gian ít traffic không nhất thiết là lỗi. Có thể xuất một gauge heartbeat riêng để chứng minh instrumentation và scrape vẫn hoạt động. Đừng dùng absent_over_time() trên một counter chỉ phát sinh khi có giao dịch như bằng chứng duy nhất rằng exporter đã chết.

## 7. Hành vi an toàn khi dữ liệu không có hoặc không đáng tin

Hãy xác định hành vi cho từng nhóm alert thay vì dựa vào mặc định ngầm của công cụ.

### Quy tắc quyết định

1. **Dữ liệu hợp lệ và điều kiện vi phạm:** xử lý như alert bình thường theo severity.
2. **Dữ liệu hợp lệ và điều kiện không vi phạm:** không phát alert tác động; tiếp tục quan sát.
3. **Nguồn quan trọng không có dữ liệu:** phát alert về telemetry hoặc data quality, đồng thời đánh dấu trạng thái dịch vụ là không thể xác minh từ nguồn đó.
4. **Nguồn chỉ suy giảm một phần:** ghi rõ phạm vi thiếu, đánh giá độ tin cậy của aggregate và cảnh báo theo mức ảnh hưởng.
5. **Dữ liệu đến trễ:** dùng watermark hoặc freshness policy để phân biệt trễ trong giới hạn với pipeline bị kẹt.
6. **Dữ liệu không hợp lệ:** loại khỏi phép tính SLI theo chính sách, ghi nhận số mẫu bị loại và cảnh báo nếu tỷ lệ invalid vượt ngưỡng.
7. **Nguồn thay thế còn hoạt động:** dùng nguồn thay thế đã được kiểm chứng và ghi rõ trong notification rằng dữ liệu chính đang suy giảm.

### Chọn fail-open hay fail-closed theo quyết định

Hai cách xử lý thường được nhắc đến:

- **Fail-open:** tiếp tục quy trình hoặc quyết định khi một nguồn kiểm tra không khả dụng. Cách này có thể phù hợp với một dashboard không trọng yếu hoặc chức năng cần duy trì khả dụng, nếu có kiểm soát khác.
- **Fail-closed:** không cho phép kết luận hoặc hành động nhạy cảm khi không thể xác minh điều kiện cần thiết. Cách này phù hợp khi thiếu dữ liệu có thể khiến hệ thống báo sai rằng dịch vụ khỏe hoặc bỏ qua một giới hạn quan trọng.

Trong alerting, fail-open không có nghĩa là xem dữ liệu thiếu như giá trị bình thường. Fail-closed cũng không có nghĩa là page cho mọi lần scrape chậm vài giây. Hãy quyết định theo mức độ quan trọng, thời gian chịu đựng, khả năng dùng nguồn thay thế và hậu quả của kết luận sai.

Một quy tắc hữu ích là: nếu thiếu dữ liệu làm mất khả năng xác minh một SLI quan trọng, hãy thể hiện rõ trạng thái “unknown/unobservable” và cảnh báo đội sở hữu telemetry. Không tiếp tục hiển thị SLI như thể nó vẫn đầy đủ.

### Xử lý dữ liệu thay thế

Nguồn thay thế có thể là synthetic check, gateway metrics, log-based metric hoặc hệ thống nghiệp vụ. Trước khi dùng làm fallback, cần xác minh:

- Nguồn có độc lập với thành phần đang hỏng không?
- Phạm vi người dùng và luồng nghiệp vụ có tương đương không?
- Độ trễ, sampling và định nghĩa success/failure có khác nguồn chính không?
- Có thể đối chiếu hoặc chuyển đổi dữ liệu mà không trộn hai định nghĩa SLI khác nhau không?

Khi chuyển sang nguồn thay thế, thông báo cần nêu nguồn nào đang được dùng, nguồn chính bị mất từ lúc nào và phần nào chưa thể xác minh. Không âm thầm nối hai chuỗi dữ liệu có định nghĩa khác nhau vào cùng một phép tính SLO.

## 8. Giám sát chính hệ thống giám sát

Nếu Prometheus, collector, storage và Alertmanager cùng nằm trong một failure domain, một sự cố lớn có thể làm mất cả dữ liệu lẫn khả năng gửi alert. Cần có cách phát hiện độc lập với đường truyền đang được kiểm tra.

### Dead man's switch và watchdog

Một watchdog có thể phát một tín hiệu heartbeat định kỳ tới dịch vụ bên ngoài. Dịch vụ bên ngoài mong đợi heartbeat đến đúng hạn; nếu không nhận được, nó thông báo rằng đường truyền giám sát có thể đã ngừng.

Trong Prometheus, một alert watchdog đơn giản có thể luôn ở trạng thái firing:

~~~yaml
groups:
  - name: watchdog
    rules:
      - alert: Watchdog
        expr: vector(1)
        labels:
          severity: none
        annotations:
          summary: "Heartbeat giám sát định kỳ"
          description: "Alert này cần được chuyển đến hệ thống kiểm tra heartbeat bên ngoài."
~~~

Watchdog chỉ hữu ích nếu alert được chuyển qua đúng đường gửi và có hệ thống bên ngoài xác nhận heartbeat. Nếu toàn bộ Prometheus hoặc Alertmanager ngừng hoạt động, watchdog bên trong cũng không thể tự gửi cảnh báo. Vì vậy, cần một dịch vụ hoặc đường giám sát độc lập theo dõi sự vắng mặt của heartbeat.

### Kiểm tra nhiều lớp

Một mô hình phòng vệ có thể gồm:

1. **Target health:** kiểm tra scrape, exporter và agent.
2. **Pipeline health:** kiểm tra queue, retry, dropped samples, ingest lag và storage write.
3. **Evaluation health:** kiểm tra rule evaluation có chạy đúng lịch và query có lỗi không.
4. **Delivery health:** gửi canary notification và xác nhận receiver thực sự nhận được.
5. **External watchdog:** giám sát heartbeat từ một failure domain khác.
6. **Independent service check:** synthetic probe hoặc kiểm tra nghiệp vụ từ bên ngoài để quan sát tác động người dùng.

Các lớp này cần được định tuyến tới owner tương ứng. Đội observability thường sở hữu collector, storage và alert pipeline; đội ứng dụng sở hữu instrumentation và ý nghĩa metric; đội trực dịch vụ xử lý tác động người dùng. Có thể cần phối hợp nhiều đội khi một incident ảnh hưởng đồng thời dịch vụ và telemetry.

## 9. Ví dụ cấu hình và cách diễn giải

Các ví dụ sau dùng Prometheus để minh họa. Tên metric, labels, thời gian và ngưỡng phải được điều chỉnh theo hệ thống thật.

### Target scrape thất bại

~~~yaml
groups:
  - name: telemetry-source
    rules:
      - alert: CheckoutTargetScrapeFailed
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          service: checkout
          team: observability
          env: production
          severity: ticket
        annotations:
          summary: "Target checkout không scrape được"
          description: "Kiểm tra exporter, endpoint metrics, mạng và cấu hình scrape."
~~~

Alert này phát hiện target vẫn được cấu hình nhưng scrape thất bại. Nếu target biến mất khỏi service discovery, cần thêm kiểm tra inventory hoặc absence.

### Không có mẫu heartbeat trong cửa sổ

~~~yaml
groups:
  - name: telemetry-heartbeat
    rules:
      - alert: CheckoutHeartbeatMissing
        expr: absent_over_time(service_heartbeat_timestamp_seconds{service="checkout"}[5m])
        for: 1m
        labels:
          service: checkout
          team: observability
          env: production
          severity: page
        annotations:
          summary: "Không nhận được heartbeat checkout"
          description: "Không có mẫu heartbeat checkout trong 5 phút; xác minh instrumentation và pipeline."
~~~

Ví dụ này giả định metric heartbeat được xuất định kỳ ngay cả khi không có traffic. Nếu metric chỉ được tạo khi có giao dịch, rule có thể báo sai trong thời gian ít hoạt động. Nếu chỉ một instance biến mất nhưng các instance khác còn heartbeat, selector tổng hợp có thể không phát hiện phần thiếu; cần kiểm tra theo instance hoặc đối chiếu inventory.

### Dữ liệu heartbeat đã cũ

~~~promql
time() - service_heartbeat_timestamp_seconds > 120
~~~

Biểu thức này đánh giá từng series heartbeat và phát hiện instance có timestamp cũ hơn 120 giây. Giữ các nhãn định danh instance để không gộp một heartbeat mới với một heartbeat cũ của target khác. Nó bổ sung cho kiểm tra absence: dữ liệu vẫn có thể đến nhưng nội dung heartbeat không còn mới. Cần có rule riêng khi metric biến mất hoàn toàn.

### Dùng nguồn độc lập để xác nhận dịch vụ

~~~promql
# Ví dụ metric synthetic được cập nhật định kỳ
min by (service, region) (synthetic_checkout_success) == 0
~~~

Metric này cần được tạo từ probe có lịch chạy đều và được scrape độc lập. Nếu probe không chạy hoặc dữ liệu probe bị mất, kết quả cũng có thể biến mất; do đó cần kiểm tra health và freshness của chính probe. Một probe thất bại là bằng chứng về một đường truy cập cụ thể, không nhất thiết chứng minh toàn bộ checkout đã hỏng.

## 10. Runbook khi nguồn giám sát không khả dụng

Runbook nên giúp người trực trả lời nhanh: nguồn nào mất, dữ liệu nào bị ảnh hưởng, dịch vụ có còn quan sát được từ nơi khác không và cần khôi phục thành phần nào trước.

### Trình tự điều tra

1. **Xác định phạm vi:** nguồn, metric, target, region, cluster hoặc partition nào mất dữ liệu; thời điểm bắt đầu và thời gian kéo dài.
2. **Kiểm tra target:** target có còn trong service discovery không? up bằng 0 hay chuỗi up biến mất?
3. **Kiểm tra freshness:** heartbeat hoặc timestamp cuối cùng là khi nào? Dữ liệu mới có đang đến trễ không?
4. **Kiểm tra pipeline:** collector, queue, remote write, storage và query có lỗi, backlog hoặc retry tăng không?
5. **Đối chiếu độc lập:** synthetic check, gateway, log hoặc hệ thống nghiệp vụ có còn ghi nhận hoạt động không?
6. **Đánh giá SLI:** phần dữ liệu còn lại có đủ đại diện để tính SLI không? Có cần đánh dấu cửa sổ là unobservable không?
7. **Khôi phục:** xử lý thành phần lỗi theo quy trình của owner; tránh xóa backlog hoặc reset dữ liệu khi chưa hiểu tác động.
8. **Xác minh:** heartbeat mới, coverage trở lại, ingest lag giảm và query trả dữ liệu đầy đủ.
9. **Đóng cảnh báo:** chỉ kết thúc khi nguồn đã ổn định trong khoảng xác nhận và số liệu bị ảnh hưởng được ghi nhận.

### Thông tin nên có trong notification

- Tên nguồn hoặc pipeline bị ảnh hưởng.
- Phạm vi target, region, cluster hoặc partition.
- Thời điểm mẫu hợp lệ cuối cùng và thời gian mất dữ liệu.
- Chỉ số freshness, completeness hoặc số target bị thiếu.
- SLI hoặc quyết định nào hiện không thể xác minh.
- Nguồn thay thế có sẵn và giới hạn của nguồn đó.
- Link dashboard, truy vấn và runbook.
- Đội sở hữu và mức độ phản ứng.

Không ghi “dịch vụ down” nếu bằng chứng chỉ cho thấy exporter không phản hồi. Hãy mô tả chính xác rằng “không lấy được telemetry từ target” và cho biết có hay không có bằng chứng độc lập về tác động dịch vụ.

## 11. Kiểm thử hành vi khi nguồn giám sát mất

Kiểm thử phải bao gồm mất dữ liệu toàn phần, mất một phần, dữ liệu cũ, dữ liệu sai và mất đường gửi alert. Có thể dùng staging hoặc fault injection có kiểm soát; không thử ngắt nguồn production nếu chưa có quy trình được phê duyệt.

| Tình huống thử | Hành vi mong đợi |
|---|---|
| Exporter dừng nhưng target vẫn được discovery | up chuyển về 0 và alert scrape failure được phát sau thời gian chờ. |
| Target biến mất khỏi discovery | Kiểm tra absence hoặc inventory phát hiện target thiếu. |
| Một trong nhiều target ngừng gửi dữ liệu | Coverage cảnh báo đúng phần thiếu dù aggregate còn mẫu. |
| Heartbeat vẫn đến nhưng timestamp không cập nhật | Freshness alert phát hiện dữ liệu cũ. |
| Collector nhận dữ liệu nhưng remote write bị nghẽn | Pipeline lag hoặc queue health cảnh báo; ingest freshness suy giảm. |
| Storage query lỗi | Query/evaluation health phát hiện lỗi và dashboard thể hiện trạng thái không thể xác minh. |
| Dịch vụ không có traffic hợp lệ | Không nhầm no traffic với telemetry unavailable; synthetic hoặc gateway check xác minh. |
| Dịch vụ lỗi nhưng telemetry vẫn khỏe | Alert SLI/impact vẫn phát độc lập với health alert của telemetry. |
| Alertmanager hoặc receiver không gửi được | Canary delivery hoặc watchdog bên ngoài phát hiện notification path lỗi. |
| Watchdog heartbeat không đến hệ thống ngoài | Hệ thống ngoài cảnh báo mất đường truyền giám sát. |

Sau mỗi lần thử, xác nhận cả notification đến đúng owner, nội dung nêu đúng trạng thái và dashboard không thể hiện dữ liệu thiếu như số 0 hoặc trạng thái healthy.

## 12. Chỉ số đánh giá độ tin cậy của telemetry

Để cải tiến, có thể theo dõi:

- **Telemetry availability:** tỷ lệ thời gian nguồn có thể cung cấp dữ liệu hợp lệ.
- **Freshness lag:** độ trễ giữa lần cập nhật hoặc event time và thời điểm dữ liệu sẵn sàng cho query.
- **Coverage:** tỷ lệ target, partition hoặc region kỳ vọng có dữ liệu.
- **Dropped samples:** số mẫu bị loại hoặc mất trong quá trình thu thập và truyền tải.
- **Rule evaluation lag:** độ trễ giữa lịch đánh giá dự kiến và thời điểm rule thực sự chạy.
- **Notification delivery success:** tỷ lệ canary hoặc notification được receiver xác nhận.
- **Unobservable duration:** thời gian SLI quan trọng không thể xác minh vì thiếu dữ liệu.

Không nên gộp các chỉ số này thành một điểm sức khỏe duy nhất nếu điều đó che khuất failure mode. Ví dụ, availability cao không bù được freshness kém; storage nhận đủ mẫu không bù được một region không có dữ liệu. Hãy giữ các chiều quan trọng riêng và định nghĩa ngưỡng theo yêu cầu vận hành.

## 13. Lỗi thiết kế thường gặp

- Coi missing sample là giá trị 0 và báo rằng dịch vụ không có lỗi.
- Xem query không trả dữ liệu là bằng chứng dịch vụ không có traffic.
- Chỉ dùng up == 0, bỏ qua target bị xóa khỏi service discovery.
- Chỉ dùng absent() cho một job có nhiều target và bỏ sót một phần target mất dữ liệu.
- Dùng counter chỉ tăng khi có event làm heartbeat, khiến giờ ít traffic tạo cảnh báo sai.
- Kiểm tra agent còn sống nhưng không kiểm tra collector, remote write, storage và receiver.
- Dùng aggregate toàn hệ thống che sự cố theo region hoặc partition.
- Đánh dấu SLI là healthy khi nguồn không còn đủ dữ liệu để xác minh.
- Không có watchdog độc lập nên mất cả hệ thống giám sát mà không ai nhận biết.
- Dùng nguồn fallback có định nghĩa khác nhưng nối dữ liệu vào cùng chuỗi SLO mà không ghi nhận.
- Đóng alert ngay khi có một mẫu mới mà chưa xác nhận freshness và coverage đã ổn định.

## 14. Checklist trước khi đưa hành vi no-data vào production

- [ ] Đã phân biệt zero, missing, stale, late, invalid và incomplete.
- [ ] Mỗi nguồn quan trọng có owner và mức độ quan trọng được ghi rõ.
- [ ] Có kiểm tra scrape/target và kiểm tra trường hợp target biến mất.
- [ ] Có heartbeat hoặc freshness signal phù hợp với tần suất cập nhật của nguồn.
- [ ] Có kiểm tra completeness theo inventory, partition hoặc region kỳ vọng.
- [ ] Có cách phát hiện mất telemetry riêng với cảnh báo tác động dịch vụ.
- [ ] Dịch vụ không được hiển thị healthy khi dữ liệu cần thiết đang unavailable hoặc unknown.
- [ ] No traffic được xác minh bằng nguồn độc lập khi đó là điều kiện bất thường.
- [ ] Nguồn fallback đã được kiểm chứng về phạm vi, độ trễ và định nghĩa SLI.
- [ ] Pipeline, rule evaluation, alert manager và notification delivery đều có kiểm tra sức khỏe.
- [ ] Có watchdog hoặc canary độc lập với failure domain được giám sát.
- [ ] Đã thử mất dữ liệu toàn phần, một phần, stale data và notification path.
- [ ] Runbook nêu rõ phạm vi mất dữ liệu, owner, bước khôi phục và điều kiện đóng alert.

## Kết luận

Khi nguồn giám sát không khả dụng, hệ thống phải thể hiện rằng sức khỏe dịch vụ chưa thể xác minh từ nguồn đó. Hãy phân biệt giá trị 0 với dữ liệu thiếu, cũ, trễ hoặc không đầy đủ; theo dõi riêng sức khỏe target, pipeline, rule evaluation và notification; đồng thời dùng heartbeat hoặc watchdog độc lập để phát hiện mất đường truyền. Thiết kế như vậy giúp người trực biết chính xác điều gì đang hỏng, dữ liệu nào còn đáng tin và cần khôi phục thành phần nào trước khi đưa ra kết luận về dịch vụ.
