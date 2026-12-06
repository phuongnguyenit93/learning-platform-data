# Chi phí sinh ngẫu nhiên và cách công bố giả định

*Chương: Thuật toán ngẫu nhiên*

Phân tích một thuật toán ngẫu nhiên thường bắt đầu bằng giả định rằng mỗi lần lấy mẫu, tung đồng xu hoặc chọn pivot đều có chi phí hằng số. Giả định này hữu ích để tập trung vào cấu trúc thuật toán, nhưng không phải lúc nào cũng phản ánh đầy đủ việc triển khai. Sinh một số ngẫu nhiên trong một miền lớn có thể cần nhiều bit ngẫu nhiên, phép biến đổi để tránh thiên lệch, trạng thái bộ sinh, truy cập hệ điều hành hoặc trao đổi dữ liệu với nguồn entropy.

Muốn kết quả phân tích có thể kiểm tra và tái lập, ta phải công bố **mô hình sinh ngẫu nhiên** cùng **chi phí được tính**. Ví dụ, mô hình random-word có thể xem một lần lấy số nguyên ngẫu nhiên trong một từ máy là \(O(1)\); mô hình random-bit tính riêng từng bit; còn mô hình triển khai phải nêu chi phí của bộ sinh giả ngẫu nhiên hoặc nguồn entropy thực tế.

Một kết luận như “QuickSort ngẫu nhiên có thời gian kỳ vọng \(O(n\log n)\)” chỉ đầy đủ khi nói rõ việc chọn pivot được mô hình hóa ra sao, chi phí chọn pivot có được tính hay không, và các lần chọn có được giả định độc lập, đều trên đoạn hiện tại hay không. Nếu việc sinh ngẫu nhiên bị bỏ khỏi mô hình, cần ghi rõ đó là phần chi phí được trừu tượng hóa.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Công bố giả định sinh ngẫu nhiên giúp người đọc hiểu cận thời gian, bộ nhớ và xác suất đang dựa trên mô hình nào.

## 1. Sinh ngẫu nhiên là một phần của thuật toán

Một thuật toán ngẫu nhiên có thể gọi bộ sinh để:

- Chọn pivot trong QuickSort hoặc Quickselect.
- Chọn bucket hoặc hàm băm trong bảng băm.
- Lấy mẫu một tập con của dữ liệu.
- Quyết định một nhánh bằng phép tung đồng xu.
- Chọn thứ tự thử trong tìm kiếm ngẫu nhiên.
- Tạo một dấu vân tay hoặc giá trị ngẫu nhiên để kiểm tra.

Mỗi lời gọi sinh ngẫu nhiên có thể bao gồm nhiều bước: lấy bit, chuyển bit thành số nguyên trong miền yêu cầu, kiểm tra miền hợp lệ, thử lại nếu bị loại, cập nhật trạng thái bộ sinh và đôi khi lấy thêm entropy từ hệ thống.

Nếu mô hình phân tích xem toàn bộ chuỗi công việc đó là một phép toán nguyên thủy, ta cần ghi rõ giả định. Nếu không, cần đưa các bước này vào tổng chi phí.

## 2. Ba mô hình thường dùng

### 2.1. Mô hình random-bit

Mô hình random-bit xem việc lấy một bit độc lập, công bằng là một thao tác nguyên thủy có chi phí 1. Sinh \(k\) bit tốn \(O(k)\).

Mô hình này phù hợp khi số bit cần sinh phụ thuộc kích thước số học của đầu vào. Chẳng hạn, chọn đều một số trong đoạn từ 0 đến \(N-1\) thường cần số bit tỷ lệ với \(\log N\).

### 2.2. Mô hình random-word

Mô hình random-word giả định có thể lấy một từ máy ngẫu nhiên trong một thao tác \(O(1)\). Nếu từ máy có \(w\) bit, các phép toán trên một từ thường được xem là chi phí hằng số.

Mô hình này thuận tiện khi miền cần chọn nằm trong một từ máy hoặc khi một phép sinh số nguyên trong miền đó được coi là nguyên thủy. Nếu \(N\) lớn hơn miền biểu diễn của một từ, không thể mặc nhiên giả định một từ đủ để biểu diễn mọi kết quả.

### 2.3. Mô hình triển khai

Mô hình triển khai tính chi phí của bộ sinh cụ thể:

- Khởi tạo và lưu trạng thái.
- Cập nhật trạng thái để sinh giá trị tiếp theo.
- Lấy seed.
- Lấy entropy từ hệ điều hành hoặc thiết bị.
- Chuyển đầu ra bộ sinh sang miền số nguyên cần dùng.
- Đồng bộ khi nhiều luồng cùng truy cập bộ sinh.

Trong nhiều ứng dụng, bộ sinh giả ngẫu nhiên (PRNG) có thể tạo nhiều giá trị sau một lần khởi tạo với chi phí nhỏ trên mỗi giá trị. Việc lấy entropy ban đầu hoặc đồng bộ trạng thái có thể có chi phí khác hẳn chi phí sinh thông thường.

## 3. Phân biệt bit ngẫu nhiên, từ ngẫu nhiên và số ngẫu nhiên trong miền

Các giả định sau không giống nhau:

1. Mỗi bit là độc lập và có xác suất 0/1 bằng nhau.
2. Mỗi từ \(w\) bit là đều trên \(2^w\) giá trị.
3. Một số nguyên được chọn đều trên \(\{0,1,\ldots,N-1\}\).

Từ giả định thứ nhất có thể tạo một từ đều bằng cách ghép \(w\) bit độc lập. Nhưng từ đều không tự động cho một số đều trong miền có \(N\) phần tử nếu \(N\) không chia hết \(2^w\).

Ví dụ, nếu lấy một số 3 bit đều từ 0 đến 7 rồi lấy phần dư khi chia cho 6, các kết quả 0 và 1 có thể xuất hiện từ hai giá trị đầu vào, trong khi các kết quả 2, 3, 4, 5 chỉ có một giá trị đầu vào tương ứng. Phân phối vì vậy bị lệch.

Khi một chứng minh yêu cầu chọn đều trong miền \(N\), phải bảo đảm phép biến đổi thực sự tạo phân phối đều hoặc nêu rõ mức thiên lệch được chấp nhận.

## 4. Chọn đều một số nguyên bằng rejection sampling

Một cách chuẩn để chọn đều số nguyên trong:

\[
\{0,1,\ldots,N-1\}
\]

là **lấy mẫu loại bỏ** (rejection sampling).

Với \(N>1\), đặt:

\[
k=\lceil\log_2N\rceil.
\]

Mỗi lần thử:

1. Sinh \(k\) bit độc lập, tạo số nguyên \(X\) đều trong \([0,2^k-1]\).
2. Nếu \(X<N\), trả về \(X\).
3. Nếu \(X\ge N\), loại kết quả và thử lại.

Mọi giá trị hợp lệ \(0,\ldots,N-1\) có đúng một biểu diễn \(k\) bit, nên khi chấp nhận, kết quả là đều trên miền cần chọn.

### 4.1. Xác suất chấp nhận

Xác suất một lần thử được chấp nhận là:

\[
p=\frac{N}{2^k}.
\]

Với \(N>1\), do \(2^{k-1}<N\le2^k\), ta có:

\[
\frac12<p\le1.
\]

Số lần thử \(R\) có phân phối hình học với kỳ vọng:

\[
\mathbb E[R]=\frac1p=\frac{2^k}{N}<2.
\]

Mỗi lần thử dùng \(k\) bit, nên số bit ngẫu nhiên kỳ vọng:

\[
\mathbb E[B]=\frac{k}{p}
=\frac{k2^k}{N}<2k
=O(\log N).
\]

Nếu \(N\) là lũy thừa của 2, mọi mẫu đều hợp lệ và chỉ cần một lần thử.

### 4.2. Ví dụ với \(N=6\)

Ta có:

\[
k=\lceil\log_2 6\rceil=3.
\]

Một lần thử tạo số đều từ 0 đến 7. Các giá trị 0 đến 5 được chấp nhận; 6 và 7 bị loại.

Xác suất chấp nhận:

\[
p=\frac68=\frac34.
\]

Số lần thử kỳ vọng:

\[
\mathbb E[R]=\frac43.
\]

Mỗi giá trị 0 đến 5 có xác suất bằng nhau sau khi điều kiện hóa trên sự kiện được chấp nhận. Không có thiên lệch modulo.

## 5. Chi phí kỳ vọng không phải cận worst-case của rejection sampling

Rejection sampling có số lần thử kỳ vọng nhỏ hơn 2 trong cách chọn \(k=\lceil\log_2N\rceil\). Tuy nhiên, số lần thử không có cận trên cố định: một chuỗi bit bất lợi có thể liên tục tạo ra giá trị bị loại.

Xác suất phải thử nhiều hơn \(t\) lần là:

\[
\Pr(R>t)=(1-p)^t.
\]

Vì \(p>1/2\):

\[
\Pr(R>t)<\left(\frac12\right)^t.
\]

Do đó:

- Số lần thử kỳ vọng là \(O(1)\).
- Số bit kỳ vọng là \(O(\log N)\).
- Worst-case số lần thử là không bị chặn bởi một hằng số cố định.

Đây là ví dụ rõ ràng về sự khác nhau giữa cận kỳ vọng và cận worst-case. Nếu hệ thống yêu cầu thời gian tối đa cho mỗi lần chọn, cần một primitive có cận thời gian được bảo đảm, một phương pháp khác, hoặc một giao thức cho phép báo thất bại khi hết ngân sách.

## 6. Vì sao phép modulo có thể gây thiên lệch?

Giả sử \(X\) đều trên \(\{0,\ldots,M-1\}\) và ta trả về:

\[
Y=X\bmod N.
\]

Nếu \(M=qN+r\), với \(0\le r<N\), thì:

- \(r\) giá trị đầu tiên của \(Y\) có \(q+1\) tiền ảnh.
- \(N-r\) giá trị còn lại có \(q\) tiền ảnh.

Khi \(r\ne0\), các giá trị không có xác suất bằng nhau. Chỉ khi \(N\) chia hết \(M\), phép modulo mới cho phân phối đều.

Ví dụ \(M=8\), \(N=6\):

| Giá trị \(X\) | \(X\bmod6\) |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 4 |
| 5 | 5 |
| 6 | 0 |
| 7 | 1 |

Giá trị 0 và 1 mỗi giá trị có xác suất \(2/8\), còn 2 đến 5 mỗi giá trị có xác suất \(1/8\). Đây là modulo bias.

Nếu thuật toán chỉ cần một phân phối gần đều và đã chứng minh độ lệch không ảnh hưởng kết luận, phép modulo có thể được chấp nhận. Nhưng nếu chứng minh yêu cầu mẫu đều chính xác, phải dùng cách loại bỏ hoặc một phép sinh đều được bảo đảm.

## 7. Bộ sinh giả ngẫu nhiên (PRNG)

PRNG là một thuật toán xác định sinh ra dãy giá trị trông giống ngẫu nhiên. Nó thường có trạng thái nội bộ \(s_t\), cập nhật theo:

\[
s_{t+1}=G(s_t),
\]

và xuất giá trị:

\[
r_t=H(s_t).
\]

Với cùng trạng thái khởi tạo (seed), PRNG xác định cùng một dãy đầu ra. Đặc tính này rất hữu ích để tái lập thực nghiệm và gỡ lỗi.

Trong mô hình lý thuyết, ta thường giả định các bit ngẫu nhiên độc lập và công bằng. Một PRNG cụ thể không tự động thỏa chính xác giả định toán học đó. Việc dùng PRNG trong triển khai cần dựa trên tính chất của bộ sinh, độ dài chu kỳ, cách khởi tạo và yêu cầu của ứng dụng.

Khi công bố phân tích, có thể ghi:

- Chứng minh dùng mô hình bit độc lập, công bằng.
- Cài đặt sử dụng PRNG cụ thể với seed được cung cấp.
- Kết quả thực nghiệm có thể tái lập với seed đó.
- Bảo đảm lý thuyết dựa trên mô hình ngẫu nhiên lý tưởng; việc thay bằng PRNG là giả định triển khai riêng.

## 8. Nguồn entropy và chi phí khởi tạo

Một PRNG cần trạng thái khởi tạo. Seed có thể được tạo từ:

- Một giá trị cố định để tái lập thí nghiệm.
- Đồng hồ hoặc dữ liệu môi trường, nếu chỉ cần tránh các lần chạy giống nhau ở mức ứng dụng.
- Nguồn entropy của hệ điều hành hoặc phần cứng, khi cần tính khó đoán.

Các nguồn này có chi phí và thuộc tính khác nhau. Lấy entropy từ hệ điều hành có thể tốn thời gian, có thể chờ khi hệ thống chưa có đủ entropy, và có thể có chi phí đồng bộ. Vì vậy, không nên tính mỗi lần gọi PRNG như một lần gọi nguồn entropy nếu ứng dụng chỉ lấy seed một lần rồi sinh nhiều giá trị.

Ngược lại, nếu mỗi yêu cầu đều khởi tạo lại bộ sinh từ nguồn hệ thống, chi phí khởi tạo có thể trở thành phần đáng kể của mỗi yêu cầu.

Một mô hình chi phí có thể tách:

\[
C_{\mathrm{random}}
=C_{\mathrm{seed}}
+qC_{\mathrm{next}}
+C_{\mathrm{range}},
\]

trong đó:

- \(C_{\mathrm{seed}}\): chi phí khởi tạo trạng thái.
- \(q\): số giá trị ngẫu nhiên cần sinh.
- \(C_{\mathrm{next}}\): chi phí tạo một đầu ra PRNG.
- \(C_{\mathrm{range}}\): chi phí chuyển đầu ra sang miền yêu cầu, bao gồm thử lại nếu có.

Tách riêng các thành phần giúp xác định chi phí nào được trả một lần, chi phí nào lặp theo số giá trị và chi phí nào có đuôi xác suất.

## 9. PRNG thông thường và CSPRNG

PRNG phục vụ mô phỏng hoặc thuật toán ngẫu nhiên thông thường cần các tính chất thống kê phù hợp với mô hình phân tích và hiệu năng đủ tốt.

Trong ứng dụng có đối thủ, chẳng hạn tạo token, khóa hoặc giá trị bí mật, cần bộ sinh giả ngẫu nhiên an toàn mật mã (CSPRNG). CSPRNG được thiết kế để đầu ra khó dự đoán khi đối thủ biết một phần thông tin về dãy.

Không nên thay CSPRNG bằng bộ sinh nhanh nhưng không an toàn khi tính khó đoán là yêu cầu bảo mật. Ngược lại, không cần dùng CSPRNG cho mọi mô phỏng nếu không có yêu cầu an ninh; một PRNG có seed cố định có thể thuận tiện hơn cho tái lập.

Độ an toàn mật mã và tính độc lập lý tưởng trong chứng minh thuật toán là hai thuộc tính liên quan nhưng không đồng nhất. Khi dùng CSPRNG để hiện thực hóa mô hình ngẫu nhiên, cần công bố giả định bảo mật và phạm vi mà chứng minh được áp dụng.

## 10. Ví dụ: chi phí chọn pivot trong QuickSort

QuickSort chọn pivot trong đoạn có \(m\) phần tử. Nếu giả định một lần chọn đều trong đoạn có chi phí \(O(1)\), chi phí phân hoạch vẫn là \(O(m)\), và truy hồi kỳ vọng thường được viết:

\[
T(m)=m-1+\frac1m
\sum_{k=0}^{m-1}\left(T(k)+T(m-1-k)\right).
\]

Nhưng để cài đặt lựa chọn đều, thuật toán phải sinh một số nguyên trong miền có \(m\) giá trị.

Nếu dùng mô hình random-word và xem phép chọn đều trong miền một từ là \(O(1)\), chi phí pivot là \(O(1)\) mỗi lời gọi. Tổng số lời gọi phân hoạch của Quicksort là \(O(n)\), nên tổng chi phí chọn pivot là \(O(n)\), nhỏ hơn bậc \(O(n\log n)\) của phân hoạch và đệ quy trong phân tích kỳ vọng.

Nếu dùng random-bit model và rejection sampling, một lần chọn pivot cần \(O(\log m)\) bit kỳ vọng. Trên cây đệ quy, tổng số bit kỳ vọng cần tính theo kích thước các đoạn được phân hoạch:

\[
\mathbb E[B_{\mathrm{pivot}}]
=O\left(\mathbb E\left[\sum_{\text{lời gọi }v}
\log m_v\right]\right).
\]

Không thể tự động thay tổng này bằng \(O(n)\) hoặc bỏ qua mà không có lập luận. Tuy nhiên, vì mỗi lời gọi có chi phí chọn pivot kỳ vọng \(O(\log m_v)\), còn phân hoạch đã tốn \(\Theta(m_v)\), với \(m_v\ge2\) ta có \(\log m_v=O(m_v)\). Tổng chi phí sinh pivot vì vậy được hấp thụ vào tổng chi phí phân hoạch, cho cận kỳ vọng \(O(n\log n)\).

Ví dụ này cho thấy mô hình random-word làm công thức gọn hơn, còn random-bit model cho phép mô tả chính xác hơn chi phí tạo chỉ số.

## 11. Ví dụ: chọn một phần tử đều để lấy mẫu

Giả sử cần lấy một phần tử ngẫu nhiên từ mảng có \(N\) phần tử.

Một phép chọn đều chính xác phải cho mỗi chỉ số xác suất:

\[
\Pr(I=i)=\frac1N,\qquad 0\le i<N.
\]

Nếu dùng một từ ngẫu nhiên \(w\) bit rồi lấy modulo \(N\), phân phối có thể bị lệch khi \(N\) không chia hết \(2^w\). Nếu dùng rejection sampling với \(k=\lceil\log_2N\rceil\), ta có phân phối đều chính xác và số bit kỳ vọng \(O(\log N)\).

Nếu chỉ lấy một phần tử, chi phí truy cập mảng có thể là \(O(1)\), nhưng chi phí sinh chỉ số theo random-bit model là \(O(\log N)\) bit kỳ vọng. Nếu mô hình random-word xem phép lấy số trong miền là nguyên thủy, tổng chi phí được ghi là \(O(1)\).

Hai kết luận không mâu thuẫn; chúng dùng hai đơn vị chi phí khác nhau.

## 12. Chi phí sinh ngẫu nhiên trong thuật toán lấy mẫu nhiều phần tử

Giả sử cần lấy \(s\) phần tử từ \(N\) phần tử.

Có nhiều cách:

- Lấy \(s\) chỉ số độc lập có hoàn lại.
- Lấy mẫu không hoàn lại bằng thuật toán reservoir sampling.
- Xáo trộn mảng rồi lấy \(s\) phần tử đầu.
- Dùng cấu trúc chọn phần tử chưa được chọn.

Mỗi cách có số lần gọi bộ sinh, chi phí bộ nhớ và số lần truy cập dữ liệu khác nhau.

Ví dụ, reservoir sampling trên luồng dữ liệu có thể xử lý \(N\) phần tử với bộ nhớ \(O(s)\). Ở phần tử thứ \(i>s\), thuật toán sinh một chỉ số trong \([0,i]\); nếu chỉ số nhỏ hơn \(s\), thay phần tử tương ứng trong reservoir.

Nếu mỗi phép chọn chỉ số có chi phí \(O(1)\) theo random-word model, thời gian xử lý ngẫu nhiên là \(O(N)\). Theo random-bit model, chọn trong miền \(i+1\) cần \(O(\log i)\) bit kỳ vọng, nên tổng số bit kỳ vọng có cận:

\[
O\left(\sum_{i=s+1}^{N}\log i\right)
=O(N\log N).
\]

Đây là cận thô cho số bit nếu mỗi lần chọn dùng rejection sampling trực tiếp. Cận thực tế có thể được cải thiện bằng thuật toán lấy mẫu hoặc bộ sinh phù hợp hơn. Khi báo cáo, phải nói rõ đang đếm phép chọn số nguyên hay số bit ngẫu nhiên.

## 13. Chi phí sinh ngẫu nhiên và bộ nhớ

Không phải mọi mô hình đều chỉ ảnh hưởng thời gian.

Một PRNG có trạng thái nội bộ cần bộ nhớ. Nếu mỗi luồng có bộ sinh riêng, bộ nhớ trạng thái tăng theo số luồng. Nếu lưu toàn bộ dãy ngẫu nhiên trước khi xử lý, bộ nhớ tăng theo số giá trị đã sinh.

Ngược lại, nếu sinh tuần tự và dùng ngay giá trị tiếp theo, bộ nhớ bổ sung có thể là \(O(1)\) cho trạng thái bộ sinh, ngoài vùng dữ liệu của thuật toán.

Với thuật toán song song, mỗi luồng có thể cần một luồng ngẫu nhiên độc lập hoặc một cách chia luồng có thể kiểm soát. Dùng chung một trạng thái PRNG có thể gây tranh chấp khóa và làm giảm hiệu năng. Tạo trạng thái riêng làm tăng bộ nhớ và cần bảo đảm các luồng không vô tình dùng các dãy giống nhau.

## 14. Chi phí đồng bộ khi sinh ngẫu nhiên song song

Trong chương trình đa luồng, có hai thiết kế phổ biến:

**Một PRNG dùng chung:** nhiều luồng truy cập một trạng thái. Nếu phải khóa để cập nhật trạng thái, mỗi lần sinh có thể cần đồng bộ. Thời gian chờ khóa có thể lớn hơn chi phí phép toán sinh.

**PRNG riêng cho từng luồng:** mỗi luồng có trạng thái riêng. Cách này giảm tranh chấp nhưng cần khởi tạo và quản lý nhiều trạng thái, đồng thời phải tránh các luồng tạo ra dãy phụ thuộc hoặc trùng lặp ngoài ý muốn.

Phân tích song song nên tách:

- Tổng số giá trị ngẫu nhiên cần sinh.
- Công việc sinh trên mỗi luồng.
- Chi phí khởi tạo trạng thái.
- Chi phí đồng bộ hoặc chia luồng.
- Bộ nhớ cho trạng thái.

Một thuật toán có \(O(n)\) lần gọi bộ sinh trong mô hình tuần tự không tự động có thời gian song song \(O(n/p)\) nếu bộ sinh dùng chung bị nghẽn khóa.

## 15. Tính tái lập và seed

Seed là dữ liệu khởi tạo trạng thái PRNG. Nếu dùng cùng thuật toán sinh và cùng seed, chương trình thường tạo lại cùng một dãy đầu ra.

Tái lập hữu ích cho:

- Gỡ lỗi một lần chạy thất bại.
- So sánh hai phiên bản thuật toán trên cùng chuỗi lựa chọn ngẫu nhiên.
- Tái tạo benchmark.
- Lưu lại điều kiện của một thí nghiệm.
- Kiểm tra tính ổn định khi thay đổi trình biên dịch hoặc cấu trúc dữ liệu.

Một báo cáo thực nghiệm nên ghi:

1. Tên và phiên bản bộ sinh.
2. Cách tạo seed hoặc giá trị seed cố định.
3. Cách chia luồng ngẫu nhiên nếu chạy song song.
4. Số lần chạy và kích thước đầu vào.
5. Phân phối đầu vào và các tham số lấy mẫu.
6. Chi phí khởi tạo có được tính trong thời gian đo hay không.

Seed cố định giúp tái lập một thí nghiệm nhưng không chứng minh thuật toán đúng cho mọi chuỗi ngẫu nhiên. Muốn đánh giá độ nhạy, nên chạy thêm nhiều seed hoặc dùng các phân tích xác suất phù hợp.

## 16. Công bố giả định trong một phân tích lý thuyết

Một phân tích thuật toán ngẫu nhiên nên công bố tối thiểu:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Không gian ngẫu nhiên | Các bit, từ hoặc lựa chọn có thể là gì? |
| Phân phối | Đều, độc lập, có điều kiện hay một phân phối cụ thể khác? |
| Bộ sinh | Mô hình ngẫu nhiên lý tưởng hay PRNG cụ thể? |
| Chi phí | Mỗi bit, mỗi từ hay mỗi số trong miền có giá bao nhiêu? |
| Chuyển miền | Có dùng modulo, rejection sampling hay phép biến đổi khác? |
| Khởi tạo | Seed và entropy được tính vào thời gian không? |
| Tài nguyên | Thời gian, bộ nhớ, I/O và đồng bộ được tính thế nào? |
| Bảo đảm | Worst-case, expected, high-probability hay cận xác suất sai? |
| Tái lập | Có công bố seed, phiên bản bộ sinh và cách chia luồng không? |

Nếu một giả định không được nêu, người đọc có thể không biết cận \(O(1)\) của phép sinh là cận theo từ máy, theo số bit hay chỉ là một phép toán trừu tượng.

## 17. Mẫu phát biểu giả định

Một báo cáo có thể dùng mẫu:

> Thuật toán sử dụng các bit ngẫu nhiên độc lập và công bằng. Mô hình phân tích tính chi phí 1 cho mỗi bit được sinh và tính riêng chi phí chuyển một chuỗi bit thành số nguyên trong miền yêu cầu. Phép lấy mẫu đều dùng rejection sampling; số lần thử có kỳ vọng nhỏ hơn 2 nhưng không có cận worst-case cố định. Các cận kỳ vọng lấy theo ngẫu nhiên nội bộ với đầu vào được giữ cố định. Chi phí khởi tạo nguồn entropy không nằm trong cận thời gian của vòng lặp chính và được báo cáo riêng.

Nếu dùng random-word model, có thể thay bằng:

> Mỗi lời gọi sinh một từ \(w\) bit đều được xem là một thao tác \(O(1)\). Các lựa chọn pivot được giả định độc lập và đều trên các vị trí hiện tại. Miền cần chọn nằm trong một từ máy; chi phí chuyển từ ngẫu nhiên sang chỉ số hợp lệ được xem là một phần của primitive. Cận thời gian là kỳ vọng theo các lựa chọn pivot, không phải cận worst-case trên mọi chuỗi ngẫu nhiên.

Đây là mẫu minh họa; phải điều chỉnh cho đúng bộ sinh và cách cài đặt thực tế.

## 18. Những giả định cần tránh công bố mơ hồ

Các phát biểu sau chưa đủ rõ:

- “Chọn pivot ngẫu nhiên” nhưng không nói chọn đều theo vị trí hay theo giá trị.
- “Các số ngẫu nhiên độc lập” nhưng dùng chung một trạng thái hoặc tái sử dụng cùng mẫu.
- “Sinh số nguyên trong \(O(1)\)” nhưng miền có thể lớn hơn một từ máy.
- “Dùng random()” mà không nói phép biến đổi có thiên lệch modulo hay không.
- “Thuật toán chạy trong \(O(n)\)” nhưng không phân biệt expected với worst-case.
- “Bộ sinh nhanh” nhưng không công bố chi phí khởi tạo, đồng bộ và cách đo.
- “Kết quả tái lập” nhưng không lưu seed hoặc phiên bản bộ sinh.

Một giả định tốt phải đủ cụ thể để người khác có thể xác định nó có phù hợp với mô hình và triển khai của mình hay không.

## 19. Kiểm tra tính đúng đắn của phép sinh trong miền

Khi một thuật toán yêu cầu chọn đều trong \(N\) lựa chọn, cần kiểm tra:

1. Mọi giá trị từ 0 đến \(N-1\) đều có thể được sinh.
2. Mỗi giá trị có cùng xác suất sau bước biến đổi.
3. Các lần gọi có quan hệ độc lập như chứng minh yêu cầu.
4. Không có giá trị ngoài miền được trả về.
5. Nếu có thử lại, xác suất dừng và chi phí kỳ vọng được phân tích.
6. Nếu có giới hạn số lần thử, hành vi khi hết ngân sách được định nghĩa.

Với rejection sampling, phân phối kết quả sau khi chấp nhận là đều. Nhưng số lần thử có đuôi hình học và không có cận worst-case cố định. Nếu đặt giới hạn \(t\) lần thử rồi trả trạng thái thất bại khi tất cả đều bị loại, xác suất thất bại do hết ngân sách là:

\[
\Pr(R>t)=(1-p)^t.
\]

Khi \(p>1/2\), giá trị này nhỏ hơn \(2^{-t}\). Đây là một thiết kế có thời gian bị chặn nhưng có thêm xác suất không tạo được kết quả; nó phải được mô tả rõ, không được âm thầm trả về một giá trị modulo gây thiên lệch.

## 20. Phân biệt chi phí ngẫu nhiên và xác suất sai

Chi phí sinh ngẫu nhiên và xác suất thuật toán trả lời sai là hai đại lượng khác nhau:

- Chi phí sinh ngẫu nhiên đo số bit, số từ, số lần gọi hoặc thời gian để tạo lựa chọn.
- Xác suất sai đo khả năng đầu ra không đúng với đáp án.

Một thuật toán có thể sinh rất nhiều bit nhưng luôn trả lời đúng. Một thuật toán khác chỉ sinh vài bit nhưng dùng chúng để đưa ra kết luận có xác suất sai nhỏ.

Khi tăng số lần lặp để giảm xác suất sai, chi phí sinh ngẫu nhiên thường tăng theo số lần thử. Cần trình bày cả hai:

\[
\text{Tài nguyên}(n,r)
\quad\text{và}\quad
\Pr(\text{sai}\mid n,r).
\]

Không thể suy ra xác suất sai chỉ từ số bit đã sinh nếu chưa biết cách thuật toán sử dụng các bit đó.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Xem một số ngẫu nhiên trong miền bất kỳ luôn sinh \(O(1)\) | Có thể cần nhiều bit hoặc thử lại | Nêu random-word hay random-bit model |
| Dùng modulo mà không kiểm tra chia hết | Có thể tạo phân phối lệch | Dùng rejection sampling hoặc chứng minh mức bias |
| Coi số lần thử rejection sampling có worst-case hằng số | Chuỗi bị loại có thể kéo dài tùy ý | Nêu expected bound và tail bound riêng |
| Đồng nhất PRNG với bit độc lập lý tưởng | PRNG là bộ sinh xác định theo seed | Công bố mô hình lý thuyết và giả định triển khai |
| Tính mỗi lần lấy entropy như một lần sinh PRNG | Có thể đếm thừa chi phí khởi tạo | Tách seed, cập nhật trạng thái và biến đổi miền |
| Bỏ qua chi phí đồng bộ của PRNG dùng chung | Nhiều luồng có thể tranh chấp khóa | Phân tích bộ sinh theo luồng và chi phí đồng bộ |
| Nghĩ seed cố định chứng minh tính ngẫu nhiên | Seed cố định chỉ tái tạo một dãy | Dùng seed cho tái lập; dùng nhiều lần chạy và chứng minh cho bảo đảm xác suất |
| Không ghi nguồn ngẫu nhiên trong báo cáo | Không thể kiểm tra giả thiết độc lập/đều | Mô tả không gian mẫu, phân phối và nguồn |
| Nhầm chi phí sinh với xác suất sai | Một đại lượng đo tài nguyên, một đại lượng đo độ tin cậy | Báo cáo riêng hai hàm |
| Không nêu hành vi khi hết ngân sách thử | Thuật toán có thể không có kết quả hoặc phá tính đều | Định nghĩa rõ trạng thái thất bại hoặc cơ chế fallback đúng |

## 22. Quy trình phân tích và báo cáo chi phí sinh ngẫu nhiên

Khi thiết kế hoặc đánh giá một thuật toán ngẫu nhiên:

1. **Liệt kê điểm dùng ngẫu nhiên.** Đánh dấu mọi lời gọi chọn pivot, lấy mẫu, băm hoặc tung đồng xu.
2. **Chọn mô hình.** Random-bit, random-word hay mô hình triển khai.
3. **Định nghĩa phân phối.** Nêu rõ đều, độc lập, có điều kiện hoặc phân phối cụ thể.
4. **Kiểm tra phép chuyển miền.** Xác định có modulo bias, rejection sampling hay phép biến đổi khác.
5. **Tách chi phí khởi tạo.** Seed, entropy và trạng thái PRNG có được tính trong thời gian chính không?
6. **Đếm số lần gọi.** Số bit, số từ và số lần thử theo kích thước đầu vào.
7. **Phân tích expected và worst-case.** Nếu có thử lại, tính cả kỳ vọng và xác suất đuôi.
8. **Tính bộ nhớ.** Trạng thái PRNG, mẫu lưu lại và trạng thái riêng cho từng luồng.
9. **Tính I/O và đồng bộ.** Nguồn entropy, khóa và giao tiếp giữa luồng nếu có.
10. **Gắn với chứng minh thuật toán.** Xác nhận giả định sinh ngẫu nhiên đủ để suy ra cận xác suất đã nêu.
11. **Công bố khả năng tái lập.** Ghi seed, phiên bản bộ sinh và cách chia luồng cho thí nghiệm.
12. **Nêu giới hạn.** Phân biệt mô hình toán học với bảo đảm của bộ sinh triển khai.

## 23. Bài tập tự kiểm tra

### Bài 1

Muốn chọn đều một số trong \(\{0,\ldots,9\}\), cần bao nhiêu bit cho mỗi lần thử rejection sampling?

**Đáp án:**

\[
k=\lceil\log_2 10\rceil=4.
\]

### Bài 2

Với \(N=10\), xác suất chấp nhận của một lần thử 4 bit là bao nhiêu?

**Đáp án:**

\[
p=\frac{10}{16}=\frac58.
\]

### Bài 3

Với rejection sampling và xác suất chấp nhận \(p\), số lần thử kỳ vọng là bao nhiêu?

**Đáp án:**

\[
\mathbb E[R]=\frac1p.
\]

### Bài 4

Vì sao lấy số 3 bit rồi lấy modulo 6 không tạo phân phối đều?

**Đáp án:** Có 8 giá trị đầu vào. Hai kết quả dư 0 và 1 có hai tiền ảnh, còn các dư 2, 3, 4, 5 chỉ có một tiền ảnh, nên xác suất không bằng nhau.

### Bài 5

PRNG với seed cố định có ích gì trong thực nghiệm?

**Đáp án:** Nó giúp tái tạo cùng dãy lựa chọn để gỡ lỗi và so sánh các phiên bản. Nó không chứng minh mọi dãy ngẫu nhiên đều cho kết quả tốt.

### Bài 6

Nếu mỗi lần sinh pivot dùng rejection sampling cần \(O(\log m)\) bit kỳ vọng, vì sao không thể luôn ghi chi phí pivot là \(O(1)\) trong random-bit model?

**Đáp án:** Số bit cần tăng theo số bit biểu diễn miền có \(m\) vị trí. Chỉ trong random-word model hoặc khi coi phép chọn trong miền là primitive mới có thể xem chi phí là \(O(1)\).

### Bài 7

Một phép chọn đều có xác suất chấp nhận \(p=3/4\). Nếu giới hạn tối đa 5 lần thử và báo thất bại nếu tất cả đều bị loại, xác suất thất bại do hết ngân sách là bao nhiêu?

**Đáp án:**

\[
(1-p)^5=\left(\frac14\right)^5=\frac1{1024}.
\]

## 24. Kết luận

Chi phí sinh ngẫu nhiên phụ thuộc mô hình: random-bit tính từng bit, random-word xem một từ máy là thao tác hằng số, còn mô hình triển khai phải tính bộ sinh, seed, entropy, chuyển miền và đồng bộ. Chọn đều trong một miền không phải lúc nào cũng chỉ là lấy một từ rồi modulo; nếu miền không chia hết kích thước không gian nguồn, phép modulo có thể gây thiên lệch. Rejection sampling tạo phân phối đều chính xác, có số lần thử kỳ vọng nhỏ nhưng không có cận worst-case cố định.

Một phân tích đáng tin cậy phải công bố nguồn ngẫu nhiên, phân phối, giả định độc lập, cách tạo số trong miền, đơn vị chi phí, chi phí khởi tạo, ngân sách thời gian/bộ nhớ và loại bảo đảm đang nêu. PRNG hỗ trợ hiệu năng và tái lập, còn CSPRNG phù hợp khi cần khó đoán trước đối thủ; cả hai phải được đặt trong đúng mô hình. Tách chi phí sinh ngẫu nhiên khỏi xác suất sai giúp người đọc đánh giá được cả hiệu năng lẫn độ tin cậy của thuật toán.
