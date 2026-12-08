# Vai trò của jaeger_storage, jaeger_storage_exporter và jaeger_query

## Mục tiêu

Trong Jaeger v2, tiếp nhận trace, ghi dữ liệu và phục vụ truy vấn là những trách nhiệm riêng biệt trong mô hình component của OpenTelemetry Collector. Ba component thường gặp là `jaeger_storage`, `jaeger_storage_exporter` và `jaeger_query`. Tên gọi gần nhau nhưng chúng hoạt động ở các vị trí khác nhau trong kiến trúc:

- `jaeger_storage` khởi tạo và quản lý các backend lưu trữ được cấu hình.
- `jaeger_storage_exporter` nhận span từ traces pipeline và ghi chúng vào backend đã chọn.
- `jaeger_query` đọc dữ liệu từ backend để cung cấp API truy vấn và giao diện Jaeger.

Hiểu rõ ranh giới này giúp thiết kế cấu hình đúng, biết component nào cần bật và khoanh vùng nhanh lỗi kiểu “Collector đã nhận span nhưng Jaeger UI không tìm thấy trace”. Bài viết tập trung vào luồng trace; backend cụ thể và các trường cấu hình chi tiết cần được đối chiếu với bản Jaeger v2 đang triển khai.

## Vị trí của ba component trong kiến trúc

Một đường đi dữ liệu điển hình có thể biểu diễn như sau:

```mermaid
flowchart LR
    A[Ứng dụng OpenTelemetry] -->|OTLP| B[OTLP receiver]
    B --> C[Traces processors]
    C --> D[jaeger_storage_exporter]
    S[jaeger_storage extension] --> E[(Backend trace storage)]
    D -->|ghi span| E
    E -->|đọc span| Q[jaeger_query extension]
    Q --> H[HTTP API và Jaeger UI]
    Q --> G[gRPC Query API]
```

`jaeger_storage` cung cấp và quản lý backend được đặt tên. Exporter và query extension cùng tham chiếu backend đó theo tên cấu hình. Exporter thực hiện đường ghi từ pipeline; query extension thực hiện đường đọc phục vụ tìm kiếm và xem trace. Receiver OTLP và processors nằm trước exporter, vì vậy chúng quyết định dữ liệu nào đi tới bước lưu trữ.

| Component | Loại component trong Jaeger v2 | Trách nhiệm chính | Không chịu trách nhiệm |
|---|---|---|---|
| `jaeger_storage` | Extension | Khai báo, khởi tạo và quản lý backend storage | Không nhận OTLP trực tiếp, không cung cấp giao diện tìm kiếm |
| `jaeger_storage_exporter` | Exporter | Chuyển span từ pipeline vào backend trace storage được chỉ định | Không mở API truy vấn và không tạo trace từ ứng dụng |
| `jaeger_query` | Extension | Đọc storage, cung cấp Query API và UI | Không nhận span từ traces pipeline để ghi vào storage |

Một backend có thể là memory storage cho thử nghiệm hoặc một backend bền vững được bản phân phối hỗ trợ. `jaeger_storage` là lớp cấu hình và quản lý backend; nó không đồng nghĩa với một cơ sở dữ liệu cụ thể.

## `jaeger_storage`: khai báo và quản lý backend

`jaeger_storage` là extension dùng để cấu hình các backend mà những component Jaeger khác sẽ sử dụng. Phần `backends` đặt tên cho từng cấu hình lưu trữ. Tên này đóng vai trò tham chiếu: exporter và query không cần lặp lại toàn bộ cấu hình backend, mà trỏ tới backend đã được khai báo.

Ví dụ local tối giản dùng memory backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 100000
```

Trong ví dụ, `primary` là tên logic của backend; `memory` chọn loại backend và `max_traces` giới hạn số trace được giữ trong bộ nhớ theo cấu hình component. Đây là cấu hình học tập. Dữ liệu trong memory storage không có độ bền qua vòng đời tiến trình và có thể mất khi Jaeger khởi động lại. Không dùng nó làm nơi lưu trace production cần lưu giữ.

Với môi trường thật, thay phần cấu hình backend bằng loại storage được hỗ trợ trong binary hoặc distribution Jaeger v2 đang chạy. Cần xác minh component backend có sẵn, các tùy chọn kết nối, xác thực, TLS, giới hạn pool, timeout và chính sách retention. Không suy luận rằng một backend có trong một bản OpenTelemetry Collector khác cũng có trong Jaeger binary.

Extension phải được khai báo và kích hoạt trong `service.extensions` để được khởi tạo trong tiến trình. Chỉ viết cấu hình component mà không đưa extension vào danh sách được bật có thể khiến những component phụ thuộc vào storage không hoạt động như dự kiến.

## `jaeger_storage_exporter`: đường ghi từ pipeline

`jaeger_storage_exporter` là exporter dành cho Jaeger. Nó nhận các span traces đã đi qua receiver và processors, sau đó ghi chúng vào backend storage được tham chiếu. Trong kiến trúc này, exporter là điểm nối giữa Collector pipeline và Jaeger storage.

Ví dụ cấu hình exporter trỏ tới backend `primary`:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
```

Tên `primary` phải khớp với một backend đã khai báo trong `jaeger_storage`. Nếu tên sai hoặc backend không được khởi tạo, exporter không thể ghi vào nơi mong muốn. Exporter được sử dụng trong `service.pipelines.traces.exporters`; khai báo nó trong mục `exporters` mà không đưa vào pipeline thì không có đường dữ liệu traces nào sử dụng nó.

Các processors chạy trước exporter. Vì vậy, sampling hoặc filter processor có thể loại span trước khi chúng đến storage. Batch processor có thể gom span thành lô trước khi ghi. Khi điều tra số lượng span bị thiếu, hãy xác định dữ liệu đã tới exporter chưa và có bị processor loại bỏ trước đó hay không.

Exporter chịu trách nhiệm chuyển dữ liệu tới storage theo giao diện được hỗ trợ. Nó không tự quyết định service nào được hiển thị trong UI, cũng không cung cấp API truy vấn. Nếu log exporter báo lỗi ghi, cần kiểm tra backend, quyền truy cập, kết nối, timeout và trạng thái storage.

## `jaeger_query`: đường đọc và API truy vấn

`jaeger_query` là extension cung cấp khả năng truy vấn Jaeger. Nó đọc dữ liệu trace từ backend đã cấu hình, rồi phục vụ các truy vấn như danh sách service, operation, tìm kiếm trace và lấy chi tiết một trace. Jaeger UI sử dụng các API này để hiển thị danh sách và timeline.

Ví dụ cấu hình query extension:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685
```

Trường `storage.traces` chọn backend chứa trace cần đọc. Trong ví dụ, query đọc từ `primary`. Endpoint HTTP thường được dùng cho UI và HTTP Query API; endpoint gRPC phục vụ các client tương thích. Cổng và interface bind có thể được thay đổi trong cấu hình triển khai. Khi chạy trong Kubernetes, cần kiểm soát Service, NetworkPolicy, TLS và quyền truy cập theo yêu cầu môi trường.

`jaeger_query` cần được khai báo và kích hoạt trong `service.extensions`. Nó không ghi span từ pipeline. Nếu query extension chạy bình thường nhưng trỏ tới backend rỗng hoặc khác backend mà exporter đang ghi, UI có thể không tìm thấy trace dù receiver đã tiếp nhận dữ liệu.

## Ghép ba component trong một cấu hình

Ví dụ sau minh họa một tiến trình Jaeger v2 nhận OTLP, gom batch, ghi vào memory storage và mở Query API. Cấu hình backend memory chỉ phù hợp cho môi trường học hoặc thử nghiệm ngắn.

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: primary
    http:
      endpoint: 0.0.0.0:16686
    grpc:
      endpoint: 0.0.0.0:16685

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Hãy đọc cấu hình theo ba lớp:

1. **Khai báo component:** `extensions`, `receivers`, `processors` và `exporters` mô tả cấu hình của từng component.
2. **Kích hoạt extension và nối pipeline:** `service.extensions` bật storage và query; `service.pipelines.traces` nối OTLP receiver với processors và storage exporter.
3. **Chia sẻ backend:** `jaeger_storage` tạo backend có tên `primary`; exporter ghi vào `primary`; query đọc trace từ `primary`.

Tên component trong YAML phải đúng với component được Jaeger v2 build và đăng ký. Khi triển khai, hãy kiểm tra cấu hình mẫu và tài liệu của đúng phiên bản vì loại backend, tùy chọn và component khả dụng có thể thay đổi giữa các bản phát hành. Không dùng đoạn minh họa này như một cấu hình production hoàn chỉnh: nó chưa thể hiện TLS, xác thực, tài nguyên, retention bền vững, backup hay chính sách vận hành.

## Quy tắc kết nối backend giữa đường ghi và đường đọc

Một cấu hình đúng phải bảo đảm exporter và query cùng tham chiếu tới backend chứa trace cần truy vấn. Có thể dùng nhiều backend với tên khác nhau, nhưng cần chủ động thiết kế dữ liệu được ghi vào đâu và query đọc từ đâu.

| Cấu hình | Hành vi | Hệ quả khi kiểm tra |
|---|---|---|
| Exporter ghi `primary`, query đọc `primary` | Đường ghi và đọc dùng chung backend | Trace được ghi có thể tìm thấy qua Query API nếu pipeline và backend hoạt động |
| Exporter ghi `primary`, query đọc `archive` | Hai component dùng hai backend khác nhau | UI không thấy trace vừa ghi vào `primary` |
| Exporter tham chiếu tên backend không tồn tại | Không thể khởi tạo hoặc ghi theo cấu hình mong muốn | Xem lỗi cấu hình component và log khởi động/export |
| Query tham chiếu backend không tồn tại | Query không thể đọc nguồn trace dự kiến | Kiểm tra lỗi khởi tạo query và tên backend |
| Cả hai dùng memory backend | Đọc được dữ liệu trong vòng đời tiến trình | Dữ liệu có thể mất sau restart hoặc khi đạt giới hạn giữ trace |

Đừng chỉ kiểm tra tên backend. Nếu exporter và query cùng tham chiếu một tên, vẫn cần xác nhận cấu hình tên đó trỏ tới đúng cluster, database, namespace hoặc tenant. Hai cấu hình có tên giống nhau ở hai môi trường hoặc hai tiến trình độc lập không tự động chia sẻ dữ liệu.

## Phân biệt lỗi ingest, lỗi ghi và lỗi truy vấn

Khi trace không xuất hiện trong UI, tách điều tra thành ba câu hỏi:

1. **Span đã tới pipeline chưa?** Kiểm tra ứng dụng, SDK exporter, OTLP receiver và metric nhận dữ liệu. Nếu receiver không nhận, xem endpoint, protocol, TLS, DNS, port và network policy.
2. **Exporter đã ghi span chưa?** Kiểm tra processor, sampling, filter, log lỗi exporter, trạng thái backend và số liệu ghi. Nếu span bị loại trước exporter, sửa storage không giải quyết được vấn đề.
3. **Query đang đọc đúng dữ liệu chưa?** Kiểm tra `jaeger_query.storage.traces`, tên backend, endpoint query, time range, service filter, quyền truy cập và tình trạng backend.

Bảng dưới đây gợi ý điểm bắt đầu:

| Triệu chứng | Component cần kiểm tra trước | Nguyên nhân có thể gặp |
|---|---|---|
| Không có dữ liệu nhận vào | OTLP receiver và SDK exporter | Sai endpoint/protocol, kết nối bị chặn, SDK chưa khởi tạo hoặc sampling tại nguồn |
| Receiver nhận span nhưng storage không tăng | Processors và `jaeger_storage_exporter` | Filter/sampling loại span, exporter sai backend, lỗi ghi hoặc storage quá tải |
| Exporter ghi thành công nhưng UI trống | `jaeger_query` | Query đọc backend khác, sai tenant/time range hoặc query không kết nối được storage |
| UI có trace nhưng thiếu một số span | Pipeline và backend | Sampling, processor filter, export lỗi từng phần hoặc dữ liệu hết retention |
| Trace biến mất sau khi restart | Loại backend do `jaeger_storage` cấu hình | Đang dùng memory hoặc storage không bền vững |
| Query chậm trong khi ingest bình thường | `jaeger_query` và backend | Backend thiếu tài nguyên, truy vấn rộng, index hoặc giới hạn kết nối chưa phù hợp |

Khi có thể, tạo một trace kiểm thử với `service.name`, operation và thời điểm dễ nhận biết. Theo dõi cùng trace đó qua receiver, exporter và query để tìm chặng đầu tiên không còn dữ liệu. Cách này giúp phân biệt “không ghi được” với “đã ghi nhưng không truy vấn được”.

## Thực hành kiểm chứng cấu hình

### Bài 1: xác nhận đường ghi và đọc

1. Chạy Jaeger v2 với cấu hình local có `jaeger_storage`, `jaeger_storage_exporter` và `jaeger_query` cùng trỏ tới backend `primary`.
2. Gửi một request từ ứng dụng đã instrument và xác nhận OTLP receiver nhận dữ liệu.
3. Mở Jaeger UI, chọn service và tìm trace vừa tạo.
4. Mở trace, xác nhận Trace ID, các span và attributes đã gửi.
5. Khởi động lại tiến trình để quan sát sự khác nhau giữa memory storage và backend bền vững.

### Bài 2: mô phỏng cấu hình lệch backend

Trong môi trường thử nghiệm, cấu hình exporter ghi vào `primary` nhưng query đọc từ một backend khác đã khai báo. Gửi một trace mới và quan sát việc query không tìm thấy trace đó. Khôi phục query về `primary`, chạy lại tìm kiếm và xác nhận trace xuất hiện. Không thực hiện thử nghiệm này trên môi trường production đang phục vụ người dùng.

### Bài 3: xác định lỗi thuộc component nào

Thử từng tình huống riêng trong local: đổi sai OTLP endpoint, cấu hình sai tên backend exporter, cấu hình sai backend query và dùng memory storage rồi restart. Với mỗi lần, ghi lại log, metric và biểu hiện trong UI. Gắn mỗi biểu hiện với đúng component và xác định tín hiệu nào chứng minh lỗi xảy ra ở chặng đó.

## Checklist review cấu hình

- [ ] `jaeger_storage` khai báo backend có tên rõ ràng và loại backend được hỗ trợ.
- [ ] `jaeger_storage` và `jaeger_query` được kích hoạt trong `service.extensions`.
- [ ] `jaeger_storage_exporter` được khai báo và nối vào traces pipeline.
- [ ] `trace_storage` của exporter tham chiếu đúng tên backend.
- [ ] `jaeger_query.storage.traces` tham chiếu backend chứa các trace cần đọc.
- [ ] Receiver OTLP, processor và exporter nằm trong đúng pipeline `traces`.
- [ ] Log khởi động không có lỗi tạo component hoặc kết nối storage.
- [ ] Đã gửi trace kiểm thử và tìm thấy trace bằng Query API hoặc UI.
- [ ] Backend production có retention, backup, bảo mật, capacity và cảnh báo phù hợp.
- [ ] Đã xác minh hành vi sau restart và trong tình huống storage tạm thời không khả dụng.

## Nguyên tắc ghi nhớ

`jaeger_storage` quản lý backend; `jaeger_storage_exporter` ghi span từ pipeline; `jaeger_query` đọc backend để phục vụ API và UI. Ba component có thể cùng tham chiếu một backend được đặt tên, nhưng chúng không thay thế trách nhiệm của nhau. Khi trace không hiển thị, hãy kiểm tra lần lượt dữ liệu vào pipeline, kết quả ghi của exporter và backend mà query đang đọc.

## Tài liệu tham khảo

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — kiến trúc, cấu hình và vận hành Jaeger v2.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — quan hệ giữa ingest, storage và query.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu trúc component và pipeline theo phiên bản.
- [OpenTelemetry Collector Configuration](https://opentelemetry.io/docs/collector/configuration/) — khai báo component, kích hoạt extension và nối pipeline.
