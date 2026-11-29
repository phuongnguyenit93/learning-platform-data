# Kiểm tra trường hợp biên, đơn vị đo và mức độ nhạy

Một công thức có thể đúng về đại số nhưng vẫn cho kết luận sai khi dùng trong chương trình: đầu vào nằm ngoài miền hợp lệ, thời gian được cộng với một đại lượng không cùng đơn vị, hoặc một sai số nhỏ của tham số làm phương án vượt giới hạn tài nguyên. Vì vậy, sau khi xây dựng mô hình, ta cần kiểm tra cả ý nghĩa lẫn hành vi của nó.

Trong chương **Mô hình và thực hành** của nền tảng toán học cho khoa học máy tính, bài này trình bày ba phép kiểm tra bổ sung cho nhau:

- **Trường hợp biên:** mô hình làm gì tại điểm nhỏ nhất, lớn nhất, rỗng, suy biến và tại nơi quy tắc thay đổi?
- **Đơn vị đo:** từng phép toán có ý nghĩa về đại lượng và quy đổi hay không?
- **Mức độ nhạy:** kết quả thay đổi bao nhiêu khi dữ liệu, tham số hoặc giả định thay đổi?

Mục tiêu không chỉ là tìm lỗi số học. Ta cần biến một mô hình thành tập hợp phát biểu có thể giải thích, kiểm tra và dùng để quyết định.

## 1. Bắt đầu từ hợp đồng của mô hình

Trước khi thay số, hãy viết rõ đầu vào, miền xác định, đầu ra và giả định. Một mô hình có thể được biểu diễn như hàm:

\[
f:D\to Y,
\]

trong đó \(D\) là tập hợp các đầu vào hợp lệ. Phát biểu “công thức luôn cho kết quả đúng” chỉ có ý nghĩa khi xác định được “luôn” đang lượng hóa trên tập nào.

Ví dụ, một tác vụ xử lý \(n\) bản ghi thành các lô, mỗi lô chứa tối đa \(k\) bản ghi. Mỗi lô không rỗng cần thời gian chuẩn bị \(h\); mỗi bản ghi cần thêm thời gian \(c\). Ta dùng mô hình:

\[
B(n,k)=\left\lceil\frac{n}{k}\right\rceil,
\qquad
T(n,k,h,c)=hB(n,k)+cn.
\]

Hợp đồng của mô hình là:

| Ký hiệu | Ý nghĩa | Miền hợp lệ | Đơn vị |
|---|---|---|---|
| \(n\) | Số bản ghi cần xử lý | Số nguyên, \(n\geq 0\) | bản ghi |
| \(k\) | Số bản ghi tối đa trong một lô | Số nguyên, \(k\geq 1\) | bản ghi/lô |
| \(B\) | Số lô không rỗng | Số nguyên không âm | lô |
| \(h\) | Chi phí chuẩn bị một lô | \(h\geq 0\) | ms/lô |
| \(c\) | Chi phí xử lý một bản ghi | \(c\geq 0\) | ms/bản ghi |
| \(T\) | Tổng thời gian dự đoán | Số thực không âm | ms |

Trong biểu thức làm tròn, \(n/k\) biểu diễn số lô cần thiết trước khi làm tròn lên. Ta giả định các lô xử lý nối tiếp, chi phí trên mỗi bản ghi không đổi và không có thêm thời gian khởi động toàn tác vụ. Công thức chưa mô tả xử lý song song, chờ tài nguyên, lỗi mạng hay thử lại.

Đây là một mô hình được định nghĩa để luyện kiểm tra, không phải định luật phổ quát về hệ thống xử lý lô. Nếu chương trình thực tế có thời gian khởi động \(a\), mô hình cần thêm \(a\); khi ấy đầu vào rỗng vẫn có thể tốn thời gian.

## 2. Kiểm tra trường hợp biên là kiểm tra ý nghĩa

### 2.1. Phân biệt biên miền xác định và biên thay đổi hành vi

Biên không chỉ là giá trị lớn nhất của kiểu số. Có ít nhất bốn nhóm cần xét:

1. **Biên miền hợp lệ:** \(n=0\), \(k=1\), cùng các đầu vào ngay ngoài miền như \(n=-1\), \(k=0\).
2. **Biên cấu trúc:** điểm mà nhánh xử lý, số lô hoặc trạng thái thay đổi, chẳng hạn \(n=k\) và \(n=k+1\).
3. **Trường hợp suy biến:** một tập rỗng, đồ thị không có cạnh, hệ số bằng không hoặc một đại lượng dùng làm mẫu số bằng không.
4. **Biên biểu diễn:** số nguyên lớn nhất, tràn khi nhân hoặc mất độ chính xác khi chuyển kiểu.

Một bộ kiểm tra chỉ gồm vài số “bình thường” dễ bỏ sót cả bốn nhóm này.

### 2.2. Tính tay các trường hợp nhỏ

Chọn \(k=100\), \(h=20\) ms/lô và \(c=0{,}1\) ms/bản ghi:

| \(n\) | \(B(n,100)\) | \(T\), ms | Điều cần xác minh |
|---:|---:|---:|---|
| 0 | 0 | 0 | Không tạo lô rỗng để tính phí chuẩn bị |
| 1 | 1 | 20,1 | Một bản ghi vẫn cần một lô |
| 99 | 1 | 29,9 | Lô chưa đầy |
| 100 | 1 | 30 | Lô đầy, chưa cần lô thứ hai |
| 101 | 2 | 50,1 | Thêm một bản ghi làm xuất hiện lô mới |
| 200 | 2 | 60 | Bội số chính xác của kích thước lô |
| 201 | 3 | 80,1 | Điểm nhảy tiếp theo |

Nếu cài đặt dùng phép chia nguyên \(n/k\) thay cho làm tròn lên, trường hợp \(n=1\) đã phát hiện lỗi: chương trình dự đoán không có lô nào. Nếu luôn cộng thêm một lô, các trường hợp \(n=0\) và \(n=100\) sẽ sai.

Ta nên kiểm tra các giá trị quanh mỗi ngưỡng có ý nghĩa: \(qk-1\), \(qk\), \(qk+1\), với số nguyên \(q\geq 1\). Kiểm tra hai phía của ngưỡng thường hữu ích hơn chọn nhiều giá trị nằm sâu trong cùng một vùng hành vi.

### 2.3. Trường hợp rỗng không tự động có cùng quy tắc

Trong toán rời rạc và thuật toán, đối tượng rỗng thường bộc lộ giả định ẩn:

- Tổng trên tập rỗng được quy ước bằng \(0\), nhưng trung bình cộng của tập rỗng không xác định theo công thức thông thường vì phải chia cho \(0\).
- Mệnh đề “mọi phần tử của tập \(A\) đều có tính chất \(P\)” đúng khi \(A=\varnothing\), nhưng điều đó không chứng minh rằng \(A\) có phần tử.
- Một hàm lấy phần tử nhỏ nhất cần miền đầu vào là những tập không rỗng có phần tử nhỏ nhất, hoặc cần quy tắc báo không có kết quả.
- Hàm \(\log n\) trên số thực cần \(n>0\). Một công thức xấp xỉ thời gian có \(\log n\) không mặc nhiên áp dụng cho đầu vào rỗng.

Với mô hình xử lý lô, \(T(0)=0\) đúng vì hợp đồng nói không có chi phí khởi động toàn tác vụ. Với thông lượng \(Q=n/T\), cùng đầu vào này tạo \(0/0\): không thể suy ra \(Q=0\) bằng phép chia thông thường. Hệ thống có thể hiển thị “không áp dụng”, nhưng đó là quy tắc trình bày được chọn riêng.

### 2.4. Dùng tính chất thay cho chỉ so sánh từng kết quả

Các tính chất sau phải đúng trong miền của mô hình:

\[
B(0,k)=0,
\qquad
B(n,k)k\geq n.
\]

Với \(n>0\), số lô còn phải là nhỏ nhất đủ chứa dữ liệu:

\[
(B(n,k)-1)k<n\leq B(n,k)k.
\]

Hai bất đẳng thức vừa kiểm tra đủ chỗ vừa kiểm tra không thừa lô. Chúng diễn đạt ý nghĩa của phép làm tròn lên trực tiếp hơn một danh sách dài các ví dụ.

Ngoài ra, khi giữ các tham số khác cố định:

- Tăng \(n\) không thể làm giảm \(T\).
- Tăng \(h\) hoặc \(c\) không thể làm giảm \(T\).
- Tăng \(k\) không thể làm tăng số lô; với mô hình đã cho, nó không thể làm tăng \(T\).
- Nếu \(h=c=0\), ta có \(T=0\) cho mọi đầu vào hợp lệ.

Đây là các tính chất của mô hình dưới giả định đã nêu. Trong hệ thống thật, tăng kích thước lô có thể làm chi phí mỗi bản ghi thay đổi; khi đó không được giữ nguyên kết luận mà bỏ qua thay đổi giả định.

## 3. Đơn vị đo là một lớp kiểm tra kiểu

### 3.1. Mỗi phép toán phải có nghĩa về đại lượng

Các quy tắc cơ bản:

- Chỉ cộng hoặc trừ các đại lượng cùng loại sau khi quy về cùng đơn vị.
- Khi nhân hoặc chia, nhân hoặc chia cả đơn vị.
- Hai vế của phương trình phải có cùng thứ nguyên.
- Đối số của hàm như \(\log\) hoặc \(\exp\) phải là đại lượng không thứ nguyên. Khi mô hình phụ thuộc vào thời gian, có thể dùng \(\log(t/t_0)\), trong đó \(t_0\) là thời gian tham chiếu cùng đơn vị với \(t\).

Với mô hình đang xét:

\[
\frac{\text{ms}}{\text{lô}}\times\text{lô}=\text{ms},
\qquad
\frac{\text{ms}}{\text{bản ghi}}\times\text{bản ghi}=\text{ms}.
\]

Vì vậy \(hB+cn\) là phép cộng hợp lệ. Ngược lại, biểu thức \(h+n\) không có ý nghĩa về đơn vị theo định nghĩa các biến.

Số bản ghi, số lô và số yêu cầu đều thường được xem là các đại lượng đếm không thứ nguyên trong phân tích thứ nguyên hình thức. Giữ thêm nhãn ngữ nghĩa giúp phát hiện việc nhầm “mỗi bản ghi” với “mỗi lô”, điều mà chỉ kiểm tra thứ nguyên vật lý có thể bỏ sót.

### 3.2. Phân biệt tốc độ và thời gian cho một đơn vị công việc

Nếu tốc độ xử lý là \(r=500\) bản ghi/giây, thì thời gian xử lý một bản ghi trong mô hình tốc độ không đổi là:

\[
c=\frac{1}{r}=0{,}002\ \text{giây/bản ghi}
=2\ \text{ms/bản ghi}.
\]

Với \(n\) bản ghi, thành phần thời gian là \(n/r\), không phải \(nr\). Đơn vị cho thấy ngay:

\[
\frac{\text{bản ghi}}{\text{bản ghi/giây}}=\text{giây}.
\]

Tương tự, độ trễ là thời gian cho một thao tác; thông lượng là số thao tác hoàn thành trong một đơn vị thời gian. Không được coi chúng luôn là hai đại lượng nghịch đảo khi hệ thống thực thi đồng thời nhiều thao tác.

### 3.3. Ghi rõ hệ đơn vị và quy đổi trước khi tính

Các phép quy đổi thường gặp trong lập trình:

| Đại lượng | Quy đổi |
|---|---|
| Thời gian | \(1\ \text{s}=1000\ \text{ms}=1\,000\,000\ \mu\text{s}\) |
| Dữ liệu nhị phân | \(1\ \text{KiB}=1024\ \text{byte}\), \(1\ \text{MiB}=1024^2\ \text{byte}\) |
| Dữ liệu thập phân | \(1\ \text{kB}=1000\ \text{byte}\), \(1\ \text{MB}=1000^2\ \text{byte}\) |
| Bit và byte | \(1\ \text{byte}=8\ \text{bit}\) |

Ví dụ, một thành phần mất \(0{,}2\) giây và thành phần khác mất \(50\) ms. Tổng là \(250\) ms, không phải \(50{,}2\) ms. Sai số không đến từ độ chính xác phép cộng mà đến từ dữ liệu chưa có cùng đơn vị.

Trong mã nguồn và dữ liệu cấu hình, các tên như `setupMicros`, `budgetBytes`, `recordsPerBatch` giúp làm rõ hợp đồng. Nếu nhiều bộ phận trao đổi dữ liệu, cần thống nhất cả đơn vị lẫn ý nghĩa: thời gian chờ, thời gian xử lý và thời gian toàn tác vụ đều có đơn vị giây nhưng không đo cùng một thứ.

### 3.4. Kiểm tra thứ nguyên là điều kiện cần

Hai công thức \(T=cn\) và \(T=2cn\) đều đúng đơn vị. Chỉ mô hình phù hợp với ý nghĩa tác vụ mới xác định hệ số nào hợp lý. Kiểm tra đơn vị không chứng minh được rằng đã tính đủ chi phí, mô tả đúng quan hệ nhân quả hoặc dùng dữ liệu đo đại diện.

Nó đặc biệt hiệu quả để loại lỗi đổi đơn vị, nhầm tốc độ với thời gian và cộng nhầm đại lượng. Sau đó vẫn cần kiểm tra giả định và so sánh dự đoán với quan sát.

## 4. Mức độ nhạy: kết quả phụ thuộc vào điều gì?

### 4.1. Phân biệt đầu vào, tham số và giả định

Trong ví dụ xử lý lô:

- \(n\) mô tả khối lượng công việc của một lần chạy.
- \(k\) thường là lựa chọn cấu hình.
- \(h\), \(c\) là các tham số có thể được ước lượng từ đo đạc.
- “Các lô chạy nối tiếp” là giả định cấu trúc của mô hình.

Thay \(c\) thêm 10% là thay tham số trong cùng mô hình. Cho nhiều lô chạy song song là thay cấu trúc; không thể tự động mô tả bằng cách giảm \(c\) rồi cho rằng mọi kết luận cũ vẫn đúng.

Phân tích độ nhạy nên nói rõ cái gì thay đổi và cái gì được giữ cố định.

### 4.2. Thay đổi tuyệt đối và tương đối

Cho đầu ra \(y=f(p)\), khi tham số đổi từ \(p\) sang \(p+\Delta p\):

\[
\Delta y=f(p+\Delta p)-f(p).
\]

Nếu \(p\neq0\) và \(y\neq0\), thay đổi tương đối tương ứng là:

\[
\frac{\Delta p}{p},
\qquad
\frac{\Delta y}{y}.
\]

Độ nhạy tuyệt đối cho biết thay đổi bao nhiêu đơn vị đầu ra trên một đơn vị đầu vào. Độ nhạy tương đối giúp so sánh các tham số có đơn vị và thang đo khác nhau. Khi giá trị nền bằng \(0\), không dùng phần trăm theo công thức này; hãy báo thay đổi tuyệt đối hoặc chọn một thang tham chiếu được giải thích rõ.

Với hàm khả vi, độ nhạy cục bộ theo \(p\) là đạo hàm \(\partial f/\partial p\). Độ nhạy tương đối cục bộ có thể viết:

\[
S_p=\frac{p}{f}\frac{\partial f}{\partial p},
\]

với điều kiện các biểu thức đều xác định. Khi biến thiên đủ nhỏ trong vùng trơn:

\[
\frac{\Delta f}{f}\approx S_p\frac{\Delta p}{p}.
\]

Đây là xấp xỉ cục bộ, không phải bảo đảm cho một thay đổi lớn hoặc một bước đi qua ngưỡng rời rạc.

### 4.3. Đo độ nhạy của chi phí xử lý lô

Giữ \(n=1000\), \(k=100\), \(h=20\) ms/lô và \(c=0{,}1\) ms/bản ghi. Ta có \(B=10\):

\[
T=10\times20+1000\times0{,}1=300\ \text{ms}.
\]

Khi \(n,k\) cố định, công thức tuyến tính theo \(h,c\):

\[
\frac{\partial T}{\partial h}=10,
\qquad
\frac{\partial T}{\partial c}=1000.
\]

Không thể chỉ nhìn \(1000>10\) để kết luận \(c\) quan trọng hơn: hai đạo hàm có đơn vị khác nhau và các tham số có thang giá trị khác nhau. Dùng cùng tỷ lệ thay đổi cho ta bảng dễ so sánh hơn:

| Kịch bản | \(h\), ms/lô | \(c\), ms/bản ghi | \(T\), ms | So với nền |
|---|---:|---:|---:|---:|
| Giá trị nền | 20 | 0,10 | 300 | 0% |
| Chỉ tăng \(h\) 10% | 22 | 0,10 | 320 | +6,67% |
| Chỉ tăng \(c\) 10% | 20 | 0,11 | 310 | +3,33% |
| Cả hai tăng 10% | 22 | 0,11 | 330 | +10% |

Các độ nhạy tương đối tại điểm này là:

\[
S_h=\frac{hB}{T}=\frac{2}{3},
\qquad
S_c=\frac{cn}{T}=\frac{1}{3}.
\]

Với mức thay đổi tương đối như nhau, \(h\) ảnh hưởng nhiều hơn tại cấu hình đang xét. Nếu khả năng sai lệch của \(c\) lớn hơn rất nhiều so với \(h\), ưu tiên đo đạc có thể khác. Quyết định cần xét cả độ nhạy lẫn mức bất định thực tế của từng tham số.

### 4.4. Rời rạc và điểm nhảy làm phân tích thay đổi

Giữ \(k=100\), từ \(n=1000\) sang \(n=1001\), thời gian đổi từ \(300\) ms sang:

\[
T(1001)=11\times20+1001\times0{,}1=320{,}1\ \text{ms}.
\]

Khối lượng chỉ tăng \(0{,}1\%\), nhưng thời gian tăng \(6{,}7\%\). Nguyên nhân là số lô tăng, không phải chi phí mỗi bản ghi đột ngột thay đổi.

Tương tự, với \(n=1000\):

| \(k\), bản ghi/lô | Số lô | \(T\), ms |
|---:|---:|---:|
| 99 | 11 | 320 |
| 100 | 10 | 300 |
| 101 | 10 | 300 |

Tăng \(k\) từ 100 lên 101 chưa đem lại lợi ích trong mô hình, còn giảm xuống 99 tạo ngay một lô mới. Không có lý do để kỳ vọng hai hướng thay đổi cho kết quả đối xứng.

Ta có thể bỏ phép làm tròn để lấy xấp xỉ trơn:

\[
T_{\text{xấp xỉ}}=\frac{hn}{k}+cn.
\]

Với \(h>0\), sai khác thỏa:

\[
0\leq T-T_{\text{xấp xỉ}}<h.
\]

Bất đẳng thức này xuất phát từ \(0\leq\lceil n/k\rceil-n/k<1\). Khi \(h=0\), hai công thức bằng nhau. Với \(h>0\), sai số nhỏ hơn một chi phí chuẩn bị lô, nhưng vẫn có thể làm thay đổi quyết định nếu thời hạn nằm sát dự đoán. Khi kiểm tra một giới hạn cứng, nên dùng công thức có làm tròn.

## 5. Từ độ nhạy đến quyết định có khoảng dự phòng

### 5.1. Dùng khoảng tham số để kiểm tra giới hạn

Giả sử số liệu đo chỉ cho biết:

\[
h\in[18,22]\ \text{ms/lô},
\qquad
c\in[0{,}09,0{,}11]\ \text{ms/bản ghi}.
\]

Với \(n=1000\), \(k=100\), tính đơn điệu cho phép lập khoảng bao:

\[
T\in[10\times18+1000\times0{,}09,\;
10\times22+1000\times0{,}11]
=[270,330]\ \text{ms}.
\]

Nếu thời hạn là \(320\) ms, giá trị nền \(300\) ms đạt yêu cầu nhưng khoảng bao có phần vượt hạn. Ta chưa thể bảo đảm thời hạn cho mọi tham số trong khoảng đã nêu.

Khoảng này là giới hạn suy ra từ mô hình và tập tham số; nó không tự động là khoảng tin cậy hay phát biểu về xác suất. Nếu \(h,c\) có ràng buộc phụ thuộc lẫn nhau, hình chữ nhật tạo bởi hai khoảng có thể chứa những cặp không xảy ra được. Khi đó khoảng trên vẫn là một bao bảo thủ nếu các giá trị thực đều nằm trong hình chữ nhật, nhưng có thể chưa chặt.

Với cùng khoảng tham số, thử \(k=125\) cho \(B=8\):

\[
T_{\max}=8\times22+1000\times0{,}11=286\ \text{ms}.
\]

Cấu hình này có khoảng dự phòng \(320-286=34\) ms đối với giới hạn trên đã tính. Kết luận chỉ có hiệu lực nếu đổi kích thước lô vẫn giữ các khoảng \(h,c\) và các giả định khác phù hợp. Cần kiểm tra thêm bộ nhớ hoặc độ trễ chờ gom lô nếu chúng là ràng buộc của tác vụ thật.

### 5.2. Kết hợp đơn vị đo và biên nguyên trong bài toán bộ nhớ

Xét mô hình:

\[
M(n)=M_0+bn,
\]

với bộ nhớ nền \(M_0=16\) MiB, chi phí mỗi phần tử \(b=24\) byte/phần tử, ngân sách \(L=128\) MiB. Đổi về byte trước:

\[
n_{\max}
=\left\lfloor\frac{(128-16)\times1024^2}{24}\right\rfloor
=4\,893\,354.
\]

Phải lấy phần nguyên xuống vì \(n\) là số phần tử và ngân sách không được vượt. Kiểm tra hai phía:

- \(n=n_{\max}\): mô hình còn dư 16 byte.
- \(n=n_{\max}+1\): mô hình vượt ngân sách 8 byte.

Một lỗi đổi MiB thành MB hoặc làm tròn lên sẽ làm sai điểm giới hạn. Ngoài ra, giá trị 24 byte chỉ là tham số mô hình đã cho. Khi áp dụng vào chương trình, cần đo hoặc giải thích xem nó có bao gồm căn chỉnh, con trỏ, vùng chứa và các chi phí liên quan hay chưa.

Nếu \(b\) chưa chắc chắn, hãy xét \(b\) lớn nhất có thể chấp nhận thay vì mặc nhiên dùng trung bình để cam kết không hết bộ nhớ.

## 6. Đưa hợp đồng toán học vào cài đặt

Công thức số lô thường được viết cho số nguyên không âm dưới dạng:

```text
(n + k - 1) / k
```

Trên số nguyên toán học, công thức đúng khi \(k>0\). Trên kiểu số nguyên hữu hạn, phép cộng ở tử có thể tràn trước khi phép chia diễn ra. Một biểu thức tương đương tránh phép cộng lớn đó là:

```text
n / k + (n % k == 0 ? 0 : 1)
```

Ví dụ Java dưới đây biểu diễn thời gian bằng số nguyên microsecond. Nó phản ánh mô hình với các chi phí là số nguyên theo đơn vị đã chọn:

```java
static long predictMicros(
        long records,
        long recordsPerBatch,
        long setupMicrosPerBatch,
        long processingMicrosPerRecord) {
    if (records < 0 || recordsPerBatch <= 0
            || setupMicrosPerBatch < 0
            || processingMicrosPerRecord < 0) {
        throw new IllegalArgumentException("Invalid model input");
    }

    long batches = records / recordsPerBatch;
    if (records % recordsPerBatch != 0) {
        batches++;
    }

    long setupMicros = Math.multiplyExact(
            batches, setupMicrosPerBatch);
    long processingMicros = Math.multiplyExact(
            records, processingMicrosPerRecord);

    return Math.addExact(setupMicros, processingMicros);
}
```

Với `setupMicrosPerBatch = 20_000` và `processingMicrosPerRecord = 100`:

| Lời gọi theo \((n,k)\) | Kết quả mong đợi |
|---|---|
| \((0,100)\) | `0` microsecond |
| \((1,100)\) | `20_100` microsecond |
| \((100,100)\) | `30_000` microsecond |
| \((101,100)\) | `50_100` microsecond |
| \((-1,100)\) | Từ chối đầu vào |
| \((100,0)\) | Từ chối đầu vào |
| \((\texttt{Long.MAX_VALUE},1)\) | Báo tràn số qua `ArithmeticException` |

`Math.multiplyExact` và `Math.addExact` giúp phát hiện kết quả nằm ngoài miền biểu diễn của `long`. Chúng không chứng minh tham số phản ánh đúng thực tế; đây là lớp kiểm tra cài đặt khác với kiểm tra mô hình.

Với đầu vào hợp lệ, phép tăng `batches` cũng không tràn: khi chia hết thì không tăng; khi có số dư thì \(k\geq2\), nên thương nhỏ hơn rất nhiều giới hạn trên của `long`. Lập luận này dựa trực tiếp vào điều kiện tiền đề của hàm.

Nếu đo được chi phí nhỏ hơn một microsecond, cần chọn độ phân giải phù hợp hoặc mô tả sai số lượng tử hóa. Chuyển sang số nguyên không làm mất nhu cầu kiểm tra độ chính xác; nó chỉ làm đơn vị và miền biểu diễn rõ hơn.

## 7. Một quy trình kiểm tra có thể lặp lại

Với một mô hình mới, có thể thực hiện theo thứ tự sau:

1. **Viết hợp đồng:** biến nào là đầu vào, miền hợp lệ là gì, đầu ra đo điều gì, giả định nào đang được dùng?
2. **Gắn đơn vị:** kiểm tra từng tích, thương, phép cộng và phép quy đổi; giữ cả nhãn ngữ nghĩa khi cần.
3. **Chọn biên:** đầu vào rỗng, nhỏ nhất, ngay ngoài miền, hai phía của ngưỡng và giới hạn biểu diễn.
4. **Tính tay trường hợp nhỏ:** xác minh ý nghĩa trước khi tin vào mã nguồn hoặc bảng tính.
5. **Viết tính chất:** không âm, đơn điệu, đủ sức chứa, không vượt ngân sách hoặc quan hệ giữa các trường hợp.
6. **Thay đổi tham số:** dùng mức thay đổi có căn cứ; báo rõ biến giữ cố định, đơn vị, thay đổi tuyệt đối và tương đối.
7. **Kiểm tra quyết định:** khoảng đầu ra có cắt qua giới hạn chấp nhận không; giả định nào có thể làm quyết định đổi chiều?
8. **Đối chiếu quan sát:** đo trong các điều kiện đại diện, nhất là gần ngưỡng; cập nhật mô hình khi cấu trúc thực tế khác giả định.

Không cần quét mọi tổ hợp ngay từ đầu. Các biên có lý do toán học, các tính chất bất biến và vài kịch bản bất lợi có căn cứ thường giúp tìm ra điểm yếu trước. Nếu có nhiều tham số tương tác mạnh, phân tích từng tham số riêng lẻ chưa đủ; cần thay đổi kết hợp hoặc xét toàn bộ miền khả dĩ phù hợp với quyết định.

## 8. Những kết luận dễ bị suy rộng quá mức

| Kết luận vội | Điều cần kiểm tra thêm |
|---|---|
| “Đã chạy đúng vài ví dụ nên công thức đúng.” | Có xét đầu vào rỗng, ngưỡng làm tròn và các tính chất tổng quát không? |
| “Đơn vị đúng nên mô hình đúng.” | Các thành phần chi phí và giả định có phản ánh tác vụ không? |
| “Tăng đầu vào 1% thì đầu ra cũng tăng khoảng 1%.” | Có điểm nhảy, mẫu số gần 0 hoặc thay đổi chế độ không? |
| “Tham số có đạo hàm lớn nhất cần tối ưu trước.” | Đã xét đơn vị, mức thay đổi khả thi và bất định của tham số chưa? |
| “Giá trị trung bình đạt thời hạn nên hệ thống bảo đảm đạt.” | Giới hạn trên và phạm vi hiệu lực của mô hình là gì? |
| “Giảm sai số làm tròn sẽ sửa dự đoán.” | Sai lệch chính có đến từ giả định cấu trúc hoặc tham số đo chưa đúng không? |

Kiểm tra số học, kiểm tra tính đúng đắn của cài đặt và kiểm chứng mức phù hợp của mô hình là những công việc liên quan nhưng có tiêu chí riêng. Một chương trình có thể tính chính xác một mô hình chưa phù hợp; một mô hình phù hợp cũng có thể bị cài đặt sai.

## 9. Bài tập tự thực hành

### Bài 1: Tìm ngưỡng rời rạc

Cho \(k=64\), \(h=12\) ms/lô, \(c=0{,}25\) ms/bản ghi. Tính \(T\) tại \(n=0,1,63,64,65\). Giải thích vì sao chênh lệch từ 64 lên 65 lớn hơn từ 63 lên 64.

**Gợi ý đối chiếu:** thời gian lần lượt là \(0\), \(12{,}25\), \(27{,}75\), \(28\), \(40{,}25\) ms. Khi xuất hiện lô mới, chênh lệch gồm cả \(h\) lẫn \(c\).

### Bài 2: Phát hiện sai đơn vị

Một hệ thống nhận 200 yêu cầu/giây. Mỗi yêu cầu tạo 8 KiB dữ liệu. Lượng dữ liệu tạo ra mỗi giây là bao nhiêu MiB/giây? Vì sao không thể chỉ viết \(200\times8=1600\) rồi gắn đơn vị MB/giây?

**Gợi ý đối chiếu:** kết quả là \(1600\) KiB/giây, tương đương \(1{,}5625\) MiB/giây. Phép nhân cho ra đơn vị từ các thừa số; đổi sang đơn vị khác cần thêm bước quy đổi.

### Bài 3: Kiểm tra cam kết thời hạn

Với \(n=800\), \(k=100\), \(h\in[15,25]\) ms/lô và \(c\in[0{,}08,0{,}12]\) ms/bản ghi, xác định khoảng bao của \(T\). Mô hình có bảo đảm \(T\leq280\) ms trên toàn miền tham số này không?

**Gợi ý đối chiếu:** \(B=8\), \(T\in[184,296]\) ms. Chưa thể bảo đảm 280 ms trên toàn miền đã nêu. Điều này không nói rằng mọi lần chạy đều vượt hạn.

### Bài 4: Nêu điều kiện để dùng công thức

Một người dùng \(n_{\max}=\lfloor(L-M_0)/b\rfloor\) cho giới hạn bộ nhớ. Hãy nêu các điều kiện cần trước khi áp dụng.

**Gợi ý đối chiếu:** \(L\) và \(M_0\) phải cùng đơn vị, \(b>0\) phải có đơn vị bộ nhớ/phần tử, \(L\geq M_0\) để có ít nhất trường hợp \(n=0\) phù hợp, và mô hình tuyến tính phải mô tả đủ các khoản bộ nhớ đang cam kết. Nếu \(L<M_0\), ngay cả đầu vào rỗng cũng vượt ngân sách; kết quả âm không phải một số phần tử hợp lệ.

Sau các kiểm tra này, một kết luận tốt nên nêu được: mô hình áp dụng trong miền nào, đầu ra mang đơn vị gì, các điểm biên đã xử lý thế nào và quyết định còn đúng trong phạm vi thay đổi nào của tham số.
