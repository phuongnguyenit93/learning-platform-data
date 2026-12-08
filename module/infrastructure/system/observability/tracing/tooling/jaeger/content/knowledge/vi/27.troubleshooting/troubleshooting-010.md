# Clock skew, span đến muộn và hiển thị thời gian bất thường

Khi xem trace trong Jaeger v2, các span có thể xuất hiện trước span cha, nằm ngoài khoảng thời gian của request hoặc có duration âm và timeline khó hiểu. Một nguyên nhân thường gặp là clock skew: đồng hồ trên các host tạo span không cùng thời điểm thực. Một nguyên nhân khác là span đến muộn: timestamp của span có thể đúng, nhưng dữ liệu chỉ tới Collector, storage hoặc Query service sau một khoảng trễ. Hai vấn đề này nhìn giống nhau trên giao diện nhưng cần cách chẩn đoán khác nhau.

Jaeger hiển thị thời gian được ghi trong span. Với OpenTelemetry, start time và end time của span được biểu diễn theo Unix epoch; quan hệ cha-con được xác định bằng trace ID và span ID, không phải bằng cách so sánh đồng hồ của hai máy. Vì vậy, clock skew có thể làm timeline trông như thể child chạy trước parent dù thứ tự xử lý thực tế đúng. Span đến muộn lại liên quan tới batching, retry, queue, network, tail sampling hoặc storage visibility. Cần kiểm tra timestamp, thời điểm ingest và đường đi dữ liệu riêng biệt trước khi điều chỉnh đồng hồ hay pipeline.

## 1. Timestamp trong span được hiểu như thế nào?

Một span thường có:

- Trace ID: định danh trace.
- Span ID: định danh span.
- Parent Span ID: tham chiếu tới span cha nếu có.
- Start timestamp: thời điểm bắt đầu theo Unix epoch.
- End timestamp: thời điểm kết thúc theo Unix epoch.
- Events: các sự kiện xảy ra trong span, mỗi event có timestamp.
- Attributes và status: ngữ cảnh và kết quả của công việc.

Duration được tính từ end time trừ start time. Với OpenTelemetry, timestamp chuẩn được biểu diễn theo Unix epoch nanoseconds. Đây là thời gian đồng hồ thực, không phải bộ đếm monotonic riêng của process. SDK có thể dùng các cơ chế clock nội bộ để đo duration, nhưng dữ liệu xuất ra vẫn cần timestamp có thể so sánh giữa các hệ thống.

Ví dụ một span:

~~~text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id:  00f067aa0ba902b7
parent:   7a1c9e8d5f001234
start:    2026-12-08T10:15:30.100Z
end:      2026-12-08T10:15:30.450Z
duration: 350 ms
~~~

Timestamp của span là thời điểm sự kiện xảy ra theo đồng hồ của host tạo span. Timestamp không phải thời điểm Collector nhận span, thời điểm exporter ghi storage hay thời điểm người dùng mở Jaeger UI.

## 2. Phân biệt clock skew và span đến muộn

Hai vấn đề có thể xuất hiện cùng lúc, nhưng biểu hiện gốc khác nhau:

| Hiện tượng | Clock skew | Span đến muộn |
|---|---|---|
| Vấn đề chính | Đồng hồ host tạo span lệch nhau | Dữ liệu mất thời gian mới tới pipeline/storage |
| Timestamp trong span | Có thể sai so với thời gian thực | Có thể hoàn toàn chính xác |
| Ingest time | Có thể bình thường | Muộn hơn đáng kể so với event time |
| Parent/child trên timeline | Có thể chồng lấn hoặc đảo thứ tự | Có thể thiếu span lúc đầu, rồi trace hoàn chỉnh sau |
| Nguyên nhân | NTP/chrony, VM pause, host clock drift, cấu hình thời gian | Batch, retry, queue, network, Kafka, tail sampling, storage |
| Cách xử lý | Đồng bộ đồng hồ và xác minh timestamp | Khôi phục throughput, queue, export hoặc storage visibility |

Không sửa clock chỉ vì span được lưu muộn. Cũng không tăng batch timeout để sửa child span có timestamp nằm trước parent do host clock lệch.

## 3. Clock skew làm sai timeline ra sao?

Giả sử service A tạo span cha trên node có đồng hồ chậm 250 ms. Service B tạo span con trên node có đồng hồ nhanh 180 ms. Khi so sánh timestamp, child có thể bắt đầu trước parent hơn 400 ms dù request thực tế được gọi sau khi parent bắt đầu.

~~~text
Thời gian thực:
Service A parent:  |-------------------------------|
Service B child:        |-------------|

Timestamp ghi trong span khi đồng hồ lệch:
Service A parent:       |---------------------------|
Service B child: |-------------|
                    ^
                    child trông như bắt đầu trước parent
~~~

Các dấu hiệu thường gặp:

- Child span bắt đầu trước parent span.
- Child span kết thúc sau parent dù parent đã chờ child hoàn tất.
- Span ở một service luôn lệch cùng một hướng so với service khác.
- Duration của một span đơn lẻ có vẻ hợp lý, nhưng quan hệ thời gian giữa hai host bất thường.
- Các event timestamp nằm ngoài khoảng start/end của span.

Clock skew không nhất thiết làm duration của span sai nếu SDK đo duration bằng clock monotonic nội bộ và ghi timestamp phù hợp. Tuy nhiên, timestamp tuyệt đối và so sánh giữa các host vẫn có thể lệch. Nếu span được tạo thủ công với start/end timestamp do ứng dụng truyền vào, duration âm hoặc bất thường có thể xuất hiện trực tiếp.

## 4. Múi giờ khác nhau không đồng nghĩa clock skew

Unix epoch biểu diễn một thời điểm tuyệt đối. Một host hiển thị UTC và host khác hiển thị UTC+7 vẫn có thể có cùng timestamp epoch. Khác timezone chủ yếu ảnh hưởng cách log hoặc UI định dạng thời gian, không tự làm lệch thời điểm đã lưu.

Phân biệt:

- **Timezone:** quy tắc hiển thị thời gian địa phương.
- **Clock offset:** đồng hồ hệ thống nhanh hoặc chậm so với nguồn thời gian chuẩn.
- **Clock drift:** offset thay đổi theo thời gian do bộ dao động hoặc đồng bộ không ổn định.
- **Timestamp conversion bug:** ứng dụng chuyển đổi giây, mili giây, micro giây hoặc nanosecond sai.

Ví dụ, lấy Unix timestamp theo milliseconds rồi diễn giải thành nanoseconds có thể làm thời gian lệch nhiều bậc độ lớn. Đổi timezone của container không sửa được lỗi đơn vị timestamp.

## 5. Nguồn gây clock skew trong môi trường phân tán

Các nguyên nhân phổ biến:

- NTP client không chạy hoặc không truy cập được time server.
- Node dùng nguồn NTP khác nhau hoặc có cấu hình sai.
- VM bị suspend/resume, snapshot/restore hoặc host hypervisor gặp vấn đề clock.
- Node mới khởi động chưa đồng bộ thời gian.
- Container image hoặc ứng dụng tự diễn giải timezone/timestamp sai.
- Host clock bị điều chỉnh thủ công.
- Thiết bị hoặc hệ thống legacy dùng nguồn thời gian độc lập.
- Workload chạy qua nhiều region với chất lượng đồng bộ thời gian khác nhau.

Trong Kubernetes, container thông thường dùng clock của kernel trên node. Đổi timezone trong container không đồng bộ clock của node. Vì vậy, khi nhiều Pod trên cùng node có timestamp hợp lý nhưng Pod trên node khác bị lệch, hãy kiểm tra node và hạ tầng ảo hóa trước khi thay cấu hình từng ứng dụng.

## 6. Kiểm tra đồng bộ thời gian trên node

Trên Linux, các công cụ thường dùng gồm chrony, timedatectl hoặc NTP client của hệ điều hành. Ví dụ:

~~~bash
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Các thông tin cần xem:

- System clock synchronized có đúng trạng thái không.
- NTP service đang active hay không.
- System time offset và root dispersion.
- Nguồn thời gian được chọn có reachable và ổn định không.
- Stratum và trạng thái leap indicator.
- Offset có tăng dần hoặc thay đổi đột ngột không.

Tên field và cách hiển thị phụ thuộc phiên bản hệ điều hành cùng time daemon. Chạy các lệnh trên node theo quy trình quản trị được phép; không cần chạy trong mọi container. Với Kubernetes managed service, cần xem cơ chế đồng bộ thời gian do nhà cung cấp quản lý và node diagnostics được hỗ trợ.

Không thực hiện bước nhảy thời gian thủ công trên node production chỉ để làm đẹp trace. Điều chỉnh clock đột ngột có thể ảnh hưởng TLS, lease, scheduler, database, token expiry và các ứng dụng khác. Khôi phục đồng bộ theo chính sách NTP/chrony của hạ tầng.

## 7. Độ chính xác cần thiết và nguồn thời gian

NTP thường đủ cho phần lớn hệ thống observability thông thường nếu các node được cấu hình và giám sát đúng. Một số workload cần độ chính xác cao hơn có thể dùng PTP hoặc nguồn thời gian được quản lý chuyên biệt.

Chọn mức đồng bộ dựa trên:

- Latency nhỏ nhất mà hệ thống muốn phân tích.
- Số lượng host/region tham gia một trace.
- Yêu cầu pháp lý hoặc audit về timestamp.
- Khả năng của network và hạ tầng.
- Sai số được chấp nhận trong dashboard và alert.

Không yêu cầu độ chính xác nanosecond chỉ vì OpenTelemetry lưu timestamp ở đơn vị nanosecond. Độ phân giải biểu diễn không đồng nghĩa độ chính xác của đồng hồ vật lý. Ghi nhận clock offset thực tế và đặt mục tiêu đồng bộ phù hợp với latency cần quan sát.

## 8. Span đến muộn là gì?

Span đến muộn là span có event time thuộc về một khoảng trước đó nhưng được pipeline nhận hoặc lưu sau những span khác trong cùng trace. Điều này có thể khiến Query service trả về một trace chưa đầy đủ ở lần truy vấn đầu tiên, rồi đầy đủ hơn khi span còn lại được ghi vào storage.

Ví dụ:

~~~text
10:00:00.000  SDK tạo span A
10:00:00.020  SDK tạo span B
10:00:00.100  Collector nhận span A
10:00:00.120  Collector nhận span B
10:00:00.150  Exporter ghi span A
10:00:05.000  Exporter ghi span B sau retry
~~~

Timestamp trong span B vẫn có thể là 10:00:00.020. Chỉ có thời điểm nhận và lưu dữ liệu bị muộn. Khi người dùng query lúc 10:00:01, trace có thể chỉ chứa span A; sau 10:00:05, span B mới xuất hiện.

Late arrival thường là vấn đề pipeline delivery hoặc visibility, không phải lỗi đồng hồ.

## 9. Những nguyên nhân khiến span đến muộn

### SDK và ứng dụng

- Batch span processor đợi batch đủ lớn hoặc hết export timeout.
- Exporter retry do receiver tạm thời không sẵn sàng.
- Ứng dụng không gọi flush/shutdown đúng cách khi kết thúc.
- Process bị kill trước khi buffer được export.
- Thread hoặc event loop export bị nghẽn.

### Collector và Jaeger pipeline

- Batch processor giữ span cho tới khi đủ batch hoặc hết timeout.
- Memory limiter tạo backpressure.
- Exporter retry khi storage unavailable.
- Persistent queue hoặc in-memory queue đang drain backlog.
- Tail sampling đợi đủ thời gian ra quyết định.
- Filter hoặc routing làm dữ liệu đi qua các pipeline khác nhau.

### Hạ tầng và storage

- Network latency, packet loss hoặc DNS chập chờn.
- Kafka broker chậm hoặc consumer lag cao.
- Storage write latency tăng.
- Backend index/refresh delay khiến dữ liệu chưa query-visible.
- Query service đọc replica hoặc partition chưa đồng bộ.
- Resource saturation làm worker xử lý chậm.

Khi chẩn đoán, xác định span bị muộn ở ranh giới nào: SDK export, receiver accepted, processor output, exporter send, Kafka produce/consume, storage write hay Query visibility.

## 10. Batch và retry tạo độ trễ có chủ đích

Batch processor gom nhiều span trước khi gửi để giảm số request và tăng hiệu quả. Điều này tạo độ trễ nhỏ có chủ đích. Nếu batch timeout quá dài hoặc batch size khó đạt do traffic thấp, span có thể chờ lâu trước khi rời Collector.

Retry làm tăng thời gian khi receiver hoặc backend tạm thời lỗi. Khi hệ thống phục hồi, exporter có thể gửi backlog theo tốc độ cao hơn ingest rate. Trong thời gian đó, trace mới và cũ có thể đến storage không theo thứ tự event time.

Kiểm tra:

- Batch timeout và send batch size.
- Exporter timeout, retry interval và retry budget.
- Queue capacity và queue utilization.
- Số request đang active.
- Thời gian từ receiver accepted tới exporter success.

Không giảm batch timeout về 0 hoặc tắt retry chỉ để trace xuất hiện nhanh hơn. Điều chỉnh có thể tăng request rate, CPU và áp lực storage. Cân bằng latency ingest với throughput và khả năng chịu outage.

## 11. Kafka và backlog

Nếu pipeline dùng Kafka, producer có thể ghi span vào topic nhưng consumer xử lý chậm. Khi đó:

- Producer acknowledgement có thể vẫn thành công.
- Consumer lag tăng.
- Span trong partition cũ được xử lý sau span mới.
- Storage nhận dữ liệu theo tốc độ consumer drain.

Theo dõi consumer lag theo partition, thời gian record nằm trong topic, produce errors, consumer restart và tốc độ commit offset. Đừng chỉ nhìn tổng số record; một partition nóng có thể tạo độ trễ lớn dù tổng consumer throughput có vẻ tốt.

Sau khi consumer phục hồi, trace có thể được hoàn thiện muộn. Xác minh bằng trace ID đã biết và kiểm tra record đã được consume, ghi storage, rồi query-visible. Kafka retention phải đủ dài để giữ backlog trong kịch bản outage dự kiến.

## 12. Tail sampling và span đến sau quyết định

Tail sampling cần quan sát các span của một trace trong một khoảng thời gian trước khi quyết định giữ hoặc loại trace. Cấu hình decision wait quá ngắn so với thời gian hoàn thành trace có thể khiến span đến sau decision window không được xử lý như các span đến trước.

Các yếu tố cần xem:

- decision_wait.
- expected_new_traces_per_sec.
- num_traces và memory limit.
- Trace có fan-out hoặc duration dài.
- Routing bảo đảm cùng trace tới đúng sampler instance.
- Hành vi của processor với late-arriving spans theo Collector version.

Hành vi chính xác phụ thuộc phiên bản tail sampling processor và cấu hình. Không giả định mọi span đến sau decision đều được bổ sung vào trace đã giữ. Đọc tài liệu component đúng release và thử bằng trace có child span cố ý export trễ.

Nếu tăng decision_wait, memory và thời gian chờ tăng. Nếu giảm, quyết định nhanh hơn nhưng nguy cơ bỏ sót span đến muộn tăng. Chọn giá trị dựa trên phân phối trace duration và delivery delay thực tế.

## 13. Storage visibility và index refresh

Một span có thể đã được exporter gửi thành công nhưng chưa xuất hiện trong kết quả query ngay lập tức. Một số storage backend có cơ chế refresh/indexing bất đồng bộ; dữ liệu được ghi trước, sau đó mới có thể tìm kiếm qua index.

Phân biệt:

- Export success: exporter đã gửi thành công theo acknowledgement của backend hoặc client.
- Durable write: backend đã xác nhận theo semantics durability của nó.
- Query visibility: dữ liệu đã có thể được tìm kiếm/đọc qua Query API.

Ba thời điểm này không nhất thiết trùng nhau. Kiểm tra backend write metrics, refresh/indexing behavior và Query service logs. Không tăng retry của OTLP exporter nếu nguyên nhân thực tế là index visibility delay.

## 14. Query theo trace ID và time range

Khi trace đến muộn, tìm theo trace ID thường là phép kiểm tra trực tiếp nhất nếu đã biết ID. Search theo service và time range có thể lọc theo timestamp của span/trace, không phải thời điểm Collector nhận dữ liệu. Semantics chính xác phụ thuộc Query API và storage backend của deployment.

Quy trình:

1. Ghi trace ID từ log hoặc test harness.
2. Query trực tiếp trace ID trên Jaeger UI/API.
3. Kiểm tra time range bao quanh thời điểm event thực tế.
4. Đợi một khoảng ngắn theo ingest/refresh latency đã đo rồi query lại.
5. So sánh span count, IDs và timestamps giữa hai lần.
6. Kiểm tra pipeline metrics để biết span còn đang queue hay đã ghi.

Không mở rộng time range vô hạn để che lỗi. Dùng một khoảng phù hợp và kiểm tra đúng semantics của query. Nếu trace xuất hiện sau lần query thứ hai, ghi nhận đó là visibility/delivery delay và tìm tầng gây chậm.

## 15. Dấu hiệu timestamp sai đơn vị hoặc chuyển đổi sai

Ngoài clock skew, lỗi timestamp có thể do code:

- Gửi milliseconds vào field yêu cầu nanoseconds.
- Chuyển Unix seconds sang milliseconds hai lần.
- Parse chuỗi ISO-8601 nhưng bỏ timezone offset.
- Dùng local time như thể là UTC.
- Tạo end timestamp trước start timestamp.
- Dùng giá trị zero/default khi clock không được cung cấp.

Ví dụ:

~~~text
Unix seconds:      1796724930
Unix milliseconds: 1796724930000
Unix nanoseconds:  1796724930000000000
~~~

Các giá trị trên biểu diễn cùng một thời điểm ở đơn vị khác nhau. Đưa nhầm đơn vị có thể làm span nằm ở năm khác, có duration cực lớn hoặc không xuất hiện trong time range đang tìm kiếm.

Kiểm tra raw OTLP payload hoặc log instrumentation đã mask, xác nhận field timestamp đúng kiểu và đơn vị. Nếu ứng dụng tự truyền timestamp vào API tạo span, so sánh với SDK instrumentation mặc định và bỏ phần chuyển đổi tự viết nếu không cần.

## 16. Chẩn đoán clock skew bằng các span liên quan

Chọn một trace có parent-child span chạy trên hai host khác nhau. Ghi:

- Host/node của từng service.
- Start/end timestamp của parent và child.
- Duration từng span.
- NTP offset của các node tại thời điểm gần sự cố.
- Thời gian request thực tế trong log nếu có.
- Trace ID và span ID.

Nếu mọi span trên node B đều lệch so với node A theo cùng hướng và cùng biên độ gần đúng, clock offset là giả thuyết mạnh. Nếu chỉ một span có timestamp bất thường, kiểm tra instrumentation hoặc custom timestamp của span đó.

Một phép kiểm tra đơn giản:

~~~text
offset_B_minus_A ≈
  timestamp_B_from_same_event - timestamp_A_from_same_event
~~~

Phép ước lượng chỉ có ý nghĩa khi hai timestamp tham chiếu cùng một sự kiện hoặc có độ trễ truyền đã được tính đến. Không lấy thời điểm start của hai request khác nhau để suy ra clock offset.

## 17. Kiểm tra NTP/chrony trên Kubernetes

Trong Kubernetes, clock của Pod thông thường lấy từ kernel node. Vì vậy, kiểm tra:

1. Node chạy Pod có đồng bộ thời gian không.
2. Các node trong cluster có dùng cùng nguồn thời gian được quản lý không.
3. VM/hypervisor có suspend/resume hoặc clock drift không.
4. Pod có bị di chuyển giữa node có offset khác nhau không.
5. Workload ngoài cluster có dùng nguồn thời gian tương thích không.

Có thể lấy node name của Pod bằng kubectl rồi kiểm tra time sync qua công cụ quản trị node:

~~~bash
kubectl get pod -n observability -o wide
kubectl describe node NODE_NAME
~~~

Lệnh trên giúp xác định Pod đang chạy ở node nào; kiểm tra chrony/NTP cần quyền trên host hoặc công cụ node diagnostics của nền tảng. Không cài time daemon riêng trong từng container để sửa clock.

## 18. Clock skew adjustment trên giao diện

Một số phiên bản Jaeger UI có thể cung cấp cơ chế điều chỉnh clock skew khi hiển thị quan hệ span. Nếu có, đây là hỗ trợ diễn giải timeline dựa trên quan hệ parent-child và heuristic của UI; nó không thay đổi timestamp gốc trong storage và không đồng bộ đồng hồ host.

Khi dùng tính năng này:

- So sánh chế độ hiển thị gốc và chế độ đã điều chỉnh.
- Kiểm tra liệu lệch thời gian có nhất quán giữa nhiều trace không.
- Không dùng thời gian đã điều chỉnh làm dữ liệu audit hoặc số đo latency chính thức.
- Ghi nhận vấn đề clock sync ở node/service owner.
- Xác minh khả năng và cách hoạt động trên đúng Jaeger UI version.

Nếu UI không có tính năng này, không tự giả định một config flag có thể bật. Dùng raw span timestamps và dữ liệu NTP để xác định nguyên nhân.

## 19. Ảnh hưởng tới duration và service dependency

Clock skew chủ yếu ảnh hưởng so sánh thời gian tuyệt đối giữa các host. Duration của một span đơn lẻ có thể vẫn đúng nếu SDK tính elapsed time bằng clock phù hợp. Nhưng nếu ứng dụng tự gán start/end timestamp hoặc clock thay đổi giữa lúc span chạy, duration cũng có thể sai.

Các hệ quả:

- Waterfall hiển thị child ngoài khoảng parent.
- Khoảng thời gian giữa hai service có thể âm hoặc phi thực tế.
- Dependency latency hoặc critical path phân tích sai nếu dựa vào timestamp lệch.
- Sắp xếp span theo start time có thể không phản ánh thứ tự nhân quả.
- Alert dựa trên duration của span bị tạo timestamp sai có thể nhiễu.

Không cộng duration của parent và child như các khoảng độc lập; chúng thường chồng lấn. Khi phân tích latency request, dùng span đại diện cho ranh giới request và kiểm tra các khoảng chồng lấn thay vì cộng tất cả duration.

## 20. Phân biệt span đến muộn với trace chưa hoàn chỉnh

Một trace chưa hoàn chỉnh có thể do:

- Span còn nằm trong SDK batch.
- Collector chưa nhận đủ span.
- Exporter retry hoặc queue backlog.
- Tail sampler đang chờ hoặc đã ra quyết định.
- Storage chưa query-visible.
- Span bị drop hoặc sampling loại vĩnh viễn.
- Process crash trước khi flush.

Chỉ một số trường hợp là late arrival có thể phục hồi. Nếu span đã bị drop hoặc SDK buffer mất khi process bị kill, chờ thêm không làm span xuất hiện.

Để phân biệt, theo dõi cùng trace ID qua các ranh giới pipeline. Nếu receiver chưa thấy span, kiểm tra SDK/export/network. Nếu receiver đã accepted nhưng exporter chưa gửi, kiểm tra processor/queue. Nếu exporter thành công nhưng Query chưa thấy, kiểm tra storage visibility và Query path.

## 21. Quy trình điều tra một trace có thời gian bất thường

Thực hiện theo thứ tự:

1. Lưu trace ID và thời điểm người dùng phát hiện.
2. Query trace theo ID và lưu raw span timestamps.
3. Xác định span nào có thứ tự hoặc duration bất thường.
4. Ghi service, host/node và parent-child IDs của các span liên quan.
5. So sánh raw timestamp với log ứng dụng và thời gian hệ điều hành.
6. Kiểm tra NTP/chrony offset trên node tạo span.
7. Kiểm tra SDK/exporter và Collector batch/retry/queue metrics.
8. Nếu dùng Kafka, kiểm tra produce time, consumer lag và record age.
9. Kiểm tra tail sampling decision window và late-span behavior.
10. Kiểm tra storage write acknowledgement, refresh và Query visibility.
11. Query lại sau khoảng thời gian được đo để xác nhận span có đến muộn không.
12. Ghi kết luận riêng cho clock skew, delivery delay, timestamp conversion hoặc data loss.

Không thay đổi nhiều cấu hình cùng lúc. Nếu vừa sửa NTP vừa giảm batch timeout và restart Collector, sẽ khó xác định biện pháp nào giải quyết nguyên nhân.

## 22. Biện pháp khắc phục clock skew

- Chuẩn hóa NTP/chrony source trên tất cả node và VM.
- Theo dõi clock offset, synchronization state và nguồn thời gian.
- Xử lý node có drift vượt ngưỡng vận hành.
- Kiểm tra hypervisor suspend/resume và time sync integration.
- Dùng PTP nếu workload yêu cầu độ chính xác cao và hạ tầng hỗ trợ.
- Chuẩn hóa timestamp thành Unix epoch theo đúng đơn vị.
- Tránh tự tạo timestamp từ local time không có timezone.
- Dùng SDK instrumentation chuẩn thay vì truyền timestamp thủ công.

Sau khi sửa, kiểm tra các trace mới trên cùng cặp service. Dữ liệu lịch sử đã ghi với timestamp sai thường không tự sửa khi đồng hồ được đồng bộ; cần ghi nhận phạm vi thời gian bị ảnh hưởng. Không chỉnh sửa timestamp trong storage bằng thao tác hàng loạt nếu chưa có quy trình migration dữ liệu được hỗ trợ.

## 23. Biện pháp giảm span đến muộn

- Điều chỉnh batch timeout theo latency mục tiêu và throughput.
- Cấu hình exporter timeout/retry có giới hạn và quan sát được.
- Tăng queue capacity khi có đủ memory/disk và outage budget.
- Dùng persistent queue hoặc Kafka nếu cần chịu outage dài hơn.
- Theo dõi queue age, consumer lag và exporter send failures.
- Bảo đảm SDK ForceFlush/Shutdown khi ứng dụng kết thúc có kiểm soát.
- Đặt tail sampling decision_wait theo phân phối trace duration và delivery delay.
- Kiểm tra storage refresh/visibility behavior.
- Tránh scale hoặc restart đồng thời nhiều Collector khi backlog đang lớn.

Không coi retry là bảo đảm tuyệt đối không mất dữ liệu. In-memory queue có thể mất khi process hoặc node bị dừng đột ngột. Persistent queue/Kafka có durability semantics riêng; phải kiểm tra acknowledgement, replication, retention và replay.

## 24. Thiết kế kiểm thử synthetic

Tạo một trace test đi qua ít nhất hai service:

- Parent span bắt đầu ở service A.
- Child span bắt đầu sau khi A gọi service B.
- Ghi trace ID, span IDs và expected parent relationships.
- Ghi timestamp từ log ở cả hai service.
- Gửi trace với một batch bình thường.
- Tạo một lần export chậm có kiểm soát trong môi trường test.
- Query trace ngay sau khi gửi và sau khi backlog được drain.

Để kiểm tra clock skew, dùng môi trường test với node/VM được giám sát offset; không cố tình thay đổi clock của node production. Để kiểm tra late arrival, mô phỏng delay ở exporter hoặc queue mà không thay đổi timestamp trong span.

Kết quả mong đợi:

- Khi chỉ có delivery delay, raw span timestamps vẫn nhất quán; trace trở nên đầy đủ sau khi dữ liệu tới.
- Khi có clock skew, thứ tự timestamp giữa host có thể sai dù delivery không trễ.
- Khi có timestamp unit bug, giá trị epoch hoặc duration sai nhiều bậc độ lớn.
- Khi span bị drop, trace vẫn thiếu sau khi queue đã drain và không có retry pending.

## 25. Các metric và log cần theo dõi

Tên metric phụ thuộc Jaeger v2 image, OpenTelemetry Collector version và exporter. Xác minh metric exposition của deployment trước khi viết alert. Các nhóm tín hiệu hữu ích:

| Tầng | Tín hiệu |
|---|---|
| SDK | Export failures, batch queue, ForceFlush/Shutdown errors |
| Receiver | Accepted/refused spans, request errors |
| Processor | Dropped spans, memory limiter, batch state |
| Exporter | Send failures, retries, queue utilization |
| Kafka | Record age, consumer lag, produce errors |
| Storage | Write latency/errors, indexing/refresh delay nếu có |
| Query | Query latency, not-found rate, backend errors |
| Node | NTP offset, sync state, node restart, VM events |

Log nên ghi trace ID hoặc correlation ID khi phù hợp, component, retry attempt và lỗi kết nối. Không ghi toàn bộ span payload hoặc dữ liệu nhạy cảm chỉ để điều tra timing.

## 26. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Child bắt đầu trước parent | Clock skew giữa host | So sánh node clock offset và raw timestamps |
| Duration âm hoặc cực lớn | Timestamp sai đơn vị hoặc start/end sai | Kiểm tra raw OTLP timestamp và instrumentation |
| Trace thiếu span lúc đầu, xuất hiện đủ sau đó | Late arrival hoặc storage visibility | Theo dõi queue, exporter và query lại theo ID |
| Trace thiếu span mãi mãi | Sampling, drop, process crash hoặc export failure | Kiểm tra SDK, processor drops và exporter errors |
| Chỉ một service lệch thời gian | Node/VM hoặc ứng dụng service đó sai clock | Đối chiếu các Pod trên cùng node và NTP status |
| Nhiều service lệch sau node reboot | Node chưa sync hoặc time daemon lỗi | Kiểm tra node boot time và chrony |
| Query theo time range không thấy trace nhưng ID lookup có | Filter theo event time khác ingest time | Mở rộng đúng khoảng thời gian và kiểm tra query semantics |
| Kafka lag tăng, trace xuất hiện muộn | Consumer backlog | Kiểm tra partition lag và record age |
| Exporter success nhưng query chưa thấy | Storage indexing/refresh delay hoặc Query path | Kiểm tra backend write và visibility |
| UI timeline khác raw timestamps | UI adjustment hoặc timezone formatting | So sánh raw data và UI version/settings |

## 27. Checklist vận hành

Trước khi kết luận một trace có clock skew hoặc span đến muộn:

- Đã lưu trace ID và raw span timestamps.
- Đã phân biệt event time, ingest time, storage write time và query visibility.
- Đã kiểm tra Unix epoch unit và timezone conversion.
- Đã xác định host/node tạo các span liên quan.
- Đã kiểm tra NTP/chrony synchronization và offset.
- Đã kiểm tra SDK batch/exporter retry/ForceFlush.
- Đã kiểm tra Collector batch, queue, processor và exporter.
- Đã kiểm tra Kafka lag nếu pipeline có Kafka.
- Đã kiểm tra tail sampling decision window và late-span behavior.
- Đã kiểm tra storage write acknowledgement và index visibility.
- Đã query lại theo trace ID sau khi backlog được xử lý.
- Đã phân biệt missing span có thể phục hồi với span đã bị drop.
- Đã ghi nhận khoảng thời gian và service bị ảnh hưởng.

## 28. Kết luận

Clock skew làm timestamp giữa các host không còn phản ánh đúng thứ tự thời gian thực; span đến muộn là vấn đề delivery hoặc visibility dù timestamp trong span có thể đúng. Múi giờ hiển thị, sai đơn vị timestamp và dữ liệu bị drop là các trường hợp khác cần được phân biệt. Không dùng một biện pháp như tăng retry hoặc chỉnh timezone để xử lý mọi timeline bất thường.

Với Jaeger v2, hãy bắt đầu từ raw timestamps và trace ID, đối chiếu node clock, rồi lần theo span qua SDK, OTLP receiver, processor, exporter, Kafka nếu có, storage và Query service. Đồng bộ thời gian ở cấp hạ tầng, điều chỉnh batch/retry/queue/tail sampling theo số đo, và xác minh trace sau phục hồi. Khi tách được sai lệch đồng hồ khỏi độ trễ dữ liệu, nhóm vận hành có thể sửa đúng tầng mà không làm tăng tải hoặc che giấu span bị mất.
