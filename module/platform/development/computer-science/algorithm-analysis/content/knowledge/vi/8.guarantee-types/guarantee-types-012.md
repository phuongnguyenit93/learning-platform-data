# Những kết luận không thể suy ra chỉ từ một giá trị trung bình

Một báo cáo có thể cho biết thuật toán mất trung bình 10 mili giây, xử lý trung bình 500 phần tử mỗi giây hoặc cần trung bình 20 phép so sánh cho mỗi đầu vào. Những con số này hữu ích, nhưng chúng không tự nói lên thời gian chạy lớn nhất, độ trễ của 1% trường hợp chậm nhất, mức biến động giữa các lần chạy hay bảo đảm cho từng đầu vào.

Trong phân tích thuật toán, từ “trung bình” còn có nhiều nghĩa: trung bình trên một tập dữ liệu, kỳ vọng theo phân phối đầu vào, trung bình qua nhiều lần chạy và chi phí khấu hao trên một chuỗi thao tác. Các đại lượng này trả lời những câu hỏi khác nhau. Muốn đưa ra kết luận đúng, cần xác định rõ đang lấy trung bình trên đối tượng nào, theo phân phối nào và dùng nó để chứng minh loại bảo đảm nào.

## 1. Một giá trị trung bình mô tả điều gì?

Gọi \(X\) là đại lượng đang đo, chẳng hạn thời gian chạy, số phép so sánh, lượng bộ nhớ hoặc độ trễ của một yêu cầu. Với \(m\) quan sát \(x_1,\ldots,x_m\), trung bình số học là:

\[
\bar{x}=\frac{1}{m}\sum_{i=1}^{m}x_i
\]

Giá trị này mô tả mức trung bình của chính tập quan sát đã lấy. Nếu xem \(X\) là biến ngẫu nhiên theo một phân phối xác định, kỳ vọng là:

\[
\mathbb{E}[X]=\sum_x x\,\Pr(X=x)
\]

với biến rời rạc; biến liên tục dùng tích phân tương ứng.

Hai khái niệm có liên hệ nhưng không đồng nhất:

- Trung bình mẫu được tính từ một tập quan sát hữu hạn.
- Kỳ vọng là đại lượng của một mô hình xác suất hoặc phân phối được giả định.
- Trung bình mẫu có thể được dùng để ước lượng kỳ vọng, nhưng độ chính xác phụ thuộc cách lấy mẫu, số mẫu và độ biến động.

Một giá trị trung bình không mô tả toàn bộ phân phối. Nhiều tập dữ liệu có hình dạng rất khác nhau vẫn có thể có cùng trung bình.

## 2. Cùng trung bình nhưng hành vi rất khác nhau

Xét hai hệ thống xử lý 1.000 yêu cầu:

| Hệ thống | Thời gian của các yêu cầu | Trung bình |
|---|---|---:|
| A | Mỗi yêu cầu mất 10 ms | 10 ms |
| B | 999 yêu cầu mất 1 ms; một yêu cầu mất 9.001 ms | 10 ms |

Hai hệ thống có cùng thời gian trung bình. Tuy nhiên, hệ thống A có thời gian ổn định trong ví dụ này, còn hệ thống B có một yêu cầu rất chậm.

Từ trung bình 10 ms, ta không thể kết luận:

- Mọi yêu cầu đều hoàn thành trong 10 ms.
- Yêu cầu chậm nhất mất không quá 10 ms.
- Độ lệch chuẩn nhỏ.
- Không có ngoại lệ hoặc đuôi phân phối dài.
- Một tỷ lệ cụ thể của yêu cầu hoàn thành trước một ngưỡng thời gian, nếu chưa có thêm thông tin.

Trung bình vẫn có ý nghĩa: tổng thời gian của 1.000 yêu cầu trong ví dụ bằng 10.000 ms. Nhưng nó không thể thay thế mô tả về từng yêu cầu hoặc phần đuôi của phân phối.

## 3. Không thể suy ra thời gian xấu nhất từ trung bình

Thời gian xấu nhất của thuật toán trên tập đầu vào \(I_n\) có kích thước \(n\) là:

\[
T_{\max}(n)=\max_{x\in I_n}T(x)
\]

Trong khi đó, thời gian trung bình theo phân phối \(D_n\) là:

\[
\mathbb{E}_{x\sim D_n}[T(x)]
\]

Hai đại lượng khác nhau. Kỳ vọng phụ thuộc vào xác suất của từng đầu vào; cực đại chỉ quan tâm đầu vào đắt nhất trong miền đang xét.

Ví dụ, giả sử 99,9% đầu vào cần \(n\) thao tác và 0,1% đầu vào cần \(n^2\) thao tác. Kỳ vọng theo phân phối đó là:

\[
0{,}999n+0{,}001n^2
\]

Với một số quy mô \(n\), thành phần tuyến tính có thể chi phối giá trị trung bình. Nhưng trường hợp xấu nhất vẫn là \(\Theta(n^2)\). Khi \(n\) tăng đủ lớn, ngay cả một tỷ lệ nhỏ của trường hợp bậc hai cũng có thể ảnh hưởng mạnh đến kỳ vọng.

Một thuật toán có thời gian trung bình nhỏ vẫn có thể có một số đầu vào khiến nó chạy rất lâu. Muốn chứng minh giới hạn cho mọi đầu vào, cần phân tích trường hợp xấu nhất hoặc một loại bảo đảm khác áp dụng trực tiếp cho từng đầu vào.

## 4. Không thể suy ra phân vị, trung vị hoặc độ biến động

Các thống kê sau mô tả những khía cạnh khác nhau của dữ liệu:

- **Trung vị (median):** giá trị ở giữa khi sắp xếp các quan sát.
- **Phân vị thứ 90, 95 hoặc 99:** ngưỡng mà một tỷ lệ quan sát nằm ở hoặc dưới ngưỡng đó, theo quy ước tính phân vị được chọn.
- **Giá trị lớn nhất:** quan sát lớn nhất trong mẫu hoặc cận lớn nhất đã chứng minh.
- **Phương sai và độ lệch chuẩn:** đo mức phân tán quanh trung bình.
- **Phân phối:** mô tả xác suất hoặc tần suất trên các khoảng giá trị.

Một trung bình duy nhất không xác định được các đại lượng này. Ví dụ ở phần trước, hai hệ thống cùng trung bình 10 ms nhưng trung vị và độ trễ lớn nhất rất khác nhau.

Nếu yêu cầu vận hành là “99% yêu cầu hoàn thành trong 100 ms”, chỉ báo cáo trung bình 10 ms là chưa đủ. Cần đo hoặc chứng minh trực tiếp tỷ lệ yêu cầu vượt 100 ms, đồng thời nêu rõ tập yêu cầu và khoảng thời gian quan sát.

## 5. Trung bình không tạo ra bảo đảm cho từng trường hợp

Một phát biểu như:

> Thuật toán xử lý trung bình không quá 100 phép toán.

không tương đương với:

> Mọi lần chạy đều dùng không quá 100 phép toán.

Phát biểu đầu là nhận xét về trung bình trên một tập hoặc một phân phối. Phát biểu sau là cận cho từng lần chạy trong miền đầu vào được xét.

Nếu một ứng dụng có giới hạn cứng, chẳng hạn mỗi yêu cầu phải hoàn tất trước một thời hạn, trung bình không đủ để chứng minh giới hạn đó. Cần một cận xấu nhất, một cận xác suất với mức tin cậy được nêu rõ, hoặc một cơ chế kiểm soát thời gian và xử lý khi vượt ngưỡng.

Tương tự, trung bình bộ nhớ thấp không chứng minh mọi lần chạy đều nằm dưới giới hạn RAM. Một số đầu vào có thể tạo ra cấu trúc dữ liệu lớn hơn nhiều so với mức trung bình.

## 6. Điều gì có thể suy ra từ kỳ vọng?

Nếu \(X\) là biến ngẫu nhiên không âm và biết chính xác kỳ vọng \(\mathbb{E}[X]=\mu\), ta có thể dùng bất đẳng thức Markov:

\[
\Pr(X\geq t)\leq\frac{\mu}{t}
\qquad(t>0)
\]

Đây là một cận trên cho xác suất vượt ngưỡng. Nó không cho biết xác suất chính xác, cũng không xác định hình dạng phân phối.

Ví dụ, nếu thời gian chạy không âm và kỳ vọng là 10 ms, thì:

\[
\Pr(X\geq100\text{ ms})\leq\frac{10}{100}=0{,}1
\]

Theo cận này, tỷ lệ trường hợp mất ít nhất 100 ms không vượt quá 10%. Cận khá lỏng: phân phối thực tế có thể không có trường hợp nào chậm đến 100 ms, hoặc có một tỷ lệ nhỏ gần với giới hạn trên.

Không thể từ cùng kỳ vọng 10 ms suy ra 99,9% trường hợp dưới 20 ms. Markov chỉ cho cận phù hợp với ngưỡng và tỷ lệ tương ứng; muốn có bảo đảm đuôi mạnh hơn cần thêm giả định hoặc thông tin như phương sai, phân phối, tính độc lập hay một cận trên cho từng quan sát.

## 7. Trung bình trường hợp (average-case) phụ thuộc phân phối đầu vào

Trong phân tích thuật toán, thời gian trung bình thường được định nghĩa theo một phân phối đầu vào:

\[
\mathbb{E}[T(n)]
=\sum_{x\in I_n}\Pr(x)\,T(x)
\]

Nếu thay đổi phân phối \(\Pr(x)\), kết quả trung bình có thể thay đổi dù thuật toán không đổi.

Ví dụ, một thuật toán tìm kiếm có thể dừng sớm khi phần tử cần tìm nằm gần đầu danh sách. Nếu phần tử thường nằm ở vị trí đầu, số phép so sánh trung bình nhỏ. Nếu vị trí xuất hiện đồng đều, số phép so sánh trung bình khác. Nếu phần tử thường không có trong danh sách, thuật toán có thể phải duyệt hết.

Vì vậy, một kết luận average-case cần nói rõ:

- Miền đầu vào hợp lệ.
- Phân phối hoặc giả định về cách đầu vào được chọn.
- Đại lượng được lấy trung bình.
- Cách xử lý trường hợp không có lời giải hoặc đầu vào đặc biệt.

Nếu không nêu phân phối, cụm từ “thời gian trung bình” có thể không đủ chính xác để tái lập hoặc kiểm chứng.

## 8. Trung bình của các lần chạy không nhất thiết là average-case complexity

Giả sử ta chạy cùng một đầu vào 100 lần và lấy thời gian trung bình. Phép đo đó phản ánh biến động giữa các lần chạy trên cùng đầu vào, có thể do:

- Lập lịch của hệ điều hành.
- Tải CPU và các tiến trình khác.
- Cache nóng hoặc lạnh.
- JIT, biên dịch hoặc khởi tạo thư viện.
- Trạng thái mạng và thiết bị lưu trữ.
- Thu gom rác hoặc cấp phát bộ nhớ.

Đây không phải là trung bình trên mọi đầu vào có kích thước \(n\). Để ước lượng average-case complexity, cần lấy mẫu đầu vào theo phân phối mục tiêu, không chỉ lặp lại một đầu vào.

Ngược lại, nếu thuật toán có yếu tố ngẫu nhiên bên trong, chạy nhiều lần trên cùng đầu vào có thể giúp ước lượng kỳ vọng theo các lựa chọn ngẫu nhiên. Khi đó cần phân biệt kỳ vọng trên ngẫu nhiên của thuật toán với kỳ vọng trên phân phối đầu vào; đôi khi cả hai cùng tồn tại.

## 9. Không thể suy ra độ phức tạp tiệm cận từ một trung bình đo được

Một phép đo trung bình tại một kích thước \(n\) không đủ để xác định thuật toán là \(O(n)\), \(O(n\log n)\) hay \(O(n^2)\). Nhiều hàm có thể nhận cùng giá trị tại một điểm nhưng tăng rất khác khi \(n\) lớn hơn.

Ngay cả khi có trung bình ở vài kích thước, kết quả đo vẫn chưa phải chứng minh tiệm cận. Muốn lập luận về độ phức tạp, cần:

1. Xây dựng mô hình số thao tác hoặc tài nguyên theo \(n\).
2. Chứng minh cận trên và/hoặc cận dưới.
3. Nêu rõ trường hợp đang phân tích: xấu nhất, trung bình, tốt nhất hay khấu hao.
4. Nếu dùng thực nghiệm, đo trên nhiều kích thước và kiểm soát điều kiện để kiểm tra mô hình.

Benchmark hỗ trợ đánh giá mô hình và phát hiện chi phí thực tế, nhưng không tự chứng minh một cận tiệm cận cho mọi đầu vào.

## 10. Trung bình của chuỗi thao tác khác với trung bình xác suất

Phân tích khấu hao (amortized analysis) cũng thường dùng từ “trung bình”, nhưng không yêu cầu phân phối xác suất.

Giả sử một cấu trúc dữ liệu thực hiện \(m\) thao tác với tổng chi phí:

\[
\sum_{i=1}^{m}c_i=O(m)
\]

Ta có thể nói chi phí khấu hao trung bình trên mỗi thao tác là \(O(1)\). Điều đó có nghĩa tổng chi phí của mọi chuỗi thao tác độ dài \(m\) được chặn bởi \(O(m)\), theo mô hình phân tích đã chứng minh.

Nó không có nghĩa từng thao tác đều tốn \(O(1)\). Một thao tác riêng lẻ vẫn có thể tốn \(O(n)\), miễn là các thao tác rẻ khác trong chuỗi bù lại để tổng chi phí được giữ trong cận.

### Ví dụ: thêm phần tử vào mảng động

Một mảng động thường tăng dung lượng khi vùng chứa hiện tại đầy. Hầu hết thao tác thêm phần tử chỉ ghi vào ô kế tiếp và tốn \(O(1)\). Khi cần mở rộng, cấu trúc có thể cấp phát vùng lớn hơn và sao chép \(n\) phần tử, khiến một lần thêm tốn \(O(n)\).

Nếu dung lượng được nhân đôi mỗi lần mở rộng, tổng số phần tử phải sao chép trong \(m\) lần thêm bị chặn bởi một cấp số nhân ngược:

\[
1+2+4+\cdots+2^k=O(m)
\]

Do đó, tổng chi phí của \(m\) thao tác thêm là \(O(m)\), và chi phí khấu hao mỗi thao tác là \(O(1)\). Nhưng thao tác mở rộng riêng lẻ vẫn có chi phí tuyến tính.

Đây là bảo đảm trên tổng chi phí của chuỗi thao tác, không phải một kỳ vọng xác suất trên các lần thêm.

## 11. Trung bình kỳ vọng của thuật toán ngẫu nhiên

Thuật toán ngẫu nhiên có thể đưa ra bảo đảm kỳ vọng về thời gian, nhưng kỳ vọng vẫn không phải cận cho mọi lần chạy.

Ví dụ, Quicksort ngẫu nhiên chọn pivot bằng một lựa chọn ngẫu nhiên phù hợp. Với mọi đầu vào cố định, kỳ vọng theo các lựa chọn pivot thường là:

\[
\mathbb{E}[T(n)]=O(n\log n)
\]

Tuy nhiên, một chuỗi lựa chọn pivot bất lợi vẫn có thể tạo phân hoạch lệch liên tục và thời gian \(O(n^2)\). Bảo đảm kỳ vọng nói rằng trung bình theo ngẫu nhiên của thuật toán có bậc \(O(n\log n)\); nó không loại trừ mọi lần chạy chậm.

Khi báo cáo thuật toán ngẫu nhiên, cần nêu biến ngẫu nhiên nào được lấy trung bình:

- Ngẫu nhiên nội bộ của thuật toán, với đầu vào cố định.
- Phân phối đầu vào, với thuật toán cố định.
- Cả đầu vào và lựa chọn ngẫu nhiên.

Không nên viết “trung bình \(O(n\log n)\)” mà bỏ qua nguồn ngẫu nhiên nếu điều đó làm thay đổi cách hiểu của bảo đảm.

## 12. Trung bình trên nhóm dữ liệu có thể che khuất khác biệt

Giả sử một hệ thống nhận hai loại đầu vào:

- Loại A thường được xử lý nhanh.
- Loại B có cấu trúc phức tạp và thường chậm hơn.

Trung bình chung phụ thuộc tỷ lệ A và B. Nếu tỷ lệ đầu vào loại A tăng, thời gian trung bình có thể giảm dù hiệu năng của từng loại không thay đổi. Nếu tỷ lệ B tăng, trung bình có thể tăng mà không có thay đổi nào trong thuật toán.

Vì vậy, khi so sánh hai phiên bản thuật toán hoặc hai hệ thống, cần bảo đảm phân phối đầu vào tương đương hoặc báo cáo kết quả theo từng nhóm. Nếu chỉ so sánh một trung bình chung, thay đổi thành phần dữ liệu có thể bị hiểu nhầm là cải thiện hoặc suy giảm hiệu năng.

Một cách báo cáo tốt là đưa ra:

- Số lượng mẫu của từng nhóm.
- Trung bình hoặc trung vị trong từng nhóm.
- Phân vị cao nếu độ trễ đuôi quan trọng.
- Trung bình chung và tỷ trọng mỗi nhóm.

## 13. Trung bình số học và trung bình của tỷ lệ không thể tùy tiện thay thế

Khi đánh giá hiệu năng, đôi khi ta so sánh tỷ lệ tăng tốc giữa nhiều bài kiểm tra. Trung bình số học của các tỷ lệ không luôn giống tỷ lệ của các thời gian trung bình.

Giả sử hai bài kiểm tra có thời gian cơ sở \(B_i\) và thời gian mới \(N_i\). Tỷ lệ tăng tốc từng bài là:

\[
S_i=\frac{B_i}{N_i}
\]

Trung bình số học:

\[
\frac{1}{m}\sum_{i=1}^{m}S_i
\]

đặt trọng số bằng nhau cho từng bài kiểm tra. Trong khi đó, tỷ lệ giữa tổng thời gian:

\[
\frac{\sum_i B_i}{\sum_i N_i}
\]

đặt trọng số theo thời gian của từng bài. Hai cách trả lời hai câu hỏi khác nhau và có thể cho kết luận khác nhau.

Vì vậy, khi công bố một con số “tăng tốc trung bình”, phải nêu cách tổng hợp. Không nên chọn công thức chỉ vì nó cho kết quả đẹp hơn.

## 14. Dùng trung bình đúng cách trong báo cáo hiệu năng

Một báo cáo có thể kết hợp nhiều thống kê thay vì dựa vào một giá trị duy nhất:

| Câu hỏi | Đại lượng nên báo cáo |
|---|---|
| Tổng công việc kỳ vọng là bao nhiêu? | Kỳ vọng hoặc trung bình mẫu, kèm phân phối và cách lấy mẫu |
| Trường hợp xấu nhất tốn bao nhiêu? | Cận worst-case đã chứng minh |
| Phần lớn yêu cầu hoàn thành trong bao lâu? | Phân vị như p50, p90, p95, p99 |
| Thời gian có biến động mạnh không? | Phương sai, độ lệch chuẩn hoặc khoảng phân bố |
| Có thao tác riêng lẻ rất đắt không? | Chi phí khấu hao và cận worst-case của một thao tác |
| Thuật toán tăng trưởng ra sao theo \(n\)? | Mô hình lý thuyết và benchmark trên nhiều kích thước |
| Kết quả có ổn định giữa các nhóm dữ liệu không? | Thống kê tách theo nhóm đầu vào |

Khi dùng trung bình mẫu để ước lượng kỳ vọng, nên nêu số lượng mẫu, cách chọn mẫu, điều kiện chạy và độ không chắc chắn của ước lượng. Nếu dữ liệu có đuôi dài, một vài ngoại lệ có thể làm trung bình thay đổi mạnh; nếu loại ngoại lệ, cần nêu tiêu chí loại và lý do.

## 15. Ví dụ phân biệt các loại phát biểu

Các câu dưới đây có ý nghĩa khác nhau:

| Phát biểu | Loại kết luận | Điều cần có |
|---|---|---|
| “Trên tập 1.000 đầu vào đã đo, thời gian trung bình là 10 ms.” | Mô tả mẫu | Tập mẫu và cách đo |
| “Theo phân phối \(D\), thời gian kỳ vọng là \(O(n\log n)\).” | Average-case hoặc expected time | Phân phối \(D\) và chứng minh kỳ vọng |
| “Mọi đầu vào kích thước \(n\) đều được xử lý trong \(O(n^2)\).” | Worst-case upper bound | Chứng minh cho mọi đầu vào hợp lệ |
| “Tổng chi phí của mọi chuỗi \(m\) thao tác là \(O(m)\).” | Amortized bound | Chứng minh tổng chi phí trên chuỗi |
| “Ít nhất 99% lần chạy hoàn tất trong 100 ms.” | Bảo đảm phân vị/xác suất | Phân phối, mô hình hoặc dữ liệu thống kê đủ tin cậy |

Không thể thay thế một dòng bằng dòng khác chỉ vì chúng đều có chữ “trung bình” hoặc đều là số thời gian.

## 16. Quy trình kiểm tra một kết luận dựa trên trung bình

Khi đọc một báo cáo hoặc tự viết kết luận về hiệu năng, hãy kiểm tra:

1. **Đại lượng nào được lấy trung bình?** Thời gian, số phép toán, bộ nhớ, số yêu cầu hay tỷ lệ tăng tốc?
2. **Trung bình trên đối tượng nào?** Các đầu vào khác nhau, nhiều lần chạy cùng đầu vào, người dùng, thao tác hay trạng thái ngẫu nhiên?
3. **Phân phối nào được giả định?** Nếu là average-case, phân phối có được nêu rõ và phù hợp với ứng dụng không?
4. **Có thông tin về phân tán không?** Trung vị, phân vị, độ lệch chuẩn, khoảng tin cậy hoặc tỷ lệ ngoại lệ.
5. **Kết luận muốn đưa ra thuộc loại nào?** Kỳ vọng, worst-case, amortized hay một giới hạn xác suất?
6. **Dữ liệu có đại diện không?** Cỡ mẫu và cách lấy mẫu có bao phủ các trường hợp quan trọng không?
7. **Có thay đổi thành phần đầu vào không?** So sánh có cùng tỷ trọng nhóm dữ liệu và điều kiện thực thi không?
8. **Có thể chứng minh cận cần thiết không?** Nếu yêu cầu bảo đảm cho mọi đầu vào, cần lập luận lý thuyết chứ không chỉ dựa vào trung bình đo được.

Nếu chưa trả lời được những câu hỏi này, hãy giới hạn kết luận ở đúng phạm vi dữ liệu đã quan sát.

## 17. Những lỗi thường gặp

**Dùng trung bình để khẳng định cận xấu nhất.** Một vài trường hợp rất chậm có thể bị che khuất bởi số lượng lớn trường hợp nhanh.

**Dùng trung bình để khẳng định p95 hoặc p99.** Phân vị phụ thuộc hình dạng phân phối, không được xác định bởi trung bình.

**Gọi trung bình của nhiều lần chạy cùng một đầu vào là average-case complexity.** Phép đo đó chủ yếu phản ánh biến động giữa các lần chạy trên đầu vào ấy.

**Nhầm amortized với expected.** Amortized analysis chặn tổng chi phí trên chuỗi thao tác; expected analysis lấy kỳ vọng theo một phân phối xác suất.

**Bỏ qua phân phối đầu vào.** Average-case có thể thay đổi khi phân phối thay đổi, dù thuật toán không đổi.

**Chỉ báo cáo một trung bình chung cho dữ liệu không đồng nhất.** Thành phần nhóm thay đổi có thể làm trung bình thay đổi và che giấu hiệu năng từng nhóm.

**Suy ra độ phức tạp tiệm cận từ một vài phép đo.** Benchmark kiểm tra thực nghiệm, còn chứng minh tiệm cận cần mô hình và lập luận toán học.

**Không nêu cách tổng hợp tỷ lệ.** Trung bình số học của các tỷ lệ và tỷ lệ của tổng có trọng số khác nhau.

## 18. Bài tập tự kiểm tra

**Bài 1.** Một tập 100 lần chạy có thời gian trung bình 5 ms. Có thể kết luận mọi lần chạy không quá 5 ms không?

Đáp án: Không. Trung bình không phải giá trị lớn nhất; một hoặc nhiều lần chạy có thể chậm hơn 5 ms.

**Bài 2.** Hai hệ thống cùng có độ trễ trung bình 10 ms. Có thể kết luận p99 của chúng giống nhau không?

Đáp án: Không. Cùng trung bình có thể đi kèm phân phối và phần đuôi rất khác nhau.

**Bài 3.** Một cấu trúc dữ liệu có tổng chi phí \(O(m)\) cho mọi chuỗi \(m\) thao tác. Có thể kết luận mỗi thao tác đều \(O(1)\) trong trường hợp xấu nhất không?

Đáp án: Không. Kết luận đúng là chi phí khấu hao trung bình \(O(1)\) trên chuỗi; một thao tác riêng lẻ vẫn có thể tốn \(O(m)\) hoặc phụ thuộc kích thước cấu trúc.

**Bài 4.** Thời gian chạy là biến ngẫu nhiên không âm với kỳ vọng 20 ms. Dùng Markov, cận trên cho xác suất thời gian ít nhất 200 ms là bao nhiêu?

Đáp án:

\[
\Pr(X\geq200)\leq\frac{20}{200}=0{,}1
\]

Tức không quá 10%. Đây là cận trên, không phải xác suất chính xác.

**Bài 5.** Vì sao phải nêu phân phối đầu vào khi báo cáo average-case?

Đáp án: Vì kỳ vọng thời gian là tổng có trọng số theo xác suất đầu vào. Thay đổi phân phối có thể thay đổi kết quả trung bình dù thuật toán giữ nguyên.

## 19. Kết luận

Một giá trị trung bình chỉ mô tả mức trung bình theo tập quan sát hoặc phân phối đã chọn. Từ nó, ta không thể tự suy ra thời gian xấu nhất, phân vị cao, độ biến động, xác suất ngoại lệ chính xác hay bảo đảm cho từng đầu vào. Muốn dùng kỳ vọng để lập một cận xác suất, cần nêu điều kiện và áp dụng bất đẳng thức phù hợp; chẳng hạn Markov cho một cận đuôi đơn giản với biến không âm.

Trong phân tích thuật toán, cần phân biệt average-case theo phân phối đầu vào, expected time theo ngẫu nhiên của thuật toán và amortized cost trên chuỗi thao tác. Báo cáo đáng tin cậy phải nêu rõ đại lượng, tập dữ liệu, phân phối, cách lấy mẫu và loại bảo đảm đang được khẳng định. Trung bình là một thông tin hữu ích, nhưng chỉ đủ để hỗ trợ những kết luận phù hợp với chính định nghĩa của nó.
