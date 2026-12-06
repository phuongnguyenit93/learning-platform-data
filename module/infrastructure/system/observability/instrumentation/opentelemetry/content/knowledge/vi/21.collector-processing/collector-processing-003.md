# attributes processor và resource processor

OpenTelemetry Collector có hai processor thường dùng để chuẩn hóa metadata: **attributes processor** và **resource processor**. Cả hai đều thêm, cập nhật hoặc xóa key-value, nhưng thao tác trên hai phạm vi khác nhau.

- **attributes processor** sửa attributes gắn với từng telemetry record: span, span event, metric data point, log record.
- **resource processor** sửa Resource attributes mô tả thực thể phát telemetry, chẳng hạn service, process, container hoặc host.

Phân biệt đúng hai phạm vi này giúp tránh đặt dữ liệu của một request lên toàn bộ service, tránh làm sai service identity và giữ cho traces, metrics, logs có metadata nhất quán.

## 1. Resource và record attributes khác nhau thế nào?

Mỗi telemetry record có thể mang dữ liệu ở nhiều cấp. Resource mô tả nguồn phát; attributes mô tả sự kiện hoặc phép đo cụ thể.

| Phạm vi | Gắn với | Ví dụ |
| --- | --- | --- |
| Resource attributes | Một nguồn phát telemetry | service.name, service.version, deployment.environment.name |
| Span attributes | Một thao tác trong trace | http.request.method, payment.provider |
| Span event attributes | Một event bên trong span | exception.type, retry.attempt |
| Metric data point attributes | Một chuỗi thời gian/điểm dữ liệu | http.route, response.status |
| Log record attributes | Một bản ghi log | error.type, order.channel |

Ví dụ, service name và environment thường là Resource attributes vì chúng mô tả tiến trình hoặc service phát dữ liệu. HTTP method, route và kết quả thanh toán thuộc record vì chúng thay đổi theo request hoặc thao tác.

~~~mermaid
flowchart TD
    R[Resource: service.name, environment] --> S[Telemetry signal]
    S --> T[Span / Metric Data Point / LogRecord]
    T --> A[Record attributes: route, result, error]
    T --> B[Timestamp, body, value, span context]
~~~

Resource được gắn với telemetry trước khi record được export. Nhiều span, metric data point và log record từ cùng một nguồn có thể chia sẻ cùng Resource. Record attributes có phạm vi hẹp hơn và có thể khác nhau giữa từng request.

## 2. Attributes processor làm gì?

Attributes processor chỉnh sửa attributes của telemetry record trong Collector pipeline. Nó phù hợp khi cần chuẩn hóa key-value, xóa trường nhạy cảm, đổi tên key hoặc bổ sung metadata ở cấp record.

Các thao tác phổ biến:

| Action | Hành vi |
| --- | --- |
| insert | Thêm key nếu key chưa tồn tại |
| update | Cập nhật key nếu key đã tồn tại |
| upsert | Thêm mới hoặc cập nhật key |
| delete | Xóa key |
| hash | Băm giá trị của key theo hỗ trợ của processor |

Một số phiên bản hoặc cấu hình còn hỗ trợ thao tác nâng cao như extract hoặc convert. Kiểm tra tài liệu của đúng Collector distribution/version trước khi sử dụng các action đó.

Ví dụ xóa attribute chứa header nhạy cảm và chuẩn hóa kết quả thanh toán:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: payment.result
        value: accepted
        action: upsert
      - key: legacy.region
        action: delete
~~~

Processor này tác động lên record attributes trong các signal mà nó được gắn vào pipeline. Nó không thay đổi Resource attributes, body của log, tên span hoặc giá trị metric.

## 3. Resource processor làm gì?

Resource processor chỉnh sửa Resource attributes. Nó phù hợp để bổ sung hoặc chuẩn hóa metadata của nguồn phát như namespace, environment hoặc cloud region.

Ví dụ:

~~~yaml
processors:
  resource/identity:
    attributes:
      - key: service.namespace
        value: commerce
        action: insert
      - key: deployment.environment.name
        value: production
        action: upsert
      - key: cloud.region
        value: ap-southeast-1
        action: insert
~~~

Ở đây, processor thêm namespace và cloud region nếu chưa có, đồng thời đặt environment thành production. Các thuộc tính này sẽ mô tả nguồn phát telemetry thay vì một request riêng lẻ.

Resource processor không thay đổi span attributes, metric data point attributes hoặc log record attributes. Nếu cần xóa một trường trong từng log record, dùng attributes processor trên pipeline logs.

## 4. Chọn đúng processor theo câu hỏi cần trả lời

| Nhu cầu | Processor phù hợp | Phạm vi |
| --- | --- | --- |
| Thêm deployment environment cho service | resource | Resource attributes |
| Chuẩn hóa service namespace | resource | Resource attributes |
| Xóa authorization header khỏi span | attributes | Span attributes |
| Chuẩn hóa payment result trên từng span | attributes | Span attributes |
| Xóa trường nhạy cảm khỏi log record | attributes | Log attributes |
| Thêm dimension vào metric data point | attributes | Metric attributes |
| Đổi tên một attribute của request | attributes | Record attributes |
| Gắn cloud region cho nguồn phát | resource | Resource attributes |

Một cách tự kiểm tra đơn giản: nếu giá trị trả lời “telemetry này đến từ service/instance nào?”, đó thường là Resource. Nếu trả lời “request, span, phép đo hoặc log này có đặc điểm gì?”, đó thường là record attribute.

Không nên dùng Resource để lưu request ID, user ID, order ID hoặc route riêng của từng request. Các giá trị này không mô tả nguồn phát và có thể khiến dữ liệu bị gắn sai phạm vi.

## 5. Hiểu insert, update, upsert và delete

Bốn action cơ bản giúp kiểm soát việc thay đổi dữ liệu:

- **insert:** chỉ thêm khi key chưa có; giữ nguyên giá trị hiện tại nếu đã tồn tại.
- **update:** chỉ thay giá trị khi key đã có; không tạo key mới.
- **upsert:** luôn bảo đảm key có giá trị được chỉ định, dù trước đó đã có hay chưa.
- **delete:** xóa key nếu có; không cần khai báo value.

Ví dụ minh họa:

~~~yaml
processors:
  attributes/normalize:
    actions:
      - key: deployment.zone
        value: zone-a
        action: insert
      - key: payment.status
        value: normalized
        action: update
      - key: telemetry.owner
        value: platform
        action: upsert
      - key: user.password
        action: delete
~~~

Nếu record đã có deployment.zone, action insert giữ nguyên giá trị nguồn. Nếu payment.status chưa tồn tại, update không tạo nó. Upsert ghi giá trị platform bất kể key có trước đó hay chưa.

Chọn action theo quyền ưu tiên dữ liệu:

- Dùng insert khi muốn giữ metadata đáng tin cậy từ nguồn và chỉ bổ sung giá trị còn thiếu.
- Dùng update khi chỉ muốn chuẩn hóa một trường đã được phát ra.
- Dùng upsert khi Collector phải áp đặt giá trị thống nhất.
- Dùng delete khi trường không được phép đi tiếp hoặc không còn hữu ích.

## 6. Thêm hoặc chuẩn hóa Resource attributes

Resource attributes thường được thiết lập ở SDK/Java Agent tại nguồn. Collector có thể bổ sung metadata hạ tầng hoặc áp dụng quy tắc chuẩn hóa chung.

Ví dụ fallback service identity:

~~~yaml
processors:
  resource/fallback:
    attributes:
      - key: service.name
        value: unknown-service
        action: insert
      - key: deployment.environment.name
        value: staging
        action: insert
~~~

Với action insert, giá trị service.name hiện có từ SDK được giữ nguyên; unknown-service chỉ được thêm nếu nguồn chưa cung cấp key đó. Đây là fallback, không phải cách thay thế cấu hình service name tại ứng dụng.

Nếu dùng upsert cho service.name, Collector sẽ ghi đè service identity từ mọi nguồn đi qua pipeline đó. Điều này chỉ phù hợp khi pipeline chỉ phục vụ một service hoặc có điều kiện định tuyến/match bảo đảm giá trị áp dụng đúng. Với gateway nhận telemetry của nhiều service, không đặt một service.name cố định bằng upsert cho toàn bộ dữ liệu.

## 7. Chuẩn hóa attributes cho traces

Ví dụ pipeline traces xóa trường không cần thiết và chuẩn hóa một attribute nghiệp vụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  attributes/trace-cleanup:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: payment.provider
        value: bank-a
        action: update
  resource/trace-resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/trace-resource, attributes/trace-cleanup, batch]
      exporters: [debug]
~~~

Resource processor thêm environment nếu nguồn chưa cung cấp. Attributes processor chỉ cập nhật payment.provider nếu key đó đã tồn tại và xóa authorization attribute. Batch gom các span trước khi chuyển tiếp.

Tên attribute phải khớp dữ liệu thực tế được phát ra. Semantic conventions có thể biểu diễn một số header dưới dạng attribute có kiểu mảng; hãy kiểm tra payload thực tế và phiên bản instrumentation trước khi viết rule xóa.

## 8. Chuẩn hóa attributes cho metrics

Attributes processor có thể chỉnh sửa attributes của metric data point. Điều này hữu ích để đổi tên dimension cũ, xóa label không cần thiết hoặc chuẩn hóa giá trị.

Ví dụ:

~~~yaml
processors:
  attributes/metric-dimensions:
    actions:
      - key: region
        value: ap-southeast-1
        action: upsert
      - key: customer.email
        action: delete
~~~

Nếu cần bổ sung metadata mô tả service hoặc instance cho toàn bộ metric, dùng resource processor thay vì thêm cùng một dimension vào từng data point.

Cẩn trọng khi xóa metric attribute. Attributes xác định các chuỗi thời gian riêng biệt. Xóa một dimension có thể khiến các chuỗi trước đó khác nhau trở nên giống nhau; backend hoặc exporter có thể gặp dữ liệu trùng series hoặc thay đổi cách tổng hợp. Kiểm thử query, aggregation và cardinality trước khi áp dụng rộng.

## 9. Chuẩn hóa attributes cho logs

Log record attributes chứa dữ liệu có cấu trúc để tìm kiếm và lọc. Attributes processor có thể xóa trường nhạy cảm hoặc đổi key theo quy ước chung.

Ví dụ:

~~~yaml
processors:
  attributes/log-cleanup:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: user.password
        action: delete
      - key: error.category
        value: application
        action: upsert
~~~

Processor này chỉ tác động record attributes. Nó không tự sửa nội dung Body của log. Nếu secret bị ghi trực tiếp trong Body, xóa attribute không loại bỏ được secret đó; cần xử lý ở nguồn hoặc dùng processor phù hợp với nội dung body nếu distribution hỗ trợ.

Không coi việc hash một trường là ẩn danh hoàn toàn. Với giá trị có miền nhỏ như email domain, mã vùng hoặc trạng thái, kẻ quan sát có thể dò ngược bằng cách thử các giá trị khả dĩ. Ưu tiên loại bỏ dữ liệu không cần thiết và lọc tại nguồn.

## 10. Cùng processor có thể được dùng trong nhiều pipeline

Một component có thể được tham chiếu trong nhiều pipeline nếu component hỗ trợ signal tương ứng. Cấu hình vẫn phải thể hiện rõ processor được áp dụng ở đâu.

~~~yaml
processors:
  resource/common:
    attributes:
      - key: deployment.environment.name
        value: production
        action: insert
  attributes/remove-secrets:
    actions:
      - key: user.password
        action: delete
      - key: api.key
        action: delete
  batch:

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/common, attributes/remove-secrets, batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp]
      processors: [resource/common, attributes/remove-secrets, batch]
      exporters: [otlp/metrics-backend]
    logs:
      receivers: [otlp]
      processors: [resource/common, attributes/remove-secrets, batch]
      exporters: [otlp/logs-backend]
~~~

Ví dụ minh họa cách tham chiếu processor; các exporter phải được khai báo tương ứng trong cấu hình hoàn chỉnh. Trước khi tái sử dụng processor trên nhiều signal, xác nhận action và key có ý nghĩa với từng loại dữ liệu. Ví dụ user.password có thể xuất hiện ở logs nhưng không có trong metrics.

Nếu mỗi signal cần chính sách khác nhau, tạo component instance riêng như attributes/traces, attributes/metrics và attributes/logs để tránh vô tình áp dụng cùng quy tắc lên dữ liệu không liên quan.

## 11. Thứ tự processor trong pipeline

Collector chạy processor theo thứ tự chúng được liệt kê trong pipeline. Thứ tự có thể ảnh hưởng kết quả cuối cùng.

Ví dụ:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/identity, attributes/sanitize, batch]
      exporters: [otlp/backend]
~~~

Ý nghĩa:

1. memory_limiter bảo vệ bộ nhớ sớm trong pipeline.
2. resource/identity bổ sung metadata nguồn phát.
3. attributes/sanitize xóa hoặc chuẩn hóa record attributes.
4. batch gom dữ liệu trước khi export.

Nếu một processor cần đọc giá trị trước khi processor khác xóa nó, hãy đặt processor đọc trước. Nếu cần thêm Resource attribute rồi dùng điều kiện downstream dựa trên Resource đó, thứ tự cũng phải bảo đảm dữ liệu đã tồn tại.

Không có một thứ tự cố định phù hợp với mọi pipeline. Hãy sắp xếp theo phụ thuộc dữ liệu và mục tiêu xử lý.

## 12. Điều kiện áp dụng và phạm vi pipeline

Processor chỉ áp dụng cho signal pipeline nơi nó được khai báo. Một attributes processor trong pipeline traces không tự chạy trên logs hoặc metrics.

Để áp dụng chính sách theo service, namespace hoặc điều kiện khác, có thể kết hợp processor với filter hoặc cơ chế routing phù hợp trong Collector distribution. Không giả định resource processor tự động chọn đúng service khi một gateway nhận dữ liệu từ nhiều ứng dụng.

Khi cần áp dụng các rule khác nhau theo môi trường hoặc nhóm service:

- Tách pipeline theo receiver/exporter hoặc route phù hợp.
- Dùng processor filter/routing được hỗ trợ trong distribution.
- Chỉ dùng upsert cố định khi phạm vi dữ liệu đã được cô lập.
- Kiểm tra dữ liệu sau từng nhánh để tránh áp dụng nhầm policy.

## 13. Bảo mật và dữ liệu nhạy cảm

Attributes và Resource đều có thể được export sang backend. Chúng không phải kho lưu trữ an toàn chỉ vì được gọi là metadata.

Một số trường cần xem xét loại bỏ hoặc bảo vệ:

- Authorization header, access token và API key.
- Password, session cookie và secret.
- Email, số điện thoại hoặc thông tin định danh cá nhân.
- Query string có chứa token hoặc dữ liệu riêng tư.
- Payload nghiệp vụ không cần thiết cho quan sát.

Attributes processor có thể xóa hoặc hash record attributes; resource processor có thể xóa hoặc chuẩn hóa Resource attributes. Nhưng processor không thay thế kiểm soát dữ liệu tại nguồn. Nếu dữ liệu nhạy cảm nằm trong log Body, exception message hoặc span event body, rule trên attributes không xử lý được trường đó.

Ưu tiên không phát dữ liệu nhạy cảm ngay từ ứng dụng. Dùng Collector làm lớp phòng vệ bổ sung, không phải lớp duy nhất.

## 14. Cardinality và tác động đến backend

Thêm attribute vào metrics có thể làm tăng số chuỗi thời gian. Ví dụ, nếu thêm user.id vào mỗi data point, số lượng series có thể tăng theo số người dùng.

Resource attributes cũng tham gia phân biệt nguồn phát và có thể làm tăng số nhóm dữ liệu nếu dùng giá trị thay đổi liên tục. Resource phù hợp với service, instance, cluster hoặc namespace; không phù hợp với request ID hoặc user ID.

Khi chuẩn hóa hoặc xóa attributes:

- Xác định dimension nào thực sự cần cho truy vấn.
- Tránh thêm giá trị duy nhất cho mỗi request vào metrics.
- Không xóa dimension nếu dashboard cần phân biệt các nhóm quan trọng.
- Kiểm tra backend có thể xử lý series sau khi dimension bị xóa hay không.
- Theo dõi số lượng active series và chi phí lưu trữ sau thay đổi.

## 15. Phân biệt processor với cấu hình tại SDK

Một số metadata có thể được thiết lập ở cả ứng dụng và Collector. Nên quyết định tầng sở hữu để tránh mâu thuẫn.

| Metadata | Nơi ưu tiên | Vai trò của Collector |
| --- | --- | --- |
| service.name | SDK/Java Agent hoặc application config | Bổ sung fallback nếu thiếu; tránh ghi đè sai |
| service.version | SDK/Java Agent hoặc deployment config | Có thể chuẩn hóa khi nguồn chưa cung cấp |
| deployment.environment.name | Deployment/SDK config | Có thể bổ sung theo môi trường gateway/agent |
| http.route | HTTP instrumentation tại nguồn | Có thể lọc hoặc chuẩn hóa record attribute |
| payment.provider | Instrumentation nghiệp vụ tại nguồn | Có thể đổi key hoặc xóa theo policy |
| cloud.region | Resource detector hoặc hạ tầng | Có thể enrich nếu Collector biết đúng node/cluster |

Đặt dữ liệu ở nguồn giúp giữ đúng ngữ cảnh khi telemetry đi qua nhiều tầng Collector. Processor phù hợp để chuẩn hóa tập trung hoặc thêm metadata mà nguồn không biết.

## 16. Kiểm thử rule trước khi triển khai rộng

Một thay đổi processor có thể ảnh hưởng đồng thời traces, metrics và logs. Nên kiểm tra từng signal và so sánh dữ liệu trước/sau.

Quy trình gợi ý:

1. Tạo payload thử có Resource attributes và record attributes phân biệt rõ.
2. Gửi payload qua pipeline staging.
3. Kiểm tra Resource sau resource processor.
4. Kiểm tra span/log/metric attributes sau attributes processor.
5. Xác nhận Body, span name, metric value và timestamps không bị thay đổi ngoài dự kiến.
6. Kiểm tra action insert/update/upsert với trường hợp key có và chưa có.
7. Kiểm tra key nhạy cảm đã biến mất khỏi mọi vị trí cần xử lý.
8. Kiểm tra cardinality và truy vấn backend.
9. Triển khai canary, theo dõi lỗi và rollback nếu dữ liệu sai.

Có thể dùng debug exporter trong môi trường thử nghiệm để quan sát kết quả processor. Không dùng debug exporter như backend production nếu không có lý do vận hành rõ ràng.

## 17. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| service.name không thay đổi | Dùng attributes processor trong khi service.name nằm ở Resource | Dùng resource processor |
| request attribute không đổi | Dùng resource processor cho record attribute | Dùng attributes processor |
| Rule không chạy | Processor được khai báo nhưng không có trong pipeline | Thêm vào service.pipelines của signal |
| Giá trị nguồn bị ghi đè | Dùng upsert thay vì insert | Chọn action theo ownership của dữ liệu |
| Key mới không xuất hiện | Dùng update khi key chưa tồn tại | Dùng insert hoặc upsert |
| Secret vẫn xuất hiện trong log | Secret nằm trong Body hoặc field khác | Lọc ở nguồn hoặc xử lý đúng trường chứa dữ liệu |
| Metric series tăng/đổi bất thường | Thêm hoặc xóa dimension làm thay đổi series identity | Kiểm thử cardinality và query |
| Metadata sai trên nhiều service | Upsert giá trị cố định ở gateway dùng chung | Tách pipeline hoặc dùng dữ liệu nguồn |
| Processor không được nhận diện | Collector binary không có component tương ứng | Kiểm tra distribution/version |
| Kết quả khác giữa traces và logs | Processor chỉ được tham chiếu trong một pipeline | Cấu hình riêng cho từng signal |

## 18. Checklist lựa chọn và cấu hình

- [ ] Xác định dữ liệu thuộc Resource hay record attributes.
- [ ] Dùng resource processor cho service/process/host metadata.
- [ ] Dùng attributes processor cho span, event, metric data point và log record attributes.
- [ ] Chọn insert, update, upsert hoặc delete theo quyền ưu tiên dữ liệu.
- [ ] Không ghi đè service identity của nhiều nguồn bằng một giá trị cố định.
- [ ] Thêm processor vào đúng signal pipeline.
- [ ] Xác nhận thứ tự processor đáp ứng phụ thuộc dữ liệu.
- [ ] Kiểm tra key thực tế và kiểu dữ liệu từ instrumentation.
- [ ] Không giả định attributes processor sửa được log Body.
- [ ] Xóa secret ở nguồn và dùng processor như lớp phòng vệ bổ sung.
- [ ] Đánh giá cardinality khi thêm/xóa metric dimensions.
- [ ] Kiểm thử kết quả với debug exporter hoặc staging backend.
- [ ] Xác nhận Collector distribution hỗ trợ các action đã dùng.
- [ ] Theo dõi dữ liệu sau rollout và có phương án rollback.

attributes processor và resource processor đều chuẩn hóa metadata nhưng ở hai phạm vi khác nhau. Resource processor mô tả nguồn phát telemetry; attributes processor mô tả từng span, metric data point hoặc log record. Chọn đúng processor, action và pipeline giúp Collector làm sạch dữ liệu, bổ sung metadata và giữ nhất quán giữa traces, metrics và logs mà không làm sai service identity hoặc vô tình tăng cardinality.
