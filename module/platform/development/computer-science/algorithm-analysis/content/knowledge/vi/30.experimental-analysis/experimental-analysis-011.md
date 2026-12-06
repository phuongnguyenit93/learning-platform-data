# Đồ thị log–log và giới hạn của suy ra số mũ từ dữ liệu

Đồ thị log–log là công cụ thường dùng để quan sát cách thời gian chạy, bộ nhớ hoặc một đại lượng đo được tăng theo kích thước đầu vào. Nếu dữ liệu tuân theo quy luật lũy thừa \(T(n)=a n^k\), việc lấy log hai trục biến quan hệ đó thành đường thẳng có độ dốc \(k\). Vì vậy, độ dốc có thể được dùng để ước lượng một số mũ tăng trưởng từ thực nghiệm.

Tuy nhiên, độ dốc đo được chỉ mô tả dữ liệu trong miền kích thước và điều kiện thí nghiệm đã quan sát. Nó không tự chứng minh thuật toán có độ phức tạp tiệm cận \(O(n^k)\), cũng không bảo đảm cùng một số mũ sẽ xuất hiện khi kích thước tăng xa hơn. Hằng số, số hạng cộng, chuyển pha do bộ nhớ đệm, chi phí khởi động, I/O, nhiễu đo và việc chọn sai mô hình đều có thể làm thay đổi độ dốc.

Bài học thuộc chương **Phân tích thực nghiệm** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Đồ thị log–log là một cách nối dữ liệu đo với giả thuyết về tốc độ tăng, nhưng kết luận thực nghiệm phải được đặt cạnh mô hình lý thuyết và giới hạn của môi trường đo.

## 1. Đồ thị log–log là gì?

Một đồ thị log–log dùng thang logarit cho cả trục hoành và trục tung. Trong phân tích thuật toán, trục hoành thường biểu diễn kích thước đầu vào \(n\), còn trục tung biểu diễn một đại lượng dương như:

- Thời gian chạy \(T(n)\).
- Bộ nhớ sử dụng \(M(n)\).
- Số phép toán được đếm.
- Số lần truy cập đĩa hoặc lượng dữ liệu truyền.
- Một đại lượng chi phí khác được đo theo cùng quy trình.

Thay vì đặt điểm \((n,T(n))\) trên hai trục tuyến tính, ta biểu diễn:

\[
(\log n,\log T(n)).
\]

Trên đồ thị, khoảng cách bằng nhau biểu thị các tỷ lệ bằng nhau. Ví dụ, từ \(n=100\) lên \(n=200\) và từ \(n=1000\) lên \(n=2000\) đều là tăng gấp đôi, nên có cùng khoảng cách theo trục logarit.

Điều này phù hợp với việc nghiên cứu tốc độ tăng: thuật toán thường được so sánh theo cách chi phí nhân lên bao nhiêu khi kích thước đầu vào tăng theo một tỷ lệ.

## 2. Vì sao quy luật lũy thừa tạo thành đường thẳng?

Giả sử đại lượng cần đo tuân theo:

\[
T(n)=a n^k,
\]

với \(a>0\), \(n>0\), và \(k\) là số mũ.

Lấy logarit hai vế:

\[
\log T(n)=\log(a n^k).
\]

Dùng quy tắc logarit:

\[
\boxed{\log T(n)=\log a+k\log n.}
\]

Đặt:

\[
x=\log n,\qquad y=\log T(n),
\]

ta được:

\[
y=\beta_0+kx,\qquad \beta_0=\log a.
\]

Đây là phương trình đường thẳng. Độ dốc bằng \(k\), còn tung độ gốc bằng \(\log a\).

Vì vậy:

- Đường gần nằm ngang gợi ý tốc độ tăng chậm trong miền đo.
- Đường có độ dốc gần 1 gợi ý quy luật gần tuyến tính.
- Độ dốc gần 2 gợi ý quy luật gần bậc hai.
- Độ dốc gần 3 gợi ý quy luật gần bậc ba.

Đây là cách diễn giải mô tả. Muốn kết luận về độ phức tạp tiệm cận cần thêm phân tích thuật toán hoặc một chứng minh phù hợp.

## 3. Độ dốc không phụ thuộc cơ số logarit

Ta có thể dùng log cơ số 10, log tự nhiên \(\ln\), hoặc một cơ số \(b>1\). Nếu cả hai trục dùng cùng một cơ số, độ dốc của đường lũy thừa vẫn bằng \(k\).

Ví dụ:

\[
\log_b T(n)=\log_b a+k\log_b n.
\]

Do đó:

\[
\text{slope}=k.
\]

Đổi cơ số làm thay đổi tọa độ và tung độ gốc theo một hệ số, nhưng không làm thay đổi số mũ.

Khi trình bày kết quả, cần ghi cơ số log hoặc ghi rõ phần mềm sử dụng log tự nhiên. Điều này đặc biệt quan trọng khi so sánh hệ số chặn, nhưng không làm thay đổi cách diễn giải độ dốc.

## 4. Độ dốc từ hai điểm

Với hai phép đo dương \((n_1,T_1)\) và \((n_2,T_2)\), độ dốc trên đồ thị log–log là:

\[
\hat k=
\frac{\log T_2-\log T_1}
{\log n_2-\log n_1}.
\]

Rút gọn:

\[
\boxed{
\hat k=\frac{\log(T_2/T_1)}{\log(n_2/n_1)}.
}
\]

Đây là số mũ hiệu dụng giữa hai kích thước đã đo.

Nếu kích thước tăng gấp đôi, \(n_2=2n_1\), và thời gian tăng gấp bốn, \(T_2=4T_1\), thì:

\[
\hat k=\frac{\log4}{\log2}=2.
\]

Nếu thời gian tăng gấp đôi khi kích thước tăng gấp đôi, độ dốc bằng 1. Nếu thời gian gần như không đổi, độ dốc gần 0.

Ước lượng từ hai điểm rất nhạy với nhiễu đo. Một phép đo chậm bất thường có thể làm thay đổi đáng kể độ dốc. Khi có nhiều kích thước, nên dùng hồi quy và báo độ không chắc chắn.

## 5. Độ dốc cục bộ

Trong dữ liệu thực nghiệm, quan hệ thường không phải một đường thẳng hoàn hảo. Có thể tính độ dốc giữa hai điểm liên tiếp:

\[
\hat k_i=
\frac{\log T(n_{i+1})-\log T(n_i)}
{\log n_{i+1}-\log n_i}.
\]

Đây là độ dốc cục bộ theo khoảng kích thước đó.

Nếu các \(\hat k_i\) gần nhau, dữ liệu phù hợp hơn với một quy luật lũy thừa đơn trong miền đo. Nếu chúng tăng hoặc giảm có hệ thống, có thể:

- Thuật toán đang chuyển từ một chế độ hoạt động sang chế độ khác.
- Một số hạng cộng hoặc hằng số còn chi phối.
- Dữ liệu chưa đạt miền tăng trưởng ổn định.
- Phần cứng hoặc hệ thống lưu trữ đang tạo ra một ngưỡng hiệu năng.
- Mô hình lũy thừa đơn không phù hợp.

Độ dốc cục bộ giúp phát hiện đường cong mà một đường hồi quy duy nhất có thể che khuất.

## 6. Ví dụ dữ liệu có số mũ 1,5

Giả sử một chương trình có thời gian theo mô hình minh họa:

\[
T(n)=0.01n^{1.5}
\]

với thời gian đo tính theo một đơn vị quy ước.

| Kích thước \(n\) | \(T(n)\) theo mô hình |
|---:|---:|
| 100 | 10 |
| 200 | 28,28 |
| 400 | 80 |
| 800 | 226,27 |
| 1600 | 640 |

Khi \(n\) tăng gấp đôi:

\[
\frac{T(2n)}{T(n)}=2^{1.5}\approx2.828.
\]

Vì vậy, trên đồ thị log–log, các điểm nằm trên một đường thẳng có độ dốc 1,5.

Trong thí nghiệm thật, thời gian không nhất thiết khớp chính xác các giá trị này. Nhiễu hệ thống, độ phân giải đồng hồ và chi phí cố định có thể khiến các điểm lệch khỏi đường thẳng. Mục tiêu của phân tích là đánh giá mức độ phù hợp và độ bất định, không ép dữ liệu phải khớp một số mũ đã chọn trước.

## 7. Ước lượng số mũ bằng hồi quy tuyến tính

Với nhiều phép đo \((n_i,T_i)\), đặt:

\[
x_i=\ln n_i,\qquad y_i=\ln T_i.
\]

Khớp mô hình:

\[
y_i=\beta_0+\beta_1x_i+\epsilon_i.
\]

Ước lượng bình phương tối thiểu thông thường cho độ dốc:

\[
\boxed{
\hat\beta_1=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sum_i(x_i-\bar x)^2}.
}
\]

Ước lượng tung độ gốc:

\[
\hat\beta_0=\bar y-\hat\beta_1\bar x.
\]

Số mũ thực nghiệm ước lượng là:

\[
\hat k=\hat\beta_1.
\]

Hằng số chặn của mô hình lũy thừa là:

\[
\hat a=e^{\hat\beta_0}
\]

khi dùng log tự nhiên.

Hồi quy sử dụng tất cả điểm đo và ít nhạy với một điểm đơn lẻ hơn cách tính từ hai điểm, nhưng vẫn phụ thuộc vào mô hình, phân phối sai số và chất lượng dữ liệu.

## 8. Cần hiểu hồi quy trên log đang giả định điều gì

Khi khớp:

\[
\ln T=\beta_0+k\ln n+\epsilon,
\]

ta đang mô hình hóa sai số cộng trên thang log. Trên thang thời gian gốc, điều này tương ứng gần với nhiễu nhân:

\[
T(n)=a n^k e^\epsilon.
\]

Vì vậy hồi quy log–log thường phù hợp khi sai số mang tính tỷ lệ, chẳng hạn phép đo có thể lệch vài phần trăm.

Nếu sai số chủ yếu là cộng một lượng thời gian gần cố định, mô hình trên thang log có thể không phù hợp. Phép biến đổi log cũng làm thay đổi trọng số tương đối của các quan sát: chênh lệch 1 ms có ý nghĩa rất khác ở phép đo 2 ms so với phép đo 2 giây.

Không nên chọn hồi quy log–log chỉ vì đồ thị nhìn thẳng. Hãy xem xét cơ chế tạo nhiễu, thang đo và câu hỏi cần trả lời.

## 9. Đọc tung độ gốc và hằng số chặn

Trong mô hình:

\[
\log T=\log a+k\log n,
\]

tung độ gốc biểu diễn \(\log a\). Hằng số \(a\) phụ thuộc đơn vị thời gian, thiết bị, cách triển khai và các hệ số cố định.

Nếu đổi thời gian từ giây sang mili giây, \(a\) thay đổi một nghìn lần, nhưng độ dốc \(k\) không đổi. Vì vậy độ dốc thường hữu ích hơn khi so sánh dạng tăng trưởng giữa các phép đo có đơn vị khác nhau.

Tuy nhiên, không nên bỏ qua hằng số chặn. Khi kích thước còn nhỏ, chi phí khởi động, gọi hàm, cấp phát bộ nhớ hoặc khởi tạo môi trường có thể chiếm phần lớn thời gian. Hằng số chặn và số hạng cộng có thể quyết định hiệu năng thực tế trong miền kích thước mà ứng dụng đang sử dụng.

## 10. Số hạng cộng làm thay đổi độ dốc quan sát

Giả sử thời gian thực tế là:

\[
T(n)=a n^k+b,
\]

với \(a,b>0\).

Độ dốc log–log tức thời được định nghĩa:

\[
k_{\mathrm{local}}(n)
=\frac{d\ln T(n)}{d\ln n}
=\frac{nT'(n)}{T(n)}.
\]

Vì:

\[
T'(n)=ak n^{k-1},
\]

nên:

\[
\boxed{
k_{\mathrm{local}}(n)
=\frac{ak n^k}{an^k+b}.
}
\]

Khi \(n\) nhỏ và \(b\) chi phối, độ dốc gần 0. Khi \(n\) đủ lớn để \(an^k\) chi phối, độ dốc tiến tới \(k\).

Do đó một thuật toán có thành phần tăng trưởng bậc hai có thể trông gần hằng số hoặc tuyến tính ở miền kích thước nhỏ nếu chi phí cố định lớn. Ngược lại, việc đo ở miền quá hẹp có thể làm ta suy ra số mũ sai.

## 11. Nhiều số hạng tăng trưởng cùng tồn tại

Giả sử:

\[
T(n)=a n^p+b n^q,\qquad a,b>0,\quad p>q.
\]

Độ dốc cục bộ:

\[
k_{\mathrm{local}}(n)
=\frac{apn^p+bqn^q}{an^p+bn^q}.
\]

Đây là trung bình có trọng số của \(p\) và \(q\), với trọng số phụ thuộc vào kích thước. Khi \(n\) tăng đủ lớn, số hạng \(an^p\) chi phối và độ dốc tiến tới \(p\).

Ở kích thước nhỏ, số hạng bậc thấp có thể chi phối nên độ dốc quan sát gần \(q\). Dữ liệu có thể cho thấy độ dốc tăng dần dù thuật toán không thay đổi.

Điều này giải thích vì sao một đường thẳng duy nhất không phải lúc nào cũng mô tả toàn bộ miền kích thước.

## 12. Hàm \(n\log n\) không có số mũ cố định trên đồ thị log–log

Xét:

\[
T(n)=a n\log n.
\]

Lấy log tự nhiên:

\[
\ln T(n)=\ln a+\ln n+\ln\ln n.
\]

Độ dốc cục bộ là:

\[
\boxed{
k_{\mathrm{local}}(n)=1+\frac{1}{\ln n}.
}
\]

Độ dốc lớn hơn 1 với \(n>1\), nhưng giảm dần và tiến tới 1 khi \(n\) tăng.

Trong miền dữ liệu hữu hạn, một thuật toán \(O(n\log n)\) có thể tạo ra độ dốc thực nghiệm lớn hơn 1 đáng kể. Nếu chỉ nhìn độ dốc, ta có thể nhầm nó với một quy luật \(n^{1.2}\) hoặc \(n^{1.3}\) trong miền đo.

Tương tự, với:

\[
T(n)=a n^k(\log n)^q,
\]

độ dốc cục bộ theo log tự nhiên là:

\[
k_{\mathrm{local}}(n)=k+\frac{q}{\ln n}.
\]

Số mũ hiệu dụng có thể khác \(k\) ở kích thước hữu hạn, dù giới hạn dài hạn tiến về \(k\).

## 13. Hàm mũ và cách nhìn trên đồ thị log–log

Xét:

\[
T(n)=a c^n,\qquad c>1.
\]

Lấy log:

\[
\ln T(n)=\ln a+n\ln c.
\]

Đây là đường thẳng nếu vẽ \(\ln T\) theo \(n\), nhưng không phải đường thẳng theo \(\ln n\). Trên đồ thị log–log, hàm mũ thường cong lên mạnh.

Điều này hữu ích để phân biệt một quy luật lũy thừa với một quy luật hàm mũ, nhưng chỉ khi miền đo đủ rộng và dữ liệu chưa bị giới hạn bởi timeout hoặc tài nguyên.

Một tập dữ liệu nhỏ có thể khiến đường cong trông gần thẳng. Vì vậy phải so sánh các mô hình ứng viên thay vì dựa vào hình dạng trực quan đơn thuần.

## 14. Đường thẳng trên đồ thị log–log không chứng minh độ phức tạp tiệm cận

Một số lượng hữu hạn điểm luôn có thể được mô tả gần đúng bằng nhiều hàm khác nhau. Ví dụ, trên miền \(n\in[100,1000]\), một hàm \(n\log n\), một hàm \(n^{1.2}\) và một hàm có chuyển tiếp có thể cho giá trị gần nhau.

Độ phức tạp tiệm cận nói về hành vi khi \(n\to\infty\). Thí nghiệm chỉ quan sát một miền hữu hạn:

\[
n_{\min}\le n\le n_{\max}.
\]

Do đó:

- Độ dốc ước lượng là đặc tính của miền đo và mô hình hồi quy.
- Nó không phải chứng minh cho mọi kích thước đầu vào.
- Nó không thay thế phân tích vòng lặp, hệ thức truy hồi hoặc chứng minh cận.
- Nó không xác định chắc chắn worst-case nếu dữ liệu đo chỉ là đầu vào ngẫu nhiên hoặc đầu vào thuận lợi.

Kết luận phù hợp là “trong miền đo, dữ liệu tương thích với số mũ hiệu dụng khoảng \(k\)”, không phải “đã chứng minh thuật toán có độ phức tạp \(O(n^k)\)”.

## 15. Miền kích thước và hiệu ứng hữu hạn

Miền kích thước cần được báo cáo cùng với số mũ. Một ước lượng \(\hat k=1.8\) từ \(n=20\) đến \(n=500\) có ý nghĩa khác với cùng ước lượng từ \(n=10^5\) đến \(n=10^7\).

Kích thước nhỏ có thể bị chi phối bởi:

- Chi phí khởi động.
- Khởi tạo cấu trúc dữ liệu.
- JIT hoặc biên dịch.
- Bộ nhớ đệm.
- Chi phí gọi hàm và cấp phát.

Kích thước lớn có thể bị chi phối bởi:

- Thiếu RAM và paging.
- Cache miss.
- Băng thông bộ nhớ.
- I/O đĩa hoặc mạng.
- Giới hạn băng thông hoặc số lõi.
- Thời gian thu gom rác.

Hai miền có thể có độ dốc khác nhau dù mã nguồn và thuật toán không thay đổi. Đây là hành vi thực tế của toàn bộ hệ thống, không nhất thiết là sai sót của phép đo.

## 16. Chuyển pha do bộ nhớ đệm và hệ thống lưu trữ

Một mảng dữ liệu có thể vừa trong cache ở kích thước nhỏ nhưng vượt cache ở kích thước lớn. Khi đó thời gian truy cập bộ nhớ thay đổi rõ rệt.

Tương tự, dữ liệu có thể vừa trong RAM ở một miền nhưng phải dùng bộ nhớ ngoài ở miền lớn hơn. Thời gian có thể tăng đột ngột do paging hoặc I/O.

Trên đồ thị log–log, các chuyển pha này có thể tạo:

- Một đoạn gần thẳng với độ dốc thấp.
- Một vùng gãy hoặc nhảy.
- Một đoạn mới có độ dốc cao hơn.

Không nên gộp tất cả điểm vào một đường hồi quy duy nhất nếu có lý do hệ thống cho thấy hai chế độ hoạt động khác nhau. Hãy báo ngưỡng chuyển pha và mô tả tài nguyên liên quan.

## 17. Chọn kích thước đầu vào theo cấp số nhân

Để quan sát quy luật tăng trưởng, thường chọn kích thước cách nhau theo tỷ lệ, ví dụ:

\[
n,\ 2n,\ 4n,\ 8n,\ 16n,\ldots
\]

hoặc:

\[
n,\ 10n,\ 100n,\ldots
\]

Các điểm này cách đều hoặc gần đều trên trục logarit. Điều đó giúp quan sát sự thay đổi theo tỷ lệ và ước lượng độ dốc.

Tuy nhiên, không nên chọn quá ít điểm. Năm kích thước có thể chưa đủ để phát hiện chuyển pha hoặc độ cong. Cũng không nên tăng kích thước quá nhanh đến mức bỏ qua vùng mà hệ thống đổi chế độ.

Một kế hoạch tốt kết hợp:

- Nhiều điểm trên miền quan tâm.
- Các lần lặp ở mỗi kích thước.
- Một số kích thước gần ngưỡng cache hoặc RAM.
- Miền đủ rộng để phân biệt các mô hình ứng viên.

## 18. Lặp lại phép đo và mô tả biến thiên

Thời gian chạy là đại lượng nhiễu. Cùng một đầu vào có thể có thời gian khác nhau do lịch CPU, hệ điều hành, cache, GC, tải nền hoặc dữ liệu ngẫu nhiên.

Với mỗi kích thước \(n\), nên thực hiện nhiều lần đo:

\[
T_1(n),T_2(n),\ldots,T_r(n).
\]

Có thể báo:

- Trung vị (median), ít nhạy với một số lần chạy bất thường.
- Trung bình (mean), hữu ích khi quan tâm tổng thời gian kỳ vọng.
- Độ lệch chuẩn hoặc khoảng tứ phân vị.
- Khoảng tin cậy hoặc khoảng bootstrap khi phù hợp.

Không nên chỉ báo lần chạy nhanh nhất vì nó thường loại bỏ phần lớn nhiễu theo hướng có lợi và có thể làm kết quả quá lạc quan.

Nếu mục tiêu là dự báo thời gian thực tế, trung vị và phân vị cao có thể hữu ích hơn chỉ một giá trị trung bình.

## 19. Nhiễu nhân và lựa chọn thống kê trên thang log

Giả sử thời gian đo:

\[
T_i(n)=T(n)\cdot Z_i,
\]

trong đó \(Z_i\) là hệ số nhiễu nhân. Lấy log:

\[
\ln T_i(n)=\ln T(n)+\ln Z_i.
\]

Nếu nhiễu nhân có phân phối ổn định, phân tích trên log có thể dễ diễn giải hơn. Trung bình của log tương ứng với log của trung bình nhân, không phải log của trung bình cộng.

Vì:

\[
\exp\left(\frac1r\sum_i\ln T_i\right)
\]

là trung bình nhân của các phép đo.

Nếu cần báo trung bình cộng thời gian, hãy tính trên thang gốc. Nếu khớp hồi quy log, hãy nói rõ thống kê nào được dùng để tạo \(y_i\). Hai lựa chọn có thể cho kết quả khác nhau khi biến thiên lớn.

## 20. Khoảng tin cậy của số mũ

Một ước lượng độ dốc nên đi kèm mức bất định. Trong hồi quy tuyến tính trên log, có thể tính sai số chuẩn của \(\hat\beta_1\) và khoảng tin cậy:

\[
\hat\beta_1\pm t_{\alpha/2,\nu}
\operatorname{SE}(\hat\beta_1),
\]

trong đó \(\nu\) là bậc tự do phù hợp và \(t_{\alpha/2,\nu}\) là phân vị của phân phối t theo mức tin cậy đã chọn.

Khoảng tin cậy chỉ có ý nghĩa khi giả thiết mô hình và sai số phù hợp. Nếu các điểm đo có tương quan, phương sai thay đổi mạnh, hoặc mô hình sai dạng, khoảng tin cậy OLS thông thường có thể quá hẹp.

Có thể dùng bootstrap theo các lần lặp hoặc theo nhóm thí nghiệm để đánh giá độ bất định, nhưng phải lấy mẫu lại đúng đơn vị độc lập. Lấy từng dòng dữ liệu có tương quan như thể chúng độc lập sẽ đánh giá thấp bất định.

## 21. Phương sai thay đổi và trọng số hồi quy

Trên thang log, độ phân tán có thể thay đổi theo kích thước. Ví dụ, kích thước lớn có thể gây ra thời gian chạy biến động mạnh hơn do paging hoặc tải hệ thống.

Nếu phương sai phần dư không đồng nhất, hồi quy OLS vẫn có thể cho ước lượng hệ số trong một số điều kiện, nhưng sai số chuẩn thông thường có thể không đáng tin.

Các lựa chọn:

- Dùng sai số chuẩn vững (robust standard errors).
- Dùng hồi quy có trọng số nếu mô hình phương sai được biện minh.
- Báo độ phân tán theo từng kích thước.
- Dùng bootstrap theo lần chạy hoặc phiên đo.
- Tăng số lần lặp ở vùng biến động cao.

Không nên chọn trọng số chỉ để đường hồi quy trông đẹp hơn. Cần nêu cơ sở của trọng số và mục tiêu thống kê.

## 22. Tương quan giữa các phép đo

Các phép đo không nhất thiết độc lập. Ví dụ, nhiều lần chạy liên tiếp trên cùng máy có thể chịu chung trạng thái nhiệt, tần số CPU hoặc tải nền. Dữ liệu được tạo từ cùng một seed hoặc cùng một bộ dữ liệu cũng có thể tương quan.

Nếu bỏ qua tương quan, khoảng tin cậy có thể quá hẹp và độ chắc chắn của số mũ bị phóng đại.

Có thể giảm vấn đề bằng cách:

- Xáo trộn thứ tự kích thước đo.
- Chạy nhiều phiên độc lập.
- Ghi lại trạng thái hệ thống.
- Dùng seed và bộ dữ liệu được kiểm soát.
- Phân tích theo block hoặc phiên thay vì coi mọi lần đo là độc lập.

Một đồ thị có nhiều điểm không đồng nghĩa có nhiều quan sát độc lập.

## 23. Dữ liệu bằng 0, âm hoặc bị kiểm duyệt

Logarit chỉ xác định với giá trị dương. Nếu thời gian đo bằng 0 do độ phân giải đồng hồ hoặc do bộ đếm làm tròn, không thể đưa trực tiếp vào đồ thị log–log.

Không nên tự ý cộng một hằng số nhỏ \(\epsilon\) vào mọi giá trị rồi coi kết quả là không đổi. Phép cộng đó có thể làm thay đổi độ dốc, đặc biệt ở vùng thời gian nhỏ.

Các lựa chọn tốt hơn:

- Tăng thời gian đo bằng cách lặp thao tác trong một batch.
- Dùng đồng hồ có độ phân giải cao hơn.
- Báo dữ liệu dưới ngưỡng đo như dữ liệu bị kiểm duyệt.
- Dùng mô hình thống kê phù hợp với giới hạn đo.

Giá trị âm thường không phù hợp với thời gian hoặc bộ nhớ. Nếu đại lượng có thể âm, cần chọn một phép biến đổi khác có ý nghĩa thay vì lấy log trực tiếp.

Nếu một phép chạy bị timeout, thời gian thật chỉ được biết là lớn hơn ngưỡng. Không được thay timeout bằng một giá trị chính xác tùy ý rồi hồi quy như phép đo đầy đủ.

## 24. So sánh các mô hình tăng trưởng

Một đường gần thẳng trên log–log gợi ý mô hình lũy thừa, nhưng cần so sánh với các mô hình khác:

| Mô hình | Dạng | Đặc điểm quan sát |
|---|---|---|
| Hằng số | \(a\) | Gần nằm ngang |
| Tuyến tính | \(an+b\) | Độ dốc tiến về 1 khi \(an\) chi phối |
| \(n\log n\) | \(an\log n\) | Độ dốc tiến chậm về 1 |
| Lũy thừa | \(an^k\) | Đường thẳng log–log với độ dốc \(k\) |
| Lũy thừa có log | \(an^k(\log n)^q\) | Độ dốc biến đổi chậm quanh \(k\) |
| Hàm mũ | \(ac^n\) | Cong lên mạnh trên log–log |

Nên xem xét đồ thị phần dư, sai số dự báo ngoài mẫu và kiến thức thuật toán. Một mô hình có \(R^2\) cao không tự động là mô hình đúng về mặt cơ chế.

Đặc biệt, không nên so sánh trực tiếp \(R^2\) từ các phép hồi quy trên thang biến đổi khác nhau như thể chúng đo cùng một mục tiêu. Cần đánh giá trên cùng thang đo dự báo hoặc dùng tiêu chí thống kê thích hợp.

## 25. Kiểm tra phần dư của mô hình lũy thừa

Sau khi khớp:

\[
\hat y_i=\hat\beta_0+\hat kx_i,
\]

phần dư trên thang log là:

\[
r_i=y_i-\hat y_i.
\]

Vẽ phần dư theo \(\log n\) có thể phát hiện:

- Đường cong có hệ thống: mô hình lũy thừa đơn có thể sai dạng.
- Hai cụm: có thể có hai chế độ hoạt động.
- Độ phân tán tăng: phương sai thay đổi.
- Một điểm rất xa: ngoại lệ hoặc lỗi đo.

Nếu phần dư có hình dạng rõ ràng, không nên chỉ báo hệ số hồi quy. Hãy xem xét số hạng cộng, mô hình \(n\log n\), mô hình từng đoạn hoặc nguyên nhân hệ thống.

## 26. Hồi quy từng đoạn và ngưỡng chuyển chế độ

Một hệ thống có thể có hai chế độ:

\[
T(n)=
\begin{cases}
a_1n^{k_1},&n\le n_0,\\
a_2n^{k_2},&n>n_0.
\end{cases}
\]

Ngưỡng \(n_0\) có thể liên quan đến cache, RAM, số lõi, kích thước batch hoặc một nhánh thuật toán.

Hồi quy từng đoạn có thể mô tả dữ liệu tốt hơn một số mũ chung. Tuy nhiên, nếu chọn ngưỡng sau khi xem dữ liệu, cần tính đến việc lựa chọn mô hình và kiểm tra trên dữ liệu độc lập.

Một thay đổi độ dốc không nhất thiết chứng minh thuật toán đã đổi độ phức tạp. Nó có thể chỉ phản ánh thay đổi của môi trường thực thi.

## 27. Không suy ra worst-case từ dữ liệu đầu vào ngẫu nhiên

Độ phức tạp worst-case là cận trên trên mọi đầu vào có kích thước \(n\). Thí nghiệm trên một tập dữ liệu ngẫu nhiên chỉ mô tả hành vi trên phân phối đã chọn.

Ví dụ, một thuật toán sắp xếp có thể chạy nhanh trên dữ liệu gần ngẫu nhiên nhưng chậm trên dữ liệu đã có cấu trúc bất lợi. Đồ thị log–log của dữ liệu ngẫu nhiên không chứng minh cận worst-case.

Khi đo, cần ghi:

- Phân phối hoặc cách tạo đầu vào.
- Seed ngẫu nhiên.
- Cấu trúc dữ liệu đầu vào.
- Trường hợp thuận lợi, trung bình và bất lợi nếu có thể.
- Cách xác định kích thước \(n\).

Nếu mục tiêu là average-case, phải xác định phân phối. Nếu mục tiêu là worst-case, cần có chiến lược tạo hoặc chứng minh đầu vào bất lợi.

## 28. Chi phí đo và chi phí của chính thí nghiệm

Một phép đo có thể chứa cả chi phí thuật toán và chi phí đo:

\[
T_{\mathrm{observed}}(n)
=T_{\mathrm{algorithm}}(n)
+T_{\mathrm{harness}}(n)
+T_{\mathrm{I/O}}(n)
+T_{\mathrm{setup}}(n).
\]

Nếu chi phí harness hoặc setup đáng kể, độ dốc quan sát không phản ánh riêng thuật toán.

Ví dụ:

- Tạo dữ liệu đầu vào bên trong vùng đo.
- Ghi log hoặc serialize kết quả.
- Cấp phát và giải phóng bộ nhớ.
- Khởi động tiến trình hoặc kết nối mạng.
- Đọc dữ liệu từ đĩa.

Nếu cần đo kernel tính toán, tách riêng thời gian chuẩn bị và thời gian thực thi. Nếu cần đo toàn bộ ứng dụng, giữ chúng trong phép đo nhưng ghi rõ phạm vi.

## 29. Tác động của song song và số lõi

Thời gian chạy của thuật toán song song có thể được mô hình hóa gần đúng bằng:

\[
T_p(n)\approx\frac{T_1(n)}{p}+T_{\mathrm{overhead}}(n,p),
\]

trong đó \(p\) là số bộ xử lý hoặc worker.

Khi \(n\) tăng, chi phí đồng bộ, truyền dữ liệu và phần tuần tự có thể chi phối. Độ dốc log–log theo \(n\) có thể thay đổi theo \(p\), và không nên gộp dữ liệu của các cấu hình số lõi khác nhau thành một đường nếu mục tiêu là ước lượng một mô hình duy nhất.

Hãy ghi số lõi, số luồng, chính sách affinity, mức tải và cách xử lý công việc song song. Nếu đo throughput thay vì latency, cần định nghĩa đại lượng trục tung chính xác.

## 30. Thời gian, bộ nhớ và I/O có thể có số mũ khác nhau

Một thuật toán có thể có:

\[
T(n)\approx an^2,\qquad
M(n)\approx bn,\qquad
I(n)\approx cn\log n,
\]

trong đó \(I(n)\) là số thao tác I/O.

Không nên dùng độ dốc thời gian để suy ra số mũ bộ nhớ hoặc I/O. Mỗi đại lượng cần một phép đo và một mô hình riêng.

Đối với thuật toán ngoài bộ nhớ, số lần đọc/ghi block có thể phản ánh hiệu năng tốt hơn số phép toán CPU. Đối với hệ thống dữ liệu, lượng dữ liệu truyền qua mạng có thể là nút thắt.

Một báo cáo thực nghiệm nên ghi rõ đại lượng được vẽ, đơn vị, cách đếm và phạm vi đo.

## 31. Độ dốc hiệu dụng và so sánh thuật toán

Giả sử hai thuật toán có thời gian:

\[
T_A(n)=a n\log n,\qquad T_B(n)=b n^{1.2}.
\]

Trong một miền kích thước hữu hạn, thuật toán B có thể nhanh hơn hoặc chậm hơn A tùy hằng số \(a,b\). Độ dốc log–log cũng có thể gần nhau trong miền hẹp.

Vì vậy cần tách:

- Số mũ tăng trưởng.
- Hằng số và chi phí cố định.
- Điểm giao nơi thuật toán này bắt đầu nhanh hơn thuật toán kia.
- Miền kích thước thực tế.
- Tài nguyên khác ngoài thời gian.

Một thuật toán có số mũ nhỏ hơn không nhất thiết nhanh hơn ở kích thước đang sử dụng. Ngược lại, một thuật toán có hằng số lớn có thể vượt trội ở kích thước rất lớn.

## 32. Quy trình thực nghiệm để ước lượng số mũ

Một quy trình có thể thực hiện như sau:

1. **Định nghĩa đại lượng:** chọn thời gian, bộ nhớ, số phép toán hoặc I/O và ghi đơn vị.
2. **Định nghĩa kích thước:** nêu rõ \(n\) là số phần tử, số đỉnh, số cạnh, số bit hay đại lượng nào.
3. **Đưa ra giả thuyết:** ví dụ \(T(n)=an^k\), \(an\log n+b\) hoặc mô hình từng đoạn.
4. **Chọn miền đo:** đủ rộng để quan sát tăng trưởng và vẫn nằm trong ngân sách tài nguyên.
5. **Tạo đầu vào:** kiểm soát seed, phân phối và cấu trúc.
6. **Kiểm soát môi trường:** phần cứng, phần mềm, tải nền, cache và I/O.
7. **Lặp phép đo:** thu nhiều lần chạy ở mỗi kích thước.
8. **Tóm tắt biến thiên:** dùng trung vị, trung bình, độ phân tán hoặc khoảng tin cậy phù hợp.
9. **Vẽ log–log:** kiểm tra hình dạng, độ cong, điểm gãy và ngoại lệ.
10. **Ước lượng độ dốc:** dùng hồi quy trên log hoặc độ dốc cục bộ.
11. **Kiểm tra phần dư:** xem mô hình có bỏ sót cấu trúc hay không.
12. **So sánh mô hình:** cân nhắc \(n\log n\), lũy thừa, số hạng cộng hoặc hàm mũ.
13. **Đánh giá ngoài mẫu:** dùng kích thước hoặc seed chưa dùng để khớp.
14. **Báo giới hạn:** nêu miền đo, khoảng bất định và điều không thể kết luận.

## 33. Ví dụ tính độ dốc từ tỷ lệ tăng gấp đôi

Giả sử đo được:

| \(n\) | Thời gian trung vị |
|---:|---:|
| 500 | 4 ms |
| 1000 | 8,4 ms |
| 2000 | 17,1 ms |
| 4000 | 34,8 ms |

Từ hai điểm đầu:

\[
\hat k_1=\frac{\ln(8.4/4)}{\ln(1000/500)}
=\frac{\ln2.1}{\ln2}\approx1.07.
\]

Từ hai điểm cuối:

\[
\hat k_3=\frac{\ln(34.8/17.1)}{\ln2}
\approx1.03.
\]

Các độ dốc gần 1 gợi ý dữ liệu tương thích với tăng trưởng gần tuyến tính trong miền này. Nhưng đây chưa phải chứng minh \(O(n)\). Cần xem phần dư, biến thiên giữa các lần đo, miền đầu vào và phân tích thuật toán.

## 34. Vì sao không nên suy số mũ bằng mắt?

Một người quan sát có thể nhìn đường và nói “độ dốc khoảng 2”. Nhưng cách nhìn này dễ bị ảnh hưởng bởi:

- Tỷ lệ khung hình của biểu đồ.
- Giới hạn trục.
- Điểm ngoại lệ.
- Số điểm đo ít.
- Thang log hoặc cơ số không được ghi.
- Dữ liệu có biến thiên lớn.

Độ dốc cần được ước lượng bằng một phương pháp có thể tái lập. Hãy lưu dữ liệu gốc, cách biến đổi, mô hình hồi quy và cấu hình vẽ.

Đồ thị có vai trò chẩn đoán và truyền đạt. Nó không thay thế phép tính thống kê hoặc chứng minh toán học.

## 35. Khi nào số mũ thực nghiệm có ích?

Ước lượng số mũ thực nghiệm hữu ích khi:

- So sánh hai triển khai của cùng một thuật toán.
- Phát hiện hồi quy hiệu năng sau thay đổi mã.
- Kiểm tra xem dữ liệu có tương thích với giả thuyết tăng trưởng.
- Xác định ngưỡng mà chi phí tăng nhanh.
- Lập kế hoạch tài nguyên cho miền đầu vào cụ thể.
- Phát hiện chuyển pha do cache, RAM hoặc I/O.
- Ước lượng hiệu năng khi tăng kích thước đầu vào trong phạm vi gần dữ liệu đo.

Nó kém đáng tin khi:

- Miền kích thước quá hẹp.
- Dữ liệu chỉ có vài điểm.
- Mô hình không phù hợp.
- Đầu vào không đại diện cho mục tiêu.
- Hệ thống đổi cấu hình giữa các phép đo.
- Phần lớn điểm bị timeout hoặc dưới độ phân giải.

## 36. Cách viết kết luận thực nghiệm có trách nhiệm

Một kết luận tốt nên có dạng:

> Trên miền \(n\) từ 500 đến 4000, với bộ dữ liệu và môi trường đã mô tả, hồi quy log–log cho độ dốc ước lượng khoảng 1,05. Phần dư không cho thấy độ cong lớn trong miền này. Kết quả tương thích với tăng trưởng gần tuyến tính trong phạm vi đã đo; nó không chứng minh cận tiệm cận worst-case của thuật toán.

Một kết luận yếu hoặc quá mức:

> Độ dốc bằng 1,05, do đó thuật toán có độ phức tạp \(O(n^{1.05})\).

Kết luận thứ hai biến một ước lượng hữu hạn thành khẳng định tiệm cận không có chứng minh.

## 37. Những lỗi thường gặp

- **Đồng nhất độ dốc với Big-O:** độ dốc thực nghiệm không chứng minh một cận tiệm cận.
- **Dùng hai điểm để kết luận số mũ:** hai điểm không thể phát hiện độ cong hoặc chuyển pha.
- **Bỏ qua số hạng cộng:** chi phí khởi động có thể làm độ dốc nhỏ hơn số mũ dài hạn.
- **Nhầm \(n\log n\) với một lũy thừa cố định:** độ dốc của nó thay đổi theo kích thước.
- **Gộp nhiều chế độ hoạt động:** cache, RAM và I/O có thể tạo điểm gãy.
- **Chỉ báo một đường hồi quy:** cần xem phần dư và độ bất định.
- **Không lặp phép đo:** nhiễu có thể chi phối độ dốc.
- **Dùng giá trị nhanh nhất:** có thể tạo kết quả lạc quan có hệ thống.
- **Log giá trị 0 hoặc âm:** log không xác định; không nên tùy tiện cộng hằng số.
- **Thay timeout bằng số đo chính xác:** timeout chỉ cho biết thời gian vượt ngưỡng.
- **Bỏ qua tương quan:** nhiều phép đo cùng phiên không chắc độc lập.
- **Dùng \(R^2\) làm bằng chứng mô hình đúng:** độ khớp cao không chứng minh cơ chế hoặc quy luật tiệm cận.
- **Suy worst-case từ dữ liệu ngẫu nhiên:** cần phân phối hoặc đầu vào bất lợi tương ứng.
- **Không ghi phần cứng và môi trường:** kết quả không thể tái lập hoặc so sánh công bằng.
- **Nhầm số mũ thời gian với số mũ bộ nhớ:** mỗi đại lượng cần phân tích riêng.

## 38. Tự kiểm tra

**Câu 1.** Vì sao hàm \(T(n)=an^k\) tạo thành đường thẳng trên đồ thị log–log?

**Đáp án:** Vì \(\log T(n)=\log a+k\log n\), là phương trình đường thẳng có độ dốc \(k\).

**Câu 2.** Độ dốc tính từ hai điểm trên đồ thị log–log có công thức nào?

**Đáp án:** \(\hat k=\log(T_2/T_1)/\log(n_2/n_1)\), với các giá trị dương.

**Câu 3.** Vì sao độ dốc của \(n\log n\) không cố định ở kích thước hữu hạn?

**Đáp án:** Độ dốc cục bộ là \(1+1/\ln n\), lớn hơn 1 nhưng giảm dần về 1.

**Câu 4.** Số hạng cộng \(b\) ảnh hưởng độ dốc thế nào trong \(T(n)=an^k+b\)?

**Đáp án:** Ở kích thước nhỏ, \(b\) có thể chi phối làm độ dốc gần 0; ở kích thước lớn, độ dốc tiến về \(k\).

**Câu 5.** Hồi quy log–log đang mô hình hóa dạng sai số nào trên thang gốc?

**Đáp án:** Sai số cộng trên thang log tương ứng với nhiễu mang tính nhân trên thang gốc.

**Câu 6.** Vì sao đường thẳng log–log không chứng minh thuật toán có độ phức tạp \(O(n^k)\)?

**Đáp án:** Dữ liệu chỉ bao phủ một miền hữu hạn; nhiều hàm khác nhau có thể gần nhau trong miền đó. Cận tiệm cận cần phân tích hoặc chứng minh.

**Câu 7.** Khi một phép đo timeout, có nên thay nó bằng đúng giá trị timeout để hồi quy không?

**Đáp án:** Không nên coi đó là thời gian chính xác. Nó là dữ liệu bị kiểm duyệt, chỉ cho biết thời gian vượt ngưỡng.

**Câu 8.** Một báo cáo số mũ thực nghiệm cần nêu những giới hạn nào?

**Đáp án:** Miền kích thước, cách tạo đầu vào, môi trường đo, số lần lặp, phương pháp hồi quy, độ bất định, phần dư và việc kết quả không chứng minh độ phức tạp tiệm cận.

## Kết luận

Đồ thị log–log biến quy luật lũy thừa \(T(n)=an^k\) thành đường thẳng có độ dốc \(k\), nhờ đó cung cấp một cách ước lượng số mũ tăng trưởng từ dữ liệu. Độ dốc hai điểm, độ dốc cục bộ và hồi quy log–log giúp mô tả xu hướng, nhưng số hạng cộng, các thành phần tăng trưởng khác, \(n\log n\), chuyển pha phần cứng, nhiễu và miền kích thước hữu hạn có thể làm số mũ quan sát khác hành vi dài hạn. Phân tích thực nghiệm cần lặp phép đo, kiểm tra phần dư, so sánh mô hình, báo khoảng bất định và ghi rõ môi trường. Kết luận đúng mức là dữ liệu tương thích với một xu hướng trong miền đã đo; chứng minh độ phức tạp tiệm cận vẫn cần lập luận thuật toán độc lập.
