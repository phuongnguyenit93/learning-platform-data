# OpenSearch và Elasticsearch cho lưu trữ phân tán cùng tìm kiếm

Jaeger cần một backend lưu trữ có thể ghi nhận lượng lớn span, giữ dữ liệu theo thời hạn và trả kết quả tìm kiếm theo service, operation, thời gian hoặc thuộc tính. OpenSearch và Elasticsearch là hai hệ thống tìm kiếm phân tán thường được dùng làm storage backend cho Jaeger. Chúng lưu trace dưới dạng document trong index, phân phối dữ liệu qua shard và replica, đồng thời cung cấp cơ chế tìm kiếm cùng quản lý vòng đời dữ liệu.

Trong Jaeger v2, trace được tiếp nhận qua OpenTelemetry/OTLP, đi qua Collector pipeline rồi được ghi vào storage thông qua exporter. Thành phần Query đọc trace từ cùng backend để phục vụ tìm kiếm và xem chi tiết. Vì vậy, cấu hình storage phải nhất quán giữa đường ghi và đường đọc. Bài viết trình bày kiến trúc OpenSearch/Elasticsearch, cách kết nối Jaeger v2, cách tổ chức index, shard, replica, quản lý retention, bảo mật, tối ưu truy vấn và xử lý lỗi thường gặp.

## 1. Vai trò của OpenSearch và Elasticsearch trong Jaeger

OpenSearch và Elasticsearch là các hệ thống lưu trữ và tìm kiếm document phân tán. Jaeger chuyển dữ liệu trace thành các document theo schema storage của backend. Những document này được ghi vào index theo quy tắc của phiên bản storage plugin, sau đó Query service tìm kiếm và tải trace theo trace ID.

Luồng dữ liệu tổng quát:

```mermaid
flowchart LR
    A["Ứng dụng / OpenTelemetry SDK"] --> B["OTLP receiver"]
    B --> C["Jaeger v2 Collector pipeline"]
    C --> D["Jaeger storage exporter"]
    D --> E["OpenSearch / Elasticsearch"]
    E --> F["Jaeger Query"]
    F --> G["Jaeger UI"]
```

Backend tìm kiếm đảm nhiệm nhiều chức năng:

- Nhận document trace từ exporter và lưu vào index.
- Phân phối index qua nhiều shard để mở rộng khả năng lưu trữ và truy vấn.
- Dùng replica để tăng khả năng chịu lỗi và phục vụ đọc.
- Tìm trace theo service, operation, thời gian và các thuộc tính được hỗ trợ.
- Trả toàn bộ trace theo trace ID để Jaeger hiển thị cây span.
- Áp dụng retention hoặc lifecycle policy để xóa dữ liệu cũ.

Jaeger vẫn quản lý mô hình trace, span, service và quan hệ cha-con. OpenSearch/Elasticsearch cung cấp cơ chế lưu trữ và tìm kiếm document. Không nên xem backend này là một Jaeger UI khác hoặc kỳ vọng nó tự hiểu mọi khái niệm trace nếu document không được ghi theo schema Jaeger.

## 2. OpenSearch và Elasticsearch: điểm chung và khác biệt

Hai hệ thống có kiến trúc document, index, shard, replica và API tìm kiếm tương tự nhau. Tuy nhiên, chúng là hai sản phẩm riêng với chu kỳ phát hành, giấy phép, plugin, tính năng bảo mật và ma trận tương thích khác nhau.

| Khía cạnh | OpenSearch | Elasticsearch |
|---|---|---|
| Nguồn gốc | Dự án mã nguồn mở bắt nguồn từ nhánh Elasticsearch 7.10.2 và Kibana 7.10.2 | Sản phẩm do Elastic phát triển |
| API | Tương thích với nhiều API Elasticsearch, tùy phiên bản | API riêng theo phiên bản Elastic |
| Giao diện quản trị | OpenSearch Dashboards | Kibana |
| Bảo mật | OpenSearch Security plugin thường được tích hợp trong distribution | Tính năng bảo mật phụ thuộc phiên bản và gói triển khai |
| Lifecycle | Index State Management (ISM) | Index Lifecycle Management (ILM) |
| Tương thích Jaeger | Phụ thuộc phiên bản storage plugin và OpenSearch | Phụ thuộc phiên bản storage plugin và Elasticsearch |

Không nên suy luận rằng mọi phiên bản OpenSearch đều tương thích hoàn toàn với mọi phiên bản Elasticsearch hoặc Jaeger. Một số API và kiểu mapping có thể khác nhau; tính năng mới của một sản phẩm cũng không nhất thiết xuất hiện trong sản phẩm kia. Trước khi nâng cấp, cần kiểm tra ma trận tương thích của Jaeger storage plugin, phiên bản backend và client library được đóng gói trong bản Jaeger v2.

Chọn một backend theo tiêu chuẩn vận hành hiện có của tổ chức, khả năng quản trị, chính sách bảo mật, hỗ trợ nền tảng và chi phí. Tránh đổi backend chỉ dựa trên tên API tương tự; hãy thử nghiệm ghi, tìm kiếm, retention và phục hồi dữ liệu trên phiên bản dự kiến chạy production.

## 3. Index và document trace

Trong backend tìm kiếm, index là đơn vị tổ chức document. Jaeger storage plugin quyết định cách tạo index, tên index, mapping và cách phân phối dữ liệu theo thời gian. Tùy phiên bản và cấu hình, dữ liệu trace, service và operation có thể được lưu trong các nhóm index riêng.

Một document thường chứa thông tin để tìm kiếm hoặc tái dựng trace, chẳng hạn:

- Trace ID và các định danh liên quan.
- Service name và operation name.
- Thời điểm bắt đầu, thời lượng.
- Span kind, status và parent relationship.
- Resource attributes, span attributes, events và links theo schema backend.
- Các trường phụ trợ cho truy vấn service/operation hoặc lọc trace.

Mapping xác định kiểu dữ liệu và cách index từng trường. Ví dụ, timestamp cần kiểu thời gian để lọc theo khoảng; duration cần kiểu số để so sánh; service name thường cần trường keyword để tìm chính xác và tổng hợp; nội dung văn bản có thể cần kiểu text nếu có nhu cầu tìm kiếm toàn văn.

Không nên tự tạo mapping cho các index Jaeger bằng tay nếu storage plugin đã quản lý schema. Mapping sai có thể làm exporter ghi thất bại hoặc Query không tìm thấy dữ liệu. Khi cần thêm thuộc tính tùy chỉnh, hãy kiểm tra cách plugin lưu attributes và kiểu dữ liệu mà backend hỗ trợ. Tránh gửi cùng một key lúc là chuỗi, lúc là số hoặc object vì xung đột mapping có thể khiến document bị từ chối.

## 4. Shard và replica trong lưu trữ phân tán

Index được chia thành primary shard. Mỗi shard là một phần dữ liệu có thể được phân phối tới node khác nhau trong cluster. Replica shard là bản sao của primary shard, giúp cluster tiếp tục phục vụ đọc và duy trì khả năng sẵn sàng khi node gặp sự cố.

```mermaid
flowchart TB
    I["Index Jaeger"] --> P1["Primary shard 0"]
    I --> P2["Primary shard 1"]
    I --> P3["Primary shard 2"]
    P1 --> R1["Replica shard 0"]
    P2 --> R2["Replica shard 1"]
    P3 --> R3["Replica shard 2"]
    P1 --> N1["Node A"]
    P2 --> N2["Node B"]
    P3 --> N3["Node C"]
```

Số primary shard ảnh hưởng đến phân phối dữ liệu, mức song song của truy vấn và chi phí quản lý cluster. Quá ít shard có thể làm một shard quá lớn và giới hạn khả năng mở rộng. Quá nhiều shard làm tăng overhead bộ nhớ, file descriptor, metadata và công việc quản trị. Không có một số shard tối ưu cho mọi workload.

Replica giúp tăng khả năng chịu lỗi và có thể phân phối truy vấn đọc. Replica không thay thế backup: xóa nhầm index hoặc ghi sai dữ liệu có thể được nhân bản sang replica. Cần snapshot repository và quy trình phục hồi độc lập.

Trong production, cần bố trí replica trên node hoặc availability zone khác với primary tương ứng. Nếu cluster chỉ có một node, replica có thể ở trạng thái unassigned; điều đó không nhất thiết làm mất dữ liệu primary nhưng giảm khả năng chịu lỗi. Số replica cần dựa trên yêu cầu availability, số node và chi phí lưu trữ.

## 5. Ước lượng dung lượng và tăng trưởng index

Dung lượng storage phụ thuộc vào số trace, số span mỗi trace, kích thước attributes/events, thời gian retention và hệ số overhead của index. Một trace nhiều span hoặc chứa nhiều chuỗi dài có thể lớn hơn đáng kể so với trace đơn giản.

Có thể ước lượng sơ bộ:

```text
Dung lượng lưu trữ ≈ số span mỗi ngày × kích thước trung bình mỗi span
                    × số ngày retention × hệ số overhead
```

Đây chỉ là mô hình dự toán. Kích thước document thực tế phụ thuộc mapping, compression, segment, replica và cách Jaeger storage plugin tổ chức index. Cần đo dữ liệu trong môi trường thử nghiệm hoặc từ cluster hiện tại để hiệu chỉnh.

Ví dụ, nếu hệ thống nhận 8 triệu span/ngày, kích thước trung bình sau index hóa là 1,5 KB/span và retention 7 ngày, dữ liệu primary thô ước tính khoảng 84 GB trước overhead, replica và dung lượng dự phòng. Nếu có một replica, dung lượng lưu vật lý có thể gần gấp đôi phần primary, chưa tính segment merge, metadata và snapshot.

Không cấp phát disk sát mức dự toán. Cluster cần khoảng trống cho segment merge, relocation shard, recovery và burst ghi. Theo dõi disk watermark của backend và cảnh báo trước khi cluster chạm ngưỡng read-only hoặc không thể cấp phát shard mới.

## 6. Kết nối Jaeger v2 tới OpenSearch hoặc Elasticsearch

Jaeger v2 sử dụng cấu hình dựa trên OpenTelemetry Collector, nhưng storage extension và exporter cụ thể phải có trong bản distribution đang triển khai. Với cấu hình Jaeger storage kiểu Elasticsearch, phần khai báo thường đặt backend trong extension `jaeger_storage`, sau đó tham chiếu cùng tên backend từ storage exporter và Query extension.

Ví dụ minh họa cấu trúc cấu hình:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary_store:
        elasticsearch:
          server_urls:
            - https://search.example.internal:9200
          index_prefix: jaeger
          username: <from-secret>
          password: <from-secret>

  jaeger_query:
    storage:
      traces: primary_store

exporters:
  jaeger_storage_exporter:
    trace_storage: primary_store

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là ví dụ cấu trúc để giải thích mối liên hệ giữa backend, exporter và Query; trường cấu hình chính xác có thể thay đổi theo phiên bản Jaeger v2 và storage component được đóng gói. Hãy xác nhận schema của bản Jaeger đang chạy trước khi áp dụng, đặc biệt với các trường TLS, authentication, index template, timeout và bulk queue.

Điểm quan trọng là exporter ghi và Query đọc phải tham chiếu cùng backend logic. Nếu exporter ghi vào `primary_store` nhưng Query đọc một backend khác, dữ liệu có thể được ghi thành công nhưng không xuất hiện trong Jaeger UI.

Với OpenSearch, storage component có thể dùng cấu hình tương thích Elasticsearch của Jaeger nếu phiên bản plugin hỗ trợ OpenSearch đang triển khai. Không đổi tên component hoặc giả định có block `opensearch` riêng nếu schema của bản build không khai báo. Hãy kiểm tra tài liệu và ma trận tương thích của đúng phiên bản trước khi triển khai.

## 7. Cấu hình endpoint, TLS và xác thực

Trong production, endpoint backend nên dùng HTTPS và xác thực danh tính. Tài khoản mà Jaeger sử dụng chỉ nên có quyền cần thiết để tạo, ghi, đọc và quản lý các index mà Jaeger sở hữu. Không dùng tài khoản administrator hoặc superuser cho tiến trình ứng dụng.

Các thông tin cần cấu hình và kiểm tra:

- URL của từng node hoặc endpoint load balancer.
- CA certificate để xác minh chứng chỉ máy chủ.
- Client certificate/key nếu dùng mutual TLS.
- Username/password hoặc cơ chế xác thực được backend hỗ trợ.
- Quyền tạo index, ghi bulk document, đọc trace và truy vấn metadata.
- Timeout, retry và giới hạn kết nối.
- Network policy, firewall và DNS giữa Jaeger với backend.

Không bật chế độ bỏ qua xác minh TLS trong production chỉ để xử lý lỗi chứng chỉ. Hãy cài CA đúng, kiểm tra hostname trong certificate và thời hạn chứng chỉ. Nếu dùng Secret trong Kubernetes, mount hoặc inject thông tin xác thực qua cơ chế secret management; không commit password vào Git hoặc ghi trực tiếp vào ConfigMap công khai.

Tách tài khoản ghi và đọc nếu kiến trúc và plugin hỗ trợ. Tài khoản ghi không cần quyền quản trị cluster; Query chỉ cần quyền đọc các index liên quan. Giới hạn quyền theo prefix index để tránh Jaeger truy cập dữ liệu của ứng dụng khác.

## 8. Retention và quản lý vòng đời index

Trace thường có tốc độ tăng nhanh và giá trị điều tra giảm theo thời gian. Cần xác định retention dựa trên yêu cầu vận hành, quy định lưu dữ liệu, chi phí và khả năng truy vấn. OpenSearch thường dùng Index State Management (ISM), còn Elasticsearch dùng Index Lifecycle Management (ILM) để tự động chuyển trạng thái hoặc xóa index theo tuổi, kích thước hay điều kiện khác.

Một vòng đời đơn giản có thể gồm:

1. **Hot:** index mới nhận ghi và phục vụ truy vấn thường xuyên.
2. **Warm:** dữ liệu ít được truy vấn hơn, có thể giảm replica hoặc chuyển sang node có chi phí thấp hơn nếu kiến trúc hỗ trợ.
3. **Cold / Archive:** dữ liệu ít truy cập, ưu tiên chi phí và dung lượng.
4. **Delete:** xóa index khi hết thời hạn retention.

Tên trạng thái và hành động cụ thể phụ thuộc backend, phiên bản và loại storage. Không phải cluster nào cũng có tier warm/cold hoặc searchable snapshot. Hãy chỉ cấu hình các hành động được hỗ trợ trong hạ tầng hiện tại.

Ví dụ minh họa một chính sách ISM cho index có prefix Jaeger:

```json
{
  "policy": {
    "description": "Retain Jaeger trace indices for 14 days",
    "default_state": "hot",
    "states": [
      {
        "name": "hot",
        "actions": [],
        "transitions": [
          {
            "state_name": "delete",
            "conditions": {
              "min_index_age": "14d"
            }
          }
        ]
      },
      {
        "name": "delete",
        "actions": [
          { "delete": {} }
        ],
        "transitions": []
      }
    ],
    "ism_template": [
      {
        "index_patterns": ["jaeger-*"],
        "priority": 100
      }
    ]
  }
}
```

Đây là ví dụ chính sách ISM của OpenSearch, không phải cấu hình dùng cho Elasticsearch ILM. Với Elasticsearch, tạo lifecycle policy và index template theo cú pháp ILM của phiên bản tương ứng. Trước khi gắn policy, kiểm tra chính xác pattern index mà Jaeger storage plugin tạo ra; nếu pattern không khớp, index sẽ không được quản lý và dữ liệu có thể vượt retention.

Không xóa index đang được ghi chỉ dựa trên tên đoán. Kiểm tra alias, rollover, index prefix và trạng thái write index. Nếu Jaeger plugin tự quản lý index theo ngày, policy cần khớp định dạng tên thực tế. Nếu plugin dùng alias hoặc template riêng, lifecycle policy phải tương thích với cách rollover của nó.

## 9. Index template, mapping và truy vấn

Index template cho phép áp dụng settings và mapping khi index mới được tạo. Đây là nơi đặt các thiết lập như số shard, số replica, refresh interval và mapping cho trường dữ liệu. Tuy nhiên, Jaeger storage plugin có thể cài đặt template riêng hoặc tạo mapping theo schema của nó. Không ghi đè template của Jaeger khi chưa hiểu tác động tới Query.

Một số nguyên tắc:

- Giữ các trường trace ID, service, operation, timestamp và duration đúng kiểu mà storage plugin mong đợi.
- Dùng kiểu keyword cho các trường cần so khớp chính xác hoặc aggregation.
- Dùng kiểu date cho timestamp và kiểu số phù hợp cho duration.
- Tránh mapping động quá rộng cho attributes tùy ý nếu nó tạo quá nhiều field.
- Kiểm tra giới hạn total fields và kích thước document.
- Chỉ index các trường thật sự cần tìm kiếm; lưu quá nhiều trường indexable làm tăng chi phí ghi và dung lượng.

Trace attributes có thể do nhiều ngôn ngữ và phiên bản instrumentation phát ra. Nếu một key lúc là string, lúc là boolean hoặc number, dynamic mapping có thể chọn kiểu từ document đầu tiên rồi từ chối document sau. Chuẩn hóa kiểu ở SDK hoặc Collector processor trước khi export. Đối với thuộc tính không cần lọc, cân nhắc cách lưu dưới dạng không index theo khả năng schema và plugin.

Jaeger Query thường tìm theo service, operation, thời gian và các tag được hỗ trợ. Việc một attribute xuất hiện trong trace detail không đảm bảo backend hỗ trợ truy vấn attribute đó. Hãy kiểm tra tài liệu storage plugin và khả năng index của trường. Khi truy vấn chậm, xác định liệu query đang dùng trường được index, có phạm vi thời gian quá rộng hay phải quét quá nhiều shard.

## 10. Tối ưu hiệu năng ghi trace

Trace exporter thường gửi document theo bulk request để giảm overhead so với ghi từng document riêng lẻ. Throughput ghi phụ thuộc kích thước batch, số connection, bulk queue, refresh interval, shard distribution và năng lực disk/CPU của cluster.

Các yếu tố cần cân nhắc:

- **Batch size:** batch quá nhỏ làm tăng số request; quá lớn tạo áp lực bộ nhớ và có thể vượt giới hạn request.
- **Concurrent bulk requests:** tăng song song có thể nâng throughput nhưng cũng làm cluster quá tải.
- **Refresh interval:** refresh thường xuyên giúp document sớm có thể tìm kiếm nhưng tăng chi phí indexing.
- **Shard count:** shard quá nhiều gây overhead; shard quá lớn làm recovery và truy vấn khó khăn.
- **Indexing pressure:** bulk queue hoặc thread pool bị đầy có thể gây reject.
- **Compression:** giảm băng thông mạng nhưng tiêu tốn CPU.
- **Replica count:** replica tăng độ bền và khả năng đọc nhưng tăng chi phí ghi và dung lượng.

Không tăng batch hoặc concurrency chỉ dựa trên một thời điểm có throughput thấp. Kiểm tra trước liệu cluster đang bị giới hạn bởi CPU, disk I/O, network, indexing pressure, queue hay shard allocation. Khi có bulk rejection, tăng số request đồng thời có thể làm tình hình xấu hơn.

Theo dõi các chỉ số của backend như indexing rate, search latency, bulk rejection, JVM/heap pressure, disk usage, shard state, segment count và recovery. Đối chiếu với metric exporter và Collector để biết lỗi xảy ra trước khi tới backend hay tại backend. Nếu Jaeger exporter có retry, theo dõi retry queue và thời gian chờ để tránh backlog kéo dài.

## 11. Tối ưu tìm kiếm và truy vấn trace

Truy vấn trace thường kết hợp điều kiện thời gian, service, operation và tags. Khoảng thời gian là một trong những yếu tố ảnh hưởng mạnh tới chi phí truy vấn vì nó quyết định số index và shard cần đọc.

Một số thực hành:

1. Chọn lookback vừa đủ với câu hỏi điều tra.
2. Chọn service và operation trước khi thêm nhiều tag.
3. Tránh truy vấn toàn bộ cluster trong thời gian dài khi không cần.
4. Dùng các thuộc tính được index và có kiểu ổn định.
5. Giới hạn số kết quả phù hợp với nhu cầu.
6. Theo dõi Query latency và backend search thread pool.
7. Đối chiếu thời gian truy vấn với số shard/index được truy cập.

Nếu một trường tag không tìm được, kiểm tra tên, kiểu dữ liệu và mapping. Nếu một truy vấn chạy chậm sau khi retention tăng, có thể có quá nhiều index hoặc shard trong khoảng thời gian. Nếu query trả về ít trace hơn dự kiến, kiểm tra sampling, giới hạn kết quả, index chưa refresh hoặc dữ liệu được ghi sang prefix khác.

Không dùng wildcard rộng hoặc truy vấn text trên toàn bộ attributes nếu backend không được thiết kế cho kiểu tìm kiếm đó. Jaeger Query nên sử dụng các trường và điều kiện được storage plugin hỗ trợ. Với yêu cầu phân tích dữ liệu phức tạp ngoài mô hình Jaeger, có thể cần pipeline analytics riêng thay vì ép trace search làm kho dữ liệu tổng hợp.

## 12. Backup, snapshot và khôi phục

Replica không phải backup. Replica bảo vệ khỏi một số lỗi node, nhưng không bảo vệ khỏi xóa index, mapping sai, thao tác phá hoại hoặc lỗi logic được nhân bản. Cần cấu hình snapshot repository ở backend và kiểm thử khôi phục định kỳ.

Một quy trình backup cần xác định:

- Index nào thuộc Jaeger và cần snapshot.
- Lịch snapshot phù hợp với RPO.
- Repository lưu snapshot và quyền truy cập.
- Mã hóa, retention và vị trí lưu bản sao.
- Cách khôi phục index vào cluster mới.
- Cách kiểm tra Query sau khi restore.

Snapshot nên được lưu ngoài failure domain của cluster chính. Nếu chỉ lưu snapshot trên cùng storage hoặc cùng vùng lỗi, sự cố hạ tầng có thể làm mất cả dữ liệu chính lẫn backup. Kiểm thử restore trên môi trường tách biệt để xác minh index, alias, template và policy có thể phục hồi đúng.

Sau khi restore, xác minh Jaeger Query đọc đúng backend và index prefix. Nếu dùng alias hoặc template, kiểm tra chúng được khôi phục cùng dữ liệu. Không thay đổi cấu hình production sang cluster restore trước khi kiểm tra quyền, TLS, mapping và khả năng truy vấn.

## 13. Vận hành trên Kubernetes

Khi OpenSearch hoặc Elasticsearch chạy trong Kubernetes, cần lưu ý persistent volume, anti-affinity, topology spread, resource requests/limits và quyền truy cập volume. Không nên chạy cluster stateful chỉ với ephemeral storage nếu cần giữ trace qua lần restart hoặc reschedule pod.

Một số điểm cần kiểm tra:

- PersistentVolumeClaim có dung lượng và storage class phù hợp.
- Pod được phân bố trên node/zone theo yêu cầu availability.
- Resource request/limit phù hợp với heap và cache của backend.
- JVM heap không chiếm toàn bộ memory limit; vẫn cần RAM cho filesystem cache và native memory.
- Service endpoint ổn định để Jaeger exporter và Query kết nối.
- NetworkPolicy cho phép kết nối đúng cổng.
- TLS certificate và secret được mount an toàn.
- Pod disruption budget và kế hoạch rolling upgrade phù hợp.
- Snapshot repository nằm ngoài vòng đời của pod và volume chính.

Jaeger và backend có thể được triển khai trong cùng cluster nhưng nên quản lý vòng đời độc lập. Backend storage thường có yêu cầu tài nguyên và quy trình upgrade riêng. Khi backend unavailable, Jaeger exporter có thể retry hoặc queue theo cấu hình, nhưng queue đầy sẽ gây mất span. Theo dõi backlog và giới hạn queue trong cả Collector lẫn storage client.

## 14. Nâng cấp và chuyển đổi giữa OpenSearch với Elasticsearch

Không nên nâng cấp backend mà không kiểm tra tương thích với Jaeger storage plugin. Thay đổi major version có thể ảnh hưởng API, mapping, authentication, TLS, template và cơ chế lifecycle. Thực hiện kiểm tra trên staging với cùng cấu hình Jaeger và dữ liệu có kích thước đại diện.

Khi chuyển từ Elasticsearch sang OpenSearch hoặc ngược lại, cần xem đây là migration dữ liệu và backend:

1. Xác định phiên bản nguồn, đích và ma trận tương thích của Jaeger.
2. Kiểm kê index, alias, template, mapping, lifecycle policy và snapshot.
3. Chọn cách chuyển dữ liệu được backend hỗ trợ, hoặc chấp nhận chỉ lưu trace mới nếu dữ liệu lịch sử không cần giữ.
4. Cấu hình Jaeger v2 exporter và Query cùng trỏ tới backend đích.
5. Kiểm thử ghi trace mới, tìm kiếm theo service/operation, tải trace theo ID và retention.
6. So sánh latency, bulk rejection, query performance và dung lượng.
7. Chuyển traffic theo kế hoạch có rollback.
8. Chỉ ngừng backend cũ sau khi đã xác nhận dữ liệu cần giữ được bảo toàn và hệ thống đích ổn định.

Không sao chép index giữa hai sản phẩm rồi mặc định mapping và metadata tương thích. Dùng công cụ migration hoặc snapshot/restore được hỗ trợ cho đúng cặp phiên bản. Nếu không thể di chuyển dữ liệu lịch sử, ghi rõ thời điểm cutover và giữ backend cũ ở chế độ chỉ đọc trong khoảng cần thiết.

## 15. Chẩn đoán lỗi lưu trữ và tìm kiếm

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Jaeger không khởi động | Storage extension hoặc cấu hình không đúng schema | Kiểm tra log khởi động và component có trong distribution |
| Exporter không kết nối được | DNS, URL, port, TLS hoặc network policy | Kiểm tra kết nối từ pod Jaeger tới endpoint |
| HTTP 401/403 | Credential sai hoặc thiếu quyền index/bulk | Kiểm tra secret và role của tài khoản Jaeger |
| Bulk request bị reject | Queue đầy, indexing pressure, mapping conflict hoặc document quá lớn | Kiểm tra backend logs, thread pool và mapping |
| Exporter ghi thành công nhưng UI không thấy trace | Query trỏ backend/prefix khác, index chưa refresh hoặc filter sai | Xác minh backend dùng chung, index và query |
| Tìm kiếm chậm | Shard quá nhiều/lớn, lookback rộng, disk/CPU quá tải | Kiểm tra search latency, shard count và query |
| Index không được xóa theo retention | Lifecycle policy không khớp index pattern hoặc policy lỗi | Kiểm tra ISM/ILM policy, alias và tên index |
| Cluster vàng/đỏ | Replica unassigned, node mất kết nối hoặc shard allocation lỗi | Kiểm tra cluster health và allocation explain |
| Disk tăng liên tục | Retention không chạy, sampling tăng hoặc volume trace tăng | Kiểm tra index age, policy và ingestion rate |
| Document bị từ chối do mapping | Cùng thuộc tính có nhiều kiểu dữ liệu | Kiểm tra mapping và chuẩn hóa attributes trước export |

Quy trình khoanh vùng nên bắt đầu từ log Jaeger exporter, sau đó kiểm tra backend endpoint và quyền truy cập, rồi xem bulk/indexing status và cuối cùng xác minh Query. Nếu exporter báo lỗi, tập trung vào đường ghi. Nếu exporter thành công nhưng UI không tìm thấy, tập trung vào backend mà Query đang đọc, index prefix, refresh và điều kiện truy vấn.

## 16. Checklist triển khai production

- Chọn phiên bản OpenSearch hoặc Elasticsearch tương thích với Jaeger storage plugin.
- Dùng cùng backend logic cho exporter ghi và Query đọc.
- Xác nhận index prefix, template, mapping và kiểu dữ liệu attributes.
- Chọn số shard và replica theo throughput, dung lượng, số node và availability.
- Dự toán dung lượng theo span/ngày, kích thước document, retention, replica và dự phòng.
- Thiết lập ISM hoặc ILM với pattern khớp index Jaeger thực tế.
- Cấu hình HTTPS, CA, xác thực và role có quyền tối thiểu.
- Dùng persistent storage và phân bố node phù hợp nếu chạy trên Kubernetes.
- Theo dõi indexing rate, bulk rejection, search latency, heap, disk watermark và shard health.
- Cấu hình snapshot repository và kiểm thử restore.
- Thử nghiệm upgrade/migration trên staging trước khi thay đổi production.
- Xác minh trace có thể ghi, tìm kiếm theo service/operation và tải chi tiết bằng trace ID.

OpenSearch và Elasticsearch cung cấp nền tảng lưu trữ document phân tán và tìm kiếm cho Jaeger, nhưng khả năng vận hành tốt phụ thuộc vào phiên bản tương thích, schema index, phân phối shard, retention và bảo mật. Trong Jaeger v2, exporter và Query cần dùng cùng backend, còn Collector pipeline phải có khả năng xử lý tải ghi mà không tạo backlog vượt giới hạn. Kết hợp sizing theo lưu lượng span, lifecycle policy, snapshot và giám sát cluster giúp lưu trace ổn định, truy vấn có hiệu năng và kiểm soát chi phí theo thời gian.
