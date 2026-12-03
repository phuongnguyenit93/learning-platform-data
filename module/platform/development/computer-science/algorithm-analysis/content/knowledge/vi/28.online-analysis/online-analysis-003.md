# Bộ giải tối ưu ngoại tuyến làm mốc đối chiếu

Thuật toán trực tuyến (online algorithm) phải đưa ra quyết định khi dữ liệu đến từng phần và chưa biết toàn bộ yêu cầu tương lai. Thuật toán ngoại tuyến (offline algorithm) được biết toàn bộ chuỗi đầu vào trước khi quyết định. Vì có nhiều thông tin hơn, bộ giải tối ưu ngoại tuyến có thể đạt chi phí thấp nhất cho chính chuỗi yêu cầu đó.

Nghiệm tối ưu ngoại tuyến thường được ký hiệu là \(\mathrm{OPT}(\sigma)\), trong đó \(\sigma\) là chuỗi yêu cầu. Nó là mốc đối chiếu quan trọng để đánh giá thuật toán trực tuyến: ta so sánh chi phí của thuật toán online trên cùng chuỗi với chi phí nhỏ nhất mà một thuật toán biết trước toàn bộ chuỗi có thể đạt được.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Phân tích trực tuyến**. Nội dung giải thích cách định nghĩa OPT, điều kiện để so sánh công bằng, tỷ lệ cạnh tranh, các ví dụ về thay trang và thuê hay mua, cùng cách xây dựng bộ giải ngoại tuyến làm benchmark.

## 1. Online và offline khác nhau ở thông tin nào?

Giả sử một hệ thống nhận chuỗi yêu cầu:

\[
\sigma=(r_1,r_2,\ldots,r_m)
\]

Một thuật toán online phải xử lý yêu cầu \(r_i\) khi yêu cầu đó đến. Quyết định tại bước \(i\) chỉ được dựa trên:

- Các yêu cầu đã nhìn thấy \(r_1,\ldots,r_i\).
- Trạng thái hiện tại của hệ thống.
- Thông tin phụ được cho phép trong mô hình.

Thuật toán không được biết trước \(r_{i+1},\ldots,r_m\), trừ khi mô hình cung cấp dự báo hoặc thông tin tương lai.

Một thuật toán offline được cung cấp toàn bộ \(\sigma\) trước khi lập kế hoạch. Nó có thể chọn quyết định ở bước đầu dựa trên việc biết yêu cầu nào sẽ xuất hiện sau đó.

### Ví dụ trực quan

Một bộ nhớ đệm (cache) có chỗ cho hai trang. Khi một trang không có trong cache được yêu cầu, hệ thống phải nạp trang đó và nếu cache đầy thì phải chọn một trang để loại bỏ.

- Online chỉ biết trang hiện tại và lịch sử yêu cầu.
- Offline biết toàn bộ chuỗi trang sẽ được yêu cầu, nên có thể loại bỏ trang có thời điểm sử dụng tiếp theo xa nhất.

Sự khác biệt nằm ở thông tin về tương lai. Cả hai vẫn phải tuân theo cùng dung lượng cache và cùng quy tắc xử lý yêu cầu.

## 2. Định nghĩa nghiệm tối ưu ngoại tuyến

Với một chuỗi yêu cầu \(\sigma\), đặt:

\[
\mathrm{OPT}(\sigma)
=
\min_{A\in\mathcal{A}_{\mathrm{offline}}}
C_A(\sigma)
\]

Trong đó:

- \(\mathcal{A}_{\mathrm{offline}}\) là tập các chiến lược ngoại tuyến hợp lệ.
- \(C_A(\sigma)\) là chi phí của chiến lược \(A\) trên chuỗi \(\sigma\).
- Phép lấy min chọn chi phí nhỏ nhất trong các chiến lược hợp lệ.

Định nghĩa này cần giữ cố định các điều kiện:

1. Cùng chuỗi đầu vào \(\sigma\).
2. Cùng trạng thái ban đầu.
3. Cùng ràng buộc tài nguyên và hành động.
4. Cùng mục tiêu tối ưu.
5. Cùng cách đo chi phí.

Offline được biết trước tương lai, nhưng không được tự ý thay đổi yêu cầu, tăng dung lượng tài nguyên hoặc bỏ qua ràng buộc của bài toán.

### OPT là một mốc lý thuyết

Nghiệm OPT không nhất thiết là một thuật toán có thể chạy trực tuyến trong hệ thống thật. Nó có thể cần biết trước toàn bộ dữ liệu, tìm kiếm trên rất nhiều kế hoạch hoặc giải một bài toán tối ưu khó.

Vì vậy, cần phân biệt:

- **Giá trị tối ưu ngoại tuyến:** chi phí nhỏ nhất có thể đạt theo định nghĩa.
- **Bộ giải chính xác:** chương trình thực sự tính được giá trị tối ưu.
- **Bộ giải xấp xỉ:** chương trình trả về một phương án gần tối ưu.
- **Mốc thực nghiệm:** kết quả tốt nhất đã quan sát được, chưa chắc là tối ưu.

Chỉ gọi một giá trị là \(\mathrm{OPT}\) khi đã chứng minh hoặc tính chính xác được nó trong mô hình đang xét.

## 3. Dùng OPT để đánh giá thuật toán online

Với bài toán tối thiểu hóa chi phí, gọi:

- \(\mathrm{ALG}(\sigma)\): chi phí thuật toán online trên chuỗi \(\sigma\).
- \(\mathrm{OPT}(\sigma)\): chi phí của chiến lược offline tối ưu trên cùng chuỗi.

Tỷ lệ cạnh tranh (competitive ratio) thường được định nghĩa:

\[
\mathrm{CR}(\mathrm{ALG})
=
\sup_{\sigma:\mathrm{OPT}(\sigma)>0}
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\]

Tỷ lệ này đo mức chi phí tệ nhất của online so với mốc offline trên mọi chuỗi hợp lệ.

Một phát biểu có hằng số cộng thường viết:

\[
\mathrm{ALG}(\sigma)
\leq
c\,\mathrm{OPT}(\sigma)+\alpha
\]

với mọi chuỗi \(\sigma\), trong đó \(c\) là hệ số cạnh tranh và \(\alpha\) là hằng số cộng không phụ thuộc độ dài chuỗi.

Hằng số cộng hữu ích khi OPT bằng 0 hoặc rất nhỏ ở những chuỗi ngắn. Nếu không có số hạng cộng và OPT bằng 0, tỷ số có thể không được xác định.

Với bài toán tối đa hóa lợi ích, quy ước tỷ lệ thường đảo chiều, chẳng hạn so sánh \(\mathrm{OPT}(\sigma)/\mathrm{ALG}(\sigma)\). Cần nêu rõ bài toán đang tối thiểu hóa chi phí hay tối đa hóa lợi ích.

## 4. Ví dụ 1: thay trang trong cache

Xét cache có dung lượng hai trang và chuỗi yêu cầu:

\[
\sigma=(A,B,C,A,B)
\]

Một lần yêu cầu trang đã có trong cache là hit, không cần nạp trang. Nếu trang chưa có, đó là miss; nếu cache đầy, phải loại bỏ một trang.

### Chiến lược offline tối ưu MIN

MIN (còn gọi là Belady's optimal replacement) loại bỏ trang có lần sử dụng tiếp theo xa nhất trong tương lai. Nếu một trang không được dùng lại, có thể xem thời điểm sử dụng tiếp theo của nó là vô hạn.

Diễn biến:

| Yêu cầu | Trạng thái trước xử lý | Quyết định offline | Kết quả |
|---|---|---|---|
| A | Cache rỗng | Nạp A | Miss 1 |
| B | [A] | Nạp B | Miss 2 |
| C | [A, B] | Lần dùng tiếp theo của A là yêu cầu 4, của B là yêu cầu 5; loại B, nạp C | Miss 3 |
| A | [A, C] | A đã có trong cache | Hit |
| B | [A, C] | Nạp B, loại một trang còn lại | Miss 4 |

Tổng chi phí của MIN là 4 lần miss.

### Một chiến lược online: LRU

LRU loại bỏ trang ít được sử dụng gần đây nhất. Nó không cần biết yêu cầu tương lai.

Trên cùng chuỗi:

1. A: miss, cache [A].
2. B: miss, cache [A, B].
3. C: miss, loại A, cache [B, C].
4. A: miss, loại B, cache [C, A].
5. B: miss, loại C, cache [A, B].

LRU có 5 lần miss. Trên chuỗi này:

\[
\frac{\mathrm{LRU}(\sigma)}{\mathrm{OPT}(\sigma)}
=
\frac54
\]

Tỷ lệ \(5/4\) chỉ là kết quả của ví dụ này, không phải tỷ lệ cạnh tranh worst-case của LRU. Để có bảo đảm tổng quát, cần chứng minh bất đẳng thức cho mọi chuỗi yêu cầu hợp lệ.

## 5. Vì sao MIN là tối ưu ngoại tuyến trong bài toán cache?

MIN dùng thông tin tương lai để tránh loại bỏ trang sẽ được dùng lại sớm.

Có thể lập luận bằng trao đổi (exchange argument):

- Xét một chiến lược offline tối ưu bất kỳ.
- Tại một lần miss khi cache đầy, chiến lược đó loại trang \(p\).
- Gọi \(q\) là trang trong cache có lần dùng tiếp theo xa nhất.
- Nếu chiến lược tối ưu không loại \(q\), ta có thể thay quyết định loại \(p\) bằng loại \(q\).
- Vì \(q\) được dùng lại không sớm hơn \(p\), việc thay thế không làm tăng số miss trước lần dùng tiếp theo của \(q\).
- Sau thời điểm đó, có thể điều chỉnh các quyết định tiếp theo để không làm chi phí tăng.

Lặp lại phép trao đổi cho từng lần miss cho thấy tồn tại một chiến lược tối ưu luôn chọn trang có lần dùng tiếp theo xa nhất. Đó là MIN.

Lập luận này dựa trên mô hình paging chuẩn: cache có dung lượng cố định, mỗi yêu cầu cần một trang, chi phí là số miss và việc nạp/loại trang tuân theo cùng quy tắc.

## 6. Tính OPT bằng quy hoạch động khi chuỗi đã biết

Với một số bài toán, có thể tính nghiệm offline bằng quy hoạch động (dynamic programming).

Trong paging với cache dung lượng \(c\), đặt:

\[
DP(i,S)
\]

là số miss ít nhất cần thêm từ vị trí yêu cầu \(i\) đến cuối chuỗi, khi cache hiện tại chứa tập trang \(S\).

Gọi trang ở yêu cầu \(i\) là \(p_i\).

- Nếu \(p_i\in S\), đây là hit:

\[
DP(i,S)=DP(i+1,S)
\]

- Nếu \(p_i\notin S\) và cache còn chỗ, nạp trang rồi tiếp tục với chi phí một miss.
- Nếu \(p_i\notin S\) và cache đầy, thử mọi trang có thể loại bỏ:

\[
DP(i,S)
=
1+
\min_{v\in S}
DP\left(i+1,(S\setminus\{v\})\cup\{p_i\}\right)
\]

Điều kiện cuối:

\[
DP(m+1,S)=0
\]

Giá trị ban đầu \(DP(1,S_0)\) là OPT cho chuỗi yêu cầu với cache ban đầu \(S_0\).

Quy hoạch động này cho nghiệm chính xác, nhưng số trạng thái có thể lớn khi số trang và dung lượng cache tăng. Vì vậy, nó phù hợp làm bộ giải benchmark cho các chuỗi nhỏ hoặc vừa; với bài toán paging chuẩn, MIN có quy tắc tham lam tối ưu trực tiếp.

## 7. Ví dụ 2: bài toán thuê hay mua

Một người cần sử dụng một thiết bị trong \(D\) ngày. Có hai lựa chọn:

- Thuê mỗi ngày với chi phí 1.
- Mua thiết bị một lần với chi phí \(B\), sau đó dùng không mất phí thuê.

Nếu biết trước số ngày \(D\), offline chọn phương án rẻ hơn:

\[
\mathrm{OPT}(D)=\min(D,B)
\]

Nếu \(D<B\), thuê toàn bộ thời gian tốn \(D\). Nếu \(D\geq B\), mua thiết bị tốn \(B\).

Online không biết trước ngày sử dụng cuối cùng. Nếu mua quá sớm, có thể tốn nhiều hơn thuê; nếu thuê quá lâu, có thể vượt chi phí mua.

Một chiến lược đơn giản là thuê đến khi tổng tiền thuê đạt \(B\), sau đó mua. Nếu mùa sử dụng kết thúc trước thời điểm mua, chi phí là \(D\); nếu kéo dài hơn, tổng chi phí không vượt quá khoảng \(2B\). Vì OPT trong trường hợp dài là \(B\), chiến lược này có tỷ lệ cạnh tranh không vượt quá 2 trong mô hình đơn giản này.

Ví dụ cho thấy offline tối ưu làm mốc để định lượng cái giá của việc không biết trước thời điểm kết thúc.

## 8. Quy trình xây dựng offline solver làm benchmark

Khi đánh giá một thuật toán online, có thể thực hiện:

1. **Chốt mô hình:** xác định trạng thái, hành động hợp lệ, tài nguyên và chi phí.
2. **Chốt chuỗi đầu vào:** tạo hoặc thu thập chuỗi \(\sigma\) sẽ dùng để đánh giá.
3. **Định nghĩa OPT:** mô tả rõ bộ giải được biết trước phần tương lai nào và vẫn phải tuân thủ ràng buộc nào.
4. **Chọn cách tính:** dùng công thức tối ưu đã biết, thuật toán chính xác, quy hoạch động, tìm kiếm hoặc quy hoạch nguyên.
5. **Kiểm tra nghiệm:** xác minh nghiệm khả thi và chứng minh tối ưu, hoặc ghi rõ nếu chỉ là nghiệm xấp xỉ.
6. **Chạy online trên cùng chuỗi:** giữ nguyên trạng thái ban đầu, chuỗi yêu cầu và cách tính chi phí.
7. **Tính tỷ số và khoảng cách:** với bài toán tối thiểu hóa, so sánh \(\mathrm{ALG}(\sigma)\) với \(\mathrm{OPT}(\sigma)\).
8. **Thử nhiều chuỗi:** bao gồm chuỗi ngắn, chuỗi đối kháng, chuỗi có cấu trúc và chuỗi sinh ngẫu nhiên.
9. **Báo cáo giới hạn:** nêu rõ kết quả là thực nghiệm trên tập chuỗi hay là chứng minh worst-case.

Nếu OPT được tính bằng bộ giải xấp xỉ, không được xem chi phí của nó là giá trị tối ưu chính xác. Có thể báo cáo riêng cận dưới, cận trên của OPT hoặc khoảng cách tối ưu nếu bộ giải cung cấp chứng nhận.

## 9. Dùng benchmark để đo khoảng cách tối ưu

Với bài toán tối thiểu hóa và \(\mathrm{OPT}(\sigma)>0\), có thể tính:

\[
R(\sigma)=
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\]

Khoảng cách tương đối so với OPT:

\[
G(\sigma)=
\frac{\mathrm{ALG}(\sigma)-\mathrm{OPT}(\sigma)}
{\mathrm{OPT}(\sigma)}
\]

Ví dụ, nếu online có chi phí 15 và OPT có chi phí 12:

\[
R=\frac{15}{12}=1{,}25
\]

\[
G=\frac{15-12}{12}=0{,}25=25\%
\]

Online tốn hơn OPT 25% trên chuỗi đó.

Khi OPT bằng 0, tỷ số không xác định. Cần báo cáo riêng trường hợp này hoặc dùng phát biểu có hằng số cộng:

\[
\mathrm{ALG}(\sigma)
\leq
c\,\mathrm{OPT}(\sigma)+\alpha
\]

Không nên thay mẫu số 0 bằng một số rất nhỏ tùy ý vì điều đó làm tỷ số mất ý nghĩa.

## 10. Thuật toán ngẫu nhiên và OPT ngoại tuyến

Một thuật toán online có thể dùng ngẫu nhiên để lựa chọn hành động. Khi đó chi phí phụ thuộc vào chuỗi yêu cầu và các lựa chọn ngẫu nhiên nội bộ.

Một phát biểu cạnh tranh ngẫu nhiên thường có dạng:

\[
\mathbb{E}_{R}[\mathrm{ALG}(\sigma,R)]
\leq
c\,\mathrm{OPT}(\sigma)+\alpha
\]

Trong đó:

- \(\sigma\) là chuỗi yêu cầu cố định.
- \(R\) là ngẫu nhiên nội bộ của thuật toán.
- Kỳ vọng lấy theo các lựa chọn ngẫu nhiên của online.
- OPT biết toàn bộ chuỗi \(\sigma\) nhưng không được dùng để thay đổi chuỗi.

Đây thường là phân tích trước đối thủ không nhìn thấy các lựa chọn ngẫu nhiên (oblivious adversary). Nếu đối thủ có thể quan sát kết quả ngẫu nhiên rồi chọn yêu cầu tiếp theo, mô hình đối thủ thích nghi khác và cần phát biểu riêng.

Không nên so sánh kỳ vọng của online với một OPT được tính trên chuỗi khác. Hai bên phải chịu cùng một chuỗi yêu cầu để tỷ lệ có ý nghĩa.

## 11. Những điều kiện để benchmark công bằng

Một bộ giải offline chỉ là mốc đối chiếu hợp lệ khi giữ cùng:

- **Đầu vào:** đúng cùng chuỗi yêu cầu, không thay đổi thứ tự hoặc bỏ yêu cầu.
- **Trạng thái ban đầu:** cùng cache, hàng đợi, tài nguyên hoặc cấu hình khởi tạo.
- **Ràng buộc:** cùng dung lượng, giới hạn hành động, thời hạn và quy tắc hợp lệ.
- **Mục tiêu:** cùng hàm chi phí, chẳng hạn số miss, tổng thời gian hoặc số lần di chuyển.
- **Phạm vi chi phí:** thống nhất có tính khởi tạo, tiền xử lý, I/O và bộ nhớ hay không.

Offline chỉ được hưởng lợi từ việc biết trước tương lai. Nếu nó được cấp thêm tài nguyên hoặc được chấm theo hàm mục tiêu khác, kết quả không còn đo riêng giá trị của thông tin tương lai.

## 12. Khi không tính được OPT chính xác

Có bài toán mà bộ giải offline tối ưu khó tính hoặc tốn quá nhiều thời gian. Khi đó có thể:

- Dùng bộ giải chính xác cho các trường hợp nhỏ để làm chuẩn.
- Dùng một định lý hoặc công thức tối ưu đã được chứng minh.
- Dùng quy hoạch động hoặc tìm kiếm có cắt tỉa khi kích thước vừa phải.
- Dùng cận dưới đã chứng minh cho OPT để xây dựng bảo đảm.
- Dùng nghiệm xấp xỉ nhưng phải báo rõ hệ số xấp xỉ và giới hạn của nó.

Nếu chỉ có một heuristic offline, kết quả của nó là baseline thực nghiệm chứ chưa chắc là OPT. Một thuật toán online tốt hơn heuristic trên một chuỗi không có nghĩa nó tốt hơn nghiệm tối ưu ngoại tuyến.

Nếu có cận dưới \(L(\sigma)\leq\mathrm{OPT}(\sigma)\), một chứng minh dạng:

\[
\mathrm{ALG}(\sigma)\leq cL(\sigma)
\]

cũng suy ra:

\[
\mathrm{ALG}(\sigma)\leq c\,\mathrm{OPT}(\sigma)
\]

Đây là cách dùng cận dưới để chứng minh cạnh tranh khi không cần tính OPT chính xác.

## 13. Đọc kết quả thực nghiệm đúng cách

Một bảng benchmark có thể chứa:

| Chuỗi yêu cầu | Chi phí online | Chi phí OPT | Tỷ số online/OPT |
|---|---:|---:|---:|
| \(\sigma_1\) | 15 | 12 | 1,25 |
| \(\sigma_2\) | 20 | 20 | 1,00 |
| \(\sigma_3\) | 31 | 25 | 1,24 |

Các tỷ số này mô tả những chuỗi đã thử. Chúng không chứng minh tỷ lệ cạnh tranh worst-case của thuật toán.

Để có bảo đảm lý thuyết, cần chứng minh:

\[
\forall\sigma,\quad
\mathrm{ALG}(\sigma)
\leq c\,\mathrm{OPT}(\sigma)+\alpha
\]

Thực nghiệm hữu ích để tìm chuỗi gây bất lợi, phát hiện sai sót trong triển khai và đánh giá mức độ gần OPT trên workload thực tế. Chứng minh lý thuyết mới bảo đảm giới hạn cho mọi chuỗi thuộc mô hình.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng offline chỉ là thuật toán online chạy nhanh hơn:** khác biệt chính là offline biết toàn bộ chuỗi tương lai.
- **So sánh trên hai chuỗi khác nhau:** OPT và ALG phải nhận cùng chuỗi yêu cầu.
- **Cho offline thêm tài nguyên:** khi đó benchmark không còn đo riêng lợi ích của thông tin tương lai.
- **Gọi heuristic là OPT:** chỉ bộ giải chính xác hoặc giá trị được chứng minh tối ưu mới là OPT.
- **Nhầm tỷ số trên một chuỗi với competitive ratio:** tỷ số thực nghiệm không chứng minh cận worst-case.
- **Bỏ qua trạng thái ban đầu:** cache hoặc cấu trúc dữ liệu khởi tạo khác nhau làm thay đổi chi phí.
- **Không thống nhất hàm chi phí:** số miss, thời gian CPU và I/O là các mục tiêu khác nhau.
- **Bỏ qua trường hợp OPT bằng 0:** tỷ số không xác định và cần xử lý riêng.
- **Không nêu mô hình đối thủ với thuật toán ngẫu nhiên:** oblivious và adaptive adversary có thể dẫn đến bảo đảm khác nhau.
- **So sánh online với bộ giải offline xấp xỉ mà không ghi chú:** giá trị baseline khi đó có thể cao hơn OPT thật.

## 15. Tự kiểm tra

**Câu 1.** \(\mathrm{OPT}(\sigma)\) biểu diễn điều gì?

Đáp án: chi phí nhỏ nhất mà một chiến lược ngoại tuyến hợp lệ có thể đạt trên chính chuỗi \(\sigma\), khi biết toàn bộ chuỗi trước khi quyết định.

**Câu 2.** Offline khác online ở thông tin nào?

Đáp án: offline biết trước toàn bộ yêu cầu tương lai; online phải quyết định khi yêu cầu đến.

**Câu 3.** Với bài toán tối thiểu hóa, tỷ lệ cạnh tranh thường được tính thế nào?

Đáp án:

\[
\sup_{\sigma:\mathrm{OPT}(\sigma)>0}
\frac{\mathrm{ALG}(\sigma)}{\mathrm{OPT}(\sigma)}
\]

**Câu 4.** Vì sao MIN trong paging có thể loại trang có lần sử dụng tiếp theo xa nhất?

Đáp án: biết trước chuỗi giúp tránh loại trang cần dùng sớm; lập luận trao đổi cho thấy quyết định đó không làm tăng số miss so với một chiến lược tối ưu bất kỳ.

**Câu 5.** Trong bài toán thuê hay mua, OPT khi biết trước số ngày \(D\) là gì?

Đáp án:

\[
\mathrm{OPT}(D)=\min(D,B)
\]

**Câu 6.** Tỷ số online/OPT trên một chuỗi có chứng minh competitive ratio worst-case không?

Đáp án: không. Nó chỉ là kết quả trên chuỗi đó; cần chứng minh bất đẳng thức cho mọi chuỗi hợp lệ.

**Câu 7.** Nếu bộ giải offline chỉ là heuristic, có thể gọi chi phí của nó là OPT không?

Đáp án: không, trừ khi có chứng minh nó luôn đạt tối ưu; nếu không, phải gọi là baseline hoặc nghiệm xấp xỉ.

**Câu 8.** Vì sao benchmark phải dùng cùng trạng thái ban đầu và cùng hàm chi phí?

Đáp án: để khác biệt trong kết quả chỉ phản ánh chiến lược quyết định và thông tin tương lai, không phải khác biệt điều kiện đánh giá.

## 16. Kết nối với phân tích thuật toán

Bộ giải tối ưu ngoại tuyến cung cấp mốc lý thuyết để đo cái giá của việc phải quyết định khi chưa biết tương lai. Với cùng chuỗi yêu cầu, trạng thái ban đầu, ràng buộc và hàm chi phí, OPT cho biết mức chi phí thấp nhất mà một chiến lược biết trước toàn bộ chuỗi có thể đạt.

Tỷ lệ cạnh tranh so sánh chi phí online với OPT trên mọi chuỗi trong mô hình. Bộ giải offline cũng có thể được dùng làm benchmark thực nghiệm, nhưng cần phân biệt nghiệm tối ưu chính xác với heuristic hoặc nghiệm xấp xỉ. Nêu rõ thông tin tương lai, điều kiện hợp lệ và cách đo chi phí giúp phép đối chiếu phản ánh đúng năng lực của thuật toán trực tuyến.
