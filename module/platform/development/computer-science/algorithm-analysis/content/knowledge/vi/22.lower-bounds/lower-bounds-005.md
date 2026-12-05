# Cận so sánh cho tìm kiếm trong một dãy đã sắp xếp

Khi một dãy đã được sắp xếp, tìm kiếm nhị phân có thể xác định vị trí của một khóa bằng cách liên tục loại bỏ khoảng một nửa phần tử còn khả năng chứa đáp án. Thuật toán này cần \(O(\log n)\) phép so sánh trong trường hợp xấu nhất với dãy có \(n\) phần tử. Nhưng liệu có thuật toán dựa trên so sánh nào luôn nhanh hơn đáng kể không?

Để trả lời, ta cần chứng minh một **cận dưới**: mọi thuật toán thuộc mô hình đang xét đều phải thực hiện ít nhất một số phép so sánh nhất định trên một đầu vào khó. Với tìm kiếm trong dãy đã sắp xếp, có thể mô hình hóa thuật toán bằng **cây quyết định so sánh**. Mỗi phép so sánh chia các trường hợp đầu vào thành những nhánh; mỗi lá phải xác định được kết quả tìm kiếm. Vì có nhiều vị trí chèn hoặc khóa cần phân biệt, cây không thể quá nông.

Bài học này xây dựng mô hình so sánh, chứng minh cận \(\lceil\log_2(n+1)\rceil\) cho tìm kiếm trong dãy gồm \(n\) khóa phân biệt, và giải thích vì sao tìm kiếm nhị phân đạt đúng bậc tiệm cận tối ưu. Ta cũng xét cận trung bình theo phân phối truy vấn, thuật toán ngẫu nhiên, chi phí truy cập bộ nhớ và những trường hợp mô hình so sánh không còn mô tả đầy đủ bài toán.

## 1. Bài toán tìm kiếm trong dãy đã sắp xếp

Cho dãy tăng nghiêm ngặt:

\[
A=(a_1,a_2,\ldots,a_n),
\qquad a_1<a_2<\cdots<a_n.
\]

Ta nhận một khóa truy vấn \(x\) và cần xác định một trong các kết quả:

- \(x=a_i\) với một chỉ số \(i\), nếu khóa xuất hiện trong dãy.
- \(x\) không xuất hiện và cần biết vị trí chèn để giữ thứ tự.

Nếu định nghĩa:

\[
r(x)=|\{i:a_i<x\}|,
\]

thì vị trí chèn của \(x\) là giữa \(a_{r(x)}\) và \(a_{r(x)+1}\), với quy ước \(a_0=-\infty\) và \(a_{n+1}=+\infty\). Có \(n+1\) khoảng chèn:

\[
(-\infty,a_1),\ (a_1,a_2),\ldots,
(a_{n-1},a_n),\ (a_n,+\infty).
\]

Đối với một truy vấn không bằng phần tử nào trong dãy, kết quả tìm kiếm chính là một trong \(n+1\) khoảng này. Xác định đúng khoảng tương đương với xác định vị trí chèn.

Trong phần chứng minh cận dưới, ta giả sử miền khóa có thể chứa ít nhất một giá trị truy vấn trong mỗi khoảng chèn. Đây là giả định tự nhiên với miền số nguyên không bị giới hạn hoặc miền số thực. Nếu miền giá trị chỉ gồm đúng các khóa đang lưu, bài toán chỉ có truy vấn thành công và ta sẽ dùng một lập luận riêng.

## 2. Mô hình so sánh

Trong mô hình so sánh, thuật toán được phép hỏi quan hệ thứ tự giữa khóa truy vấn \(x\) và một phần tử \(a_i\). Một phép so sánh ba ngả trả về một trong ba kết quả:

\[
x<a_i,\qquad x=a_i,\qquad x>a_i.
\]

Ta tính mỗi phép so sánh khóa là một đơn vị chi phí. Thuật toán có thể dùng kết quả của các phép so sánh trước để chọn phần tử tiếp theo cần so sánh.

Mô hình này cố ý bỏ qua những cách khai thác biểu diễn số học cụ thể của khóa. Chẳng hạn, thuật toán không được tự suy ra vị trí từ phép chia giá trị số nếu việc đó không được xem là phép so sánh. Mục tiêu là tìm giới hạn áp dụng cho mọi thuật toán chỉ dựa vào thông tin thứ tự.

### 2.1. Những gì mô hình cho phép

- Dãy đã được sắp xếp và các phần tử có thể được so sánh theo thứ tự.
- Thuật toán chọn chỉ số cần so sánh một cách thích nghi.
- Nhánh tiếp theo có thể phụ thuộc vào kết quả các phép so sánh trước.
- Thuật toán dừng khi thông tin thu được đủ để xác định kết quả.

### 2.2. Những gì đang được đo

Đại lượng chính là số phép so sánh giữa \(x\) và các khóa trong dãy. Nếu mỗi phép so sánh có chi phí hằng số, cận số phép so sánh cũng là cận thời gian trong mô hình RAM có truy cập chỉ số \(O(1)\).

Nếu so sánh chuỗi có độ dài biến thiên, hoặc truy cập phần tử cần đi qua danh sách liên kết, thời gian thực tế còn có các chi phí khác. Ta sẽ phân biệt các chi phí này ở phần sau.

## 3. Cây quyết định so sánh

Một thuật toán tìm kiếm xác định có thể được biểu diễn thành cây quyết định:

- Mỗi nút trong biểu diễn một phép so sánh.
- Các cạnh đi ra biểu diễn kết quả có thể của phép so sánh.
- Mỗi lá biểu diễn kết quả mà thuật toán kết luận.

Với phép so sánh ba ngả, một nút có thể có ba nhánh \(<\), \(=\), \(>\). Khi truy vấn không bằng phần tử nào, nhánh bằng không thể xảy ra; cây được giới hạn trên các truy vấn không thành công trở thành cây nhị phân.

Một lá phải phân biệt được các kết quả mà thuật toán cần trả về. Nếu hai khoảng chèn khác nhau đi đến cùng một lá, thuật toán không biết phải trả về vị trí nào và có thể sai trên ít nhất một truy vấn.

### 3.1. Minh họa với ba khóa

Cho:

\[
a_1<a_2<a_3.
\]

Các truy vấn không thành công thuộc bốn khoảng:

\[
G_0=(-\infty,a_1),\quad
G_1=(a_1,a_2),\quad
G_2=(a_2,a_3),\quad
G_3=(a_3,+\infty).
\]

Nếu so sánh \(x\) với \(a_2\), ta biết:

- \(x<a_2\): truy vấn nằm trong \(G_0\) hoặc \(G_1\).
- \(x>a_2\): truy vấn nằm trong \(G_2\) hoặc \(G_3\).

Một phép so sánh chia bốn khả năng thành hai nhóm. Cần thêm thông tin để phân biệt hai khoảng còn lại trong nhóm đã chọn.

<text color="secondary" size="sm">Cây quyết định cho các truy vấn không thành công với ba khóa:</text>

~~~text
                 so sánh x với a2
                  /           \
               x<a2           x>a2
               /                 \
       so sánh với a1       so sánh với a3
          /     \              /     \
         G0     G1            G2     G3
~~~

Trong sơ đồ, mỗi lá tương ứng một khoảng chèn. Mọi thuật toán đúng phải có cách phân biệt cả bốn khoảng.

## 4. Cận dưới bằng số lá của cây nhị phân

Giả sử một thuật toán xác định luôn tìm đúng vị trí chèn cho mọi truy vấn không thành công. Gọi \(h\) là số phép so sánh lớn nhất trên một truy vấn như vậy.

Trên các truy vấn không thành công, mỗi phép so sánh chỉ có hai kết quả:

\[
x<a_i\quad\text{hoặc}\quad x>a_i.
\]

Vì thế, cây quyết định bị giới hạn trên tập truy vấn này là cây nhị phân có chiều cao không quá \(h\).

Một cây nhị phân có chiều cao \(h\) có nhiều nhất:

\[
2^h
\]

lá. Điều này đạt được khi mọi mức, trừ mức lá, đều có đủ hai nhánh. Cây tìm kiếm phải có ít nhất \(n+1\) lá để phân biệt \(n+1\) khoảng chèn. Do đó:

\[
2^h\ge n+1.
\]

Lấy logarit cơ số 2:

\[
h\ge\log_2(n+1).
\]

Vì \(h\) là số nguyên:

\[
\boxed{
h\ge\left\lceil\log_2(n+1)\right\rceil.
}
\]

Đây là cận dưới cho số phép so sánh trong trường hợp xấu nhất của mọi thuật toán xác định tìm vị trí chèn trong mô hình so sánh.

### 4.1. Vì sao số lá phải ít nhất là \(n+1\)?

Mỗi khoảng chèn chứa những truy vấn có cùng đáp án vị trí, nhưng hai khoảng khác nhau có vị trí chèn khác nhau. Nếu hai khoảng đi đến cùng một lá, thuật toán sẽ trả về cùng một vị trí cho cả hai, nên ít nhất một kết quả sai.

Do đó, mỗi khoảng phải được đại diện bởi một lá riêng. Đây là bước liên hệ số trường hợp cần phân biệt với kích thước cây quyết định.

### 4.2. Vì sao cận này áp dụng cho trường hợp xấu nhất?

Cây có chiều cao \(h\) nghĩa là mọi đường từ gốc đến lá đều dùng không quá \(h\) phép so sánh. Nếu cây cần ít nhất \(n+1\) lá, chiều cao không thể nhỏ hơn \(\lceil\log_2(n+1)\rceil\). Vì vậy, tồn tại ít nhất một truy vấn buộc thuật toán thực hiện ít nhất số phép so sánh đó.

Lập luận không chỉ ra trước truy vấn nào là khó. Nó chứng minh rằng không thể làm mọi truy vấn đều có đường đi ngắn hơn cận.

## 5. Cận dưới ngay cả khi chỉ truy vấn khóa có trong dãy

Có thể đặt bài toán hẹp hơn: ta biết chắc \(x\) bằng một trong \(n\) khóa và chỉ cần trả về chỉ số của khóa đó. Khi so sánh \(x\) với \(a_i\), có ba kết quả, nhưng nhánh bằng kết thúc ngay vì đã tìm thấy khóa. Hai nhánh nhỏ hơn và lớn hơn tiếp tục xử lý các khóa còn lại.

Gọi \(S(h)\) là số khóa phân biệt lớn nhất mà một cây tìm kiếm có thể nhận diện đúng nếu mỗi truy vấn dùng không quá \(h\) phép so sánh.

Với \(h=0\), không có phép so sánh nào nên không thể phân biệt khóa:

\[
S(0)=0.
\]

Ở nút gốc, thuật toán so sánh với một khóa \(a_j\):

- Nhánh bằng nhận diện được đúng một khóa \(a_j\).
- Nhánh nhỏ hơn có thể nhận diện nhiều nhất \(S(h-1)\) khóa.
- Nhánh lớn hơn có thể nhận diện nhiều nhất \(S(h-1)\) khóa.

Do đó:

\[
S(h)\le1+2S(h-1).
\]

Giải bằng quy nạp:

\[
S(h)\le1+2(1+2S(h-2))
\le\cdots\le2^h-1.
\]

Muốn nhận diện \(n\) khóa:

\[
n\le2^h-1.
\]

Suy ra:

\[
\boxed{
h\ge\left\lceil\log_2(n+1)\right\rceil.
}
\]

Vì vậy, ngay cả khi chỉ xét truy vấn thành công, một thuật toán tìm kiếm dựa trên so sánh vẫn cần \(\Omega(\log n)\) phép so sánh trong trường hợp xấu nhất.

## 6. Cận dưới và tìm kiếm nhị phân

Tìm kiếm nhị phân so sánh khóa truy vấn với phần tử ở giữa khoảng đang xét:

1. Nếu bằng, trả về vị trí giữa.
2. Nếu nhỏ hơn, chỉ tiếp tục ở nửa trái.
3. Nếu lớn hơn, chỉ tiếp tục ở nửa phải.

Sau mỗi phép so sánh không thành công, số phần tử còn có thể chứa khóa giảm xấp xỉ một nửa. Sau \(k\) lần, số phần tử ứng viên không vượt quá khoảng \(n/2^k\). Để khoảng ứng viên rỗng hoặc chỉ còn một trường hợp cần xử lý, số lần so sánh là \(O(\log n)\).

Kết hợp với cận dưới:

\[
\Omega(\log n)\le
\text{số phép so sánh tối ưu trong trường hợp xấu nhất}
\le O(\log n).
\]

Do đó:

\[
\boxed{\text{Tìm kiếm trong dãy đã sắp xếp có độ phức tạp so sánh tối ưu }\Theta(\log n).}
\]

Tìm kiếm nhị phân đạt tối ưu về bậc tiệm cận trong mô hình so sánh. Với cách chia khoảng cân bằng, cây quyết định có chiều cao \(O(\log n)\); cận dưới cho biết không thuật toán so sánh nào có thể đạt \(o(\log n)\) trong trường hợp xấu nhất.

## 7. Cận chính xác và cận tiệm cận

Từ cây nhị phân cho truy vấn không thành công, ta có cận chính xác:

\[
h_{\min}\ge\lceil\log_2(n+1)\rceil.
\]

Trong mô hình tìm vị trí chèn bằng phép so sánh nhị phân, có thể xây dựng cây cân bằng với \(n+1\) lá và chiều cao \(\lceil\log_2(n+1)\rceil\). Vì vậy, cận này đạt được cho bài toán xác định khoảng chèn.

Trong nhiều phân tích thuật toán, ta chỉ cần kết luận:

\[
h_{\min}=\Omega(\log n).
\]

Ký hiệu \(\Omega\) bỏ qua hằng số và các sai khác nhỏ do làm tròn. Nó cho biết tốc độ tăng tối thiểu theo quy mô đầu vào.

Không nên nhầm:

- \(\lceil\log_2(n+1)\rceil\) là một cận số phép so sánh cụ thể trong mô hình đã nêu.
- \(\Omega(\log n)\) là phát biểu tiệm cận, không chỉ định chính xác số phép so sánh cho từng \(n\).
- \(\Theta(\log n)\) cho biết có cả cận trên và cận dưới cùng bậc.

## 8. Cận trung bình theo phân phối các khoảng truy vấn

Trường hợp xấu nhất giả định ta quan tâm truy vấn khó nhất. Trong một hệ thống thực tế, các khoảng truy vấn có thể xuất hiện với xác suất khác nhau.

Gọi \(G_i\) là sự kiện truy vấn nằm trong khoảng chèn thứ \(i\), với:

\[
q_i=P(G_i),\qquad
\sum_{i=0}^{n}q_i=1.
\]

Gọi \(d_i\) là số phép so sánh trên đường đi đến lá tương ứng với khoảng \(G_i\). Số phép so sánh kỳ vọng:

\[
\mathbb{E}[C]=\sum_{i=0}^{n}q_i d_i.
\]

Các đường đi từ gốc đến lá của cây nhị phân tạo thành một mã tiền tố: không đường đi nào là tiền tố của đường đi khác. Bất đẳng thức Kraft cho:

\[
\sum_{i=0}^{n}2^{-d_i}\le1.
\]

Một kết quả cơ bản của lý thuyết mã hóa cho biết độ dài mã trung bình của một mã tiền tố không thể nhỏ hơn entropy của phân phối:

\[
\boxed{
\mathbb{E}[C]\ge
H(q)
=-\sum_{i=0}^{n}q_i\log_2q_i.
}
\]

Quy ước \(0\log_2 0=0\).

### 8.1. Truy vấn phân bố đều

Nếu mọi khoảng chèn có xác suất bằng nhau:

\[
q_i=\frac1{n+1},
\]

thì entropy:

\[
H(q)=\log_2(n+1).
\]

Vì vậy:

\[
\mathbb{E}[C]\ge\log_2(n+1).
\]

Trong trường hợp này, ngay cả số phép so sánh trung bình cũng phải tăng theo \(\log n\).

### 8.2. Truy vấn tập trung ở một khoảng

Nếu một khoảng có xác suất rất lớn, entropy có thể nhỏ hơn nhiều so với \(\log_2(n+1)\). Một cây quyết định có thể đặt khoảng thường gặp ở độ sâu nhỏ và để những khoảng hiếm ở sâu hơn.

Điều đó không mâu thuẫn với cận trường hợp xấu nhất. Một thuật toán có thể rất nhanh trên truy vấn phổ biến nhưng vẫn phải có một đường đi dài cho các trường hợp hiếm.

## 9. Cây tìm kiếm tối ưu cho phân phối không đều

Khi biết trước xác suất truy vấn, ta có thể xây dựng một cây quyết định không cân bằng để giảm chi phí trung bình. Ý tưởng là:

- Đặt các khoảng có xác suất cao gần gốc.
- Chấp nhận đường đi dài hơn cho các khoảng hiếm.
- Giữ nguyên thứ tự các khoảng trong cây tìm kiếm, vì mỗi phép so sánh chia miền thành phần nhỏ hơn và lớn hơn.

Đây là bài toán cây tìm kiếm nhị phân tối ưu (optimal binary search tree) khi xác suất truy vấn thành công và không thành công được cho trước. Cây tối ưu có thể được tìm bằng quy hoạch động trong các mô hình chuẩn.

Entropy là một cận dưới thông tin cho chi phí trung bình. Do cây tìm kiếm còn bị ràng buộc thứ tự, không phải mọi mã tiền tố đều tương ứng với một cây tìm kiếm hợp lệ. Vì thế, entropy cho một cận dưới; nó không tự động cung cấp cây tìm kiếm đạt đúng giá trị đó.

## 10. Cận dưới cho thuật toán ngẫu nhiên

Một thuật toán ngẫu nhiên có thể chọn pivot ngẫu nhiên hoặc dùng các bit ngẫu nhiên để quyết định thứ tự so sánh. Với thuật toán ngẫu nhiên **luôn trả lời đúng** (zero-error, chẳng hạn Las Vegas), liệu nó có thể tránh cận \(\Omega(\log n)\) trong trường hợp xấu nhất về số phép so sánh kỳ vọng không?

Trong mô hình so sánh, câu trả lời là không nếu ta xét số phép so sánh kỳ vọng trong trường hợp xấu nhất.

Xét phân phối đều trên \(n+1\) khoảng chèn. Cố định trước toàn bộ lựa chọn ngẫu nhiên của thuật toán. Vì thuật toán luôn đúng, với mỗi chuỗi ngẫu nhiên cố định, thuật toán thu được vẫn phải phân biệt đúng \(n+1\) khoảng. Theo cận entropy:

\[
\mathbb{E}_{G}[C\mid R=r]\ge\log_2(n+1)
\]

với mọi chuỗi ngẫu nhiên cố định \(r\) mà thuật toán thực hiện đúng.

Lấy kỳ vọng tiếp theo theo ngẫu nhiên \(R\):

\[
\mathbb{E}_{R}\mathbb{E}_{G}[C\mid R]
\ge\log_2(n+1).
\]

Đổi thứ tự kỳ vọng:

\[
\mathbb{E}_{G}\mathbb{E}_{R}[C]
\ge\log_2(n+1).
\]

Do giá trị lớn nhất không nhỏ hơn trung bình, tồn tại ít nhất một khoảng chèn mà số phép so sánh kỳ vọng theo ngẫu nhiên của thuật toán không nhỏ hơn \(\log_2(n+1)\).

Vậy:

\[
\boxed{
\max_G\mathbb{E}_{R}[C(G,R)]
\ge\log_2(n+1).
}
\]

Ngẫu nhiên hóa không loại bỏ cận dưới so sánh này. Nó có thể thay đổi phân phối chi phí giữa các đầu vào, nhưng vẫn tồn tại đầu vào có chi phí kỳ vọng ít nhất ở bậc \(\log n\).

Lập luận cố định seed ở trên áp dụng trực tiếp cho thuật toán zero-error. Với thuật toán Monte Carlo cho phép trả lời sai với xác suất dương, một seed cố định có thể tạo ra cây quyết định không đúng trên một số đầu vào; khi đó không thể dùng nguyên xi lập luận cây chính xác cho từng seed. Muốn chứng minh cận cho thuật toán có lỗi, cần nêu mức lỗi và dùng một lập luận phân phối như định lý Yao hoặc một cận thông tin phù hợp với mô hình lỗi.

## 11. Lập luận đối kháng

Một cách nhìn khác là để đối thủ duy trì tập các khoảng chèn còn có thể chứa truy vấn. Mỗi phép so sánh trên một truy vấn không thành công chia tập ứng viên thành hai nhóm:

- Các khoảng ở bên trái phần tử được so sánh.
- Các khoảng ở bên phải phần tử được so sánh.

Đối thủ chọn nhóm lớn hơn làm tập ứng viên tiếp tục. Sau một phép so sánh, tập ứng viên còn ít nhất bằng một nửa kích thước trước đó, làm tròn lên:

\[
m_{t+1}\ge\left\lceil\frac{m_t}{2}\right\rceil.
\]

Ban đầu \(m_0=n+1\). Sau \(t\) phép so sánh, vẫn còn ít nhất khoảng:

\[
\frac{n+1}{2^t}
\]

trường hợp có thể xảy ra. Để chỉ còn một trường hợp, cần:

\[
2^t\ge n+1.
\]

Suy ra:

\[
t\ge\lceil\log_2(n+1)\rceil.
\]

Đây là cách diễn giải theo chiến lược đối kháng: dù thuật toán chọn phần tử nào để so sánh, đối thủ vẫn có thể giữ lại một nhóm lớn các đáp án có thể cho đến khi đủ số phép so sánh.

## 12. So sánh với tìm kiếm tuyến tính

Tìm kiếm tuyến tính kiểm tra lần lượt từng phần tử:

~~~text
LINEAR-SEARCH(A, x):
    for i = 1 to n:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Trong trường hợp xấu nhất, thuật toán thực hiện \(\Theta(n)\) phép so sánh. Nó không khai thác thứ tự đã sắp xếp để loại bỏ một nửa các khả năng sau mỗi bước.

Tìm kiếm nhị phân có:

\[
T_{\text{binary}}(n)=\Theta(\log n),
\]

trong khi tìm kiếm tuyến tính có:

\[
T_{\text{linear}}(n)=\Theta(n).
\]

Với \(n\) lớn và truy vấn không tập trung ở đầu dãy, tìm kiếm nhị phân có lợi thế rõ rệt. Tuy nhiên, tìm kiếm tuyến tính vẫn có thể phù hợp nếu dãy rất nhỏ, dữ liệu không hỗ trợ truy cập ngẫu nhiên, hoặc truy vấn thường khớp phần tử đầu tiên.

## 13. Ví dụ tính cận so sánh

Giả sử dãy có \(n=1.000\) khóa phân biệt. Có \(1.001\) khoảng chèn. Cận dưới:

\[
h\ge\lceil\log_2(1001)\rceil.
\]

Ta có:

\[
2^9=512<1001\le1024=2^{10}.
\]

Do đó:

\[
h\ge10.
\]

Không thuật toán so sánh nào có thể xác định vị trí chèn cho mọi truy vấn không thành công bằng tối đa 9 phép so sánh.

Tìm kiếm nhị phân cần khoảng 10 phép so sánh trong trường hợp xấu nhất theo mô hình cân bằng này. Khi \(n\) tăng gấp đôi, số phép so sánh tăng thêm xấp xỉ một đơn vị, thay vì tăng gấp đôi như tìm kiếm tuyến tính.

## 14. Tìm kiếm vị trí chèn và tìm kiếm chính xác

Hai mục tiêu thường gặp:

**Tìm khóa:** xác định \(x\) có xuất hiện hay không và trả về vị trí nếu có.

**Tìm vị trí chèn:** trả về chỉ số đầu tiên \(i\) sao cho \(a_i\ge x\), hoặc \(n+1\) nếu không có phần tử như vậy.

Tìm vị trí chèn có \(n+1\) kết quả có thể cho các truy vấn không thành công. Vì vậy, cây quyết định phải có ít nhất \(n+1\) lá trên tập truy vấn đó.

Tìm khóa có \(n\) kết quả thành công nếu ta chỉ xét các truy vấn bằng một phần tử. Lập luận truy hồi \(S(h)\le1+2S(h-1)\) cho cùng cận \(\lceil\log_2(n+1)\rceil\).

Trong cài đặt, hàm lower_bound thường tìm vị trí chèn trước, sau đó kiểm tra phần tử ở vị trí đó có bằng \(x\) không. Phép kiểm tra bằng cuối cùng có thể cộng thêm một phép so sánh; điều này không làm thay đổi bậc \(\Theta(\log n)\).

## 15. Tìm kiếm trên dãy có phần tử trùng lặp

Các chứng minh trước giả sử \(n\) khóa phân biệt. Nếu dãy có khóa trùng lặp, số kết quả cần phân biệt phụ thuộc mục tiêu:

- Nếu chỉ cần biết giá trị \(x\) có xuất hiện hay không, số giá trị phân biệt mới là yếu tố quyết định số nhóm khóa.
- Nếu cần vị trí xuất hiện đầu tiên hoặc cuối cùng, các nhóm trùng lặp tạo ra ranh giới cần xác định.
- Nếu cần trả về một vị trí bất kỳ chứa \(x\), nhiều chỉ số có thể cùng là đáp án hợp lệ.

Gọi \(m\) là số giá trị phân biệt. Một cận theo số nhóm giá trị thường có dạng \(\Omega(\log(m+1))\), tùy yêu cầu đầu ra. Không nên thay \(n\) bằng \(m\) hoặc ngược lại mà không xác định chính xác các kết quả phải phân biệt.

## 16. Ảnh hưởng của chi phí truy cập bộ nhớ

Cận dưới \(\Omega(\log n)\) đếm phép so sánh. Để suy ra thời gian chạy \(O(\log n)\), ta thường giả định mảng hỗ trợ truy cập phần tử giữa trong \(O(1)\).

Với mảng hoặc vùng nhớ truy cập ngẫu nhiên:

- Tính chỉ số giữa mất \(O(1)\).
- Đọc phần tử ở chỉ số đó mất \(O(1)\) theo mô hình RAM.
- Mỗi vòng loại bỏ khoảng một nửa phần tử.

Do đó, thời gian tìm kiếm nhị phân là \(O(\log n)\).

Với danh sách liên kết đơn:

- Không thể nhảy trực tiếp đến nút giữa trong \(O(1)\).
- Muốn đến một nút ở giữa cần đi qua các liên kết trước đó.
- Số phép so sánh có thể là \(O(\log n)\), nhưng số bước đi qua nút có thể là \(O(n)\).

Vì vậy, cận dưới so sánh không tự nó quyết định thời gian thực tế. Phải nêu mô hình truy cập dữ liệu cùng với mô hình so sánh.

## 17. Khi phép so sánh không có chi phí hằng số

Nếu khóa là chuỗi, một phép so sánh từ điển có thể cần đọc nhiều ký tự. Gọi \(L\) là độ dài tối đa của khóa, chi phí một phép so sánh có thể là \(O(L)\) trong trường hợp xấu nhất.

Tìm kiếm nhị phân khi đó có:

\[
O(L\log n)
\]

thời gian theo mô hình đơn giản này, dù chỉ dùng \(O(\log n)\) lần gọi bộ so sánh.

Nếu khóa có cấu trúc phức tạp, cần tách:

- Số lần gọi phép so sánh.
- Chi phí của mỗi phép so sánh.
- Chi phí đọc và giải mã khóa.
- Chi phí truy cập bộ nhớ hoặc lưu trữ ngoài.

Một cận dưới về số lần so sánh vẫn có giá trị, nhưng để chuyển thành cận thời gian phải nhân hoặc kết hợp với chi phí của phép so sánh theo mô hình cụ thể.

## 18. Giới hạn của cận dưới trong mô hình so sánh

Cận \(\Omega(\log n)\) không áp dụng cho mọi thuật toán tìm kiếm trong mọi mô hình tính toán. Nó áp dụng khi thuật toán chỉ thu thập thông tin về thứ tự thông qua phép so sánh.

Một số kỹ thuật có thể khai thác cấu trúc miền khóa:

- **Bảng băm:** có thể hỗ trợ tra cứu kỳ vọng \(O(1)\) sau khi xây dựng chỉ mục, dưới các giả định về hàm băm và xử lý va chạm.
- **Direct addressing:** nếu miền khóa nhỏ và có thể cấp phát bảng theo giá trị khóa, tra cứu có thể \(O(1)\).
- **Cấu trúc từ điển số nguyên:** có thể dùng các cấu trúc chuyên biệt để đạt thời gian phụ thuộc vào kích thước miền giá trị \(U\), chẳng hạn \(O(\log\log U)\) trong một số mô hình và cấu trúc.
- **Tìm kiếm nội suy:** có thể đạt thời gian kỳ vọng tốt hơn trên dữ liệu số có phân phối thích hợp, nhưng không có bảo đảm worst-case \(O(\log\log n)\) cho mọi đầu vào.

Các phương pháp này dùng thêm thông tin hoặc phép toán ngoài mô hình so sánh thuần túy. Chúng không bác bỏ cận dưới; chúng giải một bài toán trong mô hình mạnh hơn hoặc dưới giả định dữ liệu cụ thể.

## 19. Tiền xử lý và nhiều truy vấn

Cận dưới ở đây xét một truy vấn trên một dãy đã được sắp xếp. Nếu có nhiều truy vấn, hệ thống có thể đầu tư tiền xử lý để tạo chỉ mục.

Ví dụ:

- Sắp xếp dãy chưa sắp xếp tốn chi phí tiền xử lý.
- Xây dựng bảng băm tốn thời gian và bộ nhớ.
- Tạo chỉ mục phụ có thể giảm số phép truy cập cho các truy vấn sau.

Khi đánh giá tổng chi phí, cần tính:

\[
T_{\text{total}}
=T_{\text{preprocess}}+
\sum_{j=1}^{q}T_{\text{query},j}.
\]

Một cấu trúc có truy vấn nhanh hơn vẫn có thể không có lợi nếu tiền xử lý quá đắt hoặc số truy vấn \(q\) quá nhỏ. Cận dưới cho từng truy vấn trong mô hình so sánh không tự động chặn tổng chi phí của hệ thống có tiền xử lý và cấu trúc bổ sung.

## 20. Trường hợp tốt nhất, trung bình và xấu nhất

Tìm kiếm nhị phân có thể kết thúc ngay ở phép so sánh đầu tiên nếu \(x\) bằng phần tử giữa. Đó là trường hợp tốt nhất \(O(1)\).

Tuy nhiên:

- **Best-case:** tồn tại truy vấn được trả lời rất nhanh.
- **Average-case:** phụ thuộc phân phối truy vấn và cách chọn cây tìm kiếm.
- **Worst-case:** truy vấn khó nhất buộc thuật toán đi theo đường dài nhất.

Cận dưới \(\Omega(\log n)\) đang nói về trường hợp xấu nhất, hoặc về số so sánh trung bình dưới phân phối đều trên các khoảng chèn. Nó không khẳng định mọi truy vấn đều cần \(\Omega(\log n)\).

## 21. Dùng cận dưới để đánh giá thuật toán

Khi thiết kế một thuật toán tìm kiếm, có thể dùng cận dưới làm mốc:

1. Xác định đầu ra mà thuật toán phải phân biệt.
2. Đếm số trường hợp đầu vào có đáp án khác nhau.
3. Xác định một phép toán cung cấp bao nhiêu kết quả có thể.
4. Xây dựng cây quyết định hoặc lập luận thông tin.
5. Suy ra số bước tối thiểu trong trường hợp xấu nhất.
6. So sánh thuật toán cụ thể với cận dưới.

Nếu thuật toán có cận trên cùng bậc với cận dưới, ta gọi nó là tối ưu tiệm cận trong mô hình đó. Nếu còn khoảng cách, có thể còn cơ hội cải tiến hoặc mô hình chi phí chưa phù hợp.

## 22. Bảng tổng hợp

| Nội dung | Kết quả |
|---|---|
| Số khoảng chèn của \(n\) khóa phân biệt | \(n+1\) |
| Số lá tối đa của cây nhị phân cao \(h\) | \(2^h\) |
| Cận dưới tìm vị trí chèn | \(h\ge\lceil\log_2(n+1)\rceil\) |
| Số khóa tối đa nhận diện trong \(h\) phép so sánh ba ngả | \(2^h-1\) |
| Cận dưới tìm khóa thành công trong trường hợp xấu nhất | \(h\ge\lceil\log_2(n+1)\rceil\) |
| Cận trung bình với phân phối khoảng chèn \(q_i\) | \(\mathbb{E}[C]\ge-\sum_iq_i\log_2q_i\) |
| Tìm kiếm nhị phân trên mảng truy cập ngẫu nhiên | \(O(\log n)\) phép so sánh và thời gian |
| Độ phức tạp so sánh tối ưu trong trường hợp xấu nhất | \(\Theta(\log n)\) |

## 23. Những lỗi thường gặp

- **Dùng số phần tử làm số lá mà quên các khoảng chèn.** Tìm vị trí chèn có \(n+1\) kết quả không thành công.
- **Cho rằng một phép so sánh luôn có ba nhánh hữu ích.** Với truy vấn không thành công, nhánh bằng không thể xảy ra nên cây bị giới hạn là cây nhị phân.
- **Nhầm cận dưới trường hợp xấu nhất với mọi truy vấn.** Một số truy vấn có thể được trả lời trong \(O(1)\).
- **Dùng \(\log_3 n\) làm cận chính xác chỉ vì phép so sánh có ba kết quả.** Nhánh bằng kết thúc ngay, còn hai nhánh thứ tự tiếp tục; cấu trúc cây phải được tính đúng.
- **Quên giả định khóa phân biệt.** Nếu có phần tử trùng lặp, phải xác định số nhóm giá trị và yêu cầu đầu ra.
- **Kết luận thời gian \(O(\log n)\) chỉ từ số phép so sánh.** Cần giả định truy cập phần tử giữa và so sánh có chi phí phù hợp.
- **Áp dụng cận so sánh cho direct addressing hoặc hashing.** Những phương pháp này khai thác mô hình tính toán hoặc tiền xử lý khác.
- **Bỏ qua phân phối truy vấn.** Cận trung bình có thể phụ thuộc entropy của các khoảng truy vấn.
- **Cho rằng ngẫu nhiên hóa vượt qua cận dưới.** Với mô hình so sánh, vẫn có đầu vào có số phép so sánh kỳ vọng ít nhất \(\Omega(\log n)\).
- **Bỏ qua tiền xử lý.** Cần tính chi phí xây dựng chỉ mục khi so sánh nhiều truy vấn.

## 24. Quy trình chứng minh cận dưới cho một bài toán tìm kiếm

Khi gặp một bài toán tìm kiếm khác, hãy thử quy trình:

1. Viết rõ tập đầu vào hợp lệ và các đáp án có thể.
2. Chọn một tập con đầu vào đủ để tạo cận dưới.
3. Xác định chính xác thông tin mà một phép so sánh cung cấp.
4. Xây dựng cây quyết định cho các đầu vào trong tập con.
5. Chứng minh mỗi đáp án khác nhau cần một lá khác nhau.
6. Dùng giới hạn số lá theo chiều cao để chặn số bước.
7. Nếu xét trung bình, gán xác suất cho các lá và dùng entropy.
8. Nếu thuật toán ngẫu nhiên, cố định ngẫu nhiên rồi lấy kỳ vọng.
9. Ghi rõ mô hình tính toán và loại chi phí đang được chặn.
10. So sánh cận dưới với thuật toán cụ thể để đánh giá tính tối ưu.

## 25. Bài tập tự kiểm tra

**Câu 1.** Với \(n\) khóa phân biệt, có bao nhiêu khoảng chèn cho một truy vấn không thành công?

**Đáp án:** Có \(n+1\) khoảng: trước khóa đầu, giữa từng cặp khóa liên tiếp và sau khóa cuối.

**Câu 2.** Vì sao cây quyết định cho truy vấn không thành công là cây nhị phân?

**Đáp án:** Truy vấn không bằng bất kỳ khóa nào trong dãy, nên phép so sánh chỉ có thể cho kết quả nhỏ hơn hoặc lớn hơn.

**Câu 3.** Cận dưới số phép so sánh trong trường hợp xấu nhất để tìm vị trí chèn là bao nhiêu?

**Đáp án:** Ít nhất \(\lceil\log_2(n+1)\rceil\), vì cây nhị phân cao \(h\) có nhiều nhất \(2^h\) lá nhưng phải phân biệt \(n+1\) khoảng.

**Câu 4.** Vì sao tìm kiếm chỉ trên các khóa có trong dãy vẫn cần \(\Omega(\log n)\) phép so sánh?

**Đáp án:** Một phép so sánh có một nhánh bằng kết thúc và hai nhánh nhỏ hơn/lớn hơn tiếp tục. Cây cao \(h\) nhận diện tối đa \(2^h-1\) khóa.

**Câu 5.** Cận entropy cho chi phí trung bình trên các khoảng chèn là gì?

**Đáp án:** Nếu khoảng \(i\) có xác suất \(q_i\), thì \(\mathbb{E}[C]\ge-\sum_iq_i\log_2q_i\).

**Câu 6.** Vì sao cận dưới so sánh không nhất thiết là cận thời gian cho danh sách liên kết?

**Đáp án:** Tìm kiếm nhị phân cần truy cập trực tiếp phần tử giữa. Danh sách liên kết phải đi qua các nút để đến vị trí đó, nên chi phí truy cập có thể là \(O(n)\).

**Câu 7.** Tìm kiếm nhị phân có tối ưu trong mô hình so sánh không?

**Đáp án:** Có về bậc tiệm cận trong trường hợp xấu nhất: cận dưới là \(\Omega(\log n)\), còn tìm kiếm nhị phân đạt cận trên \(O(\log n)\), nên độ phức tạp là \(\Theta(\log n)\).

---

Cận so sánh cho tìm kiếm bắt nguồn từ số kết quả khác nhau mà thuật toán phải phân biệt. Với \(n\) khóa phân biệt, có \(n+1\) khoảng chèn; cây quyết định nhị phân cho các truy vấn không thành công vì thế cần chiều cao ít nhất \(\lceil\log_2(n+1)\rceil\). Ngay cả khi chỉ xét truy vấn thành công, cấu trúc ba ngả của phép so sánh vẫn chỉ cho phép nhận diện tối đa \(2^h-1\) khóa trong \(h\) phép so sánh. Tìm kiếm nhị phân đạt \(O(\log n)\), nên tối ưu tiệm cận trong mô hình so sánh. Khi dùng cận này, phải nêu rõ giả định về khóa, đầu ra, truy cập bộ nhớ, chi phí so sánh và việc có hay không có tiền xử lý hoặc phép toán khai thác miền giá trị.
