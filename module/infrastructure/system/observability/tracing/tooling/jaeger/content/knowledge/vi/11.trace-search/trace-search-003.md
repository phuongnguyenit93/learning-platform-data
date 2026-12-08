# Tìm theo ngưỡng thời lượng tối thiểu, tối đa

## Mục tiêu

Khi điều tra hiệu năng, tìm trace chỉ theo service và khoảng thời gian thường trả về quá nhiều kết quả. Bộ lọc thời lượng giúp thu hẹp danh sách theo độ dài của trace: tìm những request mất ít nhất một khoảng thời gian nhất định, hoặc loại các request quá dài để tập trung vào một vùng latency cụ thể.

Trong Jaeger v2, người vận hành có thể đặt ngưỡng thời lượng tối thiểu (`Min Duration`) và tối đa (`Max Duration`) khi tìm trace. Hai ngưỡng này là điều kiện tìm kiếm ở Query service. Chúng không thay đổi span đã lưu, không điều chỉnh sampling và không làm request chạy nhanh hơn. Chúng chỉ chọn những trace phù hợp để hiển thị trong kết quả tìm kiếm.

Bài viết thuộc module `OBSERVABILITY_TRACING_TOOLING_JAEGER`, nơi Jaeger v2 nhận trace qua OpenTelemetry/OTLP, lưu dữ liệu và hỗ trợ phân tích span, quan hệ service, sampling cùng các vấn đề vận hành. Sau bài học, bạn có thể:

- Dùng Min Duration và Max Duration trong Jaeger UI.
- Hiểu sự khác nhau giữa thời lượng trace và thời lượng của một span.
- Chọn đơn vị và ngưỡng phù hợp với câu hỏi điều tra.
- Kết hợp bộ lọc thời lượng với service, operation, tags và time range.
- Gọi Trace Search API bằng `minDuration` và `maxDuration`.
- Diễn giải kết quả đúng cách và tránh kết luận sai từ trace duration.

## Thời lượng trace được hiểu như thế nào?

Một trace gồm nhiều span liên quan với nhau. Các span có thể lồng nhau, chạy song song hoặc chờ các dependency khác nhau. Thời lượng trace biểu thị khoảng thời gian bao phủ hoạt động của trace, từ thời điểm bắt đầu sớm nhất tới thời điểm kết thúc muộn nhất trong tập span của trace.

```text
Khoảng thời gian (ms)  0         300       600       900
frontend server        [==============================] 0-900
inventory client          [==========]                 120-420
inventory server           [=======]                   150-350
payment client                          [==========]   500-820
payment server                            [========]   530-760
```

Trong ví dụ, trace bắt đầu khi `frontend` nhận request và kết thúc khi operation cuối cùng hoàn tất. Các span inventory và payment chạy bên trong khoảng thời gian đó. Thời lượng trace là khoảng bao phủ tổng thể, không phải tổng cộng duration của mọi span.

Ví dụ nếu frontend span kéo dài 900 ms, inventory span kéo dài 200 ms và payment span kéo dài 230 ms, không cộng ba giá trị thành 1.330 ms. Các span con nằm trong khoảng thời gian của span cha và có thể chồng lấn nhau. Cộng duration của tất cả span sẽ đếm trùng thời gian.

### Thời lượng trace khác thời lượng span

| Khái niệm | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| Trace duration | Khoảng thời gian bao phủ các span trong trace | Request hoặc workflow này mất tổng cộng bao lâu? |
| Span duration | Thời gian một operation cụ thể thực thi | Lời gọi database hoặc HTTP này mất bao lâu? |
| Service latency metric | Phân phối latency tổng hợp theo service/operation | Service có xu hướng chậm trong một khoảng thời gian không? |

Min Duration và Max Duration trên màn hình tìm kiếm Jaeger áp dụng cho thời lượng của trace được truy vấn, không phải bộ lọc duration độc lập cho từng span. Nếu cần tìm span database kéo dài hơn 500 ms trong các trace, hãy tìm trace phù hợp rồi mở timeline/chi tiết span để kiểm tra operation đó. Trace Search duration filter không thay thế truy vấn span-level hoặc metrics histogram.

## Min Duration và Max Duration

Hai trường tạo thành một khoảng thời lượng:

- **Min Duration:** chỉ tìm trace có duration từ ngưỡng tối thiểu trở lên.
- **Max Duration:** chỉ tìm trace có duration không vượt quá ngưỡng tối đa.
- **Cả hai:** tìm trace nằm trong khoảng giữa hai ngưỡng.

Ví dụ:

| Min Duration | Max Duration | Mục tiêu tìm kiếm |
|---|---|---|
| Để trống | Để trống | Không giới hạn theo duration |
| `500ms` | Để trống | Trace kéo dài từ khoảng nửa giây trở lên |
| Để trống | `2s` | Trace không dài hơn khoảng hai giây |
| `500ms` | `2s` | Trace có duration trong khoảng nửa giây đến hai giây |
| `5s` | `30s` | Workflow kéo dài từ 5 tới 30 giây |

Các ngưỡng là điều kiện lọc, không phải thời gian chờ của query hay timeout của ứng dụng. Nếu nhập cả hai, hãy bảo đảm Min Duration nhỏ hơn hoặc bằng Max Duration. Khoảng không hợp lý sẽ không trả về kết quả như mong muốn và cần được sửa trước khi kết luận dữ liệu không tồn tại.

## Đơn vị thời lượng và cách chọn ngưỡng

Jaeger nhận giá trị duration theo định dạng thời gian dễ đọc, ví dụ:

- `250us`: 250 micro giây.
- `10ms`: 10 mili giây.
- `500ms`: 500 mili giây.
- `2s`: 2 giây.
- `1m`: 1 phút.

Hãy dùng hậu tố đơn vị rõ ràng thay vì nhập một số trần. Một giá trị `500` không nói rõ là micro giây, mili giây hay giây và có thể không được parser chấp nhận như mong đợi. Khi dùng API, truyền duration ở dạng chuỗi có đơn vị và mã hóa URL nếu cần.

### Chọn ngưỡng theo mục tiêu điều tra

**Tìm request chậm:** đặt Min Duration gần ngưỡng latency cần điều tra, ví dụ `1s`, để chỉ giữ trace có duration từ một giây trở lên. Nếu SLO của endpoint là 300 ms, có thể bắt đầu với `300ms` hoặc một ngưỡng cao hơn để xem nhóm vượt mục tiêu.

**Tập trung vào vùng latency cụ thể:** đặt cả Min và Max. Ví dụ `500ms` tới `2s` giúp xem các request chậm vừa phải, trong khi loại các trace rất ngắn và các outlier kéo dài nhiều chục giây.

**Tìm trace ngắn:** chỉ đặt Max Duration, ví dụ `100ms`, để xem các request hoàn tất nhanh. Cách này hữu ích khi so sánh cấu trúc span của request nhanh và request chậm.

**Điều tra outlier rất dài:** đặt Min Duration lớn, ví dụ `10s`, rồi so sánh các trace trong kết quả để tìm dependency bất thường, retry hoặc thời gian chờ queue.

Không chọn ngưỡng chỉ dựa trên cảm giác. Dùng SLO, percentile latency của metrics, baseline của operation và thời điểm sự cố để đặt khoảng tìm kiếm có ý nghĩa.

## Tìm theo duration trong Jaeger UI

1. Mở Jaeger UI và vào trang **Search**.
2. Chọn service cần điều tra, ví dụ `checkout-service`.
3. Chọn operation nếu muốn giới hạn kết quả vào một endpoint hoặc operation cụ thể.
4. Chọn khoảng thời gian chứa request cần tìm, chẳng hạn Last 15 minutes hoặc một khoảng thời gian tùy chỉnh.
5. Nhập `Min Duration`, `Max Duration` hoặc cả hai theo đơn vị rõ ràng.
6. Có thể bổ sung tags để giới hạn status code, loại request hoặc metadata đã được instrument.
7. Chạy tìm kiếm và xem các trace thỏa điều kiện.
8. Mở một trace để kiểm tra timeline, span duration, service, attributes, events và status.

Tên nhãn và cách bố trí trường có thể khác nhẹ theo phiên bản Jaeger UI. Ý nghĩa của bộ lọc vẫn là giới hạn kết quả theo thời lượng trace. Nếu không thấy trường duration, xác nhận đang dùng Jaeger UI/Query tương thích và mở đúng Search view.

### Ví dụ điều tra latency

Giả sử `checkout-service` có SLO hoàn thành request trong 800 ms. Người vận hành nhận thấy tỷ lệ request chậm tăng trong 15 phút gần đây.

- Chọn service `checkout-service`.
- Đặt time range là khoảng 15 phút gần nhất.
- Đặt Min Duration là `800ms`.
- Để trống Max Duration để không loại các outlier dài hơn.
- Tìm trace, sau đó mở một số trace có duration cao nhất.

Trong từng trace, xem span nào nằm trên critical path. Nếu một client span tới `payment-service` kéo dài gần bằng tổng trace duration, kiểm tra server span tương ứng, retry, network và thời gian chờ. Nếu span database là phần dài nhất, kiểm tra query plan, connection pool và storage latency. Duration filter giúp tìm trace đáng chú ý; nó không tự xác định nguyên nhân.

## Kết hợp duration với các điều kiện tìm kiếm khác

Duration filter có giá trị nhất khi kết hợp với service và time range. Có thể kết hợp thêm operation và tags nếu các thuộc tính đã được instrument và storage hỗ trợ tìm kiếm.

| Điều kiện | Câu hỏi điều tra |
|---|---|
| Service + time range + Min Duration | Service nào có trace vượt ngưỡng trong thời điểm xảy ra sự cố? |
| Service + operation + Min/Max Duration | Endpoint nào có trace trong vùng latency cần xem? |
| Service + error tag + Min Duration | Những trace lỗi nào cũng có thời lượng dài? |
| Service + environment tag + Min/Max Duration | Latency khác nhau thế nào giữa staging và production? |
| Service + time range + Max Duration | Các request ngắn có cấu trúc span khác request chậm không? |

Ví dụ, nếu tìm request lỗi kéo dài ít nhất một giây, hãy kết hợp service `checkout-service`, Min Duration `1s` và tag thể hiện lỗi nếu instrumentation lưu tag tương ứng. Tên tag cụ thể phụ thuộc phiên bản semantic conventions và cách ứng dụng ghi span; không giả định mọi service đều có tag giống nhau.

Nếu kết quả rỗng, nới lỏng từng điều kiện một: mở rộng time range, bỏ operation, giảm Min Duration hoặc bỏ tag. Cách làm này giúp tìm ra điều kiện nào đang loại hết kết quả, thay vì kết luận ngay rằng trace không được lưu.

## Dùng Trace Search API

Jaeger Query cung cấp HTTP API tìm trace. Các tham số `minDuration` và `maxDuration` có thể được dùng cùng `service`, `operation`, `tags`, `start`, `end` và `limit`.

Ví dụ tìm trace của `checkout-service` có duration từ 500 ms trở lên:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'limit=20'
```

Ví dụ tìm trace trong khoảng 500 ms đến 2 giây:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=500ms' \
  --data-urlencode 'maxDuration=2s' \
  --data-urlencode 'limit=20'
```

`--get` và `--data-urlencode` giúp curl tạo query string đúng cách, đặc biệt khi giá trị có ký tự cần mã hóa. Trong môi trường Kubernetes, thay `localhost:16686` bằng Query Service DNS hoặc địa chỉ gateway được phép truy cập. Nếu Query API được bảo vệ bằng xác thực, bổ sung header/token theo cơ chế của môi trường.

Các tham số thời gian `start` và `end` của API dùng đơn vị timestamp được Query API quy định, khác với duration `minDuration`/`maxDuration`. Không lấy một giá trị duration rồi truyền vào `start` hoặc `end`. Hãy tham khảo API docs của đúng phiên bản Jaeger đang triển khai trước khi xây dựng client tự động.

### Kết hợp tags trong API

Có thể truyền tags dưới dạng JSON object đã URL-encode. Ví dụ minh họa tìm trace có HTTP status code lỗi:

```bash
curl --get 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout-service' \
  --data-urlencode 'minDuration=1s' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'limit=20'
```

Tên tag và kiểu giá trị phải khớp dữ liệu được lưu trong span và khả năng tìm kiếm của storage backend. Nếu ứng dụng ghi status code dưới dạng số hoặc dùng semantic convention khác, điều chỉnh JSON tương ứng. Dùng `--data-urlencode` để tránh lỗi do dấu ngoặc, dấu nháy hoặc ký tự đặc biệt trong JSON.

## Đọc kết quả và tránh diễn giải sai

Khi mở một trace được tìm thấy bằng duration filter, cần phân tích ít nhất bốn góc độ:

1. **Trace duration:** tổng khoảng thời gian bao phủ hoạt động của trace.
2. **Critical path:** chuỗi operation quyết định thời gian hoàn thành request; các span chạy song song có thể không cộng dồn.
3. **Span duration:** operation cụ thể kéo dài bao lâu, có bao gồm thời gian chờ dependency không.
4. **Service relationship:** service nào gọi service nào, có span client/server tương ứng hay không.

Một trace dài có thể do một span chậm, nhiều operation tuần tự, queue wait, retry hoặc các dependency không hoạt động song song như dự kiến. Đừng chỉ chọn span có duration lớn nhất rồi kết luận đó là nguyên nhân. Span cha thường bao trùm thời gian span con; hãy so sánh khoảng thời gian và quan hệ parent-child.

Một trace có thể không có root span được instrument đúng cách hoặc có operation bất đồng bộ. Trong các trường hợp này, khoảng thời gian bao phủ các span có thể khác với thời gian nghiệp vụ mà người dùng cảm nhận. Cần xem instrumentation và semantics của workflow trước khi so sánh trực tiếp với SLO end-to-end.

## Sampling và giới hạn của tìm kiếm theo duration

Duration filter chỉ hoạt động trên trace đã được lưu và có thể truy vấn. Nếu SDK head sampling loại một trace, Jaeger không có dữ liệu để tìm. Nếu filter processor loại span hoặc storage exporter ghi thất bại, trace có thể không đầy đủ hoặc không xuất hiện. Nếu retention đã xóa dữ liệu, tìm kiếm theo duration cũng không thể khôi phục.

Head sampling quyết định trước khi biết request sẽ kéo dài bao lâu. Vì vậy, không thể yêu cầu head sampler giữ chính xác mọi trace có duration lớn hơn hai giây dựa trên kết quả cuối chưa xảy ra. Nếu cần ưu tiên trace chậm hoặc trace lỗi, cân nhắc tail sampling ở Collector sau khi đã nhận đủ span. Tail sampling cần buffer, thời gian chờ và routing theo Trace ID khi chạy nhiều replica.

Ngay cả khi tail sampling được cấu hình giữ trace chậm, Jaeger Search vẫn chỉ tìm trong dữ liệu đã được export và lưu thành công. Sampling policy và storage health vẫn ảnh hưởng tới mức độ đầy đủ của kết quả.

## Thực hành: tìm trace theo khoảng thời lượng

### Chuẩn bị dữ liệu

Tạo hoặc chọn một ứng dụng có service `checkout-service`. Gửi các request có thời gian xử lý khác nhau, ví dụ:

- Request nhanh hoàn tất trong khoảng dưới 100 ms.
- Request trung bình hoàn tất trong khoảng 300–800 ms.
- Request chậm vượt một giây do một dependency được làm chậm trong môi trường thử nghiệm.

Đảm bảo sampling đủ cao để trace thử nghiệm được gửi tới Jaeger. Trong local có thể dùng sampling 100%; không thay đổi sampling production chỉ để làm bài tập.

### Thực hiện tìm kiếm

1. Mở Jaeger UI và chọn `checkout-service`.
2. Đặt time range bao phủ thời gian gửi các request.
3. Tìm tất cả trace, ghi nhận duration của một vài kết quả.
4. Đặt Min Duration `500ms` và tìm lại.
5. Đặt thêm Max Duration `2s` để thu hẹp khoảng kết quả.
6. Đổi Min Duration thành `1s`, bỏ Max Duration để tìm outlier dài.
7. Mở một trace từ mỗi nhóm và so sánh timeline, span duration, service và status.
8. Thực hiện lại các truy vấn tương tự qua `/api/traces` và so sánh kết quả.

### Câu hỏi phân tích

- Có bao nhiêu trace vượt ngưỡng 500 ms trong khoảng thời gian thử nghiệm?
- Trace dài nhất có duration bao nhiêu và service nào tham gia?
- Span nào nằm trên critical path của trace chậm?
- Span dài nhất có phải span gây ra latency end-to-end hay chỉ là span cha bao trùm span con?
- Khi đặt Max Duration `2s`, những trace nào bị loại khỏi kết quả?
- Kết quả tìm kiếm có thay đổi khi thêm filter operation hoặc error tag không?

**Kết quả mong đợi:** người học dùng được khoảng duration để thu hẹp trace, giải thích được trace duration khác span duration và đưa ra nhận định latency có bằng chứng từ timeline.

## Chẩn đoán khi không tìm thấy trace

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có kết quả khi đặt Min Duration | Ngưỡng quá cao hoặc trace chưa được lưu | Bỏ Min Duration, kiểm tra time range và service |
| Không có kết quả khi thêm Max Duration | Max thấp hơn duration của các trace hiện có | Tăng Max Duration hoặc bỏ điều kiện để so sánh |
| Cả Min và Max đều có nhưng kết quả rỗng | Khoảng ngưỡng không chứa duration trace hoặc Min lớn hơn Max | Kiểm tra lại đơn vị và khoảng giá trị |
| UI không chấp nhận giá trị duration | Thiếu đơn vị hoặc định dạng không hợp lệ | Dùng dạng rõ ràng như `250ms`, `1s`, `2m` |
| API trả kết quả khác UI | Khác time range, service, operation, tags, limit hoặc cách encode | So sánh query parameters của hai truy vấn |
| Trace chậm dự kiến không xuất hiện | Head sampling, filter, export lỗi hoặc retention | Kiểm tra sampling, Collector logs, storage và thời gian lưu |
| Trace có duration bất thường | Span clock skew, instrumentation sai hoặc thiếu root/child spans | Kiểm tra timestamp, đồng bộ đồng hồ và span relationships |
| Kết quả quá ít dù service có traffic | Service/operation filter sai hoặc query time range quá hẹp | Nới từng điều kiện một và kiểm tra tên service thực tế |

Quy trình khoanh vùng:

1. Bỏ Min Duration và Max Duration, giữ service cùng time range để xác nhận có trace.
2. Nếu vẫn không có, kiểm tra SDK exporter, OTLP receiver, pipeline và storage.
3. Thêm Min Duration trước, ghi lại số kết quả.
4. Thêm Max Duration, xác nhận khoảng lọc có chứa duration quan sát được.
5. So sánh UI với API bằng cùng service, operation, tags và time range.
6. Mở trace đại diện để xác nhận duration được tính từ khoảng span nào.
7. Kiểm tra clock synchronization nếu timestamp giữa service lệch bất thường.

## Checklist sử dụng duration filter

- [ ] Đã chọn đúng service và time range trước khi đánh giá duration.
- [ ] Dùng đơn vị rõ ràng như `ms`, `s` hoặc `m`.
- [ ] Min Duration không lớn hơn Max Duration.
- [ ] Hiểu bộ lọc áp dụng cho trace duration, không phải duration từng span.
- [ ] Kết hợp operation và tags khi cần thu hẹp phạm vi.
- [ ] Đã mở trace đại diện và xem critical path thay vì chỉ nhìn tổng duration.
- [ ] Không cộng duration span cha và span con để tính latency tổng.
- [ ] Đã kiểm tra sampling, filter và storage khi trace dự kiến không xuất hiện.
- [ ] Khi dùng API, đã mã hóa query parameters và dùng đúng đơn vị timestamp cho start/end.
- [ ] Đã so sánh kết quả UI/API với cùng điều kiện tìm kiếm.

## Nguyên tắc ghi nhớ

Min Duration và Max Duration thu hẹp kết quả theo thời lượng trace. Trace duration là khoảng bao phủ các span, không phải tổng duration của tất cả span và cũng không phải duration của một span cụ thể. Hãy chọn ngưỡng dựa trên SLO hoặc baseline, kết hợp service/time range/tags, rồi mở trace để phân tích critical path. Nếu trace không xuất hiện, kiểm tra sampling, pipeline và storage trước khi kết luận duration filter có lỗi.

## Tài liệu tham khảo

- [Jaeger v2 Documentation](https://www.jaegertracing.io/docs/2.23/) — tổng quan Jaeger v2 và các khả năng truy vấn.
- [Jaeger Query Service API](https://www.jaegertracing.io/docs/2.23/apis/) — HTTP API tìm trace và các query parameters.
- [Jaeger UI](https://www.jaegertracing.io/docs/2.23/user-guide/) — Search view, trace details và cách đọc kết quả.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — trace, span, timestamps và duration.
