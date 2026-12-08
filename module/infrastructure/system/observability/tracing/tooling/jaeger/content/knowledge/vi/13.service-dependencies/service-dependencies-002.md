# Deep Dependency Graph và quan hệ bắc cầu trong các trace được chọn

Một request có thể đi qua nhiều service trước khi hoàn tất. Service A gọi B, B gọi C, còn C có thể gọi thêm database hoặc một dịch vụ bên ngoài. Nếu chỉ nhìn một cạnh gọi trực tiếp, ta biết A phụ thuộc B; nhưng để hiểu các phụ thuộc sâu hơn, cần lần theo toàn bộ đường đi trong trace. Deep Dependency Graph biểu diễn những quan hệ nhiều tầng đó, còn quan hệ bắc cầu cho biết một service có thể ảnh hưởng đến service khác thông qua một hay nhiều service trung gian.

Trong Jaeger v2, trace được tiếp nhận qua OpenTelemetry/OTLP và lưu thành các span có trace ID, span ID, parent span ID, service/resource attributes, span kind và thời gian. Từ tập trace được chọn, có thể suy ra đồ thị phụ thuộc giữa service, mở rộng từ cạnh trực tiếp sang các đường đi sâu và phân tích service trung gian nào nằm trên hành trình. Cần phân biệt cạnh gọi trực tiếp được quan sát trong span với quan hệ bắc cầu được suy ra từ đường đi; A có đường đi đến C qua B không có nghĩa A trực tiếp gọi C.

## 1. Dependency graph biểu diễn điều gì?

Có thể mô hình hóa đồ thị phụ thuộc dịch vụ dưới dạng đồ thị có hướng:

\[
G=(V,E)
\]

Trong đó:

- \(V\) là tập service xuất hiện trong các trace được chọn.
- \(E\) là tập cạnh có hướng biểu diễn lời gọi hoặc quan hệ phụ thuộc được quan sát.
- Cạnh \(A\rightarrow B\) có nghĩa trong dữ liệu quan sát, một thao tác thuộc service A gọi hoặc phụ thuộc vào thao tác thuộc service B.

Đồ thị có hướng vì chiều gọi có ý nghĩa. Nếu `checkout-service` gọi `inventory-service`, cạnh đi từ checkout đến inventory. Việc inventory cũng được gọi bởi checkout không tạo ra một cạnh ngược từ inventory về checkout.

Một cạnh có thể được gắn các số liệu tổng hợp như số lần gọi, số trace có cạnh đó, error rate, latency hoặc thời điểm quan sát gần nhất. Các số liệu này giúp phân biệt dependency thường xuyên với dependency hiếm, đồng thời xác định cạnh nào có ảnh hưởng vận hành lớn.

## 2. Cạnh trực tiếp và quan hệ bắc cầu

Giả sử một trace cho thấy:

```text
web-frontend -> order-service -> inventory-service -> catalog-db
```

Các cạnh trực tiếp được quan sát là:

- `web-frontend -> order-service`
- `order-service -> inventory-service`
- `inventory-service -> catalog-db`

Từ đường đi này có thể suy ra các quan hệ bắc cầu:

- `web-frontend` có đường phụ thuộc đến `inventory-service` thông qua `order-service`.
- `web-frontend` có đường phụ thuộc đến `catalog-db` thông qua `order-service` và `inventory-service`.
- `order-service` có đường phụ thuộc đến `catalog-db` thông qua `inventory-service`.

Những quan hệ bắc cầu là kết quả suy luận về khả năng tiếp cận (reachability), không phải các lời gọi trực tiếp mới. Không nên thêm cạnh trực tiếp `web-frontend -> catalog-db` chỉ vì có đường đi qua hai service trung gian.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Direct dependency | Một service gọi service kế tiếp trong một thao tác được quan sát | `order-service -> inventory-service` |
| Transitive dependency | Có đường đi qua một hoặc nhiều service trung gian | `order-service -> catalog-db` qua inventory |
| Path | Chuỗi cạnh liên tiếp nối hai node | `frontend -> order -> inventory -> catalog-db` |
| Depth | Số cạnh từ node gốc đến node đang xét | catalog-db ở depth 3 tính từ frontend |
| Reachability | Có ít nhất một đường đi có hướng từ A đến B | frontend reach được catalog-db |

## 3. Deep Dependency Graph từ các trace được chọn

Deep Dependency Graph không nhất thiết là một sơ đồ toàn cục có sẵn trong mọi bản dựng Jaeger. Đây là cách mở rộng phân tích quan hệ dịch vụ từ những span có trong tập trace đang xét. Tùy phiên bản Jaeger UI, storage và các thành phần service graph được triển khai, giao diện có thể cung cấp một số góc nhìn dependency; nếu không có view sâu tương ứng, có thể suy ra graph từ trace data qua truy vấn/export và một bước tổng hợp phù hợp.

Điểm quan trọng của cụm “các trace được chọn” là phạm vi dữ liệu đầu vào. Đồ thị chỉ phản ánh những service và lời gọi xuất hiện trong tập trace đã lọc. Nếu chọn trace của `checkout-service` trong một khoảng thời gian ngắn, graph thu được mô tả các dependency quan sát được trong nhóm đó, không phải toàn bộ topology của hệ thống.

Một tập trace được chọn có thể dựa trên:

- Service hoặc operation gốc.
- Khoảng thời gian xảy ra sự cố hoặc một phiên bản triển khai.
- Trace có status lỗi, duration cao hoặc một attribute cụ thể.
- Nhóm request thuộc một luồng nghiệp vụ.
- Trace ID đã biết khi điều tra một request cụ thể.

Khi thay đổi bộ lọc, đồ thị có thể thay đổi. Một cạnh không xuất hiện có thể chỉ vì trace chứa cạnh đó không nằm trong tập được chọn, bị sampling loại hoặc thiếu instrumentation; không đủ cơ sở để kết luận dependency không tồn tại.

## 4. Đọc một đồ thị nhiều tầng

Ví dụ một luồng đặt hàng:

```mermaid
flowchart TD
    A[web-frontend] --> B[order-service]
    B --> C[inventory-service]
    B --> D[payment-service]
    C --> E[catalog-db]
    D --> F[risk-service]
    F --> G[device-profile-service]
    D --> H[payment-db]
```

Từ đồ thị này:

- `web-frontend` có một dependency trực tiếp là `order-service`.
- `order-service` có hai dependency trực tiếp là inventory và payment.
- `catalog-db` là dependency sâu của frontend qua order và inventory.
- `device-profile-service` là dependency sâu qua order, payment và risk.
- `payment-service` là node có nhiều dependency downstream trong nhánh thanh toán.

Để đọc graph sâu, bắt đầu từ service gốc rồi mở rộng từng level. Ở mỗi level, xác định node mới, cạnh trực tiếp và đường đi đã dẫn đến node đó. Nếu một service được gọi từ nhiều nhánh, graph có thể có nhiều path đến cùng node; cần giữ thông tin path thay vì chỉ ghi một quan hệ bắc cầu duy nhất.

## 5. Suy ra dependency từ span

Để tạo graph từ trace, trước hết cần xác định service của span và quan hệ giữa các span. Các trường thường dùng:

| Trường | Vai trò khi dựng graph |
|---|---|
| `service.name` trong resource attributes | Xác định service phát ra span |
| `span_id` | Định danh span hiện tại |
| `parent_span_id` | Xác định span cha trong cùng trace |
| `trace_id` | Nhóm các span thuộc cùng trace |
| `span.kind` | Phân biệt `CLIENT`, `SERVER`, `PRODUCER`, `CONSUMER` và `INTERNAL` |
| `peer.service`, server address hoặc attributes tương đương | Bổ sung danh tính peer khi span không có server span đối ứng |
| `status` và timestamps | Tính error rate, duration và thứ tự quan sát |

Một cách suy luận thường dùng là tìm client span của service A và xác định server span tương ứng của service B trong cùng trace. Khi ghép được cặp, tạo cạnh A đến B. Nếu không có server span đối ứng, có thể dùng peer attributes hoặc endpoint metadata để nhận diện dependency, nhưng phải đánh dấu mức độ chắc chắn thấp hơn.

Không nên coi mọi quan hệ parent-child là một service dependency. Một span `INTERNAL` con có thể chỉ là thao tác trong cùng service. Ngược lại, một client span có thể gọi một hệ thống ngoài nhưng không có server span được instrument. Cần kết hợp span kind, service identity và peer metadata để tránh tạo cạnh sai.

## 6. Chuẩn hóa service identity trước khi tổng hợp

Graph chỉ có ý nghĩa nếu các span của cùng một service được nhóm thống nhất. OpenTelemetry dùng resource attribute `service.name` làm định danh chính. Nếu một ứng dụng lúc gửi `orders`, lúc gửi `order-service`, đồ thị sẽ tạo hai node dù đó là cùng một service.

Các thuộc tính nên được quản lý nhất quán:

- `service.name`: tên ổn định của service, không dùng Pod ID hoặc request ID.
- `service.namespace`: namespace logic nếu tổ chức phân nhóm service theo domain.
- `service.version`: phiên bản triển khai để so sánh topology trước và sau release.
- `deployment.environment.name`: môi trường như production, staging hoặc development.
- Kubernetes attributes như namespace, workload và Pod để truy vết instance khi cần.

Không nên gộp hai service chỉ vì tên gần giống nhau. Cần xác định service identity theo quy ước tổ chức và giữ mapping có thể kiểm tra. Với database hoặc hệ thống ngoài, chọn tên peer ổn định như `orders-db` hoặc `payment-provider`, thay vì hostname động chứa IP hoặc Pod suffix.

## 7. Quan hệ bắc cầu không chứng minh lời gọi trực tiếp

Một lỗi diễn giải thường gặp là nhìn thấy đường đi A đến B đến C rồi kết luận A gọi C. Quan hệ bắc cầu chỉ nói rằng C nằm ở downstream của A trong đường đi được quan sát. Lời gọi trực tiếp A đến C chỉ tồn tại nếu có cạnh A đến C được xác nhận từ span hoặc metadata tương ứng.

Ví dụ:

```mermaid
flowchart LR
    A[api-gateway] --> B[customer-service]
    B --> C[profile-db]
```

Từ graph này có thể nói API gateway phụ thuộc gián tiếp vào profile-db trong request được chọn. Không thể nói API gateway mở kết nối database trực tiếp. Sự phân biệt này quan trọng khi:

- Xác định chủ sở hữu cần phối hợp để sửa lỗi.
- Đánh giá blast radius khi database hoặc service trung gian gặp sự cố.
- Thiết kế NetworkPolicy, firewall và quyền truy cập.
- Xác định service nào phải được instrument hoặc cấp credential.
- Phân tích thay đổi topology sau khi tách hoặc gộp service.

## 8. Phân tích độ sâu, fan-out và các đường đi

Deep graph có thể giúp tìm những đặc điểm khó nhận ra khi chỉ xem một trace:

**Depth:** số cạnh từ service gốc đến dependency sâu nhất. Đường đi sâu có thể làm tăng số tầng cần điều tra và tạo thêm điểm có thể gây lỗi.

**Fan-out:** số dependency downstream trực tiếp của một service. Fan-out cao có thể làm tăng độ phức tạp và khiến request phụ thuộc vào nhiều hệ thống.

**Shared dependency:** một service hoặc database được nhiều nhánh gọi. Khi shared dependency chậm, nhiều luồng nghiệp vụ có thể bị ảnh hưởng.

**Multiple paths:** có nhiều đường đi từ service gốc đến cùng một dependency. Điều này có thể phản ánh nhiều nhánh gọi độc lập, retry hoặc nhiều thành phần cùng sử dụng một backend.

**Cycle:** đường đi quay lại một service đã xuất hiện trước đó. Trong hệ thống đồng bộ, cycle có thể là dấu hiệu gọi vòng hoặc graph được tổng hợp từ nhiều trace/path khác nhau. Không nên kết luận một request đơn lẻ đệ quy chỉ vì graph tổng hợp có chu trình.

Khi tính depth, hãy nêu rõ quy ước: số cạnh từ root, hay số tầng downstream không tính root. Khi tính fan-out, phân biệt số node con trực tiếp với số node reachable ở mọi depth.

## 9. Gắn số liệu vào cạnh dependency

Một graph chỉ có topology cho biết service nào liên hệ với service nào. Để ưu tiên điều tra, có thể gắn số liệu tổng hợp lên cạnh:

| Chỉ số cạnh | Ý nghĩa | Câu hỏi hỗ trợ |
|---|---|---|
| Call count | Số lời gọi quan sát được | Dependency nào được sử dụng nhiều? |
| Trace count | Số trace được chọn có cạnh đó | Quan hệ xuất hiện ở bao nhiêu request? |
| Error count/rate | Số hoặc tỷ lệ lời gọi lỗi | Cạnh nào có vấn đề về độ tin cậy? |
| Latency distribution | Phân bố thời gian của lời gọi | Dependency nào có p95/p99 cao? |
| Last seen | Thời điểm quan sát gần nhất | Cạnh còn hoạt động trong cửa sổ dữ liệu không? |
| Path frequency | Số trace có một đường đi cụ thể | Đường đi sâu nào thường xuyên xuất hiện? |

Không nên cộng duration của các cạnh trên một path để tính latency tổng nếu các span chồng lấn hoặc chạy song song. Cũng cần phân biệt latency của client span với server span: chúng có thể mô tả hai phía của cùng một lời gọi và nếu cộng cả hai có thể đếm trùng thời gian.

Với latency tổng hợp, cần xác định cách ghép client/server span, cách xử lý retry và mẫu trace. Nếu chỉ dùng client span, số liệu phản ánh góc nhìn caller; nếu dùng server span, số liệu phản ánh thời gian xử lý phía nhận. Hai giá trị hữu ích nhưng không đồng nghĩa.

## 10. Tập trace được chọn ảnh hưởng đến graph ra sao?

Deep Dependency Graph được dựng từ tập trace có giới hạn nên kết quả phụ thuộc cách chọn dữ liệu. Ví dụ:

- Chỉ chọn trace lỗi có thể làm các cạnh đến service lỗi nổi bật hơn bình thường.
- Chỉ chọn trace chậm có thể cho thấy dependency trên critical path nhưng bỏ qua các dependency thường gặp ở request nhanh.
- Chỉ chọn một service gốc sẽ không cho thấy những đường đi bắt đầu từ service khác.
- Chỉ chọn một khoảng thời gian sau release có thể bỏ qua dependency đã ngừng sử dụng hoặc chưa xuất hiện trong traffic mới.
- Sampling theo tỷ lệ hoặc theo policy có thể làm một số service/operation ít được đại diện.

Vì vậy, mỗi graph cần đi kèm mô tả phạm vi: thời gian, service gốc, filter, số trace đầu vào, sampling policy và phiên bản ứng dụng. Khi so sánh hai graph, giữ các điều kiện lọc tương đương hoặc giải thích rõ điểm khác biệt.

## 11. Tạo graph từ nhiều trace: quy trình tổng hợp

Một quy trình khái quát để dựng Deep Dependency Graph từ trace đã chọn:

1. Truy vấn trace theo service, operation, time range hoặc điều kiện lỗi/chậm.
2. Lấy toàn bộ span của mỗi trace và resource attributes liên quan.
3. Chuẩn hóa service identity và peer identity.
4. Xác định client/server span hoặc quan hệ producer/consumer; tách riêng quan hệ nội bộ cùng service.
5. Tạo cạnh có hướng từ caller đến callee, giữ trace ID để truy ngược bằng chứng.
6. Gộp cạnh trùng giữa nhiều trace và tính call count, trace count, error rate cùng latency.
7. Tính reachability, depth, fan-out và các path bắc cầu từ node gốc.
8. Đánh dấu cạnh thiếu thông tin, peer không xác định hoặc chỉ suy luận từ một phía.
9. Hiển thị graph cùng bộ lọc và thời gian quan sát để người phân tích hiểu phạm vi.

Jaeger Query/UI có thể cung cấp trace data và một số chức năng dependency tùy phiên bản, storage và thành phần triển khai. Nếu cần graph sâu theo tiêu chí riêng, có thể truy vấn trace data qua API được hỗ trợ hoặc xuất dữ liệu sang bước phân tích ngoài. Không nên giả định một endpoint hoặc tính năng Deep Dependency Graph cụ thể tồn tại trong mọi bản dựng Jaeger v2; hãy xác nhận capability của môi trường đang chạy.

## 12. Quan hệ bất đồng bộ và span link

Không phải mọi dependency đều là lời gọi đồng bộ có client span và server span lồng nhau. Với message broker:

- Producer gửi message rồi kết thúc span.
- Consumer có thể xử lý message sau đó trên worker khác.
- Trace context có thể được truyền trong message headers.
- Consumer có thể tạo span mới và dùng span link để liên hệ với context của producer.

Quan hệ producer-consumer thường nên được phân loại riêng với dependency đồng bộ. Nếu ép nó thành cạnh gọi đồng bộ, graph có thể gây hiểu nhầm rằng producer chờ consumer hoàn tất. Với fan-out message, một producer có thể tạo nhiều consumer path; cần giữ thông tin link và semantics của message để phân tích đúng.

## 13. Chu trình, retry và cạnh lặp

Một graph tổng hợp có thể chứa chu trình A → B → C → A. Có một số nguyên nhân khác nhau:

- Hệ thống thực sự có lời gọi vòng giữa các service.
- Nhiều trace khác nhau được gộp lại tạo thành cycle, dù từng trace riêng không có cycle.
- Retry hoặc callback tạo thêm một đường đi quay lại service ban đầu.
- Service identity bị chuẩn hóa sai khiến hai node khác nhau bị gộp thành một.

Khi thấy cycle, hãy mở trace gốc để kiểm tra từng path và timestamps. Nếu cycle chỉ xuất hiện sau khi gộp nhiều trace, đó là đặc tính của graph tổng hợp chứ không nhất thiết là một request chạy vòng. Retry cũng cần được phân biệt với lời gọi độc lập; attributes như retry count hoặc attempt number có thể giúp nhận diện nếu instrumentation cung cấp.

## 14. Các lỗi thường gặp khi đọc dependency sâu

| Dấu hiệu | Kết luận không nên vội đưa ra | Điều cần xác minh |
|---|---|---|
| A reach được C qua B | A gọi C trực tiếp | Tìm cạnh A → C trong span data |
| Không có cạnh A → B | A không phụ thuộc B | Kiểm tra trace selection, sampling, instrumentation và peer attributes |
| Graph có cycle | Một request chắc chắn gọi vòng | Kiểm tra cycle có xuất hiện trong một trace hay chỉ sau khi tổng hợp |
| Một node có fan-out cao | Node đó luôn là bottleneck | Đối chiếu latency, error rate và critical path |
| Cạnh có latency cao | Service đích xử lý chậm | Phân biệt client wait, network, queue và server duration |
| Một service xuất hiện thành hai node | Có hai service khác nhau | Kiểm tra `service.name`, namespace, version và mapping |
| Trace graph thiếu downstream | Downstream không được gọi | Kiểm tra sampling, span link, thiếu instrumentation hoặc span bị drop |
| Service graph có cạnh hiếm | Dependency không quan trọng | Kiểm tra tác động nghiệp vụ và mức độ nghiêm trọng của lỗi |

## 15. Ví dụ điều tra một dependency bắc cầu

Giả sử trace của `web-frontend` có đường đi:

```text
web-frontend
  -> order-service
      -> inventory-service
          -> catalog-db
      -> payment-service
          -> risk-service
              -> device-profile-service
```

Một số request bắt đầu chậm ở `web-frontend`. Graph sâu cho thấy `device-profile-service` nằm ở depth 4 trong nhánh thanh toán. Điều này gợi ý một dependency sâu có thể ảnh hưởng request, nhưng chưa chứng minh nó gây chậm.

Quy trình xác minh:

1. Chọn trace chậm của cùng operation và xác nhận graph được dựng từ trace nào.
2. Mở span `payment-service -> risk-service` và `risk-service -> device-profile-service`.
3. So sánh client duration, server duration, status và events.
4. Kiểm tra nhánh inventory có chạy song song với payment hay không.
5. Xác định device-profile có nằm trên critical path của trace chậm.
6. So sánh với trace nhanh và metrics của service sâu đó.

Nếu device-profile chậm nhưng nhánh payment không nằm trên đường hoàn tất cuối cùng do chạy song song, nó có thể không quyết định latency tổng. Nếu payment phải chờ device-profile, dependency sâu đó có thể là một phần của critical path. Graph giúp tìm đường đi; timeline và span details xác nhận ảnh hưởng thời gian.

## 16. Thực hành tốt

- Ghi rõ graph được dựng từ trace nào, service gốc, time range, filter và sampling policy.
- Phân biệt cạnh gọi trực tiếp với reachability/quan hệ bắc cầu; không tạo cạnh trực tiếp từ suy luận.
- Dùng `service.name` và peer identity ổn định để chuẩn hóa node.
- Kết hợp span kind, parent-child, span link và peer attributes khi suy ra cạnh.
- Giữ trace ID và span ID làm bằng chứng để truy ngược mỗi cạnh về trace nguồn.
- Gắn call count, trace count, error rate và latency vào cạnh; ghi rõ cách tính và cửa sổ dữ liệu.
- Phân tích depth, fan-out, shared dependency và multiple paths để tìm vùng ảnh hưởng.
- Xác minh cycle trên từng trace trước khi kết luận có gọi vòng.
- Tách quan hệ message producer/consumer khỏi lời gọi đồng bộ.
- Tính đến sampling bias và thiếu instrumentation khi một cạnh không xuất hiện.
- Dùng graph để hình thành giả thuyết, sau đó xác minh bằng timeline, span details, metrics và logs.
- Kiểm tra khả năng dependency visualization/API trong phiên bản Jaeger v2 đang chạy; không giả định mọi UI có cùng chức năng.

## 17. Tóm tắt

Deep Dependency Graph mở rộng đồ thị phụ thuộc từ các cạnh gọi trực tiếp sang những đường đi nhiều tầng trong tập trace được chọn. Cạnh A → B là lời gọi trực tiếp được quan sát; nếu có đường A → B → C thì A có quan hệ bắc cầu đến C, nhưng điều đó không chứng minh A trực tiếp gọi C. Graph sâu giúp tìm dependency downstream, depth, fan-out, shared dependency và các path có thể ảnh hưởng đến request.

Trong Jaeger v2, có thể suy ra graph từ span OTLP đã lưu bằng `service.name`, span kind, parent/peer metadata và trace context. Kết quả chỉ phản ánh phạm vi trace đã chọn, chịu ảnh hưởng của sampling, instrumentation và thời gian truy vấn. Hãy giữ bằng chứng trace ID cho mỗi cạnh, phân biệt synchronous call với span link bất đồng bộ, và dùng timeline/span details để xác minh tác động latency trước khi kết luận một dependency sâu là nguyên nhân sự cố.
