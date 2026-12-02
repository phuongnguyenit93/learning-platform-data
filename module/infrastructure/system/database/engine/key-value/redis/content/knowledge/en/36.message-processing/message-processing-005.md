# Thử lại có giới hạn và thời gian chờ tăng dần

## 1. Retry là một chính sách cấp ngân sách

Một worker đọc yêu cầu gửi email từ Redis Streams rồi gọi nhà cung cấp bên ngoài. Nhà cung cấp trả lỗi tạm thời hoặc worker hết thời gian chờ. Thử lại ngay có thể thành công, nhưng cũng có thể làm dịch vụ đang quá tải chịu thêm hàng nghìn yêu cầu cùng lúc.

**Retry có giới hạn** đặt ra số lần thực thi tối đa, khoảng chờ giữa các lần, thời hạn toàn bộ công việc và hành động khi hết ngân sách. **Exponential backoff** tăng khoảng chờ sau những lần thất bại liên tiếp. **Jitter** phân tán thời điểm thử lại để nhiều worker không đồng loạt quay lại dịch vụ phụ thuộc.

Trong Redis, consumer group giúp theo dõi thông điệp chưa xác nhận, nhưng không tự định nghĩa đầy đủ chính sách retry của nghiệp vụ. Ứng dụng vẫn phải quản lý ngân sách, lịch chạy lại, tính lặp an toàn và các trường hợp kết quả chưa biết.

Sau bài này, người học có thể:

- Phân loại lỗi trước khi quyết định thử lại.
- Định nghĩa chính xác “tối đa N lần” và giữ giới hạn qua restart hoặc chuyển worker.
- Tính backoff có trần, jitter và deadline.
- Phối hợp Redis Streams với Sorted Set để chờ mà không giữ một luồng worker ngủ.
- Tránh mất công việc khi chuyển từ thông điệp lỗi sang lịch retry.
- Xử lý hết ngân sách và quan sát được retry đang cứu hệ thống hay làm nó quá tải.

## 2. Không phải thất bại nào cũng nên thử lại

| Tình huống | Cách xử lý ban đầu | Lý do |
| --- | --- | --- |
| Kết nối bị từ chối trong một sự cố ngắn | Có thể thử lại theo ngân sách | Dịch vụ có thể phục hồi |
| Đối tác báo quá tải hoặc giới hạn lưu lượng | Chờ theo chính sách và tín hiệu từ đối tác | Thử lại ngay thường tăng áp lực |
| Payload thiếu trường bắt buộc | Chuyển lỗi cuối cùng hoặc hàng chờ xử lý lỗi | Cùng dữ liệu sẽ tiếp tục thất bại |
| Không còn quyền truy cập | Kiểm tra cấu hình/quyền, không lặp vô hạn | Thời gian chờ không tự sửa thông tin xác thực |
| Mã nghiệp vụ đã hoàn tất | Trả hoặc đối soát kết quả đã có | Thực hiện lần nữa có thể tạo tác dụng phụ trùng |
| Timeout sau khi đã gửi yêu cầu | Xem là kết quả chưa biết | Bên kia có thể đã thực hiện thành công |

Phân loại cần dựa vào hợp đồng của dịch vụ, mã lỗi và ngữ cảnh. Không dùng một nhánh `catch (Exception)` rồi thử lại mọi thứ. Một lỗi dữ liệu có thể là vĩnh viễn; một lỗi kết nối cũng có thể kéo dài đến quá deadline nghiệp vụ.

Đặc biệt, timeout không chứng minh yêu cầu chưa được thực hiện. Nếu gửi email đã thành công nhưng phản hồi bị mất, retry có thể gửi email lần nữa. Cần một khóa idempotency ổn định theo công việc, hoặc một API đối soát kết quả, trước khi cho phép retry thao tác có tác dụng phụ.

## 3. Định nghĩa lần thử và ngân sách cho rõ

Có hai cách gọi phổ biến:

- `maxAttempts = 5`: tổng cộng tối đa 5 lần, gồm lần đầu và 4 lần thử lại.
- `maxRetries = 5`: sau lần đầu còn được thử lại 5 lần, tổng cộng tối đa 6 lần.

Bài này dùng **attempt bắt đầu từ 1** và `maxAttempts = 5`.

```text
Attempt 1 thất bại → chờ → Attempt 2
Attempt 2 thất bại → chờ → Attempt 3
Attempt 3 thất bại → chờ → Attempt 4
Attempt 4 thất bại → chờ → Attempt 5
Attempt 5 thất bại → kết thúc tự động, chuyển xử lý lỗi
```

Cần ba ngân sách độc lập:

| Ngân sách | Ví dụ | Bảo vệ điều gì? |
| --- | --- | --- |
| Tổng lần thực thi | Tối đa 5 lần cho một `jobId` | Một công việc không chiếm tài nguyên mãi |
| Tổng tuổi công việc | Hết hạn sau 60 giây | Không thực hiện tác vụ đã mất ý nghĩa |
| Tốc độ và mức song song | Tối đa R lần retry/giây, C request đang chạy | Sự cố diện rộng không gây bão retry |

Backoff không thay thế giới hạn tốc độ. Nếu một triệu công việc cùng cần thử lại, dù mỗi công việc chỉ còn một lần retry thì tổng tải vẫn có thể rất lớn.

### 3.1. Bộ đếm phải sống lâu hơn tiến trình

Không đặt ngân sách duy nhất trong biến cục bộ của worker. Khi worker chết hoặc thông điệp chuyển sang consumer khác, bộ đếm cục bộ mất và công việc có thể lại được cấp đủ 5 lần.

Một trạng thái công việc có thể chứa:

```json
{
  "jobId": "mail-812",
  "status": "WAITING_RETRY",
  "attemptsUsed": 3,
  "maxAttempts": 5,
  "generation": "run-3",
  "nextAttemptAt": 1795968004000,
  "deadlineAt": 1795968060000,
  "lastErrorClass": "DEPENDENCY_TIMEOUT"
}
```

Các mốc trên là ví dụ epoch mili giây. `generation` phân biệt các vòng xử lý của cùng công việc; `jobId` ổn định xuyên suốt để nhận diện nghiệp vụ và chống tác dụng phụ trùng.

Để giới hạn số lần thực thi qua cả trường hợp crash, worker cần **xin một lượt thực thi bằng thao tác nguyên tử trước khi gọi nghiệp vụ**. Thao tác đó kiểm tra trạng thái, thời hạn, quyền sở hữu và tăng `attemptsUsed`. Nếu worker chết ngay sau khi được cấp lượt nhưng chưa kịp gọi dịch vụ, lượt đó có thể bị tiêu hao. Đây là lựa chọn thận trọng để không cấp ngân sách vô hạn khi không biết lần trước đã chạy tới đâu.

Nếu chỉ tăng bộ đếm sau khi bắt được exception, một worker liên tục crash trước nhánh exception có thể chạy lại mãi mà không tiêu hao ngân sách. Khi phục hồi một lần chạy có kết quả chưa biết, phải đối soát hoặc cấp lượt mới có tính vào ngân sách, không tự đặt số lần về 0.

### 3.2. Giới hạn nghiệp vụ khác với số lần truyền qua mạng

Một lần gọi trong mã ứng dụng có thể chứa nhiều retry ẩn trong HTTP client hoặc SDK. Nếu worker cho 5 lần và SDK cho 3 lần truyền mỗi lần gọi, dịch vụ bên ngoài có thể nhận tới 15 lần truyền.

Cần xác định giới hạn đang áp dụng cho số lượt nghiệp vụ hay số request thực tế. Nếu muốn giới hạn cứng số request ra ngoài, mọi tầng retry phải dùng chung ngân sách hoặc tắt retry tự động ở các tầng không kiểm soát được.

## 4. Exponential backoff có trần

Sau lần thất bại thứ `a`, tính cửa sổ chờ:

```text
window(a) = min(cap, base × 2^(a - 1))
```

Ví dụ `base = 1 giây`, `cap = 8 giây`, `maxAttempts = 5`:

| Lần vừa thất bại | Còn được thử lại? | Cửa sổ chờ trước lần tiếp theo |
| --- | --- | --- |
| 1 | Có, chạy lần 2 | 1 giây |
| 2 | Có, chạy lần 3 | 2 giây |
| 3 | Có, chạy lần 4 | 4 giây |
| 4 | Có, chạy lần 5 | 8 giây |
| 5 | Không | Không tạo thêm lịch retry |

Trần tránh thời gian chờ tăng vô hạn. Tuy nhiên, đạt trần không có nghĩa được thử mãi ở khoảng chờ đó; giới hạn tổng lần vẫn áp dụng.

Trong triển khai tổng quát, cần tránh tràn số khi nhân `base × 2^(a - 1)`. Có thể nhân đôi có kiểm tra cho tới khi chạm trần, thay vì dịch bit trực tiếp với một số lần thử không được kiểm soát.

## 5. Jitter phân tán thời điểm quay lại

Nếu 10.000 thông điệp cùng thất bại lúc 10:00:00 và đều chờ đúng 1, 2, 4 giây, chúng vẫn đồng loạt quay lại. Đường tải bị dời sang thời điểm khác chứ chưa được phân tán.

Với **full jitter**:

```text
delay(a) được chọn ngẫu nhiên đều trong [0, window(a)]
```

Sau lần lỗi thứ 3, cửa sổ là 4 giây. Các công việc có thể nhận độ trễ 0,3; 1,8; 2,6 hoặc 3,9 giây thay vì cùng chờ đúng 4 giây.

Full jitter có thể chọn giá trị rất gần 0. Nếu hệ thống cần khoảng nghỉ tối thiểu, có thể chọn một biến thể như ngẫu nhiên đều trong `[100 ms, window]`, với điều kiện cửa sổ không nhỏ hơn mức sàn. Phải mô tả đúng biến thể đang dùng để tính ngân sách thời gian và kiểm thử.

Jitter không bảo đảm khoảng cách tối thiểu giữa hai request bất kỳ của toàn hệ thống. Nhiều giá trị ngẫu nhiên vẫn có thể gần nhau; giới hạn tốc độ và mức song song tiếp tục cần thiết. Động cơ sử dụng timeout, backoff và jitter được trình bày trong [Amazon Builders’ Library](https://d1.awsstatic.com/builderslibrary/pdfs/timeouts-retries-and-backoff-with-jitter.pdf).

### 5.1. Ví dụ chính sách trong Java

Đoạn mã sau chỉ tính độ trễ; không ngủ trên luồng consumer và không thực hiện lệnh Redis:

```java
import java.util.OptionalLong;
import java.util.concurrent.ThreadLocalRandom;

final class RetryPolicy {
    private static final int MAX_ATTEMPTS = 5;
    private static final long BASE_MS = 1_000;
    private static final long CAP_MS = 8_000;

    OptionalLong delayAfterFailure(int failedAttempt) {
        if (failedAttempt < 1) {
            throw new IllegalArgumentException("attempt starts at 1");
        }
        if (failedAttempt >= MAX_ATTEMPTS) {
            return OptionalLong.empty();
        }

        long window = BASE_MS;
        for (int a = 1; a < failedAttempt; a++) {
            // Các hằng số nhỏ ở đây bảo đảm phép nhân không tràn.
            window = Math.min(CAP_MS, window * 2);
        }

        long delayMs = ThreadLocalRandom.current().nextLong(window + 1);
        return OptionalLong.of(delayMs);
    }
}
```

`OptionalLong.empty()` nghĩa là không còn lượt tự động; nó khác với `OptionalLong.of(0)`, vốn là một lần retry hợp lệ được chọn không có độ trễ bổ sung.

Trong mã sản phẩm, nên cho phép truyền nguồn ngẫu nhiên và đồng hồ vào để kiểm thử các biên mà không phải chờ theo thời gian thực. Các giá trị chính sách cần được cấu hình theo loại lỗi và dịch vụ phụ thuộc, không sao chép nguyên hằng số cho mọi tác vụ.

## 6. Deadline bao phủ cả chờ, xử lý và lịch chạy

Giới hạn lần thử không giới hạn tổng thời gian nếu từng request không có timeout. Ngược lại, timeout từng request không giới hạn tổng tuổi công việc nếu được thử lại mãi.

Đặt:

```text
tổng thời gian ≈ tổng thời gian thực thi
               + tổng khoảng chờ retry
               + thời gian xếp hàng và điều phối
```

Với 5 lần thực thi, mỗi lần tối đa 5 giây, các cửa sổ chờ 1, 2, 4, 8 giây có tổng tối đa 15 giây. Phần thực thi và backoff có thể tiêu tốn tới khoảng 40 giây, chưa tính độ trễ hàng đợi, lịch poll và sự cố hạ tầng. Full jitter làm tổng chờ kỳ vọng nhỏ hơn tổng cửa sổ, nhưng không nên dùng kỳ vọng làm giới hạn cứng của deadline.

Trước khi tạo lịch tiếp theo:

1. Kiểm tra còn lượt thực thi hay không.
2. Tính `dueAt = now + delay`.
3. Kiểm tra `dueAt` có còn trước deadline nghiệp vụ không.
4. Khi thông điệp thật sự được lấy ra chạy, kiểm tra deadline một lần nữa.
5. Giới hạn timeout lời gọi bằng thời gian còn lại thích hợp.

Một lịch có `dueAt` trước deadline vẫn có thể bị chạy muộn vì scheduler dừng hoặc worker bão hòa. Do đó không chỉ kiểm tra thời hạn khi ghi lịch.

Nếu dịch vụ phụ thuộc trả hướng dẫn chờ, hãy xử lý theo hợp đồng đã thống nhất. Không giảm một khoảng chờ bắt buộc của đối tác xuống chỉ vì backoff của ứng dụng có trần nhỏ hơn. Nếu thời gian cần chờ vượt deadline, chuyển sang kết quả hết hạn hoặc quy trình xử lý riêng.

Đối với deadline nằm trong Redis, nên dùng cùng nguồn thời gian máy chủ để ghi và đọc các score. Với phép đo thời gian chờ I/O trong JVM, dùng cơ chế timeout/đồng hồ đơn điệu phù hợp; không nhầm thời gian đo khoảng với epoch dùng cho lịch lưu trữ.

## 7. PEL giúp phục hồi giao nhận, không tự tạo lịch exponential backoff

Consumer group ghi nhận thông điệp đã giao nhưng chưa được xác nhận trong Pending Entries List, thường gọi là PEL. `XREADGROUP` với `>` đọc thông điệp chưa giao trước đó; nó không tự phát lại mọi pending entry. Khi xử lý xong, `XACK` loại thông điệp khỏi PEL của group. Xem [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/) và [XACK](https://redis.io/docs/latest/commands/xack/).

Ví dụ luồng đọc cơ bản:

```redis
XGROUP CREATE jobs:{mail:p03}:ready mail-workers 0 MKSTREAM
XREADGROUP GROUP mail-workers worker-7 COUNT 10 BLOCK 2000 STREAMS jobs:{mail:p03}:ready >
```

Lệnh tạo group dành cho bước khởi tạo; khi group đã có, không tạo lại theo mỗi vòng poll.

Khi consumer chết, consumer khác có thể dùng `XAUTOCLAIM` để nhận lại entry pending đã đủ idle. Tuy nhiên:

- `min-idle-time` là điều kiện giao nhận lại, không phải lịch backoff riêng cho mọi lần lỗi.
- Claim thay đổi quyền sở hữu entry, không chứng minh worker cũ đã dừng thực thi.
- Thời gian idle tăng trong khi một request chậm nhưng vẫn đang chạy.
- Số lần giao của PEL không đồng nhất với số lần nghiệp vụ đã thật sự bắt đầu.

Thông thường claim làm tăng delivery count; `JUSTID` có hành vi khác và không tăng bộ đếm này. Thông tin này hữu ích để phát hiện thông điệp bất thường, nhưng không nên thay thế sổ ngân sách nghiệp vụ. Xem [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

Nếu dùng một thiết kế chỉ giữ lỗi trong PEL, cần thêm metadata để biết entry nào đến hạn thử lại, đã dùng bao nhiêu lượt và đã quá deadline chưa. Cứ claim mọi pending entry sau một ngưỡng cố định sẽ không tự tạo ra chuỗi chờ 1, 2, 4, 8 giây.

## 8. Tách thông điệp sẵn sàng và lịch chờ retry

Một cách rõ ràng là dùng Streams cho công việc sẵn sàng và Sorted Set cho lịch đến hạn.

| Khóa theo partition | Kiểu | Nội dung |
| --- | --- | --- |
| `jobs:{mail:p03}:ready` | Stream | Envelope sẵn sàng cho consumer |
| `jobs:{mail:p03}:retry` | Sorted Set | Member là `retryId`, score là `dueAt` |
| `jobs:{mail:p03}:retry-data` | Hash | Field `retryId` chứa envelope chờ |
| `jobs:{mail:p03}:state` | Hash hoặc trạng thái tương đương | Ngân sách và vòng đời theo `jobId` |
| `jobs:{mail:p03}:settled` | Hash hoặc kho dấu xử lý | Quyết định đã bàn giao của entry nguồn |
| `jobs:{mail:p03}:dead` | Stream | Công việc cần đối soát/xử lý lỗi cuối |

Tất cả khóa có tag `{mail:p03}` để các chuyển trạng thái nhiều khóa trong partition có thể chạy trong cùng slot Redis Cluster. Mỗi partition khác có tag khác để phân tải. Một tag duy nhất cho mọi email sẽ giới hạn khả năng phân phối tải.

Envelope retry có thể chứa:

```json
{
  "jobId": "mail-812",
  "retryId": "mail-812:after-run-3",
  "afterAttempt": 3,
  "deadlineAt": 1795968060000,
  "payloadRef": "mail-payload/812"
}
```

`afterAttempt` mô tả lịch được tạo sau lượt nào; nó không tự cấp quyền chạy lượt mới. Worker vẫn xin một lượt từ trạng thái authoritative. `retryId` ổn định cho một quyết định retry giúp đối soát và chống ghi lặp lịch đó.

```text
Ready Stream → Consumer → Thực thi
                         ├── Thành công → ghi kết quả → ACK
                         ├── Lỗi cuối / hết ngân sách → Dead → ACK
                         └── Lỗi tạm thời → Retry Sorted Set → ACK nguồn
                                                ↓ đến hạn
                                           Ready Stream mới
```

Không dùng TTL hoặc keyspace notification làm bộ hẹn giờ chính xác cho từng công việc. Score deadline cho phép scheduler chủ động tìm công việc đã đến hạn và đọc lại sau khi khởi động lại.

## 9. Bàn giao retry an toàn trước khi ACK

Cách sai dễ gặp:

```text
XACK entry nguồn
tiến trình chết
chưa ghi lịch retry
```

Kết quả là group đã hết trách nhiệm phục hồi entry trong khi công việc tiếp theo chưa tồn tại.

Đảo thứ tự thành “ghi retry rồi ACK” cải thiện nguy cơ mất nhưng vẫn có cửa sổ ghi lặp: tiến trình chết sau khi ghi lịch và trước ACK, entry nguồn được nhận lại rồi tạo lịch lần nữa.

Một thao tác bàn giao nên có hợp đồng như sau:

```text
Trong một chuyển trạng thái nguyên tử ở cùng partition:
  1. Kiểm tra dấu settled của entry nguồn; đã có thì trả quyết định cũ.
  2. Kiểm tra jobId, generation/owner, ngân sách và deadline.
  3. Ghi trạng thái WAITING_RETRY và nextAttemptAt.
  4. Ghi envelope vào retry-data và dueAt vào retry Sorted Set.
  5. Ghi dấu settled gắn với group + entry nguồn.
  6. XACK entry nguồn.
```

Đây là giả mã mô tả yêu cầu, chưa phải một script hoàn chỉnh có thể dùng trực tiếp. Lua hoặc Redis Functions có thể ghép các thao tác này; tất cả khóa phải được truyền rõ ràng và nằm trong phạm vi slot cho phép.

Dấu settled quan trọng hơn việc chỉ dùng `ZADD NX`. Nếu scheduler đã chuyển retry thành entry mới rồi xóa member khỏi Sorted Set, một yêu cầu bàn giao cũ bị phát lại có thể tạo lại lịch đó. Dấu đã quyết định giữ được ký ức rằng entry nguồn đã được xử lý, kể cả khi lịch đã chạy xong.

Dấu này phải được giữ đủ lâu so với cửa sổ replay, phục hồi và thời gian lưu entry nguồn. Nếu xóa dấu và trạng thái ngân sách quá sớm trong khi thông điệp cũ vẫn có thể được đọc lại, công việc có thể được cấp ngân sách mới ngoài ý muốn.

Tính nguyên tử của script là không có lệnh client khác chen giữa, không phải transaction có rollback cho mọi lỗi chạy. Cần kiểm tra đầu vào/kiểu dữ liệu trước khi ghi, xử lý lỗi vận hành và có đối soát cho trạng thái dở dang. Các nguyên tắc này được giải thích trong [hướng dẫn thực thi Lua của Redis](https://redis.io/docs/latest/develop/programmability/eval-intro/).

## 10. Scheduler chuyển công việc đến hạn trở lại Stream

Scheduler poll theo chu kỳ ngắn, lấy một số lượng có giới hạn công việc `dueAt <= now`, rồi đưa chúng vào Stream. Việc lựa chọn và di chuyển cần nguyên tử để hai scheduler không cùng chuyển một member.

Ví dụ dưới đây minh họa **một bước chuyển một envelope** trong điều kiện schema đúng. Nó chưa bao gồm toàn bộ trạng thái công việc và hợp đồng bàn giao ở phần trước.

```lua
-- KEYS[1]: jobs:{mail:p03}:retry
-- KEYS[2]: jobs:{mail:p03}:retry-data
-- KEYS[3]: jobs:{mail:p03}:ready

local clock = redis.call('TIME')
local now = tonumber(clock[1]) * 1000
          + math.floor(tonumber(clock[2]) / 1000)

local ids = redis.call(
    'ZRANGEBYSCORE', KEYS[1], '-inf', now, 'LIMIT', 0, 1
)
if #ids == 0 then
    return {0, now}
end

local retryId = ids[1]
local envelope = redis.call('HGET', KEYS[2], retryId)
if not envelope then
    -- Không âm thầm xóa lịch bị thiếu dữ liệu.
    return redis.error_reply('MISSING_RETRY_ENVELOPE')
end

local readyType = redis.call('TYPE', KEYS[3]).ok
if readyType ~= 'none' and readyType ~= 'stream' then
    return redis.error_reply('INVALID_READY_TYPE')
end

local entryId = redis.call(
    'XADD', KEYS[3], '*', 'retryId', retryId, 'envelope', envelope
)
redis.call('ZREM', KEYS[1], retryId)
redis.call('HDEL', KEYS[2], retryId)
return {1, entryId}
```

Không làm ba việc “lấy ra khỏi ZSET, trả về ứng dụng, rồi mới `XADD`” mà không có cơ chế phục hồi. Scheduler có thể chết trong khoảng trống và làm biến mất công việc. Trong ví dụ, dữ liệu chỉ bị loại khỏi lịch sau khi đã thêm entry mới ở cùng script.

Nếu scheduler chết sau khi script thành công nhưng trước khi nhận response, member đã bị loại và lần gọi tiếp không tự chuyển lại member đó. Tuy nhiên, thiết kế vẫn phải chịu được mất dữ liệu do failover theo cấu hình lưu bền/replication, lỗi một phần khi script lỗi và thông điệp đã được tạo ở những đường khác. Consumer không được bỏ cơ chế idempotency.

Khi script báo thiếu envelope, cần cảnh báo và đưa bản ghi hỏng vào quy trình xử lý riêng có lưu vết. Nếu chỉ gọi lại y nguyên mãi, member lỗi đứng đầu có thể ngăn những công việc đến hạn khác được xử lý.

### 10.1. Đến hạn không đồng nghĩa chạy đúng thời điểm

Với chu kỳ poll `P`, một công việc thường được chuyển sau deadline lịch từ 0 tới gần `P`, cộng độ trễ xử lý và xếp hàng. Nếu scheduler ngừng hoạt động, sự chậm trễ có thể lớn hơn nhiều.

```text
retry_lag = thời điểm thực sự chuyển vào ready - dueAt
```

Đây là chỉ số cần quan sát. Backoff là thời điểm sớm nhất cho phép chạy lại, không phải cam kết thời gian thực cứng.

Scheduler nên xử lý theo lô nhỏ hoặc nhiều bước ngắn. Một script quét và chuyển hàng trăm nghìn công việc có thể chặn Redis và làm chính hệ thống retry gây suy giảm độ trễ.

## 11. Khi worker crash, phải phục hồi cả quyền chạy và ngân sách

Xét các điểm chết khác nhau:

| Điểm crash | Trạng thái cần phục hồi |
| --- | --- |
| Trước khi được cấp lượt | Entry có thể được giao lại; chưa tiêu hao lượt nghiệp vụ |
| Sau khi được cấp lượt, trước request | Lượt có thể đã tiêu hao dù chưa có tác dụng phụ |
| Sau khi gửi request, chưa có kết quả | Kết quả chưa biết; cần đối soát hoặc retry có idempotency |
| Sau thành công, trước ACK | Entry có thể được giao lại nhưng không được thực hiện tác dụng phụ lần nữa |
| Sau ghi lịch retry, trước nhận response | Cần dấu settled để nhận ra bàn giao đã hoàn tất |

Một cơ chế claim chỉ thay đổi chủ sở hữu entry trong Redis. Worker cũ có thể bị treo rồi tiếp tục chạy khi worker mới đã bắt đầu. Vì thế trạng thái nên có lease/generation cho lượt chạy và dùng điều kiện kiểm tra generation trước khi ghi quyết định thành công, retry hoặc dead.

Điều kiện đó ngăn worker cũ sửa trạng thái Redis sau khi mất quyền, nhưng không tự ngăn một request bên ngoài đã bay đi. Đích xử lý vẫn cần idempotency hoặc hỗ trợ fencing phù hợp. Không thể ghép một giao dịch Redis với tác dụng phụ của API bất kỳ thành “đúng một lần” chỉ bằng Lua.

Ngưỡng reclaim cần tương thích với thời gian xử lý dự kiến và cơ chế gia hạn quyền xử lý. Ngưỡng quá thấp làm nhiều worker cùng chạy; ngưỡng quá cao kéo dài thời gian phát hiện worker chết. Khi có retry có lịch, đường phục hồi pending entry cũng phải đọc trạng thái job để không bỏ qua `nextAttemptAt`.

## 12. Hết ngân sách là một kết quả cần quản lý

Khi lỗi vĩnh viễn, hết lượt hoặc quá deadline, công việc cần một trạng thái cuối rõ ràng. Có thể ghi vào Dead Letter Stream với:

- `jobId`, phiên bản payload hoặc tham chiếu payload.
- Tổng lượt đã cấp và thời gian từ lúc tạo.
- Phân loại lỗi cuối, mã dịch vụ và thông tin đối soát.
- Nguyên nhân kết thúc: `PERMANENT_ERROR`, `ATTEMPTS_EXHAUSTED`, `DEADLINE_EXCEEDED` hoặc kết quả chưa biết cần đối soát.
- Mã tương quan để nối log, trace và request bên ngoài.

Không ghi mật khẩu, access token hay toàn bộ dữ liệu nhạy cảm vào thông điệp lỗi chỉ để tiện debug. Cần có chính sách lưu giữ và quyền đọc phù hợp.

Chuyển vào dead và ACK nguồn cũng cần một bàn giao có chống lặp. Nếu ACK trước rồi chưa kịp ghi dead, công việc có thể mất dấu. Nếu ghi dead lặp do timeout, hệ thống xử lý lỗi cần nhận biết các bản ghi cùng quyết định.

Nếu lần cuối timeout, không khẳng định nghiệp vụ chắc chắn thất bại. Trạng thái cuối có thể là “hết ngân sách tự động, cần đối soát” vì bên ngoài có thể đã thành công.

Replay từ dead là một quyết định vận hành mới: xác nhận nguyên nhân đã được sửa, kiểm tra tác dụng phụ đã có, chọn giữ hay cấp lại ngân sách một cách có lưu vết và giới hạn tốc độ replay. Không tự hút toàn bộ dead trở lại ready theo vòng lặp vô hạn.

## 13. Ngăn retry khuếch đại sự cố

Một hệ thống có ba tầng, mỗi tầng thử tối đa 3 lần, có thể tạo tới 27 lời gọi ở tầng cuối cho một yêu cầu ban đầu nếu các tầng nhân lẫn nhau. Đưa chính sách về một điểm điều phối rõ ràng thường giúp kiểm soát tốt hơn.

Các biện pháp bổ sung:

- **Giới hạn retry budget toàn cục hoặc theo đối tác:** chỉ cho một phần tải được dùng để thử lại.
- **Giới hạn song song:** không để các lần retry chiếm hết kết nối tới dịch vụ.
- **Circuit breaker:** khi dịch vụ đang lỗi nặng, dừng gọi dồn dập và chỉ mở lại theo cơ chế kiểm tra có giới hạn.
- **Chia công bằng:** tránh một khách hàng hoặc một loại tác vụ lỗi chiếm hết worker.
- **Tách ưu tiên:** cân bằng thông điệp mới và retry để một loại không làm loại kia chờ vô hạn.
- **Quan sát bộ nhớ:** lịch chờ tăng nhanh cũng tiêu thụ Redis, dù các worker không ngủ.

Nếu tốc độ lỗi đưa vào retry lớn hơn tốc độ xử lý có ích, hàng đợi sẽ tăng. Backoff chỉ phân bố thời gian, không tạo thêm năng lực cho dịch vụ phụ thuộc. Khi đó cần giảm nhận việc, tăng năng lực thực tế hoặc thay đổi hợp đồng xử lý.

Redis replication và persistence cũng là một phần của độ tin cậy. Một lệnh được primary chấp nhận không tự chứng minh mọi replica hay đĩa đã có dữ liệu đó. Cần lựa chọn cấu hình, cơ chế xác nhận và đối soát theo yêu cầu mất dữ liệu của công việc; xem [replication của Redis](https://redis.io/docs/latest/manual/replication/). Script nguyên tử không thay thế chính sách lưu bền.

## 14. Chỉ số và thực hành kiểm chứng

Các chỉ số nên tách theo loại công việc và dịch vụ phụ thuộc:

| Chỉ số | Câu hỏi vận hành |
| --- | --- |
| Tỷ lệ thành công theo attempt | Retry lần 4–5 có còn mang lại lợi ích? |
| Số retry được tạo mỗi giây | Hệ thống có đang khuếch đại lỗi? |
| `retry_lag` và tuổi công việc lớn nhất | Scheduler hoặc worker có đang tụt lại? |
| Số lượng ready, pending, retry, dead | Công việc đang tích tụ ở giai đoạn nào? |
| Lượt đã dùng, claim và generation bị từ chối | Có crash loop hoặc tranh chấp quyền chạy? |
| Timeout và lỗi theo phân loại | Chính sách có đang retry lỗi vĩnh viễn? |
| Số tác dụng phụ bị chống trùng | Có cửa sổ response mất hoặc worker chạy đồng thời? |
| Số công việc hết deadline | Retry có còn phù hợp với thời hạn sản phẩm? |

Bài thực hành nên dùng một dịch vụ giả lập và thực hiện các kịch bản sau:

1. **Lỗi tạm thời hai lần rồi thành công:** tổng lượt là 3; hai lịch đầu thuộc đúng cửa sổ backoff.
2. **Luôn thất bại:** với `maxAttempts = 5`, không tạo lượt thứ 6 và có trạng thái cuối kiểm tra được.
3. **Lỗi dữ liệu ngay lần đầu:** không tạo retry nếu được phân loại vĩnh viễn.
4. **Timeout nhưng tác dụng phụ đã thành công:** lần sau dùng cùng idempotency key và không tạo tác dụng phụ thứ hai.
5. **Worker chết sau cấp lượt:** ngân sách không reset khi consumer khác nhận lại entry.
6. **Mất response bàn giao:** gọi lại quyết định không tạo thêm một lịch sau khi retry cũ đã được dispatch.
7. **Hai scheduler cùng poll:** mỗi member đến hạn chỉ được chuyển một lần trong hoạt động bình thường của script.
8. **Scheduler dừng quá deadline:** khi chạy lại, worker không thực hiện tác vụ đã quá hạn chỉ vì nó có mặt trong ready.
9. **Nhiều thông điệp lỗi đồng thời:** jitter làm thời điểm phân tán, còn giới hạn tốc độ giữ lưu lượng trong ngân sách.
10. **Hỏng một envelope:** scheduler cảnh báo và có đường xử lý bản ghi hỏng thay vì âm thầm mất việc hoặc chặn toàn bộ lịch.

Để kiểm tra thuật toán, dùng đồng hồ và nguồn ngẫu nhiên điều khiển được. Để kiểm tra cửa sổ crash, chủ động dừng tiến trình ở các điểm bàn giao. Chỉ kiểm tra kết quả cuối “có gửi được email” sẽ bỏ sót phần lớn lỗi về số lần thực thi, mất việc và tác dụng phụ trùng.

## 15. Câu hỏi tự kiểm tra

1. `maxAttempts = 5` khác `maxRetries = 5` ở đâu?
2. Vì sao tăng `attemptsUsed` chỉ trong nhánh bắt exception không đủ giới hạn một crash loop?
3. Với `base = 1 giây`, `cap = 8 giây`, sau lần thất bại thứ 4 full jitter chọn delay trong khoảng nào?
4. Vì sao `XAUTOCLAIM` sau 30 giây không tự tạo được exponential backoff theo từng công việc?
5. Điều gì xảy ra nếu ACK nguồn trước khi ghi lịch retry?
6. Vì sao `ZADD NX` một mình chưa đủ chống việc phát lại quyết định retry sau khi scheduler đã xóa member?
7. Redis Lua nguyên tử có làm API gửi email và ACK trở thành một giao dịch đúng một lần không?
8. Nếu hết lượt sau một timeout, vì sao cần trạng thái “cần đối soát” thay vì luôn ghi “chưa gửi”?

Một chính sách retry hoàn chỉnh phải trả lời được: công việc nào được thử lại, ai cấp lượt, chờ tới khi nào, chờ ở đâu, giữ trách nhiệm phục hồi bằng cách nào và khi nào dừng tự động. Backoff và jitter chỉ phát huy tác dụng khi các câu trả lời đó thống nhất qua cả đường thành công lẫn đường crash.