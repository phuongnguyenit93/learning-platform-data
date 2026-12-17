# Đọc SELECT và WHERE để khoanh đúng trạng thái và kỳ báo cáo

## Kết quả cần đạt

Trong một bài SQL đối soát nghiệp vụ, BA không chỉ cần biết truy vấn trả về bao nhiêu tiền. BA phải đọc được **dòng nào đã được tính, dòng nào bị loại và vì sao**. Một phép cộng đúng trên tập dữ liệu sai vẫn dẫn tới kết luận sai.

Sau bài này, bạn có thể:

- Phân biệt việc chọn cột bằng `SELECT` với chọn dòng bằng `WHERE`.
- Đổi quy tắc “chỉ tính giao dịch thành công” thành điều kiện trạng thái rõ ràng.
- Phân biệt thời điểm phát sinh nghiệp vụ với thời điểm hệ thống nhận dữ liệu.
- Giữ nguyên kỳ nghiệp vụ khi chạy đối soát bổ sung.
- Viết ví dụ biên để nghiệm thu bộ lọc trước khi nối bảng hoặc tính tổng.

Phạm vi bài là **đọc và lọc dữ liệu chỉ đọc**. Bài chưa giải quyết toàn bộ việc nối bảng, gom tiền và phát hành bảng đối soát.

## 1. Chốt ý nghĩa nghiệp vụ trước khi đọc SQL

Một bộ lọc nên trả lời ít nhất bốn câu hỏi:

| Câu hỏi của BA | Quyết định cần ghi rõ |
|---|---|
| Một dòng đại diện cho gì? | Một đơn, một lần thử thanh toán hay một thông báo hoàn tiền? |
| Trạng thái nào tạo ra tiền đã thu? | Trong tình huống này, chỉ `PAID`. |
| Giao dịch thuộc kỳ nào? | Dựa vào thời điểm phát sinh, không lấy thời điểm nhận thay thế. |
| Tại lần chạy này đã biết những dữ liệu nào? | Chỉ lấy dữ liệu nhận trước mốc chốt của lần chạy. |

Đây là đặc tả lựa chọn dữ liệu. BA có thể đưa các quyết định này vào yêu cầu báo cáo, tiêu chí nghiệm thu và trao đổi với nhóm dữ liệu. SQL là cách kiểm chứng đặc tả đó, không phải nơi tự đặt thêm quy tắc kinh doanh.

Trước khi tính tiền, phải bảo đảm số tiền là **số nguyên dương**. Nếu có dòng không hợp lệ, ghi nhận lỗi và xử lý theo quy trình xác minh; không âm thầm loại dòng để bảng tổng nhìn có vẻ khớp. Các bảng mẫu dưới đây dùng VND nguyên, không phí và mọi trường đều có giá trị.

## 2. Tình huống Minh An và hợp đồng dữ liệu

Cửa hàng Minh An chốt các giao dịch phát sinh **trước 00:00 ngày 01/07/2026 theo giờ Việt Nam**.

- Lần chốt đầu: chỉ tính dữ liệu đã nhận trước 00:00 ngày 01/07/2026.
- Lần đối soát bổ sung: nhận thêm dữ liệu trước 08:00 cùng ngày, nhưng giữ nguyên kỳ nghiệp vụ.
- Mọi lần thử thanh toán trong mẫu đều diễn ra trước giờ chốt.
- Chỉ `PAID` được tính tiền; các khoản hoàn trong mẫu đều thành công.
- `attempt_id` là một lần thử; `refund_id` là một khoản hoàn thật; `event_id` là một thông báo, có thể được gửi lại nguyên mã.

Có hai đồng hồ cần đọc đúng:

| Trường | Ý nghĩa | Dùng để quyết định |
|---|---|---|
| `occurred_at` | Thời điểm khoản hoàn phát sinh | Có thuộc kỳ nghiệp vụ không |
| `received_at` | Thời điểm nhận thông báo | Đã biết thông báo tại lần chốt này chưa |

Một thông báo gửi lại có thể có `received_at` khác. Nhưng cùng một `event_id` phải giữ nguyên bộ `refund_id, order_id, amount, occurred_at`. Một `refund_id` chỉ thuộc một đơn và một số tiền. Khi phát hiện xung đột trong phạm vi dữ liệu đã nhận của lần chốt, phải báo toàn bộ đơn liên quan và dừng phát hành bảng đối soát để xác minh. Không dùng bộ lọc để che xung đột.

### Dữ liệu thực hành

Đây là phần dữ liệu cần cho bài lọc trạng thái và thời gian. Không cần bảng kê đối tác hoặc phép nối để hoàn thành bài này.

```sql
WITH attempts(attempt_id, order_id, state, amount) AS (
  VALUES
    ('A1', 'D1', 'FAILED', 900000),
    ('A2', 'D1', 'PAID',   900000),
    ('A3', 'D2', 'PAID',   500000),
    ('A4', 'D4', 'PAID',   200000)
), refund_events(
  event_id, refund_id, order_id, amount, occurred_at, received_at
) AS (
  VALUES
    ('E1', 'R1', 'D1', 100000,
     TIMESTAMP '2026-06-30 10:00', TIMESTAMP '2026-06-30 10:01'),
    ('E1', 'R1', 'D1', 100000,
     TIMESTAMP '2026-06-30 10:00', TIMESTAMP '2026-06-30 10:02'),
    ('E2', 'R2', 'D1', 100000,
     TIMESTAMP '2026-06-30 11:00', TIMESTAMP '2026-06-30 11:01'),
    ('E3', 'R3', 'D2',  50000,
     TIMESTAMP '2026-06-30 23:58', TIMESTAMP '2026-07-01 07:00')
)
SELECT attempt_id, order_id, state, amount
FROM attempts;
```

Ví dụ dùng cú pháp `VALUES` trong CTE và kiểu `TIMESTAMP` của PostgreSQL. Khi thực hành, giữ nguyên phần `WITH` và **thay câu SELECT cuối** bằng từng truy vấn bên dưới; mỗi lần chạy một câu. Không nối nhiều câu SELECT vào cùng một CTE.

Các giá trị thời gian trong bài được hiểu là giờ Việt Nam. Trong hệ thống thật, phải biết kiểu cột và múi giờ lưu trữ, rồi quy đổi các mốc về cùng chuẩn trước khi so sánh. Không dựa vào múi giờ mặc định của máy chạy báo cáo.

## 3. SELECT chọn cột, WHERE chọn dòng

Đọc truy vấn theo câu hỏi nghiệp vụ:

```sql
SELECT attempt_id, order_id, state, amount
FROM attempts
WHERE state = 'PAID';
```

- `FROM attempts`: đọc các lần thử thanh toán.
- `WHERE state = 'PAID'`: chỉ giữ lần thử có trạng thái đúng bằng `PAID`.
- `SELECT ...`: trả về các cột cần xem trên các dòng đã giữ.

Trong cách hiểu logic đơn giản này, bộ lọc áp dụng lên dòng đầu vào, sau đó danh sách cột được trình bày. Đây không phải mô tả thứ tự thực thi vật lý của cơ sở dữ liệu.

### Vì sao không chỉ lấy order_id và amount?

Với truy vấn phục vụ kiểm tra, nên giữ `attempt_id` và `state` để lần được về nguồn. D1 có hai lần thử cùng số tiền:

| attempt_id | order_id | state | amount |
|---|---|---|---:|
| A1 | D1 | FAILED | 900000 |
| A2 | D1 | PAID | 900000 |

Nếu chỉ nhìn hai cột `order_id, amount`, người đọc dễ tưởng đây là hai lần thu tiền giống nhau. Nếu lọc đúng `PAID`, chỉ A2 được chọn.

`SELECT` không tự cộng tiền, không tự gom theo đơn và không tự loại thông báo trùng. Đổi tên cột bằng `AS` cũng không thay đổi dữ liệu:

```sql
SELECT attempt_id, order_id, amount AS paid_amount
FROM attempts
WHERE state = 'PAID';
```

Tên `paid_amount` chỉ hợp lý ở đây vì điều kiện `PAID` đã được xác lập.

Không có `ORDER BY` thì SQL không bảo đảm thứ tự dòng. Khi cần đối chiếu ổn định, có thể thêm:

```sql
SELECT attempt_id, order_id, state, amount
FROM attempts
WHERE state = 'PAID'
ORDER BY attempt_id;
```

## 4. Viết điều kiện trạng thái theo danh sách được phép

Quy tắc trong đề là “chỉ PAID được tính tiền”, nên viết:

```sql
WHERE state = 'PAID'
```

Không đổi thành:

```sql
WHERE state <> 'FAILED'
```

Hai điều kiện cho cùng kết quả với bốn dòng mẫu, nhưng **khác hợp đồng nghiệp vụ**. Nếu sau này xuất hiện `PENDING` hoặc `CANCELLED`, điều kiện “không FAILED” có thể đưa chúng vào tập tính tiền dù BA chưa cho phép.

Cũng không suy ra đã thu tiền từ `amount > 0`: A1 có số tiền 900000 nhưng vẫn thất bại.

### Kiểm tra tiền trước khi lọc để tính tiền

Các giá trị mẫu đã là số nguyên. Truy vấn sau tìm lần thử vi phạm tính nguyên dương nếu nguồn là cột số có thể chứa phần thập phân:

```sql
SELECT attempt_id, order_id, state, amount
FROM attempts
WHERE amount <= 0
   OR amount <> FLOOR(amount);
```

Thay `attempt_id, state, attempts` bằng các cột tương ứng của `refund_events` để rà soát tiền hoàn:

```sql
SELECT event_id, refund_id, order_id, amount
FROM refund_events
WHERE amount <= 0
   OR amount <> FLOOR(amount);
```

Cả hai truy vấn trả về **0 dòng** trên dữ liệu gốc. Điều kiện `amount > 0` riêng lẻ không đủ chứng minh số tiền là số nguyên.

Trong nguồn thật cho phép thiếu giá trị, cần rà soát thêm `amount IS NULL`. So sánh với `NULL` bằng `= NULL` không phải cách tìm giá trị thiếu. Nếu nguồn là chuỗi thay vì kiểu số, việc kiểm tra và chuyển kiểu phải được đặc tả riêng, không mặc định rằng phép so sánh số sẽ an toàn.

## 5. Phân biệt kỳ nghiệp vụ và cửa sổ nhận dữ liệu

### 5.1. Lần chốt đầu

Điều kiện của dữ liệu hoàn tiền là:

```sql
SELECT event_id, refund_id, order_id, amount, occurred_at, received_at
FROM refund_events
WHERE occurred_at < TIMESTAMP '2026-07-01 00:00'
  AND received_at < TIMESTAMP '2026-07-01 00:00'
ORDER BY event_id, received_at;
```

Một dòng phải thỏa **cả hai** điều kiện:

1. Khoản hoàn phát sinh trước cuối kỳ.
2. Thông báo đã được nhận trước lúc chốt lần đầu.

E3 phát sinh lúc 23:58 ngày 30/06 nhưng đến 07:00 ngày 01/07 mới được nhận. Vì vậy, nó thuộc kỳ nghiệp vụ nhưng chưa được đưa vào lần chốt đầu. Không được “biết trước” một sự kiện chưa tới hệ thống ở thời điểm chốt.

### 5.2. Lần đối soát bổ sung

Chỉ thay giới hạn `received_at`:

```sql
SELECT event_id, refund_id, order_id, amount, occurred_at, received_at
FROM refund_events
WHERE occurred_at < TIMESTAMP '2026-07-01 00:00'
  AND received_at < TIMESTAMP '2026-07-01 08:00'
ORDER BY event_id, received_at;
```

Giới hạn `occurred_at` vẫn là 00:00. Đổi cả hai giới hạn thành 08:00 sẽ mở rộng kỳ nghiệp vụ, có thể kéo giao dịch phát sinh ngày 01/07 vào kỳ cũ.

### 5.3. “Trước” nghĩa là nhỏ hơn, không phải nhỏ hơn hoặc bằng

Cả hai mốc trong đề đều dùng nghĩa **trước mốc**:

- Nhận đúng 00:00 không thuộc dữ liệu nhận của lần chốt đầu.
- Nhận đúng 08:00 không thuộc dữ liệu nhận của lần bổ sung.
- Phát sinh đúng 00:00 ngày 01/07 không thuộc kỳ nghiệp vụ đang xét.

Tránh viết “đến hết 23:59:59”. Cơ sở dữ liệu có thể lưu phần lẻ giây; cách đó có thể làm mất giao dịch trong giây cuối.

`BETWEEN` lấy cả hai đầu mút, nên không tương đương với điều kiện kết thúc bằng `<`.

### 5.4. Không tự bổ sung mốc bắt đầu

Đề này quy định “phát sinh trước 00:00 ngày 01/07”, nên các truy vấn giữ đúng giới hạn trên, không tự đặt thêm giới hạn dưới.

Nếu yêu cầu thật là “chỉ các giao dịch phát sinh ngày 30/06”, BA phải xác nhận rồi dùng khoảng nửa mở:

```sql
WHERE occurred_at >= TIMESTAMP '2026-06-30 00:00'
  AND occurred_at <  TIMESTAMP '2026-07-01 00:00'
```

Khoảng nửa mở lấy đầu kỳ, không lấy cuối kỳ. Dữ liệu mẫu cho cùng kết quả vì mọi khoản hoàn đều phát sinh ngày 30/06, nhưng điều đó không chứng minh hai đặc tả luôn tương đương.

Bảng `attempts` trong mẫu không có cột thời gian. Ta chỉ lọc trạng thái vì đề đã cho mọi lần thử đều trước giờ chốt. Không tự bịa thêm thời điểm. Với dữ liệu thật, cần xác định đúng cột thời gian của lần thu thành công trước khi viết điều kiện kỳ.

## 6. AND, OR và dấu ngoặc: một lỗi nhỏ có thể đổi phạm vi

Giả sử cần xem thông báo của **D1 hoặc D2**, trong đúng phạm vi nhận lần đầu. Viết rõ:

```sql
SELECT event_id, refund_id, order_id, amount, occurred_at, received_at
FROM refund_events
WHERE (order_id = 'D1' OR order_id = 'D2')
  AND occurred_at < TIMESTAMP '2026-07-01 00:00'
  AND received_at < TIMESTAMP '2026-07-01 00:00'
ORDER BY event_id, received_at;
```

Có thể viết gọn phần chọn đơn thành `order_id IN ('D1', 'D2')`.

Một phiên bản dễ đọc nhầm:

```sql
WHERE order_id = 'D1'
   OR order_id = 'D2'
  AND occurred_at < TIMESTAMP '2026-07-01 00:00'
  AND received_at < TIMESTAMP '2026-07-01 00:00'
```

Do `AND` có độ ưu tiên cao hơn `OR`, nhánh D1 không bị giới hạn bởi hai mốc thời gian. Dữ liệu mẫu chưa bộc lộ sai khác này vì mọi dòng D1 đều trong phạm vi, nhưng truy vấn vẫn không thể hiện đúng yêu cầu.

Một bộ dữ liệu nhỏ cho kết quả đúng chưa đủ để nghiệm thu. Cần ca kiểm thử làm lộ nhánh điều kiện đang bị bỏ qua.

## 7. Lọc đúng chưa có nghĩa là đã đối soát đúng

Lần đầu trả về ba dòng thông báo, nhưng không có nghĩa là ba khoản hoàn thật:

- E1 nhận lúc 10:01 và E1 nhận lúc 10:02 đều mô tả R1.
- E2 mô tả R2, cũng có số tiền 100000 nhưng là khoản hoàn khác.
- Lần bổ sung có thêm E3, mô tả R3.

Do đó:

| Khái niệm | Lần đầu | Lần bổ sung |
|---|---:|---:|
| Dòng thông báo sau bộ lọc thời gian | 3 | 4 |
| Mã sự kiện khác nhau | 2 | 3 |
| Khoản hoàn thật khác nhau | 2 | 3 |

Không dùng `SELECT DISTINCT amount` để xử lý trùng: R1 và R2 là hai khoản thật bằng tiền nhau, làm như vậy sẽ gộp sai chúng. Cũng không chỉ giữ “dòng nhận cuối” rồi bỏ bản còn lại: nếu các phiên bản mâu thuẫn, cần xác minh chứ không tự chọn bên thắng.

BA nên giữ các khóa `event_id`, `refund_id`, `order_id` và cả hai thời điểm trong bản trích xuất kiểm tra. Các bước kiểm tra xung đột, khử gửi lại theo đúng khóa và gom theo đơn diễn ra sau khi phạm vi đã được xác định. Không nối bảng nhiều dòng rồi kỳ vọng `WHERE` tự sửa được việc nhân bản số tiền.

Trong mẫu này, việc E3 đến muộn không phải bằng chứng giao dịch phát sinh muộn. Đây là lý do BA cần ghi riêng quy tắc phân kỳ và quy tắc dữ liệu đến muộn trong đặc tả hệ thống và tiêu chí nghiệm thu.

## 8. Bài thực hành

### Đề bài

Dùng đúng CTE tại mục 2, không sửa dữ liệu gốc và không dùng lệnh cập nhật hoặc xóa.

1. Trích các lần thử được phép tính tiền, có mã lần thử, mã đơn, trạng thái và số tiền.
2. Trích các thông báo hoàn thuộc lần chốt đầu. Giữ cả hai thời điểm và các khóa nhận diện.
3. Trích các thông báo hoàn thuộc lần đối soát bổ sung, giữ nguyên kỳ nghiệp vụ.
4. Ghi số dòng của từng kết quả và giải thích vì sao E3 vắng ở lần đầu nhưng có ở lần bổ sung.
5. Chỉ ra dòng gửi lại và giải thích vì sao hai khoản 100000 không thể gộp theo số tiền.
6. Viết ba tiêu chí nghiệm thu: một cho trạng thái, một cho cuối kỳ nghiệp vụ, một cho cuối cửa sổ nhận dữ liệu.

Không cần nối bảng hay tính chênh lệch với đối tác trong bài này.

### Ca biên bổ sung, không thay thế dữ liệu gốc

Tự đánh giá từng ca độc lập dưới đây. Đây là kiểm thử điều kiện thời gian, không phải các phiên bản sửa thông báo E1.

| Ca kiểm thử | occurred_at | received_at |
|---|---|---|
| B1 | 30/06/2026 23:59:59.500 | 30/06/2026 23:59:59.900 |
| B2 | 30/06/2026 23:58 | 01/07/2026 00:00 |
| B3 | 30/06/2026 23:58 | 01/07/2026 08:00 |
| B4 | 01/07/2026 00:00 | 01/07/2026 07:00 |

Với mỗi ca, trả lời có thuộc lần đầu và lần bổ sung hay không. Chỉ xét hai điều kiện thời gian, giả định khoản hoàn và số tiền đã hợp lệ.

## 9. Tự đối chiếu

### 9.1. Kết quả lọc trạng thái

| attempt_id | order_id | state | amount |
|---|---|---|---:|
| A2 | D1 | PAID | 900000 |
| A3 | D2 | PAID | 500000 |
| A4 | D4 | PAID | 200000 |

Có **3 dòng**. A1 bị loại do `FAILED`, không phải do số tiền hay mã đơn. Tập được phép tính tiền không đổi giữa hai lần chốt vì không có lần thử mới trong dữ liệu mẫu.

### 9.2. Kết quả lọc thông báo lần đầu

| event_id | refund_id | order_id | amount | occurred_at | received_at |
|---|---|---|---:|---|---|
| E1 | R1 | D1 | 100000 | 30/06 10:00 | 30/06 10:01 |
| E1 | R1 | D1 | 100000 | 30/06 10:00 | 30/06 10:02 |
| E2 | R2 | D1 | 100000 | 30/06 11:00 | 30/06 11:01 |

Có **3 dòng thô**. E3 không đạt điều kiện nhận trước 00:00, dù đạt điều kiện phát sinh trước 00:00.

### 9.3. Kết quả lọc thông báo lần bổ sung

Có **4 dòng thô**: ba dòng trên và dòng sau.

| event_id | refund_id | order_id | amount | occurred_at | received_at |
|---|---|---|---:|---|---|
| E3 | R3 | D2 | 50000 | 30/06 23:58 | 01/07 07:00 |

Cả bốn dòng đều thuộc cùng kỳ nghiệp vụ. E3 được bổ sung vì cửa sổ nhận mở rộng, không phải vì đổi kỳ.

Sau khi xác minh không xung đột và tính mỗi khoản hoàn thật đúng một lần, D1 có hai khoản hoàn tổng 200000, ròng 700000. D2 có ròng 500000 tại lần đầu và 450000 tại lần bổ sung. Các số này là kiểm tra ý nghĩa nghiệp vụ; **không được cộng trực tiếp ba hoặc bốn dòng thô để ra tiền hoàn**.

### 9.4. Kết quả các ca biên

| Ca | Lần đầu | Lần bổ sung | Lý do |
|---|---|---|---|
| B1 | Có | Có | Cả phát sinh và nhận đều trước các mốc tương ứng, kể cả phần lẻ giây. |
| B2 | Không | Có | Nhận đúng 00:00 không nhỏ hơn mốc đầu, nhưng trước 08:00. |
| B3 | Không | Không | Nhận đúng 08:00 không nhỏ hơn mốc bổ sung. |
| B4 | Không | Không | Phát sinh đúng đầu ngày 01/07, nằm ngoài kỳ nghiệp vụ. |

### 9.5. Ví dụ tiêu chí nghiệm thu

- **Trạng thái:** Với A1 có trạng thái FAILED và A2 có trạng thái PAID của cùng D1, truy vấn tập tính tiền chỉ trả A2, không trả A1.
- **Cuối kỳ:** Với khoản hoàn phát sinh đúng 00:00 ngày 01/07/2026, truy vấn không lấy khoản này ở cả hai lần chốt.
- **Cửa sổ nhận:** Với khoản hoàn phát sinh trong kỳ và nhận đúng 00:00 ngày 01/07/2026, lần đầu không lấy, lần bổ sung trước 08:00 có lấy.

Các ca phải được nghiệm thu độc lập để biết chính xác điều kiện nào gây ra kết quả.

## 10. Checklist BA khi duyệt một truy vấn lọc

- [ ] Biết mỗi dòng thuộc đơn, lần thử hay thông báo.
- [ ] Kiểm tra số tiền nguyên dương; không che dòng lỗi bằng bộ lọc tính tiền.
- [ ] Giữ khóa nguồn đủ để tra soát lại.
- [ ] Dùng danh sách trạng thái được phép, không suy diễn từ “không thất bại”.
- [ ] Xác nhận múi giờ và kiểu dữ liệu thời gian.
- [ ] Tách thời điểm phát sinh khỏi thời điểm nhận.
- [ ] Ghi rõ dấu `<` hay `<=` tại mỗi mốc.
- [ ] Giữ nguyên kỳ nghiệp vụ khi chạy bổ sung.
- [ ] Đặt ngoặc cho nhóm `AND`/`OR`, kiểm thử cả nhánh có thể bị bỏ lọt.
- [ ] Đếm dòng sau bộ lọc, chưa coi số dòng là số giao dịch thật.
- [ ] Ghi lại mốc chốt để người khác chạy lại cùng phạm vi.
- [ ] Nếu có xung đột khóa/số tiền, chuyển xác minh và dừng phát hành kết quả.

**Điểm nhớ:** `SELECT` cho biết ta đang xem gì; `WHERE` cho biết ai được vào tập báo cáo. Đối soát đáng tin bắt đầu bằng việc thống nhất đúng hai điều đó.
