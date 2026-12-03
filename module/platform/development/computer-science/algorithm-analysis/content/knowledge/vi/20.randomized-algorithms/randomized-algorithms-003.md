# Monte Carlo: giới hạn tài nguyên và xác suất sai

Thuật toán Monte Carlo dùng lựa chọn ngẫu nhiên để giải quyết bài toán với lượng tài nguyên được giới hạn theo thiết kế. Đổi lại, thuật toán có thể trả về kết quả sai với một xác suất nhỏ đã được phân tích. Mục tiêu không phải loại bỏ hoàn toàn khả năng sai trong từng lần chạy, mà là kiểm soát rõ ràng hai đại lượng: chi phí tối đa và xác suất lỗi.

Khi đánh giá một thuật toán Monte Carlo, cần nêu đầu vào nào đang được xét, số bước hoặc thời gian bị chặn ra sao, lỗi có thể xảy ra theo hướng nào và xác suất lỗi được tính theo những lựa chọn ngẫu nhiên nào. Lặp lại thuật toán với các lựa chọn độc lập có thể làm xác suất sai giảm nhanh, trong khi chi phí tăng theo số lần lặp.

## 1. Đặc trưng của thuật toán Monte Carlo

Một thuật toán Monte Carlo có hai đặc điểm chính:

- **Giới hạn tài nguyên:** số vòng lặp, số phép toán hoặc thời gian chạy được chặn theo tham số đầu vào và tham số cấu hình.
- **Xác suất sai có kiểm soát:** với mỗi đầu vào hợp lệ, xác suất thuật toán trả lời sai không vượt quá một cận đã nêu.

Khác với thuật toán xác định luôn trả lời đúng, Monte Carlo chấp nhận một xác suất lỗi dương. Khác với một thuật toán có thời gian chạy ngẫu nhiên không giới hạn trước, thuật toán Monte Carlo thường đặt sẵn số vòng thử hoặc một ngưỡng tài nguyên để bảo đảm chi phí tối đa.

Có thể mô tả thuật toán bằng hai hàm:

- \(T(x,r)\): chi phí chạy trên đầu vào x với chuỗi lựa chọn ngẫu nhiên r.
- \(Err(x,r)\): biến cố thuật toán trả về kết quả sai.

Một bảo đảm Monte Carlo thường có dạng:

\[
\forall x\in I,\quad T(x,r)\leq B(|x|)
\]

với mọi chuỗi lựa chọn ngẫu nhiên r, và:

\[
\forall x\in I,\quad
P_R(Err(x,R))\leq \varepsilon
\]

Trong đó I là tập đầu vào hợp lệ, B là cận tài nguyên và \(\varepsilon\) là xác suất lỗi tối đa. Hai phát biểu dùng hai lượng từ khác nhau: cận tài nguyên đúng cho mọi chuỗi ngẫu nhiên, còn cận lỗi đo xác suất theo nguồn ngẫu nhiên R khi đầu vào x được giữ cố định.

## 2. Lỗi một phía và lỗi hai phía

Cách phân loại thường dùng dựa trên việc thuật toán có thể sai theo hướng nào.

**Lỗi một phía** xảy ra khi thuật toán chỉ có thể trả lời sai ở một trong hai hướng:

- Nếu câu trả lời đúng là “có”, thuật toán luôn trả “có”; khi câu trả lời đúng là “không”, thuật toán có thể trả nhầm “có”.
- Hoặc ngược lại, thuật toán luôn trả đúng “không” khi đáp án là “không”, nhưng đôi khi trả nhầm “không” khi đáp án là “có”.

Ví dụ, một bộ kiểm tra có thể luôn chấp nhận trường hợp hai đối tượng thực sự bằng nhau, nhưng đôi khi chấp nhận nhầm hai đối tượng khác nhau do va chạm dấu vân tay. Khi đó lỗi chỉ là dương tính giả.

**Lỗi hai phía** cho phép thuật toán trả lời sai ở cả hai hướng. Xác suất sai có thể khác nhau tùy đáp án đúng là “có” hay “không”, nên cần nêu cận cho từng trường hợp hoặc một cận chung.

Nếu thuật toán quyết định một mệnh đề P, có thể viết:

\[
P(\text{trả lời sai}\mid P\text{ đúng})\leq\varepsilon_1
\]

\[
P(\text{trả lời sai}\mid P\text{ sai})\leq\varepsilon_0
\]

Một cận tổng quát là \(\max(\varepsilon_0,\varepsilon_1)\). Không nên chỉ ghi “xác suất sai nhỏ” nếu hai hướng lỗi có ý nghĩa khác nhau đối với ứng dụng.

## 3. Cố định đầu vào trước khi tính xác suất lỗi

Một bảo đảm quan trọng của thuật toán ngẫu nhiên là xác suất lỗi phải được diễn giải đúng theo mô hình.

Trong phân tích Monte Carlo tiêu chuẩn, ta thường cố định đầu vào x trước, sau đó xét xác suất theo các bit ngẫu nhiên của thuật toán:

\[
P_R(Err(x,R))\leq\varepsilon
\]

Cận này phải đúng cho mọi đầu vào hợp lệ x. Nó mạnh hơn phát biểu rằng xác suất lỗi trung bình trên một phân phối đầu vào là nhỏ.

Nếu chỉ chứng minh:

\[
P_{X,R}(Err(X,R))\leq\varepsilon
\]

thì kết luận phụ thuộc phân phối của X. Có thể tồn tại một số đầu vào đặc biệt có xác suất lỗi cao, dù xác suất trung bình theo phân phối vẫn thấp.

Trong ứng dụng có đối thủ chủ động, cần xác định đối thủ chọn đầu vào trước hay sau khi biết các lựa chọn ngẫu nhiên. Bảo đảm cho đầu vào được cố định trước có thể không đủ nếu đầu vào được phép thích nghi theo trạng thái hoặc seed bị lộ. Mô hình đối thủ và thứ tự thông tin phải được nêu rõ.

## 4. Khuếch đại độ tin cậy bằng lặp độc lập

Giả sử một lần chạy có xác suất sai không vượt quá p, với \(0<p<1\). Nếu chạy thuật toán k lần bằng các lựa chọn ngẫu nhiên độc lập và kết hợp kết quả phù hợp, xác suất sai có thể giảm theo hàm mũ.

Với thuật toán lỗi một phía, nếu chỉ cần một lần chạy phát hiện được bằng chứng đúng để đưa ra câu trả lời, ta có thể chọn quy tắc kết hợp sao cho lỗi chỉ xảy ra khi cả k lần đều rơi vào trường hợp sai. Khi mỗi lần có xác suất lỗi không quá p và các lần chạy độc lập:

\[
P(\text{cả k lần đều sai})\leq p^k
\]

Nếu p = 1/2, sau k lần:

\[
P(\text{sai})\leq 2^{-k}
\]

Ví dụ:

| Số lần chạy k | Cận xác suất sai khi p = 1/2 |
|---:|---:|
| 1 | 1/2 |
| 2 | 1/4 |
| 5 | 1/32 |
| 10 | 1/1024 |
| 20 | 1/1.048.576 |

Lặp độc lập không tự động làm lỗi giảm theo p^k trong mọi cách kết hợp. Với lỗi hai phía, nếu dùng bỏ phiếu đa số, ta cần phân tích xác suất đa số các lần chạy sai; khi mỗi lần đúng với xác suất lớn hơn 1/2 và độc lập, bất đẳng thức Chernoff cho cận giảm theo hàm mũ. Nếu mỗi lần chạy có xác suất sai lớn hơn hoặc bằng 1/2, bỏ phiếu đa số không bảo đảm khuếch đại độ tin cậy.

## 5. Chọn số lần lặp theo ngưỡng lỗi

Giả sử mỗi lần chạy có xác suất lỗi không quá p và cách kết hợp cho cận \(p^k\). Muốn xác suất sai không vượt quá \(\varepsilon\), cần chọn k sao cho:

\[
p^k\leq\varepsilon
\]

Lấy logarit hai vế:

\[
k\geq\frac{\ln(1/\varepsilon)}{\ln(1/p)}
\]

Do k là số nguyên, ta chọn:

\[
k=\left\lceil
\frac{\ln(1/\varepsilon)}{\ln(1/p)}
\right\rceil
\]

Nếu p = 1/2 thì:

\[
k=\left\lceil\log_2(1/\varepsilon)\right\rceil
\]

Vì vậy, muốn giảm xác suất lỗi xuống một nửa chỉ cần thêm một lần chạy độc lập. Muốn giảm lỗi theo số mũ của n, số lần lặp chỉ cần tăng tuyến tính theo n.

Việc chọn k là một quyết định thiết kế. Giá trị k lớn hơn làm giảm lỗi nhưng tăng thời gian và có thể tăng số lần truy cập bộ nhớ, năng lượng hoặc chi phí gọi dịch vụ. Hệ thống nên chọn k theo mức lỗi chấp nhận được của ứng dụng và ngân sách tài nguyên.

## 6. Ví dụ: kiểm tra phép nhân ma trận bằng thuật toán Freivalds

Cho ba ma trận vuông A, B, C kích thước n. Ta muốn kiểm tra:

\[
AB=C
\]

Nhân trực tiếp A với B rồi so sánh C cần thời gian O(n³) với phép nhân ma trận thông thường. Thuật toán Freivalds dùng một vectơ ngẫu nhiên để kiểm tra đẳng thức với thời gian O(n²) cho mỗi lần thử và có xác suất chấp nhận nhầm bị chặn.

Chọn một vectơ r ngẫu nhiên trong \(\{0,1\}^n\). Tính:

\[
u=Br,\qquad v=Au,\qquad w=Cr
\]

Sau đó so sánh v và w:

- Nếu \(v\neq w\), chắc chắn \(AB\neq C\), nên trả lời “không bằng”.
- Nếu \(v=w\), trả lời “có thể bằng”; trường hợp này có thể là đúng hoặc là một lần chấp nhận nhầm.

Các phép tính được thực hiện trên một trường, chẳng hạn trường hữu hạn đã chọn, để phép biến đổi đại số và phép so sánh có ý nghĩa nhất quán.

### 6.1. Vì sao xác suất chấp nhận nhầm không quá một nửa?

Nếu \(AB=C\), ta có:

\[
ABr=Cr
\]

với mọi vectơ r. Vì vậy thuật toán luôn chấp nhận khi hai ma trận thực sự bằng nhau.

Nếu \(AB\neq C\), đặt:

\[
D=AB-C
\]

Khi đó D là ma trận khác ma trận không. Có ít nhất một hàng của D khác 0. Gọi hàng đó là d, và chọn một vị trí j sao cho hệ số \(d_j\neq0\).

Sự kiện thuật toán chấp nhận nhầm đòi hỏi:

\[
Dr=0
\]

Đặc biệt, tích vô hướng của hàng d với r phải bằng 0:

\[
d_1r_1+\cdots+d_nr_n=0
\]

Giữ cố định mọi thành phần của r ngoại trừ \(r_j\). Vì \(d_j\neq0\), phương trình trên có nhiều nhất một giá trị của \(r_j\) làm nó đúng. Trong khi \(r_j\) được chọn đều từ \(\{0,1\}\), xác suất thỏa điều kiện không vượt quá 1/2.

Do đó:

\[
P(\text{chấp nhận nhầm})\leq\frac12
\]

Kết quả này đúng với mọi cặp ma trận A, B, C cố định thỏa \(AB\neq C\), theo mô hình chọn r đã nêu.

### 6.2. Lặp lại để giảm xác suất sai

Chạy Freivalds độc lập k lần và chỉ chấp nhận “bằng” nếu tất cả các lần đều cho v = w. Nếu A B thực sự bằng C, mọi lần đều chấp nhận. Nếu không bằng, xác suất tất cả các lần đều chấp nhận nhầm không vượt quá:

\[
P(\text{chấp nhận nhầm sau k lần})\leq 2^{-k}
\]

Ví dụ, với k = 10, xác suất chấp nhận nhầm không vượt quá \(1/1024\). Với k = 20, cận giảm xuống \(1/1.048.576\).

Thuật toán có lỗi một phía: nó không thể tuyên bố “không bằng” khi \(AB=C\), nhưng có thể tuyên bố “có thể bằng” khi \(AB\neq C\).

## 7. Giới hạn thời gian và bộ nhớ của Freivalds

Mỗi lần chạy cần ba phép nhân ma trận-vectơ. Với ma trận kích thước n:

- Tính Br cần O(n²).
- Tính A(Br) cần O(n²).
- Tính Cr cần O(n²).
- So sánh hai vectơ cần O(n).

Vì vậy, mỗi lần thử tốn O(n²), và k lần thử tốn:

\[
T(n,k)=O(kn^2)
\]

Nếu k được chọn theo một ngưỡng lỗi cố định, chẳng hạn \(10^{-6}\), thì k là hằng số đối với kích thước ma trận và thời gian là O(n²). Nếu ngưỡng lỗi \(\varepsilon\) là tham số, có thể viết:

\[
T(n,\varepsilon)=
O\left(n^2\log\frac1\varepsilon\right)
\]

Bộ nhớ phụ để lưu r và các vectơ trung gian là O(n), nếu các ma trận đầu vào được lưu sẵn và có thể tính từng tích ma trận-vectơ mà không tạo ma trận kết quả đầy đủ. Nếu triển khai tạo thêm các bản sao hoặc vùng đệm lớn, phải cộng phần bộ nhớ đó vào phân tích.

Cận thời gian O(kn²) là cận cho số phép toán trong mô hình đã nêu, không phụ thuộc vào việc các vectơ ngẫu nhiên cụ thể có làm phép kiểm tra dễ hay khó. Đây là điểm khác với việc chỉ nói thời gian kỳ vọng.

## 8. Bảo đảm tài nguyên khác với bảo đảm xác suất lỗi

Hai loại bảo đảm cần được trình bày riêng:

| Đại lượng | Câu hỏi | Ví dụ với Freivalds |
|---|---|---|
| Thời gian | Một lần chạy tối đa thực hiện bao nhiêu phép toán? | O(kn²) với k lần thử |
| Bộ nhớ phụ | Cần bao nhiêu vùng nhớ ngoài dữ liệu đầu vào? | O(n) cho vectơ trung gian |
| Xác suất lỗi | Với đầu vào sai, khả năng trả lời nhầm là bao nhiêu? | Không quá \(2^{-k}\) |
| Loại lỗi | Có thể sai theo hướng nào? | Chỉ có thể chấp nhận nhầm khi ma trận không bằng |
| Phạm vi đầu vào | Cận đúng cho những đầu vào nào? | Mọi bộ ma trận cố định trong trường đang xét |

Không nên suy ra rằng xác suất lỗi nhỏ thì thời gian chạy cũng nhỏ. Một thuật toán có thể chạy lâu nhưng hiếm khi sai, hoặc chạy nhanh nhưng có xác suất sai cao. Hai thuộc tính được thiết kế và chứng minh độc lập.

Tương tự, một thuật toán có thời gian bị chặn không nhất thiết có xác suất lỗi thấp. Muốn có cả hai, phải chứng minh riêng cận tài nguyên và cận lỗi.

## 9. So sánh Monte Carlo và Las Vegas

| Đặc điểm | Monte Carlo | Las Vegas |
|---|---|---|
| Tính đúng đắn | Có thể sai với xác suất được giới hạn | Luôn trả kết quả đúng |
| Thời gian chạy | Thường được chặn theo cấu hình | Có thể là biến ngẫu nhiên |
| Đại lượng cần chứng minh | Cận tài nguyên và xác suất lỗi | Tính đúng và cận thời gian, thường là kỳ vọng |
| Cách giảm rủi ro | Lặp lại hoặc khuếch đại độ tin cậy | Có thể đặt giới hạn thời gian nhưng phải xử lý trường hợp chưa kết thúc |

Ví dụ Freivalds là Monte Carlo: số lần thử k được chọn trước, thời gian bị chặn, nhưng có thể chấp nhận nhầm với xác suất không quá \(2^{-k}\).

Một thuật toán Las Vegas có thể tiếp tục lấy mẫu cho đến khi tìm được chứng cứ hợp lệ. Nó luôn trả kết quả đúng khi kết thúc, nhưng số lần lấy mẫu là ngẫu nhiên. Nếu đặt ngưỡng dừng cứng và trả một kết quả phỏng đoán khi hết ngưỡng, thuật toán có thể chuyển thành một thuật toán có lỗi, tùy cách thiết kế.

## 10. Lựa chọn giữa thời gian, bộ nhớ và độ tin cậy

Khi thiết kế một thuật toán Monte Carlo, thường có một số đánh đổi:

- Tăng số vòng thử làm giảm xác suất sai nhưng tăng thời gian.
- Lưu kết quả trung gian có thể giảm phép tính lặp lại nhưng tăng bộ nhớ.
- Dùng phép toán trên trường lớn hơn có thể thay đổi cận lỗi và chi phí mỗi phép toán.
- Chọn thuật toán có lỗi một phía giúp quy tắc kết hợp kết quả đơn giản hơn.
- Tính lại bằng một phương pháp xác định đắt hơn có thể cần thiết trong những trường hợp có hậu quả sai nghiêm trọng.

Một hệ thống có thể dùng nhiều mức kiểm tra. Yêu cầu thông thường chạy với k nhỏ để tiết kiệm thời gian; yêu cầu quan trọng hơn dùng k lớn hoặc xác minh lại bằng phương pháp xác định. Cần công bố rõ mức lỗi tương ứng với từng cấu hình.

Nếu các lần chạy không độc lập, không được tự động dùng \(p^k\). Ví dụ, dùng lại cùng seed hoặc cùng vectơ ngẫu nhiên trong tất cả các lần thử không tạo ra các phép thử độc lập. Khi đó các lần chạy có thể lặp lại đúng cùng một lỗi, và xác suất lỗi không giảm như mong đợi.

## 11. Khi nào nên dừng sớm?

Với thuật toán lỗi một phía như Freivalds, chỉ cần một vòng cho thấy \(ABr\neq Cr\) là đủ kết luận hai ma trận không bằng nhau. Thuật toán có thể dừng ngay và trả lời “không bằng”.

Nếu một vòng cho thấy hai vectơ bằng nhau, chưa thể kết luận chắc chắn ma trận bằng nhau. Thuật toán tiếp tục các vòng còn lại cho đến khi đủ k lần hoặc đến khi phát hiện khác biệt.

Dừng sớm như vậy có thể làm thời gian thực tế trung bình thấp hơn cận tối đa. Tuy nhiên, cận tài nguyên trong trường hợp xấu nhất vẫn là O(kn²), vì mọi vòng đều có thể cho kết quả trùng nhau.

Cần phân biệt:

- **Cận tối đa:** số vòng nhiều nhất và chi phí nếu chạy đủ vòng.
- **Thời gian kỳ vọng:** trung bình số vòng thực sự thực hiện theo phân phối kết quả.
- **Xác suất lỗi:** xác suất thuật toán trả kết quả sai sau khi kết thúc.

Một phân tích hoàn chỉnh có thể nêu cả ba, nhưng không thay thế chúng cho nhau.

## 12. Các giả định về nguồn ngẫu nhiên

Cận xác suất của Monte Carlo phụ thuộc vào cách sinh lựa chọn ngẫu nhiên. Cần nêu:

1. Miền giá trị của mỗi lựa chọn.
2. Phân phối có đồng đều hay không.
3. Các lần thử có độc lập hoặc độc lập có điều kiện hay không.
4. Seed và trạng thái bộ sinh có được tái sử dụng không.
5. Đầu vào được cố định trước các lựa chọn ngẫu nhiên hay có thể thích nghi theo chúng.

Bộ sinh giả ngẫu nhiên thực tế tạo dãy xác định từ seed. Trong chứng minh lý thuyết, ta thường mô hình hóa các bit như độc lập và đồng đều. Khi triển khai, cần chọn nguồn ngẫu nhiên phù hợp với giả định và mục tiêu của hệ thống.

Nếu một thuật toán được dùng trong môi trường có đối thủ, seed dễ đoán hoặc bị lộ có thể làm mất hiệu lực của bảo đảm chống lại đầu vào được thiết kế có chủ đích. Khi đó phải phân tích mô hình đối thủ và nguồn entropy, không chỉ dựa vào cận lý thuyết với bit ngẫu nhiên lý tưởng.

## 13. Những lỗi thường gặp

- **Chỉ nêu xác suất sai mà quên cận thời gian:** Monte Carlo cần cả hai bảo đảm.
- **Chỉ nêu thời gian cố định mà bỏ qua hướng lỗi:** cần nói thuật toán có thể trả sai theo cách nào.
- **Nhân xác suất p thành p mũ k khi thiếu độc lập:** phép khuếch đại đòi hỏi các lần thử độc lập theo mô hình.
- **Dùng xác suất trung bình theo đầu vào thay cho cận trên từng đầu vào:** kết luận có thể không bảo vệ được một trường hợp cụ thể.
- **Coi một lần chấp nhận là chứng minh đúng:** với lỗi một phía, kết quả chấp nhận vẫn có thể là dương tính giả.
- **Bỏ qua chi phí kết hợp kết quả:** bỏ phiếu, lưu kết quả hoặc kiểm tra chéo cũng có thể tốn tài nguyên.
- **Coi thời gian kỳ vọng là cận tối đa:** dừng sớm có thể giảm trung bình nhưng không thay đổi cận trường hợp xấu nhất.
- **Bỏ qua chất lượng nguồn ngẫu nhiên:** phân phối lệch hoặc seed tái sử dụng có thể làm sai giả định xác suất.
- **Không phân biệt lỗi thuật toán với lỗi số học:** sai số dấu phẩy động hoặc tràn số cần được xử lý trong mô hình tính toán riêng.

## 14. Quy trình phân tích một thuật toán Monte Carlo

Khi đánh giá một thuật toán Monte Carlo, hãy lần lượt trả lời:

1. **Đầu vào nào được xét?** Nêu tập đầu vào hợp lệ và xác định đầu vào có được cố định trước lựa chọn ngẫu nhiên không.
2. **Đầu ra nào được chấp nhận?** Xác định điều kiện đúng và các hướng có thể trả lời sai.
3. **Nguồn ngẫu nhiên là gì?** Mô tả miền chọn, phân phối và giả định độc lập.
4. **Chi phí mỗi vòng là bao nhiêu?** Đếm phép toán, bộ nhớ và các thao tác phát sinh.
5. **Số vòng bị chặn thế nào?** Nêu số vòng tối đa hoặc điều kiện dừng.
6. **Xác suất lỗi mỗi vòng là bao nhiêu?** Chứng minh cận cho mọi đầu vào thuộc trường hợp cần xét.
7. **Các lần lặp kết hợp ra sao?** Chọn quy tắc phù hợp với lỗi một phía hoặc hai phía.
8. **Xác suất sau khuếch đại là bao nhiêu?** Chỉ nhân xác suất khi giả định độc lập được chứng minh.
9. **Chi phí tổng sau khuếch đại là bao nhiêu?** Nhân hoặc cộng theo số vòng và cộng chi phí kết hợp.
10. **Có đánh đổi nào cần công bố?** Nêu mức lỗi, độ trễ, bộ nhớ và yêu cầu về nguồn ngẫu nhiên.

Một báo cáo tốt có thể viết rõ: “Với mọi đầu vào x, thuật toán chạy không quá B(n) phép toán và xác suất trả lời sai theo bit ngẫu nhiên không vượt quá \(\varepsilon\).” Câu này cho biết phạm vi, cận tài nguyên và cơ sở xác suất của bảo đảm.

## 15. Ghi nhớ

Monte Carlo giới hạn tài nguyên bằng cách đặt trước số vòng thử hoặc một ngân sách tính toán, đồng thời chấp nhận một xác suất sai được chứng minh. Lỗi có thể là một phía hoặc hai phía; cách lặp lại và kết hợp kết quả phải phù hợp với loại lỗi.

Nếu mỗi lần thử độc lập và có xác suất sai không quá p, một số cách khuếch đại làm xác suất lỗi giảm theo \(p^k\). Đổi lại, thời gian tăng theo số lần thử k. Luôn tách cận thời gian, bộ nhớ và xác suất lỗi; nêu rõ đầu vào được cố định, nguồn ngẫu nhiên và giả định độc lập.
