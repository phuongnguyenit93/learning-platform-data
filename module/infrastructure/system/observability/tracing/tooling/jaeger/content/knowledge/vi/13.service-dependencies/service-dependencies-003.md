# Chọn dịch vụ trung tâm và mức chi tiết theo dịch vụ hoặc thao tác

## Mục tiêu

Khi phân tích một hệ thống có nhiều microservice, sơ đồ quan hệ dịch vụ có thể hiển thị hàng chục node và cạnh. Nếu bắt đầu từ toàn bộ hệ thống, người vận hành dễ bị phân tán bởi các dependency không liên quan tới sự cố. Một cách tiếp cận hiệu quả là chọn **dịch vụ trung tâm** theo request hoặc triệu chứng đang điều tra, sau đó chọn mức chi tiết phù hợp: nhìn quan hệ tổng hợp giữa các service hay đi sâu vào operation và span cụ thể.

Trong Jaeger v2, trace được tiếp nhận qua OpenTelemetry/OTLP, lưu trong storage backend và truy vấn qua Jaeger Query. Dữ liệu span giúp xác định service gọi service nào, operation nào phát sinh lời gọi và thời gian được tiêu tốn ở đâu. Góc nhìn service-level hỗ trợ hiểu kiến trúc và phạm vi ảnh hưởng; góc nhìn operation-level hỗ trợ tìm lời gọi cụ thể, lỗi và latency trong một trace.

Sau bài học, bạn có thể:

- Chọn service trung tâm dựa trên điểm vào request, triệu chứng hoặc SLO.
- Đọc dependency graph theo hướng caller và callee.
- Phân biệt phân tích tổng hợp theo service với phân tích chi tiết theo operation/span.
- Thu hẹp dữ liệu bằng time range, service, operation, tags và duration.
- Drill down từ một cạnh dependency tới trace và span tương ứng.
- Tránh nhầm quan hệ tổng hợp với đường đi của mọi request.
- Chẩn đoán khi service hoặc dependency không xuất hiện trong góc nhìn Jaeger.

## Service trung tâm là gì?

Service trung tâm là service được chọn làm điểm xuất phát cho một phiên điều tra. Nó thường là service nhận request từ người dùng hoặc service mà dashboard/SLO đang báo bất thường. Việc chọn service trung tâm giúp đặt câu hỏi cụ thể: service này phụ thuộc vào ai, ai gọi nó, và operation nào đang ảnh hưởng tới thời gian xử lý?

Ví dụ một request đặt hàng đi qua các service:

```mermaid
flowchart LR
    U[Client] --> G[api-gateway]
    G --> C[checkout-service]
    C --> I[inventory-service]
    C --> P[payment-service]
    C --> N[notification-service]
    I --> DB[(inventory-db)]
    P --> PG[(payment-db)]
```

Nếu người dùng báo checkout chậm, chọn `checkout-service` làm trung tâm. Khi đó, câu hỏi đầu tiên là checkout gọi những dependency nào và nhánh nào có thời gian dài. Nếu lỗi xuất hiện ở API gateway trước khi request tới checkout, hãy chuyển điểm tập trung sang `api-gateway`. Nếu metric của payment báo lỗi tăng, chọn `payment-service` để kiểm tra cả upstream caller lẫn downstream dependency.

Service trung tâm không nhất thiết là service có nhiều request nhất hoặc nằm giữa sơ đồ. Nó là service phù hợp nhất với câu hỏi điều tra hiện tại. Một hệ thống có thể cần nhiều phiên phân tích với các service trung tâm khác nhau để hiểu đầy đủ đường đi của request.

## Chọn service trung tâm theo triệu chứng

Hãy dùng tín hiệu quan sát được để chọn điểm bắt đầu:

| Triệu chứng | Service nên chọn làm trung tâm ban đầu | Câu hỏi cần trả lời |
|---|---|---|
| Người dùng thấy trang checkout chậm | `checkout-service` hoặc service xử lý request chính | Dependency nào kéo dài critical path? |
| API gateway tăng lỗi 5xx | `api-gateway` | Lỗi phát sinh tại gateway hay được trả về từ upstream? |
| Payment timeout tăng | `payment-service` | Payment đang chờ database, provider hay một service nội bộ? |
| Inventory thiếu dữ liệu hoặc trả lỗi | `inventory-service` | Lời gọi tới database/cache có bất thường không? |
| Một service downstream bị quá tải | Service downstream đó | Những upstream caller nào đang tạo tải? |
| Toàn hệ thống có latency tăng | Service entry point của workflow quan trọng | Nhánh nào trên đường đi chung có thay đổi? |

Không chọn service chỉ dựa vào tên node trên dependency graph. Đối chiếu service với `service.name` trong span resource, tên workload trong môi trường triển khai và metric/dashboard. Nếu instrumentation đặt `service.name` sai hoặc không ổn định, graph có thể tách một workload thành nhiều node hoặc gộp nhiều workload khác nhau.

### Phân biệt upstream và downstream

Khi đọc quan hệ dịch vụ, cần thống nhất hướng:

- **Upstream/caller:** service gọi service trung tâm.
- **Downstream/callee:** service được service trung tâm gọi.

Trong sơ đồ ví dụ, `api-gateway` là upstream của `checkout-service`; `inventory-service`, `payment-service` và `notification-service` là downstream của checkout. Một dependency edge thường biểu diễn lời gọi từ caller tới callee. Hãy xác nhận chiều cạnh theo chú giải của UI hoặc dữ liệu dependency thay vì chỉ dựa vào vị trí node.

Một service có thể vừa là downstream trong request này, vừa là upstream trong request khác. Vì vậy, khi đổi service trung tâm, góc nhìn quan hệ sẽ đổi theo.

## Hai mức chi tiết: service-level và operation-level

### Service-level: hiểu kiến trúc và phạm vi ảnh hưởng

Ở mức service, node đại diện cho `service.name`; cạnh thể hiện quan hệ gọi được quan sát giữa các service trong tập trace đã thu thập. Góc nhìn này giúp trả lời:

- Service nào gọi service nào?
- Một service có bao nhiêu dependency trực tiếp?
- Dependency nào được nhiều service sử dụng?
- Thay đổi ở một service có thể ảnh hưởng tới những caller hoặc callee nào?
- Một dependency có xuất hiện trong khoảng thời gian xảy ra sự cố không?

Service-level phù hợp khi bắt đầu điều tra, review kiến trúc, xác định blast radius hoặc tìm service cần drill down. Nó thường tổng hợp dữ liệu trong một khoảng thời gian, không mô tả chi tiết mọi request riêng lẻ.

### Operation-level: tìm lời gọi cụ thể

Ở mức operation, phân tích tập trung vào tên operation/span, loại span, status, attributes và duration. Ví dụ `checkout-service` có thể có nhiều operation như `POST /orders`, `GET /cart` và `reserveInventory`. Chỉ một operation có thể gọi `inventory-service`, trong khi các operation khác không gọi service đó.

Operation-level giúp trả lời:

- Operation nào tạo ra dependency edge?
- Lời gọi cụ thể nào chậm hoặc lỗi?
- HTTP method, route, RPC method hoặc database operation nào liên quan?
- Lỗi xuất hiện ở client span hay server span?
- Span nào nằm trên critical path của trace?

Trong Jaeger, hãy dùng service và operation trong Search để lọc trace, sau đó mở trace detail và kiểm tra span. Dependency graph service-level không nhất thiết cung cấp một bộ lọc operation trực tiếp trên từng cạnh; khi cần chi tiết operation, drill down bằng trace search và span details.

| Tiêu chí | Service-level | Operation-level |
|---|---|---|
| Đơn vị quan sát | Service (`service.name`) | Operation/span name và span attributes |
| Mục tiêu | Hiểu topology và dependency | Tìm lời gọi cụ thể, lỗi và latency |
| Phạm vi dữ liệu | Tổng hợp nhiều trace | Một hoặc một nhóm trace được lọc |
| Câu hỏi điển hình | Checkout phụ thuộc vào service nào? | Operation `POST /orders` gọi payment trong bao lâu? |
| Bước tiếp theo | Chọn service hoặc cạnh đáng chú ý | Mở span, xem timeline, attributes và events |

## Quy trình chọn mức chi tiết trong Jaeger

### Bước 1: giới hạn thời gian

Chọn time range trùng với lúc phát sinh triệu chứng. Nếu đang điều tra một sự cố vừa xảy ra, bắt đầu với khoảng ngắn đủ chứa request và mở rộng nếu dữ liệu chưa đủ. Khoảng quá rộng có thể trộn nhiều phiên bản ứng dụng, thay đổi topology hoặc lưu lượng theo giờ cao điểm.

Dependency graph và trace search chỉ phản ánh dữ liệu có trong storage và khoảng thời gian được truy vấn. Nếu service vừa được triển khai hoặc chưa có request trong time range, nó có thể không xuất hiện.

### Bước 2: chọn service trung tâm

Trong góc nhìn dependency/service graph của Jaeger, xác định service gắn với request hoặc triệu chứng. Nếu UI của phiên bản đang dùng có bộ chọn service, chọn service đó để làm điểm tập trung. Nếu graph chỉ cung cấp topology tổng thể, dùng service làm điều kiện Search trong bước drill down tiếp theo.

Kiểm tra tên service thực tế trong Jaeger. `service.name` có thể khác tên Deployment, Kubernetes Service hoặc container image. Dùng giá trị xuất hiện trong trace/resource để tránh chọn sai node.

### Bước 3: đọc dependency ở mức service

Quan sát các cạnh đi vào và đi ra service trung tâm. Ghi lại caller, callee và khoảng thời gian của dữ liệu. Tìm các dependency có liên quan tới triệu chứng, ví dụ payment timeout hoặc database latency. Đừng giả định mọi cạnh xuất hiện đều được sử dụng trong mọi request.

Nếu graph có số liệu hoặc trọng số trên cạnh, kiểm tra chú giải để biết chúng đại diện cho số request, tỷ lệ hay một loại tổng hợp khác. Không diễn giải độ dày cạnh hoặc màu sắc nếu UI chưa cung cấp ý nghĩa rõ ràng.

### Bước 4: chuyển sang operation-level

Chọn service có liên quan và mở Search. Lọc theo service, operation, time range, duration hoặc tags. Nếu chưa biết operation, bắt đầu với tất cả operation của service rồi thu hẹp dựa trên trace mẫu.

Mở trace có triệu chứng, tìm span client/server tương ứng với dependency edge và kiểm tra:

- Operation name và span kind.
- Start time và duration.
- Status và error events.
- HTTP/RPC/database attributes.
- Parent Span ID và quan hệ với span cha.
- Các span con hoặc links liên quan.

### Bước 5: xác minh trên trace cụ thể

Một cạnh dependency là bằng chứng tổng hợp rằng quan hệ gọi đã xuất hiện trong dữ liệu. Trace cụ thể giúp xác minh request nào tạo ra cạnh đó, operation nào thực hiện lời gọi và nhánh nào ảnh hưởng latency. Lấy nhiều trace đại diện để tránh kết luận dựa trên một request ngoại lệ.

## Ví dụ: chọn checkout làm trung tâm

Giả sử dependency graph trong khoảng 15 phút cho thấy:

```text
api-gateway
    |
    v
checkout-service
   |       |        |
   v       v        v
inventory payment notification
```

Dashboard báo `checkout-service` có P95 latency tăng. Cách phân tích:

1. Chọn `checkout-service` làm trung tâm vì đây là service gắn với SLO đang vi phạm.
2. Ở service-level, ghi lại ba downstream dependency và upstream caller `api-gateway`.
3. Chọn time range có P95 tăng và tìm trace của checkout.
4. So sánh trace nhanh với trace chậm cùng operation.
5. Mở client span gọi `inventory-service` và `payment-service`.
6. Kiểm tra duration, status, retry và server span ở service nhận.
7. Xác định dependency nào nằm trên critical path và có bằng chứng phù hợp với triệu chứng.

Giả sử trace chậm cho thấy `payment-service` mất 1,4 giây trong khi inventory hoàn tất trong 80 ms. Đây là bằng chứng hướng điều tra payment. Cần tiếp tục mở trace ở payment để phân biệt thời gian xử lý nội bộ, chờ provider hay database. Không kết luận chỉ dựa trên cạnh graph hoặc một span cha dài.

### Chuyển service trung tâm sang payment

Nếu payment là điểm nghi vấn, đổi service trung tâm sang `payment-service`. Khi đó, xem các upstream caller khác ngoài checkout và các downstream dependency của payment. Có thể phát hiện payment cũng được gọi bởi `refund-service` hoặc `subscription-service`, khiến sự cố payment ảnh hưởng nhiều workflow.

Đổi service trung tâm giúp mở rộng phạm vi điều tra theo hướng khác. Nó không thay đổi trace hoặc topology; chỉ thay đổi câu hỏi và cách tập trung vào dữ liệu.

## Tìm operation đúng cách

Operation name nên phản ánh loại công việc và có tính ổn định. Với HTTP, route template như `POST /orders/{orderId}` thường hữu ích hơn URL cụ thể có ID. Với RPC, dùng tên service/method; với database, dùng operation hoặc câu lệnh đã được chuẩn hóa theo instrumentation.

Một service có thể có nhiều operation cùng gọi một dependency. Ví dụ:

| Service | Operation | Dependency có thể được gọi |
|---|---|---|
| `checkout-service` | `POST /orders` | inventory, payment |
| `checkout-service` | `GET /cart` | cart database, pricing |
| `checkout-service` | `POST /orders/{id}/cancel` | payment, inventory |

Dependency graph tổng hợp theo service có thể hiển thị cạnh checkout → payment, nhưng không nhất thiết cho biết operation nào tạo ra cạnh. Dùng operation filter và trace detail để xác định.

Nếu operation không xuất hiện trong danh sách, kiểm tra xem instrumentation có tạo span cho operation đó không, service có gửi trace được sample hay không và khoảng thời gian tìm kiếm có chứa request không.

## Kết hợp service, operation và duration trong Search

Một truy vấn hiệu quả bắt đầu bằng service, rồi thêm điều kiện từng bước:

1. Chọn service trung tâm.
2. Chọn time range.
3. Chọn operation nếu đã biết.
4. Thêm Min Duration để tìm trace chậm hoặc Max Duration để giới hạn vùng cần so sánh.
5. Thêm tags như HTTP status, error hoặc environment nếu instrumentation có ghi.
6. Mở nhiều trace đại diện và kiểm tra span liên quan.

Ví dụ tìm request tạo order chậm:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'minDuration=800ms' \
  --data-urlencode 'limit=20'
```

Đường dẫn API và tên operation phải khớp cấu hình Query API cùng dữ liệu thực tế. Nếu operation name có ký tự đặc biệt, dùng URL encoding như `--data-urlencode`. Trong Kubernetes, thay `localhost:16686` bằng Query Service DNS hoặc gateway được phép truy cập.

Không thêm quá nhiều điều kiện ngay từ đầu. Nếu kết quả rỗng, bỏ từng điều kiện để xác định filter nào đang loại kết quả. Điều này giúp phân biệt sai service/operation với vấn đề sampling hoặc ingest.

## Quan hệ dịch vụ là dữ liệu tổng hợp, không phải hợp đồng kiến trúc

Dependency graph được xây dựng từ các quan hệ được quan sát trong tập trace có sẵn. Nó có thể thay đổi theo time range, sampling, filter, instrumentation và cách dependency data được tạo/lưu. Một cạnh không chứng minh mọi request đều đi qua dependency đó; thiếu cạnh cũng không nhất thiết chứng minh service không có quan hệ.

Một số giới hạn cần nhớ:

- **Sampling:** trace không được sample ở SDK sẽ không đóng góp vào dependency data.
- **Filter:** span bị loại trước khi ghi có thể làm quan hệ caller/callee không được quan sát.
- **Instrumentation:** nếu một phía không tạo span hoặc context propagation bị đứt, graph có thể thiếu hoặc tách quan hệ.
- **Time range:** cạnh chỉ xuất hiện khi có dữ liệu phù hợp trong khoảng truy vấn.
- **Dependency aggregation:** dữ liệu dependency có thể cần được tạo hoặc lưu bởi cơ chế riêng tùy storage/deployment; không giả định mọi cấu hình Jaeger đều tự động có graph đầy đủ.
- **Asynchronous messaging:** producer và consumer có thể liên hệ bằng span links thay vì parent-child; dependency graph service-to-service không nhất thiết thể hiện đầy đủ quan hệ nhân quả qua queue.

Hãy dùng graph để định hướng, sau đó xác minh bằng trace và span. Khi graph không có dữ liệu, kiểm tra pipeline và cơ chế tạo dependency data của bản Jaeger đang triển khai.

## Chẩn đoán khi service hoặc dependency không xuất hiện

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy service trung tâm | Sai `service.name`, time range rỗng hoặc không có trace được lưu | Tìm service trong Search và kiểm tra resource attributes |
| Service có trace nhưng không có dependency edge | Thiếu dependency data, span kind không đủ hoặc context bị đứt | Kiểm tra dependency storage/job và client/server spans |
| Có edge nhưng không tìm thấy operation cụ thể | Graph tổng hợp theo service hoặc operation chưa được instrument | Dùng Search theo service và xem danh sách operation thực tế |
| Caller/callee có vẻ đảo chiều | Đọc sai chiều edge hoặc nhầm vai trò client/server | Kiểm tra span kind và service name ở hai đầu |
| Dependency chỉ xuất hiện trong một khoảng thời gian | Lưu lượng hoặc topology thay đổi, sampling/filter khác | So sánh time range và cấu hình telemetry |
| Một service bị chia thành nhiều node | `service.name` không ổn định giữa replica/version | Kiểm tra resource attributes và SDK configuration |
| Không có downstream span trong trace | Export lỗi, propagation đứt hoặc service chưa instrument | Kiểm tra OTLP export, traceparent và server instrumentation |
| Dependency graph thiếu quan hệ async | Producer/consumer dùng links hoặc trace riêng | Kiểm tra messaging spans và link references |

Quy trình khoanh vùng:

1. Xác nhận service name từ span resource.
2. Tìm trace trực tiếp theo service và time range.
3. Mở trace để kiểm tra span client/server có tạo quan hệ gọi hay không.
4. Kiểm tra Trace ID, Parent Span ID và links nếu workflow bất đồng bộ.
5. Xác nhận dependency data được tạo và lưu theo kiến trúc Jaeger đang dùng.
6. Kiểm tra sampling, filter processor và lỗi exporter/storage.
7. Thử một khoảng thời gian rộng hơn và so sánh nhiều trace đại diện.

## Thực hành có hướng dẫn

### Bài 1: chọn service trung tâm từ triệu chứng

1. Mở dependency graph hoặc góc nhìn quan hệ service có sẵn trong Jaeger.
2. Chọn workflow có service entry point rõ ràng.
3. Ghi lại upstream caller và downstream dependencies.
4. Chọn một service có latency hoặc error bất thường làm trung tâm.
5. Giải thích vì sao service đó phù hợp với triệu chứng.

### Bài 2: chuyển từ service-level sang operation-level

1. Chọn `checkout-service` làm trung tâm.
2. Tìm các operation được ghi nhận trong khoảng thời gian thử nghiệm.
3. Chọn operation có duration hoặc error bất thường.
4. Mở trace và xác định client span gọi dependency.
5. Đối chiếu server span của service nhận.
6. Ghi Trace ID, Span ID, Parent Span ID và duration của các span liên quan.

### Bài 3: đổi service trung tâm để tìm blast radius

1. Bắt đầu từ `checkout-service` và ghi downstream dependencies.
2. Chuyển sang `payment-service`.
3. Tìm các upstream caller khác ngoài checkout.
4. Mở trace đại diện từ một caller khác.
5. Đánh giá sự cố payment có thể ảnh hưởng những workflow nào.

### Bài 4: so sánh graph với trace thực tế

1. Chọn một cạnh service dependency.
2. Tìm trace có client span và server span tương ứng.
3. Kiểm tra hướng gọi, operation và thời gian.
4. Tìm một trace khác để xác nhận quan hệ không chỉ xuất hiện trong một request bất thường.
5. Nêu giới hạn của kết luận từ graph tổng hợp.

**Kết quả mong đợi:** chọn được service trung tâm theo câu hỏi điều tra, chuyển đúng lúc từ service-level sang operation-level và xác minh quan hệ bằng trace cụ thể.

## Checklist review

- [ ] Service trung tâm khớp với request, SLO hoặc triệu chứng đang điều tra.
- [ ] `service.name` được xác nhận từ resource attributes.
- [ ] Time range bao phủ khoảng thời gian cần phân tích.
- [ ] Đã phân biệt upstream caller và downstream callee.
- [ ] Service-level được dùng để hiểu topology và phạm vi ảnh hưởng.
- [ ] Operation-level được dùng để tìm lời gọi, lỗi và latency cụ thể.
- [ ] Đã kết hợp service, operation, duration và tags phù hợp.
- [ ] Dependency edge đã được xác minh bằng client/server spans trong trace.
- [ ] Không giả định mọi request đi qua mọi cạnh trong graph.
- [ ] Đã xem xét sampling, filter, instrumentation và dependency data availability.
- [ ] Đã kiểm tra span links nếu quan hệ đi qua messaging hoặc workflow bất đồng bộ.
- [ ] Kết luận có Trace ID, Span ID và bằng chứng cụ thể.

## Nguyên tắc ghi nhớ

Chọn service trung tâm theo triệu chứng hoặc workflow cần điều tra. Dùng service-level để hiểu caller, callee và phạm vi ảnh hưởng; chuyển sang operation-level để xác định lời gọi cụ thể và phân tích span. Dependency graph là dữ liệu tổng hợp từ trace được quan sát, không phải sơ đồ đầy đủ cho mọi request. Hãy xác minh cạnh bằng trace thực tế, kiểm tra `service.name`, sampling, propagation và time range trước khi kết luận.

## Tài liệu tham khảo

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — kiến trúc Jaeger v2, Query và các góc nhìn phân tích trace.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — tìm service, operation và trace qua Query API.
- [Jaeger Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — quan hệ giữa ingest, storage và query.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — service resource, span, parent context và links.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — quy ước attributes cho HTTP, RPC, database và messaging.
