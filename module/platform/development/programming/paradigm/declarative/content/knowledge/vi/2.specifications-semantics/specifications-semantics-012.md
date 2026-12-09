# Đọc một đặc tả bằng dữ liệu vào, điều kiện và tính chất đầu ra

Khi nhận một yêu cầu hoặc một đoạn mô tả khai báo, việc đầu tiên không phải là chọn câu lệnh SQL, viết pipeline Java Stream hay thiết kế thuật toán. Ta cần đọc mô tả để xác định **dữ liệu nào được đưa vào, điều kiện nào quyết định kết quả và kết quả phải có những tính chất gì**. Ba phần này tạo thành khung đọc một đặc tả có thể kiểm tra được.

Một đặc tả có thể được viết bằng ngôn ngữ tự nhiên, biểu thức logic, schema, DSL, truy vấn hoặc tệp cấu hình. Dù hình thức khác nhau, ta vẫn có thể phân tích nó theo cùng một hướng: xác định miền đầu vào, phân biệt điều kiện hợp lệ với điều kiện chọn dữ liệu, rồi diễn đạt các thuộc tính bắt buộc của đầu ra.

## 1. Ba lớp thông tin cần tìm trong đặc tả

Khi đọc một đặc tả, hãy đánh dấu ba lớp thông tin sau.

### 1.1. Dữ liệu vào và miền giá trị

**Dữ liệu vào** (input) là thông tin mà thao tác hoặc engine nhận để tạo kết quả. Một mô tả đầy đủ cần cho biết:

- Đầu vào gồm những thành phần nào: một đối tượng, một danh sách, một luồng sự kiện, một tập quan hệ hay một cấu hình?
- Kiểu của từng thành phần là gì: số nguyên, số thập phân, chuỗi, thời điểm, enum, tập hợp hay kiểu có cấu trúc?
- Miền giá trị nào được phép: số tiền có thể âm không, mã có được rỗng không, thời điểm có múi giờ không?
- Giá trị có thể thiếu hoặc là **NULL** không? Nếu có, ý nghĩa của nó là gì?
- Có ràng buộc giữa nhiều trường không, chẳng hạn thời điểm kết thúc phải sau thời điểm bắt đầu?
- Dữ liệu có thể trùng lặp không? Nếu có, trùng lặp được xem là hai sự kiện hay cùng một sự kiện được gửi lại?

Không nên chỉ ghi tên trường mà bỏ qua miền giá trị. Ví dụ, trường **amount** có thể là số nguyên tính theo đồng, số thập phân tính theo đơn vị tiền tệ, hoặc một chuỗi đã định dạng. Ba cách biểu diễn này có quy tắc so sánh, cộng và làm tròn khác nhau.

Đặc tả cũng cần xác định **đơn vị và miền thời gian**. Một thời điểm dạng UTC khác với một ngày lịch tại múi giờ địa phương. Một khoảng thời gian đóng ở cả hai đầu khác với khoảng nửa mở. Nếu bỏ qua các chi tiết này, hai triển khai có thể xử lý khác nhau ở ranh giới.

### 1.2. Điều kiện và vai trò của từng điều kiện

Từ “điều kiện” có thể chỉ nhiều việc khác nhau. Khi đọc đặc tả, cần phân loại thay vì gom tất cả thành một bộ lọc.

| Loại điều kiện | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tiền điều kiện | Đầu vào phải thỏa gì trước khi xử lý? | Khoảng thời gian bắt đầu phải trước thời điểm kết thúc |
| Ràng buộc dữ liệu | Mỗi bản ghi phải có thuộc tính nào? | Mã giao dịch không rỗng và duy nhất |
| Điều kiện chọn | Bản ghi nào tham gia tính kết quả? | Chỉ lấy giao dịch có trạng thái đã quyết toán |
| Điều kiện quan hệ | Các bản ghi hoặc đối tượng phải liên hệ thế nào? | Mỗi chi tiết đơn hàng phải tham chiếu một đơn hàng tồn tại |
| Điều kiện đầu ra | Kết quả phải đáp ứng thuộc tính nào? | Mỗi tài khoản chỉ xuất hiện một lần |

Phân biệt các loại điều kiện rất quan trọng. Nếu một bản ghi không thỏa điều kiện chọn, nó có thể đơn giản bị loại khỏi phép tính. Nếu bản ghi vi phạm ràng buộc dữ liệu, hệ thống có thể phải từ chối toàn bộ đầu vào hoặc báo lỗi dữ liệu. Hai cách xử lý này có ý nghĩa khác nhau.

Ví dụ, “chỉ tính giao dịch đã quyết toán” là điều kiện chọn. “Mỗi giao dịch phải có mã duy nhất” là ràng buộc dữ liệu. Một giao dịch đang chờ thanh toán không tham gia tổng hợp; hai bản ghi có cùng mã giao dịch có thể là đầu vào sai và cần được phát hiện. Không thể tự suy ra rằng mọi điều kiện đều được xử lý bằng cách lọc bỏ bản ghi.

### 1.3. Tính chất của đầu ra

Đầu ra (output) không chỉ là danh sách các trường cần trả về. Đặc tả còn có thể quy định:

- **Tính đúng (soundness):** mọi phần tử trả về đều thỏa điều kiện cần thiết.
- **Tính đầy đủ (completeness):** mọi phần tử hoặc nhóm đáng lẽ phải có đều xuất hiện.
- **Tính duy nhất:** một khóa hoặc một đối tượng không xuất hiện nhiều lần ngoài ý muốn.
- **Tính toàn vẹn:** các quan hệ và bất biến được giữ đúng, chẳng hạn tổng chi tiết bằng tổng đã tính.
- **Tính xác định:** cùng một đầu vào hợp lệ cho cùng một kết quả theo ngữ nghĩa đã quy định.
- **Thứ tự:** kết quả có cần sắp xếp không, và nếu có thì tiêu chí phụ để phá hòa là gì?
- **Độ chính xác:** số thập phân, làm tròn, đơn vị và sai số cho phép được xác định thế nào?
- **Tính rỗng:** không có dữ liệu phù hợp thì trả danh sách rỗng, giá trị 0, **NULL** hay một trạng thái riêng?

Một yêu cầu chỉ nêu “trả danh sách giao dịch phù hợp” thường chưa đủ. Ta cần biết có giữ bản ghi trùng hay không, thứ tự có ý nghĩa không, và kết quả rỗng được biểu diễn ra sao.

## 2. Đọc một yêu cầu ngôn ngữ tự nhiên thành đặc tả

Xét yêu cầu sau:

> Trong một khoảng thời gian, tính tổng số tiền của các giao dịch đã quyết toán theo từng tài khoản. Trả về mỗi tài khoản một lần, sắp xếp theo tổng tiền giảm dần.

Đây là mô tả mục tiêu, nhưng còn một số điểm cần làm rõ trước khi triển khai:

- Đầu vào có những trường nào?
- Khoảng thời gian có bao gồm thời điểm kết thúc không?
- Giao dịch hoàn tiền hoặc bị đảo có được tính không?
- Dữ liệu trùng mã được xử lý thế nào?
- Tài khoản không có giao dịch phù hợp có xuất hiện với tổng bằng 0 không?
- Hai tài khoản có tổng bằng nhau được sắp xếp thế nào?
- Tiền có thể thuộc nhiều loại tiền tệ không?

Để có một đặc tả xác định, ta thống nhất các giả định minh họa:

1. Đầu vào là danh sách giao dịch; mỗi giao dịch có mã, mã tài khoản, số tiền, loại tiền, trạng thái và thời điểm phát sinh.
2. Mọi giao dịch phải có đủ trường, mã giao dịch duy nhất, số tiền dương và loại tiền là VND.
3. Khoảng thời gian hợp lệ có dạng nửa mở: từ **from** (bao gồm) đến **to** (không bao gồm), với **from < to**.
4. Chỉ giao dịch có trạng thái **SETTLED** và thời điểm nằm trong khoảng được tính.
5. Chỉ tài khoản có ít nhất một giao dịch phù hợp mới xuất hiện trong kết quả.
6. Tổng tiền được cộng chính xác theo đơn vị lưu trữ; không làm tròn trong bước tổng hợp.
7. Kết quả sắp xếp theo tổng tiền giảm dần, sau đó theo mã tài khoản tăng dần.

Các giả định trên là một phần của ví dụ. Một hệ thống thực tế có thể chọn quy tắc khác, nhưng cần ghi rõ lựa chọn.

## 3. Mô hình hóa đầu vào

Ta có thể mô tả miền dữ liệu bằng bảng:

| Trường | Kiểu minh họa | Điều kiện |
|---|---|---|
| transactionId | Chuỗi | Không rỗng, duy nhất trong đầu vào |
| accountId | Chuỗi | Không rỗng |
| amount | Decimal | Lớn hơn 0 |
| currency | Enum/chuỗi | Phải là VND |
| status | Enum | Thuộc miền trạng thái đã định nghĩa |
| occurredAt | Instant | Có giá trị thời điểm hợp lệ |
| from, to | Instant | Cả hai có giá trị và from < to |

Ở đây có hai nhóm điều kiện. Điều kiện trên từng giao dịch xác định một bản ghi hợp lệ. Điều kiện trên **from** và **to** xác định một yêu cầu truy vấn hợp lệ. Nếu một trong các điều kiện này sai, đặc tả cần nói rõ thao tác từ chối toàn bộ yêu cầu, trả lỗi có cấu trúc hay áp dụng một chính sách khác.

Không nên âm thầm thay dữ liệu thiếu bằng giá trị mặc định nếu giá trị mặc định làm thay đổi ý nghĩa. Ví dụ, biến một thời điểm thiếu thành thời điểm hiện tại có thể khiến một giao dịch bất ngờ lọt vào khoảng tính. Tương tự, coi số tiền thiếu là 0 có thể che giấu lỗi dữ liệu.

### 3.1. Miền đầu vào khác với tập bản ghi được chọn

Gọi **I** là danh sách giao dịch đầu vào. Một giao dịch có thể hợp lệ về cấu trúc nhưng không được chọn để tính, ví dụ giao dịch có trạng thái **PENDING**. Ngược lại, một giao dịch có trạng thái **SETTLED** nhưng thiếu mã tài khoản vẫn có thể làm cho toàn bộ đầu vào không hợp lệ.

Ta phân biệt:

- **Miền đầu vào hợp lệ:** các danh sách và tham số thỏa tiền điều kiện, kiểu dữ liệu và ràng buộc dữ liệu.
- **Tập được chọn:** các bản ghi trong đầu vào hợp lệ thỏa vị từ nghiệp vụ dùng để tính kết quả.

Với ví dụ này, vị từ chọn giao dịch **t** là:

\[
P(t) \equiv
t.status = \text{SETTLED}
\land from \leq t.occurredAt < to
\]

Tập giao dịch được chọn:

\[
F = \{t \in I \mid P(t)\}
\]

Ký hiệu trên chỉ có nghĩa sau khi các điều kiện đầu vào đã được xác nhận. Nếu **status** hoặc **occurredAt** có thể là giá trị thiếu, đặc tả cần định nghĩa cách xử lý trước khi áp dụng vị từ.

## 4. Diễn đạt điều kiện đầu ra

Với mỗi mã tài khoản **a** có ít nhất một giao dịch trong **F**, tổng tiền là:

\[
S(a) = \sum_{\substack{t \in F\\t.accountId = a}} t.amount
\]

Kết quả là tập các cặp tài khoản và tổng tiền:

\[
O = \{(a, S(a)) \mid
\exists t \in F: t.accountId = a\}
\]

Từ biểu thức này, ta suy ra các tính chất cần kiểm tra:

1. **Đúng:** mọi tài khoản trong kết quả đều có ít nhất một giao dịch được chọn.
2. **Đầy đủ:** mọi tài khoản có giao dịch được chọn đều xuất hiện trong kết quả.
3. **Tổng chính xác:** tổng của một tài khoản bằng tổng số tiền của tất cả giao dịch được chọn thuộc tài khoản đó.
4. **Duy nhất:** mỗi mã tài khoản xuất hiện đúng một lần.
5. **Không phát sinh tài khoản:** tài khoản không có giao dịch được chọn không xuất hiện.
6. **Thứ tự:** tổng tiền giảm dần; nếu bằng nhau, mã tài khoản tăng dần.
7. **Rỗng:** nếu **F** rỗng thì kết quả là danh sách rỗng.

Hai tính chất đúng và đầy đủ bổ sung cho nhau. Nếu chỉ kiểm tra tính đúng, một triển khai trả về danh sách rỗng luôn có thể vượt qua kiểm tra “không có hàng sai”. Nếu chỉ kiểm tra tính đầy đủ mà không kiểm tra đúng, kết quả có thể chứa thêm các hàng không được phép. Một đặc tả tốt cần cả hai phía.

### 4.1. Phân biệt tập hợp và danh sách

Biểu thức tập hợp **O** mô tả thành viên kết quả nhưng không tự quy định thứ tự. Trong khi đó, yêu cầu “sắp xếp theo tổng tiền giảm dần” biến kết quả thành một danh sách có thứ tự.

Nếu hai tài khoản có cùng tổng tiền, chỉ ghi “giảm dần theo tổng” chưa xác định đầy đủ thứ tự. Ta bổ sung tiêu chí phụ là mã tài khoản tăng dần. Một thứ tự toàn phần như vậy giúp kết quả ổn định hơn giữa các lần chạy và giữa các engine.

Nếu nghiệp vụ không quan tâm thứ tự, không nên kiểm thử thứ tự tình cờ do cơ sở dữ liệu hoặc cấu trúc dữ liệu tạo ra. Nếu nghiệp vụ cần thứ tự, thứ tự phải được nêu trong đặc tả và thực thi rõ ràng.

### 4.2. Kết quả rỗng và nhóm có tổng bằng 0

Hai trường hợp sau không giống nhau:

- Không có giao dịch nào được chọn: kết quả là danh sách rỗng.
- Có giao dịch được chọn nhưng tổng của một nhóm bằng 0: nhóm đó vẫn có thể xuất hiện nếu miền dữ liệu cho phép số tiền âm và dương bù trừ.

Trong ví dụ đang dùng, mỗi giao dịch có số tiền dương nên tổng của nhóm có ít nhất một giao dịch cũng dương. Nếu nghiệp vụ mở rộng để hỗ trợ điều chỉnh hoặc hoàn tiền bằng số âm, cần xem lại miền giá trị và các tính chất suy ra từ đó.

Tài khoản không có giao dịch phù hợp không thể được tạo ra chỉ từ danh sách giao dịch. Nếu yêu cầu muốn hiển thị mọi tài khoản với tổng bằng 0 khi không có giao dịch, đầu vào phải có thêm danh sách tài khoản hoặc một nguồn xác định đầy đủ các tài khoản cần hiển thị.

## 5. Chuyển đặc tả thành biểu thức khai báo

Khi đã hiểu đầu vào, điều kiện và đầu ra, ta có thể chọn cách biểu đạt phù hợp với công cụ.

### 5.1. SQL

Một truy vấn tương ứng với đặc tả minh họa:

~~~sql
SELECT
    account_id,
    SUM(amount) AS total_amount
FROM transactions
WHERE status = 'SETTLED'
  AND occurred_at >= :from
  AND occurred_at < :to
GROUP BY account_id
ORDER BY total_amount DESC, account_id ASC;
~~~

Đọc truy vấn theo đặc tả:

- **WHERE** thể hiện vị từ chọn giao dịch.
- **GROUP BY** tạo một nhóm cho mỗi tài khoản có giao dịch phù hợp.
- **SUM** tính tổng trong từng nhóm.
- **ORDER BY** thực hiện thứ tự đầu ra, gồm cả tiêu chí phá hòa.

Truy vấn này giả định dữ liệu đã đáp ứng các ràng buộc về mã giao dịch, tài khoản, số tiền và loại tiền. Nếu cần phát hiện dữ liệu vi phạm, việc đó phải được thực hiện bằng ràng buộc schema, kiểm tra đầu vào hoặc một bước xác thực riêng. **WHERE** không thay thế cho mọi loại kiểm tra dữ liệu.

Trong SQL, giá trị **NULL** làm cho biểu thức so sánh có thể thành **UNKNOWN**; hàng đó không được giữ bởi **WHERE**. Vì vậy, nếu **status** hoặc **occurred_at** thiếu, truy vấn trên loại hàng đó. Đặc tả phải quyết định đây là chính sách lọc có chủ ý hay dữ liệu lỗi cần được báo cáo.

### 5.2. Java Stream

Một pipeline có thể diễn đạt cùng điều kiện chọn và phép tổng hợp:

~~~java
Map<String, BigDecimal> totals = transactions.stream()
    .filter(t -> t.status() == Status.SETTLED)
    .filter(t -> !t.occurredAt().isBefore(from)
              && t.occurredAt().isBefore(to))
    .collect(Collectors.groupingBy(
        Transaction::accountId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Transaction::amount,
            BigDecimal::add
        )
    ));
~~~

Pipeline này thể hiện việc lọc, nhóm và cộng. Nó dựa trên giả định đầu vào đã được xác thực và các giá trị được truy cập không phải **null**. Nếu không có giả định đó, cần thêm bước kiểm tra và quy định cách báo lỗi.

**Map** không tự bảo đảm thứ tự đầu ra theo tổng tiền. Khi chuyển sang danh sách kết quả, cần sắp xếp theo tổng giảm dần và mã tài khoản tăng dần như hợp đồng yêu cầu. Cũng cần tránh dựa vào thứ tự duyệt của một **HashMap**.

Hai cách biểu đạt trên khác nhau về cú pháp và cơ chế thực thi, nhưng phải giữ cùng ngữ nghĩa. Một truy vấn SQL thiếu điều kiện thời gian hoặc một pipeline Stream thiếu tiêu chí sắp xếp đều không đáp ứng đầy đủ đặc tả, dù vẫn tạo ra dữ liệu có vẻ hợp lý.

## 6. Kiểm tra đặc tả bằng các trường hợp cụ thể

Một cách đọc đặc tả có hiệu quả là tự tạo các trường hợp nhỏ và suy ra kết quả trước khi viết mã. Bảng dưới đây dùng cùng quy tắc đã thống nhất:

| Giao dịch | Tài khoản | Trạng thái | Thời điểm | Số tiền |
|---|---|---|---|---:|
| T1 | A | SETTLED | 10:00 | 100 |
| T2 | A | PENDING | 10:30 | 500 |
| T3 | B | SETTLED | 11:00 | 250 |
| T4 | A | SETTLED | 12:00 | 50 |
| T5 | C | SETTLED | 13:00 | 900 |

Giả sử các thời điểm cùng ngày và cùng múi giờ, khoảng truy vấn là từ 10:00 đến trước 12:00:

- T1 được chọn vì trạng thái đúng và thời điểm ở đầu khoảng được bao gồm.
- T2 bị loại vì chưa quyết toán.
- T3 được chọn.
- T4 bị loại vì thời điểm đúng bằng **to** và đầu cuối này không được bao gồm.
- T5 bị loại vì nằm ngoài khoảng.

Kết quả mong đợi:

| Thứ tự | Tài khoản | Tổng tiền |
|---:|---|---:|
| 1 | B | 250 |
| 2 | A | 100 |

Trường hợp này kiểm tra được trạng thái, ranh giới thời gian, phép nhóm và thứ tự. Ta vẫn cần các trường hợp khác:

| Trường hợp | Kết quả hoặc hành vi cần xác nhận |
|---|---|
| Danh sách đầu vào rỗng | Trả danh sách rỗng |
| Không có giao dịch SETTLED trong khoảng | Trả danh sách rỗng |
| Hai tài khoản có tổng bằng nhau | Sắp theo mã tài khoản tăng dần |
| Có giao dịch đúng tại from | Được tính |
| Có giao dịch đúng tại to | Không được tính |
| Trùng transactionId | Từ chối hoặc báo lỗi theo hợp đồng dữ liệu |
| Thiếu accountId | Báo dữ liệu không hợp lệ theo chính sách đã định |
| from >= to | Từ chối yêu cầu truy vấn |
| Có loại tiền khác VND | Từ chối hoặc áp dụng quy tắc chuyển đổi được đặc tả riêng |

Các trường hợp biên thường phát hiện được nhiều điểm mơ hồ hơn một ví dụ thông thường. Đặc biệt, kiểm tra giá trị ngay tại ranh giới giúp phát hiện nhầm lẫn giữa phép so sánh nhỏ hơn và nhỏ hơn hoặc bằng, giữa ngày lịch và thời điểm, hoặc giữa UTC và múi giờ địa phương.

## 7. Từ tính chất đầu ra đến chiến lược kiểm thử

Mỗi tính chất trong đặc tả nên dẫn đến ít nhất một cách kiểm tra.

| Tính chất | Cách kiểm tra gợi ý |
|---|---|
| Đúng | Với mỗi hàng đầu ra, xác nhận có dữ liệu đầu vào phù hợp tạo nên hàng đó |
| Đầy đủ | Tự tính các khóa có bản ghi phù hợp rồi so sánh với khóa đầu ra |
| Tổng chính xác | Tính lại tổng độc lập từ dữ liệu đầu vào |
| Duy nhất | Kiểm tra số hàng bằng số khóa phân biệt |
| Thứ tự | Kiểm tra từng cặp hàng liền kề theo comparator đã nêu |
| Rỗng | Dùng đầu vào không có bản ghi thỏa điều kiện |
| Tính xác định | Chạy lại với cùng đầu vào và so sánh kết quả theo hợp đồng |

**Kiểm thử theo ví dụ** dùng các bộ dữ liệu nhỏ có kết quả mong đợi đã biết. Cách này phù hợp để xác minh ranh giới thời gian, trạng thái và cách xử lý dữ liệu thiếu.

**Kiểm thử thuộc tính** kiểm tra mệnh đề đúng với nhiều dữ liệu được sinh tự động. Chẳng hạn, nếu thêm một giao dịch **PENDING** mà không thay đổi các giao dịch khác, tổng của mọi tài khoản không được thay đổi.

**Kiểm thử quan hệ** (metamorphic testing) hữu ích khi khó viết đáp án cho một dữ liệu lớn. Có thể đảo thứ tự danh sách đầu vào; kết quả tổng hợp cuối cùng phải không đổi nếu đặc tả không phụ thuộc thứ tự đầu vào. Có thể thêm một giao dịch ngoài khoảng; kết quả cũng phải không đổi.

Khi so sánh kết quả giữa SQL và Java Stream, hãy so sánh theo cùng một hợp đồng: cùng miền dữ liệu, cùng cách xử lý **NULL**, cùng quy tắc thời gian, cùng cách tính tiền và cùng thứ tự. Nếu hai bên dùng giả định khác nhau, phép so sánh không cho biết engine nào sai.

## 8. Các câu hỏi giúp phát hiện đặc tả còn mơ hồ

Trước khi triển khai, hãy đọc lại mô tả và tự hỏi:

1. Có thể liệt kê chính xác mọi trường đầu vào và kiểu của chúng không?
2. Miền giá trị, đơn vị, múi giờ và khả năng thiếu dữ liệu đã rõ chưa?
3. Điều kiện nào làm cho toàn bộ yêu cầu không hợp lệ?
4. Điều kiện nào chỉ dùng để chọn hoặc loại một bản ghi?
5. Nếu có dữ liệu trùng, đó là hai sự kiện hay một lần gửi lặp?
6. Mọi điều kiện đầu ra có thể kiểm tra bằng dữ liệu hoặc phép tính cụ thể không?
7. Đầu ra là tập hợp, đa tập hay danh sách có thứ tự?
8. Khi không có kết quả, biểu diễn chính xác là gì?
9. Có quy tắc làm tròn, sai số hoặc độ chính xác nào không?
10. Có tác dụng phụ hoặc trạng thái nào thay đổi trong lúc xử lý không?

Nếu hai người đọc độc lập có thể đưa ra hai cách hiểu hợp lý nhưng tạo kết quả khác nhau, cần bổ sung ví dụ hoặc quy tắc để chốt ngữ nghĩa. Không nên để chi tiết nghiệp vụ quan trọng phụ thuộc vào mặc định của một thư viện hay engine mà người đọc không được thông báo.

## 9. Áp dụng cùng cách đọc cho các dạng khai báo khác

Ba lớp đầu vào, điều kiện và tính chất đầu ra có thể áp dụng ngoài bài toán truy vấn dữ liệu:

- **SQL:** đầu vào là các quan hệ và tham số; điều kiện là phép lọc, nối, nhóm và ràng buộc; đầu ra là các hàng thỏa ngữ nghĩa truy vấn.
- **Java Stream:** đầu vào là nguồn phần tử; điều kiện là các phép lọc và biến đổi; đầu ra là giá trị hoặc tập hợp được tạo bởi thao tác đầu cuối.
- **Logic và constraint:** đầu vào là biến, miền giá trị và dữ kiện; điều kiện là các mệnh đề phải thỏa mãn; đầu ra là một hoặc nhiều nghiệm hợp lệ, hoặc trạng thái không có nghiệm.
- **DSL:** đầu vào là các khai báo theo ngôn ngữ miền; điều kiện được thể hiện qua cú pháp, kiểu và quy tắc miền; đầu ra là mô hình, truy vấn, kế hoạch hoặc hành động mà DSL định nghĩa.
- **Desired state:** đầu vào là trạng thái mong muốn cùng trạng thái quan sát được; điều kiện mô tả trạng thái đích và các ràng buộc vận hành; đầu ra quan sát được là trạng thái hệ thống sau quá trình điều chỉnh.

Ở mỗi dạng, cần xác định rõ đâu là dữ liệu đầu vào, đâu là điều kiện hợp lệ, đâu là quy tắc chọn hoặc ràng buộc, và đâu là tiêu chí đánh giá kết quả. Khi đã phân tách được các phần này, ta có thể đọc một đặc tả độc lập với công nghệ và chuyển nó sang biểu thức phù hợp.

## 10. Kết luận

Đọc một đặc tả là quá trình chuyển mô tả thành những mệnh đề rõ ràng về dữ liệu, điều kiện và kết quả. Hãy bắt đầu từ miền đầu vào và các giả định, phân biệt tiền điều kiện với ràng buộc dữ liệu và điều kiện chọn, rồi diễn đạt đầu ra bằng các tính chất như đúng, đầy đủ, duy nhất, toàn vẹn, xác định và có thứ tự khi cần.

Khi mỗi điều kiện đều có ý nghĩa rõ ràng và mỗi tính chất đầu ra đều có cách kiểm tra, đặc tả trở thành điểm chung để triển khai bằng SQL, Java Stream, logic/constraint, DSL hoặc desired state. Điều này giúp so sánh các cách thực thi trên cùng một ngữ nghĩa, phát hiện yêu cầu còn mơ hồ và kiểm thử hệ thống dựa trên điều người dùng thực sự cần.
