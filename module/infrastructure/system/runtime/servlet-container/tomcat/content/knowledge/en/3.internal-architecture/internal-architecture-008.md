# Endpoint, socket và bộ xử lý kết nối

Khi một client gửi HTTP request tới Apache Tomcat, yêu cầu phải đi qua nhiều lớp trước khi tới Servlet. Tomcat cần một điểm tiếp nhận kết nối trên mạng, một socket đại diện cho kết nối TCP, cơ chế theo dõi trạng thái đọc/ghi và bộ xử lý hiểu giao thức HTTP. Trong kiến trúc Coyote, các trách nhiệm này được phân chia giữa **Endpoint**, **socket wrapper/connection handler** và **Processor**.

Ba khái niệm thường bị gọi chung là “server xử lý request”, nhưng chúng làm những việc khác nhau:

- **Endpoint** quản lý điểm cuối mạng của Connector: bind địa chỉ/cổng, accept kết nối và điều phối hoạt động I/O.
- **Socket** là kênh giao tiếp hai chiều giữa client và server ở tầng vận chuyển. Socket được chấp nhận từ listening socket mang dữ liệu của một kết nối cụ thể.
- **Processor** xử lý trạng thái và dữ liệu của giao thức ứng dụng trên kết nối, ví dụ phân tích HTTP request, tạo response và chuyển request vào Catalina.

Hiểu được ranh giới này giúp giải thích vì sao Tomcat có thể duy trì nhiều kết nối hơn số worker thread, vì sao một cổng đang lắng nghe chưa chứng minh ứng dụng xử lý request thành công, và cần kiểm tra lớp nào khi gặp lỗi timeout, reset hoặc quá tải.

## 1. Vị trí của Endpoint và Processor trong kiến trúc Tomcat

Tomcat chia phần tiếp nhận giao thức và phần xử lý ứng dụng thành hai khu vực lớn:

- **Coyote** phụ trách Connector, giao tiếp mạng và giao thức như HTTP/1.1.
- **Catalina** cung cấp servlet container, Engine/Host/Context/Wrapper, Filter, Servlet và các thành phần vòng đời ứng dụng.

Giữa hai khu vực có Adapter, thường là CoyoteAdapter, chuyển đổi request/response của Coyote thành các đối tượng mà Catalina xử lý.

~~~mermaid
flowchart TD
    C[Client] -->|TCP connection| E[Endpoint]
    E --> S[Socket wrapper]
    S --> H[Connection Handler]
    H --> P[Protocol Processor]
    P --> A[Coyote Adapter]
    A --> CA[Catalina Engine / Host / Context]
    CA --> SV[Servlet và Filter]
    SV --> R[Response]
    R --> P
    P --> S
    S --> E
    E --> C
~~~

Sơ đồ thể hiện đường đi khái quát của HTTP/1.1. Tên lớp, cách dispatch và số lượng thread có thể khác theo Connector implementation, phiên bản Tomcat, cấu hình Executor và giao thức được bật. HTTP/2 còn có trạng thái connection và stream riêng nên không thể rút gọn mọi xử lý thành một Processor HTTP/1.1 cho mỗi request.

Trong Tomcat, Connector là thành phần cấu hình ở mức server. ProtocolHandler triển khai giao thức cụ thể và kết hợp Endpoint với logic xử lý protocol. Endpoint không phải URL route như /orders hay /users; nó là abstraction của điểm tiếp nhận kết nối mạng.

## 2. Endpoint: điểm tiếp nhận và điều phối I/O

Endpoint là lớp trừu tượng ở phía vận chuyển. Nó quản lý server socket và cơ chế nhận kết nối, đồng thời điều phối việc đọc/ghi trên các socket đã được chấp nhận. Với một HTTP Connector, Endpoint gắn với địa chỉ IP và cổng mà Connector sử dụng.

Những trách nhiệm chính của Endpoint gồm:

1. **Bind:** mở server socket trên địa chỉ và cổng được cấu hình.
2. **Accept:** chấp nhận kết nối TCP mới từ hàng đợi của hệ điều hành.
3. **Theo dõi I/O:** phát hiện socket sẵn sàng đọc hoặc ghi, tùy mô hình I/O.
4. **Dispatch:** chuyển sự kiện socket tới cơ chế xử lý phù hợp, thường thông qua SocketProcessor và Executor.
5. **Giới hạn tài nguyên:** áp dụng các giới hạn kết nối, hàng đợi, timeout và quản lý thread liên quan.
6. **Shutdown:** ngừng nhận kết nối mới, đóng tài nguyên và giải phóng socket khi Connector dừng.

Endpoint không phân tích cú pháp HTTP và không biết route nghiệp vụ của ứng dụng. Nó tập trung vào việc đưa byte qua kết nối và chuyển các sự kiện I/O tới tầng protocol.

### 2.1. ProtocolHandler và Endpoint

Một Connector có ProtocolHandler tương ứng. Ví dụ, cấu hình HTTP/1.1 có thể dùng implementation NIO hoặc NIO2. ProtocolHandler quản lý vòng đời giao thức và gắn Endpoint với ConnectionHandler. ConnectionHandler tìm hoặc tạo Processor thích hợp cho socket và quản lý việc trả Processor về cache khi có thể tái sử dụng.

~~~mermaid
flowchart TB
    CO[Connector] --> PH[ProtocolHandler]
    PH --> EP[Endpoint]
    PH --> CH[ConnectionHandler]
    EP --> AC[Acceptor]
    EP --> IO[Poller hoặc cơ chế I/O bất đồng bộ]
    IO --> SP[SocketProcessor]
    SP --> CH
    CH --> PR[Processor]
~~~

Đây là cách phân chia trách nhiệm ở mức kiến trúc. Không phải mọi implementation đều có một Poller riêng hoặc cùng tên lớp nội bộ. Ví dụ NIO dựa trên selector/poller; NIO2 dùng API I/O bất đồng bộ với callback hoàn tất.

### 2.2. Acceptor

Acceptor là thành phần chờ kết nối mới trên server socket. Khi client bắt đầu TCP handshake và kết nối được thiết lập, Acceptor gọi thao tác accept để nhận socket phía server. Socket mới này đại diện cho một kết nối client cụ thể.

Acceptor không đọc toàn bộ HTTP request và không chạy Servlet. Nhiệm vụ của nó là nhận kết nối và bàn giao socket cho phần theo dõi I/O. Số lượng Acceptor và cách khởi chạy phụ thuộc implementation, nhưng thông thường đây là một nhóm thread chuyên nhận kết nối.

### 2.3. Poller và mô hình NIO

Với NIO, Tomcat sử dụng Java NIO Selector để theo dõi nhiều SocketChannel. Poller đăng ký các socket với Selector và chờ sự kiện như sẵn sàng đọc hoặc ghi. Khi có sự kiện, Poller tạo hoặc dispatch tác vụ xử lý socket tới Executor.

Điểm quan trọng là một thread Poller có thể theo dõi nhiều socket. Tomcat không cần giữ một worker thread riêng chỉ để chờ dữ liệu trên từng kết nối đang idle. Khi dữ liệu sẵn sàng, tác vụ xử lý mới được đưa tới worker để thực hiện công việc cần CPU hoặc đọc/ghi dữ liệu.

NIO2 sử dụng các API asynchronous channel và completion handler. Cách nhận thông báo hoàn tất I/O khác NIO Selector, nhưng ranh giới kiến trúc vẫn tương tự: Endpoint quản lý socket và I/O; tầng protocol xử lý nội dung giao thức.

## 3. Socket: kết nối cụ thể giữa client và Tomcat

Socket là abstraction của hệ điều hành cho giao tiếp mạng. Với TCP, socket cung cấp một luồng byte hai chiều có thứ tự và tin cậy giữa hai điểm cuối. HTTP request và response được truyền qua luồng byte này.

Trong một server Tomcat cần phân biệt hai loại socket:

- **Listening socket:** socket server được bind vào địa chỉ/cổng và chờ kết nối mới.
- **Accepted socket:** socket được tạo ra sau thao tác accept, đại diện cho một kết nối client cụ thể.

Listening socket thường tồn tại trong suốt thời gian Connector chạy. Mỗi lần accept thành công, server có thêm một accepted socket để trao đổi dữ liệu với một client. Khi kết nối đóng hoặc bị lỗi, accepted socket được giải phóng; listening socket vẫn có thể tiếp tục nhận các kết nối mới.

Một TCP connection được nhận diện bởi bộ bốn địa chỉ/cổng nguồn và địa chỉ/cổng đích, cùng giao thức vận chuyển. Vì vậy, nhiều client có thể cùng kết nối tới một địa chỉ IP và cổng server; mỗi kết nối có socket riêng ở phía server.

### 3.1. Socket wrapper trong Tomcat

Tomcat không để mọi lớp protocol thao tác trực tiếp với chi tiết socket hệ điều hành. Các implementation Endpoint thường bọc socket trong một abstraction như SocketWrapper để lưu trạng thái và cung cấp thao tác đọc/ghi thống nhất hơn.

Socket wrapper có thể giữ hoặc tham chiếu tới:

- Socket/channel thực tế của implementation.
- Địa chỉ remote và local của kết nối.
- Buffer đọc và ghi.
- Trạng thái đăng ký sự kiện đọc/ghi.
- Timeout và thông tin thời điểm hoạt động.
- Các thuộc tính cần thiết để liên kết socket với Processor.

Tên và cấu trúc cụ thể của các wrapper có thể thay đổi theo phiên bản. Mục tiêu là tách chi tiết I/O khỏi logic HTTP, để Processor làm việc với abstraction kết nối thay vì tự quản lý Selector hoặc native socket.

### 3.2. Một socket có thể mang nhiều request

Với HTTP/1.1 persistent connection, một TCP socket có thể mang nhiều request nối tiếp nhau. Sau khi trả response, server có thể giữ kết nối mở để client gửi request tiếp theo. Cơ chế này thường được gọi là keep-alive.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat socket
    B->>T: TCP connect
    B->>T: HTTP request 1
    T-->>B: HTTP response 1
    Note over B,T: Kết nối vẫn mở
    B->>T: HTTP request 2
    T-->>B: HTTP response 2
    B->>T: Close connection
~~~

Do đó, số request trong access log không nhất thiết bằng số TCP connection. Một connection có thể phục vụ nhiều request; ngược lại, một trang web có thể mở nhiều connection song song tới cùng server.

HTTP/2 thay đổi mô hình này bằng multiplexing: nhiều stream logic có thể cùng tồn tại trên một connection. Vì thế, số TCP socket cũng không bằng số HTTP request đang được xử lý hoặc số stream đang hoạt động.

## 4. Processor: xử lý giao thức trên kết nối

Processor là thành phần hiểu giao thức ở phía Coyote. Với HTTP/1.1, một implementation thường gặp là Http11Processor. Nó làm việc với socket wrapper, quản lý trạng thái parsing và tạo cấu trúc request/response để chuyển tiếp qua Adapter.

Các nhiệm vụ chính của Processor bao gồm:

- Đọc byte từ kết nối và phân tích request line, header cùng phần body theo quy tắc HTTP.
- Kiểm tra framing của thông điệp, chẳng hạn Content-Length hoặc chunked transfer coding.
- Áp dụng các bộ lọc input/output của protocol khi cần.
- Thiết lập thông tin request như method, URI, protocol, header và nội dung.
- Gọi Adapter để đưa request vào Catalina.
- Nhận response từ tầng ứng dụng và ghi dữ liệu phản hồi về socket.
- Xử lý keep-alive, đóng kết nối hoặc chuyển trạng thái theo giao thức.

Processor không phải Servlet và cũng không phải worker thread. Nó là đối tượng xử lý trạng thái giao thức. Worker thread là thread thực thi một tác vụ tại một thời điểm; Processor có thể được gọi bởi các thread khác nhau theo từng sự kiện I/O, tùy implementation và trạng thái xử lý.

### 4.1. Processor và Adapter

Processor hiểu giao thức mạng, nhưng không trực tiếp triển khai toàn bộ mô hình Servlet. Adapter là cầu nối giữa Coyote và Catalina.

Luồng xử lý khái quát:

1. Processor phân tích byte HTTP thành request/response ở mô hình Coyote.
2. Processor gọi Adapter để phục vụ request.
3. CoyoteAdapter ánh xạ request vào cấu trúc Catalina và gọi Engine pipeline.
4. Catalina chọn Host, Context, Wrapper, Filter và Servlet tương ứng.
5. Servlet tạo nội dung response; Catalina trả kết quả qua Adapter.
6. Processor mã hóa response theo HTTP và ghi về socket.

Vì vậy, lỗi phân tích HTTP, header sai hoặc framing không hợp lệ thường cần xem log và cấu hình Connector/protocol. Lỗi mapping URL, Filter hoặc Servlet thường nằm sâu hơn trong Catalina và ứng dụng.

### 4.2. Vòng đời Processor và tái sử dụng

Với HTTP/1.1, Processor thường được liên kết với trạng thái của một kết nối trong khi kết nối đó đang được phục vụ. Khi request hoàn tất nhưng keep-alive còn hiệu lực, Processor có thể tiếp tục xử lý request kế tiếp trên cùng socket.

Khi connection đóng, Processor có thể được reset và trả về cache để tái sử dụng cho connection khác. Cơ chế cache giúp giảm chi phí tạo đối tượng khi tải lớn. Nếu cache hết chỗ hoặc trạng thái Processor không thể tái sử dụng, đối tượng có thể được loại bỏ.

Không nên giả định Processor có vòng đời cố định một thread hoặc luôn tồn tại đúng bằng vòng đời một request. Processor quản lý trạng thái protocol; thread pool và cơ chế dispatch chịu trách nhiệm thực thi các tác vụ.

### 4.3. Khác biệt khi dùng HTTP/2

HTTP/2 vẫn chạy trên một connection TCP trong mô hình thông thường, nhưng chia dữ liệu thành frame và multiplex nhiều stream. Tomcat phải quản lý trạng thái connection, stream, flow control và việc phân phối frame. Cấu trúc xử lý HTTP/2 có các thành phần riêng, không thể suy luận rằng mỗi stream là một TCP socket hoặc một HTTP/1.1 Processor độc lập.

Khi phân tích số lượng kết nối, request và thread, luôn xác định Connector đang phục vụ HTTP/1.1, HTTP/2 hay một giao thức khác.

## 5. Luồng xử lý một kết nối HTTP/1.1 qua NIO

Phần này mô tả một luồng điển hình với HTTP/1.1 NIO. Tên class nội bộ và một số bước có thể khác theo phiên bản Tomcat, nhưng thứ tự trách nhiệm là nền tảng để đọc log và phân tích hiệu năng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Acceptor
    participant E as Endpoint / Poller
    participant X as Executor
    participant H as ConnectionHandler
    participant P as Http11Processor
    participant CA as CoyoteAdapter
    participant S as Servlet
    C->>A: TCP connection request
    A->>E: accept SocketChannel
    E->>E: Register channel with Selector
    C->>E: Send HTTP bytes
    E->>X: Dispatch readable socket event
    X->>H: Process socket event
    H->>P: Find or create Processor
    P->>P: Parse HTTP request
    P->>CA: Service request
    CA->>S: Invoke Catalina pipeline
    S-->>CA: Application response
    CA-->>P: Coyote response
    P->>X: Write response data
    X->>E: Register/perform write
    E-->>C: HTTP response bytes
~~~

Có thể diễn giải theo từng giai đoạn:

1. **Khởi động Connector:** ProtocolHandler khởi tạo Endpoint. Endpoint bind server socket vào địa chỉ/cổng và bắt đầu accept.
2. **Nhận kết nối:** Acceptor nhận kết nối mới, tạo accepted socket và chuyển socket tới cơ chế theo dõi I/O.
3. **Đăng ký I/O:** Với NIO, socket được đăng ký với Selector/Poller để theo dõi khả năng đọc hoặc ghi.
4. **Có dữ liệu:** Khi client gửi request, Poller phát hiện sự kiện đọc và dispatch tác vụ xử lý socket.
5. **Chọn Processor:** ConnectionHandler tìm Processor đang gắn với connection hoặc lấy/tạo một Processor phù hợp.
6. **Phân tích HTTP:** Processor đọc dữ liệu, phân tích request và xử lý protocol state.
7. **Vào Catalina:** Adapter chuyển request vào pipeline của Engine, Host, Context, Wrapper, Filter và Servlet.
8. **Tạo response:** Ứng dụng tạo response; dữ liệu quay về Processor để đóng gói theo HTTP.
9. **Ghi dữ liệu:** Endpoint/SocketWrapper thực hiện hoặc đăng ký thao tác ghi; khi ghi xong, connection tiếp tục chờ request, chuyển trạng thái hoặc đóng.

Một số thao tác đọc/ghi có thể hoàn tất ngay; một số thao tác phải chờ sự kiện I/O tiếp theo. Vì thế, sơ đồ không có nghĩa mỗi request luôn chiếm một worker thread liên tục từ lúc accept tới khi socket đóng.

## 6. Quan hệ giữa socket, Processor và worker thread

Ba số lượng này đo ba thứ khác nhau:

| Khái niệm | Đại diện cho | Có thể tồn tại khi không có request đang chạy? |
|---|---|---|
| Socket connection | Kết nối TCP đang mở | Có; ví dụ keep-alive đang idle |
| Processor | Trạng thái xử lý protocol gắn với connection hoặc tác vụ protocol | Có thể; tùy trạng thái và cơ chế cache |
| Worker thread | Luồng thực thi một tác vụ | Thread trong pool có thể rảnh và chờ công việc |

Với NIO, một số lượng lớn connection idle có thể được một nhóm Poller theo dõi mà không cần một thread chặn riêng cho từng connection. Khi có sự kiện, worker thread xử lý phần việc cần thiết. Đây là một lý do mô hình NIO có thể quản lý nhiều kết nối đồng thời với số thread thấp hơn số connection.

Tuy nhiên, NIO không có nghĩa ứng dụng không giới hạn bởi thread. Khi Servlet thực thi nghiệp vụ đồng bộ, request có thể chiếm worker thread trong thời gian xử lý. Nếu Servlet gọi dịch vụ bên ngoài chậm, truy vấn database lâu hoặc thực hiện thao tác blocking, worker thread vẫn bị giữ trong khoảng thời gian đó.

Các khái niệm cần tách biệt:

- **maxConnections:** giới hạn số connection đồng thời mà Connector/Endpoint chấp nhận quản lý theo implementation.
- **acceptCount:** kích thước hàng đợi kết nối chờ được accept khi giới hạn connection đạt tới hoặc khi server tạm thời không nhận kịp; chi tiết còn phụ thuộc hệ điều hành.
- **maxThreads:** giới hạn số worker thread của Executor do Connector sử dụng, khi Connector quản lý pool riêng. Nếu cấu hình dùng shared Executor, giới hạn được khai báo ở Executor và thuộc tính thread ở Connector có thể không có hiệu lực như khi dùng pool riêng.
- **maxKeepAliveRequests / keepAliveTimeout:** ảnh hưởng số request hoặc thời gian một kết nối keep-alive được duy trì, tùy thuộc protocol và phiên bản.

Không nên đặt maxThreads bằng maxConnections theo thói quen. Một hệ thống có thể giữ nhiều socket idle hơn số request đang chạy. Ngược lại, nếu phần lớn request blocking lâu, thread pool nhỏ có thể trở thành nút thắt dù Endpoint vẫn accept hoặc theo dõi được nhiều socket.

## 7. Cấu hình Connector liên quan đến Endpoint và Processor

Ví dụ sau minh họa một HTTP/1.1 NIO Connector. Các giá trị chỉ để giải thích ý nghĩa thuộc tính; không phải cấu hình tối ưu dùng chung cho mọi production:

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="8192"
    maxThreads="200"
    acceptCount="100"
    connectionTimeout="20000"
    keepAliveTimeout="20000"
    maxKeepAliveRequests="1000" />
~~~

Ý nghĩa ở mức vận hành:

| Thuộc tính | Thành phần/chức năng liên quan | Ý nghĩa |
|---|---|---|
| address | Endpoint | Địa chỉ cục bộ dùng để bind |
| port | Endpoint | Cổng lắng nghe |
| protocol | ProtocolHandler | Chọn implementation giao thức/transport |
| maxConnections | Endpoint | Giới hạn connection đồng thời |
| maxThreads | Executor | Giới hạn worker thread khi Connector dùng pool riêng |
| acceptCount | Server socket / hệ điều hành | Hàng đợi kết nối chờ được accept |
| connectionTimeout | Socket/Protocol | Thời gian chờ trong các pha đọc kết nối theo semantics của Connector |
| keepAliveTimeout | HTTP keep-alive | Thời gian chờ request tiếp theo trên kết nối persistent |
| maxKeepAliveRequests | HTTP Processor | Giới hạn số request trên một kết nối keep-alive |

Tên thuộc tính và phạm vi hỗ trợ có thể thay đổi theo phiên bản Tomcat và protocol implementation. Hãy đối chiếu tài liệu của đúng phiên bản đang chạy trước khi áp dụng cấu hình. Nếu dùng shared Executor, kiểm tra cấu hình Executor để xác định giới hạn thread thực tế.

### 7.1. Chọn protocol implementation

Tomcat cung cấp các implementation Connector dựa trên các mô hình I/O khác nhau. Hai lựa chọn thường gặp trong các phiên bản hiện đại là:

- **NIO:** dùng Java NIO và Selector để theo dõi socket readiness.
- **NIO2:** dùng Java asynchronous channel và completion handler.

Khi cấu hình protocol bằng tên class cụ thể, cần kiểm tra class đó có trong phiên bản Tomcat đang triển khai. Cấu hình protocol mặc định hoặc alias như HTTP/1.1 có thể tự chọn implementation theo môi trường và phiên bản. Không nên giả định alias luôn ánh xạ tới cùng một implementation ở mọi máy.

## 8. Đóng kết nối, timeout và giới hạn tài nguyên

Một connection có thể kết thúc vì client chủ động đóng, server chủ động đóng, timeout, lỗi mạng, lỗi protocol hoặc giới hạn keep-alive. Khi connection kết thúc, Endpoint giải phóng socket và ConnectionHandler xử lý trạng thái Processor tương ứng.

Các tình huống cần phân biệt:

- **Keep-alive idle:** socket vẫn mở nhưng chưa có request mới. Đây là trạng thái bình thường trong giới hạn timeout.
- **Read timeout:** server chờ dữ liệu quá thời gian cho phép trong một pha đọc.
- **Write timeout hoặc client chậm đọc:** dữ liệu response không được client nhận kịp; buffer và connection có thể bị giữ lâu hơn dự kiến.
- **Connection reset:** một phía hoặc thiết bị mạng reset kết nối; log có thể ghi lỗi đọc/ghi socket.
- **Protocol error:** dữ liệu nhận được không tuân theo giao thức hoặc vi phạm giới hạn cấu hình; Processor có thể trả lỗi và đóng connection.
- **Shutdown:** Connector ngừng nhận kết nối mới và dọn dẹp các kết nối đang tồn tại theo chính sách shutdown.

Không nên coi mọi lỗi “Connection reset” là lỗi của Servlet. Lỗi có thể xảy ra trước khi request được chuyển vào Catalina, trong khi đọc request body, trong lúc ghi response hoặc do client/proxy đóng kết nối.

## 9. Quan sát và chẩn đoán theo từng lớp

Khi một request không tới ứng dụng, hãy kiểm tra từ ngoài vào trong thay vì chỉ xem log Servlet.

| Lớp | Câu hỏi cần trả lời | Dấu hiệu hoặc nơi kiểm tra |
|---|---|---|
| DNS / mạng | Client có tới đúng máy và đúng cổng không? | DNS, route, firewall, load balancer |
| Endpoint bind | Tomcat có mở socket đúng địa chỉ/cổng không? | Log khởi động, socket listening, cấu hình Connector |
| Acceptor | Kết nối mới có được accept không? | Số connection, accept errors, backlog, giới hạn connection |
| Poller / I/O | Socket có được theo dõi và phát hiện sự kiện không? | Thread dump, log I/O, trạng thái selector và lỗi socket |
| Executor | Tác vụ có được worker thực thi kịp không? | Busy threads, current thread count, queue, rejected execution |
| Processor | HTTP có được phân tích và xử lý đúng không? | Lỗi protocol, request parsing, timeout, access log |
| Adapter / Catalina | Request có được định tuyến tới ứng dụng không? | Host, context path, mapping, Filter và Servlet log |
| Ứng dụng / downstream | Servlet có bị chậm ở nghiệp vụ hoặc phụ thuộc ngoài không? | Application metrics, database, HTTP client, tracing |

### 9.1. Kiểm tra socket lắng nghe

Trên Linux:

~~~bash
ss -ltnp
~~~

Lọc cổng HTTP ví dụ:

~~~bash
ss -ltnp 'sport = :8080'
~~~

Trên Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen
~~~

Kết quả giúp xác nhận địa chỉ bind và cổng. Socket LISTEN không có nghĩa request đã tới Processor hoặc Servlet; nó chỉ chứng minh có socket đang chờ kết nối tại điểm cuối đó.

### 9.2. Kiểm tra số thread và trạng thái pool

Tomcat JMX và các công cụ giám sát có thể cung cấp thông tin về Connector/Executor như số thread hiện tại, số thread đang bận, giới hạn thread và số connection. Tên MBean, thuộc tính và mức chi tiết phụ thuộc phiên bản, cấu hình JMX và Connector.

Nếu busy thread liên tục gần maxThreads, hãy tìm nguyên nhân request giữ thread: truy vấn database chậm, gọi HTTP đồng bộ, lock contention, xử lý CPU lâu hoặc thao tác blocking. Tăng maxThreads không tự sửa được downstream đang quá tải; nó có thể làm tăng số request đồng thời và áp lực lên database.

### 9.3. Dùng thread dump

Thread dump giúp xác định worker thread đang chạy ở đâu. Các dấu hiệu thường gặp:

- Nhiều thread chờ ở cùng một JDBC call: điều tra connection pool hoặc database.
- Nhiều thread chờ socket đọc/ghi của một dịch vụ ngoài: điều tra timeout và HTTP client pool.
- Nhiều thread BLOCKED trên cùng monitor: điều tra lock contention.
- Nhiều thread RUNNABLE với CPU cao: xem xét xử lý CPU-bound hoặc vòng lặp.
- Worker thread rảnh nhưng client vẫn không kết nối được: xem lại DNS, mạng, Endpoint bind, backlog và giới hạn connection.

Thread dump là ảnh chụp tại một thời điểm. Nên lấy nhiều bản cách nhau một khoảng ngắn để thấy trạng thái có tiến triển hay bị kẹt lâu.

### 9.4. Đối chiếu access log và application log

Nếu access log không có request, request có thể chưa tới lớp HTTP của Tomcat, bị chặn ở proxy, hoặc bị lỗi trước khi request được ghi log. Nếu access log có request nhưng ứng dụng không ghi log tương ứng, kiểm tra Host/context mapping, Filter, routing và thời điểm log. Nếu cả hai có log nhưng response chậm, dùng request ID hoặc trace ID để đối chiếu downstream.

Access log không thay thế metrics của Endpoint. Nó chủ yếu ghi các request HTTP đã đi tới giai đoạn được access valve ghi nhận; không phản ánh đầy đủ các kết nối TCP đang idle hoặc bị lỗi trước khi tạo HTTP request hợp lệ.

## 10. Ví dụ phân tích sự cố

### Tình huống A: cổng 8080 đang LISTEN nhưng client bị timeout

Một kỹ sư chạy lệnh kiểm tra và thấy Tomcat đang LISTEN trên 0.0.0.0:8080. Tuy nhiên, máy client trong mạng khác không kết nối được.

Các bước phân tích:

1. Xác nhận địa chỉ đích và route từ client.
2. Kiểm tra firewall host, security group và network ACL có cho phép TCP 8080 từ subnet của client không.
3. Kiểm tra NAT hoặc load balancer có chuyển đúng tới backend không.
4. Kiểm tra packet hoặc connection metrics để xác định SYN có tới máy chủ không.
5. Nếu TCP handshake hoàn tất nhưng HTTP không phản hồi, mới tiếp tục xem Endpoint, Executor, Processor và ứng dụng.

LISTEN chỉ chứng minh socket tồn tại. Timeout có thể xảy ra trước khi Acceptor nhận được connection.

### Tình huống B: kết nối TCP thành công nhưng HTTP request bị treo

Client hoàn tất TCP handshake, nhưng gửi request xong không nhận được response.

Các bước phân tích:

1. Xem Connector có đang đạt maxConnections không.
2. Kiểm tra thread pool có hết worker hoặc queue bị nghẽn không.
3. Lấy thread dump để xem worker đang xử lý protocol, chờ I/O hay chạy trong Servlet.
4. Kiểm tra request body, header và timeout nếu request chưa được parse hoàn tất.
5. Kiểm tra Servlet và downstream nếu request đã vào Catalina.

Phải xác định request dừng ở giai đoạn nào trước khi thay đổi maxThreads hoặc timeout.

### Tình huống C: nhiều connection keep-alive nhưng ít request đang chạy

Một dashboard hiển thị số connection cao, trong khi số thread bận thấp. Điều này có thể bình thường: client giữ socket để tái sử dụng, còn NIO Poller theo dõi các socket idle. Cần xem connection age, keepAliveTimeout, maxConnections và số request thực tế trước khi kết luận rò rỉ thread.

Nếu số connection tăng liên tục và không giảm, kiểm tra client/proxy keep-alive, timeout, connection pool phía client và giới hạn maxConnections. Không nên tăng maxThreads chỉ vì số socket lớn.

## 11. Các nhầm lẫn thường gặp

**Endpoint là URL của API.** Trong ngữ cảnh Coyote, Endpoint là abstraction tiếp nhận và điều phối kết nối mạng của Connector. URL endpoint như /api/orders là đường dẫn HTTP ở tầng ứng dụng.

**Mỗi socket cần một worker thread riêng.** Với NIO, Poller có thể theo dõi nhiều socket idle; worker thread được dispatch khi có việc cần xử lý. Mô hình thread thực tế còn phụ thuộc protocol, Executor và tác vụ ứng dụng.

**Một TCP connection tương ứng một HTTP request.** HTTP/1.1 keep-alive cho phép nhiều request nối tiếp trên một socket; HTTP/2 cho phép nhiều stream trên một connection.

**Processor chính là Servlet.** Processor xử lý protocol ở Coyote. Adapter đưa request vào Catalina, sau đó Filter và Servlet mới thực thi logic web.

**Tăng maxThreads luôn làm tăng throughput.** Nếu bottleneck là database, lock hoặc dịch vụ ngoài, thêm worker có thể tăng contention và làm hệ thống kém ổn định hơn.

**Socket LISTEN chứng minh Tomcat hoạt động tốt.** LISTEN chỉ xác nhận socket đã bind và đang chờ kết nối. Request vẫn có thể thất bại ở mạng, accept, I/O, protocol, Adapter hoặc ứng dụng.

## 12. Ghi nhớ

Trong Tomcat, Endpoint nhận và điều phối kết nối; socket biểu diễn kết nối TCP cụ thể; Processor xử lý giao thức trên dữ liệu của socket; Adapter chuyển request vào Catalina để Filter và Servlet thực thi nghiệp vụ.

Khi điều tra sự cố, hãy lần theo đúng thứ tự: **client và mạng → Endpoint/Acceptor → socket và I/O → Executor/Processor → Adapter/Catalina → Servlet và dịch vụ phụ thuộc**. Mỗi lớp có trạng thái, giới hạn và dấu hiệu lỗi riêng. Xác định được request đã đi tới lớp nào sẽ giúp chọn đúng log, metric và cấu hình cần kiểm tra.
