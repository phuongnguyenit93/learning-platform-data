# Tiến trình Redis, kết nối máy khách và vòng lặp sự kiện

## 1. Redis xử lý nhiều kết nối bằng cách nào?

Redis là một hệ thống lưu trữ dữ liệu khóa–giá trị trong bộ nhớ, hỗ trợ String, Hash, Set, Sorted Set, Stream cùng các cơ chế TTL, lưu bền, replication và clustering. Để hiểu vì sao Redis có thể phục vụ rất nhiều yêu cầu với độ trễ thường thấp, cần nhìn vào **kiến trúc xử lý** của một Redis server: tiến trình Redis quản lý các kết nối mạng không chặn (non-blocking), một **vòng lặp sự kiện** (event loop) theo dõi socket sẵn sàng đọc/ghi và một đường thực thi lệnh chủ yếu chạy trên **luồng chính** (main thread).

Redis không tạo một luồng xử lý lệnh riêng cho mỗi kết nối. Một tiến trình có thể giữ nhiều kết nối đồng thời và chỉ xử lý những kết nối đang có hoạt động. Cơ chế này thường gọi là **I/O multiplexing**: hệ điều hành thông báo socket nào đã sẵn sàng để Redis đọc dữ liệu hoặc gửi dữ liệu đang chờ.

Sơ đồ dưới đây thể hiện luồng xử lý chính ở mức khái niệm. Các nhánh nền không nhất thiết chạy trong cùng luồng với lệnh:

~~~mermaid
flowchart TD
    A["Client A"] --> S["TCP / Unix-domain socket"]
    B["Client B"] --> S
    C["Client C"] --> S
    S --> E["Event loop: theo dõi sự kiện đọc/ghi và thời gian"]
    E --> P["Đọc và phân tích lệnh RESP"]
    P --> X["Kiểm tra quyền, thực thi lệnh trên luồng chính"]
    X <--> D["Dữ liệu trong bộ nhớ: key, value, TTL"]
    X --> O["Bộ đệm phản hồi"]
    O --> S
    E -.-> T["Tác vụ định kỳ: bảo trì, kiểm tra hết hạn..."]
    X -.-> G["Hoạt động nền: RDB/AOF rewrite, một số I/O phụ trợ"]
~~~

Các khái niệm cần phân biệt ngay từ đầu:

| Khái niệm | Vai trò | Điểm cần nhớ |
| --- | --- | --- |
| **Tiến trình Redis** | Server có không gian địa chỉ, dữ liệu trong RAM, cấu hình và socket riêng | Mỗi Redis instance là một tiến trình độc lập; một máy có thể chạy nhiều instance |
| **Kết nối client** | Kênh trao đổi yêu cầu/phản hồi, thường qua TCP | Một client có thể gửi nhiều lệnh trên cùng kết nối; nhiều kết nối chia sẻ đường thực thi lệnh |
| **File event** | Thông báo socket có thể đọc hoặc ghi | Dựa trên cơ chế multiplexing của hệ điều hành, không cần một thread cho từng client |
| **Time event** | Kích hoạt công việc theo thời gian | Có thể phục vụ bảo trì định kỳ; thời điểm chạy bị ảnh hưởng nếu luồng chính quá bận |
| **Luồng thực thi lệnh chính** | Phân tích/truy cập dữ liệu và thực thi phần lớn lệnh | Tránh tranh chấp khóa dữ liệu trên nhiều thread, nhưng lệnh nặng có thể cản yêu cầu khác |
| **Luồng hoặc tiến trình nền** | Một số công việc I/O, giải phóng bộ nhớ và lưu bền | Không có nghĩa mọi lệnh Redis đều được thực thi song song |

**Mục tiêu học tập:** sau bài này, bạn có thể mô tả vòng đời một lệnh từ socket tới phản hồi; phân biệt đồng thời I/O với song song thực thi lệnh; giải thích tác động của lệnh blocking, pipeline và I/O threads; sử dụng các lệnh quan sát Redis để khoanh vùng độ trễ.

## 2. Tiến trình Redis từ lúc khởi động đến khi nhận kết nối

Khi được khởi động, Redis đọc cấu hình, chuẩn bị bộ nhớ và cấu trúc dữ liệu nội bộ, nạp dữ liệu đã lưu nếu có cấu hình persistence, khởi tạo listener, rồi đi vào vòng lặp sự kiện để phục vụ client. Thời gian khởi động phụ thuộc dữ liệu cần khôi phục, chẳng hạn RDB hoặc AOF; một tiến trình tồn tại không đồng nghĩa ứng dụng đã kết nối và dùng dữ liệu được.

Redis thường nhận kết nối qua cổng TCP được cấu hình (ví dụ **6379** trong nhiều môi trường) hoặc qua Unix-domain socket. Các socket được tổ chức theo hướng không chặn: nếu một client chưa gửi đủ dữ liệu, Redis vẫn có thể tiếp tục xử lý các client khác. Việc dùng TLS, xác thực, ACL hoặc Unix-domain socket phụ thuộc cấu hình triển khai; chúng ảnh hưởng đến quá trình thiết lập kết nối và chi phí I/O, nhưng không thay đổi nguyên tắc vận hành cơ bản của event loop.

Mỗi kết nối client có trạng thái riêng, bao gồm vùng đệm dữ liệu nhận (query/input buffer), vùng đệm phản hồi (output buffer), giao thức đang sử dụng, thông tin quyền truy cập và trạng thái chờ nếu có. Khi số lượng client tăng, chi phí không chỉ là số file descriptor của hệ điều hành mà còn là bộ nhớ cho các đối tượng client và buffer. Cấu hình **maxclients** đặt giới hạn kết nối ở mức Redis; giới hạn file descriptor của hệ điều hành cũng có thể khiến không mở được số kết nối mong muốn.

Về mặt hệ thống, có ba nhóm công việc song song về ý nghĩa nhưng khác cơ chế thực hiện:

1. **Phục vụ lệnh:** client gửi lệnh; phần lớn logic thực thi trên luồng chính và cập nhật dữ liệu trong RAM.
2. **Phục vụ I/O:** đọc/ghi socket không chặn; trên Redis hiện đại có thể cấu hình thêm I/O threads để chia sẻ một phần công việc mạng.
3. **Công việc nền:** chẳng hạn tạo bản RDB hoặc viết lại AOF bằng tiến trình con, và một số việc phụ trợ qua background threads. Các tác vụ này dùng CPU, RAM hoặc I/O đĩa của cùng máy, nên vẫn có thể ảnh hưởng độ trễ.

Không nên đồng nhất “Redis chủ yếu thực thi lệnh trên một luồng” với “Redis chỉ có đúng một luồng hoặc không bao giờ tạo tiến trình con”.

## 3. Vòng đời một lệnh: từ client đến phản hồi

Xét ví dụ ứng dụng đọc giá trị từ khóa **cart:42**:

~~~bash
redis-cli -p 6379 SET cart:42 "active"
redis-cli -p 6379 GET cart:42
~~~

Nếu dùng kết nối TCP hiện có, một lần GET đi qua những bước chính sau:

1. **Client gửi yêu cầu.** Thư viện Redis client mã hóa lệnh theo giao thức RESP rồi ghi vào socket. TCP có thể chia một lệnh thành nhiều gói hoặc gộp nhiều lệnh trên một lần truyền: ranh giới gói TCP **không phải** ranh giới lệnh Redis.
2. **Socket sẵn sàng đọc.** Bộ multiplexing thông báo kết nối có dữ liệu. Redis nhận những byte hiện có vào input buffer; nếu chưa đủ một lệnh RESP, Redis giữ phần dữ liệu đó và tiếp tục chờ.
3. **Đọc và phân tích cú pháp.** Khi đã có lệnh đầy đủ, Redis nhận diện tên lệnh và tham số, thực hiện các kiểm tra cần thiết như số tham số, xác thực/quyền ACL và trạng thái của server.
4. **Thực thi.** Logic GET tra cứu keyspace trong RAM. Với dữ liệu có TTL, Redis còn áp dụng quy tắc hết hạn khi truy cập. Việc thực thi phần lớn lệnh diễn ra trên luồng chính.
5. **Tạo phản hồi.** Kết quả được mã hóa theo RESP và ghi ra socket nếu có thể. Nếu không gửi hết ngay, phần còn lại ở output buffer để được gửi khi socket sẵn sàng ghi.
6. **Client nhận và giải mã.** Thư viện client đọc đủ phản hồi, trả kết quả về ứng dụng. Kết nối có thể được tái sử dụng cho nhiều lệnh tiếp theo.

Ví dụ một lệnh GET ở mức giao thức RESP2 (các ký tự **\r\n** biểu thị CRLF, không phải các byte được gõ nguyên văn trong terminal):

~~~text
*2\r\n
$3\r\n
GET\r\n
$7\r\n
cart:42\r\n
~~~

Phần đầu **\*2** biểu thị mảng hai phần tử; mỗi thành phần có tiền tố độ dài nên server xác định được khi nào lệnh đã đến đủ, kể cả khi TCP truyền thành nhiều đợt. RESP3 có thêm kiểu dữ liệu phản hồi so với RESP2, nhưng nguyên tắc khung thông điệp vẫn tương tự.

Một điều quan trọng: **thời gian người dùng cảm nhận không chỉ là thời gian chạy lệnh**. Tổng thời gian có thể gồm thời gian đi qua mạng, chờ trong client/pool, chờ socket đủ dữ liệu, chờ luồng xử lý, thời gian thực thi lệnh, xếp bộ đệm gửi và thời gian ứng dụng đọc phản hồi.

## 4. Event loop: file events, time events và khả năng phục vụ đồng thời

Redis sử dụng một lớp vòng lặp sự kiện để đăng ký những sự kiện cần quan tâm. Ở các hệ điều hành khác nhau, cơ chế multiplexing có thể dùng **epoll**, **kqueue** hoặc cơ chế tương đương. Chi tiết phụ thuộc hệ điều hành và phiên bản Redis, nhưng ý nghĩa không đổi: chỉ xử lý socket khi nó sẵn sàng, thay vì liên tục hỏi tất cả các kết nối.

| Nhóm sự kiện | Khi nào phát sinh | Hành động tiêu biểu |
| --- | --- | --- |
| Listener sẵn sàng đọc | Có yêu cầu kết nối mới | Chấp nhận (accept) và tạo trạng thái client |
| Client socket sẵn sàng đọc | Có dữ liệu mới từ client | Đọc dữ liệu, phân tích RESP, xử lý các lệnh đã đủ |
| Client socket sẵn sàng ghi | Có phản hồi chờ và socket có chỗ nhận | Đẩy một phần/toàn bộ output buffer ra mạng |
| Sự kiện theo thời gian | Đến kỳ tác vụ định kỳ | Bảo trì nội bộ, kiểm tra một số trạng thái, xử lý công việc liên quan TTL và client |

Pseudocode sau **minh họa cơ chế**, không phải mã nguồn nguyên văn hay thứ tự callback cố định của Redis:

~~~text
while server_is_running:
    timeout = time_until_next_scheduled_work()
    ready_events = wait_for_socket_readiness(timeout)

    for event in ready_events:
        if event.is_new_connection:
            accept_client()
        if event.is_readable:
            read_input_and_process_complete_commands()
        if event.is_writable:
            flush_pending_replies_if_possible()

    run_due_periodic_work()
    perform_event_loop_housekeeping()
~~~

**File event** chịu trách nhiệm giao tiếp socket. **Time event** chịu trách nhiệm các công việc định kỳ; trong Redis, nhiều nhiệm vụ bảo trì liên quan đến hàm định kỳ thường được gọi là server cron. Tần suất của một số công việc phụ thuộc cấu hình, tải và phiên bản. Chúng không phải bộ hẹn giờ cứng: nếu luồng chính đang chạy một lệnh dài, công việc định kỳ cũng có thể bị lùi.

### Đồng thời không đồng nghĩa song song

Giả sử có ba kết nối:

- Client A gửi **GET product:7**.
- Client B gửi **INCR view_count**.
- Client C đang chờ kết quả **BLPOP jobs 30**.

Event loop có thể quản lý cả ba kết nối trong cùng thời điểm. Những lệnh có thể thực thi ngay sẽ được xử lý nối tiếp trên luồng chính ở các lượt thích hợp. Client C được đánh dấu **đang chờ dữ liệu** cho danh sách **jobs**, nên Redis vẫn tiếp tục phục vụ A và B. Khi có client khác **LPUSH jobs ...**, Redis có thể làm cho yêu cầu BLPOP của C hoàn tất.

Điều này khác hoàn toàn với một lệnh tính toán nặng chạy liên tục trên luồng chính: khi đó, các client khác phải đợi luồng chính quay lại để phục vụ. Các lệnh chờ có cơ chế đăng ký trạng thái chờ như BLPOP, BRPOP hay XREAD BLOCK thường **không chiếm luồng chính suốt thời gian chờ**.

## 5. Tính nguyên tử của lệnh và hệ quả với độ trễ

Việc thực thi lệnh chủ yếu nối tiếp khiến nhiều thao tác Redis có tính nguyên tử ở mức một lệnh. Ví dụ, nếu hai client cùng chạy:

~~~bash
redis-cli -p 6379 INCR page:views
~~~

thì mỗi lệnh INCR đọc và cập nhật giá trị như một thao tác Redis, không bị một INCR khác chen giữa phần đọc và phần ghi. Đây là lý do dùng **INCR** an toàn hơn mẫu gồm GET, cộng một trong ứng dụng, rồi SET; chuỗi nhiều lệnh rời rạc vẫn có thể tranh chấp với client khác.

Tuy nhiên, “một lệnh thực thi nguyên tử” đi kèm một đánh đổi: **lệnh chiếm luồng thực thi quá lâu sẽ tăng độ trễ của những lệnh khác**.

~~~text
Thời gian (minh họa, không phải số đo):

Client A:  [ lệnh quét/tính toán lớn .................. ]
Client B:      GET nhỏ --> [ chờ A ] --> [ thực thi ]
Client C:          PING --> [ chờ A ] --> [ thực thi ]
~~~

Các nguyên nhân điển hình:

- **KEYS \*** trên không gian khóa lớn phải duyệt qua nhiều khóa; thường cần dùng **SCAN** để phân lô trong công cụ vận hành hoặc tác vụ quét.
- **HGETALL**, **SMEMBERS**, **LRANGE**, **ZRANGE** hoặc lệnh trả tập dữ liệu lớn có thể tốn thời gian duyệt, mã hóa và truyền phản hồi. Cần giới hạn phạm vi hoặc dùng cách phân trang/phân lô phù hợp.
- **Lua script** chạy qua EVAL/EVALSHA và các đoạn xử lý dài có thể giữ luồng thực thi, làm tăng độ trễ của client khác. Phải thiết kế script ngắn và có giới hạn công việc.
- Các bước đồng bộ, tạo snapshot, áp lực bộ nhớ, I/O đĩa hoặc sự kiện hệ điều hành cũng có thể làm độ trễ tăng dù lệnh ứng dụng đơn giản.

**MULTI/EXEC** cho phép gom nhiều lệnh thành một giao dịch Redis: khi EXEC thực thi, các lệnh trong giao dịch được thực hiện theo thứ tự mà không có lệnh của client khác xen vào giữa. Điều đó không có nghĩa giao dịch cho phép các lệnh dài chạy mà không ảnh hưởng đến client khác. **WATCH** có thể được sử dụng để kiểm tra xung đột trước EXEC. Lua script cũng có tính nguyên tử ở góc nhìn các lệnh khác, vì vậy script càng cần giới hạn độ dài.

### TTL và xử lý hết hạn

Một key có TTL có thể bị xóa **khi được truy cập** nếu đã hết hạn (passive expiration), hoặc được xóa trong các lượt kiểm tra nền theo mẫu (active expiration). Do đó, không nên hiểu TTL là một timer riêng cho từng key sẽ kích hoạt đúng đến từng mili giây. Một số key đã quá hạn có thể chưa được dọn ngay cho tới khi được truy cập hoặc được quét; logic đọc vẫn cần tôn trọng trạng thái hết hạn. Các đợt dọn dẹp cũng tiêu thụ thời gian CPU, ảnh hưởng ngân sách công việc của event loop.

## 6. Pipelining: giảm vòng trao đổi mạng, không tạo nhiều luồng thực thi lệnh

Theo cách gửi tuần tự, client thường đợi phản hồi lệnh trước rồi mới gửi lệnh sau. Nếu mạng có độ trễ đáng kể, nhiều lượt đi-về (round trip) làm giảm throughput dù bản thân mỗi lệnh rất nhanh. **Pipelining** cho phép gửi nhiều lệnh trên một kết nối mà chưa cần chờ từng phản hồi:

~~~text
Không pipeline:
Client -> SET k1 v1 -> Server -> OK
Client -> SET k2 v2 -> Server -> OK
Client -> GET k1    -> Server -> v1

Có pipeline:
Client -> SET k1 v1, SET k2 v2, GET k1 -> Server
Client <- OK, OK, v1                  <- Server
~~~

Kết quả được trả theo **thứ tự lệnh trên cùng kết nối**. Redis vẫn phải thực hiện các lệnh đó, và bản thân pipeline **không biến nhóm lệnh thành giao dịch nguyên tử**. Các lệnh từ client khác vẫn có thể được xử lý giữa những đợt xử lý; nếu cần tính nguyên tử nhiều lệnh, phải xem xét MULTI/EXEC, script hoặc thiết kế lại thao tác.

Pipeline thường giúp giảm số round trip và chi phí gọi mạng; kích thước batch lại cần có giới hạn. Gửi một lượng lệnh hoặc phản hồi quá lớn cùng lúc làm tăng bộ nhớ buffer và có thể khiến client khác phải chờ lâu. Ở phía ứng dụng Java, thư viện client thường cung cấp pipeline hoặc API bất đồng bộ; cần đo batch size, độ trễ p95/p99 và mức sử dụng bộ nhớ theo tải thật.

## 7. Redis I/O threads và các công việc nền

Kiến trúc Redis đã phát triển qua nhiều phiên bản. Từ Redis 6, Redis có khả năng sử dụng **I/O threads** để chia sẻ một phần công việc liên quan đến đọc/ghi socket khi được cấu hình. Điểm quan trọng vẫn là: **phần lớn việc thực thi các lệnh trên dữ liệu nằm ở luồng chính**. Bật I/O threads không tự động khiến nhiều lệnh ghi lên cùng keyspace được chạy song song trên các lõi CPU.

Ví dụ cấu hình minh họa trong một môi trường kiểm thử:

~~~conf
io-threads 4
io-threads-do-reads yes
~~~

Giá trị phù hợp phải phụ thuộc số lõi CPU, mức tải, chi phí mạng/TLS, loại lệnh và phiên bản Redis. Cần kiểm tra tài liệu cấu hình tương ứng bản Redis đang triển khai; đo hiệu năng trước/sau thay đổi. Nếu nghẽn nằm ở các lệnh xử lý dữ liệu trên luồng chính, tăng I/O threads có thể không giải quyết được nút thắt.

Một số tác vụ chạy tách khỏi đường thực thi lệnh thông thường:

| Tác vụ | Cơ chế điển hình | Ảnh hưởng có thể quan sát |
| --- | --- | --- |
| Tạo RDB snapshot | Redis tạo tiến trình con bằng **fork** để ghi snapshot | Fork và cơ chế copy-on-write có thể tăng chi phí RAM/độ trễ, nhất là khi dữ liệu lớn |
| Viết lại AOF | Tiến trình con xây dựng AOF mới trong khi server tiếp tục phục vụ client | Dùng CPU, I/O đĩa, bộ nhớ; có thể cạnh tranh tài nguyên |
| Một số thao tác giải phóng bộ nhớ | Có thể chuyển qua background threads theo loại thao tác/cấu hình | Giảm thời gian giữ luồng chính nhưng tài nguyên vẫn phải được giải phóng |
| Một số thao tác fsync/phục vụ I/O phụ trợ | Có thể được giao cho background thread tùy chính sách và phiên bản | Trễ đĩa vẫn có thể tác động đến độ trễ chung |

Như vậy, **event loop không thực hiện tất cả việc của hệ thống một mình**. Redis kết hợp luồng chính, các luồng phụ và đôi khi tiến trình con. Nếu cần tận dụng nhiều lõi để thực thi khối lượng lệnh lớn, một cách mở rộng là **sharding/Redis Cluster**: mỗi shard/instance có dữ liệu và đường thực thi riêng. **Replication** sử dụng các tiến trình Redis độc lập để giữ bản sao; replica không phải một worker thread của primary.

## 8. Kết nối, backpressure và vùng đệm

Một kết nối chậm có thể khiến server chưa gửi hết phản hồi, dù lệnh đã thực thi xong. Khi đó Redis giữ dữ liệu ở **output buffer**, đợi socket sẵn sàng ghi. Đây là một dạng **backpressure**: tốc độ sinh phản hồi cao hơn tốc độ client tiêu thụ.

Tương tự, client gửi lệnh quá nhanh hoặc quá lớn có thể tạo áp lực lên input buffer và bộ nhớ. Lượng kết nối, các client đăng ký Pub/Sub hoặc các liên kết replication có đặc trưng buffer khác nhau. Redis cung cấp các giới hạn phù hợp với nhóm client; cấu hình **client-output-buffer-limit** giúp tránh để một client nhận chậm dùng quá nhiều bộ nhớ.

Các tình huống nên xem xét:

| Triệu chứng | Khả năng liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Số kết nối tăng liên tục | Ứng dụng mở kết nối cho mỗi yêu cầu, pool bị rò rỉ, retry tạo connection storm | Kiểm tra số client, vòng đời pool, timeout, giới hạn maxclients |
| Client bị ngắt khi tải Pub/Sub lớn | Consumer chậm, output buffer tăng | Xem kích thước buffer và chính sách giới hạn cho nhóm client |
| Lệnh nhanh nhưng ứng dụng nhận chậm | Network RTT, client pool queue, TLS, phản hồi quá lớn | Đo phía client và số byte truyền, đối chiếu SLOWLOG |
| Nhiều client có trạng thái blocked | Ứng dụng dùng BLPOP/BRPOP/XREAD BLOCK có chủ đích hoặc thiếu producer | Kiểm tra trạng thái blocked và nguồn tạo dữ liệu |
| Redis từ chối kết nối mới | maxclients hoặc giới hạn file descriptor/tài nguyên | Xem INFO clients/stats, cấu hình và giới hạn hệ điều hành |

Giữ và tái sử dụng kết nối thường hiệu quả hơn tạo TCP/TLS connection mới cho từng lệnh. Tuy vậy, tăng số lượng connection trong pool không làm tăng tương ứng khả năng thực thi lệnh của một instance. Với ứng dụng Java dùng Lettuce, Jedis hoặc client khác, cần hiểu thư viện có cơ chế thread-safe, connection sharing, blocking connection và pooling như thế nào trước khi tự đặt kích thước pool.

## 9. Quan sát hoạt động và khoanh vùng độ trễ

Có thể kiểm tra một Redis server bằng các lệnh đọc thông tin sau (đổi host, port, phương thức xác thực và TLS theo môi trường):

~~~bash
redis-cli -p 6379 PING
redis-cli -p 6379 INFO clients
redis-cli -p 6379 INFO stats
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 INFO cpu
redis-cli -p 6379 INFO persistence
redis-cli -p 6379 CLIENT LIST
redis-cli -p 6379 SLOWLOG GET 10
redis-cli -p 6379 LATENCY DOCTOR
~~~

Một số tín hiệu thường hữu ích:

| Lệnh / chỉ số | Câu hỏi có thể trả lời | Lưu ý |
| --- | --- | --- |
| **INFO clients / connected_clients** | Có bao nhiêu client đang kết nối? | Đối chiếu pool và maxclients |
| **INFO clients / blocked_clients** | Có bao nhiêu client đang chờ trong những lệnh blocking? | Giá trị lớn có thể bình thường với hàng đợi/consumer |
| **INFO stats / instantaneous_ops_per_sec** | Tốc độ lệnh hiện tại ở mức tương đối? | Là chỉ số hoạt động, không trực tiếp phản ánh p99 |
| **INFO stats / rejected_connections** | Có kết nối bị từ chối do giới hạn client? | Nên quan sát thay đổi theo thời gian |
| **INFO commandstats** | Nhóm lệnh nào có nhiều lượt gọi và thời gian CPU lớn? | Số liệu tổng hợp, không thay thế quan sát latency client |
| **INFO cpu** | Tiến trình Redis tiêu thụ CPU ra sao? | Kết hợp mức dùng CPU theo lõi và máy chủ |
| **CLIENT LIST** | Client nào idle, đang chờ, có buffer lớn? | Các trường chi tiết có thể thay đổi theo phiên bản |
| **SLOWLOG GET** | Lệnh nào tốn thời gian xử lý trong Redis? | Chủ yếu ghi thời gian thực thi lệnh, không bao gồm truyền dữ liệu qua mạng |
| **LATENCY DOCTOR** | Redis có phát hiện các sự kiện trễ nội bộ không? | Cần bật/cấu hình latency monitor phù hợp mới có đủ dữ liệu |
| **INFO persistence** | Có đang chạy RDB/AOF rewrite hoặc sự kiện persistence đáng chú ý không? | Đối chiếu thời điểm tăng latency |

Không nên kết luận “Redis không chậm” chỉ vì SLOWLOG trống. SLOWLOG theo ngưỡng cấu hình và tập trung vào **thời gian chạy lệnh**, trong khi độ trễ ứng dụng còn có thể đến từ hàng đợi ở client, socket, event loop, phản hồi lớn, mạng, thao tác lưu bền hoặc việc máy chủ bị tranh CPU.

Một quy trình chẩn đoán ngắn:

1. Đo thời gian gọi Redis ở **phía ứng dụng** theo từng loại lệnh và phân vị p95/p99; đồng thời phân biệt thời gian chờ lấy connection với thời gian đã gửi request.
2. Đối chiếu **INFO commandstats**, **SLOWLOG** và **INFO cpu** để xem có lệnh nặng hoặc luồng chính quá tải.
3. Đọc **INFO clients** và **CLIENT LIST** để xem connection count, blocked clients, buffer và client nhận chậm.
4. Kiểm tra **INFO persistence**, CPU/memory/đĩa/mạng của máy và thời điểm snapshot, rewrite hoặc fork.
5. Thay đổi **một** yếu tố có thể đo được (cấu trúc lệnh, giới hạn batch, pool, pipeline hoặc I/O threads nếu phù hợp) rồi so sánh lại các phân vị độ trễ dưới cùng tải.

## 10. Thực hành: chứng minh lệnh chờ không khóa toàn server

Bài thực hành này có thể chạy trên Redis cục bộ dành cho học tập, ở port 6379. Mở ba terminal. Không cần thay đổi cấu hình server.

**Terminal A:** gửi một lệnh lấy phần tử từ danh sách chưa có dữ liệu; Redis sẽ đợi tối đa 30 giây.

~~~bash
redis-cli -p 6379 BLPOP lab:queue 30
~~~

**Terminal B:** trong lúc A đang chờ, gửi lệnh PING rồi xem trạng thái các client:

~~~bash
redis-cli -p 6379 PING
redis-cli -p 6379 INFO clients
~~~

Nếu server hoạt động bình thường, PING vẫn trả **PONG** dù terminal A chưa nhận được phần tử. Trong INFO clients, trường **blocked_clients** có thể tăng khi A đang chờ, với điều kiện chưa hết timeout và không có nguồn khác đang đẩy dữ liệu vào danh sách.

**Terminal C:** đẩy dữ liệu vào danh sách để đánh thức A:

~~~bash
redis-cli -p 6379 LPUSH lab:queue "job-001"
~~~

Terminal A nhận được tên danh sách và **job-001**, rồi hoàn thành lệnh BLPOP. Xóa khóa thử nghiệm nếu còn tồn tại:

~~~bash
redis-cli -p 6379 DEL lab:queue
~~~

**Giải thích:** A bị chặn **ở góc nhìn client** vì API đang đợi dữ liệu; Redis vẫn có thể nhận và xử lý lệnh từ B và C. Đó là mô hình chờ theo sự kiện, khác với một đoạn code tự chạy vòng lặp liên tục trên luồng chính để hỏi danh sách đã có phần tử hay chưa.

Để quan sát thêm độ trễ cơ bản của Redis từ một client, có thể chạy lệnh sau trong thời gian ngắn rồi nhấn **Ctrl+C**:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --latency
~~~

Đây chỉ là quan sát tại client đang chạy lệnh, không thể thay thế số đo p95/p99 từ ứng dụng và tải thực tế.

## 11. Các nguyên tắc thiết kế rút ra từ kiến trúc

1. **Giữ thao tác trên luồng chính ngắn và có giới hạn.** Chọn dữ liệu và lệnh phù hợp: INCR cho bộ đếm; HGET thay vì HGETALL khi chỉ cần một trường; truy vấn Sorted Set với khoảng phần tử được giới hạn; SCAN theo từng batch khi duyệt nhiều key.
2. **Dùng connection có chủ đích.** Tái sử dụng kết nối, điều chỉnh pool theo lượng concurrency thực tế và tránh bão kết nối do retry. Các lệnh blocking có thể cần kết nối riêng tùy đặc điểm thư viện client.
3. **Dùng pipeline khi vấn đề là nhiều round trip.** Pipeline làm giảm overhead của các lệnh nhỏ, nhưng phải giới hạn batch và số byte phản hồi. Nó không khắc phục một lệnh chạy lâu trên server.
4. **Không xem I/O threads là giải pháp mặc định cho mọi trường hợp chậm.** Trước tiên xác định nghẽn ở mạng/đọc ghi socket hay ở CPU thực thi lệnh.
5. **Xem persistence và bộ nhớ là một phần của hiệu năng.** Fork, copy-on-write, AOF rewrite, giải phóng nhiều dữ liệu hoặc active expiration đều có thể cạnh tranh tài nguyên với event loop.
6. **Đo từ cả hai phía.** Kết hợp số đo phía ứng dụng, tình trạng buffer/kết nối, thống kê lệnh và thông tin hệ điều hành để giải thích latency.
7. **Khi một instance đạt trần CPU xử lý lệnh, xem xét phân tải.** Tách keyspace thành shard/Redis Cluster hoặc thay đổi mô hình dữ liệu có thể cải thiện throughput; replication chủ yếu giải quyết nhu cầu có bản sao và một số kịch bản đọc, với những đánh đổi nhất quán cần xem xét riêng.

### Những nhầm lẫn thường gặp

| Nhận định | Giải thích đúng |
| --- | --- |
| “Redis single-thread nên chỉ phục vụ được một kết nối.” | Một event loop có thể multiplex rất nhiều socket, chỉ phần lớn logic lệnh được thực thi nối tiếp. |
| “BLPOP chờ 30 giây sẽ làm PING chờ 30 giây.” | Client BLPOP được ghi nhận ở trạng thái chờ; server tiếp tục phục vụ client khác. |
| “Pipeline đồng nghĩa giao dịch nguyên tử.” | Pipeline giảm round trip; MULTI/EXEC hoặc cơ chế nguyên tử khác giải quyết bài toán nhiều thao tác cần tính nhất quán. |
| “Bật bốn I/O threads là Redis chạy bốn lệnh CPU-bound song song.” | I/O threads hỗ trợ một phần xử lý mạng; phần lớn logic lệnh vẫn ở luồng chính. |
| “SLOWLOG trống chứng minh mọi yêu cầu đều nhanh.” | SLOWLOG không thể hiện đầy đủ thời gian mạng, client, hàng đợi và nhiều nguyên nhân trễ khác. |

Nắm chắc ranh giới giữa **socket sẵn sàng**, **lệnh thực thi trên luồng chính** và **công việc nền** là cơ sở để đọc đúng các hiện tượng Redis: có nhiều kết nối nhưng tốc độ vẫn cao, một lệnh nặng có thể kéo dài p99 của cả instance, một lệnh blocking không làm dừng toàn server, và thay đổi pipeline hoặc I/O threads chỉ hiệu quả khi trúng nút thắt thực tế.
