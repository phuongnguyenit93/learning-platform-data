# Tính đồ thị trong bộ nhớ so với công việc tổng hợp cho kho phân tán

Jaeger có thể hiển thị đồ thị phụ thuộc dịch vụ từ các trace đã thu thập. Mỗi cạnh trong đồ thị biểu diễn một quan hệ gọi giữa hai service, chẳng hạn `frontend → checkout` hoặc `checkout → payment`. Cách tạo đồ thị phụ thuộc vào loại storage đang dùng: với memory storage, Jaeger có thể tính đồ thị theo yêu cầu từ các trace còn nằm trong RAM; với kho phân tán như Cassandra, Elasticsearch hoặc OpenSearch, việc quét toàn bộ trace mỗi lần mở trang Dependencies quá tốn kém. Khi đó cần một công việc tổng hợp riêng để đọc trace theo khoảng thời gian, tính các cạnh và ghi kết quả vào storage cho Query/UI sử dụng.

Sự khác biệt này ảnh hưởng trực tiếp đến độ mới của đồ thị, chi phí tính toán, khả năng mở rộng và cách chẩn đoán khi trang Dependencies trống. Memory graph thuận tiện cho học tập và demo, còn distributed storage cần quy trình tổng hợp định kỳ hoặc streaming. Đồ thị chỉ phản ánh những quan hệ có thể quan sát từ trace được lấy mẫu và lưu thành công; nó không tự động là bản đồ đầy đủ của mọi lời gọi trong hệ thống.

Bài học này giải thích cách Jaeger tạo System Architecture graph, vì sao memory và distributed storage cần hai cơ chế khác nhau, cách Spark Dependencies job tổng hợp dữ liệu theo ngày, vai trò của Flink streaming job đang ở trạng thái thử nghiệm, và cách kiểm tra chất lượng dữ liệu trước khi dựa vào đồ thị để phân tích kiến trúc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích một node và một edge trong service dependency graph.
- Phân biệt System Architecture graph với Deep Dependency Graph.
- Mô tả cách Jaeger tính đồ thị on-demand từ memory storage.
- Hiểu giới hạn của đồ thị khi trace bị giới hạn bởi RAM, sampling hoặc thời gian lưu.
- Giải thích vì sao không nên quét toàn bộ distributed trace storage mỗi lần người dùng mở UI.
- Mô tả quy trình batch aggregation bằng Spark Dependencies job.
- Hiểu đặc điểm và trạng thái thử nghiệm của Flink streaming jobs.
- Nhận biết dữ liệu đầu vào, cửa sổ UTC, peer service tag và output dependency links.
- Lựa chọn cách tổng hợp phù hợp với độ trễ cập nhật và quy mô hệ thống.
- Chẩn đoán trang Dependencies trống, thiếu cạnh hoặc có số liệu không khớp với traffic thực tế.

## 1. Service dependency graph biểu diễn điều gì?

Service dependency graph là đồ thị có hướng mô tả quan hệ gọi giữa các dịch vụ quan sát được trong trace. Node đại diện cho service; edge từ A đến B cho biết trace có quan sát được một operation của A gọi sang operation thuộc B.

Ví dụ một request đi qua frontend, checkout và payment:

```mermaid
flowchart LR
    F["frontend"] --> C["checkout"]
    C --> P["payment"]
    C --> I["inventory"]
```

Đồ thị trên cho thấy các quan hệ trực tiếp:

- frontend gọi checkout.
- checkout gọi payment.
- checkout gọi inventory.

Đồ thị này không nhất thiết chứng minh mọi request đều đi qua toàn bộ chuỗi. Nó tổng hợp các quan hệ quan sát được từ nhiều trace trong khoảng thời gian hoặc tập dữ liệu đã xử lý.

### Node và edge được suy ra từ span

Một trace chứa các span có quan hệ cha-con. Khi span cha thuộc service A và span con tương ứng với lời gọi ở service B, quá trình phân tích có thể tạo edge A → B. Với nhiều trace, các edge giống nhau được gom lại và đếm.

Ví dụ:

| Trace | Span cha | Span con | Edge |
|---|---|---|---|
| T1 | frontend | checkout | frontend → checkout |
| T1 | checkout | payment | checkout → payment |
| T2 | frontend | checkout | frontend → checkout |
| T3 | checkout | inventory | checkout → inventory |

Sau khi tổng hợp:

| Caller | Callee | Số quan hệ quan sát |
|---|---|---:|
| frontend | checkout | 2 |
| checkout | payment | 1 |
| checkout | inventory | 1 |

Con số này là số edge được suy ra từ trace trong phạm vi xử lý, không mặc nhiên là tổng số request thật trong hệ thống. Nếu SDK chỉ lấy mẫu 10% trace, đồ thị cũng chỉ dựa trên phần dữ liệu đã được lấy mẫu. Các lần retry, span thiếu parent hoặc instrumentation không đồng nhất cũng ảnh hưởng kết quả.

### Điều kiện để nhận diện quan hệ

Để đồ thị có ý nghĩa, dữ liệu trace cần có:

- `service.name` ổn định trên resource của span.
- Span đại diện cho lời gọi giữa các service.
- Trace context được truyền qua ranh giới dịch vụ để giữ quan hệ cha-con.
- Span ID và parent span ID hợp lệ, không bị mất khi qua gateway hoặc message broker.
- Client/server instrumentation nhất quán để phân biệt operation gọi và operation nhận.

Jaeger có thể dùng peer service metadata trong một số trường hợp để nhận diện service ở phía bên kia. Spark Dependencies job có cấu hình `PEER_SERVICE_TAG`, mặc định là `peer.service`. Nếu instrumentation dùng tên attribute khác, cần cấu hình phù hợp và kiểm tra dữ liệu thực tế.

## 2. System Architecture graph và Deep Dependency Graph

Jaeger UI có hai loại đồ thị cần phân biệt.

### System Architecture

System Architecture là đồ thị phụ thuộc dịch vụ kiểu truyền thống. Nó thể hiện quan hệ một hop giữa các service và dùng node ở cấp service, không tách riêng từng endpoint.

Nếu đồ thị có A — B — C, điều đó có nghĩa một số trace cho thấy A gọi B và một số trace cho thấy B gọi C. Nó không chứng minh có một trace hoàn chỉnh đi từ A qua B đến C, cũng không tự động chứng minh A có phụ thuộc bắc cầu trực tiếp vào C.

System Architecture có thể được dựng on-demand từ memory storage hoặc được tạo trước bởi Spark/Flink jobs khi dùng distributed storage.

### Deep Dependency Graph

Deep Dependency Graph, còn gọi là Transitive Dependency Graph, biểu diễn các đường phụ thuộc bắc cầu qua một service được chọn làm điểm tập trung (focal service). Ví dụ A → B → C có thể cho thấy A có phụ thuộc bắc cầu vào C thông qua B.

Đồ thị này khác System Architecture:

- Cần chọn focal service.
- Chỉ hiển thị các đường đi qua service được chọn.
- Có thể đổi độ chi tiết node giữa service và service endpoint.
- Ở chế độ endpoint, cùng một service có thể xuất hiện thành các node riêng như `checkout::POST /checkout` và `checkout::GET /orders`.

Theo tài liệu Jaeger v2.23, Deep Dependency Graph hiện được dựng từ các trace trong kết quả tìm kiếm. Khả năng tổng hợp toàn bộ trace thành đồ thị bắc cầu bằng Flink được mô tả là hướng phát triển trong tương lai. Vì vậy, không nên nhầm Flink job tạo System Architecture graph cho distributed storage với việc Deep Dependency Graph đã được tổng hợp toàn cục.

## 3. Vì sao memory storage có thể tính đồ thị on-demand?

Trong cấu hình all-in-one dùng memory storage, Jaeger giữ trace trong RAM của tiến trình. Khi người dùng mở Dependencies, Query có thể duyệt các trace hiện có trong bộ nhớ, tìm quan hệ span cha-con và tính các cạnh dịch vụ ngay lúc truy vấn.

Luồng đơn giản:

```mermaid
flowchart LR
    A["Ứng dụng gửi OTLP"] --> B["Jaeger collector"]
    B --> C["Memory storage"]
    C --> D["Query tính dependency graph"]
    D --> E["Jaeger UI"]
```

Cách này thuận tiện vì không cần triển khai một hệ thống batch riêng. Trace đã có trong memory là đầu vào để tính đồ thị; kết quả được dựng theo yêu cầu và không cần đợi job tổng hợp chạy.

### Ưu điểm

- Cài đặt nhanh, phù hợp demo và thực hành.
- Không cần Spark cluster, Flink job hoặc lịch chạy riêng.
- Đồ thị phản ánh các trace đang có trong bộ nhớ tại thời điểm truy vấn.
- Thay đổi instrumentation có thể xuất hiện trong kết quả sau khi trace mới được nhận và lưu.
- Phù hợp với hệ thống nhỏ, dữ liệu thử nghiệm và môi trường phát triển.

### Giới hạn

Memory storage chỉ chứa tập trace hiện đang được tiến trình giữ. Khi cấu hình giới hạn `max_traces`, các trace cũ có thể bị loại khỏi tập dữ liệu theo chính sách của storage. Khi tiến trình khởi động lại, dữ liệu trong memory mất đi.

Ví dụ cấu hình memory backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
```

Giới hạn trên là số trace được giữ, không phải số span hay số edge của dependency graph. Trace lớn có nhiều span vẫn có thể chiếm bộ nhớ đáng kể. Khi RAM tăng hoặc số trace lớn, việc duyệt và tính lại đồ thị có thể làm truy vấn chậm.

Do đó, memory graph không phải cơ chế tổng hợp bền vững cho production. Nó không bảo đảm giữ lịch sử dài hạn, không chia tải tính toán ra nhiều worker và không tạo một tập dependency links tồn tại độc lập với vòng đời memory storage.

## 4. Vì sao distributed storage cần công việc tổng hợp riêng?

Cassandra, Elasticsearch và OpenSearch lưu lượng trace lớn trên nhiều node hoặc shard. Các backend này được tối ưu cho việc lưu và truy vấn theo những điều kiện nhất định, chẳng hạn Trace ID, service, operation, tag hoặc thời gian. Để dựng toàn bộ đồ thị dịch vụ, hệ thống phải đọc rất nhiều span, ghép chúng theo trace ID, theo dõi quan hệ cha-con và gom cạnh.

Nếu mỗi lần người dùng mở trang Dependencies đều quét toàn bộ dữ liệu, chi phí đọc, CPU, mạng và bộ nhớ sẽ tăng mạnh. Việc này còn cạnh tranh tài nguyên với các truy vấn tìm trace phục vụ điều tra sự cố.

Jaeger giải quyết bằng cách tính dependency links trước rồi lưu kết quả tổng hợp. Query/UI chỉ cần đọc tập cạnh đã được tạo thay vì tái phân tích toàn bộ trace.

```mermaid
flowchart TB
    A["Ứng dụng / OTLP"] --> B["Jaeger collector"]
    B --> C["Distributed trace storage"]
    C --> D["Spark batch job hoặc Flink stream job"]
    D --> E["Dependency links đã tổng hợp"]
    E --> F["Jaeger Query"]
    F --> G["Dependencies UI"]
```

Trace storage và dependency data có vai trò khác nhau:

| Dữ liệu | Mục đích | Được đọc bởi |
|---|---|---|
| Raw spans/traces | Điều tra từng request, timeline và span details | Jaeger Query, dependency job |
| Dependency links | Hiển thị quan hệ caller/callee đã tổng hợp | Jaeger Query và Dependencies UI |

Dependency links là dữ liệu dẫn xuất. Nếu job chưa chạy, chạy thất bại hoặc không ghi được kết quả, trace vẫn có thể được lưu và tìm kiếm bình thường trong Jaeger nhưng trang Dependencies vẫn trống.

## 5. Batch aggregation bằng Spark Dependencies job

Spark Dependencies là công việc batch dùng để đọc trace từ storage, phân tích quan hệ giữa các service và ghi dependency links để UI hiển thị. Đây là phương án lâu đời được Jaeger FAQ đề cập cho triển khai production dùng distributed storage.

Ở mức khái quát, job thực hiện:

1. Chọn khoảng thời gian hoặc ngày cần xử lý.
2. Đọc các span thuộc khoảng thời gian đó từ storage.
3. Gom span theo Trace ID.
4. Dựng quan hệ từ parent-child references.
5. Chuyển quan hệ span thành cặp service caller/callee.
6. Gom các edge trùng nhau và đếm số lần quan sát.
7. Ghi kết quả vào vùng dependency storage để Jaeger Query đọc.

```mermaid
flowchart TD
    A["Chọn ngày UTC"] --> B["Đọc spans từ distributed storage"]
    B --> C["Group theo traceId"]
    C --> D["Dựng quan hệ parent-child"]
    D --> E["Chuyển span edge thành service edge"]
    E --> F["Aggregate caller / callee / count"]
    F --> G["Ghi dependency links"]
    G --> H["Jaeger Query / Dependencies UI"]
```

### Cửa sổ xử lý theo UTC

Spark Dependencies job xử lý trace theo ngày UTC. Theo README của dự án, mặc định job xử lý ngày hiện tại; có thể truyền ngày khác theo định dạng `YYYY-MM-DD`. Việc dùng UTC giúp các lần chạy có ranh giới ngày thống nhất dù worker và người vận hành ở múi giờ khác nhau.

Ví dụ, để xử lý dữ liệu ngày 2026-12-07 UTC, truyền ngày đó vào job theo cách chạy mà image/JAR hỗ trợ. Không tự diễn giải ngày theo giờ địa phương của máy chạy.

### Ví dụ chạy với OpenSearch

Spark Dependencies cung cấp image riêng cho từng backend. Ví dụ dưới đây minh họa biến kết nối OpenSearch; thay tag phiên bản bằng bản job tương thích với phiên bản Jaeger và backend đang vận hành:

```bash
docker run --rm   --env OS_NODES=http://opensearch:9200   --env OS_TIME_RANGE=24h   ghcr.io/jaegertracing/spark-dependencies/spark-dependencies:<version>-opensearch
```

Với Elasticsearch, image variant và biến cấu hình khác; với Cassandra, dùng variant Cassandra và contact points tương ứng. Không dùng nhầm image variant giữa các backend.

Job hỗ trợ cấu hình `SPARK_MASTER`; mặc định là `local[*]`. Khi chạy trong Spark cluster, đặt master theo địa chỉ cluster và cấp tài nguyên executor/driver phù hợp. Các biến `ES_NODES`, `OS_NODES`, `CASSANDRA_CONTACT_POINTS` hoặc thông tin xác thực cần khớp môi trường storage.

### Các tham số đáng chú ý

| Tham số | Ý nghĩa |
|---|---|
| `DATE` | Ngày UTC cần tạo dependency links, định dạng `YYYY-MM-DD` |
| `SPARK_MASTER` | Spark master; mặc định `local[*]` |
| `PEER_SERVICE_TAG` | Tên tag dùng nhận diện peer service; mặc định `peer.service` |
| `ES_NODES` | Danh sách endpoint Elasticsearch |
| `OS_NODES` | Danh sách endpoint OpenSearch |
| `CASSANDRA_CONTACT_POINTS` | Danh sách node Cassandra |
| `ES_TIME_RANGE` / `OS_TIME_RANGE` | Phạm vi thời gian job đọc theo cấu hình backend |

Danh sách biến và giá trị mặc định phụ thuộc phiên bản Spark Dependencies job. Hãy đối chiếu README của đúng image tag trước khi đưa vào lịch chạy.

### Lịch chạy và độ mới

Batch job thường được lên lịch sau khi phần lớn trace của ngày đã đến storage. Nếu chạy quá sớm, trace đến muộn hoặc được ingest sau thời điểm job đọc dữ liệu có thể không nằm trong kết quả của lần chạy đó.

Một lịch vận hành cần xác định:

- Ngày UTC nào được xử lý.
- Job chạy sau thời điểm nào để giảm ảnh hưởng của late-arriving spans.
- Có chạy bù ngày trước khi job lỗi hay không.
- Cách xử lý khi cùng một ngày được chạy lại.
- Cách quan sát kết quả đã được ghi thành công.

Không giả định job hoàn tất chỉ vì container kết thúc. Cần kiểm tra exit code, log, quyền đọc trace storage và quyền ghi dependency data.

## 6. Flink streaming jobs cho distributed storage

Jaeger FAQ v2.23 cũng đề cập các Flink streaming jobs trong dự án `jaeger-analytics`. Khác với Spark batch job chạy theo ngày, các job này được mô tả là chạy liên tục và xây dựng service graph theo các khoảng thời gian nhỏ hơn.

Khái niệm luồng:

```mermaid
flowchart LR
    A["Trace stream"] --> B["Flink streaming job"]
    B --> C["Tổng hợp edge theo time window"]
    C --> D["Dependency storage"]
    D --> E["Jaeger Query / UI"]
```

Lợi ích tiềm năng:

- Dependency graph được cập nhật thường xuyên hơn batch theo ngày.
- Có thể tổng hợp theo cửa sổ thời gian nhỏ hơn.
- Xử lý liên tục phù hợp với hệ thống có lưu lượng trace lớn và cần độ mới cao.
- Tách công việc analytics khỏi đường truy vấn tương tác của Jaeger UI.

Tuy nhiên, tài liệu Jaeger đánh dấu Flink streaming jobs là experimental. Trước khi chọn, cần xác minh trạng thái repository, phiên bản tương thích, cách triển khai, checkpoint, state backend, nguồn dữ liệu và cách ghi dependency links. Không xem Flink job thử nghiệm như một thành phần có cam kết ổn định giống Jaeger Query API.

### Chọn batch hay streaming?

| Tiêu chí | Spark batch | Flink streaming |
|---|---|---|
| Cách xử lý | Đọc một khoảng dữ liệu đã có | Tiếp nhận stream và cập nhật liên tục |
| Tần suất cập nhật | Theo lịch chạy, thường theo ngày | Các cửa sổ nhỏ hơn, gần liên tục |
| Độ phức tạp vận hành | Cần Spark runtime và lịch job | Cần streaming runtime, state/checkpoint và giám sát liên tục |
| Khả năng chạy lại | Có thể chạy lại một ngày hoặc khoảng dữ liệu | Cần quản lý offset, checkpoint và replay |
| Trạng thái trong tài liệu Jaeger | Job batch lâu đời | Flink jobs được mô tả là experimental |
| Phù hợp | Hệ thống chấp nhận cập nhật theo lịch | Hệ thống cần đồ thị mới thường xuyên và có năng lực vận hành streaming |

Lựa chọn không chỉ dựa vào tốc độ. Nếu dependency graph chỉ phục vụ rà soát kiến trúc định kỳ, batch có thể đủ. Nếu đội vận hành cần nhận biết quan hệ dịch vụ thay đổi trong thời gian ngắn, streaming có thể phù hợp sau khi đánh giá tính trưởng thành và khả năng hỗ trợ.

## 7. Cách tổng hợp edge từ span

Để hiểu vì sao một cạnh xuất hiện hoặc biến mất, cần nắm quy tắc chuyển span relationship thành service relationship.

Giả sử trace có hai span:

| Thuộc tính | Span A | Span B |
|---|---|---|
| Service | frontend | checkout |
| Span ID | `a1` | `b1` |
| Parent Span ID | Không có | `a1` |
| Operation | `POST /cart` | `POST /checkout` |

Span B tham chiếu span A làm parent. Nếu span A và B thuộc hai service khác nhau, job có thể tạo edge:

```text
frontend -> checkout
```

Nếu có nhiều trace với cùng quan hệ, count được tăng theo số edge quan sát được trong dữ liệu job đọc.

### Vai trò của peer.service

Một số instrumentation tạo client span với attribute `peer.service` để chỉ service đích. Spark Dependencies job có tham số `PEER_SERVICE_TAG` để chỉ định tag được dùng khi nhận diện peer service. Giá trị mặc định là `peer.service`.

Nếu ứng dụng chỉ có client span hoặc thiếu server span tương ứng, peer service metadata có thể giúp xác định phía đích. Nếu tag bị thiếu, dùng sai tên hoặc chứa giá trị không ổn định, đồ thị có thể thiếu cạnh hoặc tạo node không mong muốn.

Hãy kiểm tra các span mẫu trong Jaeger UI để biết instrumentation đang phát:

- `service.name` của service gọi.
- `peer.service` hoặc attribute tương đương.
- Client/server span kind.
- Parent Span ID và Trace ID.
- Operation name.

Không nên tùy tiện đổi `PEER_SERVICE_TAG` trong job mà không xác nhận các ứng dụng đang ghi tag tương ứng.

### Span nội bộ và lời gọi liên service

Một service có thể tạo nhiều span con cho các thao tác nội bộ. Không phải mọi span cha-con đều đại diện cho một network call. Dependency graph cần phản ánh quan hệ giữa service, vì vậy phải diễn giải span kind, service identity và peer metadata đúng cách.

Ví dụ, một span nội bộ trong checkout gọi hàm validate không tạo dependency mới giữa hai service. Ngược lại, client span gọi payment và server span ở payment có thể tạo quan hệ checkout → payment.

## 8. Sampling ảnh hưởng đến độ chính xác của đồ thị

Service graph được tạo từ trace đã được lưu. Trace không được lấy mẫu sẽ không xuất hiện trong storage và không thể đóng góp vào edge count.

Nếu checkout chỉ lấy mẫu 5% request nhưng payment lấy mẫu theo một chính sách khác, số cạnh quan sát không phải phép đo traffic đầy đủ. Nếu parent span được ghi nhưng child span bị mất do sampling không nhất quán hoặc export lỗi, quan hệ có thể không được tái dựng.

Các nguồn sai lệch thường gặp:

- Head sampling loại trace trước khi export.
- Một service không truyền trace context.
- Span bị mất ở collector hoặc exporter.
- Instrumentation chỉ tạo client span hoặc server span.
- `service.name` không ổn định giữa các phiên bản triển khai.
- Span đến muộn sau khi batch job đã xử lý ngày đó.
- Trace hết retention trước khi job đọc.
- Operation hoặc peer service metadata không được phát nhất quán.

Vì vậy, dùng dependency graph để hiểu topology và quan hệ quan sát được, không coi edge count là số request tuyệt đối nếu chưa hiệu chỉnh theo sampling và coverage.

## 9. Storage và dependency data

Jaeger hỗ trợ các distributed storage backend như Cassandra, Elasticsearch và OpenSearch; ClickHouse được tài liệu v2.23 đánh dấu experimental. Việc dùng một backend cho trace không tự động có nghĩa dependency graph đã được tạo.

Đối với storage tùy chỉnh qua Remote Storage API v2, backend gRPC phải hỗ trợ các service theo hợp đồng. Trong đó:

- `TraceReader` phục vụ đọc trace.
- `TraceService` nhận trace data.
- `DependencyReader` phục vụ đọc service dependency graph.

Nếu custom storage chỉ lưu trace nhưng không cung cấp dependency data theo giao diện cần thiết, Query service không thể tải đồ thị từ backend đó như mong đợi.

### Primary trace storage và dependency links

Cần phân biệt:

- Raw trace storage lưu các span để truy vấn từng trace.
- Dependency storage lưu kết quả tổng hợp edge để phục vụ graph.
- Công việc Spark/Flink là nơi tạo dữ liệu dẫn xuất.
- Query service là nơi đọc và trả dữ liệu cho UI.

Khi đổi storage backend, kiểm tra cả luồng ghi trace và luồng ghi dependency links. Một job có thể vẫn đọc được trace từ backend cũ nhưng ghi dependency data sang backend khác, khiến UI của Jaeger đang chạy không thấy kết quả.

## 10. API và cách truy cập dependency graph

Jaeger có endpoint nội bộ `/api/dependencies` để lấy service dependency graph. Endpoint này nhận:

- `endTs`: thời điểm kết thúc theo Unix epoch milliseconds.
- `lookback`: độ dài khoảng thời gian theo milliseconds.

Response là danh sách cạnh dạng:

```json
[
  ["frontend", "checkout", 125],
  ["checkout", "payment", 73],
  ["checkout", "inventory", 52]
]
```

Đây là API được đánh dấu Internal trong tài liệu Jaeger v2.23, không nên dùng làm hợp đồng tích hợp lâu dài từ hệ thống bên ngoài. Nếu cần tích hợp chương trình, hãy dùng giao diện gRPC/Protobuf được Jaeger khuyến nghị hoặc triển khai Remote Storage API phù hợp; kiểm tra chính xác service/API có trong phiên bản đang chạy.

Đối với người dùng, Dependencies UI là cách đơn giản để quan sát graph. API nội bộ có thể thay đổi giữa các phiên bản mà không có cam kết tương thích ngược.

## 11. Đọc đồ thị và tránh kết luận sai

Một đồ thị có cạnh A → B cho biết có dữ liệu trace thể hiện quan hệ A gọi B trong tập dữ liệu đã tổng hợp. Nó không tự chứng minh:

- Mọi request của A đều gọi B.
- A gọi B theo thứ tự cố định.
- B là nguyên nhân gây lỗi ở A.
- Cạnh có count thấp là service ít quan trọng.
- Không có cạnh nghĩa là không có lời gọi trong hệ thống.

Cạnh có thể không xuất hiện do trace bị sampling, instrumentation thiếu hoặc dữ liệu nằm ngoài cửa sổ xử lý. Cạnh count cao có thể phản ánh traffic lớn, sampling rate cao hơn hoặc trace coverage tốt hơn.

Khi phân tích một incident, hãy kết hợp graph với:

- Trace cụ thể và timeline span.
- Service/operation filters.
- Error rate và latency.
- Logs và metrics.
- Thay đổi deployment hoặc routing.
- Sampling policy và instrumentation coverage.

Graph là bản đồ quan hệ để định hướng điều tra. Trace cụ thể mới cung cấp bằng chứng cho một request và thứ tự xử lý thực tế.

## 12. Chẩn đoán trang Dependencies trống

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Memory all-in-one có trace nhưng graph trống | Trace không có quan hệ liên service hoặc service identity thiếu | Mở trace, kiểm tra parent span, `service.name` và peer service |
| Distributed storage có trace nhưng graph trống | Chưa triển khai hoặc chưa chạy dependency job | Kiểm tra lịch Spark/Flink và log lần chạy gần nhất |
| Job chạy thành công nhưng graph thiếu service | Sai service name, thiếu parent reference hoặc peer tag | Kiểm tra span mẫu và cấu hình `PEER_SERVICE_TAG` |
| Graph chỉ có một phần edge | Sampling thấp, trace bị mất hoặc job chưa xử lý đủ ngày | Đối chiếu sampling, ingestion và ngày UTC đã tổng hợp |
| Graph không cập nhật sau triển khai | Batch job chưa chạy lại hoặc streaming job dừng | Kiểm tra timestamp dữ liệu dependency và trạng thái job |
| Graph mất sau khi đổi backend | Dependency links chưa được ghi vào backend mới | Kiểm tra storage config của job và Query |
| Có edge nhưng count khác traffic | Count dựa trên trace quan sát được, không phải request tổng | Đối chiếu sampling và metric request rate |
| Spark job đọc rất chậm | Khoảng thời gian lớn, index/backend chịu tải hoặc Spark thiếu tài nguyên | Kiểm tra time range, storage metrics và executor logs |
| Job không kết nối được storage | Sai endpoint, TLS, credential hoặc network | Kiểm tra biến kết nối và quyền truy cập backend |
| Một service xuất hiện thành nhiều node | `service.name` không nhất quán giữa phiên bản/pod | Chuẩn hóa resource attributes và deployment metadata |

### Quy trình điều tra

1. **Xác nhận trace tồn tại.** Tìm một trace có lời gọi giữa hai service dự kiến.
2. **Kiểm tra quan hệ span.** Xác nhận parent-child relationship và Trace ID được truyền xuyên service.
3. **Kiểm tra service identity.** Xác nhận `service.name` ổn định và peer service tag đúng.
4. **Xác định loại storage.** Memory có thể tính on-demand; distributed storage cần dữ liệu dependency đã được tổng hợp.
5. **Kiểm tra job.** Xác nhận Spark/Flink job đã chạy, xử lý đúng ngày/khoảng thời gian và ghi thành công.
6. **Kiểm tra backend.** Đảm bảo dependency links được ghi vào storage mà Query đang đọc.
7. **Kiểm tra cửa sổ thời gian.** Job batch theo ngày UTC; trace đến muộn có thể cần chạy bù.
8. **Kiểm tra sampling.** Xác định trace có bị loại trước khi lưu hay không.
9. **Mở lại Dependencies UI.** Sau khi dữ liệu tổng hợp sẵn sàng, tải lại graph và so sánh với trace mẫu.

## 13. Vận hành batch aggregation ở quy mô production

Một pipeline batch cần được vận hành như một workload analytics độc lập. Không nên để người dùng mở UI mới kích hoạt việc quét toàn bộ distributed storage.

Các nguyên tắc:

- Chạy job theo lịch và theo ngày UTC rõ ràng.
- Đặt giới hạn tài nguyên cho Spark driver/executor.
- Tránh chạy nhiều job trùng cửa sổ trên cùng storage nếu không cần thiết.
- Lưu log, exit code và trạng thái xử lý theo ngày.
- Theo dõi thời gian đọc trace, thời gian aggregate và thời gian ghi dependency links.
- Có cơ chế retry và chạy bù ngày bị lỗi.
- Xác nhận hành vi khi chạy lại cùng một ngày để tránh dữ liệu trùng hoặc count sai.
- Dùng credential riêng, quyền đọc trace và quyền ghi dependency storage tối thiểu cần thiết.
- Theo dõi dung lượng và index/TTL của raw trace storage.
- Kiểm tra graph sau mỗi lần nâng cấp Jaeger hoặc Spark Dependencies job.

### Độ trễ dữ liệu

Nếu batch chạy mỗi ngày, graph có thể trễ gần một chu kỳ chạy. Ví dụ job xử lý dữ liệu ngày D sau khi ngày D kết thúc, UI không phản ánh ngay các quan hệ vừa phát sinh trong ngày. Với sự cố đang diễn ra, hãy dùng trace search để điều tra trước; không chờ graph batch cập nhật.

### Chạy bù

Khi job thất bại hoặc storage tạm thời không khả dụng, cần có lịch sử ngày đã xử lý để chạy bù. Trước khi chạy lại, xác nhận job hỗ trợ ghi đè hoặc cập nhật kết quả theo cách an toàn. Không giả định mọi job đều idempotent nếu tài liệu phiên bản không xác nhận.

## 14. Thực hành: so sánh memory graph và distributed aggregation

Mục tiêu: hiểu cùng một tập quan hệ trace được xử lý khác nhau như thế nào giữa memory và distributed storage.

### Phần A — Memory storage

1. Chạy Jaeger all-in-one với memory backend.
2. Gửi trace có ít nhất hai service và quan hệ parent-child rõ ràng.
3. Mở trace trong UI, xác nhận các span thuộc hai service.
4. Mở trang Dependencies.
5. Xác nhận edge giữa hai service xuất hiện nếu dữ liệu trace và storage đủ điều kiện.
6. Gửi thêm trace có cùng quan hệ và xem kết quả graph.
7. Khởi động lại Jaeger, sau đó kiểm tra trace và graph để thấy tác động của memory lifecycle.

Kết quả mong đợi: graph được tính từ trace hiện đang có trong memory, không cần một batch job riêng.

### Phần B — Distributed storage

1. Triển khai Jaeger collector/query với backend phân tán đã cấu hình.
2. Gửi trace qua OTLP và xác nhận trace được lưu, tìm thấy trong UI.
3. Triển khai Spark Dependencies job tương thích với backend.
4. Chạy job cho ngày UTC có chứa trace thử nghiệm.
5. Kiểm tra log job và xác nhận dependency links được ghi thành công.
6. Mở lại Dependencies UI và kiểm tra edge.
7. Thử một ngày chưa được xử lý để quan sát sự khác biệt về độ mới.
8. Chạy lại job theo quy trình chạy bù đã kiểm soát.

Kết quả mong đợi: trace có thể tìm kiếm trước khi graph có dữ liệu; graph chỉ xuất hiện sau khi công việc tổng hợp hoàn tất và Query đọc được dependency links.

### Câu hỏi tự đánh giá

- Vì sao memory storage có thể tính graph khi người dùng mở UI?
- Vì sao distributed storage không nên quét mọi trace ở mỗi lần truy vấn?
- Spark Dependencies xử lý dữ liệu theo ngày UTC hay theo từng request UI?
- Nếu trace có parent-child relationship nhưng service name thiếu, graph bị ảnh hưởng thế nào?
- Vì sao edge count không đồng nghĩa request rate thực tế?
- Khi nào streaming job có lợi hơn batch job?
- Nếu trace search hoạt động nhưng Dependencies trống, cần kiểm tra thành phần nào trước?

## 15. Checklist triển khai

- [ ] Đã xác định dùng memory graph hay distributed aggregation.
- [ ] Service graph được hiểu là quan hệ một hop giữa các service.
- [ ] Không nhầm System Architecture với Deep Dependency Graph.
- [ ] Span có `service.name` ổn định và parent-child references hợp lệ.
- [ ] Peer service tag được phát nhất quán nếu job sử dụng nó.
- [ ] Sampling policy và trace coverage được tính đến khi diễn giải edge count.
- [ ] Với memory storage, đã hiểu giới hạn RAM, `max_traces` và mất dữ liệu khi restart.
- [ ] Với distributed storage, đã triển khai Spark/Flink dependency aggregation phù hợp.
- [ ] Spark job dùng image variant đúng với backend.
- [ ] Ngày xử lý và time range được xác định theo UTC.
- [ ] Có lịch chạy, retry và chạy bù.
- [ ] Dependency links được ghi vào storage mà Query đang đọc.
- [ ] Log, exit code và trạng thái job được theo dõi.
- [ ] Flink streaming được xem là experimental theo tài liệu Jaeger v2.23.
- [ ] Không dùng internal `/api/dependencies` như API tích hợp ổn định.
- [ ] Đã đối chiếu graph với trace cụ thể và metrics trước khi kết luận.

## Kết luận

Jaeger tính service dependency graph theo hai cách tùy storage. Với memory storage, Query có thể dựng graph on-demand từ các trace đang giữ trong RAM, phù hợp cho demo và môi trường nhỏ. Với distributed storage, quét toàn bộ trace mỗi lần mở UI quá tốn kém, nên cần công việc tổng hợp riêng. Spark Dependencies xử lý trace theo ngày UTC và ghi dependency links để Query đọc; Flink streaming jobs được tài liệu Jaeger mô tả là hướng thử nghiệm cho cập nhật theo khoảng thời gian nhỏ hơn. Dù dùng cách nào, đồ thị chỉ phản ánh các quan hệ có thể suy ra từ trace đã được lấy mẫu, ingest và lưu thành công.

## Tài liệu tham khảo

- [Jaeger v2.23 — Frequently Asked Questions](https://www.jaegertracing.io/docs/2.23/faq/)
- [Jaeger v2.23 — Features and Topology Graphs](https://www.jaegertracing.io/docs/2.23/features/)
- [Jaeger v2.23 — APIs and DependencyReader](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger Spark Dependencies — README and Job Design](https://github.com/jaegertracing/spark-dependencies)
- [Jaeger Analytics — Streaming Analytics Project](https://github.com/jaegertracing/jaeger-analytics)
