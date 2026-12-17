# Xây dựng phản ví dụ để loại bỏ ý tưởng sai

Trong lập trình thi đấu, một ý tưởng thường bắt đầu từ trực giác: lấy phần tử lớn nhất, chọn bước rẻ nhất, giữ một trạng thái có vẻ tốt nhất hoặc bỏ qua một nhóm trường hợp. Trước khi cài đặt đầy đủ, cần kiểm tra xem quyết định ấy có luôn an toàn trên miền đầu vào của đề hay không.

**Phản ví dụ** là một đầu vào hợp lệ mà trên đó khẳng định đang xét không đúng. Nếu thuật toán được cho là luôn tối ưu, chỉ cần một đầu vào mà nó trả kết quả kém hơn một phương án hợp lệ khác là đủ bác bỏ tính tối ưu. Không cần biết mọi đầu vào mà nó sai.

Kỹ năng xây dựng phản ví dụ giúp bạn dừng sớm một hướng không đúng, phân biệt lỗi mô hình với lỗi cài đặt và hiểu giả thiết nào thật sự cần cho chứng minh. Nó bổ sung cho chứng minh tính đúng đắn: phản ví dụ bác bỏ một khẳng định tổng quát, còn việc chưa tìm thấy phản ví dụ không chứng minh khẳng định đó đúng.

Sau bài học, bạn cần có khả năng:

- Viết chính xác ý tưởng và khẳng định muốn kiểm tra.
- Tạo dữ liệu hợp lệ đánh vào bước quyết định có thể làm mất đáp án.
- Xác nhận kết quả sai bằng một lập luận hoặc lời giải đối chứng độc lập.
- Phân biệt phản ví dụ của ý tưởng với lỗi của một cài đặt cụ thể.
- Tìm, thu nhỏ và lưu lại phản ví dụ để hỗ trợ sửa lời giải.

## 1. Một phản ví dụ phải bác bỏ điều gì?

### 1.1. Từ khẳng định tổng quát đến một trường hợp cụ thể

Giả sử thuật toán A được khẳng định đúng với mọi đầu vào hợp lệ I:

```text
Với mọi I thuộc miền đầu vào D:
    A(I) đáp ứng yêu cầu bài toán.
```

Muốn bác bỏ, cần tìm:

```text
Một I thuộc D mà A(I) không đáp ứng yêu cầu.
```

Hai phần đều bắt buộc. Nếu đầu vào nằm ngoài D, nó không bác bỏ bảo đảm chỉ được phát biểu trên D. Nếu kết quả của A chỉ khác một đáp án mẫu nhưng vẫn hợp lệ và đề cho phép nhiều đáp án, cũng chưa có phản ví dụ.

Ví dụ, một thuật toán chỉ được chứng minh cho dãy số không âm không bị bác bỏ bởi ca chứa số âm. Ca đó có thể cho thấy thuật toán không mở rộng được sang miền lớn hơn, nhưng không chứng minh nó sai trên miền ban đầu.

### 1.2. Khẳng định càng rõ, phản ví dụ càng dễ tìm

Các câu sau còn thiếu thông tin:

- “Chọn cái tốt nhất trước.”
- “Sắp xếp rồi làm tham lam.”
- “Nếu tổng đủ lớn thì dịch con trỏ.”
- “Giữ trạng thái có giá trị lớn hơn.”

Cần xác định cụ thể:

- Sắp xếp tăng hay giảm theo đại lượng nào?
- Một bước chọn đối tượng nào và loại những đối tượng nào?
- Khi bằng nhau, chọn theo quy tắc gì?
- Một đối tượng được dùng một lần hay nhiều lần?
- Dừng khi nào; không có lựa chọn thì trả kết quả gì?
- Khẳng định là tìm một đáp án hợp lệ, tối ưu hay đếm đúng tất cả đáp án?

Nếu thuật toán còn mơ hồ, một người có thể thay cách hiểu sau mỗi ca sai rồi cho rằng ý tưởng chưa bị bác bỏ. Viết mã giả đủ rõ giúp kiểm tra đúng một phương pháp cụ thể.

### 1.3. Các dạng sai cần phân biệt

| Dạng khẳng định | Điều đủ để bác bỏ |
|---|---|
| Luôn tạo đáp án hợp lệ | Một đầu vào mà kết quả vi phạm điều kiện |
| Luôn tìm được đáp án nếu có | Một đầu vào có nghiệm nhưng thuật toán báo không có |
| Luôn tối ưu | Một đầu vào mà có phương án hợp lệ tốt hơn kết quả thuật toán |
| Đếm đúng | Một đầu vào có thể xác nhận bị đếm thiếu hoặc đếm thừa |
| Luôn kết thúc | Một đầu vào tạo vòng lặp hoặc chuỗi trạng thái không kết thúc |
| Đáp ứng giới hạn tài nguyên | Một phân tích hoặc ca hợp lệ thể hiện công việc vượt ngân sách cần đáp ứng |

Một ca cho thấy chạy quá chậm không tự chứng minh đáp án toán học sai. Một ca Wrong Answer không tự cho biết sai ở ý tưởng hay cài đặt. Hãy ghi rõ điều đã được bác bỏ.

## 2. Ví dụ chính: lấy đồng tiền lớn nhất trước

### 2.1. Đề bài đầy đủ

Có d loại đồng tiền mang giá trị nguyên dương `c₁, …, c_d`. Mỗi loại có số lượng không giới hạn. Hãy tạo đúng số tiền T bằng số đồng ít nhất.

Giả sử:

- `1 ≤ d ≤ 20`.
- Các giá trị đôi một khác nhau, trong khoảng 1 đến `10⁶`.
- Luôn có đồng giá trị 1.
- `0 ≤ T ≤ 10⁶`.
- Được dùng nhiều đồng cùng một loại.
- T = 0 cần 0 đồng.
- Đầu vào là một bộ dữ liệu gồm d, T và d mệnh giá; đầu ra chỉ là số đồng ít nhất.

Đồng 1 bảo đảm luôn tạo được T, nên không cần quy tắc “không có đáp án” trong phiên bản này.

### 2.2. Ý tưởng đang kiểm tra

Thuật toán tham lam G:

```text
remaining = T
count = 0
Khi remaining > 0:
    chọn mệnh giá lớn nhất không vượt remaining
    lấy một đồng đó
    giảm remaining và tăng count
Trả về count.
```

Khẳng định cần kiểm tra là:

> G luôn trả số đồng ít nhất trên mọi hệ mệnh giá hợp lệ.

Lấy đồng lớn giúp giảm số tiền còn lại nhanh ở bước hiện tại. Nhưng điều đó chưa chứng minh tổng số đồng của toàn bộ quá trình là nhỏ nhất.

### 2.3. Một phản ví dụ nhỏ

Chọn hệ mệnh giá `{1,3,4}` và T = 6.

| Bước | Số tiền còn lại trước bước | Đồng tham lam chọn | Số tiền còn lại sau bước |
|---:|---:|---:|---:|
| 1 | 6 | 4 | 2 |
| 2 | 2 | 1 | 1 |
| 3 | 1 | 1 | 0 |

Tham lam dùng ba đồng: `4+1+1`.

Có phương án chỉ dùng hai đồng: `3+3`. Phương án này hợp lệ vì mỗi mệnh giá được dùng không giới hạn. Như vậy kết quả tham lam không tối ưu.

Để xác nhận đáp án tối ưu đúng bằng 2, có thể thêm lập luận: T dương nên không dùng 0 đồng; không có đồng giá trị 6 nên không dùng 1 đồng; phương án hai đồng tồn tại. Vì thế giá trị tối ưu là 2.

Tuy nhiên, để bác bỏ tham lam, chỉ việc đưa ra một phương án hợp lệ hai đồng đã đủ. Không cần giải mọi khả năng nếu đã có kết quả tốt hơn ba đồng.

### 2.4. Phản ví dụ đã chỉ ra bước sai nào?

Sai không nằm ở việc `4+1+1` không tạo được T. Nó là một đáp án hợp lệ. Sai ở khẳng định lựa chọn đồng lớn nhất luôn có thể nằm trong một lời giải tối ưu.

Trong ca này, lời giải hai đồng buộc phải dùng `3+3`; chọn 4 trước khiến phần dư bằng 2 và không còn dùng được đồng 3. Lợi ích trước mắt đã phá cơ hội ghép các lựa chọn tốt hơn về sau.

Không thể sửa bằng đổi cách xử lý hòa vì mệnh giá lớn nhất phù hợp tại mỗi bước là duy nhất. Cũng không thể đổ lỗi cho thứ tự đầu vào nếu thuật toán thật sự chọn mệnh giá lớn nhất.

### 2.5. Từ một ca đến một họ phản ví dụ

Với số nguyên k ≥ 3, xét mệnh giá:

```text
{1, k, k+1}, số tiền T = 2k.
```

Tham lam lấy `k+1`, còn `k−1`, rồi phải dùng `k−1` đồng 1. Tổng cộng là k đồng.

Phương án `k+k` chỉ dùng hai đồng. Với k ≥ 3, không có đồng giá trị 2k nên không thể dùng một đồng; hai đồng là tối ưu.

Nếu áp dụng đúng giới hạn minh họa T ≤ `10⁶`, có thể chọn `3 ≤ k ≤ 500 000`. Không được tăng k vượt giới hạn rồi gọi ca đó là phản ví dụ của đúng phiên bản có ràng buộc này.

Một họ phản ví dụ giúp thấy cấu trúc lỗi: mệnh giá lớn nhất vừa vượt quá một nửa tổng đích, làm phần dư rơi vào miền chỉ có đồng 1. Nó cũng cho thấy đây không phải sự cố tình cờ của riêng số 6.

## 3. Xây dựng phản ví dụ một cách có chủ đích

### 3.1. Tìm chỗ thuật toán loại bỏ lựa chọn

Mỗi thuật toán thường có một bước làm không gian lựa chọn nhỏ đi:

- Chọn một đối tượng rồi loại các đối tượng xung đột.
- Chỉ giữ một trạng thái và bỏ trạng thái khác.
- Dịch con trỏ qua một vị trí không quay lại.
- Cắt nhánh vì cho rằng nhánh ấy không thể tốt hơn.
- Sắp xếp lại dữ liệu hoặc gộp các giá trị bằng nhau.

Hãy hỏi:

> Có thể làm cho lựa chọn vừa bị bỏ chính là thành phần cần cho đáp án tốt nhất không?

Ở bài đổi tiền, chọn đồng lớn nhất làm cho phần dư không còn ghép bằng các đồng cỡ vừa. Vì thế ta chủ động tạo hai đồng cỡ vừa ghép vừa đích, rồi thêm một đồng lớn hơn một chút để “hấp dẫn” lựa chọn tham lam.

### 3.2. Tạo lợi ích cục bộ và chi phí về sau trái chiều

Một cách tham lam dễ sai là tối ưu một bước nhưng không tính hậu quả tiếp theo.

Ví dụ đồ thị có hướng gồm bốn đỉnh S, A, B, T và bốn cạnh:

```text
S → A, trọng số 1
A → T, trọng số 100
S → B, trọng số 2
B → T, trọng số 2
```

Mọi trọng số dương. Nếu ở mỗi đỉnh chọn cạnh đi ra có trọng số nhỏ nhất rồi tiếp tục đến T, thuật toán chọn đường S–A–T, tổng 101.

Đường S–B–T có tổng 4. Bước đầu tốn hơn 1 đơn vị nhưng cả đường rẻ hơn nhiều. Đồ thị không có chu trình, nên phản ví dụ không phụ thuộc vào việc thuật toán bị kẹt trong vòng lặp.

Ca này bác bỏ thuật toán chọn cạnh rẻ nhất tại vị trí hiện tại để tìm đường có tổng nhỏ nhất. Nó không bác bỏ mọi thuật toán tham lam cho đường đi; một thuật toán có trạng thái và tiêu chí lựa chọn khác cần được phân tích riêng.

### 3.3. Làm cho trạng thái “có vẻ kém” hữu ích về sau

Giả sử muốn tìm một tập con có tổng lớn nhất nhưng không vượt 10, mỗi phần tử dùng tối đa một lần. Một ý tưởng sai là sau mỗi phần tử chỉ giữ **một tổng đạt được lớn nhất không vượt 10**, rồi với phần tử mới chỉ chọn giữa giữ tổng ấy hoặc cộng phần tử mới nếu còn vừa.

Với các phần tử theo thứ tự `[6,5,5]`:

1. Sau 6, chỉ giữ 6.
2. Sau 5 đầu tiên, 6+5 vượt 10 nên vẫn giữ 6; trạng thái tổng 5 bị bỏ.
3. Sau 5 thứ hai, vẫn không cộng được vào 6 và kết quả giữ lại là 6.

Nhưng chọn hai phần tử 5 đạt tổng 10. Trạng thái 5 nhỏ hơn 6 ở giữa quá trình lại có phần dung lượng trống phù hợp với tương lai.

Trước khi loại một trạng thái, cần chứng minh trạng thái được giữ thay thế được nó trong **mọi phần đầu vào còn lại** có thể gặp. So sánh một con số hiện tại chưa đủ.

### 3.4. Làm cho thông tin bị gộp trở nên cần thiết

Trong bài đếm đoạn liên tiếp có tổng đúng bằng K, nếu gộp các tổng tiền tố bằng nhau thành một lần xuất hiện, có thể mất số cách.

Với dãy `[0,0]` và K = 0, ba đoạn không rỗng đều có tổng 0:

```text
(1,1), (1,2), (2,2).
```

Các tổng tiền tố đều bằng 0, nhưng ở các vị trí khác nhau. Chỉ lưu việc “đã có tổng 0” không thể tự thay thế việc biết số lần xuất hiện khi cần đếm cặp đầu mút.

Phản ví dụ cho thấy đại lượng nào đã bị bỏ: tần suất, chứ không chỉ giá trị tổng. Nó định hướng cách sửa trạng thái mà chưa tự chứng minh toàn bộ cách sửa là đúng.

## 4. Ưu tiên những ranh giới dễ phá giả định

### 4.1. Ranh giới số lượng và quan hệ

Bắt đầu bằng các cấu hình nhỏ:

- Một phần tử, hai phần tử, ba phần tử.
- Không có lựa chọn hợp lệ, chỉ một lựa chọn, nhiều lựa chọn cạnh tranh.
- Hai đối tượng bằng nhau hoặc trùng một thuộc tính.
- Hai khoảng tiếp giáp đúng tại một đầu mút.
- Đồ thị chỉ có một đường, rồi thêm một nhánh thay thế.
- Hai trạng thái cùng tốt ở hiện tại nhưng khác khả năng mở rộng.

Đừng cố nhét tất cả đặc điểm vào một ca ngay từ đầu. Một ca chỉ có vài đối tượng thường giúp xác định rõ điều kiện làm ý tưởng thất bại.

### 4.2. Phân biệt số 0, số âm và dấu bằng

Chỉ dùng các giá trị được phép, nhưng không bỏ qua chúng nếu đề cho phép:

- Số 0 có thể tạo nhiều đáp án cùng tổng hoặc làm một đại lượng không tăng nghiêm ngặt.
- Số âm có thể phá tính đơn điệu của tổng khi mở rộng đoạn.
- Tổng bằng ngưỡng phân biệt `<` với `≤`.
- Khoảng có đầu cuối bằng nhau có thể được phép hay không tùy định nghĩa.

Ví dụ, nếu đề chọn lịch dùng khoảng nửa mở `[s,e)`, hai công việc `[0,1)` và `[1,2)` không chồng lấn. Một cài đặt yêu cầu công việc sau bắt đầu **lớn hơn** thời điểm kết thúc trước sẽ chọn thiếu.

Đây là phản ví dụ cho dấu so sánh của cài đặt. Nếu ý tưởng ban đầu nói rõ cho phép tiếp giáp, không cần bỏ toàn bộ thuật toán chỉ vì mã đã dùng sai dấu.

### 4.3. Đừng chỉ thử những dữ liệu thuận lợi

Với tham lam, dữ liệu tăng đều hoặc cân đối có thể vô tình làm các lựa chọn tốt trùng với lựa chọn tối ưu. Hãy tạo chênh lệch: một đối tượng hấp dẫn cục bộ nhưng xung đột với nhiều đối tượng khác; một nhánh rẻ trước mắt nhưng đắt phía sau; nhiều giá trị nhỏ có thể ghép tốt hơn một giá trị lớn.

Với phương pháp dựa vào cắt nhánh hoặc dừng sớm, tạo trường hợp ít cơ hội dừng. Với phương pháp đếm, tạo nhiều phần tử trùng để kiểm tra tần suất và đếm trùng.

Các kiểu này là hướng đặt câu hỏi, không phải bằng chứng mọi thuật toán thuộc nhóm đó đều sai.

## 5. Quy tắc hòa và thuật toán chưa xác định đầy đủ

### 5.1. Một lần chạy tệ có thể chỉ bác bỏ một quy tắc hòa

Giả sử ý tưởng nói “chọn đối tượng có điểm cao nhất”, nhưng có nhiều đối tượng cùng điểm. Nếu một cách chọn hòa dẫn đến sai, cần diễn đạt kết luận đúng mức:

- Nếu thuật toán cho phép chọn tùy ý và tuyên bố mọi lựa chọn đều đúng, một nhánh sai đủ bác bỏ tuyên bố đó.
- Nếu thuật toán đã quy định cách phá hòa cụ thể, phản ví dụ phải được chạy đúng quy tắc ấy.
- Nếu ý tưởng chưa có quy tắc hòa, ca tìm được chỉ ra phần còn thiếu; chưa thể khẳng định mọi cách hoàn thiện ý tưởng đều thất bại.

Không sửa quy tắc hòa riêng cho từng đầu vào mà không tạo ra một thuật toán thống nhất.

### 5.2. Tìm phản ví dụ tránh phụ thuộc hòa khi có thể

Trong ca `{1,3,4}`, T = 6, lựa chọn đồng lớn nhất là duy nhất. Trong đồ thị S–A–T và S–B–T, trọng số cạnh đầu tiên khác nhau. Những ca này giúp tập trung vào tiêu chí chọn chính thay vì tranh luận về cách phá hòa.

Nếu bản chất lỗi nằm ở trường hợp bằng nhau, phải giữ các giá trị bằng nhau và ghi rõ chúng hợp lệ. Không cần tránh hòa bằng mọi giá; cần biết hòa đang đóng vai trò gì trong lập luận.

### 5.3. Kết quả khác nhau chưa chắc một kết quả sai

Nếu đề yêu cầu in một phương án bất kỳ, hai lời giải có thể in hai tập vị trí khác nhau nhưng đều đúng. Khi đối chiếu:

1. Kiểm tra định dạng.
2. Kiểm tra điều kiện hợp lệ của từng phương án.
3. So sánh giá trị mục tiêu nếu có tối ưu.
4. Kiểm tra quy tắc hòa chỉ khi đề yêu cầu.

Không dùng việc khác chuỗi đầu ra làm phản ví dụ trong một bài có nhiều phương án được chấp nhận.

## 6. Tìm phản ví dụ bằng một chương trình nhỏ

### 6.1. Tách ba vai trò

Một công cụ tìm ca sai thường gồm:

| Thành phần | Vai trò |
|---|---|
| Bộ sinh | Tạo đầu vào trong một miền nhỏ nhưng hợp lệ |
| Thuật toán cần kiểm tra | Thực hiện đúng ý tưởng đang bị nghi ngờ |
| Lời giải đối chứng | Tính kết quả đúng bằng phương pháp dễ xác nhận |

Bộ so sánh cần phù hợp hợp đồng đầu ra. Với bài đổi tiền chỉ in số lượng, có thể so sánh trực tiếp hai số. Với bài in phương án tùy ý, cần kiểm tra tính hợp lệ và giá trị của phương án.

### 6.2. Lời giải đối chứng cho bài đổi tiền

Đặt `best[s]` là số đồng ít nhất để tạo số tiền s. Do mệnh giá dương và có đồng 1:

```text
best[0] = 0
best[s] = min(best[s-c] + 1) trên các mệnh giá c ≤ s.
```

Mọi phương án cho số tiền s có một đồng cuối cùng c. Bỏ đồng ấy, phần còn lại tạo `s-c`; ngược lại, thêm c vào một phương án cho `s-c` tạo phương án cho s. Công thức vì vậy xét đầy đủ các khả năng của đồng cuối cùng.

Phương pháp cần `O(dT)` thời gian và `O(T)` bộ nhớ. Nó phù hợp làm đối chứng trên đích nhỏ. Không nhất thiết phù hợp với mọi giới hạn lớn của phiên bản minh họa.

### 6.3. Mã Python tìm ca sai trong một miền hữu hạn

Đoạn sau xét các hệ có ba mệnh giá, luôn chứa 1, các mệnh giá còn lại từ 2 đến 8 và T từ 1 đến 30:

```python
from itertools import combinations


def greedy_count(coins, target):
    count = 0
    remaining = target
    for coin in sorted(coins, reverse=True):
        used, remaining = divmod(remaining, coin)
        count += used
    return count


def optimal_count(coins, target):
    best = [target + 1] * (target + 1)
    best[0] = 0
    for amount in range(1, target + 1):
        for coin in coins:
            if coin <= amount:
                best[amount] = min(best[amount],
                                   best[amount - coin] + 1)
    return best[target]


def find_counterexample():
    for other_coins in combinations(range(2, 9), 2):
        coins = (1,) + other_coins
        for target in range(1, 31):
            actual = greedy_count(coins, target)
            expected = optimal_count(coins, target)
            if actual != expected:
                return coins, target, actual, expected
    return None


print(find_counterexample())
```

Hàm tham lam dùng chia lấy phần nguyên để gộp nhiều lần chọn cùng mệnh giá. Do mệnh giá được xét giảm dần và số lượng không giới hạn, nó thực hiện cùng quyết định với thuật toán chọn từng đồng lớn nhất.

Hàm đối chứng dùng một mô hình khác là tối ưu theo tổng, giúp tránh sao chép chính quy tắc đang cần kiểm tra. Dù vậy, vẫn nên kiểm tra nó bằng các ca có thể tính tay như T = 0, hệ chỉ có đồng 1, hoặc `{1,3,4}` với T = 6.

Nếu công cụ không tìm thấy ca sai, kết luận chỉ là chưa thấy sai trong miền đã duyệt. Không được mở rộng thành “tham lam đúng với mọi mệnh giá”.

### 6.4. Sinh có hệ thống trước khi chỉ sinh ngẫu nhiên

Miền nhỏ có thể được duyệt hết thường bao phủ các góc như giá trị trùng, số 0 hoặc ngưỡng bằng nhau rõ hơn một số lượng nhỏ dữ liệu ngẫu nhiên.

Sinh ngẫu nhiên hữu ích khi không gian lớn hơn, nhưng cần giữ hạt giống hoặc toàn bộ đầu vào gây sai để tái hiện. Nên bổ sung cấu trúc có chủ đích: với đổi tiền, thử các đồng cỡ vừa ghép đúng đích và một đồng lớn hơn để hấp dẫn tham lam.

Không tăng kích thước vô hạn rồi để lời giải đối chứng trở thành nút thắt. Mục đích là tìm một khác biệt có thể giải thích, không phải tạo đầu vào lớn nhất có thể.

## 7. Thu nhỏ phản ví dụ mà vẫn giữ lỗi

### 7.1. Xóa chi tiết không cần thiết

Giả sử đã thấy một hệ nhiều mệnh giá và số tiền lớn làm tham lam sai. Có thể thử:

1. Bỏ bớt mệnh giá không cần, nhưng vẫn giữ mệnh giá 1 theo hợp đồng.
2. Giảm T.
3. Giảm hoặc đơn giản hóa các mệnh giá trong khi giữ chúng dương và đôi một khác nhau.
4. Sau mỗi thay đổi, tính lại tham lam và tối ưu để xác nhận sai lệch còn tồn tại.

Không thể giả định một ca nhỏ hơn tự động giữ lỗi. Xóa một đồng có thể làm cả tham lam lẫn tối ưu thay đổi.

### 7.2. “Tối giản” khác với “nhỏ nhất tuyệt đối”

Một ca tối giản theo thao tác đang thử có thể không bỏ thêm được mệnh giá nào mà vẫn sai. Điều này không chứng minh không tồn tại một ca khác nhỏ hơn theo số tiền hoặc giá trị lớn nhất.

Nếu muốn khẳng định “phản ví dụ nhỏ nhất”, phải nói rõ tiêu chí: ít phần tử nhất, T nhỏ nhất, giá trị lớn nhất nhỏ nhất hay thứ tự từ điển của dữ liệu. Sau đó cần căn cứ loại hết các trường hợp nhỏ hơn theo tiêu chí ấy.

Trong thực hành, một ca nhỏ đủ để người khác tự kiểm tra thường đã đáp ứng mục tiêu. Không cần mất nhiều thời gian chứng minh nhỏ nhất nếu điều đó không giúp sửa ý tưởng.

### 7.3. Giữ lại điểm gây lỗi

Nếu lỗi phụ thuộc hai giá trị bằng nhau, đừng sửa chúng thành khác nhau trong lúc thu nhỏ. Nếu lỗi cần một đường vòng, đừng xóa cạnh nối đường đó. Nếu lỗi do có số 0, giữ ít nhất cấu hình 0 cần thiết.

Hãy ghi một câu mô tả cơ chế: “chọn đồng lớn tạo phần dư đắt”, “trạng thái nhỏ có thể mở rộng tốt hơn”, “nhiều vị trí cùng giá trị bị gộp”. Câu này hướng dẫn việc thu nhỏ có mục đích.

## 8. Ý tưởng sai hay mã nguồn sai?

### 8.1. Đối chiếu ba tầng

Khi có đầu vào gây lỗi, so sánh:

```text
Yêu cầu của đề
      ↓
Mã giả của thuật toán
      ↓
Mã nguồn đang chạy.
```

- Nếu mã giả đã tạo kết quả sai, cần sửa ý tưởng hoặc chứng minh còn thiếu.
- Nếu mã giả đúng trên ca đó nhưng chương trình thực hiện khác, cần sửa cài đặt.
- Nếu cả hai giải một biến thể khác đề, cần sửa mô hình.

Ví dụ, thuật toán chọn lịch có thể nói rõ dùng `start >= lastEnd`, còn mã dùng `start > lastEnd`. Hai khoảng tiếp giáp bác bỏ mã, chưa bác bỏ tiêu chí chọn lịch của mã giả.

### 8.2. Sai số và tràn số cũng cần chứng cứ đúng lớp

Giả sử tổng tối đa là `2 × 10¹⁴` nhưng chương trình dùng số nguyên có dấu 32 bit. Một ca giá trị lớn có thể làm chương trình sai do tràn số. Nó không chứng minh công thức cộng tổng sai về toán học.

Trong C++, tràn số nguyên có dấu là hành vi không xác định. Không nên viết phân tích dựa vào việc nó chắc chắn quay vòng thành một giá trị cố định; hãy chỉ ra miền biểu diễn không đủ và đối chiếu hành vi thực tế của chương trình khi cần tái hiện.

Tương tự, nếu bài yêu cầu một mức sai số cho số thực, việc hai số khác nhau ở một chữ số không tự bác bỏ kết quả. Phải đối chiếu tiêu chí chấp nhận của đề.

### 8.3. Không vá riêng phản ví dụ

Sau ca `{1,3,4}`, T = 6, thêm câu lệnh riêng “nếu T bằng 6 thì trả 2” không sửa được khẳng định tổng quát. Họ `{1,k,k+1}`, T = 2k cho thấy lỗi nằm ở cấu trúc lựa chọn.

Một thay đổi đúng phải có quy tắc thống nhất và một lập luận mới: vì sao mọi đầu vào hợp lệ được xử lý. Sau đó kiểm thử lại phản ví dụ cũ và các ca liên quan.

Nếu thay tiêu chí tham lam mà không chứng minh, hãy xem đó là một thuật toán mới cần tiếp tục tìm phản ví dụ, không phải mặc nhiên đã đúng.

## 9. Viết báo cáo phản ví dụ ngắn nhưng đủ kiểm chứng

Một phản ví dụ có thể được trình bày theo mẫu:

```text
Khẳng định cần bác bỏ:
Miền đầu vào và các giả thiết liên quan:
Đầu vào cụ thể:
Quyết định của thuật toán:
Kết quả thuật toán:
Đáp án đúng hoặc một phương án tốt hơn:
Vì sao phương án đối chiếu hợp lệ:
Kết luận và bước gây sai:
```

Ví dụ hoàn chỉnh cho đổi tiền:

```text
Khẳng định: luôn lấy đồng lớn nhất sẽ dùng ít đồng nhất.
Đầu vào hợp lệ: các đồng 1,3,4; số tiền 6; dùng không giới hạn.
Tham lam: 4+1+1, dùng 3 đồng.
Phương án tốt hơn: 3+3, dùng 2 đồng.
Tính hợp lệ: đồng 3 có trong hệ và được dùng nhiều lần.
Kết luận: tham lam không luôn tối ưu; chọn 4 làm mất cách ghép 3+3.
```

Với bài chỉ cần bác bỏ tính tối ưu, phương án tốt hơn là đủ. Với bài đếm, nên liệt kê hoặc dùng cách độc lập để xác định số lượng đúng, vì một danh sách chưa đầy đủ có thể khiến bạn nhầm chương trình đúng thành sai.

Lưu ca vào bộ kiểm tra hồi quy sau khi sửa. Một kết quả chấm như “sai test 12” mà không có dữ liệu và giải thích không cung cấp cùng mức thông tin.

## 10. Khi chưa tìm thấy phản ví dụ

Không tìm được có thể vì ý tưởng đúng, miền thử quá hẹp, dữ liệu chưa đánh vào bước quyết định hoặc chương trình đối chứng cũng có lỗi.

Hãy chuyển câu hỏi sang chứng minh:

- Có bất biến nào được giữ sau mỗi bước?
- Có thể đổi lựa chọn đầu của một lời giải tối ưu thành lựa chọn thuật toán mà không làm xấu kết quả không?
- Trạng thái bị loại có thật sự bị trạng thái còn lại thay thế trong mọi phần tiếp theo không?
- Mọi ứng viên được xét ít nhất một lần và nhiều nhất một lần chưa?
- Điều kiện nào trong đề được dùng để bảo đảm bước ấy?

Nếu chứng minh bị kẹt ở một mệnh đề, mệnh đề đó trở thành mục tiêu tìm phản ví dụ tiếp theo. Chẳng hạn, câu “trạng thái tổng lớn hơn luôn tốt hơn” gợi ý tạo một phần còn lại chỉ ghép được với trạng thái nhỏ.

Kết quả Accepted cũng không tự thay thế lập luận. Nó cho thấy chương trình đã vượt bộ kiểm thử của hệ thống, còn chứng minh giải thích vì sao phương pháp đúng trên toàn miền đã phát biểu.

## 11. Bài tập tự xây dựng phản ví dụ

Các tình huống độc lập. Hãy tạo đầu vào nhỏ, chạy đúng ý tưởng được mô tả và đưa ra kết quả đối chiếu trước khi đọc gợi ý.

### Bài A: đồng lớn nhất

Dùng mệnh giá `{1,4,5}`, số lượng không giới hạn. Tìm một số tiền làm cách lấy đồng lớn nhất không tối ưu.

### Bài B: chỉ kiểm tra một hướng cạnh

Bài toán cho đồ thị vô hướng với hai đỉnh u và v, một cạnh nối u–v. Cài đặt chỉ thêm v vào danh sách kề của u. Hãy chọn một truy vấn kiểm tra khả năng đi tới để làm lộ lỗi.

### Bài C: một đầu phải chỉ cộng một đáp án

Cho dãy không âm, cần đếm đoạn liên tiếp không rỗng có tổng K. Một ý tưởng luôn cộng tối đa một đoạn cho mỗi đầu phải. Hãy tìm dãy ít phần tử làm ý tưởng không đủ khả năng đếm mọi đáp án.

### Bài D: bỏ qua quy tắc hòa

Bài yêu cầu tìm phần tử lớn nhất và in vị trí xuất hiện đầu tiên của nó. Chương trình duyệt từ trái sang phải nhưng cập nhật vị trí khi `a[i] >= best`. Hãy đưa ca làm kết quả sai.

### Bài E: phản ví dụ không hợp lệ

Một thuật toán đã được nêu chỉ áp dụng khi mọi phần tử không âm. Có người dùng dãy `[3,-2,1]` để khẳng định thuật toán sai trên đề chỉ cho số không âm. Kết luận ấy thiếu điều kiện gì?

### Gợi ý đối chiếu

**A.** Chọn T = 8. Tham lam lấy `5+1+1+1`, bốn đồng; phương án `4+4` dùng hai đồng. Không có đồng 8, nên hai đồng cũng là tối ưu.

**B.** Hỏi có đi từ v đến u không. Đồ thị gốc cho phép vì cạnh vô hướng, nhưng cấu trúc chỉ lưu u→v có thể báo không đi được. Ca này bác bỏ cách lưu cạnh của cài đặt, không bác bỏ nguyên lý duyệt đồ thị.

**C.** Dãy `[0,0]`, K = 0 có ba đoạn, nhưng chỉ có hai đầu phải. Nếu mỗi đầu phải cộng tối đa một, tổng không vượt hai và chắc chắn đếm thiếu.

**D.** Dãy `[7,7]` phải in vị trí 1, nhưng cập nhật cả khi bằng nhau khiến chương trình in 2. Cần giữ đúng quy tắc xuất hiện đầu tiên, chẳng hạn chỉ đổi vị trí khi gặp giá trị lớn hơn.

**E.** Đầu vào phải thuộc miền áp dụng của khẳng định. Ca có số âm chỉ cho thấy không thể mở rộng bảo đảm một cách tự động; chưa bác bỏ tính đúng đắn trên đầu vào không âm.

Trước khi đầu tư vào một ý tưởng chưa có chứng minh, hãy viết rõ bước quyết định rồi chủ động tạo trường hợp làm bước ấy bất lợi. Khi có ca sai, giải thích cơ chế, thu nhỏ và sửa ở đúng lớp. Khi không có ca sai, tiếp tục xây dựng lập luận thay vì biến việc thử nghiệm thành một lời bảo đảm chưa có căn cứ.