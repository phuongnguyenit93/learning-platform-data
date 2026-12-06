# So sánh tính ổn định, tính tại chỗ và chi phí so sánh khóa

Khi đánh giá thuật toán sắp xếp, chỉ biết thời gian \(O(n\log n)\) hoặc \(O(n^2)\) thường chưa đủ để chọn thuật toán phù hợp. Hai thuật toán có cùng số phép so sánh tiệm cận có thể khác nhau về số lần di chuyển dữ liệu, bộ nhớ phụ và cách xử lý các phần tử có khóa bằng nhau. Nếu phép so sánh khóa đắt, chẳng hạn so sánh chuỗi dài hoặc áp dụng quy tắc sắp xếp theo ngôn ngữ, chi phí của từng phép so sánh cũng có thể chi phối tổng thời gian.

Ba thuộc tính cần phân tích riêng là:

- **Tính ổn định (stability):** các phần tử có khóa tương đương giữ nguyên thứ tự tương đối ban đầu.
- **Tính tại chỗ (in-place):** thuật toán dùng rất ít bộ nhớ phụ ngoài vùng dữ liệu đầu vào, theo quy ước cần nêu rõ.
- **Chi phí so sánh khóa:** thời gian và số lần thực hiện phép so sánh để xác định thứ tự giữa hai phần tử.

Ba thuộc tính này độc lập. Một thuật toán có thể ổn định nhưng cần mảng phụ; có thể tại chỗ nhưng không ổn định; hoặc có thể giảm số phép so sánh nhưng vẫn tốn nhiều lần di chuyển. Phân tích đúng từng thuộc tính giúp lựa chọn thuật toán theo dữ liệu và ràng buộc thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa tính ổn định dựa trên thứ tự tương đương của khóa.
- Phân biệt khóa bằng nhau với hai đối tượng giống hệt nhau.
- Giải thích vì sao tính ổn định quan trọng khi sắp xếp bản ghi nhiều trường.
- Xác định thuật toán sắp xếp có ổn định hay không từ cách xử lý phần tử bằng khóa.
- Định nghĩa tính tại chỗ theo lượng bộ nhớ phụ và phân biệt bộ nhớ ngăn xếp.
- So sánh tính ổn định và tính tại chỗ như hai trục độc lập.
- Phân tích riêng số phép so sánh, số lần ghi, số lần hoán đổi và bộ nhớ phụ.
- Mô hình hóa chi phí khi phép so sánh khóa không có thời gian hằng số.
- Chọn cách giảm chi phí so sánh bằng cách tiền xử lý hoặc lưu khóa đã trích xuất.
- Đánh giá các thuật toán sắp xếp phổ biến theo thời gian, bộ nhớ và tính ổn định.
- Nhận biết khi nào thuật toán không dựa trên so sánh phù hợp hơn.

## 2. Tính ổn định của thuật toán sắp xếp

Một thuật toán sắp xếp là **ổn định** nếu hai phần tử có khóa tương đương vẫn xuất hiện theo thứ tự tương đối như trong đầu vào.

Giả sử mỗi bản ghi có hai trường:

\[
(\text{điểm},\text{thời điểm nộp}).
\]

Ta chỉ sắp xếp theo điểm. Nếu hai người có cùng điểm, thuật toán ổn định phải giữ thứ tự thời điểm nộp vốn có trong dữ liệu đầu vào.

Ví dụ đầu vào:

| Vị trí ban đầu | Tên | Điểm |
|---:|---|---:|
| 1 | An | 8 |
| 2 | Bình | 6 |
| 3 | Chi | 8 |
| 4 | Dũng | 6 |
| 5 | Hà | 9 |

Sắp xếp tăng dần theo điểm bằng thuật toán ổn định:

| Vị trí sau sắp xếp | Tên | Điểm |
|---:|---|---:|
| 1 | Bình | 6 |
| 2 | Dũng | 6 |
| 3 | An | 8 |
| 4 | Chi | 8 |
| 5 | Hà | 9 |

Bình vẫn đứng trước Dũng vì hai người cùng điểm 6 và Bình đứng trước trong đầu vào. An vẫn đứng trước Chi vì cả hai cùng điểm 8 và An đứng trước trong đầu vào.

Một thuật toán không ổn định có thể trả về Dũng trước Bình hoặc Chi trước An mà vẫn được xem là sắp xếp đúng theo khóa điểm. Thứ tự giữa các phần tử có cùng khóa không bị ràng buộc bởi yêu cầu sắp xếp thông thường.

### 2.1. Định nghĩa hình thức

Gọi \(a_i\) là phần tử ở vị trí \(i\) trong đầu vào. Hàm so sánh chỉ xét khóa \(key(a)\). Hai phần tử tương đương theo khóa nếu không phần tử nào được xem là nhỏ hơn phần tử kia theo quan hệ thứ tự đang dùng.

Với mọi \(i<j\), nếu \(a_i\) và \(a_j\) tương đương theo khóa, thuật toán ổn định phải đặt \(a_i\) trước \(a_j\) trong đầu ra.

Tính ổn định liên quan đến quan hệ so sánh mà thuật toán sử dụng. Hai đối tượng không cần giống nhau về mọi trường dữ liệu; chỉ cần khóa sắp xếp của chúng tương đương.

### 2.2. Khóa tương đương không đồng nghĩa bản ghi giống hệt

Ví dụ hai bản ghi:

\[
a=(\text{điểm}=8,\text{mã}=A17),
\]

\[
b=(\text{điểm}=8,\text{mã}=B24).
\]

Nếu thuật toán chỉ so sánh trường điểm, hai bản ghi tương đương theo khóa dù mã khác nhau. Tính ổn định yêu cầu giữ thứ tự ban đầu giữa \(a\) và \(b\).

Nếu hàm so sánh sử dụng cả điểm và mã, hai bản ghi có thể không còn tương đương. Khi đó tính ổn định được xét theo quan hệ thứ tự đầy đủ mới.

### 2.3. Vì sao tính ổn định hữu ích?

Tính ổn định quan trọng khi:

- Sắp xếp danh sách theo điểm nhưng muốn giữ thứ tự nhập ban đầu giữa những người bằng điểm.
- Sắp xếp giao dịch theo thời gian sau khi đã sắp xếp theo tài khoản.
- Hiển thị sản phẩm theo giá nhưng giữ thứ tự xếp hạng cũ giữa các sản phẩm cùng giá.
- Sắp xếp dữ liệu theo nhiều khóa bằng nhiều lượt sắp xếp ổn định.
- Xử lý sự kiện có cùng thời điểm và cần giữ thứ tự phát sinh.

Nếu thứ tự tương đối của các phần tử bằng khóa có ý nghĩa với ứng dụng, tính ổn định là yêu cầu chức năng, không chỉ là chi tiết cài đặt.

## 3. Cách kiểm tra một thuật toán có ổn định không

Để xác định tính ổn định, hãy xem cách thuật toán xử lý hai phần tử có khóa bằng nhau.

Một phép thử trực quan là gắn nhãn thứ tự đầu vào cho các phần tử:

\[
[(4,A),(2,B),(4,C),(2,D)].
\]

Nếu sắp xếp tăng dần theo thành phần đầu, kết quả ổn định phải là:

\[
[(2,B),(2,D),(4,A),(4,C)].
\]

Nếu kết quả có \(D\) trước \(B\), hoặc \(C\) trước \(A\), thuật toán đã thay đổi thứ tự tương đối của một nhóm khóa bằng nhau.

### 3.1. Điều kiện trong insertion sort

Insertion sort thường được cài đặt bằng cách dịch các phần tử lớn hơn khóa mới sang phải:

~~~text
for i = 1 to n - 1:
    x = A[i]
    j = i - 1

    while j >= 0 and A[j] > x:
        A[j + 1] = A[j]
        j = j - 1

    A[j + 1] = x
~~~

Điều kiện dùng dấu lớn hơn nghiêm ngặt, không phải lớn hơn hoặc bằng. Khi \(A[j]\) bằng \(x\), vòng lặp dừng và phần tử mới được đặt sau phần tử bằng khóa đã có. Vì vậy thứ tự tương đối được giữ.

Nếu thay điều kiện thành lớn hơn hoặc bằng, các phần tử bằng khóa có thể bị dịch sang phải. Phần tử mới có thể vượt qua các phần tử bằng khóa đứng trước nó, làm thuật toán mất tính ổn định.

### 3.2. Điều kiện trong bubble sort

Bubble sort có thể ổn định nếu chỉ hoán đổi hai phần tử kề nhau khi phần tử bên trái thực sự lớn hơn phần tử bên phải.

~~~text
if A[j] > A[j + 1]:
    swap(A[j], A[j + 1])
~~~

Nếu hai khóa bằng nhau, không hoán đổi chúng. Vì chỉ các cặp đảo thứ tự nghiêm ngặt mới bị đổi chỗ, thứ tự của các phần tử bằng khóa được bảo toàn.

Nếu dùng điều kiện lớn hơn hoặc bằng, các phần tử bằng khóa có thể đổi chỗ qua nhau, và tính ổn định không còn được bảo đảm.

### 3.3. Hoán đổi xa có thể phá vỡ ổn định

Một thuật toán có thể di chuyển phần tử qua nhiều vị trí trong một lần hoán đổi. Điều đó có thể khiến hai phần tử bằng khóa vượt qua nhau dù mỗi bước vẫn đưa một khóa về đúng vùng.

Ví dụ selection sort chọn phần tử nhỏ nhất trong đoạn chưa sắp xếp rồi hoán đổi với phần tử đầu đoạn. Hoán đổi này có thể đưa một phần tử khác vượt qua một phần tử bằng khóa.

Vì vậy, không thể suy ra tính ổn định chỉ từ việc thuật toán dùng so sánh khóa hoặc cuối cùng tạo ra dãy tăng dần. Cần kiểm tra thứ tự tương đối của các phần tử bằng khóa qua từng thao tác.

## 4. Tính ổn định trong sắp xếp nhiều khóa

Giả sử cần sắp xếp danh sách nhân viên theo:

1. Phòng ban tăng dần.
2. Trong cùng phòng ban, lương giảm dần.
3. Nếu phòng ban và lương bằng nhau, giữ thứ tự ban đầu.

Có hai cách tiếp cận.

### 4.1. Dùng một bộ so sánh đầy đủ

Ta định nghĩa thứ tự từ điển trên bộ khóa:

\[
(\text{phòng ban tăng},\text{lương giảm},\text{vị trí ban đầu tăng}).
\]

Nếu đưa cả vị trí ban đầu vào khóa, mọi phần tử được phân biệt bằng một thành phần phụ. Thuật toán không ổn định vẫn có thể tạo đúng thứ tự mong muốn vì bộ so sánh đã quy định rõ cách phá hòa.

Cách này cần lưu vị trí ban đầu hoặc một mã thứ tự tương đương.

### 4.2. Sắp xếp nhiều lượt bằng thuật toán ổn định

Một cách khác là:

1. Sắp xếp ổn định theo lương giảm dần.
2. Sắp xếp ổn định theo phòng ban tăng dần.

Sau lượt thứ hai, các phòng ban được nhóm theo thứ tự. Vì lượt thứ hai ổn định, thứ tự theo lương đã tạo trong từng nhóm phòng ban được bảo toàn. Do đó kết quả thỏa cả hai khóa.

Nguyên tắc tổng quát: khi sắp xếp nhiều khóa bằng nhiều lượt, hãy xử lý khóa ít ưu tiên trước và khóa ưu tiên cao sau, dùng thuật toán ổn định ở mỗi lượt.

### 4.3. Khi dùng comparator đầy đủ thì còn cần ổn định không?

Nếu comparator đã quy định thứ tự cho mọi trường hợp, bao gồm cách phá hòa cuối cùng, tính ổn định không còn cần thiết để quyết định kết quả giữa các bản ghi khác nhau. Tuy nhiên, nếu comparator xem hai bản ghi là tương đương và ứng dụng yêu cầu giữ thứ tự đầu vào, thuật toán vẫn phải ổn định.

Cần phân biệt thứ tự do comparator quy định với tính ổn định: comparator xác định phần tử nào đứng trước; tính ổn định giữ thứ tự đầu vào giữa các phần tử mà comparator xem là tương đương.

## 5. Tính tại chỗ (in-place)

Một thuật toán sắp xếp được gọi là tại chỗ khi nó sử dụng vùng dữ liệu đầu vào để thực hiện sắp xếp và chỉ cần lượng bộ nhớ phụ rất nhỏ.

Trong định nghĩa nghiêm ngặt thường dùng, thuật toán tại chỗ dùng:

\[
O(1)
\]

bộ nhớ phụ ngoài mảng đầu vào.

Ví dụ, thuật toán có thể hoán đổi hai phần tử bằng một biến tạm:

~~~text
temp = A[i]
A[i] = A[j]
A[j] = temp
~~~

Biến tạm chỉ chiếm một lượng bộ nhớ cố định, không phụ thuộc \(n\).

### 5.1. Bộ nhớ phụ và bộ nhớ đầu vào

Khi phân tích bộ nhớ, cần tách:

- **Bộ nhớ lưu đầu vào:** vùng chứa \(n\) phần tử ban đầu.
- **Bộ nhớ phụ:** vùng cấp phát thêm để hỗ trợ thuật toán.
- **Bộ nhớ ngăn xếp:** vùng dùng cho lời gọi hàm đệ quy hoặc biến cục bộ.

Nếu một thuật toán tạo thêm mảng kích thước \(n\), bộ nhớ phụ là \(O(n)\), dù kết quả cuối cùng có thể được sao chép trở lại mảng đầu vào.

Nếu thuật toán chỉ dùng vài biến chỉ số và biến tạm, bộ nhớ phụ có thể là \(O(1)\).

### 5.2. Ngăn xếp đệ quy có được tính không?

Có hai cách dùng thuật ngữ trong tài liệu và hệ thống phân tích:

- Theo định nghĩa nghiêm ngặt, mọi bộ nhớ phụ, kể cả ngăn xếp đệ quy, đều được tính.
- Trong một số cách trình bày, thuật toán vẫn được gọi là tại chỗ nếu không cấp phát mảng phụ lớn, dù có dùng \(O(\log n)\) ngăn xếp.

Để tránh mơ hồ, nên báo cáo rõ:

\[
S_{\text{aux}}(n)=
S_{\text{explicit}}(n)+S_{\text{stack}}(n).
\]

Ví dụ, quicksort phân hoạch tại chỗ có thể chỉ dùng \(O(1)\) biến phụ trong mỗi lời gọi, nhưng phiên bản đệ quy có ngăn xếp trung bình \(O(\log n)\) và xấu nhất \(O(n)\). Phiên bản có chiến lược xử lý đoạn nhỏ hơn trước có thể giới hạn độ sâu ngăn xếp trong một số thiết kế.

### 5.3. Tại chỗ không có nghĩa là không thay đổi dữ liệu

Thuật toán tại chỗ thường sửa trực tiếp thứ tự phần tử trong mảng đầu vào. Nó có thể hoán đổi hoặc ghi đè vị trí cũ sau khi đã bảo toàn giá trị cần thiết.

Tại chỗ không đồng nghĩa với:

- Không dùng biến tạm.
- Không dùng ngăn xếp.
- Không thực hiện bất kỳ cấp phát nào.
- Không thay đổi mảng đầu vào.

Thuộc tính này nói về lượng bộ nhớ phụ, không nói rằng dữ liệu đầu vào bất biến.

## 6. Tính ổn định và tính tại chỗ là hai thuộc tính độc lập

Không thể suy ra tính ổn định từ tính tại chỗ hoặc ngược lại.

| | Ổn định | Không ổn định |
|---|---|---|
| **Tại chỗ** | Insertion sort điển hình; bubble sort với điều kiện đổi chỗ nghiêm ngặt | Heapsort; selection sort thông thường; quicksort phân hoạch thông thường |
| **Không tại chỗ theo nghĩa nghiêm ngặt** | Merge sort mảng điển hình; counting sort ổn định; radix sort LSD ổn định | Một số biến thể sắp xếp dùng phân hoạch phụ hoặc mảng kết quả không bảo toàn thứ tự bằng khóa |

Bảng nêu các cách cài đặt phổ biến, không phải giới hạn bất khả thi. Có những biến thể thuật toán thay đổi đặc tính bộ nhớ hoặc tính ổn định bằng cách thay đổi cách phân hoạch, di chuyển hoặc lưu trữ.

### 6.1. Ổn định không nhất thiết phải dùng mảng phụ

Insertion sort là ví dụ rõ ràng: nó ổn định và chỉ cần một biến tạm cùng vài chỉ số. Vì vậy không đúng khi cho rằng mọi thuật toán ổn định đều cần \(O(n)\) bộ nhớ phụ.

### 6.2. Tại chỗ không đồng nghĩa với ít di chuyển

Một thuật toán có thể dùng \(O(1)\) bộ nhớ phụ nhưng thực hiện rất nhiều lần hoán đổi. Heapsort là ví dụ: nó sắp xếp tại chỗ nhưng có thể thực hiện số lần ghi hoặc hoán đổi đáng kể.

Ngược lại, merge sort thường dùng mảng phụ \(O(n)\), nhưng có thể có số phép so sánh và cách truy cập bộ nhớ hiệu quả. Chọn thuật toán cần xem cả bộ nhớ, số lần di chuyển và mẫu truy cập.

## 7. Chi phí so sánh khóa

Trong mô hình cơ bản, mỗi phép so sánh hai khóa được giả định tốn \(O(1)\). Giả định này phù hợp với khóa số nguyên máy có kích thước cố định và phép so sánh trực tiếp.

Nhưng nhiều ứng dụng dùng khóa có chi phí so sánh không hằng số:

- Chuỗi văn bản có thể dài.
- So sánh theo thứ tự từ điển có thể phải đọc một tiền tố dài trước khi tìm thấy ký tự khác nhau.
- So sánh theo quy tắc ngôn ngữ có thể cần chuẩn hóa hoặc tra cứu bảng collation.
- Khóa là số nguyên lớn có thể chứa nhiều bit.
- Comparator có thể so sánh nhiều trường hoặc tính toán khóa từ bản ghi.

Gọi \(c_{\text{cmp}}(a,b)\) là chi phí so sánh hai phần tử \(a,b\). Tổng chi phí so sánh của thuật toán là:

\[
C_{\text{weighted}}
=
\sum_{(a,b)\in\mathcal C}
c_{\text{cmp}}(a,b),
\]

trong đó \(\mathcal C\) là tập các cặp phần tử được thuật toán đem ra so sánh.

Nếu mọi phép so sánh có chi phí không quá \(L\), và thuật toán thực hiện \(C(n)\) phép so sánh, ta có:

\[
T_{\text{compare}}(n)=O(C(n)L).
\]

Nếu chi phí thay đổi theo cặp khóa, tổng có trọng số ở trên mô tả chính xác hơn việc nhân với một hằng số trung bình.

### 7.1. Ví dụ với chuỗi

Giả sử mỗi khóa là chuỗi có độ dài tối đa \(L\). So sánh từ điển có thể dừng ở ký tự khác nhau đầu tiên. Trường hợp xấu nhất, hai chuỗi giống nhau ở gần toàn bộ tiền tố và cần đọc \(O(L)\) ký tự.

Vì vậy:

\[
c_{\text{cmp}}=O(L).
\]

Một thuật toán sắp xếp dựa trên so sánh thực hiện \(O(n\log n)\) phép so sánh có thời gian phần so sánh:

\[
O(nL\log n)
\]

trong trường hợp xấu nhất nếu mọi lần so sánh đều cần \(O(L)\).

Nếu chuỗi thường khác nhau ngay ở vài ký tự đầu, chi phí thực tế có thể thấp hơn. Tuy nhiên, khi phân tích cận xấu nhất, cần dùng độ dài tiền tố có thể phải kiểm tra.

### 7.2. Comparator nhiều trường

Giả sử bản ghi có các trường:

\[
(\text{họ},\text{tên},\text{ngày sinh},\text{mã}).
\]

Comparator lần lượt so sánh họ, rồi tên nếu họ bằng nhau, rồi ngày sinh, rồi mã. Chi phí một phép so sánh phụ thuộc số trường cần xét và chi phí so sánh từng trường.

Nếu trường đầu thường phân biệt phần lớn bản ghi, comparator có thể dừng sớm. Nếu nhiều bản ghi trùng các trường đầu, số trường được kiểm tra tăng lên.

Một phân tích tốt cần nêu cấu trúc comparator thay vì coi mọi lần gọi là một thao tác nguyên tử miễn phí.

## 8. Tách chi phí so sánh khỏi chi phí di chuyển

Một thuật toán sắp xếp không chỉ so sánh khóa. Nó còn đọc, ghi, hoán đổi hoặc sao chép phần tử.

Gọi:

- \(C(n)\): số phép so sánh.
- \(M(n)\): số lần di chuyển hoặc ghi phần tử.
- \(c_{\text{cmp}}\): chi phí trung bình hoặc cận trên của một phép so sánh.
- \(c_{\text{move}}\): chi phí di chuyển một phần tử.
- \(S(n)\): bộ nhớ phụ.

Một mô hình đơn giản là:

\[
T(n)
=
O(C(n)c_{\text{cmp}}+M(n)c_{\text{move}}).
\]

Nếu các phép so sánh và di chuyển có chi phí khác nhau đáng kể, chỉ đếm số phép so sánh có thể dẫn đến lựa chọn sai.

### 8.1. Khi bản ghi lớn

Giả sử mỗi phần tử là một bản ghi lớn gồm nhiều trường và dữ liệu đính kèm. Hoán đổi hai bản ghi có thể cần di chuyển nhiều byte.

Một cách tối ưu là tạo mảng chỉ số hoặc con trỏ, sắp xếp mảng nhỏ này theo khóa rồi truy xuất bản ghi theo thứ tự mới. Cách đó giảm số lần di chuyển bản ghi lớn nhưng cần bộ nhớ phụ \(O(n)\) cho chỉ số hoặc con trỏ.

Nếu đầu ra bắt buộc là một mảng bản ghi được sắp xếp vật lý, vẫn phải áp dụng hoán vị cuối cùng lên dữ liệu hoặc cung cấp một lớp truy cập gián tiếp.

### 8.2. Khi so sánh đắt hơn di chuyển

Nếu khóa cần chuẩn hóa chuỗi hoặc tính toán phức tạp, so sánh có thể đắt hơn một lần hoán đổi. Khi đó có thể:

- Tính khóa phụ một lần cho mỗi phần tử.
- Lưu khóa phụ cùng chỉ số ban đầu.
- Sắp xếp theo khóa phụ đã tính.
- Dùng chỉ số ban đầu để phá hòa nếu cần.

Cách này biến nhiều lần tính lại cùng một khóa thành một lần tiền xử lý, đổi lại cần bộ nhớ phụ và chi phí ghi khóa phụ.

### 8.3. Khi di chuyển đắt hơn so sánh

Nếu bản ghi rất lớn nhưng khóa nhỏ, có thể sắp xếp chỉ số hoặc con trỏ để giảm di chuyển. Cũng có thể chọn thuật toán có ít lần ghi hơn, ngay cả khi số phép so sánh hơi cao hơn.

Một số hệ thống dùng khóa và bản ghi tách rời: sắp xếp mảng khóa cùng tham chiếu đến bản ghi, rồi chỉ di chuyển tham chiếu. Cần tính thêm chi phí truy cập gián tiếp và bộ nhớ của mảng tham chiếu.

## 9. So sánh các thuật toán sắp xếp phổ biến

Bảng sau mô tả các biến thể điển hình trên mảng:

| Thuật toán | Thời gian điển hình/xấu nhất | Bộ nhớ phụ | Ổn định? |
|---|---|---:|---|
| Insertion sort | Tốt nhất \(\Theta(n)\), xấu nhất \(\Theta(n^2)\) | \(O(1)\) | Có, nếu chỉ dịch khóa lớn hơn |
| Bubble sort | Xấu nhất \(\Theta(n^2)\) | \(O(1)\) | Có, nếu chỉ đổi khi lớn hơn nghiêm ngặt |
| Selection sort | \(\Theta(n^2)\) | \(O(1)\) | Không, bản hoán đổi thông thường |
| Heapsort | \(\Theta(n\log n)\) | \(O(1)\) | Không |
| Quicksort | Trung bình \(O(n\log n)\), xấu nhất \(O(n^2)\) | Ngăn xếp trung bình \(O(\log n)\), xấu nhất \(O(n)\) | Không, bản phân hoạch thông thường |
| Merge sort trên mảng | \(\Theta(n\log n)\) | \(O(n)\) | Có, nếu xử lý hòa đúng |
| Counting sort | \(O(n+k)\) | \(O(n+k)\) cho bản ổn định phổ biến | Có thể có |
| Radix sort LSD | Phụ thuộc số chữ số và miền mỗi chữ số | Thường \(O(n+k)\) cho mỗi lượt | Có nếu mỗi lượt ổn định |

Trong bảng, \(k\) là kích thước miền khóa hoặc số giá trị có thể có trong counting sort hay một lượt radix sort. Các cận có thể thay đổi theo cách cài đặt, kiểu dữ liệu và mô hình bộ nhớ.

### 9.1. Insertion sort

- Ổn định nếu không dịch phần tử bằng khóa.
- Tại chỗ với \(O(1)\) bộ nhớ phụ.
- Có thể rất nhanh trên mảng nhỏ hoặc gần được sắp xếp.
- Xấu nhất \(O(n^2)\) do số lần dịch và so sánh.

Insertion sort phù hợp khi dữ liệu nhỏ, gần có thứ tự hoặc được dùng trong thuật toán lai để xử lý các đoạn con ngắn.

### 9.2. Selection sort

Selection sort chọn phần tử nhỏ nhất của đoạn chưa sắp xếp rồi hoán đổi với vị trí đầu đoạn đó.

- Dùng \(O(1)\) bộ nhớ phụ.
- Thực hiện \(\Theta(n^2)\) phép so sánh.
- Bản hoán đổi thông thường không ổn định.
- Số lần hoán đổi có thể chỉ \(O(n)\).

Điều này cho thấy số lần ghi có thể thấp dù số phép so sánh lớn. Nếu chi phí ghi dữ liệu đắt, đặc tính này đôi khi có giá trị. Có thể tạo biến thể ổn định bằng cách lấy phần tử nhỏ nhất, dịch đoạn giữa sang phải rồi chèn vào đầu; nhưng số lần di chuyển có thể tăng.

### 9.3. Heapsort

Heapsort xây heap trong mảng rồi liên tục lấy phần tử cực trị bằng cách đổi gốc với phần tử cuối và khôi phục heap.

- Tại chỗ với \(O(1)\) bộ nhớ phụ trong cài đặt lặp điển hình.
- Thời gian xấu nhất \(\Theta(n\log n)\).
- Không ổn định do các hoán đổi giữa các vị trí xa nhau.

Heapsort hữu ích khi cần cận thời gian xấu nhất \(O(n\log n)\) và giới hạn bộ nhớ phụ nghiêm ngặt.

### 9.4. Quicksort

Quicksort phân hoạch mảng quanh một phần tử chốt rồi sắp xếp đệ quy hai đoạn.

- Phiên bản phân hoạch phổ biến không ổn định.
- Phân hoạch có thể thực hiện tại chỗ.
- Bộ nhớ ngăn xếp phụ thuộc độ sâu đệ quy.
- Thời gian trung bình \(O(n\log n)\), xấu nhất \(O(n^2)\) nếu phân hoạch mất cân bằng liên tục.

Chọn chốt tốt, ngẫu nhiên hóa hoặc dùng chiến lược lai có thể giảm rủi ro đầu vào xấu. Cần báo cáo cả bộ nhớ ngăn xếp nếu đang đánh giá tính tại chỗ theo nghĩa nghiêm ngặt.

### 9.5. Merge sort

Merge sort chia dãy thành các đoạn nhỏ, sắp xếp từng đoạn rồi trộn hai đoạn đã sắp xếp.

Để giữ ổn định, khi hai khóa ở hai nửa bằng nhau, phép trộn phải lấy phần tử từ nửa trái trước. Nửa trái chứa phần tử đứng trước trong đầu vào ban đầu của lần trộn đó.

Merge sort trên mảng thường cần mảng phụ \(O(n)\), nhưng có thời gian \(\Theta(n\log n)\) và tính ổn định. Một số biến thể trộn tại chỗ tồn tại nhưng phức tạp hơn và có các đánh đổi khác.

## 10. Counting sort và radix sort: không dựa trên so sánh

Cận dưới \(\Omega(n\log n)\) cho sắp xếp dựa trên so sánh áp dụng khi thuật toán chỉ thu thập thông tin thứ tự thông qua phép so sánh giữa các khóa trong mô hình quyết định tương ứng.

Counting sort và radix sort khai thác cấu trúc miền khóa để tránh mô hình so sánh thuần túy.

### 10.1. Counting sort

Nếu khóa là số nguyên trong miền nhỏ \(0,\ldots,k-1\), counting sort đếm số lần xuất hiện mỗi giá trị rồi dựng đầu ra theo thứ tự.

Bản ổn định thường:

1. Đếm số phần tử theo từng khóa.
2. Tính tổng tích lũy để biết vùng đích của mỗi khóa.
3. Duyệt đầu vào theo thứ tự ngược và đặt mỗi phần tử vào vị trí cuối cùng dành cho khóa đó.

Duyệt ngược cùng với cập nhật vị trí tích lũy giúp giữ thứ tự ban đầu giữa các phần tử cùng khóa.

Thời gian:

\[
O(n+k),
\]

và bộ nhớ phụ của bản ổn định phổ biến là \(O(n+k)\).

Counting sort phù hợp khi miền khóa nhỏ so với số phần tử. Nếu \(k\) rất lớn, mảng đếm có thể tốn bộ nhớ không hợp lý.

### 10.2. Radix sort

Radix sort sắp xếp khóa theo từng chữ số hoặc nhóm bit. Với LSD radix sort, các lượt phải dùng thuật toán ổn định để bảo đảm thứ tự đã tạo ở các chữ số ít quan trọng không bị phá khi xử lý chữ số quan trọng hơn.

Nếu có \(d\) lượt, mỗi lượt tốn \(O(n+k)\), tổng thời gian là:

\[
O(d(n+k)).
\]

Radix sort hữu ích với khóa có biểu diễn hữu hạn và có thể chia thành các chữ số với miền nhỏ. Nó không phải lựa chọn tổng quát cho mọi kiểu khóa.

## 11. Cận dưới số phép so sánh và chi phí thực tế

Trong mô hình sắp xếp dựa trên so sánh, với \(n\) khóa phân biệt, thuật toán phải phân biệt giữa \(n!\) thứ tự đầu vào có thể có. Cây quyết định so sánh cần ít nhất:

\[
\log_2(n!)
\]

mức so sánh trong trường hợp xấu nhất.

Dùng xấp xỉ Stirling:

\[
\log_2(n!)=\Theta(n\log n).
\]

Do đó mọi thuật toán sắp xếp dựa trên so sánh tổng quát đều cần:

\[
\Omega(n\log n)
\]

phép so sánh trong trường hợp xấu nhất.

Cận dưới này đếm số phép so sánh, không tự động mô tả tổng thời gian khi mỗi phép so sánh có chi phí khác nhau. Nếu so sánh chuỗi có thể tốn \(O(L)\), tổng thời gian có thể tăng thêm hệ số liên quan đến \(L\).

Cận dưới cũng không áp dụng nguyên dạng cho thuật toán khai thác miền khóa như counting sort hoặc radix sort, vì chúng sử dụng thông tin ngoài các phép so sánh cặp.

## 12. Giảm chi phí khóa bằng tiền xử lý

Nếu khóa cần được tính từ bản ghi hoặc phép so sánh lặp lại tốn kém, ta có thể tách bước chuẩn bị khóa khỏi bước sắp xếp.

Giả sử mỗi bản ghi \(a_i\) có khóa được tính bởi hàm \(f(a_i)\), chi phí \(K_i\). Nếu comparator gọi lại hàm \(f\) nhiều lần, tổng chi phí trích xuất khóa có thể lớn.

Một cách là tạo các cặp:

\[
(f(a_i),i).
\]

Trong đó \(i\) là vị trí ban đầu. Sau đó sắp xếp các cặp theo khóa đã tính.

### 12.1. Decorate-sort-undecorate

Quy trình:

1. **Decorate:** tạo mảng phụ chứa khóa đã tính và tham chiếu hoặc chỉ số bản ghi.
2. **Sort:** sắp xếp mảng phụ theo khóa.
3. **Undecorate:** đọc bản ghi theo thứ tự đã sắp xếp hoặc áp dụng hoán vị lên mảng gốc.

Nếu tính khóa một lần cho mỗi phần tử, chi phí trích xuất là:

\[
O\left(\sum_{i=1}^{n}K_i\right).
\]

Sau đó, nếu sắp xếp bằng thuật toán \(O(n\log n)\), số phép so sánh khóa phụ là \(O(n\log n)\), thường có chi phí nhỏ hơn so với tính lại khóa từ bản ghi.

Đổi lại, cách này cần \(O(n)\) bộ nhớ phụ cho khóa và chỉ số hoặc tham chiếu, tùy cách lưu.

### 12.2. Thêm chỉ số ban đầu để phá hòa

Nếu sắp xếp theo cặp:

\[
(key(a_i),i),
\]

thì chỉ số ban đầu là khóa phụ tăng dần. Điều này tái tạo thứ tự ổn định ngay cả khi thuật toán sắp xếp cặp không ổn định, miễn comparator thực sự so sánh chỉ số khi khóa chính bằng nhau.

Đây là cách biến thứ tự tương đương thành thứ tự đầy đủ. Nó không chứng minh thuật toán nền ổn định; nó mã hóa yêu cầu ổn định vào comparator.

### 12.3. Tránh tính lại khóa nhưng cân nhắc bộ nhớ

Nếu bản ghi lớn, lưu khóa phụ có thể làm tăng bộ nhớ đáng kể. Có thể chỉ lưu chỉ số và tính khóa một lần vào một mảng riêng. Cũng có thể dùng cache hoặc trường khóa đã chuẩn hóa trong bản ghi nếu vòng đời dữ liệu cho phép.

Quyết định cần cân nhắc:

- Chi phí tính khóa.
- Số lần comparator được gọi.
- Kích thước khóa phụ.
- Số lần di chuyển bản ghi.
- Bộ nhớ phụ được phép dùng.
- Khả năng tái sử dụng khóa sau khi sắp xếp.

## 13. Phân tích tổng hợp cho một thuật toán sắp xếp

Khi đánh giá thuật toán, nên báo cáo ít nhất bốn đại lượng:

\[
(C(n),M(n),S(n),\text{Stable?}).
\]

Trong đó:

- \(C(n)\): số phép so sánh.
- \(M(n)\): số lần di chuyển hoặc ghi dữ liệu.
- \(S(n)\): bộ nhớ phụ.
- Stable?: thuật toán có bảo toàn thứ tự giữa các phần tử tương đương không?

Nếu chi phí so sánh và di chuyển không bằng nhau, có thể dùng mô hình:

\[
T(n)=
\sum_{\text{lần so sánh}}c_{\text{cmp}}
+
\sum_{\text{lần di chuyển}}c_{\text{move}}
+
T_{\text{khác}}.
\]

Ví dụ, với bản ghi rất lớn và khóa nhỏ:

- Thuật toán A có ít so sánh nhưng nhiều lần hoán đổi bản ghi.
- Thuật toán B có nhiều so sánh hơn nhưng chỉ sắp xếp chỉ số.

Nếu di chuyển bản ghi rất đắt, thuật toán B có thể nhanh hơn trong thực tế dù số phép so sánh cao hơn.

Nếu comparator là hàm thực hiện chuẩn hóa phức tạp, số phép so sánh có thể quan trọng hơn số lần di chuyển vài byte.

### 13.1. Bảng câu hỏi trước khi chọn thuật toán

| Câu hỏi | Tác động đến lựa chọn |
|---|---|
| Có cần giữ thứ tự đầu vào giữa khóa bằng nhau không? | Chọn thuật toán ổn định hoặc mã hóa khóa phụ |
| Bộ nhớ phụ tối đa là bao nhiêu? | Xác định có thể dùng merge sort hoặc counting sort hay không |
| Khóa có chi phí so sánh lớn không? | Cân nhắc tiền xử lý và cache khóa |
| Bản ghi có kích thước lớn không? | Giảm di chuyển bằng cách sắp xếp chỉ số hoặc tham chiếu |
| Cần cận xấu nhất bảo đảm không? | Cân nhắc heapsort hoặc introsort |
| Dữ liệu gần có thứ tự không? | Insertion sort hoặc thuật toán thích nghi có thể hiệu quả |
| Miền khóa có nhỏ và hữu hạn không? | Counting sort hoặc radix sort có thể phù hợp |

## 14. Ví dụ lựa chọn thuật toán theo yêu cầu

### Tình huống A: Danh sách điểm số có cùng điểm cần giữ thứ tự nhập

Yêu cầu ổn định là quan trọng. Insertion sort hoặc merge sort ổn định có thể đáp ứng. Nếu danh sách lớn, merge sort thường có thời gian tốt hơn nhưng cần bộ nhớ phụ \(O(n)\) trong bản mảng phổ biến.

### Tình huống B: Bộ nhớ phụ rất hạn chế và cần cận xấu nhất

Heapsort là một lựa chọn vì có thời gian xấu nhất \(O(n\log n)\) và bộ nhớ phụ \(O(1)\) trong bản cài đặt lặp. Tuy nhiên, nó không ổn định. Nếu ổn định cũng là yêu cầu bắt buộc, cần tìm thuật toán hoặc cách biểu diễn khác phù hợp với cả hai ràng buộc.

### Tình huống C: Sắp xếp bản ghi lớn theo chuỗi khóa đắt

Có thể tính và lưu khóa chuẩn hóa một lần, sau đó sắp xếp chỉ số hoặc tham chiếu. Cách này giảm số lần đọc và so sánh chuỗi, đồng thời hạn chế di chuyển toàn bộ bản ghi. Cần tính thêm bộ nhớ phụ cho khóa và chỉ số.

### Tình huống D: Khóa là số nguyên trong miền nhỏ

Counting sort có thể đạt \(O(n+k)\), tránh cận \(O(n\log n)\) của sắp xếp dựa trên so sánh. Nếu cần ổn định, dùng phiên bản đếm tích lũy và phân phối ngược.

## 15. Những lỗi thường gặp

- **Đồng nhất khóa bằng nhau với bản ghi giống hệt.** Tính ổn định áp dụng cho các phần tử tương đương theo comparator.
- **Cho rằng mọi thuật toán sắp xếp đều ổn định.** Kết quả có thứ tự theo khóa không bảo đảm thứ tự tương đối giữa khóa bằng nhau.
- **Cho rằng tại chỗ nghĩa là không dùng biến tạm.** Một số biến phụ cố định vẫn phù hợp với \(O(1)\).
- **Bỏ qua ngăn xếp đệ quy.** Cần báo cáo bộ nhớ ngăn xếp khi đánh giá nghiêm ngặt.
- **Cho rằng ổn định luôn cần \(O(n)\) bộ nhớ.** Insertion sort ổn định và tại chỗ.
- **Cho rằng tại chỗ đồng nghĩa với ít phép ghi.** Một thuật toán có thể dùng ít bộ nhớ nhưng thực hiện nhiều hoán đổi.
- **Chỉ đếm số phép so sánh.** Di chuyển bản ghi lớn có thể chi phối thời gian.
- **Giả định so sánh chuỗi luôn \(O(1)\).** Trường hợp xấu có thể cần đọc \(O(L)\) ký tự.
- **Tính lại khóa đắt trong mỗi lần comparator được gọi.** Có thể tiền xử lý khóa và lưu lại.
- **Dùng chỉ số ban đầu nhưng quên đưa nó vào comparator.** Chỉ lưu chỉ số không tự tạo ra tính ổn định.
- **Dùng nhiều lượt sắp xếp nhưng không dùng thuật toán ổn định.** Các lượt sau có thể phá thứ tự do lượt trước tạo ra.
- **Áp dụng cận dưới \(\Omega(n\log n)\) cho mọi thuật toán sắp xếp.** Cận đó thuộc mô hình dựa trên so sánh; counting sort và radix sort khai thác miền khóa.

## 16. Bài tập tự kiểm tra

### Bài 1: Kiểm tra tính ổn định

Đầu vào gồm:

\[
[(5,A),(3,B),(5,C),(3,D)].
\]

Sắp xếp tăng dần theo khóa số. Kết quả nào thể hiện tính ổn định?

**Lời giải.**

\[
[(3,B),(3,D),(5,A),(5,C)].
\]

B phải đứng trước D và A phải đứng trước C như trong đầu vào.

### Bài 2: Insertion sort có ổn định không?

Với insertion sort dịch phần tử khi \(A[j]>x\), thuật toán có ổn định không? Nếu thay bằng \(A[j]\ge x\) thì sao?

**Lời giải.** Dùng dấu lớn hơn nghiêm ngặt thì phần tử mới dừng sau các phần tử bằng khóa, nên ổn định. Dùng lớn hơn hoặc bằng có thể khiến phần tử mới vượt qua các phần tử bằng khóa, nên không còn bảo đảm ổn định.

### Bài 3: Tính tại chỗ

Một thuật toán dùng mảng đầu vào, một biến tạm và ba biến chỉ số, không cấp phát vùng nhớ phụ theo \(n\). Bộ nhớ phụ có bậc nào?

**Lời giải.** Số biến phụ là hằng số, nên \(S_{\text{aux}}(n)=O(1)\). Thuật toán tại chỗ theo định nghĩa nghiêm ngặt nếu không có cấu trúc phụ khác.

### Bài 4: Ngăn xếp đệ quy

Một quicksort dùng phân hoạch tại chỗ nhưng có độ sâu đệ quy tối đa \(n\). Bộ nhớ phụ xấu nhất là bao nhiêu nếu tính cả ngăn xếp?

**Lời giải.** Mỗi lời gọi dùng lượng bộ nhớ hằng số, nhưng có thể có \(n\) lời gọi đồng thời. Bộ nhớ ngăn xếp xấu nhất là \(O(n)\).

### Bài 5: Chi phí so sánh chuỗi

Một thuật toán thực hiện \(O(n\log n)\) phép so sánh. Mỗi so sánh hai chuỗi dài tối đa \(L\) tốn \(O(L)\). Cận thời gian phần so sánh là bao nhiêu?

**Lời giải.**

\[
O(nL\log n).
\]

### Bài 6: Chọn cách sắp xếp bản ghi lớn

Bản ghi có kích thước lớn, khóa nhỏ và bộ nhớ phụ cho phép \(O(n)\). Một cách giảm chi phí di chuyển bản ghi là gì?

**Lời giải.** Tạo mảng chỉ số hoặc tham chiếu, sắp xếp mảng đó theo khóa rồi truy cập bản ghi theo thứ tự mới hoặc áp dụng hoán vị cuối cùng. Cần tính thêm bộ nhớ phụ \(O(n)\).

### Bài 7: Sắp xếp nhiều khóa

Muốn sắp xếp theo thành phố trước, rồi theo họ tên trong từng thành phố bằng hai lượt. Nên thực hiện thứ tự nào nếu cả hai lượt đều dùng thuật toán ổn định?

**Lời giải.** Sắp xếp ổn định theo họ tên trước, sau đó sắp xếp ổn định theo thành phố. Lượt sau nhóm theo thành phố nhưng giữ thứ tự họ tên trong từng nhóm.

### Bài 8: Cận dưới so sánh

Vì sao counting sort không mâu thuẫn với cận dưới \(\Omega(n\log n)\) của sắp xếp dựa trên so sánh?

**Lời giải.** Counting sort khai thác miền khóa số nguyên hữu hạn và đếm trực tiếp số lần xuất hiện, không chỉ dựa trên các phép so sánh cặp. Vì vậy nó nằm ngoài mô hình áp dụng cận dưới cây quyết định so sánh.

## 17. Kết luận

Tính ổn định, tính tại chỗ và chi phí so sánh khóa mô tả ba khía cạnh khác nhau của thuật toán sắp xếp. Tính ổn định bảo toàn thứ tự đầu vào giữa các phần tử tương đương theo comparator. Tính tại chỗ giới hạn bộ nhớ phụ và cần nêu rõ có tính ngăn xếp đệ quy hay không. Chi phí so sánh cần được đánh giá cùng số lần di chuyển vì bản ghi lớn hoặc comparator đắt có thể chi phối thời gian.

Insertion sort là ví dụ ổn định và tại chỗ, nhưng có thời gian xấu nhất bậc hai. Heapsort tại chỗ và có cận xấu nhất \(O(n\log n)\), nhưng không ổn định. Merge sort trên mảng thường ổn định và có thời gian \(O(n\log n)\), đổi lại cần bộ nhớ phụ tuyến tính. Counting sort và radix sort khai thác cấu trúc miền khóa để tránh mô hình so sánh tổng quát.

Khi lựa chọn thuật toán, hãy xác định trước yêu cầu về thứ tự của khóa bằng nhau, giới hạn bộ nhớ, kích thước bản ghi, chi phí comparator và số lần ghi dữ liệu. Sau đó mới so sánh các cận thời gian. Một mô hình tách riêng phép so sánh, di chuyển và bộ nhớ phụ sẽ giúp quyết định phù hợp hơn với workload thực tế.
