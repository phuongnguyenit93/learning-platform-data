# Ranh giới thử nghiệm tín hiệu mới như profiles

OpenTelemetry phát triển thêm các khả năng quan sát ngoài traces, metrics và logs. Profiles là ví dụ về một tín hiệu mới có thể giúp trả lời câu hỏi mà ba tín hiệu truyền thống chưa giải thích đầy đủ: CPU đang tiêu tốn ở hàm nào, thời gian bị giữ trong lock ở đâu, allocation nào tạo áp lực garbage collection hoặc luồng thực thi nào chiếm tài nguyên trong một khoảng thời gian. Tuy nhiên, tín hiệu mới thường có mức độ trưởng thành, định dạng dữ liệu, SDK, Collector component và backend support khác nhau giữa các phiên bản.

Vì vậy, cần đặt ranh giới rõ cho thử nghiệm profiles: xác định câu hỏi cần giải quyết, giới hạn workload và thời gian thu thập, tách pipeline thử nghiệm khỏi luồng telemetry ổn định, kiểm soát dữ liệu nhạy cảm và đo overhead trước khi mở rộng. Profiles nên bổ sung cho traces, metrics và logs; không thay thế các tín hiệu hiện có hoặc trở thành dependency bắt buộc của quy trình production khi hệ sinh thái chưa đáp ứng yêu cầu vận hành.

## Profiles giải quyết câu hỏi nào?

Traces mô tả đường đi của một request hoặc operation; metrics cho biết xu hướng và mức sử dụng tài nguyên; logs ghi sự kiện và chi tiết lỗi. Profiles lấy mẫu hoạt động thực thi hoặc mức sử dụng tài nguyên theo thời gian để cho biết chi phí tập trung ở đâu trong code.

Một số loại profile thường gặp:

| Loại profile | Câu hỏi có thể trả lời | Lưu ý khi thử nghiệm |
| --- | --- | --- |
| CPU profile | Hàm hoặc call stack nào tiêu thụ CPU? | Chọn thời lượng và sampling rate đủ đại diện, tránh profile quá lâu. |
| Wall-clock profile | Thời gian thực bị tiêu tốn ở đâu, kể cả lúc chờ I/O hoặc scheduler? | Diễn giải khác CPU profile; thời gian chờ không đồng nghĩa CPU đang bận. |
| Allocation profile | Đường code nào tạo nhiều object hoặc allocation? | Có thể tăng overhead và tạo dữ liệu lớn; cần giới hạn thời gian. |
| Heap profile | Object nào đang giữ bộ nhớ tại thời điểm chụp? | Có thể chứa thông tin về cấu trúc dữ liệu nội bộ; cần kiểm soát quyền truy cập. |
| Lock/mutex profile | Luồng nào chờ hoặc giữ lock lâu? | Chỉ có ý nghĩa nếu runtime/profiler hỗ trợ loại profile này. |
| Thread/goroutine profile | Các luồng thực thi đang ở trạng thái nào? | Khả năng và thuật ngữ phụ thuộc runtime; với Java cần phân biệt thread và virtual thread. |

Với Java/Spring Boot, CPU, allocation, heap và lock contention thường là các câu hỏi thực tế. Công cụ tạo profile có thể là profiler trong JVM, agent hoặc cơ chế runtime bên ngoài. Cần xác định rõ profile được tạo từ đâu, ở mức tiến trình nào và cách gắn với service/version/environment trước khi đưa dữ liệu vào nền tảng OpenTelemetry.

## Phân biệt profiles với traces, metrics và logs

| Tín hiệu | Đơn vị quan sát | Cách sử dụng điển hình | Ranh giới cần giữ |
| --- | --- | --- | --- |
| Traces | Span và quan hệ giữa các operation | Tìm request chậm, lỗi và dependency | Không coi trace sampling là profile sampling. |
| Metrics | Measurement được tổng hợp theo thời gian | Theo dõi SLI/SLO, rate, error và saturation | Không biến stack frame hoặc function name thành metric label có cardinality cao. |
| Logs | Event/record tại một thời điểm | Giải thích sự kiện và lỗi cụ thể | Không ghi profile payload hoặc dữ liệu nhạy cảm vào log để tiện debug. |
| Profiles | Mẫu thực thi, call stack hoặc phân bố tài nguyên trong một khoảng | Tìm hotspot CPU, allocation, memory retention và contention | Cần quản lý overhead, symbolization, thời lượng và quyền truy cập riêng. |

Một profile thường có phạm vi thời gian và workload rộng hơn một span đơn lẻ. Trace có thể chỉ ra request nào chậm; profile trong cùng khoảng thời gian có thể giúp tìm code path tiêu tốn CPU. Metrics cho biết CPU tăng; profile giúp phân rã mức sử dụng đó theo call stack. Logs có thể ghi deployment hoặc sự kiện xảy ra cùng lúc. Khi các tín hiệu có Resource và thời gian nhất quán, người vận hành có thể chuyển từ phát hiện vấn đề sang xác định nguyên nhân.

## Vì sao phải đặt ranh giới thử nghiệm?

Profiles và các tín hiệu mới có thể thay đổi trong quá trình phát triển về data model, semantic conventions, OTLP support, SDK API, Collector pipeline và backend ingestion. Nếu bật rộng trước khi kiểm tra tương thích, hệ thống có thể gặp một số vấn đề:

- Producer tạo profile nhưng Collector không có receiver hoặc exporter tương ứng.
- Backend nhận được payload nhưng chưa hỗ trợ truy vấn hoặc symbolization đúng cách.
- Version khác nhau diễn giải attribute, sample type hoặc resource metadata khác nhau.
- Profile thu thập quá thường xuyên làm tăng CPU, memory, network hoặc disk.
- Dữ liệu stack/symbol hoặc label chứa thông tin nội bộ không phù hợp để chia sẻ.
- Một component thử nghiệm làm ảnh hưởng pipeline traces, metrics hoặc logs đang ổn định.
- Dashboard hoặc alert phụ thuộc vào schema chưa ổn định, khiến nâng cấp sau này khó khăn.

Ranh giới thử nghiệm giúp kiểm tra lợi ích và chi phí trong phạm vi có thể rollback. Nó cũng làm rõ dữ liệu thử nghiệm có được dùng cho quyết định production hay chỉ phục vụ đánh giá kỹ thuật.

## Đánh giá mức độ trưởng thành và tương thích

Trước khi chọn công cụ hoặc cấu hình, lập ma trận tương thích theo phiên bản:

| Thành phần | Cần xác minh | Câu hỏi cần trả lời |
| --- | --- | --- |
| Profiler/JVM integration | JVM version, profiler version, Java Agent/SDK integration | Có hỗ trợ runtime và loại profile cần đo không? |
| Data model | Profile sample types, stack representation, timestamps và attributes | Dữ liệu được biểu diễn theo schema nào? |
| SDK/exporter | API và protocol hỗ trợ profiles | Producer có export đúng định dạng mà Collector nhận không? |
| OTLP/protocol | Phiên bản protocol và signal support | Có tương thích giữa producer và receiver không? |
| Collector | Distribution, version, receiver, processor, exporter và feature gate | Binary thực tế có component profiles hay không? |
| Backend | Ingest, storage, query, symbolization và retention | Backend có đọc và hiển thị profile đúng cách không? |
| Instrumentation context | Resource, service version, trace/span correlation | Có xác định được profile thuộc service và workload nào không? |

Không suy luận rằng một Collector hỗ trợ traces, metrics và logs thì tự động hỗ trợ profiles. Một số capability có thể chỉ xuất hiện trong distribution hoặc phiên bản cụ thể, còn component khác vẫn đang thử nghiệm. Xác minh tài liệu và release notes của đúng binary, không sao chép cấu hình từ một môi trường khác mà chưa kiểm tra.

### Ghi lại compatibility matrix

Một bản ghi thử nghiệm nên có tối thiểu:

- Java runtime và Spring Boot version.
- Profiler hoặc agent version, cách attach và quyền cần thiết.
- OpenTelemetry SDK/Java Agent version nếu có tham gia export.
- Collector distribution, image digest và version.
- Component/feature gate cần bật cho profiles.
- Protocol/schema version và loại profile được hỗ trợ.
- Backend version, ingest mode và khả năng symbolization.
- Kết quả test export, query, overhead và recovery.

Gắn compatibility matrix với config revision hoặc release record. Khi nâng một thành phần, có thể xác định nhanh cặp version nào đã được kiểm thử và cặp nào cần xác minh lại.

## Tách phạm vi thử nghiệm khỏi pipeline ổn định

Không nên để một pipeline profiles thử nghiệm làm thay đổi đường xử lý traces, metrics và logs đang phục vụ SLO. Có thể tách theo các ranh giới sau:

- **Workload:** chỉ chọn một service hoặc nhóm canary không mang traffic quan trọng.
- **Runtime:** dùng profiler config riêng, giới hạn process hoặc container được phép attach.
- **Endpoint:** dùng endpoint nội bộ dành riêng cho profile traffic.
- **Collector:** dùng Collector instance hoặc deployment thử nghiệm nếu component còn experimental hoặc có yêu cầu tài nguyên khác biệt.
- **Pipeline:** tách signal/pipeline và exporter theo khả năng được hỗ trợ; không giả định mọi Collector version có pipeline `profiles` giống nhau.
- **Backend:** dùng tenant, project hoặc namespace riêng để tránh trộn dữ liệu thử nghiệm với dữ liệu production.
- **Retention:** đặt thời gian lưu ngắn và quyền truy cập giới hạn cho profile thử nghiệm.

Mô hình ranh giới có thể hình dung như sau:

```mermaid
flowchart LR
    A[Canary Java service] --> B[Profiler / profile producer]
    B --> C[Experimental endpoint]
    C --> D[Isolated Collector]
    D --> E[Experimental profile backend]
    F[Stable traces metrics logs] --> G[Stable Collector pipeline]
    G --> H[Production backends]
```

Sơ đồ thể hiện nguyên tắc cô lập, không phải cấu hình component cụ thể. Tên receiver, exporter và pipeline profiles phụ thuộc distribution/version; chỉ bật sau khi xác minh binary hỗ trợ.

### Tránh ảnh hưởng pipeline ổn định

Nếu dùng chung Collector process, cần đo tác động của profile ingestion lên CPU, memory, queue, disk và exporter worker. Nếu profile payload lớn hoặc component còn experimental, tách Collector instance thường tạo ranh giới lỗi và tài nguyên rõ hơn. Khi dùng chung process, giới hạn resource và queue, đồng thời đảm bảo cấu hình thử nghiệm không thay đổi thứ tự processor hoặc exporter của pipeline hiện có.

Không dùng một extension/processor experimental làm dependency bắt buộc cho pipeline traces, metrics hoặc logs ổn định. Có thể bật feature trong môi trường canary riêng và chỉ hợp nhất sau khi đánh giá tương thích, độ tin cậy và rollback.

## Chọn workload và thời gian thu thập

Profile cần workload đại diện. Một service không có traffic hoặc chỉ chạy test nhân tạo đơn giản có thể tạo profile không phản ánh hành vi production. Ngược lại, attach profiler vào mọi instance trong giờ cao điểm có thể làm tăng overhead đáng kể.

Thiết kế thử nghiệm theo các bước:

1. Chọn service có câu hỏi hiệu năng rõ ràng, ví dụ CPU tăng sau một release.
2. Chọn một canary instance hoặc nhóm nhỏ có thể quan sát riêng.
3. Xác định cửa sổ baseline trước khi bật profiler.
4. Chạy workload đại diện về request rate, concurrency và dependency.
5. Bật profile với duration và sampling rate giới hạn.
6. Tắt profile và so sánh CPU, memory, latency, throughput và error rate với baseline.
7. Lặp lại ở tải khác nhau nếu cần xác định quan hệ giữa tải và hotspot.

Không thu profile liên tục với cấu hình nặng chỉ vì backend có thể lưu dữ liệu. Chọn loại profile theo giả thuyết cần kiểm chứng; CPU profile không trả lời trực tiếp câu hỏi memory retention, còn heap profile không thay thế allocation profile.

## Đo overhead và tác động lên ứng dụng

Mỗi profiler có cách thu thập khác nhau. Sampling profiler thường lấy mẫu theo chu kỳ hoặc sự kiện; instrumentation-based profiler có thể thêm chi phí ở các điểm được instrument. Tác động thực tế phụ thuộc JVM, runtime flags, workload, profile type và sampling frequency.

Đo tối thiểu:

- CPU usage của ứng dụng trước, trong và sau profile.
- Heap usage, allocation rate và GC pause.
- Request latency p50/p95/p99 và throughput.
- Error rate và timeout.
- Kích thước profile payload và network bytes.
- CPU/memory của profiler, agent và Collector.
- Thời gian xử lý, ingest và symbolization ở backend.

Đặt ngưỡng dừng thử nghiệm trước khi bắt đầu, chẳng hạn nếu latency p95 hoặc error rate vượt guardrail đã thống nhất thì tự động tắt profiler hoặc rollback config. Ngưỡng cụ thể phải dựa trên baseline và SLO của service, không dùng một tỷ lệ chung cho mọi workload.

### Tách chi phí profiler khỏi chi phí ứng dụng

Khi profile làm CPU tăng, cần biết phần tăng đến từ workload hay profiler. So sánh canary có profiler với instance đối chứng không bật profiler trong cùng thời gian và điều kiện tải gần tương đương. Nếu chỉ có một instance, dùng các cửa sổ baseline/bật/tắt nhưng cần lưu ý traffic có thể thay đổi.

Không kết luận profiler an toàn chỉ vì CPU trung bình tăng ít. Kiểm tra tail latency, GC pause, lock contention và startup/shutdown. Một profiler có thể ảnh hưởng mạnh tới một số path hiếm dù trung bình toàn service không đổi nhiều.

## Kiểm soát dữ liệu nhạy cảm trong profiles

Profile thường chứa stack frame, tên package/class/method, symbol, module, thread name, runtime metadata và labels do producer gắn vào. Những thông tin này có thể tiết lộ cấu trúc code, tên dịch vụ nội bộ, thư mục build hoặc chi tiết triển khai. Nếu labels được thêm từ request context, profile có thể vô tình chứa tenant ID, user ID, route động hoặc dữ liệu nghiệp vụ.

Trước khi gửi profile ra khỏi workload:

- Không gắn request body, token, password, email hoặc dữ liệu cá nhân vào profile labels.
- Hạn chế label theo user/session/request ID vì vừa nhạy cảm vừa tăng cardinality.
- Xem xét việc công khai package/class/method names với backend hoặc tenant bên ngoài.
- Bảo vệ debug symbols và source mapping; chỉ người có quyền mới được truy cập.
- Mã hóa đường truyền và giới hạn quyền đọc profile ở backend.
- Đặt retention ngắn cho profile thử nghiệm và xóa dữ liệu khi hết mục đích.
- Ghi nhận nguồn profile, service owner, môi trường và thời điểm thu thập.

Profile có thể không chứa raw application payload, nhưng không nên mặc định chúng vô hại. Stack trace và symbol có thể giúp suy ra thành phần nội bộ; labels tùy chỉnh có thể mang dữ liệu nhạy cảm. Áp dụng data classification trước khi mở rộng phạm vi thu thập.

## Liên kết profiles với traces và metrics

Giá trị của profiles tăng khi có thể đối chiếu với thời gian và service context của traces/metrics. Ví dụ, metrics cho thấy CPU tăng lúc 10:15; trace cho thấy endpoint `/checkout` chậm; profile trong cùng cửa sổ có thể chỉ ra call stack tiêu tốn CPU.

Để liên kết có ý nghĩa:

- Dùng `service.name`, `service.version`, environment và host/pod metadata nhất quán.
- Đồng bộ thời gian giữa ứng dụng, Collector và backend.
- Ghi nhận profile window start/end và workload đang chạy.
- Nếu implementation hỗ trợ trace/span correlation trong profile, xác minh semantics và cách backend hiển thị trước khi dựa vào nó.
- Không giả định mọi profile sample đều có `trace_id` hoặc `span_id`; correlation phụ thuộc producer, protocol và backend.
- Không đưa Trace ID hoặc Span ID vào metric labels có cardinality cao.

Profiles thường tổng hợp mẫu trong một khoảng thời gian, còn trace mô tả từng operation. Không nên gắn toàn bộ profile vào một span giả nếu không có quan hệ thời gian/ngữ nghĩa phù hợp. Dùng Resource và timestamp để đối chiếu trước; chỉ dùng liên kết trace/span khi data model và implementation hỗ trợ rõ ràng.

## Ranh giới ở tầng Collector

Collector có thể là điểm tiếp nhận, xử lý và chuyển tiếp profiles nếu distribution/version có component tương ứng. Trước khi cấu hình cần xác minh:

- Receiver có hỗ trợ profile signal và định dạng producer gửi không.
- Processor có giữ nguyên hoặc xử lý đúng profile payload không.
- Exporter có thể chuyển tiếp profile data tới backend đích không.
- Internal telemetry có thể quan sát accepted/refused/sent/failed profile data không.
- Queue, memory limiter và storage có phù hợp với kích thước profile payload không.
- Component có feature gate hoặc trạng thái experimental cần bật không.

Không sao chép cấu hình traces pipeline rồi đổi tên thành `profiles` và giả định nó chạy được. Cấu trúc pipeline, component ID và signal support cần khớp phiên bản Collector thực tế. Nếu chưa có hỗ trợ chính thức trong distribution, giữ profile ở đường thử nghiệm riêng của công cụ và không đưa vào pipeline production đang được quản trị.

### Kiểm tra khả năng hỗ trợ trước khi triển khai

Tạo một bảng kiểm tra theo binary:

| Kiểm tra | Kết quả cần ghi |
| --- | --- |
| Collector image/version | Tag và digest chính xác. |
| Profile receiver | Có/không; tên component và trạng thái. |
| Profile processor | Có/không; thao tác được hỗ trợ. |
| Profile exporter | Có/không; backend và format đích. |
| Feature gate | Tên, trạng thái mặc định và cách bật/tắt. |
| Internal metrics | Metric accepted/refused/sent/failed có thể quan sát. |
| Restart/upgrade | Queue/profile state có tương thích và phục hồi không. |

Nếu bất kỳ thành phần bắt buộc nào chưa hỗ trợ, đánh dấu thử nghiệm là chưa đủ điều kiện end-to-end. Không dùng một đường chuyển đổi không được kiểm chứng trong production chỉ để làm cho dashboard hiển thị profile.

## Versioning và schema evolution

Khi tín hiệu mới còn phát triển, data model và semantic conventions có thể thay đổi. Cần ghi lại:

- Version producer/profiler và profile format.
- Version protocol hoặc schema được export.
- Version Collector và component xử lý.
- Version backend/parser/symbolizer.
- Mapping Resource attributes và labels.
- Các thay đổi không tương thích giữa các lần thử nghiệm.

Tách dữ liệu thử nghiệm theo tenant/index hoặc namespace để schema mới không làm hỏng query của profile cũ. Khi nâng version, chạy lại bộ test tương thích và xác nhận backend vẫn parse được dữ liệu lịch sử nếu cần.

Không dùng profile schema chưa ổn định làm hợp đồng tích hợp bắt buộc giữa nhiều team. Nếu cần chia sẻ, công bố rõ trạng thái experimental, version, retention và giới hạn hỗ trợ.

## Quy trình thử nghiệm có kiểm soát

Một thử nghiệm profiles có thể chia thành các gate:

### Gate 1: xác định mục tiêu

- Viết câu hỏi hiệu năng cụ thể cần trả lời.
- Chọn loại profile phù hợp.
- Xác định service, môi trường, owner và thời gian thử nghiệm.
- Đặt guardrail cho CPU, latency, memory và error rate.
- Xác định dữ liệu nhạy cảm có thể xuất hiện và người được phép xem.

### Gate 2: xác minh tương thích

- Kiểm tra JVM/profiler/SDK version.
- Kiểm tra Collector distribution và profile component support.
- Kiểm tra protocol/schema và backend ingest/query.
- Xác nhận đường truyền TLS/authentication và storage.
- Validate cấu hình trong môi trường thử nghiệm.

### Gate 3: canary

- Chọn một instance hoặc workload nhỏ.
- Chạy baseline không bật profiler.
- Bật profile với duration/rate giới hạn.
- Theo dõi overhead và chất lượng payload.
- Tắt profile và xác nhận ứng dụng trở về baseline.

### Gate 4: đánh giá

- Profile có trả lời câu hỏi ban đầu không?
- Dữ liệu có gắn đúng service/version/environment không?
- Backend có truy vấn và symbolization đúng không?
- Overhead có nằm trong guardrail không?
- Có dữ liệu nhạy cảm hoặc cardinality ngoài dự kiến không?
- Collector và backend có ổn định trong suốt thử nghiệm không?

### Gate 5: quyết định mở rộng

Chỉ mở rộng khi lợi ích được chứng minh, component tương thích, overhead chấp nhận được, data handling được phê duyệt và có runbook rollback. Nếu chưa đạt, giữ thử nghiệm trong phạm vi nhỏ hoặc dừng và ghi rõ blocker.

## Rollback và dừng thử nghiệm

Một thử nghiệm cần có cách dừng trước khi bật. Runbook nên nêu:

1. Cách tắt profiler hoặc detach agent.
2. Cách rollback config/feature gate của Collector.
3. Cách chặn profile endpoint nếu có nguy cơ dữ liệu bị gửi sai đích.
4. Cách xử lý queue/profile payload còn tồn đọng.
5. Cách thu hồi credential và quyền truy cập backend.
6. Cách xóa profile thử nghiệm theo retention/data policy.
7. Cách xác nhận traces, metrics và logs ổn định không bị ảnh hưởng.

Không xóa queue hoặc storage ngay khi rollback nếu chưa xác định dữ liệu còn chờ và yêu cầu lưu giữ. Không giữ profiler bật chỉ để tránh mất dữ liệu thử nghiệm khi overhead đã vượt guardrail; ưu tiên an toàn và ổn định workload.

## Tiêu chí chấp nhận một thử nghiệm profiles

| Nhóm | Tiêu chí |
| --- | --- |
| Giá trị kỹ thuật | Profile trả lời câu hỏi đã xác định và có thể tái hiện kết quả. |
| Tương thích | Producer, Collector và backend hỗ trợ cùng format/schema đã kiểm thử. |
| Chất lượng dữ liệu | Có service/version/environment, thời gian và loại profile rõ ràng. |
| Overhead | CPU, memory, latency và error rate không vượt guardrail. |
| Bảo mật | Labels, symbols, endpoint, credential và retention được kiểm soát. |
| Cô lập | Pipeline thử nghiệm không làm suy giảm traces, metrics và logs ổn định. |
| Vận hành | Có dashboard, owner, runbook, rollback và giới hạn thời gian. |
| Quản trị | Trạng thái experimental và version compatibility được ghi lại. |

## Những lỗi cần tránh

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Bật profiles cho toàn bộ production ngay lần đầu | Overhead và volume khó dự đoán; khó cô lập lỗi. | Bắt đầu từ một canary workload. |
| Giả định mọi Collector hỗ trợ profiles | Cấu hình không được nhận hoặc profile không được export. | Kiểm tra distribution/version và component support. |
| Dùng profile thay cho traces | Mất thông tin request-level và quan hệ dependency. | Dùng profiles bổ sung cho traces/metrics/logs. |
| Thu profile quá lâu hoặc quá thường xuyên | Tăng CPU, memory, disk và network. | Đặt duration, rate và thời gian bật rõ ràng. |
| Gắn user/request ID vào profile labels | Lộ dữ liệu và tăng cardinality. | Dùng Resource ổn định và loại bỏ định danh nhạy cảm. |
| Giả định profile luôn có trace/span ID | Query correlation sai hoặc không hoạt động. | Xác minh khả năng correlation của producer/data model/backend. |
| Dùng schema experimental làm hợp đồng production | Upgrade có thể phá parser và dashboard. | Version hóa và tách tenant/index thử nghiệm. |
| Không có rollback | Khó dừng khi overhead hoặc data leak xảy ra. | Viết và diễn tập runbook trước khi bật. |

## Checklist trước khi mở rộng profiles

- Câu hỏi hiệu năng và loại profile đã được xác định.
- Workload canary, duration và sampling rate đã giới hạn.
- JVM/profiler/SDK/Collector/backend compatibility đã được xác minh.
- Data model, protocol và schema version đã được ghi lại.
- Profile pipeline tách khỏi luồng telemetry ổn định khi cần.
- Resource attributes và timestamp đủ để nhận diện service/version/environment.
- Trace correlation chỉ được dùng khi implementation hỗ trợ rõ ràng.
- Labels, symbols và profile payload đã được kiểm tra về dữ liệu nhạy cảm.
- CPU, memory, latency, error rate, payload và storage overhead nằm trong guardrail.
- Có dashboard, alert, owner, retention và runbook rollback.
- Traces, metrics và logs hiện hữu không bị suy giảm sau thử nghiệm.

Ranh giới thử nghiệm tín hiệu mới như profiles giúp tổ chức đánh giá lợi ích mà không làm ảnh hưởng nền tảng observability đang ổn định. Hãy bắt đầu từ câu hỏi hiệu năng cụ thể, chọn workload canary, xác minh tương thích producer–Collector–backend, giới hạn overhead và kiểm soát dữ liệu nhạy cảm. Profiles bổ sung góc nhìn về call stack và tài nguyên cho traces, metrics và logs; chỉ mở rộng khi schema, vận hành, bảo mật và rollback đều đã được kiểm chứng.
