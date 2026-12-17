# Đánh giá tiến bộ bằng chất lượng giải bài và độ ổn định

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt việc “nộp được nhiều bài” với năng lực tự giải bài mới.
- Ghi nhận chất lượng phân tích, chứng minh, cài đặt và kiểm thử thay vì chỉ đếm kết quả Accepted.
- So sánh các đợt luyện tập có độ khó tương đương và nhận ra sai lệch khi đo.
- Dùng dữ liệu vài tuần để chọn việc cần sửa trong lộ trình luyện tập.

Trong lập trình thi đấu, lời giải phải đúng trong giới hạn thời gian và bộ nhớ. Tiến bộ vì thế không chỉ là làm nhanh hơn. Đó còn là chọn thuật toán phù hợp hơn, ít lặp lại lỗi hơn và giữ được chất lượng khi gặp bài mới hoặc có áp lực thời gian.

## 1. Vì sao số bài đã làm chưa đủ?

Giả sử hai tuần liên tiếp bạn đều có 20 bài Accepted (AC, được hệ thống chấm chấp nhận):

- Tuần đầu: 15 bài đã biết cách giải, 5 bài đọc lời giải rồi cài lại.
- Tuần sau: 12 bài mới tự giải, 4 bài cần gợi ý, 4 bài ôn lại sau một tuần.

Hai con số AC bằng nhau nhưng mô tả hai hoạt động học khác nhau. Không thể suy ra mức tiến bộ chỉ từ tổng AC.

Tương tự, một bài AC sau nhiều lần sửa theo kết quả chấm vẫn có giá trị học tập. Tuy nhiên, nó chưa chứng minh rằng bạn có thể giải thích tính đúng đắn, nhận ra nguy cơ tràn số hoặc giải một biến thể mà không nhìn lại mã cũ.

Hãy phân biệt ba lớp bằng chứng:

| Lớp | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Kết quả | Chương trình có được chấp nhận không? | Verdict từ hệ thống chấm |
| Chất lượng | Bạn có biết vì sao lời giải đúng và đủ hiệu quả không? | Phân tích ràng buộc, lập luận, mã, bộ kiểm thử |
| Độ bền năng lực | Bạn có làm được lại trong hoàn cảnh tương đương không? | Bài mới cùng kỹ năng, phiên luyện có giờ, ôn sau một khoảng nghỉ |

AC là một bằng chứng quan trọng, không phải toàn bộ bằng chứng. Mẫu kiểm thử của đề chỉ là một vài ví dụ; việc qua mẫu càng không thay thế được lập luận đúng.

## 2. Chọn đơn vị đo: một lần thử có điều kiện rõ ràng

### 2.1. Quy định trước khi bắt đầu

Một lần thử nên có các điều kiện được ghi trước:

1. Bài mới hay bài ôn lại?
2. Nhóm kỹ năng và khoảng độ khó dự kiến là gì?
3. Có bao nhiêu phút để tự giải trước khi mở gợi ý?
4. Được dùng tài liệu nào, chẳng hạn tài liệu cú pháp hoặc thư viện chuẩn?
5. Khi hết thời gian, ghi nhận kết quả rồi mới chuyển sang học lời giải như thế nào?

Ví dụ: “Bốn bài mới về mảng và tổng tiền tố, mỗi bài tối đa 35 phút tự lực, không xem nhãn thuật toán hay lời giải. Được tra cú pháp. Sau thời gian đó vẫn tiếp tục học, nhưng tách phần có hỗ trợ khỏi kết quả tự lực.”

Mốc 35 phút chỉ là ví dụ của một kế hoạch, không phải chuẩn bắt buộc. Chọn mốc phù hợp rồi giữ nhất quán trong đợt so sánh.

**Phân biệt hai loại giới hạn:**

- Thời gian làm bài của người học: vài chục phút trong phiên luyện.
- Thời gian chạy và bộ nhớ của chương trình: các giới hạn do đề bài quy định.

Giải xong trong 20 phút không cứu được thuật toán quá chậm. Chương trình chạy nhanh cũng không có nghĩa là bạn đã quản lý thời gian thi tốt.

### 2.2. Ghi đúng mức hỗ trợ

Dùng ba nhãn đơn giản:

- **Tự lực:** không nhận gợi ý về ý tưởng, không đọc lời giải hoặc mã giải.
- **Có gợi ý:** nhận ít nhất một định hướng, nhưng chưa đọc lời giải đầy đủ.
- **Đã đọc lời giải:** xem đủ ý tưởng để triển khai, hoặc xem mã giải.

Tra cú pháp có thể được phép trong quy định của bạn; phải ghi rõ để các đợt đo dùng cùng điều kiện. Nhìn một nhãn như “binary search” cũng có thể là gợi ý đáng kể nếu thử thách chính là nhận ra kỹ thuật.

Thêm một cột riêng cho **lần đầu / ôn lại**. Tự cài lại bài đã đọc lời giải là hoạt động ôn tập, không được chuyển thành “bài mới tự lực”.

Học có hỗ trợ không phải thất bại. Cần ghi đúng để biết sự tiến bộ đến từ khả năng tự tìm lời giải hay từ lượng tài liệu đã tiếp xúc.

### 2.3. Giữ cả lần thử chưa thành công

Danh sách đo phải chứa cả:

- Bài hết giờ chưa có ý tưởng.
- Bài có thuật toán nhưng chưa cài xong.
- Bài đã nộp nhưng còn Wrong Answer, Time Limit Exceeded hoặc lỗi chạy.
- Bài chỉ AC sau khi đã vượt thời gian tự lực.

Nếu chỉ ghi bài AC, dữ liệu sẽ làm năng lực có vẻ tốt hơn thực tế. Có thể ghi nhận thành quả học tiếp sau buổi luyện, nhưng không sửa ngược kết quả tại thời điểm hết giờ.

## 3. Đánh giá chất lượng bằng một bảng tiêu chí ngắn

Dùng cùng một bảng cho các bài trong cùng giai đoạn. Mỗi tiêu chí có mức 0, 1 hoặc 2; tổng tối đa là 10.

| Tiêu chí | 0: chưa có bằng chứng | 1: có nhưng thiếu | 2: rõ ràng và kiểm tra được |
|---|---|---|---|
| Hiểu bài và ràng buộc | Chưa mô tả đúng yêu cầu | Hiểu yêu cầu chính, bỏ sót điều kiện | Nêu đúng đầu vào, đầu ra, miền giá trị và ca biên quan trọng |
| Thuật toán và tính đúng đắn | Chỉ đoán cách làm hoặc chưa có cách làm | Có ý tưởng, lập luận còn khoảng trống | Nêu được bất biến, quy nạp, lập luận đổi chỗ hoặc lý do đúng phù hợp |
| Thời gian, bộ nhớ, kiểu số | Chưa ước lượng hoặc ước lượng sai nghiêm trọng | Nêu độ phức tạp nhưng thiếu liên hệ giới hạn | Phân tích theo ràng buộc lớn nhất, bộ nhớ và giá trị trung gian |
| Cài đặt và kiểm thử | Chưa chạy đúng các ca cơ bản | Chạy được nhưng kiểm thử chủ yếu theo mẫu | Cài đặt khớp ý tưởng, có ca biên và kiểm tra có mục đích |
| Tự kiểm tra và trình bày | Không giải thích được các bước chính | Giải thích được một phần | Trình bày lại lời giải, chỉ ra chỗ dễ sai và điều kiện áp dụng |

Điểm 0 nghĩa là **chưa có bằng chứng tại lúc đánh giá**, không phải một kết luận về năng lực lâu dài. Bài chưa hoàn thành vẫn được chấm những phần đã thể hiện.

### Cách sử dụng để không biến điểm thành hình thức

- Chấm theo ghi chú và mã thực tế, không theo cảm giác “bài này dễ”.
- Ghi điểm tại cùng một thời điểm, chẳng hạn sau khi hết giờ và có tối đa 5 phút trình bày, trước khi xem gợi ý.
- Nếu chấm lại sau khi đọc lời giải, ghi thành điểm sau học; đừng thay thế điểm trước hỗ trợ.
- Mỗi mức điểm chưa trọn vẹn cần một lý do ngắn: “chưa chứng minh bước tham lam” có ích hơn “chưa tốt”.
- Không coi điểm 8 của mọi chủ đề là độ khó ngang nhau. Đây là thước đo chất lượng quá trình trong điều kiện đã chọn, không phải thang xếp hạng chung.

**Tách mức hỗ trợ khỏi điểm chất lượng.** Một lời giải học từ editorial có thể được hiểu và kiểm tra rất kỹ. Nó có chất lượng cao sau học nhưng không trở thành lời giải tự lực.

## 4. Ví dụ: cùng một bài, chất lượng lời giải khác nhau

### 4.1. Đề bài dùng để quan sát

Cho mảng gồm `n` số nguyên. Tìm tổng lớn nhất của một đoạn liên tiếp có **đúng `k` phần tử**.

- `1 ≤ k ≤ n ≤ 200 000`.
- `|a[i]| ≤ 10^9`.
- Chỉ cần in tổng lớn nhất, không cần vị trí đoạn.

Ví dụ:

```text
n = 5, k = 3
a = [4, -7, 5, 2, -1]

Các tổng: 2, 0, 6
Đáp án: 6
```

### 4.2. Dấu hiệu chất lượng thấp cần ghi nhận

Một cách làm có thể qua mẫu nhưng vẫn có các vấn đề:

- Với mỗi vị trí bắt đầu, cộng lại đủ `k` phần tử: mất O(nk) thời gian. Khi `k` cỡ `n/2`, số phép cộng có thể lên tới hàng tỷ.
- Khởi tạo đáp án bằng 0: sai khi mọi đoạn hợp lệ đều có tổng âm.
- Dùng số nguyên có dấu 32 bit cho tổng: không chứa được tổng có độ lớn tới `2 × 10^14`.
- Chỉ thử ví dụ trong đề, chưa thử `k = 1`, `k = n` hoặc mảng toàn số âm.
- Nói “cửa sổ trượt nên đúng” nhưng chưa giải thích tổng đang biểu diễn đoạn nào.

Những lỗi này thuộc các nhóm khác nhau. Một lời nhắc chung chung như “cẩn thận hơn” khó giúp sửa tận gốc.

### 4.3. Bằng chứng của một lời giải vững hơn

Dùng cửa sổ cố định độ dài `k`:

```text
sum = tổng k phần tử đầu tiên
best = sum

với r chạy từ k đến n - 1:
    sum = sum - a[r - k] + a[r]
    best = max(best, sum)

in best
```

Chỉ số trong mã giả bắt đầu từ 0. Với `k = n`, vòng lặp không chạy; kết quả là tổng cả mảng.

Lập luận cần có:

1. Ban đầu, `sum` là tổng đoạn từ 0 đến `k - 1`.
2. Mỗi bước bỏ phần tử vừa ra khỏi cửa sổ và thêm phần tử vừa đi vào, nên `sum` tiếp tục là tổng của đoạn dài đúng `k` kết thúc tại `r`.
3. Các đoạn dài `k` được xét lần lượt, không bỏ sót. Biến `best` giữ tổng lớn nhất trong các đoạn đã xét.

Đánh giá tài nguyên:

- Tính tổng đầu mất O(k); các bước còn lại mất O(n - k). Tổng thời gian O(n).
- Nếu lưu toàn bộ mảng, bộ nhớ O(n), còn các biến tính tổng dùng O(1) bộ nhớ phụ. Không được gọi toàn bộ chương trình là O(1) bộ nhớ chỉ vì có ít biến trong vòng lặp.
- Dùng kiểu số nguyên có dấu 64 bit cho tổng và đáp án; kiểm tra cả kiểu của các biểu thức trung gian khi cài đặt.

Một bộ kiểm thử có chủ đích:

| Ca | Dữ liệu | Kết quả mong đợi | Mục đích |
|---|---|---|---|
| Nhỏ nhất | `n=1, k=1, a=[-8]` | `-8` | Khởi tạo và đoạn âm |
| Cửa sổ một phần tử | `n=4, k=1, a=[-2,7,3,-1]` | `7` | Biên `k=1` |
| Cả mảng | `n=3, k=3, a=[2,-5,4]` | `1` | Vòng lặp không chạy |
| Toàn số âm | `n=3, k=2, a=[-5,-2,-7]` | `-7` | Phát hiện `best=0` |
| Tổng lớn | `n=3, k=3, a=[10^9,10^9,10^9]` | `3 000 000 000` | Phát hiện kiểu tổng quá nhỏ |

Dấu cách trong số lớn ở bảng chỉ để dễ đọc; khi xuất kết quả, in một số nguyên theo định dạng đề.

Nếu có thể, đối chiếu lời giải tối ưu với cách vét cạn trên nhiều mảng nhỏ. Vét cạn lúc này là công cụ kiểm thử, không phải thuật toán đem nộp cho giới hạn lớn. Kết quả đối chiếu bổ sung bằng chứng, không thay thế lập luận đúng.

**Điều cần đo:** sau vài tuần, bạn có tự nêu được những lý do và kiểm tra trên trước khi nộp hay không, chứ không chỉ nhớ đoạn mã cửa sổ trượt.

## 5. Bộ chỉ số tối thiểu cho một đợt luyện tập

Không cần theo dõi hàng chục số. Bắt đầu với bốn nhóm dưới đây.

### 5.1. Tỷ lệ giải bài mới tự lực trong thời gian đã định

```text
Tỷ lệ tự lực đúng hạn
= số bài mới AC không nhận hỗ trợ trước khi hết giờ
  / tổng số bài mới đã được thử trong nhóm đo
```

Mẫu số bao gồm bài chưa giải xong. Bài có gợi ý hoặc AC sau thời gian tự lực không thuộc tử số.

Chỉ số này cần đi kèm số đếm. “9/12” minh bạch hơn chỉ ghi “75%”. Nếu một bài đã quen hoặc vô tình thấy gợi ý trước khi làm, ghi nhận và thay bằng bài khác theo quy tắc đã chọn; không âm thầm loại bài chỉ vì kết quả kém.

### 5.2. Chất lượng lời giải

Theo dõi:

- Trung vị tổng điểm của các lần thử trong nhóm đo, gồm cả lần chưa hoàn thành.
- Tiêu chí nào thường xuyên mất điểm.
- Một bằng chứng cụ thể cho sự cải thiện, chẳng hạn “tự kiểm tra tổng lớn trước khi chọn kiểu số”.

Trung vị là giá trị ở giữa sau khi sắp xếp; với số lượng chẵn, lấy trung bình hai giá trị giữa. Nó giảm ảnh hưởng của một bài quá tốt hoặc quá kém, nhưng không khắc phục được việc chọn bộ bài lệch.

Tổng điểm tăng mà tiêu chí tính đúng đắn vẫn yếu thì vẫn cần sửa tiêu chí đó. Đừng để điểm mạnh ở phần trình bày che khuất lỗ hổng thuật toán.

### 5.3. Tần suất lỗi và khả năng sửa lỗi

Một chỉ số dễ ghi là:

```text
Tỷ lệ bài có lỗi sau nộp
= số bài có ít nhất một lần nộp sai
  / tổng số bài trong nhóm đo
```

Một bài bị WA năm lần vẫn chỉ tính một bài ở chỉ số này. Có thể lưu thêm số lần nộp sai để điều tra, nhưng không trộn hai loại số đếm.

Phân loại nguyên nhân sau khi hiểu lỗi:

- Đọc thiếu điều kiện.
- Thuật toán không đúng.
- Thuật toán vượt giới hạn.
- Sai cài đặt: chỉ số, khởi tạo, cập nhật trạng thái.
- Tràn số, định dạng hoặc giả định sai về dữ liệu.

Verdict là dấu hiệu, chưa phải nguyên nhân. TLE có thể do độ phức tạp, vòng lặp vô hạn hoặc lỗi cài đặt; không tự động kết luận rằng cần thuật toán khác.

**Luôn đọc cùng tỷ lệ giải được.** Nếu không nộp bài nào thì không có lỗi sau nộp, nhưng đó không phải bằng chứng rằng cài đặt đã ổn định.

### 5.4. Ghi nhớ và chuyển giao

Chọn trước một số bài cần kiểm tra lại sau khoảng nghỉ, chẳng hạn sau 7 ngày:

- Giải thích lại ý tưởng mà không mở ghi chú.
- Cài lại từ đầu nếu mục tiêu là củng cố cài đặt.
- Thử một bài mới có cùng nguyên lý nhưng khác cách diễn đạt.

Ghi rõ loại kiểm tra. Làm lại đúng bài cũ đo khả năng nhớ và tái tạo; làm được biến thể mới cung cấp bằng chứng tốt hơn về khả năng chuyển giao. Không gọi chúng là cùng một chỉ số.

Ví dụ: chọn trước 5 bài để cài lại sau một tuần và làm được 4 bài không xem tài liệu. Ghi “ôn lại: 4/5”, không cộng 4 bài này vào tỷ lệ bài mới tự lực.

## 6. Độ ổn định: không để một buổi xuất sắc đại diện cho cả tháng

Độ ổn định là khả năng giữ mức thực hiện tương đối đều trong **các phiên có điều kiện tương đương**. Nó không có nghĩa là buổi nào cũng có kết quả giống hệt nhau.

Với mỗi phiên có cùng số bài, theo dõi:

- Số bài mới tự lực đúng hạn.
- Điểm chất lượng.
- Nhóm lỗi lặp lại.
- Một ghi chú điều kiện: thiếu ngủ, bị gián đoạn, dùng thiết bị khác hoặc thay đổi quy định tra cứu.

Trong một cửa sổ vài phiên, có thể xem:

- Trung vị kết quả mỗi phiên.
- Kết quả thấp nhất, để biết “mức sàn” đang ở đâu.
- Khoảng dao động bằng giá trị lớn nhất trừ nhỏ nhất.

Ví dụ, cùng có tổng 9 bài tự lực sau ba phiên:

- Nhóm phiên X: `3, 3, 3`.
- Nhóm phiên Y: `3, 2, 4`.

X đều hơn trên ba quan sát này. Chưa đủ để kết luận người luyện đã thay đổi năng lực nền. Y có thể gặp một bộ đề khó hơn hoặc bị gián đoạn.

Nếu số bài mỗi phiên khác nhau, đừng so khoảng dao động của số bài thô; hãy chuẩn hóa về cùng cấu trúc phiên hoặc xem tỷ lệ kèm mẫu số.

**Ổn định nhưng quá dễ không phải mục tiêu cuối.** Khi phần lớn phiên đều tự lực tốt và giải thích vững, cần thêm một mức thử thách có kiểm soát. Giữ một nhóm bài chuẩn để so sánh; tách bài khó mới thành nhóm riêng.

## 7. So sánh công bằng giữa các tuần

### 7.1. Giữ một nhóm bài chuẩn, không giữ nguyên bài đã nhớ

“Nhóm chuẩn” là một cấu trúc bài tương đương, không nhất thiết là cùng đề lặp lại.

Ví dụ mỗi tuần có ba phiên; mỗi phiên gồm bốn bài mới:

- Hai bài củng cố các kỹ năng đang học.
- Một bài yêu cầu kết hợp hai kỹ năng.
- Một bài thuộc nhóm lỗi cá nhân cần sửa.

Giữ tương đối ổn định chủ đề, độ khó dự kiến, thời gian, quy định hỗ trợ và cách chấm. Nếu lấy bài từ hệ thống có mức độ khó, có thể dùng mức đó để chọn ban đầu, nhưng vẫn ghi nhận bài lệch đáng kể so với dự kiến.

Không tăng độ khó rồi diễn giải tỷ lệ AC giảm là thụt lùi. Hãy báo riêng:

- Kết quả trên nhóm chuẩn.
- Kết quả ở nhóm thử thách mới.

### 7.2. Dùng thời gian giải một cách thận trọng

Có thể ghi thời gian đến khi AC và hoàn tất kiểm tra cơ bản. Với bài chưa xong, ghi “chưa hoàn thành trong 35 phút”, không gán thời gian bằng 0.

Trung vị thời gian **chỉ của bài đã giải được** dễ gây hiểu nhầm. Một tuần giải được hai bài dễ có thể có thời gian trung vị thấp hơn tuần giải được chín bài đa dạng hơn. Vì vậy, luôn trình bày thời gian cùng số bài tự lực, độ khó và chất lượng.

Nếu mục tiêu là nhanh hơn, hãy kiểm tra rằng:

- Tỷ lệ giải đúng không giảm rõ rệt.
- Lập luận và kiểm thử không bị cắt bỏ.
- Bộ bài không dễ đi.
- Số lỗi lặp lại không tăng.

### 7.3. Không dùng rating làm kết luận duy nhất

Rating hoặc thứ hạng một kỳ thi còn phụ thuộc bộ đề, người tham gia và cách tính của hệ thống. Chúng có ích để quan sát dài hạn, nhưng không cho biết trực tiếp lỗi đang nằm ở đọc đề, chứng minh hay cài đặt.

Tương tự, thời gian chạy hiển thị sau một lần nộp có thể dao động. Muốn kết luận tối ưu có ích, trước hết so độ phức tạp, giới hạn và điều kiện đo; không coi một lần chạy nhanh hơn vài đơn vị nhỏ là tiến bộ chắc chắn.

## 8. Ví dụ đọc một bảng theo dõi

Đây là dữ liệu giả định. Mỗi tuần dùng 12 bài mới theo cùng cấu trúc, chia thành ba phiên bốn bài. Điểm chất lượng được ghi tại cuối thời gian tự lực, trước hỗ trợ.

| Chỉ số | Tuần A | Tuần B | Tuần C |
|---|---:|---:|---:|
| Bài mới tự lực đúng hạn | 7/12 | 9/12 | 9/12 |
| Kết quả từng phiên | 2, 3, 2 | 3, 3, 3 | 3, 2, 4 |
| Trung vị điểm chất lượng, trên 12 lần thử | 6/10 | 8/10 | 8/10 |
| Bài có ít nhất một lần nộp sai | 4/12 | 2/12 | 1/12 |
| Cài lại bài cũ sau 7 ngày, nhóm chọn trước | 2/5 | 4/5 | 4/5 |

Có thể nhận xét:

1. B tốt hơn A trên nhiều mặt cùng lúc: tự lực, chất lượng và ôn lại. Đây là tín hiệu đáng khích lệ, cần tiếp tục quan sát.
2. C chưa tăng số bài tự lực so với B, nhưng giảm số bài có lỗi sau nộp.
3. Không thể nói C ổn định hơn B: mức sàn giảm từ 3 xuống 2 và khoảng dao động tăng từ 0 lên 2 trong ba phiên.
4. Chưa nên kết luận chắc chắn từ ba tuần và các mẫu nhỏ. Cần xem nguyên nhân của phiên thấp và giữ điều kiện đo nhất quán.

Một quyết định phù hợp có thể là:

> Giữ nguyên độ khó nhóm chuẩn thêm hai tuần. Trước mỗi lần nộp, kiểm tra kiểu số và biên chỉ số. Xem lại phiên chỉ giải được 2 bài để phân biệt lỗi kỹ năng với gián đoạn. Thêm một bài thử thách riêng mỗi tuần, không nhập vào bảng nhóm chuẩn.

Quyết định này cụ thể hơn “cần luyện chăm hơn” và có thể kiểm tra lại.

## 9. Biến dữ liệu thành thay đổi trong kế hoạch

Mỗi tuần chỉ chọn một hoặc hai điểm nghẽn chính.

| Quan sát lặp lại | Điều cần điều tra | Thay đổi luyện tập có thể kiểm chứng |
|---|---|---|
| Hiểu lời giải sau đọc nhưng hiếm khi tự tìm được | Thiếu nhận dạng cấu trúc hoặc phân tích ràng buộc? | Trước khi xem gợi ý, viết các cách làm ứng viên và lý do loại từng cách |
| Ý tưởng đúng nhưng hay WA | Lỗi chỉ số, khởi tạo hay bất biến cài đặt? | Tạo bộ ca biên bắt buộc và đối chiếu vét cạn trên dữ liệu nhỏ |
| Hay TLE | Ước lượng sai hay chương trình không khớp thuật toán? | Viết độ phức tạp trước cài, rà vòng lặp và trạng thái sau cài |
| Bài ôn làm được nhưng biến thể mới không làm được | Nhớ mã mà chưa hiểu điều kiện áp dụng? | Giải thích điều gì giữ nguyên, điều gì thay đổi trong một biến thể |
| Buổi tốt rất tốt, buổi kém thường bỏ dở | Quản lý thời gian, chọn bài hay điều kiện luyện? | Giữ cấu trúc phiên, đặt mốc chuyển bài, ghi lại lý do bị kẹt |
| Nhanh hơn nhưng nhiều lỗi hơn | Có bỏ qua chứng minh hoặc kiểm thử không? | Khôi phục bước kiểm tra trước nộp rồi đo lại |

Đừng đồng thời thay độ khó, số bài, ngôn ngữ lập trình và thời lượng rồi cố tìm nguyên nhân của kết quả mới. Thay ít yếu tố giúp bạn đọc dữ liệu dễ hơn.

## 10. Nhật ký đủ ngắn để dùng lâu dài

Mỗi lần thử chỉ cần một dòng dữ liệu và vài câu sau buổi luyện.

```text
Ngày / mã bài:
Nhóm kỹ năng / độ khó dự kiến:
Lần đầu hay ôn lại:
Thời gian tự lực đã định:
Mức hỗ trợ thực tế:
Kết quả tại lúc hết giờ:
Thời gian đến AC, nếu có:
Điểm chất lượng trước hỗ trợ: [hiểu bài, đúng đắn, tài nguyên, cài/test, trình bày]
Verdict sai / nguyên nhân đã xác định:
Ca kiểm thử hoặc lập luận còn thiếu:
Việc sẽ làm khác ở bài tiếp theo:
```

Ví dụ một dòng kết luận sau bài tổng cửa sổ:

> Tự lực, AC trong 28/35 phút; chất lượng [2, 2, 1, 1, 2] = 8/10. Chọn tổng 64 bit nhưng chưa ghi rõ bộ nhớ và chưa thử k=n trước nộp. Bài sau: viết phân tích bộ nhớ, thêm hai biên k=1 và k=n vào danh sách kiểm tra.

Nếu một lỗi đã sửa, ghi quy tắc ngắn và kiểm tra xem nó có tái diễn ở bài mới không. Không cần chép lại toàn bộ lời giải vào nhật ký đo tiến bộ.

## 11. Bài tập thực hành và tự đối chiếu

### Bài tập 1: Phát hiện kết luận thiếu căn cứ

Một người nói:

> Tuần trước tôi AC 8 bài, tuần này AC 14 bài và thời gian trung bình thấp hơn. Vậy năng lực chắc chắn tăng.

Hãy liệt kê ít nhất bốn thông tin còn thiếu trước khi chấp nhận kết luận.

### Bài tập 2: Tính chỉ số đúng mẫu số

Một đợt có 10 bài mới đã thử:

- 6 bài tự lực AC trong thời gian quy định.
- 1 bài tự lực nhưng AC sau khi hết giờ.
- 2 bài AC sau gợi ý.
- 1 bài chưa AC.

Ngoài ra, người học cài lại thành công 3 bài cũ. Trong 10 bài mới, có 4 bài từng nộp sai ít nhất một lần.

Tính tỷ lệ bài mới tự lực đúng hạn và tỷ lệ bài có lỗi sau nộp. Nêu cách ghi 3 bài ôn.

### Bài tập 3: Đọc độ ổn định

Hai giai đoạn cùng có bốn phiên, mỗi phiên bốn bài mới tương đương:

- P: `2, 2, 3, 3`.
- Q: `1, 4, 1, 4`.

So sánh tổng, trung vị, mức sàn và khoảng dao động. Bạn cần kiểm tra điều gì trước khi sửa kế hoạch?

### Bài tập 4: Lập phép đo cá nhân

Thiết kế một đợt luyện hai tuần, ghi rõ:

1. Cấu trúc bài và điều kiện tự lực.
2. Bảng chấm chất lượng.
3. Những bài được chọn trước để ôn.
4. Một lỗi muốn giảm.
5. Điều kiện để giữ nguyên, tăng thử thách hoặc quay lại củng cố.

Các ngưỡng bạn đặt là quy tắc thực hành cá nhân, không phải bằng chứng thống kê chắc chắn.

### Gợi ý tự đối chiếu

**Bài 1:** Cần biết độ khó, bài mới hay bài cũ, mức hỗ trợ, số bài đã thử kể cả thất bại, thời gian cho phép, chất lượng lời giải và cách tính thời gian. Tổng AC và tốc độ riêng lẻ chưa đủ.

**Bài 2:** Tỷ lệ tự lực đúng hạn là `6/10 = 60%`; tỷ lệ bài có lỗi sau nộp là `4/10 = 40%`. Bài AC sau giờ không thuộc tử số đầu tiên. Ba bài cũ ghi ở nhóm ôn, với mẫu số là tổng số bài được chọn để ôn; chưa có mẫu số này thì chưa tính được tỷ lệ ôn thành công.

**Bài 3:** Cả hai có tổng 10 và trung vị 2,5 bài/phiên. P có mức sàn 2, khoảng dao động 1; Q có mức sàn 1, khoảng dao động 3. P đều hơn trong các quan sát này. Cần xem độ tương đương của bộ đề, điều kiện phiên, chiến lược chọn bài và nguyên nhân hai phiên thấp của Q trước khi quy kết thiếu kiến thức.

**Bài 4:** Kế hoạch đạt yêu cầu khi giữ được nhóm so sánh nhất quán, ghi cả lần thử chưa xong, tách hỗ trợ và ôn lại, có hành động sửa lỗi cụ thể và lịch xem lại kết quả.

## Kết luận

Một dấu hiệu tiến bộ đáng tin hơn “làm được nhiều bài” là: trên các bài mới tương đương, bạn tự lực đúng hạn thường xuyên hơn, giải thích chặt chẽ hơn, kiểm soát tài nguyên tốt hơn và ít tái phạm lỗi hơn.

Hãy đo đủ để ra quyết định, không đo đến mức chiếm mất thời gian luyện tập. Mỗi tuần, trả lời ba câu: **Mình đang làm tốt hơn ở đâu? Bằng chứng là gì? Tuần tới sẽ thay đổi một việc cụ thể nào?**

