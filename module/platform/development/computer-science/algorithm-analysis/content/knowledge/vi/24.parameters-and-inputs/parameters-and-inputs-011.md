# Phân tích làm trơn theo mức nhiễu của dữ liệu

Phân tích trường hợp xấu nhất giả định đầu vào có thể mang cấu trúc bất lợi nhất; phân tích trung bình giả định đầu vào được lấy từ một phân bố đã chọn. Phân tích làm trơn (smoothed analysis) đặt một câu hỏi ở giữa: nếu một đối thủ chọn đầu vào danh nghĩa bất lợi, nhưng dữ liệu sau đó chịu một nhiễu ngẫu nhiên nhỏ theo mô hình đã xác định, thì thời gian chạy kỳ vọng lớn nhất còn bao nhiêu?

Mức nhiễu là một tham số của bài toán. Khi nhiễu giảm về 0, mô hình tiến gần đầu vào danh nghĩa; khi nhiễu tăng, đầu vào thực tế có thể thay đổi nhiều hơn. Kết quả phân tích phụ thuộc vào phân bố nhiễu, cách đo kích thước đầu vào, số chiều dữ liệu và việc phép nhiễu có giữ đầu vào hợp lệ hay không. Không thể chỉ nói “thêm một chút ngẫu nhiên” rồi kết luận thuật toán nhanh hơn.

Bài học thuộc chương **Tham số và dữ liệu** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Định nghĩa phân tích làm trơn và smoothed complexity.
- Phân biệt phân tích trường hợp xấu nhất, trung bình và làm trơn.
- Mô hình hóa nhiễu bằng tham số cường độ, phân bố và số chiều.
- Phân tích ví dụ insertion sort khi các khóa chịu nhiễu độc lập.
- Tách kết quả cho một đầu vào danh nghĩa cụ thể khỏi cận làm trơn xấu nhất trên mọi đầu vào.
- Đánh giá ảnh hưởng của nhiễu đến tính hợp lệ, độ chính xác số và kích thước mã hóa.
- Thiết kế thí nghiệm thay đổi mức nhiễu để quan sát độ nhạy của thuật toán.

## 1. Ba cách nhìn về đầu vào

Gọi \(x\) là một thể hiện của bài toán và \(T(x)\) là thời gian chạy của thuật toán trên thể hiện đó.

### 1.1. Phân tích trường hợp xấu nhất

Với các đầu vào có kích thước \(n\), cận xấu nhất là:

\[
T_{\mathrm{worst}}(n)
=\max_{x\in\mathcal X_n}T(x)
\]

Trong đó \(\mathcal X_n\) là tập các thể hiện hợp lệ có kích thước \(n\). Cách phân tích này bảo đảm thuật toán không vượt cận trên với bất kỳ đầu vào nào thuộc tập đã xét, nhưng có thể bị chi phối bởi những cấu trúc hiếm gặp.

### 1.2. Phân tích trung bình

Nếu đầu vào được lấy từ phân bố \(D\), thời gian trung bình là:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{X\sim D}[T(X)]
\]

Kết quả phụ thuộc vào \(D\). Nếu workload thực tế khác phân bố giả định, cận trung bình có thể không phản ánh môi trường triển khai.

### 1.3. Phân tích làm trơn

Trong phân tích làm trơn, trước hết một đối thủ chọn đầu vào danh nghĩa \(x\). Sau đó nhiễu ngẫu nhiên \(\eta\) được thêm theo phân bố đã quy định. Thời gian kỳ vọng trên đầu vào danh nghĩa đó là:

\[
\mathbb E_{\eta}[T(x+\eta)]
\]

Smoothed complexity thường xét đầu vào danh nghĩa bất lợi nhất:

\[
\boxed{
\widetilde T(n,\sigma)
=\sup_{x\in\mathcal X_n}
\mathbb E_{\eta\sim D_\sigma}[T(x+\eta)]
}
\]

Ở đây:

- \(n\) mô tả kích thước đầu vào.
- \(x\) là đầu vào danh nghĩa do đối thủ chọn.
- \(\eta\) là nhiễu ngẫu nhiên.
- \(D_\sigma\) là phân bố nhiễu có cường độ \(\sigma\).
- \(\sigma\) đo quy mô nhiễu theo mô hình đã chọn.

Đầu vào danh nghĩa vẫn có thể là đầu vào xấu nhất. Khác biệt nằm ở chỗ ta đánh giá kỳ vọng sau khi thêm nhiễu, rồi mới lấy supremum theo đầu vào danh nghĩa.

## 2. Thứ tự chọn đầu vào và thêm nhiễu

Thứ tự hai bước là phần quan trọng của mô hình:

1. Đối thủ chọn một thể hiện danh nghĩa \(x\).
2. Bộ sinh nhiễu lấy \(\eta\) theo phân bố \(D_\sigma\).
3. Thuật toán chạy trên thể hiện bị nhiễu \(x+\eta\).
4. Ta tính kỳ vọng theo nhiễu.
5. Ta xét đầu vào danh nghĩa làm kỳ vọng lớn nhất.

Có thể biểu diễn:

\[
\sup_x\mathbb E_\eta[T(x+\eta)]
\]

Không nên đảo thành:

\[
\mathbb E_\eta[\sup_x T(x+\eta)]
\]

hai biểu thức này nói chung không bằng nhau. Biểu thức đầu cố định đầu vào danh nghĩa trước khi nhiễu xuất hiện. Biểu thức sau cho phép chọn đầu vào sau khi đã biết nhiễu, tương ứng một mô hình đối thủ mạnh hơn.

Nếu đối thủ được phép quan sát nhiễu rồi mới chọn dữ liệu, giả định làm trơn ban đầu không còn đúng. Mọi kết luận phải nêu rõ đối thủ có biết hoặc điều khiển nguồn ngẫu nhiên hay không.

## 3. Phân bố nhiễu và tham số cường độ

Không có một phân bố nhiễu duy nhất phù hợp với mọi bài toán. Một số mô hình thường gặp:

| Mô hình | Cách tạo nhiễu | Tham số |
|---|---|---|
| Nhiễu đều bị chặn | Mỗi tọa độ cộng giá trị đều trong \([-\sigma,\sigma]\) | Biên độ \(\sigma\) |
| Nhiễu Gaussian | Mỗi tọa độ cộng biến chuẩn có độ lệch chuẩn \(\sigma\) | Độ lệch chuẩn \(\sigma\) |
| Nhiễu theo chuẩn vector | Ràng buộc \(\|\eta\|\leq\sigma\) | Bán kính \(\sigma\) |
| Nhiễu tương quan | Các tọa độ cùng chịu một nguồn nhiễu hoặc ma trận hiệp phương sai | Ma trận hoặc tham số tương quan |

Với vector \(x\in\mathbb R^d\), một mô hình nhiễu đều độc lập theo tọa độ có thể viết:

\[
\eta_i\sim U[-\sigma,\sigma],
\qquad i=1,\ldots,d
\]

và:

\[
\widetilde x=x+\eta
\]

Nếu các tọa độ độc lập, phân bố nhiễu là tích của các phân bố một chiều. Nếu chúng tương quan, xác suất các biến cố hình học hoặc thứ tự có thể khác đáng kể.

### 3.1. Nhiễu tuyệt đối và nhiễu tương đối

Nhiễu tuyệt đối giới hạn độ thay đổi theo đơn vị cố định:

\[
|\eta_i|\leq\sigma
\]

Nhiễu tương đối có thể tỷ lệ với độ lớn của dữ liệu:

\[
|\eta_i|\leq\sigma\max(1,|x_i|)
\]

Hai mô hình có hành vi khác nhau khi dữ liệu có thang đo lớn hoặc nhỏ. Nếu thay đổi đơn vị đo từ mét sang milimét mà giữ \(\sigma\) tuyệt đối không đổi, kết quả có thể thay đổi. Vì vậy, cần chuẩn hóa dữ liệu hoặc giải thích đơn vị của tham số nhiễu.

## 4. Nhiễu phải giữ đúng miền đầu vào

Phép cộng \(x+\eta\) không phải lúc nào cũng tạo ra một thể hiện hợp lệ.

Ví dụ:

- Nhiễu tọa độ điểm trong mặt phẳng thường vẫn tạo ra điểm hợp lệ.
- Nhiễu các trọng số cạnh có thể làm trọng số âm nếu bài toán yêu cầu không âm.
- Nhiễu ma trận có thể phá vỡ tính đối xứng hoặc tính xác định dương.
- Nhiễu một lịch trình có thể vi phạm ràng buộc thứ tự hoặc tài nguyên.

Có một số cách định nghĩa mô hình:

1. Chọn phân bố nhiễu chỉ sinh ra điểm trong miền hợp lệ.
2. Chiếu \(x+\eta\) về miền hợp lệ bằng một phép chiếu đã xác định.
3. Nhiễu tham số tự do rồi tái tạo thể hiện từ các tham số đó.
4. Từ chối mẫu nhiễu không hợp lệ và lấy lại mẫu.

Mỗi cách có phân bố kết quả khác nhau. Đặc biệt, lấy mẫu lại có thể làm phân bố sau điều kiện hóa không còn là phân bố đều ban đầu. Chi phí của phép chiếu hoặc lấy mẫu lại cũng có thể cần được tính nếu thuật toán thực tế phải thực hiện chúng.

## 5. Ví dụ: insertion sort trên dãy gần tăng dần

Xét một dãy danh nghĩa đã tăng dần:

\[
a_1<a_2<\cdots<a_n
\]

Khoảng cách giữa hai phần tử danh nghĩa là:

\[
d_{ij}=a_j-a_i\geq0,\qquad i<j
\]

Mỗi phần tử chịu nhiễu độc lập:

\[
\widetilde a_i=a_i+\varepsilon_i,
\qquad
\varepsilon_i\sim U[-\sigma,\sigma]
\]

Sau nhiễu, một cặp \((i,j)\) trở thành nghịch thế khi:

\[
\widetilde a_i>\widetilde a_j
\]

Thay biểu thức:

\[
\varepsilon_i-\varepsilon_j>d_{ij}
\]

Ta cần tính xác suất hiệu của hai nhiễu đều vượt khoảng cách danh nghĩa.

## 6. Xác suất một cặp bị đảo thứ tự

Với hai biến độc lập:

\[
\varepsilon_i,\varepsilon_j\sim U[-\sigma,\sigma]
\]

hiệu \(Z=\varepsilon_i-\varepsilon_j\) có mật độ tam giác trên đoạn \([-2\sigma,2\sigma]\). Với \(0\leq d\leq2\sigma\):

\[
\Pr(Z>d)
=\int_d^{2\sigma}
\frac{2\sigma-z}{4\sigma^2}\,dz
\]

Tính tích phân:

\[
\Pr(Z>d)
=\frac{(2\sigma-d)^2}{8\sigma^2}
\]

Vì vậy, xác suất cặp \(i,j\) trở thành nghịch thế là:

\[
\boxed{
p(d_{ij})=
\begin{cases}
\dfrac{(2\sigma-d_{ij})^2}{8\sigma^2},
&0\leq d_{ij}<2\sigma\\[6pt]
0,&d_{ij}\geq2\sigma
\end{cases}
}
\]

Khi \(d_{ij}=0\), hai giá trị danh nghĩa bằng nhau và xác suất mỗi thứ tự là \(1/2\). Khi \(d_{ij}\geq2\sigma\), nhiễu không đủ lớn để đảo thứ tự cặp đó.

## 7. Kỳ vọng số nghịch thế sau nhiễu

Gọi \(X_{ij}\) là biến chỉ báo bằng 1 nếu cặp \(i<j\) bị đảo sau nhiễu và bằng 0 nếu không. Số nghịch thế sau nhiễu:

\[
I(\widetilde A)=\sum_{i<j}X_{ij}
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[I(\widetilde A)]
=\sum_{i<j}\mathbb E[X_{ij}]
=\sum_{i<j}\Pr(X_{ij}=1)
\]

Do đó:

\[
\boxed{
\mathbb E[I(\widetilde A)]
=\sum_{i<j}p(d_{ij})
}
\]

Không cần giả định các biến chỉ báo \(X_{ij}\) độc lập để cộng kỳ vọng. Chúng thường phụ thuộc vì nhiều cặp cùng chứa một phần tử và dùng chung nhiễu \(\varepsilon_i\).

Insertion sort có số lần dịch bằng số nghịch thế của dãy khi khóa được so sánh theo quy tắc nghiêm ngặt. Vì vậy, với dãy danh nghĩa đã tăng:

\[
\mathbb E[T_{\mathrm{ins}}]
=O\left(n+\mathbb E[I(\widetilde A)]\right)
\]

Đây là cận theo đầu vào danh nghĩa và mô hình nhiễu cụ thể.

## 8. Ví dụ dãy cách đều

Giả sử:

\[
a_i=i\Delta
\]

với khoảng cách liên tiếp \(\Delta>0\). Hai phần tử cách nhau \(k\) vị trí có khoảng cách danh nghĩa:

\[
d_{i,i+k}=k\Delta
\]

Có \(n-k\) cặp cách nhau \(k\) vị trí. Vì thế:

\[
\boxed{
\mathbb E[I(\widetilde A)]
=\sum_{k=1}^{n-1}(n-k)p(k\Delta)
}
\]

Trong đó:

\[
p(k\Delta)=
\begin{cases}
\dfrac{(2\sigma-k\Delta)^2}{8\sigma^2},
&k\Delta<2\sigma\\[6pt]
0,&k\Delta\geq2\sigma
\end{cases}
\]

### 8.1. Nhiễu nhỏ hơn nửa khoảng cách

Nếu:

\[
\Delta\geq2\sigma
\]

thì mọi cặp đều có khoảng cách ít nhất \(2\sigma\). Không cặp nào có thể bị đảo thứ tự:

\[
\mathbb E[I(\widetilde A)]=0
\]

Dãy sau nhiễu vẫn tăng với xác suất 1, ngoại trừ các trường hợp biên có xác suất bằng 0. Insertion sort chạy trong \(\Theta(n)\) thời gian do vẫn phải quét toàn dãy.

### 8.2. Tỷ lệ nhiễu trên khoảng cách là hằng số

Nếu \(\sigma/\Delta\) là một hằng số độc lập với \(n\), chỉ có một số hằng giá trị \(k\) thỏa \(k\Delta<2\sigma\). Mỗi giá trị \(k\) đóng góp không quá \(O(n)\) vào tổng kỳ vọng. Vì số giá trị \(k\) có thể đóng góp là hằng số:

\[
\mathbb E[I(\widetilde A)]=O(n)
\]

Do đó:

\[
\mathbb E[T_{\mathrm{ins}}]=O(n)
\]

Đây là một ví dụ cụ thể cho thấy khi các phần tử danh nghĩa có khoảng cách đủ đều so với mức nhiễu, chi phí thích nghi của insertion sort có thể gần tuyến tính.

### 8.3. Khi nhiễu lớn so với khoảng cách

Nếu \(\sigma/\Delta\) tăng theo \(n\), nhiều cặp ở xa nhau hơn có thể bị đảo. Số hạng đóng góp vào tổng kỳ vọng tăng lên; không thể giữ kết luận \(O(n)\) mà không phân tích lại tổng:

\[
\sum_{k\Delta<2\sigma}(n-k)
\frac{(2\sigma-k\Delta)^2}{8\sigma^2}
\]

Tham số \(\sigma/\Delta\) quyết định số khoảng cách có thể bị nhiễu vượt qua. Đây là lý do cận làm trơn phải giữ rõ mức nhiễu thay vì gộp mọi trường hợp vào một ký hiệu \(O(n)\).

## 9. Một đầu vào danh nghĩa xấu có thể vẫn xấu sau làm trơn

Ví dụ dãy cách đều không chứng minh insertion sort có smoothed complexity tuyến tính trên mọi đầu vào danh nghĩa.

Xét đầu vào danh nghĩa:

\[
a_1=a_2=\cdots=a_n=0
\]

Sau khi cộng nhiễu độc lập, các giá trị:

\[
\varepsilon_1,\ldots,\varepsilon_n
\]

có thứ tự ngẫu nhiên đối xứng. Với mỗi cặp \(i<j\), xác suất \(\varepsilon_i>\varepsilon_j\) bằng \(1/2\). Do đó:

\[
\mathbb E[I(\widetilde A)]
=\binom n2\frac12
=\frac{n(n-1)}4
=\Theta(n^2)
\]

Insertion sort vẫn có thời gian kỳ vọng \(\Theta(n^2)\) trên đầu vào danh nghĩa này.

Vì smoothed complexity lấy supremum theo mọi đầu vào danh nghĩa, ví dụ này cho thấy dưới mô hình nhiễu đều độc lập đang xét, insertion sort không có cận làm trơn tuyến tính đồng đều trên toàn bộ miền đầu vào.

Điểm cần nhớ: nhiễu có thể làm giảm tác động của một cấu trúc xấu đặc biệt, nhưng không tự động loại bỏ mọi trường hợp xấu. Kết quả phụ thuộc thuật toán, miền đầu vào và phân bố nhiễu.

## 10. Đọc đúng công thức smoothed complexity

Một phát biểu làm trơn nên ghi rõ:

\[
\widetilde T(n,\sigma)
=\sup_{x\in\mathcal X_n}
\mathbb E_{\eta\sim D_\sigma}[T(x+\eta)]
\]

và giải thích:

- \(\mathcal X_n\): tập đầu vào danh nghĩa hợp lệ.
- \(D_\sigma\): phân bố nhiễu, bao gồm cách lấy mẫu và mức nhiễu.
- \(T\): đại lượng đo, chẳng hạn số phép so sánh hoặc thời gian chạy.
- \(\sigma\): tham số cường độ nhiễu.
- \(\sup\): chọn đầu vào danh nghĩa làm kỳ vọng lớn nhất.

Nếu kết quả là:

\[
\widetilde T(n,\sigma)=\operatorname{poly}(n,1/\sigma)
\]

thì thời gian kỳ vọng được chặn bởi một đa thức theo kích thước và nghịch đảo mức nhiễu. Khi \(\sigma\) là hằng số, cận này là đa thức theo \(n\). Khi \(\sigma\) rất nhỏ, \(1/\sigma\) có thể lớn và cận có thể không còn hữu ích.

Không nên bỏ qua phụ thuộc \(1/\sigma\). Một cận đa thức theo \(n\) và \(1/\sigma\) không đồng nghĩa có một cận đa thức theo \(n\) đồng đều khi \(\sigma\) tiến về 0.

## 11. Phân tích làm trơn khác phân tích trung bình

| Tiêu chí | Trường hợp xấu nhất | Trung bình | Làm trơn |
|---|---|---|---|
| Ai chọn đầu vào? | Đối thủ | Theo phân bố \(D\) | Đối thủ chọn đầu vào danh nghĩa |
| Ngẫu nhiên đến từ đâu? | Không cần ngẫu nhiên | Phân bố đầu vào | Nhiễu sau khi chọn đầu vào |
| Đại lượng chính | \(\max_x T(x)\) | \(\mathbb E_X[T(X)]\) | \(\sup_x\mathbb E_\eta[T(x+\eta)]\) |
| Phụ thuộc mô hình nào? | Tập đầu vào hợp lệ | Phân bố đầu vào | Phân bố nhiễu và mức nhiễu |
| Câu hỏi trả lời | Đầu vào tệ nhất tốn bao nhiêu? | Workload trung bình tốn bao nhiêu? | Đầu vào danh nghĩa tệ nhất còn tốn bao nhiêu sau nhiễu? |

Phân tích làm trơn không thay thế cận xấu nhất. Nó bổ sung một góc nhìn về độ nhạy với những biến thiên nhỏ của dữ liệu.

## 12. Ví dụ ứng dụng: thuật toán đơn hình

Thuật toán đơn hình (simplex) giải bài toán quy hoạch tuyến tính bằng cách di chuyển giữa các nghiệm cơ sở khả thi. Có những họ đầu vào được thiết kế khiến một quy tắc chọn pivot cụ thể phải đi qua số bước mũ theo kích thước.

Phân tích làm trơn nghiên cứu điều gì xảy ra khi các hệ số của bài toán tuyến tính chịu một nhiễu nhỏ. Với các mô hình nhiễu và điều kiện bị chặn cụ thể, các kết quả nghiên cứu kinh điển cho thấy số bước kỳ vọng có thể được kiểm soát tốt hơn nhiều so với cận xấu nhất tuyệt đối.

Không được diễn giải điều này thành “mọi thuật toán simplex đều chạy đa thức trên mọi bài toán sau bất kỳ nhiễu nào”. Kết quả phụ thuộc:

- Quy tắc pivot cụ thể.
- Miền và độ lớn các hệ số ban đầu.
- Phân bố và biên độ nhiễu.
- Số biến, số ràng buộc và các giả định không suy biến.
- Đại lượng được chặn, chẳng hạn số pivot kỳ vọng.

Ví dụ này minh họa giá trị của phân tích làm trơn: một thuật toán có thể có trường hợp xấu nhất mũ nhưng lại có hiệu năng kỳ vọng tốt dưới một mô hình nhiễu nhỏ được xác định rõ.

## 13. Mức nhiễu và độ nhạy

Khi thay đổi \(\sigma\), ta đang thay đổi mức bất định mà mô hình cho phép. Một nghiên cứu nên xem xét nhiều mức:

\[
\sigma_1<\sigma_2<\cdots<\sigma_k
\]

Với mỗi mức, cần đo hoặc chứng minh:

- Thời gian kỳ vọng.
- Số phép toán chính, như số so sánh hoặc số vòng lặp.
- Phân vị cao nếu độ trễ quan trọng.
- Xác suất vi phạm ràng buộc hoặc sinh đầu vào không hợp lệ.
- Bộ nhớ và số lần cấp phát.

Không nên giả định smoothed complexity luôn đơn điệu theo \(\sigma\) đối với mọi thuật toán và mọi cách định nghĩa nhiễu. Nhiễu lớn hơn có thể làm đầu vào dễ hơn trong một trường hợp, nhưng cũng có thể tạo cấu trúc khó hơn hoặc làm thay đổi miền hợp lệ.

## 14. Nhiễu và độ chính xác số

Trong dữ liệu số thực, phép cộng nhiễu có thể tạo ra giá trị cần nhiều bit hơn để biểu diễn. Nếu phân tích dùng mô hình RAM thực, mỗi phép toán số thực thường được xem là chi phí hằng số. Nếu dùng mô hình bit, cần tính:

- Số bit của hệ số sau nhiễu.
- Chi phí sinh và lưu giá trị nhiễu.
- Chi phí so sánh hoặc tính toán với độ chính xác cần thiết.
- Sai số làm tròn và nguy cơ đổi dấu của các biểu thức gần 0.

Một nhiễu Gaussian có miền hỗ trợ không bị chặn. Dù xác suất nhiễu rất lớn là nhỏ, nó vẫn có thể tạo giá trị xa đầu vào danh nghĩa. Nếu thuật toán yêu cầu hệ số bị chặn hoặc ma trận phải giữ tính chất nào đó, cần dùng phân bố cắt cụt, phép chiếu hoặc một mô hình nhiễu khác.

Với số nguyên, nhiễu liên tục phải được lượng tử hóa hoặc thay bằng phân bố rời rạc. Việc làm tròn có thể tạo xác suất bằng nhau hoặc thay đổi xác suất đảo thứ tự, nên không thể dùng nguyên xi công thức của nhiễu đều liên tục.

## 15. Nhiễu có thể làm thay đổi kích thước thể hiện

Trong một số bài toán, nhiễu chỉ thay đổi giá trị số và không đổi số đối tượng. Trong các bài toán khác, nhiễu có thể:

- Thêm hoặc xóa cạnh trong đồ thị.
- Thay đổi số điểm hoặc số quan sát.
- Tạo thêm ràng buộc hoặc loại bỏ ràng buộc.
- Làm thay đổi độ dài mã hóa của dữ liệu.

Khi kích thước thay đổi, cần xác định biến kích thước nào được giữ cố định. Một mô hình thường dùng là cố định số đối tượng \(n\), rồi nhiễu các tọa độ hoặc trọng số. Nếu số đối tượng cũng ngẫu nhiên, kỳ vọng phải tính cả sự thay đổi đó.

## 16. Thiết kế thí nghiệm làm trơn

Một thí nghiệm hữu ích cần tái hiện đúng thứ tự chọn đầu vào danh nghĩa rồi thêm nhiễu:

1. Xác định tập đầu vào danh nghĩa và kích thước \(n\).
2. Chọn các thể hiện danh nghĩa đại diện, gồm cả trường hợp có cấu trúc bất lợi.
3. Chọn phân bố nhiễu và ghi rõ tham số \(\sigma\).
4. Sinh nhiều mẫu nhiễu độc lập cho mỗi đầu vào danh nghĩa.
5. Chạy thuật toán trên từng thể hiện bị nhiễu.
6. Ghi số phép toán, thời gian, bộ nhớ và trạng thái lỗi.
7. Ước lượng kỳ vọng và phân vị theo từng đầu vào danh nghĩa.
8. Lấy giá trị lớn nhất quan sát được giữa các đầu vào danh nghĩa đã thử.
9. Lặp lại với nhiều mức \(\sigma\).
10. Báo cáo số mẫu, seed, khoảng tin cậy và giới hạn suy rộng.

Giá trị lớn nhất quan sát được trên một tập hữu hạn đầu vào danh nghĩa chỉ là cực đại thực nghiệm. Nó không chứng minh supremum trong định nghĩa smoothed complexity đã được đạt.

### 16.1. Đo tham số cấu trúc

Với ví dụ insertion sort, có thể ghi:

- Số nghịch thế \(I\) sau nhiễu.
- Số lần dịch.
- Số phép so sánh.
- Thời gian chạy.
- Tỷ lệ cặp có khoảng cách danh nghĩa nhỏ hơn \(2\sigma\).

Đếm nghịch thế chính xác bằng cách kiểm tra mọi cặp cần \(O(n^2)\). Nếu dùng cấu trúc dữ liệu để đếm nhanh hơn, cần tách chi phí đo khỏi thời gian thuật toán được khảo sát.

### 16.2. Độ tin cậy của kết quả thực nghiệm

Với mỗi đầu vào danh nghĩa và mức nhiễu, nên chạy nhiều seed độc lập. Báo cáo trung bình cùng độ lệch chuẩn hoặc khoảng tin cậy; nếu thời gian có đuôi dài, thêm p95, p99 và số lần timeout.

Không nên chỉ báo cáo một seed thuận lợi. Cũng không nên gộp tất cả đầu vào danh nghĩa vào một mẫu nếu mục tiêu là ước lượng supremum của kỳ vọng theo nhiễu.

## 17. Cận kỳ vọng và xác suất chạy chậm

Smoothed complexity thường là kỳ vọng theo nhiễu:

\[
\mathbb E_\eta[T(x+\eta)]
\]

Một kỳ vọng nhỏ không tự động bảo đảm mọi lần nhiễu đều cho thời gian nhỏ. Nếu cần bảo đảm xác suất, phải chứng minh thêm:

\[
\Pr_\eta(T(x+\eta)>g(n,\sigma))\leq\delta
\]

và nếu muốn cận đồng đều theo đầu vào danh nghĩa:

\[
\sup_{x\in\mathcal X_n}
\Pr_\eta(T(x+\eta)>g(n,\sigma))
\leq\delta
\]

Có thể dùng Markov nếu chỉ biết kỳ vọng và thời gian không âm, hoặc dùng các bất đẳng thức tập trung khi có thêm giả định về nhiễu và cấu trúc thuật toán. Không được chuyển cận kỳ vọng thành cận đuôi mạnh mà không có chứng minh.

## 18. Giới hạn của mô hình làm trơn

Phân tích làm trơn có giá trị khi mô hình nhiễu gần với biến thiên thực tế của dữ liệu. Một số giới hạn cần nhận diện:

- Nhiễu có thể không phản ánh cách dữ liệu được tạo ra trong ứng dụng.
- Dữ liệu có ràng buộc rời rạc hoặc logic mà nhiễu liên tục không bảo toàn.
- Đối thủ có thể khai thác bộ sinh hoặc biết seed trong một mô hình triển khai yếu.
- Mức nhiễu cần để đạt cận tốt có thể lớn hơn sai số thực tế của dữ liệu.
- Cận theo số phép toán có thể không phản ánh thời gian tường, cache hoặc I/O.
- Cận supremum có thể bị chi phối bởi một đầu vào danh nghĩa khác với workload thường gặp.

Vì vậy, phân tích làm trơn nên được xem cùng cận xấu nhất, phân tích trung bình và dữ liệu benchmark. Mỗi phương pháp trả lời một câu hỏi riêng.

## 19. Quy trình phân tích một thuật toán theo mức nhiễu

Khi xây dựng một phân tích làm trơn, hãy làm theo trình tự:

1. Định nghĩa thuật toán và đại lượng chi phí \(T(x)\).
2. Xác định tập đầu vào danh nghĩa \(\mathcal X_n\).
3. Chọn mô hình nhiễu \(D_\sigma\), gồm phân bố, độc lập, tương quan và miền hỗ trợ.
4. Chứng minh đầu vào sau nhiễu vẫn hợp lệ hoặc định nghĩa cách xử lý mẫu không hợp lệ.
5. Viết smoothed complexity với thứ tự supremum và kỳ vọng chính xác.
6. Phân tích ảnh hưởng của \(\sigma\) đến các cấu trúc đầu vào quyết định thời gian.
7. Tính kỳ vọng hoặc cận xác suất phù hợp.
8. Giữ rõ phụ thuộc vào \(n\), \(\sigma\), số chiều và độ dài mã hóa.
9. Kiểm tra các trường hợp nhiễu tiến về 0 và nhiễu lớn.
10. Đối chiếu với cận xấu nhất và kết quả thực nghiệm.

Một kết quả làm trơn có ý nghĩa phải nói rõ “tốt” trong điều kiện nào: loại đầu vào nào, nhiễu phân bố ra sao, mức nhiễu bao nhiêu và chi phí nào đang được đo.

## 20. Những lỗi thường gặp

- **Đồng nhất làm trơn với trung bình.** Làm trơn lấy đầu vào danh nghĩa xấu nhất rồi mới lấy kỳ vọng theo nhiễu.
- **Không nêu phân bố nhiễu.** Nhiễu đều, Gaussian và nhiễu tương quan có thể tạo kết quả khác nhau.
- **Bỏ qua tham số \(\sigma\).** Một cận đa thức theo \(1/\sigma\) có thể kém hữu ích khi nhiễu rất nhỏ.
- **Đảo thứ tự chọn đầu vào và thêm nhiễu.** Đối thủ biết nhiễu trước là mô hình khác.
- **Giả định nhiễu luôn giữ đầu vào hợp lệ.** Cần định nghĩa miền hỗ trợ, phép chiếu hoặc cách lấy mẫu lại.
- **Dùng một ví dụ thuận lợi để kết luận cận đồng đều.** Dãy cách đều không đại diện cho mọi đầu vào danh nghĩa.
- **Cho rằng nhiễu luôn cải thiện thuật toán.** Ví dụ các khóa danh nghĩa bằng nhau cho thấy insertion sort vẫn có kỳ vọng bậc hai.
- **Chỉ phân tích kỳ vọng nhưng kết luận về mọi lần chạy.** Cần cận xác suất riêng nếu muốn bảo đảm đuôi.
- **Bỏ qua độ dài mã hóa.** Nhiễu số thực có thể làm thay đổi chi phí biểu diễn trong mô hình bit.
- **Xem cực đại thực nghiệm là supremum lý thuyết.** Tập mẫu hữu hạn không bao phủ mọi đầu vào danh nghĩa và mọi mẫu nhiễu.
- **Chỉ đo thời gian tường.** Số phép so sánh, số lần dịch, bộ nhớ và I/O giúp giải thích nguyên nhân thay đổi.

## 21. Bài tập tự luyện

**Bài 1.** Với hai giá trị danh nghĩa cách nhau \(d\geq0\), mỗi giá trị được cộng nhiễu độc lập \(U[-\sigma,\sigma]\). Khi nào cặp không thể bị đảo thứ tự?

**Gợi ý đáp án:** Nếu \(d\geq2\sigma\), hiệu hai nhiễu không thể lớn hơn \(d\), nên xác suất đảo thứ tự bằng 0.

**Bài 2.** Một dãy danh nghĩa tăng đều với khoảng cách \(\Delta\). Nếu \(\Delta\geq2\sigma\), kỳ vọng số nghịch thế sau nhiễu là bao nhiêu?

**Gợi ý đáp án:** Mọi cặp có khoảng cách ít nhất \(\Delta\geq2\sigma\), nên xác suất đảo của từng cặp bằng 0. Do đó \(\mathbb E[I]=0\).

**Bài 3.** Với dãy danh nghĩa gồm \(n\) giá trị bằng nhau và nhiễu độc lập liên tục đối xứng, kỳ vọng số nghịch thế sau nhiễu là bao nhiêu?

**Gợi ý đáp án:** Mỗi cặp có xác suất \(1/2\) đảo thứ tự. Có \(\binom n2\) cặp, nên:

\[
\mathbb E[I]=\frac12\binom n2=\frac{n(n-1)}4
\]

**Bài 4.** Vì sao kết quả \(\mathbb E[T(x+\eta)]=O(n)\) cho một dãy danh nghĩa cách đều không chứng minh insertion sort có smoothed complexity \(O(n)\)?

**Gợi ý đáp án:** Smoothed complexity lấy supremum trên mọi đầu vào danh nghĩa. Dãy danh nghĩa có tất cả giá trị bằng nhau vẫn tạo kỳ vọng số nghịch thế \(\Theta(n^2)\) dưới nhiễu độc lập liên tục. Cần chứng minh cận đồng đều cho mọi đầu vào danh nghĩa mới được kết luận về smoothed complexity.

## Kết luận

Phân tích làm trơn đánh giá thời gian kỳ vọng sau khi một đầu vào danh nghĩa do đối thủ chọn chịu nhiễu theo một phân bố đã xác định. Công thức smoothed complexity lấy kỳ vọng theo nhiễu rồi xét đầu vào danh nghĩa bất lợi nhất; vì vậy nó khác phân tích trung bình theo một workload ngẫu nhiên. Ví dụ insertion sort cho thấy mức nhiễu so với khoảng cách giữa các khóa quyết định xác suất đảo cặp và kỳ vọng số nghịch thế. Dãy cách đều có thể giữ chi phí gần tuyến tính khi tỷ lệ \(\sigma/\Delta\) cố định, nhưng dãy danh nghĩa có các khóa bằng nhau vẫn cho kỳ vọng bậc hai. Mọi kết luận cần nêu rõ phân bố nhiễu, mức nhiễu, miền hợp lệ, mô hình chi phí và phạm vi đầu vào mà cận bao phủ.
