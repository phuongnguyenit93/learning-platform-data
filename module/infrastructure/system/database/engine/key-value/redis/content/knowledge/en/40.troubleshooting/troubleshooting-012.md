# Quy trình thu thập bằng chứng và phục hồi dịch vụ

Khi Redis gặp sự cố, mục tiêu đầu tiên là đưa chức năng cần thiết trở lại mà vẫn giữ được khả năng giải thích và kiểm chứng dữ liệu. Một lần restart có thể làm giảm triệu chứng nhưng xóa mất dấu vết, tạo cache miss hàng loạt hoặc làm mất dữ liệu chỉ còn trong bộ nhớ. Ngược lại, chờ thu thập mọi chỉ số mới giảm tải có thể kéo dài tác động không cần thiết.

Một quy trình tốt kết hợp hai luồng: lấy bằng chứng tối thiểu để chọn hành động đúng, đồng thời hạn chế tác động đang tăng. Sau đó mới đào sâu, khôi phục dữ liệu nếu cần và xác nhận hệ thống hoạt động theo đúng hợp đồng nghiệp vụ.

Bài này áp dụng cho Redis độc lập, primary/replica với Sentinel và Redis Cluster, cùng các ứng dụng Java sử dụng chúng. Lệnh, quyền và khả năng quan sát cần đối chiếu phiên bản Redis, client và nền tảng thực tế. Các con số trong tình huống minh họa không phải ngưỡng áp dụng chung.

## 1. Thế nào là “đã phục hồi”?

Cần phân biệt bốn trạng thái:

| Trạng thái | Ý nghĩa | Điều chưa được chứng minh |
| --- | --- | --- |
| Tiến trình hoạt động | Redis hoặc container đang chạy | Có phục vụ được lệnh nghiệp vụ không |
| Dịch vụ đáp ứng | Lệnh cần thiết hoàn tất trong điều kiện đã kiểm tra | Dữ liệu lịch sử có đầy đủ không |
| Dữ liệu đã xác minh | Nội dung, TTL và đối soát đạt tiêu chí | Mức dự phòng đã trở lại như trước chưa |
| Khả năng vận hành ổn định | Tải, replication, persistence và dự phòng phù hợp | Không thể xảy ra mọi loại sự cố tương lai |

PING trả PONG chỉ kiểm tra một thao tác trên một đường kết nối. Nó không chứng minh tài khoản được ghi, mọi shard truy cập được, một consumer group đã xử lý đúng hay dữ liệu đã phục hồi đủ.

Quy trình cần có tiêu chí kết thúc cụ thể, ví dụ:

~~~text
Chức năng: đọc/ghi cache đơn hàng từ mạng ứng dụng.
Tiêu chí dịch vụ: tỷ lệ lỗi và độ trễ trong ngân sách của chức năng.
Tiêu chí dữ liệu: fixture và TTL đúng; dữ liệu chuẩn vẫn đối soát được.
Tiêu chí vận hành: replication ổn định, không còn hàng chờ tăng.
Giới hạn: chỉ các shard và đường đi đã xác minh trong đợt này.
~~~

Không dùng một từ “khỏe” cho tất cả các lớp trên.

## 2. Chuẩn bị trước sự cố giúp giảm thời gian suy đoán

Một runbook nên có sẵn các thông tin sau:

- Redis giữ cache tái tạo được, session, hạn mức, dữ liệu phối hợp hay trạng thái xử lý message?
- Nguồn dữ liệu chuẩn nằm ở đâu; RTO và RPO của từng nhóm chức năng là gì?
- Topology, endpoint, node ID, shard và failure domain được quản lý ở đâu?
- Phiên bản Redis/JVM/client, chế độ TLS, username và nơi cấp secret/CA được xác định thế nào?
- Ai vận hành ứng dụng, Redis, mạng, lưu trữ và nền tảng quản lý?
- Cách lấy log, metrics, trace và bản sao lưu với quyền phù hợp.
- Những thay đổi có thể rollback, giới hạn của rollback và quy trình khôi phục dữ liệu.
- Các fixture hoặc kiểm tra nghiệp vụ dùng để xác nhận sau phục hồi.

Cần lưu baseline theo tải và thời điểm, không chỉ một ảnh chụp khi hệ thống rảnh. Baseline giúp trả lời “số này bất thường không?” và “bất thường bắt đầu từ khi nào?”.

Một ngưỡng bộ nhớ hoặc số kết nối chỉ có ý nghĩa khi gắn với cấu hình, workload và giới hạn hạ tầng. Hai dịch vụ cùng dùng Redis có thể có mức tải, kích thước key và mức chấp nhận dữ liệu cũ rất khác nhau.

Với dịch vụ quản lý, chuẩn bị đường truy cập metrics/log và thông tin cần gửi hỗ trợ. Nếu nền tảng không cung cấp một lệnh quản trị, sử dụng bằng chứng tương đương mà nền tảng hỗ trợ, thay vì mở rộng quyền tùy tiện.

## 3. Vòng xử lý sự cố

~~~mermaid
flowchart TD
    A[Nhận tín hiệu và xác định tác động] --> B[Lấy bằng chứng tối thiểu]
    B --> C[Chọn giả thuyết có thể kiểm tra]
    C --> D[Thực hiện phép kiểm tra hoặc thay đổi nhỏ]
    D --> E{Kết quả có phù hợp dự đoán?}
    E -->|Không| C
    E -->|Có| F[Phục hồi theo phương án đã chọn]
    F --> G[Xác minh dịch vụ dữ liệu và tải]
    G --> H{Đạt tiêu chí?}
    H -->|Chưa| C
    H -->|Đạt| I[Bàn giao và theo dõi phần còn lại]
~~~

Đây là vòng làm việc có điểm kiểm tra, không phải yêu cầu chỉ được giảm tải sau khi biết nguyên nhân gốc. Khi ảnh hưởng đang tăng, có thể chặn một tác vụ nền hoặc rollback một thay đổi đã có bằng chứng trong lúc tiếp tục thu thập. Cần ghi rõ đã làm gì và tác động mong đợi để không mất diễn biến.

### Mẫu ghi một hành động

~~~text
Thời điểm UTC:
Người thực hiện:
Phạm vi instance/node/shard:
Bằng chứng trước thay đổi:
Giả thuyết:
Hành động cụ thể:
Kết quả mong đợi:
Điều kiện dừng hoặc quay lại:
Kết quả thực tế:
Kết luận và phần chưa biết:
~~~

Một người điều phối thay đổi và một timeline dùng chung giúp tránh hai nhóm đồng thời sửa cấu hình theo hai giả thuyết khác nhau.

## 4. Những phút đầu: chốt tác động và lấy bộ bằng chứng tối thiểu

### 4.1. Hỏi theo chức năng, không chỉ theo thành phần

Thay vì “Redis có down không?”, cần xác định:

| Câu hỏi | Ví dụ thông tin hữu ích |
| --- | --- |
| Người dùng gặp gì? | Checkout thất bại, session mất, danh sách cập nhật chậm |
| Loại thao tác nào lỗi? | Chỉ ghi, chỉ lệnh blocking, mọi GET hoặc một nhóm key |
| Phạm vi nào? | Một instance Java, một vùng mạng, một shard hay toàn hệ thống |
| Từ khi nào? | Trước/sau deploy, rotate secret, failover, reshard, snapshot |
| Lỗi gốc là gì? | NOAUTH, OOM, CLUSTERDOWN, PKIX, timeout chờ pool |
| Redis giữ dữ liệu loại nào? | Cache có thể bỏ qua khác trạng thái khử trùng lặp duy nhất |

Giảm traffic có thể làm tỷ lệ lỗi nhìn đẹp hơn dù chức năng vẫn không dùng được. Vì vậy cần ghi cả lượng request, tỷ lệ thành công, độ trễ và hành vi fallback.

### 4.2. Bộ bằng chứng tối thiểu

Ưu tiên giữ lại trước những thay đổi làm mất dấu vết:

~~~text
- ID sự cố và thời điểm UTC
- Triệu chứng, chức năng và phạm vi
- Một lỗi gốc/trace đại diện đã che dữ liệu nhạy cảm
- Endpoint, topology, phiên bản ứng dụng/client/Redis
- Phiên bản cấu hình, secret và CA; không ghi giá trị bí mật
- Snapshot metrics ứng dụng và Redis trong cùng khoảng thời gian
- Log Redis và sự kiện hạ tầng gần thời điểm bắt đầu
- Thay đổi triển khai/vận hành vừa xảy ra
~~~

Nếu Redis không phản hồi, ghi rõ phép kiểm tra nào thất bại, từ đâu và trong bao lâu. Không lặp vô hạn các lệnh chẩn đoán vào một node đang quá tải. Có thể lấy bằng chứng từ monitoring đã có, replica hoặc nền tảng, đồng thời ghi khác biệt về nguồn quan sát.

## 5. Lấy snapshot Redis có mục đích và giới hạn

### 5.1. Kết nối đúng endpoint bằng tài khoản được cấp quyền

Ví dụ mở một phiên CLI đến endpoint TLS:

~~~powershell
redis-cli -h cache.example.internal -p 6379 --tls --cacert C:\redis-certs\ca.pem --user ops-observe --askpass
~~~

Với Redis Cluster, dùng chế độ Cluster khi kiểm tra lệnh dữ liệu cần theo redirect; khi đọc trạng thái một node, ghi chính xác node đang được hỏi. Tài khoản quan sát có thể khác tài khoản ứng dụng, nên thành công của nó chưa xác nhận quyền của ứng dụng.

Không ghi password vào URI được gửi trong báo cáo. Endpoint, port, TLS và phương thức nhập secret phải khớp môi trường; không mặc định mọi triển khai có cùng cổng.

### 5.2. Chọn phần INFO cần cho giả thuyết

Trong phiên CLI, một bộ snapshot khởi đầu có thể gồm:

~~~text
INFO server
INFO clients
INFO memory
INFO stats
INFO persistence
INFO replication
~~~

Nếu cần phân loại theo lệnh/lỗi, lấy thêm:

~~~text
INFO commandstats
INFO errorstats
~~~

INFO cung cấp nhiều phần với trường tùy phiên bản. Dùng nó để ghi trạng thái server, client, bộ nhớ, thống kê, persistence và replication; đối chiếu định nghĩa trường với [INFO](https://redis.io/docs/latest/commands/info/).

Không nhất thiết lấy mọi phần ở tần suất cao. Đặt câu hỏi trước: cần biết kết nối tăng, bộ nhớ tăng, persistence lỗi hay replication gián đoạn? Một bộ bằng chứng nhỏ đúng câu hỏi thường hữu ích hơn hàng chục output không có thời điểm.

### 5.3. Phân biệt gauge và counter

| Loại số đo | Ví dụ | Cách diễn giải |
| --- | --- | --- |
| Gauge tại thời điểm | Số client đang kết nối, bộ nhớ hiện dùng | So với baseline và giới hạn tại thời điểm đó |
| Counter tích lũy | Tổng kết nối đã nhận, key bị eviction, lỗi đã đếm | Tính chênh lệch theo cửa sổ thời gian |
| Trạng thái | Role, trạng thái replication, persistence | Đọc cùng log chuyển trạng thái và topology |
| Phân bố độ trễ | p50/p95/p99 phía ứng dụng | So với lượng request và từng loại thao tác |

Ví dụ từ hai snapshot cùng tiến trình:

~~~text
T0: total_connections_received = 100000
T1: total_connections_received = 106000
Khoảng đo = 60 giây

Tốc độ tạo kết nối quan sát = (106000 - 100000) / 60
                           = 100 kết nối/giây
~~~

Số 106.000 tự nó không có nghĩa 106.000 kết nối đang mở. Nếu counter reset hoặc tiến trình đổi, không lấy chênh lệch qua hai mốc đó. Ghi run ID, uptime và sự kiện reset có liên quan để nhận ra đứt gãy chuỗi đo.

Tương tự, tỷ lệ hit/miss cần tính theo cửa sổ, với mẫu số khác không. Counter lookup phía Redis cũng không nhất thiết bằng “cache hit rate” ở tầng ứng dụng vì cách dùng lệnh và tầng cache khác nhau.

## 6. SLOWLOG, latency và client list: bằng chứng có giới hạn

### 6.1. SLOWLOG đo thời gian thực thi phía Redis

~~~text
SLOWLOG GET 16
~~~

SLOWLOG ghi các lệnh vượt ngưỡng thời gian thực thi được cấu hình. Thời gian đó không bao gồm toàn bộ giao tiếp I/O với client. Vì vậy, SLOWLOG không có lệnh chậm chưa loại trừ mạng chậm, chờ pool, client event loop nghẽn hoặc hàng chờ trước khi Redis thực thi lệnh. Xem [SLOWLOG GET](https://redis.io/docs/latest/commands/slowlog-get/).

Số lượng entry bị giới hạn bởi cấu hình và log có thể đã ghi đè. Ghi thời điểm, ID entry và ngưỡng đang có nếu lấy được bằng quyền phù hợp. Không gọi SLOWLOG RESET trước khi lưu bằng chứng.

Output có thể chứa tên key, đối số và thông tin client. Che phần dữ liệu không cần thiết khi chia sẻ; không coi đây là loại log mặc định không có payload.

### 6.2. Latency monitor chỉ ghi những sự kiện đáp ứng cấu hình

~~~text
LATENCY LATEST
~~~

Lệnh trả các mẫu latency mới nhất của những event được ghi nhận. Đối chiếu thời điểm và tên event với sự cố. Xem [LATENCY LATEST](https://redis.io/docs/latest/commands/latency-latest/).

Latency monitor dùng threshold; mặc định có thể chưa bật. Output rỗng không chứng minh không có spike. Việc thay threshold là thay đổi cấu hình cần có mục đích và giới hạn, không phải một bước đọc vô hại. Xem [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/).

Các sự kiện liên quan fork, AOF hoặc chu kỳ xử lý có thể gợi ý hướng điều tra. Cần khớp với log và metrics hạ tầng; một event ở cùng khoảng thời gian chưa tự chứng minh nó giải thích toàn bộ p99 của ứng dụng.

### 6.3. CLIENT LIST cần phạm vi phù hợp

CLIENT LIST có thể cung cấp kết nối đang mở, tuổi kết nối, trạng thái và các trường buffer. Nó có chi phí theo số kết nối và output có thể lớn. Các tùy chọn lọc theo type hoặc ID tùy phiên bản giúp thu hẹp khi đã có đầu mối. Xem [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/).

Địa chỉ client sau NAT có thể đại diện nhiều instance. Client name do ứng dụng đặt chỉ là nhãn, không tự là danh tính đáng tin cậy. Đối chiếu với metadata triển khai và metrics của instance.

### 6.4. Không dùng MONITOR làm bước mặc định

MONITOR phát dòng lệnh theo thời gian thực và có chi phí vận hành đáng kể, đồng thời có thể làm lộ dữ liệu lệnh. Chỉ dùng khi có câu hỏi cụ thể, phạm vi và thời gian quan sát được kiểm soát, nếu công cụ ít tác động hơn chưa đủ. Xem [MONITOR](https://redis.io/docs/latest/commands/monitor/).

Tương tự, tránh lấy toàn bộ key/value để “giữ bằng chứng”. Thu thập chẩn đoán không đồng nghĩa sao chép mọi dữ liệu nghiệp vụ.

## 7. Kiểm tra dữ liệu mục tiêu thay vì quét toàn bộ

Khi có một key nghi vấn và được phép đọc metadata của nó:

~~~text
TYPE "checkout:{order-7001}:state"
PTTL "checkout:{order-7001}:state"
MEMORY USAGE "checkout:{order-7001}:state" SAMPLES 5
~~~

PTTL trả TTL còn lại theo mili giây; từ Redis 2.8, -1 biểu thị key tồn tại nhưng không có hạn, -2 biểu thị key không tồn tại. Không diễn giải mọi giá trị âm thành “hết hạn”. Xem [PTTL](https://redis.io/docs/latest/commands/pttl/).

MEMORY USAGE ước tính bộ nhớ của key; với cấu trúc lồng, số mẫu ảnh hưởng công việc và độ ước tính. Không tự chọn SAMPLES 0 trên mọi key lớn trong lúc hệ thống đang chịu tải. Xem [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/).

Nếu cần tìm một nhóm key, SCAN có thể chia công việc theo cursor, nhưng vẫn có tổng chi phí và không tạo snapshot nhất quán. COUNT là gợi ý công việc, không phải bảo đảm số phần tử hay thời gian mỗi lần gọi. Xem [SCAN](https://redis.io/docs/latest/commands/scan/).

Trong Cluster, một phép quét ở một node không tự đại diện toàn bộ keyspace; API client có thể có cách quét nhiều node riêng. Ghi rõ công cụ và phạm vi để tránh kết luận “không có key” chỉ từ một shard.

Ngay cả thao tác chỉ đọc cũng có thể làm tốn CPU, mạng và bộ nhớ output. Đặt giới hạn số mẫu, số key và thời gian; ngừng khi đã đủ phân biệt giả thuyết.

## 8. Gắn bằng chứng Redis với ứng dụng Java và hạ tầng

Độ trễ mà người dùng nhận có thể chứa nhiều phần:

~~~text
Thời gian request ứng dụng
  = chờ tài nguyên/queue của ứng dụng
  + chờ connection nếu có pool
  + xử lý client/codec
  + mạng và TLS khi cần
  + chờ và thực thi tại Redis
  + trả/giải mã phản hồi
  + phần xử lý nghiệp vụ khác
~~~

Đây là mô hình phân rã để đo, không phải công thức cộng trực tiếp mọi percentile. Không cộng p99 của từng tầng rồi gọi đó là p99 tổng vì các request ở các percentile có thể khác nhau.

### Từ phía Java, cần giữ những gì?

| Bằng chứng | Câu hỏi được trả lời |
| --- | --- |
| Exception cause đầy đủ | Timeout pool, DNS, TCP, TLS hay lỗi Redis thực sự? |
| Phiên bản ứng dụng/client và cấu hình hiệu lực | Có thay đổi vòng đời client, secret, endpoint hoặc timeout không? |
| Trace/thời gian từng bước | Thời gian mất trước hay sau khi gửi lệnh? |
| Pool/queue/in-flight metrics | Có chờ tài nguyên hoặc backpressure không? |
| JVM GC, thread và event loop | Có pause hoặc chặn luồng xử lý I/O không? |
| Endpoint/node đích khi có | Chỉ một shard hoặc node được khám phá bị ảnh hưởng? |

Không in mọi command argument để lấy trace. Ghi tên lệnh, nhóm chức năng và nhãn phạm vi phù hợp; tránh nhãn metric là key đầy đủ hoặc user ID có số lượng lớn.

### Từ hạ tầng, cần đối chiếu gì?

CPU theo core và quota, memory limit/RSS, sự kiện OOM, disk space/inode, độ trễ I/O, lỗi mạng, restart và thay đổi volume đều có thể quan trọng. Hệ thống nhiều core có CPU tổng không quá cao vẫn có thể nghẽn ở một luồng xử lý chính.

Redis có nhiều nguồn gây latency, gồm lệnh tốn thời gian, fork, paging và AOF/disk I/O. Dùng các nhóm này làm hướng điều tra, không kết luận chỉ từ một chỉ số CPU tổng. Xem [Diagnosing latency issues](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).

## 9. Từ quan sát đến giả thuyết có thể bác bỏ

Phân biệt bốn loại phát biểu:

~~~text
Sự kiện:
  04:12–04:14 UTC, instance mới có lỗi chờ connection tăng.

Giả thuyết:
  Bản deploy tạo/đóng client theo request làm connection churn tăng.

Dự đoán:
  Chỉ instance mới có tốc độ tạo client/kết nối bất thường;
  rollback một nhóm nhỏ sẽ giảm chỉ số đó và lỗi tương ứng.

Kết luận:
  Chỉ ghi sau khi đối chiếu dự đoán với kết quả thực tế.
~~~

Một bảng điều tra:

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng có thể bác bỏ | Phép kiểm tra tiếp theo |
| --- | --- | --- | --- |
| Redis thực thi lệnh chậm | SLOWLOG/event khớp thời gian và lệnh | Client chờ rất lâu trước khi gửi, Redis không có tải tương ứng | Tách thời gian client và server |
| Mạng đến một shard lỗi | Timeout gắn endpoint đó từ cùng nguồn | Cùng đường đi hoạt động ổn định khi dùng cấu hình tương đương | Kiểm tra từ runtime ứng dụng |
| Secret mới chưa được nạp | Connection mới báo WRONGPASS sau rotation | Secret version đúng và đăng nhập mới thành công trên instance đó | Đối chiếu cơ chế refresh |
| Bộ nhớ gây từ chối ghi | OOM và metrics/config phù hợp | Lỗi thực là NOPERM hoặc keyspace khác | Lấy lỗi gốc và snapshot memory |
| Persistence lỗi vì lưu trữ | Log I/O/disk và trạng thái write tương ứng | File system tốt nhưng path/permission sai | Kiểm tra path và sự kiện storage |

Không coi “xảy ra sau deploy” là bằng chứng đủ để kết luận deploy gây lỗi. Tuy nhiên, khi tác động cao và rollback có rủi ro thấp theo thiết kế, mối liên hệ thời gian cùng dấu hiệu kỹ thuật có thể đủ để chọn rollback làm biện pháp phục hồi có kiểm chứng.

Cần ghi phần chưa biết. “Chưa xác định lỗi nằm ở mạng hay TLS” hữu ích hơn một kết luận chắc chắn không có bằng chứng.

## 10. Chọn hành động giảm tác động và phục hồi

Mỗi hành động cần mô tả phạm vi, kết quả mong đợi và điều kiện quay lại. Không chọn chỉ vì nó dễ thực hiện.

| Hành động | Khi có cơ sở cân nhắc | Điều cần xác minh |
| --- | --- | --- |
| Giảm tải/tạm dừng tác vụ nền | Tải không thiết yếu đang làm ảnh hưởng chức năng chính | Hàng chờ được bảo toàn, có cách chạy bù |
| Rollback một thay đổi ứng dụng | Bằng chứng tập trung ở bản mới và artifact cũ còn tương thích | Secret/schema/codec và dữ liệu đã ghi có tương thích không |
| Sửa cấu hình kết nối/secret/CA | Đã xác định cấu hình hiệu lực sai | Kết nối mới hoạt động bằng danh tính ứng dụng |
| Sửa mạng/endpoint | Đường cụ thể có bằng chứng lỗi | Cả client, peer và replication cần thiết đều đúng |
| Thay primary/failover | Có nguồn replica phù hợp và điều kiện topology | Vai trò, dữ liệu, client và mức dự phòng sau đó |
| Khôi phục bản sao lưu | Dữ liệu không còn đủ ở các bản sao hoạt động | Điểm phục hồi, TTL, mức mất dữ liệu và đối soát |
| Tái tạo cache | Cache có nguồn chuẩn và tải refill kiểm soát được | Không dồn tải làm hỏng nguồn chuẩn |

### Những hành động cần hiểu đúng tác dụng

- Restart có thể sửa một trạng thái tiến trình nhưng không sửa ACL, endpoint quảng bá hoặc thiếu quorum.
- Tăng timeout có thể giảm số lỗi timeout được quan sát nhưng tăng thời gian người dùng chờ và số request đang giữ tài nguyên.
- Tăng pool có thể tăng tải kết nối hoặc số lệnh đồng thời mà không giải quyết lệnh chậm.
- Xóa dữ liệu cache có thể tạo stampede; xóa nhầm dữ liệu điều phối có thể thay đổi nghiệp vụ.
- Tắt bảo vệ persistence hoặc coverage có thể làm một số lệnh chạy trở lại nhưng thay đổi hợp đồng an toàn/dịch vụ.
- Retry hàng loạt có thể làm hệ thống chậm thêm và nhân đôi tác dụng của lệnh có kết quả chưa rõ.

Khi nhiều nhóm cùng làm việc, ghi mỗi mutation trước/sau với mốc thời gian. Nếu thay đổi gây xấu hơn hoặc không tạo kết quả mong đợi trong phạm vi đã định, dừng và quay lại theo phương án; không tiếp tục cộng nhiều chỉnh sửa không liên quan.

## 11. Phục hồi dữ liệu khác phục hồi tiến trình

RDB lưu snapshot tại thời điểm, AOF ghi lịch sử thao tác phục vụ tái dựng; khả năng mất dữ liệu phụ thuộc cấu hình và trạng thái thực tế. Khởi động thành công từ một file chưa chứng minh file đó chứa điểm dữ liệu nghiệp vụ cần thiết. Xem [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

Một đường khôi phục dữ liệu cần có:

1. **Xác định nguồn.** Primary/replica còn lại, bộ RDB/AOF hay bản sao lưu nào và thuộc node/shard nào?
2. **Bảo toàn bản gốc.** Làm việc trên bản sao phục hồi để giữ cơ hội thử lại và đối chiếu.
3. **Khôi phục cách ly.** Chặn consumer/tác vụ tự động có thể tạo tác dụng nghiệp vụ trong khi kiểm tra.
4. **Kiểm tra dữ liệu.** Key mẫu, cấu trúc, TTL, checkpoint và đối soát với nguồn chuẩn.
5. **Đưa vào topology đích có chủ đích.** Không trộn role hoặc metadata của node khác một cách tùy tiện.
6. **Mở lại theo phạm vi.** Quan sát ghi/đọc, replication và tải sau phục hồi.

Không chạy công cụ sửa/truncate AOF trực tiếp lên bản duy nhất chỉ để Redis khởi động được. Phần dữ liệu bị loại bỏ cần được xem là một thay đổi điểm phục hồi, có bằng chứng và kế hoạch đối soát.

### TTL và trạng thái xử lý cần kiểm tra riêng

Một key không còn sau restore có thể đã hết hạn theo thời gian thực. Đừng mặc định đó là file hỏng. Ngược lại, key thiếu TTL sau một thao tác tái tạo sai có thể sống lâu hơn hợp đồng.

Với Streams, “message vẫn có” không đồng nghĩa tác dụng nghiệp vụ chưa xảy ra. Cần xem consumer group, pending và chiến lược xử lý lại. Với dedup key, mất bản ghi dedup có thể cho phép tác dụng phụ chạy lần nữa. Việc kiểm tra phải dựa vào hợp đồng của ứng dụng.

Với Cluster, có đủ slot không đồng nghĩa đã có đủ dữ liệu trên từng slot. Với replication, node được bầu làm primary không đồng nghĩa mọi ghi từng được xác nhận ở primary cũ đều đã đến đó.

## 12. Xác minh sau thay đổi bằng đường ứng dụng thực sự dùng

### 12.1. Kiểm tra theo lớp

| Lớp | Ví dụ tiêu chí |
| --- | --- |
| Kết nối | Đúng DNS/TCP/TLS/AUTH từ mạng ứng dụng |
| Quyền | Tài khoản ứng dụng thực hiện đúng lệnh và phạm vi key |
| Topology | Đường đến primary/shard/replica cần thiết hoạt động |
| Dữ liệu | Giá trị, kiểu dữ liệu và TTL khớp fixture/đối soát |
| Hiệu năng | Lỗi, latency, throughput và hàng chờ phù hợp tại tải quan sát |
| Dự phòng | Replication/catch-up và persistence đạt trạng thái dự kiến |
| Nghiệp vụ | Chức năng người dùng hoàn tất, không chỉ endpoint trả mã thành công |

Kiểm tra connection mới đặc biệt quan trọng sau rotate secret, CA hoặc failover. Connection sống từ trước có thể che cấu hình mới sai.

### 12.2. Fixture ghi cần phạm vi rõ

Nếu được phép có một kiểm tra ghi, dùng key riêng có ID duy nhất và TTL ngắn, không mượn key nghiệp vụ đang hoạt động:

~~~text
SET "ops:probe:{probe-unique-id}:value" "probe-unique-value" NX PX 60000
GET "ops:probe:{probe-unique-id}:value"
PTTL "ops:probe:{probe-unique-id}:value"
~~~

Chỉ tiếp tục đọc như một fixture vừa tạo khi SET trả OK; nếu NX không tạo key, chọn ID khác thay vì ghi đè. Đối chiếu giá trị riêng và TTL còn lại. TTL giúp tự dọn; tần suất probe phải đủ thấp và được tính vào tải.

Fixture chỉ xác minh đường đi và thao tác đó. Nếu tài khoản probe khác tài khoản ứng dụng, vẫn còn bước xác nhận ACL của ứng dụng. Nếu chỉ thử một slot, chưa xác nhận các shard khác.

Không thêm retry vô hạn cho probe rồi báo thành công khi cuối cùng có một lần đạt. Ghi cả các lần thất bại và thời gian hoàn tất để phản ánh chất lượng dịch vụ.

### 12.3. Quan sát sau mở traffic

Một canary thành công khi tải thấp chưa đủ cho toàn bộ workload. Mở lại theo nhóm hoặc tỷ lệ được thiết kế, theo dõi hàng chờ và nguồn dữ liệu chuẩn. Cache cold, reconnect và replication catch-up có thể tạo đợt tải riêng.

Chọn khoảng quan sát phù hợp với lỗi đã xảy ra. Lỗi sau idle cần bao phủ idle/reconnect; lỗi theo shard cần bao phủ shard; lỗi sau rotation cần dùng connection mới. Không dùng một mốc “chờ năm phút” chung để kết luận mọi loại sự cố đã hết.

## 13. Tình huống xuyên suốt: timeout sau deploy nhưng Redis không có lệnh chậm

### Diễn biến ban đầu

~~~text
04:00 UTC: triển khai bản Java mới cho một nhóm instance.
04:04 UTC: tỷ lệ timeout và thời gian chờ tài nguyên tăng.
04:06 UTC: Redis nhận nhiều kết nối mới; CPU/disk chưa có spike tương ứng.
04:07 UTC: SLOWLOG không có lệnh khớp thời gian chậm phía ứng dụng.
~~~

Không kết luận ngay “Redis tốt vì SLOWLOG rỗng”. Điều đã biết là chưa có bằng chứng thời gian thực thi lệnh giải thích toàn bộ triệu chứng.

### Bộ bằng chứng được lấy

- So sánh instance mới/cũ với cùng chức năng và tải tương đương.
- Snapshot tổng kết nối theo hai mốc và số kết nối đang mở.
- Trace phân tách chờ tài nguyên, tạo connection và chờ lệnh.
- Phiên bản cấu hình và vòng đời client trong bản mới.
- Log Redis/TLS và sự kiện mạng trong cùng khoảng thời gian.

Bằng chứng cho thấy instance mới tạo client/kết nối theo đường request thay vì dùng tài nguyên theo vòng đời ứng dụng như dự kiến. Cần chứng minh bằng code/config và metrics instance, không chỉ dựa vào counter tổng.

### Phục hồi và xác nhận

Nhóm rollback một phần bản mới theo quy trình tương thích. Kết quả mong đợi là tốc độ tạo client/kết nối và thời gian chờ của nhóm đó giảm, trong khi throughput phục hồi. Nếu chỉ lỗi giảm vì traffic bị cắt, chưa đạt mục tiêu.

Sau khi dự đoán được xác nhận, mở rộng rollback hoặc triển khai sửa vòng đời client theo phương án đã chọn. Xác minh connection mới, tải thực và hàng chờ, rồi giữ timeline làm bằng chứng.

### Kết luận phù hợp

~~~text
Đã xác nhận:
  Vòng đời client ở bản mới gây connection churn và chờ tài nguyên
  trong nhóm instance được kiểm tra.

Biện pháp phục hồi:
  Rollback về artifact còn tương thích.

Việc tiếp theo:
  Sửa vòng đời tài nguyên, thêm metrics và kiểm tra tải theo đường request.

Không suy rộng:
  SLOWLOG rỗng không chứng minh mọi loại latency Redis đều không có.
~~~

## 14. Hai tình huống cần chọn đường khác

### Ghi bị từ chối và lưu trữ gặp lỗi

Nếu lỗi ghi khớp log persistence/I/O và volume đầy hoặc path không ghi được, sửa quyền/path/capacity theo nguyên nhân rồi xác minh persistence. Chỉ tắt cơ chế từ chối ghi để cho request chạy tiếp có thể thay đổi rủi ro dữ liệu mà chưa giải quyết lưu trữ.

Cần bảo toàn RDB/AOF và bằng chứng lỗi trước khi dọn dẹp. Phân biệt file tạm không cần thiết với file dữ liệu hoặc manifest đang có hiệu lực; không xóa theo tên đoán trong lúc sự cố.

### Cluster không phục vụ một phần keyspace

Nếu lỗi tập trung theo slot hoặc CLUSTERDOWN, lấy topology từ các node liên quan và kiểm tra đường peer/client. Tăng timeout hoặc restart ứng dụng không tạo ra chủ slot, quorum hay bản sao dữ liệu.

Phục hồi cần dựa trên node/replica/backup thực sự còn lại. Sau đó kiểm tra dữ liệu theo shard, khả năng định tuyến từ ứng dụng và mức dự phòng, không dừng ở cluster_state hoặc PING.

## 15. Gói bàn giao sau sự cố

Một báo cáo ngắn nhưng kiểm chứng được nên gồm:

~~~text
1. Tác động:
   chức năng, phạm vi người dùng, khoảng thời gian, mức suy giảm.

2. Timeline:
   thay đổi, tín hiệu đầu tiên, các quyết định và mốc phục hồi.

3. Bằng chứng:
   nguồn, node/instance, thời điểm, phạm vi và giới hạn quan sát.

4. Nguyên nhân:
   điều đã xác nhận, yếu tố góp phần, phần còn chưa biết.

5. Biện pháp:
   thay đổi cụ thể, vì sao chọn, kết quả trước/sau.

6. Dữ liệu:
   điểm phục hồi, đối soát, mất dữ liệu đã biết hoặc chưa xác định.

7. Trạng thái hiện tại:
   dịch vụ, dữ liệu, dự phòng, cấu hình tạm và theo dõi còn lại.

8. Hành động tiếp theo:
   người phụ trách, tiêu chí hoàn thành và cách kiểm chứng.
~~~

Đường dẫn bằng chứng nên trỏ tới bản đã lưu theo quyền phù hợp, có manifest nguồn và thời điểm. Khi cần bảo đảm một artifact không đổi, có thể ghi hash của bản đã chốt; hash không thay thế việc biết nó được lấy từ đâu và chứa phạm vi nào.

Tránh một mục hành động chung như “cải thiện monitoring”. Viết cụ thể: thêm metric chờ pool cho từng instance, cảnh báo tốc độ tạo client bất thường, hoặc diễn tập mất một primary với replica ở domain khác. Mỗi việc phải có kết quả có thể quan sát.

Cấu hình tạm cần chủ sở hữu và điều kiện gỡ bỏ. Nếu hệ thống đang phục vụ nhưng còn thiếu replica hoặc chưa đối soát hết dữ liệu, bàn giao đúng trạng thái đó.

## 16. Thực hành xây một runbook dùng được

Chọn một ứng dụng lab với Redis thật và fixture riêng. Chuẩn bị baseline, log và một tình huống có thể đảo ngược, chẳng hạn cấu hình endpoint sai trên một instance thử nghiệm hoặc tạo chờ tài nguyên ở phía client.

Hoàn thành các đầu ra sau:

1. Mô tả chức năng và tiêu chí phục hồi.
2. Bộ bằng chứng tối thiểu có thời điểm và nguồn.
3. Hai giả thuyết, cùng một phép kiểm tra phân biệt chúng.
4. Một hành động phục hồi có điều kiện dừng/quay lại.
5. Kết quả xác minh bằng đường ứng dụng và fixture.
6. Báo cáo ngắn phân biệt sự kiện, suy luận và phần chưa biết.

Không cần tạo lỗi dữ liệu khó đảo ngược để thực hành quy trình. Giá trị của bài tập nằm ở việc dùng bằng chứng để chọn hành động và chứng minh kết quả.

Các câu hỏi tự kiểm tra:

- Vì sao restart xong hết lỗi chưa đủ kết luận đã xử lý nguyên nhân?
- SLOWLOG không có entry liên quan cho phép loại trừ và chưa loại trừ điều gì?
- Khi tính tốc độ từ INFO, bạn xử lý counter reset hoặc process restart thế nào?
- Vì sao PING bằng tài khoản ops chưa xác nhận chức năng ghi của ứng dụng?
- Khi nào fallback cache có thể làm nguồn dữ liệu chuẩn quá tải?
- Một timeout sau ghi khác lỗi xác thực trước khi gửi ở mức chắc chắn kết quả thế nào?
- Bạn cần bằng chứng gì để nói dữ liệu sau restore đầy đủ trong phạm vi đã kiểm tra?
- Báo cáo nên ghi gì nếu dịch vụ đã trở lại nhưng mức dự phòng còn giảm?

Phục hồi có chất lượng là một kết quả có thể giải thích: tác động đã giảm bằng thay đổi cụ thể, chức năng đã được xác minh trên đường dùng thực tế và giới hạn dữ liệu còn lại được ghi rõ. Quy trình thu thập bằng chứng giúp đạt kết quả đó mà không biến mỗi sự cố thành một chuỗi thử ngẫu nhiên.
