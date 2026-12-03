# Tác động của debugger, quyền truy cập và bảo vệ dữ liệu khi thu thập

> **Chương:** Gỡ lỗi
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học tập trung vào tác động của công cụ quan sát lên chương trình đang chạy, quyền cần có để attach hoặc thu thập bằng chứng, và cách bảo vệ dữ liệu trong log, trace, profile, memory dump và core dump.

## 1. Vì sao debugging cần quan tâm tới timing, quyền và dữ liệu?

Gỡ lỗi runtime thường cần quan sát một chương trình trong lúc nó thực thi. Ta có thể đặt breakpoint, tạm dừng thread, đọc memory, xem stack, thu thập log/trace hoặc tạo dump để phân tích sau. Những thao tác này không hoàn toàn thụ động:

- Breakpoint và stepping làm thay đổi thời điểm thread chạy.
- Pause process có thể làm timeout, heartbeat hoặc lease hết hạn.
- Đọc memory có thể làm lộ token, password, dữ liệu người dùng hoặc nội dung request.
- Attach vào process có thể bị hệ điều hành hoặc security policy từ chối.
- Tạo core dump có thể tiêu thụ nhiều disk, CPU và thời gian.
- Công cụ quan sát có thể làm thay đổi scheduling, cache, memory pressure hoặc race condition.
- Chia sẻ log/dump không kiểm soát có thể làm dữ liệu nội bộ rời khỏi phạm vi được phép.

Vì vậy, debugging không chỉ là tìm ra dòng lệnh gây lỗi. Cần hiểu tác động của cách quan sát, xác định quyền hợp lệ, thu thập lượng bằng chứng vừa đủ và kiểm soát dữ liệu từ đầu tới cuối.

Sau bài học, bạn cần có khả năng:

1. Giải thích vì sao debugger có thể làm thay đổi hành vi hoặc che khuất lỗi.
2. Phân biệt attach, launch, breakpoint, stepping, profiling và snapshot.
3. Nhận diện quyền hệ điều hành và security boundary liên quan đến debugging.
4. Chọn loại bằng chứng phù hợp với câu hỏi điều tra.
5. Nhận biết dữ liệu nhạy cảm trong log, trace, profile và memory dump.
6. Áp dụng data minimization, redaction, encryption, access control và retention.
7. Thiết kế quy trình thu thập an toàn, có thể kiểm chứng và có thể tái lập.

## 2. Debugger quan sát chương trình như thế nào?

Debugger thường giao tiếp với process thông qua cơ chế do hệ điều hành, runtime hoặc nền tảng cung cấp. Nó có thể:

- Khởi chạy process dưới sự kiểm soát của debugger.
- Attach vào process đang chạy nếu policy cho phép.
- Đặt breakpoint hoặc watchpoint.
- Tạm dừng và tiếp tục một hoặc nhiều thread.
- Đọc register, stack, memory và trạng thái thread.
- Theo dõi exception, signal hoặc sự kiện runtime.
- Thu thập thông tin module, symbol và call stack.

Debugger có thể dùng software breakpoint, hardware breakpoint hoặc cơ chế instrumentation. Mỗi cơ chế có giới hạn và chi phí riêng; không có một phương pháp quan sát phù hợp cho mọi loại lỗi.

### 2.1. Launch và attach

Launch nghĩa là debugger khởi chạy chương trình và kiểm soát từ đầu. Cách này thuận tiện để bắt lỗi startup, nhưng environment, parent process, timing và service context có thể khác cách triển khai thật.

Attach nghĩa là debugger kết nối với process đang chạy. Cách này giữ được trạng thái gần với sự cố thực tế hơn, nhưng cần quyền phù hợp và có thể làm process bị pause hoặc thay đổi scheduling trong lúc attach.

### 2.2. Breakpoint và stepping

Breakpoint dừng execution tại một vị trí hoặc điều kiện. Stepping cho phép tiến từng instruction, statement hoặc event tùy debugger. Khi process dừng, các thread khác có thể tiếp tục hoặc bị dừng theo chế độ debugger và nền tảng.

Một breakpoint trong đường xử lý request có thể khiến client timeout, lock bị giữ lâu hơn hoặc distributed lease hết hạn. Vì vậy, kết quả quan sát ở trạng thái dừng cần được diễn giải trong bối cảnh timing đã thay đổi.

### 2.3. Read-only không đồng nghĩa không ảnh hưởng

Đọc memory hoặc stack có vẻ không sửa trạng thái ứng dụng, nhưng việc attach, dừng thread, đọc qua kernel interface và ghi dữ liệu dump vẫn tiêu tốn tài nguyên. Một thao tác đọc có thể làm thay đổi cache, scheduling hoặc thời gian thực thi.

## 3. Tác động của debugger lên hành vi runtime

Debugger có thể tạo ra observer effect: chính việc quan sát làm thay đổi đối tượng được quan sát. Mức độ ảnh hưởng phụ thuộc loại debugger, cơ chế instrumentation, kích thước process, số thread, tần suất event và workload.

### 3.1. Thay đổi timing và scheduling

Breakpoint, single-step và thread inspection có thể kéo dài thời gian thực thi. Thread bị dừng có thể giữ mutex, file lock, transaction hoặc connection. Thread khác chờ tài nguyên đó lâu hơn, làm thay đổi thứ tự sự kiện.

Điều này đặc biệt quan trọng với lỗi phụ thuộc thời gian như race condition, deadlock, timeout, retry storm, heartbeat miss hoặc distributed lock expiry.

### 3.2. Heisenbug

Heisenbug là lỗi thay đổi hoặc biến mất khi ta cố quan sát nó. Ví dụ, thêm breakpoint làm thread chạy chậm đủ để một race condition không còn xảy ra; logging dày làm timing thay đổi; profiler làm CPU load tăng khiến một lỗi timeout xuất hiện thường xuyên hơn.

Khi lỗi biến mất dưới debugger, không nên kết luận rằng lỗi không còn. Hãy thử quan sát ít xâm lấn hơn, tăng số lần tái hiện, dùng trace/sampling hoặc ghi lại event có timestamp mà không dừng process.

### 3.3. Race condition và deadlock

Debugger có thể làm thay đổi thứ tự thread được scheduler cấp CPU. Một race có thể bị che khuất hoặc xuất hiện thường xuyên hơn. Khi dừng một thread đang giữ lock, các thread còn lại có thể chờ vô thời hạn trong khi debugger đang mở.

Để điều tra, ghi nhận thread state, lock ownership, wait duration và event ordering. Cần phân biệt deadlock thực sự với trạng thái chờ do debugger pause.

### 3.4. Timeout và hệ thống phân tán

Nếu process bị dừng, request đang xử lý có thể vượt deadline. Peer có thể retry, load balancer có thể đánh dấu unhealthy hoặc lease có thể hết hạn. Khi process tiếp tục, nó có thể hoàn thành một thao tác mà caller đã bỏ cuộc.

Không nên đặt breakpoint lâu trong production trên đường xử lý request hoặc transaction có deadline. Nếu cần dừng, phải đánh giá tác động tới client, dependency và các instance khác.

### 3.5. Garbage collection, allocator và memory layout

Instrumentation có thể tạo object, giữ reference hoặc làm thay đổi allocation pattern. Debugger/profiler cũng có thể yêu cầu metadata và buffer. Điều này có thể thay đổi thời điểm garbage collection, memory pressure, heap layout hoặc khả năng tái hiện lỗi use-after-free và memory corruption.

Một heap snapshot hoặc memory inspection là ảnh chụp tại một thời điểm; nó không nhất thiết thể hiện chính xác trạng thái trước khi debugger can thiệp.

### 3.6. Hiệu năng và cache

Breakpoint, watchpoint, tracing dày và logging đồng bộ có thể tăng CPU, memory và I/O. Instrumentation có thể làm nóng hoặc làm nhiễu CPU cache, TLB, filesystem cache và network buffer. Số liệu latency thu được dưới debugger không nên mặc định đại diện cho production.

### 3.7. Giới hạn của kết luận

Luôn ghi rõ cách thu thập bằng chứng: debugger/profiler nào, version, mode, breakpoint/instrumentation, process có bị pause hay không, thời lượng và tải tại thời điểm đo. Đây là một phần của bối cảnh kỹ thuật để diễn giải kết quả.

## 4. Chọn công cụ quan sát phù hợp

Không phải câu hỏi debugging nào cũng cần debugger tương tác. Chọn công cụ ít ảnh hưởng nhất nhưng vẫn cung cấp bằng chứng cần thiết.

| Công cụ | Bằng chứng chính | Tác động có thể có |
|---|---|---|
| Log | Sự kiện, giá trị đã ghi, thứ tự tương đối | I/O, CPU, memory và rủi ro lộ dữ liệu |
| Metrics | Counter, gauge, histogram và xu hướng | Sampling/export overhead, cardinality |
| Distributed trace | Quan hệ giữa operation và dependency | Span creation, propagation, exporter overhead |
| Sampling profiler | Phân bố stack và CPU/memory hotspot | Sampling overhead, sai số thống kê |
| Instrumentation profiler | Event hoặc function-level detail | Overhead cao hơn, có thể đổi timing |
| Debugger | Register, stack, variable, thread state | Pause, stepping và thay đổi scheduling |
| Heap snapshot | Object/reference graph tại một thời điểm | Tốn memory/disk, có thể pause process |
| Core dump | Trạng thái process tại thời điểm crash/dump | Dung lượng lớn, dữ liệu nhạy cảm, I/O |

### 4.1. Bắt đầu từ câu hỏi

- Cần biết lỗi xảy ra khi nào? Dùng log hoặc event trace.
- Cần biết thành phần nào chậm? Dùng metrics và sampling profiler.
- Cần biết request đi qua những dependency nào? Dùng distributed trace.
- Cần biết thread đang chờ ở đâu? Thu thập thread dump hoặc debugger snapshot.
- Cần phân tích crash/memory corruption sau khi process dừng? Cân nhắc core dump.
- Cần hiểu object giữ memory? Cân nhắc heap snapshot hoặc heap profiler.

### 4.2. Ưu tiên quan sát ít xâm lấn

Một thứ tự thường hữu ích là metrics và log đã có sẵn, sampling trace/profile, snapshot không dừng process nếu nền tảng hỗ trợ, rồi mới dùng attach/breakpoint hoặc dump có tác động lớn hơn. Đây không phải quy tắc tuyệt đối; crash ngắn hạn có thể đòi hỏi core dump, còn lỗi startup có thể cần launch debugger.

### 4.3. Kết hợp nhiều nguồn bằng timestamp và correlation ID

Để ghép log, trace, metrics và dump, cần timestamp có timezone rõ, clock đồng bộ và correlation ID không chứa dữ liệu cá nhân. Đồng hồ lệch có thể làm sai thứ tự sự kiện giữa các máy; hãy ghi nhận clock source và sai lệch nếu điều tra phụ thuộc timing.

## 5. Quyền truy cập khi debugging

Debugger có thể đọc hoặc điều khiển trạng thái process, vì vậy hệ điều hành thường đặt ranh giới quyền rõ ràng. Quyền cần thiết phụ thuộc OS, user identity, process ownership, sandbox, container/VM policy và loại dữ liệu muốn thu thập.

### 5.1. Process ownership

Trên nhiều hệ điều hành, một user thường có thể debug process do chính user đó sở hữu trong điều kiện policy cho phép. Debug process của user khác có thể cần quyền đặc biệt, capability hoặc quyền quản trị.

Cùng một user name không bảo đảm có cùng quyền: supplementary group, namespace, security token, capability, mandatory access control và service sandbox có thể làm thay đổi quyền hiệu lực.

### 5.2. Cơ chế hệ điều hành

Các hệ điều hành cung cấp API hoặc cơ chế riêng để attach, đọc memory, lấy thread context và tạo dump. Ví dụ, hệ thống Unix-like có thể dùng cơ chế ptrace hoặc proc interface; Windows có các process/debugging access rights; các nền tảng khác có entitlement hoặc debugging permission riêng.

Tên API không thay thế việc kiểm tra policy. Hạn chế có thể đến từ process owner, kernel setting, security module, endpoint protection, sandbox hoặc cấu hình tổ chức.

### 5.3. Quyền quản trị không phải giấy phép mặc định

Quyền administrator/root có thể vượt qua một số rào cản kỹ thuật, nhưng không tự động tạo ra quyền nghiệp vụ để xem dữ liệu hoặc debug mọi process. Phải tuân theo phạm vi được phê duyệt, chính sách dữ liệu và trách nhiệm audit.

### 5.4. Attach vào process được bảo vệ

Một số process hệ thống, service quan trọng, process có sandbox hoặc process xử lý dữ liệu nhạy cảm có thể cấm attach. Không nên vô hiệu hóa cơ chế bảo vệ hoặc giảm security policy chỉ để debugger kết nối được.

Nếu cần điều tra, ưu tiên diagnostic interface đã được thiết kế, dump có kiểm soát, staging reproduction hoặc hỗ trợ từ owner của hệ thống.

## 6. Least privilege và phạm vi debugging

Nguyên tắc least privilege yêu cầu người và công cụ chỉ có quyền tối thiểu cần thiết cho nhiệm vụ cụ thể, trong thời gian cần thiết.

### 6.1. Xác định process và phạm vi

Trước khi attach hoặc dump, xác nhận process ID, executable path, owner, environment, host/container và mục tiêu điều tra. PID có thể được tái sử dụng sau khi process kết thúc; cần xác minh identity của process thay vì chỉ dựa vào một con số PID.

### 6.2. Tách quyền quan sát khỏi quyền điều khiển

Một số nền tảng cho phép lấy metrics hoặc diagnostic snapshot mà không cấp quyền điều khiển process. Ưu tiên quyền đọc hẹp khi câu hỏi chỉ cần quan sát. Quyền pause, inject, sửa memory hoặc thay đổi state có tác động lớn hơn và cần phạm vi phê duyệt tương ứng.

### 6.3. Quyền tạm thời và có thể thu hồi

Nếu cần nâng quyền, dùng cơ chế cấp quyền tạm thời, có người phê duyệt, thời hạn, mục tiêu process và audit log. Thu hồi quyền hoặc kết thúc phiên debug khi hoàn tất. Tránh để tài khoản debug dùng chung hoặc quyền admin lâu dài.

### 6.4. Debugger và agent phải được tin cậy

Debugger, profiler, extension, symbol server và agent thu thập dữ liệu đều có thể truy cập trạng thái process. Chỉ dùng công cụ từ nguồn tin cậy, xác minh chữ ký/version và hạn chế plugin không cần thiết. Không nạp script hoặc extension không rõ nguồn vào process production.

## 7. Debugging trong container, VM và môi trường từ xa

Quyền debug trong một lớp không tự động cấp quyền ở lớp khác. Cần xác định process nằm trong host, container hay guest VM và debugger đang chạy ở đâu.

### 7.1. Container

Container có thể giới hạn capability, process visibility, namespace và quyền truy cập proc interface hoặc debug interface. Một debugger chạy trong container có thể không nhìn thấy process host hoặc container khác. Ngược lại, debugger chạy trên host có thể có quyền rộng hơn và đọc được dữ liệu của nhiều container.

Không nên thêm capability đặc quyền hoặc mount toàn bộ host filesystem chỉ để tiện debug nếu không cần. Ưu tiên cấp quyền đúng container, đúng process và đúng thời gian.

### 7.2. VM và hypervisor

Debugger bên trong guest thường cần quyền guest OS. Công cụ ở hypervisor có thể quan sát hoặc snapshot VM ở một lớp khác, nhưng có thể thu thập cả memory và disk của guest. Snapshot hoặc dump VM vì thế có thể chứa dữ liệu của nhiều process và người dùng.

Phân biệt guest permission với quyền quản trị hypervisor; dữ liệu thu được từ hypervisor cần bảo vệ như dữ liệu nhạy cảm cấp máy.

### 7.3. Remote debugging

Remote debugger tạo một kênh điều khiển từ máy công cụ tới process đích. Kênh này có thể cho phép đọc memory, pause thread hoặc điều khiển execution. Nếu endpoint không được xác thực và bảo vệ, người không được phép có thể kiểm soát process hoặc lấy dữ liệu.

Chỉ mở remote debugging trong mạng và thời gian được phê duyệt; dùng xác thực mạnh, mã hóa kênh, giới hạn source, audit session và tắt endpoint khi hoàn tất. Không expose debug port ra Internet công khai.

### 7.4. Symbol và source mapping

Để giải mã stack hoặc dump, cần symbol và đúng binary tương ứng. Symbol có thể tiết lộ tên hàm, cấu trúc nội bộ hoặc đường dẫn source. Lưu symbol trong kho có kiểm soát và gắn với build ID/digest; không dùng symbol gần giống nhưng khác build.

### 7.5. Process restart và ephemeral environment

Container hoặc VM có thể bị thay thế khi restart, scale hoặc reschedule. PID và filesystem tạm có thể thay đổi. Gắn evidence với workload identity, image digest, instance ID, timestamp và deployment revision thay vì chỉ lưu hostname/PID.

## 8. Dữ liệu nào có thể xuất hiện trong bằng chứng debugging?

Log, trace, profile và dump có thể chứa nhiều thông tin hơn dự định ban đầu. Phân loại dữ liệu trước khi thu thập giúp chọn công cụ và cách bảo vệ phù hợp.

### 8.1. Log

Log có thể chứa request/response body, query, header, user identifier, email, địa chỉ IP, file path, exception message và stack trace. Một exception có thể nhúng connection string hoặc dữ liệu đầu vào vào message.

### 8.2. Distributed trace

Span attribute và event có thể chứa URL đầy đủ, query parameter, SQL statement, tenant ID, user ID, baggage hoặc header. Context propagation có thể mang dữ liệu qua nhiều service và lưu ở backend tracing.

### 8.3. Metrics và profile

Metrics thường được xem là dữ liệu tổng hợp, nhưng label có thể chứa ID hoặc giá trị có cardinality cao. Profile có thể tiết lộ tên hàm, đường dẫn source, tên module, cấu trúc nội bộ và đôi khi giá trị hoặc địa chỉ memory tùy công cụ.

### 8.4. Thread dump và stack trace

Stack thường chứa tên module, function, file path và vị trí thực thi. Một số công cụ hiển thị argument hoặc local variable; chúng có thể chứa token, query hoặc dữ liệu người dùng. Thread name cũng có thể chứa định danh nghiệp vụ.

### 8.5. Heap snapshot và core dump

Heap snapshot có thể chứa object graph, string, request body, credential, session, cache và dữ liệu đã giải mã. Core dump có thể chứa phần lớn memory của process, register, stack, memory mapping và thông tin module tại thời điểm dump.

Dump không phải chỉ là file kỹ thuật vô hại. Cần xem chúng như dữ liệu có thể chứa toàn bộ trạng thái bí mật của process.

### 8.6. Crash report và diagnostic metadata

Crash report có thể chứa hostname, username, path, process arguments, loaded modules, device identity, timestamp và thông tin môi trường. Các trường này có thể nhạy cảm trong một số tổ chức hoặc sản phẩm.

## 9. Phân loại và tối thiểu hóa dữ liệu

Trước khi thu thập, xác định loại dữ liệu, mục đích, chủ sở hữu, phạm vi người dùng bị ảnh hưởng và thời gian cần lưu. Chỉ thu thập trường cần thiết để trả lời câu hỏi điều tra.

### 9.1. Data minimization

- Chọn khoảng thời gian log ngắn nhất vẫn chứa sự kiện liên quan.
- Chỉ bật tracing cho service, route hoặc tỷ lệ request cần thiết.
- Dùng sampling thay vì ghi mọi request nếu câu hỏi cho phép.
- Thu thập thread dump trước khi tạo full core dump nếu stack đủ trả lời.
- Dùng heap summary hoặc allocation profile trước full heap snapshot nếu phù hợp.
- Tránh thu thập payload hoặc argument nhạy cảm khi chỉ cần metadata.

### 9.2. Phân loại dữ liệu

Có thể phân loại thành public, internal, confidential và restricted theo chính sách tổ chức. PII, credential, payment data, health data hoặc dữ liệu khách hàng thường cần mức bảo vệ cao hơn log vận hành thông thường.

Không tự suy ra rằng dữ liệu đã được hash hoặc mã hóa là vô danh. ID ổn định vẫn có thể liên kết nhiều hoạt động; hash không salt có thể bị dò ngược với tập giá trị nhỏ.

### 9.3. Mục đích và phạm vi sử dụng

Chỉ dùng evidence cho mục đích điều tra đã xác định. Không tái sử dụng dump production làm bộ dữ liệu phát triển hoặc demo. Nếu cần input để tái hiện, tạo dữ liệu tổng hợp hoặc đã khử định danh nhưng vẫn giữ đặc tính kỹ thuật cần thiết.

## 10. Redaction và biến đổi dữ liệu an toàn

Redaction loại bỏ hoặc che giá trị không cần thiết trước khi lưu hoặc chia sẻ. Cần thực hiện càng sớm càng tốt, tốt nhất ngay tại nguồn phát sinh log/trace; không chỉ trông chờ bước xử lý sau khi dữ liệu đã được gửi tới backend.

### 10.1. Che theo loại trường

- Credential: loại bỏ hoàn toàn hoặc thay bằng placeholder không thể dùng để xác thực.
- PII: thay bằng giá trị giả ổn định trong phạm vi một reproduction nếu cần liên kết sự kiện.
- Payload: giữ schema, kích thước hoặc đặc tính định dạng cần thiết, bỏ nội dung thực.
- URL/query: loại query parameter nhạy cảm, giữ route và tên parameter nếu đủ cho điều tra.
- Header: allowlist các header cần thiết thay vì ghi tất cả.
- Path/hostname: thay bằng tên giả nhất quán nếu không cần định danh thật.

### 10.2. Redaction phải giữ tính hữu ích kỹ thuật

Thay thế quá mạnh có thể làm mất điều kiện gây lỗi. Ví dụ, thay mọi chuỗi bằng cùng một placeholder có thể làm biến mất lỗi do encoding, độ dài, case sensitivity hoặc duplicate key. Cần giữ đặc tính cần thiết như kiểu dữ liệu, độ dài, charset, thứ tự hoặc quan hệ giữa các giá trị mà không giữ nội dung nhạy cảm.

### 10.3. Tokenization và pseudonymization

Tokenization thay giá trị thật bằng token tham chiếu; pseudonymization thay định danh bằng giá trị giả. Nếu cần liên kết nhiều event, dùng mapping có kiểm soát và lưu riêng khỏi diagnostic bundle. Mapping vẫn là dữ liệu nhạy cảm và phải được bảo vệ.

### 10.4. Không sửa evidence gốc mà không ghi nhận

Giữ bản gốc trong vùng kiểm soát nếu chính sách và mục đích điều tra cho phép; tạo bản đã redaction để chia sẻ. Ghi lại phương pháp, phiên bản tool, thời điểm và trường đã biến đổi. Nếu không được phép giữ bản gốc, ghi rõ rằng bundle chỉ chứa bản đã xử lý.

## 11. Bảo vệ evidence khi lưu trữ và truyền tải

Evidence cần được bảo vệ trong toàn bộ vòng đời: thu thập, truyền, lưu, truy cập, phân tích, chia sẻ và xóa.

### 11.1. Encryption at rest

Lưu log, trace, profile và dump trên storage có mã hóa phù hợp. Với file dump cục bộ, kiểm soát quyền thư mục và file ngay khi tạo; không để file tạm trong thư mục công khai hoặc thư mục dùng chung không kiểm soát.

### 11.2. Encryption in transit

Truyền evidence qua kênh mã hóa và xác thực endpoint. Với remote debugging, bảo vệ cả kênh điều khiển lẫn kênh truyền file. Không dùng dịch vụ chia sẻ công khai hoặc link không có kiểm soát cho dump production.

### 11.3. Access control

Cấp quyền theo vai trò và nhu cầu công việc. Người có quyền xem log không nhất thiết cần quyền tải core dump; người phân tích dump không nhất thiết cần quyền truy cập production trực tiếp. Dùng nhóm truy cập riêng, thời hạn và phê duyệt khi dữ liệu có mức nhạy cảm cao.

### 11.4. Audit access

Ghi lại ai tạo, tải, mở, giải mã, chia sẻ hoặc xóa evidence; thời điểm, mục đích, ticket/incident liên quan và nơi lưu. Audit log phải được bảo vệ khỏi sửa đổi trái phép và không chứa secret của evidence.

### 11.5. Retention và secure deletion

Đặt thời hạn lưu theo mục đích điều tra, yêu cầu pháp lý và chính sách dữ liệu. Xóa bản sao, bản export, temporary file và mapping tokenization khi hết hạn. Với storage có snapshot/replication/backup, cần hiểu quy trình xóa thực tế và thời gian dữ liệu còn tồn tại trong bản sao.

### 11.6. Không để evidence trong artifact triển khai

Không đưa core dump, heap snapshot, log production hoặc credential vào container image, package release hay source repository. Chúng cần kho lưu trữ riêng có access control và retention.

## 12. Thu thập evidence có kiểm soát

Trước khi bắt đầu, xác định câu hỏi cần trả lời, công cụ, process, phạm vi dữ liệu, tác động dự kiến, nơi lưu và người được phép truy cập.

### 12.1. Kiểm tra điều kiện trước khi thu thập

- Xác minh process identity, executable, build ID và instance/workload identity.
- Xác định owner và người phê duyệt phù hợp.
- Kiểm tra disk space, memory, CPU và giới hạn file/dump.
- Kiểm tra chính sách core dump, dump path, file permission và retention.
- Xác định process có thể bị pause hay không và tác động tới request/dependency.
- Xác định dữ liệu nhạy cảm có thể xuất hiện và biện pháp bảo vệ.
- Chuẩn bị phương án dừng hoặc rollback nếu thu thập ảnh hưởng service.

### 12.2. Core dump và heap snapshot

Core dump có thể lớn gần bằng phần memory được dump; heap snapshot cũng có thể tạo pause và cần thêm memory/disk. Dung lượng thực tế phụ thuộc format, compression, sparse page, memory mapping và cấu hình công cụ.

Trước khi tạo dump, kiểm tra quota và dung lượng trống. Đặt giới hạn kích thước, chọn phạm vi dump nếu công cụ hỗ trợ và tránh tạo nhiều bản lặp không cần thiết. Theo dõi disk I/O, process pause duration và tác động tới workload.

### 12.3. Thread dump

Thread dump thường nhỏ hơn core dump nhưng có thể chứa argument, local variable hoặc tên thread nhạy cảm. Lấy nhiều thread dump cách nhau một khoảng ngắn có thể giúp phân biệt thread đang tiến triển với thread bị kẹt; cần cân nhắc overhead và lọc nội dung trước khi chia sẻ.

### 12.4. Log và trace tăng cường

Bật debug logging hoặc tracing toàn phần có thể tạo lượng dữ liệu rất lớn. Dùng thời hạn bật rõ ràng, sampling, rate limit, allowlist field và tự động tắt sau cửa sổ điều tra. Không để chế độ verbose chạy vô thời hạn trên production.

## 13. Integrity và chain of custody

Khi evidence được dùng để phân tích sự cố nghiêm trọng, audit hoặc quy trình pháp lý, cần chứng minh dữ liệu không bị thay đổi ngoài ý muốn và có lịch sử xử lý rõ ràng.

### 13.1. Ghi nhận metadata

Với mỗi artifact, ghi loại evidence, process/workload identity, build ID, host/instance, thời điểm bắt đầu/kết thúc, công cụ và version, người thực hiện, ticket/incident và nơi lưu.

### 13.2. Hash và kiểm tra toàn vẹn

Tạo cryptographic hash sau khi thu thập và kiểm tra lại sau khi truyền hoặc sao chép. Hash giúp phát hiện thay đổi nội dung; nó không xác minh rằng dữ liệu ban đầu là đúng hoặc người tạo có quyền thu thập.

### 13.3. Bản gốc và bản phân tích

Giữ bản gốc bất biến trong vùng hạn chế nếu quy trình yêu cầu. Tạo working copy cho phân tích, redaction hoặc chuyển đổi format. Ghi liên kết giữa hash bản gốc và bản dẫn xuất để có thể truy ngược.

### 13.4. Audit trail

Ghi lại mọi lần truy cập, export, giải mã, redaction, chuyển giao và xóa. Với incident cần chain of custody chặt, ghi người bàn giao/nhận, thời điểm và kênh truyền. Không để evidence được gửi qua tài khoản cá nhân hoặc thiết bị lưu trữ không được quản lý.

## 14. Quy trình debugging an toàn trong production

Một quy trình có thể chuẩn hóa như sau:

1. **Xác định câu hỏi:** mô tả symptom, phạm vi, thời điểm và giả thuyết cần kiểm tra.
2. **Chọn mức quan sát:** dùng metrics/log/trace trước; chỉ chọn debugger hoặc dump nếu cần thêm trạng thái chi tiết.
3. **Xác định owner và phê duyệt:** xác minh process, dữ liệu, môi trường và người có thẩm quyền.
4. **Đánh giá tác động:** dự đoán pause, CPU, memory, disk, network và ảnh hưởng tới SLO.
5. **Giới hạn phạm vi:** chọn instance, process, route, thời gian và loại dữ liệu tối thiểu.
6. **Chuẩn bị bảo vệ:** xác định storage, encryption, access group, redaction và retention.
7. **Thu thập:** thực hiện trong cửa sổ được phép, theo dõi service health và dừng nếu tác động vượt ngưỡng.
8. **Xác minh:** kiểm tra file đầy đủ, hash, metadata, timestamp và build identity.
9. **Phân tích:** dùng working copy, đúng symbol/build và công cụ tin cậy.
10. **Chia sẻ:** chỉ chia sẻ bản đã được phê duyệt và redaction tới người cần biết.
11. **Kết thúc:** tắt debug endpoint/verbose logging, thu hồi quyền và xóa dữ liệu tạm.
12. **Ghi nhận:** lưu kết luận, giới hạn bằng chứng và mọi thay đổi trong incident record.

~~~mermaid
flowchart TD
    A[Xác định câu hỏi điều tra] --> B[Chọn công cụ ít xâm lấn]
    B --> C{Cần attach hoặc dump?}
    C -->|Không| D[Thu thập log, metrics hoặc trace]
    C -->|Có| E[Xác minh owner và phê duyệt]
    E --> F[Đánh giá pause, resource và dữ liệu]
    F --> G[Giới hạn process, thời gian và phạm vi]
    G --> H[Thu thập vào storage được bảo vệ]
    D --> I[Kiểm tra, redaction và integrity]
    H --> I
    I --> J[Phân tích working copy]
    J --> K[Thu hồi quyền và xóa dữ liệu tạm]
    K --> L[Ghi nhận kết luận và audit]
~~~

### 14.1. Điều kiện dừng

Dừng hoặc hủy thao tác nếu process bị pause quá thời gian cho phép, service health giảm, disk gần đầy, dump path không an toàn, phát hiện dữ liệu nhạy cảm ngoài dự kiến hoặc quyền truy cập vượt phạm vi phê duyệt. Không cố tiếp tục chỉ để lấy đủ một bộ dump.

### 14.2. Production không phải staging

Staging thường là nơi phù hợp để thử breakpoint, instrumentation dày hoặc dump đầy đủ. Production có dữ liệu thật, tải thật và dependency thật; chỉ dùng kỹ thuật xâm lấn khi có lý do, biện pháp kiểm soát và người chịu trách nhiệm rõ ràng.

### 14.3. Canary và instance selection

Nếu lỗi chỉ xảy ra trên một số instance, chọn instance có bằng chứng phù hợp và đánh giá khả năng drain khỏi traffic trước khi attach. Có thể dùng canary hoặc replica chẩn đoán riêng nếu tái tạo được trạng thái cần thiết. Không drain hoặc restart tùy tiện nếu làm mất bằng chứng quan trọng.

## 15. Tình huống thực tế: thu thập core dump khi service lỗi

Một service production thỉnh thoảng crash sau khi xử lý request lớn. Nhóm cần phân tích memory corruption nhưng core dump có thể chứa request body, token và dữ liệu khách hàng.

### 15.1. Xác định mục tiêu

Câu hỏi là crash xảy ra trong process nào, với build nào, ở thời điểm nào và có liên quan tới request size hay không. Trước tiên nhóm kiểm tra crash report, metrics, stack trace và log đã có để xác định có cần full core dump hay không.

### 15.2. Đánh giá quyền và tác động

Process chạy bằng service account. Nhóm xác minh owner, quyền thu thập theo policy, dump configuration, disk quota và người được phép truy cập. Việc tạo dump không được làm gián đoạn các instance còn lại; chỉ chọn một instance phù hợp và đánh giá tác động trước.

### 15.3. Thu thập và bảo vệ

Nhóm tạo một dump theo phạm vi và giới hạn được duyệt, ghi build ID, process identity, timestamp, tool version và incident ID. File được ghi trực tiếp vào vùng lưu trữ mã hóa, quyền truy cập chỉ cấp cho nhóm phân tích. Hash được tạo ngay sau khi thu thập.

### 15.4. Phân tích và chia sẻ

Bản gốc được giữ trong vùng hạn chế. Nhóm phân tích dùng working copy và đúng symbol của build. Khi cần gửi stack hoặc trích đoạn cho nhóm khác, họ tạo bản đã redaction và kiểm tra thủ công để tránh lộ token hoặc payload.

### 15.5. Kết thúc

Sau khi phân tích, nhóm thu hồi quyền debug tạm thời, xác nhận không còn endpoint hoặc instrumentation được bật, xóa file tạm và đặt thời hạn xóa dump theo chính sách. Incident record lưu hash, người truy cập và kết luận, không nhúng nội dung dump vào ticket.

### 15.6. Bài học

Core dump có thể là bằng chứng cần thiết cho lỗi memory corruption, nhưng nó có phạm vi dữ liệu rộng và chi phí vận hành lớn. Việc thu thập chỉ an toàn khi có mục đích rõ, quyền phù hợp, giới hạn tác động và vòng đời dữ liệu được quản lý.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Debugger chỉ quan sát nên không ảnh hưởng chương trình. | Pause, stepping, instrumentation và memory inspection có thể đổi timing hoặc resource use. |
| Lỗi biến mất dưới debugger nghĩa là đã hết. | Có thể là Heisenbug do thay đổi scheduling hoặc timing. |
| Đọc memory không tạo rủi ro dữ liệu. | Memory có thể chứa credential, payload, session và dữ liệu đã giải mã. |
| Admin/root luôn có quyền debug mọi process. | Security policy, ownership, sandbox và phê duyệt vẫn áp dụng. |
| Có quyền đọc log nghĩa là có quyền đọc core dump. | Mỗi loại evidence cần scope và quyền riêng. |
| Thread dump luôn an toàn để chia sẻ. | Stack/argument/thread name có thể chứa dữ liệu nhạy cảm. |
| Core dump chỉ chứa thông tin crash. | Nó có thể chứa phần lớn trạng thái memory của process. |
| Container debugger chỉ ảnh hưởng container. | Quyền host hoặc mount/capability rộng có thể mở rộng phạm vi quan sát. |
| Remote debug port có thể để mở khi cần. | Endpoint điều khiển phải được xác thực, mã hóa, giới hạn và tắt sau phiên. |
| Hash bảo đảm evidence là chính xác. | Hash chỉ kiểm tra nội dung có thay đổi sau thời điểm hash hay không. |
| Redaction càng nhiều càng tốt. | Redaction quá mức có thể phá đặc tính cần để tái hiện lỗi. |
| Xóa file dump là đã xóa hết dữ liệu. | Snapshot, backup, replica và bản export có thể còn giữ dữ liệu. |

## 17. Checklist debugging và thu thập dữ liệu an toàn

Trước khi attach, bật instrumentation hoặc thu thập dump, hãy kiểm tra:

1. Câu hỏi điều tra và symptom đã được xác định rõ chưa?
2. Đã chọn công cụ ít xâm lấn nhất có thể trả lời câu hỏi chưa?
3. Đã đánh giá pause, scheduling, timeout và race-condition impact chưa?
4. Process identity, build ID, instance và owner đã được xác minh chưa?
5. Người thực hiện có quyền và phê duyệt phù hợp không?
6. Phạm vi quyền có giới hạn theo process, host, container và thời gian không?
7. Có cần quyền điều khiển process hay chỉ cần quyền đọc/snapshot?
8. Remote debug endpoint có xác thực, mã hóa, source restriction và audit không?
9. Đã xác định loại dữ liệu nhạy cảm có thể xuất hiện chưa?
10. Có thể dùng log/trace/profile hoặc thread dump thay cho full dump không?
11. Sampling, thời gian bật và phạm vi thu thập đã được giới hạn chưa?
12. Dump path và storage có encryption, permission và đủ capacity không?
13. Có redaction/data minimization trước khi chia sẻ không?
14. Redaction có giữ các đặc tính cần thiết để tái hiện lỗi không?
15. Evidence có metadata, timestamp, tool version và process identity không?
16. Hash và quy trình kiểm tra toàn vẹn đã được thực hiện chưa?
17. Access, export, transfer và analysis có audit trail không?
18. Retention, backup, bản sao và secure deletion đã được xác định chưa?
19. Debug endpoint, elevated permission và verbose logging sẽ được tắt/thu hồi khi nào?
20. Có điều kiện dừng và người chịu trách nhiệm nếu service bị ảnh hưởng không?

## 18. Bài tập vận dụng

### Bài 1 — Heisenbug

Một race condition biến mất khi đặt breakpoint. Hãy giải thích observer effect và đề xuất cách thu thập evidence ít làm thay đổi timing.

### Bài 2 — Debugger làm timeout

Một request vượt deadline khi thread bị pause. Hãy mô tả tác động lên client, retry, lease và dependency; đề xuất cách điều tra an toàn hơn.

### Bài 3 — Chọn công cụ

Một service có latency tăng nhưng chưa crash. So sánh log, metrics, distributed trace, sampling profiler, thread dump và core dump theo câu hỏi cần trả lời và mức tác động.

### Bài 4 — Quyền attach

Debugger không thể attach vào process service account. Hãy liệt kê các yếu tố ownership, capability, sandbox, security policy và phê duyệt cần kiểm tra trước khi yêu cầu nâng quyền.

### Bài 5 — Dữ liệu trong core dump

Một core dump có thể chứa token và dữ liệu khách hàng. Hãy thiết kế cách lưu, cấp quyền, redaction bản trích xuất, audit và retention.

### Bài 6 — Remote debugging

Một nhóm muốn mở remote debug port để điều tra lỗi production. Hãy nêu các biện pháp xác thực, mã hóa, giới hạn source, audit, thời hạn và điều kiện tắt endpoint.

### Bài 7 — Redaction vẫn giữ khả năng tái hiện

Một lỗi phụ thuộc độ dài chuỗi và encoding. Hãy đề xuất cách thay dữ liệu nhạy cảm mà vẫn giữ độ dài, charset và quan hệ cần thiết để tái hiện.

### Bài 8 — Chain of custody

Một dump được chuyển từ operator sang nhóm phân tích rồi tới nhóm hỗ trợ nhà cung cấp. Hãy thiết kế metadata, hash, working copy, access log và bước bàn giao để chứng minh tính toàn vẹn.

## 19. Kết luận

Debugger và công cụ quan sát giúp hiểu trạng thái runtime nhưng có thể làm thay đổi timing, scheduling, memory và hành vi đồng thời của chương trình. Breakpoint, stepping, attach, instrumentation và dump cần được chọn theo câu hỏi điều tra, mức tác động và điều kiện vận hành. Khi lỗi phụ thuộc thời gian, cần ghi nhận observer effect và ưu tiên phương pháp ít xâm lấn nếu vẫn đủ bằng chứng.

Quyền debugging phải được giới hạn theo process, môi trường, mục đích và thời gian; quyền quản trị không thay thế phê duyệt hoặc trách nhiệm bảo vệ dữ liệu. Log, trace, profile, thread dump, heap snapshot và core dump đều có thể chứa thông tin nhạy cảm. Data minimization, redaction, encryption, access control, audit, integrity, retention và secure deletion cần được thiết kế thành một vòng đời thống nhất. Một quy trình debugging an toàn vừa giúp tìm ra nguyên nhân, vừa giữ service ổn định và bảo vệ dữ liệu của người dùng.
