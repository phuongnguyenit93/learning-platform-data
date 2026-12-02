# Ràng buộc lệnh nhiều khóa, giao dịch và script trong Redis Cluster

Redis Cluster phân phối dữ liệu trên nhiều **primary** thay vì đặt toàn bộ keyspace vào một Redis server. Điều này hỗ trợ mở rộng dung lượng và throughput, đồng thời tạo một ranh giới quan trọng: **một lệnh, giao dịch hoặc Lua script cần truy cập nhiều Redis key thường chỉ được phép làm việc với các key thuộc cùng một hash slot**. Nếu bỏ qua ranh giới ấy, ứng dụng có thể chạy đúng trên Redis standalone nhưng gặp `CROSSSLOT` ngay sau khi chuyển sang Cluster.

Ví dụ hệ thống Java quản lý tồn kho có hai key: số lượng còn lại và dấu giữ hàng theo yêu cầu. Trên standalone, một Lua script dễ dàng kiểm tra tồn kho, trừ số lượng rồi ghi reservation. Trên Cluster, nếu hai key nằm ở hai slot khác nhau, Redis không thể chỉ cần “gửi script tới node nào cũng được” để bảo đảm toàn bộ logic là nguyên tử. Giải pháp không phải retry ở node khác cho đến khi thành công, mà là **thiết kế ranh giới dữ liệu, tên key, transaction và quyền truy cập ngay từ đầu**.

Bài thuộc chương **Redis Cluster** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, nơi người học tìm hiểu Redis như hệ thống key–value với String, Hash, Set, Sorted Set và Streams, đồng thời thực hành TTL, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng.

**Mục tiêu học tập:**

1. Hiểu `16.384` hash slots, primary sở hữu slot, thuật toán hash tag và `CROSSSLOT`.
2. Phân loại lệnh đơn khóa, nhiều khóa và các lệnh có tham số không phải Redis key.
3. Thiết kế tên key để `MGET`, `MSET`, `DEL`, `RENAME`, `BITOP` và các thao tác tương tự cùng slot khi thực sự cần thiết.
4. Thực thi `MULTI`/`EXEC`/`WATCH` theo đúng **một node và cùng connection**, hiểu giới hạn lỗi và optimistic concurrency.
5. Gọi `EVAL`/`EVALSHA`/`FCALL` đúng `numkeys`, khai báo mọi key qua `KEYS`/`keys`, không tự tạo tên key động trong script.
6. Giải thích `MOVED`, `ASK`, `TRYAGAIN` khi topology thay đổi hoặc resharding và trách nhiệm của Java client.
7. Thiết kế lựa chọn thay thế cho nghiệp vụ đa slot: gom aggregate hợp lý, chia bước, outbox/inbox, saga, idempotency hoặc nguồn transaction chính.

## 1. Redis Cluster phân phối dữ liệu theo ranh giới nào?

Redis Cluster chia không gian key thành **16.384 hash slots** đánh số `0` đến `16383`. Mỗi slot được một primary sở hữu tại thời điểm nhất định; replica của primary đó nhận thay đổi qua replication.

```mermaid
flowchart TD
    K["Redis key"] --> H["CRC16 / hash tag -> hash slot 0..16383"]
    H --> R{"Bảng phân bổ slot hiện tại"}
    R --> A["Primary A: một tập slot"]
    R --> B["Primary B: một tập slot"]
    R --> C["Primary C: một tập slot"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
```

Ở mức khái niệm, slot được tính bằng:

```text
slot(key) = CRC16(key-or-selected-hash-tag) mod 16384
```

Redis không chọn primary dựa đơn giản vào tiền tố `user:` hay `order:`. Khi không có hash tag, **toàn bộ chuỗi tên key** tham gia phép băm. Khi có hash tag hợp lệ, Redis dùng phần bên trong ngoặc nhọn để tính slot.

### 1.1. Slot khác node: không nhầm hai khái niệm

Hai key thuộc **hai slot khác nhau** đôi khi vẫn nằm trên **cùng primary**. Tuy nhiên nhiều lệnh nhiều khóa vẫn yêu cầu **cùng slot**, chứ không phải “cùng máy là được”.

| Khái niệm | Ý nghĩa | Tác động |
| --- | --- | --- |
| **Key** | Định danh String/Hash/Set/... | Đơn vị ứng dụng thao tác |
| **Hash slot** | Phân vùng logic trong 16.384 slot | Ranh giới nhất quán cho nhiều lệnh trong Cluster |
| **Primary** | Node đang sở hữu một tập slot | Điểm thực thi lệnh ghi trên các slot đó |
| **Replica** | Node nhân bản primary | Bảo vệ tính sẵn có; có replication lag |
| **Hash tag** | Đoạn tên trong `{...}` hợp lệ | Cho phép chủ động đưa các key về cùng slot |

**Không được suy:** hai key hiện ở cùng primary thì transaction cross-slot được phép. Trong lần resharding tiếp theo, một trong hai slot còn có thể chuyển sang primary khác.

## 2. Phân biệt lệnh một key với lệnh nhiều key

Một lệnh như `GET k` hay `HSET k field value` truy cập một Redis key; client Cluster-aware có thể tính slot của key đó và định tuyến đến node phù hợp.

```redis
GET catalog:product:42
HSET user:42:profile displayName An
INCR rate-limit:user42
```

Ba key này có thể thuộc ba slot khác nhau; mỗi lệnh độc lập có thể được định tuyến riêng.

Ngược lại, `MGET a b` yêu cầu một **lệnh Redis** đọc hai key:

```redis
MGET cart:42:items cart:42:coupon
```

Nếu hai key rơi vào hai slot khác nhau, Redis Cluster không thể xử lý lệnh đó như một thao tác nhiều khóa thông thường và thường trả:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

**Client hỗ trợ Cluster không tự loại bỏ yêu cầu nguyên tử/đúng ngữ nghĩa của lệnh nhiều khóa.** Một thư viện có thể cung cấp helper chia nhỏ vài thao tác, nhưng như vậy nó đang thay đổi tính chất, số round-trip và cách xử lý kết quả. Không đánh đồng helper client với một lệnh Redis nguyên tử đa slot.

### 2.1. Một request có nhiều đối số chưa chắc là nhiều Redis key

Ví dụ:

```redis
HSET user:{tenant42}:profile name An locale vi
ZADD ranking:{season26} 100 user42 80 user43
XADD events:{tenant42} * type CREATED id 42
```

Chúng có nhiều tham số nhưng **mỗi lệnh chỉ truy cập một Redis key**. `name` là Hash field, `user42` là Sorted Set member, `type` là Stream field; những thành phần này không phải key riêng cần cùng hash slot.

Không phân loại bằng số token trong câu lệnh; phải hiểu **key specifications** của từng Redis command.

## 3. Hash tag: cách kiểm soát nhiều key cùng slot

Redis Cluster có quy tắc hash tag: nếu tên key có một cặp ngoặc nhọn hợp lệ với **nội dung không rỗng**, Redis có thể dùng chuỗi bên trong làm phần băm.

Ví dụ:

```text
cart:{tenant42:user17}:items
cart:{tenant42:user17}:coupon
cart:{tenant42:user17}:total
```

Các key trên cùng hash tag `tenant42:user17`, nên có cùng hash slot. Điều này cho phép một thao tác nhiều khóa xử lý toàn bộ dữ liệu của **một giỏ hàng**, trong phạm vi Cluster hỗ trợ.

### 3.1. Kiểm chứng bằng CLUSTER KEYSLOT

Trên Redis Cluster test có quyền sử dụng:

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'cart:{tenant42:user17}:items'
redis-cli -p 7000 CLUSTER KEYSLOT 'cart:{tenant42:user17}:coupon'
redis-cli -p 7000 CLUSTER KEYSLOT 'cart:{tenant42:user18}:items'
```

Hai dòng đầu phải trả **cùng số slot**; key user18 có tag khác nên không được giả định cùng slot. Không cần thuộc lòng CRC16 để lập trình: dùng `CLUSTER KEYSLOT` và test tên key thực tế.

### 3.2. Các cách đặt tên thường gây hiểu nhầm

| Key A | Key B | Có bảo đảm cùng slot? | Lý do |
| --- | --- | --- | --- |
| `order:{42}:state` | `order:{42}:history` | **Có** | Tag chung `42` |
| `order:42:state` | `order:42:history` | **Không** | Không có tag; hash toàn tên |
| `order:{42}:state` | `order:{43}:state` | **Không** | Tag khác |
| `order:{tenant42:42}:state` | `order:{tenant42:42}:items` | **Có** | Tag theo tenant + aggregate |
| `order:{}:state` | `order:{}:items` | **Không có bảo đảm từ tag rỗng** | Cặp `{}` không là hash tag hữu ích |
| `cart:{42}:x` | `stock:{42}:y` | **Có** | Chung tag, dù namespace khác |

**Lưu ý cú pháp:** Redis xử lý hash tag dựa trên vị trí ngoặc nhọn hợp lệ theo thuật toán slot của nó. Đừng phát minh chuỗi có nhiều cặp ngoặc lồng nhau hoặc tag rỗng rồi dựa vào cảm giác; dùng quy ước tên đơn giản và test bằng `CLUSTER KEYSLOT`.

### 3.3. Hash tag là quyết định kiến trúc

Hash tag không chỉ nhằm né `CROSSSLOT`. Nó quyết định nhóm key nào sẽ **cùng di chuyển** khi slot được migrate và có thể trở thành **điểm nóng** khi lưu lượng phân phối không đều.

Một tag `{all-customers}` cho tất cả đơn hàng có thể vô tình đẩy toàn bộ tải ghi về **một slot/primary**. Thường nên tag theo **đơn vị nghiệp vụ cần thao tác nguyên tử**, ví dụ một giỏ hàng, một đơn hàng, một SKU hoặc một tenant-partition.

## 4. Những lệnh nhiều khóa thường gặp trong Redis Cluster

| Nhóm | Ví dụ | Yêu cầu khi dùng như một lệnh nhiều khóa |
| --- | --- | --- |
| String | `MGET k1 k2`, `MSET k1 v1 k2 v2` | Các key phải cùng slot |
| Điều kiện ghi | `MSETNX k1 v1 k2 v2` | Cùng slot |
| Xóa/kiểm tra | `DEL k1 k2`, `UNLINK k1 k2`, `EXISTS k1 k2` | Cùng slot |
| Di chuyển/tái đặt tên | `RENAME old new`, `RENAMENX old new` | Key nguồn và đích cùng slot |
| Set | `SUNION k1 k2`, `SINTERSTORE dest k1 k2` | Tất cả key tham gia, gồm key đích, cùng slot |
| Sorted Set | `ZUNIONSTORE dest n k1 k2` | Tất cả key nguồn và đích cùng slot |
| Bitmap | `BITOP OR dest src1 src2` | Key đích và các nguồn cùng slot |
| List | `LMOVE source destination LEFT RIGHT` | Source và destination cùng slot |
| Streams | `XREAD STREAMS s1 s2 ...` | Những Stream keys được lệnh truy cập phải cùng slot |
| Script/Functions | `EVAL`, `EVALSHA`, `FCALL` với nhiều key | Tất cả key được khai báo và truy cập hợp lệ trong cùng slot |

Phạm vi cụ thể phụ thuộc **phiên bản Redis, key specifications của command và API client**. Với lệnh/module mới, không tự giả định được phép cross-slot chỉ vì tên lệnh khác bảng trên.

### 4.1. Key đích cũng là Redis key

```redis
SINTERSTORE intersect:{tenant42:group9} a:{tenant42:group9} b:{tenant42:group9}
```

Ba key dùng cùng tag nên có cùng slot. Nếu chỉ hai key nguồn cùng tag nhưng key đích ở slot khác, thao tác vẫn có thể `CROSSSLOT`.

### 4.2. Các thao tác nhiều key không tự động là transaction

Một lệnh `MSET` đơn có ngữ nghĩa nguyên tử của lệnh trong ranh giới node/slot; hai lệnh `SET` riêng lẻ không trở thành một lệnh nguyên tử chỉ vì chúng được gửi bằng pipeline.

```text
MSET k1 v1 k2 v2              -> một Redis command nhiều khóa
SET k1 v1; SET k2 v2          -> hai Redis command riêng
Pipeline(SET k1, SET k2)     -> tối ưu RTT, không tự tạo transaction
```

Đây là khác biệt quan trọng khi chọn cơ chế cho cập nhật số dư, tồn kho, reservation hoặc chuyển trạng thái đơn hàng.

## 5. CROSSSLOT là lỗi của hợp đồng dữ liệu, không đơn thuần lỗi route

Thử với hai tag khác nhau:

```bash
redis-cli -c -p 7000 MGET 'lab:cluster:{alpha}:a' 'lab:cluster:{beta}:b'
```

Trong Cluster, khi hai tên key được tính ra slot khác nhau, lệnh nhiều khóa như trên bị từ chối với `CROSSSLOT`. Tùy dữ liệu/lệnh, Redis có thể báo lỗi trước khi xem key có tồn tại hay không.

**Đừng sửa bằng cách thay hostname hoặc gửi lại lệnh từ primary khác.** Ngay cả hai slot hiện đang ở cùng primary, hợp đồng nhiều khóa vẫn không được bảo đảm. Hãy đổi **thiết kế key**, hoặc chia nghiệp vụ thành nhiều bước có chính sách nhất quán rõ ràng.

### 5.1. CROSSSLOT khác MOVED, ASK và TRYAGAIN

| Phản hồi | Ngữ nghĩa khái quát | Cách nghĩ |
| --- | --- | --- |
| `CROSSSLOT` | Một lệnh cần xử lý nhiều key không cùng slot | **Sửa tập key/hợp đồng**, không retry ở node khác |
| `MOVED slot host:port` | Node được hỏi không còn là owner của slot | Refresh topology/định tuyến tới owner |
| `ASK slot host:port` | Redirect tạm thời trong quá trình migration | Client xử lý ASK và `ASKING` trên kết nối đích đúng protocol |
| `TRYAGAIN` | Tình trạng tạm thời, thường liên quan slot migration/multi-key | Retry có giới hạn sau khi kiểm tra topology và ngữ nghĩa operation |
| `READONLY` | Lệnh ghi vào node đang ở vai trò read-only/replica | Chọn đúng primary và xử lý failover |

Không gộp mọi mã lỗi vào một nhánh `retryForever()`. `CROSSSLOT` do thiết kế key **không tự biến mất** khi mạng khỏe lại.

### 5.2. redis-cli -c làm được gì?

`redis-cli -c` bật chế độ theo dõi redirect cho các lệnh Cluster. Nó có thể giúp lệnh **một key** đi tới primary có slot tương ứng. Nó **không** biến `MGET` cross-slot thành một lệnh nguyên tử, không tạo transaction đa primary và không bảo đảm các request ở nhiều node cùng commit.

## 6. Cùng slot: ví dụ MGET, MSET và DEL hợp lệ

Giả sử một giỏ hàng cần lưu tổng tiền và mã coupon:

```bash
redis-cli -c -p 7000 MSET \
  'lab:cluster:{tenant42:cart7}:total' '170000' \
  'lab:cluster:{tenant42:cart7}:coupon' 'WELCOME'

redis-cli -c -p 7000 MGET \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon'
```

Hai key cùng tag `tenant42:cart7` nên cùng slot. Trên Redis Cluster đã cấu hình đúng và hoạt động ổn định, `MSET` có thể ghi cả hai key trong **một command** trên primary phụ trách slot đó.

Để dọn đúng dữ liệu lab:

```bash
redis-cli -c -p 7000 DEL \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon'
```

**Đừng thay các tag này thành cùng một tag cho mọi giỏ hàng** chỉ để có thể xóa mọi key lab bằng một lệnh. Nguyên tắc mỗi aggregate một slot giúp cân bằng workload tốt hơn.

## 7. Đổi mô hình dữ liệu để giảm số Redis key

Hash tag không phải cách duy nhất để xử lý nhiều thành phần cùng nghiệp vụ. Đôi khi **một Hash Redis** phù hợp hơn hai hoặc năm String keys:

```redis
HSET cart:{tenant42:cart7} total 170000 coupon WELCOME currency VND
HGETALL cart:{tenant42:cart7}
```

Lợi ích:

- Một Redis key và một hash slot.
- `HSET` có thể ghi nhiều field của một Hash trong một command.
- Dễ đặt TTL cho toàn bộ giỏ hàng bằng một expiration trên key.
- Ít metadata key hơn, có thể giảm số thao tác.

Đánh đổi:

- Không có TTL riêng cho từng field ở các phiên bản Redis không hỗ trợ field-level expiration; nếu cần field TTL, phải kiểm tra tính năng/phần mềm thực tế.
- Một Hash quá lớn hoặc quá nóng có thể làm thành phần dữ liệu trở thành điểm nghẽn.
- Các thao tác nhiều bước/phụ thuộc điều kiện vẫn cần lệnh thích hợp, `WATCH` hoặc Lua.

### 7.1. Chọn aggregate boundary trước khi chọn tag

Một đơn hàng, một giỏ hàng hoặc một tài khoản có thể là đơn vị tự nhiên cần bảo đảm thao tác cục bộ. Không nhất thiết gom cả hệ thống billing vào `{billing}`. Hãy hỏi: **“Những key nào thực sự phải được thay đổi atomically cùng nhau?”** rồi chọn cấu trúc và tag theo tập đó.

## 8. MULTI và EXEC trong Redis Cluster

Redis transaction `MULTI`/`EXEC` cho phép client xếp nhiều command rồi thực thi liên tiếp trên một Redis server mà không để command client khác xen vào giữa **giai đoạn thực thi transaction**.

```redis
MULTI
SET order:{tenant42:order7}:status PAID
HSET order:{tenant42:order7}:meta updatedBy checkout
EXEC
```

Khi các key liên quan cùng slot và client gửi transaction đến **đúng node primary** của slot đó bằng **cùng connection**, đây là mô hình transaction phù hợp trong Redis Cluster.

### 8.1. Hai điều kiện độc lập

1. **Same-slot:** tất cả Redis key mà transaction truy cập phải thỏa ràng buộc slot.
2. **Same-connection và đúng node:** `MULTI`, các command được queue và `EXEC` phải thuộc cùng phiên trên primary phù hợp.

Chỉ đạt điều kiện (1) chưa đủ nếu thư viện Java mượn ba connection khác nhau cho `MULTI`, `SET` và `EXEC`. Ngược lại, chỉ cùng connection cũng không giúp hai key khác slot trở thành transaction hợp lệ.

### 8.2. EXEC không có rollback kiểu SQL

Trong Redis transaction:

- Lệnh bị lỗi cú pháp hoặc lỗi khi xếp hàng có thể làm `EXEC` từ chối thực thi transaction.
- Một lệnh **lỗi runtime** khi `EXEC` đang thực thi có thể trả error reply tại vị trí của nó.
- Các lệnh hợp lệ khác trong `EXEC` có thể vẫn đã được áp dụng.

Ví dụ tình huống sai kiểu:

```redis
MULTI
SET cart:{tenant42:cart7}:state active
LPUSH cart:{tenant42:cart7}:state item
SET cart:{tenant42:cart7}:updated yes
EXEC
```

`SET` đầu tạo String, `LPUSH` lên String gặp `WRONGTYPE`, trong khi `SET` cuối vẫn có thể thành công. **Không được suy transaction tự undo mọi ghi vì một reply lỗi**.

### 8.3. MULTI trên nhiều slot là không phù hợp

```redis
MULTI
SET cart:{tenant42:cart7}:status paid
SET inventory:{tenant42:sku9}:reserved 1
EXEC
```

Hai tag khác nhau nên không bảo đảm cùng slot. Dù chúng tình cờ nằm trên cùng primary, Cluster không cho phép dựa vào đó để bảo đảm một transaction multi-slot thông thường. Cách đúng là thay đổi boundary hoặc thiết kế workflow đa bước.

## 9. WATCH: optimistic locking trong một phạm vi slot

`WATCH` giúp Redis thực hiện **optimistic concurrency control**: client theo dõi một số key, đọc trạng thái, xếp các lệnh trong `MULTI`, rồi `EXEC`. Nếu key bị thay đổi theo điều kiện mà Redis theo dõi trước `EXEC`, transaction có thể bị hủy (kết quả null/abort) thay vì ghi dựa trên dữ liệu đã cũ.

Ví dụ ý tưởng giữ hàng khi tồn kho còn đủ:

```text
WATCH stock:{tenant42:sku9} reservation:{tenant42:sku9}:req1
GET stock:{tenant42:sku9}
EXISTS reservation:{tenant42:sku9}:req1

if stock >= quantity and reservation does not exist:
    MULTI
    DECRBY stock:{tenant42:sku9} quantity
    SET reservation:{tenant42:sku9}:req1 accepted EX 600
    EXEC
else:
    UNWATCH
```

Đây là **pseudocode quy trình**, không phải khối Redis CLI có thể gõ nguyên văn. Ứng dụng kiểm tra `stock` trước `MULTI`; chỉ enqueue các lệnh khi điều kiện thỏa. Các key đều dùng tag `tenant42:sku9`.

### 9.1. Những yêu cầu khi dùng WATCH

1. `WATCH`, lệnh đọc, `MULTI` và `EXEC` nằm trên **cùng client connection**.
2. Tất cả key liên quan thuộc **cùng slot** và được gửi đến primary sở hữu slot.
3. Kiểm tra phản hồi `EXEC`: bị abort do thay đổi đồng thời **không** tương đương lỗi mạng.
4. Đặt giới hạn số lần thử và backoff/jitter khi nhiều worker tranh chấp.
5. Nếu transaction đã chạy rồi reply bị mất, retry phải có **idempotency**, không chỉ dựa vào WATCH.

### 9.2. WATCH không khóa tài nguyên vô thời hạn

WATCH không đặt một mutex phân tán mà các worker khác không thể đi qua. Nó theo dõi thay đổi để quyết định `EXEC` có thể áp dụng hay không. Trong workload có contention cao, nhiều attempt có thể bị hủy, làm tăng CPU/RTT và độ trễ.

### 9.3. Thời hạn và eviction cũng ảnh hưởng theo dõi

Key có thể thay đổi do lệnh từ client khác, expiration hoặc eviction. Hành vi WATCH đối với key hết hạn có chi tiết phụ thuộc phiên bản; trong các Redis hiện đại, expiration/eviction có thể làm transaction bị abort. Không giả định “chỉ một lệnh SET từ client khác” mới làm WATCH thất bại.

## 10. WATCH hay Lua: chọn theo số round-trip và mức cạnh tranh

| Tiêu chí | `WATCH` + `MULTI/EXEC` | Lua `EVAL`/`FCALL` |
| --- | --- | --- |
| Quyết định logic | Chủ yếu ở client | Chạy trên Redis server |
| Đọc để quyết định | Client cần nhận reply trước khi enqueue | Logic nằm trong script |
| Contention | `EXEC` có thể abort và retry | Các lệnh Redis trong script không bị command khác chen giữa |
| Round-trip | Thường nhiều lượt | Thường một request script/function |
| Same-slot | Bắt buộc khi nhiều key trong Cluster | Bắt buộc đối với key truy cập |
| Lỗi runtime | Không rollback tổng quát | Không rollback tổng quát |
| Code management | Logic trong Java | Logic Lua/Redis Functions có version |
| Hợp khi | Luồng đơn giản, tranh chấp không cao | Check-and-update ngắn, tần suất cao, cần xử lý nguyên tử |

Không chọn Lua chỉ để “né CROSSSLOT”. Lua cũng bị ràng buộc bởi phạm vi node/slot trong Redis Cluster; nó **không** tạo ra một RPC xuyên ba primary với commit nguyên tử.

## 11. Lua EVAL: phân biệt KEYS, ARGV và numkeys

Cú pháp:

```text
EVAL script numkeys key [key ...] arg [arg ...]
EVALSHA sha1 numkeys key [key ...] arg [arg ...]
```

Redis đưa các tên key được khai báo vào bảng Lua `KEYS`, còn đối số thông thường vào `ARGV`. Lua đánh chỉ số từ **1**.

Ví dụ:

```bash
redis-cli -c -p 7000 EVAL \
  "return {KEYS[1], KEYS[2], ARGV[1], #KEYS, #ARGV}" \
  2 \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req1' \
  3
```

Trong Lua:

```text
KEYS[1] = "stock:{tenant42:sku9}"
KEYS[2] = "reservation:{tenant42:sku9}:req1"
ARGV[1] = "3"
#KEYS = 2
#ARGV = 1
```

`numkeys` là `2`, vì chỉ hai Redis key được khai báo. `3` là **giá trị quantity**, không phải tên key. Nếu khai báo sai `numkeys`, Redis có thể coi một tên key là `ARGV` và mất thông tin định tuyến.

### 11.1. Mọi Redis key truy cập phải được khai báo tường minh

Theo hợp đồng scripting của Redis, mọi tên key mà Lua script/Function truy cập phải được đưa vào **phần key arguments** trước khi thực thi. Không tạo tên Redis key tự động trong Lua từ ID, tên key khác hoặc dữ liệu đọc được.

**Đúng:**

```lua
local stockKey = KEYS[1]
local reservationKey = KEYS[2]
local amount = tonumber(ARGV[1])

if not amount or amount <= 0 then
    return redis.error_reply('ERR amount invalid')
end
return redis.call('GET', stockKey)
```

**Sai về quy tắc khai báo key:**

```lua
-- KHÔNG NÊN: tên key do script tự dựng từ ARGV.
local stockKey = 'stock:' .. ARGV[1]
return redis.call('GET', stockKey)
```

**Cũng sai:**

```lua
-- KHÔNG NÊN: đọc dữ liệu Redis rồi dùng làm tên key chưa khai báo.
local otherKey = redis.call('GET', KEYS[1])
return redis.call('GET', otherKey)
```

Trên standalone một vài cách có thể tình cờ chạy; trên Cluster chúng vi phạm thiết kế key declaration và có thể gặp lỗi truy cập key không cục bộ/không được phép.

### 11.2. Hash field, member và số lượng nằm trong ARGV

```lua
-- KEYS[1] là Redis Hash key.
-- ARGV[1] là Hash field, ARGV[2] là value.
return redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
```

Tên field `status` của Hash **không phải Redis key độc lập**. Tương tự, member Set/Sorted Set, số lượng, TTL, mã nghiệp vụ và payload thường là `ARGV`.

## 12. Ràng buộc Lua/Functions trong Redis Cluster

Mỗi script/function cần chạy trên một Redis node cụ thể, nên khi nhiều key tham gia:

- Key phải được khai báo và phân định rõ số lượng.
- Những key được truy cập phải thỏa ràng buộc **cùng slot**.
- Client cần định tuyến lời gọi tới đúng primary sở hữu slot.
- Không được kỳ vọng script có thể gọi `GET` của một primary khác bên trong Redis.
- Trong quá trình migration, một script/multi-key command có thể phải retry sau lỗi tạm thời **khi điều kiện an toàn cho phép**, hoặc được từ chối do key chưa có mặt trên cùng node đang xử lý.

### 12.1. Script không biến hai slot thành một transaction

```text
KEYS[1] = stock:{tenant42:sku9}
KEYS[2] = wallet:{tenant42:user7}
```

Hai tag khác nhau; ứng dụng không nên cố gửi hai key đó vào một `EVAL` để đồng thời trừ tồn kho và trừ tiền. Nếu slot khác nhau, Cluster từ chối lời gọi theo ràng buộc multi-key/script.

Nếu nghiệp vụ cần hai thao tác riêng, hãy thiết kế một workflow **đa bước**, có transaction trong nguồn sự thật, idempotency và compensation khi phù hợp; xem mục 18.

### 12.2. EVALSHA không thay đổi ràng buộc

`EVALSHA` dùng mã định danh SHA của script đã được Redis cache, nhưng vẫn nhận `numkeys`, danh sách key và args như `EVAL`. Nếu node đích không có script, client có thể gặp `NOSCRIPT` và cần nạp/chạy lại mã theo chính sách thư viện.

Trong Cluster, **script cache có thể khác nhau giữa node**. Redis failover, restart hoặc cache eviction có thể làm một SHA chưa có trên primary mới. `EVALSHA` không có lợi thế đặc biệt nào cho lệnh nhiều key khác slot.

## 13. Ví dụ Lua nguyên tử: giữ tồn kho theo SKU

Bài toán: một worker chỉ được giữ `quantity` đơn vị khi stock còn đủ; retry cùng `requestId` không được trừ stock lần nữa. Để các key cùng slot, định nghĩa:

```text
KEYS[1] = stock:{tenant42:sku9}
KEYS[2] = reservation:{tenant42:sku9}:req123
ARGV[1] = quantity
ARGV[2] = requestId
ARGV[3] = reservationTtlSeconds
```

Hai key khác namespace nhưng cùng tag `tenant42:sku9`, vì thao tác cần nguyên tử **theo SKU**, không phải toàn tenant.

### 13.1. Script minh họa đầy đủ

```lua
-- KEYS[1]  stock:{tenant42:sku9}
-- KEYS[2]  reservation:{tenant42:sku9}:req123
-- ARGV[1]  positive quantity as string
-- ARGV[2]  requestId
-- ARGV[3]  TTL seconds
if #KEYS ~= 2 or #ARGV ~= 3 then
    return redis.error_reply('ERR expected 2 keys and 3 args')
end
if KEYS[1] == KEYS[2] then
    return redis.error_reply('ERR key roles must be different')
end

local quantity = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
local requestId = ARGV[2]

if not quantity or quantity < 1 or
   quantity ~= math.floor(quantity) or quantity > 100000 then
    return redis.error_reply('ERR invalid quantity')
end
if not ttl or ttl < 1 or ttl > 86400 or
   ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid TTL')
end
if requestId == nil or requestId == '' then
    return redis.error_reply('ERR requestId required')
end

local expectedMarker = requestId .. ':' .. ARGV[1]
local existing = redis.call('GET', KEYS[2])
if existing then
    if existing == expectedMarker then
        return 2 -- already applied, do not decrement again
    end
    return redis.error_reply('ERR request key conflicts')
end

local rawStock = redis.call('GET', KEYS[1])
if not rawStock then
    return -1 -- key absent
end

local stock = tonumber(rawStock)
if not stock or stock < 0 or stock ~= math.floor(stock) or
   stock > 9007199254740991 then
    return redis.error_reply('ERR invalid stock')
end
if stock < quantity then
    return 0 -- insufficient inventory
end

redis.call('DECRBY', KEYS[1], quantity)
redis.call('SET', KEYS[2], expectedMarker, 'EX', ttl)
return 1
```

Quy ước:

| Reply | Ý nghĩa |
| ---: | --- |
| `1` | Đã trừ stock, tạo marker mới |
| `2` | Marker yêu cầu này đã có; không trừ lại |
| `0` | Không đủ stock |
| `-1` | Stock key chưa có |
| Error reply | Invalid input, conflicting request, sai kiểu, permission hoặc lỗi Redis |

### 13.2. Tại sao script giúp ích?

Redis thực thi các Redis command bên trong script mà không cho client khác chen vào giữa, nên hai request cùng reservation key không thể cùng vượt qua kiểm tra `GET` khi chạy tuần tự trên cùng primary.

Nhưng script **không tạo rollback SQL**: nếu `DECRBY` đã thành công mà `SET` marker thất bại ở runtime (ví dụ lỗi tài nguyên hoặc quyền), phần trừ stock có thể đã được áp dụng. Vì thế production cần kiểm tra ACL, memory, kiểu key và thiết kế recovery/idempotency nghiêm túc hơn.

### 13.3. Ràng buộc chống trùng có giới hạn

- Khi marker hết TTL, retry trễ của request cũ có thể trừ kho lần nữa.
- Phải xác thực `tenant`, `sku` và `requestId` từ context backend, không cho HTTP client tùy ý chỉ định key của tenant khác.
- Marker chỉ lưu `requestId:quantity` để minh họa; production có thể cần request hash, trạng thái hoàn tất và kết quả trước đó.
- Số nguyên lớn không nên được tính bằng Lua number ngoài phạm vi chính xác; hãy kiểm tra type/range.
- Redis replication vẫn bất đồng bộ: script nguyên tử không bảo đảm write tồn tại qua mọi failover.
- Nếu đơn hàng có DB/queue khác, cần source of truth và đối soát ngoài Redis.

## 14. Chạy script trong lab mà không sửa thêm file của module

Trên Redis Cluster thử nghiệm, khởi tạo:

```bash
redis-cli -c -p 7000 DEL \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req123'

redis-cli -c -p 7000 SET 'stock:{tenant42:sku9}' 10
```

Với script dài ở mục 13, người học có thể lưu nội dung thành `reserve-stock.lua` **trong thư mục lab của chính mình**, rồi gọi:

```bash
redis-cli -c -p 7000 --eval reserve-stock.lua \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req123' \
  , 3 req123 3600
```

Trong cú pháp `redis-cli --eval`, các tham số trước dấu phẩy `,` là **KEYS**, sau dấu phẩy là **ARGV**. File Lua là thành phần lab do người học tạo khi thực hành; **không cần tạo file bổ sung vào workspace đang biên soạn**.

Thử gọi lặp lại **cùng reservation key**:

```text
Lần 1 -> 1, stock 10 -> 7
Lần 2 -> 2, stock vẫn 7
Nếu yêu cầu quantity 8 sau khi marker lab được xóa có chủ đích -> 0
```

Đây là kết quả kỳ vọng khi lab sạch, Redis khỏe và script được nạp đúng. Không xóa marker để “sửa” nghiệp vụ đang chạy trong production.

### 14.1. Đối chứng CROSSSLOT

Thử thay reservation key bằng:

```text
reservation:{tenant42:sku10}:req123
```

Khi slot này khác slot `stock:{tenant42:sku9}`, Redis Cluster không thể bảo đảm script multi-key cùng slot. Kiểm tra slot bằng `CLUSTER KEYSLOT` và quan sát lỗi từ Cluster thay vì sửa code Lua theo hướng tự nối lại tên key.

## 15. Redis Functions: quy tắc không thay đổi

Redis Functions hỗ trợ triển khai Lua code như hàm được đăng ký trên server (Redis 7.0+). Client gọi:

```text
FCALL function numkeys [key ...] [arg ...]
FCALL_RO function numkeys [key ...] [arg ...]
```

Trong handler Lua được tạo bằng `redis.register_function`, các tham số thường là **`keys`** và **`args`**:

```lua
#!lua name=inventorylib

redis.register_function('stock_read', function(keys, args)
    if #keys ~= 1 or #args ~= 0 then
        return redis.error_reply('ERR expected one key')
    end
    return redis.call('GET', keys[1])
end)
```

Sau khi thư viện thực sự được nạp bằng quy trình `FUNCTION LOAD` phù hợp, có thể gọi:

```text
FCALL stock_read 1 stock:{tenant42:sku9}
```

Function ở trên dùng `FCALL` thông thường; không tự gắn `FCALL_RO` trừ khi function được khai báo flags/read-only đúng yêu cầu của Redis Functions và client/protocol hỗ trợ.

### 15.1. Functions không vượt qua hash slot

`FCALL` vẫn yêu cầu khai báo `numkeys`, vẫn phải dùng keys đúng hợp đồng, và vẫn không được tự truy cập key nằm trên primary khác trong một function. Lưu function trên server **không tự tạo giao dịch phân tán**.

### 15.2. Function availability và failover

Library/function có vòng đời triển khai và cơ chế lưu/nhân bản khác script cache, nhưng ứng dụng vẫn phải kiểm thử phiên bản, ACL, failover và trạng thái nạp thư viện. Nếu client nhận lỗi function không tồn tại, đừng tự xem đó là `CROSSSLOT` hoặc tự phát lệnh ghi thêm lần nữa.

## 16. Pipelining nhiều key trên Cluster: tối ưu RTT, không phải atomicity

Một client Cluster-aware có thể chia các command độc lập để gửi đến nhiều primary:

```text
SET user:{tenant42:user7}:active true  -> Primary A
SET user:{tenant42:user8}:active true  -> Primary B
SET user:{tenant42:user9}:active true  -> Primary C
```

Đây là ba lệnh đơn key hợp lệ, có thể được thực thi trên ba node theo topology. Nếu client pipeline/multiplex chúng:

- Kết quả có thể hoàn tất ở các thời điểm khác nhau.
- Một node có thể thành công trong khi node khác timeout.
- Không có transaction/rollback bao quanh cả ba.
- Một command chưa có reply **không chắc là chưa được thực thi**.

Đừng thay `MSET` cross-slot bằng ba `SET` rồi tuyên bố vẫn có ngữ nghĩa `MSET` nguyên tử. Bạn đã đổi bài toán thành **batch ghi độc lập**, cần chính sách partial failure.

### 16.1. Khi nào chia nhỏ là hợp lý?

Với cache/precomputation có thể rebuild, chia `MGET` thành các `GET` theo node có thể chấp nhận được. Nhưng nếu kết quả nhiều key phải là **một snapshot nhất quán**, chia command có thể đọc các mốc thời gian khác nhau và không đáp ứng yêu cầu.

### 16.2. Batch size và backpressure

Trên nhiều primary, tăng batch quá lớn làm tăng in-flight commands, memory client/output buffers và phạm vi UNKNOWN khi mất kết nối. Cần giới hạn số request/byte theo node, đo latency p95/p99 và phân loại lỗi từng command.

## 17. Java Spring Data Redis: chạy script với key được đặt cùng slot

Spring Data Redis hỗ trợ script qua `StringRedisTemplate` và `DefaultRedisScript`. Ví dụ dưới đây minh họa một script **hai key cùng tag**. Không dùng `RedisTemplate` để tự tạo transaction đa slot.

```java
import java.util.List;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class ClusterInventoryService {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> reserve;

    public ClusterInventoryService(StringRedisTemplate redis) {
        this.redis = redis;
        this.reserve = new DefaultRedisScript<>();
        this.reserve.setResultType(Long.class);
        this.reserve.setScriptText(
            "if #KEYS ~= 2 or #ARGV ~= 2 then " +
            "return redis.error_reply('ERR bad arguments') end; " +
            "local q = tonumber(ARGV[1]); " +
            "if not q or q < 1 or q ~= math.floor(q) " +
            "or q > 100000 then " +
            "return redis.error_reply('ERR invalid quantity') end; " +
            "if redis.call('EXISTS', KEYS[2]) == 1 then return 2 end; " +
            "local stock = tonumber(redis.call('GET', KEYS[1]) or '0'); " +
            "if not stock or stock < q then return 0 end; " +
            "redis.call('DECRBY', KEYS[1], q); " +
            "redis.call('SET', KEYS[2], ARGV[2], 'EX', 600); " +
            "return 1"
        );
    }

    public long reserve(String tenant, String sku, String requestId,
                        long quantity) {
        if (quantity <= 0 || quantity > 100_000) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        // tenant, sku, requestId phải được kiểm tra từ auth context.
        String tag = tenant + ":" + sku;
        String stockKey = "stock:{" + tag + "}";
        String reservationKey =
            "reservation:{" + tag + "}:" + requestId;

        Long outcome = redis.execute(
            reserve,
            List.of(stockKey, reservationKey), // KEYS[1], KEYS[2]
            Long.toString(quantity),          // ARGV[1]
            requestId                         // ARGV[2]
        );
        if (outcome == null) {
            throw new IllegalStateException("Unknown script result");
        }
        return outcome;
    }
}
```

**Giới hạn quan trọng của mẫu Java:**

- Đây là ví dụ tập trung vào `KEYS/ARGV`, không phải logic giữ hàng đầy đủ như script ở mục 13.
- Spring Data Redis/Lettuce cần được cấu hình **Cluster-aware**, định tuyến đúng owner slot và sử dụng serializer phù hợp.
- Hai key cùng tag theo thiết kế, nhưng **không** được tin input `tenant`/`sku`/`requestId` lấy trực tiếp từ HTTP; cần validate ký tự, giới hạn độ dài và quyền tenant.
- Script này giảm stock rồi tạo marker; lỗi runtime xảy ra sau khi giảm có thể để lại cập nhật một phần. Production cần xem xét bảo đảm lỗi và reconciliation.
- Marker TTL 600 giây chỉ chống trùng trong một cửa sổ; request retry sau TTL có thể áp dụng lần nữa.
- Client mất reply có **UNKNOWN outcome**, không được retry mù nếu không bảo đảm idempotency.
- API và cách xử lý script/connection khi có failover tùy phiên bản Spring Data Redis/Lettuce; integration test là bắt buộc.

### 17.1. Vì sao List.of(keys) quan trọng?

`redis.execute(script, List.of(stockKey, reservationKey), args...)` giúp Redis script executor nhận đúng hai **Redis keys**. Nếu truyền `reservationKey` như một phần `ARGV`, script vẫn có thể gọi `GET` động theo chuỗi đó nhưng **không đúng hợp đồng key declaration**, nhất là khi định tuyến trong Cluster.

### 17.2. Key prefix và serializer

`StringRedisTemplate` thường dùng serializer chuỗi phù hợp với ví dụ. Nếu hệ thống sử dụng `RedisTemplate<Object,Object>` và JDK serialization mặc định, bytes tên key thực tế có thể **không giống chuỗi dự kiến**, dẫn tới hash slot khác hoặc key không tìm thấy.

Hãy kiểm tra serializer cho **key names** và mô tả cụ thể format trong API contract. Hash tag hoạt động trên **byte sequence được Redis nhận**, không trên đối tượng Java trước serialization.

## 18. Java giao dịch: bảo toàn connection và routing

Với `WATCH`/`MULTI`/`EXEC`, một quy trình đúng cần:

```text
1. Tính tag và hai/tất cả key thuộc một slot.
2. Xác định primary hiện sở hữu slot.
3. Mở hoặc mượn một connection gắn với primary đó.
4. WATCH các key liên quan (nếu cần optimistic locking).
5. GET/đọc các điều kiện trên cùng session.
6. MULTI -> queue lệnh -> EXEC trên chính connection.
7. Kiểm tra EXEC replies, aborted transaction và partial runtime errors.
8. Release connection khi hết transaction.
```

Trong Spring Data Redis có các abstraction như `SessionCallback` để chạy nhiều Redis operations trong một session. Tuy nhiên **một session không tự chứng minh mọi lệnh cùng slot hay được route đúng node trong Cluster**. Kiểm tra driver/version, connection pooling, cách pin node và khả năng hỗ trợ transaction trên Cluster thực tế.

### 18.1. Không thực hiện hai template calls độc lập rồi nghĩ chúng cùng session

```java
// Pseudocode: CHƯA ĐỦ BẢO ĐẢM TRANSACTION/CONNECTION AFFINITY.
redisTemplate.opsForValue().get(stockKey);
redisTemplate.opsForValue().set(reservationKey, "ok");
```

Hai lời gọi trên có thể dùng connection khác nhau, không có `WATCH` và không bảo đảm nguyên tử. Nếu cần “check-then-act”, ưu tiên một Redis command nguyên tử hoặc script ngắn trong một slot thay vì ghép các lệnh độc lập.

### 18.2. WATCH retry cần backoff

Nếu `EXEC` bị abort vì key đã thay đổi, client có thể đọc lại và thử transaction mới, nhưng phải đặt giới hạn retry và backoff, đặc biệt khi hàng nghìn request cùng tranh một key nóng. Nếu mất reply của `EXEC`, trạng thái có thể **UNKNOWN**, khác với reply abort rõ ràng; cách phục hồi phải khác nhau.

## 19. Không có distributed transaction cross-slot chỉ bằng Redis commands

Giả sử transfer số dư giữa hai tài khoản có tag khác nhau:

```text
wallet:{tenant42:user7}:balance -> slot A
wallet:{tenant42:user8}:balance -> slot B
```

Yêu cầu “trừ người gửi và cộng người nhận **cùng lúc hoặc không làm gì**” không được đáp ứng bằng một `MULTI`, `MSET` hay Lua script chạy trên một Redis primary nếu các key nằm ở hai slot khác nhau.

### 19.1. Những lựa chọn kiến trúc

| Phương án | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| Đưa hai key vào cùng slot | Ít giao dịch chéo, aggregate nhỏ và hợp lý | Hot slot, giảm phân tán |
| Một Redis Hash/aggregate duy nhất | Những field có lifecycle chung | Hot key, cạnh tranh cao |
| Chia thành hai bước có idempotency | Có thể chấp nhận eventual consistency | Cần compensation/reconciliation |
| **Saga** với trạng thái operation | Nghiệp vụ dài, nhiều tài nguyên/shard | Phức tạp, không tự atomic |
| **Transactional outbox/inbox** | Cần phối hợp Redis với DB/event broker | Phải có DB/broker nguồn sự thật |
| DB có transaction phù hợp | Số dư/đơn hàng cần ràng buộc mạnh | Chi phí/latency khác Redis |

### 19.2. Mẫu chuyển tiền tránh nhân đôi

**Không làm:**

```text
DECRBY wallet:A 100
INCRBY wallet:B 100
Nếu request 2 lỗi, retry cả hai từ đầu.
```

Nếu bước đầu đã thành công, việc retry trừ lần hai có thể tạo double debit. Một workflow chặt chẽ hơn cần:

1. Mỗi transfer có `transferId` duy nhất.
2. Nguồn transaction chính ghi trạng thái `PENDING`/`COMMITTED`/`COMPENSATING`.
3. Các tác động trên từng shard dùng operation idempotency riêng.
4. Có cơ chế retry có giới hạn và theo dõi trạng thái không chắc chắn.
5. Nếu bước B thất bại, phải có chính sách bù hoặc đưa vào hàng chờ xử lý thủ công theo nghiệp vụ.
6. Đối chiếu tổng số dư và log các bước.

Đây là **quy trình phân tán**, không thể gọi là transaction nguyên tử của Redis Cluster.

## 20. Khi resharding: slot owner đổi, dữ liệu có thể đang di chuyển

Redis Cluster cho phép migrate các slot giữa primary để rebalance. Trong giai đoạn này:

- Client có thể nhận `MOVED` và cần cập nhật slot map.
- Một số request có thể nhận `ASK` và cần thực hiện chuyển hướng tạm thời phù hợp.
- Một lệnh nhiều key **cùng slot** vẫn có thể gặp `TRYAGAIN` trong khoảng di chuyển, nhất là khi các key của lệnh chưa cùng hiện diện ở node đang xử lý.
- Transaction/script đang phụ thuộc một nhóm key cần được retry hoặc từ chối an toàn, không thể giả định luôn hoạt động xuyên mọi thời điểm migration.

```mermaid
flowchart TD
    C["Cluster-aware client gửi lệnh"] --> N["Node được chọn theo slot map"]
    N --> D{"Phản hồi"}
    D -->|"Kết quả bình thường"| OK["Xử lý thành công/lỗi từng command"]
    D -->|"MOVED"| M["Refresh topology và route tới owner"]
    D -->|"ASK"| A["Định tuyến tạm + ASKING trên kết nối đích"]
    D -->|"TRYAGAIN"| T["Backoff, xét an toàn retry"]
    D -->|"CROSSSLOT"| X["Sửa thiết kế key; không phải transient"]
```

### 20.1. Không tự thực hiện ASKING sai chỗ

Trong migration, `ASK` yêu cầu client gửi `ASKING` trên **đúng connection đến node đích** trước command tương ứng. Thông thường hãy giao việc này cho Redis Cluster-aware client đã kiểm thử, không tự tạo các kết nối ứng dụng song song làm mất thứ tự.

### 20.2. Retry sau redirect không đồng nghĩa retry sau timeout

Nếu nhận được một redirect rõ ràng từ server, client có dữ liệu về điểm đến cần xử lý. Nếu **mất kết nối sau khi gửi một lệnh ghi** mà không nhận reply, outcome có thể không rõ. Không được mặc định cùng chính sách retry cho hai loại tình huống.

### 20.3. Resharding không phải lý do nới ràng buộc

Khi cùng slot nhưng thao tác tạm không thực hiện được vì migration, giải pháp là **quản lý topology và retry an toàn**, không tạo key động hoặc chuyển một số key sang slot khác để “né” lỗi.

## 21. Replication, failover và durability khác atomicity

Một script hoặc transaction được thực thi nguyên tử trên primary không có nghĩa bản ghi đã được đồng bộ tới mọi replica hoặc fsync vào AOF.

```text
Java -> EVAL/EXEC tại Primary A -> reply OK
        Primary A -> Replicas (replication bất đồng bộ)
        [failover có thể xảy ra trước khi bản sao bắt kịp]
```

Hai câu hỏi phải tách:

1. **Atomicity:** những thay đổi liên quan trong một slot có bị client khác chen vào giữa hay không?
2. **Durability/availability:** các thay đổi đó có tồn tại ở primary được phục vụ sau crash/failover hay không?

`WAIT` có thể chờ replica ACK offset của các ghi trước đó trên **cùng connection/primary**; `WAITAOF` (ở phiên bản hỗ trợ) có thể chờ các mốc fsync. Tuy nhiên không lệnh nào biến Cluster replication thành distributed consensus bảo đảm zero data loss trong mọi tình huống.

### 21.1. WAIT trên node khác không xác nhận write trước

Với Redis Cluster nhiều primary, `WAIT` trên primary B **không** xác nhận script đã chạy trên primary A. Nếu client Java gửi `EVAL` ở A rồi `WAIT` ở connection khác qua B, kết quả không đủ căn cứ.

### 21.2. Đọc replica có thể thấy dữ liệu cũ

Sau một ghi nguyên tử trên primary, replica đọc có thể còn lag. Nếu ứng dụng yêu cầu read-your-write nghiêm ngặt, cân nhắc đọc primary hoặc giải pháp consistency phù hợp thay vì chọn một replica bất kỳ.

## 22. Lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `CROSSSLOT` | Các key của một command/transaction/script không cùng slot | Kiểm tra toàn bộ key, thiết kế hash tag/aggregate |
| `MOVED` | Slot owner thay đổi hoặc client slot map cũ | Refresh topology; route tới primary mới |
| `ASK` | Redirect tạm trong migration | Driver phải xử lý ASK/ASKING đúng connection |
| `TRYAGAIN` | Trạng thái tạm khi migration/slot chưa ổn | Backoff và retry có điều kiện |
| `READONLY` | Ghi vào replica/old primary đã đổi role | Refresh topology, phân loại outcome |
| `NOSCRIPT` | Script SHA chưa có ở node mới | Nạp script/fallback EVAL an toàn |
| `WRONGTYPE` | Kiểu key không khớp command | Kiểm tra schema/namespace; không retry mù |
| `EXECABORT` | Lệnh queue trong MULTI đã có lỗi | Sửa lỗi/command; phân biệt với runtime |
| `EXEC` trả null | WATCH phát hiện key thay đổi | Re-read và retry có giới hạn |
| `NOPERM` | ACL command/key không cho phép | Sửa permission tối thiểu theo auth |
| `ERR attempted to access a non local key` | Lua truy cập key chưa khai báo/không local | Rà KEYS/ARGV và hash slots |
| Client mất reply ghi | Timeout/mất connection/driver replay | Phân loại **UNKNOWN** và reconcile |
| MSET hoạt động standalone nhưng fail Cluster | Key names trước đây chưa có hash tag | Thiết kế lại aggregate, migrate có kế hoạch |
| Thao tác đột ngột chậm | Hot slot, reshard, network, large Lua | Đo latency/node/slot, giảm contention |

### 22.1. Quy trình kiểm tra nhanh CROSSSLOT

1. Liệt kê **tất cả Redis key** mà command truy cập, kể cả destination của `BITOP`, `SINTERSTORE` hoặc key marker trong script.
2. Kiểm tra bytes/serializer của tên key thực nhận từ Java.
3. Dùng `CLUSTER KEYSLOT` cho từng key.
4. Nếu slot khác, quyết định aggregate boundary/thiết kế lại key.
5. Nếu slot giống nhưng vẫn lỗi, kiểm tra key được script tự tạo động, kết nối sai node, migration hoặc client API.
6. Chỉ sau khi sửa và xác minh mới chạy lại lệnh có tác động; đừng xóa dữ liệu production để thử bừa.

## 23. Performance và bảo mật khi gom key cùng slot

Việc dùng hash tag để cho phép transaction không miễn phí.

### 23.1. Hot slot và hot primary

Nếu mọi đơn hàng dùng tag `{tenant42}`, một tenant rất lớn có thể dồn hàng triệu thao tác vào cùng slot. Dù Cluster có mười primary, slot đó chỉ do **một primary** xử lý tại một thời điểm.

Các chỉ số cần quan sát:

- Throughput và latency theo primary.
- Top keys/hot keys theo workload (dùng phương thức đo được phép).
- Số transaction abort vì WATCH contention.
- Thời gian Lua/Functions và số command mỗi call.
- `MOVED`/`ASK`/`TRYAGAIN` trong migration.
- Replication lag, CPU/network/output buffers.

Không băm tất cả key thành một slot chỉ để “mọi lệnh đều MGET được”.

### 23.2. ACL và tenant isolation

Hash tag `{tenant42:order7}` **không phải cơ chế bảo mật**. Một client được phép tạo key với tag của tenant khác có thể truy cập dữ liệu nếu ACL/backend không chặn.

Thực hành:

1. Tenant lấy từ context xác thực, không tin vào chuỗi client tự khai báo.
2. Chuẩn hóa và giới hạn ký tự `tenantId`/`aggregateId` để tránh namespace confusion.
3. Dùng ACL key patterns phù hợp, nguyên tắc quyền tối thiểu.
4. Tránh đưa email, số điện thoại hoặc token trực tiếp vào tên key.
5. Hạn chế script/function tùy ý do user nhập.
6. Không log nguyên payload nhạy cảm khi debug `CROSSSLOT`.

### 23.3. Tránh Lua chạy lâu

Lua chạy trên Redis server và có thể làm node bị chặn trong thời gian thực thi. Không dùng script quét `KEYS *`, vòng lặp cực lớn hoặc tìm key động. Redis Cluster càng cần giữ script ngắn vì một hot shard chậm sẽ ảnh hưởng mọi key trên shard đó.

## 24. Lab thực hành Redis Cluster an toàn

Các bài tập giả định một **Redis Cluster thử nghiệm** có ít nhất hai primary, có client được phép dùng `CLUSTER KEYSLOT` và các lệnh dữ liệu. Port `7000` chỉ minh họa. **Không thay đổi phân bổ slot hoặc failover node production để thử bài.**

### Bài A — Tính slot

```bash
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cluster:{tenant42:cart7}:total'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cluster:{tenant42:cart7}:coupon'
redis-cli -p 7000 CLUSTER KEYSLOT 'lab:cluster:{tenant42:cart8}:total'
```

Hai dòng đầu phải trùng slot. Giải thích vì sao tên key thứ ba thuộc một aggregate khác.

### Bài B — Quan sát CROSSSLOT

```bash
redis-cli -c -p 7000 MGET \
  'lab:cluster:{alpha}:a' \
  'lab:cluster:{beta}:b'
```

Xác minh hai slot khác nhau rồi quan sát phản hồi. Không cố sửa bằng cách chọn random primary khác.

### Bài C — Sửa key để MSET chạy được

```bash
redis-cli -c -p 7000 MSET \
  'lab:cluster:{tenant42:cart7}:total' 170000 \
  'lab:cluster:{tenant42:cart7}:coupon' WELCOME

redis-cli -c -p 7000 MGET \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon'
```

Giải thích điều gì **được bảo đảm bởi một MSET command**, và điều gì không được bảo đảm qua replication/failover.

### Bài D — Source và destination key

Thử một phép hợp Set:

```bash
redis-cli -c -p 7000 SADD 'lab:cluster:{g1}:setA' apple banana
redis-cli -c -p 7000 SADD 'lab:cluster:{g1}:setB' banana cherry
redis-cli -c -p 7000 SINTERSTORE \
  'lab:cluster:{g1}:intersection' \
  'lab:cluster:{g1}:setA' \
  'lab:cluster:{g1}:setB'
```

Đổi destination thành `lab:cluster:{g2}:intersection` rồi phân tích vì sao key đích cũng phải cùng slot.

### Bài E — Transaction trên một node

Xác định slot và primary sở hữu slot `tenant42:cart7`, mở **một phiên redis-cli trực tiếp đến primary đó**:

```redis
MULTI
SET lab:cluster:{tenant42:cart7}:status ready
HSET lab:cluster:{tenant42:cart7}:meta lastUpdatedBy lab
EXEC
```

Đừng thực hiện `MULTI` tại một node bất kỳ rồi mong `redis-cli -c` tự chuyển cả transaction khi key đầu tiên báo redirect. Mở đúng owner primary ngay từ đầu.

### Bài F — WATCH cạnh tranh

Mở hai client session vào cùng primary/slot:

```text
Client A:
  WATCH lab:cluster:{tenant42:cart7}:status
  GET lab:cluster:{tenant42:cart7}:status

Client B:
  SET lab:cluster:{tenant42:cart7}:status changed

Client A:
  MULTI
  SET lab:cluster:{tenant42:cart7}:status paid
  EXEC
```

Xác minh kết quả `EXEC` có thể là abort do WATCH, không phải một lệnh `SET` đã thành công mà bị rollback. Thử lại từ bước đọc với retry có giới hạn.

### Bài G — EVAL với KEYS và ARGV

```bash
redis-cli -c -p 7000 EVAL \
  "return {KEYS[1],KEYS[2],ARGV[1],#KEYS,#ARGV}" \
  2 \
  'stock:{tenant42:sku9}' \
  'reservation:{tenant42:sku9}:req123' \
  3
```

Đổi `numkeys` rồi quan sát cách Redis tách đầu vào. Không đưa reservation name vào `ARGV` để script truy cập như key động.

### Bài H — Kiểm tra script giữ hàng

Dùng script mục 13, đặt stock ban đầu là `10`, chạy cùng requestId và quantity `3` hai lần. Kỳ vọng stock chỉ giảm một lần. Khi marker hết TTL hoặc bị xóa trong lab, phân tích vì sao idempotency không còn bền vững.

### Bài I — Tình huống slot migration

**Không cần chủ động reshard** nếu môi trường không có quyền và kịch bản an toàn. Mô phỏng trên giấy:

```text
Slot 4512: Primary A -> đang chuyển sang Primary B
Client vẫn gửi request tới A -> MOVED/ASK/TRYAGAIN tùy trạng thái
```

Nêu hành vi của cluster-aware client, tại sao `ASKING` phải thuộc đúng kết nối và vì sao `CROSSSLOT` không trở thành transient error.

### Bài J — Dọn đúng namespace lab

Chỉ dọn những key đã tạo trong bài và xác minh thuộc môi trường lab:

```bash
redis-cli -c -p 7000 DEL \
  'lab:cluster:{tenant42:cart7}:total' \
  'lab:cluster:{tenant42:cart7}:coupon' \
  'lab:cluster:{tenant42:cart7}:status' \
  'lab:cluster:{tenant42:cart7}:meta'

redis-cli -c -p 7000 DEL \
  'lab:cluster:{g1}:setA' \
  'lab:cluster:{g1}:setB' \
  'lab:cluster:{g1}:intersection'
```

Với các key ở tag khác, dùng lệnh xóa riêng theo slot. **Không chạy `FLUSHDB`, `FLUSHALL`, `CLUSTER SETSLOT`, `MIGRATE` hoặc `CLUSTER RESET` để dọn lab trên một Redis dùng chung.**

## 25. Những hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Cluster có nhiều node thì mọi MGET phải được tự gom lại.” | Lệnh Redis nhiều khóa thường yêu cầu **cùng slot** |
| “Hai key cùng primary là đủ cho transaction.” | Ràng buộc là **cùng hash slot**, không chỉ cùng node |
| “Tiền tố cart: giống nhau nghĩa là cùng slot.” | Chỉ có tag hợp lệ mới chủ động tạo cùng slot |
| “Đặt mọi key vào {global} là cách tốt nhất.” | Gây **hot slot**, làm mất ích lợi scale-out |
| “CROSSSLOT chỉ là mạng lỗi, retry sẽ hết.” | Thường là lỗi thiết kế key/contract |
| “redis-cli -c tự bảo đảm atomicity đa slot.” | Chỉ hỗ trợ redirect, không tạo distributed transaction |
| “MSET cross-slot có thể đổi thành pipeline SET mà không khác ngữ nghĩa.” | Pipeline không phải transaction |
| “Các key của SINTERSTORE chỉ tính key nguồn.” | **Destination cũng phải đúng slot** |
| “HASH field là một Redis key nên phải cùng slot.” | Field nằm trong một Hash key |
| “MULTI/EXEC hoạt động cross-slot nếu các node cùng cluster.” | Không có transaction phân tán mặc định |
| “EXEC có rollback mọi lệnh khi WRONGTYPE.” | Lỗi runtime không tạo rollback SQL |
| “WATCH tự khóa key, worker khác không ghi được.” | WATCH là optimistic concurrency |
| “WATCH sau khi client reconnect vẫn theo dõi key cũ.” | WATCH gắn với connection/session |
| “Một transaction có thể được chia ba Redis connections.” | MULTI/EXEC yêu cầu đúng connection |
| “Lua tự đi lấy key trên node khác nếu cần.” | Script chạy trên node/slot của lời gọi |
| “ARGV chứa tên key cũng giống KEYS.” | Tên Redis key phải khai báo qua key args |
| “EVALSHA không cần numkeys.” | Vẫn phải truyền đúng key list và args |
| “Functions bỏ ràng buộc Cluster.” | `FCALL` vẫn chịu same-slot/key declaration |
| “TRYAGAIN luôn nghĩa là operation chắc chắn chưa làm gì.” | Cần đánh giá mã lỗi, giai đoạn, và outcome client thực tế |
| “MOVED là bằng chứng mọi write trước đó chưa chạy.” | Không suy trạng thái những request khác hoặc request mất reply |
| “Script nguyên tử là dữ liệu đã fsync ở mọi replica.” | Atomicity khác durability/replication |
| “WAIT ở một primary xác nhận mọi slot Cluster.” | WAIT gắn với offset của primary/connection tương ứng |
| “Có Hash tag đồng nghĩa tenant được bảo mật.” | Cần ACL/auth và kiểm soát namespace |
| “Một Redis Cluster luôn có một DB number cho mỗi tenant.” | Redis Cluster thường chỉ dùng logical DB 0 |
| “Cross-slot transfer có thể đạt exactly-once chỉ bằng retry.” | Cần idempotency, saga hoặc nguồn transaction khác |

## 26. Câu hỏi ôn tập và bài tập thiết kế

1. Redis Cluster có bao nhiêu hash slot? Vì sao hash slot là đơn vị quan trọng đối với lệnh nhiều key?
2. Phân biệt Redis key, hash slot, primary và replica.
3. Hai key thuộc slot khác nhau nhưng cùng primary có được dùng `MGET` như một lệnh nhiều khóa thông thường không?
4. Redis tính slot thế nào khi có hash tag hợp lệ `{tenant42:cart7}`?
5. Vì sao `cart:42:items` và `cart:42:coupon` không được bảo đảm cùng slot?
6. Dùng `CLUSTER KEYSLOT` để kiểm chứng hai key đặt tên theo cùng aggregate như thế nào?
7. Nêu ít nhất sáu lệnh nhiều khóa cần đặc biệt lưu ý trong Cluster.
8. Với `SINTERSTORE dest a b`, những tham số nào là Redis key phải cùng slot?
9. Vì sao `HSET hash field value` thường chỉ cần một slot?
10. `CROSSSLOT` và `MOVED` khác nhau ở nguyên nhân và cách xử lý ra sao?
11. `ASK` yêu cầu client làm gì với `ASKING` trong quá trình migration?
12. `TRYAGAIN` có thể xuất hiện dù tất cả key dùng cùng hash tag không? Vì sao?
13. Tại sao `redis-cli -c` không giải quyết được transaction nhiều slot?
14. Khi nào nên gom dữ liệu vào một Hash thay vì dùng nhiều String keys?
15. Những rủi ro về hot slot nếu dùng tag `{all-tenants}`?
16. `MULTI`/`EXEC` cần những điều kiện nào về slot, node và connection?
17. Một lệnh trong `EXEC` gặp `WRONGTYPE`. Các ghi trước đó có được rollback không?
18. WATCH xử lý lost update theo kiểu optimistic concurrency như thế nào?
19. `EXEC` trả null khi WATCH bị invalidation khác gì với timeout không nhận reply?
20. Tại sao script Lua bắt buộc phải khai báo mọi Redis key qua `KEYS`?
21. `ARGV` thích hợp cho những giá trị nào? Tên Hash field có thuộc `KEYS` không?
22. Viết cú pháp `EVAL` dùng hai key cùng slot và hai tham số `quantity`/`requestId`.
23. Nếu script tự tạo key `'reservation:' .. ARGV[1]`, có vấn đề gì về key declaration và Cluster routing?
24. `EVALSHA` và `FCALL` có bypass được `CROSSSLOT` không?
25. Một Script trừ stock rồi lỗi khi đặt marker. Redis có tự undo phép trừ stock không?
26. Mô tả idempotency marker theo `requestId` và rủi ro khi TTL hết hạn.
27. Trong Spring Data Redis, vì sao danh sách `List.of(stockKey, reservationKey)` phải chứa đúng Redis key names?
28. Cấu hình serializer Java có thể làm hash tag không hoạt động như dự kiến ra sao?
29. Tại sao dùng `SessionCallback` vẫn phải kiểm tra routing/connection trong Redis Cluster?
30. Một pipeline `SET` trên ba primary thất bại giữa chừng. Ứng dụng nên phân loại những operation chưa có reply thế nào?
31. Hãy thiết kế chuyển tiền giữa hai tài khoản ở hai hash slot, sử dụng transfer ID và nguồn transaction chính.
32. Vì sao outbox/inbox có thể phù hợp hơn một Lua script cross-slot trong nghiệp vụ thanh toán?
33. Khi Redis failover sau một `EXEC` thành công, điều gì còn chưa được bảo đảm về persistence/replication?
34. Vì sao `WAIT` trên primary B không xác nhận write từ script trên primary A?
35. Thiết kế bộ kiểm thử tích hợp: cùng slot, khác slot, WRONGTYPE, WATCH conflict, failover, migration và Java reconnect.
36. Khi nào việc giảm số Redis key bằng Hash có thể làm tăng contention hoặc gây hot key?
37. Đề xuất runbook ứng dụng báo `CROSSSLOT` sau khi chuyển từ standalone sang Cluster, bao gồm key inventory, serializer, data migration và regression tests.
38. Đưa ra các metric theo node/slot để phát hiện hot slot và đánh giá tác động của một quyết định đặt hash tag.

**Ghi nhớ:** Redis Cluster phân chia key theo **16.384 hash slots**. Một lệnh nhiều Redis key, transaction `MULTI/EXEC`/`WATCH` hoặc Lua/Functions thông thường phải làm việc với **các key cùng slot**, được định tuyến tới đúng primary và — với transaction — đúng **cùng connection**. Hash tag `{...}` cho phép đặt key thuộc cùng aggregate vào một slot, nhưng gom quá rộng gây hot slot. `CROSSSLOT` là vấn đề hợp đồng dữ liệu; `MOVED`, `ASK` và `TRYAGAIN` liên quan đến routing/migration và cần xử lý riêng. `EVAL`/`EVALSHA`/`FCALL` không vượt giới hạn cross-slot; mọi key phải được khai báo qua `KEYS`/`keys` thay vì sinh tên key động trong script. Redis không tự cung cấp distributed transaction giữa nhiều primary: nghiệp vụ cần cập nhật đa slot phải thiết kế **idempotency, reconciliation, saga/outbox hoặc nguồn transaction phù hợp**. Atomicity trên một slot cũng **không** bảo đảm fsync, replication đầy đủ hoặc zero data loss qua mọi failover.
