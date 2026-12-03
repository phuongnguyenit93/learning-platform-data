# Vì sao thuật toán không dựa trên so sánh có thể vượt cận của mô hình so sánh

Với bài toán sắp xếp \(n\) phần tử phân biệt, mọi thuật toán chỉ dựa vào phép so sánh giữa các khóa đều cần ít nhất \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất. Tuy nhiên, counting sort, radix sort và bucket sort có thể đạt thời gian tuyến tính hoặc gần tuyến tính trong những điều kiện thích hợp.

Điều này không mâu thuẫn với cận dưới. Cận \(\Omega(n\log n)\) áp dụng cho **mô hình sắp xếp dựa trên so sánh**. Các thuật toán không dựa trên so sánh khai thác thêm thông tin về cách biểu diễn khóa, miền giá trị hữu hạn hoặc phân bố dữ liệu. Chúng dùng phép đếm, truy cập mảng theo giá trị khóa, hoặc xử lý từng chữ số thay cho việc chỉ hỏi khóa nào nhỏ hơn khóa nào.

## 1. Cận dưới của mô hình so sánh

Trong mô hình so sánh, thuật toán chỉ được tìm hiểu thứ tự giữa các khóa thông qua các phép so sánh như:

\[
x_i<x_j,\qquad x_i=x_j,\qquad x_i>x_j.
\]

Thuật toán không được dùng trực tiếp giá trị số của khóa để chọn một ô trong mảng đếm, không tách khóa thành chữ số và không dựa vào một miền giá trị đã biết.

### Cây quyết định

Có thể mô tả quá trình sắp xếp bằng một cây quyết định (*decision tree*):

- Mỗi nút trong biểu diễn một phép so sánh.
- Mỗi cạnh biểu diễn kết quả của phép so sánh.
- Mỗi lá biểu diễn một thứ tự đầu ra mà thuật toán có thể xác định.

Với \(n\) phần tử phân biệt, có \(n!\) hoán vị đầu vào khác nhau. Một thuật toán sắp xếp đúng phải phân biệt được tất cả các thứ tự đó, vì mỗi hoán vị có thể yêu cầu một thứ tự đầu ra khác nhau. Do đó, cây quyết định cần ít nhất \(n!\) lá.

Nếu mỗi phép so sánh có hai kết quả có thể xảy ra trên các khóa phân biệt, cây nhị phân có chiều cao \(h\) nhiều nhất \(2^h\) lá. Vì vậy:

\[
2^h\ge n!
\quad\Rightarrow\quad
h\ge\log_2(n!).
\]

Theo xấp xỉ Stirling:

\[
\log_2(n!)=\Theta(n\log n).
\]

Nếu mô hình cho phép ba kết quả nhỏ hơn, bằng và lớn hơn, số nhánh mỗi nút tối đa là 3; ta vẫn có:

\[
3^h\ge n!
\quad\Rightarrow\quad
h\ge\log_3(n!)=\Omega(n\log n).
\]

Do đó, mọi thuật toán sắp xếp dựa trên so sánh đều có cận dưới trường hợp xấu nhất:

\[
\boxed{\Omega(n\log n)\text{ phép so sánh}.}
\]

Đây là cận dưới cho số phép so sánh trong mô hình đã nêu, không phải cận dưới phổ quát cho mọi thuật toán sắp xếp trên mọi kiểu dữ liệu.

## 2. Vì sao thuật toán không dựa trên so sánh có thể nhanh hơn?

Các thuật toán không dựa trên so sánh sử dụng thông tin mà mô hình cây quyết định không cho phép khai thác. Ví dụ:

- Nếu khóa là số nguyên trong đoạn nhỏ \([0,K-1]\), ta có thể dùng chính giá trị khóa làm chỉ số của mảng đếm.
- Nếu khóa có biểu diễn gồm \(d\) chữ số, ta có thể sắp xếp theo từng chữ số bằng một thuật toán ổn định.
- Nếu khóa phân bố gần đều trên một miền, ta có thể phân chúng vào các bucket theo khoảng giá trị rồi sắp xếp từng bucket.

Những thao tác này không hỏi từng cặp khóa xem khóa nào nhỏ hơn. Chúng dùng miền giá trị hoặc cấu trúc biểu diễn để xác định vị trí. Đổi lại, chúng cần giả thiết cụ thể về kiểu khóa, miền giá trị, số chữ số hoặc phân bố dữ liệu.

## 3. Counting Sort: đếm theo giá trị khóa

Counting sort phù hợp khi khóa là số nguyên trong một miền có kích thước không quá lớn. Giả sử mọi khóa nằm trong:

\[
[0,K-1].
\]

Thuật toán tạo mảng đếm \(C\) có \(K\) phần tử. \(C[v]\) lưu số lần giá trị \(v\) xuất hiện trong đầu vào.

### Các bước

1. Khởi tạo \(K\) bộ đếm bằng 0.
2. Duyệt đầu vào, tăng \(C[A[i]]\) cho mỗi phần tử.
3. Dựa vào số lượng của từng giá trị, ghi các giá trị theo thứ tự tăng dần vào đầu ra.

Ví dụ đầu vào:

\[
A=[3,\ 1,\ 2,\ 3,\ 0,\ 2,\ 1].
\]

Mảng đếm theo các giá trị 0, 1, 2, 3 là:

\[
C=[1,\ 2,\ 2,\ 2].
\]

Từ đó tạo đầu ra:

\[
[0,\ 1,\ 1,\ 2,\ 2,\ 3,\ 3].
\]

### Mã giả

~~~python
def counting_sort_values(a, k):
    count = [0] * k

    for value in a:
        count[value] += 1

    result = []
    for value in range(k):
        result.extend([value] * count[value])

    return result
~~~

Với \(n\) phần tử và \(K\) giá trị có thể có:

- Khởi tạo mảng đếm: \(\Theta(K)\).
- Đếm các phần tử đầu vào: \(\Theta(n)\).
- Ghi kết quả theo thứ tự giá trị: \(\Theta(n+K)\).

Vì vậy:

\[
\boxed{T(n,K)\in\Theta(n+K).}
\]

Bộ nhớ phụ là \(\Theta(n+K)\) với phiên bản tạo mảng đầu ra như trên; nếu chỉ cần ghi các giá trị theo số lần xuất hiện, có thể giảm phần bộ nhớ đầu ra tùy yêu cầu cài đặt.

Nếu \(K=O(n)\), thời gian là \(O(n)\), nhanh hơn cận \(\Omega(n\log n)\) của mô hình so sánh. Nếu \(K\) lớn hơn nhiều so với \(n\), chi phí khởi tạo và lưu mảng đếm có thể làm counting sort kém hiệu quả.

### Khóa có giá trị âm hoặc miền bắt đầu khác 0

Nếu khóa nằm trong đoạn nguyên \([L,U]\), đặt:

\[
K=U-L+1.
\]

Ta dùng chỉ số:

\[
\operatorname{index}(x)=x-L.
\]

Ví dụ, với các giá trị \([-4,-1,0,-4,2]\), miền khóa là \([-4,2]\), nên \(K=7\). Giá trị \(-4\) được lưu ở ô 0, \(-1\) ở ô 3 và 2 ở ô 6. Thời gian vẫn là \(\Theta(n+K)\).

### Counting Sort ổn định

Khi cần sắp xếp bản ghi theo khóa và giữ nguyên thứ tự tương đối của các bản ghi có khóa bằng nhau, cần phiên bản ổn định. Một cách làm:

1. Đếm số lần xuất hiện của từng khóa.
2. Chuyển mảng đếm thành tổng tiền tố để xác định vị trí cuối cùng của từng khóa.
3. Duyệt đầu vào từ phải sang trái, đặt từng bản ghi vào vị trí đã xác định rồi giảm bộ đếm.

~~~python
def stable_counting_sort(records, key_range):
    count = [0] * key_range

    for record in records:
        count[record["key"]] += 1

    for i in range(1, key_range):
        count[i] += count[i - 1]

    output = [None] * len(records)
    for record in reversed(records):
        key = record["key"]
        count[key] -= 1
        output[count[key]] = record

    return output
~~~

Đoạn mã giả định khóa đã được chuẩn hóa về miền nguyên \([0,K-1]\); nếu khóa nằm trong \([L,U]\), cần dùng chỉ số \(key-L\). Tổng tiền tố biến số lượng thành vị trí kết thúc của mỗi nhóm khóa. Duyệt từ phải sang trái bảo toàn thứ tự ban đầu giữa các bản ghi có cùng khóa. Phiên bản ổn định này vẫn có thời gian \(\Theta(n+K)\) và dùng \(\Theta(n+K)\) bộ nhớ phụ.

## 4. Radix Sort: sắp xếp theo từng chữ số

Radix sort xử lý khóa theo từng chữ số hoặc từng nhóm bit. Thay vì so sánh toàn bộ khóa, thuật toán thực hiện nhiều lượt sắp xếp ổn định, mỗi lượt xét một vị trí chữ số.

Với LSD radix sort (*least significant digit*), thuật toán xử lý từ chữ số ít quan trọng nhất đến chữ số quan trọng nhất. Mỗi lượt phải dùng một thuật toán sắp xếp ổn định, để thứ tự đã thiết lập ở các chữ số trước được giữ lại khi xét chữ số tiếp theo.

Giả sử mỗi khóa có \(d\) chữ số trong hệ cơ số \(b\), mỗi chữ số thuộc \([0,b-1]\). Nếu mỗi lượt dùng counting sort:

- Một lượt tốn \(\Theta(n+b)\).
- Có \(d\) lượt.

Do đó:

\[
\boxed{T(n,d,b)\in\Theta(d(n+b)).}
\]

Bộ nhớ phụ của cách cài đặt thông dụng là \(\Theta(n+b)\).

### Ví dụ

Sắp xếp các số nguyên không âm:

\[
[170,\ 45,\ 75,\ 90,\ 802,\ 24,\ 2,\ 66].
\]

Với hệ thập phân, ta thực hiện ba lượt:

1. Theo hàng đơn vị.
2. Theo hàng chục, giữ ổn định thứ tự đã có theo hàng đơn vị.
3. Theo hàng trăm, giữ ổn định thứ tự đã có theo hai hàng trước.

Sau lượt cuối, dãy được sắp xếp theo giá trị số:

\[
[2,\ 24,\ 45,\ 66,\ 75,\ 90,\ 170,\ 802].
\]

### Khi nào Radix Sort là tuyến tính?

Nếu số chữ số \(d\) và cơ số \(b\) được giữ cố định, thì:

\[
\Theta(d(n+b))=\Theta(n).
\]

Với khóa \(w\) bit và mỗi lượt xử lý \(r\) bit, có:

\[
d=\left\lceil\frac wr\right\rceil,\qquad b=2^r.
\]

Khi đó:

\[
T(n,w,r)=\Theta\left(
\left\lceil\frac wr\right\rceil(n+2^r)
\right).
\]

Nếu \(w\) tăng theo kích thước đầu vào, không thể bỏ \(d\) khỏi công thức. Kết luận \(O(n)\) chỉ phù hợp khi số lượt chữ số là hằng số theo mô hình đang xét.

### Số âm và biểu diễn khóa

Radix sort trên số nguyên có dấu cần xử lý thứ tự của phần âm và dương. Có thể tách hai nhóm, sắp xếp trị tuyệt đối với quy tắc đảo thứ tự phù hợp cho nhóm âm, rồi ghép nhóm âm trước nhóm không âm. Với biểu diễn nhị phân cố định, có thể biến đổi khóa để thứ tự từ điển của bit tương ứng với thứ tự số có dấu. Chi tiết biến đổi phụ thuộc kiểu số và quy ước biểu diễn.

## 5. Bucket Sort: phân nhóm theo khoảng giá trị

Bucket sort chia miền giá trị thành các khoảng, gọi là bucket. Mỗi phần tử được đưa vào bucket tương ứng, sau đó từng bucket được sắp xếp riêng và ghép lại theo thứ tự bucket.

Một mô hình thường dùng giả sử \(n\) số thực độc lập, phân bố đều trên \([0,1)\), và dùng \(n\) bucket:

\[
\operatorname{bucket}(x)=\lfloor nx\rfloor.
\]

Sau khi phân nhóm, ta sắp xếp nội bộ từng bucket, chẳng hạn bằng insertion sort, rồi nối các bucket theo thứ tự chỉ số.

### Mã giả

~~~python
def insertion_sort(bucket):
    for i in range(1, len(bucket)):
        value = bucket[i]
        j = i - 1
        while j >= 0 and bucket[j] > value:
            bucket[j + 1] = bucket[j]
            j -= 1
        bucket[j + 1] = value


def bucket_sort(values):
    n = len(values)
    buckets = [[] for _ in range(n)]

    for x in values:
        index = min(n - 1, int(n * x))
        buckets[index].append(x)

    result = []
    for bucket in buckets:
        insertion_sort(bucket)
        result.extend(bucket)

    return result
~~~

Đoạn mã giả giả định các giá trị thuộc \([0,1]\); với miền \([0,1)\), chỉ số trực tiếp \(\lfloor nx\rfloor\) luôn nằm trong \([0,n-1]\). Nếu cho phép giá trị đúng bằng 1, cần xử lý riêng biên trên hoặc dùng công thức ánh xạ phù hợp.

### Phân tích kỳ vọng

Gọi \(B_i\) là số phần tử rơi vào bucket thứ \(i\). Với \(n\) bucket và phân bố đều độc lập, mỗi phần tử có xác suất \(1/n\) vào một bucket.

Nếu dùng insertion sort trong mỗi bucket, chi phí sắp xếp bucket \(i\) bị chặn bởi \(O(B_i^2)\). Tổng chi phí nội bộ bị chặn bởi:

\[
O\left(\sum_{i=0}^{n-1}B_i^2\right).
\]

Ta có:

\[
\begin{aligned}
\mathbb{E}\left[\sum_i B_i^2\right]
&=\sum_i\left(\mathbb{E}[B_i]+\mathbb{E}[B_i(B_i-1)]\right)\\
&=n+n(n-1)\frac1n\\
&=2n-1\\
&\in\Theta(n).
\end{aligned}
\]

Chi phí phân phối phần tử và khởi tạo bucket cũng là \(\Theta(n)\). Vì vậy, dưới giả thiết độc lập và phân bố đều:

\[
\boxed{\mathbb{E}[T(n)]\in\Theta(n).}
\]

### Trường hợp xấu nhất

Nếu tất cả phần tử rơi vào cùng một bucket, bucket đó có \(n\) phần tử. Nếu sắp xếp nội bộ bằng insertion sort, chi phí có thể là:

\[
T_{\mathrm{worst}}(n)\in\Theta(n^2).
\]

Vì vậy, kết quả kỳ vọng tuyến tính của bucket sort phụ thuộc vào giả thiết phân bố dữ liệu và cách chọn bucket. Nó không phải bảo đảm xấu nhất cho mọi đầu vào.

## 6. So sánh các thuật toán

| Thuật toán | Giả thiết chính | Thời gian | Bộ nhớ phụ điển hình |
|---|---|---:|---:|
| Sắp xếp dựa trên so sánh tối ưu | Khóa tổng quát, chỉ so sánh | \(\Theta(n\log n)\) | Tùy thuật toán |
| Counting sort | Khóa nguyên trong miền có \(K\) giá trị | \(\Theta(n+K)\) | \(\Theta(n+K)\) với bản ổn định |
| Radix sort | Khóa có \(d\) chữ số, mỗi chữ số có \(b\) giá trị; lượt con ổn định | \(\Theta(d(n+b))\) | \(\Theta(n+b)\) |
| Bucket sort | Dữ liệu phân bố phù hợp trên miền chia bucket | Kỳ vọng \(\Theta(n)\) trong mô hình đều | \(\Theta(n)\) bucket và dữ liệu |

Các thời gian trên dùng mô hình phép toán phù hợp với từng thuật toán. Nếu khóa có biểu diễn dài thay đổi, chi phí đọc khóa và xử lý chữ số phải được tính. Nếu \(K\), \(d\) hoặc \(b\) tăng theo \(n\), không thể xem chúng là hằng số.

## 7. Vì sao không mâu thuẫn với cận dưới?

Cận dưới \(\Omega(n\log n)\) được chứng minh bằng cách đếm số thứ tự mà cây quyết định dựa trên so sánh phải phân biệt. Counting sort không xây dựng cây quyết định như vậy: nó truy cập ô đếm bằng giá trị số của khóa. Radix sort xem trực tiếp từng chữ số. Bucket sort dùng vị trí trong miền số để phân nhóm.

Các thuật toán này sử dụng thêm thông tin:

- Counting sort cần miền khóa hữu hạn và đủ nhỏ.
- Radix sort cần khóa có biểu diễn chữ số hoặc bit với số lượt xử lý có thể kiểm soát.
- Bucket sort cần một phép ánh xạ miền giá trị vào bucket và thường cần giả thiết phân bố để có thời gian kỳ vọng tốt.

Nếu bỏ các giả thiết đó và cho phép khóa là đối tượng tổng quát chỉ có phép so sánh, ta quay lại mô hình mà cận \(\Omega(n\log n)\) áp dụng. Vì thế, thuật toán không dựa trên so sánh vượt được cận của mô hình bằng cách giải một bài toán có cấu trúc đầu vào cụ thể hơn.

## 8. Chọn thuật toán theo dữ liệu

Có thể dùng các câu hỏi sau để chọn phương pháp:

1. **Khóa là số nguyên trong miền nhỏ?** Counting sort có thể phù hợp nếu \(K\) không quá lớn so với \(n\).
2. **Khóa có số chữ số hoặc độ rộng bit cố định?** Radix sort có thể đạt thời gian tuyến tính theo \(n\) khi số lượt chữ số được giữ cố định.
3. **Dữ liệu số thực phân bố gần đều trên một miền đã biết?** Bucket sort có thể đạt thời gian kỳ vọng tuyến tính.
4. **Khóa tổng quát, miền không giới hạn hoặc không có giả thiết phân bố?** Thuật toán dựa trên so sánh như merge sort hoặc heap sort cung cấp cận \(O(n\log n)\) trong trường hợp xấu nhất.
5. **Cần giữ thứ tự tương đối của bản ghi có khóa bằng nhau?** Chọn phiên bản ổn định hoặc bảo đảm từng lượt của radix sort là ổn định.

Khi sắp xếp bản ghi, không chỉ sắp xếp khóa rồi bỏ mất liên hệ với dữ liệu còn lại. Thuật toán phải di chuyển cả bản ghi hoặc lưu chỉ số để khôi phục thứ tự bản ghi theo khóa. Chi phí di chuyển bản ghi lớn có thể ảnh hưởng thời gian thực tế và bộ nhớ.

## 9. Những lỗi thường gặp

- **Cho rằng cận \(\Omega(n\log n)\) áp dụng cho mọi thuật toán sắp xếp:** cận này dành cho mô hình chỉ dựa trên so sánh.
- **Gọi counting sort luôn là \(O(n)\):** cận đúng là \(\Theta(n+K)\); miền khóa lớn có thể chi phối.
- **Bỏ số lượt chữ số của radix sort:** thời gian là \(\Theta(d(n+b))\), không tự động tuyến tính nếu \(d\) tăng.
- **Dùng radix sort với lượt sắp xếp không ổn định:** thứ tự của các chữ số đã xử lý có thể bị phá vỡ.
- **Coi bucket sort luôn có thời gian tuyến tính:** kết quả kỳ vọng cần giả thiết phân bố; trường hợp xấu nhất có thể là \(\Theta(n^2)\).
- **Bỏ qua khóa âm hoặc biên miền:** ánh xạ khóa sang chỉ số phải bao phủ đúng toàn bộ miền hợp lệ.
- **So sánh thời gian mà bỏ qua bộ nhớ:** counting và radix sort thường cần mảng phụ; đó là một phần của chi phí.
- **Không nêu mô hình chi phí biểu diễn:** đọc một khóa dài hoặc xử lý nhiều chữ số có thể không phải thao tác hằng số.

Thuật toán không dựa trên so sánh có thể đạt thời gian tốt hơn \(\Omega(n\log n)\) khi khai thác miền giá trị hoặc biểu diễn khóa có cấu trúc. Cần luôn nêu rõ giả thiết về khóa, miền và phân bố dữ liệu để kết luận tuyến tính hoặc gần tuyến tính có ý nghĩa chính xác.
