# Bảo đảm cho một thao tác và bảo đảm cho toàn bộ quá trình

Khi đánh giá một cấu trúc dữ liệu hoặc thuật toán xử lý nhiều yêu cầu liên tiếp, câu hỏi “mỗi thao tác tốn bao lâu?” khác với câu hỏi “cả chuỗi thao tác tốn bao lâu?”. Một thao tác riêng lẻ có thể rất đắt, nhưng chỉ xảy ra hiếm khi; các thao tác còn lại có thể rẻ. Nếu chỉ nhìn chi phí lớn nhất của một thao tác, ta có thể đánh giá quá cao chi phí trung bình của cả quá trình. Ngược lại, nếu chỉ báo cáo tổng chi phí hoặc trung bình, ta có thể bỏ qua một thao tác có độ trễ rất lớn.

Phân tích đúng cần nêu rõ bảo đảm đang áp dụng cho từng thao tác hay cho toàn bộ chuỗi, đo tài nguyên nào, xét trường hợp xấu nhất hay kỳ vọng, và chuỗi thao tác được chọn theo quy tắc nào. Bài học này trình bày cách phân biệt các mức bảo đảm đó, cách chuyển từ chi phí của từng thao tác sang chi phí toàn quá trình, và cách diễn giải kết quả trong những thuật toán có thao tác đắt không thường xuyên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt chi phí của một thao tác, tổng chi phí của chuỗi thao tác và chi phí trung bình trên mỗi thao tác.
- Phát biểu bảo đảm xấu nhất cho từng thao tác bằng các lượng từ và điều kiện rõ ràng.
- Hiểu vì sao bảo đảm khấu hao áp dụng cho mọi chuỗi thao tác hợp lệ dù một thao tác riêng lẻ có thể rất đắt.
- Phân biệt phân tích khấu hao với phân tích kỳ vọng theo xác suất.
- Dùng phương pháp tổng hợp, kế toán và thế năng để chứng minh cận tổng chi phí.
- Chuyển cận kỳ vọng cho từng bước thành cận kỳ vọng cho toàn quá trình khi các điều kiện phù hợp được thỏa mãn.
- Phân biệt cận kỳ vọng với bảo đảm xác suất cao và bảo đảm độ trễ tối đa.
- Chọn đại lượng phù hợp khi cần đánh giá độ trễ, thông lượng, bộ nhớ hoặc I/O.
- Viết báo cáo nêu rõ phạm vi và giới hạn của từng loại bảo đảm.

## 2. Mô hình hóa một chuỗi thao tác

Xét một cấu trúc dữ liệu bắt đầu ở trạng thái \(D_0\). Nó nhận một chuỗi gồm \(m\) thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Sau thao tác thứ \(i\), cấu trúc chuyển từ trạng thái \(D_{i-1}\) sang \(D_i\). Gọi \(c_i\) là chi phí thực tế của thao tác đó theo mô hình đã chọn. Tổng chi phí của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Nếu quan tâm đến độ trễ lớn nhất của một yêu cầu, ta còn xét:

\[
C_{\max}(\sigma)=\max_{1\le i\le m}c_i.
\]

Chi phí trung bình thực tế trên mỗi thao tác là:

\[
C_{\mathrm{avg}}(\sigma)=\frac{C(\sigma)}{m}
\qquad(m>0).
\]

Ba đại lượng này trả lời các câu hỏi khác nhau:

| Đại lượng | Câu hỏi | Ví dụ sử dụng |
|---|---|---|
| \(c_i\) | Một thao tác cụ thể tốn bao nhiêu? | Độ trễ của một lần chèn |
| \(C(\sigma)\) | Toàn bộ chuỗi tốn bao nhiêu? | Tổng công việc của một phiên xử lý |
| \(C_{\max}(\sigma)\) | Thao tác đắt nhất tốn bao nhiêu? | Độ trễ đỉnh hoặc yêu cầu thời gian thực |
| \(C_{\mathrm{avg}}(\sigma)\) | Trung bình mỗi thao tác tốn bao nhiêu? | Thông lượng trung bình của một lô yêu cầu |

Trong phân tích, \(c_i\) có thể phụ thuộc kích thước hiện tại, nội dung thao tác và trạng thái \(D_{i-1}\). Vì thế, cùng một loại thao tác có thể có chi phí khác nhau ở những thời điểm khác nhau.

### 2.1. Phải nói rõ tài nguyên đang đo

Chi phí có thể là:

- Số phép toán cơ bản hoặc số phép so sánh.
- Thời gian CPU hoặc thời gian đồng hồ thực.
- Số byte bộ nhớ đang sử dụng hoặc bộ nhớ đỉnh.
- Số lần đọc/ghi khối dữ liệu.
- Tổng công việc của các bộ xử lý hoặc thời gian hoàn thành song song.

Một bảo đảm \(O(1)\) cho số phép toán không tự động là bảo đảm độ trễ \(O(1)\) trên máy thật. Tương tự, tổng công việc tuyến tính không có nghĩa bộ nhớ đỉnh cũng tuyến tính hoặc thời gian chạy song song tuyến tính.

## 3. Bảo đảm xấu nhất cho từng thao tác

Một bảo đảm xấu nhất cho từng thao tác phát biểu rằng mọi thao tác hợp lệ, trong mọi trạng thái được phép, đều có chi phí không vượt quá một hàm đã cho.

Ví dụ, nếu mỗi thao tác có chi phí:

\[
c_i\le a
\]

với một hằng số \(a>0\), thì mỗi thao tác có bảo đảm xấu nhất \(O(1)\).

Tổng quát hơn, nếu kích thước trạng thái trước thao tác thứ \(i\) là \(n_i\), ta có thể chứng minh:

\[
c_i\le g(n_i)
\]

cho mọi thao tác hợp lệ. Đây là cận theo từng thao tác.

### 3.1. Từ bảo đảm từng thao tác suy ra bảo đảm toàn chuỗi

Nếu mỗi thao tác có chi phí không vượt quá \(g(N)\) và mọi trạng thái trong chuỗi có kích thước không quá \(N\), thì:

\[
C(\sigma)
=\sum_{i=1}^{m}c_i
\le
\sum_{i=1}^{m}g(N)
=mg(N).
\]

Vì vậy, bảo đảm xấu nhất \(O(g(N))\) cho từng thao tác suy ra tổng chi phí xấu nhất \(O(mg(N))\) cho chuỗi \(m\) thao tác.

Nếu mỗi thao tác có cận riêng \(g(n_i)\), kết luận tổng quát hơn là:

\[
C(\sigma)\le\sum_{i=1}^{m}g(n_i).
\]

Không được tự động thay mọi \(n_i\) bằng một \(N\) nếu chưa chứng minh kích thước trạng thái luôn bị chặn bởi \(N\).

### 3.2. Ví dụ: thao tác trên ngăn xếp

Với ngăn xếp triển khai bằng danh sách liên kết, nếu cấp phát một nút được xem là thao tác hằng số trong mô hình, các thao tác thêm và lấy phần tử ở đỉnh có thể có chi phí xấu nhất \(O(1)\).

Nếu một chuỗi có \(m\) thao tác chỉ gồm thêm và lấy phần tử ở đỉnh, tổng thời gian là \(O(m)\). Ở đây, cận toàn chuỗi xuất phát trực tiếp từ bảo đảm từng thao tác.

Tuy nhiên, thao tác tìm kiếm trên ngăn xếp có thể phải duyệt đến \(n\) nút, nên có cận xấu nhất \(O(n)\). Khi chuỗi trộn nhiều loại thao tác, phải cộng cận của từng loại theo số lần xuất hiện và kích thước trạng thái tương ứng.

## 4. Bảo đảm cho toàn bộ quá trình

Một bảo đảm toàn quá trình giới hạn tổng chi phí của cả chuỗi thao tác. Dạng phát biểu điển hình là:

\[
C(\sigma)\le F(m,n_0)
\]

cho mọi chuỗi \(\sigma\) hợp lệ có độ dài \(m\), bắt đầu từ trạng thái có kích thước hoặc điều kiện ban đầu \(n_0\).

Bảo đảm này có thể đúng ngay cả khi không tồn tại một cận nhỏ cho từng thao tác riêng lẻ.

Nếu:

\[
C(\sigma)=O(m),
\]

thì chi phí trung bình thực tế của chuỗi bị chặn bởi \(O(1)\) trên mỗi thao tác:

\[
\frac{C(\sigma)}m=O(1).
\]

Nhưng điều đó không có nghĩa từng thao tác đều có chi phí \(O(1)\). Một vài thao tác có thể tốn \(\Theta(n)\), miễn là tổng số lần và tổng chi phí của các thao tác đắt được kiểm soát.

### 4.1. Tổng chi phí và độ trễ đỉnh khác nhau

Từ \(C(\sigma)=O(m)\), ta biết tổng chi phí tuyến tính theo số thao tác. Nhưng chỉ từ đó không thể kết luận:

\[
C_{\max}(\sigma)=O(1).
\]

Một chuỗi có thể gồm \(m-1\) thao tác chi phí 1 và một thao tác chi phí \(m\). Tổng vẫn là \(\Theta(m)\), trung bình là \(\Theta(1)\), nhưng thao tác lớn nhất có chi phí \(\Theta(m)\).

Do đó:

- Bảo đảm tổng chi phí hữu ích khi đánh giá thông lượng hoặc tổng tài nguyên.
- Bảo đảm từng thao tác hữu ích khi độ trễ của từng yêu cầu có giới hạn.
- Bảo đảm xác suất cao hữu ích khi cần giới hạn xác suất xảy ra một đợt chi phí lớn.

Không nên dùng một loại bảo đảm để thay thế loại khác.

## 5. Phân tích khấu hao: cận xấu nhất cho chuỗi, không phải từng bước

Phân tích khấu hao (amortized analysis) chứng minh tổng chi phí của mọi chuỗi thao tác hợp lệ bị chặn. Nó không dựa vào giả định rằng các thao tác xảy ra theo một phân phối xác suất cụ thể.

Nếu mọi chuỗi gồm \(m\) thao tác từ trạng thái ban đầu được xét đều có:

\[
C(\sigma)\le am+b,
\]

với \(a,b\) là các hằng số độc lập với chuỗi, thì chi phí khấu hao trung bình trên mỗi thao tác là:

\[
\frac{C(\sigma)}m\le a+\frac bm=O(1)
\]

khi \(m\) đủ lớn.

Cụm từ “chi phí khấu hao \(O(1)\) mỗi thao tác” là cách diễn đạt ngắn cho một bảo đảm tổng trên chuỗi. Nó không khẳng định mỗi lần chạy thao tác riêng lẻ đều có chi phí thực tế \(O(1)\).

### 5.1. Ví dụ: thêm phần tử vào mảng động

Một mảng động có dung lượng \(C\) và hiện chứa \(n\) phần tử. Khi \(n<C\), thêm một phần tử chỉ cần ghi phần tử mới. Khi mảng đầy, cấu trúc cấp phát một mảng mới có dung lượng gấp đôi, sao chép \(n\) phần tử cũ rồi ghi phần tử mới.

Giả sử mảng bắt đầu rỗng với dung lượng ban đầu 1. Xét \(m\) thao tác thêm liên tiếp.

- Mỗi thao tác thêm ghi một phần tử mới, tổng cộng \(m\) lần ghi.
- Khi mở rộng, số phần tử được sao chép lần lượt là \(1,2,4,8,\ldots\).
- Tổng số phần tử được sao chép nhỏ hơn một cấp số nhân có tổng nhỏ hơn \(2m\).

Vì vậy tổng số lần ghi và sao chép nhỏ hơn một hằng số nhân với \(m\), chẳng hạn:

\[
C(m)<m+2m=3m.
\]

Suy ra:

\[
C(m)=O(m),
\]

nên chi phí khấu hao của một lần thêm là \(O(1)\).

Tuy nhiên, nếu mảng đang đầy với \(n\) phần tử, lần thêm tiếp theo phải sao chép \(n\) phần tử. Chi phí của thao tác cụ thể đó là \(\Theta(n)\). Ta có hai phát biểu cùng đúng:

- Chi phí xấu nhất của một lần thêm là \(\Theta(n)\) theo kích thước mảng hiện tại.
- Chi phí khấu hao của mỗi lần thêm trong mọi chuỗi từ trạng thái ban đầu đã nêu là \(O(1)\).

### 5.2. Cách hiểu qua một chuỗi thao tác

Giả sử dung lượng lần lượt là 1, 2, 4, 8 và 16. Các lần thêm làm đầy mảng sẽ gây ra các đợt sao chép với quy mô tăng dần. Những thao tác giữa hai lần mở rộng chỉ ghi phần tử mới.

Một thao tác mở rộng có thể tốn nhiều thời gian, nhưng khoảng cách giữa các lần mở rộng cũng tăng theo cấp số nhân. Tổng số phần tử phải sao chép trong cả chuỗi vẫn chỉ là \(O(m)\).

Điểm cốt yếu là phân tích tổng số công việc của toàn bộ chuỗi, thay vì lấy chi phí của một lần mở rộng rồi nhân với số thao tác.

## 6. Ba phương pháp chứng minh khấu hao

Có ba cách thường dùng: phương pháp tổng hợp, phương pháp kế toán và phương pháp thế năng. Chúng là những cách chứng minh khác nhau cho cùng một mục tiêu: chặn tổng chi phí thực tế của mọi chuỗi thao tác hợp lệ.

### 6.1. Phương pháp tổng hợp

Phương pháp tổng hợp tính trực tiếp:

\[
C(\sigma)=\sum_{i=1}^{m}c_i
\]

rồi tìm một cận trên theo \(m\).

Ví dụ, trong ngăn xếp hỗ trợ các thao tác thêm, lấy một phần tử và lấy nhiều phần tử:

- Mỗi thao tác thêm đưa một phần tử vào ngăn xếp.
- Thao tác lấy một phần tử lấy ra tối đa một phần tử.
- Thao tác lấy nhiều phần tử lấy ra tối đa \(k\) phần tử, hoặc đến khi ngăn xếp rỗng.

Một phần tử chỉ có thể được đưa vào bằng một thao tác thêm và bị lấy ra nhiều nhất một lần. Trong chuỗi có \(m\) thao tác bắt đầu từ ngăn xếp rỗng, số lần lấy phần tử tổng cộng không vượt quá số lần thêm, tức không quá \(m\).

Vì vậy, tổng chi phí của tất cả thao tác lấy một hoặc nhiều phần tử là \(O(m)\). Tổng số thao tác thêm cũng không vượt quá \(m\). Tổng chi phí cả chuỗi là \(O(m)\), dù một lần lấy nhiều phần tử có thể lấy ra \(\Theta(k)\) phần tử.

Nếu ngăn xếp ban đầu có \(n_0\) phần tử, cần tính cả chúng: tổng số lần lấy ra không vượt quá \(n_0\) cộng số lần thêm. Cận tổng khi đó là \(O(m+n_0)\).

### 6.2. Phương pháp kế toán

Phương pháp kế toán gán một khoản phí khấu hao cho mỗi loại thao tác. Phí có thể lớn hơn chi phí thực tế của thao tác rẻ; phần dư được lưu dưới dạng tín dụng để trả cho thao tác đắt trong tương lai.

Xét ngăn xếp ban đầu rỗng, hỗ trợ thao tác thêm, lấy một phần tử và lấy nhiều phần tử. Giả sử một thao tác thêm tốn 2 đơn vị thực tế (một đơn vị cho lời gọi và một đơn vị cho phần tử mới); một thao tác lấy tốn một đơn vị cho lời gọi cộng một đơn vị cho mỗi phần tử bị lấy ra.

- Với thao tác thêm, thu phí khấu hao 3 đơn vị: hai đơn vị trả chi phí thực tế, một đơn vị được lưu làm tín dụng trên phần tử mới.
- Với thao tác lấy một hoặc nhiều phần tử, thu một đơn vị cho chi phí lời gọi. Mỗi phần tử bị lấy ra dùng tín dụng đã gắn với nó để trả chi phí lấy phần tử.

Mỗi phần tử được thêm đúng một lần và bị lấy ra nhiều nhất một lần. Vì vậy, tín dụng gắn với phần tử luôn đủ trả cho chi phí lấy nó ra; số dư không âm. Nếu chuỗi có \(m\) thao tác, tổng phí khấu hao không quá \(3m\), nên tổng chi phí thực tế là \(O(m)\), dù một lần lấy nhiều phần tử có thể tốn \(\Theta(n)\).

Cách chứng minh này cần mô tả rõ chi phí thực tế nào được trả ngay, tín dụng được lưu ở đâu và thao tác nào tiêu dùng tín dụng.

### 6.3. Phương pháp thế năng

Phương pháp thế năng gán cho mỗi trạng thái \(D_i\) một giá trị \(\Phi(D_i)\), biểu thị lượng công việc đã tích lũy hoặc tín dụng có thể dùng trong tương lai.

Gọi \(c_i\) là chi phí thực tế và \(\widehat c_i\) là chi phí khấu hao của thao tác thứ \(i\). Định nghĩa:

\[
\widehat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Cộng từ thao tác 1 đến \(m\):

\[
\sum_{i=1}^{m}\widehat c_i
=
\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\]

Suy ra:

\[
C(\sigma)
=
\sum_{i=1}^{m}\widehat c_i
+\Phi(D_0)-\Phi(D_m).
\]

Nếu \(\Phi(D)\ge0\) với mọi trạng thái có thể đạt tới và thế năng ban đầu \(\Phi(D_0)\) bị chặn bởi một hằng số hoặc một hàm đã biết, thì:

\[
C(\sigma)
\le
\sum_{i=1}^{m}\widehat c_i+\Phi(D_0).
\]

Do đó, nếu mỗi chi phí khấu hao bị chặn trên bởi một hằng số \(a\), tổng chi phí thực tế là:

\[
C(\sigma)\le am+\Phi(D_0)=O(m)
\]

khi thế năng ban đầu là hằng số.

Ý nghĩa của công thức là thao tác rẻ có thể làm tăng thế năng, còn thao tác đắt có thể tiêu thụ thế năng đã tích lũy. Chứng minh phải chọn hàm \(\Phi\) sao cho nó luôn không âm hoặc có cận dưới đã kiểm soát, đồng thời các chi phí khấu hao dễ chặn.

## 7. Bảo đảm kỳ vọng cho từng thao tác

Với thuật toán ngẫu nhiên, chi phí một thao tác có thể là biến ngẫu nhiên. Thay vì yêu cầu một cận cho mọi kết quả ngẫu nhiên, ta có thể chứng minh kỳ vọng chi phí của thao tác bị chặn.

Một phát biểu điển hình là:

\[
\mathbb{E}[c_i]\le g(n_i).
\]

Kỳ vọng được tính theo nguồn ngẫu nhiên đã nêu, chẳng hạn lựa chọn ngẫu nhiên của thuật toán hoặc phân phối đầu vào. Cần xác định rõ xác suất đang lấy theo điều gì.

Gọi \(\mathcal H_{i-1}\) là toàn bộ lịch sử trước thao tác thứ \(i\), gồm các thao tác đã chọn, trạng thái đã quan sát và các kết quả ngẫu nhiên đã lộ ra. Nếu với mọi bước \(i\), kỳ vọng có điều kiện theo lịch sử đó thỏa:

\[
\mathbb{E}[c_i\mid\mathcal H_{i-1}]
\le a,
\]

thì lấy kỳ vọng hai vế và dùng tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C(\sigma)]
&=\mathbb{E}\left[\sum_{i=1}^{m}c_i\right]\\
&=\sum_{i=1}^{m}\mathbb{E}[c_i]\\
&\le am.
\end{aligned}
\]

Vậy tổng chi phí kỳ vọng là \(O(m)\).

Tính tuyến tính của kỳ vọng không đòi hỏi các chi phí phải độc lập. Tuy nhiên, để khẳng định cận cho mọi bước trong một quá trình tương tác, phải kiểm tra điều kiện xác suất có còn đúng sau khi biết lịch sử và cách chọn thao tác tiếp theo hay không.

### 7.1. Kỳ vọng không phải bảo đảm cho từng lần chạy

Nếu \(\mathbb{E}[c_i]=O(1)\), một số lần chạy vẫn có thể có chi phí rất lớn. Kỳ vọng nhỏ chỉ giới hạn trung bình theo phân phối xác suất đã chọn.

Ví dụ, một thao tác có chi phí bằng 1 với xác suất \(1-1/n\) và bằng \(n\) với xác suất \(1/n\). Kỳ vọng là:

\[
\mathbb{E}[c]
=
1\left(1-\frac1n\right)
+n\left(\frac1n\right)
=2-\frac1n
=O(1).
\]

Dù vậy, có xác suất \(1/n\) thao tác vẫn tốn \(n\) đơn vị. Không thể từ kỳ vọng \(O(1)\) suy ra cận xấu nhất \(O(1)\).

## 8. Bảo đảm kỳ vọng cho toàn bộ quá trình

Một phân tích có thể trực tiếp chứng minh:

\[
\mathbb{E}[C(\sigma)]\le F(m,n_0).
\]

Đây là bảo đảm cho tổng chi phí kỳ vọng. Nếu có cận kỳ vọng từng bước phù hợp, ta có thể cộng chúng như ở phần trước. Nhưng đôi khi cấu trúc phụ thuộc của thuật toán khiến cách phân tích tổng thể thuận tiện hơn.

Cần phân biệt:

- **Kỳ vọng cho một thao tác:** trung bình chi phí của một bước theo mô hình xác suất.
- **Kỳ vọng cho cả chuỗi:** trung bình tổng chi phí của \(m\) bước.
- **Khấu hao:** cận tổng cho mọi chuỗi thao tác hợp lệ, không cần lấy trung bình theo xác suất.

Một thuật toán có thể có chi phí khấu hao \(O(1)\) mỗi thao tác ngay cả khi hoàn toàn xác định. Một thuật toán khác có thể có chi phí kỳ vọng \(O(1)\) mỗi thao tác nhờ ngẫu nhiên. Hai kết luận này dựa trên hai loại lập luận khác nhau.

### 8.1. Khi chuỗi thao tác phụ thuộc vào kết quả ngẫu nhiên

Trong cấu trúc dữ liệu ngẫu nhiên, người dùng có thể chọn thao tác tiếp theo dựa trên những kết quả đã quan sát. Khi đó, chỉ chứng minh kỳ vọng cho một thao tác trên trạng thái ban đầu cố định có thể chưa đủ.

Một cách phát biểu mạnh hơn là chứng minh cận kỳ vọng có điều kiện cho mọi lịch sử hợp lệ. Nếu:

\[
\mathbb{E}[c_i\mid\mathcal H_{i-1}]\le a
\]

với \(\mathcal H_{i-1}\) là toàn bộ lịch sử trước thao tác thứ \(i\), thì tổng kỳ vọng vẫn không vượt quá \(am\). Nếu cận chỉ đúng cho một chuỗi cố định được chọn trước, phải công bố giới hạn đó và không mở rộng kết luận sang mọi chiến lược chọn thao tác thích nghi.

## 9. Bảo đảm xác suất cao cho toàn quá trình

Một cận kỳ vọng không cho biết xác suất tổng chi phí vượt một ngưỡng cụ thể là bao nhiêu. Trong một số hệ thống, ta cần một bảo đảm xác suất cao:

\[
\Pr(C(\sigma)\le F(m,n,\delta))\ge1-\delta,
\]

trong đó \(\delta\) là xác suất thất bại cho phép.

Phát biểu này nói rằng với xác suất ít nhất \(1-\delta\), tổng chi phí nằm dưới ngưỡng \(F\). Nó khác với phát biểu kỳ vọng:

\[
\mathbb{E}[C(\sigma)]\le F.
\]

Một kỳ vọng nhỏ không tự động cho xác suất vượt ngưỡng rất nhỏ. Muốn có cận xác suất cao, thường cần thêm thông tin về phân phối, tính độc lập, mức phụ thuộc hoặc giới hạn của từng biến ngẫu nhiên.

### 9.1. Dùng Markov để có một cận xác suất đơn giản

Nếu \(C\ge0\), bất đẳng thức Markov cho:

\[
\Pr(C\ge t)\le\frac{\mathbb{E}[C]}{t}
\qquad(t>0).
\]

Nếu \(\mathbb{E}[C]\le am\), chọn \(t=am/\delta\) thì:

\[
\Pr\left(C\ge\frac{am}{\delta}\right)\le\delta.
\]

Đây là một bảo đảm xác suất cao suy ra từ kỳ vọng, nhưng có thể khá lỏng. Để có ngưỡng gần kỳ vọng hơn với xác suất thất bại rất nhỏ, thường cần các cận mạnh hơn và giả thiết tương ứng.

### 9.2. Không nhầm xác suất cao với mọi trường hợp

Bảo đảm xác suất cao vẫn cho phép một tập trường hợp hiếm có chi phí vượt ngưỡng. Nếu hệ thống cần giới hạn tuyệt đối cho độ trễ từng yêu cầu, một bảo đảm xác suất cao có thể chưa đáp ứng yêu cầu.

Cần nêu rõ xác suất thất bại áp dụng cho:
- Một thao tác riêng lẻ.
- Tổng chi phí của cả phiên.
- Tất cả thao tác trong một khoảng thời gian.
- Một chuỗi cố định hay mọi chuỗi có thể được chọn theo lịch sử.

## 10. Bảo đảm độ trễ và thông lượng

Trong hệ thống phục vụ yêu cầu, người dùng thường quan tâm đến cả thời gian chờ của một yêu cầu lẫn số yêu cầu hoàn thành trong một khoảng thời gian.

- **Độ trễ (latency):** thời gian một yêu cầu hoặc một thao tác cần để hoàn thành.
- **Thông lượng (throughput):** số yêu cầu hoặc thao tác hoàn thành trên một đơn vị thời gian.
- **Tổng thời gian phiên:** thời gian hoàn thành cả chuỗi hoặc lô yêu cầu.

Một cấu trúc dữ liệu có chi phí khấu hao \(O(1)\) mỗi thao tác có thể có thông lượng trung bình tốt, nhưng vẫn có một thao tác mở rộng mảng tốn \(\Theta(n)\). Nếu thao tác đó nằm trên đường xử lý yêu cầu đồng bộ, người dùng có thể cảm nhận một lần chậm đột biến.

Khi cần bảo đảm thời gian thực hoặc giới hạn độ trễ đuôi, phải phân tích chi phí lớn nhất hoặc phân vị độ trễ, không chỉ tổng chi phí khấu hao.

Ví dụ, nếu một phiên có \(m\) yêu cầu và tổng thời gian là \(O(m)\), thời gian trung bình mỗi yêu cầu là \(O(1)\). Tuy nhiên, kết quả này không bảo đảm mọi yêu cầu đều hoàn tất trong thời gian hằng số.

## 11. Bảo đảm cho bộ nhớ và I/O trong một chuỗi

Sự khác biệt giữa từng thao tác và toàn quá trình không chỉ áp dụng cho thời gian.

### 11.1. Bộ nhớ

Cần phân biệt:

- Bộ nhớ phụ trợ được dùng trong một thao tác.
- Bộ nhớ đỉnh trong một thao tác.
- Bộ nhớ đỉnh của toàn phiên.
- Tổng lượng bộ nhớ được cấp phát trong toàn phiên.

Một thao tác có thể cấp phát một vùng nhớ lớn rồi giải phóng ngay. Tổng lượng cấp phát có thể lớn dù bộ nhớ đỉnh thấp. Ngược lại, nhiều vùng nhỏ tồn tại đồng thời có thể làm bộ nhớ đỉnh tăng cao.

Bảo đảm \(O(1)\) bộ nhớ phụ trợ cho từng thao tác không nhất thiết kéo theo bộ nhớ toàn phiên \(O(1)\), nếu các thao tác tích lũy dữ liệu mà không giải phóng. Phải xác định chính xác trạng thái nào được giữ qua các bước.

### 11.2. I/O

Một thao tác có thể thực hiện một lần đọc khối, nhưng toàn bộ phiên có thể đọc hàng triệu khối. Nếu chi phí mỗi thao tác được chặn bởi \(g(B,M)\), tổng I/O của \(m\) thao tác được chặn bằng tổng các cận từng bước, miễn là các tham số và trạng thái đã được mô tả đúng.

Với bộ đệm, một thao tác logic có thể không phát sinh I/O ngay; nhiều thao tác được gom thành một lần ghi khối. Khi đó cần phân biệt số thao tác logic, số lần gọi I/O và số khối thực sự truyền trong cả phiên.

### 11.3. Xử lý song song

Trong thuật toán song song, cần tách tổng công việc (work) khỏi thời gian hoàn thành (span hoặc thời gian song song). Một cận cho công việc của mỗi tác vụ không tự động cho cận thời gian toàn hệ thống nếu có tranh chấp tài nguyên, đồng bộ hoặc giao tiếp.

Tương tự, một bảo đảm tổng work \(O(m)\) không nói rằng độ trễ của mọi yêu cầu là \(O(1)\). Phải chỉ rõ đại lượng được cộng và đại lượng được tối ưu.

## 12. So sánh các loại bảo đảm

| Loại bảo đảm | Phát biểu điển hình | Có cho phép một thao tác đắt? | Cơ sở |
|---|---|---|---|
| Xấu nhất từng thao tác | \(c_i\le g(n_i)\) với mọi thao tác | Có, nếu \(g(n_i)\) lớn; nhưng bị chặn theo \(g\) | Mọi trạng thái và thao tác hợp lệ |
| Xấu nhất toàn chuỗi | \(C(\sigma)\le F(m,n_0)\) cho mọi chuỗi | Có | Mọi chuỗi hợp lệ |
| Khấu hao | \(C(\sigma)=O(m)\) cho mọi chuỗi từ trạng thái ban đầu | Có, có thể rất đắt | Chứng minh tổng hợp, kế toán hoặc thế năng |
| Kỳ vọng từng thao tác | \(\mathbb E[c_i]\le g(n_i)\) | Có, do các trường hợp hiếm | Phân phối xác suất đã nêu |
| Kỳ vọng toàn chuỗi | \(\mathbb E[C(\sigma)]\le F(m,n_0)\) | Có | Kỳ vọng trên toàn quá trình |
| Xác suất cao | \(\Pr(C(\sigma)\le F)\ge1-\delta\) | Có, trong xác suất thất bại \(\delta\) | Cận xác suất và giả thiết phân phối |
| Độ trễ tối đa | \(c_i\le L_{\max}\) cho mọi yêu cầu | Không vượt quá ngưỡng đã nêu | Cận từng thao tác hoặc giới hạn hệ thống |

Các phát biểu có thể cùng đúng cho một thuật toán, nhưng chúng không thể thay thế nhau. Khi công bố kết quả, hãy viết rõ loại bảo đảm và lượng từ tương ứng: “với mọi thao tác”, “với mọi chuỗi”, “theo kỳ vọng” hoặc “với xác suất ít nhất”.

## 13. Cách đọc một tuyên bố “O(1) mỗi thao tác”

Cụm từ “\(O(1)\) mỗi thao tác” có thể mang nhiều ý nghĩa:

1. **Xấu nhất từng thao tác:** mọi thao tác riêng lẻ đều tốn nhiều nhất một hằng số.
2. **Khấu hao:** tổng chi phí của mọi chuỗi \(m\) thao tác là \(O(m)\).
3. **Kỳ vọng:** chi phí kỳ vọng của thao tác là hằng số theo mô hình xác suất.
4. **Trung bình thực nghiệm:** số đo trung bình trên một tập thử nghiệm cụ thể gần như hằng số.

Bốn phát biểu này có sức mạnh và phạm vi khác nhau. Một báo cáo nghiêm túc cần chỉ rõ nó đang dùng ý nghĩa nào.

Ví dụ, với mảng động:

- “Thêm phần tử có thời gian xấu nhất \(O(1)\)” là sai khi tính cả chi phí sao chép lúc mở rộng.
- “Thêm phần tử có chi phí khấu hao \(O(1)\)” là đúng với chiến lược tăng dung lượng gấp đôi và điều kiện bắt đầu đã nêu.
- “Thời gian trung bình đo được gần hằng số” chỉ mô tả tập thử nghiệm, chưa phải chứng minh khấu hao hoặc kỳ vọng.

## 14. Quy trình xây dựng một bảo đảm rõ ràng

Khi phân tích một thuật toán xử lý chuỗi thao tác, hãy làm theo trình tự:

1. **Xác định thao tác và trạng thái.** Mô tả các loại thao tác, trạng thái trước/sau và điều kiện hợp lệ.
2. **Chọn tài nguyên.** Đếm phép toán, thời gian, bộ nhớ, I/O, work hay span.
3. **Định nghĩa chi phí từng bước.** Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\).
4. **Chọn phạm vi bảo đảm.** Cần giới hạn từng thao tác, tổng chuỗi, kỳ vọng, xác suất cao hay độ trễ đỉnh?
5. **Nêu lượng từ và giả định.** Chuỗi có thể là bất kỳ chuỗi hợp lệ hay được chọn trước? Có ngẫu nhiên không? Có đối thủ thích nghi không?
6. **Chứng minh cận từng bước nếu có.** Nếu \(c_i\le g(n_i)\), cộng các cận để có tổng.
7. **Nếu dùng khấu hao, chứng minh tổng trực tiếp.** Chọn phương pháp tổng hợp, kế toán hoặc thế năng và kiểm tra điều kiện ban đầu.
8. **Nếu dùng kỳ vọng, nêu nguồn ngẫu nhiên.** Kiểm tra kỳ vọng có điều kiện khi chuỗi thao tác phụ thuộc lịch sử.
9. **Nếu dùng xác suất cao, nêu \(\delta\).** Trình bày ngưỡng và xác suất thất bại.
10. **Báo cáo cả tổng và đỉnh khi cần.** Không dùng chi phí trung bình để thay cho giới hạn độ trễ từng thao tác.

## 15. Những lỗi thường gặp

- **Suy ra từng thao tác \(O(1)\) từ tổng \(O(m)\).** Một số thao tác vẫn có thể rất đắt.
- **Suy ra tổng \(O(m)\) chỉ từ một thao tác trung bình trong một lần chạy.** Cần chứng minh cho mọi chuỗi hoặc nêu rõ phân phối xác suất.
- **Nhầm khấu hao với kỳ vọng.** Khấu hao là cận tổng cho mọi chuỗi hợp lệ; kỳ vọng lấy trung bình theo ngẫu nhiên.
- **Bỏ qua trạng thái ban đầu.** Cận tổng có thể chứa thêm chi phí hoặc thế năng ban đầu.
- **Không tính số lần thao tác đắt.** Một thao tác đắt hiếm khi có thể vẫn làm tổng chi phí lớn nếu số lần xuất hiện chưa được chặn.
- **Dùng tính tuyến tính của kỳ vọng mà quên điều kiện.** Tổng kỳ vọng cộng được, nhưng phải xác định đúng phân phối và cách chuỗi được chọn.
- **Đánh đồng kỳ vọng với xác suất cao.** Kỳ vọng nhỏ không tự bảo đảm mọi lần chạy hoặc hầu hết phiên đều dưới một ngưỡng cụ thể.
- **Bỏ qua độ trễ đỉnh.** Một phiên có tổng thời gian tuyến tính vẫn có thể chứa một yêu cầu chậm.
- **Trộn các loại tài nguyên.** Tổng số phép toán, bộ nhớ đỉnh, số lần I/O và thời gian đồng hồ thực là các đại lượng khác nhau.
- **Không nêu mô hình đối thủ.** Bảo đảm cho chuỗi cố định có thể không áp dụng cho chuỗi được chọn thích nghi theo kết quả ngẫu nhiên.
- **Báo cáo số đo thực nghiệm như một định lý.** Trung bình của một tập thử nghiệm không chứng minh cận cho mọi chuỗi hoặc mọi đầu vào.

## 16. Bài tập tự kiểm tra

### Bài 1: Tổng tuyến tính có suy ra từng thao tác hằng số không?

Một chuỗi gồm \(m\) thao tác có tổng chi phí \(C(\sigma)=O(m)\). Có thể kết luận mọi thao tác trong chuỗi có chi phí \(O(1)\) không?

**Lời giải.** Không. Ví dụ có \(m-1\) thao tác chi phí 1 và một thao tác chi phí \(m\). Tổng chi phí là \(2m-1=O(m)\), nhưng thao tác cuối có chi phí \(\Theta(m)\). Cận tổng không phải cận từng thao tác.

### Bài 2: Từ cận từng thao tác sang cận toàn chuỗi

Mỗi thao tác trong một chuỗi có chi phí xấu nhất \(O(\log n)\), và trạng thái luôn có kích thước không quá \(n\). Hãy tìm cận tổng cho \(m\) thao tác.

**Lời giải.** Mỗi thao tác tốn \(O(\log n)\), nên:

\[
C(\sigma)=\sum_{i=1}^{m}c_i=O(m\log n).
\]

Đây là cận tổng xấu nhất của chuỗi.

### Bài 3: Mảng động

Một mảng động tăng dung lượng gấp đôi khi đầy. Vì sao thao tác thêm có thể tốn \(\Theta(n)\), nhưng \(m\) lần thêm liên tiếp chỉ tốn \(O(m)\)?

**Lời giải.** Khi mảng đầy với \(n\) phần tử, lần thêm tiếp theo phải sao chép \(n\) phần tử nên chi phí riêng lẻ là \(\Theta(n)\). Nhưng các lần mở rộng xảy ra ở dung lượng 1, 2, 4, 8, ...; tổng số phần tử được sao chép nhỏ hơn một cấp số nhân có tổng \(O(m)\). Cộng thêm \(m\) lần ghi phần tử mới, tổng là \(O(m)\), tức chi phí khấu hao \(O(1)\) mỗi lần thêm.

### Bài 4: Khấu hao hay kỳ vọng?

Một thuật toán xác định có một thao tác thỉnh thoảng rất đắt, nhưng mọi chuỗi \(m\) thao tác đều có tổng chi phí \(O(m)\). Đây là loại bảo đảm nào?

**Lời giải.** Đây là bảo đảm khấu hao. Nó áp dụng cho mọi chuỗi thao tác hợp lệ theo điều kiện ban đầu và không cần giả định xác suất.

### Bài 5: Kỳ vọng từng bước

Với mọi bước \(i\), biết \(\mathbb E[c_i]\le5\). Hãy chặn kỳ vọng tổng chi phí của \(m\) thao tác. Có cần các \(c_i\) độc lập không?

**Lời giải.**

\[
\mathbb E\left[\sum_{i=1}^{m}c_i\right]
=\sum_{i=1}^{m}\mathbb E[c_i]
\le5m.
\]

Không cần các chi phí độc lập để dùng tính tuyến tính của kỳ vọng. Tuy nhiên, nếu chuỗi thao tác được chọn thích nghi, phải bảo đảm các cận kỳ vọng từng bước vẫn đúng dưới điều kiện lịch sử tương ứng.

### Bài 6: Tổng kỳ vọng và xác suất cao

Biết tổng chi phí \(C\ge0\) có kỳ vọng không quá \(100\). Dùng Markov để chặn xác suất \(C\ge1000\).

**Lời giải.**

\[
\Pr(C\ge1000)
\le\frac{\mathbb E[C]}{1000}
\le\frac{100}{1000}=0.1.
\]

Đây là một cận xác suất, không phải xác suất chính xác. Nó cũng không chứng minh \(C\le1000\) trong mọi lần chạy.

### Bài 7: Chọn bảo đảm cho hệ thống tương tác

Một cấu trúc dữ liệu có chi phí khấu hao \(O(1)\) mỗi thao tác, nhưng một lần mở rộng có thể sao chép hàng triệu phần tử. Nếu hệ thống cần giới hạn thời gian chờ của từng yêu cầu, bảo đảm khấu hao đã đủ chưa?

**Lời giải.** Chưa. Khấu hao giới hạn tổng chi phí của chuỗi và hỗ trợ thông lượng trung bình. Nó không giới hạn chi phí lớn nhất của một thao tác. Cần một cận độ trễ từng thao tác, hoặc một thiết kế phân bổ việc mở rộng qua nhiều bước, hoặc một cơ chế khác đáp ứng yêu cầu độ trễ.

## 17. Kết luận

Bảo đảm cho từng thao tác và bảo đảm cho toàn bộ quá trình là hai cách nhìn khác nhau về chi phí. Cận xấu nhất từng thao tác kiểm soát độ trễ của mỗi bước; cận tổng kiểm soát lượng công việc của cả chuỗi. Phân tích khấu hao chứng minh cận tổng cho mọi chuỗi hợp lệ, còn phân tích kỳ vọng lấy trung bình theo một mô hình xác suất. Bảo đảm xác suất cao bổ sung thông tin về khả năng vượt ngưỡng, trong khi độ trễ tối đa phục vụ các yêu cầu cần phản hồi có giới hạn.

Khi báo cáo một kết quả, hãy nêu rõ chi phí nào được đo, bảo đảm áp dụng cho một thao tác hay toàn chuỗi, chuỗi được chọn ra sao và giả định xác suất nào đang được dùng. Một cận trung bình tốt không thay thế cận độ trễ đỉnh; một cận kỳ vọng không thay thế bảo đảm xấu nhất; và một cận khấu hao không có nghĩa mọi thao tác đều rẻ. Phân biệt đúng các phạm vi này giúp đánh giá thuật toán chính xác hơn và chọn được bảo đảm phù hợp với mục tiêu hệ thống.
