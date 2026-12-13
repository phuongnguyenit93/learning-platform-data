# Lỗi một phần, thử lại và tính lũy đẳng của thao tác theo lô

Một dịch vụ học tập gửi 500 sự kiện hoàn thành bài học trong một lô. Server đã ghi thành công 300 sự kiện, sau đó kết nối bị ngắt. Client chỉ nhận một lỗi timeout. Lúc này nên gửi lại 500 sự kiện, chỉ gửi 200 sự kiện còn lại, hay dừng toàn bộ? Nếu thử lại không đúng cách, hệ thống có thể **cộng tiến độ hai lần**, **bỏ sót sự kiện** hoặc **ghi cùng một hành động nhiều lần**.

Đây là vấn đề của **lỗi một phần** (*partial failure*) và **thử lại** (*retry*) trong xử lý theo lô. Một lời gọi API có thể thất bại ở phía client nhưng đã tạo tác động ở phía server; một lô có thể chứa cả bản ghi thành công, thất bại tạm thời và dữ liệu sai vĩnh viễn. Vì vậy, tối ưu số lần gọi mà không thiết kế kết quả từng item và tính lũy đẳng là chưa đủ.

Trong **Data Oriented Programming (DOP)**, cần biểu diễn **hợp đồng dữ liệu, trạng thái xử lý, định danh sự kiện và kết quả** một cách tường minh; giảm các mutation không có chủ sở hữu; tách thao tác biến đổi khỏi cách lưu trữ; rồi mới dùng batch, SoA, ECS hoặc các tối ưu theo bộ nhớ. Bài thuộc chương **Xử lý theo lô**, tập trung xây một pipeline đúng khi xảy ra lỗi, thay vì chỉ chạy nhanh trên đường thành công.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi toàn lô, lỗi một phần và **lỗi phản hồi không rõ trạng thái commit**.
2. Giải thích **at-most-once**, **at-least-once**, **exactly-once effect** và giới hạn của lời hứa “exactly once”.
3. Định nghĩa tính **lũy đẳng** (*idempotency*) cho một thao tác và nhận diện phép cộng/append không tự lũy đẳng.
4. Thiết kế **idempotency key ổn định theo sự kiện/item** và chính sách phát hiện một key được dùng với payload khác.
5. Biểu diễn kết quả **theo từng item**, gắn với ID chứ không dựa vào thứ tự response.
6. Phân loại lỗi **có thể thử lại**, **không nên thử lại**, và **chưa biết**.
7. Cài đặt Java 17 mô phỏng lỗi sau khi commit một phần và chứng minh retry không cộng trùng.
8. Thiết kế ranh giới transaction/dedup cho database và biết khi nào cần **transactional outbox**.
9. Bảo toàn ordering, consistency và memory/queue bounds khi retry hàng loạt.
10. Xây danh sách test fault injection và benchmark cả đường lỗi, không chỉ happy path.

## 2. Tách ba khái niệm: nhận, xử lý, xác nhận

Một item đi qua các bước logic:

```text
Client tạo event có eventId ổn định
                  |
                  v
             Gửi request
                  |
                  v
        Server nhận và validate
                  |
                  v
     Commit thay đổi vào nguồn dữ liệu
                  |
                  v
       Tạo / gửi acknowledgment
                  |
                  v
       Client ghi nhận trạng thái
```

Các bước này **không phải một hành động nguyên tử xuyên network**. Kết nối có thể đứt giữa bất kỳ hai bước nào:

- Mất request trước khi server nhận: không có tác động.
- Request tới server, validation từ chối: không có tác động nghiệp vụ.
- Server commit rồi mất phản hồi: tác động **đã xảy ra**, client vẫn thấy lỗi.
- Server commit vài item trong lô rồi thất bại: **thành công một phần**.
- Client nhận phản hồi nhưng crash trước khi lưu checkpoint: sau khởi động lại có thể gửi lại item đã commit.

Vì vậy **timeout không chứng minh rằng server chưa xử lý**. Một lỗi network có thể là thông tin về **khả năng quan sát**, không phải trạng thái commit thực tế.

### 2.1. Phân biệt kết quả của item và request

Giả sử một lô:

```text
Batch request:
  [E101, E102, E103, E104]
```

Có thể có trạng thái:

| Item | Trạng thái thực tế ở server | Client biết chắc? |
| --- | --- | --- |
| E101 | Đã commit | Có, nếu có xác nhận đáng tin |
| E102 | Đã commit | Có, nếu có xác nhận đáng tin |
| E103 | Chưa commit | Có, nếu server trả kết quả xác định |
| E104 | Không rõ | Không, nếu mất kết nối giữa chừng |

Một phản hồi HTTP lỗi chung **không đủ** để suy ra chính xác trạng thái từng item. Cần dựa trên hợp đồng của API: all-or-nothing, partial success, hoặc trạng thái bất định.

## 3. Những kiểu kết quả của một batch

Có ba kiểu phổ biến.

### 3.1. All-or-nothing

**Cả lô hoặc được commit hoặc rollback**, dưới cùng một transaction có thẩm quyền.

```text
Batch [A, B, C]
  Validate B lỗi
       |
       v
Rollback A, B, C
```

Kiểu này dễ đối soát hơn nhưng có chi phí transaction, giới hạn dữ liệu và vấn đề một item lỗi chặn toàn lô. “Gửi một request” **không tự động** tạo tính nguyên tử; backend phải bảo đảm bằng cơ chế transaction hoặc tương đương.

### 3.2. Partial success có kết quả từng item

```text
Batch [A, B, C, D]
  A -> APPLIED
  B -> PERMANENT_REJECTION
  C -> RETRYABLE_FAILURE
  D -> ALREADY_APPLIED
```

Caller chỉ retry phần có thể retry; item bị từ chối vĩnh viễn phải được ghi nhận hoặc chuyển luồng xử lý lỗi. Kết quả phải được gắn với **ID duy nhất của từng item**. Không dựa vào giả định “response thứ hai ứng với request thứ hai” trừ khi contract API cam kết điều đó.

### 3.3. Trạng thái không rõ do mất acknowledgment

```text
Client -> gửi [A,B,C,D] -> server
Server -> commit A,B, sau đó lỗi đường truyền
Client <- timeout, không có danh sách kết quả
```

Client **không biết** item nào đã commit. Gửi lại bằng **cùng event ID/idempotency key** có thể an toàn **nếu backend có cơ chế dedup gắn với commit**. Nếu backend không hỗ trợ, không có cách nào suy ra hoàn toàn chắc chắn chỉ từ timeout; có thể cần API đối soát/checkpoint hoặc con người xử lý ngoại lệ.

## 4. Tính lũy đẳng là gì?

Một phép biến đổi trạng thái \(f\) là **lũy đẳng** nếu áp dụng cùng phép biến đổi nhiều lần cho kết quả giống áp dụng một lần:

\[
f(f(x))=f(x)
\]

Ví dụ:

```text
set status = "COMPLETED":
  gọi lần 1 -> COMPLETED
  gọi lần 2 -> COMPLETED

increase completedCount by 1:
  gọi lần 1 -> +1
  gọi lần 2 -> +2
```

Phép **gán cùng giá trị** thường lũy đẳng về **giá trị trạng thái đích**, nhưng không tự bảo đảm cả thao tác lũy đẳng nếu mỗi lần gọi còn phát email, ghi audit trùng, tăng version hoặc kích hoạt side effect khác.

Phép **cộng thêm**, **trừ tiền**, **append sự kiện**, **gửi thông báo** thường không lũy đẳng nếu thực hiện lặp lại không kiểm soát.

### 4.1. Lũy đẳng của phép toán khác lũy đẳng theo yêu cầu

Có hai cách đạt hiệu quả:

**Phép toán vốn lũy đẳng:**

```text
SET progress = 100
SET active = false
SET membership contains learnerId
```

Chú ý: `SET progress = 100` có thể làm mất cập nhật mới hơn (ví dụ progress đã lên 120). Muốn đúng phải xét **version**, quyền ghi và thứ tự nghiệp vụ; tính lũy đẳng không đồng nghĩa tính đúng đắn trong mọi tình huống.

**Thao tác không lũy đẳng, nhưng được bảo vệ bằng khóa sự kiện:**

```text
Event E101: INCREMENT progress by 3
  chưa thấy E101 -> cộng 3 và lưu E101 đã commit
  đã thấy E101  -> không cộng nữa
```

Cách thứ hai thường được gọi là **idempotent processing**, **idempotent effect** hoặc **deduplication**: cùng event được phát lại vẫn chỉ tạo tác động nghiệp vụ một lần.

### 4.2. Ví dụ với một bảng tiến độ

Ban đầu:

```text
(learner=7, course=9) -> completedUnits = 12
```

Nhận sự kiện `evt-4242` với `delta=3`:

```text
Lần đầu:    12 -> 15, lưu receipt evt-4242
Retry 1:    15 -> 15, nhận diện evt-4242
Retry 2:    15 -> 15, nhận diện evt-4242
```

Kết quả sau nhiều lần gửi vẫn là **15**, với điều kiện **ghi receipt và cập nhật tiến độ cùng một transaction** hoặc một cơ chế nguyên tử tương đương.

Nếu chỉ ghi receipt sau khi đã cộng nhưng crash trước khi lưu receipt, lần thử lại vẫn có thể cộng thêm một lần.

## 5. Idempotency key phải ổn định theo cùng hành động

Một khóa lũy đẳng nên đại diện cho **một hành động logic duy nhất**, chứ không phải một lần thử HTTP.

Ví dụ:

```text
Business event: completion of lesson attempt 9876
eventId = "completion-9876"

Attempt 1: POST eventId=completion-9876
Attempt 2: POST eventId=completion-9876
Attempt 3: POST eventId=completion-9876
```

Nếu mỗi lần retry tạo UUID mới:

```text
Attempt 1: eventId=random-A
Attempt 2: eventId=random-B
```

backend có thể xem đây là **hai hành động hợp lệ**, nên dedup theo event ID không còn giúp ngăn tác động trùng.

### 5.1. Ba loại ID không nên nhầm

| Định danh | Đại diện cho | Có thay đổi qua retry? |
| --- | --- | --- |
| **Business event ID** | Một hành động logic, một item | **Không** |
| **Batch/request ID** | Một nhóm item trong một lần gửi | Có thể giữ hoặc thay theo contract |
| **Attempt ID** | Một lần thử gửi cụ thể | Thường có |

Idempotency key cấp **batch** chỉ an toàn khi server định nghĩa rõ cùng key phải đi cùng **cùng tập item và cùng payload**. Nếu retry một **tập con** dưới cùng batch key, server có thể coi request mới là bản sao của request cũ và bỏ qua cả các item còn thiếu.

Đối với partial failure, **idempotency key theo item** thường dễ đối soát hơn, còn batch ID chủ yếu giúp tracing.

### 5.2. Scope và vòng đời khóa

`evt-123` trong tenant A không nhất thiết là cùng event với `evt-123` của tenant B. Có thể định nghĩa khóa:

```text
dedupKey = (tenantId, sourceSystem, eventId)
```

Phải quy định:

- Phạm vi duy nhất là tenant, service hay toàn hệ.
- Khóa được giữ bao lâu.
- Cùng key với payload khác bị xử lý thế nào.
- Có được tái sử dụng key sau khi dữ liệu hết hạn không.
- Quy tắc lưu trữ và xóa receipt vì tăng trưởng dữ liệu.

**Thời hạn dedup phải bao phủ ít nhất cửa sổ retry/replay đã được công bố**, cộng chính sách replay lịch sử nếu tồn tại. Nếu receipt hết hạn trước khi một event cũ bị replay, backend có thể áp dụng nó lần nữa.

### 5.3. Cùng key nhưng payload khác

Giả sử đã nhận:

```text
eventId=E20, learner=7, course=9, delta=3
```

Lần sau:

```text
eventId=E20, learner=7, course=9, delta=30
```

Không thể lặng lẽ coi payload thứ hai là retry hợp lệ; cùng ID đang đại diện cho **hai nội dung nghiệp vụ khác nhau**.

Một policy rõ ràng:

- Nếu key đã tồn tại và payload tương đương: trả `ALREADY_APPLIED`.
- Nếu key đã tồn tại nhưng payload khác: trả `KEY_CONFLICT` hoặc lỗi nghiệp vụ có cấu trúc.
- Không cộng lại trong cả hai trường hợp.
- Ghi log/tracing theo cách không lộ dữ liệu nhạy cảm.

Có thể lưu **fingerprint/hash của payload đã chuẩn hóa**, nhưng cần quy định canonicalization, trường nào thuộc payload và quản lý rủi ro va chạm hash phù hợp. Hash không thay thế xác thực quyền.

## 6. Kết quả theo item là một hợp đồng dữ liệu

Một response hữu ích nên chứa định danh để caller đối soát:

```json
{
  "batchId": "batch-91",
  "results": [
    {"eventId": "E101", "status": "APPLIED"},
    {"eventId": "E102", "status": "ALREADY_APPLIED"},
    {"eventId": "E103", "status": "RETRYABLE_FAILURE"},
    {"eventId": "E104", "status": "PERMANENT_REJECTION"}
  ]
}
```

Một số trạng thái gợi ý:

| Trạng thái | Nghĩa | Hành động thường gặp |
| --- | --- | --- |
| `APPLIED` | Đã commit tác động | Không retry item này |
| `ALREADY_APPLIED` | Đã có receipt tương đương | Coi như đã đạt mục tiêu |
| `RETRYABLE_FAILURE` | Có thông tin cho phép thử lại | Retry cùng event ID và payload |
| `PERMANENT_REJECTION` | Lỗi không thể tự phục hồi bằng gửi lại y nguyên | Sửa dữ liệu/ghi nhận lỗi |
| `KEY_CONFLICT` | Cùng ID, khác payload | Dừng và điều tra |
| `UNKNOWN` | Không có xác nhận đủ tin cậy | Đối soát hoặc retry an toàn bằng dedup |

Tên trạng thái không phải chuẩn phổ quát; API phải định nghĩa chính xác semantics, đặc biệt `RETRYABLE_FAILURE` có nghĩa **chưa commit** hay **commit không rõ**.

### 6.1. Vì sao không dùng chỉ số của mảng kết quả?

Nếu backend xử lý song song hoặc sắp xếp lại item, kết quả có thể trả không cùng thứ tự request. Nếu client gán `results[2]` cho `input[2]` mà API không cam kết alignment, nó có thể retry nhầm event.

Trong DOP, **ID là khóa liên kết dữ liệu**, còn index là vị trí nội bộ có thể thay đổi khi partition, sort, compact hoặc xử lý song song.

### 6.2. Client phải biết số lượng kết quả có đầy đủ không

Nếu request gửi 100 item, response có 98 item result, cần làm rõ hai item còn lại là:

- `UNKNOWN`, cần đối soát hoặc retry an toàn;
- không được xử lý vì contract quy định fail-fast;
- lỗi response bị cắt và phải xem cả response không đáng tin.

**Không mặc định item không xuất hiện trong response là thất bại an toàn để gửi lại với ID mới.**

## 7. Phân loại lỗi trước khi thử lại

Một chiến lược đúng cần phân biệt loại lỗi.

| Nhóm | Ví dụ | Có nên retry y nguyên? |
| --- | --- | --- |
| Transient transport | Mất kết nối, timeout, gateway tạm lỗi | Có thể, **cùng key**, vì commit có thể không rõ |
| Throttling | Rate limit, `429` nếu API dùng mã này | Theo hướng dẫn backoff/Retry-After của API |
| Server overload | `503`, một số `5xx` | Có giới hạn, backoff và jitter |
| Validation | Thiếu trường bắt buộc, giá trị sai miền | Không, phải sửa payload |
| Authorization | Không có quyền, token hết hạn | Không retry vô hạn; cần xử lý xác thực/quyền |
| Business conflict | Version cũ, ID khác payload, trạng thái không cho phép | Theo contract: reconcile hoặc sửa logic |
| Permanent missing | Entity không tồn tại theo nguồn có thẩm quyền | Không retry vô hạn nếu không có eventual creation |
| Unknown commit | Không nhận acknowledgment | Retry cùng ID khi backend dedup hoặc hỏi status |

**Mã HTTP không đủ để suy ra trạng thái của từng item**. Một `200` vẫn có thể chứa item-level errors; một `500` không chứng minh chưa commit; `409` có thể nghĩa là đã áp dụng trùng hoặc là xung đột nghiệp vụ khác nhau tùy API.

## 8. Backoff, jitter và giới hạn retry

Retry ngay lập tức có thể gây **retry storm** khi downstream đã quá tải. Một mô hình delay phổ biến:

\[
d_k = \min(d_{\max}, d_0 2^{k})
\]

với `k` là số lần retry đã thực hiện. Có thể cộng **jitter** để các client không đồng bộ gửi lại cùng một lúc.

Ví dụ minh họa:

```text
Initial delay: 100 ms
Max delay:     5 s

Retry 0 -> 100 ms + jitter
Retry 1 -> 200 ms + jitter
Retry 2 -> 400 ms + jitter
Retry 3 -> 800 ms + jitter
...
```

Không nhất thiết dùng đúng công thức này; hãy tuân thủ `Retry-After` và chính sách của API đích.

### 8.1. Cần giới hạn tổng số lần thử và tuổi item

Một policy đầy đủ gồm:

- `maxAttempts`: số lần gửi tối đa.
- `maxElapsedTime`: hạn tổng thời gian cho một item.
- `baseDelay`, `maxDelay`, jitter.
- Phân loại lỗi nào retry được.
- Giới hạn số item/byte trong retry queue.
- Dead-letter hoặc luồng đối soát sau khi hết retry.
- `eventId` được giữ nguyên trong mọi lần thử.

Sau khi hết retry, item không nhất thiết “thất bại vĩnh viễn về nghiệp vụ”; nó có thể là **chưa xác định**. Hệ cần giữ đủ thông tin để đối soát và không được báo thành công nếu thiếu bằng chứng.

### 8.2. Retry subset hay toàn lô?

- Nếu có **kết quả từng item đầy đủ, đáng tin**, retry những item cần retry.
- Nếu **mất toàn bộ acknowledgment**, retry toàn lô **có thể** an toàn nếu backend dedup theo từng item.
- Nếu API chỉ hỗ trợ idempotency cấp batch, phải tuân thủ **cùng batch ID, cùng membership và payload**.
- Nếu backend không dedup, cần endpoint kiểm tra status/đối soát trước khi quyết định, hoặc chấp nhận giới hạn bảo đảm đã công bố.

## 9. Quy tắc nguyên tử: receipt và tác động phải cùng commit

Một bảng dedup chỉ hữu ích khi receipt được cập nhật **cùng ranh giới nguyên tử** với tác động nghiệp vụ.

**Sai:**

```text
1. UPDATE completed_units += 3
2. Crash
3. INSERT receipt(eventId)
```

Sau crash, event đã làm tăng tiến độ nhưng chưa có receipt. Retry sẽ tăng lần thứ hai.

**Cũng sai:**

```text
1. INSERT receipt(eventId)
2. Crash
3. UPDATE completed_units += 3
```

Retry thấy receipt nên bỏ qua, nhưng sự kiện chưa từng làm tăng tiến độ.

**Đúng về nguyên tắc:**

```text
BEGIN TRANSACTION
  kiểm tra/tạo receipt duy nhất
  chỉ nếu receipt mới:
      áp dụng tác động nghiệp vụ
COMMIT cả hai thay đổi
```

Khi transaction rollback, cả receipt và tác động đều rollback. Khi commit, cả hai cùng tồn tại.

### 9.1. Tránh check-then-insert không nguyên tử

Một đoạn logic ngây thơ:

```text
if not exists(eventId):
    updateProgress()
    insertReceipt(eventId)
```

Hai worker có thể cùng thấy `not exists` trước khi một worker insert receipt, rồi **cùng tăng tiến độ**. Cần constraint duy nhất và transaction/atomic update thích hợp, không chỉ một `SELECT` trước.

## 10. PostgreSQL minh họa: transactional dedup

Ví dụ schema tối giản, giả sử mỗi event có ID duy nhất trong toàn hệ:

```sql
CREATE TABLE processed_progress_events (
    event_id      TEXT PRIMARY KEY,
    learner_id    BIGINT NOT NULL,
    course_id     BIGINT NOT NULL,
    delta         BIGINT NOT NULL CHECK (delta > 0),
    payload_hash  TEXT NOT NULL
);

CREATE TABLE course_progress (
    learner_id     BIGINT NOT NULL,
    course_id      BIGINT NOT NULL,
    completed_units BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (learner_id, course_id)
);
```

Một câu lệnh áp dụng sự kiện mới có thể sử dụng `INSERT ... ON CONFLICT DO NOTHING RETURNING` để chỉ tạo tác động khi receipt vừa được chèn:

```sql
BEGIN;

WITH accepted AS (
    INSERT INTO processed_progress_events (
        event_id,
        learner_id,
        course_id,
        delta,
        payload_hash
    )
    VALUES (
        :event_id,
        :learner_id,
        :course_id,
        :delta,
        :payload_hash
    )
    ON CONFLICT (event_id) DO NOTHING
    RETURNING learner_id, course_id, delta
)
INSERT INTO course_progress AS cp (
    learner_id, course_id, completed_units
)
SELECT learner_id, course_id, delta
FROM accepted
ON CONFLICT (learner_id, course_id)
DO UPDATE SET
    completed_units =
        cp.completed_units + EXCLUDED.completed_units;

COMMIT;
```

Với một event ID mới, CTE `accepted` trả một row; bảng tiến độ được cập nhật. Với ID đã tồn tại, `accepted` không trả row; không có lần cộng thứ hai.

**Giới hạn bắt buộc:** câu lệnh trên **chưa phát hiện** trường hợp cùng `event_id` nhưng payload khác; nó chỉ tránh tác động trùng. Một API thực tế phải tra và so sánh fingerprint/giá trị đã lưu để trả `ALREADY_APPLIED` nếu tương đương hoặc `KEY_CONFLICT` nếu khác. Cần làm việc đó trong giao thức transaction đủ an toàn trước cạnh tranh, không gắn nhãn mọi conflict là duplicate hợp lệ.

### 10.1. Atomicity thuộc database, không thuộc batch HTTP

Nếu xử lý từng event trong transaction riêng, một request 100 item có thể thành công 40 transaction rồi lỗi. Đó là **partial success**, dù từng item vẫn nguyên tử.

Nếu muốn cả 100 item **all-or-nothing**, phải đặt cả batch vào một transaction phù hợp và chấp nhận chi phí/giới hạn của transaction lớn. Mỗi lựa chọn phải được phản ánh trong API response.

### 10.2. Constraint nghiệp vụ không tự biến mất

Ví dụ minh họa cho phép cộng `completed_units` không âm. Một hệ học tập thực tế còn có thể cần giới hạn `completed_units <= assigned_units`, kiểm tra quyền, phiên bản bài học hoặc chống ghi tiến độ của một người không tồn tại.

Các ràng buộc đó phải được enforce **trong cùng ranh giới commit** khi cần. Tính lũy đẳng chỉ ngăn lặp tác động của *cùng sự kiện*, không ngăn hai sự kiện khác ID gây tổng sai.

## 11. Java 17: mô phỏng commit một phần và mất acknowledgment

Chương trình này minh họa trường hợp nguy hiểm nhất: lần gửi đầu **đã áp dụng hai item** rồi ném lỗi. Client không nhận được kết quả từng item và thử lại **nguyên batch với event ID cũ**.

Backend giả lập có `InMemoryLedger`:

- `processedById` lưu receipt là **toàn bộ nội dung event đã commit**.
- `totals` chứa số lượt hoàn thành theo `(learnerId,courseId)`.
- `apply` kiểm tra duplicate và payload conflict dưới một lock đơn giản.
- Một item mới được cộng vào tổng một lần; retry cùng event trả `ALREADY_APPLIED`.

**Cảnh báo:** `synchronized` chỉ bảo vệ một tiến trình Java trong ví dụ; dữ liệu mất khi restart, và không mô phỏng durability/transaction database. Cơ chế production phải dựa trên kho có transaction/constraint hoặc một giao thức commit được chứng minh.

Lưu thành `PartialFailureBatchDemo.java` và chạy Java 17 trở lên:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class PartialFailureBatchDemo {
    private PartialFailureBatchDemo() {}

    public record ProgressEvent(
            String eventId,
            long learnerId,
            long courseId,
            int delta
    ) {
        public ProgressEvent {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException(
                        "eventId không được rỗng"
                );
            }
            eventId = eventId.strip();

            if (learnerId <= 0 || courseId <= 0 || delta <= 0) {
                throw new IllegalArgumentException(
                        "learnerId, courseId, delta phải dương"
                );
            }
        }
    }

    public record ProgressKey(long learnerId, long courseId) {}

    public enum Outcome {
        APPLIED,
        ALREADY_APPLIED
    }

    public static final class InMemoryLedger {
        private final Map<String, ProgressEvent> processedById =
                new HashMap<>();

        private final Map<ProgressKey, Long> totals =
                new HashMap<>();

        // Một khóa bảo vệ cả receipt và tác động.
        // Chỉ để minh họa; không bền qua restart.
        public synchronized Outcome apply(ProgressEvent event) {
            ProgressEvent previous =
                    processedById.get(event.eventId());

            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalArgumentException(
                            "KEY_CONFLICT: " + event.eventId()
                    );
                }
                return Outcome.ALREADY_APPLIED;
            }

            ProgressKey key = new ProgressKey(
                    event.learnerId(), event.courseId()
            );

            long next = Math.addExact(
                    totals.getOrDefault(key, 0L),
                    event.delta()
            );

            totals.put(key, next);
            processedById.put(event.eventId(), event);

            return Outcome.APPLIED;
        }

        public synchronized long total(
                long learnerId, long courseId
        ) {
            return totals.getOrDefault(
                    new ProgressKey(learnerId, courseId),
                    0L
            );
        }

        public synchronized int processedCount() {
            return processedById.size();
        }
    }

    public static final class AmbiguousResponse
            extends RuntimeException {
        public AmbiguousResponse(String message) {
            super(message);
        }
    }

    public static final class UnreliableEndpoint {
        private final InMemoryLedger ledger;

        private boolean loseFirstResponseAfterTwo = true;
        private int requestCount;

        public UnreliableEndpoint(InMemoryLedger ledger) {
            this.ledger = ledger;
        }

        public void send(List<ProgressEvent> batch) {
            requestCount++;
            int acceptedInThisCall = 0;

            for (ProgressEvent event : batch) {
                ledger.apply(event);
                acceptedInThisCall++;

                if (loseFirstResponseAfterTwo
                        && acceptedInThisCall == 2) {
                    loseFirstResponseAfterTwo = false;

                    // Đã commit 2 event rồi, nhưng client
                    // chỉ nhận được lỗi kết nối.
                    throw new AmbiguousResponse(
                            "Mất phản hồi sau hai item"
                    );
                }
            }
        }

        public int requestCount() {
            return requestCount;
        }
    }

    public static void main(String[] args) {
        InMemoryLedger ledger = new InMemoryLedger();
        UnreliableEndpoint endpoint =
                new UnreliableEndpoint(ledger);

        List<ProgressEvent> batch = List.of(
                new ProgressEvent("evt-1001", 101, 201, 3),
                new ProgressEvent("evt-1002", 101, 201, 2),
                new ProgressEvent("evt-1003", 102, 201, 4),
                new ProgressEvent("evt-1004", 101, 201, 1)
        );

        boolean acknowledged = false;
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                endpoint.send(batch);
                acknowledged = true;
                break;
            } catch (AmbiguousResponse ex) {
                // Demo retry ngay cho kết quả xác định.
                // Production cần backoff, jitter,
                // deadline và retry budget.
                if (attempt == 3) {
                    throw ex;
                }
            }
        }

        if (!acknowledged) {
            throw new AssertionError("Chưa được xác nhận");
        }

        // Giả sử client vô tình gửi lại lần nữa.
        endpoint.send(batch);

        if (ledger.processedCount() != 4
                || ledger.total(101, 201) != 6L
                || ledger.total(102, 201) != 4L) {
            throw new AssertionError(
                    "Một event bị mất hoặc bị cộng trùng"
            );
        }

        boolean conflictDetected = false;
        try {
            ledger.apply(
                    new ProgressEvent(
                            "evt-1001", 101, 201, 99
                    )
            );
        } catch (IllegalArgumentException ex) {
            conflictDetected = ex.getMessage()
                    .startsWith("KEY_CONFLICT:");
        }

        if (!conflictDetected) {
            throw new AssertionError(
                    "Cần từ chối cùng key khác payload"
            );
        }

        System.out.println(
                "Số lần gọi endpoint: "
                        + endpoint.requestCount()
        ); // 3

        System.out.println(
                "Số event đã commit duy nhất: "
                        + ledger.processedCount()
        ); // 4

        System.out.println(
                "Tổng learner 101: "
                        + ledger.total(101, 201)
        ); // 6

        System.out.println(
                "Tổng learner 102: "
                        + ledger.total(102, 201)
        ); // 4
    }
}
```

### 11.1. Dòng thời gian cụ thể

```text
Attempt 1: [1001,1002,1003,1004]
  1001 -> APPLIED (+3 cho learner 101)
  1002 -> APPLIED (+2 cho learner 101)
  mất phản hồi sau item thứ hai

Attempt 2: gửi lại cùng batch, cùng eventId
  1001 -> ALREADY_APPLIED (không +3)
  1002 -> ALREADY_APPLIED (không +2)
  1003 -> APPLIED (+4 cho learner 102)
  1004 -> APPLIED (+1 cho learner 101)

Attempt 3 ở cuối demo: replay hoàn chỉnh
  1001..1004 -> đều ALREADY_APPLIED

Kết quả:
  learner 101 = 3+2+1 = 6
  learner 102 = 4
  receipts duy nhất = 4
```

Nếu lần retry tạo event ID mới, `InMemoryLedger` không thể biết hai request đang đại diện cho cùng một hành động. Khi đó các số liệu sẽ tăng trùng.

### 11.2. Vì sao code không phải bảo đảm exactly-once production?

- HashMap chỉ nằm trong RAM; restart mất receipt.
- Dùng `synchronized` không đồng bộ nhiều instance server.
- Việc ghi `totals` và `processedById` không được transaction durable bảo vệ trước lỗi OOM/process crash.
- Không có authentication, rate limiting, persistence hoặc replay policy.
- Không có retry scheduling; demo chỉ inject một lỗi tạm.
- Không có handling cho item bị từ chối riêng lẻ trong batch.

Ví dụ chỉ chứng minh **quy tắc nghiệp vụ của per-event dedup và retry cùng ID**. Để triển khai sản phẩm, dùng transaction hoặc primitive nguyên tử ở nguồn dữ liệu có thẩm quyền.

### 11.3. Tách dữ liệu khỏi xử lý

`ProgressEvent` là một **giá trị bất biến** chứa hợp đồng của item. `InMemoryLedger` sở hữu trạng thái mutable và điều kiện cập nhật. `UnreliableEndpoint` là ranh giới giao tiếp có thể lỗi; client giữ batch đầu vào bất biến để gửi lại.

Đây là tư duy DOP: các sự kiện được biểu diễn rõ ràng, logic áp dụng event được tách khỏi network, còn mutation tập trung ở **một owner**. Có thể đổi `InMemoryLedger` thành store transactional mà không phải đổi định nghĩa sự kiện.

## 12. Partial response: chỉ retry phần cần thiết

Nếu endpoint trả kết quả đáng tin cho mọi item, caller có thể xây danh sách retry theo trạng thái:

```java
enum ItemStatus {
    APPLIED,
    ALREADY_APPLIED,
    RETRYABLE_FAILURE,
    PERMANENT_REJECTION,
    KEY_CONFLICT,
    UNKNOWN
}

record ItemAck(
        String eventId,
        ItemStatus status,
        String reason
) {}
```

Quy trình:

1. Lập `Map<eventId, originalEvent>` từ đầu vào, từ chối duplicate ID mâu thuẫn.
2. Đọc `ItemAck` theo **event ID**, không theo vị trí.
3. Bỏ item `APPLIED` và `ALREADY_APPLIED` khỏi retry queue.
4. Item `PERMANENT_REJECTION` hoặc `KEY_CONFLICT` đi vào luồng lỗi/đối soát, không tự động retry y nguyên.
5. Item `RETRYABLE_FAILURE` hoặc `UNKNOWN` có thể retry với **chính payload và ID cũ**, nếu backend có dedup tương ứng.
6. Nếu response thiếu/nhân bản item result, xử lý là **vi phạm contract hoặc UNKNOWN** thay vì gán nhầm.
7. Lưu checkpoint/trạng thái đủ bền nếu cần phục hồi sau restart.

### 12.1. Pseudocode phân vùng dữ liệu retry

```text
ackById = validateAndIndex(response.results)
retry = []
permanent = []

for event in requestBatch:
    ack = ackById.get(event.eventId)

    if ack is APPLIED or ALREADY_APPLIED:
        markDone(event.eventId)
    else if ack is RETRYABLE_FAILURE or UNKNOWN or missing:
        retry.add(event)  // vẫn giữ nguyên eventId
    else:
        permanent.add(event, ack.reason)

persistCheckpoint(retry, permanent, done)
```

**Chỉ làm như vậy nếu tính đầy đủ và ý nghĩa của acknowledgment được API định nghĩa rõ.** Khi response và batch membership bị trộn bởi nhiều attempt, cần thêm `batchId`, `attemptId` và version/tracing để đối soát.

### 12.2. “Không có trong response” không phải “chưa commit”

Nếu server có thể commit item rồi mất kết quả, thiếu acknowledgment có nghĩa **không biết**. Việc lưu item vào retry queue chỉ an toàn khi có per-item dedup hoặc một thủ tục kiểm tra trạng thái tương đương.

## 13. Hàng đợi retry và vòng đời dữ liệu

Retry không chỉ là một vòng `for`. Trong hệ chạy lâu dài, cần định nghĩa trạng thái:

```text
NEW
 |
 v
READY
 |
 v
SENDING
 |----------> ACKED / APPLIED
 |
 +----------> WAITING_RETRY --(deadline)--> READY
 |
 +----------> PERMANENT_REJECTION
 |
 +----------> UNKNOWN_NEEDS_RECONCILIATION
```

Một record retry có thể chứa:

```text
eventId
payload / payloadVersion
attemptCount
nextAttemptAt
createdAt
lastErrorClass
partitionKey
state
```

Đừng thay `eventId` khi tăng `attemptCount`. Cũng không nên coi timestamp `nextAttemptAt` là một phần của payload nghiệp vụ dùng kiểm tra idempotency; đó là metadata của quá trình vận chuyển.

### 13.1. Bounded queues

Nếu downstream ngừng hoạt động mà producer vẫn tạo 20.000 event/s, retry queue có thể tăng vô hạn.

Các giới hạn nên có:

- Max queued items và max queued bytes.
- Max in-flight batches hoặc bytes.
- Rate limit và backpressure.
- Batch size/byte cap phù hợp với target API.
- Giới hạn số retry đang active để không chặn traffic mới.
- Hành vi rõ khi queue đầy: block, trả lỗi, spill to disk hoặc reject theo hợp đồng.

Đối với dữ liệu quan trọng, **đừng im lặng bỏ sự kiện**. Nếu bỏ là lựa chọn nghiệp vụ, cần đo và công bố được số mất.

### 13.2. Dead-letter và poison item

Một item luôn làm batch lỗi là **poison item**. Retry toàn lô mãi sẽ chặn các item tốt.

Có thể:

1. Trả per-item status để tách poison item ngay.
2. Sau số lần thử giới hạn, chuyển item vào dead-letter queue với reason.
3. Cho phép sửa schema/payload rồi phát **một sự kiện mới** nếu đó là hành động đã thay đổi.
4. Giữ audit trail của item gốc để tránh giải quyết nhầm trùng lặp.

Binary splitting một batch để tìm item lỗi là kỹ thuật có thể dùng **nếu backend semantics cho phép**; nếu các lần gọi có side effect không lũy đẳng, chia và gửi lại tùy tiện có thể làm dữ liệu trùng.

## 14. Thứ tự và tính lũy đẳng là hai bài toán khác nhau

Dedup theo event ID ngăn cùng một event tác động nhiều lần, nhưng **không bảo đảm thứ tự xử lý của hai event khác nhau**.

Ví dụ:

```text
E1: SET progress = 40
E2: SET progress = 80
```

Nếu E2 được commit trước rồi E1 đến muộn, trạng thái có thể trở lại 40. Mỗi event được áp dụng đúng một lần **vẫn chưa đúng** nếu thứ tự nghiệp vụ đòi progress không giảm.

Các phương án:

- **Sequence number/version** per entity, từ chối bản cập nhật cũ.
- **Compare-and-swap** theo expected version trong transaction.
- **Monotonic update** khi hợp đồng cho phép, ví dụ `progress = max(progress, incoming)`.
- **Partition theo learner/course** và xử lý tuần tự theo key.
- Quy định phép toán giao hoán/kết hợp nếu muốn xử lý song song tự do.

### 14.1. Tính giao hoán khác tính lũy đẳng

Phép cộng số nguyên theo hai delta khác nhau có tính giao hoán nếu không có overflow và không có side effect khác:

```text
+3 rồi +5 = +5 rồi +3
```

Nhưng nó **không lũy đẳng**:

```text
+3 rồi retry +3 = +6
```

Ngược lại, phép `SET progress=40` có tính lũy đẳng khi replay cùng lệnh nhưng **không giao hoán** với `SET progress=80`.

Đây là lý do cần thiết kế cả **dedup** và **ordering**, không hy vọng một tính chất thay cho tính chất kia.

## 15. Cảnh báo về giao dịch giữa database và side effect ngoài

Giả sử cùng lúc muốn:

1. Ghi tiến độ vào database.
2. Gửi email “Bạn đã hoàn thành bài học”.

Nếu transaction commit database nhưng server crash trước khi gửi email, email bị mất. Nếu gửi email trước rồi transaction rollback, email có thể được gửi dù tiến độ chưa được commit. Không thể đặt một transaction SQL thông thường để bảo đảm nguyên tử với mọi hệ thống email bên ngoài.

### 15.1. Transactional outbox

Một cách phổ biến:

```text
BEGIN TRANSACTION
  ghi receipt của event
  cập nhật tiến độ
  ghi outbox message "course completed"
COMMIT
          |
          v
Outbox relay gửi message tới queue/email service
          |
          v
Consumer xử lý với dedup riêng
```

Outbox row và cập nhật nghiệp vụ cùng commit. Relay có thể gửi lặp nếu crash sau khi publish nhưng trước khi đánh dấu đã gửi, vì vậy consumer vẫn cần **idempotency key**.

**Outbox cải thiện tính tin cậy của chuyển tiếp**, không tự tạo giao hàng exactly-once xuyên mọi hệ thống. Với email, có thể cần một bảng gửi/receipt riêng theo notification ID; nhà cung cấp email cũng có giới hạn idempotency khác nhau.

## 16. Dedup có chi phí bộ nhớ và lưu trữ

Mỗi event đã xử lý cần một receipt hoặc một dấu vết đủ để đối chiếu. Với hàng triệu event/ngày, bảng dedup tăng nhanh.

Cần quản lý:

- Retention window và TTL.
- Index/unique constraint theo key đã chọn.
- Kích thước fingerprint và metadata.
- Phân vùng theo tenant/thời gian nếu phù hợp.
- Cơ chế archive hoặc compact.
- Replay lịch sử và nhu cầu audit.
- Chi phí tra receipt với read/write latency.

### 16.1. Khi TTL ngắn hơn vòng đời replay

Giả sử receipt chỉ giữ 7 ngày nhưng hệ có thể replay backup sự kiện từ 30 ngày trước. Một event đã xử lý bị replay sau ngày 7 có thể được xem là **mới**.

Phương án có thể là giữ receipt lâu hơn, dùng ledger/dedup lâu dài, tái dựng từ trạng thái có version, hoặc chấp nhận một **hợp đồng replay giới hạn** được công bố. Không có TTL ngắn nào an toàn tuyệt đối cho mọi nguồn replay vô hạn.

### 16.2. Batch lớn giảm overhead nhưng tăng vùng ảnh hưởng khi lỗi

Một batch 10.000 item có thể giảm call, nhưng:

- Retry nhiều byte hơn nếu response mất.
- Một transaction lớn giữ lock lâu hơn.
- Khó tìm item poison nếu API chỉ báo lỗi tổng.
- Bùng nổ RAM nếu nhiều lô in-flight.
- Tăng thời gian đối soát và P99 trong điều kiện lỗi.

Bởi vậy batch size tốt không chỉ được chọn theo throughput thành công, mà còn theo **độ hạt lỗi, retry và budget bộ nhớ**.

## 17. DOP, SoA, locality và biểu diễn trạng thái theo lô

Một hệ xử lý theo lô có thể dùng các cột:

```text
eventIds[]       : định danh sự kiện
entityIds[]      : ID nghiệp vụ
deltas[]         : giá trị cập nhật
attemptCounts[]  : metadata retry
nextRetryAt[]    : thời điểm được phép thử tiếp
statuses[]       : trạng thái đã chuẩn hóa
```

Trong một hot loop, có thể chỉ đọc `statuses[]` và `nextRetryAt[]` để chọn item sẵn sàng. Các payload dài có thể lưu riêng, chỉ được truy cập khi thực sự gửi.

Nhưng phải giữ **row alignment**: `eventIds[i]` và `statuses[i]` phải thuộc cùng event. Nếu sort theo `nextRetryAt` hoặc compact queue, hãy dùng **một hoán vị chung** cho mọi cột hoặc giữ index/ID riêng.

### 17.1. Tách xử lý thuần khỏi thao tác commit

Một pipeline DOP có thể tổ chức:

```text
Raw input
   |
   v
parse + validate -> Immutable Command/Event
   |
   v
partition / group by destination
   |
   v
build batch (không tác động nghiệp vụ)
   |
   v
transactional apply + dedup
   |
   v
typed item results
   |
   v
classify retry / permanent / done
```

Validation dữ liệu đầu vào có thể được thực hiện trước để tránh poison item làm lỗi lô lớn. Nhưng kiểm tra ràng buộc phụ thuộc **trạng thái hiện tại** vẫn phải được thực hiện ở ranh giới commit, không chỉ ở client.

### 17.2. SIMD không giải quyết idempotency

SoA và SIMD có thể đẩy nhanh parsing, validation đơn giản, lọc trạng thái hoặc tính toán số trên batch. Chúng không thể tự bảo đảm receipt được lưu nguyên tử với tác động nghiệp vụ.

Tối ưu phần cứng là bài toán riêng; cần **tính đúng đắn của commit** trước khi tối ưu throughput.

## 18. ECS và batch command trên nhiều entity

Trong **Entity–Component–System (ECS)**, các command có thể được gom theo archetype hoặc system để xử lý nhanh:

```text
MOVE commands  -> Position system
DAMAGE commands -> Health system
```

Nhưng nếu một entity nhận:

```text
C1: tạo entity
C2: thêm Position
C3: cập nhật Position
C4: xóa entity
```

thứ tự có ý nghĩa. Nếu nhóm lại theo loại command mà đảo C3 trước C2, kết quả có thể sai. Ngoài ra, khi entity chuyển archetype, dense slot thay đổi; không thể dùng cached slot làm ID bền vững.

Giải pháp:

- Command có ID sự kiện duy nhất, entity ID ổn định và có thể có version.
- Partition theo entity hoặc nhóm command không xung đột.
- Giữ thứ tự quan trọng trong partition.
- Tra lại entity ID hoặc dùng handle có generation khi layout đổi.
- Xử lý duplicate/retry ở ranh giới hệ thống chấp nhận command.

DOP không cho phép đánh đổi correctness chỉ để chạy được một batch SIMD lớn hơn.

## 19. Benchmark cần có đường lỗi

Một benchmark chỉ gửi các batch hợp lệ không phát hiện chi phí retry, dedup hoặc partial failure.

Hãy thử nhiều kịch bản:

| Kịch bản | Mục tiêu |
| --- | --- |
| 0% lỗi, không trùng | Đo chi phí cơ sở của batch và dedup |
| 1% duplicate | Đo lookup receipt và kết quả `ALREADY_APPLIED` |
| 10% duplicate | Kiểm tra phân bố thực tế khi nguồn phát lại |
| Lỗi trước commit | Retry toàn lô có đúng không? |
| Lỗi sau commit vài item | Không cộng trùng, không bỏ sót |
| Lỗi sau commit toàn lô trước ACK | Replay không tạo tác động mới |
| Một item validation lỗi | Phân loại permanent, không chặn item tốt |
| Throttle `429`/server overload | Backoff và queue bounded |
| Crash/restart worker | Checkpoint và receipt bền vững |
| Event đến lệch thứ tự | Version/ordering giữ invariant |

### 19.1. Metrics quan trọng

- **Unique events applied/s**, không chỉ HTTP requests/s.
- Batch size và bytes distribution.
- Duplicate detection rate.
- Partial success rate và số item `UNKNOWN`.
- Retry attempts/item, retry amplification.
- Queue depth/queued bytes, tuổi event và time-to-recovery.
- P50/P95/P99 end-to-end, đặc biệt dưới lỗi.
- Số lần conflict cùng key khác payload.
- Dead-letter counts, lag của outbox.
- DB transaction latency, lock contention, index size.
- CPU, RAM, allocations và GC trong client.

**Throughput tăng mà số event bị cộng trùng tăng là một tối ưu không hợp lệ.**

### 19.2. Đo chi phí tổng thay vì chỉ hot path

Một mô hình:

```text
TotalCost =
    ValidationCost
  + BatchingCost
  + CommitAndDedupCost
  + RetryCost
  + QueueCost
  + ReconciliationCost
```

Một batch lớn có thể giảm `BatchingCost` nhưng tăng `RetryCost` và độ trễ P99. Một batch nhỏ giảm vùng ảnh hưởng khi lỗi nhưng tăng calls/s. Đánh giá trên phân bố lỗi và tải thực, không chỉ dữ liệu lý tưởng.

## 20. Những sai lầm thường gặp

**1. Coi timeout là chắc chắn chưa commit.** Phản hồi mất không đồng nghĩa tác động chưa xảy ra.

**2. Tạo event ID mới mỗi lần retry.** Backend sẽ xem đó là một hành động khác.

**3. Chỉ dedup theo batch ID nhưng retry một phần batch.** Payload và membership thay đổi có thể làm contract cấp batch vô nghĩa.

**4. Lưu receipt và cập nhật nghiệp vụ ở hai transaction.** Crash giữa hai bước gây mất hoặc nhân đôi tác động.

**5. Kiểm tra `exists` ngoài transaction rồi mới cộng.** Nhiều worker có thể cùng vượt qua check.

**6. Không phát hiện cùng ID khác payload.** Có thể che giấu lỗi nguồn hoặc gửi nhầm dữ liệu.

**7. Dùng thứ tự trong response để gán ID kết quả.** Hệ xử lý song song có thể reorder.

**8. Retry mọi lỗi.** Validation/authorization/key conflict không tự được sửa khi gửi lại y nguyên.

**9. Retry không backoff và không giới hạn.** Tạo retry storm, lấp đầy queue và kéo sập sink đang quá tải.

**10. Tưởng `SET x=v` lũy đẳng nghĩa là luôn đúng.** Event cũ đến muộn có thể ghi đè trạng thái mới.

**11. Tưởng dedup tự giữ thứ tự.** Hai event khác ID vẫn có thể áp dụng sai thứ tự.

**12. Gửi email bên trong transaction database rồi tin rằng cả hai nguyên tử.** Cần thiết kế outbox và dedup cho side effect ngoài.

**13. Xóa receipt quá sớm.** Replay cũ sau TTL có thể tạo tác động lặp.

**14. Chỉ benchmark happy path.** Không biết chi phí retry, lỗi một phần, queue và conflict.

**15. Gọi một `HashSet` trong RAM là exactly-once.** Restart hoặc nhiều instance có thể làm mất/không chia sẻ dấu vết dedup.

**16. Chia bucket theo processing key rồi quên thứ tự nghiệp vụ.** Reorder có thể thay đổi kết quả.

## 21. Bài tập thực hành

### 21.1. Bài tập 1 — Phân loại outcome

Batch:

```text
E1 -> APPLIED
E2 -> ALREADY_APPLIED
E3 -> RETRYABLE_FAILURE
E4 -> PERMANENT_REJECTION
E5 -> UNKNOWN
```

Hãy chia thành:

- Đã hoàn thành, không gửi lại.
- Cần retry cùng ID.
- Cần xử lý sửa dữ liệu hoặc dead-letter.
- Cần đối soát trạng thái commit.

**Gợi ý:** E1/E2 hoàn thành; E3 có thể retry; E4 không retry y nguyên; E5 cần dedup/reconcile trước khi kết luận, hoặc retry cùng ID khi backend cam kết idempotent effect.

### 21.2. Bài tập 2 — Truy vết commit một phần

Ban đầu progress = 10. Batch:

```text
E101: +2
E102: +3
E103: +5
```

Lần đầu server đã commit E101 và E102 rồi timeout. Lần hai client gửi lại đủ ba item với cùng event ID.

1. Kết quả đúng cuối cùng là bao nhiêu?
2. Backend cần lưu receipt nào?
3. Nếu client tạo ID mới trong lần hai, kết quả có thể thành bao nhiêu?
4. Nếu receipt của E102 không commit cùng phép cộng, kịch bản lỗi nào xảy ra?

**Gợi ý:** đúng là 20. Với ID mới, nếu cả ba được áp dụng lại có thể thành 25; nếu E101/E102 được commit nhưng receipt bị mất, có thể cộng trùng những sự kiện ấy.

### 21.3. Bài tập 3 — Phép toán lũy đẳng và thứ tự

Cho hai thao tác:

```text
A: SET progress = 40
B: SET progress = 80
```

Và hai thao tác khác:

```text
C: INCREMENT progress BY 3
D: INCREMENT progress BY 5
```

Hãy phân tích:

1. Replay A có làm đổi giá trị sau lần đầu không?
2. Áp dụng B rồi A có giống A rồi B không?
3. C và D có giao hoán nếu không tràn và không có side effect khác không?
4. Replay C hai lần có lũy đẳng không?
5. Thiết kế `eventId` và version để giữ đúng tiến độ thế nào?

### 21.4. Bài tập 4 — Mở rộng chương trình Java

Từ `PartialFailureBatchDemo`, bổ sung:

1. Một danh sách `ItemAck` trả kết quả theo event ID.
2. Một item validation lỗi trả `PERMANENT_REJECTION`.
3. Client chỉ retry item `RETRYABLE_FAILURE` hoặc `UNKNOWN`.
4. Test cùng event ID khác payload bị từ chối.
5. Test gửi lại cùng batch 10 lần, tổng tiến độ không đổi.
6. Một counter số lần retry và trạng thái cuối per item.

**Gợi ý:** tách kết quả từng item khỏi `List<ProgressEvent>` và đừng sửa event ID khi tăng `attemptCount`.

### 21.5. Bài tập 5 — Thiết kế transaction SQL

Giả sử có:

```text
progress_events(event_id PRIMARY KEY, payload_hash, ...)
course_progress(learner_id, course_id, total_units)
```

Hãy viết pseudocode transaction:

1. Chèn receipt nếu mới.
2. Nếu mới, áp dụng delta.
3. Nếu ID đã có, so sánh fingerprint.
4. Nếu fingerprint khác, trả conflict.
5. Commit nguyên tử.
6. Mô tả hành vi khi hai worker nhận cùng event đồng thời.

**Gợi ý:** unique constraint là cơ chế trọng yếu; `SELECT` trước rồi `INSERT` sau không đủ để ngăn race.

### 21.6. Bài tập 6 — Transactional outbox

Khi một learner hoàn thành khóa, hệ phải cập nhật database và gửi thông báo.

1. Vì sao gửi email trực tiếp trước transaction dễ sai?
2. Vì sao gửi sau transaction nhưng không có outbox vẫn có thể mất email?
3. Outbox row phải commit cùng những dữ liệu nào?
4. Vì sao outbox relay có thể phát message nhiều lần?
5. Consumer cần dùng ID gì để ngăn email trùng?

### 21.7. Bài tập 7 — Retention của idempotency key

Hệ thống cho phép retry event trong 14 ngày, nhưng có thể replay backup 90 ngày trước.

1. Giữ receipt 7 ngày có an toàn không?
2. Giữ 14 ngày có bao phủ replay từ backup không?
3. Cần chính sách nào nếu phải replay sự kiện cũ?
4. Có thể dùng version/snapshot hoặc ledger lịch sử để tránh cộng trùng không?
5. Cần lưu những metadata nào để đối soát một event?

### 21.8. Bài tập 8 — Queue và batch size khi sink lỗi

Một pipeline nhận 5.000 event/s, sink chỉ xử lý 3.000 event/s trong 30 giây.

1. Nếu không backpressure, số event tồn đọng xấp xỉ bao nhiêu?
2. Vì sao batch lớn hơn có thể tăng memory amplification khi retry?
3. Nêu `maxQueuedBytes`, `maxInFlight` và chính sách producer khi queue đầy.
4. Nêu những metric để theo dõi thời gian phục hồi.
5. Nếu một tenant chiếm 90% lỗi, có nên cách ly retry queue theo tenant không?

**Gợi ý:** nếu các tốc độ ổn định, chênh lệch 2.000 event/s trong 30 giây tạo khoảng 60.000 item backlog trước khi tính retry bổ sung.

## 22. Câu hỏi tự kiểm tra

1. Vì sao client timeout chưa thể kết luận server chưa commit?
2. All-or-nothing và partial success khác nhau ở đâu?
3. Khi nào client có thể retry toàn batch an toàn?
4. Lũy đẳng theo phương trình \(f(f(x))=f(x)\) có nghĩa gì?
5. `INCREMENT +1` có tự lũy đẳng không?
6. Tại sao event ID phải giữ nguyên qua nhiều attempt?
7. Batch ID và item ID có thể có vai trò khác nhau thế nào?
8. Cùng event ID khác payload phải được xử lý ra sao?
9. Tại sao kết quả theo item phải gắn với ID?
10. Tại sao receipt và tác động nghiệp vụ phải commit cùng nhau?
11. Vì sao `SELECT exists` rồi cộng không đủ trong môi trường nhiều worker?
12. Exactly-once delivery và exactly-once effect khác nhau ra sao?
13. Loại lỗi nào không nên tự động retry y nguyên?
14. Backoff và jitter giúp tránh vấn đề nào?
15. Tại sao dedup không đảm bảo ordering giữa các event khác ID?
16. Transactional outbox giải quyết khe hở nào giữa database và publish?
17. Vì sao outbox consumer vẫn cần idempotency?
18. TTL của receipt cần liên hệ thế nào với cửa sổ replay?
19. DOP hỗ trợ biểu diễn retry state và batch result ra sao?
20. Cần benchmark những tình huống lỗi nào ngoài happy path?

## 23. Tổng kết

**Lỗi một phần và retry** là phần không thể bỏ qua khi thiết kế xử lý theo lô. Một request thất bại không cho biết tất cả item đều thất bại; server có thể đã commit một phần hoặc toàn bộ rồi mất acknowledgment. Để client retry an toàn, cần **ID ổn định theo hành động**, **kết quả theo từng item**, phân loại lỗi rõ ràng và **dedup gắn nguyên tử với tác động nghiệp vụ**.

Một thao tác có thể vốn lũy đẳng, hoặc trở nên **lũy đẳng về tác động** thông qua receipt/idempotency key. Nhưng dedup không tự bảo đảm tính đúng đắn của thứ tự, version, phân quyền hay giới hạn nghiệp vụ. Với side effect ngoài database, một **transactional outbox** cùng dedup ở consumer thường cần được cân nhắc.

Theo tư duy **Data Oriented Programming**, hãy mô tả event, outcome và retry state như dữ liệu có hợp đồng; tách validation/transform khỏi commit; giảm mutation chia sẻ và giữ quyền sở hữu state rõ ràng. Chỉ sau khi xử lý đúng **partial success, ambiguous acknowledgment, retry, ordering và crash recovery** mới tối ưu kích thước lô, layout SoA, batch/SIMD và hiệu năng. Một pipeline tốt là pipeline **không mất, không nhân đôi tác động ngoài hợp đồng và có thể đối soát khi lỗi**, chứ không chỉ chạy nhanh khi mọi thứ thành công.
