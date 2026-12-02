# LMOVE và BLMOVE trong chuyển phần tử giữa danh sách Redis

> **Chương:** List  
> **Phạm vi:** Redis List, lệnh `LMOVE` và `BLMOVE` trên Redis Open Source; hướng đầu/cuối danh sách, chuyển phần tử có tính nguyên tử, thao tác chờ, mẫu hàng đợi xử lý, Redis Cluster và Java Jedis.

Một ứng dụng dùng Redis có thể đưa công việc vào List để các worker lấy ra xử lý. Nếu worker chỉ dùng `LPOP` hoặc `RPOP`, phần tử vừa lấy đã biến mất khỏi hàng đợi. Worker gặp lỗi ngay sau đó có thể khiến công việc không còn chỗ nào để tìm lại. Redis cung cấp `LMOVE` và `BLMOVE` để **lấy một phần tử ở đầu/cuối List nguồn rồi đẩy vào đầu/cuối List đích trong cùng một lệnh**. Khi chọn List đích làm danh sách đang xử lý, ứng dụng có thể theo dõi công việc đã nhận nhưng chưa xác nhận hoàn tất.

Hai lệnh có cùng logic di chuyển phần tử; khác biệt quan trọng là khi List nguồn rỗng: `LMOVE` trả về ngay, còn `BLMOVE` có thể **chờ** cho đến khi có phần tử hoặc hết thời gian chờ. Hiểu rõ điều này giúp thiết kế worker ít polling, giảm rủi ro mất công việc giữa bước lấy và bước ghi sang danh sách xử lý.

Bài này tập trung vào **cơ chế List và vòng đời công việc**, nằm trong phạm vi học Redis như hệ thống khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL, replication, clustering và Java client. Các hệ thống cần xác nhận message, retry và consumer group hoàn chỉnh có thể cân nhắc Redis Streams sau khi hiểu giới hạn của mẫu List.

Sau khi học, bạn có thể:

- Đọc đúng cú pháp `LMOVE` và `BLMOVE` cùng bốn cách kết hợp `LEFT`/`RIGHT`.
- Dự đoán thứ tự phần tử trong cả List nguồn và List đích.
- Giải thích điều kiện trả phần tử, `nil`, timeout và hành vi blocking.
- Phân biệt tính nguyên tử của một lần chuyển với bảo đảm xử lý công việc thành công.
- Xây dựng mẫu ready → processing → acknowledge và chỉ ra cách phục hồi công việc kẹt.
- Lựa chọn connection riêng cho blocking command, thiết kế Redis Cluster và giám sát độ trễ.
- Thực hành bằng `redis-cli` và tích hợp với Java Jedis.

## 1. Redis List và hai đầu danh sách

Redis List là dãy phần tử **có thứ tự**, mỗi phần tử là một chuỗi byte. Hai đầu của danh sách thường gọi là:

- **LEFT / head:** đầu danh sách, gần vị trí chỉ số `0` khi dùng `LRANGE`.
- **RIGHT / tail:** cuối danh sách, gần vị trí chỉ số `-1` khi dùng `LRANGE`.

Ví dụ:

```redis
RPUSH lab:list:006:demo A B C
LRANGE lab:list:006:demo 0 -1
```

Kết quả `LRANGE`:

```text
[A, B, C]
 LEFT   RIGHT
```

Một số lệnh quan trọng:

| Lệnh | Hiệu ứng | Ví dụ |
| --- | --- | --- |
| `LPUSH key value` | Đẩy vào đầu List | `LPUSH list X` |
| `RPUSH key value` | Đẩy vào cuối List | `RPUSH list X` |
| `LPOP key` | Lấy và xóa một phần tử đầu List | `LPOP list` |
| `RPOP key` | Lấy và xóa một phần tử cuối List | `RPOP list` |
| `LLEN key` | Lấy độ dài List | `LLEN list` |
| `LRANGE key start stop` | Đọc đoạn phần tử | `LRANGE list 0 9` |
| `LMOVE src dst side side` | Chuyển một phần tử giữa List | `LMOVE src dst RIGHT LEFT` |
| `BLMOVE src dst side side timeout` | Chuyển phần tử, có thể chờ nếu nguồn rỗng | `BLMOVE src dst RIGHT LEFT 5` |

Một Redis key chỉ có **một kiểu dữ liệu tại một thời điểm**. `LMOVE`/`BLMOVE` yêu cầu key nguồn và key đích đang tồn tại phải thuộc kiểu **List**, không thể dùng trực tiếp để di chuyển member giữa Set hoặc Sorted Set.

## 2. LMOVE: cú pháp và ngữ nghĩa

`LMOVE` được bổ sung trong Redis 6.2.

```redis
LMOVE source destination LEFT|RIGHT LEFT|RIGHT
```

Bốn tham số của lệnh là:

1. `source`: tên key chứa List nguồn.
2. `destination`: tên key chứa List đích.
3. `LEFT` hoặc `RIGHT` thứ nhất: **đầu lấy phần tử từ nguồn**.
4. `LEFT` hoặc `RIGHT` thứ hai: **đầu thêm phần tử vào đích**.

Lệnh **loại một phần tử từ nguồn, thêm chính phần tử đó vào đích rồi trả phần tử vừa chuyển**. Đây là một thao tác Redis duy nhất. Nếu nguồn rỗng hoặc không tồn tại, `LMOVE` trả `nil` mà không tạo ra công việc di chuyển.

### 2.1. Bốn tổ hợp hướng

Giả sử trước mỗi ví dụ, hai List được khởi tạo độc lập:

```text
source:      [A, B, C]
destination: [X, Y]
              LEFT → RIGHT
```

| Lệnh | Phần tử được chuyển | Source sau lệnh | Destination sau lệnh |
| --- | --- | --- | --- |
| `LMOVE source destination LEFT LEFT` | A | [B, C] | [A, X, Y] |
| `LMOVE source destination LEFT RIGHT` | A | [B, C] | [X, Y, A] |
| `LMOVE source destination RIGHT LEFT` | C | [A, B] | [C, X, Y] |
| `LMOVE source destination RIGHT RIGHT` | C | [A, B] | [X, Y, C] |

**Đọc từ trái sang phải:** hướng thứ nhất nói lấy ở đâu, hướng thứ hai nói chèn vào đâu. Lệnh `LMOVE source destination RIGHT LEFT` được dùng nhiều trong mẫu hàng đợi: lấy công việc cũ nhất từ đuôi ready queue và đẩy vào đầu processing queue, nếu producer bổ sung phần tử bằng `LPUSH`.

Ví dụ có thể chạy:

```redis
RPUSH lab:list:006:src A B C
RPUSH lab:list:006:dst X Y
LMOVE lab:list:006:src lab:list:006:dst RIGHT LEFT
LRANGE lab:list:006:src 0 -1
LRANGE lab:list:006:dst 0 -1
```

Kết quả lần chuyển là `C`. Source còn `[A, B]`, destination thành `[C, X, Y]`. Lưu ý trong ví dụ này producer dùng `RPUSH` để dựng dữ liệu mẫu; quy tắc “phần tử cũ nhất” phụ thuộc hướng producer ghi, không phụ thuộc tên List.

### 2.2. Source và destination có thể là cùng key

`LMOVE` cho phép `source` và `destination` trùng nhau. Khi ấy lệnh trở thành phép **xoay danh sách**:

```redis
RPUSH lab:list:006:rotate A B C
LMOVE lab:list:006:rotate lab:list:006:rotate RIGHT LEFT
LRANGE lab:list:006:rotate 0 -1
```

Kết quả:

```text
Giá trị trả: C
List sau: [C, A, B]
```

`RIGHT LEFT` xoay phần tử cuối về đầu; `LEFT RIGHT` xoay phần tử đầu về cuối. `LEFT LEFT` và `RIGHT RIGHT` về cơ bản giữ lại cùng thứ tự các phần tử, dù vẫn có thao tác trên List. Tính năng xoay có thể dùng cho một số thuật toán vòng, nhưng với hàng đợi công việc cần theo dõi trạng thái, phải dùng **hai key khác nhau** để tách ready và processing.

### 2.3. Key không tồn tại, sai kiểu và List rỗng

| Trạng thái trước lệnh | Kết quả cần mong đợi |
| --- | --- |
| Key nguồn không tồn tại | `nil`; không chuyển phần tử |
| Key nguồn tồn tại nhưng List rỗng về mặt logic | `nil`; Redis thường xóa key List khi phần tử cuối bị lấy ra |
| Nguồn có phần tử, đích chưa tồn tại | Tạo List đích và thêm phần tử |
| Nguồn có phần tử, đích đã là List | Chèn phần tử ở đầu đích được chọn |
| Key nguồn hoặc đích đang tồn tại nhưng không phải List | Lỗi `WRONGTYPE` khi lệnh cần thao tác với kiểu không phù hợp |

Nếu thao tác làm nguồn hết phần tử, Redis không giữ một List rỗng như một key tồn tại thông thường; key nguồn sẽ biến mất. Kết quả `EXISTS source = 0` lúc đó không có nghĩa worker đã xóa toàn bộ dữ liệu nghiệp vụ khác.

## 3. Tính nguyên tử của LMOVE: điều gì được bảo đảm?

So sánh hai phương án chuyển một job ID.

**Phương án hai lệnh riêng:**

```text
RPOP ready                  -> job:101
LPUSH processing job:101    -> OK
```

Nếu worker bị ngắt giữa hai lệnh, phần tử đã rời khỏi `ready` nhưng chưa xuất hiện trong `processing`. Một quá trình khôi phục chỉ dựa vào hai List không tìm thấy ID đó.

**Phương án một lệnh:**

```redis
LMOVE ready processing RIGHT LEFT
```

Redis thực hiện việc lấy từ nguồn và thêm vào đích trong **một lệnh nguyên tử** trên một node. Client khác không quan sát được trạng thái trung gian “đã lấy khỏi ready nhưng chưa thêm vào processing” do chính lệnh này.

```mermaid
sequenceDiagram
    participant Worker as Worker
    participant Redis as Redis
    Worker->>Redis: LMOVE ready processing RIGHT LEFT
    Note over Redis: Lấy phần tử nguồn và thêm vào đích trong một lệnh
    Redis-->>Worker: job:101
    Worker->>Worker: Xử lý job:101
```

Phạm vi bảo đảm:

- **Có:** thao tác chuyển bên trong Redis nguyên tử; chỉ có một phần tử được chuyển mỗi lần thành công.
- **Không tự có:** xác nhận công việc đã xử lý xong ở Java, transaction với PostgreSQL/HTTP/Kafka, retry đúng một lần hoặc lịch sử xử lý bền vững sau mọi sự cố.
- **Không tự có:** bảo đảm dữ liệu đã đồng bộ bền vững trên đĩa hoặc replica ngay khi server trả phản hồi; điều này phụ thuộc persistence/replication.

Vì vậy, `LMOVE` giúp giải quyết **khoảng mất job giữa pop và push**, nhưng không tự trở thành hệ thống hàng đợi đầy đủ tính năng.

## 4. BLMOVE: chờ khi nguồn không có phần tử

`BLMOVE` cũng có từ Redis 6.2.

```redis
BLMOVE source destination LEFT|RIGHT LEFT|RIGHT timeout
```

Các tham số giống `LMOVE`, thêm `timeout` ở cuối, tính bằng **giây**:

- Nguồn đang có phần tử: chuyển ngay một phần tử theo hướng yêu cầu và trả phần tử đó.
- Nguồn rỗng: Redis giữ yêu cầu ở trạng thái **blocking**, chờ khi có phần tử mới hoặc hết timeout.
- Hết timeout mà không có phần tử để chuyển: trả `nil`.
- `timeout = 0`: có thể chờ **không giới hạn thời gian** cho đến khi có dữ liệu hoặc kết nối bị ngắt.
- Redis hiện đại hỗ trợ timeout không nguyên, ví dụ `0.5` giây; vẫn phải kiểm tra phiên bản Redis/client khi sử dụng.

Ví dụ thử chờ tối đa 5 giây:

```redis
BLMOVE lab:list:006:ready lab:list:006:processing RIGHT LEFT 5
```

Nếu ready đang rỗng, lệnh sẽ đợi. Từ terminal khác, gửi:

```redis
LPUSH lab:list:006:ready job:101
```

Khi Redis xử lý việc đẩy phần tử, worker đang chờ có thể được đánh thức và nhận `job:101`. Phần tử được chuyển sang processing trong cùng lệnh blocking vừa hoàn tất.

### 4.1. Blocking giúp tránh polling liên tục

Không có `BLMOVE`, ứng dụng có thể tự lặp:

```text
while running:
    id = LMOVE ready processing RIGHT LEFT
    if id == nil:
        sleep(100 ms)
```

Cách này phải cân đối giữa độ trễ nhận job và nhiều lần gọi lệnh vô ích. Với `BLMOVE`:

```text
while running:
    id = BLMOVE ready processing RIGHT LEFT 5
    if id == nil:
        continue / kiểm tra trạng thái dừng
    process(id)
```

Worker không cần gửi hàng chục lệnh mỗi giây chỉ để kiểm tra List còn rỗng hay không. Khi có job, Redis có thể đáp ứng sớm mà không cần đợi hết 5 giây.

### 4.2. Không nhầm timeout chờ phần tử với timeout kết nối

Một service có nhiều mức thời gian:

| Loại thời gian | Nó kiểm soát điều gì? |
| --- | --- |
| `BLMOVE ... 5` | Redis chờ tối đa khoảng 5 giây để có phần tử |
| Connect timeout Java | Giới hạn thời gian tạo TCP/TLS connection |
| Socket/command read timeout Java | Giới hạn thời gian Java chờ phản hồi |
| Deadline xử lý job | Giới hạn thời gian xử lý nghiệp vụ sau khi nhận job |
| Lease/visibility timeout tự thiết kế | Giới hạn thời gian một job được coi là đang xử lý trước khi được xét khôi phục |

**Command timeout của client cần tương thích với blocking timeout.** Nếu Redis được phép chờ 30 giây nhưng thư viện Java tự timeout sau 2 giây, client có thể báo lỗi mạng/timeout dù server chỉ đang chờ dữ liệu hợp lệ. Có thể dùng timeout hữu hạn như 5–10 giây để worker định kỳ kiểm tra cờ shutdown; thời gian thực tế tùy ứng dụng.

`BLMOVE` trong ngữ cảnh giao dịch `MULTI`/`EXEC` không thể treo transaction chờ dữ liệu như một lời gọi bình thường; khi nguồn không có phần tử, các thao tác blocking trong transaction có hành vi không chờ. Không đặt `BLMOVE` vào transaction với kỳ vọng nó sẽ đợi job.

### 4.3. Blocking gắn với connection

Một `BLMOVE` đang chờ **giữ trạng thái của connection đó**. Không dùng chung connection đang chờ cho API cần `GET`/`SET` độ trễ thấp nếu driver không đảm bảo điều phối phù hợp.

Trong ứng dụng Java, dành connection riêng hoặc nhóm connection riêng cho blocking consumers. Với Jedis đồng bộ, mỗi worker có thể mượn một connection, gọi `BLMOVE` với timeout hữu hạn rồi trả lại; pool phải đủ sức chứa cho số worker chờ đồng thời hoặc tách pool consumer khỏi pool phục vụ HTTP. Với client bất đồng bộ, đọc hướng dẫn riêng của driver về các lệnh blocking và cách tổ chức connection.

## 5. So sánh LMOVE, BLMOVE và lệnh cũ

| Lệnh | Khi nguồn rỗng | Cách chọn đầu lấy/chèn | Ghi chú |
| --- | --- | --- | --- |
| `LPOP source` | Trả `nil` | Chỉ đầu trái của một List | Không ghi vào processing |
| `RPOP source` | Trả `nil` | Chỉ đầu phải của một List | Không ghi vào processing |
| `LMOVE source dest RIGHT LEFT` | Trả `nil` ngay | Chỉ định cả hai đầu | Chuyển nguyên tử |
| `BLMOVE source dest RIGHT LEFT 5` | Chờ tối đa 5 giây | Chỉ định cả hai đầu | Chuyển nguyên tử khi có dữ liệu |
| `RPOPLPUSH source dest` | Trả `nil` ngay | Mặc định phải → trái | Lệnh cũ; từ Redis 6.2 nên dùng `LMOVE RIGHT LEFT` |
| `BRPOPLPUSH source dest 5` | Chờ tối đa 5 giây | Mặc định phải → trái | Lệnh cũ; từ Redis 6.2 nên dùng `BLMOVE RIGHT LEFT 5` |

Tương đương thông dụng:

```redis
RPOPLPUSH source destination
LMOVE source destination RIGHT LEFT

BRPOPLPUSH source destination 5
BLMOVE source destination RIGHT LEFT 5
```

Với ứng dụng dùng phiên bản Redis cũ hơn 6.2, cần đối chiếu lệnh được server hỗ trợ. Không thay đổi cú pháp trong hệ thống sản xuất chỉ vì API mới hơn nếu driver/server hiện tại chưa hỗ trợ.

## 6. Mẫu hàng đợi xử lý: ready → processing → ack

Một ứng dụng đặt hàng cần xử lý job theo hàng đợi:

```text
Ready List:       [job:103, job:102, job:101]     (LEFT → RIGHT)
Processing List:  []
```

Producer dùng `LPUSH`: job mới đứng đầu List, job cũ nhất nằm ở cuối. Consumer dùng `BLMOVE ready processing RIGHT LEFT timeout` để lấy **job cũ nhất** và chuyển sang processing.

```mermaid
flowchart LR
    P[Producer] -->|LPUSH job ID| R[(ready)]
    R -->|BLMOVE RIGHT LEFT| I[(processing)]
    I -->|Đọc ID và xử lý| W[Worker]
    W -->|Thành công: LREM ID| A[Đã xác nhận]
    I -->|Quá hạn: kiểm tra và chuyển lại| C[Recovery worker]
    C -->|Requeue có kiểm soát| R
```

Ví dụ trên Redis test:

```redis
LPUSH lab:list:006:ready job:101 job:102 job:103
LRANGE lab:list:006:ready 0 -1
BLMOVE lab:list:006:ready lab:list:006:processing RIGHT LEFT 5
LRANGE lab:list:006:ready 0 -1
LRANGE lab:list:006:processing 0 -1
```

Kỳ vọng:

- Ready ban đầu: `[job:103, job:102, job:101]`.
- `BLMOVE` lấy `job:101` từ đuôi nguồn và thêm vào đầu processing.
- Ready còn: `[job:103, job:102]`.
- Processing có: `[job:101]`.

Sau khi xử lý job thành công, worker xác nhận bằng cách xóa ID đó khỏi processing:

```redis
LREM lab:list:006:processing 1 job:101
```

`LREM key 1 value` xóa **một lần xuất hiện đầu tiên từ phía trái** của giá trị tương ứng. Trả `1` nếu tìm và xóa đúng một phần tử, trả `0` nếu không thấy. Cần tạo **job ID duy nhất**, tránh nhầm hai công việc khác nhau có cùng chuỗi. Payload của job có thể đặt ở Hash hoặc một kho lưu trữ khác rồi List chỉ chứa ID, giúp thao tác chuyển nhỏ và dễ kiểm tra.

### 6.1. Vì sao không xóa processing ngay khi vừa nhận job?

Nếu worker gọi `LREM` trước khi thực hiện việc nghiệp vụ rồi tiến trình chết, không còn record trong ready hay processing để biết job chưa xử lý xong. **Ack phải xuất hiện sau khi việc nghiệp vụ đạt trạng thái thành công theo định nghĩa**. Với thao tác đến dịch vụ ngoài Redis, còn phải thiết kế idempotency để nhận lại cùng một job không gây hiệu ứng hai lần.

### 6.2. Những trường hợp vẫn có thể xảy ra

| Thời điểm sự cố | Trạng thái có thể còn lại | Cách xử lý |
| --- | --- | --- |
| Worker lỗi trước `BLMOVE` | Job vẫn ở ready | Consumer khác có thể nhận |
| Worker lỗi sau khi `BLMOVE` thành công, trước xử lý | Job ở processing | Recovery quét/requeue sau ngưỡng |
| Xử lý nghiệp vụ thành công, worker chết trước `LREM` | Job vẫn ở processing | Có thể xử lý lại; cần idempotency |
| Worker timeout khi chờ phản hồi `BLMOVE` | Không chắc lệnh chuyển đã diễn ra hay chưa | Kiểm tra trạng thái; không tùy tiện gọi lại và coi là cùng job |
| Recovery đưa job về ready khi worker cũ vẫn đang chạy | Hai worker có thể xử lý cùng ID | Cần lease, fencing token hoặc dedup ở nghiệp vụ |
| Redis restart/failover, dữ liệu chưa bền vững | Có thể mất thay đổi theo cấu hình persistence/replication | Thiết kế RDB/AOF, backup và yêu cầu độ bền |

**Mẫu List trên hướng đến at-least-once khi có recovery thích hợp; nó không cung cấp exactly-once.** Khi job có tác động không thể lặp lại như thanh toán, gửi email hoặc trừ kho, phải có idempotency key và trạng thái nghiệp vụ lưu bền đủ mạnh.

## 7. Recovery: phát hiện và chuyển lại công việc bị kẹt

`LMOVE`/`BLMOVE` chỉ bảo vệ bước chuyển **ready → processing**. Chúng không ghi nhận thời gian job bắt đầu xử lý và không tự thu hồi job nếu worker không ack.

Một cơ chế recovery thường cần:

1. **Định danh duy nhất:** job ID không bị tái sử dụng trong thời gian hệ thống còn có thể retry.
2. **Metadata:** trạng thái, thời điểm claim, worker ID, số lần thử, có thể lưu trong Hash hoặc Sorted Set.
3. **Lease hoặc deadline:** sau khoảng thời gian nhất định, job được đánh giá là nghi ngờ kẹt.
4. **Phát hiện worker sống/chết:** heartbeat hoặc cập nhật tiến độ phù hợp, tránh requeue job chỉ vì tác vụ vốn chạy lâu.
5. **Requeue có kiểm soát:** xóa khỏi processing rồi đẩy về ready, tốt nhất nguyên tử theo cơ chế script/Function có kiểm tra trạng thái.
6. **Giới hạn retry và dead-letter:** không lặp vô hạn các job lỗi vĩnh viễn; ghi lý do và cho phép điều tra.

### 7.1. Vì sao hai lệnh requeue riêng cũng có rủi ro?

Phương án đơn giản:

```redis
LREM processing 1 job:101
LPUSH ready job:101
```

Nếu tiến trình recovery chết giữa hai lệnh, job lại biến mất khỏi cả hai List. Đây là đúng loại khoảng trống mà `LMOVE` ban đầu muốn tránh.

Với job ID đang nằm ở phía đầu/đuôi của processing, có thể dùng `LMOVE processing ready ...` để chuyển nguyên tử, **nhưng lệnh này không tìm theo một job ID bất kỳ ở giữa List**. Nếu cần chọn chính xác một job đã hết lease ở vị trí bất kỳ, có thể dùng Lua script/Function kết hợp đọc metadata, `LREM` đúng ID và `LPUSH` trong cùng một lần thực thi server; script phải kiểm tra số phần tử thực sự bị xóa và trạng thái lease trước khi thêm vào ready. Nếu job không có ở processing, **không** được đẩy lại vô điều kiện.

Ngay cả cơ chế requeue nguyên tử vẫn không ngăn worker cũ hoàn tất một tác dụng bên ngoài sau khi recovery coi nó là chết. Điều đó cần idempotency hoặc fencing ở tầng nghiệp vụ.

### 7.2. Khi nào nên chuyển sang Redis Streams?

Redis Streams cung cấp consumer groups và các công cụ quản lý thông điệp đang chờ như `XREADGROUP`, `XACK`, `XPENDING` và `XAUTOCLAIM`. Nếu cần quản lý nhiều consumer, theo dõi pending, khôi phục sau crash, giữ lịch sử sự kiện và đo độ trễ, Streams có thể là cấu trúc phù hợp hơn việc tự ghép List + Hash + Sorted Set + script.

Tuy nhiên, dùng Streams cũng **không tự mang lại exactly-once** cho hệ thống bên ngoài Redis. Việc ghi nhận kết quả vào database, retry và idempotency vẫn là trách nhiệm thiết kế ứng dụng.

## 8. Thứ tự FIFO, LIFO và mức độ công bằng

Với List, thứ tự nhận job phụ thuộc **cặp hướng producer/consumer**:

| Producer | Consumer | Thứ tự xử lý thông thường |
| --- | --- | --- |
| `LPUSH ready id` | `LMOVE ready processing RIGHT LEFT` | FIFO: phần tử được push trước nằm ở đuôi và được lấy trước |
| `RPUSH ready id` | `LMOVE ready processing LEFT RIGHT` | FIFO: phần tử được append trước nằm ở đầu và được lấy trước |
| `LPUSH ready id` | `LMOVE ready processing LEFT LEFT` | LIFO: phần tử mới thường lấy trước |
| `RPUSH ready id` | `LMOVE ready processing RIGHT RIGHT` | LIFO: phần tử mới thường lấy trước |

Tính FIFO ở đây là thứ tự **claim** các phần tử trên một List. Khi có nhiều worker xử lý đồng thời, **thứ tự hoàn tất công việc có thể khác** thứ tự claim: job đơn giản bắt đầu sau có thể hoàn tất trước. Nếu nghiệp vụ yêu cầu hoàn tất đúng thứ tự, cần chiến lược phân vùng một worker cho từng luồng hoặc cơ chế sequencing/coordination, đổi lại giảm song song.

Không dùng một List đơn lẻ như bằng chứng duy nhất về thứ tự toàn cục khi producer ở nhiều node Redis hoặc khi có retry/requeue; job được đưa lại vào ready có thể thay đổi thứ tự xử lý thực tế.

## 9. Redis Cluster: hai key của lệnh phải tương thích hash slot

`LMOVE` và `BLMOVE` đều truy cập **hai Redis key**: nguồn và đích. Trong Redis Cluster chuẩn, lệnh nhiều key phải hoạt động với các key cùng **hash slot**. Nếu source và destination ở slot khác nhau, có thể nhận lỗi:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

Hai key có chung prefix không tự động cùng slot:

```text
jobs:ready
jobs:processing
```

Dùng hash tag của **đúng một hàng đợi logic**:

```text
jobs:{email}:ready
jobs:{email}:processing

jobs:{invoice}:ready
jobs:{invoice}:processing
```

Hai key có `{email}` cùng hash slot với nhau, nên có thể dùng:

```redis
BLMOVE jobs:{email}:ready jobs:{email}:processing RIGHT LEFT 5
```

Còn các key của `{invoice}` có thể nằm ở slot khác để phân tán tải. Không đặt mọi queue dưới một hash tag chung `{all}` nếu việc đó tạo hot slot. Khi có nhiều tenant hoặc queue, chọn tag theo phạm vi nghiệp vụ cần di chuyển nguyên tử.

### 9.1. Cluster không giải quyết hot key tự động

Một List ready có lưu lượng rất cao vẫn thuộc **một Redis node** tại một thời điểm, dù cluster có hàng chục node. Cần quan sát lệnh/giây, CPU, memory và độ trễ của node đó. Khi thực sự cần phân tán, có thể tạo nhiều queue theo shard, tenant hoặc nhóm việc rồi điều phối consumer đọc các queue tương ứng. Điều này ảnh hưởng thứ tự toàn cục và logic recovery, nên cần đo và phân tích trước khi chia.

Trong failover hoặc resharding, client có thể cần xử lý `MOVED`/`ASK`, kết nối lại và trường hợp kết quả `BLMOVE` không xác định do mất phản hồi. Dùng Redis client cluster-aware có hỗ trợ blocking command theo phiên bản triển khai; không suy ra mọi thư viện sẽ tự phục hồi trạng thái chờ.

## 10. TTL, kích thước List và vòng đời dữ liệu

TTL của Redis áp dụng lên **key chứa toàn bộ List**, không phải mặc định mỗi phần tử. Các điểm cần nhớ:

- `LPUSH`, `RPUSH`, `LPOP`, `RPOP`, `LMOVE`, `BLMOVE` thay đổi phần tử trong List; các thao tác in-place thường **giữ TTL đang có** của key còn tồn tại.
- Nếu List nguồn hết phần tử sau khi chuyển, key nguồn có thể biến mất. Lần tạo mới sau đó không tự khôi phục TTL cũ.
- Nếu List đích chưa có, Redis tạo nó khi chuyển phần tử; **đừng giả định TTL của nguồn được sao chép sang đích**.
- Khi một key chứa List hết hạn, **mọi phần tử còn lại** bị xóa theo vòng đời key. Đặt TTL trên ready/processing queue có thể làm mất job chưa được xử lý.
- Không dùng `EXPIRE` trên queue chỉ để giới hạn số item nếu ứng dụng cần bảo đảm không mất job; hãy thiết kế retention và cơ chế xử lý backlog riêng.

### 10.1. Nên giữ payload và ID ở đâu?

Nếu mỗi phần tử List là JSON lớn, việc di chuyển và lưu trữ có thể tạo áp lực bộ nhớ, network khi trả về và thời gian giải mã. Một lựa chọn là:

```text
jobs:{email}:ready       -> List các ID: job:101, job:102...
jobs:{email}:processing  -> List các ID đã claim
jobs:{email}:payload     -> Hash: job:101 → serialized payload
jobs:{email}:attempts    -> Hash: job:101 → "2"
```

Với mô hình này, cần quản lý vòng đời payload tách biệt: chỉ xóa payload khi job đã hoàn tất và không còn cần retry. Nếu payload hết TTL trước khi job được lấy từ processing, recovery có thể chỉ còn ID mà không có dữ liệu làm việc. **Không có bước di chuyển nào tự tạo TTL đồng bộ trên tất cả key liên quan**; ứng dụng hoặc script phải thiết kế rõ.

## 11. Độ phức tạp và ảnh hưởng hiệu năng

Theo tài liệu Redis, `LMOVE` và `BLMOVE` có **độ phức tạp O(1)** cho việc chuyển một phần tử theo cấu trúc List. Đây là chi phí xử lý lệnh khi có phần tử, không phải khẳng định mọi request sẽ hoàn tất trong vài microsecond.

| Yếu tố | Tác động |
| --- | --- |
| Số lượng phần tử đã có trong source/destination | Thao tác lấy/chèn ở hai đầu không phải duyệt toàn List |
| Nguồn rỗng với `BLMOVE` | Có thể chờ đến timeout; thời gian thực tế không còn là chỉ chi phí thuật toán |
| Kích thước mỗi phần tử | Dữ liệu được trả về qua mạng; payload lớn làm tốn băng thông và giải mã |
| Nhiều worker blocking đồng thời | Mỗi worker có nhu cầu connection và trạng thái chờ trên server |
| Mỗi job gọi Redis nhiều lần | Round-trip và connection pool có thể trở thành bottleneck |
| Nhiều queue trên một node | CPU, memory, eviction, persistence và các lệnh khác ảnh hưởng p95/p99 |
| `LRANGE processing 0 -1` trên List lớn | Có thể trả toàn bộ backlog, chi phí theo số phần tử |
| Recovery quét toàn bộ List | Có thể tốn tài nguyên; danh sách lớn nên duyệt/giới hạn hợp lý |

Một List processing có hàng triệu job có thể khiến việc “đếm” bằng `LLEN` rẻ nhưng việc “liệt kê toàn bộ” bằng `LRANGE ... 0 -1` rất đắt. Cần phân biệt O(1) của `LMOVE` với O(N) của thao tác xử lý hàng loạt phần tử sau đó.

### 11.1. Không tăng số worker vô hạn

Mỗi worker tăng độ đồng thời và có thể tăng thông lượng, nhưng cũng sử dụng connection, CPU, memory và tài nguyên downstream như database, HTTP API. Nếu Redis hoặc service xử lý dữ liệu đã bão hòa, thêm worker có thể làm tăng retry và độ trễ. Đo throughput thực, độ dài ready/processing, thời gian xử lý và số job quá hạn để xác định mức đồng thời phù hợp.

## 12. Java Jedis: nhận một job bằng BLMOVE rồi xác nhận

Ví dụ sau dùng Jedis đồng bộ, với `JedisPool` được khởi tạo khi ứng dụng start. Phương thức và enum được minh họa cho các phiên bản Jedis hỗ trợ `BLMOVE`; hãy đối chiếu chữ ký API với phiên bản trong dự án.

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.args.ListDirection;

public final class QueueConsumer {
    private static final String READY = "jobs:{email}:ready";
    private static final String PROCESSING = "jobs:{email}:processing";

    private final JedisPool pool;

    public QueueConsumer(JedisPool pool) {
        this.pool = pool;
    }

    public boolean consumeOne() {
        String jobId;

        // Connection này có thể bị giữ ở trạng thái blocking tối đa 5 giây.
        try (Jedis jedis = pool.getResource()) {
            jobId = jedis.blmove(
                READY,
                PROCESSING,
                ListDirection.RIGHT,
                ListDirection.LEFT,
                5.0
            );
        }

        if (jobId == null) {
            return false; // Không có phần tử trước khi hết timeout.
        }

        // Hàm nghiệp vụ cần xử lý lại cùng ID một cách an toàn.
        processIdempotently(jobId);

        // Chỉ ACK sau khi công việc đã thành công.
        try (Jedis jedis = pool.getResource()) {
            long removed = jedis.lrem(PROCESSING, 1L, jobId);
            if (removed != 1L) {
                // Có thể đã được recovery/worker khác can thiệp;
                // cần điều tra trước khi coi là đã ACK.
                throw new IllegalStateException("Job not found in processing");
            }
        }

        return true;
    }

    private void processIdempotently(String jobId) {
        // Minh họa: thực tế gọi domain service có idempotency key = jobId.
        System.out.println("Process " + jobId);
    }
}
```

**Giới hạn của ví dụ:** `processIdempotently` chỉ là chỗ đặt logic nghiệp vụ; code không tạo metadata lease, không chạy recovery và không đảm bảo exactly-once. Nếu worker chết sau `BLMOVE` nhưng trước `LREM`, job ở processing chờ công việc khôi phục. Nếu lỗi xảy ra sau khi logic nghiệp vụ hoàn tất nhưng trước ack, một worker khác có thể xử lý lại cùng ID.

### 12.1. Pool và timeout

Với nhiều worker gọi `BLMOVE` trong một pool nhỏ, các connection có thể bị chiếm bởi blocking waits và khiến các endpoint HTTP phải chờ mượn connection. Tách pool dành cho worker hoặc dùng connection quản lý chuyên dụng khi cần. Timeout đọc của Jedis phải dài hơn khoảng chờ blocking cộng thêm biên dự phòng; điều chỉnh theo network và khả năng failover của môi trường.

Không dùng `BLMOVE ... 0` rồi giả định worker có thể shutdown tức thời. Một blocking call vô hạn có thể cần đóng connection hoặc dùng timeout hữu hạn để kiểm tra tín hiệu dừng.

### 12.2. Producer Java đơn giản

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class QueueProducer {
    private final JedisPool pool;

    public QueueProducer(JedisPool pool) {
        this.pool = pool;
    }

    public void enqueue(String jobId) {
        if (jobId == null || jobId.isBlank()) {
            throw new IllegalArgumentException("jobId is required");
        }
        try (Jedis jedis = pool.getResource()) {
            jedis.lpush("jobs:{email}:ready", jobId);
        }
    }
}
```

Ứng dụng phải đảm bảo `jobId` là ID duy nhất của một công việc logic. Trong Java thật, kiểm tra tính duy nhất/idempotency phải được thiết kế tại nơi tạo job hoặc ở transaction/nguồn dữ liệu có thẩm quyền; `LPUSH` tự nó vẫn chấp nhận cùng một chuỗi nhiều lần.

## 13. Quan sát và xử lý sự cố

Một queue có thể hoạt động bình thường dù List processing đôi khi có phần tử: đó là các job đang được nhận. Điều đáng quan tâm là **số job kẹt quá lâu**, không chỉ số lượng tuyệt đối.

| Cần quan sát | Lệnh / nguồn số liệu | Ý nghĩa |
| --- | --- | --- |
| Số job sẵn sàng | `LLEN ready` | Backlog chờ claim |
| Số job đang xử lý | `LLEN processing` | Cần kết hợp tuổi job; không phải mọi item đều bị kẹt |
| Job đầu/cuối vài vị trí | `LRANGE key 0 9` hoặc `LRANGE key -10 -1` | Kiểm tra mẫu, tránh lấy toàn List |
| Thời gian Redis thực thi lệnh | `INFO commandstats`, `SLOWLOG GET 10` | Không bao gồm thời gian blocking chờ như thời gian thực thi lệnh thường |
| Số client đang chặn | `INFO clients` → `blocked_clients` | Tăng theo consumer sử dụng lệnh blocking; phải đối chiếu tải |
| Socket và loại lệnh | `CLIENT LIST` | Kiểm tra client, trạng thái và các chỉ số buffer |
| Memory List | `MEMORY USAGE key` | Có overhead và cơ chế lấy mẫu |
| Độ trễ ứng dụng | Metric Java p50/p95/p99, lỗi và số lần retry | Tách wait-for-job khỏi thời gian xử lý job |
| Trạng thái recovery | Metric số job quá lease, requeued, attempts, dead-letter | Redis List không cung cấp sẵn mọi thông tin này |

Ví dụ truy vấn trên Redis test:

```redis
LLEN lab:list:006:ready
LLEN lab:list:006:processing
LRANGE lab:list:006:processing 0 9
INFO clients
INFO commandstats
SLOWLOG GET 10
```

`SLOWLOG` chủ yếu ghi thời gian xử lý lệnh trên server, không bao gồm mạng; với lệnh blocking, thời gian chờ dữ liệu không nên bị hiểu là CPU đã bận xử lý trong toàn bộ khoảng chờ. Khi worker báo “BLMOVE 5 giây rất chậm”, phải phân biệt **queue đang rỗng và timeout đúng thiết kế** với **Redis xử lý chậm**.

### 13.1. Triệu chứng và hướng phân tích

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
| --- | --- | --- |
| `LMOVE` trả `nil` | Nguồn rỗng hoặc không tồn tại | `LLEN`, producer, tên key và thứ tự ghi |
| `BLMOVE` trả `nil` sau 5 giây | Không có phần tử trong khoảng chờ | Kiểm tra tốc độ producer và shutdown behavior |
| `WRONGTYPE` | Một key bị dùng làm String/Hash thay vì List | `TYPE source` / `TYPE destination`, quy ước namespace |
| `CROSSSLOT` | Hai key khác slot trên Redis Cluster | Hash tag cùng đơn vị queue |
| Java timeout trước timeout của `BLMOVE` | Driver/socket timeout cấu hình ngắn | Đồng bộ các timeout theo tầng |
| Ready giảm, processing tăng mãi | Worker nhận nhưng không ACK, hoặc downstream lỗi | Lease, job age, lỗi xử lý và recovery |
| Một job xử lý hai lần | Retry hoặc requeue trong khi worker cũ còn chạy | Idempotency/fencing/dedup |
| Queue không mất job nhưng hệ thống vẫn không bền vững | Persistence/replication chưa đáp ứng yêu cầu | Kiểm tra AOF/RDB, failover và backup |
| List có hàng triệu item, endpoint giám sát chậm | Dùng `LRANGE 0 -1` thay vì `LLEN`/lấy mẫu | Giới hạn phạm vi đọc |

## 14. Bài thực hành trên Redis riêng

Thực hiện trên instance Redis test có hỗ trợ Redis 6.2+, không xóa dữ liệu ngoài prefix `lab:list:006:`. Mỗi đoạn có kỳ vọng rõ để có thể tự đối chiếu.

### 14.1. Quan sát bốn hướng LMOVE

Khởi tạo List:

```redis
RPUSH lab:list:006:from A B C
RPUSH lab:list:006:to X Y
LMOVE lab:list:006:from lab:list:006:to RIGHT LEFT
LRANGE lab:list:006:from 0 -1
LRANGE lab:list:006:to 0 -1
```

Kỳ vọng lấy `C`, nguồn `[A, B]`, đích `[C, X, Y]`.

Để thử một tổ hợp khác, **xóa đúng hai key thử nghiệm và tạo lại cùng dữ liệu**:

```redis
UNLINK lab:list:006:from lab:list:006:to
RPUSH lab:list:006:from A B C
RPUSH lab:list:006:to X Y
LMOVE lab:list:006:from lab:list:006:to LEFT RIGHT
LRANGE lab:list:006:from 0 -1
LRANGE lab:list:006:to 0 -1
```

Kỳ vọng lấy `A`, nguồn `[B, C]`, đích `[X, Y, A]`.

### 14.2. Thử BLMOVE không có nguồn

Trên một Redis test, dùng key chưa tồn tại:

```redis
BLMOVE lab:list:006:empty lab:list:006:processing RIGHT LEFT 3
```

Lệnh có thể chờ khoảng 3 giây rồi trả `nil`. Không cần chạy `KEYS *` để xác nhận; dùng `EXISTS` hoặc `LLEN` trên đúng key.

### 14.3. Thử thức dậy khi producer ghi dữ liệu

Mở hai terminal cùng kết nối Redis test.

**Terminal A:**

```redis
BLMOVE lab:list:006:wakeup lab:list:006:processing RIGHT LEFT 10
```

**Terminal B** (gửi trong thời gian terminal A còn chờ):

```redis
LPUSH lab:list:006:wakeup job:201
```

Terminal A thường trả `job:201` ngay sau khi dữ liệu đến, không cần đợi hết 10 giây. Kiểm tra:

```redis
LLEN lab:list:006:wakeup
LRANGE lab:list:006:processing 0 -1
LREM lab:list:006:processing 1 job:201
```

Nếu terminal B gửi quá muộn, terminal A đã hết timeout; chạy lại trong khoảng chờ để quan sát cơ chế blocking.

### 14.4. Mẫu nhận job và ACK

```redis
LPUSH lab:list:006:ready job:301 job:302 job:303
BLMOVE lab:list:006:ready lab:list:006:processing RIGHT LEFT 5
LRANGE lab:list:006:ready 0 -1
LRANGE lab:list:006:processing 0 -1
LREM lab:list:006:processing 1 job:301
```

Kỳ vọng `job:301` được lấy trước vì producer dùng `LPUSH` và consumer lấy từ `RIGHT`. Lệnh `LREM` chỉ tượng trưng cho **ACK sau khi đã xử lý thành công**; đừng dùng nó trước bước nghiệp vụ thực tế.

### 14.5. Dọn bài thực hành

```redis
UNLINK lab:list:006:demo lab:list:006:src lab:list:006:dst
UNLINK lab:list:006:rotate lab:list:006:from lab:list:006:to
UNLINK lab:list:006:empty lab:list:006:processing lab:list:006:wakeup
UNLINK lab:list:006:ready
```

Chỉ dọn các key bạn vừa tạo và sở hữu trên instance test. Không dùng `FLUSHDB`, `FLUSHALL` hay xóa namespace khác.

## 15. Sai lầm thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đảo nhầm `RIGHT LEFT` thành `LEFT RIGHT` | Thứ tự claim và vị trí processing khác dự kiến | Vẽ List trái→phải và kiểm thử mỗi hướng |
| Dùng `RPOP` rồi `LPUSH` tách rời | Job có thể mất khỏi cả hai List khi crash | Dùng một `LMOVE` / `BLMOVE` |
| Cho rằng chuyển vào processing đồng nghĩa xử lý hoàn tất | Không có ACK/recovery | Chỉ `LREM` sau xử lý thành công |
| Dùng cùng một giá trị cho nhiều job | `LREM 1` có thể xác nhận nhầm | Job ID duy nhất, payload tách biệt |
| Dùng `BLMOVE` trong pool HTTP quá nhỏ | Connection bị chiếm chờ; request khác đợi pool | Pool/connection consumer riêng |
| Client read timeout ngắn hơn `BLMOVE timeout` | Timeout giả do cấu hình | Thống nhất thời hạn theo từng tầng |
| Requeue bằng `LREM` rồi `LPUSH` riêng | Có khoảng mất job khi recovery chết | Script/Function nguyên tử có kiểm tra |
| Không bảo vệ khỏi worker cũ chạy tiếp | Xử lý lặp sau requeue | Lease + idempotency/fencing |
| Lưu cả payload lớn trong List | Tăng memory và kích thước phản hồi | Lưu ID, payload ở nơi có vòng đời phù hợp |
| Cho ready/processing hết TTL không kiểm soát | Mất công việc chưa xử lý | Quản lý TTL/retention tách biệt |
| Dùng hai key khác slot trong Cluster | `CROSSSLOT` | Hash tag theo hàng đợi |
| Gọi `LRANGE processing 0 -1` liên tục | Đọc mọi job, tốn thời gian và bandwidth | `LLEN`, lấy mẫu có giới hạn, metadata lease |
| Coi kết quả blocking timeout là Redis CPU chậm | Chẩn đoán sai | Đo riêng thời gian chờ job và thời gian xử lý |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** List nguồn `[A, B, C]` và đích `[X, Y]`. Sau `LMOVE source destination RIGHT LEFT`, hai danh sách và phản hồi là gì?

**Câu 2.** Khi nguồn rỗng, `LMOVE` khác `BLMOVE ... 5` như thế nào? `BLMOVE ... 0` có ý nghĩa gì?

**Câu 3.** Với producer dùng `LPUSH`, cần chọn hướng nào của `BLMOVE` để worker claim job theo FIFO?

**Câu 4.** Vì sao `RPOP ready` rồi `LPUSH processing` riêng có thể làm mất job khi worker crash? `LMOVE` giải quyết được phần nào?

**Câu 5.** Worker nhận `job:101` từ `BLMOVE` rồi hoàn thành nghiệp vụ, nhưng crash trước `LREM processing 1 job:101`. Điều gì xảy ra nếu recovery requeue job đó?

**Câu 6.** `BLMOVE` có thể tự phát hiện job xử lý quá lâu và đưa lại ready không? Những thành phần bổ sung cần có?

**Câu 7.** Nếu hai key `jobs:ready` và `jobs:processing` nằm trên hai slot của Redis Cluster, vấn đề gì xảy ra? Cho một cách đổi tên key phù hợp.

**Câu 8.** Source List có TTL còn 30 giây, destination chưa tồn tại. Sau khi chuyển một phần tử, có được giả định destination tự nhận TTL 30 giây không?

**Câu 9.** Tại sao dùng `BLMOVE` timeout 10 giây nhưng đặt command read timeout của Java là 1 giây có thể làm worker liên tục báo lỗi?

**Câu 10.** Khi nào Redis Streams phù hợp hơn List + `BLMOVE`, và dùng Streams có tự bảo đảm exactly-once với database ngoài Redis không?

**Gợi ý trả lời:** (1) Trả `C`; nguồn `[A, B]` và đích `[C, X, Y]`. (2) `LMOVE` trả `nil` ngay; `BLMOVE` chờ đến 5 giây; timeout 0 có thể chờ vô hạn. (3) `RIGHT LEFT` để lấy phần tử cũ ở đuôi. (4) Crash giữa hai lệnh làm job biến mất; `LMOVE` chuyển nguyên tử. (5) Job có thể xử lý lại; phải có idempotency. (6) Không; cần metadata, lease, watchdog, requeue có kiểm tra. (7) `CROSSSLOT`; dùng `jobs:{email}:ready` và `jobs:{email}:processing`. (8) Không, TTL không tự sao chép giữa key. (9) Java timeout trước khi Redis hết thời gian chờ hợp lệ. (10) Streams có consumer groups, pending/ack/claim nhưng nghiệp vụ ngoài Redis vẫn cần idempotency.

## Tài liệu tham khảo

- [Redis LMOVE — cú pháp, bốn hướng và độ phức tạp](https://redis.io/docs/latest/commands/lmove/)
- [Redis BLMOVE — blocking, timeout và phản hồi](https://redis.io/docs/latest/commands/blmove/)
- [Redis RPOPLPUSH — lệnh cũ và thay thế bằng LMOVE](https://redis.io/docs/latest/commands/rpoplpush/)
- [Redis BRPOPLPUSH — lệnh cũ và thay thế bằng BLMOVE](https://redis.io/docs/latest/commands/brpoplpush/)
- [Redis Lists — cấu trúc dữ liệu và mẫu hàng đợi](https://redis.io/docs/latest/develop/data-types/lists/)
- [Redis reliable queue pattern — xử lý và khôi phục](https://redis.io/docs/latest/commands/rpoplpush/)
- [Redis LREM — xác nhận bằng cách bỏ job khỏi processing](https://redis.io/docs/latest/commands/lrem/)
- [Redis EXPIRE — TTL của key](https://redis.io/docs/latest/commands/expire/)
- [Redis Streams và consumer groups](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis XAUTOCLAIM — chuyển lại pending message trong Streams](https://redis.io/docs/latest/commands/xautoclaim/)
- [Redis Cluster specification — hash slot và multi-key command](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)

**Ghi nhớ:** `LMOVE`/`BLMOVE` giúp chuyển **một phần tử nguyên tử giữa hai List**. Lợi ích của `BLMOVE` là đợi dữ liệu thay vì polling. Để xây dựng một hàng đợi nghiệp vụ đáng tin cậy, cần thêm ACK, phục hồi job kẹt, giới hạn retry, idempotency và chính sách lưu bền phù hợp; chỉ chọn List khi những trách nhiệm đó được thiết kế rõ ràng.
