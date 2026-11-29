# MOVED, ASK và hành vi định tuyến của máy khách trong Redis Cluster

## 1. Bài toán: cùng một key nhưng lúc trả dữ liệu, lúc trả lỗi chuyển hướng

Trong Redis standalone, Java client thường kết nối một địa chỉ Redis và gửi lệnh `GET`, `SET`, `HGET`, `SADD` hoặc `ZADD`. Khi chuyển sang **Redis Cluster**, dữ liệu được phân bố giữa nhiều primary theo **hash slot**. Client phải biết lệnh cần gửi đến primary nào.

Giả sử nền tảng học trực tuyến có key:

~~~text
app:{course42}:lesson:101     -> String chứa trạng thái bài học
app:{course42}:views          -> String counter lượt xem
app:{course42}:participants   -> Set học viên
app:{course77}:lessons        -> Hash thông tin khóa học khác
~~~

Trong lúc thêm node hoặc cân bằng lại cluster, slot chứa `app:{course42}:lesson:101` có thể được di chuyển từ primary A sang primary B. Một client đang giữ bảng slot cũ sẽ gửi lệnh tới A và nhận một phản hồi lỗi giao thức như:

~~~text
-MOVED 12830 10.0.0.12:6379
~~~

Hoặc trong quá trình slot vẫn đang di chuyển:

~~~text
-ASK 12830 10.0.0.12:6379
~~~

Hai phản hồi trông tương tự nhau vì đều chứa slot và đích kết nối, nhưng **ngữ nghĩa khác nhau**:

- `MOVED`: node hiện tại không còn là chủ sở hữu slot theo bảng định tuyến của nó. Client cần chuyển lệnh sang node được chỉ định và **cập nhật hoặc refresh slot map**.
- `ASK`: node nguồn đang chuyển một số key thuộc slot sang node đích. Client cần chuyển **lệnh hiện tại** sang đích kèm `ASKING`, nhưng **không đổi lâu dài** chủ sở hữu slot dựa vào ASK.

Nếu xử lý `ASK` như `MOVED`, client có thể cập nhật sai slot map và tạo vòng redirect không cần thiết trong suốt thời gian resharding. Nếu bỏ qua `MOVED`, ứng dụng có thể gửi lại sai node mãi mãi.

Bài thuộc chương **Redis Cluster** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung kết nối với thiết kế key/hash tag, TTL, Strings/Hashes/Sets/Sorted Sets/Streams, transaction, Lua/Functions, replication, Java client và chẩn đoán hiệu năng. Không yêu cầu có ghi chú đặc biệt bổ sung.

### Kết quả mong đợi

Sau bài học, bạn có thể:

1. Giải thích cơ chế **16.384 hash slots**, công thức ánh xạ key và vai trò hash tag.
2. Phân biệt `MOVED`, `ASK`, `ASKING` và slot cache của client.
3. Mô tả hai trạng thái `MIGRATING` ở nguồn và `IMPORTING` ở đích trong lúc chuyển slot.
4. Biết khi nào cập nhật slot map, khi nào chỉ redirect một lệnh.
5. Hiểu các lỗi liên quan như `CROSSSLOT`, `TRYAGAIN`, `CLUSTERDOWN` và lỗi kết nối.
6. Dùng `redis-cli -c` quan sát tự động chuyển hướng, và kiểm tra trạng thái bằng các lệnh Cluster read-only.
7. Chọn Java client/JedisCluster phù hợp và giới hạn retry khi slot map thay đổi.
8. Phân tích hành vi pipeline, transaction, Lua script, replica reads và failover.
9. Thiết kế monitoring, bảo mật và bài thực hành resharding trên môi trường lab.
10. Tránh nhầm redirect thành bảo đảm exactly-once hay durability của dữ liệu.

## 2. Redis Cluster định tuyến theo 16.384 hash slots

### 2.1. Slot là đơn vị phân vùng dữ liệu

Redis Cluster chia không gian key thành **16.384 slot**, đánh số từ `0` đến `16383`. Một slot được gán cho một primary trong bảng phân bổ slot của cluster (trừ giai đoạn cấu hình hoặc sự cố cluster chưa đầy đủ).

Ví dụ minh họa, **không phải phân bổ slot thực của môi trường bạn**:

~~~text
Redis primary A: slots 0–5500
Redis primary B: slots 5501–11000
Redis primary C: slots 11001–16383

Redis replica A': sao chép A
Redis replica B': sao chép B
Redis replica C': sao chép C
~~~

Replica chứa bản sao dữ liệu từ primary tương ứng, không tự có quyền nhận write mặc định từ client như primary.

### 2.2. Công thức hash slot

Với key bình thường, Redis Cluster tính:

\[
\operatorname{slot}(k)=\operatorname{CRC16}(k)\bmod 16384.
\]

Hàm CRC16 được Redis Cluster quy định cho dữ liệu bytes của key. Kết quả không phụ thuộc vào Java `String.hashCode()` hoặc số lượng primary; vì vậy khi tăng node, Redis **di chuyển quyền sở hữu slot** chứ không tự thay thuật toán băm key.

Nếu key có một **hash tag** hợp lệ trong cặp ngoặc nhọn, Redis tính slot dựa trên phần tag được chọn thay vì toàn bộ tên key.

~~~text
app:{course42}:lesson:101
app:{course42}:participants
app:{course42}:views
      ^--------^
       cùng hash tag -> cùng hash slot
~~~

Quy tắc quan trọng: Redis sử dụng phần giữa **cặp ngoặc nhọn đầu tiên hợp lệ với nội dung không rỗng** theo quy tắc key hash tags. Không nên suy rằng mọi cặp `{...}` tùy ý trong key đều có thể được chọn.

### 2.3. Vì sao hash tag có ích?

Một script hoặc transaction cần thao tác hai key của cùng khóa học thường yêu cầu cùng slot:

~~~redis
MGET app:{course42}:lesson:101 app:{course42}:views
~~~

Vì hai key có hash tag `course42`, chúng cùng slot nên lệnh multi-key có thể được xử lý trên một shard theo điều kiện khác của cluster.

Ngược lại:

~~~redis
MGET app:{course42}:views app:{course77}:views
~~~

Hai hash tag khác nhau **thường** cho hai slot khác nhau; nếu khác slot, Redis báo `CROSSSLOT`. Hash tag giống nhau là cách thiết kế chắc chắn các key nằm cùng slot, còn hash tag khác nhau không phải bằng chứng tuyệt đối slot khác vì có thể trùng kết quả CRC16 modulo.

**Đánh đổi:** nếu gắn **mọi** key vào một tag toàn cục như `{all}`, cả dataset đó vào một slot, gây hotspot và làm mất khả năng chia tải của Cluster.

### 2.4. Kiểm tra slot bằng Redis

Trên một node cluster với ACL phù hợp:

~~~redis
CLUSTER KEYSLOT app:{course42}:lesson:101
CLUSTER KEYSLOT app:{course42}:participants
CLUSTER KEYSLOT app:{course77}:views
~~~

Hai lệnh đầu phải cho cùng slot. Lệnh thứ ba có thể cho slot khác. Không hardcode slot giả định vào code; hãy kiểm tra theo key thực tế.

Các lệnh quan sát mapping:

~~~redis
CLUSTER SLOTS
CLUSTER SHARDS
CLUSTER NODES
CLUSTER INFO
~~~

`CLUSTER SLOTS` cung cấp các khoảng slot và endpoint node tương ứng, được client sử dụng từ lâu. `CLUSTER SHARDS` có trong các phiên bản Redis hiện đại và cung cấp thông tin shard/node có cấu trúc hơn. `CLUSTER NODES` hỗ trợ chẩn đoán node ID, flags, epochs, link và slot states. Sự tồn tại và format chính xác của lệnh phụ thuộc Redis version.

## 3. Slot map trong Redis client

### 3.1. Bảng định tuyến là cache metadata

Một Redis Cluster-aware client thường giữ cấu trúc khái niệm:

~~~text
slot 0–5500         -> primary A at 10.0.0.11:6379
slot 5501–11000     -> primary B at 10.0.0.12:6379
slot 11001–16383    -> primary C at 10.0.0.13:6379
~~~

Các entry trên chỉ là ví dụ. Client:

1. Nhận key từ ứng dụng.
2. Tính slot theo CRC16/hash tag.
3. Tra slot map để chọn node.
4. Gửi lệnh qua connection thích hợp.
5. Nhận dữ liệu hoặc error redirect.
6. Khi topology đổi, làm mới slot map hoặc cập nhật entry tương ứng.
7. Giới hạn số redirect/retry để không rơi vào vòng lặp vô hạn.

Một số client xây **per-slot mapping**; một số tối ưu thành range/shard topology. Đừng ràng buộc ứng dụng vào cấu trúc nội bộ của một thư viện cụ thể; điều quan trọng là ngữ nghĩa routing phải đúng.

### 3.2. Startup/bootstrap

Khi bắt đầu, client Cluster thường được cấu hình một hoặc nhiều **seed nodes**. Chúng là các điểm vào để khám phá cluster, không phải cam kết rằng mọi command luôn gửi tới seed đó.

Client có thể hỏi một node reachable qua `CLUSTER SLOTS` hoặc `CLUSTER SHARDS`, xây topology và tạo các kết nối tới primary/replica thích hợp. Sau đó client điều chỉnh theo redirect và cơ chế refresh của thư viện.

Vì seed node có thể down hoặc đổi IP, production nên có nhiều seed endpoint độc lập và chính sách kết nối phù hợp. Một seed list **không phải slot map cố định mãi mãi**.

### 3.3. Vì sao slot map trở nên cũ?

- Thực hiện `resharding`: slot chuyển từ primary A sang B.
- Primary failover: replica của A trở thành primary mới.
- Node được thêm/bớt; topology propagation chưa hội tụ.
- App sống lâu không refresh metadata.
- Các node cluster chưa nhận cùng configuration epoch tại một thời điểm ngắn.
- Mạng hoặc NAT trả endpoint không thể truy cập.

Redis dùng **redirect response** để client phục hồi từ một bảng slot cũ mà không cần topology query ở mỗi lệnh.

### 3.4. Phân biệt redirect với command error thường

Một reply lỗi bắt đầu `-MOVED` hay `-ASK` (hình thức hiển thị RESP) biểu thị client có thể cần **đổi node để thực hiện lệnh**. Những lỗi như `WRONGTYPE` hay `NOAUTH` không phải slot redirect; đổi node mù quáng không giải quyết các lỗi đó.

Tương tự, `CROSSSLOT` liên quan tập key trong **cùng một lệnh**, không tự được sửa bằng cách retry trên node khác. `TRYAGAIN` trong giai đoạn migration có thể cần chờ ngắn và retry có giới hạn, khác với việc cập nhật slot map.

## 4. MOVED: thông báo chuyển chủ sở hữu slot

### 4.1. Dạng phản hồi

Một ví dụ minh họa:

~~~text
-MOVED 12830 10.0.0.12:6379
~~~

Nghĩa là node trả lời cho biết **slot 12830** nên được xử lý trên node ở endpoint `10.0.0.12:6379`. Trong RESP, đây là phản hồi lỗi có nội dung cấu trúc; Redis CLI có thể hiển thị không có dấu trừ ở đầu tùy cách trình bày.

**Không giả định key bài học nào chắc chắn thuộc slot 12830**. Slot cụ thể trong ví dụ chỉ để diễn giải cú pháp; hãy lấy slot của key lab bằng `CLUSTER KEYSLOT`.

### 4.2. Khi nào xảy ra MOVED?

Kịch bản điển hình:

1. Slot S ban đầu do A sở hữu.
2. Admin/cluster tool hoàn tất chuyển slot S sang B.
3. Client còn cache `S→A`.
4. Client gửi `GET keyS` tới A.
5. A trả `MOVED S B`.
6. Client gửi lại lệnh tới B, cập nhật `S→B` và có thể refresh cluster topology.

MOVED cũng có thể xuất hiện khi client bootstrap từ một node không sở hữu slot hoặc sau khi vai trò primary đổi do failover.

### 4.3. Client phải làm gì?

~~~text
on MOVED(slot, target):
    xác minh redirect có cấu trúc hợp lệ
    ghi nhận rằng slot map hiện tại có thể cũ
    cập nhật slot entry hoặc refresh topology theo client policy
    gửi lại command tới target
    không gửi ASKING chỉ vì là MOVED
    giới hạn redirect count và giữ thông tin chẩn đoán
~~~

**MOVED là tín hiệu bền hơn ASK về chủ sở hữu slot**, nhưng trong lúc topology đang hội tụ, client vẫn nên cho phép refresh cluster view theo chiến lược của thư viện. Không hardcode MOVED target như một DNS tĩnh tồn tại vĩnh viễn.

### 4.4. Vì sao không nên bỏ qua MOVED?

Nếu code Java dùng client standalone:

~~~text
send GET keyS to A
receive MOVED S B
throw error to user
next request -> again send GET keyS to A
~~~

app có thể lỗi lặp mãi dù dữ liệu vẫn tồn tại trên B. Một Cluster-aware client sẽ **route lại và cập nhật thông tin**, giảm lỗi ứng dụng.

### 4.5. MOVED có đảm bảo lệnh đã chạy chưa?

Với một MOVED trả về như **lỗi redirect của command gửi sai node**, node trả lỗi chưa thực thi command đó như một ghi thành công trên key. Tuy nhiên, **không được trộn điều này với network timeout**: nếu connection bị cắt sau khi Redis nhận command ở node hợp lệ, client có thể không biết lệnh đã thực thi hay chưa.

Do đó redirect retry có thể khác retry sau timeout về mức độ chắc chắn. Các thao tác non-idempotent như `INCR`, `DECR`, `LPUSH`, `XADD` vẫn cần quy tắc idempotency/đối soát khi kết quả không rõ.

## 5. ASK: chuyển tiếp tạm thời trong giai đoạn resharding

### 5.1. Dạng phản hồi

~~~text
-ASK 12830 10.0.0.12:6379
~~~

Reply này nói: **đối với lệnh hiện tại**, hãy thử gửi tới node B, nhưng slot S chưa nhất thiết được chuyển hẳn quyền sở hữu sang B trong topology chính thức.

### 5.2. Tại sao cần ASK?

Redis Cluster có thể chuyển slot từ A sang B **mà không ngừng phục vụ toàn bộ slot**. Trong lúc di chuyển, một số key của slot S đã ở B, một số vẫn ở A. Có khoảng thời gian slot map chính thức vẫn chỉ A là chủ sở hữu.

Nếu client cập nhật `S→B` vĩnh viễn ngay sau một `ASK`, lệnh tiếp theo truy cập key chưa được chuyển có thể được gửi sai B. Vì vậy `ASK` là **redirect tạm thời cho một command**, không là lệnh thay slot owner trong cache.

### 5.3. Quy trình ASKING bắt buộc

Khi nhận `ASK S B`, client Cluster phải thực hiện:

1. Mở hoặc dùng connection tới node đích B.
2. Trên **chính connection đó**, gửi `ASKING`.
3. Gửi **command ban đầu** ngay sau `ASKING` trên connection này.
4. Nhận kết quả command.
5. Giữ slot map `S→A` (chưa tự thay thành B chỉ từ ASK).

~~~text
Client                     Source A                   Target B
  | GET keyS                    |                           |
  |---------------------------->|                           |
  |     ASK S TargetB           |                           |
  |<----------------------------|                           |
  |                                                         |
  | ASKING                                                  |
  |-------------------------------------------------------->|
  |                  OK                                     |
  |<--------------------------------------------------------|
  | GET keyS                                                |
  |-------------------------------------------------------->|
  |             value / response                            |
  |<--------------------------------------------------------|
  |
  | Future commands: vẫn route theo slot map hiện hành A
  | (cho đến khi có MOVED hoặc topology refresh)
~~~

**ASKING không phải authentication**, không phải một lần đăng ký vĩnh viễn và không chuyển node B thành primary sở hữu slot S.

### 5.4. Vì sao phải cùng connection?

Redis xử lý `ASKING` như một **cờ tạm thời của client connection** để cho phép command tiếp theo ở một node đang IMPORTING xử lý slot chưa thuộc quyền sở hữu chính thức của node đó.

Sai:

~~~text
Connection 1 → B: ASKING
Connection 2 → B: GET keyS
~~~

Connection 2 không thừa hưởng cờ ASKING. Với connection pool, phải bảo đảm `ASKING` và command mục tiêu được gửi **trên cùng connection, đúng thứ tự và không bị chen bởi command từ thread khác**.

Đặc biệt, một client tự viết theo cách gọi `ASKING` qua connection manager rồi gọi `GET` qua pool chung có thể gặp vòng `MOVED` hoặc đọc sai node.

### 5.5. ASKING chỉ áp dụng cho command tiếp theo

`ASKING` được thiết kế để cho phép thao tác tiếp theo trên importing node, không cấp quyền vô hạn cho mọi lệnh về sau. Không “bật ASKING” lúc bootstrap rồi dùng node B như primary của slot suốt phiên.

Một Cluster-aware client thường tự gửi `ASKING` khi xử lý ASK. Nếu thư viện Java đã làm đúng, code ứng dụng **không nên tự thêm một lệnh ASKING** cho mọi command.

### 5.6. ASK không nên cập nhật slot map lâu dài

Một thuật toán sai:

~~~text
if error == MOVED or error == ASK:
    slotMap[slot] = target
    retry(command, target)
~~~

Đoạn này **thiếu `ASKING`** và **cập nhật slot map sai** khi error là ASK.

Dạng đúng:

~~~text
if error == MOVED:
    slotMap[slot] = target   // hoặc refresh toàn topology
    retry command at target

if error == ASK:
    keep existing slotMap
    on target connection: ASKING
    then retry the same command immediately on that connection
~~~

Tình trạng slot có thể tiến triển nhanh, nên mọi retry vẫn cần giới hạn và phân loại lỗi mới phát sinh.

## 6. MIGRATING và IMPORTING: cơ chế tạo ra ASK

### 6.1. Hai trạng thái ở hai node

Khi slot S đang được chuyển từ A sang B, quy trình quản trị Cluster có thể đưa:

- A (nguồn) vào trạng thái **`MIGRATING`** slot S tới B.
- B (đích) vào trạng thái **`IMPORTING`** slot S từ A.

Ở giai đoạn này, **quyền sở hữu slot chính thức vẫn có thể thuộc A**, nhưng dữ liệu của từng key được chuyển dần sang B.

~~~text
Trước migration:
  A owns slot S: key1, key2, key3
  B: không sở hữu slot S

Trong migration:
  A owns slot S, state MIGRATING to B:
    key2, key3 còn ở A
  B state IMPORTING from A:
    key1 đã chuyển sang B

Sau finalization:
  B owns slot S: key1, key2, key3
  A không sở hữu slot S
~~~

Đây là mô hình khái niệm, không phải cam kết thời điểm/chuyển giao mọi key trong mọi phiên bản.

### 6.2. Node nguồn trả gì trong lúc MIGRATING?

Nếu client gửi lệnh một key của slot S tới A:

- **Key còn ở A:** A có thể xử lý lệnh tại chỗ.
- **Key đã di chuyển, không còn ở A:** A trả **`ASK S B`** để client thử trên B.
- **Slot đã chuyển xong quyền sở hữu sang B:** A trả **`MOVED S B`** như chuyển chủ sở hữu bình thường.

Vì vậy cùng slot S, hai key có thể trải qua hành vi khác nhau trong một khoảng migration.

### 6.3. Node đích IMPORTING xử lý thế nào?

B chưa phải owner chính thức của slot S theo bảng Cluster. Nếu client tự gửi `GET keyS` tới B **không có ASKING**, B có thể trả `MOVED` về node hiện đang giữ slot theo topology (A), ngay cả khi key đã ở B.

Khi B nhận `ASKING` trên connection rồi command tiếp theo, nó có thể cho phép lệnh thuộc slot đang nhập được xử lý tại B trong giai đoạn migration.

Điều này ngăn client bình thường nhầm B thành owner slot trước khi chuyển slot chính thức hoàn thành.

### 6.4. Vì sao key phải được di chuyển nguyên trạng?

Cluster resharding thường chuyển dữ liệu theo từng key bằng cơ chế được hỗ trợ, bao gồm việc chuyển payload và TTL tương ứng. Trong thời gian chuyển, ứng dụng phải chấp nhận redirect tạm thời và tránh hardcode giả định “toàn bộ slot đã sang B”.

Tuy nhiên, Redis Cluster **không biến mọi thao tác multi-key** thành transaction phân tán giữa A và B. Những thao tác yêu cầu nhiều key cùng slot vẫn có thể gặp lỗi tạm thời nếu các key đang ở **hai node khác nhau** trong quá trình migration.

### 6.5. Hoàn tất migration

Sau khi các key đã được chuyển theo cơ chế resharding và quyền sở hữu slot được cập nhật, các node sẽ công bố slot owner mới. Lúc đó những client còn bảng slot cũ có thể gặp `MOVED` để điều chỉnh lâu dài.

**ASK là cầu nối trong giai đoạn chuyển dữ liệu, MOVED là tín hiệu đổi vị trí xử lý theo topology.**

## 7. Bảng so sánh MOVED và ASK

| Tiêu chí | MOVED | ASK |
|---|---|---|
| Ý nghĩa | Slot thuộc node khác theo góc nhìn node trả lời | Lệnh này nên tạm chuyển tới importing node |
| Thường gặp | Slot map cũ, ownership đổi, failover | Key đang chuyển trong resharding |
| Node target | Node được coi là owner mới | Node đang nhập key/slot |
| Có gửi `ASKING`? | **Không** chỉ vì MOVED | **Có**, ngay trước command trên cùng connection |
| Cập nhật cache owner slot? | **Có** hoặc refresh topology | **Không** chỉ dựa vào ASK |
| Phạm vi | Hướng dẫn định tuyến slot về sau | Redirect command hiện tại |
| Sau khi retry | Các command sau dùng slot map mới | Các command sau vẫn theo owner cũ nếu chưa có MOVED |
| Có phải bằng chứng dữ liệu đã mất? | Không | Không |
| Có phải xác nhận lệnh đã ghi? | Không | Không |
| Có thể lặp lại nhiều lần? | Có, nếu topology chưa hội tụ/map cũ | Có, khi key migration vẫn diễn ra |

Cả hai đều là **lỗi redirect cấp protocol**, không tự phải là lỗi nghiệp vụ mà người dùng cuối cần nhìn thấy. Một client Cluster đủ khả năng thường xử lý chúng ở tầng driver.


## 8. Máy khách xử lý redirect như thế nào?

### 8.1. Đường đi tiêu chuẩn của một lệnh một key

Một mô hình tổng quát:

~~~mermaid
flowchart TD
    A["Application gọi GET key"] --> B["Client tính CRC16 và slot"]
    B --> C["Tra slot cache, chọn connection/node"]
    C --> D["Gửi command"]
    D --> E{"Response?"}
    E -- "Success" --> F["Trả dữ liệu tới application"]
    E -- "MOVED slot target" --> G["Cập nhật hoặc refresh slot mapping"]
    G --> H["Retry tại target theo redirect budget"]
    H --> D
    E -- "ASK slot target" --> I["Kết nối target, gửi ASKING"]
    I --> J["Trên cùng connection gửi lại command"]
    J --> K{"Response target"}
    K -- "Success" --> F
    K -- "Redirect/temporary error" --> L["Phân loại và retry có giới hạn"]
    L --> D
    E -- "TRYAGAIN" --> M["Chờ ngắn, kiểm tra retry budget"]
    M --> D
    E -- "CROSSSLOT / permission / type error" --> N["Trả lỗi phù hợp, sửa thiết kế hoặc cấu hình"]
    E -- "Transport timeout" --> O["Kết quả thực thi có thể không rõ"]
~~~

Sơ đồ minh họa **logic tầng client**. Trong thực tế, client có thể giữ connection pool theo node, refresh topology bất đồng bộ và thực hiện retries theo chính sách phiên bản thư viện.

### 8.2. Thuật toán routing dạng pseudocode

~~~text
function executeClusterCommand(command, keys):
    slot = computeSlot(keys)
    if keys thuộc nhiều slot mà command đòi cùng slot:
        fail CROSSSLOT at application/design level

    budget = configuredRedirectLimit
    route = slotCache.getOwner(slot)

    while budget > 0:
        budget -= 1

        try:
            reply = send(command, route)
            return reply

        catch MOVED(slotFromReply, target):
            slotCache.update(slotFromReply, target)
            scheduleTopologyRefreshIfNeeded()
            route = target
            continue

        catch ASK(slotFromReply, target):
            on one exclusive connection to target:
                send ASKING
                reply = send(command immediately after ASKING)
            return handleReplyWithBoundedRedirects(reply)
            // KHÔNG chuyển slotCache[slot] sang target vì ASK.

        catch TRYAGAIN:
            wait short bounded backoff
            route = chooseRouteFromCurrentSlotCache()
            continue

        catch TRANSPORT_TIMEOUT:
            return UNCERTAIN_OUTCOME
            // Retry phải tuân thủ idempotency của nghiệp vụ.

    fail TOO_MANY_REDIRECTIONS
~~~

Đây là **pseudocode**, không phải mã triển khai có thể copy nguyên vào Java. Các client production cần logic vòng lặp/exception chính xác, quản lý resource và đồng bộ giữa các thread.

### 8.3. Những chi tiết dễ sai khi tự viết client

- Dùng `String.hashCode()` thay CRC16 của Redis Cluster.
- Bỏ qua hash tag hợp lệ trong tên key.
- Xem slot owner cũ như state cố định suốt đời.
- Gộp `MOVED` và `ASK` thành cùng một nhánh cập nhật slot map.
- Gửi `ASKING` trên connection khác với command.
- Coi `ASKING` là cờ lâu dài cho toàn bộ session.
- Không giới hạn số redirect và reconnect loops.
- Retry `INCR`/`XADD` sau timeout mà không có idempotency.
- Đọc dữ liệu replica stale như thể là primary read mới nhất.
- Dùng một connection chung bị nhiều thread can thiệp giữa `ASKING` và command.
- Lấy sai endpoint do NAT/container/announce configuration.
- Không xử lý lỗi thiếu quyền ACL/TLS khi redirect sang một node mới.

**Khuyến nghị:** với Java, ưu tiên Redis Cluster-aware client (ví dụ JedisCluster hoặc khả năng Cluster của Lettuce) đã xử lý protocol, slot map và redirect thay vì tự viết RESP router.

### 8.4. Vì sao phải giới hạn redirect và topology refresh?

Một mạng không ổn định hoặc quá trình resharding liên tục có thể dẫn tới chuỗi:

~~~text
A → MOVED B → MOVED C → MOVED B → ...
~~~

Nếu driver không có giới hạn, request có thể treo rất lâu, tạo retry storm, tăng load lên cluster. Cần:

1. Giới hạn số redirect mỗi lệnh.
2. Giới hạn thời gian tổng cho một request.
3. Refresh topology hợp lý, không gọi `CLUSTER SLOTS` với mỗi lỗi của từng thread.
4. Backoff/jitter khi lỗi kết nối/temporary error.
5. Ghi metric và sample logs phục vụ điều tra.
6. Trả lỗi rõ về ứng dụng khi vượt ngưỡng, không retry mãi.

Một lần `MOVED` có thể xử lý ngay và thành công; **không nên luôn sleep dài** trước khi thực hiện redirect bình thường. Backoff có ý nghĩa hơn ở vòng lỗi tạm thời/lặp lại, tùy policy.

## 9. redis-cli: tự động chuyển hướng so với thao tác thủ công

### 9.1. redis-cli thường và cluster-aware mode

Trong một Redis Cluster lab có primary ở các port `7000`, `7001`, `7002`:

~~~bash
redis-cli -h 127.0.0.1 -p 7000
~~~

Chế độ này cho phép gửi lệnh đến đúng node đang kết nối. Nếu key không thuộc node đó, người dùng có thể thấy phản hồi `MOVED`.

Với cờ cluster redirect:

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000
~~~

`redis-cli -c` tự xử lý các phản hồi chuyển hướng Cluster phổ biến theo cơ chế CLI, nên có thể chuyển sang node được chỉ định. Nó là công cụ học và debug hữu ích, **không phải một lý do để ứng dụng Java dùng client standalone rồi tự đổi connection tùy tiện**.

**Lưu ý:** các endpoint/port trên chỉ là ví dụ lab. Nếu cluster chạy trên Docker hoặc Kubernetes, địa chỉ được Redis công bố trong `MOVED`/`ASK` phải thực sự truy cập được từ nơi chạy cli.

### 9.2. Thí nghiệm quan sát MOVED

Trên cluster lab:

~~~redis
CLUSTER KEYSLOT app:{course42}:lesson:101
CLUSTER SLOTS
~~~

Từ kết quả, xác định primary đang sở hữu slot của key. Sau đó, trong `redis-cli` **không bật `-c`**, kết nối một primary **không sở hữu slot** rồi gửi:

~~~redis
GET app:{course42}:lesson:101
~~~

Có thể nhận phản hồi kiểu:

~~~text
(error) MOVED <slot-thực> <ip-primary-đúng>:<port>
~~~

Dòng phản hồi trên là **mẫu**; `<slot-thực>` là placeholder, không phải output có thể đoán trước. Khi kết nối đến owner thực và chạy `GET`, kết quả là value hiện có hoặc nil nếu key chưa có.

Lặp lại với `redis-cli -c` để quan sát công cụ tự theo redirect. Trong một số phiên bản, CLI in ra chú thích rằng nó đã redirect sang slot/node khác.

### 9.3. Thí nghiệm mô phỏng ASK

`ASK` xuất hiện khi một slot đang được migration và source đã cần chuyển một command tới importing node. Không phải cứ chạy `GET` ở wrong node là thấy ASK; bình thường wrong owner trả MOVED.

Nếu lab đã được quản trị để bắt đầu resharding slot S từ A sang B:

~~~text
A: slot S ở trạng thái MIGRATING tới B
B: slot S ở trạng thái IMPORTING từ A
Một số key S đã ở B, một số chưa chuyển
~~~

Từ client standalone kết nối A, truy cập **key đã ở B** có thể nhận:

~~~text
(error) ASK <S> <endpoint-B>
~~~

Trong client thủ công, kết nối **B** và chạy tuần tự trên cùng connection:

~~~redis
ASKING
GET app:{course42}:lesson:101
~~~

Đây là cách kiểm tra cơ chế `ASKING`, nhưng phải chọn **đúng key/slot đang migration**, không lấy slot/key minh họa rồi đòi có ASK. Nếu đã hoàn tất resharding, A có thể trả MOVED thay vì ASK.

**Không tự tạo migration state trên production** chỉ để quan sát ASK. Các lệnh `CLUSTER SETSLOT` và công cụ resharding là thao tác quản trị thay đổi topology; cần lab, backup và runbook riêng.

### 9.4. Quan sát MIGRATING/IMPORTING từ CLUSTER NODES

Trên lab, `CLUSTER NODES` có thể hiển thị slot state ở các node với ký hiệu dạng:

~~~text
[12830->-targetNodeId]   # trên nguồn: MIGRATING tới target
[12830-<-sourceNodeId]   # trên đích: IMPORTING từ source
~~~

Slot và Node ID trong ví dụ là minh họa. Dạng chính xác phụ thuộc nội dung output và phiên bản. Ký hiệu này giúp phân biệt quá trình di chuyển key với bảng owner slot đã chuyển hoàn tất.

Không dùng `CLUSTER NODES` của **một node duy nhất** làm chứng cứ tất cả cluster đã hội tụ khi topology đang thay đổi; nên đối chiếu thêm các node liên quan.

### 9.5. Lệnh CLUSTER GETKEYSINSLOT trong lab

Một công cụ quản trị có thể dùng:

~~~text
CLUSTER GETKEYSINSLOT <slot> <count>
~~~

Để xem một số key thuộc slot trên node được hỏi trong quá trình resharding. Dòng trên là mẫu cú pháp, không thể chạy với placeholder nguyên văn.

Đây không phải lời khuyên quét mọi key của production; nhiều key/hot slot có thể tạo load đáng kể. Chỉ dùng khi có quyền phù hợp và khi thực sự cần chẩn đoán migration.

### 9.6. Không nhầm lệnh quản trị với lệnh chỉ đọc

| Lệnh | Vai trò | Phạm vi an toàn |
|---|---|---|
| `CLUSTER KEYSLOT key` | Tính slot của key | Thường phục vụ đọc/diagnostics |
| `CLUSTER SLOTS` / `SHARDS` | Xem topology | Đọc metadata |
| `CLUSTER NODES` | Xem node/slot trạng thái | Đọc metadata |
| `CLUSTER INFO` | Xem trạng thái tổng | Đọc metadata |
| `CLUSTER GETKEYSINSLOT` | Liệt kê key theo slot ở node | Đọc nhưng cân nhắc chi phí |
| `CLUSTER SETSLOT` | Đổi trạng thái hoặc owner slot | **Thay đổi topology, chỉ theo runbook** |
| `CLUSTER ADDSLOTS` / `DELSLOTS` | Gán hoặc bỏ gán slot | **Thay đổi topology** |
| `redis-cli --cluster reshard` | Quy trình di chuyển slot/key | **Thao tác quản trị**, không chạy tùy tiện |

## 10. Các lỗi liên quan nhưng không phải MOVED/ASK

### 10.1. CROSSSLOT — lệnh nhiều key không cùng slot

Ví dụ:

~~~redis
MGET app:{course42}:views app:{course77}:views
~~~

Nếu hai key thuộc hai slot khác nhau, Redis Cluster thường trả:

~~~text
-CROSSSLOT Keys in request don't hash to the same slot
~~~

Không có endpoint target để redirect mọi key về cùng một node. **Đổi connection không làm hai hash slot nhập thành một.**

Hướng xử lý:

- Thiết kế các key thật sự cần thao tác multi-key trong cùng hash tag.
- Với các key độc lập, chia thành lệnh một key rồi gom kết quả tại application (cân nhắc consistency).
- Không cố dùng `MULTI/EXEC`, Lua hay `ASKING` để tạo transaction xuyên slot.
- Tránh dùng một tag toàn cục cho mọi dữ liệu chỉ vì cần `MGET` đôi lúc.

### 10.2. TRYAGAIN — trạng thái tạm thời trong chuyển slot

Trong một số tình huống đang resharding, một lệnh multi-key yêu cầu cùng slot nhưng các key của slot ấy đã **nằm rải trên nguồn và đích**, Redis có thể báo:

~~~text
-TRYAGAIN Multiple keys request during rehashing of slot
~~~

Thông điệp cụ thể tùy tình huống/version.

Cách xử lý:

1. Xác minh các key **cùng slot** thật (không phải CROSSSLOT).
2. Nhận diện cluster đang chuyển slot, xem log/slot state nếu được phép.
3. Retry có giới hạn với delay ngắn và jitter; không lặp vô hạn.
4. Nếu retry vẫn thất bại, trả lỗi tạm thời phù hợp, ghi metric và escalation.
5. Nếu ứng dụng cần transaction mạnh trên nhiều key trong một thời điểm migration, xem xét sắp xếp lại thao tác/reshard window.

`TRYAGAIN` không được coi là tín hiệu cập nhật slot map lâu dài. Nó cũng không giải thích mọi `TRYAGAIN` đều chắc chắn từ resharding; cần ngữ cảnh.

### 10.3. CLUSTERDOWN — cluster chưa thể phục vụ

Có thể gặp phản hồi dạng:

~~~text
-CLUSTERDOWN The cluster is down
~~~

Tình trạng này liên quan trạng thái cluster không thể phục vụ request theo cấu hình (ví dụ slot assignment/majority hoặc trạng thái failover), **không đơn giản là một slot đang ở node B**. Phải quan sát `CLUSTER INFO`, primary/replica và lỗi mạng; retry/chuyển node mù không khắc phục được root cause.

`cluster-require-full-coverage` là một cấu hình ảnh hưởng việc cluster phục vụ khi thiếu slot; hành vi thực tế còn tùy version/config và mạng, không tự sửa bằng cách hardcode một node.

### 10.4. READONLY — client gửi write tới replica

Nếu ứng dụng gửi write tới replica, nó có thể gặp:

~~~text
-READONLY You can't write against a read only replica.
~~~

Đây không giống `MOVED`. Phải kiểm tra route tới primary theo topology và state sau failover. Không biến mọi lỗi `READONLY` thành lệnh gọi `READWRITE` để ép replica nhận write: replica phải tiếp tục tuân theo mô hình replication/role.

### 10.5. WRONGTYPE, NOSCRIPT, NOPERM và lỗi mạng

| Lỗi | Giải thích | Nên làm |
|---|---|---|
| `WRONGTYPE` | Key có kiểu dữ liệu không phù hợp lệnh | Sửa schema/key, không auto-redirect |
| `NOSCRIPT` | Node không có script source theo SHA | Nạp source lại theo phiên bản client/script |
| `NOPERM` | Thiếu quyền ACL cho lệnh/key | Sửa policy qua quy trình; không retry storm |
| `NOAUTH` | Chưa authentication | Kiểm tra credential/connection |
| TLS failure | Kết nối/certificate/hostname lỗi | Xác minh TLS, không tắt validation |
| Network timeout | Command có thể đã hoặc chưa chạy | Phân biệt kết quả không rõ, idempotency |
| Connection reset | Node/failover/network bị ngắt | Discover lại, reconnect có giới hạn |
| `MOVED` | Slot owner khác | Route/update slot map |
| `ASK` | Temporary redirect | `ASKING` + command, không đổi slot map |

### 10.6. Lỗi retry không có nghĩa command chưa chạy

Cần phân loại cẩn thận:

- **MOVED/ASK trả như command error**: node trả phản hồi yêu cầu chuyển hướng, chưa hoàn tất command ở node đó.
- **Timeout sau gửi command**: không thể biết command đã được server nhận/thực thi hay chưa.
- **Lỗi sau khi script/transaction đã ghi một phần**: Redis không tự rollback tất cả write khi lỗi runtime.
- **Failover**: một write đã được primary cũ xác nhận có thể chưa tới replica mới.

Đặc biệt, `INCR`, `DECR`, `LPUSH`, `XADD` và `SADD` có semantics khác nhau khi được retry. `SADD` trên cùng member thường idempotent về membership, nhưng `INCR` không idempotent. Một workflow nghiệp vụ nhiều key phải thiết kế consistency ở cấp cao hơn.

## 11. Java/JedisCluster: để driver quản lý slot map

### 11.1. Không dùng Jedis standalone cho Cluster mà không hiểu redirect

Mẫu code dễ lỗi:

~~~java
import redis.clients.jedis.Jedis;

public final class WrongRoutingExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 7000)) {
            // Khi key thuộc node khác, lệnh có thể nhận MOVED.
            String value = jedis.get("app:{course42}:lesson:101");
            System.out.println(value);
        }
    }
}
~~~

Ở chế độ standalone, một connection đơn lẻ không có đầy đủ trách nhiệm route theo slot Cluster. Hành vi exception cụ thể phụ thuộc Jedis version và cấu hình.

### 11.2. Mẫu Java dùng JedisCluster

Một API quen thuộc ở nhiều phiên bản Jedis:

~~~java
import java.util.Set;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisCluster;

public final class ClusterRoutingDemo {
    public static void main(String[] args) throws Exception {
        Set<HostAndPort> seeds = Set.of(
            new HostAndPort("127.0.0.1", 7000),
            new HostAndPort("127.0.0.1", 7001),
            new HostAndPort("127.0.0.1", 7002)
        );

        try (JedisCluster cluster = new JedisCluster(seeds)) {
            String key = "app:{course42}:views";

            cluster.set(key, "0");

            long first = cluster.incr(key);
            long second = cluster.incr(key);

            String actual = cluster.get(key);
            System.out.println(first + ", " + second + ", " + actual);
        }
    }
}
~~~

Kết quả trên một cluster khỏe mạnh, không có writer khác:

~~~text
1, 2, 2
~~~

JedisCluster sử dụng cơ chế Cluster để route command theo slot và xử lý redirect trong phạm vi API/version hỗ trợ.

**Giới hạn của ví dụ:**

- Cần Cluster lab đã khởi tạo và các node thật sự có thể truy cập từ Java process.
- `HostAndPort`/`JedisCluster` constructors và option retry/pool có thể khác giữa Jedis versions; kiểm tra dependency của dự án.
- Production cần timeout, connection pools, ACL/TLS, DNS và tài nguyên riêng.
- Không dùng `127.0.0.1` trong container nếu Redis quảng bá IP không truy cập được.
- Không đặt credential trong code.
- Cluster-aware driver xử lý redirect, nhưng **không tự làm mọi business write exactly-once**.

### 11.3. Key và hash tag trong Java

~~~java
String courseId = "course42";
String lessonKey = "app:{" + courseId + "}:lesson:101";
String viewsKey = "app:{" + courseId + "}:views";
String membersKey = "app:{" + courseId + "}:participants";
~~~

Các key cùng tag sẽ vào cùng slot. Tuy nhiên, input `courseId` từ bên ngoài phải được validate để không phá cấu trúc tag (ví dụ ký tự `{` hoặc `}`) hoặc vượt namespace tenant. Với dữ liệu không tin cậy, nên dùng ID nội bộ đã chuẩn hóa, không tự ghép tên key từ chuỗi tùy ý.

### 11.4. Không tự bắt redirect exception để đổi node trong controller

Một Java controller có thể có logic:

~~~text
try:
    return cluster.get(key)
catch MOVED:
    open new Redis connection to parsed IP
    return get(key)
~~~

Với JedisCluster, đó thường là **làm lại công việc của driver**, dễ mất cấu hình TLS/ACL, không dùng đúng pool và không xử lý ASK. Hãy cho driver quản lý route, đồng thời cấu hình giới hạn retry và ghi metric ở ranh giới ứng dụng.

Khi driver liên tục báo exceeded max redirects, điều tra cluster topology, announced endpoints, resharding và connectivity; **không** chỉ tăng giới hạn vô hạn.

### 11.5. Những ngoại lệ Java cần phân loại

Tùy phiên bản Jedis, lỗi có thể là dạng cluster redirection exception, connection exception hoặc lỗi protocol. Không hardcode parse chuỗi `MOVED` từ exception message như API ổn định nếu thư viện cung cấp kiểu lỗi riêng.

Các nhóm xử lý:

1. **Redirect tự xử lý** ở driver: không phải lỗi nghiệp vụ.
2. **Kết nối tạm thời**: retry có giới hạn, budget rõ.
3. **Lỗi quyền/cấu hình**: alert và sửa cấu hình.
4. **Lỗi data/schema**: sửa ứng dụng hoặc dữ liệu, không retry.
5. **Kết quả write không chắc chắn**: idempotency và reconciliation.

### 11.6. Một client khác: Lettuce Cluster

Lettuce trong hệ sinh thái Java cũng có chế độ Redis Cluster và cơ chế topology refresh. Có thể dùng nó với các thư viện Spring Data Redis tùy stack.

Nguyên tắc tương tự:

- Dùng Cluster-aware connection/API.
- Khởi tạo từ nhiều seed endpoint.
- Cấu hình topology refresh và adaptive refresh phù hợp theo version.
- Không trộn connection thuộc một client standalone với giả định route toàn cluster.
- Chú ý thread-safety, connection pool, pipelining và timeout semantics.
- Test MOVED/ASK/failover trên lab trước khi đưa vào production.

Không sao chép tên option/hàm từ một phiên bản client sang phiên bản khác mà chưa kiểm tra API của dependency thực tế.

## 12. Pipeline, batch và command đa khóa trong Cluster

### 12.1. Pipeline theo node và thứ tự kết quả

Pipeline giúp gửi nhiều command trên một connection mà không chờ từng reply, nhưng trong Cluster các key có thể thuộc **nhiều primary**.

Ví dụ:

~~~text
GET app:{course42}:views   -> slot X -> primary A
GET app:{course77}:views   -> slot Y -> primary B
INCR app:{course99}:views  -> slot Z -> primary C
~~~

Một Cluster-aware client có thể gom/batch theo node hoặc mở nhiều connection, quản lý responses và thứ tự mapping về request gốc.

Không mặc định `Pipeline` của một Jedis standalone connection có thể tự route toàn bộ keys qua Cluster. Tùy thư viện, API pipelining cho Cluster có hỗ trợ/giới hạn khác nhau.

### 12.2. Redirect phát sinh giữa batch

Nếu slot đổi trong khi một batch đã được gửi tới A, một số command có thể:

- Chạy thành công ở A trước khi chuyển.
- Trả MOVED hoặc ASK.
- Gặp TRYAGAIN trong migration.
- Timeout khiến kết quả không rõ.

Do đó **không retry cả batch một cách mù quáng** nếu có command ghi non-idempotent đã thực thi. Cần gắn kết quả với từng command/ID, phân biệt redirect response với timeout, và thiết kế idempotency.

### 12.3. Multi-key cùng slot nhưng đang bị di chuyển

Một thao tác:

~~~redis
MGET app:{course42}:lesson:101 app:{course42}:views
~~~

có thể hợp lệ vì cùng slot. Nhưng khi key1 đã ở B, key2 vẫn ở A, Redis có thể trả lỗi tạm thời như `TRYAGAIN` thay vì biến lệnh thành transaction qua hai node.

Hệ quả thiết kế:

- Cùng slot là **điều kiện quan trọng**, nhưng khi migration diễn ra, tính khả dụng của lệnh multi-key có thể bị ảnh hưởng tạm thời.
- Không dùng retry vô hạn để che một chiến dịch resharding kéo dài.
- Cân nhắc giới hạn load hoặc sắp lịch reshard vào giờ ít thao tác multi-key nhạy cảm.
- Theo dõi rate `TRYAGAIN`/redirections trước/sau reshard.

### 12.4. Sử dụng nhiều lệnh một key thay cho multi-key có đánh đổi

Nếu dữ liệu nằm trên hai slot, Java có thể gửi hai `GET` riêng rồi ghép kết quả. Nhưng các lệnh đó **không đọc từ một snapshot nguyên tử xuyên shard**; dữ liệu có thể thay đổi giữa hai thao tác.

Với nghiệp vụ cần invariant đa khóa chặt chẽ, phải chọn boundaries phù hợp, đưa dữ liệu cùng slot hoặc dùng nguồn transaction có thẩm quyền; không chỉ thay `MGET` bằng hai `GET` rồi tuyên bố tương đương.


## 13. Transaction, Lua và Functions khi slot đang được di chuyển

### 13.1. MULTI/EXEC không phải giao dịch nhiều shard

Một Redis transaction có thể gom các lệnh cần thiết theo semantics của Redis, nhưng Redis Cluster **không hỗ trợ một transaction nguyên tử xuyên nhiều slot** giống database phân tán có two-phase commit.

Ví dụ thiết kế đúng slot:

~~~redis
MULTI
DECR app:{course42}:remaining
SADD app:{course42}:participants user42
EXEC
~~~

Hai key có tag `course42` nên cùng slot. Tuy nhiên transaction này **chưa chắc đúng nghiệp vụ** nếu không kiểm tra hết chỗ và user đã đăng ký; `MULTI/EXEC` không có branch phía client theo kết quả `QUEUED`.

Khi slot được migration, client còn cần xử lý redirect và trạng thái tạm thời. Không tự giả định mọi transaction tiếp tục bình thường trong từng khoảnh khắc resharding.

### 13.2. WATCH và connection-bound state

`WATCH`, `MULTI` và `EXEC` là những thao tác có trạng thái trên **cùng connection Redis**. Nếu client tự đổi connection giữa chừng khi nhận redirect, trạng thái WATCH không di chuyển theo.

Ví dụ không hợp lệ về logic:

~~~text
Connection A:
  WATCH keyS
  GET keyS

Resharding:
  Redis trả MOVED/ASK tới B

Connection B:
  MULTI
  SET keyS newValue
  EXEC

Sai: WATCH trên A không tự bảo vệ transaction trên B.
~~~

Một Cluster-aware client/library có thể có giới hạn đối với transaction trong giai đoạn slot migration; ứng dụng nên kiểm tra API thực tế và thiết kế retry **từ đầu** trên connection/owner phù hợp nếu cần. Không chạy nửa transaction cũ trên node mới rồi coi là atomic CAS.

### 13.3. EVAL/EVALSHA và KEYS

Script Lua nên khai báo chính xác các key mà nó truy cập:

~~~lua
-- KEYS[1] = app:{course42}:remaining
-- KEYS[2] = app:{course42}:participants
-- ARGV[1] = userId
local current = tonumber(redis.call('GET', KEYS[1]))
if not current or current <= 0 then
  return 0
end
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
  return 2
end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1
~~~

Ví dụ chỉ minh họa luồng điều kiện; phải kiểm tra kiểu dữ liệu và các tiền điều kiện trước write để giảm nguy cơ lỗi runtime sau một write. Redis Lua **không tự rollback** những write đã xảy ra nếu sau đó gặp lỗi.

Trên Cluster, các key cần truy cập trong một script phải đáp ứng ràng buộc slot/route của Redis. Không đưa tên key động từ `ARGV` rồi ghép tùy ý để truy cập node/slot khác.

### 13.4. EVALSHA sau khi redirect có thể gặp NOSCRIPT

Một script SHA đã được nạp trên A **không tự bảo đảm** mã script có trong cache của B. Khi `EVALSHA` được route sang B sau MOVED/ASK, có thể gặp `NOSCRIPT`.

Client/script layer cần lưu **source** để tải lại ở node đích hoặc có cơ chế triển khai Functions phù hợp. Không coi `NOSCRIPT` là mất dữ liệu và không áp dụng fallback source sau một timeout bất định mà không xem semantics của tác động nghiệp vụ.

### 13.5. Redis Functions cũng phải có ở node đích

Với Redis 7+ có Functions, `FCALL` gọi function đã được triển khai trên node. Một library có trên A chưa chắc đã hiện diện ở mọi primary shard. Sau resharding, node B có thể cần cùng library/function version để phục vụ key vừa chuyển.

Quy trình deploy Functions trên Cluster phải bảo đảm các primary có thể phục vụ traffic có code tương thích, bao gồm node mới, node failover và thời điểm rolling upgrade. Cơ chế `MOVED`/`ASK` **không vận chuyển source code Function** sang node đích cho ứng dụng.

### 13.6. Script atomically executed không có nghĩa không có TRYAGAIN

Nếu script/transaction cần hai key cùng slot, nhưng chúng ở các node khác nhau trong lúc migration, Redis có thể từ chối thực thi thay vì tự làm một transaction xuyên hai node.

Do đó:

- Thiết kế key cùng hash tag là cần thiết nhưng không đủ cho *availability* liên tục trong mọi giai đoạn reshard.
- Có thể cần điều phối rebalancing, retry bounded và tránh thao tác multi-key nhạy cảm ở thời điểm migration.
- Không “giải quyết” `TRYAGAIN` bằng cách chia script thành hai lệnh trên hai node rồi coi kết quả nguyên tử.

## 14. Đọc từ replica: READONLY và staleness

### 14.1. Replica có thể phục vụ đọc theo cấu hình

Một số Redis Cluster clients hỗ trợ read preference tới replica. Để một replica cho phép client Cluster đọc key thuộc slot mà primary của replica sở hữu, protocol có cơ chế `READONLY` trên connection tương ứng.

Ví dụ minh họa:

~~~redis
READONLY
GET app:{course42}:lesson:101
~~~

Trên một node replica đúng shard và được cấu hình/phép phù hợp, `READONLY` có thể cho phép đọc thay vì chuyển mọi request sang primary. `READWRITE` có thể đưa connection trở về chế độ route đọc/ghi bình thường.

Không áp dụng `READONLY` bừa bãi ở một client standalone bất kỳ rồi kỳ vọng node đó có toàn bộ key Cluster.

### 14.2. Đọc replica không bảo đảm dữ liệu mới nhất

Redis replication thường bất đồng bộ. Do đó, dù slot routing và quyền đọc hợp lệ:

~~~text
T0: Primary A nhận SET lesson:101 published
T1: App đọc replica A' trước khi thay đổi replicate
T2: Replica A' trả giá trị cũ
~~~

MOVED/ASK không giải quyết replica lag. Nếu nghiệp vụ yêu cầu read-your-writes hoặc tính nhất quán mạnh hơn, phải quy định read preference, primary reads và cách đối soát.

### 14.3. Những trường hợp kết hợp redirect và replica

- Replica failover trở thành primary: topology/role thay đổi, client phải refresh.
- Client đọc replica không đúng shard: có thể bị redirect tới owner/endpoint được công bố.
- Slot rebalancing: key di chuyển sang một shard khác, read topology cũ có thể gặp MOVED/ASK.
- Client đang giữ `READONLY` state trên connection cũ: khi mở connection mới, không tự giả định trạng thái connection cũ vẫn còn.

Tránh suy rằng một reply `READONLY` hoặc redirect chứng minh replication lag bằng 0. Hai thứ thuộc **routing/control plane** và **data freshness** khác nhau.

## 15. Failover, cấu hình công bố endpoint và bảo mật đường truyền

### 15.1. MOVED cũng có thể xảy ra sau failover

Giả sử slot S do primary A sở hữu, replica A' sao chép A. Khi A mất, cluster có thể promote A' thành primary mới. Client đang cache `S→A` có thể nhận lỗi kết nối, cập nhật topology và chuyển tới A'.

Sau khi có node mới làm owner slot, MOVED có thể được trả bởi một node có thông tin cluster mới hơn. Nhưng **không có bảo đảm client luôn nhận MOVED trước lỗi connection** khi primary cũ đã down. Cần xử lý cả networking, topology refresh, role change và redirect.

### 15.2. Configuration epoch và hội tụ thông tin slot

Redis Cluster dùng metadata/epoch để phối hợp các cấu hình slot ownership và failover. Trong một giai đoạn topology thay đổi, các node có thể biết mapping chưa đồng nhất trong thời gian ngắn.

Vì vậy:

- Một phản hồi MOVED là thông tin route hữu ích từ node trả lời.
- Sau nhiều MOVED lặp lại, nên refresh topology thay vì giữ mãi một entry mới.
- Thông tin cluster trong driver là cache có thể stale.
- Không tự chỉnh node/slot metadata hoặc áp một lệnh `CLUSTER SETSLOT` chỉ vì Java nhận redirect.
- Quan sát `CLUSTER NODES`/`CLUSTER SHARDS` từ các node liên quan khi cần xác minh hội tụ.

### 15.3. Địa chỉ MOVED/ASK phải truy cập được từ client

Một tình huống rất phổ biến với Docker, Kubernetes hoặc NAT:

~~~text
Client kết nối seed 203.0.113.10:7000 thành công
Seed trả MOVED slot 10.10.0.5:6379
Client chạy bên ngoài network không thể kết nối 10.10.0.5
→ Bootstrap OK nhưng command bị timeout sau redirect.
~~~

Đây là **endpoint reachability/announce configuration**, không phải Redis tính sai CRC16. Phải cấu hình node address quảng bá phù hợp hoặc dùng cơ chế mapping/translators được Redis client hỗ trợ. Kiểm thử từ chính network namespace của ứng dụng.

### 15.4. Cluster bus không phải cổng lệnh ứng dụng

Redis Cluster dùng một kênh giao tiếp nội bộ giữa các node (thường gọi **cluster bus**) bên cạnh cổng giao thức client. Trong cấu hình phổ biến, bus port có quan hệ với client port, nhưng có thể cấu hình riêng.

Không gửi lệnh `GET`/`ASKING` tới cluster bus port; đó là sai giao thức. Khi firewall sai, seed node có thể reachable từ app, nhưng các Redis nodes lại không giao tiếp được để duy trì cluster/failover.

### 15.5. ACL và TLS sau redirect

Nếu client mở connection tới node B sau MOVED hoặc ASK:

- B phải cho phép kết nối từ app network.
- TLS mode/certificate của B phải khớp chính sách và được client xác minh.
- Redis ACL user/credentials phải hợp lệ trên B.
- Key patterns và command permissions phải cho phép thao tác tương ứng.
- Không tin redirect trỏ tới một endpoint bên ngoài phạm vi cluster được cấu hình mà không kiểm soát trust/network.

Đối với client tự viết, việc tự parse redirect rồi kết nối tới địa chỉ tùy ý có thể tạo rủi ro bảo mật. Ưu tiên thư viện chuẩn với cấu hình endpoint, certificate, credential và timeout nhất quán.

### 15.6. Không biến credential lỗi thành retry storm

Nếu node B từ chối do `NOAUTH` hoặc `NOPERM`, retry `ASKING`/`GET` hàng trăm lần/giây không giải quyết được. Cần phân loại lỗi configuration, cảnh báo và sửa ACL/TLS theo quy trình.

Không đặt password trong tên key, exception log hoặc ghi nguyên văn URI Redis có credential vào telemetry.

## 16. Giám sát MOVED, ASK và quá trình tái phân bố slot

### 16.1. Metrics cấp client

| Metric gợi ý | Diễn giải | Khi tăng bất thường |
|---|---|---|
| `cluster_moved_total` | Số MOVED mà client nhận | Slot cache cũ, topology đổi/failover |
| `cluster_ask_total` | Số ASK | Resharding hoặc migration kéo dài |
| `cluster_tryagain_total` | Lệnh gặp TRYAGAIN | Migration và multi-key contention |
| `cluster_crossslot_total` | Lệnh bị CROSSSLOT | Thiết kế key/command sai |
| `cluster_redirect_limit_total` | Vượt số lần redirect cho phép | Topology churn, endpoint lỗi |
| `cluster_topology_refresh_total` | Số lần refresh metadata | Có thể bị refresh storm |
| `cluster_node_connect_failures` | Không kết nối được node sau routing | Network, announce, TLS/ACL |
| `cluster_command_timeout_total` | Lệnh hết timeout | Tải, failover, connection issue |
| `cluster_asking_errors` | Lỗi ASKING hoặc command sau ASKING | Client protocol, importing state |
| `cluster_redis_readonly_errors` | Write nhầm replica | Stale role/route |
| `cluster_client_p95_p99_latency` | Tail latency ứng dụng | Redirect, pool wait hoặc server load |

Tên metric chỉ là **đề xuất**; library có thể không xuất toàn bộ chỉ số này trực tiếp. Có thể dùng instrumentation wrapper, tracing và structured logs, nhưng không log payload nhạy cảm.

### 16.2. Các lệnh chẩn đoán cấp server

Với quyền ACL phù hợp:

~~~redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SLOTS
CLUSTER SHARDS
CLUSTER KEYSLOT app:{course42}:views
INFO replication
INFO commandstats
INFO clients
SLOWLOG GET 10
LATENCY LATEST
~~~

Cách diễn giải:

- `CLUSTER INFO`: cluster state, phân bổ slot, thống kê liên quan theo version.
- `CLUSTER NODES`: node identity/flags, slot ranges, migration state.
- `CLUSTER SLOTS/SHARDS`: topology từ góc nhìn node đang hỏi.
- `CLUSTER KEYSLOT`: xác minh slot của key và hash tag.
- `INFO replication`: role của node và replica lag.
- `INFO commandstats`: tần suất/chi phí command, không tự thay metric redirect ở client.
- `SLOWLOG`: thời gian xử lý trên Redis; không tính toàn bộ RTT hoặc thời gian chờ pool.
- `LATENCY LATEST`: sự kiện latency khi monitor đã được cấu hình.

### 16.3. Phân biệt hành vi bình thường với sự cố

Một đợt `MOVED` ngắn sau reshard/failover có thể hoàn toàn bình thường nếu client slot cache hội tụ và latency hồi phục. `ASK` có thể xuất hiện khi slot đang migration.

Nhưng các trường hợp sau đáng báo động:

- MOVED liên tục nhiều giờ mà không có maintenance/topology thay đổi.
- ASK kéo dài vì một slot migration bị kẹt.
- TRYAGAIN tăng và làm nhiều transaction/multi-key request hết hạn.
- Client vượt redirect budget hoặc nhận redirect vòng qua nhiều node.
- Driver nhận endpoint không thể kết nối từ network namespace ứng dụng.
- Cluster state FAIL hoặc thiếu slot coverage.
- Số key/giá trị nghiệp vụ sai sau failover hoặc thay đổi topology.

### 16.4. Timeline sự cố nên thu

Một báo cáo tốt có các mốc:

~~~text
09:00  Bắt đầu reshard slot S từ A sang B
09:01  ask_total tăng trên các key đã chuyển
09:03  Một số multi-key request gặp TRYAGAIN
09:05  Quyền sở hữu slot S chuyển sang B
09:05  moved_total tăng rồi giảm khi clients refresh
09:06  p99 quay về ngưỡng bình thường
~~~

Đây là timeline minh họa; cần thay bằng số đo thật của cluster. Nếu `MOVED` không giảm, so sánh cluster topology, client cache policy và endpoint accessibility.

## 17. Độ tin cậy dữ liệu: redirect không phải xác nhận lưu bền

### 17.1. Hai loại sự cố phải tách ra

- **Routing error:** client gửi command tới sai node, nhận MOVED/ASK, rồi route tới đúng node.
- **Unknown write outcome:** client đã gửi command tới node có thẩm quyền nhưng mất reply do timeout/failover.

Trường hợp thứ nhất có thể được driver retry sau redirect theo semantics. Trường hợp thứ hai cần quyết định **idempotency nghiệp vụ**; không được suy rằng không nhận reply tức là chưa có write.

### 17.2. Ví dụ double increment

~~~text
T0  Client gửi INCR app:{course42}:views tới primary A
T1  A tăng counter và gửi replication bất đồng bộ
T2  Client timeout trước khi nhận reply
T3  Client refresh topology, retry INCR tới owner mới
T4  Counter có thể tăng hai lần hoặc write ban đầu bị mất do failover
~~~

Tùy trạng thái replication, không thể chỉ nhìn timeout để chọn retry an toàn. Nếu counter gắn với event ID cần chính xác một lần, dùng idempotency key/protocol và đối soát nguồn sự thật.

### 17.3. Redirection và persistence độc lập

`MOVED` hay `ASK` không nói gì về AOF fsync, RDB snapshot hoặc số replica đã nhận write. Redis Cluster replication thông thường vẫn bất đồng bộ; một primary có thể nhận write rồi fail trước khi replica có dữ liệu.

Thiết kế RPO/RTO bằng persistence, replica topology, backup, reconciliation và hệ thống có thẩm quyền. Không mô tả việc client tự theo MOVED như một bảo đảm “zero data loss”.

### 17.4. TTL và key migration

Khi một key được Redis chuyển qua cơ chế resharding, TTL là một thuộc tính của key cần được bảo toàn theo semantics migration của Redis. Tuy nhiên, key **có thể hết hạn** trong quá trình người dùng theo dõi hoặc retry.

Ví dụ `GET keyS` trả nil sau một `ASK` không tự chứng minh migration làm mất key; có thể do TTL hết, key đã bị xóa, hoặc yêu cầu dùng key khác. Cần kiểm tra state/thời điểm và metrics, không vội sửa cluster topology.

### 17.5. Streams, Lists và các lệnh non-idempotent

Nếu dùng `XADD` tạo event, `LPUSH` thêm job hoặc `INCR` tăng counter, retry sau timeout dễ gây duplicate. Trong một ứng dụng cần xử lý bền vững, Redis Streams với entry IDs/consumer groups, outbox/inbox và request IDs có thể giúp thiết kế phục hồi, nhưng **không tự bảo đảm exactly-once xuyên database/Redis**.

Không coi việc một `XADD` được route đúng slot sau MOVED là bằng chứng event sẽ tồn tại sau mọi failover. Routing và durability phải được kiểm chứng riêng.


## 18. Bài thực hành: MOVED, ASK và định tuyến Redis Cluster

**Môi trường:** một Redis Cluster **lab/staging riêng** có nhiều primary, và nếu cần một replica cho mỗi primary. Những bài chỉ đọc có thể chạy trên cluster test; bài reshard/failover thay đổi topology **không thực hiện trên production**. Không chạy `FLUSHALL`, `CLUSTER SETSLOT`, `CLUSTER ADDSLOTS` hoặc `redis-cli --cluster reshard` trên một hệ thống chia sẻ chỉ để thử bài.

### Bài 1 — Hash slot và cùng tag

Sử dụng:

~~~redis
CLUSTER KEYSLOT app:{course42}:lesson:101
CLUSTER KEYSLOT app:{course42}:views
CLUSTER KEYSLOT app:{course42}:participants
CLUSTER KEYSLOT app:{course77}:lesson:101
~~~

**Yêu cầu:**

1. Chứng minh ba key `course42` cùng slot.
2. Giải thích vì sao việc tính `String.hashCode()` ở Java không tương đương CRC16 Redis.
3. Xác định việc khác hash tag có thể tình cờ cùng slot hay không.
4. Nêu rủi ro nếu toàn bộ khóa học dùng `{global}`.

### Bài 2 — Phác họa slot map

Giả sử có ba primary:

~~~text
A: 0–5500
B: 5501–11000
C: 11001–16383
~~~

**Yêu cầu:** vẽ quá trình `key → hash slot → primary`. Giải thích tại sao sau thêm node Redis di chuyển **quyền sở hữu slot**, không thay CRC16 khi N node thay đổi.

### Bài 3 — Quan sát MOVED với redis-cli thường

1. Kết nối một node Cluster lab bằng `redis-cli` không có `-c`.
2. Dùng `CLUSTER KEYSLOT` để biết key thuộc slot nào.
3. Dùng `CLUSTER SLOTS` để xác định node sở hữu slot.
4. Từ node không sở hữu slot đó, gửi `GET` cho key.
5. Ghi nhận `MOVED slot endpoint`, xác minh owner được chỉ định.

**Yêu cầu:** giải thích vì sao Redis không tự chuyển lệnh GET từ node A qua node B trong connection hiện tại mà trả redirect cho client.

### Bài 4 — Quan sát redirect tự động bằng redis-cli -c

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000
~~~

Trong CLI lab, dùng `GET` trên key thuộc node khác.

**Yêu cầu:** so sánh với Bài 3. CLI `-c` đã xử lý trách nhiệm gì? Vì sao không thể suy từ đó rằng mọi Redis client library mặc định cũng Cluster-aware?

### Bài 5 — ASK trong lúc migration

Dùng một môi trường lab đã có resharding được điều phối đúng, đưa một slot S vào trạng thái MIGRATING ở A và IMPORTING ở B. Không cần tự thao tác lệnh quản trị nếu đã có lab script hoặc cluster operator chuẩn bị.

**Yêu cầu:**

1. Xác minh trạng thái slot bằng output `CLUSTER NODES`.
2. Phân biệt key đã chuyển và key còn ở A.
3. Ghi nhận một trường hợp ASK từ A tới B.
4. Trên **một connection tới B**, gửi `ASKING` rồi command tương ứng.
5. Giải thích tại sao không cập nhật `slotCache[S]=B` chỉ từ ASK.

### Bài 6 — ASKING sai connection

Giả sử:

~~~text
conn1 tới B: ASKING
conn2 tới B: GET keyS
~~~

**Yêu cầu:** dự đoán vì sao có thể nhận redirect thay vì dữ liệu, mô tả cách sửa bằng bảo đảm `ASKING` và command chạy trên cùng connection, đúng thứ tự và không bị command khác chen vào.

### Bài 7 — MOVED sau khi chuyển xong slot

Khi slot S được resharding hoàn tất sang B, giữ một client/slot map cũ `S→A`.

**Yêu cầu:** phân biệt reply MOVED với ASK trước đó, mô tả cập nhật slot cache/refresh topology và lý do không cần `ASKING` khi nhận MOVED.

### Bài 8 — CROSSSLOT và cùng hash tag

Thử (trong lab):

~~~redis
MGET app:{course42}:views app:{course77}:views
MGET app:{course42}:views app:{course42}:lesson:101
~~~

**Yêu cầu:** đo slot của từng key rồi giải thích điều kiện gây CROSSSLOT. Nêu vì sao chuyển lệnh sang primary khác hoặc dùng ASKING không thể tạo transaction hai slot.

### Bài 9 — Multi-key trong giai đoạn rehashing

Thiết kế kịch bản hai key của **cùng slot** nhưng đang ở hai node trong thời gian migration.

**Yêu cầu:** giải thích vì sao một lệnh multi-key có thể gặp `TRYAGAIN`, cách retry bounded và tại sao không được tự chia transaction thành hai lệnh không nguyên tử.

### Bài 10 — Java/JedisCluster

Chạy `ClusterRoutingDemo` với các seed của Redis Cluster lab thật. Kiểm tra `SET`, `INCR` và `GET` trước/sau khi di chuyển một slot trong lab.

**Yêu cầu:** ghi nhận lần refresh/routing, bảo đảm ứng dụng không phải parse chuỗi MOVED thủ công. Phân tích behavior của driver nếu node đích quảng bá địa chỉ không reachable.

### Bài 11 — Timeout khác MOVED

Một client gọi `INCR`; có hai kịch bản:

~~~text
A. Node trả MOVED, client route lại.
B. Primary thực thi INCR rồi mất network reply.
~~~

**Yêu cầu:** giải thích vì sao trường hợp A có redirect response cụ thể còn B là kết quả không rõ. Thiết kế cách chống double increment theo eventId khi cần exactly-once về mặt nghiệp vụ.

### Bài 12 — EVALSHA chuyển node

Client đã `SCRIPT LOAD` một Lua script trên A, slot của key được chuyển sang B, sau đó client gọi `EVALSHA` trên owner mới.

**Yêu cầu:** giải thích khả năng `NOSCRIPT` ở B, cách giữ script source và tải lại đúng node. Nếu dùng Functions, nêu quy trình bảo đảm function library sẵn sàng trên mọi primary.

### Bài 13 — Đọc từ replica

Một client được phép đọc replica qua `READONLY` nhưng replica trễ 200 ms so với primary.

**Yêu cầu:** giải thích vì sao MOVED/ASK không sửa được vấn đề dữ liệu stale; đề xuất read preference cho UI cache so với thao tác kiểm tra số chỗ còn lại.

### Bài 14 — Phân tích lỗi sau failover

Giả sử primary A mất, replica A' được promote nhưng client vẫn có cache cũ và Java báo timeout/`READONLY`/redirect trong vài giây.

**Yêu cầu:** tách vấn đề topology, connection và data consistency; đề xuất metrics cần xem, cách driver reconnect và các request phải reconcile.

### Bài 15 — Redis Cluster trên Docker/Kubernetes

Bootstrap thành công qua seed nhưng `MOVED` trỏ tới IP private không thể truy cập từ app.

**Yêu cầu:** xác định đây là lỗi endpoint announce/network; lập checklist DNS, cluster-announce, port, TLS và routing. Không sửa bằng cách tăng max redirects vô hạn.

### Bài 16 — Thiết kế kiểm thử tổng hợp

Tạo 1.000 key lab phân tán nhiều slot, phát read/write hợp lệ trong lúc reshard một slot theo quy trình thử nghiệm. Ghi metrics:

~~~text
MOVED count, ASK count, TRYAGAIN count
Redirect limit errors, topology refresh count
p50 / p95 / p99 client latency
Connection failures / timeout
Data invariant violations
~~~

**Điều kiện PASS:** thao tác đã hoàn tất có kết quả hợp lệ; không có vòng redirect vô hạn, không có lost/double write do ứng dụng retry sai, và các invariant được kiểm tra so với nguồn dữ liệu phù hợp.

## 19. Câu hỏi tự kiểm tra

1. Redis Cluster có bao nhiêu hash slot và chúng được đánh số từ đâu đến đâu?
2. Công thức CRC16 modulo 16384 dùng với dữ liệu nào của key?
3. Hash tag trong tên key giúp giải quyết tình huống multi-key nào?
4. Hai hash tag khác nhau có chắc chắn vào hai slot khác nhau không?
5. `CLUSTER KEYSLOT`, `CLUSTER SLOTS` và `CLUSTER SHARDS` phục vụ những mục đích khác nhau thế nào?
6. Slot map trong Cluster client là dữ liệu cấu hình cố định hay cache có thể stale?
7. Vì sao sau khi resharding hoàn tất, client có thể nhận `MOVED`?
8. Một `-MOVED 12830 B:6379` có nghĩa gì?
9. Sau MOVED, client nên cập nhật slot map như thế nào?
10. Tại sao không gửi `ASKING` chỉ vì gặp MOVED?
11. `ASK` có ý nghĩa ngắn hạn nào khi slot đang di chuyển?
12. Vì sao client **không** cập nhật owner slot lâu dài chỉ do ASK?
13. `ASKING` phải được gửi tới node nào và trên connection nào?
14. Nếu `ASKING` chạy trên conn1 nhưng lệnh GET trên conn2 thì có vấn đề gì?
15. `MIGRATING` ở nguồn và `IMPORTING` ở đích khác nhau thế nào?
16. Trong migration, tại sao A có thể xử lý key1 nhưng trả ASK với key2 cùng slot?
17. Sau finalization, A có thể trả MOVED thay vì ASK trong điều kiện nào?
18. Vì sao một node B đang IMPORTING không tự trở thành slot owner chính thức?
19. `redis-cli -c` khác redis-cli thường ra sao?
20. Vì sao lỗi CROSSSLOT không thể được sửa chỉ bằng cách đổi IP node?
21. Khi nào có thể xuất hiện TRYAGAIN trong lúc slot rehashing?
22. Vì sao CLUSTERDOWN không đồng nghĩa một MOVED redirect?
23. JedisCluster giúp gì mà một Jedis connection standalone không giải quyết mặc định?
24. Dùng connection pool sai cách có thể làm hỏng giao thức ASKING như thế nào?
25. Nếu client gọi `MGET` qua hai slot bằng hai GET riêng, có snapshot nguyên tử không?
26. WATCH/MULTI/EXEC có thể tự chuyển state giữa hai connection khi redirect không?
27. Lua/EVALSHA và Redis Functions có thể gặp vấn đề gì khi chuyển sang node mới?
28. Replica read với READONLY có bảo đảm giá trị mới nhất không?
29. Redis Cluster failover ảnh hưởng slot cache và role/node routing như thế nào?
30. Khi MOVE/ASK target không reachable từ Kubernetes pod, cần kiểm tra cấu hình nào?
31. Vì sao retry `INCR` sau timeout có thể gây double write?
32. Có thể khẳng định dữ liệu không mất chỉ vì client xử lý MOVED thành công không?
33. Vì sao metrics ASK có thể tăng khi resharding, còn MOVED tăng khi slot owner đổi?
34. Có nên gọi `CLUSTER SETSLOT` trên production để “sửa” một MOVED error của app không?
35. Những tiêu chí nào chứng minh một client phục hồi chính xác sau resharding/failover?

## 20. Tổng kết và checklist xử lý redirect

| Triệu chứng hoặc yêu cầu | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `MOVED slot target` | Slot owner được chỉ về node khác | Route lại, update/refresh slot map |
| `ASK slot target` | Lệnh tạm sang importing node | `ASKING` rồi command trên **cùng connection**; giữ slot map |
| `CROSSSLOT` | Các key trong command khác slot | Sửa key design/command, không auto redirect |
| `TRYAGAIN` | Trạng thái tạm trong migration hoặc trường hợp tương ứng | Retry có giới hạn, quan sát reshard |
| `CLUSTERDOWN` | Cluster không sẵn sàng theo cấu hình | Kiểm tra cluster health/slots/nodes |
| `READONLY` khi ghi | Gửi write nhầm replica | Refresh primary routing/role |
| `NOSCRIPT` ở node đích | Script cache không có SHA | Tải source lại hoặc triển khai Functions |
| Network timeout | Command có thể đã chạy hoặc chưa | Không retry non-idempotent mù quáng |
| MOVED liên tục | Slot cache stale hoặc topology/endpoint lỗi | Refresh mapping, điều tra cluster state |
| ASK kéo dài bất thường | Migration có thể bị kẹt | Kiểm tra MIGRATING/IMPORTING và runbook |
| Bootstrap OK nhưng redirect timeout | Announced endpoint không reachable | Kiểm tra network, NAT, TLS, DNS |
| Replica trả state cũ | Replication lag | Quy định read preference, đối soát |

### Checklist trước khi đưa Java client vào production

- [ ] Dùng Cluster-aware driver đã kiểm thử với version Redis/Jedis/Lettuce hiện tại.
- [ ] Bootstrap từ nhiều seed endpoints hợp lệ.
- [ ] Tính và route slot đúng, có hỗ trợ hash tag.
- [ ] MOVED cập nhật/refresh topology; ASK gửi ASKING trên đúng connection và không đổi slot owner lâu dài.
- [ ] Có redirect budget, connect timeout, command timeout và cơ chế topology refresh không gây storm.
- [ ] ACL/TLS/endpoint của **mọi primary/replica mục tiêu** truy cập được từ ứng dụng.
- [ ] Các key cần multi-key operation được thiết kế cùng slot.
- [ ] Có xử lý TRYAGAIN, CROSSSLOT, CLUSTERDOWN và lỗi connection rõ ràng.
- [ ] Retry non-idempotent được bảo vệ bằng idempotency/reconciliation ở nghiệp vụ.
- [ ] Script/Function sẵn sàng trên những node có thể nhận key sau migration.
- [ ] Quan sát MOVED/ASK counts, p95/p99, topology refresh và retry failures.
- [ ] Đã test resharding, failover và node endpoint discovery trong môi trường lab.
- [ ] Đã xác định RPO/RTO và cách đối soát Redis state sau failover.

**Ghi nhớ:** Redis Cluster dùng **16.384 hash slots**, còn client giữ một **bảng định tuyến có thể cũ**. `MOVED` hướng dẫn cập nhật/refresh chủ sở hữu slot. `ASK` chỉ hướng dẫn gửi **lệnh hiện tại** sang importing node và yêu cầu `ASKING` ngay trước command trên **cùng connection**; không cập nhật slot map chỉ vì ASK. Khi cluster reshard hoặc failover, driver phải xử lý redirect có giới hạn và làm mới topology. **Routing đúng không phải bảo đảm durability hoặc exactly-once**: timeout, replica lag, multi-key migration và giới hạn transaction xuyên slot vẫn cần thiết kế ở lớp ứng dụng.
