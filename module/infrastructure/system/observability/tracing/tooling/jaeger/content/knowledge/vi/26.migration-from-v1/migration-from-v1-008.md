# Xác minh tương thích dữ liệu lưu trữ và API đọc mà công cụ đang dùng

Khi chuyển từ Jaeger v1 sang Jaeger v2, cần xác minh hai hợp đồng độc lập: dữ liệu trace đã lưu có thể được backend mới đọc đúng hay không, và các công cụ bên ngoài có tiếp tục đọc trace qua API mà chúng đang dùng hay không. Một deployment Jaeger v2 khởi động thành công chưa chứng minh hai hợp đồng này tương thích. Query service có thể chạy nhưng không đọc được schema/index cũ; hoặc dữ liệu được đọc đúng trong Jaeger UI nhưng dashboard, script và ứng dụng nội bộ vẫn lỗi vì endpoint, response schema hay semantics đã thay đổi.

Jaeger v2 chuyển sang kiến trúc dựa trên OpenTelemetry Collector và cách cấu hình component/pipeline khác v1. Vì vậy, migration cần kiểm tra riêng storage backend, cấu trúc dữ liệu, cấu hình truy vấn, API HTTP/gRPC và mọi consumer bên ngoài. Bài viết này xây dựng quy trình kiểm kê, kiểm thử tương thích, chuyển đổi từng bước và rollback có bằng chứng.

## 1. Hai loại tương thích phải được kiểm tra riêng

**Tương thích dữ liệu lưu trữ** trả lời liệu Jaeger v2 có thể đọc đúng trace đã ghi bởi Jaeger v1 từ backend hiện tại hoặc bản sao dữ liệu hay không. Việc này bao gồm backend type, schema, index mapping, template, key/column layout, timestamp, tag encoding và phiên bản storage client.

**Tương thích API đọc** trả lời liệu consumer có thể tiếp tục tìm kiếm và lấy trace bằng contract mà nó đang sử dụng hay không. Consumer có thể là Jaeger UI, Grafana, dashboard nội bộ, script vận hành, dịch vụ incident, báo cáo hoặc ứng dụng tùy chỉnh.

~~~text
                         Jaeger v1
                             |
                 +-----------+-----------+
                 |                       |
                 v                       v
          Stored trace data          Query API v1
                 |                       |
                 |                       +--> Grafana
                 |                       +--> scripts
                 |                       +--> internal tools
                 |                       +--> custom clients
                 |
                 v
          Migration validation
                 |
        +--------+--------+
        |                 |
        v                 v
   Jaeger v2 storage   Jaeger v2 Query/API
        |                 |
        v                 v
  Trace correctness   Consumer contract tests
        |                 |
        +--------+--------+
                 |
                 v
           Cutover decision
~~~

Hai loại tương thích có thể cho kết quả khác nhau:

- Storage tương thích, API không tương thích: trace cũ vẫn đọc được trong UI mới nhưng công cụ ngoài bị lỗi.
- API tương thích, storage không tương thích: endpoint trả response đúng cấu trúc nhưng trace cũ không tìm thấy hoặc dữ liệu thiếu.
- Cả hai tương thích: vẫn cần kiểm tra tính đúng đắn của dữ liệu, quyền truy cập, hiệu năng và hành vi lỗi.
- Cả hai không tương thích: cần kế hoạch chuyển đổi dữ liệu và cập nhật consumer trước cutover.

Không dùng một smoke test duy nhất để kết luận migration thành công.

## 2. Kiểm kê storage backend của Jaeger v1

Trước khi thay đổi hệ thống, ghi lại backend mà Jaeger v1 đang sử dụng và cách dữ liệu được tổ chức. Các triển khai có thể dùng Elasticsearch/OpenSearch, Cassandra, Kafka làm tầng truyền dữ liệu, Badger hoặc backend khác tùy phiên bản và cấu hình. Không suy ra backend từ tên chart hoặc tên Pod; đọc cấu hình triển khai đang chạy và xác nhận với hệ thống storage.

Thông tin cần kiểm kê:

| Hạng mục | Nội dung cần ghi |
|---|---|
| Backend type | Tên và phiên bản backend |
| Endpoint/cluster | Cluster, namespace, keyspace hoặc bucket tương ứng |
| Schema | Index template, mapping, table, keyspace và version |
| Retention | TTL, index lifecycle hoặc cleanup policy |
| Data volume | Số trace/span, dung lượng, tốc độ tăng |
| Authentication | User, role, TLS, secret reference |
| Topology | Replication, shard/partition, zone |
| Client compatibility | Storage plugin/driver version |
| Backup | Snapshot, export, restore procedure |
| Ownership | Team quản trị backend và người phê duyệt cutover |

Lưu lại cấu hình đã loại bỏ secret, cùng phiên bản Jaeger v1 và storage client. Không đưa password, token hoặc private key vào tài liệu migration.

## 3. Xác minh backend được Jaeger v2 hỗ trợ

Jaeger v2 dùng cấu hình component của OpenTelemetry Collector. Storage component, exporter, extension và schema được đóng gói có thể khác giữa distribution và image. Không giả định mọi backend có trong Jaeger v1 đều có cùng mức hỗ trợ trong Jaeger v2, cũng không giả định tên component hay cấu hình v1 có thể sao chép nguyên trạng.

Với backend đang dùng, xác minh:

1. Jaeger v2 release mục tiêu có component đọc/ghi backend đó không.
2. Component có nằm trong image chính thức hay cần custom distribution.
3. Backend version có nằm trong compatibility matrix được hỗ trợ không.
4. Cấu hình endpoint, TLS, authentication và connection pool có thay đổi không.
5. Schema/index version cũ có được đọc trực tiếp hay cần migration.
6. Cơ chế retention, archive và cleanup có còn tương đương không.
7. Query service v2 có hỗ trợ đọc dữ liệu được ghi bởi v1 trong backend đó không.

Nếu tài liệu release không xác nhận khả năng đọc schema cũ, coi đây là điều chưa được chứng minh. Thử nghiệm trên bản sao dữ liệu và yêu cầu chủ sở hữu storage xác nhận trước khi cutover.

## 4. Phân biệt dữ liệu vật lý và mô hình trace logic

Một trace có thể được lưu thành nhiều document, row hoặc record. Cấu trúc vật lý phụ thuộc backend và phiên bản storage plugin. Mô hình logic mà công cụ đọc thường gồm:

- Trace ID và Span ID.
- Parent Span ID và quan hệ giữa các span.
- Service name và operation name.
- Span kind, start time, duration và status.
- Resource attributes và span attributes.
- Events, links và process metadata.

Hai phiên bản có thể biểu diễn cùng thông tin logic nhưng khác cách index hoặc serialize dữ liệu vật lý. Ngược lại, backend có thể giữ nguyên document nhưng Query service thay đổi cách diễn giải một field.

Khi so sánh, cần kiểm tra cả hai lớp:

| Lớp | Câu hỏi |
|---|---|
| Vật lý | Index/table/record cũ có được đọc mà không lỗi không? |
| Logic | Trace ID, span, parent, timestamp, tag và status có giữ nguyên ý nghĩa không? |
| Truy vấn | Search theo service, operation, tag và time range có cho kết quả tương đương không? |
| Hiển thị | UI có dựng đúng timeline, duration, service và error không? |

Không chỉ kiểm tra số lượng document hoặc số index. Dữ liệu có thể tồn tại đầy đủ nhưng query mapping hoặc timestamp interpretation sai.

## 5. Kiểm tra schema, index template và mapping

Với Elasticsearch/OpenSearch, schema có thể bao gồm index template, mapping, alias, shard settings và index naming convention. Kiểm tra:

- Index cũ có được Query service v2 nhận diện không.
- Field trace ID, span ID, service name, operation, timestamp và tags có kiểu dữ liệu phù hợp không.
- Mapping có thay đổi từ text sang keyword hoặc ngược lại không.
- Field mới có default behavior hợp lý với document cũ không.
- Alias và index pattern có trỏ đúng dữ liệu không.
- Template mới có vô tình áp dụng lên index cũ hoặc ghi dữ liệu mới sai mapping không.
- Retention/ILM policy có tiếp tục áp dụng không.

Không chạy lệnh tạo lại template hoặc reindex trực tiếp trên production chỉ để thử. Tạo snapshot hoặc bản sao index, chạy thử bằng namespace/cluster test và so sánh kết quả. Reindex có thể tiêu thụ I/O, disk và CPU đáng kể; cần capacity plan riêng.

Với Cassandra hoặc backend dạng bảng, kiểm tra keyspace, table schema, partition key, clustering columns, TTL và consistency settings. Với backend file-based, kiểm tra data format, file lock, directory layout và yêu cầu tương thích phiên bản. Mỗi backend có phương pháp xác minh riêng.

## 6. Không dùng chung storage giữa hai phiên bản theo cách chưa được hỗ trợ

Không mặc định Jaeger v1 và v2 có thể cùng ghi vào một backend hoặc cùng mở một data directory. Hai phiên bản có thể:

- Ghi document hoặc field khác nhau.
- Cùng tạo index/template nhưng không tương thích.
- Diễn giải TTL/retention khác nhau.
- Dùng client version với hành vi migration schema khác nhau.
- Không phối hợp lock hoặc transaction khi dùng local file backend.

Chạy song song để so sánh read chỉ an toàn khi backend hỗ trợ nhiều reader và việc đọc không gây side effect. Nếu cần kiểm tra writer, dùng cluster hoặc bản sao riêng. Không cho hai phiên bản cùng ghi production backend trong thời gian thử nghiệm nếu tài liệu không xác nhận mô hình này được hỗ trợ.

## 7. Kiểm tra retention và dữ liệu lịch sử

Migration có thể giữ được trace mới nhưng làm mất khả năng truy vấn trace cũ nếu index pattern, TTL hoặc query time range thay đổi.

Chọn các trace đại diện:

- Trace mới trong vài phút gần nhất.
- Trace cũ nhưng vẫn nằm trong retention.
- Trace sát ranh giới retention.
- Trace có nhiều span, events và attributes.
- Trace có lỗi và trace thành công.
- Trace đi qua nhiều service.

Ghi trace ID và thời điểm trước khi chuyển đổi. Sau đó truy vấn cùng trace ID ở Jaeger v2. Không dùng search theo service/time range làm bằng chứng duy nhất vì kết quả phụ thuộc index và giới hạn truy vấn.

Kiểm tra retention theo backend thực tế. Nếu v1 dùng TTL ở storage nhưng v2 dùng policy khác, dữ liệu cũ có thể hết hạn sớm hơn hoặc tích lũy lâu hơn. Điều chỉnh retention có thể làm thay đổi dung lượng và chi phí; cần phê duyệt riêng.

## 8. Xác minh dữ liệu trace theo bộ mẫu

Tạo một tập trace kiểm thử có ID cố định và thuộc tính đã biết. Với mỗi trace, ghi:

| Trường | Giá trị cần đối chiếu |
|---|---|
| Trace ID | Giá trị đầy đủ, không bị đổi |
| Span count | Tổng số span mong đợi |
| Span IDs | Danh sách ID hoặc tập mẫu |
| Parent relationships | Parent/child đúng |
| Service names | Đúng resource/service |
| Operation names | Không bị mất hoặc đổi |
| Start time/duration | Cùng đơn vị và semantics |
| Status | Error/OK và description |
| Attributes | Key, type và value |
| Events/links | Số lượng và nội dung quan trọng |

Đối chiếu trace theo từng trường quan trọng thay vì so sánh JSON thô. Response có thể sắp xếp field hoặc span khác nhau mà vẫn tương đương về semantics. Tuy nhiên, trace ID, quan hệ cha-con, timestamps và status phải đúng theo yêu cầu nghiệp vụ.

Nếu sampling đang bật, chỉ dùng trace test đã được bảo đảm giữ lại hoặc ghi nhận chính xác sampling decision. Không kết luận dữ liệu bị mất khi trace vốn đã bị sampling loại bỏ trước khi vào storage.

## 9. API đọc mà công cụ bên ngoài thường sử dụng

Consumer có thể gọi nhiều loại API:

- HTTP Query API để tìm trace và lấy trace theo ID.
- Endpoint service/operation để điền dropdown hoặc bộ lọc.
- API dependencies để dựng service graph.
- gRPC hoặc protobuf service nếu tổ chức có client riêng.
- Metrics API hoặc SPM integration để truy vấn RED metrics.
- Endpoint nội bộ mà một dashboard hoặc UI tùy chỉnh đang gọi.

Không phải mọi endpoint được Jaeger UI sử dụng đều là API công khai có cam kết tương thích. Kiểm tra tài liệu chính thức của Jaeger v1/v2, schema phát hành và trạng thái API. Nếu consumer đang gọi endpoint nội bộ, ghi nhận rủi ro và xem xét chuyển sang giao diện được hỗ trợ.

Một số triển khai Jaeger v1 thường dùng các route dạng /api/traces, /api/services hoặc /api/operations. Đây chỉ là ví dụ về pattern truy vấn; không dùng làm contract mặc định cho mọi release hoặc mọi cấu hình v2. Route, parameter, response schema và authentication phải được kiểm tra trên chính phiên bản đang chạy.

## 10. Lập inventory consumer trước migration

Tìm các hệ thống đang đọc dữ liệu Jaeger:

| Consumer | Nội dung cần kiểm kê |
|---|---|
| Jaeger UI | Phiên bản UI, route, Query endpoint |
| Grafana datasource | URL, plugin/version, query mode, auth |
| Dashboard nội bộ | HTTP calls, JSON field và transform |
| Script vận hành | Endpoint, parameter, parsing, timeout |
| Incident portal | Deep link, trace ID, environment/tenant |
| Custom service | Client library, generated protobuf, retry |
| Data export/report | Search semantics, pagination, time range |

Với từng consumer, ghi owner, mức độ quan trọng, phiên bản client, API operation, authentication method, tần suất gọi và cách kiểm thử. Consumer không có owner hoặc không có test là rủi ro cutover cần xử lý trước.

## 11. So sánh API contract v1 và v2

Một API contract gồm nhiều phần, không chỉ URL:

- HTTP method hoặc RPC method.
- Path/service name.
- Query parameters và request body.
- Kiểu dữ liệu và định dạng timestamp.
- Response fields, nested objects và nullability.
- Mã lỗi và semantics của lỗi.
- Pagination, sorting, limit và default values.
- Authentication, authorization và tenant context.
- Timeout, rate limit và retry behavior.

Lập bảng cho từng operation:

| Operation | Consumer | v1 contract | v2 contract | Kết quả |
|---|---|---|---|---|
| Search traces | Dashboard | Request/response mẫu | Request/response mẫu | Compatible/Needs change |
| Get trace by ID | Incident tool | Trace model | Trace model | Compatible/Needs change |
| List services | UI/custom tool | Service list | Service list | Compatible/Needs change |
| List operations | Dashboard | Parameters/result | Parameters/result | Compatible/Needs change |
| Dependencies | Service map | Graph schema | Graph schema | Compatible/Needs change |

Không đánh dấu compatible chỉ vì cả hai endpoint đều trả HTTP 200. So sánh dữ liệu, lỗi, pagination và behavior khi không có kết quả.

## 12. Các thay đổi API dễ làm consumer hỏng

### Path và routing

Reverse proxy, base path hoặc Query service deployment có thể làm URL thay đổi. Client hard-code host/path cần được cập nhật hoặc cấu hình qua environment.

### Response schema

Field có thể được đổi tên, chuyển kiểu, lồng sâu hơn hoặc bỏ đi. Code parse JSON bằng dynamic lookup có thể không báo lỗi ngay mà trả dữ liệu rỗng.

### Timestamp và duration

Kiểm tra đơn vị timestamp, timezone, độ chính xác và duration. Client giả định milliseconds nhưng server trả microseconds/nanoseconds có thể hiển thị sai khoảng thời gian.

### Tags và attributes

Mô hình tag cũ có thể được ánh xạ sang span/resource attributes. Consumer cần biết field nào thuộc resource, span, event hoặc process. Không gom tất cả vào một map nếu semantics khác nhau.

### Pagination và limit

Default limit hoặc cách phân trang có thể khác. Dashboard có thể chỉ hiển thị một phần kết quả mà không báo lỗi. Kiểm tra cursor/offset và behavior khi đạt giới hạn.

### Error semantics

404, 400, 401, 403, 429, 500 và timeout cần được xử lý khác nhau. Client không nên coi mọi lỗi là “trace không tồn tại”.

## 13. Kiểm tra API bằng request mẫu

Tạo request mẫu từ chính consumer và lưu lại:

- URL hoặc RPC method.
- HTTP method.
- Query parameters/body đã loại dữ liệu nhạy cảm.
- Authentication scheme, không lưu credential.
- Status code.
- Response schema đã rút gọn.
- Thời gian phản hồi.

Ví dụ kiểm tra lấy trace theo ID qua một endpoint đã được xác minh trong deployment:

~~~bash
curl --fail-with-body \
  -H "Accept: application/json" \
  "https://jaeger-v2.example.internal/api/traces/TRACE_ID"
~~~

Đường dẫn trên minh họa cách gọi một HTTP Query endpoint; thay bằng route được tài liệu và cấu hình của Jaeger v2 release xác nhận. Nếu endpoint cần SSO hoặc token, dùng cơ chế xác thực của môi trường kiểm thử và không ghi secret vào shell history.

Chạy cùng request logic trên v1 và v2 với cùng trace ID, cùng time range và cùng quyền. Lưu kết quả để so sánh schema và semantics. Không so sánh hai request có filter khác nhau.

## 14. Contract test cho consumer

Mỗi consumer nên có kiểm thử hợp đồng ở mức operation mà nó sử dụng:

| Test case | Điều cần xác nhận |
|---|---|
| Trace tồn tại | Lấy đúng trace ID và span |
| Trace không tồn tại | Response rỗng/404 theo contract |
| Trace nhiều span | Parent, child, event và link còn đủ |
| Search theo service | Service name và time range đúng |
| Search theo tag/attribute | Semantics filter tương đương |
| Kết quả lớn | Limit và pagination đúng |
| Input sai | Validation error rõ ràng |
| Không xác thực | 401 hoặc redirect theo policy |
| Không đủ quyền | 403 hoặc behavior được thiết kế |
| Backend timeout | Client timeout/retry đúng |
| Rate limit | 429 và retry-after được xử lý nếu có |

Contract test cần chạy trên phiên bản server thực tế và phiên bản mục tiêu. Một mock server có thể kiểm tra client parsing nhưng không chứng minh Query service thật trả cùng semantics.

## 15. Kiểm tra Grafana và dashboard

Grafana có thể dùng Jaeger datasource hoặc dashboard tùy chỉnh gọi Query API. Trước migration:

- Ghi plugin/datasource version.
- Kiểm tra endpoint URL và authentication.
- Xác nhận query mode và trace ID linking.
- Kiểm tra service/operation dropdown.
- Kiểm tra time range và tag filters.
- Kiểm tra trace details, span tags và duration units.
- Kiểm tra link từ metric exemplar sang Jaeger.

Một dashboard có thể tải được nhưng panel trả No data vì datasource query type hoặc field mapping không tương thích. Phân biệt lỗi datasource, lỗi Query API và không có trace.

Kiểm tra deep link từ Grafana tới Jaeger UI. URL phải trỏ đúng môi trường và giữ trace ID nguyên vẹn; SSO phải quay lại đúng trace sau đăng nhập.

## 16. Kiểm tra script và ứng dụng nội bộ

Các script thường phụ thuộc vào chi tiết không được ghi thành contract:

- Parse một field JSON cụ thể.
- Dựa vào thứ tự phần tử.
- Giả định service name luôn có một định dạng.
- Mặc định response không bao giờ rỗng.
- Retry mọi lỗi giống nhau.
- Không xử lý pagination.
- Hard-code route hoặc port.

Trước cutover, kiểm tra source/config của từng consumer và chuyển endpoint, credentials, timeout, limit sang cấu hình tập trung. Dùng client adapter để cô lập Jaeger API khỏi logic nghiệp vụ.

Nếu ứng dụng dùng generated protobuf/gRPC client, tạo lại stub từ schema được phát hành cho phiên bản đích và kiểm tra package/service/method compatibility. Không dùng file protobuf nội bộ chưa được công bố như một hợp đồng ổn định.

## 17. Đọc dữ liệu song song để so sánh

Một cách giảm rủi ro là giữ Jaeger v1 phục vụ đọc trong khi Jaeger v2 được kiểm thử trên bản sao dữ liệu hoặc một luồng dữ liệu được tách biệt. Có thể so sánh:

- Cùng trace ID trên hai Query service.
- Cùng service/time range.
- Số span và quan hệ cha-con.
- Status, duration, tags/attributes và events.
- Kết quả search và pagination.
- Latency và response bytes.

Không nhất thiết mọi hệ thống có thể dual-read cùng storage. Nếu hai phiên bản không hỗ trợ concurrent readers hoặc có side effect, tạo snapshot/bản sao và thực hiện so sánh trên môi trường riêng.

Không dual-write vào cùng backend chỉ để giữ hai phiên bản đồng bộ nếu chưa xác nhận schema và writer compatibility. Dual-write có thể tạo duplicate, index conflict hoặc thay đổi dữ liệu mà rollback không thể đảo ngược đơn giản.

## 18. Chiến lược chuyển đổi storage

Chọn phương án dựa trên backend và khả năng tương thích đã được xác nhận:

### Reuse backend hiện tại

Chỉ dùng khi Jaeger v2 release mục tiêu hỗ trợ đọc/ghi schema đang tồn tại và nhà cung cấp/dự án xác nhận cách nâng cấp. Cần backup, kiểm thử trên bản sao và kế hoạch rollback.

### Snapshot và restore sang cluster thử nghiệm

Phù hợp khi cần giữ nguyên dữ liệu để thử Query v2 mà không ảnh hưởng production. Kiểm tra snapshot consistency, version compatibility, index templates và quyền.

### Reindex hoặc transform

Dùng khi schema mới không đọc trực tiếp dữ liệu cũ nhưng có quy trình chuyển đổi được hỗ trợ. Đo thời gian, I/O, disk headroom và tính nhất quán; chạy trên bản sao trước.

### Bắt đầu storage mới

Phù hợp khi dữ liệu lịch sử không cần chuyển hoặc có thể giữ v1 ở chế độ chỉ đọc trong thời gian giới hạn. Ghi rõ khoảng thời gian lịch sử có thể truy vấn ở mỗi hệ thống.

Không chọn phương án chỉ vì thao tác triển khai đơn giản. Phải xét retention, audit, chi phí, khả năng rollback và yêu cầu truy vấn lịch sử.

## 19. Cutover theo từng bước

Một trình tự chuyển đổi có kiểm soát:

1. Đóng băng thay đổi không liên quan trong cửa sổ migration.
2. Xác nhận backup/snapshot có thể restore.
3. Triển khai Jaeger v2 ở môi trường thử nghiệm với storage đã chuẩn bị.
4. Chạy storage compatibility tests bằng trace mẫu cũ.
5. Chạy API contract tests cho mọi consumer quan trọng.
6. Kiểm tra dashboard, deep link, auth và quyền.
7. Đo latency, error rate và resource usage.
8. Chọn thời điểm cutover và thông báo consumer owner.
9. Chuyển OTLP traffic theo kế hoạch đã phê duyệt.
10. Theo dõi ingestion, exporter queue, storage writes và Query.
11. Chạy smoke tests với trace mới và trace lịch sử.
12. Chỉ kết thúc migration khi các tiêu chí chấp nhận đều đạt.

Nếu có thể, chuyển theo canary hoặc từng nhóm consumer để giới hạn phạm vi lỗi. Không xóa Jaeger v1 hoặc dữ liệu cũ ngay sau khi v2 bắt đầu nhận traffic.

## 20. Tiêu chí chấp nhận migration

Định nghĩa tiêu chí trước khi bắt đầu:

| Hạng mục | Điều kiện đạt |
|---|---|
| Storage | Backend và schema được Jaeger v2 hỗ trợ |
| Historical traces | Tập trace mẫu cũ được đọc đúng |
| New traces | Trace mới được ingest, lưu và query |
| Trace semantics | ID, parent, duration, status, attributes/events đúng |
| Query API | Consumer contract tests đạt |
| Grafana/dashboards | Panel, filters và deep links hoạt động |
| Authentication | SSO, TLS, role và tenant đúng |
| Performance | Latency/error rate nằm trong mục tiêu |
| Retention | Chính sách dữ liệu lịch sử được giữ đúng |
| Recovery | Backup/rollback đã được thử |

Các mục phải có bằng chứng như test result, trace ID, response sample đã mask, dashboard snapshot hoặc log. Không đánh dấu đạt dựa trên việc Pod Ready hoặc UI mở được.

## 21. Rollback plan

Rollback cần được thiết kế trước cutover, không chờ tới khi sự cố xảy ra.

Xác định:

- Jaeger v1 có còn chạy và có thể nhận lại traffic không.
- Storage backend có bị thay đổi schema bởi v2 không.
- Có thể đưa v1 trở lại đọc/ghi sau khi v2 đã ghi dữ liệu mới không.
- Trace phát sinh trong thời gian v2 hoạt động sẽ được giữ ở đâu.
- Consumer endpoint/config có thể chuyển ngược nhanh không.
- Ai có quyền quyết định rollback và ai thực hiện.

Nếu v2 đã ghi dữ liệu theo schema mới vào backend dùng chung, việc quay lại v1 có thể không an toàn. Có thể cần khôi phục snapshot, dùng backend tách biệt hoặc giữ v2 để đọc phần dữ liệu mới. Không giả định rollback chỉ là đổi Service selector.

Trong migration storage, giữ snapshot gốc bất biến cho tới khi cửa sổ rollback kết thúc và chủ sở hữu dữ liệu xác nhận. Ghi rõ thời điểm backup, phiên bản backend và cách restore đã kiểm thử.

## 22. Troubleshooting lỗi tương thích storage

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Jaeger v2 không khởi động với storage config | Component không có trong image hoặc schema config sai | Kiểm tra component list, config validation và startup logs |
| Query trace cũ trả rỗng | Index pattern, schema hoặc retention không khớp | Kiểm tra index/table và truy vấn trực tiếp theo quy trình được hỗ trợ |
| Trace mới có nhưng trace lịch sử thiếu | Query chỉ đọc index mới hoặc mapping cũ không tương thích | So sánh index aliases, templates và backend version |
| Lỗi mapping/type conflict | Field schema giữa writer khác nhau | Kiểm tra template/mapping và dữ liệu mẫu |
| Trace có nhưng tags không tìm kiếm được | Field mapping hoặc attribute translation thay đổi | Kiểm tra mapping và query semantics |
| Timestamp lệch | Unit/timezone conversion khác | So sánh start time gốc và response |
| Storage read chậm | Index/shard/partition hoặc client settings khác | Đo backend latency và query plan |
| Dữ liệu tăng nhanh sau migration | Retention/TTL policy không còn tương đương | Kiểm tra cleanup và storage growth |

Không sửa index mapping trực tiếp trên production để thử. Tạo bản sao và dùng migration procedure được backend hỗ trợ.

## 23. Troubleshooting lỗi API đọc

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| 404 sau cutover | Route/base path thay đổi hoặc API không có | Kiểm tra contract và ingress routing |
| 200 nhưng consumer không hiển thị trace | Response field/type thay đổi | Lưu response mẫu và so sánh schema |
| Service dropdown trống | Endpoint/response mapping hoặc filter sai | Kiểm tra operation list và resource mapping |
| Grafana No data | Datasource version, query mode hoặc time range | Kiểm tra datasource test và request thực tế |
| Search thiếu kết quả | Pagination, limit hoặc filter semantics | So sánh cùng request parameters |
| 401/403 | SSO, token, role hoặc tenant context | Kiểm tra identity và authorization |
| Client timeout | Query latency, proxy timeout hoặc concurrency | Đối chiếu client, proxy và Query metrics |
| Script parse lỗi | JSON schema hoặc timestamp type thay đổi | Chạy contract test và cập nhật adapter |
| Dependency graph khác | API/schema hoặc dữ liệu dependency khác | So sánh cùng time window và dependency model |

Ghi lại Jaeger version, consumer version, request operation, status, response size và correlation ID. Không lưu token, cookie hoặc toàn bộ trace payload vào ticket.

## 24. Bảo mật trong quá trình kiểm tra tương thích

Trace có thể chứa URL, user identifier, exception, database attributes và thông tin nội bộ. Khi sao chép dữ liệu hoặc response để kiểm thử:

- Dùng dữ liệu tổng hợp hoặc snapshot đã được phê duyệt.
- Mask credential, personal data và attributes nhạy cảm.
- Hạn chế quyền đọc storage snapshot.
- Dùng TLS và authentication cho cả v1 lẫn v2.
- Không expose Query API internal ra Internet.
- Không ghi token vào shell history hoặc test artifact.
- Xóa bản sao test theo retention đã thống nhất.
- Ghi audit khi truy vấn dữ liệu production.

Tương thích kỹ thuật không thay thế yêu cầu bảo vệ dữ liệu. Một API trả đúng trace nhưng bỏ qua tenant authorization vẫn là migration thất bại.

## 25. Báo cáo migration

Báo cáo cần có:

- Phiên bản Jaeger v1 và v2.
- Storage backend, version và schema.
- Phương án reuse, snapshot/restore, reindex hoặc storage mới.
- Danh sách trace ID test và kết quả đối chiếu.
- Danh sách consumer/API operation.
- Contract test result theo consumer.
- Dashboard/deep link/authentication result.
- Query latency và error rate trước/sau.
- Retention và dữ liệu lịch sử được giữ.
- Backup/restore và rollback evidence.
- Known gaps, owner và kế hoạch xử lý.

Phân biệt **compatible**, **compatible with configuration change**, **requires migration** và **not supported**. Không gộp tất cả thành PASS nếu còn consumer chưa kiểm tra.

## 26. Checklist trước cutover

- Đã kiểm kê backend, schema, index/table và retention của v1.
- Jaeger v2 release mục tiêu có storage component phù hợp.
- Cách đọc dữ liệu cũ được tài liệu hoặc thử nghiệm xác nhận.
- Backup/snapshot đã được restore thử.
- Không có hai writer cùng truy cập storage khi chưa hỗ trợ.
- Bộ trace mẫu lịch sử đã được query và đối chiếu.
- Consumer và API operation đã được inventory.
- API contract được so sánh ở path, request, response và error semantics.
- Grafana, dashboard, scripts và incident links đã được thử.
- Authentication, authorization, tenant và TLS được kiểm tra.
- Performance và query limits đáp ứng mục tiêu.
- Rollback có thể thực hiện và dữ liệu gốc được giữ an toàn.
- Owner của từng consumer đã xác nhận kết quả.

## 27. Checklist sau cutover

- OTLP receiver nhận trace mới.
- Exporter ghi thành công vào backend.
- Trace mới truy vấn được theo trace ID.
- Trace lịch sử trong phạm vi cam kết vẫn truy vấn được.
- Span count, parent relationships và attributes được đối chiếu.
- Consumer contract tests đạt.
- Grafana và dashboard hiển thị đúng.
- Deep links mở đúng môi trường và tenant.
- Query latency/error rate không vượt mục tiêu.
- Retention và storage growth nằm trong dự kiến.
- Alert và runbook phản ánh topology mới.
- Jaeger v1 chỉ được tắt sau khi hết thời gian rollback và có xác nhận của owner.

## 28. Kết luận

Migration từ Jaeger v1 sang Jaeger v2 cần chứng minh cả dữ liệu lịch sử lẫn API đọc mà công cụ bên ngoài đang sử dụng đều tương thích. Storage compatibility phụ thuộc backend, schema, index/mapping, retention và khả năng của component trong Jaeger v2 release. API compatibility phụ thuộc path, request/response schema, timestamp, filter, pagination, error semantics, authentication và consumer cụ thể.

Hãy kiểm kê backend và consumer trước, thử trên snapshot hoặc môi trường tách biệt, đối chiếu trace theo ID và semantics, rồi chạy contract tests cho Grafana, dashboard, script và ứng dụng nội bộ. Chỉ cutover khi có bằng chứng về dữ liệu cũ, trace mới, API, hiệu năng và rollback. Không coi việc Jaeger v2 khởi động thành công hoặc UI mở được là bằng chứng đầy đủ cho một migration an toàn.
