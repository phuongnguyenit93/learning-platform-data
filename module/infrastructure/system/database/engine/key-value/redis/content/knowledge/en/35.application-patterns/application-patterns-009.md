# Redlock: giả định, đánh đổi và điều kiện lựa chọn

## 1. Mục tiêu bài học và bài toán thực tế

Trong nhiều ứng dụng Java, nhiều tiến trình có thể đồng thời muốn xử lý **cùng một tài nguyên**: sinh báo cáo theo ngày, làm mới cache cho một sản phẩm, gửi một tác vụ nền hoặc đồng bộ dữ liệu sang hệ thống khác. Redis thường được dùng để tạo một **distributed lock** nhằm giảm khả năng hai tiến trình cùng thực hiện công việc.

Một câu lệnh `SET lock:key token NX PX ttl` có thể cấp **khóa có thời hạn (lease)** trên một Redis server. Nếu yêu cầu chịu được lỗi của server giữ khóa, một số hệ thống cân nhắc **Redlock**: thử đặt cùng một khóa lên nhiều Redis master độc lập và chỉ coi là giữ khóa khi chiếm được **đa số** trong một khoảng thời gian đủ ngắn.

Redlock gây tranh luận vì nó dựa trên các giả định về **thời gian, độ trễ, đồng hồ và giới hạn thời gian thực thi**. Khóa còn hiệu lực ở thời điểm T không tự làm cho tiến trình cũ dừng gửi lệnh ghi ở thời điểm T+1. Khi quyết định dùng Redlock, phải phân biệt bài toán **giảm công việc trùng** với bài toán **bảo đảm tính đúng đắn của dữ liệu**.

Bài học thuộc chương **Mẫu ứng dụng** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Ta vận dụng kiến thức về Redis String, TTL, replication, Sentinel/Cluster, transaction, Java client và chẩn đoán lỗi để hiểu đúng cơ chế và giới hạn của Redlock.

Sau bài học, người học có thể:

1. Cài đặt nguyên lý khóa một Redis instance bằng `SET NX PX`, token riêng và mở khóa có kiểm tra token.
2. Trình bày thuật toán Redlock với N Redis master độc lập, quorum, thời gian lấy khóa và thời gian hiệu lực còn lại.
3. Chỉ rõ giả định về clock drift, thời gian dừng tiến trình, độ trễ mạng, crash/restart và persistence.
4. Phân tích vì sao token mở khóa ngẫu nhiên **khác** fencing token tăng đơn điệu; khi nào cần cơ chế fencing ở đích ghi.
5. Phân biệt Redlock với khóa DB, optimistic concurrency, hàng đợi công việc và hệ thống điều phối dùng consensus.
6. Thiết kế tiêu chí lựa chọn, bài kiểm thử lỗi, giám sát và runbook phù hợp với mức rủi ro nghiệp vụ.

## 2. Trước khi chọn khóa: cần bảo vệ điều gì?

Hãy xét hai nhiệm vụ cùng “không muốn chạy trùng” nhưng hậu quả khác nhau.

**Tình huống A — Tối ưu hiệu suất:** mỗi phút có một worker làm mới cache bảng xếp hạng. Nếu hai worker cùng chạy, Redis và database nguồn chịu thêm tải, nhưng kết quả có thể được xây lại từ nguồn dữ liệu có thẩm quyền. Khóa giúp **tránh tính toán trùng**, thất bại của khóa chủ yếu gây tốn tài nguyên.

**Tình huống B — Bảo vệ dữ liệu:** hai worker nhận lệnh trừ tiền hoặc cấp một vé duy nhất. Nếu cùng thao tác, có thể tạo hai lần ghi hoặc vi phạm invariant, gây thiệt hại không thể sửa bằng cách “đợi TTL hết”. Ở đây **tính đúng đắn** phải được thực thi tại nguồn dữ liệu hoặc đích nhận side effect, chẳng hạn transaction, unique constraint, compare-and-swap (CAS), version/fencing hoặc idempotency key.

| Thuộc tính | Khóa để tối ưu hiệu suất (*efficiency*) | Khóa để bảo vệ tính đúng đắn (*correctness*) |
|---|---|---|
| Mục đích | Tránh nhiều worker làm cùng một việc | Không cho thao tác trễ/cũ vi phạm invariant |
| Khi hai worker tình cờ cùng chạy | Tốn CPU, network, DB; có thể chấp nhận | Có thể làm sai dữ liệu hoặc side effect |
| Có thể chấp nhận khóa đôi lúc thất bại? | Nếu đo được và có giới hạn tải | Thông thường không |
| Thiết kế trọng tâm | TTL, singleflight, retry, tải, chi phí vận hành | Invariant ở đích ghi, fencing, transaction, idempotency |
| Kiểm thử | Không bùng tải, kết quả có thể tính lại | Stale holder bị từ chối ngay cả sau GC pause và timeout |

**Nguyên tắc đầu tiên:** xác định invariant trước khi chọn Redlock. Nếu hệ thống không chỉ ra điều kiện gì phải luôn đúng khi hai worker cùng chạy, nó khó chứng minh một cơ chế khóa có đủ bảo đảm hay không.

Ví dụ invariant cụ thể:

- “Một báo cáo chỉ cần có **một bản hợp lệ** cho cặp `tenantId/date`.” Có thể giải bằng unique constraint và upsert.
- “Số dư không được âm.” Phải kiểm soát trong giao dịch ledger/DB, không chỉ bằng Redis lease.
- “Một job có thể chạy lại nhưng kết quả được commit đúng một lần.” Cần idempotency và conditional commit.
- “Chỉ tối đa một worker warmup cùng một cache key trong đa số thời gian.” Redis lock đơn giản có thể đủ.

## 3. Khóa một Redis instance: nền tảng của Redlock

### 3.1. Lấy khóa đúng bằng một lệnh

Mẫu cốt lõi:

```redis
SET lock:report:tenant7:2026-11-29 7f6d2f8e8cb24d4cb9a15d4d68c3a31f NX PX 30000
```

Trong đó:

- `lock:report:tenant7:2026-11-29` là tên tài nguyên cần loại trừ lẫn nhau.
- Giá trị dài là **token ngẫu nhiên duy nhất cho lần thử lấy khóa**; mỗi lần thử mới tạo token mới.
- `NX` chỉ ghi khi khóa chưa tồn tại.
- `PX 30000` đặt TTL 30.000 ms, giúp khóa tự hết hạn nếu client crash.
- Kết quả `OK` nghĩa là đã ghi key; trả null/nil nghĩa là khóa đã tồn tại, request không được coi là giữ khóa.

Không tách `SETNX` và `EXPIRE` thành hai bước để lấy khóa. Nếu tiến trình crash sau bước đầu, key có thể tồn tại vô hạn do chưa được đặt TTL. `SET ... NX PX ...` thực hiện kiểm tra, ghi và đặt TTL trong một lệnh Redis.

**Token phải khác nhau giữa các lần lấy khóa**, kể cả cùng một process và cùng resource. Có thể dùng SecureRandom 128 bit trở lên trong Java; không dùng chuỗi cố định như `"locked"` hay mỗi owner chỉ có một token dùng vĩnh viễn.

### 3.2. Mở khóa phải so token

Sai:

```redis
DEL lock:report:tenant7:2026-11-29
```

Nếu client A từng giữ khóa nhưng TTL đã hết, B có thể lấy khóa mới cùng key. A gọi `DEL` muộn sẽ xóa khóa của B. Đúng hơn là **chỉ xóa nếu giá trị vẫn bằng token A**.

Lua dùng được trên nhiều bản Redis:

```lua
-- KEYS[1]: tên khóa
-- ARGV[1]: token do lần acquire này tạo
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

`GET` và `DEL` trong script được thực thi nguyên tử đối với các lệnh Redis trên server. Trên Redis 8.4 trở lên, tài liệu Redis còn giới thiệu `DELEX key IFEQ token` cho kiểu xóa có điều kiện; kiểm tra khả năng hỗ trợ trước khi dùng, vì nhiều hệ thống chạy bản cũ.

**Mở khóa an toàn không đồng nghĩa giữ được khóa mãi mãi.** So token ngăn A vô tình xóa khóa của B sau khi A hết hạn. Nó không ngăn A tiếp tục ghi vào SQL, HTTP API, object storage hoặc hệ thống khác sau khi lease hết hạn.

### 3.3. Những gì khóa một instance thực sự bảo đảm

Trong thời gian một key còn tồn tại trên **Redis instance đó**, các lần `SET NX` khác không thể đồng thời chiếm cùng key. Tuy nhiên:

- TTL hết hạn trong lúc client đang làm việc thì client khác có thể lấy khóa.
- Redis instance crash và mất lock key vì không có persistence/đã failover có thể khiến client khác lấy khóa khi client cũ còn chạy.
- Chương trình có thể bị pause lâu do GC, scheduler, stop-the-world, network hoặc breakpoint.
- Nếu ứng dụng truy cập Redis qua replica/Sentinel và primary đổi vai trò, tính chất replication bất đồng bộ cần được xem xét.
- Khóa một instance là một **lease có điều kiện**, không phải transaction xuyên Redis và tài nguyên được bảo vệ.

Đối với tác vụ chỉ nhằm giảm cache stampede, các giới hạn này có thể là đánh đổi hợp lý. Đối với thao tác tiền, khóa này không được coi là hàng rào tính đúng đắn duy nhất.

## 4. Vì sao khóa trên primary + replica/Sentinel chưa tương đương Redlock?

Giả sử một Redis primary P sao chép bất đồng bộ sang replica R:

```text
Client A               Redis P               Redis R
   |                      |                      |
   |-- SET lock NX PX --->|                      |
   |<------- OK ----------|                      |
   |                      X crash                |
   |                        (chưa replicate)     |
   |                                             |
   |                         R được promote      |
Client B                 sang primary mới        |
   |-------------------------------------------->|
   |-- SET cùng lock NX PX --------------------->|
   |<-------------------- OK --------------------|
```

A vẫn nghĩ mình có khóa, còn B cũng được cấp khóa vì replica mới **không có key của A**. Hai client có thể cùng xử lý. Đây là rủi ro rõ khi dùng failover bất đồng bộ như cơ chế bảo đảm khóa.

Redis Cluster cũng không tự biến một key phân bố trên master/replica thành Redlock: Cluster quản lý hash slot và failover theo shard; nó không thực hiện phép kiểm tra đa số cho cùng khóa trên năm Redis master độc lập.

**Redlock** được đề xuất để giảm rủi ro từ một Redis node duy nhất bằng cách cố gắng lấy khóa trên nhiều **Redis master độc lập**, không nhân bản khóa qua một primary/replica thành một hệ thống bỏ phiếu.

## 5. Redlock hoạt động như thế nào?

### 5.1. Kiến trúc N master độc lập

Ví dụ chuẩn thường dùng **5 Redis master độc lập** (R1–R5), không dựa trên replication để tạo quorum:

```text
                 Java worker A
                       |
           cùng key + cùng random token
                       |
          +------------+------------+
          |            |            |
         R1           R2           R3
          |            |            |
         R4           R5           (độc lập)

  Số Redis master: N = 5
  Quorum: floor(N/2) + 1 = 3
  Ví dụ: lấy thành công trên R1, R3, R5 -> đạt đa số.
```

Nên đặt chúng trên các failure domain thực sự độc lập theo mục tiêu hạ tầng. Có 5 container cùng một host không giúp chịu lỗi host. Nếu đặt trong ba AZ, tính phân bố 2–2–1 và xác nhận trường hợp mất một AZ vẫn còn ít nhất 3 node **có kết nối**; latency giữa AZ là chi phí cần đo.

Nói “năm master” ở đây **không có nghĩa tạo một Redis Cluster năm master rồi dùng một key cùng hash slot**. Redis Cluster sẽ định tuyến key tới một owner shard; quorum Redlock được tính giữa những hệ thống Redis độc lập, mỗi hệ thống tự lưu **cùng tên lock key**.

### 5.2. Quy trình acquire

Giả sử:

- Lock resource: `lock:daily-report:tenant7`.
- N = 5, quorum = 3.
- TTL được đề xuất sau khi cân đối workload: `T = 10.000 ms`.
- Token: một giá trị đủ ngẫu nhiên tạo mới cho lần attempt.
- Mỗi lần kết nối phải có timeout nhỏ hơn đáng kể so với TTL.

Quy trình:

1. Ghi nhận thời điểm bắt đầu bằng đồng hồ đo **khoảng thời gian đơn điệu ở phía client**, chẳng hạn `System.nanoTime()` trong Java.
2. Thử `SET resource token NX PX T` trên **cả 5 master** với cùng resource/token; ưu tiên gửi song song và đặt connect/command timeout ngắn, có giới hạn.
3. Đếm các lệnh trả `OK` thực sự. Nếu ít nhất 3 node thành công và tổng thời gian acquire **nhỏ hơn TTL**, mới xem xét coi là đã chiếm khóa.
4. Tính thời gian hiệu lực **còn lại**, trừ thời gian đã tiêu tốn và biên an toàn cho clock drift/độ trễ; nếu không còn đủ thời gian thực hiện việc, **không coi là acquire hợp lệ**.
5. Nếu thất bại (thiếu quorum, hết thời gian, lỗi, validity không đủ), cố gắng release trên **tất cả các master**, kể cả node từng timeout/không rõ kết quả, bằng token riêng. Retry sau delay ngẫu nhiên có giới hạn nếu nghiệp vụ cho phép.
6. Khi xử lý xong trong thời hạn, release có so token trên tất cả node; quan sát lỗi release và để TTL trở thành giới hạn tối đa cho lock bị bỏ lại.

**Quan trọng khi dùng async:** timeout ở phía Java không chứng minh server chưa xử lý lệnh. Một request SET có thể còn đang truyền hoặc hoàn tất sau khi caller nhận timeout; client phải quản lý các request đang bay, cleanup an toàn và giới hạn dư lượng lock tới TTL. Không chỉ cancel Future rồi kết luận request không thể ghi Redis.

### 5.3. Điều kiện đa số và thời hạn hợp lệ

Gọi:

- `N`: số master độc lập.
- `Q = floor(N/2) + 1`: quorum.
- `T`: TTL được gửi cùng SET.
- `E`: thời gian từ trước lần thử đầu tiên đến khi quyết định đã nhận đủ kết quả.
- `D`: phần biên an toàn dành cho clock drift và sai số thời gian.

Một phép ước lượng bảo thủ thường được trình bày dưới dạng:

\[
\text{MIN\_VALIDITY} = T - E - D.
\]

Client chỉ nên bắt đầu tác vụ khi:

\[
\text{successCount} \ge Q,\quad E < T,\quad
\text{MIN\_VALIDITY} > \text{thời gian cần thiết + biên xử lý}.
\]

Ví dụ minh họa:

| Tham số | Giá trị |
|---|---|
| N, Q | 5, 3 |
| TTL T | 10.000 ms |
| Acquire elapsed E | 280 ms |
| Drift/safety budget D | 120 ms (giả định minh họa) |
| Validity còn lại theo mô hình | 9.600 ms |

Nếu tác vụ thực tế có thể kéo dài 20 giây, TTL 10 giây không phù hợp dù đạt quorum. Con số D **không phải hằng số an toàn mặc định**: phải xem giả định về đồng hồ Redis, thời gian mạng, pause, phản ứng client và chính sách expire trong hệ thống thật.

### 5.4. Vì sao giao nhau của đa số có ý nghĩa?

Với N=5, hai tập mỗi tập có ít nhất 3 phần tử luôn có giao nhau. Nếu client A đang giữ key với token A trên 3 master, client B khó lấy đủ 3 lệnh `SET NX` thành công **khi các key đó vẫn còn hiệu lực**: ít nhất một master mà B cần dùng đã có khóa của A.

Luận cứ đó **phụ thuộc điều kiện thời gian và trạng thái node**. Nếu key hết TTL, server bị reset clock, node crash rồi khởi động mất lock key, hoặc client A vẫn làm việc sau khoảng validity, giao nhau về mặt tổ hợp không đủ bảo vệ resource khỏi hai thao tác thực thi đồng thời.

## 6. Các giả định mà Redlock cần

Đây là phần quan trọng nhất khi đánh giá Redlock. Một giải pháp chỉ đúng trong mô hình giả định của nó.

| Giả định/điều kiện | Vì sao cần | Nếu bị vi phạm |
|---|---|---|
| N Redis master độc lập | Lỗi một master không được làm mất bản lock ở đa số cùng lúc | Sự cố chung có thể xóa nhiều lock hoặc làm mất quorum |
| Các thao tác SET nhận timeout có giới hạn | Client biết acquire có đủ nhanh so với TTL | Lấy “quorum” quá muộn khi lock gần hết hạn |
| Đồng hồ tiến với sai số bị chặn | Các key TTL tồn tại trong khoảng gần với mô hình validity | Expiration sớm/muộn, khả năng khóa chồng lấn |
| Công việc hoàn thành trong validity hoặc dừng đúng hạn | Không có client cũ tiếp tục ghi khi client mới đã được cấp lock | Stale holder và client mới có thể cùng tác động resource |
| Token của mỗi attempt là duy nhất | Không xóa khóa của người khác; phân biệt owner cũ/mới | Release nhầm và không truy vết được ownership |
| Client xử lý retry, timeout và partial success | Không diễn giải timeout thành “chắc chắn không có khóa” | Key treo đến TTL, tranh chấp tăng, khả năng lỗi khó đo |
| Restart/durability của master được quản trị | Không cho node mất lock key rồi tái nhập quorum quá sớm | Hai client có thể đạt quorum trong các thời đoạn chồng nhau |
| Ứng dụng chấp nhận giới hạn của lease | Lock chỉ là cơ chế phối hợp có thời hạn | Dùng làm bảo đảm correctness mà không có hàng rào cuối |

### 6.1. Đồng hồ client và đồng hồ Redis không giống nhau

Trong Java, `System.nanoTime()` phù hợp để đo **elapsed time trên cùng tiến trình** vì mục đích là khoảng thời gian. Tuy nhiên, Redis key expiration phụ thuộc cơ chế thời gian của Redis server; không nên suy rằng việc đo bằng đồng hồ đơn điệu ở client làm cho TTL trên mọi server cũng hoàn toàn miễn nhiễm với thay đổi wall clock.

Tài liệu Redis hiện cảnh báo cơ chế expire không dựa hoàn toàn trên đồng hồ đơn điệu; dịch chuyển wall clock có thể ảnh hưởng tới lập luận về Redlock. Đồng bộ NTP, hạn chế thay đổi giờ thủ công và giám sát clock là **biện pháp giảm rủi ro**, không phải chứng minh tuyệt đối rằng mọi lease luôn an toàn.

### 6.2. Network partition không phải trường hợp “cứ đa số là đủ”

Quorum giúp giảm nguy cơ hai nhóm độc lập đồng thời chiếm đa số khi các lock key còn sống đúng thời hạn. Nhưng nếu client kết nối chập chờn, SET/DEL timeout, đồng hồ server đổi, hoặc worker bị pause và làm việc tiếp sau validity, kết luận “đã chiếm quorum” trong quá khứ không cho phép nó tiếp tục làm việc vô hạn.

Client phải dùng **deadline địa phương** và kiểm tra quyền thực thi tại thời điểm thật sự tạo side effect. Khi vượt deadline, nguyên tắc an toàn là dừng tác vụ hoặc chuyển sang bước chỉ được đích ghi chấp nhận nếu có version/fencing hợp lệ.

### 6.3. Crash, persistence và restart

Giả sử A lấy khóa thành công trên R1/R2/R3 trong 30 giây. R1/R2/R3 crash rồi khởi động mất lock key trước khi 30 giây trôi qua. B có thể chiếm quorum mới trong khi A chưa biết điều gì xảy ra.

Vì vậy:

- Không giả định một node restart giữ nguyên lock nếu persistence chưa chứng minh điều đó.
- Kiểm tra AOF/RDB/fsync, filesystem, đường khởi động, tái tham gia quorum và vùng lỗi.
- Có thể dùng chính sách **delayed restart/quarantine** để node mất trạng thái lock không tham gia đáp ứng acquire mới trước khi mọi lease cũ có thể đã hết hạn, theo mô hình thời gian được bảo vệ.
- Nếu cần bảo đảm correctness chặt trong mọi lỗi persistence/network/clock, phải dùng phương án có cơ chế đồng thuận/fencing tương ứng; Redlock không thay thế được.

Các chi tiết restart/durability phải tham chiếu tài liệu Redis và phiên bản triển khai; backup dữ liệu ứng dụng của Redis không đồng nghĩa phục hồi đúng trạng thái lease tại mọi thời điểm.

## 7. Phản ví dụ kinh điển: tiến trình A bị pause

Giả sử A lấy được khóa với TTL 30 giây, bắt đầu chuẩn bị ghi một file:

| Thời điểm | Worker A | Worker B | Tài nguyên |
|---|---|---|---|
| T=0 | A đạt quorum, nhận lock token ngẫu nhiên A | | File v1 |
| T=2 | A đọc file v1 và tính kết quả; Java bị GC pause | | File v1 |
| T=30+ | Lease A hết hạn | | File v1 |
| T=31 | Vẫn bị pause | B đạt quorum, nhận token B | File v1 |
| T=33 | | B ghi file v2 | File v2 |
| T=40 | A tiếp tục, gửi lệnh ghi đã chuẩn bị từ v1 | | **Có thể bị ghi đè bởi A** |

Trong thời điểm B lấy khóa, A có thể vẫn đang tồn tại, vẫn còn connection tới hệ thống lưu trữ và vẫn có quyền gọi API. Redis không có cách tự chặn yêu cầu ghi đang rời khỏi A.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Nhóm Redis master
    participant S as Storage / DB
    participant B as Worker B
    A->>R: Acquire Redlock token A, TTL 30s
    R-->>A: Quorum OK, validity > 0
    A->>S: Đọc trạng thái cũ
    Note over A: Pause dài hơn validity
    Note over R: Token A hết TTL
    B->>R: Acquire token B
    R-->>B: Quorum OK
    B->>S: Ghi kết quả B
    Note over A: A chạy lại sau pause
    A->>S: Ghi kết quả cũ A
    Note over S: Nếu không có CAS/fencing, A có thể ghi đè B
```

Nếu A gọi release bằng Lua kiểm token, nó **không xóa** khóa B. Đó là đúng về mặt quản lý lock. Nhưng hành động ghi stale của A vẫn có thể đã xảy ra.

**Kết luận kỹ thuật:** token ngẫu nhiên chứng minh *đúng người được quyền release key hiện tại*; nó không chứng minh *được phép ghi vào tài nguyên bên ngoài Redis ở thời điểm hiện tại*.

## 8. Fencing token: hàng rào ở đích ghi

### 8.1. Khác biệt giữa hai loại token

| Token ngẫu nhiên của Redlock | Fencing token |
|---|---|
| Mục đích: nhận diện một attempt để release an toàn | Mục đích: chống holder cũ ghi muộn sau holder mới |
| Ví dụ: `a63c...`, `b821...` | Ví dụ: 101, 102, 103 |
| Độc nhất, khó trùng | **Tăng đơn điệu** theo thứ tự cấp quyền được chấp nhận |
| Không cho biết attempt nào mới hơn | Cho biết attempt nào có thứ tự cao hơn |
| Được dùng bởi lệnh compare-and-delete | Phải được kiểm tra và lưu bởi **resource/server đích** |
| Redlock tự cấp random token được | Redlock bản cơ bản **không tự sinh** fencing token bền vững, có thứ tự tuyệt đối |

Ví dụ một tài nguyên lưu trường `last_fence = 102`. Worker A có fence 101 đến trễ và yêu cầu ghi. Server đích kiểm tra:

```text
if request.fence < resource.last_fence:
    reject stale write
else:
    apply write according to domain rules
    resource.last_fence = request.fence
```

Điều kiện so sánh phải được thực hiện **nguyên tử cùng thao tác cập nhật resource**. Kiểm fence ở một API gateway rồi gửi lệnh ghi riêng sang DB có thể lại tạo race giữa kiểm tra và ghi. Cần hiểu rõ cách xử lý fence bằng transactional DB update, object metadata CAS hoặc resource server có kiểm soát tương tự.

### 8.2. Ví dụ SQL bảo vệ kết quả của job

Giả sử bảng `report_state` chứa:

```sql
CREATE TABLE report_state (
    report_id TEXT PRIMARY KEY,
    latest_fence BIGINT NOT NULL,
    status TEXT NOT NULL,
    payload JSONB
);
```

Worker mang fence 102 muốn ghi report; câu lệnh minh họa cho PostgreSQL:

```sql
UPDATE report_state
SET latest_fence = :fence,
    status = :status,
    payload = CAST(:payload AS jsonb)
WHERE report_id = :report_id
  AND latest_fence < :fence;
```

Nếu A có fence 101 đến sau khi B đã ghi fence 102, số hàng cập nhật của A bằng 0: đích ghi **từ chối stale worker**.

**Điều kiện:** fence phải được cấp theo thứ tự tăng đơn điệu có thẩm quyền, không tự lấy `INCR` từ một Redis đơn lẻ bất đồng bộ rồi tuyên bố an toàn dưới mọi failover. Việc phát fence tin cậy thường cần một nguồn thứ tự bền vững, transactional DB sequence/row hoặc hệ thống điều phối có consensus. Nếu đã cần và có nguồn này, nên cân nhắc liệu xử lý toàn bộ concurrency tại DB có đơn giản hơn Redlock hay không.

Mẫu SQL còn yêu cầu định nghĩa nghiệp vụ khi fence bằng nhau, khi report chưa tồn tại và khi worker lỗi giữa các bước. Không phải cứ có trường số là tự động giải quyết được mọi side effect.

### 8.3. Fencing cũng có điều kiện

Fencing hiệu quả khi **mọi thao tác ảnh hưởng resource đều đi qua đích có kiểm fence**, kể cả tác vụ batch và job quản trị. Nếu một đường ghi bypass kiểm tra, worker cũ vẫn có thể cập nhật dữ liệu.

Với email gửi ra ngoài hoặc yêu cầu thanh toán tới bên thứ ba, có thể không tồn tại API nhận fencing token. Khi đó dùng **idempotency key do đích hỗ trợ**, unique constraint và workflow trạng thái tại hệ thống có thẩm quyền. Không coi Redlock là cách bảo đảm một email/chuyển tiền “chắc chắn chỉ diễn ra một lần” nếu bên nhận không cung cấp idempotency.

## 9. Tranh luận về Redlock: điều gì đã được và chưa được chứng minh?

Tài liệu chính thức Redis trình bày Redlock như một thuật toán khóa phân tán tốt hơn cách dựa vào một instance đơn lẻ cho một số mô hình lỗi, đồng thời công khai những phân tích và phản biện về tính đúng đắn của nó.

Lập luận ủng hộ Redlock:

- N Redis master độc lập, mỗi node đặt cùng key với TTL và token riêng cho attempt.
- Hai quorum đa số có giao nhau; khi lease trên đa số còn hiệu lực trong **khoảng thời gian tính toán được**, hai client không cùng lấy được đa số.
- Timeout ngắn và đo thời gian acquire giới hạn trường hợp “lấy lock quá chậm”.
- TTL và unlock hợp tác giúp hệ thống có cơ chế tự giải phóng, tránh giữ khóa vô hạn khi worker chết.

Phản biện nổi bật của Martin Kleppmann phân biệt **efficiency** với **correctness**: lease có thể hết hạn trong khi worker bị pause, dữ liệu có thể bị stale holder ghi đè; Redlock không tự tạo fencing token có thứ tự tăng đơn điệu. Đồng thời, giả định về đồng hồ và thời gian trong hệ thống phân tán không phải lúc nào cũng kiểm soát được.

Phía thiết kế Redlock có những phản hồi bảo vệ mô hình giả định của thuật toán; tài liệu Redis hiện cũng nhấn mạnh cần đọc tranh luận và khuyến nghị cân nhắc fencing đối với ứng dụng cần consistency/correctness. Đây không phải bằng chứng rằng mọi ứng dụng dùng Redlock đều nguy hiểm, cũng không phải giấy bảo đảm Redlock an toàn trong mọi loại sự cố.

**Cách đánh giá kỹ thuật có trách nhiệm:** ghi rõ mô hình lỗi, yêu cầu nghiệp vụ, biện pháp chống stale writer và bằng chứng thử nghiệm. Không chọn hay loại Redlock chỉ bằng câu nói “Redis có quorum nên tuyệt đối an toàn” hoặc “một bài blog kết luận không dùng trong mọi trường hợp”.

## 10. Khi nào Redlock có ích, và khi nào nên chọn cách khác?

### 10.1. Ma trận lựa chọn

| Trường hợp | Hướng cân nhắc | Vì sao |
|---|---|---|
| Làm mới cache hot key, nạp report có thể tính lại | Singleflight hoặc Redis lock một instance, TTL và retry | Sai lệch lock chủ yếu gây tính toán trùng; đơn giản, dễ vận hành |
| Nhiều worker cần tránh chạy trùng, mong muốn lock service chịu lỗi vài node | Redlock **nếu** đáp ứng giả định timing và chấp nhận rủi ro còn lại | Quorum có thể cải thiện mức chịu lỗi của hệ thống cấp lease so với một node |
| Cần điều phối một bước công việc có thể lặp an toàn | Durable queue + idempotent consumer, job ownership/claim | Hàng đợi và retry có ý nghĩa với lifecycle job hơn lock thuần túy |
| Ghi một hàng SQL, bảo vệ lost update hoặc constraint | DB transaction, unique constraint, optimistic lock, `SELECT FOR UPDATE` | Invariant được thực thi nguyên tử tại nguồn sự thật |
| Cấp tài nguyên duy nhất/cấm stale writer | Consensus-backed coordinator + fencing tại đích, hoặc DB serializable/CAS | Cần thứ tự/điều kiện được xác minh khi commit |
| Thanh toán/gửi thông báo một lần theo business key | Idempotency key, outbox, unique constraint và trạng thái giao dịch | Side effect phải được chống trùng tại nơi tiếp nhận |
| Xử lý số lượng lớn job phân tán | Stream/queue có consumer group, retry và dedup | Khóa cho từng job không thay thế durable delivery/ACK |
| Long-running job không biết trước độ dài | Coordinator có lease renewal + fencing, hoặc chia job thành bước ngắn idempotent | Không thể dựa một TTL cố định để chặn stale holder |

### 10.2. Redlock là lựa chọn hợp lý khi

Một hệ thống có thể cân nhắc Redlock nếu tất cả điều kiện sau được thảo luận rõ:

1. **Lỗi hai worker cùng chạy không phá invariant** hoặc đã có cơ chế đích ghi bảo vệ invariant, như version/CAS/fence/idempotency.
2. N Redis master độc lập, có bố trí failure domain và kết nối ổn định; số master còn lại đủ quorum trong lỗi hạ tầng mục tiêu.
3. Tác vụ ngắn, thời gian chạy có phân bố tương đối kiểm soát được; TTL và deadline có headroom đo bằng dữ liệu thực.
4. Client đo elapsed time, dùng timeout ngắn, token ngẫu nhiên, cleanup trên mọi node và retry/backoff đúng quy trình.
5. Tổ chức có khả năng giám sát clocks, RTT, GC pauses, restarts và thời gian validity; biết khi nào phải fail closed.
6. Đã thử network partition, client pause, mất node và node restart mất lock state trong staging; chấp nhận được mức rủi ro sau khi thử.
7. Chi phí vận hành 3–5 hoặc nhiều Redis master độc lập xứng đáng với lợi ích được đo.

Nếu thiếu nhiều điều kiện, chọn cơ chế đơn giản hoặc chặt chẽ hơn theo yêu cầu thường hiệu quả và dễ chứng minh hơn.

### 10.3. Redlock không nên là cơ chế bảo vệ duy nhất khi

- Tác vụ có thể tạo side effect không thể hoàn tác, như trừ tiền, cấp quyền không thể thu hồi hoặc ghi dữ liệu không có CAS.
- Không thể chặn worker cũ tiếp tục ghi sau pause/TTL.
- Cần linearizability/strict mutual exclusion trước mọi loại network, process và clock fault mà Redlock không có mô hình bảo đảm tương ứng.
- Hệ thống chỉ triển khai một Redis Cluster có replication rồi gọi đó là “Redlock quorum”.
- Không có cách giám sát và kiểm soát thời gian; TTL đặt tùy tiện theo cảm giác.
- Dịch vụ đang có DB transaction/unique key đủ giải quyết bài toán nhưng thêm nhiều Redis master gây phức tạp không cần thiết.

## 11. TTL, gia hạn và chiến lược hết thời gian

### 11.1. Chọn TTL theo dữ liệu đo được

Giả sử một job có phân bố thời gian:

| Chỉ số minh họa | Giá trị |
|---|---|
| P50 | 400 ms |
| P99 | 2.800 ms |
| P99.9 | 7.500 ms |
| Max trong test | 11.000 ms |
| GC pause cực đoan đã quan sát | 4.000 ms |
| Thời gian acquire cao điểm | 300 ms |

TTL 3 giây có thể khiến phần đáng kể job hết hạn giữa chừng. TTL 60 giây có thể giữ lock quá lâu khi worker chết, làm giảm throughput và thời gian hồi phục. Phải lựa chọn dựa trên **mức hậu quả khi trùng việc**, thời gian thực thi cao điểm và khả năng dừng/rollback tác vụ.

Không lấy `P99` rồi xem là thời gian tối đa tuyệt đối: long-tail pause, network và external API có thể vượt ngưỡng. Tách giai đoạn “giữ lock” khỏi các thao tác lâu khi có thể; dùng bước chuẩn bị không độc quyền và bước commit có CAS.

### 11.2. Gia hạn lease (*lock extension*)

Một số thư viện Redlock hỗ trợ gia hạn bằng cách kiểm token rồi cập nhật TTL trên mỗi Redis node. Nguyên tắc:

1. Chỉ node đang giữ đúng token mới được kéo dài TTL.
2. Extension phải đạt quorum trước khi validity cũ hết và được tính lại thời hạn an toàn.
3. Thời gian gia hạn, lỗi và timeout được tính vào quyết định.
4. Nếu gia hạn không đạt quorum hoặc quá deadline, worker **mất quyền tiếp tục công việc độc quyền**; phải dừng hoặc dựa vào fencing/idempotency ở đích.
5. Giới hạn số lần gia hạn và tổng thời gian giữ khóa, tránh tạo deadlock/liveness issue trên tài nguyên.

Gia hạn lease không biến khóa thành “sở hữu cho tới khi process chết”. Nếu Java bị pause lâu hơn TTL, callback gia hạn cũng dừng; một worker khác vẫn có thể chiếm khóa.

### 11.3. Fail open hay fail closed?

- **Fail open:** khi không lấy được lock, vẫn chạy công việc. Chỉ hợp lệ nếu chạy trùng không gây hại và chính sách đang ưu tiên availability.
- **Fail closed:** không thực hiện side effect khi thiếu lock/validity; trả retryable error, đưa job về queue hoặc hủy attempt theo quy trình.
- **Fallback:** dùng DB CAS/unique constraint hay hàng đợi dự phòng, không đổi tự phát sang một khóa yếu hơn mà vẫn tuyên bố cùng mức an toàn.

Phải xác định trước trong thiết kế, không quyết định tùy hứng lúc Redis unavailable.

## 12. Pseudocode Redlock và ví dụ Java

### 12.1. Pseudocode thuật toán

```text
function tryAcquire(resource, ttl, masters[5]):
    token := cryptographically_random_unique_value()
    start := monotonic_now()

    outcomes := SET resource token NX PX ttl
                on all masters, in parallel, with bounded timeouts

    elapsed := monotonic_now() - start
    quorum := 3
    driftBudget := configuredMeasuredConservativeMargin
    remaining := ttl - elapsed - driftBudget

    if count(outcomes == OK) >= quorum and remaining > requiredWorkBudget:
        return Lease(resource, token, monotonic_now() + remaining)

    compareAndDelete(resource, token) on all masters
    // Xử lý cả request timeout có thể hoàn tất muộn.
    // Giới hạn retry và delay ngẫu nhiên.
    return NotAcquired

function release(lease, masters):
    compareAndDelete(lease.resource, lease.token) on all masters
    record per-node outcomes
```

Đây là **mô hình thuật toán**, không phải thư viện production. Phần khó của triển khai thật là quản lý deadline, kết quả timeout, request còn đang bay, cleanup nhiều node, clock drift budget, extension, retry và tính an toàn của side effect.

### 12.2. Java: tạo token riêng và kiểm tra deadline

Ví dụ Java minh họa API có ý thức về lease; các interface Redis được lược giản để không phụ thuộc phiên bản cụ thể của Lettuce/Jedis:

```java
import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.concurrent.TimeUnit;

final class LockTokens {
    private static final SecureRandom RANDOM = new SecureRandom();

    static String newToken() {
        byte[] bytes = new byte[20]; // 160-bit random token
        RANDOM.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }
}

record Lease(
    String resource,
    String ownerToken,
    long deadlineNanoTime
) {
    boolean hasEnoughTime(long reserveNanos) {
        // Chỉ dùng cho duration; không dùng nanoTime như epoch timestamp.
        return deadlineNanoTime - System.nanoTime() > reserveNanos;
    }
}

final class RedlockTiming {
    static long elapsedMillis(long startedAtNanoTime) {
        return TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startedAtNanoTime
        );
    }

    static long remainingMillis(
        long ttlMillis, long startedAtNanoTime, long driftBudgetMillis
    ) {
        return ttlMillis - elapsedMillis(startedAtNanoTime)
                - driftBudgetMillis;
    }
}
```

Java 17 có `HexFormat`. Với môi trường Java cũ, dùng cách chuyển bytes sang hex tương ứng. Code chỉ trình bày token và deadline; **không tự claim rằng đã thực hiện Redlock** nếu chưa có logic quorum theo từng node.

Một cách tổ chức interface:

```java
interface RedisLockNode {
    // Gửi SET NX PX; timeout có nghĩa trạng thái có thể chưa xác định.
    AcquireOutcome tryAcquire(
        String resource,
        String token,
        long ttlMillis,
        long timeoutMillis
    );

    // Lua compare-and-delete hoặc lệnh conditional delete tương đương.
    ReleaseOutcome releaseIfOwned(String resource, String token);
}

enum AcquireOutcome {
    ACQUIRED,
    BUSY,
    UNKNOWN_TIMEOUT,
    FAILED
}

enum ReleaseOutcome {
    RELEASED,
    NOT_OWNER_OR_EXPIRED,
    UNKNOWN_TIMEOUT,
    FAILED
}
```

`UNKNOWN_TIMEOUT` là trạng thái riêng vì request có thể đã tới Redis nhưng response bị mất. Khi ghi log, không tự coi mọi timeout là “không chiếm lock”. Token mới trên mỗi attempt giúp phân biệt các khóa còn sót. Khi acquire thất bại, release theo token trên **tất cả** master và để TTL xử lý request chậm hơn cả cleanup.

### 12.3. Java client và Redis Cluster

Trong mô hình đúng Redlock:

- Tạo client tới từng **Redis master độc lập**, không dùng một `RedisClusterClient` trỏ vào 5 shard như thể mỗi shard giữ một bản sao cùng lock key.
- Định nghĩa timeout per-node, kết nối TLS/ACL và connection pool phù hợp.
- Có metric acquire success/fail, elapsed time, remaining validity, per-node timeout, extension failure.
- Dừng công việc khi không còn đủ validity hoặc khi fencing/idempotency từ chối.
- Giới hạn concurrency và backoff ngẫu nhiên khi nhiều worker tranh chấp cùng resource; không retry “vô hạn ở tốc độ cao”.
- Nếu dùng thư viện Redlock của cộng đồng, đọc kỹ semantics về async acquire, partial cleanup, extension, quyền trên Redis node và khả năng tương thích version.

Nếu ứng dụng đang dùng Spring Data Redis với một Redis Cluster phục vụ cache, **không mặc nhiên dùng cùng client/cache cluster đó làm Redlock**. Tách vai trò hạ tầng của cache và lock theo rủi ro và chi phí; đọc tài liệu phiên bản thư viện trước khi quyết định.

## 13. Chọn kiến trúc triển khai cho Redlock

### 13.1. Độc lập failure domain

Giả sử đặt 5 Redis master vào ba AZ:

| AZ-A | AZ-B | AZ-C |
|---|---|---|
| R1, R2 | R3, R4 | R5 |

Mất AZ-A để lại R3, R4, R5: còn đúng quorum 3. Mất AZ-C để lại 4 node. Đây là ví dụ chịu được **mất một AZ** về số node, với điều kiện mạng và quy trình restart còn hợp lệ. Nhưng một AZ có 2 node sẽ trở thành **single major failure domain** cho 2 phiếu; mất tiếp một master khác thì không còn quorum.

Vì vậy, đánh giá hạ tầng phải xét:

- Failure domain thật: host vật lý, AZ, network, power, data volume.
- Quy tắc placement/anti-affinity; không để hai node Redlock ở một host.
- RTT p99 giữa Java client và từng Redis node, kể cả lúc cross-AZ traffic tăng.
- Nguy cơ thao tác bảo trì đồng thời nhiều master làm mất quorum.
- Chính sách restart sau crash mất dữ liệu, persistence và thời điểm node được phép tham gia.
- Quyền TLS/ACL; lock service không nên phơi ra Internet.
- Giới hạn RAM, maxmemory và eviction. Lock key bị eviction trước TTL có thể phá mô hình; **không dùng eviction policy làm lock biến mất khi chịu áp lực bộ nhớ**.

### 13.2. Lock namespace và Redis data types

Lock có thể đặt trong String với TTL. Khác với nghiệp vụ dùng Hash/Set/Sorted Set/Streams, Redlock không cần các kiểu phức tạp.

Tuy nhiên, **không trộn khóa đồng bộ quan trọng vào Redis cache có thể eviction tùy ý**. Nếu Redis instance chạy eviction như `allkeys-lru` để phục vụ cache, lock key cũng có nguy cơ bị loại. Cần cấu hình tài nguyên/policy và tách instance nếu đánh giá rủi ro yêu cầu.

Đặt key rõ phạm vi:

```text
lock:cache-refresh:tenant7:product42
lock:report:tenant7:2026-11-29
lock:catalog-sync:sourceA:partition3
```

Không đưa secret hoặc thông tin định danh nhạy cảm chưa được bảo vệ vào tên key. Bổ sung tenant/resource/generation nếu hai loại công việc không được phép cạnh tranh cùng lock namespace.

### 13.3. Bảo mật lock service

Một actor có quyền `DEL`, `FLUSHALL`, `CONFIG` hay chỉnh đồng hồ server có thể làm mất lock ngoài ý muốn. Dùng mạng riêng, TLS, ACL tối thiểu, secret rotation, giới hạn lệnh quản trị và giám sát thay đổi cấu hình.

Nếu Redis có persistence/backup, cần bảo vệ file AOF/RDB và secret của client. Không ghi token nhạy cảm hoặc credential đầy đủ vào log. Token lock không thay cho authentication; nó chỉ phân biệt owner lần acquire.

## 14. Các dạng lỗi cần dự đoán

| Sự cố | Tác động | Biện pháp/điều kiện |
|---|---|---|
| Một master chết | Có thể vẫn đủ quorum | Timeout nhỏ, cleanup và monitor member |
| Hai master chết trong cấu hình 5 | Có thể còn đúng quorum 3 | Đo tăng latency/công suất còn lại |
| Ba master chết | Không đạt quorum mới | Fail closed hoặc fallback được định nghĩa |
| Redis node crash rồi restart mất key | Có thể cho cấp lock trùng trong cửa sổ lease | Persistence/rejoin quarantine; không dùng lock như bảo đảm duy nhất |
| Java GC pause > TTL | Worker cũ có thể ghi muộn | Deadline, fencing/idempotency tại đích |
| NTP/wall clock shift | Key expiration lệch mô hình TTL | Clock monitoring, tránh chỉnh giờ đột ngột, đánh giá residual risk |
| Network partition | Timeout, request có trạng thái không xác định | Quorum + bounded timeout + cleanup + retry chính sách |
| Client reconnect sau failover/cache Cluster | Nếu dùng sai topology, semantics lock thay đổi | Kết nối đúng độc lập; test restart/failover |
| Redis eviction một số lock key | Lock “biến mất” trước TTL | Không eviction lock keys, giới hạn memory |
| Client release nhầm | Có thể xóa lock của client mới | Compare-and-delete với token per attempt |
| Giữ lock quá lâu | Quá TTL hoặc kéo dài tranh chấp | Chia tác vụ ngắn, renewal có giới hạn, deadline |
| Hai job gửi cùng side effect | Double processing | DB unique key/idempotency/outbox tại đích |

### 14.1. Vì sao retry không được coi là vô hại?

Giả sử A nhận timeout khi acquire nhưng ba Redis đã nhận SET; A retry bằng token mới ngay lập tức. Attempt cũ có thể để lại key trong TTL, làm chính A không lấy được quorum và cản các worker khác. Vì vậy cần:

- Phân biệt kết quả `BUSY` với `UNKNOWN_TIMEOUT`.
- Cleanup theo token attempt cũ trên tất cả Redis instance.
- Nếu request đã timeout nhưng còn khả năng hoàn tất muộn, chấp nhận phải chờ TTL hoặc có cơ chế xử lý trạng thái không rõ.
- Randomized backoff và giới hạn tổng thời gian chờ của nghiệp vụ.
- Tránh retry cùng token như thể đó là reentrant lock.

### 14.2. Lock có phải hàng đợi không?

Không. Một lock nói “ai đang có khả năng thực thi độc quyền trong một khoảng”, không giữ bền công việc, số lần thử, thứ tự chờ hay ACK.

Nếu nhiệm vụ là phân phối job ổn định, dùng Redis Streams/consumer group, message broker hoặc bảng job trong DB, với trạng thái retry, dead-letter và idempotency. Một consumer group có thể xử lý lại job sau crash; logic chống xử lý trùng phải nằm ở nghiệp vụ. Redlock có thể dùng **bổ trợ** một đoạn công việc, nhưng không thay thế durable queue.

## 15. Quy trình quyết định theo mức độ đúng đắn

Sử dụng một chuỗi câu hỏi:

```text
Nhiều worker có thể thực thi cùng việc?
  |
  +-- Không --> Không cần distributed lock.
  |
  +-- Có
       |
       +-- Chạy trùng có thể làm sai dữ liệu/side effect?
       |       |
       |       +-- Có --> Bảo vệ invariant ở DB/đích bằng
       |       |         unique/CAS/transaction/fencing/idempotency.
       |       |         Sau đó mới cân nhắc lock để giảm tranh chấp.
       |       |
       |       +-- Không --> Tối ưu theo chi phí duplicate work.
       |
       +-- Một Redis node với token + TTL là đủ theo SLO?
               |
               +-- Có --> Dùng single-instance lease có giám sát.
               |
               +-- Không --> Có 3/5 Redis master độc lập,
                            timing budget và khả năng vận hành?
                            |
                            +-- Có --> Có thể xem xét Redlock,
                            |         vẫn cần kiểm tra stale holder.
                            |
                            +-- Không --> Dùng giải pháp điều phối/
                                      giao dịch phù hợp hơn.
```

### 15.1. Checklist chấp nhận Redlock

| ID | Câu hỏi kiểm tra | Bằng chứng mong đợi |
|---|---|---|
| D1 | Điều kiện đúng đắn nào cần giữ? | Invariant ghi rõ, phân loại efficiency/correctness |
| D2 | Có nguồn bảo vệ invariant khi lock hết hạn? | DB transaction, CAS, fencing/idempotency, integration test |
| D3 | Redis master có thực sự độc lập? | Sơ đồ host/AZ, không dùng replication như voter |
| D4 | Quorum và timeout được cấu hình phù hợp? | N, Q, per-node timeout, deadline, retry policy |
| D5 | TTL/drift budget có được đo? | Phân bố job time, RTT, GC pause, remaining validity |
| D6 | Token ngẫu nhiên và release đúng? | Test token mismatch, expire-then-reacquire |
| D7 | Crash/restart giữ hoặc cách ly lock state? | Runbook restart, persistence, quarantine khi mất trạng thái |
| D8 | Có cách dừng stale worker? | Deadline + fencing/idempotent commit test |
| D9 | Có giám sát lỗi hạ tầng? | Clock, timeout, quorum, latency, eviction, redis restart |
| D10 | Đã kiểm thử lỗi đồng thời? | Báo cáo fault injection và giới hạn còn lại |

Nếu D1 hoặc D2 không đạt trong workload correctness-critical, không dùng “đạt quorum Redlock” để thay thế kiểm soát tại đích ghi.

## 16. Kịch bản kiểm thử có thể lặp lại

### 16.1. Test khóa một instance

1. Client A `SET NX PX` thành công với token A.
2. Client B cùng key trả nil khi khóa A còn tồn tại.
3. Chờ TTL A hết; B lấy khóa thành công với token B.
4. A gọi Lua release với token A; **khóa B vẫn còn**.
5. B gọi Lua release với token B; khóa B bị xóa.

Đây là test cơ bản cho compare-and-delete, không phải bằng chứng Redlock hoàn chỉnh.

### 16.2. Test quorum trên 5 instance độc lập

| ID | Fault injection | Kỳ vọng |
|---|---|---|
| Q1 | Cả 5 sống, RTT ổn định | Acquire được ≥3 và validity dương |
| Q2 | 1 Redis không phản hồi | Có thể acquire trên 4 còn lại, không đợi vô hạn |
| Q3 | 2 Redis không phản hồi | Có thể acquire đúng quorum 3 nếu còn lại khỏe |
| Q4 | 3 Redis không phản hồi | Không acquire; cleanup; fail closed/fallback theo chính sách |
| Q5 | Chỉ 2 Redis trả OK, 3 BUSY | Không coi có lock, release partial success |
| Q6 | 3 Redis OK nhưng E gần bằng TTL | Từ chối do remaining validity không đủ |
| Q7 | SET timeout nhưng server thực hiện muộn | Không hiểu timeout là NO-LOCK; không gây giữ khóa vô hạn |
| Q8 | Hai client tranh chấp đồng thời | Không tự tuyên bố cả hai có lease hợp lệ chồng nhau trong giả định thời gian bình thường |
| Q9 | GC pause dài hơn TTL | Worker cũ không được commit stale write khi có fencing |
| Q10 | Node restart mất lock key trong lease | Phát hiện rủi ro; quarantine/rejoin đúng chính sách |
| Q11 | Wall clock nhảy đột ngột trong staging cô lập | Quan sát expiration và xác định residual risk |
| Q12 | Redis memory pressure/eviction | Lock key không bị loại ngoài TTL, hoặc NO-GO |
| Q13 | Release một token khác | Không xóa khóa của holder hiện tại |

### 16.3. Test stale holder với DB có version

Tạo hai worker và hai synchronization barrier:

```text
A acquire lease/fence=101
A đọc dữ liệu
A pause trước UPDATE DB

Lease A hết hạn
B acquire lease/fence=102
B UPDATE DB SET last_fence=102 -> COMMIT

A resume
A UPDATE DB WHERE last_fence < 101
=> 0 rows affected / reject
```

Trong test này, **DB là nơi xác minh fence**. Nếu bỏ điều kiện version/fence, A có thể ghi đè B, dù Lua unlock của A hoàn toàn an toàn. Đây là test giúp người học kiểm chứng khác biệt giữa “khóa đã cấp” và “được phép ghi ở thời điểm hiện tại”.

### 16.4. Những phép thử nào chưa chứng minh điều gì?

- Test 1 triệu lần không trùng trên môi trường không lỗi **không chứng minh** an toàn trước pause/clock jump hiếm.
- Có quorum đúng trong dashboard **không chứng minh** side effect không chạy trùng.
- Không thấy lock key sau release **không chứng minh** mọi node đã nhận cùng trạng thái nếu SET/DEL timeout.
- Thấy TTL còn dương trên một Redis **không chứng minh** validity của quorum vẫn đủ.
- Có backup Redis **không chứng minh** restart an toàn cho những lease đang hoạt động.

## 17. Giám sát và runbook vận hành

### 17.1. Tín hiệu ứng dụng cần thu thập

| Metric tự instrument | Ý nghĩa |
|---|---|
| `redlock_acquire_attempts_total` | Tổng số attempt theo resource/workload |
| `redlock_acquire_success_total` | Số attempt có quorum và validity đủ |
| `redlock_acquire_failure_total{reason}` | Thiếu quorum, busy, timeout, validity hết |
| `redlock_acquire_elapsed_ms` | Tốn bao lâu để lấy quorum |
| `redlock_min_validity_ms` | Phần lease còn lại khi công việc bắt đầu |
| `redlock_node_timeout_total{node}` | Node nào không phản hồi ổn định |
| `redlock_release_failure_total` | Cleanup thất bại/không rõ |
| `redlock_extension_failure_total` | Gia hạn không đạt quorum |
| `work_stale_fence_rejected_total` | Đích ghi từ chối holder cũ |
| `work_duplicate_attempt_total` | Số việc có hai attempt cùng business ID |
| `work_idempotency_rejected_total` | Số side effect trùng bị idempotency chặn |

Những tên trên là **metric gợi ý của ứng dụng**, không phải field Redis `INFO` mặc định. Kết hợp Redis node health, latency, command timeout, memory, `evicted_keys`, restart, chứng chỉ TLS, clock offset và log change/rejoin.

Cảnh báo nên đặt trên tỷ lệ thất bại, độ trễ, mất quorum, validity sát ngưỡng, retry spike và số stale fence rejection. Một lượng nhỏ contention có thể bình thường; tăng đột biến cùng tăng DB QPS cần điều tra.

### 17.2. Runbook khi không lấy được lock

1. Đọc lý do: `BUSY` (đang có holder), `NO_QUORUM`, `TIMEOUT_UNKNOWN` hoặc validity không đủ.
2. Kiểm tra từng Redis master: sống/khả dụng, network, ACL/TLS, latency, time sync, eviction/restart.
3. Không cho worker chạy “cho kịp tiến độ” nếu workload yêu cầu correctness mà không có bảo vệ khác.
4. Giới hạn retry/backoff; nếu thiếu quorum do AZ, xử lý fault domain trước khi tăng traffic.
5. Nếu cần thay node, theo runbook quarantine/rejoin bảo đảm lock state không bị mất trong cửa sổ lease còn hiệu lực.
6. Xác nhận kết quả side effect bằng ID nghiệp vụ và version/fence ở đích, không chỉ bằng log “lock acquired”.
7. Ghi incident/cause và điều chỉnh TTL/timeouts/placement khi có bằng chứng.

### 17.3. Runbook khi phát hiện hai worker chạy cùng lúc

1. Ưu tiên bảo vệ invariant ở đích ghi: dừng worker có fence cũ, chặn commit không hợp lệ.
2. Xác định token, thời điểm acquire, remaining validity, clock offset, GC pause, Redis restart/eviction và retry.
3. Kiểm tra dữ liệu thực tế: có double write, duplicate event, hai khoản phí hay file bị ghi đè không?
4. Nếu side effect không có idempotency/fence, xử lý sự cố nghiệp vụ theo quy trình rollback/compensation được phê duyệt.
5. Bổ sung deterministic test tái hiện thứ tự lỗi, đánh giá lại việc dùng Redlock hay coordinator khác.

## 18. Ví dụ lựa chọn: làm mới cache danh mục sản phẩm

Một nhóm Java có 20 replica `catalog-api`. Khi cache của danh mục lớn hết TTL, nhiều request cùng muốn làm mới Sorted Set `category:8:top-sales` từ DB.

**Mục tiêu:** giảm DB query trùng. Dữ liệu danh mục có thể tái tạo hoàn toàn từ SQL và bảng giao dịch, việc hai worker tính cùng lúc chỉ tăng tải. Kết quả cuối phải đúng theo version/epoch tính toán.

Một phương án:

1. Thử **singleflight** trong từng JVM để gộp miss cùng process.
2. Nếu vẫn có nhiều instance đua nhau, dùng một Redis lock đơn lẻ `SET NX PX` với token riêng để giảm số worker.
3. Dùng TTL, jitter, backpressure và cache-aside fallback khi không lấy lock. Worker nào commit kết quả phải kiểm version/epoch để không ghi dữ liệu cũ.
4. Chỉ cân nhắc Redlock nếu lock availability nhiều node là yêu cầu được đo và chi phí 5 Redis master độc lập có lý do rõ.
5. Theo dõi số duplicate computation, p99 DB, cache miss, acquire failure và stale version rejection.

Ở đây, **kết quả đúng** nên được bảo vệ bằng version/epoch của dữ liệu cache; lock là tối ưu chi phí. Redlock không mặc nhiên tốt hơn singleflight hoặc single-instance lock nếu bài toán chỉ cần giảm bão truy vấn.

## 19. Phản ví dụ: trừ tiền và cấp một phần tài nguyên hữu hạn

Giả sử hai worker cùng nhận lệnh “trừ 100.000 đồng của tài khoản A”, hệ thống muốn dùng Redlock để bảo đảm chỉ một worker thực hiện.

Ngay cả khi chỉ một worker đạt quorum tại một thời điểm theo mô hình lease, có thể có:

- Worker A giữ lease, bị pause sau khi gọi API thanh toán.
- TTL hết hạn, worker B giữ lease và gọi lại API.
- A chạy lại hoặc response API tới trễ; có hai lần thực hiện thực tế nếu phía thanh toán không kiểm idempotency.

Một thiết kế tốt hơn phải có:

- **Business idempotency key** duy nhất cho lệnh thanh toán.
- Transaction/unique constraint kiểm trạng thái lệnh tại nguồn sự thật.
- Cơ chế xác nhận/đối soát trạng thái thanh toán, không retry mù sau timeout.
- Outbox/workflow bảo đảm phát sự kiện theo trạng thái đã commit và xử lý trùng.
- Fencing/CAS nếu một resource bên ngoài có khả năng kiểm token thứ tự.

Redlock, nếu có, chỉ giúp **giảm số worker cùng xử lý**, còn invariant “không trừ hai lần” phải được bảo đảm nơi ghi nghiệp vụ.

## 20. Bài thực hành

### Bài 1 — Khóa một Redis bằng Java

Dùng Jedis hoặc Lettuce với Redis thử nghiệm:

1. Viết hàm acquire dùng `SET NX PX` và SecureRandom token.
2. Viết release bằng Lua compare-and-delete.
3. Chạy hai worker trên cùng key; xác nhận chỉ một worker nhận `OK` khi key còn TTL.
4. Cho A hết hạn, B chiếm khóa; kiểm chứng A release không xóa khóa B.
5. Thêm retry/backoff và metric; không dùng password thực trong source.

### Bài 2 — Mô phỏng 5 master và quorum

Khởi chạy 5 Redis server độc lập trong môi trường staging, không dùng các replica của một Sentinel/Cluster như 5 voter. Viết logic acquire/cleanup theo mục 5, đo E và MIN_VALIDITY; test mất 1, 2 và 3 node.

**Đầu ra:** bảng attempt ID, token đã băm/ẩn danh, số node OK, elapsed, drift budget, validity, quyết định SUCCESS/FAIL và lý do.

### Bài 3 — Stale holder và fencing

Tạo bảng `report_state` với `latest_fence`. Cho worker A pause sau khi đọc, chờ TTL hết và B commit với fence lớn hơn. Khi A tiếp tục, DB phải từ chối update do fence cũ. Bỏ điều kiện fence để chứng minh khác biệt.

**Đầu ra:** timeline và kết quả SQL trước/sau khi có fence, giải thích vì sao so token unlock không bảo vệ việc ghi.

### Bài 4 — Lựa chọn kiến trúc

Với ba tình huống sau, viết bảng quyết định:

- Cache sản phẩm có thể tái tạo, chi phí DB tăng khi hai job chạy.
- Một worker cấp voucher giới hạn một suất, DB có unique constraint.
- Một hệ thống chuyển tiền qua API bên thứ ba có idempotency key.

Cho mỗi tình huống, xác định invariant, lỗi khi duplicate execution, công cụ chính (singleflight/single Redis lease/Redlock/DB/consensus/queue) và bằng chứng kiểm thử.

### Câu hỏi tự đánh giá

1. Vì sao `SETNX` rồi `EXPIRE` không nên dùng thay `SET NX PX`?
2. Vì sao một token ngẫu nhiên đủ cho safe unlock nhưng không phải fencing token?
3. Với 5 Redis master, quorum là bao nhiêu? Nếu 3 master không phản hồi thì sao?
4. Vì sao phải trừ thời gian acquire khỏi TTL trước khi bắt đầu tác vụ?
5. Vì sao Redlock yêu cầu các Redis master độc lập thay vì các replica bất đồng bộ của một primary?
6. Redis Cluster đã có 5 master có tự tương đương Redlock chưa? Vì sao?
7. Khi một worker Java bị pause dài hơn TTL, có thể xảy ra tình huống nào dù không có lỗi trong script unlock?
8. Cơ chế nào ngăn stale worker ghi đè dữ liệu mới ở một DB có transaction?
9. Nếu một lệnh SET timeout, có chắc Redis không ghi key không?
10. Vì sao `WAIT` hoặc tăng replica không tự biến Redis lock thành transaction đồng bộ xuyên nhiều hệ thống?
11. Khi nào Redlock là lựa chọn hợp lý về chi phí và HA? Khi nào chọn DB CAS/unique constraint hoặc consensus coordinator?
12. Vì sao phải kiểm tra eviction policy và crash/restart khi dùng Redis lưu lock key?

## 21. Tài liệu tham khảo và lưu ý phiên bản

Nên đọc nguyên bản các tài liệu sau, đặc biệt phần phân tích giả định và phản biện; các tính năng lệnh Redis và API Java thay đổi theo phiên bản, nên kiểm tra bản đang dùng trước khi triển khai:

- [Redis — Distributed Locks with Redis / Redlock](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): thuật toán, N master, quorum, validity, retry, gia hạn, cảnh báo về clock và fencing.
- [Redis — SET](https://redis.io/docs/latest/commands/set/): `NX`, `PX` và cách lấy khóa bằng một lệnh.
- [Redis — DELEX](https://redis.io/docs/latest/commands/delex/): mở khóa có điều kiện nếu sản phẩm/phiên bản hỗ trợ (Redis 8.4 trở lên).
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): thực thi Lua script cho compare-and-delete trên Redis server.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): replication bất đồng bộ và tính chất liên quan đến failover.
- [Martin Kleppmann — How to do distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html): phân tích rủi ro stale holder, fencing token, mô hình lỗi và tính đúng đắn.
- [antirez — Is Redlock safe?](https://antirez.com/news/101): phản hồi kỹ thuật từ tác giả Redlock, giúp hiểu những giả định và điểm bất đồng trong tranh luận.
- [etcd — API guarantees](https://etcd.io/docs/): nguồn tham khảo nếu cần coordinator dựa trên consensus và thứ tự revision.
- [Apache ZooKeeper — Recipes and solutions](https://zookeeper.apache.org/doc/current/recipes.html): các mẫu điều phối và lock có thứ tự trong hệ thống dùng consensus.

**Điều người học cần mang vào production:** Redlock là giao thức xin **lease có thời hạn** qua đa số Redis master độc lập, với những giả định rõ về đồng hồ và thời gian. Nó có thể giúp điều phối công việc và giảm rủi ro từ một Redis instance, nhưng không tự chặn worker cũ tiếp tục ghi sau khi lease hết hạn. Khi điều kiện đúng đắn có hậu quả nghiêm trọng, hãy bảo vệ invariant bằng transaction, CAS, fencing hoặc idempotency ngay tại đích ghi; chỉ lựa chọn Redlock khi lợi ích và giới hạn của nó được chứng minh bằng thiết kế và kiểm thử.

