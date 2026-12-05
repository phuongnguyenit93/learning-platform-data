# Nghiệm khả thi, giá trị tối ưu và thước đo chất lượng

Khi một thuật toán giải bài toán tối ưu, ba câu hỏi cần được trả lời riêng: kết quả có thỏa mọi ràng buộc hay không, giá trị mục tiêu tốt đến đâu, và ta dùng thước đo nào để so sánh nó với nghiệm tối ưu. Một phương án có giá trị mục tiêu rất hấp dẫn nhưng vi phạm dung lượng, thời hạn hoặc điều kiện hợp lệ thì chưa phải nghiệm của bài toán ban đầu. Ngược lại, một phương án khả thi có thể đúng hoàn toàn nhưng còn cách xa giá trị tối ưu.

Phân biệt ba khái niệm này là nền tảng của phân tích xấp xỉ. Nó giúp ta đánh giá thuật toán chính xác, chứng minh bảo đảm chất lượng, so sánh heuristic và báo cáo kết quả thực nghiệm mà không nhầm một phương án hợp lệ với một phương án tốt.

Bài học thuộc chương **Sai số và xấp xỉ** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô hình hóa tập nghiệm khả thi bằng các ràng buộc của bài toán.
- Phân biệt một nghiệm cụ thể, giá trị mục tiêu và giá trị tối ưu.
- Giải thích vì sao tính khả thi phải được kiểm tra trước khi đo chất lượng.
- Dùng cận trên, cận dưới và khoảng cách tối ưu để đánh giá nghiệm.
- Tính sai số tuyệt đối, sai số tương đối và approximation ratio.
- Phân biệt thước đo cho bài toán tối thiểu hóa và tối đa hóa.
- Nhận biết các trường hợp tỷ số không phù hợp, chẳng hạn OPT bằng 0 hoặc giá trị mục tiêu âm.
- Chứng minh một thuật toán tạo nghiệm khả thi có bảo đảm 2-xấp xỉ cho Vertex Cover.

## 1. Mô hình một bài toán tối ưu

Một bài toán tối ưu thường gồm miền quyết định, các ràng buộc và một hàm mục tiêu.

Gọi x là một phương án. Các ràng buộc có thể viết dưới dạng:

~~~text
g_i(x) <= 0,  i = 1, ..., p
h_j(x)  = 0,  j = 1, ..., q
x thuộc miền D
~~~

Tập nghiệm khả thi là tập tất cả phương án thỏa mọi điều kiện:

~~~text
F = {x thuộc D | g_i(x) <= 0 và h_j(x) = 0 với mọi i,j}
~~~

Hàm mục tiêu f(x) gán một giá trị cho mỗi phương án. Bài toán tối thiểu hóa tìm phương án khả thi có giá trị nhỏ nhất:

~~~text
OPT = min { f(x) | x thuộc F }
~~~

Bài toán tối đa hóa thay min bằng max:

~~~text
OPT = max { f(x) | x thuộc F }
~~~

Trong nhiều tài liệu, OPT chỉ giá trị tối ưu; một nghiệm đạt giá trị đó được ký hiệu x*. Khi có nhiều nghiệm tối ưu, tập các nghiệm tối ưu là argmin hoặc argmax.

### 1.1. Nghiệm và giá trị là hai đối tượng khác nhau

- **Nghiệm x:** phương án cụ thể, chẳng hạn tập đỉnh được chọn, lịch chạy hoặc đường đi.
- **Giá trị f(x):** con số thu được khi đánh giá phương án bằng hàm mục tiêu.
- **Giá trị tối ưu OPT:** giá trị tốt nhất trong toàn bộ tập nghiệm khả thi.
- **Nghiệm tối ưu x*:** một phương án khả thi đạt đúng OPT.

Hai nghiệm khác nhau có thể có cùng giá trị mục tiêu. Ngược lại, hai phương án có giá trị mục tiêu khác nhau vẫn có thể cùng khả thi.

### 1.2. Ví dụ: chọn dự án trong giới hạn ngân sách

Một nhóm có ngân sách 10 đơn vị và ba dự án:

| Dự án | Chi phí | Giá trị thu được |
| --- | ---: | ---: |
| A | 6 | 10 |
| B | 5 | 8 |
| C | 4 | 6 |

Ta chọn một tập dự án S sao cho tổng chi phí không vượt 10 và tổng giá trị được tối đa hóa:

~~~text
F = {S | sum(cost(i), i in S) <= 10}
f(S) = sum(value(i), i in S)
OPT = max {f(S) | S thuộc F}
~~~

Chọn A và B có tổng giá trị 18 nhưng chi phí 11, nên phương án này không thuộc F. Không được gọi 18 là chất lượng của một nghiệm khả thi của bài toán ngân sách. Chọn A và C có chi phí 10, giá trị 16; đây là một nghiệm khả thi. Chọn B và C có chi phí 9, giá trị 14; cũng khả thi.

Trong ví dụ này, phương án A+C là tối ưu với giá trị 16. Phương án B+C là khả thi nhưng kém hơn. Phương án A+B có giá trị mục tiêu cao hơn 16 trên phép cộng thuần túy, nhưng vi phạm ràng buộc nên bị loại.

## 2. Tính khả thi là điều kiện trước tiên

Một phương án chỉ được xem là nghiệm của bài toán khi thỏa tất cả ràng buộc. Tùy bài toán, ràng buộc có thể gồm:

- Giới hạn tài nguyên: tổng trọng lượng, dung lượng RAM hoặc ngân sách.
- Ràng buộc cấu trúc: mọi cạnh phải được phủ, đường đi phải nối đúng hai đỉnh.
- Ràng buộc thời gian: công việc phải hoàn tất trước hạn chót.
- Ràng buộc miền: biến nguyên, nhị phân, không âm hoặc thuộc một tập xác định.
- Ràng buộc logic: một lựa chọn kéo theo hoặc loại trừ lựa chọn khác.

Nếu một phương án vi phạm chỉ một ràng buộc bắt buộc, nó không thuộc tập F. Việc hàm mục tiêu của nó rất tốt không làm cho vi phạm đó biến mất.

### 2.1. Kiểm tra tính khả thi độc lập với chất lượng

Một bộ kiểm tra nghiệm (feasibility checker) nhận phương án x và xác định x có thuộc F hay không. Bộ kiểm tra có thể được xây dựng trực tiếp từ đặc tả:

~~~text
function is_feasible(solution):
    if any required constraint is violated:
        return false
    return true
~~~

Sau khi xác nhận khả thi, ta mới đánh giá f(x). Với bài toán tối thiểu hóa, giá trị nhỏ hơn thường tốt hơn; với bài toán tối đa hóa, giá trị lớn hơn thường tốt hơn.

Tách hai bước này giúp tìm lỗi rõ ràng. Nếu phương án sai, ta biết đó là lỗi ràng buộc hay chỉ là chất lượng chưa cao.

### 2.2. Ràng buộc cứng và ràng buộc mềm

Ràng buộc cứng phải được thỏa trong mọi nghiệm hợp lệ. Ràng buộc mềm có thể được biểu diễn bằng một khoản phạt trong hàm mục tiêu hoặc được phép vi phạm trong giới hạn đã định.

Ví dụ, lịch làm việc không được vượt quá số máy là ràng buộc cứng. Ưu tiên tránh làm ngoài giờ có thể là ràng buộc mềm, được biểu diễn bằng chi phí phạt. Nếu một yêu cầu mềm được chuyển thành khoản phạt, phương án vi phạm nó vẫn có thể khả thi theo mô hình mới. Cần ghi rõ mô hình đã chọn.

Không được tự ý coi ràng buộc cứng là mềm chỉ để một phương án có giá trị mục tiêu đẹp hơn.

### 2.3. Khả thi xấp xỉ

Trong tối ưu số học hoặc tối ưu liên tục, sai số làm tròn có thể khiến một nghiệm gần đúng vi phạm nhẹ ràng buộc. Có thể định nghĩa nghiệm ε-khả thi, chẳng hạn:

~~~text
g_i(x) <= epsilon_i
~~~

Đây là một khái niệm khác với nghiệm khả thi chính xác. Khi báo cáo, cần nêu rõ sai số cho phép, đơn vị, cách chuẩn hóa và ràng buộc nào được nới lỏng. Không nên gọi một nghiệm ε-khả thi là khả thi theo ràng buộc gốc nếu ε khác 0 và vi phạm thực sự được chấp nhận.

## 3. Giá trị tối ưu và các trường hợp đặc biệt

Giá trị tối ưu là chuẩn để đo chất lượng, nhưng cần xác định nó có tồn tại và có hữu hạn hay không.

### 3.1. Bài toán không có nghiệm khả thi

Nếu F rỗng, bài toán vô nghiệm. Khi đó không có phương án nào để đánh giá bằng hàm mục tiêu và OPT không phải một giá trị hữu hạn thông thường. Thuật toán cần báo infeasible hoặc cung cấp chứng cứ vô nghiệm nếu mô hình hỗ trợ.

Một chương trình trả về một con số mục tiêu nhưng phương án tương ứng vi phạm ràng buộc không giải quyết được bài toán vô nghiệm.

### 3.2. Bài toán không bị chặn

Một bài toán tối thiểu hóa không bị chặn dưới nếu có thể làm f(x) giảm tùy ý trong F. Khi đó infimum có thể là -∞ và không tồn tại giá trị tối ưu hữu hạn. Tương tự, bài toán tối đa hóa có thể không bị chặn trên.

Trong trường hợp này, không có ý nghĩa khi nói một nghiệm có tỷ lệ gần OPT hữu hạn. Trước khi đánh giá xấp xỉ, cần xác nhận bài toán có nghiệm khả thi và giá trị tối ưu hữu hạn.

### 3.3. Infimum hoặc supremum không đạt được

Với miền liên tục không đóng hoặc hàm mục tiêu không có tính chất bảo đảm đạt cực trị, có thể tồn tại cận dưới đúng nhất nhưng không có nghiệm nào đạt nó. Khi đó dùng infimum cho tối thiểu hóa hoặc supremum cho tối đa hóa.

Ví dụ, tối thiểu hóa f(x)=x trên miền 0 < x < 1 có infimum bằng 0 nhưng không có x khả thi nào đạt giá trị 0. Có thể tìm nghiệm có giá trị nhỏ tùy ý gần 0, nhưng không có nghiệm tối ưu theo nghĩa đạt min.

### 3.4. Nhiều nghiệm tối ưu

Nếu nhiều phương án cùng đạt OPT, thuật toán không cần trả về một nghiệm cụ thể đã được chọn trước. Bất kỳ x* thuộc argmin hoặc argmax đều là nghiệm tối ưu. Khi so sánh nghiệm, có thể cần thêm tiêu chí phụ như tính ổn định, độ đơn giản hoặc khả năng giải thích; tiêu chí phụ phải được nêu rõ.


## 4. Cận trên, cận dưới và khoảng cách tối ưu

Trong nhiều bài toán, ta không biết OPT chính xác. Tuy vậy, có thể có một nghiệm khả thi và một cận lý thuyết để kẹp giá trị tối ưu vào một khoảng.

### 4.1. Bài toán tối thiểu hóa

Giả sử mục tiêu là giảm chi phí. Mọi nghiệm khả thi x đều có:

~~~text
OPT <= f(x)
~~~

Do đó, một nghiệm khả thi cung cấp **cận trên** cho OPT. Nếu ta còn chứng minh được L <= OPT, thì:

~~~text
L <= OPT <= U
~~~

trong đó U = f(x) là chi phí của nghiệm khả thi đang có. Cận dưới L có thể đến từ một bài toán thư giãn, một chứng minh toán học, một đối ngẫu hoặc một cận dưới tổ hợp.

### 4.2. Bài toán tối đa hóa

Với mục tiêu tối đa hóa, mọi nghiệm khả thi x có:

~~~text
f(x) <= OPT
~~~

Nghiệm khả thi cung cấp **cận dưới** cho OPT. Nếu có cận trên U, ta có:

~~~text
L <= OPT <= U
~~~

Ở đây L = f(x) là giá trị của nghiệm khả thi, còn U là cận trên đã chứng minh.

### 4.3. Khoảng cách tối ưu (optimality gap)

Với hai cận L và U, khoảng cách tuyệt đối là:

~~~text
gap_abs = U - L
~~~

Khoảng cách càng nhỏ thì khoảng chứa OPT càng hẹp. Một cách báo cáo chuẩn là nêu cả L, U và gap_abs, thay vì chỉ nói “nghiệm gần tối ưu”.

Nếu L > 0 trong bài toán tối thiểu hóa, nghiệm có chi phí U thỏa:

~~~text
(U - OPT) / OPT <= (U - L) / L
~~~

Nếu U > 0 trong bài toán tối đa hóa, nghiệm có giá trị L thỏa:

~~~text
(OPT - L) / OPT <= (U - L) / U
~~~

Các biểu thức chuẩn hóa này cần điều kiện mẫu số dương. Nếu cận hoặc OPT có thể bằng 0 hay âm, hãy dùng sai số tuyệt đối hoặc một chuẩn hóa phù hợp được định nghĩa rõ.

### 4.4. Ví dụ kẹp giá trị tối ưu

Một bài toán tối thiểu hóa có nghiệm khả thi chi phí U = 120 và chứng minh được OPT >= 100. Khi đó:

~~~text
100 <= OPT <= 120
gap_abs = 20
relative_gap <= 20/100 = 20%
~~~

Ta chưa biết nghiệm có tối ưu hay không, nhưng biết chi phí của nó không vượt quá 20% trên cận dưới đã chứng minh. Nếu cải thiện nghiệm khả thi xuống 108 mà giữ cận dưới 100, khoảng cách tuyệt đối giảm còn 8 và cận sai số tương đối giảm còn 8%.

## 5. Sai số tuyệt đối và sai số tương đối

Một thước đo chất lượng cần cho biết sai khác giữa giá trị của nghiệm và giá trị tối ưu. Có hai cách chuẩn hóa thường gặp.

### 5.1. Sai số tuyệt đối

Với bài toán tối thiểu hóa, nghiệm khả thi có chi phí C và OPT là giá trị tối ưu:

~~~text
absolute_error = C - OPT
~~~

Với bài toán tối đa hóa, nghiệm khả thi có giá trị V:

~~~text
absolute_error = OPT - V
~~~

Nếu nghiệm khả thi và OPT đều được định nghĩa đúng, các sai số này không âm. Sai số tuyệt đối đo chênh lệch theo đơn vị gốc: đồng, giây, km, số máy hoặc số phần tử.

### 5.2. Sai số tương đối

Khi OPT dương, có thể chuẩn hóa sai số theo độ lớn của giá trị tối ưu.

Với bài toán tối thiểu hóa:

~~~text
relative_error = (C - OPT) / OPT
~~~

Với bài toán tối đa hóa:

~~~text
relative_error = (OPT - V) / OPT
~~~

Sai số tương đối không có đơn vị. Nó giúp so sánh bài toán có quy mô giá trị khác nhau. Chênh lệch 10 đơn vị là lớn nếu OPT = 20, nhưng nhỏ nếu OPT = 1.000.000.

### 5.3. Ví dụ

Hai phương án cho bài toán tối thiểu hóa có giá trị tối ưu tham chiếu OPT = 200:

| Phương án | Chi phí C | Sai số tuyệt đối | Sai số tương đối |
| --- | ---: | ---: | ---: |
| A | 210 | 10 | 5% |
| B | 230 | 30 | 15% |

A tốt hơn B theo cả hai thước đo. Nếu so hai bài toán có OPT khác nhau, sai số tương đối giúp đặt chênh lệch vào đúng quy mô.

### 5.4. Khi OPT bằng 0 hoặc gần 0

Nếu OPT = 0, sai số tương đối có mẫu số 0 nên không xác định. Nếu OPT rất gần 0, một sai khác nhỏ theo đơn vị gốc có thể tạo ra tỷ lệ rất lớn và không ổn định.

Trong các trường hợp đó, hãy báo sai số tuyệt đối, một cận cộng ε, hoặc một chuẩn hóa theo thang đo độc lập đã được định nghĩa trước. Không tự thay mẫu số bằng một số nhỏ tùy ý sau khi thấy kết quả.

### 5.5. Khi giá trị mục tiêu âm

Tỷ số nhân thường được định nghĩa cho chi phí hoặc giá trị không âm và có mẫu số dương. Nếu hàm mục tiêu có thể âm, biểu thức C/OPT hoặc V/OPT có thể đảo chiều hoặc mất ý nghĩa. Một phép dịch hàm mục tiêu f(x)+K có thể làm tỷ số thay đổi dù thứ tự các nghiệm không đổi.

Vì vậy, với mục tiêu âm hoặc có cả giá trị âm và dương, ưu tiên khoảng cách cộng, cận trên/dưới hoặc một thước đo được chứng minh phù hợp với miền giá trị. Chỉ dùng tỷ số sau khi nêu rõ điều kiện và lý do phép chuẩn hóa không làm sai ý nghĩa.

## 6. Approximation ratio cho bài toán tối ưu hóa

Approximation ratio đo chất lượng của nghiệm khả thi so với nghiệm tối ưu theo một hệ số nhân. Cách viết phụ thuộc bài toán là tối thiểu hóa hay tối đa hóa.

### 6.1. Tối thiểu hóa

Với chi phí không âm và OPT > 0, thuật toán là ρ-approximation nếu mọi đầu vào hợp lệ đều tạo nghiệm khả thi x và:

~~~text
f(x) <= rho * OPT
rho >= 1
~~~

ρ càng gần 1 thì bảo đảm càng tốt. Nếu ρ = 1, thuật toán luôn đạt tối ưu. Nếu ρ = 2, chi phí không vượt hai lần OPT.

Theo định nghĩa sai số tương đối:

~~~text
(f(x) - OPT) / OPT <= rho - 1
~~~

### 6.2. Tối đa hóa

Với giá trị không âm và OPT > 0, một cách viết phổ biến là thuật toán đạt tỷ lệ ρ nếu:

~~~text
f(x) >= OPT / rho
rho >= 1
~~~

Một quy ước tương đương là gọi α = 1/ρ, với 0 < α <= 1, và viết:

~~~text
f(x) >= alpha * OPT
~~~

Theo cách viết α, α càng gần 1 càng tốt. Theo cách viết ρ, ρ càng gần 1 càng tốt. Phải ghi rõ đang dùng quy ước nào để tránh nhầm “2-approximation” giữa min và max.

### 6.3. Ví dụ so sánh min và max

| Loại bài toán | OPT | Nghiệm thuật toán | Bảo đảm 2-xấp xỉ |
| --- | ---: | ---: | --- |
| Tối thiểu hóa chi phí | 50 | 90 | 90 <= 2×50, đạt |
| Tối đa hóa giá trị | 50 | 30 | 30 >= 50/2, đạt |

Trong hàng tối thiểu hóa, nghiệm có chi phí 90 không được vượt 100. Trong hàng tối đa hóa, nghiệm phải đạt ít nhất 25. Cùng hệ số 2 nhưng chiều bất đẳng thức khác nhau.

### 6.4. Bảo đảm theo mọi đầu vào

Một thuật toán được gọi là ρ-approximation trong worst-case nếu bảo đảm đúng cho mọi đầu vào thuộc lớp đã nêu. Một kết quả tốt trên một bộ dữ liệu hoặc trung bình trên một phân bố không đủ để chứng minh bảo đảm worst-case.

Nếu chỉ chứng minh kỳ vọng, phải ghi “ρ-xấp xỉ theo kỳ vọng”. Nếu bảo đảm đúng với xác suất ít nhất 1-δ, phải ghi rõ xác suất và cách lấy ngẫu nhiên. Không được bỏ từ “kỳ vọng” hoặc “với xác suất cao” khi tóm tắt định lý.

## 7. Bảo đảm cộng và bảo đảm hỗn hợp

Không phải bài toán nào cũng phù hợp với tỷ số nhân. Một bảo đảm cộng có thể rõ nghĩa hơn khi OPT bằng 0, gần 0 hoặc khi giá trị mục tiêu có thể âm.

### 7.1. Bảo đảm cộng cho tối thiểu hóa

Một thuật toán có bảo đảm cộng ε nếu nó trả về nghiệm khả thi x và:

~~~text
f(x) <= OPT + epsilon
epsilon >= 0
~~~

Nghiệm không cách OPT quá ε đơn vị chi phí. Nếu đơn vị là giây, ε được đo bằng giây; nếu đơn vị là số cạnh, ε được đo bằng số cạnh.

### 7.2. Bảo đảm cộng cho tối đa hóa

Với bài toán tối đa hóa, nếu x khả thi thì bảo đảm cộng ε có dạng:

~~~text
f(x) >= OPT - epsilon
~~~

Nghiệm thu được mất không quá ε đơn vị giá trị so với tối ưu.

### 7.3. Bảo đảm hỗn hợp

Một số thuật toán có bảo đảm gồm cả phần tỷ lệ và phần cộng. Ví dụ cho tối thiểu hóa:

~~~text
f(x) <= (1 + epsilon) * OPT + delta
~~~

Trong đó ε kiểm soát sai số tương đối khi OPT lớn, còn δ kiểm soát phần sai số tuyệt đối khi OPT nhỏ. Cần nêu miền giá trị, đơn vị của δ và điều kiện mà định lý bảo đảm.

### 7.4. Chọn thước đo phù hợp

| Tình huống | Thước đo nên cân nhắc |
| --- | --- |
| OPT dương và có quy mô ổn định | Sai số tương đối hoặc approximation ratio |
| OPT có thể bằng 0 | Sai số tuyệt đối hoặc bảo đảm cộng |
| Giá trị mục tiêu có thể âm | Khoảng cách cộng hoặc cận đã chuẩn hóa có chứng minh |
| Bài toán có cận L và U | Optimality gap và khoảng [L,U] |
| Thuật toán ngẫu nhiên | Bảo đảm kỳ vọng hoặc xác suất cao, ghi rõ mô hình |

Không có một thước đo duy nhất phù hợp với mọi hàm mục tiêu. Thước đo phải phản ánh ý nghĩa của đại lượng được tối ưu.

## 8. Ví dụ chứng minh thuật toán 2-xấp xỉ: Vertex Cover

Vertex Cover là bài toán tối thiểu hóa trên đồ thị vô hướng đơn G=(V,E). Ta cần chọn tập đỉnh C sao cho mỗi cạnh có ít nhất một đầu mút thuộc C. Mục tiêu là làm |C| nhỏ nhất.

Một tập C là khả thi nếu:

~~~text
for every edge (u,v) in E:
    u in C or v in C
~~~

Gọi OPT là kích thước Vertex Cover nhỏ nhất.

### 8.1. Thuật toán dựa trên matching cực đại

Một matching là tập cạnh đôi một không chung đầu mút. Matching là cực đại (maximal) nếu không thể thêm cạnh nào khác mà vẫn giữ tính chất matching. Ta xây dựng matching cực đại M bằng cách duyệt cạnh và thêm một cạnh nếu cả hai đầu mút hiện chưa được ghép. Dùng mảng đánh dấu đỉnh đã ghép, bước quét này tốn O(V+E) thời gian với danh sách cạnh.

Sau đó trả về tất cả đầu mút của các cạnh trong M:

~~~text
C = empty set
M = empty matching
for each edge (u,v) in E:
    if u not in C and v not in C:
        add (u,v) to M
        add u and v to C
return C
~~~

Thuật toán này tạo C gồm đúng hai đầu mút cho mỗi cạnh được chọn vào M. Vì M là matching, các cạnh trong M không chung đầu mút nên |C| = 2|M|.

### 8.2. Chứng minh tính khả thi

Giả sử tồn tại cạnh (u,v) không được C phủ. Khi đó cả u và v đều không thuộc C. Vì mọi đầu mút của cạnh trong M đã được đưa vào C, u và v chưa được ghép trong M.

Ta có thể thêm cạnh (u,v) vào M mà không làm hai cạnh trong matching chung đầu mút. Điều này mâu thuẫn với tính cực đại của M. Vì vậy không tồn tại cạnh chưa được phủ; C là Vertex Cover khả thi.

### 8.3. Chứng minh tỷ lệ xấp xỉ

Các cạnh trong matching M đôi một rời nhau. Mọi Vertex Cover, kể cả nghiệm tối ưu, phải chọn ít nhất một đầu mút của mỗi cạnh trong M. Do đó:

~~~text
OPT >= |M|
~~~

Mặt khác, thuật toán chọn cả hai đầu mút của mỗi cạnh trong M:

~~~text
|C| = 2 * |M| <= 2 * OPT
~~~

Vậy thuật toán trả về một nghiệm khả thi có kích thước không quá 2 lần tối ưu. Đây là thuật toán 2-xấp xỉ cho Vertex Cover.

### 8.4. Vì sao cần cả hai chứng minh?

Nếu chỉ chứng minh |C| <= 2*OPT mà không chứng minh C phủ mọi cạnh, kết quả có thể nhỏ nhưng không phải nghiệm của bài toán. Nếu chỉ chứng minh C là Vertex Cover mà không so sánh |C| với OPT, ta mới chứng minh tính đúng đắn về tính khả thi, chưa có bảo đảm chất lượng.

Một phân tích xấp xỉ đầy đủ cần cả hai phần:

1. **Feasibility:** đầu ra thuộc tập nghiệm hợp lệ F.
2. **Quality:** giá trị mục tiêu của đầu ra thỏa bất đẳng thức so với OPT.

## 9. Dùng bài toán thư giãn để tạo cận

Một cách xây dựng cận tối ưu là bỏ bớt một số ràng buộc hoặc nới lỏng miền nghiệm để bài toán dễ giải hơn. Bài toán mới có tập nghiệm bao gồm tập nghiệm gốc.

Gọi F là tập nghiệm gốc và F_relax là tập nghiệm thư giãn, với F nằm trong F_relax.

- Với tối thiểu hóa, mở rộng tập khả thi không thể làm giá trị tối ưu tăng: OPT_relax <= OPT_original. Vì vậy nghiệm thư giãn cung cấp cận dưới cho bài toán gốc.
- Với tối đa hóa, mở rộng tập khả thi không thể làm giá trị tối ưu giảm: OPT_relax >= OPT_original. Vì vậy nghiệm thư giãn cung cấp cận trên cho bài toán gốc.

### 9.1. Ví dụ thư giãn biến nguyên

Một bài toán có biến nhị phân x_i thuộc {0,1}. Nếu thay miền này bằng 0 <= x_i <= 1, ta cho phép biến nhận giá trị phân số. Tập nghiệm thư giãn lớn hơn hoặc bằng tập nghiệm nguyên ban đầu.

Với bài toán tối thiểu hóa, nghiệm thư giãn có giá trị không lớn hơn OPT nguyên; đó là cận dưới. Nghiệm phân số có thể không khả thi đối với bài toán nguyên, nên không được trực tiếp coi nó là nghiệm đầu ra. Ta có thể dùng nó làm cận, sau đó làm tròn hoặc xây dựng nghiệm nguyên và kiểm tra tính khả thi.

### 9.2. Khoảng cách giữa nghiệm và cận

Giả sử bài toán tối thiểu hóa có nghiệm khả thi chi phí 42 và thư giãn cho cận dưới 36. Khi đó OPT nằm trong [36,42], và khoảng cách tuyệt đối không quá 6. Tỷ lệ U/L = 42/36 = 7/6 cho biết nghiệm hiện tại có chi phí không quá 1,167 lần OPT.

Đây là cách đánh giá có chứng cứ ngay cả khi chưa biết nghiệm tối ưu chính xác. Cận càng chặt thì kết luận về chất lượng càng mạnh.


## 10. Nghiệm xấp xỉ và ràng buộc bị nới lỏng

Một thuật toán xấp xỉ có thể được thiết kế theo hai kiểu khác nhau:

- Luôn trả về nghiệm khả thi của bài toán gốc, nhưng giá trị mục tiêu có thể chưa tối ưu.
- Trả về phương án vi phạm một số ràng buộc trong giới hạn được công bố, đồng thời có bảo đảm về giá trị mục tiêu.

Kiểu thứ hai thường được mô tả bằng bảo đảm hai tiêu chí (bicriteria) hoặc nghiệm ε-khả thi. Cần phân biệt rõ vì một phương án tốt về mục tiêu nhưng vi phạm ràng buộc cứng không phải nghiệm khả thi của bài toán gốc.

### 10.1. Nới lỏng ràng buộc có định lượng

Giả sử giới hạn dung lượng là W. Một thuật toán có thể trả phương án dùng tối đa (1+ε)W dung lượng và có giá trị mục tiêu tốt hơn. Đây là bảo đảm vi phạm giới hạn có kiểm soát, nhưng nó chỉ hợp lệ nếu ứng dụng cho phép mức vượt đó hoặc mô hình đã định nghĩa dung lượng nới lỏng.

Nếu hệ thống vật lý tuyệt đối không thể vượt W, phương án này không thể triển khai trực tiếp. Cần một bước sửa để khôi phục tính khả thi, và phải tính ảnh hưởng của bước sửa đến giá trị mục tiêu.

### 10.2. Sửa một phương án thành nghiệm khả thi

Một quy trình heuristic có thể tạo phương án x chưa khả thi rồi sửa thành x'. Khi đánh giá, cần kiểm tra:

1. x' có thỏa tất cả ràng buộc gốc không?
2. Chi phí sửa có được tính trong thời gian thuật toán không?
3. Giá trị f(x') thay đổi bao nhiêu so với f(x)?
4. Có bảo đảm toán học nào cho chất lượng của x' không?

Không thể chuyển bảo đảm chất lượng của phương án chưa khả thi sang x' nếu chưa chứng minh bước sửa giữ được bất đẳng thức cần thiết.

### 10.3. Dung sai số học

Trong tính toán dấu phẩy động, một ràng buộc lý thuyết như g(x) <= 0 có thể được kiểm tra bằng dung sai τ:

~~~text
g(x) <= tau
~~~

τ cần được chọn theo đơn vị và thang đo của ràng buộc. Nếu các ràng buộc có độ lớn rất khác nhau, dùng một dung sai tuyệt đối chung có thể không hợp lý; có thể cần dung sai tương đối hoặc chuẩn hóa.

Hãy báo cáo giá trị vi phạm lớn nhất, dung sai được dùng và cách tính. Dung sai số học chỉ xử lý sai số tính toán; nó không tự cho phép vi phạm một ràng buộc nghiệp vụ.

## 11. Nhiều tiêu chí chất lượng

Một bài toán thực tế có thể quan tâm nhiều đại lượng cùng lúc: chi phí, thời gian, độ trễ, năng lượng, độ công bằng hoặc độ tin cậy. Khi đó, một nghiệm có thể tốt hơn về một tiêu chí nhưng kém hơn ở tiêu chí khác.

### 11.1. Hàm mục tiêu tổng hợp

Một cách là gộp các tiêu chí thành một hàm mục tiêu có trọng số:

~~~text
score(x) = w1*f1(x) + w2*f2(x) + ... + wk*fk(x)
~~~

Cách này cần chuẩn hóa đơn vị và chọn trọng số w_i. Nếu một tiêu chí đo bằng mili giây còn tiêu chí khác đo bằng tiền, cộng trực tiếp mà không chuẩn hóa sẽ làm kết quả phụ thuộc đơn vị đo.

### 11.2. Pareto dominance

Một nghiệm x trội hơn y theo Pareto nếu x không kém y ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí. Các nghiệm không bị nghiệm khác trội tạo thành biên Pareto.

Nếu hai nghiệm không trội nhau, không thể nói một nghiệm “tốt hơn” tuyệt đối nếu chưa nêu ưu tiên hoặc trọng số. Hãy báo cáo vector tiêu chí hoặc biên Pareto thay vì gộp thành một con số tùy ý.

### 11.3. Chất lượng phải đi cùng tính khả thi

Trong tối ưu đa mục tiêu, trước hết vẫn phải xác định miền nghiệm khả thi. Một phương án vi phạm giới hạn ngân sách không trở thành nghiệm Pareto hợp lệ chỉ vì nó có độ trễ thấp. Pareto dominance chỉ nên áp dụng trên các phương án thuộc cùng miền ràng buộc đã công bố.

## 12. Bảo đảm lý thuyết và kết quả thực nghiệm

Một thuật toán có thể được đánh giá bằng chứng minh worst-case, bảo đảm kỳ vọng, kết quả trên phân bố đầu vào hoặc benchmark thực tế. Các loại bằng chứng này trả lời những câu hỏi khác nhau.

### 12.1. Bảo đảm worst-case

Bảo đảm worst-case khẳng định bất đẳng thức chất lượng đúng với mọi đầu vào thuộc miền đã định. Ví dụ, thuật toán Vertex Cover ở trên luôn trả nghiệm khả thi có kích thước không quá 2OPT.

### 12.2. Bảo đảm theo kỳ vọng hoặc xác suất

Với thuật toán ngẫu nhiên, có thể chứng minh:

~~~text
E[f(x)] <= rho * OPT
~~~

cho bài toán tối thiểu hóa, hoặc chứng minh với xác suất ít nhất 1-δ đầu ra thỏa một bất đẳng thức chất lượng. Phải tách hai phát biểu: kỳ vọng tốt không nhất thiết có nghĩa mỗi lần chạy đều tốt; bảo đảm xác suất cao cần nêu rõ δ và sự kiện được bảo đảm.

Tính khả thi cũng cần được xét riêng. Thuật toán có thể luôn khả thi nhưng giá trị mục tiêu chỉ được bảo đảm theo kỳ vọng; hoặc chỉ tạo nghiệm khả thi với xác suất 1-δ. Không nên gộp hai xác suất này.

### 12.3. Benchmark không chứng minh approximation ratio

Nếu một heuristic tạo nghiệm có chi phí 105 trong benchmark và nghiệm tốt nhất đã biết có chi phí 100, ta có thể báo chênh lệch 5% so với nghiệm tốt nhất đã biết. Nhưng nếu chưa chứng minh 100 là OPT, ta không thể kết luận heuristic có ratio 1,05.

Nên ghi rõ benchmark dùng chuẩn nào:

- Nghiệm tối ưu đã được chứng minh.
- Cận dưới hoặc cận trên đã chứng minh.
- Nghiệm tốt nhất đã biết từ solver hoặc từ các thuật toán khác.
- Nghiệm tham chiếu do người dùng hoặc hệ thống cung cấp.

OPT đã được chứng minh hoặc một cặp cận đã được chứng minh (thường gồm nghiệm khả thi và cận đối diện) mới cho phép tạo khoảng chứa OPT có chứng cứ toán học. Một cận đơn lẻ chỉ kẹp được OPT khi đã có cận hợp lệ ở phía còn lại. “Best known” có thể tốt hơn nghiệm của ta nhưng không nhất thiết tối ưu.

### 12.4. Báo cáo kết quả thực nghiệm

Một bảng đánh giá nên tách các cột:

| Đầu vào | Khả thi? | Giá trị mục tiêu | OPT hoặc cận | Gap/ratio | Thời gian | Bộ nhớ |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| I1 | Có | 105 | OPT = 100 | 1,05 | 0,8 s | 32 MB |
| I2 | Có | 84 | 80 <= OPT <= 84 | gap <= 4 | 1,2 s | 40 MB |
| I3 | Không | 70 | không áp dụng | không áp dụng | 0,4 s | 28 MB |

Các số trong bảng chỉ minh họa cách báo cáo. Với I3, dù giá trị mục tiêu 70 có vẻ tốt, phương án không khả thi nên không được xếp hạng như một nghiệm hợp lệ.


## 13. Quy trình đánh giá một nghiệm

Khi một thuật toán trả về phương án x, hãy đánh giá theo thứ tự:

1. **Kiểm tra miền:** x có đúng kiểu và thuộc miền D không? Ví dụ biến nguyên có thực sự nguyên không?
2. **Kiểm tra ràng buộc:** mọi điều kiện cứng có được thỏa không? Nếu chỉ thỏa trong dung sai, hãy ghi rõ ε.
3. **Tính giá trị:** đánh giá f(x) bằng cùng định nghĩa và đơn vị đã dùng trong đặc tả.
4. **Xác định hướng tối ưu:** bài toán là min hay max? Giá trị lớn hơn hay nhỏ hơn mới tốt?
5. **Tìm chuẩn so sánh:** OPT đã biết chính xác chưa, hay chỉ có cận L/U hoặc nghiệm tốt nhất đã biết?
6. **Chọn thước đo:** sai số tuyệt đối, sai số tương đối, approximation ratio, bảo đảm cộng hay optimality gap.
7. **Kiểm tra điều kiện của thước đo:** OPT có dương không? Có thể bằng 0 hoặc âm không? Bất đẳng thức có đúng chiều không?
8. **Báo cáo tài nguyên:** thời gian, bộ nhớ, I/O và số lần chạy nếu thuật toán ngẫu nhiên.

### Mẫu báo cáo

~~~text
Problem: minimize / maximize f(x)
Feasibility: PASS / FAIL / epsilon-feasible
Constraint violation: ...
Candidate objective: ...
Reference: OPT / lower bound / upper bound / best-known
Absolute gap: ...
Relative error or approximation ratio: ...
Guarantee type: worst-case / expected / with probability 1-delta / empirical
Runtime: ...
Memory and I/O: ...
~~~

Mẫu báo cáo buộc người đánh giá tách tính khả thi khỏi chất lượng và cho biết mức độ chắc chắn của chuẩn tham chiếu.

## 14. Những lỗi thường gặp

- **Chọn phương án có mục tiêu tốt nhưng vi phạm ràng buộc:** phương án đó không thuộc tập khả thi của bài toán gốc.
- **Nhầm nghiệm với giá trị:** x là phương án; f(x) là con số đánh giá phương án; OPT là giá trị tốt nhất.
- **Không phân biệt min và max:** chiều bất đẳng thức của approximation ratio khác nhau.
- **Gọi nghiệm khả thi là nghiệm tối ưu:** khả thi chỉ chứng minh hợp lệ, không chứng minh đạt OPT.
- **Dùng tỷ số khi OPT bằng 0:** sai số tương đối hoặc ratio có thể không xác định.
- **Dùng ratio cho mục tiêu âm mà không chứng minh:** phép chia có thể làm mất ý nghĩa thứ tự và khoảng cách.
- **Dùng nghiệm tốt nhất đã biết như OPT:** một nghiệm tham chiếu chưa chắc đã tối ưu.
- **Chỉ chứng minh chất lượng mà quên khả thi:** bất đẳng thức mục tiêu không cứu được đầu ra vi phạm ràng buộc.
- **Chỉ chứng minh khả thi mà không có cận chất lượng:** chưa đủ để gọi là thuật toán xấp xỉ với một ratio cụ thể.
- **Không nêu loại bảo đảm:** worst-case, kỳ vọng, xác suất cao và thực nghiệm không tương đương.
- **Bỏ qua dung sai:** một nghiệm vi phạm nhẹ do làm tròn cần được báo cáo theo tiêu chuẩn ε rõ ràng.
- **Gộp nhiều mục tiêu tùy tiện:** trọng số và chuẩn hóa đơn vị ảnh hưởng trực tiếp đến kết quả.

## 15. Bài tập tự kiểm tra

### Bài 1: Phân biệt khả thi và chất lượng

Một bài toán tối đa hóa có ràng buộc chi phí không vượt 10. Phương án A có giá trị 30 nhưng chi phí 12; phương án B có giá trị 24 và chi phí 10. Phương án nào là nghiệm khả thi?

**Gợi ý trả lời:** chỉ B khả thi. A có giá trị mục tiêu cao hơn nhưng vi phạm ràng buộc ngân sách, nên không phải nghiệm của bài toán gốc.

### Bài 2: Tính sai số

Một bài toán tối thiểu hóa có OPT = 80. Thuật toán trả nghiệm khả thi có chi phí 92. Tính sai số tuyệt đối, sai số tương đối và approximation ratio.

**Gợi ý trả lời:** sai số tuyệt đối = 92-80 = 12; sai số tương đối = 12/80 = 15%; ratio = 92/80 = 1,15.

### Bài 3: Tối đa hóa

Một bài toán tối đa hóa có OPT = 120. Thuật toán trả giá trị khả thi 90 trên đầu vào này. Tỷ số xấp xỉ của nghiệm trên đầu vào đó là bao nhiêu theo quy ước ρ?

**Gợi ý trả lời:** cần 90 >= 120/ρ, nên ρ = 120/90 = 4/3 cho đầu vào này. Một kết quả đơn lẻ không chứng minh thuật toán có bảo đảm ρ-xấp xỉ trên mọi đầu vào.

### Bài 4: Cận tối ưu

Một bài toán tối thiểu hóa có cận dưới L = 45 và nghiệm khả thi U = 54. Hãy nêu khoảng chứa OPT, gap tuyệt đối và cận ratio.

**Gợi ý trả lời:** 45 <= OPT <= 54; gap tuyệt đối = 9; U/L = 54/45 = 1,2, nên nghiệm có chi phí không quá 1,2 lần OPT.

### Bài 5: Chứng minh Vertex Cover

Vì sao tập các đầu mút của một matching cực đại là Vertex Cover? Vì sao kích thước của nó không quá 2OPT?

**Gợi ý trả lời:** nếu có cạnh không được phủ, cả hai đầu mút đều chưa ghép và có thể thêm cạnh đó vào matching, trái với tính cực đại. Mọi vertex cover phải chọn ít nhất một đầu mút trên mỗi cạnh matching rời nhau, nên OPT >= |M|; thuật toán chọn 2|M| đỉnh, do đó |C| <= 2OPT.

### Bài 6: Chọn thước đo

Một bài toán tối thiểu hóa có thể có OPT = 0. Vì sao không nên chỉ báo sai số tương đối? Hãy nêu một thước đo thay thế.

**Gợi ý trả lời:** mẫu số OPT bằng 0 làm sai số tương đối không xác định. Có thể dùng sai số tuyệt đối hoặc bảo đảm cộng f(x) <= OPT+ε.

### Bài 7: Nghiệm tốt nhất đã biết

Một heuristic trả chi phí 101; solver khác đã tìm được nghiệm chi phí 100 nhưng chưa chứng minh tối ưu. Có thể khẳng định heuristic có approximation ratio 1,01 không?

**Gợi ý trả lời:** chưa thể. 100 chỉ là nghiệm tốt nhất đã biết, nên OPT có thể thấp hơn. Có thể báo heuristic kém hơn nghiệm tham chiếu khoảng 1%, nhưng không thể gọi đó là ratio so với OPT nếu chưa có chứng minh hoặc cận thích hợp.

## Kết luận

Nghiệm khả thi là phương án thỏa mọi ràng buộc của bài toán. Giá trị mục tiêu f(x) đo chất lượng của phương án, còn OPT là giá trị tốt nhất trong toàn bộ tập khả thi. Một phương án có giá trị mục tiêu hấp dẫn nhưng vi phạm ràng buộc không phải nghiệm hợp lệ; một nghiệm khả thi cũng chưa mặc nhiên là nghiệm tối ưu.

Để đánh giá chất lượng, có thể dùng cận trên/dưới, optimality gap, sai số tuyệt đối, sai số tương đối, approximation ratio hoặc bảo đảm cộng. Với bài toán tối thiểu hóa, nghiệm khả thi cho cận trên; với tối đa hóa, nghiệm khả thi cho cận dưới. Tỷ số nhân cần điều kiện thích hợp, thường là giá trị tối ưu dương; khi OPT bằng 0 hoặc mục tiêu có thể âm, thước đo cộng thường an toàn và rõ nghĩa hơn.

Một thuật toán xấp xỉ đầy đủ phải chứng minh cả hai điều: đầu ra khả thi và giá trị mục tiêu nằm trong giới hạn đã công bố so với OPT. Ví dụ Vertex Cover dùng matching cực đại tạo nghiệm khả thi có kích thước không quá 2OPT. Khi báo cáo thực nghiệm, hãy phân biệt OPT đã chứng minh với nghiệm tốt nhất đã biết, nêu rõ loại bảo đảm và đo thêm thời gian, bộ nhớ cùng I/O. Nhờ vậy, chất lượng thuật toán được đánh giá bằng bằng chứng phù hợp thay vì chỉ một con số mục tiêu.
