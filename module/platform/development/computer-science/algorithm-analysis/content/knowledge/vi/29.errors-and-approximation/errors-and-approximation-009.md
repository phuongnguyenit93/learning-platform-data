# Bảo đảm xấp xỉ khác với hiệu quả quan sát của một phương pháp kinh nghiệm (heuristic)

*Chương: Sai số và xấp xỉ*

Trong nhiều bài toán tối ưu tổ hợp, tìm nghiệm tối ưu chính xác có thể tốn quá nhiều thời gian khi đầu vào lớn. Ta thường dùng thuật toán xấp xỉ hoặc heuristic để tìm một nghiệm khả thi trong thời gian thực tế. Hai cách tiếp cận này có thể tạo ra kết quả trông giống nhau, nhưng loại bằng chứng về chất lượng nghiệm rất khác nhau.

Một **bảo đảm xấp xỉ** (approximation guarantee) là một mệnh đề toán học được chứng minh cho mọi instance thuộc phạm vi giả định. Ví dụ, với bài toán tối thiểu hóa, thuật toán có bảo đảm hệ số \(\rho\) nếu:

\[
\operatorname{cost}(A(I))
\le \rho\,\operatorname{OPT}(I)
\]

cho mọi instance hợp lệ \(I\), trong đó \(\operatorname{OPT}(I)\) là chi phí nghiệm tối ưu. Một bảo đảm có thể kèm hằng số cộng hoặc có dạng xác suất, nhưng phải nêu rõ lượng từ và giả định.

**Hiệu quả quan sát** (observed performance) mô tả kết quả thực nghiệm trên một tập instance, bộ dữ liệu, cấu hình và môi trường cụ thể. Chẳng hạn, một heuristic cho nghiệm trung bình chỉ cao hơn optimum 1,5% trên 500 bộ dữ liệu đã thử. Đây là bằng chứng thực nghiệm hữu ích, nhưng tự nó không chứng minh rằng mọi instance tương lai đều có gap không quá 1,5%.

Hai khái niệm không loại trừ nhau. Một heuristic vẫn có thể có bảo đảm lý thuyết nếu được chứng minh; một thuật toán xấp xỉ có bảo đảm cũng cần benchmark để biết nó chạy nhanh đến đâu và thường đạt chất lượng tốt hơn cận lý thuyết bao nhiêu. Cần tách rõ điều gì được chứng minh và điều gì chỉ được quan sát.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Phân biệt bảo đảm xấp xỉ với hiệu quả quan sát giúp báo cáo trung thực cả giới hạn lý thuyết lẫn chất lượng thực tế của thuật toán.

## 1. Bài toán tối ưu và nghiệm tối ưu

Một bài toán tối ưu gồm:

- Tập instance \(I\) hợp lệ.
- Tập nghiệm khả thi \(F(I)\) cho mỗi instance.
- Hàm mục tiêu \(c(I,S)\) hoặc \(v(I,S)\) để đánh giá nghiệm.
- Mục tiêu tối thiểu hóa hoặc tối đa hóa hàm đó.

Với bài toán tối thiểu hóa:

\[
\operatorname{OPT}(I)
=\min_{S\in F(I)}c(I,S).
\]

Với bài toán tối đa hóa:

\[
\operatorname{OPT}(I)
=\max_{S\in F(I)}v(I,S).
\]

Thuật toán xấp xỉ phải trả về một nghiệm khả thi. Một kết quả có giá trị mục tiêu tốt nhưng vi phạm ràng buộc không phải là một nghiệm xấp xỉ hợp lệ, trừ khi bài toán cho phép vi phạm ràng buộc và bảo đảm đó được định nghĩa rõ.

## 2. Bảo đảm xấp xỉ cho bài toán tối thiểu hóa

Với bài toán tối thiểu hóa, nghiệm khả thi \(A(I)\) có chi phí không nhỏ hơn optimum:

\[
c(I,A(I))\ge\operatorname{OPT}(I).
\]

Thuật toán \(A\) là \(\rho\)-approximation nếu:

\[
\boxed{
c(I,A(I))\le\rho\,\operatorname{OPT}(I)
}
\]

cho mọi instance hợp lệ \(I\), với \(\rho\ge1\).

Ví dụ, bảo đảm 2-approximation nói rằng thuật toán không bao giờ trả nghiệm có chi phí lớn hơn hai lần optimum. Nó không nói rằng thuật toán luôn trả nghiệm đúng gấp đôi optimum; trên nhiều instance, nghiệm thực tế có thể tốt hơn nhiều.

Nếu thuật toán có bảo đảm cộng:

\[
c(I,A(I))
\le\rho\,\operatorname{OPT}(I)+\beta,
\]

thì phải công bố cả \(\rho\), \(\beta\) và miền instance áp dụng.

## 3. Bảo đảm xấp xỉ cho bài toán tối đa hóa

Với bài toán tối đa hóa, nghiệm khả thi có giá trị không vượt optimum:

\[
v(I,A(I))\le\operatorname{OPT}(I).
\]

Một quy ước phổ biến gọi \(A\) là \(\rho\)-approximation nếu:

\[
\boxed{
v(I,A(I))\ge
\frac{\operatorname{OPT}(I)}{\rho}
}
\]

với \(\rho\ge1\).

Một cách viết khác là \(\alpha\)-approximation, \(0<\alpha\le1\):

\[
v(I,A(I))\ge\alpha\,\operatorname{OPT}(I).
\]

Hai quy ước liên hệ bởi \(\alpha=1/\rho\). Khi đọc tài liệu, cần kiểm tra tác giả dùng hệ số lớn hơn 1 hay tỷ lệ nhỏ hơn 1.

Với bài toán tối đa hóa, bảo đảm 0,9-approximation theo quy ước \(\alpha\) nghĩa là giá trị nghiệm đạt ít nhất 90% optimum. Theo quy ước \(\rho\), đó là \(\rho=1/0,9\approx1,111\).

## 4. Approximation ratio trên một instance

Với bài toán tối thiểu hóa và \(\operatorname{OPT}(I)>0\), tỷ số trên instance:

\[
R_A(I)=
\frac{c(I,A(I))}{\operatorname{OPT}(I)}.
\]

Với bài toán tối đa hóa:

\[
R_A(I)=
\frac{\operatorname{OPT}(I)}{v(I,A(I))}
\]

nếu giá trị nghiệm dương.

Đây là tỷ số instance-specific. Một bảo đảm worst-case \(\rho\) yêu cầu:

\[
\sup_{I\in\mathcal I}R_A(I)\le\rho
\]

trên toàn bộ lớp instance \(\mathcal I\) được xét.

Trong benchmark, ta chỉ tính được \(R_A(I)\) trên những instance đã chạy và có giá trị OPT hoặc một tham chiếu đủ tin cậy. Trung bình các tỷ số trên benchmark không tự động bằng supremum trên mọi instance.

## 5. Bảo đảm lý thuyết và hiệu quả quan sát

| Khía cạnh | Bảo đảm xấp xỉ | Hiệu quả quan sát |
|---|---|---|
| Phạm vi | Mọi instance trong lớp giả định | Các instance đã thử |
| Cơ sở | Chứng minh toán học | Đo thực nghiệm |
| Kết luận | Cận chất lượng được bảo đảm | Chất lượng trên bộ thử |
| Phụ thuộc dữ liệu thử | Không, ngoài giả định lớp đầu vào | Có |
| Phụ thuộc môi trường chạy | Không nhất thiết đối với ratio lý thuyết | Có thể có |
| Rủi ro instance xấu chưa thấy | Được kiểm soát bởi chứng minh | Vẫn tồn tại |
| Ví dụ phát biểu | “Chi phí không quá \(2\operatorname{OPT}\) với mọi \(I\)” | “Gap trung bình là 1,5% trên benchmark X” |

Hai loại bằng chứng trả lời hai câu hỏi khác nhau. Bảo đảm lý thuyết nói điều gì không thể tệ hơn trong phạm vi mô hình. Thực nghiệm nói thuật toán thường hoạt động ra sao trên dữ liệu và phần cứng cụ thể.

## 6. Heuristic là gì?

Heuristic là chiến lược tìm nghiệm được thiết kế để có kết quả hữu ích trong thời gian hoặc tài nguyên thực tế. Nó thường ưu tiên tốc độ, tính đơn giản, khả năng mở rộng hoặc chất lượng thực nghiệm.

Các ví dụ:

- Greedy: chọn bước có vẻ tốt nhất tại thời điểm hiện tại.
- Local search: bắt đầu từ một nghiệm rồi cải thiện qua các lân cận.
- Simulated annealing: đôi khi chấp nhận bước đi làm mục tiêu xấu hơn để thoát cực trị cục bộ.
- Genetic algorithm: duy trì quần thể nghiệm và tạo thế hệ mới bằng lai ghép/đột biến.
- Tabu search: dùng bộ nhớ ngắn hạn để tránh lặp các trạng thái.
- Rule-based construction: xây nghiệm theo các quy tắc kinh nghiệm của miền ứng dụng.

Một heuristic có thể rất hiệu quả trên dữ liệu thực tế nhưng không có bảo đảm worst-case. Một số heuristic cũng có phân tích lý thuyết; tên gọi “heuristic” không tự động có nghĩa là không có chứng minh.

Điểm cần báo cáo là thuộc tính đã được chứng minh cho đúng phiên bản thuật toán, không phải nhãn gọi của phương pháp.

## 7. Một ví dụ heuristic có hiệu quả quan sát tốt nhưng không có bảo đảm đã biết

Giả sử một heuristic local search giải bài toán lập lịch:

1. Tạo lịch ban đầu bằng quy tắc greedy.
2. Chuyển một công việc từ máy này sang máy khác nếu makespan giảm.
3. Hoán đổi hai công việc nếu lịch mới tốt hơn.
4. Dừng khi không còn bước cải thiện trong lân cận đã định.

Trên 1.000 instance thử nghiệm, heuristic có makespan trung bình chỉ cao hơn optimum 3% trên các instance nhỏ mà OPT được tính chính xác. Kết quả này cho thấy heuristic có chất lượng quan sát tốt trên tập thử.

Tuy nhiên, local optimum có thể khác global optimum. Một instance khác có thể khiến thuật toán dừng ở lịch rất kém. Nếu chưa có chứng minh cho mọi instance, không được viết:

“Heuristic luôn đạt nghiệm trong vòng 3% optimum.”

Cách phát biểu đúng hơn:

“Trên 1.000 instance thuộc bộ dữ liệu X, với cấu hình Y, gap trung bình so với optimum đã tính chính xác là 3%; giá trị lớn nhất quan sát được là 11%. Chưa có bảo đảm worst-case tương ứng.”

## 8. Ví dụ có bảo đảm: 2-approximation cho Vertex Cover

Trong đồ thị vô hướng \(G=(V,E)\), vertex cover là tập đỉnh \(C\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\). Mục tiêu là tìm vertex cover nhỏ nhất.

Một thuật toán đơn giản:

~~~text
two_approx_vertex_cover(G):
    C = empty set
    E_remaining = E

    while E_remaining is not empty:
        choose any edge (u, v) in E_remaining
        add u and v to C
        remove every edge incident to u or v

    return C
~~~

Thuật toán luôn trả về một vertex cover vì khi kết thúc, không còn cạnh nào chưa được phủ.

Để chứng minh tỷ lệ 2, lưu các cạnh được chọn:

\[
M=\{e_1,e_2,\ldots,e_k\}.
\]

Do sau khi chọn một cạnh, ta xóa mọi cạnh kề với hai đầu mút của nó, các cạnh trong \(M\) đôi một không chung đỉnh. Vì vậy \(M\) là một matching.

Mọi vertex cover phải chọn ít nhất một đầu mút của mỗi cạnh trong matching:

\[
\operatorname{OPT}(G)\ge k.
\]

Thuật toán thêm hai đầu mút cho mỗi cạnh được chọn, nên:

\[
|C|=2k\le2\operatorname{OPT}(G).
\]

Do đó:

\[
\boxed{|C|\le2\operatorname{OPT}(G).}
\]

Đây là bảo đảm toán học cho mọi đồ thị đầu vào, không phải kết luận rút ra từ một benchmark. Thuật toán cũng có thể trả nghiệm tối ưu trên nhiều đồ thị cụ thể; cận 2 chỉ mô tả worst-case đã được chứng minh.

## 9. Hiệu quả thực nghiệm của thuật toán có bảo đảm

Giả sử thuật toán Vertex Cover ở trên có bảo đảm 2. Trên một bộ benchmark, nó có thể đạt:

- Gap trung bình 4%.
- Gap lớn nhất quan sát 18%.
- Không instance nào trong bộ thử vượt 2 lần OPT.

Ba phát biểu cần được hiểu riêng:

1. Bảo đảm lý thuyết 2 áp dụng cho mọi đồ thị hợp lệ theo chứng minh.
2. Gap trung bình 4% là thống kê trên benchmark.
3. Gap lớn nhất 18% chỉ là cực đại quan sát trên các instance đã thử.

Benchmark không chứng minh cận 2; chứng minh matching đã làm việc đó. Benchmark cho biết cận 2 thường lỏng đến mức nào trên dữ liệu đang quan tâm.

## 10. Khi không biết OPT chính xác

Với instance lớn, tính OPT có thể khó hoặc không khả thi. Khi đó, không thể trực tiếp đo approximation ratio chính xác. Có một số lựa chọn:

- Dùng solver chính xác trên instance nhỏ hoặc vừa để tạo tập tham chiếu.
- Dùng cận dưới \(L(I)\le\operatorname{OPT}(I)\).
- Dùng cận trên \(U(I)\ge\operatorname{OPT}(I)\) từ một nghiệm khả thi.
- Dùng relaxation như LP hoặc SDP để tạo bound, nếu tính đúng quan hệ giữa relaxation và OPT.
- Báo gap so với nghiệm tốt nhất đã biết, thay vì gọi đó là gap so với OPT.

Với bài toán tối thiểu hóa, nếu có nghiệm khả thi có chi phí \(C\) và cận dưới \(L>0\), thì:

\[
L\le\operatorname{OPT}\le C.
\]

Do đó:

\[
\frac{C}{\operatorname{OPT}}\le\frac CL.
\]

Tỷ số \(C/L\) là một cận trên có thể kiểm chứng cho ratio của nghiệm so với OPT. Nó có thể lỏng nếu \(L\) thấp hơn OPT nhiều.

Nếu chỉ biết nghiệm tốt nhất từng tìm được, không có cận dưới hợp lệ cho OPT, thì gap thực sự vẫn chưa biết.

## 11. Gap thực nghiệm và cách báo cáo

Với bài toán tối thiểu hóa, nếu biết OPT:

\[
\operatorname{gap}(I)
=\frac{C_A(I)-\operatorname{OPT}(I)}
{\operatorname{OPT}(I)}.
\]

Đổi sang phần trăm bằng cách nhân 100%.

Với bài toán tối đa hóa:

\[
\operatorname{gap}(I)
=\frac{\operatorname{OPT}(I)-V_A(I)}
{\operatorname{OPT}(I)}.
\]

Các công thức giả định OPT dương. Nếu OPT bằng 0, phải dùng thước đo khác hoặc báo riêng trường hợp đó.

Khi OPT không biết, nên dùng thuật ngữ chính xác:

- Gap so với optimum đã chứng minh.
- Gap so với nghiệm tốt nhất đã biết.
- Khoảng cách đến cận dưới.
- Optimality gap được solver báo cáo.

Không gọi khoảng cách đến nghiệm tốt nhất đã biết là “optimality gap chính xác” nếu chưa chứng minh nghiệm đó tối ưu.

## 12. Cận dưới và cận trên giúp đánh giá chất lượng nghiệm

Trong bài toán tối thiểu hóa, giả sử ta có:

\[
L\le\operatorname{OPT}\le U,
\]

trong đó \(L\) là cận dưới hợp lệ và \(U\) là chi phí một nghiệm khả thi.

Nếu thuật toán mới trả chi phí \(C_A\), ta biết:

\[
\operatorname{OPT}\le C_A
\]

nếu \(C_A\) là nghiệm khả thi. Tỷ lệ của nó được chặn:

\[
\frac{C_A}{\operatorname{OPT}}
\le\frac{C_A}{L}.
\]

Nếu \(C_A=U\) và \(L\) gần \(U\), ta có bằng chứng nghiệm gần tối ưu. Nếu khoảng \([L,U]\) rộng, dữ liệu hiện có chưa đủ để kết luận gap nhỏ.

Một solver branch-and-bound thường duy trì cận trên từ nghiệm khả thi và cận dưới từ relaxation hoặc trạng thái tìm kiếm. Khoảng cách giữa hai cận cho biết mức chắc chắn về tối ưu.

## 13. Đo lường trên benchmark

Một báo cáo thực nghiệm tốt cần xác định:

- Bộ dữ liệu và nguồn tạo instance.
- Kích thước, cấu trúc và phân phối đầu vào.
- Số instance và cách chọn mẫu.
- Phiên bản thuật toán, tham số và seed.
- Phần cứng, hệ điều hành và giới hạn tài nguyên.
- Thời gian chạy, bộ nhớ và tiêu chí dừng.
- Cách tính OPT hoặc bound tham chiếu.
- Cách tính gap và cách tổng hợp thống kê.

Không nên chỉ chọn các instance mà heuristic hoạt động tốt. Cần nêu rõ tập thử đại diện cho miền ứng dụng nào và những loại instance nào chưa được bao phủ.

## 14. Trung bình không thay thế phân phối

Giả sử 100 instance có gap:

- 99 instance có gap 1%.
- 1 instance có gap 100%.

Gap trung bình số học:

\[
\frac{99\cdot1\%+100\%}{100}
=1{,}99\%.
\]

Con số trung bình dưới 2% có thể che khuất một trường hợp rất kém. Vì vậy nên báo thêm:

- Median.
- Phân vị 90%, 95% hoặc 99%.
- Gap lớn nhất quan sát.
- Độ lệch chuẩn hoặc khoảng tin cậy khi phù hợp.
- Số instance vượt ngưỡng chất lượng.

Nếu các instance có kích thước rất khác nhau, cần nói rõ đang lấy trung bình theo instance hay trọng số theo kích thước/chi phí. Hai cách tổng hợp có thể cho kết luận khác nhau.

## 15. Thời gian chạy và chất lượng nghiệm là hai trục riêng

Một heuristic có thể:

- Rất nhanh nhưng trả nghiệm kém.
- Chậm hơn nhưng trả nghiệm tốt hơn.
- Có thời gian ổn định và chất lượng ổn định.
- Nhanh trên instance nhỏ nhưng tăng thời gian mạnh khi kích thước lớn.

Nên báo cả:

| Nhóm chỉ số | Ví dụ |
|---|---|
| Chất lượng nghiệm | Objective, ratio, gap, feasibility |
| Thời gian | CPU time, wall-clock, time-to-best |
| Bộ nhớ | Peak RAM, số trạng thái, dung lượng cache |
| Độ ổn định | Độ biến thiên giữa seed hoặc lần chạy |
| Khả năng mở rộng | Thay đổi theo \(n\), mật độ, số ràng buộc |
| Độ tin cậy | Bound, certificate, tỷ lệ instance không giải được |

Một thuật toán có guarantee tốt nhưng chạy quá chậm có thể không phù hợp vận hành. Một heuristic rất nhanh nhưng có rủi ro nghiệm xấu có thể cần cơ chế fallback hoặc giới hạn sử dụng.

## 16. Baseline và đối chứng

Kết quả heuristic chỉ có ý nghĩa khi có baseline phù hợp. Các baseline có thể gồm:

- Thuật toán chính xác trên instance nhỏ.
- Thuật toán xấp xỉ có guarantee đã biết.
- Greedy đơn giản.
- Heuristic phổ biến trong lĩnh vực.
- Nghiệm tốt nhất đã biết hoặc kết quả từ solver chuẩn.
- Lower bound hoặc upper bound có thể kiểm chứng.

So sánh phải dùng cùng:

- Tập instance.
- Điều kiện dừng hoặc ngân sách thời gian.
- Phần cứng và giới hạn bộ nhớ.
- Quy tắc đánh giá nghiệm.
- Mức tiền xử lý và chi phí xây dựng dữ liệu.

Nếu một thuật toán được chạy 10 phút còn thuật toán khác chỉ 1 giây, cần nêu rõ ngân sách; so sánh chất lượng mà bỏ qua thời gian có thể gây hiểu lầm.

## 17. Heuristic có thể có bảo đảm

“Heuristic” mô tả cách xây dựng hoặc định hướng tìm kiếm, còn “approximation guarantee” mô tả một thuộc tính đã chứng minh. Vì vậy, một phương pháp có thể đồng thời là heuristic và có guarantee.

Ví dụ, greedy set cover chọn ở mỗi bước tập con phủ được nhiều phần tử chưa phủ nhất trên mỗi đơn vị chi phí. Với bài toán set cover có \(d\) phần tử trong vũ trụ, thuật toán greedy có bảo đảm logarithmic, thường được phát biểu không quá \(H_d\), trong đó:

\[
H_d=1+\frac12+\cdots+\frac1d
=O(\log d).
\]

Greedy là một quy tắc tham lam mang tính heuristic về cách chọn bước cục bộ, nhưng phân tích toán học vẫn chứng minh được guarantee cho bài toán và biến thể cụ thể.

Ngược lại, một local search hoặc genetic algorithm được gọi là heuristic không tự động có guarantee. Muốn tuyên bố cận, phải chứng minh nó cho đúng không gian nghiệm, quy tắc chuyển trạng thái, điều kiện dừng và hàm mục tiêu.

## 18. Bảo đảm xác suất và kết quả thực nghiệm

Một thuật toán ngẫu nhiên có thể có bảo đảm theo kỳ vọng:

\[
\mathbb E[C_A(I)]
\le\rho\,\operatorname{OPT}(I).
\]

Hoặc bảo đảm với xác suất cao:

\[
\Pr\left[
C_A(I)\le\rho\,\operatorname{OPT}(I)
\right]\ge1-\delta.
\]

Đây là bảo đảm lý thuyết nếu được chứng minh cho mọi instance \(I\) và nêu rõ xác suất lấy theo ngẫu nhiên nội bộ của thuật toán.

Trong benchmark, chạy cùng một instance với nhiều seed cho phân phối kết quả thực nghiệm. Trung bình qua 30 seed là thống kê quan sát, không tự động chứng minh bất đẳng thức kỳ vọng trên mọi instance.

Phải phân biệt:

- Kỳ vọng được chứng minh bằng toán học.
- Khoảng tin cậy ước lượng từ mẫu chạy.
- Phân vị quan sát trong benchmark.
- Bảo đảm xác suất với \(\delta\) cụ thể.

## 19. Tác động của điều kiện dừng

Heuristic thường có điều kiện dừng theo:

- Giới hạn thời gian.
- Số vòng lặp.
- Số lần không cải thiện.
- Ngân sách số lần đánh giá hàm mục tiêu.
- Ngưỡng thay đổi objective.

Điều kiện dừng ảnh hưởng chất lượng nghiệm quan sát. Nếu so sánh hai heuristic, cần chuẩn hóa ngân sách hoặc báo rõ ngân sách khác nhau.

Một thuật toán có thể có guarantee chỉ khi chạy đến khi kết thúc một pha nhất định; cắt ngang sớm có thể làm mất bảo đảm. Nếu có anytime guarantee, phải chứng minh cận vẫn đúng ở mọi thời điểm dừng được phép.

## 20. Tái lập kết quả thực nghiệm

Để người khác có thể lặp lại benchmark:

1. Công bố mã nguồn hoặc mô tả phiên bản chính xác.
2. Lưu cấu hình và tham số.
3. Ghi random seed nếu thuật toán có ngẫu nhiên.
4. Lưu danh sách instance và checksum dữ liệu khi phù hợp.
5. Ghi môi trường phần cứng/phần mềm.
6. Ghi tiêu chí dừng và timeout.
7. Lưu nghiệm, objective và log thời gian.
8. Lưu cách tính OPT, bound và gap.

Nếu không thể chia sẻ dữ liệu, cần mô tả quy trình tạo dữ liệu và đặc điểm thống kê đủ để đánh giá giới hạn của kết luận.

## 21. Phân biệt các loại phát biểu

| Phát biểu | Loại bằng chứng cần có |
|---|---|
| “Luôn trả nghiệm có chi phí không quá \(2\operatorname{OPT}\)” | Chứng minh worst-case |
| “Trung bình gap là 1,5% trên bộ X” | Benchmark và cách tính thống kê |
| “Gap lớn nhất quan sát là 8%” | Kết quả đầy đủ trên tập thử đã nêu |
| “Có xác suất ít nhất 0,99 đạt ratio 1,2” | Chứng minh xác suất hoặc thí nghiệm có thiết kế phù hợp; cần phân biệt hai loại |
| “Nghiệm hiện tại cách optimum không quá 3%” | Bound hợp lệ cho OPT hoặc certificate |
| “Heuristic thường tốt trên dữ liệu thực tế” | Dữ liệu thực tế đủ đại diện, baseline và thống kê |

Một câu mô tả chính xác nên chỉ ra phạm vi instance, loại bảo đảm, giả định và nguồn bằng chứng.

## 22. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Gọi gap benchmark là approximation guarantee | Benchmark không bao phủ mọi instance | Gọi là hiệu quả quan sát và nêu tập thử |
| Cho rằng heuristic không thể có guarantee | Heuristic có thể có phân tích lý thuyết | Xét chứng minh của phiên bản cụ thể |
| Gọi nghiệm tốt nhất đã biết là OPT | Có thể còn nghiệm tốt hơn | Ghi “best-known” nếu chưa có chứng minh |
| Dùng trung bình để che instance xấu | Mean không mô tả tail hoặc worst-case | Báo median, phân vị và max |
| So sánh hai thuật toán với ngân sách khác nhau mà không nêu | Chất lượng phụ thuộc thời gian tìm kiếm | Chuẩn hóa hoặc công bố ngân sách |
| Không kiểm tra tính khả thi | Objective tốt nhưng vi phạm ràng buộc không phải nghiệm hợp lệ | Xác minh feasibility trước khi tính gap |
| Nhầm \(\rho\) với \(\alpha\) | Quy ước min/max có thể đảo chiều | Viết bất đẳng thức đầy đủ |
| Dùng ratio khi OPT bằng 0 | Phép chia không xác định | Dùng additive bound hoặc xử lý riêng |
| Gọi khoảng cách đến lower bound là gap chính xác | Lower bound có thể lỏng | Ghi bound-based certificate |
| Chuyển guarantee của một biến thể sang biến thể khác | Thay đổi bước chọn hoặc điều kiện dừng có thể phá chứng minh | Chứng minh đúng thuật toán đã triển khai |
| Báo kết quả ngẫu nhiên từ một seed | Không phản ánh biến thiên | Chạy nhiều seed và báo thống kê |
| Không ghi dữ liệu và môi trường | Kết quả không thể đánh giá hoặc tái lập | Công bố benchmark protocol |

## 23. Quy trình đánh giá một thuật toán xấp xỉ hoặc heuristic

1. **Định nghĩa bài toán.** Nêu mục tiêu min/max, ràng buộc và miền instance.
2. **Xác định thuật toán.** Mô tả chính xác phiên bản, tham số và điều kiện dừng.
3. **Kiểm tra tính khả thi.** Đảm bảo nghiệm trả về thỏa mọi ràng buộc.
4. **Tìm guarantee lý thuyết.** Ghi ratio, additive term, xác suất và giả định.
5. **Kiểm tra phạm vi chứng minh.** Đảm bảo phiên bản triển khai nằm trong phạm vi đó.
6. **Xác định OPT hoặc bounds.** Dùng solver chính xác, lower bound, upper bound hoặc nghiệm tốt nhất đã biết; gọi đúng tên.
7. **Thiết kế benchmark.** Chọn instance đại diện và instance khó, nêu nguồn dữ liệu.
8. **Chọn baseline.** Bao gồm thuật toán chính xác/xấp xỉ/heuristic phù hợp.
9. **Đo chất lượng.** Objective, gap, feasibility và phân phối kết quả.
10. **Đo tài nguyên.** Thời gian, bộ nhớ, số lần đánh giá và khả năng mở rộng.
11. **Đánh giá biến thiên.** Nhiều seed, phân vị và khoảng tin cậy nếu có ngẫu nhiên.
12. **Viết kết luận đúng phạm vi.** Tách bảo đảm được chứng minh khỏi hiệu quả quan sát.

## 24. Bài tập tự kiểm tra

### Bài 1

Một thuật toán tối thiểu hóa luôn trả nghiệm có chi phí không quá \(3\operatorname{OPT}(I)\) với mọi instance hợp lệ. Đây là loại kết quả gì?

**Đáp án:** Bảo đảm xấp xỉ worst-case 3-approximation.

### Bài 2

Một heuristic có gap trung bình 2% trên 200 instance. Có thể kết luận nó là 1,02-approximation không?

**Đáp án:** Không. Đây chỉ là hiệu quả quan sát trên 200 instance; chưa có chứng minh cho mọi instance.

### Bài 3

Vì sao thuật toán Vertex Cover chọn hai đầu mút của mỗi cạnh trong matching là 2-approximation?

**Đáp án:** Các cạnh đã chọn đôi một không chung đỉnh, nên OPT phải chọn ít nhất một đầu mút cho mỗi cạnh. Thuật toán chọn hai đầu mút mỗi cạnh, do đó kích thước nghiệm không quá \(2\operatorname{OPT}\).

### Bài 4

Nếu không biết OPT nhưng có lower bound \(L>0\) và nghiệm khả thi có chi phí \(C\), có thể kết luận gì?

**Đáp án:** Vì \(L\le\operatorname{OPT}\), ta có \(C/\operatorname{OPT}\le C/L\). Đây là cận trên cho ratio, có thể lỏng.

### Bài 5

Một heuristic có guarantee 2 nhưng benchmark cho gap lớn nhất 10%. Hai kết quả có mâu thuẫn không?

**Đáp án:** Không. Guarantee 2 là cận worst-case; benchmark cho thấy trên tập thử, nghiệm thực tế tốt hơn cận nhiều.

### Bài 6

Một thuật toán được gọi là heuristic có thể đồng thời là approximation algorithm không?

**Đáp án:** Có. Heuristic mô tả cách tìm kiếm; approximation guarantee là thuộc tính được chứng minh. Một heuristic có thể có cả hai.

### Bài 7

Khi thuật toán ngẫu nhiên đạt ratio 1,2 với xác suất ít nhất 0,99 theo chứng minh, cần nêu thêm thông tin nào?

**Đáp án:** Nêu rõ xác suất theo ngẫu nhiên nội bộ nào, lượng từ trên mọi instance hay phân phối instance, điều kiện chạy và mô hình đối thủ/đầu vào.

## 25. Kết luận

Bảo đảm xấp xỉ và hiệu quả quan sát là hai loại bằng chứng khác nhau. Bảo đảm xấp xỉ là một mệnh đề được chứng minh cho mọi instance trong lớp giả định, chẳng hạn chi phí nghiệm tối thiểu hóa không vượt quá \(\rho\) lần optimum. Hiệu quả quan sát là thống kê trên các instance, seed, ngân sách và môi trường đã thử; nó không tự động mở rộng thành một bảo đảm worst-case.

Heuristic là cách tìm nghiệm thực dụng và có thể có hoặc không có guarantee. Thuật toán Vertex Cover 2-approx minh họa một chứng minh dựa trên matching; benchmark sau đó cho biết cận lý thuyết lỏng đến mức nào trong thực tế. Khi OPT không biết, cần dùng lower bound, upper bound hoặc nghiệm tốt nhất đã biết và gọi đúng loại gap. Một báo cáo đáng tin cậy phải tách chứng minh, benchmark, thời gian, bộ nhớ, feasibility và biến thiên kết quả, đồng thời nêu rõ phạm vi instance cùng giả định. Nhờ đó, người đọc có thể phân biệt điều thuật toán bảo đảm với điều nó đã thể hiện trên dữ liệu quan sát.
