# Phát hiện slot thiếu, nút lỗi và trạng thái cụm không hợp lệ trong Redis Cluster

## 1. Bài toán và mục tiêu học tập

Redis Cluster giúp hệ thống mở rộng dữ liệu và lưu lượng bằng cách **phân phối key trên nhiều primary**, đồng thời sử dụng replica để hỗ trợ failover. Trong vận hành thực tế, không phải lúc nào một node Redis đang chạy và trả `PONG` cũng đồng nghĩa **toàn cụm** khỏe mạnh. Một node vẫn có thể trả lời `PING` nhưng `CLUSTER INFO` của nó đang báo:

```text
cluster_state:fail
```

Khi ứng dụng Java gọi `GET` hoặc `SET`, nó có thể nhận:

```text
CLUSTERDOWN The cluster is down
```

hoặc một số key vẫn truy cập được trong khi những key khác thất bại. Để giải quyết đúng, phải phân biệt **slot chưa được gán**, **slot có chủ sở hữu nhưng node đang lỗi**, **phân vùng mạng khiến node không thấy đa số primary**, và **topology đã đổi nhưng client vẫn dùng slot map cũ**. Những trường hợp này có cách xử lý khác nhau; sửa nhầm có thể gây mất dữ liệu.

Bài nằm trong chương **Redis Cluster** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, kết nối nội dung về đặt tên khóa, replication, persistence, Java client và chẩn đoán hiệu năng.

Sau bài học, bạn có thể:

1. Giải thích vì sao Redis Cluster phải ánh xạ **16.384 hash slot**, từ `0` đến `16383`, vào các primary.
2. Đọc chính xác `cluster_state`, `cluster_slots_assigned`, `cluster_slots_ok`, `cluster_slots_pfail` và `cluster_slots_fail`.
3. Phân biệt **unassigned slot**, `PFAIL`, `FAIL`, mất kết nối và lỗi client routing.
4. Dùng `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`/`CLUSTER SLOTS` và `redis-cli --cluster check` để khoanh vùng.
5. Hiểu các lỗi `CLUSTERDOWN`, `MOVED`, `ASK`, `TRYAGAIN` và `CROSSSLOT` mà không gộp tất cả thành “cluster bị chết”.
6. Hiểu failover và sự khác nhau giữa **node còn chạy**, **slot còn chủ sở hữu**, **slot khả dụng** và **cluster đủ đa số primary**.
7. Xây dựng runbook **thu thập chứng cứ → phân loại → khôi phục → xác minh → đối soát**.
8. Viết một health probe Java/Jedis giám sát per-node mà không chạy lệnh thay đổi topology.
9. Thiết kế integration test cho những trạng thái không hợp lệ trong Redis Cluster **cô lập**, không phá hạ tầng đang phục vụ người dùng.

> **Nguyên tắc:** không dùng `CLUSTER ADDSLOTS`, `CLUSTER DELSLOTS`, `CLUSTER SETSLOT`, `CLUSTER FAILOVER`, `CLUSTER RESET` hay `redis-cli --cluster fix` trên production chỉ để “cho cluster xanh lại”. Trước tiên phải xác định **slot và dữ liệu thực sự thuộc node nào**, vì một thao tác điều khiển sai có thể làm mất khả năng truy cập dữ liệu hoặc tạo ownership xung đột.

## 2. Nhắc lại hash slot và kiến trúc Redis Cluster

Redis Cluster phân dữ liệu thành **16.384 slot**. Tên key ánh xạ sang một slot theo công thức cơ bản:

\[
\operatorname{slot}(key)
=
\operatorname{CRC16}_{\mathrm{XMODEM}}(key)\bmod 16384
\]

Với **hash tag** hợp lệ trong tên key, Redis dùng nội dung giữa cặp ngoặc nhọn đầu tiên phù hợp thay vì toàn bộ tên.

```text
                        16.384 hash slots
                     0               16383
                     |-------------------|
                           |
              +------------+-------------+
              |            |             |
       Primary A       Primary B      Primary C
       slots 0-5460    5461-10922    10923-16383
              |            |             |
          Replica A     Replica B     Replica C
```

Số slot được gán trong sơ đồ là **ví dụ hợp lệ**:

- Primary A: từ 0 đến 5460 → 5.461 slot.
- Primary B: từ 5461 đến 10922 → 5.462 slot.
- Primary C: từ 10923 đến 16383 → 5.461 slot.
- Tổng cộng 16.384 slot, không có khoảng trống.

Trong một Cluster khỏe, mỗi slot có **một primary sở hữu có hiệu lực** tại thời điểm ổn định. Một primary có thể phục vụ hàng nghìn slot, một replica chứa bản sao dữ liệu của primary nó theo dõi, nhưng **replica không tự động trở thành primary** chỉ vì node chủ slot mất kết nối.

### 2.1. Slot là đơn vị phân phối, không phải Redis key

Một slot có thể chứa hàng nghìn Redis key hoặc không chứa key nào. Việc chưa có dữ liệu trong slot **không có nghĩa slot được phép bỏ trống về quyền sở hữu** nếu cấu hình yêu cầu đủ coverage.

Ví dụ:

```redis
CLUSTER KEYSLOT demo:cluster:{order42}:status
CLUSTER KEYSLOT demo:cluster:{order42}:total
```

Hai key dùng tag `order42` nên có cùng slot, nhưng slot đó có thể đang chứa 0, 2 hoặc rất nhiều key khác. Lệnh `CLUSTER KEYSLOT` xác định **slot từ tên key**, không chứng minh slot ấy hiện có primary còn sống.

### 2.2. Các khái niệm thường bị lẫn

| Khái niệm | Ý nghĩa chính xác |
| --- | --- |
| **Assigned slot** | Slot có thông tin gán cho một primary trong topology node đang quan sát |
| **Unassigned slot** | Slot không được gán cho primary nào theo topology đó |
| **Healthy slot** | Slot được gán cho một node không bị đánh dấu `PFAIL`/`FAIL` trong góc nhìn đang quan sát |
| **Failed slot** | Slot thuộc node được đánh dấu `FAIL` |
| **PFAIL slot** | Slot thuộc node bị đánh dấu lỗi có thể xảy ra, chưa xác nhận `FAIL` |
| **Cluster state** | Trạng thái khả năng phục vụ cluster theo nhận định của **node được hỏi** |
| **Slot map của client** | Bản đồ định tuyến do client lưu, có thể đã cũ |
| **Replica** | Bản sao dữ liệu của primary; chưa sở hữu slot nếu chưa được promote hợp lệ |

Điều quan trọng là **slot được gán** không tương đương **slot có thể phục vụ**. Nếu một primary chết, các slot của nó có thể **vẫn được gán cho node đó** trong topology nhưng không khả dụng cho tới khi phục hồi hoặc replica được promote.

## 3. Bốn nguyên nhân nền tảng khiến cụm không hợp lệ

Khi một node báo `cluster_state:fail`, không nên kết luận ngay rằng “thiếu slot”. Tài liệu `CLUSTER INFO` mô tả các nhóm điều kiện chính:

1. **Có slot chưa được gán** cho node nào.
2. **Có slot thuộc node đang ở trạng thái `FAIL`**.
3. **Node không kết nối được với đa số primary** cần thiết để cluster duy trì hoạt động.
4. Trong quá trình chuyển trạng thái topology/failover, những điều kiện trên có thể chỉ xuất hiện **tạm thời** ở một phần node.

```text
         CLUSTER INFO -> cluster_state:fail
                             |
             +---------------+---------------+
             |               |               |
         Slot trống      Node giữ slot   Không thấy đa số
       assigned<16384     bị FAIL         primary
             |               |               |
      Lỗi ownership    Lỗi node/data     Partition/quorum
             |               |               |
       Kiểm tra slot   Kiểm tra replica  Kiểm tra network
       map và migration /failover        cluster bus
```

**Cùng triệu chứng `CLUSTERDOWN` nhưng nguyên nhân khác nhau** thì runbook cũng khác nhau.

### 3.1. Slot thiếu không giống node chết

Ví dụ `cluster_slots_assigned:16284` nghĩa là **100 slot chưa được gán** theo node đang quan sát. Nhưng nếu `cluster_slots_assigned:16384` và `cluster_slots_fail:5461`, mọi slot có thể **vẫn được gán**; chỉ có 5.461 slot thuộc node bị đánh dấu FAIL.

### 3.2. Mất đa số primary không cần một slot cụ thể bị unassigned

Trong partition, một node ở phía **thiểu số primary** có thể tự chuyển sang trạng thái không phục vụ yêu cầu, dù nó vẫn có slot mapping đầy đủ. Không nên suy nguyên nhân fail chỉ từ `cluster_slots_assigned`.

### 3.3. Cần xác minh từ nhiều góc nhìn

`CLUSTER INFO` và `CLUSTER NODES` là **góc nhìn của node nhận lệnh**, nhất là khi gossip hoặc kết nối cluster bus bị gián đoạn. Hai node có thể báo khác nhau trong một khoảng thời gian.

Khi làm incident, thu dữ liệu từ **nhiều primary còn liên lạc được**, dùng timestamp chung và không ghi đè chứng cứ topology trước khi biết tình huống.

## 4. CLUSTER INFO: bảng đo sức khỏe đầu tiên

Lệnh quan sát:

```redis
CLUSTER INFO
```

Ví dụ **minh họa** cluster khỏe:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:6
cluster_my_epoch:2
cluster_stats_messages_sent:1483972
cluster_stats_messages_received:1483968
```

### 4.1. Ý nghĩa các trường quan trọng

| Field | Ý nghĩa và cách diễn giải |
| --- | --- |
| `cluster_state` | `ok` nếu node cho rằng cluster có thể phục vụ theo policy; `fail` nếu vi phạm điều kiện sức khỏe quan trọng |
| `cluster_slots_assigned` | Số slot được gán cho node nào đó; trạng thái đầy đủ bình thường là **16384** |
| `cluster_slots_ok` | Số slot được gán tới node không `PFAIL`/`FAIL` |
| `cluster_slots_pfail` | Số slot gắn với node `PFAIL` theo góc nhìn này |
| `cluster_slots_fail` | Số slot gắn với node `FAIL` |
| `cluster_known_nodes` | Số node được biết đến, kể cả một số node đang `HANDSHAKE` |
| `cluster_size` | Số **primary phục vụ ít nhất một slot**, không phải tổng node |
| `cluster_current_epoch` | Epoch logic của thông tin cluster node đã biết |
| `cluster_my_epoch` | Epoch của node hoặc primary liên quan theo ngữ nghĩa cluster |
| `cluster_stats_messages_sent` | Thống kê thông điệp cluster bus đã gửi |
| `cluster_stats_messages_received` | Thống kê thông điệp cluster bus đã nhận |

Một số phiên bản trả thêm field như `total_cluster_links_buffer_limit_exceeded` và các chỉ số khác. **Không xây parser bắt buộc chỉ có đúng những dòng trong ví dụ.**

### 4.2. Một invariant hữu ích

Theo góc nhìn `CLUSTER INFO`, các nhóm slot có thể phân loại:

\[
cluster\_slots\_assigned =
cluster\_slots\_ok +
cluster\_slots\_pfail +
cluster\_slots\_fail
\]

Trong một snapshot thông thường, tổng ba nhóm phải phù hợp với số slot đã được gán. Đây là phép kiểm tra cấu trúc số liệu, **không thay thế** việc xác minh mỗi slot sở hữu bởi node nào.

Để biết số slot chưa gán:

\[
unassigned = 16384 - cluster\_slots\_assigned
\]

Nếu `unassigned > 0`, phải điều tra slot map; không nên mặc định tất cả slot thiếu đều “đã mất key”.

### 4.3. Vì sao cluster_known_nodes không phải số primary khỏe

Một cluster thường có 3 primary và 3 replica, nên `cluster_known_nodes:6`, `cluster_size:3` là bình thường. Nhưng `known_nodes:6` **không chứng minh** cả 6 node online hoặc có 3 replica đang bám đúng primary.

Node ở trạng thái `handshake` cũng có thể được tính vào danh sách biết đến. Hãy kiểm tra `CLUSTER NODES` và `CLUSTER SHARDS` để biết roles/health.

### 4.4. cluster_state:ok chưa có nghĩa không có lỗi nghiệp vụ

Một cluster có thể báo `ok` khi các primary phục vụ slot vẫn hoạt động, nhưng:

- Một replica đã offline, khiến HA yếu đi.
- Redis persistence RDB/AOF thất bại.
- Một shard quá tải, request timeout.
- Client đang dùng slot map cũ và gặp `MOVED` liên tiếp.
- Redis có vấn đề ACL/TLS hoặc lượng connection quá lớn.

Do đó healthcheck cần kết hợp **slot coverage**, **replica availability**, **persistence**, **latency** và **kết quả request**.

## 5. Ví dụ CLUSTER INFO: slot bị thiếu

Giả sử một lỗi cấu hình khiến slot 10000..10099 chưa có owner:

```text
cluster_state:fail
cluster_slots_assigned:16284
cluster_slots_ok:16284
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
```

Diễn giải:

- Có **100 slot chưa gán**.
- Những slot **đã gán** có thể đều thuộc node không `PFAIL`/`FAIL`.
- Cluster vẫn có thể báo `fail` vì coverage không đủ theo cấu hình yêu cầu đủ slot.
- Không có số liệu nào trong output này chứng minh node nào đang chết.
- Cần xem slot map để tìm đúng **100 số slot thiếu**.

### 5.1. Tìm slot thiếu bằng CLUSTER SHARDS hoặc CLUSTER SLOTS

Trên Redis 7.0+:

```redis
CLUSTER SHARDS
```

Trên các bản hỗ trợ giao diện cũ hơn:

```redis
CLUSTER SLOTS
```

Hai lệnh mô tả **những khoảng slot được gán**; trong topology sai có thể không bao phủ toàn bộ 0..16383.

Ví dụ phần lớn các khoảng liên tục:

```text
Primary A:   0-5460
Primary B:   5461-9999
Primary C:   10100-16383

Khoảng trống: 10000-10099
```

**Không dựa vào việc query một key ngẫu nhiên để tìm slot thiếu.** Phải phân tích các range inclusive, đánh dấu đủ 16.384 slot rồi tìm những slot không xuất hiện.

### 5.2. CLUSTER KEYSLOT không xác nhận slot còn chủ

```redis
CLUSTER KEYSLOT demo:cluster:foo
```

Lệnh chỉ tính số slot của key từ byte tên key. Nó vẫn có thể trả một số nguyên dù slot tương ứng **đang unassigned**.

Để xác minh slot có owner, dùng topology `CLUSTER SHARDS`/`SLOTS` hoặc `CLUSTER NODES`. Nếu muốn test bằng một key thuộc slot đang thiếu, phải xác định key đó ánh xạ tới slot cần kiểm tra; không tự dựng một tên rồi đoán.

### 5.3. Vì sao slot trống ảnh hưởng cả key chưa tồn tại?

Redis Cluster định tuyến theo **slot**, không theo việc hiện có key trong slot. Nếu slot chưa có owner, ứng dụng không thể an toàn tạo/đọc key thuộc slot đó theo cơ chế cluster bình thường.

Nói cách khác, “slot đó không có key nên không cần gán” là nhận định sai về cấu hình Redis Cluster.

## 6. Ví dụ CLUSTER INFO: primary giữ slot bị FAIL

Giả sử primary A đang phục vụ slot 0..5460, nhưng node ấy được đánh dấu `FAIL` và chưa có replica được promote:

```text
cluster_state:fail
cluster_slots_assigned:16384
cluster_slots_ok:10923
cluster_slots_pfail:0
cluster_slots_fail:5461
cluster_known_nodes:6
cluster_size:3
```

Diễn giải:

- Cả **16.384 slot vẫn có owner** trong topology.
- **5.461 slot** thuộc primary `FAIL`, không khả dụng ở thời điểm này.
- `cluster_slots_assigned` đầy đủ **không** đủ để nói Cluster khỏe.
- `cluster_slots_fail` lớn hơn 0 là cảnh báo cần ưu tiên xử lý.

### 6.1. Vì sao không tự gán slot sang primary bất kỳ?

Nếu A còn dữ liệu nhưng network tạm thời gián đoạn, ép các slot của A sang B **không tự chuyển toàn bộ key/value**. Client có thể đọc `nil` trên node được gán nhầm và viết dữ liệu mới xung đột với A.

Hướng xử lý là điều tra tình trạng A, replica tương ứng, khả năng failover an toàn và **quy trình reshard/recovery chính thức**, không thực hiện `CLUSTER SETSLOT` hoặc `ADDSLOTS` để làm đẹp metric.

### 6.2. Khi nào cluster có thể hồi phục?

- A phục hồi mạng/tiến trình, tham gia lại cluster theo đúng topology.
- Một replica đủ điều kiện được bầu thành primary, nhận ownership slot từ A.
- Hạ tầng mạng/cluster bus được khôi phục giúp các primary đạt quorum.
- Một thay đổi slot mapping đã được kiểm soát hoàn tất.

Sau đó, phải xác nhận lại `cluster_slots_ok:16384` và toàn bộ range/ownership, thay vì chỉ thấy client `GET` của một key hoạt động.

## 7. PFAIL và FAIL: hai cấp độ phát hiện node lỗi

Redis Cluster dùng heartbeat/gossip và cơ chế failure detection để nhận biết một node có thể bị lỗi.

### 7.1. PFAIL — Possible Failure

Một node có thể đánh dấu node khác `PFAIL` khi không thể liên lạc tới node đó trong thời gian lớn hơn ngưỡng `cluster-node-timeout`.

Trong `CLUSTER NODES`, flag thường biểu diễn bằng:

```text
fail?
```

Đây là **đánh giá cục bộ** từ góc nhìn node đang trả lời. PFAIL có thể do:

- Node thật sự crash.
- Firewall hoặc cluster bus bị chặn.
- Mạng bị gián đoạn giữa hai node.
- CPU/OS pause quá lâu làm mất heartbeat.
- Địa chỉ announce sai.
- Network partition tạm thời.

`PFAIL` **không nhất thiết có nghĩa node đã hỏng vĩnh viễn**.

### 7.2. FAIL — Failure đã được xác nhận

Redis Cluster có thể nâng `PFAIL` thành `FAIL` khi thu thập đủ failure reports từ **đa số primary** theo cửa sổ thời gian hợp lệ. Khi một node xác nhận FAIL, nó gửi thông điệp FAIL cho những node có thể liên lạc được.

Trong `CLUSTER NODES`, flag là:

```text
fail
```

Đây là tín hiệu quan trọng vì nó có thể kích hoạt **replica election và failover**.

### 7.3. Không coi quorum failure detection là giao dịch đồng bộ

Việc đa số primary báo node khác không liên lạc được chủ yếu là cơ chế **phát hiện lỗi và điều phối failover**. Nó không có nghĩa:

- Replica có đầy đủ mọi write vừa được primary cũ ACK.
- Không thể có phân vùng mạng.
- Một commit nghiệp vụ đã được lưu bền trên đĩa.
- Redis Cluster là database consensus có linearizability.

Cần tách rõ **availability**, **replication safety**, **fencing** và **business durability**.

### 7.4. PFAIL vẫn có thể phục vụ slot

Một node bị PFAIL theo góc nhìn của node khác có thể **chưa được nâng thành FAIL**. Redis mô tả các slot thuộc node PFAIL có thể còn phục vụ bình thường, tùy topology và đường kết nối.

Vì vậy, `cluster_slots_pfail > 0` là cảnh báo cần điều tra mạng và khả năng xảy ra FAIL sắp tới, nhưng chưa mặc định tương đương toàn cụm down.

### 7.5. FAIL có thể tồn tại sau khi TCP kết nối lại

Một flag FAIL không đơn giản bị xóa ngay khi node trả `PONG`. Redis có các quy tắc clearing tùy vai trò, trạng thái slot và thời gian. Trên production, hãy để thuật toán cluster và quy trình phục hồi có kiểm soát xử lý, không cố “xóa flag” bằng lệnh cấu hình nguy hiểm mà chưa biết ownership.

## 8. CLUSTER NODES: đọc đúng topology và trạng thái node

Lệnh:

```redis
CLUSTER NODES
```

Đầu ra là các dòng mô tả từng node, trong đó có trường **node ID**, **address**, **flags**, **master ID**, thông tin ping/pong, **config epoch**, trạng thái link và các slot/range.

Ví dụ **giản lược**, các ID/địa chỉ chỉ minh họa:

```text
aaa111 127.0.0.1:7000@17000 myself,master - 0 0 3 connected 0-5460
bbb222 127.0.0.1:7001@17001 master - 0 0 4 connected 5461-10922
ccc333 127.0.0.1:7002@17002 master - 0 0 5 connected 10923-16383
ddd444 127.0.0.1:7003@17003 slave aaa111 0 0 3 connected
eee555 127.0.0.1:7004@17004 slave bbb222 0 0 4 connected
fff666 127.0.0.1:7005@17005 slave ccc333 0 0 5 connected
```

**Node ID thật dài hơn** ví dụ trong bảng, và các giá trị ping/pong/time/epoch thay đổi theo thời điểm. Dùng đoạn trên để hiểu format, không làm input cho script tự động khi chưa kiểm thử parser với output thực.

### 8.1. Những flag cần nhận ra

| Flag | Ý nghĩa |
| --- | --- |
| `myself` | Node mà client đang hỏi |
| `master` | Node là primary |
| `slave` | Node là replica (tên giao thức còn dùng thuật ngữ cũ) |
| `fail?` | Node được đánh dấu `PFAIL` |
| `fail` | Node được đánh dấu `FAIL` |
| `handshake` | Node đang trong quá trình bắt tay/tham gia |
| `noaddr` | Node chưa có địa chỉ dùng được |
| `nofailover` | Replica không tự tìm cách failover |
| `noflags` | Không có flag cụ thể trong mục đó |

### 8.2. disconnected không đồng nghĩa fail

Trường `link-state` có thể là:

```text
connected
disconnected
```

Một link `disconnected` phản ánh đường **cluster bus từ node đang trả lời** đến node đó. Nó không tự chứng minh node đã được đa số primary xác nhận `FAIL`.

Cần đọc **cả flags**, thời gian ping/pong và góc nhìn node khác. Cũng có thể node Redis đang chạy và trả `PING` trên cổng client nhưng **cluster bus không thông**, dẫn tới `PFAIL`/`FAIL`.

### 8.3. config-epoch và slot ownership

`config-epoch` giúp Redis Cluster hội tụ khi các node có thông tin ownership khác nhau. Trong tình huống hai primary cùng tuyên bố sở hữu một slot, epoch cao hơn theo quy tắc giao thức có thể giành quyền.

Không sửa `config-epoch` hoặc đổi owner thủ công khi chưa hiểu tình trạng dữ liệu. Việc “làm cho topology thống nhất” không đồng nghĩa dữ liệu ở primary có epoch cao hơn chắc chắn là đủ nhất cho nghiệp vụ.

### 8.4. Đọc slot range inclusive

Trong `CLUSTER NODES`:

```text
0-5460
5461-10922
10923-16383
```

Mỗi đầu mút **đều được tính**. Sai một đơn vị khi kiểm tra sẽ tạo báo cáo nhầm có slot thiếu hoặc slot trùng.

Nếu node có nhiều khoảng không liên tiếp, có thể xuất hiện nhiều range hoặc số slot riêng lẻ. Không giả định mỗi primary luôn có đúng một range.

### 8.5. Trạng thái migration trong CLUSTER NODES

Trong khi resharding, node có thể hiển thị annotation:

```text
[1234->-target-node-id]
[1234-<-source-node-id]
```

- `->-`: slot đang **migrating** từ node nguồn.
- `-<-`: slot đang **importing** ở node đích.
- Đây là thông tin **cục bộ** của node đang được hỏi.

Annotation migration **không phải** cách biểu diễn một slot unassigned, cũng không tự đồng nghĩa cluster đã hỏng. Nhưng nếu migration bị kẹt, có thể xuất hiện lỗi `ASK`, `TRYAGAIN` và một số lệnh nhiều key tạm thời không thực hiện được.

## 9. CLUSTER SHARDS và CLUSTER SLOTS: xem bản đồ slot

### 9.1. CLUSTER SHARDS (Redis 7.0+)

```redis
CLUSTER SHARDS
```

Đây là giao diện topology có cấu trúc, mô tả các **shard** với:

- `slots`: các cặp đầu-cuối của range, **bao gồm** hai đầu.
- `nodes`: danh sách primary/replica liên quan.
- Metadata node như `id`, `endpoint`, `ip`, `port`, `role`, `replication-offset` và `health` tùy output/phiên bản.

`health` của node có thể là:

```text
online
failed
loading
```

Đây là tín hiệu hữu ích giúp client không route request tới một node chưa sẵn sàng.

### 9.2. CLUSTER SLOTS

```redis
CLUSTER SLOTS
```

Cung cấp các range slot và node phục vụ. Lệnh vẫn hữu ích để hỗ trợ client/phiên bản cũ, nhưng với Redis hiện đại `CLUSTER SHARDS` cung cấp metadata mở rộng hơn.

### 9.3. Cách tìm khoảng slot thiếu từ range

Giả sử topology báo:

```text
0-5460
5461-8999
9100-16383
```

Khoảng trống là **9000..9099**, gồm **100 slot**. Một thuật toán kiểm tra cần:

1. Tạo tập/range đã gán từ output.
2. Bảo đảm mọi endpoint đều nằm trong `[0,16383]`.
3. Với mỗi slot, đếm số owner được công bố bởi primary.
4. Slot có **0 owner** → unassigned.
5. Slot có **nhiều owner mâu thuẫn** → cần điều tra config epoch/topology đang hội tụ.
6. Không tự gán chủ sở hữu khi chưa xác minh nguồn dữ liệu và migration state.

Chỉ ghép các range của **một node trả lời** chưa đủ để kết luận mọi node khác đã đồng thuận; với sự cố phân vùng, cần so sánh từ nhiều primary.

### 9.4. Phân biệt slot thiếu và node đã fail

Một topology có đủ range `0..16383` vẫn có thể **không dùng được** nếu primary owner của một range đang `FAIL`.

Ngược lại, một cluster thiếu 100 slot có thể vẫn có đủ sáu node online. **Slot coverage** và **node reachability** phải đo riêng.

## 10. redis-cli --cluster check: kiểm tra tự động từ CLI

Trong môi trường được phép truy cập Redis Cluster:

```bash
redis-cli --cluster check 127.0.0.1:7000
```

Lệnh này giúp kiểm tra topology, slot coverage và một số vấn đề phân phối/ownership được công cụ hỗ trợ.

Kỳ vọng trên cluster khỏe có dòng ý nghĩa như:

```text
[OK] All 16384 slots covered.
```

Với cluster lỗi, công cụ có thể báo thiếu slot, cấu hình node không thống nhất hoặc vấn đề migration/slot coverage.

### 10.1. Đừng coi output [OK] là chứng nhận toàn bộ hệ thống

Một phép kiểm tra slot không chứng minh:

- RDB/AOF trên mọi node đang ghi thành công.
- Các replica mới nhất và đầy đủ.
- Mọi request Java có latency đạt SLO.
- Không còn key sai schema.
- Một write vừa ACK không thể mất sau failover.

Cần kết hợp cả metrics ứng dụng, persistence, replica lag và vận hành mạng.

### 10.2. Phân biệt check và fix

```text
redis-cli --cluster check ...   # Kiểm tra
redis-cli --cluster fix ...     # Có thể thay đổi trạng thái cluster
```

**Không dùng `--cluster fix` như thao tác chẩn đoán read-only.** Nó có thể điều chỉnh topology/slot ownership theo chiến lược tool; trước khi chạy phải có backup, plan, quyền, đối chiếu dữ liệu và cơ chế rollback.

### 10.3. Kiểm tra trên nhiều primary khi nghi partition

`--cluster check` từ một điểm truy cập có thể thiếu toàn bộ sự thật nếu nó không đi được tới nhóm node bị phân vùng. Hãy thu `CLUSTER INFO`/`NODES` trực tiếp ở các primary còn truy cập được theo từng phía mạng.

## 11. CLUSTERDOWN và các lỗi thường đi kèm

Không phải mọi Redis error đều cùng nguyên nhân:

| Lỗi | Ý nghĩa chính | Hướng phản ứng |
| --- | --- | --- |
| `CLUSTERDOWN The cluster is down` | Node coi Cluster đang thất bại, không phục vụ theo policy | Kiểm tra `CLUSTER INFO` và nguyên nhân coverage/FAIL/majority |
| `CLUSTERDOWN Hash slot not served` | Slot liên quan không có đường phục vụ hợp lệ | Tìm owner của slot và topology hiện tại |
| `MOVED slot host:port` | Slot có owner khác so với node nhận lệnh | Cluster-aware client cập nhật slot map và route lại |
| `ASK slot host:port` | Redirect tạm khi slot đang migrate | Client dùng `ASKING` theo giao thức, không coi là MOVED vĩnh viễn |
| `TRYAGAIN` | Thao tác tạm không thể hoàn tất, thường trong migration | Retry bounded/backoff sau khi xác định an toàn |
| `CROSSSLOT` | Một lệnh nhiều key thuộc **nhiều slot** | Sửa key/hash tag hoặc chia thao tác |
| `READONLY` | Lệnh ghi nhầm tới replica | Client tìm primary hiện tại |
| `NOREPLICAS` | Primary có policy yêu cầu replica khỏe nhưng không đủ | Kiểm tra replication và cấu hình fail-closed |
| `MISCONF` | Một vấn đề cấu hình/persistence ảnh hưởng lệnh ghi | Kiểm tra `INFO persistence`, log và message cụ thể |
| Timeout | Không nhận reply đúng hạn | Không tự suy command chưa chạy; xem topology, network, idempotency |

### 11.1. MOVED không phải cluster down

Ví dụ:

```text
Client gửi GET foo tới Primary A
Owner của slot foo là Primary B
Primary A trả MOVED <slot> <B>
```

Khi client làm mới slot map, request có thể thành công. Lỗi này thường xuất hiện **sau reshard/failover** nếu client vẫn dùng routing cũ.

Đừng đổi ownership slot mỗi khi thấy `MOVED`. Việc đầu tiên thường là xác minh **client cluster-aware** và bản đồ topology.

### 11.2. ASK và TRYAGAIN trong resharding

Trong giai đoạn migrate slot, key có thể nằm một phần ở source và destination. `ASK` hướng client tạm tới nơi chứa hoặc tạo key; `TRYAGAIN` có thể xuất hiện khi lệnh nhiều key chưa thể xử lý nhất quán trên một node.

Đây **không luôn là slot thiếu hoặc node chết**. Xem annotation migrating/importing trong `CLUSTER NODES` và nhật ký resharding.

### 11.3. Timeout và idempotency

Nếu ứng dụng gửi `INCR` rồi mất response, command có thể đã thực thi. Retry nguyên lệnh có thể làm tăng bộ đếm hai lần. Đặc biệt trong failover, outcome có thể **unknown** hoặc ghi ở primary cũ không xuất hiện trên primary mới.

Dùng request ID, marker idempotency và nguồn dữ liệu đối soát theo yêu cầu nghiệp vụ. Với trường hợp quan trọng như thanh toán, Redis Cluster không thay thế transaction của hệ lưu trữ phù hợp.

## 12. cluster-require-full-coverage: đầy đủ slot hay phục vụ một phần?

Redis Cluster có cấu hình:

```conf
cluster-require-full-coverage yes
```

Thông thường mặc định là `yes` trên Redis Open Source Cluster.

### 12.1. Khi yes

Nếu một phần keyspace **không còn được phục vụ** vì thiếu owner hoặc primary đã FAIL mà chưa được thay thế, cluster có thể chuyển `cluster_state:fail` và từ chối yêu cầu để tránh dịch vụ hoạt động với cấu hình không đầy đủ.

Ưu điểm: ngăn ứng dụng vô tình coi dữ liệu từng phần là toàn bộ dữ liệu.

Chi phí: một lỗi liên quan một phần slot có thể ảnh hưởng cả request thuộc những slot khác.

### 12.2. Khi no

```conf
cluster-require-full-coverage no
```

Redis có thể tiếp tục phục vụ các slot **vẫn có owner khả dụng**, trong khi request tới slot không phục vụ vẫn lỗi.

Điều này có thể phù hợp với nghiệp vụ có khả năng chịu **partial availability**, nhưng dễ gây:

- API kết quả thiếu dữ liệu mà không phân biệt được một shard đã down.
- Thống kê đếm thiếu đơn hàng/user ở những slot lỗi.
- Workflow xuyên shard chỉ cập nhật được một phần.
- Vi phạm giả định “đã truy vấn toàn bộ dữ liệu”.
- Báo cáo dịch vụ “up” giả nếu healthcheck chỉ ping một key.

### 12.3. no không loại bỏ rủi ro mất majority

Tùy tình trạng phân vùng, một node không liên lạc được với **đa số primary** vẫn có thể coi Cluster bị down. `cluster-require-full-coverage no` không có nghĩa Cluster luôn chấp nhận ghi trong mọi partition.

### 12.4. Không thay đổi trong lúc incident theo cảm tính

Xem cấu hình:

```redis
CONFIG GET cluster-require-full-coverage
```

Thay đổi sang `no` là **quyết định sản phẩm/SLO** về partial results, không phải lệnh sửa slot ownership hoặc dữ liệu.

Nếu môi trường phải có báo cáo tài chính toàn diện, partial availability có thể tệ hơn fail-fast vì tạo dữ liệu thiếu mà người dùng không biết.

## 13. cluster-allow-reads-when-down: vẫn đọc khi cluster fail?

Redis Cluster có cấu hình:

```conf
cluster-allow-reads-when-down no
```

Theo cấu hình thông thường, khi Cluster bị đánh dấu fail, node có thể ngừng phục vụ traffic thay vì chỉ từ chối ghi.

Nếu được cấu hình:

```conf
cluster-allow-reads-when-down yes
```

node có thể cho phép một số lệnh **chỉ đọc** khi cluster đang failed; lệnh ghi bị từ chối trong trạng thái fail.

### 13.1. Không nên xem đây là consistency guarantee

Khi Cluster failed:
- Một node có thể giữ **giá trị cũ**, nhất là khi topology/failover chưa đồng bộ.
- Một số key có thể không còn khả dụng.
- Replica read nếu được cho phép vẫn có thể stale.
- Không có global snapshot hoặc bảo đảm mọi shard nhất quán.

Do đó, chỉ cho phép reads-when-down nếu nghiệp vụ có thể chấp nhận dữ liệu có thể thiếu/cũ và có cách cảnh báo/đối soát.

### 13.2. Hai cờ cấu hình có mục đích khác nhau

| Cờ | Mục tiêu | Không làm được |
| --- | --- | --- |
| `cluster-require-full-coverage no` | Cho phép phục vụ slot còn dùng được dù coverage không đầy đủ | Không tự sửa slot mất owner; không tạo majority |
| `cluster-allow-reads-when-down yes` | Cho phép read trong trạng thái Cluster failed | Không tạo write availability; không đảm bảo dữ liệu fresh |
| `cluster-node-timeout` | Thời gian nền cho phát hiện node không phản hồi và nhiều cơ chế liên quan | Không trực tiếp sửa network/ownership |

Không tự suy từ tên config rằng chúng tương đương nhau hoặc có thể bật cùng lúc để “giữ service luôn xanh”.

## 14. cluster-node-timeout và việc phát hiện nút lỗi

Cấu hình ví dụ:

```conf
cluster-node-timeout 15000
```

Giá trị được tính bằng **mili giây**.

Đây là tham số quan trọng trong phát hiện một node không reachable. Redis sẽ dùng nó cùng heartbeat/gossip và các điều kiện nội bộ để chuyển một node từ trạng thái bình thường sang `PFAIL`, rồi có thể tới `FAIL` khi đa số primary xác nhận.

### 14.1. Timeout không phải thời gian failover cố định

Không được suy rằng `cluster-node-timeout=15000` nghĩa là “failover hoàn tất chắc chắn sau đúng 15 giây”.

Còn các bước:
- Peer gửi/nhận PING/PONG.
- PFAIL được nhận định cục bộ.
- Failure reports lan qua gossip.
- Đa số primary xác nhận FAIL.
- Replica đủ điều kiện bầu cử.
- Bầu epoch mới, promote và thông báo slot ownership.
- Client cập nhật topology và reconnect.

Thời gian thực có thể tăng do network, I/O, tải máy và khả năng chọn replica.

### 14.2. Quá ngắn gây false positive

Nếu timeout quá thấp so với network RTT, pause VM/GC, CPU hoặc tải cluster bus, những node còn hoạt động có thể bị đánh dấu PFAIL/FAIL không cần thiết, gây failover không mong muốn.

### 14.3. Quá dài kéo dài gián đoạn

Nếu timeout quá cao, Cluster có thể phát hiện node thật sự chết chậm, kéo dài thời gian request tới shard lỗi trả timeout và thời gian phục hồi.

Đừng đổi timeout trong production để “chữa” một kết nối bị firewall chặn. Cần sửa mạng/endpoint và đánh giá SLO trước.

## 15. Cluster bus: node vẫn PONG nhưng cluster vẫn FAIL

Redis Cluster dùng các kết nối **node-to-node cluster bus**, tách với kết nối client thông thường.

```text
             Java client
                 |
          Client data port
                 |
                 v
           Redis Primary A
                 |
         Cluster bus / gossip
                 |
           Redis Primary B
                 |
           Redis Primary C
```

Ở nhiều deployment Redis Cluster, cluster bus port truyền thống mặc định bằng **data port + 10000**, nhưng có thể cấu hình riêng bằng `cluster-port`/thông tin announce tùy phiên bản và cách triển khai.

### 15.1. Mở cổng client chưa đủ

Nếu client gọi:

```redis
PING
```

và nhận:

```text
PONG
```

thì chỉ chứng minh **đường client–Redis process** tại thời điểm đó hoạt động. Redis node có thể không liên lạc được với những primary khác qua cluster bus, gây PFAIL/FAIL hoặc mất majority.

### 15.2. Kiểm tra các lớp mạng

- Firewall giữa những Redis node.
- Cluster bus port thực tế, không chỉ công thức data port + 10000.
- NAT/container advertised IP và port.
- DNS/hostname announce nếu dùng.
- Security Group/Kubernetes NetworkPolicy.
- TLS/cluster bus TLS theo cấu hình và phiên bản.
- Load balancer có phù hợp giao thức node-to-node không.
- Hạn mức kết nối, lỗi NIC, packet loss, latency.

Khi một nhóm node cùng bị PFAIL trong một AZ/subnet, cần xem network partition trước khi kết luận tất cả process Redis đồng thời crash.

### 15.3. Không đo connectivity bằng một host

Một probe chạy từ máy A đến máy B không chứng minh **B có thể nói chuyện với C**. Failover và gossip phụ thuộc mạng giữa các Redis nodes; điều tra phải đo theo **đường giao tiếp thực sự của các peer**.

## 16. Majority của primary và khả năng failover

Redis Cluster cần khả năng **liên lạc với đa số primary** để phối hợp quyết định nhất định và tránh hai phía phân vùng cùng nhận ghi vô hạn.

Ví dụ ba primary P1/P2/P3:

```text
Trước partition:
  P1 <----> P2 <----> P3
   |         |         |
  R1        R2        R3

Sau partition:
  Nhóm A: P1, R1        Nhóm B: P2, P3, R2, R3
        1/3                    2/3
       thiểu số                đa số
```

Ở nhóm thiểu số, Redis Cluster có thể chuyển `cluster_state:fail` và từ chối traffic khi nhận thấy không còn majority.

Ở nhóm đa số, nếu P1 đã bị xác nhận FAIL và R1 không thể được bầu vì cũng bị phân vùng cùng P1, các slot do P1 phục vụ vẫn có thể không có owner khả dụng. Với `cluster-require-full-coverage yes`, **nhóm đa số cũng có thể bị ảnh hưởng toàn bộ cluster** do thiếu slot.

### 16.1. Majority chưa đủ nếu không có replica phù hợp

Việc đa số primary còn sống không tự thay thế được P1. Phải có replica có thể được bầu hợp lệ cho những slot P1 phục vụ, hoặc P1 phải hồi phục; nếu không, cluster vẫn thiếu khả năng phục vụ những slot đó.

### 16.2. Tính khả dụng sau failover

Khi replica R1 ở phía có majority được promote hợp lệ:
- R1 trở thành primary mới cho các slot của P1.
- Cluster cập nhật epoch/ownership.
- Các node khác học topology mới qua gossip.
- Client có thể nhận `MOVED` cho những key trước đây ở P1.
- Có thể có khoảng gián đoạn trước khi mọi primary và client hội tụ.

Không dùng `CLUSTER FAILOVER TAKEOVER` để ép một replica trong nhánh thiểu số thành primary, trừ khi có kế hoạch recovery rất cụ thể và hiểu rủi ro split-brain/data loss.

### 16.3. Dữ liệu đã ACK vẫn có thể mất

Redis replication mặc định bất đồng bộ. Một primary cũ có thể đã trả `OK` cho lệnh ghi ngay trước khi fail, nhưng replica được promote chưa nhận lệnh đó. Failover có thể làm mất ghi đã ACK.

Các cơ chế `WAIT`/`WAITAOF` có thể tăng mức an toàn theo điều kiện và phiên bản nhưng **không biến Redis Cluster thành hệ thống nhất quán mạnh** hoặc hoàn toàn tránh mất dữ liệu.

## 17. Resharding và ownership tạm thời không nhất quán

Resharding di chuyển slot từ primary nguồn sang primary đích. Trong lúc chuyển, Redis dùng trạng thái migrating/importing, redirect `ASK` và cập nhật ownership khi dữ liệu đã được di chuyển theo quy trình thích hợp.

```text
Trước:
   Slot 8000 -> Primary A

Đang chuyển:
   A (migrating) ----- keys -----> B (importing)
   ASK redirect cho một số request

Sau:
   Slot 8000 -> Primary B
   MOVED redirect đối với client giữ slot map cũ
```

### 17.1. Importing/migrating không đồng nghĩa slot thiếu

Trong khi slot đang chuyển, source có thể vẫn là owner hợp lệ, còn destination nhận yêu cầu thông qua `ASKING` cho những key đã/chưa được chuyển theo giao thức. Không kết luận “slot không có owner” chỉ vì thấy annotation chuyển slot.

### 17.2. Một reshard bị gián đoạn có thể gây lỗi kéo dài

Nếu quy trình bị dừng giữa chừng:
- Một số key đã sang đích.
- Một số key vẫn ở nguồn.
- Client nhận nhiều `ASK` hoặc `TRYAGAIN`.
- Range/epoch có thể chưa hội tụ đúng.
- Công cụ kiểm tra có thể cảnh báo open slots hoặc trạng thái migration chưa hoàn tất.

**Không tự chạy script gán owner lại** khi chưa biết dữ liệu đang nằm ở hai bên thế nào. Cần kế hoạch hoàn tất hoặc rollback migration có kiểm kê key, backup và xác minh.

### 17.3. Tại sao MGET nhiều key cùng slot có thể tạm lỗi?

Trong lúc reshard, hai key thuộc **cùng slot** có thể đang nằm trên các node khác nhau. Một lệnh `MGET` cùng slot đôi khi vẫn trả `TRYAGAIN` để tránh thực thi ở trạng thái chưa thể đáp ứng an toàn.

Đây là điều khác với `CROSSSLOT` (các key thuộc **slot khác nhau** do cách đặt tên/key layout).

## 18. Quy trình chẩn đoán không phá dữ liệu: sáu lớp kiểm tra

Một runbook có ích cần đặt **quan sát trước sửa đổi**. Với một incident Redis Cluster, có thể chia thành sáu lớp:

```text
Lớp 1: Ứng dụng
  Timeout, CLUSTERDOWN, MOVED, error rate, affected keys
                  |
                  v
Lớp 2: Cluster health
  CLUSTER INFO, slots assigned/ok/pfail/fail
                  |
                  v
Lớp 3: Slot ownership
  CLUSTER SHARDS/SLOTS, CLUSTER NODES, ranges
                  |
                  v
Lớp 4: Redis processes / network
  ROLE, INFO replication, PING, cluster bus, routing
                  |
                  v
Lớp 5: Persistence / resources
  INFO persistence, memory, disk, CPU, OOM, logs
                  |
                  v
Lớp 6: Recovery and verification
  restore connectivity/failover/migration, then cross-check
```

### 18.1. Lớp 1 — Thu dấu hiệu từ ứng dụng

Trước hết trả lời:

- Lỗi có ảnh hưởng **mọi key** hay chỉ một nhóm key/slot?
- Chỉ write bị lỗi hay cả GET?
- Lỗi xuất hiện trên một service/client hay toàn bộ?
- Có `MOVED`/`ASK`/`TRYAGAIN` tăng sau thay đổi topology không?
- Có bản deploy client Java, thay chứng chỉ/TLS hoặc thay firewall gần đây không?
- Lỗi theo thời gian đã bắt đầu trước hay sau quá trình resharding/failover?
- Các request đã timeout có tác dụng ghi không chắc chắn không?

Nếu chỉ một client báo `MOVED` và những client khác chạy bình thường, đừng mặc nhiên thực hiện thao tác cứu cluster.

### 18.2. Lớp 2 — CLUSTER INFO trên nhiều primary

Đọc `CLUSTER INFO` từ ít nhất hai node còn truy cập được, tốt nhất là mọi primary:

```redis
CLUSTER INFO
```

Ghi lại **đồng thời**:
- Host/port/node ID.
- Timestamp quan sát.
- `cluster_state`.
- `cluster_slots_assigned`, `cluster_slots_ok`, `cluster_slots_pfail`, `cluster_slots_fail`.
- `cluster_known_nodes`, `cluster_size`, `cluster_current_epoch`.

Nếu hai node có trạng thái khác nhau, đó là **dữ kiện điều tra**, không nên lấy một node bất kỳ làm sự thật duy nhất.

### 18.3. Lớp 3 — Đối chiếu range và role

```redis
CLUSTER NODES
CLUSTER SHARDS
```

Nếu Redis cũ chưa có `CLUSTER SHARDS`, dùng `CLUSTER SLOTS`.

Kiểm tra:
- Range bao phủ 0..16383 chưa?
- Có số slot nào không xuất hiện?
- Có slot được hai node cùng nhận quyền không?
- Primary có flag `fail?` hoặc `fail`?
- Replica nào theo primary bị lỗi?
- Có annotation `migrating`/`importing` chưa hoàn tất?
- Config epoch và node IDs có nhất quán giữa các primary?

### 18.4. Lớp 4 — Kiểm tra kết nối và replication

Trên từng Redis node được phép truy cập:

```redis
PING
ROLE
INFO replication
```

`PING` có thể thành công nhưng `ROLE`/cluster gossip sai. Trên replica, chú ý `master_link_status` và sync state; trên primary, xem số replica connected và replication offsets.

Kết hợp log hệ thống để kiểm tra node-to-node cluster bus. Không đổi slot ownership chỉ vì một link đang `disconnected`.

### 18.5. Lớp 5 — Kiểm tra tài nguyên/persistence

```redis
INFO persistence
INFO memory
INFO stats
```

Tìm:
- RDB/AOF lỗi và `MISCONF`.
- Process OOM/restart, thiếu memory cho `fork()`.
- Disk đầy/read-only.
- CPU nghẽn khiến heartbeat trễ.
- File descriptor/connection exhaustion.
- Network packet loss/timeout giữa node.

Các lỗi này có thể **gây PFAIL/FAIL như hiệu ứng thứ cấp**.

### 18.6. Lớp 6 — Khôi phục và xác minh

Chỉ sau khi phân loại chính xác mới chọn:
- Sửa firewall/routing/cluster bus.
- Khởi động lại node với dữ liệu cũ được bảo vệ đúng cách.
- Khôi phục replication/failover theo quy trình được phê duyệt.
- Hoàn tất hoặc rollback resharding đã bị gián đoạn.
- Gán các slot thực sự unassigned dựa trên kế hoạch ownership và dữ liệu.
- Khắc phục loss of majority.
- Cập nhật client slot map hoặc cấu hình discovery.

Khi khôi phục, xác nhận **mọi slot và primary**, không chỉ một request `GET` đã thành công.

## 19. Ma trận CLUSTER INFO: đọc chỉ số và suy luận có giới hạn

Các dòng sau là **tình huống minh họa**, không phải dữ liệu thu từ một cluster thật:

| Tình huống | State | Assigned | OK | PFAIL | FAIL | Nhận định đầu tiên |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| A — Khỏe | `ok` | 16384 | 16384 | 0 | 0 | Slot đầy đủ, không có node bị PFAIL/FAIL theo góc nhìn này |
| B — Thiếu 100 slot | `fail` | 16284 | 16284 | 0 | 0 | Có slot unassigned |
| C — Primary FAIL | `fail` | 16384 | 10923 | 0 | 5461 | Một primary giữ 5461 slot bị đánh dấu FAIL |
| D — PFAIL tạm | Có thể `ok` | 16384 | 10923 | 5461 | 0 | Một primary bị nghi ngờ mất liên lạc |
| E — Mất đa số | `fail` | 16384 | Có thể vẫn rất cao | Tùy node | Tùy node | Cần xem partition/quorum, không chỉ slot |
| F — Partial coverage | Có thể `ok` nếu policy cho phép | 16284 | 16284 | 0 | 0 | Không đồng nghĩa truy cập được các slot thiếu |

### 19.1. Vì sao PFAIL chưa nhất thiết dẫn đến cluster_state:fail?

PFAIL là trạng thái **nghi ngờ** của một node; Redis chưa xác nhận bằng failure reports của đa số primary. Các slot được đánh dấu PFAIL chưa tự là các slot ở trạng thái FAIL. Tuy nhiên, client có thể gặp timeout khi gửi request tới node nghi ngờ lỗi, nên không được bỏ qua cảnh báo.

### 19.2. Vì sao đủ 16.384 slot chưa đủ để gọi cụm khỏe?

Assigned chỉ nói **có thông tin owner**, không chứng minh owner đang reachable/healthy. Trong tình huống C, tất cả slot đều assigned nhưng 5.461 slot thuộc primary FAIL.

### 19.3. Vì sao có khi state=fail mà slots_ok cao?

Nếu một node ở phía thiểu số không liên lạc được với majority, nó có thể đánh dấu cluster failed do **network partition/quorum**. Số slot mà nó đã học trong topology vẫn có thể đầy đủ hoặc chỉ mới có PFAIL.

### 19.4. Các con số thay đổi theo thời điểm

`CLUSTER INFO` là một **snapshot** tại thời điểm hỏi. Trong failover, các node có thể nhất thời báo khác nhau; không lấy hai ảnh chụp cách nhau nhiều giây rồi suy có lỗi số học.

## 20. Bài thực hành CLI A — kiểm tra cluster khỏe

Chỉ dùng cluster thử nghiệm đã được cung cấp, với quyền đọc các lệnh quản trị:

```bash
redis-cli -c -h 127.0.0.1 -p 7000
```

Trong CLI:

```redis
PING
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
```

Trên Redis trước 7.0, thay `CLUSTER SHARDS` bằng:

```redis
CLUSTER SLOTS
```

### 20.1. Kết quả mong đợi

- `PING` trả `PONG`.
- `CLUSTER INFO` trả `cluster_state:ok`.
- `cluster_slots_assigned:16384`.
- `cluster_slots_ok:16384`.
- `cluster_slots_pfail:0`, `cluster_slots_fail:0`.
- `CLUSTER SHARDS` mô tả các range không có gap ở 0..16383.
- Các primary/replica có trạng thái như topology dự kiến.

### 20.2. Không phán đoán từ một dấu hiệu

Dù `PING` và `GET` đều thành công, hãy cố ý trả lời: “Đã kiểm tra được **bao nhiêu slot**?” Nếu chỉ query một key, bạn mới biết một đường truy cập hoạt động, **không biết cả 16.384 slot**.

## 21. Bài thực hành CLI B — kiểm tra slot map không cần sửa

Chạy từ shell ở máy có `redis-cli`:

```bash
redis-cli --cluster check 127.0.0.1:7000
```

Đọc output và ghi lại:

1. Có báo đầy đủ 16.384 slot?
2. Có cảnh báo open slots/importing/migrating?
3. Số primary thực đang giữ slot?
4. Có node unreachable hoặc topology không nhất quán?
5. Đầu ra ở lần chạy này có khác với một primary khác?

### 21.1. Nếu thấy cảnh báo, không bấm “fix” ngay

Trong các bài lab sau, **chỉ phân tích output**. Không chạy:

```text
redis-cli --cluster fix ...
redis-cli --cluster reshard ...
redis-cli --cluster rebalance ...
```

trừ khi một bài thực hành quản trị riêng đã cấp quyền, xác nhận backup và có hướng dẫn recovery rõ ràng.

### 21.2. Kiểm tra CLUSTER KEYSLOT để xác định key bị ảnh hưởng

Nếu Java log lỗi với key:

```text
prod:shop:order:{order42}:state
```

thì có thể kiểm tra:

```redis
CLUSTER KEYSLOT prod:shop:order:{order42}:state
```

Sau đó ánh xạ **số slot trả về** tới `CLUSTER SHARDS`/`NODES` để tìm primary/replica và tình trạng ownership.

Đừng suy rằng chuỗi `order42` ứng với một số slot cụ thể khi chưa chạy lệnh hoặc hàm CRC16 đúng.

## 22. Bài thực hành phân loại PFAIL và FAIL

Giả sử các kết quả `CLUSTER NODES` minh họa:

```text
aaa111 10.0.0.11:7000@17000 master - 0 0 3 connected 0-5460
bbb222 10.0.0.12:7000@17000 master,fail? - 0 0 4 disconnected 5461-10922
ccc333 10.0.0.13:7000@17000 master - 0 0 5 connected 10923-16383
```

Câu hỏi:
- Node nào đang bị nghi ngờ không reachable?
- Các slot của node đó nằm trong khoảng nào?
- `fail?` đã đủ để kết luận quá trình failover hoàn tất chưa?
- Cần hỏi các node khác xem họ có cùng đánh giá hay không?
- Nếu cấu hình replication có replica B, replica đó đang ở trạng thái gì?

Sau đó nếu flag chuyển thành:

```text
master,fail
```

hãy mô tả quá trình có thể xảy ra: gossip failure reports, đa số primary xác nhận, replica election nếu có replica đủ điều kiện, thay đổi ownership và client nhận redirect.

### 22.1. Kiểm tra failure reports

Redis Cluster hỗ trợ:

```redis
CLUSTER COUNT-FAILURE-REPORTS <node-id>
```

Thay `<node-id>` bằng ID đầy đủ của node cần quan sát. Lệnh trả **số failure report chưa hết hạn mà node nhận lệnh đang giữ từ các node khác**. Nó **không bao gồm nhận định riêng của node đang trả lời**.

Đây là chỉ số hỗ trợ debug, không phải công thức duy nhất để dự đoán chính xác thời điểm failover.

### 22.2. Vì sao “số report = 0” không chứng minh node khỏe?

Failure reports có **thời gian tồn tại giới hạn** (theo giao thức thường liên quan hai lần node timeout), và kết quả phụ thuộc node được hỏi. Một node mới mất kết nối hoặc một partition khiến gossip chưa đến có thể trả 0 dù network đang có vấn đề.

Hãy kết hợp `CLUSTER NODES`, `CLUSTER INFO`, node logs và kiểm tra cluster bus.

## 23. Bài thực hành mô phỏng slot thiếu trên giấy

Không cần phá topology thật. Giả sử `CLUSTER SHARDS` từ một node trả:

```text
Primary A: 0-5460
Primary B: 5461-9999
Primary C: 10100-16383
```

Hãy tính:
- Tổng assigned là bao nhiêu?
- Range nào thiếu?
- Có thể kết luận primary B đã chết không?
- `cluster_slots_fail` có bắt buộc lớn hơn 0 không?
- Với `cluster-require-full-coverage yes`, điều gì có thể xảy ra với các request?

**Lời giải:**

- Khoảng thiếu là `10000..10099`.
- Số slot thiếu = `10099 - 10000 + 1 = 100`.
- Số assigned = `16384 - 100 = 16284`.
- Không có căn cứ kết luận một node đã chết; có thể chỉ là slot mapping không đầy đủ.
- `cluster_slots_fail` có thể vẫn bằng 0.
- Cluster có thể bị đánh dấu `fail` do thiếu coverage.

**Điều không nên làm:** tự chạy `CLUSTER ADDSLOTS 10000 ... 10099` lên primary nào đó chưa kiểm tra dữ liệu/key ownership cũ. Đây không phải chỉ là phép điền số vào bảng.

## 24. Bài thực hành mô phỏng node bị lỗi trên giấy

Topology ban đầu:

```text
P1: 0-5460        Replica R1
P2: 5461-10922    Replica R2
P3: 10923-16383   Replica R3
```

Giả sử P2 crash, R2 vẫn healthy và kết nối được đa số primary.

### 24.1. Giai đoạn trước failover

- `CLUSTER NODES` trên các node khác có thể gắn `fail?`, rồi `fail` cho P2.
- Các slot `5461..10922` có thể tạm không phục vụ.
- Với full coverage được yêu cầu, `cluster_state` có thể chuyển fail.
- Client có thể nhận timeout hoặc CLUSTERDOWN.

### 24.2. Giai đoạn sau failover hợp lệ

- R2 được bầu và trở thành primary mới.
- Ownership `5461..10922` chuyển sang R2.
- `cluster_slots_ok` có thể trở lại 16384.
- `cluster_slots_fail` có thể về 0 sau khi topology hội tụ.
- Client cũ nhận `MOVED` và làm mới slot map.

### 24.3. Điều gì còn phải kiểm tra?

- Replica R2 có thật sự đủ dữ liệu mới nhất theo SLA không?
- Các write trước khi P2 crash đã replicate chưa?
- Replica R2 đang có RDB/AOF khỏe không?
- Những client bị timeout có write outcome không chắc chắn không?
- Sau failover, P2 cũ trở lại có được cấu hình đúng thành replica không?
- Các request nghiệp vụ đã dùng idempotency chưa?

Một cluster chuyển từ fail sang ok **không bảo đảm không mất dữ liệu đã ACK** trong thời điểm failover.

## 25. Tình huống lỗi: cluster bị chia mạng

Giả sử ba primary và các replica chia thành hai phía:

```text
Nhóm A: P1, R1              Nhóm B: P2, P3, R2, R3
         1/3                         2/3 primary
         thiểu số                    đa số
```

### 25.1. Nhóm thiểu số

P1 có thể mất liên lạc với đa số primary. Sau khoảng thời gian/điều kiện của giao thức, nó có thể chuyển `cluster_state:fail` và từ chối các command để tránh tiếp tục phục vụ như bình thường trong partition.

### 25.2. Nhóm đa số

P2/P3 có thể xác nhận P1 `FAIL`. Tuy nhiên, nếu R1 cũng ở phía P1, không có replica phù hợp ở phía đa số để thay thế P1. Những slot của P1 thiếu đường phục vụ.

Với `cluster-require-full-coverage yes`, nhóm đa số **cũng có thể** không phục vụ yêu cầu bình thường dù họ chiếm đa số primary.

### 25.3. Nếu R1 nằm ở nhóm đa số?

Khi một replica của P1 có đủ điều kiện và giành được phiếu bầu từ majority, R1 có thể được promote để tiếp nhận slot của P1. Sau đó nhóm đa số có thể khôi phục khả năng phục vụ.

Tình huống vẫn cần đánh giá **replication lag và mất acknowledged write**.

### 25.4. Không tự ép hai nhánh thành hai cluster hoạt động

Không dùng `CLUSTER RESET`, `FAILOVER TAKEOVER` hay tùy tiện đổi cấu hình epoch để “cho cả hai nhóm chạy” khi chưa có kế hoạch chống split-brain và reconciliation. Với dữ liệu giao dịch, yêu cầu correctness có thể buộc tạm dừng write đến khi topology thống nhất.

## 26. Java/Jedis: health probe quan sát CLUSTER INFO

Giám sát chỉ qua `PING` là chưa đủ. Một probe nên lấy `CLUSTER INFO` từ **từng node cần theo dõi**, và kiểm tra các invariant cụ thể.

Ví dụ Java dùng Jedis trên endpoint Redis Cluster được phép truy cập. API `Jedis.clusterInfo()` được minh họa theo những phiên bản Jedis có hỗ trợ lệnh này; cần xác minh version và cấu hình TLS/auth của dự án.

```java
import java.util.HashMap;
import java.util.Map;

import redis.clients.jedis.Jedis;

public final class RedisClusterHealthProbe {
    public record ClusterHealth(
            String state,
            int assigned,
            int healthy,
            int pfail,
            int fail,
            int knownNodes,
            int primaryCount) {

        public boolean fullyHealthy() {
            return "ok".equals(state)
                    && assigned == 16384
                    && healthy == 16384
                    && pfail == 0
                    && fail == 0;
        }

        public int unassigned() {
            return 16384 - assigned;
        }
    }

    private static Map<String, String> parse(String info) {
        Map<String, String> result = new HashMap<>();
        for (String line : info.split("\\r?\\n")) {
            if (line.isBlank()) {
                continue;
            }
            int idx = line.indexOf(':');
            if (idx > 0) {
                result.put(line.substring(0, idx), line.substring(idx + 1));
            }
        }
        return result;
    }

    private static int requiredInt(Map<String, String> info, String key) {
        String raw = info.get(key);
        if (raw == null) {
            throw new IllegalStateException("Missing metric: " + key);
        }
        return Integer.parseInt(raw);
    }

    private static ClusterHealth read(Jedis jedis) {
        Map<String, String> info = parse(jedis.clusterInfo());
        String state = info.getOrDefault("cluster_state", "unknown");

        return new ClusterHealth(
            state,
            requiredInt(info, "cluster_slots_assigned"),
            requiredInt(info, "cluster_slots_ok"),
            requiredInt(info, "cluster_slots_pfail"),
            requiredInt(info, "cluster_slots_fail"),
            requiredInt(info, "cluster_known_nodes"),
            requiredInt(info, "cluster_size")
        );
    }

    public static void main(String[] args) {
        // Chỉ là endpoint lab được phép truy cập.
        try (Jedis jedis = new Jedis("127.0.0.1", 7000)) {
            ClusterHealth h = read(jedis);

            System.out.println("state      = " + h.state());
            System.out.println("assigned   = " + h.assigned());
            System.out.println("unassigned = " + h.unassigned());
            System.out.println("healthy    = " + h.healthy());
            System.out.println("pfail      = " + h.pfail());
            System.out.println("fail       = " + h.fail());
            System.out.println("nodes      = " + h.knownNodes());
            System.out.println("primaries  = " + h.primaryCount());

            if (!h.fullyHealthy()) {
                System.err.println(
                    "Redis Cluster degraded or incomplete: investigate");
            }
        }
    }
}
```

### 26.1. fullyHealthy là điều kiện của probe, không phải định nghĩa mọi SLO

Hàm `fullyHealthy()` trên cố tình **nghiêm ngặt**: chỉ đạt khi slot đầy đủ, không có PFAIL/FAIL và node báo `ok`.

Đây là mức kiểm tra **topology healthy**, không thay thế:
- Kiểm tra đủ replica cho mỗi primary.
- AOF/RDB persistence khỏe.
- Disk/memory/CPU không bão hòa.
- Độ trễ đọc/ghi ở các shard.
- Nghiệp vụ có thể chấp nhận partial availability hay không.

Trên môi trường `cluster-require-full-coverage no`, một Cluster vẫn có thể phục vụ **một phần** khi `fullyHealthy()` trả false. Nên tách “degraded” và “unavailable” thay vì gộp mọi thứ thành 503.

### 26.2. Kiểm tra một endpoint chưa đủ

`Jedis` ở ví dụ nối **trực tiếp một node**, không tự tổng hợp tình trạng của tất cả primary.

Với monitoring production:
- Discover topology/seed endpoints an toàn.
- Thu `CLUSTER INFO` từ tất cả primary/replica phù hợp.
- Lưu timestamp và endpoint của từng phép đo.
- So sánh slot map/epoch giữa những primary.
- Cảnh báo khi một node `fail` nhưng node khác `ok`, vì có thể là network partition.
- Không chỉ query một node qua load balancer rồi coi là đánh giá toàn cluster.

### 26.3. Dùng kết quả read-only cho quyết định ứng dụng

Nếu chỉ có một replica bị fail mà tất cả slot vẫn phục vụ, có thể cảnh báo HA degraded nhưng chưa cần chặn mọi request.

Ngược lại, nếu các slot quan trọng unassigned hoặc owner FAIL, application phải chuyển sang **degraded mode có chủ đích**, tránh trả dữ liệu thiếu như thể đầy đủ.

`CLUSTER INFO` là một tín hiệu cho hệ thống điều phối; không tự thay đổi ownership trong phương thức healthcheck.

## 27. Java client: xử lý lỗi topology và retry

Một cluster-aware client (ví dụ Jedis Cluster hoặc Lettuce Cluster) nên:
1. Khởi tạo topology từ các seed node.
2. Học slot→primary và replica mapping.
3. Định tuyến lệnh đến đúng node.
4. Theo `MOVED` để cập nhật slot map khi ownership đổi.
5. Theo `ASK` tạm khi migration.
6. Retry bounded/backoff cho một số lỗi tạm thời như `TRYAGAIN`.
7. Phân loại `CLUSTERDOWN` và kiểm tra cluster state trước khi retry dài.
8. Không retry lệnh ghi **không idempotent** mù quáng sau timeout.

### 27.1. Pseudo-code xử lý request

```java
// Pseudocode minh họa chính sách, không phải API Jedis đầy đủ.
Response executeRedis(Command command, Request request) {
    try {
        return clusterAwareClient.execute(command);
    } catch (CrossSlotException e) {
        // Lỗi mô hình key, retry không giúp được.
        throw new BadKeyLayoutException(e);
    } catch (ClusterDownException e) {
        // Cluster down: circuit breaker và báo degraded.
        metrics.clusterDown.increment();
        throw new DependencyUnavailableException(e);
    } catch (MovedOrAskException e) {
        // Client cluster-aware thường xử lý redirect này
        // bên trong driver, với số lần chuyển hướng giới hạn.
        throw new RetryThroughClusterClientException(e);
    } catch (ConnectionTimeoutException e) {
        // Không biết chắc Redis đã thực thi lệnh ghi chưa.
        // Chỉ retry nếu yêu cầu có idempotency/reconciliation.
        return recoverUsingRequestId(request);
    }
}
```

Các lớp ngoại lệ trong đoạn **pseudo-code** là tên mô tả ý tưởng, không phải class Jedis có thể biên dịch nguyên xi. Khi triển khai cần dùng type exception thật của dependency và phân biệt lỗi socket, Redis reply và request đã gửi.

### 27.2. Không tự cài phần mềm sửa cluster trong đường request

Một API `GET` thất bại không được tự gọi:
- `CLUSTER SETSLOT`.
- `CLUSTER MEET`.
- `CLUSTER FAILOVER`.
- `redis-cli --cluster fix`.

Những lệnh trên thuộc **quy trình vận hành quản trị được cấp quyền** và có nguy cơ sửa topology. HTTP request không có đủ ngữ cảnh để thực hiện recovery an toàn.

### 27.3. Client phải hỗ trợ endpoint được announce

Nếu Redis Cluster trả `MOVED 1234 10.10.0.5:7000` nhưng Java không thể truy cập endpoint này do NAT/Kubernetes routing/TLS, client có thể lặp lỗi dù node Redis thực sự khỏe.

Cần kiểm tra địa chỉ announce, DNS/hostname và kết nối giữa vùng chạy application với mọi data node của cluster.

## 28. Monitoring và alerting theo mức độ nghiêm trọng

| Tín hiệu | Mức gợi ý | Nội dung cần phân loại |
| --- | --- | --- |
| `cluster_state:fail` | Cao | Mất slot, failed owner hoặc mất majority |
| `cluster_slots_assigned < 16384` | Cao | Có unassigned slots |
| `cluster_slots_fail > 0` | Cao | Một số slot thuộc node đã FAIL |
| `cluster_slots_pfail > 0` | Cảnh báo sớm | Nghi mạng/node bị nghi ngờ lỗi |
| `cluster_known_nodes` giảm bất ngờ | Trung bình/Cao | Topology membership hoặc network |
| `cluster_size` đổi bất thường | Trung bình/Cao | Một primary ngừng giữ slot/failover/reshard |
| Nhiều `MOVED` liên tiếp | Trung bình | Client slot cache cũ hoặc churn topology |
| `TRYAGAIN` tăng khi migration | Trung bình/Cao | Reshard kéo dài, key phân tán giữa source/target |
| Client `CLUSTERDOWN` error rate | Cao | Ảnh hưởng trực tiếp request |
| Cluster bus link `disconnected` | Cảnh báo sớm | Node-to-node network, announce, firewall |
| Replica thiếu hoặc lag cao | Trung bình/Cao | Khả năng failover/RPO suy giảm |
| RDB/AOF lỗi | Cao | Nguy cơ mất dữ liệu bền vững |
| Địa chỉ announce không reachable | Cao với một nhóm client | Client có thể không đến được owner sau redirect |

### 28.1. Đếm số slot, không chỉ đếm node

Nếu một primary nắm 5.000 slot bị FAIL, ảnh hưởng của nó không nên được tính giống một replica không sở hữu slot đang FAIL.

Alerting nên có:
- Số slot unassigned.
- Số slot FAIL/PFAIL.
- Số primary phục vụ slot.
- Số replica healthy theo từng primary.
- Tỉ lệ request lỗi theo slot/primary.
- Thời lượng topology ở trạng thái fail.
- Kết quả đối soát dữ liệu sau failover.

### 28.2. Alert phải có thông tin hành động

Một alert “Redis cluster unhealthy” chưa đủ. Nên hiển thị:

```text
Environment: production
Cluster: shop-redis-cluster
Observer node: redis-primary-2
Timestamp: 2026-11-29T09:15:00+07:00

cluster_state: fail
slots_assigned: 16384
slots_ok: 10923
slots_pfail: 0
slots_fail: 5461

Suspected owner: primary-1 (flag=fail)
Replica availability: investigate
Cluster bus links: investigate
Action: follow node-failure/failover runbook
```

Các giá trị trên là **dữ liệu ví dụ**; không thay thế kết quả thực tế. Không ghi secret hoặc dữ liệu nhạy cảm trong thông báo.

## 29. Runbook khôi phục: phân loại trước khi chạm topology

### Bước 1 — Ghi nhận triệu chứng và phạm vi

- Alert bắt đầu khi nào?
- Ảnh hưởng GET, SET hay cả hai?
- Một số slot hay toàn bộ keyspace?
- Những client nào bị lỗi, từ network zone nào?
- Có deployment, thay chứng chỉ, thay network policy, reshard/failover gần đây?

Nếu có write timeout hoặc failover, ghi nhận **outcome chưa xác định** để nghiệp vụ đối soát, không lập tức retry toàn bộ.

### Bước 2 — Thu dữ liệu chỉ đọc từ nhiều node

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
ROLE
INFO replication
INFO persistence
```

Trên Redis cũ thay `CLUSTER SHARDS` bằng `CLUSTER SLOTS`.

Dùng `redis-cli --cluster check` nếu khả dụng. Lưu timestamp, endpoint và output của từng lần đọc.

### Bước 3 — Tính slot coverage và xác định owner hỏng

- `16384 - cluster_slots_assigned` = số slot chưa gán.
- `cluster_slots_fail` = số slot thuộc node FAIL.
- `cluster_slots_pfail` = số slot thuộc node PFAIL.
- `cluster_slots_ok` giúp ước lượng phần slot có owner không bị đánh dấu PFAIL/FAIL.
- `CLUSTER NODES`/`SHARDS` giúp tìm **đúng node** chịu trách nhiệm range lỗi.

Không dùng một giá trị `cluster_state` duy nhất làm căn cứ chuyển dữ liệu.

### Bước 4 — Phân nhánh sự cố

**Nhánh A: Slot thật sự unassigned.**

- Xác minh range thiếu và lịch sử cluster creation/reshard.
- Xem dữ liệu của slot có nằm trên node cũ hay đang migrate.
- Kiểm tra slot ownership giữa các primary, config epochs, backup.
- Lập kế hoạch gán lại đúng owner sau khi biết vị trí dữ liệu và rủi ro.
- Không gán ồ ạt sang một primary trống dữ liệu để trả lại status `ok`.

**Nhánh B: Slot assigned nhưng node owner FAIL.**

- Kiểm tra Redis process, cluster bus, CPU/memory/disk và khả năng kết nối.
- Xem replica của owner có thể được bầu failover hay không.
- Nếu failover đã xảy ra, xác minh owner mới và slot map được cập nhật.
- Nếu không thể failover, cân nhắc khôi phục node cũ/dữ liệu từ backup qua quy trình duyệt.

**Nhánh C: Majority không reachable / network partition.**

- Phân định các nhóm mạng còn liên lạc được.
- Kiểm tra firewall, route, endpoint announce, cluster bus.
- Không ép các nhóm thiểu số trở thành cluster ghi độc lập.
- Cân nhắc tạm chặn nghiệp vụ không chấp nhận dữ liệu phân kỳ.
- Khi mạng hồi phục, theo dõi cluster convergence và các write không chắc chắn.

**Nhánh D: Resharding bị gián đoạn.**

- Xác định source/destination, migrating/importing slot, key đã di chuyển.
- Theo runbook migrate/reshard chính thức, chuẩn bị backup và rollback.
- Không tự sửa config epoch hay xóa trạng thái migration bằng thao tác thủ công thiếu kiểm chứng.
- Sau hoàn tất, kiểm tra không còn open slots không mong muốn.

**Nhánh E: Cluster khỏe nhưng client lỗi routing.**

- Kiểm tra `MOVED`/`ASK`, client version, seed nodes, slot cache.
- Xem TLS/ACL/NAT/announce addresses.
- Refresh topology hoặc reconnect bằng cluster-aware client.
- Không đụng dữ liệu/ownership trên Redis khi vấn đề nằm ở client.

### Bước 5 — Khôi phục theo phương án được duyệt

Chỉ thực hiện những thao tác mutation/topology được admin chấp thuận và có:

1. Xác nhận nguyên nhân và phạm vi.
2. Bản sao dữ liệu/backup cần thiết.
3. Kế hoạch tránh xung đột slot ownership.
4. Kế hoạch kết nối client sau failover.
5. Phương án rollback nếu thao tác giữa chừng thất bại.
6. Người chịu trách nhiệm theo dõi RPO/RTO và nghiệp vụ.

Nếu dữ liệu thật đã bị phân kỳ, không chỉ sửa cluster map: cần **reconciliation nghiệp vụ**.

### Bước 6 — Xác minh tất cả điều kiện sau recovery

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO replication
INFO persistence
```

Kiểm tra:
- `cluster_state:ok` từ các primary.
- `cluster_slots_assigned:16384`.
- `cluster_slots_ok:16384` và `pfail=0`, `fail=0` nếu đặt mục tiêu fully healthy.
- Slot map không có gap/overlap bất thường.
- Các replica theo đúng primary và không còn sync lỗi.
- Mạng client tới endpoint announce hoạt động.
- Không còn `CLUSTERDOWN`/`TRYAGAIN` kéo dài.
- Một số request đọc/ghi thử trên key **được cấp phép** thành công.
- Dữ liệu nghiệp vụ và request timeout trước đó đã được đối soát.

### Bước 7 — Điều tra nguyên nhân và phòng ngừa

- Vì sao node fail? Disk, OOM, network, cấu hình, rolling update?
- Tại sao replica không thể failover nếu đã được triển khai?
- Có slot unassigned do một quy trình reshard chưa hoàn tất không?
- Cluster bus/NAT có được kiểm tra tự động trước thay đổi không?
- Client đang giữ slot map cũ quá lâu không?
- Có hệ thống giám sát per-primary và per-slot không?
- Hệ thống đã test thực tế failover/restore trong môi trường riêng chưa?

## 30. Phân biệt healthcheck L4, L7 và nghiệp vụ

Một Redis process vẫn có thể ở trạng thái:

```text
TCP port mở
PING -> PONG
CLUSTER INFO -> cluster_state:fail
SET -> CLUSTERDOWN
```

Vì vậy, healthcheck cần nhiều tầng:

| Tầng | Kiểm tra | Phát hiện được | Không phát hiện được |
| --- | --- | --- | --- |
| TCP/L4 | Kết nối tới port | Process/network có thể truy cập | Slot coverage, availability theo key |
| Redis command | `PING` | Redis phản hồi lệnh đơn giản | Cluster state/slot map |
| Cluster control | `CLUSTER INFO` | State và số slot theo node | Một số vấn đề client/persistence |
| Topology | `CLUSTER SHARDS`/`NODES` | Owner range, node flags | End-to-end business correctness |
| Synthetic request | Đọc/ghi key test trên nhiều slot | Khả năng phục vụ một số đường dữ liệu | Không tự chứng minh mọi key đúng |
| Business invariant | Kiểm tra trạng thái order, event, idempotency | Ảnh hưởng nghiệp vụ của incident | Không thay thế health infra |

### 30.1. Đặt readiness theo chính sách ứng dụng

Một cache chịu được partial availability có thể vẫn phục vụ một số request dù cluster chưa fully healthy. Một API giao dịch cần đủ slot có thể chọn **fail closed** nếu cluster không đầy đủ.

Không cài readiness “chỉ `PING`” cho tất cả hệ thống, nhưng cũng không cho mọi service auto-restart chỉ vì một replica bị PFAIL, gây cascading failure. Cần một chính sách degraded mode rõ ràng.

### 30.2. Không chạy các lệnh thay đổi cluster trong readiness

Health probe phải **read-only**. Tự gọi `CLUSTER MEET`/`FAILOVER`/`RESET` khi readiness thất bại có thể khiến cluster khó cứu hơn và che mất chứng cứ ban đầu.

## 31. Tình huống ứng dụng: một nhóm đơn hàng lỗi, nhóm khác vẫn đọc được

Một hệ thống thương mại điện tử lưu đơn hàng theo tag:

```text
prod:shop:order:{order42}:state
prod:shop:order:{order43}:state
prod:shop:order:{order44}:state
```

Giả sử slot của `order42` thuộc primary A, slot của `order43` thuộc primary B, còn `order44` thuộc primary C (chỉ là giả định).

### 31.1. Triệu chứng

- API tìm đơn `order42` báo `CLUSTERDOWN` hoặc timeout.
- API đơn `order43` vẫn có thể đọc thành công trong cấu hình partial coverage.
- UI hiển thị “không thấy order42” nếu Java catch exception rồi trả `null`.
- Dashboard đếm đơn bị thấp vì một shard không phục vụ.

### 31.2. Sai lầm cần tránh

**Sai:**

```java
try {
    return redis.get(orderKey);
} catch (Exception error) {
    return null; // Tự biến lỗi cluster thành "đơn hàng không tồn tại".
}
```

Cách này khiến sự cố hạ tầng giống hệt kết quả nghiệp vụ “không có đơn”.

### 31.3. Chính sách xử lý hợp lý hơn

Phân biệt:

- **Key không có trong cluster khỏe:** có thể là kết quả `not found` thật.
- **CLUSTERDOWN/owner không phục vụ:** trả lỗi dependency/unavailable, có thể HTTP 503 tùy API.
- **Timeout sau write:** outcome unknown, cần idempotency/reconciliation.
- **Stale read replica:** nếu là trạng thái nhạy cảm, đọc primary hoặc nguồn sự thật phù hợp.
- **Partial coverage:** không chạy tổng hợp cross-shard như thể kết quả đầy đủ nếu không có cờ “partial” rõ ràng.

Đối với thanh toán hoặc fulfillment, Redis có thể là read model/cache; nguồn sự thật phải có độ bền và giao dịch tương ứng nghiệp vụ.

### 31.4. Sau recovery: đừng chỉ test GET

Cần kiểm tra:
1. Client Java có thể route tới owner mới.
2. `cluster_slots_ok` trên các primary đã hồi phục.
3. Replica của owner mới hoạt động.
4. Những đơn hàng từng bị timeout có tồn tại đúng version.
5. Các event/transaction có side effect đã được đối soát.
6. Không có double processing do retry không idempotent.

## 32. Những lỗi thiết kế và chẩn đoán thường gặp

| Sai lầm | Hậu quả | Cách hiểu/khắc phục |
| --- | --- | --- |
| `PING` trả PONG nên cụm chắc chắn khỏe | Bỏ sót `cluster_state:fail` | Dùng `CLUSTER INFO` và slot map |
| `cluster_slots_assigned=16384` nghĩa không lỗi | Không thấy owner `FAIL` | Kiểm tra `slots_ok/pfail/fail` |
| `cluster_slots_fail=0` nghĩa không có vấn đề | Có thể thiếu slot/mất majority | Kiểm tra assigned, state và network |
| `PFAIL` giống hệt `FAIL` | Chẩn đoán failover sai | PFAIL nghi ngờ, FAIL được xác nhận |
| Node `disconnected` chắc chắn đã chết | Nhầm lỗi cluster bus với process crash | Kiểm tra các node khác và logs |
| Một replica chết khiến cả cluster down | Chẩn đoán quá mức | Replica không tự giữ slot; cần xem primary coverage |
| Có đa số primary thì tất cả slot tự hoạt động | Bỏ qua primary lỗi không có replica eligible | Xem failover và slot owner |
| Slot không có key thì không cần gán | Không tạo được key mới thuộc slot | Mọi slot cần ownership theo policy |
| Range inclusive bị tính thiếu một slot | Báo nhầm slot gap | Kiểm tra cả hai đầu range |
| `CLUSTER KEYSLOT` báo slot số N nên slot N khỏe | Nhầm hashing với topology | Kiểm tra SHARDS/SLOTS |
| `MOVED` là lỗi node chết | Sửa Redis không cần thiết | Cập nhật client slot map |
| `ASK` là ownership mới vĩnh viễn | Route sai trong reshard | ASK là tạm thời |
| `TRYAGAIN` là CROSSSLOT | Retry/sửa key sai | Khác biệt lỗi migration |
| `cluster-require-full-coverage no` sửa lỗi | Partial results mà không cảnh báo | Chỉ là policy availability |
| `cluster-allow-reads-when-down yes` tạo strong reads | Dữ liệu có thể stale/missing | Đọc khi down không tạo consistency |
| Tự gọi `CLUSTER SETSLOT` để xóa cảnh báo | Owner sai, dữ liệu không được migrate | Chỉ thay topology theo runbook |
| Chạy `redis-cli --cluster fix` như một lệnh check | Có thể sửa cluster không kiểm soát | Phân biệt check read-only và fix mutation |
| Một GET thử thành công nghĩa tất cả slot ổn | Không nhận ra lỗi theo shard | Test slot map và synthetic keys |
| Thay `cluster-node-timeout` để chữa firewall | Lỗi mạng vẫn tồn tại | Sửa network/announce trước |
| Ghi vào replica sau failover | `READONLY` hoặc dữ liệu phân kỳ | Cluster-aware client tìm primary |
| Retry `INCR` sau timeout vô hạn | Double count | Idempotency và đối soát |
| Một primary `CLUSTER INFO` đại diện mọi góc nhìn | Bỏ sót partition | Thu nhiều node, lưu timestamp |
| RDB/AOF khỏe nghĩa slot map khỏe | Hai lớp độc lập | Theo dõi persistence và cluster riêng |
| Redis Cluster tự bảo đảm acknowledged write tồn tại sau failover | Mất dữ liệu gần thời điểm sự cố | Đánh giá replication/WAIT/WAITAOF và source of truth |

## 33. Checklist production: phát hiện và xử lý Cluster không hợp lệ

1. **Đã hiểu 16.384 hash slot?** Mọi slot từ 0 đến 16383 có owner hợp lệ theo thiết kế.
2. **Có monitor `cluster_state` từ nhiều primary?** Không chỉ từ một endpoint load-balanced.
3. **Có cảnh báo khi `assigned < 16384`?** Đây là unassigned slots.
4. **Có cảnh báo khi `slots_fail > 0`?** Owner của những slot này đang FAIL.
5. **Có cảnh báo sớm khi `slots_pfail > 0`?** Kiểm tra network và heartbeat.
6. **Có so sánh `slots_ok` với `assigned`?** Hiểu tổng slot được phân loại.
7. **Có xem `CLUSTER NODES` flags?** `fail?`, `fail`, `handshake`, `noaddr`, `disconnected`.
8. **Có kiểm tra `CLUSTER SHARDS`?** Redis 7+; fallback `CLUSTER SLOTS` cho phiên bản cũ.
9. **Có phát hiện range gap/overlap?** Các đầu mút tính inclusive.
10. **Có kiểm tra replica theo từng primary?** Không chỉ đếm `cluster_known_nodes`.
11. **Có đo cluster bus thực tế?** Firewall, NAT, DNS, announced endpoints.
12. **Có chính sách node-timeout rõ ràng?** Không quá nhạy hoặc quá chậm.
13. **Có hiểu majority?** Thiểu số có thể ngừng phục vụ khi partition.
14. **Có chính sách full coverage?** Quyết định rõ có chấp nhận partial availability không.
15. **Có hiểu reads-when-down?** Không coi stale read là dữ liệu hoàn chỉnh.
16. **Có phân loại `CLUSTERDOWN`/`MOVED`/`ASK`/`TRYAGAIN`/`CROSSSLOT`?** Không retry cùng một cách.
17. **Có giới hạn retry/circuit breaker?** Tránh retry storm khi cluster down.
18. **Có idempotency cho write?** Timeout/failover có thể tạo outcome không rõ.
19. **Có nguồn sự thật cho dữ liệu quan trọng?** Redis Cluster không thay transaction tài chính.
20. **Có bảo vệ quyền lệnh quản trị?** Service thường không được sửa slot ownership.
21. **Có backup trước recovery?** Không tự gán slot lên node trống dữ liệu.
22. **Có kiểm tra migration state?** Phân biệt open slot với unassigned slot.
23. **Có runbook cho node FAIL?** Kiểm tra replica, failover, recovery và dữ liệu đã ACK.
24. **Có runbook cho slot gap?** Xác minh ownership, key locations và lịch sử reshard.
25. **Có kiểm tra data loss sau failover?** Đối soát order/event/version.
26. **Có test khả năng phục vụ nhiều slot?** Không chỉ `PING` hoặc một key.
27. **Có metrics persistence?** RDB/AOF của từng node phải được theo dõi riêng.
28. **Có log topology change?** Epoch, node ID, slot map, MOVED, client reconnect.
29. **Có test network partition an toàn?** Chỉ trong môi trường lab cô lập.
30. **Có kế hoạch rollback trước thao tác mutation?** Bao gồm owner mới, dữ liệu và client routing.

## 34. Câu hỏi tự đánh giá

1. Redis Cluster có bao nhiêu slot và dùng công thức nào để tính slot của key?
2. Vì sao `cluster_slots_assigned=16384` chưa đủ chứng minh Cluster khỏe?
3. Nếu `cluster_slots_assigned=16284`, số slot chưa gán là bao nhiêu?
4. Với `cluster_slots_fail=5461`, điều đó nói gì về những slot đã được gán?
5. `cluster_slots_pfail` khác `cluster_slots_fail` ra sao?
6. `PFAIL` được xác nhận thành `FAIL` bởi cơ chế nào?
7. Vì sao `CLUSTER NODES` có `disconnected` nhưng chưa chắc node chết?
8. `cluster_size` là số primary phục vụ slot hay tổng primary+replica?
9. Khi nào `cluster_state` có thể fail dù slot map đầy đủ?
10. `CLUSTER SHARDS` có từ Redis phiên bản nào?
11. Vì sao các range trong `CLUSTER SLOTS` cần tính đủ hai đầu?
12. `CLUSTER KEYSLOT` có xác nhận slot hiện có owner còn sống không?
13. Lệnh `redis-cli --cluster check` và `--cluster fix` khác nhau ra sao?
14. `MOVED` và `ASK` khác nhau như thế nào?
15. Vì sao một lệnh MGET cùng slot vẫn có thể nhận `TRYAGAIN` khi reshard?
16. `CROSSSLOT` có nghĩa Cluster đã down không?
17. Khi primary có slot bị FAIL mà không có replica eligible, nhóm đa số có tự thay thế được không?
18. Cờ `cluster-require-full-coverage no` thay đổi điều gì?
19. `cluster-allow-reads-when-down yes` có bảo đảm read dữ liệu mới nhất không?
20. Khi node trả PONG nhưng CLUSTERDOWN, bạn kiểm tra gì đầu tiên?
21. Vì sao retry INCR sau timeout có thể sai?
22. Tại sao tự gán slot mất owner sang primary bất kỳ nguy hiểm?
23. Nếu chỉ một primary báo fail, tại sao cần hỏi những primary khác?
24. Recovery thành công có đồng nghĩa không mất write đã ACK khi failover không?
25. Bạn sẽ xây dựng alert và runbook theo slot như thế nào để tránh mất dữ liệu nghiệp vụ?

## 35. Tài liệu tham khảo chính thức

- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): cơ chế 16.384 slot, hash tag, gossip, PFAIL/FAIL, failover, epoch và giới hạn khả dụng.
- Redis — [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/): `cluster_state`, `cluster_slots_assigned`, `cluster_slots_ok`, `cluster_slots_pfail`, `cluster_slots_fail`.
- Redis — [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/): node flags, connection state, ownership và annotation migrating/importing.
- Redis — [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/): topology có cấu trúc và health từng node trên Redis 7+.
- Redis — [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/): ánh xạ slot range sang primary/replica.
- Redis — [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/): cách xác định hash slot từ tên key.
- Redis — [CLUSTER COUNT-FAILURE-REPORTS](https://redis.io/docs/latest/commands/cluster-count-failure-reports/): giám sát failure reports từ gossip.
- Redis — [CLUSTERDOWN error](https://redis.io/docs/latest/develop/reference/errors/common/clusterdown/): kiểm tra cluster state, slot coverage và những cờ availability liên quan.
- Redis — [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): tạo cluster, `redis-cli --cluster check`, slot migration, cluster config và client routing.
- Redis — [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): nhân bản bất đồng bộ, failover và rủi ro mất acknowledged write.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): AOF/RDB, backup và khôi phục dữ liệu.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): kết nối, client API và tích hợp Redis với Java.

**Kết luận:** khi Redis Cluster báo lỗi, không nên kết luận “node chết” chỉ từ `PING` hoặc `cluster_state:fail`. Hãy phân biệt **slot chưa gán**, **owner bị `PFAIL`/`FAIL`**, **node mất majority** và **client giữ topology cũ** bằng `CLUSTER INFO`, `CLUSTER NODES` và `CLUSTER SHARDS`. Trạng thái `assigned=16384` chưa đủ bảo đảm slot khả dụng; `cluster-require-full-coverage no` chỉ là quyết định chấp nhận phục vụ một phần, không sửa dữ liệu. Recovery phải dựa trên **chứng cứ ownership, replica, network, replication và persistence**, thực hiện bởi quy trình quản trị có kiểm soát, rồi xác minh đủ 16.384 slot và đối soát dữ liệu nghiệp vụ sau failover.

