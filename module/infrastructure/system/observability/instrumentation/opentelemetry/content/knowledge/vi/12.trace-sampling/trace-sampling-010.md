# Trace đến muộn, chưa đầy đủ và thời gian chờ quyết định

Tail sampling cho phép OpenTelemetry Collector chọn trace sau khi đã nhận các span, dựa trên thông tin như lỗi, thời lượng hoặc thuộc tính. Cách này hữu ích khi cần giữ trace lỗi hoặc trace chậm, vì những thông tin đó thường chỉ xuất hiện sau khi thao tác hoàn tất.

Tuy nhiên, các span của một trace không nhất thiết đến Collector cùng lúc hoặc đúng thứ tự. Một dịch vụ có thể gửi span sớm, trong khi dịch vụ khác gửi span muộn do xử lý bất đồng bộ, hàng đợi, batch exporter hoặc độ trễ mạng. Vì vậy, tail sampler cần một khoảng chờ để tập hợp dữ liệu trước khi quyết định. Trong OpenTelemetry Collector, khoảng chờ này được cấu hình bằng `decision_wait`.

Khoảng chờ quá ngắn có thể khiến Collector quyết định trên trace chưa đầy đủ. Khoảng chờ quá dài làm tăng thời gian xuất dữ liệu và lượng trace phải giữ trong bộ nhớ. Thiết kế tốt cần cân bằng độ đầy đủ của trace, độ trễ quyết định, throughput và giới hạn tài nguyên.

## 1. Vì sao span của cùng trace đến lệch thời điểm?

Một trace thường đi qua nhiều dịch vụ và thành phần. Mỗi tiến trình có SDK, processor, exporter và hàng đợi riêng. Span được kết thúc ở các thời điểm khác nhau, sau đó mới được gom lô và gửi đến Collector.

Các nguyên nhân phổ biến:

- Dịch vụ downstream xử lý lâu hơn dịch vụ upstream.
- Một span thuộc tác vụ bất đồng bộ hoặc message consumer chỉ được tạo sau khi message được xử lý.
- BatchSpanProcessor chờ đủ batch hoặc đến chu kỳ export.
- Exporter retry khi Collector tạm thời không truy cập được.
- Mạng, proxy hoặc gateway tạo độ trễ khác nhau trên từng đường truyền.
- Một trace có các nhánh song song, hoàn tất ở những thời điểm khác nhau.

Do đó, span có timestamp xảy ra sớm có thể đến Collector sau span có timestamp muộn hơn. Thứ tự nhận dữ liệu không nhất thiết trùng với thứ tự thao tác xảy ra.

```mermaid
sequenceDiagram
    participant A as order-service
    participant B as inventory-service
    participant C as payment-service
    participant T as Tail-sampling Collector
    A->>T: Span order.submit
    A->>B: Request inventory
    B->>T: Span inventory.reserve
    A->>C: Request payment
    Note over C: Xử lý chậm / retry
    C->>T: Span payment.authorize (đến muộn)
    Note over T: Đợi decision_wait rồi đánh giá trace
    T->>T: Áp dụng sampling policies
```

Nếu Collector quyết định quá sớm sau khi chỉ nhận span từ `order-service` và `inventory-service`, nó có thể chưa thấy lỗi ở `payment-service`. Khi đó, chính sách “giữ trace có lỗi” có thể bỏ lỡ trace đáng lẽ cần giữ.

## 2. Trace chưa đầy đủ và trace đến muộn

Hai tình huống này có liên quan nhưng khác nhau.

**Trace chưa đầy đủ tại thời điểm quyết định** nghĩa là Collector mới nhận được một phần span của trace. Các span còn lại có thể đang trên đường gửi, đang nằm trong batch queue hoặc chưa kết thúc.

**Trace đến muộn** thường chỉ tình huống một hoặc nhiều span xuất hiện sau khi Collector đã nhận các span khác, thậm chí sau khi tail sampler đã đưa ra quyết định cho trace đó.

Ngoài ra, trace có thể thiếu span vĩnh viễn do:

- Head sampler ở SDK đã DROP span trước khi gửi.
- Exporter hoặc network làm mất dữ liệu sau khi retry hết hạn.
- Collector quá tải hoặc loại dữ liệu do giới hạn bộ nhớ.
- Một dịch vụ không propagate trace context nên span trở thành trace khác.
- Các span được gửi đến những Collector tail-sampling instance khác nhau.
- Một tiến trình bị dừng trước khi flush dữ liệu.

Tail sampling không thể khôi phục span chưa từng được gửi đến Collector. Nó chỉ quyết định trên dữ liệu mà nó nhận được trong cửa sổ chờ.

## 3. decision_wait hoạt động như thế nào?

`decision_wait` là thời gian tail-sampling processor chờ để thu thập thêm span của một trace trước khi đánh giá các policy và đưa ra quyết định.

Khi Collector nhận span đầu tiên của một trace, processor bắt đầu theo dõi trace đó. Các span tiếp theo có cùng Trace ID được thêm vào dữ liệu đang chờ. Khi cửa sổ `decision_wait` kết thúc, processor đánh giá trace theo các policy đã cấu hình.

Ví dụ, nếu `decision_wait: 30s`, Collector có khoảng 30 giây kể từ khi bắt đầu theo dõi trace để nhận thêm span trước khi đưa ra quyết định. Đây là cửa sổ chờ tại tail sampler, không phải timeout của request và cũng không phải thời gian tối đa mà ứng dụng được phép xử lý.

```mermaid
flowchart TD
    A[Nhận span đầu tiên của trace] --> B[Bắt đầu decision_wait]
    B --> C[Thu thập thêm span cùng Trace ID]
    C --> D{Cửa sổ chờ đã hết?}
    D -->|Chưa| C
    D -->|Rồi| E[Đánh giá sampling policies]
    E --> F{Trace được chọn?}
    F -->|Có| G[Export trace đã giữ]
    F -->|Không| H[Loại trace]
```

Một trace có thể vẫn đang chạy khi cửa sổ kết thúc. Tail sampler không có tín hiệu phổ quát cho biết “trace này đã hoàn tất tuyệt đối”; `decision_wait` là giới hạn chờ thực tế để đưa ra quyết định trong điều kiện dữ liệu đến không đồng bộ.

## 4. Chọn decision_wait quá ngắn hoặc quá dài

| Cấu hình | Lợi ích | Rủi ro |
| --- | --- | --- |
| Quá ngắn | Quyết định nhanh, giữ ít dữ liệu trong bộ nhớ | Bỏ lỡ span đến muộn, đánh giá trace thiếu dữ liệu |
| Quá dài | Có thêm cơ hội nhận span từ nhánh chậm | Tăng độ trễ export, số trace chờ và áp lực bộ nhớ |
| Phù hợp | Cân bằng độ đầy đủ và độ trễ | Cần đo theo traffic và topology thực tế |

Không nên chọn `decision_wait` chỉ dựa trên thời lượng HTTP request trung bình. Cần quan sát độ lệch giữa thời điểm span đầu tiên đến Collector và thời điểm các span quan trọng cuối cùng đến.

Ví dụ, nếu 99% span của trace đến trong vòng 12 giây sau span đầu tiên, cửa sổ 20–30 giây có thể là điểm khởi đầu để thử nghiệm. Đây chỉ là cách minh họa; giá trị thực tế phải dựa trên phân phối arrival delay, throughput, bộ nhớ và yêu cầu vận hành.

Cũng cần phân biệt:

- **Span duration:** thời gian thao tác từ start đến end.
- **Arrival delay:** thời gian từ khi span kết thúc hoặc được phát ra đến khi Collector nhận được.
- **Decision wait:** khoảng chờ tail sampler tính từ khi bắt đầu theo dõi trace.
- **Export delay:** thời gian từ khi có quyết định đến khi dữ liệu đến backend.

Một span có duration ngắn vẫn có thể đến rất muộn do batch, retry hoặc mạng. Ngược lại, một span dài có thể đến Collector sớm nếu exporter gửi dữ liệu ngay sau khi span kết thúc.

## 5. Cấu hình tail_sampling processor

Tail sampling thường được triển khai trong OpenTelemetry Collector Contrib hoặc một distribution có đóng gói tail-sampling processor. Ví dụ cấu hình rút gọn:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 30s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]

      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1500

      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

  batch:

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/backend]
```

Đây là cấu hình minh họa. Các giá trị `num_traces`, `expected_new_traces_per_sec` và `decision_wait` cần được sizing theo lưu lượng, số span trung bình mỗi trace và giới hạn bộ nhớ. `insecure: true` chỉ phù hợp với môi trường thử nghiệm được kiểm soát; production cần TLS và xác thực phù hợp.

Trong ví dụ, các policy giữ trace có status ERROR, trace vượt ngưỡng latency hoặc một tỷ lệ trace nền. Tail-sampling processor kết hợp các policy theo quy tắc của processor; với các policy độc lập thông thường, trace khớp bất kỳ policy nào sẽ được giữ. Cần kiểm tra tài liệu của đúng phiên bản Collector và cấu hình policy phức hợp nếu cần logic AND/OR phức tạp hơn.

## 6. num_traces và expected_new_traces_per_sec

Ngoài `decision_wait`, tail sampler cần bộ nhớ để giữ dữ liệu của các trace đang chờ quyết định.

- `num_traces` giới hạn số trace được giữ trong trạng thái chờ/được quản lý bởi processor.
- `expected_new_traces_per_sec` giúp processor ước lượng và cấp phát cấu trúc dữ liệu nội bộ theo tốc độ trace mới dự kiến.

Có thể ước lượng số trace đang chờ ở mức gần đúng bằng công thức `N ≈ R × W`.

Trong đó:

- `N`: số trace đồng thời nằm trong cửa sổ chờ.
- `R`: số trace mới mỗi giây.
- `W`: thời gian chờ tính bằng giây.

Ví dụ, với 800 trace mới mỗi giây và cửa sổ chờ 30 giây, số trace chờ trung bình có thể vào khoảng 24.000, chưa tính burst, trace có nhiều span, overhead và biên an toàn.

Đây chỉ là ước lượng sizing ban đầu. Một trace có thể chứa nhiều span và kích thước payload khác nhau; do đó cần đo bộ nhớ thực tế thay vì chỉ dựa vào số lượng trace.

Nếu capacity quá nhỏ so với tốc độ đến và cửa sổ chờ, processor có thể không giữ được đầy đủ dữ liệu để ra quyết định đúng. Theo dõi log cảnh báo, metric nội bộ và trạng thái dropped traces của Collector để phát hiện quá tải.

## 7. Trace đến sau khi đã có quyết định

Nếu span mới đến sau khi tail sampler đã quyết định cho Trace ID đó, processor phải xử lý nó theo trạng thái quyết định mà nó còn lưu giữ.

Một số phiên bản tail-sampling processor hỗ trợ decision cache để nhớ quyết định đã đưa ra cho trace sampled và non-sampled. Cache giúp span đến muộn tiếp tục tuân theo quyết định trước đó thay vì bị đánh giá như một trace hoàn toàn mới. Khả năng, tên trường và cách cấu hình cache phụ thuộc phiên bản processor/distribution đang triển khai.

Nếu không có decision cache hoặc quyết định đã bị loại khỏi cache:

- Span đến muộn có thể không được xử lý cùng cách với phần trace đã quyết định.
- Processor có thể xem dữ liệu đến sau như một trace mới hoặc không còn đủ trạng thái để ghép vào quyết định cũ, tùy implementation.
- Trace ở backend có thể thiếu span hoặc xuất hiện thành phần rời rạc.

Không nên giả định `decision_wait` tự bảo đảm mọi span tương lai đều được ghép vào trace. Cần kiểm tra hỗ trợ late-span và decision-cache của đúng phiên bản Collector, đồng thời cấu hình thời gian lưu quyết định phù hợp với độ trễ đến muộn quan sát được.

## 8. Tất cả span của một trace phải đến cùng tail sampler

Tail sampling cần nhìn thấy các span liên quan để đưa ra quyết định trên toàn trace. Nếu span của cùng Trace ID bị chia sang nhiều Collector instance độc lập, mỗi instance chỉ thấy một phần dữ liệu.

Ví dụ:

- Span server đến Collector A.
- Span database đến Collector B.
- Span payment đến Collector C.

Không Collector nào có đủ dữ liệu để đánh giá toàn bộ trace. Một instance có thể thấy trace không lỗi, trong khi instance khác chỉ thấy một span lỗi; quyết định có thể không nhất quán.

Vì vậy, kiến trúc thường đặt một tầng routing trước nhóm tail-sampling Collector. Tầng này định tuyến theo Trace ID để mọi span cùng trace đến cùng instance.

```mermaid
flowchart LR
    A[Application instances] --> B[OTLP receivers / gateway]
    B --> C{Route by Trace ID}
    C --> D[Tail sampler 1]
    C --> E[Tail sampler 2]
    C --> F[Tail sampler 3]
    D --> G[Backend]
    E --> G
    F --> G
```

OpenTelemetry Collector có thể dùng load-balancing exporter với routing key theo Trace ID để phân phối trace đến các tail-sampling gateway. Cần thiết kế discovery, health check và rebalance cẩn thận để không làm cùng trace đổi Collector giữa chừng trong cửa sổ chờ.

## 9. Head sampling có thể làm trace thiếu trước khi đến Collector

Tail sampling chỉ có thể chọn trong số span đã đến Collector. Nếu SDK ở một dịch vụ dùng head sampler DROP trace, span bị loại sẽ không được gửi đến Collector để tail sampler xem xét.

Điều này đặc biệt quan trọng nếu mục tiêu là “giữ mọi trace có lỗi”:

- Nếu root span đã bị DROP ở SDK, Collector không thể biết trace đó có lỗi về sau.
- Nếu một dịch vụ downstream nhận parent context không sampled và ParentBased sampler loại span con, Collector cũng không nhận được các span đó.
- Nếu head sampling quá thấp, tail sampling chỉ nhìn thấy một tập con đã bị lọc từ trước.

Để tail sampling có cơ hội chọn theo lỗi hoặc latency cuối cùng, cần cấu hình head sampling ở nguồn sao cho các trace cần đánh giá được gửi đến Collector. Có thể dùng tỷ lệ rộng hơn hoặc chính sách phù hợp với yêu cầu tải và chi phí. Điều này làm tăng dữ liệu vào Collector, nên cần capacity và bảo vệ tài nguyên tương ứng.

## 10. Clock skew không giống arrival delay

Đồng hồ giữa các máy có thể lệch nhau. Clock skew ảnh hưởng đến timestamp start/end và cách hiển thị timeline, nhưng không đồng nghĩa span đến Collector muộn.

Phân biệt:

- **Clock skew:** timestamp trên các máy không đồng bộ; span có thể hiển thị sai thứ tự thời gian.
- **Arrival delay:** span thực sự đến Collector sau một khoảng trễ kể từ khi được kết thúc hoặc gửi đi.
- **Out-of-order arrival:** Collector nhận span theo thứ tự khác với timestamp hoặc thứ tự thực thi.

Tăng `decision_wait` không sửa được đồng hồ lệch. Cần đồng bộ thời gian hệ thống bằng NTP hoặc cơ chế thời gian của hạ tầng, đồng thời theo dõi queue và exporter khi điều tra arrival delay.

## 11. Tính toán cửa sổ chờ theo dữ liệu thực tế

Để chọn `decision_wait`, nên thu thập thông tin về thời gian đến của span:

1. Đo thời điểm span được tạo/kết thúc ở nguồn nếu có telemetry vận hành phù hợp.
2. Đo thời điểm Collector nhận span.
3. Nhóm theo Trace ID để tính độ lệch giữa span đầu tiên và span cuối cùng đến.
4. Xem phân vị P50, P95, P99 và các outlier.
5. Xác định các luồng đặc biệt như batch, messaging, retry hoặc tác vụ dài hạn.
6. Chọn cửa sổ chờ bao phủ phần lớn độ lệch cần hỗ trợ.
7. Đo lại memory, queue, decision latency và số trace bị thiếu sau khi thay đổi.

Không nên chọn P99 một cách máy móc. Nếu một số trace có tác vụ kéo dài hàng giờ, tăng `decision_wait` lên hàng giờ có thể không khả thi. Những luồng dài hạn có thể cần mô hình trace khác, tách công việc thành trace độc lập hoặc dùng Span Link để liên kết thay vì giữ một trace mở vô hạn.

## 12. Theo dõi sức khỏe của tail sampler

Tail sampling làm tăng trạng thái cần giữ trong Collector. Ngoài metrics chung của Collector, cần quan sát các chỉ số và log liên quan đến processor theo phiên bản đang chạy.

Các tín hiệu vận hành nên theo dõi:

- Số trace đang chờ quyết định.
- Số trace được sampled và non-sampled.
- Số span/trace bị loại do giới hạn hoặc lỗi.
- Bộ nhớ và heap của Collector.
- CPU và thời gian xử lý policy.
- Queue của exporter và lỗi gửi backend.
- Throughput trace mới mỗi giây.
- Độ trễ từ khi nhận span đầu tiên đến khi quyết định.
- Số span đến muộn hoặc trace bị đánh giá thiếu nếu processor cung cấp số liệu này.

Tên metric nội bộ có thể thay đổi giữa phiên bản Collector. Hãy kiểm tra telemetry nội bộ của distribution đang dùng thay vì phụ thuộc vào tên metric không được đảm bảo ổn định.

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Trace lỗi không được giữ | Span chứa lỗi đến sau decision window | Tăng cửa sổ chờ sau khi đo arrival delay; xem xét decision cache |
| Trace thiếu span ở backend | Span đến sau quyết định hoặc chưa từng được gửi | Kiểm tra late-span behavior, exporter và head sampling |
| Trace bị chia giữa nhiều Collector | Routing không theo Trace ID | Dùng routing key Trace ID đến cùng tail sampler |
| Collector dùng nhiều bộ nhớ | decision_wait dài, throughput cao hoặc trace lớn | Sizing num_traces, giới hạn bộ nhớ và scale theo tải |
| Export trace chậm | Cửa sổ chờ dài hoặc batch/exporter queue lớn | Đo riêng decision delay và export delay |
| Tăng decision_wait nhưng không sửa timeline | Nguyên nhân là clock skew | Đồng bộ đồng hồ trên các host |
| Trace dài hạn luôn thiếu span cuối | Công việc vượt cửa sổ chờ | Điều chỉnh mô hình trace hoặc chính sách chờ có giới hạn |
| Trace không đến tail sampler dù đã cấu hình policy | Head sampler đã DROP ở SDK | Kiểm tra sampler tại nguồn và sampled flag |
| Các instance đưa quyết định khác nhau | Span cùng trace đi đến nhiều tail sampler | Routing nhất quán theo Trace ID |

## 14. Checklist triển khai tail sampling

- [ ] Xác định các policy cần dùng: lỗi, latency, thuộc tính hoặc tỷ lệ nền.
- [ ] Đo arrival delay giữa span đầu tiên và span cuối cùng của trace.
- [ ] Chọn `decision_wait` theo phân vị và yêu cầu vận hành.
- [ ] Sizing `num_traces` và `expected_new_traces_per_sec` theo throughput.
- [ ] Bảo đảm tất cả span cùng Trace ID đến cùng tail-sampling instance.
- [ ] Kiểm tra decision cache và late-span behavior theo phiên bản Collector.
- [ ] Xác nhận head sampling không loại trace cần tail sampler đánh giá.
- [ ] Theo dõi memory, CPU, queue, decision latency và dropped data.
- [ ] Phân biệt arrival delay với clock skew.
- [ ] Kiểm thử trace có nhánh chậm, retry, lỗi đến muộn và task bất đồng bộ.
- [ ] Xác định cách xử lý trace dài hạn vượt cửa sổ chờ.
- [ ] Kiểm tra backend nhận đủ span sau khi thay đổi cấu hình.

Tail sampling chỉ có thể đưa ra quyết định tốt khi Collector nhận được đủ dữ liệu trong cửa sổ chờ và mọi span của cùng trace được định tuyến nhất quán. `decision_wait` cần đủ dài để bao phủ độ trễ đến span quan trọng, nhưng không nên kéo dài tùy tiện vì sẽ tăng bộ nhớ và độ trễ xuất. Kết hợp đo arrival delay, sizing capacity, routing theo Trace ID và kiểm tra late-span behavior giúp ứng dụng Java/Spring Boot giữ được trace có giá trị mà vẫn kiểm soát được tài nguyên Collector.
