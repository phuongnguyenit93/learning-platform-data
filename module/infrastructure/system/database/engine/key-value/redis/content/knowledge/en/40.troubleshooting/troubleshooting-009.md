# Cluster mất slot, mất đa số hoặc ngắt mạng giữa các nút

Một Redis Cluster có đủ tiến trình đang chạy vẫn có thể không phục vụ được dữ liệu. Một số slot có thể chưa được gán; node giữ slot có thể bị lỗi; hoặc các primary không còn liên lạc được với đa số cần thiết. Nếu chỉ nhìn số container đang chạy hay một lần PING thành công, bạn sẽ bỏ qua những điều kiện quyết định khả năng phục vụ.

Bài này xây dựng cách phân loại sự cố, thu thập bằng chứng từ nhiều node và chọn đường khôi phục dựa trên topology cùng bản sao dữ liệu còn lại. Phạm vi là Redis Open Source Cluster. Với dịch vụ quản lý, cần dùng cơ chế vận hành và hỗ trợ của nền tảng tương ứng; không mặc định mọi lệnh quản trị của Redis Open Source đều được cung cấp.

Các tên node, dải slot, thời điểm và endpoint trong ví dụ là minh họa. Mục tiêu là biết vì sao một lựa chọn có thể khôi phục dịch vụ hoặc làm mất cơ hội khôi phục dữ liệu, thay vì học một chuỗi lệnh ép Cluster chuyển sang trạng thái xanh.

## 1. Ba tình trạng thường bị gọi chung là “mất slot”

| Tình trạng | Bản chất | Câu hỏi đầu tiên |
| --- | --- | --- |
| Slot chưa được gán | Topology không có chủ cho một dải slot | Trước đó slot thuộc node nào, metadata và dữ liệu còn ở đâu? |
| Slot có chủ nhưng chủ không phục vụ được | Ánh xạ tồn tại, node lỗi hoặc không tới được | Có replica đủ điều kiện và tới được để thay thế không? |
| Mất đa số primary | Không đủ liên lạc để duy trì hoạt động/election bình thường | Phân vùng nào còn những primary nào theo topology đã biết? |
| Chỉ ứng dụng không tới được node | Cluster có thể vẫn khỏe từ bên trong | Đường client đến advertised endpoint có hoạt động không? |
| Slot đang chuyển với trạng thái chưa hoàn tất | Có thay đổi nguồn/đích hoặc thao tác nhiều key tạm lỗi | Có reshard/migration đang diễn ra hay bị gián đoạn không? |

Ba dòng đầu có thể cùng tồn tại. Ví dụ, mất một vùng triển khai có thể làm mất quorum, đồng thời làm primary và replica của một shard cùng không truy cập được.

Phản hồi CLUSTERDOWN nói Cluster không thể phục vụ yêu cầu theo trạng thái hiện tại. Nó chưa chỉ ra duy nhất nguyên nhân là thiếu slot hay mất mạng. Xem [CLUSTERDOWN error](https://redis.io/docs/latest/develop/reference/errors/common/clusterdown/).

Cần tách hai kết quả:

- **Khôi phục khả năng định tuyến:** các slot có chủ, client biết đến đâu và kết nối được.
- **Khôi phục dữ liệu đúng:** dữ liệu, TTL và tác dụng nghiệp vụ còn đáp ứng yêu cầu.

Gán một slot vào node trống có thể thay đổi kết quả thứ nhất mà không khôi phục được kết quả thứ hai.

## 2. Quorum được tính theo primary, không theo tổng số máy

### 2.1. Ví dụ ba primary và ba replica

Giả sử topology ổn định trước sự cố:

~~~text
Primary A: slot 0–5460       Replica a
Primary B: slot 5461–10922   Replica b
Primary C: slot 10923–16383  Replica c
~~~

Với ba primary đang phục vụ slot trong topology đó, đa số là hai primary. Ba replica không được cộng thành ba phiếu primary bổ sung trong election thông thường. Vì vậy, “còn bốn trong sáu node” không tự chứng minh còn quorum.

Trong mô hình đơn giản có N primary phục vụ slot, ngưỡng đa số là:

~~~text
majority = floor(N / 2) + 1
~~~

N được hiểu theo topology Cluster có hiệu lực, không phải số primary mà một máy chẩn đoán tình cờ ping được. Không tự giảm mẫu số khi mất mạng để kết luận phần còn lại đã đủ đa số.

Redis Cluster có khả năng tiếp tục sau một số lỗi khi còn đa số primary và có replica phù hợp thay cho các primary không tới được. Khả năng đó không đồng nghĩa chịu được mọi cách chia cắt mạng. Xem [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).

### 2.2. Những tình huống suy ra từ mô hình

| Sự cố | Các node còn lại thấy được nhau | Điều có thể xảy ra |
| --- | --- | --- |
| A ngừng, a còn tới được từ B và C | B, C và a có đường liên lạc cần thiết | a có thể được bầu thay A nếu đủ điều kiện |
| A và a cùng mất | B, C, b, c | Còn đa số nhưng không còn bản sao truy cập được cho shard A |
| A và B mất, chỉ C cùng các replica còn liên lạc | C, a, b, c | Nhiều tiến trình còn sống nhưng thiếu đa số primary cho election thông thường |
| A và a ở một phía, B/C/b/c ở phía kia | Hai nhóm tách biệt | Phía B/C có đa số nhưng chưa có replica A ở cùng phía để khôi phục shard A |
| Mỗi primary bị tách vào một nhóm riêng | Các nhóm không liên lạc đủ | Không nhóm nào có đa số trong topology ba primary |

Đây là các suy luận trong topology minh họa, chưa xét mọi cấu hình hay diễn biến election. Điều kiện replica, thông tin mà các node biết, timeout, role mới và dữ liệu đã đồng bộ đều cần kiểm tra thực tế.

Một replica ở cùng failure domain với primary bảo vệ được một số lỗi tiến trình nhưng không bảo vệ được việc mất toàn bộ domain đó. Cách đặt replica quan trọng ngang số lượng replica.

## 3. PFAIL, FAIL và khoảng thời gian chuyển tiếp

Redis Cluster phân biệt nghi ngờ lỗi cục bộ PFAIL và trạng thái FAIL được xác nhận qua cơ chế báo lỗi giữa các node. Thông tin được lan truyền theo thời gian; hai node có thể chưa có cùng góc nhìn ngay tại một thời điểm.

Primary không còn liên lạc được với đa số trong khoảng thời gian theo cơ chế node timeout sẽ ngừng chấp nhận ghi. Khi có failover ở phía đa số, primary cũ phải hội tụ về topology mới lúc mạng hồi phục. Xem phần failure detection và availability trong [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Vì vậy, không coi các quan sát sau là mâu thuẫn tự động:

~~~text
T0:       một client vẫn gửi ghi tới primary cũ được
T0 + Δ1:  node khác bắt đầu đánh dấu nghi ngờ lỗi
T0 + Δ2:  phía thiểu số từ chối ghi
T0 + Δ3:  replica ở phía đa số được bầu, nếu đủ điều kiện
T0 + Δ4:  client cập nhật topology và đổi kết nối
~~~

Các Δ không phải hằng số cố định và không phải SLA. Độ trễ mạng, tải, thời điểm phát hiện, election, đồng bộ và hành vi client đều ảnh hưởng thời gian quan sát được.

Giảm timeout để “failover nhanh hơn” có thể làm Cluster nhạy hơn với nghẽn hoặc pause ngắn. Tăng timeout để “hết cảnh báo” có thể kéo dài gián đoạn. Chỉ điều chỉnh sau khi đã hiểu phân bố độ trễ, yêu cầu RTO và nguyên nhân sự cố; không dùng timeout thay cho việc sửa mạng.

Đọc log chuyển trạng thái cùng timeline triển khai, host restart, policy mạng và tài nguyên hệ thống. Một node bị CPU starvation hoặc pause dài có thể trông như không liên lạc được. Ngược lại, Java client bị GC pause không tự chứng minh các node Redis mất liên lạc với nhau.

## 4. Đọc CLUSTER INFO mà không đánh đồng các bộ đếm

Thực hiện các lệnh đọc bằng tài khoản chẩn đoán có quyền phù hợp:

~~~text
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO replication
INFO persistence
~~~

CLUSTER SHARDS có từ Redis 7.0; môi trường cũ có thể cần CLUSTER SLOTS. Nếu một lệnh bị ACL từ chối, ghi lại giới hạn quan sát, không diễn giải nó thành lỗi quorum.

Những trường quan trọng trong CLUSTER INFO:

| Trường | Ý nghĩa khi phân loại |
| --- | --- |
| cluster_state | Node được hỏi coi Cluster có phục vụ được theo điều kiện hiện tại không |
| cluster_slots_assigned | Số slot đã có ánh xạ đến node |
| cluster_slots_ok | Số slot gắn với node không bị đánh dấu FAIL/PFAIL |
| cluster_slots_pfail | Số slot liên quan node ở trạng thái nghi ngờ lỗi |
| cluster_slots_fail | Số slot liên quan node ở trạng thái FAIL |
| cluster_known_nodes | Tổng node đã biết, gồm cả node có thể chưa hoàn tất tham gia |
| cluster_size | Số primary phục vụ ít nhất một slot |

CLUSTER INFO phản ánh góc nhìn của node đang hỏi. Số slot assigned bằng 16.384 chưa chứng minh các chủ slot còn sống, còn quorum hay ứng dụng tới được chúng. Xem [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/).

### Ba mẫu để luyện đọc

~~~text
Mẫu A:
cluster_slots_assigned < 16384
=> Có slot chưa được gán trong góc nhìn đang đọc.

Mẫu B:
cluster_slots_assigned = 16384
cluster_slots_fail > 0
=> Có ánh xạ nhưng một phần chủ slot bị đánh dấu FAIL.

Mẫu C:
cluster_state = fail
cluster_slots_assigned = 16384
=> Không thể kết luận "không thiếu gì";
   còn phải kiểm tra trạng thái node, quorum và chính sách coverage.
~~~

Các mẫu chỉ hướng dẫn suy luận, không thay thế toàn bộ output và log. Đặc biệt, không dùng cluster_known_nodes làm mẫu số quorum: nó chứa replica và có thể chứa node chưa hoạt động đúng.

Khi nghi partition, lấy snapshot từ ít nhất các phía còn truy cập được. Ghi thời điểm UTC, endpoint được hỏi và node ID. Các output cách nhau nhiều phút có thể mô tả hai topology khác nhau.

## 5. Dùng topology và replication để tìm bản sao còn lại

### 5.1. CLUSTER NODES: ai biết ai, role nào, giữ slot nào?

Đọc node ID, địa chỉ, role/flags, quan hệ replica, config epoch, trạng thái link và danh sách slot. Các entry đặc biệt có thể thể hiện slot importing/migrating. Cổng sau ký hiệu @ trong địa chỉ là thông tin bus, không phải mặc định cổng gửi GET/SET. Xem [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/).

Ghi chép theo ID thay vì chỉ hostname. Một hostname/IP có thể đã trỏ tới container mới, còn node ID khác cho thấy danh tính Cluster đã thay đổi. Ngược lại, một node ID có thể giữ nguyên dù địa chỉ thay đổi.

Ví dụ bảng điều tra:

| Node ID | Vai trò trước lỗi | Slot | Replica liên quan | Truy cập từ đâu? |
| --- | --- | --- | --- | --- |
| id-A | Primary A | 0–5460 | id-a | Chỉ mạng vùng 1 |
| id-a | Replica A | Theo A | id-A | Vùng 2 và ứng dụng tới được |
| id-B | Primary B | 5461–10922 | id-b | Vùng 2 |
| id-C | Primary C | 10923–16383 | id-c | Vùng 3 |

Bảng là công cụ vận hành, không phải topology thay thế cho Redis. Sau election, phải cập nhật role theo quan sát mới, không tiếp tục gọi id-a là replica chỉ vì tên cũ của nó.

### 5.2. CLUSTER SHARDS: dải slot và node của từng shard

CLUSTER SHARDS trả các dải slot cùng danh sách node, role, endpoint, cổng và trạng thái sức khỏe tương ứng. Dùng nó để xác định shard bị ảnh hưởng và địa chỉ mà client được hướng tới. Xem [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/).

Một snapshot cho thấy shard có primary và replica không chứng minh cả hai đường mạng từ mọi nơi đều tốt. Đối chiếu với log và phép kiểm tra từ đúng nguồn.

Nếu một dải slot không xuất hiện, tìm bằng chứng topology trước sự cố từ hệ thống giám sát hoặc bản lưu vận hành đã có. Không đoán chủ cũ chỉ dựa vào tên node hay chia đều dải số.

### 5.3. INFO replication: bản sao có liên lạc và có dữ liệu nào?

Đọc role, primary liên quan, trạng thái link replication, sync đang diễn ra và replication offset trong ngữ cảnh của đúng lịch sử replication. Không so sánh offset thô giữa hai shard độc lập để chọn “node mới nhất toàn Cluster”.

INFO persistence giúp biết tình trạng nạp dữ liệu và các thông tin liên quan RDB/AOF. Trường và phần output có thể thay đổi theo phiên bản; xem [INFO](https://redis.io/docs/latest/commands/info/).

Redis dùng replication bất đồng bộ theo mặc định. Replica có thể chưa nhận mọi ghi mà primary đã trả thành công. Bản sao đang tồn tại không tự bảo đảm RPO bằng không. Xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Khi cần chọn nguồn khôi phục, kết hợp quan hệ replication, ID lịch sử, offset có ý nghĩa so sánh, thời điểm mất liên lạc, trạng thái persistence và bằng chứng nghiệp vụ. Một key marker riêng chỉ cho biết marker đó còn, không đại diện tuyệt đối cho mọi ghi đồng thời.

## 6. Ngắt mạng giữa node khác ngắt mạng từ client

Có ít nhất ba loại đường đi cần kiểm tra:

~~~mermaid
flowchart LR
    APP[Ứng dụng Java] -->|Redis command và TLS nếu có| A[Node A]
    APP -->|Redis command và TLS nếu có| B[Node B]
    A <-->|Cluster bus| B
    R[Replica của A] -->|Replication qua endpoint dữ liệu| A
    A -->|Kết nối phục vụ migration khi cần| B
~~~

### 6.1. Ma trận kiểm tra

| Nguồn | Đích | Cần đối chiếu |
| --- | --- | --- |
| Ứng dụng | Mọi endpoint node mà client cần dùng | DNS, TCP, TLS, AUTH, địa chỉ quảng bá |
| Node Redis | Cluster bus của các peer cần liên lạc | Route, policy, cổng bus, TLS Cluster nếu dùng |
| Replica | Primary của nó | Cổng/chế độ TLS, thông tin xác thực replication, trạng thái sync |
| Node nguồn migration | Node đích | Kết nối command phục vụ chuyển dữ liệu và trạng thái migration |

Cluster bus là giao thức giữa node, không phải cổng cho lệnh ứng dụng. Bus port thường có mặc định dựa trên command port cộng 10.000 nhưng có thể cấu hình riêng. Không suy cổng thực tế chỉ từ mặc định; kiểm tra cấu hình và output hiện tại.

Một phép Test-NetConnection từ laptop không kiểm tra được luồng A đến B trên mạng node. Ngược lại, các node có thể hội tụ hoàn toàn nhưng ứng dụng bị chặn trên một shard. Hai tình huống cần người chịu trách nhiệm mạng và endpoint khác nhau.

### 6.2. CLUSTER LINKS hỗ trợ quan sát liên kết peer

Từ Redis 7.0, CLUSTER LINKS cung cấp các TCP link tới/từ peer, với node ID, direction, thời điểm tạo và bộ đệm gửi. Nó giúp tìm dấu hiệu link liên tục bị tạo lại hoặc buffer tăng. Xem [CLUSTER LINKS](https://redis.io/docs/latest/commands/cluster-links/).

Có một entry link không tự chứng minh heartbeat đang đi lại bình thường; đặc biệt, thời điểm tạo một link outbound không đồng nghĩa thời điểm kết nối đã thiết lập thành công. Đối chiếu trạng thái node và log hai đầu.

Nếu lỗi chỉ xảy ra một chiều hoặc ở một nhóm host, kiểm tra policy áp dụng theo nguồn, route bất đối xứng và sự thay đổi IP. Không kết luận “mạng tốt” chỉ vì một chiều TCP từ máy quản trị thành công.

### 6.3. Những thay đổi hay cần đối chiếu

- Rollout firewall/security group/network policy làm node không tới được bus port của peer.
- Pod hoặc máy ảo thay địa chỉ nhưng advertised endpoint còn chỉ địa chỉ cũ.
- NAT/port mapping không phù hợp với thông tin Cluster quảng bá.
- Chứng thư/CA hoặc cấu hình TLS giữa node thay đổi không đồng đều.
- Secret replication khác giữa primary và replica.
- Tài nguyên host hoặc giới hạn mạng khiến link bị ngắt liên tục.

Đây là các giả thuyết để kiểm chứng bằng thời điểm và đường lỗi cụ thể. Không đổi tất cả cùng lúc vì sẽ mất khả năng xác định thay đổi nào thực sự giải quyết vấn đề.

## 7. Full coverage và đọc khi down không thay thế quorum

Hai chính sách cần hiểu theo đúng mục tiêu:

| Chính sách | Điều nó có thể cho phép | Điều nó không tạo ra |
| --- | --- | --- |
| cluster-require-full-coverage = no | Các phần còn được phục vụ có thể tiếp tục khi một phần keyspace không được bao phủ, nếu điều kiện khác vẫn thỏa | Quorum mới, bản sao dữ liệu của slot mất hoặc toàn bộ nghiệp vụ thành công |
| cluster-allow-reads-when-down = yes | Có thể phục vụ đọc theo quyền sở hữu slot mà node đang tin trong trạng thái down | Ghi bình thường, dữ liệu mới nhất hoặc topology đã hội tụ |

Ý nghĩa và mặc định cần đối chiếu phiên bản đang dùng. Các mô tả trên có trong [redis.conf chính thức của Redis 7.4](https://raw.githubusercontent.com/redis/redis/7.4/redis.conf).

Nếu hệ thống dùng Redis làm cache cho dữ liệu có nguồn chuẩn khác, phục vụ một phần có thể là lựa chọn kiến trúc đã được thiết kế. Nếu Redis đang giữ trạng thái hạn mức, khóa phối hợp hoặc trạng thái xử lý duy nhất, dữ liệu cũ hay thiếu một shard có thể làm nghiệp vụ sai.

Tắt full coverage không phải cách sửa thông báo mất đa số. Ngay cả khi một số truy vấn đọc được nhờ chính sách riêng, phải mô tả đó là chế độ suy giảm với giới hạn dữ liệu, không gọi Cluster đã khôi phục đầy đủ.

Các chính sách này nên được quyết định và thử nghiệm trước sự cố. Trong lúc sự cố, người xử lý cần biết hệ thống hiện cấu hình gì và kết quả nghiệp vụ nào còn chấp nhận được.

## 8. Quy trình ứng phó: bảo toàn khả năng khôi phục rồi mới sửa topology

### Bước 1: xác định tác động nghiệp vụ

Xác định Redis đang giữ cache có thể tái tạo hay dữ liệu/trạng thái cần bảo toàn. Ghi các chức năng đang lỗi, loại lệnh và shard/slot nếu xác định được.

Với cache, fallback có thể làm tải dồn sang cơ sở dữ liệu. Với dữ liệu điều phối, fallback tùy tiện có thể cho phép thực hiện tác dụng phụ lặp lại. Chế độ suy giảm phải theo hợp đồng của ứng dụng.

### Bước 2: dừng các thay đổi đang làm mất bằng chứng

Tạm ngưng reshard, rollout hoặc automation sửa chữa có khả năng đổi topology trong khi thu thập sự cố, theo cơ chế vận hành của hệ thống. Giữ lại log và trạng thái các node còn truy cập được.

Không đồng loạt restart mọi node như phép thử đầu tiên. Nếu dữ liệu chỉ ở bộ nhớ hoặc persistence chưa cập nhật, hành động đó có thể làm biến một lỗi liên lạc thành mất bản sao dữ liệu. Cũng không xóa file metadata Cluster để node “quên lỗi” khi chưa hiểu danh tính và slot của nó.

### Bước 3: chụp trạng thái nhiều phía

Thu thập:

~~~text
- Thời điểm UTC và nguồn thực hiện kiểm tra
- Endpoint, node ID, role
- CLUSTER INFO
- CLUSTER NODES
- CLUSTER SHARDS hoặc CLUSTER SLOTS theo phiên bản
- CLUSTER LINKS nếu được hỗ trợ
- INFO replication, INFO persistence
- Log chuyển PFAIL/FAIL, election, sync và TLS
- Timeline triển khai, lỗi hạ tầng và cảnh báo tài nguyên
~~~

Dùng tài khoản được cấp quyền; không đưa mật khẩu, private key hoặc payload nghiệp vụ vào hồ sơ chia sẻ. Việc quan sát có thể thực hiện được dù một số lệnh dữ liệu bị từ chối, nhưng mức hỗ trợ còn tùy trạng thái và nền tảng.

### Bước 4: vẽ topology trước và sau

Đánh dấu primary đang phục vụ slot, replica tương ứng, domain triển khai và đường liên lạc. Chỉ ra phía nào còn đa số, shard nào có bản sao truy cập được và shard nào chưa tìm được dữ liệu.

~~~text
Kết luận chưa đủ:
"Còn 4/6 node nên Cluster phải chạy."

Kết luận có thể kiểm tra:
"B/C còn liên lạc, là 2/3 primary trong topology trước lỗi.
Replica a ở cùng phía và đang có dữ liệu của A.
Cần kiểm tra điều kiện election, log và vai trò sau failover."
~~~

### Bước 5: ưu tiên khôi phục đường mạng hoặc node gốc khi phù hợp

Nếu bản sao và metadata vẫn còn, sửa mạng/endpoint/secret/TLS hoặc đưa node hợp lệ trở lại có thể cho Cluster hội tụ mà không gán lại slot bằng tay. Quan sát vai trò và epoch sau khi liên lạc hồi phục.

Không mặc định primary cũ phải trở lại làm primary. Nếu đã có primary mới được bầu, node cũ phải tuân theo topology hiện tại. Đưa client quay về node cũ chỉ vì nó có dữ liệu “trông đầy hơn” có thể tạo thêm lịch sử ghi cần đối chiếu.

### Bước 6: nếu cần khôi phục dữ liệu, chọn nguồn có chủ đích

Khi primary và mọi replica của một shard đều mất, không có bầu cử nào tự tái tạo byte dữ liệu. Tìm RDB/AOF, bản sao lưu hoặc nguồn nghiệp vụ có thể tái dựng.

Khôi phục vào môi trường cách ly để kiểm tra tính đọc được, key, TTL và dữ liệu đại diện. Bản sao từng shard ở các thời điểm khác nhau chưa chắc tạo một ảnh chụp nhất quán cho nghiệp vụ xuyên shard. Ghi rõ điểm phục hồi, khoảng dữ liệu có thể mất và cách đối soát.

Sau đó mới thực hiện kế hoạch đưa dữ liệu và quyền sở hữu slot vào topology đích. Tách thao tác khôi phục dữ liệu khỏi việc làm đẹp bộ đếm coverage.

### Bước 7: xác minh và tăng tải có kiểm soát

Xác minh cả topology lẫn dữ liệu trước khi mở lại đầy đủ traffic. Theo dõi catch-up replication, lỗi client và tải do reconnect/cache miss. Nếu cần rollout từng phần, chọn phạm vi có thể quan sát và quay lại theo quy trình hệ thống.

## 9. Các công cụ sửa topology không phải phép đọc kiểm tra

Cần phân biệt rõ quan sát và mutation:

| Nhóm | Ví dụ | Điều cần biết |
| --- | --- | --- |
| Quan sát | CLUSTER INFO/NODES/SHARDS/LINKS, INFO replication | Thu thập bằng chứng theo quyền và phiên bản |
| Đổi slot/topology | ADDSLOTS/SETSLOT, MEET/FORGET, công cụ cluster fix | Có thể thay ai phục vụ dữ liệu và cách các node hiểu nhau |
| Đổi vai trò | CLUSTER FAILOVER với các chế độ tương ứng | Có điều kiện khác nhau về primary cũ và quorum |
| Reset/rebuild | CLUSTER RESET, thay file metadata, dựng cluster mới | Có thể làm mất danh tính/topology và làm phức tạp khôi phục |

Không chạy redis-cli --cluster fix như một lệnh kiểm tra vô hại. Nó là công cụ sửa chữa; cần biết nó sẽ đề xuất hoặc thực hiện thay đổi nào, dữ liệu của dải slot đang ở đâu và tiêu chí xác nhận sau đó.

### FORCE khác TAKEOVER

CLUSTER FAILOVER thường có phối hợp với primary hiện tại. FORCE bỏ bước phối hợp với primary cũ nhưng vẫn cần đa số primary để ủy quyền. TAKEOVER còn bỏ qua sự ủy quyền đó, nên thuộc đường khôi phục đặc biệt khi đã kiểm soát các phía và chấp nhận hệ quả dữ liệu.

Một phản hồi OK khi yêu cầu failover không tự chứng minh failover đã hoàn tất. Cần đọc role và topology sau đó. Xem [CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/).

Không dùng TAKEOVER chỉ vì “FORCE không chạy do mất quorum” mà chưa xác định lịch sử dữ liệu sẽ được chọn và cách cô lập phía còn lại. Khi có hai phía cùng chấp nhận ghi, việc nối mạng trở lại không đồng nghĩa Redis tự hợp nhất tác dụng nghiệp vụ.

## 10. Ghi đã được xác nhận có thể vẫn mất sau failover

Một client nhận thành công từ primary có thể đang quan sát kết quả trước khi replica nhận đủ thay đổi. Nếu primary đó mất và replica khác trở thành primary, phần ghi chưa được truyền có thể không còn trong lịch sử được phục vụ.

Điều này đặc biệt quan trọng trong partition: một phía có thể chấp nhận ghi trong cửa sổ trước khi từ chối, trong khi phía khác sau đó bầu primary mới. Không diễn giải việc Cluster hội tụ thành việc mọi ghi của mọi phía đã được giữ lại.

WAIT có thể yêu cầu chờ một số replica xác nhận các ghi trước trên cùng kết nối, nhưng không biến Redis thành hệ thống nhất quán mạnh hoặc loại bỏ mọi nguy cơ mất dữ liệu. Phải kiểm tra số replica thực sự xác nhận và hiểu tương tác với client Cluster. Xem [WAIT](https://redis.io/docs/latest/commands/wait/).

Với nghiệp vụ quan trọng, thiết kế khả năng đối soát theo ID và nguồn chuẩn. Ví dụ, thao tác trừ hạn mức có thể cần một ledger bền ở hệ thống có hợp đồng phù hợp; một counter Redis khôi phục được chưa chứng minh lịch sử trừ hạn mức đầy đủ.

Khi báo cáo RPO, phân biệt:

- Ghi nào được ứng dụng xác nhận.
- Ghi nào có bằng chứng ở replica hoặc persistence được khôi phục.
- Ghi nào được đối soát từ nguồn chuẩn.
- Phần chưa thể xác định.

Không công bố “không mất dữ liệu” chỉ từ cluster_state:ok hoặc vài key kiểm tra.

## 11. Ứng dụng Java nên ứng xử thế nào trong sự cố?

### 11.1. Phân loại lỗi thay vì retry vô hạn

| Hiện tượng phía client | Hành vi cần thiết |
| --- | --- |
| Redirect trong thay đổi topology | Để Cluster client xử lý theo giới hạn, cập nhật topology |
| CLUSTERDOWN | Ghi nhận phụ thuộc không sẵn sàng; retry theo deadline nếu phù hợp |
| Timeout kết nối đến node mới | Ghi endpoint đích và phân biệt với timeout lệnh |
| Timeout sau ghi có thể đã gửi | Trạng thái kết quả chưa rõ; tránh giả định lệnh chưa chạy |
| Dồn hàng chờ hoặc pool cạn | Giới hạn tải đang chờ và bảo vệ tài nguyên ứng dụng |

Tăng command timeout không tạo quorum. Tạo client mới cho mọi request khi Cluster lỗi cũng có thể tăng số kết nối và truy vấn topology. Client nên có vòng đời rõ, refresh đúng mô hình và telemetry theo endpoint/node khi có thể.

Retry cần giới hạn tổng thời gian, số lần và tải đồng thời. Nếu retry lệnh có tác dụng phụ, hợp đồng lũy đẳng phải được thiết kế với phạm vi lỗi thực tế. Một key dedup chỉ nằm trong shard vừa mất dữ liệu không tự bảo đảm lũy đẳng sau disaster recovery.

### 11.2. Health check cần phản ánh đường phục vụ

PING tới seed có thể vẫn trả lời trong lúc thao tác trên slot nghiệp vụ bị từ chối hoặc node đích không tới được. Readiness của ứng dụng nên dựa trên các điều kiện cần cho chức năng mà nó sắp nhận, với tần suất thăm dò hợp lý.

Liveness của tiến trình và readiness phụ thuộc là hai mục đích khác nhau. Nếu mỗi lần Redis tạm down đều làm toàn bộ ứng dụng restart, việc restart có thể tạo thêm reconnect mà không giải quyết nguyên nhân.

Với cache, cần giới hạn fallback để không đánh sập nguồn dữ liệu chuẩn. Với khóa phối hợp, session hoặc xử lý message, phải quyết định rõ khi phụ thuộc không sẵn sàng thì chức năng nào dừng hoặc suy giảm. Không dùng một chiến lược “bỏ qua Redis” chung cho mọi loại dữ liệu.

### 11.3. Theo dõi theo slot/shard và thời gian

Các chỉ số hữu ích gồm tỷ lệ lỗi theo loại, endpoint thất bại, thời gian reconnect/refresh, số request đang chờ và tỷ lệ fallback. Tránh dùng toàn bộ key làm nhãn metric vì vừa có thể nhạy cảm vừa tạo cardinality lớn.

Đặt cùng timeline với sự kiện node và mạng. Khi tỷ lệ lỗi giảm, vẫn kiểm tra liệu ứng dụng đã thực sự phục hồi hay chỉ giảm traffic, trả fallback hoặc bỏ qua một chức năng.

## 12. Ba ca sự cố và cách kết luận

### Ca A: mất một primary, replica nằm ở phía còn quorum

A mất mạng. B/C còn liên lạc; replica a ở phía B/C. Cần theo dõi phát hiện lỗi, election và việc a trở thành primary, sau đó client học topology mới.

Nếu kết quả này thành công, báo cáo cần chỉ rõ thời gian gián đoạn đo được và phạm vi dữ liệu đã xác minh. Không suy rằng mọi kiểu mất một vùng đều sẽ cho kết quả như vậy: vị trí replica quyết định điều kiện.

### Ca B: còn đa số nhưng mất cả primary lẫn replica của một shard

A và a nằm cùng domain và cùng mất. B/C còn quorum nhưng không có bản sao A truy cập được. Với full coverage, thiếu khả năng phục vụ shard A có thể làm toàn Cluster từ chối theo chính sách.

Đường khôi phục là đưa bản sao A trở lại hoặc phục hồi dữ liệu từ nguồn phù hợp. Tạo node trống và gán dải A vào đó chỉ làm thay đổi quyền sở hữu, không chứng minh dữ liệu của A đã được phục hồi.

### Ca C: tất cả container Running nhưng bus port bị chặn

Sau rollout policy, command port vẫn mở với ứng dụng nhưng liên lạc bus giữa một số node bị ngắt. PING thành công khiến nhóm ứng dụng ban đầu cho rằng Redis khỏe, trong khi PFAIL/FAIL và CLUSTERDOWN xuất hiện.

Đối chiếu CLUSTER LINKS, CLUSTER NODES và log từ hai đầu với ma trận policy. Sửa đúng luồng mạng, quan sát topology hội tụ, rồi kiểm tra key fixture trên các shard. Trạng thái container chỉ chứng minh tiến trình còn tồn tại, không chứng minh điều kiện hoạt động của Cluster.

## 13. Tiêu chí xác nhận khôi phục

Chỉ coi sự cố đã được xử lý trong phạm vi xác minh khi có bằng chứng cho các lớp sau:

| Lớp | Bằng chứng cần có |
| --- | --- |
| Topology | Dải slot được gán đúng, primary/replica và node ID phù hợp |
| Liên lạc | Các đường peer/replication cần thiết ổn định |
| Client | Ứng dụng tới được endpoint thực, xử lý topology mới |
| Dữ liệu | Fixture/đối soát nghiệp vụ, TTL và điểm phục hồi được kiểm tra |
| Dự phòng | Replica đã đồng bộ hoặc khoảng thiếu bảo vệ được ghi rõ |
| Tải | Không còn hàng chờ, retry hoặc fallback tăng mất kiểm soát |

Có thể hệ thống đã phục vụ trở lại nhưng chưa có đủ replica như trước. Ghi đó là khôi phục dịch vụ với mức dự phòng giảm, kèm việc còn lại; không gộp hai trạng thái.

Một mẫu báo cáo:

~~~text
Nguyên nhân: policy mạng mới chặn bus giữa các vùng.
Tác động: các node mất liên lạc; Cluster từ chối một phần/thời gian đã đo.
Thay đổi: sửa policy theo luồng node-to-node được thiết kế.
Xác nhận: topology hội tụ từ các node được kiểm tra;
          đọc/ghi fixture theo shard hoạt động từ mạng ứng dụng;
          replication ổn định.
Dữ liệu: đã/ chưa đối soát khoảng ghi trong cửa sổ partition.
Giới hạn: các phép thử và khoảng quan sát cụ thể.
~~~

## 14. Thực hành và câu hỏi tự kiểm tra

Trong lab có kế hoạch rõ, dùng dữ liệu fixture, thời hạn thử và cách khôi phục đã định trước. Có thể mô phỏng từng lỗi độc lập để hiểu bằng chứng mà nó tạo ra:

1. Ngừng một primary nhưng giữ replica của nó ở phía có quorum.
2. Làm cả primary và replica của một shard không truy cập được.
3. Chặn đường client đến một shard trong khi đường giữa các node vẫn tốt.
4. Chặn một nhóm đường bus giữa node, rồi so sánh với tình huống số 3.
5. Theo dõi kết quả ứng dụng, trạng thái node và timeline thay vì chỉ số container.

Không cần cố ép TAKEOVER hoặc xóa metadata để hoàn thành bài thực hành. Mục tiêu là nhận ra điều kiện nào thiếu và chọn đúng đường phục hồi.

Tự trả lời:

- Vì sao bốn node sống trong Cluster ba primary/ba replica chưa đủ kết luận còn quorum?
- cluster_slots_assigned bằng 16.384 có loại trừ mất slot phục vụ hoặc mất đa số không?
- Làm thế nào phân biệt ứng dụng không tới node với các node không tới nhau?
- Vì sao tắt full coverage không tái tạo dữ liệu của shard đã mất?
- FORCE và TAKEOVER khác nhau ở điều kiện ủy quyền nào?
- Sau partition, tại sao không nên ép client quay về primary cũ chỉ vì nó còn dữ liệu?
- Bằng chứng nào cần có trước khi nói “không mất dữ liệu”?
- RTO khôi phục phục vụ khác thời gian khôi phục đầy đủ dự phòng như thế nào?

Một Cluster phục vụ đúng cần đồng thời có topology phù hợp, liên lạc cần thiết, bản sao dữ liệu và client đi đúng đường. Khi một điều kiện mất đi, cách khôi phục phải giải quyết điều kiện đó và giữ được khả năng chứng minh dữ liệu sau sự cố.
