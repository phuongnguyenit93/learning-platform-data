# Giới hạn hoàn tác và ý nghĩa tính nguyên tử

Redis nổi tiếng với các thao tác nhanh trên String, Hash, Set, Sorted Set và Streams. Trong ứng dụng thực tế, nhiều tiến trình Java có thể cùng cập nhật một khóa hoặc một nhóm khóa: cộng số lượt truy cập, giữ chỗ tồn kho, chuyển điểm, ghi trạng thái tác vụ. Khi các cập nhật phải tuân thủ một bất biến nghiệp vụ, câu hỏi quan trọng là: **“Thực thi nguyên tử có nghĩa mọi thay đổi sẽ tự động được hoàn tác nếu một bước lỗi hay không?”**

Câu trả lời là **không**. Redis có cơ chế giao dịch `MULTI`/`EXEC` và lập trình trên máy chủ bằng Lua/Redis Functions, giúp nhiều thao tác được thực thi **liền nhau, không bị lệnh từ client khác chen ngang** trong phạm vi máy chủ liên quan. Nhưng Redis **không cung cấp rollback kiểu SQL** cho những lệnh đã chạy thành công khi lệnh sau gặp lỗi lúc thực thi. Hiểu đúng khác biệt này là tiền đề để thiết kế giao dịch, kiểm soát đồng thời và xử lý lỗi không làm sai dữ liệu.

Bài thuộc chương **Giao dịch và đồng thời** của mô-đun Redis. Nội dung đi từ một lệnh nguyên tử tới `MULTI`/`EXEC`, `WATCH`, `DISCARD`, lỗi khi đưa lệnh vào hàng đợi so với lỗi lúc chạy, giới hạn của Lua script, các ví dụ Java và cách xây dựng chiến lược kiểm tra–ghi–khôi phục cho nghiệp vụ quan trọng.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích **atomicity**, **isolation**, **durability**, **rollback** và vì sao chúng không đồng nghĩa.
- Phân biệt nguyên tử của **một lệnh Redis** với cô lập thực thi của **một transaction `MULTI`/`EXEC`**.
- Sử dụng `MULTI`, `EXEC`, `DISCARD`, `WATCH` và `UNWATCH` đúng thời điểm.
- Dự đoán kết quả khi một lệnh lỗi **trước `EXEC`** hoặc **trong lúc `EXEC` chạy**.
- Chứng minh rằng lỗi runtime **không tự động hoàn tác** những lệnh khác đã thành công trong transaction.
- Thiết kế cập nhật có điều kiện bằng `WATCH` hoặc Lua/Function và kiểm soát các trường hợp lỗi trước khi ghi.
- Phân biệt **không bị chen ngang**, **thành công toàn bộ**, **thực thi đúng một lần** và **bền vững sau failover**.
- Xây dựng kiểm thử và quan sát production để tránh mất cập nhật, xử lý trùng và trạng thái dữ liệu nửa chừng.

## 2. Bốn khái niệm phải tách riêng

Trong cơ sở dữ liệu, những từ như “giao dịch”, “nguyên tử” và “đúng đắn” dễ bị dùng lẫn nhau. Khi nói về Redis, cần định nghĩa đúng **phạm vi**.

| Khái niệm | Câu hỏi cần trả lời | Điều Redis bảo đảm / giới hạn |
| --- | --- | --- |
| **Atomic operation** | Một thao tác có bị client khác chen vào giữa không? | Một lệnh cập nhật Redis chạy như một đơn vị thực thi trên máy chủ liên quan |
| **Isolation / serial execution** | Những lệnh trong `EXEC` có bị lệnh khác xen kẽ không? | Không; Redis chạy hàng đợi transaction liên tiếp |
| **Rollback** | Một lệnh thất bại có làm đảo ngược những lệnh trước đã chạy không? | **Không** có rollback tự động cho lỗi runtime trong transaction |
| **Durability** | Một kết quả đã trả thành công có chắc tồn tại qua mọi sự cố? | Phụ thuộc AOF/RDB, replication, failover và cấu hình; không có bảo đảm tuyệt đối chỉ từ `EXEC` |
| **Idempotency** | Gửi lại cùng yêu cầu có gây tác động thêm lần nữa không? | Không tự có; tùy lệnh và cách định danh sự kiện |

### 2.1. Tính nguyên tử trong Redis không đồng nghĩa “all-or-nothing” khi lỗi runtime

Trong nhiều hệ quản trị quan hệ, một giao dịch có thể được **ROLLBACK** khi có lỗi, đưa dữ liệu về trạng thái trước khi transaction bắt đầu. Redis `MULTI`/`EXEC` được thiết kế khác: các lệnh được xếp hàng rồi thực thi tuần tự. Nếu một lệnh trong hàng đợi phát sinh lỗi kiểu dữ liệu hoặc lỗi giá trị **lúc chạy**, Redis vẫn tiếp tục những lệnh còn lại.

Do đó, khi nói “Redis transaction là atomic”, phải bổ sung rõ **theo nghĩa các lệnh chạy không bị interleave**. Không được tự suy thêm rằng “nếu một bước lỗi thì mọi bước đã chạy sẽ được đảo ngược”.

### 2.2. Một lệnh có thể đủ nguyên tử mà không cần transaction

Redis cung cấp nhiều thao tác nguyên tử đơn lệnh:

```redis
INCR page:views
INCRBY account:points 5
HINCRBY product:101 stock -1
ZINCRBY leaderboard 10 user:42
SET lock:job-1 token-abc NX PX 30000
MSET config:a one config:b two
```

Ví dụ, hai worker cùng gọi `INCR counter` không cần chạy `GET counter` rồi `SET counter newValue` ở phía Java. Redis xử lý từng lệnh tăng như một thao tác riêng biệt, tránh **lost update** từ cặp đọc–ghi thủ công.

Tuy nhiên, `HINCRBY stock -1` vẫn có thể khiến stock âm nếu không có điều kiện nghiệp vụ; và `ZINCRBY` vẫn có thể cộng trùng khi cùng sự kiện bị retry. **Nguyên tử của phép cập nhật không tự xác nhận điều kiện trước khi cập nhật hoặc tính duy nhất của sự kiện.**

## 3. MULTI và EXEC: hàng đợi lệnh, rồi thực thi liền nhau

### 3.1. Cú pháp cơ bản

```redis
MULTI
INCR stats:views
INCR stats:downloads
EXEC
```

Hành vi:

1. `MULTI` bắt đầu một giao dịch trên **connection hiện tại**.
2. Các lệnh tiếp theo được **đưa vào hàng đợi** và thường phản hồi `QUEUED`; chúng chưa cập nhật dữ liệu.
3. `EXEC` thực thi những lệnh đã xếp hàng theo thứ tự đã gửi.
4. `EXEC` trả **mảng kết quả**, mỗi phần tử tương ứng một lệnh trong transaction.
5. Redis không chạy lệnh từ client khác xen giữa các lệnh của hàng đợi `EXEC` trên cùng phạm vi máy chủ thực thi.

Ví dụ trong một phiên `redis-cli` kết nối liên tục:

```text
> DEL demo:tx:views demo:tx:downloads
(integer) 0
> MULTI
OK
> INCR demo:tx:views
QUEUED
> INCR demo:tx:downloads
QUEUED
> EXEC
1) (integer) 1
2) (integer) 1
```

Kết quả `DEL` minh họa cho key demo trước đó chưa tồn tại; nếu key đã tồn tại, con số `DEL` có thể khác. Điều cần nhớ là các lệnh `INCR` **chỉ chạy khi `EXEC` được gọi**.

### 3.2. Không dùng một kết nối mới cho từng dòng

`MULTI` và hàng đợi transaction thuộc **trạng thái của connection**. Ví dụ:

```text
redis-cli MULTI
redis-cli INCR demo:tx:views
redis-cli EXEC
```

không phải cách chạy đúng một giao dịch nếu mỗi câu lệnh tạo **một kết nối riêng**. `EXEC` trên kết nối mới không có hàng đợi của `MULTI` trước đó.

Hãy dùng `redis-cli` tương tác trên cùng connection, hoặc API transaction của một Redis client bảo đảm cùng kết nối từ lúc `MULTI` đến `EXEC`.

### 3.3. Khả năng quan sát giữa các client

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis primary
    participant B as Client B
    A->>R: MULTI
    R-->>A: OK
    A->>R: INCR counter:a
    R-->>A: QUEUED
    B->>R: GET counter:a
    R-->>B: Giá trị trước EXEC
    A->>R: INCR counter:b
    R-->>A: QUEUED
    A->>R: EXEC
    Note over R: Chạy INCR a, INCR b liền nhau
    R-->>A: [newA, newB]
    B->>R: MGET counter:a counter:b
    R-->>B: Quan sát trạng thái sau EXEC
```

Trong ví dụ, `GET` của B diễn ra **trước `EXEC`** nên thấy giá trị cũ. Nếu B gửi lệnh trong khi A đang xây hàng đợi, nó vẫn có thể thực thi. Điều **không xảy ra** là B chạy một lệnh xen giữa `INCR a` và `INCR b` *trong thời gian Redis đang chạy chính `EXEC`*.

Đây là cô lập theo lượt thực thi, **không phải khóa toàn database từ `MULTI` cho đến `EXEC`**.

## 4. Ba thời điểm có thể phát sinh lỗi

Muốn hiểu giới hạn hoàn tác, phải phân biệt **lỗi trong lúc xếp hàng**, **lỗi khi thực thi một lệnh đã xếp hàng**, và **lỗi mạng/máy chủ khiến client không biết lệnh đã chạy chưa**.

| Giai đoạn | Ví dụ | Tác động |
| --- | --- | --- |
| **Queue-time**: giữa `MULTI` và `EXEC` | Sai số tham số, lệnh không tồn tại | Redis từ chối đưa lệnh vào hàng đợi; `EXEC` có thể hủy toàn bộ transaction |
| **Execution-time**: trong `EXEC` | `WRONGTYPE`, giá trị không phải số nguyên | Lệnh đó thất bại, những lệnh khác vẫn chạy; **không rollback** |
| **Transport/failover**: trước khi nhận kết quả | Timeout, đứt mạng, primary fail | Client có thể không biết transaction đã thực thi; cần tránh retry mù |

### 4.1. Lỗi hàng đợi: EXECABORT

Ví dụ một lệnh có sai số tham số:

```text
> MULTI
OK
> INCR demo:tx:counter extra
(error) ERR wrong number of arguments for 'incr' command
> SET demo:tx:other "value"
QUEUED
> EXEC
(error) EXECABORT Transaction discarded because of previous errors.
```

Redis hiện đại phát hiện lỗi queue-time và khiến `EXEC` hủy hàng đợi; lệnh `SET demo:tx:other` tuy được queue vẫn **không thực thi**. Hành vi tự động abort này có trên Redis từ phiên bản **2.6.5**.

**Không kết luận rằng Redis rollback ở ví dụ này**: các lệnh chưa từng thực thi, nên không có thay đổi nào trong transaction cần đảo ngược.

### 4.2. Lỗi runtime: các lệnh khác vẫn chạy

Thử nghiệm xác định bằng một key String:

```redis
DEL demo:tx:runtime
MULTI
SET demo:tx:runtime "text-not-a-list"
LPUSH demo:tx:runtime "item"
GET demo:tx:runtime
EXEC
```

Kết quả có dạng:

```text
1) OK
2) (error) WRONGTYPE Operation against a key holding the wrong kind of value
3) "text-not-a-list"
```

Ở đây:

1. `SET` thành công và lưu một String.
2. `LPUSH` là lệnh hợp lệ về cú pháp nhưng sai kiểu dữ liệu khi chạy trên String, nên lỗi `WRONGTYPE`.
3. `GET` **vẫn được thực thi** và thấy chuỗi `text-not-a-list` do `SET` tạo ra.

Chính ví dụ này chứng minh Redis **không hoàn tác `SET` chỉ vì `LPUSH` thất bại**. Không có lệnh `ROLLBACK` để khôi phục toàn bộ trạng thái trước `EXEC`.

### 4.3. Không được bỏ qua từng phần tử kết quả EXEC

Trong nhiều thư viện Java, phương thức transaction có thể trả về một `List<Object>` hoặc một danh sách kết quả tương ứng; một phần tử có thể mang lỗi. Tùy client, lỗi runtime có thể được biểu diễn thành exception ở một phần tử, exception cấp lời gọi, hoặc cấu trúc kết quả chuyên biệt.

**Chỉ thấy `EXEC` đã trả phản hồi không đủ để tuyên bố giao dịch nghiệp vụ thành công.** Cần kiểm tra kết quả từng lệnh được mong đợi và xử lý tình huống có tác động từng phần.

## 5. Ví dụ mất cân đối khi chuyển điểm giữa hai khóa

Giả sử ứng dụng muốn chuyển **30 điểm** từ `account:A` sang `account:B`:

```redis
SET demo:tx:account:A 100
SET demo:tx:account:B "invalid-number"
```

Worker thực hiện:

```redis
MULTI
DECRBY demo:tx:account:A 30
INCRBY demo:tx:account:B 30
EXEC
```

Phản hồi:

```text
1) (integer) 70
2) (error) ERR value is not an integer or out of range
```

Trạng thái sau `EXEC`:

```redis
GET demo:tx:account:A
GET demo:tx:account:B
```

```text
account:A = "70"
account:B = "invalid-number"
```

Đây là trạng thái **không đạt bất biến chuyển điểm**: A đã bị trừ, B không được cộng. Redis đã thực hiện đúng ngữ nghĩa transaction của mình: các lệnh không bị chen ngang, nhưng lệnh lỗi runtime không tự khiến các lệnh khác được hoàn tác.

### 5.1. Tại sao đặt hai lệnh vào MULTI vẫn chưa đủ?

`MULTI` không biết điều kiện nghiệp vụ “chỉ chuyển nếu cả hai tài khoản lưu số nguyên hợp lệ và A đủ số dư”. Redis không tự làm bước xác thực rồi rollback khi phát hiện một lệnh sai kiểu.

Thêm các lệnh kiểm tra vào cùng `MULTI` cũng không đủ:

```redis
MULTI
GET demo:tx:account:A
GET demo:tx:account:B
DECRBY demo:tx:account:A 30
INCRBY demo:tx:account:B 30
EXEC
```

Khi đưa `GET` vào transaction, client chỉ nhận `QUEUED` và **không thể dùng giá trị `GET` đó để quyết định có queue `DECRBY` hay không trước `EXEC`**. Nếu đợi `EXEC` trả kết quả để đánh giá thì các thao tác ghi đã xảy ra.

### 5.2. “Sửa ngược” sau lỗi có phải rollback không?

Ứng dụng có thể cố gọi:

```redis
INCRBY demo:tx:account:A 30
```

để bù 30 điểm. Nhưng từ lúc `EXEC` kết thúc đến lúc lệnh bù chạy, client khác có thể đã cập nhật A; các rủi ro khác gồm:

- Network timeout khiến lệnh bù có thể đã chạy hoặc chưa chạy.
- Job bù bị gửi hai lần và cộng **60 điểm**.
- Hệ thống bên ngoài đã quan sát trạng thái 70 hoặc đã phát sinh tác động khác.
- B có thể đã được sửa lỗi và nhận chuyển điểm trong một lần retry khác.

Đây là **compensation (bù trừ nghiệp vụ)**, không phải hoàn tác nguyên tử của Redis. Cần có event ID, trạng thái giao dịch, bản ghi đối soát và quy tắc idempotency để bù an toàn.

## 6. DISCARD: hủy hàng đợi trước khi chạy, không phải ROLLBACK

`DISCARD` xóa các lệnh đang xếp hàng và kết thúc chế độ transaction trên connection hiện tại:

```redis
SET demo:tx:discard 10
MULTI
INCRBY demo:tx:discard 5
DISCARD
GET demo:tx:discard
```

Kết quả `GET` là `"10"` vì lệnh tăng **chưa được thực thi**. `DISCARD` không tạo hành vi “đảo ngược 15 về 10”; giá trị 15 chưa từng được ghi.

Các trường hợp:

| Trạng thái | `DISCARD` làm gì? |
| --- | --- |
| Đã `MULTI`, chưa `EXEC` | Bỏ hàng đợi; không chạy các lệnh trong đó |
| Đã `WATCH` trước `MULTI` | `DISCARD` cũng bỏ theo dõi khóa của connection |
| `EXEC` đã chạy xong | Không có transaction còn mở để rollback; `DISCARD` không khôi phục dữ liệu |
| Một lệnh đã được gửi **ngoài** `MULTI` | `DISCARD` không ảnh hưởng đến nó |

**Không viết quy trình “`EXEC` báo lỗi → `DISCARD` để rollback”**. Khi `EXEC` đã chạy, `DISCARD` không còn tác dụng đảo ngược.

### 6.1. Tại sao Redis không có ROLLBACK?

Redis tài liệu hóa rằng transaction không hỗ trợ rollback. Thiết kế của Redis ưu tiên mô hình thực thi đơn giản, tránh chi phí lưu undo log và giữ hiệu năng cao; đồng thời các thao tác thường là lệnh dữ liệu nhỏ, riêng rẽ.

Giải pháp của ứng dụng không phải cố tái tạo `ROLLBACK` bằng vài lệnh sau lỗi, mà là **phát hiện điều kiện thất bại trước khi ghi**, kiểm soát lệnh có thể lỗi runtime và tổ chức cơ chế bù/đối soát riêng khi nghiệp vụ cần.

## 7. WATCH: optimistic locking và hủy trước khi thực thi

`WATCH` theo dõi một hoặc nhiều key để thực hiện mô hình **check-and-set** (CAS) lạc quan:

```redis
WATCH key [key ...]
```

Luồng đúng:

1. `WATCH` những khóa liên quan.
2. Đọc dữ liệu bằng `GET`/`HGET` và tính toán điều kiện **trước `MULTI`**.
3. Nếu điều kiện không thỏa, gọi `UNWATCH` và trả lỗi nghiệp vụ, không ghi.
4. Nếu điều kiện thỏa, gọi `MULTI`, queue các lệnh cần ghi rồi `EXEC`.
5. Nếu một key đã theo dõi bị thay đổi trước khi `EXEC` chạy, **Redis hủy transaction trước khi thực thi bất kỳ lệnh nào trong hàng đợi**.
6. Nếu không có xung đột, `EXEC` chạy hàng đợi và trả kết quả từng lệnh; **vẫn cần kiểm tra lỗi runtime**.

### 7.1. Ví dụ bán một sản phẩm khi còn hàng

Giả sử key `demo:tx:inventory:sku1` lưu số lượng tồn là `1`:

```redis
SET demo:tx:inventory:sku1 1
WATCH demo:tx:inventory:sku1
GET demo:tx:inventory:sku1
```

Client thấy `1`, tự quyết định còn hàng rồi thực hiện:

```redis
MULTI
DECR demo:tx:inventory:sku1
EXEC
```

Nếu không có client nào sửa key đã watch, `EXEC` trả một mảng chứa số `0`. Nếu client khác đã thay đổi key trong khoảng giữa `WATCH` và `EXEC`, Redis trả **null** cho `EXEC`, không thực thi `DECR`.

Trong chương trình Java, sau khi nhận null vì xung đột, có thể thực hiện lại từ đầu trên một lần thử **có giới hạn**, nhưng phải đọc lại tồn kho vì điều kiện đã có thể thay đổi.

### 7.2. Minh họa hai client tranh nhau sản phẩm cuối

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    A->>R: WATCH inventory
    B->>R: WATCH inventory
    A->>R: GET inventory
    R-->>A: 1
    B->>R: GET inventory
    R-->>B: 1
    A->>R: MULTI / DECR / EXEC
    R-->>A: [0]
    B->>R: MULTI / DECR / EXEC
    R-->>B: null (watch conflict)
    Note over B: Đọc lại, không bán khi stock = 0
```

Điểm bảo vệ nằm ở việc **một client sửa key đã watch làm lượt EXEC của client kia bị hủy trước khi queue chạy**. Không phải hai worker cùng có “khóa độc quyền” từ lúc `WATCH`.

### 7.3. WATCH không tự chứng minh mọi lệnh đều an toàn

WATCH bảo vệ khỏi thay đổi do client khác đối với **những key được theo dõi** trước `EXEC`. Nó không:

- Chặn tất cả client khác đọc/ghi trong lúc đang WATCH.
- Kiểm tra điều kiện với key bạn **quên WATCH**.
- Tự phát hiện một giá trị không thể parse thành số nếu chính ứng dụng không kiểm tra.
- Rollback khi một lệnh sai kiểu trong lúc `EXEC` đang chạy.
- Bảo đảm không có request retry gây tăng/trừ thêm lần thứ hai.

Theo tài liệu Redis, việc key đang WATCH bị thay đổi hoặc bị xóa/hết hạn cũng có thể làm `EXEC` hủy; từ Redis **6.0.9**, key expire được tính là thay đổi làm hủy transaction.

## 8. UNWATCH và trạng thái connection

`UNWATCH` hủy việc theo dõi những key đã `WATCH` nhưng **không bắt đầu transaction** và không ghi dữ liệu:

```redis
WATCH demo:tx:inventory:sku1
GET demo:tx:inventory:sku1
UNWATCH
```

Sau `UNWATCH`, client không còn dùng cơ chế conflict detection của lần WATCH đó. Việc gọi `EXEC` sau một `MULTI` mới không kiểm tra các thay đổi đối với những key đã bỏ WATCH.

Những điểm cần nhớ:

- `WATCH` được thiết lập trên **connection**, không phải trong một đối tượng Java dùng được tùy tiện giữa các connection.
- `EXEC` hoặc `DISCARD` làm kết thúc phạm vi WATCH của transaction tương ứng.
- Khi điều kiện nghiệp vụ không thỏa trước `MULTI`, nên `UNWATCH` để tránh giữ trạng thái theo dõi ngoài ý muốn.
- Thường không được phát `WATCH` mới **bên trong** `MULTI` đã bắt đầu; hãy làm trước.
- Nếu client dùng connection pool, callback transaction phải sử dụng cùng kết nối cho WATCH/đọc/MULTI/EXEC; không giữ connection hoặc WATCH state sang request khác.

## 9. Phân biệt hai cách “hủy giao dịch”

| Tình huống | Hàng đợi đã chạy? | Dữ liệu có thay đổi bởi các lệnh của transaction? | Có rollback không? |
| --- | --- | --- | --- |
| `DISCARD` trước `EXEC` | Chưa | Không | Không cần |
| Lỗi queue-time → `EXECABORT` | Chưa | Không | Không cần |
| `WATCH` conflict → `EXEC` null | Chưa | Không | Không cần |
| Runtime `WRONGTYPE` trong `EXEC` | Các lệnh khác vẫn có thể đã chạy | **Có thể có** | **Không** |
| Mất response `EXEC` sau khi server chạy | Có thể đã chạy | **Không xác định từ phía client** | Không tự khôi phục |

Ba trường hợp đầu có thể được gọi là **transaction bị abort trước khi ghi**, khác hoàn toàn với một cơ chế undo những ghi đã thành công ở trường hợp thứ tư.

## 10. Tính nguyên tử của Lua script: mạnh về cô lập, vẫn không rollback

Redis cho phép dùng `EVAL` hoặc Redis Functions để thực hiện một khối logic trên máy chủ. Trong thời gian chạy, một script đồng bộ không cho các lệnh từ client khác chen ngang giữa những lệnh Redis do script thực hiện.

```redis
EVAL "return redis.call('INCR', KEYS[1])" 1 demo:tx:lua:counter
```

Đây là phép tăng trong script. Giá trị lớn nhất của Lua so với Java và Redis Integer cần được kiểm soát riêng khi xử lý các số rất lớn.

### 10.1. Script lỗi sau khi ghi vẫn có thể để lại thay đổi

Ví dụ minh họa:

```redis
DEL demo:tx:lua:partial
EVAL "redis.call('SET', KEYS[1], 'hello'); return redis.call('LPUSH', KEYS[1], 'x')" 1 demo:tx:lua:partial
GET demo:tx:lua:partial
```

`EVAL` phát sinh lỗi `WRONGTYPE` khi `LPUSH` tác động lên String do `SET` vừa ghi, nhưng `GET` sau đó **vẫn trả `"hello"`**. Redis **không rollback** `SET` vì script kết thúc bằng lỗi.

Đây là sự khác biệt giữa:

- **Atomic execution/isolation:** không có lệnh client khác xen giữa phần `SET` và `LPUSH` bên trong script.
- **All-or-nothing failure semantics:** khi `LPUSH` lỗi, `SET` không tự bị hoàn tác.

Kể cả khi dùng `redis.pcall` trong Lua để bắt lỗi rồi tự quyết định nhánh xử lý, nó **không tự sinh undo log**. Đặc biệt các lỗi không lường trước như giới hạn bộ nhớ, sai kiểu dữ liệu, sai đối số hoặc lỗi logic sau một bước ghi cần được xem xét trước khi phát hành production.

### 10.2. Nguyên tắc viết script an toàn hơn

Với một thao tác yêu cầu thay đổi nhiều giá trị theo điều kiện:

1. Kiểm tra input, định dạng số và ý nghĩa các key.
2. **Đọc toàn bộ dữ liệu cần xét** và xác minh kiểu dữ liệu/điều kiện trước khi bắt đầu ghi.
3. Tính toán giá trị mới và kiểm tra min/max, số nguyên lớn hoặc overflow.
4. Chỉ khi mọi điều kiện đã hợp lệ mới thực hiện các lệnh ghi.
5. Kiểm tra kết quả, ghi nhận request ID khi cần chống trùng, và chuẩn bị cơ chế đối soát nếu xảy ra lỗi không thể loại trừ.

Không có gì trong `EVAL` làm những lỗi **sau khi ghi** trở nên vô hại. Tính đúng đắn phụ thuộc vào thiết kế script và dữ liệu.

## 11. Ví dụ Lua: chuyển điểm có kiểm tra trước khi ghi

Giả sử mỗi tài khoản được biểu diễn bằng **một Redis String chứa số nguyên không âm**, không phải một Hash hoặc chuỗi bất kỳ. Nghiệp vụ chỉ chấp nhận chuyển điểm khi:

- Hai key khác nhau và đều tồn tại.
- Cả hai giá trị là số nguyên hợp lệ trong miền điểm ứng dụng.
- Số điểm chuyển là số nguyên dương.
- Tài khoản nguồn đủ điểm, tài khoản đích không vượt trần.

Đây là một cách giảm rủi ro partial update bằng **validate trước, write sau** trong cùng một Lua script:

```lua
-- KEYS[1] = demo:tx:{group1}:from
-- KEYS[2] = demo:tx:{group1}:to
-- ARGV[1] = amount, vi du "30"
--
-- Gioi han diem minh hoa: 0..1000000000.
-- Khong dung script nay nhu he thong thanh toan thuc.

if KEYS[1] == KEYS[2] then
    return redis.error_reply("source and destination must differ")
end

local amount = tonumber(ARGV[1])
if not amount or amount ~= math.floor(amount)
   or amount <= 0 or amount > 1000000000 then
    return redis.error_reply("invalid amount")
end

-- GET tra nil neu thieu key; neu sai kieu se loi truoc luc ghi.
local fromText = redis.call("GET", KEYS[1])
local toText = redis.call("GET", KEYS[2])
if not fromText or not toText then
    return redis.error_reply("missing account")
end

local from = tonumber(fromText)
local to = tonumber(toText)
if not from or not to or from ~= math.floor(from)
   or to ~= math.floor(to) or from < 0 or to < 0
   or from > 1000000000 or to > 1000000000 then
    return redis.error_reply("invalid account balance")
end

if from < amount then
    return redis.error_reply("insufficient points")
end
if to + amount > 1000000000 then
    return redis.error_reply("destination limit exceeded")
end

-- Chi bat dau ghi sau khi moi dieu kien da hop le.
redis.call("DECRBY", KEYS[1], tostring(amount))
redis.call("INCRBY", KEYS[2], tostring(amount))
return {from - amount, to + amount}
```

Có thể chạy thử trong ứng dụng Java hoặc bằng `EVAL`, với script được truyền qua công cụ/client theo cách phù hợp. Ví dụ key nguồn và đích cùng hash tag `{group1}` để đáp ứng yêu cầu **cùng hash slot** trong Redis Cluster:

```redis
SET demo:tx:{group1}:from 100
SET demo:tx:{group1}:to 40
```

Sau khi gọi script với `amount=30`, kết quả nghiệp vụ mong đợi là nguồn `70` và đích `70`.

### 11.1. Script an toàn hơn nhưng không có rollback thực sự

Tại sao ví dụ kiểm tra trần số nhỏ? Redis `INCRBY`/`DECRBY` dùng số nguyên signed 64-bit, còn số trong Lua Redis được xử lý theo dạng number có giới hạn biểu diễn chính xác. Với điểm ứng dụng được giới hạn ở 1 tỷ, script tránh những vấn đề cộng số rất lớn trong **phạm vi ví dụ**; không ngụ ý mọi giá trị int64 đều an toàn khi tính qua Lua number.

Các giới hạn còn lại:

- Lỗi hạ tầng, thiếu bộ nhớ hoặc lỗi phát sinh **sau lệnh ghi đầu tiên** vẫn có thể để lại tác động từng phần; Redis không tự rollback script.
- Nếu không cẩn thận kiểm tra điều kiện, script vẫn có thể ghi sai nghiệp vụ dù không bị client khác chen vào.
- Nếu response mất sau khi Redis thực thi, gọi lại script **có thể chuyển thêm 30 điểm lần thứ hai**.
- Nếu hai key nằm ở **hai slot khác nhau** trong Redis Cluster, không thể giả định một script trên node đơn sẽ cập nhật nguyên tử cả hai.
- Nếu cần tính chính xác tài chính/đối soát nhiều hệ thống, cần nguồn sự thật, chứng từ và giao dịch phù hợp bên ngoài ví dụ.

**Mấu chốt:** cơ chế tốt không phải “ghi rồi cầu Redis tự hoàn tác”, mà là **kiểm tra đủ điều kiện trước khi bắt đầu các ghi không thể rollback**.

## 12. Idempotency: tránh chạy cùng yêu cầu hai lần

Giả sử Java gửi:

```text
Request: transfer-id = tx-901, from = A, to = B, amount = 30
Client -> Redis: EVAL transfer script
Redis thực thi A -= 30, B += 30
Response bị mất do timeout
Client tự retry EVAL
Redis thực thi A -= 30, B += 30 một lần nữa
```

Từng lần thực thi có thể đúng theo quy tắc Redis và không bị chen ngang. Nhưng nghiệp vụ muốn **mỗi transfer-id chỉ được áp dụng một lần**. Đây là vấn đề *idempotency*, khác với isolation.

### 12.1. Một định danh ổn định cho yêu cầu

Ứng dụng nên có **operation ID** duy nhất trong phạm vi nghiệp vụ, và giữ nguyên qua tất cả lần retry:

```text
requestId = transfer:tx-901
from = account:A
to = account:B
amount = 30
```

Không tạo UUID mới cho mỗi lần gọi Redis khi chúng thuộc **cùng một yêu cầu**. Ngược lại, không tái sử dụng request ID cho một payload khác; khi phát hiện ID trùng nhưng nội dung khác, hệ thống nên từ chối.

### 12.2. Marker phải đi cùng logic ghi

Một mẫu dễ lỗi:

```text
SET marker:tx-901 done NX EX 86400
if OK:
    DECRBY account:A 30
    INCRBY account:B 30
```

Nếu process chết ngay sau `SET marker` mà chưa thực hiện chuyển, retry thấy marker và bỏ qua: **thiếu chuyển điểm**. Nếu đổi thứ tự thành ghi trước rồi đánh marker sau, process có thể chết sau ghi và retry **chuyển thêm lần nữa**.

Có thể đưa việc kiểm tra marker, kiểm tra số dư, ghi hai tài khoản và lưu marker vào một Lua/Function **được thiết kế và thử lỗi cẩn thận**, nhưng cần hiểu:

- Lua vẫn **không có rollback** nếu lỗi sau bước ghi.
- Marker có TTL; hết TTL cho phép replay cùng ID nếu không có lớp bảo vệ bền vững.
- Phải kiểm tra marker trùng payload và đáp ứng cùng hash slot trong Cluster.
- Failover/replication/persistence có thể yêu cầu đối soát và khôi phục.

Với giao dịch tài chính hoặc hàng đợi cần exactly-once, **database transaction và idempotency ledger** thường phù hợp làm nguồn sự thật hơn; Redis có thể dùng để cache trạng thái và giảm tải.

## 13. Pipeline không phải MULTI/EXEC

*Pipelining* cho phép gửi nhiều lệnh Redis mà không phải chờ phản hồi của từng lệnh, giúp giảm round-trip. Nhưng **pipeline đơn thuần không biến các lệnh thành một transaction cô lập**.

```text
Pipeline thuần:
    Client A gửi INCR a
    Client A gửi INCR b
    Client B có thể được xử lý giữa các lệnh A

MULTI/EXEC:
    Client A queue INCR a, INCR b
    Client A gọi EXEC
    Redis chạy INCR a rồi INCR b liên tiếp
    Không có lệnh client khác chen giữa khi EXEC đang chạy
```

| Đặc tính | Pipeline | MULTI/EXEC | Lua/Function |
| --- | --- | --- | --- |
| Mục tiêu chính | Giảm chi phí round-trip | Cô lập nhóm lệnh khi thực thi | Logic có điều kiện trên server |
| Lệnh có thể bị client khác xen giữa | **Có thể** | Không trong lúc `EXEC` đang chạy | Không trong lúc script/function chạy |
| Đọc kết quả giữa các bước để quyết định bước sau | Thường không trong batch đã gửi | Không, lệnh queue trước `EXEC` | Có, ngay trong script |
| Rollback runtime error | Không | **Không** | **Không** |
| Cần xử lý timeout và retry | Có | Có | Có |

Một số client triển khai transaction kết hợp pipeline nhằm tiết kiệm round-trip; cần đọc API thực tế thay vì thấy tên “pipeline” hoặc “transaction pipeline” rồi tự suy ra bảo đảm của server.

## 14. Tính nguyên tử không đồng nghĩa durability

Một transaction có thể đã được Redis primary thực thi và trả kết quả thành công, nhưng nếu primary chết trước khi dữ liệu được ghi bền hoặc đồng bộ tới replica sẽ lên primary tiếp theo, các cập nhật gần nhất vẫn có nguy cơ mất.

Các cơ chế liên quan:

| Cơ chế | Bảo vệ điều gì | Không tự bảo vệ điều gì |
| --- | --- | --- |
| `MULTI/EXEC` | Không cho các lệnh khác chen vào giữa hàng đợi khi thực thi | Không rollback runtime error, không chống retry trùng |
| `WATCH` | Hủy trước khi chạy nếu key theo dõi bị thay đổi | Không đảm bảo lưu bền sau crash |
| AOF | Ghi lại các thao tác để phục hồi theo cấu hình | Không bảo đảm mỗi ghi đã ack đều được fsync ngay |
| RDB | Snapshot dữ liệu ở những thời điểm nhất định | Có thể mất ghi kể từ snapshot mới nhất |
| Replication | Sao chép dữ liệu từ primary tới replica | Thường bất đồng bộ; có thể có lag |
| `WAIT` | Chờ các replica xác nhận đã nhận lệnh ghi theo yêu cầu | Không tự biến hệ thống thành đồng bộ mạnh hay rollback/consensus |

Redis ghi transaction vào AOF với định dạng/nhóm giúp phát hiện tình trạng AOF bị cắt giữa transaction; khi phát hiện AOF không hoàn chỉnh lúc khởi động, có cơ chế kiểm tra/sửa để loại phần chưa hoàn tất. Đây là **hành vi phục hồi log**, không phải rollback logic nghiệp vụ do `WRONGTYPE` trong `EXEC`.

### 14.1. Timeout không nói rõ đã commit chưa

Kịch bản:

```mermaid
sequenceDiagram
    participant A as API Java
    participant R as Redis primary
    A->>R: EXEC [DECR A, INCR B]
    Note over R: Hai lệnh chạy
    R--xA: Mất phản hồi do mạng
    Note over A: Timeout - kết quả không xác định
    A->>R: Retry cùng nghiệp vụ (nếu không có ID)
    Note over R: Có thể thực thi lần nữa
```

Client **không được** suy từ timeout rằng Redis chắc chắn chưa chạy gì. Ngược lại, một phản hồi `EXEC` nhận được không khẳng định đã bền vững trên mọi replica. Trạng thái cần được kiểm tra bằng request ID, nguồn dữ liệu chuẩn và quy trình recovery.

### 14.2. Atomicity ở Redis Cluster

Redis Cluster chia Redis key thành nhiều **hash slot**. Một transaction hoặc Lua script thao tác nhiều key phải đáp ứng các ràng buộc cùng slot khi server yêu cầu; không thể dùng `MULTI` để tạo một giao dịch nguyên tử xuyên mọi shard.

Ví dụ hai khóa có chung hash tag:

```text
bank:{customer-group}:A
bank:{customer-group}:B
```

Sẽ thuộc cùng slot trong cluster. Nhưng ép quá nhiều key vào một hash tag có thể tạo hotspot. Nếu nghiệp vụ cần giao dịch xuyên các shard, phải dùng kiến trúc phù hợp thay vì giả định Redis hỗ trợ distributed transaction/Rollback như một RDBMS.

## 15. Java: xử lý WATCH, EXEC và lỗi rõ ràng

Ví dụ thiết kế một adapter **độc lập với phiên bản Jedis/Lettuce/Spring Data Redis**. Lý do không gắn cứng vào một chữ ký thư viện là quản lý connection, kiểu kết quả và timeout khác nhau giữa client. Các phương thức dưới đây đại diện cho lệnh Redis; khi triển khai thật, adapter phải giữ **cùng một connection**.

```java
import java.util.List;
import java.util.Objects;

public final class InventoryReservation {

    public interface RedisTxSession extends AutoCloseable {
        void watch(String key);      // WATCH key
        String get(String key);      // GET key
        void multi();                // MULTI
        void decrement(String key);  // DECR key -> QUEUED
        ExecOutcome exec();          // EXEC
        void unwatch();              // UNWATCH
        void discard();              // DISCARD, neu MULTI da mo
        @Override void close();
    }

    public interface SessionFactory {
        RedisTxSession open();
    }

    public record ExecOutcome(
            boolean watchConflict,
            List<Object> replies) {
    }

    private final SessionFactory sessions;
    private static final int MAX_ATTEMPTS = 5;

    public InventoryReservation(SessionFactory sessions) {
        this.sessions = Objects.requireNonNull(sessions);
    }

    public boolean reserveOne(String inventoryKey) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try (RedisTxSession tx = sessions.open()) {
                tx.watch(inventoryKey);

                String raw = tx.get(inventoryKey);
                if (raw == null) {
                    tx.unwatch();
                    return false;
                }

                long current;
                try {
                    current = Long.parseLong(raw);
                } catch (NumberFormatException e) {
                    tx.unwatch();
                    throw new IllegalStateException("Invalid stock", e);
                }

                if (current <= 0) {
                    tx.unwatch();
                    return false;
                }

                tx.multi();
                tx.decrement(inventoryKey); // QUEUED, chua tru

                ExecOutcome outcome = tx.exec();
                if (outcome.watchConflict()) {
                    // EXEC null: khong co lenh nao trong transaction da chay.
                    continue;
                }
                if (outcome.replies() == null
                        || outcome.replies().size() != 1
                        || !(outcome.replies().get(0) instanceof Long)) {
                    throw new IllegalStateException("Unexpected EXEC result");
                }
                return true;
            }
        }
        throw new IllegalStateException("Too much contention");
    }
}
```

### 15.1. Bản chất của ví dụ

- `WATCH` theo dõi stock; `GET` đọc **trước `MULTI`** để ứng dụng xác thực.
- `DECR` nằm trong `MULTI` và chưa chạy trước `EXEC`.
- Khi `EXEC` trả null do conflict, **không có phép trừ nào trong lượt đó được áp dụng**, nên có thể thử lại sau khi đọc dữ liệu mới.
- Nếu `EXEC` trả một mảng có lỗi runtime, **không** được coi là thành công. Adapter phải bộc lộ lỗi rõ ràng, không đổi error thành giá trị hợp lệ.
- Mỗi lượt có một session trên cùng connection; đóng session khi xong.

Ví dụ này chỉ giữ đúng bất biến **“không trừ xuống âm vì hai client đồng thời tranh tồn kho”** khi mọi writer khác tuân thủ một mô hình cập nhật tương thích. Nếu một service khác dùng `SET stock 100` tùy tiện hoặc có tác động database bên ngoài, vẫn cần logic tích hợp.

### 15.2. Những phần bắt buộc của adapter production

Đoạn code trên là mô hình luồng điều khiển, **không phải adapter Redis đã triển khai**. Khi dùng thư viện thật cần:

1. Bảo đảm WATCH/GET/MULTI/DECR/EXEC trên cùng connection và không chia sẻ connection đang transaction với request khác.
2. Phân biệt kết quả `EXEC` **null do WATCH** với **lỗi giao thức, timeout hoặc mất connection**.
3. Map từng phần tử kết quả `EXEC` đúng theo kiểu client.
4. Xử lý exception giữa `MULTI` và `EXEC` bằng `DISCARD` khi còn connection sử dụng được; không tái sử dụng một connection còn transaction chưa hoàn tất.
5. Cấu hình retry **chỉ cho xung đột xác định chưa ghi**. Với lỗi mạng sau `EXEC`, cần request ID hoặc xác minh từ nguồn; không tự retry phép trừ.
6. Có ngưỡng thử lại, backoff và đo contention; không spin vô hạn trên hot key.

**Lưu ý về tình huống exception khi `EXEC` mất response:** không thể phân biệt watch conflict với transaction đã chạy chỉ từ exception. Luồng Java trong ví dụ dành cho kết quả `EXEC` mà adapter đã phân loại rõ, không cho phép adapter tự coi mọi exception là conflict.

## 16. Kiểm thử có thể tái hiện: so sánh bốn tình huống

Mọi thử nghiệm nên dùng key `demo:tx:` hoặc `test:tx:` trong Redis cô lập. Các đoạn sau là **những kịch bản độc lập**; không dùng dữ liệu của kịch bản này để suy giá trị ban đầu của kịch bản khác.

### 16.1. Kịch bản A — DISCARD không thực thi

```redis
SET test:tx:a 10
MULTI
INCRBY test:tx:a 5
DISCARD
GET test:tx:a
```

**Mong đợi:** `"10"`. Lệnh `INCRBY` chỉ được queue rồi bị bỏ, không cần rollback.

### 16.2. Kịch bản B — EXECABORT do lỗi queue-time

```text
> DEL test:tx:b
> MULTI
OK
> INCR test:tx:b extra
(error) ERR wrong number of arguments for 'incr' command
> SET test:tx:b 100
QUEUED
> EXEC
(error) EXECABORT Transaction discarded because of previous errors.
> EXISTS test:tx:b
(integer) 0
```

**Mong đợi:** `test:tx:b` vẫn chưa tồn tại (nếu không có client khác ghi). Lệnh `SET` được queue nhưng không được thực thi vì transaction đã bị abort.

### 16.3. Kịch bản C — Lỗi runtime không rollback

```redis
DEL test:tx:c
MULTI
SET test:tx:c plain-string
LPUSH test:tx:c element
GET test:tx:c
EXEC
```

**Mong đợi:** mảng `[OK, WRONGTYPE, "plain-string"]`; `GET test:tx:c` sau đó vẫn trả chuỗi. Trường hợp này chứng minh lệnh thành công không bị hoàn tác.

### 16.4. Kịch bản D — WATCH conflict hủy trước khi chạy

**Connection A:**

```redis
SET test:tx:d 5
WATCH test:tx:d
GET test:tx:d
```

**Connection B:** chạy sau khi A `WATCH` nhưng trước khi A `EXEC`:

```redis
SET test:tx:d 10
```

**Connection A** tiếp tục trên cùng connection:

```redis
MULTI
DECR test:tx:d
EXEC
```

**Mong đợi:** `EXEC` trả null do watch conflict; `test:tx:d` vẫn bằng `10` (nếu không có client khác ghi). Lệnh `DECR` của A không chạy. Đây là **abort trước khi ghi**, không phải rollback của phép trừ.

### 16.5. Kịch bản E — Lua lỗi sau ghi

```redis
DEL test:tx:lua
EVAL "redis.call('SET', KEYS[1], 'alpha'); return redis.call('LPUSH', KEYS[1], 'beta')" 1 test:tx:lua
GET test:tx:lua
```

**Mong đợi:** script báo `WRONGTYPE`, nhưng `GET` vẫn trả `"alpha"` vì lệnh `SET` đã chạy. Cũng như transaction, script không được dùng để giả định rollback.

### 16.6. Kịch bản F — Concurrent increments không mất cập nhật

Khởi tạo:

```redis
SET test:tx:counter 0
```

Cho nhiều worker gửi tổng cộng 100 lệnh `INCR test:tx:counter` độc lập, xác nhận **mỗi lệnh được thực thi đúng một lần**. Kết quả cuối mong đợi là `100`. Nếu chỉ gửi `GET` rồi `SET` bằng nhiều worker, bạn có thể quan sát lost update.

Tuy nhiên, nếu một yêu cầu `INCR` timeout và bạn không biết nó đã chạy hay chưa, **không thể tự kết luận** tổng lệnh thực thi là 100. Đó là bài kiểm thử retry/idempotency riêng, không phải phép thử nguyên tử của `INCR`.

## 17. Bảng lựa chọn công cụ theo yêu cầu

| Nhu cầu | Công cụ nên xem xét | Lưu ý về rollback |
| --- | --- | --- |
| Tăng một bộ đếm | `INCR`/`INCRBY` | Một lệnh nguyên tử, nhưng retry có thể cộng thêm |
| Đặt một khóa khi chưa tồn tại | `SET ... NX` | Kiểm tra–ghi trong một lệnh; không phải khóa toàn hệ thống |
| Thực thi nhiều lệnh liên tiếp không bị xen kẽ | `MULTI`/`EXEC` | **Không rollback lỗi runtime** |
| Đọc giá trị, kiểm tra rồi cập nhật nếu chưa ai sửa | `WATCH` + `MULTI`/`EXEC` | Xung đột hủy trước chạy; phải retry có giới hạn |
| Logic có nhánh và nhiều thao tác trên Redis | Lua/Redis Function | Cô lập thực thi; **không rollback khi lỗi sau ghi** |
| Giảm round-trip cho các lệnh độc lập | Pipeline | **Không có isolation** nếu không kèm transaction |
| Ghi sự kiện nghiệp vụ chỉ một lần dù retry | Request ID + cơ chế idempotency chính xác | Không có sẵn từ transaction Redis |
| Chuyển tiền và đối soát với database khác | Database transaction/ledger, outbox hoặc saga | Không dùng Redis MULTI như giao dịch phân tán |
| Tăng khả năng phục hồi khi primary hỏng | Persistence, replication, backup | Không thay thế rollback logic hay idempotency |

### 17.1. Câu hỏi “mình thật sự cần bảo đảm nào?”

Trước khi chọn công cụ, hãy mô tả bất biến bằng một câu:

- “Mỗi lượt xem làm tăng bộ đếm thêm đúng một” → cần xác định cả tính duy nhất sự kiện, không chỉ `INCR`.
- “Không bao giờ bán quá lượng tồn kho” → cần check-and-update nguyên tử hoặc script/transaction phù hợp.
- “Đã trừ điểm A thì chắc chắn cộng điểm B” → cần xác thực mọi điều kiện trước ghi, đánh giá lỗi hạ tầng và có đối soát.
- “Đã ack message thì chắc chắn ghi DB” → phải phối hợp transaction ngoài Redis và trạng thái message, không chỉ `XACK`.
- “Dữ liệu đã ghi không mất sau crash” → phụ thuộc durability/persistence/replication, không chỉ `EXEC`.

Định nghĩa yêu cầu trước giúp tránh chọn một tính năng đúng tên nhưng sai bảo đảm.

## 18. Rủi ro riêng với transaction dài và hot key

Redis thực thi hàng đợi `EXEC` và script trên server mà không chen lệnh client khác giữa các bước của chúng. Điều này có lợi cho isolation nhưng đồng thời có **chi phí chặn những yêu cầu khác** nếu transaction/script quá lớn.

Một transaction queue hàng trăm nghìn lệnh hoặc script chạy vòng lặp nặng có thể:

- Làm độ trễ P95/P99 của client khác tăng.
- Tăng thời gian chờ response, dễ gây timeout.
- Giữ nhiều thao tác trong hàng đợi ở phía connection.
- Gây áp lực ghi AOF/replication và tiêu thụ CPU.
- Khiến cơ chế retry thiếu thận trọng làm tăng tải hơn nữa.

**Đừng biến mọi công việc batch lớn thành một transaction duy nhất** chỉ để tránh interleave. Hãy phân tích mức cô lập thật sự cần và chia công việc thành batch có kiểm soát khi hợp đồng nghiệp vụ cho phép.

Trong `WATCH` dưới tải tranh chấp cao, nhiều client có thể liên tục bị abort rồi retry. Cần giới hạn số lần thử, theo dõi tỷ lệ xung đột và cân nhắc dùng một lệnh nguyên tử sẵn có hoặc Lua ngắn nếu phù hợp.

## 19. Quan sát và chẩn đoán sự cố

| Tín hiệu | Có thể biểu thị | Hướng xử lý |
| --- | --- | --- |
| `EXECABORT` | Lỗi khi queue command | Xem lỗi của từng lệnh trước `EXEC` |
| `EXEC` trả null | `WATCH` thấy key thay đổi/expire | Đọc lại dữ liệu, thử lại có giới hạn |
| Một phần tử kết quả `EXEC` là `WRONGTYPE` | Lệnh hợp lệ nhưng dữ liệu sai kiểu lúc chạy | Kiểm tra tác động các lệnh khác; không coi đã rollback |
| Lua trả `WRONGTYPE` sau khi ghi | Script đã có thể thay đổi dữ liệu | Đối soát trạng thái; chuyển kiểm tra lên trước ghi |
| Request timeout sau `EXEC` | Không biết transaction đã chạy hay chưa | Request ID, idempotency, truy vấn nguồn xác thực |
| Nhiều `WATCH` abort liên tiếp | Hot key/contended key | Backoff, rút ngắn logic, cân nhắc công cụ khác |
| Dữ liệu lệch sau failover | Replication/persistence chưa theo kịp | Kiểm tra cấu hình, sự cố và đối soát |
| Dữ liệu bị nhân đôi | Retry không idempotent | Event ID và ledger chống trùng |

Các metric hữu ích:

- Số transaction thành công, `EXECABORT`, WATCH conflict và runtime errors.
- Latency của `EXEC` và script, nhất là P95/P99.
- Tỷ lệ retry và phân loại nguyên nhân retry.
- Số lần phát hiện trạng thái partial update sau lỗi runtime.
- Độ trễ replication/persistence khi yêu cầu durability cao.
- Số yêu cầu cùng tranh chấp trên một hot key.

Không đưa token truy cập, giá trị tài khoản nhạy cảm hoặc payload bảo mật vào log. Có thể ghi **operation ID**, loại thao tác, lỗi và trạng thái xử lý theo cơ chế ẩn dữ liệu phù hợp.

## 20. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “Transaction Redis = SQL transaction, lỗi ở đâu cũng rollback” | Redis **không rollback** lỗi runtime trong `EXEC` |
| “`QUEUED` nghĩa lệnh đã thay đổi dữ liệu” | Lệnh chỉ nằm trong hàng đợi cho tới `EXEC` |
| “`EXEC` trả phản hồi là tất cả lệnh đều thành công” | Phản hồi có thể chứa **lỗi ở từng phần tử** |
| “`DISCARD` sau `EXEC` sẽ hoàn tác” | `DISCARD` chỉ hủy **lệnh chưa thực thi** |
| “`WATCH` khóa key, client khác không được ghi” | `WATCH` là **optimistic locking**, không chặn ghi |
| “WATCH conflict và runtime error đều là rollback” | Conflict hủy trước khi chạy; runtime error có thể để lại ghi |
| “Lua atomic nghĩa là script lỗi sẽ undo” | Script không bị xen lệnh nhưng **không undo ghi đã chạy** |
| “Pipeline bảo đảm nhiều lệnh không bị xen kẽ” | Pipeline thuần chủ yếu giảm round-trip |
| “Lỗi timeout nghĩa là lệnh chưa chạy” | Có thể lệnh đã chạy và chỉ mất response |
| “`INCR` nguyên tử thì event sẽ chỉ tăng một lần” | Event bị retry có thể làm tăng nhiều lần |
| “`EXEC` thành công nghĩa đã bền vững trên mọi replica” | Durability là bài toán riêng |
| “MULTI có thể cập nhật nguyên tử mọi slot Redis Cluster” | Multi-key transaction chịu ràng buộc slot |

## 21. Bài tập tự kiểm tra

### Bài 1 — QUEUED

Chạy `MULTI`, `INCR counter` và chưa gửi `EXEC`. Client khác đọc `counter` sẽ thấy giá trị mới hay cũ?

**Đáp án:** Thấy giá trị cũ nếu chưa có thao tác ghi khác. `INCR` mới chỉ được queue, chưa chạy.

### Bài 2 — EXECABORT

Trong `MULTI`, một lệnh sai số tham số bị từ chối, lệnh `SET x 1` sau đó được queue. `EXEC` sẽ làm gì trên Redis hiện đại?

**Đáp án:** Trả `EXECABORT`, không thực thi bất kỳ lệnh đã queue nào trong transaction đó.

### Bài 3 — Runtime WRONGTYPE

```redis
MULTI
SET x "hello"
LPUSH x "a"
SET y "done"
EXEC
```

**Câu hỏi:** Giá trị cuối của `x` và `y` là gì?

**Đáp án:** `x` là String `"hello"`; `LPUSH` lỗi `WRONGTYPE`; `y` vẫn được ghi `"done"`. Không có rollback cho `SET`.

### Bài 4 — DISCARD

`MULTI` → `INCR c` → `DISCARD`. Đã tăng `c` chưa?

**Đáp án:** Chưa. `DISCARD` xóa hàng đợi trước thực thi.

### Bài 5 — WATCH conflict

Client A `WATCH stock` rồi đọc `stock=2`. Client B đổi `stock=1` trước khi A gửi `EXEC`. A có được chạy `DECR stock` đã queue không?

**Đáp án:** Không; `EXEC` của A trả null, transaction bị hủy trước khi lệnh ghi chạy.

### Bài 6 — WATCH không hoàn tác runtime error

A `WATCH` hai key, không có client khác thay đổi, nhưng khi `EXEC` chạy thì một lệnh `INCR` gặp giá trị String không phải số.

**Câu hỏi:** WATCH có rollback những lệnh còn lại không?

**Đáp án:** Không. WATCH chỉ kiểm tra xung đột trước thực thi; lỗi runtime vẫn có thể để lại các ghi khác.

### Bài 7 — Lua

Một script thực hiện `SET x 1` rồi `LPUSH x a` và nhận `WRONGTYPE`. Có thể cho rằng `x` giữ giá trị trước script không?

**Đáp án:** Không. `x` có thể đã là String `"1"` vì lệnh `SET` thành công trước khi lỗi.

### Bài 8 — Retry

Client gửi `INCRBY points 5`, server thực thi nhưng response mất. Client tự retry. Khi cả hai lần chạy, points tăng bao nhiêu?

**Đáp án:** Tăng `10`. Nguyên tử của từng lệnh không ngăn cùng nghiệp vụ được áp dụng hai lần.

### Bài 9 — Chuyển điểm

Bạn cần chuyển 20 điểm giữa hai Redis keys nhưng tài khoản đích đang lưu chuỗi không phải số. Vì sao `MULTI DECRBY A 20; INCRBY B 20; EXEC` không đủ an toàn?

**Đáp án:** `DECRBY A` có thể chạy thành công, `INCRBY B` lỗi runtime, Redis không rollback A. Cần kiểm tra điều kiện trước ghi, cân nhắc script và idempotency/đối soát.

### Bài 10 — Pipeline

Một client gửi `INCR a` và `INCR b` trong pipeline. Có chắc chắn không có lệnh của client khác xen giữa?

**Đáp án:** Không. Pipeline không tự cung cấp isolation như `EXEC`.

### Bài 11 — Durability

`EXEC` trả kết quả thành công. Có thể khẳng định replica mới luôn chứa transaction ấy sau failover ngay lập tức?

**Đáp án:** Không. Redis replication thường bất đồng bộ; kết quả còn phụ thuộc persistence và trạng thái failover.

### Bài 12 — Chọn cơ chế

Yêu cầu: “Chỉ trừ stock khi còn hàng, có 20 worker tranh cùng sản phẩm”. Nên dùng `GET` rồi `DECR` rời rạc, hay `WATCH`/`MULTI`/`EXEC` (hoặc Lua có điều kiện)?

**Đáp án:** Dùng thao tác kiểm tra–ghi có bảo vệ đồng thời như WATCH transaction hoặc Lua/Function; `GET` rồi `DECR` rời rạc dễ vượt lượng tồn. Khi nhận WATCH conflict, phải đọc lại và thử lại có giới hạn.

## 22. Checklist khi thiết kế giao dịch Redis

- [ ] Đã mô tả rõ bất biến nghiệp vụ cần giữ và phạm vi key liên quan.
- [ ] Đã phân biệt **một lệnh nguyên tử** với **nhiều lệnh trong `MULTI`/`EXEC`**.
- [ ] Đã hiểu `MULTI` chỉ queue, `EXEC` mới chạy; kết quả `QUEUED` không phải cập nhật thành công.
- [ ] Đã xử lý lỗi queue-time `EXECABORT` riêng với lỗi runtime trong mảng `EXEC`.
- [ ] Không kỳ vọng Redis rollback những lệnh đã chạy thành công khi lệnh khác lỗi.
- [ ] Không dùng `DISCARD` làm cơ chế undo sau `EXEC`.
- [ ] Với `WATCH`, đã đọc dữ liệu trước `MULTI` và giữ cùng connection đến `EXEC`.
- [ ] Chỉ retry tự động khi xác định chắc chắn transaction chưa ghi, như WATCH conflict.
- [ ] Với Lua/Function, đã kiểm tra input, kiểu dữ liệu, trần số và điều kiện trước khi ghi.
- [ ] Đã xét lỗi không lường trước sau bước ghi đầu tiên, vì Lua cũng không có rollback.
- [ ] Đã phân biệt pipeline (tối ưu mạng) và transaction (cô lập thực thi).
- [ ] Đã thiết kế request/event ID ổn định và cơ chế chống xử lý trùng cho thao tác không idempotent.
- [ ] Không coi timeout là bằng chứng thao tác chưa chạy, hoặc reply thành công là bảo đảm bền vững tuyệt đối.
- [ ] Đã xem xét AOF/RDB, replica lag, failover và nhu cầu đối soát sau sự cố.
- [ ] Với Redis Cluster, đã xác định các key liên quan có cùng hash slot khi bắt buộc.
- [ ] Đã có kiểm thử queue error, runtime error, WATCH conflict, Lua partial write, timeout và concurrency.
- [ ] Đã theo dõi latency, retry, contention và số lần trạng thái không đạt bất biến.
- [ ] Với dữ liệu tài chính hoặc transaction xuyên database, đã chọn nguồn sự thật và cơ chế giao dịch/ledger phù hợp.

**Ghi nhớ:** Redis có thể thực thi một nhóm lệnh **không bị client khác chen ngang** nhờ `MULTI`/`EXEC`, nhưng **không hoàn tác những ghi đã thành công khi một lệnh sau gặp lỗi runtime**. `DISCARD`, `EXECABORT` và WATCH conflict là những trường hợp **hủy trước khi thực thi**, không phải rollback dữ liệu đã ghi. Để giữ bất biến nghiệp vụ, hãy kiểm tra điều kiện trước ghi, chọn đúng lệnh nguyên tử hoặc Lua/WATCH, xử lý kết quả từng lệnh, và bổ sung idempotency, durability cùng đối soát theo mức độ quan trọng của dữ liệu.

## Tài liệu tham khảo

- [Redis — Transactions: MULTI, EXEC, lỗi trước/sau EXEC, WATCH và giới hạn rollback](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — DISCARD: hủy hàng đợi lệnh và bỏ WATCH](https://redis.io/docs/latest/commands/discard/)
- [Redis — EXECABORT: lỗi xảy ra khi queue transaction](https://redis.io/docs/latest/develop/reference/errors/common/execabort/)
- [Redis — Lua scripting: atomic execution và giới hạn vận hành](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — WATCH: theo dõi thay đổi key trước EXEC](https://redis.io/docs/latest/commands/watch/)
- [Redis — WAIT: sao chép bất đồng bộ và mức xác nhận replica](https://redis.io/docs/latest/commands/wait/)
- [Redis — Pipelining: giảm round-trip, khác với transaction](https://redis.io/docs/latest/develop/using-commands/pipelining/)
