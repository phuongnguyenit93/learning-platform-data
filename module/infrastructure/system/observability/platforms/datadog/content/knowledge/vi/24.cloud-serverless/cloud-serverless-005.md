# Tránh đếm trùng tài nguyên và dữ liệu từ nhiều đường thu thập

## 1. Mục tiêu học tập

Một VM có thể được cloud integration phát hiện và đồng thời có Agent. Một log có thể đi qua Agent rồi lại được forward từ cloud logging. Một ứng dụng có thể xuất spans qua hai pipeline cùng tới một tổ chức Datadog. Các tình huống đều có nhiều đường dữ liệu, nhưng không phải lúc nào cũng là cùng một loại đếm trùng.

Cần phân biệt đúng trước khi tắt một đường thu. Nếu xử lý bằng cách bỏ toàn bộ cloud integration, bạn có thể mất managed service metrics và metadata. Nếu chỉ đổi query để che count cao, lượng dữ liệu gửi dư cùng chi phí xử lý vẫn có thể còn.

Sau bài này, bạn có thể:

- Phân loại trùng resource identity, trùng ingestion và trùng phép tổng hợp.
- Vẽ producer, route và đích nhận cho từng signal.
- Chọn nguồn chịu trách nhiệm cho từng dataset mà vẫn giữ các góc nhìn bổ sung.
- Kiểm tra cloud/host identity, log event identity và trace/span identity.
- Chuyển đổi đường thu theo phạm vi nhỏ, giữ coverage và hiểu dữ liệu đến muộn.
- Xác minh kết quả bằng workload biết trước, data freshness, cardinality và lượng sử dụng.

Cơ chế hợp nhất hoặc loại trùng có thể khác giữa integrations, signals và phiên bản. Không mặc định backend tự xử lý mọi bản sao hoặc cùng một rule hoạt động trên mọi nguồn.

## 2. Bốn tình huống khác nhau

| Tình huống | Ví dụ | Cần xử lý ở đâu? |
|---|---|---|
| Resource bị nhận diện thành hai entity | Một VM hiện dưới cloud ID và hostname không liên kết | Identity/aliases và metadata nguồn |
| Cùng sự kiện gửi nhiều lần | Một log đi qua Agent và Forwarder tới cùng đích | Producer/routes/subscriptions/exporters |
| Cùng hoạt động được instrument hai lần | Hai bộ instrumentation tạo spans cho cùng client call | Cấu hình runtime/instrumentation |
| Query cộng các phép đo chồng lấn | Cộng cloud CPU và guest CPU của một VM | Định nghĩa dataset và truy vấn |

Có thêm trường hợp không phải lỗi thu thập: ứng dụng thật sự retry, một nghiệp vụ có nhiều lần thử hoặc một sự kiện tạo nhiều logs hợp lệ. Không xóa chúng chỉ vì message hoặc request ID giống nhau.

Mục tiêu là mỗi entity được hiểu đúng và mỗi phép tổng hợp đếm đúng đơn vị. Nó không có nghĩa mọi hệ thống chỉ được có một nguồn telemetry duy nhất.

## 3. Producer, route và đích nhận

```mermaid
flowchart LR
    P[Producer tạo một event hoặc measurement] --> A[Route A]
    P --> B[Route B]
    A --> D[Datadog organization/site]
    B --> D
    A -. nếu có chủ đích .-> X[Đích khác]
```

Fan-out tới hai đích khác nhau có thể là thiết kế hợp lệ. Hai nhánh cùng trở về một dataset tại cùng đích lại cần kiểm tra nguy cơ lặp.

Ghi rõ:

```text
Producer thực sự:
Đơn vị sự kiện/phép đo:
Resource identity:
Route và các bước biến đổi:
Organization/site đích:
Sampling/filtering trên mỗi nhánh:
Nguồn chịu trách nhiệm cuối:
```

Một integration tile, forwarder hay Collector chỉ là một đoạn của đường đi. Đếm tên các components chưa đủ nhận ra hai paths đang đọc cùng nguồn.

## 4. Giữ nhiều góc nhìn hợp lệ

Các dữ liệu sau có thể cùng tồn tại mà không phải bản sao:

- Cloud VM CPU và CPU states trong guest OS.
- Provider database metrics và database client spans của ứng dụng.
- Function invocation metrics và logs của từng giai đoạn xử lý.
- Host network counters và container network counters ở lớp khác nhau.
- Request entry span và dependency spans.

Điều cần tránh là tổng hợp chúng như cùng một đơn vị khi chúng chồng lấn. Ví dụ host CPU bao gồm công việc containers trên host; cộng thêm container CPU không tạo ra tổng CPU vật lý mới.

Đặt nhãn dashboard rõ nguồn, unit, aggregation và scope. Chọn nguồn chính cho một câu hỏi, dùng góc nhìn khác để đối chiếu hoặc giải thích.

Không tắt một nguồn bổ sung chỉ để mọi biểu đồ chỉ còn một đường. Trước hết xác định nguồn nào thật sự dư và dữ liệu nào đang độc nhất.

## 5. Cloud integration và Agent: một VM, hai đường identity

Cloud integration có resource ID, account/project/subscription cùng region/zone. Agent có host identity và metadata được phép thu. Cơ chế đối chiếu cần liên kết đúng hai biểu diễn của cùng VM.

Nếu metadata cloud không đọc được hoặc hostname bị override không phù hợp, có thể thấy entity tách hoặc dữ liệu khó tương quan. Datadog nêu vai trò metadata provider trong việc ghép Agent data với cloud integration data. [Hostname Detection in Containers](https://docs.datadoghq.com/agent/troubleshooting/hostname_containers/).

Kiểm tra một mẫu cụ thể:

```text
Provider và phạm vi tài khoản:
Cloud resource ID:
OS hostname và Agent host identity:
Aliases/metadata liên quan:
Node/VM lifecycle:
```

Đừng đặt cùng hostname cho nhiều VM để ép một dòng hiển thị. Cách đó có thể gộp các tài nguyên thật khác nhau. Cũng không tự đổi resource ID bằng chuỗi tên đẹp hơn khi chưa hiểu cơ chế nhận diện.

## 6. Entity trùng và chi phí không phải một phép đếm

Hai dòng trong một view có thể là lịch sử, chuyển đổi identity, phạm vi lọc hoặc entity thực sự khác. Số dòng hiển thị không tự bằng số tài nguyên đang hoạt động hoặc đơn vị tính sử dụng sản phẩm.

Datadog có hướng dẫn cho trường hợp duplicated hosts khi cài Agent trên AWS, bao gồm khả năng xuất hiện tạm trong một số cấu hình hostname. Cần đối chiếu đúng trường hợp thay vì suy mọi dữ liệu đều đã bị nhân đôi. [AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/).

Khi đánh giá tác động chi phí, dùng usage/billing data đúng sản phẩm cùng cách tính đang áp dụng. Không kết luận chi phí tăng gấp đôi chỉ từ hai icon hoặc hai tên gần giống.

Ngược lại, biểu đồ đã gộp entity đẹp cũng chưa chứng minh không có dữ liệu gửi dư. Identity hợp nhất và ingestion routes là hai lớp cần kiểm tra riêng.

## 7. Metrics trùng không luôn hiện thành giá trị gấp đôi

Với metrics, kết quả phụ thuộc type, timestamp, tag set, temporality và cách ingestion/tổng hợp. Không nên áp một quy tắc “mọi bản sao đều tự cộng” hoặc “gauge luôn tự loại trùng”.

| Tình huống | Cần kiểm tra |
|---|---|
| Hai series cùng ý nghĩa nhưng khác tag nguồn | Query có đang sum cả hai không? |
| Cùng series/timestamp được gửi lặp | Backend/component xử lý thế nào theo đường đó? |
| Counter được thu bằng hai producers | Có cùng phạm vi/reset/temporality không? |
| Histogram qua hai đường | Buckets, count, sum/distribution và aggregation có bị lặp không? |
| Gauge nhìn không đổi | Lượng gửi dư vẫn có thể tồn tại không? |

Ví dụ source A đếm 1.000 request và source B cũng đếm cùng 1.000 request. Nếu query cộng hai dataset như độc lập, kết quả 2.000 là lỗi định nghĩa tổng hợp, dù từng source có thể đúng riêng.

Đổi tên metric để phân biệt nguồn có thể giúp chẩn đoán nhưng không tự sửa việc backend vẫn nhận hai bản sao không cần thiết.

## 8. CloudWatch polling và Metric Streams

Khi chuyển một namespace AWS từ API polling sang Metric Streams, có thể có cửa sổ cả hai đường gửi cùng metrics. Datadog hướng dẫn rằng nó phát hiện streamed namespaces và điều chỉnh polling tương ứng; vẫn cần polling cho metadata/tags và một số metrics không đi qua stream.

Vì vậy, không tắt toàn bộ AWS integration chỉ để tránh overlap. Giữ cấu hình theo hướng dẫn chuyển đổi và kiểm tra trạng thái stream/namespace/region. [CloudWatch Metric Streams with Amazon Data Firehose](https://docs.datadoghq.com/integrations/guide/aws-cloudwatch-metric-streams-with-kinesis-data-firehose/).

Điều cần ghi:

```text
Account và region:
Namespaces/metrics đang chuyển:
Mốc bắt đầu stream:
Trạng thái nhận diện chuyển đổi:
Nguồn metadata và metrics không hỗ trợ stream còn cần:
Khoảng overlap và dữ liệu sau ổn định:
```

Nếu giá trị còn bất thường sau cửa sổ được giải thích, kiểm tra scope và routes thực tế. Đừng áp một thời gian chờ cố định làm bảo đảm cho mọi tài khoản hoặc bỏ qua lỗi stream chỉ vì “đang migration”.

## 9. Logs: một event có thể qua nhiều đường

Một ứng dụng ghi stdout có thể tạo chuỗi:

```text
Ứng dụng → runtime log file → Agent → Datadog
Ứng dụng → cloud logging → Forwarder/stream → Datadog
```

Nếu cả hai chuyển cùng record vào cùng đích, có nguy cơ duplicate ingestion. Một đường có thể tới nhanh, đường khác tới muộn hoặc có format/tags khác nên nhìn không giống hoàn toàn.

Để xác nhận, đối chiếu source-native event identity nếu có, resource, event timestamp và nội dung/bối cảnh. Không chỉ dùng thời điểm ingestion.

Một message “request completed” giống nhau trên hai requests là hai events hợp lệ. Hash message đơn lẻ có thể xóa nhầm dữ liệu. Request ID cũng không phải event ID: một request có thể tạo nhiều logs.

Trước khi lọc ở backend, xác định route nào nên tiếp tục đọc nguồn. Chặn dữ liệu sau khi đã gửi có thể không giảm công việc producer/transport và có thể có tác động sử dụng riêng.

## 10. Ví dụ Lambda Extension và Forwarder

Khi một Lambda function đã dùng Extension gửi logs trực tiếp mà log group vẫn có subscription tới Forwarder cho cùng dữ liệu, có thể thấy logs lặp.

Datadog hướng dẫn xử lý subscription phù hợp khi chuyển từ Forwarder sang Extension để tránh duplicate logs. [Troubleshoot AWS Lambda Monitoring](https://docs.datadoghq.com/serverless/aws_lambda/troubleshooting/).

Phạm vi thay đổi phải rõ:

- Function/version nào đã có Extension và thật sự gửi logs?
- Log group/subscription nào còn đưa cùng records tới Forwarder?
- Forwarder có đang phục vụ các nguồn khác không?
- Metrics, traces và logs có dùng cùng hay khác đường?
- Có function versions cũ chưa chuyển trong rollout không?

Không xóa cả Forwarder nếu nó còn thu S3 hoặc các nguồn logs khác cần thiết. Một chuyển đổi function-level không tự nghĩa toàn tài khoản đã chuyển.

Cloud metrics và resource tags của function cũng có thể vẫn cần AWS integration. Dừng một đường logs không đồng nghĩa dừng mọi dữ liệu cloud.

## 11. Logs hợp lệ nhiều lần vì retry

Một nghiệp vụ có thể được thử lại sau timeout. Mỗi lần có thể tạo logs ở các giai đoạn khác nhau. Đây là hoạt động ứng dụng cần nhìn thấy, không phải mọi record lặp đều do hai collectors.

Phân biệt ba ID nếu có:

```text
Operation ID: một ý định nghiệp vụ logic.
Attempt/invocation ID: một lần xử lý cụ thể.
Event ID: một record cụ thể do producer tạo.
```

Một operation có nhiều attempts; một attempt có nhiều events. Chính sách dedup theo operation ID có thể làm mất toàn bộ bằng chứng retry.

Tương tự, một exception có thể được log ở nhiều tầng. Đó có thể là thiết kế logging dư cần sửa tại code, khác với transport gửi lại cùng event.

Để kết luận duplicate ingestion, cần chứng minh cùng record nguồn đi tới đích nhiều lần hoặc có hai bộ thu tạo bản sao ngoài ý định. Nếu chỉ có message giống, giữ trạng thái giả thuyết.

## 12. Traces: instrumentation và export là hai nguồn trùng

Có hai vấn đề độc lập:

1. Hai cơ chế instrumentation tạo nhiều spans cho cùng hoạt động.
2. Một tập spans được export qua nhiều paths cùng tới đích.

Dấu hiệu có thể khác. Trường hợp thứ nhất có thể tạo spans với IDs khác và các lớp lồng nhau. Trường hợp thứ hai có thể gửi cùng trace/span IDs nhiều lần, tùy các bước xử lý.

Một trace ID có nhiều spans là bình thường. Không loại trùng chỉ theo trace ID vì như vậy sẽ phá cấu trúc trace. Span name giống nhau cũng có thể là nhiều lời gọi hợp lệ hoặc retries.

Kiểm tra runtime startup, các auto-instrumentation agents, manual wrappers, API bridge/implementation và exporter configuration. Có cơ chế tương thích được hỗ trợ không có nghĩa mọi tổ hợp chạy đồng thời đều đúng.

Đừng xóa spans ở backend trước khi hiểu nguồn tạo. Chi phí instrumentation và quan hệ context sai có thể vẫn còn trong ứng dụng.

## 13. OpenTelemetry fan-out rồi hội tụ

Collector có thể nhận telemetry và xuất tới nhiều backends. Đây là một pattern được hỗ trợ, nhưng topology phải rõ. [OpenTelemetry Agent Deployment Pattern](https://opentelemetry.io/docs/collector/deploy/agent/).

Một đường có nguy cơ lặp:

```text
SDK → Collector A → Datadog
SDK → Collector A → Collector B → Datadog
```

Nếu hai nhánh cùng đưa dataset đó vào cùng tổ chức/site, cần biết chúng có chủ đích tách scope hay chỉ là cấu hình migration còn sót.

Một vòng lặp còn nghiêm trọng hơn:

```text
Collector A → Collector B → Collector A
```

Kiểm tra receiver/exporter endpoints và pipelines để tránh quay lại nguồn không chủ đích. Không suy tên service mạng khác nhau nghĩa chúng là hai đích dữ liệu độc lập.

Phân biệt một Agent/Collector nhận OTLP với một tracer trong ứng dụng. Việc xóa một exporter không tự gỡ một bộ instrumentation trùng đang tạo spans dư.

## 14. Trace metrics và nhiều nguồn thống kê

Một dataset request count có thể được tạo từ spans ở Collector, SDK HTTP metrics hoặc một cơ chế intake được hỗ trợ. Nếu bật nhiều nguồn cùng đại diện một tập request mà không có thiết kế tránh trùng, stats có thể sai.

Datadog hướng dẫn chọn nguồn tính trace metrics và tránh dùng đồng thời các nguồn không nên kết hợp cho cùng mục tiêu. [Trace Metrics với OpenTelemetry](https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/).

Lập hợp đồng:

```text
Nguồn sản xuất APM stats chính:
Tập spans hoặc measurements được tính:
Điểm sampling trước/sau:
Nguồn đối chiếu độc lập:
Nguồn stats khác đã tắt hoặc giữ tách theo mục tiêu:
```

Một counter ứng dụng để kiểm chứng không cần tự trở thành nguồn APM stats thứ hai. Phép đối chiếu và dataset sản xuất là hai vai trò khác nhau.

Số spans không tự bằng số request. Retry, fan-out và dependency spans có đơn vị riêng; đừng coi mọi count cao hơn request count là duplicate telemetry.

## 15. Cluster checks và thu hạ tầng chồng lấn

Một managed database có thể bị check bởi cấu hình đặt trên mọi node Agent, đồng thời còn có cluster check được điều phối. Một metrics endpoint có thể bị Pod Autodiscovery scrape và Service endpoint checks scrape cùng lúc.

Cần xác định:

- Mỗi target cần được quan sát bao nhiêu lần và từ đâu?
- Check instances sau resolve thực sự có bao nhiêu?
- Cấu hình nào sở hữu mục tiêu?
- Có góc nhìn khác nhau được tách tags rõ hay chỉ cùng metrics lặp?

Cluster checks giúp quản lý một mục tiêu dùng chung; endpoint checks cố ý tạo nhiều instances cho nhiều backends. Đếm endpoints khác nhau không phải trùng nếu đó là đơn vị cần đo.

Đừng đánh giá chỉ bằng số config files. Một template có thể sinh nhiều instances và hai templates khác nhau có thể cùng resolve một target.

## 16. Lập ma trận nguồn chịu trách nhiệm

| Dataset | Nguồn chính minh họa | Nguồn bổ sung có thể giữ | Ranh giới cần ghi |
|---|---|---|---|
| Provider VM metrics | Cloud integration/stream đã chọn | Guest metrics | Không cộng hai góc nhìn CPU |
| Guest filesystem | Agent trên host | Provider volume metrics | Filesystem khác block volume |
| Một nhóm application logs | Agent hoặc một route forward đã chọn | Nguồn khác nếu dataset khác | Tránh cùng records vào cùng đích |
| Function logs | Đường Extension/Forwarder được quyết định | Cloud metrics/tags | Scope theo functions/log groups |
| APM spans | Instrumentation cùng đường export chủ đạo | Một backend khác nếu chủ đích | Tránh hai routes hội tụ cùng dataset |
| Shared target integration | Một ownership check phù hợp | Endpoint/client data khác | Tách target scope và executor |

“Nguồn chính” không có nghĩa mọi nguồn khác phải bị tắt. Nó nghĩa dataset và query có một hợp đồng rõ để các nguồn bổ sung không bị cộng nhầm.

Ghi người sở hữu từng row, vì cloud team, platform team và application team có thể quản lý các đoạn khác nhau của cùng đường.

## 17. Kiểm chứng bằng dữ liệu biết trước

Một lab logs dễ kiểm tra:

```text
100 request giả.
Mỗi request tạo 2 log events riêng.
Tổng hợp lệ: 200 event IDs khác nhau.
```

Nếu hai routes chuyển cùng 200 events tới đích, bạn có thể thấy 400 records với 200 event IDs, tùy pipeline và cơ chế nhận. Nếu chỉ có 100 request IDs, dedup theo request ID sẽ làm mất một nửa các events hợp lệ ngay cả khi đã bỏ bản sao transport.

Dùng event ID do lab tạo, không dùng dữ liệu cá nhân. Kiểm tra cả event timestamp, attempt và route provenance nếu có. Đừng biến event ID thành dimension của mọi metric chỉ để đếm thử.

Đối với metrics, tạo số phép đo/counter updates biết trước cùng units/reset rõ. Đối với traces, chọn một đường xử lý có entry và dependency biết trước, ghi các spans hợp lệ thay vì kỳ vọng luôn chỉ có một span.

Phép thử nhỏ có số liệu rõ thường tốt hơn suy ra trùng từ tổng ingestion production thay đổi cùng traffic.

## 18. Cửa sổ migration và dữ liệu đến muộn

Đường A và B có thể có delay khác nhau. Sau khi dừng route cũ, dữ liệu cũ còn trong buffer có thể tiếp tục tới.

Ghi các mốc:

```text
Bật đường mới.
Đường mới đã có bằng chứng dữ liệu hợp lệ.
Yêu cầu dừng hoặc chuyển scope đường cũ.
Thay đổi có hiệu lực ở các producers/forwarders.
Thời gian event gốc và ingestion.
Khoảng ổn định để đánh giá kết quả.
```

Một record xuất hiện sau thao tác tắt không tự chứng minh có event mới được thu từ đường cũ. Cần xem timestamp nguồn và route.

Ngược lại, đừng giải thích mọi bản sao bằng “buffer cũ” mà không có bằng chứng. Một subscription còn tồn tại, Pod phiên bản cũ hoặc exporter khác vẫn có thể đang gửi mới.

Không hứa migration không có gap/overlap nếu chưa kiểm chứng cơ chế đó. Chọn phạm vi nhỏ và tiêu chí rollback rõ.

## 19. Thứ tự xử lý tránh làm mất coverage

Một quy trình phù hợp:

1. Phân loại trùng identity, ingestion, instrumentation hay query.
2. Vẽ source → routes → destinations và ghi scope.
3. Chọn một resource/workload làm mẫu.
4. Xác định dữ liệu độc nhất của từng đường.
5. Chọn nguồn chịu trách nhiệm cho từng dataset.
6. Làm thay đổi nhỏ theo nguồn quản lý được giao.
7. Kiểm tra cả giảm bản sao lẫn duy trì dữ liệu cần thiết.
8. Theo dõi migration window, dữ liệu trễ và versions còn chạy.
9. Mở rộng khi đủ bằng chứng, giữ cách quay lại.

Không xóa account integration, toàn bộ Forwarder hoặc cả Collector trước khi biết các nguồn khác còn phụ thuộc. Một route chứa dữ liệu trùng có thể đồng thời chứa dữ liệu độc nhất.

Cũng không chỉ sửa một dashboard trong khi monitors hoặc derived metrics vẫn dùng query cộng sai. Kiểm kê nơi sử dụng dataset liên quan trong phạm vi thay đổi.

## 20. Tình huống: count tăng gấp đôi sau chuyển đường

Sau khi bật một đường mới, request metric tăng gần gấp đôi nhưng ứng dụng không nhận thêm traffic. Đây là dấu hiệu cần điều tra, chưa phải bằng chứng tự đủ.

Kiểm tra:

```text
Hai sources có cùng đơn vị request không?
Có cả entry và dependency count bị gộp không?
Có hai nguồn stats cùng hoạt động không?
Metric name/tag set và temporality có đổi không?
Query có sum hai nhóm source/version không?
Có retry thật trong ứng dụng không?
Workload cùng khoảng thời gian có thực sự tương đương không?
```

Nếu nguồn A và B cùng đo 1.000 request, query sum 2.000 có thể được sửa bằng chọn nguồn đúng. Nếu cùng updates còn được gửi hai lần trong pipeline, cần sửa route/producer ngoài query.

Sau thay đổi, kiểm tra count đối chiếu, error rate, latency và freshness. Count giảm nhưng lỗi hoặc trace coverage cũng mất không phải một kết quả đạt mục tiêu.

## 21. Dedupe ở backend không thay thế thiết kế nguồn

Một cơ chế fingerprint hoặc pipeline có thể hữu ích cho một loại dữ liệu, nhưng phải biết:

- Key nhận diện có thực sự duy nhất cho event không?
- Cửa sổ thời gian có làm gộp nhầm events hợp lệ không?
- Retry/late arrival được xử lý thế nào?
- Rule áp dụng ở ingestion, indexing hay chỉ query/display?
- Lượng dữ liệu và chi phí nào vẫn tồn tại trước bước đó?

Không dùng thông báo exception làm event identity. Error Tracking cố ý nhóm nhiều occurrences thành issue; một issue ít dòng hơn không có nghĩa duplicate ingestion đã giảm.

Không dùng trace ID làm khóa loại mọi bản ghi vì một trace có nhiều spans/logs hợp lệ. Không lấy P95 của hai nguồn rồi trung bình để “khử trùng”; percentile không có phép ghép đơn giản đó.

Ưu tiên sửa producer/routes/ownership khi đã xác nhận nguồn trùng. Nếu giữ dedupe như lớp bảo vệ, ghi rõ giới hạn và cách kiểm tra false positives.

## 22. Theo dõi kết quả và mẫu báo cáo

| Kết quả | Bằng chứng nên xem |
|---|---|
| Entity đúng | Resource IDs/aliases cùng lifecycle, không gộp tài nguyên thật khác |
| Dữ liệu không lặp ngoài ý định | Event/span/measurement identity trong workload mẫu |
| Query đúng | Đơn vị, source selection, grouping và aggregation |
| Coverage giữ | Metrics/logs/traces độc nhất vẫn có theo ma trận |
| Pipeline nhẹ hơn | Volume, CPU/memory/network và lỗi gửi theo workload tương đương |
| Sử dụng sản phẩm rõ | Usage data theo sản phẩm, không suy từ row count |

Đánh giá chi phí cần xem cả cloud API/stream/egress và lượng telemetry ở đích theo chính sách hiện hành. Không giảm mọi logs chỉ để count thấp hơn; giữ dữ liệu cần cho mục tiêu vận hành.

Mẫu ghi nhận:

```text
Triệu chứng và loại trùng:
Resource/workload scope:
Producer và đơn vị dữ liệu:
Native identity hoặc cách đối chiếu:

Routes:
Source → collector/forwarder/exporter → organization/site:
Sampling/filtering/aggregation từng route:
Dữ liệu độc nhất của mỗi đường:
Nguồn chịu trách nhiệm được chọn:

Thay đổi:
Scope nhỏ ban đầu:
Nguồn quản lý cấu hình:
Mốc có hiệu lực và cửa sổ dữ liệu trễ:
Cách quay lại:

Kiểm chứng:
Workload biết trước:
Records/series/spans hợp lệ:
Bản sao còn lại và độ tin cậy:
Query/monitors liên quan:
Coverage/freshness:
Resources/volume/usage:
Giới hạn và việc còn tồn tại:
```

## 23. Câu hỏi tự kiểm tra

1. Hai dòng host khác với hai bản sao cùng log event như thế nào?
2. Cloud CPU và guest CPU cùng tồn tại có phải luôn là thu thập sai không?
3. Vì sao gauge không đổi giá trị chưa chứng minh không có dữ liệu gửi dư?
4. Chuyển AWS polling sang Metric Streams có nên tắt toàn bộ cloud integration ngay không?
5. Khi chuyển Lambda logs sang Extension, cần kiểm tra subscription cùng phạm vi nào?
6. Request ID, attempt ID và event ID khác nhau ra sao?
7. Message giống nhau có đủ chứng minh duplicate ingestion không?
8. Một trace ID chứa nhiều spans có phải là trùng không?
9. Fan-out tới hai backends khác nhau khác hội tụ hai routes vào cùng dataset thế nào?
10. Error Tracking gộp issue có tự làm giảm records được gửi không?
11. Sau khi tắt route cũ, timestamps nào giúp phân biệt dữ liệu đến muộn với thu mới?
12. Cần những bằng chứng nào để xác nhận giảm trùng mà vẫn giữ coverage?

Hãy xác định đúng entity, event và đơn vị tổng hợp, rồi quản lý đường dữ liệu theo từng scope. Khi mỗi dataset có nguồn chịu trách nhiệm và phép kiểm chứng rõ, nhiều đường quan sát có thể bổ sung cho nhau mà không làm méo số liệu hoặc tạo dữ liệu dư ngoài ý định.
