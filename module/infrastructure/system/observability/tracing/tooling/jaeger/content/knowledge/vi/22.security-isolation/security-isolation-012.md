# Retention, archive, sao lưu và yêu cầu bảo vệ dữ liệu xuyên vòng đời

Bài học này thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, tập trung vào Jaeger v2 như backend truy vết phân tán tiếp nhận trace qua OpenTelemetry/OTLP, xử lý pipeline, lưu trữ và truy vấn. Khi đưa Jaeger vào vận hành, việc nhận trace thành công mới chỉ là đầu hành trình. Đội vận hành còn phải quyết định dữ liệu được giữ bao lâu, trace nào cần lưu lâu hơn, cách khôi phục khi backend gặp sự cố và cách bảo vệ dữ liệu nhạy cảm từ lúc thu thập đến khi xóa.

## 1. Vòng đời dữ liệu trace

Một trace thường đi qua nhiều giai đoạn: ứng dụng tạo span, SDK hoặc Collector gửi dữ liệu, pipeline xử lý, backend lưu trữ, người dùng truy vấn, một số trace được lưu riêng để phục vụ điều tra, dữ liệu được sao lưu và cuối cùng hết hạn hoặc bị xóa theo chính sách.

~~~mermaid
flowchart TD
    A["Ứng dụng và OpenTelemetry SDK"]
    B["OTLP Receiver"]
    C["Processor: lọc, chuẩn hóa, che dữ liệu nhạy cảm"]
    D["Primary storage"]
    E["Jaeger Query API / UI"]
    F["Archive storage"]
    G["Backup repository"]
    H["Khôi phục có kiểm soát"]
    X["Hết hạn và xóa theo chính sách"]

    A --> B
    B --> C
    C --> D
    D --> E
    E -->|"Người dùng chủ động lưu trace"| F
    D -->|"Snapshot / backup định kỳ"| G
    F -->|"Backup định kỳ"| G
    G --> H
    D -->|"TTL / lifecycle policy"| X
    F -->|"Archive retention"| X
~~~

Ba khái niệm cần được phân biệt ngay từ đầu:

- **Retention (thời hạn lưu giữ)** quy định dữ liệu còn được truy vấn trong hệ thống chính bao lâu trước khi hết hạn hoặc bị xóa.
- **Archive (lưu trữ trace được chọn)** giữ một số trace quan trọng lâu hơn để điều tra sự cố, so sánh hiệu năng hoặc làm bằng chứng kỹ thuật.
- **Backup (bản sao phục hồi)** tạo bản sao dữ liệu và cấu hình để khôi phục sau lỗi vận hành, hỏng thiết bị, xóa nhầm hoặc thảm họa.

Archive phục vụ việc truy vấn lại những trace được chọn. Backup phục vụ phục hồi hệ thống hoặc dữ liệu tại một thời điểm. Một trace có thể nằm trong archive mà chưa có bản backup phù hợp; ngược lại, một snapshot backup có thể chứa trace trong primary storage mà người dùng không hề đánh dấu archive.

## 2. Thiết kế chính sách retention

Không nên chọn thời hạn lưu trace chỉ dựa trên dung lượng ổ đĩa. Chính sách cần cân bằng giá trị chẩn đoán, chi phí, yêu cầu pháp lý, quyền riêng tư và thời gian cần thiết để điều tra sự cố.

Trước khi chọn TTL, hãy trả lời các câu hỏi sau:

1. Nhóm vận hành thường cần xem lại trace trong khoảng thời gian nào để xử lý lỗi và phân tích xu hướng?
2. Trace có chứa dữ liệu cá nhân, mã định danh khách hàng, thông tin giao dịch hoặc dữ liệu thuộc phạm vi quản lý đặc biệt không?
3. Có yêu cầu hợp đồng, quy định nội bộ hoặc pháp luật về thời hạn lưu và xóa dữ liệu không?
4. Trace nào cần được giữ lâu hơn vì liên quan đến sự cố, kiểm toán hoặc một cuộc điều tra đang diễn ra?
5. Khi cần khôi phục, tổ chức chấp nhận mất tối đa bao nhiêu dữ liệu và cần hệ thống hoạt động trở lại trong bao lâu?

Một ma trận chính sách tham khảo:

| Nhóm dữ liệu | Mục đích | Cách lưu giữ | Điều kiện kết thúc |
|---|---|---|---|
| Trace thông thường | Chẩn đoán lỗi gần thời điểm phát sinh | Primary storage với TTL ngắn, có giới hạn rõ ràng | TTL hoặc lifecycle policy hết hạn |
| Trace liên quan sự cố | Phân tích nguyên nhân, đối chiếu sau khi sửa lỗi | Chủ động lưu vào archive | Hết thời hạn điều tra hoặc legal hold |
| Trace phục vụ kiểm thử hiệu năng | So sánh trước và sau thay đổi | Archive theo chiến dịch hoặc bộ dữ liệu đã chọn | Kết thúc thời gian đánh giá |
| Dữ liệu backup | Phục hồi sau lỗi hoặc thảm họa | Snapshot hoặc bản sao độc lập, mã hóa | Hết thời hạn backup theo lịch |
| Cấu hình và metadata vận hành | Dựng lại Jaeger và backend | Backup cùng kế hoạch khôi phục | Khi hệ thống và nghĩa vụ lưu giữ kết thúc |

Các khoảng thời gian trong chính sách phải được phê duyệt theo yêu cầu thực tế. Ví dụ, giữ trace thông thường 14 ngày và giữ trace sự cố 180 ngày chỉ là một phương án minh họa, không phải mặc định bắt buộc của Jaeger.

### 2.1. Retention khác sampling

Sampling quyết định span nào được thu thập hoặc giữ lại trong pipeline. Retention quyết định dữ liệu đã ghi vào backend tồn tại bao lâu.

Hai cơ chế tác động đến hai giai đoạn khác nhau:

- Nếu sampling loại một span trước khi ghi, backend không có span đó để truy vấn hoặc archive.
- Nếu span đã được lưu nhưng TTL hết hạn, span bị loại khỏi dữ liệu có thể truy vấn theo chính sách lưu trữ.
- Tăng thời hạn retention không khôi phục được trace đã bị sampling bỏ qua.
- Tăng tỷ lệ sampling có thể làm tăng chi phí ingest và storage; tăng retention làm tăng lượng dữ liệu tích lũy theo thời gian.

Vì vậy, khi điều tra trace bị thiếu, cần kiểm tra cả sampling ở SDK/Collector, lỗi export và chính sách retention ở backend.

### 2.2. Ước lượng dung lượng

Một ước lượng ban đầu có thể dùng công thức **D_raw = V_ngày × T_lưu**.

Trong đó:

- **V_ngày** là lượng dữ liệu trace trung bình ghi vào mỗi ngày.
- **T_lưu** là số ngày retention.
- **D_raw** là dung lượng dữ liệu logic trước khi tính replica và overhead.

Dung lượng cấp phát thực tế còn phụ thuộc vào hệ số replica, kích thước index, metadata, compression, shard, compaction và mức tăng đột biến. Một hệ thống ghi 40 GB trace mỗi ngày và giữ 14 ngày có khoảng 560 GB dữ liệu logic trước khi tính các yếu tố này.

Cần đo dữ liệu thực tế trong giai đoạn tải đại diện, sau đó dự phòng tăng trưởng và đỉnh lưu lượng. Không dùng một con số trung bình duy nhất để quyết định dung lượng production.

## 3. Primary storage trong Jaeger v2

Jaeger v2 dùng extension **jaeger_storage** để khai báo các backend trace. Các thành phần ghi và đọc tham chiếu backend theo tên: **jaeger_storage_exporter** ghi span, còn **jaeger_query** đọc trace để phục vụ API và UI.

Các backend phân tán chính được tài liệu Jaeger 2.23 liệt kê là Cassandra, Elasticsearch và OpenSearch. ClickHouse được hỗ trợ ở trạng thái experimental. Jaeger cũng hỗ trợ Remote Storage API v2 qua gRPC để tích hợp backend do bên ngoài cung cấp. Memory thích hợp cho thử nghiệm; Badger là lựa chọn cục bộ cho khối lượng vừa phải và một instance, không thể scale ngang như backend phân tán.

### 3.1. Retention với Elasticsearch và OpenSearch

Với Elasticsearch, Jaeger hỗ trợ ba chiến lược quản lý index:

| Chiến lược | Cách tạo index mới | Cách xóa dữ liệu cũ |
|---|---|---|
| Time-based index | Jaeger tạo index theo ngày hoặc giờ | Chạy **jaeger-es-index-cleaner** theo lịch |
| Manual rollover | Công cụ rollover tạo index mới và chuyển alias | Lookback và index-cleaner theo lịch |
| Rollover với ILM | Elasticsearch tự rollover theo policy | ILM tự chuyển trạng thái và xóa index hết hạn |

Jaeger khuyến nghị dùng rollover kết hợp Elasticsearch Index Lifecycle Management (ILM) cho trường hợp phù hợp. Khi dùng ILM, cần tạo policy có tên **jaeger-ilm-policy**, chạy bước khởi tạo rollover để tạo template, index và alias, sau đó cấu hình Jaeger với **use_ilm: true** và **use_aliases: true**. **create_mappings** phải đặt **false** vì initializer đã tạo template.

Ví dụ phần cấu hình backend:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://elasticsearch.example.internal:9200
          use_aliases: true
          use_ilm: true
          create_mappings: false
~~~

Đoạn trên chỉ minh họa các trường liên quan đến quản lý index. Cần bổ sung TLS, thông tin xác thực, tên index và các tham số backend theo môi trường. Tạo policy ILM ở Elasticsearch trước khi chạy initializer; nếu policy chưa tồn tại, quá trình khởi tạo sẽ báo lỗi.

Một policy mẫu có thể rollover index khi đạt tuổi hoặc kích thước nhất định, chuyển index sang tier lưu trữ rẻ hơn nếu kiến trúc hỗ trợ, rồi xóa index sau thời hạn đã phê duyệt. Thời gian ở mỗi phase phải khớp chính sách dữ liệu. Không đặt thời gian xóa ngắn hơn thời gian điều tra hoặc thời gian lưu giữ bắt buộc.

Với time-based index, cần bảo đảm công cụ **jaeger-es-index-cleaner** chạy đều đặn và có cảnh báo nếu job thất bại. Nếu cleaner ngừng hoạt động, index cũ tiếp tục tích lũy dù cấu hình Jaeger vẫn chạy bình thường.

OpenSearch dùng cùng triển khai storage với Elasticsearch trong Jaeger ở nhiều phần cấu hình. Tuy nhiên, việc quản lý vòng đời index cần tuân theo cơ chế và phiên bản OpenSearch đang chạy, thường là Index State Management (ISM). Hãy kiểm tra policy ISM, trạng thái gắn policy vào index và hành vi sau restore; không sao chép nguyên policy ILM của Elasticsearch sang OpenSearch mà không chuyển đổi.

### 3.2. Retention với Cassandra

Cassandra hỗ trợ TTL cho trace và dependency data thông qua schema của Jaeger. Ví dụ sau minh họa cấu hình lưu trace 14 ngày và dependency data 30 ngày:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        cassandra:
          schema:
            create: true
            keyspace: jaeger_dc1
            datacenter: dc1
            trace_ttl: 336h
            dependencies_ttl: 720h
            compaction_window: 2h
            replication_factor: 3
~~~

Trong ví dụ:

- **trace_ttl** quy định thời gian sống của dữ liệu trace.
- **dependencies_ttl** quy định thời gian sống của dữ liệu dependency đã được tổng hợp.
- **compaction_window** ảnh hưởng đến cách Cassandra tổ chức compaction theo cửa sổ thời gian.
- **replication_factor** phải phù hợp với topology và yêu cầu sẵn sàng của keyspace.
- **schema.create** cho phép Jaeger tự tạo schema khi khởi động; môi trường production có thể quản lý schema theo quy trình riêng.

Các giá trị 336h và 720h chỉ là ví dụ. Cần phối hợp với nhóm quản trị Cassandra để xác định TTL, replication strategy, compaction và khả năng phục hồi. TTL làm dữ liệu hết hạn về mặt logic; việc giải phóng dung lượng vật lý còn phụ thuộc vào quá trình compaction và xử lý tombstone của Cassandra.

### 3.3. Memory và Badger không thay thế chính sách backup

Memory backend giữ dữ liệu trong bộ nhớ tiến trình và giới hạn theo số trace. Pod hoặc tiến trình khởi động lại sẽ làm mất dữ liệu. Đây là lựa chọn cho demo, kiểm thử hoặc môi trường tạm thời.

Badger lưu trên đĩa cục bộ và có thể dùng cho khối lượng vừa phải, nhưng kiến trúc một instance giới hạn khả năng scale ngang và độ sẵn sàng. Nếu dùng Badger, cần thiết kế persistent volume, backup nhất quán và quy trình khôi phục cho dữ liệu trên đĩa.

Không xem replica của database là backup. Replica giúp chịu lỗi node trong một số tình huống, nhưng thao tác xóa nhầm hoặc lỗi logic có thể được nhân bản sang mọi replica.

## 4. Archive: giữ lại trace quan trọng

Jaeger hỗ trợ hai vai trò lưu trace: **primary** và **archive**. Primary là nơi nhận toàn bộ trace ingest và thường có retention tương đối ngắn. Archive dùng để giữ một số trace lâu hơn, ví dụ trace gắn với incident hoặc một nhiệm vụ phân tích hiệu năng trong tương lai.

Archive không tự động nhận tất cả trace từ primary. Người dùng phải chủ động thực hiện thao tác lưu trace từ Jaeger UI. Vì vậy, archive có thể có thời hạn dài hơn nhiều, thậm chí không đặt TTL tự động nếu chính sách tổ chức cho phép.

### 4.1. Khai báo archive backend

Có thể dùng hai backend khác loại. Ví dụ primary lưu ở Elasticsearch còn archive lưu ở một cụm Elasticsearch riêng:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://es-primary.example.internal:9200
      archive:
        elasticsearch:
          server_urls:
            - https://es-archive.example.internal:9200

  jaeger_query:
    storage:
      traces: primary
      traces_archive: archive

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Đây là ví dụ rút gọn về cách tham chiếu backend. Cần thêm cấu hình TLS, xác thực, index, tài nguyên và chính sách retention cho từng backend theo môi trường. Tên backend trong **jaeger_query.storage.traces** và **jaeger_query.storage.traces_archive** phải trùng với tên đã khai báo trong **jaeger_storage.backends**.

Có thể dùng cùng một loại backend cho primary và archive nhưng tách index, cụm hoặc tài khoản quản trị. Cũng có thể chọn hai loại backend khác nhau nếu phù hợp với yêu cầu truy vấn, chi phí và thời hạn lưu.

### 4.2. Quy trình lưu trace vào archive

Khi phát hiện trace cần giữ lại:

1. Mở trace trong Jaeger UI và xác nhận đúng trace ID, service, thời gian, span và bối cảnh incident.
2. Kiểm tra trace có chứa dữ liệu nhạy cảm hoặc thông tin không được phép lưu dài hạn không.
3. Sử dụng thao tác lưu/archive trace được cung cấp trong UI.
4. Ghi lại lý do lưu, mã incident, người chịu trách nhiệm và thời điểm cần xem xét lại.
5. Mở lại trace từ archive để xác nhận có thể truy vấn.
6. Khi hết nhu cầu, thực hiện xóa theo quy trình được phê duyệt và retention của archive backend.

Không dùng archive làm kho lưu toàn bộ trace vô thời hạn. Việc chọn trace phải có tiêu chí, chủ sở hữu và thời hạn xem xét. Nếu tổ chức cần lưu một bộ dữ liệu lớn cho mục đích pháp lý hoặc phân tích dài hạn, cần thiết kế kho lưu trữ riêng và quy trình quản trị tương ứng.

## 5. Backup và khôi phục

Backup phải bao phủ dữ liệu trace, dữ liệu archive và cấu hình cần thiết để hệ thống đọc được dữ liệu sau khi phục hồi. Một bản snapshot chỉ chứa index mà thiếu template, alias hoặc policy có thể khiến Jaeger không truy vấn được như trước khi sự cố.

### 5.1. Những thành phần cần backup

| Thành phần | Nội dung cần bảo vệ | Vì sao cần |
|---|---|---|
| Primary trace storage | Index, table, keyspace hoặc dữ liệu backend | Khôi phục trace được ingest |
| Archive storage | Dữ liệu trace đã lưu thủ công | Khôi phục trace liên quan incident |
| Metadata và schema | Index template, alias, schema, shard/replica settings | Giúp backend đọc và ghi dữ liệu đúng cấu trúc |
| Lifecycle policy | ILM/ISM policy, rollover và retention config | Tiếp tục áp dụng chính sách sau restore |
| Jaeger configuration | File YAML, Helm values, manifest và phiên bản image | Dựng lại pipeline và kết nối storage |
| Secrets và certificates | Thông tin xác thực, CA, client certificate, key | Khôi phục kết nối an toàn |
| Hạ tầng phụ trợ | Kafka topic/config, DNS, network policy, RBAC và tài nguyên cần thiết | Khôi phục luồng ingest và quyền truy cập |

Secrets và private key phải được backup bằng cơ chế mã hóa và phân quyền riêng. Không lưu bản rõ trong repository, log, ticket hoặc cùng nơi với file cấu hình công khai.

### 5.2. Backup Elasticsearch và OpenSearch

Với Elasticsearch, dùng Snapshot and Restore API và một snapshot repository được hỗ trợ, chẳng hạn object storage. Snapshot có thể lưu index/data stream cùng cluster state, template, ingest pipeline và ILM policy tùy phạm vi snapshot. Cần backup riêng các thành phần không nằm trong snapshot như file cấu hình node, thông tin xác thực, chứng chỉ, thông tin đăng ký snapshot repository và cấu hình hạ tầng.

Không sao chép thư mục data của từng node Elasticsearch để thay thế snapshot. Đây không phải phương pháp backup nhất quán được hỗ trợ. Hãy dùng cơ chế snapshot của chính backend.

Với OpenSearch, dùng Snapshot API và lưu repository ngoài cụm. Nếu dùng ISM, bảo đảm policy và trạng thái quản lý index được backup. Khi restore, OpenSearch yêu cầu khôi phục các index được quản lý trước rồi mới khôi phục index cấu hình ISM **.opendistro-ism-config** để policy có thể khớp lại với index theo tên và thời điểm tạo.

Các câu lệnh sau minh họa cách kiểm tra snapshot repository và danh sách snapshot trong Elasticsearch:

~~~http
GET _snapshot
GET _snapshot/jaeger-backup/_all
GET _cat/indices/jaeger-*?v
~~~

Tên **jaeger-backup** là ví dụ; repository phải được đăng ký và kiểm tra trước khi chạy. Không đưa thông tin xác thực thật vào ví dụ hoặc script vận hành được lưu trong repository.

### 5.3. Backup Cassandra

Với Cassandra, kế hoạch backup cần bao gồm snapshot của keyspace Jaeger, schema, metadata cần thiết và các phần incremental backup nếu tổ chức sử dụng. Thực hiện theo quy trình nhất quán trên cụm và theo hướng dẫn phiên bản Cassandra đang vận hành. Cần kiểm tra dung lượng snapshot, vị trí lưu bản sao, quyền truy cập và khả năng phục hồi khi mất node hoặc mất cả cụm.

Snapshot nội bộ trên cùng cụm không đủ bảo vệ trước sự cố mất toàn bộ cluster hoặc vùng lưu trữ. Hãy sao chép backup sang miền lỗi độc lập, ví dụ object storage hoặc tài khoản hạ tầng riêng. Bảo vệ cả dữ liệu trace và schema; chỉ có SSTable mà thiếu schema hoặc thông tin keyspace có thể làm quy trình restore khó khăn.

### 5.4. Backup Kafka khi dùng kiến trúc buffer

Trong kiến trúc Jaeger có Kafka, Collector ghi span vào Kafka và Ingester đọc từ Kafka để ghi vào storage. Kafka là hàng đợi bền vững giúp hấp thụ gián đoạn tạm thời giữa ingest và storage, đồng thời cho phép phát lại dữ liệu trong khoảng thời gian còn giữ trên topic.

Kafka không phải archive trace và cũng không thay thế backup của storage. Cần xác định retention của topic, replication factor, chính sách broker, vị trí offset và quy trình phục hồi. Nếu sự cố vượt quá thời gian Kafka giữ message, bản sao trace trong primary storage hoặc backup vẫn là thành phần quan trọng để phục hồi lịch sử.

## 6. Khôi phục và kiểm chứng backup

Một job backup kết thúc thành công chỉ chứng minh thao tác tạo bản sao đã chạy. Nó không chứng minh dữ liệu có thể phục hồi hoặc Jaeger có thể đọc dữ liệu sau restore.

Mỗi kế hoạch backup cần xác định:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ truy vấn hoặc ingest.
- Phạm vi dữ liệu: primary, archive, schema, metadata, cấu hình và thành phần phụ trợ.
- Chủ sở hữu, lịch backup, thời hạn giữ backup và cách cảnh báo khi job thất bại.
- Người có quyền thực hiện restore và quy trình phê duyệt khi thao tác trên production.

Quy trình diễn tập khôi phục nên thực hiện trong môi trường cô lập:

1. Chọn một snapshot theo RPO yêu cầu và xác nhận snapshot repository truy cập được.
2. Chuẩn bị backend phục hồi tương thích với phiên bản và schema của dữ liệu.
3. Khôi phục index hoặc keyspace, metadata, alias, template và lifecycle policy theo đúng thứ tự của backend.
4. Khôi phục Jaeger configuration, secrets và certificates từ kho an toàn.
5. Khởi động Jaeger query và kiểm tra kết nối đến storage.
6. Truy vấn một tập trace ID đã biết; đối chiếu service, thời gian, số span, quan hệ parent-child và các thuộc tính quan trọng.
7. Gửi một trace thử mới nếu đang kiểm tra cả ingest; xác nhận trace xuất hiện và có thể truy vấn.
8. Ghi nhận thời gian thực tế, dữ liệu bị thiếu, lỗi cấu hình và các bước cần cải thiện.

Nếu chỉ kiểm tra snapshot tồn tại mà không diễn tập restore, tổ chức chưa có bằng chứng rằng có thể phục hồi sau thảm họa.

## 7. Bảo vệ dữ liệu trong suốt vòng đời

Trace thường chứa nhiều ngữ cảnh hơn log thông thường: URL, thuộc tính request, truy vấn database, định danh người dùng, tenant, tên dịch vụ và thông tin lỗi. Một số thuộc tính có thể vô tình mang token, cookie, email, số tài khoản hoặc nội dung nghiệp vụ. Khi dữ liệu đã được ghi vào storage, backup và archive, việc xóa sạch trên mọi bản sao trở nên phức tạp hơn nhiều.

### 7.1. Giảm thiểu và che dữ liệu ngay từ đầu

Nguyên tắc tốt nhất là không thu thập dữ liệu nhạy cảm nếu không cần cho việc chẩn đoán. Tránh ghi toàn bộ request/response body, header xác thực, cookie, mật khẩu, access token hoặc câu SQL có chứa dữ liệu người dùng.

Có thể dùng Attributes Processor của OpenTelemetry Collector trong pipeline để loại bỏ thuộc tính không được phép lưu. Ví dụ:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.statement
        action: delete

  batch: {}

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [jaeger_storage_exporter]
~~~

Ví dụ cần được điều chỉnh theo tên thuộc tính thực tế do SDK và ứng dụng phát ra. Phải kiểm tra cả span attributes, resource attributes và span events; một trường nhạy cảm có thể xuất hiện ở nhiều vị trí hoặc dưới tên khác nhau. Không coi một bộ quy tắc xóa thuộc tính là bằng chứng rằng mọi dữ liệu nhạy cảm đã được loại bỏ.

### 7.2. Bảo vệ đường truyền và backend

- Bật TLS cho OTLP endpoint và kết nối từ Jaeger đến Elasticsearch, OpenSearch hoặc Cassandra.
- Dùng Secret hoặc hệ thống quản lý secret để cung cấp mật khẩu, API key và chứng chỉ; giới hạn quyền đọc secret cho đúng workload.
- Bật mã hóa at rest ở backend và ở snapshot repository/object storage; quản lý khóa qua KMS hoặc hệ thống tương đương.
- Giới hạn network policy để chỉ ứng dụng hoặc Collector được phép gửi OTLP, và chỉ Jaeger được phép truy cập backend theo đúng cổng.
- Đặt Jaeger UI sau gateway hoặc reverse proxy có xác thực; phân quyền người dùng theo vai trò và nhu cầu truy vấn.
- Dùng tài khoản backend quyền tối thiểu. Tách quyền ghi của collector, quyền đọc của query service và quyền quản trị của operator khi backend hỗ trợ.
- Ghi nhận hoạt động quản trị, truy cập backup và thao tác restore để phục vụ điều tra.

Jaeger UI không nên được công bố trực tiếp ra Internet nếu chưa có lớp xác thực và kiểm soát truy cập phù hợp. TLS bảo vệ đường truyền nhưng không thay thế authorization.

### 7.3. Cách ly dữ liệu theo môi trường và tenant

Khi nhiều nhóm hoặc tenant dùng chung nền tảng tracing, cần xác định ranh giới dữ liệu rõ ràng. Các lựa chọn có thể gồm tách backend, tách index/keyspace, tách namespace và workload, hoặc dùng cơ chế tenant của lớp gateway và storage nếu kiến trúc hỗ trợ.

Không giả định việc thêm thuộc tính **tenant.id** vào span tự động tạo cách ly dữ liệu. Nếu backend không áp dụng authorization theo tenant, người dùng có thể truy vấn dữ liệu của nhóm khác dù trace mang nhãn tenant. Cần kiểm thử bằng tài khoản ở từng vai trò và xác nhận truy vấn không thể vượt ranh giới được thiết kế.

### 7.4. Xóa dữ liệu và legal hold

Khi trace hết hạn, cần bảo đảm chính sách xóa bao phủ:

- Primary storage và archive storage.
- Index, table hoặc keyspace tương ứng.
- Snapshot và bản backup theo lịch.
- Bản sao được xuất sang hệ thống phân tích hoặc kho dữ liệu khác.
- Cache, bản sao kiểm thử và dữ liệu tạm được tạo trong quá trình điều tra.

Nếu có yêu cầu legal hold, phải có cơ chế tạm dừng xóa đối với đúng tập dữ liệu được chỉ định và ghi nhận người phê duyệt, lý do, phạm vi cùng thời điểm kết thúc. Không dừng toàn bộ lifecycle policy chỉ vì một trace cần giữ lâu hơn.

Backup bất biến hoặc snapshot không thể chỉnh sửa có thể tiếp tục chứa dữ liệu đã bị xóa khỏi primary cho đến khi bản backup hết thời hạn. Chính sách phải quy định cách xử lý yêu cầu xóa trong backup, chẳng hạn hạn chế quyền truy cập, đánh dấu bản backup hết hiệu lực và bảo đảm dữ liệu không quay lại hệ thống khi restore. Sau khi khôi phục, phải áp dụng lại các yêu cầu xóa và legal hold còn hiệu lực.

## 8. Theo dõi và vận hành chính sách

Retention và backup là quy trình vận hành liên tục, cần có chỉ số và cảnh báo. Một số kiểm tra hữu ích:

| Hạng mục | Dấu hiệu cần theo dõi | Hành động khi bất thường |
|---|---|---|
| Dung lượng primary | Dung lượng index/keyspace, tốc độ tăng theo ngày | Rà soát ingest, sampling, shard và TTL |
| Retention | Tuổi index cũ nhất, trạng thái ILM/ISM, lần chạy cleaner cuối | Sửa policy hoặc khôi phục job quản lý index |
| Cassandra TTL | Cấu hình TTL và tốc độ compaction/tombstone | Kiểm tra schema, compaction và tải cụm |
| Archive | Số trace được lưu, tuổi trace cũ nhất, dung lượng archive | Rà soát tiêu chí lưu và thời hạn |
| Backup | Thời điểm snapshot mới nhất, trạng thái job, kích thước và lỗi | Điều tra job, repository và quyền truy cập |
| Restore drill | RPO/RTO thực tế và tỷ lệ truy vấn thành công | Cập nhật runbook và lịch diễn tập |
| Bảo mật | TLS, quyền truy cập, secret rotation và audit log | Thu hồi credential hoặc điều chỉnh policy |

Nên có dashboard hoặc báo cáo định kỳ thể hiện thời điểm backup gần nhất, thời điểm restore test gần nhất, tuổi dữ liệu cũ nhất, dung lượng archive và trạng thái lifecycle policy. Cảnh báo cần hướng đến người chịu trách nhiệm, có mức độ ưu tiên và hướng xử lý rõ ràng.

## 9. Tình huống thực hành

Một hệ thống thương mại điện tử ghi trung bình 40 GB trace mỗi ngày. Đội vận hành muốn truy vấn trace thông thường trong 14 ngày, giữ trace gắn với sự cố tối đa 180 ngày và có thể phục hồi hệ thống sau khi mất cụm storage.

Một thiết kế có thể gồm:

1. Jaeger Collector ghi trace vào primary Elasticsearch hoặc OpenSearch.
2. ILM/ISM quản lý rollover và xóa dữ liệu primary sau 14 ngày.
3. Khi một trace liên quan sự cố, người phụ trách lưu trace đó vào archive và gắn mã incident trong hệ thống quản lý sự cố.
4. Archive có policy lưu 180 ngày, sau đó xóa nếu không có legal hold.
5. Backend tạo snapshot định kỳ và lưu bản sao ở object storage tách biệt với cụm production.
6. Jaeger config, ILM/ISM policy, index template, secrets và manifest được backup riêng theo quy trình an toàn.
7. Nhóm vận hành diễn tập restore, truy vấn trace ID đã biết và đo RPO/RTO thực tế.

Dung lượng logic của primary trong ví dụ là khoảng 560 GB trước replica và overhead (40 GB/ngày × 14 ngày). Dung lượng archive phụ thuộc vào số trace được chọn và kích thước từng trace; không nên giả định archive luôn nhỏ nếu không có giới hạn và quy trình xem xét.

Nếu trace bị mất sau một lần deploy, nhóm cần xác định mất ở đâu: SDK không gửi do sampling, Collector không export, backend từ chối ghi, lifecycle policy xóa sớm, hay backup chưa đủ mới. Việc phân biệt từng lớp giúp chọn đúng biện pháp phục hồi và tránh kéo dài retention một cách không cần thiết.

## 10. Checklist trước khi đưa vào production

- [ ] Có chính sách retention được phê duyệt cho primary, archive và backup.
- [ ] TTL hoặc ILM/ISM được cấu hình, kiểm tra và cảnh báo khi không chạy.
- [ ] Archive backend được khai báo riêng và người dùng biết trace phải được lưu chủ động.
- [ ] Dữ liệu nhạy cảm được giảm thiểu hoặc loại bỏ trước khi ghi storage.
- [ ] OTLP và kết nối đến backend dùng TLS; secrets được quản lý an toàn.
- [ ] Jaeger UI và backend có xác thực, authorization và network isolation phù hợp.
- [ ] Backup bao phủ trace, archive, schema, metadata, lifecycle policy và cấu hình cần phục hồi.
- [ ] Bản backup được lưu ngoài miền lỗi production và có thời hạn riêng.
- [ ] Đã diễn tập restore trong môi trường cô lập, đo RPO/RTO và kiểm tra trace thực tế.
- [ ] Quy trình xóa dữ liệu, legal hold và xử lý dữ liệu trong backup được ghi rõ.
- [ ] Có người chịu trách nhiệm cho retention, archive, backup, restore và rà soát quyền truy cập.

## Tài liệu tham khảo

- [Jaeger 2.23 — Storage Backends và Archive Storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger 2.23 — Elasticsearch: Index Management và ILM](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/)
- [Jaeger 2.23 — Cassandra TTL và Schema](https://www.jaegertracing.io/docs/2.23/storage/cassandra/)
- [Jaeger 2.23 — OpenSearch Storage](https://www.jaegertracing.io/docs/2.23/storage/opensearch/)
- [Jaeger 2.23 — Architecture và Kafka Buffer](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — Configuration và Storage Extension](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Snapshot and Restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [OpenSearch — Snapshot and Restore](https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/snapshot-restore/)
- [OpenSearch — Restoring ISM from a Snapshot](https://docs.opensearch.org/latest/im-plugin/ism/restore/)