# Bucket sort và giả định phân bố dữ liệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô tả ý tưởng bucket sort và các bước phân hoạch, sắp xếp nội bộ, ghép kết quả.
- Xác định điều kiện để thứ tự của các bucket bảo đảm thứ tự toàn cục.
- Ánh xạ giá trị vào bucket trong miền số thực hoặc miền số nguyên.
- Phân tích thời gian theo số phần tử trong từng bucket thay vì chỉ đếm số bucket.
- Giải thích vì sao bucket sort có thời gian kỳ vọng \(O(n)\) dưới giả định phân bố phù hợp.
- Chỉ ra trường hợp xấu nhất khi dữ liệu tập trung vào một bucket.
- Chọn số bucket và thuật toán sắp xếp nội bộ theo đặc điểm dữ liệu.
- Xử lý giá trị biên, dữ liệu trùng, miền hằng, số âm và sai số số thực.
- Đánh giá bộ nhớ, tính ổn định và chi phí thực nghiệm của bucket sort.

## 1. Ý tưởng của bucket sort

Bucket sort là thuật toán sắp xếp phân phối. Thay vì so sánh mọi cặp phần tử trong một cấu trúc duy nhất, thuật toán chia miền giá trị thành các khoảng, đưa mỗi phần tử vào bucket tương ứng, sắp xếp riêng từng bucket rồi nối các bucket theo thứ tự khoảng.

Giả sử đầu vào gồm \(n\) số thực trong miền \([0,1)\). Có thể chia miền này thành \(n\) khoảng bằng nhau:

\[
B_i=\left[\frac{i}{n},\frac{i+1}{n}\right),
\qquad 0\leq i<n.
\]

Một giá trị \(x\) được đưa vào bucket:

\[
index(x)=\lfloor nx\rfloor.
\]

Sau khi phân phối tất cả phần tử:

1. Sắp xếp các phần tử bên trong từng bucket.
2. Ghép bucket 0, rồi bucket 1, tiếp tục đến bucket cuối.
3. Kết quả là dãy đã sắp xếp.

Ý tưởng quan trọng là các bucket đại diện cho những khoảng giá trị có thứ tự. Nếu mọi giá trị trong bucket \(i\) không lớn hơn mọi giá trị trong bucket \(i+1\), việc ghép theo chỉ số bucket sẽ tạo ra thứ tự toàn cục, miễn là mỗi bucket đã được sắp xếp nội bộ.

Bucket sort đặc biệt hữu ích khi dữ liệu có phân bố tương đối đều trên một miền đã biết hoặc có thể ước lượng. Nếu dữ liệu tập trung mạnh ở một vài vùng, một số bucket sẽ chứa rất nhiều phần tử và lợi thế thời gian có thể biến mất.

## 2. Quy trình của thuật toán

Một phiên bản tổng quát có thể mô tả như sau:

~~~text
bucketSort(A, m):
    tạo m bucket rỗng

    for x in A:
        i = bucketIndex(x, m)
        thêm x vào bucket[i]

    for i = 0 .. m - 1:
        sort bucket[i]

    result = mảng rỗng
    for i = 0 .. m - 1:
        nối các phần tử bucket[i] vào result

    return result
~~~

Trong đó:

- \(A\) là dãy đầu vào.
- \(n=|A|\) là số phần tử.
- \(m\) là số bucket.
- Hàm ánh xạ chỉ số bucket đưa mỗi giá trị vào một bucket hợp lệ.
- Hàm sort là thuật toán sắp xếp dùng bên trong mỗi bucket.

Thuật toán gồm bốn nhóm công việc:

| Giai đoạn | Công việc | Chi phí cơ bản |
|---|---|---:|
| Khởi tạo | Tạo \(m\) bucket rỗng | \(O(m)\) |
| Phân phối | Đọc từng phần tử và thêm vào bucket | \(O(n)\) kỳ vọng nếu thao tác thêm phù hợp |
| Sắp xếp nội bộ | Sắp xếp từng bucket có \(n_i\) phần tử | Phụ thuộc thuật toán và kích thước \(n_i\) |
| Ghép kết quả | Duyệt và nối tổng cộng \(n\) phần tử | \(O(n)\) |

Gọi \(n_i\) là số phần tử trong bucket \(i\). Khi mọi phần tử được phân phối đúng một lần:

\[
\sum_{i=0}^{m-1}n_i=n.
\]

Đây là đại lượng trung tâm khi phân tích thời gian. Không phải số bucket quyết định trực tiếp chi phí sắp xếp nội bộ, mà là kích thước của từng bucket.

## 3. Bảo đảm thứ tự toàn cục

Giả sử miền giá trị được chia thành các khoảng không chồng lấn theo thứ tự tăng dần:

\[
B_0 < B_1 < \cdots < B_{m-1}.
\]

Ký hiệu \(B_i < B_j\) có nghĩa mọi giá trị hợp lệ trong \(B_i\) nhỏ hơn hoặc bằng mọi giá trị hợp lệ trong \(B_j\), với \(i<j\).

Nếu:

1. Mỗi phần tử được đưa vào bucket chứa đúng giá trị của nó.
2. Mỗi bucket được sắp xếp tăng dần.
3. Kết quả được ghép theo thứ tự chỉ số bucket.

thì kết quả cuối cùng được sắp xếp tăng dần.

**Lập luận:** lấy hai phần tử bất kỳ \(x,y\) trong kết quả, với \(x\) xuất hiện trước \(y\). Nếu chúng ở cùng bucket, thứ tự được bảo đảm bởi phép sắp xếp nội bộ. Nếu chúng ở hai bucket khác nhau, bucket của \(x\) có chỉ số nhỏ hơn bucket của \(y\), nên theo thứ tự các khoảng, \(x\leq y\). Vì vậy, mọi cặp theo thứ tự xuất hiện đều không giảm.

Điều kiện này cũng cho thấy vì sao ánh xạ bucket phải đơn điệu theo giá trị. Nếu một phần tử lớn hơn bị đưa vào bucket đứng trước phần tử nhỏ hơn, việc ghép bucket có thể tạo kết quả sai dù từng bucket đã được sắp xếp hoàn hảo.

## 4. Ánh xạ giá trị vào bucket

Với dữ liệu số thực trong miền \([L,U)\), \(L<U\), có thể dùng:

\[
index(x)=
\left\lfloor
m\frac{x-L}{U-L}
\right\rfloor.
\]

Giá trị được giả định thỏa:

\[
L\leq x<U.
\]

Khi đó, chỉ số nằm trong khoảng \(0,\ldots,m-1\).

Ví dụ, chia miền \([0,100)\) thành 5 bucket:

| Khoảng | Bucket |
|---|---:|
| \([0,20)\) | 0 |
| \([20,40)\) | 1 |
| \([40,60)\) | 2 |
| \([60,80)\) | 3 |
| \([80,100)\) | 4 |

Giá trị 17 thuộc bucket 0, giá trị 42 thuộc bucket 2 và giá trị 93 thuộc bucket 4.

Nếu miền dữ liệu có cả giá trị \(U\), cần quy ước riêng cho đầu mút phải. Một cách an toàn là ánh xạ \(x=U\) vào bucket cuối cùng, hoặc định nghĩa bucket cuối đóng ở \(U\). Không được để công thức tạo chỉ số \(m\), vì chỉ số hợp lệ cuối cùng là \(m-1\).

### Ví dụ với 10 bucket

Cho các giá trị trong miền \([0,1]\), dùng 10 bucket. Với các giá trị nhỏ hơn 1:

\[
index(x)=\lfloor 10x\rfloor.
\]

Một số ví dụ:

| Giá trị | Chỉ số tính được | Bucket |
|---:|---:|---:|
| 0.03 | 0 | 0 |
| 0.19 | 1 | 1 |
| 0.20 | 2 | 2 |
| 0.57 | 5 | 5 |
| 0.91 | 9 | 9 |
| 1.00 | 10 | 9 sau khi xử lý đầu mút |

Giá trị 1.00 cần được đưa vào bucket cuối thay vì truy cập bucket 10.

## 5. Ví dụ từng bước

Xét dãy gồm 10 giá trị trong miền \([0,1]\):

\[
A=[0.42,0.32,0.23,0.52,0.25,0.47,0.51,0.18,0.36,0.29].
\]

Dùng 10 bucket, với chỉ số \(\lfloor10x\rfloor\).

Sau khi phân phối:

| Bucket | Khoảng | Các phần tử nhận được |
|---:|---|---|
| 0 | \([0.0,0.1)\) | Rỗng |
| 1 | \([0.1,0.2)\) | 0.18 |
| 2 | \([0.2,0.3)\) | 0.23, 0.25, 0.29 |
| 3 | \([0.3,0.4)\) | 0.32, 0.36 |
| 4 | \([0.4,0.5)\) | 0.42, 0.47 |
| 5 | \([0.5,0.6)\) | 0.52, 0.51 |
| 6–9 | Các khoảng còn lại | Rỗng |

Sắp xếp riêng từng bucket:

- Bucket 1: 0.18.
- Bucket 2: 0.23, 0.25, 0.29.
- Bucket 3: 0.32, 0.36.
- Bucket 4: 0.42, 0.47.
- Bucket 5: 0.51, 0.52.

Ghép theo thứ tự bucket, ta được:

\[
[0.18,0.23,0.25,0.29,0.32,0.36,0.42,0.47,0.51,0.52].
\]

Các phần tử trong bucket có thể cần sắp xếp nội bộ, nhưng các bucket đã có thứ tự giá trị nên không cần so sánh chéo giữa mọi cặp bucket.

## 6. Phân tích chi phí theo kích thước bucket

Giả sử sắp xếp bucket \(i\) bằng insertion sort. Với \(n_i\) phần tử, thời gian worst-case của bucket đó là:

\[
O(n_i^2).
\]

Tổng thời gian sắp xếp nội bộ bị chặn bởi:

\[
O\left(\sum_{i=0}^{m-1}n_i^2\right).
\]

Do đó, tổng thời gian của bucket sort với insertion sort là:

\[
T(n,m)=O\left(m+n+\sum_{i=0}^{m-1}n_i^2\right).
\]

Biểu thức này cho thấy:

- Nếu các phần tử được phân bố cân bằng, các \(n_i\) nhỏ và tổng bình phương nhỏ.
- Nếu một bucket chứa phần lớn dữ liệu, số hạng bình phương của bucket đó có thể chi phối.
- Tăng số bucket có thể giảm kích thước trung bình mỗi bucket, nhưng làm tăng chi phí khởi tạo và bộ nhớ.

Một cận đơn giản cho tổng bình phương là:

\[
\sum_i n_i^2\leq
\left(\sum_i n_i\right)^2=n^2.
\]

Vì vậy, insertion sort trong bucket có worst-case \(O(n^2)\), xảy ra khi mọi phần tử tập trung vào một bucket hoặc một vài bucket có kích thước rất lớn.

## 7. Vì sao phân bố đều tạo thời gian kỳ vọng tuyến tính?

Xét mô hình cổ điển:

- Có \(n\) phần tử độc lập.
- Mỗi phần tử phân bố đều trên \([0,1)\).
- Chia miền thành \(m\) khoảng bằng nhau.
- Mỗi bucket được sắp xếp bằng insertion sort.

Xác suất một phần tử rơi vào một bucket cụ thể là \(1/m\). Số phần tử \(n_i\) trong bucket \(i\) có phân bố nhị thức:

\[
n_i\sim Binomial(n,1/m).
\]

Ta có:

\[
E[n_i]=\frac{n}{m}.
\]

Và:

\[
E[n_i^2]
=
Var(n_i)+(E[n_i])^2
=
n\frac1m\left(1-\frac1m\right)
+\frac{n^2}{m^2}.
\]

Cộng qua \(m\) bucket:

\[
E\left[\sum_i n_i^2\right]
=
n\left(1-\frac1m\right)+\frac{n^2}{m}.
\]

Do đó:

\[
E\left[\sum_i n_i^2\right]
=O\left(n+\frac{n^2}{m}\right).
\]

Thời gian kỳ vọng tổng thể là:

\[
E[T(n,m)]
=
O\left(m+n+\frac{n^2}{m}\right).
\]

Nếu chọn \(m=\Theta(n)\), ta được:

\[
E[T(n,n)]=O(n).
\]

Với chi phí phân phối và ghép kết quả cũng tuyến tính, bucket sort có thời gian kỳ vọng \(O(n)\) trong mô hình phân bố đều nêu trên.

Đây là kết quả có điều kiện. Nó không nói bucket sort luôn tuyến tính cho mọi đầu vào. Nếu phân bố không đều, kỳ vọng kích thước bucket và tổng bình phương có thể lớn hơn.

## 8. Ví dụ xác suất với số bucket bằng số phần tử

Khi \(m=n\), mỗi bucket có số phần tử kỳ vọng:

\[
E[n_i]=1.
\]

Tuy nhiên, không có nghĩa mọi bucket chắc chắn chứa đúng một phần tử. Có thể có bucket rỗng, bucket có hai phần tử hoặc nhiều hơn.

Công thức tổng bình phương trở thành:

\[
E\left[\sum_i n_i^2\right]
=
n\left(1-\frac1n\right)+n
=
2n-1.
\]

Do đó, tổng chi phí insertion sort nội bộ có kỳ vọng tuyến tính theo \(n\).

Một cách nhìn khác là đếm số cặp phần tử rơi vào cùng bucket. Với một cặp phần tử độc lập, xác suất chúng rơi vào cùng bucket là \(1/n\). Có \(\binom n2\) cặp, nên số cặp va chạm kỳ vọng là:

\[
\binom n2\frac1n
=\frac{n-1}{2}
=O(n).
\]

Số cặp trong cùng bucket tạo ra một cận trên cho số cặp mà insertion sort có thể phải so sánh hoặc dịch chuyển. Không phải mọi đầu vào đều thực hiện hết số thao tác này, nhưng kỳ vọng của cận trên là tuyến tính. Vì vậy, kỳ vọng tổng công việc nội bộ cũng được chặn bởi \(O(n)\).

## 9. Trường hợp xấu nhất: mọi phần tử vào cùng bucket

Giả sử tất cả \(n\) phần tử có giá trị rất gần nhau và cùng rơi vào một bucket. Khi đó:

\[
n_0=n,\qquad n_1=\cdots=n_{m-1}=0.
\]

Tổng chi phí insertion sort nội bộ là:

\[
\sum_i n_i^2=n^2.
\]

Khi chọn \(m=\Theta(n)\), chi phí khởi tạo là \(O(n)\), nên thời gian worst-case của phiên bản dùng insertion sort là:

\[
T(n)=O(n^2).
\]

Với số bucket \(m\) tùy ý, cận đầy đủ là \(O(m+n^2)\); kết luận \(O(n^2)\) ở đây dùng lựa chọn cổ điển \(m=\Theta(n)\).

Nếu insertion sort được dùng để sắp xếp bucket duy nhất chứa toàn bộ dữ liệu, thuật toán gần như trở thành insertion sort trên cả dãy.

Đây là điểm phải ghi rõ khi báo cáo độ phức tạp:

- Expected \(O(n)\) dưới giả định phân bố đều và \(m=\Theta(n)\).
- Worst-case \(O(n^2)\) khi dùng insertion sort và phân bố dữ liệu có thể dồn vào một bucket.

Nếu cần bảo đảm worst-case tốt hơn, có thể dùng một thuật toán sắp xếp \(O(k\log k)\) cho bucket có \(k\) phần tử. Khi đó:

\[
\sum_i O(n_i\log n_i)
\leq O(n\log n),
\]

vì \(n_i\leq n\) và tổng các \(n_i\) bằng \(n\). Kết quả worst-case sẽ không vượt \(O(n\log n)\), cộng chi phí khởi tạo và phân phối.

## 10. Lựa chọn số bucket

Số bucket \(m\) ảnh hưởng đồng thời đến:

- Chi phí khởi tạo \(O(m)\).
- Kích thước trung bình mỗi bucket.
- Tổng chi phí sắp xếp nội bộ.
- Bộ nhớ dành cho các bucket.
- Độ nhạy với phân bố dữ liệu.

Trong mô hình đều và insertion sort, cận kỳ vọng có dạng:

\[
E[T(n,m)]
=
O\left(m+n+\frac{n^2}{m}\right).
\]

Hai thành phần phụ thuộc \(m\) là \(m\) và \(n^2/m\). Nếu bỏ qua các hằng số và xét \(m\) như biến liên tục, biểu thức này đạt cân bằng khi:

\[
m\approx n.
\]

Vì vậy, lựa chọn \(m=\Theta(n)\) là hợp lý cho mô hình cổ điển.

Tuy nhiên, số bucket bằng số phần tử không phải quy tắc tối ưu cho mọi ứng dụng. Nếu số bucket quá lớn:

- Chi phí khởi tạo và duyệt bucket tăng.
- Nhiều bucket rỗng.
- Bộ nhớ cho cấu trúc bucket có thể đáng kể.

Nếu số bucket quá nhỏ:

- Nhiều phần tử cùng bucket.
- Sắp xếp nội bộ tốn nhiều thời gian.
- Lợi thế phân phối giảm.

Khi miền giá trị hoặc phân bố có thông tin sẵn, có thể chọn số bucket theo mật độ dữ liệu, giới hạn bộ nhớ và thuật toán sắp xếp nội bộ.

## 11. Dữ liệu không phân bố đều

Giả định đều là một điều kiện mạnh. Trong thực tế, dữ liệu có thể:

- Tập trung gần một giá trị trung tâm.
- Có đuôi dài hoặc phân bố lệch.
- Có nhiều giá trị trùng nhau.
- Có một số ngoại lệ rất lớn hoặc rất nhỏ.
- Tập trung trong một khoảng hẹp của miền tổng thể.
- Có các cụm tách biệt và nhiều khoảng trống.

Nếu xác suất một phần tử rơi vào bucket \(i\) là \(p_i\), với:

\[
\sum_i p_i=1,
\]

thì số phần tử bucket có kỳ vọng:

\[
E[n_i]=np_i.
\]

Với các phần tử được phân phối độc lập:

\[
E[n_i^2]=np_i(1-p_i)+n^2p_i^2.
\]

Cộng qua các bucket:

\[
E\left[\sum_i n_i^2\right]
=
n+n(n-1)\sum_i p_i^2.
\]

Vì vậy, với insertion sort, thành phần chi phí nội bộ phụ thuộc vào:

\[
\sum_i p_i^2.
\]

Nếu \(p_i=1/m\) cho mọi bucket, tổng bình phương xác suất là \(1/m\), cho kết quả tốt của mô hình đều. Nếu xác suất tập trung vào một vài bucket, \(\sum_i p_i^2\) tăng và chi phí kỳ vọng tăng theo.

Đại lượng \(\sum_i p_i^2\) phản ánh mức tập trung của phân bố. Nó giúp giải thích tại sao cùng số phần tử và số bucket nhưng hai tập dữ liệu khác nhau có thể tạo thời gian rất khác nhau.

## 12. Ví dụ phân bố lệch

Giả sử có 1000 phần tử và 100 bucket.

**Trường hợp gần đều:** mỗi bucket có khoảng 10 phần tử. Tổng bình phương kích thước bucket xấp xỉ:

\[
100\cdot10^2=10\,000.
\]

**Trường hợp lệch:** một bucket chứa 700 phần tử, 3 bucket chứa 4 phần tử mỗi bucket và 96 bucket chứa 3 phần tử mỗi bucket. Tổng cộng vẫn là 1000 phần tử. Tổng bình phương là:

\[
700^2+3\cdot4^2+96\cdot3^2
=490\,000+48+864
=490\,912.
\]

Cùng 1000 phần tử và 100 bucket, nhưng tổng bình phương kích thước bucket ở trường hợp lệch lớn hơn nhiều. Với insertion sort, điều đó tạo ra nhiều so sánh và dịch chuyển hơn đáng kể.

Ví dụ này không nhằm dự đoán thời gian chính xác của một máy cụ thể. Nó cho thấy cấu trúc phân bố ảnh hưởng trực tiếp đến số công việc mà bước sắp xếp nội bộ phải làm.

## 13. Ước lượng miền giá trị bằng min và max

Khi miền giá trị không được biết trước, có thể quét đầu vào để tìm:

\[
L=\min(A),\qquad U=\max(A).
\]

Bước này tốn \(O(n)\). Sau đó ánh xạ các giá trị vào \(m\) bucket theo miền \([L,U]\).

Nếu \(L=U\), tất cả phần tử bằng nhau và kết quả đã được sắp xếp; không được chia cho \(U-L=0\). Có thể trả về dãy hoặc sao chép đầu vào tùy hợp đồng của thuật toán.

Với \(L<U\), ánh xạ thường dùng:

\[
index(x)=
\left\lfloor
m\frac{x-L}{U-L}
\right\rfloor.
\]

Cần xử lý riêng \(x=U\) để đưa vào bucket cuối.

Nếu dữ liệu có thể chứa giá trị ngoài miền dự kiến, phải chọn chính sách:

- Quét min/max trước để bao phủ toàn bộ dữ liệu.
- Từ chối dữ liệu không thuộc miền đã cam kết.
- Mở rộng miền và tính lại bucket.
- Đặt ngoại lệ vào vùng xử lý riêng rồi ghép đúng thứ tự.

Không được âm thầm kẹp mọi giá trị ngoài miền vào bucket đầu hoặc cuối nếu điều đó làm mất thứ tự hoặc thay đổi ngữ nghĩa.

## 14. Dữ liệu số nguyên và bucket theo khoảng giá trị

Với số nguyên trong miền \([L,U]\), có thể chia miền thành các khoảng nguyên. Nếu miền nhỏ, một bucket có thể tương ứng với một giá trị hoặc một nhóm giá trị.

Ví dụ, với các số nguyên từ 0 đến 999 và 10 bucket:

- Bucket 0 chứa 0 đến 99.
- Bucket 1 chứa 100 đến 199.
- ...
- Bucket 9 chứa 900 đến 999.

Có thể tính:

\[
index(x)=\left\lfloor\frac{x-L}{w}\right\rfloor,
\]

trong đó \(w\) là độ rộng khoảng, sau đó xử lý riêng giá trị biên và bảo đảm chỉ số nằm trong miền hợp lệ.

Nếu miền số nguyên nhỏ và số bucket bằng số giá trị có thể có, thuật toán có thể gần với counting sort hơn: mỗi bucket lưu số lần xuất hiện hoặc danh sách phần tử cùng khóa. Khi miền rất rộng, việc tạo bucket cho mọi giá trị có thể tiêu tốn bộ nhớ không hợp lý.

Bucket sort và counting sort có quan hệ gần nhau nhưng khác cách dùng:

- Counting sort thường đếm tần suất theo khóa nguyên trong miền nhỏ.
- Bucket sort phân phối giá trị vào các khoảng rồi sắp xếp nội bộ từng khoảng.

## 15. Giá trị trùng nhau và tính ổn định

Nhiều phần tử có thể có cùng giá trị hoặc cùng khóa sắp xếp. Bucket sort phải giữ tất cả phần tử, không được ghi đè phần tử trước chỉ vì chúng ánh xạ vào cùng bucket.

Nếu đầu vào là bản ghi có khóa, cần xác định thuật toán có phải giữ thứ tự tương đối của các bản ghi có khóa bằng nhau hay không.

Bucket sort có thể ổn định nếu:

1. Phân phối phần tử vào từng bucket theo thứ tự xuất hiện trong đầu vào.
2. Thuật toán sắp xếp nội bộ của từng bucket là ổn định.
3. Ghép bucket theo thứ tự chỉ số mà không đảo thứ tự phần tử.

Nếu sắp xếp nội bộ không ổn định, thứ tự tương đối của các phần tử bằng khóa trong cùng bucket có thể thay đổi. Nếu hai phần tử có khóa bằng nhau nhưng nằm ở các bucket khác nhau do ánh xạ không nhất quán, đó thường là lỗi thiết kế của hàm ánh xạ.

Với bản ghi, có thể dùng khóa phụ hoặc giữ chỉ số ban đầu nếu cần ổn định mà thuật toán nội bộ không bảo đảm điều đó.

## 16. Chọn thuật toán sắp xếp nội bộ

Bucket sort không bắt buộc dùng insertion sort. Lựa chọn phụ thuộc kích thước và phân bố bucket.

| Thuật toán nội bộ | Chi phí trên bucket \(i\) | Đặc điểm |
|---|---:|---|
| Insertion sort | \(O(n_i^2)\) worst-case | Đơn giản, hiệu quả với bucket nhỏ hoặc gần có thứ tự |
| Merge sort | \(O(n_i\log n_i)\) | Ổn định nếu cài đặt ổn định, cần bộ nhớ phụ |
| Heap sort | \(O(n_i\log n_i)\) | Có cận worst-case tốt, thường tại chỗ |
| Introsort hoặc sort thư viện có bảo đảm phù hợp | Thường \(O(n_i\log n_i)\) worst-case theo hợp đồng cụ thể | Thực dụng, cần đọc tài liệu API |

Nếu dùng thuật toán có cận \(O(k\log k)\) cho bucket kích thước \(k\), tổng chi phí nội bộ không vượt:

\[
\sum_i O(n_i\log n_i)
\leq O(n\log n).
\]

Điều này cung cấp cận worst-case tốt hơn insertion sort, nhưng có thể làm tăng hằng số hoặc chi phí bộ nhớ. Với bucket nhỏ, insertion sort thường có lợi vì ít overhead và tận dụng dữ liệu gần có thứ tự.

Một thiết kế thực tế có thể dùng insertion sort cho bucket dưới một ngưỡng và thuật toán \(O(k\log k)\) cho bucket lớn. Khi đó, bucket bất thường không làm thuật toán rơi vào hành vi bậc hai kéo dài.

## 17. Bộ nhớ của bucket sort

Nếu dùng \(m\) bucket và lưu tổng cộng \(n\) phần tử, bộ nhớ phụ thường là:

\[
O(n+m).
\]

Trong đó:

- \(O(n)\) để lưu các phần tử đã phân phối.
- \(O(m)\) để lưu cấu trúc bucket, con trỏ hoặc metadata.
- Có thể cần thêm vùng phụ cho thuật toán sắp xếp nội bộ.
- Có thể cần \(O(n)\) cho mảng kết quả nếu không ghi trực tiếp về đầu ra.

Nếu mỗi bucket là một danh sách động, mỗi danh sách có capacity riêng và có thể phát sinh phần dung lượng chưa sử dụng. Tổng capacity có thể lớn hơn \(n\), nhưng với chính sách tăng trưởng hợp lý vẫn thường được chặn bởi một hệ số hằng số của số phần tử đã lưu, cộng overhead \(m\).

Nếu \(m\) rất lớn so với \(n\), chi phí khởi tạo bucket và metadata có thể chi phối. Vì vậy, không nên chọn số bucket tùy ý lớn mà không tính bộ nhớ.

## 18. Bucket sort so với counting sort và radix sort

Ba thuật toán đều khai thác miền khóa hoặc chữ số, nhưng có mô hình khác nhau.

| Thuật toán | Cách tổ chức | Điều kiện thường gặp | Độ phức tạp điển hình |
|---|---|---|---|
| Bucket sort | Chia miền thành khoảng, sắp xếp từng bucket | Phân bố dữ liệu phù hợp | Kỳ vọng \(O(n)\) trong mô hình đều với \(m=\Theta(n)\) và insertion sort |
| Counting sort | Đếm số lần xuất hiện từng khóa | Miền khóa nguyên nhỏ \(K\) | \(O(n+K)\) |
| Radix sort | Sắp xếp lần lượt theo từng chữ số | Khóa có biểu diễn hữu hạn và phép phân phối ổn định | \(O(d(n+K))\) với \(d\) chữ số và \(K\) giá trị mỗi chữ số |

Bucket sort phù hợp khi khoảng giá trị và phân bố cho phép chia tương đối cân bằng. Counting sort phù hợp khi miền khóa nhỏ và có thể đếm trực tiếp. Radix sort phù hợp khi khóa có số chữ số hữu hạn và có thể xử lý theo từng vị trí.

Không nên chọn bucket sort chỉ vì dữ liệu là số. Cần xem miền khóa, phân bố và chi phí bộ nhớ.

## 19. Sai số số thực và xử lý biên

Công thức ánh xạ bucket thường dùng phép chia và nhân trên số thực. Sai số làm tròn có thể khiến giá trị gần ranh giới được ánh xạ sang bucket kề bên.

Để cài đặt an toàn:

- Quy định rõ miền đầu vào, chẳng hạn \([L,U]\) hoặc \([L,U)\).
- Xử lý \(x=U\) riêng nếu miền đóng ở đầu mút phải.
- Kiểm tra chỉ số sau khi tính để bảo đảm \(0\leq index<m\).
- Không dùng epsilon tùy tiện để thay đổi thứ tự của dữ liệu.
- Dùng phép tính đủ chính xác hoặc cách ánh xạ nguyên khi miền cho phép.
- Xác định cách xử lý NaN và vô cực nếu kiểu số thực có thể chứa chúng.

NaN không tuân theo thứ tự số thông thường: các phép so sánh như \(x<NaN\) và \(x>NaN\) đều không đúng theo quy tắc IEEE 754. Cần từ chối, gom riêng hoặc định nghĩa thứ tự tổng phù hợp trước khi phân phối.

Nếu dùng phép tính \(m(x-L)/(U-L)\), cần lưu ý tràn số hoặc mất độ chính xác khi \(U-L\) rất lớn hoặc rất nhỏ. Trong trường hợp số nguyên, có thể dùng phép toán rộng hơn để tránh tràn khi nhân trước khi chia.

## 20. Dữ liệu âm và miền tùy ý

Bucket sort không chỉ dành cho số trong \([0,1)\). Với miền \([L,U)\), công thức chuẩn hóa đưa giá trị về khoảng tỷ lệ:

\[
z=\frac{x-L}{U-L}.
\]

Sau đó:

\[
index(x)=\lfloor mz\rfloor.
\]

Nếu \(L\) âm, công thức vẫn hoạt động khi \(U>L\), vì phép trừ \(x-L\) tạo độ lệch không âm cho mọi \(x\) hợp lệ.

Ví dụ, miền \([-50,50)\) với 10 bucket có độ rộng 10:

| Bucket | Khoảng giá trị |
|---:|---|
| 0 | \([-50,-40)\) |
| 1 | \([-40,-30)\) |
| 2 | \([-30,-20)\) |
| 3 | \([-20,-10)\) |
| 4 | \([-10,0)\) |
| 5 | \([0,10)\) |
| 6 | \([10,20)\) |
| 7 | \([20,30)\) |
| 8 | \([30,40)\) |
| 9 | \([40,50)\) |

Các khoảng có thứ tự tăng dần, nên ghép theo chỉ số bucket vẫn bảo đảm thứ tự toàn cục.

## 21. Bucket sort với dữ liệu không biết trước phân bố

Nếu phân bố không rõ, không nên tuyên bố trước rằng bucket sort sẽ chạy kỳ vọng tuyến tính. Có thể dùng một số biện pháp:

- Quét dữ liệu để ước lượng miền min/max.
- Lấy mẫu để ước lượng mật độ và chọn ranh giới bucket.
- Dùng các khoảng có độ rộng khác nhau để cân bằng số phần tử dự kiến.
- Theo dõi kích thước bucket khi phân phối.
- Nếu bucket vượt ngưỡng, dùng thuật toán sắp xếp worst-case \(O(k\log k)\) cho bucket đó.
- Chọn fallback cho trường hợp phân bố lệch mạnh.

Lấy mẫu và ước lượng phân bố cũng có chi phí. Nếu thuật toán cần đọc lại toàn bộ dữ liệu hoặc sắp xếp mẫu, phải tính các bước đó vào tổng thời gian. Một phương pháp thích nghi có thể cải thiện hiệu năng thực tế nhưng cần mô tả rõ điều kiện bảo đảm.

## 22. Phân tích độ phức tạp tổng quát

Gọi:

- \(n\): số phần tử.
- \(m\): số bucket.
- \(n_i\): số phần tử trong bucket \(i\).
- \(S(k)\): thời gian sắp xếp một bucket có \(k\) phần tử.

Thời gian tổng quát có dạng:

\[
T(n,m)=O\left(m+n+\sum_{i=0}^{m-1}S(n_i)\right).
\]

Nếu dùng insertion sort:

\[
T(n,m)=O\left(m+n+\sum_i n_i^2\right).
\]

Nếu dùng thuật toán sắp xếp \(O(k\log k)\):

\[
T(n,m)=O\left(m+n+\sum_i n_i\log n_i\right)
=O(m+n+n\log n).
\]

Với \(m=O(n)\), cận worst-case của cách dùng sort nội bộ \(O(k\log k)\) là \(O(n\log n)\). Với insertion sort và phân bố đều độc lập, thời gian kỳ vọng là \(O(n)\), nhưng worst-case vẫn \(O(n^2)\).

Cần nêu rõ cận nào đang được sử dụng. Không nên ghi một dòng “bucket sort là \(O(n)\)” mà bỏ qua giả định phân bố và thuật toán sắp xếp nội bộ.

## 23. Chứng minh cận worst-case khi dùng sort nội bộ \(O(k\log k)\)

Giả sử mỗi bucket được sắp xếp bằng thuật toán có worst-case \(O(k\log k)\). Tổng chi phí nội bộ là:

\[
\sum_i O(n_i\log n_i).
\]

Vì \(n_i\leq n\), ta có:

\[
\log n_i\leq\log n
\]

với bucket không rỗng. Do đó:

\[
\begin{aligned}
\sum_i n_i\log n_i
&\leq \sum_i n_i\log n\\
&=\log n\sum_i n_i\\
&=n\log n.
\end{aligned}
\]

Suy ra tổng chi phí nội bộ là \(O(n\log n)\). Cộng khởi tạo \(O(m)\), phân phối \(O(n)\) và ghép \(O(n)\), nếu \(m=O(n\log n)\) thì tổng vẫn \(O(n\log n)\). Đặc biệt, lựa chọn \(m=\Theta(n)\) cho cận \(O(n\log n)\).

Cận này không phụ thuộc giả định phân bố đều, miễn phép ánh xạ, phân phối và thuật toán nội bộ có các chi phí đã nêu.

## 24. So sánh các kịch bản phân bố

| Kịch bản | Đặc điểm bucket | Insertion sort nội bộ |
|---|---|---:|
| Đều, độc lập | Kích thước bucket thường nhỏ | \(O(n)\) kỳ vọng khi \(m=\Theta(n)\) |
| Gần đều | Một số bucket lệch nhẹ | Thường gần tuyến tính, phụ thuộc \(\sum n_i^2\) |
| Tập trung vào một vùng | Một vài bucket lớn | Có thể tiến gần \(O(n^2)\) |
| Mọi phần tử cùng bucket | Một bucket có \(n\) phần tử | \(O(n^2)\) |
| Dữ liệu đã có thứ tự nhưng ánh xạ không cân bằng | Kích thước bucket phụ thuộc ranh giới | Không tự động tuyến tính |
| Phân bố có thể ước lượng và ranh giới thích nghi | Số phần tử mỗi bucket gần cân bằng hơn | Có thể giảm chi phí nội bộ, nhưng phải tính chi phí ước lượng |

Đầu vào đã sắp xếp không tự động làm bucket sort nhanh hoặc chậm. Điều quyết định là cách các giá trị rơi vào bucket và hiệu năng của thuật toán sắp xếp nội bộ.

## 25. Quy trình thiết kế và đánh giá bucket sort

Khi cân nhắc bucket sort, hãy thực hiện:

1. **Xác định miền khóa:** miền số thực, số nguyên, khoảng đóng hay khoảng mở.
2. **Xác định phân bố:** đều, gần đều, lệch, nhiều cụm hay chưa biết.
3. **Chọn số bucket:** cân bằng chi phí khởi tạo, kích thước bucket và bộ nhớ.
4. **Thiết kế ánh xạ:** bảo đảm đơn điệu và xử lý đúng các đầu mút.
5. **Chọn thuật toán nội bộ:** insertion sort cho bucket nhỏ; thuật toán \(O(k\log k)\) khi cần cận worst-case tốt.
6. **Đếm kích thước bucket:** dùng \(n_i\) và kiểm tra tổng \(\sum_i n_i=n\).
7. **Phân tích thời gian:** tách phân phối, sắp xếp nội bộ và ghép kết quả.
8. **Nêu loại cận:** worst-case, expected hay amortized; bucket sort cổ điển chủ yếu dùng lập luận kỳ vọng theo phân bố.
9. **Tính bộ nhớ:** \(O(n+m)\), cộng vùng phụ của thuật toán nội bộ.
10. **Xử lý giá trị ngoại lệ:** min/max, miền hằng, NaN, vô cực, số trùng và tràn số.
11. **Đo thực nghiệm:** thử phân bố đều, lệch, cụm, trùng nhiều và trường hợp tất cả cùng một bucket.
12. **So sánh với phương án khác:** comparison sort, counting sort hoặc radix sort theo miền dữ liệu.

## 26. Những lỗi thường gặp

- **Khẳng định bucket sort luôn \(O(n)\).** Cận kỳ vọng tuyến tính phụ thuộc phân bố và số bucket.
- **Chỉ đếm số bucket.** Phải tính chi phí sắp xếp theo từng \(n_i\).
- **Bỏ qua trường hợp một bucket chứa mọi phần tử.** Với insertion sort, đây là \(O(n^2)\).
- **Ánh xạ giá trị cực đại thành chỉ số \(m\).** Bucket cuối hợp lệ là \(m-1\).
- **Không xử lý miền \(L=U\).** Công thức chuẩn hóa sẽ chia cho 0.
- **Dùng ranh giới bucket không đơn điệu.** Ghép bucket có thể tạo kết quả sai.
- **Không xử lý số âm hoặc giá trị ngoài miền.** Cần chuẩn hóa hoặc xác định chính sách rõ ràng.
- **Bỏ qua sai số số thực.** Giá trị gần ranh giới có thể bị phân loại không như dự kiến.
- **Để phần tử trùng ghi đè nhau.** Mỗi phần tử đầu vào phải được bảo toàn.
- **Không nêu thuật toán sắp xếp nội bộ.** Cận tổng phụ thuộc trực tiếp vào lựa chọn này.
- **Quên chi phí khởi tạo \(m\) bucket.** Khi \(m\) lớn, \(O(m)\) có thể đáng kể.
- **Nhầm bucket sort với counting sort.** Một thuật toán sắp xếp các phần tử trong khoảng, thuật toán kia đếm tần suất khóa.
- **Suy ra bảo đảm từ một benchmark.** Một phân bố thử nghiệm không đại diện cho mọi đầu vào.

## 27. Tự kiểm tra

### Câu 1

Bucket sort gồm những giai đoạn chính nào?

**Đáp án:** Khởi tạo bucket, phân phối từng phần tử vào bucket, sắp xếp nội bộ từng bucket và ghép các bucket theo thứ tự.

### Câu 2

Vì sao ghép bucket theo chỉ số có thể tạo dãy đã sắp xếp?

**Đáp án:** Các bucket đại diện cho các khoảng giá trị có thứ tự và không chồng lấn. Mọi phần tử ở bucket trước không lớn hơn phần tử ở bucket sau; từng bucket đã được sắp xếp nội bộ.

### Câu 3

Với \(m=n\) bucket và \(n\) phần tử độc lập phân bố đều, vì sao insertion sort nội bộ có thời gian kỳ vọng \(O(n)\)?

**Đáp án:** Ta có \(E[\sum_i n_i^2]=2n-1=O(n)\). Tổng chi phí insertion sort bị chặn theo tổng bình phương kích thước bucket, nên thành phần nội bộ có kỳ vọng tuyến tính. Phân phối và ghép cũng tốn \(O(n)\).

### Câu 4

Nếu tất cả phần tử rơi vào cùng một bucket và dùng insertion sort, thời gian worst-case là bao nhiêu?

**Đáp án:** Bucket đó chứa \(n\) phần tử, insertion sort cần \(O(n^2)\) trong trường hợp xấu nhất. Các bucket khác rỗng.

### Câu 5

Làm thế nào để cải thiện cận worst-case khi dữ liệu có thể phân bố lệch?

**Đáp án:** Dùng một thuật toán sắp xếp nội bộ có worst-case \(O(k\log k)\) cho bucket kích thước \(k\), hoặc chuyển bucket vượt ngưỡng sang thuật toán fallback phù hợp. Khi đó tổng chi phí nội bộ được chặn bởi \(O(n\log n)\), không phụ thuộc giả định phân bố đều.

## Kết luận

Bucket sort phân phối phần tử vào các khoảng giá trị có thứ tự, sắp xếp riêng từng bucket rồi ghép kết quả. Với \(m=\Theta(n)\), dữ liệu độc lập phân bố đều và insertion sort trong từng bucket, tổng chi phí kỳ vọng là \(O(n)\), vì kỳ vọng tổng bình phương kích thước bucket là tuyến tính. Nếu dữ liệu tập trung vào một bucket, worst-case của cách cài đặt này là \(O(n^2)\). Dùng thuật toán nội bộ có cận \(O(k\log k)\) giúp giới hạn worst-case tổng thể ở \(O(n\log n)\). Khi đánh giá bucket sort, cần nêu rõ miền giá trị, ánh xạ, số bucket, phân bố dữ liệu, thuật toán nội bộ, cách xử lý biên và bộ nhớ phụ; kết quả tuyến tính luôn gắn với những giả định cụ thể.
