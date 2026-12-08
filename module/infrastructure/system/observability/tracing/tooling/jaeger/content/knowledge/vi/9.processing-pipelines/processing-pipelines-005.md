# Thêm, sửa, xóa thuộc tính bằng processor phù hợp

Trace nhận từ ứng dụng thường cần được chuẩn hóa trước khi lưu trữ. Một dịch vụ có thể gửi tên môi trường không đồng nhất, instrumentation cũ còn phát ra khóa thuộc tính đã lỗi thời, hoặc span chứa header nhạy cảm không được phép lưu. Trong Jaeger v2, các processor của OpenTelemetry Collector có thể bổ sung, cập nhật, chuẩn hóa hoặc loại bỏ thuộc tính ngay trong pipeline trace trước khi exporter chuyển dữ liệu tới storage.

Chọn đúng processor phụ thuộc vào nơi thuộc tính được gắn. Resource attributes mô tả dịch vụ hoặc instance phát telemetry; span attributes mô tả một thao tác; event attributes mô tả một sự kiện trong span. Processor `resource` phù hợp để thay đổi Resource, `attributes` xử lý thuộc tính của span theo các action đơn giản, còn `transform` dùng OpenTelemetry Transformation Language (OTTL) khi cần điều kiện hoặc logic phức tạp hơn.

## 1. Thuộc tính được xử lý ở đâu trong pipeline?

Một pipeline trace trong OpenTelemetry Collector gồm receiver, processor và exporter. Receiver tiếp nhận OTLP; processor xử lý dữ liệu theo thứ tự được khai báo; exporter chuyển trace đến backend. Jaeger v2 dựa trên Collector nên việc thêm hoặc xóa thuộc tính được thực hiện trong pipeline trước bước lưu trữ.

```mermaid
flowchart LR
    A["Ứng dụng / OTLP"] --> B["Receiver"]
    B --> C["Resource processor"]
    C --> D["Attributes processor"]
    D --> E["Transform processor"]
    E --> F["Batch processor"]
    F --> G["Jaeger storage exporter"]
    G --> H["Trace storage"]
    H --> I["Jaeger Query / UI"]
```

Mỗi loại thuộc tính có phạm vi riêng:

| Vị trí | Ví dụ | Processor phù hợp |
|---|---|---|
| Resource attributes | `service.name`, `service.version`, `deployment.environment.name` | `resource` hoặc `transform` ở context resource |
| Span attributes | `http.route`, `http.response.status_code`, `app.retry.count` | `attributes` hoặc `transform` ở context span |
| Span event attributes | Thông tin của một event bên trong span | `attributes` hoặc `transform` với context span event |
| Thuộc tính cần điều kiện hoặc chuyển đổi phức tạp | Đổi khóa theo điều kiện, chuẩn hóa giá trị, xóa trường phụ sau khi chuyển | `transform` với OTTL |

Không nên dùng một processor chỉ vì tên của nó có vẻ phù hợp. Hãy xác định thuộc tính nằm ở Resource hay Span trước. Nếu muốn chuẩn hóa môi trường của dịch vụ, sửa Resource. Nếu muốn xóa header authorization khỏi từng span, sửa span attributes. Nếu muốn chỉ tạo một thuộc tính khi trường nguồn tồn tại, dùng OTTL có điều kiện.

## 2. Phân biệt resource, attributes và transform processor

### Resource processor

Processor `resource` thay đổi Resource attributes. Nó phù hợp khi cần thêm hoặc chuẩn hóa thông tin nhận diện nguồn phát telemetry, chẳng hạn môi trường triển khai, namespace dịch vụ hoặc một nhãn do nền tảng quản lý.

Ví dụ:

```yaml
processors:
  resource/standardize:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert
```

`upsert` thêm khóa nếu chưa có và cập nhật nếu khóa đã tồn tại. `insert` chỉ thêm khi khóa chưa tồn tại, vì vậy không ghi đè giá trị do ứng dụng cung cấp. Trong môi trường nhiều dịch vụ hoặc nhiều môi trường, không nên gán một giá trị cố định chung cho mọi Resource nếu Collector đang nhận dữ liệu từ nhiều nguồn. Giá trị cố định chỉ phù hợp khi pipeline thực sự đại diện cho một môi trường hoặc một phạm vi dịch vụ đã biết.

### Attributes processor

Processor `attributes` thực hiện các thao tác đơn giản trên thuộc tính của span hoặc event, ví dụ thêm khóa, cập nhật giá trị, xóa trường hoặc băm giá trị. Đây là lựa chọn dễ đọc khi quy tắc xử lý có thể mô tả bằng danh sách action.

Ví dụ xóa header nhạy cảm và chuẩn hóa một thuộc tính ứng dụng:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: app.legacy.route
        action: delete
      - key: app.release.channel
        value: stable
        action: upsert
```

Các action trong danh sách được thực hiện theo thứ tự. Nếu nhiều action cùng tác động một khóa, thứ tự có thể làm thay đổi kết quả cuối. Hãy giữ danh sách ngắn, rõ mục đích và tránh các action mâu thuẫn.

### Transform processor

Processor `transform` dùng OTTL để viết quy tắc có điều kiện hoặc thao tác trên nhiều trường. Nó phù hợp khi cần kiểm tra giá trị nguồn, đổi cấu trúc thuộc tính, chuẩn hóa dữ liệu theo điều kiện hoặc xử lý Resource, span và event trong cùng một processor.

Ví dụ: nếu span chưa có `http.route` nhưng có mẫu route tùy chỉnh, chuyển giá trị sang khóa chuẩn rồi xóa khóa cũ:

```yaml
processors:
  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.route"], attributes["app.route_template"]) where attributes["http.route"] == nil and attributes["app.route_template"] != nil
          - delete_key(attributes, "app.route_template")
```

Điều kiện giúp không ghi đè `http.route` đã có. Sau khi chuyển, câu lệnh xóa bỏ trường tùy chỉnh để schema lưu trữ chỉ còn khóa chuẩn. Với `error_mode: ignore`, lỗi của câu lệnh được bỏ qua để xử lý tiếp; cần theo dõi log và metric của Collector để phát hiện quy tắc OTTL không áp dụng như mong đợi. Trong các tình huống cần bảo đảm nghiêm ngặt, cân nhắc cách xử lý lỗi phù hợp thay vì âm thầm bỏ qua.

## 3. Các action thường dùng của attributes processor

Các action phổ biến:

| Action | Hành vi | Trường hợp dùng |
|---|---|---|
| `insert` | Thêm khóa nếu khóa chưa tồn tại | Bổ sung nhãn mặc định mà không ghi đè dữ liệu nguồn |
| `update` | Chỉ thay giá trị khi khóa đã tồn tại | Chuẩn hóa trường đã được instrumentation tạo |
| `upsert` | Thêm nếu chưa có hoặc cập nhật nếu đã có | Áp dụng giá trị chuẩn cho mọi span phù hợp |
| `delete` | Xóa khóa | Loại bỏ thuộc tính lỗi thời hoặc nhạy cảm |
| `hash` | Băm giá trị thuộc tính | Giảm việc hiển thị trực tiếp một giá trị định danh trong một số tình huống |
| `extract` | Trích xuất thuộc tính từ chuỗi theo biểu thức chính quy | Tách trường con từ một thuộc tính dạng văn bản |
| `convert` | Chuyển kiểu dữ liệu theo kiểu được hỗ trợ | Chuẩn hóa kiểu của thuộc tính |

Không phải mọi action đều phù hợp với mọi kiểu dữ liệu hoặc phiên bản component. Kiểm tra tài liệu của phiên bản Collector được đóng gói trong Jaeger v2 để xác nhận action và các trường cấu hình được hỗ trợ. Ví dụ, chuyển kiểu thất bại khi giá trị không thể chuyển đổi; cần kiểm tra log hoặc metric để biết có dữ liệu bị bỏ qua hay không.

Băm không tương đương xóa hoặc ẩn danh hóa hoàn toàn. Giá trị băm có thể vẫn cho phép liên kết các request, suy đoán giá trị gốc trong miền dữ liệu nhỏ hoặc tạo rủi ro riêng tư. Không dùng `hash` để biến token, mật khẩu hay dữ liệu cá nhân thành dữ liệu an toàn. Với thông tin bí mật, ưu tiên xóa ngay trước khi export tới storage.

## 4. Chọn đúng processor theo mục tiêu

| Mục tiêu | Processor đề xuất | Ví dụ |
|---|---|---|
| Thêm môi trường vào Resource | `resource` | `deployment.environment.name=production` |
| Bổ sung namespace nếu chưa có | `resource` | `service.namespace=commerce` với action insert |
| Xóa token hoặc cookie khỏi span | `attributes` | Delete header authorization/cookie |
| Chuẩn hóa nhãn release cho span | `attributes` | Upsert `app.release.channel` |
| Chỉ đổi route khi trường chuẩn chưa tồn tại | `transform` | Dùng điều kiện OTTL trên `http.route` |
| Chuyển dữ liệu từ khóa cũ sang khóa mới rồi xóa khóa cũ | `transform` | Set trường mới, sau đó delete_key trường cũ |
| Áp dụng quy tắc khác nhau theo giá trị hoặc loại span | `transform` | Điều kiện OTTL dựa trên thuộc tính và span context |

Nếu một thao tác có thể thực hiện bằng action đơn giản, `attributes` hoặc `resource` thường dễ vận hành hơn. Dùng `transform` khi thật sự cần biểu thức điều kiện hoặc nhiều bước logic. Cấu hình quá phức tạp làm tăng chi phí đọc hiểu, kiểm thử và xử lý lỗi.

Một thuộc tính chỉ nên được sửa ở một tầng có trách nhiệm rõ ràng. Nếu SDK, Collector edge và gateway cùng ghi đè `deployment.environment.name`, người vận hành sẽ khó xác định nguồn nào quyết định giá trị cuối. Hãy thống nhất nguồn sự thật: SDK có thể cung cấp danh tính dịch vụ và phiên bản; Collector Kubernetes bổ sung metadata pod; gateway có thể chuẩn hóa các trường được tổ chức quản lý.

## 5. Kết hợp nhiều processor trong Jaeger v2 pipeline

Ví dụ dưới đây minh họa cách nối processor vào traces pipeline. Exporter `jaeger_storage_exporter` được giả định đã cấu hình để ghi vào backend Jaeger v2 tương ứng; các extension và backend storage được khai báo trong phần cấu hình storage của deployment.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 512

  resource/standardize:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: service.namespace
        value: commerce
        action: insert

  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: app.legacy.route
        action: delete

  transform/normalize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - set(attributes["http.route"], attributes["app.route_template"]) where attributes["http.route"] == nil and attributes["app.route_template"] != nil
          - delete_key(attributes, "app.route_template")

  batch:
    timeout: 5s
    send_batch_size: 1024

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors:
        - memory_limiter
        - resource/standardize
        - attributes/sanitize
        - transform/normalize
        - batch
      exporters: [jaeger_storage_exporter]
```

Điểm quan trọng nằm ở thứ tự processor trong `service.pipelines.traces.processors`:

1. `memory_limiter` kiểm soát bộ nhớ khi tải tăng.
2. `resource/standardize` bổ sung hoặc chuẩn hóa Resource attributes.
3. `attributes/sanitize` xóa các trường span không được phép lưu.
4. `transform/normalize` chuyển đổi thuộc tính theo điều kiện.
5. `batch` gom dữ liệu trước khi export.

Collector thực thi processor theo thứ tự trong pipeline. Một processor chỉ được khai báo ở phần `processors` chưa có nghĩa là nó sẽ chạy; phải tham chiếu đúng tên instance trong pipeline. Tên dạng `attributes/sanitize` hoặc `resource/standardize` gồm loại component và tên instance. Nếu đổi tên instance, cần cập nhật pipeline tương ứng.

Nếu pipeline còn filter hoặc sampling processor, hãy đặt chúng sau khi các thuộc tính mà điều kiện filter/sampling cần đã được chuẩn hóa. Nếu chính sách sampling dựa trên `app.release.channel` nhưng trường này chỉ được thêm sau sampler, quyết định sampling sẽ không nhìn thấy giá trị đó. Với tail sampling, còn phải bảo đảm tất cả span của cùng trace được định tuyến tới cùng sampler.

## 6. Thêm thuộc tính có kiểm soát

Thêm thuộc tính giúp truy vấn và phân tích dễ hơn khi dữ liệu nguồn thiếu ngữ cảnh. Tuy nhiên, không nên tự động gắn một giá trị cố định cho mọi span nếu nó không đúng với mọi request.

Ví dụ, thêm nhãn release channel cho toàn bộ span trong một pipeline chỉ hợp lý khi pipeline đó thực sự nhận telemetry từ nhóm canary. Nếu gateway nhận dữ liệu của cả stable và canary, gán `app.release.channel=stable` tại gateway sẽ làm sai dữ liệu của canary. Trong trường hợp đó, hãy để ứng dụng hoặc Resource detector cung cấp giá trị thực tế, hoặc phân luồng pipeline theo nguồn đã xác thực.

Tương tự, `deployment.environment.name` nên phản ánh môi trường của workload. Một gateway tập trung nhận trace từ nhiều cluster không nên upsert mọi Resource thành `production`. Có thể bổ sung metadata tại Collector gần nguồn, hoặc dùng processor điều kiện dựa trên nhãn đã xác thực.

Khi thêm thuộc tính mới, xác định:

- Tên có trùng với Semantic Convention hiện có không?
- Thuộc tính là Resource, span hay event?
- Kiểu dữ liệu và miền giá trị có ổn định không?
- Giá trị được lấy từ đâu và có đáng tin cậy không?
- Có làm tăng cardinality hoặc tiết lộ thông tin nhạy cảm không?
- Backend có cần lập chỉ mục trường này để truy vấn không?

Ưu tiên tên chuẩn của OpenTelemetry khi có quy ước tương ứng. Với thuộc tính tùy chỉnh, dùng namespace riêng như `app.*`, ghi định nghĩa và kiểu dữ liệu để các dịch vụ không tự tạo nhiều biến thể cùng ý nghĩa.

## 7. Sửa và đổi tên thuộc tính an toàn

Khi đổi tên một thuộc tính, có thể cần chuyển giá trị từ khóa cũ sang khóa mới, xác minh khóa mới đã có giá trị rồi mới xóa khóa cũ. Nếu dữ liệu nguồn có thể thiếu hoặc khóa mới đã tồn tại, phải đặt điều kiện để tránh ghi đè ngoài ý muốn.

Ví dụ OTTL ở phần trước chỉ chuyển `app.route_template` khi `http.route` chưa tồn tại. Cách làm này giữ giá trị chuẩn đã được instrumentation cung cấp. Nếu bỏ điều kiện, transform có thể ghi đè route chuẩn bằng giá trị cũ hoặc không chính xác.

Với thay đổi schema lớn, nên triển khai theo giai đoạn:

1. Bổ sung trường mới tại nguồn hoặc processor.
2. Trong thời gian chuyển tiếp, giữ trường cũ nếu dashboard hoặc truy vấn cũ còn phụ thuộc.
3. Xác minh trace mới có trường chuẩn với đúng kiểu và giá trị.
4. Cập nhật truy vấn, dashboard và quy trình điều tra sang trường mới.
5. Xóa trường cũ sau khi không còn consumer phụ thuộc.

Không đổi tên hoặc xóa `service.name` một cách tùy tiện. Đây là Resource attribute quan trọng để Jaeger phân loại service và xây dựng danh sách dịch vụ. Nếu cần chuẩn hóa tên dịch vụ, hãy có kế hoạch tương thích cho truy vấn lịch sử, dashboard và các công cụ phụ thuộc.

## 8. Xóa thuộc tính nhạy cảm và kiểm soát dữ liệu

Processor là một lớp hữu ích để loại bỏ dữ liệu không nên lưu vào trace. Ví dụ, header authorization, cookie, query parameter chứa token hoặc thuộc tính nghiệp vụ nhạy cảm có thể xuất hiện do instrumentation tự động. Cần xác định khóa thực tế được tạo bởi phiên bản instrumentation đang dùng rồi xóa đúng trường.

Ví dụ `attributes/sanitize` xóa hai trường header cụ thể. Trong thực tế, tên thuộc tính HTTP có thể phụ thuộc Semantic Conventions và phiên bản instrumentation. Hãy kiểm tra một trace thử nghiệm để xác nhận khóa trước khi triển khai chính sách. Nếu cần xóa nhiều khóa theo mẫu hoặc theo điều kiện, dùng transform với OTTL hoặc filter theo khả năng của phiên bản Collector.

Xóa dữ liệu càng sớm càng tốt trong pipeline, trước khi export tới backend hoặc gửi sang tầng Collector tiếp theo. Nếu dữ liệu nhạy cảm đã được chuyển tiếp qua một gateway hoặc lưu trong queue ở tầng trước, xóa ở Jaeger v2 backend không thể thu hồi bản sao đã được gửi đi. Với kiến trúc nhiều tầng, áp dụng chính sách ở ranh giới đầu tiên mà dữ liệu xuất hiện.

Không coi việc hash, mask hoặc đổi tên là biện pháp bảo vệ tuyệt đối. Token và bí mật phải được loại bỏ; dữ liệu cá nhân cần được xử lý theo chính sách quyền riêng tư, retention và quyền truy cập. Cũng cần hạn chế quyền truy cập cấu hình và endpoint debug vì chúng có thể làm lộ dữ liệu trước khi processor xóa.

## 9. Chẩn đoán khi processor không thay đổi dữ liệu như mong muốn

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Thuộc tính không được thêm | Processor chưa được nối vào pipeline, action insert gặp khóa đã tồn tại hoặc sai tên key | Kiểm tra pipeline và action |
| Giá trị cũ vẫn còn | Dùng insert thay vì update/upsert, hoặc processor không chạy | Xác minh action và thứ tự |
| Thuộc tính bị ghi đè ngoài ý muốn | Dùng upsert với giá trị cố định trên nhiều nguồn | Kiểm tra phạm vi pipeline và nguồn dữ liệu |
| Resource không đổi nhưng span attribute đổi | Dùng attributes processor cho Resource hoặc nhầm context OTTL | Dùng resource processor hoặc context resource |
| OTTL không chuyển trường | Điều kiện không đúng, tên key sai hoặc kiểu dữ liệu không phù hợp | Kiểm tra dữ liệu đầu vào và lỗi transform |
| Trace biến mất sau khi thêm processor | Filter/sampling cấu hình sai, lỗi xử lý hoặc exporter pipeline không còn được nối | Kiểm tra log, metric, thứ tự processor và exporter |
| Header nhạy cảm vẫn hiển thị | Sai tên thuộc tính, trường nằm ở event hoặc dữ liệu đã được export trước tầng sanitize | Kiểm tra span/event thực tế và vị trí processor |
| Pipeline không khởi động | Component không có trong Jaeger v2 distribution hoặc cấu hình sai schema | Đọc lỗi khởi động và xác nhận component được đóng gói |

Để debug, gửi một trace thử nghiệm có một số thuộc tính dễ nhận biết. So sánh dữ liệu trước và sau từng processor bằng debug exporter hoặc công cụ quan sát phù hợp với bản build đang dùng. Nếu bật debug exporter trong môi trường kiểm thử, bảo đảm không in token hoặc dữ liệu nhạy cảm ra log.

Kiểm tra log Collector khi khởi động để phát hiện component không được hỗ trợ hoặc sai cấu hình. Sau khi pipeline chạy, theo dõi số span nhận, số span export, lỗi processor, số span drop, queue và latency. Nếu trace còn tồn tại nhưng một thuộc tính vắng mặt, tập trung vào processor và context. Nếu toàn bộ trace biến mất, kiểm tra filter, sampling, exporter và storage.

## 10. Quy trình triển khai thay đổi processor

Một thay đổi thuộc tính có thể ảnh hưởng đến mọi trace đi qua pipeline, vì vậy cần triển khai có kiểm soát:

1. **Xác định dữ liệu nguồn:** lấy một trace mẫu và kiểm tra Resource, span, event cùng kiểu dữ liệu thực tế.
2. **Chọn processor:** dùng `resource` cho Resource attributes, `attributes` cho action đơn giản, `transform` cho logic có điều kiện.
3. **Viết quy tắc nhỏ:** chỉ thêm hoặc xóa các khóa cần thiết; tránh thay đổi nhiều trường không liên quan trong cùng một lần.
4. **Kiểm tra component:** xác nhận processor và phiên bản OTTL có trong Jaeger v2 image hoặc Collector distribution.
5. **Kiểm thử pipeline:** chạy một trace thử nghiệm và so sánh trước/sau; kiểm tra cả span bình thường, span lỗi và event nếu có.
6. **Triển khai từng bước:** cập nhật cấu hình ở môi trường staging trước, sau đó rollout production theo phạm vi phù hợp.
7. **Theo dõi kết quả:** quan sát log, metric, queue, số span drop và khả năng truy vấn trường đã thay đổi.
8. **Chuẩn bị rollback:** lưu cấu hình trước thay đổi và biết cách khôi phục nếu processor làm mất dữ liệu hoặc phá truy vấn.

Cần nhớ rằng cấu hình processor chỉ tác động tới telemetry đi qua pipeline sau khi cấu hình có hiệu lực. Trace đã lưu trong storage không tự động được cập nhật khi thay đổi processor. Nếu muốn sửa dữ liệu lịch sử, cần một quy trình migration hoặc xử lý backend riêng; không thể kỳ vọng Collector processor hồi tố dữ liệu đã ghi.

## 11. Checklist trước khi đưa processor vào production

- Đã xác định thuộc tính nằm ở Resource, span hay event.
- Chọn đúng `resource`, `attributes` hoặc `transform` theo phạm vi và độ phức tạp.
- Action `insert`, `update`, `upsert` và `delete` có ngữ nghĩa đúng với mục tiêu.
- Quy tắc OTTL có điều kiện rõ ràng và xử lý lỗi được lựa chọn có chủ đích.
- Processor đã được nối vào đúng traces pipeline theo đúng thứ tự.
- Component và schema có trong Jaeger v2 distribution đang triển khai.
- Thuộc tính nhạy cảm được xóa trước khi dữ liệu rời khỏi ranh giới kiểm soát.
- Không ghi đè `service.name`, phiên bản hoặc môi trường bằng giá trị chung sai phạm vi.
- Kiểm thử trace bình thường, trace lỗi và trường hợp thiếu thuộc tính nguồn.
- Theo dõi log, metric, số span drop, exporter và khả năng truy vấn sau rollout.
- Có cấu hình rollback và tài liệu hóa schema mới cho dashboard, truy vấn và nhóm vận hành.

Trong Jaeger v2, processor là nơi chuẩn hóa dữ liệu trace trước khi lưu và truy vấn. Chọn `resource` cho danh tính nguồn phát, `attributes` cho các action đơn giản trên span và `transform` cho quy tắc OTTL có điều kiện giúp pipeline dễ hiểu và kiểm soát. Khi đặt processor đúng vị trí, đúng thứ tự và kiểm tra kết quả trước khi export, người vận hành có thể bổ sung ngữ cảnh, loại bỏ dữ liệu không cần thiết và duy trì schema trace nhất quán giữa các dịch vụ.
