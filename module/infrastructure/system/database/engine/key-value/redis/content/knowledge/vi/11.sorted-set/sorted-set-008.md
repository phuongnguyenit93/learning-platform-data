# ZPOPMIN, ZPOPMAX và các biến thể chặn trong Redis Sorted Set

Redis **Sorted Set (ZSet)** chứa những **member duy nhất**, mỗi member đi kèm một **score dạng số thực**. Redis tự sắp xếp member theo score; khi score bằng nhau, thứ tự giữa các member được xác định theo thứ tự từ điển của chuỗi byte member. Vì vậy Sorted Set thích hợp cho bảng xếp hạng, hàng đợi ưu tiên, lịch tác vụ và những tập ID cần truy cập theo thứ tự.

Trong chương **Sorted Set** thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`, bài này tập trung vào hai thao tác **lấy đồng thời xóa phần tử**:

- **`ZPOPMIN`:** lấy và xóa những member có score nhỏ nhất.
- **`ZPOPMAX`:** lấy và xóa những member có score lớn nhất.

Khi chưa có phần tử và ứng dụng muốn **chờ** công việc mới, Redis cung cấp **`BZPOPMIN`/`BZPOPMAX`**. Ở các phiên bản hỗ trợ, **`ZMPOP`/`BZMPOP`** còn cho phép lựa chọn MIN/MAX trên nhiều key và lấy một batch có `COUNT`.

Hiểu đúng những lệnh này giúp triển khai consumer Java, thiết kế queue và chẩn đoán hiệu năng. Tuy nhiên, **pop nguyên tử không đồng nghĩa giao việc đáng tin cậy với acknowledgment**: một task đã bị lấy khỏi Sorted Set có thể mất khỏi queue nếu worker gặp sự cố trước khi xử lý xong.

## 1. Nhắc lại score và thứ tự trong Sorted Set

Mỗi member của một Sorted Set chỉ có **một score tại một thời điểm**. `ZADD` thêm member hoặc cập nhật score của member đã tồn tại:

```bash
redis-cli DEL lab:zpop:jobs
redis-cli ZADD lab:zpop:jobs 10 job:normal 1 job:urgent 30 job:batch 1 job:critical
redis-cli ZCARD lab:zpop:jobs
redis-cli ZRANGE lab:zpop:jobs 0 -1 WITHSCORES
```

Dữ liệu thu được theo thứ tự **score tăng dần**, trong đó các member bằng score 1 đứng theo thứ tự từ điển:

| Vị trí theo score tăng | Member | Score |
| --- | --- | ---: |
| 0 | `job:critical` | 1 |
| 1 | `job:urgent` | 1 |
| 2 | `job:normal` | 10 |
| 3 | `job:batch` | 30 |

Đây là **thứ tự có nghĩa**, khác Redis Set thông thường vốn không bảo đảm thứ tự. Trong Sorted Set:

- `ZCARD` trả số member.
- `ZRANGE ... WITHSCORES` **đọc** các member và score, không xóa.
- `ZPOPMIN`/`ZPOPMAX` vừa **đọc vừa xóa** member.
- `ZREM` xóa member đã biết mà không dựa vào vị trí score.

### 1.1. Khi nào score nhỏ hoặc lớn là ưu tiên cao?

Redis không tự định nghĩa “score 1 là việc gấp hơn score 30”. Đó là **quy ước của ứng dụng**:

| Quy tắc nghiệp vụ | Lệnh pop phù hợp |
| --- | --- |
| Score nhỏ hơn nghĩa là ưu tiên cao hơn | `ZPOPMIN` |
| Score lớn hơn nghĩa là ưu tiên cao hơn | `ZPOPMAX` |
| Score là thời điểm sớm nhất cần chạy | Cần kiểm tra **đã đến hạn** trước khi pop; không dùng `ZPOPMIN` mù |
| Score là điểm xếp hạng, lớn nhất đứng đầu | `ZPOPMAX` |

Nếu chọn score là Unix timestamp mili giây để biểu diễn lịch, phải hiểu score là số `double`; các số nguyên trong khoảng biểu diễn chính xác của IEEE-754 (tới khoảng `2^53`) phù hợp hơn cho việc giữ chính xác đơn vị ms. Không nên truyền những số vượt phạm vi chính xác rồi giả định không mất thông tin.

## 2. ZPOPMIN: lấy và xóa member có score nhỏ nhất

Cú pháp:

```text
ZPOPMIN key [count]
```

`key` phải là Sorted Set hoặc không tồn tại. Nếu bỏ `count`, Redis pop **một** member; nếu `count` được cung cấp, Redis lấy tối đa số member yêu cầu theo thứ tự score tăng dần.

Với dữ liệu `lab:zpop:jobs` tạo ở phần trên:

```bash
redis-cli ZPOPMIN lab:zpop:jobs
redis-cli ZCARD lab:zpop:jobs
redis-cli ZRANGE lab:zpop:jobs 0 -1 WITHSCORES
```

Phản hồi minh họa của `ZPOPMIN`:

```text
1) "job:critical"
2) "1"
```

Redis chọn `job:critical` trước `job:urgent` vì cả hai có score 1 nhưng `job:critical` đứng trước theo thứ tự từ điển. Sau lệnh, `ZCARD` giảm từ 4 xuống 3; `job:critical` không còn trong key đó.

**Tính nguyên tử:** việc chọn member có score thấp nhất và xóa nó là một thao tác của **một lệnh Redis**. Nếu nhiều worker cùng `ZPOPMIN` trên một primary, không có hai lệnh pop tuần tự nào cùng lấy được một member chưa được thêm lại giữa hai lần pop.

### 2.1. Pop nhiều member với COUNT

```bash
# Lúc này còn urgent(1), normal(10), batch(30).
redis-cli ZPOPMIN lab:zpop:jobs 2
redis-cli ZRANGE lab:zpop:jobs 0 -1 WITHSCORES
```

Lệnh pop trả hai cặp theo thứ tự:

```text
job:urgent, score=1
job:normal, score=10
```

Key còn `job:batch` với score 30. `COUNT` là số member tối đa được pop, **không phải số cặp byte trong phản hồi**. Với COUNT lớn hơn số member, Redis chỉ trả các member thực tế có sẵn.

### 2.2. ZPOPMIN khác ZRANGE thế nào?

```text
ZRANGE k 0 0 WITHSCORES  -> đọc member thấp nhất, KHÔNG xóa
ZPOPMIN k                -> đọc VÀ XÓA member thấp nhất
```

Không nên triển khai consumer bằng hai lệnh `ZRANGE` rồi `ZREM` riêng mà mặc định chúng nguyên tử: giữa hai lệnh, worker khác có thể đổi hoặc xóa member. Nếu chỉ cần pop phần tử đầu, `ZPOPMIN` giải quyết trực tiếp điều kiện “lấy rồi xóa” trong một lệnh.

## 3. ZPOPMAX: lấy và xóa member có score lớn nhất

Cú pháp:

```text
ZPOPMAX key [count]
```

Đây là thao tác đối xứng với `ZPOPMIN`, nhưng chọn phía **score lớn nhất**.

```bash
redis-cli DEL lab:zpop:max-demo
redis-cli ZADD lab:zpop:max-demo 10 job:normal 1 job:urgent 30 job:batch 25 job:report
redis-cli ZPOPMAX lab:zpop:max-demo
redis-cli ZPOPMAX lab:zpop:max-demo 2
redis-cli ZRANGE lab:zpop:max-demo 0 -1 WITHSCORES
```

Kết quả được kỳ vọng:

1. Lệnh thứ nhất lấy `job:batch` với score 30.
2. Lệnh thứ hai lấy `job:report` (25) rồi `job:normal` (10).
3. Sorted Set còn `job:urgent` với score 1.

`ZPOPMAX` đặc biệt hữu ích cho **leaderboard lấy người điểm cao nhất rồi loại khỏi hàng**, chọn phiên bản có score cao hoặc điều phối việc theo quy tắc “score lớn = ưu tiên cao”.

### 3.1. Bằng score thì thứ tự thế nào?

Ví dụ:

```bash
redis-cli DEL lab:zpop:ties
redis-cli ZADD lab:zpop:ties 10 alice 10 bob 10 carol
redis-cli ZPOPMIN lab:zpop:ties
redis-cli ZPOPMAX lab:zpop:ties
```

Lần đầu `ZPOPMIN` chọn `alice` (thứ tự từ điển nhỏ nhất), rồi `ZPOPMAX` chọn `carol` (thứ tự từ điển lớn nhất trong các member còn lại có cùng score). Quy tắc tie-break này dựa trên **member** chứ không phải thời điểm `ZADD`.

Nếu cần đảm bảo **FIFO theo thời điểm tạo trong cùng mức ưu tiên**, phải thiết kế score/member hoặc metadata thứ tự rõ ràng. Không nên trông đợi `ZPOPMIN` mặc định tôn trọng thời điểm chèn các member có score bằng nhau.

## 4. Kiểu phản hồi và các tình huống biên

`ZPOPMIN`/`ZPOPMAX` trả về các cặp **member, score** của những phần tử đã lấy. Ở RESP2 và `redis-cli`, các cặp có thể hiển thị như mảng xen kẽ member/score; RESP3 có thể dùng biểu diễn kiểu dữ liệu khác tùy lệnh và client.

| Trạng thái | ZPOPMIN / ZPOPMAX |
| --- | --- |
| Key là Sorted Set có ít nhất một member | Trả member và score, đồng thời xóa member đó |
| COUNT lớn hơn số member hiện có | Trả những member có sẵn, tối đa COUNT |
| Key không tồn tại | Trả kết quả rỗng, không tự tạo key |
| Key tồn tại nhưng là Hash/String/List/Set | Lỗi `WRONGTYPE` |
| Pop hết phần tử cuối cùng | Key Sorted Set không còn tồn tại |

Kiểm chứng:

```bash
redis-cli DEL lab:zpop:missing
redis-cli ZPOPMIN lab:zpop:missing
redis-cli ZPOPMAX lab:zpop:missing
redis-cli ZCARD lab:zpop:missing

redis-cli SET lab:zpop:not-zset hello
redis-cli ZPOPMIN lab:zpop:not-zset
redis-cli ZPOPMAX lab:zpop:not-zset
```

`ZCARD` trên key không tồn tại trả 0, còn các lệnh pop trả phản hồi rỗng; **không** hiểu phản hồi rỗng là lỗi. Ngược lại, key sai kiểu gây lỗi và cần sửa cách thiết kế namespace hoặc nguồn tạo key.

### 4.1. Tại sao không nên đọc score như số nguyên tùy ý?

Redis lưu score ZSet theo số `double`. Trong phản hồi hiển thị, score có thể được serialize thành chuỗi số, ví dụ `"1"` hoặc `"12.5"`. Khi dùng Java, hãy đọc score theo kiểu số phù hợp (`Double` trong nhiều thư viện), không giả định mọi score đều là `long` nguyên chính xác hoặc một đơn vị thời gian cụ thể.

## 5. Vì sao cần blocking pop?

Nếu queue đang trống, gọi `ZPOPMIN` liên tục là **polling**:

```text
while true:
    items = ZPOPMIN queue
    if items is empty:
        sleep(100 milliseconds)
```

Cách này có hai nhược điểm:

1. Client tạo nhiều request rỗng, tiêu thụ network RTT và thời gian Redis.
2. Phải chọn khoảng sleep: quá ngắn thì tốn tài nguyên, quá dài thì tăng độ trễ nhận việc.

Lệnh **blocking pop** cho phép Redis giữ kết nối ở trạng thái chờ khi chưa có phần tử, và trả kết quả khi member phù hợp được thêm vào hoặc hết thời gian chờ.

```mermaid
sequenceDiagram
    participant W as Worker
    participant R as Redis
    participant P as Producer
    W->>R: BZPOPMIN queue 10
    Note over R: Queue trống, chờ trên kết nối W
    P->>R: ZADD queue 1 job:123
    R-->>P: Số member đã thêm
    R-->>W: queue, job:123, 1
    Note over R: job:123 đã bị xóa khỏi queue
    W->>W: Xử lý job
```

Đây là ví dụ một lần chờ và một producer. **Blocking pop không tự tạo acknowledgment**: nếu worker chết sau khi nhận job, Redis không tự đưa job vào lại Sorted Set.

## 6. BZPOPMIN và BZPOPMAX: chờ rồi pop một phần tử

Cú pháp:

```text
BZPOPMIN key [key ...] timeout
BZPOPMAX key [key ...] timeout
```

Các lệnh blocking khác `ZPOPMIN`/`ZPOPMAX` ở ba điểm:

- Có thể nhận **nhiều key nguồn**.
- Có tham số `timeout`, đơn vị **giây**; `0` nghĩa là chờ không giới hạn bởi timeout Redis.
- Khi thành công, phản hồi chứa **tên key được lấy**, member và score; khi hết timeout trước lúc có dữ liệu, trả **Null Reply**.

`BZPOPMIN` chọn member ở phía score nhỏ nhất; `BZPOPMAX` chọn phía score lớn nhất. Khác với `ZPOPMIN key count`, cú pháp `BZPOP*` **không có tham số COUNT**: mỗi lần thành công chỉ pop **một member**. Nếu muốn blocking và lấy batch, xem `BZMPOP` ở phần sau.

### 6.1. Thử timeout trên một key trống

```bash
redis-cli DEL lab:zpop:wait
redis-cli BZPOPMIN lab:zpop:wait 2
```

Nếu không có client nào thêm phần tử trong khoảng chờ, lệnh kết thúc sau khoảng 2 giây và trả null. Độ trễ quan sát thực tế còn phụ thuộc client, hệ điều hành và network. `timeout=2` không phải mốc hẹn chính xác đến từng mili giây.

### 6.2. Thử producer–consumer trên hai terminal

**Terminal A (consumer):**

```bash
redis-cli BZPOPMIN lab:zpop:wait 15
```

**Terminal B (producer, gửi trước khi hết 15 giây):**

```bash
redis-cli ZADD lab:zpop:wait 5 job:email:42
```

Terminal A được đánh thức và nhận phản hồi dạng:

```text
1) "lab:zpop:wait"
2) "job:email:42"
3) "5"
```

Sau đó kiểm tra:

```bash
redis-cli ZCARD lab:zpop:wait
redis-cli EXISTS lab:zpop:wait
```

Nếu không có thao tác ghi bổ sung, `ZCARD` là 0, `EXISTS` là 0: pop đã xóa phần tử cuối cùng và key Sorted Set biến mất.

### 6.3. BZPOPMAX

```bash
redis-cli DEL lab:zpop:highscore
redis-cli ZADD lab:zpop:highscore 5 job:low 99 job:high
redis-cli BZPOPMAX lab:zpop:highscore 2
```

Vì key đã có dữ liệu, lệnh trả ngay member `job:high`, score 99 cùng tên key; không cần chờ đủ 2 giây. Nếu tiếp tục gọi, member `job:low` sẽ được pop ở lần sau.

## 7. Blocking pop nhiều key: thứ tự key là ưu tiên chọn queue

Đây là một chi tiết dễ gây nhầm: **khi nhiều key được cung cấp và hơn một key đã có phần tử, Redis ưu tiên key theo thứ tự các đối số**. Nó **không** so sánh tất cả score từ mọi key để chọn score nhỏ nhất/lớn nhất toàn cục.

```bash
redis-cli DEL lab:zpop:queueA lab:zpop:queueB
redis-cli ZADD lab:zpop:queueA 100 job:from-A
redis-cli ZADD lab:zpop:queueB 1 job:from-B
redis-cli BZPOPMIN lab:zpop:queueA lab:zpop:queueB 2
```

Mặc dù `job:from-B` có score **1**, Redis lấy `job:from-A` có score **100** bởi `queueA` được liệt kê **trước** và đã có dữ liệu tại thời điểm lệnh xử lý.

Nếu đảo thứ tự key trong một trạng thái tương tự, kết quả có thể khác:

```text
BZPOPMIN queueA queueB 2 -> ưu tiên queueA khi cả hai có dữ liệu
BZPOPMIN queueB queueA 2 -> ưu tiên queueB khi cả hai có dữ liệu
```

Trong trường hợp tất cả key đều trống và lệnh đã thực sự **chặn để chờ**, Redis có thể đánh thức client theo thời điểm và quy tắc xử lý những key được cập nhật; không nên giả định thời điểm đến của một job ở key thứ hai luôn được so sánh score toàn cục với mọi key.

**Thiết kế:** nếu yêu cầu là “lấy member có score nhỏ nhất trên **tất cả** queue”, các lệnh đa-key này **không trực tiếp cung cấp** phép lựa chọn toàn cục đó. Có thể dùng một Sorted Set chung (với namespace/tenant phù hợp), hoặc thiết kế điều phối riêng.

## 8. ZMPOP và BZMPOP: chọn MIN/MAX, có thể lấy batch

Từ **Redis 7.0**, Redis cung cấp thêm hai lệnh:

```text
ZMPOP numkeys key [key ...] MIN|MAX [COUNT count]
BZMPOP timeout numkeys key [key ...] MIN|MAX [COUNT count]
```

`numkeys` là **số key nguồn được liệt kê sau nó**. `MIN` hoặc `MAX` chỉ định đầu nào của Sorted Set sẽ được pop. `COUNT` là số member tối đa muốn lấy từ **một key được chọn**; mặc định là 1.

### 8.1. ZMPOP không chặn

```bash
redis-cli DEL lab:zpop:m1 lab:zpop:m2
redis-cli ZADD lab:zpop:m1 3 task:a 7 task:b
redis-cli ZADD lab:zpop:m2 1 task:c
redis-cli ZMPOP 2 lab:zpop:m1 lab:zpop:m2 MIN COUNT 2
```

Vì `m1` đứng trước và đang có dữ liệu, Redis chọn **m1**, lấy tối đa hai member `task:a` và `task:b`. Nó **không** chọn `task:c` từ m2 dù score của c thấp hơn.

Kết quả `ZMPOP` chứa tên key đã chọn và một **danh sách các cặp member–score**, thường hiển thị dạng lồng nhau trong RESP2:

```text
1) "lab:zpop:m1"
2) 1) 1) "task:a"
      2) "3"
   2) 1) "task:b"
      2) "7"
```

Nếu **không có key nào chứa member**, `ZMPOP` trả **Null Reply**, không chờ. Lưu ý điểm này khác `ZPOPMIN`/`ZPOPMAX` trên một key trống thường trả mảng rỗng.

### 8.2. BZMPOP có thể chờ và lấy nhiều member

```bash
redis-cli DEL lab:zpop:batch
redis-cli BZMPOP 10 1 lab:zpop:batch MIN COUNT 3
```

Cú pháp trên có nghĩa: **chờ tối đa 10 giây**, có **1 key**, pop phía **MIN**, tối đa **3 member**. Trên terminal khác, thêm dữ liệu:

```bash
redis-cli ZADD lab:zpop:batch 2 task:2 1 task:1 3 task:3
```

Khi Redis đánh thức consumer, kết quả phụ thuộc **thời điểm các member đã tồn tại lúc lệnh được phục vụ**. Không được giả định một producer phát sinh lần lượt ba lệnh `ZADD` thì consumer luôn nhận đủ ba member trong một batch: consumer có thể được đánh thức ngay khi member đầu tiên xuất hiện.

**So sánh ngữ nghĩa:**

| Tính năng | `BZPOPMIN` / `BZPOPMAX` | `BZMPOP` |
| --- | --- | --- |
| Có chờ dữ liệu | Có | Có |
| Chọn đầu min/max | Hai tên lệnh khác nhau | Đối số `MIN`/`MAX` |
| Nhiều key đầu vào | Có | Có, thông qua `numkeys` |
| Lấy nhiều member trong một lần | **Không** | **Có** với `COUNT` |
| Kiểu phản hồi thành công | key, member, score | key, danh sách (member, score) |
| Phiên bản hỗ trợ | Redis 5.0+ | Redis 7.0+ |

`BZMPOP` không có khả năng “chờ đến khi đủ COUNT member”. Nó chờ đến khi có **ít nhất một** member để pop và sau đó lấy tối đa COUNT member đang có tại lúc thực thi.

## 9. Bảng chọn lệnh cho các tình huống

| Yêu cầu | Lệnh nên xem xét | Lý do |
| --- | --- | --- |
| Lấy ngay member score thấp nhất từ một key | `ZPOPMIN k` | Một thao tác chọn + xóa |
| Lấy ngay member score cao nhất từ một key | `ZPOPMAX k` | Chọn phía MAX |
| Lấy tối đa 20 member thấp nhất từ một key | `ZPOPMIN k 20` | Batch non-blocking |
| Worker chờ tới khi có một job | `BZPOPMIN k timeout` | Không phải polling rỗng |
| Worker chờ một job score cao nhất | `BZPOPMAX k timeout` | Blocking MAX |
| Nhiều queue, chọn key đầu tiên không rỗng rồi lấy batch | `ZMPOP ... MIN COUNT n` | Multi-key không chặn |
| Chờ queue và lấy batch khi có dữ liệu | `BZMPOP ... MIN COUNT n` | Blocking + batch, Redis 7+ |
| Chỉ xem top 1 nhưng **không xóa** | `ZRANGE`/`ZREVRANGE` theo phiên bản phù hợp | Không tiêu thụ dữ liệu |
| Chỉ cần biết queue có bao nhiêu phần tử | `ZCARD k` | Không cần lấy member |
| Muốn pop **chỉ khi đã đến hạn** | Kiểm tra score deadline rồi xóa nguyên tử bằng logic riêng | `BZPOPMIN` không có điều kiện due-time |

## 10. Atomic pop không phải cơ chế queue có ACK

`ZPOPMIN`/`BZPOPMIN` tránh tình huống **hai consumer cùng lấy một member còn nằm trong queue** trên một primary. Nhưng chúng **xóa member trước khi worker xử lý xong**. Nếu worker chết sau pop, Redis không biết job đã hoàn thành hay thất bại.

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis Sorted Set
    participant W as Worker
    P->>R: ZADD queue score job:42
    W->>R: BZPOPMIN queue 0
    R-->>W: queue, job:42, score
    Note over R: job:42 không còn trong queue
    W-xW: Crash trước khi cập nhật hệ thống nghiệp vụ
    Note over R: Không có pending/ACK tự động
```

Từ đó cần phân biệt:

| Cam kết | Pop trên Sorted Set |
| --- | --- |
| Lấy một member và xóa trong một lệnh trên primary | Có |
| Hai pop đồng thời thành công với cùng member nếu không có re-add | Không, xét trong luồng thực thi một primary |
| Worker xử lý thành công sau khi nhận | **Không được bảo đảm** |
| Job tự quay lại queue khi worker chết | **Không** |
| Có pending list, ack và idle retry tích hợp | **Không**, cần cơ chế bổ sung |
| Không mất ghi trong mọi sự cố failover/persistence | **Không được bảo đảm chỉ bằng lệnh pop** |

### 10.1. Nếu cần retry, nên thiết kế gì?

- **Redis Streams** có consumer group, pending entries và các lệnh xác nhận/claim để xây pipeline có retry phù hợp. Vẫn cần xử lý idempotent ở tầng nghiệp vụ.
- Với Sorted Set, có thể xây **processing set** hoặc cấu trúc pending có deadline, đồng thời ghi nhận trạng thái bằng Lua/Function nguyên tử. Sau đó cần worker watchdog để phát hiện job hết lease, chuyển lại queue và xử lý trùng.
- Với giao dịch quan trọng như thanh toán/đơn hàng, dùng nguồn sự thật bền vững (DB/outbox hoặc hệ thống message broker phù hợp), không đặt niềm tin đúng-một-lần vào pop Redis đơn thuần.

Không nên áp dụng `ZPOPMIN` trực tiếp cho job không thể tạo lại mà không có kế hoạch phục hồi khi Redis/client gặp sự cố.

## 11. Sorted Set cho tác vụ đến hạn: giới hạn rất quan trọng

Một mẫu phổ biến dùng score là **thời gian cần chạy**, ví dụ:

```bash
# Timestamp tương lai minh họa (ms)
redis-cli ZADD lab:zpop:scheduled 1893456000000 email:42
```

Nhưng **`BZPOPMIN` không chờ tới timestamp trong score**. Nếu queue đã chứa `email:42` (cho dù deadline còn vài năm), `BZPOPMIN lab:zpop:scheduled 10` vẫn pop nó **ngay** vì Sorted Set **không rỗng**.

Nói cách khác:

- `timeout` của `BZPOPMIN` = thời gian **chờ một phần tử xuất hiện**.
- `score` của member = giá trị sắp xếp do **ứng dụng định nghĩa**.
- Redis không tự hiểu score là deadline và không tự trì hoãn pop tới khi score ≤ thời gian hiện tại.

### 11.1. Mẫu lấy job đã tới hạn

Một worker có thể kiểm tra member có score nhỏ nhất, chỉ xóa khi score đã đến hạn. **Hai lệnh `ZRANGE` và `ZREM` riêng lẻ có race condition**, nên nếu yêu cầu nguyên tử, dùng Lua/Redis Function để kiểm tra và xóa trong một lần thực thi.

Ví dụ minh họa Lua dùng timestamp mili giây do ứng dụng truyền vào:

```lua
-- KEYS[1] = sorted set lịch tác vụ
-- ARGV[1] = nowEpochMillis do client cung cấp
local due = redis.call(
    'ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1], 'LIMIT', 0, 1
)

if #due == 0 then
    return nil
end

redis.call('ZREM', KEYS[1], due[1])
return due[1]
```

Script chỉ lấy member **đã có score ≤ now**, nếu tồn tại. Cần kết hợp với vòng kiểm tra thời gian phù hợp, backoff và cơ chế phục hồi job đã bị lấy nhưng chưa xử lý. Đối với thiết kế production, lựa chọn nguồn thời gian nhất quán và ràng buộc retry/idempotency có ý nghĩa quan trọng hơn việc chỉ viết một script pop.

Trong Redis 6.2+ còn có cú pháp `ZRANGE ... BYSCORE` để truy vấn theo score; ví dụ trên sử dụng `ZRANGEBYSCORE` quen thuộc cho minh họa. Cả hai chỉ **đọc**, không tự xóa member.

## 12. TTL, Sorted Set trống và dữ liệu bền vững

TTL của Redis được gắn với **toàn bộ key Sorted Set**, không gắn riêng từng member. `ZPOPMIN`/`ZPOPMAX` xóa member nhưng không tự tạo TTL mới hoặc làm mới TTL cho key còn dữ liệu.

```bash
redis-cli DEL lab:zpop:ttl
redis-cli ZADD lab:zpop:ttl 1 a 2 b
redis-cli EXPIRE lab:zpop:ttl 60
redis-cli TTL lab:zpop:ttl
redis-cli ZPOPMIN lab:zpop:ttl
redis-cli TTL lab:zpop:ttl
redis-cli ZPOPMIN lab:zpop:ttl
redis-cli TTL lab:zpop:ttl
```

Sau pop lần đầu, key vẫn còn member `b` và **TTL tiếp tục đếm ngược**. Sau pop lần thứ hai, key rỗng và bị xóa, nên `TTL` trả `-2`.

### 12.1. Ảnh hưởng RDB/AOF và replication

Một lệnh pop là thao tác ghi làm thay đổi keyspace:

- Nếu bật RDB/AOF, nội dung phục hồi phụ thuộc snapshot, AOF fsync và trạng thái tại thời điểm crash.
- Nếu Redis có replica, trạng thái pop phải được truyền đến replica theo cơ chế replication; replication không mặc định biến hệ thống thành giao dịch đồng bộ bền vững tuyệt đối.
- Nếu worker đã thực hiện tác động bên ngoài sau khi pop nhưng Redis failover/khôi phục từ trạng thái cũ, việc job xuất hiện lại có thể gây **xử lý trùng**.

Do đó, cả hai chiều rủi ro đều cần xem xét: **mất job** vì pop trước khi xử lý và **xử lý trùng** vì retry/failover/khôi phục. Tác động nghiệp vụ nên idempotent và có cơ chế lưu trạng thái theo định danh job.

## 13. Hiệu năng, COUNT và chiến lược backpressure

Các lệnh pop thực hiện công việc với cấu trúc Sorted Set; chi phí thường được biểu diễn theo số member N và số member được pop M:

| Lệnh | Chi phí khái quát | Hệ quả |
| --- | --- | --- |
| `ZPOPMIN / ZPOPMAX key` | Khoảng O(log N) cho một phần tử | Tốt khi lấy một member theo đầu sắp xếp |
| `ZPOPMIN / ZPOPMAX key count` | Khoảng O(M log N) | Batch lớn tăng CPU và lượng dữ liệu trả |
| `BZPOPMIN / BZPOPMAX` | Pop một phần tử khi dữ liệu có sẵn; có thời gian chờ nếu trống | Chờ không phải phép tính CPU chạy liên tục |
| `ZMPOP / BZMPOP` | Xét các key theo thứ tự, rồi pop tối đa M member | Nhiều key và COUNT lớn có thêm chi phí |

Đây là mô hình để so sánh, không phải bảo đảm latency. Trên Redis thật, thời gian thực còn phụ thuộc kích thước member, CPU/RAM, network, event loop và tải đang phục vụ.

### 13.1. COUNT không phải “đợi đủ batch”

`ZPOPMIN k 100` lấy **tối đa** 100 member **đã có**, có thể chỉ 3 nếu lúc gọi chỉ có 3. `BZMPOP ... COUNT 100` chờ tới khi có ít nhất một member chứ **không chờ đủ 100**. Vì thế, batch size thực tế thay đổi theo thời điểm producer ghi.

Nếu worker có thể xử lý tối đa 20 job song song, nên giới hạn số job một lần pop, tránh chuyển toàn bộ hàng triệu job thành dữ liệu đang nằm trong memory của JVM mà chưa xử lý.

### 13.2. Blocking có tốn kết nối không?

Blocking pop duy trì **một kết nối client đang chờ** ở Redis. Trong Java, nếu dùng connection pool và mỗi worker giữ một connection chờ vô hạn, số kết nối có thể tăng theo worker. Cần:

- Dành kết nối thích hợp cho blocking operations, tránh để chúng chiếm hết pool phục vụ request bình thường.
- Đặt timeout của lệnh, socket/read timeout và thời gian shutdown/reconnect tương thích.
- Xử lý kết quả timeout (null) như **không có job**, không phải lỗi dữ liệu.
- Thiết kế vòng reconnect và graceful shutdown, tránh tạo busy loop khi Redis mất kết nối.

`timeout=0` khiến lệnh chờ vô hạn **theo Redis**, không có nghĩa client/library hay hệ điều hành không thể đóng kết nối. Khi ứng dụng cần dừng êm, timeout hữu hạn giúp vòng consumer kiểm tra tín hiệu dừng định kỳ.

## 14. Redis Cluster: quy tắc hash slot với nhiều key

Các lệnh `ZPOPMIN`/`ZPOPMAX` làm việc với **một key**. Các lệnh `BZPOPMIN`/`BZPOPMAX` và `ZMPOP`/`BZMPOP` có thể làm việc với **nhiều key**, nhưng trên Redis Cluster, những key trong cùng một lệnh đa-key cần thuộc **cùng hash slot** theo quy tắc Cluster.

Ví dụ dùng hash tag:

```text
queue:{tenant42}:urgent
queue:{tenant42}:normal
queue:{tenant42}:background
```

Những key có cùng phần trong ngoặc nhọn `{tenant42}` được gán cùng hash slot:

```bash
redis-cli ZADD 'queue:{tenant42}:urgent' 1 job:1
redis-cli ZADD 'queue:{tenant42}:normal' 5 job:2
redis-cli BZPOPMIN 'queue:{tenant42}:urgent' 'queue:{tenant42}:normal' 2
```

Ngược lại, hai key khác hash slot khi dùng trong một lệnh đa-key có thể tạo lỗi `CROSSSLOT`. Client Java hỗ trợ Redis Cluster không tự làm phép chọn multi-key vượt slot trở thành hợp lệ.

**Đánh đổi:** gom quá nhiều queue vào một hash tag có thể dồn tải vào một primary (hot slot). Chọn phạm vi hash tag theo tenant/nhóm cần thực sự chia sẻ thao tác và benchmark trước khi dùng trong sản phẩm.

### 14.1. Những câu hỏi cần trả lời khi deploy

1. Worker đang kết nối tới primary nào, và client có xử lý redirect/reconnect khi failover không?
2. Các key của một lệnh `BZPOP*` hoặc `BZMPOP` có cùng hash slot không?
3. Một consumer bị chặn lâu có chiếm tài nguyên trong connection pool làm nghẽn các thao tác khác không?
4. Thay đổi topology, replica lag hoặc persistence ảnh hưởng thế nào tới job đã pop nhưng chưa ACK ở tầng nghiệp vụ?

## 15. Java/Spring Data Redis: pop, blocking và xử lý kết quả

Lettuce, Jedis và Spring Data Redis có API để làm việc với Sorted Set. Với `StringRedisTemplate`, ứng dụng có thể truy cập `ZSetOperations` mà không cần tự giải mã RESP.

Ví dụ minh họa trên các phiên bản Spring Data Redis có các overload pop và blocking pop:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;

public final class PriorityJobConsumer {
    private final StringRedisTemplate redis;

    public PriorityJobConsumer(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public ZSetOperations.TypedTuple<String> takeNow(String key) {
        // ZPOPMIN key, trả null nếu Sorted Set không có phần tử.
        return redis.opsForZSet().popMin(key);
    }

    public ZSetOperations.TypedTuple<String> takeHighest(String key) {
        // ZPOPMAX key
        return redis.opsForZSet().popMax(key);
    }

    public void workOnce(String key) {
        // BZPOPMIN: chờ tối đa 5 giây trên kết nối phù hợp.
        ZSetOperations.TypedTuple<String> job =
            redis.opsForZSet().popMin(key, Duration.ofSeconds(5));

        if (job == null) {
            // Hết timeout hoặc không có dữ liệu theo ngữ nghĩa API.
            return;
        }

        String member = job.getValue();
        Double score = job.getScore();

        // TODO: xử lý công việc bằng cơ chế idempotent và lưu trạng thái
        //       phù hợp; pop không có ACK tự động.
        System.out.printf("Popped member=%s, score=%s%n", member, score);
    }
}
```

Chú ý:

- `TypedTuple` chứa **member** và **score**. Kiểu score thường là `Double`, không phải ID của job.
- API blocking trả null khi hết thời gian chờ theo ngữ nghĩa API thông thường. Lỗi mạng/ACL/WRONGTYPE nên xử lý thành exception phù hợp, không nuốt mọi lỗi thành “queue rỗng”.
- Các overload và hành vi trong pipeline/transaction có thể khác theo phiên bản Spring Data Redis. Hãy kiểm tra đúng phiên bản đang dùng trước khi đưa code vào production.
- Nếu dùng nhiều key, cần API client hỗ trợ trực tiếp `BZPOP*`/`BZMPOP`, hoặc gọi lệnh tương ứng bằng kết nối Redis có hỗ trợ; không tự thực hiện “chọn min giữa hai key” bằng hai lời gọi pop riêng rồi hy vọng có tính nguyên tử toàn cục.

### 15.1. Worker loop phải có backpressure và tắt êm

```java
// Pseudocode cho lifecycle worker (không phải một ứng dụng đầy đủ):
while (running) {
    try {
        Job job = popWithFiniteTimeout();
        if (job == null) {
            continue; // timeout, kiểm tra running ở vòng kế tiếp
        }
        handleIdempotently(job);
        recordOutcome(job);
    } catch (TransientRedisException ex) {
        reconnectWithBackoff();
    }
}
```

`TransientRedisException` và `Job` ở đây là **kiểu minh họa**; cần thay bằng class và cơ chế exception thực tế của dự án. Với các job không thể mất, chỉ `handleIdempotently()` chưa đủ: phải có pending/lease/retry hoặc dùng hệ thống queue có acknowledgment phù hợp.

## 16. Lab kiểm chứng từ đầu đến cuối

Thực hành trên Redis **test riêng**, không sử dụng dữ liệu production. Những ví dụ `DEL` chỉ nhằm đưa dữ liệu lab về trạng thái có thể dự đoán.

### Bài A — Tạo ZSet và pop hai phía

```bash
redis-cli DEL lab:zpop:a
redis-cli ZADD lab:zpop:a 5 job:a 1 job:b 7 job:c 2 job:d
redis-cli ZRANGE lab:zpop:a 0 -1 WITHSCORES
redis-cli ZPOPMIN lab:zpop:a
redis-cli ZPOPMAX lab:zpop:a
redis-cli ZCARD lab:zpop:a
redis-cli ZRANGE lab:zpop:a 0 -1 WITHSCORES
```

Dự đoán: `ZPOPMIN` lấy `job:b` (1); `ZPOPMAX` lấy `job:c` (7); cuối cùng còn hai member `job:d` (2) và `job:a` (5).

### Bài B — COUNT và Sorted Set không tồn tại

```bash
redis-cli ZPOPMIN lab:zpop:a 10
redis-cli ZCARD lab:zpop:a
redis-cli EXISTS lab:zpop:a
redis-cli ZPOPMIN lab:zpop:a
```

Dự đoán: lần pop COUNT 10 chỉ lấy hai member còn lại; key bị xóa khi trống; lần `ZPOPMIN` tiếp theo trả mảng rỗng.

### Bài C — Blocking, timeout và producer

**Terminal A:**

```bash
redis-cli DEL lab:zpop:labwait
redis-cli BZPOPMAX lab:zpop:labwait 10
```

**Terminal B:**

```bash
redis-cli ZADD lab:zpop:labwait 12 task:priority
```

Nếu Terminal B thực hiện kịp thời, Terminal A nhận key, member và score. Nếu quá 10 giây, Terminal A trả null; cần gọi lại lệnh để chờ lần sau.

### Bài D — Nhiều key, không lấy min toàn cục

```bash
redis-cli DEL lab:zpop:first lab:zpop:second
redis-cli ZADD lab:zpop:first 999 task:high-number
redis-cli ZADD lab:zpop:second 1 task:low-number
redis-cli BZPOPMIN lab:zpop:first lab:zpop:second 1
```

Giải thích vì sao lệnh trả `task:high-number` (999) dù tồn tại `task:low-number` (1).

### Bài E — ZMPOP và BZMPOP (Redis 7.0+)

```bash
redis-cli DEL lab:zpop:multi
redis-cli ZADD lab:zpop:multi 9 a 2 b 5 c
redis-cli ZMPOP 1 lab:zpop:multi MIN COUNT 2
redis-cli ZCARD lab:zpop:multi
redis-cli BZMPOP 2 1 lab:zpop:multi MAX COUNT 4
```

`ZMPOP` lấy `b` (2) và `c` (5), còn `a` (9); `BZMPOP` sau đó trả ngay member `a`. `COUNT 4` không khiến consumer chờ thêm ba member khác.

### Bài F — TTL trên queue

```bash
redis-cli DEL lab:zpop:ttlcheck
redis-cli ZADD lab:zpop:ttlcheck 1 a 2 b
redis-cli EXPIRE lab:zpop:ttlcheck 90
redis-cli ZPOPMIN lab:zpop:ttlcheck
redis-cli TTL lab:zpop:ttlcheck
redis-cli ZPOPMIN lab:zpop:ttlcheck
redis-cli TTL lab:zpop:ttlcheck
```

Hãy giải thích vì sao TTL lần đầu vẫn dương (nếu chưa hết 90 giây), còn lần sau là `-2` khi key đã mất.

## 17. Lỗi hiểu sai thường gặp

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “ZPOPMIN chỉ đọc phần tử đầu.” | Nó **đọc và xóa** member được chọn |
| “ZPOPMAX luôn phù hợp queue ưu tiên cao.” | Tùy quy ước score: score lớn mới là ưu tiên cao khi dùng MAX |
| “Hai member cùng score được pop theo FIFO.” | Redis dùng thứ tự từ điển theo member để phá hòa |
| “BZPOPMIN chờ đến khi score đạt deadline.” | Nó chỉ chờ **có member**, không so score với đồng hồ |
| “BZPOPMIN có tham số COUNT.” | Không; dùng `BZMPOP ... COUNT` trên Redis 7+ nếu cần batch |
| “BZPOPMIN A B chọn score nhỏ nhất trên A ∪ B.” | Redis chọn **key nguồn đầu tiên có dữ liệu**, rồi pop trong key đó |
| “timeout 0 nghĩa là không chờ.” | Với lệnh blocking, `0` biểu thị chờ không giới hạn bởi Redis timeout |
| “BZMPOP COUNT 100 sẽ đợi đủ 100 member.” | Không, chỉ chờ có dữ liệu rồi lấy **tối đa** 100 |
| “Không có dữ liệu thì ZPOPMIN và ZMPOP có reply giống hệt.” | ZPOPMIN trả tập kết quả rỗng, ZMPOP có thể trả Null |
| “Pop thành công nghĩa là worker đã ACK job.” | Pop xóa member **trước xử lý**, không có ACK |
| “Pop bảo đảm không mất job khi failover.” | Cần cân nhắc persistence/replication, lease, retry và idempotency |
| “Mỗi key trong BZPOPMIN có thể nằm ở slot khác nhau.” | Redis Cluster yêu cầu các key trong một lệnh đa-key cùng slot |
| “ZPOPMIN tự kéo dài TTL của queue.” | Nó chỉ xóa member, không gia hạn TTL |
| “Blocking giúp tăng throughput không giới hạn.” | Cần kiểm soát số worker, kết nối, batch và tải Redis |

## 18. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Cho Sorted Set `{a:1, b:1, c:5, d:9}`. `ZPOPMIN` và `ZPOPMAX` lấy member nào, theo thứ tự nếu gọi liên tiếp?
2. Vì sao hai lần `ZRANGE key 0 0` và `ZREM` từ hai worker không tương đương một lệnh `ZPOPMIN`?
3. Khi `ZPOPMIN key 10` được gọi trên key chỉ có ba member, nó lấy bao nhiêu member? Key còn tồn tại không?
4. `BZPOPMIN queue 3` trả gì khi queue trống suốt ba giây? Khi producer thêm job trong lúc chờ thì sao?
5. `BZPOPMIN A B 2` với A chứa score 100 và B chứa score 1 sẽ chọn key nào khi cả hai đang có dữ liệu?
6. Khác nhau giữa `BZPOPMAX` và `BZMPOP timeout 1 key MAX COUNT 5` là gì?
7. Nếu BZMPOP có COUNT 20 nhưng producer mới thêm một member, consumer có bắt buộc chờ tới khi đủ 20 không?
8. Score là Unix timestamp của tuần sau. Vì sao `BZPOPMIN` vẫn có thể chạy job ngay hôm nay? Bạn sẽ thiết kế thao tác “pop chỉ khi đến hạn” thế nào?
9. Worker đã pop một task rồi crash trước khi ghi DB. Vì sao task có thể mất? Hãy đề xuất cơ chế retry và bảo đảm idempotency.
10. Nếu dùng Redis Cluster, bạn đặt tên hai queue thế nào để gọi một lệnh `BZPOPMIN` trên cả hai mà không bị CROSSSLOT?
11. Vì sao một worker dùng một kết nối chờ `BZPOPMIN 0` có thể gây thiếu connection trong pool Java? Làm thế nào để dừng worker êm?
12. Nếu Sorted Set có TTL 60 giây, sau `ZPOPMIN` lấy một trong hai member, TTL có bị xóa không? Sau khi pop member cuối thì sao?
13. Khi score bằng nhau, tại sao cần quan tâm thứ tự từ điển của member nếu muốn FIFO?
14. Nêu cách đo độ trễ pop và phát hiện backlog cao bằng `ZCARD`, `INFO`, `SLOWLOG` và metric tại client.

**Ghi nhớ:** `ZPOPMIN`/`ZPOPMAX` **lấy và xóa** member score thấp/cao trong một lệnh nguyên tử. `BZPOPMIN`/`BZPOPMAX` chờ khi queue trống và pop **một member**, còn `ZMPOP`/`BZMPOP` cho phép chọn `MIN`/`MAX` và lấy batch với `COUNT` trên Redis 7+. Khi có nhiều key, thứ tự key quyết định nguồn được ưu tiên, **không** phải phép min/max toàn cục giữa các queue. Blocking không chờ theo score deadline và pop không có ACK, vì vậy một hệ thống job đáng tin cậy cần thêm retry, idempotency, pending state hoặc lựa chọn Redis Streams/queue phù hợp.
