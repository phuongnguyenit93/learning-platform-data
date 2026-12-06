# memory_limiter và kiểm soát áp lực bộ nhớ

OpenTelemetry Collector nhận traces, metrics và logs từ nhiều ứng dụng, xử lý chúng qua processor rồi gửi tới backend. Khi lưu lượng tăng đột ngột, exporter chậm, batch lớn hoặc backend tạm thời không sẵn sàng, dữ liệu có thể tích tụ trong bộ nhớ của Collector. Nếu tiến trình tiếp tục nhận dữ liệu nhanh hơn khả năng xử lý và export, bộ nhớ có thể tăng tới giới hạn container hoặc máy chủ, khiến Collector bị hệ điều hành dừng.

Processor `memory_limiter` giúp kiểm soát tình trạng này bằng cách theo dõi mức sử dụng bộ nhớ và tạo backpressure khi vượt ngưỡng. Nó có thể từ chối tạm thời dữ liệu mới để giảm tốc độ ingest, đồng thời kích hoạt garbage collection khi bộ nhớ chạm ngưỡng cứng. Đây là cơ chế bảo vệ tài nguyên trong pipeline; nó không phải hàng đợi lưu bền vững và không bảo đảm mọi telemetry đều được giữ lại khi Collector quá tải.

## Vì sao Collector cần memory limiter?

Collector có thể tiêu thụ bộ nhớ từ nhiều nguồn:

- Batch processor giữ các spans, metric data points hoặc log records trước khi gửi.
- Exporter queue tích lũy dữ liệu khi backend chậm hoặc mất kết nối.
- Processor giữ state, chẳng hạn dữ liệu cần tổng hợp hoặc tail sampling.
- Connector chuyển đổi hoặc tạo tín hiệu mới từ dữ liệu đầu vào.
- Attributes, events, log bodies và payload lớn làm tăng kích thước từng record.
- Nhiều pipeline hoặc nhiều tenant cùng tạo tải trên một tiến trình.

Một burst ngắn có thể làm bộ nhớ tăng nhanh hơn mức trung bình. Nếu Collector chỉ dựa vào garbage collection mặc định mà không giới hạn ingest, nó vẫn có thể nhận thêm dữ liệu trong lúc queue và processor đang chiếm bộ nhớ. `memory_limiter` đặt một ngưỡng để Collector chủ động giảm nhận dữ liệu trước khi tiến trình vượt giới hạn an toàn.

## Cơ chế soft limit và hard limit

`memory_limiter` sử dụng hai ngưỡng chính:

- **Hard limit (`limit_mib`):** ngưỡng bộ nhớ tối đa mà processor dùng làm mốc bảo vệ.
- **Spike buffer (`spike_limit_mib`):** khoảng dự phòng dành cho những đợt tăng bộ nhớ nhanh giữa hai lần kiểm tra.

Soft limit được tính bằng:

\[
\text{soft limit} = \text{limit\_mib} - \text{spike\_limit\_mib}
\]

Ví dụ, nếu `limit_mib` là 1.500 MiB và `spike_limit_mib` là 300 MiB, soft limit là 1.200 MiB.

```text
0 MiB --------------------- 1.200 MiB --------------------- 1.500 MiB
      Hoạt động bình thường       Soft limit                    Hard limit
                                  Bắt đầu từ chối dữ liệu       Mốc kích hoạt GC
```

Khi bộ nhớ vượt soft limit, processor bắt đầu từ chối dữ liệu mới và trả lỗi tạm thời để receiver có thể truyền backpressure về upstream. Khi vượt hard limit, processor yêu cầu runtime thực hiện garbage collection để thu hồi bộ nhớ có thể giải phóng. Do việc kiểm tra diễn ra theo chu kỳ, bộ nhớ vẫn có thể tăng vượt ngưỡng trong khoảng giữa hai lần kiểm tra; spike buffer giúp tạo khoảng an toàn cho tình huống này.

Soft limit không có nghĩa dữ liệu đã nhận sẽ tự động bị xóa. Nó kiểm soát việc nhận thêm dữ liệu. Hard limit cũng không phải giới hạn cứng do hệ điều hành cưỡng chế; Collector vẫn cần đủ headroom để xử lý burst và các chi phí bộ nhớ khác.

## Cấu hình memory_limiter trong Collector

Ví dụ dưới đây dùng giới hạn 1.500 MiB, dành 300 MiB làm spike buffer và kiểm tra mỗi giây:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  batch:
    send_batch_size: 1024
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

Trong mỗi pipeline, `memory_limiter` được đặt trước `batch`. Khi Collector bắt đầu quá tải, limiter có thể từ chối dữ liệu trước khi batch processor tiếp tục giữ thêm record trong bộ nhớ. Debug exporter chỉ phù hợp để kiểm tra cấu hình; production cần thay bằng exporter tới backend phù hợp.

Các giá trị 1.500/300 MiB chỉ là ví dụ. Chúng không phải mặc định và không phù hợp với mọi Collector. Hãy chọn theo giới hạn bộ nhớ của container, mức sử dụng thực tế, số pipeline, kích thước payload và lượng dữ liệu cần xử lý.

## Vì sao memory_limiter nên là processor đầu tiên?

Đặt `memory_limiter` ở đầu danh sách processor trong từng pipeline giúp kiểm tra áp lực bộ nhớ trước khi dữ liệu đi qua các processor có thể giữ hoặc nhân bản thêm dữ liệu. Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1500
    spike_limit_mib: 300
  attributes/sanitize:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 1024
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
```

Processor được thực thi theo thứ tự khai báo. Với ví dụ trên, limiter kiểm tra trước, sau đó processor attributes loại bỏ trường nhạy cảm và batch gom dữ liệu. Nếu đặt batch trước limiter, batch có thể giữ thêm dữ liệu trong bộ nhớ trước khi limiter kiểm tra.

Không phải mọi processor đều làm tăng bộ nhớ như nhau. Tuy vậy, đặt limiter đầu tiên là quy tắc vận hành an toàn để hạn chế lượng dữ liệu đi sâu vào pipeline khi Collector đã chịu áp lực.

## Chọn check_interval và spike buffer

`check_interval` xác định tần suất processor kiểm tra mức sử dụng bộ nhớ. Khoảng kiểm tra ngắn giúp phát hiện áp lực nhanh hơn nhưng tăng số lần kiểm tra; khoảng quá dài khiến Collector có thể nhận thêm nhiều dữ liệu trước khi phản ứng.

`spike_limit_mib` dành chỗ cho biến động giữa hai lần kiểm tra. Nếu buffer quá nhỏ, burst có thể đẩy bộ nhớ vượt hard limit trước lần kiểm tra tiếp theo. Nếu buffer quá lớn, soft limit sẽ thấp hơn đáng kể và Collector có thể từ chối dữ liệu sớm hơn.

Hãy điều chỉnh hai tham số bằng cách quan sát:

- Tốc độ ingest theo giây và kích thước trung bình của mỗi record.
- Thời gian exporter hoàn tất một batch.
- Biến động bộ nhớ trong các đợt burst.
- Thời gian cần để Collector phục hồi sau khi backend chậm.
- Tỷ lệ dữ liệu bị từ chối khi limiter kích hoạt.

Không đặt `check_interval` cực nhỏ chỉ để phản ứng nhanh hơn nếu hệ thống chưa có số liệu chứng minh cần thiết. Cần cân bằng tốc độ phản ứng với overhead kiểm tra và đặc tính bộ nhớ của runtime.

## Sizing theo giới hạn container

Khi chạy Collector trong Kubernetes hoặc Docker, giới hạn bộ nhớ container cần được xem là ranh giới an toàn cuối cùng. `limit_mib` nên thấp hơn giới hạn container để dành chỗ cho runtime, stack, native memory, exporter, queue, hệ điều hành và biến động đột ngột.

Ví dụ container có memory limit 2 GiB:

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Giới hạn container | 2.048 MiB |
| Hard limit cho memory_limiter | 1.500 MiB |
| Spike buffer | 300 MiB |
| Soft limit | 1.200 MiB |
| Phần headroom còn lại tới container limit | 548 MiB |

Các con số chỉ minh họa cách tính, không phải khuyến nghị mặc định. Nếu Collector chạy nhiều processor stateful, có exporter queue lớn hoặc xử lý payload lớn, cần đo mức sử dụng bộ nhớ dưới tải đại diện rồi điều chỉnh. Nếu container có sidecar hoặc agent khác dùng chung cgroup, cần tính cả phần bộ nhớ mà chúng tiêu thụ.

Không đặt `limit_mib` bằng đúng memory limit của container. Khi limiter phản ứng, runtime vẫn cần bộ nhớ để xử lý batch đang có, tạo response lỗi, ghi log và thực hiện garbage collection. Nếu không có headroom, hệ điều hành có thể kill Collector trước khi limiter kịp giảm áp lực.

## Dùng giới hạn theo phần trăm

Một số phiên bản `memory_limiter` hỗ trợ cấu hình theo tỷ lệ như `limit_percentage` và `spike_limit_percentage`, bên cạnh các giá trị MiB tuyệt đối. Cấu hình theo phần trăm hữu ích khi cùng một manifest chạy trên nhiều kích thước máy/container, nhưng cần hiểu phiên bản Collector lấy tổng bộ nhớ làm cơ sở tính toán như thế nào.

Ví dụ minh họa cấu hình phần trăm:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
```

Không trộn tùy tiện chế độ MiB và phần trăm. Kiểm tra tài liệu của đúng phiên bản Collector để biết quy tắc ưu tiên, cách tính theo môi trường container và các giới hạn được hỗ trợ. Nếu cần ngân sách tuyệt đối dễ dự đoán, `limit_mib` cùng `spike_limit_mib` thường dễ kiểm tra hơn.

## Backpressure hoạt động như thế nào?

Khi vượt soft limit, `memory_limiter` từ chối dữ liệu mới bằng lỗi không vĩnh viễn (non-permanent error). Receiver có thể truyền lỗi này về client hoặc upstream component để nguồn gửi giảm tốc độ hoặc thử lại sau. Đây là backpressure: áp lực ở phía Collector được truyền ngược về nơi tạo dữ liệu.

```mermaid
sequenceDiagram
    participant A as Application / Upstream
    participant R as OTLP Receiver
    participant M as memory_limiter
    participant E as Exporter
    A->>R: Export telemetry
    R->>M: Process batch
    M-->>R: Refuse temporarily (soft limit)
    R-->>A: Retryable error / backpressure
    Note over A: Chờ và retry theo chính sách exporter
    A->>R: Gửi lại sau backoff
    M->>E: Chấp nhận khi bộ nhớ giảm
```

Với OTLP exporter, lỗi tạm thời có thể kích hoạt retry theo quy tắc giao thức và cấu hình exporter. Tuy nhiên, khả năng retry còn phụ thuộc receiver, client và nguồn gửi. Không phải receiver nào cũng có thể yêu cầu upstream retry theo cùng một cách.

`memory_limiter` không lưu dữ liệu bị từ chối vào một queue bền vững. Nếu upstream không retry, hết thời gian retry hoặc đã drop dữ liệu ở lớp trước, telemetry có thể mất. Vì vậy, limiter bảo vệ Collector bằng cách giảm ingest; nó không phải cơ chế bảo đảm delivery.

## Phân biệt memory_limiter với batch và exporter queue

Ba thành phần giải quyết ba vấn đề khác nhau:

| Thành phần | Mục tiêu | Khi gặp áp lực |
| --- | --- | --- |
| `memory_limiter` | Giới hạn bộ nhớ Collector và tạo backpressure. | Từ chối tạm thời dữ liệu mới khi vượt soft limit. |
| `batch` processor | Gom dữ liệu để export hiệu quả hơn. | Giữ dữ liệu trong bộ nhớ cho tới khi batch đủ điều kiện gửi. |
| Exporter sending queue | Tách ingest khỏi tốc độ backend và giữ dữ liệu chờ export. | Queue tăng; khi đầy, dữ liệu có thể bị từ chối hoặc drop tùy cấu hình. |

Batch không phải memory limiter. Tăng batch size có thể làm giảm số request export nhưng cũng có thể làm tăng bộ nhớ giữ dữ liệu. Exporter queue có thể giúp hấp thụ backend chậm, nhưng queue lớn hơn cũng tiêu thụ bộ nhớ nhiều hơn. `memory_limiter` bảo vệ tổng thể tiến trình bằng cách từ chối dữ liệu khi bộ nhớ đã cao.

Không tăng đồng thời batch size, exporter queue và memory limit mà không đo. Những thay đổi này có thể cộng dồn làm bộ nhớ tăng nhanh hơn dự kiến.

## Theo dõi memory pressure và dữ liệu bị từ chối

Collector có internal telemetry để quan sát trạng thái tiến trình và pipeline. Tùy phiên bản/distribution, các metric có thể phản ánh:

- Bộ nhớ tiến trình và heap/runtime allocation.
- Số spans, metric data points và log records được receiver chấp nhận hoặc từ chối.
- Số dữ liệu bị processor từ chối.
- Kích thước và dung lượng exporter queue.
- Số lần export thất bại hoặc dữ liệu bị drop.
- CPU, garbage collection và thời gian xử lý.

Tên metric nội bộ và trạng thái ổn định có thể thay đổi theo phiên bản Collector và feature gate. Hãy kiểm tra telemetry thực tế của binary đang chạy thay vì hard-code dashboard theo tên metric của một release khác.

Khi limiter thường xuyên từ chối dữ liệu, cần xem đồng thời memory usage, accepted/refused rate, exporter queue và backend latency. Nếu memory tăng trong lúc exporter queue tăng, nguyên nhân có thể là backend chậm. Nếu memory tăng dù queue không lớn, kiểm tra processor stateful, payload lớn, cardinality hoặc số pipeline.

## Kết hợp memory_limiter với các processor khác

Một pipeline production thường dùng limiter trước các processor còn lại, sau đó batch và export:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 3000
    spike_limit_mib: 600
  attributes/drop_sensitive:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 2048
    timeout: 5s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/drop_sensitive, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/drop_sensitive, batch]
      exporters: [otlp]
```

Trong ví dụ, limiter được áp dụng cho cả ba tín hiệu. Processor attributes loại bỏ trường nhạy cảm khỏi traces và logs trước khi batch; metrics đi qua limiter và batch. Các giá trị 3.000/600 MiB chỉ dùng minh họa cho một tiến trình có ngân sách bộ nhớ lớn hơn ví dụ trước.

Nếu pipeline dùng tail sampling, spanmetrics hoặc connector có state, cần tính bộ nhớ của các component đó vào ngân sách. Đặc biệt, tail sampling giữ spans trong một khoảng thời gian để ra quyết định, nên memory pressure có thể tăng theo số trace đang chờ đủ dữ liệu.

## Các giới hạn và điều cần tránh

- Không xem `memory_limiter` là giải pháp thay thế cho việc sizing Collector đúng.
- Không đặt hard limit sát giới hạn container.
- Không đặt limiter sau batch hoặc processor giữ nhiều state nếu có thể tránh.
- Không tăng queue vô hạn để che việc backend xử lý chậm.
- Không giả định dữ liệu bị từ chối chắc chắn sẽ được gửi lại.
- Không chỉ nhìn RSS hoặc heap; cần xem queue, processor và tải ingest cùng lúc.
- Không dùng một bộ giá trị cố định cho mọi môi trường mà không kiểm tra memory limit thực tế.
- Không coi garbage collection là cách duy nhất xử lý memory leak hoặc state tăng không giới hạn.

Nếu memory usage tăng liên tục dù ingest đã bị hạn chế, cần điều tra component giữ state, memory leak, cấu hình cardinality hoặc queue không được giải phóng. `memory_limiter` giúp bảo vệ tiến trình nhưng không sửa được nguyên nhân gốc của việc tiêu thụ bộ nhớ không giới hạn.

## Kiểm thử memory pressure

Nên thử nghiệm trong staging với tải đại diện và có giới hạn tài nguyên tương tự production:

1. Đặt container memory limit và cấu hình `limit_mib` thấp hơn mức đó.
2. Gửi telemetry ở tốc độ bình thường để xác định baseline memory.
3. Tăng tốc độ ingest hoặc làm chậm backend để tạo áp lực bộ nhớ.
4. Quan sát thời điểm vượt soft limit và số dữ liệu bị từ chối.
5. Xác nhận upstream OTLP exporter nhận lỗi tạm thời và retry theo chính sách.
6. Khôi phục backend hoặc giảm tải; xác nhận memory và queue giảm trở lại.
7. Thử burst ngắn để đánh giá spike buffer và check interval.
8. Kiểm tra Collector không bị OOMKilled và các pipeline phục hồi sau khi áp lực giảm.

Không thử gây OOM trực tiếp trên production. Trong staging, đặt giới hạn và tải có kiểm soát; ghi lại memory usage, accepted/refused data, exporter queue và thời gian phục hồi để điều chỉnh cấu hình.

## Chẩn đoán tình huống thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Collector bị OOMKilled dù đã có limiter | `limit_mib` quá sát container limit, spike buffer quá nhỏ hoặc check interval quá dài. | Hạ hard limit, tăng headroom và điều chỉnh chu kỳ kiểm tra. |
| Refused telemetry tăng liên tục | Tốc độ ingest vượt khả năng xử lý/export hoặc limiter đặt quá thấp. | Kiểm tra backend latency, queue, processor state và sizing. |
| Memory tăng cùng exporter queue | Backend chậm hoặc exporter retry kéo dài. | Kiểm tra backend, retry và queue capacity; cân nhắc mở rộng exporter/backend. |
| Memory tăng dù queue thấp | Processor stateful, payload lớn, cardinality hoặc leak. | Kiểm tra tail sampling, connector, attributes và memory profile. |
| Upstream không retry khi bị từ chối | Client/receiver không hỗ trợ hoặc retry policy không phù hợp. | Kiểm tra OTLP response, retry configuration và khả năng lưu đệm ở upstream. |
| GC thường xuyên nhưng memory không giảm | Live data vẫn lớn hoặc có state giữ dữ liệu. | Giảm ingest/state, điều chỉnh pipeline và điều tra component giữ reference. |

## Checklist triển khai

- Đặt `memory_limiter` làm processor đầu tiên trong từng pipeline cần bảo vệ.
- Chọn hard limit thấp hơn container memory limit và dành headroom cho runtime/OS.
- Tính soft limit từ hard limit trừ spike buffer.
- Chọn `check_interval` theo tốc độ biến động memory và tải ingest.
- Cấu hình limiter cho traces, metrics và logs theo nhu cầu.
- Đặt batch sau limiter; sizing batch và exporter queue có xét ngân sách bộ nhớ.
- Xác minh backpressure và retry ở upstream; không giả định limiter lưu dữ liệu bền vững.
- Theo dõi memory, refused data, queue size, export failures và OOM events.
- Kiểm thử burst, backend chậm, recovery và shutdown trong staging.
- Kiểm tra lại cấu hình theo phiên bản Collector và giới hạn container thực tế.

`memory_limiter` là lớp bảo vệ quan trọng cho OpenTelemetry Collector khi lưu lượng telemetry biến động hoặc backend xử lý chậm. Đặt nó đầu pipeline, chọn hard/soft limit có headroom phù hợp với container, kết hợp batch và exporter queue một cách có kiểm soát, rồi theo dõi refused data cùng memory usage. Cơ chế này giúp Collector tạo backpressure trước khi tiến trình cạn bộ nhớ, nhưng độ tin cậy cuối cùng vẫn phụ thuộc khả năng retry/lưu đệm của upstream và cách hệ thống xử lý dữ liệu bị từ chối.
