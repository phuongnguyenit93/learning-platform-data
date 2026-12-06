# Đối chiếu lời giải chính xác, lời giải số và mô phỏng

Trong chương **Mô hình và thực hành**, bài học này so sánh ba cách nghiên cứu một bài toán: tìm lời giải chính xác từ mô hình toán học, tính nghiệm gần đúng bằng thuật toán số và chạy mô phỏng để quan sát hành vi của mô hình trong nhiều điều kiện. Ba cách tiếp cận có liên hệ chặt chẽ nhưng trả lời những câu hỏi khác nhau. Lời giải chính xác cho biết hệ quả toán học của mô hình khi có thể suy ra bằng lập luận hoặc công thức; lời giải số tạo giá trị gần đúng với sai số được phân tích; mô phỏng thực hiện mô hình trên máy tính để khảo sát diễn biến, kịch bản hoặc phân bố kết quả. Một mô phỏng có thể dùng bộ giải số bên trong, vì vậy ba cách này không phải lúc nào cũng loại trừ nhau.

Bài học thuộc mô-đun **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Việc đối chiếu ba cách tiếp cận giúp lựa chọn phương pháp phù hợp, hiểu giới hạn của kết quả tính toán và giải thích rõ điều gì đã được chứng minh, điều gì được xấp xỉ và điều gì được quan sát qua mô hình.

Sau bài học, người học có thể:

- Phân biệt bài toán, mô hình, lời giải chính xác, lời giải số và mô phỏng.
- Giải thích lời giải chính xác luôn chính xác đối với các giả thiết của mô hình, không tự động chính xác với thế giới thực.
- Nhận diện khi nào có thể dùng lời giải giải tích hoặc biểu diễn chính xác.
- Mô tả cách thuật toán số xấp xỉ nghiệm và cách đánh giá sai số.
- Giải thích mô phỏng là một thí nghiệm tính toán trên mô hình, có thể mang tính tất định hoặc ngẫu nhiên.
- So sánh đầu ra, chi phí, độ tin cậy và giới hạn của ba cách tiếp cận.
- Phân biệt sai số số học, bất định do lấy mẫu và sai số mô hình.
- Dùng một ví dụ chung để đối chiếu công thức chính xác, phương pháp Euler và mô phỏng nhiều kịch bản.
- Kiểm tra kết quả bằng nghiệm tham chiếu, hội tụ theo bước lưới, phần dư và phân tích độ nhạy.
- Báo cáo rõ giả thiết, phương pháp, tham số, sai số và phạm vi áp dụng.

## 1. Bắt đầu từ cùng một bài toán

Trước khi chọn cách giải, cần phát biểu bài toán bằng các thành phần:

1. **Đầu vào:** dữ liệu, tham số, điều kiện ban đầu và điều kiện biên.
2. **Mô hình:** phương trình, hệ phương trình, quy tắc chuyển trạng thái hoặc phân bố xác suất.
3. **Đầu ra cần tìm:** nghiệm, quỹ đạo, giá trị tối ưu, xác suất hoặc thống kê.
4. **Tiêu chí chấp nhận:** điều kiện đúng, sai số cho phép hoặc độ tin cậy cần đạt.

Ví dụ, mô hình làm nguội của một vật có nhiệt độ `T(t)` trong môi trường có nhiệt độ không đổi `T_a` có thể được mô tả bởi:

\[
\frac{dT}{dt}=-k(T-T_a),\qquad T(0)=T_0,
\]

trong đó `k>0` là hệ số làm nguội, `T_0` là nhiệt độ ban đầu. Câu hỏi có thể là tìm nhiệt độ sau một khoảng thời gian `t`, hoặc xác định thời điểm vật đạt một ngưỡng nhiệt độ.

Từ cùng mô hình này, ta có thể:

- Giải phương trình vi phân để tìm công thức chính xác.
- Dùng thuật toán số để tính nhiệt độ tại các thời điểm rời rạc.
- Mô phỏng nhiều kịch bản với các tham số hoặc điều kiện môi trường khác nhau.

Điểm xuất phát giống nhau giúp so sánh có ý nghĩa. Nếu ba phương pháp dùng các mô hình hoặc giả thiết khác nhau, sự khác biệt kết quả có thể đến từ mô hình chứ không chỉ từ cách tính.

## 2. Lời giải chính xác

**Lời giải chính xác** (*exact solution*) là một đối tượng thỏa mãn chính xác bài toán toán học theo định nghĩa và các giả thiết đã nêu. Nó có thể được biểu diễn bằng công thức, một biểu thức ký hiệu, một tập nghiệm hoặc một đặc trưng toán học được chứng minh.

Ví dụ:

\[
x^2-2=0
\]

có hai nghiệm chính xác:

\[
x=\pm\sqrt2.
\]

Giá trị `\sqrt2` là chính xác dù khai triển thập phân của nó vô hạn. Viết `1.41421356` chỉ là một biểu diễn số gần đúng của nghiệm đó.

### Lời giải giải tích và biểu diễn chính xác

Trong nhiều môn học, cụm từ **lời giải giải tích** (*analytical solution*) thường chỉ lời giải thu được bằng biến đổi toán học, công thức hoặc lập luận giải tích. Lời giải đó có thể ở dạng:

- Công thức đóng, chẳng hạn `x(t)=C e^{-kt}`.
- Nghiệm ký hiệu, chẳng hạn `x=\sqrt2`.
- Nghiệm ẩn được xác định bởi phương trình.
- Tích phân xác định hoặc chuỗi hội tụ, dù không rút gọn thành hàm sơ cấp.
- Một định lý hoặc đặc trưng chứng minh được mà không cần tính gần đúng từng giá trị.

Không nên đồng nhất “chính xác” với “có công thức ngắn”. Một biểu thức tích phân có thể là biểu diễn chính xác, dù muốn có giá trị thập phân vẫn phải dùng phép tính số.

### Ưu điểm

- Làm rõ quan hệ giữa biến và tham số.
- Có thể chứng minh tính duy nhất, tính tồn tại hoặc các tính chất của nghiệm.
- Cho phép phân tích giới hạn, xu hướng và hành vi tiệm cận.
- Có thể dùng làm nghiệm tham chiếu để đánh giá thuật toán số.
- Không có sai số rời rạc hóa khi biểu thức được suy ra chính xác.

### Giới hạn

- Không phải bài toán nào cũng có nghiệm giải tích dạng hữu ích.
- Công thức có thể quá phức tạp để đánh giá ổn định bằng số.
- Nghiệm chính xác của mô hình vẫn có thể không phản ánh đầy đủ hệ thống thực tế.
- Khi đầu vào là dữ liệu đo có sai số, công thức chính xác không loại bỏ bất định của dữ liệu.

## 3. Lời giải số

**Lời giải số** (*numerical solution*) là giá trị hoặc dãy giá trị được tính bằng thuật toán số để xấp xỉ nghiệm của bài toán. Thuật toán thường thực hiện hữu hạn phép toán trên máy tính và sử dụng biểu diễn số hữu hạn.

Ví dụ, thay vì giữ nghiệm `\sqrt2`, ta có thể tính:

\[
\tilde x=1.41421356.
\]

Ký hiệu `\tilde x` nhấn mạnh đây là giá trị gần đúng. Chất lượng của nó cần được đánh giá bằng sai số, phần dư, cận lý thuyết hoặc kiểm tra hội tụ.

### Một số dạng lời giải số

- **Phương pháp trực tiếp:** dùng một số hữu hạn phép toán để giải hệ tuyến tính hoặc phân tích ma trận.
- **Phương pháp lặp:** tạo dãy nghiệm gần đúng và dừng theo tiêu chí, ví dụ Newton hoặc Jacobi.
- **Rời rạc hóa:** thay miền liên tục bằng lưới hữu hạn, ví dụ phần tử hữu hạn hoặc sai phân hữu hạn.
- **Tích phân số:** thay tích phân bằng tổng có trọng số, ví dụ quy tắc hình thang hoặc Simpson.
- **Tối ưu số:** cập nhật tham số qua các bước để tiến gần điểm tối ưu.

### Ưu điểm

- Áp dụng được cho nhiều bài toán không có công thức giải tích thuận tiện.
- Có thể xử lý hệ lớn, miền phức tạp và mô hình nhiều biến.
- Cho phép chọn độ chính xác và chi phí tính toán theo yêu cầu.
- Có thể kết hợp với dữ liệu thực và thư viện tính toán.

### Giới hạn

- Có sai số làm tròn do biểu diễn hữu hạn.
- Có sai số cắt cụt hoặc rời rạc hóa do thay quá trình liên tục bằng bước hữu hạn.
- Thuật toán lặp có thể hội tụ chậm, phân kỳ hoặc dừng ở nghiệm không mong muốn.
- Một bài toán kém điều kiện có thể khuếch đại nhiễu nhỏ.
- Giá trị được in nhiều chữ số không đồng nghĩa tất cả chữ số đều đúng.

## 4. Mô phỏng

**Mô phỏng** (*simulation*) là thí nghiệm tính toán trong đó máy tính thực thi một mô hình để quan sát hành vi của hệ thống theo thời gian, theo không gian hoặc qua nhiều kịch bản.

Mô phỏng có thể:

- Tất định: cùng đầu vào và trạng thái ban đầu cho cùng một kết quả.
- Ngẫu nhiên: dùng biến ngẫu nhiên để mô tả sự kiện, nhiễu hoặc bất định.
- Liên tục: mô tả đại lượng thay đổi liên tục, thường bằng phương trình vi phân và bộ giải số.
- Rời rạc theo sự kiện: trạng thái chỉ thay đổi khi có sự kiện như yêu cầu đến, giao dịch hoàn tất hoặc tài nguyên được giải phóng.
- Theo tác tử: nhiều tác thể có trạng thái và quy tắc tương tác.

Mô phỏng thường tạo ra nhiều đầu ra hơn một nghiệm đơn lẻ: quỹ đạo theo thời gian, phân bố kết quả, tần suất sự kiện, khoảng tin cậy hoặc các chỉ số hiệu năng.

### Mô phỏng có thể dùng lời giải số

Nếu mô phỏng một hệ liên tục bằng cách tích phân phương trình vi phân trên từng bước thời gian, bộ mô phỏng đang sử dụng một phương pháp số. Vì vậy:

- Lời giải số mô tả cách tính gần đúng một nghiệm hoặc đại lượng.
- Mô phỏng mô tả một thí nghiệm tính toán rộng hơn trên mô hình.

Một mô phỏng có thể bao gồm bộ giải số, bộ sinh số ngẫu nhiên, quy tắc sự kiện, logic tương tác, ghi nhận dữ liệu và phân tích thống kê.

### Ưu điểm

- Khảo sát được hệ thống phức tạp khó phân tích bằng công thức.
- So sánh nhiều kịch bản mà không cần thử trực tiếp trên hệ thống thật.
- Quan sát hành vi theo thời gian và tương tác giữa các thành phần.
- Đánh giá rủi ro hoặc xác suất khi có bất định.
- Thử nghiệm các chính sách điều khiển hoặc cấu hình khác nhau.

### Giới hạn

- Kết quả chỉ đáng tin trong phạm vi mô hình và giả thiết được mô tả.
- Mô phỏng ngẫu nhiên có sai số lấy mẫu.
- Mô phỏng liên tục có thể có sai số số học và rời rạc hóa.
- Mô hình có thể bỏ qua cơ chế quan trọng hoặc dùng tham số chưa được hiệu chỉnh.
- Một số lần chạy không đủ để kết luận về hành vi hiếm hoặc phần đuôi phân bố.

## 5. Bảng đối chiếu ba cách tiếp cận

| Tiêu chí | Lời giải chính xác | Lời giải số | Mô phỏng |
|---|---|---|---|
| Mục tiêu | Xác định nghiệm hoặc tính chất đúng theo mô hình | Tính gần đúng nghiệm hoặc đại lượng | Quan sát hành vi của mô hình qua thí nghiệm tính toán |
| Đầu ra | Công thức, nghiệm ký hiệu, đặc trưng chứng minh được | Giá trị, vectơ hoặc dãy số gần đúng | Quỹ đạo, mẫu, thống kê hoặc kịch bản |
| Sai số tính toán | Không có sai số xấp xỉ nếu biểu thức được giữ chính xác | Có sai số làm tròn và sai số phương pháp | Có thể có cả sai số bộ giải và sai số lấy mẫu |
| Phạm vi | Phù hợp khi có thể phân tích toán học | Phù hợp với bài toán có thể tính gần đúng | Phù hợp với hệ phức tạp hoặc cần khảo sát nhiều tình huống |
| Khả năng chứng minh | Có thể chứng minh tính chất của nghiệm | Có thể có cận sai số hoặc chứng nhận | Cần kiểm chứng mô hình, mã mô phỏng và phân tích thống kê |
| Chi phí | Có thể thấp nếu công thức đơn giản, rất cao nếu biến đổi khó | Phụ thuộc kích thước, độ chính xác và thuật toán | Có thể cao do nhiều bước thời gian hoặc nhiều lần chạy |
| Bất định | Không tự mô tả bất định nếu mô hình tất định | Có thể truyền bất định qua tính toán | Có thể mô hình hóa trực tiếp biến thiên và phân bố |
| Giới hạn chính | Không phải lúc nào cũng có biểu thức hữu ích | Phụ thuộc sai số và độ ổn định | Phụ thuộc tính trung thực của mô hình và thiết kế thí nghiệm |

Không có cách tiếp cận nào luôn tốt hơn. Cần chọn dựa trên câu hỏi cần trả lời, cấu trúc bài toán, dữ liệu và yêu cầu tin cậy.

## 6. Ví dụ chung: mô hình làm nguội

Xét vật có nhiệt độ ban đầu `T_0` đặt trong môi trường nhiệt độ không đổi `T_a`. Theo định luật làm nguội Newton:

\[
\frac{dT}{dt}=-k(T-T_a),\qquad T(0)=T_0,
\]

với `k>0`.

Để minh họa, chọn:

\[
T_0=80^\circ C,\qquad
T_a=20^\circ C,\qquad
k=0.2\ \text{phút}^{-1}.
\]

Ta muốn ước lượng nhiệt độ sau 5 phút.

### 6.1. Lời giải chính xác

Tách biến:

\[
\frac{dT}{T-T_a}=-k\,dt.
\]

Lấy tích phân:

\[
\ln|T-T_a|=-kt+C.
\]

Dùng điều kiện ban đầu `T(0)=T_0`, ta được:

\[
\boxed{T(t)=T_a+(T_0-T_a)e^{-kt}.}
\]

Thay các tham số và `t=5`:

\[
T(5)=20+60e^{-1}
\approx42.0728^\circ C.
\]

Đây là giá trị chính xác theo mô hình làm nguội đã cho; số thập phân `42.0728` là cách hiển thị gần đúng của biểu thức chính xác.

### 6.2. Lời giải số bằng Euler tiến

Phương pháp Euler tiến xấp xỉ đạo hàm tại thời điểm hiện tại:

\[
T_{n+1}=T_n+h[-k(T_n-T_a)],
\]

hay:

\[
\boxed{T_{n+1}=T_n-kh(T_n-T_a).}
\]

Với bước thời gian `h=1` phút:

\[
T_{n+1}=T_n-0.2(T_n-20).
\]

Bắt đầu từ `T_0=80`:

| Thời điểm (phút) | Nhiệt độ Euler (°C) |
|---:|---:|
| 0 | 80.0000 |
| 1 | 68.0000 |
| 2 | 58.4000 |
| 3 | 50.7200 |
| 4 | 44.5760 |
| 5 | 39.6608 |

Ở thời điểm 5 phút, Euler cho `39.6608°C`, thấp hơn giá trị giải tích khoảng:

\[
|42.0728-39.6608|\approx2.4120^\circ C.
\]

Đây là sai số của phương pháp với bước thời gian đã chọn. Nếu giảm `h` và giữ nguyên khoảng thời gian mô phỏng, kết quả Euler tiến gần nghiệm chính xác trong điều kiện hội tụ phù hợp. Việc giảm bước làm tăng số bước tính, nên cần cân bằng độ chính xác và chi phí.

### 6.3. Mô phỏng nhiều kịch bản

Trong thực tế, hệ số làm nguội có thể thay đổi theo luồng khí, hình dạng vật, vị trí đặt cảm biến hoặc điều kiện môi trường. Ta có thể mô phỏng nhiều kịch bản bằng cách cho `k` biến thiên trong một khoảng, chẳng hạn lấy các giá trị từ một phân bố đã hiệu chỉnh bằng dữ liệu.

Mỗi lần chạy:

1. Lấy một giá trị `k` theo mô hình bất định.
2. Giữ hoặc thay đổi nhiệt độ môi trường theo kịch bản.
3. Tính quỹ đạo nhiệt độ bằng công thức giải tích nếu mô hình vẫn có dạng đóng, hoặc dùng bộ giải số nếu mô hình mở rộng.
4. Lưu nhiệt độ sau 5 phút.
5. Lặp lại nhiều lần và tổng hợp trung bình, độ lệch chuẩn, các phân vị hoặc xác suất nhiệt độ thấp hơn một ngưỡng.

Đầu ra lúc này không chỉ là một nhiệt độ duy nhất. Ta có một phân bố các nhiệt độ có thể xảy ra dưới giả thiết về biến thiên của tham số. Phân bố đó phản ánh cả mô hình bất định và cách lấy mẫu; nó không phải một “nghiệm chính xác” duy nhất của mô hình tất định ban đầu.

Nếu mô phỏng giữ `k=0.2`, `T_a=20°C` cố định và dùng cùng phương pháp Euler với `h=1`, nó sẽ cho đúng quỹ đạo Euler ở bảng trên. Điều đó cho thấy mô phỏng có thể chứa lời giải số bên trong; sự khác nhau nằm ở câu hỏi và phạm vi thí nghiệm mà mô phỏng thực hiện.

## 7. Khi nào nên chọn lời giải chính xác?

Ưu tiên tìm lời giải chính xác khi:

- Bài toán có cấu trúc cho phép giải bằng đại số hoặc giải tích.
- Cần chứng minh tồn tại, duy nhất, tính đối xứng hoặc hành vi giới hạn.
- Cần nghiệm tham chiếu để đánh giá thuật toán số.
- Muốn hiểu ảnh hưởng của tham số bằng biểu thức tổng quát.
- Công thức chính xác có thể được đánh giá ổn định và hiệu quả.

Ví dụ, công thức nghiệm của phương trình bậc hai hữu ích để phân tích điều kiện có nghiệm và phụ thuộc của nghiệm vào các hệ số. Với một hệ phương trình tuyến tính nhỏ có cấu trúc đặc biệt, nghiệm ký hiệu có thể giúp kiểm tra kết quả của chương trình.

Tuy nhiên, nếu công thức quá phức tạp, việc tính số trực tiếp từ công thức có thể không ổn định. Khi đó cần đánh giá cách triển khai, không chỉ nhìn vào tính chính xác về mặt ký hiệu.

## 8. Khi nào nên chọn lời giải số?

Lời giải số phù hợp khi:

- Không có công thức giải tích hữu ích.
- Bài toán có kích thước lớn hoặc nhiều biến.
- Cần kết quả số cho đầu vào cụ thể.
- Có thuật toán với tính hội tụ, ổn định và sai số có thể đánh giá.
- Cần tính lặp lại cho nhiều bộ dữ liệu.

Ví dụ:

- Giải hệ tuyến tính lớn trong mô phỏng kỹ thuật.
- Tìm nghiệm phương trình phi tuyến.
- Tối ưu tham số của mô hình.
- Tích phân hàm chỉ biết qua dữ liệu.
- Giải phương trình vi phân bằng phương pháp số.

Khi chọn phương pháp, cần xem xét độ phức tạp, bộ nhớ, điều kiện bài toán, sai số mục tiêu và cấu trúc dữ liệu.

## 9. Khi nào nên dùng mô phỏng?

Mô phỏng hữu ích khi câu hỏi liên quan đến hành vi của cả hệ thống, đặc biệt khi:

- Nhiều thành phần tương tác.
- Có sự kiện rời rạc hoặc trạng thái thay đổi theo quy tắc.
- Có biến ngẫu nhiên hoặc bất định đầu vào.
- Cần so sánh các chính sách, cấu hình hoặc kịch bản.
- Không thể thử nghiệm an toàn, rẻ hoặc nhanh trên hệ thống thật.
- Cần phân tích phân bố đầu ra thay vì chỉ một nghiệm.

Ví dụ trong khoa học máy tính:

- Mô phỏng hàng đợi yêu cầu để ước lượng thời gian chờ và tỷ lệ mất gói.
- Mô phỏng mạng để khảo sát nghẽn khi lưu lượng tăng.
- Mô phỏng hệ thống phân tán để nghiên cứu độ trễ và lỗi nút.
- Mô phỏng Monte Carlo để ước lượng xác suất hoặc kỳ vọng khó tính trực tiếp.
- Mô phỏng tác tử để khảo sát hành vi của nhiều thành phần tương tác.

Mô phỏng không thay thế việc xác định bài toán. Cần biết rõ trạng thái, quy tắc chuyển trạng thái, tham số, phân bố ngẫu nhiên và đại lượng sẽ đo.

## 10. Kiểm chứng và xác nhận mô hình

Hai câu hỏi cần được tách biệt:

**Kiểm chứng** (*verification*): chương trình có thực hiện đúng mô hình và thuật toán đã đặc tả không?

**Xác nhận** (*validation*): mô hình có mô tả đủ phù hợp hệ thống hoặc hiện tượng thực tế cho mục đích sử dụng không?

Ví dụ, chương trình mô phỏng hàng đợi có thể triển khai chính xác quy tắc FIFO, thời gian phục vụ và phân bố đến đã khai báo. Đó là vấn đề kiểm chứng. Nhưng nếu phân bố đến được chọn không giống lưu lượng thực, mô phỏng vẫn có thể không dự đoán đúng hệ thống thật. Đó là vấn đề xác nhận mô hình.

Các cách kiểm chứng thường dùng:

- Kiểm tra đơn vị và kiểm tra từng quy tắc chuyển trạng thái.
- So sánh với nghiệm chính xác trên trường hợp đơn giản.
- So sánh với kết quả đã biết hoặc dữ liệu tham chiếu.
- Kiểm tra bảo toàn đại lượng, ràng buộc và bất biến.
- Thay đổi bước lưới để xem nghiệm số có hội tụ.
- Lặp lại mô phỏng với cùng hạt giống ngẫu nhiên để kiểm tra khả năng tái lập.

Các cách xác nhận thường dùng:

- So sánh đầu ra với dữ liệu đo độc lập.
- Kiểm tra mô hình trên nhiều điều kiện vận hành.
- Phân tích sai lệch và phần dư.
- Tham khảo hiểu biết chuyên môn về cơ chế của hệ thống.
- Đánh giá xem độ chính xác đạt được có phù hợp mục đích sử dụng không.

## 11. Sai số và bất định trong ba cách tiếp cận

Không phải mọi khác biệt đều là sai số cùng loại.

### Với lời giải chính xác

Biểu thức chính xác không có sai số giải tích, nhưng vẫn có thể có:

- Sai số do mô hình không phản ánh thực tế.
- Sai số dữ liệu đầu vào.
- Sai số khi chuyển biểu thức sang số thập phân để hiển thị hoặc dùng tiếp.

### Với lời giải số

Các nguồn sai số có thể gồm:

- Sai số làm tròn.
- Sai số cắt cụt.
- Sai số rời rạc hóa.
- Sai số lặp do dừng trước khi hội tụ hoàn toàn.
- Sai số do điều kiện kém của bài toán.

### Với mô phỏng

Ngoài các sai số số học và rời rạc hóa, mô phỏng có thể có:

- Sai số lấy mẫu do chỉ chạy hữu hạn lần.
- Bất định tham số do dữ liệu hiệu chỉnh không đầy đủ.
- Sai số cấu trúc do mô hình bỏ qua cơ chế.
- Sai lệch do thiết kế kịch bản hoặc bộ sinh số ngẫu nhiên.

Một mô phỏng nhiều lần không tự động loại bỏ sai số mô hình. Tăng số lần chạy có thể giảm sai số lấy mẫu, nhưng không sửa được giả thiết sai.

## 12. Hội tụ, độ ổn định và độ nhạy

Khi đánh giá lời giải số hoặc mô phỏng, cần phân biệt:

- **Hội tụ:** kết quả tiến đến nghiệm hoặc đại lượng mục tiêu khi tăng số bước hoặc cải thiện độ phân giải theo điều kiện phù hợp.
- **Ổn định số:** sai số phát sinh trong phép tính không bị khuếch đại quá mức.
- **Độ nhạy:** đầu ra thay đổi bao nhiêu khi dữ liệu hoặc tham số đầu vào thay đổi.

Ví dụ, một bộ giải phương trình vi phân có thể hội tụ khi giảm bước thời gian, nhưng nếu bài toán rất nhạy với điều kiện ban đầu thì hai dữ liệu đầu vào gần nhau vẫn có thể tạo quỹ đạo khác nhau. Đây là độ nhạy của mô hình, không nhất thiết là lỗi thuật toán.

Với mô phỏng ngẫu nhiên, cần phân biệt hội tụ của ước lượng thống kê khi tăng số lần chạy với hội tụ của bộ giải số theo bước thời gian. Hai quá trình có nguồn sai số khác nhau.

## 13. Độ tin cậy của mô phỏng ngẫu nhiên

Giả sử mô phỏng tạo ra các kết quả độc lập `X_1,\ldots,X_N` cho một đại lượng cần ước lượng. Trung bình mẫu:

\[
\bar X_N=\frac1N\sum_{i=1}^{N}X_i
\]

là ước lượng Monte Carlo của kỳ vọng `E[X]` khi các điều kiện lấy mẫu phù hợp được thỏa mãn.

Nếu phương sai hữu hạn, sai số chuẩn của trung bình mẫu là:

\[
\operatorname{SE}(\bar X_N)=\frac{s}{\sqrt N},
\]

trong đó `s` là độ lệch chuẩn mẫu. Khi tăng số lần chạy lên 4 lần, sai số chuẩn thường giảm khoảng một nửa, nếu các mẫu độc lập và cùng phân bố.

Ước lượng này không bảo đảm mọi kết quả mô phỏng đều gần giá trị thực. Với sự kiện hiếm, số lần chạy thông thường có thể không đủ để quan sát sự kiện; cần phương pháp lấy mẫu hoặc phân tích chuyên biệt.

## 14. Chọn cách tiếp cận theo mục tiêu

| Câu hỏi | Cách tiếp cận thường phù hợp | Lý do |
|---|---|---|
| Muốn chứng minh một tính chất đúng với mọi đầu vào trong điều kiện đã nêu | Lời giải chính xác hoặc chứng minh toán học | Cần lập luận tổng quát |
| Muốn có công thức thể hiện phụ thuộc vào tham số | Lời giải chính xác | Biểu thức cho thấy quan hệ trực tiếp |
| Muốn tính nghiệm của hệ lớn không có công thức thuận tiện | Lời giải số | Có thể tính với chi phí hữu hạn và kiểm soát sai số |
| Muốn ước lượng tích phân hoặc nghiệm phương trình vi phân | Lời giải số | Có các phương pháp rời rạc hóa và cận sai số |
| Muốn so sánh nhiều kịch bản vận hành | Mô phỏng | Có thể thay đổi tham số và điều kiện |
| Muốn ước lượng xác suất của sự kiện trong hệ phức tạp | Mô phỏng ngẫu nhiên | Tạo mẫu để ước lượng phân bố hoặc xác suất |
| Muốn kiểm tra bộ giải số | Lời giải chính xác trên trường hợp chuẩn | Có nghiệm tham chiếu |
| Muốn đánh giá mô hình có phù hợp thực tế không | Xác nhận bằng dữ liệu và thí nghiệm | Cần so sánh với hệ thống thật |

Trong nhiều dự án, cách làm hiệu quả là kết hợp: dùng phân tích chính xác để hiểu cấu trúc, dùng thuật toán số để tính nghiệm, rồi mô phỏng để khảo sát biến thiên hoặc nhiều kịch bản.

## 15. Quy trình kết hợp ba cách tiếp cận

Một quy trình thực hành có thể triển khai như sau:

1. **Đặc tả bài toán:** nêu mục tiêu, đầu vào, đầu ra, điều kiện và tiêu chuẩn chấp nhận.
2. **Lập mô hình:** xác định biến trạng thái, tham số, phương trình, quy tắc và giả thiết.
3. **Tìm trường hợp giải chính xác:** dùng trường hợp đơn giản để hiểu hành vi và tạo nghiệm tham chiếu nếu có thể.
4. **Chọn phương pháp số:** xác định thuật toán, độ chính xác mong muốn, bước lưới và tiêu chí dừng.
5. **Kiểm tra thuật toán:** so sánh với nghiệm tham chiếu, kiểm tra phần dư, hội tụ và bảo toàn ràng buộc.
6. **Thiết kế mô phỏng:** xác định kịch bản, biến ngẫu nhiên, số lần chạy và đại lượng thống kê.
7. **Phân tích kết quả:** tách sai số bộ giải, sai số lấy mẫu và bất định tham số.
8. **Xác nhận mô hình:** so sánh với dữ liệu thực hoặc kết quả tham chiếu độc lập.
9. **Báo cáo:** ghi rõ mô hình, giả thiết, phương pháp, tham số, hạt giống ngẫu nhiên, sai số và giới hạn.
10. **Tái lập:** lưu mã, dữ liệu, cấu hình và môi trường chạy để người khác có thể lặp lại.

## 16. Ví dụ ứng dụng trong khoa học máy tính

### Phân tích độ trễ hệ thống

Một mô hình hàng đợi đơn giản có thể cho công thức lý thuyết về thời gian chờ nếu giả thiết phân bố đến và phục vụ được thỏa mãn. Khi hệ thống có nhiều lớp ưu tiên, retry, cache và giới hạn tài nguyên, mô phỏng sự kiện rời rạc có thể mô tả chi tiết hơn. Lời giải số có thể được dùng để giải các phương trình hoặc tối ưu tham số trong mô hình.

### Học máy

Một số mô hình có hàm mất mát và gradient xác định được về mặt giải tích. Khi mô hình lớn, thuật toán tối ưu số cập nhật tham số theo từng bước. Mô phỏng dữ liệu hoặc nhiễu đầu vào giúp khảo sát độ bền của mô hình qua nhiều kịch bản.

### Đồ họa và mô phỏng vật lý

Phương trình chuyển động đơn giản có thể có lời giải chính xác. Bộ máy vật lý thường dùng tích phân số để cập nhật vị trí và vận tốc theo thời gian. Mô phỏng toàn cảnh kết hợp nhiều vật thể, va chạm, ma sát và điều khiển tương tác.

### Mạng và hệ phân tán

Phân tích toán học có thể chứng minh giới hạn hoặc tính chất trong mô hình lý tưởng. Mô phỏng mạng giúp nghiên cứu nghẽn, mất gói, độ trễ và lỗi nút dưới các kịch bản. Các kết quả cần được đối chiếu với dữ liệu đo để đánh giá mức phù hợp.

## 17. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Coi lời giải chính xác của mô hình là mô tả chính xác thế giới thực | Mô hình có thể bỏ qua cơ chế hoặc dùng dữ liệu sai | Tách sai số mô hình khỏi sai số tính toán |
| Coi số thập phân hiển thị là nghiệm chính xác | Máy tính dùng biểu diễn hữu hạn | Ghi rõ giá trị gần đúng và sai số |
| Gọi mọi chương trình tính toán là mô phỏng | Chương trình có thể chỉ tính một nghiệm hoặc một công thức | Xác định mục tiêu và cấu trúc thí nghiệm tính toán |
| Coi mô phỏng và lời giải số là hai thứ không liên quan | Mô phỏng liên tục thường dùng bộ giải số | Chỉ rõ bộ giải là thành phần nào của mô phỏng |
| Tăng số lần chạy rồi kết luận mô hình đúng | Nhiều mẫu chỉ giảm một phần sai số lấy mẫu | Kiểm chứng mã và xác nhận mô hình riêng |
| So sánh kết quả từ các mô hình khác nhau như thể chỉ khác thuật toán | Sai khác có thể đến từ giả thiết hoặc tham số | Cố định mô hình khi đối chiếu phương pháp |
| Không kiểm tra bước thời gian | Bước quá lớn có thể làm sai lệch quỹ đạo hoặc gây mất ổn định | Thực hiện kiểm tra hội tụ theo bước |
| Chỉ báo cáo trung bình của mô phỏng | Trung bình có thể che khuất độ phân tán và sự kiện hiếm | Báo cáo thêm độ lệch chuẩn, phân vị hoặc xác suất cần thiết |
| Dùng nghiệm số mà không kiểm tra phần dư hoặc ràng buộc | Giá trị có thể chưa đáp ứng bài toán | Kiểm tra điều kiện và tiêu chí sai số |
| Không lưu hạt giống và cấu hình mô phỏng | Khó tái lập kết quả ngẫu nhiên | Ghi seed, tham số, dữ liệu và phiên bản công cụ |

## 18. Ghi nhớ

- Lời giải chính xác là nghiệm hoặc đặc trưng đúng theo mô hình và giả thiết đã nêu.
- Lời giải số là giá trị gần đúng được tính bằng thuật toán, cần đánh giá sai số và độ ổn định.
- Mô phỏng là thí nghiệm tính toán trên mô hình, có thể tất định hoặc ngẫu nhiên, liên tục hoặc rời rạc.
- Mô phỏng liên tục thường dùng phương pháp số bên trong; vì vậy mô phỏng và lời giải số có thể kết hợp.
- Lời giải chính xác của mô hình không tự động xác nhận mô hình phù hợp thực tế.
- Sai số số học, sai số rời rạc hóa, sai số lấy mẫu và sai số mô hình cần được phân tích riêng.
- Kiểm chứng hỏi chương trình có thực hiện đúng mô hình; xác nhận hỏi mô hình có phù hợp hệ thống thật hay không.
- Kết quả mô phỏng ngẫu nhiên cần được báo cáo cùng số lần chạy, hạt giống và thống kê bất định phù hợp.
- Đối chiếu với nghiệm chính xác, kiểm tra hội tụ và kiểm tra ràng buộc giúp đánh giá thuật toán số.
- Nên chọn cách tiếp cận theo câu hỏi, dữ liệu, chi phí và mức độ tin cậy cần đạt.
