# Thu gọn, mở rộng, tìm và lọc span trong trace lớn

## Mục tiêu

Một trace có thể chứa hàng trăm hoặc hàng nghìn span khi request đi qua nhiều service, fan-out tới nhiều dependency, xử lý batch hoặc chạy workflow bất đồng bộ. Khi mở trace lớn trong Jaeger UI, toàn bộ cây span và timeline có thể trở nên khó đọc. Người phân tích cần thu gọn nhánh không liên quan, mở rộng đúng nhánh cần điều tra, tìm operation hoặc metadata đáng chú ý và lọc kết quả để tập trung vào phần có ý nghĩa.

Jaeger v2 lưu và truy vấn trace được gửi qua OpenTelemetry/OTLP. Trong giao diện trace detail, các thao tác thu gọn/mở rộng giúp điều hướng cấu trúc parent-child; chức năng tìm span trong trace giúp định vị operation hoặc nội dung cần xem. Bộ lọc ở trang Search có thể thu hẹp tập trace trước khi mở chi tiết. Cần phân biệt ba phạm vi: lọc trace trong Query, tìm span bên trong một trace và thu gọn nhánh chỉ để thay đổi cách hiển thị.

Sau bài học, bạn có thể:

- Đọc cây span và timeline của trace có nhiều nhánh.
- Thu gọn hoặc mở rộng một span, một nhánh và toàn bộ cây để điều hướng.
- Tìm span theo tên operation hoặc thông tin hiển thị trong span detail.
- Dùng service, operation, duration, tags và time range để lọc trace trước khi mở.
- Phân biệt thao tác ẩn/hiện trong UI với việc loại dữ liệu khỏi storage.
- Phân tích trace lớn mà vẫn giữ được quan hệ cha con và critical path.
- Xác định khi nào cần cải thiện instrumentation, giảm noise hoặc dùng sampling.

## Vì sao trace lớn khó phân tích?

Một request có thể tạo nhiều span do các service gọi lẫn nhau, truy cập database, gửi message, chạy retry hoặc xử lý song song. Một span cha thường bao phủ nhiều span con; mỗi nhánh có thể tiếp tục chứa nhiều tầng operation. Khi tất cả nhánh đều mở, người đọc khó xác định phần nào nằm trên critical path và phần nào chỉ là công việc phụ.

Ví dụ một request thanh toán có thể có cấu trúc như sau:

```text
checkout HTTP server
├── validate order
├── customer HTTP client
│   └── customer HTTP server
│       └── customer database query
├── inventory fan-out
│   ├── inventory item A
│   │   └── inventory database query
│   ├── inventory item B
│   │   └── inventory database query
│   └── inventory item C
│       └── inventory database query
├── payment HTTP client
│   └── payment HTTP server
│       ├── fraud check
│       └── payment database write
└── publish order event
```

Nếu mở mọi nhánh, một trace đơn lẻ cũng có thể chiếm nhiều màn hình. Nếu chỉ nhìn tổng duration, bạn chưa biết nhánh nào gây chậm. Nếu thu gọn quá sâu, bạn có thể bỏ qua span lỗi hoặc một dependency bất thường. Vì vậy, cần dùng các thao tác điều hướng theo từng câu hỏi điều tra.

## Cây span và timeline thể hiện điều gì?

Trace detail của Jaeger thể hiện quan hệ span theo cấu trúc và thời gian. Cây span cho biết span nào là parent, span nào là child. Timeline cho biết thời điểm bắt đầu và duration của từng span, giúp nhìn ra operation chạy tuần tự hay song song.

```mermaid
flowchart TD
    A[checkout server] --> B[customer client]
    A --> C[inventory fan-out]
    A --> D[payment client]
    C --> E[item A]
    C --> F[item B]
    C --> G[item C]
```

```text
Thời gian (ms)      0        200       400       600       800
checkout server     [========================================]
customer client       [==========]
inventory fan-out        [====================]
  item A                  [======]
  item B                  [==========]
  item C                    [=======]
payment client                         [=============]
```

Sơ đồ chỉ minh họa. Trace thực tế có thể có nhiều root span nếu dữ liệu được ghép theo cách đặc biệt, span link giữa các trace hoặc operation bất đồng bộ không nằm trong một cây cha con đơn giản.

### Cây span

Cây span giúp trả lời:

- Operation nào là điểm vào của request?
- Service nào tạo span con?
- Nhánh nào chứa database hoặc RPC call?
- Một lỗi xảy ra ở span cha hay sâu trong dependency?
- Có nhiều nhánh song song hoặc nhiều tầng gọi lồng nhau không?

Một span con có thể được thu gọn cùng các hậu duệ của nó trong UI. Việc thu gọn không thay đổi parent ID, Trace ID hoặc dữ liệu đã lưu. Nó chỉ giảm lượng chi tiết đang hiển thị.

### Timeline

Timeline giúp trả lời:

- Span bắt đầu và kết thúc ở thời điểm nào?
- Nhánh nào chạy song song?
- Khoảng chờ lớn xuất hiện ở operation nào?
- Span con có nằm trong khoảng thời gian của span cha không?
- Có retry hoặc nhiều lần gọi dependency nối tiếp nhau không?

Thanh span dài không tự động có nghĩa operation đó gây ra toàn bộ latency. Span cha thường bao phủ span con; cộng duration của cha và con sẽ đếm trùng thời gian. Hãy so sánh các khoảng thời gian và tìm critical path.

## Thu gọn và mở rộng trong Jaeger UI

Trong trang chi tiết trace, Jaeger UI hiển thị các span theo service, operation và quan hệ parent-child. Tùy phiên bản UI, các điều khiển có thể là biểu tượng mũi tên/caret cạnh span, thao tác expand/collapse ở hàng span hoặc nút điều khiển toàn cây.

### Thu gọn một nhánh

1. Mở trace cần phân tích từ trang Search.
2. Tìm span cha đại diện cho nhánh ít liên quan, ví dụ `customer HTTP client`.
3. Dùng điều khiển thu gọn cạnh span đó.
4. Quan sát các span con biến khỏi vùng hiển thị; span cha vẫn còn để giữ bối cảnh.
5. Tiếp tục phân tích các nhánh còn mở.

Thu gọn từng nhánh phù hợp khi bạn đã xác định được một dependency không phải trọng tâm, nhưng vẫn cần giữ operation cha để hiểu vị trí của nó trong request. Ví dụ, khi điều tra payment latency, có thể thu gọn nhánh customer và mở rộng payment.

### Mở rộng một nhánh

1. Tìm span có dấu hiệu cần điều tra, chẳng hạn duration dài hoặc status lỗi.
2. Mở rộng span cha để hiển thị các span con.
3. Tiếp tục mở rộng từng tầng cho tới khi tìm thấy operation cụ thể.
4. Chọn span nghi vấn để xem attributes, events, status và resource.

Mở rộng theo từng tầng giúp giữ được cấu trúc. Nếu mở toàn bộ cây ngay từ đầu, các nhánh lớn có thể đẩy phần cần xem ra xa và làm khó việc so sánh.

### Thu gọn hoặc mở rộng toàn bộ

Một số phiên bản Jaeger UI cung cấp điều khiển để thu gọn hoặc mở rộng nhiều span cùng lúc. Dùng thao tác toàn cây khi cần:

- Thu gọn toàn bộ để bắt đầu lại từ các span gốc.
- Mở rộng toàn bộ khi trace nhỏ hoặc cần xem toàn bộ cấu trúc.
- Khôi phục góc nhìn tổng quan trước khi chuyển sang một nhánh khác.

Với trace rất lớn, mở toàn bộ có thể làm giao diện chậm và tăng lượng nội dung phải cuộn. Nên mở rộng dần theo nhánh thay vì luôn hiển thị mọi span.

Tên nút và vị trí điều khiển thay đổi theo phiên bản Jaeger UI. Nếu không thấy nút toàn cây, dùng caret tại từng span để điều khiển nhánh. Thu gọn/mở rộng không phải thao tác xóa, filter hoặc thay đổi trace trong storage.

## Tìm span trong một trace

Khi trace đã mở, cần tìm một operation cụ thể mà không phải đọc tuần tự hàng trăm span. Một số phiên bản Jaeger UI có công cụ tìm trong trace, thường hiển thị dưới dạng ô tìm span hoặc biểu tượng tìm kiếm trong trace detail. Công cụ này có thể giúp định vị span theo nội dung mà UI hỗ trợ, chẳng hạn tên operation hoặc giá trị được hiển thị.

Quy trình tổng quát:

1. Mở trace detail.
2. Mở công cụ tìm span nếu phiên bản UI có cung cấp.
3. Nhập tên operation hoặc chuỗi cần tìm, ví dụ `payment`, `SELECT` hoặc `inventory`.
4. Duyệt các kết quả khớp và chọn span để xem chi tiết.
5. Xác nhận service, operation, duration và parent span trước khi kết luận.
6. Xóa chuỗi tìm kiếm để quay lại góc nhìn đầy đủ.

Phạm vi tìm kiếm và cách hiển thị kết quả phụ thuộc phiên bản Jaeger UI. Một số giao diện chỉ đánh dấu hoặc điều hướng tới span khớp; không nhất thiết loại các span khác khỏi trace. Đừng coi thao tác Find là bằng chứng rằng các span không khớp đã bị xóa khỏi dữ liệu.

### Tìm theo operation name

Tên operation thường là điểm bắt đầu tốt vì nó mô tả loại công việc, ví dụ:

- `HTTP GET /orders/{id}`
- `POST /payments`
- `SELECT orders`
- `inventory.reserve`
- `kafka process order.created`

Tên operation nên ổn định và có ý nghĩa. Nếu mỗi request đưa ID động vào operation name, trace trở nên khó tìm và hệ thống có thể tạo cardinality cao ở các thành phần phân tích khác.

### Tìm theo attributes, tags và status

Nếu UI phiên bản đang dùng hỗ trợ tìm trong span attributes hoặc tags, có thể tìm các giá trị như:

- `http.response.status_code=500`
- `db.system.name=postgresql`
- `messaging.destination.name=orders`
- `error.type=TimeoutException`
- `deployment.environment.name=production`

Tên và giá trị thực tế phụ thuộc instrumentation và semantic conventions. Một span không có attribute thì không thể được tìm thấy bằng attribute đó. Khi cần xác nhận, mở span detail và kiểm tra attributes/events/status thay vì chỉ dựa trên chuỗi tìm kiếm.

### Tìm kiếm của trình duyệt có giới hạn

Nếu UI không có công cụ tìm span phù hợp, chức năng Find của trình duyệt có thể giúp nhảy tới chuỗi đang được render trên trang. Tuy nhiên, nó chỉ tìm nội dung đã được render trong DOM hiện tại; các nhánh đang thu gọn hoặc dữ liệu chưa tải có thể không được tìm thấy. Browser Find không hiểu Trace ID, quan hệ parent-child, tags hay status và không thay thế công cụ tìm kiếm trong Jaeger.

## Lọc trace trước khi mở chi tiết

Khi trace lớn đến từ một tập kết quả quá rộng, hãy lọc ở trang Search trước. Đây là bước giảm số trace cần mở, khác với tìm span bên trong một trace.

Các điều kiện thường dùng gồm:

| Bộ lọc | Tác dụng |
|---|---|
| Service | Chỉ lấy trace có service được chọn |
| Operation | Thu hẹp theo operation của service |
| Time range | Giới hạn khoảng thời gian phát sinh trace |
| Min/Max Duration | Chọn trace theo thời lượng tổng thể |
| Tags | Chọn trace có metadata phù hợp, nếu storage hỗ trợ tìm kiếm |

Ví dụ khi điều tra lỗi thanh toán:

1. Chọn service `payment-service`.
2. Đặt time range trong khoảng xảy ra sự cố.
3. Chọn operation xử lý thanh toán.
4. Thêm điều kiện status lỗi nếu span được instrument với tag tương ứng.
5. Giới hạn duration nếu chỉ quan tâm request kéo dài hơn ngưỡng SLO.
6. Mở trace đại diện và dùng công cụ tìm span để định vị operation cụ thể.

Trace Search filter chọn trace phù hợp. Khi mở trace, cây span vẫn chứa dữ liệu của trace đó theo những gì đã được lưu; bộ lọc ở Search không tự động xóa các span không khớp khỏi trace detail.

## Phân biệt Find, Filter và Collapse

Ba thao tác có mục đích khác nhau:

| Thao tác | Phạm vi | Kết quả | Có thay đổi dữ liệu lưu không? |
|---|---|---|---|
| Find span | Một trace đang mở | Định vị hoặc đánh dấu span khớp | Không |
| Filter trace | Truy vấn Search | Chỉ trả về trace khớp điều kiện | Không |
| Collapse/Expand | Cây span trong trace detail | Ẩn/hiện một nhánh trong giao diện | Không |
| Filter processor | Pipeline ingest trước storage | Loại span khỏi dữ liệu được export tiếp | Có thể làm span không được lưu |

Phân biệt UI filtering với Collector filter processor đặc biệt quan trọng. Người vận hành thu gọn một nhánh không làm mất span. Người vận hành lọc trace trong Search không làm thay đổi storage. Nhưng nếu Collector filter processor loại span trước storage exporter, span đó có thể không bao giờ xuất hiện trong Jaeger.

## Quy trình phân tích một trace lớn

Hãy đi từ tổng quan tới chi tiết theo thứ tự:

1. **Xác nhận trace:** kiểm tra service, operation, Trace ID và time range.
2. **Đọc tổng quan:** xem trace duration, số lượng span, trạng thái và các service tham gia.
3. **Xác định nhánh nghi vấn:** tìm span có status lỗi, duration lớn hoặc dependency cần kiểm tra.
4. **Thu gọn nhánh phụ:** giữ lại các span cha để không mất ngữ cảnh, thu gọn những dependency không liên quan.
5. **Tìm span mục tiêu:** dùng Find trong trace nếu có, hoặc điều hướng theo cây operation.
6. **Mở rộng theo tầng:** đi từ span cha xuống các span con cho tới operation cụ thể.
7. **Đọc span detail:** xem service, operation, start time, duration, status, attributes, events và links.
8. **So sánh timeline:** xác định nhánh chạy tuần tự, song song hoặc chờ dependency.
9. **Khôi phục góc nhìn:** xóa điều kiện tìm và mở lại các nhánh cần thiết để kiểm tra toàn bộ đường đi.
10. **Ghi kết luận:** nêu Trace ID, span liên quan, bằng chứng và giả thuyết nguyên nhân.

### Ví dụ: tìm database call chậm trong trace checkout

Một trace `checkout-service` có 450 span. Tổng duration là 2,8 giây. Nhánh customer hoàn tất nhanh, nhánh inventory fan-out có nhiều item và nhánh payment có một database write.

- Thu gọn nhánh customer vì không liên quan đến triệu chứng.
- Mở rộng nhánh payment.
- Tìm `payment database write` hoặc tên operation tương ứng.
- Kiểm tra duration, DB attributes, status và events.
- So sánh thời gian của span client tới payment với server span và database child span.
- Mở lại nhánh inventory để xác nhận nó có chạy song song và có nằm trên critical path hay không.

Nếu database write chiếm gần toàn bộ thời gian payment server span, đó là một hướng điều tra. Nhưng vẫn cần kiểm tra connection pool, lock, query plan và log database trước khi kết luận nguyên nhân. Trace cho biết thời gian quan sát được ở ranh giới instrumentation; nó không tự giải thích mọi hoạt động bên trong database.

## Giữ quan hệ parent-child khi điều hướng

Khi thu gọn và mở rộng, luôn giữ lại span cha làm mốc. Span cha giúp xác định operation thuộc request nào và service nào tạo nó. Khi tìm thấy span nghi vấn, kiểm tra Parent Span ID để biết operation được gọi từ đâu.

Một số trace có span link thay vì quan hệ cha con trực tiếp. Ví dụ consumer xử lý message có thể tạo một trace mới và link tới context của producer. Cây hiển thị có thể không đặt producer span làm parent của consumer span. Khi điều tra workflow messaging hoặc fan-in, kiểm tra links trong span detail thay vì chỉ nhìn cây.

Nếu trace được ghép từ nhiều nguồn hoặc có nhiều root span, đừng ép mọi operation vào một cây đơn giản. Dùng Trace ID, Span ID, Parent Span ID và links để hiểu cấu trúc thực tế.

## Trace lớn và hiệu năng giao diện

Trace chứa hàng nghìn span có thể khiến trình duyệt phải dựng nhiều hàng, tính toán vị trí timeline và giữ nhiều chi tiết span trong bộ nhớ. Các thao tác sau giúp giảm tải nhận thức và cải thiện khả năng điều hướng:

- Mở trace bằng Search với điều kiện service/time range cụ thể.
- Thu gọn nhánh không liên quan trước khi mở sâu nhánh khác.
- Dùng Find để nhảy tới operation đã biết thay vì cuộn thủ công.
- Chỉ mở span detail cần thiết và đóng panel khi không còn dùng.
- Chụp lại Trace ID và ghi chú span mục tiêu để nhóm khác có thể tái lập điều tra.
- Nếu trace quá lớn thường xuyên, xem lại instrumentation có tạo span quá chi tiết hoặc lặp lại không.

Đừng giảm span chỉ để UI dễ đọc nếu những span đó cần cho điều tra. Hãy phân biệt vấn đề trình bày với vấn đề thu thập dữ liệu. Có thể giữ trace đầy đủ trong storage nhưng chọn cách hiển thị và truy vấn phù hợp.

## Khi cần giảm số span được tạo

Nếu trace lớn vì instrumentation tạo span cho từng vòng lặp nhỏ hoặc mỗi lần truy cập cache, cân nhắc cải thiện instrumentation:

- Đặt tên operation ổn định và có ý nghĩa.
- Tránh tạo span cho thao tác quá nhỏ nếu không mang lại giá trị điều tra.
- Dùng event cho một số mốc xảy ra bên trong operation thay vì tạo quá nhiều span con, khi semantics phù hợp.
- Chuẩn hóa route và attributes để tìm kiếm dễ hơn.
- Dùng sampling có chủ đích để quản lý lượng trace, đồng thời bảo đảm giữ đủ trace lỗi/chậm theo yêu cầu.
- Dùng tail sampling khi cần quyết định dựa trên kết quả cuối, với buffer và routing theo Trace ID được thiết kế đúng.

Không dùng filter processor để loại span chỉ vì UI khó đọc mà chưa đánh giá tác động tới trace completeness, dependency graph và khả năng điều tra. Một span tưởng như nhỏ có thể chứa bằng chứng quan trọng về lỗi hoặc latency.

## Chẩn đoán khi không tìm thấy span

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Find không trả kết quả | Chuỗi không khớp, span đang bị ẩn hoặc UI chỉ tìm nội dung đã tải | Xóa tìm kiếm, mở nhánh liên quan và kiểm tra span detail |
| Không thấy span trong trace | Span không được tạo, sampling loại, exporter lỗi hoặc Collector filter | Kiểm tra SDK, OTLP receiver, processors và storage exporter |
| Thu gọn nhánh nhưng không biết span còn tồn tại | Nhánh đang bị ẩn trong UI | Mở rộng parent hoặc dùng Expand all nếu phiên bản hỗ trợ |
| Tìm theo tag nhưng không thấy | Attribute không được instrument hoặc tên semantic convention khác | Mở span detail và xác nhận key/value thực tế |
| Trace detail có ít span hơn dự kiến | Head sampling, tail sampling, filter hoặc export lỗi | Kiểm tra số span ở SDK, Collector và storage |
| Giao diện tải chậm | Trace có quá nhiều span hoặc browser phải render quá nhiều hàng | Thu gọn nhánh, giới hạn trace từ Search và kiểm tra lượng instrumentation |
| Không thấy span con dưới operation | Propagation bị đứt hoặc quan hệ được biểu diễn bằng link | Kiểm tra Trace ID, Parent Span ID và span links |

Quy trình khoanh vùng:

1. Xác nhận Trace ID và mở đúng trace.
2. Mở rộng parent span liên quan và tìm lại operation.
3. Kiểm tra span details, attributes, events và links.
4. Nếu span thật sự không có, kiểm tra instrumentation và context propagation ở service tạo span.
5. Kiểm tra SDK sampling, OTLP export, Collector filter/sampling và storage exporter.
6. So sánh số span nhận vào với số span lưu được nếu có metrics tương ứng.

## Thực hành có hướng dẫn

### Bài 1: điều hướng cây span

1. Chọn một trace có nhiều service và nhiều span con.
2. Ghi Trace ID, tổng duration và số span hiển thị.
3. Thu gọn nhánh không liên quan.
4. Mở rộng nhánh có duration lớn hoặc status lỗi.
5. Dùng Expand/Collapse toàn cây nếu phiên bản UI hỗ trợ.
6. Xác nhận thu gọn/mở rộng không làm thay đổi dữ liệu span trong trace.

### Bài 2: tìm operation trong trace

1. Mở trace có database và HTTP spans.
2. Dùng công cụ Find trong trace nếu có để tìm `SELECT` hoặc tên operation database.
3. Chọn span khớp và xem attributes, events, status.
4. Nếu Find không hỗ trợ thuộc tính cần tìm, điều hướng tới span và kiểm tra detail trực tiếp.
5. Ghi lại service, operation, Span ID và Parent Span ID.

### Bài 3: kết hợp Search filter và trace detail

1. Trên Search, lọc service và time range.
2. Thêm Min Duration hoặc error tag để thu hẹp trace.
3. Mở một trace kết quả.
4. Trong trace detail, thu gọn nhánh phụ và tìm span gây lỗi.
5. So sánh kết quả với một trace thành công của cùng operation.

### Bài 4: phân tích trace có span links

1. Chọn trace có operation messaging hoặc workflow bất đồng bộ.
2. Tìm span consumer và mở detail.
3. Kiểm tra phần links nếu có.
4. Đối chiếu Trace ID/Span ID được link với trace producer tương ứng.
5. Giải thích vì sao quan hệ này không nhất thiết xuất hiện như một nhánh parent-child.

## Checklist phân tích trace lớn

- [ ] Đã xác nhận đúng Trace ID, service và time range.
- [ ] Đã xem tổng duration và số lượng span trước khi điều hướng.
- [ ] Dùng Collapse để giảm nhánh không liên quan mà vẫn giữ parent context.
- [ ] Dùng Expand theo từng tầng để tìm span mục tiêu.
- [ ] Dùng Find trong trace nếu UI phiên bản hỗ trợ.
- [ ] Phân biệt Find/highlight với filter trace và filter processor.
- [ ] Đã kiểm tra operation, status, attributes, events và links của span nghi vấn.
- [ ] Đã xem timeline và critical path, không cộng duration cha/con.
- [ ] Đã kiểm tra Parent Span ID và Span links khi cây không thể hiện đầy đủ quan hệ.
- [ ] Nếu span bị thiếu, đã kiểm tra sampling, propagation, processors, exporter và storage.
- [ ] Đã ghi Trace ID, Span ID và bằng chứng để người khác tái lập điều tra.

## Nguyên tắc ghi nhớ

Collapse/Expand thay đổi cách hiển thị cây span; Find định vị span trong trace; Search filter chọn trace trước khi mở chi tiết. Ba thao tác này không sửa dữ liệu đã lưu. Khi phân tích trace lớn, hãy giữ parent context, mở rộng từng nhánh, kiểm tra span details và timeline, đồng thời dùng Trace ID, Span ID, Parent Span ID và links để bảo toàn quan hệ. Nếu span không tồn tại trong trace, điều tra instrumentation, sampling và pipeline thay vì nhầm lẫn với thao tác thu gọn trong UI.

## Tài liệu tham khảo

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — kiến trúc, Query và giao diện Jaeger.
- [Jaeger User Guide](https://www.jaegertracing.io/docs/2.23/user-guide/) — Search, trace detail và thao tác phân tích trace.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — truy vấn trace và lấy dữ liệu trace detail.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — Span, parent context, events, links và attributes.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — truyền trace context qua các service.
