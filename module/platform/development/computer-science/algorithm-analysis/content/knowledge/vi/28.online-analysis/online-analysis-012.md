# Dòng dữ liệu, số lượt đọc và giới hạn bộ nhớ lưu trạng thái

Trong nhiều hệ thống, dữ liệu đến liên tục và tổng lượng dữ liệu có thể lớn hơn rất nhiều so với RAM. Một dịch vụ có thể nhận hàng triệu sự kiện mỗi phút; nhật ký hệ thống tiếp tục tăng trong khi chương trình đang phân tích; thiết bị cảm biến phát dữ liệu mà không thể tạm dừng để chờ xử lý. Nếu lưu toàn bộ đầu vào rồi mới tính toán, thuật toán có thể dùng quá nhiều bộ nhớ, tạo độ trễ lớn hoặc không thể chạy được.

Mô hình **thuật toán luồng dữ liệu** (streaming algorithm) giả định đầu vào được xử lý theo thứ tự xuất hiện. Thuật toán thường chỉ được đọc một lượt hoặc một số lượt giới hạn, và phải giữ một trạng thái nhỏ trong bộ nhớ. Mục tiêu là trả lời câu hỏi về toàn bộ luồng bằng trạng thái đã nén, thay vì giữ mọi phần tử.

Ba tài nguyên cần phân tích riêng là **số lượt đọc**, **bộ nhớ trạng thái** và **thời gian cập nhật**. Một thuật toán một lượt chưa chắc ít bộ nhớ; thuật toán dùng ít bộ nhớ có thể cần nhiều lượt đọc; và trạng thái nhỏ vẫn có thể làm mỗi lần cập nhật tốn nhiều CPU. Bài học này xây dựng mô hình streaming, phân biệt các kiểu cập nhật, phân tích giới hạn bộ nhớ bằng cận dưới, rồi trình bày các kỹ thuật lấy mẫu và sketch để xử lý luồng lớn.

## 1. Mô hình dòng dữ liệu

Một luồng dữ liệu là chuỗi phần tử:

\[
\sigma=(x_1,x_2,\ldots,x_n),
\]

trong đó \(n\) có thể rất lớn hoặc chưa biết trước khi luồng kết thúc. Mỗi phần tử \(x_t\) được cung cấp tại thời điểm \(t\). Thuật toán xử lý nó rồi chuyển sang phần tử tiếp theo.

Trạng thái nội bộ sau khi xử lý \(t\) phần tử được ký hiệu:

\[
s_t=U(s_{t-1},x_t),
\]

với \(U\) là phép cập nhật trạng thái. Kết quả cuối cùng được tính từ trạng thái:

\[
\widehat{q}=Q(s_n),
\]

trong đó \(q\) là đại lượng cần trả lời và \(\widehat q\) có thể là giá trị chính xác hoặc ước lượng.

Trong mô hình streaming chuẩn:

- Thuật toán không lưu toàn bộ luồng.
- Mỗi phần tử được xử lý khi đến.
- Trạng thái bị giới hạn bởi một ngân sách bộ nhớ \(S\).
- Thuật toán có thể chỉ được đọc luồng một lần hoặc một số lượt cố định.
- Đầu ra có thể được yêu cầu ở cuối luồng hoặc sau mỗi cập nhật.

Điều quan trọng là phải xác định chính xác phần nào của dữ liệu còn có thể được đọc lại. Một tệp có thể tua lại để chạy nhiều lượt; một luồng mạng trực tiếp có thể không thể phát lại nếu không được lưu ở nơi khác.

## 2. Streaming và thuật toán trực tuyến

Hai khái niệm có liên quan:

**Thuật toán trực tuyến (online algorithm)** tập trung vào quyết định phải đưa ra khi dữ liệu đến. Chất lượng quyết định thường được so sánh với phương án ngoại tuyến biết trước tương lai bằng tỷ số cạnh tranh.

**Thuật toán luồng dữ liệu (streaming algorithm)** tập trung vào việc tính toán trên dữ liệu lớn bằng bộ nhớ nhỏ và số lượt đọc giới hạn. Trọng tâm thường là bộ nhớ, số lượt, thời gian cập nhật và sai số của kết quả.

Một hệ thống có thể vừa online vừa streaming. Ví dụ, một bộ điều khiển nhận sự kiện theo thời gian và phải quyết định ngay, đồng thời chỉ giữ một sketch nhỏ để thống kê. Nhưng không phải mọi thuật toán streaming đều đưa ra quyết định không thể hoàn tác; một thuật toán có thể chỉ cập nhật thống kê và trả lời truy vấn sau khi luồng kết thúc.

## 3. Các tài nguyên cần đo

Khi phân tích thuật toán streaming, không nên chỉ ghi một cận thời gian \(O(n)\). Cần tách ít nhất các đại lượng sau:

| Tài nguyên | Ký hiệu thường dùng | Câu hỏi |
|---|---|---|
| Số phần tử | \(n\) | Luồng dài bao nhiêu? |
| Kích thước miền giá trị | \(U\) | Có bao nhiêu khóa hoặc giá trị có thể xuất hiện? |
| Số lượt đọc | \(p\) | Luồng được quét bao nhiêu lần? |
| Bộ nhớ trạng thái | \(S\) bit | Thuật toán giữ bao nhiêu thông tin? |
| Thời gian cập nhật | \(t_u\) | Mỗi phần tử cần bao nhiêu thời gian? |
| Thời gian truy vấn | \(t_q\) | Trả lời một truy vấn mất bao lâu? |
| Sai số | \(\varepsilon\) | Kết quả xấp xỉ lệch tối đa bao nhiêu? |
| Xác suất lỗi | \(\delta\) | Bảo đảm đúng với xác suất nào? |

Một thuật toán dùng \(O(k)\) bộ đếm chưa đủ để kết luận bộ nhớ là \(O(k)\) bit. Mỗi bộ đếm có thể cần \(O(\log n)\) bit và mỗi khóa có thể cần \(O(\log U)\) bit.

## 4. Bộ nhớ phải được tính theo bit

Giả sử luồng gồm các khóa thuộc miền:

\[
\mathcal U=\{0,1,\ldots,U-1\}.
\]

Để lưu một khóa bất kỳ, cần ít nhất:

\[
\lceil\log_2 U\rceil
\]

bit.

Nếu thuật toán giữ \(k\) khóa và một bộ đếm cho mỗi khóa, mỗi bộ đếm có thể đạt đến \(n\), do đó cần \(O(\log(n+1))\) bit. Bộ nhớ tổng quát là:

\[
O\left(k(\log U+\log(n+1))\right)
\]

bit, chưa tính con trỏ, metadata, bộ đệm và cấu trúc dữ liệu phụ.

Trong phân tích thuật toán, đôi khi ta dùng mô hình word-RAM với một từ máy có \(w=\Theta(\log n+\log U)\) bit. Khi đó có thể nói thuật toán dùng \(O(k)\) từ máy. Cần nêu rõ đang đếm bit hay từ máy để tránh đánh giá thiếu bộ nhớ.

### 4.1. Bộ nhớ phụ thuộc độ dài luồng

Nếu \(n\) chưa biết trước, bộ đếm số phần tử vẫn cần tăng số bit khi luồng dài hơn. Bộ đếm không thể biểu diễn số tùy ý bằng một số bit cố định.

Trong thực tế, hệ thống thường:

- Dùng bộ đếm 64 bit và xác định giới hạn vận hành.
- Dùng số nguyên độ dài tùy ý nếu cần chính xác tuyệt đối.
- Bão hòa bộ đếm khi chỉ cần biết nó đã vượt một ngưỡng.
- Chuẩn hóa hoặc chia cửa sổ thời gian để giới hạn quy mô.

Lựa chọn biểu diễn là một phần của mô hình tài nguyên.

## 5. Một lượt đọc và nhiều lượt đọc

### 5.1. Thuật toán một lượt (one-pass)

Thuật toán một lượt chỉ xem mỗi phần tử một lần theo thứ tự luồng. Sau khi xử lý \(x_t\), nó không thể quay lại phần tử trước đó.

Ưu điểm:

- Phù hợp với luồng trực tiếp.
- Độ trễ thấp.
- Không cần lưu bản sao toàn bộ đầu vào.
- Tổng thời gian thường tỷ lệ với \(n\) nhân chi phí cập nhật.

Hạn chế:

- Phải quyết định ngay thông tin nào cần giữ.
- Một số câu hỏi chính xác cần bộ nhớ lớn.
- Không thể sửa trạng thái dựa trên dữ liệu cũ đã bị loại bỏ.

### 5.2. Thuật toán nhiều lượt (multi-pass)

Thuật toán \(p\)-pass được phép quét lại toàn bộ luồng \(p\) lần. Nếu mỗi lượt xử lý \(n\) phần tử và cập nhật mất \(t_u\), thời gian đọc và xử lý thường có dạng:

\[
T=O(pn\,t_u),
\]

ngoài chi phí khởi tạo, truy vấn và I/O vật lý.

Nhiều lượt có thể giảm bộ nhớ vì thuật toán được phép thu thập thông tin theo từng giai đoạn. Ví dụ, lượt đầu tìm một ứng viên; lượt sau xác minh ứng viên bằng cách đếm chính xác.

Nhưng nhiều lượt chỉ khả thi nếu nguồn dữ liệu có thể phát lại. Nếu luồng đến trực tiếp và không được lưu, thuật toán không thể tự yêu cầu phát lại. Việc lưu tạm luồng để đọc nhiều lần cũng tiêu tốn bộ nhớ ngoài và I/O, cần được tính vào hệ thống.

### 5.3. Số lượt là tài nguyên độc lập

Một thuật toán có thể:

- Dùng ít bộ nhớ nhưng cần nhiều lượt.
- Dùng nhiều bộ nhớ để hoàn tất trong một lượt.
- Dùng bộ nhớ và số lượt trung gian.

Vì vậy, phát biểu “thuật toán chạy tuyến tính” chưa mô tả đủ mô hình. Cần ghi cả số lượt và bộ nhớ trạng thái.

## 6. Các mô hình cập nhật luồng

Mô hình cập nhật xác định loại thông tin thuật toán nhận được.

### 6.1. Insertion-only

Mỗi phần tử chỉ được thêm vào. Tần suất của một khóa không giảm:

\[
f_i^{(t)}\ge f_i^{(t-1)}.
\]

Đây là mô hình phù hợp với nhật ký sự kiện, lượt truy cập, đơn hàng mới hoặc số lần xuất hiện từ trong tài liệu.

### 6.2. Strict turnstile

Mỗi cập nhật có dạng \((i,\Delta)\), với \(\Delta\) có thể dương hoặc âm, nhưng tần suất hiện tại luôn không âm:

\[
f_i^{(t)}\ge0.
\]

Ví dụ, một bản ghi có thể được thêm rồi xóa, miễn số lượng đang tồn tại không âm.

### 6.3. General turnstile

Cập nhật cũng có thể âm và vector tần suất trung gian có thể chứa giá trị âm. Mô hình này hữu ích cho chênh lệch, hiệu chỉnh và một số bài toán đại số trên luồng.

Các bảo đảm của sketch trong insertion-only không tự động áp dụng cho strict turnstile hoặc general turnstile. Cần kiểm tra giả định cập nhật của từng thuật toán.

### 6.4. Luồng theo cửa sổ trượt

Trong mô hình cửa sổ trượt (sliding window), chỉ một phần gần nhất của luồng còn có ý nghĩa, chẳng hạn \(W\) sự kiện mới nhất hoặc các sự kiện trong 10 phút gần nhất.

Khi phần tử mới đến, dữ liệu cũ có thể rời khỏi cửa sổ. Đây là bài toán khó hơn insertion-only vì trạng thái phải phản ánh cả việc thêm lẫn việc hết hạn.

## 7. Các loại truy vấn thường gặp

Từ vector tần suất \(f=(f_1,\ldots,f_U)\), hệ thống có thể cần trả lời:

- **Point query:** khóa \(i\) xuất hiện bao nhiêu lần, tức \(f_i\)?
- **Heavy hitters:** khóa nào xuất hiện với tần suất lớn?
- **Distinct count:** có bao nhiêu khóa khác nhau xuất hiện?
- **Frequency moments:** các đại lượng như \(\sum_i f_i^p\).
- **Top-k:** những khóa có tần suất lớn nhất.
- **Membership:** một khóa có xuất hiện hay không?
- **Quantile:** phân vị hoặc trung vị của các giá trị trong luồng.

Không có một cấu trúc trạng thái nhỏ nào trả lời chính xác mọi truy vấn trên mọi luồng. Thuật toán phải tận dụng cấu trúc của câu hỏi và chấp nhận xấp xỉ khi cần.

## 8. Phép tổng hợp chính xác với trạng thái nhỏ

Một số đại lượng có thể tính chính xác trong một lượt với bộ nhớ nhỏ.

### 8.1. Tổng và số lượng

Nếu mỗi giá trị \(x_i\) nằm trong miền số nguyên có giới hạn, ta giữ:

\[
count\leftarrow count+1,\qquad
sum\leftarrow sum+x_i.
\]

Trạng thái chỉ gồm hai số. Nếu \(0\le x_i\le M\), tổng tối đa là \(nM\), nên bộ đếm tổng cần \(O(\log(nM+1))\) bit.

Trung bình được tính ở cuối:

\[
\overline{x}=\frac{sum}{count}.
\]

Không cần lưu toàn bộ các phần tử để tính tổng và trung bình.

### 8.2. Giá trị nhỏ nhất và lớn nhất

Giữ hai giá trị:

\[
min\leftarrow\min(min,x_t),\qquad
max\leftarrow\max(max,x_t).
\]

Mỗi cập nhật mất \(O(1)\) thời gian, bộ nhớ là số bit để lưu hai giá trị. Đây là ví dụ cho thấy một số truy vấn có thể trả lời chính xác với trạng thái rất nhỏ.

### 8.3. Vì sao không thể làm như vậy cho mọi thống kê?

Trung bình có thể được tóm tắt bằng tổng và số lượng. Nhưng để biết chính xác một phần tử bất kỳ xuất hiện bao nhiêu lần, thuật toán có thể phải nhớ thông tin về rất nhiều khóa. Sự khác nhau nằm ở lượng thông tin cần giữ để trả lời truy vấn, không chỉ ở số phép toán.

## 9. Lấy mẫu hồ chứa (Reservoir Sampling)

Giả sử luồng có độ dài chưa biết trước và ta muốn lấy mẫu đều \(k\) phần tử, sao cho mỗi tập con \(k\) phần tử của luồng có xác suất được chọn như nhau.

Reservoir sampling giữ một hồ chứa gồm tối đa \(k\) phần tử.

~~~text
RESERVOIR-SAMPLE(stream, k):
    reservoir = empty array

    for t = 1, 2, ... as items arrive:
        if t <= k:
            append item to reservoir
        else:
            j = random integer from 1 to t
            if j <= k:
                reservoir[j] = item

    return reservoir
~~~

Nếu luồng có ít hơn \(k\) phần tử, hồ chứa giữ tất cả phần tử.

### 9.1. Vì sao mọi tập con có xác suất như nhau?

Ta chứng minh bằng quy nạp rằng sau khi xử lý \(t\ge k\) phần tử, mỗi tập con gồm \(k\) vị trí trong \(t\) vị trí có xác suất:

\[
\frac1{\binom tk}
\]

được giữ trong hồ chứa. Mệnh đề đúng tại \(t=k\), vì hồ chứa chứa đúng \(k\) phần tử đầu tiên.

Giả sử mệnh đề đúng sau \(t\) phần tử và xét một tập con đích \(R\) gồm \(k\) vị trí trong \(t+1\) vị trí.

- Nếu \(t+1\notin R\), hồ chứa trước bước mới phải đúng bằng \(R\), rồi thuật toán phải không chọn thay thế. Xác suất là:

\[
\frac1{\binom tk}\cdot\frac{t+1-k}{t+1}
=\frac1{\binom{t+1}k}.
\]

- Nếu \(t+1\in R\), trước bước mới hồ chứa phải chứa \(k-1\) vị trí cũ thuộc \(R\) và thêm một vị trí \(y\) không thuộc \(R\). Có \(t+1-k\) lựa chọn cho \(y\). Mỗi tập hồ chứa trước đó có xác suất \(1/\binom tk\), và xác suất chọn đúng vị trí của \(y\) để thay bằng phần tử mới là \(1/(t+1)\). Tổng xác suất là:

\[
\frac{t+1-k}{\binom tk(t+1)}
=\frac1{\binom{t+1}k}.
\]

Hai trường hợp đều cho cùng xác suất \(1/\binom{t+1}k\). Quy nạp hoàn tất, nên mọi tập con \(k\) phần tử đều có xác suất như nhau.

### 9.2. Chi phí

Thuật toán lưu \(k\) phần tử:

\[
S=O(k\log U)
\]

bit nếu mỗi phần tử là một khóa thuộc miền \(U\), chưa tính metadata và bộ sinh số ngẫu nhiên.

Mỗi phần tử cần một số phép toán hằng số kỳ vọng và một lần sinh số ngẫu nhiên. Đây là thuật toán một lượt, phù hợp khi muốn lấy mẫu đại diện từ luồng không biết trước độ dài.

### 9.3. Giới hạn

Mẫu đều không bảo đảm chứa mọi phần tử hiếm hoặc mọi sự kiện quan trọng. Nếu mục tiêu là phát hiện bất thường hiếm, có thể cần lấy mẫu có trọng số, lấy mẫu theo tầng hoặc một thuật toán chuyên biệt.

## 10. Heavy hitters và thuật toán Misra–Gries

Heavy hitter là khóa xuất hiện với tần suất lớn so với tổng số phần tử. Ví dụ, một dịch vụ muốn tìm các địa chỉ IP tạo ra tỷ lệ lớn lưu lượng.

Thuật toán Misra–Gries dùng \(k\) bộ đếm để tìm các khóa có tần suất cao mà không lưu bảng đếm cho toàn bộ miền.

~~~text
MISRA-GRIES(stream, k):
    counters = empty map with at most k keys

    for item x in stream:
        if x is in counters:
            counters[x] += 1
        else if counters has fewer than k keys:
            counters[x] = 1
        else:
            for each key y in counters:
                counters[y] -= 1
                if counters[y] == 0:
                    delete counters[y]

    return counters
~~~

Khi có đủ \(k\) khóa khác nhau và khóa mới xuất hiện, thuật toán giảm tất cả bộ đếm đi một. Có thể hình dung bước này loại bỏ một nhóm gồm \(k+1\) phần tử khác nhau: khóa mới và \(k\) khóa đang được theo dõi.

### 10.1. Bảo đảm

Gọi \(f_x\) là tần suất thực của khóa \(x\) và \(\widehat f_x\) là bộ đếm cuối cùng nếu \(x\) còn trong bảng. Với thuật toán Misra–Gries:

\[
0\le f_x-\widehat f_x\le\frac{n}{k+1}
\]

đối với các khóa được giữ; khóa không được giữ cũng có tần suất không vượt quá \(n/(k+1)\).

Do đó, mọi khóa có:

\[
f_x>\frac{n}{k+1}
\]

chắc chắn được giữ trong bảng cuối cùng.

### 10.2. Độ phức tạp

Thuật toán giữ tối đa \(k\) khóa và \(k\) bộ đếm. Bộ nhớ theo bit là:

\[
O(k(\log U+\log(n+1))).
\]

Với cách triển khai đơn giản, khi bảng đầy và gặp khóa mới, thao tác giảm tất cả bộ đếm tốn \(O(k)\). Có thể dùng các cấu trúc dữ liệu thích hợp để tối ưu cập nhật, nhưng cận thời gian cần được phân tích theo cách triển khai cụ thể.

### 10.3. Khi nào cần lượt thứ hai?

Misra–Gries tạo danh sách ứng viên. Nếu cần tần suất chính xác của từng ứng viên, có thể chạy thêm một lượt để đếm lại các khóa trong danh sách.

Nếu luồng chỉ có thể đọc một lần, thuật toán chỉ trả về ước lượng hoặc cận sai số. Nếu nguồn có thể phát lại, hai lượt cho phép kết hợp bộ nhớ nhỏ với kết quả đếm chính xác cho tập ứng viên.

## 11. Count-Min Sketch

Count-Min Sketch là cấu trúc xác suất để ước lượng tần suất của một khóa trong luồng insertion-only.

Với \(0<\varepsilon<1\) là hệ số sai số cộng theo tổng tần suất và \(0<\delta<1\) là xác suất lỗi, ta chọn:

- Độ rộng \(w=\lceil e/\varepsilon\rceil\).
- Độ sâu \(d=\lceil\ln(1/\delta)\rceil\).
- \(d\) hàm băm độc lập hoặc họ hàm băm đáp ứng giả định phân tích.
- Một bảng bộ đếm \(d\times w\), ban đầu bằng 0.

### 11.1. Cập nhật

Khi khóa \(x\) xuất hiện:

~~~text
UPDATE(x):
    for row r = 1 to d:
        j = hash[r](x)
        table[r][j] += 1
~~~

### 11.2. Truy vấn

Ước lượng tần suất của khóa \(x\) bằng giá trị nhỏ nhất trong các hàng:

\[
\widehat f_x=
\min_{r=1,\ldots,d}
table[r][h_r(x)].
\]

Va chạm băm có thể làm bộ đếm lớn hơn tần suất thật, nhưng không làm nhỏ hơn trong mô hình insertion-only. Vì vậy, ước lượng có xu hướng lệch lên.

### 11.3. Bảo đảm sai số

Với xác suất ít nhất \(1-\delta\), một truy vấn cố định thỏa:

\[
f_x\le\widehat f_x
\le f_x+\varepsilon\|f\|_1,
\]

trong đó:

\[
\|f\|_1=\sum_i f_i=n
\]

đối với luồng chỉ có cập nhật tăng đơn vị.

Như vậy, sai số cộng được chặn bởi \(\varepsilon n\) với xác suất ít nhất \(1-\delta\).

### 11.4. Bộ nhớ và thời gian

Bảng có \(wd\) bộ đếm:

\[
O\left(\frac1\varepsilon\log\frac1\delta\right)
\]

ô đếm. Mỗi bộ đếm cần \(O(\log(n+1))\) bit nếu tần suất tối đa là \(n\). Do đó bộ nhớ theo bit là:

\[
O\left(
\frac1\varepsilon
\cdot\log\frac1\delta
\right)\cdot O(\log(n+1))
\]

hay tương đương:

\[
O\left(
\frac1\varepsilon
\cdot\log\frac1\delta
\cdot\log(n+1)
\right).
\]

Mỗi cập nhật và truy vấn cần \(O(d)=O(\log(1/\delta))\) lần băm và truy cập bộ đếm.

### 11.5. Giới hạn

- Bảo đảm cơ bản áp dụng cho cập nhật không âm.
- Ước lượng có thể lớn hơn tần suất thật do va chạm.
- Bảo đảm xác suất cho một truy vấn cố định; nếu thực hiện nhiều truy vấn, cần điều chỉnh \(\delta\) hoặc dùng union bound.
- Sketch không lưu danh sách mọi khóa. Muốn tìm heavy hitters, cần cơ chế sinh ứng viên riêng hoặc kết hợp với cấu trúc khác.

## 12. Ước lượng số phần tử phân biệt

Số phần tử phân biệt (distinct count) là:

\[
F_0=|\{x:f_x>0\}|.
\]

Nếu miền khóa có \(U\) phần tử, cách chính xác đơn giản là dùng bitmap \(U\) bit và đặt bit khi khóa xuất hiện. Bộ nhớ \(O(U)\) bit, bất kể số phần tử thực sự xuất hiện.

Với miền lớn, bitmap có thể quá tốn bộ nhớ. Các thuật toán xác suất như Flajolet–Martin và HyperLogLog dùng một số nhỏ thanh ghi để ước lượng cardinality từ mẫu hình băm.

Trực giác là một giá trị băm ngẫu nhiên có xác suất nhỏ để có nhiều bit 0 liên tiếp ở đầu. Khi quan sát nhiều phần tử, giá trị lớn nhất của số bit 0 liên tiếp cung cấp thông tin về số phần tử phân biệt. HyperLogLog chia miền băm thành nhiều nhóm và kết hợp các ước lượng để giảm phương sai.

Với \(m\) thanh ghi, sai số chuẩn tương đối của HyperLogLog trong mô hình lý tưởng xấp xỉ:

\[
\frac{1.04}{\sqrt m}.
\]

Mỗi thanh ghi chỉ cần lưu số lượng bit 0 liên tiếp ở đầu của một giá trị băm, nên số bit cho một thanh ghi tăng theo \(O(\log\log U)\) nếu miền băm có \(O(\log U)\) bit. Bộ nhớ tổng quát là \(O(m\log\log U)\) bit. Do đó, muốn giảm sai số tương đối khoảng một nửa, cần tăng số thanh ghi lên xấp xỉ bốn lần. Đây là đánh đổi bộ nhớ và độ chính xác điển hình của streaming.

Ước lượng distinct count không phải kết quả chính xác tuyệt đối. Cần ghi rõ sai số tương đối, mức tin cậy, kích thước miền băm và cách xử lý hash collision.

## 13. Cận dưới bộ nhớ: vì sao đếm distinct chính xác cần nhiều trạng thái?

Xét miền khóa có \(U\) phần tử. Ta muốn tính chính xác số khóa phân biệt sau một lượt đọc.

Có \(2^U\) tập con khác nhau của miền. Giả sử hai tập con khác nhau \(S\) và \(T\) dẫn đến cùng một trạng thái bộ nhớ sau khi thuật toán đọc một cách mã hóa luồng của chúng.

Nếu \(|S|\ne|T|\), thuật toán phải trả hai kết quả khác nhau ngay ở cuối tiền tố, mâu thuẫn với việc trạng thái giống nhau.

Nếu \(|S|=|T|\) nhưng \(S\ne T\), chọn phần hậu tố gồm các phần tử trong \(S\setminus T\). Khi nối cùng hậu tố này:

- Với tiền tố \(S\), các phần tử hậu tố đã xuất hiện, nên số distinct không đổi.
- Với tiền tố \(T\), các phần tử hậu tố đều mới đối với \(T\), nên số distinct tăng.

Hai luồng hoàn chỉnh phải có kết quả khác nhau. Nhưng nếu trạng thái sau hai tiền tố giống nhau, thuật toán xác định sẽ xử lý cùng hậu tố thành cùng trạng thái cuối, dẫn đến mâu thuẫn.

Vì vậy, mỗi tập con phải tương ứng với một trạng thái khác nhau. Thuật toán cần ít nhất:

\[
\log_2(2^U)=U
\]

bit trạng thái trong trường hợp xấu nhất.

Đây là cận dưới cho thuật toán xác định một lượt tính distinct count chính xác trên miền tổng quát. Nó giải thích vì sao muốn giảm bộ nhớ đáng kể thường phải chấp nhận xấp xỉ, giới hạn miền đầu vào hoặc thêm giả định.

## 14. Số lượt đọc và bộ nhớ: đánh đổi

Số lượt đọc và bộ nhớ thường có quan hệ đánh đổi. Một lượt đọc buộc thuật toán tóm tắt những gì đã thấy trong trạng thái hiện tại. Nhiều lượt cho phép quay lại dữ liệu để tính thêm thông tin, xác minh ứng viên hoặc chia bài toán thành các giai đoạn.

Ví dụ tìm phần tử xuất hiện quá nửa:

1. Lượt đầu dùng thuật toán Boyer–Moore để tìm một ứng viên đa số bằng một khóa và một bộ đếm.
2. Lượt thứ hai đếm lại ứng viên để xác nhận nó thực sự xuất hiện hơn \(n/2\) lần.

Nếu chỉ có một lượt, thuật toán có thể trả về ứng viên nhưng không thể khẳng định ứng viên tồn tại trong mọi luồng nếu chưa có thêm giả định. Lượt thứ hai cho phép xác minh mà không lưu toàn bộ luồng.

### 14.1. Không phải cứ tăng số lượt là luôn giảm bộ nhớ

Một số bài toán có thể cần nhiều trạng thái ngay cả khi được đọc lại. Số lượt cũng làm tăng I/O và độ trễ. Trade-off phụ thuộc câu hỏi, mô hình truy cập, kích thước miền và yêu cầu sai số.

### 14.2. Lưu luồng để phát lại

Nếu luồng không thể phát lại, hệ thống có thể ghi nó vào đĩa hoặc kho đối tượng. Khi đó, thuật toán nhiều lượt thực chất chuyển chi phí từ RAM sang lưu trữ ngoài:

- Ghi dữ liệu đầu vào.
- Đọc lại nhiều lần.
- Quản lý tính nhất quán và thời hạn lưu trữ.
- Tính chi phí I/O, mã hóa và nén.

Không nên gọi thuật toán là nhiều lượt khả thi trong môi trường trực tiếp nếu chưa xác định cơ chế phát lại.

## 15. Cửa sổ trượt và dữ liệu hết hạn

Trong cửa sổ trượt kích thước \(W\), chỉ \(W\) phần tử mới nhất được tính. Một cách chính xác đơn giản là giữ hàng đợi \(W\) phần tử, thêm phần tử mới và loại phần tử cũ nhất.

Bộ nhớ:

\[
O(W\log U)
\]

bit cho các khóa, cộng metadata. Cách này chính xác nhưng có thể quá tốn khi \(W\) rất lớn.

### 15.1. Cửa sổ theo thời gian

Một cửa sổ có thể được định nghĩa theo thời gian, chẳng hạn 15 phút gần nhất, thay vì đúng \(W\) phần tử. Khi đó cần timestamp và chính sách xử lý sự kiện đến trễ hoặc sai thứ tự.

Hệ thống thường chia thời gian thành các bucket. Mỗi bucket lưu tóm tắt và được loại khi nằm ngoài cửa sổ. Kích thước bucket ảnh hưởng đến sai số ở ranh giới cửa sổ.

### 15.2. Exponential Histograms

Exponential Histogram là một kỹ thuật xấp xỉ số phần tử 1 trong cửa sổ trượt. Thuật toán gom các phần tử thành bucket có kích thước tăng theo lũy thừa hai và giữ ít bucket ở mỗi mức. Với cửa sổ dài \(W\) và sai số tương đối \(\varepsilon\), biến thể chuẩn dùng \(O((1/\varepsilon)\log^2 W)\) bit.

Khi phần tử mới đến, tạo bucket kích thước 1; nếu một mức có quá nhiều bucket, gộp các bucket cũ hơn. Bucket nằm hoàn toàn ngoài cửa sổ bị loại. Bucket cắt qua ranh giới cửa sổ được xử lý bằng quy tắc ước lượng để kiểm soát sai số.

Kỹ thuật này dùng bộ nhớ đa logarit theo kích thước cửa sổ và độ chính xác yêu cầu, thay vì lưu mọi phần tử. Nó minh họa cách thay trạng thái chính xác lớn bằng một tóm tắt có sai số được kiểm soát.

## 16. Sai số và xác suất trong thuật toán streaming

Một thuật toán xấp xỉ cần mô tả rõ loại sai số:

- **Sai số cộng:** \(|\widehat q-q|\le\varepsilon\).
- **Sai số tương đối:** \(|\widehat q-q|\le\varepsilon |q|\).
- **Bảo đảm một phía:** \(\widehat q\ge q\) hoặc \(\widehat q\le q\).
- **Bảo đảm xác suất cao:** bất đẳng thức đúng với xác suất ít nhất \(1-\delta\).

Ví dụ, Count-Min Sketch có bảo đảm một phía cho tần suất không âm:

\[
f_i\le\widehat f_i\le f_i+\varepsilon n
\]

với xác suất ít nhất \(1-\delta\) cho truy vấn cố định.

Không nên ghi “sai số \(\varepsilon\)” mà không nêu đó là sai số cộng hay tương đối, áp dụng cho truy vấn nào và xác suất bao nhiêu.

### 16.1. Nhiều truy vấn

Nếu một sketch được dùng để trả lời \(q\) truy vấn và mỗi truy vấn có xác suất lỗi tối đa \(\delta\), xác suất có ít nhất một truy vấn lỗi có thể được chặn bằng union bound:

\[
\Pr[\text{có lỗi}]\le q\delta.
\]

Muốn xác suất lỗi tổng không vượt \(\Delta\), có thể đặt xác suất lỗi mỗi truy vấn ở mức:

\[
\delta\le\frac{\Delta}{q}.
\]

Điều này có thể làm tăng độ sâu hoặc bộ nhớ của sketch.

### 16.2. Lỗi ngẫu nhiên và lỗi do dữ liệu

Một thuật toán có thể sai vì ngẫu nhiên của hàm băm hoặc vì mô hình dữ liệu không phù hợp. Tăng số lần chạy không khắc phục được giả định sai, chẳng hạn dùng sketch insertion-only cho luồng có cập nhật âm.

## 17. Thời gian cập nhật và tốc độ luồng

Nếu luồng đến với tốc độ \(R\) phần tử mỗi giây và mỗi cập nhật cần \(t_u\) giây CPU, một lõi xử lý tuần tự chỉ đáp ứng ổn định khi:

\[
R\,t_u<1
\]

theo mô hình một lõi và bỏ qua chi phí khác.

Nếu \(R\,t_u\ge1\), hàng đợi có xu hướng tăng. Hệ thống cần tối ưu cập nhật, chia luồng, dùng nhiều lõi hoặc giảm công việc trên mỗi phần tử.

### 17.1. Cập nhật hằng số không đồng nghĩa luôn nhanh

Một thuật toán có \(O(1)\) cập nhật vẫn có thể:

- Thực hiện nhiều phép băm đắt.
- Gây cache miss.
- Cấp phát bộ nhớ.
- Tranh chấp khóa giữa các luồng.
- Ghi trạng thái xuống thiết bị.

Độ phức tạp tiệm cận cần được bổ sung bằng số thao tác thực tế, kích thước trạng thái và đo throughput.

### 17.2. Chia luồng và hợp nhất trạng thái

Để tăng throughput, hệ thống có thể chia luồng thành nhiều phân vùng, mỗi worker duy trì một trạng thái riêng rồi hợp nhất.

Điều này chỉ đúng nếu trạng thái có phép hợp nhất phù hợp. Tổng và bộ đếm có thể cộng trực tiếp; một số sketch có thể hợp nhất khi dùng cùng cấu hình và hàm băm; trạng thái của thuật toán online phụ thuộc thứ tự có thể không hợp nhất đơn giản.

Khi chia luồng, cần xác định:

- Thứ tự sự kiện có được bảo toàn không?
- Các cập nhật có giao nhau giữa phân vùng không?
- Có thể hợp nhất trạng thái mà vẫn giữ bảo đảm sai số không?
- Bộ nhớ tổng có tăng theo số worker không?
- Có cần đồng bộ để tránh đếm trùng?

## 18. Thứ tự dữ liệu, sự kiện đến trễ và watermark

Một luồng có thể đến theo thứ tự khác với thời gian sự kiện. Ví dụ, sự kiện xảy ra lúc 10:00 nhưng chỉ đến hệ thống lúc 10:05 vì mạng chậm.

Ta cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra.
- **Processing time:** thời điểm hệ thống nhận và xử lý sự kiện.

Một cửa sổ theo event time cần xử lý sự kiện đến trễ. Watermark là tín hiệu ước lượng rằng hệ thống đã nhận gần hết sự kiện trước một mốc thời gian.

Nếu thuật toán loại trạng thái quá sớm, sự kiện trễ có thể làm kết quả cửa sổ sai. Nếu chờ quá lâu, bộ nhớ và độ trễ tăng. Đây là một trade-off vận hành bổ sung cho số lượt và bộ nhớ thuật toán.

## 19. Thiết kế trạng thái tóm tắt

Một trạng thái streaming tốt cần trả lời đúng loại truy vấn dự kiến với ngân sách bộ nhớ có giới hạn.

Quy trình thiết kế:

1. Xác định truy vấn cần trả lời: tổng, tần suất, distinct, heavy hitters hay quantile.
2. Xác định mô hình cập nhật: insertion-only, strict turnstile, general turnstile hay sliding window.
3. Xác định số lượt đọc được phép.
4. Xác định miền khóa và độ dài luồng tối đa hoặc chưa biết.
5. Chọn kết quả chính xác hay xấp xỉ.
6. Nếu xấp xỉ, định nghĩa sai số và xác suất lỗi.
7. Tính số bit của khóa, bộ đếm, timestamp và metadata.
8. Phân tích thời gian cập nhật và truy vấn.
9. Kiểm tra khả năng hợp nhất nếu xử lý song song.
10. Xác định cách xử lý reset, sự kiện trễ và lỗi nguồn dữ liệu.

Không nên chọn sketch chỉ vì nó có tên phổ biến. Mỗi cấu trúc có giả định và loại truy vấn riêng.

## 20. So sánh các kỹ thuật

| Kỹ thuật | Số lượt | Bộ nhớ chính | Kết quả |
|---|---:|---|---|
| Tổng, đếm, min/max | 1 | Một số bộ tích lũy | Chính xác |
| Reservoir sampling | 1 | \(O(k)\) phần tử | Mẫu đều |
| Misra–Gries | 1 | \(k\) khóa và bộ đếm | Ứng viên heavy hitters, sai số có cận |
| Count-Min Sketch | 1 | Bảng \(d\times w\) bộ đếm | Tần suất xấp xỉ một phía |
| HyperLogLog | 1 | \(m\) thanh ghi | Distinct count xấp xỉ |
| Bitmap | 1 | \(U\) bit | Distinct count chính xác |
| Boyer–Moore + xác minh | 2 | Một khóa và bộ đếm | Majority chính xác nếu có thể phát lại |
| Hàng đợi cửa sổ | 1 | \(W\) phần tử | Cửa sổ chính xác |

Các cận bộ nhớ cần được chuyển sang bit dựa trên kích thước khóa, bộ đếm và cấu hình thực tế.

## 21. Ví dụ: thống kê lượt truy cập theo khóa

Một dịch vụ nhận sự kiện:

~~~text
(user_id, event_type, timestamp)
~~~

Mục tiêu là tìm các user_id tạo ra ít nhất 1% tổng số sự kiện trong một giờ.

Một cách làm trực tiếp là lưu bộ đếm cho mọi người dùng đã xuất hiện. Nếu có hàng chục triệu người dùng, bảng chính xác có thể vượt ngân sách RAM.

Thiết kế theo streaming:

1. Chọn mô hình cửa sổ một giờ.
2. Dùng Misra–Gries hoặc một cấu trúc heavy-hitter phù hợp để giữ ứng viên.
3. Nếu cần đếm chính xác ứng viên, dùng thêm lượt đọc hoặc một kho dữ liệu có thể truy vấn lại.
4. Nếu cần truy vấn tần suất nhanh cho các khóa đã biết, kết hợp Count-Min Sketch.
5. Ghi timestamp hoặc bucket để loại dữ liệu hết hạn.
6. Tính bộ nhớ theo số khóa ứng viên, số bộ đếm và số bucket.
7. Đo throughput cập nhật ở tốc độ sự kiện cực đại.

Nếu nguồn không thể phát lại, thiết kế phải chấp nhận ước lượng hoặc lưu bản sao dữ liệu ngoài RAM. Không thể vừa đòi hỏi kết quả chính xác cho mọi truy vấn trên miền lớn, vừa giả định bộ nhớ trạng thái hằng số mà không có thêm điều kiện.

## 22. Tràn số và tuổi thọ trạng thái

Một bộ đếm trong luồng dài có thể vượt giới hạn kiểu số nguyên. Cần xác định:

- Số phần tử tối đa trong một phiên.
- Tổng trọng số tối đa nếu cập nhật có trọng số.
- Bộ đếm có thể âm hay không.
- Có reset theo cửa sổ hoặc theo ngày không.
- Có cần phát hiện overflow hay cho phép bão hòa.

Nếu dùng bộ đếm bão hòa, kết quả không còn là tần suất chính xác. Nếu dùng số nguyên có dấu, cập nhật âm có thể làm giá trị xuống dưới 0 trong mô hình không cho phép điều đó. Kiểu dữ liệu phải phù hợp với mô hình cập nhật.

## 23. Đo và kiểm tra thuật toán streaming

Benchmark cần phản ánh tốc độ và cấu trúc luồng:

- Đo throughput phần tử/giây và byte/giây.
- Đo bộ nhớ thực tế, không chỉ số ô trạng thái.
- Đo thời gian cập nhật p50, p95 và p99.
- Thử miền khóa nhỏ và lớn.
- Thử phân phối đều, lệch mạnh và có heavy hitters.
- Thử luồng dài hơn nhiều so với kích thước RAM.
- Thử sự kiện trùng lặp, cập nhật âm và sự kiện đến trễ nếu mô hình cho phép.
- Đo sai số thực nghiệm và đối chiếu với bảo đảm lý thuyết.
- Đo chi phí hợp nhất trạng thái khi chạy nhiều worker.

Với thuật toán ngẫu nhiên, cần ghi seed hoặc cách sinh seed, số lần chạy và phân phối sai số. Một lần chạy may mắn không chứng minh bảo đảm xác suất.

## 24. Các lỗi thường gặp

- **Chỉ đếm số biến mà không đếm bit.** Khóa và bộ đếm có độ dài phụ thuộc \(U\) và \(n\).
- **Gọi thuật toán một lượt là ít bộ nhớ.** Một lượt đọc không tự giới hạn số trạng thái.
- **Giả định luồng có thể phát lại.** Nguồn trực tiếp có thể không hỗ trợ lượt thứ hai.
- **Dùng thuật toán insertion-only cho cập nhật âm.** Bảo đảm có thể mất hiệu lực.
- **Nhầm streaming với online decision.** Một thuật toán tóm tắt luồng không nhất thiết đưa ra quyết định không thể hoàn tác.
- **Bỏ qua sai số và xác suất lỗi.** Kết quả xấp xỉ phải nêu rõ loại sai số và mức tin cậy.
- **Dùng Count-Min để trả lời mọi truy vấn.** Sketch này ước lượng point frequency trong mô hình phù hợp, không tự sinh danh sách mọi khóa.
- **Cho rằng Misra–Gries trả tần suất chính xác.** Bộ đếm là cận dưới và có sai số; có thể cần lượt xác minh.
- **Bỏ qua chi phí cập nhật.** Một lần giảm \(k\) bộ đếm có thể tốn \(O(k)\).
- **Dùng mẫu đều để phát hiện mọi sự kiện hiếm.** Mẫu ngẫu nhiên có thể bỏ sót sự kiện hiếm.
- **Không xử lý dữ liệu hết hạn trong sliding window.** Trạng thái có thể chứa sự kiện đã ra khỏi cửa sổ.
- **Không tính metadata và buffer.** Bộ nhớ thật lớn hơn bảng đếm lý thuyết.
- **Hợp nhất sketch không tương thích.** Cấu hình và hàm băm cần phù hợp.
- **Không xét overflow.** Luồng dài có thể làm bộ đếm tràn.
- **Đo throughput mà bỏ qua latency.** Hệ thống tương tác còn cần giới hạn độ trễ mỗi cập nhật.

## 25. Quy trình phân tích một thuật toán luồng dữ liệu

Khi gặp bài toán streaming, hãy trả lời lần lượt:

1. Luồng gồm những loại phần tử nào và miền giá trị lớn đến đâu?
2. Tổng độ dài \(n\) đã biết hay chưa biết trước?
3. Nguồn có thể phát lại không, và được phép bao nhiêu lượt?
4. Cập nhật chỉ tăng hay có thể giảm và xóa?
5. Câu hỏi cần trả lời là gì?
6. Kết quả phải chính xác hay có thể xấp xỉ?
7. Nếu xấp xỉ, sai số cộng/tương đối và xác suất lỗi là bao nhiêu?
8. Trạng thái cần bao nhiêu bit cho khóa, bộ đếm, timestamp và metadata?
9. Thời gian cập nhật và truy vấn là bao nhiêu?
10. Có thể chia luồng và hợp nhất trạng thái không?
11. Có cửa sổ trượt, sự kiện đến trễ hoặc yêu cầu reset không?
12. Benchmark có bao phủ phân phối và tốc độ luồng thực tế không?

## 26. Bài tập tự kiểm tra

**Câu 1.** Thuật toán streaming khác thuật toán xử lý toàn bộ đầu vào trong RAM ở điểm nào?

**Đáp án:** Streaming xử lý phần tử theo thứ tự đến, giữ trạng thái nhỏ và thường bị giới hạn số lượt đọc.

**Câu 2.** Một khóa thuộc miền \(U\) cần bao nhiêu bit để lưu?

**Đáp án:** \(\lceil\log_2 U\rceil\) bit.

**Câu 3.** Thuật toán \(p\)-pass được phép làm gì?

**Đáp án:** Quét lại toàn bộ luồng tối đa \(p\) lượt, nếu nguồn dữ liệu hỗ trợ phát lại.

**Câu 4.** Reservoir sampling bảo đảm điều gì?

**Đáp án:** Sau khi xử lý \(n\) phần tử, mỗi tập con \(k\) phần tử có xác suất như nhau được giữ trong hồ chứa.

**Câu 5.** Misra–Gries với \(k\) bộ đếm giữ chắc chắn khóa có tần suất lớn hơn ngưỡng nào?

**Đáp án:** \(n/(k+1)\).

**Câu 6.** Count-Min Sketch có xu hướng ước lượng tần suất cao hơn hay thấp hơn giá trị thật trong insertion-only?

**Đáp án:** Cao hơn hoặc bằng, vì va chạm làm tăng bộ đếm.

**Câu 7.** Vì sao đếm distinct chính xác có thể cần \(\Omega(U)\) bit?

**Đáp án:** Có \(2^U\) tập con của miền khóa cần phân biệt; trạng thái phải đủ nhiều để phân biệt các tiền tố có thể dẫn đến kết quả khác nhau.

**Câu 8.** Vì sao thuật toán một lượt tìm ứng viên majority có thể cần lượt thứ hai?

**Đáp án:** Lượt đầu tìm ứng viên, còn lượt thứ hai đếm lại để xác minh ứng viên thực sự xuất hiện hơn \(n/2\) lần.

**Câu 9.** Sliding window khác insertion-only ở điểm nào?

**Đáp án:** Phần tử cũ có thể hết hạn và phải bị loại khỏi thống kê, không chỉ có cập nhật tăng.

**Câu 10.** Vì sao phải báo cáo cả số lượt đọc và bộ nhớ?

**Đáp án:** Chúng là hai tài nguyên độc lập; thuật toán ít bộ nhớ có thể cần nhiều lượt, còn thuật toán một lượt vẫn có thể giữ trạng thái lớn.

---

Thuật toán luồng dữ liệu xử lý đầu vào theo thứ tự đến và thay toàn bộ lịch sử bằng một trạng thái có giới hạn. Phân tích đúng phải tách số lượt đọc, số bit trạng thái, thời gian cập nhật, thời gian truy vấn và sai số. Các phép tổng hợp như tổng, min và max có thể chính xác với bộ nhớ nhỏ; các câu hỏi như tần suất, heavy hitters và distinct count thường cần sketch, lấy mẫu hoặc nhiều lượt. Cận dưới cho distinct count chính xác cho thấy không thể luôn nén mọi thông tin vào bộ nhớ hằng số. Khi thiết kế, cần xác định mô hình cập nhật, khả năng phát lại, cửa sổ thời gian và mức sai số, rồi đo cả throughput, latency lẫn bộ nhớ thực tế.
