# Hệ thống phân tán, nút độc lập và lỗi từng phần

## 1. Một dịch vụ có nhiều máy: tại sao lại khó hơn một chương trình?

Hãy tưởng tượng một nền tảng học tập trực tuyến phục vụ hàng nghìn học viên. Một yêu cầu “hoàn thành bài học” có thể đi qua nhiều thành phần:

~~~text
Trình duyệt học viên
        |
        v
   API Gateway / Load balancer
        |
        v
   Dịch vụ tiến độ học tập
        |
        +-------------------> Cơ sở dữ liệu chính
        |
        +-------------------> Hàng đợi sự kiện
                                  |
                                  v
                            Worker chứng chỉ
                                  |
                                  v
                            Dịch vụ thông báo
~~~

Các thành phần này có thể chạy ở **những tiến trình, máy chủ, vùng triển khai hoặc hệ thống quản trị khác nhau**, giao tiếp bằng mạng. Nếu mạng giữa API và DB bị trễ, API có thể bị timeout. Nếu worker chứng chỉ bị dừng, học viên vẫn có thể xem bài học nhưng chứng chỉ chưa được cấp. Nếu phản hồi thành công bị mất, trình duyệt không biết thao tác đã được lưu hay chưa.

Đó là điểm khác biệt nền tảng: trong **hệ thống phân tán (distributed system)**, các thành phần có thể **hoạt động, chậm, hỏng hoặc phục hồi độc lập**; không một nút nào có thể trực tiếp quan sát mọi trạng thái tại đúng một thời điểm chung.

Bài thuộc chương **Hệ thống phân tán** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Mục tiêu là xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; từ đó nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế.

Bài tập trung vào ba ý:

1. **Hệ thống phân tán** gồm nhiều nút trao đổi thông điệp để phối hợp mục tiêu chung.
2. **Nút độc lập** có trạng thái, đồng hồ, lịch thực thi và khả năng hỏng/khởi động lại riêng; độc lập không có nghĩa không chia sẻ phụ thuộc.
3. **Lỗi từng phần (partial failure)** xảy ra khi một phần hệ thống có vấn đề trong khi phần khác vẫn hoạt động, khiến trạng thái toàn hệ thống **khó suy đoán** hơn lỗi “tất cả cùng dừng”.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

- Giải thích thế nào là node, process, service, message, network link, cluster và replica.
- Phân biệt **local state** của một nút với **global state** của toàn hệ thống.
- Phân tích một đường đi request và liệt kê những điểm có thể hỏng độc lập.
- Phân biệt **crash**, **omission**, **delay**, **network partition**, **crash-recovery** và **Byzantine behavior** ở mức nhập môn.
- Giải thích tại sao timeout là **nghi ngờ** chứ không phải bằng chứng chắc chắn một nút đã chết.
- Nhận diện các mốc **đã gửi**, **đã nhận**, **đã xử lý**, **đã commit**, **đã phản hồi**.
- Hiểu vì sao retry có thể tạo thông điệp trùng và idempotency/acknowledgment cần được thiết kế theo hợp đồng.
- Phân biệt sơ lược replication, consistency, availability, quorum và network partition mà không coi mọi hệ thống có cùng bảo đảm.
- Đọc một sơ đồ lan truyền lỗi và chọn timeout, retry, circuit breaker, queue hoặc failover phù hợp.
- Thiết kế một workflow thực tế có ghi nhận tiến độ học, phát sự kiện và phục hồi khi một dịch vụ hỏng.
- Đề xuất metric, trace và ca thử nghiệm để phát hiện **partial failure**.

### 1.2. Phạm vi và giới hạn

Đây là bài **nhập môn**. Những chủ đề như Raft, Paxos, consensus proofs, linearizability proofs và transaction protocol được giới thiệu ở mức trực giác để thấy quan hệ giữa các khái niệm; không thay thế đặc tả hoặc triển khai giao thức hoàn chỉnh.

Ví dụ mã Python mang tính minh họa cơ chế và quy tắc thiết kế, không phải một dịch vụ production có sẵn TLS, authentication, persistent storage và fault tolerance đầy đủ. Các khẳng định về hệ thống cụ thể luôn phải đối chiếu **hợp đồng DBMS, API, thư viện và môi trường triển khai** đang dùng.

## 2. Định nghĩa hệ thống phân tán

Một cách hiểu thực dụng:

> Hệ thống phân tán là tập các nút tính toán có khả năng hoạt động tương đối độc lập, giao tiếp qua thông điệp và phối hợp để cung cấp một chức năng chung.

Từ định nghĩa này, có những yếu tố then chốt:

- **Nhiều nút:** mỗi nút giữ phần trạng thái/thực thi của mình.
- **Giao tiếp:** dữ liệu đi qua kênh như mạng, IPC hoặc message broker tùy ranh giới xét.
- **Không có bộ nhớ chung hiển nhiên:** hai máy khác nhau không tự đọc trực tiếp biến `counter` của nhau như hai thread chung process.
- **Tiến trình và thời gian cục bộ:** mỗi nút có scheduler, trạng thái bộ nhớ, thời điểm nhận thông điệp riêng.
- **Mục tiêu chung:** tập các nút hợp tác thực hiện yêu cầu mà người dùng xem như một dịch vụ.

### 2.1. Những ví dụ quen thuộc

| Hệ thống | Những nút/phần có thể độc lập | Phối hợp để làm gì? |
| --- | --- | --- |
| Website thương mại | Frontend, API, DB, cache, queue, payment service | Tạo và thanh toán đơn |
| Nền tảng học tập | API học viên, DB tiến độ, worker chấm bài, notification | Ghi và thông báo kết quả |
| Hệ thống lưu tệp phân tán | Storage nodes, metadata servers, clients | Chia dữ liệu và giữ nhiều bản sao |
| Dịch vụ chat | Gateway, message services, DB, push workers | Gửi/đồng bộ tin nhắn |
| Cơ sở dữ liệu có replication | Primary/leader và replicas | Nhân bản dữ liệu, phục vụ đọc/failover |
| Batch analytics | Coordinator, nhiều worker, storage | Chia dữ liệu và tổng hợp kết quả |

Các thành phần không nhất thiết phải ở **những thành phố khác nhau**. Hai tiến trình độc lập trên cùng một máy cũng có thể dùng kiến trúc trao đổi thông điệp; nhưng nếu cùng mất điện hoặc chung một kernel, chúng không chịu các dạng lỗi độc lập như hai máy khác vùng.

### 2.2. Điều gì chưa đủ để gọi là phân tán?

Một chương trình có 100 thread trong **một process** có concurrency/parallelism nhưng chưa tự có mọi đặc tính của một hệ thống nhiều nút qua mạng. Thread thường chia sẻ bộ nhớ, có thể dùng mutex và chịu chung một số lỗi của process.

Một website có nhiều endpoint nhưng toàn bộ logic chạy trên một process và một DB không tự được coi là “phân tán” chỉ vì có nhiều module. Cần xét **ranh giới thực thi, giao tiếp và lỗi** thực tế.

### 2.3. “Một dịch vụ” không nhất thiết là “một nút”

Một dịch vụ API có thể chạy 20 **replica instance** trên 20 máy/pod. Ngược lại một máy có thể chạy nhiều service processes. Vì vậy:

- `service` là chức năng/hợp đồng cung cấp.
- `instance` là một bản thực thi của service.
- `node` thường là một đơn vị được xét trong giao thức hay triển khai: tiến trình, máy hoặc thành viên cluster theo ngữ cảnh.

Luôn nêu rõ **đang coi cái gì là một node** khi thảo luận về số lỗi hệ thống chịu được.

## 3. Vì sao phải dùng nhiều nút?

Những động cơ chính:

1. **Mở rộng năng lực (scalability):** phân tải yêu cầu hoặc dữ liệu cho nhiều máy.
2. **Khả dụng (availability):** cố giữ chức năng phục vụ khi một số thành phần hỏng.
3. **Độ bền dữ liệu (durability):** lưu nhiều bản sao và cơ chế phục hồi phù hợp.
4. **Độ trễ địa lý:** đặt thành phần hoặc bản sao gần người dùng/nguồn dữ liệu.
5. **Cô lập trách nhiệm:** tách dịch vụ chấm bài, tiến độ, báo cáo, gửi email.
6. **Xử lý khối lượng lớn:** phân chia tác vụ batch/map-reduce/stream processing.

Nhưng mọi lợi ích có **chi phí**:

- Phải xử lý **lỗi mạng** và request không biết kết quả.
- Cần xác định dữ liệu nào là nguồn sự thật và bản sao nào có thể cũ.
- Quan sát và debug khó hơn do log nằm trên nhiều nút.
- Hạn chế đồng bộ hóa trực tiếp giữa nút làm thứ tự sự kiện trở nên khó hiểu.
- Triển khai và bảo mật nhiều thành phần phức tạp hơn.
- Chi phí mạng, serialization, consensus hoặc giao dịch xuyên dịch vụ có thể lớn.

**Không nên biến mọi ứng dụng nhỏ thành microservices** chỉ vì chia nhiều nút trông linh hoạt. Nếu không có nhu cầu cụ thể, một ứng dụng đơn khối được thiết kế tốt có thể đơn giản, dễ giữ giao dịch và dễ vận hành hơn.

## 4. Nút độc lập: độc lập ở những khía cạnh nào?

Trong hệ thống phân tán, các nút không cần đồng bộ từng bước bằng một đồng hồ hay một biến chung duy nhất.

### 4.1. Lịch thực thi riêng

Nút A có thể đang thực thi CPU, nút B đang chờ file I/O, nút C đang khởi động lại. Mỗi nút có tiến độ tùy scheduler và tài nguyên.

~~~text
Thời gian tương đối ------->
Node A: xử lý --- gửi M1 ------- xử lý M2 ---+
Node B: chờ ------ nhận M1 --- ghi DB --------+
Node C: --------------- restart ---- nhận M3 -+
~~~

Không có quy tắc “bước thứ ba của A xảy ra cùng lúc bước thứ ba của B”.

### 4.2. Trạng thái cục bộ

Mỗi nút biết chắc hơn về:

- Bộ nhớ/trạng thái của chính nó.
- Kết quả thao tác local đã được API xác nhận.
- Thông điệp mà nó **đã nhận** hoặc đã gửi thành công theo mốc giao tiếp đang dùng.
- Đồng hồ và bộ đếm local của nó.

Nút A **không trực tiếp biết** DB của B đã commit hay chưa, trừ khi giao thức cho A một kết quả đủ tin cậy theo hợp đồng.

### 4.3. Đường hỏng riêng

Một tiến trình có thể crash mà máy chủ khác vẫn sống. Một mạng con có thể mất kết nối tới DB nhưng các nút trong mạng con vẫn gọi nhau. Một disk gần đầy làm node X không ghi được nhưng node Y tiếp tục trả kết quả.

### 4.4. “Độc lập” không có nghĩa không có phụ thuộc chung

Hai instance trên hai máy có thể cùng phụ thuộc:

- Cùng DB primary.
- Cùng DNS server hoặc certificate authority.
- Cùng nguồn điện, khu vực mạng hoặc availability zone.
- Cùng secrets/configuration service.
- Cùng load balancer.
- Cùng hệ thống lưu trữ mạng.

Đây là **shared fate** hoặc common-mode failure: một lỗi ở thành phần chung có thể làm cả hai instance mất chức năng dù bản thân từng instance không crash.

### 4.5. Nút độc lập vẫn cần hợp đồng phối hợp

Phối hợp có thể dựa vào:

- Request/response qua HTTP/gRPC.
- Message queue/event stream.
- Shared database hoặc distributed storage.
- Leader/replication protocol.
- Transaction hoặc các state machine được đồng bộ hóa.

Độc lập là tính chất của **vòng đời và đường thực thi**, không phải lời hứa rằng các nút luôn tạo kết quả nhất quán mà không cần giao thức.

## 5. Trạng thái cục bộ và trạng thái toàn cục

Xét hai nút:

~~~text
Node A: order_status = "submitted"
Node B: order_status = "paid"
~~~

Nếu không biết A/B giữ phần dữ liệu nào, phiên bản cập nhật ra sao và các message nào đang trên đường, không thể chỉ nhìn hai chuỗi trên rồi khẳng định toàn hệ thống đang đúng hay sai.

### 5.1. Global state gồm gì?

Một cách trực giác, **global state** bao gồm:

- Trạng thái local của tất cả các nút trong phạm vi xét.
- Trạng thái những kênh thông điệp: message đang trên đường, đã gửi nhưng chưa nhận, v.v.
- Thông tin giao thức về thứ tự/phiên bản cần thiết để diễn giải.

Không một nút nào có thể lấy ảnh chụp “toàn hệ thống cùng đúng một nano-giây” chỉ bằng cách đọc biến local của mình.

### 5.2. Ví dụ tiền chuyển chưa xuất hiện ở bên nhận

~~~text
A gửi lệnh ghi nhận tiến độ -> message đang trên mạng -> B chưa nhận

Quan sát A: đã gọi send, trả thành công ở buffer local.
Quan sát B: chưa có update.
Global state: message có thể đang trên đường.
~~~

Nếu chỉ đọc A và B mà bỏ qua **message in transit**, có thể nhầm là thông điệp đã bị mất.

### 5.3. Vì sao quan sát global state khó?

- Không có đồng hồ vật lý toàn cục chính xác tuyệt đối.
- Truy vấn trạng thái từng nút cũng mất thời gian.
- Trạng thái thay đổi trong lúc ta đo.
- Thông điệp có thể tới theo thứ tự khác.
- Một nút có thể không phản hồi vì mạng chậm hoặc vì crash.

Những bài toán **distributed snapshot** giải quyết vấn đề chụp trạng thái nhất quán trong một số giả định cụ thể; không thể chỉ gọi đồng thời ba API rồi xem đó là snapshot nguyên tử.

## 6. Thông điệp qua mạng khác lời gọi hàm trong một process

Trong một chương trình local:

~~~python
result = calculate_score(submission)
~~~

Nếu hàm thuần, không có I/O hoặc trạng thái ngoài, kết quả gắn với luồng thực thi và bộ nhớ local khá rõ.

Khi thay bằng lời gọi dịch vụ:

~~~text
result = remote_score_service.calculate(submission)
~~~

thao tác thực sự có thể gồm:

~~~text
serialize request
     |
     v
network send
     |
     v
remote kernel receive
     |
     v
remote service decode / validate
     |
     v
remote processing / DB
     |
     v
serialize response
     |
     v
network return
     |
     v
client decode response
~~~

### 6.1. Điểm có thể thất bại

- Serialization không phù hợp schema/version.
- DNS, routing hoặc TLS handshake lỗi.
- Connection bị từ chối/đứt hoặc quá hạn.
- Remote service bận, crash hoặc thiếu quyền.
- DB phía remote chậm hoặc từ chối transaction.
- Response đã được tạo nhưng không về tới client.
- Client nhận nhưng không hiểu phiên bản protocol.
- Caller timeout dù remote vẫn đang làm việc.

Vì vậy remote call không nên bị thiết kế như một phép gọi hàm local chỉ “hơi chậm hơn”. Nó phải có **timeout, error contract, retry policy, idempotency và observability** phù hợp.

### 6.2. Mốc “đã gửi” khác “đã xử lý”

| Mốc | Điều có thể biết | Điều chưa chắc biết |
| --- | --- | --- |
| Client đưa request vào buffer gửi | API local đã tiếp nhận byte theo hợp đồng | Server đã đọc hay chưa |
| Server nhận đủ request | Dữ liệu đã tới tầng nhận của server | Nghiệp vụ đã thành công hay chưa |
| Server bắt đầu xử lý | Handler đang chạy | Có commit hay không |
| DB báo commit thành công | Giao dịch đã đạt mốc commit theo hợp đồng DB | Client đã nhận thông báo chưa |
| Server gửi response | Response đã được chuyển qua tầng gửi | Client đã nhận/đọc/ghi nhận chưa |
| Client nhận ACK ứng dụng | Server đã cam kết một trạng thái được ACK mô tả | Mọi replica hoặc hệ thống phụ đều đã cập nhật chưa |

Thiết kế protocol phải định nghĩa **ACK xác nhận mốc nào**, không chỉ đặt tên message là `success`.

## 7. Network: latency, bandwidth và độ bất định

Hai nút thường kết nối qua mạng có **độ trễ (latency)** và **băng thông (bandwidth)** hữu hạn.

### 7.1. Latency khác bandwidth

- **Latency:** khoảng thời gian từ khi gửi yêu cầu tới mốc đáp ứng được định nghĩa.
- **Bandwidth:** lượng dữ liệu có thể truyền trên mỗi đơn vị thời gian.

Một message nhỏ có thể tốn đáng kể thời gian do round-trip, handshake hoặc scheduling. Một luồng dữ liệu lớn lại có thể bị giới hạn bởi bandwidth.

### 7.2. Sự biến thiên độ trễ

Độ trễ mạng thay đổi do:

- Hàng đợi router/switch.
- Tranh chấp bandwidth.
- Retransmission.
- Load balancer và TLS.
- Garbage collection hoặc process scheduling tại server.
- DB lock/I/O trong đường request.
- Lỗi và thay đổi routing.

Một request chậm **không chứng minh ngay** đường mạng đang chậm; nguyên nhân có thể ở server hoặc DB.

### 7.3. Network không hứa mọi message đến đúng một lần

Tùy giao thức/tầng:

- UDP có thể mất, trùng hoặc đảo thứ tự datagram.
- TCP cung cấp luồng byte có thứ tự trong **một kết nối hoạt động**, nhưng không tự biết ranh giới message ứng dụng, không hứa request nghiệp vụ được thực thi đúng một lần.
- Message broker có thể redeliver sau timeout/consumer crash tùy hợp đồng.
- Chuyển sang connection mới không tự phục hồi ngữ nghĩa “request cũ đã commit hay chưa”.

Phải phân biệt **delivery của byte**, **delivery của message** và **effect của nghiệp vụ**.

### 7.4. Dễ nhầm lẫn về timeout

Nếu client đặt 500 ms timeout và không có response, có nhiều khả năng:

~~~text
(1) request chưa tới server.
(2) request đã tới nhưng đang chờ queue.
(3) server đang chạy và sẽ hoàn tất ở 700 ms.
(4) server đã commit rồi nhưng response bị mất.
(5) server crash trước commit.
(6) client không đọc response kịp do chính nó bận.
~~~

Timeout chỉ báo **chưa thấy kết quả trước deadline** từ góc nhìn caller.

## 8. Tính đồng thời và tính không xác định của thứ tự sự kiện

Nhiều nút có thể xử lý các message một cách xen kẽ. Nếu không có một quan hệ nhân quả hoặc giao thức sắp thứ tự đủ mạnh, hai người quan sát có thể thấy những thứ tự khác nhau.

### 8.1. Hai yêu cầu cập nhật cùng đối tượng

~~~text
Client A: gửi "đặt trạng thái = completed"
Client B: gửi "đặt trạng thái = cancelled"

Service X nhận A trước B.
Service Y nhận B trước A.
~~~

Nếu cả hai service được phép tự ý ghi trạng thái mà không có quy tắc conflict resolution/versioning, dữ liệu có thể phân kỳ.

### 8.2. Thứ tự gửi không nhất thiết là thứ tự xử lý

Ngay cả khi một nút gửi M1 rồi M2, hai message có thể đi qua hai kênh/queue khác nhau hoặc bị xử lý bởi worker có độ trễ khác nhau. **Thứ tự hoàn thành không tự bằng thứ tự gửi**.

Trên cùng một kết nối TCP, byte giữ thứ tự trong luồng kết nối theo hợp đồng, nhưng **xử lý ứng dụng** vẫn có thể song song và tạo side effect theo thứ tự khác.

### 8.3. Khi nào cần thứ tự?

Không phải mọi việc đều cần một thứ tự toàn cục:

- Đếm lượt xem của các học viên độc lập có thể cho phép xử lý song song.
- Cập nhật trạng thái của **cùng một lượt nộp** có thể cần version hoặc state machine.
- Thanh toán có thể cần ràng buộc serializable/atomic trên tài khoản liên quan.
- Logs phục vụ điều tra có thể cần correlation ID và causality, không chỉ timestamp.

**Đừng trả chi phí coordination toàn hệ thống** nếu yêu cầu thật chỉ là giữ thứ tự theo một khóa nghiệp vụ.

## 9. Lỗi từng phần là gì?

**Lỗi từng phần (partial failure)** xảy ra khi một số thành phần không thể thực hiện công việc như mong đợi trong khi những thành phần khác vẫn có thể hoạt động.

~~~text
                Người dùng
                   |
              Load balancer
                /       \
             API A      API B
               |          |
               X          v
           Không tới DB   Cache vẫn đọc được
               |
           Ghi bị gián đoạn
~~~

Trong ví dụ, API B vẫn có thể phục vụ một số lượt đọc cache trong khi API A không thể ghi DB. Không thể chỉ gắn một nhãn `system_up=True/False` rồi mô tả đủ tình huống.

### 9.1. Lỗi từng phần khác lỗi toàn bộ

Một process đơn lẻ bị crash thường khiến mọi chức năng chạy trong process đó cùng dừng. Trong hệ phân tán, một node có thể crash, một nhóm node còn chạy; một phần đường truyền mất, phần khác vẫn hoạt động.

Hệ quả:

- Hệ thống có thể **phục vụ một số chức năng nhưng không phục vụ chức năng khác**.
- Các node có thể quan sát **trạng thái khác nhau** về một sự kiện.
- Một workflow có thể **thành công một phần**.
- Một node có thể **không biết** node khác chết hay chỉ chậm.

### 9.2. Process còn sống chưa chắc sẵn sàng phục vụ

Một instance trả 200 ở endpoint `/health` chưa chứng minh DB, queue và các phụ thuộc đều sẵn sàng. Nên phân biệt:

- **Liveness:** tiến trình/cơ chế vẫn chạy.
- **Readiness:** instance đủ điều kiện nhận lưu lượng theo hợp đồng.
- **Dependency health:** các hệ phụ thuộc có dùng được không.
- **Business health:** luồng nghiệp vụ thực tế có hoàn thành không.

### 9.3. Ví dụ thành công một phần

~~~text
(1) DB ghi tiến độ completed                -> SUCCESS
(2) Worker phát chứng chỉ                   -> FAILED
~~~

Nếu hoàn thành bài học là tác vụ cốt lõi, hệ thống có thể giữ bước (1) và thử lại bước (2). Nếu nghiệp vụ yêu cầu cả hai không thể tách rời, phải thiết kế cơ chế phối hợp/commit tương ứng. **Hai lời gọi tới hai service không mặc nhiên tạo một transaction nguyên tử.**

## 10. Những mô hình lỗi thường gặp

| Loại lỗi | Ví dụ | Điều cần chú ý |
| --- | --- | --- |
| **Crash-stop** | Node dừng và không trở lại trong mô hình | Peer có thể chưa biết nó đã dừng |
| **Crash-recovery** | Node dừng rồi restart | RAM mất; state bền có thể khôi phục |
| **Omission** | Không gửi/nhận được một message | Có thể do sender, network, receiver hoặc middleware |
| **Timing failure** | Reply tới sau deadline | Trễ khác sai kết quả |
| **Network partition** | Hai nhóm nút không phối hợp được qua mạng | Nhóm nào cũng có thể còn chạy nội bộ |
| **Byzantine failure** | Node gửi thông tin sai hoặc mâu thuẫn tùy ý | Mạnh hơn crash fault, cần cơ chế chịu lỗi riêng |
| **Common-mode failure** | Nhiều replica cùng hỏng do cấu hình sai | Các node không hỏng độc lập |

### 10.1. Crash-stop và crash-recovery không phải một

Trong **crash-stop**, node đã ngừng thì không tham gia lại trong mô hình. Trong **crash-recovery**, node có thể reboot và tiếp tục, nhưng phải xử lý session, lease, logs, checkpoint và trạng thái chưa hoàn tất.

Một worker khởi động lại có thể đọc lại công việc cũ hoặc nhận message trùng; restart **không tự biết** thao tác trước khi crash đã commit chưa.

### 10.2. Omission và message loss

Không có ACK không chứng minh message chưa tới. Các khả năng gồm sender chưa gửi, message ở trên đường, receiver bận, receiver đã commit nhưng ACK mất, hoặc lỗi protocol.

### 10.3. Network partition

~~~text
Nhóm A                          Nhóm B
+-----------------+             +-----------------+
| Node 1   Node 2 |   X X X X   | Node 3   Node 4 |
+-----------------+             +-----------------+
       |                               |
   Các nút A                         Các nút B
   còn nói chuyện                    còn nói chuyện
   nội bộ                             nội bộ
~~~

Mỗi bên có thể tin bên kia không hoạt động. Nếu cả hai tự nhận quyền ghi mà không có coordination, có thể tạo **split brain**.

### 10.4. Byzantine không phải lỗi mặc định của mọi hệ thống

Một node Byzantine có thể gửi giá trị khác nhau cho những peer khác nhau hoặc hành động tùy ý với protocol. Những giao thức chỉ chịu crash fault **không tự chịu** Byzantine. Khi nói “chịu được f lỗi”, phải nêu **mô hình lỗi và giả định**.

### 10.5. Lỗi tương quan

Ba instance trên ba máy nhưng cùng dùng một DB, một cấu hình hỏng hoặc một DNS server vẫn có thể hỏng cùng lúc. Số replica không tự tạo fault tolerance nếu mọi replica có **điểm lỗi chung**.

## 11. Timeout không chứng minh một node đã chết

A gửi request đến B nhưng không nhận response sau 2 giây:

~~~text
Node A                                   Node B
  |-------------- request -------------->|
  |                                      |
  |          ... không thấy ACK ...      |
  |                                      |
  |---- TIMEOUT tại phía A               |
~~~

Có nhiều kịch bản cùng cho quan sát này:

1. Request bị mất trước khi tới B.
2. Request tới B nhưng đang chờ queue/DB.
3. B đã commit nhưng response bị mất.
4. B đang bị pause bởi scheduler/GC.
5. B crash trước hoặc sau thao tác.
6. A có vấn đề mạng hoặc không kịp đọc response.

**Timeout chỉ nói A chưa nhận được kết quả đúng hạn**, không đủ chứng minh B chết hoặc thao tác chắc chắn chưa xảy ra.

### 11.1. Mô hình đồng bộ và bất đồng bộ

- **Synchronous model:** giả định có cận thời gian xử lý/truyền được biết theo mô hình.
- **Asynchronous model:** không có cận cố định đã biết cho message delay/scheduling; một timeout hữu hạn không phân biệt chắc chắn chậm với crash.
- **Partially synchronous model:** có thể có cận thời gian phù hợp sau một thời kỳ không biết trước, hoặc biết tồn tại cận nhưng không biết giá trị chính xác.

Những định lý và giao thức phân tán phụ thuộc mạnh vào các giả định này.

### 11.2. Ngắn hay dài đều đánh đổi

| Deadline ngắn | Deadline dài |
| --- | --- |
| Nhanh phát hiện nghi ngờ/fallback | Tránh một phần false positive khi tải chậm |
| Dễ timeout nhầm node khỏe | Người dùng chờ lâu khi node thật hỏng |
| Dễ kích hoạt retry storm | Giữ tài nguyên chờ lâu |
| Dễ tạo failover churn | Chậm phục hồi chức năng khi mất peer |

Đặt deadline theo p95/p99, ngân sách end-to-end, lỗi thường gặp và chính sách retry. Không có một giá trị tối ưu áp dụng mọi mạng.

### 11.3. Không đồng nhất timeout với kết quả thất bại

Đối với một lệnh ghi, nên phân biệt `SUCCEEDED`, `FAILED` khi biết chắc và `UNKNOWN/PENDING` khi không có kết luận. Nếu trạng thái là UNKNOWN, **tra cứu bằng request ID** hoặc reconciliation thường an toàn hơn “ghi lại như một lệnh mới”.

## 12. Heartbeat và bộ phát hiện lỗi

**Heartbeat** là thông điệp định kỳ một node gửi để báo nó vẫn đang hoạt động theo một phần protocol.

~~~text
Node B gửi:   t=0 HEARTBEAT
              t=1 HEARTBEAT
              t=2 HEARTBEAT
              t=3 [mạng chậm]
              t=4 HEARTBEAT đến muộn

Node A thấy:  t=2 lần cuối
              t=3.5 nghi ngờ B
              t=4 B có lại heartbeat
~~~

### 12.1. Failure detector có thể nghi ngờ sai

Trong điều kiện mạng chậm, A có thể **suspect** B dù B không crash. Không có heartbeat đủ nhanh **không phải bằng chứng chết tuyệt đối** nếu chưa có giả định thời gian mạnh.

### 12.2. Mô hình Python chỉ đo local time

~~~python
import time


class HeartbeatObserver:
    def __init__(self, suspect_after: float):
        if suspect_after <= 0:
            raise ValueError("suspect_after phải dương")
        self.threshold = suspect_after
        self.last_seen = {}

    def observe(self, node_id: str) -> None:
        self.last_seen[node_id] = time.monotonic()

    def suspected(self, node_id: str) -> bool:
        last = self.last_seen.get(node_id)
        if last is None:
            return True
        return time.monotonic() - last > self.threshold


observer = HeartbeatObserver(suspect_after=3.0)
observer.observe("node-B")
print(observer.suspected("node-B"))  # Thường False ngay sau observe.
~~~

Đây chỉ là mô hình local memory. Không có I/O mạng thực, không triển khai failure detector phân tán, không bầu leader và không thể so trực tiếp trị tuyệt đối `time.monotonic()` của hai máy khác nhau.

### 12.3. Heartbeat còn không chứng minh nghiệp vụ sẵn sàng

Một node có thể gửi heartbeat trong khi không ghi được DB, hết disk hoặc thiếu quyền. Vì thế cần phân biệt **liveness**, **readiness**, **dependency readiness** và **business-level correctness**.

### 12.4. Suspicion không phải quyền tự làm leader

Từ việc A nghi ngờ B, không thể tự cho A quyền ghi vào mọi replica; cần coordination, epoch/quorum/lease và fencing theo protocol. Nếu không, partition có thể khiến cả A và B tin mình là primary.

## 13. Vùng lỗi và rủi ro nhiều nút hỏng cùng nhau

Một **failure domain** là tập thành phần có thể cùng bị ảnh hưởng bởi một sự cố.

~~~text
Region R
  |
  +-- Zone A
  |    +-- Host A1: Node 1, Node 2
  |    +-- Host A2: Node 3
  |
  +-- Zone B
       +-- Host B1: Node 4
~~~

Một process crash có thể chỉ ảnh hưởng một process. Host crash ảnh hưởng những process trên host. Sự cố zone có thể ảnh hưởng nhiều host. Cấu hình sai được triển khai toàn hệ thống có thể ảnh hưởng cả các zone.

### 13.1. Nhiều replica không tự là nhiều fault domain

Ba instance trên cùng một host vẫn cùng chịu lỗi host. Ba instance trên ba host nhưng dùng một DB primary vẫn có **điểm lỗi chung ở DB**. Nếu độ bền/khả dụng là mục tiêu, phải tính những phụ thuộc như DNS, certificate, điện, storage và network.

### 13.2. Lỗi có thể tương quan

Các ví dụ common-mode failure:

- Cùng phiên bản phần mềm có lỗi gây crash khi nhận một input.
- Một lệnh deploy xóa nhầm cấu hình trên mọi máy.
- Một secret hết hạn đồng loạt.
- Cùng một cloud control plane không phục vụ được.
- Một shared storage bị đầy.
- Một upstream API rate-limit cả cụm.

Giả định “mỗi node hỏng độc lập với xác suất 1%” là **một mô hình cần kiểm chứng**, không phải tính chất mặc định của hệ thống thực.

### 13.3. Giảm phạm vi ảnh hưởng

Những cách tổ chức phổ biến:

- Trải replica qua fault domain hợp lý.
- Canary/staged rollout thay vì cập nhật đồng loạt.
- Giới hạn số request/task trên mỗi dịch vụ.
- Circuit breaker và bulkhead để ngăn lỗi kéo dây chuyền.
- Backup và kiểm tra restore.
- Định nghĩa và kiểm thử kế hoạch failover.

Mỗi biện pháp chỉ bảo vệ **một nhóm lỗi** và có chi phí, không biến hệ thống thành “không thể hỏng”.

## 14. Split brain: khi nhiều phía tự tin mình đang đúng

Giả sử một hệ thống lưu kết quả học tập có một node ghi chính `P` và một bản dự phòng `S`:

~~~text
             Network partition
       P                         S
  primary cũ  X X X X X X    standby
      |                           |
  Tiếp tục nhận ghi         Tự nhận primary
      |                           |
  score = 8.5                score = 9.0
~~~

Nếu cả hai nhận ghi độc lập rồi mạng hồi phục, ta phải giải quyết **hai phiên bản xung đột**. Nếu nghiệp vụ cần một thứ tự ghi duy nhất, không thể chỉ nói “lấy dữ liệu mới nhất theo đồng hồ” mà coi xong.

### 14.1. Vì sao heartbeat không đủ?

Một bên không nghe heartbeat của bên kia có thể vì:

- Peer crash.
- Mạng phân tách.
- Scheduler/GC pause.
- Kênh heartbeat bị chặn.
- Peer bị quá tải.

Tự động trao quyền primary chỉ bằng timeout có thể khiến **cả hai phía** đồng thời phục vụ ghi.

### 14.2. Những khái niệm bảo vệ thường gặp

- **Quorum-based decision:** một quyết định cần đủ thành viên tham gia theo protocol.
- **Term/epoch:** phiên/lần lãnh đạo tăng dần để phân biệt leader cũ và mới.
- **Fencing token:** giá trị kiểm soát giúp nguồn tài nguyên từ chối hoạt động ghi của chủ sở hữu đã lỗi thời.
- **Lease:** quyền tạm thời theo thời gian, cần giả định clock/timeouts và cơ chế chống chủ cũ quay lại.
- **Conflict resolution:** hợp đồng giải quyết khi hệ thống thực sự cho phép nhiều người ghi rồi hòa giải.

Không được coi riêng một số thứ tự tăng dần là fencing thật nếu hệ thống lưu trữ bên dưới **không kiểm tra và từ chối** token cũ.

### 14.3. Khi nào có thể cho hai bên tiếp tục?

Có hệ thống chấp nhận nhiều writer rồi **merge** dữ liệu theo mô hình riêng; ví dụ một số loại counter hoặc dữ liệu sự kiện có thể dùng phép hợp nhất có tính chất xác định. Nhưng các thao tác như thanh toán, số dư hoặc một trạng thái đơn nhất có thể không chấp nhận kiểu merge đơn giản.

Tính “đúng” tùy **ngữ nghĩa dữ liệu và consistency contract**, không phải cứ có replication là có một đáp án duy nhất.

## 15. Một request có nhiều mốc thành công khác nhau

Xem lời gọi cập nhật điểm:

~~~text
Client             API              Database
  |                  |                 |
  | POST /score      |                 |
  |----------------->|                 |
  |                  | BEGIN/UPDATE    |
  |                  |---------------->|
  |                  | COMMIT          |
  |                  |---------------->|
  |                  |<---- SUCCESS ---|
  |<--- HTTP 200 ----|                 |
~~~

Có các mốc:

1. Client giao byte cho API gửi local.
2. Request qua mạng và API đã nhận đủ.
3. Handler xử lý/kiểm tra quyền.
4. DB nhận lệnh.
5. DB xác nhận transaction commit theo hợp đồng.
6. API tạo và gửi response.
7. Client thực sự nhận response.
8. Client ghi nhận trạng thái nhận được vào logic của mình.

### 15.1. Crash sau commit, trước response

~~~text
Client                API                 DB
  |------ request ---->|                  |
  |                    |-- COMMIT ------->|
  |                    |<-- COMMIT OK ----|
  |                    X crash            |
  |   timeout          |                  |
~~~

Client không thấy ACK nhưng dữ liệu **đã có thể được commit**. Nếu gửi lại thao tác “cộng điểm +1” như một yêu cầu mới, hiệu ứng có thể xảy ra hai lần.

### 15.2. Crash trước commit

Nếu transaction bị rollback trước commit, điểm có thể chưa thay đổi. Tuy nhiên **cùng một biểu hiện timeout ở client** có thể xuất hiện trong cả trường hợp đã và chưa commit.

### 15.3. Kết quả không rõ không nên gộp vào thất bại

Một state machine nghiệp vụ nên cân nhắc:

~~~text
UNKNOWN/PENDING
    | query by request ID
    +---> SUCCEEDED
    +---> FAILED
    +---> STILL_UNKNOWN / RETRY_LATER
~~~

Không có ACK không phải bằng chứng chắc rằng giao dịch bị từ chối. Khi yêu cầu có side effect, việc **tra cứu kết quả cũ** hoặc retry idempotent thường quan trọng hơn một biến thành công/thất bại duy nhất.

## 16. Retry và các cấp độ bảo đảm

Thử lại sau lỗi mạng có thể giúp phục vụ request, nhưng cũng tạo **message trùng** hoặc thực hiện side effect nhiều lần.

### 16.1. Ba mô hình thường được nhắc đến

| Mô hình | Mục tiêu theo phạm vi nêu rõ | Đánh đổi |
| --- | --- | --- |
| **At-most-once** | Không áp dụng hơn một lần theo cơ chế | Có thể bỏ sót khi lỗi |
| **At-least-once** | Có thể thử/giao lại để tăng cơ hội xử lý | Có thể có duplicate |
| **Exactly-once effect** | Một hiệu ứng nghiệp vụ chỉ được áp dụng một lần theo cơ chế | Cần dedup/transaction hoặc kỹ thuật khác với phạm vi rõ |

**Exactly-once effect không tự xuất hiện chỉ vì dùng TCP, HTTP 200, queue hay future.** Những bảo đảm phụ thuộc mốc ACK, crash model, lưu bền, idempotency và các giả định của hệ thống.

### 16.2. Retry storm

Nếu 1000 client cùng hết hạn và mỗi client retry ngay 5 lần, một server vốn quá tải có thể nhận nhiều hơn hàng nghìn lần gọi trong một khoảng ngắn.

Giảm rủi ro bằng:

- Retry chỉ lỗi có khả năng tạm thời.
- **Exponential backoff + jitter**.
- Giới hạn số lần thử, deadline tổng.
- Admission control, circuit breaker và hạn mức đồng thời.
- Cơ chế idempotent cho thao tác có side effect.
- Phân biệt retry attempts với unique business requests trong metrics.

### 16.3. Deadline end-to-end

Nếu một người dùng có deadline 3 giây, không nên thử năm lần, mỗi lần đợi đủ 3 giây, rồi nói rằng request vẫn tuân deadline. Retry phải tiêu trong **cùng một ngân sách thời gian** hoặc chuyển sang trạng thái bất đồng bộ có thể tra cứu.

### 16.4. Lệnh đặt giá trị khác lệnh tăng giá trị

- `SET completed = true` có thể có hiệu ứng lặp giống nhau nếu mọi điều kiện tương đương.
- `INCREMENT counter BY 1` nếu chạy hai lần thì tăng hai đơn vị.
- `SET score = 8` cũng có thể sai nếu ghi đè phiên bản score mới hơn do request cũ tới muộn.

Vì thế ngoài idempotency còn phải xét **version/order/valid state transition**.

## 17. Idempotency: một request ID và một hiệu ứng được bảo vệ

**Idempotent operation** là thao tác thực hiện lại với cùng đầu vào theo hợp đồng vẫn tạo hiệu ứng tương đương một lần, trong phạm vi được định nghĩa.

### 17.1. Ví dụ học viên hoàn thành một bài

Nghiệp vụ: một cặp (`student_id`, `lesson_id`) chỉ có một trạng thái “đã hoàn thành” cuối cùng.

Có thể mô hình hóa bằng ràng buộc duy nhất:

~~~sql
-- Cú pháp PostgreSQL minh họa.
CREATE TABLE lesson_completions (
    student_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    request_id UUID NOT NULL UNIQUE,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, lesson_id)
);
~~~

Client gửi cùng `request_id` khi retry cùng một request. Bảng có hai ràng buộc với mục đích khác nhau:

- `PRIMARY KEY(student_id, lesson_id)`: một cặp học viên–bài học không bị ghi trùng trạng thái hoàn thành.
- `UNIQUE(request_id)`: một ID yêu cầu không được dùng để tạo hai hàng khác nhau.

### 17.2. Ghi lại mà không nhân đôi hàng

~~~sql
-- Giả định UUID và student_id/lesson_id đã được xác thực.
INSERT INTO lesson_completions
    (student_id, lesson_id, request_id)
VALUES
    (101, 12, '00000000-0000-4000-8000-000000000001')
ON CONFLICT (student_id, lesson_id) DO NOTHING;
~~~

Câu lệnh này tránh chèn trùng **cặp khóa chính**. Nếu `request_id` trùng ở một cặp khác, ràng buộc `UNIQUE(request_id)` vẫn có thể báo lỗi: đây là tín hiệu cần kiểm tra, không nên tự chuyển thành thành công.

**Lưu ý sâu hơn:** để có một API idempotent hoàn chỉnh, server nên kiểm tra `request_id` gắn với **cùng payload/người gọi**, lưu kết quả/response cần thiết trong cùng transaction phù hợp và xử lý những request đồng thời. Trên một giao thức “mỗi học viên hoàn thành đúng một lần”, PK nghiệp vụ giải quyết một phần, nhưng không thay toàn bộ state machine.

### 17.3. Vì sao set trong RAM chưa đủ?

~~~python
# Mã mô phỏng local, KHÔNG an toàn làm dedup phân tán:
seen = set()

def handle(request_id):
    if request_id in seen:
        return "already_done"
    seen.add(request_id)
    return "applied"
~~~

Nếu chạy hai instance, chúng có **hai tập seen khác nhau**. Restart cũng có thể làm mất dữ liệu, còn một giao thức check-then-add chưa đồng bộ có thể race. Cần ràng buộc **bền vững và nguyên tử** tại nơi các writer cùng phối hợp, hoặc một cơ chế phân tán được thiết kế thích hợp.

### 17.4. Idempotency key phải có thời hạn/phạm vi rõ

Những câu hỏi cần trả lời:

- Key duy nhất theo người dùng, loại thao tác, tenant hay toàn hệ thống?
- Nếu một key được dùng lại với payload khác, server báo lỗi hay xử lý thế nào?
- Trạng thái dedup lưu bao lâu, có bị xóa trước khi retry muộn tới không?
- Nếu server đã commit nhưng trả response bị mất, có thể **trả lại kết quả cũ** không?
- Nhiều region có nhìn cùng trạng thái dedup theo bảo đảm consistency mong muốn không?

Thiết kế key chỉ là bước đầu; **ngữ nghĩa và lưu trữ của trạng thái dedup** mới quyết định hiệu quả thật.

## 18. Thứ tự, đồng hồ và quan hệ nhân quả

Trong cùng một process, ta dễ tưởng một đồng hồ duy nhất quyết định thứ tự mọi sự kiện. Nhưng đồng hồ vật lý của nhiều máy có thể chênh lệch do cấu hình, drift, đồng bộ thời gian và thay đổi hệ thống.

### 18.1. Timestamp không phải bằng chứng thứ tự tuyệt đối

~~~text
Node A thực hiện event E1 lúc local clock = 10:00:02
Node B thực hiện event E2 lúc local clock = 10:00:01
~~~

Không thể kết luận E2 xảy ra trước E1 **trong thời gian thực** nếu không biết sai số đồng hồ. Đặc biệt, `ORDER BY created_at` giữa hai máy không bảo đảm tái hiện đúng thứ tự nhân quả của mọi sự kiện.

### 18.2. Happened-before ở mức trực giác

Ta có thể suy luận thứ tự nhân quả khi:

1. Hai sự kiện nằm trong cùng một tiến trình theo thứ tự chương trình.
2. Một message được gửi trước khi nó được nhận.
3. Quan hệ bắc cầu: nếu A xảy ra trước B, B trước C thì A trước C.

Ký hiệu:

\[
a \rightarrow b
\]

để chỉ sự kiện `a` **happened-before** `b` theo quan hệ nhân quả được định nghĩa, không phải phép trừ hay độ lớn timestamp.

### 18.3. Những sự kiện không liên hệ nhân quả có thể đồng thời

Nếu hai nút độc lập cập nhật hai bài học khác nhau mà không giao tiếp, có thể không có quan hệ happened-before giữa hai thao tác. Ta gọi chúng **concurrent** theo nghĩa quan hệ nhân quả, ngay cả khi đồng hồ vật lý hiển thị giờ khác nhau.

### 18.4. Đồng hồ logic Lamport ở mức nhập môn

Một cách gắn nhãn sự kiện là dùng bộ đếm logic:

- Mỗi event local: tăng bộ đếm.
- Khi gửi message: gửi kèm giá trị bộ đếm.
- Khi nhận message có timestamp `t`: cập nhật đồng hồ local thành `max(local,t)+1`.

Ví dụ:

~~~text
A: local event -> L=1
A: send M     -> L=2, M mang 2
B: trước recv -> L=4
B: receive M  -> L=max(4,2)+1=5
~~~

Nếu `a \rightarrow b` thì timestamp Lamport của `a` nhỏ hơn của `b`. **Chiều ngược lại không đúng tổng quát**: timestamp nhỏ hơn không chứng minh có quan hệ nhân quả. Muốn phân biệt concurrency/causality phong phú hơn, có những cơ chế như vector clocks.

### 18.5. Term và version không tự là thời gian vật lý

Một leader term hoặc record version giúp so **thứ tự do giao thức quản lý**, không phải “thời điểm thực tại trên mọi máy”. Phiên bản dữ liệu nên được dùng theo hợp đồng kiểm tra cạnh tranh (ví dụ compare-and-swap), không chỉ đặt một timestamp rồi tin mọi vấn đề thứ tự đã giải quyết.

## 19. Replication: nhiều bản sao của cùng dữ liệu

**Replication** là giữ nhiều bản sao dữ liệu hoặc trạng thái trên các nút để hỗ trợ khả dụng, độ bền, mở rộng đọc hoặc phục hồi.

~~~text
                Write
                  |
                  v
             Leader / Primary
                /         \
         replicate        replicate
             v               v
        Replica A         Replica B
~~~

Các câu hỏi quan trọng:

- Bản sao nào được phép nhận ghi?
- Khi nào một thao tác ghi được xem là thành công?
- Bản sao nào có dữ liệu mới nhất theo giao thức?
- Một replica ngừng nhận message thì khôi phục thế nào?
- Khi network partition, những bản sao nào tiếp tục được phục vụ request?

### 19.1. Primary–replica

Một mô hình thường gặp dùng một **primary/leader** xử lý ghi và đẩy cập nhật tới các replica. Replica có thể phục vụ đọc tùy chính sách.

Lợi ích: dễ xác định luồng ghi hơn một thiết kế ai cũng viết. Rủi ro: primary có thể hỏng, replica có thể **lag**, và failover cần coordination để tránh hai primary cùng ghi.

### 19.2. Synchronous và asynchronous replication

**Synchronous replication** theo một hợp đồng có thể yêu cầu một hoặc nhiều replica xác nhận một mốc trước khi báo write thành công. Nó có thể tăng độ trễ và giảm khả năng tiến triển nếu replica cần thiết không tới được.

**Asynchronous replication** cho phép primary xác nhận ghi trước khi replica nhận/applied tất cả cập nhật. Nó có thể giảm latency đường ghi, nhưng nếu primary hỏng trước khi cập nhật được nhân bản bền, một số thay đổi đã ACK có thể **chưa xuất hiện trên replica được promote**, tùy hợp đồng hệ thống.

Không được coi các nhãn synchronous/asynchronous là những bảo đảm durability giống nhau ở mọi DBMS. Cần biết ACK tới mốc **received, appended, persisted hay applied**.

### 19.3. Replication khác backup

- Replication giúp giữ bản sao **hoạt động** và có thể rút ngắn thời gian failover.
- Backup tạo các **điểm khôi phục** theo lịch/retention và thiết kế riêng.

Nếu một thao tác xóa hợp lệ nhưng sai được replicate tới mọi node, tất cả replica có thể cùng mất dữ liệu. Vì vậy replication **không thay thế backup**.

### 19.4. Replica không nhất thiết sẵn sàng ghi

Một hệ thống có năm bản sao không có nghĩa năm endpoint đều được phép ghi và trả kết quả nhất quán. Nhiều giao thức cần một leader/quorum để **giữ một thứ tự ghi hợp lệ**.

## 20. Consistency: các nút có nhìn cùng một thế giới không?

**Consistency** trong hệ thống phân tán nói tới **những bảo đảm về giá trị và thứ tự quan sát** giữa các client/replica. Từ này được dùng trong nhiều ngữ cảnh; phải nêu rõ mô hình đang xét.

### 20.1. Linearizability — trực giác

Một hệ thống **linearizable** cung cấp hình ảnh như thể các thao tác hoàn tất tại một thời điểm đơn lẻ giữa lúc gọi và lúc trả, tôn trọng thứ tự thời gian thực của các thao tác không chồng lấp.

Ví dụ, nếu client A đã nhận xác nhận “ghi score=9 thành công”, rồi **sau đó** client B bắt đầu một lượt đọc trên đối tượng ấy, dưới mô hình linearizable và không có ghi cạnh tranh khác, B phải thấy 9, không phải bản cũ 8.

Một replica đọc chưa cập nhật có thể không thỏa yêu cầu này nếu nó trả 8 trong tình huống đó.

### 20.2. Eventual consistency — trực giác

Trong một hệ thống eventually consistent theo những điều kiện thích hợp, nếu **không còn cập nhật mới** và các thành phần tiếp tục được nối/đồng bộ theo giả định, các replica cuối cùng hội tụ về một trạng thái nhất quán theo cơ chế giải quyết xung đột.

Không có nghĩa:

- Mọi lần đọc luôn thấy giá trị mới nhất.
- Dữ liệu tự hội tụ nếu các message cứ mất mãi.
- Có một thời hạn hội tụ cố định đã được bảo đảm.
- Hệ thống tự biết cách giải quyết mọi xung đột nghiệp vụ.

### 20.3. Session guarantees

Những bảo đảm giữa mạnh và yếu hơn có thể hữu ích:

- **Read-your-writes:** sau khi client ghi thành công, lượt đọc tiếp của chính client theo session nhìn thấy ghi ấy.
- **Monotonic reads:** client không quan sát trạng thái cũ hơn những gì đã thấy trước theo mô hình.
- **Monotonic writes:** các ghi của cùng client được áp dụng theo thứ tự cần thiết.
- **Causal consistency:** những thao tác có quan hệ nhân quả được quan sát theo thứ tự phù hợp.

Chúng không tự đồng nghĩa linearizability và cần định nghĩa cụ thể cho từng hệ thống.

### 20.4. Nhất quán DB khác tính đúng nghiệp vụ

Trong ACID, “C” thường chỉ DB giữ những **ràng buộc và bất biến** đã khai báo cùng logic transaction đúng. Trong hệ phân tán, “consistency” có thể chỉ thứ tự quan sát giữa các nút.

Một DB có FK/UNIQUE đúng vẫn có thể có **đọc replica trễ**, và một replica tuyến tính theo thao tác vẫn có thể chứa một trạng thái nghiệp vụ sai nếu ứng dụng viết sai.

## 21. CAP: điều gì xảy ra khi có network partition?

Định lý CAP thường được diễn giải trong một mô hình dữ liệu phân tán về sự đánh đổi giữa:

- **Consistency (C):** thường hiểu theo nghĩa **linearizability** trong phát biểu quen thuộc của CAP.
- **Availability (A):** mỗi request tới node **không hỏng** trong phạm vi mô hình cuối cùng nhận được response thích hợp, không chỉ mã lỗi tùy ý được coi như thành công.
- **Partition tolerance (P):** hệ thống vẫn phải đối diện với khả năng message giữa các nhóm node bị mất hoặc chậm không bị chặn bởi một cận đã biết trong mô hình.

### 21.1. Trong partition phải có một lựa chọn khó

Giả sử có hai replica A và B, kết nối A–B bị cắt:

~~~text
Client X -> Replica A: write v=2
                        X partition
Client Y -> Replica B: read v?
~~~

Nếu B **vẫn trả v=1** ngay trong khi ghi ở A đã được báo thành công và yêu cầu của Y xảy ra sau đó, hệ thống có thể vi phạm linearizability.

Để giữ consistency mạnh, B có thể phải **không phục vụ được một số thao tác** cho đến khi có đủ coordination. Nếu B vẫn phục vụ mọi request bất chấp thông tin thiếu, nó có thể trả dữ liệu cũ.

### 21.2. CAP không phải “chọn hai trong ba checkbox”

Không đúng khi nói hệ thống có thể chọn “CA” và **loại bỏ partition của thế giới thực** bằng cách cấu hình. Partition là loại lỗi có thể xảy ra; điều quan trọng là **hệ thống ứng xử thế nào khi nó xảy ra**.

Cũng không đúng khi coi CAP là bằng chứng mọi hệ thống luôn phải chọn giữa latency và consistency trong mọi thời điểm; đó là một phạm vi khác, có những mô hình khác như PACELC để thảo luận các tradeoff không có partition.

### 21.3. Lựa chọn thường khác nhau theo thao tác

Một dịch vụ có thể:

- Yêu cầu consistency mạnh cho **ghi điểm/thu tiền**.
- Cho phép đọc dữ liệu mô tả khóa học từ cache cũ trong một khoảng.
- Cho phép tạm ghi events vào queue bền vững để xử lý sau.
- Từ chối hoặc treo với deadline một số thao tác khi không đủ quorum.

Vì vậy không nên dán nhãn “hệ thống này chỉ AP” hoặc “chỉ CP” mà bỏ qua **quy tắc ở từng đối tượng, thao tác và cấu hình**.

### 21.4. Không đồng nhất mã lỗi với availability trong định nghĩa CAP

Một node luôn trả HTTP 503 có thể “có response” ở mức transport nhưng không đáp ứng lời hứa **cung cấp chức năng** của request trong định nghĩa availability tương ứng. Phải xác định lớp nào đang được nói đến.

## 22. Quorum: nhiều nút cùng xác nhận một quyết định

Một **quorum** là một tập đủ lớn các thành viên tham gia một thao tác/đồng thuận theo luật của protocol.

Giả sử `N=3` node và muốn đa số:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1=2.
\]

Hai tập đa số trong cùng một membership ba node **luôn giao nhau ít nhất một node**.

~~~text
Nodes: A, B, C
Quorum 1: {A, B}
Quorum 2: {B, C}

Giao nhau: {B}
~~~

### 22.1. Vì sao giao nhau hữu ích?

Nếu các quyết định phải lấy đủ quorum, việc hai quorum giao nhau có thể hỗ trợ các invariant như không có hai leader hợp lệ mâu thuẫn trong cùng quy tắc protocol, khi kết hợp với log term/vote/storage rules phù hợp.

**Quorum intersection một mình không chứng minh hệ thống linearizable hoặc chống split brain.** Còn cần định nghĩa dữ liệu được ghi, phiên bản, thứ tự, cách xử lý thành viên crash và recovery.

### 22.2. Read quorum, write quorum

Một số mô hình replication có `N` bản sao, đọc từ `R` và ghi tới `W` bản sao, với điều kiện thường được nêu:

\[
R+W>N
\]

để hai tập đọc/ghi giao nhau trong cùng membership. Nhưng việc giao nhau **không tự bảo đảm đọc phiên bản mới nhất** nếu không có protocol/định nghĩa commit/version/read repair phù hợp.

### 22.3. Đa số chỉ được định nghĩa trên đúng tập thành viên

Nếu cluster membership đổi trong lúc failover, không thể tự tính quorum độc lập trên hai cấu hình rồi coi chúng an toàn. Những giao thức thực cần quy tắc **joint consensus/reconfiguration** hoặc kỹ thuật thích hợp để bảo toàn giao nhau qua chuyển đổi membership.

### 22.4. Hai trong ba node còn sống không đồng nghĩa dịch vụ hoàn toàn khỏe

Nếu hai node còn liên lạc, một số thao tác cần quorum có thể tiếp tục; nhưng DB, storage, DNS hoặc application logic vẫn có thể lỗi. Quorum là **điều kiện của một giao thức cụ thể**, không phải SLA chung cho mọi API.

## 23. Consensus: cùng quyết định dù có lỗi

**Distributed consensus** là bài toán cho nhiều node đi tới **một quyết định thống nhất** dưới các giả định về giao tiếp và lỗi.

Ví dụ ứng dụng:

- Bầu leader ghi.
- Chọn thứ tự các bản ghi trong replicated log.
- Đồng bộ cấu hình cluster.
- Quyết định một giá trị trạng thái được cam kết theo protocol.

### 23.1. Safety và liveness

Hai nhóm tính chất quan trọng:

- **Safety:** điều xấu không xảy ra; ví dụ không có hai node cam kết hai giá trị mâu thuẫn cho cùng vị trí log theo protocol.
- **Liveness:** cuối cùng có tiến độ khi những điều kiện cần của mô hình được đáp ứng.

Một giao thức có thể giữ safety khi mạng partition nhưng **không đạt liveness ngay** nếu thiếu quorum. Đây có thể là lựa chọn có chủ đích để không cho hai phía cùng xác nhận các ghi mâu thuẫn.

### 23.2. Raft/Paxos ở mức khái niệm

Nhiều hệ thống thực dùng một dạng protocol consensus như Raft hoặc Paxos để phối hợp thứ tự log/leader. Các chi tiết như **term, vote, commit index, log matching, membership reconfiguration, persistence và recovery** là một phần thiết yếu của tính đúng; không thể triển khai consensus bằng vài dòng `if heartbeat timeout: leader = self`.

### 23.3. FLP nói gì, và không nói gì?

Kết quả FLP nêu, ở mức tóm tắt đúng phạm vi: **không có giao thức consensus xác định nào bảo đảm vừa thỏa yêu cầu agreement/termination trong mô hình message-passing hoàn toàn bất đồng bộ nếu có khả năng một process crash**, theo các giả định chuẩn của định lý.

Điều này **không** có nghĩa:

- Consensus thực tế là không thể dùng.
- Không hệ thống nào bầu được leader.
- Mọi giao thức consensus đều mất safety.
- Có thể bỏ qua định lý vì “mạng thường nhanh”.

Các giao thức thực dùng thêm giả định về tính đồng bộ một phần, failure detector, randomization hoặc điều kiện tiến độ khác. Cần tách **safety luôn phải giữ** khỏi **liveness chỉ có bảo đảm khi điều kiện cần được phục hồi**.

## 24. Lỗi từng phần trong giao dịch nhiều dịch vụ

Giả sử hoàn thành một bài gồm:

1. Ghi tiến độ vào database.
2. Trừ quota một dịch vụ đánh giá.
3. Phát chứng chỉ.
4. Gửi email.

Nếu mỗi bước là một service/DB khác nhau, câu lệnh local `BEGIN/COMMIT` trên DB A **không tự bao phủ** thao tác trên DB B và hệ thống email.

### 24.1. 2PC ở mức khái niệm

**Two-phase commit (2PC)** là một giao thức coordination giao dịch phân tán thường gồm:

1. **Prepare:** coordinator yêu cầu các participant chuẩn bị commit và ghi trạng thái theo hợp đồng.
2. **Decision:** coordinator quyết định commit/abort và thông báo tới các participant.

2PC có thể giúp đạt atomic commit trong mô hình triển khai thích hợp, nhưng có chi phí và **có thể chặn** khi coordinator thất bại trong những điều kiện nhất định; bản thân 2PC không tự giải quyết mọi vấn đề availability hay crash recovery nếu thiếu log/timeout/recovery protocol.

### 24.2. Saga — chuỗi thao tác cùng hành động bù

Một **Saga** tách workflow thành các transaction local và định nghĩa **compensation** cho một số bước khi công việc thất bại.

~~~text
T1: reserve seat        -> success
T2: charge payment      -> success
T3: issue certificate   -> fail

Compensation theo nghiệp vụ:
C2: refund payment       (có thể thất bại/tới muộn)
C1: release seat         (cũng cần retry/idempotency)
~~~

**Compensation không phải rollback nguyên tử**. Thế giới ngoài có thể đã quan sát T1/T2; refund là **một giao dịch mới**. Nếu compensation lỗi, hệ thống phải giữ trạng thái để thử lại/đối soát.

### 24.3. Trạng thái workflow phải bền

Một saga có thể cần các trạng thái:

~~~text
PENDING -> RESERVED -> CHARGED -> COMPLETED
                |         |
                v         v
         COMPENSATING -> COMPENSATED/NEEDS_REVIEW
~~~

Không đủ chỉ giữ workflow state trong RAM của một instance rồi tin process restart sẽ biết phải làm bước nào tiếp.

### 24.4. Ưu tiên thiết kế đơn giản trước

Không phải workflow nhiều bước nào cũng cần 2PC hoặc Saga. Nếu nghiệp vụ cho phép **ghi trạng thái cốt lõi trong một DB transaction** rồi phát notification bất đồng bộ có thể thử lại, thiết kế đó thường dễ suy luận hơn coordination xuyên nhiều dịch vụ.

## 25. Transactional outbox: giải quyết khe hở giữa DB và event

Một bài toán hay gặp:

~~~text
(1) Commit DB: lesson completed
(2) Publish event: LessonCompleted
~~~

Nếu process crash **sau (1) trước (2)**, tiến độ được lưu nhưng event không được phát. Đảo thứ tự cũng có nguy cơ: event phát trước rồi DB commit thất bại.

### 25.1. Ý tưởng outbox

Ghi **trạng thái nghiệp vụ** và **outbox event** trong **cùng transaction local**:

~~~text
BEGIN
  UPDATE lesson_progress ...
  INSERT INTO outbox_events (...)
COMMIT
~~~

Sau đó một publisher/worker đọc outbox và chuyển event sang broker.

### 25.2. Ví dụ SQL khái niệm PostgreSQL

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
~~~

Ví dụ đơn giản một transaction (giả định `lesson_progress` đã tồn tại và hàng được chọn hợp lệ):

~~~sql
BEGIN;

UPDATE lesson_progress
SET completed = TRUE
WHERE student_id = 101 AND lesson_id = 12;

INSERT INTO outbox_events
    (event_id, event_type, aggregate_id, payload)
VALUES
    (
      '00000000-0000-4000-8000-000000000002',
      'LessonCompleted',
      101,
      '{"student_id":101,"lesson_id":12}'::jsonb
    );

COMMIT;
~~~

**Giới hạn ví dụ:** mã này chưa kiểm tra kết quả `UPDATE` có thực sự đổi trạng thái hay không; nếu retry, có thể chèn nhiều event khác ID hoặc event dù không có hàng tiến độ. Trong sản phẩm, outbox phải được kết hợp với **idempotency, transaction conditions, aggregate version và event ID** theo nghiệp vụ.

### 25.3. Outbox không tạo exactly-once delivery của broker

Publisher có thể:

1. Publish event thành công.
2. Crash trước khi cập nhật `published_at`.
3. Restart và publish lại cùng event.

Vì vậy consumer thường cần **idempotent processing/dedup** theo `event_id`, và hệ thống phải định nghĩa ACK, retry, retention, ordering.

### 25.4. Sự bảo đảm cốt lõi của outbox

Outbox giúp tránh tình huống **DB commit thành công nhưng không có bản ghi ý định phát event**, miễn cả thay đổi nghiệp vụ và outbox record được ghi đúng trong cùng transaction có độ bền phù hợp.

Nó **không** đảm bảo email sẽ tới ngay, một consumer chỉ thấy event một lần hoặc message broker không bao giờ ngừng hoạt động.

## 26. Service discovery và load balancing: tìm nút nào để gọi?

Một dịch vụ có thể chạy nhiều instance. Client cần tìm một **endpoint hợp lệ** để gửi request mà không cố định IP của từng máy.

~~~text
               Client
                  |
             Service name
                  |
            Discovery / DNS
                  |
             Load balancer
           /      |       \
       API-1    API-2    API-3
       ready    ready    not-ready
~~~

### 26.1. Service discovery

Các cơ chế thường gặp:

- DNS hoặc DNS-based discovery.
- Service registry với health/membership.
- Control plane của nền tảng container/orchestrator.
- Cấu hình endpoint theo môi trường.

Discovery cần tính đến **TTL/cache**, địa chỉ cũ, instance được thay thế, mạng partition và thời gian propagate thay đổi. Việc có một hostname ổn định không bảo đảm mọi instance đứng sau nó đang khỏe.

### 26.2. Load balancing

Bộ cân bằng tải có thể chọn instance theo:

- Round-robin.
- Số kết nối đang hoạt động.
- Trọng số/khả năng phục vụ.
- Kết quả health check.
- Affinity/stickiness khi nghiệp vụ cần.

Chính sách chọn instance không tự giải quyết **consistency**. Nếu các instance ghi vào DB khác nhau thiếu coordination, load balancer có thể phân request tới những nơi giữ trạng thái không đồng bộ.

### 26.3. Health check có thể tạo báo sai

Nếu health endpoint chỉ kiểm tra process đang chạy, load balancer có thể tiếp tục gửi request ghi tới node đã mất DB. Ngược lại, nếu health check chờ tất cả hệ phụ thuộc và một dịch vụ phụ không thiết yếu bị lỗi, hệ thống có thể loại **toàn bộ instance khỏe cho chức năng chính**.

Nên xác định health/readiness theo **loại lưu lượng và mức phụ thuộc thiết yếu**.

### 26.4. Connection dài và node cũ

Client giữ một TCP connection lâu dài có thể tiếp tục gọi node đã bị loại khỏi registry nếu connection chưa đóng. Cần drain connections khi deploy, timeout, kiểm tra trạng thái và retry theo hợp đồng. DNS update không lập tức chuyển mọi connection đang mở.

## 27. Cô lập lỗi: bulkhead, circuit breaker và fallback

Một lỗi nhỏ có thể lan thành lỗi lớn khi tất cả request cùng **chờ dịch vụ hỏng** và giữ hết tài nguyên.

### 27.1. Cascading failure

~~~text
Service A có 100 worker threads
     |
     v
Service B bắt đầu chậm 30 giây
     |
     v
100 worker A chờ B
     |
     v
A không phục vụ được cả các request không cần B
     |
     v
Clients retry -> hàng đợi A tăng thêm
~~~

Đây là **cascading failure**: sự chậm trễ ở B làm A cạn tài nguyên và lan tới các dịch vụ gọi A.

### 27.2. Bulkhead isolation

Phân riêng worker, connection pool, semaphore hoặc queue cho những loại việc khác nhau:

~~~text
Request vào
   |
   +-- Tiến độ học tập: pool/quota riêng
   |
   +-- Thông báo email: pool/quota riêng
   |
   +-- Báo cáo analytics: pool/quota riêng
~~~

Nếu email provider chậm, không để nó chiếm hết capacity dành cho ghi tiến độ. Nhưng **bulkhead không tự tách** CPU, DB hoặc phụ thuộc chung; phải xét fault domain của mọi tầng.

### 27.3. Circuit breaker

**Circuit breaker** theo dõi lỗi/timeout của một dependency và tạm ngừng gửi một số request khi có tín hiệu dependency đang hỏng hoặc quá tải.

Một state machine trực giác:

~~~text
CLOSED
  | lỗi vượt ngưỡng
  v
OPEN ----- một khoảng chờ -----> HALF_OPEN
  ^                              |
  | thử vẫn lỗi                   | thử thành công ổn định
  +------------------------------+------> CLOSED
~~~

Tên các trạng thái:

- **Closed:** cho phép request bình thường.
- **Open:** chặn/từ chối sớm hoặc fallback thay vì tiếp tục đè lên dependency.
- **Half-open:** cho phép một số request thử có giới hạn để đánh giá phục hồi.

Circuit breaker **không sửa** lỗi của dịch vụ B; nó bảo vệ A và B khỏi một số đợt dồn tải, với nguy cơ từ chối request có thể thành công nếu đánh giá sai trạng thái.

### 27.4. Fallback phải giữ ngữ nghĩa

Nếu dịch vụ đề xuất khóa học bị lỗi, có thể trả một danh sách gợi ý đã cache. Nếu DB ghi điểm bị lỗi, không nên “fallback trả thành công giả” vì điều đó làm sai tiến độ người học.

Mỗi chức năng cần định nghĩa **có thể suy giảm chất lượng (graceful degradation)** hay **phải từ chối để giữ tính đúng**.

### 27.5. Timeout, retry và circuit breaker phải phối hợp

Một retry policy không nhìn circuit breaker có thể tiếp tục bơm request tới dịch vụ đang hỏng. Một timeout quá dài giữ mọi permit. Cần giới hạn **tổng retry**, **outstanding concurrency** và **deadline**, đồng thời quan sát lỗi thực thay vì chỉ số lần gọi.

## 28. Backpressure: khi một nút xử lý chậm hơn nút gửi

Một dịch vụ producer tạo 1000 sự kiện/giây, consumer chỉ xử lý được 600/giây trong thời gian dài. Nếu mọi sự kiện được giữ và không có giới hạn khác:

\[
\Delta Q \approx (1000-600)\times t.
\]

Sau 10 giây:

\[
\Delta Q\approx4000\text{ sự kiện}.
\]

Nếu mỗi sự kiện giữ 20 KiB trong RAM, riêng lượng tồn đọng tăng khoảng:

\[
4000\times20\text{ KiB}\approx78.1\text{ MiB}.
\]

Đây là mô hình đơn giản bỏ qua metadata, bản sao, nén và các hàng đợi ở tầng khác.

### 28.1. Queue không phải tài nguyên vô hạn

Một queue có giới hạn theo:

- Số message.
- Tổng số byte.
- Số request chờ.
- Dung lượng disk retention.
- Số consumer/partition và thời gian lưu.

Queue bền vững có thể giảm nguy cơ mất việc khi process crash, nhưng vẫn có **giới hạn dung lượng, chi phí I/O và độ trễ**.

### 28.2. Các phản ứng khi quá tải

| Phản ứng | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Chờ producer** | Có thể giữ connection và deadline | Tăng latency người gửi |
| **Từ chối có trạng thái** | Chưa cam kết nhận công việc | Caller phải retry hợp lệ |
| **Ghi vào durable queue** | Cần hoàn tất sau, không ngay | Queue/storage phải được giám sát |
| **Bỏ sự kiện** | Telemetry mất mát được phép | Mất thông tin |
| **Gộp sự kiện** | Chỉ quan tâm trạng thái mới nhất | Không hợp lệ cho mọi lịch sử |
| **Giảm tốc theo quota** | Có nhiều producer/tenant | Cần phân phối công bằng |

### 28.3. Admission phải phản ánh cam kết

Nếu API trả “đã nhận xử lý” rồi chỉ giữ job trong memory queue dễ mất khi crash, hệ thống có thể **không thực hiện được cam kết**. Muốn bảo đảm phục hồi, phải có một mốc lưu bền thích hợp **trước khi ACK** hoặc ghi rõ đây là công việc best-effort.

### 28.4. Retry có thể làm backpressure thất bại

Nếu producer bị từ chối rồi retry tức thì, queue lại nhận thêm tải. Hệ thống cần **retry-after/backoff, jitter, rate limit** và cảnh báo quá tải; không chỉ tăng kích thước queue.

## 29. Stateful và stateless service

**Stateless service** là một instance không cần giữ **state lâu dài duy nhất của một người dùng** trong chính memory của instance giữa các request, theo hợp đồng kiến trúc. Nó vẫn có biến local, cache, connection và trạng thái trong một request.

**Stateful service** có dữ liệu/trạng thái được duy trì qua thời gian hoặc có ràng buộc affinity/ownership phức tạp hơn.

### 29.1. Stateless API dễ thay instance hơn trong một số trường hợp

~~~text
Client -> Load balancer -> API 1 -> Shared DB
                         -> API 2 -> Shared DB
~~~

Nếu session/tiến độ được lưu bền trong một DB chung, bất kỳ API instance được cấp quyền và đủ điều kiện nào cũng có thể xử lý một request mới dựa vào dữ liệu đã lưu, giảm nhu cầu sticky session.

Nhưng nếu DB chung hỏng, **cả API 1 và API 2** có thể mất chức năng phụ thuộc DB: stateless API không tự biến backend thành high availability.

### 29.2. Stateful worker cần phục hồi ownership

Một worker giữ lease để xử lý job hoặc một replica giữ leader term cần:

- Xác định người sở hữu hiện tại.
- Lưu checkpoint/progress khi cần.
- Không áp dụng side effect hai lần sau reassignment.
- Hạn chế worker cũ tiếp tục ghi sau khi mất lease.
- Phục hồi sau crash theo log/snapshot và protocol.

Đây là vấn đề sâu hơn một boolean `busy` trong RAM.

### 29.3. Cache local là một loại trạng thái

Một stateless API vẫn có thể cache dữ liệu trong memory; cache này có thể bị xóa khi restart. Nếu cache chứa thông tin dễ stale, cần TTL/invalidation/versioning phù hợp. Không được coi dữ liệu cache là **nguồn sự thật duy nhất** nếu mất nó sẽ vi phạm yêu cầu bền vững.

### 29.4. Khi nào cần phân vùng dữ liệu?

Khi dữ liệu lớn, có thể chia theo **shard/partition key** như `student_id` để phân tải giữa nhiều node. Nhưng sharding đưa đến thêm vấn đề:

- Định tuyến request tới shard đúng.
- Transaction xuyên shard.
- Rebalancing khi thêm node.
- Hot key/hot shard.
- Replication và backup cho từng shard.
- Query tổng hợp trên nhiều shard.

Sharding không phải một thao tác tăng tốc miễn phí; chỉ áp dụng khi workload và giới hạn tài nguyên cho thấy có lợi.

## 30. Durability, checkpoint, log và khôi phục khi crash

Dữ liệu bền vững giúp node khôi phục trạng thái sau khi process chết, nhưng cần phân biệt **bản ghi log**, **checkpoint**, **snapshot** và **backup**.

### 30.1. Trạng thái chỉ ở RAM

Một worker có biến:

~~~python
pending = {"job-101": "running"}
~~~

Nếu process bị kill, biến local không tự tồn tại ở worker mới. Nếu nghiệp vụ cần biết job đã được nhận, trạng thái phải được ghi vào nơi bền vững hoặc có thể **tái dựng** từ nguồn khác theo hợp đồng.

### 30.2. Write-ahead log và phục hồi

Một DB hoặc hệ replication có thể dùng WAL/replicated log để:

- Ghi lại ý định/thay đổi theo một thứ tự.
- Phục hồi sau crash.
- Đồng bộ với bản sao khác theo protocol.
- Tái dựng trạng thái từ log và checkpoint.

**Ghi vào log** có nhiều mốc (buffered, persisted, replicated, committed); không được tự suy mọi append trả về là durable trên mọi máy.

### 30.3. Checkpoint và snapshot

Một checkpoint lưu trạng thái tại một mốc nhằm giảm lượng log phải replay. Snapshot phân tán có thể cần xử lý **message in transit**, timestamp/version và phối hợp để tránh lấy những phần của trạng thái không đồng nhất.

### 30.4. Backup còn cần dù có replication

Replication có thể nhân bản một lệnh xóa sai tới mọi replica. Backup và restore kiểm thử giúp phục hồi những trạng thái trước đó theo RPO/RTO được chọn.

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận về thời điểm phục hồi.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục chức năng.

Chúng là **mục tiêu vận hành**, không tự là bảo đảm chỉ vì có nhiều replica.

### 30.5. Fencing khi worker cũ quay lại

Một worker mất lease do network partition có thể vẫn đang chạy. Khi worker mới được cấp job, worker cũ có thể ghi kết quả muộn gây trùng.

Một **fencing token** tăng dần phải được nguồn ghi kiểm tra để chặn những thao tác mang token cũ. Nếu DB/storage không áp dụng quy tắc kiểm tra token, chỉ in token vào log không bảo vệ gì.

## 31. Bảo mật giữa các nút: nội bộ không tự đáng tin

Nhiều hệ thống có gateway public và các service internal. Không được giả định “message đến từ mạng nội bộ thì chắc chắn đáng tin”.

### 31.1. Authentication và authorization ở mỗi ranh giới

Một request cập nhật tiến độ học viên phải xác minh:

- Người gửi là ai?
- Người gửi có quyền cập nhật `student_id` này không?
- Service gọi downstream có quyền thực hiện thao tác đó không?
- Có cần audit log cho thay đổi điểm hay chứng chỉ không?

TLS/mTLS có thể giúp bảo vệ kênh và xác minh danh tính endpoint theo cấu hình, nhưng **không tự thay thế** kiểm tra quyền nghiệp vụ.

### 31.2. Retry và replay attacks

Một request cũ có thể bị gửi lại bởi lỗi mạng, queue redelivery hoặc đối tượng tấn công. Idempotency key, nonce, timestamp window, chữ ký theo hợp đồng và kiểm soát authorization có thể cùng quan trọng tùy giao thức.

Không thể chỉ dựa vào “message ID không trùng” nếu client tự ý gửi một message ID mới để lặp một thao tác không được phép.

### 31.3. Version và schema validation

Một node chạy bản mới có thể gửi message mà node cũ không hiểu. Cần:

- Versioning/backward compatibility.
- Validation loại và kích thước input.
- Quy tắc xử lý trường chưa biết.
- Hạn chế payload để tránh DoS.
- Rollout đồng bộ hoặc tương thích tiến–lùi khi cần.

### 31.4. Bí mật và quan sát

Logs/traces phân tán thường mang request ID, token, payload và lỗi từ nhiều service. Không nên log password, secret, access token hoặc dữ liệu nhạy cảm; dùng mã định danh có giới hạn, masking/redaction và phân quyền truy cập.

## 32. Triển khai nhiều vùng: latency và fault domain

Đặt replica ở nhiều availability zone/region có thể giảm rủi ro lỗi chung tại một khu vực, nhưng cũng tăng chi phí mạng và coordination.

### 32.1. Cùng region, nhiều zone

Có thể dùng nhiều zone để chịu hỏng host/zone theo mục tiêu, với latency giữa zone tùy hạ tầng. Tuy nhiên cluster có một điều phối leader/quorum vẫn cần chọn **vị trí lưu trữ/log và quy tắc majority** cẩn thận.

### 32.2. Nhiều region

Multi-region có thể giúp người dùng đọc gần hơn và cải thiện disaster recovery trong một số cấu hình. Nhưng ghi đồng bộ xuyên region có thể có latency lớn; ghi độc lập tại nhiều region có thể cần conflict resolution hoặc bảo đảm consistency cụ thể.

### 32.3. Ranh giới địa lý cũng là ranh giới dữ liệu

Một số dữ liệu có yêu cầu nơi lưu trữ, retention và quyền truy cập theo pháp luật/hợp đồng. Cơ chế replication không được tự chuyển dữ liệu sang vùng khác nếu trái chính sách.

### 32.4. Thêm region không giải quyết lỗi logic chung

Nếu một bản release sai gửi lệnh xóa tất cả học viên đến mọi region, sự cố có thể lan toàn cụm. Cần staged rollout, guardrails và backup không bị tác động cùng lỗi.

### 32.5. Mức chịu lỗi phải được định nghĩa

“Chạy trên ba zone” chưa tự trả lời:

- Chịu được một zone mất hoàn toàn không?
- Khi mất zone, dữ liệu ghi mới có còn nhất quán không?
- Người dùng ở zone còn sống có thể ghi hay chỉ đọc?
- Khôi phục cần bao lâu?
- Dữ liệu đã ACK trước lỗi có được giữ không?

Phải đánh giá theo **giao thức, số replica, quorum, fault domain và SLA** thực tế.

## 33. Observability: nhìn được gì khi lỗi chỉ xảy ra ở một phần hệ thống?

Một request đi qua năm service có thể xuất hiện trong **năm nơi ghi log khác nhau**. Nếu chỉ xem CPU của một host, rất khó biết request chậm ở mạng, queue, lock, DB hay logic ứng dụng.

Ba nhóm công cụ thường được kết hợp:

- **Metrics:** số đo tổng hợp, như request rate, latency p99, queue depth.
- **Logs:** chuỗi bản ghi sự kiện có ngữ cảnh.
- **Distributed traces:** dòng thời gian của một request đi qua các service/span.

### 33.1. Correlation và trace ID

~~~text
trace_id = tr-001
  |
  +-- Gateway span: 25 ms
  |
  +-- Progress API span: 180 ms
          |
          +-- DB query: 120 ms
          |
          +-- Outbox insert: 15 ms
~~~

Nếu cùng một trace ID được truyền qua các ranh giới đúng cách, người vận hành có thể thấy đường request và vị trí thời gian tiêu tốn.

**Trace không phải bằng chứng tuyệt đối**: sampling có thể bỏ qua một phần, đồng hồ giữa node sai lệch và một service có thể crash trước khi xuất span. Dữ liệu quan sát phải được diễn giải theo mức tin cậy của nguồn.

### 33.2. Metrics nên phân biệt request và business event

| Chỉ số | Điều giúp phát hiện |
| --- | --- |
| Request rate/response codes | Lỗi và tải ở mỗi endpoint |
| p50/p95/p99 latency | Độ trễ thông thường và đuôi |
| Deadline exceeded/timeout count | Request không nhận kết quả đúng hạn |
| Retry attempts per request | Retry storm, lỗi tạm |
| Circuit breaker state | Phụ thuộc nào đang bị cô lập |
| Queue depth và oldest item age | Consumer bị tụt tiến độ |
| Replica lag | Bản sao đang chậm cập nhật |
| Leader changes/terms | Failover churn, nghi ngờ sai |
| Quorum availability | Khả năng tiến hành thao tác cần quorum |
| DB transaction commits/rollbacks | Ghi đã đạt mốc nào |
| Idempotency duplicate hits | Request được giao/thử lại |
| Outbox pending/published age | Sự kiện chưa chuyển tới broker |
| Error budget burn | Tốc độ tiêu thụ ngân sách lỗi theo SLO |
| Host/process resource health | CPU, memory, disk, network lỗi |

### 33.3. Quan sát partial failure theo đường đi

Ví dụ client timeout, API vẫn trả 200 cho health, queue outbox tăng:

- Có thể DB transaction thành công nhưng event publisher bị kẹt.
- Hoặc API không đọc được broker.
- Hoặc broker nhận event nhưng consumer không ACK.
- Hoặc metrics đang trễ.

Cần kiểm tra **mốc cụ thể**: DB committed event? outbox pending? broker accepted? consumer processed? certificate generated? user notified?

### 33.4. Không nên đồng nhất timestamp giữa máy

Nếu A ghi event lúc `10:00:01.200` và B ghi lúc `10:00:01.100`, không thể khẳng định B xảy ra trước A nếu chưa xét đồng bộ thời gian/sai số. Correlation ID, span parent-child, sequence, logical clock và version có thể giúp tái dựng **quan hệ nhân quả** đáng tin hơn.

### 33.5. Có thể phát hiện lỗi không có exception

Một job đã nằm trong queue 30 phút mà không có worker nào lấy có thể chưa tạo exception. Một replica ngừng apply log nhưng process vẫn khỏe. Vì vậy nên đo **progress/lag/age** chứ không chỉ tổng số exception.

## 34. Kiểm thử lỗi từng phần và chaos engineering

Nếu một hệ thống chỉ được kiểm tra khi tất cả thành phần khỏe và mạng nhanh, nhiều lỗi thiết kế sẽ chỉ lộ ra trong sự cố thật.

### 34.1. Fault injection có kiểm soát

Những thử nghiệm có ích:

1. Dừng một service instance khi request đang chạy.
2. Làm chậm network giữa API và DB.
3. Ngắt kết nối tới một replica nhưng không dừng process ấy.
4. Cho DB trả lỗi/timeout tạm thời.
5. Làm broker ngừng nhận publish.
6. Làm consumer crash sau commit nhưng trước ACK.
7. Làm response mất sau khi server commit.
8. Làm load balancer còn định tuyến tới instance không-ready.
9. Tạo burst retry từ nhiều client.
10. Cho queue đầy và kiểm tra chính sách reject/backpressure.
11. Cho replica lag để kiểm tra read-your-writes.
12. Khôi phục từ backup hoặc restart worker với checkpoint.

Mỗi thử nghiệm cần **phạm vi, thời gian, rollback, quan sát và điều kiện dừng** phù hợp. Không tùy tiện tạo partition trên production nếu chưa có kế hoạch và quyền vận hành.

### 34.2. Phân biệt fault injection với kết quả đo

Một test có thể cố ý làm network delay 100 ms, nhưng điều đó không có nghĩa request latency sẽ tăng chính xác 100 ms. Retries, queue và timeout có thể làm độ trễ tăng phi tuyến. Cần thu **số đo thực** và xác minh các invariant, không chỉ xác nhận “lỗi đã được bật”.

### 34.3. Bảng kiểm thử partial failure

| Lỗi tiêm vào | Bảo đảm cần kiểm tra |
| --- | --- |
| API crash trước DB commit | Không báo thành công nếu chưa commit |
| API crash sau commit trước response | Retry không lặp hiệu ứng nghiệp vụ |
| Outbox publisher crash sau publish | Consumer idempotent với event ID |
| Worker crash giữa job | Job được phục hồi/đánh dấu theo hợp đồng |
| Mất kết nối leader–replica | Không có hai leader ghi mâu thuẫn khi protocol cấm |
| Replica lag | Lượt đọc có nhất quán theo hợp đồng đã công bố |
| DB connection pool đầy | Backpressure/timeout thay vì queue vô hạn |
| DNS giữ endpoint cũ | Client xử lý kết nối lỗi/re-discovery phù hợp |
| Một zone mất | Chức năng còn phục vụ theo SLO thiết kế |
| Timestamp node lệch | Quy tắc thứ tự không phụ thuộc mù vào wall clock |

### 34.4. Safety trước, rồi liveness

Trong một bài test partition, có thể chấp nhận rằng chức năng ghi **tạm không khả dụng** để bảo toàn tính nhất quán. Kiểm tra safety: không có hai ghi mâu thuẫn được xác nhận theo protocol. Sau khi network trở lại, kiểm tra liveness: hệ thống **cuối cùng phục hồi tiến độ** theo điều kiện và deadline mong đợi.

### 34.5. Mô phỏng sự cố không thay test production-like

Một unit test thay mọi network call bằng stub không tái tạo latency, packet loss, TLS, scheduler, disk, clock skew hay giao tiếp của runtime. Nên kết hợp:

- Unit/model tests cho state machine.
- Integration tests với DB/broker thật trong môi trường thử.
- Failure injection theo phạm vi cho phép.
- Load tests và kiểm tra recovery.
- Kiểm tra backup/restore và rollback.

## 35. Ca thực hành tổng hợp: người học hoàn thành bài, worker chứng chỉ bị hỏng

Bài toán thuộc module **COMPUTER_SCIENCE_FUNDAMENTALS**: người học bấm **“Hoàn thành bài học”**, API phải lưu tiến độ và sau đó tạo chứng nhận khi đủ điều kiện.

### 35.1. Hợp đồng nghiệp vụ

1. Một cặp học viên–bài học chỉ được ghi nhận hoàn thành một lần theo mô hình.
2. API chỉ trả **hoàn thành đã ghi nhận** sau khi DB transaction đạt mốc commit phù hợp.
3. Nếu mất response và client retry, không tạo tiến độ/điểm trùng.
4. Worker chứng chỉ có thể hỏng độc lập; tiến độ vẫn được lưu.
5. Event phát chứng chỉ có thể được giao hơn một lần; worker phải idempotent.
6. Người học có thể tra cứu trạng thái chứng chỉ: `PENDING`, `ISSUED` hoặc `FAILED/RETRYING` theo hợp đồng.
7. Không đưa thông báo “đã cấp chứng chỉ” nếu chưa xác nhận mốc tương ứng.

### 35.2. Sơ đồ

~~~text
              Học viên
                 |
                 v
            API Gateway
                 |
                 v
            Progress API
                 |
       +---------+----------+
       | DB transaction      |
       |  - lesson progress  |
       |  - outbox event     |
       +---------+----------+
                 |
             DB COMMIT
                 |
           HTTP success
                 |
          Outbox publisher
                 |
             Event broker
                 |
          Certificate worker
                 |
          Certificate DB/store
                 |
         Notification service
~~~

**Quan trọng:** mũi tên từ HTTP success tới outbox publisher **không có nghĩa API phải đợi event được publish xong**. Publisher có thể chạy sau commit theo quy trình bất đồng bộ.

### 35.3. Những nút nào có thể hỏng độc lập?

| Thành phần | Ví dụ lỗi | Tác động kỳ vọng |
| --- | --- | --- |
| Gateway | Instance restart | Request có thể phải gửi lại |
| Progress API | Crash sau DB commit | Client timeout nhưng tiến độ có thể đã được lưu |
| DB | Không có quorum/không cho ghi | Không được báo ghi thành công giả |
| Outbox publisher | Crash trước/sau publish | Event có thể trễ hoặc trùng |
| Broker | Không nhận publish | Outbox tồn đọng, theo dõi age |
| Certificate worker | Crash giữa xử lý | Retry có giới hạn/idempotent |
| Certificate store | Ghi thất bại | Chưa được báo chứng chỉ đã cấp |
| Notification service | Email provider lỗi | Không làm mất chứng chỉ đã được cấp |

### 35.4. Luồng bình thường

1. Client gửi `request_id` và dữ liệu bài học.
2. API xác thực người dùng và quyền ghi.
3. DB transaction ghi trạng thái tiến độ có UNIQUE/idempotency và outbox event liên quan.
4. DB commit; API trả kết quả “đã hoàn thành”.
5. Publisher đọc outbox, phát event theo ID ổn định.
6. Certificate worker nhận event, kiểm tra đủ điều kiện, ghi chứng chỉ theo khóa nghiệp vụ duy nhất.
7. Notification service gửi thông báo; trạng thái phát thông báo được theo dõi riêng.

### 35.5. Lỗi tình huống A: API crash sau commit

~~~text
DB đã có completion + outbox event.
API chết trước khi client nhận response.
Client retry request_id cũ.
~~~

Hướng xử lý:

- API dùng transaction/idempotency để nhận ra yêu cầu cũ.
- Trả kết quả nghiệp vụ đã biết.
- Không tăng điểm/đếm hai lần.
- Outbox event vẫn tồn tại để publisher xử lý.

### 35.6. Lỗi tình huống B: publisher crash sau khi gửi event

~~~text
Broker đã nhận event_id = E100.
Publisher chết trước khi đánh dấu đã publish.
Publisher restart -> gửi lại E100.
~~~

Hướng xử lý:

- Consumer dùng `event_id` và khóa nghiệp vụ để deduplicate.
- Lưu kết quả và dấu xử lý trong transaction/nguồn ghi phù hợp.
- Không tạo hai chứng chỉ chỉ vì hai bản sao message.
- Theo dõi số duplicate trong metrics, không coi duplicate tự là lỗi nếu contract at-least-once.

### 35.7. Lỗi tình huống C: worker chứng chỉ chậm

Tiến độ được ghi thành công, nhưng chứng chỉ ở trạng thái `PENDING`. Nếu nghiệp vụ cho phép eventual consistency giữa tiến độ và chứng chỉ, API nên **nói đúng trạng thái** và cho người dùng tra cứu hoặc nhận notification sau.

Không được trả `certificate_issued=true` chỉ vì job đã vào queue.

### 35.8. Lỗi tình huống D: mất mạng giữa hai vùng

Nếu một vùng vẫn đọc được cache cũ nhưng không liên lạc được với DB có consistency mạnh, API có thể:

- Cho xem nội dung học tập đã cache với thông báo dữ liệu có thể cũ, nếu phù hợp.
- Từ chối cập nhật tiến độ nếu không thể bảo đảm ghi đúng.
- Hoặc ghi nhận ý định vào **queue bền vững** với một hợp đồng rõ rằng đây là request đang chờ xử lý, chưa phải commit tiến độ.

Chọn hành vi theo **tính đúng của từng thao tác**, không theo mục tiêu “mọi endpoint luôn trả 200”.

### 35.9. Metrics cho ca này

- `progress_commit_success_total` / `progress_commit_error_total`.
- `progress_unknown_outcome_total`.
- `idempotency_duplicate_total`.
- `outbox_pending_count` và `outbox_oldest_age`.
- `event_publish_retry_total`.
- `certificate_pending_count` và `certificate_issue_latency`.
- `certificate_duplicate_suppressed_total`.
- `notification_failure_total`.
- p95/p99 API latency và DB transaction latency.
- Kết quả đối soát: số completion hợp lệ và số chứng chỉ tương ứng theo quy tắc.

### 35.10. Điều gì là thành công của toàn hệ thống?

Cần phân định **ít nhất hai mốc**:

1. **Hoàn thành bài học đã ghi nhận:** DB đã commit theo hợp đồng.
2. **Chứng chỉ đã cấp:** chứng chỉ đã được ghi vào nguồn sự thật của phần chứng chỉ.

Hai mốc có thể cách nhau vài giây hoặc lâu hơn trong sự cố. Mô hình phân tán nên **biểu diễn khoảng trống này** thành trạng thái/queue có thể quan sát, thay vì giả vờ mọi thành phần đều thành công cùng một thời điểm.

## 36. Cách suy luận một yêu cầu khi hệ thống có thể hỏng từng phần

Một cách phân tích có hệ thống:

### Bước 1. Liệt kê các nút và ranh giới

Vẽ đường đi từ caller đến các service, DB, broker và storage. Nêu rõ thành phần nào là **instance**, thành phần nào là **quorum-replicated** và thành phần nào có **single point of failure**.

### Bước 2. Định nghĩa mốc thành công

Là khi API nhận message, DB commit, broker ACK, worker ghi dữ liệu hay người dùng nhận email? Không gộp tất cả thành một từ “done”.

### Bước 3. Định nghĩa trạng thái không biết

Nếu timeout giữa hai mốc, client có thể biết gì và chưa biết gì? Có cần `UNKNOWN/PENDING`, truy vấn trạng thái theo ID hay cơ chế reconciliation?

### Bước 4. Xác định invariants

Ví dụ:

- Mỗi cặp student–lesson chỉ được ghi một completion.
- Không tạo chứng chỉ trước khi đủ điều kiện.
- Một event được áp dụng tối đa một lần về mặt hiệu ứng nghiệp vụ.
- Chỉ leader/quorum hợp lệ được xác nhận ghi.

Đặt invariant tại DB/protocol thực thi, không chỉ trên giao diện.

### Bước 5. Chọn hành vi khi thiếu một thành phần

- **Fail closed** cho ghi cần consistency mạnh.
- **Serve stale** cho dữ liệu đọc cho phép cũ.
- **Queue for later** cho job có thể xử lý bất đồng bộ theo hợp đồng.
- **Reject with retry guidance** khi không thể cam kết nhận.

### Bước 6. Giới hạn lan truyền lỗi

Đặt deadline tổng, timeout từng chặng, bounded queue, circuit breaker, concurrency limit và backoff. Không để hàng nghìn request cùng giữ worker vô hạn.

### Bước 7. Xác minh khả năng phục hồi

Thử crash ở từng điểm: trước commit, sau commit, trước ACK, sau ACK, giữa xử lý retry và trong network partition. Xác nhận tính đúng sau khi mọi node phục hồi, không chỉ khả năng trả kết quả khi toàn hệ thống khỏe.

## 37. Bài tập thực hành có lời giải

Những bài tập dưới đây thuộc mức **nhập môn hệ thống phân tán**, dựa trên các giả định được nêu ở từng đề. Khi gặp chữ “bảo đảm”, hãy luôn hỏi **theo giao thức, phạm vi lỗi và mốc ACK nào**.

### Bài 1. Nhiều thread có chắc là hệ phân tán?

**Đề:** Một process Python tạo 20 thread cùng dùng một dictionary trong RAM. Có thể kết luận chương trình đã có các đặc tính của hệ thống phân tán nhiều máy không?

**Lời giải:** Không. Đây trước hết là chương trình **đồng thời** trong một process, có thể chia sẻ bộ nhớ. Nó chưa tự đối diện tất cả vấn đề message delay, network partition và independent crash giữa các máy.

### Bài 2. Phân biệt service và node

**Đề:** Một dịch vụ tiến độ có 10 replica chạy trên 10 máy. Có bao nhiêu chức năng dịch vụ và bao nhiêu instance?

**Lời giải:** Có thể là **một chức năng dịch vụ** theo hợp đồng API và **10 instance**. “Node” phải được định nghĩa theo ranh giới giao thức/triển khai; không được mặc định một service tương đương một node.

### Bài 3. Local state và global state

**Đề:** Node A ghi “đã gửi event E1”, node B chưa ghi log “đã nhận E1”. Có thể kết luận E1 mất vĩnh viễn không?

**Lời giải:** Không. E1 có thể vẫn trên đường, chờ broker, bị delay hoặc mất. Muốn suy global state phải tính tới **message in transit** và mốc giao thức ở từng node.

### Bài 4. Hỏng từng phần

**Đề:** API ghi DB lỗi nhưng API đọc cache vẫn phục vụ được một số trang. Đây có thể là partial failure không?

**Lời giải:** **Có.** Một phần chức năng bị hỏng trong khi phần khác còn hoạt động. Không nên gắn một trạng thái “hệ thống hoàn toàn down” nếu không mô tả phạm vi.

### Bài 5. Crash-stop và crash-recovery

**Đề:** Node X chết và khởi động lại sau 30 giây, mất state trong RAM nhưng còn WAL. Mô hình gần với crash-stop hay crash-recovery?

**Lời giải:** **Crash-recovery.** Node có thể tham gia lại và phải khôi phục từ state bền, xử lý lại những job dở dang và quyền sở hữu cũ nếu có.

### Bài 6. Crash và network partition

**Đề:** Node A không liên lạc được với B nhưng C vẫn liên lạc được với cả hai. Có đủ bằng chứng rằng B crash không?

**Lời giải:** Không. Có thể đường A–B hỏng, ACL/firewall/routing khác nhau hoặc A có lỗi. Unreachable luôn phải được diễn giải **từ góc nhìn và đường kết nối cụ thể**.

### Bài 7. Heartbeat nghi ngờ sai

**Đề:** B vẫn chạy nhưng bị pause 5 giây, A nghi ngờ B sau 3 giây không heartbeat. A có nhất thiết kết luận đúng rằng B đã chết không?

**Lời giải:** Không. Đây có thể là **false positive** của failure detector do chậm scheduling/GC/mạng.

### Bài 8. Timeout

**Đề:** Client không nhận HTTP response sau 1 giây. Có thể chắc server chưa ghi điểm không?

**Lời giải:** Không. Server có thể đã commit và response mất; cũng có thể chưa nhận request. Kết quả từ góc nhìn caller là **chưa xác định**, cần idempotency/tra cứu theo ID.

### Bài 9. ACK ở tầng nào?

**Đề:** `socket.send(payload)` trả số byte đã tiếp nhận. Có chắc người nhận đã xử lý nghiệp vụ không?

**Lời giải:** Không. Send thành công theo API thường chỉ cho biết byte được **tầng gửi local** tiếp nhận. Cần application acknowledgment xác nhận mốc đã xử lý/commit nếu nghiệp vụ yêu cầu.

### Bài 10. Retry của bộ đếm

**Đề:** Client gửi “tăng số lượt hoàn thành thêm 1”, server đã ghi nhưng response bị mất. Retry một lần không có dedup sẽ gây gì?

**Lời giải:** Có thể tăng thêm **lần thứ hai**. Cần request ID/transaction hoặc thay đổi mô hình dữ liệu để biến thao tác thành một effect idempotent phù hợp.

### Bài 11. Idempotency key

**Đề:** Hai request cùng `request_id` nhưng một request ghi hoàn thành bài A, request kia ghi bài B. Server có nên âm thầm coi chúng là một lệnh hợp lệ giống nhau không?

**Lời giải:** Không. Cần xác minh **scope và payload của key**; reuse key khác payload phải được phát hiện và xử lý rõ ràng, không được gộp sai nghiệp vụ.

### Bài 12. Dedupe bằng set trong RAM

**Đề:** Hai API instance có hai `seen=set()` riêng. Có thể đảm bảo không xử lý trùng một `request_id` khi load balancer gửi hai lần tới hai instance không?

**Lời giải:** Không. Mỗi instance có state riêng. Cần một nguồn dedup **chia sẻ, bền và đủ nguyên tử** hoặc một giao thức phân tán thích hợp.

### Bài 13. Thứ tự timestamp

**Đề:** Đồng hồ A nhanh hơn B 2 giây. A ghi timestamp `10:00:02`, B ghi `10:00:01`. Có chắc event của B xảy ra trước A không?

**Lời giải:** Không. Timestamp vật lý từ hai đồng hồ lệch không chứng minh thứ tự thời gian thực hoặc quan hệ nhân quả.

### Bài 14. Lamport clock

**Đề:** Node A gửi M với timestamp logic 7; B có logical clock 11 ngay trước khi nhận M. Đồng hồ B sau receive theo quy tắc Lamport là bao nhiêu?

**Lời giải:**

\[
L_B=\max(11,7)+1=12.
\]

Timestamp Lamport giúp bảo toàn hướng quan hệ nhân quả, nhưng **timestamp nhỏ hơn không tự chứng minh hai event có quan hệ nhân quả**.

### Bài 15. Independent nodes và shared fate

**Đề:** Có ba API replica trên ba máy nhưng tất cả phụ thuộc một DB primary. Nếu DB mất khả năng ghi, replica có tự đảm bảo hệ thống vẫn ghi được không?

**Lời giải:** Không. DB là **phụ thuộc chung**; nhân bản API không tạo high availability cho khả năng ghi DB.

### Bài 16. Asynchronous replication

**Đề:** Primary ACK một ghi trước khi replica nhận nó. Primary chết ngay sau ACK, replica chưa có ghi được promote. Có rủi ro gì?

**Lời giải:** Tùy giao thức, có thể **mất bản ghi đã ACK khi failover** hoặc cần cơ chế phục hồi khác. Phải đọc chính xác durability/replication acknowledgment contract.

### Bài 17. Replication và backup

**Đề:** Một thao tác xóa nhầm được replicate đến cả ba bản sao. Có chắc còn dữ liệu cũ trên một replica không?

**Lời giải:** Không. Replication có thể nhân bản cả xóa nhầm. Cần **backup/snapshot/history** và quy trình phục hồi riêng.

### Bài 18. Linearizability

**Đề:** A được ACK ghi `value=9`. Sau khi A nhận ACK, B bắt đầu đọc cùng đối tượng mà không có ghi cạnh tranh, nhưng B nhận 8. Có phù hợp linearizability không?

**Lời giải:** **Không** theo giả định đối tượng và mốc ACK ở đề. Linearizability yêu cầu lượt đọc mới sau một write hoàn tất phải thấy kết quả mới hoặc một trạng thái hợp lệ khác từ ghi sau, mà ở đây không có.

### Bài 19. Eventual consistency

**Đề:** Một replica còn dữ liệu cũ 10 giây sau khi primary ghi. Có tự bác bỏ eventual consistency không?

**Lời giải:** Không. Eventual consistency không hứa một thời hạn cố định trong định nghĩa tổng quát; cần xem điều kiện hội tụ, giới hạn delay theo sản phẩm và việc các bản sao có tiếp tục liên lạc hay không.

### Bài 20. Read-your-writes

**Đề:** Người học vừa cập nhật tên, request đọc ngay sau bị cân bằng tải tới replica cũ và trả tên trước đó. Điều gì có thể bị vi phạm?

**Lời giải:** **Read-your-writes** đối với session ấy, nếu đây là bảo đảm sản phẩm đã công bố. Có thể cần sticky read, leader read hoặc kỹ thuật session version khác theo DBMS.

### Bài 21. CAP khi partition

**Đề:** Hai nhóm replica không liên lạc; cả hai đều cho phép ghi xung đột và ACK ngay mà không reconcile theo một linearizable protocol. Có thể mặc định vẫn giữ linearizability không?

**Lời giải:** Không. Trong partition, tiếp tục phục vụ mọi thao tác ở cả phía có thể mâu thuẫn với consistency mạnh; mô hình CAP chỉ ra cần đánh đổi theo bảo đảm và loại request cụ thể.

### Bài 22. Majority quorum với ba node

**Đề:** Cluster có ba thành viên A, B, C. Majority quorum cần bao nhiêu?

**Lời giải:**

\[
Q=\lfloor3/2\rfloor+1=2.
\]

Bất kỳ hai tập hai node đều giao nhau ít nhất một node trong cùng membership.

### Bài 23. Majority quorum với năm node

**Đề:** Cluster có năm thành viên. Một majority quorum cần bao nhiêu node? Có thể chịu hai crash về mặt số lượng để vẫn có đa số không?

**Lời giải:**

\[
Q=\lfloor5/2\rfloor+1=3.
\]

Nếu chỉ xét số node sống, còn ba node sau hai crash thì vẫn có đủ đa số, **miễn chúng liên lạc và các tài nguyên/giao thức khác đáp ứng điều kiện**. Không tự suy mọi API vẫn hoạt động.

### Bài 24. R+W>N

**Đề:** Với ba replica, nếu `R=2` và `W=2`, đọc và ghi quorum có luôn giao nhau theo cùng membership không?

**Lời giải:** Có vì `2+2>3`. Nhưng quorum intersection **chưa đủ để tự bảo đảm linearizability** nếu protocol không quy định version/commit/order và cách xử lý concurrent writes.

### Bài 25. Safety và liveness

**Đề:** Cluster không đủ quorum nên từ chối ghi nhưng tránh xác nhận hai trạng thái mâu thuẫn. Hành vi này có thể bảo vệ tính chất gì?

**Lời giải:** **Safety**. **Liveness** có thể bị tạm gián đoạn vì hệ thống không đủ điều kiện tiến độ; khi quorum phục hồi, protocol có thể tiếp tục theo các giả định.

### Bài 26. FLP có nghĩa consensus vô ích không?

**Đề:** Định lý FLP có chứng minh mọi cluster Raft/Paxos thực tế đều không thể đạt consensus không?

**Lời giải:** **Không.** FLP giới hạn bảo đảm termination trong mô hình fully asynchronous với crash có thể xảy ra và giao thức xác định. Những triển khai thực thêm giả định về timing/failure detector và điều kiện tiến độ, đồng thời giữ safety theo protocol.

### Bài 27. Split brain

**Đề:** Khi mạng chia cắt, cả node P và S tự nhận làm primary chỉ sau timeout. Rủi ro chính là gì?

**Lời giải:** **Hai writer hợp lệ giả tạo**, ghi dữ liệu mâu thuẫn ở hai phía. Cần consensus/quorum/epoch/fencing hoặc hợp đồng merge rõ ràng.

### Bài 28. Fencing token

**Đề:** Worker A có lease/token 10, worker B được cấp token 11. A thức dậy muộn và gửi ghi token 10. Token có tác dụng bảo vệ nếu storage không kiểm tra gì không?

**Lời giải:** **Không.** Nguồn ghi phải từ chối thao tác mang token cũ theo policy; chỉ tăng token trong log không ngăn stale owner.

### Bài 29. 2PC

**Đề:** Hai DB cần commit cùng một nghiệp vụ. Vì sao `BEGIN/COMMIT` riêng ở DB A không làm DB B tự commit nguyên tử theo A?

**Lời giải:** Giao dịch local không bao trùm nguồn dữ liệu độc lập. Cần protocol atomic commit phù hợp (như 2PC trong phạm vi hỗ trợ) hoặc thiết kế workflow/compensation khác. 2PC có giới hạn về blocking và recovery.

### Bài 30. Saga compensation

**Đề:** Hoàn tiền sau khi đã thu tiền là một rollback “xóa khỏi lịch sử” hoàn toàn hay một giao dịch bù?

**Lời giải:** Là **compensation** — một hành động mới có thể thất bại hoặc trễ. Nó không xóa việc đã có thanh toán hoặc mọi side effect đã quan sát.

### Bài 31. Lỗ hổng dual write

**Đề:** API commit tiến độ vào DB rồi crash trước khi publish `LessonCompleted`. Event sẽ ra sao nếu không có cơ chế bổ sung?

**Lời giải:** Có thể **không được phát**, dù DB đã ghi. Transactional outbox ghi event intent cùng transaction DB để có thể publish sau crash.

### Bài 32. Outbox có thể publish hai lần không?

**Đề:** Publisher đã gửi event E100 thành công rồi crash trước khi đánh dấu E100 published. Restart có thể gửi lại không?

**Lời giải:** Có. Outbox giúp tránh mất ý định phát event, **không tự bảo đảm deliver đúng một lần**. Consumer cần idempotent/dedup theo event ID.

### Bài 33. Circuit breaker

**Đề:** Service B đang chậm, các request A tới B giữ đầy worker A. Một circuit breaker có thể giúp gì?

**Lời giải:** Tạm chặn/gom giới hạn những request tới B khi có tín hiệu lỗi, để **cô lập áp lực** và giảm cascading failure. Nó không tự làm B phục hồi và có thể từ chối những request đáng lẽ thành công.

### Bài 34. Backpressure

**Đề:** Producer gửi 1000 event/s, consumer xử lý 600 event/s trong 10 giây, không drop/reject. Backlog tăng khoảng bao nhiêu?

**Lời giải:**

\[
(1000-600)\times10=4000\text{ event}.
\]

Nếu mỗi event giữ 20 KiB, riêng payload tăng khoảng `4000*20/1024=78.125 MiB`. Cần giới hạn queue, backpressure hoặc thêm capacity thật.

### Bài 35. Stateless API

**Đề:** Hai API instance không giữ session trong RAM và dùng chung một DB. Có thể mất hết chức năng ghi nếu DB primary hỏng không?

**Lời giải:** **Có.** Stateless API dễ thay instance hơn nhưng DB vẫn là dependency chung.

### Bài 36. Thứ tự đồng hồ

**Đề:** Trace ở A ghi 09:00:01, trace ở B ghi 09:00:00. Có thể xem đây là bằng chứng B xử lý trước A không?

**Lời giải:** Không. Cần xét clock skew, correlation/causality và quan hệ send/receive, không chỉ so wall-clock timestamp.

### Bài 37. Dedupe và authorization

**Đề:** Client gửi lại một request ID nhưng thay `student_id` thành học viên khác. Một hệ thống dedup có thể chỉ nhìn ID rồi trả “OK” mà không kiểm tra gì không?

**Lời giải:** Không nên. Cần đối chiếu **identity, quyền truy cập và payload/scope của idempotency key**; nếu không có thể gộp nhầm hoặc tạo lỗ hổng quyền.

### Bài 38. Kiểm thử sau commit trước ACK

**Đề:** Muốn kiểm tra hệ thống không ghi điểm hai lần khi response mất, nên tiêm lỗi ở đâu?

**Lời giải:** Cho DB commit thành công, rồi **cắt response hoặc làm API crash trước khi ACK tới client**; sau đó client retry cùng request ID và kiểm tra DB chỉ có một hiệu ứng, API trả trạng thái thích hợp.

### Bài 39. Multi-zone có chắc không hỏng chung?

**Đề:** Ba replica ở ba zone nhưng cùng một secret hết hạn đồng loạt. Có thể cả ba ngừng phục vụ không?

**Lời giải:** **Có.** Đây là common-mode failure không được giải quyết bằng số zone. Cần staged rotation, kiểm tra expiry, khả năng rollback và quản trị secret.

### Bài 40. Chọn hành vi theo nghiệp vụ

**Đề:** Khi DB mất quorum, hệ thống có hai endpoint: `GET course descriptions` và `POST grade change`. Có bắt buộc cả hai cùng phản hồi giống nhau không?

**Lời giải:** **Không.** Có thể phục vụ mô tả khóa học từ cache cũ nếu sản phẩm cho phép, nhưng từ chối/đợi ghi điểm để bảo toàn tính đúng. Quy tắc degradation phải được **định nghĩa riêng cho từng thao tác**.

## 38. Những ngộ nhận phổ biến cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có nhiều thread thì chắc chắn là hệ phân tán nhiều node.” | Thread đồng thời trong một process chưa tự có network partition và independent machine failures. |
| “Một service luôn là một node.” | Một service có thể có nhiều instance; một node có thể chạy nhiều service theo ngữ cảnh. |
| “Các node độc lập nghĩa là không có tài nguyên chung.” | Nhiều node có thể chung DB, network, DNS, điện hoặc cấu hình. |
| “Mỗi node biết ngay trạng thái thật của toàn hệ thống.” | Node chỉ có local view và message đã nhận; thông tin từ xa có thể trễ. |
| “Message đã gửi thành công nghĩa bên nhận xử lý xong.” | Mốc gửi ở một tầng khác commit/ACK của nghiệp vụ. |
| “Hai máy có đồng hồ trùng hiển thị giây nghĩa timestamp sắp thứ tự chính xác.” | Clock skew và delay khiến wall-clock không tự chứng minh thứ tự nhân quả. |
| “TCP bảo đảm nghiệp vụ đúng một lần.” | TCP cung cấp byte stream trong một kết nối, không giải quyết duplicate effects khi retry. |
| “Một request timeout tức là server chắc chắn không chạy.” | Server có thể đang chạy, đã commit hoặc response bị mất. |
| “Heartbeat mất thì node chắc chắn chết.” | Failure detector có thể false-positive do mạng/scheduling. |
| “Health check 200 có nghĩa mọi tính năng khỏe.” | Liveness khác readiness/dependency/business correctness. |
| “Restart một node luôn phục hồi mọi trạng thái RAM.” | Volatile state có thể mất; cần log/checkpoint/storage. |
| “Mạng bị partition là tất cả node cùng chết.” | Các nhóm còn có thể hoạt động nội bộ, làm phân kỳ thông tin. |
| “Mọi lỗi đều tương đương crash-stop.” | Crash-recovery, omission, timing và Byzantine có giả định khác. |
| “Giao thức chịu một crash tự chịu một Byzantine failure.” | Byzantine là mô hình lỗi mạnh hơn. |
| “Ba replica ở cùng host đủ chịu host failure.” | Cùng failure domain nên có thể chết đồng loạt. |
| “Có ba replica ở nhiều host nghĩa không còn single point of failure.” | DB primary, DNS, secret hoặc control plane vẫn có thể là điểm chung. |
| “Replica mới nhất luôn có mặt khi failover.” | Replication async có thể lag; mốc ACK/commit quyết định bảo đảm. |
| “Replication thay backup.” | Thao tác xóa nhầm có thể được nhân bản tới mọi replica. |
| “Read replica có thể trả mọi giá trị cũ mà vẫn linearizable.” | Một đọc sau ghi hoàn tất phải tuân thứ tự thời gian thực dưới linearizability. |
| “Eventual consistency nghĩa luôn hội tụ sau đúng 1 giây.” | Không có deadline cố định trong định nghĩa tổng quát; cần điều kiện hội tụ. |
| “Consistency trong ACID và CAP là một định nghĩa.” | ACID C nói tới invariants; CAP C thường chỉ linearizability theo mô hình. |
| “CAP là chọn hai trong ba thuộc tính bất kể network.” | Điểm then chốt là giới hạn dưới partition và mô hình yêu cầu. |
| “Trả HTTP 503 nghĩa hệ thống luôn available theo CAP.” | Có response transport không đồng nghĩa cung cấp kết quả đúng cho request. |
| “Quorum intersection tự chứng minh linearizability.” | Cần protocol version/commit/read semantics, không chỉ công thức số lượng. |
| “Có hai node còn sống trong cụm ba thì mọi tác vụ chắc chắn chạy.” | Vẫn cần các điều kiện giao tiếp, storage và giao thức. |
| “Không có heartbeat thì có thể tự giành quyền primary.” | Dễ split brain; cần leadership protocol/fencing thích hợp. |
| “Fencing token trong log là đủ.” | Nguồn ghi phải kiểm tra và từ chối token lỗi thời. |
| “Đồng hồ logic Lamport nhỏ hơn chứng minh quan hệ nhân quả.” | Chỉ chiều happened-before ⇒ timestamp nhỏ hơn là bảo đảm cơ bản. |
| “FLP nói mọi hệ thống consensus thực tế không thể hoạt động.” | FLP giới hạn bảo đảm termination theo mô hình fully asynchronous/crash xác định. |
| “Consensus có quorum luôn tiến triển dù mất đa số.” | Safety có thể giữ nhưng liveness gián đoạn khi không đủ quorum. |
| “Transaction trên DB A tự bao phủ DB B và gửi email.” | Nguồn độc lập cần coordination/thiết kế workflow riêng. |
| “Saga compensation hoàn tác quá khứ như chưa có gì xảy ra.” | Compensation là hành động mới, có thể lỗi và để lại dấu vết. |
| “Outbox luôn publish exactly once.” | Publisher có thể publish lại sau crash; consumer cần idempotent. |
| “Chỉ tạo UUID cho request là đã idempotent.” | Phải có kho dedup bền, atomic và quy tắc key/payload/result. |
| “Một set seen trong RAM của mỗi API đủ chống duplicate xuyên cluster.” | Instance có state riêng và restart mất RAM; cần coordination/state chung. |
| “Retry càng nhiều càng tăng thành công.” | Retry storm có thể làm downstream quá tải hơn. |
| “Queue luôn không giới hạn.” | Queue có hạn mức RAM/disk/retention và cần backpressure. |
| “Một stateless API nghĩa không có bất kỳ state nào.” | Nó vẫn có local/cached state, chỉ không dựa vào một session bền độc quyền tại instance. |
| “Thêm region làm mất mọi lỗi chung.” | Lỗi logic/config/secret có thể lan mọi region. |
| “Circuit breaker tự sửa dịch vụ downstream.” | Nó chủ yếu hạn chế lan truyền và tạo điều kiện giảm tải, không sửa nguyên nhân. |
| “Một trace hoàn chỉnh có thể thu được dù mọi node crash.” | Sampling, logging, network và crash có thể khiến dấu vết thiếu. |
| “Kiểm thử lúc mạng khỏe là đủ xác nhận fault tolerance.” | Cần fault injection, recovery, invariant và tải thực tế. |
| “API trả success và chứng chỉ có ngay là một bước nguyên tử.” | Nếu qua DB/outbox/broker/worker thì có trạng thái trung gian. |

## 39. Checklist thiết kế một luồng phân tán

Dùng checklist này để review một kiến trúc, workflow hoặc một bug liên quan lỗi từng phần:

1. **Nút là đơn vị gì?** Process, VM, pod, host hay thành viên consensus?
2. **Service nào có nhiều instance, service nào chỉ có một?**
3. **Mỗi nút giữ những state local nào?** Có thể mất khi restart không?
4. **Nguồn sự thật của dữ liệu nghiệp vụ nằm ở đâu?**
5. **Thông điệp đi qua những network hop, DB và broker nào?**
6. **Mỗi hop có mốc “accepted”, “processed” và “committed” khác nhau không?**
7. **Một response/ACK thật sự xác nhận mốc nào?**
8. **Có trạng thái UNKNOWN khi kết quả remote chưa rõ không?**
9. **Deadline end-to-end đã được xác định chưa?**
10. **Mỗi timeout có phản ánh latency/queue p95-p99 và SLA thực tế không?**
11. **Nếu caller timeout sau commit, retry có an toàn không?**
12. **Có idempotency key với scope và payload validation đúng không?**
13. **Dedup state có bền, nguyên tử và chia sẻ đúng phạm vi không?**
14. **Nếu event bị giao hai lần, consumer có tạo side effect trùng không?**
15. **Nếu message mất trước khi đến broker, có cơ chế lưu ý định phát không?**
16. **Nếu publisher crash sau publish, event có được retry/dedup không?**
17. **Có biết các failure domain của instance, DB, queue, mạng, DNS không?**
18. **Có phụ thuộc chung có thể tạo common-mode failure không?**
19. **Quy tắc replica/leader/quorum có nêu rõ mô hình lỗi không?**
20. **Khi partition, phần nào còn đọc được, phần nào phải dừng ghi?**
21. **Có nguy cơ split brain hoặc stale leader ghi tiếp không?**
22. **Nếu dùng lease/fencing, nguồn ghi có chặn token cũ không?**
23. **Consistency contract cụ thể là gì?** Linearizable, read-your-writes hay eventual?
24. **Đọc replica cũ có ảnh hưởng nghiệp vụ hoặc quyền truy cập không?**
25. **Hệ thống có cần thứ tự theo một entity/key hay toàn cục không?**
26. **Có đang dựa vào timestamp vật lý không đủ đáng tin không?**
27. **Các transaction xuyên service có compensation/recovery hợp lệ không?**
28. **Workflow state có được lưu bền và có thể tra cứu không?**
29. **Queue và in-flight requests có giới hạn count/byte/deadline không?**
30. **Backpressure, reject, retry-after/backoff có phối hợp không?**
31. **Circuit breaker/bulkhead có giảm cascading failure không?**
32. **Có fallback sai ngữ nghĩa làm thông báo thành công giả không?**
33. **Service discovery/health có thể để endpoint lỗi trong vòng quay không?**
34. **Có phân biệt liveness với readiness và business correctness không?**
35. **Có authentication, authorization và TLS giữa các ranh giới cần thiết không?**
36. **Version của message/schema có tương thích khi rolling deployment không?**
37. **Replica lag, queue oldest age, retries và timeout có metrics không?**
38. **Trace ID có được truyền qua API, broker, worker đúng cách không?**
39. **Có sao lưu, khôi phục và kiểm tra RPO/RTO không?**
40. **Có test crash trước/sau commit, trước/sau ACK không?**
41. **Có kiểm thử partition, message delay, duplicate và node restart không?**
42. **Thử lỗi có kiểm tra cả safety và liveness khi phục hồi không?**
43. **Có biết hệ thống làm gì khi thiếu quorum thay vì chỉ trả 200 không?**
44. **Nếu một vùng chết, dữ liệu ghi đã ACK có được giữ theo contract không?**
45. **Có phân biệt trạng thái nghiệp vụ hoàn tất với notification đã phát không?**
46. **Những lời hứa về đúng một lần, không mất dữ liệu, luôn available có điều kiện rõ không?**

## 40. Thuật ngữ cốt lõi

| Thuật ngữ | Giải thích ngắn |
| --- | --- |
| **Distributed system** | Hệ nhiều nút độc lập tương đối, phối hợp qua message để cung cấp chức năng chung |
| **Node** | Đơn vị tính toán/participant theo ranh giới giao thức được định nghĩa |
| **Process** | Đơn vị thực thi và tài nguyên hệ điều hành |
| **Service** | Chức năng có giao diện/hợp đồng với các thành phần khác |
| **Instance/Replica** | Một bản thực thi hoặc bản sao trạng thái theo ngữ cảnh |
| **Cluster** | Nhóm nút được tổ chức thành một đơn vị phối hợp |
| **RPC** | Remote Procedure Call, gọi chức năng qua ranh giới tiến trình/mạng |
| **Message** | Dữ liệu/ý định trao đổi giữa các nút theo protocol |
| **Protocol** | Tập quy tắc định dạng, thứ tự, trạng thái, lỗi và mốc xác nhận |
| **Local state** | Trạng thái một nút giữ và quan sát trong phạm vi của nó |
| **Global state** | Trạng thái tổng hợp các nút và kênh thông điệp theo phạm vi |
| **Message in transit** | Message đã gửi nhưng chưa được nhận/áp dụng tại mốc đang xét |
| **Latency** | Thời gian giữa những mốc thực thi/truyền được xác định |
| **Bandwidth** | Lượng dữ liệu truyền mỗi đơn vị thời gian |
| **Partial failure** | Một phần hệ thống lỗi trong khi phần khác còn tiến triển |
| **Crash-stop** | Mô hình nút ngừng hoạt động và không hồi phục trong phạm vi |
| **Crash-recovery** | Mô hình nút có thể ngừng rồi khởi động lại |
| **Omission failure** | Lỗi liên quan message gửi/nhận không diễn ra như dự kiến |
| **Timing failure** | Lỗi do phản hồi/thực hiện không kịp giới hạn thời gian |
| **Network partition** | Một số nhóm nút không liên lạc đủ để phối hợp |
| **Byzantine failure** | Node hành động sai/mâu thuẫn tùy ý so với protocol |
| **Failure domain** | Nhóm tài nguyên cùng có thể bị một lỗi ảnh hưởng |
| **Common-mode failure** | Lỗi chung tác động nhiều node/replica cùng lúc |
| **Shared fate** | Những thành phần tưởng riêng nhưng phụ thuộc cùng một nguồn lỗi |
| **Heartbeat** | Message định kỳ biểu thị tiến độ/hiện diện của nút theo protocol |
| **Failure detector** | Cơ chế suy đoán trạng thái khả dụng của node từ quan sát |
| **False positive** | Nghi ngờ node hỏng dù node chưa crash theo thực tế |
| **Liveness check** | Kiểm tra process/cơ chế vẫn hoạt động |
| **Readiness check** | Kiểm tra node đủ điều kiện nhận lưu lượng |
| **Timeout** | Giới hạn thời gian đợi cho một thao tác |
| **Deadline** | Thời điểm muộn nhất cho một request/workflow theo hợp đồng |
| **Retry** | Thử lại thao tác khi lỗi hoặc chưa biết kết quả |
| **Backoff** | Gia tăng khoảng cách giữa các lần retry theo policy |
| **Jitter** | Thành phần ngẫu nhiên cho thời điểm retry để tránh đồng bộ tải |
| **Idempotency** | Lặp cùng thao tác theo hợp đồng không lặp hiệu ứng nghiệp vụ |
| **Idempotency key** | Định danh dùng nhận diện một yêu cầu nghiệp vụ qua các lần thử |
| **Deduplication** | Phát hiện/xử lý message hoặc yêu cầu trùng |
| **Acknowledgment** | Xác nhận đạt một mốc của giao thức |
| **At-most-once** | Không có nhiều hơn một lần áp dụng/giao theo phạm vi, có thể mất |
| **At-least-once** | Thử lại/giao lại để tăng cơ hội, có thể trùng |
| **Exactly-once effect** | Hiệu ứng nghiệp vụ được áp dụng đúng một lần trong phạm vi/giả định rõ |
| **Replication** | Giữ bản sao dữ liệu/trạng thái trên nhiều nút |
| **Primary/Leader** | Nút được chọn giữ vai trò điều phối/ghi theo protocol |
| **Follower/Replica** | Nút nhận/cập nhật bản sao theo protocol |
| **Replication lag** | Độ chậm của bản sao so với nguồn/commit được xét |
| **Consistency model** | Bảo đảm về thứ tự và giá trị các thao tác có thể quan sát |
| **Linearizability** | Mô hình mạnh tôn trọng thứ tự thời gian thực của thao tác hoàn tất |
| **Eventual consistency** | Bảo đảm hội tụ theo điều kiện sau khi ngừng cập nhật |
| **Read-your-writes** | Client thấy những ghi của chính mình theo session contract |
| **Causal consistency** | Tôn trọng thứ tự nhân quả giữa các thao tác theo mô hình |
| **CAP** | Kết quả về consistency/availability dưới network partitions theo giả định |
| **Quorum** | Tập thành viên đủ lớn để tham gia quyết định/thao tác theo protocol |
| **Quorum intersection** | Những quorum cần thiết có thành viên giao nhau theo membership |
| **Consensus** | Nhiều node đồng thuận một quyết định theo failure/timing model |
| **Safety** | Điều không được phép sai không xảy ra |
| **Liveness** | Hệ thống cuối cùng tạo tiến độ dưới những điều kiện yêu cầu |
| **FLP** | Kết quả giới hạn termination consensus xác định trong hệ fully asynchronous có khả năng crash |
| **Split brain** | Nhiều phía đồng thời tin mình giữ vai trò độc quyền, dễ ghi mâu thuẫn |
| **Term/Epoch** | Số phiên giúp phân biệt những thế hệ lãnh đạo/trạng thái |
| **Lease** | Quyền tạm thời được cấp theo protocol có điều kiện thời gian |
| **Fencing token** | Token để nguồn tài nguyên loại thao tác từ owner/leader cũ |
| **Happened-before** | Quan hệ thứ tự nhân quả giữa các sự kiện |
| **Lamport clock** | Bộ đếm logic bảo toàn hướng quan hệ nhân quả cơ bản |
| **Vector clock** | Cấu trúc logic có thể biểu diễn thông tin nhân quả phong phú hơn |
| **2PC** | Two-phase commit, protocol phối hợp atomic commit có giới hạn |
| **Saga** | Chuỗi transaction local và hành động bù theo workflow |
| **Compensation** | Hành động bù nghiệp vụ sau lỗi, không là rollback vật lý tuyệt đối |
| **Transactional outbox** | Ghi ý định phát event và thay đổi nghiệp vụ trong một DB transaction |
| **Outbox publisher** | Thành phần chuyển event đã lưu từ outbox sang broker |
| **Event broker** | Thành phần lưu/chuyển thông điệp theo hợp đồng |
| **Service discovery** | Tìm instance/endpoint khả dụng của dịch vụ |
| **Load balancer** | Phân phối request tới các instance theo chính sách |
| **Circuit breaker** | Cơ chế tạm cô lập dependency khi quan sát lỗi/quá tải |
| **Bulkhead isolation** | Chia capacity để giảm lỗi lan giữa các nhóm việc |
| **Backpressure** | Điều hòa nguồn tạo dữ liệu khi nơi tiêu thụ không theo kịp |
| **Cascading failure** | Lỗi/chậm từ một thành phần lan thành lỗi ở nhiều thành phần |
| **Stateless service** | Instance không phụ thuộc state bền duy nhất của session trong memory |
| **Stateful service** | Service có trạng thái/ownership phải duy trì/phục hồi có chủ đích |
| **Shard** | Phân đoạn dữ liệu/phạm vi xử lý cho một phần hệ thống |
| **WAL** | Write-ahead logging, cơ chế log phục vụ phục hồi/replication tùy DB |
| **Checkpoint/Snapshot** | Mốc trạng thái lưu để khôi phục/quan sát |
| **RPO** | Recovery Point Objective, mục tiêu mức mất dữ liệu tối đa |
| **RTO** | Recovery Time Objective, mục tiêu thời gian phục hồi |
| **Distributed tracing** | Theo dõi một request qua nhiều service/span bằng context |
| **Correlation ID** | Định danh nối các bản ghi liên quan cùng yêu cầu |
| **Fault injection** | Chủ động tạo lỗi được kiểm soát để kiểm thử |
| **Chaos engineering** | Thực hành kiểm tra hành vi hệ thống dưới các bất thường có kiểm soát |
| **Graceful degradation** | Giữ chức năng có thể cung cấp đúng hợp đồng khi một phần lỗi |

## 41. Tổng kết: không chắc chắn là bản chất cần được thiết kế

Một hệ thống phân tán gồm nhiều **nút có lịch thực thi, trạng thái và đường lỗi riêng**. Chúng không nhìn trực tiếp được cùng một “trạng thái toàn cục hiện tại”, mà phải học thông tin qua message có thể **chậm, mất, trùng hoặc tới lúc không còn hữu ích**.

**Lỗi từng phần** là bài toán nền tảng: một node có thể sống nhưng không ghi được DB; một request có thể commit nhưng client không nhận response; một replica có thể trả dữ liệu cũ; một service phụ có thể hỏng trong khi chức năng chính vẫn hoạt động.

Những điều cần nhớ:

- **Timeout là một quan sát chưa có response đúng hạn, không phải bằng chứng chắc node chết hoặc transaction chưa commit.**
- **Retry cần idempotency, deadline và backoff**, vì một yêu cầu có thể được thực thi trước khi ACK bị mất.
- **Replication không tự là consistency hay backup**; cần hiểu mốc ACK, lag và failover.
- **Partition làm coordination khó hơn**; quorum/consensus là kỹ thuật theo giả định cụ thể, không phải một công thức đủ cho mọi hệ.
- **Một workflow nhiều dịch vụ không tự là một transaction**; có thể cần outbox, Saga, compensation hoặc coordination thích hợp.
- **Từng chức năng cần định nghĩa rõ hành vi lỗi**: từ chối để giữ tính đúng, phục vụ dữ liệu cũ được phép, hoặc lưu việc chờ xử lý.
- **Fault tolerance phải được kiểm chứng** bằng telemetry, test crash/timeout/partition, kiểm tra backup/restore và các bất biến dữ liệu.

Khi thiết kế một thao tác phân tán, hãy đặt bốn câu hỏi:

1. **Nút nào biết điều gì, và biết qua thông điệp nào?**
2. **Nếu một thông điệp mất/trễ hoặc một nút restart, kết quả nào còn có thể xảy ra?**
3. **Hợp đồng thành công được xác nhận ở mốc nào, và thao tác lặp lại có an toàn không?**
4. **Hệ thống sẽ phục hồi đúng mà không tạo hiệu ứng trùng, mâu thuẫn hoặc mất dữ liệu thế nào?**

Nguyên tắc cuối cùng: **“Không thể giả định mọi thành phần cùng sống, cùng nhìn một trạng thái và cùng hoàn tất một lúc; hãy biến sự không chắc chắn do lỗi từng phần thành những trạng thái, ràng buộc, hạn mức và quy trình khôi phục được định nghĩa rõ ràng.”**
