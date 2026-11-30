# Điều tra trace mất context, thiếu spans và sampling ngoài dự kiến

Một request đi qua nhiều service nhưng trong Datadog chỉ thấy một đoạn trace có thể do context không được truyền, instrumentation không tạo đủ spans, dữ liệu bị mất trên đường gửi hoặc chỉ một phần dữ liệu còn truy vấn được. Những nguyên nhân này có thể tạo biểu hiện gần giống nhau, nhưng cách xử lý nằm ở các lớp khác nhau.

Mục tiêu điều tra là xác định chính xác ranh giới xảy ra vấn đề: trước khi tạo span, khi chuyển context, khi hoàn tất và gửi dữ liệu, khi chọn ingestion hoặc khi tìm kiếm dữ liệu đã giữ. Không cần tăng sampling toàn hệ thống để bắt đầu. Cần một luồng kiểm thử có kỳ vọng rõ và bằng chứng ở từng điểm.

Bài học đặt traces trong công việc quan sát ứng dụng và hạ tầng: nối được lỗi hoặc độ trễ với service liên quan, đối chiếu logs và metrics, đồng thời giữ lượng thu thập phù hợp. Các ví dụ là mô hình điều tra; tên cấu hình và hỗ trợ cụ thể phải đối chiếu với SDK, Agent và phiên bản đang triển khai.

## 1. Phân biệt bốn biểu hiện thường bị gọi chung là “mất trace”

| Biểu hiện | Điều đã biết | Điều cần kiểm tra tiếp |
| --- | --- | --- |
| Một request thành hai trace riêng | Hai phía có dữ liệu | Propagation, parent và chính sách bắt đầu trace |
| Một trace thiếu thao tác mong đợi | Có một phần cấu trúc | Instrumentation, vòng đời span và đường gửi |
| Request có log nhưng không tìm thấy trace | Nghiệp vụ đã chạy | Có tạo span không, sampling và chế độ tìm kiếm |
| Tỷ lệ hoặc volume khác cấu hình dự kiến | Dữ liệu thực nhận khác kỳ vọng | Điểm ra quyết định, limiter, rule và mẫu số |

Một trace thiếu span không tự chứng minh mất context. Nếu downstream đã nối đúng Trace ID nhưng exporter bỏ dữ liệu, sửa propagator sẽ không giải quyết vấn đề.

Ngược lại, hai service đều gửi spans thành công nhưng dùng hai Trace ID khác nhau vẫn là lỗi liên kết nếu thiết kế yêu cầu một trace liên tục. Tăng retention cũng không tự ghép lại quan hệ cha–con đã không được tạo.

Trước khi thử sửa, viết một câu mô tả cụ thể: “Với request lab đi từ A sang B bằng HTTP, B tạo entry span nhưng Trace ID khác A; hiện tượng bắt đầu sau khi đổi HTTP client.” Câu này giúp ưu tiên đúng ranh giới.

## 2. Lập sơ đồ luồng nghiệp vụ và đường dữ liệu riêng

Sơ đồ nghiệp vụ giả định:

```text
Client → A: checkout → B: payment → database
                    → queue → C: fulfillment
```

Đường telemetry có thể khác:

```text
A + Datadog SDK → Agent A → Datadog intake
B + Datadog SDK → Agent B → Datadog intake
C + OTel SDK → Collector → exporter → Datadog intake
```

Không mặc định mọi service dùng cùng SDK, propagator hoặc sampling policy. Trong một hệ thống đang chuyển đổi instrumentation, hai service liền nhau có thể dùng hai đường nhập dữ liệu khác nhau.

Ghi trên sơ đồ:

- Transport tại mỗi ranh giới: HTTP, RPC, queue hoặc tác vụ cục bộ.
- SDK, phiên bản và framework/client đang dùng.
- Điểm inject/extract hoặc chuyển context trong tiến trình.
- Agent/Collector và endpoint đích.
- Điểm có quyền quyết định sampling.
- Điểm hoàn tất và flush dữ liệu.

Luồng request và luồng gửi span cần được điều tra song song. Request A gọi B thành công không chứng minh B đã gửi trace thành công. Agent A khỏe cũng không chứng minh đường gửi từ C qua Collector khỏe.

## 3. Chọn một phép thử có kỳ vọng cấu trúc

Dùng endpoint hoặc luồng lab có thể lặp lại. Trước khi chạy, xác định tối thiểu:

```text
Đường nghiệp vụ: A → B → database
Kỳ vọng: entry A, client A→B, entry B, thao tác database
Scope: env:lab, version đã ghi nhận
Thời gian: khoảng UTC có điểm bắt đầu và kết thúc
Đối chứng: request thành công hoặc lỗi đã biết tại nguồn
Sampling: chính sách có hiệu lực trong phạm vi thử
```

Không đòi mọi method đều có span. Auto-instrumentation chỉ bao phủ những integration và phiên bản được hỗ trợ; span mong đợi phải gắn với một thao tác thực sự cần quan sát.

Chọn một đường đồng bộ đơn giản trước khi thêm queue, retry hoặc fan-out. Khi đường đơn giản đúng, mở rộng từng ranh giới. Cách này giúp tránh nhầm một lỗi context cơ bản với nhiều biến thể của cùng lỗi.

Nếu dùng marker để nhận diện lượt thử, dùng giá trị hữu hạn và phù hợp môi trường, chẳng hạn test_case:context_boundary. Không cần đưa payload hay thông tin người dùng vào spans để nhận diện thử nghiệm.

## 4. Thu bằng chứng trước khi đổi cấu hình

Với mỗi lượt kiểm tra, ghi các giá trị cần thiết:

| Vị trí | Bằng chứng |
| --- | --- |
| A trước khi gọi B | Trace ID, span đang active, context chuẩn bị inject |
| Request thực sự rời A | Định dạng tracing headers hoặc carrier |
| Trước khi B xử lý | Carrier mà B thực nhận |
| B sau khi extract | Trace ID, parent context và entry span |
| Sau khi hoàn tất | Span có kết thúc và được đưa vào writer/exporter không |
| Agent/Collector | Nhận, xử lý, lỗi gửi hoặc drop trong cùng cửa sổ |
| Datadog | Trace/span nào tìm được, ở chế độ nào và scope nào |

Chỉ thu phần context phục vụ điều tra, không dump toàn bộ HTTP headers hoặc message payload. Một bảng các ID đã giới hạn phạm vi thường đủ để kiểm tra quan hệ.

Tách quan sát khỏi giả thuyết. “Header tồn tại ở A nhưng không có ở B” là bằng chứng về ranh giới truyền. “Gateway làm mất header” cần kiểm tra thêm trước và sau gateway để xác nhận.

Ghi thời điểm và phiên bản. Một output debug từ pod đã được thay thế không đại diện cho cấu hình của pod đang xử lý lượt thử mới.

## 5. Kiểm tra Trace ID, Span ID và Parent ID

Trong mô hình trace liên tục qua HTTP:

```text
A entry:       trace=T, span=a1
A client A→B:  trace=T, span=a2, parent=a1
B entry:       trace=T, span=b1, parent=a2
B database:    trace=T, span=b2, parent=b1
```

Các ký hiệu là tên minh họa, không phải ID hợp lệ để gửi lên hệ thống. Khi có client span a2, context inject ra request cần đại diện cho span đó; entry span tại B nối tới a2.

Hai kiểm tra khác nhau:

1. Trace ID có giữ liên tục theo thiết kế không?
2. Parent ID có trỏ tới span mong đợi không?

Cùng Trace ID nhưng parent sai vẫn có thể làm cấu trúc khó đọc. Trace ID khác cũng chưa đủ kết luận lỗi nếu ranh giới được thiết kế chủ động bắt đầu trace mới và nối bằng span link. Hãy xác nhận mô hình kỳ vọng trước.

Đừng so ID bằng cách nhìn vài ký tự đầu. Cần biết dạng biểu diễn và độ dài. Việc một log ghi ID dạng decimal còn một header ghi hexadecimal có thể làm hai biểu diễn của cùng giá trị trông khác nhau.

Datadog hỗ trợ Trace ID 64 hoặc 128 bit và Span ID 64 bit. Kiểm tra định dạng mà SDK và nơi ghi log đang dùng trước khi kết luận hai ID không khớp. [Trace and Span ID Formats](https://docs.datadoghq.com/tracing/guide/span_and_trace_id_format/)

## 6. Đọc tracing headers theo đúng giao thức

W3C Trace Context version 00 có dạng:

```text
traceparent: 00-7ac921f064e347e1b3d90a2c5f68e413-9b10c8e26a7f04d3-01
             v  trace-id 32 ký tự hex          parent-id 16 hex flags
```

Trace ID và Parent ID toàn số không là không hợp lệ. Sampled flag truyền thông tin quyết định lấy mẫu trong context; nó không chứng minh mọi span cuối cùng đã được lưu và truy vấn được ở backend. [W3C Trace Context](https://www.w3.org/TR/trace-context/)

Dùng propagator của SDK để inject/extract. Không tự ghép header từ log ID, không cắt Trace ID 128 bit thành một đoạn tùy ý và không sửa sampled flag bằng một middleware chung.

Datadog có thể dùng Datadog headers hoặc W3C và các format được hỗ trợ theo SDK. Cấu hình inject/extract có thể khác nhau; cần đối chiếu cấu hình có hiệu lực và hỗ trợ theo ngôn ngữ. [Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

Với hệ thống hỗn hợp, kiểm tra format mà phía gửi thực sự phát và format phía nhận thực sự đọc. Nếu có nhiều format cùng tồn tại, xem chúng có mang cùng một context không. Hai context mâu thuẫn trong cùng request có thể khiến phía nhận tiếp tục context khác với dự kiến.

Không bật mọi format chỉ để thử. Chọn tập tương thích cần thiết, xác minh thứ tự xử lý theo tài liệu SDK và có kế hoạch cho các service chưa chuyển đổi.

## 7. Tìm chỗ mất context qua HTTP hoặc RPC

Đi theo ranh giới, không bắt đầu ở waterfall:

1. A có active span khi bắt đầu request không?
2. Client thực tế có instrumentation hoặc inject chủ động không?
3. Request cuối cùng rời A có carrier không?
4. Proxy/gateway có giữ carrier cần thiết không?
5. B nhận carrier nào?
6. B có extract trước khi tạo entry span không?
7. B có chính sách tiếp tục hay chủ động tạo trace mới không?

Một HTTP client được auto-instrument không chứng minh mọi wrapper hoặc transport tùy biến đều được bao phủ. Middleware có thể tạo lại request sau điểm inject và bỏ headers trước đó. Retry cũng có thể đi qua code path khác.

Nếu A có context nhưng request rời A không có, ưu tiên client/inject. Nếu request rời A có nhưng B nhận không có, kiểm tra các điểm trung gian. Nếu B nhận hợp lệ mà vẫn bắt đầu trace mới, kiểm tra extract, cấu hình propagator và thời điểm instrumentation.

Với HTTP/2 hoặc RPC, đối chiếu carrier theo transport thay vì tìm một tên header ở nơi không phù hợp. Tính phân biệt chữ hoa/thường và cách thư viện trình bày metadata cũng cần được hiểu đúng theo transport.

Không sao chép nguyên các header từ một request sang request khác. Mỗi lời gọi phải inject context đang có hiệu lực tại thời điểm gọi.

## 8. Context bị mất khi chuyển thread hoặc tác vụ bất đồng bộ

Context trên thread hiện tại không tự bảo đảm có mặt trong mọi callback, executor hoặc scheduler tùy biến. Nếu entry span đúng nhưng span trong tác vụ nền bắt đầu trace mới, kiểm tra ranh giới chuyển tác vụ trước.

Mã giả mô tả ý tưởng:

```text
captured = current_context()

submit_task(
    function:
        scope = activate(captured)
        try:
            span = start_child_span("background.work")
            try:
                do_work()
            finally:
                finish(span)
        finally:
            close(scope)
)
```

Đây không phải API có thể chép nguyên vào một SDK. Dùng cơ chế capture/activate hoặc wrapper được hỗ trợ bởi ngôn ngữ và instrumentation đang dùng.

Hai lỗi thường cần phân biệt:

- Không capture/activate: tác vụ không có parent mong đợi.
- Activate nhưng không đóng scope: context cũ có thể rò sang công việc khác trong thread pool.

Kiểm tra cả đường thành công, exception, cancellation và timeout. Một finally chỉ chạy ở nhánh đồng bộ không bảo đảm span kết thúc sau callback.

Không giữ scope mở trên thread gốc để chờ mọi công việc nền. Xác định vòng đời công việc và mô hình parent/link phù hợp, rồi quản lý scope đúng nơi thực thi.

Tài liệu custom instrumentation cung cấp các cách bổ sung spans cho code chưa được tự động bao phủ; lựa chọn API phải theo runtime và provider đang dùng. [Server-Side Custom Instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/)

## 9. Queue, batch và fan-out cần kỳ vọng rõ

Qua queue, carrier thường nằm trong message properties hoặc headers, không tự đi theo payload nghiệp vụ. Kiểm tra cả producer, broker hoặc adapter trung gian và consumer.

Câu hỏi tại producer:

- Có active context khi publish không?
- Instrumentation có inject vào đúng message không?
- Wrapper có copy properties sau khi inject không?
- Mỗi message có giữ carrier của chính nó không?

Câu hỏi tại consumer:

- Carrier có còn khi nhận không?
- Extract xảy ra trước khi tạo processing span không?
- Context được activate trong đúng tác vụ xử lý không?
- Có đóng scope sau mỗi message không?

Với batch nhiều message, không ép mọi message thành con của context cuối cùng được đọc. Cần xác định parent hoặc span links theo mô hình instrumentation. Với fan-out, mỗi nhánh cần nối về quan hệ mong đợi; một nhánh đúng không chứng minh các nhánh khác đúng.

Retry hoặc redelivery có thể tạo nhiều processing spans cho cùng message nghiệp vụ. Đây chưa chắc là spans trùng. Phải đối chiếu các lần xử lý thực tế và trạng thái retry trước khi loại instrumentation.

Tác vụ trì hoãn lâu cũng có thể vượt cửa sổ quan sát ban đầu. Mở rộng khoảng thời gian theo thời điểm xử lý, đồng thời xác nhận trace mới/span link có phải thiết kế chủ đích không.

## 10. Thiếu span vì instrumentation chưa tạo

Nếu thao tác có chạy nhưng không có bằng chứng span được tạo tại nguồn, kiểm tra:

- Integration có hỗ trợ thư viện, phiên bản và transport đang dùng không.
- Instrumentation có được nạp trước khi thư viện cần instrument khởi tạo không.
- Integration có bị tắt hoặc bị cấu hình loại trừ không.
- Code path có thực sự đi qua lớp được instrument không.
- Có provider hoặc tracer khác khiến custom span đi vào pipeline riêng không.
- Span được kỳ vọng có thuộc mục tiêu auto-instrumentation không.

Ví dụ, service có HTTP entry span nhưng không có span cho một SDK database mới. Nếu phiên bản thư viện chưa được bao phủ hoặc ứng dụng dùng transport khác, đây là thiếu instrumentation, chưa phải sampling.

Tạo một custom span có phạm vi quanh thao tác cần quan sát có thể giúp kiểm tra. Tránh instrument mọi method, vì volume và overhead tăng sẽ làm điều tra khó hơn. Tên operation nên ổn định; dữ liệu biến đổi dùng attribute phù hợp thay vì tạo vô hạn operation/resource.

Nếu hai tracer/provider cùng hoạt động, lập rõ ai tạo span, ai quản lý current context và ai export. Hai bộ spans xuất hiện không bảo đảm chúng có cùng trace hoặc cùng parent.

## 11. Span đã tạo nhưng chưa hoàn tất hoặc chưa gửi

Một span đang mở có vòng đời khác một span đã hoàn tất và được đưa vào writer. Đối chiếu:

```text
start → activate → thao tác → finish → queue writer → export → nhận
```

Kiểm tra các nhánh exception, cancellation và shutdown. Tiến trình ngắn hạn có thể kết thúc trước khi buffer được gửi; shutdown đột ngột có thể mất dữ liệu chưa chuyển đi. Dùng cơ chế flush/shutdown được SDK hỗ trợ thay vì sleep tùy ý để làm triệu chứng biến mất.

Với tác vụ dài, xem span nào đã xong và span nào còn mở. Không gọi toàn bộ trace “mất” chỉ vì một phần tới muộn.

Ví dụ Java có partial flush để gửi dần spans đã hoàn tất trong trace lớn hoặc sống lâu, với cấu hình và yêu cầu phiên bản cụ thể. Đây là cơ chế gửi theo phần, không tự đồng nghĩa trace mất context. [Configuring the Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/)

Không chỉnh ngưỡng partial flush cho mọi runtime dựa trên ví dụ Java. Trước khi thay, biết vấn đề là span chưa finish, writer chưa flush, payload quá lớn hay dữ liệu đang tới theo phần.

Đồng hồ lệch có thể làm waterfall gây hiểu nhầm. So parent/ID và timestamp nguồn trước khi dùng vị trí ngang trên biểu đồ để kết luận quan hệ thực thi.

## 12. Tách lỗi gửi khỏi quyết định sampling

Nếu tracer có span nhưng Agent/Collector không nhận, xem endpoint, transport, socket mount, quyền và network namespace. Localhost trong container ứng dụng không mặc định là Agent trên node.

Datadog hướng dẫn tìm lỗi kết nối SDK–Agent trong startup/debug logs. Với Java, diagnostic CLI có thể gửi một sample trace để kiểm tra kết nối theo cấu hình tại nơi chạy. [APM Connection Errors](https://docs.datadoghq.com/tracing/troubleshooting/connection_errors/)

Ví dụ chỉ dùng khi phù hợp phiên bản và môi trường:

```shell
java -jar /path/to/dd-java-agent.jar sampleTrace -c 1
```

Một sample trace thành công chỉ chứng minh đường thử. Nó không xác minh mọi service, async context, sampling rule hoặc consumer.

Tại Agent/Collector, kiểm tra bộ đếm nhận/gửi, queue, retry, drop, resource pressure và lỗi trong cùng cửa sổ. Với Collector, xem processor có lọc spans hoặc sampling không; exporter có đi đúng organization/site không.

Nếu A gửi qua Agent A còn B gửi sang site khác, context trên request có thể hoàn toàn đúng mà trace trong mỗi nơi vẫn chỉ có một phần. Kiểm tra đích gửi là bước cần thiết trước khi thay propagation.

## 13. Hiểu sampling theo điểm ra quyết định

Datadog head-based sampling quyết định ở đầu trace và truyền quyết định qua context. Cơ chế SDK có thể ghi đè thiết lập Agent; ingestion reason giúp nhận diện cơ chế đưa dữ liệu vào. Agent target sampling dành cho Datadog SDK không điều khiển OpenTelemetry SDK. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

Điều tra cần hỏi:

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Service nào bắt đầu trace? | Có thể là nơi quyết định cho downstream |
| Có remote parent không? | Local rule chưa chắc là điểm quyết định |
| Runtime dùng Datadog hay OTel SDK? | Chính sách áp dụng có thể khác |
| Rule nào match thực tế? | Cấu hình dự kiến có thể không match |
| Có limiter hoặc policy ở chặng sau không? | Sample rate chưa mô tả toàn pipeline |
| Có giữ riêng spans không? | Có thể thấy một phần trace có chủ đích |
| Dữ liệu đang xét là ingested hay indexed? | Hai lớp có quyết định khác nhau |

Một rule “giữ toàn bộ” ở downstream không tự bảo đảm phục hồi được các spans đã bị bỏ ở upstream. Trước khi sửa rule, xác định ai đang sở hữu quyết định và context truyền quyết định gì.

Không suy rằng mỗi service đều tự lấy mẫu độc lập theo cùng tỷ lệ. Mục tiêu của propagation là giữ quan hệ và quyết định nhất quán theo cơ chế hỗ trợ.

## 14. Lập bảng cấu hình sampling có hiệu lực

Một file cấu hình trong repository chưa đủ mô tả runtime. Thu thập:

```text
Service / instance / version:
Datadog SDK hay OTel SDK:
Remote parent và quyết định nhận được:
Local sampling rules:
Remote configuration nếu dùng:
Limiter/target liên quan:
Manual keep/drop nếu có:
Single-span rules nếu có:
Collector processors nếu có:
Retention filters liên quan:
Thời điểm và nguồn bằng chứng cấu hình:
```

Phân biệt cấu hình đã khai báo với cấu hình đã được runtime nạp. Xem startup diagnostics hoặc công cụ quan sát thích hợp; không chỉ đọc manifest của một bản rollout khác.

Rule có thể lọc theo service, resource hoặc attribute. Kiểm tra giá trị tại đúng thời điểm quyết định. Một attribute chỉ được thêm sau khi thao tác kết thúc không thể dùng như thể nó đã có ở thời điểm head sampling.

Nếu dùng remote configuration, ghi phiên bản hoặc mốc áp dụng và đối chiếu với cấu hình cục bộ. Không mặc định env var luôn là nguồn thắng cuối cùng trong mọi SDK.

Đổi một nơi trong phạm vi thử rồi xác minh runtime đã nhận. Nếu đồng thời đổi Agent, SDK và Collector, sẽ khó quy nguyên nhân của kết quả.

## 15. Vì sao tỷ lệ giữ khác con số cấu hình?

Trước tiên, ghi tử số và mẫu số. Các phép chia sau không cùng nghĩa:

```text
Số trace ingested / số request nghiệp vụ
Số spans ingested / số spans tạo tại nguồn
Số spans indexed / số spans ingested
Số trace tìm được / số request có log
```

Một request có thể tạo nhiều spans; retry có thể tạo nhiều lần gọi; batch có thể gom nhiều đơn vị nghiệp vụ. Không dùng spans/request rồi gọi đó là trace sample rate.

Các nguyên nhân cần kiểm tra gồm:

- Mẫu quá nhỏ hoặc cửa sổ quá ngắn.
- Tải và tập service bắt đầu trace thay đổi.
- Rule chỉ match một phần traffic.
- Có parent decision từ upstream.
- Limiter, target động hoặc chính sách khác có hiệu lực.
- Dữ liệu đi qua nhiều pipeline.
- Chỉ một phần được index hoặc query đã lọc.
- Spans nhiều hơn, payload lớn hơn dù số trace tương tự.

Ví dụ giả định một cơ chế chọn độc lập với xác suất 10% trên 20 lượt thử. Số giữ quan sát được không bắt buộc bằng hai ở từng lần chạy. Cần đủ mẫu phù hợp, cửa sổ đầy đủ và đúng mẫu số để đánh giá khác biệt.

Ngược lại, khác biệt lớn kéo dài ở tải ổn định cần bằng chứng runtime; không giải thích mọi thứ bằng ngẫu nhiên.

## 16. Limiter, manual decision và single-span sampling

Một tỷ lệ 100% mô tả một quyết định lấy mẫu, chưa mô tả toàn bộ giới hạn gửi, chất lượng pipeline và retention. Kiểm tra limiter của cơ chế đang dùng thay vì coi “100%” là bảo đảm cuối cùng.

Manual keep cần đặt đúng thời điểm trước khi context được truyền nếu muốn quyết định có ảnh hưởng xuyên service. Datadog cũng có single-span sampling để giữ spans mục tiêu khi không cần giữ toàn trace. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/)

Nếu thấy span con mà không thấy đầy đủ cha–con, kiểm tra ingestion reason và single-span rules trước khi kết luận propagator bị lỗi. Đó có thể là tập dữ liệu được giữ có chủ đích.

Đừng dùng manual keep rộng như biện pháp chẩn đoán lâu dài. Nếu cần tăng khả năng quan sát cho một luồng thử, giới hạn service/resource/môi trường, owner, thời gian và theo dõi volume. Kết thúc thử phải khôi phục hoặc chốt chính sách mới có căn cứ.

Không áp một cấu hình limiter của ngôn ngữ này cho SDK khác chỉ vì tên biến gần giống. Đọc tài liệu runtime và kiểm tra cấu hình thực nhận.

## 17. Với OTel, kiểm tra cả head và tail sampling nếu có

Head sampling quyết định sớm; tail sampling xem toàn bộ hoặc phần lớn trace trước khi quyết định và cần thành phần xử lý có trạng thái. Nếu dữ liệu đã bị head sampler loại trước đó, tail sampler không có lại phần đã mất để xem xét. [OpenTelemetry Sampling](https://opentelemetry.io/docs/concepts/sampling/)

Với Collector có tail sampling, thêm các câu hỏi:

- Spans của cùng trace có tới nơi ra quyết định theo topology cần thiết không?
- Chờ đủ thời gian cho các nhánh dài và spans tới muộn chưa?
- Thành phần sampling có đủ bộ nhớ và năng lực xử lý không?
- Policy có match theo dữ liệu thực nhận không?
- Có một processor khác lọc trước nó không?
- Scale hoặc load balancing có thay đổi đường đi của cùng trace không?

Không coi cấu hình “giữ lỗi” là bảo đảm giữ mọi lỗi nếu spans chứa lỗi chưa tới sampler, tới quá muộn hoặc đã bị bỏ trước đó. Kiểm tra tập dữ liệu mà policy có cơ hội nhìn thấy.

Nếu hệ thống dùng Datadog SDK/Agent thuần, không tự suy rằng có tail sampler chỉ vì retention giữ được một số trace lỗi. Ingestion và retention cần đọc theo kiến trúc thực tế.

## 18. Phân biệt Live Search với dữ liệu đã index

Trace Explorer có Live Search cho mọi spans đã ingested trong cửa sổ 15 phút cuốn chiếu, khác với tìm kiếm trên spans đã index. Live Search không có nghĩa mọi spans ứng dụng tạo đều đã ingested. [Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/)

Với lượt thử mới:

1. Chọn đúng site/org và khoảng thời gian.
2. Xác nhận đang ở chế độ Live hay Indexed.
3. Bắt đầu bằng scope tối thiểu đủ tìm lượt thử.
4. Xem có đang chỉ liệt kê root/entry spans hay mọi spans.
5. Mở trace để xem cấu trúc, không chỉ đếm dòng trong danh sách.
6. Ghi Trace ID và dữ liệu quan trọng trước khi đổi cửa sổ.

Nếu span thấy ở Live nhưng sau đó không tìm theo attribute, xem retention/indexing trước khi sửa SDK.

Retention filters xử lý sau ingestion và không thay đổi dữ liệu đã gửi vào. Thứ tự filter có tác động. Span hiện trong context khi mở trace không nhất thiết được index để tìm độc lập. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Không dùng retention để chữa dữ liệu chưa tạo hoặc đã bị loại trước ingestion. Không gọi một trace “mất context” chỉ vì query trên span chưa được index không trả kết quả.

## 19. Đối chiếu volume theo đúng service và cơ chế

Datadog cung cấp estimated usage cho ingested bytes, spans, traces và indexed spans. Với ingested bytes, sampling_service quy phần dữ liệu về service ra quyết định sampling, khác service phát span; ingestion_reason giúp phân tích cơ chế ingestion. [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/)

Do đó, nếu B phát nhiều spans nhưng phần quyết định được quy về A, thay rule ở B có thể không tác động như dự kiến. Theo dõi cả nơi phát sinh và nơi quyết định khi nguồn hỗ trợ các dimension đó.

Dùng Ingestion Controls để xem cấu hình và volume theo service/origin, đồng thời kiểm tra vấn đề giới hạn tài nguyên hoặc cơ chế sampling liên quan. [Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/)

Đây là tín hiệu tổng hợp để chọn nơi điều tra. Nó không thay thế việc đối chiếu một trace qua từng ranh giới.

Trước và sau thay đổi, giữ cùng scope, độ dài cửa sổ và nhịp tải. Byte tăng có thể do nhiều spans hơn hoặc attributes lớn hơn; không suy trực tiếp sample rate chỉ từ byte.

Với trace metrics, custom span-based metrics và số kết quả tìm kiếm, cần xác định tập dữ liệu của từng loại trước khi so. Không dùng chênh lệch giữa hai tập khác nhau như bằng chứng duy nhất rằng trace đã mất.

## 20. Ba tình huống điều tra hoàn chỉnh

### A. Trace đứt ở HTTP client mới

A có entry span và client span; request rời A không có context. B vẫn tạo entry span nhưng dùng Trace ID mới. Hiện tượng bắt đầu khi thay client.

Giả thuyết ưu tiên là integration/inject ở client mới. Phép thử có phạm vi xác nhận client cũ có carrier, client mới không có; phía nhận và gateway giữ nguyên.

Biện pháp là cấu hình instrumentation tương thích hoặc inject theo SDK ở đúng điểm, rồi kiểm tra request thực rời A và entry B. Không chỉ thay header ở gateway từ một log ID.

Hoàn tất khi Trace ID liên tục, parent của B trỏ đúng span gửi, các nhánh retry cũng đạt và không tạo spans trùng.

### B. Tác vụ nền bắt đầu trace khác

Request đồng bộ đúng nhưng công việc trong executor có Trace ID mới. Context trước submit có, context tại task không có. Auto-instrumentation không bao phủ executor tùy biến đang dùng.

Đội dùng cơ chế capture/activate được hỗ trợ, đóng scope tại task và kiểm tra success, exception, cancellation. Họ cũng chạy hai tác vụ khác request trên cùng pool để kiểm tra không rò context.

Hoàn tất khi mỗi task nối đúng context theo thiết kế, vòng đời span đầy đủ và không gắn nhầm request.

### C. Sampling dự kiến cao nhưng tìm được rất ít

Service downstream có cấu hình dự kiến giữ nhiều, nhưng request mang quyết định từ upstream. Ngoài ra, người điều tra đang tìm trên dữ liệu indexed sau khi cửa sổ Live đã qua.

Đội tách hai câu hỏi: dữ liệu được ingest theo quyết định nào, và spans nào được index để query. Họ đối chiếu context, runtime rules, ingestion reason và chế độ tìm kiếm.

Biện pháp được chọn theo bằng chứng: thay chính sách đúng nơi quyết định nếu nhu cầu yêu cầu; cấu hình retention có phạm vi cho nhu cầu tìm kiếm. Không tăng mọi service lên 100%.

Hoàn tất khi hiểu rõ hai tỷ lệ, luồng cần bảo vệ quan sát được và tác động usage nằm trong kế hoạch.

## 21. Thử nghiệm có đối chứng và tiêu chí dừng

Một thử nghiệm tốt ghi rõ:

```text
Phạm vi: service/resource/môi trường cụ thể
Kỳ vọng: cấu trúc và quan hệ parent/link
Số lượt và cửa sổ: đủ cho giả thuyết cần kiểm tra
Cấu hình trước/sau: một thay đổi chính
Bằng chứng: nguồn, carrier, tracer, pipeline, Datadog
Chất lượng: lỗi hiếm, trace chậm, nhánh async cần bảo vệ
Volume: ingestion/indexing và tài nguyên liên quan
Owner, thời hạn, cách khôi phục
Điều kiện dừng: gắn nhầm context, mất luồng, overhead hoặc volume ngoài dự kiến
```

Không tạo lỗi lên production chỉ để hoàn thành một phép kiểm chứng. Dùng tình huống được phép trong môi trường phù hợp hoặc luồng lỗi đã biết.

Một phép thử forced keep có thể giúp quan sát một mẫu nhưng không xác minh chính sách sampling bình thường. Sau phép thử, kiểm tra lại điều kiện runtime thực và kết quả trên traffic phù hợp.

Khôi phục cấu hình chỉ tác động dữ liệu tiếp theo; nó không tạo lại spans đã không được thu thập. Vì vậy, cần thu bằng chứng của lượt thử trước khi thay đổi làm mất khả năng đối chiếu.

## 22. Mẫu hồ sơ điều tra

```text
Hiện tượng và thời điểm bắt đầu:
Site / organization / môi trường:
Đường nghiệp vụ và transport:
SDK/Agent/Collector cùng phiên bản:
Trace ID và dạng biểu diễn:
Span/parent/link mong đợi:
Spans thực thấy và chế độ tìm kiếm:

Context trước gửi:
Carrier rời nguồn:
Carrier tới đích:
Context sau extract:
Vòng đời span:
Kết quả writer/exporter:
Bằng chứng Agent/Collector:

Sampling tại điểm bắt đầu:
Rule/limiter/remote config có hiệu lực:
Collector policy nếu có:
Retention và scope query:
Giả thuyết:
Phép thử:
Kết quả:
Nguyên nhân được xác nhận:
Thay đổi, owner, thời hạn:
Kiểm chứng cấu trúc/chất lượng/usage:
Giới hạn còn lại:
```

Nếu cần hỗ trợ, cung cấp khoảng thời gian, phiên bản, sơ đồ tối thiểu, ID theo đúng định dạng và lỗi có liên quan. Lược bỏ bí mật và payload không cần thiết. Không tự động gửi toàn bộ debug logs hoặc gói chẩn đoán ra ngoài.

## 23. Kiểm chứng sau khi sửa

| Trục | Bằng chứng đạt |
| --- | --- |
| Propagation | Context qua ranh giới theo thiết kế |
| Quan hệ | Parent hoặc link đúng, không chỉ cùng Trace ID |
| Instrumentation | Thao tác mong đợi thực sự tạo span |
| Vòng đời | Finish và scope được quản lý ở mọi nhánh |
| Delivery | Pipeline liên quan nhận/gửi, không có lỗi chưa giải thích |
| Sampling | Biết điểm quyết định và cơ chế có hiệu lực |
| Search | Phân biệt được ingested, indexed và span context |
| Chất lượng | Lỗi hiếm, trace chậm và nhánh quan trọng còn điều tra được |
| Usage | Volume và tài nguyên không tăng ngoài dự kiến |

Một trace đẹp chưa chứng minh mọi đường đi đều đúng. Kiểm tra thêm nhánh retry, async hoặc queue liên quan, và ít nhất một rollout/restart nếu giả thuyết gắn với vòng đời.

Không dùng số lượng trace tăng làm tiêu chí duy nhất. Có thể đang tạo nhiều trace rời rạc hơn, nhiều spans trùng hoặc thêm instrumentation mà vẫn mất parent.

Kết quả điều tra cần nối được từ triệu chứng tới bằng chứng ranh giới, nguyên nhân, thay đổi và kiểm chứng. Nếu nguyên nhân chỉ là đọc nhầm chế độ tìm kiếm, ghi rõ cách đọc đúng và bổ sung runbook thay vì thay chính sách thu thập.

## 24. Bài thực hành

Dùng sơ đồ A → B → queue → C trong môi trường lab hoặc trên giấy. Vẽ cấu trúc kỳ vọng và ghi cho mỗi ranh giới: carrier, propagator, active context, parent/link, đường gửi và điểm sampling.

Phân tích các tình huống:

1. A có context nhưng request rời A không có header.
2. Header rời A có nhưng B không nhận.
3. B nhận hợp lệ nhưng chủ động tạo trace mới theo cấu hình.
4. B nối đúng, tác vụ executor mất context.
5. C nhận message có carrier nhưng chỉ một callback giữ parent.
6. Span được tạo nhưng chưa finish khi process kết thúc.
7. Một span thấy ở Live nhưng không tìm lại theo attribute trong Indexed.
8. Downstream rule khác kỳ vọng vì quyết định đến từ upstream.
9. Chỉ một số spans được giữ bởi cơ chế single-span.
10. Collector có policy sampling ở giữa nhưng chưa được đưa vào sơ đồ.

Với mỗi tình huống, viết một quan sát xác nhận, một giả thuyết, một phép thử nhỏ và tiêu chí hoàn tất. Không chọn “tăng tất cả sampling” làm câu trả lời chung.

Sản phẩm của bài tập là một quy trình có thể giao cho người trực khác thực hiện. Khi biết context đứt ở đâu, spans chưa được tạo hay chưa được giữ ở đâu, đội mới có thể sửa đúng lớp và duy trì khả năng điều tra mà không tăng thu thập một cách thiếu căn cứ.
