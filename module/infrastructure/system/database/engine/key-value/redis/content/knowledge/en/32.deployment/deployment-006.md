# NAT, địa chỉ công bố và kết nối cluster bus trong Redis Cluster

## 1. Vì sao triển khai Redis Cluster sau NAT dễ gặp lỗi?

Redis là cơ sở dữ liệu khóa–giá trị hỗ trợ nhiều cấu trúc như String, Hash, Set, Sorted Set và Streams. Khi chạy **Redis Cluster**, dữ liệu được chia thành **16.384 hash slot** và phân bố giữa các master. Ứng dụng cần biết node nào sở hữu slot của khóa; các node cần liên lạc để trao đổi trạng thái cluster, phát hiện lỗi và xử lý thay đổi cấu hình.

Điều này khiến bài toán kết nối Redis Cluster khác với một Redis standalone. Kết nối thành công đến **một** node chưa chứng minh rằng cluster hoạt động: ứng dụng còn phải truy cập được các địa chỉ node được công bố trong topology, trong khi các node phải truy cập được **cả cổng phục vụ lệnh Redis lẫn cổng cluster bus** của nhau.

Trong Docker bridge, Kubernetes, VM qua NAT hoặc hệ thống có cân bằng tải/chuyển tiếp cổng, địa chỉ và cổng mà Redis **lắng nghe bên trong** thường khác địa chỉ và cổng mà client/node khác **thực sự truy cập**. Nếu Redis công bố địa chỉ nội bộ không thể định tuyến, cluster có thể khởi tạo không thành công, một số node bị đánh dấu `fail` hoặc ứng dụng nhận chuyển hướng `MOVED` đến địa chỉ không kết nối được.

Sau bài học, bạn có thể:

- Phân biệt cổng client và cổng cluster bus; mô tả các luồng kết nối giữa các node và từ ứng dụng Java.
- Thiết lập `cluster-announce-ip`, `cluster-announce-port` và `cluster-announce-bus-port` đúng với mạng thực tế.
- Phân tích các trường hợp NAT một lớp, Docker port mapping, mạng nội bộ và các client ở nhiều vùng mạng.
- Kiểm chứng bằng lệnh Redis CLI, kiểm tra TCP và đọc topology; khoanh vùng lỗi kết nối trước khi thay đổi dữ liệu hoặc khởi tạo lại cluster.

## 2. Hai cổng TCP và hai nhóm đối tượng kết nối

Một node Redis Cluster thông thường có hai đầu kết nối TCP riêng biệt:

| Thành phần | Mục đích | Giá trị mặc định nếu `port 6379` |
| --- | --- | --- |
| **Cổng Redis/client** | Phục vụ lệnh Redis, đọc/ghi dữ liệu, các lệnh `CLUSTER`; được ứng dụng, replica và một số thao tác giữa node sử dụng | `6379` |
| **Cổng cluster bus** | Giao tiếp **node với node** bằng giao thức nhị phân của Redis Cluster: gossip, phát hiện lỗi, bầu chọn và thông báo thay đổi topology | `16379` (= cổng Redis + 10.000 trong cấu hình mặc định) |

Cluster bus **không** phải là cổng để ứng dụng gửi `GET`, `SET` hay dùng Redis CLI như kết nối thông thường. Ngược lại, mở được bus không có nghĩa là các kết nối dữ liệu, replication hoặc lệnh di chuyển khóa giữa các node đều thành công: các hoạt động đó còn cần cổng Redis.

Ví dụ hai node A và B cùng chạy Redis ở cổng 6379:

~~~text
Ứng dụng Java / redis-cli -c                  Redis Cluster
      |                                          |
      | Lệnh Redis, truy vấn topology, MOVED     v
      +------------------------------------> Node A :6379
                                                |  ^
                      TCP cluster bus :16379    |  |
                                                v  |
                                            Node B :16379

Node A <-------- Redis/client TCP :6379 -------> Node B
          (kết nối khi replication, MIGRATE, ...)
~~~

Một ứng dụng hỗ trợ Redis Cluster có thể bắt đầu từ `Node A:6379`, sau đó đọc `CLUSTER SLOTS`/`CLUSTER SHARDS` hoặc nhận `MOVED <slot> <host>:<port>` để tìm node chứa khóa. Vì vậy **mọi endpoint được trả về cho client phải thực sự truy cập được từ client**. Song song, mỗi node phải kết nối được tới endpoint bus của những node khác theo mạng và chính sách firewall triển khai.

### Địa chỉ lắng nghe khác địa chỉ công bố

Hãy tách ba khái niệm sau:

1. **Listening address/port:** địa chỉ mạng và cổng trên tiến trình hoặc container Redis; ví dụ container lắng nghe `0.0.0.0:6379` và bus `:16379`. Cấu hình `bind`, `port`, `tls-port` và hệ điều hành quyết định khả năng lắng nghe.
2. **Published/NAT address/port:** endpoint có thể định tuyến từ bên ngoài container; ví dụ `10.40.0.11:7001` chuyển đến `container-A:6379`.
3. **Announced address/port:** thông tin Redis **quảng bá** cho những node khác và dùng trong topology client; cần khớp với endpoint mà bên nhận thực sự dùng được.

Việc đặt `cluster-announce-port 7001` **không tự đổi** cổng tiến trình Redis đang lắng nghe thành 7001, cũng **không tạo** quy tắc NAT. Tương tự, đặt `cluster-announce-ip` không mở firewall hoặc tạo tuyến mạng.

## 3. Các tham số công bố endpoint

Ba tham số quan trọng khi Redis Cluster ở sau NAT:

| Redis config | Công bố điều gì? | Ví dụ node A |
| --- | --- | --- |
| `cluster-announce-ip` | IP mà các bên cần dùng để nhận diện/kết nối đến node, thay cho IP Redis tự phát hiện trong môi trường NAT | `10.40.0.11` |
| `cluster-announce-port` | Cổng Redis/client **được công bố** khi có chuyển tiếp cổng hoặc ánh xạ khác cổng lắng nghe | `7001` |
| `cluster-announce-bus-port` | Cổng **cluster bus được công bố** để các node khác kết nối | `17001` |

Trong một mạng trực tiếp, các node có IP định tuyến được và không đổi cổng, Redis thường có thể tự công bố endpoint thích hợp. Khi có NAT, nên cấu hình rõ ràng và kiểm tra dữ liệu topology thực tế. Tên/giá trị chính xác phải đồng nhất với mạng đang dùng; **không lấy IP container tạm thời làm endpoint công bố cho client chạy bên ngoài container**.

Các phiên bản Redis hỗ trợ thông báo hostname còn có `cluster-announce-hostname` và `cluster-preferred-endpoint-type`. Khi dùng hostname, cần xác nhận cả các Redis client được sử dụng (chẳng hạn Lettuce/Jedis) đều đọc được topology, phân giải DNS và kết nối tới endpoint trả về. Đừng giả định đổi hostname sẽ khắc phục tất cả trường hợp mạng nội bộ và mạng bên ngoài có khả năng truy cập khác nhau.

**Riêng triển khai TLS:** cần phân biệt `port` và `tls-port`, đồng thời kiểm tra các tham số công bố phù hợp như `cluster-announce-tls-port` và cấu hình TLS cho liên lạc cluster (`tls-cluster`). Ví dụ bên dưới dùng TCP không TLS để tập trung giải thích NAT; môi trường thực tế cần áp dụng xác thực, TLS và giới hạn mạng theo yêu cầu bảo mật.

## 4. Ví dụ thực hành: ba Redis node ở ba host, NAT từ host đến container

Giả sử dùng ba máy có thể kết nối TCP trực tiếp qua mạng riêng, mỗi máy chạy **một** container Redis. Mỗi container lắng nghe cổng Redis `6379` và cluster bus `16379`; mỗi host công bố cặp cổng `7001` / `17001`.

| Node | IP host có thể định tuyến | Redis trong container | Redis qua host | Cluster bus trong container | Bus qua host |
| --- | --- | --- | --- | --- | --- |
| A | `10.40.0.11` | `6379` | `10.40.0.11:7001` | `16379` | `10.40.0.11:17001` |
| B | `10.40.0.12` | `6379` | `10.40.0.12:7001` | `16379` | `10.40.0.12:17001` |
| C | `10.40.0.13` | `6379` | `10.40.0.13:7001` | `16379` | `10.40.0.13:17001` |

Các IP chỉ có tính minh họa. Trong lab hoặc hạ tầng riêng, thay bằng IP mà **tất cả node và client** có thể định tuyến tới. Giả sử dịch vụ container A có ánh xạ Docker tương đương:

~~~yaml
services:
  redis-a:
    image: redis:7
    ports:
      - "10.40.0.11:7001:6379"
      - "10.40.0.11:17001:16379"
    volumes:
      - redis-a-data:/data

volumes:
  redis-a-data:
~~~

Đây chỉ là **phần minh họa ánh xạ cổng** cho host A; một deployment chạy được còn cần lệnh khởi động với `redis.conf`, quyền ghi volume, cấu hình mạng, bảo vệ truy cập và các host B/C tương ứng. Dòng `10.40.0.11:7001:6379` nghĩa là TCP đến `10.40.0.11:7001` được chuyển tới cổng `6379` của container. Dòng bus làm tương tự với `17001 → 16379`.

Phần cấu hình Redis liên quan đến cluster của **node A**:

~~~ini
# redis-a.conf - minh họa, còn cần cấu hình bind/ACL/TLS/phân quyền mạng
port 6379
cluster-enabled yes
cluster-config-file /data/nodes.conf
cluster-node-timeout 5000
appendonly yes

# Endpoint mà node khác và cluster-aware client có thể truy cập
cluster-announce-ip 10.40.0.11
cluster-announce-port 7001
cluster-announce-bus-port 17001
~~~

Với B, thay `cluster-announce-ip` thành `10.40.0.12`; với C là `10.40.0.13`. Hai cổng announce vẫn là 7001 và 17001 do mỗi node chạy trên **host khác nhau**. Nếu nhiều container cùng chạy trên một host, phải cấp cho từng container **các cặp cổng host không trùng nhau** và công bố đúng cặp đó.

Redis tự quản lý file `nodes.conf` để lưu trạng thái/định danh cluster; không soạn thủ công hoặc sửa nội dung file này như một cấu hình triển khai thông thường. Cần dùng volume lưu bền để tránh phát sinh vấn đề định danh node khi container được tạo lại. `appendonly yes` là cấu hình lưu bền dữ liệu AOF, không thay thế cho topology hoặc replication.

### Lưu ý về Docker NAT và định tuyến hai chiều

Thông tin announce chỉ giúp bên nhận **biết nên gọi địa chỉ nào**. Để kết nối thật sự hoạt động, phải có đầy đủ tuyến mạng, firewall và ánh xạ cổng cho từng host:

- A có thể gọi `10.40.0.12:17001`, `10.40.0.13:17001` và các endpoint Redis/client tương ứng; B và C cũng vậy theo các chiều còn lại.
- Client từ nơi triển khai ứng dụng có thể gọi `10.40.0.11:7001`, `10.40.0.12:7001`, `10.40.0.13:7001`.
- Nếu dùng hairpin NAT (container truy cập IP host của chính nó), cơ chế đó phải được mạng hỗ trợ; không mặc định giả định NAT loopback luôn hoạt động.
- Không đưa trực tiếp những cổng này ra Internet. Dùng mạng riêng, giới hạn nguồn truy cập, xác thực/ACL và TLS khi phù hợp.

Docker `--network host` trên Linux hoặc hệ thống overlay/VPC có địa chỉ trực tiếp định tuyến được có thể đơn giản hóa sơ đồ triển khai. Đó là lựa chọn thiết kế mạng, không phải thay thế cho việc kiểm tra endpoint công bố.

## 5. Khởi tạo cluster và kiểm chứng đường kết nối

Trong ví dụ ba node mới, sau khi ba Redis đã chạy và các cổng thông nhau, có thể khởi tạo ba master:

~~~bash
redis-cli --cluster create \
  10.40.0.11:7001 \
  10.40.0.12:7001 \
  10.40.0.13:7001
~~~

Lệnh trên chỉ là ví dụ lab **ba master, không có replica**; nó chưa đáp ứng yêu cầu chịu lỗi khi mất master. Với triển khai production thường cần các replica ở miền lỗi khác nhau, theo chiến lược sẵn sàng cao và dung lượng thực tế. Không tự tạo lại cluster hoặc xóa `nodes.conf` để chữa lỗi NAT của cluster đang chứa dữ liệu.

### Bước 1: kiểm tra TCP từ đúng vị trí

Đứng tại máy chạy ứng dụng, thử cổng Redis đã công bố; đứng tại **mỗi host/container Redis**, thử cả cổng Redis và bus của các node khác. Ví dụ từ A sang B:

~~~bash
nc -vz 10.40.0.12 7001
nc -vz 10.40.0.12 17001
~~~

Nếu chỉ thành công ở 7001 mà thất bại ở 17001, khả năng cao bus mapping, firewall hoặc route bị thiếu. Nếu bus thông nhưng cổng 7001 bị chặn, các đường dữ liệu hoặc redirect vẫn có thể lỗi. `nc` chỉ kiểm tra TCP tới endpoint, chưa chứng minh Redis xử lý đúng giao thức và trạng thái cluster.

### Bước 2: đọc trạng thái và các endpoint mà Redis thực sự công bố

~~~bash
redis-cli -h 10.40.0.11 -p 7001 CLUSTER INFO
redis-cli -h 10.40.0.11 -p 7001 CLUSTER NODES
redis-cli -h 10.40.0.11 -p 7001 CLUSTER SLOTS
~~~

Các điểm cần xác minh:

1. `CLUSTER INFO` có `cluster_state:ok`; với cluster đầy đủ, `cluster_slots_assigned:16384` và `cluster_slots_ok:16384`. Những chỉ số này là dấu hiệu trạng thái, **không tự chứng minh** mọi client kết nối được.
2. `CLUSTER NODES` hiển thị endpoint dạng gần như `10.40.0.12:7001@17001` với bus port sau ký tự `@`; không còn IP container `172.17.x.x` hoặc cổng host không tồn tại. Không có các node mắc kẹt ở `handshake` hay bị đánh dấu `fail`.
3. `CLUSTER SLOTS` (hoặc `CLUSTER SHARDS` trên phiên bản hỗ trợ) trả về địa chỉ/cổng có thể truy cập từ ứng dụng. Với hostname/TLS, kiểm tra cả kiểu endpoint và thông tin cần thiết đối với driver thực tế.

**Ví dụ lỗi:** ứng dụng kết nối seed `10.40.0.11:7001` thành công, nhưng khi gọi một key thì gặp:

~~~text
MOVED 12182 172.17.0.3:6379
~~~

Đây là dấu hiệu endpoint đích được công bố theo mạng container. Ứng dụng bên ngoài container khó có thể gọi `172.17.0.3:6379`. Cần sửa announce ở node đích và đường kết nối, sau đó xác minh topology cập nhật; thêm seed node không sửa được địa chỉ sai được trả về trong `MOVED`.

### Bước 3: kiểm tra chuyển hướng và giá trị thực

~~~bash
redis-cli -c -h 10.40.0.11 -p 7001 SET nat:demo:1 ok
redis-cli -c -h 10.40.0.12 -p 7001 GET nat:demo:1
~~~

Tùy key nằm ở slot nào, CLI cluster mode (`-c`) tự theo chuyển hướng `MOVED`. Nếu lệnh đầu từ seed chạy được nhưng truy vấn key thuộc node khác thất bại, kiểm tra địa chỉ trả về, port client, firewall và khả năng định tuyến của ứng dụng. Khi kiểm thử, xác nhận kết quả là `ok`; không chỉ dựa vào việc TCP tới seed mở.

Ứng dụng Java với Lettuce/Jedis ở chế độ **cluster-aware** cũng cần truy cập được các node Redis mà topology trả về. Cấu hình một địa chỉ seed chỉ giải quyết bước khám phá ban đầu; nó không biến các endpoint không thể định tuyến thành địa chỉ dùng được. Nếu driver có tính năng refresh topology hoặc tùy biến ánh xạ địa chỉ, phải kiểm chứng hành vi trên đúng phiên bản driver và kiến trúc mạng, không xem đó là cách sửa mặc định cho lỗi hạ tầng.

## 6. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `redis-cli PING` tới seed thành công, nhưng ứng dụng lỗi sau `MOVED` | Cluster công bố IP container, IP riêng khác vùng mạng hoặc port cũ | Đọc `CLUSTER SLOTS`/`CLUSTER SHARDS`; sửa endpoint announce và tuyến client tới **từng** node |
| `CLUSTER NODES` có `handshake` lâu hoặc `fail`, cluster không ổn định | Cổng bus không mở giữa các node; công bố sai bus port | Kiểm tra TCP hai chiều tới bus; so sánh `@bus-port` trong topology với mapping thật |
| Cổng client thông, bus không thông | Chỉ publish `6379`, quên `16379` hoặc firewall chặn cổng bus công bố | Mở/ánh xạ cổng bus và xác nhận `cluster-announce-bus-port` |
| Bus thông, replication/migration hoặc lệnh dữ liệu lỗi | Cổng client từ node sang node chưa truy cập được | Kiểm tra kết nối tới cổng Redis của mọi node, không chỉ bus |
| Container restart khiến node xuất hiện với endpoint cũ | Thay địa chỉ/port mapping; tự nhận IP thay đổi; mất hoặc thay file cấu hình cluster | Ổn định network, volume và announce; kiểm tra trạng thái trước khi phục hồi |
| Chỉ client ngoài VPC lỗi, client trong VPC chạy được | Địa chỉ công bố chỉ có thể định tuyến từ một miền mạng | Thiết kế một tập endpoint mà mọi client có thể tới, VPN/private connectivity hoặc kiến trúc proxy phù hợp |
| TLS client kết nối được seed nhưng lỗi khi chuyển hướng | Sai cổng TCP/TLS được công bố hoặc tên endpoint không khớp DNS/chứng chỉ | Kiểm tra `tls-port`, announce cho TLS, DNS/SNI và chính sách bảo mật giữa node |

Khi nghi lỗi NAT, hãy đi theo thứ tự **lắng nghe → NAT/port mapping → firewall/route → endpoint công bố → topology Redis → Redis client**. Không cần xóa dữ liệu, reset cluster hay vô hiệu hóa bảo mật để kiểm chứng vấn đề mạng.

## 7. Ba tình huống thiết kế thường gặp

### Tình huống A: tất cả node và client cùng một mạng riêng

Mỗi host có IP riêng được định tuyến trực tiếp; Redis dùng `6379` và bus `16379` trên từng host, không có port remapping. Có thể cho Redis công bố IP nội bộ của host, bảo đảm hai cổng thông giữa các node và cổng client thông từ ứng dụng. Đây là topology đơn giản vì listening endpoint và announced endpoint thường trùng nhau.

### Tình huống B: Docker bridge, mỗi node ở host riêng

Container lắng nghe `6379/16379`; host công bố `7001/17001`. Sử dụng ba tham số announce để Redis quảng bá `hostIP:7001@17001`; publish và firewall cả hai cổng. Kiểm tra DNS/IP host và các đường đi từ **bên trong container**, do NAT loopback và forwarding không giống nhau trên mọi nền tảng.

### Tình huống C: ứng dụng ở Internet, Redis ở mạng riêng

Client Internet không thể truy cập `10.x.x.x` được công bố trong cluster. Việc mở một load balancer TCP duy nhất trước Redis Cluster thường không giải quyết `MOVED`: client vẫn nhận endpoint trực tiếp của node khác và cần đi đến đó. Có thể chọn mạng riêng/VPN tới toàn bộ node, DNS/routing thống nhất hoặc một giải pháp proxy **hiểu Redis Cluster** được thiết kế, vận hành và kiểm chứng cho trường hợp này. Cần đánh giá bảo mật trước khi quyết định cung cấp endpoint Redis qua mạng công cộng.

Redis Cluster mặc định giả định các node và các client cluster-aware có thể truy cập các endpoint mà cluster công bố. Mô hình **hai vùng mạng nhìn thấy hai địa chỉ khác nhau cho cùng một node** thường không giải quyết sạch chỉ bằng một bộ `cluster-announce-*`. Nguyên tắc là xác định trước đường đi của mọi thành phần, rồi mới đặt địa chỉ công bố.

## 8. Checklist trước khi đưa Redis Cluster qua NAT vào sử dụng

- [ ] Lập bảng cho từng node gồm: IP/cổng lắng nghe, IP/cổng qua NAT, client port công bố, bus port công bố.
- [ ] Tất cả node truy cập hai chiều qua TCP tới cổng bus công bố của các node khác.
- [ ] Các node truy cập cổng Redis/client của nhau khi cần replication, migration và thao tác cluster.
- [ ] Mọi ứng dụng cluster-aware truy cập được **toàn bộ endpoint client** Redis trả về qua `CLUSTER SLOTS`/`CLUSTER SHARDS`/`MOVED`.
- [ ] `cluster-announce-ip`, `cluster-announce-port`, `cluster-announce-bus-port` khớp với bảng địa chỉ thực tế.
- [ ] `CLUSTER INFO`, `CLUSTER NODES` và phép thử `SET/GET` qua `redis-cli -c` cho kết quả mong đợi.
- [ ] File `nodes.conf` và dữ liệu cần lưu bền được đặt trên volume phù hợp; các thay đổi port/IP sau triển khai được quản lý có kế hoạch.
- [ ] ACL/TLS, giới hạn mạng, replication và số lượng master/replica đáp ứng yêu cầu vận hành; không coi cluster ba master trong lab là cấu hình sẵn sàng cao hoàn chỉnh.

## 9. Bài tập vận dụng

**Bài 1.** Một container Redis lắng nghe `6379` và bus `16379`. Docker publish `127.0.0.1:7002:6379` và `127.0.0.1:17002:16379` trên host B. Node A ở một host khác cần kết nối tới B. Nếu cấu hình `cluster-announce-ip <IP-host-B>`, `cluster-announce-port 7002` và `cluster-announce-bus-port 17002` thì có hoạt động không? Vì sao?

**Gợi ý:** Chưa đủ. Quy tắc publish chỉ bind vào loopback `127.0.0.1` của host B, vì vậy kết nối từ host A tới `IP-host-B:7002/17002` có thể bị từ chối. Phải thiết kế binding/forwarding, route và firewall để endpoint công bố được kết nối thực sự, đồng thời bảo vệ mạng.

**Bài 2.** Ứng dụng Java kết nối seed `redis-a.internal:7001` và lấy topology thành công. Khi truy vấn khóa ở node B, client nhận `MOVED 9001 172.18.0.4:6379` rồi timeout. Bạn cần kiểm tra gì trước?

**Gợi ý:** Kiểm tra announce của B, endpoint trong `CLUSTER SLOTS`/`CLUSTER SHARDS`, NAT mapping B (cổng client và bus), DNS/routing từ ứng dụng tới B. Seed node không thể thay thế khả năng truy cập node đích.

**Bài 3.** Vì sao lệnh `nc -vz host-b 17001` thành công chưa đủ để khẳng định Redis Cluster sẵn sàng phục vụ yêu cầu?

**Gợi ý:** Đây chỉ là phép thử TCP bus. Còn cần xác minh đường client TCP, giao thức Redis, topology/slot, trạng thái cluster, xác thực và chuyển hướng từ client cluster-aware.

### Ghi nhớ

Trong Redis Cluster, **địa chỉ công bố là một phần của giao thức khám phá topology**, còn cluster bus là **đường giao tiếp giữa các node**. Sau NAT, hãy cấu hình chính xác **IP công bố + cổng Redis công bố + cổng bus công bố**, bảo đảm endpoint đó có đường mạng thực sự từ nơi sử dụng, rồi kiểm chứng cả giao tiếp giữa các node lẫn chuyển hướng của client.
