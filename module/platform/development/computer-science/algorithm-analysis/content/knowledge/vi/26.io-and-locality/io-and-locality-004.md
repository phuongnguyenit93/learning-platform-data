# Cận I/O cho sắp xếp và giả định của mô hình

Khi dữ liệu lớn hơn bộ nhớ chính, chi phí nổi bật của thuật toán có thể là đưa dữ liệu giữa bộ nhớ chính và thiết bị lưu trữ. Một thuật toán sắp xếp có `O(N log N)` phép so sánh vẫn có thể chạy chậm nếu truy cập đĩa ngẫu nhiên hoặc phải đọc dữ liệu qua quá nhiều lượt. Mô hình bộ nhớ ngoài (*external-memory model*), còn gọi là mô hình I/O, đo số lần truyền khối dữ liệu giữa bộ nhớ chính và bộ nhớ ngoài.

Gọi `N` là số bản ghi cần sắp xếp, `M` là dung lượng bộ nhớ chính tính theo số từ hoặc bản ghi, và `B` là số từ hoặc bản ghi trong một khối I/O. Một lần đọc hoặc ghi khối chuyển tối đa `B` đơn vị dữ liệu. Quét tuần tự `N` phần tử cần `Θ(N/B)` lần truyền khối, nhưng sắp xếp tổng quát trong mô hình so sánh cần nhiều hơn một lượt quét:

\[
\boxed{Sort(N)=\Theta\left(\frac NB\log_{M/B}\frac NB\right)}
\]

trong miền `N` lớn hơn `M`, theo mô hình so sánh ngoài bộ nhớ chuẩn và các giả định thích hợp. Cận này được đạt bởi các thuật toán trộn ngoài bộ nhớ. Bài học này định nghĩa mô hình, suy ra cận quét, xây dựng External Merge Sort, giải thích cận dưới sắp xếp và nêu rõ những giả định khiến công thức có hiệu lực.

## 1. Vì sao cần mô hình I/O?

Trong mô hình RAM, ta thường đếm phép toán trên dữ liệu đang nằm trong bộ nhớ chính. Cách nhìn đó chưa phản ánh đầy đủ một chương trình xử lý tệp dữ liệu lớn hơn RAM.

Ví dụ, sắp xếp một tệp có hàng tỷ bản ghi có thể cần:

- Đọc bản ghi từ đĩa vào bộ nhớ.
- Sắp xếp các phần dữ liệu vừa với RAM.
- Ghi các đoạn đã sắp xếp ra tệp tạm.
- Đọc lại các đoạn và trộn chúng thành kết quả cuối.

Nếu thiết kế thuật toán khiến mỗi lần cần một bản ghi lại phải truy cập một vị trí đĩa xa, chi phí định vị và độ trễ có thể lớn hơn nhiều so với quét tuần tự theo khối. Vì vậy, số phép so sánh không đủ để dự đoán thời gian thực tế.

Mô hình I/O tách riêng chi phí truyền dữ liệu khỏi công việc tính toán khi dữ liệu đã ở trong RAM. Nó giúp so sánh các thuật toán theo số khối phải đọc/ghi và mức độ tận dụng tính cục bộ.

## 2. Mô hình bộ nhớ ngoài

Mô hình hai mức có hai vùng lưu trữ:

- **Bộ nhớ chính:** dung lượng `M` từ hoặc bản ghi, truy cập nhanh.
- **Bộ nhớ ngoài:** dung lượng lớn hơn nhiều, được truyền theo các khối có `B` từ hoặc bản ghi.

Một thao tác I/O đọc hoặc ghi một khối gồm tối đa `B` đơn vị dữ liệu. Thuật toán có thể thực hiện tính toán trên dữ liệu đang ở bộ nhớ chính; số lần truyền khối là đại lượng được tính.

Các ký hiệu:

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| `N` | Số bản ghi cần xử lý | Bản ghi |
| `M` | Dung lượng RAM khả dụng cho thuật toán | Từ/bản ghi |
| `B` | Số từ/bản ghi trong một khối I/O | Từ/bản ghi mỗi khối |
| `M/B` | Số khối có thể chứa trong RAM | Khối |
| `Q(N)` | Số lần truyền khối của thuật toán | I/O |

Để phép chia `M/B` có ý nghĩa, `M` và `B` phải được đo cùng một đơn vị. Nếu bản ghi có độ dài thay đổi, ta cần quy đổi sang số từ hoặc byte và nêu rõ kích thước bản ghi giả định.

### 2.1. Các giả định cơ bản

Mô hình chuẩn thường giả định:

1. Dữ liệu đầu vào và kết quả nằm trong bộ nhớ ngoài.
2. Bộ nhớ chính chứa tối đa `M` đơn vị dữ liệu tại một thời điểm.
3. I/O chuyển dữ liệu theo khối `B` đơn vị.
4. Thuật toán có thể truy cập các đơn vị trong RAM với chi phí không được tính vào số I/O.
5. Chi phí chính được đo là số khối đọc/ghi; chi phí CPU có thể được phân tích riêng.

Mô hình này trừu tượng hóa thiết bị thật. Nó không trực tiếp tính thời gian seek, độ trễ mạng, nén, hàng đợi I/O hay khác biệt giữa đọc tuần tự và đọc ngẫu nhiên. Những yếu tố đó cần được xem xét khi chuyển kết quả lý thuyết sang triển khai.

## 3. Cận I/O cho một lượt quét

Nếu thuật toán cần đọc `N` phần tử tuần tự và mỗi lần đọc lấy được `B` phần tử, số khối cần đọc ít nhất là:

\[
\left\lceil\frac NB\right\rceil.
\]

Do đó, chi phí quét tuần tự:

\[
\boxed{Scan(N)=\Theta\left(1+\frac NB\right).}
\]

Số hạng `1` xử lý trường hợp kích thước nhỏ hơn một khối. Khi `N` lớn hơn nhiều so với `B`, ta thường viết `Θ(N/B)`.

Nếu thuật toán đọc toàn bộ đầu vào một lần và ghi toàn bộ kết quả một lần, tổng I/O tối thiểu theo kích thước dữ liệu là:

\[
\Omega\left(\frac NB+\frac NB\right)
=\Omega\left(\frac NB\right).
\]

Đây chỉ là cận quét. Nó chưa phản ánh công việc cần thiết để sắp xếp các bản ghi theo thứ tự tùy ý.

## 4. Vì sao sắp xếp cần nhiều hơn một lượt quét?

Quét tuần tự có thể đọc từng bản ghi và ghi lại theo đúng thứ tự đã gặp. Nhưng sắp xếp phải đưa các bản ghi về thứ tự khóa, và một bản ghi ở cuối tệp có thể cần đứng trước bản ghi ở đầu.

Khi `N>M`, toàn bộ dữ liệu không thể cùng nằm trong RAM. Thuật toán phải tạo các phần đã sắp xếp, lưu chúng ra ngoài, rồi kết hợp nhiều phần thành các đoạn lớn hơn. Mỗi lượt trộn làm tăng kích thước các run đã sắp xếp, nhưng để tạo một run lớn hơn, thuật toán phải đọc các run cũ và ghi run mới.

Trong mô hình so sánh ngoài bộ nhớ chuẩn, cận I/O cho sắp xếp là:

\[
\boxed{Sort(N)=\Theta\left(\frac NB\log_{M/B}\frac NB\right)}
\]

cho miền dữ liệu lớn hơn bộ nhớ chính, với `M/B` đủ lớn để thực hiện trộn nhiều nhánh. Khi `N≤M`, ta có thể sắp xếp trong RAM sau khi đọc dữ liệu, nên I/O chỉ cần `Θ(N/B)` để đọc và ghi kết quả.

Một cách viết gọn cho cả hai miền là:

\[
Sort(N)=\begin{cases}
\Theta(N/B),&N\le M,\\
\Theta((N/B)\log_{M/B}(N/B)),&N>M,
\end{cases}
\]

với các hằng số và trường hợp biên được hiểu theo mô hình I/O đã chọn.

## 5. External Merge Sort: sắp xếp các run ban đầu

External Merge Sort tận dụng việc sắp xếp một phần dữ liệu vừa với RAM, sau đó trộn nhiều run theo khối.

### 5.1. Tạo run ban đầu

Chia tệp đầu vào thành các đoạn có tối đa `M` bản ghi. Với mỗi đoạn:

1. Đọc đoạn vào RAM.
2. Sắp xếp đoạn bằng một thuật toán nội bộ như Merge Sort hoặc Quicksort.
3. Ghi đoạn đã sắp xếp ra một run trên bộ nhớ ngoài.

Số run ban đầu xấp xỉ:

\[
R_0=\left\lceil\frac NM\right\rceil.
\]

Đọc toàn bộ dữ liệu và ghi các run ban đầu tốn khoảng `2N/B` I/O, bỏ qua phần làm tròn.

### 5.2. Trộn nhiều run cùng lúc

RAM có thể chứa khoảng `M/B` khối. Ta dành một khối đệm cho mỗi run đầu vào và một khối cho đầu ra. Vì vậy số run có thể trộn cùng lúc là xấp xỉ:

\[
k=\left\lfloor\frac MB\right\rfloor-1.
\]

Trong thực tế, có thể dành thêm bộ nhớ cho heap hoặc cấu trúc chọn phần tử nhỏ nhất, nên `k` là một cận xấp xỉ.

Quá trình trộn:

1. Đọc một khối đầu tiên từ mỗi run vào bộ đệm.
2. Dùng heap hoặc cấu trúc tương đương để chọn bản ghi nhỏ nhất trong các đầu run.
3. Ghi bản ghi đó vào bộ đệm đầu ra.
4. Khi một bộ đệm đầu vào hết, đọc khối tiếp theo của run tương ứng.
5. Khi bộ đệm đầu ra đầy, ghi cả khối ra tệp kết quả.

Mã giả khái quát:

```text
K_WAY_MERGE(runs, k):
    load one block from each of up to k runs
    initialize a min-heap with the first record of each run

    while heap is not empty:
        (record, run_id) = extract_min(heap)
        append record to output buffer

        if output buffer is full:
            write output block

        if run_id has another record:
            fetch it when its input block is exhausted
            insert next record from run_id into heap

    write remaining output buffer
```

Mỗi vòng trộn đọc `N` bản ghi và ghi `N` bản ghi, nên tốn `Θ(N/B)` I/O. Công việc heap và so sánh được tính riêng trong mô hình CPU.

## 6. Số lượt trộn và cận trên I/O

Mỗi lượt trộn có thể kết hợp khoảng `k=Θ(M/B)` run thành một run lớn hơn. Số run giảm theo hệ số gần `M/B` sau mỗi lượt.

Nếu ban đầu có `R₀≈N/M` run, số lượt trộn là xấp xỉ:

\[
P=\left\lceil\log_{M/B}\frac NM\right\rceil.
\]

Mỗi lượt đọc và ghi toàn bộ dữ liệu, nên tổng I/O là:

\[
Q(N)=O\left(\frac NB\left(1+\log_{M/B}\frac NM\right)\right).
\]

Trong miền `N>M` và với các tham số lớn, biểu thức này tương đương về bậc với dạng thường dùng:

\[
\boxed{Q(N)=O\left(\frac NB\log_{M/B}\frac NB\right).}
\]

Đây là cận trên của External Merge Sort. Nó cho thấy tăng dung lượng RAM `M` hoặc kích thước khối `B` có thể giảm số lượt truyền dữ liệu.

## 7. Cận dưới I/O cho sắp xếp so sánh

Trong mô hình so sánh ngoài bộ nhớ, mỗi lượt I/O chỉ đưa một số lượng khối hữu hạn vào RAM. RAM có thể giữ khoảng `M/B` khối, và các phép so sánh trong RAM chỉ có thể sắp xếp lượng dữ liệu đang hiện diện.

Trực giác của cận dưới:

1. Một lượt quét có thể đọc/ghi `Θ(N/B)` khối.
2. Với dung lượng RAM `M`, một lượt trộn có thể kết hợp số run chỉ ở bậc `M/B`.
3. Để xử lý dữ liệu có thứ tự tùy ý, thuật toán cần nhiều tầng kết hợp các run.
4. Số tầng tối thiểu có bậc `log_{M/B}(N/B)` trong mô hình so sánh tổng quát.

Do đó, cận dưới chuẩn cho sắp xếp so sánh ngoài bộ nhớ có dạng:

\[
\boxed{Q(N)=\Omega\left(\frac NB\log_{M/B}\frac NB\right).}
\]

Kết hợp với cận trên của External Merge Sort, ta có:

\[
\boxed{Sort(N)=\Theta\left(\frac NB\log_{M/B}\frac NB\right).}
\]

Kết quả này nói rằng External Merge Sort là tối ưu về bậc I/O trong mô hình so sánh với các giả định nêu trên. Nó không khẳng định thuật toán có thời gian CPU tối ưu hoặc nhanh nhất trên mọi thiết bị.

## 8. Giả định tall-cache

Một giả định thường gặp trong phân tích thuật toán ngoài bộ nhớ là:

\[
\boxed{M=\Omega(B^2).}
\]

Giả định này gọi là *tall-cache assumption*. Nó nói RAM đủ lớn so với bình phương kích thước khối, giúp thuật toán giữ đủ nhiều bộ đệm và tổ chức trộn hiệu quả.

Khi dùng cận hoặc chứng minh tối ưu dựa trên một thuật toán cụ thể, cần ghi rõ giả định tall-cache có được yêu cầu hay không. Không nên lấy một kết quả đã chứng minh dưới `M=Ω(B²)` rồi áp dụng nguyên trạng cho hệ thống có RAM chỉ lớn hơn một vài khối.

Ngoài tall-cache, cần ít nhất đủ bộ nhớ để giữ nhiều bộ đệm và thực hiện trộn, chẳng hạn `M/B` lớn hơn một hằng số. Các trường hợp `M` gần `B` cần mô hình hoặc thuật toán riêng.

## 9. Ý nghĩa của cơ số `M/B`

Trong cận:

\[
\frac NB\log_{M/B}\frac NB,
\]

cơ số `M/B` thể hiện số khối có thể giữ trong RAM. Khi `M/B` lớn, một lượt trộn có thể kết hợp nhiều run hơn, làm giảm số lượt.

Theo công thức đổi cơ số:

\[
\log_{M/B}\frac NB
=\frac{\log(N/B)}{\log(M/B)}.
\]

Do đó:

- Tăng `M` làm tăng cơ số, thường giảm số lượt trộn.
- Tăng `B` làm giảm số khối cần truyền để đọc cùng một lượng dữ liệu, nhưng đồng thời thay đổi số khối có thể chứa trong RAM.
- Tăng `N` làm tăng số khối và thường tăng số lượt trộn.

Không nên đọc công thức như thể `M/B` là số phần tử trong RAM; đó là số khối. RAM chứa khoảng `M` phần tử hoặc từ, tương đương `M/B` khối.

## 10. Vì sao tính cục bộ quan trọng?

Một lần đọc khối mang về `B` phần tử lân cận. Nếu thuật toán sử dụng phần lớn các phần tử đó trước khi chuyển sang khối khác, nó tận dụng tốt tính cục bộ không gian (*spatial locality*).

External Merge Sort có tính cục bộ tốt:

- Đọc run tuần tự theo từng khối.
- Ghi run kết quả tuần tự.
- Dùng bộ đệm để giảm số lần gọi I/O nhỏ.
- Chọn phần tử tiếp theo từ các bộ đệm đang ở RAM.

Một thuật toán sắp xếp tại chỗ trên đĩa nhưng liên tục nhảy giữa các vị trí có thể có số lần truy cập bản ghi không quá lớn mà vẫn phát sinh nhiều lần đọc khối hoặc seek. Mô hình I/O đếm số khối, còn phần cứng thật có thể thêm chi phí do vị trí truy cập.

## 11. Cận quét, cận sắp xếp và cận ghi đầu ra

Ba cận cần phân biệt:

| Cận | Công thức điển hình | Điều gì được tính? |
|---|---|---|
| Đọc toàn bộ đầu vào | `Ω(N/B)` | Phải đưa dữ liệu vào RAM |
| Ghi toàn bộ đầu ra | `Ω(N/B)` | Phải phát ra `N` bản ghi tường minh |
| Sắp xếp so sánh ngoài bộ nhớ | `Ω((N/B) log_{M/B}(N/B))` | Số lượt truyền cần để xác định thứ tự tổng quát |

Cận sắp xếp mạnh hơn cận quét khi số tầng trộn tăng. Một thuật toán chỉ đọc một lần và ghi một lần có thể đạt cận I/O tuyến tính, nhưng không thể sắp xếp mọi đầu vào tùy ý trong mô hình so sánh tổng quát nếu không có thêm bộ nhớ hoặc cấu trúc bổ sung.

## 12. Khi cận sắp xếp so sánh không áp dụng trực tiếp

Cận `Ω((N/B) log_{M/B}(N/B))` gắn với mô hình sắp xếp so sánh và giả định về dữ liệu. Nếu khóa là số nguyên có miền giá trị hạn chế hoặc thuật toán được phép khai thác biểu diễn bit, có thể dùng radix sort, counting sort hoặc phân phối theo chữ số.

Các thuật toán đó dùng thêm giả định về:

- Độ dài khóa hoặc số bit của khóa.
- Miền giá trị và cách phân hoạch khóa.
- Kích thước bảng đếm hoặc số bucket.
- Bộ nhớ RAM có đủ để giữ cấu trúc phụ trợ hay không.

Khi mô hình thao tác thay đổi, cận dưới comparison-based không nhất thiết là cận dưới cho mọi thuật toán. Cần nêu rõ thuật toán được phép chỉ so sánh khóa hay có thể đọc và thao tác trên biểu diễn bit.

## 13. Ví dụ định lượng

Giả sử:

\[
N=10^9\text{ bản ghi},\quad
M=10^7\text{ bản ghi},\quad
B=10^3\text{ bản ghi/khối}.
\]

RAM chứa:

\[
M/B=10^4\text{ khối}.
\]

Một lượt quét cần khoảng:

\[
N/B=10^6\text{ lần I/O khối}.
\]

Số run ban đầu:

\[
N/M=100.
\]

Một lượt trộn có thể kết hợp khoảng `10^4` run theo giới hạn bộ đệm lý thuyết, nên trong ví dụ này chỉ cần một lượt trộn sau khi tạo run ban đầu. Tổng số I/O vẫn có bậc `N/B` với hằng số tương ứng các lần đọc và ghi.

Ví dụ cho thấy dung lượng RAM và kích thước khối có thể làm thay đổi đáng kể số lượt truyền, dù số bản ghi `N` không đổi. Các con số là minh họa mô hình; hệ thống thật còn có overhead cho buffer, heap, metadata và các tiến trình khác.

## 14. Phân biệt số I/O với thời gian thực tế

Mô hình I/O đếm số khối truyền, không trực tiếp đo giây. Thời gian thực tế còn phụ thuộc:

- Băng thông đọc/ghi tuần tự.
- Độ trễ và seek của thiết bị.
- Mức song song I/O và queue depth.
- Bộ nhớ đệm của hệ điều hành và thiết bị.
- Kích thước bản ghi, nén và mã hóa.
- Chi phí CPU để so sánh khóa, quản lý heap và sao chép dữ liệu.
- Sự cạnh tranh tài nguyên với tiến trình khác.

Hai thuật toán có cùng số I/O lý thuyết vẫn có thể khác thời gian thực tế do kích thước khối, thứ tự truy cập hoặc khả năng song song. Ngược lại, một thuật toán có nhiều phép so sánh hơn nhưng đọc/ghi tuần tự có thể nhanh hơn trên dữ liệu lớn so với thuật toán ít so sánh nhưng truy cập ngẫu nhiên.

Khi đo thực nghiệm, nên ghi cả số khối đọc/ghi, byte truyền, số lượt quét, số lần seek nếu có, thời gian CPU và thời gian chờ I/O.

## 15. Các biến thể và thiết kế thực tế

External Merge Sort là nền tảng của nhiều hệ thống xử lý dữ liệu ngoài bộ nhớ. Các biến thể có thể:

- Dùng trộn nhiều nhánh với bộ đệm riêng cho từng run.
- Dùng replacement selection để tạo run ban đầu dài hơn `M` trong một số phân phối đầu vào.
- Dùng phân hoạch ngoài bộ nhớ hoặc distribution sort.
- Dùng bộ nhớ đệm bất đồng bộ và I/O song song.
- Dùng nén để tăng số bản ghi chứa trong mỗi khối vật lý.

Những kỹ thuật này có thể cải thiện hằng số hoặc thay đổi mô hình chi phí, nhưng cần phân tích lại giả định về RAM, khối, bản ghi và thứ tự khóa. Không nên dùng công thức chuẩn mà bỏ qua việc thuật toán có thêm bộ nhớ hoặc thao tác đặc biệt.

## 16. Quy trình phân tích cận I/O cho sắp xếp

Khi phân tích một thuật toán sắp xếp dữ liệu lớn, hãy thực hiện:

1. Xác định `N`, kích thước bản ghi và đơn vị dữ liệu.
2. Xác định dung lượng RAM khả dụng `M` và kích thước khối `B`.
3. Nêu rõ đầu vào/đầu ra ở bộ nhớ ngoài và thao tác nào được tính là I/O.
4. Tính cận quét `Θ(N/B)` để có mức tối thiểu đọc/ghi.
5. Nếu dùng External Merge Sort, tính số run ban đầu `ceil(N/M)`.
6. Tính số run có thể trộn cùng lúc từ số bộ đệm trong RAM, xấp xỉ `M/B`.
7. Tính số lượt trộn và nhân với chi phí `Θ(N/B)` mỗi lượt.
8. So sánh với cận dưới sorting trong mô hình so sánh.
9. Kiểm tra các giả định như `N>M`, `M/B` đủ lớn, tall-cache và khóa không khai thác miền giá trị đặc biệt.
10. Tách số I/O khỏi thời gian CPU, độ trễ thiết bị và chi phí truy cập ngẫu nhiên.

## 17. Những lỗi thường gặp

- **Dùng `N` thay cho `N/B`:** I/O truyền theo khối, nên một lần truyền mang nhiều bản ghi.
- **Nhầm `M/B` với `M`:** `M/B` là số khối có thể chứa trong RAM.
- **Cho rằng đọc một lần và ghi một lần đủ để sắp xếp:** Cận quét không phản ánh các lượt trộn cần thiết.
- **Bỏ qua số run ban đầu:** Số run xấp xỉ `N/M` quyết định số lượt trộn.
- **Dùng toàn bộ `M/B` khối làm bộ đệm đầu vào:** Cần dành chỗ cho bộ đệm đầu ra và cấu trúc điều khiển.
- **Không nêu giả định comparison-based:** Radix hoặc counting sort có thể khai thác miền khóa khác với mô hình so sánh.
- **Quên tall-cache khi dùng kết quả yêu cầu giả định đó:** Phải kiểm tra quan hệ giữa `M` và `B`.
- **Đồng nhất số I/O với thời gian thực tế:** Seek, độ trễ, băng thông và song song I/O ảnh hưởng kết quả.
- **Bỏ qua chi phí CPU trong các lượt trộn:** Cận I/O không tự động là cận thời gian CPU.
- **Áp dụng công thức `N>M` cho dữ liệu vừa RAM:** Nếu `N≤M`, có thể sắp xếp trong RAM sau khi đọc dữ liệu.

## 18. Kết luận

Mô hình I/O đo số khối dữ liệu phải truyền giữa bộ nhớ ngoài và RAM. Với `N` bản ghi, `M` đơn vị RAM và `B` đơn vị mỗi khối, một lượt quét cần `Θ(N/B)` I/O. Sắp xếp so sánh tổng quát khi dữ liệu lớn hơn RAM cần nhiều lượt tổ chức và trộn; cận I/O tối ưu có dạng `Θ((N/B) log_{M/B}(N/B))` trong mô hình chuẩn.

External Merge Sort đạt cận này bằng cách tạo các run vừa RAM, sau đó trộn khoảng `M/B` run cùng lúc qua nhiều lượt. Kết quả phụ thuộc vào giả định về kích thước khối, dung lượng RAM, mô hình so sánh và điều kiện tall-cache trong những phân tích tương ứng. Khi áp dụng vào hệ thống thật, cần phân biệt số I/O với thời gian CPU, độ trễ thiết bị và mức độ truy cập tuần tự để đánh giá đúng hiệu năng.
