# Vòng đời lắng nghe, chấp nhận, kết nối và đóng

Giao tiếp mạng thường bắt đầu bằng việc tạo một socket, gắn nó với một địa chỉ, đưa nó vào trạng thái lắng nghe hoặc chủ động kết nối tới peer. Khi kết nối được thiết lập, ứng dụng trao đổi dữ liệu qua socket đã kết nối. Cuối cùng, hai phía cần kết thúc luồng dữ liệu và giải phóng tài nguyên đúng cách.

Những bước này có quan hệ với nhau nhưng không phải cùng một thao tác. **Socket lắng nghe** nhận yêu cầu kết nối mới; **socket được chấp nhận** đại diện cho một kết nối cụ thể. Phía client gọi connect để yêu cầu thiết lập kết nối; phía server xử lý handshake và accept để lấy socket đã kết nối. Khi đóng, ứng dụng cần phân biệt ngừng nhận kết nối mới, ngừng gửi, ngừng nhận, đóng handle và hoàn tất đóng ở tầng giao thức.

Bài học thuộc chương **Mạng** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Nội dung tập trung vào vòng đời socket và kết nối ở mức runtime/hệ điều hành, cùng cách quản lý trạng thái, timeout, lỗi và shutdown an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả vòng đời cơ bản của socket phía server và client.
2. Phân biệt create, bind, listen, accept và connect.
3. Giải thích backlog và vai trò của hàng đợi kết nối đang chờ được accept.
4. Phân biệt listener socket với connected socket được trả về từ accept.
5. Mô tả blocking, nonblocking, readiness notification và asynchronous completion.
6. Giải thích các trạng thái kết nối và ý nghĩa của handshake ở mức khái niệm.
7. Phân biệt shutdown, close, half-close, graceful close và abortive close.
8. Thiết kế timeout, cancellation, retry và xử lý lỗi trong vòng đời kết nối.
9. Tổ chức graceful shutdown cho server đang có kết nối hoạt động.
10. Nhận diện lỗi ownership, descriptor reuse và race giữa close với I/O.
11. Đề xuất metrics và kiểm thử cho listener, connection và resource cleanup.

## 1. Socket và kết nối là hai khái niệm liên quan

**Socket** là một endpoint giao tiếp do hệ điều hành hoặc runtime cung cấp. Nó thường được đại diện trong ứng dụng bằng một handle, descriptor hoặc object. Socket có thể được dùng để lắng nghe kết nối, thiết lập kết nối hoặc gửi/nhận datagram tùy loại.

**Connection** là trạng thái giao tiếp giữa các endpoint theo một giao thức. Với giao thức hướng kết nối như TCP, kết nối có trạng thái thiết lập, trao đổi dữ liệu và đóng. Một socket đã được tạo không có nghĩa là kết nối đã được thiết lập.

### 1.1. Các vai trò phổ biến

- **Listening socket / listener:** socket server gắn với địa chỉ cục bộ và chờ yêu cầu kết nối.
- **Connected socket:** socket đại diện cho một kết nối cụ thể đã được thiết lập.
- **Client socket:** socket phía chủ động gọi connect.
- **Peer:** endpoint ở đầu bên kia của kết nối.
- **Local endpoint:** địa chỉ và cổng cục bộ của socket.
- **Remote endpoint:** địa chỉ và cổng của peer.
- **Handle/descriptor:** định danh mà ứng dụng dùng để thao tác với socket.

Listener và connected socket có thể cùng thuộc một tiến trình nhưng có vai trò và vòng đời riêng. Đóng listener không đồng nghĩa tất cả connected socket đang được phục vụ cũng tự đóng.

### 1.2. Vòng đời tổng quát

```mermaid
flowchart TD
    A["Tạo socket"] --> B{"Vai trò?"}
    B -->|Server| C["Bind địa chỉ cục bộ"]
    C --> D["Listen"]
    D --> E["Accept kết nối"]
    E --> F["Connected socket"]
    B -->|Client| G["Connect tới peer"]
    G --> H["Handshake / kết nối thành công"]
    H --> I["Connected socket"]
    F --> J["Trao đổi dữ liệu"]
    I --> J
    J --> K["Shutdown / close"]
    K --> L["Giải phóng handle và kết thúc vòng đời"]
```

Đây là mô hình khái quát cho kết nối hướng kết nối. Datagram socket có thể bind và gửi/nhận datagram mà không cần listen/accept theo mô hình này.

## 2. Tạo socket và cấu hình ban đầu

Ứng dụng thường bắt đầu bằng việc yêu cầu hệ điều hành tạo socket với các thuộc tính như:
- Address family: họ địa chỉ được dùng.
- Socket type: kiểu truyền dữ liệu, ví dụ stream hoặc datagram.
- Protocol: giao thức cụ thể nếu cần chỉ định.
- Flags: các tùy chọn như nonblocking hoặc close-on-exec nếu nền tảng hỗ trợ.

Sau khi tạo, socket tồn tại như một tài nguyên hệ thống. Việc tạo thành công chỉ cho biết endpoint cục bộ đã được cấp; nó chưa nhất thiết có địa chỉ cục bộ cụ thể, chưa lắng nghe và cũng chưa kết nối tới peer.

### 2.1. Cấu hình trước khi bind hoặc listen

Một số tùy chọn socket cần được thiết lập trước một mốc nhất định. Ví dụ:
- Tái sử dụng địa chỉ theo semantics của nền tảng.
- Đặt chế độ nonblocking.
- Cấu hình kích thước buffer gửi/nhận.
- Bật keepalive hoặc các tùy chọn giao thức.
- Thiết lập giới hạn hoặc policy liên quan tới connection.

Thứ tự cấu hình quan trọng vì một số option chỉ có hiệu lực trước bind/listen hoặc trước khi kết nối được thiết lập. Semantics của từng option phụ thuộc hệ điều hành và API; không nên giả định cùng tên option luôn có cùng hành vi trên mọi nền tảng.

### 2.2. Bind

**Bind** gắn socket với một địa chỉ cục bộ, thường gồm địa chỉ IP và cổng đối với socket mạng IP.

Phía server thường bind vào địa chỉ mà nó muốn nhận kết nối. Địa chỉ có thể là:
- Một địa chỉ interface cụ thể.
- Địa chỉ wildcard để lắng nghe trên nhiều interface phù hợp.
- Một cổng cụ thể.
- Cổng do hệ điều hành chọn nếu API cho phép yêu cầu cổng tạm.

Bind có thể thất bại nếu địa chỉ không tồn tại, cổng đã được sử dụng theo quy tắc hiện hành, quyền không đủ hoặc giới hạn tài nguyên bị chạm tới.

### 2.3. Bind không phải listen

Bind chỉ gắn địa chỉ cho socket. Với socket hướng kết nối phía server, ứng dụng còn cần gọi listen để chuyển socket sang vai trò nhận yêu cầu kết nối. Một socket đã bind nhưng chưa listen chưa phải listener hoàn chỉnh.

## 3. Listen và backlog

**Listen** yêu cầu hệ thống đưa socket hướng kết nối vào trạng thái chấp nhận yêu cầu kết nối đến. Sau đó, server có thể gọi accept để lấy từng kết nối đã được thiết lập hoặc đã sẵn sàng theo semantics của hệ điều hành.

### 3.1. Backlog là gì?

Backlog là tham số gợi ý/giới hạn liên quan tới số kết nối đang chờ được ứng dụng accept. Cách kernel áp dụng backlog và tổ chức các hàng đợi phụ thuộc hệ điều hành, phiên bản và giao thức.

Ở một số hệ thống, cần phân biệt:
- Yêu cầu kết nối đang trong quá trình handshake.
- Kết nối đã hoàn tất handshake và đang chờ ứng dụng accept.

Không nên coi backlog là giới hạn tổng số kết nối đang hoạt động của server. Nó chủ yếu liên quan tới các kết nối chưa được ứng dụng lấy ra khỏi hàng đợi chờ.

### 3.2. Backlog quá nhỏ

Nếu ứng dụng accept chậm hoặc bị block lâu, hàng đợi có thể đầy. Kết nối mới có thể bị trì hoãn, từ chối hoặc xử lý theo policy của kernel và giao thức. Hệ quả quan sát từ client có thể là timeout, retry hoặc lỗi kết nối.

### 3.3. Backlog quá lớn

Tăng backlog có thể hấp thụ burst kết nối tốt hơn, nhưng không giải quyết việc server không đủ worker, CPU hoặc tài nguyên để phục vụ các kết nối đã accept. Queue lớn cũng có thể che dấu tình trạng downstream quá tải và làm thời gian chờ tăng.

Backlog cần được chọn cùng với năng lực accept loop, giới hạn file descriptor, worker pool, memory budget và tốc độ xử lý kết nối.

```mermaid
flowchart LR
    C["Client requests"] --> H["Kernel connection handling"]
    H --> P["Pending / completed connection queue"]
    P --> A["Server accept loop"]
    A --> W["Worker / connection handler"]
    P -.->|"queue đầy"| R["Delay / reject / retry tùy hệ thống"]
```

## 4. Accept: lấy một kết nối mới

**Accept** lấy một kết nối đang chờ từ listener. Với API socket truyền thống, accept thường trả về một socket mới đại diện cho kết nối cụ thể cùng thông tin peer. Listener vẫn tiếp tục tồn tại để nhận những kết nối tiếp theo.

### 4.1. Listener và accepted socket

| Thuộc tính | Listening socket | Accepted/connected socket |
| --- | --- | --- |
| Vai trò | Nhận yêu cầu kết nối mới. | Trao đổi dữ liệu với một peer cụ thể. |
| Địa chỉ | Địa chỉ local mà server bind. | Local và remote endpoint của kết nối. |
| API thường dùng | listen, accept. | read/recv, write/send, shutdown, close. |
| Số lượng | Thường một hoặc một nhóm listener cho dịch vụ. | Có thể có nhiều socket cho nhiều client. |
| Đóng | Ngừng nhận kết nối mới qua listener đó. | Kết thúc một kết nối cụ thể. |

Không được dùng listener để đọc payload của mọi client như thể listener chính là từng connection. Socket trả về từ accept có trạng thái và handle riêng.

### 4.2. Accept loop

Server thường lặp gọi accept:
1. Chờ kết nối tới.
2. Lấy connected socket mới.
3. Giao socket cho worker hoặc connection manager.
4. Quay lại chờ kết nối tiếp theo.

```mermaid
flowchart TD
    A["Listener đang listen"] --> B["Accept"]
    B --> C{"Có kết nối?"}
    C -->|Có| D["Nhận connected socket"]
    D --> E["Giao cho handler / worker"]
    E --> A
    C -->|Chưa có, nonblocking| F["Chờ readiness / completion"]
    F --> B
    C -->|Lỗi| G["Phân loại lỗi và áp dụng policy"]
    G --> A
```

Trong chế độ blocking, accept có thể chờ cho tới khi có kết nối hoặc lỗi. Trong chế độ nonblocking, nếu chưa có kết nối, API có thể trả trạng thái tương đương would-block; ứng dụng cần chờ readiness hoặc thử lại theo event loop.

### 4.3. Accept không đồng nghĩa ứng dụng đã xử lý client

Accept chỉ tạo hoặc lấy socket kết nối. Sau đó ứng dụng vẫn cần:
- Cấu hình option cần thiết trên socket mới.
- Xác thực hoặc thực hiện handshake tầng ứng dụng.
- Tạo connection context.
- Đăng ký vào event loop hoặc giao worker.
- Áp dụng timeout và giới hạn tài nguyên.
- Xử lý lỗi nếu handler khởi tạo thất bại.

Một server có thể accept nhanh nhưng xử lý chậm. Cần đo riêng tốc độ accept và tốc độ hoàn tất handshake/ứng dụng.

### 4.4. Lỗi trong accept loop

Các lỗi có thể gồm:
- Listener đã bị đóng.
- Tạm thời chưa có kết nối.
- Hệ thống hết descriptor hoặc tài nguyên.
- Lỗi mạng tạm thời.
- Listener bị hủy trong quá trình shutdown.
- Lỗi cấu hình hoặc địa chỉ.

Không nên retry vô hạn với mọi lỗi. Một số lỗi là tạm thời, một số yêu cầu tạo lại listener, và một số là tín hiệu shutdown có chủ đích.

## 5. Client connect và quá trình thiết lập kết nối

Phía client thường tạo socket rồi gọi **connect** để yêu cầu kết nối tới endpoint từ xa.

### 5.1. Connect đồng bộ

Với API blocking, connect có thể giữ thread chờ quá trình thiết lập kết nối hoặc thất bại. Thời gian chờ phụ thuộc mạng, peer, timeout và policy hệ điều hành.

Khi connect thành công, socket có thể được dùng để gửi/nhận dữ liệu theo giao thức. Thành công ở tầng TCP chưa có nghĩa dịch vụ ứng dụng đã sẵn sàng hoặc người dùng đã được xác thực.

### 5.2. Connect bất đồng bộ hoặc nonblocking

Với socket nonblocking, connect có thể trả về ngay trong khi quá trình thiết lập vẫn đang diễn ra. Runtime đăng ký chờ writable/readiness hoặc completion theo API. Khi được báo có thể tiếp tục, ứng dụng cần kiểm tra kết quả connect bằng cơ chế mà nền tảng quy định.

Một sự kiện writable không tự nó chứng minh kết nối thành công; nó có thể báo quá trình connect đã kết thúc với thành công hoặc lỗi. Bỏ qua bước kiểm tra kết quả có thể khiến ứng dụng coi một socket thất bại là đã kết nối.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Runtime
    participant N as Network / peer
    C->>R: Tạo socket và connect
    R-->>C: Đang kết nối / pending
    R->>N: Thực hiện kết nối
    N-->>R: Handshake thành công hoặc lỗi
    R-->>C: Readiness / completion
    C->>R: Kiểm tra kết quả connect
    R-->>C: Connected hoặc lỗi
```

### 5.3. Handshake

Với TCP, thiết lập kết nối có handshake để hai endpoint đồng bộ trạng thái và tham số giao thức. Ứng dụng thường không trực tiếp điều khiển từng gói handshake; hệ điều hành thực hiện phần lớn công việc này.

Sau TCP connect, ứng dụng có thể còn cần handshake ở tầng cao hơn, ví dụ TLS hoặc protocol riêng. Vì vậy cần phân biệt:
- Socket đã tạo.
- TCP connection đã thiết lập.
- TLS/session handshake đã hoàn tất.
- Ứng dụng đã xác thực và sẵn sàng phục vụ.

### 5.4. Timeout và retry

Connect có thể mất thời gian hoặc thất bại. Client nên có:
- Connect timeout.
- Deadline tổng cho cả thao tác.
- Chính sách retry có backoff.
- Giới hạn số lần thử.
- Xử lý cancellation.
- Phân biệt lỗi tạm thời và lỗi cấu hình/đích không hợp lệ.

Retry connect không bảo đảm thao tác tầng ứng dụng trước đó chưa xảy ra. Nếu client mất kết nối sau khi gửi request, cần idempotency hoặc cơ chế truy vấn trạng thái để tránh lặp side effect.

## 6. Trạng thái kết nối và vòng đời dữ liệu

Với TCP, kernel quản lý state machine của kết nối. Ứng dụng thường thấy các kết quả như connected, EOF, lỗi I/O hoặc close, thay vì trực tiếp điều khiển mọi trạng thái nội bộ.

### 6.1. Các trạng thái khái niệm

- **Created:** socket được tạo.
- **Bound:** socket gắn với địa chỉ local.
- **Listening:** server chờ kết nối.
- **Connecting:** client đang thiết lập kết nối.
- **Established:** kết nối đã thiết lập và có thể trao đổi dữ liệu.
- **Half-closed:** một chiều gửi hoặc nhận đã được kết thúc, chiều còn lại có thể vẫn hoạt động.
- **Closing:** hai bên đang hoàn tất đóng theo giao thức.
- **Closed:** kết nối không còn dùng được theo hợp đồng.
- **Failed:** thiết lập hoặc trao đổi thất bại.

Đây là trạng thái ở mức ứng dụng/runtime. TCP có state machine chi tiết hơn và tên trạng thái kernel không nhất thiết khớp hoàn toàn.

### 6.2. State machine khái quát

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Bound: bind
    Bound --> Listening: listen
    Listening --> Accepted: accept kết nối
    Created --> Connecting: connect
    Connecting --> Established: handshake thành công
    Accepted --> Established: kết nối được giao cho ứng dụng
    Connecting --> Failed: timeout / lỗi
    Listening --> Closing: ngừng nhận mới
    Established --> HalfClosed: shutdown một chiều
    Established --> Closing: close
    HalfClosed --> Closing: đóng chiều còn lại
    Closing --> Closed: hoàn tất theo giao thức
    Failed --> Closed: cleanup
    Closed --> [*]
```

Sơ đồ gom nhiều trạng thái server/client vào một mô hình học tập. Một listener có thể vẫn sống trong khi nhiều accepted connection lần lượt đi qua Established và Closed.

### 6.3. Kết nối không phải một lần gửi dữ liệu

Sau khi thiết lập, một stream socket cung cấp luồng byte. Một lần send không nhất thiết tương ứng một lần recv ở phía bên kia; dữ liệu có thể được chia nhỏ hoặc gom lại. Protocol tầng ứng dụng cần framing như length prefix, delimiter hoặc cấu trúc message riêng.

Vì vậy, lifecycle connection và lifecycle message là hai lớp khác nhau. Một kết nối có thể truyền nhiều message cho tới khi một bên kết thúc hoặc lỗi.

## 7. Trao đổi dữ liệu và trạng thái EOF

Trong khi kết nối hoạt động, hai phía có thể gửi và nhận độc lập theo giao thức. Các thao tác có thể blocking, nonblocking hoặc bất đồng bộ.

### 7.1. EOF

Với stream hướng kết nối, khi peer đóng chiều gửi một cách graceful, phía còn lại thường quan sát được EOF sau khi đã đọc hết dữ liệu còn trong buffer nhận. EOF cho biết peer không còn gửi byte mới trên chiều đó.

EOF không nhất thiết có nghĩa chiều gửi của local endpoint cũng đã đóng. Một kết nối có thể ở trạng thái half-close.

### 7.2. EOF khác với lỗi

- EOF thường là kết thúc luồng gửi của peer theo giao thức.
- Reset hoặc lỗi I/O báo kết nối bị kết thúc bất thường hoặc thao tác không thể tiếp tục.
- Would-block báo hiện tại chưa có dữ liệu/khả năng tiến triển trong chế độ nonblocking.
- Timeout báo quá thời hạn chờ theo policy của ứng dụng hoặc API.

Không nên coi mọi trường hợp recv trả về không có payload là EOF; cần đọc đúng semantics của API.

### 7.3. Readiness và completion

- **Readiness notification:** socket có thể đọc/ghi mà không block theo điều kiện tại thời điểm thông báo; ứng dụng vẫn phải gọi thao tác và xử lý partial result/would-block.
- **Completion notification:** một thao tác I/O đã được submit và sau đó hệ thống báo thao tác hoàn tất cùng kết quả.

Hai mô hình khác nhau. Readiness không có nghĩa dữ liệu của một message hoàn chỉnh đã sẵn sàng; completion không có nghĩa toàn bộ yêu cầu ứng dụng lớn hơn đã hoàn tất nếu API cho phép partial transfer.

## 8. Shutdown, close và half-close

Đóng kết nối mạng không chỉ là xóa một biến hoặc giải phóng một object. Cần phân biệt việc ngừng gửi/nhận ở tầng socket với việc giải phóng handle cục bộ và quá trình đóng giao thức ở hai endpoint.

### 8.1. Shutdown

Shutdown thường cho phép vô hiệu hóa một hoặc cả hai chiều giao tiếp:
- Ngừng gửi.
- Ngừng nhận.
- Ngừng cả gửi và nhận.

Với TCP, shutdown chiều gửi có thể phát tín hiệu kết thúc luồng gửi (FIN) sau dữ liệu đã xếp hàng theo semantics của hệ thống. Ứng dụng vẫn có thể tiếp tục đọc chiều nhận nếu chỉ shutdown chiều gửi.

### 8.2. Half-close

**Half-close** là trạng thái một chiều của kết nối đã kết thúc nhưng chiều còn lại vẫn hoạt động. Ví dụ client gửi hết request rồi shutdown chiều gửi; server nhận EOF ở request stream nhưng vẫn có thể gửi response.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Gửi request
    C->>S: Shutdown chiều gửi
    Note over C,S: Server nhận EOF ở chiều request
    S->>C: Gửi response
    C->>S: Tiếp tục đọc response
    S->>C: Đóng chiều gửi khi hoàn tất
```

Half-close hữu ích khi giao thức cần một phía báo “tôi đã gửi xong” nhưng vẫn muốn nhận dữ liệu còn lại. Không phải mọi loại socket hoặc protocol đều có semantics half-close giống TCP.

### 8.3. Close

Close giải phóng handle/descriptor hoặc giảm reference tới socket theo mô hình hệ điều hành. Khi không còn reference và không còn hoạt động cần thiết, tài nguyên cục bộ được thu hồi theo quy tắc hệ thống.

Close không nhất thiết:
- Chứng minh peer đã nhận hết dữ liệu ứng dụng mong muốn.
- Bảo đảm dữ liệu đã bền vững ở phía peer.
- Chờ mọi thao tác bất đồng bộ hoàn tất nếu API không quy định.
- Kết thúc ngay mọi trạng thái TCP trong kernel.
- Đóng các bản sao handle khác đang cùng tham chiếu socket.

Nếu descriptor được duplicate hoặc chia sẻ qua process, đóng một reference không nhất thiết kết thúc socket underlying.

### 8.4. Graceful close và abortive close

**Graceful close** cho phép dữ liệu đã gửi được xử lý theo giao thức đóng bình thường, thường có trao đổi FIN/ACK ở TCP. **Abortive close** kết thúc bất thường, có thể làm peer quan sát reset và mất dữ liệu chưa được chuyển theo hợp đồng.

Cách đóng abortive có thể được kích hoạt bởi tùy chọn socket hoặc điều kiện hệ thống. Không nên dùng như cách “dọn nhanh” mặc định nếu ứng dụng cần đảm bảo xử lý dữ liệu cuối.

### 8.5. FIN và RST ở mức khái niệm

- **FIN** biểu thị một endpoint không còn gửi thêm dữ liệu trên chiều đó.
- **RST** biểu thị kết thúc/reset kết nối bất thường theo giao thức.

FIN cho phép đóng có trình tự; RST thường khiến thao tác đang chờ thất bại và peer nhận lỗi/reset. Ứng dụng cần phân biệt graceful EOF với lỗi kết nối khi xử lý protocol.

### 8.6. TIME_WAIT

Trong TCP, một endpoint có thể ở trạng thái TIME_WAIT sau khi đóng để xử lý các segment trễ và bảo đảm an toàn cho việc tái sử dụng cặp endpoint theo quy tắc giao thức. Đây là trạng thái kernel, không có nghĩa ứng dụng vẫn phải giữ socket handle mở để tiếp tục gửi dữ liệu.

Thời gian và hành vi cụ thể phụ thuộc stack TCP và hệ điều hành. Không nên xử lý TIME_WAIT bằng cách tùy tiện thay đổi option tái sử dụng địa chỉ mà không hiểu semantics và rủi ro.

## 9. Quản lý ownership của listener và connection

Một server thường có ít nhất hai lớp ownership:
- Server component sở hữu listener.
- Connection handler hoặc connection manager sở hữu từng accepted socket.

Việc tách ownership giúp shutdown listener mà không vô tình đóng tất cả connection đang phục vụ, hoặc ngược lại.

### 9.1. Một listener, nhiều connection

```mermaid
flowchart TD
    S["Server component"] --> L["Listening socket"]
    L --> A["Accept loop"]
    A --> C1["Connection 1"]
    A --> C2["Connection 2"]
    A --> C3["Connection 3"]
    C1 --> H1["Handler 1"]
    C2 --> H2["Handler 2"]
    C3 --> H3["Handler 3"]
    S --> M["Connection manager"]
    M --> C1
    M --> C2
    M --> C3
```

Listener chỉ nhận kết nối mới. Connection manager theo dõi các socket đang hoạt động và điều phối shutdown/drain.

### 9.2. Ownership transfer sau accept

Khi accept trả về socket mới, server cần xác định ai sở hữu socket:
- Accept loop tự xử lý và đóng.
- Chuyển quyền sở hữu cho worker.
- Đăng ký vào connection manager rồi worker mượn.
- Đưa vào event loop với một connection context.

Nếu accept thành công nhưng bước giao cho worker thất bại, socket mới vẫn cần được đóng. Nếu ownership chuyển thành công, accept loop không nên tiếp tục đóng socket đó theo cleanup của chính nó.

### 9.3. Descriptor reuse và stale handle

Một descriptor số nguyên có thể được tái sử dụng sau khi close. Nếu một luồng giữ số descriptor cũ rồi dùng sau khi luồng khác đã đóng, số đó có thể đại diện cho tài nguyên hoàn toàn khác.

Các biện pháp:
- Dùng wrapper/handle có trạng thái và ownership rõ.
- Đồng bộ close với thao tác đang chạy.
- Hủy hoặc drain task trước khi release.
- Không chia sẻ raw descriptor mà thiếu giao thức lifetime.
- Dùng generation hoặc token nếu tầng quản lý cần phát hiện handle cũ.

### 9.4. Close race

Một luồng đang đọc socket trong khi luồng khác close có thể gặp kết quả phụ thuộc nền tảng và thời điểm. Có thể nhận lỗi, bị đánh thức hoặc tương tác với handle đã được tái sử dụng nếu thiết kế không quản lý lifetime đúng.

Một giao thức an toàn thường:
1. Chuyển connection sang trạng thái Closing.
2. Ngăn submit I/O mới.
3. Hủy hoặc chờ I/O đang chạy theo API.
4. Đợi handler ngừng truy cập socket.
5. Shutdown/close handle.
6. Xóa connection khỏi registry.

## 10. Timeout, cancellation và retry

### 10.1. Connect timeout

Connect timeout giới hạn thời gian chờ thiết lập kết nối. Hết hạn cần hủy hoặc đóng socket theo hợp đồng API, vì socket có thể vẫn đang trong trạng thái kết nối pending.

Không nên tái sử dụng socket connect thất bại/pending cho một lần connect khác nếu API không cho phép. Thông thường cần tạo socket mới theo quy tắc nền tảng.

### 10.2. Read/write timeout

Read/write timeout giới hạn thời gian một thao tác chờ tiến triển. Cần phân biệt:
- Timeout của một lần I/O.
- Deadline tổng của request.
- Idle timeout của connection.
- Keepalive/probe timeout ở tầng transport.

Một thao tác timeout không nhất thiết làm connection tự đóng. Ứng dụng cần quyết định retry, tiếp tục, hủy request hoặc đóng connection.

### 10.3. Cancellation

Cancellation có thể là yêu cầu dừng một thao tác hoặc một connection handler. Cần xác định:
- API có hủy được thao tác I/O đang pending không?
- Completion sau cancellation được báo thế nào?
- Buffer có còn được hệ thống sử dụng không?
- Socket còn hợp lệ cho thao tác tiếp theo không?
- Ai chịu trách nhiệm close?

Không được giải phóng buffer hoặc socket chỉ vì đã gửi cancel; phải theo dõi trạng thái hoàn tất/hủy của thao tác.

### 10.4. Retry và kết quả không chắc chắn

Nếu kết nối bị đứt sau khi client gửi request nhưng trước khi nhận response, client không biết server đã xử lý hay chưa. Retry có thể tạo side effect trùng.

Các giải pháp có thể gồm:
- Idempotency key.
- Request ID và truy vấn trạng thái.
- Transaction hoặc deduplication phía server.
- Retry chỉ với thao tác được định nghĩa idempotent.
- Backoff và giới hạn retry.

Retry connect khác retry request. Kết nối mới có thể thiết lập thành công nhưng không giải quyết sự không chắc chắn của request cũ.

## 11. Graceful shutdown của server

Một server đang chạy có listener và có thể có nhiều connection đang xử lý. Shutdown tốt cần dừng nhận việc mới, cho công việc hiện tại cơ hội hoàn tất theo deadline, rồi giải phóng tài nguyên.

### 11.1. Trình tự shutdown khái quát

1. Chuyển service sang trạng thái Draining.
2. Ngừng quảng bá endpoint hoặc ngừng nhận traffic mới ở lớp điều phối.
3. Ngừng accept kết nối mới và đóng listener theo cách đánh thức accept loop.
4. Đánh dấu connection hiện có là draining nếu protocol hỗ trợ.
5. Ngừng nhận request mới trên connection hoặc từ chối request mới.
6. Chờ request đang xử lý và I/O pending hoàn tất.
7. Gửi response/flush dữ liệu còn cần gửi theo deadline.
8. Shutdown/close các connection còn lại theo policy.
9. Dừng worker, event loop và timer liên quan.
10. Giải phóng registry, pool và tài nguyên của server.

Trình tự thực tế phụ thuộc kiến trúc. Ví dụ, có hệ thống cần bỏ khỏi load balancer trước khi đóng listener; hệ thống khác dùng listener nội bộ hoặc supervisor điều phối.

### 11.2. Shutdown có deadline

Graceful shutdown không nên chờ vô hạn. Có thể chia:
- Grace period: cho request hiện tại hoàn tất.
- Cancellation phase: yêu cầu dừng công việc quá hạn.
- Forced close: đóng connection còn tồn tại.
- Final cleanup: giải phóng worker và metadata.

Timeout cần được truyền xuống các tầng con để một handler không tiếp tục chờ vô hạn sau khi parent đã hết deadline.

### 11.3. Listener đóng trong khi accept đang chờ

Nếu accept loop đang block, server cần một cơ chế đánh thức nó khi shutdown. Tùy nền tảng, đóng listener, dùng cancellation handle, event riêng hoặc cơ chế wakeup khác có thể được sử dụng. Kết quả accept sau đó cần được phân loại là shutdown dự kiến thay vì log như lỗi nghiêm trọng.

### 11.4. Connection draining

Một số protocol cho phép server ngừng nhận request mới nhưng giữ connection để response đang chạy hoàn tất. Với connection multiplexed, cần phân biệt stream/request đang hoạt động và connection tổng thể. Đóng connection ngay có thể làm mất nhiều request đang chạy.

## 12. TLS và các tầng handshake

Trong hệ thống có TLS, TCP connection và TLS session là hai lớp vòng đời khác nhau.

Thông thường:
1. Socket TCP được thiết lập.
2. TLS handshake xác thực peer và thương lượng tham số bảo mật.
3. Ứng dụng trao đổi dữ liệu qua TLS record layer.
4. TLS shutdown/close alert được gửi theo hợp đồng.
5. Socket transport được đóng.

TCP connect thành công không có nghĩa TLS handshake thành công. Tương tự, đóng TCP socket mà không thực hiện quy trình đóng TLS phù hợp có thể khiến peer thấy kết thúc bất thường hoặc không nhận được thông tin kết thúc phiên.

TLS handshake và close alert có thể có timeout, lỗi chứng thư, cancellation và dữ liệu còn pending riêng. Ứng dụng cần quản lý cả hai lớp.

## 13. Đo lường vòng đời kết nối

Để hiểu server có đang accept và đóng đúng cách hay không, cần theo dõi metrics theo từng giai đoạn.

### 13.1. Metrics listener

- Số listener đang hoạt động.
- Địa chỉ/port bind thành công.
- Số lần accept thành công và thất bại.
- Tốc độ accept theo thời gian.
- Số lỗi do tài nguyên hoặc descriptor.
- Thời gian accept loop bị chờ.
- Số kết nối đang pending nếu nền tảng cung cấp.

### 13.2. Metrics connection

- Active connection count.
- Connect success/failure/timeout.
- Thời gian từ connect tới established.
- Thời gian từ accept tới application-ready.
- Số connection idle và busy.
- Số lần EOF, reset và timeout.
- Bytes gửi/nhận.
- Số request đang chạy trên mỗi connection.
- Tuổi connection và thời gian idle.
- Close reason và thời gian drain.

### 13.3. Metrics shutdown

- Thời gian từ bắt đầu draining tới listener closed.
- Số connection còn hoạt động tại deadline.
- Số request hoàn tất, bị hủy và bị forced close.
- Số I/O pending sau cancellation.
- Số descriptor còn mở sau cleanup.
- Số lỗi close và cleanup.

Metrics cần gắn với connection ID hoặc trace ID đã được quản lý an toàn; tránh log raw payload hoặc thông tin nhạy cảm không cần thiết.

## 14. Kiểm thử vòng đời listener và connection

Một bài test chỉ xác nhận client kết nối được chưa đủ. Cần kiểm tra cả đường thành công, lỗi, tải, timeout và shutdown.

### 14.1. Kịch bản server

- Tạo, bind và listen thành công.
- Bind vào địa chỉ không tồn tại hoặc cổng đã dùng.
- Nhiều client kết nối cùng lúc.
- Accept loop bị chậm hoặc tạm dừng.
- Backlog chịu burst kết nối.
- Worker không nhận được socket sau accept.
- Listener đóng khi accept đang chờ.
- Server shutdown khi có connection idle.
- Server shutdown khi request đang chạy.
- Server shutdown khi I/O pending.
- Grace period hết hạn và forced close.

### 14.2. Kịch bản client

- Connect thành công.
- Connect timeout.
- Peer từ chối hoặc reset.
- Nonblocking connect hoàn tất thành công và thất bại.
- Read nhận partial data.
- Read nhận EOF sau half-close.
- Write partial hoặc would-block.
- Timeout/cancel trong lúc I/O.
- Mất kết nối sau khi request đã gửi nhưng response chưa tới.
- Retry với và không có idempotency.

### 14.3. Kịch bản ownership và race

- Connection được accept nhưng bước tạo handler thất bại.
- Worker và manager cùng yêu cầu close.
- Close trong khi read/write đang pending.
- Descriptor được tái sử dụng sau close.
- Connection bị xóa khỏi registry trong lúc callback đang chạy.
- Shutdown lặp lại nhiều lần.
- Một connection handler bị lỗi nhưng listener vẫn cần tiếp tục accept.

### 14.4. Công cụ và quan sát

Có thể dùng:
- Connection tracing và request correlation ID.
- OS socket/descriptor metrics.
- Runtime task/worker metrics.
- Packet capture khi cần phân tích handshake hoặc FIN/RST.
- Fault injection cho delay, reset và timeout.
- Load test để tạo burst connection.
- Leak detection cho descriptor và handle.
- State transition log với connection ID.

Cần tránh kết luận chỉ từ số connection hiện tại. Một server có thể có ít active connection nhưng backlog đang đầy, hoặc có nhiều socket ở trạng thái kernel closing không còn được ứng dụng quản lý trực tiếp.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Bind là server đã lắng nghe." | Bind gắn địa chỉ; socket hướng kết nối phía server còn cần listen. |
| "Listener cũng là socket dùng trao đổi dữ liệu với client." | Accept thường trả về connected socket riêng cho từng peer. |
| "Đóng listener sẽ đóng mọi connection đã accept." | Listener và accepted socket có vòng đời riêng; connection manager phải cleanup các socket đang hoạt động. |
| "Accept thành công nghĩa ứng dụng đã sẵn sàng." | Accept chỉ lấy connection; handler, xác thực và protocol handshake có thể còn phía sau. |
| "Backlog là giới hạn tổng số client đang kết nối." | Backlog liên quan tới kết nối đang chờ được accept; active connection có quản lý riêng. |
| "Socket writable sau nonblocking connect nghĩa là connect thành công." | Cần kiểm tra kết quả connect theo API; readiness có thể báo cả trường hợp lỗi đã hoàn tất. |
| "Một lần send tương ứng một lần recv." | Stream là luồng byte; message framing thuộc protocol ứng dụng. |
| "EOF nghĩa cả hai chiều đã đóng." | EOF thường báo peer đã kết thúc chiều gửi; local vẫn có thể gửi trong half-close. |
| "Close bảo đảm peer nhận hết dữ liệu." | Close không tự chứng minh dữ liệu ứng dụng đã được peer xử lý; cần protocol acknowledgment nếu yêu cầu. |
| "Close giải phóng ngay mọi trạng thái TCP." | Kernel có thể tiếp tục xử lý FIN, retransmission hoặc TIME_WAIT sau khi handle ứng dụng đóng. |
| "Cancel I/O nghĩa buffer không còn được dùng." | Cần completion/cancellation confirmation theo hợp đồng trước khi reuse buffer. |
| "Retry request sau disconnect luôn an toàn." | Server có thể đã thực hiện side effect; cần idempotency hoặc truy vấn trạng thái. |
| "Server shutdown chỉ cần đóng listener." | Cần drain/cancel connection, request, worker và I/O đang chạy. |
| "TIME_WAIT nghĩa ứng dụng quên đóng socket." | TIME_WAIT là trạng thái TCP trong kernel sau một quy trình đóng nhất định. |

## 16. Bài tập tự kiểm tra

### Bài 1. Bind và listen

Một server tạo socket, bind vào cổng rồi chờ client kết nối nhưng chưa gọi listen.

- Những bước nào đã hoàn tất?
- Vì sao socket chưa trở thành listener hoàn chỉnh?
- Tiếp theo cần làm gì?

**Gợi ý:** Socket đã tạo và bind địa chỉ; với socket hướng kết nối cần listen trước khi accept yêu cầu kết nối.

### Bài 2. Listener và accepted socket

Một server accept ba client rồi đóng listener.

- Ba connected socket có nhất thiết bị đóng theo không?
- Thành phần nào nên sở hữu từng socket?
- Làm thế nào để server tiếp tục phục vụ các connection hiện có trong lúc ngừng nhận client mới?

**Gợi ý:** Listener và accepted socket độc lập về vai trò/lifetime. Connection manager hoặc handler sở hữu accepted socket; đóng listener ngừng accept mới nhưng các connection hiện có có thể tiếp tục.

### Bài 3. Nonblocking connect

Một client gọi connect nonblocking, nhận trạng thái pending rồi nhận sự kiện writable.

- Có thể kết luận connect thành công ngay không?
- Cần kiểm tra điều gì?
- Nếu timeout xảy ra, socket được xử lý thế nào?

**Gợi ý:** Writable chỉ cho biết quá trình connect đã có kết quả; kiểm tra socket error/result theo API. Khi timeout, hủy/close socket theo hợp đồng và không tái sử dụng tùy tiện.

### Bài 4. Half-close

Client gửi request xong shutdown chiều gửi. Server nhận EOF nhưng vẫn gửi response.

- Vì sao server vẫn có thể gửi?
- EOF báo điều gì?
- Khi nào hai phía mới đóng hoàn toàn?

**Gợi ý:** Chỉ chiều gửi của client kết thúc; chiều server-to-client vẫn hoạt động. Sau khi response và dữ liệu cần thiết hoàn tất, hai phía đóng chiều còn lại theo giao thức.

### Bài 5. Close race

Một thread close socket trong khi thread khác có I/O pending.

- Rủi ro nào có thể xuất hiện?
- Cần điều phối cancellation và completion ra sao?
- Vì sao raw descriptor có thể nguy hiểm sau close?

**Gợi ý:** I/O có thể thất bại hoặc còn tham chiếu buffer; descriptor số có thể được tái sử dụng. Ngừng thao tác mới, cancel/drain I/O, đợi completion rồi close; dùng ownership/handle wrapper.

### Bài 6. Graceful shutdown

Server có 500 active connections khi nhận tín hiệu shutdown.

- Vì sao không nên chỉ close listener rồi kết thúc process ngay?
- Hãy nêu các phase shutdown.
- Cần deadline và forced close trong trường hợp nào?

**Gợi ý:** Request đang chạy có thể mất response và buffer/worker chưa cleanup. Draining, stop accept, ngừng request mới, chờ request/I/O, flush, close; forced close khi grace period hết.

### Bài 7. Retry sau disconnect

Client gửi lệnh tạo đơn hàng, kết nối bị reset trước khi nhận response.

- Client có biết đơn hàng đã được tạo không?
- Vì sao retry có thể tạo đơn trùng?
- Nêu cơ chế để retry an toàn hơn.

**Gợi ý:** Kết quả không chắc chắn; server có thể đã commit. Dùng idempotency key, request ID và tra cứu trạng thái hoặc deduplication phía server.

### Bài 8. Backlog và accept loop

Server có backlog lớn nhưng accept loop bị chặn bởi một tác vụ xử lý chậm.

- Backlog lớn giúp gì?
- Nó không giải quyết vấn đề nào?
- Nên tách trách nhiệm accept và xử lý connection ra sao?

**Gợi ý:** Backlog hấp thụ burst pending connection trong giới hạn hệ thống, nhưng không tăng năng lực worker. Accept loop nên lấy socket nhanh rồi giao cho connection manager/worker có bounded queue và backpressure.

## Ghi nhớ

- Socket là endpoint/tài nguyên; connection là trạng thái giao tiếp giữa các endpoint.
- Vòng đời server hướng kết nối thường gồm create, configure, bind, listen, accept; client thường create, connect, handshake rồi trao đổi dữ liệu.
- Listener và accepted socket có vai trò và ownership riêng; đóng listener không tự đóng các connection đang phục vụ.
- Backlog liên quan tới kết nối chờ accept, không phải tổng số connection đang hoạt động.
- Nonblocking connect cần kiểm tra kết quả khi được báo readiness/completion; writable không tự chứng minh kết nối thành công.
- Stream socket truyền luồng byte; một send không tương ứng một recv và ứng dụng cần framing.
- EOF thường báo peer kết thúc chiều gửi; half-close cho phép chiều còn lại tiếp tục.
- Shutdown điều khiển chiều gửi/nhận; close giải phóng handle theo hợp đồng; FIN, RST và TIME_WAIT thuộc semantics giao thức/kernel.
- Buffer và socket chỉ được giải phóng sau khi I/O pending/borrower đã kết thúc theo hợp đồng.
- Graceful shutdown cần ngừng nhận việc mới, drain request, xử lý I/O, đóng connection và giải phóng worker theo deadline.
- Retry sau disconnect cần tính tới kết quả không chắc chắn và idempotency.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
