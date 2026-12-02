# LPUSH, RPUSH, LPOP và RPOP trong Redis List

## 1. Mục tiêu của bài học

Redis **List** lưu một dãy phần tử có thứ tự dưới một key. Mỗi phần tử là một chuỗi byte (Redis string), nên có thể chứa văn bản UTF-8, số được biểu diễn dưới dạng chuỗi, JSON đã tuần tự hóa hoặc dữ liệu nhị phân. Khác với Redis Set, List **cho phép phần tử trùng nhau** và giữ thứ tự do các thao tác thêm/xóa tạo ra.

Trong chương **List** của module Redis, bốn lệnh quan trọng nhất để thao tác hai đầu danh sách là:

- `LPUSH`: chèn một hoặc nhiều phần tử vào **đầu trái**.
- `RPUSH`: chèn một hoặc nhiều phần tử vào **đầu phải**.
- `LPOP`: lấy ra đồng thời **xóa** phần tử ở đầu trái.
- `RPOP`: lấy ra đồng thời **xóa** phần tử ở đầu phải.

Hiểu chính xác hướng trái/phải giúp thiết kế hàng đợi FIFO, ngăn xếp LIFO, hàng đợi hai đầu và các buffer nhỏ. Kết hợp các lệnh này với TTL, kiểm soát dung lượng và Java client còn giúp tránh lỗi mất tác vụ khi triển khai hệ thống thật.

**Mục tiêu sau bài:** đọc được trạng thái List sau một chuỗi lệnh, dự đoán giá trị trả về, hiểu xử lý khi key chưa tồn tại, phân biệt thao tác đơn nguyên tử với một quy trình nhiều bước, và chọn cấu trúc phù hợp khi cần xử lý tác vụ tin cậy.

## 2. Mô hình tư duy: trái, phải và chỉ số

Giả sử List lưu các phần tử từ trái sang phải:

```text
Key: demo:list:orders              TYPE = list

LEFT / HEAD                                     RIGHT / TAIL
    |                                               |
    v                                               v
  +---------+      +---------+      +---------+
  | order-A | ---> | order-B | ---> | order-C |
  +---------+      +---------+      +---------+
  index 0           index 1           index 2
  index -3          index -2          index -1

LPUSH  -> thêm bên trái          RPUSH -> thêm bên phải
LPOP   <- lấy/xóa bên trái       RPOP  <- lấy/xóa bên phải
```

“Trái” và “phải” là **vị trí logic trong List**, không liên quan địa chỉ mạng, vị trí shard hay bên trái/phải của giao diện người dùng. Redis không tự định nghĩa phần tử bên trái là “cũ hơn” hay “mới hơn”: điều đó phụ thuộc cách ứng dụng chèn dữ liệu.

Các lệnh hỗ trợ quan sát:

```redis
RPUSH demo:list:orders order-A order-B order-C
LRANGE demo:list:orders 0 -1
LLEN demo:list:orders
TYPE demo:list:orders
```

Nếu key ban đầu chưa tồn tại, `RPUSH` trả về `3`. `LRANGE ... 0 -1` hiển thị `order-A`, `order-B`, `order-C` theo thứ tự từ trái sang phải; `LLEN` là `3` và `TYPE` là `list`.

**Quy ước quan trọng:** các chỉ số của List bắt đầu từ 0 ở đầu trái; `-1` là phần tử cuối ở đầu phải. `LRANGE key 0 -1` dùng để nhìn toàn bộ danh sách trong ví dụ nhỏ. Với List dài ở production, không nên liên tục đọc toàn bộ vì số lượng dữ liệu trả về có thể rất lớn.

## 3. So sánh nhanh bốn lệnh

| Lệnh | Cú pháp | Hướng thao tác | Trả về | Độ phức tạp |
| --- | --- | --- | --- | --- |
| `LPUSH` | `LPUSH key element [element ...]` | Thêm vào **trái** | Chiều dài List **sau khi thêm** | O(N) với N phần tử được thêm |
| `RPUSH` | `RPUSH key element [element ...]` | Thêm vào **phải** | Chiều dài List **sau khi thêm** | O(N) với N phần tử được thêm |
| `LPOP` | `LPOP key [count]` | Lấy và xóa từ **trái** | Phần tử hoặc mảng phần tử; nil nếu key thiếu | O(N) với N phần tử thực sự lấy ra |
| `RPOP` | `RPOP key [count]` | Lấy và xóa từ **phải** | Phần tử hoặc mảng phần tử; nil nếu key thiếu | O(N) với N phần tử thực sự lấy ra |

Với `LPOP`/`RPOP` không truyền `count`, N = 1 nên độ phức tạp là O(1). Tham số `count` tùy chọn có trên Redis **6.2 trở lên**. Khi dùng Redis cũ hơn, các lệnh pop trong bài chỉ nhận `key`, vì vậy cần kiểm tra phiên bản máy chủ và API của client khi áp dụng cú pháp nhiều phần tử.

Điểm dễ nhầm: `LPUSH`/`RPUSH` trả về **chiều dài sau khi thêm**, không phải số phần tử vừa thêm. Ngược lại, `LPOP`/`RPOP` trả về **dữ liệu đã lấy ra**, không trả về chiều dài còn lại.

## 4. LPUSH: thêm phần tử vào đầu trái

### 4.1. Cú pháp

```redis
LPUSH key element [element ...]
```

Redis thêm từng phần tử vào **đầu trái** của List. Nếu key chưa tồn tại, Redis tạo List mới. Nếu key đã tồn tại và có kiểu `list`, Redis thêm vào List hiện có. Nếu key có kiểu khác như `string` hoặc `hash`, lệnh báo `WRONGTYPE`.

Ví dụ bắt đầu với một key mới:

```redis
DEL demo:list:lpush
LPUSH demo:list:lpush A
LPUSH demo:list:lpush B
LPUSH demo:list:lpush C
LRANGE demo:list:lpush 0 -1
LLEN demo:list:lpush
```

Sau ba lần thêm, List từ trái sang phải là:

```text
[C, B, A]
```

Các lần `LPUSH` trả về chiều dài lần lượt là `1`, `2` và `3`; `LLEN` trả về `3`.

### 4.2. LPUSH nhiều phần tử trong một lệnh

```redis
DEL demo:list:lpush-multi
LPUSH demo:list:lpush-multi A B C
LRANGE demo:list:lpush-multi 0 -1
```

Kết quả:

```text
[C, B, A]
```

**Vì sao thứ tự đảo ngược?** Redis chèn `A` vào trái, rồi tiếp tục chèn `B` vào trái của `A`, cuối cùng chèn `C` vào trái của cả hai. Đây là thứ tự có chủ đích của `LPUSH`, không phải lỗi hiển thị của `LRANGE`.

Nếu List đang là `[X, Y]`, lệnh:

```redis
LPUSH demo:list:existing A B
```

sẽ cho kết quả `[B, A, X, Y]`, **với điều kiện** `demo:list:existing` được khởi tạo trước là `[X, Y]`. Lệnh này thêm hai phần tử nên chiều dài tăng hai, nhưng giá trị trả về là chiều dài **tổng** của List.

### 4.3. Khi nào nên dùng LPUSH?

`LPUSH` phù hợp khi muốn phần tử vừa thêm xuất hiện bên trái, ví dụ:

- Ghi chuỗi sự kiện theo thứ tự **mới nhất trước** để đọc các phần tử đầu bằng `LRANGE key 0 9`.
- Xây dựng stack theo cặp `LPUSH` và `LPOP`.
- Xây dựng queue FIFO nếu consumer dùng `RPOP` ở đầu còn lại.

Nếu ứng dụng cần “chỉ thêm khi List đã tồn tại”, hãy xem `LPUSHX`; `LPUSH` thông thường có thể **tạo key mới**. Điều này quan trọng khi thao tác trên key đã bị xóa hoặc hết hạn.

## 5. RPUSH: thêm phần tử vào đầu phải

### 5.1. Cú pháp

```redis
RPUSH key element [element ...]
```

`RPUSH` thêm lần lượt các phần tử vào **đầu phải**. Nếu key chưa tồn tại, lệnh tạo List mới; nếu key là List, lệnh nối vào cuối. Kiểu dữ liệu khác sẽ gây `WRONGTYPE`.

```redis
DEL demo:list:rpush
RPUSH demo:list:rpush A B C
LRANGE demo:list:rpush 0 -1
LLEN demo:list:rpush
```

Kết quả từ trái sang phải:

```text
[A, B, C]
```

`RPUSH` trả về `3` vì danh sách hiện có ba phần tử.

Nếu tiếp tục:

```redis
RPUSH demo:list:rpush D E
LRANGE demo:list:rpush 0 -1
```

List trở thành `[A, B, C, D, E]` và `RPUSH` trả về `5`. So với `LPUSH`, thứ tự các đối số được giữ nguyên khi quan sát từ trái sang phải ở phần mới thêm.

### 5.2. Chọn LPUSH hay RPUSH?

Nếu một batch nguồn có thứ tự `A, B, C` và ứng dụng cần lưu cùng thứ tự khi đọc `LRANGE 0 -1`, `RPUSH key A B C` thường trực quan hơn. Nếu muốn phần tử mới nhất xuất hiện đầu danh sách, `LPUSH` thuận tiện hơn.

Hai lệnh này chỉ phân biệt **vị trí chèn**. Cả hai đều cho phép phần tử trùng nhau, không tự chặn trùng ID, không xác minh schema và không tự tạo TTL cho key mới.

## 6. LPOP: lấy và xóa từ đầu trái

### 6.1. Cú pháp và ví dụ một phần tử

```redis
LPOP key [count]
```

`LPOP` lấy phần tử đầu trái **và đồng thời xóa phần tử đó khỏi List** trong cùng một lệnh Redis.

```redis
DEL demo:list:lpop
RPUSH demo:list:lpop A B C
LPOP demo:list:lpop
LRANGE demo:list:lpop 0 -1
LLEN demo:list:lpop
```

`LPOP` trả về `A`. List còn `[B, C]` và `LLEN` là `2`.

Nếu ứng dụng chỉ muốn **xem** phần tử đầu mà không xóa, dùng `LINDEX key 0` hoặc `LRANGE key 0 0`. `LPOP` là thao tác **lấy ra để tiêu thụ**, nên gọi thử trong môi trường thật có thể làm mất phần tử khỏi queue.

### 6.2. LPOP với count (Redis 6.2+)

```redis
DEL demo:list:lpop-batch
RPUSH demo:list:lpop-batch A B C D
LPOP demo:list:lpop-batch 2
LRANGE demo:list:lpop-batch 0 -1
```

`LPOP ... 2` trả về các phần tử theo thứ tự được lấy từ bên trái: `[A, B]`; List còn `[C, D]`. Nếu `count` lớn hơn số phần tử đang có, Redis chỉ trả về tối đa số phần tử thực sự tồn tại.

**Hình dạng kết quả khác nhau:** khi gọi `LPOP key`, Redis trả về **một bulk string** (hoặc nil). Khi gọi `LPOP key count`, Redis trả về **một mảng** các phần tử (hoặc nil nếu key không tồn tại). Vì vậy, API Java/client cần xử lý đúng loại giá trị trả về của từng biến thể.

### 6.3. List rỗng hoặc key không tồn tại

```redis
DEL demo:list:missing
LPOP demo:list:missing
LLEN demo:list:missing
EXISTS demo:list:missing
```

Với key không tồn tại, `LPOP` trả nil, `LLEN` trả `0` và `EXISTS` trả `0`. Redis không cần giữ một List rỗng: khi phần tử cuối cùng bị pop, **key List bị xóa**.

Ví dụ:

```redis
RPUSH demo:list:last-item ONLY
LPOP demo:list:last-item
TYPE demo:list:last-item
```

Sau `LPOP`, `TYPE` trả `none`. Nếu có client thêm mới sau đó, `LPUSH` hoặc `RPUSH` sẽ tạo List mới.

## 7. RPOP: lấy và xóa từ đầu phải

### 7.1. Cú pháp và ví dụ

```redis
RPOP key [count]
```

`RPOP` lấy và xóa phần tử đầu **phải**. Các quy tắc về key chưa tồn tại, `WRONGTYPE`, xóa key khi lấy phần tử cuối và tham số `count` tương tự `LPOP`.

```redis
DEL demo:list:rpop
RPUSH demo:list:rpop A B C
RPOP demo:list:rpop
LRANGE demo:list:rpop 0 -1
```

`RPOP` trả về `C`; List còn `[A, B]`.

### 7.2. RPOP với count (Redis 6.2+)

```redis
DEL demo:list:rpop-batch
RPUSH demo:list:rpop-batch A B C D
RPOP demo:list:rpop-batch 2
LRANGE demo:list:rpop-batch 0 -1
```

`RPOP ... 2` trả về các phần tử theo thứ tự pop từ **phải sang trái**: `[D, C]`; List còn `[A, B]`.

So sánh trên List ban đầu `[A, B, C, D]`:

| Lệnh | Các phần tử nhận được | List còn lại |
| --- | --- | --- |
| `LPOP key` | `A` | `[B, C, D]` |
| `RPOP key` | `D` | `[A, B, C]` |
| `LPOP key 2` | `[A, B]` | `[C, D]` |
| `RPOP key 2` | `[D, C]` | `[A, B]` |

Mỗi hàng ở bảng là một **trường hợp độc lập**, đều bắt đầu từ List `[A, B, C, D]`. Không thực thi bốn lệnh liên tiếp lên cùng key rồi kỳ vọng các kết quả như bảng.

## 8. Kết hợp để tạo FIFO, LIFO và hàng đợi hai đầu

### 8.1. FIFO: vào trước ra trước

**FIFO** (*First In, First Out*) phù hợp khi muốn xử lý tác vụ theo thứ tự được thêm vào. Hai cặp thao tác đối đầu đều có thể tạo FIFO:

| Producer thêm vào | Consumer lấy từ | Thứ tự tiêu thụ |
| --- | --- | --- |
| `RPUSH` (phải) | `LPOP` (trái) | Phần tử thêm trước được lấy trước |
| `LPUSH` (trái) | `RPOP` (phải) | Phần tử thêm trước được lấy trước |

Ví dụ queue dùng `RPUSH` và `LPOP`:

```redis
DEL demo:list:queue
RPUSH demo:list:queue job-101
RPUSH demo:list:queue job-102
RPUSH demo:list:queue job-103
LRANGE demo:list:queue 0 -1
LPOP demo:list:queue
LPOP demo:list:queue
LRANGE demo:list:queue 0 -1
```

Ban đầu `LRANGE` là `[job-101, job-102, job-103]`; hai lần `LPOP` lần lượt trả `job-101` và `job-102`; List còn `[job-103]`.

Với nhiều producer, Redis thực thi từng lệnh thêm một cách nguyên tử, nhưng **thứ tự giữa các producer** phụ thuộc thời điểm lệnh thực sự được Redis xử lý, không nhất thiết trùng với thời điểm sự kiện phát sinh ở mỗi máy client. Nếu cần thứ tự nghiệp vụ toàn hệ thống, phải định nghĩa tiêu chí và cơ chế đảm bảo thứ tự riêng.

### 8.2. LIFO: vào sau ra trước

**LIFO** (*Last In, First Out*) là mô hình stack. Có thể thêm và lấy ở **cùng một đầu**:

| Thêm | Lấy | Ví dụ |
| --- | --- | --- |
| `LPUSH` | `LPOP` | Stack dùng đầu trái |
| `RPUSH` | `RPOP` | Stack dùng đầu phải |

```redis
DEL demo:list:stack
LPUSH demo:list:stack step-1
LPUSH demo:list:stack step-2
LPUSH demo:list:stack step-3
LPOP demo:list:stack
LPOP demo:list:stack
```

Hai lần `LPOP` trả `step-3` rồi `step-2`, đúng kiểu vào sau ra trước.

### 8.3. Deque: thao tác được cả hai đầu

List là cấu trúc thích hợp cho các bài toán **deque** (*double-ended queue*) khi ứng dụng cần chèn và lấy ở hai đầu:

```redis
DEL demo:list:deque
RPUSH demo:list:deque middle
LPUSH demo:list:deque urgent
RPUSH demo:list:deque regular
LRANGE demo:list:deque 0 -1
LPOP demo:list:deque
RPOP demo:list:deque
```

Trước khi pop: `[urgent, middle, regular]`. `LPOP` lấy `urgent`, `RPOP` lấy `regular`, còn lại `[middle]`.

Không nên dùng List như một **priority queue tổng quát** nếu cần chọn phần tử có độ ưu tiên cao nhất giữa hàng nghìn phần tử theo điểm số. Redis **Sorted Set** hoặc cơ chế queue có ưu tiên được thiết kế riêng có thể phù hợp hơn.

## 9. Các trường hợp biên và giá trị trả về

Các thao tác thêm và lấy có kết quả khác nhau khi key không tồn tại hoặc có sai kiểu:

| Tình huống | `LPUSH` / `RPUSH` | `LPOP` / `RPOP` |
| --- | --- | --- |
| Key chưa tồn tại | Tạo List, thêm phần tử; trả chiều dài mới | Nil, không tạo key |
| Key là List có phần tử | Thêm ở đầu tương ứng; trả chiều dài mới | Trả phần tử đã lấy và xóa |
| Chỉ còn một phần tử | Sau push List vẫn tồn tại | Lấy phần tử cuối và xóa key List |
| Key hiện có là String/Hash/Set | `WRONGTYPE` | `WRONGTYPE` |
| List chứa hai value giống nhau | Vẫn có thể thêm trùng | Mỗi lần pop chỉ tiêu thụ phần tử ở đầu tương ứng |

Ví dụ phần tử trùng nhau:

```redis
DEL demo:list:duplicates
RPUSH demo:list:duplicates A A B
LLEN demo:list:duplicates
LPOP demo:list:duplicates
LRANGE demo:list:duplicates 0 -1
```

`LLEN` ban đầu bằng `3`; `LPOP` chỉ lấy **một** phần tử `A`; List còn `[A, B]`. Redis List không tự loại trùng như Set.

Ví dụ sai kiểu:

```redis
SET demo:list:wrongtype "text-value"
LPUSH demo:list:wrongtype A
```

Lệnh `LPUSH` báo `WRONGTYPE`. Nếu đây là key dùng chung ngoài production, cần xem lại quy ước đặt tên và code ghi dữ liệu, không tự động xóa key để “sửa” lỗi kiểu mà chưa xác định nguồn sở hữu.

## 10. Tính nguyên tử, đồng thời và giới hạn về bảo đảm xử lý

### 10.1. Mỗi lệnh thao tác List là nguyên tử

Một `RPUSH key A B C` là **một lệnh**: các phần tử được thêm theo hành vi đã mô tả mà không bị một lệnh Redis khác xen vào giữa nội bộ lệnh đó. Tương tự, mỗi `LPOP` hoặc `RPOP` lấy và xóa phần tử một cách nguyên tử, nên hai consumer thực thi hai lệnh pop thành công trên cùng một key **không cùng nhận một phần tử List duy nhất do cả hai đều pop phần tử đó**.

Tuy nhiên, điều này không bảo đảm công việc bên ngoài Redis được xử lý thành công:

```text
Producer: RPUSH queue job-101
Consumer: LPOP queue -> job-101
Consumer: xử lý job-101 ...
Consumer: tiến trình bị dừng trước khi ghi nhận hoàn thành
```

Sau `LPOP`, `job-101` đã rời queue. Nếu consumer chết trước khi hoàn thành, Redis List thông thường **không tự đưa job trở lại**. Vì vậy cặp `RPUSH`/`LPOP` phù hợp cho hàng đợi đơn giản chấp nhận đặc tính này; nó **không tự cung cấp acknowledgement, retry hay at-least-once processing**.

### 10.2. Khi nào cần queue tin cậy hơn?

Nếu phải tránh mất job khi consumer chết, một lựa chọn là chuyển phần tử **nguyên tử** từ queue chờ sang List đang xử lý bằng `LMOVE` (Redis 6.2+):

```redis
LMOVE demo:list:pending demo:list:processing LEFT RIGHT
```

Với mô hình producer dùng `RPUSH pending ...`, thao tác `LMOVE ... LEFT RIGHT` lấy job cũ nhất từ trái và đưa sang phải của List processing trong **một lệnh**. Sau khi xử lý thành công, ứng dụng cần có bước xác nhận/xóa job khỏi processing và cơ chế phát hiện/retry các job bị kẹt. Việc xóa theo payload bằng `LREM` có thể gây nhập nhằng nếu payload trùng nhau; nên thiết kế **job ID duy nhất**, chính sách retry và idempotency.

Trên Redis Cluster, `LMOVE` đụng **hai key** nên cần đáp ứng yêu cầu cùng hash slot. Nếu cần consumer group, acknowledgement, lịch sử sự kiện và khả năng đọc lại được quản lý sẵn, hãy cân nhắc **Redis Streams** thay vì cố xây dựng đầy đủ một hệ thống message broker từ List.

### 10.3. Pop là không chặn

`LPOP` và `RPOP` trả nil ngay khi key không tồn tại, **không đứng chờ producer**. Nếu consumer cần chờ có phần tử mới, Redis có các lệnh blocking như `BLPOP` hoặc `BRPOP`. Chúng có ngữ nghĩa timeout và các cân nhắc vận hành riêng; không nên dùng vòng lặp gọi `LPOP` liên tục không nghỉ vì gây yêu cầu mạng và tải Redis không cần thiết.

### 10.4. Kiểm tra rồi pop là hai bước khác nhau

Ví dụ:

```text
Client A: LLEN queue -> 1
Client B: LPOP queue -> job-1
Client A: LPOP queue -> nil
```

`LLEN` là một phép quan sát tại thời điểm thực thi; không “đặt chỗ” phần tử cho lệnh pop sau. Nếu chỉ muốn lấy job nếu có, gọi `LPOP` trực tiếp và xử lý kết quả nil; đừng dựa vào `LLEN > 0` làm điều kiện đảm bảo sẽ lấy được job.

## 11. TTL và vòng đời của List

List là một **key Redis** nên expiration của nó thường được thiết lập ở **cấp key**. `LPUSH`, `RPUSH`, `LPOP` và `RPOP` không tự đặt TTL riêng cho từng phần tử.

```redis
DEL demo:list:ttl
RPUSH demo:list:ttl A B C
EXPIRE demo:list:ttl 300
TTL demo:list:ttl
LPUSH demo:list:ttl NEW
TTL demo:list:ttl
RPOP demo:list:ttl
TTL demo:list:ttl
```

Khi List vẫn còn phần tử, các lệnh push/pop thông thường **giữ nguyên thời điểm hết hạn** của key; `TTL` giảm theo thời gian chứ không tự quay về 300 giây mỗi lần push.

Nếu pop làm List **hết sạch**, Redis xóa key:

```redis
DEL demo:list:ttl-last
RPUSH demo:list:ttl-last ONLY
EXPIRE demo:list:ttl-last 300
LPOP demo:list:ttl-last
EXISTS demo:list:ttl-last
TTL demo:list:ttl-last
RPUSH demo:list:ttl-last NEXT
TTL demo:list:ttl-last
```

`EXISTS` sau pop trả `0`; `TTL` khi key đã mất trả `-2`; sau `RPUSH` tạo List mới mà chưa gọi `EXPIRE`, `TTL` trả `-1` (key có tồn tại nhưng không có hạn sử dụng).

Điều này dễ gây lỗi với buffer/list tạm thời: các lần push đầu tiên có thể gắn TTL cho key, nhưng khi List rỗng rồi được tạo lại, **TTL cũ không còn**. Nếu muốn List chỉ sống trong một cửa sổ thời gian, phải thiết kế quy trình gắn TTL khi khởi tạo, hoặc lưu deadline ở cơ chế phù hợp khác. Một chuỗi `RPUSH` rồi `EXPIRE` qua hai request riêng cũng có rủi ro client lỗi giữa hai bước; dùng transaction/script nếu nghiệp vụ bắt buộc atomicity của hai thao tác.

**Đừng nhầm hết hạn với eviction:** key cũng có thể bị loại khỏi bộ nhớ theo cấu hình `maxmemory` và chính sách eviction. Redis List không tự bảo đảm lưu bền tác vụ khi Redis restart hoặc failover; cần xem cấu hình RDB/AOF, replication và các yêu cầu khôi phục của hệ thống.

## 12. Java với Jedis: gọi LPUSH, RPUSH, LPOP và RPOP

Ứng dụng Java có thể truy cập List qua **Jedis**. Ví dụ dưới đây dùng Redis tại `localhost:6379` trong môi trường thực hành và giả định dự án có dependency Jedis phù hợp. Kết nối thật cần cấu hình xác thực, TLS, pool và xử lý lỗi theo môi trường.

```java
import java.util.List;
import redis.clients.jedis.Jedis;

public class RedisListEndsExample {
    public static void main(String[] args) {
        String queue = "demo:list:java:queue";
        String stack = "demo:list:java:stack";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Lam sach key demo de co the chay lai vi du
            jedis.del(queue, stack);

            // 1. FIFO: them ben phai, lay ben trai
            long size = jedis.rpush(queue, "job-101", "job-102", "job-103");
            System.out.println("Queue size = " + size); // 3
            List<String> queueSnapshot = jedis.lrange(queue, 0, -1);
            System.out.println(queueSnapshot); // [job-101, job-102, job-103]

            String first = jedis.lpop(queue);
            String second = jedis.lpop(queue);
            System.out.println(first);  // job-101
            System.out.println(second); // job-102
            System.out.println(jedis.llen(queue)); // 1

            // 2. LIFO: them va lay ben trai
            jedis.lpush(stack, "step-1");
            jedis.lpush(stack, "step-2");
            jedis.lpush(stack, "step-3");
            System.out.println(jedis.lpop(stack)); // step-3
            System.out.println(jedis.lpop(stack)); // step-2

            // 3. Key rong: lpop/rpop co the tra ve null
            String absent = jedis.rpop("demo:list:java:not-existing");
            if (absent == null) {
                System.out.println("No item available");
            }
        }
    }
}
```

Các phương thức phổ biến:

| Lệnh Redis | Phương thức Jedis minh họa | Loại kết quả thường gặp |
| --- | --- | --- |
| `LPUSH key a b` | `jedis.lpush(key, "a", "b")` | `long` chiều dài mới |
| `RPUSH key a b` | `jedis.rpush(key, "a", "b")` | `long` chiều dài mới |
| `LPOP key` | `jedis.lpop(key)` | `String` hoặc `null` |
| `RPOP key` | `jedis.rpop(key)` | `String` hoặc `null` |
| `LRANGE key 0 -1` | `jedis.lrange(key, 0, -1)` | `List<String>` |
| `LLEN key` | `jedis.llen(key)` | `long` |

Các overload xử lý **`count`** của `LPOP`/`RPOP` và kiểu trả về tùy phiên bản Jedis; cần kiểm tra tài liệu của thư viện đang dùng. Nếu giá trị là dữ liệu nhị phân, hãy sử dụng API `byte[]`/codec phù hợp, vì chuyển tùy ý qua Java `String` có thể làm mất byte gốc. Nếu value là JSON, Redis không tự deserialize thành đối tượng Java; ứng dụng cần dùng serializer/deserializer đã thống nhất.

### 12.1. Đặt tên key theo chức năng

Trong hệ thống có nhiều dịch vụ, nên có tên key rõ chủ sở hữu:

```text
prod:shop:checkout:pending-jobs
prod:shop:catalog:recent-product-views
prod:payment:reconciliation:pending-batches
```

Đừng coi prefix là cơ chế tự động phân quyền: kiểm tra quyền truy cập của client, tenant và dữ liệu nhạy cảm vẫn phải thực hiện ở tầng phù hợp. Nếu job có payload nhạy cảm, cần thiết kế chính sách TTL, quyền truy cập, lưu bền và ghi log phù hợp.

## 13. Hiệu năng, bộ nhớ và vận hành

### 13.1. Chi phí của mỗi lệnh

Thêm/lấy một phần tử ở đầu List thông thường là O(1), còn truyền nhiều phần tử vào cùng một lệnh tốn O(N) với N phần tử được thêm/lấy. Lệnh như `LRANGE key 0 -1` có chi phí phụ thuộc kích thước đoạn dữ liệu được trả về; tránh lấy toàn bộ List dài chỉ để kiểm tra queue.

Nhiều phần tử nhỏ cũng tiêu tốn bộ nhớ cho dữ liệu và metadata. Redis tối ưu biểu diễn List trong nội bộ, nhưng ứng dụng nên dựa vào hành vi lệnh và đo mức sử dụng thực tế thay vì giả định một encoding nội bộ cố định.

### 13.2. Không để List tăng vô hạn

`RPUSH` và `LPUSH` không tự giới hạn chiều dài. Nếu producer tạo nhanh hơn consumer xử lý, một queue có thể tăng liên tục, gây áp lực bộ nhớ, replication và độ trễ.

Với List dùng làm lịch sử gần nhất, có thể giữ một số phần tử mới nhất bằng `LTRIM`:

```redis
LPUSH demo:list:recent-events event-103 event-102 event-101
LTRIM demo:list:recent-events 0 99
LLEN demo:list:recent-events
```

`LTRIM key 0 99` giữ tối đa 100 phần tử **bên trái** của List hiện tại. Ví dụ `LPUSH` nhiều phần tử đảo thứ tự như đã mô tả; nếu ứng dụng cần bảo toàn thứ tự xuất hiện theo thời gian, phải nhất quán về cách gửi batch. `LPUSH` và `LTRIM` ở hai lệnh riêng chưa là một transaction; khi cần quy tắc dung lượng nguyên tử có thể dùng transaction/script.

Với **queue công việc**, tự ý `LTRIM` phần tử cũ có thể xóa job chưa xử lý; thay vì cắt đuôi mù quáng, cần lựa chọn cơ chế backpressure, chính sách retry, cảnh báo ngưỡng và giới hạn tải phù hợp.

### 13.3. Quan sát List

```redis
TYPE demo:list:queue
LLEN demo:list:queue
LRANGE demo:list:queue 0 9
TTL demo:list:queue
MEMORY USAGE demo:list:queue
```

`TYPE` xác nhận kiểu; `LLEN` cho số phần tử; `LRANGE ... 0 9` xem tối đa 10 phần tử đầu trái; `TTL` cho thời gian còn lại nếu key có expiration; `MEMORY USAGE` cho thông tin mức bộ nhớ của key nếu server/ACL hỗ trợ. Khi nhiều consumer chạy song song, các con số được quan sát chỉ đúng tại thời điểm lệnh tương ứng được thực thi.

### 13.4. Redis Cluster và hot key

Mỗi List là **một key** nằm ở một hash slot trong Redis Cluster. Rất nhiều producer và consumer cùng thao tác trên một List key có thể tạo **hot key** tại một shard; Redis không tự phân tán từng phần tử của cùng List sang nhiều shard. Nếu tải lớn, có thể chia queue theo domain, tenant hoặc partition phù hợp, nhưng khi chia nhiều key cần xác định lại chính sách thứ tự và điều phối consumer.

## 14. Các lỗi thiết kế phổ biến

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm `LPUSH key A B C` sẽ tạo `[A, B, C]` | Đọc queue/stack sai thứ tự | Nhớ mỗi giá trị LPUSH được thêm vào trái; kết quả là `[C, B, A]` |
| Đọc `RPUSH` như “đưa ra bên phải” | Nhầm giữa push và pop | `PUSH` là thêm, `POP` là lấy/xóa |
| Dùng `RPUSH` và `RPOP` rồi gọi đó là FIFO | Thực chất là LIFO | Dùng push một đầu, pop đầu đối diện cho FIFO |
| Xem kết quả `LPUSH` là số phần tử mới | Sai vì lệnh trả chiều dài **sau** khi thêm | So sánh với `LLEN` nếu cần kiểm chứng |
| Gọi `LPOP` để xem phần tử đầu | Dữ liệu bị xóa khỏi List | Dùng `LINDEX 0` hoặc `LRANGE 0 0` để quan sát |
| Không xử lý nil khi queue rỗng | Ứng dụng lỗi hoặc giải mã sai | Xử lý nhánh không có phần tử; cân nhắc blocking pop |
| Dùng `LLEN` rồi `LPOP` và nghĩ chắc chắn lấy được job | Consumer khác có thể pop trước | Gọi `LPOP` trực tiếp, xử lý kết quả |
| Nhầm `LPOP key 2` trả về một chuỗi | Trả về tập/mảng phần tử | Xử lý theo API và phiên bản Redis/client |
| Nghĩ List rỗng vẫn là key tồn tại | Redis xóa key sau pop phần tử cuối | Kiểm tra `EXISTS`/`TTL` và thiết kế tái tạo |
| Tự động ghi job rồi pop coi là đã xử lý thành công | Consumer có thể chết sau pop, làm mất job | Chọn cơ chế processing/ack/retry hoặc Redis Streams |
| Queue không giới hạn dung lượng | Có thể tăng bộ nhớ đến mức hệ thống bị áp lực | Đo `LLEN`, thiết kế backpressure và giới hạn tải |
| Lạm dụng `LRANGE 0 -1` trên List lớn | Kết quả nhiều, tăng băng thông/độ trễ | Chỉ lấy cửa sổ nhỏ phục vụ quan sát |
| Đặt tên key không có namespace | Dễ va chạm kiểu dữ liệu giữa các service | Đặt prefix theo môi trường, dịch vụ và mục đích |

## 15. Bài thực hành có kết quả dự kiến

Chạy trên Redis dùng để học tập. Mọi ví dụ dùng namespace `demo:list:lab:` và xóa key thử nghiệm trước khi tạo để có kết quả dễ kiểm chứng.

### Bài 1: so sánh LPUSH và RPUSH

```redis
DEL demo:list:lab:left demo:list:lab:right
LPUSH demo:list:lab:left A B C
RPUSH demo:list:lab:right A B C
LRANGE demo:list:lab:left 0 -1
LRANGE demo:list:lab:right 0 -1
```

**Kỳ vọng:** `left = [C, B, A]`; `right = [A, B, C]`. Cả hai lệnh push đều trả về `3`.

### Bài 2: pop ở hai đầu

```redis
DEL demo:list:lab:both
RPUSH demo:list:lab:both A B C D
LPOP demo:list:lab:both
RPOP demo:list:lab:both
LRANGE demo:list:lab:both 0 -1
LLEN demo:list:lab:both
```

**Kỳ vọng:** `LPOP` lấy `A`; `RPOP` lấy `D`; còn `[B, C]`; `LLEN = 2`.

### Bài 3: pop nhiều phần tử (Redis 6.2+)

```redis
DEL demo:list:lab:batch-left demo:list:lab:batch-right
RPUSH demo:list:lab:batch-left A B C D
RPUSH demo:list:lab:batch-right A B C D
LPOP demo:list:lab:batch-left 2
RPOP demo:list:lab:batch-right 2
LRANGE demo:list:lab:batch-left 0 -1
LRANGE demo:list:lab:batch-right 0 -1
```

**Kỳ vọng:** `LPOP ... 2` trả `[A, B]`; `RPOP ... 2` trả `[D, C]`. Hai List còn lại lần lượt là `[C, D]` và `[A, B]`.

### Bài 4: FIFO và LIFO

```redis
DEL demo:list:lab:fifo demo:list:lab:lifo
RPUSH demo:list:lab:fifo job-1 job-2 job-3
LPUSH demo:list:lab:lifo job-1 job-2 job-3
LPOP demo:list:lab:fifo
LPOP demo:list:lab:lifo
```

**Kỳ vọng:** FIFO trả `job-1`, LIFO trả `job-3`. Giải thích tại sao dù cả hai consumer dùng `LPOP`, kết quả vẫn khác nhau do hướng thêm dữ liệu.

### Bài 5: key bị xóa khi hết phần tử

```redis
DEL demo:list:lab:last
RPUSH demo:list:lab:last ONLY
EXPIRE demo:list:lab:last 60
LPOP demo:list:lab:last
EXISTS demo:list:lab:last
TTL demo:list:lab:last
RPUSH demo:list:lab:last NEW
TTL demo:list:lab:last
```

**Kỳ vọng:** `LPOP` lấy `ONLY`; `EXISTS = 0`; `TTL = -2` khi key bị xóa; sau khi push tạo key mới mà chưa đặt TTL thì `TTL = -1`.

### Bài 6: giá trị trùng nhau và sai kiểu

```redis
DEL demo:list:lab:dup demo:list:lab:wrong
RPUSH demo:list:lab:dup A A B
LPOP demo:list:lab:dup
LRANGE demo:list:lab:dup 0 -1
SET demo:list:lab:wrong "plain-text"
RPOP demo:list:lab:wrong
```

**Kỳ vọng:** List `dup` còn `[A, B]` sau một lần pop; `RPOP` trên key String báo `WRONGTYPE`. Cần phân biệt kết quả nil của List không tồn tại với lỗi sai kiểu.

## 16. Bài tập thiết kế: hàng đợi xử lý đơn hàng

**Tình huống:** Dịch vụ `shop` nhận ba đơn `o101`, `o102`, `o103` theo đúng trình tự đó. Hệ thống muốn một consumer xử lý **đơn cũ nhất trước**, nhưng cần cân nhắc consumer có thể dừng giữa chừng.

### Giải pháp đơn giản khi chấp nhận mất tác vụ do consumer lỗi

```redis
RPUSH prod:shop:orders:pending o101 o102 o103
LPOP prod:shop:orders:pending
LPOP prod:shop:orders:pending
```

Hai lần lấy ra sẽ nhận `o101` rồi `o102`. Nếu consumer chết sau lần pop đầu nhưng trước khi xử lý đơn `o101`, phần tử đó đã rời List. Vì vậy cách này chỉ phù hợp khi quy trình có thể chấp nhận và bù đắp được tình huống đó.

### Giải pháp có vùng đang xử lý

Khi dùng Redis 6.2+ và cần di chuyển job sang vùng đang xử lý bằng một lệnh:

```redis
LMOVE prod:shop:orders:{orders}:pending prod:shop:orders:{orders}:processing LEFT RIGHT
```

Ở đây hai key cùng hash tag `{orders}`, đáp ứng yêu cầu cùng slot nếu dùng Redis Cluster. Lệnh chuyển phần tử cũ nhất từ queue chờ sang queue đang xử lý. Ứng dụng vẫn phải triển khai **xác nhận hoàn tất, dọn xử lý, khôi phục job treo, retry và chống xử lý lặp**. Hash tag gộp nhiều job vào một slot có thể gây hot key nếu lưu lượng lớn; cần cân nhắc partition khi thiết kế.

Redis Streams với consumer group là một phương án khác khi bài toán yêu cầu quản lý ack/retry và theo dõi lịch sử thông điệp. Việc chọn List hay Stream nên dựa trên mức tin cậy, thứ tự, thông lượng, cách vận hành và khả năng khôi phục mà ứng dụng cần.

## 17. Tự đánh giá kiến thức

1. Nếu chạy `LPUSH key A B C` trên key chưa tồn tại, thứ tự từ trái sang phải của List là gì? Giá trị lệnh trả về là gì?
2. Nếu List ban đầu là `[A, B, C, D]`, `RPOP key 2` sẽ trả về dữ liệu theo thứ tự nào và để lại các phần tử nào?
3. Vì sao `RPUSH` + `LPOP` tạo FIFO còn `LPUSH` + `LPOP` tạo LIFO?
4. `LPOP` trả nil khi nào? Điều đó khác lỗi `WRONGTYPE` ra sao?
5. Nếu `LPOP` lấy phần tử cuối của một List có TTL, điều gì xảy ra với key và TTL? Sau đó `RPUSH` có tự khôi phục TTL cũ không?
6. Vì sao gọi `LLEN` trước `LPOP` không bảo đảm chắc chắn consumer sẽ lấy được phần tử?
7. Vì sao sử dụng `LPOP` làm queue công việc không đủ để bảo đảm job được xử lý thành công?
8. Nếu có hàng triệu phần tử trong List, vì sao không nên dùng `LRANGE key 0 -1` trong mỗi request?
9. Trên Redis Cluster, một List key có được tự động chia phần tử ra nhiều slot không?
10. Trong Java, nên xử lý kết quả `jedis.lpop(key)` như thế nào khi queue có thể rỗng?

**Ghi nhớ:** `LPUSH` và `RPUSH` **thêm** vào hai đầu; `LPOP` và `RPOP` **lấy đồng thời xóa** từ hai đầu. Cặp thao tác **khác đầu** tạo FIFO, cặp thao tác **cùng đầu** tạo LIFO. Khi đưa vào hệ thống Java, cần thiết kế rõ thứ tự, phản ứng khi List rỗng, TTL, tải bộ nhớ, cạnh tranh giữa consumer và khả năng khôi phục tác vụ để Redis List hoạt động đúng với yêu cầu nghiệp vụ.
