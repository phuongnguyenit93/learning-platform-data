# Thời điểm bắt đầu, thời lượng và khoảng thời gian của trace

Khi đọc một trace trong Jaeger, ba khái niệm thường xuất hiện cùng nhau nhưng trả lời ba câu hỏi khác nhau:

- **Thời điểm bắt đầu (start time):** một span hoặc trace bắt đầu lúc nào?
- **Thời lượng (duration):** span hoặc trace kéo dài bao lâu?
- **Khoảng thời gian (time interval):** trace bao phủ đoạn thời gian nào trên dòng thời gian, từ mốc sớm nhất đến mốc muộn nhất?

Phân biệt được ba khái niệm này giúp đọc timeline chính xác, lọc trace theo thời gian hợp lý và xác định vì sao một trace không xuất hiện trong kết quả tìm kiếm. Trong Jaeger v2, dữ liệu thường được tạo bởi ứng dụng đã instrument bằng OpenTelemetry, chuyển đến Jaeger qua OTLP, đi qua pipeline tiếp nhận và xử lý, rồi được lưu trữ để truy vấn. Mốc thời gian của span bắt nguồn chủ yếu từ SDK và instrumentation trong ứng dụng; Jaeger hiển thị và truy vấn dữ liệu đó.

## 1. Ba khái niệm thời gian cần phân biệt

### Thời điểm bắt đầu

Thời điểm bắt đầu là một mốc tuyệt đối cho biết thao tác được ghi nhận bắt đầu lúc nào. Mỗi span có thời điểm bắt đầu riêng. Ví dụ, span xử lý HTTP có thể bắt đầu lúc `10:15:20.100 UTC`, còn span gọi cơ sở dữ liệu bắt đầu muộn hơn lúc `10:15:20.180 UTC`.

Mốc này thường được biểu diễn theo Unix epoch: số thời gian đã trôi qua kể từ `1970-01-01T00:00:00Z`. Vì vậy, timestamp không phụ thuộc vào cách viết ngày giờ theo múi giờ địa phương. Khi xem trên giao diện hoặc đối chiếu với log, hãy xác định múi giờ hiển thị và chuẩn hóa các mốc về UTC.

### Thời lượng

Thời lượng là khoảng thời gian một span tồn tại, được tính bằng hiệu giữa thời điểm kết thúc và thời điểm bắt đầu:

\[
\text{duration} = \text{end time} - \text{start time}
\]

Nếu một span bắt đầu lúc `10:15:20.100` và kết thúc lúc `10:15:20.450`, thời lượng của span là `350 ms`. Duration cho biết thao tác mất bao lâu; nó không cho biết thao tác xảy ra vào thời điểm nào nếu thiếu start time.

Trong một trace, Jaeger cũng hiển thị thời lượng tổng thể để người vận hành ước lượng thời gian xử lý của yêu cầu. Không nên cộng duration của tất cả span để tính thời lượng trace: nhiều span chạy song song hoặc lồng nhau nên thời gian của chúng chồng lấp.

### Khoảng thời gian bao phủ trace

Một trace có thể gồm nhiều span ở nhiều dịch vụ. Khoảng thời gian bao phủ trace là đoạn từ mốc bắt đầu sớm nhất của các span đến mốc kết thúc muộn nhất:

\[
\text{trace interval} = [\min(\text{span start}),\ \max(\text{span end})]
\]

Độ dài của khoảng bao phủ là:

\[
\text{trace duration} = \max(\text{span end}) - \min(\text{span start})
\]

Đây là khoảng trên đồng hồ, không phải tổng thời gian CPU hay tổng duration của các span. Nếu các span chạy song song, khoảng bao phủ có thể ngắn hơn tổng duration của chúng. Nếu có span bất thường nằm ngoài thời gian của span cha, khoảng bao phủ cũng có thể khác duration của root span. Khi phân tích, hãy kiểm tra cả cấu trúc cha-con lẫn các mốc thời gian.

## 2. Timestamp được biểu diễn trong OpenTelemetry và Jaeger

OpenTelemetry biểu diễn thời điểm bắt đầu và kết thúc của một span bằng hai trường `start_time_unix_nano` và `end_time_unix_nano` trong mô hình dữ liệu OTLP. Đây là số nanosecond tính từ Unix epoch. Trong dạng JSON của OTLP, các giá trị số nguyên lớn này thường được mã hóa thành chuỗi để tránh mất độ chính xác khi đi qua hệ thống chỉ hỗ trợ số nguyên hoặc số thực có độ chính xác giới hạn.

Ví dụ rút gọn về một span OTLP:

```json
{
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "name": "GET /orders/{id}",
  "startTimeUnixNano": "1796724000100000000",
  "endTimeUnixNano": "1796724000450000000"
}
```

Hai mốc trên tương ứng khoảng `2026-12-08T10:00:00.100Z` đến `2026-12-08T10:00:00.450Z`, tức `350 ms`. Ví dụ đã lược bỏ resource, instrumentation scope, span kind, attributes, status và quan hệ cha-con để tập trung vào thời gian.

Ứng dụng và OpenTelemetry SDK tạo timestamp khi instrumentation bắt đầu và kết thúc span. OTLP receiver trong pipeline Jaeger v2 tiếp nhận các giá trị đó. Các processor như `batch` thường gom dữ liệu để chuyển tiếp và không có mục đích đặt lại thời gian của span. Nếu cấu hình processor biến đổi dữ liệu, hãy kiểm tra quy tắc biến đổi có sửa timestamp hay không. Khi truy vấn, storage và Query Service sử dụng dữ liệu đã được tiếp nhận; thời điểm ghi vào storage có thể muộn hơn timestamp sự kiện.

Chú ý các đơn vị thường gặp:

| Biểu diễn | Đơn vị | Quy đổi |
|---|---|---:|
| OTLP `startTimeUnixNano`, `endTimeUnixNano` | Nanosecond (ns) | `1 ms = 1.000.000 ns` |
| Jaeger Query API `start`, `end` | Microsecond (µs) từ Unix epoch | `1 ms = 1.000 µs` |
| Duration hiển thị | Thường là đơn vị thời gian dễ đọc như ms hoặc s | Đọc đơn vị đi kèm giá trị |

Khi tự gọi Query API, cần chuyển đổi đúng đơn vị mà API yêu cầu. Nhầm nanosecond với microsecond có thể làm cửa sổ truy vấn lệch rất xa, khiến kết quả rỗng hoặc sai khoảng thời gian. Không tự suy ra đơn vị chỉ từ số chữ số; hãy kiểm tra hợp đồng của endpoint và phiên bản đang triển khai.

## 3. Đọc timeline của một trace

Mỗi span biểu diễn một thao tác trong một dịch vụ hoặc một thành phần. Root span thường đại diện cho yêu cầu ở điểm vào hệ thống; các span con thể hiện lời gọi dịch vụ, truy vấn cơ sở dữ liệu, thao tác cache hoặc công việc nội bộ. Trace kết nối chúng bằng trace ID và quan hệ cha-con.

Ví dụ, một yêu cầu xử lý đơn hàng có các span sau:

| Span | Bắt đầu (UTC) | Kết thúc (UTC) | Duration |
|---|---|---|---:|
| `gateway: GET /orders/42` | 10:00:00.100 | 10:00:00.900 | 800 ms |
| `inventory: reserve` | 10:00:00.180 | 10:00:00.480 | 300 ms |
| `pricing: calculate` | 10:00:00.200 | 10:00:00.700 | 500 ms |
| `inventory-db: UPDATE stock` | 10:00:00.250 | 10:00:00.350 | 100 ms |

Hai span `inventory` và `pricing` chồng lấp nhau. Tổng duration của bốn span là `1.700 ms`, nhưng khoảng bao phủ trace chỉ từ `10:00:00.100` đến `10:00:00.900`, tức `800 ms`. Vì vậy, không thể cộng duration để suy ra thời gian người dùng chờ.

Khi xem timeline trong Jaeger:

1. Bắt đầu từ root span để hiểu thời gian đầu-cuối của yêu cầu ở điểm vào.
2. Quan sát vị trí bắt đầu và kết thúc của từng span con để nhận biết tuần tự hay song song.
3. So sánh duration với span cha. Một span con dài bất thường có thể chiếm phần lớn thời gian chờ của yêu cầu.
4. Kiểm tra khoảng trống giữa các span. Khoảng trống có thể là thời gian chờ, lập lịch, xử lý chưa được instrument hoặc thiếu span do sampling hay mất dữ liệu.
5. Dùng service, operation, tags và quan hệ cha-con để xác định thành phần tạo ra độ trễ.

Timeline là cách quan sát thời gian của các thao tác đã được ghi nhận. Nó không tự chứng minh rằng phần thời gian không có span là lỗi của một dịch vụ cụ thể.

## 4. Lọc trace theo cửa sổ thời gian

Khi tìm trace trong Jaeger UI, người vận hành thường chọn một khoảng thời gian gần đây hoặc nhập khoảng bắt đầu và kết thúc, sau đó kết hợp với service, operation, tag và bộ lọc duration. Cửa sổ này xác định vùng thời gian mà truy vấn dùng để tìm dữ liệu. Trong truy vấn Jaeger, điều kiện thời gian gắn với thời điểm bắt đầu của trace theo dữ liệu mà storage lập chỉ mục; không nên mặc định rằng mọi trace có một span bất kỳ giao với cửa sổ đều sẽ được trả về.

Ví dụ, một trace bắt đầu lúc `09:58` và kết thúc lúc `10:04`. Nếu cửa sổ tìm kiếm là `10:00–10:05`, trace đó có thể không nằm trong kết quả nếu điều kiện tìm kiếm dựa trên thời điểm bắt đầu. Khi nghi ngờ trường hợp này, hãy mở rộng cửa sổ về trước, chẳng hạn `09:55–10:05`, rồi kiểm tra timeline của trace.

Các bộ lọc duration có ý nghĩa khác với cửa sổ thời gian:

- **Time range** chọn các trace theo mốc thời gian bắt đầu được truy vấn.
- **Min duration** loại trace ngắn hơn ngưỡng.
- **Max duration** loại trace dài hơn ngưỡng.
- **Lookback** xác định khoảng nhìn ngược từ thời điểm truy vấn hiện tại trong những chế độ tìm kiếm tương ứng.

Nếu một trace có duration `800 ms`, bộ lọc `min duration = 1 s` sẽ loại trace đó dù trace nằm đúng cửa sổ thời gian. Khi điều tra, nên bỏ các bộ lọc phụ trước, xác nhận cửa sổ thời gian và service, sau đó thêm lại từng điều kiện.

## 5. Vì sao timestamp có thể gây hiểu nhầm?

### Sai lệch đồng hồ giữa các máy

Các span trong cùng trace có thể được tạo trên nhiều node hoặc pod. Timestamp tuyệt đối được ghi trên từng máy, do đó sai lệch đồng hồ giữa các node có thể khiến một span con trông như bắt đầu trước span cha hoặc kết thúc sau span cha. Quan hệ cha-con trong trace context vẫn là bằng chứng về quan hệ gọi; thứ tự timestamp không nên được dùng một mình để kết luận thứ tự nhân quả khi đồng hồ chưa đồng bộ.

Trong Kubernetes, container thường dùng đồng hồ của node. Hãy kiểm tra đồng bộ thời gian của các node bằng dịch vụ thời gian của môi trường, ví dụ NTP hoặc Chrony. Múi giờ hiển thị khác nhau không đồng nghĩa đồng hồ bị lệch: Unix epoch vẫn là mốc UTC. Cần phân biệt sai lệch đồng hồ thực tế với việc chuyển đổi múi giờ khi xem log.

SDK có thể dùng đồng hồ monotonic để đo thời lượng trong cùng tiến trình, giúp duration ít bị ảnh hưởng bởi việc đồng hồ hệ thống được điều chỉnh. Tuy nhiên, khi so sánh timestamp tuyệt đối giữa nhiều máy, hệ thống vẫn cần đồng hồ wall-clock được đồng bộ.

### Trace đến muộn hoặc dữ liệu chưa được lưu

Timestamp của span mô tả lúc thao tác xảy ra; nó không phải thời điểm Jaeger nhận span. Pipeline có thể cần thời gian để nhận, xử lý, gom lô và ghi dữ liệu. Với tail sampling, collector có thể giữ các span trong bộ nhớ để chờ quyết định sampling, khiến trace xuất hiện trễ hơn. Vì vậy, truy vấn ngay sau khi gửi request có thể chưa thấy trace.

Nếu trace xuất hiện sau một khoảng chờ, hãy kiểm tra độ trễ ingest và trạng thái pipeline. Nếu trace không bao giờ xuất hiện, kiểm tra receiver OTLP, lỗi export, processor, exporter/storage và log của collector.

### Sampling và retention

Sampling có thể chủ động loại bỏ trace hoặc span trước khi dữ liệu đến Jaeger. Với head sampling ở SDK, trace không được chọn có thể không được gửi đi. Với tail sampling trong collector, trace chỉ được giữ khi thỏa điều kiện và quyết định sampling được đưa ra. Trường hợp một số span đến thiếu hoặc không đầy đủ cũng có thể làm timeline trông như bị đứt đoạn.

Retention của storage giới hạn thời gian dữ liệu được giữ. Một trace cũ có thể đã hết hạn và bị xóa dù timestamp ban đầu hợp lệ. Khi điều tra dữ liệu không tìm thấy, cần phân biệt trace nằm ngoài cửa sổ truy vấn, trace bị sampling, trace chưa ingest thành công và trace đã hết retention.

## 6. Quy trình chẩn đoán khi không tìm thấy trace

Thực hiện lần lượt các bước sau để thu hẹp nguyên nhân:

1. **Xác nhận thời điểm phát sinh request.** Ghi lại timestamp kèm múi giờ, tốt nhất chuẩn hóa thành UTC. Đối chiếu với log của ứng dụng và xác định sai số đồng hồ nếu có.
2. **Mở rộng time range về trước và sau.** Bao gồm cả thời gian request bắt đầu và khoảng trễ ingest dự kiến. Trace dài có thể bắt đầu trước cửa sổ mà bạn đang chọn.
3. **Bỏ tạm bộ lọc duration và tag.** Chỉ giữ service và cửa sổ đủ rộng để tránh tự loại kết quả.
4. **Kiểm tra sampling.** Xác minh cấu hình sampler ở SDK và tail sampling processor trong collector; kiểm tra trace có được chọn để export hay không.
5. **Kiểm tra đường đi OTLP.** Xác minh ứng dụng gửi đúng endpoint và giao thức, receiver đang hoạt động, pipeline có processor/exporter phù hợp và không có lỗi gửi dữ liệu.
6. **Kiểm tra storage và retention.** Xác nhận dữ liệu đã được ghi, backend còn giữ dữ liệu trong khoảng cần tìm và Query Service đang truy vấn đúng storage.
7. **Nếu tìm thấy trace nhưng timeline bất thường, kiểm tra clock skew.** So sánh thời gian trên các node tạo span và xem các processor có biến đổi timestamp hay không.

Một bảng triệu chứng giúp định hướng bước kiểm tra:

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Không có kết quả dù request đã chạy | Time range, service/operation, sampling, lỗi OTLP hoặc storage |
| Trace xuất hiện khi mở rộng cửa sổ về trước | Trace bắt đầu trước time range ban đầu |
| Trace chỉ xuất hiện sau một khoảng chờ | Độ trễ pipeline, batch, tail sampling hoặc ghi storage |
| Trace có span nhưng thiếu một nhánh | Sampling, export thất bại, instrumentation thiếu hoặc giới hạn xử lý |
| Span con hiển thị trước span cha | Clock skew giữa các node hoặc timestamp bị biến đổi |
| Trace bị loại dù đúng thời gian | Min/max duration, tag hoặc điều kiện tìm kiếm khác |
| Trace cũ không còn trong kết quả | Retention hoặc dữ liệu đã bị xóa |

## 7. Thực hành: tính thời lượng và chọn cửa sổ tìm kiếm

Giả sử log ứng dụng ghi nhận request bắt đầu lúc `2026-12-08T10:00:00.100Z`. Jaeger hiển thị root span kết thúc lúc `10:00:00.900Z` và một span gọi dịch vụ kết thúc lúc `10:00:00.700Z`.

- Duration của root span: `10:00:00.900 - 10:00:00.100 = 800 ms`.
- Duration của span dịch vụ cần tính từ start và end riêng của chính span đó; không lấy thời điểm bắt đầu của root span làm start của span con.
- Khoảng bao phủ trace kết thúc tại mốc kết thúc muộn nhất trong các span, nên trong ví dụ này là `10:00:00.900Z` nếu không có span nào khác kết thúc muộn hơn.

Nếu tìm kiếm trong cửa sổ `10:00:01.000–10:05:00.000`, trace bắt đầu lúc `10:00:00.100Z` có thể bị bỏ qua vì bắt đầu trước cửa sổ, dù request chỉ vừa kết thúc trước đó. Hãy dịch mốc bắt đầu của cửa sổ về trước và kiểm tra lại.

Khi đối chiếu dữ liệu OTLP với Jaeger Query API, hãy đổi đơn vị có chủ đích. Ví dụ, duration `350 ms` tương đương `350.000 µs` hoặc `350.000.000 ns`. Không đưa giá trị nanosecond trực tiếp vào tham số API đang chờ microsecond.

## 8. Những nguyên tắc cần nhớ khi vận hành Jaeger v2

- Timestamp của span được tạo tại ứng dụng/SDK; thời điểm collector nhận hoặc storage ghi dữ liệu là một mốc khác.
- Duration của span là hiệu giữa end time và start time của chính span đó.
- Khoảng bao phủ trace chạy từ span bắt đầu sớm nhất đến span kết thúc muộn nhất; các span song song khiến tổng duration khác khoảng bao phủ.
- Time range của truy vấn cần được chọn theo thời điểm bắt đầu mà storage dùng để tìm trace. Mở rộng cửa sổ về trước khi điều tra trace dài hoặc request bắt đầu sát ranh giới.
- OTLP dùng Unix nanosecond cho timestamp; Jaeger Query API dùng Unix microsecond cho tham số `start` và `end`. Luôn kiểm tra đơn vị ở ranh giới tích hợp.
- Đồng bộ đồng hồ giữa các node để timeline phản ánh đúng thứ tự thời gian. Dùng quan hệ cha-con và trace context để hiểu luồng gọi khi timestamp giữa các máy có sai lệch.
- Sampling, lỗi pipeline, độ trễ ingest và retention đều có thể làm trace vắng mặt. Không kết luận ngay rằng ứng dụng không phát sinh trace chỉ từ một lần tìm kiếm rỗng.

Khi đọc một trace, hãy bắt đầu bằng start time và duration của root span, sau đó xem từng span con trên timeline. Khi tìm kiếm, xác nhận cửa sổ thời gian và đơn vị trước khi điều tra sampling hoặc pipeline. Cách làm này giúp tách vấn đề về thời gian khỏi vấn đề tiếp nhận, lưu trữ và truy vấn dữ liệu trong Jaeger v2.
