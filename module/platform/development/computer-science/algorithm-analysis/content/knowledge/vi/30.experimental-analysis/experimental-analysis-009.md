# Đếm phép so sánh, lần cấp phát hoặc truy cập dữ liệu

Phân tích thực nghiệm không chỉ đo thời gian chạy. Ta còn có thể đếm những hoạt động tạo ra chi phí: phép so sánh, lần cấp phát bộ nhớ, lần đọc và ghi dữ liệu. Các bộ đếm này giúp giải thích vì sao hai thuật toán có thời gian khác nhau, kiểm tra dự đoán từ mô hình độ phức tạp và tìm nút thắt trong triển khai.

Một con số chỉ có ý nghĩa khi ta nói rõ đang đếm điều gì. Phép so sánh khóa khác với phép kiểm tra điều kiện vòng lặp; lần đọc phần tử trong mã nguồn khác với lần đọc từ RAM; lần cấp phát vùng nhớ khác với số byte đang được giữ đồng thời.

Bài học này xây dựng mô hình đếm thao tác, minh họa cách đo bằng bộ đếm trong mã, phân biệt truy cập logic với hoạt động của cache và bộ nhớ vật lý, rồi hướng dẫn cách diễn giải dữ liệu theo kích thước đầu vào.

## 1. Vì sao đếm thao tác ngoài đo thời gian?

Thời gian chạy chịu ảnh hưởng của nhiều yếu tố ngoài thuật toán: CPU, cache, hệ điều hành, trình biên dịch, bộ cấp phát bộ nhớ, tải hệ thống và dữ liệu đầu vào. Hai lần chạy cùng mã có thể cho thời gian khác nhau.

Bộ đếm thao tác bổ sung một góc nhìn khác. Thay vì chỉ hỏi “chạy mất bao lâu?”, ta hỏi:

- Thuật toán thực hiện bao nhiêu phép so sánh khóa dữ liệu?
- Nó tạo bao nhiêu vùng nhớ hoặc cấu trúc dữ liệu?
- Nó đọc và ghi bao nhiêu phần tử?
- Số thao tác tăng thế nào khi \(n\) tăng?
- Loại thao tác nào chiếm ưu thế trong từng trường hợp?

Nếu thuật toán A dùng ít phép so sánh hơn thuật toán B nhưng chạy chậm hơn, có thể A thực hiện nhiều lần truy cập bộ nhớ kém cục bộ, cấp phát nhiều đối tượng nhỏ hoặc chịu chi phí điều khiển lớn hơn. Đếm thao tác giúp hình thành giả thuyết để kiểm tra.

## 2. Bắt đầu bằng một mô hình chi phí rõ ràng

Trước khi đo, hãy định nghĩa tập thao tác được tính. Ví dụ, với thuật toán sắp xếp:

| Bộ đếm | Định nghĩa cần công bố |
|---|---|
| \(C(n)\) | Số phép so sánh giữa hai khóa dữ liệu |
| \(R(n)\) | Số lần đọc phần tử từ mảng |
| \(W(n)\) | Số lần ghi phần tử vào mảng |
| \(A(n)\) | Số lần tạo vùng đệm hoặc cấu trúc dữ liệu được theo dõi |
| \(B(n)\) | Tổng số byte được yêu cầu cấp phát trong phạm vi theo dõi |
| \(P(n)\) | Số byte bộ nhớ đang sống cực đại trong quá trình chạy |

Các đại lượng này không thể thay thế cho nhau. Số lần cấp phát \(A(n)\) có thể nhỏ nhưng mỗi lần cấp phát rất lớn; ngược lại, nhiều lần cấp phát nhỏ có thể tạo áp lực đáng kể lên bộ cấp phát.

Một mô hình đơn giản cho tổng chi phí có thể là:

\[
T(n)\approx
c_C C(n)+c_R R(n)+c_W W(n)+c_A A(n)+T_{\mathrm{khác}}(n),
\]

trong đó mỗi \(c\) biểu diễn chi phí trung bình của loại thao tác tương ứng trong môi trường đang xét. Đây là mô hình giải thích gần đúng; các chi phí có thể phụ thuộc cache, nhánh, song song và trạng thái hệ thống, nên không nhất thiết cộng tuyến tính chính xác.

Mô hình phải nhất quán giữa các thuật toán được so sánh. Nếu một thuật toán đếm phép so sánh khóa còn thuật toán khác đếm cả kiểm tra chỉ số, hai con số không cùng đơn vị.

## 3. Phân biệt phép so sánh khóa và phép kiểm tra điều khiển

Trong một vòng lặp:

~~~python
while j >= 0 and key < values[j]:
    j -= 1
~~~

có ít nhất hai loại phép kiểm tra:

- Điều kiện chỉ số j >= 0.
- Điều kiện key < values[j], là so sánh hai khóa dữ liệu và chỉ được thực hiện khi vế trái của and đúng.

Nếu mục tiêu là đếm phép so sánh khóa, không nên gộp kiểm tra chỉ số vào bộ đếm đó. Nếu mục tiêu là đếm tất cả phép so sánh điều khiển, phải định nghĩa thêm bộ đếm riêng.

Đếm đúng theo ngữ nghĩa giúp giải thích kết quả. Chẳng hạn, hai thuật toán có thể dùng cùng số phép so sánh khóa nhưng số lần kiểm tra điều kiện vòng lặp khác nhau.

## 4. Ví dụ: đếm so sánh, đọc và ghi trong Insertion Sort

Insertion Sort xây dựng đoạn đã sắp xếp từ trái sang phải. Mỗi bước lấy một khóa và dịch các phần tử lớn hơn sang phải để tạo vị trí chèn.

Đoạn mã sau theo dõi ba loại thao tác: so sánh khóa, đọc phần tử mảng và ghi phần tử mảng. Bộ đếm chỉ phản ánh các thao tác đi qua lớp MeteredArray và hàm less_key.

~~~python
class Counters:
    def __init__(self):
        self.key_comparisons = 0
        self.array_reads = 0
        self.array_writes = 0
        self.buffer_allocations = 0


class MeteredArray:
    def __init__(self, values, counters):
        self._data = list(values)
        self._counters = counters
        # Đếm một lần tạo backing buffer do ví dụ chủ động theo dõi.
        counters.buffer_allocations += 1

    def __len__(self):
        return len(self._data)

    def __getitem__(self, index):
        self._counters.array_reads += 1
        return self._data[index]

    def __setitem__(self, index, value):
        self._counters.array_writes += 1
        self._data[index] = value

    def result(self):
        self._counters.buffer_allocations += 1
        return list(self._data)


def less_key(x, y, counters):
    counters.key_comparisons += 1
    return x < y


def insertion_sort_measured(values):
    counters = Counters()
    a = MeteredArray(values, counters)

    for i in range(1, len(a)):
        key = a[i]
        j = i - 1

        while j >= 0 and less_key(key, a[j], counters):
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = key

    return a.result(), counters
~~~

Lớp bọc làm rõ vị trí phát sinh đọc và ghi. Bộ đếm cấp phát ghi nhận hai backing buffer do ví dụ chủ động theo dõi: bản sao đầu vào trong hàm khởi tạo và bản sao kết quả trong phương thức result. Nó không đếm các đối tượng Python phụ trợ hoặc mọi vùng nhớ mà runtime có thể cấp phát.

Với dãy gồm các giá trị 4, 3, 2, 1, số phép so sánh khóa là:

\[
1+2+3=6.
\]

Mỗi khóa mới phải so sánh với tất cả phần tử đứng trước nó. Trong ví dụ này, các lần dịch và lần ghi khóa trở lại mảng tạo ra tổng cộng 9 lần ghi. Số lần đọc mảng là 15: ba lần đọc khóa mới, sáu lần đọc phần tử trong phép so sánh và sáu lần đọc lại phần tử để dịch sang phải.

Đối với dãy đã tăng gồm các giá trị 1, 2, 3, 4, mỗi bước chỉ cần một so sánh khóa. Thuật toán vẫn ghi khóa vào vị trí của nó trong mã ví dụ, nên số lần ghi là 3 dù không có phần tử nào cần dịch. Điều này cho thấy phải đếm đúng hành vi của triển khai đang đo, không suy ra bộ đếm chỉ từ tên thuật toán.

## 5. Kiểm tra bộ đếm bằng các trường hợp có thể dự đoán

Trước khi dùng bộ đếm để so sánh thuật toán, hãy kiểm tra bằng đầu vào nhỏ mà kết quả có thể tính bằng tay.

Với Insertion Sort ở ví dụ trên:

| Đầu vào | So sánh khóa | Đọc mảng | Ghi mảng |
|---|---:|---:|---:|
| Một phần tử | 0 | 0 | 0 |
| Dãy tăng 1, 2, 3, 4 | 3 | 6 | 3 |
| Dãy giảm 4, 3, 2, 1 | 6 | 15 | 9 |

Bảng dùng đúng cách đếm của đoạn mã: mỗi lần truy cập qua phương thức __getitem__ được tính một lần đọc; mỗi lần gán qua phương thức __setitem__ được tính một lần ghi; chỉ hàm less_key tăng bộ đếm so sánh khóa.

Các kiểm tra này phát hiện lỗi thường gặp như tăng bộ đếm trước khi phép so sánh thực sự xảy ra, bỏ sót lần đọc ở vế phải hoặc đếm một lần truy cập hai lần.

## 6. Đếm số lần cấp phát khác với đo bộ nhớ

Khi nói “thuật toán cấp phát 100 lần”, ta đang đếm số sự kiện tạo vùng nhớ trong một phạm vi cụ thể. Khi nói “thuật toán dùng 20 MB”, ta đang nói về lượng bộ nhớ tại một thời điểm hoặc tổng lượng byte được cấp phát, tùy định nghĩa.

Cần phân biệt ít nhất ba chỉ số:

- **Số lần cấp phát:** số yêu cầu tạo vùng nhớ được ghi nhận.
- **Tổng byte cấp phát:** tổng kích thước của các yêu cầu cấp phát, kể cả vùng nhớ sau đó được giải phóng.
- **Bộ nhớ sống cực đại (peak live memory):** lượng bộ nhớ còn được giữ đồng thời tại thời điểm sử dụng cao nhất.

Ví dụ, một chương trình cấp phát rồi giải phóng một bộ đệm 1 MB một nghìn lần có thể có tổng lượng cấp phát khoảng 1 GB, nhưng bộ nhớ sống cực đại do các bộ đệm đó chiếm có thể chỉ khoảng 1 MB cộng phần phụ trợ.

Ngược lại, một chương trình cấp phát một mảng 100 MB một lần có số lần cấp phát thấp nhưng bộ nhớ sống cực đại lớn.

Khi đo, cần ghi rõ phạm vi: chỉ bộ đệm thuật toán tạo ra, tất cả yêu cầu của allocator, hay toàn bộ tiến trình.

## 7. Theo dõi cấp phát trong các ngôn ngữ khác nhau

Trong C hoặc C++, có thể đếm yêu cầu cấp phát bằng allocator tùy chỉnh, bộ cấp phát được truyền vào container hoặc lớp bọc quanh các hàm cấp phát. Cần xác định có tính cả cấp phát nội bộ của thư viện hay không.

Trong Python, tracemalloc hữu ích để theo dõi dấu vết cấp phát bộ nhớ Python và so sánh snapshot hoặc mức sử dụng đỉnh. Tuy nhiên, nó không phải bộ đếm phổ quát cho mọi lần cấp phát ở native extension, allocator của hệ điều hành hay thiết bị ngoại vi.

Ví dụ theo dõi bộ nhớ đỉnh:

~~~python
import tracemalloc

tracemalloc.start()

# Chạy phần thuật toán cần đo tại đây.

current_bytes, peak_bytes = tracemalloc.get_traced_memory()
print("current bytes:", current_bytes)
print("peak bytes:", peak_bytes)

tracemalloc.stop()
~~~

Đoạn mã trên đo byte đang được tracemalloc theo dõi, không cho biết chính xác số lần gọi hàm cấp phát bộ nhớ cấp thấp hay tổng số byte mọi thành phần tiến trình đã yêu cầu.

Nếu cần số lần cấp phát chính xác ở tầng allocator, phải dùng công cụ hoặc allocator có khả năng ghi nhận sự kiện đó. Khi báo cáo, ghi tên công cụ và phạm vi mà nó quan sát.

## 8. Truy cập dữ liệu ở mức chương trình

Ở mức mã nguồn, một lần truy cập dữ liệu có thể được định nghĩa là một lần đọc hoặc ghi một phần tử trong cấu trúc dữ liệu. Ví dụ:

~~~python
x = a[i]       # một lần đọc phần tử
a[j] = x       # một lần ghi phần tử
~~~

Nếu một phần tử được đọc nhiều lần, mỗi lần có thể được tính riêng. Bộ đếm logic này giúp mô tả thuật toán độc lập với việc phần tử có đang nằm trong cache hay không.

Đối với thuật toán trên mảng, có thể tách đọc phần tử, ghi phần tử, truy cập chỉ số hoặc metadata và truy cập cấu trúc phụ trợ như bảng băm, cây hoặc heap.

Đối với đồ thị, có thể đếm số lần đọc danh sách kề, số cạnh được duyệt và số lần cập nhật nhãn. Đối với thuật toán trên chuỗi, có thể đếm số lần đọc ký tự hoặc so sánh ký tự.

Đơn vị truy cập phải phù hợp với cấu trúc dữ liệu. Một lần truy cập một nút cây có thể kéo theo nhiều lần đọc trường; một lần duyệt cạnh trong danh sách kề có thể bao gồm đọc chỉ số đỉnh và đọc metadata.

## 9. Truy cập logic khác với cache miss và truy cập RAM

Một lần đọc phần tử trong mã nguồn không nhất thiết gây một lần đọc từ RAM.

CPU thường truy cập dữ liệu qua nhiều tầng: thanh ghi, cache L1, cache L2, cache L3 hoặc cache dùng chung, rồi bộ nhớ chính (RAM).

Nếu dữ liệu đã có trong cache, một lần đọc logic có thể không cần truy cập RAM. Ngược lại, một cache miss có thể kéo cả một cache line gồm nhiều byte vào cache, không chỉ một phần tử được yêu cầu.

Vì thế, cần phân biệt:

| Chỉ số | Nó đo gì? |
|---|---|
| Logical reads/writes | Số lần mã chương trình yêu cầu đọc/ghi theo mô hình đã định nghĩa |
| Cache references | Các sự kiện truy cập cache được bộ đếm phần cứng ghi nhận |
| Cache misses | Các truy cập không tìm thấy dữ liệu ở cấp cache được đo |
| Memory traffic | Lượng dữ liệu truyền giữa cache và bộ nhớ ở tầng được xét |
| Page faults | Sự kiện trang nhớ không có trong trạng thái ánh xạ cần thiết và phải được xử lý |

Một chương trình có nhiều lần đọc logic nhưng dữ liệu liên tục nằm trong cache có thể chạy nhanh hơn chương trình có ít lần đọc nhưng truy cập ngẫu nhiên gây nhiều cache miss.

Các bộ đếm phần cứng phụ thuộc kiến trúc CPU, hệ điều hành và cách công cụ ánh xạ sự kiện. Khi so sánh giữa máy khác nhau, không nên coi tên một sự kiện PMU là cùng một định nghĩa vật lý nếu tài liệu phần cứng không bảo đảm điều đó.

## 10. Tính cục bộ dữ liệu và số lần truy cập

Hai thuật toán có cùng số lần truy cập logic vẫn có thể có thời gian khác nhau do cách bố trí truy cập.

**Tính cục bộ không gian (spatial locality):** truy cập các địa chỉ gần nhau. Khi đọc một phần tử, cache line chứa các phần tử lân cận có thể được nạp cùng lúc.

**Tính cục bộ thời gian (temporal locality):** truy cập lại dữ liệu vừa được dùng. Dữ liệu còn trong cache có thể được phục vụ nhanh hơn.

Ví dụ, duyệt mảng tuần tự thường tận dụng tính cục bộ không gian. Duyệt danh sách liên kết với các nút nằm rải rác trong bộ nhớ có thể gây nhiều cache miss hơn, dù cả hai đều thăm \(n\) phần tử.

Đếm truy cập logic cho biết số yêu cầu ở mức thuật toán; đo cache miss và thời gian giúp đánh giá ảnh hưởng của tính cục bộ trên máy cụ thể.

## 11. Đưa bộ đếm về dạng hàm theo n

Để phân tích tăng trưởng, chạy thuật toán với nhiều kích thước đầu vào \(n\) và ghi các hàm đếm:

\[
C(n),\quad R(n),\quad W(n),\quad A(n).
\]

Ví dụ, với Insertion Sort trên đầu vào đảo ngược có các khóa phân biệt:

\[
C(n)=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Số lần dịch phần tử cũng là:

\[
\frac{n(n-1)}{2}.
\]

Vì thế số lần ghi tăng bậc hai, cộng thêm một lần ghi khóa cho mỗi vòng ngoài. Trên đầu vào đã sắp xếp, số so sánh khóa chỉ là \(n-1=\Theta(n)\), nhưng số lần ghi trong phiên bản mã trên vẫn là \(n-1\).

Bảng dưới minh họa số so sánh khóa lý thuyết:

| n | Đã sắp xếp | Đảo ngược |
|---:|---:|---:|
| 10 | 9 | 45 |
| 20 | 19 | 190 |
| 40 | 39 | 780 |
| 80 | 79 | 3.160 |

Khi \(n\) tăng gấp đôi, số so sánh trong trường hợp đảo ngược xấp xỉ tăng gấp bốn, phù hợp với \(O(n^2)\). Trường hợp đã sắp xếp tăng gần gấp đôi, phù hợp với \(O(n)\).

## 12. Chuẩn hóa và so sánh giữa các kích thước

Một cách kiểm tra giả thuyết tăng trưởng là chia bộ đếm cho hàm dự đoán:

- Nếu dự đoán \(C(n)=\Theta(n)\), xem \(C(n)/n\).
- Nếu dự đoán \(C(n)=\Theta(n\log n)\), xem \(C(n)/(n\log n)\).
- Nếu dự đoán \(C(n)=\Theta(n^2)\), xem \(C(n)/n^2\).

Nếu tỷ số tiến đến một vùng tương đối ổn định khi \(n\) tăng, dữ liệu có thể phù hợp với giả thuyết. Tuy nhiên, một số kích thước nhỏ không đủ chứng minh bậc tiệm cận.

Có thể so sánh hai kích thước:

\[
r=\frac{C(2n)}{C(n)}.
\]

Với hàm tuyến tính, \(r\) thường gần 2; với hàm bậc hai, gần 4; với \(n\log n\), gần:

\[
\frac{2n\log(2n)}{n\log n}
=
2\left(1+\frac{1}{\log_2 n}\right)
\]

nếu dùng log cơ số 2. Tỷ số thực nghiệm còn chịu ảnh hưởng của trường hợp đầu vào và các thành phần chi phí bậc thấp.

## 13. Đếm thao tác trong thuật toán đệ quy

Với thuật toán đệ quy, bộ đếm nên được chia sẻ giữa các lời gọi hoặc được kết hợp từ kết quả của từng lời gọi.

Ví dụ, Merge Sort có thể đếm số so sánh khi trộn hai nửa, số phần tử được đọc từ hai nửa, số lần ghi vào mảng kết quả, số lần tạo mảng phụ và số lời gọi đệ quy.

Nếu mỗi lời gọi tạo một mảng phụ có kích thước theo đoạn đang xử lý, số lần cấp phát có thể tăng theo số nút trong cây đệ quy, trong khi tổng byte được cấp phát qua toàn bộ quá trình có thể lớn hơn bộ nhớ sống cực đại.

Cần phân biệt **tổng lượng cấp phát trong suốt quá trình** với **bộ nhớ đồng thời đang sống**. Đệ quy có thể giữ nhiều vùng nhớ của các lời gọi cha trong khi xử lý lời gọi con; đo peak memory cần tính phần chồng lấp này.

## 14. Đếm thao tác trong thuật toán song song

Trong thuật toán song song, tổng số thao tác và thời gian hoàn tất là hai đại lượng khác nhau.

- **Work** \(W(n)\): tổng số thao tác mà tất cả luồng hoặc bộ xử lý thực hiện.
- **Span** \(S(n)\): độ dài đường phụ thuộc tuần tự dài nhất.
- **Elapsed time**: thời gian thực tế trên số bộ xử lý và môi trường cụ thể.

Nếu có \(p\) bộ xử lý, một cận lý tưởng thường được biểu diễn:

\[
T_p(n)\ge\max\left(\frac{W(n)}{p},S(n)\right).
\]

Đây là cận dưới trong mô hình work-span lý tưởng; thời gian thực còn có overhead lập lịch, đồng bộ, giao tiếp và tranh chấp bộ nhớ.

Bộ đếm dùng chung có thể tạo tranh chấp và làm thay đổi hiệu năng. Trong đo song song, có thể dùng bộ đếm riêng cho từng worker rồi cộng sau khi hoàn thành. Cần bảo đảm việc cộng không làm mất cập nhật và việc thu thập số liệu không trở thành nút thắt.

## 15. Chi phí của instrumentation

Để đếm thao tác, ta thường chèn lệnh tăng bộ đếm vào chương trình. Những lệnh này cũng tiêu tốn thời gian và có thể làm thay đổi hành vi được đo.

Các nguồn overhead:

- Mỗi lần đọc/ghi phải đi qua lớp bọc hoặc hàm theo dõi.
- Bộ đếm phải được cập nhật và lưu trữ.
- Bộ đếm dùng chung trong chương trình song song có thể cần khóa hoặc phép toán atomic.
- Việc ghi log từng sự kiện có thể tạo lượng I/O lớn.
- Lớp bọc làm thay đổi bố trí đối tượng và tính cục bộ cache.

Vì vậy, nên tách hai mục tiêu:

1. Chạy phiên bản instrumented để đếm thao tác.
2. Chạy phiên bản ít hoặc không instrumentation để đo thời gian thực tế.

Không nên lấy thời gian của bản có bộ đếm làm thời gian gốc của thuật toán mà không đánh giá overhead. Nếu cần so sánh thời gian instrumented, phải dùng cùng cách instrumentation cho mọi thuật toán và nêu rõ giới hạn.

## 16. Quy trình đo và báo cáo

Một quy trình thực nghiệm có thể tái lập:

1. **Chọn mô hình:** quyết định đếm so sánh khóa, đọc/ghi, cấp phát, byte hay cache miss.
2. **Định nghĩa phạm vi:** nói rõ có tính tiền xử lý, đọc đầu vào và tạo cấu trúc dữ liệu ban đầu hay không.
3. **Cài bộ đếm:** đặt bộ đếm đúng tại nơi thao tác xảy ra.
4. **Kiểm tra bằng ví dụ nhỏ:** tính tay vài trường hợp để xác minh bộ đếm.
5. **Tạo đầu vào có kiểm soát:** gồm trường hợp tốt, xấu, ngẫu nhiên và dữ liệu có cấu trúc.
6. **Chạy nhiều kích thước:** ghi lại \(n\) và từng bộ đếm.
7. **Lặp lại khi có ngẫu nhiên:** lưu seed và quy trình sinh dữ liệu.
8. **Đo thời gian riêng:** dùng đồng hồ đơn điệu và nhiều lần lặp phù hợp.
9. **Chuẩn hóa:** xem \(C(n)/n\), \(C(n)/n^2\) hoặc tỷ số \(C(2n)/C(n)\) theo giả thuyết.
10. **Báo cáo môi trường:** CPU, bộ nhớ, hệ điều hành, trình biên dịch/runtime và phiên bản công cụ.
11. **Nêu overhead:** cho biết bộ đếm có làm thay đổi mã hoặc thời gian đáng kể không.
12. **Giữ dữ liệu thô:** lưu từng lần đo để có thể kiểm tra lại.

Một bảng báo cáo tối thiểu có thể có dạng:

| Thuật toán | n | So sánh | Đọc | Ghi | Cấp phát | Thời gian |
|---|---:|---:|---:|---:|---:|---:|
| A | 1.000 | ... | ... | ... | ... | ... |
| A | 2.000 | ... | ... | ... | ... | ... |
| B | 1.000 | ... | ... | ... | ... | ... |
| B | 2.000 | ... | ... | ... | ... | ... |

Các ô phải lấy từ phép đo thực tế. Không điền số giả định vào báo cáo rồi trình bày như dữ liệu đã chạy.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Một lần đọc trong mã luôn là một lần đọc RAM. | Đó là truy cập logic; dữ liệu có thể được phục vụ từ cache hoặc thanh ghi. |
| Ít phép so sánh hơn luôn có nghĩa chạy nhanh hơn. | Truy cập bộ nhớ, nhánh, cấp phát và chi phí điều khiển cũng ảnh hưởng thời gian. |
| Số lần cấp phát bằng lượng bộ nhớ sử dụng. | Cần phân biệt số sự kiện, tổng byte cấp phát và bộ nhớ sống cực đại. |
| tracemalloc đếm mọi cấp phát của tiến trình. | Nó theo dõi các khối cấp phát Python trong phạm vi hỗ trợ, không phải mọi allocator/native allocation. |
| Bộ đếm instrumentation không ảnh hưởng chương trình. | Lệnh đếm có overhead và có thể thay đổi cache, lịch chạy hoặc tranh chấp. |
| Hai thuật toán có cùng số truy cập logic thì có cùng chi phí bộ nhớ. | Mẫu truy cập và tính cục bộ có thể làm cache miss và memory traffic khác nhau. |
| Tổng work song song bằng thời gian hoàn tất. | Work là tổng thao tác; thời gian còn phụ thuộc span, số bộ xử lý và overhead. |
| Một bảng số liệu nhỏ chứng minh độ phức tạp tiệm cận. | Số liệu hỗ trợ hoặc bác bỏ giả thuyết trong miền đo, nhưng không thay thế chứng minh. |
| Có thể cộng các bộ đếm khác đơn vị thành một con số duy nhất. | Chỉ cộng khi có mô hình trọng số và giả định chi phí rõ ràng. |

Đếm phép so sánh, cấp phát và truy cập dữ liệu giúp giải thích cấu trúc chi phí của thuật toán bên cạnh thời gian chạy. Để số liệu có ý nghĩa, cần định nghĩa chính xác từng đơn vị, kiểm tra bộ đếm bằng trường hợp nhỏ, tách truy cập logic khỏi cache/RAM và phân biệt số lần cấp phát với bộ nhớ đỉnh. Cuối cùng, hãy báo cáo bộ đếm theo nhiều kích thước và kiểu đầu vào, đo thời gian riêng với instrumentation được kiểm soát, rồi đối chiếu xu hướng thực nghiệm với mô hình lý thuyết.
