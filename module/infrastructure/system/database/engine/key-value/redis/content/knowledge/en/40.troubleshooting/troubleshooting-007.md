# MOVED, ASK, CROSSSLOT và cấu hình Cluster sai

Redis Cluster phân phối dữ liệu theo hash slot. Một ứng dụng có thể mở TCP thành công, xác thực thành công và nhận PONG từ seed nhưng vẫn thất bại khi đọc khóa nằm trên shard khác. Vì vậy, chẩn đoán Cluster cần xét cả giao thức định tuyến, vị trí của khóa và địa chỉ mà các node quảng bá.

Ba thông điệp trong tiêu đề không có cùng ý nghĩa. MOVED chỉ ra node đang phục vụ slot; ASK yêu cầu chuyển một lần trong giai đoạn di chuyển slot; CROSSSLOT từ chối yêu cầu có các khóa không cùng slot. Retry giống nhau cho cả ba sẽ che nguyên nhân và có thể làm tăng tải.

Bài này tập trung vào Redis Open Source Cluster và các client dùng giao thức Cluster tương ứng. Redis Software, proxy hoặc dịch vụ quản lý có thể bổ sung khả năng khác, nên cần đối chiếu sản phẩm, phiên bản và chế độ endpoint thực tế. Các tên miền, cổng, tài khoản và khoảng thời gian trong ví dụ đều là minh họa.

## 1. Bản đồ nhanh: thông điệp nào cần hành động nào?

| Thông điệp | Vấn đề trực tiếp | Hướng xử lý |
| --- | --- | --- |
| `MOVED <slot> <host>:<port>` | Gửi đến node không phục vụ slot đó | Theo chuyển hướng và cập nhật hiểu biết về topology |
| `ASK <slot> <host>:<port>` | Cần thử một lần ở node nhận slot đang di chuyển | Gửi ASKING rồi lệnh trên cùng kết nối đến node đích |
| `CROSSSLOT ...` | Yêu cầu nhiều khóa không thỏa điều kiện cùng slot | Sửa nhóm khóa, hash tag hoặc hợp đồng thao tác |
| `TRYAGAIN ...` | Một số thao tác chưa phục vụ được trong trạng thái chuyển tiếp | Kiểm tra tình trạng migration và retry có giới hạn |
| `CLUSTERDOWN ...` | Cluster không phục vụ được yêu cầu theo trạng thái hiện tại | Kiểm tra slot coverage, node và liên lạc giữa các node |
| Timeout sau một lần redirect | Không hoàn tất được đường đi đến node đích | Kiểm tra endpoint, mạng, TLS, AUTH và deadline |

Redis phân loại các lỗi này trong [tài liệu lỗi server](https://redis.io/docs/latest/develop/reference/errors/all/redis/). Bảng là điểm bắt đầu điều tra; một sự cố có thể gồm nhiều lớp. Ví dụ, MOVED được xử lý đúng nhưng địa chỉ đích không định tuyến được thì lỗi cuối ứng dụng nhìn thấy lại là connect timeout.

Cần phân biệt **redirect được client xử lý nội bộ** và **lỗi thoát ra ứng dụng**. Vài lần chuyển hướng khi topology thay đổi có thể là hoạt động bình thường. Nếu lỗi thoát ra ngoài kéo dài, client đã hết khả năng xử lý trong giới hạn cấu hình hoặc đang dùng sai kiểu kết nối.

## 2. Slot, shard và hash tag là ba khái niệm khác nhau

### 2.1. Cùng node chưa chắc cùng slot

Một key được ánh xạ vào một trong 16.384 slot, đánh số từ 0 đến 16.383. Với key không có hash tag hợp lệ, slot được tính từ CRC16 của byte key rồi lấy modulo 16.384. Một primary phục vụ nhiều slot; shard gồm primary cùng các replica của nó.

Vì vậy, hai key đang ở cùng primary vẫn có thể thuộc hai slot khác nhau. Điều kiện của nhiều lệnh trong Redis Open Source Cluster là cùng slot, không chỉ cùng máy. Nếu thiết kế dựa vào việc “hiện giờ chúng ở cùng node”, lần reshard sau có thể làm lộ giả định sai.

Dùng lệnh chỉ tính slot để kiểm tra:

~~~text
CLUSTER KEYSLOT "customer:101:profile"
CLUSTER KEYSLOT "customer:101:cart"
CLUSTER KEYSLOT "customer:{101}:profile"
CLUSTER KEYSLOT "customer:{101}:cart"
~~~

`CLUSTER KEYSLOT` tính slot của chuỗi key được cung cấp, không yêu cầu key phải tồn tại. Hai key có tag `101` ở hai dòng cuối sẽ có cùng kết quả. Đừng đoán kết quả của hai dòng đầu chỉ dựa vào tiền tố giống nhau. Xem [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/).

### 2.2. Hash tag chọn phần nào của key?

Dạng đơn giản nên dùng là một cặp ngoặc nhọn chứa định danh không rỗng:

~~~text
checkout:{order-7001}:state
checkout:{order-7001}:items
checkout:{order-7001}:dedup
~~~

Ba key có cùng phần tag nên được gom vào cùng slot. Theo quy tắc hash tag, Redis xét dấu mở ngoặc nhọn đầu tiên và dấu đóng tiếp theo; nếu phần giữa rỗng hoặc không có cặp phù hợp, nó hash cả key. Vì vậy, không thiết kế tên chứa các cặp ngoặc lồng nhau hoặc tag rỗng để mong client tự suy ý định. Quy tắc đầy đủ nằm trong [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Hash tag là lựa chọn phân vùng dữ liệu. Nó không tạo transaction, không tự thiết lập TTL và không tự làm các lần gọi Java liên tiếp trở thành một thao tác nguyên tử.

Một tag chung cho toàn bộ hệ thống, ví dụ `{all}`, có thể loại bỏ CROSSSLOT của một nhóm lệnh nhưng đẩy phần lớn dữ liệu và tải vào một slot. Tốt hơn là chọn phạm vi nhỏ nhất cần phối hợp nguyên tử, chẳng hạn một đơn hàng. Nếu một đơn hàng hoặc tenant có tải rất lớn, vẫn cần đánh giá nguy cơ hot slot.

### 2.3. Kiểm tra byte key thực sự gửi đi

Redis hash byte key, không hash tên biến Java. Tiền tố do cache manager thêm, codec, serializer, Unicode normalization hoặc cách tạo key giữa hai service có thể làm key khác dự kiến.

Khi chẩn đoán, đối chiếu builder tạo key và định dạng byte thực tế. Nếu serializer biến key thành dữ liệu nhị phân hoặc mã hóa toàn bộ chuỗi, việc nhìn thấy `{101}` trong log đối tượng Java chưa chứng minh Redis nhìn thấy cùng dãy byte đó.

Một hàm tạo key nên quy định rõ cách mã hóa định danh và xử lý dấu ngoặc. Ví dụ, nếu order ID do người dùng cung cấp có thể chứa `{` hoặc `}`, phải chuẩn hóa/encode theo hợp đồng trước khi ghép tag. Không thay đổi thuật toán tạo key giữa các bản phát hành mà thiếu kế hoạch tương thích dữ liệu.

## 3. MOVED: sửa đường định tuyến, không đổi key

### 3.1. Diễn giải phản hồi

Một phản hồi minh họa:

~~~text
MOVED 12000 node-c.cache.example.internal:6379
~~~

Nó cho biết slot 12000 được node khác phục vụ. Đây không phải thông báo rằng dữ liệu bị mất, key đã bị đổi tên hay ứng dụng phải tự chuyển giá trị. Client Cluster gửi lại lệnh đến đích phù hợp và cập nhật bản đồ slot. Xem [MOVED error](https://redis.io/docs/latest/develop/reference/errors/common/moved/).

Từ “cập nhật” không có nghĩa ánh xạ tồn tại mãi. Slot có thể tiếp tục đổi chủ sau failover hoặc reshard. Client cần duy trì topology theo cơ chế của thư viện, thay vì lưu một bản đồ cố định khi ứng dụng khởi động.

### 3.2. Dùng redis-cli để nhận biết client chưa bật Cluster

Ví dụ với endpoint TLS:

~~~powershell
redis-cli -h seed.cache.example.internal -p 6379 --tls --cacert C:\redis-certs\ca.pem --user checkout-cache --askpass GET "checkout:{order-7001}:state"
~~~

Nếu seed không phục vụ slot đó, CLI không bật chế độ Cluster có thể in MOVED. Thử chế độ theo chuyển hướng:

~~~powershell
redis-cli -c -h seed.cache.example.internal -p 6379 --tls --cacert C:\redis-certs\ca.pem --user checkout-cache --askpass GET "checkout:{order-7001}:state"
~~~

Tùy chọn `-c` bật chế độ Cluster. Các tùy chọn TLS và xác thực phải khớp môi trường; bản triển khai TCP thuần không dùng phần TLS tương ứng. Dùng lời nhắc mật khẩu để tránh đặt secret trong URI chia sẻ hoặc command line. Xem [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/).

Nếu không có giá trị, GET có thể trả nil dù đường định tuyến đã đúng. Điều đó chỉ nói key không có giá trị tại đích và thời điểm kiểm tra, không chứng minh dữ liệu nghiệp vụ đầy đủ.

### 3.3. Khi MOVED trở thành triệu chứng bất thường

Điều tra khi gặp một trong các tình huống:

- Mọi request đều nhận MOVED ra ngoài ứng dụng: kiểm tra có dùng client standalone vào Cluster không.
- Client Cluster vẫn redirect nhiều lần rồi thất bại: kiểm tra topology cũ, thay đổi liên tục hoặc địa chỉ quảng bá không đúng.
- Redirect kết thúc bằng DNS/TCP/TLS/AUTH lỗi: đọc endpoint đích và chẩn đoán đường đến node đó.
- Một số loại key lỗi, loại khác tốt: đối chiếu slot và shard thay vì chỉ theo API endpoint của ứng dụng.

Không cần tạo connection trực tiếp đến node được nhắc trong log rồi hardcode node đó vào cấu hình lâu dài. Cách đó có thể làm một key chạy được hôm nay, nhưng loại bỏ khả năng xử lý thay đổi topology.

## 4. ASK: chuyển một lần và giữ đúng ngữ cảnh kết nối

### 4.1. Tại sao cần ASKING?

Trong giao thức di chuyển slot có ASK, node nguồn vẫn là chủ slot trong bản đồ nhưng một key có thể cần được truy cập ở node đích. Phản hồi ASK hướng client tới node đích cho lần yêu cầu này. Nó không yêu cầu thay toàn bộ ánh xạ slot như MOVED. Xem [ASK error](https://redis.io/docs/latest/develop/reference/errors/common/ask/).

Luồng khái niệm:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Node nguồn
    participant B as Node đích
    C->>A: GET key thuộc slot đang chuyển
    A-->>C: ASK slot endpoint-B
    C->>B: ASKING
    B-->>C: OK
    C->>B: GET key
    B-->>C: Kết quả
~~~

ASKING chuẩn bị trạng thái cho lệnh tiếp theo trên chính kết nối đó. Nếu node đích nhận lệnh mà thiếu ngữ cảnh cần thiết, nó có thể trả MOVED về node nguồn. Xem [ASKING](https://redis.io/docs/latest/commands/asking/).

Ví dụ sai về quản lý pool:

~~~text
connection-1 -> ASKING
connection-2 -> GET key
~~~

Hai dòng không tạo thành một lần theo ASK hợp lệ. Nếu thread khác chen một lệnh vào cùng connection sau ASKING, lệnh chen ngang cũng có thể tiêu thụ ngữ cảnh một lần này. Đây là lý do nên dùng client Cluster xử lý giao thức thay vì tự lắp bằng các lời gọi rời rạc.

### 4.2. ASK không có nghĩa resharding đã hỏng

Đối chiếu thời gian ASK xuất hiện với kế hoạch reshard và cơ chế migration của phiên bản đang dùng. Không phải mọi triển khai hoặc mọi cách di chuyển slot đều tạo cùng mẫu lỗi, nhưng khi đã nhận ASK thì phải xử lý theo ngữ nghĩa của nó.

Nếu ASK thoát ra ứng dụng trong một đợt thay đổi dự kiến, kiểm tra kiểu client, quyền chạy lệnh giao thức cần thiết, endpoint đích và giới hạn redirect. Nếu nó kéo dài ngoài cửa sổ thay đổi, người vận hành cần xem trạng thái migration thực tế. Không tự chạy lệnh đổi quyền sở hữu slot chỉ để xóa thông báo.

Cũng không bật ASKING trước mọi lệnh như một phương án phòng ngừa. Nó phục vụ một bước giao thức cụ thể, không thay thế topology refresh hoặc thiết kế key.

## 5. CROSSSLOT: ranh giới dữ liệu, không phải lỗi mạng

### 5.1. Một kết nối đúng vẫn có thể nhận CROSSSLOT

Xét yêu cầu nguyên bản gửi tới một node:

~~~text
MGET "customer:101:profile" "customer:102:profile"
~~~

Đầu tiên dùng CLUSTER KEYSLOT để xác nhận hai key có slot khác nhau. Nếu khác slot, yêu cầu MGET nguyên bản không hợp lệ trong Redis Open Source Cluster. Thêm `-c`, tăng timeout hoặc gửi đến một primary khác không đổi slot của key. Xem [CROSSSLOT error](https://redis.io/docs/latest/develop/reference/errors/common/crossslot/).

Ngay cả khi hai slot hiện do một primary phục vụ, vẫn phải tuân thủ điều kiện của lệnh. Phân bố vật lý hiện tại không thay thế hợp đồng slot.

### 5.2. Chọn cách sửa theo yêu cầu nghiệp vụ

| Yêu cầu | Thiết kế phù hợp | Điều cần đánh đổi |
| --- | --- | --- |
| Hai key cần một lệnh nguyên tử | Đặt cùng hash tag theo một thực thể | Giới hạn tải và dữ liệu vào slot của thực thể |
| Đọc nhiều key độc lập | Gom theo slot hoặc gửi từng nhóm, rồi hợp nhất | Không có một ảnh chụp nguyên tử toàn bộ tập |
| Ghi độc lập nhiều key | Tách thao tác và mô tả kết quả từng phần | Cần xử lý partial failure và retry |
| Cập nhật nguyên tử giữa các thực thể phân vùng khác nhau | Thiết kế lại ranh giới dữ liệu hoặc điều phối ở tầng khác | Không thể có chỉ bằng vài retry Redis |
| Chỉ cần nhiều trường của một đối tượng | Có thể dùng một Hash key | Phải xem lại TTL, kích thước và kiểu truy cập |

Ví dụ hai key trạng thái và khử trùng lặp của cùng đơn hàng:

~~~text
checkout:{order-7001}:state
checkout:{order-7001}:dedup
~~~

Nếu logic thực sự cần cập nhật hai key cùng nhau, tag chung tạo điều kiện đặt thao tác vào một slot. Sau đó vẫn phải chọn lệnh, transaction hoặc script phù hợp để đạt tính nguyên tử mong muốn.

Đổi từ key không tag sang key có tag cũng đổi danh tính key. Dữ liệu, TTL, index phụ và các ứng dụng đọc cũ cần kế hoạch chuyển đổi. Việc sửa hàm tạo key rồi triển khai ngay có thể tạo cache miss hàng loạt hoặc hai bộ dữ liệu song song.

### 5.3. Transaction, script và Streams cũng có các key cần kiểm tra

Đừng chỉ tìm các lời gọi MGET/MSET. Khi một transaction hoặc script làm việc với nhiều key trong Cluster, phải xem toàn bộ tập key liên quan và yêu cầu cùng slot. Script cần khai báo các key theo API, không tự ghép một key ở slot khác để né kiểm tra định tuyến.

Các lệnh như RENAME, phép toán giữa các Set/Sorted Set, hoặc XREAD/XREADGROUP trên nhiều stream cũng có ràng buộc cần đối chiếu. Việc dùng cùng datatype không làm chúng tự cùng slot. Redis phân biệt hành vi theo lệnh và chế độ sản phẩm trong [Multi-key operations](https://redis.io/docs/latest/develop/using-commands/multi-key-operations/).

Ví dụ hai stream đặt tag theo kho hàng:

~~~text
warehouse:{wh-12}:received
warehouse:{wh-12}:shipped
~~~

Cách đặt này hỗ trợ phối hợp trong phạm vi một kho, nhưng đọc nhiều kho trong một lệnh có thể lại vượt ranh giới slot. Cần chọn ranh giới theo thao tác thực tế, không rải tag theo thói quen.

### 5.4. Cẩn thận với client tự tách lệnh

Một số API cấp cao có thể làm MGET trên nhiều slot trông như thành công. Ví dụ, advanced Cluster API của Lettuce phân tách một số lệnh được hỗ trợ, gồm MGET và MSET, rồi hợp nhất kết quả. Đây là khả năng của client; nó không biến một lệnh Redis nguyên bản thành lệnh nguyên tử xuyên shard. Xem [High-Availability and Sharding của Lettuce](https://redis.github.io/lettuce/ha-sharding/).

Vì vậy, cần biết chính xác API đang gọi:

~~~text
MGET nguyên bản tới một node:
    một yêu cầu Redis, có ràng buộc slot

MGET qua API có phân tách:
    nhiều yêu cầu theo slot, kết quả được client ghép lại
~~~

Hai cách có thể cho cùng giá trị trong lúc ít thay đổi, nhưng khác khi có cập nhật đồng thời hoặc một shard thất bại. Với ghi phân tách, một số nhóm có thể đã ghi thành công trước khi nhóm khác lỗi.

Không kiểm chứng ràng buộc server bằng một API đã âm thầm phân tách lệnh. Khi cần quan sát CROSSSLOT nguyên bản trong lab, dùng redis-cli trực tiếp và xác nhận slot của các key.

## 6. Đọc topology: ba lệnh trả lời ba câu hỏi

Kết nối bằng tài khoản chẩn đoán có quyền thích hợp. Nếu lệnh quản trị bị ACL từ chối, đó không tự chứng minh Cluster hỏng. Không cấp toàn bộ quyền cho tài khoản ứng dụng chỉ để chạy các lệnh điều tra.

~~~text
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
~~~

### 6.1. CLUSTER INFO: node đang thấy Cluster khỏe đến đâu?

Chú ý các trường:

| Trường | Cách dùng khi điều tra |
| --- | --- |
| `cluster_state` | Trạng thái Cluster theo node đang được hỏi |
| `cluster_slots_assigned` | Bao nhiêu slot đã được gán |
| `cluster_slots_ok` | Bao nhiêu slot gắn với node không ở trạng thái FAIL/PFAIL |
| `cluster_slots_pfail`, `cluster_slots_fail` | Phạm vi slot liên quan nghi ngờ lỗi hoặc lỗi |
| `cluster_known_nodes` | Số node mà node đang hỏi biết |
| `cluster_size` | Số primary đang phục vụ ít nhất một slot |

Đây là quan sát tại một node. Khi nghi partition hoặc topology chưa hội tụ, so sánh từ vài node liên quan kèm thời điểm. Trạng thái ok không chứng minh mạng từ ứng dụng tới mọi node hoạt động. Xem [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/).

### 6.2. CLUSTER SHARDS: slot nào và endpoint nào?

CLUSTER SHARDS có từ Redis 7.0, trả ánh xạ dải slot sang shard và danh sách node. Đối chiếu ID, role, endpoint, hostname/IP, port hoặc tls-port theo dữ liệu trả về. Trường endpoint có quy tắc riêng khi null hoặc không xác định; parser không nên đoán mọi trường hợp đều là một hostname bình thường. Xem [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/).

Với phiên bản hoặc công cụ cũ, có thể gặp CLUSTER SLOTS. Lệnh này cũng cung cấp ánh xạ slot/node nhưng định dạng khác; từ Redis 7, tài liệu khuyến nghị CLUSTER SHARDS cho phát triển mới. Xem [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/).

Đừng thay số cổng theo quy tắc “TLS thường là 6380” khi đọc kết quả. Lấy đúng cổng endpoint được triển khai và đúng chế độ kết nối. Sai cổng có thể làm mất kết nối sau redirect dù seed vẫn tốt.

### 6.3. CLUSTER NODES: góc nhìn node và trạng thái di chuyển

CLUSTER NODES là dạng văn bản có ID, địa chỉ, flags, node primary liên quan, trạng thái liên kết và các slot. Nó còn biểu diễn slot migrating/importing trong những trạng thái tương ứng. Phần địa chỉ có thể gồm cổng bus sau ký hiệu @; không dùng nhầm cổng đó cho Redis command. Xem [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/).

Khi ghi nhận kết quả, giữ thời điểm, node được hỏi và phiên bản server. Đừng trộn snapshot cách nhau nhiều phút thành một topology duy nhất rồi kết luận mâu thuẫn. Trong lúc failover, sự khác nhau tạm thời cần đặt vào diễn biến thời gian.

## 7. Cấu hình Cluster sai: những nhóm nguyên nhân phổ biến

### 7.1. Nhầm kiểu client hoặc endpoint

Các mô hình cần tách biệt:

| Mô hình đầu cuối | Cách client cần hiểu |
| --- | --- |
| Redis độc lập | Một đầu cuối dữ liệu, không có phân vùng slot |
| Primary/replica qua Sentinel | Hỏi Sentinel để tìm primary, không có định tuyến 16.384 slot |
| Redis Open Source Cluster | Seed, khám phá topology, định tuyến theo slot và xử lý redirect |
| Proxy của sản phẩm quản lý | Theo hợp đồng của proxy; không tự suy từ tên “cluster” |

Một danh sách host trong cấu hình không tự làm client trở thành Cluster client. Ngược lại, dùng RedisClusterClient với một Redis standalone có thể thất bại khi client hỏi lệnh Cluster. Cần kiểm tra cấu hình hiệu lực và kiểu connection factory hoặc client được khởi tạo.

Một load balancer TCP chia request/kết nối ngẫu nhiên giữa các node không tự biết slot. Nó có thể làm mọi request đi vòng qua MOVED và phá giả định về endpoint của từng node. Dùng endpoint được nhà cung cấp hỗ trợ, hoặc thiết kế đường đi trực tiếp đến các node theo giao thức Cluster.

### 7.2. Seed tới được, địa chỉ quảng bá không tới được

Ví dụ:

~~~text
Ứng dụng -> redis-seed.example.internal:17000   : thành công
Topology -> 172.20.0.11:6379                    : ứng dụng không có route
MOVED    -> 172.20.0.12:6379                    : connect timeout
~~~

Thành công ở dòng đầu không giải quyết hai dòng sau. Từ runtime ứng dụng, kiểm tra DNS, TCP, TLS và AUTH đến endpoint đích thực tế. Đặc biệt lưu ý Docker, Kubernetes, NAT và port mapping.

Các tùy chọn như cluster-announce-ip, cluster-announce-port, cluster-announce-tls-port và cluster-announce-bus-port liên quan thông tin node quảng bá. Hostname và preferred endpoint type cũng có thể tham gia. Ý nghĩa TLS phụ thuộc cấu hình và phiên bản; đối chiếu [redis.conf chính thức của Redis 7.4](https://raw.githubusercontent.com/redis/redis/7.4/redis.conf) khi dùng nhánh đó.

Đây không phải bộ giá trị có thể sao chép chung cho mọi môi trường. Một địa chỉ quảng bá phải phù hợp cả đường đi cần thiết của triển khai. Nếu chỉ ứng dụng nhìn thấy public endpoint còn các node lại cần đường nội bộ khác, cần phương án mạng hoặc mapping được hỗ trợ nhất quán. Không thay IP của một node rồi suy rằng mọi luồng đã được sửa.

### 7.3. Nhầm cổng command và cluster bus

Client gửi GET/SET đến cổng Redis command. Cluster bus là kênh giữa các node phục vụ trao đổi trạng thái, phát hiện lỗi và các hoạt động nội bộ. Mặc định bus port thường là data port cộng 10.000, nhưng có thể cấu hình riêng. Cổng command còn được các node sử dụng trong các hoạt động như migration. Xem [các cổng của Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).

Hai loại kiểm tra mạng vì thế khác nhau:

~~~text
Ứng dụng -> các endpoint Redis command cần dùng
Node Redis -> các node khác qua các cổng cần cho Cluster
~~~

Ứng dụng không cần dùng giao thức Redis trên bus port. Ngược lại, chỉ mở command port cho ứng dụng không bảo đảm các node giao tiếp với nhau đủ để duy trì Cluster khỏe.

### 7.4. TLS và ACL không đồng nhất giữa các node

Một client có thể tin chứng thư của seed nhưng không tin CA của node khác, hoặc node khác quảng bá IP không nằm trong SAN. Tương tự, secret hoặc ACL lệch giữa các node có thể làm AUTH/NOPERM chỉ xuất hiện sau redirect.

Đối chiếu hostname đích, port, CA, username và phiên bản secret trên từng đường bị lỗi. Không tắt kiểm tra hostname để chữa một địa chỉ quảng bá sai. Sửa endpoint/chứng thư hoặc cơ chế ánh xạ phù hợp sẽ giữ được khả năng xác minh danh tính.

Quyền cho các lệnh khám phá topology cũng cần phù hợp với client đang dùng. Nếu một bản nâng cấp client dùng thêm lệnh khởi tạo, log từ chối ACL cần được xem theo lệnh cụ thể. Không đồng nhất mọi lỗi tạo kết nối với password sai.

### 7.5. Cấu hình cũ không phù hợp khi chuyển từ standalone

Redis Cluster chỉ dùng database 0; cấu hình SELECT một database khác là dấu hiệu cần xem lại khi di chuyển từ standalone. Đồng thời kiểm tra key namespace, command nhiều key, script và logic transaction trước khi chuyển traffic.

Nếu chỉ đổi hostname mà giữ nguyên kiểu client và các giả định dữ liệu cũ, một vài GET đơn lẻ có thể chạy trong thử nghiệm nhỏ nhưng workload thực mới bộc lộ CROSSSLOT hoặc redirect chưa xử lý.

## 8. Ví dụ cấu hình Lettuce Cluster trong Java

Đoạn sau minh họa một client có nhiều seed, TLS, username/password và refresh topology. Nó đọc một khóa để kiểm tra đường định tuyến; không khởi tạo hay sửa Cluster.

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.SslOptions;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

import java.io.File;
import java.time.Duration;
import java.util.List;
import java.util.Objects;

public final class ClusterReadProbe {
    private static String required(String name) {
        return Objects.requireNonNull(
                System.getenv(name), "Missing setting: " + name);
    }

    private static RedisURI seed(String host, int port,
                                 String user, String password) {
        return RedisURI.Builder.redis(host, port)
                .withSsl(true)
                .withAuthentication(user, password.toCharArray())
                .withTimeout(Duration.ofSeconds(2))
                .build();
    }

    public static void main(String[] args) {
        String user = required("REDIS_USERNAME");
        String password = required("REDIS_PASSWORD");
        int port = Integer.parseInt(required("REDIS_PORT"));

        List<RedisURI> seeds = List.of(
                seed(required("REDIS_SEED_A"), port, user, password),
                seed(required("REDIS_SEED_B"), port, user, password));

        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .enableAllAdaptiveRefreshTriggers()
                        .build();

        ClusterClientOptions options = ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .socketOptions(SocketOptions.builder()
                        .connectTimeout(Duration.ofSeconds(2))
                        .build())
                .sslOptions(SslOptions.builder()
                        .jdkSslProvider()
                        .trustManager(new File(required("REDIS_CA_PEM")))
                        .handshakeTimeout(Duration.ofSeconds(3))
                        .build())
                .maxRedirects(5)
                .build();

        RedisClusterClient client = RedisClusterClient.create(seeds);
        client.setOptions(options);
        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            String value = connection.sync()
                    .get("checkout:{order-7001}:state");
            System.out.println("Probe key exists: " + (value != null));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Seed là điểm bắt đầu khám phá, không phải danh sách đầy đủ mọi node phải hardcode. Nhiều seed giúp giảm phụ thuộc vào một địa chỉ khởi tạo. API và yêu cầu TLS cần khớp dependency đã chọn; ví dụ dùng RedisClusterClient, không dùng RedisClient của standalone.

Periodic refresh và adaptive refresh giải quyết hai nhu cầu khác nhau: làm mới theo chu kỳ và phản ứng với sự kiện như redirect hoặc reconnect kéo dài. Các trigger có cơ chế giới hạn tần suất; tăng refresh quá dày có thể làm tăng số lần truy vấn topology. Xem [Cluster client options của Lettuce](https://github.com/redis/lettuce/wiki/Client-Options).

Các con số 30 giây, 2 giây, 3 giây và 5 redirect là tham số minh họa. Chọn chúng theo quy mô Cluster, thời gian failover, deadline và hành vi tải. Nâng maxRedirects chỉ cho phép thử thêm; nó không sửa địa chỉ không tới được, slot map không hội tụ hoặc CROSSSLOT.

Trong dịch vụ lâu dài, client thường được quản lý theo vòng đời ứng dụng, không tạo mới mỗi request. Đảm bảo secret provider và CA material được cấp đúng cho các kết nối đến node được khám phá. Nếu môi trường dùng mTLS, bổ sung client key material theo cấu hình được cấp.

Với Spring Data Redis, cần kiểm tra connection factory được tạo từ cấu hình Cluster thay vì standalone hoặc Sentinel, đồng thời đối chiếu namespace property của phiên bản Spring Boot đang dùng. Không sao chép tên property từ phiên bản khác rồi chỉ xác minh bằng một PING.

## 9. TRYAGAIN, CLUSTERDOWN và timeout không sửa giống CROSSSLOT

### TRYAGAIN khi di chuyển slot

Một thao tác nhiều key cùng slot vẫn có thể tạm thời không thực hiện được khi các key liên quan đang ở trạng thái chuyển tiếp giữa nguồn và đích. Lỗi TRYAGAIN cần được đặt trong ngữ cảnh migration. Retry có giới hạn, backoff và deadline có thể phù hợp khi nguyên nhân là tạm thời; nó không phải cách sửa một nhóm key khác slot. Xem [TRYAGAIN error](https://redis.io/docs/latest/develop/reference/errors/common/tryagain/).

Không cam kết rằng “thêm hash tag thì mọi lúc đều thành công”. Tag đáp ứng điều kiện vị trí logic; khả năng phục vụ còn phụ thuộc trạng thái Cluster và đường kết nối.

### CLUSTERDOWN

Nếu Cluster không có node làm việc cho slot cần dùng hoặc không đạt điều kiện hoạt động, cần kiểm tra coverage, primary/replica và liên lạc giữa các node. Chuyển sang một seed khác không tự khôi phục slot thiếu chủ. Xem [CLUSTERDOWN error](https://redis.io/docs/latest/develop/reference/errors/common/clusterdown/).

Không tắt yêu cầu coverage hoặc ép thay đổi quyền sở hữu slot như một bước thử nhanh khi chưa biết dữ liệu ở đâu. Đó là thay đổi vận hành cần hiểu hậu quả, khác với read-only diagnosis.

### Timeout sau lệnh ghi

Redirect hợp lệ và mất phản hồi sau thực thi là hai sự kiện khác nhau. Nếu client gặp timeout khi một lệnh ghi đã có thể đến node đích, không suy rằng lệnh chắc chắn chưa chạy. Gửi lại INCR hoặc thao tác tạo tác dụng phụ có thể nhân đôi kết quả.

Phân biệt retry giao thức do thư viện xử lý với retry nghiệp vụ do ứng dụng thêm. Giới hạn tổng thời gian và số lần thử ở cấp request; nhiều lớp retry có thể cộng dồn rất xa deadline ban đầu.

## 10. Quy trình chẩn đoán theo bằng chứng

### Bước 1: ghi đúng sự kiện

Thu thập thời điểm UTC, instance, phiên bản server/client, kiểu endpoint, lệnh và lỗi gốc. Với key nhạy cảm, ghi nhóm tiền tố và slot hoặc mã nhận diện được phép thay vì log toàn bộ key/value.

~~~text
Instance: checkout-04
Client: Lettuce, cấu hình Cluster
Lệnh: GET
Slot: 12000
Seed: seed.cache.example.internal:6379
Redirect: node-c.cache.example.internal:6379
Lỗi cuối: connect timeout đến node-c
Mốc thay đổi: rollout mạng mới lúc 04:10 UTC
~~~

Bản ghi này hướng điều tra đến đường node-c. Nếu chỉ ghi “Redis timeout” thì mất manh mối quan trọng nhất.

### Bước 2: chia thành ba nhánh

~~~mermaid
flowchart TD
    A[Lỗi Redis hoặc lỗi sau redirect] --> B{CROSSSLOT?}
    B -->|Có| C[Tính slot của mọi key và xem hợp đồng thao tác]
    B -->|Không| D{MOVED hoặc ASK?}
    D -->|Có| E[Kiểm tra client Cluster và endpoint đích]
    D -->|Không| F[Kiểm tra trạng thái Cluster và nguyên nhân gốc]
    E --> G[DNS TCP TLS AUTH đến node đích]
    C --> H[Hash tag hoặc tách thao tác với semantics rõ]
    G --> I[Đối chiếu topology và địa chỉ quảng bá]
~~~

### Bước 3: đọc trạng thái và topology

Lấy CLUSTER INFO, CLUSTER SHARDS hoặc CLUSTER SLOTS, rồi CLUSTER NODES theo phiên bản và quyền. Đối chiếu node mà client gọi, slot cần dùng và node được trả về. Nếu có failover/reshard, gắn snapshot vào timeline.

### Bước 4: thử đường đi từ runtime gặp lỗi

Không dùng laptop trong VPN làm đại diện cho pod không có cùng route. Kiểm tra endpoint cụ thể sau redirect, gồm hostname, port và chế độ TLS. Nếu ứng dụng đọc từ replica, kiểm tra các replica thực sự được chọn.

### Bước 5: sửa theo nguyên nhân đã xác định

| Bằng chứng | Thay đổi phù hợp |
| --- | --- |
| Standalone client nhận MOVED từ Cluster | Dùng Cluster client/factory đúng mô hình |
| Đích redirect là địa chỉ không tới được | Sửa mạng hoặc cấu hình endpoint quảng bá/mapping theo thiết kế |
| TLS chỉ lỗi trên một node | Sửa danh tính endpoint, chứng thư hoặc CA của đường đó |
| CROSSSLOT với hai key khác slot | Sửa ranh giới key hoặc tách yêu cầu có xử lý kết quả từng phần |
| Refresh không chạy theo cấu hình dự kiến | Kiểm tra options được đặt trước khi tạo connection và cấu hình hiệu lực |
| CLUSTERDOWN với coverage thiếu | Xử lý tình trạng Cluster theo quy trình vận hành |

### Bước 6: xác nhận trên nhiều đường thực sự cần dùng

Kiểm tra các key đại diện cho shard liên quan, các thao tác nhiều key và kết nối mới. Nếu nguyên nhân gắn failover hoặc reshard, cần phép xác nhận bao phủ sự kiện đó trong môi trường thử nghiệm thích hợp.

Một PONG sau sửa không đủ xác nhận lỗi định tuyến đã hết. Đồng thời, GET trả nil chỉ xác nhận đường đọc và việc không có giá trị; cần fixture được biết trước nếu muốn chứng minh dữ liệu đúng.

## 11. Ba tình huống để luyện suy luận

### Tình huống A: bật -c thì vẫn timeout

CLI không bật Cluster nhận MOVED. Bật -c khiến nó theo redirect nhưng timeout đến địa chỉ container nội bộ. Hai kết quả bổ sung cho nhau: lớp giao thức đã chỉ đúng đường tiếp theo, nhưng đường mạng đến địa chỉ đó không hoạt động từ nơi chạy CLI.

Cần kiểm tra advertised endpoint và thiết kế mạng, không dừng ở kết luận “-c không có tác dụng”. Sau sửa, thử lại cùng key từ mạng ứng dụng và kiểm tra một key thuộc shard khác.

### Tình huống B: Java MGET chạy, script hai key lại CROSSSLOT

Java gọi advanced Cluster API có khả năng tách MGET theo slot, nên kết quả đọc được ghép lại. Script yêu cầu hai key làm việc trong một slot thì thất bại.

Điều cần sửa là giả định về ranh giới nguyên tử, không phải timeout của script. Nếu hai key thuộc một thực thể cần cập nhật cùng nhau, thiết kế tag theo thực thể và lập kế hoạch chuyển đổi dữ liệu. Nếu chúng độc lập, giữ phân vùng và mô tả rõ cách xử lý từng phần ở ứng dụng.

### Tình huống C: sau reshard, lỗi hết khi restart ứng dụng rồi quay lại

Restart làm client tải lại topology, nên biểu hiện tạm biến mất. Điều đó gợi ý kiểm tra cơ chế refresh, endpoint của các node mới và cấu hình client hiệu lực. Nó chưa chứng minh chỉ cần lịch restart định kỳ.

Đối chiếu các lần redirect, độ tuổi topology, log refresh và endpoint thất bại. Nếu client liên tục nhận topology chứa cùng địa chỉ không tới được, refresh thường xuyên hơn cũng chỉ học lại dữ liệu không dùng được.

## 12. Thực hành có tiêu chí đạt rõ ràng

Dùng Cluster thử nghiệm riêng với key fixture và tài khoản phù hợp. Không cần ép reshard hoặc đổi cấu hình production để học cách đọc thông điệp.

1. Tính slot của vài key có cùng tiền tố và vài key có cùng tag; giải thích kết quả.
2. Gửi GET qua redis-cli không bật -c đến một node không giữ slot, rồi thử với -c.
3. Tạo một yêu cầu nhiều key đã xác nhận khác slot bằng CLI; ghi CROSSSLOT nguyên bản.
4. Thiết kế hai key của một đơn hàng cùng tag, rồi mô tả thao tác cần nguyên tử và cách thực hiện.
5. So sánh topology server trả về với endpoint mà ứng dụng thực sự có thể kết nối.
6. Nếu lab có kế hoạch reshard, quan sát redirect và lỗi tạm thời theo timeline, không mặc định phải xuất hiện một thông điệp cụ thể ở mọi phiên bản.

Với mỗi bài, ghi “đã chứng minh” và “chưa chứng minh”. Ví dụ: theo redirect và GET fixture thành công chứng minh đường đến shard đó hoạt động; chưa chứng minh mọi shard, replica hoặc failover đều hoạt động.

Các câu hỏi tự kiểm tra:

- Vì sao hai key ở cùng primary vẫn có thể gây CROSSSLOT?
- Khi nhận ASK, vì sao không cập nhật slot map giống MOVED?
- Điều gì sai nếu ASKING và lệnh tiếp theo được mượn từ hai connection khác nhau?
- Vì sao một seed truy cập được chưa đủ cho Redis Cluster?
- MGET do client phân tách khác MGET nguyên bản ở đâu về tính nguyên tử và lỗi từng phần?
- Tăng maxRedirects có sửa được endpoint container không định tuyến được không?
- Bạn cần kiểm tra gì trước khi đổi từ key cũ sang key có hash tag?

Chẩn đoán đúng bắt đầu bằng việc phân biệt lỗi vị trí dữ liệu với lỗi đường đi. MOVED và ASK cần client hiểu giao thức; CROSSSLOT cần thao tác tôn trọng ranh giới slot; cấu hình mạng, TLS và topology phải giúp client tiếp cận được các node mà giao thức chỉ ra.
