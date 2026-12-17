# Chọn bài vừa sức và tăng độ khó có chủ đích

Một buổi luyện lập trình thi đấu không thành công chỉ vì bạn nộp được nhiều bài, cũng không thất bại chỉ vì có bài chưa giải ra. Điều quan trọng là bài đã chọn có tạo cơ hội rèn đúng kỹ năng đang thiếu hay không: đọc ràng buộc, tìm thuật toán, chứng minh, cài đặt hoặc kiểm thử trong giới hạn thời gian và bộ nhớ.

**Bài vừa sức là bài bạn có nền tảng để tiến tới lời giải, nhưng vẫn phải tự vượt qua một trở ngại có ý nghĩa.** Nó không nhất thiết là bài có điểm độ khó bằng một con số cố định.

## 1. Mục tiêu của việc chọn bài

Sau bài này, bạn có thể:

- Ước lượng độ khó của một bài đối với chính mình, thay vì chỉ nhìn nhãn thuật toán hoặc điểm đánh giá.
- Chọn một tập bài có bài củng cố và bài thử thách, mỗi bài gắn với một mục tiêu rõ ràng.
- Dùng thời gian làm bài, mức trợ giúp và loại lỗi để quyết định giữ nguyên, tăng hoặc giảm độ khó.
- Biến một bài chưa tự giải được thành một bước học có kiểm chứng, thay vì chép lời giải rồi chuyển bài.

Giả sử bạn thường nhận ra cần dùng tìm kiếm nhị phân nhưng chưa giải thích được vì sao điều kiện kiểm tra là đơn điệu. Chọn thêm bài chỉ yêu cầu gọi hàm tìm kiếm trên mảng đã sắp xếp có thể giúp bạn làm nhanh hơn, nhưng không trực tiếp sửa điểm yếu đó. Một bài yêu cầu tự xây dựng điều kiện kiểm tra, với cài đặt đơn giản, sẽ phù hợp hơn.

Vì vậy, trước khi hỏi “bài này có khó không?”, hãy hỏi:

> Sau bài này, mình muốn làm tốt hơn thao tác cụ thể nào?

## 2. Độ khó là quan hệ giữa bài và người giải

### 2.1. Điểm độ khó chỉ là bộ lọc ban đầu

Điểm hoặc nhãn độ khó trên hệ thống chấm giúp thu hẹp danh sách. Chúng không đo trực tiếp năng lực của bạn trong mọi chủ đề.

Hai bài cùng điểm có thể rất khác nhau:

- Bài thứ nhất dùng thuật toán quen nhưng có nhiều trường hợp biên.
- Bài thứ hai có ý tưởng ngắn nhưng cần một nhận xét toán học lạ.
- Bài thứ ba chỉ khó khi chưa biết một cấu trúc dữ liệu cụ thể.

Điểm giữa các hệ thống không nhất thiết cùng thang đo. Ngay trong một hệ thống, khả năng làm bài của bạn còn phụ thuộc chủ đề đã học, cách trình bày đề và mức độ quen với mô hình bài toán. Không nên đặt quy tắc như “mình phải giải được mọi bài dưới mức X”.

### 2.2. Tách độ khó thành các thành phần

Trước khi chọn, hãy kiểm tra các thành phần sau:

| Thành phần | Câu hỏi tự kiểm tra | Dấu hiệu trở ngại |
|---|---|---|
| Hiểu đề | Có thể mô tả đầu vào, đầu ra và thao tác hợp lệ bằng lời của mình không? | Nhầm đoạn con với dãy con, nhầm tối ưu với đếm |
| Kiến thức nền | Đã hiểu những công cụ có thể cần dùng chưa? | Chưa biết đồ thị, chưa hiểu truy vấn đoạn |
| Nhận diện mô hình | Có chuyển được câu chuyện thành đối tượng toán học không? | Không xác định được trạng thái hay điều kiện cần tìm |
| Lập luận | Có giải thích được vì sao thuật toán luôn đúng không? | Chỉ tin vì thử vài ví dụ thấy đúng |
| Hiệu năng | Có đối chiếu số phép toán và bộ nhớ với ràng buộc không? | Giải pháp đúng nhưng không chạy nổi trên dữ liệu lớn |
| Cài đặt và kiểm thử | Có quản lý được chỉ số, kiểu số, nhiều bộ test và ca biên không? | Ý tưởng đúng nhưng liên tục sai do lỗi triển khai |

Một bài khó đồng thời ở năm thành phần thường không phải bước tăng hợp lý từ bài bạn vừa làm được. Một bài chỉ thêm một trở ngại mới thường giúp xác định rõ bạn học được gì.

Đây là công cụ chẩn đoán, không phải công thức tính một “điểm độ khó cá nhân” chính xác. Bạn không cần cộng điểm các cột để tạo cảm giác đo lường giả.

## 3. Phân biệt ba vùng luyện tập

### Vùng củng cố

Bạn thường tự nhận ra hướng giải, giải thích được và cài đặt được. Bài vẫn hữu ích nếu đang luyện tốc độ, độ chắc tay hoặc một lỗi cụ thể.

Ví dụ: bạn biết tổng tiền tố nhưng hay sai ở truy vấn bắt đầu từ vị trí 1. Một bài cùng kỹ thuật với nhiều ca biên là bài củng cố tốt.

### Vùng phát triển

Bạn có kiến thức nền và có thể tạo tiến triển, nhưng phải suy nghĩ về một bước chưa quen. Có thể bạn cần tự tìm một bất biến, sửa độ phức tạp hoặc thiết kế cách kiểm tra.

Đây thường là vùng nên dành phần chính của thời gian học kỹ năng mới. “Phần chính” không có nghĩa mọi buổi đều phải theo một tỷ lệ cứng.

### Vùng quá tầm ở thời điểm hiện tại

Bạn thiếu nhiều tiền đề, không hiểu lời giải ngay cả khi đã đọc, hoặc chỉ có thể sao chép mã. Bài không vô dụng, nhưng nên được chia thành những bài cầu nối.

Điểm quan trọng là **“ở thời điểm hiện tại”**. Hạ độ khó không phải từ bỏ mục tiêu, mà là thay một bước nhảy thiếu nền bằng một chuỗi bước có thể kiểm chứng.

| Quan sát sau buổi luyện | Cách hiểu ban đầu | Điều chỉnh |
|---|---|---|
| Giải rất nhanh, không có suy nghĩ mới | Bài có thể quá quen với mục tiêu học mới | Tăng một yêu cầu hoặc dùng làm bài khởi động |
| Mắc ở một bước nhưng tự tháo gỡ được | Có thử thách phù hợp | Chọn thêm một bài biến thể để kiểm tra khả năng chuyển giao |
| Cần một gợi ý nhỏ rồi tự hoàn thiện | Có thể đang ở vùng phát triển | Ghi rõ gợi ý và làm lại sau một khoảng cách |
| Không hiểu nhiều thuật ngữ trong lời giải | Có thể thiếu tiền đề | Học và luyện riêng kiến thức nền |
| Ý tưởng đúng, sai nhiều do chỉ số | Khó khăn là cài đặt, chưa chắc là thuật toán | Giữ kỹ thuật, chọn bài có cài đặt ngắn và kiểm thử kỹ |

Một bài đơn lẻ không đủ để kết luận năng lực. Mệt mỏi, đề diễn đạt khó hoặc một lỗi nhập dữ liệu cũng có thể làm kết quả lệch đi.

## 4. Chọn bài bằng một quy trình ngắn

### Bước 1: Viết một mục tiêu có thể quan sát

Mục tiêu tốt mô tả hành động, không chỉ tên chủ đề.

- Chưa cụ thể: “Học quy hoạch động”.
- Cụ thể hơn: “Tự định nghĩa trạng thái và điều kiện đầu cho bài chọn hoặc bỏ từng phần tử”.
- Chưa cụ thể: “Giỏi đồ thị”.
- Cụ thể hơn: “Nhận ra khi nào BFS trên đồ thị không trọng số tìm được số cạnh ít nhất”.

Chỉ chọn một mục tiêu chính cho buổi luyện. Bài có thể rèn thêm kỹ năng khác, nhưng mục tiêu chính quyết định cách đánh giá kết quả.

### Bước 2: Kiểm tra tiền đề

Trước khi lấy một bài mới, trả lời:

1. Mình hiểu các đối tượng xuất hiện trong đề chưa?
2. Mình có thể viết lời giải đơn giản, dù chưa đủ nhanh, cho dữ liệu nhỏ không?
3. Mình đã biết công cụ nền có khả năng cần dùng chưa?
4. Mình có đủ thời gian cho cả giải, kiểm thử và rút kinh nghiệm không?

Nếu mục tiêu là học một kỹ thuật hoàn toàn mới, đọc bài giảng và làm ví dụ hướng dẫn là hợp lý. Hãy gọi đó là buổi học có hướng dẫn, không ghi thành “tự giải thành công”.

### Bước 3: Đọc ràng buộc trước khi cam kết

Đừng chọn chỉ dựa vào độ dài đề. Hãy đọc:

- Kích thước dữ liệu và tổng kích thước qua nhiều bộ test.
- Miền giá trị, số âm, giá trị bằng nhau.
- Dữ liệu có thay đổi giữa các truy vấn không.
- Giới hạn thời gian và bộ nhớ.
- Yêu cầu in một đáp án, mọi đáp án hay đếm số cách.

Thử phác lời giải cơ bản và ước lượng độ phức tạp. Nếu chưa biết kỹ thuật tối ưu nhưng hiểu chính xác vì sao cách cơ bản không đủ, bạn đã có một câu hỏi học tập rõ ràng.

Không suy ra thời gian chạy chỉ bằng một mốc số phép toán chung cho mọi máy và ngôn ngữ. Độ phức tạp giúp loại phương án rõ ràng không phù hợp; cài đặt, hằng số, nhập xuất và môi trường chấm vẫn ảnh hưởng kết quả.

### Bước 4: Chọn một “điểm mới”

Ưu tiên bài có một thay đổi chính so với điều bạn đã làm được, chẳng hạn:

- Cùng thuật toán nhưng phải tự nhận ra nó trong câu chuyện mới.
- Cùng mô hình nhưng ràng buộc lớn hơn, buộc giảm độ phức tạp.
- Cùng ý tưởng nhưng cần chứng minh thay vì đoán.
- Cùng lời giải nhưng thêm số âm hoặc phần tử trùng nhau.
- Cùng kỹ thuật nhưng cài đặt trong thời gian ngắn hơn.

Không nhất thiết lúc nào cũng tăng kích thước đầu vào. Một bài nhỏ yêu cầu chứng minh chặt chẽ cũng có thể là bước tăng độ khó có giá trị.

### Bước 5: Đặt điều kiện dừng và cách dùng gợi ý

Ví dụ cho một buổi 60 phút:

| Khoảng thời gian dự kiến | Việc làm |
|---|---|
| 0–10 phút | Đọc đề, viết ví dụ tay, xác định ràng buộc |
| 10–30 phút | Tìm hướng, thử phản ví dụ, ước lượng độ phức tạp |
| 30–45 phút | Cài đặt nếu đã có hướng đủ rõ; nếu chưa, dùng một gợi ý đã định trước |
| 45–60 phút | Kiểm thử, đọc kết quả chấm và ghi lại điều đã học |

Đây là khung tham khảo cho buổi ngắn, không phải hạn mức bắt buộc. Nếu bạn đang tiến triển rõ rệt, có thể dành thêm thời gian. Nếu buổi học chỉ còn 15 phút, đừng bắt đầu một bài có nhiều tiền đề mới rồi bỏ luôn khâu kiểm thử.

Trước khi viết mã, nên trả lời được ba câu: thuật toán làm gì, vì sao đúng và vì sao phù hợp với ràng buộc.

## 5. Ví dụ: xây một thang bài từ truy vấn tổng đoạn

Các bài trong phần này là đề nhỏ tự chứa để minh họa cách điều chỉnh độ khó. Không cần tìm bài bên ngoài.

### 5.1. Nền tảng chung

Cho mảng số nguyên `a[1..n]`. Truy vấn `l r` yêu cầu tính:

```text
a[l] + a[l + 1] + ... + a[r]
```

Hai đầu mút đều được tính, với `1 ≤ l ≤ r ≤ n`.

Bộ dữ liệu mẫu dùng chung cho các bài không có cập nhật:

```text
n = 5, q = 3
a = [2, -1, 4, 0, 3]
truy vấn:
1 3
2 5
4 4
```

Đáp án lần lượt là:

```text
5
6
0
```

Bài mẫu có số âm và truy vấn một phần tử. Hai chi tiết này giúp tránh suy nghĩ sai rằng tổng đoạn luôn dương hoặc mọi truy vấn đều dài.

### 5.2. Thang bài đề xuất

| Bài | Ràng buộc và yêu cầu | Lời giải hướng tới | Điểm mới chính |
|---|---|---|---|
| A | `n, q ≤ 100`, `|a[i]| ≤ 10^9`, mảng không đổi | Duyệt từng phần tử trong mỗi đoạn | Hiểu đề, chỉ số, kiểu số |
| B | `n, q ≤ 2 × 10^5`, `|a[i]| ≤ 10^9`, mảng không đổi | Tổng tiền tố | Giảm thời gian trả lời truy vấn |
| C | Như B, nhưng phải tính tổng mỗi hình chữ nhật trong ma trận `R × C`, `R,C ≤ 1000`, `q ≤ 2 × 10^5` | Tổng tiền tố hai chiều | Suy ra công thức bằng cộng trừ phần giao |
| D | `n ≤ 2 × 10^5`, có tối đa `2 × 10^5` thao tác cộng tại một vị trí hoặc hỏi tổng đoạn | Cấu trúc hỗ trợ cập nhật, chẳng hạn Fenwick | Dữ liệu thay đổi, cần kiến thức mới |

Trong bài C, “như B” chỉ giữ kiểu giá trị `|a[r][c]| ≤ 10^9` và ý nghĩa tổng; ràng buộc kích thước được thay bằng `R, C`. Mỗi truy vấn cho `r1, c1, r2, c2`, hai góc thuộc ma trận và `r1 ≤ r2`, `c1 ≤ c2`.

Trong bài D, thao tác cập nhật có dạng `add i x`: cộng `x` vào `a[i]`, với `|x| ≤ 10^9`. Thao tác hỏi có dạng `sum l r`. Các thao tác được xử lý theo thứ tự xuất hiện.

Đây là **các nhánh lựa chọn**, không phải lịch bắt buộc phải giải A rồi B rồi C rồi D. C và D phát triển hai hướng khác nhau. Chuyển từ B sang D là thêm một tiền đề cấu trúc dữ liệu; nếu chưa học tiền đề đó, cần một bước hướng dẫn và bài luyện thao tác cơ bản trước.

### 5.3. Đọc thang bài theo năng lực hiện tại

Nếu bạn chưa chắc vòng lặp và chỉ số, A là bài hợp lý. Mỗi truy vấn xét tối đa `n` phần tử, tổng thời gian `O(nq)`, bộ nhớ lưu mảng `O(n)`. Với ràng buộc của A, cách này đủ để tập trung vào tính đúng.

Nếu bạn đã giải A độc lập và giải thích được các ca biên, B tạo ra nhu cầu tối ưu thật sự. Trong trường hợp xấu, cách duyệt lại cần đến:

```text
200000 × 200000 = 40000000000
```

lượt cộng. Không nên xem việc viết vòng lặp nhanh hơn là giải pháp chính.

Với B, đặt:

```text
p[0] = 0
p[i] = p[i - 1] + a[i], với i từ 1 đến n
sum(l, r) = p[r] - p[l - 1]
```

Với mảng mẫu:

```text
p = [0, 2, 1, 5, 5, 8]
sum(2, 5) = p[5] - p[1] = 8 - 2 = 6
```

Công thức đúng vì `p[r]` chứa các phần tử từ 1 đến `r`; trừ phần từ 1 đến `l - 1` sẽ còn đúng đoạn cần hỏi. Tiền xử lý mất `O(n)`, mỗi truy vấn `O(1)`, tổng `O(n + q)`, bộ nhớ `O(n)`.

Giá trị tuyệt đối của tổng ở B có thể đạt `2 × 10^14`. Chẳng hạn với C++, cần dùng kiểu số nguyên đủ rộng như `long long` cho mảng tổng và kết quả; dùng kiểu 32 bit cho tổng có thể tràn dù từng phần tử đọc vào vẫn hợp lệ.

Một bước củng cố B tốt là giải bài mới có câu chuyện khác nhưng vẫn là mảng tĩnh và nhiều tổng đoạn, không xem nhãn thuật toán trước. Đó là kiểm tra nhận diện mô hình, không chỉ nhớ công thức.

### 5.4. Vì sao không tự động nhảy lên D?

Sau khi có một cập nhật, các tổng tiền tố từ vị trí đó trở đi đều có thể thay đổi. Nếu tính lại toàn bộ phần bị ảnh hưởng sau mỗi cập nhật, thời gian xấu nhất vẫn có thể tăng đến `O(nm)`, với `m` là số thao tác.

Bạn không cần biết toàn bộ Fenwick ngay để rút ra bài học chọn bài:

- Nếu mục tiêu hiện tại là thành thạo tổng tiền tố, hãy làm thêm một biến thể của B hoặc nhánh C sau khi đã hiểu cách xử lý hai chiều.
- Nếu mục tiêu là học truy vấn có cập nhật và đã có nền tảng cần thiết, D là đích phù hợp.
- Nếu cả cấu trúc dữ liệu lẫn cách lập luận đều mới, đừng dùng việc chưa giải được D để kết luận mình “không biết tổng tiền tố”.

Ví dụ thao tác của D với mảng mẫu:

```text
sum 1 3    -> 5
add 2 5    -> mảng thành [2, 4, 4, 0, 3]
sum 2 5    -> 11
```

Mũi tên chỉ chú giải, không phải một phần định dạng nhập. Khi tự tạo ca kiểm thử, cần giữ rõ sự khác nhau giữa giá trị được cộng thêm và giá trị mới sau cập nhật.

## 6. Dùng gợi ý mà không làm mất dữ liệu về năng lực

Việc dùng gợi ý không phải thất bại. Vấn đề là ghi kết quả có phản ánh đúng mức trợ giúp hay không.

Một thang trợ giúp có thể dùng:

1. **Không trợ giúp:** chưa xem nhãn, lời giải hay mã tham khảo.
2. **Gợi ý định hướng:** biết cần nhìn vào tính đơn điệu, tiền xử lý hoặc một bất biến.
3. **Gợi ý ý tưởng:** đã biết thuật toán hoặc công thức cốt lõi.
4. **Lời giải đầy đủ:** đã đọc lập luận chi tiết.
5. **Mã tham khảo:** đã xem cách cài đặt.

Các mức này không cần quy thành điểm số. Chỉ cần ghi chính xác điều đã xem. Nhìn nhãn “tổng tiền tố” trước khi giải một bài nhận diện mô hình đã là trợ giúp đáng kể, dù bạn chưa xem mã.

Sau khi xem gợi ý:

- Đóng tài liệu và tự giải thích lại điểm vừa học.
- Hoàn thiện lập luận, độ phức tạp và ca kiểm thử trước khi nộp.
- Ghi phần mình tự làm được và phần được cung cấp.
- Sau vài ngày, làm lại không mở tài liệu.
- Tiếp đó chọn một bài khác cùng ý tưởng nhưng khác bề ngoài.

Làm lại bài cũ kiểm tra khả năng tái dựng. Giải một bài chưa xem lời giải mới kiểm tra tốt hơn khả năng chuyển giao. Đừng xem việc nhớ được mã của bài cũ là bằng chứng đủ để tăng nhiều bậc độ khó.

Nếu chỉ còn thiếu một chi tiết, xin gợi ý đúng chi tiết đó thay vì mở toàn bộ lời giải. Ví dụ: “Cho mình một phản ví dụ của cách tham lam này, chưa cần thuật toán đúng”.

## 7. Đọc kết quả chấm để điều chỉnh đúng thứ

### 7.1. Accepted chưa phải toàn bộ kết quả học tập

Một bài nhận Accepted (được hệ thống chấm chấp nhận) cho thấy lời giải đã vượt qua bộ kiểm thử của hệ thống trong điều kiện chấm. Kết quả này không tự chứng minh bạn hiểu vì sao đúng hoặc tự tìm được ý tưởng.

Sau một bài đã được chấp nhận, hãy kiểm tra:

- Có giải thích được lời giải mà không nhìn mã không?
- Có nêu được điều kiện khiến thuật toán áp dụng được không?
- Có tính được độ phức tạp và miền giá trị trung gian không?
- Có tự tạo được ít nhất một ca biên quan trọng không?
- Nếu thay một điều kiện, có biết lời giải còn đúng hay không?

Với bài B, một câu hỏi kiểm tra hiểu là: “Nếu xuất hiện cập nhật giữa các truy vấn, vì sao không thể giữ nguyên mảng tổng tiền tố ban đầu?”

### 7.2. Cùng một verdict có thể có nhiều nguyên nhân

| Kết quả chấm | Việc cần kiểm tra trước | Tác động đến chọn bài tiếp |
|---|---|---|
| Wrong Answer | Hiểu sai đề, sai ý tưởng, tràn số, chỉ số, định dạng | Chọn bài sửa đúng nguyên nhân; không mặc định phải giảm thuật toán |
| Time Limit Exceeded | Độ phức tạp, vòng lặp vô hạn, nhập xuất, tổng dữ liệu | Ưu tiên bài rèn đọc ràng buộc hoặc tối ưu phù hợp |
| Memory Limit Exceeded | Kích thước mảng, kiểu dữ liệu, lưu trùng, đệ quy | Chọn bài buộc ước lượng bộ nhớ và giảm dữ liệu lưu |
| Runtime Error | Truy cập vượt biên, chia cho 0, ngăn xếp và lỗi lúc chạy khác | Giữ ý tưởng quen để tập trung làm cài đặt ổn định |

Tên thông báo có thể khác giữa các hệ thống. Verdict là đầu mối điều tra, không phải chẩn đoán hoàn chỉnh.

Nếu B sai vì dùng số nguyên 32 bit, chuyển ngay sang bài thuật toán khó hơn không giải quyết lỗi. Hãy tạo ca gồm nhiều giá trị lớn, tính đáp án bằng kiểu đủ rộng, sửa và ghi lại giới hạn của kiểu số.

Nếu sai vì quên `p[0] = 0`, kiểm thử `l = 1` và `n = 1` có giá trị hơn việc nộp lại nhiều lần mà không có giả thuyết.

## 8. Ghi nhật ký vừa đủ để quyết định bài tiếp theo

Không cần một hệ thống theo dõi phức tạp. Một dòng cho mỗi bài là đủ nếu giữ được dữ kiện quan trọng.

| Trường | Nội dung nên ghi |
|---|---|
| Mục tiêu | Kỹ năng chính cần luyện |
| Thời gian | Thời gian suy nghĩ, cài đặt, kiểm thử; có thể ghi gần đúng |
| Trợ giúp | Đã xem nhãn, gợi ý nào, lời giải hay mã |
| Kết quả | Tự giải, hoàn thành có trợ giúp, hoặc chưa hoàn thành |
| Nút thắt | Một nguyên nhân cụ thể, không ghi chung “bài khó” |
| Bằng chứng hiểu | Lập luận, phản ví dụ hoặc ca biên tự tạo |
| Bước tiếp | Củng cố, biến thể, học tiền đề hay thử bài tăng một chiều |

Ví dụ:

```text
Mục tiêu: nhận ra tổng tiền tố từ nhiều truy vấn đoạn.
Kết quả: Accepted sau 48 phút, đã xem gợi ý "tiền xử lý".
Nút thắt: ban đầu chỉ tối ưu vòng lặp O(nq).
Bằng chứng hiểu: tự suy ra p[r] - p[l-1], kiểm tra l = 1 và số âm.
Bước tiếp: làm một bài mảng tĩnh khác không xem nhãn; chưa thêm cập nhật.
```

Nhật ký này hữu ích hơn “giải xong một bài mức trung bình”, vì nó nói rõ nên chọn bài gì tiếp.

### Khi nào nên tăng độ khó?

Có thể tăng một chiều khi nhiều bài gần đây cho thấy bạn:

- Tự tìm được hướng mà không dựa vào nhãn hoặc lời giải.
- Giải thích đúng lý do và độ phức tạp.
- Cài đặt tương đối ổn định.
- Kiểm thử được điểm yếu của lời giải.
- Áp dụng được ý tưởng vào một bài khác, không chỉ làm lại bài cũ.

Để ra quyết định ban đầu, bạn có thể xem lại khoảng 3–5 bài gần nhất cùng kỹ năng. Đây là một cửa sổ quan sát thực dụng, không phải chuẩn đánh giá thống kê. Nếu một bài có hoàn cảnh bất thường, hãy đọc lại nguyên nhân thay vì chỉ tính tỷ lệ thành công.

### Khi nào nên giữ hoặc giảm độ khó?

- **Giữ:** vẫn có tiến triển nhưng hay sai một loại lỗi; cần củng cố độ chắc.
- **Giảm:** nhiều tiền đề cùng thiếu, liên tục cần lời giải đầy đủ mà không tái dựng được.
- **Đổi dạng bài:** đã nhớ dạng trình bày cũ nhưng chưa nhận diện được kỹ thuật trong bối cảnh mới.
- **Nghỉ hoặc rút ngắn buổi:** chất lượng giảm vì mệt; tăng hoặc giảm điểm bài đều không sửa đúng nguyên nhân.

## 9. Ghép bài thành một cụm nhỏ có chủ đích

Thay vì lưu hàng chục bài “để lúc nào rảnh làm”, hãy chọn một cụm ngắn:

1. **Một bài kiểm tra nền:** xác nhận tiền đề đang dùng được.
2. **Một bài thử thách chính:** thêm một yêu cầu mới.
3. **Một bài chuyển giao:** cùng ý tưởng, khác cách diễn đạt hoặc dữ liệu.
4. **Một lần làm lại:** dành cho bài đã cần trợ giúp.

Không nhất thiết hoàn thành cả cụm trong một ngày. Thứ tự có thể thay đổi khi kết quả thực tế cho thấy thiếu nền.

Ví dụ với tổng đoạn:

- Nếu bài A còn sai chỉ số: giữ A và tạo thêm ca nhỏ, chưa chuyển B.
- Nếu A chắc nhưng chưa biết tổng tiền tố: học B có hướng dẫn, rồi tự cài lại.
- Nếu B chỉ làm được khi biết nhãn: chọn biến thể mảng tĩnh không lộ kỹ thuật.
- Nếu B được giải độc lập trong nhiều bối cảnh: chọn C để mở rộng lập luận, hoặc chuẩn bị tiền đề rồi chọn D để học cập nhật.

### Học kỹ năng khác với mô phỏng thi

Khi học một kỹ thuật mới, biết trước chủ đề có thể giúp tập trung. Khi muốn đo khả năng chọn thuật toán trong cuộc thi, nên dùng tập bài trộn chủ đề và tránh xem nhãn trước.

Trong buổi mô phỏng thi, chiến lược chọn bài còn phụ thuộc điểm số, thời gian còn lại và rủi ro cài đặt. Không nên dùng mọi buổi luyện để đuổi theo bài khó nhất. Ngược lại, cũng không nên chỉ làm bài dễ lấy Accepted nếu mục tiêu dài hạn là mở rộng năng lực.

## 10. Bài tập tự đánh giá

Hãy tự chọn trước khi đọc phần đối chiếu.

### Tình huống 1: đã được chấm đúng nhưng còn phụ thuộc

Lan làm ba bài về tổng đoạn:

- Bài đầu: tự duyệt từng đoạn, đúng với dữ liệu nhỏ.
- Bài thứ hai: đọc lời giải tổng tiền tố rồi tự viết mã.
- Bài thứ ba: xem nhãn “tổng tiền tố”, được chấp nhận nhưng chưa giải thích được phép trừ hai tổng.

Lan có 60 phút cho buổi tiếp theo, muốn tự nhận diện được kỹ thuật. Nên chọn:

A. Bài có cả cập nhật đoạn và truy vấn đoạn, vì Lan đã có ba bài được chấp nhận.  
B. Bài mảng tĩnh với nhiều tổng đoạn, không xem nhãn; yêu cầu viết lập luận trước khi cài.  
C. Năm bài có cùng công thức đã được ghi sẵn để tăng số lượng.

Hãy nêu thêm một câu hỏi dùng để kiểm tra Lan có hiểu công thức hay không.

### Tình huống 2: xác định chiều tăng phù hợp

Minh đã tự giải các bài mảng tĩnh bằng tổng tiền tố, giải thích đúng và ít lỗi cài đặt. Minh chưa học cấu trúc hỗ trợ cập nhật, nhưng đã quen chỉ số hàng và cột của ma trận. Mục tiêu tiếp theo là rèn lập luận bằng cộng trừ phần giao, không phải học cấu trúc dữ liệu động.

Chọn bài C hay D trong thang bài? Trước khi viết mã, Minh nên vẽ hoặc tính tay điều gì?

### Tình huống 3: xử lý một lần sai

Bạn có lời giải tổng tiền tố thời gian `O(n + q)`, nhưng bị Wrong Answer với:

```text
n = 3, q = 1
a = [1000000000, 1000000000, 1000000000]
truy vấn:
1 3
```

Đáp án đúng là bao nhiêu? Một giả thuyết cần kiểm tra là gì? Có đủ căn cứ để kết luận bạn cần học thuật toán khó hơn không?

### Tự đối chiếu

**Tình huống 1:** chọn B. Mục tiêu là nhận diện và hiểu, chưa phải thêm nhiều loại thao tác. Một câu hỏi kiểm tra: “Trong `p[r] - p[l - 1]`, phần nào bị trừ đi, và vì sao trường hợp `l = 1` vẫn đúng?” Nếu Lan vẫn không tái dựng được lập luận, nên quay lại ví dụ nhỏ trước khi tăng ràng buộc.

**Tình huống 2:** chọn C. Hãy vẽ một hình chữ nhật cần hỏi nằm bên trong ma trận, đánh dấu hai vùng bị trừ và vùng giao bị trừ hai lần. Từ đó giải thích vì sao phải cộng lại vùng giao một lần. D thêm kiến thức cập nhật, không khớp mục tiêu của buổi này.

**Tình huống 3:** đáp án là `3000000000`. Cần kiểm tra kiểu lưu tổng và các phép cộng có đủ rộng không; cũng phải kiểm tra những lỗi khác nếu giả thuyết tràn số không đúng với ngôn ngữ và mã đang dùng. Chỉ từ một verdict này chưa có căn cứ chuyển sang thuật toán khó hơn. Trước tiên hãy sửa nguyên nhân bằng một ca tái hiện được.

## 11. Checklist trước khi chốt bài cho buổi luyện

- [ ] Tôi có một kỹ năng chính muốn cải thiện.
- [ ] Tôi hiểu yêu cầu và các ràng buộc quan trọng.
- [ ] Tôi biết tiền đề nào đã có, tiền đề nào còn thiếu.
- [ ] Bài có một trở ngại mới rõ ràng, không phải nhiều khoảng trống chồng lên nhau.
- [ ] Tôi đã chừa thời gian cho kiểm thử và đọc kết quả chấm.
- [ ] Tôi biết khi nào dùng gợi ý và sẽ ghi mức trợ giúp.
- [ ] Tôi có cách kiểm tra hiểu biết sau Accepted hoặc sau khi đọc lời giải.
- [ ] Bài tiếp theo sẽ được quyết định từ lỗi và tiến bộ thực tế.

**Nguyên tắc cốt lõi:** chọn bài để tạo một bước tiến có thể giải thích. Khi bước hiện tại đã chắc, tăng một chiều khó; khi chưa chắc, sửa đúng nút thắt thay vì chỉ đổi con số độ khó.

