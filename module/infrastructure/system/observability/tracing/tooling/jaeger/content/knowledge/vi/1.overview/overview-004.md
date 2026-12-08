# Khi nào dùng trace để điều tra lỗi, độ trễ và quan hệ giữa dịch vụ

## Mục tiêu: biến một request bất thường thành nguyên nhân có thể kiểm chứng

Trong hệ thống phân tán, một request có thể đi qua API gateway, nhiều dịch vụ, message broker, worker và cơ sở dữ liệu. Mỗi thành phần thường có log riêng và metric riêng. Khi người dùng báo một thao tác thất bại hoặc chậm, việc ghép các log bằng timestamp và tên máy có thể mất nhiều thời gian, đặc biệt khi request được xử lý đồng thời hoặc đi qua nhiều pod.

Distributed trace liên kết các thao tác có quan hệ với cùng một request hoặc một luồng công việc. Trace cho biết request bắt đầu ở đâu, đi qua những dịch vụ nào, span nào thất bại, thao tác nào chiếm thời gian và các lời gọi liên quan được thực hiện theo thứ tự nào. Jaeger v2 tiếp nhận và lưu các span, sau đó cung cấp khả năng tìm kiếm, xem timeline và khảo sát quan hệ giữa dịch vụ.

Bài học này giải thích khi nào nên dùng trace, cách chọn trace có giá trị điều tra, cách đọc bằng chứng trong Jaeger và cách tránh kết luận sai. Trọng tâm là ba câu hỏi vận hành:

1. **Lỗi xảy ra ở đâu?** Tìm span đầu tiên ghi nhận lỗi và xác định lỗi phát sinh tại dịch vụ hiện tại hay được truyền từ dependency.
2. **Độ trễ nằm ở đâu?** Xác định span hoặc nhánh công việc chi phối thời gian hoàn tất request, sau đó tách thời gian chờ mạng, xử lý, queue và truy vấn dữ liệu.
3. **Các dịch vụ liên quan với nhau thế nào?** Dựng lại đường đi của request, nhận diện dependency quan trọng và đánh giá phạm vi ảnh hưởng khi một dịch vụ gặp sự cố.

## Khi nào trace hữu ích hơn log hoặc metric?

Ba tín hiệu observability bổ sung cho nhau. Metric cho biết xu hướng và mức độ của vấn đề; trace chỉ ra một request cụ thể đã đi qua những bước nào; log cung cấp thông điệp chi tiết tại một thời điểm hoặc một thành phần.

| Câu hỏi vận hành | Tín hiệu nên bắt đầu | Vai trò của trace |
|---|---|---|
| Tỷ lệ lỗi của API tăng đột ngột? | Metric tỷ lệ lỗi và số request | Chọn các request lỗi để tìm span đầu tiên có status Error và dịch vụ liên quan. |
| p95/p99 latency tăng? | Histogram độ trễ theo dịch vụ hoặc operation | Mở trace chậm để xác định nhánh công việc chi phối thời gian. |
| Một dependency có thể đang gây ảnh hưởng dây chuyền? | Metric lỗi/latency theo dịch vụ, cảnh báo và service map | Theo dõi các request đi qua dependency đó và tìm caller bị ảnh hưởng. |
| Một request cụ thể thất bại? | Trace ID từ response, log hoặc correlation field | Ghép các span của request và xác định vị trí lỗi trong chuỗi gọi. |
| Một pod có hành vi bất thường? | Metric và log theo pod/container | Dùng resource attributes trong span để so sánh trace từ pod đó với pod khỏe mạnh. |
| Một job bất đồng bộ xử lý lâu? | Metric queue depth, tuổi message và throughput | Xem span producer/consumer, thời gian chờ và quan hệ giữa các bước xử lý. |

Trace đặc biệt hữu ích khi cần trả lời câu hỏi có cấu trúc quan hệ: “request này đã gọi những ai?”, “thời gian bị tiêu tốn ở nhánh nào?” hoặc “lỗi bắt đầu ở bước nào?”. Log thường hữu ích hơn khi cần nội dung lỗi chi tiết; metric phù hợp để phát hiện sự thay đổi trên toàn hệ thống và cảnh báo trước khi người dùng báo lỗi.

Không phải vấn đề nào cũng cần trace. Nếu CPU của một tiến trình luôn ở mức cao, profiling có thể chỉ ra hàm tiêu thụ CPU tốt hơn. Nếu ổ đĩa đầy, metric dung lượng và log hệ thống thường là điểm bắt đầu thích hợp. Trace phát huy tác dụng khi vấn đề gắn với một request, một luồng xử lý hoặc quan hệ giữa nhiều thành phần.

## Hiểu dữ liệu cần đọc trong một trace

Trace là tập hợp các span có cùng `trace_id`. Span biểu diễn một thao tác có thời điểm bắt đầu, kết thúc và ngữ cảnh. Quan hệ cha-con thể hiện cấu trúc xử lý; mỗi span có `span_id` riêng và có thể chứa thuộc tính, event, trạng thái cùng liên kết đến span khác.

| Trường | Cách dùng khi điều tra |
|---|---|
| `trace_id` | Định danh toàn bộ hành trình; dùng để đối chiếu với log hoặc response nếu hệ thống có ghi nhận. |
| `span_id` | Định danh một thao tác cụ thể, hữu ích khi đối chiếu log của một dịch vụ. |
| `parent_span_id` | Xác định span cha và vị trí của thao tác trong cây trace. |
| `service.name` | Cho biết dịch vụ phát ra span; cần ổn định giữa các pod và phiên bản. |
| `name` | Mô tả operation, ví dụ `POST /orders` hoặc `SELECT orders`. |
| `kind` | Phân biệt `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER`. |
| `start_time`, `end_time` | Xác định thời điểm và thời lượng span trên timeline. |
| `status` | Cho biết thao tác được đánh dấu lỗi hay thành công. |
| `attributes` | Bổ sung HTTP method/status, database operation, messaging destination, pod, namespace hoặc thông tin nghiệp vụ an toàn. |
| `events` | Ghi sự kiện có timestamp, ví dụ exception hoặc một mốc trong vòng đời thao tác. |
| `links` | Liên kết span với một trace/span khác khi quan hệ không phải cây cha-con đơn giản. |

`Resource` mô tả nguồn phát telemetry, thường chứa `service.name`, `service.version`, môi trường triển khai và thuộc tính Kubernetes như namespace, pod hoặc container. Khi điều tra sau một lần rollout, `service.version` và thông tin workload giúp so sánh phiên bản mới với phiên bản trước. Nếu mọi pod dùng cùng một `service.name`, Jaeger có thể nhóm chúng thành một dịch vụ; thuộc tính pod giúp khoanh vùng instance cụ thể.

### Span cha và span con không phải lúc nào cũng là thời gian cộng dồn

Thời lượng span cha thường bao gồm khoảng thời gian mà span con đang chạy. Nếu một request gọi đồng thời ba dependency, các span con có thể chồng lấp trên timeline. Cộng thời lượng của chúng sẽ lớn hơn thời gian thực tế của request. Khi phân tích latency, cần nhìn timeline và critical path thay vì cộng tất cả thời lượng span.

Span `CLIENT` thường mô tả phía gọi ra, còn span `SERVER` mô tả phía nhận request. Hai span tương ứng có thể nằm ở hai dịch vụ nhưng liên kết trong cùng trace nhờ context propagation. Với xử lý bất đồng bộ, `PRODUCER` và `CONSUMER` mô tả phát và nhận message; quan hệ có thể được biểu diễn bằng context hoặc span link tùy mô hình xử lý.

## Quy trình bắt đầu điều tra trong Jaeger

Một trace tốt cần có phạm vi tìm kiếm đủ hẹp để tránh lẫn request không liên quan. Khi nhận cảnh báo hoặc báo cáo sự cố, hãy ghi lại thời gian, dịch vụ/operation bị ảnh hưởng, môi trường, phiên bản triển khai và một định danh request nếu có.

Quy trình thực hành:

1. **Xác định triệu chứng:** lỗi tăng, latency tăng, một dịch vụ mất kết nối hay một luồng bất đồng bộ bị trễ.
2. **Chọn dịch vụ và operation:** bắt đầu ở dịch vụ nhận request hoặc dịch vụ mà metric cảnh báo chỉ ra.
3. **Giới hạn khoảng thời gian:** chọn time range bao quanh sự cố, có tính đến múi giờ và thời gian đồng bộ giữa các hệ thống.
4. **Thêm bộ lọc:** dùng service, operation, duration, tag hoặc trạng thái lỗi khi các trường đó có sẵn trong UI và dữ liệu đã được instrument.
5. **Chọn mẫu đại diện:** mở một trace lỗi hoặc trace chậm, sau đó so sánh với trace thành công có cùng operation và điều kiện gần tương đương.
6. **Đọc từ root đến leaf:** xác định span gốc, lần theo các nhánh con, chú ý span có status Error, thời lượng bất thường và event tại thời điểm lỗi.
7. **Đối chiếu bằng chứng:** dùng `trace_id`, `span_id`, timestamp, service version và resource attributes để tìm log hoặc metric liên quan.
8. **Kiểm chứng giả thuyết:** tìm thêm trace tương tự, kiểm tra một pod/phiên bản khác hoặc chạy lại request kiểm soát trước khi kết luận.

Không nên chỉ chọn trace có thời lượng dài nhất rồi kết luận đó là nguyên nhân chung. Một trace đơn lẻ có thể bị ảnh hưởng bởi cache miss, dữ liệu lớn, retry hoặc một sự cố ngắn hạn. Hãy xem nhiều trace trong cùng nhóm và đối chiếu với metric tổng thể.

## Dùng trace để điều tra lỗi

### Tìm span đầu tiên phát sinh lỗi

Khi một request trả về HTTP 500, hãy mở trace và tìm span có status `Error`, exception event hoặc thuộc tính HTTP/database cho thấy thao tác thất bại. Bắt đầu từ span lỗi gần gốc nhất theo thời gian và quan hệ nhân quả, sau đó lần theo span cha để hiểu lỗi được truyền ngược lên như thế nào.

Ví dụ, gateway trả về 502 vì `checkout-service` không nhận được phản hồi từ `payment-service`. Trace có thể cho thấy:

```text
api-gateway       SERVER   status=Error  0 ms ---------------- 820 ms
└── checkout      SERVER   status=Error  8 ms --------------- 790 ms
    └── payment   CLIENT   status=Error  35 ms -------------- 760 ms
        └── payment SERVER status=Error  42 ms -- 710 ms
            └── database CLIENT status=Error  80 ms -- 690 ms
```

Trong ví dụ này, lỗi quan sát được ở gateway và checkout có thể chỉ là hậu quả. Span database là nơi ghi nhận lỗi đầu tiên trong nhánh, nên cần xem exception event, database operation và log cùng `span_id` để xác định nguyên nhân cụ thể. Nếu database span không có chi tiết đủ dùng, trace giúp khoanh vùng thao tác và thời điểm để chuyển sang log hoặc hệ thống database.

### Phân biệt lỗi gốc và lỗi lan truyền

Một lỗi có thể được ghi nhận ở nhiều tầng. Khi downstream trả lỗi, upstream có thể đặt status Error cho span của lời gọi client và cho span xử lý request. Vì thế, số span lỗi không đồng nghĩa với số nguyên nhân độc lập.

Hãy phân biệt:

- **Lỗi phát sinh:** thao tác đầu tiên không hoàn thành đúng, ví dụ truy vấn database timeout hoặc dependency từ chối kết nối.
- **Lỗi truyền lên:** dịch vụ gọi nhận lỗi và trả lỗi tương ứng cho caller.
- **Lỗi do chính sách:** timeout, retry exhaustion, circuit breaker hoặc validation ở một tầng có thể tạo lỗi dù dependency vẫn khỏe.
- **Lỗi được xử lý:** ứng dụng bắt exception và dùng fallback; span có thể chứa event hoặc thuộc tính cho thấy sự cố nhưng status cuối cùng có thể không phải Error.

Đừng giả định mọi HTTP 4xx đều là lỗi hệ thống. `404` có thể là kết quả nghiệp vụ hợp lệ, còn `429` có thể là throttling theo chính sách. Ngược lại, một thao tác có thể thất bại dù không có HTTP status, ví dụ message processing bị retry hoặc database transaction rollback. Hãy đọc operation, status, attributes và ngữ cảnh nghiệp vụ cùng nhau.

### Dùng exception event và log để xác nhận

OpenTelemetry semantic conventions mô tả cách ghi exception và thuộc tính HTTP, database, messaging. Khi instrumentation ghi exception event, hãy xem loại exception, thông điệp an toàn, timestamp và vị trí phát sinh nếu có. Sau đó dùng `trace_id`/`span_id` để tìm log tương ứng.

Trace không thay thế stack trace đầy đủ hay log chi tiết. Tránh ghi token, cookie, password, dữ liệu thanh toán hoặc thông tin định danh cá nhân vào span attributes và exception message. Nếu cần correlation, chỉ dùng định danh đã được kiểm soát và có thời hạn lưu phù hợp.

## Dùng trace để tìm nguyên nhân độ trễ

### Phân biệt thời gian toàn request và thời gian từng thao tác

Khi p95 hoặc p99 latency tăng, hãy chọn trace có duration nằm trong vùng chậm và so sánh với trace bình thường cùng operation. Trên timeline, tìm nhánh kéo dài gần hết thời gian request. Span có duration lớn chưa chắc là nguyên nhân: nó có thể là span cha bao gồm nhiều thao tác con hoặc một nhánh chờ đồng thời.

Một ví dụ:

```text
POST /checkout       0 ms -------------------------------------- 900 ms
├── validate-cart   20 ms --- 90 ms
├── inventory      100 ms -------- 280 ms
└── payment        110 ms -------------------------------- 850 ms
    ├── authorize  130 ms ---------------------------- 790 ms
    └── db query   180 ms --- 260 ms
```

Trong trace này, `payment` chi phối thời gian request. Database query chỉ chiếm một đoạn ngắn; cần mở span `authorize` và kiểm tra lời gọi ra ngoài, retry, timeout hoặc xử lý nội bộ. Nếu chỉ nhìn tổng thời lượng span cha `payment`, có thể quy nhầm nguyên nhân cho database.

### Tìm critical path và các kiểu chờ

Critical path là chuỗi thao tác quyết định thời điểm request có thể hoàn tất. Trong nhánh tuần tự, span con chậm thường kéo dài span cha. Trong nhánh song song, nhánh hoàn tất muộn nhất thường chi phối thời gian tổng, dù những nhánh khác cũng có thể tiêu thụ nhiều tài nguyên.

Các mẫu thường gặp:

| Dấu hiệu trên trace | Khả năng cần kiểm tra |
|---|---|
| Một span `CLIENT` kéo dài và span `SERVER` phía nhận cũng kéo dài | Xử lý tại dependency, network hoặc queue ở phía nhận. |
| Span `CLIENT` kéo dài nhưng không có span `SERVER` tương ứng | DNS/connect timeout, lỗi mạng, context không được truyền, sampling hoặc instrumentation ở server. |
| Span database chiếm phần lớn critical path | Query chậm, lock contention, connection pool, thiếu index hoặc database quá tải. |
| Nhiều span retry lặp lại | Dependency không ổn định, timeout quá ngắn hoặc retry policy gây khuếch đại tải. |
| Khoảng trống dài trước span consumer | Message chờ trong broker, consumer thiếu năng lực hoặc lịch chạy worker. |
| Nhiều nhánh song song nhưng một nhánh hoàn tất muộn | Nhánh chậm nhất đang quyết định latency cuối cùng; kiểm tra dependency của nhánh đó. |
| Span nội bộ dài nhưng không có span con | Cần instrument chi tiết hơn hoặc dùng profiling/log để tìm đoạn code tốn thời gian. |

### Phân biệt latency do ứng dụng, mạng và hệ thống phụ thuộc

Một span client thường bao gồm nhiều thành phần: chờ lấy connection, DNS, thiết lập kết nối, truyền request, chờ phản hồi và xử lý response. Một span server thường bao gồm thời gian server nhận request đến lúc hoàn tất xử lý. Nếu client span dài hơn đáng kể server span tương ứng, phần chênh lệch có thể nằm ở mạng, proxy, queue, kết nối hoặc thời gian trước/sau server instrumentation. Đây là dấu hiệu để điều tra tiếp, không phải phép đo chính xác tuyệt đối của network latency.

Các timestamp giữa máy có thể lệch do clock skew. Trước khi diễn giải khoảng thời gian rất nhỏ hoặc thứ tự span sát nhau, kiểm tra đồng bộ thời gian trên node và cách Jaeger hiển thị trace. Không kết luận một dịch vụ xử lý trước dịch vụ khác chỉ dựa vào vài millisecond nếu đồng hồ giữa các máy không đáng tin cậy.

### So sánh latency theo nhóm thay vì một trace

Một trace đơn lẻ giải thích một request. Metric histogram hoặc truy vấn nhóm trace mới cho biết vấn đề ảnh hưởng đến bao nhiêu request. Hãy so sánh trace bình thường và trace chậm theo cùng operation, phiên bản, vùng triển khai hoặc loại request. Nếu chỉ một số trace chậm, kiểm tra dữ liệu đầu vào, cache miss, pod cụ thể và retry. Nếu đa số trace cùng chậm tại một dependency, kiểm tra tải hoặc thay đổi của dependency đó.

## Dùng trace để hiểu quan hệ giữa các dịch vụ

### Dựng lại đường đi của request

Một trace hoàn chỉnh cho thấy request đi từ service nào đến service nào. Dựa trên `service.name`, span kind và quan hệ cha-con, có thể nhận diện caller, callee và các thao tác nội bộ. Khi nhiều trace cùng thể hiện một đường đi, ta có bằng chứng về dependency thực tế trong thời gian quan sát.

Ví dụ, một checkout có thể gọi inventory và payment song song, sau đó phát message để fulfillment xử lý bất đồng bộ. Trace của request đồng bộ có thể kết thúc sau khi message được publish; trace consumer có thể liên kết bằng trace context hoặc span link. Không phải mọi công việc bất đồng bộ đều nằm trong một cây span duy nhất.

### Service dependency graph có thể và không thể cho biết điều gì

Service dependency graph giúp nhìn tổng quan các dịch vụ giao tiếp với nhau, phát hiện node trung tâm và ước lượng phạm vi ảnh hưởng khi một dependency có sự cố. Tuy nhiên, graph phụ thuộc vào dữ liệu instrument và cách hệ thống tạo/hiển thị quan hệ. Cần có `service.name` nhất quán và span client/server hoặc thông tin messaging đủ để nhận diện quan hệ. Một số chế độ hiển thị graph cần span metrics hoặc service graph metrics được tạo bởi pipeline tương ứng; không nên giả định chỉ cần có trace storage là mọi dashboard graph sẽ tự xuất hiện.

Graph là bản tóm tắt quan hệ trong tập dữ liệu và khoảng thời gian đã quan sát. Nó không chứng minh mọi đường gọi có thể xảy ra, không thể hiện dependency chưa được instrument và có thể bỏ qua traffic quá ít hoặc đã bị sampling loại. Hãy mở trace cụ thể để kiểm tra đường đi trước khi thay đổi kiến trúc hoặc tuyên bố một dịch vụ là nguyên nhân.

### Xác định blast radius

Khi một dịch vụ bị lỗi, trace từ nhiều caller cho thấy những luồng nghiệp vụ nào bị ảnh hưởng. Một dependency được nhiều service gọi có thể là điểm có blast radius lớn. Ngược lại, một service chỉ phục vụ một chức năng ít quan trọng có thể có phạm vi ảnh hưởng hẹp hơn.

Trong lúc điều tra:

1. Tìm các trace lỗi có chứa dependency nghi vấn.
2. Nhóm theo dịch vụ gọi và operation để xác định caller bị ảnh hưởng.
3. So sánh tỷ lệ lỗi và latency của caller với trace không đi qua dependency đó.
4. Kiểm tra liệu caller có fallback, cache, retry hoặc circuit breaker hay không.
5. Đối chiếu với metric của dependency để phân biệt lỗi nội bộ với lỗi do tải hoặc kết nối.

Không dùng graph đơn lẻ để quyết định thứ tự khôi phục dịch vụ. Cần kết hợp mức độ ảnh hưởng đến người dùng, lưu lượng, SLO, khả năng fallback và phụ thuộc dữ liệu.

## Các tình huống thực hành

### Tình huống 1: checkout trả lỗi sau khi triển khai phiên bản mới

**Triệu chứng:** sau rollout, tỷ lệ HTTP 500 của `checkout-service` tăng. Metric cho thấy lỗi tập trung ở một số pod chạy phiên bản mới.

**Cách điều tra:**

1. Trong Jaeger, chọn `checkout-service` và operation xử lý checkout trong khoảng thời gian sau rollout.
2. Lọc các trace có span lỗi, sau đó nhóm theo `service.version` hoặc thuộc tính pod nếu đã được instrument.
3. Mở một trace lỗi và xác định span đầu tiên có status Error.
4. Nếu lỗi nằm ở span `CLIENT` gọi `payment-service`, mở span server tương ứng và đọc status, exception event cùng attributes.
5. So sánh với trace thành công từ phiên bản cũ hoặc pod khỏe mạnh.
6. Dùng `trace_id`/`span_id` tìm log ứng dụng để xác nhận lỗi cấu hình, serialization, timeout hoặc tương thích API.

**Kết luận cần có:** lỗi xuất hiện ở phiên bản nào, operation nào, bước nào và có bằng chứng nào từ span/log hỗ trợ. Nếu trace cho thấy payment thành công nhưng checkout vẫn trả lỗi, cần điều tra phần xử lý sau lời gọi payment thay vì quy lỗi cho dependency.

### Tình huống 2: p99 của API tăng do một nhánh phụ thuộc chậm

**Triệu chứng:** p99 latency của `GET /product` tăng mạnh, trong khi median gần như không đổi.

**Cách điều tra:**

1. Chọn một số trace thuộc vùng p99 và một số trace bình thường của cùng operation.
2. So sánh các nhánh `catalog`, `pricing` và `recommendation` trên timeline.
3. Nếu `recommendation` chỉ chậm ở một số trace, kiểm tra span con, cache, remote call và retry.
4. Xem `service.version`, pod và attributes an toàn để xác định vấn đề có tập trung ở một instance không.
5. Đối chiếu metric latency và error rate của recommendation cùng thời điểm.

**Kết luận cần có:** nhánh nào nằm trên critical path, sự chậm trễ có xuất hiện ở phần lớn request hay chỉ ở một nhóm nhỏ, và bằng chứng cho thấy nguyên nhân nằm ở ứng dụng hay dependency. Nếu nhánh recommendation không nằm trên critical path do được gọi bất đồng bộ sau response, nó có thể không giải thích p99 của request.

### Tình huống 3: message được publish nhưng xử lý hoàn tất muộn

**Triệu chứng:** người dùng gửi yêu cầu thành công nhưng trạng thái xử lý nền cập nhật chậm.

**Cách điều tra:**

1. Mở trace producer để xác định thời điểm publish và destination.
2. Tìm trace consumer liên quan bằng context propagation, span link hoặc định danh message đã được kiểm soát.
3. So sánh thời điểm publish, thời điểm consumer bắt đầu và thời điểm xử lý kết thúc.
4. Nếu khoảng chờ trước consumer dài, kiểm tra queue depth, oldest message age, số consumer và throughput.
5. Nếu consumer bắt đầu nhanh nhưng span xử lý dài, mở các span con để tìm database, API hoặc lock chậm.

**Kết luận cần có:** độ trễ nằm ở thời gian chờ trong broker hay thời gian xử lý sau khi consumer nhận message. Trace chỉ cho thấy phần đã được instrument; metric broker vẫn cần thiết để đo chính xác backlog và năng lực tiêu thụ.

## Sampling và giới hạn của bằng chứng

Sampling quyết định trace nào được giữ lại. Head-based sampling đưa ra quyết định sớm ở SDK; tail-based sampling quyết định sau khi Collector nhận được span. Cả hai ảnh hưởng đến dữ liệu mà người điều tra nhìn thấy.

Nếu một trace không xuất hiện, không thể kết luận request đó chưa xảy ra. Nó có thể bị sampler loại, exporter không gửi được, Collector lọc bỏ, storage từ chối ghi hoặc query đang tìm sai khoảng thời gian. Khi dùng head sampling với tỷ lệ thấp, trace lỗi hiếm có thể không được giữ lại. Tail sampling có thể ưu tiên lỗi hoặc latency cao, nhưng cần Collector nhận đủ span, giữ trạng thái theo trace và định tuyến span cùng trace đến đúng sampler instance.

Khi phân tích:

- Xác nhận sampling policy và tỷ lệ giữ trace của dịch vụ liên quan.
- Kiểm tra Collector/exporter dropped spans, retry, queue và lỗi storage.
- Nếu dùng tail sampling, kiểm tra timeout chờ trace, memory pressure và routing theo `trace_id`.
- Không suy ra tỷ lệ lỗi toàn hệ thống từ tập trace đã sampling nếu chưa biết cơ chế sampling có thiên lệch hay không.
- Với sự cố quan trọng, cân nhắc chính sách giữ trace lỗi/trace chậm và kiểm tra chi phí storage trước khi tăng tỷ lệ.

Một trace thiếu span có thể khiến quan hệ caller/callee trông như bị đứt. Hãy kiểm tra sampling và context propagation trước khi kết luận dịch vụ không được gọi.

## Context propagation và chất lượng trace

Để ghép các span từ nhiều tiến trình, ứng dụng cần truyền trace context qua ranh giới dịch vụ. Với HTTP, W3C Trace Context thường sử dụng header `traceparent`; `tracestate` có thể mang thông tin vendor. Với message broker, context cần được inject vào metadata/header của message và extract khi consumer nhận.

Các lỗi thường gặp gồm:

- Một dịch vụ tạo trace mới cho mỗi request downstream thay vì tiếp tục context hiện tại.
- Middleware không inject/extract header hoặc proxy xóa header.
- Worker xử lý message không khôi phục context từ metadata.
- Instrumentation tự động và instrument thủ công tạo span trùng hoặc đặt sai parent.
- `service.name` không ổn định, khiến cùng một dịch vụ bị tách thành nhiều service trên UI.

Chất lượng span cũng phụ thuộc vào tên và thuộc tính. Tên operation nên ổn định; không nhúng user ID, order ID hoặc giá trị động vào tên span vì sẽ làm tăng cardinality và khó nhóm dữ liệu. Attributes nên chứa thông tin đủ để phân loại, ví dụ HTTP method, route template, status code, database system, messaging destination, service version và workload identity. Tránh ghi dữ liệu bí mật hoặc payload nhạy cảm.

## Điều tra trên Kubernetes

Trace giúp liên kết hành vi ở cấp request với workload đang chạy. Khi instrument đúng, resource attributes có thể cho biết service, namespace, pod, container, node, deployment và phiên bản ứng dụng.

Khi một số request lỗi hoặc chậm:

1. So sánh trace theo `service.version`, namespace và pod để xác định vấn đề tập trung ở một rollout hoặc instance.
2. Đối chiếu thời điểm span với pod restart, rollout, autoscaling event và thay đổi cấu hình.
3. Nếu span client không có server span tương ứng, kiểm tra Kubernetes Service/EndpointSlice, DNS, NetworkPolicy, sidecar/proxy và receiver OTLP.
4. Nếu nhiều span cùng một dependency chậm, kiểm tra resource pressure, connection pool, quota và metric của workload đó.
5. Kiểm tra collector agent/gateway có nhận và chuyển tiếp dữ liệu ổn định; xem log exporter, queue và dropped spans.

Không nên thêm toàn bộ label Kubernetes có cardinality cao vào mọi span. Chọn các thuộc tính cần cho điều tra, bảo đảm chúng được chuẩn hóa và kiểm soát kích thước dữ liệu.

## Runbook ngắn cho ba loại sự cố

| Loại sự cố | Bắt đầu ở đâu | Bằng chứng cần thu thập | Hướng xác minh tiếp |
|---|---|---|---|
| Tỷ lệ lỗi tăng | Metric lỗi → trace lỗi của operation bị ảnh hưởng | Span lỗi đầu tiên, exception/status, trace ID, service version | Log cùng span, dependency health, thay đổi rollout/cấu hình |
| p95/p99 tăng | Histogram latency → trace chậm | Critical path, span dài, retry, khoảng chờ, pod/version | Metric dependency, database, queue, network và profiling khi cần |
| Quan hệ dịch vụ bất thường | Service graph hoặc trace đại diện | `service.name`, span kind, parent/links, caller/callee | Context propagation, instrumentation, sampling và traffic thực tế |

Trong incident, ghi lại trace ID, thời gian UTC, service/operation, phiên bản và kết luận tạm thời. Khi chuyển sự cố cho đội phụ trách dependency, cung cấp một trace đại diện và span cụ thể thay vì chỉ gửi ảnh chụp timeline. Điều đó giúp đội nhận sự cố tìm đúng request và kiểm tra log tương ứng.

## Những sai lầm thường gặp khi đọc trace

- **Coi span cha dài là nguyên nhân:** span cha có thể bao gồm thời gian của các span con. Hãy mở nhánh và xác định critical path.
- **Cộng duration của các span song song:** duration có thể chồng lấp; đọc timeline theo thời gian thực.
- **Coi mọi span Error là nguyên nhân riêng:** lỗi upstream có thể chỉ truyền lại lỗi downstream.
- **Coi trace không có là request không tồn tại:** sampling hoặc lỗi ingest có thể làm mất dữ liệu.
- **Kết luận graph là bản đồ đầy đủ:** graph chỉ phản ánh telemetry được thu thập trong khoảng quan sát.
- **Bỏ qua context propagation:** mất trace context làm đứt quan hệ giữa các dịch vụ.
- **Dựa vào timestamp rất sát nhau:** clock skew giữa node có thể làm sai thứ tự quan sát.
- **Dùng trace thay cho mọi công cụ:** log, metric, profiling và dữ liệu broker/database vẫn cần thiết để xác nhận nguyên nhân.
- **Ghi quá nhiều thuộc tính:** dữ liệu nhạy cảm và cardinality cao làm tăng rủi ro bảo mật, chi phí và khó truy vấn.

## Checklist trước khi kết luận nguyên nhân

- [ ] Đã chọn đúng môi trường, service, operation và khoảng thời gian.
- [ ] Đã xem trace lỗi/chậm cùng trace bình thường để đối chiếu.
- [ ] Đã xác định span gốc, span lỗi đầu tiên hoặc critical path.
- [ ] Đã kiểm tra span kind, parent-child, links và context propagation.
- [ ] Đã xem status, attributes, events và resource attributes liên quan.
- [ ] Đã xác định ảnh hưởng của sampling và khả năng thiếu span.
- [ ] Đã đối chiếu trace với log, metric hoặc dữ liệu của dependency.
- [ ] Đã kiểm tra phiên bản, pod và thay đổi triển khai nếu sự cố xảy ra trên Kubernetes.
- [ ] Kết luận có bằng chứng từ nhiều trace hoặc tín hiệu độc lập, không dựa trên một trace đơn lẻ.

## Ghi nhớ

Trace là công cụ thích hợp khi cần điều tra một request xuyên qua nhiều thành phần. Với lỗi, hãy tìm span đầu tiên phát sinh lỗi rồi phân biệt lỗi gốc với lỗi truyền lên. Với độ trễ, hãy đọc timeline và critical path, không cộng duration của các span chồng lấp. Với quan hệ dịch vụ, hãy kết hợp trace, span kind, context propagation và dependency graph, đồng thời nhớ rằng sampling và instrumentation quyết định phần nào của hệ thống được nhìn thấy.

Jaeger giúp biến các span đã thu thập thành bằng chứng có thể khảo sát. Kết luận vận hành đáng tin cậy cần ghép trace với log, metric, trạng thái workload và kiểm chứng trên nhiều request.

## Tài liệu tham khảo

- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): tìm kiếm và xem trace trong Jaeger.
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): các thành phần collector, query, storage và mô hình triển khai.
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): head sampling, remote sampling và tail sampling.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span và context propagation.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): quy ước thuộc tính cho HTTP, database, messaging, exception và resource.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): chuẩn truyền trace context qua ranh giới dịch vụ.
- [OpenTelemetry Collector – Architecture](https://opentelemetry.io/docs/collector/architecture/): pipeline receiver, processor và exporter.
