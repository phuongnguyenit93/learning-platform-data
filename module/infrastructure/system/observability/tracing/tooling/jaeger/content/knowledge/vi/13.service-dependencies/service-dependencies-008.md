# Ảnh hưởng của cửa sổ thời gian, sampling và mã theo dõi chưa đầy đủ

Khi xem quan hệ giữa các dịch vụ trong Jaeger, một trace thiếu span hoặc một service không xuất hiện chưa chắc có nghĩa là request không đi qua service đó. Kết quả còn phụ thuộc vào khoảng thời gian tìm kiếm, chính sách sampling, mức độ instrumentation trong từng ứng dụng và khả năng truyền trace context qua các ranh giới dịch vụ. Nếu bỏ qua những yếu tố này, người vận hành có thể đọc sai service dependency, kết luận nhầm một service không được gọi hoặc bỏ sót nguyên nhân thực sự của sự cố.

Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý dữ liệu trong Collector pipeline và lưu vào storage để Jaeger Query tìm kiếm. Jaeger chỉ có thể dựng quan hệ từ các span đã được tạo, truyền tới Collector, vượt qua processor và được lưu thành công. Bài viết giải thích cách cửa sổ thời gian làm thay đổi tập trace được truy vấn, sampling tạo thiên lệch ra sao và instrumentation chưa đầy đủ khiến cây span hoặc bản đồ dependency bị khuyết như thế nào.

## 1. Ba giới hạn cần xem xét trước khi đọc quan hệ dịch vụ

Khi một trace hoặc dependency không xuất hiện, hãy kiểm tra ba lớp độc lập:

1. **Cửa sổ thời gian:** truy vấn có bao phủ thời điểm trace bắt đầu và các span liên quan không? Trace dài hoặc request bất đồng bộ có thể vượt qua ranh giới lookback.
2. **Sampling:** trace có bị loại ở SDK hoặc Collector không? Tập trace lưu trong storage có thể chỉ là một mẫu hoặc một mẫu được ưu tiên theo policy.
3. **Instrumentation và propagation:** các dịch vụ có tạo span cho thao tác cần quan sát và truyền đúng context không? Một service không instrument hoặc không extract context có thể tạo trace riêng, làm đứt quan hệ cha-con.

Luồng dữ liệu tổng quát:

```mermaid
flowchart LR
    A["Request qua các dịch vụ"] --> B["Instrumentation tạo span"]
    B --> C["Propagation truyền trace context"]
    C --> D["SDK sampling / export"]
    D --> E["OTLP receiver"]
    E --> F["Collector processors"]
    F --> G["Storage"]
    G --> H["Jaeger Query"]
    H --> I["Trace detail / service dependencies"]
```

Mỗi lớp có thể làm dữ liệu thiếu theo cách khác nhau. Cửa sổ thời gian ảnh hưởng đến việc truy vấn trace đã lưu; sampling có thể ngăn trace đến storage ngay từ đầu; instrumentation và propagation quyết định span nào được tạo và có nối vào cùng trace hay không. Vì vậy, cần phân biệt “không được truy vấn”, “không được thu thập” và “không được tạo hoặc nối đúng context”.

## 2. Cửa sổ thời gian tìm kiếm ảnh hưởng đến kết quả như thế nào?

Jaeger UI cho phép chọn khoảng lookback hoặc thời gian bắt đầu/kết thúc để tìm trace. Khoảng này xác định tập dữ liệu Query yêu cầu storage trả về. Nếu khoảng thời gian quá hẹp, một request có thể không xuất hiện dù trace đã được lưu.

Ví dụ, một request bắt đầu lúc 10:00:00 và kết thúc lúc 10:00:45. Nếu người vận hành chỉ tìm trong một cửa sổ rất ngắn bắt đầu lúc 10:00:30, kết quả có thể không bao gồm trace tùy theo cách storage đánh giá thời gian của trace và cách Query áp dụng điều kiện. Với trace kéo dài, hãy mở rộng lookback để bao phủ thời điểm bắt đầu và toàn bộ khoảng hoạt động liên quan.

Cần phân biệt:

- **Thời điểm bắt đầu trace:** thường gắn với span gốc hoặc span sớm nhất được lưu.
- **Thời điểm của span con:** có thể nằm muộn hơn nhiều so với lúc trace bắt đầu.
- **Thời điểm kết thúc trace:** phụ thuộc span cuối cùng và dữ liệu thực sự được nhận.
- **Thời điểm nhận tại Collector:** có thể trễ hơn thời điểm span kết thúc do batch, retry hoặc mạng.
- **Thời điểm ghi/index trong storage:** có thể trễ hơn thời điểm Collector nhận dữ liệu.

Cửa sổ tìm kiếm của Jaeger không phải bộ lọc trên thời điểm nhận telemetry ở Collector. Nếu span tới trễ, nó vẫn có timestamp nghiệp vụ cũ; trace có thể chỉ xuất hiện sau khi storage hoàn tất ghi hoặc index. Khi điều tra dữ liệu mới gửi, hãy chừa thời gian cho pipeline và storage cập nhật.

## 3. Trace dài, request bất đồng bộ và ranh giới lookback

Một trace có thể kéo dài lâu hơn thời gian xử lý của một request HTTP thông thường. Ví dụ, một service tạo job, message được đưa vào queue và consumer xử lý sau vài phút. Nếu context được truyền qua message metadata, các span producer và consumer có thể thuộc cùng trace hoặc được nối bằng span link theo thiết kế. Khi tìm kiếm chỉ dùng một cửa sổ ngắn, phần đầu hoặc phần cuối của hành trình có thể nằm ngoài phạm vi.

Ví dụ:

```text
10:00:00  API tạo đơn hàng, span producer
10:00:02  Message được đưa vào queue
10:04:30  Consumer nhận message
10:04:35  Worker gọi inventory và hoàn tất
```

Nếu chỉ tìm lookback 1 phút tại thời điểm 10:04:35, người vận hành có thể thấy span consumer mà không tìm thấy span producer, tùy cách backend truy vấn và cách các span được liên kết. Hãy mở rộng khoảng thời gian đủ để bao phủ toàn bộ hành trình và dùng trace ID để truy vấn trực tiếp khi đã biết ID.

Không nên đặt lookback quá rộng ngay từ đầu trong storage có lượng trace lớn. Truy vấn rộng có thể tốn tài nguyên, trả nhiều kết quả và khiến việc xác định request cụ thể khó hơn. Cách làm thực tế là bắt đầu với khoảng thời gian quanh alert, sau đó mở rộng dần khi trace dài hoặc tác vụ bất đồng bộ có thể vượt qua cửa sổ.

Nếu hệ thống có đồng hồ không đồng bộ, timestamp của các span có thể lệch nhau. Clock skew làm thứ tự sự kiện nhìn thấy không chính xác và có thể đẩy một span ra ngoài khoảng thời gian mong đợi. Đồng bộ thời gian trên node và container host, đồng thời kiểm tra timestamp span khi thấy thứ tự bất thường.

## 4. Cách chọn cửa sổ thời gian khi điều tra

Chọn cửa sổ theo câu hỏi, không theo một giá trị cố định:

| Mục tiêu | Cửa sổ nên bắt đầu từ | Lưu ý |
|---|---|---|
| Điều tra alert vừa xảy ra | Khoảng quanh thời điểm alert | Chừa thời gian cho trace bắt đầu trước alert |
| Request HTTP thông thường | Lookback bao phủ thời gian traffic và độ trễ tối đa dự kiến | Mở rộng nếu request có retry hoặc downstream chậm |
| Job nền / message queue | Bao phủ cả lúc tạo job và lúc consumer xử lý | Có thể cần nhiều phút hoặc lâu hơn |
| So sánh trước/sau rollout | Hai khoảng tương ứng, cùng độ dài và cùng điều kiện lọc | Kiểm tra traffic mix và phiên bản |
| Kiểm tra trace tới muộn | Mở rộng khoảng tìm kiếm và chờ pipeline/index cập nhật | Đối chiếu timestamp span với thời điểm nhận |

Khi so sánh hai khoảng thời gian, dùng cùng service, operation, tag filter và duration filter. Nếu cửa sổ trước rollout là 15 phút còn cửa sổ sau rollout là 4 giờ, phân bố trace có thể khác do traffic, giờ cao điểm và thay đổi request mix.

Một trace có thể bắt đầu trước cửa sổ nhưng kết thúc trong cửa sổ. Không giả định mọi storage backend hoặc phiên bản Query xử lý trường hợp giao cắt này giống nhau. Khi nghi ngờ, mở rộng lookback và kiểm tra trực tiếp trace ID. Ghi lại thời gian, timezone và bộ lọc tìm kiếm để người khác có thể tái tạo truy vấn.

## 5. Sampling làm thay đổi tập trace được nhìn thấy

Sampling là quyết định chỉ giữ một phần telemetry. Nó giúp kiểm soát chi phí lưu trữ, băng thông và tài nguyên, nhưng làm cho tập trace trong Jaeger không nhất thiết đại diện đầy đủ cho mọi request.

### Head sampling tại SDK

Head sampler quyết định khi trace bắt đầu hoặc khi span đầu tiên được tạo. Nếu trace bị loại, các span của trace đó thường không được export theo chính sách sampler. Jaeger v2 không thể khôi phục trace đã bị loại trước khi gửi OTLP.

Ví dụ, SDK chỉ giữ 10% trace theo tỷ lệ. Một request lỗi có thể nằm trong 90% bị loại và không xuất hiện trong Jaeger. Nếu sampler dựa trên trace ID, lựa chọn thường ổn định theo trace ID, nhưng vẫn không bảo đảm trace lỗi luôn được giữ.

### Tail sampling tại Collector

Tail sampler chờ nhận span rồi mới quyết định dựa trên trạng thái, latency hoặc thuộc tính. Cách này có thể ưu tiên trace lỗi hoặc chậm, nhưng yêu cầu Collector nhận đủ span của cùng trace và giữ chúng trong bộ nhớ trong cửa sổ chờ.

Nếu các span cùng trace bị định tuyến tới nhiều tail sampler khác nhau, mỗi sampler chỉ nhìn thấy một phần dữ liệu. Nếu span đến sau khi quyết định đã được đưa ra, kết quả còn phụ thuộc thời gian chờ và decision cache của phiên bản processor.

### Sampling tạo thiên lệch

Nếu policy ưu tiên lỗi và request chậm, trace trong Jaeger sẽ có tỷ lệ lỗi hoặc duration cao lớn hơn tỷ lệ thực tế trong traffic. Nếu head sampling loại ngẫu nhiên một phần trace, tập còn lại có thể gần với mẫu ngẫu nhiên hơn, nhưng vẫn cần xem xét traffic mix và cấu hình. Không dùng số trace được tìm thấy để tính error rate hoặc request rate nếu chưa biết sampling policy và mẫu số tương ứng.

## 6. Kiểm tra sampling trước khi kết luận dependency không tồn tại

Khi một service không xuất hiện trong trace, hãy xác minh:

- SDK ở service nguồn có head sampling không và tỷ lệ là bao nhiêu?
- SDK ở downstream có nhận sampling decision từ parent context không?
- Collector có tail sampling hoặc filter processor loại trace/span không?
- Các Collector gateway có định tuyến tất cả span cùng trace ID tới một tail sampler không?
- Có giới hạn thời gian chờ, số trace hoặc bộ nhớ làm quyết định sớm hay từ chối dữ liệu không?
- Trace có được export thành công qua OTLP và được lưu trong storage không?

Trong mô hình parent-based sampling, dịch vụ downstream thường kế thừa quyết định từ parent context theo cấu hình sampler. Nếu một dịch vụ tự tạo root trace vì không extract được context, nó có thể áp dụng quyết định sampling khác và xuất hiện như một trace độc lập. Điều này vừa làm sai cấu trúc trace vừa khiến số lượng trace quan sát được thay đổi.

Nếu cần đánh giá quan hệ dịch vụ, nên có một luồng kiểm thử với sampling được kiểm soát, hoặc dùng tỷ lệ sampling đủ cao cho nhóm request thử nghiệm. Không nên tắt sampling trên toàn production chỉ để kiểm tra một giả thuyết; hãy chọn phạm vi và thời gian thử nghiệm có kiểm soát.

## 7. Instrumentation chưa đầy đủ làm đứt cây span

Instrumentation quyết định thao tác nào tạo span. Nếu chỉ service A có agent còn service B không có instrumentation, trace có thể hiển thị span client của A nhưng không có span server tương ứng từ B. Điều đó không chứng minh B không được gọi; chỉ cho thấy không có span server được tạo và lưu.

Các tình huống thường gặp:

- Chỉ instrument HTTP server nhưng chưa instrument HTTP client.
- Service downstream chưa bật OpenTelemetry SDK hoặc Java Agent.
- Một thư viện hoặc framework không được phiên bản agent hiện tại hỗ trợ.
- Instrumentation bị tắt bằng cấu hình disable module.
- Code tự xây dựng client hoặc thread pool không truyền context.
- Message producer/consumer không inject/extract context vào metadata.
- Một phần code chạy trong background task nhưng không capture context.
- Processor filter hoặc sanitizer loại bỏ span/attribute cần phân tích.

Để đọc trace chính xác, phân biệt span client và server. Span client thường thể hiện thao tác gọi dependency; span server thể hiện xử lý request tại dependency. Nếu có client span nhưng thiếu server span, kiểm tra downstream instrumentation, propagation và sampling. Nếu có server span nhưng thiếu client span, có thể service downstream nhận context từ gateway hoặc nguồn khác, hoặc client instrumentation chưa được bật.

## 8. Propagation sai khiến một request bị chia thành nhiều trace

Instrumentation tạo span là chưa đủ; trace context phải được truyền qua HTTP header, gRPC metadata hoặc message carrier. OpenTelemetry thường dùng W3C Trace Context với `traceparent` và `tracestate`. Các hệ thống cũ có thể dùng B3 hoặc `uber-trace-id`. Nếu upstream inject một định dạng nhưng downstream chỉ extract định dạng khác, downstream có thể bắt đầu trace mới.

Luồng đúng:

```mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    A->>A: Tạo span A
    A->>B: Request + traceparent
    B->>B: Extract context
    B->>B: Tạo span B với parent A
    B-->>A: Response
```

Luồng bị đứt:

```mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    A->>A: Tạo trace X
    A->>B: Request nhưng header bị mất/không hiểu
    B->>B: Tạo root span của trace Y
    Note over A,B: Jaeger hiển thị hai trace độc lập
```

Khi thấy hai trace gần cùng thời điểm nhưng không có quan hệ cha-con, kiểm tra header tại ranh giới proxy và service. Đừng chỉ kiểm tra log ứng dụng ở một đầu; ingress, service mesh, API gateway hoặc message broker có thể loại bỏ metadata.

Nếu hệ thống đang chuyển từ Jaeger client cũ sang OpenTelemetry, cần cấu hình propagator tương thích trong giai đoạn chuyển tiếp. W3C Trace Context, B3 và `uber-trace-id` có cấu trúc khác nhau; đổi tên header không tạo ra chuyển đổi hợp lệ. Xác minh trace ID được bảo toàn và span ID mới được dùng cho từng span.

## 9. Quan hệ dịch vụ và giới hạn của bản đồ dependency

Bản đồ quan hệ dịch vụ được xây dựng từ các dữ liệu quan sát được, chẳng hạn span client/server, service name và quan hệ gọi. Nếu instrumentation thiếu hoặc propagation bị đứt, một cạnh có thể không được thể hiện dù request thực tế vẫn đi qua dependency.

Một số giới hạn cần nhớ:

- Service name thiếu hoặc không nhất quán có thể làm một dịch vụ bị chia thành nhiều node.
- Client span thiếu có thể làm mất bằng chứng về lời gọi đi ra.
- Server span thiếu có thể làm node downstream không xuất hiện hoặc không nối đúng.
- Sampling có thể loại một số trace chứa cạnh hiếm.
- Khoảng thời gian ngắn có thể không chứa trace thể hiện một dependency ít được gọi.
- Filter hoặc processor có thể xóa thuộc tính cần để phân loại service.
- Các tác vụ bất đồng bộ có thể dùng span link thay vì quan hệ cha-con trực tiếp.

Bản đồ dependency thể hiện những quan hệ được ghi nhận trong tập dữ liệu đang xem, không phải sơ đồ kiến trúc đầy đủ hoặc bằng chứng rằng không có cạnh nào khác. Đối chiếu với service catalog, cấu hình routing, log gateway và metrics mạng nếu cần xác minh một dependency không xuất hiện.

Để bản đồ dễ đọc, chuẩn hóa `service.name` theo tên logic ổn định. Dùng `service.namespace`, `service.version` và environment để bổ sung ngữ cảnh thay vì tạo service name mới cho mỗi pod hoặc mỗi lần release. Không dùng pod name làm service name vì sẽ tạo nhiều node đại diện cho cùng một dịch vụ.

## 10. Quy trình điều tra một dependency bị thiếu

Giả sử trace của `checkout` có span client gọi `inventory`, nhưng không thấy span server của `inventory` hoặc node `inventory` không xuất hiện trong dependency graph. Hãy kiểm tra theo thứ tự:

1. **Xác nhận request thực sự được gửi:** mở span client, kiểm tra peer/service attributes, endpoint, status và duration.
2. **Kiểm tra khoảng thời gian:** mở rộng lookback để bao phủ trace dài, retry và thời gian xử lý downstream.
3. **Kiểm tra trace ID:** xác nhận span client và trace phía inventory có cùng trace ID hay bị chia thành trace khác.
4. **Kiểm tra propagation:** kiểm tra `traceparent`, B3 hoặc định dạng đang dùng tại proxy và service.
5. **Kiểm tra instrumentation:** xác nhận inventory có server instrumentation và phiên bản thư viện tương thích.
6. **Kiểm tra sampling:** xác định trace hoặc span có bị loại tại SDK, tail sampler hoặc filter processor không.
7. **Kiểm tra OTLP pipeline:** xác nhận receiver, processor và exporter không báo lỗi hoặc drop span.
8. **Truy vấn trực tiếp:** nếu biết trace ID, tìm trace theo ID và kiểm tra span có được lưu ở storage hay không.
9. **Đối chiếu logs/metrics:** kiểm tra access log, request count và metric của inventory tại cùng thời điểm.

Nếu span client tồn tại nhưng không có bất kỳ trace server nào ở inventory, có thể request đã thất bại trước khi tới ứng dụng, downstream chưa instrument hoặc context bị mất. Nếu trace server xuất hiện với trace ID khác, propagation là nghi vấn chính. Nếu trace ID trùng nhưng span không có trong kết quả, kiểm tra sampling, filter, thời gian và storage.

## 11. Ví dụ: vì sao dependency graph thay đổi sau rollout?

Trước rollout, dịch vụ `checkout` gọi `payment` và `inventory`; cả hai dịch vụ đều có OpenTelemetry instrumentation và propagation hoạt động. Sau rollout, nhóm phát triển nâng cấp Java Agent của checkout và thay đổi cấu hình propagator. Span client vẫn được tạo, nhưng một số request sang inventory không còn gửi đúng header `traceparent` mà phiên bản inventory đang đọc.

Kết quả quan sát có thể là:

| Dấu hiệu | Trước rollout | Sau rollout |
|---|---|---|
| Span client gọi inventory | Có | Có |
| Span server inventory cùng trace ID | Có | Thiếu ở một số request |
| Trace ID ở inventory | Trùng checkout | Có thể bắt đầu trace riêng |
| Dependency graph | checkout → inventory | Cạnh có thể giảm hoặc không hiện trong tập truy vấn |
| Request thực tế | Vẫn được gửi | Vẫn có thể thành công |

Nếu chỉ nhìn dependency graph, người vận hành có thể kết luận checkout không còn gọi inventory. Mở span client và kiểm tra log inventory sẽ cho thấy request vẫn tới. So sánh header propagation và trace ID sẽ phát hiện việc extract context không tương thích.

Một khả năng khác là sampling policy sau rollout chỉ giữ trace lỗi hoặc chậm. Nếu các request gọi inventory thường nhanh và thành công, một số trace thể hiện cạnh này có thể không được giữ. Trong trường hợp đó, dependency graph thay đổi do tập mẫu chứ không phải do topology ứng dụng.

Ví dụ cho thấy cần kết hợp trace detail, sampling config, log và metrics trước khi thay đổi service catalog hoặc kết luận kiến trúc đã thay đổi.

## 12. Các dấu hiệu thường gặp và hướng kiểm tra

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không thấy trace trong khoảng thời gian dự kiến | Lookback quá hẹp, timezone sai hoặc index chưa cập nhật | Mở rộng thời gian, kiểm tra timestamp và độ trễ storage |
| Trace có root span nhưng thiếu nhánh downstream | Instrumentation hoặc propagation thiếu, sampling hoặc filter | Kiểm tra client/server span, trace ID và processor |
| Một service xuất hiện thành trace riêng | Context không được extract hoặc định dạng header không tương thích | Kiểm tra W3C/B3/Jaeger propagator ở từng hop |
| Dependency graph thiếu cạnh ít traffic | Sampling hoặc cửa sổ truy vấn quá ngắn | Mở rộng thời gian và xem policy sampling |
| Số trace lỗi tăng sau thay đổi policy | Tail sampling ưu tiên trace lỗi | Đối chiếu error rate từ metrics độc lập |
| Trace chỉ có span từ một số pod | Agent/SDK không đồng nhất hoặc rollout chưa hoàn tất | So sánh image, agent version và Resource attributes |
| Span đến sau không nối vào trace ban đầu | Tail sampler đã quyết định hoặc decision cache không đủ | Kiểm tra decision_wait, cache và routing trace ID |
| Trace có span nhưng thiếu service name | Resource attribute không được đặt hoặc bị processor ghi đè | Kiểm tra `service.name` ở Resource và pipeline |

Không sửa sampling hoặc tăng cửa sổ tìm kiếm theo cảm tính. Mỗi thay đổi cần gắn với giả thuyết cụ thể và phép kiểm tra xác nhận. Ví dụ, nếu nghi lookback quá ngắn, mở rộng thời gian trên cùng một service/operation; nếu nghi sampling, kiểm tra cấu hình và metric số span bị drop; nếu nghi propagation, so sánh trace ID ở hai phía ranh giới.

## 13. Quy trình xác minh độ đầy đủ của trace

Có thể dùng một request kiểm thử có trace ID xác định để xác minh toàn bộ đường đi:

1. Gửi request qua một luồng gồm ít nhất hai hoặc ba service đã instrument.
2. Ghi lại trace ID tại nguồn hoặc lấy từ response/log tương quan.
3. Xác nhận từng service tạo span với cùng trace ID và parent relationship hợp lý.
4. Xác nhận SDK export OTLP tới Collector nhận dữ liệu.
5. Kiểm tra processor, sampling, queue và exporter của Collector.
6. Mở trace trong Jaeger UI bằng trace ID và xem các span dự kiến.
7. So sánh với log và metrics của từng service để phát hiện thao tác không có span.
8. Lặp lại với request thành công, request lỗi và luồng bất đồng bộ nếu có.

Trong kiểm thử này, có thể dùng tỷ lệ sampling được kiểm soát để tăng khả năng trace thử nghiệm được giữ. Không để cấu hình kiểm thử làm thay đổi sampling toàn production. Nếu dùng tail sampling, bảo đảm mọi span của trace được định tuyến tới cùng sampler và cửa sổ chờ đủ bao phủ các span đến trễ.

Một trace đầy đủ không có nghĩa mọi hàm trong ứng dụng đều cần span riêng. Mục tiêu là instrument các ranh giới và thao tác có giá trị chẩn đoán: nhận request, gọi dependency, truy vấn dữ liệu, publish/consume message và bước nghiệp vụ quan trọng. Thiếu span ở một hàm nội bộ không nhất thiết làm mất dependency graph; thiếu span ở ranh giới dịch vụ thường ảnh hưởng trực tiếp hơn.

## 14. Checklist trước khi kết luận một service không được gọi

- Khoảng thời gian tìm kiếm bao phủ thời điểm trace bắt đầu và hoạt động downstream.
- Đã xem xét request dài, retry, queue và tác vụ bất đồng bộ.
- Timezone và đồng hồ của các host được kiểm tra.
- Head sampling và tail sampling được hiểu rõ.
- Trace không bị loại bởi filter hoặc memory pressure.
- Có span client thể hiện lời gọi dependency hay không?
- Service đích có server instrumentation và phiên bản tương thích không?
- Propagator hai phía hỗ trợ cùng định dạng context.
- Trace ID được giữ nguyên qua proxy, gateway và message carrier.
- `service.name` được đặt ổn định, không bị chia theo pod hoặc release.
- OTLP receiver, Collector pipeline, exporter và storage không báo drop/error.
- Dependency graph được xem là quan hệ quan sát được, không phải danh mục kiến trúc đầy đủ.
- Kết luận được đối chiếu với logs, metrics hoặc service catalog.

Cửa sổ thời gian quyết định tập trace mà Jaeger Query có thể trả về; sampling quyết định trace nào được gửi và giữ; instrumentation cùng propagation quyết định span nào được tạo và có nối đúng vào trace hay không. Khi một dependency vắng mặt, hãy kiểm tra lần lượt ba yếu tố này, sau đó xác minh OTLP pipeline và storage. Cách tiếp cận đó giúp phân biệt một service thực sự không được gọi với trường hợp dữ liệu chỉ bị thiếu trong dấu vết quan sát, từ đó tránh đưa ra kết luận sai về quan hệ giữa các dịch vụ.
