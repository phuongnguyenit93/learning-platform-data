# Vì sao hai cạnh A–B và B–C chưa chứng minh có một luồng A–B–C

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này giải thích cách diễn giải đồ thị phụ thuộc dịch vụ và xác minh một đường đi xuyên suốt bằng trace. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý dữ liệu trong pipeline Collector, lưu trữ và cung cấp khả năng truy vấn. Đồ thị dịch vụ giúp nhận ra các cặp dịch vụ có trao đổi dữ liệu, nhưng một đường nối gồm nhiều cạnh không tự động chứng minh rằng tất cả cạnh đó xuất hiện trong cùng một request hoặc cùng một hành trình nghiệp vụ.

Giả sử đồ thị cho thấy A gọi B và B gọi C. Ta có hai quan sát: đã có hoạt động giao tiếp giữa A và B; đã có hoạt động giao tiếp giữa B và C. Để kết luận có một luồng A → B → C, cần bằng chứng rằng trong cùng một trace, thao tác B nhận từ A có quan hệ nhân quả với thao tác B gọi C. Hai cạnh trong một đồ thị tổng hợp thường chỉ mô tả các quan hệ đã quan sát trong tập dữ liệu và khoảng thời gian được chọn. Chúng không nhất thiết lưu lại việc hai quan hệ có thuộc cùng trace, cùng request hoặc cùng nhánh thực thi hay không.

## 1. Đồ thị dịch vụ và đường đi của một trace là hai loại bằng chứng

Đồ thị dịch vụ (service dependency graph) biểu diễn các dịch vụ và những quan hệ giao tiếp được quan sát giữa chúng. Một cạnh có hướng A → B thường có nghĩa telemetry cho thấy A là phía gọi hoặc gửi và B là phía nhận, theo cách mà pipeline tạo đồ thị xác định. Cạnh có thể đi kèm số request, lỗi hoặc độ trễ tổng hợp.

Một trace biểu diễn một lần xử lý cụ thể. Trace gồm các span có Trace ID chung và quan hệ cha-con hoặc span link. Khi xem trace, người vận hành có thể kiểm tra request cụ thể đã đi qua những thao tác nào, span nào gọi span nào và các nhánh có chạy song song hay không.

| Bằng chứng | Trả lời được câu hỏi | Không tự chứng minh được |
|---|---|---|
| Cạnh A → B trên đồ thị dịch vụ | Có giao tiếp được quan sát từ A tới B trong tập dữ liệu | Một request cụ thể từ A đã tiếp tục tới C |
| Cạnh B → C trên đồ thị dịch vụ | Có giao tiếp được quan sát từ B tới C trong tập dữ liệu | Chính request B nhận từ A là request đã gọi C |
| Hai cạnh A → B và B → C | Đồ thị có đường đi về mặt cấu trúc qua B | Hai cạnh thuộc cùng Trace ID, cùng thao tác hoặc cùng nhánh |
| Trace có span của A, B và C | Các span có mặt trong cùng trace | Quan hệ cha-con nhất thiết tạo thành chuỗi A → B → C |
| Cây span thể hiện A gọi B và span B gọi C | Có quan hệ nhân quả được instrument theo chuỗi đó | Mọi request của A đều đi qua B rồi C |

Điểm cốt lõi là phân biệt **tính kề nhau trong đồ thị** với **quan hệ nhân quả trong một lần thực thi**. Đồ thị tổng hợp trả lời dịch vụ nào có liên hệ với dịch vụ nào trong tập quan sát. Trace trả lời một request cụ thể đã diễn ra như thế nào.

## 2. Vì sao hai cạnh có thể đến từ hai request khác nhau

Đồ thị dịch vụ thường được tổng hợp từ nhiều span hoặc nhiều trace trong một khoảng thời gian. Do đó, cạnh A → B có thể được tạo từ một nhóm request, trong khi cạnh B → C đến từ một nhóm request khác.

Ví dụ, trong cùng cửa sổ 10 phút:

- Một request từ A gọi B để tra cứu trạng thái đơn hàng. B xử lý xong và trả kết quả, không gọi C.
- Một tác vụ nền do B khởi chạy gọi C để đồng bộ dữ liệu. Tác vụ này không bắt nguồn từ request của A.
- Một request khác từ một dịch vụ D cũng gọi B, sau đó B gọi C để xử lý nghiệp vụ riêng.

Đồ thị tổng hợp vẫn có hai cạnh A → B và B → C. Tuy nhiên, không có bằng chứng rằng request đầu tiên từ A đi qua C.

~~~text
Trace T-101                         Trace T-202

A                                  B (scheduled-job)
└── A calls B                      └── B calls C
    └── B handles request              └── C handles sync

Đồ thị tổng hợp trong cùng cửa sổ:
A ─────> B ─────> C
~~~

Đường A → B → C trong hình cuối là đường đi trên đồ thị phụ thuộc đã tổng hợp. Nó không phải một trace được dựng từ hai trace riêng lẻ. Nếu dùng đồ thị để kết luận A phụ thuộc trực tiếp vào C trong mọi request, ta có thể thiết kế sai thứ tự triển khai, đánh giá sai blast radius hoặc chẩn đoán nhầm nguyên nhân latency.

## 3. Ngay cả cùng một Trace ID cũng chưa đủ để kết luận có chuỗi A–B–C

Tìm thấy span của A, B và C trong cùng một Trace ID là bằng chứng tốt hơn hai cạnh tổng hợp, nhưng vẫn cần đọc quan hệ giữa các span.

Một trace có thể chứa nhiều nhánh song song. Ví dụ A gọi B và đồng thời khởi chạy một nhánh khác; một tác vụ liên quan đến B hoặc C có thể được liên kết với trace qua span link hoặc context được truyền theo một mô hình bất đồng bộ. Các span có chung Trace ID nhưng không nhất thiết tạo thành chuỗi cha-con A → B → C.

Để xác minh chuỗi đồng bộ thông thường, cần thấy quan hệ tương ứng:

~~~text
Trace ID: T-303

A
└── A.client → B
    └── B.server
        └── B.client → C
            └── C.server
~~~

Trong mô hình này:

1. Span client của A đại diện cho lời gọi từ A tới B.
2. Span server của B nhận lời gọi và liên kết với span client của A.
3. Khi xử lý request đó, B tạo span client cho lời gọi tới C.
4. Span server của C nhận lời gọi từ span client của B.

Trace ID chung giúp nhận diện cùng trace. Parent Span ID cho biết quan hệ cha trực tiếp. Để xác nhận đường đi, cần kiểm tra đúng các span client/server được ghép cặp và cây span có quan hệ lồng nhau theo chuỗi mong đợi.

Nếu A và B cùng xuất hiện trong trace nhưng span B gọi C là một nhánh độc lập, ta không nên mô tả đó là B xử lý request từ A rồi gọi C. Có thể đó là một tác vụ khác được liên kết với trace hoặc một nhánh song song. Khi quan hệ được biểu diễn bằng span link, link cho biết có liên quan về ngữ cảnh nhưng không có nghĩa span được link là con trực tiếp hay nằm trong chuỗi gọi đồng bộ.

## 4. Cách kiểm tra quan hệ nhân quả trong trace

Khi cần chứng minh một luồng A → B → C, hãy mở trace cụ thể trong Jaeger và kiểm tra từ span gốc xuống từng cấp.

| Trường cần kiểm tra | Điều cần xác nhận |
|---|---|
| Trace ID | Các span thuộc cùng trace có cùng Trace ID |
| Span ID | Mỗi span có định danh riêng để đối chiếu |
| Parent Span ID | Span nhận hoặc span gọi có parent đúng với quan hệ dự kiến |
| Service name | Resource attribute xác định đúng A, B và C |
| Span kind | Phân biệt phía CLIENT, SERVER, PRODUCER, CONSUMER hoặc INTERNAL |
| Operation name | Nhận diện thao tác thực tế ở mỗi service |
| Start time / End time | Xác định thứ tự và khoảng chồng lấp của các thao tác |
| Span links | Nhận biết liên kết bất đồng bộ hoặc nhiều nguồn mà không nhầm thành cha-con |

Đối với HTTP hoặc RPC, một cách kiểm tra thường dùng là đối chiếu span CLIENT ở phía gọi với span SERVER ở phía nhận. Context được truyền qua W3C Trace Context, thường bằng header traceparent. Nếu propagation được cấu hình đúng, span phía nhận có thể tiếp tục trace và có quan hệ parent phù hợp với span phía gọi.

Với messaging, producer và consumer có thể được liên kết qua message context. Tùy mô hình xử lý, consumer span có thể tiếp tục trace hoặc được liên kết bằng span link. Không áp đặt quan hệ cha-con đồng bộ cho mọi hệ thống queue, nhất là khi consumer xử lý batch hoặc nhiều message từ nhiều trace.

Nếu trace không có đủ span hoặc Parent Span ID không khớp, hãy xem xét sampling, context propagation, instrumentation và pipeline export. Không nên suy diễn quan hệ chỉ từ tên service hoặc việc hai service cùng xuất hiện trong một trace.

## 5. Ví dụ: hai cạnh tồn tại nhưng không có request A–B–C

Một hệ thống thương mại điện tử có ba service:

- A là checkout-api.
- B là order-service.
- C là notification-service.

Trong một khoảng thời gian, đồ thị cho thấy A → B và B → C.

Kiểm tra trace cho thấy hai tình huống:

**Trace thứ nhất — request checkout**

~~~text
Trace ID: T-410

checkout-api (A)
└── POST /orders (CLIENT)
    └── order-service (B)
        └── POST /orders (SERVER)
            └── validate-order (INTERNAL)
~~~

Order service xác thực đơn và trả kết quả. Trace không có span gọi notification-service.

**Trace thứ hai — xử lý sự kiện đơn hàng**

~~~text
Trace ID: T-987

order-service (B)
└── order.created (PRODUCER)
    └── message broker
        └── notification-service (C)
            └── order.created (CONSUMER)
~~~

Trace thứ hai thể hiện một luồng phát và nhận message. Cạnh B → C được quan sát từ hoạt động messaging. Đây là một trace khác, có Trace ID khác với request checkout.

Đồ thị tổng hợp có thể hiển thị:

~~~text
checkout-api (A) ─────> order-service (B) ─────> notification-service (C)
~~~

Cách đọc đúng:

- A có gọi B trong request checkout.
- B có gửi sự kiện mà C nhận và xử lý.
- Hai quan hệ đã được quan sát trong cùng khoảng thời gian.
- Chưa có bằng chứng rằng request A gọi B rồi chờ C xử lý trong cùng hành trình đồng bộ.

Trong thực tế, sự kiện được phát sau khi lưu đơn hàng có thể là một phần của quy trình nghiệp vụ tổng thể. Tuy nhiên, nếu muốn chứng minh quan hệ giữa request checkout và xử lý notification, cần xem cơ chế truyền context, Trace ID, span link hoặc một correlation identifier nghiệp vụ được quản lý phù hợp. Đồ thị hai cạnh không tự cung cấp bằng chứng đó.

## 6. Đọc đúng cạnh trong service graph

Một cạnh trên service graph phụ thuộc vào cách pipeline tạo đồ thị và loại span được hỗ trợ. Với giao tiếp request/response, cạnh thường được suy ra từ span phía gọi và span phía nhận. Với messaging, cạnh có thể đại diện cho producer/consumer hoặc các quan hệ được connector hỗ trợ. Vì vậy, trước khi diễn giải một cạnh, hãy biết nó được tạo từ loại telemetry nào.

Các yếu tố cần xem:

**Chiều cạnh**

A → B thường mô tả A gọi hoặc gửi tới B. Đừng đảo chiều thành B gọi A chỉ vì B có span server hoặc vì tên operation của B xuất hiện trong trace. Hãy xem legend, nhãn và cách biểu diễn của giao diện đang dùng.

**Loại giao tiếp**

HTTP/RPC, database, messaging và internal span không có cùng ý nghĩa dependency. Một cạnh tới database có thể biểu diễn quan hệ giữa service và hệ thống lưu trữ, trong khi cạnh messaging thể hiện việc gửi/nhận bất đồng bộ. Đừng coi mọi cạnh là một lời gọi đồng bộ có thể nằm trên đường găng của request.

**Cửa sổ thời gian**

Cạnh A → B được quan sát trong 10:00–10:05 và cạnh B → C trong 10:05–10:10 có thể phản ánh hai giai đoạn khác nhau. Nếu đồ thị gộp cả hai khoảng thành một hình, đường nối không chứng minh hai cạnh cùng tồn tại trong một thời điểm hoặc cùng một request.

**Danh tính dịch vụ**

Các node thường được nhóm theo resource attribute như service.name. Nếu nhiều môi trường dùng cùng tên service, đồ thị có thể gộp các instance hoặc môi trường khác nhau. Ngược lại, tên service không nhất quán có thể làm một dịch vụ bị tách thành nhiều node. Kiểm tra environment, namespace, cluster và các resource attributes khác nếu pipeline có phát chúng.

**Sampling và dữ liệu thiếu**

Đồ thị chỉ phản ánh dữ liệu telemetry đã được thu thập và xử lý. Head sampling có thể loại trace tại SDK; Collector processor có thể lọc dữ liệu; lỗi export hoặc thiếu instrumentation có thể làm một số cạnh hoặc span không xuất hiện. Việc không thấy cạnh không chứng minh dependency không tồn tại; việc thấy cạnh cũng không chứng minh mọi request đều đi qua đó.

## 7. Service graph trong Jaeger v2 và nguồn dữ liệu

Jaeger v2 dựa trên OpenTelemetry Collector để tiếp nhận và xử lý telemetry. Việc hiển thị service graph phụ thuộc cách triển khai tạo và cung cấp dữ liệu đồ thị. Một số kiến trúc dùng service graph connector hoặc thành phần xử lý span để tạo metrics về quan hệ giữa các service, sau đó đưa metrics vào backend và giao diện trực quan hóa. Trace chi tiết vẫn là nguồn cần mở để xác minh một request cụ thể.

Vì vậy, cần phân biệt:

- **Trace storage/query:** lưu và truy vấn các span của trace để phân tích một lần thực thi.
- **Service graph data:** dữ liệu tổng hợp về quan hệ giữa các service, thường phục vụ quan sát lưu lượng, lỗi và latency giữa các cạnh.
- **Metrics:** số liệu tổng hợp theo khoảng thời gian, có thể không giữ Trace ID hoặc Parent Span ID của từng request.

Một biểu đồ quan hệ có thể lấy dữ liệu từ metrics và một trace có thể lấy từ trace storage. Hai nguồn này có thể dùng cùng telemetry đầu vào nhưng có độ chi tiết, thời hạn lưu trữ và sampling khác nhau. Không giả định nhấp vào một cạnh luôn có thể khôi phục duy nhất một trace đại diện, trừ khi triển khai có cơ chế liên kết rõ ràng.

Nếu service graph connector cần ghép span client/server hoặc producer/consumer, các span phải có đủ thông tin nhận diện service và context cần thiết. Thiếu một phía, thiếu resource service.name hoặc context không được truyền có thể làm cạnh không đầy đủ hoặc bị phân loại thành unknown. Hãy kiểm tra cấu hình connector, pipeline metrics và trace, cùng backend mà giao diện service graph truy vấn.

## 8. Quy trình chứng minh hoặc bác bỏ luồng A–B–C

Khi một sơ đồ cho thấy A → B → C và cần biết đó có phải một luồng nghiệp vụ thực tế hay không, hãy thực hiện theo các bước:

1. **Chốt phạm vi quan sát.** Ghi lại time range, cluster, namespace, environment và nguồn dữ liệu của service graph.
2. **Xác nhận từng cạnh.** Mở thông tin cạnh A → B và B → C nếu giao diện hỗ trợ; ghi nhận loại giao tiếp, số request, lỗi và latency.
3. **Chọn một request cụ thể.** Dùng Trace ID từ log, liên kết trace hoặc tiêu chí tìm kiếm phù hợp. Nếu không có Trace ID, tìm theo service, operation, thời gian và thuộc tính đã instrument.
4. **Mở trace trong Jaeger.** Kiểm tra trace có span từ A, B và C hay không.
5. **Kiểm tra cây span.** Xác nhận span B nhận từ A có quan hệ với span B gọi C. Kiểm tra Parent Span ID, span kind và service.name.
6. **Kiểm tra nhánh song song và span link.** Nếu B gọi C ở một nhánh độc lập hoặc thông qua message, mô tả đúng loại quan hệ thay vì kết luận chuỗi đồng bộ.
7. **So sánh nhiều trace.** Xác định luồng A–B–C có lặp lại, chỉ xảy ra với một operation hay chỉ xuất hiện ở một số môi trường.
8. **Ghi rõ mức độ bằng chứng.** Phân biệt cạnh tổng hợp đã quan sát, trace cụ thể đã xác minh và giả thuyết về quan hệ nghiệp vụ.

Có thể dùng bảng kiểm chứng sau để ghi kết quả:

| Câu hỏi | Bằng chứng cần có | Kết luận khi chưa có bằng chứng |
|---|---|---|
| A có gọi B không? | Span CLIENT của A ghép với span SERVER của B hoặc telemetry giao tiếp tương đương | Chỉ ghi nhận cạnh A → B trên đồ thị |
| B có gọi C không? | Span CLIENT của B ghép với span SERVER của C hoặc telemetry giao tiếp tương đương | Chỉ ghi nhận cạnh B → C trên đồ thị |
| Cả hai có trong cùng trace không? | Trace ID chung và các span tương ứng cùng xuất hiện | Hai cạnh có thể đến từ hai trace khác nhau |
| B gọi C trong lúc xử lý request từ A không? | Parent Span ID và cây span cho thấy span B gọi C nằm dưới span B nhận request từ A | Chưa chứng minh quan hệ nhân quả |
| Đây có phải luồng phổ biến không? | Nhiều trace đại diện cùng operation và cùng điều kiện cho kết quả nhất quán | Chỉ kết luận cho trace đã kiểm tra |

## 9. Phân biệt đường đi đồng bộ, bất đồng bộ và quan hệ nghiệp vụ

Một luồng A → B → C có thể có nhiều hình thức:

**Đường đi đồng bộ**

A gọi B qua HTTP/RPC; B xử lý request rồi gọi C trước khi trả kết quả. Trong trace, span B gọi C thường là hậu duệ của span B nhận request. Đây là bằng chứng phù hợp để nói request A đã đi qua B rồi gọi C.

**Đường đi bất đồng bộ**

A gọi B; B ghi dữ liệu và publish message; C nhận message sau đó. Hành trình nghiệp vụ có thể liên quan, nhưng request A có thể đã hoàn tất trước khi C xử lý. Trace context có thể được truyền qua message hoặc dùng span link để liên kết công việc. Không nên mô tả đây là một chuỗi gọi đồng bộ hoặc coi duration của C nằm trên thời gian phản hồi của A.

**Quan hệ nghiệp vụ nhưng không phải lời gọi trực tiếp**

A và C có thể cùng tham gia một quy trình thông qua event, scheduler hoặc workflow engine. Service graph có thể có đường đi qua B trong tập dữ liệu, nhưng quan hệ nghiệp vụ cần được xác minh bằng trace, event context hoặc correlation phù hợp. Một đường đi trên đồ thị không thay thế mô hình workflow.

Việc phân loại đúng giúp tránh đánh giá sai dependency và blast radius. Nếu C chỉ xử lý bất đồng bộ sau khi B phát event, sự cố ở C có thể làm chậm thông báo nhưng không nhất thiết làm request A timeout. Nếu B gọi C đồng bộ trên đường găng, lỗi ở C có thể trực tiếp ảnh hưởng latency hoặc availability của A.

## 10. Những kết luận sai thường gặp

| Kết luận vội | Vì sao không đủ căn cứ | Cách diễn giải chính xác |
|---|---|---|
| Có A → B và B → C nên A luôn phụ thuộc C | Hai cạnh có thể đến từ request hoặc trace khác nhau | Hai quan hệ đã được quan sát; cần kiểm tra trace cụ thể |
| A, B, C cùng xuất hiện trong một trace nên chắc chắn là chuỗi | Chúng có thể ở các nhánh song song hoặc liên kết bằng span link | Kiểm tra Parent Span ID và cây span |
| B có cạnh tới C nên mọi operation của B đều gọi C | Dependency có thể chỉ xảy ra với một operation hoặc điều kiện | Phân tích theo operation và nhóm request |
| Không thấy A → C nên A không thể liên quan C | Có thể A gọi gián tiếp qua B hoặc telemetry bị thiếu | Kiểm tra trace và độ đầy đủ của instrumentation |
| C không xuất hiện trong trace nên C không xử lý request | Sampling, propagation hoặc export có thể làm thiếu span | Kiểm tra các tầng telemetry và log tương quan |
| Cạnh có latency cao chứng minh B làm chậm A | Cạnh tổng hợp không cho biết ảnh hưởng trên từng request | Mở trace và xác định cạnh có nằm trên đường găng |
| Service graph là sơ đồ luồng nghiệp vụ | Đồ thị thường mô tả quan hệ giao tiếp đã quan sát | Dùng trace hoặc workflow telemetry để chứng minh luồng nghiệp vụ |

Khi báo cáo, dùng ngôn ngữ phản ánh đúng bằng chứng. Ví dụ: “Trong khoảng 15 phút, telemetry ghi nhận cạnh A → B và B → C” là kết luận dựa trên đồ thị. Chỉ khi đã kiểm tra trace và xác nhận quan hệ span mới nên viết: “Trace T cho thấy request từ A đi qua B và B gọi C.”

## 11. Checklist xác minh đường đi dịch vụ

- [ ] Đã ghi rõ time range, cluster, namespace và environment của đồ thị.
- [ ] Đã xác định cạnh là giao tiếp đồng bộ, messaging hay loại quan hệ khác.
- [ ] Không suy ra một request A–B–C chỉ từ hai cạnh tổng hợp A–B và B–C.
- [ ] Đã chọn trace cụ thể để xác minh.
- [ ] Trace ID của các span cần kiểm tra được đối chiếu.
- [ ] Parent Span ID cho thấy quan hệ nhân quả theo chuỗi mong đợi.
- [ ] Span kind và service.name được đọc đúng ở cả phía gọi và phía nhận.
- [ ] Span link và nhánh song song không bị nhầm thành quan hệ cha-con.
- [ ] Sampling, propagation và pipeline export được xem xét khi trace thiếu span.
- [ ] Đã phân biệt luồng đồng bộ với xử lý bất đồng bộ.
- [ ] Đã so sánh nhiều trace trước khi khái quát thành dependency phổ biến.
- [ ] Báo cáo tách biệt điều đã quan sát, điều đã xác minh và giả thuyết còn lại.

Hai cạnh A → B và B → C chứng minh rằng đồ thị đã ghi nhận hai quan hệ dịch vụ trong tập dữ liệu của nó. Chúng chưa chứng minh hai quan hệ thuộc cùng một request hoặc cùng một chuỗi nhân quả. Muốn khẳng định có luồng A → B → C, hãy mở trace cụ thể, kiểm tra Trace ID, Parent Span ID, span kind và nhánh thực thi; với messaging hoặc workflow bất đồng bộ, hãy xác định đúng span link và ranh giới thời gian. Cách diễn giải này giúp service graph trở thành bản đồ định hướng điều tra, còn trace cung cấp bằng chứng cho từng hành trình thực tế.
