# Ràng buộc cứng, ưu tiên mềm và đánh đổi giữa các mục tiêu

Trong constraint programming, một mô hình thường chứa nhiều điều kiện cần thỏa mãn cùng lúc. Có điều kiện là bắt buộc: lịch làm việc phải có đủ người trực, một phòng không thể tổ chức hai cuộc họp cùng thời điểm, nhân viên phải có thời gian nghỉ tối thiểu. Cũng có điều kiện chỉ thể hiện mong muốn: nhân viên thích ca sáng, cuộc họp nên nằm gần giờ làm việc của người tham dự, tải công việc nên được chia đều.

Nếu xem mọi điều kiện như nhau, solver có thể tạo ra kết quả không dùng được hoặc không biết phải đánh đổi điều gì khi các mong muốn xung đột. Vì vậy, mô hình cần phân biệt **ràng buộc cứng** (hard constraints) xác định nghiệm hợp lệ và **ưu tiên mềm** (soft constraints) đánh giá nghiệm nào đáng chọn hơn. Khi có nhiều mục tiêu, người thiết kế còn phải quy định cách so sánh chúng: dùng tổng trọng số, thứ tự ưu tiên hay tập nghiệm Pareto.

## 1. Bài toán có miền nghiệm và tiêu chí đánh giá

Xét bài toán xếp lịch cho ba nhân viên vào hai ca: sáng và chiều. Mỗi ca cần đúng một người; một nhân viên không thể làm cả hai ca; người được xếp phải có kỹ năng phù hợp và không được xếp vào ca họ đã đăng ký nghỉ. Ngoài các điều kiện bắt buộc, nhân viên có thể đăng ký ca ưa thích và nhà quản lý muốn phân bổ lịch công bằng.

Một mô hình constraint thường có ba thành phần:

1. **Biến quyết định:** những giá trị solver cần tìm, ví dụ `assigned[employee, shift]` cho biết nhân viên nào được gán vào ca nào.
2. **Miền giá trị và ràng buộc:** các giá trị được phép và các quan hệ phải đúng.
3. **Mục tiêu:** thước đo dùng để xếp hạng các nghiệm hợp lệ, nếu bài toán có tối ưu hóa.

Gọi `D` là tập tất cả phép gán thuộc miền biến. Mỗi ràng buộc cứng `H_i(x)` là một mệnh đề đúng/sai. Tập nghiệm khả thi là:

\[
F = \{x \in D \mid H_i(x)=\mathrm{true}\;\text{với mọi }i\}.
\]

Solver trước hết phải tìm (x\) thuộc (F). Nếu cần chọn nghiệm tốt nhất, ta dùng các hàm phạt hoặc mục tiêu mềm để so sánh những phần tử trong (F). Đây là ranh giới quan trọng: ràng buộc cứng quyết định một phương án có hợp lệ hay không; ưu tiên mềm quyết định phương án hợp lệ nào được ưa thích hơn.

## 2. Ràng buộc cứng xác định điều không được vi phạm

Ràng buộc cứng biểu diễn luật, giới hạn tài nguyên hoặc điều kiện an toàn mà mọi nghiệm được chấp nhận đều phải thỏa mãn. Với bài toán xếp lịch, ví dụ:

- Mỗi ca có đúng một nhân viên đủ điều kiện.
- Mỗi nhân viên được phân tối đa một ca trong ngày.
- Nhân viên không được xếp vào thời gian đã đăng ký nghỉ.
- Nhân viên phải có chứng chỉ cần thiết cho loại ca.
- Khoảng nghỉ giữa hai ca liên tiếp phải đạt mức tối thiểu theo quy định.

Nếu mô hình chỉ có các điều kiện cứng, bài toán là bài toán tìm nghiệm khả thi (feasibility problem). Solver cần tìm một phép gán thỏa tất cả điều kiện; không cần xếp hạng nghiệm nếu ứng dụng không yêu cầu.

Ví dụ, có thể mô tả các điều kiện cứng bằng pseudocode:

```text
for each shift:
    exactly_one(assigned[employee, shift]
                where employee is qualified)

for each employee:
    sum(assigned[employee, shift] for shift in shifts) <= 1

for each unavailable employee-shift pair:
    assigned[employee, shift] = 0
```

Đây là cách mô tả quan hệ và giới hạn, không phải quy trình gán ca lần lượt. Solver được tự chọn biến nào thử trước, giá trị nào thử trước và cách lan truyền ràng buộc, miễn kết quả tuân thủ mô hình.

## 3. Ưu tiên mềm mô tả điều mong muốn

Ưu tiên mềm là điều kiện mà hệ thống cố gắng đáp ứng, nhưng được phép vi phạm nếu việc đáp ứng nó khiến các mục tiêu khác hoặc các ràng buộc cứng không thể thỏa mãn.

Trong bài toán xếp lịch, ví dụ:

- Nhân viên muốn làm ca sáng hoặc ca chiều.
- Nhân viên muốn tránh hai ca tối liên tiếp.
- Lịch nên cân bằng số ca cuối tuần giữa mọi người.
- Nên hạn chế thay đổi so với lịch đã công bố.
- Nên giảm thời gian di chuyển giữa hai địa điểm làm việc.

Mỗi ưu tiên mềm cần có cách đo mức độ không được đáp ứng. Với một mong muốn nhị phân, ta có thể định nghĩa:

\[
p_j(x)=
\begin{cases}
0 & \text{nếu ưu tiên }j\text{ được đáp ứng},\\
1 & \text{nếu ưu tiên }j\text{ bị vi phạm}.
\end{cases}
\]

Với ưu tiên có mức độ, hàm phạt có thể là số phút chờ, số ca lệch mong muốn hoặc mức chênh lệch tải công việc. Giá trị phạt càng lớn thì phương án càng không được ưa thích theo tiêu chí đó.

Điểm quan trọng là một ưu tiên mềm vẫn phải được mô tả rõ. “Lịch nên công bằng” chưa đủ để solver tính toán; cần định nghĩa công bằng được đo bằng số ca, giờ làm, ca cuối tuần, độ lệch so với trung bình hay một thước đo khác.

## 4. Ví dụ mô hình kết hợp hard và soft

Giả sử có ba nhân viên `An`, `Binh`, `Chi` và hai ca `Morning`, `Evening`. Mỗi ca cần một người; mỗi người chỉ làm tối đa một ca. An và Bình đều thích ca sáng, Chi thích ca chiều. Các mong muốn có thể xung đột vì chỉ có một vị trí ở mỗi ca.

Pseudocode của mô hình:

```text
decision variable:
    assigned[e, s] in {0, 1}

HARD:
    assigned[An, Morning]
  + assigned[Binh, Morning]
  + assigned[Chi, Morning] = 1

    assigned[An, Evening]
  + assigned[Binh, Evening]
  + assigned[Chi, Evening] = 1

    for each employee e:
        assigned[e, Morning] + assigned[e, Evening] <= 1

SOFT:
    penalty_an_morning = 1 - assigned[An, Morning]
    penalty_binh_morning = 1 - assigned[Binh, Morning]
    penalty_chi_evening = 1 - assigned[Chi, Evening]
```

Ràng buộc cứng đảm bảo hai ca đều có người và không ai làm hai ca. Ba biểu thức mềm đo việc không đáp ứng từng nguyện vọng. Do An và Bình cùng muốn ca sáng nhưng ca này chỉ có một chỗ, ít nhất một trong hai ưu tiên phải bị vi phạm. Solver không thể đáp ứng tất cả mong muốn cùng lúc; mô hình cần chỉ ra cách đánh đổi được chấp nhận.

Nếu mỗi ưu tiên có trọng số, ta có thể tối thiểu hóa tổng phạt. Nếu nguyện vọng của An quan trọng gấp đôi nguyện vọng của Bình, có thể đặt trọng số tương ứng. Nhưng trọng số là quyết định nghiệp vụ, không phải điều solver tự suy ra từ dữ liệu.

Giả sử trọng số cho nguyện vọng ca sáng của An là 5, của Bình là 3 và nguyện vọng ca chiều của Chi là 4. Một số phương án minh họa:

| Phương án | Ca sáng | Ca chiều | Ưu tiên bị vi phạm | Tổng phạt |
|---|---|---|---|---:|
| A | An | Chi | Bình muốn ca sáng | 3 |
| B | Bình | Chi | An muốn ca sáng | 5 |
| C | An | Bình | Bình muốn ca sáng; Chi muốn ca chiều | 7 |

Với ba phương án này, weighted sum chọn A vì tổng phạt bằng 3. Cả ba vẫn thỏa các ràng buộc cứng. Nếu thay đổi trọng số của An và Bình, lựa chọn giữa A và B có thể đổi; đó là lý do cần xác nhận trọng số phản ánh đúng mức ưu tiên của nghiệp vụ.

## 5. Weighted sum: quy đổi nhiều ưu tiên thành một hàm mục tiêu

Một cách phổ biến là gán trọng số `w_j` cho từng hàm phạt `p_j(x)`, rồi tối thiểu hóa tổng:

\[
P(x)=\sum_{j=1}^{m} w_j p_j(x),\qquad w_j\geq 0.
\]

Ví dụ, một lịch có ba tiêu chí:

- `p_1`: số lần nhân viên không được xếp ca mong muốn.
- `p_2`: độ lệch số giờ làm giữa các nhân viên.
- `p_3`: tổng thời gian di chuyển giữa các địa điểm.

Ta có thể dùng:

\[
\min P(x)=10p_1(x)+3p_2(x)+p_3(x).
\]

Trong mô hình này, vi phạm một nguyện vọng có trọng số 10; một đơn vị lệch giờ có trọng số 3; một đơn vị thời gian di chuyển có trọng số 1. Solver chọn nghiệm khả thi có tổng phạt nhỏ nhất.

### Ưu điểm

- Dễ biểu diễn thành một hàm mục tiêu duy nhất.
- Cho phép đánh đổi giữa nhiều tiêu chí trong cùng một lần tối ưu.
- Nhiều solver hỗ trợ trực tiếp objective tuyến tính hoặc tổng có trọng số.
- Có thể thêm, bớt tiêu chí mà không cần thay đổi cấu trúc cơ bản của bài toán.

### Rủi ro khi chọn trọng số

Trọng số quá nhỏ có thể khiến một ưu tiên quan trọng bị hy sinh để cải thiện nhiều ưu tiên ít quan trọng. Trọng số quá lớn có thể làm các tiêu chí khác gần như không còn tác động. Nếu các hàm phạt dùng đơn vị khác nhau, chẳng hạn số lần vi phạm, số giờ và chi phí tiền tệ, việc so sánh trực tiếp các con số có thể không hợp lý.

Trước khi chọn trọng số, cần:

1. Xác định đơn vị và khoảng giá trị có thể có của từng hàm phạt.
2. Chuẩn hóa hoặc quy đổi về thang đo có ý nghĩa nghiệp vụ khi cần.
3. Thảo luận xem một đơn vị cải thiện tiêu chí này đáng giá bao nhiêu đơn vị của tiêu chí khác.
4. Kiểm tra nghiệm trên nhiều bộ dữ liệu và thay đổi trọng số để xem kết quả nhạy đến đâu.

Weighted sum cho phép bù trừ: một mức xấu đi ở tiêu chí này có thể được bù bởi mức cải thiện ở tiêu chí khác. Nếu nghiệp vụ không cho phép điều đó, cần một cách ưu tiên khác.

## 6. Lexicographic optimization: ưu tiên theo thứ bậc

Trong tối ưu từ điển (lexicographic optimization), các mục tiêu được xếp theo thứ tự quan trọng. Solver tối ưu mục tiêu thứ nhất; trong số các nghiệm đạt giá trị tốt nhất của mục tiêu đó, mới tối ưu mục tiêu thứ hai; tiếp tục tương tự với các mục tiêu sau.

Ví dụ:

1. Trước hết, tối thiểu hóa số lần thiếu nhân sự ở vị trí bắt buộc (nếu thiếu nhân sự được mô hình cho phép như một biến vi phạm có kiểm soát).
2. Khi giá trị mục tiêu thứ nhất đã tối ưu, tối thiểu hóa số ca làm thêm.
3. Khi hai mục tiêu trên đã tối ưu, tối thiểu hóa số nguyện vọng cá nhân không được đáp ứng.

Có thể biểu diễn mục tiêu theo vector:

\[
\min_{lex}\;(f_1(x),f_2(x),f_3(x)).
\]

So sánh từ trái sang phải: phương án có `f_1` nhỏ hơn luôn được ưu tiên, bất kể các giá trị phía sau. Chỉ khi `f_1` bằng nhau mới so sánh `f_2`; nếu cả hai bằng nhau mới so sánh `f_3`.

Lexicographic optimization phù hợp khi thứ bậc ưu tiên là tuyệt đối. Nó tránh việc một cải thiện nhỏ ở mục tiêu thấp hơn đánh đổi một kết quả tệ hơn ở mục tiêu cao hơn.

Nếu solver không hỗ trợ nhiều objective theo thứ bậc, có thể giải tuần tự: tối ưu `f_1`, cố định `f_1` bằng giá trị tối ưu vừa tìm, sau đó tối ưu `f_2`, rồi cố định cả hai và tối ưu `f_3`. Cách làm này cần xác nhận mỗi bước đã chứng minh tối ưu trước khi cố định giá trị; nếu chỉ có nghiệm khả thi trong thời gian giới hạn, không thể xem giá trị đó là tối ưu toàn cục.

## 7. Khi nào dùng trọng số lớn để mô phỏng thứ bậc?

Đôi khi người thiết kế dùng một trọng số rất lớn cho tiêu chí ưu tiên cao để mô phỏng lexicographic optimization bằng weighted sum. Cách này chỉ tương đương khi trọng số được chọn đủ lớn so với mọi cải thiện tối đa có thể có ở các tiêu chí thấp hơn.

Giả sử (f_1\) là số vi phạm ưu tiên cao, còn tổng giá trị tối đa của các tiêu chí thấp hơn không vượt quá (B\). Nếu mọi giá trị là số nguyên, chọn trọng số cho (f_1\) lớn hơn (B\) có thể bảo đảm một đơn vị cải thiện (f_1\) luôn quan trọng hơn mọi cải thiện ở các tiêu chí thấp hơn. Nhưng nếu không có cận đúng cho (B\), “trọng số rất lớn” chỉ là phỏng đoán.

Trọng số cực lớn cũng có thể gây vấn đề số học, tràn số hoặc làm mô hình khó giải hơn. Khi solver hỗ trợ multi-objective hoặc giải tuần tự, dùng thứ bậc tường minh thường dễ giải thích và ít phụ thuộc vào việc chọn một hằng số lớn tùy tiện.

## 8. Pareto optimization: không phải lúc nào cũng có một nghiệm tốt nhất duy nhất

Khi có nhiều mục tiêu xung đột và không muốn tự đặt trọng số hay thứ bậc, có thể xem xét nghiệm Pareto.

Một nghiệm `x` bị nghiệm `y` trội (dominated) nếu `y` không tệ hơn `x` ở mọi mục tiêu và tốt hơn ở ít nhất một mục tiêu. Nghiệm không bị nghiệm nào khác trội gọi là nghiệm Pareto (Pareto-optimal hoặc non-dominated).

Ví dụ, một hệ thống cần cân bằng chi phí và thời gian giao hàng. Giả sử các phương án khả thi có kết quả:

| Phương án | Chi phí | Thời gian |
|---|---:|---:|
| A | 100 | 8 giờ |
| B | 120 | 6 giờ |
| C | 130 | 9 giờ |
| D | 90 | 11 giờ |

Ta giả sử cả hai tiêu chí đều cần tối thiểu hóa. Phương án C bị A trội vì A vừa rẻ hơn vừa nhanh hơn. A, B và D không trội lẫn nhau: A rẻ hơn B nhưng chậm hơn; D rẻ nhất nhưng chậm nhất. Chúng tạo thành một phần của biên Pareto.

Biên Pareto giúp người ra quyết định nhìn thấy các đánh đổi thực tế. Thay vì ép solver chọn một nghiệm bằng trọng số chưa được thống nhất, hệ thống có thể trình bày một số phương án không bị trội để người dùng lựa chọn theo bối cảnh.

Tập nghiệm Pareto có thể lớn. Trong thực tế, cần giới hạn số mục tiêu, dùng ngưỡng chấp nhận hoặc chỉ giữ các nghiệm đại diện. Nếu người dùng cuối cùng vẫn cần một phương án duy nhất, cần một quy tắc lựa chọn bổ sung.

## 9. Ràng buộc cứng và ưu tiên mềm không nên bị nhầm lẫn

Một sai lầm phổ biến là đưa điều kiện bắt buộc vào hàm phạt với trọng số hữu hạn. Khi đó, solver có thể vi phạm điều kiện đó nếu lợi ích ở các tiêu chí khác đủ lớn.

Ví dụ, nếu thời gian nghỉ tối thiểu theo quy định là 11 giờ, hãy mô hình hóa thành ràng buộc cứng:

```text
rest_hours(employee, shift_a, shift_b) >= 11
```

Không nên chỉ đặt phạt 100 điểm cho mỗi lần vi phạm nếu nghiệp vụ không cho phép vi phạm. Một phương án vi phạm quy định không trở nên hợp lệ chỉ vì tổng điểm của nó thấp.

Ngược lại, nếu một người chỉ “thích” ca sáng, không nên đặt thành ràng buộc cứng. Nếu mọi người đều muốn cùng một ca, mô hình có thể vô nghiệm dù vẫn tồn tại lịch hợp lệ đáp ứng nhu cầu vận hành.

Hãy dùng câu hỏi sau để phân loại:

- Nếu điều kiện bị vi phạm, phương án có được phép đưa vào sử dụng không? Nếu không, đó thường là hard constraint.
- Nếu điều kiện bị vi phạm, phương án vẫn dùng được nhưng kém hấp dẫn hơn? Đó thường là soft constraint.
- Nếu điều kiện chỉ áp dụng khi một tình huống khác xảy ra, hãy mô hình hóa điều kiện kích hoạt rõ ràng thay vì gán một trọng số chung.

## 10. Ràng buộc mềm có thể dùng biến vi phạm

Một cách biểu diễn phổ biến là tạo biến chỉ báo (violation indicator) hoặc biến độ lệch (slack/deviation variable) cho từng ưu tiên mềm.

Ví dụ, nếu nhân viên `An` muốn làm ca sáng, ta có thể định nghĩa:

```text
assigned_An_Morning in {0, 1}
violation_An_Morning in {0, 1}

violation_An_Morning = 1 - assigned_An_Morning
```

Khi An được xếp ca sáng, biến vi phạm bằng 0. Nếu An không được xếp ca sáng, biến vi phạm bằng 1. Mục tiêu có thể tối thiểu hóa tổng các biến vi phạm có trọng số.

Với một mục tiêu dạng khoảng, ví dụ tải công việc của mỗi nhân viên nên gần mức 40 giờ, có thể dùng biến lệch không âm:

```text
deviation[e] >= hours[e] - 40
deviation[e] >= 40 - hours[e]
deviation[e] >= 0
```

Tối thiểu hóa `deviation[e]` khiến biến này bằng trị tuyệt đối của chênh lệch khi nghiệm tối ưu. Nếu muốn giảm tổng chênh lệch, tối thiểu hóa tổng `deviation[e]`; nếu muốn tránh người lệch quá nhiều, có thể tối thiểu hóa độ lệch lớn nhất hoặc dùng mục tiêu khác phù hợp.

Với penalty bậc thang, chẳng hạn trễ 0-5 phút không đáng kể, 6-15 phút bị phạt nhẹ, hơn 15 phút bị phạt nặng, có thể dùng biến phụ và ràng buộc tuyến tính hóa hoặc biểu thức piecewise nếu solver hỗ trợ. Cần đảm bảo công thức phạt đúng với ý nghĩa nghiệp vụ.

## 11. Điều gì xảy ra khi các ràng buộc cứng mâu thuẫn?

Nếu tập khả thi (F\) rỗng, bài toán vô nghiệm theo mô hình hiện tại. Solver không thể tạo ra một phương án thỏa mọi ràng buộc cứng vì không có phép gán nào như vậy.

Ví dụ:

- Một ca cần đúng một nhân viên.
- Chỉ có một nhân viên đủ điều kiện.
- Nhân viên đó đã đăng ký nghỉ.
- Quy tắc nghỉ là hard constraint.

Không có phương án hợp lệ. Tăng trọng số ưu tiên mềm không giải quyết được mâu thuẫn này.

Các hướng xử lý cần xuất phát từ nghiệp vụ:

1. Kiểm tra dữ liệu đầu vào có thiếu nhân viên, kỹ năng hoặc lịch nghỉ không.
2. Xác định nhóm ràng buộc nào đang xung đột. Một số solver có thể cung cấp unsatisfiable core hoặc công cụ giải thích xung đột; đây thường là tập con ràng buộc đã đủ để chứng minh vô nghiệm, không nhất thiết là tập xung đột duy nhất.
3. Xem có thể thêm nguồn lực, đổi thời gian hoặc sửa dữ liệu không.
4. Chỉ khi nghiệp vụ cho phép, xác định rõ ràng điều kiện nào có thể được nới lỏng và mức phạt tương ứng.

Không nên tự động biến một hard constraint thành soft constraint chỉ để solver trả về được kết quả. Nếu một quy định bắt buộc phải được nới lỏng trong tình huống khẩn cấp, mô hình cần biểu diễn rõ ngoại lệ, quyền phê duyệt và dấu vết giải thích.

## 12. Relaxation: nới lỏng có kiểm soát

Trong một số bài toán, người dùng muốn biết cần nới điều kiện nào ít nhất để có nghiệm. Có thể xây dựng mô hình relaxation bằng biến vi phạm cho những điều kiện được phép nới, rồi tối thiểu hóa tổng mức vi phạm.

Ví dụ, nếu nhu cầu nhân sự có thể thiếu tối đa trong trường hợp khẩn cấp, có thể dùng:

```text
assigned_count[shift] + shortage[shift] = required_count[shift]
shortage[shift] >= 0
```

Sau đó tối thiểu hóa `shortage`. Mô hình này không còn yêu cầu đủ người bằng hard constraint tuyệt đối; thay vào đó, nó đo lượng thiếu hụt được cho phép theo chính sách. Nếu thiếu người vốn không được phép, không được dùng relaxation này.

Relaxation nên giữ lại thông tin về điều kiện đã bị nới, mức độ vi phạm, lý do và người phê duyệt nếu có. Một kết quả “tốt nhất trong số các phương án có vi phạm” vẫn cần được đánh dấu khác với nghiệm tuân thủ toàn bộ yêu cầu ban đầu.

## 13. Đánh đổi giữa nhiều mục tiêu cần gắn với quyết định thực tế

Các mục tiêu có thể xung đột:

- Giảm chi phí có thể làm tăng thời gian giao hàng.
- Cân bằng tải công việc có thể làm tăng số lần đổi ca.
- Giảm số chuyến đi có thể khiến một số khách hàng phải chờ lâu hơn.
- Tối đa hóa công suất sử dụng có thể giảm khoảng dự phòng cho sự cố.

Trước khi chọn cách tối ưu, cần xác định mục tiêu nào là:

- **Giới hạn chấp nhận:** giá trị không được vượt ngưỡng; có thể biểu diễn thành hard constraint nếu ngưỡng là bắt buộc.
- **Ưu tiên có thể bù trừ:** chấp nhận giảm một tiêu chí để cải thiện tiêu chí khác; weighted sum có thể phù hợp.
- **Ưu tiên tuyệt đối theo thứ bậc:** mục tiêu cấp cao luôn được tối ưu trước; lexicographic phù hợp.
- **Các lựa chọn ngang hàng cần người quyết định:** tạo biên Pareto hoặc tập nghiệm đại diện để so sánh.

Ví dụ, “giao hàng trong vòng 24 giờ” nếu là cam kết dịch vụ phải là ràng buộc cứng. “Giao càng sớm càng tốt” là mục tiêu mềm. “Chi phí thấp nhất, miễn vẫn giao trong 24 giờ” là tối ưu chi phí với giới hạn thời gian cứng. “Ưu tiên giao nhanh hơn mọi khoản tiết kiệm chi phí” là thứ bậc mục tiêu. Những câu có vẻ gần nhau này tạo ra mô hình toán học khác nhau.

## 14. Chọn cách tối ưu phù hợp

| Cách tiếp cận | Cách so sánh nghiệm | Phù hợp khi | Cần lưu ý |
|---|---|---|---|
| Feasibility | Chỉ cần thỏa mọi hard constraints | Bất kỳ phương án hợp lệ nào đều dùng được | Có thể có nhiều nghiệm khác nhau |
| Weighted sum | Tối thiểu hóa tổng phạt có trọng số | Các mục tiêu có thể bù trừ | Cần hiệu chỉnh và kiểm tra trọng số |
| Lexicographic | Tối ưu theo thứ bậc từ cao xuống thấp | Có ưu tiên tuyệt đối | Cần tối ưu chính xác từng tầng hoặc giữ cận đúng |
| Pareto | Giữ các nghiệm không bị trội | Cần nhìn thấy các đánh đổi | Có thể tạo ra nhiều nghiệm để người dùng chọn |
| Goal programming | Tối thiểu hóa độ lệch so với các mục tiêu đặt trước | Có các mức mục tiêu và độ lệch chấp nhận | Cần quy định độ lệch dương/âm và thứ bậc hoặc trọng số |

Không có một cách tối ưu luôn tốt nhất. Cách phù hợp phụ thuộc vào việc mục tiêu có thể bù trừ không, thứ bậc có tuyệt đối không, người dùng có cần xem nhiều phương án không và solver hỗ trợ loại objective nào.

## 15. Mức bảo đảm của kết quả solver

Khi chạy solver với giới hạn thời gian hoặc tài nguyên, cần phân biệt trạng thái kết quả:

- **Feasible:** đã tìm thấy ít nhất một nghiệm thỏa ràng buộc cứng.
- **Optimal:** đã tìm thấy nghiệm và chứng minh không có nghiệm tốt hơn theo mục tiêu đã khai báo.
- **Infeasible/Unsatisfiable:** đã chứng minh không có nghiệm thỏa mô hình.
- **Unknown/Timeout:** dừng trước khi chứng minh được tối ưu hoặc vô nghiệm; có thể đã tìm được nghiệm khả thi hoặc chưa.

Với bài toán tối ưu, solver có thể tìm được nghiệm tốt nhưng chưa chứng minh tối ưu. Ứng dụng cần báo cả giá trị nghiệm hiện tại và cận tối ưu nếu solver cung cấp. Khoảng cách giữa incumbent và bound (optimality gap) giúp đánh giá còn cách bao xa đến tối ưu.

Nếu có nhiều mục tiêu theo thứ bậc, cần biết mỗi tầng đã được chứng minh tối ưu chưa. Nếu tầng ưu tiên cao chưa tối ưu mà đã chuyển sang tối ưu tầng thấp hơn, kết quả không có bảo đảm lexicographic đầy đủ.

## 16. Kiểm thử hard constraints và soft objectives

Không nên chỉ kiểm tra tổng điểm cuối cùng. Cần kiểm tra độc lập tính hợp lệ và chất lượng:

| Loại kiểm thử | Cách xác nhận |
|---|---|
| Hard constraints | Mọi nghiệm được chấp nhận đều thỏa từng điều kiện bắt buộc |
| Soft penalties | Tính lại từng mức phạt từ nghiệm, không chỉ tin tổng objective |
| Weighted sum | Xác nhận đơn vị, trọng số và tổng điểm đúng như định nghĩa |
| Lexicographic | Kiểm tra mục tiêu cấp cao không bị hy sinh để cải thiện mục tiêu thấp hơn |
| Pareto | Không có nghiệm được giữ lại bị một nghiệm khác trội |
| Infeasibility | Tạo dữ liệu xung đột đã biết và xác nhận trạng thái vô nghiệm |
| Timeout | Phân biệt nghiệm khả thi đã có với trạng thái tối ưu chưa được chứng minh |
| Relaxation | Ghi rõ ràng buộc nào được nới và mức vi phạm thực tế |

Với mô hình nhỏ, có thể liệt kê mọi phép gán và tính objective bằng mã độc lập để đối chiếu. Với mô hình lớn, kiểm tra từng ràng buộc trên nghiệm, so sánh với các trường hợp nghiệp vụ đã biết và theo dõi trạng thái chứng minh của solver. Hãy thử cả trường hợp không có nghiệm, nhiều nghiệm tương đương và nhiều mục tiêu cùng đạt giá trị giống nhau.

## 17. Cách diễn đạt yêu cầu trước khi đưa vào solver

Trước khi mô hình hóa, hãy chuyển yêu cầu bằng ngôn ngữ tự nhiên thành các câu hỏi cụ thể:

1. Điều gì tuyệt đối không được vi phạm? Liệt kê thành hard constraints.
2. Điều gì chỉ là mong muốn? Xác định soft constraints và cách đo mức vi phạm.
3. Một ưu tiên có thể bị đánh đổi bằng nhiều ưu tiên khác không?
4. Nếu có thứ bậc, thứ tự ưu tiên nào là tuyệt đối?
5. Các mục tiêu dùng đơn vị nào, có cần chuẩn hóa không?
6. Người dùng cần một phương án duy nhất hay muốn xem các phương án Pareto?
7. Nếu không có nghiệm, điều kiện nào được phép nới lỏng và ai có quyền quyết định?
8. Khi hết thời gian, ứng dụng cần báo trạng thái feasible, optimal, infeasible hay unknown như thế nào?

Một mô hình tốt tách rõ tính hợp lệ khỏi mức độ mong muốn. Ràng buộc cứng xác định biên của những phương án được phép; ưu tiên mềm đo chất lượng bên trong biên đó; chiến lược tối ưu quy định cách so sánh các phương án. Khi ba lớp này được diễn đạt minh bạch, solver có thể tự chọn cách tìm kiếm và tối ưu mà vẫn giữ đúng các quy tắc nghiệp vụ, đồng thời người dùng hiểu được vì sao một phương án được chọn và nó đã đánh đổi điều gì.
