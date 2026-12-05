# Bài toán quyết định, tìm kiếm, tối ưu và đếm

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt bốn dạng bài toán trên cùng một cấu trúc tổ hợp: quyết định, tìm kiếm, tối ưu và đếm.
- Biểu diễn nghiệm bằng quan hệ kiểm chứng \(R(x,y)\) giữa đầu vào và chứng chỉ.
- Giải thích vai trò của chứng chỉ và bộ kiểm tra thời gian đa thức trong lớp NP.
- Chuyển một số bài toán tìm kiếm thành chuỗi truy vấn quyết định để khôi phục nghiệm.
- Chuyển bài toán tối ưu sang bài toán quyết định bằng ngưỡng và tìm giá trị tối ưu bằng tìm kiếm nhị phân.
- Hiểu vì sao bài toán đếm thường khó hơn bài toán quyết định tương ứng.
- Phân biệt P, NP, co-NP, FNP, FP và #P ở mức khái niệm.
- Đọc đúng hướng của phép quy dẫn đa thức và sử dụng nó trong chứng minh độ khó.
- Nhận diện các loại quy dẫn dùng cho quyết định, tìm kiếm, tối ưu và đếm.
- Phân tích các phiên bản của SAT, TSP và Knapsack để thấy quan hệ giữa bốn dạng bài toán.

## 1. Cùng một cấu trúc, bốn câu hỏi khác nhau

Nhiều bài toán thuật toán bắt đầu từ cùng một đối tượng: một đồ thị, một tập vật phẩm, một công thức logic hoặc một tập công việc. Ta có thể đặt những câu hỏi khác nhau về đối tượng đó.

Ví dụ, với đồ thị \(G\), ta có thể hỏi:

1. **Quyết định:** Có tồn tại chu trình Hamilton trong \(G\) không?
2. **Tìm kiếm:** Hãy tìm một chu trình Hamilton nếu có.
3. **Tối ưu:** Hãy tìm chu trình có tổng trọng số nhỏ nhất.
4. **Đếm:** Có bao nhiêu chu trình Hamilton khác nhau?

Các câu hỏi có vẻ gần nhau nhưng yêu cầu đầu ra khác nhau. Vì thế, chúng có thể có độ khó tính toán khác nhau và cần mô hình độ phức tạp khác nhau.

Bốn dạng thường gặp:

| Dạng bài toán | Câu hỏi | Đầu ra |
|---|---|---|
| Quyết định (decision) | Có tồn tại nghiệm thỏa điều kiện không? | YES hoặc NO |
| Tìm kiếm (search) | Hãy đưa ra một nghiệm thỏa điều kiện | Một nghiệm hoặc thông báo không tồn tại |
| Tối ưu (optimization) | Nghiệm tốt nhất theo hàm mục tiêu là gì? | Một nghiệm tối ưu hoặc giá trị tối ưu |
| Đếm (counting) | Có bao nhiêu nghiệm thỏa điều kiện? | Một số nguyên |

Không nên coi bốn dạng này là bốn thuật toán khác nhau cho cùng một đầu ra. Chúng là bốn cách phát biểu nhiệm vụ tính toán.

## 2. Mô hình nghiệm và bộ kiểm tra

Gọi \(x\) là đầu vào. Một nghiệm ứng viên được biểu diễn bởi chuỗi \(y\). Ta dùng quan hệ:

\[
R(x,y)
\]

để chỉ rằng \(y\) là một chứng chỉ hợp lệ cho đầu vào \(x\).

Một quan hệ kiểm chứng phù hợp thường có hai tính chất:

- Độ dài của \(y\) bị chặn bởi một đa thức theo kích thước đầu vào.
- Có thể kiểm tra \(R(x,y)\) trong thời gian đa thức.

Ví dụ với chu trình Hamilton:

- \(x\) là đồ thị \(G=(V,E)\).
- \(y\) là danh sách các đỉnh theo thứ tự đi qua.
- Bộ kiểm tra xác nhận mỗi đỉnh xuất hiện đúng một lần và hai đỉnh liên tiếp có cạnh nối, kể cả cạnh đóng chu trình.

Bộ kiểm tra không cần tự tìm chu trình. Nó chỉ xác minh một chu trình đã được cung cấp.

Đây là khác biệt quan trọng giữa việc tìm nghiệm và việc kiểm tra nghiệm. Một nghiệm có thể dễ kiểm tra dù việc tự tìm ra nó rất khó.

## 3. Bài toán quyết định

Bài toán quyết định chỉ cần trả lời một câu hỏi có/không.

Với quan hệ \(R\), ngôn ngữ tương ứng là:

\[
L_R=\{x\mid \exists y,\ R(x,y)\}.
\]

Nói cách khác, \(x\) thuộc \(L_R\) nếu tồn tại ít nhất một chứng chỉ hợp lệ.

Ví dụ:

- SAT: công thức Boolean có thỏa được không?
- Hamilton Cycle: đồ thị có chu trình Hamilton không?
- TSP-Decision: có tour nào có tổng chi phí không vượt quá \(B\) không?
- Knapsack-Decision: có tập vật phẩm nào có trọng lượng không vượt \(W\) và lợi nhuận ít nhất \(P\) không?

Đầu ra của thuật toán quyết định chỉ là YES hoặc NO. Thuật toán không bắt buộc xuất nghiệm cụ thể.

Bài toán quyết định đặc biệt hữu ích trong lý thuyết độ phức tạp vì có thể mô tả tập đầu vào bằng ngôn ngữ hình thức và phân loại bằng các lớp như P, NP và co-NP.

## 4. Bài toán tìm kiếm

Bài toán tìm kiếm yêu cầu tìm một chứng chỉ \(y\) sao cho:

\[
R(x,y)=\text{true}.
\]

Nếu không tồn tại chứng chỉ, thuật toán phải báo rằng không có nghiệm.

Ví dụ:

- SAT-Search: tìm một phép gán biến làm công thức đúng.
- Hamilton-Search: xuất một chu trình Hamilton.
- TSP-Search: xuất một tour thỏa ngưỡng chi phí.
- Knapsack-Search: xuất một tập vật phẩm thỏa trọng lượng và lợi nhuận yêu cầu.

Đầu ra của bài toán tìm kiếm chứa nhiều thông tin hơn YES/NO. Bộ kiểm tra vẫn có thể xác minh nghiệm trong thời gian đa thức.

Một cách nhìn hữu ích là bài toán tìm kiếm có hai yêu cầu:

1. Nếu không có nghiệm, phải phát hiện điều đó.
2. Nếu có nghiệm, phải tìm được một chứng chỉ hợp lệ.

Trong một số bài toán, việc xuất nghiệm là phần khó nhất. Trong các bài toán tự quy dẫn, ta có thể dùng bộ giải quyết định như một công cụ để xây dựng nghiệm từng bước.

## 5. Bài toán tối ưu

Bài toán tối ưu có một tập nghiệm khả thi \(F(x)\) và một hàm mục tiêu \(c(x,y)\).

Với bài toán cực tiểu hóa:

\[
\boxed{
OPT(x)=\min_{y\in F(x)}c(x,y).
}
\]

Với bài toán cực đại hóa:

\[
\boxed{
OPT(x)=\max_{y\in F(x)}c(x,y).
}
\]

Đầu ra có thể gồm giá trị tối ưu, nghiệm đạt giá trị đó, hoặc cả hai.

Ví dụ:

- TSP-Optimization: tìm tour có tổng trọng số nhỏ nhất.
- Knapsack-Optimization: chọn tập vật phẩm có tổng lợi nhuận lớn nhất trong giới hạn sức chứa.
- Minimum Vertex Cover: tìm tập đỉnh phủ mọi cạnh với số đỉnh nhỏ nhất.
- Shortest Path: tìm đường đi có tổng trọng số nhỏ nhất.

Cần phân biệt “tìm một nghiệm khả thi” với “tìm nghiệm tối ưu”. Một tour TSP bất kỳ có thể hợp lệ nhưng vẫn đắt hơn rất nhiều so với tour tốt nhất.

Bài toán tối ưu thường được chuyển thành một họ bài toán quyết định bằng cách hỏi liệu có nghiệm đạt một ngưỡng mục tiêu hay không.

## 6. Bài toán đếm

Bài toán đếm yêu cầu tính số lượng chứng chỉ hợp lệ:

\[
\boxed{
C(x)=|\{y\mid R(x,y)\}|.
}
\]

Ví dụ:

- #SAT: có bao nhiêu phép gán biến làm công thức Boolean đúng?
- #Hamilton: có bao nhiêu chu trình Hamilton trong đồ thị?
- #Knapsack: có bao nhiêu tập vật phẩm thỏa các ràng buộc?
- Counting paths: có bao nhiêu đường đi thỏa một điều kiện cho trước?

Phải quy định rõ thế nào là hai nghiệm khác nhau. Với chu trình Hamilton vô hướng, nếu chỉ khác điểm bắt đầu hoặc chiều đi nhưng biểu diễn cùng một chu trình, ta có thể đếm chúng là một nghiệm. Nếu không quy định quy ước này, đáp án đếm có thể khác nhau.

Số nghiệm có thể rất lớn. Với \(n\) biến Boolean, số phép gán tối đa là \(2^n\). Tuy vậy, số này chỉ cần \(n+1\) bit để biểu diễn, nên kích thước đầu ra nhị phân vẫn là đa thức theo \(n\).

Điều đó không có nghĩa việc tính chính xác số nghiệm là dễ. Tạo ra một số có ít bit có thể vẫn cần rất nhiều phép tính để xác định giá trị của nó.

## 7. Bốn phiên bản của SAT

Cho công thức Boolean \(\varphi(x_1,\ldots,x_n)\).

| Phiên bản | Câu hỏi hoặc nhiệm vụ |
|---|---|
| SAT-Decision | Có tồn tại phép gán làm \(\varphi\) đúng không? |
| SAT-Search | Tìm một phép gán làm \(\varphi\) đúng |
| SAT-Optimization | Tối đa hóa số biến nhận giá trị 1 trong các phép gán thỏa, hoặc tối ưu một tiêu chí phụ |
| #SAT | Đếm số phép gán làm \(\varphi\) đúng |

SAT-Decision là bài toán NP-đầy đủ kinh điển. SAT-Search yêu cầu xuất một phép gán cụ thể. Nếu công thức không thỏa được, thuật toán tìm kiếm phải xác định không có phép gán hợp lệ.

#SAT đếm số phép gán thỏa mãn. Việc chỉ biết câu trả lời SAT là YES không cho biết có 1, 10 hay hàng triệu phép gán thỏa mãn.

Phiên bản tối ưu có thể thay đổi theo hàm mục tiêu được thêm vào. Vì vậy, khi nói “optimization version of SAT”, phải nêu rõ tiêu chí tối ưu, chẳng hạn số biến true, trọng số của phép gán hoặc số mệnh đề được thỏa.

## 8. Bốn phiên bản của TSP

Cho đồ thị đầy đủ có trọng số không âm và ngưỡng \(B\).

- **TSP-Decision:** có tour đi qua mỗi thành phố đúng một lần, quay về điểm xuất phát và có tổng chi phí không vượt \(B\) không?
- **TSP-Search:** tìm một tour có tổng chi phí không vượt \(B\), nếu tồn tại.
- **TSP-Optimization:** tìm tour Hamilton có tổng chi phí nhỏ nhất.
- **#TSP:** đếm số tour thỏa ngưỡng \(B\), hoặc đếm số tour Hamilton theo quy ước biểu diễn đã chọn.

TSP-Decision nằm trong NP vì một tour là chứng chỉ có độ dài đa thức và có thể tính tổng trọng số, kiểm tra từng thành phố trong thời gian đa thức.

TSP-Optimization là bài toán tối ưu. Nếu có thuật toán đa thức giải tối ưu chính xác, ta có thể trả lời TSP-Decision bằng cách tìm tour tối ưu rồi so sánh chi phí với \(B\).

Chiều ngược lại cũng có thể thực hiện trong điều kiện trọng số được mã hóa hữu hạn và có cận tìm kiếm phù hợp: dùng bộ giải quyết định cho các ngưỡng khác nhau để tìm chi phí tối ưu, sau đó khôi phục tour bằng cách cố định dần các lựa chọn.

## 9. Chuyển từ tối ưu sang quyết định bằng ngưỡng

Giả sử bài toán cực tiểu hóa có hàm mục tiêu nguyên không âm \(c(y)\). Bài toán quyết định theo ngưỡng \(B\) hỏi:

\[
\exists y\in F(x):c(y)\leq B?
\]

Nếu ta có thuật toán giải bài toán tối ưu, bài toán quyết định rất dễ giải:

1. Tìm nghiệm tối ưu \(y^*\).
2. Tính \(c(y^*)\).
3. Trả YES nếu \(c(y^*)\leq B\), ngược lại trả NO.

Vì vậy, thuật toán tối ưu chính xác có thể giải phiên bản quyết định tương ứng.

Với bài toán cực đại hóa, câu hỏi theo ngưỡng thường là:

\[
\exists y\in F(x):v(y)\geq B?
\]

Nếu biết giá trị tối ưu cực đại \(OPT\), câu trả lời là YES đúng khi \(OPT\geq B\).

Do đó, một thuật toán tối ưu chính xác thường ít nhất mạnh bằng bộ giải quyết định tương ứng.

## 10. Từ quyết định đến giá trị tối ưu bằng tìm kiếm nhị phân

Giả sử:

- Hàm mục tiêu là số nguyên.
- Giá trị tối ưu nằm trong đoạn \([L,U]\).
- Có thuật toán quyết định trả lời liệu tồn tại nghiệm có giá trị ít nhất \(B\) hay không đối với bài toán cực đại hóa.

Tính chất đơn điệu:

- Nếu câu trả lời tại \(B\) là YES, mọi ngưỡng nhỏ hơn \(B\) cũng là YES.
- Nếu câu trả lời tại \(B\) là NO, mọi ngưỡng lớn hơn \(B\) cũng là NO.

Ta có thể tìm ngưỡng lớn nhất trả lời YES bằng tìm kiếm nhị phân.

Số truy vấn là:

\[
O(\log(U-L+1)).
\]

Nếu \(U-L+1\) có biểu diễn nhị phân dài \(q\) bit, số truy vấn là \(O(q)\), tức đa thức theo độ dài biểu diễn ngưỡng.

Với bài toán cực tiểu hóa, ta tìm ngưỡng nhỏ nhất \(B\) sao cho tồn tại nghiệm có chi phí không vượt \(B\). Câu trả lời cũng đơn điệu theo ngưỡng.

Điều kiện quan trọng là số bit biểu diễn khoảng tìm kiếm phải đa thức theo kích thước đầu vào. Nếu cận số học không được biểu diễn gọn, không thể chỉ nhìn số lượng giá trị rồi kết luận số truy vấn là đa thức.

## 11. Ví dụ tìm giá trị tối ưu TSP

Giả sử có một thuật toán quyết định trả lời câu hỏi:

“Có tour TSP nào có tổng chi phí không vượt \(B\) không?”

Giả sử ta biết chi phí tour tối ưu là một số nguyên trong đoạn \([0,127]\).

Tìm kiếm nhị phân:

1. Hỏi \(B=63\).
2. Nếu YES, nghiệm tối ưu không vượt 63; tìm trong \([0,63]\).
3. Nếu NO, nghiệm tối ưu lớn hơn 63; tìm trong \([64,127]\).
4. Tiếp tục chia đôi khoảng đến khi xác định được giá trị nhỏ nhất có câu trả lời YES.

Đoạn có 128 giá trị nên cần tối đa 7 truy vấn để tìm ngưỡng tối ưu, chưa kể một số truy vấn kiểm tra cận đầu hoặc xử lý trường hợp không có tour.

Ví dụ này giả sử các chi phí nguyên. Nếu trọng số là số hữu tỉ, cần biểu diễn chính xác các tổng và xây dựng cận tìm kiếm theo độ dài bit.

## 12. Từ giá trị tối ưu đến nghiệm tối ưu

Biết giá trị tối ưu chưa chắc đã có nghiệm đạt giá trị đó. Ta cần khôi phục chứng chỉ.

Với bài toán tự quy dẫn, có thể cố định từng quyết định rồi hỏi bộ giải quyết định xem phần còn lại có thể hoàn thành nghiệm hay không.

Ví dụ với TSP:

1. Tìm chi phí tối ưu \(B^*\).
2. Chọn một cạnh ứng viên \(e\).
3. Hỏi có tour chi phí không vượt \(B^*\) bắt buộc chứa \(e\) không?
4. Nếu YES, giữ cạnh \(e\); nếu NO, loại cạnh đó khỏi lựa chọn.
5. Lặp lại cho các cạnh hoặc quyết định tiếp theo.
6. Khi đủ cạnh, thu được tour tối ưu.

Các truy vấn phải mã hóa chính xác những cạnh đã chọn, cạnh bị loại và ràng buộc tạo tour hợp lệ. Không thể chỉ thêm cạnh tùy ý rồi giả định phần còn lại luôn hoàn thành được.

Nếu mỗi bước cố định một lựa chọn và số bước bị chặn bởi đa thức, quá trình khôi phục dùng số truy vấn đa thức.

## 13. Từ quyết định đến tìm kiếm bằng tự quy dẫn

SAT là ví dụ rõ ràng về tự quy dẫn (self-reducibility).

Giả sử có oracle quyết định SAT, trả lời công thức có thỏa được không.

Để tìm phép gán thỏa mãn cho \(\varphi(x_1,\ldots,x_n)\):

1. Hỏi SAT của \(\varphi\). Nếu NO, không có nghiệm.
2. Thử đặt \(x_1=0\), tức hỏi SAT của công thức \(\varphi|_{x_1=0}\).
3. Nếu YES, giữ \(x_1=0\). Nếu NO, đặt \(x_1=1\).
4. Với \(x_2\), làm tương tự trên công thức đã cố định \(x_1\).
5. Tiếp tục đến \(x_n\).

Ở mỗi bước, ta giữ một lựa chọn nếu phần công thức còn lại vẫn có thể thỏa được.

Pseudocode:

~~~text
findSatisfyingAssignment(phi):
    if SAT(phi) == NO:
        return NO_SOLUTION

    fixed = empty assignment

    for variable x in variables(phi):
        if SAT(restrict(phi, fixed plus x = 0)) == YES:
            fixed[x] = 0
        else:
            fixed[x] = 1

    return fixed
~~~

Thuật toán dùng tối đa \(n+1\) truy vấn SAT và một lượng công việc đa thức để tạo các công thức đã rút gọn.

Đây là ví dụ cho thấy trong một bài toán tự quy dẫn, bộ giải quyết định có thể được dùng để xây dựng một nghiệm tìm kiếm.

## 14. Khi nào quyết định có thể hỗ trợ tìm kiếm?

Cách làm trên cần một quan hệ có thể kiểm tra khả năng hoàn thành sau khi cố định một phần chứng chỉ.

Điều kiện thường gặp:

- Chứng chỉ có độ dài đa thức.
- Một phần chứng chỉ có thể được biểu diễn thành ràng buộc bổ sung cho đầu vào.
- Bài toán quyết định mở rộng trả lời được liệu có chứng chỉ hoàn chỉnh phù hợp với phần đã cố định hay không.
- Số bước cố định thành phần chứng chỉ là đa thức.

Nếu không có dạng tự quy dẫn hoặc oracle không thể diễn đạt ràng buộc phần chứng chỉ, việc có bộ giải quyết định chưa chắc đủ để tìm nghiệm bằng quy trình đơn giản này.

Do đó, không nên phát biểu chung rằng mọi bài toán quyết định và tìm kiếm luôn tương đương mà không nêu điều kiện.

## 15. Bài toán đếm liên hệ với quyết định như thế nào?

Với quan hệ \(R(x,y)\), bài toán đếm trả:

\[
C(x)=|\{y:R(x,y)\}|.
\]

Bài toán quyết định tương ứng hỏi:

\[
C(x)>0?
\]

Vì vậy, nếu có thể đếm chính xác, ta có thể quyết định tồn tại nghiệm bằng cách kiểm tra kết quả đếm có lớn hơn 0 hay không.

Chiều ngược lại không tự động đúng. Một câu trả lời YES chỉ cho biết có ít nhất một nghiệm; nó không tiết lộ số lượng nghiệm.

Ví dụ, hai công thức sau đều cho SAT = YES:

- Công thức A có đúng một phép gán thỏa mãn.
- Công thức B có hàng nghìn phép gán thỏa mãn.

Oracle SAT chỉ trả cùng một bit YES cho cả hai, trong khi #SAT phải trả hai số khác nhau.

## 16. Vì sao đếm thường khó hơn quyết định?

Bài toán quyết định chỉ cần phân biệt số nghiệm bằng 0 với số nghiệm dương.

Bài toán đếm phải xác định chính xác số lượng nghiệm. Số lượng đó có thể tăng theo hàm mũ, dù số bit để ghi kết quả chỉ tăng đa thức.

Đối với #SAT:

\[
\#SAT(\varphi)
=
|\{\alpha\in\{0,1\}^n:\varphi(\alpha)=1\}|.
\]

SAT hỏi \(\#SAT(\varphi)>0\) hay không. #SAT cần tính chính xác toàn bộ giá trị.

Bài toán đếm thường đòi hỏi theo dõi nhiều nhánh khả năng hoặc tính tổng số cách. Một bộ giải quyết định thông thường có thể dừng ngay khi tìm thấy một nghiệm; nó không cần duyệt hay tổng hợp mọi nghiệm.

Vì thế, việc có thuật toán đa thức cho phiên bản quyết định không tự động cung cấp thuật toán đa thức cho phiên bản đếm.

## 17. Từ quyết định đến đếm: điều gì có thể và không thể suy ra?

Một số bài toán tự quy dẫn cho phép dùng oracle quyết định để tìm một nghiệm. Sau đó, ta có thể chặn nghiệm vừa tìm và tìm nghiệm tiếp theo. Cách này có thể liệt kê nghiệm với số truy vấn đa thức cho mỗi nghiệm được xuất.

Nhưng nếu số nghiệm là hàm mũ, việc liệt kê tất cả nghiệm có thể cần thời gian hàm mũ chỉ vì đầu ra quá lớn.

Ngay cả khi chỉ muốn đếm, số truy vấn quyết định đa thức không tự động đủ để xác định số nghiệm chính xác. Mỗi truy vấn YES/NO cung cấp một bit thông tin; số lượng các khả năng đếm có thể rất lớn. Hơn nữa, cấu trúc oracle có thể không cho phép đặt câu hỏi chia tập nghiệm thành các phần có kích thước đã biết.

Có các dạng quy dẫn mạnh hơn hoặc oracle phong phú hơn cho bài toán đếm. Vì vậy, khi nói hai phiên bản đếm và quyết định có tương đương hay không, cần nêu rõ loại quy dẫn và giả định được sử dụng.

## 18. Ví dụ đếm bằng phân nhánh trên SAT

Với công thức \(\varphi(x_1,\ldots,x_n)\), ta có thể phân hoạch các phép gán thành hai nhóm rời nhau:

- Nhóm có \(x_1=0\).
- Nhóm có \(x_1=1\).

Do đó:

\[
\#SAT(\varphi)
=
\#SAT(\varphi|_{x_1=0})
+
\#SAT(\varphi|_{x_1=1}).
\]

Tiếp tục phân nhánh theo từng biến, ta tạo cây tìm kiếm nhị phân. Ở mỗi lá, một phép gán đầy đủ được xác định; nếu công thức đúng thì cộng 1.

Cách duyệt trực tiếp có thể cần đến \(2^n\) lá. Một oracle SAT có thể giúp bỏ qua nhánh không có nghiệm, nhưng vẫn có thể còn số mũ nhánh có nghiệm.

Công thức cộng trên cho thấy bài toán đếm cần tổng hợp số nghiệm của nhiều nhánh, không chỉ hỏi có nhánh nào tồn tại hay không.

## 19. Các lớp độ phức tạp tương ứng

Một số lớp thường dùng:

| Lớp | Loại nhiệm vụ | Ý nghĩa khái quát |
|---|---|---|
| P | Quyết định | Có thuật toán quyết định thời gian đa thức |
| NP | Quyết định | YES có chứng chỉ kiểm tra được trong thời gian đa thức |
| co-NP | Quyết định | Phần bù của một ngôn ngữ thuộc NP |
| FP | Hàm/tìm kiếm | Có thể tính đầu ra trong thời gian đa thức |
| FNP | Tìm kiếm | Quan hệ nghiệm có chứng chỉ đa thức và kiểm tra được đa thức |
| #P | Đếm | Đếm số nhánh chấp nhận hoặc số chứng chỉ theo quan hệ đa thức |

P, NP và co-NP chủ yếu mô tả ngôn ngữ quyết định. FP và FNP mô tả nhiệm vụ tính hàm hoặc tìm chứng chỉ. #P mô tả hàm đếm.

Không nên đặt các lớp này lên cùng một trục mà không phân biệt loại đầu ra. Chẳng hạn, NP là lớp ngôn ngữ quyết định, còn #P là lớp hàm đếm.

## 20. P và NP qua chứng chỉ

Một ngôn ngữ \(L\) thuộc P nếu có thuật toán quyết định \(x\in L\) trong thời gian đa thức theo kích thước đầu vào.

Một ngôn ngữ \(L\) thuộc NP nếu tồn tại bộ kiểm tra đa thức \(V(x,y)\) và đa thức \(q\) sao cho:

\[
x\in L
\iff
\exists y,\ |y|\leq q(|x|),\ V(x,y)=1.
\]

Nói cách khác, nếu câu trả lời là YES thì tồn tại một chứng chỉ ngắn có thể kiểm tra hiệu quả.

Ví dụ với Hamilton Cycle, chứng chỉ là danh sách đỉnh của chu trình. Bộ kiểm tra xác nhận:

- Danh sách có đúng \(|V|\) đỉnh.
- Mỗi đỉnh xuất hiện đúng một lần.
- Mọi cặp liên tiếp có cạnh.
- Cạnh cuối nối về đỉnh đầu.

Điều này chứng minh Hamilton Cycle thuộc NP. Nó không chứng minh bài toán thuộc P; việc tìm hoặc quyết định sự tồn tại vẫn có thể khó.

Ta biết:

\[
P\subseteq NP.
\]

Liệu \(P=NP\) hay không vẫn là câu hỏi mở.

## 21. co-NP và câu trả lời NO

co-NP chứa các ngôn ngữ có phần bù thuộc NP.

Nếu một bài toán hỏi “có tồn tại nghiệm không?”, câu trả lời NO có nghĩa không có bất kỳ chứng chỉ nào. Việc xác minh một chứng chỉ NO có thể khó hơn xác minh một chứng chỉ YES.

Ví dụ:

- SAT: YES có chứng chỉ là phép gán thỏa mãn.
- UNSAT: câu trả lời YES cho ngôn ngữ UNSAT tương ứng với việc công thức không có phép gán thỏa mãn.

Một chứng chỉ đơn giản cho SAT=YES là một phép gán cụ thể. Không có một chứng chỉ ngắn tương tự được biết cho mọi công thức UNSAT theo mô hình NP thông thường.

Nếu \(NP=co\text{-}NP\), điều đó sẽ kéo theo hệ quả lớn về cấu trúc độ phức tạp. Hiện chưa biết hai lớp có bằng nhau hay không.

## 22. FNP và FP cho bài toán tìm kiếm

Một quan hệ tìm kiếm thuộc FNP nếu:

- Nghiệm \(y\) có độ dài đa thức theo \(x\).
- Có thể kiểm tra \(R(x,y)\) trong thời gian đa thức.

Một bài toán thuộc FP nếu có thể tính đầu ra yêu cầu trong thời gian đa thức.

Với bài toán tìm kiếm, câu hỏi thường là liệu có thể tìm một chứng chỉ nếu tồn tại hay không. Với các quan hệ tự quy dẫn phù hợp, bộ giải quyết định có thể giúp xây dựng chứng chỉ.

Cần phân biệt:

- “Có bộ kiểm tra đa thức” là khả năng xác minh một nghiệm.
- “Có thuật toán tìm nghiệm đa thức” là khả năng tự tạo ra nghiệm.
- Hai phát biểu không giống nhau nếu chưa có thêm giả định về cấu trúc bài toán.

Nếu \(P=NP\), các bài toán tìm kiếm thuộc FNP có chứng chỉ độ dài đa thức và có thể kiểm tra đa thức có thể được giải trong FP bằng cách dùng các truy vấn quyết định cho các tiền tố của chứng chỉ, với cách mã hóa thích hợp.

## 23. #P và hàm đếm

Một hàm \(f\) thuộc #P nếu tồn tại một quan hệ kiểm tra đa thức \(R(x,y)\) và một đa thức giới hạn độ dài chứng chỉ sao cho:

\[
f(x)=|\{y:|y|\leq q(|x|),\ R(x,y)\}|.
\]

Có thể hình dung máy không tất định tạo ra các chứng chỉ ứng viên; hàm #P đếm số chứng chỉ được chấp nhận.

Ví dụ:

\[
\#SAT(\varphi)
=
|\{\alpha:\varphi(\alpha)=1\}|.
\]

#SAT là #P-đầy đủ theo các phép quy dẫn đếm chuẩn.

Điều này cho thấy bài toán đếm có thể mang độ khó riêng, ngay cả khi phiên bản quyết định của cùng cấu trúc đã được phân loại trong NP.

Kết quả đếm có thể có giá trị rất lớn. Độ dài nhị phân của số đếm vẫn có thể bị chặn đa thức, nhưng tính giá trị đó vẫn là nhiệm vụ khó.

## 24. Quy dẫn đa thức cho bài toán quyết định

Với hai ngôn ngữ \(A\) và \(B\), một phép quy dẫn many-one đa thức (Karp reduction) là hàm \(f\) tính được trong thời gian đa thức sao cho:

\[
\boxed{
x\in A
\iff
f(x)\in B.
}
\]

Ký hiệu:

\[
A\leq_p B.
\]

Hướng quy dẫn rất quan trọng:

- Đầu vào của \(A\) được biến đổi thành đầu vào của \(B\).
- Nếu có thuật toán đa thức giải \(B\), ta có thể giải \(A\) bằng cách tính \(f(x)\) rồi gọi thuật toán cho \(B\).
- Vì vậy, \(B\) ít nhất khó bằng \(A\) theo phép quy dẫn này.

Nếu \(A\leq_p B\) và \(B\in P\), suy ra \(A\in P\).

Nếu mọi ngôn ngữ trong NP quy dẫn đa thức đến \(B\), thì \(B\) là NP-hard. Nếu đồng thời \(B\in NP\), \(B\) là NP-complete.

## 25. Vì sao hướng quy dẫn thường bị nhầm?

Muốn chứng minh bài toán \(B\) khó, ta phải lấy một bài toán đã biết khó \(A\) và quy dẫn:

\[
A\leq_p B.
\]

Điều này nói rằng giải \(B\) đủ để giải \(A\).

Nếu chỉ chứng minh:

\[
B\leq_p A,
\]

ta mới biết \(B\) không khó hơn \(A\) theo phép quy dẫn đó. Kết quả không chứng minh \(B\) là NP-hard.

Một mẹo kiểm tra hướng:

> Nếu có thuật toán nhanh cho đích quy dẫn, ta có thể dùng nó để giải bài toán nguồn không?

Nếu câu trả lời là có, hướng quy dẫn đang hỗ trợ lập luận rằng đích ít nhất khó bằng nguồn.

## 26. Quy dẫn giữa các dạng bài toán

Không phải mọi phép quy dẫn đều chỉ biến đổi một câu hỏi YES/NO.

- **Quy dẫn many-one:** biến một thể hiện của bài toán nguồn thành một thể hiện của bài toán đích, bảo toàn câu trả lời.
- **Quy dẫn Turing:** cho phép thuật toán nguồn gọi oracle của bài toán đích nhiều lần, có thể thích nghi với kết quả trước.
- **Quy dẫn tìm kiếm:** biến nghiệm của bài toán đích thành nghiệm của bài toán nguồn hoặc dùng oracle để xây dựng nghiệm nguồn.
- **Quy dẫn xấp xỉ:** bảo toàn một mức chất lượng nghiệm với quan hệ được chứng minh.
- **Quy dẫn đếm:** bảo toàn hoặc biến đổi số lượng nghiệm theo một quan hệ số học đã quy định.

Khi so sánh độ khó, phải ghi loại quy dẫn. Một kết quả dưới quy dẫn Turing không tự động là kết quả dưới quy dẫn many-one.

## 27. Quy dẫn bảo toàn số nghiệm: parsimonious reduction

Đối với bài toán đếm, một phép quy dẫn parsimonious ánh xạ mỗi thể hiện nguồn \(x\) sang thể hiện đích \(f(x)\) sao cho số nghiệm được bảo toàn chính xác:

\[
\boxed{
\#A(x)=\#B(f(x)).
}
\]

Đây là dạng quy dẫn rất mạnh vì không chỉ bảo toàn câu trả lời YES/NO mà còn giữ nguyên số lượng nghiệm.

Một phép quy dẫn quyết định thông thường chỉ cần bảo toàn tính tồn tại:

\[
\#A(x)>0
\iff
\#B(f(x))>0.
\]

Điều đó không đủ để bảo toàn số đếm. Chẳng hạn, một thể hiện có 2 nghiệm nguồn có thể được ánh xạ sang thể hiện có 20 nghiệm đích mà câu trả lời quyết định vẫn là YES ở cả hai phía.

Vì vậy, chứng minh #P-hard thường cần chỉ rõ loại quy dẫn đếm được dùng.

## 28. Quy dẫn metric và quy dẫn Turing cho bài toán đếm

Không phải mọi quy dẫn đếm đều bảo toàn số nghiệm nguyên vẹn.

Một số phép quy dẫn cho phép tính số đếm nguồn từ một hoặc nhiều giá trị đếm của bài toán đích qua hàm biến đổi. Các dạng thường gặp gồm:

- Metric reduction: dùng kết quả của bài toán đích và một phép biến đổi tính được để thu được kết quả nguồn.
- Turing reduction: dùng oracle đếm nhiều lần, có thể chọn truy vấn tiếp theo dựa trên kết quả trước.

Các dạng này có thể mạnh hơn parsimonious reduction về khả năng biểu diễn, nhưng cũng cần nêu rõ trong định nghĩa độ đầy đủ.

Khi đọc phát biểu “#P-complete”, hãy kiểm tra tác giả dùng parsimonious, metric hay Turing reduction. Không nên bỏ qua chi tiết này.

## 29. Chuyển đổi giữa bốn dạng: bản đồ khái quát

Một số quan hệ thường gặp:

| Từ dạng | Sang dạng | Điều kiện hoặc cách chuyển |
|---|---|---|
| Tối ưu | Quyết định | So sánh giá trị tối ưu với ngưỡng |
| Quyết định | Tối ưu | Tìm kiếm nhị phân trên ngưỡng đơn điệu; cần cận biểu diễn gọn |
| Quyết định | Tìm kiếm | Tự quy dẫn và cố định từng phần chứng chỉ |
| Tìm kiếm | Quyết định | Tìm nghiệm rồi kiểm tra; cần xử lý trường hợp không tồn tại |
| Đếm | Quyết định | Kiểm tra số đếm có lớn hơn 0 |
| Quyết định | Đếm | Không tự động; cần cấu trúc hoặc quy dẫn đếm mạnh hơn |

Bản đồ này là khái quát, không phải định lý rằng mọi bài toán ở một cột đều chuyển được sang mọi dạng khác trong thời gian đa thức.

Mỗi phép chuyển phải kiểm tra:

- Đầu ra có thể biểu diễn trong số bit đa thức không?
- Số truy vấn có đa thức không?
- Mỗi truy vấn có được tạo trong thời gian đa thức không?
- Có cần giả định tự quy dẫn không?
- Phép chuyển có bảo toàn chính xác nghiệm hoặc giá trị mục tiêu không?

## 30. Ví dụ Knapsack qua bốn dạng

Cho \(n\) vật phẩm, mỗi vật phẩm có trọng lượng \(w_i\) và lợi nhuận \(p_i\), sức chứa là \(W\).

### Quyết định

Có tập \(S\) sao cho:

\[
\sum_{i\in S}w_i\leq W
\quad\text{và}\quad
\sum_{i\in S}p_i\geq P?
\]

### Tìm kiếm

Tìm tập \(S\) thỏa hai bất đẳng thức trên.

### Tối ưu

Tìm tập \(S\) có lợi nhuận lớn nhất trong số các tập có tổng trọng lượng không vượt \(W\).

### Đếm

Đếm số tập \(S\) thỏa hai bất đẳng thức trên, hoặc đếm số tập khả thi tùy định nghĩa.

Bộ kiểm tra một tập \(S\) có thể cộng trọng lượng và lợi nhuận trong thời gian đa thức theo số vật phẩm và độ dài bit của các số.

Phiên bản quyết định là một cách hỏi theo ngưỡng lợi nhuận \(P\). Nếu có bộ giải quyết định, ta có thể tìm giá trị lợi nhuận tối ưu bằng tìm kiếm nhị phân trên khoảng giá trị có số bit đa thức, rồi khôi phục tập vật phẩm bằng cách cố định dần các quyết định chọn/bỏ.

## 31. Độ khó của các phiên bản không tự động giống nhau

Một bài toán có thể có:

- Phiên bản quyết định thuộc NP.
- Phiên bản tìm kiếm thuộc FNP.
- Phiên bản tối ưu thuộc một lớp bài toán tối ưu.
- Phiên bản đếm thuộc #P.

Các phiên bản có thể liên hệ rất chặt, nhưng kết luận độ phức tạp cần dựa trên phép chuyển cụ thể.

Ví dụ, SAT-Decision là NP-complete. Với tính tự quy dẫn, SAT-Search có thể được giải bằng số truy vấn đa thức đến SAT-Decision nếu có oracle quyết định. Nhưng #SAT là #P-complete; một oracle chỉ trả YES/NO không cung cấp trực tiếp số phép gán thỏa.

Tương tự, TSP-Decision là NP-complete trong mô hình chuẩn, còn TSP-Optimization là NP-hard. Phiên bản đếm tour là một bài toán đếm riêng và cần quy dẫn đếm để phân loại.

## 32. Chứng minh NP-đầy đủ cho phiên bản quyết định

Một quy trình chuẩn:

1. Chứng minh bài toán \(B\) thuộc NP bằng cách mô tả chứng chỉ.
2. Mô tả bộ kiểm tra chứng chỉ chạy trong thời gian đa thức.
3. Chọn một bài toán NP-complete đã biết \(A\).
4. Xây dựng phép biến đổi đa thức \(f\).
5. Chứng minh hai chiều:
   - Nếu \(x\in A\), thì \(f(x)\in B\).
   - Nếu \(f(x)\in B\), thì \(x\in A\).
6. Chứng minh kích thước \(f(x)\) và thời gian tính \(f(x)\) là đa thức.
7. Kết luận \(B\) NP-hard; kết hợp với \(B\in NP\) để kết luận NP-complete.

Hai chiều đúng/sai là phần cốt lõi. Chỉ mô tả cách biến đổi mà không chứng minh tính tương đương chưa đủ để có một phép quy dẫn hợp lệ.

## 33. Chứng minh độ khó cho bài toán tối ưu

Để chứng minh bài toán tối ưu \(OPT_B\) là NP-hard, một cách phổ biến là xét phiên bản quyết định theo ngưỡng \(B\).

Ví dụ, với TSP:

- Bài toán tối ưu: tìm tour có chi phí nhỏ nhất.
- Bài toán quyết định: có tour có chi phí không vượt ngưỡng \(K\) không?

Nếu có thuật toán đa thức giải TSP-Optimization chính xác, ta có thể giải TSP-Decision bằng cách lấy nghiệm tối ưu và so sánh với \(K\).

Vì TSP-Decision là NP-hard, thuật toán tối ưu chính xác đa thức sẽ kéo theo thuật toán đa thức cho một bài toán NP-hard. Do đó, TSP-Optimization là NP-hard.

Lập luận này cần bảo đảm phiên bản tối ưu thực sự trả giá trị tối ưu hoặc nghiệm đạt tối ưu trong thời gian đa thức.

## 34. Chứng minh độ khó cho bài toán đếm

Với bài toán đếm \(C\), mục tiêu là tính số nghiệm chính xác.

Một cách chứng minh #P-hard:

1. Chọn bài toán đếm đã biết #P-hard, chẳng hạn #SAT.
2. Xây dựng phép biến đổi từ thể hiện nguồn sang thể hiện đích.
3. Chỉ ra mối quan hệ giữa số nghiệm nguồn và số nghiệm đích.
4. Nếu dùng parsimonious reduction, chứng minh số nghiệm được bảo toàn chính xác.
5. Chứng minh phép biến đổi chạy trong thời gian đa thức.
6. Kết hợp với việc hàm đích thuộc #P để kết luận #P-complete, nếu loại quy dẫn và định nghĩa độ đầy đủ phù hợp.

Chỉ chứng minh rằng thể hiện nguồn có nghiệm khi và chỉ khi thể hiện đích có nghiệm mới chứng minh quan hệ quyết định. Nó chưa chứng minh số lượng nghiệm được bảo toàn.

## 35. Giá trị của việc tách rõ bốn phiên bản

Khi phân tích một bài toán, hãy ghi rõ mình đang giải câu hỏi nào.

Nếu chỉ cần kiểm tra khả thi, phiên bản quyết định có thể đủ.

Nếu ứng dụng cần một đối tượng cụ thể, cần phiên bản tìm kiếm và cách khôi phục chứng chỉ.

Nếu ứng dụng cần phương án tốt nhất, phải nêu hàm mục tiêu và phiên bản tối ưu.

Nếu ứng dụng cần xác suất, số cách hoặc số cấu hình, phải dùng phiên bản đếm và phân tích chi phí tính số nghiệm.

Việc tách rõ phiên bản cũng giúp đọc kết quả nghiên cứu chính xác. Một định lý NP-complete cho phiên bản quyết định không tự động là một định lý #P-complete cho phiên bản đếm.

## 36. Những lỗi thường gặp

- **Nhầm tìm kiếm với quyết định.** Trả YES không cung cấp nghiệm cụ thể.
- **Nhầm nghiệm khả thi với nghiệm tối ưu.** Một nghiệm hợp lệ có thể có chất lượng rất thấp.
- **Nhầm đếm với quyết định.** Biết có ít nhất một nghiệm không cho biết có bao nhiêu nghiệm.
- **Nói bộ kiểm tra đa thức đồng nghĩa tìm nghiệm đa thức.** Kiểm tra một chứng chỉ và tự tạo chứng chỉ là hai nhiệm vụ khác nhau.
- **Dùng tìm kiếm nhị phân mà không có tính đơn điệu.** Phải chứng minh câu trả lời theo ngưỡng có dạng một đoạn YES rồi NO hoặc ngược lại.
- **Không kiểm tra độ dài bit của cận tìm kiếm.** Số truy vấn phải đa thức theo biểu diễn đầu vào.
- **Cố định lựa chọn mà không kiểm tra khả năng hoàn thành.** Tự quy dẫn cần truy vấn xem phần còn lại có thể tạo nghiệm hay không.
- **Dùng quy dẫn quyết định để kết luận #P-hard.** Cần bảo toàn số đếm hoặc nêu một dạng quy dẫn đếm phù hợp.
- **Đảo hướng quy dẫn.** Muốn chứng minh \(B\) khó, thường cần quy dẫn bài toán đã biết khó \(A\) vào \(B\).
- **Không quy định hai nghiệm có được xem là khác nhau hay không.** Điều này có thể làm thay đổi kết quả đếm.
- **Bỏ qua loại quy dẫn.** Many-one, Turing và parsimonious có sức mạnh khác nhau.
- **Đồng nhất NP với #P.** NP là lớp ngôn ngữ quyết định; #P là lớp hàm đếm.
- **Kết luận mọi phiên bản có độ khó giống nhau.** Mỗi phiên bản cần định nghĩa đầu ra và phép chuyển rõ ràng.

## 37. Tự kiểm tra

### Câu 1

Bài toán quyết định khác bài toán tìm kiếm ở điểm nào?

**Đáp án:** Quyết định chỉ trả YES/NO về sự tồn tại nghiệm; tìm kiếm phải xuất một chứng chỉ hợp lệ nếu nghiệm tồn tại.

### Câu 2

Với TSP, câu hỏi “có tour nào có chi phí không vượt \(B\) không?” thuộc dạng nào?

**Đáp án:** Bài toán quyết định theo ngưỡng.

### Câu 3

Vì sao có thể dùng tìm kiếm nhị phân để tìm giá trị tối ưu từ oracle quyết định?

**Đáp án:** Vì câu trả lời theo ngưỡng có tính đơn điệu và khoảng giá trị có thể được tìm trong số truy vấn đa thức theo độ dài bit của cận.

### Câu 4

Trong SAT, làm thế nào dùng oracle quyết định để xây dựng một phép gán thỏa mãn?

**Đáp án:** Cố định từng biến. Thử giá trị 0 bằng truy vấn SAT trên công thức đã rút gọn; nếu còn thỏa được thì giữ 0, nếu không thì chọn 1. Lặp đến khi mọi biến được gán.

### Câu 5

Vì sao oracle SAT không trực tiếp cho biết giá trị #SAT?

**Đáp án:** Oracle SAT chỉ trả lời số nghiệm bằng 0 hay lớn hơn 0. Nhiều công thức có số nghiệm dương khác nhau đều nhận câu trả lời YES.

### Câu 6

Muốn chứng minh bài toán đếm \(B\) là #P-hard bằng parsimonious reduction từ #SAT, cần chứng minh điều gì?

**Đáp án:** Cần xây dựng biến đổi đa thức \(f\) sao cho số phép gán thỏa của công thức nguồn bằng chính xác số nghiệm được đếm của thể hiện đích, không chỉ bảo toàn việc có nghiệm.

### Câu 7

Nếu \(A\leq_p B\) và \(B\in P\), ta suy ra điều gì?

**Đáp án:** \(A\in P\), vì có thể biến đổi đầu vào của \(A\) thành đầu vào \(B\), rồi dùng thuật toán đa thức giải \(B\).

## Kết luận

Quyết định, tìm kiếm, tối ưu và đếm là bốn cách đặt câu hỏi khác nhau về cùng một tập nghiệm. Quyết định hỏi có nghiệm hay không; tìm kiếm yêu cầu xuất một chứng chỉ; tối ưu chọn nghiệm tốt nhất theo hàm mục tiêu; đếm tính số chứng chỉ hợp lệ. Trong các bài toán tự quy dẫn, oracle quyết định có thể hỗ trợ khôi phục nghiệm bằng cách cố định từng lựa chọn. Với mục tiêu đơn điệu và ngưỡng có độ dài bit đa thức, oracle quyết định cũng có thể hỗ trợ tìm giá trị tối ưu bằng tìm kiếm nhị phân. Nhưng câu trả lời YES/NO không tự tiết lộ số nghiệm, nên bài toán đếm cần các phép quy dẫn và phân tích riêng. Khi chứng minh độ khó, phải xác định đúng phiên bản, mô tả chứng chỉ hoặc hàm mục tiêu, chọn đúng hướng quy dẫn và chứng minh phép biến đổi bảo toàn điều cần thiết: tính tồn tại, chất lượng nghiệm hoặc số lượng nghiệm.
