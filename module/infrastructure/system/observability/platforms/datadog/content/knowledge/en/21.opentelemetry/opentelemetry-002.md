# Chọn đường tích hợp theo bảng tương thích tính năng

## 1. Mục tiêu học tập

Một ứng dụng gửi được OTLP tới một nơi nhận chưa có nghĩa mọi tính năng Datadog cần dùng đều hoạt động. Đường vận chuyển, cách tạo telemetry, ánh xạ dữ liệu và tính năng sản phẩm là các lớp khác nhau. Chọn tích hợp phải dựa trên yêu cầu quan sát cụ thể và tổ hợp phiên bản thực tế.

Ví dụ, đội ứng dụng muốn giữ instrumentation theo OpenTelemetry, còn đội vận hành cần APM, runtime metrics, profiling và một số khả năng gỡ lỗi động. Một bảng chỉ đánh dấu “có hỗ trợ OpenTelemetry” chưa đủ để quyết định. Cần biết từng tính năng được tạo ở đâu, đi qua đường nào và điều kiện nào còn thiếu.

Sau bài này, bạn có thể:

- Phân biệt instrumentation, SDK, giao thức OTLP, Collector, Datadog Agent và backend.
- So sánh các đường tích hợp phổ biến theo kiến trúc cùng tính năng cần thiết.
- Xây dựng ma trận có version, điều kiện và bằng chứng, thay vì các dấu tích chung chung.
- Tách điều kiện bắt buộc khỏi tiêu chí ưu tiên để chọn đường phù hợp.
- Kiểm chứng traces, metrics, logs, định danh và các khả năng bổ sung trong một lab nhỏ.
- Tránh mất dữ liệu, instrumentation trùng lặp và kết luận sai về tính năng sau chuyển đổi.

Các bảng trong bài là khung lựa chọn và kiểm chứng. Chúng không thay thế bảng hỗ trợ hiện hành của đúng phiên bản SDK, tracer, Collector distribution, exporter, Agent và sản phẩm đang dùng.

## 2. “Hỗ trợ OpenTelemetry” có nhiều nghĩa

Một thành phần có thể hỗ trợ API, nhận OTLP hoặc chuyển dữ liệu sang backend. Đây không phải cùng một năng lực.

| Lớp | Vai trò | Câu hỏi cần kiểm tra |
|---|---|---|
| Instrumentation | Tạo span, measurement hoặc log record | Framework và thao tác nào được quan sát? |
| API | Giao diện mà code gọi để ghi telemetry | Implementation nào thực sự xử lý lời gọi? |
| SDK | Quản lý dữ liệu, sampling, processors và export | Cấu hình nào có hiệu lực trong ứng dụng? |
| OTLP | Giao thức và mô hình truyền dữ liệu | Signal, transport và endpoint có tương thích không? |
| Collector | Nhận, xử lý và chuyển telemetry | Distribution có đủ component và pipeline không? |
| Datadog Agent | Thu thập và chuyển dữ liệu theo khả năng triển khai | Có bật đúng receiver hoặc integration cần thiết không? |
| Backend/tính năng | Lưu, phân tích, tương quan và hiển thị | Dữ liệu nhận có đủ semantics để tính năng hoạt động không? |

Một API không tự gửi dữ liệu. Một receiver không tự tạo span còn thiếu. Một exporter cũng không tự bổ sung trạng thái runtime mà ứng dụng chưa thu.

Vì vậy, ma trận phải mô tả toàn bộ đường từ nguồn tới tính năng cuối, không chỉ đánh giá một component ở giữa.

## 3. Bắt đầu từ yêu cầu quan sát

Trước khi chọn công cụ, viết yêu cầu bằng kết quả cần nhận:

```text
Theo dõi latency và lỗi của HTTP request.
Thấy lời gọi JDBC/HTTP hoặc messaging cần thiết.
Giữ context qua các service và ranh giới async quan trọng.
Đối chiếu logs với traces.
Quan sát JVM/runtime cùng tài nguyên hạ tầng.
Có profiling hoặc gỡ lỗi động nếu đó là yêu cầu bắt buộc.
Áp dụng xử lý dữ liệu hoặc xuất tới nhiều backend nếu cần.
```

Sau đó phân loại:

- **Bắt buộc:** thiếu thì đường đó không đáp ứng mục tiêu.
- **Ưu tiên:** có ích nhưng có thể đánh đổi với chi phí và vận hành.
- **Chưa cần:** không nên dùng làm lý do tăng độ phức tạp ngay lúc này.

Không biến mọi tính năng có trong danh sách sản phẩm thành yêu cầu của ứng dụng. Cũng không bỏ qua một yêu cầu quan trọng chỉ vì traces đầu tiên đã xuất hiện.

## 4. Ba đường kiến trúc để so sánh

### Đường A: instrumentation/tracer Datadog và Agent

```mermaid
flowchart LR
    A[Ứng dụng với instrumentation Datadog] --> B[Đường gửi được hỗ trợ]
    B --> C[Datadog Agent hoặc thành phần theo triển khai]
    C --> D[Datadog]
```

Đường này đặt cơ chế instrumentation Datadog ở ứng dụng. Một số runtime có thể hỗ trợ API OpenTelemetry qua cơ chế tương thích, nhưng cần kiểm tra phạm vi API và cấu hình cụ thể; đó không tự đồng nghĩa ứng dụng đang dùng đầy đủ OpenTelemetry SDK.

Traces, runtime metrics, logs hoặc profiling cũng không nhất thiết dùng cùng một pipeline. Cần kiểm tra riêng thành phần thu và gửi cho từng loại dữ liệu.

### Đường B: OpenTelemetry SDK/instrumentation gửi OTLP tới Agent

```mermaid
flowchart LR
    A[Ứng dụng với OpenTelemetry] --> B[OTLP]
    B --> C[OTLP receiver của Agent nếu được hỗ trợ và bật]
    C --> D[Datadog]
```

Ứng dụng tạo telemetry theo OpenTelemetry. Agent nhận các signal và transport mà phiên bản cùng cấu hình hỗ trợ, sau đó xử lý theo đường tích hợp đó. Phải xác nhận riêng traces, metrics và logs; không suy ra nhận một signal là nhận mọi signal.

### Đường C: OpenTelemetry SDK qua Collector có đường xuất Datadog

```mermaid
flowchart LR
    A[Ứng dụng với OpenTelemetry] --> B[OTLP receiver trong Collector]
    B --> C[Processors được cấu hình]
    C --> D[Datadog exporter hoặc đường xuất được hỗ trợ]
    D --> E[Datadog]
    C -. nếu cần và đã cấu hình .-> F[Backend khác]
```

Collector cho phép bố trí các bước xử lý và nhiều đích theo component được phân phối. Cần xác nhận distribution có receiver, processor và exporter mong muốn, cùng version tương thích.

Một distribution hoặc cách triển khai tích hợp có thể gộp các thành phần. Hãy ghi đúng implementation đang dùng, không chỉ ghi “Collector”. Nếu đưa một đường nhận trực tiếp khác vào lựa chọn, phải xác nhận riêng signal, xác thực, site và tính năng của đường đó thay vì suy từ ba sơ đồ này.

## 5. Bảng kiến trúc khác bảng tính năng

Bảng sau nói về trách nhiệm kiến trúc, không phải cam kết mọi tính năng sản phẩm:

| Tiêu chí | Đường A | Đường B | Đường C |
|---|---|---|---|
| Nguồn instrumentation chính | Datadog theo runtime | OpenTelemetry | OpenTelemetry |
| Điểm nhận gần ứng dụng | Theo kiến trúc Agent/triển khai | OTLP receiver Agent | OTLP receiver Collector |
| Nơi xử lý trung gian | Thành phần Datadog được cấu hình | Agent và cơ chế ánh xạ liên quan | Pipeline Collector và đường xuất |
| Nhu cầu cấu hình Collector riêng | Không phải thành phần bắt buộc của sơ đồ A | Không phải thành phần bắt buộc của sơ đồ B | Có trách nhiệm quản lý pipeline Collector |
| Xuất nhiều backend | Cần thiết kế theo khả năng thành phần | Không tự có từ việc bật receiver | Có thể thiết kế fan-out bằng các exporter phù hợp |
| Bằng chứng tính năng cuối | Tracer/runtime cùng backend | Instrumentation, receiver, ánh xạ cùng backend | Instrumentation, pipeline, exporter cùng backend |

“Có thể thiết kế” không có nghĩa miễn phí hoặc luôn sẵn sàng. Fan-out cần theo dõi độc lập lỗi gửi, queue, lượng dữ liệu và chính sách từng đích. Collector không tự bảo đảm giao đúng một lần hay không mất dữ liệu trong mọi sự cố.

## 6. Dùng trạng thái tương thích có bằng chứng

Thay dấu tích chung chung bằng trạng thái có ý nghĩa:

| Trạng thái | Ý nghĩa |
|---|---|
| Đã xác nhận yêu cầu hỗ trợ | Đúng tổ hợp phiên bản và điều kiện đã được đối chiếu |
| Đã kiểm chứng | Có kết quả lab hoặc môi trường đại diện cho yêu cầu đó |
| Có điều kiện | Cần component, cấu hình hoặc giới hạn cụ thể |
| Chưa biết | Chưa có đủ bằng chứng, không được coi là đạt |
| Không đáp ứng yêu cầu | Đường đang đánh giá không đạt điều kiện đã đặt |

Một ô nên có thêm lý do, version và bằng chứng. Ví dụ:

```text
Traces HTTP: đã kiểm chứng trên runtime/framework đã ghi nhận.
Log correlation: có điều kiện, còn phải cấu hình đường logs và context injection.
Profiling: chưa biết, chưa xác nhận thành phần thu và association.
```

“Chưa biết” khác “không hỗ trợ”. Nhưng một yêu cầu bắt buộc ở trạng thái chưa biết vẫn chưa đủ điều kiện để chốt kiến trúc.

## 7. Khung ma trận tính năng

| Yêu cầu | Điều phải xác nhận ở A | Điều phải xác nhận ở B | Điều phải xác nhận ở C |
|---|---|---|---|
| HTTP/framework traces | Integration tracer và semantics span | OTel instrumentation, OTLP receiver và ánh xạ | OTel instrumentation, pipeline/exporter và ánh xạ |
| JDBC/HTTP client/messaging | Coverage theo tracer/runtime | Coverage của instrumentation nguồn | Coverage nguồn cùng bảo toàn dữ liệu qua pipeline |
| Async/context propagation | Thư viện và propagator được hỗ trợ | OTel context cùng đường giao tiếp | Tương tự B; Collector không sửa được context đã thiếu ở ứng dụng |
| Metrics ứng dụng | Nguồn thu cùng pipeline cần thiết | SDK metrics, loại dữ liệu và receiver | SDK metrics, processors/exporter và loại dữ liệu |
| Logs | Logger/collector cùng pipeline logs | Có đường logs phù hợp; không chỉ đường traces | Logs pipeline và exporter hỗ trợ |
| Log-trace correlation | Injection, định dạng và ingestion | Trace context trong logs cùng ánh xạ ID | Như B, thêm kiểm tra processors không phá liên kết |
| Service/env/version | Cấu hình tracer và nguồn khác nhất quán | Resource mapping tới định danh Datadog | Resource mapping và các bước biến đổi |
| Profiling | Thành phần profiling của runtime và đường gửi | Thành phần bổ sung được hỗ trợ, không suy từ OTLP traces | Thành phần bổ sung cùng đường gửi/association phù hợp |
| Dynamic Instrumentation | Runtime, capability, quyền và cấu hình từ xa | Cần xác nhận cơ chế riêng; OTLP không tự tạo capability | Collector không tự cài probe vào ứng dụng |
| Error Tracking | Dữ liệu lỗi cùng điều kiện sản phẩm | Error data/stack và ánh xạ theo nguồn | Error data được bảo toàn và đường sản phẩm đủ điều kiện |

Bảng đặt câu hỏi, không đánh dấu A luôn có và B/C luôn thiếu. Một tính năng có thể cần component ngoài đường traces ở cả ba lựa chọn.

Điểm quan trọng là không dùng “có traces” để thay mọi ô. Mỗi ô phải có tiêu chí riêng.

## 8. Kiểm tra coverage ngay tại nguồn

Nếu instrumentation không tạo span cho Kafka consumer cần điều tra, Collector không tự biết nghiệp vụ bên trong để bổ sung span tương đương. Tương tự, một HTTP span có thể tồn tại nhưng thiếu route chuẩn hóa hoặc thông tin lỗi cần thiết.

Lập danh sách thao tác thực tế:

```text
HTTP entry và route.
HTTP client gọi downstream.
Database client.
Producer/consumer messaging.
Executor, CompletableFuture hoặc reactive boundary.
Manual span nghiệp vụ quan trọng.
```

Với từng thao tác, kiểm tra tên operation, parent-child hoặc link theo semantics phù hợp, thời gian, lỗi và thuộc tính quan trọng. Không chỉ đếm có bao nhiêu span.

Một thư viện có tên trong danh sách hỗ trợ cũng cần đúng version và cách dùng. Wrapper riêng, custom transport hoặc cách lập lịch khác có thể làm đường thực thi khác integration thông thường.

## 9. OTLP transport tương thích chưa đủ

OTLP có các transport và cấu hình endpoint cụ thể. Cần đồng nhất exporter của ứng dụng với receiver:

- Signal nào đang gửi?
- Transport là gRPC hay HTTP theo cấu hình được hỗ trợ?
- Endpoint, port, path và TLS có đúng không?
- Receiver có bind vào địa chỉ mà ứng dụng thật sự kết nối được không?
- Proxy, routing và giới hạn request có phù hợp không?
- Thành phần nào giữ thông tin xác thực tới backend?

Trong container, `localhost` chỉ đúng trong phạm vi network tương ứng, không mặc định trỏ tới Collector ở pod hoặc máy khác. Endpoint gửi traces cũng không tự cấu hình đường metrics/logs của mọi SDK.

Không đổi port theo phỏng đoán khi exporter và receiver không cùng transport. Dùng trạng thái nhận/gửi, lỗi được ghi và một payload thử nhỏ để kiểm chứng từng đoạn.

Một kết nối thành công mới chứng minh một phần vận chuyển. Cần tiếp tục kiểm tra dữ liệu trong Datadog có đúng định danh và semantics không.

## 10. Resource attributes và định danh dịch vụ

OpenTelemetry phân biệt resource của thực thể tạo dữ liệu với attributes của từng span hoặc record. Những giá trị như `service.name` và `service.version` cần được cấu hình và ánh xạ phù hợp để đối chiếu trong Datadog.

Đối với môi trường triển khai, tên attribute theo semantic convention và quy tắc ánh xạ có thể phụ thuộc version. Không tự coi mọi tên cũ/mới đều được hiểu như nhau. Ghi đúng attribute thực tế và kết quả định danh sau ánh xạ.

Ví dụ hợp đồng mong muốn:

```text
Ứng dụng logic: checkout-api
Môi trường: staging
Artifact/version: checkout-42
Instance/process: định danh tài nguyên riêng nếu cần
```

Kiểm chứng cùng hợp đồng ở traces, metrics và logs. Đặt một span attribute tên giống service không tự chứng minh resource service đã đổi đúng.

Processors có thể sửa resource hoặc attributes. Một quy tắc đặt lại service quá rộng có thể làm nhiều ứng dụng bị gộp. Một version lấy từ pod ID có thể làm phép so sánh release trở nên vô nghĩa.

## 11. Metrics cần kiểm tra cả loại dữ liệu và ý nghĩa

Metrics không chỉ là tên và giá trị. Kiểm tra:

| Chiều | Câu hỏi |
|---|---|
| Loại phép đo | Counter, gauge, histogram hoặc loại nào? |
| Temporality | Giá trị biểu diễn delta hay cumulative theo đường đang dùng? |
| Aggregation | Histogram và phân bố được xử lý thế nào? |
| Đơn vị | Seconds, milliseconds, bytes hay đơn vị nào? |
| Dimensions | Attributes nào trở thành chiều tổng hợp/tag? |
| Reset | Restart hoặc thay instance ảnh hưởng chuỗi ra sao? |
| Mapping | Tên và semantics sau chuyển đổi có còn đúng mục tiêu không? |

Một biểu đồ có điểm dữ liệu chưa đủ chứng minh counter rate hay P95 đang đúng. Dùng workload biết trước để đối chiếu phép đếm, đơn vị và phân bố.

Runtime metrics từ một SDK hoặc integration có thể có tên, tập dữ liệu và semantics khác nguồn Datadog trước đó. Không mặc định dashboard cũ hoạt động nguyên vẹn sau đổi đường.

Cũng kiểm tra cardinality: attributes biến thiên theo request, user hoặc URL thô có thể tạo nhiều chuỗi. Collector có thể biến đổi dữ liệu theo cấu hình nhưng cần hiểu thông tin nào bị mất và tác động lên phép tổng hợp.

## 12. Logs và correlation là một đường kiểm chứng riêng

Có traces từ OpenTelemetry không có nghĩa stdout của ứng dụng tự được đưa vào cùng pipeline. Cần xác định logger, SDK hoặc collector nào tạo và chuyển logs.

Để log-trace correlation có ích, cần:

1. Context đúng tại nơi log được tạo.
2. Trace/span identifiers được đưa vào record theo cơ chế hỗ trợ.
3. Format và parser giữ đúng các trường cần thiết.
4. Đường gửi ánh xạ identifiers theo yêu cầu của nơi nhận.
5. Trace liên quan còn có thể truy cập trong phạm vi cần điều tra.

Không tự cắt ngắn hoặc đổi định dạng ID bằng thao tác chuỗi. Cũng không hard-code ID để làm một lần thử trông đúng. Với async hoặc reactive code, cần kiểm tra nhiều request và worker tái sử dụng để tránh nối nhầm context.

Một pipeline logs riêng vẫn có thể phù hợp với traces qua Collector. Điều cần thiết là hợp đồng dữ liệu và kết quả liên kết đã được kiểm chứng, không phải tất cả tín hiệu bắt buộc đi qua cùng một tiến trình.

## 13. Các tính năng bổ sung không tự sinh từ OTLP traces

Profiling, runtime-specific debugging hoặc tính năng bảo vệ ứng dụng cần thông tin và thành phần vượt ngoài một tập spans thông thường. Đường nhận OTLP không tự gắn profiler hoặc probe vào process.

Với mỗi tính năng bắt buộc, hỏi:

```text
Dữ liệu được tạo bởi thành phần nào trong ứng dụng?
Runtime/version nào được hỗ trợ?
Có cần cấu hình, quyền hoặc đường điều khiển riêng không?
Dữ liệu được gửi theo đường nào?
Có association với service/version/trace ở mức nào?
Đã kiểm chứng đầu ra trong đúng sản phẩm chưa?
```

Không kết luận một đường OpenTelemetry không thể kết hợp thành phần bổ sung chỉ vì sơ đồ ban đầu chưa có nó. Nhưng cũng không đánh dấu tính năng đã đạt khi chưa thiết kế và kiểm chứng phần bổ sung.

Một ma trận tốt ghi cả component phải thêm và chi phí vận hành của chúng. Điều đó giúp quyết định dựa trên toàn kiến trúc thay vì nhãn công nghệ.

## 14. Sampling, filtering và phép đếm

Dữ liệu có thể bị chọn ở ứng dụng, Collector hoặc backend. Cần ghi rõ từng bước để hiểu trace nào được giữ, metrics nào được tính và lỗi nào còn quan sát được.

Ví dụ các lớp cần kiểm tra:

- Head sampling ở SDK.
- Processor lọc hoặc tail sampling nếu được dùng.
- Export failure, queue limit hoặc drop khi quá tải.
- Chính sách thu thập/lưu ở nơi nhận.

Không mặc định áp dụng nhiều lớp sampling vẫn giữ nguyên đại diện cho error rate hoặc mọi trace chậm. Collector cũng không thể phục hồi spans chưa từng được gửi từ ứng dụng.

Nếu dùng tail sampling, cần kiến trúc đưa dữ liệu của cùng trace tới nơi có thể quyết định phù hợp, cùng giới hạn bộ nhớ và thời gian chờ. Chỉ thêm một processor vào file cấu hình chưa đủ chứng minh quyết định đầy đủ dưới tải phân tán.

Đối chiếu số request và lỗi với nguồn metrics đáng tin cậy. Số trace tìm thấy sau lọc/lưu không tự bằng tổng request thực tế.

## 15. Tránh instrumentation trùng lặp

Trong chuyển đổi, một ứng dụng có thể vô tình chạy nhiều cơ chế cùng instrument HTTP, JDBC hoặc thư viện khác. Điều đó có thể tạo span trùng, context khó hiểu và overhead tăng.

Trước khi bật thêm thành phần, ghi:

```text
Instrumentation tự động nào đang chạy?
API manual spans do implementation nào xử lý?
Có OpenTelemetry SDK và tracer khác cùng sở hữu pipeline không?
Cơ chế tương thích/bridge được runtime hỗ trợ ra sao?
Integration nào cần tắt hoặc cấu hình để không chồng lấn?
```

Không giải quyết bằng cách xóa span trùng ở backend trước khi hiểu nguồn tạo. Span đã được tạo vẫn có chi phí và có thể làm context sai.

Nếu mục tiêu là giữ API OpenTelemetry trong code nhưng dùng implementation khác, kiểm chứng phạm vi API, attribute và lifecycle được hỗ trợ. API tương thích không có nghĩa mọi extension của SDK hoặc exporter khác đều chạy nguyên vẹn.

## 16. Trách nhiệm vận hành của Agent và Collector

Đường C có thể giúp tập trung xử lý dữ liệu hoặc fan-out, nhưng bổ sung trách nhiệm:

- Quản lý version distribution và các component có trong build.
- Cấu hình pipelines theo signal.
- Theo dõi receiver, processor, exporter, queue và lỗi gửi.
- Giới hạn bộ nhớ, batching, retry và lưu trữ nếu được dùng.
- Thiết kế tính sẵn sàng, scale và thay đổi cấu hình.
- Kiểm tra xử lý dữ liệu nhạy cảm trước khi gửi qua biên mạng cần kiểm soát.

Đường B giảm một số thành phần của sơ đồ riêng nhưng vẫn cần quản lý Agent, receiver, mạng và mapping. Đường A cũng có trách nhiệm runtime/tracer, integration và pipeline dữ liệu.

Không có đường nào “không cần vận hành”. Lựa chọn phù hợp phụ thuộc đội có thể sở hữu rõ những phần nào và yêu cầu có cần các phần đó không.

Fan-out còn làm tăng egress và lượng sử dụng ở nhiều nơi. Hai backend nhận cùng nguồn không bảo đảm tạo cùng biểu đồ nếu mapping, sampling hoặc semantics khác.

## 17. Quyết định theo điều kiện bắt buộc trước

Một quy trình chọn đường:

1. Liệt kê use case cùng signal và tính năng bắt buộc.
2. Ghi tổ hợp runtime/framework/version ứng viên.
3. Điền ma trận bằng bằng chứng, để rõ các ô chưa biết.
4. Loại hoặc bổ sung kiến trúc cho đường không đạt yêu cầu bắt buộc.
5. Chạy lab để xác nhận các ô quan trọng.
6. So sánh chi phí vận hành, hiệu năng, tính linh hoạt và lượng dữ liệu.
7. Chọn phạm vi rollout cùng tiêu chí quay lại khi không đạt.

Sau các điều kiện bắt buộc, có thể chấm điểm các tiêu chí ưu tiên theo trọng số của tổ chức. Không dùng điểm tổng cao để bỏ qua một yêu cầu bắt buộc còn thiếu.

Ví dụ, nếu gỡ lỗi động ở một runtime là bắt buộc, cần xác nhận cơ chế hỗ trợ thật sự trong đường đã chọn. Nếu xuất nhiều backend và xử lý tập trung là bắt buộc, cần thiết kế thành phần có năng lực đó. Một lựa chọn chỉ nhận traces chưa trả lời đầy đủ hai yêu cầu này.

## 18. Tình huống lựa chọn: nhóm muốn giữ OpenTelemetry API

Một nhóm đã có manual instrumentation dùng API OpenTelemetry và muốn giữ code đó. Đồng thời họ dùng Datadog để điều tra latency và logs, còn profiling là yêu cầu đang xem xét.

Các câu hỏi quyết định:

- Có cần giữ cả API lẫn SDK/exporter hiện tại, hay chỉ API trong code?
- Runtime có cơ chế tương thích API với tracer ứng viên không?
- Instrumentation tự động của lựa chọn nào phủ đủ framework?
- OTLP qua Agent hoặc Collector bảo toàn những attributes nào cần cho APM?
- Profiling cần component gì và liên kết ở mức nào?
- Đội nào quản lý Collector nếu thêm vào?

Không nên chọn đường chỉ từ câu “muốn OpenTelemetry”. Ý định có thể là portability ở API, tiêu chuẩn giao thức, mô hình dữ liệu hoặc fan-out. Mỗi mục tiêu có hệ quả khác nhau.

Kết quả là một kiến trúc và ma trận đã kiểm chứng, không phải một nhãn duy nhất. Ghi rõ phần giữ nguyên, phần thay implementation và phần cần thêm.

## 19. Tình huống lựa chọn: dữ liệu tới nhưng dashboard khác

Sau khi chuyển metrics qua một đường OTLP mới, service vẫn có traces nhưng dashboard latency hoặc throughput khác trước. Đội vận hành nghi backend tính sai.

Kiểm tra trước:

1. Metric nào đến từ traces, metric nào từ SDK hoặc runtime?
2. Tên, đơn vị và temporality có thay đổi không?
3. Histograms và aggregation được ánh xạ thế nào?
4. Service/env/version và dimensions có làm chuỗi bị gộp hoặc tách không?
5. Sampling/filtering có làm tập dữ liệu khác trước không?
6. Dashboard còn truy vấn đúng nguồn và semantics không?

Nhận được dữ liệu không bảo đảm dashboard cũ giữ nguyên ý nghĩa. Cần xác nhận phép đo, mapping và truy vấn. Chỉ khi các lớp đó rõ mới đánh giá tính năng có đáp ứng yêu cầu hay không.

## 20. Bộ kiểm chứng nhỏ cho ma trận

Dùng một ứng dụng lab với dữ liệu giả, có các thao tác biết trước:

| Phép kiểm chứng | Bằng chứng cần xem |
|---|---|
| Request thành công | Entry span, định danh và duration hợp lý |
| Dependency call | Quan hệ span và attributes cần thiết |
| Exception | Error data, stack và kết quả cuối |
| Async boundary | Context đúng qua worker/callback, không dính request khác |
| Counter biết trước | Phép đếm và đơn vị sau export/mapping |
| Histogram có giá trị biết trước | Phân bố/aggregation và query đúng semantics |
| Log trong request | Liên kết log-trace qua pipeline thật |
| Hai version | Lọc và đối chiếu đúng artifact |
| Mất kết nối ngắn có kiểm soát | Hành vi queue/retry/drop theo cấu hình |
| Tính năng bổ sung bắt buộc | Đầu ra thực sự trong sản phẩm tương ứng |

Không cần tạo tải lớn để xác nhận bước đầu. Đối với khả năng chịu tải và overhead, dùng workload đại diện trong vòng kiểm chứng phù hợp sau đó.

Ghi cả kết quả không đạt và giới hạn. Một ô “đã kiểm chứng” phải có phạm vi; thử một HTTP request chưa xác nhận messaging hoặc mọi thư viện async.

## 21. Mẫu ma trận quyết định có thể duy trì

```text
Ứng dụng / service / env:
Ngày đánh giá:
Người sở hữu:
Runtime và framework:

Đường ứng viên:
Instrumentation / API implementation:
SDK hoặc tracer version:
Collector distribution và component versions:
Agent version và receiver:
Transport / endpoint / signal:
Datadog site và sản phẩm cần dùng:

Mỗi yêu cầu:
Tên use case:
Bắt buộc hay ưu tiên:
Component tạo dữ liệu:
Đường dữ liệu:
Điều kiện hỗ trợ đã xác nhận:
Mapping/giới hạn:
Trạng thái chưa biết / có điều kiện / đã kiểm chứng / không đáp ứng:
Bằng chứng lab và phạm vi:

Vận hành:
Sampling / filtering:
Cardinality và dữ liệu nhạy cảm:
Queue/retry/drop:
CPU / bộ nhớ / egress / lượng telemetry:
Đội sở hữu và cách chẩn đoán:

Quyết định:
Đường được chọn và lý do:
Các ô chưa hoàn tất:
Phạm vi rollout:
Tiêu chí đạt và cách quay lại:
```

Ma trận phải được xem lại khi đổi runtime, SDK/tracer, Collector distribution, exporter, Agent hoặc yêu cầu sản phẩm. “Đã đạt năm trước” không tự đại diện cho một tổ hợp mới.

## 22. Câu hỏi tự kiểm tra

1. API OpenTelemetry, SDK và OTLP khác nhau ở đâu?
2. Nhận OTLP traces có bảo đảm nhận metrics/logs cùng cấu hình không?
3. Vì sao Collector không tự sửa được context đã mất trong ứng dụng?
4. Một profiler có tự xuất hiện khi backend nhận được spans không?
5. Khi giữ API OpenTelemetry, vì sao vẫn phải chọn implementation và pipeline?
6. Cần kiểm tra những chiều nào của histogram hoặc counter sau chuyển đổi?
7. Resource attributes khác span attributes ra sao trong việc định danh service?
8. Vì sao số trace tìm thấy không tự bằng số request thực tế?
9. Hai bộ instrumentation tự động cùng chạy có thể gây hệ quả gì?
10. Fan-out nhiều backend bổ sung trách nhiệm vận hành nào?
11. Một yêu cầu bắt buộc đang ở trạng thái “chưa biết” có đủ để chốt đường không?
12. Bằng chứng nào giúp đổi một ô từ “có điều kiện” thành “đã kiểm chứng”?

Chọn đường tích hợp bằng một ma trận có use case, version, điều kiện và bằng chứng. Khi tách rõ nguồn tạo dữ liệu, đường vận chuyển và tính năng cuối, bạn có thể dùng OpenTelemetry cùng Datadog theo kiến trúc đáp ứng nhu cầu thực tế và biết chính xác những giới hạn còn lại.
