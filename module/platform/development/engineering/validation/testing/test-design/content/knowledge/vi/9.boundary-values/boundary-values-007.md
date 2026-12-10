# Biên ngày giờ, thời hạn và chu kỳ lịch

Các lỗi liên quan đến ngày giờ thường xuất hiện ngay tại ranh giới: một quyền truy cập hết hạn sớm hoặc muộn hơn dự kiến, một giao dịch được chấp nhận sai ngày, lịch chạy bỏ qua hoặc chạy lặp một tác vụ, hay kỳ thanh toán bị tính lệch khi tháng kết thúc. Những lỗi này khó phát hiện nếu chỉ kiểm tra một thời điểm nằm giữa khoảng hiệu lực.

Thiết kế kiểm thử giá trị biên cho ngày giờ cần làm rõ **đại lượng đang được giới hạn, múi giờ, độ chính xác, cách xác định đầu mút, quy tắc lịch và nguồn thời gian mà hệ thống sử dụng**. Một thời điểm có thể được biểu diễn bằng UTC, offset hoặc giờ địa phương; một ngày lịch không nhất thiết tương đương với một khoảng 24 giờ; một tháng lịch không có độ dài cố định. Vì vậy, chọn đúng giá trị kiểm thử đòi hỏi hiểu chính xác quy tắc thời gian.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, mục tiêu là chuyển yêu cầu và quy tắc nghiệp vụ thành test case có dữ liệu, kết quả mong đợi và khả năng truy vết rõ ràng. Bài học này tập trung vào biên ngày giờ, thời hạn và chu kỳ lịch; các ví dụ dùng những quy tắc giả định được nêu rõ để minh họa cách thiết kế test.

## 1. Xác định loại thời gian trước khi tìm biên

Không phải mọi giá trị có hình thức ngày hoặc giờ đều biểu diễn cùng một khái niệm. Trước khi chọn dữ liệu, hãy xác định hệ thống đang xử lý loại nào.

| Loại | Ý nghĩa | Ví dụ | Câu hỏi kiểm thử quan trọng |
|---|---|---|---|
| Ngày lịch (*date*) | Một ngày trên lịch, không tự mang giờ hoặc múi giờ | `2026-12-10` | Ngày bắt đầu và kết thúc có được tính bao gồm không? |
| Giờ trong ngày (*time of day*) | Giờ và phút trên đồng hồ, không xác định ngày cụ thể | `09:30` | Giờ địa phương nào? Có đổi theo mùa không? |
| Thời điểm (*instant*) | Một điểm duy nhất trên dòng thời gian | `2026-12-10T02:30:00Z` | So sánh theo UTC hay chuyển sang múi giờ nghiệp vụ? |
| Thời lượng (*duration*) | Khoảng thời gian đo bằng đơn vị liên tục | 90 phút, 24 giờ | Đo bằng thời gian thực đã trôi qua hay thời gian đồng hồ? |
| Khoảng thời gian (*interval*) | Tập hợp các thời điểm từ đầu đến cuối | Từ 09:00 đến 17:00 | Hai đầu mút có được bao gồm không? |
| Chu kỳ lịch (*calendar period*) | Khoảng theo đơn vị lịch như ngày, tháng, quý hoặc năm | Một tháng, một năm | Cộng tháng hoặc năm khi ngày không tồn tại sẽ xử lý ra sao? |
| Lịch lặp (*recurrence*) | Quy tắc tạo nhiều lần chạy theo lịch | Mỗi ngày làm việc lúc 09:00 | Ngày nghỉ, đổi giờ mùa hè và lần chạy trùng được xử lý thế nào? |

Một quy tắc như “liên kết có hiệu lực trong 30 ngày” còn mơ hồ nếu không biết đó là 30 lần chuyển ngày theo lịch, 720 giờ liên tục hay đến hết ngày thứ 30 theo múi giờ của người dùng. Cần làm rõ định nghĩa trước khi tạo test case.

## 2. Mô hình hóa khoảng thời gian và đầu mút

Một khoảng thời gian thường có thời điểm bắt đầu (t_s) và kết thúc (t_e). Hai quy tắc phổ biến là:

- **Khoảng đóng:** ([t_s, t_e]), bao gồm cả thời điểm bắt đầu và kết thúc.
- **Khoảng nửa mở:** ([t_s, t_e)), bao gồm thời điểm bắt đầu nhưng loại trừ thời điểm kết thúc.

Với khoảng nửa mở, điều kiện thuộc khoảng là:

\[
t_s \leq t < t_e
\]

Khoảng nửa mở thường hữu ích khi chia các kỳ liên tiếp vì hai khoảng kề nhau không bị chồng lấn và cũng không có khe hở:

\[
[t_0,t_1) \;\cup\; [t_1,t_2) = [t_0,t_2)
\]

Ví dụ, kỳ báo cáo tháng 12 có thể được xác định từ đầu ngày 1/12 đến đầu ngày 1/1 theo múi giờ nghiệp vụ, loại trừ thời điểm kết thúc. Một giao dịch đúng tại đầu tháng 1 sẽ thuộc kỳ tiếp theo, không bị tính hai lần.

Không có quy tắc đầu mút đúng cho mọi bài toán. Thời hạn nộp hồ sơ, thời gian dùng thử, phiên đăng nhập, đặt chỗ và khoảng đo lường có thể dùng quy tắc khác nhau. Test case phải dựa vào hợp đồng đã xác nhận.

### Bộ giá trị quanh biên

Với một biên thời gian (t_b), hãy chọn các giá trị sát hai phía và ngay tại biên. Nếu độ chính xác được phép là một giây, bộ giá trị có thể là:

| Vị trí | Giá trị | Mục tiêu |
|---|---|---|
| Ngay trước biên | (t_b - 1s) | Kiểm tra phía trước |
| Tại biên | (t_b) | Xác định quy tắc bao gồm hoặc loại trừ |
| Ngay sau biên | (t_b + 1s) | Kiểm tra phía sau |

Nếu hệ thống nhận độ chính xác mili giây, micro giây hoặc nano giây, phải chọn bước nhỏ nhất có thể biểu diễn và được hợp đồng hỗ trợ. Không nên mặc định một giây là “ngay sát” biên.

```mermaid
flowchart LR
    A["t_b - δ<br/>Trước biên"] --> B["t_b<br/>Tại biên"] --> C["t_b + δ<br/>Sau biên"]
    style B stroke-width:3px
```

Trong đó `δ` là độ phân giải phù hợp với kiểu dữ liệu và hợp đồng thời gian. Với một ngày lịch, “ngay trước” có thể là ngày liền trước; với một thời điểm có độ chính xác mili giây, đó có thể là một mili giây trước.

## 3. Độ chính xác và cách biểu diễn thời gian

### Ngày không có giờ và thời điểm có giờ

`2026-12-10` là một ngày lịch. `2026-12-10T00:00:00Z` là một thời điểm cụ thể theo UTC. Hai giá trị này không thể thay thế nhau trong mọi ngữ cảnh.

Nếu nghiệp vụ nói “hạn cuối là ngày 10/12”, cần xác định:

- Hạn kết thúc lúc đầu ngày 10/12 hay hết ngày 10/12?
- Ngày được hiểu theo múi giờ nào?
- Có chấp nhận nộp tại đúng thời điểm kết thúc không?
- Nếu dữ liệu được lưu dưới dạng timestamp, hệ thống chuyển đổi ngày lịch thành khoảng thời điểm ra sao?

Một cách biểu diễn phổ biến cho “toàn bộ ngày 10/12” là khoảng nửa mở từ đầu ngày 10/12 đến đầu ngày 11/12 theo múi giờ đã quy định. Cách này tránh phải tạo một giá trị “23:59:59.999999” phụ thuộc độ chính xác lưu trữ.

### Độ phân giải của dữ liệu

Hệ thống có thể nhận hoặc lưu thời gian với độ phân giải khác nhau:

- Ngày: không có thành phần giờ.
- Phút: `HH:mm`.
- Giây: `HH:mm:ss`.
- Phần lẻ của giây: mili giây hoặc độ chính xác cao hơn.

Khi API nhận timestamp đến mili giây nhưng cơ sở dữ liệu chỉ lưu đến giây, giá trị có thể bị cắt hoặc làm tròn. Điều này ảnh hưởng trực tiếp đến kiểm tra thời hạn. Cần xác định chính sách và kiểm tra cả giá trị đầu vào lẫn giá trị sau khi lưu/đọc lại.

Ví dụ, nếu thời điểm kết thúc là `10:00:00.000` và hệ thống chỉ lưu giây, hai giá trị `09:59:59.999` và `10:00:00.001` có thể bị chuyển đổi khác nhau tùy cách xử lý. Test case nên bao gồm các giá trị sát biên ở đúng độ chính xác của hợp đồng.

### Timestamp, UTC và offset

Một timestamp có thể được biểu diễn bằng UTC (`Z`) hoặc offset như `+07:00`. Ví dụ:

```text
2026-12-10T09:00:00+07:00
2026-12-10T02:00:00Z
```

Hai chuỗi trên biểu diễn cùng một thời điểm. Nếu hệ thống so sánh chuỗi thay vì so sánh thời điểm đã chuẩn hóa, có thể đưa ra kết quả sai. Cần kiểm tra các biểu diễn khác nhau của cùng instant và xác nhận kết quả nghiệp vụ giống nhau.

Offset không giống múi giờ. `+07:00` chỉ cho biết độ lệch tại thời điểm đó; mã múi giờ như `Asia/Ho_Chi_Minh` còn mô tả quy tắc lịch sử và quy tắc thay đổi offset theo thời gian. Khi nghiệp vụ phụ thuộc giờ địa phương, cần xác định mã múi giờ, không chỉ một offset cố định.

## 4. Múi giờ và thời gian địa phương

### Cùng một thời điểm có thể có ngày địa phương khác nhau

Một instant duy nhất có thể tương ứng với ngày và giờ khác nhau ở các múi giờ. Ví dụ, một sự kiện gần nửa đêm UTC có thể vẫn thuộc ngày trước đó ở một múi giờ khác. Nếu hệ thống tính hạn theo ngày địa phương, chuyển đổi múi giờ phải được thực hiện trước khi xác định ngày.

Các câu hỏi cần xác nhận:

- Múi giờ của tổ chức, người dùng, địa điểm hay máy chủ được dùng?
- Múi giờ được lưu cùng dữ liệu hay suy ra từ cấu hình tài khoản?
- Nếu người dùng đổi múi giờ sau khi tạo lịch, lịch có giữ nguyên instant hay giữ nguyên giờ địa phương?
- Khi gửi báo cáo, ngày được nhóm theo UTC hay theo múi giờ nghiệp vụ?

### Giờ địa phương bị thiếu hoặc lặp

Ở những khu vực có áp dụng quy tắc đổi giờ mùa hè (*daylight saving time*, DST), đồng hồ địa phương có thể nhảy tiến hoặc lùi:

- Khi đồng hồ nhảy tiến, một số giờ địa phương không tồn tại.
- Khi đồng hồ lùi, một số giờ địa phương xuất hiện hai lần và có thể ánh xạ tới hai instant khác nhau.

Ví dụ tổng quát, một lịch đặt lúc 02:30 vào ngày đồng hồ nhảy từ 02:00 lên 03:00 sẽ gặp giờ địa phương không tồn tại. Khi đồng hồ lùi qua 02:00, giờ 02:30 có thể xuất hiện hai lần. Chính sách phải quyết định bỏ lần chạy, đẩy sang giờ hợp lệ tiếp theo, chọn lần đầu, chọn lần thứ hai hoặc yêu cầu người dùng chọn rõ.

Việt Nam hiện dùng giờ UTC+07:00 trong ví dụ này, nhưng sản phẩm phục vụ nhiều quốc gia vẫn cần kiểm thử các múi giờ có DST. Không nên giả định quy tắc của một địa điểm áp dụng cho mọi người dùng.

### Các test case múi giờ

| ID | Dữ liệu / tình huống | Kết quả mong đợi |
|---|---|---|
| TZ-01 | Hai timestamp UTC và có offset biểu diễn cùng instant | So sánh và kết quả nghiệp vụ giống nhau |
| TZ-02 | Instant nằm gần nửa đêm UTC nhưng thuộc ngày khác ở múi giờ nghiệp vụ | Ngày báo cáo hoặc hạn được tính theo múi giờ đã xác định |
| TZ-03 | Giờ địa phương rơi vào khoảng bị bỏ qua khi DST nhảy tiến | Xử lý theo chính sách đã công bố; không âm thầm tạo instant sai |
| TZ-04 | Giờ địa phương xuất hiện hai lần khi DST lùi | Chọn đúng lần theo offset hoặc chính sách đã xác định |
| TZ-05 | Người dùng đổi múi giờ sau khi tạo lịch | Lịch giữ instant hoặc giờ địa phương đúng theo hợp đồng |

## 5. Thời hạn và thời điểm hết hiệu lực

Thời hạn (*deadline* hoặc *expiry*) thường là một biên quyết định thao tác còn hợp lệ hay không. Cần xác định rõ thời điểm bắt đầu, thời điểm kết thúc và cách xử lý tại đúng thời điểm kết thúc.

Giả sử liên kết xác minh có hiệu lực trong khoảng nửa mở từ `2026-12-10T09:00:00Z` đến `2026-12-10T10:00:00Z`. Điều kiện hợp lệ là:

\[
09{:}00{:}00Z \leq t < 10{:}00{:}00Z
\]

Các test case:

| ID | Thời điểm sử dụng | Kỳ vọng |
|---|---|---|
| EXP-01 | `08:59:59Z` | Từ chối vì chưa có hiệu lực |
| EXP-02 | `09:00:00Z` | Chấp nhận vì đúng thời điểm bắt đầu |
| EXP-03 | `09:59:59Z` | Chấp nhận vì còn trước thời điểm kết thúc |
| EXP-04 | `10:00:00Z` | Từ chối vì thời điểm kết thúc bị loại trừ |
| EXP-05 | `10:00:01Z` | Từ chối vì đã hết hiệu lực |

Ví dụ này giả định độ chính xác là một giây. Nếu hệ thống nhận phần lẻ giây, cần thêm các giá trị `09:59:59.999`, `10:00:00.000` và `10:00:00.001` theo độ phân giải được hỗ trợ.

### Hết hạn đồng thời với yêu cầu

Một tình huống quan trọng là yêu cầu đến đúng lúc token, phiên hoặc quyền truy cập hết hạn. Kết quả có thể phụ thuộc vào thời điểm hệ thống kiểm tra, thời điểm nhận yêu cầu hoặc thời điểm giao dịch được xác nhận.

Hãy xác định nguồn thời gian có thẩm quyền. Ví dụ, nếu dịch vụ xác thực kiểm tra thời điểm tại lúc xử lý yêu cầu, một yêu cầu gửi trước hạn nhưng đến máy chủ sau hạn có thể bị từ chối. Nếu chính sách dựa trên thời điểm tiếp nhận ở cổng vào, kết quả có thể khác. Cần ghi rõ quy tắc và thiết kế test phù hợp với điểm kiểm tra đó.

Không nên dùng `sleep` thực trong test để chờ hết hạn nếu có thể điều khiển đồng hồ kiểm thử. Hãy dùng đồng hồ giả (*fake clock*) hoặc đồng hồ có thể tiêm (*injectable clock*) để đặt thời gian ngay trước, tại và ngay sau biên một cách ổn định.

## 6. Chu kỳ ngày, tuần, tháng và năm

Chu kỳ lịch không có độ dài cố định theo giây. Một tháng có thể có 28, 29, 30 hoặc 31 ngày; một năm có thể có 365 hoặc 366 ngày. Tuần còn phụ thuộc quy ước ngày bắt đầu tuần và lịch làm việc.

### Ngày cuối tháng

Các quy tắc như “ngày 31 hàng tháng” cần xác định điều gì xảy ra trong tháng không có ngày 31:

- Chạy vào ngày cuối cùng của tháng.
- Bỏ qua tháng đó.
- Dời sang ngày làm việc kế tiếp.
- Dời về ngày hợp lệ gần nhất theo một quy tắc khác.

Không có cách xử lý mặc định phù hợp mọi nghiệp vụ. Ví dụ, lịch thu phí ngày 31 có thể được yêu cầu chạy vào ngày cuối tháng trong tháng 2, nhưng lịch nhắc sinh nhật cần giữ ngày/tháng theo quy tắc riêng.

### Năm nhuận và ngày 29 tháng 2

Trong lịch Gregorian, năm nhuận là năm chia hết cho 4, ngoại trừ năm chia hết cho 100 nhưng không chia hết cho 400. Vì vậy, năm 2000 là năm nhuận, năm 1900 không phải năm nhuận. Quy tắc này tạo ra các biên quan trọng cho lịch lặp, tuổi, thời hạn và tính ngày.

Các trường hợp nên kiểm tra:

- Ngày 28/2 sang 29/2 trong năm nhuận.
- Ngày 28/2 sang 1/3 trong năm không nhuận.
- Ngày 29/2 cộng một năm: chuyển sang 28/2, 1/3 hay xử lý theo chính sách nào?
- Các năm thế kỷ chia hết cho 100 và 400.

### Cộng tháng và cộng năm

“Cộng một tháng” không giống cộng 30 ngày. Ví dụ, từ ngày 31/1 cộng một tháng có thể không có ngày tương ứng trong tháng 2. Thư viện ngày giờ có thể tự động cuộn sang tháng sau, giới hạn về ngày cuối tháng hoặc báo lỗi, tùy công cụ và chính sách.

Test case cần xác định quy tắc nghiệp vụ, không dựa vào hành vi mặc định của thư viện. Ví dụ:

| ID | Ngày gốc | Phép tính | Kết quả theo giả định “giới hạn về ngày cuối tháng” |
|---|---|---|---|
| CAL-01 | 2027-01-31 | Cộng 1 tháng | 2027-02-28 |
| CAL-02 | 2028-01-31 | Cộng 1 tháng | 2028-02-29 |
| CAL-03 | 2028-02-29 | Cộng 1 năm | 2029-02-28 |
| CAL-04 | 2027-03-31 | Trừ 1 tháng | 2027-02-28 |

Các kết quả trên chỉ đúng theo giả định đã ghi. Nếu hợp đồng yêu cầu giữ ngày cuối tháng, giữ ngày số tương ứng hoặc cộng đúng số ngày, test case phải phản ánh chính sách đó.

### Đầu và cuối tuần

Tuần có thể bắt đầu vào Chủ nhật hoặc Thứ hai tùy chuẩn và nghiệp vụ. Một báo cáo tuần, lịch làm việc hoặc hạn nộp vào “cuối tuần” cần xác định:

- Ngày đầu tuần.
- Ngày cuối tuần.
- Múi giờ dùng để xác định ngày.
- Ngày nghỉ lễ và lịch nghỉ riêng của tổ chức.
- Cách dời hạn khi rơi vào ngày nghỉ.

Kiểm tra ngày liền trước và liền sau điểm chuyển tuần, đặc biệt tại giao năm như tuần cuối tháng 12 và tuần đầu tháng 1.

## 7. Thời lượng và ngày lịch không giống nhau

Một khoảng 24 giờ là thời lượng liên tục; một ngày lịch là một bước trên lịch địa phương. Ở múi giờ có DST, một ngày địa phương có thể dài 23 hoặc 25 giờ. Vì vậy, “nhắc lại sau một ngày” có thể khác “nhắc lại sau 24 giờ”.

Ví dụ:

- **Sau 24 giờ:** lấy instant hiện tại cộng 86.400 giây.
- **Cùng giờ ngày hôm sau:** tăng ngày lịch một đơn vị trong múi giờ xác định, giữ giờ địa phương theo chính sách.

Hai cách có thể trùng nhau ở nhiều ngày bình thường nhưng khác nhau khi chuyển DST. Cần xác định ý nghĩa nghiệp vụ trước khi chọn phép tính.

Đối với timeout và thời gian chờ trong một tiến trình, đồng hồ đơn điệu (*monotonic clock*) thường phù hợp hơn đồng hồ lịch vì nó đo thời gian trôi qua và không bị điều chỉnh bởi đồng bộ giờ hệ thống. Đối với lịch hẹn, thời hạn theo ngày hoặc thời điểm giao dịch, cần dùng thời gian lịch có múi giờ thích hợp. Test case nên phân biệt rõ hai loại đồng hồ này.

## 8. Chu kỳ lặp và lịch chạy tác vụ

Lịch lặp (*recurrence*) mô tả quy tắc tạo ra các lần chạy tương lai, chẳng hạn mỗi ngày làm việc lúc 09:00, ngày 1 hàng tháng hoặc mỗi 15 phút. Kiểm thử cần quan tâm cả quy tắc sinh lịch và hành vi thực thi.

Các chiều cần kiểm tra:

- Tần suất: mỗi phút, giờ, ngày, tuần, tháng hoặc năm.
- Mốc bắt đầu và mốc kết thúc của lịch.
- Múi giờ và cách xử lý DST.
- Ngày nghỉ, cuối tuần và ngày làm việc đặc biệt.
- Quy tắc khi ngày trong tháng không tồn tại.
- Tác vụ chạy trễ, chạy trùng hoặc bị bỏ lỡ.
- Tính idempotent khi cùng một kỳ được kích hoạt nhiều lần.
- Chính sách bù (*catch-up*) sau khi hệ thống ngừng hoạt động.

### Ví dụ lịch thu phí hàng tháng

Giả sử quy tắc là thu phí vào ngày cuối cùng của mỗi tháng lúc 02:00 theo múi giờ tài khoản, bắt đầu từ tháng 1 và kết thúc sau tháng 3. Có thể kiểm tra:

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| REC-01 | Tháng có 31 ngày | Chạy ngày 31 lúc 02:00 địa phương |
| REC-02 | Tháng có 30 ngày | Chạy ngày 30 lúc 02:00 địa phương |
| REC-03 | Tháng 2 năm không nhuận | Chạy ngày 28 |
| REC-04 | Tháng 2 năm nhuận | Chạy ngày 29 |
| REC-05 | Đã xử lý kỳ tháng hiện tại, scheduler gửi lại cùng kỳ | Không thu phí lần thứ hai |
| REC-06 | Scheduler ngừng hoạt động qua thời điểm chạy | Bù hoặc bỏ kỳ theo chính sách đã xác định |
| REC-07 | Lịch chạm mốc kết thúc | Không tạo lần chạy sau mốc cuối |

Đây là ví dụ minh họa. Hành vi với giờ địa phương không tồn tại hoặc xuất hiện hai lần do DST phải được quy định nếu lịch dùng múi giờ có thay đổi DST.

### Phân biệt thời điểm dự kiến và thời điểm thực thi

Một tác vụ có thể được lên lịch lúc 09:00 nhưng thực tế bắt đầu lúc 09:00:03 do tải hệ thống. Cần xác định tiêu chí kiểm thử là:

- Tác vụ được kích hoạt đúng kỳ hay không.
- Độ trễ tối đa được phép.
- Tác vụ có bị chạy trùng khi scheduler thử lại không.
- Nếu tác vụ chạy muộn qua ranh giới ngày hoặc kỳ, nó thuộc kỳ nào.

Không nên kiểm tra bằng cách yêu cầu thời điểm bắt đầu khớp tuyệt đối đến mili giây nếu hệ thống chỉ cam kết trong một cửa sổ thời gian. Khi đó, kết quả mong đợi nên mô tả khoảng chấp nhận và dung sai độ trễ đã được phê duyệt.

## 9. Thiết kế test case cho biên ngày giờ

### Xác định dữ liệu và oracle

Mỗi test case nên ghi:

- Múi giờ hoặc mã vùng thời gian.
- Giá trị ngày/giờ đầu vào với định dạng và độ chính xác.
- Quy tắc đầu mút và khoảng hiệu lực.
- Đồng hồ tham chiếu hoặc instant giả lập.
- Trạng thái dữ liệu trước thao tác.
- Hành động hoặc sự kiện kích hoạt.
- Kết quả mong đợi, gồm trạng thái, thời điểm lưu và tác động phụ.
- Nguồn xác thực: yêu cầu, hợp đồng API, quy tắc lịch hoặc quyết định nghiệp vụ.

### Ví dụ: thời hạn nộp hồ sơ

Giả sử hạn nộp là hết ngày 31/12/2026 theo múi giờ `Asia/Ho_Chi_Minh`. Quy tắc được xác nhận là chấp nhận đến hết ngày đó và từ chối từ đầu ngày 1/1/2027. Có thể mô hình hóa thành khoảng nửa mở:

\[
[2026\text{-}12\text{-}31\;00{:}00,\;2027\text{-}01\text{-}01\;00{:}00)
\]

theo múi giờ địa phương đã nêu.

| ID | Thời điểm địa phương | Kết quả mong đợi |
|---|---|---|
| DL-01 | 2026-12-30 23:59:59 | Từ chối vì chưa đến ngày nhận hồ sơ nếu cửa sổ chỉ áp dụng ngày 31/12 |
| DL-02 | 2026-12-31 00:00:00 | Chấp nhận |
| DL-03 | 2026-12-31 23:59:59 | Chấp nhận |
| DL-04 | 2027-01-01 00:00:00 | Từ chối vì đã hết hạn |

Nếu hệ thống nhận timestamp theo UTC, cần chuyển các thời điểm trên sang UTC trước khi gửi và xác nhận chúng vẫn tương ứng với cùng instant. Không nên tự so sánh chuỗi giờ địa phương với timestamp UTC.

### Ví dụ: gia hạn đăng ký sau 30 ngày

Giả sử một quyền truy cập được cấp tại instant `2026-01-31T10:00:00Z` và hết hạn sau một tháng lịch, với chính sách giới hạn về ngày cuối tháng. Hạn sẽ là `2026-02-28T10:00:00Z` trong năm không nhuận theo giả định giữ cùng giờ UTC. Nếu yêu cầu thực tế là 30 ngày liên tục, hạn sẽ là `2026-03-02T10:00:00Z`. Hai kết quả khác nhau rõ rệt.

Trước khi viết test case, phải hỏi “30 ngày” là thời lượng hay chu kỳ lịch. Sau khi được xác nhận, tạo các trường hợp trước, tại và sau hạn, cùng trường hợp cấp quyền vào ngày 29, 30 hoặc 31 của tháng.

## 10. Kiểm soát đồng hồ để kiểm thử ổn định

Test liên quan đến thời gian dễ không ổn định nếu phụ thuộc đồng hồ thật, độ trễ mạng hoặc chờ một khoảng thời gian dài. Có thể giảm vấn đề bằng cách:

- Tiêm một clock abstraction vào thành phần tính thời hạn.
- Dùng fake clock để đặt instant cố định và tiến thời gian có kiểm soát.
- Dùng dữ liệu lịch cố định thay vì lấy “ngày hiện tại” trực tiếp trong test.
- Tránh `sleep` để chờ biên; thay bằng đặt clock hoặc gọi trực tiếp thành phần xử lý khi có thể.
- Cố định múi giờ, locale và cấu hình lịch của môi trường.
- Tách kiểm tra tính toán lịch khỏi kiểm tra scheduler và thời điểm chạy thực tế.
- Ghi instant, offset, zone ID và độ chính xác trong log khi test thất bại.

Ví dụ một test có thể đặt clock ở `09:59:59Z`, gọi chức năng xác minh, sau đó chuyển clock đến `10:00:00Z` và gọi lại. Cách này kiểm tra đúng biên mà không phụ thuộc tốc độ máy hoặc thời gian thực trôi qua.

Với timeout đo thời lượng, dùng monotonic clock hoặc cơ chế giả lập tương ứng. Với lịch ngày tháng, dùng clock có múi giờ và thư viện lịch đã xác định. Không nên thay đồng hồ toàn hệ thống nếu việc đó ảnh hưởng các tiến trình khác trong môi trường kiểm thử.

## 11. Các lỗi thường gặp khi kiểm thử thời gian

- **Không nêu múi giờ:** cùng một chuỗi giờ có thể biểu diễn các thời điểm khác nhau.
- **Nhầm ngày lịch với 24 giờ:** một ngày địa phương có thể không dài đúng 24 giờ ở khu vực áp dụng DST.
- **Không xác định đầu mút:** đúng thời điểm hết hạn có thể bị chấp nhận sai.
- **Dùng giá trị sát biên sai độ phân giải:** kiểm tra một giây trước trong khi hệ thống hỗ trợ nano giây có thể bỏ sót lỗi.
- **So sánh timestamp như chuỗi:** các offset khác nhau có thể biểu diễn cùng instant nhưng chuỗi không giống nhau.
- **Dùng offset thay cho múi giờ:** offset cố định không thể thay thế quy tắc lịch sử và DST của zone ID.
- **Cộng 30 ngày thay cho một tháng:** kết quả khác nhau ở tháng có độ dài khác nhau.
- **Bỏ qua ngày cuối tháng và năm nhuận:** lịch lặp có thể bỏ kỳ hoặc tạo ngày không hợp lệ.
- **Dùng đồng hồ thật trong test:** kiểm thử phụ thuộc tải máy, độ trễ và thời gian chạy.
- **Bỏ qua sự kiện lặp hoặc chạy trễ:** tác vụ có thể xử lý hai lần hoặc mất một kỳ.
- **Không kiểm tra giá trị sau khi lưu:** độ chính xác cơ sở dữ liệu có thể làm thay đổi thời điểm.
- **Không lưu bằng chứng thời gian:** lỗi khó tái hiện nếu thiếu instant, múi giờ, offset và cấu hình.

## 12. Quy trình thiết kế kiểm thử giá trị biên ngày giờ

1. **Làm rõ quy tắc nghiệp vụ.** Xác định loại thời gian, khoảng hiệu lực, thời hạn, chu kỳ, ngoại lệ và hành vi mong đợi.
2. **Chọn miền và hệ quy chiếu.** Ghi ngày lịch hay instant, múi giờ, zone ID, lịch sử dụng và nguồn đồng hồ.
3. **Xác định độ chính xác.** Làm rõ đơn vị nhỏ nhất được nhận, lưu, so sánh và hiển thị.
4. **Quy định đầu mút.** Chọn khoảng đóng, mở hoặc nửa mở; xác định chính xác điều kiện so sánh.
5. **Liệt kê các biên.** Bao gồm thời điểm bắt đầu/kết thúc, nửa đêm, đầu/cuối ngày, tuần, tháng, năm và thời điểm đổi quy tắc lịch.
6. **Chọn giá trị quanh biên.** Lấy giá trị ngay trước, tại và ngay sau biên theo độ phân giải thực tế.
7. **Bổ sung trường hợp lịch đặc biệt.** Xét ngày 29/2, cuối tháng, DST, giờ địa phương thiếu/lặp, ngày nghỉ và giao năm khi thuộc phạm vi.
8. **Xác định oracle.** Dùng quy tắc nghiệp vụ đã phê duyệt, thư viện tham chiếu độc lập hoặc bảng kết quả chuẩn.
9. **Chuẩn bị đồng hồ và dữ liệu.** Dùng fake clock hoặc clock có thể tiêm, fixture ổn định và cấu hình múi giờ cố định.
10. **Kiểm tra tác động phụ.** Xác nhận trạng thái, bản ghi, kỳ tính phí, thông báo, số lần chạy và tính idempotent.
11. **Thiết lập truy vết.** Liên kết test case với yêu cầu, quy tắc thời gian, biên và bằng chứng thực thi.
12. **Chạy lại khi quy tắc thay đổi.** Cập nhật dữ liệu biên, múi giờ, cấu hình lịch và các kỳ liên quan.

### Mẫu test case cho biên thời gian

| Trường | Nội dung cần ghi |
|---|---|
| ID / yêu cầu nguồn | Mã test case và liên kết tới quy tắc |
| Loại thời gian | Date, local time, instant, duration, interval hoặc recurrence |
| Múi giờ | Zone ID và/hoặc offset theo hợp đồng |
| Độ chính xác | Ngày, phút, giây, mili giây hoặc mức khác |
| Khoảng / thời hạn | Giá trị bắt đầu, kết thúc và quy tắc đầu mút |
| Giá trị kiểm thử | Ngay trước, tại và ngay sau biên |
| Clock | Instant giả lập hoặc nguồn thời gian được sử dụng |
| Tiền điều kiện | Trạng thái, cấu hình, lịch và dữ liệu liên quan |
| Thao tác | Hành động hoặc sự kiện cần kiểm tra |
| Kết quả mong đợi | Chấp nhận/từ chối, trạng thái, kỳ lịch và tác động phụ |
| Bằng chứng | Timestamp thô, UTC, zone ID, offset, log và bản ghi |

## 13. Tự rà soát trước khi chấp nhận thiết kế

Trước khi chuyển test case sang chuẩn bị và thực thi, hãy xác nhận:

- Đã xác định đúng loại thời gian và miền cần kiểm tra.
- Múi giờ, zone ID và offset được nêu rõ khi có ảnh hưởng.
- Quy tắc đầu mút và thời điểm hết hạn không còn mơ hồ.
- Độ phân giải của dữ liệu khớp với cách chọn giá trị ngay trước và sau biên.
- Ngày lịch, thời lượng và chu kỳ lịch được phân biệt rõ.
- Các trường hợp cuối tháng, năm nhuận, giao ngày/tuần/năm và DST đã được xem xét khi thuộc phạm vi.
- Lịch lặp có quy tắc cho lần chạy trễ, trùng, bị bỏ lỡ và mốc kết thúc.
- Oracle độc lập và phản ánh chính sách đã được xác nhận.
- Đồng hồ và dữ liệu có thể kiểm soát để test chạy lặp lại.
- Kết quả mong đợi bao gồm cả tác động phụ và dữ liệu sau khi lưu.
- Mỗi test case có liên kết truy vết và bằng chứng đủ để tái hiện.

Thiết kế biên ngày giờ đáng tin cậy bắt đầu từ định nghĩa thời gian chính xác. Khi loại thời gian, múi giờ, độ phân giải, đầu mút và quy tắc lịch được làm rõ, nhóm có thể chọn các giá trị sát biên có ý nghĩa, phát hiện lỗi ở thời hạn và chu kỳ, đồng thời tạo test case có thể chạy lại và truy vết về yêu cầu nghiệp vụ.
