# Giữ bằng chứng cả khi công cụ gây lỗi hoặc bộ phát tải bị hỏng

Trong kiểm thử độ tin cậy, công cụ tạo lỗi, bộ phát tải và hệ thống thu thập telemetry đều có thể trở thành nguồn lỗi. Một bộ phát tải bị treo có thể khiến lưu lượng thực tế thấp hơn cấu hình; bộ tiêm lỗi mất kết nối có thể khiến lỗi không được áp dụng hoặc vẫn còn hoạt động sau khi bài thử dừng; collector bị đầy đĩa có thể làm mất log đúng lúc dịch vụ gặp sự cố. Nếu chỉ quan sát kết quả cuối cùng, nhóm kiểm thử có thể kết luận sai rằng hệ thống chịu lỗi tốt hoặc thất bại trong khi chính công cụ thử nghiệm đã hỏng.

Bài học này trình bày cách thiết kế bằng chứng độc lập với thành phần đang được kiểm thử. Mục tiêu là giữ được dòng thời gian, dữ liệu đo, trạng thái công cụ, trạng thái lỗi được tiêm và kết quả nghiệp vụ ngay cả khi một phần của bộ thử nghiệm gặp sự cố. Một kết quả chỉ đáng tin khi người đọc có thể xác định điều gì đã xảy ra, công cụ có thực hiện đúng ý định hay không, khoảng dữ liệu nào còn đầy đủ và kết luận nào vẫn được hỗ trợ bởi bằng chứng.

## 1. Phân biệt hệ thống được kiểm thử và hệ thống dùng để kiểm thử

Một bài kiểm thử độ tin cậy thường có ít nhất bốn nhóm thành phần:

1. **System under test (SUT):** dịch vụ, cơ sở dữ liệu, hàng đợi và các phụ thuộc cần xác minh.
2. **Load generator:** tạo yêu cầu theo mô hình tải, theo dõi tốc độ gửi, tốc độ hoàn tất và lỗi phía client.
3. **Fault injector:** tạo hoặc loại bỏ lỗi có chủ đích như độ trễ, mất kết nối, dừng tiến trình hoặc chuyển tuyến.
4. **Evidence and observability stack:** thu thập metric, log, trace, sự kiện điều khiển, trạng thái công cụ và kết quả đối chiếu dữ liệu.

Bốn nhóm này có thể ảnh hưởng lẫn nhau. Ví dụ, load generator chạy trên cùng máy với collector có thể chiếm CPU và làm collector trễ. Fault injector sử dụng chung mạng quản trị với SUT có thể mất khả năng điều khiển khi mạng gặp lỗi. Nếu collector chỉ chạy bên trong cụm đang được thử nghiệm, một sự cố ở cụm có thể đồng thời làm mất cả dịch vụ lẫn bằng chứng về sự cố.

Vì vậy, khi thiết kế kiến trúc kiểm thử, cần xác định rõ:

- Thành phần nào là đối tượng được thử và thành phần nào chỉ phục vụ thử nghiệm.
- Thành phần nào có thể hỏng cùng lúc do dùng chung máy, mạng, vùng triển khai, thông tin xác thực hoặc dung lượng lưu trữ.
- Bằng chứng nào được thu từ bên trong SUT và bằng chứng nào được thu độc lập từ bên ngoài.
- Ai hoặc thành phần nào có thể dừng tải, gỡ lỗi được tiêm và xác nhận môi trường đã an toàn.
- Nếu một nguồn bằng chứng mất kết nối, nguồn dự phòng nào vẫn còn hoạt động.

Một nguyên tắc thiết kế hữu ích là không đặt toàn bộ khả năng quan sát vào cùng miền lỗi với thành phần đang được kiểm thử. Không phải mọi hệ thống đều cần một nền tảng giám sát riêng biệt hoàn toàn, nhưng ít nhất phải có một đường thu thập độc lập đủ để xác định trạng thái bài thử, thời điểm gián đoạn và tình trạng của công cụ.

## 2. Xây dựng mô hình bằng chứng trước khi chạy

Bằng chứng cần được xác định trước khi bắt đầu tạo tải hoặc tiêm lỗi. Nếu chỉ quyết định cần giữ gì sau khi sự cố xảy ra, nhóm có thể phát hiện rằng log đã bị xoay vòng, metric có độ phân giải quá thô hoặc collector không ghi nhận trạng thái của load generator.

Một mô hình bằng chứng nên có bốn lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Trạng thái bài thử | Bài thử đã chạy cấu hình nào, ở giai đoạn nào? | Run ID, cấu hình, phiên bản, mốc bắt đầu/kết thúc |
| Trạng thái công cụ | Công cụ có thực sự tạo tải hoặc gây lỗi như dự kiến? | Heartbeat, số yêu cầu gửi, throughput, trạng thái injector |
| Hành vi SUT | Dịch vụ phản ứng như thế nào? | SLI, latency, lỗi, log, trace, hàng đợi, tài nguyên |
| Kết quả dữ liệu | Giao dịch và dữ liệu có còn đúng sau sự cố? | Mã giao dịch, trạng thái xác nhận, đối chiếu bất biến, checksum |

Với mỗi tín hiệu, hãy ghi rõ nguồn, tần suất lấy mẫu, thời gian lưu, cách phát hiện mất dữ liệu và người hoặc hệ thống sở hữu nguồn đó. Ví dụ, throughput do load generator báo cáo là bằng chứng về lượng yêu cầu mà công cụ quan sát được; request rate tại gateway là bằng chứng về lượng yêu cầu đến hệ thống. Hai con số này cần được đối chiếu vì chúng có thể chênh lệch do lỗi mạng, retry hoặc bộ phát tải bị bão hòa.

Nên định nghĩa các sự kiện chuẩn hóa cho vòng đời một bài thử:

- RUN_CREATED: tạo định danh và manifest cho lượt chạy.
- BASELINE_STARTED / BASELINE_COMPLETED: bắt đầu và kết thúc đo đường cơ sở.
- LOAD_STARTED / LOAD_CHANGED / LOAD_STOPPED: thay đổi tải thực tế.
- FAULT_REQUESTED: yêu cầu áp dụng lỗi.
- FAULT_CONFIRMED: có bằng chứng lỗi đã được áp dụng.
- FAULT_REMOVED: yêu cầu gỡ lỗi.
- RECOVERY_CONFIRMED: xác nhận trạng thái đã phục hồi.
- TOOL_DEGRADED / TOOL_FAILED: công cụ suy giảm hoặc mất khả năng hoạt động.
- COLLECTOR_GAP: phát hiện khoảng trống trong dữ liệu thu thập.
- RUN_COMPLETED / RUN_ABORTED: kết thúc bình thường hoặc dừng do điều kiện an toàn.

Mỗi sự kiện nên chứa run ID, event ID, tên thành phần, loại sự kiện, thời gian, trạng thái trước/sau và mã tương quan nếu có. Sự kiện điều khiển phải được lưu riêng với log ứng dụng để khi SUT ngừng hoạt động, nhóm vẫn biết lệnh tiêm lỗi đã được gửi và có được xác nhận hay chưa.

## 3. Thu thập bằng chứng ngoài miền lỗi của SUT

Telemetry nội bộ vẫn rất quan trọng vì nó cho thấy điều gì xảy ra bên trong ứng dụng. Tuy nhiên, khi tiến trình hoặc toàn bộ cụm bị dừng, chính nguồn nội bộ đó có thể không gửi được dữ liệu cuối cùng. Hãy kết hợp ít nhất một số nguồn độc lập:

- **External probes:** gửi yêu cầu kiểm tra từ ngoài cụm để xác nhận người dùng có thể truy cập dịch vụ.
- **Gateway hoặc load balancer metrics:** đo lưu lượng thực sự tới điểm vào dịch vụ và tỷ lệ phản hồi.
- **Host hoặc infrastructure metrics:** quan sát máy chủ, container, mạng, đĩa và trạng thái nền tảng từ lớp quản trị.
- **Independent collector:** nhận dữ liệu từ SUT và công cụ thử nghiệm qua một đường truyền hoặc miền triển khai khác.
- **Durable event store:** lưu sự kiện điều khiển và trạng thái bài thử vào nơi có khả năng tồn tại qua sự cố của SUT.
- **Client-side records:** lưu kết quả từng yêu cầu hoặc một mẫu có định danh từ load generator.

Không nhất thiết mọi metric đều phải được nhân bản. Hãy chọn các tín hiệu có thể chứng minh tiêu chí chấp nhận: dịch vụ có còn đáp ứng không, tải có thực sự đến không, lỗi có được áp dụng không, thời gian gián đoạn là bao lâu và dữ liệu có đúng không.

Một phép kiểm tra độc lập có thể dùng endpoint tổng hợp hoặc luồng giao dịch thử. Endpoint health đơn giản chỉ xác nhận tiến trình trả lời; nó không chứng minh chức năng nghiệp vụ hoạt động. Vì vậy, với luồng quan trọng, hãy bổ sung synthetic transaction có dữ liệu thử được đánh dấu rõ ràng và có thể đối chiếu sau bài thử.

### Dùng nhiều góc nhìn để xác định nguồn gây lỗi

Khi thấy throughput giảm, không nên lập tức kết luận SUT không chịu tải. So sánh các tín hiệu:

| Quan sát | Diễn giải có thể xảy ra |
|---|---|
| Load generator gửi ít yêu cầu; CPU của generator chạm giới hạn; gateway cũng nhận ít yêu cầu | Bộ phát tải có thể là nút thắt |
| Generator gửi đủ; gateway nhận đủ; SUT hoàn tất ít và hàng đợi tăng | SUT hoặc phụ thuộc có thể đang bão hòa |
| Generator báo timeout; gateway không ghi nhận yêu cầu tương ứng | Lỗi có thể nằm trên đường truyền hoặc tại điểm gửi |
| Gateway ghi nhận yêu cầu nhưng client không nhận phản hồi | Phản hồi có thể bị mất sau khi SUT xử lý |
| SUT báo khỏe nhưng synthetic transaction thất bại | Health check chưa phản ánh chức năng nghiệp vụ |
| Dashboard ngừng cập nhật trong khi external probe vẫn chạy | Đường thu thập hoặc hiển thị telemetry có thể bị lỗi |

Đây là các dấu hiệu để điều tra, không phải kết luận tự động. Cần đối chiếu mốc thời gian, mã yêu cầu và trạng thái công cụ trước khi quy nguyên nhân.

## 4. Giám sát sức khỏe của load generator

Load generator là một phần của phép đo. Nếu công cụ không thể tạo đủ tải, kết quả của bài kiểm thử tải và độ tin cậy có thể mất giá trị.

Theo dõi cả cấu hình dự kiến và tải thực tế:

- Số worker, thread, virtual user hoặc tiến trình đang hoạt động.
- Số yêu cầu dự kiến, số yêu cầu thực sự gửi và số yêu cầu hoàn tất.
- Throughput gửi đi và throughput nhận phản hồi.
- Latency phía client, timeout, lỗi kết nối và lỗi phân tích phản hồi.
- CPU, bộ nhớ, file descriptor, socket, băng thông và giới hạn cổng tạm của máy phát tải.
- Độ sâu hàng đợi nội bộ, số tác vụ chờ và thời gian lập lịch.
- Heartbeat, thời điểm báo cáo cuối cùng và bộ đếm sequence tăng liên tục.

Đặc biệt, phải phân biệt **target rate** với **achieved rate**. Target rate là tốc độ được cấu hình; achieved rate là tốc độ công cụ thực sự tạo ra. Báo cáo chỉ ghi target rate có thể khiến một bài thử được mô tả là chạy ở 10.000 yêu cầu/giây trong khi generator chỉ gửi được 4.000 yêu cầu/giây.

Có thể đặt ngưỡng sức khỏe cho generator, ví dụ:

- Heartbeat phải xuất hiện trong khoảng thời gian xác định.
- Bộ đếm sequence phải tiếp tục tăng.
- Achieved rate phải nằm trong biên sai số so với target rate.
- Tỷ lệ lỗi nội bộ của generator không vượt ngưỡng đã định.
- CPU, bộ nhớ và network của generator còn đủ dư địa.
- Không có khoảng trống bất thường giữa số yêu cầu được lập lịch và số yêu cầu được gửi.

Các ngưỡng này phụ thuộc công cụ và mô hình tải. Cần hiệu chuẩn generator trước khi dùng nó làm bằng chứng về giới hạn của SUT. Có thể chạy thử generator với một endpoint đơn giản hoặc một hệ thống tham chiếu đã biết năng lực để xác định giới hạn của chính công cụ.

Nếu generator bị bão hòa, bài thử phải được đánh dấu là không hợp lệ hoặc không đủ bằng chứng cho khoảng thời gian bị ảnh hưởng. Không ngoại suy năng lực của SUT từ một mức tải mà công cụ không tạo ra được.

## 5. Giám sát fault injector và xác nhận trạng thái lỗi

Fault injector cần ghi lại cả ý định điều khiển lẫn trạng thái thực tế. Việc API của công cụ trả về thành công chỉ chứng minh lệnh được chấp nhận ở lớp điều khiển; chưa chắc lỗi đã xuất hiện trên đúng tài nguyên hoặc đúng luồng lưu lượng.

Với mỗi lần tiêm lỗi, lưu:

1. Fault ID và run ID.
2. Thành phần, tài nguyên hoặc phạm vi lưu lượng mục tiêu.
3. Loại lỗi, tham số và thời lượng dự kiến.
4. Thời điểm gửi yêu cầu áp dụng lỗi.
5. Kết quả xác nhận từ lớp điều khiển.
6. Bằng chứng độc lập rằng lỗi đã có hiệu lực.
7. Thời điểm yêu cầu gỡ lỗi và thời điểm xác nhận đã gỡ.
8. Trạng thái cuối cùng của tài nguyên bị tác động.

Ví dụ, khi mô phỏng độ trễ mạng, cần xác nhận bộ đếm hoặc phép đo mạng cho thấy độ trễ đã tăng trên đường đi được chọn. Khi dừng một node, cần xác nhận node thực sự ngừng phục vụ và bộ định tuyến đã thay đổi trạng thái. Nếu chỉ có lệnh yêu cầu mà không có xác nhận, không thể khẳng định fault injection đã diễn ra.

### Thiết kế tự gỡ lỗi khi injector mất điều khiển

Một lỗi được tiêm có thể còn tồn tại sau khi injector bị treo hoặc mất kết nối. Điều này đặc biệt nguy hiểm nếu bài thử dừng nhưng môi trường vẫn bị suy giảm.

Các biện pháp nên cân nhắc:

- Gắn thời hạn (TTL) cho cấu hình lỗi để nó tự hết hiệu lực.
- Dùng lease có thời hạn; chỉ gia hạn khi bộ điều phối còn khỏe.
- Có watchdog độc lập theo dõi trạng thái injector và gỡ lỗi khi mất heartbeat.
- Dùng cơ chế cleanup có thể chạy từ control plane riêng.
- Ghi lại trạng thái lỗi ở nơi bền vững để một tiến trình phục hồi có thể biết phải gỡ gì.
- Xác minh trạng thái thực tế sau cleanup thay vì chỉ dựa vào mã trả về.

Trước khi chạy, hãy xác định hành động an toàn khi injector mất liên lạc. Tùy loại lỗi, hành động đó có thể là gỡ lỗi ngay, chờ TTL tự hết, dừng phát tải hoặc yêu cầu người vận hành can thiệp. Quy tắc phải phù hợp với tác động của lỗi và khả năng khôi phục của môi trường.

## 6. Bảo vệ dữ liệu khi collector hoặc đường truyền bị gián đoạn

Collector có thể bị mất kết nối, quá tải, đầy đĩa hoặc khởi động lại. Nếu dữ liệu chỉ được giữ trong bộ nhớ, các sự kiện cuối cùng trước sự cố có thể biến mất.

Một kiến trúc thu thập có khả năng chịu lỗi thường kết hợp:

- **Local durable spool:** ghi tạm dữ liệu vào đĩa cục bộ trước khi gửi đi.
- **Buffered forwarding:** xếp hàng dữ liệu chưa gửi và chuyển tiếp khi kết nối được khôi phục.
- **Acknowledgement:** chỉ đánh dấu một batch đã giao khi đích xác nhận nhận thành công.
- **Retry có giới hạn và backoff:** tránh tạo bão retry khi collector đích đang lỗi.
- **Sequence number:** phát hiện bản ghi thiếu, trùng hoặc đến sai thứ tự.
- **Capacity monitoring:** theo dõi dung lượng spool, tuổi bản ghi cũ nhất và tốc độ tăng hàng đợi.
- **Retention policy:** giữ đủ dữ liệu thô cho thời gian phân tích và điều tra.

Nếu hệ thống hỗ trợ, nên dùng cơ chế gửi ít nhất một lần (at-least-once) cùng event ID ổn định và xử lý trùng ở phía nhận. Không giả định mọi pipeline đều bảo đảm đúng một lần (exactly-once). Khi đọc dữ liệu, hãy phát hiện bản ghi trùng theo ID và bảo toàn thông tin nguồn để không cộng hai lần một sự kiện.

Khi collector bị gián đoạn, cần ghi rõ khoảng thời gian không có dữ liệu. Nếu có spool và gửi bù, kiểm tra sequence liên tục và số bản ghi đã được xác nhận. Nếu không thể phục hồi đầy đủ, đánh dấu khoảng trống (telemetry gap) trong báo cáo. Không nội suy khoảng trống thành dữ liệu hợp lệ nếu chưa có nguồn độc lập hỗ trợ.

Cần theo dõi chính collector như một dịch vụ: heartbeat, queue depth, số batch gửi thành công/thất bại, tuổi bản ghi chờ lâu nhất, dung lượng đĩa và tỷ lệ mất mẫu. Một dashboard xanh không có nghĩa collector khỏe nếu dữ liệu không còn được cập nhật.

## 7. Đồng bộ thời gian và dựng lại dòng thời gian sự cố

Để chứng minh thứ tự xảy ra, các nguồn dữ liệu phải có mốc thời gian đáng tin cậy. Sai lệch đồng hồ có thể làm một log cho thấy phản hồi xảy ra trước khi yêu cầu được gửi, hoặc làm thời gian failover bị tính sai.

Nên lưu đồng thời:

- Timestamp UTC từ đồng hồ hệ thống đã đồng bộ.
- Monotonic timestamp hoặc elapsed time từ lúc bắt đầu bài thử, nếu công cụ hỗ trợ.
- Thời điểm nhận sự kiện tại collector.
- Sequence number để giữ thứ tự trong cùng một nguồn.
- Run ID, event ID và correlation ID để nối các bản ghi liên quan.

UTC giúp so sánh giữa máy và vùng; monotonic clock giúp đo khoảng thời gian trên cùng tiến trình mà không bị ảnh hưởng bởi việc chỉnh đồng hồ hệ thống. Timestamp nhận tại collector giúp phát hiện dữ liệu được gửi trễ so với lúc sự kiện thực sự xảy ra.

Một dòng thời gian có thể được dựng như sau:

~~~text
T+00:00  RUN_STARTED
T+02:00  BASELINE_STABLE
T+05:00  LOAD_TARGET_CHANGED
T+05:03  LOAD_ACHIEVED_CONFIRMED
T+08:00  FAULT_REQUESTED
T+08:02  FAULT_CONFIRMED
T+08:04  EXTERNAL_PROBE_FAILED
T+08:06  LOAD_GENERATOR_HEARTBEAT_LOST
T+08:07  SAFETY_WATCHDOG_STOPPED_LOAD
T+08:09  FAULT_REMOVAL_CONFIRMED
T+08:12  SERVICE_RECOVERY_CONFIRMED
T+08:15  DATA_RECONCILIATION_COMPLETED
~~~

Dòng thời gian trên chỉ là ví dụ. Khi phân tích, hãy giữ riêng thời điểm yêu cầu điều khiển, thời điểm xác nhận trạng thái và thời điểm quan sát được tác động. Ba thời điểm này có thể khác nhau đáng kể.

Nếu một nguồn có đồng hồ không đáng tin cậy, không nên tự ý sắp xếp sự kiện chỉ theo timestamp của nguồn đó. Dùng sequence, thời gian nhận và các mốc tham chiếu độc lập để xác định thứ tự có thể chứng minh.

## 8. Manifest và tính toàn vẹn của gói bằng chứng

Mỗi lượt chạy nên có một manifest mô tả cấu hình và các tệp được tạo ra. Manifest giúp người khác xác định đúng bộ dữ liệu, phát hiện tệp thiếu và kiểm tra liệu tệp có bị thay đổi sau khi thu thập hay không.

Ví dụ cấu trúc manifest:

~~~json
{
  "run_id": "reliability-2026-12-10-001",
  "service": "order-api",
  "environment": "staging",
  "started_at_utc": "2026-12-10T02:00:00Z",
  "scenario": "dependency-latency-and-generator-failure",
  "sut_version": "build-reference",
  "load_profile": {
    "target_rate_per_second": 1200,
    "duration_seconds": 900
  },
  "faults": [
    {
      "fault_id": "fault-01",
      "type": "dependency-latency",
      "requested_at_utc": "2026-12-10T02:08:00Z",
      "confirmed": true
    }
  ],
  "artifacts": [
    {
      "path": "events.jsonl",
      "sha256": "recorded-during-export",
      "records": 1842
    },
    {
      "path": "generator-health.csv",
      "sha256": "recorded-during-export",
      "records": 900
    }
  ]
}
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Manifest thực tế nên chứa phiên bản công cụ, cấu hình đã chuẩn hóa, nguồn metric, thời gian lưu, trạng thái collector, kết quả cleanup và giới hạn đã biết của dữ liệu.

Sau khi kết thúc bài thử:

1. Đóng các luồng ghi và xác nhận mọi batch còn chờ đã được xử lý hoặc được đánh dấu chưa gửi.
2. Tạo danh sách artifact dự kiến và artifact thực tế.
3. Tính checksum như SHA-256 cho từng tệp đã xuất.
4. Ghi kích thước, số bản ghi, thời gian đầu/cuối và nguồn tạo tệp.
5. Kiểm tra sequence gap, bản ghi trùng và lỗi parse.
6. Lưu manifest cùng gói bằng chứng và đặt quyền truy cập phù hợp.
7. Nếu cần chuyển gói sang kho lưu trữ khác, xác minh checksum sau khi chuyển.

Checksum chứng minh nội dung tệp không thay đổi so với lúc tính checksum; nó không chứng minh nội dung ban đầu là đúng hoặc đầy đủ. Vì vậy, cần kết hợp checksum với kiểm tra số bản ghi, khoảng thời gian, nguồn dữ liệu và đối chiếu chéo.

Không đưa secret, token, mật khẩu, dữ liệu cá nhân hoặc payload nhạy cảm vào manifest và artifact nếu không cần thiết. Dùng định danh dữ liệu thử hoặc dữ liệu đã được làm sạch. Ghi lại cách che dữ liệu để người phân tích vẫn hiểu cấu trúc mà không làm lộ thông tin.

## 9. Phản ứng khi chính công cụ kiểm thử bị lỗi

Trước khi chạy, hãy xây dựng ma trận phản ứng cho từng loại lỗi công cụ. Điều này giúp nhóm phân biệt lỗi của SUT với lỗi của bộ thử nghiệm và ngăn trạng thái thử nghiệm không an toàn kéo dài.

| Tình huống | Hành động tức thời | Bằng chứng cần giữ | Cách phân loại |
|---|---|---|---|
| Load generator mất heartbeat | Dừng hoặc giảm tải theo chính sách an toàn | Heartbeat cuối, achieved rate, tài nguyên máy phát | Tool failure; khoảng tải sau mốc cuối không được xem là tải hợp lệ |
| Generator gửi thấp hơn target | Kiểm tra CPU, mạng, worker và queue; giảm tải hoặc bổ sung generator đã hiệu chuẩn | Target/achieved rate, tài nguyên, lỗi client | Invalid hoặc inconclusive cho mục tiêu tải bị thiếu |
| Fault injector mất kết nối | Kích hoạt watchdog/TTL; xác minh lỗi đã gỡ | Fault ID, trạng thái cuối, log cleanup | Không đóng bài thử cho đến khi trạng thái môi trường được xác nhận |
| Collector đầy đĩa | Bảo vệ dữ liệu hiện có, chuyển sang spool hoặc đích dự phòng | Dung lượng, batch cuối, sequence gap | Evidence gap; đánh giá lại tiêu chí cần telemetry |
| Dashboard không cập nhật | Kiểm tra nguồn thô và pipeline | Timestamp nguồn, timestamp nhận, collector health | Có thể là lỗi hiển thị; chưa đủ căn cứ kết luận SUT |
| Máy điều phối bị dừng | Dùng watchdog độc lập để dừng tải/gỡ lỗi theo lease | Sự kiện điều khiển cuối, trạng thái tài nguyên | Aborted nếu không thể xác minh đầy đủ |
| Máy phát tải và collector cùng lỗi | Dừng kịch bản qua control plane dự phòng nếu có | External probe, gateway, event store độc lập | Inconclusive nếu thiếu bằng chứng xác nhận tải và trạng thái SUT |

Các hành động cần có thứ tự ưu tiên. Trước hết bảo vệ môi trường và người dùng; tiếp theo dừng nguồn tải hoặc gỡ lỗi theo quy tắc đã định; sau đó bảo toàn dữ liệu còn có thể đọc; cuối cùng mới phân tích nguyên nhân. Không nên cố tiếp tục một kịch bản khi không còn biết injector đang ở trạng thái nào hoặc tải thực tế đã thay đổi ra sao.

Nếu một lỗi công cụ xảy ra sau khi fault đã được xác nhận, phải xem xét trạng thái lỗi có thể vẫn đang tác động lên SUT. Nếu lỗi công cụ xảy ra trước khi có xác nhận fault, không được ghi nhận rằng SUT đã vượt qua tình huống đó. Trạng thái cuối phải được xác minh bằng một nguồn độc lập.

## 10. Phân loại kết quả: đạt, không đạt hay chưa đủ bằng chứng

Một bài thử có thể tạo ra nhiều dữ liệu nhưng vẫn không đủ điều kiện kết luận. Cần phân biệt ba loại kết quả:

- **PASS:** các điều kiện chấp nhận đã định trước được kiểm tra đầy đủ; tải và fault thực tế được xác nhận; bằng chứng cần thiết không có khoảng trống ảnh hưởng kết luận; SUT đáp ứng mục tiêu.
- **FAIL:** phép thử hợp lệ và có bằng chứng cho thấy ít nhất một điều kiện chấp nhận không đạt.
- **INCONCLUSIVE / INVALID:** công cụ, nguồn đo hoặc môi trường thử bị lỗi đến mức không thể xác nhận điều kiện thử hay không thể đánh giá tiêu chí.

Ví dụ, nếu load generator dừng giữa bài thử và achieved rate giảm mạnh, việc SUT không phát sinh lỗi không chứng minh hệ thống chịu được target rate. Kết quả cho mục tiêu tải đó phải là inconclusive hoặc invalid. Nếu tải vẫn được gateway xác nhận, external probe và metric độc lập chứng minh SUT vượt ngưỡng lỗi trong thời gian fault hợp lệ, bài thử có thể được phân loại fail dù collector nội bộ bị mất một phần dữ liệu, miễn là các tiêu chí còn lại có nguồn bằng chứng đủ tin cậy.

Nên đánh giá từng tiêu chí riêng thay vì gán một trạng thái chung cho toàn bộ bài thử quá sớm. Ví dụ:

| Tiêu chí | Bằng chứng tối thiểu | Kết quả |
|---|---|---|
| Tạo đủ tải | Generator achieved rate và gateway ingress | PASS / FAIL / INCONCLUSIVE |
| Fault có hiệu lực | Injector state và tín hiệu độc lập tại đường tác động | PASS / FAIL / INCONCLUSIVE |
| Availability | External probe hoặc gateway success ratio | PASS / FAIL / INCONCLUSIVE |
| Latency | Đo phía client kết hợp đo phía server/gateway | PASS / FAIL / INCONCLUSIVE |
| Dữ liệu đúng | Danh sách giao dịch và đối chiếu bất biến | PASS / FAIL / INCONCLUSIVE |
| Cleanup | Trạng thái fault sau khi gỡ và kiểm tra môi trường | PASS / FAIL / INCONCLUSIVE |

Một khoảng trống telemetry không phải lúc nào cũng làm toàn bộ bài thử vô hiệu. Hãy xác định chính xác tiêu chí nào bị ảnh hưởng, liệu nguồn độc lập có thay thế được không và phạm vi thời gian không thể đánh giá. Báo cáo phải thể hiện giới hạn đó thay vì bỏ qua hoặc che lấp.

## 11. Ví dụ thực tế: generator hỏng trong lúc đang gây lỗi phụ thuộc

Giả sử một API đặt hàng đang chạy ở tải mục tiêu 1.200 yêu cầu/giây. Kịch bản tạo độ trễ cho dịch vụ thanh toán trong một khoảng thời gian, đồng thời theo dõi availability, latency và số đơn được tạo. Sau khi fault injector xác nhận độ trễ đã có hiệu lực, load generator mất heartbeat.

Một quy trình xử lý đáng tin cậy có thể diễn ra như sau:

1. Bộ giám sát độc lập phát hiện heartbeat của generator quá hạn và ghi TOOL_FAILED cùng timestamp.
2. Watchdog yêu cầu dừng phát tải. Nếu không nhận được xác nhận từ generator, control plane dự phòng ngắt phiên hoặc chặn nguồn tải theo cơ chế đã chuẩn bị.
3. Hệ thống kiểm tra trạng thái fault bằng fault ID. Nếu injector không còn điều khiển được, TTL hoặc lease hết hạn để gỡ cấu hình lỗi.
4. External probe và gateway tiếp tục ghi nhận khả năng phục vụ của API trong khi tải được dừng.
5. Collector lưu các batch đã nhận, kiểm tra sequence và ghi khoảng dữ liệu còn thiếu.
6. Sau khi xác nhận lỗi đã được gỡ, nhóm kiểm tra trạng thái dịch vụ, đối chiếu các mã đơn đã gửi và xác định có giao dịch nào chưa rõ kết quả hay không.
7. Báo cáo ghi rõ thời điểm tải hợp lệ kết thúc, thời điểm generator mất heartbeat, thời điểm fault được gỡ và phần dữ liệu nào còn thiếu.

Trong tình huống này, không thể kết luận SUT đạt mục tiêu chịu lỗi ở 1.200 yêu cầu/giây chỉ vì dịch vụ không còn lỗi sau khi generator dừng. Có thể vẫn đánh giá được một số tiêu chí trong khoảng fault đã xác nhận, nhưng tiêu chí yêu cầu duy trì tải đủ lâu phải được chạy lại nếu thời lượng hoặc lượng giao dịch thực tế chưa đạt kế hoạch.

Điểm quan trọng là giữ lại bằng chứng về lỗi của công cụ như một phần của kết quả thử nghiệm. Việc công cụ hỏng không làm dữ liệu đã thu trước đó trở nên vô giá trị; nó chỉ giới hạn phạm vi kết luận mà dữ liệu có thể hỗ trợ.

## 12. Quy trình đóng gói và rà soát bằng chứng

Một quy trình cuối bài thử có thể dùng danh sách kiểm tra sau:

1. Xác nhận RUN_COMPLETED hoặc RUN_ABORTED và lý do kết thúc.
2. Xác nhận load generator đã dừng, achieved rate cuối cùng và trạng thái worker.
3. Xác nhận mọi fault đã được gỡ hoặc đã hết TTL; kiểm tra trạng thái thực tế của tài nguyên.
4. Xác nhận collector đã flush dữ liệu hoặc ghi nhận batch chưa gửi và sequence gap.
5. Xuất metric, log, trace, sự kiện điều khiển, heartbeat và kết quả giao dịch.
6. Kiểm tra mốc thời gian, run ID, event ID, correlation ID và tính liên tục của sequence.
7. Tạo manifest, checksum và thống kê số bản ghi cho từng artifact.
8. Đối chiếu các tiêu chí SLI/SLO, tải thực tế, fault thực tế, dữ liệu và phục hồi.
9. Phân loại PASS, FAIL hoặc INCONCLUSIVE/INVALID cho từng tiêu chí.
10. Lưu gói bằng chứng ở vị trí có quyền truy cập và thời gian lưu phù hợp; ghi lại người hoặc hệ thống tạo gói.

Báo cáo nên nêu rõ bằng chứng nào đến từ SUT, bằng chứng nào đến từ generator hoặc injector, bằng chứng nào đến từ nguồn độc lập và khoảng thời gian nào có telemetry gap. Nếu một công cụ bị lỗi, hãy đính kèm trạng thái cuối cùng, sự kiện watchdog, hành động cleanup và kết quả xác minh môi trường.

## 13. Tiêu chí hoàn tất

Một thiết kế bằng chứng cho kiểm thử độ tin cậy có thể được xem là sẵn sàng khi:

- Có run ID và manifest xác định duy nhất cấu hình, phiên bản, môi trường và kịch bản.
- Có nguồn đo độc lập để xác nhận dịch vụ và tải thực tế.
- Load generator được giám sát bằng heartbeat, achieved rate và tài nguyên máy chạy.
- Fault injector ghi lại cả yêu cầu, xác nhận áp dụng, xác nhận gỡ lỗi và trạng thái cuối.
- Có watchdog, TTL hoặc cơ chế khôi phục khi injector hay bộ điều phối mất kết nối.
- Collector có khả năng buffer/spool, phát hiện sequence gap và báo trạng thái sức khỏe.
- Mốc thời gian có thể đối chiếu giữa nguồn, collector và dòng sự kiện.
- Gói bằng chứng có manifest, checksum, thống kê bản ghi và chính sách bảo vệ dữ liệu.
- Tiêu chí PASS/FAIL/INCONCLUSIVE được định nghĩa trước và có thể truy vết tới bằng chứng.
- Quy trình dừng an toàn, cleanup và đối chiếu dữ liệu đã được diễn tập.

Bằng chứng đáng tin cậy phải tồn tại cả khi một phần công cụ thử nghiệm không còn hoạt động. Khi trạng thái SUT, load generator, fault injector và collector được quan sát riêng; khi sự kiện được lưu bền vững; và khi khoảng trống dữ liệu được thể hiện minh bạch, nhóm có thể đưa ra kết luận đúng phạm vi và tái dựng sự cố mà không phụ thuộc vào trí nhớ của người vận hành.
