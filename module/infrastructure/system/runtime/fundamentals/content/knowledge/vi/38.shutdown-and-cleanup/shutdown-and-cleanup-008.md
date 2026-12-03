# Mã thoát, trạng thái kết thúc và thông tin cho bên giám sát

Khi một process kết thúc, hệ điều hành và thành phần khởi chạy cần biết nó kết thúc theo cách nào và kết quả có được xem là thành công hay không. Một chương trình có thể hoàn tất công việc bình thường, tự dừng theo yêu cầu, gặp lỗi không thể phục hồi, bị kết thúc bởi signal, hết thời gian cho phép hoặc bị hệ thống cưỡng bức dừng. Nếu mọi trường hợp đều chỉ được báo bằng một thông điệp chung như “process exited”, supervisor sẽ khó quyết định có nên restart, retry, cảnh báo hay đánh dấu deployment thất bại.

**Mã thoát (exit code)** là một giá trị process cung cấp khi kết thúc bình thường để biểu thị kết quả theo contract của ứng dụng. **Trạng thái kết thúc (termination status)** là thông tin rộng hơn mà hệ điều hành hoặc supervisor quan sát được, có thể phân biệt process tự exit với process bị signal hoặc bị cưỡng bức kết thúc. **Shutdown reason** giải thích lý do nghiệp vụ/vận hành khiến process dừng, còn log và telemetry cung cấp ngữ cảnh để điều tra.

Các khái niệm này liên quan nhưng không thay thế nhau. Exit code không mô tả toàn bộ trạng thái nội bộ; một process bị kill có thể không kịp trả exit code do ứng dụng chọn. Ngược lại, process có thể exit code 0 nhưng vẫn chưa hoàn thành một công việc nghiệp vụ nếu contract được thiết kế sai.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho executable, service, worker, batch job, container và hệ thống phân tán; cách biểu diễn status cụ thể phụ thuộc OS, runtime, shell và supervisor.

## 1. Mã thoát là một phần của hợp đồng process

Exit code là một kênh giao tiếp đơn giản giữa process kết thúc và thành phần đã khởi chạy nó. Caller có thể dùng giá trị này để phân biệt thành công, lỗi đầu vào, lỗi cấu hình, lỗi phụ thuộc hoặc lỗi nội bộ theo quy ước của ứng dụng.

Một contract tốt cần xác định:

- Giá trị nào có nghĩa là hoàn tất thành công.
- Nhóm lỗi nào có mã riêng và nhóm nào dùng mã tổng quát.
- Mã nào có thể retry và mã nào cần can thiệp.
- Cách biểu diễn shutdown có chủ đích.
- Cách phân biệt process exit với signal/force termination.
- Thông tin chẩn đoán bổ sung được ghi ở đâu.
- Các phiên bản ứng dụng có giữ semantics ổn định không.

Exit code thường được dùng bởi shell script, scheduler, CI job, service manager, process supervisor và container platform. Vì vậy, thay đổi ý nghĩa một mã đã phát hành có thể làm hỏng automation dù chương trình vẫn chạy đúng khi được mở trực tiếp.

## 2. Exit code, termination status và health là ba thứ khác nhau

Cần phân biệt ba lớp thông tin:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Exit code | Process tự kết thúc với kết quả nào theo contract? | 0 = thành công, mã khác 0 = kết quả không thành công |
| Termination status | OS quan sát process kết thúc theo cách nào? | Normal exit, signal, forced termination |
| Health/readiness | Process đang chạy có thể phục vụ đúng không? | Healthy, degraded, not ready |

Một process đang chạy có thể unhealthy nhưng chưa exit. Một process có thể exit 0 sau khi hoàn thành một lần chạy thành công. Một process bị OOM-kill có thể không có cơ hội ghi mã thoát hoặc shutdown reason của chính nó.

Do đó, bên giám sát cần kết hợp exit status với health check, restart event, resource event và telemetry. Không nên suy ra process khỏe chỉ vì nó còn tồn tại hoặc suy ra toàn bộ công việc thành công chỉ từ việc process đã thoát.

## 3. Các kiểu kết thúc thường gặp

Có thể phân loại kết thúc thành:

- **Normal success:** công việc hoàn tất theo contract.
- **Expected stop:** process dừng có chủ đích theo lệnh quản trị hoặc hết việc.
- **Application failure:** ứng dụng phát hiện lỗi và chủ động exit với status thất bại.
- **Unhandled failure/crash:** lỗi không được xử lý khiến runtime hoặc OS kết thúc process.
- **Signal termination:** process bị kết thúc bởi signal hoặc cơ chế control tương đương.
- **Forced termination:** supervisor/OS kết thúc process mà không chờ graceful cleanup.
- **Resource enforcement:** process bị kết thúc vì vượt memory/CPU/time hoặc policy của nền tảng.

Các loại này có thể cần hành động khác nhau. Ví dụ, một lần chạy batch hoàn tất thành công không cần restart; lỗi cấu hình có thể cần alert nhưng retry ngay không có ích; lỗi tạm thời có thể retry với backoff; OOM có thể cần điều tra memory limit hoặc leak.

## 4. Quy ước thành công và thất bại

Một convention phổ biến là:

- Mã 0: thành công.
- Mã khác 0: có lỗi hoặc kết quả không thành công.

Đây là convention rộng rãi cho command-line process và automation, nhưng ý nghĩa cụ thể của từng mã khác 0 do ứng dụng hoặc nền tảng quy định. Không có một bảng mã lỗi phổ quát áp dụng cho mọi phần mềm.

Với service chạy lâu dài, exit code 0 có thể biểu thị shutdown có chủ đích; với batch job, nó thường biểu thị toàn bộ công việc đã hoàn tất. Cần xác định contract theo loại process và consumer của status.

## 5. Phạm vi giá trị và tính di động của exit code

Không phải OS nào cũng biểu diễn exit code giống nhau.

Trên hệ Unix-like, trạng thái chờ process có cấu trúc riêng. Khi process exit bình thường, parent có thể lấy exit status; trong các interface phổ biến, phần status mà parent quan sát được thường giới hạn ở 8 bit. Vì vậy, ứng dụng CLI thường dùng một tập mã nhỏ và không dựa vào giá trị lớn tùy ý.

Trên Windows, process exit code được biểu diễn qua giá trị 32-bit theo API. Ứng dụng có thể định nghĩa semantics riêng, nhưng cần tránh giả định shell, service manager hoặc công cụ bên ngoài sẽ diễn giải giống Unix.

Để tương thích, nên dùng tập mã nhỏ, ổn định, có tài liệu và không phụ thuộc vào cách hiển thị của một shell cụ thể.

## 6. Thiết kế bảng mã thoát ổn định

Một ứng dụng có thể định nghĩa nhóm mã như sau:

~~~text
0  SUCCESS
1  GENERAL_FAILURE
2  INVALID_ARGUMENT
3  INVALID_CONFIGURATION
4  DEPENDENCY_UNAVAILABLE
5  OPERATION_FAILED
6  PARTIAL_RESULT
7  INTERNAL_ERROR
~~~

Đây chỉ là ví dụ minh họa, không phải chuẩn chung. Ứng dụng cần chọn số lượng mã vừa đủ để automation đưa ra quyết định khác nhau.

Nguyên tắc thiết kế:

- Mỗi mã có một ý nghĩa rõ và không chồng lấn.
- Mã công khai không đổi nghĩa tùy phiên bản.
- Dùng mã tổng quát khi khác biệt không giúp caller hành động.
- Giữ chi tiết lỗi trong log/diagnostic record.
- Ghi rõ mã nào retryable, fatal hoặc cần operator.
- Không dùng mã thoát để truyền dữ liệu dài hoặc secret.

## 7. Mã lỗi nội bộ và mã thoát bên ngoài

Bên trong ứng dụng có thể có nhiều error domain, exception, error object hoặc status code. Không nên để mọi mã nội bộ tự động trở thành exit code.

Một lớp mapping nên chuyển lỗi nội bộ thành contract bên ngoài:

~~~text
internal error:
    domain = DATABASE
    code = CONNECTION_TIMEOUT
    retryable = true

external process result:
    exit_code = DEPENDENCY_UNAVAILABLE
    reason = DATABASE_CONNECTION_TIMEOUT
~~~

Cách này giữ ổn định giao diện cho supervisor dù implementation nội bộ thay đổi. Nó cũng tránh lộ chi tiết nội bộ hoặc buộc automation hiểu mọi mã riêng của thư viện.

## 8. Phân loại retryable và non-retryable

Supervisor thường cần biết lỗi có khả năng tự hồi phục không. Tuy nhiên, exit code đơn lẻ chỉ phân loại được nếu contract quy định rõ.

Ví dụ:

- Invalid arguments: non-retryable cho cùng input.
- Invalid configuration: cần sửa cấu hình trước khi retry.
- Dependency unavailable: có thể retry với backoff.
- Resource temporarily exhausted: có thể retry sau khi giảm tải hoặc chờ.
- Data validation failure: thường cần sửa input.
- Internal invariant violation: thường cần dừng và điều tra.
- Expected maintenance stop: có thể không cần restart tùy orchestration.

Retry policy cũng cần giới hạn số lần, thời gian và tốc độ. Một lỗi retryable không có nghĩa nên restart liên tục ngay lập tức.

## 9. Exit code không phải nơi chứa mọi chi tiết

Exit code có không gian giá trị nhỏ và thường chỉ được đọc bởi automation. Cố gắng mã hóa error domain, request ID, file path, line number, retry delay và toàn bộ nguyên nhân vào một số nguyên sẽ tạo contract khó dùng.

Nên phân chia:

- **Exit code:** phân loại kết quả ở mức process.
- **Shutdown reason:** lý do kết thúc theo ngôn ngữ vận hành.
- **Structured diagnostic:** component, phase, error domain, retryable, correlation ID.
- **Logs/traces:** diễn biến và bằng chứng chi tiết.
- **Core dump/crash report:** trạng thái kỹ thuật khi crash, nếu được phép thu thập.

Mỗi kênh phục vụ một đối tượng khác nhau. Supervisor cần quyết định nhanh; operator cần nguyên nhân; kỹ sư cần stack, profile hoặc dump.

## 10. Kết thúc bình thường trên Unix-like systems

Trên Unix-like OS, parent process thường nhận trạng thái thông qua wait-family API. Trạng thái này cho phép phân biệt process exit bình thường với process bị signal kết thúc.

Các macro/interface thường gặp gồm:

- WIFEXITED: process kết thúc bằng normal exit.
- WEXITSTATUS: lấy mã khi WIFEXITED đúng.
- WIFSIGNALED: process kết thúc do signal.
- WTERMSIG: lấy signal gây kết thúc.
- WIFSTOPPED: process đang ở trạng thái stopped trong một số luồng wait.
- WCOREDUMP: thông tin core dump trên nền tảng có hỗ trợ.

Parent phải kiểm tra loại trạng thái trước khi đọc phần exit code. Không nên diễn giải toàn bộ wait status như một số exit code đơn giản.

## 11. Shell hiển thị trạng thái process

Shell thường cung cấp biến hoặc cú pháp để đọc kết quả lệnh gần nhất. Trên nhiều shell Unix, trạng thái normal exit được thể hiện bằng mã process; khi process bị signal, shell thường dùng quy ước hiển thị dạng 128 cộng signal number.

Đây là convention của shell/tooling, không phải cách process tự chọn exit code. Một chương trình chủ động exit với số giống giá trị quy ước đó có thể gây nhầm nếu consumer chỉ nhìn con số cuối cùng.

Khi cần phân biệt chính xác normal exit và signal termination, dùng API/process supervisor giữ được termination status gốc thay vì chỉ dựa vào một giá trị đã được shell quy đổi.

## 12. Signal termination và force termination

Một process bị signal kết thúc có thể không chạy phần cleanup bình thường. Ví dụ, SIGKILL trên Unix-like systems không thể được process bắt hoặc trì hoãn. Các cơ chế cưỡng bức tương tự cũng tồn tại trên nền tảng khác.

Cần phân biệt:

- Ứng dụng tự exit sau khi nhận stop request.
- Ứng dụng nhận signal và hoàn tất graceful shutdown.
- Process bị signal chấm dứt trước khi hoàn tất.
- Supervisor force terminate sau grace period.
- OS kết thúc process vì resource enforcement.

Nếu process không có cơ hội chạy code cuối cùng, exit code do ứng dụng chọn và final log có thể không tồn tại. Parent/supervisor phải dựa vào termination status và event bên ngoài.

## 13. Quy ước signal và mã 128 cộng signal

Trên nhiều shell Unix, nếu process kết thúc do signal N, shell biểu diễn status bằng 128 + N. Ví dụ, một số shell có thể hiển thị 143 cho SIGTERM hoặc 137 cho SIGKILL.

Không nên xem 137 hoặc 143 là mã ứng dụng phổ quát. Đây là cách biểu diễn thường gặp ở shell/container tooling; API wait status vẫn có thể phân biệt process bị signal với process tự exit bằng một số tương tự.

Một contract portable nên lưu riêng termination kind và signal number nếu supervisor có thể truy cập. Không suy đoán signal chỉ từ một integer khi nguồn dữ liệu đã làm mất loại trạng thái.

## 14. Windows process exit code và service status

Windows cung cấp process exit code qua API process, thường là giá trị 32-bit do ứng dụng hoặc runtime đặt khi kết thúc. Các công cụ có thể hiển thị số đó theo decimal, hexadecimal hoặc tên mã hệ thống tùy ngữ cảnh.

Đối với Windows Service, Service Control Manager còn có trạng thái service và thông tin control/status riêng. Trạng thái service như running, stop pending hoặc stopped không đồng nhất với process exit code. Một service có thể báo trạng thái dừng cho SCM, sau đó process mới kết thúc.

Khi xây dựng supervisor đa nền tảng, cần tách abstraction chung (normal exit, signal/forced termination, exit code) khỏi API và status riêng của từng OS.

## 15. Process exit API và runtime

Runtime thường cung cấp một API hoặc cơ chế để yêu cầu process kết thúc với mã status. Giá trị có thể đến từ:

- Kết quả trả về của entry point.
- Lệnh exit do ứng dụng gọi.
- Runtime phát hiện fatal error.
- Unhandled exception hoặc panic.
- Native process termination API.
- OS hoặc supervisor kết thúc process bên ngoài.

Các đường kết thúc có thể có semantics cleanup khác nhau. Một số đường chạy cleanup handler; một số đường bỏ qua destructor/finalizer hoặc không flush output. Không nên giả định mọi API kết thúc process đều tương đương.

Hãy chọn một đường kết thúc chuẩn cho normal/error shutdown và tài liệu hóa các trường hợp runtime/OS có thể chấm dứt process ngoài ý muốn.

## 16. Mã thoát của child process

Khi process cha khởi chạy child process, cha cần thu thập kết quả child theo đúng API và contract.

Một số quyết định:

- Child exit 0 có nghĩa task con hoàn tất thành công hay chỉ khởi chạy thành công?
- Child bị signal thì parent phân loại ra sao?
- Parent có truyền nguyên exit code ra ngoài không?
- Child có nhiều mã lỗi riêng cần được map lại không?
- Child timeout thì parent terminate và báo mã nào?
- Child output có được đọc hết trước khi đóng pipe không?

Không nên mặc định mã thoát của child là mã thoát phù hợp cho parent. Parent có thể cần tổng hợp nhiều child, phân biệt lỗi orchestration với lỗi nghiệp vụ và giữ lại child status trong diagnostics.

## 17. Tổng hợp kết quả từ nhiều worker hoặc child

Một process có thể điều phối nhiều worker, subprocess hoặc task. Khi một thành phần thất bại, ứng dụng cần policy tổng hợp:

- Tất cả thành phần bắt buộc phải thành công.
- Một worker thất bại thì hủy toàn bộ nhóm.
- Worker tùy chọn thất bại thì service chuyển degraded.
- Kết quả một phần được chấp nhận với status riêng.
- Retry worker lỗi trong giới hạn.
- Bỏ qua item lỗi nhưng báo partial result.

~~~mermaid
flowchart TD
    A["Coordinator"]
    A --> W1["Worker 1: success"]
    A --> W2["Worker 2: failure"]
    A --> W3["Worker 3: success"]
    W1 --> R["Aggregate outcome"]
    W2 --> R
    W3 --> R
    R --> X["Map to process exit contract"]
~~~

Quy tắc tổng hợp phải nhất quán. Nếu job yêu cầu tất cả item thành công, một worker thất bại có thể khiến exit nonzero. Nếu partial success được chấp nhận, exit code và diagnostic cần thể hiện rõ số item thành công/thất bại.

## 18. Supervisor sử dụng exit status như thế nào?

Supervisor có thể dùng termination status để:

- Đánh dấu lần chạy thành công/thất bại.
- Quyết định restart hoặc không restart.
- Áp dụng backoff và restart limit.
- Tạo alert hoặc incident.
- Đánh dấu rollout thành công/thất bại.
- Thu thập crash report.
- Ghi nhận process bị OOM hoặc signal.
- Chuyển traffic sang instance khác.
- Đánh dấu batch/job complete hoặc retryable.

Supervisor không nên quyết định chỉ từ exit code nếu có thêm thông tin đáng tin cậy như stop intent, deployment state, health event hoặc OOM event.

Ví dụ, exit 0 sau khi operator yêu cầu stop có thể là kết thúc bình thường; exit 0 ngoài dự kiến của một worker bắt buộc có thể vẫn là lỗi orchestration nếu nó bỏ dở công việc.

## 19. Restart policy và tránh restart loop

Restart policy thường kết hợp:

- Exit code hoặc termination kind.
- Restart count.
- Thời gian process đã chạy.
- Startup/readiness failure.
- Stop intent có chủ đích.
- Deployment/maintenance context.
- Backoff window và restart budget.

Một process exit nonzero liên tục có thể tạo restart loop, làm tăng tải dependency và log. Cần exponential backoff, jitter, giới hạn restart và trạng thái crash-loop để operator can thiệp.

Không nên restart khi lỗi chắc chắn không thể tự phục hồi như invalid configuration. Cũng không nên bỏ qua lỗi chỉ vì exit code 0 nếu health/readiness hoặc job result cho thấy không hoàn thành.

## 20. Container và orchestrator termination reason

Trong môi trường container, bên giám sát có thể quan sát exit code, signal, termination reason, restart count và container state. Nền tảng cũng có thể ghi nhận OOMKilled hoặc lý do tương tự khi process bị kết thúc do memory enforcement.

Các thông tin này bổ sung cho exit code của ứng dụng:

- Exit code: giá trị process trả về hoặc nền tảng ghi nhận.
- Reason: trạng thái kết thúc do orchestrator/runtime phân loại.
- Signal: thông tin signal nếu có.
- Container state: terminated, running hoặc waiting.
- Restart count: số lần container/process đã được khởi chạy lại.
- Events: rollout, eviction, probe failure hoặc resource enforcement.

Tên trường và semantics cụ thể phụ thuộc container runtime/orchestrator. Không nên giả định mọi platform đều cung cấp cùng mức chi tiết.

## 21. Exit status và kết quả nghiệp vụ của job

Process có thể exit thành công về mặt kỹ thuật nhưng job không hoàn thành đúng mục tiêu nghiệp vụ.

Ví dụ:

- Batch bỏ qua một số record lỗi nhưng exit 0.
- Export hoàn tất file nhưng thiếu dữ liệu do filter sai.
- Worker xử lý message nhưng không commit offset.
- Process gửi request thành công nhưng downstream chưa lưu bền vững.
- Một số task bị timeout nhưng coordinator vẫn kết thúc bình thường.

Cần xác định job result riêng: completed, partial, failed, canceled hoặc timed out. Process exit code nên ánh xạ theo contract job, không tự động đồng nghĩa với business success.

## 22. Exit status và HTTP/API response

HTTP status, RPC status, message acknowledgment và process exit code thuộc các tầng khác nhau.

Một request có thể trả HTTP 500 trong khi service vẫn hoạt động bình thường và tiếp tục xử lý request khác. Một process có thể chạy lâu dài với nhiều request thành công/thất bại rồi chỉ exit khi shutdown.

Tương tự, một message handler có thể báo reject/retry cho một message mà không kết thúc worker process. Không nên chuyển mọi request-level error thành process exit nonzero; cần phân biệt lỗi cục bộ với lỗi làm mất khả năng tiếp tục của process.

## 23. Structured shutdown reason

Ngoài exit code, ứng dụng nên ghi một reason có cấu trúc trước khi kết thúc bình thường.

Ví dụ:

~~~json
{
  "event": "process_terminating",
  "reason": "operator_requested",
  "phase": "graceful_shutdown",
  "outcome": "completed",
  "exit_code": 0,
  "in_flight": 0,
  "pending_work": 0
}
~~~

Các field hữu ích có thể gồm:

- Reason và source của stop request.
- Shutdown phase.
- Exit code dự kiến.
- Outcome: completed, partial, failed hoặc forced.
- Component/error domain.
- Retryable classification.
- In-flight và pending work.
- Checkpoint hoặc durable progress reference.
- Correlation ID và process instance identity.

Structured reason giúp log search, alert và dashboard hoạt động ổn định hơn so với parse một câu text tự do.

## 24. Ghi diagnostic record trước khi exit

Một diagnostic record nên trả lời:

- Process nào kết thúc?
- Build/runtime version nào?
- Kết thúc ở startup, processing hay shutdown phase?
- Lý do trực tiếp là gì?
- Error domain/code nào?
- Có exception/crash/signal không?
- Có công việc chưa hoàn tất không?
- Cleanup nào thành công/thất bại?
- Có retry được không?
- Correlation ID hoặc trace ID nào liên quan?

Không phải mọi field đều có thể biết trong crash/force kill. Khi process không thể ghi record cuối, supervisor cần bổ sung dữ liệu từ OS event, crash reporter, cgroup event hoặc process manager.

## 25. Flush log và telemetry có giới hạn

Log hoặc telemetry có thể được buffer bất đồng bộ. Nếu process exit ngay sau khi enqueue final event, record có thể chưa được ghi hoặc gửi.

Một shutdown path có thể:

1. Ngừng tạo event mới không cần thiết.
2. Ghi final status/reason.
3. Flush logger/telemetry trong timeout giới hạn.
4. Đóng exporter và file handle.
5. Exit với status đã xác định.

Không nên chờ network exporter vô hạn. Nếu backend telemetry không phản hồi, process vẫn cần kết thúc trong grace period. Nên có local fallback hoặc supervisor-side evidence cho trường hợp final telemetry không tới nơi.

## 26. stdout, stderr và log của process

Với CLI và batch process, stdout thường dành cho output có thể được pipe/redirect, còn stderr thường dùng cho diagnostic. Tuy nhiên, đây là convention chứ không phải quy tắc bắt buộc cho mọi ứng dụng.

Cần xác định:

- Output machine-readable có nằm trên stdout không?
- Diagnostic có được gửi sang stderr không?
- Khi exit nonzero, có in error summary không?
- Buffer có được flush trước exit không?
- Parent có đang đọc pipe hay pipe bị đóng?
- Log có chứa secret hoặc dữ liệu nhạy cảm không?

Nếu stdout được dùng làm JSON/CSV stream, không nên trộn banner hoặc diagnostic text vào đó. Nếu pipe bị đầy vì parent không đọc, child có thể block khi ghi và không bao giờ thoát.

## 27. Cleanup failure và chọn exit code cuối cùng

Shutdown có thể có lỗi chính và lỗi cleanup phụ. Ví dụ operation đã thất bại vì database, sau đó log flush cũng thất bại; hoặc công việc hoàn tất nhưng đóng resource bị lỗi.

Cần định nghĩa precedence:

- Giữ nguyên primary failure và ghi cleanup failures riêng.
- Nếu operation thành công nhưng cleanup bắt buộc thất bại, trả exit nonzero.
- Nếu shutdown được yêu cầu bình thường nhưng một bước best-effort thất bại, có thể vẫn exit success kèm warning, nếu contract cho phép.
- Nếu process bị force kill, không thể tin exit code cuối do ứng dụng chọn.

Không nên để lỗi cleanup ghi đè nguyên nhân chính mà không lưu lại cả hai. Cũng không nên trả success nếu dữ liệu quan trọng chưa được commit hoặc durability contract chưa được đáp ứng.

## 28. Crash dump và core dump

Crash dump/core dump có thể cung cấp stack, memory và thread state tại thời điểm crash. Đây là nguồn chẩn đoán bổ sung, không phải exit status.

Cần kiểm soát:

- Dump có được bật trên môi trường đó không?
- Kích thước và dung lượng lưu trữ.
- Symbol/build identity tương ứng.
- Dữ liệu nhạy cảm có thể nằm trong memory.
- Quyền truy cập và retention.
- Cách liên kết dump với process instance, timestamp và exit/termination status.

Không nên giả định mọi crash đều tạo dump. Resource limit, policy, OS configuration hoặc force kill có thể khiến dump không tồn tại.

## 29. Bảo mật thông tin status và diagnostic

Exit code thường không chứa secret, nhưng diagnostic có thể chứa thông tin nhạy cảm:

- Path nội bộ, endpoint và topology.
- Query hoặc payload.
- User/tenant identifier.
- Credential trong error message.
- Stack trace và source path.
- Environment/configuration.
- Memory dump chứa dữ liệu process.

Cần phân tầng thông tin: caller bên ngoài nhận error summary phù hợp; operator có quyền xem structured diagnostics; kỹ sư được cấp quyền mới truy cập dump. Redact secret và tránh in toàn bộ environment hoặc command line.

## 30. Observability và metric cho process termination

Ở cấp vận hành, có thể theo dõi:

- Process start/exit count.
- Exit code distribution.
- Normal exit vs signal/forced termination count.
- Restart count và restart reason.
- Crash-loop frequency.
- Time between start and exit.
- Shutdown duration.
- Graceful shutdown success/failure.
- Pending work/in-flight count khi kết thúc.
- OOM/resource enforcement events.
- Final diagnostic record delivery success.

Metric nên có label cardinality giới hạn. Không gắn request ID hoặc giá trị tùy ý làm label. Chi tiết mỗi lần kết thúc phù hợp hơn với event/log có retention và access policy.

## 31. Kiểm thử exit contract

Cần kiểm thử từ góc nhìn của caller/supervisor, không chỉ kiểm tra hàm nội bộ trả đúng số.

Các scenario:

- Process hoàn tất bình thường và exit 0.
- Input sai trả đúng mã contract.
- Config thiếu hoặc không hợp lệ.
- Dependency tạm thời không sẵn sàng.
- Job partial result.
- Stop request bình thường.
- Signal termination.
- Force termination khi hết deadline.
- Child process exit nonzero hoặc bị signal.
- Cleanup thất bại.
- Final log flush timeout.
- Process crash trước khi ghi diagnostic.
- Supervisor restart/backoff theo policy.
- Exit code giữ semantics qua các release.

Kiểm tra cả status mà parent thực sự nhận được, reason/log được phát ra và dữ liệu có được lưu bền vững trước exit hay không.

## 32. Những nhầm lẫn cần tránh

**“Exit code 0 luôn chứng minh toàn bộ hệ thống khỏe.”** Không. Nó chỉ có nghĩa process kết thúc thành công theo contract đã định nghĩa.

**“Mọi nonzero exit đều giống nhau.”** Không. Các mã có thể phân loại lỗi cấu hình, input, dependency, partial result hoặc internal failure.

**“Process bị signal luôn có exit code do ứng dụng chọn.”** Không. Process có thể không chạy được code kết thúc bình thường.

**“Shell status luôn là exit code nguyên bản.”** Không. Shell có thể biểu diễn signal termination bằng convention riêng.

**“Exit code có thể thay thế log và diagnostic.”** Không. Mã thoát có không gian nhỏ và không mang đủ ngữ cảnh.

**“Process exit thành công đồng nghĩa job thành công.”** Không. Business outcome, durability và acknowledgment cần contract riêng.

**“Supervisor chỉ cần restart khi exit nonzero.”** Không. Cần xét stop intent, signal, health, restart budget và deployment context.

**“Final log chắc chắn được gửi trước khi exit.”** Không. Buffer và exporter có thể chưa flush hoặc bị timeout.

**“Cleanup failure luôn phải ghi đè exit code chính.”** Không. Cần giữ primary cause và áp dụng precedence policy.

**“Crash nào cũng có core dump.”** Không. Dump phụ thuộc OS, policy, resource và điều kiện kết thúc.

**“Có thể đưa mọi chi tiết vào mã thoát.”** Không. Dùng status cho phân loại và diagnostic có cấu trúc cho ngữ cảnh.

## 33. Ghi nhớ

Mã thoát là một phần của hợp đồng giữa process và bên khởi chạy. Termination status cho biết process kết thúc bình thường hay bị signal/cưỡng bức; shutdown reason và diagnostic giải thích vì sao; supervisor kết hợp các dữ liệu này để quyết định restart, retry, alert hoặc đánh dấu kết quả.

Hãy nhớ:

1. **Định nghĩa exit contract:** mã thành công, nhóm lỗi, retryability và semantics phải ổn định.
2. **Phân biệt trạng thái:** normal exit, signal, forced termination, crash và resource enforcement.
3. **Không đánh đồng health với exit:** process đang chạy vẫn có thể unhealthy; process exit 0 chỉ phản ánh contract của lần chạy.
4. **Giữ chi tiết ngoài mã thoát:** dùng structured reason, logs, metrics và crash diagnostics.
5. **Tôn trọng khác biệt OS:** Unix wait status/shell convention và Windows process/service status không giống nhau.
6. **Tổng hợp child/worker rõ ràng:** xác định partial success, required component và lỗi orchestration.
7. **Thiết kế cho supervisor:** restart policy, backoff, stop intent và rollout context cần được phối hợp.
8. **Bảo toàn kết quả:** commit/checkpoint, flush output có giới hạn và ghi nhận cleanup failure trước khi exit.
9. **Kiểm thử từ bên ngoài:** xác minh parent thực sự nhận gì, diagnostic nào có mặt và automation phản ứng đúng.

Một process kết thúc đáng tin cậy không chỉ trả về một con số. Nó cung cấp một kết quả ổn định, phân biệt được cách kết thúc và để lại đủ thông tin an toàn cho bên giám sát đưa ra hành động tiếp theo. Contract này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
