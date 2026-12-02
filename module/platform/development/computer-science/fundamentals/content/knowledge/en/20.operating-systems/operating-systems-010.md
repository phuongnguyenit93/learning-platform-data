# Tín hiệu, kết thúc tiến trình và thu hồi tài nguyên

> **Chương:** Hệ điều hành  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một dịch vụ đang xử lý yêu cầu thì người vận hành muốn dừng nó để triển khai phiên bản mới. Nếu tắt ngay, yêu cầu có thể bị bỏ dở, bộ đệm chưa ghi xuống đĩa và giao dịch cơ sở dữ liệu chưa hoàn tất. Nếu chờ mãi, quá trình triển khai có thể bị treo. Hệ điều hành cần cung cấp cách **thông báo, điều khiển và kết thúc tiến trình**, đồng thời bảo đảm tài nguyên của tiến trình đã chết không bị giữ vô hạn.

Trên các hệ thống theo họ POSIX (như Linux, nhiều môi trường Unix), cơ chế **signal — tín hiệu** cho phép thông báo các sự kiện đến tiến trình hoặc luồng: người dùng nhấn Ctrl+C trong terminal, một tiến trình gửi yêu cầu dừng, một tiến trình con kết thúc, hoặc một điều kiện thực thi bất thường xảy ra. Nhưng **tín hiệu không phải lệnh gọi hàm đồng bộ**, không phải một thông điệp có payload tùy ý, và **gửi tín hiệu không bảo đảm tiến trình lập tức kết thúc**.

Điều quan trọng nhất là phân biệt ba lớp trách nhiệm:

1. **Kernel:** phân phối sự kiện tín hiệu theo ngữ nghĩa hệ điều hành, duy trì trạng thái tiến trình, đóng các tài nguyên do kernel sở hữu khi tiến trình chấm dứt, cho phép cha lấy trạng thái thoát của con.
2. **Ứng dụng/runtime:** quyết định xử lý tín hiệu được phép bắt như thế nào, ngừng nhận việc, hoàn thành hoặc hủy công việc đúng hợp đồng, flush dữ liệu và giải phóng tài nguyên ở tầng ứng dụng.
3. **Hệ thống bên ngoài:** cơ sở dữ liệu, hàng đợi, file trên đĩa, dịch vụ mạng và các tiến trình khác có quy tắc nhất quán/timeout riêng; kernel **không thể tự hoàn tất tất cả giao dịch nghiệp vụ**.

Bài này dùng **POSIX/Linux** làm mô hình chính và ghi rõ những điểm khác ở **Windows**, container và hệ thống phân tán. Các lệnh gửi tín hiệu bên dưới là **ví dụ học tập**, không phải lệnh đã thực thi; không gửi tín hiệu tới PID hoặc nhóm tiến trình thật khi chưa xác minh chính xác mục tiêu và quyền thao tác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **process, thread, PID, process group, session**, và các trạng thái vòng đời liên quan tới kết thúc.
2. Giải thích tín hiệu là gì, cách phát sinh/phân phối tín hiệu, **signal disposition**, **signal mask** và trạng thái **pending**.
3. Phân biệt các tín hiệu phổ biến như **SIGINT, SIGTERM, SIGKILL, SIGHUP, SIGCHLD, SIGSTOP, SIGCONT, SIGPIPE**; biết tín hiệu nào không thể bắt/chặn.
4. Phân biệt **thoát bình thường**, **thoát do lỗi**, **thoát do tín hiệu**, **kết thúc cưỡng bức** và **mất nguồn/crash**.
5. Hiểu **exit status**, việc cha thu thập trạng thái con bằng **wait/waitpid**, **zombie** và **orphan**, không nhầm chúng với tiến trình còn chạy.
6. Thiết kế luồng **graceful shutdown** có hạn dừng nhận việc, drain/rollback, flush, close, deadline và đường fallback.
7. Viết mã minh họa dùng `signal` của Python hoặc `sigaction` POSIX theo nguyên tắc **handler tối giản**, không làm I/O/blocking phức tạp trong ngữ cảnh handler cấp thấp.
8. Giải thích kernel tự giải phóng những tài nguyên gì và **những tài nguyên/tác dụng phụ nào không tự được hoàn tác** khi process chết.
9. Nhận diện rủi ro **lost update, race condition, EINTR, PID reuse, signal coalescing**, xử lý tín hiệu trong nhiều luồng và nhóm tiến trình.
10. Vận dụng kiến thức vào **server, worker, container, terminal, child process, file, database và hàng đợi thông điệp**.

## 2. Tiến trình là gì và có những trạng thái nào?

### 2.1. Tiến trình khác chương trình trên đĩa

**Program** là mô tả các lệnh/dữ liệu có thể được nạp và chạy. **Process (tiến trình)** là một thực thể đang được hệ điều hành quản lý để thực thi chương trình: có không gian địa chỉ ảo, trạng thái lập lịch, bảng các file descriptor/handle, thông tin quyền và những thuộc tính khác.

Một chương trình trên đĩa có thể được chạy thành **nhiều process**. Mỗi process có thể chứa **nhiều thread** dùng chung một số tài nguyên process, nhưng mỗi thread có ngữ cảnh thực thi/stack và các thuộc tính lập lịch riêng theo hệ điều hành.

**PID (Process ID)** là số định danh tiến trình trong một phạm vi PID nhất định. PID không phải định danh bền vững vĩnh viễn: sau khi một tiến trình chết và được thu hồi đầy đủ, một PID có thể **được tái sử dụng**. Trong container/PID namespace, cùng process còn có thể có cách nhìn PID khác nhau theo namespace.

### 2.2. Trạng thái khái niệm của một process

~~~mermaid
flowchart TD
    N["Được tạo"] --> R["Sẵn sàng chạy"]
    R --> E["Đang thực thi trên CPU"]
    E --> R
    E --> W["Đang chờ I/O / đồng bộ / sự kiện"]
    W --> R
    E --> X["Kết thúc thực thi"]
    W --> X
    X --> Z["Còn trạng thái thoát chờ cha thu thập (zombie nếu áp dụng)"]
    Z --> F["Được reap / thu hồi thông tin kết thúc"]
~~~

Đây là sơ đồ **khái niệm**. Các hệ điều hành có tập trạng thái chi tiết khác nhau, có thể có **stopped**, **traced**, **uninterruptible sleep** và nhiều trạng thái trung gian. Không phải mọi tiến trình chết đều trải qua trạng thái zombie có thể quan sát được ở cùng cách; quy tắc cha/đứa con và cấu hình hệ điều hành ảnh hưởng cách thu hồi.

### 2.3. “Bị dừng” khác “đã kết thúc”

Một tiến trình bị **tạm dừng (stopped/suspended)** thường vẫn có tài nguyên và có thể tiếp tục khi được phép. Ví dụ trên POSIX, `SIGSTOP` có thể khiến tiến trình dừng thực thi cho tới khi có tín hiệu/điều kiện cho phép tiếp tục, thường qua `SIGCONT`.

Ngược lại, **terminated/exited** nghĩa là đường thực thi của tiến trình đã kết thúc. Những gì còn lại trong bảng tiến trình để cha lấy trạng thái (nếu có) **không phải một tiến trình còn thực thi mã**.

### 2.4. “Thực hiện xong” khác “đã được cha thu hồi”

Khi một process con kết thúc, hệ điều hành thường giữ **thông tin tối thiểu về lý do kết thúc và trạng thái thoát** cho tiến trình cha lấy qua các lời gọi như `waitpid`. Trong thời gian đó, process con có thể xuất hiện ở trạng thái **zombie**: không còn chạy chương trình, nhưng vẫn giữ entry/trạng thái phục vụ việc thu thập kết quả.

Điều này khác với một process đang sống nhưng **treo, chờ I/O hoặc sleep**. Cách xử lý hai tình huống hoàn toàn khác: zombie cần được **reap** bởi cha hoặc cơ chế nhận nuôi thích hợp, chứ không thể “giết zombie lần nữa” để nó hoàn tất thêm code.

### 2.5. Những cách kết thúc chương trình

| Nguyên nhân | Điều diễn ra ở mức khái niệm | Có cơ hội cleanup trong ứng dụng? |
| --- | --- | --- |
| Hoàn thành đường `main` hoặc gọi API thoát bình thường | Runtime thực hiện quy tắc kết thúc bình thường | Thường có, theo cơ chế ngôn ngữ/runtime |
| Lỗi/ngoại lệ không xử lý được | Runtime kết thúc không thành công theo quy tắc của nó | Có thể có một số cleanup khi unwinding; không bảo đảm mọi trường hợp |
| Tín hiệu có handler yêu cầu dừng | Ứng dụng nhận sự kiện và chủ động kết thúc | Có, nếu handler và main loop phối hợp tốt |
| Tín hiệu có hành động mặc định là chấm dứt | Kernel áp dụng hành động mặc định nếu tín hiệu được phân phối phù hợp | Không bảo đảm các callback cleanup cấp ứng dụng |
| `SIGKILL` trên POSIX | Kernel buộc kết thúc; không thể bắt hoặc bỏ qua | **Không** có cơ hội handler/finally bình thường vì tín hiệu này |
| OOM killer hoặc cơ chế force-kill khác | Tiến trình có thể bị kết thúc không theo luồng ứng dụng | Không thể trông đợi cleanup cấp ứng dụng |
| Mất điện, kernel panic, máy reset | Tiến trình không còn tiếp tục | Không có cơ hội cleanup trong process |

Chi tiết riêng về exception, shutdown hooks, destructor và flush phụ thuộc ngôn ngữ/runtime. Ngay cả khi ứng dụng có graceful shutdown, **phải thiết kế để chịu được việc bị dừng đột ngột**.

## 3. Tín hiệu POSIX: thông báo bất đồng bộ có hành vi được quy định

### 3.1. Signal là gì?

**Signal** là một cơ chế thông báo/điều khiển cấp hệ điều hành trong họ POSIX. Signal được định danh bởi tên như `SIGTERM` và giá trị số do nền tảng quy định. Một tín hiệu có thể phát sinh bởi:

- **Terminal/job control**: người dùng nhấn tổ hợp phím tương ứng ở terminal.
- **Tiến trình khác**: gọi API gửi tín hiệu, ví dụ `kill(2)`.
- **Kernel**: khi child process thay đổi trạng thái, xảy ra điều kiện lỗi đồng bộ, hết bộ đếm thời gian v.v.
- **Tiến trình tự gửi cho mình**: thông qua cơ chế như `raise` hoặc API khác, thường dùng trong thử nghiệm/điều khiển nội bộ có chủ đích.

Một tín hiệu **không phải** một chuỗi byte tùy ý gửi qua socket và không giống lời gọi hàm trực tiếp đến mã ứng dụng. Hệ điều hành áp dụng **ngữ nghĩa của từng tín hiệu và mask/disposition** trong việc phân phối.

### 3.2. Signal disposition

**Disposition** là hành động được quy định cho một tín hiệu ở tiến trình, có thể là:

- **Default action**: hành động mặc định của tín hiệu, ví dụ kết thúc, dừng, tiếp tục hoặc bỏ qua theo loại tín hiệu.
- **Ignore**: tiến trình bỏ qua tín hiệu nếu loại ấy cho phép.
- **Catch**: tiến trình đăng ký một handler để xử lý khi tín hiệu được phân phối.

`SIGKILL` và `SIGSTOP` là hai ngoại lệ quan trọng trên POSIX: **không thể bắt, không thể bỏ qua và không thể chặn bằng signal mask**. Vì thế không có một handler `SIGKILL` hợp lệ để lưu dữ liệu trước khi bị kill.

### 3.3. Signal handler không phải lời gọi hàm bình thường

Một signal handler có thể được chạy ở thời điểm rất khó dự đoán so với luồng điều khiển hiện tại. Nếu chương trình đang sửa một cấu trúc dữ liệu, giữ mutex hoặc dùng allocator, việc handler tùy tiện gọi hàm không an toàn có thể tạo **trạng thái không nhất quán, deadlock hoặc lỗi khó tái hiện**.

Trong C/POSIX, cách tiếp cận an toàn ở mức nhập môn là để handler **chỉ đặt một cờ kiểu `volatile sig_atomic_t`**, hoặc sử dụng một số API **async-signal-safe** được tiêu chuẩn/OS cho phép trong bối cảnh cần thiết. Phần I/O, flush, đóng kết nối và dừng worker nên được thực hiện **sau khi quay về luồng điều khiển chính**, không nhét vào handler.

Trong Python, ngữ nghĩa handler của module `signal` khác handler máy ở C: Python xử lý callbacks ở thời điểm phù hợp trong **luồng chính của main interpreter**, không chạy Python callback trực tiếp theo cách C handler trên thread đang bị ngắt. Điều này không biến handler Python thành nơi phù hợp để thực hiện công việc shutdown dài và blocking.

### 3.4. Signal pending và signal blocked

Một tín hiệu đã được phát sinh nhưng **chưa được phân phối** có thể ở trạng thái **pending**. Tín hiệu có thể bị trì hoãn bởi **signal mask** áp dụng cho luồng nhận, trừ những tín hiệu không thể chặn.

~~~text
Một nguồn sự kiện
       |
       v
Signal được phát sinh
       |
       v
Cơ chế pending / lựa chọn thread phù hợp
       |
       +--- Nếu bị mask chặn: chờ trong trạng thái pending
       |
       +--- Nếu có thể phân phối: default / ignore / handler
~~~

Đây là mô hình đơn giản: tín hiệu có **đích process hoặc thread**, quy tắc chọn thread có thể khác nhau; tín hiệu lỗi đồng bộ như `SIGSEGV` thường gắn với thread gây lỗi, còn tín hiệu gửi tới process có thể đến một trong những thread thích hợp không chặn nó.

### 3.5. Signal không phải hàng đợi sự kiện bảo đảm một-một

Với **tín hiệu chuẩn (standard, non-real-time)**, nhiều lần phát sinh cùng một loại tín hiệu trong khi nó còn pending **có thể được gộp**, nên ứng dụng không được suy “gửi 100 lần SIGUSR1 ⇒ handler được gọi đúng 100 lần”.

Các **real-time signals** trong POSIX có quy tắc xếp hàng/ưu tiên khác và có thể mang dữ liệu hạn chế, nhưng vẫn bị ràng buộc bởi giới hạn tài nguyên và khác biệt nền tảng. Nếu cần **gửi 100 công việc không mất thông điệp**, nên dùng queue, pipe, socket hoặc cơ chế IPC có contract thích hợp, không dùng một signal chuẩn làm bộ đếm tin cậy.

### 3.6. Tín hiệu có thể bị bỏ qua hoặc không có tác dụng ngay

Gửi `SIGTERM` **không đảm bảo tiến trình lập tức thoát**. Process có thể:

- Có handler và chọn tiếp tục chạy hoặc trì hoãn kết thúc.
- Đang chặn tín hiệu trong mask.
- Không được CPU chạy ngay để xử lý phần việc có thể xử lý ở user mode.
- Đang trong trạng thái kernel wait khó ngắt tùy điều kiện.

`SIGKILL` cũng không phải phép màu đảm bảo **process biến mất khỏi bảng tiến trình ngay trong cùng microsecond**: kernel phải có cơ hội hoàn tất cơ chế kết thúc; một process trong trạng thái chờ kernel không thể ngắt trong một số tình huống có thể tiếp tục hiển thị cho tới khi điều kiện được giải quyết. Đây là khác biệt giữa **ra yêu cầu chấm dứt** và **đã quan sát process được thu hồi hoàn toàn**.

## 4. Những tín hiệu quan trọng và cách hiểu đúng

### 4.1. Bảng các tín hiệu POSIX thường gặp

| Signal | Ý nghĩa/phát sinh thường gặp | Hành động mặc định khái quát | Điều cần chú ý |
| --- | --- | --- | --- |
| `SIGINT` | Yêu cầu ngắt, thường từ Ctrl+C ở terminal | Kết thúc | Có thể bắt để dừng có kiểm soát |
| `SIGTERM` | Yêu cầu chấm dứt một cách thông thường | Kết thúc | Có thể bắt/chặn/bỏ qua; thích hợp làm yêu cầu graceful shutdown |
| `SIGKILL` | Yêu cầu buộc chấm dứt | Kết thúc cưỡng bức | **Không catch/ignore/block** được |
| `SIGHUP` | Lịch sử gắn với mất kết nối terminal; nhiều daemon dùng như yêu cầu reload | Kết thúc trong nhiều môi trường POSIX | **Reload là quy ước ứng dụng**, không phải ý nghĩa mặc định chung |
| `SIGCHLD` | Con kết thúc hoặc thay đổi trạng thái liên quan | Thường được xử lý đặc biệt/mặc định bỏ qua theo các quy tắc hệ thống | Cha thường dùng `wait`/`waitpid` để thu trạng thái |
| `SIGSTOP` | Buộc dừng tiến trình | Dừng | **Không catch/ignore/block** được |
| `SIGCONT` | Tiếp tục tiến trình đang dừng | Tiếp tục | Có thể có handler; khả năng tiếp tục không phụ thuộc handler tự chạy |
| `SIGTSTP` | Yêu cầu dừng từ terminal, thường Ctrl+Z | Dừng | Có thể catch/ignore trong những điều kiện thích hợp |
| `SIGPIPE` | Ghi vào pipe/socket có điều kiện đầu đọc đã đóng | Thường kết thúc | Cần xử lý lỗi ghi và kiểm tra socket/pipe |
| `SIGALRM` | Timer kiểu alarm của tiến trình hết hạn | Thường kết thúc | Không nên dùng thay timeout API một cách tùy tiện |
| `SIGSEGV` | Truy cập bộ nhớ không hợp lệ, vi phạm bảo vệ bộ nhớ | Thường kết thúc và có thể tạo core dump | Không coi handler là cách tiếp tục chương trình bình thường |
| `SIGABRT` | Một lời gọi abort hoặc tình huống runtime tương ứng | Thường kết thúc và có thể tạo core dump | Thường dùng báo lỗi nghiêm trọng |
| `SIGUSR1`, `SIGUSR2` | Tín hiệu dành cho quy ước ứng dụng trên POSIX | Thường kết thúc nếu không thiết lập cách xử lý | **Không có ngữ nghĩa nghiệp vụ mặc định** |

Tên và hành vi cụ thể được định nghĩa theo **POSIX và nền tảng**. Không nên gắn cứng những số `SIGTERM=15` hoặc `SIGKILL=9` như một quy luật cho mọi OS: giá trị số là chi tiết triển khai, mặc dù các giá trị đó rất quen thuộc trên Linux. Dùng **tên tín hiệu** và API phù hợp khi viết code portable.

### 4.2. Ctrl+C và SIGINT

Trong một terminal POSIX ở chế độ điều khiển phổ biến, tổ hợp phím **Ctrl+C** được line discipline của terminal chuyển thành `SIGINT` gửi tới **foreground process group**, không nhất thiết chỉ tới một PID duy nhất.

Ví dụ một shell khởi động một pipeline:

~~~text
producer | transformer | consumer
~~~

Khi chúng thuộc foreground process group theo cách shell quản lý job control, tín hiệu từ terminal có thể được gửi tới **cả nhóm**. Vì vậy việc nhấn Ctrl+C có thể làm nhiều tiến trình trong pipeline cùng nhận yêu cầu ngắt.

Không khái quát điều này sang mọi terminal emulator, Windows console hoặc chương trình đã đổi terminal settings. Terminal handling và tín hiệu luôn phụ thuộc môi trường.

### 4.3. SIGTERM như một yêu cầu dừng có kiểm soát

Một quy ước vận hành phổ biến trên Unix-like là:

1. Người quản lý gửi `SIGTERM`.
2. Ứng dụng có handler đặt cờ **shutdown requested**.
3. Luồng xử lý chính ngừng nhận công việc mới.
4. Hoàn tất, checkpoint hoặc hủy an toàn công việc đang có.
5. Đóng tài nguyên và thoát theo mã trạng thái phù hợp.

Nhưng `SIGTERM` tự nó **không cung cấp deadline hay giao thức drain**. Deadline, retry, phương thức ack và hành động nếu không dừng là **chính sách của supervisor/ứng dụng**, cần được thiết kế riêng.

### 4.4. SIGKILL không phải SIGTERM “mạnh hơn nhưng có callback”

`SIGKILL` không thể bắt hoặc trì hoãn bằng signal mask trên POSIX. Sau khi kernel thực sự thực hiện việc chấm dứt:

- Handler `SIGTERM` của ứng dụng **không chạy thay cho SIGKILL**.
- `finally`, shutdown hooks và các hàm flush cấp ứng dụng không có cơ hội tiếp tục theo đường bình thường chỉ nhờ việc nhận SIGKILL.
- Kernel vẫn xử lý việc giải phóng **các tài nguyên do kernel quản lý** theo cơ chế kết thúc tiến trình.

Vì vậy `SIGKILL` là **biện pháp cuối cùng** khi cần buộc dừng, không phải tín hiệu dùng đầu tiên cho các dịch vụ cần giữ dữ liệu nhất quán.

### 4.5. SIGSTOP/SIGCONT khác kết thúc

Với `SIGSTOP`, process được dừng thực thi nhưng **không bị kết thúc**. Nó vẫn có thể đang nắm giữ file descriptors, sockets, vùng nhớ và một số dạng khóa/tài nguyên. Dừng một process đang giữ mutex hoặc đang làm coordinator có thể khiến các tiến trình/luồng khác **bị chờ**, chứ không “giải phóng” tài nguyên.

`SIGCONT` thường cho phép process đã dừng tiếp tục thực thi. Nó không phải “khởi động lại process từ đầu” và không tự làm hủy những thay đổi đã xảy ra trước lúc dừng.

### 4.6. SIGHUP: quy ước reload cần có hợp đồng

Nhiều daemon chọn `SIGHUP` làm tín hiệu **reload cấu hình**; nhưng đó là **quy ước do ứng dụng quyết định**. Một ứng dụng khác có thể dừng khi nhận `SIGHUP`, hoặc hoàn toàn không hỗ trợ reload.

Nếu hỗ trợ reload, chương trình nên quy định:

- File cấu hình được đọc lại khi nào?
- Nếu cấu hình mới sai, giữ bản cũ hay thoát?
- Có ảnh hưởng tới kết nối đang phục vụ không?
- Các thay đổi phải nhất quán và có thể rollback không?

Không nên dùng `SIGHUP` làm API “chắc chắn reload” đối với một dịch vụ chưa công bố hành vi này.

### 4.7. SIGPIPE và đường ống bị đóng

Ví dụ Unix:

~~~text
writer ─── pipe ─── reader
~~~

Khi reader đóng đầu đọc và writer tiếp tục ghi, hệ thống có thể tạo `SIGPIPE` cho writer theo quy tắc của giao diện ghi tương ứng. Nếu tín hiệu bị bỏ qua/bị chặn hoặc runtime xử lý khác, thao tác ghi có thể báo lỗi như `EPIPE`.

Không được giả định mọi lỗi ghi socket đều phát ra SIGPIPE trong mọi ngôn ngữ/hệ điều hành. Trên một số hệ thống, ứng dụng hoặc thư viện có thể dùng tùy chọn để tránh SIGPIPE và nhận lỗi trả về. **Kiểm tra lỗi I/O** vẫn là yêu cầu bắt buộc.

### 4.8. SIGSEGV và lỗi bộ nhớ

`SIGSEGV` thường liên quan tới truy cập bộ nhớ vi phạm quyền/bố trí hợp lệ. Cài một handler `SIGSEGV` để **in thông tin chẩn đoán tối thiểu theo cơ chế an toàn** có thể là một phần hệ thống crash reporting, nhưng **không nên tùy tiện quay lại code lỗi** để “tiếp tục chạy bình thường”.

Trạng thái dữ liệu có thể đã sai, stack có thể bị hỏng, các hàm thư viện có thể không ở trạng thái reentrant. Trên C/C++, nhiều lỗi memory safety cũng có thể gây **undefined behavior** trước khi một tín hiệu được quan sát; không phải mọi bug con trỏ đều được bảo vệ thành một SIGSEGV có thể xử lý.

## 5. Cách phát sinh, phân phối và đồng bộ tín hiệu

### 5.1. Những khái niệm khác nhau trong POSIX

Một mô hình:

~~~mermaid
flowchart TD
    A["Tín hiệu phát sinh (generated)"] --> B["Pending cho process/thread thích hợp"]
    B --> C{"Tín hiệu đang blocked ở thread có thể nhận?"}
    C -->|"Có"| D["Chờ được unmask hoặc xử lý theo quy tắc đặc biệt"]
    D --> C
    C -->|"Không"| E["Signal delivery"]
    E --> F{"Disposition"}
    F --> G["Default action"]
    F --> H["Ignored"]
    F --> I["Handler"]
    I --> J["Trở về điểm thực thi thích hợp"]
~~~

Các tín hiệu chuẩn và real-time có cách pending khác nhau; tín hiệu được tạo bởi lỗi đồng bộ có quy tắc đặc biệt. Sơ đồ không thay thế định nghĩa của tiêu chuẩn POSIX cho tất cả trường hợp.

### 5.2. Signal mask thuộc luồng; disposition gắn với tiến trình

Trong mô hình POSIX đa luồng:

- **Signal disposition** (default/ignore/handler) thường là thuộc tính **process-wide**.
- **Signal mask** là thuộc tính **per-thread**.
- Một tín hiệu gửi tới **process** có thể được phân phối cho **một thread đủ điều kiện** thay vì cả tất cả threads.
- Tín hiệu gửi tới một thread cụ thể hoặc lỗi đồng bộ có quy tắc hướng đích tương ứng.

Nếu viết ứng dụng nhiều thread, không nên suy “thread chính đặt handler thì chỉ thread chính sẽ nhận mọi tín hiệu” ở mức kernel. Ngược lại, Python runtime có chính sách thực thi Python-level handlers trong **main thread của main interpreter**; đây là quy tắc của Python, không phải POSIX áp đặt mọi C handler đều chạy ở main thread.

### 5.3. Chặn tín hiệu không giống bỏ qua tín hiệu

**Block** làm trì hoãn delivery của tín hiệu có thể chặn; tín hiệu có thể pending để xử lý sau. **Ignore** là disposition bỏ qua tín hiệu theo quy tắc hệ thống. Hai thao tác có hệ quả khác nhau.

Nếu code chặn `SIGTERM` và không bao giờ bỏ chặn hay xử lý có chủ đích, service có thể **không dừng được bằng quy trình thông thường**, khiến supervisor phải leo thang. Chặn tín hiệu chỉ nên là một phần của thiết kế đồng bộ rõ ràng.

### 5.4. Tín hiệu chuẩn có thể bị gộp

Giả sử process đang block `SIGUSR1`:

~~~text
sender gửi SIGUSR1
sender gửi SIGUSR1
sender gửi SIGUSR1
             |
             v
Process có thể chỉ có một trạng thái pending SIGUSR1 chuẩn
~~~

Khi bỏ chặn, handler **không được giả định** sẽ nhận đúng ba lần. Nếu mỗi sự kiện là một đơn vị công việc không thể mất, dùng một **queue có record riêng** và có cơ chế ack/retry khi cần.

### 5.5. Race condition khi chờ tín hiệu

Pseudocode sau trông hợp lý nhưng có một **cửa sổ race**:

~~~c
/* KHÔNG dùng như mẫu chờ tín hiệu đúng */
while (!stop_requested) {
    pause();
}
~~~

Nếu tín hiệu làm `stop_requested=1` đến **sau khi kiểm tra while nhưng trước khi gọi `pause()`**, chương trình có thể đi vào `pause()` dù đã có yêu cầu dừng, rồi **chờ mãi một tín hiệu khác**.

Trên POSIX, mô hình đúng thường là **block tín hiệu quan trọng trước**, đặt trạng thái, rồi dùng `sigsuspend` để **tạm thời thay mask và chờ một cách nguyên tử**; hoặc dùng `sigwait` theo thiết kế nhiều luồng. Ví dụ hoàn chỉnh sẽ có ở mục thực hành C.

### 5.6. EINTR và system call bị gián đoạn

Một tín hiệu có handler có thể khiến một số system call đang chờ kết thúc sớm với lỗi **`EINTR`**, tùy loại lời gọi, cờ `SA_RESTART` và hệ điều hành. Ứng dụng cần quy định liệu sẽ:

- Thử lại thao tác.
- Kiểm tra cờ shutdown trước khi thử lại.
- Hủy thao tác và báo lỗi.

Không nên tự động retry **mọi thao tác** khi nhận EINTR mà không xét deadline, side effects và trạng thái ứng dụng. Một số runtime/library tự retry một số lời gọi, nên mã cấp cao có thể quan sát hành vi khác ví dụ C trực tiếp.

### 5.7. SA_RESTART và giới hạn

`SA_RESTART` trong `sigaction` yêu cầu hệ điều hành **tự khởi động lại một số system calls bị tín hiệu gián đoạn** theo các quy tắc áp dụng. Nó **không bảo đảm mọi lời gọi blocking** đều được restart, và không phải cơ chế điều phối dừng dịch vụ.

Với một server cần shutdown, một system call bị restart liên tục có thể khiến main loop **không kiểm tra cờ dừng kịp thời** nếu thiết kế không có timeout/cơ chế wake-up. Sử dụng event loop, self-pipe, signal-aware wait hoặc timeout hợp lý giúp duy trì tính phản hồi.

### 5.8. Xử lý tín hiệu đồng bộ trên một thread chuyên trách

Một thiết kế đa luồng POSIX có thể:

1. Block các tín hiệu điều khiển được chọn **trước khi tạo worker threads** để chúng kế thừa mask thích hợp.
2. Tạo một thread chuyên trách dùng `sigwait` chờ đúng tập tín hiệu.
3. Khi `sigwait` trả về tín hiệu, thread điều phối gửi yêu cầu shutdown qua queue/event đồng bộ.
4. Các worker nhận sự kiện theo giao thức của ứng dụng.

Điểm mạnh: xử lý yêu cầu dừng trong **ngữ cảnh thread bình thường**, không phải async signal handler. Nhưng phải tuân đúng các quy tắc POSIX về mask và tập tín hiệu; không trộn tùy tiện `sigwait` với handler đang tranh nhận cùng tín hiệu.

### 5.9. signalfd là đặc thù Linux

Trên Linux, `signalfd` có thể biểu diễn những tín hiệu được quản lý qua **file descriptor**, phù hợp một số event loops dùng `epoll`. Cơ chế này **không phải API POSIX portable**, cần block đúng tín hiệu để tránh chúng được xử lý theo đường khác.

Không nên dạy `signalfd` như một cách sẽ chạy giống nhau trên macOS, FreeBSD và Windows. Khi chọn API, ghi rõ **nền tảng đích** là một phần của hợp đồng hệ điều hành.

## 6. Gửi tín hiệu và xác định đúng đối tượng

### 6.1. Tên tiện ích và system call

Trên POSIX, `kill(2)` là tên một system call **gửi tín hiệu**, không nhất thiết chấm dứt đối tượng. Nó có thể gửi tín hiệu như `SIGTERM`, `SIGCONT` hoặc `SIGUSR1` theo quy tắc quyền và đích.

Tiện ích shell `kill` thường là lệnh built-in hoặc chương trình riêng, có thể nhận cú pháp:

~~~sh
# Cú pháp minh họa: thay <PID> bằng PID đã xác minh.
kill -TERM <PID>
kill -INT <PID>
kill -KILL <PID>  # Chỉ cân nhắc khi không còn cách dừng an toàn.
~~~

Đây là **ví dụ để đọc cú pháp**, không phải lệnh cần chạy trong phiên làm việc này. Khi thao tác thật, phải xác minh mục tiêu; PID có thể đã đổi chủ vì tiến trình cũ chết và PID được tái sử dụng.

### 6.2. Gửi tín hiệu không đồng nghĩa thành công ở cấp nghiệp vụ

Thành công của lời gọi gửi tín hiệu chỉ có ý nghĩa **yêu cầu tín hiệu đã được chấp nhận theo API**, không có nghĩa service:

- Đã ngừng nhận request.
- Đã commit/rollback transaction.
- Đã giải phóng mọi khóa bên ngoài.
- Đã xóa mọi container con.
- Đã hoàn tất thu hồi tài nguyên.

Để xác nhận shutdown, cần một cơ chế quan sát như **process exit/wait**, trạng thái supervisor, kiểm tra cổng hoặc API health, và những kiểm chứng ứng dụng phù hợp.

### 6.3. Quyền gửi tín hiệu

Không phải tiến trình nào cũng được phép gửi tín hiệu tới tiến trình bất kỳ. POSIX/Linux kiểm tra **quyền/credentials**, có một số ngoại lệ/phần mở rộng đặc thù. Người dùng bình thường thường bị giới hạn trong những process mà họ có quyền điều khiển.

Việc công cụ báo **permission denied** khác với **process không tồn tại**. Một phép kiểm tra tồn tại bằng signal số 0 có thể phân biệt một số tình huống, nhưng **không khóa identity của PID** và không đảm bảo process vẫn còn sống đến hành động kế tiếp.

### 6.4. Process group và terminal job control

Một process group là tập tiến trình liên quan tới job control; một session có thể gồm các process groups. Cơ chế terminal có thể gửi một số tín hiệu tới **foreground process group**.

Khi một pipeline có nhiều tiến trình, việc gửi `SIGTERM` **chỉ tới PID cha** không luôn khiến mọi tiến trình con/cháu dừng. Những tiến trình đó có thể có process group hoặc session riêng, hoặc tự xử lý tín hiệu khác.

Một số API cho phép gửi tín hiệu tới **nhóm** theo định danh PGID. Cần đặc biệt cẩn trọng vì chọn sai nhóm có thể tác động tới **nhiều tiến trình không định dừng**. Bài học này không cung cấp lệnh nhóm để sao chép chạy trực tiếp; trước khi thao tác thật phải xác minh **process tree, PGID, session và quyền**.

### 6.5. PID reuse và kiểm tra sai mục tiêu

Một chuỗi thao tác nguy hiểm:

~~~text
T1: Công cụ tìm thấy process có PID = 1234.
T2: Process đó thoát, PID trở thành có thể tái sử dụng.
T3: Một process khác được cấp PID = 1234.
T4: Công cụ gửi tín hiệu tới "1234" theo thông tin cũ.
~~~

Nếu chỉ dùng một số PID không gắn với lifetime cụ thể, có thể gửi nhầm. Trên Linux, các giao diện **pidfd** hỗ trợ việc tham chiếu tới một process cụ thể an toàn hơn trước PID reuse trong những thao tác được hỗ trợ. Đây là API đặc thù Linux/phiên bản, không nên áp dụng như một khái niệm POSIX chung.

Một supervisor nên ưu tiên **process handle/wait API** mà nó trực tiếp sở hữu thay vì thu thập PID từ log rồi gửi tín hiệu rất lâu sau đó.

### 6.6. Gửi tín hiệu tới thread

POSIX có API thread-directed signal theo khả năng triển khai; trên môi trường POSIX threads có thể gặp `pthread_kill`. Điều này khác tín hiệu gửi tới toàn process, và cũng **không phải cách trực tiếp buộc thread thực hiện một callback tùy ý**.

Trong Python, `signal.pthread_kill` nếu có trên nền tảng thích hợp liên quan signal ở mức thread/kernel, nhưng callback Python-level vẫn tuân chính sách của interpreter; đừng dùng nó làm cơ chế bắt Python handler chạy trong một worker thread bất kỳ.

### 6.7. Trước khi dừng một service thật

Hãy kiểm tra:

- Có **đúng PID hoặc service instance** chưa?
- Service đang ở môi trường production, staging hay phát triển?
- Có **supervisor/system manager/orchestrator** nào cần gửi yêu cầu dừng qua API của nó thay vì trực tiếp tín hiệu không?
- Có **child processes** hoặc process group cần dừng theo thứ tự không?
- Có thể chuyển lưu lượng sang instance khác trước không?
- Deadline/grace period là bao lâu và cách kiểm tra đã dừng hoàn toàn?

Đây là quy tắc vận hành quan trọng: tín hiệu là công cụ điều khiển có thể tác động tới **tiến trình và dữ liệu thật**, không chỉ một lời gọi demo.

## 7. Kết thúc tiến trình và mã trạng thái thoát

### 7.1. Kết thúc bình thường, không bình thường và bị signal

Trong mô hình POSIX, một tiến trình có thể:

- **Thoát bình thường (normal exit):** `return` từ `main`, gọi `exit` hoặc cơ chế tương ứng của runtime.
- **Thoát nhanh theo API cấp thấp:** `_exit` hoặc `_Exit` trong ngữ cảnh phù hợp; bỏ qua những bước cleanup cấp cao của `exit`.
- **Bị chấm dứt do signal:** hành động mặc định hoặc tín hiệu không thể bắt, với lý do tín hiệu được lưu cho cơ chế wait.
- **Bị sự kiện hệ thống buộc dừng:** ví dụ OOM-killer; trên Linux, trường hợp này thường thể hiện như kết thúc do `SIGKILL` nhưng nguồn kích hoạt cần đọc log/counter phù hợp.

Không phải lúc nào ứng dụng cũng có thể in dòng “đang dọn dẹp” trước khi chết. Nếu kernel hoặc phần cứng dừng quá trình đột ngột, code ứng dụng **không thể tự tiếp tục để hoàn tất phần việc còn lại**.

### 7.2. Exit status nói gì?

Theo quy ước phần lớn công cụ POSIX:

- Trạng thái thoát **0** thường nghĩa là **thành công**.
- Trạng thái **khác 0** thường biểu thị lỗi, hoặc một kết quả đặc thù do ứng dụng quy định.
- Trường hợp chấm dứt do tín hiệu cần được phân biệt với **ứng dụng chủ động trả một mã**.

Một chương trình có thể quy ước các mã cụ thể, ví dụ 2 cho sai cách sử dụng, nhưng **không có một bản đồ số lỗi áp dụng cho mọi ứng dụng**. Khi dùng `exit(code)`, các byte thấp của status được truyền cho cơ chế chờ theo quy tắc POSIX; không nên tự do coi mọi số nguyên lớn hay âm đều được giữ nguyên ở shell.

### 7.3. Trạng thái chờ của process con là một cấu trúc thông tin

Trong C/POSIX, cha gọi `wait`/`waitpid` có thể nhận một **wait status**. Các macro giúp phân tích:

| Macro | Ý nghĩa |
| --- | --- |
| `WIFEXITED(status)` | Con đã kết thúc bình thường? |
| `WEXITSTATUS(status)` | Mã thoát khi `WIFEXITED` đúng |
| `WIFSIGNALED(status)` | Con bị kết thúc bởi signal? |
| `WTERMSIG(status)` | Tên/số tín hiệu đã làm con chấm dứt, khi `WIFSIGNALED` đúng |
| `WIFSTOPPED(status)` | Con đang ở trạng thái stopped được báo theo tùy chọn wait |
| `WSTOPSIG(status)` | Tín hiệu khiến con dừng, khi điều kiện stop đúng |
| `WIFCONTINUED(status)` | Con được báo tiếp tục chạy nếu môi trường/tùy chọn hỗ trợ |

**Không được** đọc `WEXITSTATUS` khi `WIFEXITED` không đúng. Một đứa con bị `SIGKILL` không phải đã “trả exit code 9”; theo mô hình wait nó bị **terminated by signal**, và shell/runtime có thể biến điều đó thành một mã hiển thị riêng.

### 7.4. Quy ước shell `128 + signal`

Trên nhiều shell Unix-like, khi một job bị chấm dứt do tín hiệu, `$?` thường thể hiện một giá trị như **128 + số signal** (ví dụ một trường hợp Linux `SIGTERM` số 15 thường cho 143). Nhưng:

- Đây là **quy ước trình bày ở tầng shell**, không phải `WEXITSTATUS` trực tiếp của một tiến trình đã gọi `exit(143)`.
- Giá trị số tín hiệu **không portable** giữa mọi nền tảng.
- Trong một số shell/điều kiện, ứng dụng có thể tự trả 143, tạo sự nhập nhằng nếu chỉ nhìn **một số exit code**.

Khi viết supervisor đáng tin, nên dùng những **API cung cấp lý do process chết** thay vì đoán từ `$?` một cách máy móc.

### 7.5. Ví dụ Python về mã thoát

~~~python
def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: program.py <input>")
        return 2

    # Giả định kiểm tra dữ liệu đã hợp lệ trong ví dụ.
    print(f"Processing {argv[1]}")
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv))
~~~

Đoạn này minh họa việc hàm `main` trả **mã thoát có chủ đích**, không minh họa tự gửi tín hiệu hay thực hiện xử lý file thật. Khi `SystemExit` được xử lý theo đường Python thông thường, chương trình có thể chạy một số cleanup của runtime; nó **không tương đương** với `SIGKILL`.

### 7.6. `exit` khác `_exit` trên POSIX

Trong C trên POSIX:

- `exit(status)`: kết thúc theo các bước cấp thư viện C, chạy những `atexit` handlers thích hợp và xử lý các stream theo hợp đồng thư viện.
- `_exit(status)` (hoặc `_Exit` theo môi trường): kết thúc process **không chạy các cleanup cấp cao như `atexit` và flush stream do `exit` thực hiện**.

`_exit` thường quan trọng trong **nhánh child sau `fork`** khi `exec` thất bại, tránh chạy lặp cleanup của parent hoặc code không an toàn sau fork trong chương trình đa luồng.

Trong Python, `os._exit` thoát ngay theo API cấp thấp, **không thực hiện cleanup bình thường của Python**. Đừng dùng nó như phương tiện dừng dịch vụ mặc định; cần hiểu vì sao phải bỏ qua các tầng cleanup trước khi sử dụng.

### 7.7. Uncaught exception và finally

Trong Python, khi một exception đi qua một `try` có `finally`, phần `finally` thường được chạy trong quá trình unwinding:

~~~python
def process_record() -> None:
    resource_open = True
    try:
        raise ValueError("Dữ liệu không hợp lệ")
    finally:
        if resource_open:
            print("Cleanup trong finally")
~~~

Tuy vậy `finally` **không phải cơ chế bảo đảm chạy khi process chết vì `SIGKILL`, mất nguồn hay lỗi máy**. Một exception cũng có thể xuất hiện bên trong cleanup, và có những trường hợp runtime dừng không theo đường unwinding bình thường.

### 7.8. Kết thúc process không đồng nghĩa mọi thread đã tự hoàn thành công việc

Khi một process chấm dứt, các thread còn lại trong process bị dừng theo cơ chế OS; chúng **không được bảo đảm** đã hoàn tất queue hoặc flush buffer riêng. Nếu service có nhiều worker thread, cần **quy trình phối hợp shutdown** trước khi main thread quyết định kết thúc process.

Một thread Python daemon hoặc một task chạy nền có thể bị cắt ngang trong lúc interpreter dừng theo chính sách của runtime. Không nên coi “main function đã return” là bằng chứng mọi công việc nền đã xử lý xong; cần **join/wait/ack** theo thiết kế.

## 8. Tiến trình con, SIGCHLD, zombie và orphan

### 8.1. Quan hệ cha – con

Trên POSIX, một process có thể tạo child process; trên Unix-like thường dùng mô hình **fork/exec**, mặc dù nhiều API hiện đại có thể dùng cơ chế tối ưu hoặc trừu tượng khác.

~~~text
Parent process
    |
    +---- Child A (đang chạy)
    |
    +---- Child B (kết thúc)
    |
    +---- Child C (đang chạy)
~~~

Cha có trách nhiệm xử lý trạng thái của các child được quản lý theo quy tắc hệ điều hành. Nếu child đã kết thúc nhưng cha không thu trạng thái trong môi trường cần wait, một entry **zombie** có thể còn lại.

### 8.2. Zombie không còn thực thi code

**Zombie process** là một tiến trình con đã kết thúc nhưng **trạng thái thoát chưa được thu**. Kernel đã giải phóng phần lớn tài nguyên thực thi thông thường, nhưng giữ thông tin tối thiểu như PID/status để cha có thể gọi `wait`.

Điểm khác với một process bị treo:

| Tính chất | Zombie | Process còn chạy nhưng treo/chờ |
| --- | --- | --- |
| Đang thực thi mã ứng dụng? | Không | Có thể đang chờ, có thể tiếp tục |
| Có cần gửi `SIGKILL` để kết thúc code? | Không; code đã kết thúc | Có thể cân nhắc theo quy trình |
| Có thể thu trạng thái qua `wait`? | Có nếu cha còn quyền/quan hệ phù hợp | Chỉ khi đã kết thúc hoặc có sự kiện wait khác |
| Cách xử lý cốt lõi | Cha/supervisor **reap** | Phân tích I/O/lock/CPU và chính sách dừng |

**Không gửi SIGKILL tới zombie rồi hy vọng nó thoát thêm lần nữa.** Nếu có nhiều zombie, cần điều tra tại sao cha không gọi wait hoặc cơ chế init/subreaper không thu những child đã được nhận nuôi.

### 8.3. SIGCHLD là thông báo, không phải thay thế wait

`SIGCHLD` thường được phát sinh khi child thay đổi trạng thái liên quan. Nhưng nó **không chứa đầy đủ lịch sử tất cả các child** theo nghĩa có thể dựa vào một handler gọi một lần cho mỗi child.

Một mẫu thường dùng là:

1. Khi nhận `SIGCHLD`, đặt cờ **cần thu child** hoặc thức dậy event loop.
2. Trong ngữ cảnh thích hợp, gọi `waitpid(-1, ..., WNOHANG)` trong vòng lặp để thu **tất cả child đã có trạng thái chờ**.
3. Dừng vòng lặp khi không còn child có thể thu ngay, hoặc xử lý tình huống `EINTR`/`ECHILD` phù hợp.

Vì signal chuẩn có thể bị **gộp**, một lần nhận `SIGCHLD` có thể tương ứng **nhiều child đã kết thúc**. Gọi wait đúng một lần rồi bỏ qua là cách dễ để lại zombie.

### 8.4. Orphan là process còn sống mất cha ban đầu

Một **orphan process** là process còn sống mà parent ban đầu đã kết thúc. Trên Linux và nhiều hệ Unix-like, orphan có thể được **reparent** sang một init process hoặc một process được chỉ định làm **subreaper** theo quy tắc của hệ điều hành.

**Orphan không đồng nghĩa zombie.** Một orphan có thể vẫn chạy bình thường. Nếu nó về sau kết thúc, tiến trình nhận nuôi thích hợp có thể thu trạng thái. Cơ chế và đối tượng nhận nuôi cần xét **PID namespace/container** và hệ điều hành cụ thể.

### 8.5. Process tree không tự bị giết theo cha

Trên POSIX, **cha chết không bảo đảm mọi child/grandchild cũng chết**. Những process con có thể tiếp tục, đổi parent và giữ sockets/file handles của chúng.

Trong một service cần dừng cả cây tiến trình, supervisor phải quyết định:

- Có khởi động child trong một **process group/session/job object** để điều khiển chung không?
- Child có giao thức shutdown riêng không?
- Ai chịu trách nhiệm chờ child và thu exit status?
- Có hạn chót dừng và fallback cho child bị kẹt không?

Khi không làm rõ, restart có thể để lại **worker mồ côi tiếp tục xử lý dữ liệu**, gây cập nhật trùng hoặc giữ cổng/tài nguyên ngoài ý muốn.

### 8.6. Ví dụ Python đợi child bằng subprocess

~~~python
import subprocess
import sys


def run_child() -> int:
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "print('child completed')",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert completed.stdout.strip() == "child completed"
    return completed.returncode


assert run_child() == 0
~~~

Đây là mã **người học có thể chạy trong môi trường Python bình thường**, không phải một process đã được khởi chạy trong lần biên soạn bài. `subprocess.run` chờ tiến trình con hoàn tất và thu trạng thái qua API runtime. Nếu child bị kết thúc do signal trên POSIX, thuộc tính `returncode` của `subprocess` có thể là **số âm bằng số signal**; trên Windows quy tắc khác.

### 8.7. `waitpid` và WNOHANG

`waitpid(pid, &status, 0)` thường chờ một child cụ thể kết thúc hoặc có sự kiện phù hợp; `waitpid(-1, &status, WNOHANG)` thường dùng để **poll** trạng thái child mà không chặn khi chưa có child sẵn sàng.

Giá trị trả về cần xử lý:

- **PID dương:** có một child có trạng thái đã được thu.
- **0:** với `WNOHANG`, chưa có child phù hợp đang có trạng thái chờ.
- **−1:** lỗi, ví dụ `ECHILD` nếu không có child phù hợp, `EINTR` nếu lời gọi bị ngắt trong điều kiện áp dụng.

Một hệ thống cần phân biệt **“không có child phù hợp để đợi”** với **“có child nhưng chưa kết thúc”**, và không được gọi wait từ nhiều nơi tranh nhau thu cùng trạng thái mà không có điều phối.

### 8.8. PID 1 trong container và trách nhiệm reap

Trên Linux, process PID 1 trong một **PID namespace** có vai trò đặc biệt: nó là init của namespace, có thể trở thành nơi nhận nuôi các orphan và cần có cơ chế thu child. Nếu một ứng dụng được chạy làm PID 1 trong container mà không xử lý/reap những child nó sở hữu/nhận nuôi, có thể tạo **zombie tích lũy**.

Nhiều môi trường container sử dụng **init wrapper** để chuyển tín hiệu và thu child. Nhưng cách vận hành phụ thuộc image, entrypoint, runtime và orchestrator; không được giả định mọi container đều có init wrapper hoặc mọi lệnh `docker run` sẽ tự giải quyết signal forwarding.

### 8.9. Ví dụ cha nhận tín hiệu không đủ dừng cả cây

~~~text
Supervisor
  |
  +-- Parent service  <--- nhận SIGTERM
         |
         +-- Worker A
         +-- Worker B
~~~

Nếu Parent service chỉ `exit(0)` ngay khi nhận `SIGTERM`, A/B có thể vẫn chạy và được reparent, trừ khi có chính sách/quan hệ hệ thống khác làm chúng dừng. Một shutdown có kiểm soát thường yêu cầu cha:

1. Ngừng tạo child mới.
2. Thông báo/điều phối dừng cho worker A/B.
3. Chờ các child theo deadline.
4. Reap và thu thập exit statuses.
5. Ghi nhận các child không dừng đúng hạn để supervisor xử lý.

## 9. Thu hồi tài nguyên: kernel làm gì và ứng dụng phải tự làm gì?

### 9.1. Những tài nguyên kernel có thể thu hồi khi process chết

Khi một process thực sự kết thúc, kernel thường xử lý các tài nguyên gắn với process theo mô hình OS:

- Không gian địa chỉ ảo và những mapping riêng của process.
- Các file descriptors/handles thuộc bảng của process.
- Các socket descriptors và trạng thái endpoint tương ứng khi không còn owner khác.
- Các thread và cấu trúc lập lịch của process.
- Những tham chiếu kernel tới file objects, memory objects và một số tài nguyên khác.

Tuy nhiên **đóng một file descriptor không đồng nghĩa xóa file**, và **process chết không đồng nghĩa tất cả tài nguyên hệ thống biến mất** nếu còn được giữ bởi process khác, kernel subsystem hoặc đối tượng có lifetime độc lập.

### 9.2. Vì sao đóng FD không xóa file?

Một **file descriptor** là một handle/trỏ tới tài nguyên kernel trong process. File trên filesystem là một đối tượng với tên và metadata, có lifetime khác với FD.

~~~text
Process A ─ FD 3 ─┐
                  ├── Open file description ── File data trên filesystem
Process B ─ FD 8 ─┘
~~~

Sơ đồ chỉ minh họa một trường hợp có **open file description được chia sẻ**, ví dụ sau fork hoặc duplication; hai lệnh open riêng có thể tạo hai open file descriptions khác nhau. Khi A chết, FD của A được đóng; B vẫn có thể tiếp tục dùng tài nguyên mà nó đang giữ.

Không có cơ chế chung “tên file bị xóa tự động khi process đóng FD cuối”, trừ khi ứng dụng đã áp dụng quy tắc xóa/unlink hoặc sử dụng loại đối tượng tạm có lifetime tương ứng.

### 9.3. File buffers và độ bền dữ liệu

Ứng dụng có thể có các lớp buffer:

~~~text
Ứng dụng tạo dữ liệu
    |
    v
Buffer trong thư viện/runtime
    |
    v
Kernel page cache / buffers
    |
    v
Thiết bị lưu trữ / filesystem
~~~

Các thao tác **flush** thư viện đẩy dữ liệu từ buffer user-space xuống kernel theo API, nhưng chưa chắc bảo đảm dữ liệu đã bền trên thiết bị. Các lời gọi như `fsync`/cơ chế transaction filesystem có vai trò riêng về durability, tùy hệ thống và loại storage.

Nếu process bị `SIGKILL` khi còn dữ liệu trong buffer user-space chưa được gửi tới kernel, những byte đó có thể **không bao giờ được ghi**. Ngay cả khi ứng dụng thoát bình thường và flush thành công, **mất điện** có thể đặt ra ràng buộc durability khác; phải hiểu hợp đồng của filesystem/storage.

### 9.4. Kernel không tự rollback mọi thay đổi nghiệp vụ

Một ứng dụng đang xử lý thanh toán có thể:

1. Gọi dịch vụ bên ngoài tạo lệnh thu tiền.
2. Cập nhật bảng đơn hàng.
3. Gửi thông báo cho người dùng.
4. Ghi trạng thái hoàn thành.

Nếu process chết giữa các bước, kernel thu hồi RAM/FD **không thể tự làm tất cả hành động ở dịch vụ ngoài biến mất**. Cần **transaction, idempotency key, retry có kiểm soát, cơ chế bù trừ hoặc workflow state machine**.

Đây là phân biệt quan trọng giữa **resource reclamation** và **business consistency**.

### 9.5. Database transaction khi kết nối bị đóng

Nếu một process chết và kết nối DB bị mất, database có thể phát hiện disconnect và xử lý transaction chưa commit theo quy tắc của DB. Nhiều hệ quản trị sẽ rollback transaction chưa commit, nhưng:

- Thời điểm phát hiện ngắt kết nối có thể bị trì hoãn.
- Một transaction đã **commit** không tự được rollback chỉ vì process client chết ngay sau đó.
- Client có thể không biết commit đã thành công hay chưa nếu mất kết nối ngay ở ranh giới commit.
- Tác dụng phụ bên ngoài DB (email, HTTP, queue) thường **không nằm cùng một transaction**.

Vì vậy khôi phục sau crash phải xem **durable state/transaction outcome**, không kết luận “process chết nên DB chắc chắn chưa thay đổi”.

### 9.6. Network socket và kết nối phía đối tác

Kernel đóng socket process khi thích hợp, nhưng peer ở mạng khác **không nhất thiết biết ngay lập tức**. TCP, proxy, load balancer và các giao thức ứng dụng có timeout/keepalive riêng. Kết nối có thể còn xuất hiện ở phía peer cho tới khi trạng thái mạng được phát hiện.

Muốn graceful shutdown của server, thường cần:

- Ngừng nhận **new connections/requests** ở tầng thích hợp.
- Đợi các request đang xử lý theo deadline.
- Đóng kết nối theo giao thức khi còn cơ hội.
- Cho load balancer/supervisor biết instance đang **draining/not ready** nếu hệ thống hỗ trợ.

Khi process bị kill đột ngột, không bảo đảm peer đã nhận một **thông báo đóng ứng dụng đẹp đẽ**.

### 9.7. Những thứ không tự được dọn vì không thuộc riêng process

| Loại tài nguyên hoặc tác dụng phụ | Kernel tự dọn hoàn toàn khi process chết? | Cần cơ chế gì? |
| --- | --- | --- |
| Bộ nhớ process riêng | Thông thường có, theo cơ chế OS | Không dựa vào callback cho tính đúng nghiệp vụ |
| FD mở chỉ thuộc process | Thông thường đóng khi kết thúc | Flush/commit trước nếu cần tính bền |
| File tạm có tên trên disk | **Không mặc định xóa** | Cleanup job, temp file policy, atomic rename |
| Bản ghi DB đã commit | **Không** | Transaction mới hoặc compensation nếu cần |
| Email đã gửi | **Không** | Idempotency, workflow/trạng thái gửi |
| Message đã publish | **Không** | Acknowledgment và retry semantics |
| Cloud resource đã tạo | **Không** | TTL/lease/reconciler/cleanup API |
| Process con còn sống | **Không bảo đảm** | Process group/job/supervisor, wait/reap |
| Lock trong process memory | Mất cùng process | Bảo vệ lại bằng transaction/distributed lock khi cần |
| Lock/lease ở dịch vụ ngoài | Tùy dịch vụ/lease | TTL, fencing token, release có kiểm soát |

Một tài nguyên có thể được kernel **thu hồi ở một tầng** nhưng vẫn để lại dấu vết hoặc nghĩa vụ ở tầng khác. Ví dụ socket descriptor được đóng không có nghĩa **request từ client đã hoàn tất**.

### 9.8. RAII, context manager và finally có giới hạn

Những công cụ như **RAII (C++)**, **`with`/context manager (Python)**, **`defer` (Go)** và **`finally`** giúp cleanup trên **đường điều khiển bình thường hoặc unwinding theo quy tắc ngôn ngữ**.

~~~python
from pathlib import Path


def write_report(path: Path, content: str) -> None:
    with path.open("w", encoding="utf-8") as stream:
        stream.write(content)
    # File đã được đóng khi ra khỏi with bình thường.
~~~

Context manager giúp gọi close khi rời block theo cơ chế của nó, nhưng **không bảo đảm dữ liệu được fsync**, không tạo atomic update của report, và không tự chạy nếu process bị SIGKILL/mất nguồn. Nếu report cần cập nhật **nguyên tử**, có thể dùng **file tạm cùng filesystem + flush/fsync theo chính sách + atomic rename khi OS/filesystem cho phép**, với chú ý riêng về durability của directory metadata.

### 9.9. Temporary files và cleanup có điều kiện

Nếu một chương trình ghi file tạm rồi crash trước khi xóa, file tạm có thể còn lại. Nên thiết kế:

1. Đặt file tạm trong thư mục riêng có chính sách/quyền phù hợp.
2. Dùng tên không xung đột và tránh race an ninh khi tạo file.
3. Có cơ chế dọn file bỏ dở theo **tuổi hoặc trạng thái job**.
4. Không xóa file của tiến trình khác chỉ dựa trên tên giống nhau.
5. Ghi metadata cần thiết để khôi phục hay hủy giao dịch.

Không được suy `finally: unlink(path)` luôn chạy nếu hệ thống bị mất điện.

## 10. Graceful shutdown: biến tín hiệu thành một giao thức dừng

### 10.1. Vì sao cần một trạng thái shutdown tường minh?

Một service có thể đang làm nhiều việc: nhận request, đọc từ message queue, thực hiện transaction, ghi log, lưu metrics và quản lý worker con. Nếu cứ nhận `SIGTERM` rồi lập tức gọi `exit`, chương trình có thể bỏ dở công việc ngay cả khi hoàn toàn có đủ thời gian để dừng an toàn.

Thay vì coi tín hiệu là hành động **“dừng ngay”**, hãy coi nó là một **sự kiện yêu cầu đổi trạng thái**:

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> RUNNING: Khởi tạo xong
    RUNNING --> DRAINING: Yêu cầu shutdown
    DRAINING --> STOPPING: Không còn việc đang phục vụ hoặc hết deadline
    STOPPING --> EXITED: Cleanup và thu child xong
    DRAINING --> FAILED: Không thể giữ bất biến
    STOPPING --> FAILED: Cleanup thất bại
    FAILED --> EXITED: Kết thúc với trạng thái lỗi
    EXITED --> [*]
~~~

Ở đây **RUNNING/DRAINING/STOPPING** là trạng thái của **ứng dụng**, không phải các trạng thái kernel process tiêu chuẩn. Có thể đặt tên khác, nhưng nên quy định rõ quyền và hành vi trong mỗi trạng thái.

### 10.2. Các bước shutdown điển hình của HTTP server

1. **Nhận thông báo dừng** từ signal handler/supervisor.
2. **Chuyển readiness sang not ready** hoặc thông báo load balancer ngừng gửi lưu lượng mới theo giao thức hệ thống.
3. **Ngừng tiếp nhận yêu cầu mới** và quyết định xử lý các keep-alive connections.
4. **Drain**: hoàn thành những request đang xử lý trong ngân sách thời gian.
5. **Ngừng background jobs**, checkpoint hoặc trả việc chưa hoàn tất về queue nếu giao thức cho phép.
6. **Commit/rollback** các transaction theo kết quả thực tế; không để trạng thái nửa vời.
7. **Flush/close** log, buffers, sockets, file handles và kết nối dịch vụ.
8. **Dừng và wait/reap child processes** do service sở hữu.
9. **Thoát** với trạng thái thích hợp và cho supervisor thấy kết quả.

Thứ tự có thể thay đổi theo ứng dụng. Ví dụ, cần ngừng nhận việc từ queue **trước** khi chờ các job dở dang; nhưng đôi khi cần giữ một kết nối quản trị đến bước cuối để báo trạng thái.

### 10.3. Điểm ngắt an toàn và bất biến nghiệp vụ

Không phải mọi dòng code đều là điểm dừng an toàn. Xét giao dịch:

~~~text
Đọc đơn hàng
  → kiểm tra tồn kho
  → trừ tồn kho
  → ghi trạng thái thanh toán
  → commit
~~~

Nếu bị yêu cầu dừng giữa bước trừ hàng và commit, chương trình cần bảo đảm **giao dịch được commit đầy đủ hoặc rollback** theo quy tắc DB. Nó không thể chỉ chọn “đã nhận SIGTERM, bỏ luôn các bước còn lại” mà coi hệ thống nhất quán.

Ngược lại, một vòng xử lý các file độc lập có thể đặt **điểm checkpoint sau từng file**; khi shutdown, dừng nhận file mới và để file đang xử lý hoàn tất, hoặc ghi trạng thái có thể retry.

### 10.4. Deadline làm graceful shutdown có giới hạn

Một quy trình dừng có kiểm soát không thể luôn chờ vô hạn. Supervisor có thể áp dụng:

- **Grace period** \(G\): khoảng thời gian cho phép ứng dụng tự dừng.
- **Per-request/worker deadline**: thời gian tối đa chờ mỗi hoạt động.
- **Escalation policy**: khi hết hạn, supervisor có thể kết thúc cưỡng bức tiến trình theo khả năng nền tảng.

Ví dụ một kế hoạch **giả định**:

~~~text
t = 0s:   SIGTERM / yêu cầu dừng
t = 1s:   dừng nhận request mới, chuyển not-ready
t = 2-15s: drain các request còn lại
t = 16s:  ghi checkpoint, đóng kết nối và logs
t = 20s:  supervisor đánh giá đã thoát chưa
t > 20s:  nếu không thoát, chính sách escalation có thể áp dụng
~~~

Đây là **lịch minh họa**, không phải thời gian mặc định của Kubernetes, Docker hoặc systemd. Grace period thật phụ thuộc cấu hình và công cụ giám sát.

### 10.5. Tín hiệu lặp lại khi đang shutdown

Ứng dụng nên quy định điều gì xảy ra nếu nhận `SIGTERM` lần thứ hai:

- **Idempotent:** nếu đã ở DRAINING, không khởi tạo lại một tiến trình shutdown khác.
- Có thể ghi nhận yêu cầu mới để **rút ngắn deadline** nếu hệ thống quy định.
- Không khởi chạy hai luồng cleanup đồng thời trên cùng tài nguyên.
- Không coi mọi signal liên tiếp như những nhiệm vụ độc lập cần xử lý từng lần.

Đây là một **state machine**, không phải “mỗi lần nhận signal thì gọi close mọi thứ từ đầu”.

### 10.6. Thông báo dừng và thực thi cleanup phải tách nhau

Mẫu nên ưu tiên:

~~~text
Signal handler
      |
      v
Đặt cờ / gửi sự kiện shutdown tối giản
      |
      v
Main loop hoặc supervisor thread phát hiện
      |
      v
Chuyển RUNNING → DRAINING → STOPPING
      |
      v
Cleanup trong ngữ cảnh bình thường, với timeout và lỗi rõ
~~~

Nếu handler cấp thấp lập tức gọi những hàm **malloc, printf, logging, lock mutex, gọi HTTP hoặc đóng DB**, nó có thể ngắt đúng lúc thư viện ấy đang ở giữa một thao tác khác và tự khóa chết. Đây là lý do phải hiểu **async-signal-safety**.

### 10.7. Đóng kênh nhận việc trước khi drain

Với worker đọc từ queue:

~~~text
RUNNING:
  nhận message A, B, C...

SIGTERM:
  ngừng consume message mới
  xử lý hoặc checkpoint message đang có
  chỉ ACK khi kết quả đã bền theo hợp đồng
  đóng consumer
  thoát
~~~

Nếu ACK message **trước** khi kết quả ghi bền rồi process bị kill, message có thể bị **mất tác dụng xử lý**. Nếu kết quả đã ghi nhưng process chết **trước ACK**, message có thể được giao lại và gây **xử lý trùng**. Do đó cần **idempotency, transaction hoặc cơ chế deduplication** tương ứng; signal chỉ là sự kiện dừng, không tạo bảo đảm exactly-once.

### 10.8. Graceful shutdown không thể thay chiến lược phục hồi crash

Một process có thể chết vì `SIGKILL`, OOM hoặc mất điện mà **không có tín hiệu graceful xử lý được**. Vì vậy một hệ thống đáng tin cần:

1. **Dữ liệu bền** tại những checkpoint/giao dịch rõ.
2. **Thao tác idempotent** hoặc cách nhận biết công việc đã thực hiện.
3. **Retry có giới hạn** và phân loại lỗi.
4. **Lease/timeout** để tài nguyên ngoài không bị giữ vô hạn.
5. **Reconciliation** để sửa trạng thái không đồng nhất sau crash.

Graceful shutdown giảm nguy cơ và cải thiện trải nghiệm vận hành, nhưng **tính đúng sau crash phải được thiết kế độc lập**.

## 11. Ví dụ Python: yêu cầu dừng bằng SIGTERM/SIGINT

### 11.1. Mục đích và ranh giới môi trường

Ví dụ này minh họa một **worker đơn giản, đơn luồng** chạy trên môi trường Python có hỗ trợ `SIGTERM` và `SIGINT` theo kiểu POSIX thông dụng. Nó **không gửi tín hiệu tới bất kỳ PID nào**; người học có thể chạy chương trình của riêng mình trong môi trường thử nghiệm riêng và dừng bằng cơ chế phù hợp của nền tảng.

Thiết kế:

- Handler chỉ **ghi nhận yêu cầu shutdown**.
- Main loop **đọc cờ** và quyết định khi nào ngừng làm việc.
- `finally` dọn tài nguyên theo đường thoát bình thường.
- Không dùng `SIGKILL` để thử graceful cleanup.
- Có bước giới hạn số lần lặp để ví dụ chạy xong nếu không có tín hiệu, tránh chương trình vô hạn không cần thiết.

### 11.2. Mã hoàn chỉnh ở mức minh họa

~~~python
import signal
import time
from dataclasses import dataclass


@dataclass
class State:
    shutdown_requested: bool = False
    processed: int = 0


def run_worker(max_items: int = 10) -> State:
    """Mô phỏng xử lý công việc; không tạo child hoặc network thật."""
    state = State()

    def request_shutdown(signum, frame) -> None:
        # Giữ handler tối giản; không làm cleanup hoặc I/O ở đây.
        state.shutdown_requested = True

    previous_term = signal.signal(signal.SIGTERM, request_shutdown)
    previous_int = signal.signal(signal.SIGINT, request_shutdown)

    try:
        while state.processed < max_items:
            if state.shutdown_requested:
                break

            # Một đơn vị công việc mô phỏng, có giới hạn thời gian.
            time.sleep(0.1)
            state.processed += 1

        return state
    finally:
        # Đây là ngữ cảnh Python bình thường, không phải C signal handler.
        # Đặt logic đóng file/queue/transaction thực tế tại đây nếu có.
        signal.signal(signal.SIGINT, previous_int)
        signal.signal(signal.SIGTERM, previous_term)


if __name__ == "__main__":
    final_state = run_worker()
    print(
        "Processed:", final_state.processed,
        "Shutdown requested:", final_state.shutdown_requested
    )
~~~

**Cảnh báo triển khai:** `signal.signal(...)` trong Python phải được thực hiện ở **main thread của main interpreter** theo quy tắc của Python hiện hành. Nếu `run_worker` được gọi từ một thread khác, việc đăng ký handler có thể gây lỗi. Ví dụ này giả định gọi từ main thread.

### 11.3. Vì sao chỉ đặt cờ?

Khi `request_shutdown` được gọi, nó chỉ đổi trạng thái một object đơn giản. **Không mở file, không gọi HTTP, không ghi DB, không join thread** trong callback này. Main loop nhận trách nhiệm dừng tại **ranh giới an toàn giữa hai đơn vị công việc**.

Mẫu thực tế có thể dùng `threading.Event` hoặc cơ chế wake-up cho event loop, nhưng phải theo contract của runtime. Việc Python-level callback được thực hiện ở main thread không biến nó thành nơi phù hợp để **block hàng chục giây**.

### 11.4. Giới hạn của ví dụ

Ví dụ trên không giải quyết mọi tình huống:

- Nếu code đang chạy một C extension blocking lâu mà không quay về điểm xử lý signal Python, callback có thể bị **trì hoãn**.
- Nếu thao tác `time.sleep` hoặc system call khác bị signal ngắt, runtime có thể tự xử lý/retry theo quy tắc của nó.
- Nếu shutdown yêu cầu **đánh thức ngay** một vòng chờ socket vô hạn, cờ đơn thuần có thể chưa đủ; cần self-pipe, socket wakeup, event loop signal handlers hoặc timeout thích hợp.
- Nếu worker cần xử lý transaction dài hơn một bước, cần đặt **checkpoint** để dừng an toàn.
- Nếu nhận `SIGKILL`, `finally` của Python **không chạy vì signal ấy**.

Điều cần học là **kiến trúc phân tách handler và luồng xử lý**, không phải dùng y nguyên worker giả lập này làm daemon sản xuất.

### 11.5. Xử lý KeyboardInterrupt theo đường Python khác handler tự cài

Khi một chương trình Python thông thường chạy mà **không ghi đè** handler SIGINT, Ctrl+C thường làm Python tạo `KeyboardInterrupt` trong main thread. Có thể dùng:

~~~python
def work() -> None:
    try:
        while True:
            perform_one_unit_of_work()
    except KeyboardInterrupt:
        request_shutdown_in_application()
    finally:
        cleanup_resources()
~~~

Các tên `perform_one_unit_of_work`, `request_shutdown_in_application` và `cleanup_resources` ở đây là **pseudocode** chưa được định nghĩa. Nó minh họa nơi code cần tham gia shutdown. Với handler SIGINT đã được tự cài để chỉ đặt cờ, **không nên kỳ vọng đồng thời có KeyboardInterrupt mặc định**.

### 11.6. Python atexit và giới hạn khi bị tín hiệu

Module `atexit` cho phép đăng ký callback khi Python **kết thúc bình thường theo các điều kiện của interpreter**. Nhưng `atexit` không chạy đáng tin khi process bị:

- `SIGKILL`.
- Một tín hiệu gây kết thúc không được Python xử lý theo đường shutdown bình thường.
- `os._exit`.
- Crash fatal hoặc mất điện.

Vì vậy dùng `atexit` cho **dọn tài nguyên tiện ích** có thể hợp lý, nhưng không phải cơ chế duy nhất để bảo đảm **giao dịch tài chính, queue acknowledgment hoặc dữ liệu bền**.

### 11.7. Một ví dụ dùng context manager để đóng file

~~~python
from pathlib import Path
from typing import Iterable


def write_all_lines(path: Path, lines: Iterable[str]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for line in lines:
            stream.write(line)
    # Ra khỏi with bình thường: stream được đóng.
~~~

Đoạn code an toàn hơn việc quên close trên đường exception thông thường. Nhưng khi process đột ngột bị kill giữa vòng, file có thể **bị ghi một phần**. Nếu cần bảo đảm người đọc chỉ thấy bản hoàn chỉnh, phải thiết kế **atomic replace, transaction hoặc versioned output**, không chỉ dựa vào `with`.

## 12. Ví dụ POSIX C: sigaction và chờ tín hiệu không có race

### 12.1. Vì sao dùng sigaction thay vì signal?

Trên môi trường POSIX, `sigaction` cung cấp một giao diện rõ hơn để đăng ký handler, chỉ định mask trong khi handler chạy và chọn những cờ như `SA_RESTART`. API C cổ điển `signal()` có những khác biệt lịch sử giữa hệ thống và không phải lựa chọn tốt để giải thích chi tiết hành vi POSIX hiện đại.

Ví dụ sau dùng:

- `sigaction` để đăng ký handler cho `SIGTERM` và `SIGINT`.
- `volatile sig_atomic_t` để truyền trạng thái **rất nhỏ** từ handler.
- `sigprocmask` để tạm block hai tín hiệu khi kiểm tra cờ.
- `sigsuspend` để **bỏ chặn tạm thời và chờ nguyên tử**, tránh race giữa kiểm tra và ngủ.

Nó là **chương trình đơn luồng POSIX minh họa**; không có network/DB/thread pool thật, không phải một daemon production hoàn chỉnh.

### 12.2. Mã C tự chứa

~~~c
/* File: graceful_posix.c — POSIX, single-thread example. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static volatile sig_atomic_t stop_requested = 0;

static void on_stop_signal(int signum) {
    (void)signum;
    /* Không printf(), malloc(), khóa mutex hay gọi DB ở đây. */
    stop_requested = 1;
}

int main(void) {
    sigset_t blocked, previous_mask, wait_mask;
    struct sigaction sa;

    if (sigemptyset(&blocked) == -1 ||
        sigaddset(&blocked, SIGTERM) == -1 ||
        sigaddset(&blocked, SIGINT) == -1) {
        perror("prepare signal set");
        return 1;
    }

    /* Block trước khi cấu hình và kiểm tra trạng thái. */
    if (sigprocmask(SIG_BLOCK, &blocked, &previous_mask) == -1) {
        perror("sigprocmask");
        return 1;
    }

    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on_stop_signal;
    if (sigemptyset(&sa.sa_mask) == -1) {
        perror("sigemptyset");
        return 1;
    }
    sa.sa_flags = 0;
    if (sigaction(SIGTERM, &sa, NULL) == -1 ||
        sigaction(SIGINT, &sa, NULL) == -1) {
        perror("sigaction");
        return 1;
    }

    /* Tạm bỏ block TERM/INT khi sigsuspend chờ. */
    wait_mask = previous_mask;
    if (sigdelset(&wait_mask, SIGTERM) == -1 ||
        sigdelset(&wait_mask, SIGINT) == -1) {
        perror("sigdelset");
        return 1;
    }

    while (!stop_requested) {
        if (sigsuspend(&wait_mask) == -1 && errno != EINTR) {
            perror("sigsuspend");
            return 1;
        }
    }

    /* Bước cleanup chạy ngoài signal handler. */
    puts("Stop requested; normal cleanup goes here.");
    if (sigprocmask(SIG_SETMASK, &previous_mask, NULL) == -1) {
        perror("restore signal mask");
        return 1;
    }
    return 0;
}
~~~

Đoạn code này minh họa **cơ chế chờ**; phần cleanup là một dòng `puts` giả lập. Việc chờ signal không tạo sẵn một server có khả năng phục vụ request song song. Trong ứng dụng thật, main loop cần phối hợp **event loop, worker threads, timers và các điểm ngắt an toàn**.

### 12.3. Vì sao tránh được race với pause?

Giữa bước kiểm tra `stop_requested` và `sigsuspend(&wait_mask)`, hai tín hiệu đã bị **block** ở thread đơn luồng này, nên tín hiệu phát sinh có thể pending mà **chưa chạy handler**. Khi `sigsuspend` **thay mask và đi vào trạng thái chờ như một thao tác nguyên tử**, tín hiệu pending đủ điều kiện được phân phối, handler đặt cờ và `sigsuspend` quay về. Vòng lặp nhìn thấy cờ.

Nếu dùng `pause()` khi tín hiệu không bị block, có thể xuất hiện một khoảng giữa **đọc cờ** và **bắt đầu chờ** khiến tín hiệu đã được xử lý trước khi `pause` chạy.

### 12.4. `sig_atomic_t` và `volatile` làm được gì?

Trong mô hình handler C, một biến `volatile sig_atomic_t` là phương tiện phù hợp để truyền **một cờ nhỏ** giữa ngữ cảnh handler và dòng thực thi đang bị gián đoạn. Nhưng:

- Nó không phải thay thế đầy đủ cho **mutex hoặc C atomics trong thiết kế đa thread**.
- Nó không tự bảo đảm tính nguyên tử cho một **giao dịch nhiều trường**.
- `volatile` không có nghĩa là memory barrier tổng quát, và không giải quyết race của mọi shared memory.
- Đặt cờ không có nghĩa tất cả I/O blocking đã tự thức dậy.

Với chương trình đa luồng, nên áp dụng một mô hình nhất quán như **block signals ở các threads + signal waiter thread**, kèm synchronization của chính runtime/ngôn ngữ.

### 12.5. Async-signal-safe: những thao tác nào cần tránh?

Trong signal handler C/POSIX, các thao tác không bảo đảm async-signal-safe có thể gây deadlock hoặc trạng thái lỗi nếu ngắt một thao tác thư viện đang chạy. Những ví dụ không nên làm trong handler:

~~~c
/* PSEUDOCODE KHÔNG AN TOÀN trong async signal handler: */
/* printf("Stopping..."); */
/* malloc(4096); */
/* pthread_mutex_lock(&global_lock); */
/* update_database(); */
/* flush_application_logs(); */
~~~

Một số system calls như `write(2)` được POSIX định nghĩa async-signal-safe trong phạm vi và điều kiện nhất định, nên một handler cấp thấp có thể ghi **một byte tới self-pipe đã chuẩn bị trước** để đánh thức event loop. Nhưng ngay cả khi dùng `write`, cần xét pipe đầy, lỗi `EAGAIN`, `errno` và cách đóng pipe. Với bài nhập môn, **chỉ đặt cờ** là mẫu dễ suy luận hơn.

### 12.6. Cần restore signal mask và xử lý lỗi

Mã ví dụ khôi phục mask cũ ở đường thành công. Trong ứng dụng hoàn chỉnh, nếu bất kỳ bước thiết lập nào thất bại **sau khi đã block signals**, cần có nhánh cleanup phù hợp và khôi phục những trạng thái đã thay đổi khi cần tiếp tục chạy hoặc trả lỗi trong tiến trình dài sống.

Ví dụ trên chủ động kết thúc process với mã lỗi nếu setup thất bại, nên không làm đầy đủ việc phục hồi trạng thái handler/mask trên mọi nhánh lỗi. Đây là **giới hạn được công bố**, không phải mẫu library function có thể gọi lại an toàn nhiều lần trong process.

### 12.7. Có thể triển khai cùng ý tưởng với sigwait

Ở chương trình nhiều thread, một lựa chọn khác là block SIGTERM/SIGINT trong các worker, rồi dùng một thread gọi `sigwait` để nhận chúng đồng bộ:

~~~text
Main thread:
  block TERM, INT
  create worker threads (masks được kế thừa theo quy tắc POSIX)
  create signal-waiter thread

Signal-waiter:
  wait bằng sigwait
  gửi yêu cầu STOP tới coordinator qua thread-safe queue

Coordinator:
  chuyển trạng thái RUNNING → DRAINING
  stop/join worker trong deadline
  cleanup và exit
~~~

Đây là **sơ đồ thuật toán**, không phải C code hoàn chỉnh. Việc chọn các signal cụ thể và mask trước khi tạo thread là điều kiện quan trọng; nếu một worker vô tình unmask tín hiệu, nó có thể nhận signal theo cách khác với thiết kế.

## 13. Cha điều khiển con: terminate → wait → kill nếu hết hạn

### 13.1. Ba pha của việc dừng child

Một process cha có thể quản lý child với một chính sách:

1. **Request graceful stop** bằng API phù hợp.
2. **Wait** với deadline đủ cho child cleanup.
3. Nếu quá hạn, **force termination** theo nền tảng, sau đó **wait/reap** để không để child zombie.

Quan trọng: **send signal không thay thế wait**. Cha vẫn cần xác nhận child đã kết thúc và thu trạng thái. Một child có thể tự thoát trong khi cha đang chuẩn bị gửi tín hiệu; đó là một **race cần xử lý**.

### 13.2. Ví dụ Python subprocess

~~~python
import subprocess


def stop_child(
    child: subprocess.Popen,
    graceful_seconds: float = 3.0,
    forced_wait_seconds: float = 2.0,
) -> int:
    """Dừng child do caller đã tạo và quản lý.

    POSIX: terminate thường gửi SIGTERM, kill thường gửi SIGKILL.
    Windows: hai API có ngữ nghĩa nền tảng khác POSIX.
    """
    if graceful_seconds < 0 or forced_wait_seconds < 0:
        raise ValueError("Timeout không được âm")

    if child.poll() is not None:
        return child.returncode

    try:
        child.terminate()
    except ProcessLookupError:
        # Child có thể vừa kết thúc trong khoảng race.
        pass

    try:
        return child.wait(timeout=graceful_seconds)
    except subprocess.TimeoutExpired:
        child.kill()
        # Nếu timeout vẫn xảy ra ở đây, caller/supervisor phải
        # xử lý và không được giả vờ đã thu child thành công.
        return child.wait(timeout=forced_wait_seconds)
~~~

Ví dụ này **không tạo child và không dừng bất kỳ process thật nào**. Nó là hàm được minh họa cho một đối tượng `subprocess.Popen` do caller đã sở hữu. Không tự gắn hàm này với PID tìm thấy ngẫu nhiên trong hệ thống.

### 13.3. Giới hạn của code trên

- `child.terminate()` trên POSIX thường gửi `SIGTERM`; trên Windows `terminate()` sử dụng **TerminateProcess** theo Python API, không có cùng semantics với SIGTERM handler POSIX.
- `child.kill()` trên POSIX thường gửi `SIGKILL`; trên Windows `kill()` cũng dựa trên cơ chế terminate theo API.
- Nếu child **không thể thoát** theo cơ chế/kernel hiện tại trong deadline buộc dừng, `wait` có thể tiếp tục timeout; không nên tuyên bố đã dọn sạch.
- Hàm chỉ điều khiển **một child trực tiếp**; không tự xử lý toàn bộ process tree.
- Một chương trình sản xuất phải quy định **đọc/đóng stdout/stderr pipes** để không bị deadlock nếu child ghi dữ liệu vượt buffer.

Nếu parent tạo subprocess với `stdout=PIPE`/`stderr=PIPE` và không đọc trong lúc child ghi nhiều dữ liệu, child có thể bị **block khi pipe đầy**, làm nó không bao giờ đến điểm shutdown như dự đoán. Có thể dùng `communicate`, async stream reading hoặc file redirection theo nhu cầu.

### 13.4. Đọc exit reason thay vì đoán

Trên Python/POSIX, `Popen.returncode` âm thường chỉ child bị kết thúc do signal tương ứng, còn giá trị không âm là mã thoát theo giao diện. Nhưng khi cần xác định **ai đã gửi tín hiệu** hoặc tại sao kernel kill process, `returncode` **không đủ**. Cần kết hợp log kernel, supervisor, audit events, OOM metrics và trạng thái ứng dụng.

Ví dụ một exit do `SIGKILL` có thể đến từ **operator, supervisor, OOM killer hoặc nguồn khác** theo điều kiện hệ thống. Không tự ghi log “OOM” chỉ vì thấy signal KILL.

### 13.5. Đợi child và thu trạng thái trong C

~~~c
/* Trích đoạn POSIX: reaper chạy ngoài async signal handler. */
#include <errno.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>

static void reap_available_children(void) {
    for (;;) {
        int status = 0;
        pid_t pid = waitpid(-1, &status, WNOHANG);

        if (pid > 0) {
            if (WIFEXITED(status)) {
                printf("child %ld exit code %d\n",
                       (long)pid, WEXITSTATUS(status));
            } else if (WIFSIGNALED(status)) {
                printf("child %ld signal %d\n",
                       (long)pid, WTERMSIG(status));
            }
            continue;  /* Có thể còn child khác đã thoát. */
        }
        if (pid == 0) {
            break;     /* Có child nhưng chưa có trạng thái chờ. */
        }
        if (errno == EINTR) {
            continue;
        }
        if (errno != ECHILD) {
            perror("waitpid");
        }
        break;         /* Không còn child phù hợp hoặc có lỗi. */
    }
}
~~~

Đây là **helper minh họa**, không phải chương trình C hoàn chỉnh có `main`. Nó có thể được gọi từ event loop hoặc một nơi **không phải async-signal handler** khi có dấu hiệu child thay đổi trạng thái. Trên một hệ đa luồng, phải phối hợp nơi gọi wait để tránh hai thành phần **cùng tranh thu trạng thái một child**.

### 13.6. Tại sao while waitpid chứ không if?

Nếu ba child kết thúc gần nhau khi `SIGCHLD` đang bị block, kernel có thể chỉ để lại **một trạng thái pending SIGCHLD chuẩn**. Sau khi nhận signal, gọi `waitpid` chỉ một lần có thể thu một child và để hai child thành zombie.

Vòng lặp `waitpid(-1, ..., WNOHANG)` tiếp tục thu **tất cả trạng thái đã sẵn sàng**, sau đó mới quay lại event loop. Khi không có child nào sẵn sàng, nó không chờ blocking vì đã dùng `WNOHANG`.

### 13.7. Supervisor có thể cần điều phối nhiều pha

~~~mermaid
flowchart TD
    A["Supervisor quyết định shutdown"] --> B["Yêu cầu child dừng"]
    B --> C{"Child đã thoát trong grace period?"}
    C -->|"Có"| D["wait/reap và ghi exit status"]
    C -->|"Không"| E["Force-kill theo chính sách"]
    E --> F{"Đã được kernel chấm dứt và có thể reap?"}
    F -->|"Có"| D
    F -->|"Chưa"| G["Báo lỗi/tiếp tục theo dõi; không tuyên bố hoàn tất"]
~~~

Đây là luồng điều khiển khái niệm. Supervisor thực tế phải xử lý **PID reuse, child tree, stdout/stderr, tín hiệu có thể bị ignore và lỗi khi gửi tín hiệu**, đồng thời tránh giết nhầm process khác.

## 14. Nhiều thread, event loop và race condition khi shutdown

### 14.1. Process có nhiều thread cùng thấy yêu cầu shutdown như thế nào?

Một service có thể có:

~~~text
Process
  ├─ Main/coordinator thread
  ├─ Network I/O thread
  ├─ Worker 1
  ├─ Worker 2
  └─ Metrics/logging thread
~~~

Chỉ đặt biến `shutdown_requested=True` trong một handler không tự bảo đảm **mọi thread nhìn thấy giá trị mới đúng lúc** trong mọi ngôn ngữ. Quy tắc visibility và synchronization chịu ảnh hưởng của **memory model**. Một cách phổ biến là coordinator dùng **atomic flag hoặc event primitive**, rồi thông báo tới các worker qua cơ chế đồng bộ.

Ngữ nghĩa POSIX signal delivery và synchronization giữa threads là **hai vấn đề riêng**. Có một thread nhận tín hiệu đúng chưa đủ để worker khác ngừng sử dụng tài nguyên chia sẻ an toàn.

### 14.2. Mô hình coordinator với worker queue

~~~mermaid
flowchart TD
    A["SIGTERM tới process"] --> B["Signal-waiter / handler nhẹ"]
    B --> C["Coordinator nhận shutdown request"]
    C --> D["Ngừng nhận job từ bên ngoài"]
    D --> E["Gửi stop tokens / đóng queue theo contract"]
    E --> F["Workers hoàn tất hoặc checkpoint job"]
    F --> G["Join workers theo deadline"]
    G --> H["Flush logs/metrics, close connections"]
    H --> I["Exit process"]
~~~

Hợp đồng quan trọng:

- Không thêm job mới **sau khi chuyển sang DRAINING**, hoặc xác định đường nhận job có thể vẫn đến tạm thời và cách xử lý.
- Worker phải kiểm tra stop token ở **điểm có thể dừng**.
- Queue cần có quy tắc **ack, cancel, retry và lưu job** trước khi process thoát.
- Coordinator không được `join` một thread đang bị chờ chính mutex mà coordinator giữ.
- Deadline được đo bằng một đồng hồ phù hợp cho **khoảng thời gian**.

### 14.3. Deadlock do cleanup trong handler

Giả sử thread A đang giữ mutex `L` và ghi log:

~~~text
Thread A:
  lock(L)
  update_shared_state()
  log()
  unlock(L)
~~~

Nếu một **async signal handler** ngắt thread A khi mutex `L` đang bị giữ, rồi chính handler gọi `lock(L)` để viết một bản log shutdown, thread A không thể tiếp tục đến `unlock(L)` cho tới khi handler trả về. Handler lại đang chờ `L`: **deadlock tự thân**.

Điểm này giải thích tại sao việc “handler chỉ in một dòng thông báo vô hại” không luôn vô hại trong C. Hàm `printf`/logging library có thể dùng **lock nội bộ** mà ta không nhìn thấy.

### 14.4. Async-signal-safe và thread-safe là hai tính chất khác

**Thread-safe:** một hàm có thể được gọi từ nhiều thread đồng thời theo hợp đồng của nó mà không gây race/trạng thái sai.

**Async-signal-safe:** một hàm có thể được gọi từ async signal handler khi ngắt một thread ở vị trí bất kỳ theo quy tắc POSIX.

Một thư viện có thể **thread-safe bằng mutex** nhưng **không async-signal-safe**, vì handler ngắt lúc thread đã giữ mutex. Không được suy thread-safe ⇒ safe trong signal handler.

### 14.5. Đóng tài nguyên khi worker còn đang dùng

Một rủi ro của shutdown nhiều thread:

~~~text
Coordinator nhận SIGTERM
  → close(database_connection)

Worker đang chạy
  → tiếp tục query trên database_connection
  → lỗi hoặc trạng thái không xác định theo driver
~~~

Chính sách đúng thường là **ngừng nhận việc mới, chờ/cancel worker, sau đó đóng tài nguyên dùng chung**. Nếu cần close sớm để đánh thức worker đang block, API phải công bố **cách close hủy thao tác chờ** và worker phải xử lý lỗi đó như sự kiện shutdown hợp lệ.

Không có một thứ tự đóng tài nguyên áp dụng cho mọi thư viện. Ví dụ một socket đóng từ thread khác có thể có ngữ nghĩa/wakeup khác giữa OS và loại API, nên phải kiểm tra **contract của thư viện** thay vì dựa vào hiệu ứng tình cờ.

### 14.6. Shutdown của event loop bất đồng bộ

Trong chương trình bất đồng bộ, yêu cầu dừng có thể được đưa vào event loop bằng **callback hoặc wake-up mechanism** được runtime hỗ trợ. Event loop:

1. Ngừng tạo task mới.
2. Dừng accept/consume theo giao thức.
3. Gửi cancel đến task đang chờ nếu cần.
4. Chờ task hoàn thành/cancel trong deadline.
5. Đóng transports, kết nối, thread pool và loop.

**Cancel request** không đồng nghĩa task đã hủy sạch: task có thể phải chạy `finally`, trả lease, release mutex hoặc rollback. Nếu task không phản hồi cancel vì đang chạy CPU-bound không nhường điều khiển, deadline có thể trôi qua.

### 14.7. Python asyncio: đặt sự kiện dừng vào loop

Mã **minh họa cho Unix với event loop hỗ trợ `add_signal_handler`**:

~~~python
import asyncio
import signal


async def main() -> None:
    loop = asyncio.get_running_loop()
    stopping = asyncio.Event()

    def request_stop() -> None:
        stopping.set()

    loop.add_signal_handler(signal.SIGTERM, request_stop)
    loop.add_signal_handler(signal.SIGINT, request_stop)

    try:
        # Trong app thật, server/worker chạy song song tại đây.
        await stopping.wait()
        # Chuyển trạng thái sang DRAINING, stop/join jobs...
    finally:
        loop.remove_signal_handler(signal.SIGTERM)
        loop.remove_signal_handler(signal.SIGINT)


# Trong môi trường Unix hỗ trợ:
# asyncio.run(main())
~~~

Đây là **ví dụ riêng cho event loop/nền tảng hỗ trợ API**. `loop.add_signal_handler` không khả dụng với mọi event loop và không hoạt động theo cùng cách trên Windows. Một ứng dụng thực phải xử lý việc **không thể đăng ký handler**, cleanup task tồn tại và deadline; đoạn này chỉ minh họa ý tưởng điều phối signal sang **ngữ cảnh loop bình thường**.

### 14.8. Tín hiệu có thể xuất hiện trong lúc cleanup

Ví dụ:

~~~text
SIGTERM đầu tiên → chuyển DRAINING.
Sau 3 giây → đang flush logs.
SIGTERM thứ hai → handler lại được gọi.
~~~

Nếu mỗi tín hiệu tạo một task cleanup mới, hai task có thể đồng thời đóng cùng socket, rollback cùng transaction hoặc join nhau. Dùng **state transition một chiều có kiểm soát** như:

~~~text
RUNNING → DRAINING → STOPPING → EXITED
~~~

và kiểm tra trạng thái trước khi bắt đầu cleanup. Nếu cần escalated shutdown theo tín hiệu thứ hai, dùng **quy tắc rõ ràng** và nhớ rằng standard signals có thể bị gộp, không phải bộ đếm đáng tin.

### 14.9. Race giữa kiểm tra sống và gửi tín hiệu

Trong hệ thống quản lý process:

~~~text
if process_is_alive(pid):
    send_SIGTERM(pid)
~~~

Có một **time-of-check-to-time-of-use (TOCTOU) race**: process có thể chết sau phép kiểm tra, hoặc PID có thể bị tái sử dụng trước thao tác gửi. Thay vì kết luận “check trước là an toàn”, dùng **process handle** mà cha đã sở hữu và các API chống PID reuse khi nền tảng hỗ trợ.

Đây là một ví dụ kết nối tín hiệu với **tư duy về concurrency và tính đúng**: kết quả của một phép kiểm tra có thể hết hạn ngay khi một tác nhân khác thay đổi trạng thái.

## 15. Container, system manager và Windows: cùng mục tiêu, API khác

### 15.1. Linux containers không tạo một “hệ tín hiệu mới”

Container trên Linux dùng các cơ chế kernel như namespaces và cgroups; process trong container vẫn chịu những quy tắc tín hiệu của Linux trong phạm vi quyền/namespaces. Nhưng **đường đi của yêu cầu dừng** phụ thuộc:

- PID 1 trong container là process nào.
- Có init wrapper/entrypoint shell không.
- Shell có **chuyển tiếp tín hiệu** tới child thực thi service không.
- Runtime/container orchestrator gửi tín hiệu nào, có grace period bao lâu.
- Cgroups và namespace xử lý process con như thế nào khi container dừng.

Một container chạy với shell entrypoint không phù hợp có thể khiến shell nhận tín hiệu mà **child không nhận SIGTERM theo cách mong muốn**. Chọn **exec-form entrypoint** hoặc init wrapper phù hợp là một quyết định vận hành quan trọng.

### 15.2. PID 1 có ý nghĩa đặc biệt

Trong Linux PID namespace, init (PID 1 của namespace) có trách nhiệm quản lý các process được nhận nuôi và thu child. Ngoài việc reap, Linux còn có **quy tắc riêng về default handling của một số tín hiệu tới PID 1** trong điều kiện áp dụng.

Vì vậy không nên giả định một ứng dụng viết cho PID bình thường sẽ có **tất cả tín hiệu mặc định cùng hành vi** khi được chạy trực tiếp làm PID 1 mà không có handler hoặc init wrapper. Giải pháp là thiết kế shutdown rõ, kiểm tra tín hiệu thực tế và sử dụng init khi cần — không chỉ dựa vào “gửi TERM chắc chắn chết”.

### 15.3. Orchestrator và readiness/draining

Một quy trình rolling update có thể trông như:

~~~text
Orchestrator quyết định thay instance
     ↓
Giảm/gỡ instance khỏi tập nhận request mới
     ↓
Gửi yêu cầu dừng hoặc tín hiệu phù hợp
     ↓
Ứng dụng drain request và cleanup
     ↓
Process exit / supervisor quan sát exit
     ↓
Nếu quá hạn: force termination theo chính sách
~~~

**Thứ tự và thời điểm thực tế không nhất thiết hoàn toàn tuần tự**: cập nhật endpoint/load balancer có độ trễ lan truyền, tín hiệu và thay đổi readiness có thể xảy ra gần nhau. Vì vậy service cần **tự kiểm soát việc nhận request mới sau khi shutdown bắt đầu**, không chỉ trông chờ load balancer chuyển trạng thái ngay lập tức.

### 15.4. Grace period phải có dự phòng

Giả sử supervisor cho 30 giây từ khi phát yêu cầu dừng đến lúc force-kill. Nếu ứng dụng bắt đầu drain sau 5 giây vì bận khởi tạo hoặc pending events, **thời gian còn lại ít hơn 30 giây**. Nếu mất thêm 10 giây để ngừng nhận request, chỉ còn 15 giây cho phần còn lại trong mô hình.

Đừng đặt **timeout nội bộ đúng bằng timeout force-kill của supervisor** rồi bắt đầu cleanup sau deadline; nên chừa ngân sách cho đóng kết nối, logging, đồng bộ và độ trễ hệ thống.

### 15.5. systemd và supervisor truyền yêu cầu theo chính sách

Trên Linux, một service manager như **systemd** có thể quản lý main PID, cgroup/processes liên quan, cách gửi tín hiệu khi stop/restart, thời gian chờ và escalation theo cấu hình. Cấu hình có thể khác giữa các service; không nên khẳng định chỉ gửi đúng một tín hiệu duy nhất trong mọi chế độ.

Khi service không dừng như mong đợi, cần xem **unit/service configuration, MainPID, timeout, KillMode và journal/exit status** theo phiên bản/nền tảng. Các trường có tên nêu ở đây chỉ là ví dụ định hướng, không phải cấu hình khuyến nghị chung cho mọi ứng dụng.

### 15.6. Windows không có bản sao nguyên vẹn của POSIX signals

Windows có mô hình process, thread, handles và nhiều cơ chế điều khiển riêng. Một số sự kiện hoặc API mà người dùng dễ liên tưởng:

| POSIX/Unix-like | Windows: khái niệm/API cần phân biệt |
| --- | --- |
| `SIGTERM` gửi tới PID | Không có một cơ chế SIGTERM user-mode process tổng quát tương đương trực tiếp |
| Ctrl+C ở console POSIX tạo SIGINT | Console control events như `CTRL_C_EVENT` qua cơ chế console phù hợp |
| Default terminal job control | Console process groups/session có quy tắc riêng |
| `SIGKILL` | `TerminateProcess` buộc kết thúc, không tương đương mọi chi tiết |
| `waitpid` và zombie POSIX | Process handles/wait APIs; mô hình object kernel khác, không cùng loại zombie |
| Process group Unix | **Job Objects** có thể quản lý tập process và các giới hạn/thao tác kết thúc |
| POSIX signal handler | Console control handler, Windows service control handler hoặc cơ chế event/IPC |

Các tên giống nhau trong thư viện đa nền tảng không bảo đảm hành vi bên dưới **giống nhau**. Ví dụ Python `Popen.terminate()` trên Windows thường sử dụng **TerminateProcess**, không phải yêu cầu graceful SIGTERM POSIX cho process.

### 15.7. Windows console control events

Trong console Windows, các sự kiện như `CTRL_C_EVENT` và `CTRL_BREAK_EVENT` có thể được truyền qua cơ chế console control; API như `SetConsoleCtrlHandler` cho phép chương trình cài callback theo các quy tắc áp dụng.

Nhưng:

- Không phải mọi process đều gắn với console.
- Một service không nên được thiết kế chỉ dựa vào Ctrl+C của terminal.
- Quy tắc process group/console, thread handler và default behavior **khác POSIX**.
- Việc một callback control được gọi không tự bảo đảm mọi thao tác cấp cao/ghi dữ liệu đã hoàn tất.

Ứng dụng đa nền tảng nên có một **lớp điều phối shutdown chung** và các adapter nhận yêu cầu dừng theo cơ chế OS thích hợp.

### 15.8. Windows services dùng giao thức điều khiển riêng

Windows Service Control Manager có thể gửi các **service control requests** như yêu cầu stop cho service được cấu hình hỗ trợ. Service cần thực hiện giao thức báo trạng thái phù hợp, chuyển sang trạng thái dừng và giải phóng tài nguyên theo hợp đồng hệ thống.

Không nên thay việc cài service control handler bằng “bắt SIGTERM” rồi khẳng định đã hỗ trợ Windows service shutdown. Mỗi môi trường có **API lifecycle riêng**, và supervisor có thời gian/điều kiện đánh giá tiến trình đã dừng khác nhau.

### 15.9. Windows Job Objects và cây process

**Job Objects** cho phép quản lý một nhóm process và áp dụng các giới hạn/lifetime policies trong những điều kiện được hỗ trợ. Chúng có thể hữu ích khi cần giới hạn hoặc dừng một nhóm child mà parent sở hữu.

Nhưng việc sử dụng Job Objects có những quy tắc về quyền, kế thừa, nesting và các tùy chọn; không nên mô tả nó như một API “kill toàn bộ cây process bất kỳ” không cần permission. Tương tự, Unix process groups không phải là bản sao một-một của Windows jobs.

### 15.10. Một tầng trừu tượng shutdown cho ứng dụng đa nền tảng

Thiết kế ứng dụng:

~~~mermaid
flowchart TD
    A["POSIX SIGTERM / SIGINT"] --> D["Shutdown coordinator chung"]
    B["Windows service stop / console event"] --> D
    C["Admin API / orchestration request"] --> D
    D --> E["RUNNING → DRAINING"]
    E --> F["Ngừng nhận việc / quiesce"]
    F --> G["Hoàn tất hoặc rollback / checkpoint"]
    G --> H["Close, join, report exit status"]
~~~

Điểm chung ở tầng nghiệp vụ là **yêu cầu dừng, deadline, tính nhất quán và quan sát trạng thái**. Điểm phụ thuộc nền tảng là **cách nhận yêu cầu, cách hủy/cấp quyền, API wait và quản lý nhóm process**. Tách hai tầng giúp tránh một nhánh code Unix vô tình trở thành giả định cho mọi môi trường.

## 16. Những tình huống thực tế: tín hiệu là một phần của hệ thống lớn

### 16.1. Case A — API server đang rolling deploy

**Bối cảnh:** một bản API mới cần thay thế bản cũ nhưng có request đang chạy khoảng 5–20 giây. Load balancer có thể vẫn đưa một số yêu cầu mới tới instance cũ trong một khoảng ngắn sau khi bắt đầu chuyển trạng thái.

**Thiết kế:**

1. Supervisor/orchestrator đánh dấu instance cần rút khỏi lưu lượng.
2. Instance nhận yêu cầu stop và tự chuyển **RUNNING → DRAINING**.
3. Từ thời điểm ấy, chính instance từ chối/không chấp nhận **new work** theo giao thức (hoặc trả lời phù hợp để client retry).
4. Những request đã được chấp nhận được hoàn tất, hủy có kiểm soát hoặc timeout.
5. DB transactions được commit/rollback theo kết quả thực tế; không bỏ ngang rồi báo thành công.
6. Server đóng listener, flush log và kết thúc khi hết request hoặc hết grace period.
7. Supervisor chờ exit, rồi mới kết luận instance đã dừng.

**Failure mode:** server chỉ bắt SIGTERM và gọi `exit(0)` ngay. Kernel đóng socket, nhưng request đang ở giữa việc cập nhật DB và gửi response bị cắt. Client có thể **retry** vì không nhận response, trong khi DB đã commit lần đầu, dẫn tới tác dụng kép nếu API không idempotent.

**Bài học:** dừng service là **một thay đổi trạng thái nghiệp vụ**, không chỉ một system call.

### 16.2. Case B — Queue worker và thông điệp được giao lại

**Bối cảnh:** worker lấy một message `order-123` từ queue rồi ghi kết quả vào DB. Queue dùng cơ chế **at-least-once delivery** và redelivery nếu chưa ACK.

Một lịch có thể xảy ra:

~~~text
T0: Worker nhận order-123.
T1: Worker ghi kết quả vào DB; COMMIT thành công.
T2: Worker nhận SIGTERM.
T3: Process bị force-kill trước khi ACK queue.
T4: Queue giao lại order-123 cho worker mới.
~~~

Không có cách chỉ dùng signal để biết message đã được thực hiện chưa. Worker mới cần một **idempotency key** hoặc trạng thái durable để nhận diện `order-123` đã xử lý và tránh nhân đôi hiệu ứng.

Một giao thức hợp lý:

~~~text
receive(message_id)
  → kiểm tra trạng thái/idempotency
  → transaction cập nhật nghiệp vụ + trạng thái đã xử lý
  → commit
  → ACK message theo contract
~~~

Nếu commit thành công nhưng ACK thất bại, việc giao lại sẽ không gây tác dụng kép khi thiết kế idempotency đúng. **Không thể bảo đảm exactly-once side effects chỉ bằng một câu lệnh ACK**, đặc biệt khi có hệ thống ngoài transaction.

### 16.3. Case C — Xuất báo cáo lớn ra file

**Bối cảnh:** chương trình tạo file `report.csv` mất 20 giây. Người đọc có thể mở `report.csv` trong lúc worker đang ghi, còn supervisor có thể gửi SIGTERM bất kỳ lúc nào.

Nếu ghi thẳng lên file đích:

~~~text
open("report.csv", truncate)
write header
write 10000 rows
... process bị kill ...
~~~

File có thể tồn tại nhưng **chưa đủ dữ liệu**, và người đọc không biết nó là bản chưa hoàn tất.

Một hướng thiết kế:

1. Viết vào **file tạm riêng** trong cùng filesystem có quyền phù hợp.
2. Ghi và xác minh nội dung.
3. Flush và dùng cơ chế durability cần thiết theo yêu cầu.
4. **Atomic replace/rename** sang tên chính khi nền tảng/filesystem cho phép.
5. Dọn file tạm bỏ dở theo chính sách riêng.

Điều này không làm report tự bền trước mọi sự cố; **rename atomic và durability sau mất điện là hai cam kết khác nhau**. Nếu ghi nhiều file có liên hệ, cần một protocol/manifest hoặc transaction phù hợp.

### 16.4. Case D — Supervisor tạo child bị rò zombie

**Bối cảnh:** một daemon cứ mỗi giây tạo child chạy command ngắn. Child kết thúc nhanh, nhưng daemon **không gọi `waitpid`**.

Sau một thời gian, bảng process có nhiều entry zombie. Mỗi zombie **không còn chạy code**, nhưng việc tồn tại số lượng lớn có thể tiêu thụ PID/process table slots và làm hệ thống không tạo child mới được.

Sửa:

- Gọi wait/reap đúng với child mà parent sở hữu.
- Dùng `SIGCHLD` để đánh thức điều phối, nhưng **lặp waitpid** vì tín hiệu có thể gộp.
- Nếu container chạy PID 1, bảo đảm init/subreaper phù hợp.
- Khi child kết thúc, ghi trạng thái thật và xóa khỏi bảng quản lý của ứng dụng.

**Không** “kill các zombie” bằng một vòng SIGKILL; cần giải quyết **người có trách nhiệm reap**.

### 16.5. Case E — Shell pipeline và Ctrl+C

**Bối cảnh:** người dùng chạy:

~~~sh
producer | filter | aggregate
~~~

Trong một terminal POSIX có job control thông thường, các process có thể nằm trong cùng foreground process group và đều nhận SIGINT khi Ctrl+C được tạo.

Nếu `filter` không xử lý SIGINT còn `aggregate` xử lý nó để flush output, các process có thể **thoát ở thời điểm khác nhau**. Đồng thời `producer` có thể gặp pipe bị đóng và nhận `SIGPIPE` hoặc lỗi ghi.

**Bài học:** một pipeline có nhiều process **không phải một process duy nhất**; trạng thái của shell, pipe, group và hành vi riêng từng chương trình quyết định kết quả. Không thể kết luận một process “bị lỗi” chỉ vì kết thúc do `SIGPIPE` trong một pipeline bị cắt chủ động.

### 16.6. Case F — Connection pool chưa đóng khi được yêu cầu dừng

**Bối cảnh:** một server có 20 worker threads và connection pool DB. Khi nhận SIGTERM, main thread lập tức đóng pool nhưng worker vẫn đang query.

Hậu quả có thể gồm lỗi truy vấn, các request trả 500, retry hoặc transaction chưa rõ kết quả.

Một hướng hợp lý:

1. Ngừng accept/dispatch request mới.
2. Thông báo dừng tới worker.
3. Đợi worker hoàn thành/timeout theo hợp đồng.
4. Đóng pool khi không còn hoạt động đang sử dụng, hoặc dùng **cơ chế cancel được driver hỗ trợ** có kết quả rõ.
5. Báo trạng thái exit.

**Bài học:** thu hồi tài nguyên đúng thứ tự không thể được suy từ “cuối cùng kernel cũng đóng tất cả FD”.

### 16.7. Case G — Process bị OOM killer dừng

**Bối cảnh:** một service tăng heap không kiểm soát, rồi đột ngột biến mất. Supervisor thấy child terminated by SIGKILL trên Linux.

Điều tra cần:

- Kiểm tra dấu hiệu **OOM-killer/memory cgroup limit** trong log/counters phù hợp.
- Xem memory footprint, leak, cache, số child/threads và workload.
- Không tự kết luận “người vận hành gửi kill -9” chỉ từ trạng thái tín hiệu.
- Kiểm tra dữ liệu đã commit/ack như một trường hợp **crash bất kỳ**.

Thêm handler `SIGTERM` **không chữa** việc OOM killer có thể giết process mà không cho ứng dụng thời gian cleanup.

### 16.8. Case H — Process chết nhưng port vẫn còn bị chiếm

**Bối cảnh:** một server cha chết, nhưng cổng TCP vẫn không bind được khi restart.

Các khả năng có thể gồm:

- **Child process còn sống** giữ bản sao socket FD.
- Một service khác đang bind cùng cổng.
- Quy tắc trạng thái socket/TCP và tùy chọn bind khác nhau theo OS.
- Supervisor có socket activation hoặc quản lý listener.

Không nên kết luận kernel “quên đóng FD của process đã chết” ngay lập tức. Hãy xác minh **process nào hiện sở hữu socket** và cơ chế listener. Nếu cha fork child rồi không đóng FD thừa trong child, tài nguyên có thể tiếp tục sống hợp lệ vì **vẫn có một owner**.

### 16.9. Case I — SIGTERM tới shell wrapper, ứng dụng không dừng

**Bối cảnh:** container entrypoint thực chất là shell:

~~~text
PID 1: shell wrapper
          |
          +-- PID 7: application
~~~

Supervisor yêu cầu dừng container, shell nhận signal nhưng **không forward theo cách phù hợp** tới application. Application tiếp tục xử lý; supervisor hết grace period rồi force-kill.

Hướng khắc phục có thể là:

- Dùng entrypoint dạng **exec** để tiến trình ứng dụng nhận lifecycle signal theo thiết kế.
- Dùng init wrapper có trách nhiệm **forward signals và reap children**.
- Kiểm thử shutdown thực với SIGTERM, nhiều child và grace period.

Không nên dùng `trap 'kill -9 ...'` mù quáng cho mọi signal: phải xét **đúng child, đúng quyền, cách chờ và cơ hội cleanup**.

### 16.10. Case J — DB commit thành công nhưng client không nhận kết quả

**Bối cảnh:** client gửi yêu cầu tạo đơn hàng, server commit DB xong, bị force-kill trước khi gửi HTTP 200.

Từ phía client, timeout có thể trông như “đơn chưa tạo”. Nếu client retry không có idempotency key, server mới có thể tạo **đơn trùng**.

Hệ thống cần phân biệt:

- **Kết quả giao dịch DB**.
- **Kết quả gửi response**.
- **Nhận thức của client** về thành công.

Chúng có thể khác nhau khi process chết giữa các bước. Một **idempotent endpoint** và cơ chế tra cứu trạng thái theo request ID thường quan trọng hơn việc đảm bảo server luôn chạy graceful shutdown, vì crash đột ngột không thể được loại trừ.

### 16.11. Case K — Shared memory và lock giữa các process

**Bối cảnh:** hai process dùng shared memory và một cơ chế đồng bộ. Nếu một process chết khi đang thực hiện cập nhật nhiều trường, vùng shared memory có thể chứa trạng thái **được ghi một phần**.

Kernel thu hồi không gian địa chỉ riêng của process bị chết, nhưng vùng nhớ chia sẻ hoặc đối tượng đồng bộ có thể tiếp tục tồn tại do process khác vẫn giữ. Các cấu trúc như **robust mutex** trong một số hệ thống có thể báo tình trạng owner chết, nhưng ứng dụng vẫn phải **khôi phục hoặc đánh dấu dữ liệu không nhất quán** theo hợp đồng.

Không có quy tắc chung rằng “process chết thì mọi lock của mọi thư viện được mở đúng và mọi dữ liệu chung rollback”. Cần thiết kế transaction/log/journaling hoặc protocol phục hồi cho trạng thái liên tiến trình.

### 16.12. Case L — Worker bị dừng sau khi lấy một lease

**Bối cảnh:** một job scheduler trao lease 60 giây cho worker. Worker bị SIGKILL và không gọi `release_lease`.

Nếu lease có **TTL** và worker mới dùng **fencing token/version**, hệ thống có thể phát hiện lease cũ hết hạn và tránh một worker trễ tiếp tục ghi dữ liệu như thể còn sở hữu.

Ngược lại, nếu chỉ có một khóa ở dịch vụ ngoài **không bao giờ tự hết hạn**, crash có thể để tài nguyên bị khóa vĩnh viễn. **Graceful cleanup giúp trường hợp bình thường, lease/TTL và fencing giúp chịu được crash**.

## 17. Chẩn đoán sự cố và những ngộ nhận thường gặp

### 17.1. Checklist điều tra một tiến trình không dừng

Khi một dịch vụ nhận yêu cầu dừng nhưng vẫn còn hoạt động:

1. **Xác minh đúng đối tượng:** PID, process tree, container namespace, main PID.
2. **Xác minh yêu cầu đã gửi:** supervisor log, quyền gửi tín hiệu, API return.
3. **Xác minh disposition/mask:** ứng dụng có handler, chặn/ignore tín hiệu không?
4. **Xem trạng thái thread:** đang chạy, sleep, chờ I/O, giữ lock, deadlock hay chờ child?
5. **Xem deadline:** đã ngừng accept work mới chưa, còn bao nhiêu job đang drain?
6. **Kiểm tra process con:** parent có chờ và reap không, có worker còn sống không?
7. **Kiểm tra tài nguyên ngoài:** DB, queue, file, network, lease có đang chặn không?
8. **Xác minh đã thoát:** dùng wait/process handle, không chỉ nhìn “đã gửi tín hiệu”.
9. **Ghi thời điểm và lý do:** có timeout, OOM, force kill, exception hay operator action?
10. **Sửa giao thức:** handler nhẹ, state machine, timeout, cleanup idempotent và crash recovery.

Không phải mọi bước đều cần quyền admin; khi thiếu quyền hoặc công cụ, ghi rõ những quan sát còn thiếu, **không đoán chắc** nguyên nhân.

### 17.2. Những dấu hiệu nên thu thập

Một log/trace shutdown hữu ích có thể ghi:

~~~text
2026-...: shutdown requested, source=supervisor
2026-...: state RUNNING -> DRAINING
2026-...: new work disabled
2026-...: in_flight_requests=12, pending_jobs=4
2026-...: workers joined=5/6
2026-...: database connections closed
2026-...: child PID ... exit status observed
2026-...: shutdown complete, elapsed=..., exit_code=0
~~~

Đây là **mẫu cấu trúc log**, không phải dữ liệu vận hành thật. Không ghi bí mật, token, dữ liệu nhạy cảm hoặc payload người dùng không cần thiết vào log. Với một process bị SIGKILL, các dòng log sau khi bị kill **không xuất hiện**; cần **supervisor-side telemetry** để xác nhận nguồn và thời điểm chấm dứt.

### 17.3. Khi thấy trạng thái Z trong danh sách process

Trong nhiều công cụ Linux, ký hiệu **Z** thường báo zombie. Việc cần làm là:

- Xác minh child đã kết thúc và parent hiện tại là ai.
- Kiểm tra parent có gọi `waitpid`/cơ chế thu child theo thiết kế không.
- Nếu parent là init/subreaper, kiểm tra cách nó xử lý adopted children.
- Không suy zombie đang tiêu thụ 100% CPU hay còn chạy code.

Một zombie có thể còn một entry/PID và trạng thái tối thiểu; số lượng lớn vẫn gây vấn đề tài nguyên quản lý process. Nhưng **nó không phải một daemon sống** chờ tín hiệu.

### 17.4. Khi process có trạng thái chờ không ngắt được

Trên Linux, một số trạng thái chờ kernel có thể được hiển thị bằng ký hiệu **D** (*uninterruptible sleep*), thường liên quan tới điều kiện chờ cấp kernel/I/O. Nếu process đang ở tình trạng không phản hồi tín hiệu:

- Kiểm tra storage, filesystem, network filesystem hoặc driver liên quan.
- Đừng gửi lặp vô hạn SIGKILL rồi kết luận “kernel bỏ qua vĩnh viễn” khi chưa xem trạng thái.
- Kernel phải có cơ hội xử lý cơ chế kết thúc theo quy tắc wait hiện tại.

Không phải mọi process ngủ lâu đều có trạng thái D, và không phải mọi trạng thái D đều là lỗi kernel vĩnh viễn. Cần chẩn đoán theo dữ liệu hệ thống.

### 17.5. Khi process thoát với mã nonzero

**Nonzero exit code** không phải bằng chứng tự động process bị signal. Nó có thể là:

- Một quy ước lỗi của ứng dụng.
- Lỗi cấu hình hoặc input.
- Uncaught exception làm runtime trả mã lỗi.
- Một shell wrapper tự quy đổi signal thành mã.
- Supervisor sử dụng một chính sách mã thoát riêng.

Muốn biết **terminated by signal** trong môi trường POSIX, dùng API status thích hợp như `waitpid` và các macro, hoặc đối tượng runtime có lưu thông tin đó. Đừng đoán chỉ từ một chữ số mà không biết nguồn.

### 17.6. Ngộ nhận đối chiếu

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Gửi SIGTERM là process chắc chắn đã dừng.” | SIGTERM là yêu cầu; process có thể catch, block, ignore hoặc chưa xử lý. |
| “SIGKILL gọi handler cuối cùng để cleanup.” | SIGKILL không bắt/bỏ qua/chặn được; không có graceful callback. |
| “SIGSTOP giống kết thúc.” | STOP chỉ dừng thực thi; process còn tồn tại và có thể tiếp tục. |
| “Ctrl+C chỉ gửi tín hiệu đến PID của lệnh cuối.” | Terminal thường gửi SIGINT tới foreground process group. |
| “SIGHUP luôn reload cấu hình.” | Reload là quy ước do ứng dụng chọn, không phải mặc định chung. |
| “Một tín hiệu chuẩn phát sinh N lần chắc handler được gọi N lần.” | Standard signals pending có thể bị gộp. |
| “SIGCHLD handler chạy một lần là reap hết child.” | Phải thường lặp `waitpid` để thu mọi child sẵn sàng. |
| “Zombie vẫn đang chạy và cần kill thêm.” | Zombie đã kết thúc; parent/subreaper cần thu trạng thái. |
| “Orphan đồng nghĩa zombie.” | Orphan có thể còn sống và được reparent. |
| “Cha chết là toàn bộ child chết.” | Trên POSIX child có thể sống tiếp và được reparent. |
| “Process chết là file tạm tự bị xóa.” | FD được đóng nhưng file có tên không tự bị unlink. |
| “Kernel đóng socket là request HTTP đã thành công.” | Client/proxy có thể chưa nhận response; nghiệp vụ có thể đã commit hoặc chưa. |
| “Một DB transaction đã commit tự rollback khi client chết.” | Commit bền không bị đảo chỉ vì process client chết. |
| “finally/atexit chạy khi bị SIGKILL.” | Không có bảo đảm; chúng thuộc đường cleanup của runtime. |
| “Có signal handler nên không cần crash recovery.” | OOM, KILL, reset và lỗi kernel vẫn có thể bỏ qua cleanup. |
| “Handler C có thể gọi bất kỳ hàm thread-safe nào.” | Async-signal-safe khác thread-safe; mutex trong handler có thể deadlock. |
| “Blocking signal và ignoring signal giống nhau.” | Block có thể giữ pending; ignore xử lý theo disposition bỏ qua. |
| “SA_RESTART bảo đảm mọi I/O sẽ tiếp tục bình thường.” | Chỉ một số syscall theo điều kiện, cần xét EINTR và deadline. |
| “Một PID sẽ luôn thuộc cùng một process.” | PID có thể tái sử dụng; cần process handles/pidfd khi phù hợp. |
| “Parent biết child thoát nếu không còn nhìn thấy process trong ps.” | Cần wait/exit status phù hợp; trạng thái có thể khác qua PID namespace. |
| “PID 1 trong container hành xử hệt process bình thường.” | PID 1 có trách nhiệm reaping và quy tắc đặc thù trên Linux. |
| “Mọi container tự forward SIGTERM vào ứng dụng.” | Phụ thuộc entrypoint/init, signal forwarding và cấu hình runtime. |
| “Windows cũng có SIGTERM giống Linux.” | Windows process termination/console/service APIs có ngữ nghĩa khác. |
| “Một process bị SIGKILL thì chắc chắn do OOM.” | Có nhiều nguồn force-kill; cần supervisor/kernel logs để phân biệt. |
| “kill -9 luôn làm process biến mất ngay.” | Một số trạng thái kernel wait có thể trì hoãn hoàn tất kết thúc. |
| “Đóng FD là giải phóng mọi tài nguyên liên quan.” | Shared handles/other processes, file names và external resources còn lifetime riêng. |
| “ACK message trước khi xử lý xong cũng không sao vì có cleanup.” | Crash giữa ACK và kết quả bền có thể mất công việc. |
| “Cứ retry request khi timeout là an toàn.” | Commit có thể đã thành công; cần idempotency và xác minh trạng thái. |

### 17.7. Những câu hỏi cần hỏi trước khi sửa một sự cố shutdown

**Đây có phải signal không?** Một service có thể dừng vì exception, OOM, watchdog, lỗi runtime, power failure hoặc thao tác người vận hành. Không gán mọi nguyên nhân cho SIGTERM.

**Process đã chết hay chỉ không phản hồi?** Zombie, stopped, uninterruptible wait và process còn chạy cần cách xử lý khác.

**Kernel đã thu hồi phần nào?** RAM/FD thuộc process có thể được dọn, nhưng file tạm, DB commit, lease và child còn sống phải được xử lý theo từng hệ thống.

**Có nguồn tín hiệu hợp lệ và đúng mục tiêu không?** PID reuse, process namespace và quyền khiến việc gửi nhầm nguy hiểm.

**Ứng dụng có xử lý shutdown theo state machine không?** Nếu chỉ bắt tín hiệu rồi gọi sleep, không có bảo đảm tiến trình dừng đúng hạn hay dữ liệu nhất quán.

### 17.8. Bản ghi sự cố nên tách nguyên nhân và hậu quả

Ví dụ:

~~~text
Quan sát: service instance không trả response sau t = 14:25.
Quan sát: supervisor yêu cầu graceful stop tại t = 14:25:10.
Quan sát: child còn sống quá deadline và bị force termination.
Quan sát: DB transaction X đã commit; client không nhận HTTP 200.
Giả thuyết: worker blocked ở network I/O trong pha drain.
Chưa xác minh: có phải network timeout là nguyên nhân chính hay không.
Biện pháp: thêm deadline/cancel, idempotent request ID, tracing.
~~~

Cách viết này phân biệt **sự kiện đã đo được** với **suy đoán nguyên nhân**, tránh nhầm một exit code, signal hoặc trạng thái process thành bằng chứng hoàn chỉnh cho toàn bộ lỗi.

## 18. Bài tập thực hành, tự kiểm tra và tổng kết

### Bài 1 — Gắn tên khái niệm đúng cho một vòng đời

**Đề:** Một chương trình được cha tạo ra, chạy một lúc, thoát với mã 0, sau đó còn một entry nhỏ trong bảng process vì cha chưa gọi `waitpid`. Nó đang ở trạng thái nào? Có còn thực thi lệnh không?

**Đáp án:** trong mô hình POSIX/Linux thông thường, đó là **zombie**: đã kết thúc và chờ thu trạng thái, **không còn chạy mã ứng dụng**. Cha cần `wait`/`waitpid` để reap. Gửi SIGKILL cho zombie không thực hiện thêm code hay giải quyết trách nhiệm wait.

### Bài 2 — Phân biệt exit code với kết thúc do signal

**Đề:** A gọi `exit(9)` và B bị chấm dứt do một tín hiệu có số 9 trên nền tảng giả định. Cả hai có cùng “exit code” theo nghĩa `WEXITSTATUS` không?

**Đáp án:** **không**. A **kết thúc bình thường với status 9**, nên `WIFEXITED` đúng và `WEXITSTATUS` có thể báo 9. B **terminated by signal**, nên `WIFSIGNALED` đúng và đọc `WTERMSIG`; không được đọc `WEXITSTATUS` khi `WIFEXITED` sai. Việc shell hiển thị một số khác 0 là **tầng quy ước riêng**.

### Bài 3 — Dự đoán tác động SIGTERM

**Đề:** Một service cài handler SIGTERM chỉ đặt `shutdown_requested=True`, nhưng main loop đang block vô hạn trong một thao tác I/O không được đánh thức và không có timeout. Gửi SIGTERM có bảo đảm service dừng ngay không?

**Đáp án:** **không**. Handler hoặc signal delivery có thể được xử lý theo quy tắc runtime, nhưng main loop chưa chắc quay về điểm kiểm tra cờ. Cần một cơ chế **wake-up, cancellation, timeout hoặc signal-aware event loop** phù hợp. Chỉ có cờ không thay thế cơ chế ngắt một thao tác blocking.

### Bài 4 — Vì sao không dùng SIGKILL để cleanup?

**Đề:** Một sinh viên dự định đăng ký handler cho SIGKILL để flush database rồi thoát. Hãy chỉ ra lỗi trong ý tưởng.

**Đáp án:** trên POSIX, **SIGKILL không thể bắt, bỏ qua hoặc chặn**. Do đó không có handler ứng dụng cho SIGKILL; flush, `finally`, `atexit` không có cơ hội chạy vì chính tín hiệu ấy. Nếu cần graceful shutdown, dùng một yêu cầu có thể xử lý như SIGTERM, đồng thời **thiết kế crash recovery** cho trường hợp vẫn bị force-kill.

### Bài 5 — Ctrl+C tác động tới ai?

**Đề:** Trong một terminal POSIX có job control bình thường, người dùng chạy pipeline `A | B | C` rồi nhấn Ctrl+C. Có chắc chỉ process C nhận SIGINT không?

**Đáp án:** không. Terminal thường gửi SIGINT tới **foreground process group**, có thể gồm A, B và C. Chi tiết phụ thuộc job control và cấu hình terminal; đây không phải hành vi chung cho mọi hệ điều hành.

### Bài 6 — Một lần handler có bằng một sự kiện nghiệp vụ?

**Đề:** Một ứng dụng block `SIGUSR1` rồi ba nguồn khác nhau phát sinh cùng tín hiệu trong lúc nó pending. Sau khi unblock, có thể khẳng định handler chạy ba lần không?

**Đáp án:** không. **Standard signals có thể bị gộp khi pending**. Nếu nghiệp vụ cần lưu ba yêu cầu riêng biệt, phải dùng queue/pipe/socket có record và contract giao nhận phù hợp.

### Bài 7 — Block và ignore có khác nhau?

**Đề:** Một process đặt `SIGTERM` vào signal mask nhưng không cấu hình ignore. Nó sẽ giống process đã ignore SIGTERM không?

**Đáp án:** không hoàn toàn. **Blocked** có thể giữ tín hiệu pending để xử lý sau khi unmask; **ignored** áp dụng disposition bỏ qua theo quy tắc hệ thống. Ngoại lệ: không thể block/ignore SIGKILL hoặc SIGSTOP trên POSIX.

### Bài 8 — Tìm race trong mã chờ tín hiệu

**Đề:** Vì sao đoạn C sau có thể chờ vô hạn dù cờ đã được đặt?

~~~c
while (!stop_requested) {
    pause();
}
~~~

**Đáp án:** tín hiệu có thể tới **sau khi while kiểm tra cờ nhưng trước khi bắt đầu pause**. Handler đặt cờ rồi trả về; `pause` bắt đầu chờ một tín hiệu **mới**, và có thể không có tín hiệu nào nữa. Sửa bằng chiến lược **block tín hiệu trước, dùng `sigsuspend` thay mask và chờ nguyên tử**, hoặc mô hình `sigwait` thích hợp.

### Bài 9 — Handler C có thể gọi printf không?

**Đề:** Tại sao `printf("stopping")` không phải thao tác nên gọi trong một async signal handler C/POSIX?

**Đáp án:** `printf` không nằm trong tập thao tác được bảo đảm **async-signal-safe** theo contract POSIX; nó có thể dùng trạng thái/buffer/lock nội bộ. Nếu handler ngắt thread đúng lúc thư viện đang sử dụng trạng thái ấy, có nguy cơ **deadlock hoặc dữ liệu không nhất quán**. Handler chỉ nên làm công việc tối giản, ví dụ đặt cờ kiểu `sig_atomic_t`; logging thực hiện ngoài handler.

### Bài 10 — Vì sao phải lặp waitpid?

**Đề:** Parent có ba child cùng kết thúc khi SIGCHLD đang blocked. Sau khi unblock, parent nhận một SIGCHLD và gọi `waitpid(-1, ..., WNOHANG)` đúng một lần. Có chắc đã reap cả ba không?

**Đáp án:** **không**. Tín hiệu chuẩn có thể được gộp, và một lần `waitpid` thông thường chỉ thu **trạng thái một child**. Parent nên lặp đến khi không còn child có trạng thái sẵn sàng (`pid=0` với WNOHANG) hoặc không còn child phù hợp (`ECHILD`), xử lý `EINTR` khi cần.

### Bài 11 — Zombie khác orphan

**Đề:** Một child vẫn đang xử lý dữ liệu sau khi parent của nó chết. Đây là zombie hay orphan? Nó có thể tiếp tục ghi file không?

**Đáp án:** child còn sống nhưng mất parent ban đầu là **orphan** và có thể được reparent theo cơ chế OS. Nó **có thể tiếp tục thực thi**, gồm ghi file nếu có quyền/tài nguyên cần thiết. Zombie là child **đã chết** nhưng chưa được thu trạng thái. Không dùng hai từ như từ đồng nghĩa.

### Bài 12 — Cha chết có chắc con chết?

**Đề:** Một daemon tạo hai worker processes. Khi daemon nhận SIGTERM, nó thoát ngay với mã 0. Có đủ căn cứ kết luận hai worker cũng đã dừng?

**Đáp án:** không. Trên POSIX child có thể **sống tiếp**, được reparent và giữ sockets/leases. Supervisor cần **theo dõi, dừng, wait/reap child** hoặc có cơ chế nhóm/process management phù hợp.

### Bài 13 — Kết thúc process có xóa file tạm không?

**Đề:** Process tạo `tmp-export.csv` bằng API file bình thường, ghi 500 dòng rồi bị SIGKILL trước lúc xóa. Kernel có chắc tự xóa file đó không?

**Đáp án:** không. Kernel đóng các file descriptors và giải phóng tài nguyên process, nhưng **file có tên trong filesystem không tự bị unlink**. File tạm có thể còn lại và chứa dữ liệu không hoàn chỉnh. Cần chiến lược **temporary file cleanup, atomic replace hoặc trạng thái job**.

### Bài 14 — Flush có đồng nghĩa dữ liệu bền chưa?

**Đề:** Một chương trình `stream.flush()` rồi thoát bình thường. Có thể bảo đảm dữ liệu vẫn tồn tại sau mất điện ngay tại thời điểm đó trên mọi filesystem không?

**Đáp án:** không. Flush của runtime thường đẩy buffer user-space xuống tầng thấp hơn, nhưng có thể chưa có bảo đảm **durability trên thiết bị**. Khi cần, phải xem `fsync`, atomic rename, filesystem/storage semantics và contract của application. Cả `fsync` cũng cần đặt trong một quy trình cập nhật nhất quán chứ không biến mọi thao tác thành transaction nhiều file.

### Bài 15 — Deadline shutdown

**Đề:** Supervisor force-kill sau 25 giây kể từ yêu cầu stop. Server mất 3 giây để ngừng nhận request và cần 5 giây cuối để đóng log/kết nối. Ngân sách tối đa còn lại cho drain trong mô hình tuần tự này là bao nhiêu?

**Giải:**

\[
25-3-5=17\text{ giây}.
\]

Đây là **trần lý thuyết** nếu không có overhead khác; thực tế nên chừa safety margin. Không được đặt timeout drain = 25 giây rồi kỳ vọng vẫn còn thời gian đóng kết nối trước khi supervisor force-kill.

### Bài 16 — Transaction đã commit nhưng response chưa gửi

**Đề:** Server commit tạo đơn hàng rồi process bị kill trước khi trả HTTP 200. Client thấy timeout, có nên retry cùng lệnh tạo mà không có request ID/idempotency không?

**Đáp án:** cần rất thận trọng; **commit có thể đã thành công** dù client không biết. Retry mù quáng có thể tạo **đơn trùng**. Thiết kế với **idempotency key**, trạng thái durable, API tra cứu kết quả và transaction phù hợp giúp chịu được trường hợp “kết quả commit không rõ đối với client”.

### Bài 17 — Queue ACK trước hay sau?

**Đề:** Worker nhận một message, ACK queue ngay, rồi ghi DB. Process bị kill giữa ACK và ghi DB. Message có thể bị mất tác dụng xử lý không?

**Đáp án:** có, tùy delivery semantics của queue: nếu ACK làm queue coi message đã hoàn tất, nó có thể không gửi lại. Một giao thức thường là **xử lý và commit bền trước, ACK sau**, kèm **idempotency/deduplication** để xử lý trường hợp crash sau commit nhưng trước ACK.

### Bài 18 — Tại sao SIGKILL không chứng minh OOM?

**Đề:** Supervisor ghi child bị kết thúc bằng SIGKILL. Có thể báo cáo chắc chắn “hết RAM” không?

**Đáp án:** không. SIGKILL có thể từ **operator, supervisor deadline, OOM killer hoặc nguồn khác**. Cần kiểm tra kernel logs, cgroup memory events, supervisor audit và thời điểm. Chỉ thấy signal không đủ suy ra **nguồn phát sinh**.

### Bài 19 — Python handler và worker thread

**Đề:** Một Python worker thread định gọi `signal.signal(signal.SIGTERM, handler)` để tự quản lý SIGTERM. Có phải cách portable, đáng tin không?

**Đáp án:** không. Python quy định việc cài Python-level signal handler được thực hiện trong **main thread của main interpreter**; gọi từ worker thread có thể báo lỗi. Một thiết kế phù hợp có thể để main thread hoặc signal coordinator nhận yêu cầu rồi phân phối qua **`threading.Event`/queue** tới worker.

### Bài 20 — Windows và POSIX

**Đề:** Một ứng dụng Python gọi `Popen.terminate()` để dừng child. Có thể nói lệnh ấy luôn gửi SIGTERM trên Windows và Linux không?

**Đáp án:** không. Trên POSIX, `terminate()` thường gửi **SIGTERM**. Trên Windows, Python thường sử dụng **TerminateProcess**, không có cùng ngữ nghĩa bắt tín hiệu/graceful cleanup. Với Windows service cần dùng **service control protocol**, với console cần xét **console control events** thích hợp.

### Bài 21 — Process đã chết nhưng socket vẫn còn owner

**Đề:** Parent server tạo child, child kế thừa socket FD. Parent chết. Có thể kết luận socket kernel chắc chắn đã đóng hoàn toàn không?

**Đáp án:** không. Child có thể còn **bản sao FD hợp lệ** giữ socket kernel sống; cần xác định tất cả owner và đóng theo cơ chế phù hợp. Kernel thu hồi **FD của process đã chết**, không tự xóa tài nguyên vẫn được process khác giữ.

### Bài 22 — Chọn giao thức shutdown cho worker có nhiều con

**Đề:** Thiết kế sơ bộ cách dừng một process quản lý bốn child workers và một queue. Yêu cầu: không nhận job mới sau shutdown, không mất job đã ACK nhưng chưa xử lý, thu mọi child và có deadline 20 giây.

**Gợi ý hướng giải:**

1. Khi có yêu cầu dừng, chuyển trạng thái **DRAINING** một lần.
2. Ngừng consume message mới; tránh ACK trước khi kết quả đã bền.
3. Với job đang xử lý, hoàn thành/checkpoint/requeue theo contract trong ngân sách thời gian.
4. Gửi stop request tới từng child qua cơ chế phù hợp, không chỉ cho PID cha.
5. Chờ/reap tất cả child, ghi exit reason.
6. Đóng queue connections và flush tài nguyên trong **ngân sách nhỏ hơn deadline**.
7. Nếu hết hạn, supervisor xử lý escalation; dữ liệu vẫn phải được khôi phục đúng khi process không cleanup kịp.

Không có một chính sách shutdown “chắc chắn không mất/không trùng bất kỳ công việc” chỉ bằng signal; cần **giao thức ACK, durable state và idempotency**.

### Bài 23 — Tín hiệu tới foreground process group

**Đề:** Một shell chạy ba process trong cùng foreground process group. Người dùng Ctrl+C và một process cài handler SIGINT để đặt cờ, hai process dùng hành động mặc định. Có chắc ba process kết thúc **cùng một thời điểm** không?

**Đáp án:** không. Tín hiệu có thể được gửi tới cả nhóm theo terminal job control, nhưng **mỗi process xử lý riêng**, được scheduler chạy vào thời điểm khác và có disposition khác nhau. Process có handler có thể drain rồi kết thúc muộn hơn; hai process còn lại có thể chấm dứt theo mặc định.

### Bài 24 — Kill -9 không dọn transaction nghiệp vụ

**Đề:** Một chương trình đã gửi email thông báo, sau đó bị SIGKILL trước khi ghi cờ `email_sent` vào DB. Khi chạy lại, ứng dụng thấy cờ chưa có. Vì sao chỉ thêm một `finally` không giải quyết triệt để lỗi?

**Đáp án:** `finally` không chạy vì SIGKILL, và email đã gửi không thể được kernel “rollback”. Cần **idempotency ở dịch vụ gửi, outbox pattern, trạng thái durable, deduplication hoặc cơ chế kiểm tra trước khi gửi lại** phù hợp. Graceful cleanup chỉ giúp những trường hợp có cơ hội chạy; crash consistency phải xử lý cả đường cưỡng bức.

### 18.1. Tự kiểm tra nhanh

**1. Tín hiệu khác callback hàm thường ở điểm nào?**  
Signal có thể được phân phối bất đồng bộ theo OS; code ứng dụng không kiểm soát chính xác thời điểm và không được tùy tiện gọi hàm không async-signal-safe trong handler C.

**2. Hai tín hiệu nào không thể catch/ignore/block theo POSIX?**  
`SIGKILL` và `SIGSTOP`.

**3. Vì sao SIGTERM phù hợp cho graceful shutdown?**  
Nó có thể được ứng dụng catch và chuyển thành yêu cầu dừng có kiểm soát; nhưng ứng dụng phải tự thiết kế drain, cleanup và deadline.

**4. Một zombie có đang dùng CPU để xử lý job không?**  
Không. Nó đã kết thúc và đang chờ cơ chế thu trạng thái thích hợp.

**5. Orphan có nhất thiết đã chết không?**  
Không. Nó có thể tiếp tục sống và được reparent.

**6. Khi nào cần `waitpid`?**  
Khi cha cần thu trạng thái của child đã kết thúc hoặc quan sát các thay đổi trạng thái theo options; không dùng signal như sự thay thế hoàn toàn.

**7. Kernel có xóa file tạm có tên khi process chết không?**  
Không phải mặc định. FD có thể bị đóng nhưng file vẫn còn.

**8. Có bảo đảm `atexit` chạy khi SIGKILL không?**  
Không.

**9. Vì sao không ACK message trước khi kết quả đã bền?**  
Crash sau ACK có thể khiến message không được giao lại dù nghiệp vụ chưa hoàn tất.

**10. Một lần gửi SIGTERM có đủ chứng minh child đã dừng không?**  
Không. Cần wait hoặc cách xác nhận trạng thái từ supervisor.

**11. Tại sao signal chuẩn không phù hợp làm hàng đợi công việc chính?**  
Nhiều lần phát sinh cùng loại khi pending có thể bị gộp, không bảo đảm mỗi message có một record riêng.

**12. Có thể suy Python callback chạy trong thread được signal phân phối không?**  
Không. Python-level handler thường được thực thi trong main thread của main interpreter theo cơ chế runtime.

**13. Tại sao shutdown handler chỉ nên đặt cờ?**  
Giảm rủi ro async-signal-unsafe/deadlock và chuyển công việc dọn dẹp sang ngữ cảnh bình thường có thể quản lý timeout/lỗi.

**14. SIGKILL có bảo đảm process biến mất ngay không?**  
Không có cam kết thời gian tức thì trong mọi trạng thái kernel wait.

**15. Có thể dùng nguyên logic SIGTERM POSIX cho Windows service không?**  
Không. Windows service có giao thức điều khiển và API lifecycle riêng.

**16. Một service đã commit DB nhưng client timeout có chắc request thất bại không?**  
Không. Client có thể không biết kết quả commit; cần idempotency và API kiểm tra trạng thái.

### 18.2. Checklist thiết kế shutdown đáng tin

Trước khi triển khai một service hoặc worker có quản lý process, hãy xác minh:

1. **Nguồn yêu cầu dừng:** signal POSIX, Windows service control, admin API hay orchestrator?
2. **Đúng process/thread:** main PID, process group, child tree, PID namespace và quyền điều khiển?
3. **Handler an toàn:** chỉ đặt cờ/wake-up, không blocking cleanup nguy hiểm trong handler cấp thấp?
4. **State machine rõ:** RUNNING, DRAINING, STOPPING, EXITED/FAILED, chuyển trạng thái idempotent?
5. **Ngừng nhận việc mới:** listener/consumer/readiness đã được cập nhật theo giao thức?
6. **Điểm dừng an toàn:** công việc đang chạy có thể finish, checkpoint, cancel hay retry ở đâu?
7. **Deadline:** có budget cho drain, join, flush và fallback trước grace period của supervisor?
8. **Tài nguyên:** file buffers, sockets, DB connections, locks, child workers và metrics được đóng đúng thứ tự?
9. **Exit status:** có phân biệt normal exit, error exit, signaled termination và forced shutdown?
10. **Reaping:** có wait/collect đầy đủ child, kể cả khi nhiều child chết gần nhau?
11. **Crash recovery:** idempotency, transactions, lease timeout, durable checkpoint và reconciliation có hoạt động khi SIGKILL/OOM?
12. **Quan sát:** có log shutdown state, in-flight jobs, timeout, child exit và supervisor-side events?
13. **Kiểm thử:** đã thử graceful, forced, concurrent, startup failure, child crash và recovery trong môi trường kiểm soát?
14. **Tính di động:** POSIX/Linux/Windows/container có adapter đúng và không giả định lẫn nhau?

### 18.3. Tổng kết

**Tín hiệu** là một cơ chế thông báo/điều khiển quan trọng trên POSIX, nhưng **không phải giao thức hoàn tất công việc**. Một `SIGTERM` có thể được ứng dụng bắt để yêu cầu dừng, còn `SIGKILL` buộc chấm dứt mà không cho handler cleanup cấp ứng dụng. `SIGSTOP` chỉ tạm dừng process; `SIGCHLD` thông báo về thay đổi trạng thái child nhưng không thay thế `waitpid`; và tín hiệu chuẩn có thể **bị gộp** nên không thích hợp làm queue tin cậy cho từng công việc.

**Kết thúc tiến trình** và **thu hồi tài nguyên** cũng là hai lớp khác nhau. Kernel thường thu không gian địa chỉ và đóng những FD/handles của process chết, nhưng vẫn có thể giữ **exit status chờ cha reap** (zombie), còn **process con đang sống** có thể trở thành orphan. Hơn nữa, kernel không tự **xóa file tạm có tên, đảo một DB commit, thu hồi email đã gửi hoặc hoàn tác tác dụng phụ ở dịch vụ khác**.

Vì vậy hệ thống đáng tin phải có cả hai đường: **graceful shutdown** cho tình huống có thể điều phối (đặt cờ, ngừng nhận việc, drain, commit/rollback, flush, close, join/reap, thoát có mã trạng thái) và **crash recovery** cho tình huống không có cơ hội cleanup (`SIGKILL`, OOM, lỗi máy, mất nguồn). Tính đúng không nằm ở việc “đã nhận tín hiệu”, mà ở **bất biến dữ liệu, trạng thái bền, hợp đồng IPC/queue, deadline và cách kiểm chứng kết quả**.

Tư duy đó kết nối trực tiếp chương **Hệ điều hành** với **lập trình hàm và mô-đun, logic về bất biến, vòng đời bộ nhớ, đồng thời, cấu trúc dữ liệu, mạng và cơ sở dữ liệu**. Khi hiểu rõ tiến trình đã dừng hay chưa, ai có quyền dừng, tài nguyên nào còn owner và tác dụng phụ nào đã được commit, ta có thể thiết kế chương trình **dừng đúng, phục hồi đúng và vận hành an toàn ngay cả khi sự cố xảy ra ở thời điểm bất kỳ**.
