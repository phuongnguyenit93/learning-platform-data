# Kiểm tra sẵn sàng, kiểm tra sống và dừng tiến trình an toàn trong Redis

## 1. Bối cảnh và mục tiêu

Redis là hệ thống dữ liệu khóa–giá trị, hỗ trợ `String`, `Hash`, `Set`, `Sorted Set`, `Streams`, TTL và những cơ chế lưu bền như RDB/AOF. Khi triển khai Redis cho cache, session, idempotency, hàng đợi hay ứng dụng Java, việc tiến trình `redis-server` còn chạy **chưa đủ** để kết luận Redis đã sẵn sàng phục vụ lưu lượng. Ngược lại, một node đang đồng bộ lại từ primary có thể chưa sẵn sàng cho một loại yêu cầu nhưng vẫn là tiến trình hoàn toàn khỏe mạnh, không nên bị khởi động lại liên tục.

Trong chương **Triển khai**, bài này tập trung vào ba quyết định vận hành:

1. **Readiness:** node có nên được hệ thống điều phối hoặc ứng dụng đưa vào đường phục vụ yêu cầu tại thời điểm hiện tại không?
2. **Liveness:** tiến trình có còn phản hồi ở mức đủ cơ bản để tiếp tục tồn tại, hay cần được khởi động lại?
3. **Graceful shutdown:** làm thế nào ngừng nhận việc mới, bảo vệ dữ liệu theo cam kết RPO/RTO và dừng Redis có kiểm soát khi bảo trì, scale down hoặc rolling upgrade?

Người học cần biết kiểm tra Redis bằng `redis-cli`, thiết kế probe phù hợp cho standalone/Sentinel/Cluster, cấu hình thử trên Kubernetes và viết runbook dừng tiến trình có thể kiểm chứng.

## 2. Phân biệt startup, readiness và liveness

| Kiểm tra | Câu hỏi vận hành | Thành công | Thất bại trong Kubernetes |
|---|---|---|---|
| **Startup probe** | Redis đã hoàn tất pha khởi động ban đầu đủ để những probe khác chạy chưa? | Kết thúc giai đoạn khởi động; cho phép liveness/readiness hoạt động | Nếu vượt ngưỡng thử, container được khởi động lại |
| **Readiness probe** | Pod có đủ điều kiện **nhận lưu lượng từ Service** cho vai trò đã định nghĩa không? | Pod được đánh dấu Ready và có thể được chọn làm endpoint đủ điều kiện | Pod không Ready; thường bị loại khỏi đường lưu lượng qua Service, **không bị restart chỉ vì readiness thất bại** |
| **Liveness probe** | Tiến trình Redis đã mất khả năng đáp ứng ở mức cần thiết để phải restart chưa? | Tiếp tục chạy | Sau số lần thất bại theo cấu hình, kubelet khởi động lại container |

Readiness và liveness có phạm vi đánh giá khác nhau:

- Redis trả về `PONG` xác nhận một đường kết nối và xử lý lệnh `PING` hoạt động, **không chứng minh** node có thể nhận lệnh ghi của ứng dụng.
- Một replica còn sống nhưng không thể nhận ghi như primary. Việc xác định nó “ready” hay không phụ thuộc endpoint đang phục vụ **đọc từ replica** hay **ghi vào primary**.
- Một Redis đang tải dataset RDB/AOF có thể tạm chưa trả lời yêu cầu ứng dụng. Cần cho phép thời gian tải hợp lý bằng startup probe; tránh biến thời gian khởi động dài thành vòng lặp restart.
- Trong Sentinel/Cluster, việc chuyển vai trò hoặc cập nhật slot có thể làm readiness thay đổi tạm thời. Restart một node chỉ vì topology đang chuyển đổi có thể kéo dài sự cố.

**Nguyên tắc:** liveness kiểm tra tối thiểu để quyết định restart; readiness kiểm tra điều kiện phục vụ của **tuyến lưu lượng cụ thể**; startup dành thời gian cho quá trình boot, tải RDB/AOF và đồng bộ cần thiết.

### 2.1. Sơ đồ luồng điều phối

~~~mermaid
flowchart TD
    A["Khởi động redis-server"] --> B{"Startup probe đạt?"}
    B -- "Chưa, còn trong ngưỡng" --> B
    B -- "Quá ngưỡng" --> R["Restart container"]
    B -- "Đạt" --> C["Bật readiness và liveness"]
    C --> D{"Liveness đạt?"}
    D -- "Không, vượt ngưỡng" --> R
    D -- "Có" --> E{"Readiness đạt?"}
    E -- "Có" --> F["Cho phép nhận lưu lượng phù hợp"]
    E -- "Không" --> G["Tạm không nhận lưu lượng qua Service"]
    F --> C
    G --> C
~~~

Sơ đồ mô tả hành vi cơ bản của probe với Pod. Trên thực tế Kubernetes còn có điểm khác biệt về endpoint terminating, kết nối đang mở, tải cân bằng và thời điểm cập nhật endpoints; readiness không tự đóng mọi kết nối TCP đang tồn tại.

## 3. Những tín hiệu sức khỏe Redis nên kiểm tra

### 3.1. Kết nối, xác thực và phản hồi

Trên node thử nghiệm, có thể quan sát:

~~~bash
# Kiểm tra một tiến trình Redis local không yêu cầu xác thực/TLS.
redis-cli -h 127.0.0.1 -p 6379 --raw PING
# PONG

# Phiên bản Redis, uptime và thông tin nền của server.
redis-cli -h 127.0.0.1 -p 6379 INFO server

# Vai trò primary/replica, liên kết replication.
redis-cli -h 127.0.0.1 -p 6379 INFO replication

# Trạng thái đang tải dữ liệu và persistence.
redis-cli -h 127.0.0.1 -p 6379 INFO persistence

# Chỉ dùng trên node Redis Cluster.
redis-cli -h 127.0.0.1 -p 6379 CLUSTER INFO
~~~

Khi xác thực bằng ACL, nên dùng một người dùng riêng chỉ có các quyền tối thiểu cần cho probe. Mật khẩu được phân phối qua secret; có thể đưa vào biến môi trường `REDISCLI_AUTH` trong môi trường của chương trình gọi `redis-cli`, kết hợp `--user` nếu dùng ACL. Với TLS, bổ sung `--tls` và tham số CA/certificate phù hợp với thiết lập máy chủ. Không chép mật khẩu vào lệnh, log, `redis.conf` được công khai hoặc URL minh họa.

Khi kiểm tra đầu ra, phải xác nhận **đúng phản hồi mong đợi** thay vì chỉ nhìn exit code hoặc sự tồn tại của socket. Ví dụ:

~~~sh
# Bài kiểm tra PING rất nhẹ cho liveness.
# Giả định probe đã có đủ cấu hình kết nối, AUTH/TLS nếu môi trường yêu cầu.
reply="$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" || exit 1
[ "$reply" = "PONG" ] || exit 1
~~~

Redis có thể trả về lỗi như `NOAUTH`, `LOADING` hoặc không thể kết nối. Không được coi những phản hồi đó là thành công của probe.

### 3.2. Trạng thái tải dữ liệu và persistence

`INFO persistence` chứa các trường hữu ích:

| Tín hiệu | Ý nghĩa khi triển khai |
|---|---|
| `loading` | `1` biểu thị Redis đang tải dữ liệu vào bộ nhớ; thường chưa phù hợp để phục vụ yêu cầu |
| `rdb_last_bgsave_status` | Cho biết lần lưu RDB gần nhất thành công hay thất bại |
| `aof_enabled`, `aof_last_write_status` | Giúp giám sát AOF có bật và quá trình ghi AOF có lỗi hay không |
| `aof_rewrite_in_progress`, `rdb_bgsave_in_progress` | Cho biết thao tác nền đang chạy; **không tự động đồng nghĩa node chưa ready** |

Nếu Redis dùng RDB/AOF và khởi động lại trên dataset lớn, cần đo thời gian tải thực tế. `loading:1` kéo dài sẽ làm readiness thất bại hợp lý, nhưng việc đặt liveness quá gắt có thể liên tục giết tiến trình trước khi tải xong.

Sự cố lưu bền, chẳng hạn lỗi disk khiến Redis ngừng chấp nhận write với `stop-writes-on-bgsave-error`, có thể không phát lộ qua `PING`. Cần giám sát persistence và kiểm tra tác vụ ứng dụng quan trọng; không giả định `PONG` nghĩa là ghi thành công.

### 3.3. Role và replication

Ví dụ trích đoạn `INFO replication`:

~~~text
# Replication
role:master
connected_slaves:2
...
~~~

Hoặc ở một replica:

~~~text
# Replication
role:slave
master_link_status:up
master_sync_in_progress:0
...
~~~

Trên replica phục vụ đọc nhất quán tương đối, readiness thường phải xét `master_link_status`, quá trình sync, và giới hạn replication lag đã được nghiệp vụ chấp nhận. Redis replication bất đồng bộ, vì thế một replica trả lời `PING` không có nghĩa dữ liệu đã bắt kịp primary. Với client cần đọc sau ghi, route đọc sang replica có thể gây đọc dữ liệu cũ.

Không áp đặt `role:master` lên **mọi** Pod Redis: nó sẽ khiến replica không bao giờ ready, làm hỏng các Service dành cho replica hoặc việc vận hành theo topology. Mỗi probe cần đi theo chức năng mà Pod/Service thực sự phục vụ.

### 3.4. Redis Cluster và Sentinel

- **Redis Cluster:** `CLUSTER INFO` phản ánh trạng thái phân bố slot, trong đó `cluster_state:ok` là dấu hiệu hữu ích. Cần thêm thông tin từ `CLUSTER NODES`/`CLUSTER SLOTS` (hoặc `CLUSTER SHARDS` trên phiên bản hỗ trợ) và client có xử lý `MOVED`/`ASK`. `PING` một node không chứng minh toàn bộ keyspace có thể truy cập.
- **Redis Sentinel:** cần phân biệt tiến trình Sentinel, các Redis primary/replica và địa chỉ master mà client đang nhận. `SENTINEL get-master-addr-by-name <tên-master>` cho biết Sentinel đang phát hiện master nào; `SENTINEL CKQUORUM <tên-master>` giúp kiểm tra khả năng đạt quorum theo cấu hình. Các lệnh này phục vụ **chẩn đoán HA**, không phải điều kiện liveness của mọi Redis node.
- **Java client:** Lettuce/Jedis hoặc Spring Data Redis cần cấu hình đúng chế độ Sentinel/Cluster, timeouts, retry có giới hạn và cơ chế cập nhật topology. Dù Pod đã Ready, client vẫn cần tái kết nối hoặc làm mới bảng slot sau failover.

Việc readiness thành công ở từng node cũng chưa đủ để kết luận API Java đã hồi phục. Phép thử cấp ứng dụng cần xác nhận hành vi đọc/ghi, định tuyến đúng primary, thời gian phản hồi và lỗi nghiệp vụ.

## 4. Định nghĩa readiness theo tuyến lưu lượng

Một chính sách readiness có thể chia thành bốn tầng:

1. **Kết nối:** có thể giao tiếp với Redis qua đúng host/port, AUTH và TLS.
2. **Dữ liệu:** Redis không còn ở trạng thái `loading`; nếu là replica thì đã đạt mức đồng bộ yêu cầu.
3. **Vai trò/topology:** role, slot hoặc địa chỉ primary khớp với cách client sẽ sử dụng node.
4. **Khả năng phục vụ nghiệp vụ:** những lệnh thật sự quan trọng thành công theo độ trễ và tính đúng đắn cam kết.

| Loại tuyến | Điều kiện readiness tham khảo | Điều kiện chưa đủ |
|---|---|---|
| Standalone phục vụ ghi | `PING=PONG`, `loading:0`, role là primary; theo dõi cảnh báo write/persistence | Chỉ kiểm tra cổng 6379 |
| Redis primary được Sentinel quản lý | Tương tự standalone, cộng với định tuyến master hiện hành được client cập nhật | Chỉ đọc vai trò cũ từ config tĩnh |
| Replica phục vụ đọc | `PING=PONG`, không loading, replication link và độ trễ theo ngưỡng ứng dụng | Chỉ kiểm tra `role:slave` |
| Redis Cluster | Node phục vụ được và vai trò/slot hợp lệ; theo dõi tình trạng cả cluster và đường client | Chỉ kiểm tra một node trả lời `PONG` |
| Cache có fallback sang nguồn gốc | Redis sẵn sàng hoặc ứng dụng chuyển sang chế độ fallback được thiết kế | Tự động đánh dấu toàn ứng dụng không Ready mỗi khi cache rớt |

**Readiness ghi không chỉ là “không loading”.** Redis có thể nhận `PING` nhưng từ chối `SET` do ACL, bộ nhớ đầy, replica read-only hoặc chính sách lưu bền. Một phép thử write canary độc lập ở tần suất phù hợp có thể cung cấp tín hiệu end-to-end. Nếu dùng canary, hãy ghi vào namespace chuyên biệt với TTL ngắn, xóa an toàn và hạn chế tần suất; không tạo side effect hoặc làm tăng tải đáng kể mỗi vài giây chỉ để thỏa probe.

Với các dịch vụ Java, không gắn cứng liveness của ứng dụng vào sự sống của Redis. Mất Redis trong một thời gian ngắn thường cần xử lý bằng timeout, circuit breaker và chính sách fallback hoặc từ chối một phần nghiệp vụ. Restart toàn bộ JVM mỗi khi Redis failover có thể làm sự cố lan rộng.

## 5. Ví dụ cấu hình probe cho Kubernetes

### 5.1. Giả định và giới hạn

Đoạn YAML sau là **phần `spec` của một Pod Redis standalone phục vụ ghi**, dùng kết nối loopback `127.0.0.1:6379` **chưa bật AUTH/TLS** để thấy rõ cấu trúc. Khi dùng thực tế, chuyển lệnh probe sang script/binary có cấu hình xác thực/TLS và chính sách role phù hợp, lưu credential trong Kubernetes Secret. Giá trị thời gian chỉ là ví dụ, phải hiệu chỉnh dựa trên kích thước dataset và thời gian khởi động thực đo.

~~~yaml
# Trích đoạn Pod spec, không phải một manifest StatefulSet hoàn chỉnh.
spec:
  terminationGracePeriodSeconds: 120
  containers:
    - name: redis
      startupProbe:
        exec:
          command:
            - sh
            - -ec
            - 'test "$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" = "PONG"'
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 60

      readinessProbe:
        exec:
          command:
            - sh
            - -ec
            - |
              test "$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" = "PONG"
              redis-cli --raw INFO persistence | tr -d '\r' | grep -qx 'loading:0'
              redis-cli --raw INFO replication | tr -d '\r' | grep -qx 'role:master'
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 3
        successThreshold: 1

      livenessProbe:
        exec:
          command:
            - sh
            - -ec
            - 'test "$(redis-cli -h 127.0.0.1 -p 6379 --raw PING 2>/dev/null)" = "PONG"'
        periodSeconds: 10
        timeoutSeconds: 2
        failureThreshold: 3
~~~

Ý nghĩa thiết kế:

- `startupProbe` tạo cửa sổ thử tối đa khoảng 5 × 60 = **300 giây** trước khi Kubernetes quyết định khởi động lại vì startup không đạt; liveness/readiness chưa chạy trong thời gian startup probe còn chưa thành công.
- `readinessProbe` chỉ Ready nếu Redis phản hồi, đã tải dữ liệu và đang mang vai trò primary của endpoint ghi. Điều này **chỉ phù hợp với giả định standalone** ở ví dụ. Khi replica được bầu primary/đổi vai trò trong Sentinel/Cluster, phải thiết kế endpoint và probe theo topology đó.
- `livenessProbe` chỉ thử `PING` để phát hiện tiến trình không còn phản hồi, tránh sử dụng trạng thái replication hoặc tình trạng toàn cluster làm nguyên nhân restart cục bộ.
- `timeoutSeconds` cùng `failureThreshold` cần cân bằng giữa phát hiện hỏng và việc tránh lỗi giả khi máy bận. `terminationGracePeriodSeconds` cần tính cả thời gian dừng nhận việc, flush/lưu dữ liệu và hoàn tất dừng.

Trong cấu hình thực, cần sửa cả **ba** lệnh `redis-cli` của readiness, gồm các lệnh `INFO`, để sử dụng cùng thông số host, TLS và ACL. Probe có thể sử dụng một wrapper với cấu hình kết nối chung. Đối với `redis-cli`, công cụ quản lý secret phải cung cấp thông tin xác thực mà không in ra log; tuyệt đối không đặt mật khẩu trực tiếp trong YAML.

### 5.2. Vì sao không dùng chung một probe phức tạp?

Giả sử Redis primary bị mất kết nối với một replica trong 20 giây:

- Replica có thể không còn đạt readiness phục vụ **đọc dữ liệu mới**; loại nó khỏi tuyến đọc là lựa chọn có cơ sở.
- Redis primary có thể vẫn nhận write hợp lệ, hoặc nghiệp vụ có thể chọn tạm dừng write nếu thiếu mức replication bảo vệ dữ liệu cần thiết; đó là quyết định **readiness/chính sách ứng dụng**, không mặc định là lỗi tiến trình.
- Nếu đặt `connected_slaves >= 1` trong liveness của primary, kubelet sẽ restart Redis vì replica rớt mạng, làm tình hình xấu đi.

Tương tự, cluster chuyển slot tạm thời không phải bằng chứng từng tiến trình đều “chết”. Nếu Kubernetes restart nhiều node cùng lúc do các liveness probe dựa trên `cluster_state:fail`, hệ thống có thể mất thêm quorum và kéo dài thời gian hồi phục.

### 5.3. Điều chỉnh probe trong StatefulSet

Redis thường được triển khai bằng `StatefulSet` để gắn định danh node ổn định và volume bền vững. Khi rolling update:

- Tính thời gian tải lại RDB/AOF theo kích thước volume thực tế, tránh `startupProbe` quá ngắn.
- Điều chỉnh trình tự cập nhật để còn đủ primary/replica hoặc quorum khi một Pod ngừng hoạt động.
- Readiness của một replica trong giai đoạn đồng bộ có thể khác với readiness của primary; chính sách kiểm tra phải phù hợp cách controller điều phối và Service phân tuyến.
- Không đánh đồng việc Pod Ready với việc toàn Redis Cluster đủ slot hoặc Sentinel đã có quorum; kiểm tra cấp hệ thống ở lớp riêng.

Lúc Kubernetes chấm dứt Pod, hệ thống bắt đầu đếm `terminationGracePeriodSeconds`; hook `preStop` (nếu có) cũng dùng chung ngân sách thời gian đó. Kubelet gửi `SIGTERM`, sau thời hạn còn sống sẽ buộc dừng bằng `SIGKILL`. Vì vậy, chỉ thêm `sleep` hoặc một hook drain dài chưa chắc bảo vệ được Redis nếu không chừa đủ thời gian cho Redis flush dữ liệu và thoát.

## 6. Dừng Redis an toàn: mục tiêu và trình tự

### 6.1. “Graceful shutdown” phải bảo đảm những gì?

Kết thúc tiến trình an toàn nhằm:

- Ngừng cấp yêu cầu mới theo đúng vai trò node, để ứng dụng không tiếp tục ghi vào điểm sắp đóng.
- Cho phép các lệnh đang thực thi kết thúc hoặc ứng dụng retry theo cơ chế có kiểm soát. Redis xử lý lệnh tuần tự tại lõi xử lý, nhưng client có thể mất phản hồi trong thời điểm ngắt kết nối; không được suy ra rằng retry một write luôn an toàn.
- Tôn trọng chính sách persistence, replica/HA, backup và cam kết RPO/RTO của workload.
- Dừng trên cơ chế được Redis và môi trường điều phối hỗ trợ, thay vì dùng `kill -9` ngay từ đầu.

Không có một lệnh dừng nào tự bảo đảm không mất dữ liệu trong mọi trường hợp: replication mặc định bất đồng bộ; `appendfsync everysec` không phải cam kết RPO = 0; khi write chuyển sang primary mới vẫn phải xét dữ liệu đã được xác nhận và cơ chế idempotency ở ứng dụng.

### 6.2. Trình tự bảo trì một Redis standalone

1. **Xác định phạm vi ảnh hưởng:** Redis đang giữ cache tái tạo được hay dữ liệu nghiệp vụ không thể mất? Liệt kê app Java, endpoints, namespace, session, TTL và Streams đang dùng.
2. **Chọn cửa sổ bảo trì và phương án khôi phục:** xác nhận backup phù hợp đã tồn tại, cơ chế persistence hoạt động và RPO/RTO được chấp nhận.
3. **Ngừng yêu cầu mới:** rút node khỏi Service/load balancer nếu có; để client kết thúc tác vụ và chuyển sang fallback/chế độ bảo trì theo thiết kế. Quan sát kết nối còn hoạt động.
4. **Kiểm tra trạng thái trước dừng:** `INFO persistence`, `INFO replication`, mức sử dụng bộ nhớ và disk, lỗi AOF/RDB. Nếu cần ảnh chụp mới, chọn phương án backup/snapshot có thời gian chờ đã được tính.
5. **Gửi yêu cầu shutdown bình thường:** ưu tiên cơ chế `SIGTERM` từ service manager/container runtime hoặc lệnh `SHUTDOWN` của Redis qua kênh quản trị. Đợi tiến trình thoát trong ngân sách đã định.
6. **Xác minh:** tiến trình đã dừng, tệp persistence/backup hợp lệ theo quy trình, log không báo thất bại và ứng dụng chuyển trạng thái đúng kỳ vọng.
7. **Khởi động lại và nhận lưu lượng:** xác nhận startup, readiness, kiểm tra dữ liệu và chức năng quan trọng trước khi mở traffic.

Ví dụ thao tác trong **môi trường thử nghiệm hoặc cửa sổ bảo trì đã lên lịch**:

~~~bash
# Đọc trạng thái trước khi dừng.
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 INFO replication

# Yêu cầu Redis shutdown theo quy trình bình thường.
redis-cli -h 127.0.0.1 -p 6379 SHUTDOWN

# Trường hợp có chủ đích tạo RDB khi shutdown (cần đủ disk/thời gian).
redis-cli -h 127.0.0.1 -p 6379 SHUTDOWN SAVE
~~~

**Hai lệnh shutdown là hai lựa chọn độc lập**, không chạy liên tiếp: sau lệnh đầu tiên thành công, server đã dừng. `SHUTDOWN SAVE` yêu cầu thực hiện lưu RDB khi tắt, có thể kéo dài thời gian dừng và thất bại nếu disk/quyền không phù hợp. `SHUTDOWN NOSAVE` là lựa chọn đặc biệt để bỏ qua lưu RDB khi dừng; không sử dụng nó chỉ để giảm thời gian shutdown nếu chưa chấp nhận hậu quả với dữ liệu và chính sách persistence.

Redis có thể đóng kết nối điều khiển trong khi shutdown; vì vậy, thông điệp mất kết nối của `redis-cli` sau `SHUTDOWN` không đủ để kết luận thao tác thất bại. Cần xem trạng thái tiến trình, log và kiểm tra dữ liệu ở lần khởi động kế tiếp.

### 6.3. Khi Redis chạy trong Docker hoặc Kubernetes

Đối với container, nên đặt `redis-server` làm tiến trình chính (PID 1), chẳng hạn dùng `exec redis-server ...` trong entrypoint shell, để Redis nhận tín hiệu dừng. Docker/Kubernetes có thể gửi `SIGTERM` cho tiến trình chính, Redis xử lý yêu cầu shutdown có kiểm soát; thời gian chờ trước khi buộc giết tiến trình phải đủ cho công việc lưu bền cần thiết.

Ví dụ:

~~~bash
# Ví dụ vận hành container có tên redis-demo; timeout là giá trị minh họa.
docker stop --time 120 redis-demo
~~~

Đối với Kubernetes:

1. Thiết kế cách **drain lưu lượng** và ngừng write trước khi Pod thoát; lưu ý Service endpoint không tự chấm dứt các kết nối Redis đã thiết lập.
2. Cân nhắc hook `preStop` nếu thực sự cần báo ứng dụng hoặc điều phối failover; hook phải chạy hữu hạn và tính vào `terminationGracePeriodSeconds`.
3. Đặt grace period dựa trên kết quả đo shutdown với dataset/AOF/RDB thực tế, cộng biên dự phòng. Ngưỡng quá ngắn làm tăng nguy cơ bị `SIGKILL` khi dữ liệu chưa flush/lưu xong.
4. Quan sát sự kiện Pod, Redis log và trạng thái volume; sau khi Pod chạy lại, đợi startup/readiness đạt rồi mới đưa traffic vào.

Không thể chỉ dựa vào preStop để bảo đảm tất cả client dừng write. Ứng dụng dùng persistent TCP connection hoặc connection pool cần chiến lược reconnect, timeout, failover và xử lý kết quả write không rõ đã thành công hay chưa.

### 6.4. Dừng một primary trong Sentinel hoặc Cluster

Với HA, mục tiêu thường là **chuyển vai trò có kiểm soát trước khi dừng primary cũ**, sao cho các client tìm được primary mới mà không phải chờ lỗi đột ngột.

**Sentinel:** xác nhận Sentinel có quorum/majority phù hợp, replica còn khỏe, địa chỉ master đang được công bố và replication lag nằm trong mức cho phép. Có thể tiến hành planned failover bằng quy trình quản trị Sentinel (lệnh `SENTINEL FAILOVER <master-name>` khi đúng điều kiện), sau đó xác nhận client tìm thấy primary mới. Không thực hiện failover lặp lại chỉ vì readiness chớp tắt.

**Redis Cluster:** kiểm tra slots, node health và replica sẽ được chọn. Planned failover thường có thể được yêu cầu ở **replica** bằng `CLUSTER FAILOVER` (không dùng `FORCE` hoặc `TAKEOVER` tùy tiện); phương thức mặc định phối hợp để bắt kịp primary theo khả năng của hệ thống. Chỉ rút primary cũ sau khi xác nhận quyền sở hữu slot và client đã cập nhật topology.

Ví dụ lệnh khảo sát, **không phải script tự động chạy trên production**:

~~~bash
# Sentinel: kiểm tra địa chỉ primary và quorum.
redis-cli -h sentinel.internal -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -h sentinel.internal -p 26379 SENTINEL CKQUORUM mymaster

# Cluster: kiểm tra topology trước/sau planned failover.
redis-cli -h redis-node.internal -p 6379 CLUSTER INFO
redis-cli -h redis-node.internal -p 6379 CLUSTER NODES
~~~

Trong ứng dụng Java, write vừa gửi trước failover có thể đã được Redis xử lý nhưng phản hồi bị mất, hoặc có thể chưa được nhân bản đến primary mới. Vì thế, tác vụ có side effect như tạo đơn, trừ tiền hoặc gửi thông điệp cần **idempotency**, transaction ID/unique constraint tại nguồn dữ liệu bền vững và cơ chế đối soát. `WAIT` có thể chờ số replica xác nhận một số write trên **cùng kết nối client đã ghi**, nhưng không tương đương commit bền vững tuyệt đối và không tự biến replication bất đồng bộ thành đồng bộ hoàn toàn.

### 6.5. Riêng với Streams và dữ liệu có TTL

Nếu Redis giữ Streams, cần xác nhận trạng thái consumer groups, các pending entries, ID đã xử lý và nơi lưu sự kiện gốc. Dừng một worker xử lý Stream đòi hỏi nó hoàn tất hoặc để tác vụ chưa ACK được nhận lại hợp lệ; còn dừng Redis yêu cầu dữ liệu Stream được bảo vệ theo phương án persistence/replication tương ứng. Ứng dụng phải chịu được xử lý lại.

Các khóa có TTL tiếp tục hết hạn theo thời gian. Sau thời gian bảo trì, cache và session có thể hết hạn hợp lệ; đây là hành vi vòng đời dữ liệu, không nhất thiết là lỗi khôi phục. Tránh khởi động lại bằng bản backup cũ làm “sống lại” token đã bị thu hồi hoặc khóa idempotency đã thay đổi.

## 7. Kiểm thử probe và shutdown trong thực tế

Lệnh thử nên chạy trên môi trường staging có AUTH/TLS, cấu hình persistence, dataset, latency và topology gần môi trường vận hành. Tạo bộ dữ liệu đại diện gồm `String`, `Hash`, `Set`, `Sorted Set` và `Streams` cùng TTL, consumer groups và trạng thái replica.

| Kịch bản giả lập | Readiness mong đợi | Liveness mong đợi | Bằng chứng cần thu |
|---|---|---|---|
| Redis vừa khởi động, đang tải RDB/AOF | Chưa Ready khi dữ liệu chưa sẵn | Startup probe tạo đủ thời gian; không restart lặp | Thời gian load, số lần startup fail, log Redis |
| Redis khỏe và ở đúng vai trò endpoint | Ready | Healthy | `PING`, role, trạng thái loading, API Java thành công |
| Replica mất liên kết primary nhưng process vẫn phản hồi | Có thể Not Ready cho đường đọc yêu cầu lag thấp | Healthy, không restart vì sự cố mạng | `INFO replication`, lag, kết quả read theo policy |
| Primary bị hạ vai trò trong planned failover | Không Ready với endpoint dành riêng cho primary cũ | Vẫn có thể Healthy | Route mới, role, `MOVED`/`ASK` hoặc Sentinel discovery |
| Redis không còn phản hồi `PING` trong thời gian vượt ngưỡng | Not Ready | Fail, có thể restart | Sự kiện kubelet, số restart, nguyên nhân treo |
| Disk/persistence lỗi nhưng Redis vẫn trả `PONG` | Chính sách ghi có thể không đạt; cần cảnh báo hoặc kiểm tra nghiệp vụ | Không nhất thiết fail | `INFO persistence`, kết quả write canary, log lỗi |
| Rolling restart với dataset lớn | Chỉ Ready sau khi phục vụ hợp lệ | Startup không restart vòng lặp | Thời gian stop, load, reconnect, lỗi ứng dụng |
| Stop primary có replica dự phòng | Chuyển traffic theo vai trò mới | Shutdown theo lịch, không dùng probe làm failover controller | Mốc mất/nhận lưu lượng, data loss/replay, RPO/RTO |

### 7.1. Bộ tiêu chí chấp nhận cho một lần diễn tập

- **Startup:** dataset được nạp đầy đủ trong thời gian đã đo; không có vòng lặp restart do probe quá ngắn.
- **Readiness:** node chưa đủ vai trò/trạng thái sẽ không được Service chọn nhận traffic mới; node đủ điều kiện được đưa trở lại trong độ trễ chấp nhận được.
- **Liveness:** lỗi tiến trình thực sự được phát hiện và sửa bằng restart; failover bình thường hoặc gián đoạn replica ngắn **không** gây restart dây chuyền.
- **Dừng an toàn:** không còn write mới vào node đã đưa ra khỏi dịch vụ; tiến trình nhận shutdown và thoát trước khi grace period hết; persistence không báo lỗi.
- **Phục hồi nghiệp vụ:** Java client kết nối lại đúng endpoint, API đọc/ghi và tác vụ Streams chạy theo yêu cầu; TTL, idempotency, tính nhất quán và dữ liệu sau failover được đối soát.
- **RPO/RTO:** ghi thời điểm sự cố, điểm dữ liệu mới nhất phục hồi được, lúc ứng dụng đạt tiêu chí phục hồi; so sánh với mục tiêu từng nhóm dữ liệu.

Không chỉ kiểm tra “Pod lên lại”. Với dữ liệu Redis làm nguồn gốc, phải chứng minh điểm phục hồi từ backup/AOF/replica còn đạt yêu cầu. Với cache dẫn xuất từ database, phải đo cả khả năng chịu tải khi cache lạnh để tránh làm hỏng database nguồn ngay sau khi restart.

### 7.2. Ví dụ tính thời gian gián đoạn trong rolling maintenance

Giả sử bảo trì một primary Redis có replica: lúc **14:00:00** hệ thống bắt đầu chuyển tuyến lưu lượng; **14:00:08** replica mới được xác nhận thành primary; **14:00:16** ứng dụng Java hoàn thành reconnect và các smoke test; **14:00:25** Redis cũ dừng hẳn.

Nếu ứng dụng ngừng phục vụ từ 14:00:00 và phục vụ đạt chuẩn lúc 14:00:16 thì **gián đoạn nghiệp vụ là 16 giây**, dù node cũ chỉ dừng xong sau đó. Không lấy thời gian container exit làm RTO. RPO phải đo riêng từ những write đã được xác nhận và điểm dữ liệu tồn tại trên primary mới hoặc cơ chế lưu bền; không thể suy ra RPO chỉ bằng việc đã chạy planned failover.

## 8. Sự cố phổ biến và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Pod restart liên tục ngay khi Redis đang load | Không có startup probe hoặc ngưỡng quá ngắn; liveness dùng điều kiện readiness | Xem Redis loading time, `startupProbe`, `failureThreshold` và events |
| Redis `PONG` nhưng ứng dụng ghi thất bại | Replica read-only, ACL, OOM, lỗi persistence, sai slot/route | Kiểm tra role, AUTH/TLS, log, `INFO persistence`, policy bộ nhớ, write canary có kiểm soát |
| Pod Ready nhưng client Java không truy cập được | Probe qua loopback khác đường mạng thật; topology/ACL/TLS/DNS cấu hình sai | Kiểm thử qua endpoint mà ứng dụng dùng, cùng chế độ Sentinel/Cluster |
| Replica bị restart khi primary mất mạng | Liveness phụ thuộc vào `master_link_status` | Chuyển kiểm tra replication sang readiness/monitoring; giữ liveness tối thiểu |
| Stop Pod bị `SIGKILL`, lần boot sau dài hoặc mất dữ liệu | Grace period quá ngắn, tiến trình shell nuốt `SIGTERM`, snapshot/AOF mất nhiều thời gian | Kiểm tra PID 1, `exec`, thời gian shutdown, disk và persistence log |
| Rolling update làm Redis Cluster không đủ slot | Thứ tự dừng và failover chưa phù hợp topology, thiếu replica/quorum | Thiết kế update strategy, topology validation, kiểm tra `CLUSTER INFO` |
| App bị lặp xử lý sau failover | Retry khi kết quả write chưa rõ, thiếu idempotency/dedupe | Thiết kế unique ID, đối soát nguồn bền vững, kiểm tra pending Streams |
| Liveness xanh nhưng latency tăng đột biến | `PING` nhẹ, không phản ánh tải/lệnh nghiệp vụ | Theo dõi latency, slowlog, CPU, memory, network và synthetic workload |

Đừng tự động giải quyết mọi lỗi bằng restart. Nếu lỗi do disk đầy, ACL cấu hình sai, topology không đủ quorum hoặc nguồn dữ liệu bị xóa nhầm, khởi động lại Redis có thể không giải quyết nguyên nhân và còn tăng thời gian khôi phục.

## 9. Bài tập thực hành

Một hệ thống Java dùng Redis gồm một primary, hai replicas và ba Sentinel. `Redis` giữ cache `product:*`, session `session:*` có TTL và một Stream `orders:events`. Trên Kubernetes, mỗi Pod Redis có liveness:

~~~sh
redis-cli INFO replication | grep 'master_link_status:up'
~~~

Sau một lần thay đổi mạng, một replica mất liên kết primary trong 25 giây; toàn bộ process vẫn trả `PONG`. Pod replica restart hai lần, client Java báo lỗi phân phối việc và số lượng pending Stream tăng.

Hãy trả lời:

1. Vì sao liveness hiện tại không đúng? Trên primary, lệnh kiểm tra này có khả năng cho kết quả như thế nào?
2. Đặt điều kiện gì cho **startup**, **readiness của replica phục vụ đọc** và **liveness** để tránh restart dây chuyền?
3. Trong rolling upgrade primary, cần quan sát những mốc nào trước khi dừng primary cũ và đưa primary mới vào tuyến ghi?
4. Nếu dữ liệu Stream chưa ACK và một write gần failover có kết quả không rõ ràng ở Java client, ứng dụng phải xử lý như thế nào?
5. Những phép thử nào chứng minh cửa sổ bảo trì đáp ứng RTO và hạn chế mất dữ liệu đúng RPO?

**Gợi ý:** `master_link_status:up` là trạng thái **replica kết nối upstream**, không phải dấu hiệu tiến trình còn sống; primary không có lý do hiển thị trường này theo cùng cách. Probe này có thể restart cả primary khỏe mạnh. Liveness nên kiểm tra Redis còn đáp ứng cơ bản; readiness của replica xét kết nối và độ trễ replication theo yêu cầu đọc; startup cho phép nạp dataset. Khi chuyển primary phải kiểm tra tình trạng replica, quorum Sentinel, trạng thái master mới, route trong Java client và khả năng xử lý tác vụ theo idempotency.

## 10. Ghi nhớ

- **Startup** cho phép Redis hoàn tất khởi động; **readiness** quyết định tiếp nhận lưu lượng phù hợp; **liveness** quyết định có cần restart tiến trình.
- `PING=PONG` là kiểm tra kết nối/đáp ứng cơ bản. Vai trò, loading, replication, Cluster slots, ACL, persistence và khả năng ghi là những điều kiện cần xem xét riêng.
- Probe phải bám theo **vai trò và tuyến lưu lượng**. Không dùng lỗi replication hay tình trạng toàn cluster làm liveness để restart hàng loạt node đang sống.
- **Graceful shutdown** gồm điều phối traffic, kiểm tra trạng thái dữ liệu, chuyển vai trò nếu có HA, gửi `SIGTERM`/`SHUTDOWN` và xác minh kết quả. Phải cấp đủ thời gian cho persistence và drain kết nối.
- Readiness xanh không thay cho backup, idempotency hay bằng chứng RPO/RTO. Diễn tập với dữ liệu đại diện và Java client thực tế mới cho biết triển khai có phục hồi an toàn hay không.
