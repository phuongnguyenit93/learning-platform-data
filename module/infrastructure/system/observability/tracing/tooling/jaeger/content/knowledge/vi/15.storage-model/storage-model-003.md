# Kho trong bộ nhớ: giới hạn dung lượng và vòng đời dữ liệu

Jaeger v2 có thể lưu trace trực tiếp trong bộ nhớ của tiến trình bằng **memory storage**. Cách này thuận tiện khi học, phát triển local, demo hoặc chạy integration test vì không cần triển khai một hệ quản trị lưu trữ riêng. Đổi lại, dữ liệu chỉ tồn tại trong RAM của tiến trình Jaeger, bị giới hạn bởi số trace cấu hình và mất khi tiến trình dừng hoặc khởi động lại.

Memory storage phù hợp với môi trường có dữ liệu tạm thời và chấp nhận mất trace. Nó không cung cấp độ bền dữ liệu, chia sẻ dữ liệu giữa các replica hoặc cam kết lưu trace trong một khoảng thời gian cố định. Khi vượt giới hạn, storage phải loại bỏ trace cũ để tiếp nhận dữ liệu mới. Vì vậy, một trace vừa được gửi thành công vẫn có thể không còn trong bộ nhớ sau khi hệ thống nhận thêm nhiều trace khác.

Điểm cần hiểu rõ là **giới hạn số trace không phải giới hạn byte chính xác và cũng không phải retention theo thời gian**. Một trace nhỏ và một trace có hàng nghìn span, nhiều event và attributes có thể tiêu thụ lượng RAM rất khác nhau. Thời gian trace còn có thể truy vấn phụ thuộc tốc độ ingest, kích thước trace và áp lực dung lượng tại thời điểm đó.

## Memory storage hoạt động như thế nào?

Trong Jaeger v2, storage được khai báo bằng Jaeger Storage Extension. Trace pipeline ghi span vào backend được đặt tên; Jaeger Query Extension tham chiếu cùng backend để đọc trace và phục vụ UI/API.

~~~mermaid
flowchart TD
    A["Ứng dụng / OpenTelemetry SDK"] -->|"OTLP"| B["Jaeger v2 receiver"]
    B --> C["Traces pipeline"]
    C --> D["Jaeger storage exporter"]
    D --> E[("Memory storage trong RAM")]
    E --> F["Jaeger Query Extension"]
    F --> G["Jaeger UI / Query API"]
    H["Giới hạn max_traces"] -. "Kiểm soát sức chứa" .-> E
    I["Process restart / crash"] -. "Xóa dữ liệu trong RAM" .-> E
~~~

Memory storage giữ trace trong bộ nhớ của tiến trình đang chạy. Query đọc dữ liệu từ chính backend đó. Nếu tiến trình khởi động lại, vùng nhớ được tạo mới và trace cũ không được phục hồi từ đĩa.

Các thuộc tính chính:

- **Process-local**: dữ liệu chỉ nằm trong bộ nhớ của process chứa memory storage.
- **Volatile**: restart, crash, OOM kill hoặc thay Pod làm mất dữ liệu.
- **Bounded**: số trace được giữ bị giới hạn bởi `max_traces`.
- **Không có replication**: các process/Pod khác nhau không tự chia sẻ cùng vùng nhớ.
- **Không có retention theo thời gian**: giới hạn dung lượng điều khiển việc giữ trace, không phải TTL bảo đảm.

## Cấu hình memory storage trong Jaeger v2

Ví dụ cấu hình Jaeger v2 dùng memory backend với giới hạn 100.000 trace:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: local_memory

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [jaeger_storage_exporter]
~~~

Trong cấu hình này:

| Thành phần | Vai trò |
| --- | --- |
| `jaeger_storage` | Khởi tạo storage extension và các backend |
| `local_memory` | Tên backend memory được đặt trong cấu hình |
| `memory.max_traces` | Giới hạn số trace mà backend giữ |
| `jaeger_storage_exporter` | Ghi trace từ pipeline vào backend được chỉ định |
| `jaeger_query.storage.traces` | Chọn backend mà Query Extension dùng để đọc trace |
| `service.extensions` | Bật storage và query extension trong tiến trình |
| `service.pipelines.traces` | Nhận OTLP và chuyển trace đến storage exporter |

Tên backend ở exporter và Query Extension phải trỏ đến cùng một cấu hình storage. Nếu exporter ghi vào `local_memory` nhưng query đọc một backend khác, trace sẽ không xuất hiện trong UI dù pipeline ingest có thể vẫn hoạt động.

`max_traces` là giới hạn số trace, không phải số span. Một trace có thể chứa nhiều span và có dung lượng lớn hơn trace thông thường. Giá trị `100000` trong ví dụ chỉ để minh họa; hãy chọn giới hạn theo RAM được cấp, kích thước trace thực tế và lưu lượng thử nghiệm. Không nên sao chép một con số lớn vào môi trường có giới hạn bộ nhớ thấp.

## Giới hạn dung lượng: số trace không bằng số byte

Memory storage giới hạn số trace mà nó giữ. Tuy nhiên, lượng RAM thực tế còn phụ thuộc cấu trúc của từng trace:

- Số span trong trace và số quan hệ cha-con.
- Số lượng và kích thước span attributes.
- Số events, links và exception metadata.
- Resource attributes lặp lại hoặc dữ liệu được giữ trong cấu trúc nội bộ.
- Chi phí object, map, slice và allocator của runtime.
- Bộ nhớ phụ trợ cho query và các thành phần khác trong cùng process.

Ví dụ, hai workload cùng lưu 20.000 trace có thể tiêu thụ RAM rất khác nhau. Một workload gồm trace ngắn với vài span và ít attributes có thể nhẹ hơn nhiều so với workload có fan-out lớn, hàng trăm span mỗi trace và exception stack trace dài.

Do đó, `max_traces` không phải công cụ giới hạn RAM tuyệt đối. Nếu một số trace rất lớn, process vẫn có thể vượt memory limit trước khi đạt số trace tối đa.

### Ước lượng cửa sổ dữ liệu

Giả sử storage giữ tối đa \(N\) trace và hệ thống tiếp nhận trung bình \(R\) trace mỗi giây. Nếu trace được thêm đều và storage liên tục loại trace cũ khi đầy, cửa sổ dữ liệu có thể ước lượng gần đúng:

\[
\text{Cửa sổ giữ trace (giây)} \approx \frac{N}{R}
\]

Ví dụ với 50.000 trace và tốc độ 1.000 trace/giây:

\[
\frac{50.000}{1.000} = 50\text{ giây}
\]

Đây chỉ là ước lượng để hình dung tốc độ quay vòng. Thực tế có thể khác do trace được hoàn thiện theo thời gian, lưu lượng burst, sampling, trace đến muộn và kích thước từng trace. Không dùng phép tính này như cam kết retention hoặc SLA.

### Chọn max_traces

Hãy chọn giới hạn dựa trên ba dữ liệu:

1. **RAM khả dụng** sau khi trừ phần cần cho runtime, query, exporter và hệ điều hành.
2. **Kích thước trace thực tế**, đo bằng workload đại diện chứ không chỉ trace đơn giản.
3. **Tốc độ trace**, gồm cả giờ cao điểm và các đợt burst.

Tăng `max_traces` có thể làm nhiều trace tồn tại lâu hơn, nhưng cũng làm tăng khả năng chiếm nhiều RAM. Giảm giới hạn làm vòng đời trace ngắn hơn và có thể khiến người vận hành không kịp mở trace sau khi phát hiện sự cố.

## Vòng đời của trace trong memory storage

Một trace trong memory storage thường đi qua các trạng thái:

1. Ứng dụng tạo span và gửi qua OTLP.
2. Jaeger receiver tiếp nhận span và traces pipeline chuyển dữ liệu đến storage exporter.
3. Memory storage lưu hoặc cập nhật trace theo trace ID.
4. Query Extension có thể đọc trace trong khi dữ liệu còn nằm trong bộ nhớ.
5. Khi storage đầy, trace cũ bị eviction để nhường chỗ cho trace mới.
6. Khi process dừng hoặc khởi động lại, toàn bộ trace trong vùng nhớ của process biến mất.

~~~mermaid
stateDiagram-v2
    [*] --> Received: OTLP span accepted
    Received --> Stored: storage exporter writes
    Stored --> Queryable: query reads trace
    Queryable --> Evicted: capacity reached
    Stored --> Evicted: capacity reached
    Queryable --> LostOnRestart: process restart / crash
    Stored --> LostOnRestart: process restart / crash
    Evicted --> [*]
    LostOnRestart --> [*]
~~~

### Eviction khi đạt giới hạn

Khi số trace được giữ chạm giới hạn, storage cần giải phóng chỗ cho dữ liệu mới bằng cách loại trace cũ. Vì vậy:

- Trace mới có thể xuất hiện trong UI trong khi trace cũ không còn.
- Một trace vừa được tìm thấy có thể biến mất sau một đợt ingest lớn.
- Thời gian giữ trace thay đổi theo tốc độ nhận trace.
- Không thể yêu cầu memory storage giữ một trace cụ thể lâu hơn chỉ bằng cách mở rộng time range trong UI.

Eviction do sức chứa khác với TTL. TTL xóa dữ liệu theo tuổi hoặc thời hạn được cấu hình; `max_traces` giới hạn số trace tồn tại đồng thời. Nếu cần giữ trace tối thiểu một số giờ hoặc ngày, memory storage không phải lựa chọn phù hợp.

### Restart, crash và rolling update

Memory storage không ghi trace xuống đĩa để phục hồi sau restart. Các tình huống sau đều làm mất dữ liệu trong process:

- Restart có chủ đích sau khi đổi cấu hình.
- Process crash hoặc bị OOM kill.
- Container được tạo lại.
- Kubernetes Pod bị reschedule hoặc thay thế.
- Rolling update thay Pod cũ bằng Pod mới.

Readiness probe chỉ cho biết process sẵn sàng nhận traffic theo điều kiện probe; nó không chứng minh dữ liệu cũ đã được bảo toàn. Sau rolling update, Pod mới có thể hoạt động bình thường nhưng bộ nhớ storage hoàn toàn trống.

## Memory storage trong triển khai nhiều replica

Mỗi Jaeger process có memory storage riêng. Nếu chạy nhiều Pod:

~~~mermaid
flowchart TD
    A["OTLP clients"] --> B["Load balancer"]
    B --> P1["Jaeger Pod A"]
    B --> P2["Jaeger Pod B"]
    P1 --> M1[("RAM A: trace set A")]
    P2 --> M2[("RAM B: trace set B")]
    U["Jaeger UI / Query"] --> P1
    U --> P2
~~~

Pod A và Pod B không chia sẻ trace set. Nếu một span được gửi vào Pod A nhưng truy vấn lại được chuyển đến Pod B, query có thể không tìm thấy trace. Kết quả có thể thay đổi theo Pod mà load balancer chọn, tạo ra hiện tượng lúc tìm thấy, lúc không.

Session affinity hoặc sticky routing có thể giảm một số trường hợp truy vấn nhầm process trong một thử nghiệm đơn giản, nhưng không tạo ra storage dùng chung, không bảo vệ dữ liệu khi Pod restart và không giải quyết đầy đủ việc nhiều service gửi span của cùng trace đến các replica khác nhau. Không xem sticky routing là giải pháp HA hoặc persistence.

Trong Kubernetes, memory storage thường chỉ phù hợp với một Jaeger Pod cho môi trường học tập hoặc demo. Nếu cần scale collector/query độc lập, nhiều replica hoặc khả năng phục hồi sau restart, hãy chuyển sang backend storage bền vững được Jaeger v2 hỗ trợ và cấu hình các process cùng sử dụng backend đó.

### Ví dụ Deployment cho môi trường thử nghiệm

Một Deployment thử nghiệm có thể đặt một replica và giới hạn tài nguyên rõ ràng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
spec:
  replicas: 1
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      containers:
        - name: jaeger
          image: jaegertracing/jaeger:2
          args: ["--config", "/etc/jaeger/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
            - name: query
              containerPort: 16686
          resources:
            requests:
              memory: 512Mi
            limits:
              memory: 1Gi
~~~

Đây là phần minh họa cấu trúc Deployment; cần bổ sung ConfigMap chứa cấu hình Jaeger v2, Service, volume mount và phiên bản image đã được cố định trong môi trường. Không dùng tag image trôi nổi trong production. `replicas: 1` giúp ví dụ memory storage có một vùng nhớ duy nhất để ingest và query trong Pod đó, nhưng không cung cấp HA.

Giới hạn container 1 GiB không đồng nghĩa memory storage được phép dùng toàn bộ 1 GiB. Runtime, query, batch, network buffer và các thành phần khác cũng cần RAM. Hãy đặt `max_traces` bảo thủ và đo RSS/heap dưới tải đại diện.

## Phân biệt memory storage với persistent storage

| Tiêu chí | Memory storage | Persistent storage |
| --- | --- | --- |
| Nơi giữ dữ liệu | RAM của Jaeger process | Backend lưu trữ bên ngoài hoặc bền vững |
| Sau restart | Mất trace trong process | Có thể truy vấn lại nếu backend còn dữ liệu |
| Giới hạn chính | `max_traces` và RAM khả dụng | Dung lượng, retention, throughput và chính sách backend |
| Chia sẻ giữa replica | Không | Có thể, nếu các replica cùng dùng backend |
| Phù hợp | Local, demo, test, môi trường tạm | Môi trường cần lịch sử điều tra và khả năng phục hồi |
| Retention | Quay vòng theo sức chứa; không có cam kết thời gian | Thường cấu hình theo TTL/lifecycle của backend |
| Vận hành | Đơn giản, ít thành phần | Cần quản lý backend, backup, capacity và lifecycle |

Memory storage giúp bắt đầu nhanh nhưng không đáp ứng yêu cầu lưu trace để điều tra sự cố sau nhiều giờ hoặc nhiều ngày. Nếu cần audit, phân tích lịch sử, chia sẻ dữ liệu giữa replica hoặc chịu được restart, hãy dùng storage bền vững.

## Tác động của sampling và trace size

Sampling và memory capacity cùng quyết định trace nào còn được nhìn thấy:

- Head sampling giảm số trace đi vào Jaeger, có thể kéo dài cửa sổ dữ liệu trong cùng giới hạn `max_traces`.
- Tail sampling có thể giảm số trace được chuyển đến storage nếu Jaeger nhận dữ liệu qua pipeline có tail sampler trước storage exporter.
- Trace có nhiều span, event và attributes chiếm nhiều RAM hơn trace nhỏ.
- Một trace lớn vẫn chỉ là một trace đối với giới hạn đếm `max_traces`, nhưng có thể chiếm phần đáng kể bộ nhớ.

Không nên tăng sampling rate và `max_traces` cùng lúc mà không đo memory. Hãy thay đổi từng yếu tố trong môi trường thử nghiệm, quan sát RAM và thời gian trace còn truy vấn được.

Nếu mục tiêu là giảm RAM, có thể cân nhắc:

- Giảm tỷ lệ trace được gửi bằng head sampling phù hợp.
- Giảm attributes không cần thiết và payload lớn trong span.
- Không ghi request/response body hoặc dữ liệu nhạy cảm vào span.
- Giới hạn số span và độ sâu instrumentation ở các luồng quá chi tiết khi có căn cứ.
- Chuyển sang persistent backend khi nhu cầu giữ trace vượt khả năng memory storage.

Không loại bỏ span tùy tiện chỉ để giảm bộ nhớ vì có thể làm mất quan hệ dependency hoặc bằng chứng cần thiết để điều tra.

## Theo dõi sức khỏe memory storage

Khi dùng memory storage, cần quan sát cả Jaeger process và container:

| Chỉ số/triệu chứng | Ý nghĩa | Hành động |
| --- | --- | --- |
| RSS hoặc heap tăng liên tục | Trace hoặc cấu trúc phụ trợ chiếm nhiều RAM | So sánh trace size, `max_traces` và giới hạn container |
| OOMKilled | Process vượt memory limit | Giảm tải/trace size, điều chỉnh capacity hoặc chuyển backend |
| Trace cũ biến mất nhanh | Ingest rate cao so với `max_traces` | Ước lượng cửa sổ dữ liệu và tăng capacity có kiểm soát |
| Trace chỉ có ở một Pod | Mỗi Pod giữ memory độc lập | Dùng một process cho thử nghiệm hoặc chuyển sang shared persistent backend |
| Trace mất sau rollout | Pod mới có storage trống | Chấp nhận tính ephemeral hoặc dùng backend bền vững |
| Container OOM dù chưa đạt `max_traces` | Trace size lớn hoặc process có thành phần khác dùng RAM | Giảm trace size, giảm max, tăng tài nguyên hoặc chuyển backend |
| Query chậm khi trace nhiều span | Bộ nhớ chịu áp lực hoặc trace lớn làm query nặng | Giảm tải, xem xét kích thước trace và tài nguyên query |
| GC tăng hoặc process chậm | Áp lực cấp phát/thu hồi bộ nhớ | Theo dõi runtime, trace volume và cấu hình capacity |

`max_traces` không thay thế memory monitoring. Đặt Kubernetes memory request/limit, cảnh báo OOM và theo dõi mức sử dụng thực tế. Nếu process chạy nhiều extension hoặc pipeline khác trong cùng tiến trình, phải tính cả phần RAM của chúng.

## Thực hành kiểm chứng vòng đời dữ liệu

Có thể kiểm chứng memory storage trong môi trường local:

1. Khởi động Jaeger v2 với memory backend và `max_traces` nhỏ, ví dụ 100.
2. Gửi một số request có trace ID xác định.
3. Mở Jaeger UI và xác nhận trace được lưu, truy vấn theo trace ID thành công.
4. Tiếp tục gửi nhiều trace mới vượt giới hạn.
5. Tìm lại trace cũ và quan sát trace nào còn trong storage sau khi eviction xảy ra.
6. Ghi lại RSS và tốc độ trace trong thời gian thử nghiệm.
7. Khởi động lại Jaeger process.
8. Truy vấn lại trace ID đã ghi trước restart và xác nhận memory storage bắt đầu với dữ liệu trống.

Kết quả mong đợi là trace có thể truy vấn khi còn trong vùng nhớ, trace cũ có thể bị loại khi vượt sức chứa và toàn bộ dữ liệu mất sau restart. Thử nghiệm này giúp phân biệt eviction do capacity với retention theo thời gian.

Không dùng bài thử trên một process local để suy ra hành vi của persistent backend hoặc một cụm Jaeger nhiều replica.

## Khi nào nên dùng memory storage?

| Tình huống | Khuyến nghị |
| --- | --- |
| Học Jaeger v2 và thử OTLP | Phù hợp |
| Demo ngắn, không cần giữ lịch sử | Phù hợp |
| Integration test cần truy vấn trace ngay sau request | Phù hợp nếu test cô lập một process |
| Kiểm thử pipeline và instrumentation trong CI | Có thể dùng; mỗi lần chạy nên tạo môi trường riêng và không phụ thuộc dữ liệu cũ |
| Local development trên laptop | Phù hợp với giới hạn trace vừa phải |
| Production cần điều tra sự cố sau restart | Không phù hợp |
| Nhiều Jaeger replica cần chia sẻ trace | Không phù hợp |
| Lưu trace dài ngày, audit hoặc tuân thủ | Không phù hợp |
| Lưu lượng cao hoặc trace có kích thước lớn | Chỉ dùng thử nghiệm có giới hạn; ưu tiên backend bền vững |

## Những lỗi cấu hình và hiểu nhầm thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Jaeger nhận OTLP nhưng UI không thấy trace | Exporter và Query Extension tham chiếu hai backend khác nhau | Dùng cùng tên storage backend trong exporter và query |
| Trace biến mất sau restart | Memory storage không persistence | Chấp nhận dữ liệu tạm thời hoặc chuyển persistent backend |
| Trace biến mất khi traffic tăng | `max_traces` bị vượt và trace cũ bị eviction | Tính lại cửa sổ dữ liệu, giảm trace volume hoặc dùng backend khác |
| Pod A thấy trace nhưng Pod B không thấy | Mỗi Pod giữ memory độc lập | Không scale nhiều replica với memory storage nếu cần query chung |
| Container OOM dù chưa đạt `max_traces` | Trace size lớn hoặc process có thành phần khác dùng RAM | Giảm trace size, giảm max, tăng tài nguyên hoặc chuyển backend |
| Tưởng `max_traces` là retention một ngày | Nhầm giới hạn số lượng với TTL | Ước lượng cửa sổ theo ingest rate; dùng persistent backend với retention phù hợp |
| Tăng `max_traces` nhưng vẫn mất dữ liệu | Process restart, OOM hoặc replica routing | Kiểm tra lifecycle Pod, log và nơi ingest/query |
| Query chậm khi trace nhiều span | Trace lớn hoặc RAM/CPU thiếu | Giảm kích thước trace, kiểm tra tài nguyên và query load |

## Thực hành tốt

- Chỉ dùng memory storage cho local, demo, test hoặc môi trường chấp nhận mất trace.
- Đặt `max_traces` tường minh và phù hợp với RAM khả dụng.
- Nhớ rằng `max_traces` đếm trace, không giới hạn chính xác số span hoặc số byte.
- Đo kích thước trace và ingest rate bằng workload đại diện trước khi chọn capacity.
- Không coi giới hạn số trace là TTL hoặc cam kết giữ dữ liệu trong một khoảng thời gian.
- Dùng một Jaeger process cho thử nghiệm đơn giản; không kỳ vọng nhiều Pod chia sẻ vùng nhớ.
- Theo dõi RSS, heap/GC, OOMKilled và thời gian trace còn truy vấn được.
- Cấu hình exporter và Query Extension cùng tham chiếu một backend.
- Không đưa dữ liệu nhạy cảm hoặc payload lớn vào span.
- Dùng persistent backend nếu cần lịch sử, HA, scale nhiều replica hoặc khả năng phục hồi sau restart.
- Kiểm tra trace ID sau khi gửi, sau khi vượt giới hạn và sau restart để hiểu chính xác vòng đời dữ liệu.

## Tài liệu tham khảo

- [Jaeger v2 – Storage](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [OpenTelemetry – Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [Kubernetes – Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
