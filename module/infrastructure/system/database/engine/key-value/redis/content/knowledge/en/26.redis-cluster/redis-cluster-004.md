# Tạo cụm và kiểm tra phân bổ slot

## 1. Vì sao cần tạo Redis Cluster?

Redis có thể chạy dưới dạng một server đơn, một primary cùng các replica, hoặc **Redis Cluster** phân chia dữ liệu trên nhiều primary. Khi tập dữ liệu, số request hoặc nhu cầu sẵn sàng vượt khả năng một node, Cluster cho phép **sharding bằng hash slot** và kết hợp replica/failover trong cùng topology.

Ví dụ ứng dụng Java dùng Redis cho giỏ hàng, session, cache hồ sơ và bộ đếm:

~~~text
Java service
    |
    v
Redis Cluster
    +-- Primary A: một tập hash slot --> Replica A'
    +-- Primary B: một tập hash slot --> Replica B'
    +-- Primary C: một tập hash slot --> Replica C'
~~~

Trong bài này, mục tiêu không chỉ là chạy thành công lệnh tạo cụm. Người học cần xác nhận rằng **tất cả 16.384 hash slot đều được phân công**, biết node nào sở hữu slot, phân biệt replica với primary và kiểm tra Redis Cluster có thể định tuyến key đúng hay không. Một cụm báo `cluster_state:ok` là điều kiện rất hữu ích, nhưng chưa đủ để kết luận dữ liệu hoặc tải thực tế được chia đều.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sơ đồ Redis Cluster với primary, replica, cluster bus và **16.384 slot**.
2. Tạo lab sáu Redis node gồm ba primary, mỗi primary có một replica.
3. Dùng `redis-cli --cluster create`, `--cluster check` và các lệnh `CLUSTER INFO`, `NODES`, `SHARDS`, `SLOTS`, `KEYSLOT`.
4. Phân biệt **phân bổ slot** với **phân bố số key, dung lượng RAM và lưu lượng thực tế**.
5. Hiểu tính slot từ CRC16 và hash tag `{...}`, đồng thời nhận diện lỗi `CROSSSLOT`, `MOVED` và `ASK`.
6. Kiểm tra slot coverage, replica mapping, Redis node ID và trạng thái link sau restart.
7. Viết Java Lettuce cluster-aware client và biết những lỗi thiết kế thường gặp.
8. Lập checklist triển khai, an toàn mạng, monitoring và các bài thử thao tác trên **lab riêng**.

## 2. Redis Cluster phân chia dữ liệu bằng 16.384 hash slot

Không giống một Redis standalone có toàn bộ keyspace trong một instance, Cluster ánh xạ mỗi key vào một slot nguyên trong khoảng:

\[
0\leq \operatorname{slot}(key)\leq 16383.
\]

Tổng số slot:

\[
2^{14}=16\,384.
\]

Mỗi hash slot được gán cho **một primary chịu trách nhiệm phục vụ key thuộc slot đó** trong một trạng thái cluster ổn định. Replica sao chép dữ liệu của primary tương ứng để hỗ trợ khôi phục.

~~~text
0                                                           16383
|-----------------|-------------------|----------------------|
|  Primary A      |   Primary B       |   Primary C          |
|  slot range A   |   slot range B    |   slot range C       |
|-----------------|-------------------|----------------------|
    Replica A'         Replica B'            Replica C'
~~~

Các đoạn slot trong sơ đồ chỉ mang tính minh họa. Một primary không nhất thiết chỉ sở hữu **một dải liên tục**; sau resharding, nó có thể sở hữu nhiều khoảng không liền nhau.

### Những ý niệm không được nhầm

- **Slot không phải key.** Một slot có thể chứa 0, 1 hoặc rất nhiều key.
- **Slot không phải replica.** Replica sao chép primary, không nhận một tập slot độc lập để phục vụ write.
- **Slot không phải logical database.** Redis Cluster thường chỉ dùng DB 0; `SELECT` sang DB khác không phải cơ chế phân chia key.
- **Slot không phải ổ đĩa hay phân vùng vật lý.** Redis phân phối key theo ánh xạ logic slot → primary.

## 3. Key được ánh xạ tới slot bằng cách nào?

Đối với một key không có hash tag đặc biệt, Redis Cluster tính:

\[
\operatorname{slot}(key)
=\operatorname{CRC16}(key)\bmod16384.
\]

Trong đó dữ liệu đem hash là **dãy byte của tên key**, không phải nội dung value. Vì vậy `cart:42` và `cart:43` có thể nằm hai slot khác nhau; thêm value lớn vào key không làm đổi slot của nó.

### Hash tag: ngoại lệ quan trọng

Redis Cluster hỗ trợ cú pháp chứa chuỗi trong dấu ngoặc nhọn:

~~~text
cart:{customer42}:meta
cart:{customer42}:items
~~~

Với hash tag hợp lệ, Redis hash phần **`customer42`** thay vì toàn bộ tên key, giúp hai key cùng slot:

\[
\operatorname{slot}(\texttt{cart:\{customer42\}:meta})
=\operatorname{slot}(\texttt{cart:\{customer42\}:items}).
\]

Điều này đặc biệt hữu ích khi phải dùng thao tác nhiều key hoặc Lua/Functions đòi hỏi các key **cùng slot**.

**Không gắn cùng một tag cho mọi key** như `{all}` nếu muốn sharding: tất cả các key đó sẽ rơi vào **một slot duy nhất**, tạo hotspot dù cụm có nhiều primary.

## 4. Topology lab sáu node: ba primary và ba replica

Một cấu hình thực hành phổ biến:

| Thành phần | Node Redis lab | Vai trò sau khi tạo cụm |
|---|---|---|
| Redis 1 | `127.0.0.1:7000` | Một trong ba primary/replica theo phân công |
| Redis 2 | `127.0.0.1:7001` | Một trong ba primary/replica theo phân công |
| Redis 3 | `127.0.0.1:7002` | Một trong ba primary/replica theo phân công |
| Redis 4 | `127.0.0.1:7003` | Một trong ba primary/replica theo phân công |
| Redis 5 | `127.0.0.1:7004` | Một trong ba primary/replica theo phân công |
| Redis 6 | `127.0.0.1:7005` | Một trong ba primary/replica theo phân công |

Sau lệnh tạo cụm với `--cluster-replicas 1`, công cụ sẽ cố phân phối thành **ba primary và một replica cho mỗi primary**. **Đừng hard-code** giả định “7000–7002 chắc chắn là primary” trong code hoặc runbook: đọc lại mapping thực tế từ `CLUSTER NODES` / `CLUSTER SHARDS`.

### Tại sao không chỉ hai server?

Một lab hai server không đại diện đầy đủ cho mô hình Redis Cluster có nhiều primary chịu trách nhiệm các slot và failover. Với sáu instance trong **một máy**, người học có thể quan sát sharding và replication, nhưng **không có khả năng chống mất cả máy**. Production cần phân bố node và replica qua các failure domain phù hợp.

## 5. Hai loại port: dữ liệu và cluster bus

Một Redis Cluster node cần **kênh client** và **kênh cluster bus** để giao tiếp nội bộ với các node khác.

Với cổng dữ liệu mặc định/được chọn là `7000`, trong cấu hình thông thường bus port mặc định là:

\[
7000+10000=17000.
\]

Ví dụ lab:

| Client port | Bus port mặc định |
|---:|---:|
| 7000 | 17000 |
| 7001 | 17001 |
| 7002 | 17002 |
| 7003 | 17003 |
| 7004 | 17004 |
| 7005 | 17005 |

Bus port có thể được cấu hình riêng bằng các tham số Cluster phù hợp. Không xem phép cộng 10.000 là bất biến khi node đã cấu hình custom bus port.

### Cảnh báo mạng

- Client (ứng dụng Java, `redis-cli`) truy cập cổng dữ liệu.
- Các Redis node cần liên lạc qua **cổng bus** và endpoint được announce.
- Chỉ mở **đúng những port cần thiết** giữa các node/ứng dụng.
- Không phơi cluster bus hoặc Redis data port ra Internet công cộng.
- Redis Cluster với NAT, Docker port mapping hoặc Kubernetes cần xử lý announce IP/port chính xác.

Một node có thể trả lời `PING` qua cổng dữ liệu nhưng **không gia nhập cụm ổn định** nếu các cổng bus bị firewall chặn.

## 6. Yêu cầu trước khi bắt đầu lab

Ví dụ bên dưới dành cho **máy Linux/WSL hoặc môi trường POSIX có cài `redis-server`, `redis-cli`**, với sáu cổng trên loopback.

Điều kiện:

1. Các cổng `7000..7005` và `17000..17005` chưa bị dịch vụ khác chiếm.
2. Mỗi Redis instance dùng **thư mục dữ liệu riêng**.
3. Không có instance nào chứa dữ liệu cần giữ lại.
4. Redis version hỗ trợ Redis Cluster và công cụ `redis-cli --cluster` tương thích.
5. Quyền tạo thư mục, ghi RDB/AOF/nodes config và mở loopback port.
6. Có RAM/disk đủ cho sáu tiến trình Redis.
7. Không dùng địa chỉ production hoặc gán volume chứa key thật vào lab.

**Phạm vi an toàn:** bài này mô tả các lệnh để người học chạy trên **Redis lab riêng**. Không thực thi `--cluster create` hoặc thao tác reset/reshard trên Redis đang phục vụ ứng dụng thật.

## 7. Mỗi node phải có redis.conf và đường dẫn dữ liệu riêng

Một mẫu cấu hình cho node 7000:

~~~conf
port 7000
bind 127.0.0.1
protected-mode yes

cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 5000
cluster-announce-ip 127.0.0.1
cluster-announce-port 7000
cluster-announce-bus-port 17000

appendonly yes
dir /path/to/redis-cluster-lab/7000
logfile /path/to/redis-cluster-lab/7000/redis.log
daemonize yes
~~~

**Thay** `/path/to/...` bằng một đường dẫn local thật và lặp lại cấu hình cho từng port.

### Vì sao phải tách thư mục?

Mỗi node cần giữ:

- `nodes.conf` do Redis tự quản lý, chứa node ID và thông tin cluster.
- AOF/RDB persistence riêng, không ghi đè file của node khác.
- Logs riêng để xác định node gặp lỗi.

Nếu sáu instance ghi cùng `nodes.conf` hoặc AOF vào một thư mục, trạng thái cluster và dữ liệu có thể bị ghi đè/xung đột.

### Không tự chỉnh sửa nodes.conf

`cluster-config-file nodes.conf` **không phải file cấu hình người dùng chỉnh bằng tay**. Redis quản lý file này khi node gặp peers, nhận slot, thay vai trò hoặc topology thay đổi. Hãy cấu hình tham số trong `redis.conf`, dùng các lệnh Cluster được hỗ trợ và giữ metadata node qua restart.

## 8. Tạo sáu cấu hình trong một lab Linux/WSL

Đoạn Bash sau chỉ tạo thư mục lab và file cấu hình tại `$HOME/redis-cluster-lab`, rồi khởi động sáu tiến trình Redis **trên loopback**. Đọc kỹ và chỉ chạy khi các cổng chưa có dữ liệu cần bảo vệ.

~~~bash
set -eu
base="$HOME/redis-cluster-lab"
mkdir -p "$base"

for port in 7000 7001 7002 7003 7004 7005; do
  dir="$base/$port"
  bus=$((port + 10000))
  mkdir -p "$dir"

  cat > "$dir/redis.conf" <<EOF
port $port
bind 127.0.0.1
protected-mode yes
daemonize yes
cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 5000
cluster-announce-ip 127.0.0.1
cluster-announce-port $port
cluster-announce-bus-port $bus
appendonly yes
dir "$dir"
logfile "$dir/redis.log"
EOF

  redis-server "$dir/redis.conf"
done
~~~

Kiểm tra sáu tiến trình:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  echo "checking $port:"
  redis-cli -h 127.0.0.1 -p "$port" PING
done
~~~

Nếu đều có phản hồi `PONG`, các tiến trình đã lắng nghe. **Nhưng chưa có nghĩa cụm đã được tạo**, vì chúng lúc này là các Redis node Cluster chưa được gán slot.

### Lưu ý WSL, Docker và máy khác

Loopback `127.0.0.1` hợp lý khi sáu Redis process cùng một network namespace. Nếu mỗi node chạy trong container/pod riêng, `127.0.0.1` trỏ về **chính container đó** và không dùng được để quảng bá địa chỉ tới các node khác. Khi đó phải dùng network nội bộ, announce IP/port có thể truy cập lẫn nhau và quy trình deployment tương ứng; không copy nguyên script localhost rồi mong Cluster chạy xuyên container.

## 9. Tạo cluster bằng redis-cli --cluster create

Khi sáu Redis node còn trống, chạy:

~~~bash
redis-cli --cluster create \
  127.0.0.1:7000 \
  127.0.0.1:7001 \
  127.0.0.1:7002 \
  127.0.0.1:7003 \
  127.0.0.1:7004 \
  127.0.0.1:7005 \
  --cluster-replicas 1
~~~

Công cụ thường:

1. Kiểm tra các node có đủ điều kiện tạo cluster, không chứa cấu hình/dữ liệu xung đột.
2. Phân nhóm thành **ba primary** và phân công replica.
3. Phân bổ tổng **16.384 slot** cho các primary.
4. Cho các node nhận biết nhau và hình thành topology.
5. Trình bày kế hoạch phân công rồi yêu cầu xác nhận.
6. Kiểm tra lại tình trạng cuối khi các node hội tụ.

Đọc output trước khi gõ `yes`. Tùy công cụ/phiên bản có thể dùng `--cluster-yes` để xác nhận tự động, nhưng **không nên** dùng nó khi đang kiểm tra thủ công một cụm chưa chắc là lab.

### Không áp dụng create trên node đã có dữ liệu

Không dùng lệnh tạo cụm để “nâng cấp tại chỗ” một Redis production đang lưu key. Quá trình chuyển từ standalone sang Cluster là **migration có kế hoạch**, không phải một lệnh `--cluster create` có thể chạy tùy ý trên instance chứa dữ liệu thật.

## 10. Xác nhận cụm đủ 16.384 slot

Trên một node của lab:

~~~bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
~~~

Kết quả khỏe thường có các giá trị tương tự:

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
~~~

### Ý nghĩa từng trường

| Field | Cách hiểu |
|---|---|
| `cluster_state:ok` | Node đang coi cluster đáp ứng điều kiện sẵn sàng theo đánh giá của nó |
| `cluster_slots_assigned` | Số slot đã được gán chủ |
| `cluster_slots_ok` | Số slot được coi hoạt động bình thường |
| `cluster_slots_pfail` | Số slot liên quan trạng thái node bị nghi lỗi |
| `cluster_slots_fail` | Số slot liên quan trạng thái node thất bại |
| `cluster_known_nodes` | Tổng số node Redis được biết trong topology |
| `cluster_size` | Số primary đang phục vụ slot theo đánh giá của cluster |

Với lab sáu node, mục tiêu là `16384 assigned`, `16384 ok`, `0 pfail/fail`, `6 known nodes`, `3 size`. Nhưng **đây là dữ liệu mẫu**, không phải cột giá trị cứng cho mọi thời điểm: trong failover hoặc resharding, các trường có thể tạm thay đổi.

## 11. Kiểm tra bằng redis-cli --cluster check

~~~bash
redis-cli --cluster check 127.0.0.1:7000
~~~

Công cụ sẽ kết nối và đọc metadata cluster, hiển thị:

- Các primary và replica hiện có.
- Khoảng slot thuộc từng primary.
- Tình trạng slot coverage.
- Một số tình trạng xung đột/mismatch hoặc slot đang chuyển.
- Kết luận dạng **all 16384 slots covered** nếu cluster phân bổ đầy đủ.

**Không suy ngược** chỉ từ `cluster_state:ok` rằng mọi node đều đang phục vụ request Java theo đúng SSL/ACL, rằng dữ liệu đồng đều hoặc rằng lag replica bằng 0. `--cluster check` xác nhận chủ yếu tính hợp lệ của cấu trúc Cluster và slot allocation theo khả năng của công cụ.

### Mẹo khi kết quả khác nhau giữa các node

Nếu truy vấn `CLUSTER INFO` ở 7000 và 7001 cho kết quả tạm khác nhau, cần xem cluster đang trong giai đoạn hội tụ, có network partition, cluster bus chưa thông hoặc node chưa biết đủ peers không. Không tự dùng `CLUSTER RESET HARD` để “đồng bộ lại” node production.

## 12. CLUSTER NODES: xem vai trò, slot và liên kết

~~~bash
redis-cli -p 7000 CLUSTER NODES
~~~

Định dạng mỗi dòng thường chứa:

~~~text
<node-id> <endpoint> <flags> <master-id> <ping> <pong> <epoch> <link-state> [slots...]
~~~

Ví dụ mô phỏng, rút gọn:

~~~text
nodeA 127.0.0.1:7000@17000 myself,master - ... connected 0-5460
nodeB 127.0.0.1:7001@17001 master - ... connected 5461-10922
nodeC 127.0.0.1:7002@17002 master - ... connected 10923-16383
nodeD 127.0.0.1:7003@17003 slave nodeA ... connected
nodeE 127.0.0.1:7004@17004 slave nodeB ... connected
nodeF 127.0.0.1:7005@17005 slave nodeC ... connected
~~~

Các từ `nodeA`/`nodeB` chỉ là **placeholder**, node ID thật là chuỗi định danh do Redis tạo. Các khoảng slot cũng chỉ là một cách chia ví dụ, không phải quy tắc gán cố định theo số port.

### Cách đọc

- `myself`: node mà lệnh được gửi tới.
- `master`: primary.
- `slave`/replica: bản sao của primary có ID nằm ở cột master ID.
- `connected`: trạng thái cluster link.
- `fail?`, `fail` hoặc các flags khác: node đang bị nghi lỗi/đánh dấu lỗi.
- `0-5460`: ví dụ một dải slot mà primary sở hữu.
- `@17000`: cluster bus port được công bố theo dạng endpoint/version tương ứng.

Không tự parse `CLUSTER NODES` bằng `split(" ")` đơn giản rồi giả định số lượng field/dải slot bất biến. Để ứng dụng khám phá topology, nên dùng cluster-aware client hoặc `CLUSTER SHARDS` thay vì tự thiết kế parser production.

## 13. Phân bổ đều slot: tính toán để đối chiếu

Với ba primary:

\[
\frac{16384}{3}=5461\text{ dư }1.
\]

Một cách chia **gần đều** có thể là:

| Primary giả định | Dải slot minh họa | Số slot |
|---|---|---:|
| A | 0–5460 | 5.461 |
| B | 5461–10922 | 5.462 |
| C | 10923–16383 | 5.461 |
| Tổng | 0–16383 | **16.384** |

Không được đếm nhầm hai đầu khoảng. Số slot của đoạn `a..b` là:

\[
b-a+1.
\]

Ví dụ từ 0 đến 5460 chứa **5.461 slot**, không phải 5.460.

### Có nhất thiết mỗi primary có đúng 5.461 slot?

Không. Khi cụm được reshard hoặc thêm/bớt node, số slot sở hữu có thể lệch đáng kể. Cân bằng số slot còn phụ thuộc mục tiêu vận hành; không nên sửa mapping thủ công chỉ vì hai primary chênh nhau một slot.

## 14. CLUSTER SHARDS: cách xem topology có cấu trúc

Với Redis phiên bản hỗ trợ `CLUSTER SHARDS`, trên một node:

~~~redis
CLUSTER SHARDS
~~~

Kết quả có cấu trúc các **shard**, mỗi shard gồm:

- Một hay nhiều khoảng slot.
- Các node thuộc shard.
- Node ID, vai trò primary/replica, endpoint/port và trạng thái liên quan.

### Vì sao nên biết SHARDS?

- Phân biệt cấu trúc **slot range** và nhóm **primary cùng replicas**.
- Hữu ích khi tạo công cụ quan sát cluster hiện đại.
- Định dạng máy đọc thuận tiện hơn việc suy mọi thứ từ một chuỗi `CLUSTER NODES`.

Trong Redis 7+, `CLUSTER SHARDS` là giao diện quan trọng để client lấy thông tin topology. Trên Redis cũ, lệnh này có thể chưa có; khi đó dùng `CLUSTER SLOTS` và `CLUSTER NODES` theo khả năng phiên bản.

### Không nhầm replica với slot owner độc lập

Khi một shard có một primary và một replica, **dải slot thuộc primary**; replica copy dữ liệu phục vụ failover/đọc theo chính sách. Đếm replica là một primary sở hữu slot mới sẽ dẫn tới kết luận sai về tổng số slot.

## 15. CLUSTER SLOTS: danh sách các khoảng slot

~~~redis
CLUSTER SLOTS
~~~

Lệnh trả các khoảng slot, kèm endpoint primary và replicas tương ứng. Ví dụ về ngữ nghĩa:

~~~text
startSlot endSlot primaryEndpoint replicaEndpoint ...
0         5460     nodeA           nodeD
5461      10922    nodeB           nodeE
10923     16383    nodeC           nodeF
~~~

Kết quả thật là cấu trúc RESP (nested arrays), không phải bảng text chính xác như ví dụ. `CLUSTER SLOTS` được hỗ trợ rộng rãi và vẫn hữu ích, dù các phiên bản mới ưu tiên `CLUSTER SHARDS` cho metadata topology phong phú hơn.

### Kiểm tra coverage bằng ranges

1. Lấy tất cả range primary sở hữu.
2. Đối chiếu mỗi slot **0..16383** có đúng một owner ở trạng thái ổn định.
3. Không có gap hay overlap không hợp lệ.
4. Kiểm tra replicas thuộc đúng primary mong muốn.

Đang reshard, một số slot có thể được đánh dấu `migrating`/`importing`; không áp logic “một trạng thái tĩnh tuyệt đối” giữa quá trình thay đổi có kiểm soát.

## 16. CLUSTER KEYSLOT: xác minh key rơi vào đâu

Lệnh:

~~~redis
CLUSTER KEYSLOT "lab:cluster:cart:42"
CLUSTER KEYSLOT "lab:cluster:cart:43"
~~~

trả một số trong khoảng `0..16383`. Muốn xác định key thực sự **sẽ được route tới đâu**, lấy slot trả về rồi đối chiếu với `CLUSTER SHARDS` / `CLUSTER SLOTS`.

### Kiểm tra hash tag

~~~redis
CLUSTER KEYSLOT "lab:cart:{42}:meta"
CLUSTER KEYSLOT "lab:cart:{42}:items"
CLUSTER KEYSLOT "lab:cart:{99}:meta"
~~~

Hai lệnh đầu **phải trả cùng slot** khi hash tag `{42}` được parse hợp lệ. Key có `{99}` thường nhận slot khác, nhưng luôn có thể xác nhận bằng lệnh thay vì tự đoán số slot từ chữ số `99`.

**Đừng nhầm CLUSTER KEYSLOT với câu hỏi key đã tồn tại chưa.** Lệnh tính slot theo tên key; kể cả key chưa được tạo, nó vẫn trả slot dự kiến.

## 17. redis-cli -c: chuyển hướng tới primary sở hữu slot

Kết nối đến một node bất kỳ:

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000 SET lab:cluster:demo "hello"
redis-cli -c -h 127.0.0.1 -p 7000 GET lab:cluster:demo
~~~

Tùy slot của `lab:cluster:demo`, primary 7000 có thể **không phải owner**. Khi bật tùy chọn `-c`, `redis-cli` hỗ trợ chuyển hướng theo thông tin `MOVED`/`ASK` phù hợp trong Redis Cluster.

Nếu không bật cluster mode:

~~~bash
redis-cli -h 127.0.0.1 -p 7000 GET lab:cluster:demo
~~~

và key thuộc node khác, bạn có thể thấy:

~~~text
(error) MOVED <slot> <host>:<port>
~~~

**Đây không phải hỏng key hoặc Redis bị mất dữ liệu.** Nó thông báo client cần gửi lệnh tới node sở hữu slot.

### Điều kiện thực tế

Endpoint được Redis trả trong `MOVED` phải có thể kết nối từ client. Cluster chạy trong Docker/NAT với announce IP sai có thể khiến `redis-cli -c` nhận đúng redirect nhưng không kết nối được địa chỉ đích.

## 18. CROSSSLOT: thao tác nhiều key có giới hạn

Hai key ở hai hash slot khác nhau thường không thể tham gia một thao tác Redis Cluster **đa-key nguyên tử** trên một node.

~~~redis
MGET lab:cart:{42}:meta lab:cart:{99}:meta
~~~

Nếu hai key thuộc **hai slot khác nhau**, server có thể trả:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

Một số cluster-aware client có tính năng **scatter/gather** cho một số thao tác đọc/ghi độc lập bằng cách chia thành nhiều lệnh; đó là tính năng client, **không biến một MGET đa-slot thành lệnh nguyên tử trên Redis**.

### Cách sửa khi nghiệp vụ cần các key cùng slot

~~~redis
MGET lab:cart:{42}:meta lab:cart:{42}:items
~~~

Hai key cùng hash tag `{42}` nên có chung slot. Trong ví dụ này, giá trị phải là String nếu muốn `MGET` có kết quả đúng nghĩa, và cần lưu ý nếu key không tồn tại thì kết quả từng phần có thể là nil.

Không gộp tất cả giỏ hàng vào một tag `{cart}`; một slot nóng sẽ khiến nhiều node còn lại không chia sẻ được tải.

## 19. Lua/Functions và transaction cũng phải tôn trọng slot

Các cơ chế như:

~~~redis
MULTI
SET cart:{42}:meta "active"
SET cart:{42}:counter "1"
EXEC
~~~

hoặc Lua script nhận nhiều `KEYS` cần mọi key liên quan đặt đúng slot khi vận hành trên Redis Cluster.

Một script:

~~~lua
local a = redis.call("GET", KEYS[1])
local b = redis.call("GET", KEYS[2])
return {a, b}
~~~

được gọi với:

~~~text
KEYS[1] = lab:cart:{42}:meta
KEYS[2] = lab:cart:{42}:counter
~~~

để thỏa điều kiện cùng slot. Không giấu tên key trong `ARGV` rồi tự ghép chuỗi tên key ở Lua nhằm “tránh” kiểm tra routing; Redis cần biết phạm vi key để vận hành Cluster đúng.

### Không dùng hash tag để vượt giới hạn về tài nguyên

Hash tag giúp đưa **những key thực sự cần thao tác cùng nhau** về một slot. Nó không làm server thực hiện distributed transaction giữa các shard, và cũng không bảo đảm rằng tải của slot đó được cân bằng.

## 20. Phân bổ slot khác với phân bổ số key thực tế

Giả sử ba primary có gần bằng nhau số slot:

~~~text
Primary A: 5.461 slot
Primary B: 5.462 slot
Primary C: 5.461 slot
~~~

Nhưng dataset có thể là:

~~~text
Primary A: 1.000.000 key, đa số value lớn
Primary B:    50.000 key, value nhỏ
Primary C:    30.000 key, value nhỏ
~~~

Tại sao?

- Số key trong từng slot không đồng đều theo phân phối input.
- Một vài key lớn hoặc **hot key** chiếm phần lớn RAM/QPS.
- Các hash tag vô tình gom nhiều key vào ít slot.
- Pattern truy cập, TTL và eviction khác nhau.
- Slot allocation cân bằng theo **số slot** chứ không đo tự động chi phí từng key.

**Kết luận quan trọng:** thấy `cluster_slots_assigned:16384` và mỗi primary khoảng 5.461 slot **không chứng minh** bộ nhớ, số key hoặc CPU/QPS cân bằng.

## 21. Kiểm tra dung lượng và tải trên từng primary

Trên **mỗi node thực sự giữ role primary**, dùng các lệnh quan sát phù hợp:

~~~redis
INFO memory
INFO keyspace
INFO stats
INFO commandstats
DBSIZE
ROLE
~~~

Cần hiểu:

- `DBSIZE` trên một node Cluster mô tả keyspace của **node được hỏi**, không tự cộng mọi shard.
- `INFO keyspace` và `INFO memory` giúp hiểu số key và RAM cục bộ.
- `INFO commandstats` cung cấp thống kê command trên node, không thể thay cho số liệu latency end-to-end.
- Replica có thể có số key gần primary nhưng không được tính là một **shard dữ liệu độc lập** khi so tổng dataset.

Một dashboard có thể cộng dữ liệu từ các **primaries** để ước lượng toàn Cluster, nhưng phải xử lý failover/reshard để tránh **đếm trùng replicas** hoặc đếm node cũ bị demote.

## 22. Đếm số key thuộc một hash slot

Redis có lệnh:

~~~redis
CLUSTER COUNTKEYSINSLOT <slot>
~~~

Ví dụ sau khi biết slot:

~~~redis
CLUSTER KEYSLOT lab:cart:{42}:meta
~~~

Giả sử kết quả **minh họa** là `1234`, sau đó gửi tới **node sở hữu slot 1234**:

~~~redis
CLUSTER COUNTKEYSINSLOT 1234
~~~

Đây là số key local thuộc slot đó trên node được hỏi. Nếu gửi tới node không sở hữu slot, kết quả có thể không phản ánh tổng số key Cluster trong slot đó. Cần xác định owner bằng `CLUSTER SHARDS`/`NODES` trước.

### Lấy một số key theo slot để chẩn đoán

~~~redis
CLUSTER GETKEYSINSLOT 1234 10
~~~

Lệnh chỉ lấy **tối đa 10 key** thuộc slot 1234 từ node được hỏi, không phải một lệnh paging ổn định trên mọi key. Chỉ dùng để kiểm tra/điều phối phù hợp, tránh đưa trực tiếp vào workflow quét dữ liệu không giới hạn của ứng dụng.

### Đếm slot nhiều không có nghĩa ít key

Một slot có thể chứa hàng trăm nghìn key nếu ứng dụng dùng hash tag chung. Vì thế khi đo “slot hot”, cần xem **key count, RAM, bytes/value, QPS/latency và profile workload** cùng nhau.

## 23. CLUSTER INFO ok vẫn có thể có rủi ro nghiệp vụ

Một cluster có thể báo:

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
~~~

nhưng vẫn gặp:

- Một primary tiêu thụ 90% CPU hoặc RAM do hot key.
- Replica lag, chưa an toàn cho stale-sensitive reads.
- Client Java route sai vì slot map cũ hoặc announce IP không truy cập được.
- Credentials/TLS chỉ hợp lệ với một số node.
- Ghi đã ACK có thể mất sau failover do replication async.
- Transaction nhiều key khác slot trả `CROSSSLOT`.
- Một app xử lý timeout bằng retry `INCR` gây đếm lặp.

### Cách kiểm chứng nhiều tầng

**Tầng cluster:** 16.384 slot covered, role/replica đúng, cluster bus và node flags ổn.

**Tầng dữ liệu:** key test định tuyến đúng, type/TTL/persistence phù hợp.

**Tầng ứng dụng:** Java cluster-aware client đọc/ghi qua redirect, xử lý retry/idempotency.

**Tầng vận hành:** CPU/RAM/network/replica lag có headroom, alert và backup/DR sẵn sàng.

## 24. Kiểm tra bản sao: primary nào được replica nào theo dõi?

Cluster không chỉ chia slot. Với `--cluster-replicas 1`, cần xác minh một replica theo từng primary, thay vì chỉ thấy sáu process chạy.

Trên một node:

~~~redis
CLUSTER NODES
CLUSTER SHARDS
~~~

Trên từng instance:

~~~redis
ROLE
INFO replication
~~~

Đối với một replica trong Cluster, có thể thấy:

~~~text
role:slave
master_host:127.0.0.1
master_port:7001
master_link_status:up
master_sync_in_progress:0
~~~

Các tên field `master_*` và `slave_*` vẫn được Redis sử dụng trong output của nhiều phiên bản dù bài học gọi là **primary/replica**.

### Xác nhận ba điểm

1. Mỗi primary đều có replica phù hợp.
2. Replica có **link ổn định** với primary đúng.
3. Replica đã qua giai đoạn sync và bắt kịp theo mức yêu cầu khi bắt đầu dùng cho đọc/failover.

Với lab sáu Redis cùng một host, mất cả host sẽ làm **mất cả primary và replica**. Một replica ở cùng máy chỉ giúp mô phỏng topology/failover trong phạm vi tiến trình, không tạo HA đa máy thực.

## 25. Vì sao phải kiểm tra node ID chứ không chỉ port?

Mỗi node Redis Cluster có một **node ID** gắn với trạng thái cluster của nó. Trong `CLUSTER NODES`, node ID là định danh quan trọng để:

- Biết slot thuộc primary nào.
- Xác định replica đang theo node ID nào.
- Nhận diện node cũ sau restart.
- Thực hiện các thao tác quản trị slot/reshard/failover có kiểm soát.

### Restart bình thường

Nếu node được khởi động lại với **thư mục/`nodes.conf` phù hợp**, nó có thể giữ identity và thông tin cluster cần thiết để rejoin. Nếu xóa `nodes.conf` tùy tiện rồi restart, node có thể trở thành một identity mới, gây xáo trộn topology và cần quy trình rejoin đặc biệt.

**Không coi việc đổi IP/port là đổi identity một cách mặc định**. Node ID và địa chỉ được công bố là những khái niệm khác nhau.

### Cảnh báo

Không chỉnh tay node ID trong file `nodes.conf`. Nếu cần thay node, đổi host hoặc reset thành viên Cluster, phải làm theo quy trình thêm/xóa node tương ứng và đảm bảo slot/replica ownership đã được xử lý.

## 26. Lỗi cluster_state:fail khi slot chưa đủ

Một cluster chưa có đủ owner cho toàn bộ `0..16383` có thể ở trạng thái không phục vụ đầy đủ, tùy cấu hình coverage và tình trạng node.

Ví dụ:

~~~text
cluster_state:fail
cluster_slots_assigned:10923
cluster_slots_ok:10923
cluster_size:2
~~~

Đây là **ví dụ trạng thái lỗi**, không phải output mặc định của tạo cluster. Có thể xảy ra nếu chỉ có một phần slot được gán hoặc primary chịu trách nhiệm các slot khác không khả dụng.

### Xử lý theo thứ tự

1. Xem `CLUSTER INFO` trên các node.
2. Xem `CLUSTER NODES` để biết slot nào/primary nào thiếu.
3. Kiểm tra cluster bus/network và membership.
4. Kiểm tra node sở hữu slot có đang lỗi hay chưa hội tụ.
5. Nếu đang tạo mới, xác minh `redis-cli --cluster create` đã hoàn tất.
6. Nếu sau failure, xác định khả năng replica được promote và dữ liệu sẵn có.

**Không** tự phát lệnh `CLUSTER ADDSLOTS` lên một node bất kỳ để “đủ 16.384” trên production. Slot ownership phải tương thích với dữ liệu hiện có, history, replica và topology đã được điều phối.

## 27. Vai trò của cluster-require-full-coverage

Redis Cluster có cấu hình liên quan đến yêu cầu **mọi slot phải có coverage** để cluster tiếp tục phục vụ:

~~~conf
cluster-require-full-coverage yes
~~~

Khi bật yêu cầu coverage đầy đủ, thiếu slot/node có thể khiến cluster từ chối phục vụ nhiều request để tránh rủi ro hành vi không nhất quán. Một số triển khai có thể đặt `no` nhằm cho phép những slot còn hoạt động vẫn được phục vụ trong sự cố.

### Đánh đổi

| Chính sách | Lợi ích tiềm năng | Rủi ro |
|---|---|---|
| Yêu cầu full coverage | Cơ chế fail-fast rõ khi cluster không đủ slot | Có thể giảm availability cho cả những slot vẫn khỏe |
| Không yêu cầu full coverage | Một phần slot khỏe có thể tiếp tục phục vụ | Ứng dụng có thể nhận trạng thái thành công một phần, khó xử lý các workflow nhiều key |

Không đổi chính sách này như cách né nguyên nhân một node mất kết nối. Phải biết ứng dụng xử lý **partial availability** và lỗi của từng slot ra sao.

## 28. Lỗi “node not empty” khi tạo cụm

`redis-cli --cluster create` thường yêu cầu các node tham gia ở trạng thái phù hợp, đặc biệt không chứa dữ liệu/slot ownership xung đột.

Nếu gặp lỗi kiểu:

~~~text
Node ... is not empty
~~~

hãy kiểm tra:

- Node đã từng tham gia cluster trước đó chưa?
- Node có key ở DB 0 không?
- `nodes.conf` có lưu slot/node membership cũ không?
- Thư mục AOF/RDB đang nạp dữ liệu từ lab cũ không?
- Bạn có đang trỏ nhầm vào Redis production hoặc Redis do service khác quản lý không?

### Cách xử lý an toàn

Nếu thực sự cần tạo **một lab mới**, cách rõ ràng là dùng **instance mới với thư mục dữ liệu mới**, cổng riêng và cấu hình sạch. Không dùng `FLUSHALL` hoặc `CLUSTER RESET HARD` trên node chưa rõ chủ sở hữu dữ liệu. Việc reset cluster có thể làm mất metadata/identity và gây mất khả năng phục vụ nếu node là thành viên thật.

## 29. Lỗi node không bắt tay qua cluster bus

Một kịch bản quen thuộc trong Docker hoặc nhiều host:

~~~text
Java / redis-cli -> data port: PONG
Node A          -> cluster bus node B: connection refused/timeout
Cluster state   -> fail hoặc không hội tụ
~~~

Nguyên nhân:

- Bus port không được mở hoặc không được publish/route đúng.
- `cluster-announce-ip` trả địa chỉ chỉ đúng với node tự nó.
- Node trên subnet khác không đến được IP công bố.
- Firewall/ACL ở host hoặc cloud security group từ chối kết nối.
- Port mapping của data port không tương ứng bus port công bố.
- TLS/cluster bus encryption có cấu hình không đồng nhất.

### Nguyên tắc kiểm tra

Kiểm tra **từ từng node tới các peers** bằng đường mạng mà Redis sử dụng, không chỉ kiểm tra TCP từ laptop của người vận hành tới 7000. Chỉ có `PING` ở data port **không** khẳng định cluster bus hoạt động.

Không mở toàn bộ port Redis trên public Internet để thử sửa lỗi. Hãy dùng network riêng và tối thiểu hóa exposure.

## 30. Thêm node mới khác tạo cluster từ đầu

Sau khi cụm hoạt động, thêm một primary không đồng nghĩa Redis **tự dời ngay 1/4 slot** sang nó.

Quy trình thường gồm:

1. Khởi động node mới với config Cluster và thư mục sạch.
2. Thêm node vào membership, ví dụ dùng công cụ `redis-cli --cluster add-node` khi phù hợp.
3. Nếu node được thêm làm primary, thực hiện **reshard/move slot có kiểm soát** để nó thực sự sở hữu dữ liệu.
4. Nếu cần replica, đặt node theo primary mục tiêu theo công cụ/topology được hỗ trợ.
5. Đọc lại `CLUSTER SHARDS`, `CLUSTER INFO` và memory/load trước–sau.

### Ví dụ lệnh ở mức lab

~~~text
redis-cli --cluster add-node <new-host:new-port> <existing-host:existing-port>
redis-cli --cluster reshard <existing-host:existing-port>
~~~

Các placeholder trên phải được thay bằng endpoint lab. Lệnh `reshard` thường tương tác hỏi target node ID, số slot, source và điều kiện chuyển. **Không** chạy trên production nếu chưa có kế hoạch capacity, rollback và kiểm soát thời điểm.

### Vì sao slot có thể không cân bằng sau scale-out?

Node mới có thể ban đầu sở hữu **0 slot**. `cluster_known_nodes` tăng nhưng `cluster_size` hoặc slot distribution chưa đổi như mong muốn. Đó là lý do kiểm tra lại slot ownership sau thêm node là bắt buộc.

## 31. Resharding: di chuyển slot đồng nghĩa có thể di chuyển key

Khi chuyển một slot từ primary A sang primary B, Redis cần di chuyển các key thuộc slot đó và cập nhật cluster metadata. Trong quá trình chuyển, slot có thể ở trạng thái:

- `MIGRATING` trên node nguồn.
- `IMPORTING` trên node đích.

Client có thể gặp redirect `ASK` trong giai đoạn tạm thời, ngoài `MOVED` dùng cho slot owner chính thức.

~~~mermaid
flowchart LR
  J["Cluster-aware Java client"] --> A["Primary A: slot 5000 migrating"]
  A -->|"ASK một key đang chuyển"| B["Primary B: slot 5000 importing"]
  A -.->|"Sau khi hoàn tất, owner B"| C["MOVED/slot map B"]
  B --> C
~~~

Sơ đồ minh họa khái niệm, không mô tả đầy đủ mọi trường hợp redirect/key đang và chưa di chuyển.

### Khác biệt MOVED và ASK

| Redirect | Ý nghĩa | Hành động client |
|---|---|---|
| `MOVED slot host:port` | Slot có owner khác theo topology hiện hành | Gửi tới node phù hợp, cập nhật slot map |
| `ASK slot host:port` | Yêu cầu chuyển hướng **tạm** trong quá trình migration | Gửi `ASKING` tới node đích trước lệnh thích hợp, không coi đây là đổi owner vĩnh viễn |

Client cluster-aware thường xử lý những chi tiết này; ứng dụng không nên tự triển khai router chỉ bằng chuỗi regex trên lỗi Redis nếu đã có Lettuce/Jedis Cluster.

## 32. Java Lettuce: tạo RedisClusterClient

Ứng dụng Java nên dùng **cluster-aware client**, không dùng một `RedisClient` standalone kết nối cố định tới node 7000 rồi mong mọi key hoạt động.

Ví dụ với Lettuce và Redis Cluster lab:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

import java.time.Duration;
import java.util.List;

public class RedisClusterSlotsDemo {
    public static void main(String[] args) {
        List<RedisURI> seeds = List.of(
            RedisURI.create("redis://127.0.0.1:7000"),
            RedisURI.create("redis://127.0.0.1:7001"),
            RedisURI.create("redis://127.0.0.1:7002")
        );

        RedisClusterClient client = RedisClusterClient.create(seeds);
        ClusterTopologyRefreshOptions refresh =
            ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();
        client.setOptions(
            ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build()
        );

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                connection.sync();

            String keyA = "lab:cart:{42}:meta";
            String keyB = "lab:cart:{42}:items";

            redis.set(keyA, "active");
            redis.set(keyB, "3");

            System.out.println(redis.get(keyA)); // active
            System.out.println(redis.get(keyB)); // 3
            System.out.println(redis.mget(keyA, keyB));
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Bài học từ ví dụ

- Cấu hình **nhiều seed** giúp tăng khả năng khám phá topology lúc khởi động.
- Lettuce nhận biết slot ownership và định tuyến lệnh đến node phù hợp.
- `enablePeriodicRefresh` và adaptive refresh giảm khả năng giữ slot map lỗi thời khi failover/reshard.
- Hai key `{42}` cố ý cùng slot; lệnh nhiều key có thể được server xử lý khi contract khác cũng thỏa.
- Không hard-code replica hay primary theo port lab sau khi tạo cluster.

**Lưu ý:** API/options và hành vi reconnect phụ thuộc Lettuce version; trong production cần ACL, TLS, timeout, backpressure và chính sách retry/idempotency. Code chỉ là ví dụ học tập, không chạy benchmark hay failover.

## 33. Kiểm tra connection và quyền truy cập sau redirect

Một client cluster-aware có thể nhận `MOVED` hợp lệ nhưng fail khi kết nối đích nếu:

- Địa chỉ advertise nội bộ không thể truy cập từ JVM.
- Node đích thiếu TLS/ACL tương đương.
- Password/username khác nhau giữa các node.
- Cluster topology refresh không cập nhật node bị thêm/xóa.
- Hostname verification không phù hợp với certificate.
- Firewall chỉ mở 7000 nhưng các primary khác ở 7001/7002.

### Checklist Java client

1. Discovery từ seed node có đủ quyền đọc topology.
2. Client kết nối được **mọi primary** mà key có thể route tới.
3. Client có thể xử lý `MOVED`/`ASK` và refresh topology.
4. ACL và TLS hợp lệ trên các endpoint được advertise.
5. Khi failover, write không bị gửi mãi tới replica.
6. Timeout không tự chứng minh lệnh cũ chưa thực thi.
7. Phân loại lỗi `CROSSSLOT` là lỗi key design, không retry vô hạn.

Không tắt xác thực trên node đích chỉ vì Java không đi qua redirect được.

## 34. Redis Cluster có thể mất write đã ACK khi failover

Cluster có replica nhưng replication thông thường vẫn **bất đồng bộ**:

~~~text
T0 Client SET x 42 -> Primary A trả OK
T1 A chưa kịp replicate x=42 tới Replica A'
T2 A chết
T3 A' được promote phục vụ các slots của A
T4 Client GET x từ A' -> có thể thấy giá trị cũ/không có
~~~

Slot coverage có thể trở lại đầy đủ, song dữ liệu cuối vừa ACK có thể mất.

### Các giới hạn liên quan

- `WAIT` chờ xác nhận replication offset của một số replica nhưng không đồng nghĩa fsync mọi node.
- `WAITAOF` trên Redis có hỗ trợ cho phép chờ một số xác nhận AOF fsync, vẫn không phải transaction phân tán tuyệt đối.
- Redis Cluster failover và ràng buộc quorum giúp HA nhưng không thay thế nguồn dữ liệu có thẩm quyền khi không được phép mất commit.
- Khi client timeout sau một `INCR` hoặc `XADD *`, retry có thể tạo side effect lặp nếu lần đầu đã được áp dụng.

Cluster nên được nhìn nhận như **hệ thống sharding và HA với các ràng buộc nhất quán cụ thể**, không phải một distributed database hỗ trợ mọi giao dịch ACID xuyên shard.

## 35. Phân phối replica theo failure domain

Trong lab sáu node trên một máy:

~~~text
Host H:
  primary A/B/C
  replica A'/B'/C'
~~~

Nếu **Host H mất điện**, toàn bộ node biến mất. Cụm không có HA chống mất host.

Một thiết kế thực tế nên đặt:

- Primary và replica của cùng shard trên **host khác nhau**.
- Xem xét chia theo availability zone/rack để giảm common-mode failure.
- Theo dõi chi phí network giữa các zone và latency replication.
- Bảo đảm có đủ node/primary hoạt động để Cluster đạt điều kiện sẵn sàng.
- Không đặt toàn bộ replica trên cùng một host chỉ vì nó nhiều CPU.

**Replica giúp giảm rủi ro mất một Redis process/host khi bố trí phù hợp**, nhưng không tự là backup bất biến; xóa nhầm key hoặc dữ liệu sai vẫn được replication.

## 36. Cluster và persistence: bảo vệ những gì?

Mỗi primary/replica có thể cấu hình RDB/AOF và volume riêng. Trong lab:

~~~conf
appendonly yes
~~~

được bật để quan sát persistence, nhưng việc bật AOF **không** biến create cluster thành một backup/restore solution.

Những yếu tố cần thiết:

- Đĩa/volume bền vững trên các node.
- AOF/RDB và thời gian fsync phù hợp.
- Backup độc lập, có restore drill.
- Định nghĩa RPO/RTO cho từng failure domain.
- Giám sát replication lag và disk/CoW memory.
- Khi backup nhiều shard, hiểu rủi ro các snapshot chụp **không cùng mốc toàn cụm**.

Không xem một bản `dump.rdb` từ primary A là bản sao toàn bộ Redis Cluster. Nó chỉ chứa một phần dữ liệu của cluster tại thời điểm snapshot, theo quyền sở hữu slot và trạng thái node đó.

## 37. Kiểm tra sau restart từng node trong lab

Nếu cần xác minh node rejoin sau restart, chỉ làm trên lab:

1. Ghi một số key test vào các slot khác nhau.
2. Xác nhận `CLUSTER INFO` healthy và snapshot trạng thái `CLUSTER NODES`.
3. Dừng **một replica** theo cách kiểm soát, không dừng tất cả cùng lúc.
4. Khởi động lại nó với **cùng thư mục dữ liệu, config và `nodes.conf`**.
5. Kiểm tra node ID, replication link và đồng bộ.
6. Đọc lại các key thử nghiệm.

Sau đó mới cân nhắc thử failover có điều phối, không dùng mục đích học tập làm lý do phá cụm chung.

### Tại sao nodes.conf và volume quan trọng?

Nếu restart khiến node thay ID, mất persisted data hoặc announce sang địa chỉ khác, cluster có thể không nhận node như thành viên cũ. Một service đã tạo process lại thành công chưa chắc có topology đúng.

### Đọc gì sau restart?

~~~redis
CLUSTER INFO
CLUSTER NODES
ROLE
INFO replication
INFO persistence
~~~

Đặc biệt kiểm tra node trước đó là replica có còn theo **primary đúng** không, và có đang full resync làm ảnh hưởng tải không.

## 38. Các trường CLUSTER INFO phục vụ giám sát

Ngoài các trường cơ bản ở phần 10, Cluster có thể báo:

~~~text
cluster_current_epoch
cluster_my_epoch
cluster_stats_messages_sent
cluster_stats_messages_received
cluster_stats_messages_ping_sent
cluster_stats_messages_pong_received
...
~~~

Tên field, đơn vị và mức chi tiết có thể khác theo Redis version. Các **config epoch** hỗ trợ xác định tính mới/quyền sở hữu slot trong Cluster; không dùng epoch như số transaction ứng dụng.

### Metric tối thiểu nên đưa lên dashboard

| Nhóm | Cần quan sát |
|---|---|
| Slot coverage | Assigned/OK/PFAIL/FAIL |
| Membership | Known nodes, số primary/replica, flags fail |
| Cluster bus | Link state, message traffic và network errors |
| Tải từng primary | CPU, memory, key count, ops/s, latency |
| Replication | Offset gap, link status, full/partial sync |
| Client routing | `MOVED`, `ASK`, `CROSSSLOT`, timeouts |
| Persistence | RDB/AOF status, disk capacity |
| Application | p95/p99 latency, error rate, retry, cache hit |

Không chỉ đọc trung bình toàn cluster: một primary hot có thể gây latency cao cho một phần keyspace dù những primary khác dư tài nguyên.

## 39. Lỗi Redis Cluster không phải lúc nào cũng là lỗi slot

| Triệu chứng | Khả năng | Cách xác minh |
|---|---|---|
| `CLUSTERDOWN Hash slot not served` | Slot owner không khả dụng hoặc cluster chưa đủ coverage | `CLUSTER INFO`/`NODES`, bus/network |
| `MOVED` | Client gửi tới node không sở hữu slot | Dùng `redis-cli -c` hoặc cluster-aware Java |
| `ASK` | Slot/key trong quá trình di chuyển | Theo dõi migrating/importing, client ASKING |
| `CROSSSLOT` | Lệnh nhiều key thuộc các slot khác nhau | `CLUSTER KEYSLOT`, hash tag |
| `ERR This instance has cluster support disabled` | Node không bật `cluster-enabled yes` | Kiểm tra cấu hình instance |
| `READONLY` | Gửi ghi vào replica | Route write tới primary |
| Cluster bus timeout | Bus port/announce IP/firewall | Test connectivity giữa các Redis nodes |
| “Node is not empty” khi create | Key/slot/metadata cũ | Dùng instance lab mới, không reset bừa |
| `NOAUTH`/`NOPERM` | Auth/ACL sai, kể cả node redirect | Kiểm tra cấu hình quyền |
| Client không kết nối được node redirect | Redis announce địa chỉ không tới được | Sửa announce/network topology |
| Một node rất nóng dù slot đều | Hot key/hash tag/data skew | Phân tích RAM/CPU/ops và key schema |

**Phương pháp:** xác định lỗi thuộc **cluster topology**, **network**, **key design**, **client routing** hay **persistence/auth** rồi mới chỉnh cấu hình. Không có một lệnh reset nào sửa được mọi nguyên nhân.

## 40. Thiết kế key để tránh hot slot

Giả sử ứng dụng dùng:

~~~text
cache:{all}:product:1
cache:{all}:product:2
cache:{all}:product:3
...
~~~

Tất cả cùng hash tag `{all}`, nên cùng slot; dù 16.384 slot được phân đều, nhóm này gây **hot shard**.

Một cách khác cho key độc lập:

~~~text
cache:product:1
cache:product:2
cache:product:3
...
~~~

CRC16 hash toàn tên key giúp các key này có cơ hội phân tán qua nhiều slot. Nếu cần giữ nhiều key của **cùng một thực thể** trong một thao tác nguyên tử, dùng tag **theo thực thể**:

~~~text
cart:{user:42}:meta
cart:{user:42}:items
cart:{user:42}:version
cart:{user:43}:meta
cart:{user:43}:items
~~~

Các key của user 42 cùng slot; user 43 thường vào slot khác. Vẫn có khả năng có **hot user**: tất cả dữ liệu của một thực thể quá lớn không được tự chia nhỏ vì hash tag cố tình co-locate.

## 41. Chọn giữa co-location và phân tán

Đây là bài toán thiết kế trade-off:

| Mục tiêu | Cách chọn key | Đánh đổi |
|---|---|---|
| Phân tán cache của từng product | Key riêng, không tag chung | Multi-key product group khó giao dịch nguyên tử |
| Transaction nhiều key trong một cart | Dùng tag `{cartId}` | Một cart nóng dồn vào một slot |
| Tăng bộ đếm toàn cục | Một key hoặc cấu trúc riêng | Một hot key không được scale ngang tự động |
| Tăng nhiều counter độc lập | Sharded counters/bucket theo design | Khi đọc tổng phải aggregate và quản lý consistency |
| Phân tán tenant lớn | Phân vùng theo entity/bucket | Không thể dùng mọi lệnh đa-key trên nhiều slot |

Không chọn hash tag chỉ vì “trông có cấu trúc đẹp”: nó trực tiếp quyết định vị trí dữ liệu. Ngược lại, không bỏ hash tag nếu nghiệp vụ **bắt buộc** thực hiện atomic multi-key trên Redis Cluster.

## 42. Kiểm tra lại slot sau thay đổi key naming

Một refactor tên key có thể làm thay đổi slot:

~~~text
Trước:
  order:{42}:status
  order:{42}:items

Sau:
  order:42:status
  order:42:items
~~~

Hai key sau refactor **không còn được đảm bảo cùng slot**. Nếu ứng dụng dùng Lua, `MULTI/EXEC` hoặc `MGET` đa-key trên các key đó, có thể bắt đầu gặp `CROSSSLOT` sau deploy.

### Bài học migration

- Viết test `CLUSTER KEYSLOT` cho các nhóm key cần co-location.
- Nếu đổi key name, xem như **thay schema phân phối dữ liệu**, không chỉ đổi prefix.
- Lập kế hoạch migration/TTL/backfill, vì Redis không tự rename xuyên slot thành một giao dịch được bảo đảm.
- Khi chuyển giữa các slot, phải xử lý nguyên tử/consistency ở tầng ứng dụng nếu Redis không hỗ trợ operation đó.

Một bài kiểm thử key naming nhỏ có thể ngăn sự cố deployment lớn khi chuyển từ Redis standalone sang Redis Cluster.

## 43. Thực hành A — kiểm tra sáu node trước khi create

Trên **Redis lab**:

~~~bash
for p in 7000 7001 7002 7003 7004 7005; do
  redis-cli -h 127.0.0.1 -p "$p" PING
  redis-cli -h 127.0.0.1 -p "$p" CLUSTER INFO
done
~~~

**Câu hỏi:** sáu lệnh `PING` đều trả `PONG` đã chứng minh tất cả slot được phân công chưa?

**Đáp án:** chưa. `PING` chỉ chứng minh data endpoint hoạt động, còn `CLUSTER INFO` trước khi create có thể cho biết cluster chưa đủ slot hoặc chưa có topology hợp lệ. Cần chạy create, kiểm tra coverage và routing sau đó.

### Tiêu chí hoàn thành

- Sáu Redis instance được tạo từ sáu thư mục khác nhau.
- Không trùng data/bus ports.
- Chưa có dữ liệu cần bảo tồn trong những node được dự định tạo cụm.
- Có thể đọc trạng thái Cluster từ từng instance.

## 44. Thực hành B — tạo cụm ba primary, ba replica

~~~bash
redis-cli --cluster create \
  127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002 \
  127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005 \
  --cluster-replicas 1
~~~

**Câu hỏi:**

1. Có bao nhiêu primary sở hữu slot?
2. Có bao nhiêu replica?
3. Tổng slot Cluster phải là bao nhiêu?

**Đáp án kỳ vọng:** ba primary, ba replica; tổng **16.384 slot**. Mapping chính xác giữa các cổng phụ thuộc quyết định của công cụ và trạng thái môi trường; đọc kết quả thực bằng `CLUSTER SHARDS`.

### Nếu create không hoàn tất

Không thêm slot thủ công vào cluster chưa rõ trạng thái. Xem output, kiểm tra mỗi node đang trống, config và bus connectivity; khi cần thử lại trên lab sạch, dùng instance/đường dẫn mới sau khi xác định nguyên nhân.

## 45. Thực hành C — xác nhận coverage

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli --cluster check 127.0.0.1:7000
~~~

**Câu hỏi:** những trường nào đủ cho bước kiểm tra coverage cơ bản?

**Đáp án mong đợi:**

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
~~~

`redis-cli --cluster check` cần không cảnh báo slot gap/overlap bất hợp lệ và xác nhận đủ 16.384 slot. Nếu môi trường đang có thay đổi topology, phải đánh giá trạng thái nhất thời thay vì hard-code “một lần fail tức là xóa cluster”.

## 46. Thực hành D — đếm slot bằng đầu khoảng và cuối khoảng

Giả sử một kết quả `CLUSTER SHARDS` cho ba khoảng:

~~~text
A: 0..5460
B: 5461..10922
C: 10923..16383
~~~

**Yêu cầu:** tính số slot mỗi primary và kiểm tra không có gap/overlap.

**Đáp án:**

\[
\begin{aligned}
A &= 5460-0+1=5461,\\
B &= 10922-5461+1=5462,\\
C &= 16383-10923+1=5461,\\
\mathrm{Tổng} &= 16384.
\end{aligned}
\]

Khoảng A kết thúc ở 5460; B bắt đầu ngay tại 5461; C bắt đầu ngay sau 10922. Đây là **một ví dụ hợp lệ**, không khẳng định thực tế mỗi lần create sẽ cho đúng dãy đó.

## 47. Thực hành E — xem slot của key có hash tag

~~~redis
CLUSTER KEYSLOT lab:user:{42}:profile
CLUSTER KEYSLOT lab:user:{42}:settings
CLUSTER KEYSLOT lab:user:{43}:profile
~~~

**Câu hỏi:** kết quả nào chắc chắn bằng nhau?

**Đáp án:** hai key đầu cùng hash tag `{42}` nên slot bằng nhau. Key `{43}` thường khác slot; kiểm tra kết quả thật, vì slot hữu hạn nên hai tag khác nhau **về lý thuyết có thể va chạm modulo 16384**.

**Bài học:** hash tag tạo sự **đồng vị trí có chủ đích**, không phải một định danh unique của slot dành riêng cho một user.

## 48. Thực hành F — lỗi MOVED và redis-cli -c

1. Chọn một key test `lab:cluster:moved:demo`.
2. Tính slot của nó:

~~~redis
CLUSTER KEYSLOT lab:cluster:moved:demo
~~~

3. Dùng `CLUSTER SHARDS` xác định primary sở hữu slot.
4. Gửi GET từ **một node khác owner** bằng `redis-cli` thông thường.
5. Gửi cùng lệnh với `redis-cli -c`.

Ví dụ:

~~~bash
redis-cli -p 7000 GET lab:cluster:moved:demo
redis-cli -c -p 7000 GET lab:cluster:moved:demo
~~~

**Đáp án:** nếu 7000 không sở hữu slot, lời gọi không cluster-aware có thể trả `MOVED`; lệnh với `-c` chuyển hướng theo endpoint trong response. Nếu 7000 tình cờ là owner, sẽ không có `MOVED`; chọn node khác để tái hiện.

## 49. Thực hành G — CROSSSLOT và sửa bằng hash tag

Trên cluster lab:

~~~redis
CLUSTER KEYSLOT lab:cart:{42}:meta
CLUSTER KEYSLOT lab:cart:{99}:meta
~~~

Nếu slot khác nhau, thử:

~~~redis
MGET lab:cart:{42}:meta lab:cart:{99}:meta
~~~

**Kỳ vọng:** Redis server từ chối với `CROSSSLOT`. Đổi thành:

~~~redis
MGET lab:cart:{42}:meta lab:cart:{42}:items
~~~

**Kỳ vọng:** không còn lỗi cross-slot khi gửi đúng primary sở hữu slot (có thể dùng `redis-cli -c` để route). Hai key có thể chưa tồn tại nên value của từng phần có thể là nil; đó không phải lỗi Cluster.

**Bài học:** sửa bằng một **key schema hợp lệ**, không phải thêm retry cho cùng lệnh sai slot.

## 50. Thực hành H — kiểm tra slot owner và số key

Tạo vài key cùng tag:

~~~redis
SET lab:cart:{42}:meta active
SET lab:cart:{42}:items "sku-1,sku-2"
SET lab:cart:{42}:version "7"
~~~

Để tránh lỗi `MOVED`, dùng `redis-cli -c` hoặc kết nối trực tiếp tới primary sở hữu slot.

Sau đó:

~~~redis
CLUSTER KEYSLOT lab:cart:{42}:meta
~~~

Giả sử trả `S`, hãy thay `S` bằng **số slot thật**, rồi truy vấn **tại primary sở hữu S**:

~~~text
CLUSTER COUNTKEYSINSLOT S
CLUSTER GETKEYSINSLOT S 10
~~~

**Câu hỏi:** đếm được ít nhất ba key có nghĩa slot S là slot duy nhất của Redis Cluster không?

**Đáp án:** không. Đây chỉ là một slot trong 16.384 slot; rất nhiều key khác có thể cùng slot do hash tag, còn các slot khác thuộc nhiều primary khác nhau.

## 51. Thực hành I — cùng slot count nhưng memory lệch

Giả sử:

| Primary | Slot count | Key count | Used memory |
|---|---:|---:|---:|
| A | 5.461 | 950.000 | 11 GiB |
| B | 5.462 | 40.000 | 0,8 GiB |
| C | 5.461 | 35.000 | 0,7 GiB |

**Câu hỏi:** Cluster đã cân bằng đủ về RAM chưa?

**Đáp án:** chưa. Slot count cân đối nhưng kích thước, số key và phân phối tải thực tế lệch. Hãy kiểm tra hot key/hash tags, payload sizes, TTL/eviction và ops/s. Cân nhắc key schema, tách hot key, reshard theo số liệu và capacity; không suy một lần rebalance theo số slot chắc chắn giải quyết data skew.

## 52. Thực hành J — đọc cluster topology sau restart

Trong lab:

1. Ghi lại `CLUSTER NODES`, node ID, role và slot map.
2. Dừng **một replica** bằng quy trình được phép trên lab.
3. Restart bằng **cùng config/data directory**.
4. Quan sát `CLUSTER INFO`, `ROLE`, `INFO replication`.
5. Đối chiếu ID/role/primary link với trước restart.

**Câu hỏi:** nếu node restart với ID mới vì `nodes.conf` bị mất, có thể kết luận “Redis tự bảo toàn topology” không?

**Đáp án:** không. Việc giữ metadata và đúng đường dẫn file là một phần của vòng đời Redis Cluster. Không tự xóa `nodes.conf` để tạo lỗi trên môi trường chung.

## 53. Thực hành K — Java client kết nối qua seed node

Ứng dụng sử dụng `RedisClusterClient` như ví dụ ở phần 32.

**Nhiệm vụ:**

1. Đưa ba seed Redis Cluster lab vào cấu hình.
2. Ghi hai key cùng hash tag bằng `SET`.
3. Đọc chúng với `GET` và `MGET`.
4. Đối chiếu slot bằng `CLUSTER KEYSLOT` từ redis-cli.
5. Giải thích vì sao không hard-code port 7000 cho mọi key.

**Đáp án:** cluster-aware client lấy topology và chuyển lệnh tới node owner; hash tag đảm bảo hai key demo cùng slot. Một standalone client chỉ tới 7000 có thể nhận `MOVED` khi slot thuộc primary khác.

## 54. Thực hành L — thiết kế mạng khi container hóa

Giả sử:

~~~text
Container A: 172.20.0.2:7000, bus 17000
Container B: 172.20.0.3:7001, bus 17001
Container C: 172.20.0.4:7002, bus 17002
~~~

Người học map các cổng dữ liệu ra host Windows nhưng cấu hình `cluster-announce-ip 127.0.0.1` trong **từng container**.

**Câu hỏi:** vì sao node khác không kết nối được sau `CLUSTER MEET` hoặc Java nhận `MOVED` tới một địa chỉ không tới được?

**Đáp án:** mỗi container có network namespace riêng; `127.0.0.1` trỏ vào container đó, không tới peer. Cần publish/announce endpoint có thể route giữa các node và từ client theo topology, có cấu hình port data/bus và bảo mật phù hợp. Không mở tất cả port ra Internet như một cách sửa lỗi.

## 55. Thực hành M — kiểm tra kế hoạch scale-out

Cluster ban đầu:

~~~text
3 primary, 3 replicas
16.384 slot được phủ đầy đủ
~~~

Bạn bổ sung một primary mới vào membership.

**Câu hỏi:**

1. Node mới có tự động giữ khoảng 1/4 slot không?
2. Làm sao để node mới thực sự phân chia workload?
3. Sau reshard phải kiểm tra những gì?

**Đáp án:** không nhất thiết có slot ngay sau add-node. Phải có kế hoạch **reshard** từ primary hiện hữu, theo dõi migration/ASK/MOVED, kiểm tra lại 16.384 slot coverage, node mapping, memory/ops và độ trễ của client. Nếu thêm replica, nó sao chép một primary chứ không tạo slot owner độc lập.

## 56. Thực hành N — slot coverage không đồng nghĩa khả năng phục hồi

Giả sử cluster sáu Redis đều nằm trên **một máy vật lý**. `CLUSTER INFO` cho:

~~~text
cluster_state:ok
cluster_slots_assigned:16384
cluster_known_nodes:6
~~~

**Câu hỏi:** nếu máy mất điện, Redis Cluster có còn phục vụ không?

**Đáp án:** không. Sáu process cùng failure domain nên mất host sẽ làm mất tất cả. Để có HA production, phải đặt primary/replica trên những host/zone độc lập phù hợp, có network/replication, persistence và DR/backup. `cluster_state:ok` không phải chứng chỉ chịu lỗi hạ tầng.

## 57. Quy trình kiểm tra nhanh sau khi tạo cụm

**Bước 1.** Kiểm tra `PING` từ từng node ở data port để xác định tiến trình đang sống.

**Bước 2.** Chạy:

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli --cluster check 127.0.0.1:7000
~~~

Xác nhận tổng 16.384 slot, không có slot lỗi trong trạng thái ổn định.

**Bước 3.** Đọc:

~~~bash
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
~~~

Xác nhận ba primary và ba replica, mapping đúng, cluster link connected.

**Bước 4.** Tạo/đọc key demo qua client cluster-aware:

~~~bash
redis-cli -c -p 7000 SET lab:cluster:health ok
redis-cli -c -p 7000 GET lab:cluster:health
~~~

**Bước 5.** Kiểm tra cặp key cùng tag:

~~~bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cart:{42}:meta'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cart:{42}:items'
~~~

Hai slot phải bằng nhau.

**Bước 6.** So sánh `INFO memory`, `INFO keyspace` và `DBSIZE` trên từng primary. Không chỉ dựa vào slot count để kết luận RAM/QPS cân bằng.

**Bước 7.** Xem `INFO replication`, replica link/lag và trạng thái persistence. Không coi Cluster đã hoàn thiện nếu client routing hoạt động nhưng toàn bộ replicas đang mất link.

## 58. Dừng lab an toàn và tái sử dụng cấu hình

Khi học xong, có thể dừng sáu Redis instance **trên máy lab**, thay vì kill tiến trình bất kỳ theo tên:

~~~bash
for port in 7000 7001 7002 7003 7004 7005; do
  redis-cli -h 127.0.0.1 -p "$port" SHUTDOWN
done
~~~

Lệnh sẽ dừng Redis tương ứng; không chạy nếu các port thuộc instance khác hoặc có dữ liệu đang cần phục vụ. Để tái khởi động cùng cluster:

~~~bash
base="$HOME/redis-cluster-lab"
for port in 7000 7001 7002 7003 7004 7005; do
  redis-server "$base/$port/redis.conf"
done
~~~

**Không chạy lại `redis-cli --cluster create`** trên cùng dữ liệu/`nodes.conf` của cluster đã hình thành. Đó là quy trình **tạo cụm mới**, không phải bước restart thường ngày. Sau restart, kiểm tra node IDs, slot coverage, role và replication thay vì chỉ PING.

### Nếu muốn tạo lại từ đầu

Chỉ tạo cụm từ đầu trên những Redis node **lab rỗng** mà bạn chắc chắn không cần dữ liệu cũ. Dùng đường dẫn/port mới hoặc quy trình reset có kiểm soát dành riêng cho lab. Không xóa thư mục đang chứa AOF/RDB/`nodes.conf` của instance chưa xác nhận thuộc môi trường thử nghiệm.

## 59. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Sáu Redis PONG nghĩa là cluster khỏe.” | PONG chỉ chứng minh từng endpoint hoạt động; còn phải kiểm tra membership, slots, bus. |
| “Redis Cluster tạo ra 16.385 slot, từ 0 đến 16384.” | Có **16.384 slot**, chỉ số **0..16383**. |
| “Mỗi Redis instance có một phần slot bằng nhau.” | Chỉ **primary** sở hữu slot; replica theo primary. |
| “Một replica là một shard dữ liệu độc lập.” | Replica sao chép dữ liệu primary, không cộng thêm tập slot owner. |
| “--cluster-replicas 1 luôn đảm bảo chịu mất cả máy.” | Nếu mọi node nằm trên một máy, host failure làm mất tất cả. |
| “Port data 7000 là đủ để Cluster tạo topology.” | Còn cần cluster bus và endpoint công bố đúng. |
| “cluster-announce-ip 127.0.0.1 chạy được xuyên container.” | Loopback của từng container là khác nhau. |
| “nodes.conf là file config nên có thể chỉnh tay.” | Đây là metadata cluster do Redis quản lý. |
| “CLUSTER INFO ok nghĩa là RAM cân đều.” | Slot coverage khác phân bố key/size/QPS. |
| “5461 slot tức 5461 key.” | Slot có thể rỗng hoặc chứa nhiều key. |
| “Hai key cùng prefix chắc cùng slot.” | CRC16 hash tên key; chỉ hash tag hợp lệ có thể ép co-location. |
| “Hai tag khác nhau chắc chắn có slot khác nhau.” | CRC16 modulo 16384 có thể collision; kiểm tra bằng KEYSLOT. |
| “Hash tag {all} giúp scale tốt hơn.” | Nó dồn tất cả key cùng tag vào một slot, có thể tạo hotspot. |
| “MGET hai key khác slot là client lỗi mạng.” | Đó là ràng buộc `CROSSSLOT` của multi-key trên server. |
| “redis-cli -c tạo transaction toàn cluster.” | `-c` chỉ hỗ trợ redirect; không thêm atomicity. |
| “MOVED nghĩa là Redis mất key.” | MOVED chỉ node owner hiện tại của slot. |
| “ASK và MOVED đều cập nhật slot map vĩnh viễn.” | ASK là chuyển hướng tạm trong migration; MOVED phản ánh owner. |
| “Thêm primary mới thì slot tự phân bổ lại ngay.” | Thường phải reshard để giao slot thực cho primary mới. |
| “Cluster state ok nghĩa là không thể mất write sau failover.” | Replication thường bất đồng bộ, ghi cuối có thể mất. |
| “Replica luôn đọc dữ liệu mới như primary.” | Replica lag gây stale reads. |
| “Một RDB trên một primary là backup của cả cluster.” | Mỗi primary chỉ nắm phần keyspace thuộc slot của nó. |
| “Mất nodes.conf không ảnh hưởng identity.” | Node ID/topology metadata có thể bị thay, gây rejoin phức tạp. |
| “READONLY giải quyết bằng cho phép ghi trên replica.” | Phải route write đến primary hợp lệ. |
| “Một cluster-aware Java client không cần bảo mật ở node redirect.” | Cần ACL/TLS/network tới mọi endpoint được route. |
| “CROSSSLOT sửa bằng retry nhiều lần.” | Phải sửa key design hoặc cách tổ chức thao tác. |

## 60. Checklist trước khi đưa Redis Cluster vào môi trường thực

- [ ] Có thật sự cần sharding hay standalone + replication đã đủ?
- [ ] Đã xác nhận Redis version/feature tương thích với client Java?
- [ ] Có ít nhất topology primary/replica phù hợp với RPO/RTO và failure domain?
- [ ] Data port và cluster bus port đã được cấu hình/firewall đúng?
- [ ] Mọi node advertise endpoint **có thể route từ peers và clients**?
- [ ] Redis được bảo vệ bằng mạng riêng, ACL và TLS theo deployment?
- [ ] Mỗi node có data directory/volume, `nodes.conf` và persistence riêng?
- [ ] Không chia sẻ cùng file AOF/RDB/nodes.conf giữa nhiều Redis instances?
- [ ] Đã chạy `redis-cli --cluster check` và xác minh 16.384 slot coverage?
- [ ] Có kiểm tra `CLUSTER INFO` và `CLUSTER NODES` từ nhiều node?
- [ ] Có đọc `CLUSTER SHARDS`/`SLOTS` để kiểm tra primary/replica mapping?
- [ ] Có xác minh hash slots của các cặp key dùng multi-key/Lua?
- [ ] Có tránh hash tag quá rộng tạo hot slot?
- [ ] Có đo RAM/key count/CPU/QPS từng primary, không chỉ slot count?
- [ ] Có biết chính sách `cluster-require-full-coverage` và cách app xử lý partial failure?
- [ ] Có phân biệt `MOVED`, `ASK`, `CROSSSLOT` trong logging/retry?
- [ ] Java dùng RedisClusterClient/JedisCluster hoặc cluster-aware client phù hợp?
- [ ] Java có nhiều seed, topology refresh và timeout/backoff bounded?
- [ ] Retry `INCR`/`XADD`/script có idempotency/reconciliation nếu outcome không rõ?
- [ ] Replica không cùng failure domain với primary khi cần HA thực?
- [ ] Có monitoring replication link/offset/failover và persistence status?
- [ ] Có backup/restore drill cho **toàn cluster**, không chỉ một shard?
- [ ] Có capacity plan để full resync/reshard không làm quá tải Redis?
- [ ] Có quy trình thêm node, reshard, rolling restart và rollback?
- [ ] Đã test client routing sau failover trên môi trường cô lập?
- [ ] Đã ghi nhận chi phí cross-zone, network và giới hạn latency của Cluster?

## 61. Tổng kết

Tạo Redis Cluster là bước cấu hình **nhiều primary cùng chia 16.384 hash slot** và các replica tương ứng để hỗ trợ phân phối dữ liệu, tăng năng lực phục vụ và failover. Trên lab sáu node, `redis-cli --cluster create ... --cluster-replicas 1` có thể hình thành ba primary cùng ba replica. Sau khi tạo, các bước kiểm tra không thể thiếu là `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`/`SLOTS` và `redis-cli --cluster check`, đặc biệt phải xác nhận **16.384 slot được phủ kín, không có slot lỗi trong trạng thái ổn định**.

Tuy nhiên, **slot allocation không đồng nghĩa phân bố workload đều**. Một primary có thể nhiều RAM/CPU hơn vì hot key, hash tag hoặc value lớn, dù số slot gần bằng nhau. `CLUSTER KEYSLOT` giúp kiểm chứng key nằm ở đâu, hash tag `{...}` giúp các key cần thao tác chung ở cùng slot, và lỗi `CROSSSLOT` nhắc rằng Redis Cluster không tự thực hiện transaction đa-shard. `MOVED`/`ASK` là tín hiệu định tuyến/topology, được client cluster-aware xử lý thay vì coi là lỗi dữ liệu.

Khi triển khai thực tế, còn phải kiểm tra **cluster bus, announce address, ACL/TLS, persistence, replica placement, client discovery và khả năng chịu failover**. Redis Cluster thường replication bất đồng bộ nên không cam kết không mất bất kỳ write nào sau sự cố. Nguyên tắc vận hành là **tạo cụm ở môi trường sạch, xác minh cả slot và dữ liệu, đo tải từng primary, giới hạn thay đổi topology, chuẩn bị backup/restore và kiểm thử client sau failover**.

## Tài liệu tham khảo

- [Redis — Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — kiến trúc Cluster, hash slots, tạo cluster và mở rộng.
- [Redis — CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/) — slot coverage, số node, trạng thái cluster.
- [Redis — CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/) — node ID, role, cluster bus và slot owners.
- [Redis — CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/) — topology theo shard và replica.
- [Redis — CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/) — các khoảng slot và endpoints.
- [Redis — CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/) — tính hash slot cho tên key.
- [Redis — CLUSTER COUNTKEYSINSLOT](https://redis.io/docs/latest/commands/cluster-countkeysinslot/) và [GETKEYSINSLOT](https://redis.io/docs/latest/commands/cluster-getkeysinslot/) — kiểm tra key theo slot trên node.
- [Redis — CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/) — chuyển vai trò trong Cluster.
- [Redis — Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — đồng bộ primary/replica và giới hạn của HA.
