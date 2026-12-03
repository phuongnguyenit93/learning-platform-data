# Khác biệt giữa môi trường tương tác, dịch vụ nền và môi trường tự động

## Mục tiêu học tập

Trong chương **Cấu hình môi trường** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt môi trường tương tác, dịch vụ nền và môi trường tự động theo cách chương trình được khởi chạy, nhận đầu vào và kết thúc.
2. Hiểu ảnh hưởng của terminal, phiên người dùng, working directory, environment variable và identity tới hành vi runtime.
3. Nhận biết khác biệt về startup, shutdown, signal, logging, input/output và khả năng quan sát.
4. Thiết kế cấu hình, secret, quyền truy cập và giới hạn tài nguyên phù hợp từng môi trường.
5. Hiểu scheduling, trigger, retry, idempotency và recovery trong automation.
6. Tránh các lỗi khi chuyển một chương trình chạy tương tác thành service hoặc job tự động.
7. Thiết kế phần lõi xử lý có thể tái sử dụng trong nhiều môi trường triển khai.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. “Môi trường” ở đây nói tới cách một chương trình được khởi chạy, cấp quyền, nhận cấu hình, tương tác với hệ thống và được quản lý trong suốt vòng đời. Các khái niệm áp dụng cho chương trình desktop, command-line, service, worker, scheduled job, pipeline và tác vụ vận hành.

## 1. Một chương trình có thể chạy trong nhiều môi trường

Cùng một chức năng xử lý có thể được gọi theo nhiều cách:

- Người dùng chạy chương trình từ terminal và nhập lệnh.
- Ứng dụng desktop gọi một thành phần xử lý khi người dùng bấm nút.
- Hệ điều hành hoặc service manager khởi động một dịch vụ khi máy bật.
- Scheduler chạy một job vào thời điểm đã định.
- Một event broker kích hoạt worker khi có message mới.
- Pipeline CI/CD chạy chương trình như một bước build hoặc deploy.

Mã xử lý cốt lõi có thể giống nhau, nhưng điều kiện thực thi rất khác. Một chương trình chạy tương tác có thể dựa vào terminal, phiên đăng nhập và câu trả lời của người dùng. Một service phải hoạt động khi không có người dùng đăng nhập. Một automation job thường được kích hoạt bởi lịch hoặc sự kiện và phải hoàn tất trong một khoảng thời gian, sau đó trả trạng thái cho hệ thống điều phối.

~~~mermaid
flowchart TD
    C["Chức năng xử lý cốt lõi"] --> I["Môi trường tương tác"]
    C --> S["Dịch vụ nền"]
    C --> A["Môi trường tự động"]
    I --> U["Người dùng / terminal / UI"]
    S --> M["Service manager / request / event"]
    A --> T["Scheduler / trigger / pipeline"]
~~~

Ba môi trường không nhất thiết loại trừ nhau. Một service có thể tiếp nhận request rồi giao công việc cho automation worker; một ứng dụng tương tác có thể gửi job vào scheduler. Điều cần phân biệt là **ai khởi chạy, ai cung cấp đầu vào, ai giám sát và ai quyết định thời điểm kết thúc**.

## 2. Môi trường tương tác (interactive environment)

Môi trường tương tác là môi trường chương trình trao đổi trực tiếp với người dùng trong khi đang chạy.

Ví dụ:

- Chương trình command-line nhận lệnh và tham số từ terminal.
- Ứng dụng desktop hiển thị cửa sổ, menu và hộp thoại.
- Công cụ quản trị cho phép người vận hành nhập lựa chọn.
- Shell hoặc REPL nhận từng dòng lệnh rồi hiển thị kết quả.

Đặc điểm thường gặp:

- Có người dùng hoặc phiên tương tác gắn với tiến trình.
- Có thể có terminal, console, cửa sổ hoặc thiết bị nhập.
- Có thể chờ người dùng nhập dữ liệu hoặc xác nhận.
- Có thể hiển thị tiến trình, cảnh báo và kết quả ngay lập tức.
- Thường có hành vi foreground: người dùng khởi chạy và quan sát trực tiếp.

Không phải mọi chương trình tương tác đều có terminal. Ứng dụng GUI có thể tương tác qua cửa sổ và event loop; chương trình CLI có thể tương tác qua stdin/stdout/stderr.

### Foreground và session

Một tiến trình foreground thường gắn với phiên shell hoặc phiên người dùng đã khởi chạy nó. Khi terminal đóng, người dùng logout hoặc session kết thúc, tiến trình có thể nhận tín hiệu hoặc bị hệ thống kết thúc tùy cách khởi chạy và cấu hình.

Vì vậy, một chương trình không nên giả định rằng terminal hay phiên người dùng sẽ tồn tại mãi. Nếu cần chạy lâu dài độc lập với phiên người dùng, cần một cơ chế quản lý vòng đời phù hợp hơn.

## 3. Dịch vụ nền (background service)

Dịch vụ nền là chương trình chạy lâu dài hoặc được quản lý độc lập với phiên tương tác trực tiếp của người dùng. Nó thường cung cấp chức năng cho các client, ứng dụng hoặc thành phần khác.

Ví dụ:

- Dịch vụ nhận HTTP request.
- Daemon quản lý thiết bị hoặc tài nguyên hệ thống.
- Worker process nhận message từ queue.
- Dịch vụ đồng bộ dữ liệu.
- Thành phần giám sát và thu thập metric.

Đặc điểm thường gặp:

- Được service manager, hệ điều hành, container orchestrator hoặc supervisor khởi động.
- Không cần terminal để hoạt động.
- Có thể chạy liên tục và phục vụ nhiều request/event.
- Có health check, log, metric và cơ chế restart.
- Cần xử lý shutdown có kiểm soát khi nhận yêu cầu dừng.

Service có thể chạy dưới một tài khoản hệ thống hoặc identity riêng, với quyền hạn được cấu hình cho mục đích cụ thể.

### Service không phải một cửa sổ bị ẩn

Ẩn cửa sổ hoặc chạy lệnh với chế độ background không tự biến chương trình thành một service được quản lý đúng cách. Một service cần có hợp đồng về startup, readiness, health, logging, restart, shutdown và resource cleanup.

## 4. Môi trường tự động (automation environment)

Môi trường tự động chạy chương trình do lịch, sự kiện hoặc một hệ thống điều phối kích hoạt, thay vì chờ người dùng tương tác trực tiếp.

Ví dụ:

- Job sao lưu chạy mỗi đêm.
- Pipeline kiểm thử sau khi có commit.
- Tác vụ tổng hợp báo cáo theo lịch.
- Worker xử lý message hoặc webhook.
- Job đồng bộ dữ liệu theo đợt.
- Tác vụ triển khai được pipeline gọi khi có release.

Đặc điểm thường gặp:

- Có trigger xác định: thời gian, event, message, trạng thái hoặc thao tác của hệ thống khác.
- Đầu vào thường được cung cấp qua tham số, file, message, API hoặc environment variable.
- Không thể giả định có người dùng trả lời prompt.
- Cần trả exit status, job status hoặc kết quả có cấu trúc.
- Có thể chạy trong môi trường ephemeral: process/container được tạo cho một lần chạy rồi kết thúc.
- Cần chính sách retry, timeout, idempotency và lưu trạng thái.

Automation không nhất thiết là process ngắn hạn. Một automation worker có thể chạy lâu dài để nhận trigger liên tục; điểm cốt lõi là công việc được khởi phát và điều phối tự động.

## 5. So sánh ba môi trường

| Khía cạnh | Tương tác | Dịch vụ nền | Tự động |
| --- | --- | --- | --- |
| Ai khởi chạy | Người dùng hoặc ứng dụng | Service manager, OS hoặc orchestrator | Scheduler, event source hoặc pipeline |
| Đầu vào chính | Người dùng, CLI, UI | Request, message, event, cấu hình | Trigger, tham số, message, artifact |
| Terminal/UI | Thường có thể có | Thường không cần | Thường không có |
| Thời gian sống | Theo phiên hoặc tác vụ người dùng | Thường dài hạn | Theo job hoặc vòng đời worker |
| Cách báo kết quả | Màn hình, UI, stdout | Response, event, log, metric | Exit status, job result, artifact |
| Khi thiếu đầu vào | Có thể hỏi người dùng | Trả lỗi hoặc dùng cấu hình mặc định rõ ràng | Đánh dấu job lỗi hoặc dùng policy xác định |
| Restart | Người dùng thường chạy lại | Supervisor/service manager có thể restart | Scheduler/orchestrator có thể retry |
| Shutdown | Người dùng thoát hoặc đóng UI | Nhận stop signal và drain request | Hủy job, hết deadline hoặc hoàn tất |
| Danh tính | User session | Service identity | Job/service account hoặc workload identity |
| Rủi ro nổi bật | Mất session, prompt bị treo | Không shutdown đúng, restart loop | Retry trùng, chạy đồng thời, thiếu idempotency |

Đây là mô hình phổ biến, không phải luật tuyệt đối. Ví dụ, ứng dụng tương tác có thể chạy một helper service; automation có thể chạy trong cùng process với một service.

## 6. Terminal, stdin, stdout và stderr

Trong môi trường CLI tương tác, chương trình thường dùng ba luồng chuẩn:

- **stdin:** dữ liệu đầu vào.
- **stdout:** kết quả thông thường.
- **stderr:** thông báo lỗi hoặc chẩn đoán.

Các luồng này có thể nối với terminal, file, pipe hoặc một chương trình khác. Trong service và automation, chúng có thể không gắn với terminal; output có thể được service manager, container runtime hoặc pipeline thu thập.

### Không giả định stdin luôn có người trả lời

Một chương trình chạy tự động mà gọi prompt để hỏi “Tiếp tục không?” có thể treo vô thời hạn vì stdin không được nối với terminal hoặc không có dữ liệu.

Hãy:

- Cung cấp chế độ non-interactive rõ ràng.
- Nhận lựa chọn qua argument hoặc cấu hình.
- Nếu thiếu lựa chọn bắt buộc, trả lỗi có cấu trúc và mã thoát khác 0.
- Chỉ hỏi người dùng khi chương trình xác định đang ở chế độ tương tác.

### Phân biệt output dành cho người và máy

Nếu pipeline cần parse kết quả, stdout nên có định dạng ổn định như JSON hoặc một schema đã công bố. Log chẩn đoán có thể ghi ra stderr hoặc logging system để không làm hỏng dữ liệu máy đọc.

Không trộn progress bar, màu terminal và prompt vào output cấu trúc nếu caller cần parse chính xác.

## 7. Working directory và đường dẫn tương đối

Chương trình có thể mở file bằng đường dẫn tương đối. Đường dẫn đó thường được diễn giải theo **current working directory (CWD)** của process, không nhất thiết theo thư mục chứa executable hoặc source.

Trong môi trường tương tác, CWD thường là thư mục shell hiện tại khi người dùng chạy lệnh. Trong service, CWD có thể do service manager hoặc cấu hình triển khai đặt. Trong automation, CWD có thể là workspace tạm, thư mục checkout hoặc thư mục do runner tạo.

### Lỗi thường gặp

Chương trình chạy được trên máy phát triển nhưng service không tìm thấy file cấu hình vì service có CWD khác.

Giải pháp:

- Dùng đường dẫn cấu hình tường minh.
- Xác định rõ base directory.
- Không dựa vào CWD ngầm nếu file là thành phần bắt buộc.
- Log đường dẫn đã resolve khi khởi động.
- Với file output, xác định nơi lưu và quyền ghi rõ ràng.

Không nên đổi CWD toàn process một cách tùy tiện trong ứng dụng đa thread; việc đó có thể ảnh hưởng các thành phần khác cùng mở đường dẫn tương đối.

## 8. Environment variable và cấu hình runtime

Environment variable là một nguồn cấu hình thường dùng khi khởi chạy process. Nó có thể chứa:

- Chế độ chạy.
- Địa chỉ dịch vụ.
- Tên môi trường triển khai.
- Đường dẫn file.
- Giới hạn concurrency.
- Cờ bật/tắt tính năng.
- Tham chiếu tới secret hoặc credential provider.

Ví dụ minh họa:

~~~text
APP_MODE=non-interactive
APP_LOG_LEVEL=info
APP_CONFIG_PATH=/etc/example/app.conf
APP_MAX_WORKERS=8
~~~

Environment variable thường được kế thừa từ process cha tại thời điểm tạo process. Thay đổi biến trong shell sau khi process đã chạy không tự cập nhật environment của process con đang tồn tại.

### Không phải mọi cấu hình đều nên là environment variable

Environment variable phù hợp với cấu hình triển khai và giá trị đơn giản. Cấu hình phức tạp có thể nên nằm trong file có schema, database hoặc configuration service. Secret nên lấy từ secret manager hoặc workload identity khi phù hợp, tránh ghi thẳng vào log hoặc command line.

Ứng dụng cần:

- Xác thực kiểu dữ liệu và miền giá trị.
- Phân biệt biến không có với biến có giá trị rỗng.
- Định nghĩa thứ tự ưu tiên giữa defaults, file, environment và command-line.
- Không âm thầm chấp nhận giá trị sai.
- Ghi log cấu hình không nhạy cảm sau khi resolve.

## 9. Thứ tự ưu tiên cấu hình

Một ứng dụng có thể nhận cấu hình từ nhiều nguồn:

1. Giá trị mặc định.
2. File cấu hình.
3. Environment variable.
4. Command-line argument.
5. Tham số truyền trực tiếp qua API hoặc control plane.

Thứ tự thực tế cần được công bố. Một quy ước thường gặp là giá trị cụ thể hơn hoặc được truyền trực tiếp khi chạy sẽ ghi đè giá trị mặc định, nhưng không có thứ tự phổ quát.

~~~mermaid
flowchart TD
    A["Defaults"] --> F["Resolve configuration"]
    B["Config file"] --> F
    C["Environment"] --> F
    D["Command line"] --> F
    E["Explicit API / control plane"] --> F
    F --> V["Validate and normalize"]
    V --> R["Runtime configuration"]
~~~

### Tránh cấu hình mâu thuẫn

Nếu cùng một setting xuất hiện ở nhiều nguồn, chương trình cần:

- Quy định nguồn nào thắng.
- Hiển thị giá trị cuối cùng theo cách không lộ secret.
- Báo lỗi khi hai giá trị không thể kết hợp.
- Có cơ chế reload nếu hỗ trợ thay đổi lúc chạy.
- Xác định setting nào chỉ được đọc khi startup và setting nào có thể cập nhật động.

Không nên để thứ tự ưu tiên phụ thuộc vào thứ tự tình cờ của các lời gọi khởi tạo.

## 10. Identity và quyền truy cập

Một chương trình thực thi dưới một identity. Identity quyết định tài nguyên nào nó có thể truy cập:

- File và thư mục.
- Socket, port và network destination.
- Device và system API.
- Database, queue và object storage.
- Secret và credential.
- Process khác hoặc IPC endpoint.

Trong môi trường tương tác, identity thường là người dùng đã đăng nhập. Service thường chạy dưới service account hoặc tài khoản chuyên dụng. Automation có thể dùng job identity, CI runner identity hoặc workload identity ngắn hạn.

### Least privilege

Chỉ cấp quyền tối thiểu cần thiết cho chức năng:

- Service đọc cấu hình nhưng không cần quyền sửa toàn bộ hệ thống.
- Job tạo artifact trong workspace riêng nhưng không cần quyền truy cập home directory của người dùng.
- Worker chỉ được đọc queue cần xử lý và ghi vào destination được chỉ định.

Không dựa vào việc chương trình chạy được dưới tài khoản quản trị để kết luận quyền triển khai là đúng. Chạy với quyền quá rộng làm tăng tác động khi có lỗi hoặc bị khai thác.

## 11. Session và trạng thái đăng nhập

Môi trường tương tác thường gắn với session của người dùng:

- Có thể có credential được nạp khi đăng nhập.
- Có thể có desktop session, display server hoặc terminal.
- Có thể truy cập keychain hoặc credential cache theo user session.
- Có thể nhận cấu hình từ profile của shell.

Service chạy ngoài session tương tác có thể không có các thành phần đó. Một service không nên giả định rằng người dùng đã login hoặc keychain UI đã mở.

Automation cũng có thể chạy với identity riêng, không phải identity của người đã tạo lịch. Nếu job cần truy cập tài nguyên người dùng, cần một cơ chế delegation hoặc credential phù hợp, có vòng đời và quyền rõ ràng.

### Credential có thời hạn

Token hoặc credential có thể hết hạn trong lúc service chạy lâu dài hoặc job kéo dài. Cần biết:

- Credential được cấp lúc startup hay lấy theo từng request?
- Có thể refresh không?
- Khi refresh thất bại, service có fail closed không?
- Job có được phép tiếp tục sau khi credential hết hạn không?
- Secret có được đưa vào log, dump hoặc environment không?

## 12. Startup và readiness

Khởi chạy process chưa có nghĩa chương trình đã sẵn sàng phục vụ công việc.

Một service có thể cần:

1. Đọc và validate cấu hình.
2. Lấy secret hoặc identity.
3. Mở listener.
4. Kết nối database hoặc dependency.
5. Khởi động worker.
6. Khôi phục state cần thiết.
7. Đăng ký nhận event.
8. Báo readiness.

~~~mermaid
flowchart TD
    A["Process started"] --> B["Load configuration"]
    B --> C["Validate dependencies and permissions"]
    C --> D["Initialize resources"]
    D --> E["Start listeners / workers"]
    E --> F["Readiness check passes"]
    F --> G["Accept work"]
~~~

Service manager hoặc orchestrator cần phân biệt:

- **Started:** process đã được tạo.
- **Ready:** process có thể nhận công việc.
- **Healthy:** process đang hoạt động trong trạng thái chấp nhận được.

Một service có thể started nhưng chưa ready vì đang warm up hoặc chờ dependency. Nếu báo ready quá sớm, request có thể đến trước khi tài nguyên cần thiết được khởi tạo.

### Automation startup

Với job tự động, startup thường cần xác thực input, trigger, quyền và dependency trước khi thực hiện side effect. Nếu input không hợp lệ, job nên fail sớm với lý do rõ ràng thay vì chạy nửa chừng.

## 13. Shutdown và xử lý tín hiệu dừng

Chương trình tương tác thường kết thúc khi người dùng thoát hoặc đóng cửa sổ. Service cần xử lý yêu cầu stop từ service manager hoặc orchestrator. Automation job cần phản ứng với cancellation, deadline hoặc runner shutdown.

Một shutdown có kiểm soát thường:

1. Ngừng nhận công việc mới.
2. Đánh dấu trạng thái stopping.
3. Drain hoặc từ chối request/message đang chờ theo policy.
4. Cho công việc đang chạy một khoảng thời gian hoàn tất.
5. Cancel công việc còn lại khi hết grace period.
6. Flush dữ liệu và log cần thiết.
7. Đóng connection, handle và tài nguyên.
8. Trả exit status hoặc trạng thái kết thúc.

### Graceful shutdown và forced termination

Graceful shutdown cho phép chương trình dừng có trật tự. Forced termination kết thúc process mà không chờ cleanup hoàn tất. Hệ thống cần timeout cho graceful shutdown vì một handler có thể bị treo.

Không nên giả định mọi signal hoặc stop request đều cho phép chạy cleanup phức tạp ngay tại handler. Thường cần ghi nhận yêu cầu dừng rồi để main loop hoặc control thread thực hiện shutdown an toàn.

## 14. Logging và observability

Ba môi trường cần cách quan sát khác nhau:

| Môi trường | Kênh quan sát thường gặp |
| --- | --- |
| Tương tác | UI, terminal, progress, stdout/stderr |
| Service | Centralized logs, metrics, traces, health/readiness endpoint |
| Automation | Job log, exit status, step summary, artifact, run history |

Một service chạy lâu dài không thể trông chờ người vận hành nhìn terminal. Automation job có thể chạy khi không có ai quan sát trực tiếp; nếu lỗi không được lưu lại, khó điều tra sau đó.

### Log nên chứa gì?

- Timestamp và mức độ nghiêm trọng.
- Process/service/job identity.
- Request ID, correlation ID hoặc run ID.
- Môi trường và phiên bản triển khai.
- Giai đoạn startup, xử lý hoặc shutdown.
- Mã lỗi và dependency liên quan.
- Thời lượng, attempt count và trạng thái cuối.

Không ghi password, token, private key hoặc payload nhạy cảm vào log. Log nên đủ để điều tra nhưng không trở thành nơi lưu secret.

### Exit status và trạng thái nghiệp vụ

Exit code khác 0 thường báo process/job thất bại theo quy ước runner, nhưng không phải lúc nào cũng mô tả đầy đủ kết quả nghiệp vụ. Một job có thể hoàn tất kỹ thuật nhưng một số item bị từ chối; cần output có cấu trúc để phân biệt success, partial success, skipped và failure.

## 15. Restart và recovery

Service manager có thể restart service khi process exit hoặc health check thất bại. Automation scheduler có thể retry job khi nhận trạng thái failure. Người dùng có thể chạy lại một chương trình tương tác.

Các cơ chế restart khác nhau:

- **Manual restart:** người dùng hoặc operator chủ động chạy lại.
- **Automatic restart:** supervisor/service manager khởi động lại process.
- **Job retry:** orchestrator tạo attempt mới cho cùng một job.
- **Message redelivery:** broker giao lại message chưa được acknowledge.
- **Workflow resume:** hệ thống tiếp tục từ checkpoint đã lưu.

Restart chỉ khởi chạy lại process; nó không tự khôi phục trạng thái nghiệp vụ. Nếu process đã tạo side effect trước khi crash, lần chạy mới cần biết thao tác nào đã hoàn tất.

### Crash loop

Nếu service luôn lỗi ngay sau startup, restart policy quá mạnh có thể tạo crash loop và liên tục tiêu thụ tài nguyên. Cần backoff, giới hạn restart, health reporting và giữ lại nguyên nhân lỗi.

## 16. Scheduling và trigger trong automation

Automation có thể được kích hoạt bởi:

- Thời gian theo lịch.
- Một sự kiện trong hệ thống.
- Message xuất hiện trong queue.
- Webhook hoặc callback.
- Một trạng thái đạt điều kiện.
- Một bước trước trong pipeline hoàn tất.
- Người vận hành khởi chạy thủ công một run có tham số.

Scheduler thường chịu trách nhiệm xác định thời điểm, tạo execution instance và theo dõi kết quả. Chương trình nên nhận thông tin trigger qua một hợp đồng rõ ràng thay vì suy đoán từ môi trường máy.

### Scheduled time và actual start time

Job được lên lịch lúc 02:00 không bảo đảm process bắt đầu đúng 02:00. Scheduler có thể trễ do tải, giới hạn concurrency, dependency hoặc runner không sẵn sàng.

Nên ghi:

- Scheduled time.
- Actual start time.
- Deadline hoặc execution window.
- Trigger/run ID.
- Completion time.

Nếu công việc cần calendar semantics, cần xử lý timezone, daylight saving time và trường hợp lịch bị lặp hoặc không tồn tại.

## 17. Retry, idempotency và job chạy trùng

Automation có thể được retry sau timeout hoặc crash. Scheduler có thể không biết job đã thực hiện side effect tới đâu.

Ví dụ:

1. Job gửi một báo cáo tới hệ thống bên ngoài.
2. Hệ thống bên ngoài nhận báo cáo.
3. Runner mất kết nối trước khi nhận xác nhận.
4. Job được retry.
5. Báo cáo có thể được gửi hai lần.

Để xử lý:

- Gắn run ID hoặc operation ID ổn định cho cùng một ý định.
- Dùng idempotency key nếu dependency hỗ trợ.
- Ghi checkpoint sau mỗi bước quan trọng.
- Kiểm tra trạng thái trước khi lặp side effect.
- Thiết kế bước xử lý có thể chạy lại an toàn.
- Giới hạn retry và dùng backoff.

### At-least-once và exactly-once effect

Một hệ thống điều phối có thể bảo đảm giao việc ít nhất một lần, nghĩa là duplicate execution vẫn có thể xảy ra. “Exactly once” ở tầng delivery không tự bảo đảm side effect trong database, email, filesystem và dịch vụ ngoài chỉ xảy ra một lần.

Exactly-once effect thường cần idempotency, deduplication hoặc transaction phối hợp với nơi tạo side effect.

## 18. Concurrency và giới hạn số lần chạy

Một lịch có thể tạo job mới trong khi job trước vẫn chạy. Một service có thể nhận nhiều request cùng lúc. Một chương trình tương tác có thể khởi chạy nhiều thao tác nền.

Phải xác định:

- Có cho phép nhiều instance chạy đồng thời không?
- Có cần single-instance lock hoặc distributed lease không?
- Concurrency limit nằm ở process, host, tenant hay toàn hệ thống?
- Nếu vượt giới hạn thì queue, reject hay skip?
- Tài nguyên được chia sẻ hay mỗi job có context riêng?

### Single instance không tự giải quyết mọi race

Một lock file có thể ngăn hai process trên cùng host trong một số điều kiện, nhưng không nhất thiết bảo vệ nhiều host hoặc filesystem phân tán. Distributed job cần lease hoặc cơ chế điều phối phù hợp, có xử lý expiry và owner mất kết nối.

Không dùng một biến boolean trong memory để bảo vệ công việc chạy trên nhiều process.

## 19. Resource limits và runtime budget

Mỗi môi trường có giới hạn tài nguyên riêng:

| Giới hạn | Tương tác | Service | Automation |
| --- | --- | --- | --- |
| Thời gian | Người dùng chờ hoặc tự dừng | Request timeout, service lifetime | Job deadline hoặc execution window |
| Memory | Theo session và workload | Theo process/container limit | Theo runner/job limit |
| CPU | Có thể chia sẻ desktop | Cần bảo đảm latency và throughput | Có thể bị quota hoặc giới hạn phút |
| Concurrency | Số thao tác người dùng | Request/worker concurrency | Số job/run song song |
| File/output | Thư mục người dùng | Log/data directory | Workspace và artifact quota |
| Network | Theo session/quyền người dùng | Listener và outbound dependency | Runner egress policy |

Service thường cần giới hạn request body, connection, queue depth và worker count. Automation cần giới hạn thời gian chạy, retry count, artifact size và concurrency. Chương trình tương tác cần tránh làm UI hoặc terminal không phản hồi.

Khi chạm limit, chương trình nên trả lỗi có thể quan sát, giảm tải hoặc từ chối công việc theo policy; không tiếp tục cấp phát vô hạn.

## 20. Secrets và credential

Credential có thể được cung cấp theo nhiều cách:

- Người dùng nhập trực tiếp trong phiên tương tác.
- Credential store của user session.
- Secret manager.
- Service account hoặc workload identity.
- Token ngắn hạn do orchestrator cấp.
- File secret được mount với quyền truy cập hạn chế.

Không nên hard-code secret trong binary hoặc file cấu hình được commit. Tránh truyền secret qua command-line nếu process list hoặc audit log có thể lộ nó.

### Khác biệt theo môi trường

- Interactive có thể yêu cầu đăng nhập hoặc xác nhận, nhưng không nên để automation phụ thuộc prompt đó.
- Service thường cần credential có thể lấy mà không có user session và có quy trình rotate.
- Automation nên ưu tiên credential ngắn hạn, giới hạn theo job và chỉ cấp trong thời gian cần.

Secret rotation có thể xảy ra trong lúc service chạy. Cần biết ứng dụng đọc secret một lần lúc startup hay có thể refresh/reload an toàn.

## 21. Network và dependency availability

Môi trường tương tác có thể phụ thuộc mạng hiện tại của người dùng hoặc VPN session. Service thường chạy trong network segment và policy riêng. Automation runner có thể bị giới hạn outbound network hoặc chỉ truy cập một số endpoint.

Không giả định rằng:

- DNS và proxy giống nhau ở mọi môi trường.
- User VPN tồn tại trong service session.
- Runner có quyền truy cập mạng nội bộ.
- Certificate store và trust configuration giống máy phát triển.
- Endpoint luôn reachable khi process khởi động.

Ứng dụng nên kiểm tra dependency theo thời điểm cần thiết, có timeout và error classification. Với service, readiness có thể phụ thuộc một số dependency bắt buộc; không nên đánh dấu unhealthy chỉ vì một dependency tùy chọn tạm thời lỗi nếu service vẫn phục vụ được chức năng chính.

## 22. File system, workspace và dữ liệu bền vững

Automation thường chạy trong workspace tạm. Service có thư mục dữ liệu hoặc volume được quản lý. Chương trình tương tác thường đọc/ghi trong thư mục người dùng.

Phải phân biệt:

- **Temporary workspace:** có thể bị xóa sau run.
- **Persistent data directory:** cần tồn tại qua restart.
- **Configuration directory:** chứa cấu hình, thường không phải nơi ghi dữ liệu runtime.
- **Log directory:** được quản lý theo retention/rotation.
- **Artifact storage:** nơi giữ output của job.
- **Cache directory:** dữ liệu có thể tái tạo và có policy eviction.

Không ghi dữ liệu quan trọng vào thư mục tạm rồi giả định nó sẽ còn sau khi job kết thúc. Với service, không ghi state quan trọng vào filesystem ephemeral nếu orchestrator có thể thay container.

## 23. Container và orchestrator

Container không tự xác định chương trình là service hay automation. Container chỉ đóng gói một môi trường process và dependency; cách chạy phụ thuộc command, policy và orchestrator.

Một container có thể chạy:

- CLI tương tác gắn terminal.
- Service nhận request và chạy liên tục.
- Job chạy một lần rồi exit.
- Worker nhận message trong thời gian dài.

Orchestrator có thể quản lý:

- Restart policy.
- Resource requests/limits.
- Secret/config injection.
- Health/readiness/liveness checks.
- Volume và network.
- Job completion, retry và deadline.

Ứng dụng cần tuân thủ hợp đồng của môi trường container, ví dụ ghi log ra stdout/stderr nếu runtime thu thập theo cách đó, nhận tín hiệu dừng và không giả định filesystem local là persistent.

## 24. Chuyển một chương trình tương tác thành service hoặc automation

Một chương trình ban đầu có thể được thiết kế cho người dùng:

~~~text
start
ask user for configuration
process data
show result
wait for confirmation
exit
~~~

Để chạy tự động, cần thay đổi hợp đồng:

- Cấu hình được cung cấp qua file/argument/environment/API.
- Không chờ prompt khi không có terminal.
- Kết quả có exit status và output cấu trúc.
- Lỗi có mã và thông tin đủ để scheduler xử lý.
- Thao tác có side effect được thiết kế idempotent nếu có retry.
- Có timeout, cancellation và cleanup.
- Log được lưu ở nơi runner/service manager thu thập.

Để chuyển thành service, cần thêm:

- Vòng đời dài hạn và state machine startup/readiness/shutdown.
- Request/event handling.
- Giới hạn concurrency và backpressure.
- Health/metrics/tracing.
- Restart và recovery.
- Cấu hình/credential độc lập với user session.

Không chỉ chạy chương trình CLI trong background rồi kỳ vọng nó tự có các đặc tính của service.

## 25. Tách core logic khỏi adapter môi trường

Một thiết kế dễ triển khai nhiều nơi là tách:

- **Core logic:** xử lý nghiệp vụ, không phụ thuộc terminal hay scheduler.
- **Interactive adapter:** lấy input từ người dùng, hiển thị kết quả.
- **Service adapter:** nhận request, quản lý lifecycle và trả response.
- **Automation adapter:** nhận trigger, validate job input, ghi kết quả và exit status.

~~~mermaid
flowchart TD
    I["Interactive adapter"] --> C["Core logic"]
    S["Service adapter"] --> C
    A["Automation adapter"] --> C
    C --> R["Kết quả / trạng thái"]
    R --> I
    R --> S
    R --> A
~~~

Core logic nên nhận dependency và cấu hình tường minh. Adapter chịu trách nhiệm chuyển đổi giữa giao thức môi trường và API của core.

Ví dụ, core có thể nhận một cấu trúc request và trả một kết quả. Interactive adapter hỏi người dùng để tạo request; service adapter tạo request từ HTTP/message; automation adapter tạo request từ job payload. Nhờ đó cùng logic có thể được kiểm thử và chạy ở nhiều môi trường.

## 26. Những lỗi thường gặp khi chạy sai môi trường

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Service treo khi khởi động | Đang chờ prompt hoặc stdin | Chạy non-interactive và validate cấu hình |
| Không tìm thấy file cấu hình | CWD khác máy phát triển | Dùng config path tường minh và log resolved path |
| Service không truy cập được credential | Phụ thuộc user session/keychain | Dùng service identity hoặc secret provider phù hợp |
| Job chạy hai lần tạo dữ liệu trùng | Retry hoặc overlap không idempotent | Operation ID, deduplication và concurrency policy |
| Process thoát nhưng job vẫn báo thành công | Exit status hoặc result không được ghi đúng | Chuẩn hóa exit code và job result |
| Service restart liên tục | Startup dependency lỗi hoặc crash loop | Backoff, readiness, health và log nguyên nhân |
| Output pipeline không parse được | Trộn log/progress vào stdout | Tách structured output và diagnostic log |
| Job không lưu được kết quả | Workspace tạm hoặc quyền ghi sai | Dùng artifact/persistent storage và validate permission |
| Service dừng nhưng còn request dang dở | Thiếu graceful shutdown/drain | Stop accepting, drain, deadline và cleanup |
| Job timeout nhưng side effect vẫn xảy ra | Cancellation không dừng dependency từ xa | Idempotency và tra cứu trạng thái |
| Chạy được trên máy dev nhưng lỗi trong container | Thiếu env, network, filesystem hoặc resource limit | Kiểm tra runtime contract và dependency |

## 27. Quy trình kiểm tra trước khi triển khai

Trước khi đưa chương trình vào môi trường mới, hãy kiểm tra:

1. Ai khởi chạy và ai giám sát process?
2. Chương trình có cần terminal hoặc user session không?
3. Input đến từ đâu và có thể thiếu không?
4. Working directory và file path được xác định thế nào?
5. Cấu hình được resolve theo thứ tự nào?
6. Identity nào chạy process và có quyền tối thiểu nào?
7. Secret được cấp, refresh và rotate ra sao?
8. Startup hoàn tất khi nào; readiness được báo bằng cách nào?
9. Shutdown, cancellation và grace period được xử lý thế nào?
10. Log, metric, trace, exit status và job result được thu thập ở đâu?
11. Restart/retry có thể chạy trùng side effect không?
12. Có giới hạn CPU, memory, file, network, concurrency và thời gian nào?
13. File output là temporary hay persistent?
14. Dependency network nào cần sẵn sàng?
15. Có thể chạy cùng core logic trong interactive, service và automation adapter không?

## 28. Ví dụ thực tế

### Ví dụ A — Công cụ nhập dữ liệu

Ở chế độ tương tác, công cụ hỏi người dùng chọn file và xác nhận trước khi import. Ở chế độ automation, file path và lựa chọn được truyền qua tham số hoặc job payload; nếu thiếu, job trả lỗi thay vì chờ prompt.

Core import có thể dùng chung. Adapter quyết định cách lấy input và báo kết quả.

### Ví dụ B — Bộ xử lý báo cáo

Người dùng có thể chạy báo cáo ngay từ desktop. Cùng chức năng đó cũng có thể được scheduler chạy mỗi đêm và lưu artifact. Scheduled job cần ghi run ID, scheduled time, actual start time và trạng thái hoàn tất.

### Ví dụ C — Dịch vụ nhận message

Một worker chạy lâu dài, nhận message từ queue và xử lý. Nó cần service identity, readiness, bounded concurrency, graceful shutdown và acknowledgement sau khi xử lý theo hợp đồng. Message có thể được giao lại, nên handler cần idempotency hoặc deduplication.

### Ví dụ D — Pipeline triển khai

Pipeline gọi một công cụ triển khai với cấu hình môi trường, credential ngắn hạn và deadline. Công cụ không thể hỏi người dùng xác nhận giữa chừng; nó phải validate trước, thực hiện các bước có checkpoint và trả trạng thái có cấu trúc.

### Ví dụ E — Ứng dụng desktop dùng helper service

Ứng dụng tương tác gửi yêu cầu tới service nền. UI có thể đóng trong khi service vẫn chạy hoặc tiếp tục xử lý theo policy. Cần quy định ai sở hữu công việc, cách hủy, cách theo dõi trạng thái và cách xử lý khi client mất kết nối.

## 29. Nguyên tắc thực hành

1. **Xác định môi trường ngay từ đầu:** interactive, service hay automation có hợp đồng đầu vào và vòng đời khác nhau.
2. **Không phụ thuộc prompt ngầm:** service/job phải chạy được khi không có terminal.
3. **Xác định CWD và path:** không dựa vào thư mục khởi chạy tình cờ.
4. **Resolve và validate config:** công bố thứ tự ưu tiên, kiểu dữ liệu và giá trị mặc định.
5. **Dùng identity riêng:** cấp quyền tối thiểu cho service/job.
6. **Quản lý secret đúng cách:** tránh hard-code, log hoặc truyền qua kênh dễ lộ.
7. **Phân biệt started, ready và healthy:** chỉ nhận việc khi đã sẵn sàng.
8. **Có graceful shutdown:** ngừng nhận việc, drain/cancel và cleanup theo deadline.
9. **Chuẩn hóa observability:** log, metric, trace, exit status và job result.
10. **Thiết kế retry an toàn:** dùng idempotency, checkpoint và giới hạn retry.
11. **Quản lý concurrency:** xác định overlap, single-instance và resource budget.
12. **Phân biệt dữ liệu tạm và bền vững:** lưu artifact/state ở nơi có vòng đời phù hợp.
13. **Kiểm tra network và permission:** không giả định môi trường triển khai giống máy phát triển.
14. **Tách core khỏi adapter:** tái sử dụng logic mà không mang theo giả định terminal hoặc scheduler.
15. **Kiểm thử đúng môi trường đích:** chạy dưới identity, filesystem, network và resource limits thực tế.

## 30. Bài tập tự kiểm tra

**Câu 1.** Điểm khác biệt chính giữa môi trường tương tác và automation là gì?

**Gợi ý trả lời:** Tương tác trao đổi trực tiếp với người dùng; automation nhận trigger và input từ scheduler/event/pipeline, không thể giả định có người trả lời prompt.

**Câu 2.** Vì sao service không nên phụ thuộc vào terminal?

**Gợi ý trả lời:** Service thường chạy ngoài user session và không có stdin/TTY; prompt có thể khiến service treo.

**Câu 3.** Current working directory ảnh hưởng điều gì?

**Gợi ý trả lời:** Nó thường là base để resolve đường dẫn tương đối, nên service/job có thể tìm nhầm hoặc không tìm thấy file nếu CWD khác.

**Câu 4.** Started khác ready như thế nào?

**Gợi ý trả lời:** Started nghĩa process đã được tạo; ready nghĩa các dependency và thành phần cần thiết đã sẵn sàng nhận công việc.

**Câu 5.** Vì sao automation cần idempotency?

**Gợi ý trả lời:** Scheduler có thể retry hoặc chạy trùng sau timeout/crash; idempotency giúp side effect không bị lặp ngoài ý muốn.

**Câu 6.** Vì sao service nên chạy dưới identity riêng với quyền tối thiểu?

**Gợi ý trả lời:** Giảm phạm vi tài nguyên có thể bị truy cập và hạn chế tác động khi có lỗi hoặc bị khai thác.

**Câu 7.** Vì sao exit status và structured result có thể cần cả hai?

**Gợi ý trả lời:** Exit status cho runner biết process thành công hay thất bại; structured result mô tả chi tiết success, partial success, skipped hoặc lỗi nghiệp vụ.

**Câu 8.** Vì sao retry một job có thể tạo side effect trùng?

**Gợi ý trả lời:** Job có thể đã thực hiện side effect nhưng mất xác nhận trước khi runner ghi nhận thành công; retry cần operation ID, deduplication hoặc kiểm tra trạng thái.

**Câu 9.** Vì sao nên tách core logic khỏi interactive/service/automation adapter?

**Gợi ý trả lời:** Core không phụ thuộc terminal, scheduler hay service lifecycle; mỗi adapter chuyển input/output và quản lý vòng đời phù hợp môi trường.

## 31. Ghi nhớ

Môi trường tương tác, dịch vụ nền và môi trường tự động khác nhau ở **cách khởi chạy, nguồn input, identity, terminal/session, vòng đời, cách báo kết quả và cơ chế recovery**. Chương trình tương tác có thể hỏi người dùng; service phải hoạt động không cần phiên đăng nhập; automation phải nhận trigger và input xác định, trả trạng thái cho hệ thống điều phối và chịu được retry hoặc chạy trùng.

Khi triển khai, hãy xác định working directory, cấu hình, quyền, secret, startup/readiness, shutdown, logging, resource limits và nơi lưu dữ liệu. Tách core logic khỏi adapter giúp một chức năng có thể được dùng trong nhiều môi trường mà không mang theo giả định sai về terminal hoặc scheduler. **Một chương trình chỉ chạy ổn định khi các giả định về môi trường thực thi được xác định và kiểm chứng rõ ràng.**
