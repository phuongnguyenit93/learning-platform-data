# Áp lực ngược, tồn đọng và giới hạn bộ nhớ

## 1. Hàng đợi hấp thụ dao động, không tạo thêm năng lực xử lý

Một dịch vụ nhận 2.000 công việc mỗi giây nhưng các worker chỉ hoàn tất được 1.500 công việc mỗi giây. Redis có thể tiếp tục nhận thông điệp trong một thời gian và làm phía nhận trông vẫn nhanh. Tuy nhiên, mỗi giây có thêm khoảng 500 công việc chưa hoàn tất. Độ trễ và bộ nhớ sẽ tiếp tục tăng nếu không có thay đổi.

**Tồn đọng**, hay backlog, là khối lượng công việc đã nhận nhưng chưa đạt kết quả cuối theo hợp đồng. **Áp lực ngược**, hay backpressure, là cơ chế đưa tín hiệu thiếu năng lực từ phía xử lý về phía tạo việc để giảm tốc độ nhận thêm. **Giới hạn bộ nhớ** là ranh giới tài nguyên phải được bảo vệ trước khi máy chủ hoặc tiến trình ứng dụng bị đẩy vào trạng thái không phục hồi được.

Trong Redis, vấn đề này liên quan đồng thời tới Streams, consumer groups, PEL, lịch retry, retention, cấu hình bộ nhớ và hàng đợi bên trong Java client. Chỉ đặt một con số `MAXLEN` hoặc tăng số worker chưa đủ tạo thành một hệ thống có kiểm soát.

Sau bài này, người học có thể:

- Tính tốc độ tăng backlog và thời gian còn lại trước khi hết ngân sách bộ nhớ.
- Phân biệt chiều dài Stream, thông điệp chưa giao và thông điệp đã giao nhưng chưa ACK.
- Giới hạn việc nhận mới, mức xử lý song song và dữ liệu đang chờ ở từng tầng.
- Chọn retention phù hợp với trách nhiệm xử lý của các consumer group.
- Giải thích vì sao eviction hoặc trimming không thay thế admission control cho công việc cần giữ.
- Xây dựng phản ứng khi tải vượt năng lực mà không âm thầm mất thông điệp.

## 2. Mô hình tốc độ vào và tốc độ hoàn tất

Đặt:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `λ` | Số công việc mới được chấp nhận mỗi giây |
| `μ` | Số công việc đạt kết quả cuối mỗi giây |
| `B(t)` | Số công việc còn tồn đọng tại thời điểm `t` |
| `b` | Bộ nhớ tăng thêm trung bình cho một đơn vị tồn đọng, đo trong điều kiện cụ thể |

Trong một khoảng đo đủ ngắn và tốc độ tương đối ổn định:

```text
B(t + Δt) ≈ max(0, B(t) + (λ - μ) × Δt)
```

Nếu `λ > μ`, backlog tăng. Nếu `λ = μ`, hệ thống không có phần năng lực dư để xóa backlog đã hình thành. Muốn giảm tồn đọng, cần có khoảng thời gian `μ > λ`.

Với `λ = 2.000`, `μ = 1.500` công việc/giây:

```text
tăng backlog = 500 công việc/giây
             = 30.000 công việc/phút
```

Giả sử đo thực nghiệm cho thấy mỗi công việc tồn thêm tương ứng khoảng 2.048 byte và còn 256 MiB ngân sách phù hợp cho phần tăng này:

```text
tăng bộ nhớ ≈ 500 × 2.048 = 1.024.000 byte/giây
thời gian còn lại ≈ 268.435.456 / 1.024.000
                 ≈ 262 giây, khoảng 4,4 phút
```

Đây là ước lượng vận hành với tốc độ và kích thước đã giả định, không phải thời điểm OOM được bảo đảm. Payload thay đổi, PEL tăng, buffer hoặc persistence có thể làm thực tế xấu hơn.

Nếu đang có 300.000 công việc và giảm tốc độ nhận xuống 1.000/giây trong khi hoàn tất 1.500/giây:

```text
thời gian xóa backlog ≈ 300.000 / (1.500 - 1.000)
                     = 600 giây
```

Không lấy `B / μ` khi vẫn tiếp tục nhận công việc mới; phần năng lực thực sự dùng để rút backlog là `μ - λ`.

## 3. Đo tồn đọng ở đúng trạng thái

Một hệ thống xử lý thông điệp có thể chứa công việc ở nhiều nơi:

```text
Producer/outbox
      ↓
Stream chưa giao
      ↓
Đã giao, chưa ACK trong PEL
      ↓
Worker đang chạy hoặc đợi trong JVM
      ├── Hoàn tất
      ├── Lịch retry đang chờ
      └── Hàng chờ xử lý lỗi/đối soát
```

Nếu worker ACK thông điệp gốc sau khi bàn giao thành công vào lịch retry, công việc không còn trong PEL nhưng nghiệp vụ vẫn chưa hoàn tất. Vì vậy, backlog nghiệp vụ không thể được suy ra chỉ từ một bộ đếm Redis.

| Số đo | Thể hiện điều gì? | Không trực tiếp thể hiện điều gì? |
| --- | --- | --- |
| `XLEN` | Số entry đang được giữ trong Stream | Số công việc chưa hoàn tất |
| Group `lag` | Số entry ước lượng chưa giao cho group | Số entry đã giao nhưng xử lý chậm |
| Group `pending` hoặc PEL | Entry đã giao nhưng chưa ACK | Số tác dụng phụ nghiệp vụ thành công |
| Số member retry | Lịch chờ chạy lại | Công việc mới chưa được giao |
| Queue của executor | Việc chờ trong tiến trình worker | Tất cả công việc còn lại ở Redis |
| Tuổi công việc lâu nhất | Một công việc đã chờ lâu tới đâu | Nguyên nhân chính xác của sự chậm trễ |

Các lệnh đọc trạng thái cơ bản:

```redis
XLEN jobs:{invoice:p07}:ready
XINFO GROUPS jobs:{invoice:p07}:ready
XPENDING jobs:{invoice:p07}:ready invoice-workers
XPENDING jobs:{invoice:p07}:ready invoice-workers - + 10
XINFO CONSUMERS jobs:{invoice:p07}:ready invoice-workers
```

Ở Redis 7.0 trở lên, `XINFO GROUPS` có các field `entries-read` và `lag`. Lag có thể là `NULL` khi Redis chưa xác định được do lịch sử tạo/đặt lại group hoặc xóa entry. Không chuyển `NULL` thành 0 trong dashboard. Xem cách diễn giải tại [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/).

Một group có lag bằng 0 nhưng pending bằng 100.000 vẫn có thể đang xử lý rất chậm: worker đã kéo công việc ra khỏi vùng “chưa giao” mà chưa hoàn tất. Nếu chỉ autoscale theo lag, hệ thống có thể bỏ sót tình huống này.

Một Stream có nhiều group cũng làm phép cộng khó hơn. Cùng một entry có thể là công việc chưa hoàn tất đối với hai group nhưng chỉ là một sự kiện nguồn. Cần tách “khối lượng xử lý theo group” và “số nghiệp vụ duy nhất” thay vì cộng tất cả rồi gọi là cùng một chỉ số.

## 4. Tuổi công việc thường quan trọng hơn số lượng

Backlog 10.000 tác vụ có thời gian xử lý 1 mili giây khác xa 10.000 tác vụ cần gọi API mất 2 giây. Tương tự, một hàng đợi có số lượng nhỏ vẫn có thể chứa một công việc bị kẹt suốt nhiều giờ.

Nên lưu các mốc có ý nghĩa trong envelope hoặc trạng thái:

```json
{
  "jobId": "invoice-902",
  "createdAt": 1795968000000,
  "acceptedAt": 1795968000100,
  "deadlineAt": 1795968060000,
  "payloadRef": "invoice-payload/902"
}
```

Có thể tính tuổi từ lúc tạo hoặc từ lúc hệ thống chấp nhận; phải ghi rõ đang dùng mốc nào. Stream ID tự sinh phản ánh thứ tự/mốc thêm vào Redis, không tự chứng minh thời điểm nghiệp vụ được tạo ở nguồn.

Các chỉ số bổ sung:

- Tuổi entry chưa giao lâu nhất của từng group.
- Tuổi pending lâu nhất và thời gian kể từ khi giao gần nhất.
- Phân vị thời gian từ chấp nhận tới kết quả cuối.
- Độ trễ lịch retry so với `dueAt`.
- Tỷ lệ công việc đã quá deadline.

Không dùng entry đầu tiên còn giữ trong Stream làm tuổi backlog nếu entry đó đã được mọi group xử lý xong và chỉ còn vì retention. Cũng không đồng nhất thời gian idle trong PEL với tổng tuổi nghiệp vụ.

Trong trạng thái ổn định với các giả định phù hợp, định luật Little liên hệ số việc trung bình đang ở hệ thống, tốc độ hoàn tất và thời gian lưu trung bình: `L = λ × W`. Quan hệ đó giúp kiểm tra số đo, nhưng không biến một hệ thống đang tăng backlog không giới hạn thành hệ thống ổn định.

## 5. Backpressure phải truyền được về phía tạo việc

Nếu consumer giảm tốc độ đọc mà producer vẫn ghi vô hạn, áp lực chỉ chuyển sang Redis. Nếu Redis từ chối ghi nhưng producer tiếp tục giữ request trong một hàng đợi JVM vô hạn, áp lực lại chuyển sang bộ nhớ producer.

Một đường phản hồi khép kín có thể là:

```text
Worker chậm / backlog tăng / bộ nhớ giảm
                 ↓
Admission controller giảm ngân sách nhận
                 ↓
Producer giảm tốc, chờ có giới hạn hoặc bị từ chối
                 ↓
Client nhận trạng thái rõ ràng và chính sách gửi lại
```

Các lựa chọn khi không còn khả năng nhận thêm:

| Lựa chọn | Phù hợp khi | Điều kiện cần làm rõ |
| --- | --- | --- |
| Từ chối sớm | Nguồn có thể gửi lại | Có phản hồi quá tải và không báo đã nhận |
| Chờ có giới hạn | Request còn ngân sách thời gian | Có timeout và giới hạn số request đang chờ |
| Ghi vào outbox/kho bền khác | Đã cam kết tiếp nhận cần giữ lại | Kho đó cũng có quota, giám sát và quy tắc bàn giao |
| Gộp cập nhật | Chỉ trạng thái mới nhất có ý nghĩa | Không làm mất sự kiện bắt buộc xử lý từng lần |
| Bỏ mẫu hoặc loại tải ưu tiên thấp | Hợp đồng cho phép mất một phần | Có chính sách và số đo dữ liệu bị loại |

Một phản hồi thành công phải phù hợp với trách nhiệm đã nhận. Không trả “đã xếp hàng” rồi âm thầm bỏ công việc khi executor hoặc `XADD` lỗi. Nếu response ghi Redis bị mất, kết quả có thể chưa biết; cần định danh công việc ổn định và cơ chế chống xử lý trùng khi producer gửi lại.

Outbox giúp giữ trách nhiệm ở nguồn, nhưng không xóa bài toán dung lượng. Khi Redis bị chặn, outbox sẽ tích tụ; cần dự báo thời gian đầy cho cả nguồn này.

## 6. Dùng nhiều ngưỡng để tránh đóng mở liên tục

Chờ tới khi Redis chạm `maxmemory` mới giảm tải thường là quá muộn. Cần chừa thời gian cho số đo cập nhật, tín hiệu truyền về producer và các request đã bay đi.

Ví dụ các ngưỡng backlog theo partition:

| Mốc minh họa | Hành vi |
| --- | --- |
| Dưới 400.000 việc | Nhận theo ngân sách bình thường |
| Từ 600.000 việc | Giảm tốc độ nhận, ưu tiên việc quan trọng |
| Từ 800.000 việc | Dừng nhận mới cho partition hoặc chuyển theo hợp đồng |
| Sau khi đã giảm tải, xuống dưới 400.000 | Mở dần ngân sách nhận |

Khoảng cách giữa ngưỡng đóng và ngưỡng mở gọi là hysteresis. Nó giúp tránh bật/tắt admission liên tục khi số đo dao động sát một ngưỡng.

Các con số trên chỉ minh họa. Ngưỡng thực cần dựa trên kích thước thông điệp, năng lực xử lý, thời hạn, tốc độ tăng backlog và ngân sách bộ nhớ. Có thể phải giảm nhận vì tuổi công việc vượt SLO ngay cả khi vẫn còn nhiều RAM.

Admission theo số đo lấy mẫu có độ trễ và có thể vượt ngưỡng trong thời gian ngắn. Nếu cần một giới hạn cứng cho một tài nguyên cụ thể, phải có kiểm tra nguyên tử tại điểm cấp quyền sử dụng tài nguyên đó, thay vì chỉ đọc dashboard rồi quyết định độc lập ở từng producer.

## 7. Ví dụ giới hạn nguyên tử số entry được giữ trong một Stream

Ví dụ sau kiểm tra số entry trước `XADD`. Khi đã đạt giới hạn, nó từ chối entry mới; nó không trim entry cũ để lấy chỗ.

```lua
-- KEYS[1]: jobs:{invoice:p07}:ready
-- ARGV[1]: giới hạn entry do backend cấu hình, ví dụ 100000
-- ARGV[2]: giới hạn byte của envelope, ví dụ 16384
-- ARGV[3]: envelope đã mã hóa

local maxEntries = tonumber(ARGV[1])
local maxPayloadBytes = tonumber(ARGV[2])
local envelope = ARGV[3]

if not maxEntries or maxEntries < 1
   or maxEntries ~= math.floor(maxEntries) then
    return redis.error_reply('INVALID_ENTRY_LIMIT')
end
if not maxPayloadBytes or maxPayloadBytes < 1
   or maxPayloadBytes ~= math.floor(maxPayloadBytes) then
    return redis.error_reply('INVALID_PAYLOAD_LIMIT')
end
if not envelope then
    return redis.error_reply('MISSING_ENVELOPE')
end
if #envelope > maxPayloadBytes then
    return {0, 'PAYLOAD_TOO_LARGE'}
end

local retained = redis.call('XLEN', KEYS[1])
if retained >= maxEntries then
    return {0, 'ENTRY_LIMIT_REACHED'}
end

local entryId = redis.call('XADD', KEYS[1], '*', 'envelope', envelope)
return {1, entryId}
```

Kiểm tra và thêm entry nằm trong cùng Lua script nên hai producer không cùng vượt qua kiểm tra trên một chiều dài cũ. Tính chất này chỉ bảo vệ giới hạn khi mọi đường ghi vào Stream tuân theo cùng cổng nhận; một `XADD` trực tiếp ở đường khác có thể phá hợp đồng.

Giới hạn của ví dụ cần được hiểu đúng:

- Nó giới hạn **entry đang giữ**, gồm cả entry đã ACK nhưng chưa được dọn.
- Nó không đo trực tiếp công việc chưa hoàn tất hoặc mọi bộ nhớ liên quan.
- Giới hạn byte chỉ áp dụng cho chuỗi envelope, chưa gồm overhead Redis, PEL và buffer.
- Nó chưa có chống ghi lặp theo `jobId` khi producer retry sau khi mất response.
- `XADD` vẫn có thể lỗi vì hết bộ nhớ hoặc lỗi vận hành; ứng dụng phải xử lý lỗi đó.

Muốn giới hạn số công việc nghiệp vụ chưa hoàn tất, cần một sổ quota được tăng khi chấp nhận và giảm đúng một lần khi hoàn tất hoặc bàn giao trách nhiệm cuối theo hợp đồng. Sổ đó phải chịu được duplicate, crash và nhiều group. Một biến đếm tăng/giảm tùy ý rất dễ bị lệch rồi làm admission sai.

Theo partition, các khóa quota và Stream có thể dùng cùng hash tag để cập nhật cùng slot. Một quota toàn cục xuyên nhiều slot đòi hỏi cơ chế phối hợp riêng hoặc phân ngân sách trước cho các partition; không tự có tính nguyên tử từ nhiều Lua script độc lập.

## 8. Giới hạn phía consumer: không kéo hết việc vào JVM

Một consumer có thể gọi `XREADGROUP COUNT 10000` liên tục, đẩy tất cả thông điệp vào executor rồi nghĩ rằng Redis lag đã giảm. Thực tế pending và heap JVM có thể tăng mạnh trong khi số công việc hoàn tất không đổi.

Cần giới hạn đồng thời:

1. Số tác vụ đang thực thi.
2. Số tác vụ chờ trong tiến trình.
3. Số entry đã nhận nhưng chưa giải quyết trách nhiệm ACK.
4. Số byte dữ liệu được giữ, đặc biệt khi kích thước payload biến động.

Một executor Java có hàng đợi hữu hạn:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor workers = new ThreadPoolExecutor(
    16,
    16,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(48),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Ví dụ có tối đa 16 tác vụ trong các luồng worker và 48 tác vụ chờ trong queue của executor. Nó không tự giới hạn thông điệp đang được reader giữ, công việc claim ở luồng khác hay bộ đệm của client Redis.

Reader nên dự trữ slot xử lý trước khi đọc và đặt `COUNT` không vượt số slot đã dự trữ. Nếu Redis trả ít entry hơn, trả lại slot thừa; nếu đọc lỗi, giải phóng phần đã dự trữ chưa được dùng. Mỗi entry chỉ trả lại slot sau khi tác vụ đã kết thúc xử lý hoặc đã được bàn giao an toàn theo giao thức.

```text
còn slot → dự trữ một số slot nhỏ → XREADGROUP COUNT theo số đã dự trữ
        → giao tác vụ → xử lý/ghi kết quả/bàn giao → trả slot
hết slot → tạm dừng đọc mới, không quay vòng bận
```

Nếu executor từ chối một entry đã được giao vào PEL, không ACK như thể đã hoàn tất. Cần giữ đường phục hồi pending và tránh tiếp tục đọc thêm trong khi tiến trình không còn chỗ. Những tình huống này vẫn cần kiểm thử dù đã có semaphore, vì shutdown hoặc lỗi điều phối có thể xảy ra.

ACK sớm ngay khi đưa vào queue JVM làm mất khả năng phục hồi nếu JVM chết trước khi xử lý. ACK muộn tới sau điểm hoàn tất/bàn giao phù hợp giữ được trách nhiệm phục hồi, nhưng vẫn cần idempotency cho trường hợp tác dụng phụ đã thành công rồi worker chết trước ACK.

`BLOCK` trên lệnh đọc chỉ giảm poll khi không có công việc mới. Nó không tự giới hạn producer, executor hoặc tổng số entry đang chờ xử lý.

## 9. Retention và backlog là hai chính sách khác nhau

Retention quyết định entry được giữ bao lâu hoặc bao nhiêu. Backlog quyết định công việc nào còn trách nhiệm xử lý. Hai tập dữ liệu này không trùng hoàn toàn.

Ví dụ cấu hình cắt theo số lượng:

```redis
XADD events:{telemetry:p07}:raw MAXLEN ~ 100000 * device d-18 value 42
```

Đây là một lựa chọn cho luồng được phép chỉ giữ lịch sử gần nhất. Khi thêm entry mới, Redis có thể loại entry cũ theo ngưỡng. Nó không có nghĩa “đợi consumer xử lý xong rồi mới nhận entry mới”.

`~` là trimming gần đúng nhằm giảm chi phí và có thể giữ quá ngưỡng. `=` cắt chính xác hơn về số entry nhưng vẫn là xóa lịch sử, không phải từ chối công việc mới. Cơ chế được mô tả trong [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

Trong các hành vi mặc định phổ biến, trimming có thể xóa payload của entry còn được group cần tới. PEL có thể còn tham chiếu tới entry mà nội dung đã bị xóa. Vì vậy, không coi một entry còn trong pending là bảo đảm payload vẫn tồn tại.

Ở Redis 8.2 trở lên, các tùy chọn xử lý tham chiếu như `KEEPREF`, `DELREF` và `ACKED` cho phép kiểm soát vòng đời chi tiết hơn. `ACKED` chỉ xóa entry đã được tất cả group liên quan đọc và xác nhận; một group chậm có thể khiến dữ liệu được giữ vượt mục tiêu số lượng. Không dùng tùy chọn này trên phiên bản chưa hỗ trợ. Xem [các thay đổi Streams trong Redis 8.2](https://redis.io/docs/latest/develop/whats-new/8-2/).

Điều đó dẫn tới một ràng buộc căn bản: khi nguồn gửi vô hạn nhanh hơn khả năng xử lý, không thể đồng thời nhận mọi việc, giữ mọi việc chưa hoàn tất và dùng bộ nhớ hữu hạn mãi mãi. Hệ thống phải giảm nhận, chuyển trách nhiệm lưu trữ hoặc chấp nhận mất dữ liệu theo hợp đồng rõ ràng.

Với nhiều group, cần xác định nhóm nào có quyền giữ retention. Một group thử nghiệm bị bỏ quên không nên làm lịch sử sản xuất bị giữ vô hạn ngoài chủ đích. Việc loại bỏ group hoặc giảm retention là quyết định thay đổi trách nhiệm replay, không chỉ là dọn RAM.

## 10. `maxmemory` và eviction không phải admission nghiệp vụ

Một cấu hình minh họa cho instance dành riêng cho hàng đợi:

```text
maxmemory 2gb
maxmemory-policy noeviction
```

Đây là đoạn cấu hình để thảo luận, không phải lệnh nên tự áp dụng vào hệ thống đang chạy. Dung lượng phải được tính từ tài nguyên và tải thực tế.

Với `noeviction`, Redis không giải phóng chỗ bằng cách chọn khóa để eviction; các lệnh cần thêm dữ liệu có thể bị từ chối khi vượt giới hạn, trong khi lệnh chỉ đọc vẫn có thể hoạt động. Với chính sách `allkeys-*`, cả khóa Stream có thể là ứng viên bị loại, kéo theo mất một khối dữ liệu lớn. Xem [chính sách eviction](https://redis.io/docs/latest/develop/reference/eviction/).

`noeviction` không có nghĩa producer có thể ghi vô hạn hoặc dữ liệu không bao giờ mất. Nó chuyển tình huống thiếu chỗ thành lỗi cần được xử lý. Nó cũng không thay thế replication, persistence và phục hồi sau sự cố.

Không dùng TTL trên cả Stream như cách giữ hàng đợi quan trọng trong dung lượng. Khi khóa hết hạn, toàn bộ Stream và trạng thái gắn với nó có thể biến mất, kể cả công việc chưa xử lý. TTL phù hợp với dữ liệu có hợp đồng hết hiệu lực, không phải một chính sách tự động giữ an toàn công việc.

Nên đánh giá việc tách instance cho cache và xử lý thông điệp khi chúng có chính sách mất dữ liệu khác nhau. Các logical database bằng `SELECT` không tạo ngân sách RAM hay chính sách eviction độc lập trong cùng tiến trình.

Khi đầy bộ nhớ, không giả định chỉ producer chịu lỗi. Những đường xử lý còn cần ghi trạng thái, ghi retry hoặc ghi dead cũng có thể bị ảnh hưởng. Cần chừa ngân sách cho các chuyển trạng thái phục hồi; không giải quyết tắc nghẽn bằng cách ACK công việc chưa được xử lý hoặc bàn giao an toàn.

## 11. Tính bộ nhớ ở nhiều lớp

Một mô hình dung lượng sơ bộ:

```text
bộ nhớ dữ liệu ≈ payload được giữ trong Streams
               + cấu trúc nội bộ và tên khóa
               + metadata của các consumer group và PEL
               + dữ liệu retry, dead, idempotency, quota

bộ nhớ cần dự phòng thêm ≈ buffer client và replication
                         + chi phí allocator/fragmentation
                         + nhu cầu persistence và các tiến trình liên quan
```

Các thành phần không nhất thiết là những field độc lập có thể cộng trực tiếp từ `INFO`; cần tránh cộng hai lần. Mô hình dùng để liệt kê nguồn tiêu thụ và tổ chức phép đo.

`MEMORY USAGE` giúp ước lượng bộ nhớ của một khóa, gồm overhead liên quan, nhưng có cơ chế lấy mẫu với cấu trúc lồng nhau. Không chạy phép đo toàn bộ cực tốn kém liên tục trên khóa rất lớn. Xem [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/).

```redis
MEMORY USAGE jobs:{invoice:p07}:ready
INFO memory
INFO stats
INFO clients
```

Có thể đo mức tăng bộ nhớ khi thêm một lô dữ liệu đại diện, rồi lặp lại với số group, tỷ lệ pending và phân bố payload tương ứng. Một phép đo khi mọi entry đều đã ACK không đại diện cho sự cố mà pending tăng mạnh.

Đừng lấy dung lượng payload trung bình nhân số entry rồi coi đó là dung lượng RAM cần mua. Cần đo cả phân vị kích thước lớn, độ nén/encoding thực tế, metadata và biên an toàn. Đưa payload lớn sang kho phù hợp rồi chỉ giữ tham chiếu có thể giảm RAM, nhưng kho payload phải còn dữ liệu tới khi mọi người đọc cần nó đã xong.

### 11.1. Phân biệt bộ nhớ logic và tài nguyên tiến trình

`used_memory` phản ánh bộ nhớ do Redis cấp phát theo số đo của nó; `used_memory_rss` phản ánh RAM cư trú của tiến trình. `mem_not_counted_for_evict` cho biết phần bộ nhớ không dùng trong phép so sánh eviction tương ứng. Các field này và những field bộ nhớ khác được mô tả trong [INFO](https://redis.io/docs/latest/commands/info/).

Vì vậy `maxmemory` không phải một trần tuyệt đối của RSS hay toàn bộ bộ nhớ hệ điều hành/container. Cần chừa chỗ cho hoạt động nền và kiểm tra giới hạn triển khai, nếu không tiến trình vẫn có thể bị hệ điều hành kết thúc trước khi cơ chế kiểm soát ở ứng dụng hoạt động như dự kiến.

## 12. Buffer và kết nối cũng có thể trở thành backlog

Một producer dùng pipeline khổng lồ có thể chuyển backlog từ danh sách công việc sang buffer lệnh. Một client đọc kết quả chậm có thể khiến Redis giữ output buffer. Pub/Sub không có lịch sử pending như Streams, nhưng subscriber chậm vẫn có thể tạo áp lực buffer và bị ngắt kết nối khi vượt chính sách.

Cần giới hạn kích thước batch, số request đang bay, độ lớn response và hàng chờ phía client. Những giới hạn buffer, kết nối và cơ chế quản lý client được mô tả tại [Redis client handling](https://redis.io/docs/latest/develop/reference/clients/).

Một kết nối đang `BLOCK` để đọc Stream cũng là tài nguyên cần quản lý. Không tạo vô hạn reader chỉ vì lệnh chờ không tiêu thụ CPU liên tục. Số kết nối, pool, luồng ứng dụng và khả năng xử lý kết quả vẫn có giới hạn.

Giảm `COUNT` quá thấp có thể làm tăng overhead và giảm throughput; tăng quá cao làm mỗi response lớn và tăng prefetch. Cần tìm điểm phù hợp bằng phép đo thay vì coi `COUNT` là số worker hoặc một giới hạn toàn cục.

## 13. Tăng worker chỉ giúp khi có năng lực thật sự ở phía sau

Giả sử mỗi worker dành nhiều thời gian đợi API đối tác. Thêm worker có thể tăng throughput nếu còn ngân sách kết nối và đối tác còn năng lực. Nhưng khi đối tác đã giới hạn tốc độ, thêm worker chỉ tăng timeout, retry và pending.

Một vòng phản hồi xấu thường là:

```text
Đối tác chậm → worker lâu hoàn tất → backlog tăng
     → tăng mạnh số worker → đối tác quá tải hơn
     → timeout và retry tăng → backlog tăng nhanh hơn
```

Autoscaling nên nhìn vào cả thời gian hoàn tất, tỷ lệ lỗi, độ trễ đối tác, mức song song và ngân sách tài nguyên. Mục tiêu là tăng `μ` có ích, không chỉ tăng số lần thử hoặc số entry đã đọc.

Partitioning cũng không tự giải quyết mọi điểm nóng. Một partition bị một khách hàng lớn chiếm dụng có thể đầy trong khi partition khác còn trống. Cần quan sát và có quota theo khách hàng hoặc loại công việc; nếu có yêu cầu thứ tự, việc chia thêm partition phải giữ đúng hợp đồng thứ tự đó.

## 14. Quy trình ứng phó khi tồn đọng tăng nhanh

Một phản ứng vận hành có thứ tự:

1. **Xác nhận vùng đang tích tụ:** chưa giao, pending, retry, JVM hay kho nguồn.
2. **Giảm nhận trước khi hết chỗ:** áp quota, tạm dừng tải ưu tiên thấp hoặc trả quá tải theo hợp đồng.
3. **Kiểm tra năng lực hoàn tất:** lỗi đối tác, worker chết, khóa tranh chấp, GC, kết nối hoặc một loại payload chậm.
4. **Chừa đường phục hồi:** bảo đảm còn tài nguyên ghi kết quả, ACK/bàn giao và quan sát hệ thống.
5. **Tăng năng lực có giới hạn:** mở dần, theo dõi tỷ lệ hoàn tất và tải xuống hệ phụ thuộc.
6. **Dọn theo retention đã thống nhất:** không trim công việc cần xử lý chỉ để dashboard bộ nhớ đẹp hơn.
7. **Mở nhận trở lại từng bước:** theo dõi tốc độ rút backlog và tuổi công việc, dùng ngưỡng mở thấp hơn ngưỡng đóng.

Không dùng `FLUSHDB`, xóa cả Stream hoặc ACK hàng loạt như cách xử lý mặc định. Những thao tác đó thay đổi trách nhiệm nghiệp vụ, có thể biến lỗi quá tải thành mất dữ liệu đã cam kết.

Nếu cần bỏ công việc đã quá hạn, phải có định nghĩa hết hạn và lưu vết cần thiết. Một công việc được loại vì deadline là một kết quả theo hợp đồng; một công việc biến mất vì eviction không được coi là đã xử lý thành công.

## 15. Thực hành: tạo quá tải có kiểm soát

Trong môi trường thử nghiệm, dùng payload có phân bố kích thước xác định, một Stream, một group và worker có tốc độ giới hạn. Các số dưới đây là tham số bài tập, không phải cấu hình khuyến nghị cho sản xuất.

| Giai đoạn | Tốc độ vào | Năng lực hoàn tất | Điều cần quan sát |
| --- | --- | --- | --- |
| Ổn định | 800/giây | 1.000/giây | Backlog thấp, độ trễ ổn định |
| Quá tải | 1.300/giây | 1.000/giây | Tăng khoảng 300 việc/giây |
| Giảm nhận | 600/giây | 1.000/giây | Backlog rút khoảng 400 việc/giây |
| Đối tác chậm | 600/giây | Giảm còn 300/giây | Chính sách cần phản ứng với năng lực mới |

Thực hiện thêm các trường hợp:

- Giữ payload chưa đổi nhưng thêm group chậm để thấy retention và metadata tăng.
- Đọc nhanh vào executor chậm để thấy lag giảm nhưng pending/heap tăng.
- Áp admission theo chiều dài Stream, xác nhận producer nhận kết quả từ chối khi đạt giới hạn.
- ACK xong nhưng chưa trim, xác nhận `XLEN` không tự về 0.
- Thử retention ngắn trên dữ liệu thử và kiểm tra entry pending có thể mất payload.
- Giảm dung lượng thử nghiệm để kiểm tra đường xử lý lỗi ghi, không chỉ đường thành công.
- Dừng consumer rồi mở lại, đo thời gian rút backlog khi producer vẫn hoạt động.
- Cho producer retry sau response không xác định, kiểm tra cơ chế nhận diện công việc trùng.

Ghi cả tốc độ chấp nhận, tốc độ hoàn tất nghiệp vụ, số lượng theo từng trạng thái, tuổi công việc, bộ nhớ Redis và heap JVM. Một hệ thống xử lý hết dữ liệu sau khi bài thử kết thúc vẫn có thể đã vi phạm SLO hoặc làm mất trách nhiệm phục hồi trong thời gian quá tải.

## 16. Câu hỏi tự kiểm tra

1. Vì sao hàng đợi không thể hấp thụ mãi lưu lượng vào lớn hơn năng lực hoàn tất?
2. Một group có lag bằng 0 nhưng pending rất lớn cho biết điều gì?
3. Vì sao ACK không tự làm `XLEN` giảm?
4. Với backlog 300.000, tốc độ nhận 1.000/giây và hoàn tất 1.500/giây, cần khoảng bao lâu để xóa backlog nếu tốc độ giữ nguyên?
5. `MAXLEN ~ 100000` khác một cổng từ chối ghi khi đạt 100.000 entry như thế nào?
6. Vì sao chọn `noeviction` vẫn cần xử lý lỗi ghi và admission từ trước?
7. Tại sao queue JVM hữu hạn chưa đủ nếu reader vẫn đọc Redis không giới hạn?
8. Trước khi giảm retention hoặc bỏ một group chậm, cần xác định lại trách nhiệm gì?

Một hệ thống có backpressure cần biết lượng việc đã nhận, thời gian còn lại, nơi đang giữ trách nhiệm và cách từ chối khi không còn năng lực. Khi các giới hạn đó được nối từ worker về producer, Redis mới đóng vai trò một phần của hệ thống có kiểm soát thay vì một vùng đệm tăng mãi tới lúc hết RAM.