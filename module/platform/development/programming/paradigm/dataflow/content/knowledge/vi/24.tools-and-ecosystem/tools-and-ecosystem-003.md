# Apache NiFi và mô hình điều phối dòng dữ liệu

## 1. Apache NiFi giải quyết bài toán gì?

Trong một hệ thống dữ liệu, thông tin thường đi qua nhiều nguồn và đích: thư mục file, API, message broker, database, object storage và các dịch vụ nội bộ. Mỗi luồng có thể cần đọc dữ liệu, kiểm tra định dạng, bổ sung metadata, lọc, định tuyến, chuyển đổi, retry và ghi kết quả. Nếu các bước này nằm rải rác trong script hoặc service riêng lẻ, việc theo dõi đường đi của dữ liệu và xử lý sự cố sẽ khó khăn.

**Apache NiFi** là nền tảng tự động hóa và điều phối luồng dữ liệu theo mô hình đồ thị. Người vận hành thiết kế flow bằng cách nối các Processor qua Connection. Mỗi Processor thực hiện một nhiệm vụ; Connection lưu FlowFile chờ xử lý; Process Group đóng gói một phần flow; Controller Service cung cấp tài nguyên dùng chung như kết nối database hoặc cấu hình truy cập.

NiFi tập trung vào việc đưa dữ liệu từ nơi này đến nơi khác, biến đổi và định tuyến dữ liệu, điều tiết tải, theo dõi lineage và vận hành flow. Nó cung cấp giao diện thiết kế trực quan, cơ chế hàng đợi và provenance để người vận hành có thể quan sát dữ liệu đang đi đâu, bị chặn ở đâu và đã trải qua những bước nào.

Bài này thuộc chương **Công cụ và hệ sinh thái** của module **DATAFLOW_PROGRAMMING**. Ta sẽ tìm hiểu mô hình FlowFile–Processor–Connection, cách NiFi lập lịch và điều tiết dữ liệu, semantics của ProcessSession, xử lý lỗi, chạy cluster và xây một flow nhập file có kiểm soát.

Sau bài học, bạn có thể:

1. Giải thích mô hình flow-based programming mà NiFi sử dụng.
2. Phân biệt FlowFile, Processor, Relationship, Connection và Process Group.
3. Mô tả vai trò của FlowFile Repository, Content Repository và Provenance Repository.
4. Thiết kế đường đi dữ liệu bằng Processor và Connection.
5. Cấu hình backpressure, queue prioritizer và scheduling.
6. Hiểu commit/rollback của ProcessSession và giới hạn với side effect bên ngoài.
7. Thiết kế retry, dead-letter và idempotency.
8. Dùng provenance để truy vết lineage và điều tra lỗi.
9. Nhận biết các vấn đề khi chạy NiFi cluster và Site-to-Site.
10. Thiết kế flow an toàn, dễ quan sát và có thể vận hành.

## 2. Mô hình flow-based programming

NiFi biểu diễn xử lý dữ liệu bằng một đồ thị có hướng. Node là thành phần xử lý hoặc cổng giao tiếp; edge là đường truyền dữ liệu và thường đi kèm một queue.

```mermaid
flowchart LR
    S["Source"] --> Q1["Connection / Queue"]
    Q1 --> P1["Processor: Validate"]
    P1 --> Q2["Connection / Queue"]
    Q2 --> P2["Processor: Transform"]
    P2 --> Q3["Connection / Queue"]
    Q3 --> D["Destination"]
    P1 --> E["Failure route"]
```

Dữ liệu đi qua flow dưới dạng FlowFile. Processor nhận FlowFile, thực hiện thao tác và chuyển nó sang một hoặc nhiều Relationship. Connection nối Relationship đầu ra với Processor hoặc cổng nhận tiếp theo.

Mô hình này giúp tách biệt:
- **Logic xử lý:** Processor làm gì với dữ liệu.
- **Luồng điều khiển dữ liệu:** Connection đưa FlowFile đến đâu.
- **Buffering:** queue giữ dữ liệu khi tốc độ producer và consumer khác nhau.
- **Vận hành:** scheduler quyết định khi nào và bao nhiêu task được chạy.
- **Quan sát:** provenance và metrics cho biết dữ liệu đã đi qua những bước nào.

NiFi không yêu cầu người thiết kế viết một chương trình điều khiển tổng thể để gọi từng bước theo thứ tự. Thay vào đó, ta khai báo topology và cấu hình quan hệ giữa các bước; runtime điều phối việc thực thi.

## 3. Các thành phần cốt lõi

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| FlowFile | Đơn vị dữ liệu đi qua flow | Một file CSV hoặc một event JSON |
| Processor | Thực hiện một bước xử lý | GetFile, UpdateAttribute, RouteOnAttribute |
| Relationship | Nhánh kết quả của Processor | success, failure, unmatched |
| Connection | Nối các thành phần và giữ queue | Queue giữa Validate và Transform |
| Process Group | Đóng gói một flow con | Nhóm ingest hoặc archive |
| Input/Output Port | Điểm vào/ra của Process Group | Cổng nhận dữ liệu từ flow khác |
| Funnel | Gom nhiều đường dữ liệu | Hợp nhất nhiều nhánh |
| Controller Service | Cấu hình/tài nguyên dùng chung | DB connection pool, Record Reader |
| Parameter Context | Tham số cấu hình cho Process Group | URL, directory, environment value |
| Reporting Task | Gửi metrics hoặc sự kiện vận hành | Báo cáo trạng thái đến hệ thống giám sát |

Các tên Processor và thuộc tính cụ thể có thể thay đổi theo phiên bản, NAR được cài đặt và cấu hình triển khai. Khi triển khai thật, cần kiểm tra tài liệu của đúng phiên bản NiFi đang chạy.

## 4. FlowFile: metadata và content

FlowFile là đơn vị dữ liệu cơ bản mà Processor nhận và chuyển tiếp. Nó gồm hai phần khái niệm:

- **Attributes:** metadata dạng key/value, ví dụ filename, mime.type, source.system, ingest.timestamp, correlation.id.
- **Content:** phần payload thực tế, ví dụ bytes của file CSV, JSON hoặc nội dung nhị phân.

Ví dụ một FlowFile:

```text
Attributes:
  filename = orders-2026-12-06.csv
  source.system = order-export
  mime.type = text/csv
  ingest.batch = batch-42

Content:
  order_id,account_id,amount
  1001,ACC-10,125.50
  1002,ACC-20,80.00
```

Attributes phù hợp để định tuyến, lọc và truyền metadata giữa các Processor. Content chứa dữ liệu nghiệp vụ. Một số Processor chỉ sửa attributes; một số đọc/ghi content; một số chỉ chuyển FlowFile sang nhánh khác.

### 4.1. Không nhầm attributes với content

RouteOnAttribute thường quyết định nhánh dựa trên attributes và NiFi Expression Language. Nó không tự phân tích mọi field bên trong JSON/CSV content.

Nếu cần kiểm tra hoặc biến đổi dữ liệu có cấu trúc, hãy dùng Processor hỗ trợ Record Reader/Writer hoặc Processor chuyên biệt cho định dạng đó. Không nên biến một file JSON lớn thành chuỗi rồi dùng expression trên filename để suy ra nội dung bên trong.

### 4.2. FlowFile và tính bất biến

Processor thao tác qua ProcessSession và nhận một FlowFile reference mới khi thay đổi attributes hoặc content. Cách làm này giúp framework quản lý phiên bản metadata/content và commit các thay đổi theo session. Không nên lưu FlowFile reference trong biến static hoặc sử dụng ngoài ProcessSession mà framework cung cấp.

## 5. Processor và Relationship

Processor là node thực hiện công việc. Mỗi Processor thường có:
- Properties để cấu hình hành vi.
- Relationships để mô tả các nhánh kết quả.
- Scheduling configuration để quyết định cách chạy.
- Input requirements và output behavior.
- Controller Service dependency nếu cần tài nguyên dùng chung.

Ví dụ:
- GetFile đọc file từ thư mục.
- UpdateAttribute thêm hoặc cập nhật attributes.
- RouteOnAttribute định tuyến theo điều kiện metadata.
- ConvertRecord chuyển đổi record bằng Record Reader/Writer.
- PutFile ghi file ra thư mục.
- PublishKafka hoặc PutDatabaseRecord đưa dữ liệu đến hệ thống đích nếu NAR tương ứng có sẵn.

### 5.1. Relationship là hợp đồng định tuyến

Một Processor có thể có các Relationship như success và failure. Processor định tuyến FlowFile sang Relationship tương ứng; Connection nối Relationship đó với bước tiếp theo.

Mỗi Relationship cần được xử lý rõ ràng. Relationship chưa kết nối hoặc chưa được auto-terminate có thể khiến Processor không hợp lệ hoặc dữ liệu không đi theo đường mong muốn, tùy cấu hình Processor.

### 5.2. Tách nhánh thành công và lỗi

Một flow dễ vận hành thường có đường thành công, đường retry có giới hạn và đường dead-letter/reject. Không nên nối mọi lỗi trở lại đầu flow vô hạn, vì điều đó có thể tạo vòng lặp nóng và làm queue tăng liên tục.

## 6. Connection và queue

Connection vừa là edge trong graph vừa là queue giữ FlowFile giữa hai thành phần. Queue tạo ra sự tách biệt về thời điểm thực thi: Processor upstream có thể đưa dữ liệu vào queue, còn Processor downstream lấy dữ liệu khi scheduler cho phép.

Connection thường có:
- Queue size theo số FlowFile.
- Queue size theo tổng dung lượng dữ liệu.
- Backpressure object threshold.
- Backpressure data size threshold.
- FlowFile expiration.
- Prioritizers để sắp xếp thứ tự lấy dữ liệu.
- Cấu hình load balancing khi chạy cluster, tùy phiên bản.

### 6.1. Queue không phải nơi lưu trữ nghiệp vụ lâu dài

Queue của NiFi là buffer trong flow và được quản lý bởi repository. Nó giúp hấp thụ chênh lệch tốc độ giữa các Processor, nhưng không nên được dùng thay cho data lake, message broker hoặc kho lưu trữ lâu dài.

Nếu cần giữ dữ liệu dài hạn, archive hoặc durable retention, hãy định tuyến sang hệ thống lưu trữ phù hợp và xác định policy xóa/retention rõ ràng.

### 6.2. Queue prioritizer

Khi không cấu hình prioritizer, queue thường được xử lý theo thứ tự mặc định. Có thể chọn ưu tiên FlowFile cũ nhất, mới nhất hoặc theo attribute tùy khả năng phiên bản. Thay đổi prioritizer có thể ảnh hưởng fairness: ưu tiên liên tục dữ liệu mới có thể khiến dữ liệu cũ chờ quá lâu.

Chỉ thay đổi thứ tự queue khi nghiệp vụ cho phép và có cách theo dõi tuổi dữ liệu.

## 7. Process Group, Port và Controller Service

Process Group giúp đóng gói một phần flow thành một đơn vị có ranh giới rõ. Ví dụ:
- `ingest-orders`: nhận và kiểm tra đơn hàng.
- `normalize-orders`: chuẩn hóa record.
- `publish-orders`: ghi vào broker hoặc database.
- `archive-errors`: lưu record lỗi và metadata điều tra.

Process Group có thể chứa Processor, Connection, Funnel, Port và Process Group con. Input/Output Port cho phép kết nối flow bên trong với flow bên ngoài hoặc Process Group khác.

### 7.1. Controller Service

Controller Service cung cấp tài nguyên hoặc cấu hình dùng chung cho nhiều Processor. Ví dụ:
- Database connection pool.
- Record Reader/Writer.
- SSL Context Service.
- Distributed cache client.
- Schema access service.

Service phải được cấu hình và enable trước khi Processor phụ thuộc vào nó chạy. Scope và lifecycle phụ thuộc loại service và cấu trúc NiFi.

### 7.2. Parameter Context

Parameter Context tách giá trị môi trường khỏi cấu hình flow. Có thể dùng parameter cho:
- Input/output directory.
- Database URL.
- Topic name.
- Endpoint.
- Batch size hoặc threshold.
- Secret parameter được bảo vệ.

Dùng parameter giúp chuyển flow giữa dev, staging và production mà không sửa logic từng Processor. Không hard-code credential trong flow definition hoặc đặt secret vào attribute có thể xuất hiện trong provenance.

## 8. Repositories và Data Provenance

NiFi lưu trữ trạng thái và dữ liệu qua các repository với vai trò khác nhau. Tên, cách triển khai và cấu hình chi tiết phụ thuộc phiên bản, nhưng có thể hiểu ba nhóm chính:

| Repository | Vai trò khái niệm |
|---|---|
| FlowFile Repository | Theo dõi metadata và trạng thái FlowFile/queue |
| Content Repository | Lưu bytes content của FlowFile |
| Provenance Repository | Lưu sự kiện về nguồn gốc và lịch sử xử lý |

Tách metadata, content và provenance giúp runtime quản lý queue, payload và lineage theo những mục đích khác nhau.

### 8.1. Data Provenance

Provenance ghi nhận các sự kiện như tạo FlowFile, nhận dữ liệu, sửa attributes/content, định tuyến, clone, merge, gửi hoặc xóa. Tùy event và cấu hình, người vận hành có thể lần theo:
- FlowFile đến từ nguồn nào.
- Processor nào đã xử lý.
- Thời điểm event xảy ra.
- FlowFile được chuyển đến đâu.
- Có fork/clone hoặc merge hay không.
- Nội dung/attributes đã thay đổi ở bước nào, nếu event và quyền truy cập cho phép.

### 8.2. Provenance hỗ trợ điều tra

Khi một record sai hoặc thất lạc, provenance giúp xác định đường đi và điểm phát sinh vấn đề. Tuy nhiên, provenance không thay thế log nghiệp vụ, audit database hoặc trace phân tán của mọi hệ thống ngoài NiFi.

Retention và indexing provenance cần được cấu hình phù hợp dung lượng. Nội dung FlowFile có thể chứa dữ liệu nhạy cảm; chỉ cấp quyền xem/download provenance content cho người thật sự cần.

## 9. ProcessSession và transaction boundary

Processor làm việc với FlowFile thông qua ProcessSession. Session cung cấp các thao tác như:
- get hoặc lấy FlowFile từ input queue.
- read content.
- write content.
- putAttribute/removeAttribute.
- create, clone hoặc merge FlowFile.
- transfer sang Relationship.
- remove FlowFile.
- penalize FlowFile khi cần trì hoãn retry.

Khi một lần gọi Processor hoàn tất thành công, framework quản lý commit session và các thay đổi FlowFile/queue tương ứng. Nếu Processor thất bại theo cách khiến session rollback, thay đổi trong session không được commit và FlowFile có thể được đưa lại vào trạng thái trước đó theo cơ chế framework.

### 9.1. Session không phải transaction phân tán

Nếu Processor gọi HTTP service, ghi database hoặc gửi message ra hệ thống bên ngoài, side effect đó không tự động rollback chỉ vì ProcessSession rollback.

Ví dụ:
1. Processor gửi thanh toán đến service bên ngoài.
2. Service đã xử lý thành công.
3. Processor gặp lỗi trước khi session commit.
4. FlowFile được xử lý lại.
5. Lệnh thanh toán có thể bị gửi lần nữa.

Vì vậy, cần idempotency key, transaction support ở hệ thống đích, upsert hoặc cơ chế reconciliation. Không suy ra exactly-once end-to-end chỉ từ việc NiFi quản lý ProcessSession.

### 9.2. Commit boundary cần được thiết kế

Xác định lúc nào FlowFile được coi là đã xử lý xong, lúc nào source có thể được xác nhận và cách phục hồi nếu sink đã nhận dữ liệu nhưng NiFi chưa commit session. Đây là quyết định về semantics của toàn pipeline, không chỉ là cấu hình Processor.

## 10. Backpressure và điều tiết dữ liệu

Backpressure là khả năng làm chậm upstream khi downstream không còn capacity. Trong NiFi, Connection có ngưỡng backpressure theo số FlowFile và/hoặc dung lượng dữ liệu.

Ví dụ:
- Object threshold: tối đa 10.000 FlowFile.
- Data size threshold: tối đa 2 GB.

Đây chỉ là giá trị minh họa. Ngưỡng thực tế phải dựa trên heap, Content Repository capacity, kích thước payload, tốc độ downstream và SLA.

Khi queue chạm ngưỡng, NiFi điều tiết việc đưa thêm dữ liệu vào Connection; Processor upstream có thể bị ngăn chuyển thêm FlowFile vào queue đó cho đến khi queue giảm. Hành vi scheduling cụ thể còn phụ thuộc topology, Relationship và phiên bản.

### 10.1. Đặt threshold theo dung lượng, không chỉ số lượng

10.000 FlowFile nhỏ có thể chiếm ít dung lượng; 100 FlowFile lớn có thể chiếm nhiều disk. Nên cấu hình cả object threshold và data size threshold khi workload có kích thước record biến động.

### 10.2. Backpressure chỉ hiệu quả nếu toàn tuyến có capacity policy

Nếu source không thể pause, dữ liệu có thể vẫn tích tụ ở nơi khác như broker, filesystem hoặc API upstream. Cần xác định:
- Source có thể giảm tốc hoặc pause không?
- Queue NiFi tối đa bao nhiêu?
- Khi queue đầy, source sẽ retry, reject hay lưu lại?
- Downstream có rate limit không?
- Có durable buffer bên ngoài không?
- Alert nào được phát khi queue age tăng?

### 10.3. Queue age thường hữu ích hơn queue count đơn lẻ

Queue có 500 FlowFile chưa chắc có vấn đề nếu throughput cao. Nhưng nếu FlowFile cũ nhất đã nằm chờ 30 phút, SLA có thể đã bị vi phạm. Theo dõi oldest FlowFile age, queue bytes, queued count và processing latency cùng nhau.

## 11. Scheduling và parallelism

NiFi scheduler quyết định khi nào Processor được gọi và có bao nhiêu task có thể chạy đồng thời.

Một số cấu hình thường gặp:
- Scheduling strategy, ví dụ Timer-driven hoặc CRON-driven.
- Run Schedule.
- Concurrent Tasks.
- Run Duration hoặc giới hạn thời gian chạy trong một lần kích hoạt, tùy phiên bản.
- Yield Duration.
- Execution node, ví dụ chạy trên mọi node hoặc primary node nếu Processor hỗ trợ lựa chọn đó.

### 11.1. Concurrent Tasks

Tăng concurrent tasks có thể tăng throughput khi Processor độc lập và downstream đủ capacity. Nhưng cũng có thể:
- Tăng số request đồng thời đến API.
- Tăng contention database.
- Tăng memory và connection usage.
- Tạo queue lớn hơn ở downstream.
- Làm thứ tự dữ liệu khó dự đoán.

Không đặt concurrency chỉ theo số CPU. Cần tính giới hạn của source, sink, connection pool, rate limit và kích thước FlowFile.

### 11.2. Timer-driven và CRON-driven

Timer-driven phù hợp với Processor được kích hoạt theo khoảng thời gian. CRON-driven phù hợp với lịch chạy xác định. Các chiến lược và lựa chọn có thể khác nhau theo phiên bản và Processor.

Nếu cần xử lý liên tục, hãy cân nhắc latency mục tiêu, run schedule và queue. Nếu cần chạy theo lịch, xác định rõ múi giờ và hành vi khi node dừng đúng thời điểm lịch.

### 11.3. Yield

Yield giúp Processor tạm ngừng được schedule khi không có việc hữu ích hoặc khi cần tránh lặp lỗi quá nhanh. Yield không thay thế retry policy và không nên dùng để che một dependency đang lỗi kéo dài mà không có alert.

## 12. Retry, penalization và dead-letter

Một flow production cần định nghĩa rõ cách xử lý FlowFile không thể xử lý ngay.

Mẫu tổng quát:

```mermaid
flowchart TD
    A["Process FlowFile"] --> B{"Outcome"}
    B -->|Success| C["Success sink"]
    B -->|Transient failure| D["Retry counter + delay"]
    D --> E{"Retry budget left?"}
    E -->|Yes| A
    E -->|No| F["Dead-letter / reject"]
    B -->|Invalid data| F
```

### 12.1. Retry có giới hạn

Có thể tăng attribute như `retry.count`, dùng queue riêng cho retry và đặt delay/penalty để tránh retry liên tục. Khi retry vượt ngưỡng, chuyển FlowFile sang dead-letter để người vận hành kiểm tra.

Cần phân loại:
- Lỗi tạm thời: timeout, rate limit, service unavailable.
- Lỗi dữ liệu: thiếu field, sai schema, parse failure.
- Lỗi cấu hình: credential, endpoint hoặc permission.
- Lỗi lập trình: invariant bị vi phạm.

Không retry vô hạn lỗi dữ liệu hoặc lỗi cấu hình.

### 12.2. Dead-letter cần đủ ngữ cảnh

Nên giữ:
- FlowFile gốc hoặc bản sao phù hợp policy.
- Error code và error message đã làm sạch secret.
- Processor/stage phát sinh lỗi.
- Timestamp.
- Retry count.
- Correlation ID và source identity.

Dead-letter là một phần của vận hành. Cần có retention, alert và quy trình replay sau khi lỗi được sửa.

### 12.3. Replay cần idempotency

Khi đưa FlowFile từ dead-letter quay lại flow chính, cần biết sink đã ghi dữ liệu trước đó chưa. Dùng business key hoặc idempotency key để tránh duplicate.

## 13. Cluster và phân phối dữ liệu

NiFi có thể chạy standalone hoặc cluster. Trong cluster, các node phối hợp để thực thi flow; cấu hình flow được quản lý đồng bộ qua cơ chế cluster của NiFi, còn FlowFile và task thực tế được xử lý trên các node theo topology và scheduling configuration.

Một số khái niệm:
- **Cluster Coordinator:** điều phối trạng thái thành viên cluster.
- **Primary Node:** node được chọn cho các tác vụ yêu cầu primary execution.
- **Node:** thành viên thực thi Processor và xử lý FlowFile.
- **Site-to-Site:** giao thức trao đổi FlowFile giữa các NiFi instance/Process Group.
- **Connection load balancing:** phân phối FlowFile qua các node theo chiến lược được hỗ trợ.

### 13.1. Primary Node không có nghĩa mọi công việc chỉ chạy ở một node

Một số Processor cần chạy trên primary node, ví dụ khi chỉ nên có một instance polling một nguồn không hỗ trợ consumer coordination. Nhiều Processor khác có thể chạy trên tất cả node. Phải chọn execution node theo semantics của source/sink để tránh đọc trùng hoặc tạo quá nhiều consumer.

### 13.2. Load balancing và partition key

Nếu cần dữ liệu cùng key đến cùng một node, chiến lược partition by attribute có thể hữu ích khi được hỗ trợ và cấu hình đúng. Round-robin phân phối tải nhưng không đảm bảo key affinity. Single-node tập trung dữ liệu vào một node và có thể trở thành bottleneck.

### 13.3. Local filesystem trong cluster

Đường dẫn local trên một node không tự động là cùng một thư mục trên node khác. Flow dùng GetFile/PutFile phải xác định file nằm local, shared filesystem hay được cung cấp qua một cơ chế phân phối. Nếu mọi node cùng poll một thư mục dùng chung, cần tránh xử lý trùng bằng cơ chế phối hợp phù hợp.

## 14. Site-to-Site và kết nối hệ thống NiFi

Site-to-Site cho phép trao đổi FlowFile giữa các NiFi instance hoặc Process Group. Nó hữu ích khi:
- Tách flow ingest và flow processing.
- Chuyển dữ liệu giữa hai vùng mạng.
- Phân chia ownership giữa các đội.
- Kết nối edge NiFi với data center.
- Tạo ranh giới bảo mật và vận hành.

Remote Process Group đại diện cho endpoint từ xa trong flow. Cần cấu hình endpoint, transport, authentication, authorization và network route phù hợp.

Site-to-Site là cơ chế truyền FlowFile giữa NiFi endpoints; nó không tự thay thế message broker cho mọi workload. Chọn theo yêu cầu retention, replay, fan-out, consumer independence và khả năng vận hành.

## 15. Bảo mật flow và dữ liệu

Flow thường xử lý dữ liệu nhạy cảm và credential, nên bảo mật phải được thiết kế cùng topology.

Các điểm cần chú ý:
- Bật TLS cho giao tiếp phù hợp giữa browser, node, client và remote endpoint.
- Quản lý identity, user/group và policy theo quyền tối thiểu.
- Giới hạn ai được xem, sửa, start/stop Processor hoặc truy cập provenance.
- Đặt credential trong Sensitive Parameter hoặc secret provider phù hợp, không hard-code vào property thường.
- Không ghi token/password vào FlowFile attributes, log hoặc error message.
- Kiểm soát provenance content và retention vì nó có thể chứa payload nhạy cảm.
- Kiểm tra certificate rotation và trust configuration.
- Tách quyền quản trị flow với quyền xem nội dung dữ liệu.

### 15.1. Parameter Context không tự bảo vệ mọi dữ liệu

Parameter thường giúp tách cấu hình khỏi flow. Chỉ những parameter được khai báo sensitive mới được bảo vệ theo cơ chế tương ứng. Không coi mọi parameter hoặc attribute là secret store.

### 15.2. Quyền truy cập provenance

Provenance có thể giúp điều tra nhưng cũng có thể tiết lộ nội dung dữ liệu. Cấp quyền theo vai trò, giới hạn retention và tuân thủ policy dữ liệu của tổ chức.

## 16. Ví dụ thực hành: nhận file CSV và định tuyến

Ta xây một flow đơn giản trên một NiFi instance:

```mermaid
flowchart LR
    A["GetFile<br/>/data/inbox"] --> B["UpdateAttribute<br/>source.system"]
    B --> C{"RouteOnAttribute<br/>filename endsWith .csv"}
    C -->|csv| D["PutFile<br/>/data/accepted"]
    C -->|unmatched| E["PutFile<br/>/data/rejected"]
    D --> F["Success"]
    D -->|failure| G["Error queue"]
    E --> H["Review queue"]
```

### 16.1. Cấu hình source

Dùng GetFile để đọc file từ `/data/inbox`. Đảm bảo user chạy NiFi có quyền đọc thư mục. Nếu cần giữ bản gốc, cấu hình hành vi source file phù hợp với policy archive.

Flow ví dụ chạy trên một instance. Nếu triển khai cluster, phải quyết định rõ node nào đọc thư mục hoặc dùng một nguồn phân phối an toàn; không giả định local directory tự được chia sẻ giữa các node.

### 16.2. Bổ sung metadata

Nối Relationship success của GetFile đến UpdateAttribute. Có thể thêm:
- `source.system = legacy-export`
- `ingest.kind = file`
- `data.classification = internal`

Chỉ đặt metadata có nguồn gốc rõ. Không đặt secret hoặc thông tin xác thực vào attributes.

### 16.3. Định tuyến theo filename

Trong RouteOnAttribute, thêm dynamic property:
- Property name: `csv`
- Value: biểu thức NiFi Expression Language kiểm tra `filename` có kết thúc bằng `.csv` hay không.

Nối Relationship `csv` đến thư mục accepted. Nối Relationship `unmatched` đến thư mục rejected. Điều kiện này chỉ kiểm tra tên file; nó chưa xác nhận nội dung file là CSV hợp lệ.

### 16.4. Ghi file

Cấu hình hai PutFile:
- Accepted directory: `/data/accepted`
- Rejected directory: `/data/rejected`

Nối Relationship success và failure theo policy. Có thể thêm queue riêng cho lỗi ghi để retry có giới hạn hoặc dead-letter.

### 16.5. Kiểm tra flow

1. Đưa một file `.csv` hợp lệ vào inbox.
2. Xác nhận FlowFile đi qua `csv` và xuất hiện ở accepted.
3. Đưa một file `.txt` vào inbox.
4. Xác nhận FlowFile đi qua unmatched và xuất hiện ở rejected.
5. Kiểm tra queue count, queue bytes và provenance.
6. Thử dừng Processor đích để quan sát queue tăng.
7. Khôi phục Processor và xác nhận queue được tiêu thụ.
8. Kiểm tra file trùng tên và cấu hình conflict resolution của PutFile.

Để kiểm tra cấu trúc CSV thật, mở rộng flow bằng Record Reader và Processor kiểm tra schema/record. Định tuyến theo extension chỉ là bước phân loại ban đầu.

## 17. Record-oriented processing và schema

Khi xử lý JSON, CSV, Avro hoặc record có schema, nên dùng Record API của NiFi nếu Processor hỗ trợ.

Một flow record-oriented có thể:
1. Đọc content qua Record Reader.
2. Validate field và schema.
3. Chuyển đổi hoặc bổ sung field.
4. Lọc/định tuyến theo record hoặc theo FlowFile tùy Processor.
5. Ghi output qua Record Writer.

Controller Service thường được dùng để cấu hình Record Reader/Writer và schema access. Cần thống nhất:
- Schema version.
- Field type và nullability.
- Timestamp/timezone.
- Decimal precision/scale.
- Unknown field policy.
- Invalid record policy.
- Encoding và delimiter nếu là CSV.

Không phải mọi Processor đều hỗ trợ record-level routing. Một số Processor định tuyến toàn FlowFile; một số Processor có thể chia record thành FlowFile riêng. Hãy đọc semantics cụ thể trước khi thiết kế queue và backpressure.

## 18. Versioning, triển khai và thay đổi flow

Flow là cấu hình có ảnh hưởng trực tiếp đến dữ liệu production. Nên quản lý thay đổi như một artifact có review:
- Tách Process Group theo trách nhiệm.
- Đặt tên Processor, Relationship và queue rõ ràng.
- Dùng Parameter Context cho giá trị theo môi trường.
- Version flow bằng cơ chế version control/Registry được triển khai.
- Review thay đổi connection, retry và backpressure.
- Kiểm thử với dữ liệu đại diện trước khi promote.
- Có kế hoạch rollback hoặc khôi phục phiên bản flow.
- Ghi lại yêu cầu NAR/extension và Controller Service dependency.

Một thay đổi nhỏ ở Relationship hoặc queue có thể làm dữ liệu đi sang nhánh khác. Khi deploy version mới, cần kiểm tra FlowFile đang nằm trong queue cũ sẽ được xử lý thế nào và schema có tương thích không.

## 19. Monitoring và troubleshooting

Theo dõi cả trạng thái Processor lẫn tình trạng queue và repository.

| Dấu hiệu | Có thể liên quan | Hướng điều tra |
|---|---|---|
| Queue tăng liên tục | Downstream chậm hoặc source nhanh | Kiểm tra processor latency, backpressure và sink |
| Queue age tăng | FlowFile bị chờ lâu | Kiểm tra oldest age, scheduling và blocked relationship |
| Processor không chạy | Disabled, invalid, yielding hoặc không có input | Kiểm tra bulletin, schedule và queue |
| Nhiều failure | Schema, credential, endpoint hoặc dữ liệu lỗi | Phân loại failure và xem provenance |
| Content Repository tăng | Payload lớn, queue/retention cao | Kiểm tra queue, content claim và retention |
| Provenance tăng nhanh | Event volume cao | Điều chỉnh retention/indexing theo nhu cầu |
| Cluster node mất kết nối | Network, TLS hoặc node health | Kiểm tra coordinator, heartbeat và certificate |
| Sink throughput thấp | Rate limit, DB contention hoặc network | Đo latency và giới hạn downstream |

### 19.1. Bắt đầu từ queue có tuổi dữ liệu cao nhất

Queue count chỉ cho biết số FlowFile đang chờ. Queue age cho biết dữ liệu đã chờ bao lâu. Tìm queue có oldest FlowFile age cao, lần ngược Processor upstream và downstream, sau đó kiểm tra:
- Processor có running và valid không?
- Có bulletin hoặc exception lặp lại không?
- Có backpressure threshold đã chạm không?
- Downstream có bị rate limit hoặc timeout không?
- Có partition/node nào chậm bất thường không?

### 19.2. Dùng provenance theo FlowFile

Tìm FlowFile hoặc event liên quan, lần theo lineage và xác định Processor cuối cùng đã xử lý. So sánh attributes trước/sau, event type và timestamp. Nếu content nhạy cảm, chỉ xem khi có quyền và nhu cầu hợp lệ.

### 19.3. Metrics cần quan sát

- Input/output FlowFile count.
- Bytes read/written.
- Processing duration và task count.
- Queue object count, data size và oldest age.
- Backpressure state.
- Repository disk usage.
- JVM heap, GC và CPU.
- Cluster node status.
- Failure/retry/dead-letter count.
- Sink response latency.

## 20. NiFi trong hệ sinh thái dữ liệu

NiFi thường phối hợp với các công cụ khác thay vì thay thế toàn bộ chúng.

| Công cụ/nhóm công cụ | Vai trò chính | Khi phối hợp với NiFi |
|---|---|---|
| Apache Kafka | Durable event log và pub/sub | NiFi ingest, transform và publish/consume topic |
| Apache Flink | Stateful stream processing và event-time | NiFi thu thập/định tuyến, Flink tính toán liên tục |
| Apache Spark | Batch và distributed analytics | NiFi chuẩn bị/di chuyển dữ liệu vào vùng xử lý |
| Apache Airflow | Orchestration workflow theo task/DAG | Airflow điều phối job; NiFi vận hành dataflow liên tục |
| Object storage/Data lake | Lưu trữ dữ liệu lâu dài | NiFi đưa dữ liệu vào bucket/table theo policy |
| Schema Registry | Quản lý schema/version | Reader/Writer và producer/consumer dùng schema tương thích |

NiFi tập trung vào data movement, routing, transformation và flow operations. Kafka tập trung vào log/event distribution; Flink/Spark tập trung vào computation phân tán; Airflow tập trung vào orchestration của workflow/task. Ranh giới thực tế có thể giao nhau, nhưng chọn đúng công cụ giúp tránh xây một runtime quá lớn chỉ bằng flow thủ công.

## 21. Bài thực hành: xây flow ingest có retry và dead-letter

### Bối cảnh

Một hệ thống nhận file order từ nhiều đối tác. File cần được phân loại, kiểm tra schema, bổ sung source metadata và gửi đến một downstream API. API có thể timeout hoặc trả lỗi tạm thời.

### Yêu cầu

Thiết kế flow có thể:
- Nhận file và giữ metadata nguồn.
- Phân loại định dạng.
- Validate schema.
- Gửi dữ liệu đến API.
- Retry lỗi tạm thời với giới hạn.
- Đưa lỗi dữ liệu vào dead-letter.
- Theo dõi lineage và queue age.
- Không ghi trùng khi replay.

### Các bước thực hiện

1. Tạo Process Group `partner-order-ingest`.
2. Tạo input Processor phù hợp với nguồn file/API.
3. Dùng UpdateAttribute gắn partner ID, ingest timestamp và correlation ID.
4. Dùng Record Reader/Writer để đọc và chuẩn hóa record.
5. Định tuyến record hợp lệ và không hợp lệ theo semantics Processor.
6. Gửi record hợp lệ đến API qua Processor phù hợp.
7. Phân loại lỗi tạm thời và lỗi vĩnh viễn.
8. Tăng retry count và áp dụng delay/penalty cho lỗi tạm thời.
9. Chuyển FlowFile vượt retry budget sang dead-letter.
10. Dùng idempotency key theo partner ID và business record ID.
11. Đặt backpressure threshold cho queue giữa các stage.
12. Kiểm tra provenance để xác định nguồn và lịch sử xử lý.
13. Thử dừng downstream, quan sát queue tăng và backpressure.
14. Khôi phục downstream, xác nhận dữ liệu tiếp tục đi.
15. Replay một FlowFile từ dead-letter sau khi sửa lỗi và kiểm tra duplicate.

### Tiêu chí nghiệm thu

- Flow có Process Group và tên thành phần rõ ràng.
- Mọi Relationship được kết nối hoặc auto-terminate có chủ đích.
- Queue có backpressure object và data size threshold.
- Lỗi dữ liệu và lỗi tạm thời đi theo hai policy khác nhau.
- Retry có giới hạn và dead-letter có thông tin điều tra.
- Sink dùng idempotency hoặc cơ chế chống ghi trùng.
- Provenance lần theo được FlowFile từ source đến sink.
- Queue age, bytes và failure metrics được quan sát.
- Dừng/khôi phục downstream không làm mất FlowFile trong queue.
- Cluster mode có kế hoạch xử lý source local và node failure.

## 22. Các lỗi thiết kế thường gặp

**Coi FlowFile chỉ là file trên disk.** FlowFile là abstraction gồm metadata và content được runtime quản lý.

**Đưa payload lớn vào attributes.** Attributes phù hợp cho metadata nhỏ; payload nên nằm trong content.

**Nghĩ RouteOnAttribute phân tích JSON body.** Nó đánh giá attributes/Expression Language; dùng Record Processor để xử lý field trong content.

**Không nối Relationship.** Flow có thể invalid hoặc dữ liệu bị giữ ở nhánh chưa xử lý.

**Để retry vô hạn.** Lỗi vĩnh viễn có thể quay vòng mãi và chiếm queue.

**Chỉ cấu hình backpressure theo object count.** Payload lớn có thể làm đầy disk dù số FlowFile không cao.

**Tăng Concurrent Tasks tùy tiện.** Downstream có thể bị quá tải hoặc tạo contention.

**Coi ProcessSession là distributed transaction.** Side effect bên ngoài không tự rollback.

**Dùng provenance thay audit nghiệp vụ.** Provenance ghi lịch sử flow nhưng không thay thế audit record của hệ thống đích.

**Cho mọi node poll cùng local directory.** Có thể tạo xử lý trùng hoặc hành vi không nhất quán trong cluster.

**Đặt secret vào attributes.** Secret có thể bị ghi vào provenance hoặc log.

**Coi queue là kho lưu trữ dài hạn.** Queue cần capacity và retention; dữ liệu lâu dài nên được archive ở storage chuyên dụng.

## 23. Checklist trước khi đưa NiFi flow vào production

1. **Topology:** Process Group và đường đi source-to-sink có rõ?
2. **FlowFile:** attributes và content có được dùng đúng mục đích?
3. **Relationships:** success, failure, unmatched và nhánh khác được xử lý?
4. **Connections:** queue có giới hạn object count và data size?
5. **Prioritizer:** thứ tự queue có ảnh hưởng fairness hoặc SLA?
6. **Backpressure:** source có phản ứng đúng khi downstream chậm?
7. **Scheduling:** run schedule, concurrent tasks và yield có phù hợp?
8. **Session:** commit/rollback có được hiểu đúng?
9. **External effects:** sink có idempotency hoặc transaction phù hợp?
10. **Retry:** lỗi tạm thời có budget, delay và giới hạn?
11. **Dead-letter:** có giữ đủ record identity và error context?
12. **Provenance:** retention và quyền truy cập có phù hợp?
13. **Repositories:** disk capacity, persistence và cleanup được giám sát?
14. **Controller Services:** service dependency được enable và quản lý lifecycle?
15. **Parameters:** endpoint, directory và secret tách khỏi flow logic?
16. **Security:** TLS, user/group policy và sensitive parameters được cấu hình?
17. **Cluster:** primary execution, node placement và local filesystem đã được xem xét?
18. **Site-to-Site:** remote endpoint, identity và network policy rõ?
19. **Versioning:** flow được review, version và có kế hoạch rollback?
20. **Observability:** queue age, throughput, failure, repository và node metrics có alert?
21. **Recovery:** replay và xử lý duplicate đã được thử?
22. **Compatibility:** Processor/NAR và property được xác nhận trên phiên bản NiFi đích?

Apache NiFi biến luồng dữ liệu thành một đồ thị vận hành được: FlowFile mang metadata và content, Processor thực hiện từng bước, Connection giữ queue và tạo ranh giới điều tiết. ProcessSession giúp quản lý thay đổi FlowFile theo transaction boundary nội bộ; provenance hỗ trợ truy vết; backpressure, scheduling và cluster giúp kiểm soát tải ở runtime. Để flow đáng tin cậy, cần thiết kế thêm retry có giới hạn, dead-letter, idempotency, bảo mật và quan sát queue. NiFi là một thành phần quan trọng trong hệ sinh thái dataflow, đặc biệt ở khâu di chuyển, định tuyến và vận hành dữ liệu giữa nhiều hệ thống.
