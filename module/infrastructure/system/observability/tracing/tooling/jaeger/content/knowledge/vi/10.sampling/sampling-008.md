# Quan hệ giữa adaptive_sampling processor, kho chiến lược và remote_sampling

Jaeger v2 có thể điều chỉnh tỷ lệ lấy mẫu theo lưu lượng thực tế bằng **adaptive sampling**. Cơ chế này gồm ba phần phối hợp: `adaptive_sampling` processor quan sát trace đi vào pipeline và tính dữ liệu lưu lượng; kho chiến lược (`sampling_store`) lưu số liệu quan sát cùng xác suất lấy mẫu đã tính; `remote_sampling` extension cung cấp chiến lược qua API để các SDK áp dụng khi bắt đầu trace.

Ba phần này không làm cùng một việc. Processor không trực tiếp quyết định giữ hay bỏ từng trace ở phía ứng dụng. Nó tính xác suất phù hợp với mục tiêu lưu lượng. Kho chiến lược chia sẻ dữ liệu và kết quả tính toán giữa các thành phần Jaeger. Remote sampling extension phục vụ xác suất đó cho client. Quyết định head sampling cuối cùng được thực hiện bởi sampler trong SDK theo chiến lược mà client nhận được.

## 1. Ba thành phần và trách nhiệm của từng thành phần

| Thành phần | Vai trò | Dữ liệu đầu vào/đầu ra |
|---|---|---|
| `adaptive_sampling` processor | Quan sát trace đã đến pipeline, tổng hợp lưu lượng theo service và operation, tham gia tính xác suất lấy mẫu | Nhận span từ pipeline; ghi số liệu lưu lượng vào kho chiến lược và phối hợp với tiến trình tính xác suất |
| `sampling_store` | Lưu dữ liệu lưu lượng quan sát được và xác suất lấy mẫu đã tính | Được cấu hình dưới Jaeger storage extension và tham chiếu bằng tên từ `remote_sampling` |
| `remote_sampling` extension | Cung cấp HTTP/gRPC Remote Sampling API để client lấy chiến lược | Đọc xác suất đã tính từ kho, chuyển thành chiến lược theo giao thức Jaeger và trả về cho client |
| Sampler trong SDK | Quyết định lấy mẫu khi trace bắt đầu | Nhận chiến lược remote, áp dụng xác suất hoặc rate limit rồi ghi cờ sampling vào trace context |

Luồng tổng quát:

```text
Ứng dụng / OpenTelemetry SDK
        |
        | 1. Lấy chiến lược từ Remote Sampling API
        v
Jaeger remote_sampling extension
        |
        | đọc chiến lược đã tính
        v
      sampling_store
        ^
        | ghi throughput và xác suất
        |
adaptive_sampling processor
        ^
        | quan sát root span trong pipeline traces
        |
Ứng dụng -- OTLP --> Jaeger receiver --> processors --> storage exporter
```

Sơ đồ có hai luồng liên quan nhưng khác chiều: trace đi từ ứng dụng vào Jaeger để processor quan sát; chiến lược lấy mẫu đi từ Jaeger về SDK qua remote sampling API. Chính sách được tập trung ở backend, còn quyết định head sampling diễn ra tại nơi tạo trace.

## 2. Adaptive sampling hoạt động như thế nào?

Adaptive sampling quan sát các trace Jaeger tiếp nhận và điều chỉnh xác suất cho từng cặp service/operation nhằm đưa số trace được thu thập về gần mục tiêu `target_samples_per_second`. Khi phát hiện service hoặc operation mới, Jaeger dùng `initial_sampling_probability` trong giai đoạn đầu, trước khi có đủ dữ liệu để tính xác suất thích hợp.

Về mặt kiến trúc, quá trình có thể hiểu qua ba bước:

1. **Aggregator:** processor trong pipeline quan sát root span. Mỗi root span đại diện cho một trace mới được gửi đến Jaeger. Số lượng được tổng hợp theo service name và span/operation name, sau đó định kỳ ghi số liệu throughput vào `sampling_store`.
2. **Post-aggregator:** đọc số liệu từ kho để hợp nhất dữ liệu do nhiều Collector replica ghi, tính xác suất lấy mẫu theo mục tiêu và ghi kết quả trở lại kho. Trong triển khai nhiều replica, cơ chế bầu chọn leader bảo đảm chỉ một post-aggregator thực hiện việc tính và ghi kết quả cuối; các replica còn lại duy trì trạng thái sẵn sàng tiếp quản khi leader thay đổi.
3. **Provider:** `remote_sampling` extension định kỳ đọc xác suất đã tính, chuyển thành chiến lược mà Jaeger Remote Sampling protocol hiểu được, lưu cache và phục vụ yêu cầu từ SDK.

Ví dụ, một service có operation `POST /orders` nhận nhiều request hơn operation `GET /catalog`. Nếu mục tiêu là giữ khoảng 5 trace/giây cho mỗi operation, Jaeger có thể tính xác suất thấp hơn cho operation có lưu lượng lớn và xác suất cao hơn cho operation ít lưu lượng. Mục tiêu là kiểm soát số trace được thu thập theo service/operation, không buộc mọi endpoint dùng cùng một tỷ lệ.

Một phép ước lượng trực quan là:

\[
p \approx \min\left(1,\frac{T}{R}\right)
\]

Trong đó \(T\) là số trace mục tiêu mỗi giây và \(R\) là tốc độ trace quan sát được mỗi giây cho nhóm service/operation. Đây chỉ là cách hình dung quan hệ giữa lưu lượng và xác suất; thuật toán thực tế còn có chu kỳ tổng hợp, dữ liệu lịch sử, làm mượt và các giới hạn riêng của implementation. Không dùng công thức này để thay thế kết quả mà Jaeger tính.

## 3. Sampling store lưu gì và vì sao cần nó?

`sampling_store` là backend lưu dữ liệu phục vụ adaptive sampling. Nó giữ hai nhóm thông tin chính:

- **Throughput đã quan sát:** số root span/trace được các Collector ghi nhận theo service và operation trong các khoảng thời gian tổng hợp.
- **Sampling probabilities:** xác suất lấy mẫu đã được tính cho từng service/operation và được provider sử dụng để tạo chiến lược remote sampling.

Đây là dữ liệu điều khiển sampling, có mục đích khác với trace storage dùng để truy vấn trace đầy đủ trong Jaeger UI. Trong cấu hình Jaeger, cả hai được quản lý thông qua `jaeger_storage` extension và backend được tham chiếu bằng tên. Một backend có thể được dùng cho nhiều vai trò nếu loại backend hỗ trợ; cần xác nhận khả năng tương thích của sampling store trước khi chọn.

Các loại sampling store được tài liệu Jaeger v2 liệt kê gồm `memory`, `cassandra`, `badger`, `elasticsearch` và `opensearch`. `memory` phù hợp cho triển khai all-in-one hoặc thử nghiệm vì dữ liệu nằm trong bộ nhớ tiến trình. Với hệ thống nhiều Collector replica, cần một backend dùng chung để các aggregator cùng ghi và post-aggregator đọc được số liệu toàn cụm. Hãy kiểm tra phiên bản Jaeger và cấu hình storage cụ thể trước khi triển khai.

Nếu mỗi replica dùng một kho memory riêng, mỗi replica chỉ nhìn thấy phần lưu lượng nó nhận. Kết quả tính toán có thể không phản ánh tổng lưu lượng toàn hệ thống và chiến lược được phục vụ có thể không nhất quán. Với môi trường phân tán, sampling store dùng chung là thành phần quan trọng để hợp nhất số liệu và phối hợp leader.

## 4. Remote sampling extension phân phối chiến lược ra sao?

Remote sampling là hình thức **head-based sampling**. SDK lấy chiến lược từ Jaeger backend, thường theo service và operation, rồi áp dụng khi trace bắt đầu. Cách này giúp nhóm vận hành thay đổi chính sách ở một nơi mà không phải phát hành lại cấu hình sampler riêng cho từng ứng dụng.

Jaeger `remote_sampling` extension cung cấp Remote Sampling API qua HTTP và gRPC. Cổng mặc định thường dùng là HTTP `5778` với endpoint `/sampling`, và gRPC `5779` với service `jaeger.api_v2.SamplingManager`; các endpoint có thể thay đổi theo cấu hình. Client cần hỗ trợ Jaeger Remote Sampling protocol hoặc dùng một thành phần tương thích để lấy và chuyển tiếp chiến lược.

Sau khi nhận chiến lược, SDK thực hiện quyết định lấy mẫu tại đầu trace. Nếu trace được chọn, cờ sampling được truyền trong trace context để các service downstream giữ quyết định nhất quán. Nếu trace không được chọn, các service phía sau thường không tự nâng nó thành sampled trace chỉ vì chúng có cấu hình khác; quyết định đầu trace ảnh hưởng đến toàn hành trình.

### Các kiểu chiến lược được phục vụ

Remote sampling hỗ trợ các loại chiến lược head sampler như:

| Kiểu | Cách hoạt động | Ví dụ |
|---|---|---|
| `probabilistic` | Chọn trace theo xác suất | `param: 0.1` tương đương khoảng 10% trace trong dài hạn |
| `ratelimiting` | Giới hạn số trace được chọn theo tốc độ, thường dùng mô hình leaky bucket | `param: 5` đặt mục tiêu khoảng 5 trace/giây |

Chiến lược rate limiting không được hỗ trợ cho operation-level strategies trong giao thức được mô tả; khi cần điều chỉnh theo endpoint, hãy dùng loại chiến lược được hỗ trợ cho cấp operation. Remote sampling cũng có chiến lược mặc định cho service chưa được khai báo cụ thể.

## 5. Hai cách tạo chiến lược: file tĩnh và adaptive

Remote sampling extension có thể phục vụ chiến lược theo hai cách chính:

| Cách | Nguồn chiến lược | Khi phù hợp |
|---|---|---|
| File-based | Đọc file JSON chứa `service_strategies` và `default_strategy`; file được tự động nạp lại khi nội dung thay đổi | Chính sách do vận hành kiểm soát, lưu lượng tương đối ổn định hoặc cần rollout chiến lược có review |
| Adaptive | Đọc xác suất do adaptive sampling engine tính và lưu trong `sampling_store` | Lưu lượng thay đổi thường xuyên và muốn giữ số trace gần mục tiêu theo service/operation |

Hai cách là hai nguồn chiến lược thay thế nhau trong cấu hình `remote_sampling`; không bật đồng thời `file` và `adaptive` trong cùng một cấu hình extension. Nếu không cung cấp cấu hình chiến lược, Jaeger có thể dùng chính sách mặc định với xác suất 0,001 (0,1%) theo tài liệu phiên bản hiện hành; hãy xác minh hành vi mặc định của bản Jaeger đang chạy.

Ví dụ file-based tối giản:

```yaml
extensions:
  remote_sampling:
    file:
      path: /etc/jaeger/sampling-strategies.json
    http:
    grpc:
```

Ví dụ JSON có chiến lược theo service và operation:

```json
{
  "service_strategies": [
    {
      "service": "orders-api",
      "type": "probabilistic",
      "param": 0.2,
      "operation_strategies": [
        {
          "operation": "POST /orders",
          "type": "probabilistic",
          "param": 0.5
        }
      ]
    }
  ],
  "default_strategy": {
    "type": "probabilistic",
    "param": 0.05
  }
}
```

Với ví dụ này, service `orders-api` có chiến lược mặc định 20%, còn operation `POST /orders` có chiến lược riêng 50%. Service không được liệt kê dùng default strategy 5%. Đây là cấu hình thủ công, không phải kết quả của adaptive sampling.

## 6. Cấu hình adaptive sampling trong Jaeger v2

Để adaptive sampling hoạt động, cần khai báo và kích hoạt đồng thời:

1. Backend trong `extensions.jaeger_storage.backends` có khả năng làm sampling store.
2. `remote_sampling.adaptive.sampling_store` tham chiếu đúng tên backend.
3. `remote_sampling.adaptive.initial_sampling_probability` đặt xác suất ban đầu cho service/operation mới.
4. `remote_sampling` được bật trong `service.extensions` để API được khởi động.
5. `adaptive_sampling` processor được khai báo và đặt trong pipeline traces.

Ví dụ cấu hình minh họa cho môi trường all-in-one dùng memory store:

```yaml
extensions:
  jaeger_storage:
    backends:
      sampling_backend:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: sampling_backend

  remote_sampling:
    adaptive:
      sampling_store: sampling_backend
      initial_sampling_probability: 0.1
    http:
    grpc:

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}
  adaptive_sampling: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: sampling_backend

service:
  extensions: [jaeger_storage, jaeger_query, remote_sampling]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch, adaptive_sampling]
      exporters: [jaeger_storage_exporter]
```

Đây là cấu hình rút gọn để giải thích mối liên hệ giữa các component. Cần kiểm tra backend memory và các component có trong binary Jaeger v2 cụ thể. Memory store phù hợp cho all-in-one/thử nghiệm; nó không chia sẻ trạng thái giữa các Pod độc lập và dữ liệu có thể mất khi tiến trình dừng. Cấu hình production cần backend sampling được hỗ trợ, có độ bền và khả năng chia sẻ phù hợp.

Processor có thể nhận các tùy chọn điều khiển mục tiêu, chẳng hạn `target_samples_per_second` (mục tiêu số trace được lấy mẫu mỗi giây cho mỗi operation) và `min_samples_per_second` (mức tối thiểu mong muốn cho operation có lưu lượng thấp). Ví dụ minh họa:

```yaml
processors:
  adaptive_sampling:
    target_samples_per_second: 1
    min_samples_per_second: 0.0166667
```

Giá trị mặc định và tập tùy chọn phụ thuộc phiên bản Jaeger v2. Hãy kiểm tra schema của binary đang triển khai trước khi thêm các trường này; cấu hình mẫu ở trên chỉ minh họa mục tiêu một trace/giây/operation và mức tối thiểu xấp xỉ một trace mỗi phút.

Điểm nối quan trọng là `sampling_backend`: tên này được khai báo một lần trong `jaeger_storage`, sau đó được tham chiếu bởi Query, storage exporter và `remote_sampling.adaptive.sampling_store`. Trong triển khai thực tế có thể tách backend trace storage và sampling store nếu cấu hình cùng loại backend hỗ trợ và mục tiêu vận hành yêu cầu. Dù chọn cách nào, `sampling_store` phải trỏ đến backend có khả năng lưu dữ liệu adaptive sampling.

## 7. Quan hệ giữa processor và remote sampling API

`adaptive_sampling` processor phải được thêm vào pipeline traces để quan sát dữ liệu thực tế. `remote_sampling` extension phải được bật để SDK có thể lấy chiến lược. Chỉ có processor mà không có extension thì Jaeger có thể tính xác suất nhưng không có endpoint Remote Sampling phục vụ client. Chỉ có extension adaptive mà không có processor thì không có số liệu throughput mới để tính xác suất thích nghi.

Tương tự, nếu `sampling_store` không được khai báo hoặc tên backend sai, adaptive engine không thể lưu/đọc dữ liệu cần thiết. Nếu backend không chia sẻ giữa các Collector replica, chiến lược không phản ánh tổng lưu lượng của cụm.

Processor nên quan sát trace trước những bước làm sai lệch số liệu cần tính. Ví dụ, filter loại bỏ root span trước `adaptive_sampling` có thể khiến processor nhìn thấy throughput thấp hơn lưu lượng thực mà Jaeger nhận. Hãy thiết kế thứ tự processor sao cho adaptive sampling có thể quan sát dữ liệu phù hợp với mục tiêu; nếu cần filter/redaction, đánh giá ảnh hưởng của nó đến thống kê và bảo vệ dữ liệu.

## 8. Adaptive sampling khác tail sampling như thế nào?

Hai cơ chế đều có thể giảm lượng trace lưu trữ nhưng quyết định ở thời điểm khác nhau:

| Tiêu chí | Adaptive + remote head sampling | Tail sampling processor |
|---|---|---|
| Thời điểm quyết định | SDK quyết định khi trace bắt đầu, dựa trên chiến lược remote đã lấy | Collector quyết định sau khi nhận các span của trace theo điều kiện cấu hình |
| Vai trò Jaeger | Tính xác suất và phân phối chiến lược | Thu thập span, giữ trạng thái và chọn trace để chuyển tiếp |
| Khả năng ưu tiên trace lỗi | Khó bảo đảm vì lỗi có thể chỉ xuất hiện sau quyết định đầu trace | Có thể giữ trace dựa trên status, duration hoặc thuộc tính khi đã quan sát đủ span |
| Chi phí | Giảm chi phí ghi và export từ ứng dụng khi trace bị loại ở head | Ứng dụng phải ghi/export nhiều hơn; Collector cần bộ nhớ và xử lý để chờ trace |
| Thành phần chính | `adaptive_sampling` processor, `sampling_store`, `remote_sampling` extension và SDK tương thích | `tail_sampling` processor cùng cơ chế định tuyến để các span của cùng trace đến đúng collector |

Adaptive sampling tối ưu số lượng trace được giữ theo lưu lượng service/operation. Tail sampling hữu ích khi cần quyết định dựa trên nội dung trace hoàn chỉnh, chẳng hạn giữ lỗi hoặc trace chậm. Có thể kết hợp các tầng lấy mẫu trong một kiến trúc, nhưng cần tính đến việc head sampling đã loại trace trước khi tail sampling có cơ hội quan sát.

## 9. Triển khai nhiều Collector replica và vai trò của kho dùng chung

Trong cụm có nhiều Jaeger Collector, mỗi replica quan sát phần lưu lượng được định tuyến đến nó. Aggregator của từng replica ghi throughput vào `sampling_store` dùng chung. Post-aggregator hợp nhất số liệu từ các replica rồi tính xác suất toàn cục. Cơ chế leader election phối hợp để chỉ một replica ghi kết quả xác suất cuối tại một thời điểm.

Provider của remote sampling extension định kỳ đọc xác suất đã tính từ kho và phục vụ client. Nếu nhiều replica cùng cung cấp Remote Sampling API, chúng cần đọc cùng kết quả đã tính để chiến lược trả về nhất quán. Cần cấu hình backend có khả năng truy cập từ mọi replica, quyền đọc/ghi, kết nối, timeout và giám sát storage.

Một số điểm vận hành:

- Không dùng memory store riêng lẻ cho mỗi Pod trong cụm nếu cần tính xác suất toàn cục.
- Dùng backend sampling được Jaeger hỗ trợ và cấu hình đúng tên trong `sampling_store`.
- Bảo đảm các replica dùng cùng cấu hình mục tiêu và cùng service/operation naming conventions.
- Theo dõi trạng thái leader, độ trễ cập nhật throughput và xác suất mới được ghi.
- Khi rolling update, bảo đảm đủ thời gian để tiến trình dừng có kiểm soát và không làm gián đoạn API sampling kéo dài.
- Kiểm tra các endpoint HTTP/gRPC của Remote Sampling API có được Service và NetworkPolicy cho phép client truy cập.

Nếu dùng OpenTelemetry Collector làm sidecar hoặc host agent, Collector có thể phục vụ cấu hình remote sampling tĩnh hoặc proxy yêu cầu đến Jaeger backend. Cách này giúp ứng dụng chỉ cần truy cập endpoint gần máy, nhưng cần kiểm tra phiên bản Collector và khả năng hỗ trợ Jaeger Remote Sampling protocol.

## 10. Chẩn đoán khi chiến lược không cập nhật hoặc SDK không áp dụng

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| SDK không lấy được chiến lược | Remote sampling extension chưa bật, sai endpoint hoặc client không hỗ trợ giao thức | Kiểm tra `service.extensions`, cổng HTTP/gRPC, endpoint `/sampling` và log client |
| API trả chiến lược mặc định | Chưa có chiến lược cho service hoặc adaptive engine chưa ghi xác suất | Kiểm tra `initial_sampling_probability`, service name và nội dung sampling store |
| Xác suất không thay đổi theo traffic | Processor chưa có trong pipeline hoặc không nhận được root span | Kiểm tra `service.pipelines.traces.processors`, trace ID/root span và log processor |
| Adaptive sampling khởi động lỗi | `sampling_store` sai tên hoặc backend không hỗ trợ | Đối chiếu tên backend trong `jaeger_storage` và log extension |
| Mỗi Collector đưa ra chiến lược khác nhau | Replica dùng kho riêng hoặc provider chưa đọc cùng kết quả | Kiểm tra cấu hình store dùng chung, kết nối và cache/provider |
| Service mới giữ tỷ lệ thấp/cao trong thời gian đầu | Đang dùng `initial_sampling_probability` trước khi đủ dữ liệu | Kiểm tra thời gian thu thập và chu kỳ tính xác suất |
| Số trace thực tế cao hơn mục tiêu | SDK chưa cập nhật chiến lược, nhiều instance dùng cấu hình cũ hoặc operation naming phân mảnh | Kiểm tra lần poll gần nhất, service/operation name và lưu lượng theo từng replica |
| Trace lỗi không được giữ | Head sampling đã loại trace trước khi lỗi xuất hiện | Cân nhắc tail sampling hoặc tăng xác suất cho luồng cần điều tra |

Quy trình kiểm tra:

1. Xác nhận `adaptive_sampling` có trong pipeline traces và `remote_sampling` có trong `service.extensions`.
2. Kiểm tra `sampling_store` tham chiếu đúng backend và backend đang hoạt động.
3. Xác nhận processor quan sát được root span với `service.name` và operation ổn định.
4. Kiểm tra số liệu throughput và xác suất đã được ghi vào kho.
5. Gọi Remote Sampling API hoặc kiểm tra log client để xác nhận chiến lược được trả về.
6. Kiểm tra SDK có poll lại chiến lược và sampler có áp dụng nó cho trace mới không.
7. Nếu chạy nhiều replica, kiểm tra shared store, leader election và trạng thái provider trên các replica.

Không dùng riêng số span trong Jaeger UI để kết luận adaptive sampling đã tính sai. Cần so sánh tốc độ request/trace đầu vào, xác suất đã phân phối, số trace được SDK lấy mẫu và số trace thực tế ghi vào storage trong cùng khoảng thời gian.

## 11. Bài thực hành: theo dõi xác suất từ processor đến SDK

Thực hiện trong môi trường thử nghiệm Jaeger v2 all-in-one với memory sampling store:

1. Bật `adaptive_sampling` trong pipeline traces và `remote_sampling.adaptive` với `sampling_store` cùng `initial_sampling_probability`.
2. Bật HTTP/gRPC Remote Sampling API và xác nhận endpoint có thể truy cập từ client thử nghiệm.
3. Cấu hình SDK tương thích Jaeger Remote Sampling protocol cho service `orders-api`.
4. Gửi một lượng request nhỏ đến operation `POST /orders`; quan sát trace đến Jaeger và số liệu adaptive sampling được tổng hợp.
5. Tăng lưu lượng trong khoảng thử nghiệm, đợi chu kỳ tính toán và provider cập nhật.
6. Kiểm tra chiến lược trả về cho `orders-api` và so sánh xác suất của operation với giai đoạn trước.
7. Giảm lưu lượng, tiếp tục quan sát để thấy chiến lược điều chỉnh theo dữ liệu mới.
8. Thử thêm một service mới để quan sát giai đoạn dùng `initial_sampling_probability` trước khi có đủ số liệu.

Ghi lại thời điểm gửi request, tốc độ đầu vào, service/operation, xác suất remote được trả về và số trace tìm thấy trong storage. Kết quả cần cho thấy processor tạo dữ liệu quan sát, store giữ dữ liệu và xác suất, extension phục vụ chiến lược, còn SDK thực hiện head sampling.

## 12. Checklist vận hành adaptive sampling

- [ ] `adaptive_sampling` processor được khai báo và nối vào pipeline traces.
- [ ] `remote_sampling` extension được khai báo và bật trong `service.extensions`.
- [ ] Cấu hình `adaptive` tham chiếu đúng `sampling_store`.
- [ ] Backend sampling thuộc loại được phiên bản Jaeger hỗ trợ.
- [ ] Môi trường nhiều replica dùng sampling store chia sẻ và có cơ chế phối hợp leader.
- [ ] `initial_sampling_probability` phù hợp cho service/operation mới.
- [ ] `target_samples_per_second` và các mục tiêu liên quan được thiết kế theo ngân sách trace.
- [ ] `service.name` và span/operation name ổn định, tránh cardinality cao.
- [ ] SDK hoặc Collector client hỗ trợ Jaeger Remote Sampling protocol và truy cập được API.
- [ ] Đã kiểm tra chiến lược trả về, chu kỳ cập nhật và xác suất được SDK áp dụng.
- [ ] Có cách xử lý riêng cho trace lỗi/trace chậm nếu head sampling có thể loại chúng trước khi biết kết quả.
- [ ] Có giám sát cho sampling store, processor, provider, API và số trace thực tế.

Adaptive sampling trong Jaeger v2 là một vòng phản hồi giữa dữ liệu trace đi vào và chiến lược được gửi ngược về SDK. `adaptive_sampling` processor quan sát lưu lượng, `sampling_store` chia sẻ số liệu cùng xác suất, còn `remote_sampling` extension cung cấp chiến lược cho sampler ở client. Khi ba phần được cấu hình đồng bộ và các SDK thực sự áp dụng chiến lược, Jaeger có thể điều chỉnh lượng trace theo service/operation để cân bằng khả năng điều tra với chi phí thu thập và lưu trữ.

## Tài liệu tham khảo

- [Jaeger v2 - Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 - Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 - APIs and Remote Sampling endpoints](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger adaptive sampling implementation notes](https://pkg.go.dev/github.com/jaegertracing/jaeger/internal/sampling/samplingstrategy/adaptive)
