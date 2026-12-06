# Cô lập dữ liệu giữa môi trường, đội và tenant

Một hệ thống OpenTelemetry thường thu thập telemetry từ nhiều môi trường, đội phát triển và tenant cùng lúc. Nếu các dữ liệu này đi chung Collector hoặc backend, cần bảo đảm một tenant không thể xem trace, metric hay log của tenant khác; môi trường staging không làm nhiễm dữ liệu production; và quyền truy cập của từng đội chỉ bao phủ phạm vi được giao.

Cô lập dữ liệu không chỉ là thêm `tenant.id` hoặc `deployment.environment.name` vào Resource. Các thuộc tính này giúp phân loại, truy vấn và định tuyến, nhưng bản thân chúng không xác thực nguồn gửi và không ngăn người dùng backend truy vấn dữ liệu ngoài phạm vi. Một thiết kế an toàn cần kết hợp identity đáng tin cậy, xác thực OTLP, routing có kiểm soát, backend authorization, storage/retention policy và kiểm thử chống truy cập chéo.

## 1. Phân biệt môi trường, đội và tenant

Ba chiều tổ chức này có thể giao nhau nhưng không đồng nghĩa:

- **Môi trường (environment):** nơi workload chạy, ví dụ development, staging, production.
- **Đội (team):** nhóm chịu trách nhiệm vận hành một hoặc nhiều service, ví dụ commerce-platform hoặc payments.
- **Tenant:** khách hàng/tổ chức độc lập dùng chung một nền tảng SaaS hoặc một hệ thống multi-tenant.

Một service production có thể phục vụ nhiều tenant; một tenant có thể gửi request đến nhiều service; một đội có thể sở hữu service ở nhiều môi trường.

| Chiều | Ví dụ | Dùng để |
| --- | --- | --- |
| Environment | production, staging | Tách dữ liệu theo vòng đời triển khai |
| Team | commerce, payments | Phân quyền và ownership vận hành |
| Tenant | tenant-42, acme-org | Cô lập dữ liệu khách hàng/tổ chức |
| Service | order-service | Xác định thành phần phát telemetry |
| Instance | pod-7f8c | Phân biệt replica hoặc runtime instance |

Không gộp ba chiều vào một nhãn chung như `scope=prod-commerce-acme`. Giữ từng thuộc tính riêng giúp policy rõ ràng và tránh nhầm lẫn khi thay đổi ownership hoặc triển khai.

## 2. Metadata giúp phân loại, nhưng không phải ranh giới bảo mật

Resource attributes như `service.name`, `deployment.environment.name`, `service.namespace` và một tenant identifier có thể giúp phân nhóm telemetry. Tuy nhiên, nếu client có thể tự gửi bất kỳ giá trị Resource nào, client có thể giả mạo tenant hoặc environment.

Ví dụ một request OTLP tự khai báo:

~~~yaml
resource:
  attributes:
    - key: tenant.id
      value: tenant-a
    - key: deployment.environment.name
      value: production
~~~

Các giá trị này chỉ là dữ liệu do nguồn gửi khai báo. Nếu một client không đáng tin cậy có thể gửi `tenant.id=tenant-a`, Collector không thể coi đó là bằng chứng client thuộc tenant-a.

Quy tắc:

- Xác thực client bằng credential/certificate hoặc identity của workload.
- Lấy tenant/team/environment từ nguồn identity đáng tin cậy.
- Chỉ dùng Resource attributes đã được xác minh để routing hoặc authorization.
- Không cho phép client tự chọn tenant đích chỉ bằng attribute.
- Kiểm tra và ghi đè/xóa metadata không đáng tin cậy trước khi đưa vào backend.

## 3. Xác định ranh giới cô lập trước khi chọn topology

Trước khi cấu hình Collector, quyết định dữ liệu nào được phép dùng chung và dữ liệu nào cần tách riêng.

Một số mô hình:

| Mô hình | Cách cô lập | Khi phù hợp |
| --- | --- | --- |
| Shared backend, tenant-aware authorization | Chung hạ tầng lưu trữ, truy vấn được lọc theo tenant | Backend hỗ trợ tenant isolation mạnh và kiểm thử được |
| Separate project/namespace | Tách project, workspace hoặc namespace trong backend | Đội/môi trường cần quyền và retention riêng |
| Separate credentials/exporters | Mỗi tenant hoặc nhóm dữ liệu có đích và credential riêng | Cần tách quyền ghi hoặc lưu trữ |
| Separate Collector gateway | Tách receiver, pipeline và credential theo trust boundary | Tenant có yêu cầu bảo mật hoặc residency khác nhau |
| Dedicated stack | Collector và backend riêng | Tenant có yêu cầu cách ly cao hoặc tuân thủ đặc biệt |

Không có một topology phù hợp mọi tổ chức. Mức cô lập cần dựa trên threat model, khả năng backend, số tenant, yêu cầu residency, chi phí và mức độ vận hành.

## 4. Cấu hình Resource identity cho Java/Spring Boot

Ở phía ứng dụng, đặt service identity và environment metadata ổn định. Với Java Agent, có thể cấu hình:

~~~bash
OTEL_SERVICE_NAME=order-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=production,service.version=1.4.0
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
~~~

Các thuộc tính trên mô tả service và deployment. Tenant identity thường không phải thuộc tính Resource của service nếu một service instance phục vụ nhiều tenant khác nhau. Nếu tenant thay đổi theo từng request, đặt nó vào span/log attributes đã được kiểm soát hoặc metadata của pipeline theo đúng yêu cầu backend; không gắn một tenant cố định lên Resource dùng chung cho mọi request.

Trong Spring Boot, cấu hình SDK có thể dùng Resource builder và environment variables. Dù dùng Java Agent hay SDK thủ công, service name và environment phải được quản lý bởi deployment configuration, không nhận từ request header tùy ý.

## 5. Tenant identity phải đến từ nguồn đáng tin cậy

Trong hệ thống multi-tenant, tenant thường được xác định sau khi xác thực người dùng hoặc service account. Không nên tin trực tiếp một header như `X-Tenant-ID` từ internet nếu gateway chưa xác thực và ràng buộc nó với principal.

Luồng an toàn thường là:

1. Gateway xác thực token/client certificate.
2. Identity layer xác định tenant được phép truy cập.
3. Gateway hoặc ứng dụng kiểm tra tenant scope của request.
4. Telemetry instrumentation ghi tenant identifier đã được xác minh nếu thật sự cần.
5. Collector nhận telemetry qua kết nối đã xác thực.
6. Routing/backend authorization dùng tenant context đáng tin cậy.

Tenant ID trong telemetry nên là identifier nội bộ đã được chuẩn hóa, không phải email, tên người dùng hoặc dữ liệu nhận dạng trực tiếp. Chỉ ghi tenant ID nếu có nhu cầu vận hành rõ ràng và backend có policy phù hợp.

## 6. Không để client tự quyết định tenant routing

Nếu Collector route telemetry theo `tenant.id` mà client được tự do khai báo attribute đó, client có thể gửi dữ liệu vào tenant khác hoặc giả mạo nguồn. Đây là lỗi confused-deputy: thành phần có quyền ghi vào nhiều đích lại tin vào metadata do caller không đáng tin cung cấp.

Để tránh:

- Xác thực sender trước khi nhận telemetry.
- Lấy tenant identity từ certificate, token claim đã xác minh hoặc gateway identity.
- Xóa tenant attribute do client cung cấp nếu không đáng tin.
- Gắn lại tenant identity từ authentication context.
- Chỉ route sau bước xác thực và kiểm tra policy.
- Không dùng attribute đơn lẻ làm cơ chế authorization.

Nếu Collector distribution không thể gắn identity đã xác thực vào pipeline theo cách đáng tin cậy, đặt một gateway/authentication layer trước Collector hoặc dùng Collector/backend riêng cho từng trust domain.

## 7. Phân tách pipeline theo môi trường

Môi trường production và non-production thường cần retention, quyền truy cập và destination khác nhau. Có thể triển khai Collector riêng theo môi trường:

~~~mermaid
flowchart TD
    A[Development workloads] --> B[Dev Collector]
    C[Staging workloads] --> D[Staging Collector]
    E[Production workloads] --> F[Production Collector]
    B --> G[Dev backend]
    D --> H[Staging backend]
    F --> I[Production backend]
~~~

Cách tách này giảm nguy cơ staging gửi nhầm vào production và giúp áp dụng credentials/retention riêng. Đổi lại, số Collector và backend cần vận hành nhiều hơn.

Nếu dùng chung gateway, cần xác thực environment từ deployment identity và route đến pipeline/exporter tương ứng. Không để client chọn destination bằng cách tự gửi `deployment.environment.name=production`.

## 8. Tách dữ liệu theo team

Team ownership có thể dùng để phân quyền dashboard, alert, logs và traces. Các metadata như `team.name` hoặc `service.namespace` có thể giúp tìm kiếm và quản lý catalog.

Ví dụ:

~~~bash
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.name=order-service,deployment.environment.name=production
~~~

Một service có thể được sở hữu bởi một team chính nhưng có nhiều contributor. Hãy dùng một định danh ownership ổn định do platform/deployment catalog quản lý; không lấy team từ tên branch hoặc request parameter.

Team label cũng không phải ranh giới bảo mật nếu backend không enforce authorization. Nếu team A có thể xóa filter hoặc truy vấn trực tiếp toàn bộ index, việc gắn `team.name=commerce` không cô lập dữ liệu.

## 9. Backend authorization là lớp bắt buộc

Sau khi Collector export, backend phải enforce quyền đọc và truy vấn. Một số khả năng cần có:

- Tenant/project/workspace isolation.
- RBAC theo team và môi trường.
- Attribute-based access control nếu backend hỗ trợ.
- Query scoping ở server side, không chỉ dashboard variable.
- Tách credential đọc/ghi.
- Audit log cho truy vấn và thay đổi policy.
- Retention và deletion theo tenant.
- Giới hạn export hoặc share link giữa các tenant.

Dashboard filter không phải security control. Người dùng có thể sửa query, gọi API trực tiếp hoặc mở datasource khác nếu backend không kiểm tra quyền.

## 10. Cấu hình Collector: xóa metadata không đáng tin và enrich sau xác thực

Collector có thể chuẩn hóa metadata bằng processor. Ví dụ resource processor xóa tenant attribute do client tự khai báo; sau đó một gateway tin cậy hoặc authentication-aware layer cung cấp giá trị đã xác minh.

~~~yaml
processors:
  resource/remove-untrusted-tenant:
    attributes:
      - key: tenant.id
        action: delete
      - key: team.name
        action: delete
      - key: deployment.environment.name
        action: delete
~~~

Đoạn này chỉ minh họa việc xóa key; nó không tự xác thực tenant hoặc gắn giá trị đáng tin cậy mới. Không thay thế các key vừa xóa bằng giá trị cố định trên gateway dùng chung cho nhiều tenant.

Để enrich an toàn, cần một nguồn identity tin cậy và cơ chế đưa kết quả xác thực vào đúng pipeline. Cách triển khai phụ thuộc authentication extension, gateway, service mesh hoặc hạ tầng cloud. Nếu không thể bảo đảm identity binding, tách endpoint/Collector theo tenant hoặc trust domain là lựa chọn dễ kiểm chứng hơn.

## 11. Authentication và TLS ở OTLP ingress

OTLP receiver cần được bảo vệ khi nhận dữ liệu từ nhiều workload hoặc tenant. Các biện pháp thường dùng:

- TLS để bảo vệ dữ liệu trên đường truyền.
- Mutual TLS để xác thực workload bằng client certificate.
- Authentication extension hoặc reverse proxy xác thực bearer token/service identity.
- Network policy giới hạn workload nào được kết nối.
- Endpoint riêng theo trust domain.
- Secret rotation và certificate rotation.
- Rate limit hoặc quota theo sender/tenant nếu hạ tầng hỗ trợ.

TLS chỉ mã hóa và xác thực endpoint theo cấu hình; nó không tự phân quyền tenant. mTLS xác định client certificate nhưng policy vẫn cần ánh xạ certificate identity sang tenant/team/environment hợp lệ.

Không đặt API key hoặc bearer token trong URL query, Resource attributes hoặc span/log attributes.

## 12. Routing theo tenant sau xác thực

Khi tenant identity đã được xác thực, Collector/gateway có thể định tuyến dữ liệu tới exporter hoặc backend phù hợp. Ví dụ khái niệm:

~~~mermaid
flowchart TD
    A[OTLP sender] --> B[Authenticated ingress]
    B --> C{Verified tenant identity}
    C -->|Tenant A| D[Pipeline A]
    C -->|Tenant B| E[Pipeline B]
    C -->|Unknown / denied| F[Reject or quarantine]
    D --> G[Backend A]
    E --> H[Backend B]
~~~

Routing có thể dựa trên authentication context, endpoint riêng hoặc một attribute đã được gateway gắn sau xác thực. Không dựa vào raw `tenant.id` từ payload khi chưa xác minh.

Một số Collector component có thể route theo Resource/record attributes, nhưng khả năng truy cập authentication context và enforcement policy khác nhau theo distribution. Hãy xác nhận component thực tế hỗ trợ dữ liệu nào. Nếu routing policy chỉ thấy OTLP attributes, phải bảo đảm các attributes đó không thể bị caller giả mạo.

## 13. Tách exporter credentials và destination

Nếu các tenant có backend/project riêng, mỗi pipeline nên dùng credential chỉ có quyền ghi vào đích của chính tenant đó.

Ví dụ cấu trúc khái niệm:

~~~yaml
exporters:
  otlp/tenant_a:
    endpoint: tenant-a-backend:4317
    headers:
      authorization: ${env:TENANT_A_OTLP_TOKEN}
  otlp/tenant_b:
    endpoint: tenant-b-backend:4317
    headers:
      authorization: ${env:TENANT_B_OTLP_TOKEN}
~~~

Ví dụ minh họa hai exporter riêng. Cú pháp environment substitution và headers phụ thuộc Collector version/distribution; hãy xác nhận schema. Credentials phải được cấp từ secret store, không commit vào file. Mỗi token chỉ nên có quyền ghi đúng project/tenant tương ứng.

Tách credential giúp giảm tác động nếu một pipeline bị cấu hình sai. Tuy nhiên, nếu cùng một exporter có quyền ghi mọi tenant và routing sai, dữ liệu vẫn có thể bị gửi nhầm. Least privilege cần áp dụng cả ở destination.

## 14. Giữ tenant metadata trong traces, metrics và logs

Nếu tenant context cần thiết cho điều tra, cần thống nhất cách biểu diễn qua các signal và kiểm soát cardinality.

- Traces: có thể ghi tenant identifier đã xác minh vào span attribute nếu cần phân tích request.
- Logs: có thể ghi tenant identifier đã xác minh vào structured field.
- Metrics: chỉ dùng tenant dimension khi số tenant được giới hạn và backend có capacity phù hợp; nếu số tenant lớn, ưu tiên aggregation hoặc tách project.
- Resource: chỉ dùng tenant ở Resource nếu một process/instance thực sự thuộc một tenant riêng; không dùng Resource tenant cho process phục vụ nhiều tenant.

Không dùng tenant ID chưa xác minh để gắn nhãn telemetry. Không đưa email hoặc tên cá nhân vào tenant attribute. Dùng opaque identifier và policy retention phù hợp.

## 15. Cardinality và chi phí multi-tenant metrics

Mỗi tenant dimension có thể tạo thêm chuỗi thời gian. Nếu có hàng chục nghìn tenant và nhiều metric, dimension tenant có thể làm cardinality tăng mạnh.

Ví dụ metric có dimensions `service.name`, `http.route`, `status_code` và `tenant.id`. Số series tiềm năng tăng theo tích số lượng giá trị của các dimension.

Các lựa chọn:

- Chỉ thêm tenant dimension vào metrics cho tập tenant nhỏ hoặc use case được xác định.
- Dùng metrics tổng hợp ở cấp service/team/environment khi cần overview.
- Tách tenant-specific detail sang traces/logs hoặc project riêng.
- Giới hạn cardinality ở SDK/backend nếu hỗ trợ.
- Theo dõi active series, ingestion cost và query latency.

Không hy sinh isolation để giảm cardinality; chọn kiến trúc lưu trữ và truy vấn phù hợp thay vì gộp dữ liệu tenant không được phép chia sẻ.

## 16. Tách retention và data residency

Môi trường và tenant có thể có yêu cầu lưu trữ khác nhau. Production traces có thể cần thời gian lưu dài hơn staging; một tenant có thể yêu cầu dữ liệu lưu tại vùng địa lý nhất định.

Thiết kế cần trả lời:

- Dữ liệu được export đến region nào?
- Tenant có thể chọn hoặc bị ràng buộc region ra sao?
- Retention áp dụng ở traces, metrics và logs có khác nhau không?
- Khi tenant bị xóa, dữ liệu telemetry được xóa theo policy nào?
- Backup, snapshot và archive có cùng yêu cầu residency không?
- Ai có quyền export dữ liệu ra khỏi workspace/project?

Collector có thể route đến backend/region khác nhau, nhưng không tự bảo đảm data residency nếu backend, backup hoặc vendor pipeline lưu dữ liệu ở nơi khác. Cần xác minh toàn bộ đường đi và hợp đồng lưu trữ.

## 17. Bảo vệ metadata khỏi bị sửa hoặc giả mạo

Các attributes từ ứng dụng có thể bị thay đổi bởi code, agent config hoặc caller input. Trước khi dùng metadata để quyết định quyền truy cập:

- Xác định field nào do platform quản lý.
- Xóa hoặc ghi đè field không đáng tin từ request.
- Chỉ cho phép workload identity được gắn environment/team/service.
- Ghi audit khi mapping identity hoặc routing policy thay đổi.
- Kiểm thử trường hợp client gửi tenant khác.
- Không cho dashboard query tự do vượt qua server-side authorization.

Resource attributes như `service.name` thường do deployment cấu hình, nhưng nếu sender có thể tự gửi OTLP tới gateway chung thì vẫn cần xác thực sender. Không mặc định Resource là nguồn identity đã được chứng thực.

## 18. Kiểm thử chống truy cập chéo tenant

Kiểm thử cần chứng minh tenant A không thể đọc hoặc gửi telemetry vào phạm vi tenant B.

Một bộ test nên bao gồm:

1. Tenant A gửi trace với identity hợp lệ; xác nhận chỉ xuất hiện trong project A.
2. Tenant A giả mạo `tenant.id=B`; xác nhận request bị từ chối hoặc metadata không đáng tin bị loại.
3. Tenant A thử dùng credential của tenant B; xác nhận authentication thất bại.
4. Người dùng team A truy vấn trace/log của team B; xác nhận backend từ chối.
5. Staging workload thử gửi đến production endpoint; xác nhận network/auth policy chặn.
6. Kiểm tra metrics, traces và logs đều áp dụng cùng isolation policy.
7. Kiểm tra dashboard filter bị sửa hoặc API query trực tiếp vẫn không vượt quyền.
8. Xác minh exporter credentials chỉ ghi đúng destination.
9. Kiểm tra audit logs ghi lại hành vi truy cập bị từ chối.
10. Thử retention/deletion và xác nhận dữ liệu tenant được xử lý đúng.

Dùng tenant ID và token giả trong test. Không dùng secret production hoặc dữ liệu cá nhân thật để kiểm tra rò rỉ.

## 19. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tenant A thấy trace của tenant B | Backend query không enforce tenant authorization | Bật server-side tenant isolation và test API trực tiếp |
| Tenant gửi dữ liệu vào project khác | Routing tin raw tenant attribute | Gắn identity sau authentication hoặc dùng endpoint riêng |
| Staging xuất hiện trong production | Client tự khai báo environment hoặc endpoint dùng chung thiếu policy | Tách endpoint/credential hoặc xác thực workload environment |
| Team filter có thể bị bỏ qua | Chỉ dùng dashboard variable | Enforce RBAC/ABAC ở backend |
| Resource service.name bị giả mạo | OTLP sender không được xác thực | Xác thực workload và chuẩn hóa Resource từ nguồn tin cậy |
| Metrics cardinality tăng mạnh | Tenant dimension có quá nhiều giá trị | Giảm dimension, aggregate hoặc tách project |
| Tenant identity sai trong logs | Ứng dụng lấy tenant từ header chưa xác minh | Dùng identity context sau authentication |
| Dữ liệu lưu sai region | Routing/backup/backend không tuân thủ residency | Kiểm tra toàn bộ pipeline và storage location |
| Credential một tenant ghi được mọi nơi | Token có quyền quá rộng | Least privilege và tách exporter credentials |
| Collector xóa tenant.id nhưng vẫn route sai | Routing policy dựa vào field khác chưa được xác thực | Review toàn bộ field tham gia quyết định routing |

## 20. Checklist thiết kế isolation

- [ ] Phân biệt rõ environment, team, tenant, service và instance.
- [ ] Xác định trust boundary và mức cô lập yêu cầu.
- [ ] Xác thực workload gửi OTLP bằng TLS/mTLS/token phù hợp.
- [ ] Không tin tenant/team/environment chỉ vì chúng xuất hiện trong Resource.
- [ ] Lấy tenant identity từ principal hoặc gateway đã xác thực.
- [ ] Xóa/ghi đè metadata do client không đáng tin cung cấp trước routing.
- [ ] Tách endpoint, Collector pipeline hoặc backend theo trust domain khi cần.
- [ ] Dùng least-privilege exporter credentials cho từng destination.
- [ ] Enforce RBAC/ABAC và tenant authorization ở backend.
- [ ] Không dựa vào dashboard filter làm security boundary.
- [ ] Giữ Resource service identity ổn định và nhất quán.
- [ ] Kiểm soát tenant dimension trong metrics để tránh cardinality bùng nổ.
- [ ] Thiết lập retention, deletion và data residency theo tenant/environment.
- [ ] Bảo vệ credentials, certificates và secret rotation.
- [ ] Kiểm thử spoofed tenant, cross-tenant query và environment boundary.
- [ ] Kiểm tra traces, metrics và logs đều tuân thủ cùng policy.
- [ ] Audit thay đổi routing, access policy và truy vấn dữ liệu.

Cô lập telemetry giữa môi trường, đội và tenant cần được thiết kế như một ranh giới bảo mật xuyên suốt từ JVM đến backend. Resource attributes giúp phân loại và truy vấn, nhưng identity phải được xác thực trước khi dùng để routing hoặc authorization. Kết hợp endpoint/pipeline phù hợp, credential least privilege, backend access control, retention/residency policy và kiểm thử truy cập chéo giúp hệ thống Java/Spring Boot chia sẻ hạ tầng quan sát mà vẫn giữ dữ liệu đúng phạm vi.

## Tài liệu tham khảo

- [OpenTelemetry Resource specification](https://opentelemetry.io/docs/specs/otel/resource/)
- [OpenTelemetry Collector authentication and extensions](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector processors](https://opentelemetry.io/docs/collector/components/processor/)
- [OpenTelemetry Java Agent configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
