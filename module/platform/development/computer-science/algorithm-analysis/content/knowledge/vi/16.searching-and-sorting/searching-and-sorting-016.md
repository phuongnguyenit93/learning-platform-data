# Vì sao thuật toán không dựa trên so sánh có thể vượt cận của mô hình so sánh

Khi học sắp xếp, ta thường gặp kết luận rằng mọi thuật toán sắp xếp đều cần ít nhất \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất. Kết luận này đúng với **mô hình sắp xếp dựa trên so sánh**, trong đó thuật toán chỉ biết quan hệ thứ tự giữa các khóa thông qua các câu hỏi như \(a_i<a_j\), \(a_i=a_j\) hoặc \(a_i>a_j\). Nó không phải cận dưới cho mọi thuật toán có thể chạy trên máy tính.

Nếu khóa là số nguyên trong một miền nhỏ đã biết, thuật toán có thể dùng giá trị khóa làm chỉ số mảng. Nếu khóa có thể tách thành các chữ số, thuật toán có thể xử lý từng chữ số. Nếu dữ liệu có phân bố phù hợp, thuật toán có thể phân phối phần tử vào các bucket. Những cách làm này khai thác cấu trúc của dữ liệu thay vì chỉ hỏi từng cặp phần tử đang đứng trước hay sau nhau. Vì vậy, chúng có thể sắp xếp trong \(O(n+k)\), \(O(d(n+b))\), hoặc thời gian kỳ vọng tuyến tính dưới những giả định thích hợp.

Bài học thuộc chương **Tìm kiếm và sắp xếp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Chủ đề này kết nối trực tiếp cận dưới với mô hình tính toán, miền giá trị đầu vào và các giả định mà một thuật toán được phép khai thác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phát biểu cận dưới \(\Omega(n\log n)\) và các giả định của mô hình sắp xếp bằng so sánh.
- Giải thích vì sao thuật toán không dựa trên so sánh không mâu thuẫn với cận dưới đó.
- Phân tích counting sort, radix sort và bucket sort về thời gian, bộ nhớ và điều kiện áp dụng.
- Phân biệt thời gian tệ nhất, thời gian kỳ vọng và thời gian phụ thuộc miền khóa.
- Nhận biết các trường hợp tìm kiếm có thể khai thác địa chỉ trực tiếp, hashing hoặc cấu trúc khóa.
- Lựa chọn mô hình và thuật toán phù hợp với miền dữ liệu thực tế.

## 1. Cận dưới của sắp xếp bằng so sánh

### Mô hình cây quyết định

Giả sử có \(n\) phần tử phân biệt và thuật toán chỉ được phép so sánh hai khóa. Mỗi phép so sánh có thể dẫn đến hai nhánh cơ bản: kết quả đúng hoặc sai của quan hệ được hỏi. Toàn bộ quá trình chạy có thể được biểu diễn bằng một cây quyết định:

- Mỗi nút trong là một phép so sánh.
- Mỗi cạnh biểu diễn một kết quả có thể xảy ra.
- Mỗi lá đại diện cho một kết quả cuối cùng của thuật toán.

Với \(n\) phần tử phân biệt, có \(n!\) thứ tự đầu vào có thể có. Để luôn trả về đúng thứ tự tăng dần, thuật toán phải phân biệt được tất cả \(n!\) trường hợp đó. Do đó cây quyết định phải có ít nhất \(n!\) lá.

Một cây nhị phân có chiều cao \(h\) nhiều nhất \(2^h\) lá. Suy ra:

\[
2^h\geq n!
\quad\Longrightarrow\quad
h\geq \log_2(n!)
\]

Theo xấp xỉ Stirling:

\[
\log_2(n!)=n\log_2 n-\Theta(n)
=\Omega(n\log n)
\]

Vì chiều cao cây là số phép so sánh lớn nhất trên một đường đi, mọi thuật toán sắp xếp chỉ dựa trên so sánh đều cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất.

### Cận dưới này nói điều gì?

Cận dưới cho biết giới hạn của một **mô hình**. Nó không nói rằng mọi chương trình sắp xếp, với mọi kiểu dữ liệu và mọi phép toán, đều phải thực hiện \(n\log n\) bước.

Mô hình so sánh coi khóa là các đối tượng chỉ có thể được hỏi về quan hệ thứ tự. Mô hình này không cho thuật toán dùng trực tiếp giá trị số của khóa để đánh chỉ số vào mảng, tách chữ số, hoặc tính vị trí bucket từ miền giá trị.

Nếu đầu vào là các số nguyên trong khoảng nhỏ, thông tin “khóa bằng 7” có thể được sử dụng trực tiếp. Đây là thông tin mạnh hơn câu trả lời cho câu hỏi “khóa này nhỏ hơn khóa kia hay không?”. Thuật toán dùng thông tin đó thuộc một mô hình tính toán giàu thao tác hơn mô hình so sánh thuần túy.

### Vì sao không có mâu thuẫn?

Giả sử một thuật toán sắp xếp các số nguyên từ 0 đến 99 bằng cách đếm số lần xuất hiện của mỗi giá trị. Thuật toán không cần xác định thứ tự của từng cặp phần tử. Nó chỉ đọc giá trị, tăng bộ đếm tương ứng, rồi xuất lại các giá trị theo thứ tự chỉ số bộ đếm.

Thuật toán có thể chạy trong \(O(n+100)\), nhưng điều đó không bác bỏ cận dưới cây quyết định. Nó đã sử dụng giả định khóa thuộc một miền số nguyên nhỏ và phép truy cập mảng theo chỉ số. Giả định và thao tác này nằm ngoài mô hình so sánh thuần túy.

## 2. Hai mô hình cần phân biệt

| Khía cạnh | Mô hình so sánh | Mô hình khai thác khóa |
| --- | --- | --- |
| Thông tin được dùng | Kết quả so sánh giữa các khóa | Giá trị, chữ số, miền khóa hoặc cấu trúc khóa |
| Thao tác chính | So sánh và hoán đổi/di chuyển | Truy cập mảng, đếm, chia chữ số, phân phối bucket |
| Giả định về khóa | Có thứ tự; không cần miền giá trị nhỏ | Thường cần số nguyên, khóa có độ dài hữu hạn hoặc phân bố phù hợp |
| Cận thường gặp | \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất | Có thể tuyến tính theo n và kích thước miền/biểu diễn |
| Ví dụ | Merge sort, heap sort, quicksort | Counting sort, radix sort, bucket sort |

Tên “không dựa trên so sánh” không có nghĩa thuật toán tuyệt đối không thực hiện phép so sánh nào. Nó có nghĩa rằng thứ tự kết quả không được xác định chỉ bằng một cây quyết định gồm các phép so sánh cặp khóa. Một triển khai vẫn có thể so sánh chỉ số, giới hạn bucket hoặc phần tử trong bucket.

## 3. Counting sort: đếm theo miền giá trị

### Ý tưởng

Counting sort phù hợp khi khóa là số nguyên nằm trong miền nhỏ, chẳng hạn từ 0 đến k. Thay vì so sánh từng cặp, thuật toán tạo mảng đếm, trong đó count[v] lưu số lần giá trị v xuất hiện.

Ví dụ, với dãy:

~~~text
A = [4, 2, 2, 8, 3, 3, 1]
~~~

Mảng đếm cho biết:

| Giá trị | Số lần xuất hiện |
| ---: | ---: |
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 1 |
| 5 | 0 |
| 6 | 0 |
| 7 | 0 |
| 8 | 1 |

Đọc mảng đếm từ chỉ số nhỏ đến lớn và xuất mỗi giá trị đúng số lần xuất hiện sẽ tạo ra:

~~~text
[1, 2, 2, 3, 3, 4, 8]
~~~

### Phiên bản cơ bản

~~~text
counting_sort_values(A, k):
    count = array of k + 1 zeros

    for x in A:
        count[x] = count[x] + 1

    output = empty array
    for value from 0 to k:
        repeat count[value] times:
            append value to output

    return output
~~~

Vòng đầu đọc n phần tử. Vòng sau duyệt k+1 giá trị và tổng số lần ghi ra đúng n phần tử. Vì vậy:

\[
T(n,k)=\Theta(n+k),\qquad
S(n,k)=\Theta(n+k)
\]

Nếu \(k=O(n)\), thời gian là \(O(n)\). Nếu k lớn hơn nhiều so với n, chi phí khởi tạo và duyệt mảng đếm có thể làm thuật toán tốn k bước và k ô nhớ dù dữ liệu chỉ có ít phần tử.

### Khóa âm và miền khóa lệch

Nếu khóa nằm trong đoạn \([L,U]\), có thể ánh xạ khóa x sang chỉ số \(x-L\). Khi đó số ô đếm cần dùng là:

\[
k=U-L+1
\]

Thuật toán vẫn có thời gian \(O(n+k)\). Cần kiểm tra phép trừ và kích thước mảng để tránh tràn số hoặc cấp phát vượt giới hạn.

### Sắp xếp bản ghi và tính ổn định

Phiên bản cơ bản chỉ xuất lại giá trị khóa. Trong nhiều bài toán, mỗi phần tử là một bản ghi có khóa và dữ liệu đi kèm, ví dụ:

~~~text
(diem = 8, ten = "An")
(diem = 5, ten = "Binh")
(diem = 8, ten = "Chi")
~~~

Ta muốn sắp xếp bản ghi theo điểm nhưng giữ nguyên thứ tự ban đầu của những bản ghi có cùng điểm. Thuật toán có tính chất đó được gọi là **ổn định**.

Để counting sort ổn định:

1. Đếm số lần xuất hiện của từng khóa.
2. Chuyển mảng đếm thành tổng tiền tố. Sau bước này, mỗi vị trí cho biết số phần tử có khóa không lớn hơn khóa đó.
3. Duyệt đầu vào từ phải sang trái, đặt bản ghi vào vị trí cuối cùng dành cho khóa của nó trong output.
4. Giảm bộ đếm của khóa sau mỗi lần đặt.

~~~text
stable_counting_sort(A, k):
    count = array of k + 1 zeros
    for record in A:
        count[record.key] += 1

    for v from 1 to k:
        count[v] += count[v - 1]

    output = array of length n
    for i from n - 1 down to 0:
        v = A[i].key
        output[count[v] - 1] = A[i]
        count[v] -= 1

    return output
~~~

Phiên bản ổn định dùng thêm mảng output kích thước n, nên vẫn có thời gian \(O(n+k)\) và bộ nhớ phụ \(O(n+k)\). Duyệt từ phải sang trái là điều kiện giúp các bản ghi cùng khóa giữ đúng thứ tự tương đối.

## 4. Radix sort: sắp xếp theo từng chữ số

### Ý tưởng

Radix sort sắp xếp khóa có biểu diễn gồm nhiều chữ số hoặc nhiều nhóm bit. Thay vì so sánh toàn bộ hai khóa, thuật toán sắp xếp lần lượt theo từng chữ số. Mỗi lượt phải dùng một thuật toán sắp xếp ổn định để thứ tự đã tạo ở các lượt trước được bảo toàn.

Với LSD radix sort (least significant digit first), ta xử lý chữ số ít quan trọng nhất trước, rồi đi dần đến chữ số quan trọng nhất. Ví dụ dùng cơ số 10:

~~~text
Input:  [170, 45, 75, 90, 802, 24, 2, 66]

Sau lượt hàng đơn vị:
[170, 90, 802, 2, 24, 45, 75, 66]

Sau lượt hàng chục:
[802, 2, 24, 45, 66, 170, 75, 90]

Sau lượt hàng trăm:
[2, 24, 45, 66, 75, 90, 170, 802]
~~~

Trong ví dụ, mỗi lượt phân nhóm theo chữ số hiện tại nhưng giữ thứ tự tương đối của các phần tử có cùng chữ số. Nhờ tính ổn định, thứ tự theo các chữ số đã xử lý trước vẫn còn hiệu lực.

### Giả mã

~~~text
LSD_radix_sort(A, d, base):
    for position from least_significant to most_significant:
        stable_sort A by digit(A, position) in range 0..base-1
    return A
~~~

Counting sort thường được dùng cho từng lượt vì miền chữ số chỉ có base giá trị.

### Phân tích độ phức tạp

Gọi n là số khóa, d là số chữ số hoặc số nhóm bit cần xử lý, và b là cơ số, tức số giá trị có thể có ở một chữ số.

Một lượt counting sort tốn \(O(n+b)\). Có d lượt, do đó:

\[
T(n,d,b)=O(d(n+b))
\]

Nếu dùng mảng output và mảng đếm, bộ nhớ phụ thường là \(O(n+b)\). Với khóa có độ dài cố định và d, b là hằng số, thời gian tăng tuyến tính theo n.

### Ví dụ với khóa 32 bit

Một số nguyên không dấu 32 bit có thể được chia thành bốn nhóm, mỗi nhóm 8 bit. Khi đó d=4 và b=256. Mỗi lượt cần duyệt n phần tử cùng một mảng đếm 256 ô:

\[
T(n)=O(4(n+256))=O(n)
\]

Hằng số bốn lượt và chi phí bộ nhớ vẫn cần được tính khi so sánh thực tế. Nếu chọn nhóm chữ số lớn hơn, số lượt giảm nhưng mảng đếm lớn hơn; nếu nhóm nhỏ hơn, mảng đếm gọn hơn nhưng số lượt tăng.

### Điều kiện và giới hạn

- LSD radix sort cần thuật toán ổn định ở mỗi lượt.
- Các khóa phải có cách biểu diễn hữu hạn và phép trích chữ số hiệu quả.
- Khóa âm, số dấu phẩy động hoặc chuỗi có độ dài thay đổi cần quy tắc mã hóa và thứ tự phù hợp.
- Nếu số chữ số d tăng theo kích thước khóa, không thể xem d là hằng số khi phân tích.
- Nếu miền chữ số b quá lớn, chi phí khởi tạo và bộ nhớ cho mỗi lượt có thể làm radix sort kém hấp dẫn.

Với số âm, một cách xử lý là ánh xạ biểu diễn sang thứ tự sao cho các bit của khóa có dấu phản ánh đúng thứ tự số học; một cách khác là tách nhóm âm và không âm rồi ghép theo quy tắc rõ ràng. Không nên áp dụng nguyên xi radix sort cho biểu diễn bit có dấu mà bỏ qua thứ tự số học.

## 5. Bucket sort: phân phối theo khoảng giá trị

### Ý tưởng

Bucket sort chia miền giá trị thành nhiều khoảng, đưa mỗi phần tử vào bucket tương ứng, sắp xếp nội bộ từng bucket rồi nối các bucket theo thứ tự. Thuật toán tận dụng giả định về phân bố dữ liệu.

Ví dụ, nếu các số thực nằm trong đoạn \([0,1)\), ta có thể chia đoạn thành n bucket bằng nhau. Giá trị x được đưa vào bucket:

\[
\operatorname{bucket}(x)=\lfloor nx\rfloor
\]

Sau khi phân phối, sắp xếp từng bucket, rồi nối nội dung bucket từ chỉ số nhỏ đến lớn.

### Giả mã

~~~text
bucket_sort(A, n):
    create n empty buckets

    for x in A:
        i = floor(n * x)
        append x to buckets[i]

    for each bucket:
        sort bucket locally

    concatenate buckets in index order
~~~

Mã trên giả định mọi giá trị thuộc \([0,1)\). Nếu đầu vào có miền \([L,U)\), cần chuẩn hóa theo khoảng đó và xử lý riêng giá trị ở biên để không truy cập ngoài mảng bucket.

### Phân tích thời gian

Gọi \(n_i\) là số phần tử trong bucket thứ i. Chi phí phân phối là \(O(n+k)\), với k là số bucket. Nếu mỗi bucket dùng insertion sort, chi phí sắp xếp nội bộ có thể bị chặn bởi:

\[
\sum_{i=1}^{k} O(n_i^2)
\]

Vì \(\sum_i n_i=n\), trường hợp xấu nhất xảy ra khi gần như mọi phần tử rơi vào cùng một bucket. Khi đó thời gian có thể là \(O(n^2)\).

Nếu các phần tử phân bố gần đều và số bucket tỷ lệ với n, mỗi bucket có số phần tử kỳ vọng hằng số. Khi đó tổng chi phí sắp xếp nội bộ kỳ vọng là \(O(n)\), nên thời gian kỳ vọng của bucket sort là tuyến tính.

Kết luận này phụ thuộc giả định phân bố. Bucket sort không có bảo đảm tuyến tính cho mọi đầu vào.

### Khi nào bucket sort phù hợp?

- Giá trị nằm trong một miền liên tục hoặc có thể chuẩn hóa thành các khoảng.
- Phân bố đầu vào tương đối đều hoặc có mô hình phân bố đã biết.
- Có thể chọn số bucket để tránh một số bucket quá đông.
- Chi phí cấp phát và nối các bucket được chấp nhận.

Nếu dữ liệu tập trung ở một vùng nhỏ, nhiều phần tử có thể dồn vào cùng bucket. Có thể cải thiện bằng cách chọn biên bucket theo phân bố ước lượng, nhưng cần tính cả chi phí ước lượng và duy trì biên.

## 6. So sánh ba thuật toán không dựa trên so sánh

| Thuật toán | Giả định chính | Thời gian | Bộ nhớ phụ điển hình | Rủi ro chính |
| --- | --- | --- | --- | --- |
| Counting sort | Khóa nguyên thuộc miền nhỏ có k+1 giá trị | \(O(n+k)\) | \(O(n+k)\) nếu cần output ổn định | Miền khóa quá rộng |
| LSD radix sort | Khóa có d chữ số, mỗi chữ số có b giá trị; lượt con ổn định | \(O(d(n+b))\) | \(O(n+b)\) | Nhiều lượt, biểu diễn khóa và cơ số |
| Bucket sort | Giá trị có phân bố phù hợp trên miền chia bucket | Kỳ vọng \(O(n+k)\) trong giả định phân bố thích hợp; xấu nhất có thể \(O(n^2)\) | \(O(n+k)\) | Mất cân bằng bucket |

Các công thức là mô hình hóa điển hình. Thời gian thực tế còn phụ thuộc cách lưu bucket, cách cấp phát, kích thước bản ghi, locality và chi phí sao chép.

## 7. Tìm kiếm cũng có thể khai thác miền khóa

Cận dưới của tìm kiếm phụ thuộc vào thông tin đầu vào và loại câu hỏi mà thuật toán được phép đặt ra.

### Tìm kiếm trong mảng chưa sắp xếp

Nếu không có thông tin bổ sung, để chắc chắn một giá trị không xuất hiện, thuật toán có thể phải kiểm tra cả n phần tử. Cận tệ nhất là \(\Omega(n)\), và tìm kiếm tuyến tính đạt \(O(n)\).

### Tìm kiếm trong mảng đã sắp xếp

Nếu mảng đã sắp xếp và thuật toán chỉ so sánh khóa với phần tử giữa, tìm kiếm nhị phân loại bỏ khoảng một nửa vùng tìm kiếm sau mỗi phép so sánh. Thời gian là \(O(\log n)\). Trong mô hình tìm kiếm so sánh trên dãy đã sắp xếp, để phân biệt các vị trí hoặc xác định không có phần tử, cần \(\Omega(\log n)\) phép so sánh trong trường hợp xấu nhất.

### Bảng địa chỉ trực tiếp

Nếu khóa là số nguyên trong miền nhỏ \([0,U-1]\), có thể tạo mảng đánh dấu hoặc mảng lưu vị trí:

~~~text
present = array of U false values

for x in input:
    present[x] = true

query(x):
    return present[x]
~~~

Tra cứu một khóa hợp lệ là \(O(1)\) theo mô hình truy cập mảng. Đổi lại, cấu trúc cần \(O(U)\) bộ nhớ và khởi tạo có thể tốn \(O(U)\) thời gian. Nếu chỉ có n khóa nhưng U rất lớn, bảng địa chỉ trực tiếp lãng phí bộ nhớ.

Nếu một khóa có thể xuất hiện nhiều lần, có thể lưu bộ đếm tại mỗi chỉ số. Nếu cần lưu bản ghi, mỗi ô có thể chứa danh sách bản ghi mang khóa đó.

### Hash table

Hash table ánh xạ khóa sang bucket bằng hàm băm. Khi hàm băm phân phối khóa tốt và hệ số tải được kiểm soát, tìm kiếm, chèn và xóa thường có thời gian kỳ vọng \(O(1)\).

Tuy nhiên:

- Va chạm luôn có thể xảy ra vì nhiều khóa có thể ánh xạ vào cùng bucket.
- Trong trường hợp xấu nhất, nhiều khóa tập trung vào một bucket và thao tác có thể thành \(O(n)\).
- Thời gian kỳ vọng phụ thuộc giả định về hàm băm, phân bố khóa và cách xử lý va chạm.
- Hash table không tự duy trì thứ tự khóa; muốn duyệt theo thứ tự cần thêm cấu trúc hoặc bước sắp xếp.

Do đó, hashing không phá vỡ cận dưới của tìm kiếm so sánh. Nó sử dụng phép tính trên khóa và chấp nhận một mô hình bảo đảm khác, thường là kỳ vọng thay vì cận tệ nhất độc lập với phân bố.

### Trie và khóa dạng chuỗi

Với khóa là chuỗi ký tự, trie đi theo từng ký tự từ gốc đến nút biểu diễn chuỗi. Nếu độ dài truy vấn là L, thời gian tra cứu thường là \(O(L)\), không phụ thuộc trực tiếp vào số khóa n trong cách đếm ký tự, với điều kiện truy cập cạnh phù hợp.

Trie khai thác cấu trúc tiền tố của chuỗi. Đổi lại, số nút và bộ nhớ có thể lớn; nếu mỗi nút chứa mảng con trỏ cho toàn bộ bảng chữ cái, overhead có thể đáng kể. Trie nén hoặc bảng cạnh thưa có thể giảm bộ nhớ.

## 8. Cận dưới vẫn có ý nghĩa khi dùng thuật toán nhanh hơn

Cận dưới không mất giá trị khi ta tìm được thuật toán nhanh hơn trong một trường hợp đặc biệt. Nó giúp xác định chính xác giả định nào tạo ra lợi thế.

| Tình huống | Cận hoặc cách phân tích phù hợp | Thuật toán tiêu biểu |
| --- | --- | --- |
| Khóa tùy ý, chỉ được so sánh, cần sắp xếp | \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất | Merge sort, heap sort |
| Khóa nguyên trong miền k nhỏ | Phụ thuộc cả n và k | Counting sort |
| Khóa có d chữ số, mỗi chữ số có b giá trị | Phụ thuộc n, d và b | Radix sort |
| Khóa phân bố gần đều trên miền chia được | Phân tích kỳ vọng theo phân bố | Bucket sort |
| Tìm trong mảng chưa sắp xếp | \(\Omega(n)\) ở trường hợp xấu nhất nếu không có chỉ mục | Linear search |
| Tìm trong mảng đã sắp xếp bằng so sánh | \(\Omega(\log n)\) ở trường hợp xấu nhất | Binary search |
| Tra cứu khóa trong miền nhỏ, trực tiếp bằng chỉ số | \(O(1)\) mỗi truy vấn, \(O(U)\) bộ nhớ khởi tạo | Direct addressing |
| Tra cứu qua hash table | Kỳ vọng \(O(1)\), xấu nhất \(O(n)\) | Hash search |

Khi một thuật toán có thời gian \(O(n+k)\), không nên chỉ ghi “tuyến tính” mà bỏ qua k. Nếu k có thể lớn hơn rất nhiều so với n, chi phí thực tế và bậc tăng theo đầu vào có thể khác hẳn. Tương tự, \(O(d(n+b))\) chỉ gần tuyến tính theo n khi d và b được khống chế.

## 9. Phân tích bucket sort bằng kỳ vọng

Giả sử có n phần tử độc lập, mỗi phần tử được đưa vào một trong k bucket với xác suất bằng nhau. Gọi \(n_i\) là số phần tử ở bucket thứ i. Khi dùng insertion sort trong từng bucket, số phép so sánh nội bộ có thể bị chặn bởi hằng số nhân với:

\[
\sum_{i=1}^{k} n_i^2
\]

Ta có:

\[
\sum_i n_i^2
=\sum_i n_i+\sum_i n_i(n_i-1)
=n+\sum_i n_i(n_i-1)
\]

Với mỗi cặp phần tử phân biệt, xác suất cả hai rơi vào cùng một bucket là \(1/k\). Có \(n(n-1)\) cặp có thứ tự, nên:

\[
\mathbb{E}\left[\sum_i n_i(n_i-1)\right]
=\frac{n(n-1)}{k}
\]

Do đó:

\[
\mathbb{E}\left[\sum_i n_i^2\right]
=n+\frac{n(n-1)}{k}
\]

Nếu chọn \(k=\Theta(n)\), biểu thức kỳ vọng là \(O(n)\). Cộng chi phí phân phối và nối bucket, thời gian kỳ vọng là \(O(n)\).

Phép suy luận này cần giả định phân bố gần đều và các lần gán bucket đủ gần với mô hình độc lập. Nếu đầu vào đối kháng hoặc phân bố lệch, nhiều phần tử có thể rơi vào cùng một bucket và chi phí nội bộ trở thành \(\Theta(n^2)\). Đây là ví dụ điển hình về khác biệt giữa cận kỳ vọng và cận tệ nhất.

## 10. Chọn thuật toán theo đặc điểm đầu vào

Trước khi chọn thuật toán, hãy mô tả dữ liệu bằng những câu hỏi cụ thể:

1. Khóa có kiểu gì: số nguyên, số thực, chuỗi hay đối tượng chỉ hỗ trợ so sánh?
2. Miền giá trị có giới hạn không? Độ rộng miền \(U-L+1\) so với n là bao nhiêu?
3. Độ dài biểu diễn khóa có cố định không? Có thể trích chữ số hoặc nhóm bit hiệu quả không?
4. Phân bố dữ liệu có gần đều, lệch mạnh hay chưa biết?
5. Có cần giữ thứ tự tương đối của các bản ghi có cùng khóa không?
6. Bộ nhớ phụ tối đa là bao nhiêu?
7. Cần bảo đảm thời gian tệ nhất hay chấp nhận thời gian kỳ vọng?
8. Dữ liệu có nằm hoàn toàn trong RAM hay phải tính chi phí I/O?

Một số lựa chọn thường gặp:

| Đặc điểm dữ liệu | Hướng lựa chọn |
| --- | --- |
| Khóa tùy ý, miền lớn hoặc không biết | Thuật toán so sánh như merge sort hoặc heap sort |
| Số nguyên không âm, miền nhỏ | Counting sort |
| Số nguyên có độ rộng cố định, nhiều chữ số | Radix sort |
| Số thực trong khoảng chuẩn hóa, phân bố gần đều | Bucket sort |
| Cần tra cứu thành viên trong miền nguyên nhỏ | Bảng địa chỉ trực tiếp |
| Cần tra cứu khóa tổng quát, không cần thứ tự | Hash table |
| Cần tìm tiền tố hoặc chuỗi có cấu trúc chung | Trie |

Các lựa chọn trên là điểm khởi đầu. Phải tính cả chi phí xây dựng cấu trúc, số lượng truy vấn hoặc lần sắp xếp sẽ thực hiện, bộ nhớ, và chi phí cập nhật khi dữ liệu thay đổi.

### Ví dụ 1: sắp xếp điểm thi

Một hệ thống có vài trăm nghìn bản ghi, mỗi điểm là số nguyên từ 0 đến 100. Miền khóa chỉ có 101 giá trị, nhỏ hơn đáng kể so với số bản ghi. Counting sort có thời gian \(O(n+101)=O(n)\) và có thể giữ ổn định thứ tự các học sinh có cùng điểm.

Nếu cần sắp xếp theo nhiều tiêu chí, chẳng hạn điểm rồi mã học sinh, cần xác định khóa ghép hoặc thứ tự sắp xếp nhiều lượt. Tính ổn định có thể giúp sắp xếp nhiều khóa theo thứ tự ưu tiên: sắp xếp ổn định theo khóa phụ trước, rồi sắp xếp ổn định theo khóa chính.

### Ví dụ 2: sắp xếp mã định danh số cố định

Một tập dữ liệu có mã số nguyên không dấu 32 bit. Miền giá trị có thể chứa hàng tỷ giá trị nên counting sort có thể tốn bộ nhớ quá lớn. Radix sort với bốn lượt, mỗi lượt xử lý 8 bit, chỉ cần mảng đếm 256 phần tử và output kích thước n. Đây là cách khai thác độ rộng cố định của khóa thay vì cấp phát mảng theo toàn bộ miền giá trị.

### Ví dụ 3: tra cứu sản phẩm

Nếu mã sản phẩm là số nguyên liên tiếp trong miền nhỏ, bảng địa chỉ trực tiếp có thể cho phép kiểm tra tồn tại hoặc lấy bản ghi trong \(O(1)\), đổi lại cần bộ nhớ tỷ lệ với miền mã. Nếu mã là chuỗi có miền rộng, hash table thường tiết kiệm bộ nhớ hơn và cho thời gian kỳ vọng \(O(1)\), nhưng không duy trì thứ tự từ điển. Nếu cần gợi ý theo tiền tố, trie có thể phù hợp hơn.

## 11. Đo thực nghiệm và chi phí hệ thống

Phân tích tiệm cận cho biết cách thời gian tăng khi kích thước đầu vào lớn lên, nhưng không thay thế phép đo trên hệ thống thật. Thuật toán không dựa trên so sánh có thể giảm số phép so sánh nhưng sử dụng nhiều bộ nhớ phụ, truy cập mảng lớn hoặc thực hiện nhiều lượt quét dữ liệu.

### Những yếu tố nên đo

- Thời gian chạy tổng thể và thời gian của từng lượt.
- Bộ nhớ phụ đỉnh, kích thước mảng đếm, output và bucket.
- Số lần cấp phát và chi phí khởi tạo cấu trúc phụ.
- Tỷ lệ khóa trùng, miền khóa thực tế và độ rộng miền.
- Phân bố phần tử giữa các bucket.
- Cache miss, băng thông bộ nhớ và chi phí sao chép nếu công cụ đo hỗ trợ.
- Độ trễ trung vị và phân vị cao khi cần thời gian phản hồi ổn định.

### Thiết kế phép đo công bằng

1. Dùng cùng một tập bản ghi và cùng yêu cầu về thứ tự đầu ra.
2. Kiểm tra kết quả có đúng, có giữ bản ghi và có đáp ứng yêu cầu ổn định hay không.
3. Đo riêng chi phí chuẩn bị dữ liệu và chi phí sắp xếp; ghi rõ có tính bước cấp phát/khởi tạo vào kết quả hay không.
4. Thử nhiều kích thước n và nhiều độ rộng miền k hoặc U.
5. Với bucket sort, thử cả phân bố gần đều và phân bố lệch để thấy khác biệt giữa kỳ vọng và trường hợp xấu.
6. Với radix sort, đo các lựa chọn cơ số khác nhau vì số lượt và kích thước bảng đếm thay đổi.
7. Lặp phép đo, làm nóng chương trình và ghi rõ runtime, allocator, CPU, bộ nhớ và cấu hình biên dịch.

Trong hệ thống xử lý dữ liệu lớn, chi phí I/O có thể chi phối. Counting sort hoặc radix sort có thể cần quét và ghi mảng phụ nhiều lần; nếu dữ liệu vượt RAM, việc đọc/ghi các lượt này ra đĩa có thể làm lợi thế thời gian trong RAM giảm mạnh. Khi đó cần phân tích số lượt đọc/ghi khối dữ liệu, kích thước buffer và khả năng xử lý theo lô.

## 12. Những ngộ nhận thường gặp

- **Nghĩ rằng mọi thuật toán sắp xếp đều có cận \(\Omega(n\log n)\):** cận đó áp dụng cho mô hình sắp xếp bằng so sánh với các giả định tương ứng.
- **Nói counting sort luôn tuyến tính:** thời gian là \(O(n+k)\); nếu miền khóa k rất lớn, thuật toán có thể tốn k thời gian và bộ nhớ.
- **Bỏ qua số chữ số của radix sort:** thời gian phụ thuộc d và b; chỉ có thể xem tuyến tính theo n khi d, b được khống chế.
- **Coi bucket sort luôn tuyến tính:** kết quả tuyến tính thường là kỳ vọng dưới giả định phân bố; trường hợp xấu nhất có thể là \(O(n^2)\).
- **Nhầm ổn định với việc xử lý khóa trùng:** thuật toán ổn định giữ thứ tự tương đối ban đầu của các bản ghi bằng khóa, còn việc có xử lý giá trị trùng hay không là câu hỏi khác.
- **Bỏ qua bộ nhớ phụ:** counting sort, radix sort và bucket sort có thể cần mảng đếm, output hoặc nhiều bucket.
- **So sánh số phép so sánh thay cho tổng chi phí:** truy cập bộ nhớ, khởi tạo, sao chép và I/O cũng tiêu tốn thời gian.
- **Cho rằng hash table có thứ tự:** hashing hỗ trợ tra cứu, nhưng không tự cung cấp thứ tự tăng dần.
- **Dùng miền khóa mà không kiểm tra biên:** khóa ngoài miền có thể làm truy cập mảng sai hoặc gây lỗi cấp phát.
- **Dùng kết quả kỳ vọng như bảo đảm tệ nhất:** giả định phân bố phải được nêu rõ và phù hợp với dữ liệu thật.

## 13. Quy trình lập luận khi gặp một thuật toán nhanh hơn cận quen thuộc

Khi thấy một thuật toán được tuyên bố chạy nhanh hơn \(\Omega(n\log n)\), hãy kiểm tra theo trình tự:

1. Xác định cận dưới được chứng minh cho bài toán nào và mô hình nào.
2. Liệt kê các thao tác mà mô hình cho phép.
3. Xác định thuật toán mới dùng thêm thông tin nào về khóa hoặc phân bố.
4. Viết đầy đủ các tham số ngoài n, chẳng hạn k, U, d, b hoặc độ dài chuỗi L.
5. Phân biệt cận tệ nhất, trung bình và kỳ vọng.
6. Tính bộ nhớ phụ và chi phí tiền xử lý.
7. Kiểm tra thuật toán có giữ đúng bản ghi, xử lý khóa trùng và đáp ứng tính ổn định hay không.
8. Đối chiếu giả định với miền dữ liệu thực tế.

Nếu thuật toán dùng thông tin hoặc phép toán nằm ngoài mô hình của cận dưới, kết quả nhanh hơn không phải nghịch lý. Nếu thuật toán vẫn tuân thủ đúng mô hình, cần xem lại chứng minh, giả định hoặc cách diễn giải độ phức tạp.

## Kết luận

Cận dưới \(\Omega(n\log n)\) giới hạn số phép so sánh của thuật toán sắp xếp dựa trên so sánh trong trường hợp xấu nhất. Counting sort, radix sort và bucket sort có thể nhanh hơn vì khai thác miền khóa, biểu diễn chữ số hoặc phân bố dữ liệu. Counting sort phụ thuộc độ rộng miền khóa; radix sort phụ thuộc số chữ số và cơ số; bucket sort thường đạt tuyến tính theo kỳ vọng khi dữ liệu được phân phối đủ đều.

Trong tìm kiếm, bảng địa chỉ trực tiếp, hash table và trie cũng khai thác cấu trúc khóa để đạt chi phí khác với tìm kiếm thuần so sánh. Lợi thế luôn đi kèm giả định và chi phí: bộ nhớ phụ, tiền xử lý, tính ổn định, va chạm, phân bố và I/O. Phân tích đúng phải nêu rõ mô hình, tham số và loại bảo đảm trước khi kết luận thuật toán vượt một cận dưới.
