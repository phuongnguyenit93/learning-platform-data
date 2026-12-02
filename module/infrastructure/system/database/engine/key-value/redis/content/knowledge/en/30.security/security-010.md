# Cập nhật phiên bản và kiểm tra cấu hình trước khi đưa vào vận hành

## 1. Mục tiêu bài học và tình huống

Một hệ thống có thể sử dụng Redis làm cache cho dữ liệu đọc nhiều, lưu phiên đăng nhập có TTL, giữ trạng thái rate limit, xử lý hàng đợi qua Streams hoặc duy trì các cấu trúc dữ liệu String, Hash, Set và Sorted Set. Trước khi đưa Redis vào môi trường production, nhóm vận hành phải trả lời được hai câu hỏi: **bản Redis và các thành phần liên quan có đủ an toàn, tương thích để triển khai không?** và **cấu hình thực tế đang chạy có đáp ứng yêu cầu bảo mật, khả dụng, khôi phục và hiệu năng không?**

Ví dụ, một dịch vụ Java dùng Redis cache thông tin sản phẩm có thể hoạt động bình thường trong môi trường thử nghiệm nhưng gặp sự cố khi triển khai vì:

- Instance dùng một bản có lỗ hổng đã được công bố hoặc không còn nằm trong phạm vi hỗ trợ của đơn vị vận hành.
- Cổng Redis mở rộng ra mạng không tin cậy, người dùng mặc định còn quyền quá rộng.
- Ứng dụng sử dụng kết nối không mã hóa trong khi chính sách yêu cầu TLS; replica hoặc cluster bus chưa được bảo vệ.
- Chính sách eviction phù hợp với cache nhưng lại xóa khóa của các luồng công việc cần giữ bền.
- Cấu hình đang chạy đã thay đổi bằng `CONFIG SET` nhưng tệp cấu hình/manifest không được cập nhật; sau khi restart, hệ thống quay về giá trị cũ.
- Nâng cấp node primary quá sớm khi replica chưa bắt kịp, dẫn đến gián đoạn hoặc mất dữ liệu.

Bài học đặt trong phạm vi `DATABASE_ENGINE_KEY_VALUE_REDIS`: **cập nhật phiên bản Redis và kiểm tra cấu hình trước khi vận hành**, có liên hệ với thiết kế khóa, TTL, lưu bền RDB/AOF, replication, Sentinel, Cluster và Java client. Đây là quy trình kiểm tra bằng bằng chứng, có tiêu chí chấp nhận và phương án phục hồi; không phải thao tác thay đổi phiên bản một cách máy móc.

Sau bài học, người học có thể:

1. Lập hồ sơ hiện trạng Redis, nhận diện phiên bản, nguồn cấu hình và phụ thuộc cần kiểm tra.
2. Xây dựng kế hoạch nâng cấp với kiểm thử tương thích, bảo vệ dữ liệu và phương án khôi phục.
3. Rà soát cấu hình mạng, ACL, TLS, persistence, bộ nhớ và topology theo yêu cầu cụ thể.
4. Chạy các phép kiểm chứng chức năng, từ chối truy cập trái phép, failover và hiệu năng trước khi mở lưu lượng production.
5. Đưa ra quyết định `GO / NO-GO` dựa trên bằng chứng và điều kiện chặn rõ ràng.

## 2. Phân biệt các lớp phiên bản và cấu hình

Không nên đồng nhất phiên bản Redis với phiên bản ứng dụng Java đang kết nối tới Redis. Một lần triển khai thường có nhiều thành phần phải tương thích.

| Thành phần | Cần ghi nhận | Rủi ro nếu bỏ sót |
|---|---|---|
| Redis server | Loại triển khai, bản đang chạy, bản đích, nguồn gói/image, module nạp thêm | Lỗi bảo mật, thay đổi hành vi command, bất tương thích định dạng dữ liệu |
| Redis CLI và công cụ quản trị | Phiên bản, khả năng sử dụng TLS/ACL, bộ công cụ kiểm tra dữ liệu | Thao tác quản trị không tương thích |
| Java client | Jedis/Lettuce, phiên bản, cấu hình timeout, TLS, xác thực và hỗ trợ Cluster | Kết nối lỗi, redirect sai, sự cố reconnect sau failover |
| Framework tích hợp | Spring Data Redis hoặc thư viện cache/Streams, serializer | Lỗi serialization, thay đổi xử lý lệnh và cấu hình |
| Hạ tầng | Linux/container, orchestration, disk, filesystem, network policy | Thiếu dung lượng, lỗi quyền tệp, cổng bị mở sai |
| Topology | Standalone, primary-replica + Sentinel, Redis Cluster, dịch vụ managed | Cách nâng cấp và kiểm tra failover khác nhau |
| Nguồn cấu hình | `redis.conf`, `users.acl`, systemd, container args, Helm/Kubernetes, bảng điều khiển managed | Cấu hình khai báo lệch cấu hình có hiệu lực |

**Phân định sản phẩm:** các ví dụ câu lệnh trong bài chủ yếu áp dụng cho **Redis Open Source tự vận hành**. Redis Cloud/Redis Software hoặc dịch vụ Redis do nhà cung cấp quản lý có thể giới hạn quyền chạy `CONFIG`, `ACL` và yêu cầu quy trình nâng cấp riêng. Trong trường hợp đó, kiểm tra bằng API, dashboard và hướng dẫn chính thức của nhà cung cấp; không giả định có quyền sửa trực tiếp `redis.conf`.

**Không chọn phiên bản đích bằng cách đoán số phiên bản mới nhất.** Tại thời điểm thực hiện thay đổi, phải đối chiếu thông báo bảo mật, release notes, bản vá, vòng đời hỗ trợ và ma trận nâng cấp của đúng sản phẩm đang chạy. Giữ bản đích thành một đầu vào được phê duyệt của change record.

## 3. Thu thập hiện trạng: trước khi sửa bất kỳ thứ gì

### 3.1. Xác định topology và loại dữ liệu

Hỏi rõ Redis được dùng để làm gì:

- **Cache có thể tái tạo**: cần ưu tiên giới hạn bộ nhớ, eviction phù hợp, giám sát cache miss và cơ chế fallback khi cache mất.
- **Session hoặc token có TTL**: cần kiểm tra TTL, chính sách vô hiệu hóa, phân tách quyền và hậu quả khi Redis bị mất dữ liệu.
- **Counters/rate limiting**: phải bảo đảm tính nguyên tử của lệnh hoặc script mà ứng dụng dùng, timeout, TTL và giới hạn khóa.
- **Streams, consumer group, trạng thái công việc**: thường đòi hỏi cam kết về độ bền và phục hồi cao hơn cache; phải xác định rõ mức mất dữ liệu cho phép.
- **Dữ liệu mang tính nguồn sự thật (source of truth)**: cần kiến trúc và quy trình phục hồi có bằng chứng, không dựa vào replication như bản sao lưu duy nhất.

Thu thập thông tin: chủ sở hữu dữ liệu, dung lượng và tốc độ tăng, số khóa, tỷ lệ đọc/ghi, SLA, RTO (thời gian phục hồi tối đa), RPO (mức mất dữ liệu có thể chấp nhận), yêu cầu bảo mật dữ liệu, phạm vi backup và thời gian triển khai.

### 3.2. Lấy bằng chứng từ server đang chạy

Các lệnh dưới đây dành cho tài khoản vận hành đã được cấp quyền và kênh nội bộ có bảo vệ. Tên máy, cổng và chứng chỉ chỉ là ví dụ; thay bằng giá trị của môi trường thật. `--askpass` giúp tránh đặt mật khẩu trực tiếp vào đối số lệnh hoặc lịch sử shell.

```bash
# Kiểm tra bản binary tại nơi cài đặt.
redis-server --version
redis-cli --version

# Kết nối tới Redis qua TLS; ví dụ ACL user chỉ có quyền khảo sát.
redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass INFO server

redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass INFO replication

redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass INFO persistence
```

Tìm tối thiểu `redis_version`, `redis_mode`, `role`, trạng thái liên kết replication, `rdb_last_bgsave_status`, các trường AOF tương ứng và đường đi của cách khởi động. Cùng một ứng dụng có thể kết nối tới nhiều node mang các phiên bản khác nhau; cần lập danh sách **từng node**, không chỉ kiểm tra một endpoint.

Với quyền phù hợp, đối chiếu cấu hình đang có hiệu lực:

```redis
CONFIG GET bind protected-mode port tls-port
CONFIG GET maxmemory maxmemory-policy appendonly appendfsync
CONFIG GET save dir dbfilename aclfile
INFO memory
INFO clients
INFO stats
```

`CONFIG GET` trả về cấu hình có hiệu lực tại thời điểm truy vấn; danh sách tham số và khả năng truy vấn phụ thuộc phiên bản/sản phẩm. Một số tham số có thể chứa bí mật hoặc đường dẫn nhạy cảm: **không xuất toàn bộ `CONFIG GET *`, `ACL LIST` hoặc tệp chứa mật khẩu vào CI log/ticket công khai**. Bằng chứng gửi để duyệt nên được lọc thông tin bí mật, nhưng vẫn giữ tên tham số, giá trị không nhạy cảm, phiên bản, node và thời điểm đo.

Cần đối chiếu ít nhất ba nguồn:

1. **Cấu hình mong muốn**: tài liệu kiến trúc, policy, tệp cấu hình được quản lý, manifest hoặc cấu hình của dịch vụ managed.
2. **Cấu hình đang chạy**: kết quả truy vấn, cờ khởi động, node và dashboard.
3. **Cấu hình sau restart**: khởi động lại bản triển khai tương đương trong staging và xác minh những giá trị quan trọng vẫn giữ nguyên.

`CONFIG SET` có thể thay đổi tham số trong runtime, nhưng không bảo đảm cấu hình khai báo sẽ tự cập nhật. Nếu sử dụng `CONFIG REWRITE`, phải hiểu rõ tệp nào bị ghi lại và cách hệ thống triển khai quản lý cấu hình; với container/Kubernetes, ưu tiên cập nhật nguồn khai báo có kiểm soát.

### 3.3. Lập bảng hiện trạng có người chịu trách nhiệm

Ví dụ một bản ghi trước thay đổi:

| Thuộc tính | Giá trị minh họa | Người xác nhận |
|---|---|---|
| Môi trường/topology | `prod-eu / 3 masters + 3 replicas` | SRE |
| Dịch vụ sử dụng | `product-api` và worker xử lý Streams | App owner |
| Bản server hiện tại / bản mục tiêu | Lấy từ `INFO server` / bản được phê duyệt sau khi tra release notes | Redis owner |
| Persistence | AOF + RDB, backup ngoài cluster | Data owner |
| Cơ chế truy cập | TLS + ACL theo dịch vụ, chỉ mạng ứng dụng | Security |
| Chỉ tiêu chấp nhận | P99, reconnect, RPO/RTO, dung lượng dự phòng | SRE + App |
| Rollback | Image cũ, bản sao lưu được xác minh, phương án chuyển lưu lượng | Change owner |

Các giá trị này chỉ là minh họa cách trình bày; không dùng như thông số cố định cho mọi hệ thống.

## 4. Chuẩn bị nâng cấp phiên bản

### 4.1. Chọn bản đích và kiểm tra đường nâng cấp

Trước khi tải gói, image hoặc thay node:

1. Xác nhận loại sản phẩm và kênh phát hành: Redis Open Source tự vận hành hay hệ thống managed.
2. Đọc **release notes**, mục breaking changes, thay đổi mặc định, thông báo lỗ hổng và tài liệu về đường nâng cấp được hỗ trợ.
3. Kiểm tra ảnh hưởng tới `redis.conf`, ACL, TLS, module mở rộng, Lua/functions, persistence RDB/AOF và hành vi các lệnh ứng dụng đang dùng.
4. Đối chiếu phiên bản Java client, Spring Data Redis, serializer và khả năng kết nối qua TLS/Sentinel/Cluster; kiểm tra tính tương thích bằng integration test.
5. Xác minh nguồn tải, checksum/chữ ký hoặc digest của artifact theo quy trình chuỗi cung ứng phần mềm, sau đó cố định (pin) phiên bản/digest trong manifest.
6. Kiểm tra đường nâng cấp giữa các bản và việc **trộn phiên bản tạm thời** trong topology. Chỉ dùng rolling upgrade nếu nhà cung cấp và kiến trúc xác nhận hỗ trợ.

Bản vá nhỏ thường có phạm vi thay đổi khác bản nâng cấp lớn, nhưng **không được suy ra** rằng mọi bản vá đều an toàn tuyệt đối. Dùng change record ghi rõ lý do chọn bản, rủi ro thay đổi và bằng chứng staging.

### 4.2. Chuẩn bị backup và khôi phục

**Replication không thay thế backup**: xóa nhầm, ghi dữ liệu sai hoặc lỗi ứng dụng có thể được nhân bản sang replica.

Trước thay đổi, nhóm dữ liệu cần:

- Xác nhận backup gần nhất thành công và được lưu **ngoài** node/cluster đang nâng cấp, theo chính sách mã hóa và phân quyền.
- Biết rõ cơ chế AOF/RDB, vị trí thư mục dữ liệu, quyền truy cập và khả năng đọc của bản đích.
- Thử khôi phục một bản sao trong môi trường cô lập; xác minh dữ liệu đại diện, TTL, consumer group hoặc trạng thái nghiệp vụ quan trọng.
- Đánh giá dung lượng disk, thời gian rewrite/snapshot, số lượng file trong bộ AOF và nguy cơ tăng độ trễ trong quá trình backup.
- Nêu rõ điểm khôi phục, RPO/RTO thực tế đã thử nghiệm và người được phép ra lệnh phục hồi.

**Lưu ý về rollback:** sau khi server mới đã ghi dữ liệu, định dạng persistence có thể không tương thích với binary cũ. Không được mặc định hạ binary về bản trước rồi mở lại trực tiếp các file AOF/RDB vừa được tạo. Nếu cần quay lại, sử dụng phương án được hỗ trợ, backup trước nâng cấp hoặc kế hoạch chuyển lưu lượng đã được kiểm thử; đánh giá khả năng mất các bản ghi mới phát sinh.

### 4.3. Chuẩn bị tương thích ứng dụng và kế hoạch triển khai

Kiểm thử cả dữ liệu lẫn hành vi:

- String/Hash/Set/Sorted Set: đọc, ghi, cập nhật, TTL, pipelining và command đa khóa nếu có.
- Streams: `XADD`, `XREADGROUP`, `XACK`, claim pending và thay đổi consumer group.
- Transaction, Lua script/functions, Pub/Sub, connection pool, serializer và idempotency.
- Java client reconnect, retry, timeout, circuit breaker và cập nhật topology khi failover hoặc `MOVED`/`ASK` trong Redis Cluster.
- Các command hoặc module đã thay đổi hay không còn phù hợp với bản đích.

Kế hoạch triển khai nên ghi thời gian bảo trì, mức lưu lượng cho phép, điều kiện dừng, phương án quan sát và một người có quyền quyết định `GO / NO-GO`. Ưu tiên thử với dữ liệu vô danh có phân bố, kích thước và TTL gần thực tế; không sao chép dữ liệu nhạy cảm tùy tiện sang staging.

## 5. Rà soát cấu hình bảo mật trước khi vận hành

Một Redis chạy được chưa có nghĩa là Redis đã được cấu hình an toàn. Kiểm tra theo nhiều lớp, vì riêng ACL, TLS hoặc firewall đều không thể thay thế các lớp còn lại.

### 5.1. Network: chỉ mở cho bên cần truy cập

| Kiểm tra | Tiêu chí đạt | Bằng chứng |
|---|---|---|
| Bind/listen | Redis lắng nghe đúng interface dự kiến; không vô tình gắn cổng quản trị vào mạng công cộng | `CONFIG GET bind port tls-port`, socket/process và manifest |
| Lọc lưu lượng | Security group, firewall, Kubernetes NetworkPolicy/ingress chỉ cho IP/workload đã định danh | Quy tắc mạng và phép thử từ host được phép/bị chặn |
| Protected mode | Được bật như một lớp phòng vệ bổ sung trong kiến trúc phù hợp | `CONFIG GET protected-mode` |
| Internal traffic | Replication, Cluster bus và Sentinel chỉ qua mạng tin cậy, dùng TLS nếu yêu cầu | Luồng mạng, cấu hình node và phép thử kết nối |
| Phơi bày dịch vụ | Không có port-forward, NodePort, load balancer hoặc endpoint công cộng ngoài chủ đích | Kiểm tra manifest, cloud console và đường truy cập |

Ví dụ cho Redis chạy **chỉ phục vụ ứng dụng trên cùng máy**:

```conf
bind 127.0.0.1
protected-mode yes
```

Khi ứng dụng chạy trên máy khác, phải bind vào **đúng địa chỉ mạng riêng** của Redis và cấu hình firewall/NetworkPolicy tương ứng. Không sao chép `bind 127.0.0.1` vào môi trường multi-node rồi kết luận Redis lỗi. Ngược lại, cấu hình `bind 0.0.0.0` hoặc `protected-mode no` cần được xem xét kỹ về mô hình phơi bày mạng, vì có thể tạo lỗ hổng nghiêm trọng nếu thiếu biện pháp kiểm soát khác.

**Protected mode không thay thế firewall, TLS hay ACL.** Đó là lớp phòng vệ trước một nhóm tình huống cấu hình thiếu an toàn, không phải bảo đảm rằng mọi kết nối ngoài ý muốn đều sẽ bị chặn.

### 5.2. TLS: bảo vệ dữ liệu và thông tin xác thực khi truyền

Với bản Redis có hỗ trợ TLS và hạ tầng có PKI/certificate phù hợp, một ví dụ cấu hình **chỉ nhận TLS** là:

```conf
# Ví dụ cấu hình; thay đường dẫn, port và địa chỉ theo hệ thống.
bind 10.20.30.40
protected-mode yes
port 0
tls-port 6379
tls-cert-file /etc/redis/tls/server.crt
tls-key-file /etc/redis/tls/server.key
tls-ca-cert-file /etc/redis/tls/ca.crt
tls-auth-clients yes
```

Ý nghĩa:

- `port 0` tắt cổng TCP không mã hóa; `tls-port` bật cổng TLS.
- Server certificate phải có tên định danh phù hợp endpoint mà client kiểm tra; private key cần được bảo vệ bằng quyền file và cơ chế quản lý secret.
- `tls-auth-clients yes` yêu cầu chứng chỉ phía client (mTLS). Nếu kiến trúc chọn server-side TLS cộng ACL mà không có client cert, chính sách này phải được phê duyệt và kiểm thử tương ứng; không giả định mọi client có sẵn chứng chỉ.
- Không tắt xác minh chứng chỉ ở Java client chỉ để vượt lỗi kết nối. Xử lý đúng CA, hostname và hạn chứng chỉ.
- Trong topology có replication/Cluster, kiểm tra thêm `tls-replication yes` hoặc `tls-cluster yes` **theo đúng vai trò và cấu hình của từng node**. Với Sentinel, đọc hướng dẫn riêng cho các kết nối được Sentinel dùng.

Ví dụ kiểm tra có xác minh CA:

```bash
redis-cli -h redis.internal -p 6379 --tls \
  --cacert /etc/redis/tls/ca.crt \
  --user ops_audit --askpass PING
```

Nếu bật mTLS, client cần cung cấp thêm `--cert` và `--key` hợp lệ. Kiểm thử **âm tính**: kết nối plaintext bị từ chối, chứng chỉ không hợp lệ bị từ chối và credential sai không được truy cập Redis. Việc nhận `PONG` chỉ chứng tỏ một kết nối hoạt động; chưa chứng minh ACL, certificate validation, replication TLS và phân tách mạng đều đúng.

### 5.3. ACL: phân quyền theo danh tính, lệnh và mẫu khóa

Redis ACL (từ Redis 6) cho phép cấp quyền theo username, nhóm/lệnh cụ thể, key pattern và, ở các phiên bản hỗ trợ, Pub/Sub channel pattern. Mỗi dịch vụ cần danh tính riêng; tài khoản quản trị và tài khoản ứng dụng có phạm vi khác nhau.

Định hướng:

1. Không để ứng dụng sử dụng user mặc định với `nopass` và quyền rộng.
2. Cấp **ít quyền nhất** theo những command mà chức năng thực sự cần.
3. Hạn chế key pattern theo namespace, ví dụ `product:cache:*`; quy ước tên khóa phải nhất quán giữa các dịch vụ.
4. Chỉ cấp các nhóm/lệnh Streams, script hoặc giao dịch khi có ca sử dụng và bài test tương ứng.
5. Tách danh tính đọc dữ liệu, đọc thông số vận hành và quản trị. Thay đổi ACL phải được audit và có kế hoạch rotation secret.

Ví dụ một file ACL **minh họa cho ứng dụng cache** (lưu ở volume/secret được bảo vệ, không commit secret thật vào Git):

```conf
# /etc/redis/users.acl
user default off
user product_cache reset on >REPLACE_WITH_STRONG_SECRET ~product:cache:* resetchannels -@all +ping +get +set +del +expire +ttl +pttl
```

Dòng cấu hình Redis trỏ đến file ACL:

```conf
aclfile /etc/redis/users.acl
```

User `product_cache` chỉ được gọi các lệnh đã cấp trên khóa có prefix `product:cache:*`. Đây không phải mẫu đầy đủ cho mọi ứng dụng: nếu code dùng `MGET`, `SETEX`, `SCAN`, pipeline, transaction, Lua, `XREADGROUP` hoặc module command, phải phân tích và cấp quyền cụ thể; tránh chữa lỗi `NOPERM` bằng `+@all`. ACL có thể được định nghĩa trực tiếp trong `redis.conf` hoặc qua `aclfile`, nhưng hai cách này có quy tắc cấu hình riêng; cần chọn một cách nhất quán.

**Tránh để mật khẩu thật xuất hiện trong lệnh quản trị, ảnh chụp màn hình hoặc repository.** Khi cấp credential, lấy từ secret manager và đưa vào file bảo vệ có quyền truy cập hẹp. Trong quy trình rotation, kiểm chứng client dùng credential mới trước khi thu hồi credential cũ.

Với Redis hỗ trợ `ACL DRYRUN` (từ Redis 7), quản trị viên có thể mô phỏng quyền mà không thực thi command:

```redis
ACL DRYRUN product_cache GET product:cache:42
ACL DRYRUN product_cache SET unrelated:key x
ACL DRYRUN product_cache CONFIG GET dir
```

Kỳ vọng: truy cập đọc khóa được phép trả kết quả cho phép; thao tác trên namespace ngoài phạm vi và lệnh quản trị bị từ chối. Thử thêm từ phía Java client bằng chính credential của ứng dụng, vì câu lệnh ACL mô phỏng không thay thế kiểm tra tích hợp. `ACL LOG` có thể hỗ trợ điều tra lỗi xác thực/quyền, nhưng chỉ đọc qua danh tính được phép và bảo vệ log theo chính sách.

Thủ thuật `rename-command` để che các lệnh nguy hiểm đã bị tài liệu Redis đánh dấu là phương pháp cũ; nên dùng ACL để kiểm soát quyền chạy `CONFIG`, `FLUSHALL`, `MODULE` và các lệnh quản trị khác.

### 5.4. Bảo vệ hệ điều hành, lưu trữ và secrets

Kiểm tra quyền của process Redis, thư mục dữ liệu và volume chứa cấu hình:

- Chạy service bằng tài khoản chuyên dụng với quyền tối thiểu, tránh chạy bằng root nếu không có yêu cầu hạ tầng đặc biệt.
- Hạn chế quyền đọc private key TLS, `users.acl`, credential của Sentinel/replica, file backup; mã hóa nơi lưu và kênh vận chuyển backup theo chính sách.
- Không mount Docker socket hoặc thông tin nhạy cảm vào container Redis khi không cần.
- Giới hạn quyền quản trị thay đổi image, ConfigMap, Secret, Helm values, systemd unit và network rule.
- Có kế hoạch cập nhật OS/base image/OpenSSL hoặc thư viện mã hóa liên quan, không chỉ Redis binary.
- Không lưu dữ liệu nhạy cảm tùy tiện vào key name, vì tên khóa có thể xuất hiện trong log, metric, dump hoặc thao tác phân tích.

## 6. Kiểm tra cấu hình dữ liệu, độ bền và tài nguyên

### 6.1. TTL, giới hạn bộ nhớ và eviction

Ba khái niệm khác nhau:

- **TTL**: thời gian sống của khóa; giúp giảm dữ liệu cũ, nhưng không bảo đảm dung lượng sẽ luôn thấp hơn ngưỡng.
- **`maxmemory`**: giới hạn phục vụ quản lý bộ nhớ của Redis, không phải toàn bộ RAM/cgroup memory của host; vẫn cần chừa khoảng cho overhead, replication, persistence và nhu cầu hệ điều hành.
- **`maxmemory-policy`**: quy tắc xử lý khi áp lực bộ nhớ xảy ra; chọn sai có thể khiến dữ liệu nghiệp vụ bị đẩy ra ngoài.

| Loại workload | Cấu hình cần xem xét | Điều kiện kiểm chứng |
|---|---|---|
| Cache có thể tái tạo | `maxmemory` và eviction như `allkeys-lru` hoặc chính sách được chứng minh phù hợp | Tỷ lệ miss, eviction, latency, khả năng fallback |
| Cache chỉ áp dụng trên khóa có TTL | Cân nhắc nhóm `volatile-*` nếu semantics yêu cầu; tránh để khóa không TTL chiếm hết bộ nhớ | Phân bố TTL, tỷ lệ không có expire, số eviction |
| Streams/trạng thái không được mất tùy ý | Thường cần `noeviction` hoặc thiết kế tách workload; đánh giá cách xử lý lỗi ghi khi đầy | Kiểm tra lỗi OOM, giới hạn stream và thủ tục xử lý |
| Nhiều loại dữ liệu trong một instance | Xác định ràng buộc dữ liệu chặt nhất hoặc tách Redis theo vai trò | Không để eviction của cache xóa dữ liệu cần giữ |

Không chọn chính sách eviction bằng một đáp án chung cho mọi hệ thống. Thử dưới tải và theo dõi `used_memory`, `used_memory_peak`, `maxmemory`, `evicted_keys`, `expired_keys`, `mem_fragmentation_ratio`, giới hạn cgroup và disk/RAM thực tế.

### 6.2. Persistence: chọn theo RPO, không theo thói quen

Redis hỗ trợ các cơ chế persistence như RDB và AOF. Khi chọn cấu hình, phải gắn với mức mất dữ liệu chấp nhận được.

| Cơ chế | Ý nghĩa | Câu hỏi cần kiểm tra |
|---|---|---|
| RDB snapshot | Ghi ảnh chụp dữ liệu theo điều kiện/thời điểm | Khoảng mất dữ liệu tối đa giữa các snapshot? BGSAVE có lỗi? |
| AOF | Ghi các thao tác thay đổi dữ liệu để phục hồi | Chính sách `appendfsync`, rewrite, lỗi I/O và dung lượng đĩa? |
| Kết hợp RDB + AOF | Có thể phục vụ các mục tiêu phục hồi bổ sung | Đã thử restore theo đường vận hành thực tế chưa? |
| Không persistence | Có thể phù hợp cache thuần túy, khi mất dữ liệu được chấp nhận | Ứng dụng có phục hồi được toàn bộ cache và session không? |

Ví dụ các điểm cần đọc trong môi trường có AOF:

```redis
CONFIG GET appendonly appendfsync save stop-writes-on-bgsave-error
INFO persistence
INFO memory
```

Trước và sau nâng cấp, quan sát `aof_rewrite_in_progress`, `aof_last_bgrewrite_status`, `rdb_bgsave_in_progress`, `rdb_last_bgsave_status` và các trạng thái liên quan theo phiên bản. Nếu AOF đang rewrite hoặc RDB đang snapshot, thực hiện thao tác restart/đổi node theo runbook đã thẩm định.

Ví dụ `appendfsync everysec` là lựa chọn cân bằng phổ biến, **không bảo đảm không mất dữ liệu** khi sự cố xảy ra. Redis replication cũng thường là bất đồng bộ: có replica không đồng nghĩa mọi ghi đã được sao chép trước khi primary gặp lỗi. Đánh giá mất dữ liệu thực tế bằng thử nghiệm và mô hình dữ liệu, không chỉ nhìn một dòng config.

### 6.3. Tài nguyên máy và độ ổn định

Xác minh:

- Memory headroom cho quá trình fork/Copy-on-Write, persistence, replication buffer, client buffer và fragmentation.
- Dung lượng/IOPS của disk, filesystem và tốc độ ghi backup/AOF, cảnh báo trước khi đầy.
- Giới hạn file descriptor (`maxclients` và giới hạn hệ điều hành), kết nối từ Java pool, timeout, keepalive.
- CPU và độ trễ lệnh trong điều kiện tải cao; cảnh báo long-running script và các thao tác quét toàn bộ keyspace.
- Các khuyến nghị hệ điều hành phù hợp phiên bản Redis, như cơ chế memory overcommit/Transparent Huge Pages khi có liên quan, được xác nhận bởi đội hạ tầng.

Kiểm tra điều kiện chạy thực tế trong Kubernetes (requests/limits, eviction, probe, persistent volume, PDB, topology spread) nếu dùng Kubernetes; một mẫu cấu hình an toàn trên máy ảo không tự động phù hợp với container.

## 7. Chọn cách nâng cấp theo topology

Không có một lệnh restart dùng chung an toàn cho mọi hình thức Redis.

### 7.1. Standalone

Standalone chỉ có một Redis server phục vụ dữ liệu. Nếu không có lớp chuyển đổi lưu lượng hoặc replica, việc nâng cấp/restart sẽ gây gián đoạn.

Quy trình tham khảo:

1. Chốt phạm vi gián đoạn và cách ứng dụng xử lý khi Redis không khả dụng.
2. Đảm bảo backup/restore đã được kiểm thử; đọc lại cấu hình và trạng thái persistence.
3. Giảm hoặc dừng ghi theo runbook, thực hiện shutdown/restart có kiểm soát theo tài liệu phiên bản.
4. Khởi động bằng binary/image đích cùng cấu hình đã kiểm duyệt; xem log khởi động và lỗi tải dữ liệu.
5. Chạy smoke test, đo p95/p99, xác nhận Java client kết nối lại và TTL/khóa quan trọng vẫn hợp lệ.

Nếu mất cache có thể tái tạo được, đội ứng dụng vẫn phải tính trước tác động cache stampede và tải dồn vào database nguồn sau khi Redis khởi động lại.

### 7.2. Primary-replica và Sentinel

Trong hệ thống có replica/Sentinel, cần kiểm tra sức khỏe replication, số node, quorum Sentinel, tự động chuyển vai trò và cấu hình credential/TLS trước khi đổi phiên bản.

Một quy trình khả dĩ **nếu tài liệu bản đích hỗ trợ**:

1. Nâng cấp replica theo lượt, bảo đảm còn đường phục vụ và replica đã bắt kịp trước khi tiếp tục.
2. Khi có replica đạt điều kiện, thực hiện failover có kiểm soát bằng quy trình phù hợp Sentinel/topology.
3. Xác nhận primary mới, client reconnect và các luồng ghi hoạt động.
4. Nâng cấp node primary cũ sau khi node đó trở thành replica; tiếp tục đến khi toàn bộ node đạt bản đích.
5. Xem xét cập nhật Sentinel theo runbook tương ứng, bảo đảm quorum và endpoint discovery không bị gián đoạn.

Không chọn phương án này khi phiên bản không hỗ trợ chạy trộn hoặc khi không đủ replica/quorum. Phải ghi rõ ai được quyền kích hoạt failover và tình huống nào cần dừng nâng cấp.

### 7.3. Redis Cluster

Redis Cluster phân phối key qua hash slot; ứng dụng cần client hỗ trợ redirect và topology refresh. Việc nâng cấp phải xét cả kênh kết nối giữa các node và tình trạng phân phối slot.

Hướng xử lý thường gặp trong Redis Open Source:

1. Kiểm tra `CLUSTER INFO`: `cluster_state` phải ổn định; xem `CLUSTER NODES`, slot coverage, replica và khả năng failover.
2. Nâng cấp replica của từng master theo lượt, chờ đồng bộ lại.
3. Nếu cần nâng cấp master, chạy manual failover từ replica thích hợp bằng `CLUSTER FAILOVER` theo runbook, chờ vai trò ổn định rồi nâng cấp node đã thành replica.
4. Đảm bảo client xử lý `MOVED`/`ASK`, không lỗi lệnh liên quan hash slot hoặc mất kết nối kéo dài.
5. Chỉ tiếp tục sang node khác khi dữ liệu và metric của node vừa đổi đạt tiêu chí.

**Không nâng cấp đồng thời nhiều node cùng nhóm failure domain** khi chưa chứng minh đủ tính sẵn sàng. Không thay `cluster-require-full-coverage` hoặc các tham số quan trọng để che trạng thái cluster lỗi mà chưa đánh giá tác động.

### 7.4. Managed Redis

Nếu dùng Redis Cloud/Redis Software hoặc dịch vụ Redis do cloud provider quản lý, thực hiện version upgrade theo **ma trận hỗ trợ và cơ chế do nhà cung cấp công bố**. Các bước để nâng cấp node, tạo snapshot, theo dõi failover và thu thập bằng chứng có thể khác hẳn bản Open Source tự vận hành. Không lấy quy trình Redis Cluster OSS rồi áp dụng trực tiếp vào nền tảng managed.

## 8. Bộ kiểm thử trước khi bật lưu lượng production

Có thể tổ chức kiểm thử theo bốn lớp: cấu hình, quyền truy cập, chức năng dữ liệu và vận hành dưới lỗi/tải.

### 8.1. Kiểm tra cấu hình khai báo và cấu hình runtime

Chạy trong staging tương đương production:

- Xác minh binary/image thực tế có đúng version/digest mục tiêu.
- Xác minh tất cả node có danh sách cấu hình được phê duyệt và không có drift ngoài ý muốn.
- Restart một môi trường thử tương đương, kiểm tra những tham số quan trọng không biến mất.
- So sánh `CONFIG GET`, quyền ACL, đường dẫn TLS, replication và persistence với bản cấu hình chuẩn.
- Kiểm tra lỗi khởi động với file ACL/chứng chỉ không hợp lệ để chắc chắn cơ chế cảnh báo và dừng triển khai hoạt động.

### 8.2. Smoke test dữ liệu và TTL

Chạy **chỉ trong staging** hoặc trong namespace kiểm thử đã được phê duyệt với tài khoản giới hạn quyền. Các thao tác sau tạo/xóa dữ liệu thử, không được dùng trên key thật:

```redis
SET product:cache:smoke:1 ok EX 60
GET product:cache:smoke:1
TTL product:cache:smoke:1
HSET product:cache:smoke:hash name sample
HGET product:cache:smoke:hash name
SADD product:cache:smoke:set alpha
SMEMBERS product:cache:smoke:set
ZADD product:cache:smoke:rank 10 alpha
ZRANGE product:cache:smoke:rank 0 -1 WITHSCORES
DEL product:cache:smoke:1 product:cache:smoke:hash product:cache:smoke:set product:cache:smoke:rank
```

Thử Streams riêng trong namespace thử nghiệm bằng **tài khoản có ACL cho Streams**, vì user cache ví dụ ở phần trước không có quyền `XADD`/`XREAD`:

```redis
XADD test:stream:smoke * event upgrade-check
XREAD COUNT 1 STREAMS test:stream:smoke 0-0
DEL test:stream:smoke
```

Nếu dùng các lệnh qua shell thay vì terminal Redis tương tác, hãy trích dẫn dấu `*` để shell không mở rộng wildcard. Trong nghiệp vụ Streams thật, còn cần thử consumer group và pending entry trên dữ liệu kiểm thử, không chỉ `XREAD`.

Các tiêu chí đạt gồm: lệnh trả kết quả đúng, TTL giảm dần, kiểu dữ liệu và serialization không thay đổi, nhóm người dùng có thể thực hiện đúng thao tác được cấp, không có lỗi tương thích sau khi reconnect/restart.

### 8.3. Kiểm thử âm tính về bảo mật

Kiểm thử từ đúng các vị trí mạng khác nhau:

| Phép thử | Kết quả mong đợi |
|---|---|
| Host không thuộc allowlist truy cập Redis | Kết nối bị chặn bởi policy mạng |
| Client không xác thực hoặc dùng credential sai | Không được đọc/ghi khóa |
| User ứng dụng chạy `CONFIG`, `FLUSHALL`, `ACL SETUSER` | Bị ACL từ chối |
| User ứng dụng truy cập namespace ngoài phạm vi | Bị ACL từ chối |
| Plaintext client truy cập endpoint TLS-only | Không bắt tay thành công |
| Chứng chỉ sai CA/tên máy hoặc hết hạn | Bị client/server từ chối theo chính sách xác minh |
| Tài khoản đã bị thu hồi | Không thể tạo phiên kết nối mới được xác thực |

Các bài thử phải tránh tạo sự cố trên production. Đối với lệnh có tính phá hủy, dùng `ACL DRYRUN` hoặc thử bằng user giới hạn quyền trong staging; không thực thi `FLUSHALL` thật để chứng minh ACL.

### 8.4. Kiểm thử replication, failover và client Java

- Dùng `INFO replication` để xác minh vai trò và tình trạng đồng bộ trên từng node, không suy luận từ một endpoint.
- Với Cluster, kiểm tra `CLUSTER INFO` và `CLUSTER NODES`, slot và tình trạng client redirect.
- Thử mất một replica và, trong staging, failover có kiểm soát; quan sát RTO, độ trễ, các lệnh ghi trước/sau thay đổi vai trò.
- Kiểm tra client Java có retry hợp lý, backoff, timeout, health indicator, pool size và khả năng tái thiết lập kết nối; không để retry vô hạn nhân tải khi Redis gặp lỗi.
- Với Streams, xác nhận producer/consumer tiếp tục công việc đúng sau failover, kiểm tra xử lý trùng lặp và pending entries theo thiết kế ứng dụng.

### 8.5. Hiệu năng và giám sát

So sánh cùng tải và tập dữ liệu đại diện trước/sau thay đổi:

| Nhóm chỉ số | Quan sát |
|---|---|
| Ứng dụng | QPS, p50/p95/p99 latency, timeout, error rate, số lần reconnect |
| Redis | `INFO stats`, `INFO memory`, `INFO clients`, `INFO commandstats` |
| Dữ liệu | `evicted_keys`, `expired_keys`, keyspace hit/miss, lag replica |
| Persistence | Trạng thái BGSAVE/AOF rewrite, lỗi ghi, dung lượng disk |
| Bảo mật | Auth failures, ACL denials, chứng chỉ sắp hết hạn, thay đổi ACL/config |
| Node/cluster | CPU, RAM, disk I/O, mạng, thành viên/quorum, slot coverage |

`SLOWLOG GET` và `LATENCY LATEST` có thể cung cấp thông tin bổ sung khi được bật và phân quyền phù hợp. Tránh dùng `MONITOR` như công cụ giám sát liên tục trên production vì có thể gây tải lớn và lộ thông tin command. Các ngưỡng chấp nhận phải dựa vào baseline và SLO của dịch vụ, không dùng một con số p99 cố định cho mọi workload.

## 9. Tiêu chí GO / NO-GO và chứng cứ bàn giao

Phân biệt ba trạng thái:

- **GO**: tất cả điều kiện chặn đều đạt, có bằng chứng, người chịu trách nhiệm và đường giám sát hậu triển khai.
- **NO-GO**: thiếu kiểm tra bắt buộc hoặc có rủi ro chưa xử lý, ví dụ lộ cổng, user không cần mật khẩu, bản đích chưa xác minh tương thích, không có backup phục hồi.
- **GO có ngoại lệ được phê duyệt**: chỉ dùng khi có quản trị rủi ro chính thức, biện pháp bù trừ, người chấp nhận rủi ro và thời hạn xử lý; không tự coi là đạt.

Bảng kiểm bằng chứng đề xuất:

| ID | Cổng kiểm soát | Bằng chứng cần lưu | Chặn triển khai khi |
|---|---|---|---|
| G1 | Phiên bản và đường nâng cấp | Bản hiện tại/đích, release notes, artifact digest, ma trận tương thích | Bản đích không được hỗ trợ hoặc chưa đánh giá breaking change |
| G2 | Sao lưu và phục hồi | Backup thành công, restore rehearsal, RPO/RTO đo được | Không thể phục hồi dữ liệu cần giữ |
| G3 | Mạng và TLS | Topology, policy mạng, chứng chỉ, kiểm thử âm tính | Redis bị truy cập từ mạng không được phép hoặc truyền plaintext ngoài chính sách |
| G4 | ACL và secrets | ACL đã kiểm tra, test cấp quyền/từ chối, cơ chế rotation | Default `nopass` quyền rộng hoặc app có quyền quản trị ngoài nhu cầu |
| G5 | Persistence và bộ nhớ | Config hiệu lực, memory headroom, disk, trạng thái RDB/AOF | Nguy cơ mất dữ liệu vượt RPO hoặc thiếu tài nguyên |
| G6 | Topology/failover | Trạng thái replica, Sentinel/quorum hoặc Cluster, bài thử failover | Node thiếu đồng bộ, cluster lỗi hoặc client không reconnect |
| G7 | Ứng dụng và hiệu năng | Integration test, TTL/Streams test, p99, error rate | Test nghiệp vụ hoặc SLO không đạt |
| G8 | Kế hoạch vận hành | Runbook nâng cấp, stop rule, rollback/restore, on-call và cảnh báo | Không có người/chỉ dẫn xử lý khi có sự cố |

Một phiên bản đáp ứng yêu cầu bảo mật nhưng làm rớt chức năng Streams hoặc tăng lỗi kết nối trong Java client vẫn là **NO-GO**. Ngược lại, ứng dụng chạy đủ bài test chức năng nhưng Redis mở trực tiếp ra Internet vẫn là **NO-GO**.

### Bộ tài liệu tối thiểu để bàn giao

- Hồ sơ hiện trạng: loại Redis, version từng node, topology, workload, RPO/RTO và các phụ thuộc.
- Đề xuất bản đích: lý do cập nhật, release notes, thay đổi cấu hình, đường nâng cấp, người phê duyệt.
- Kết quả kiểm tra: bản cấu hình mong muốn, cấu hình có hiệu lực đã lọc bí mật, network test, ACL/TLS test.
- Bằng chứng dữ liệu: backup ID, kết quả thử restore, trạng thái replication/persistence, smoke test.
- Báo cáo tải và failover: số liệu trước/sau, lỗi tìm được, kế hoạch khắc phục.
- Kế hoạch triển khai và khôi phục: trigger dừng, đầu mối trực, thời điểm giám sát bổ sung sau phát hành.

Không lưu mật khẩu, private key, token hoặc toàn bộ nội dung khóa vào gói tài liệu bàn giao.

## 10. Ví dụ xuyên suốt: nâng cấp Redis cho API Java

Giả sử hệ thống `catalog-api` (Spring Boot + Lettuce) dùng Redis Cluster để cache sản phẩm với key `product:cache:<id>` có TTL 10 phút. Một worker khác dùng Streams để xử lý công việc nhưng đang chung cluster.

**Hiện trạng:** nhóm muốn cập nhật Redis nhằm vá lỗi bảo mật. Sau khi khảo sát, phát hiện ứng dụng cache dùng default user có quyền rộng, một luồng kết nối tới endpoint không dùng TLS, và `maxmemory-policy` của cluster cho phép eviction mọi khóa. Điều này đặt ra rủi ro: worker Streams có thể mất khóa quan trọng khi cache tăng mạnh.

**Quyết định kỹ thuật:**

1. Xác minh release notes, bản đích được hỗ trợ, tính tương thích của Lettuce/Spring Data Redis và đường nâng cấp Cluster.
2. Đề xuất tách workload Streams có yêu cầu giữ dữ liệu ra môi trường Redis riêng, hoặc thiết kế lại lưu trữ và mức chấp nhận mất dữ liệu trước khi xác nhận policy bộ nhớ.
3. Chuẩn hóa key prefix, tạo danh tính ACL riêng cho `catalog-api`, kiểm tra từ chối truy cập key và command không thuộc phạm vi.
4. Bật TLS cho client và các liên kết trong Cluster theo kiến trúc; cấu hình lại Java client để xác minh CA/hostname.
5. Thử backup/restore, load test, failover và retry/reconnect trên staging.
6. Nâng cấp từng replica và master theo runbook Cluster; chỉ đi tiếp khi slot, replication, lỗi và latency ổn định.
7. Giữ quan sát sau triển khai với cảnh báo auth failure, reconnect spike, p99, eviction, persistence error và cluster health.

**Một kết quả kiểm thử minh họa:**

| Kiểm tra | Kết quả thử ban đầu | Biện pháp | Kết quả yêu cầu |
|---|---|---|---|
| `catalog-api` dùng default user | Có thể gọi lệnh ngoài nghiệp vụ | Thêm user ACL riêng, vô hiệu hóa default user sau khi chuyển mọi client | Chỉ đọc/ghi prefix được cấp |
| Kết nối Java tới Redis | Một cấu hình vẫn dùng plaintext | Sửa cấu hình TLS, CA và hostname validation | Tất cả endpoint theo yêu cầu dùng TLS |
| Cache tăng đến giới hạn bộ nhớ | Eviction có thể ảnh hưởng Streams | Tách workload hoặc thay thiết kế lưu trữ | Không xóa trạng thái Streams ngoài RPO |
| Failover master | Một số request lỗi và retry dồn dập | Backoff, timeout, giới hạn retry, kiểm tra topology refresh | Error rate/RTO trong SLO |
| Nâng cấp xong rồi restart | Có nguy cơ mất thay đổi runtime | Cập nhật config-as-code và restart rehearsal | Config mong muốn = config hiệu lực |

Ví dụ cho thấy lý do **cập nhật phiên bản phải đi kèm kiểm tra cấu hình**: chỉ thay image Redis không xử lý được quyền truy cập quá rộng, kênh truyền không được mã hóa hoặc cấu hình dữ liệu không phù hợp.

## 11. Lỗi thường gặp và cách xử lý đúng

| Nhầm lẫn | Hệ quả | Hướng xử lý |
|---|---|---|
| “Đã bật protected mode thì có thể mở port ra Internet” | Bề mặt tấn công ngoài ý muốn | Khoanh vùng mạng, ACL, TLS và kiểm thử từ host bị chặn |
| “Chỉ cần `requirepass` dùng chung cho mọi ứng dụng” | Không phân quyền và audit theo dịch vụ | Dùng user ACL và secret rotation phù hợp |
| “Có replica tức là có backup” | Sai/xóa dữ liệu bị nhân bản | Backup ngoài cluster và thử restore định kỳ |
| “AOF mọi giây nghĩa là không thể mất dữ liệu” | RPO được hiểu sai | Đo rủi ro thực tế theo persistence/replication và sự cố mô phỏng |
| “Dùng `CONFIG SET` rồi là đủ” | Restart làm mất thay đổi | Đồng bộ lại cấu hình khai báo và xác minh sau restart |
| “Rolling upgrade luôn không downtime” | Gián đoạn khi thiếu replica hoặc client không reconnect | Xác nhận đường nâng cấp được hỗ trợ, test failover và SLO |
| “Lỗi `NOPERM` thì cấp `+@all`” | Mở rộng quyền quá mức | Bổ sung đúng command/key/channel mà use case cần |
| “Rollback chỉ là chạy lại image cũ” | Có thể không đọc được định dạng dữ liệu mới | Thử restore và phương án fallback trước nâng cấp |
| “Cache và Streams có thể dùng chung eviction policy” | Mất dữ liệu cần giữ | Tách workload hoặc xác lập yêu cầu độ bền và bộ nhớ riêng |

## 12. Bài thực hành đề xuất

Trong môi trường Redis staging cô lập, tạo một bản kiểm tra triển khai cho dịch vụ Java sử dụng String/Hash/Set/Sorted Set/Streams và TTL:

1. Lập inventory gồm version server/client, topology, tải dự kiến, RPO/RTO, cấu hình hiện hành và nguồn quản lý cấu hình.
2. Định nghĩa bản đích theo tài liệu chính thức; lập danh sách thay đổi và nguy cơ không tương thích.
3. Tạo user ACL giới hạn namespace, cấu hình mạng và TLS, rồi kiểm tra được phép/từ chối với bằng chứng.
4. Thiết lập giới hạn bộ nhớ và cơ chế persistence phù hợp hai loại workload: cache và Streams; giải thích vì sao lựa chọn khác nhau.
5. Chạy smoke test, sao lưu/khôi phục, thử restart và failover trong staging; đo độ trễ, số lỗi và khả năng Java client phục hồi.
6. Hoàn thành bảng G1–G8 với trạng thái `PASS / FAIL / NOT TESTED`, bằng chứng và người chịu trách nhiệm; chỉ đề xuất `GO` khi không còn điều kiện chặn.

**Câu hỏi tự đánh giá:**

- Vì sao `redis-server --version` trên một máy chưa đủ xác nhận phiên bản của toàn bộ cluster?
- Vì sao `CONFIG GET` quan trọng nhưng không chứng minh rằng cấu hình sẽ giữ nguyên sau restart?
- Khi nào `allkeys-lru` phù hợp, và tại sao cần thận trọng nếu instance lưu Streams?
- Vì sao cần cả thử quyền bị từ chối, thử reconnect Java client và thử restore?
- Trong trường hợp bản mới không tương thích với persistence cũ hoặc ngược lại, rollback dựa trên yếu tố nào?

## 13. Tài liệu chính thức để đối chiếu khi thực hành

Các tài liệu dưới đây là điểm bắt đầu; khi triển khai thực tế phải mở đúng phiên bản và sản phẩm Redis đang sử dụng để kiểm tra các giá trị mặc định và hỗ trợ lệnh:

- [Redis Security](https://redis.io/docs/latest/management/security/) — network security, protected mode, authentication, TLS và hạn chế lệnh.
- [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/) — user, quyền command, key/channel pattern, ACL file và thay đổi quy tắc.
- [Redis TLS](https://redis.io/docs/latest/operate/oss_and_stack/management/security/encryption/) — cấu hình TLS, mTLS, replication, Sentinel và Cluster.
- [Redis Configuration](https://redis.io/docs/latest/management/config/) và [CONFIG GET](https://redis.io/docs/latest/commands/config-get/) — cách cấu hình và xác minh giá trị đang chạy.
- [Redis Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF, chuyển cơ chế và khả năng khôi phục.
- [Redis Cluster / Scaling](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — topology, manual failover và nâng cấp từng node.
- [Redis Administration](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/) — các lưu ý vận hành và restart/nâng cấp.
- [Redis Software Upgrade](https://redis.io/docs/latest/operate/rs/installing-upgrading/upgrading/) — tài liệu riêng cho hệ thống Redis Software managed/self-managed ở lớp sản phẩm.

**Điểm hoàn thành bài học:** trước khi triển khai Redis hoặc cập nhật Redis đang chạy, người vận hành phải có thể trình bày **bản đích được hỗ trợ + cấu hình có hiệu lực + bằng chứng bảo mật + bằng chứng phục hồi + kết quả thử nghiệm + quyết định triển khai**. Chỉ khi các yếu tố này thống nhất mới có cơ sở đưa hệ thống vào vận hành ổn định.

