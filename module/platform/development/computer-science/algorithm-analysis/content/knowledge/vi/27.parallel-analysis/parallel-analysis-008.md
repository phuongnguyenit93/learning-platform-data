# Phân biệt quy mô bài toán cố định với quy mô tăng theo tài nguyên

Khi đánh giá một chương trình song song, số bộ xử lý tăng lên chưa đủ để kết luận chương trình mở rộng tốt. Cần nói rõ **khối lượng công việc thay đổi như thế nào khi số bộ xử lý thay đổi**. Có hai cách đặt câu hỏi phổ biến:

- Giữ nguyên một bài toán rồi tăng số bộ xử lý để giải bài toán đó nhanh hơn.
- Tăng kích thước bài toán cùng với số bộ xử lý để tận dụng thêm tài nguyên.

Cách thứ nhất thường được gọi là *strong scaling* (mở rộng mạnh). Cách thứ hai thường được gọi là *weak scaling* (mở rộng yếu) hoặc phân tích theo quy mô bài toán tăng theo tài nguyên. Hai phép đo trả lời những câu hỏi khác nhau. Nếu không phân biệt chúng, ta có thể đưa ra kết luận sai về tốc độ, hiệu quả và khả năng mở rộng của thuật toán.

## 1. Mô tả bài toán và tài nguyên

Gọi:

- \(n\) là kích thước đầu vào hoặc tham số mô tả khối lượng công việc.
- \(p\) là số bộ xử lý, lõi CPU hoặc đơn vị thực thi có thể hoạt động đồng thời.
- \(T_p(n)\) là thời gian chạy bài toán kích thước \(n\) trên \(p\) bộ xử lý.
- \(T_1(n)\) là thời gian chạy trên một bộ xử lý theo mô hình đo đang dùng.
- \(W(n)\) là tổng công việc cần thực hiện, thường được đo bằng số phép toán hoặc thời gian tuần tự tương ứng.
- \(D(n)\) là độ dài đường găng (*span*): thời gian của chuỗi phụ thuộc dài nhất nếu có đủ bộ xử lý để thực hiện mọi công việc độc lập cùng lúc.

Khi so sánh các cấu hình, cần cố định hoặc công bố rõ những yếu tố như loại CPU, bộ nhớ, hệ thống kết nối, trình biên dịch, cấu hình luồng và cách đo thời gian. Nếu thay đổi cả phần cứng lẫn đầu vào mà không ghi nhận, ta khó xác định nguyên nhân khiến kết quả thay đổi.

Ký hiệu \(n\) không nhất thiết là số phần tử của một mảng. Với phép nhân ma trận, \(n\) có thể là chiều ma trận; với đồ thị, nó có thể là số đỉnh và số cạnh; với mô phỏng, nó có thể là số hạt hoặc số bước thời gian. Khi có nhiều tham số, nên viết rõ vector kích thước, chẳng hạn \(n=(V,E)\), thay vì ép mọi trường hợp vào một con số.

## 2. Quy mô bài toán cố định: strong scaling

Trong strong scaling, ta giữ nguyên đầu vào:

\[
n(p)=n_0
\]

Sau đó tăng \(p\) và quan sát \(T_p(n_0)\). Câu hỏi là: **cùng một công việc có thể hoàn thành nhanh hơn bao nhiêu khi cấp thêm bộ xử lý?**

Ví dụ, một chương trình xử lý đúng \(100\) triệu bản ghi. Ta chạy chương trình với 1, 2, 4, 8 và 16 lõi, luôn giữ nguyên tập dữ liệu và kết quả cần tạo. Đây là phép đo strong scaling.

### 2.1. Speedup và efficiency

Speedup trên \(p\) bộ xử lý được định nghĩa:

\[
S_p(n_0)=\frac{T_1(n_0)}{T_p(n_0)}
\]

Nếu thời gian chạy giảm còn một nửa thì speedup bằng 2. Nếu thời gian không đổi dù tăng gấp đôi số bộ xử lý thì speedup vẫn bằng 1.

Hiệu quả sử dụng bộ xử lý là:

\[
E_p(n_0)=\frac{S_p(n_0)}{p}
=\frac{T_1(n_0)}{pT_p(n_0)}
\]

Trong trường hợp lý tưởng, \(S_p=p\) và \(E_p=1\), tức mỗi lần tăng gấp đôi số bộ xử lý thì thời gian giảm một nửa. Thực tế thường thấp hơn do phần tuần tự, phụ thuộc dữ liệu, mất cân bằng tải, giao tiếp, đồng bộ và tranh chấp tài nguyên.

Không nên chỉ báo cáo speedup. Chẳng hạn speedup bằng 8 trên 16 lõi nghe có vẻ lớn, nhưng hiệu quả chỉ bằng \(8/16=50\%\). Hai con số cho biết hai khía cạnh khác nhau: speedup mô tả mức rút ngắn thời gian; efficiency mô tả mức sử dụng tài nguyên tương đối.

### 2.2. Định luật Amdahl và giới hạn của bài toán cố định

Giả sử một phần \(f\) của thời gian tuần tự là không thể song song hóa, còn phần \(1-f\) có thể chia đều cho \(p\) bộ xử lý. Bỏ qua chi phí giao tiếp và đồng bộ, thời gian chuẩn hóa trên \(p\) bộ xử lý là:

\[
\frac{T_p}{T_1}=f+\frac{1-f}{p}
\]

Do đó:

\[
S_p=\frac{1}{f+(1-f)/p}
\]

Đây là mô hình Amdahl. Khi \(p\) tăng rất lớn, thành phần \((1-f)/p\) tiến về 0, nhưng phần tuần tự \(f\) vẫn còn:

\[
\lim_{p\to\infty} S_p=\frac{1}{f}
\]

Nếu 5% công việc không thể song song hóa, speedup tối đa theo mô hình này là 20, dù có vô hạn bộ xử lý. Trong hệ thống thật, giới hạn có thể thấp hơn vì mô hình trên chưa tính overhead.

Bảng sau minh họa với \(f=0{,}05\):

| Số bộ xử lý \(p\) | Speedup Amdahl | Efficiency |
|---:|---:|---:|
| 1 | 1,00 | 100% |
| 2 | 1,90 | 95,2% |
| 4 | 3,48 | 87,0% |
| 8 | 5,93 | 74,1% |
| 16 | 9,14 | 57,1% |
| 32 | 12,55 | 39,2% |

Thêm bộ xử lý vẫn làm chương trình nhanh hơn, nhưng lợi ích giảm dần. Efficiency giảm vì số tài nguyên tăng nhanh hơn speedup.

Amdahl hữu ích khi tổ chức cần hoàn thành một khối lượng công việc cố định trong thời gian ngắn hơn, ví dụ xử lý một tập dữ liệu cuối ngày hoặc kết xuất một cảnh có độ phân giải đã chốt. Nó cũng nhắc ta rằng tối ưu phần tuần tự có thể đem lại lợi ích lớn hơn việc tiếp tục tăng số lõi.

### 2.3. Đường găng và định luật work-span

Phần tuần tự không phải yếu tố duy nhất giới hạn strong scaling. Một thuật toán có thể có nhiều công việc độc lập nhưng vẫn chứa chuỗi phụ thuộc dài. Chuỗi phụ thuộc dài nhất được mô tả bằng \(D(n)\).

Với \(p\) bộ xử lý, thời gian không thể nhỏ hơn hai cận:

\[
T_p(n)\geq \max\left(\frac{W(n)}{p},D(n)\right)
\]

Cận \(W/p\) xuất phát từ việc chia tổng công việc cho \(p\) bộ xử lý. Cận \(D\) xuất phát từ việc các thao tác trên đường găng phải tuân theo thứ tự phụ thuộc.

Trong mô hình lập lịch tham lam cho công việc có thể chia nhỏ phù hợp, định lý work-span thường cho cận trên dạng:

\[
T_p(n)\leq \frac{W(n)}{p}+D(n)
\]

Cận này cho thấy tăng \(p\) chỉ giúp giảm thành phần \(W/p\). Khi \(W/p\) đã nhỏ hơn nhiều so với \(D\), thêm bộ xử lý không thể rút ngắn đường găng. Vì vậy, muốn mở rộng tốt cần cả lượng công việc đủ lớn và mức song song đủ rộng.

Một đại lượng liên quan là parallelism:

\[
\mathcal{P}(n)=\frac{W(n)}{D(n)}
\]

Đây là mức song song trung bình tối đa theo mô hình work-span. Nếu \(p\) lớn hơn rất nhiều so với \(\mathcal{P}(n)\), phần lớn bộ xử lý không thể luôn có việc hữu ích để làm.

### 2.4. Các chi phí thường xuất hiện khi tăng số bộ xử lý

Strong scaling thường gặp các giới hạn sau:

- **Giao tiếp:** các bộ xử lý trao đổi dữ liệu hoặc gửi kết quả trung gian. Khi phần tính toán trên mỗi bộ xử lý nhỏ đi, thời gian giao tiếp có thể chiếm tỷ lệ lớn.
- **Đồng bộ:** barrier, khóa, bộ đếm dùng chung hoặc thao tác phối hợp khiến một số bộ xử lý phải chờ.
- **Mất cân bằng tải:** các phần dữ liệu có chi phí khác nhau, khiến bộ xử lý hoàn thành sớm phải chờ bộ xử lý chậm nhất.
- **Băng thông bộ nhớ:** nhiều lõi cùng truy cập RAM có thể làm bão hòa băng thông. Tăng lõi không làm dữ liệu được nạp nhanh hơn tương ứng.
- **Tranh chấp cache và truy cập bộ nhớ:** false sharing, truy cập không liên tục hoặc nhiều luồng ghi cùng vùng dữ liệu làm giảm hiệu năng.
- **Chi phí tạo và lập lịch công việc:** chia công việc thành quá nhiều tác vụ nhỏ có thể khiến quản lý tác vụ tốn đáng kể thời gian.
- **Độ hạt công việc:** nếu mỗi phần việc quá nhỏ, chi phí điều phối lớn hơn phần tính toán hữu ích.

Do đó, đường biểu diễn thời gian theo \(p\) thường giảm nhanh ở giai đoạn đầu, sau đó phẳng dần. Trong một số trường hợp, tăng số bộ xử lý còn làm chương trình chậm đi vì overhead vượt quá phần thời gian tiết kiệm được.

## 3. Quy mô bài toán tăng theo tài nguyên: weak scaling

Trong weak scaling, ta tăng kích thước đầu vào khi tăng số bộ xử lý. Nếu khối lượng công việc tăng tuyến tính theo kích thước đầu vào \(n\), một cách đặt mục tiêu phổ biến là giữ lượng việc trên mỗi bộ xử lý gần như không đổi:

\[
\frac{n(p)}{p}\approx n_0
\]

Với dạng đơn giản này:

\[
n(p)=p\,n_0
\]

Câu hỏi lúc này là: **khi được cấp thêm tài nguyên và nhận thêm công việc tương ứng, hệ thống có giữ được thời gian xử lý gần như ổn định hay không?**

Ví dụ, mỗi lõi xử lý một triệu bản ghi. Khi chạy 1 lõi, chương trình xử lý một triệu bản ghi; khi chạy 8 lõi, chương trình xử lý tám triệu bản ghi, chia đều cho tám lõi. Nếu thời gian hoàn thành vẫn gần như không đổi, hệ thống có weak scaling tốt đối với cấu hình và loại công việc đó.

Điều kiện \(n(p)/p\) không đổi phù hợp khi công việc tăng tuyến tính theo \(n\); đây là một cách thiết kế thí nghiệm thông dụng, không phải quy tắc bắt buộc cho mọi ứng dụng. Tổng quát hơn, nếu \(W(n)\) là khối lượng công việc, mục tiêu là giữ \(W(n(p))/p\) gần như không đổi. Chẳng hạn, với phép nhân ma trận, không nên mặc định tăng gấp đôi số bộ xử lý thì chỉ cần tăng gấp đôi chiều ma trận, vì số phép toán còn phụ thuộc bậc ba vào chiều. Với mô phỏng, dữ liệu có thể tăng theo diện tích hoặc thể tích; với thuật toán đồ thị, số cạnh có thể tăng nhanh hơn số đỉnh; với một dịch vụ, tải có thể được mô tả bằng số yêu cầu mỗi giây. Cần chọn quan hệ \(n(p)\) phù hợp với bài toán thực tế.

### 3.1. Thời gian và hiệu quả trong weak scaling

Nếu mỗi bộ xử lý nhận cùng lượng công việc, chi phí tính toán cục bộ lý tưởng gần như không đổi. Khi đó, thời gian chạy lý tưởng có thể được mô tả:

\[
T_p(n(p))\approx T_1(n_0)
\]

Với quy tắc tuyến tính \(n(p)=pn_0\) ở trên, một cách báo cáo weak scaling efficiency là:

\[
E_{\mathrm{weak}}(p)=
\frac{T_1(n_0)}{T_p(pn_0)}
\]

Tử số là thời gian một bộ xử lý giải khối lượng cơ sở \(n_0\); mẫu số là thời gian \(p\) bộ xử lý giải khối lượng \(pn_0\). Nếu hai thời gian bằng nhau thì efficiency theo cách chuẩn hóa này bằng 1.

Cách định nghĩa này cần được ghi rõ trong báo cáo, vì một số lĩnh vực dùng biến thể khác tùy cách chuẩn hóa dữ liệu và thời gian. Điểm cốt lõi là phép đo phải so sánh các cấu hình có cùng lượng công việc trên mỗi bộ xử lý theo mục tiêu đã chọn.

Weak scaling tốt không có nghĩa tổng thời gian giảm khi tổng dữ liệu tăng. Nó có nghĩa hệ thống xử lý được khối lượng lớn hơn khi có thêm tài nguyên mà thời gian hoặc chi phí trên mỗi đơn vị công việc không tăng quá mức.

### 3.2. Định luật Gustafson

Định luật Amdahl xem xét một bài toán cố định. Gustafson đặt câu hỏi khác: nếu có thêm bộ xử lý, ta có thể giải một bài toán lớn hơn trong khoảng thời gian tương tự hay không?

Gọi \(\alpha\) là tỷ lệ thời gian tuần tự quan sát được trong một lần chạy song song của bài toán đã mở rộng, với tổng thời gian chuẩn hóa bằng 1. Phần tuần tự chiếm \(\alpha\), còn phần song song chiếm \(1-\alpha\). Nếu chạy phần song song trên một bộ xử lý, thời gian tương đương của nó tăng lên theo \(p\). Speedup theo mô hình Gustafson là:

\[
S_{\mathrm{G}}(p)=\alpha+p(1-\alpha)
=p-\alpha(p-1)
\]

Ví dụ, nếu phần tuần tự chiếm 5% thời gian chạy song song, với \(p=8\):

\[
S_{\mathrm{G}}(8)=0{,}05+8(0{,}95)=7{,}65
\]

Giá trị này khác với speedup Amdahl cho cùng một \(p\), vì hai định luật dùng cách đặt bài toán và cách diễn giải tỷ lệ tuần tự khác nhau. Amdahl giữ nguyên khối lượng công việc; Gustafson giả định có thể tăng phần công việc song song khi tài nguyên tăng.

Không được diễn giải speedup Gustafson như thể nó là tốc độ giải nhanh hơn của đúng cùng một đầu vào. Nó biểu diễn khả năng xử lý một bài toán lớn hơn trong thời gian tương đương, theo các giả định của mô hình.

### 3.3. Chi phí vẫn có thể tăng dù lượng việc cục bộ không đổi

Giữ \(W(n(p))/p\) không đổi chỉ giữ gần ổn định lượng công việc cục bộ. Trong trường hợp công việc tăng tuyến tính theo \(n\), điều này tương ứng với giữ \(n/p\) không đổi. Dù vậy, nó không đảm bảo mọi chi phí khác đều ổn định.

Ví dụ:

- Nếu mọi bộ xử lý cần trao đổi dữ liệu với tất cả bộ xử lý còn lại, số kết nối hoặc lượng thông điệp có thể tăng nhanh theo \(p\).
- Nếu mỗi bước cần một barrier toàn cục, thời gian chờ có thể tăng khi hệ thống lớn hơn.
- Nếu dữ liệu cần được gom về một nút, nút đó có thể trở thành điểm nghẽn.
- Nếu dữ liệu phân bố không đều, một số bộ xử lý nhận nhiều việc hơn dù số phần tử trung bình trên mỗi bộ xử lý không đổi.
- Nếu bộ nhớ của từng nút không đủ cho dữ liệu cục bộ, hệ thống có thể phát sinh truy cập lưu trữ hoặc trao đổi dữ liệu ngoài dự kiến.

Vì vậy, weak scaling cần đo cả thời gian giao tiếp, đồng bộ, sử dụng bộ nhớ và tải của các nút. Thời gian trung bình có thể che giấu một số nút bị quá tải; nên xem cả thời gian của nút chậm nhất hoặc phân phối thời gian giữa các nút khi điều đó ảnh hưởng đến thời gian hoàn thành toàn hệ thống.

## 4. So sánh hai cách phân tích

| Khía cạnh | Strong scaling | Weak scaling |
|---|---|---|
| Kích thước đầu vào | Giữ cố định | Tăng theo tài nguyên |
| Số bộ xử lý | Tăng | Tăng |
| Câu hỏi chính | Cùng một việc nhanh hơn bao nhiêu? | Có thể xử lý thêm bao nhiêu việc với thời gian tương đương? |
| Mục tiêu lý tưởng | \(T_p\approx T_1/p\) | \(T_p(n(p))\) gần như không đổi |
| Đại lượng thường báo cáo | Speedup, efficiency, thời gian | Thời gian chuẩn hóa, weak efficiency, throughput |
| Giới hạn nổi bật | Phần tuần tự, đường găng, overhead | Giao tiếp tăng, đồng bộ, phân phối dữ liệu, năng lực hệ thống |
| Ví dụ | Xử lý cùng một tập dữ liệu trên 1–32 lõi | Mỗi lõi xử lý một triệu bản ghi khi số lõi tăng |

Một phép đo không thay thế phép đo còn lại. Một hệ thống có thể strong scaling tốt ở kích thước vừa phải nhưng weak scaling kém khi dữ liệu lớn khiến giao tiếp liên nút tăng mạnh. Ngược lại, hệ thống có thể giữ thời gian gần ổn định khi tăng dữ liệu theo số lõi, nhưng không đạt speedup tuyến tính khi xử lý một đầu vào cố định.

## 5. Ví dụ: xử lý mảng số

Giả sử cần tính tổng các phần tử của mảng. Mỗi phần tử cần một lượng phép toán gần như cố định, sau đó các tổng cục bộ được cộng lại.

### 5.1. Thí nghiệm strong scaling

Giữ mảng có \(N=80\) triệu phần tử. Chia mảng cho \(p\) luồng; mỗi luồng tính tổng một đoạn rồi tham gia phép cộng kết quả.

Khi tăng \(p\), số phần tử trung bình mỗi luồng giảm từ \(N\) xuống \(N/p\). Nếu phần tính tổng là phần lớn thời gian chạy, thời gian có thể giảm đáng kể. Tuy nhiên, phép cộng kết quả, tạo luồng, phân đoạn dữ liệu và giới hạn băng thông bộ nhớ không giảm theo tỷ lệ \(1/p\).

Thí nghiệm phải giữ nguyên \(N\), dữ liệu đầu vào, cách tính và điều kiện đo. Nếu mỗi cấu hình dùng một mảng khác nhau, ta không còn đo strong scaling của cùng một bài toán.

### 5.2. Thí nghiệm weak scaling

Chọn mỗi luồng xử lý \(N_0=5\) triệu phần tử. Khi \(p=1\), tổng mảng có 5 triệu phần tử; khi \(p=4\), tổng mảng có 20 triệu phần tử; khi \(p=16\), tổng mảng có 80 triệu phần tử.

| \(p\) | Tổng phần tử \(N=pN_0\) | Phần tử mỗi luồng |
|---:|---:|---:|
| 1 | 5 triệu | 5 triệu |
| 4 | 20 triệu | 5 triệu |
| 8 | 40 triệu | 5 triệu |
| 16 | 80 triệu | 5 triệu |

Nếu thời gian tính tổng cục bộ gần như giữ nguyên, nhưng thời gian gom kết quả và điều phối tăng nhẹ, thời gian tổng thể sẽ tăng theo phần overhead đó. Khi ấy ta có thể nói weak scaling suy giảm ở mức độ tương ứng, thay vì kết luận rằng thuật toán đã mất speedup trên cùng một đầu vào.

Ví dụ này cũng cho thấy hai phép đo dùng hai dãy thí nghiệm khác nhau: strong scaling giữ \(N\) cố định; weak scaling giữ \(N/p\) gần cố định.

## 6. Quan hệ với tính tối ưu chi phí và isoefficiency

Một thuật toán song song có thể chạy nhanh nhưng sử dụng quá nhiều tài nguyên so với công việc hữu ích. Để phân tích điều này, gọi \(W\) là công việc tuần tự tương ứng và định nghĩa overhead song song:

\[
T_o(p,W)=pT_p(W)-W
\]

Trong mô hình này, \(pT_p\) là tổng thời gian bộ xử lý đã tiêu thụ; \(W\) là phần công việc hữu ích theo chuẩn tuần tự. Phần chênh lệch biểu diễn chi phí do song song hóa, gồm giao tiếp, đồng bộ, lập lịch, mất cân bằng và công việc phụ thêm của thuật toán.

Efficiency có thể viết:

\[
E=\frac{W}{pT_p}
=\frac{W}{W+T_o}
\]

Muốn giữ efficiency ít nhất bằng một hằng số \(E_0\), cần:

\[
W\geq \frac{E_0}{1-E_0}T_o(p,W)
\]

Vì overhead thường phụ thuộc cả \(p\) lẫn \(W\), ta tìm tốc độ tăng của \(W\) theo \(p\) để duy trì efficiency mục tiêu. Hàm mô tả kích thước công việc cần thiết theo số bộ xử lý được gọi là *isoefficiency function*.

Nếu một thuật toán có thể tăng kích thước bài toán đủ nhanh để bù overhead và giữ efficiency gần hằng số, thuật toán có tính mở rộng tốt theo tiêu chí đó. Nếu kích thước cần thiết tăng quá nhanh so với nhu cầu ứng dụng hoặc khả năng lưu trữ, tính mở rộng trên thực tế có thể không hữu ích.

Một thuật toán thường được gọi là tối ưu chi phí (*cost-optimal*) khi:

\[
pT_p(W)=O(W)
\]

Nghĩa là tổng tài nguyên bộ xử lý tiêu thụ không lớn hơn bậc tăng của công việc tuần tự tối ưu. Cost optimality và weak scaling có liên hệ, nhưng không đồng nghĩa. Weak scaling mô tả hành vi thời gian khi tăng dữ liệu cùng tài nguyên; cost optimality so sánh tổng chi phí xử lý song song với công việc tuần tự.

## 7. Chọn phép đo theo mục tiêu ứng dụng

Nên dùng strong scaling khi mục tiêu là giảm thời gian hoàn thành một đầu vào đã xác định. Ví dụ:

- Rút ngắn thời gian phân tích một bộ dữ liệu cuối ngày.
- Giải một hệ phương trình có kích thước cố định trước hạn chót.
- Kết xuất một ảnh hoặc một cảnh với độ phân giải đã chọn.
- Chạy một bộ kiểm thử lớn nhưng không thay đổi số trường hợp kiểm thử.

Nên dùng weak scaling khi mục tiêu là phục vụ quy mô công việc tăng theo năng lực hệ thống. Ví dụ:

- Tăng số người dùng đồng thời khi bổ sung máy chủ.
- Tăng số hạt trong mô phỏng khi thêm nút tính toán.
- Tăng số bản ghi xử lý theo số worker.
- Tăng kích thước miền không gian trong mô phỏng phân tán để mỗi nút giữ lượng dữ liệu cục bộ gần như ổn định.

Trong ứng dụng thực tế, có thể cần cả hai phép đo. Một trung tâm tính toán có thể muốn biết một mô phỏng cố định chạy nhanh hơn bao nhiêu (strong scaling), đồng thời muốn biết khi mở rộng cụm thì có thể mô phỏng miền lớn hơn đến đâu (weak scaling).

## 8. Thiết kế thí nghiệm để kết luận đáng tin cậy

Một thí nghiệm mở rộng nên xác định trước quan hệ giữa kích thước đầu vào và số bộ xử lý.

**Với strong scaling:**

1. Chọn một đầu vào đại diện và cố định kích thước \(n_0\).
2. Chọn dãy số bộ xử lý, chẳng hạn \(p=1,2,4,8,16\).
3. Đo \(T_p(n_0)\) cho từng cấu hình trong cùng điều kiện.
4. Tính speedup và efficiency theo cùng một mốc \(T_1(n_0)\).
5. Ghi nhận điểm mà thời gian giảm rất ít hoặc tăng trở lại.

**Với weak scaling:**

1. Chọn lượng công việc cơ sở trên mỗi bộ xử lý.
2. Xác định quy tắc tăng đầu vào \(n(p)\), chẳng hạn \(n(p)=pn_0\).
3. Chạy từng cấu hình với đúng lượng việc đã định.
4. Đo thời gian tổng thể và thời gian của các giai đoạn giao tiếp, đồng bộ, tính toán.
5. So sánh thời gian theo cùng quy tắc chuẩn hóa và công bố rõ cách tính weak efficiency.

Trong cả hai trường hợp, nên:

- Chạy đủ lần để nhận biết biến động; báo cáo trung vị hoặc thống kê phù hợp thay vì chọn lần chạy nhanh nhất.
- Tách thời gian khởi tạo, đọc dữ liệu, biên dịch và warm-up khỏi phần đo nếu chúng không thuộc mục tiêu; nếu chúng thuộc trải nghiệm thực tế thì phải giữ và công bố.
- Dùng cùng phiên bản chương trình, trình biên dịch, cờ tối ưu và thuật toán giữa các cấu hình.
- Theo dõi CPU, RAM, băng thông bộ nhớ, lưu trữ và mạng để giải thích điểm nghẽn.
- Ghi rõ số lõi vật lý, số luồng phần cứng, số nút và cách ánh xạ luồng lên lõi.
- Tránh để các tiến trình nền hoặc tác vụ khác chiếm tài nguyên không đồng đều giữa các lần chạy.
- Báo cáo cả kích thước đầu vào lẫn số bộ xử lý; không chỉ ghi một con số thời gian.

Khi \(p=1\), cần xác định \(T_1\) là phiên bản tuần tự hay phiên bản song song chạy với một luồng. Hai phiên bản có thể có chi phí khác nhau. Nếu dùng một mốc không tương thích, speedup tính ra có thể phản ánh khác biệt cài đặt thay vì lợi ích của song song hóa.

## 9. Những nhầm lẫn thường gặp

**Giữ nguyên dữ liệu nhưng gọi đó là weak scaling.** Nếu \(n\) không đổi trong khi \(p\) tăng, đó là strong scaling, bất kể chương trình dùng nhiều máy hay nhiều lõi.

**Tăng dữ liệu cùng số bộ xử lý rồi gọi tỷ số thời gian là speedup của cùng một bài toán.** Hai lần chạy đang xử lý hai kích thước khác nhau. Có thể báo cáo scaled speedup hoặc weak efficiency, nhưng phải ghi rõ định nghĩa và mục tiêu so sánh.

**Cho rằng \(n/p\) không đổi thì thời gian chắc chắn không đổi.** Điều này chỉ giữ gần ổn định lượng việc cục bộ. Giao tiếp, đồng bộ, phân phối dữ liệu và tranh chấp tài nguyên vẫn có thể tăng.

**Dùng định luật Amdahl và Gustafson thay thế cho nhau.** Amdahl mô hình hóa một bài toán cố định. Gustafson mô tả bài toán lớn hơn khi có thêm bộ xử lý. Các tỷ lệ tuần tự trong hai cách diễn giải không nên được đồng nhất mà không nêu giả định.

**Chỉ nhìn speedup mà bỏ qua efficiency.** Speedup tăng có thể đi cùng efficiency giảm mạnh. Khi chi phí phần cứng quan trọng, cần đánh giá cả thời gian lẫn tài nguyên tiêu thụ.

**Bỏ qua đường găng.** Tăng số bộ xử lý không giải quyết được chuỗi phụ thuộc dài. Cần xem xét lại thuật toán hoặc cấu trúc dữ liệu nếu đường găng là giới hạn chính.

**So sánh các máy có cấu hình khác nhau mà không chuẩn hóa.** Nhiều lõi hơn không phải yếu tố duy nhất quyết định hiệu năng. Tần số, cache, RAM, mạng và kiến trúc NUMA cũng ảnh hưởng đến kết quả.

## 10. Quy trình phân tích khi nhận một kết quả benchmark

Khi xem một bảng benchmark, có thể lần lượt đặt các câu hỏi sau:

1. Kích thước đầu vào có giữ nguyên giữa các cấu hình không?
2. Nếu kích thước thay đổi, quy tắc \(n(p)\) là gì? Lượng công việc trên mỗi bộ xử lý có thực sự ổn định không?
3. Mốc so sánh là phiên bản tuần tự hay bản song song chạy một luồng?
4. Kết quả đang nói về speedup, strong scaling efficiency, weak scaling efficiency hay throughput?
5. Phần tuần tự và đường găng có thể giải thích giới hạn quan sát được không?
6. Chi phí giao tiếp, đồng bộ, bộ nhớ và lập lịch thay đổi thế nào khi \(p\) tăng?
7. Cấu hình có đủ lớn và đại diện cho ứng dụng thật hay chỉ phản ánh một trường hợp nhỏ?

Sau khi trả lời, hãy viết kết luận gắn với điều kiện đo. Ví dụ: “Với đầu vào cố định gồm 80 triệu phần tử, thời gian giảm khi tăng từ 1 lên 8 lõi, nhưng efficiency giảm do băng thông bộ nhớ.” Hoặc: “Khi tăng dữ liệu theo số worker để giữ 5 triệu phần tử mỗi worker, thời gian gần ổn định đến 8 worker; từ 16 worker, chi phí gom kết quả tăng rõ rệt.” Cách diễn đạt này cho biết chính xác phép đo và giới hạn của kết luận.

## 11. Tự kiểm tra

**Câu 1.** Một chương trình xử lý cùng một tệp dữ liệu với 1, 4 và 16 lõi. Đây là strong scaling hay weak scaling?

**Gợi ý trả lời:** Strong scaling, vì kích thước đầu vào được giữ cố định và số bộ xử lý thay đổi.

**Câu 2.** Một mô phỏng tăng gấp đôi số nút và cũng tăng gấp đôi số hạt, giữ số hạt trung bình trên mỗi nút không đổi. Phép đo này hướng đến điều gì?

**Gợi ý trả lời:** Weak scaling. Mục tiêu là xem hệ thống có xử lý được tổng công việc lớn hơn trong thời gian gần như ổn định hay không.

**Câu 3.** Với phần tuần tự \(f=0{,}1\), giới hạn speedup theo Amdahl khi số bộ xử lý tiến tới vô hạn là bao nhiêu?

**Gợi ý trả lời:** \(1/f=10\). Phần tuần tự giữ lại một giới hạn ngay cả khi có rất nhiều bộ xử lý.

**Câu 4.** Vì sao weak scaling vẫn có thể kém dù mỗi bộ xử lý nhận cùng số phần tử?

**Gợi ý trả lời:** Vì giao tiếp, đồng bộ, gom kết quả, mất cân bằng tải hoặc tranh chấp tài nguyên có thể tăng theo quy mô hệ thống.

**Câu 5.** Khi một báo cáo nói speedup bằng 12 trên 24 bộ xử lý, efficiency là bao nhiêu?

**Gợi ý trả lời:** \(12/24=0{,}5\), tức 50%. Cần biết thêm kích thước đầu vào có cố định hay không để diễn giải phép đo đúng cách.

**Câu 6.** Một hệ thống giữ thời gian chạy gần như không đổi khi tăng cả dữ liệu lẫn số bộ xử lý. Có thể kết luận hệ thống strong scaling tuyến tính không?

**Gợi ý trả lời:** Không. Kết quả này là dấu hiệu weak scaling tốt theo quy tắc tăng dữ liệu đã chọn. Muốn kết luận strong scaling cần giữ nguyên một đầu vào và đo thời gian khi tăng số bộ xử lý.

## 12. Ghi nhớ khi trình bày kết quả

Mọi kết luận về khả năng mở rộng nên nêu đủ ba yếu tố: **kích thước bài toán**, **số tài nguyên**, và **đại lượng được giữ ổn định hoặc đem ra so sánh**.

- Nếu giữ nguyên bài toán và tăng tài nguyên, hãy phân tích strong scaling bằng thời gian, speedup và efficiency.
- Nếu tăng bài toán cùng tài nguyên, hãy phân tích weak scaling hoặc scaled-size behavior bằng quy tắc \(n(p)\), thời gian chuẩn hóa và chi phí phát sinh.
- Dùng Amdahl để hiểu giới hạn của công việc cố định; dùng Gustafson để diễn giải khả năng giải bài toán lớn hơn; dùng work-span và isoefficiency để phân tích giới hạn phụ thuộc và chi phí.

Một báo cáo tốt luôn cho biết điều kiện nào đã được giữ cố định. Khi điều kiện đó rõ ràng, người đọc mới có thể đánh giá đúng thuật toán, phần cứng và khả năng mở rộng của hệ thống.

