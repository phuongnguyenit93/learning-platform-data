# Ghép nhiều luồng dữ liệu để tận dụng bộ nhớ trong

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích bài toán ghép nhiều luồng dữ liệu đã được sắp xếp.
- Mô tả cách dùng buffer đọc riêng cho từng luồng và buffer ghi cho kết quả.
- Thiết kế thuật toán k-way merge bằng min-heap hoặc tournament tree.
- Chứng minh tính đúng đắn dựa trên phần tử đầu chưa tiêu thụ của mỗi luồng.
- Tính giới hạn số luồng có thể ghép đồng thời từ dung lượng RAM \(M\) và kích thước block \(B\).
- Phân tích số phép so sánh, số lần đọc block và số lần ghi block.
- Chọn fan-in phù hợp khi số run lớn hơn khả năng chứa buffer trong RAM.
- Kết hợp buffering, prefetching và I/O bất đồng bộ để chồng lấp truyền dữ liệu với tính toán.
- Xử lý luồng rỗng, luồng kết thúc sớm, khóa trùng và yêu cầu sắp xếp ổn định.
- Áp dụng ghép nhiều luồng trong external merge sort, hợp nhất log và xử lý dữ liệu cơ sở dữ liệu.

## 1. Bài toán ghép nhiều luồng

Giả sử có \(k\) luồng dữ liệu:

\[
S_1,S_2,\ldots,S_k.
\]

Mỗi luồng đã được sắp xếp theo cùng một khóa tăng dần. Mục tiêu là tạo một luồng đầu ra duy nhất cũng được sắp xếp và chứa tất cả phần tử đầu vào đúng một lần.

Ví dụ, ba luồng sự kiện theo thời gian:

~~~text
S1: 02, 08, 15, 22
S2: 01, 07, 13, 21
S3: 04, 09, 12, 30
~~~

Kết quả ghép:

~~~text
01, 02, 04, 07, 08, 09, 12, 13, 15, 21, 22, 30
~~~

Bài toán này xuất hiện khi:

- Ghép các run đã sắp xếp trong external merge sort.
- Hợp nhất nhiều file log theo timestamp.
- Kết hợp kết quả đã sắp xếp từ nhiều phân vùng cơ sở dữ liệu.
- Ghép các luồng sự kiện từ nhiều máy hoặc nhiều phân vùng.
- Trộn các đoạn dữ liệu được xử lý độc lập trước đó.

Điều kiện quan trọng là từng luồng đầu vào đã được sắp xếp theo cùng một quy tắc so sánh. Nếu một luồng chưa được sắp xếp, thuật toán ghép không thể tự bảo đảm đầu ra có thứ tự toàn cục.

## 2. Vì sao không nạp toàn bộ dữ liệu vào RAM?

Gọi \(n_i\) là số phần tử của luồng \(S_i\), và:

\[
N=\sum_{i=1}^{k}n_i
\]

là tổng số phần tử.

Nếu \(N\) lớn hơn dung lượng RAM, việc nạp toàn bộ \(N\) phần tử vào bộ nhớ rồi ghép sẽ không khả thi.

Thay vào đó, thuật toán chỉ giữ một phần dữ liệu đang cần:

- Một buffer đọc cho mỗi luồng.
- Một phần tử đầu chưa tiêu thụ của mỗi luồng để so sánh.
- Một cấu trúc dữ liệu nhỏ quản lý các phần tử đầu.
- Một buffer ghi cho luồng kết quả.

Khi một buffer đầu vào hết dữ liệu, thuật toán đọc block tiếp theo từ luồng tương ứng. Khi buffer đầu ra đầy, thuật toán ghi block đó xuống tầng lưu trữ tiếp theo.

Cách làm này giữ lượng dữ liệu trong RAM ở mức có kiểm soát, ngay cả khi tổng dữ liệu lớn hơn RAM nhiều lần.

## 3. Mô hình bộ nhớ và phân bổ buffer

Dùng mô hình bộ nhớ ngoài:

- \(M\): dung lượng RAM dành cho thuật toán, đo bằng số phần tử hoặc đơn vị dữ liệu.
- \(B\): số phần tử trong một block I/O.
- \(k\): số luồng được ghép đồng thời.

Nếu mỗi luồng có một buffer đầu vào chứa \(B\) phần tử, và đầu ra có một buffer chứa \(B\) phần tử, dung lượng buffer tối thiểu là:

\[
kB+B=(k+1)B.
\]

Bỏ qua phần metadata nhỏ, điều kiện cần là:

\[
\boxed{(k+1)B\leq M.}
\]

Suy ra:

\[
\boxed{k\leq\left\lfloor\frac MB\right\rfloor-1.}
\]

Trong thực tế, cần dành thêm bộ nhớ cho heap, con trỏ, trạng thái file, bộ giải mã và các cấu trúc quản lý. Vì vậy, fan-in thường được chọn nhỏ hơn giới hạn lý thuyết.

Nếu mỗi buffer chứa \(q\) block thay vì một block, điều kiện trở thành:

\[
kqB+q_oB+M_{\text{meta}}\leq M,
\]

trong đó:

- \(q\) là số block dành cho mỗi buffer đầu vào.
- \(q_o\) là số block dành cho buffer đầu ra.
- \(M_{\text{meta}}\) là bộ nhớ dành cho heap và metadata.

Tăng kích thước buffer có thể giảm số lần gọi I/O nhỏ và giúp truyền liên tục hơn, nhưng cũng làm giảm số luồng có thể ghép đồng thời.

## 4. Cấu trúc của một lần ghép k-way

Thuật toán cần biết phần tử nhỏ nhất hiện tại trong mỗi luồng.

Cách trực tiếp là giữ một con trỏ đến phần tử đầu chưa tiêu thụ của từng buffer. Nhưng nếu mỗi lần xuất một phần tử lại quét cả \(k\) luồng để tìm phần tử nhỏ nhất, chi phí CPU là:

\[
O(Nk).
\]

Khi \(k\) lớn, cách này tốn nhiều phép so sánh.

Ta có thể dùng min-heap:

- Mỗi nút heap chứa phần tử đầu hiện tại của một luồng.
- Nút gốc luôn chứa phần tử nhỏ nhất trong các phần tử đầu.
- Khi lấy phần tử ở gốc, ta thay nó bằng phần tử kế tiếp của chính luồng đó.
- Nếu luồng đã hết, loại nút đó khỏi heap.

Heap có tối đa \(k\) nút. Mỗi lần lấy phần tử nhỏ nhất và cập nhật heap tốn \(O(\log k)\).

## 5. Thuật toán k-way merge bằng min-heap

Pseudocode:

~~~text
mergeKSortedStreams(streams):
    heap = empty min-heap
    output = empty output buffer

    for each stream i:
        if stream i has a first element:
            x = readNext(stream i)
            heap.insert((x, i))

    while heap is not empty:
        (x, i) = heap.extractMin()
        output.append(x)

        if output is full:
            flush(output)

        if stream i has another element:
            y = readNext(stream i)
            heap.insert((y, i))

    if output is not empty:
        flush(output)
~~~

Trong triển khai thực tế, thao tác đọc phần tử kế tiếp lấy dữ liệu từ buffer RAM. Chỉ khi buffer của luồng \(i\) hết dữ liệu, chương trình mới yêu cầu đọc block tiếp theo.

Heap lưu phần tử đầu của buffer hoặc phần tử đầu chưa tiêu thụ trong mỗi luồng. Không cần nạp toàn bộ luồng vào RAM.

Nếu có nhiều phần tử bằng nhau, khóa heap có thể là một bộ gồm giá trị và thông tin phụ để xác định thứ tự ổn định.

## 6. Vì sao thuật toán tạo ra thứ tự đúng?

Ta dùng một bất biến:

> Trước mỗi lần lấy phần tử khỏi heap, heap chứa phần tử nhỏ nhất chưa tiêu thụ của mỗi luồng còn dữ liệu.

Vì mỗi luồng đã được sắp xếp, mọi phần tử chưa đọc trong một luồng đều không nhỏ hơn phần tử đầu chưa tiêu thụ của luồng đó.

Do đó, phần tử nhỏ nhất trong heap không lớn hơn bất kỳ phần tử chưa tiêu thụ nào ở tất cả các luồng.

Khi lấy phần tử nhỏ nhất này và đưa ra đầu ra, ta đã chọn đúng phần tử nhỏ nhất còn lại trên toàn bộ dữ liệu.

Sau đó, thuật toán thay phần tử vừa lấy bằng phần tử kế tiếp của cùng luồng. Vì luồng vẫn được sắp xếp, bất biến tiếp tục đúng.

Ban đầu, bất biến đúng vì heap được khởi tạo bằng phần tử đầu của mỗi luồng không rỗng. Theo quy nạp, mọi phần tử được xuất theo thứ tự không giảm. Mỗi phần tử được lấy từ đúng một luồng và chỉ tiêu thụ một lần, nên đầu ra chứa đầy đủ các phần tử đầu vào.

## 7. Phân tích chi phí CPU

Mỗi phần tử được:

1. Đưa vào heap một lần.
2. Lấy khỏi heap một lần.

Heap có tối đa \(k\) phần tử. Mỗi thao tác thêm hoặc lấy phần tử tốn \(O(\log k)\).

Với tổng cộng \(N\) phần tử:

\[
\boxed{
T_{\text{CPU}}(N,k)=O(N\log k).
}
\]

Khởi tạo heap có thể tốn \(O(k)\) nếu xây dựng heap từ danh sách các phần tử đầu, hoặc \(O(k\log k)\) nếu chèn từng phần tử.

Khi \(k=2\), có thể dùng thuật toán hai con trỏ đơn giản với \(O(N)\) phép so sánh. Khi \(k\) nhỏ, quét tuyến tính các đầu luồng đôi khi đủ nhanh; khi \(k\) lớn, heap hoặc tournament tree thường phù hợp hơn.

Nếu phép so sánh khóa có chi phí không hằng số, cần nhân thêm chi phí so sánh theo kích thước khóa.

## 8. Phân tích số lần I/O

Giả sử mỗi luồng được đọc tuần tự và mỗi block chứa \(B\) phần tử.

Luồng \(S_i\) có \(n_i\) phần tử cần khoảng:

\[
\left\lceil\frac{n_i}{B}\right\rceil
\]

lần đọc block.

Tổng số lần đọc là:

\[
Q_{\text{read}}
=
\sum_{i=1}^{k}
\left\lceil\frac{n_i}{B}\right\rceil.
\]

Đầu ra có \(N\) phần tử, nên số lần ghi block là:

\[
Q_{\text{write}}
=
\left\lceil\frac NB\right\rceil.
\]

Vì vậy:

\[
\boxed{
Q_{\text{merge}}
=
\sum_{i=1}^{k}\left\lceil\frac{n_i}{B}\right\rceil
+
\left\lceil\frac NB\right\rceil.
}
\]

Khi dữ liệu đủ lớn và các luồng có block được sử dụng hiệu quả, số lần truyền có bậc:

\[
Q_{\text{merge}}=\Theta(N/B).
\]

Điểm quan trọng là thuật toán đọc và ghi mỗi phần tử theo luồng tuần tự. Heap làm tăng chi phí CPU nhưng không buộc phải đọc lại toàn bộ dữ liệu nhiều lần.

## 9. Ví dụ tính buffer và số I/O

Giả sử:

- RAM dành cho ghép: \(M=1{,}000{,}000\) phần tử.
- Mỗi block có \(B=4{,}096\) phần tử.
- Dành một block cho đầu ra.

Số luồng tối đa theo mô hình đơn giản là:

\[
k\leq
\left\lfloor\frac{1{,}000{,}000}{4{,}096}\right\rfloor-1
=243.
\]

Đây là giới hạn lý thuyết khi chưa tính heap và metadata. Một triển khai có thể chọn fan-in thấp hơn để dành RAM cho các cấu trúc phụ và buffer lớn hơn.

Giả sử có 4 luồng, mỗi luồng chứa 10 triệu phần tử. Tổng số phần tử:

\[
N=40{,}000{,}000.
\]

Số lần đọc block xấp xỉ:

\[
4\left\lceil\frac{10{,}000{,}000}{4{,}096}\right\rceil.
\]

Số lần ghi block xấp xỉ:

\[
\left\lceil\frac{40{,}000{,}000}{4{,}096}\right\rceil.
\]

Mỗi luồng được đọc tuần tự một lần, và đầu ra được ghi tuần tự một lần. Thuật toán không cần giữ 40 triệu phần tử trong RAM.

## 10. Khi số luồng vượt khả năng RAM

Nếu có \(R\) luồng hoặc run nhưng chỉ có thể ghép tối đa \(k\) luồng cùng lúc, ta phải ghép theo nhiều lượt.

Ví dụ, có 100 run nhưng RAM chỉ cho phép ghép 10 run một lần:

- Lượt đầu ghép từng nhóm 10 run.
- Tạo các run kết quả lớn hơn.
- Lượt tiếp theo ghép các run kết quả.
- Tiếp tục đến khi còn một run.

Số lượt ghép xấp xỉ:

\[
P=\left\lceil\log_k R\right\rceil.
\]

Mỗi lượt đọc và ghi gần như toàn bộ dữ liệu. Nếu mỗi lượt xử lý toàn bộ \(N\) phần tử, tổng số I/O có bậc:

\[
\boxed{
Q=O\left(\frac NB(1+\log_k R)\right).
}
\]

Số hạng 1 tính cả lượt đọc/ghi ban đầu hoặc lượt tạo kết quả cuối, tùy cách tổ chức pipeline.

Trong external merge sort, fan-in thường được chọn gần \(M/B\) sau khi dành bộ nhớ cho buffer đầu ra và metadata. Fan-in lớn làm giảm số lượt ghép, nhưng mỗi luồng có buffer nhỏ hơn và heap lớn hơn.

## 11. Ví dụ phân nhóm run qua nhiều lượt

Giả sử có 64 run và mỗi lượt ghép tối đa 8 run.

Lượt 1:

\[
64\text{ run}\rightarrow8\text{ run mới}.
\]

Lượt 2:

\[
8\text{ run}\rightarrow1\text{ run cuối}.
\]

Chỉ cần hai lượt ghép.

Nếu fan-in chỉ là 2:

\[
64\rightarrow32\rightarrow16\rightarrow8\rightarrow4\rightarrow2\rightarrow1.
\]

Cần sáu lượt.

Mỗi lượt bổ sung tạo thêm một lần đọc và ghi toàn bộ dữ liệu. Vì vậy, tăng fan-in trong giới hạn RAM có thể giảm đáng kể tổng I/O.

## 12. Buffer đầu vào và đầu ra

Một triển khai thực tế thường dùng:

- Một buffer đọc cho mỗi luồng.
- Một buffer ghi cho kết quả.
- Một heap hoặc tournament tree.
- Metadata theo dõi vị trí đọc, trạng thái EOF và số phần tử còn lại.

Khi buffer đầu vào của luồng \(i\) hết:

1. Gửi yêu cầu đọc block tiếp theo.
2. Nạp block vào buffer.
3. Cập nhật phần tử đầu hiện tại.
4. Tiếp tục ghép.

Khi buffer đầu ra đầy:

1. Ghi block xuống file hoặc tầng lưu trữ tiếp theo.
2. Đặt lại vị trí ghi.
3. Tiếp tục nhận phần tử từ heap.

Không nên đọc từng phần tử bằng một yêu cầu hệ thống riêng nếu có thể đọc cả block. Buffer giảm số lần gọi I/O và giúp tận dụng băng thông.

## 13. Double buffering và prefetch

Nếu chỉ có một buffer cho mỗi luồng, CPU có thể phải chờ khi buffer hiện tại hết và block tiếp theo chưa được đọc xong.

Double buffering dùng hai vùng nhớ cho một luồng:

- Buffer A đang được CPU tiêu thụ.
- Buffer B được thiết bị nạp dữ liệu kế tiếp.
- Khi A hết, hai buffer đổi vai trò.

Pseudocode khái niệm:

~~~text
while stream has data:
    process(currentBuffer)
    wait until nextBuffer is ready
    swap(currentBuffer, nextBuffer)
    request next read into nextBuffer
~~~

Khi có thể chồng lấp I/O với tính toán, thời gian chờ giảm. Nhưng double buffering tăng bộ nhớ cần thiết.

Nếu mỗi luồng dùng hai buffer có kích thước \(B\), điều kiện bộ nhớ gần thành:

\[
2kB+B_{\text{out}}\leq M.
\]

Do đó, số luồng ghép đồng thời có thể giảm nếu muốn dùng double buffering cho mọi luồng.

Một cách khác là chỉ prefetch cho một số luồng đang gần cạn buffer để kiểm soát bộ nhớ.

## 14. Heap hay tournament tree?

Min-heap là lựa chọn phổ biến, nhưng tournament tree cũng phù hợp.

### Min-heap

- Mỗi nút heap lưu phần tử đầu của một luồng.
- Phần tử nhỏ nhất ở gốc.
- Thay phần tử vừa lấy rồi khôi phục heap.
- Mỗi cập nhật tốn \(O(\log k)\).

### Tournament tree

- Các phần tử đầu được đặt ở lá.
- Mỗi nút trong lưu phần tử thắng cuộc so sánh giữa hai nhánh con.
- Gốc chứa phần tử nhỏ nhất.
- Khi một luồng thay phần tử, chỉ cần cập nhật đường từ lá lên gốc.

Cả hai cấu trúc đều có chi phí cập nhật \(O(\log k)\). Tournament tree có thể giảm số phép so sánh trong một số cách triển khai và dễ lưu thông tin nguồn của phần tử thắng.

Với \(k\) nhỏ, quét tuyến tính cũng có thể cạnh tranh do cấu trúc đơn giản và locality tốt. Cần đo trên workload thực tế.

## 15. Xử lý luồng rỗng và luồng kết thúc sớm

Một luồng có thể rỗng ngay từ đầu. Không cần đưa nó vào heap.

Trong quá trình ghép, một luồng có thể hết dữ liệu trước các luồng khác. Khi đó:

- Đánh dấu EOF.
- Loại luồng khỏi heap.
- Giải phóng buffer nếu không cần dùng lại.
- Tiếp tục với các luồng còn lại.

Khi heap chỉ còn một luồng, phần còn lại của luồng đó đã được sắp xếp. Có thể chuyển phần còn lại theo block trực tiếp sang output mà không cần tiếp tục so sánh với luồng khác.

Tối ưu này giảm chi phí CPU và giữ việc truyền tuần tự.

## 16. Khóa trùng và sắp xếp ổn định

Nếu nhiều luồng có phần tử bằng khóa, thuật toán cần quy tắc phá hòa rõ ràng.

Nếu chỉ cần đầu ra không giảm, có thể chọn bất kỳ phần tử nào trong nhóm khóa bằng nhau.

Nếu cần sắp xếp ổn định, thứ tự tương đối ban đầu của các phần tử bằng nhau phải được giữ.

Một cách là mở rộng khóa so sánh thành:

\[
(\text{key},\text{original-order}).
\]

Trong trường hợp các run là các đoạn liên tiếp của cùng một dãy ban đầu, có thể dùng chỉ số run làm tiêu chí phụ, miễn là mỗi run đã được sắp xếp ổn định và thứ tự run phản ánh thứ tự các đoạn gốc.

Nếu các luồng được tạo từ nguồn khác nhau hoặc dữ liệu đến xen kẽ, cần một sequence number hoặc timestamp phụ phù hợp. Chỉ dùng chỉ số luồng không bảo đảm ổn định toàn cục trong mọi tình huống.

## 17. Ví dụ: hợp nhất file log theo thời gian

Giả sử có nhiều file log, mỗi file đã được sắp xếp theo timestamp:

~~~text
server-A.log
server-B.log
server-C.log
server-D.log
~~~

Mỗi file có thể chứa hàng triệu bản ghi. Mục tiêu là tạo một file duy nhất theo thứ tự thời gian.

Một quy trình hiệu quả:

1. Mở các file và cấp buffer đọc.
2. Đọc bản ghi đầu tiên từ mỗi file.
3. Đưa các bản ghi đầu vào heap theo timestamp.
4. Lấy bản ghi có timestamp nhỏ nhất.
5. Ghi bản ghi đó vào buffer đầu ra.
6. Đọc bản ghi kế tiếp từ file vừa cung cấp bản ghi được lấy.
7. Lặp lại cho đến khi mọi file kết thúc.
8. Flush buffer cuối cùng.

Nếu nhiều bản ghi có cùng timestamp, có thể dùng server ID và sequence number làm tiêu chí phụ. Điều này giúp kết quả xác định và dễ tái lập.

## 18. Ví dụ: external merge sort

External merge sort thường tạo nhiều run ban đầu bằng cách:

1. Đọc một đoạn dữ liệu vừa RAM.
2. Sắp xếp đoạn trong RAM.
3. Ghi đoạn đã sắp xếp thành một run.
4. Lặp lại đến khi hết dữ liệu.

Sau đó, thuật toán dùng k-way merge để ghép nhiều run thành run lớn hơn.

Nếu có \(R\) run và fan-in là \(k\), số lượt ghép xấp xỉ:

\[
\lceil\log_k R\rceil.
\]

Mỗi lượt đọc các run đầu vào theo block và ghi run đầu ra theo block. Fan-in càng lớn, số lượt càng ít, nhưng cần nhiều buffer đầu vào hơn.

Do đó, lựa chọn fan-in là bài toán phân bổ RAM: dùng đủ luồng để giảm số lượt, nhưng vẫn để lại bộ nhớ cho output, heap, bộ giải mã và hệ điều hành.

## 19. Ghép luồng có kích thước không đều

Các luồng không nhất thiết có cùng số phần tử.

Giả sử:

\[
n_1\gg n_2\gg n_3.
\]

Heap ban đầu có ba phần tử đầu. Khi \(S_2\) và \(S_3\) kết thúc, heap chỉ còn phần tử của \(S_1\).

Phần còn lại của \(S_1\) có thể được sao chép theo block vào đầu ra.

Với luồng rất ngắn, chi phí đọc block cuối có thể lãng phí vì block không đầy. Trong mô hình I/O, số lần đọc của luồng \(i\) vẫn là:

\[
\left\lceil\frac{n_i}{B}\right\rceil.
\]

Nếu có rất nhiều luồng nhỏ hơn một block, tổng số block đọc có thể gần số luồng, dù tổng số phần tử không lớn. Đây là lý do cần xem xét cả số luồng và kích thước từng luồng khi lập kế hoạch bộ nhớ.

## 20. Tổ chức nhiều luồng song song

Nếu các luồng nằm trên các thiết bị khác nhau hoặc các nguồn độc lập, có thể đọc trước nhiều luồng song song.

Ví dụ:

- Luồng A đang được CPU tiêu thụ.
- Thiết bị nạp block tiếp theo của luồng B.
- Thiết bị khác nạp block tiếp theo của luồng C.
- CPU tiếp tục cập nhật heap và ghi kết quả.

Tuy nhiên, song song hóa có các giới hạn:

- Băng thông tổng của bus hoặc thiết bị.
- Số yêu cầu I/O đang hoạt động.
- Số buffer RAM có thể cấp phát.
- Tính phụ thuộc của bước ghép.
- Chi phí đồng bộ heap và output.

Nếu mỗi phần tử đầu ra phụ thuộc vào phần tử nhỏ nhất toàn cục, bước chọn phần tử vẫn cần một cấu trúc điều phối chung. Đọc dữ liệu có thể song song, còn cập nhật thứ tự đầu ra phải tuân theo khóa.

## 21. Khi luồng chưa được sắp xếp

K-way merge chỉ đúng khi từng luồng đầu vào đã được sắp xếp theo cùng một thứ tự.

Nếu một luồng chưa được sắp xếp, việc chỉ lấy phần tử đầu của mỗi luồng không đủ để xác định phần tử nhỏ nhất toàn cục.

Có hai lựa chọn:

- Sắp xếp riêng từng luồng rồi ghép.
- Dùng một thuật toán khác phù hợp với dữ liệu chưa có thứ tự.

Không nên áp dụng merge rồi giả định kết quả tự động được sắp xếp.

Cũng cần bảo đảm mọi luồng dùng cùng quy tắc so sánh: kiểu dữ liệu, collation của chuỗi, xử lý giá trị null, thứ tự timestamp và tiêu chí phá hòa.

## 22. Chi phí tổng thể của một lượt ghép

Với \(N\) phần tử từ \(k\) luồng:

- CPU: \(O(N\log k)\) khi dùng heap.
- Đọc: \(\sum_i\lceil n_i/B\rceil\) block.
- Ghi: \(\lceil N/B\rceil\) block.
- RAM cho buffer cơ bản: \((k+1)B\) phần tử, cộng metadata.

Bảng tóm tắt:

| Thành phần | Chi phí hoặc yêu cầu |
|---|---|
| So sánh và cập nhật heap | \(O(N\log k)\) |
| Đọc block | \(\sum_i\lceil n_i/B\rceil\) |
| Ghi block | \(\lceil N/B\rceil\) |
| Buffer đầu vào | \(kB\) phần tử |
| Buffer đầu ra | \(B\) phần tử |
| Điều kiện bộ nhớ cơ bản | \((k+1)B\leq M\) |

Nếu dữ liệu lớn hơn RAM và cần nhiều lượt, nhân chi phí I/O mỗi lượt với số lượt ghép. Phần CPU cũng tăng theo số phần tử được xử lý ở mỗi lượt.

## 23. Đo hiệu năng ghép nhiều luồng

Khi đánh giá k-way merge, nên đo:

- Tổng số phần tử đầu vào và đầu ra.
- Số luồng \(k\).
- Kích thước mỗi luồng.
- Kích thước buffer đầu vào và đầu ra.
- Số lần đọc block và ghi block.
- Tổng byte đọc và ghi.
- Số lần heap insert, extract và số phép so sánh.
- Thời gian chờ I/O.
- Throughput đầu ra.
- Bộ nhớ đỉnh.
- Số lần buffer cạn và số lần flush.
- Tỷ lệ thời gian CPU so với thời gian chờ thiết bị.

Thí nghiệm nên thay đổi từng tham số riêng:

1. Giữ tổng \(N\) cố định và thay đổi \(k\).
2. Giữ \(k\) cố định và thay đổi kích thước buffer.
3. So sánh một buffer với double buffering.
4. So sánh heap với tournament tree hoặc quét tuyến tính khi \(k\) nhỏ.
5. Thử các phân bố kích thước luồng cân bằng và lệch mạnh.
6. Phân biệt dữ liệu đã nằm trong page cache với dữ liệu phải đọc từ thiết bị.

Nếu tăng \(k\) làm giảm số lượt ghép nhưng khiến buffer mỗi luồng quá nhỏ, thời gian thực tế có thể không giảm như dự đoán. Cần đo cả CPU và I/O.

## 24. Quy trình thiết kế k-way merge

Khi triển khai ghép nhiều luồng, hãy thực hiện:

1. Xác nhận mỗi luồng đã được sắp xếp theo cùng một khóa.
2. Xác định tổng số phần tử \(N\), số luồng \(k\) và kích thước từng luồng.
3. Xác định dung lượng RAM \(M\) và kích thước block \(B\).
4. Tính bộ nhớ cần cho buffer đầu vào, buffer đầu ra và metadata.
5. Chọn fan-in không vượt giới hạn RAM.
6. Khởi tạo heap hoặc tournament tree bằng phần tử đầu của mỗi luồng không rỗng.
7. Lấy phần tử nhỏ nhất, ghi vào output và nạp phần tử kế tiếp từ cùng luồng.
8. Đọc block mới khi buffer đầu vào cạn.
9. Flush output theo block.
10. Xử lý EOF và giải phóng luồng đã kết thúc.
11. Xác định tie-break nếu cần ổn định.
12. Nếu số luồng vượt fan-in, ghép theo nhiều lượt.
13. Dùng prefetch hoặc double buffering khi có đủ bộ nhớ.
14. Đo số I/O, số byte, CPU, bộ nhớ và throughput.
15. Kiểm tra đầu ra không mất, không lặp và vẫn được sắp xếp.

## 25. Những lỗi thường gặp

- **Nạp toàn bộ luồng vào RAM.** Cách này không phù hợp khi dữ liệu lớn hơn bộ nhớ trong.
- **Không cấp buffer cho từng luồng.** Đọc từng phần tử bằng một yêu cầu riêng có thể tạo quá nhiều I/O nhỏ.
- **Chọn fan-in vượt giới hạn bộ nhớ.** Buffer và heap có thể làm RAM cạn hoặc gây paging.
- **Quên buffer đầu ra.** Ghi từng phần tử riêng lẻ làm tăng số lần gọi I/O.
- **Quét tất cả luồng để tìm phần tử nhỏ nhất mỗi lần.** Chi phí CPU có thể là \(O(Nk)\).
- **Dùng heap nhưng không thay phần tử từ đúng luồng vừa lấy.** Điều này có thể làm mất dữ liệu hoặc phá thứ tự.
- **Ghép luồng chưa được sắp xếp.** K-way merge không tự sắp xếp lại từng luồng đầu vào.
- **Không xử lý luồng rỗng hoặc EOF.** Heap có thể giữ trạng thái không hợp lệ.
- **Bỏ qua khóa trùng và tính ổn định.** Kết quả có thể thay đổi thứ tự tương đối của các phần tử bằng nhau.
- **Tăng fan-in mà không xét kích thước buffer.** Nhiều luồng hơn có thể làm mỗi buffer quá nhỏ.
- **Cho rằng I/O bất đồng bộ làm giảm tổng số byte.** Nó chủ yếu chồng lấp truyền dữ liệu với tính toán.
- **Chỉ đo thời gian tổng.** Cần ghi cả số block, byte, số phép so sánh và bộ nhớ đỉnh.
- **Nhầm ghép một lượt với ghép nhiều lượt.** Khi số run vượt fan-in, cần tính chi phí các lượt trung gian.

## 26. Tự kiểm tra

### Câu 1

Vì sao k-way merge chỉ cần giữ phần tử đầu chưa tiêu thụ của mỗi luồng trong heap?

**Đáp án:** Vì mỗi luồng đã được sắp xếp, mọi phần tử còn lại trong luồng không nhỏ hơn phần tử đầu của nó. Phần tử nhỏ nhất toàn cục vì vậy phải nằm trong tập các phần tử đầu.

### Câu 2

Nếu mỗi buffer đầu vào chứa \(B\) phần tử và buffer đầu ra cũng chứa \(B\) phần tử, điều kiện RAM tối thiểu là gì?

**Đáp án:**

\[
(k+1)B\leq M.
\]

Điều kiện thực tế cần cộng thêm bộ nhớ cho heap và metadata.

### Câu 3

Chi phí CPU của min-heap khi ghép \(N\) phần tử từ \(k\) luồng là bao nhiêu?

**Đáp án:**

\[
O(N\log k).
\]

Mỗi phần tử được lấy khỏi heap và thay bằng phần tử kế tiếp của luồng tương ứng.

### Câu 4

Vì sao đọc block theo buffer tốt hơn đọc từng phần tử riêng lẻ?

**Đáp án:** Một lần truyền block mang về nhiều phần tử liên tiếp, giảm số yêu cầu I/O và tận dụng băng thông cũng như locality theo không gian.

### Câu 5

Nếu có \(R\) run và mỗi lượt ghép tối đa \(k\) run, số lượt ghép xấp xỉ bao nhiêu?

**Đáp án:**

\[
\left\lceil\log_k R\right\rceil
\]

với \(k\geq2\), giả sử các nhóm được ghép cân bằng.

### Câu 6

Khi nào cần thêm sequence number vào khóa so sánh?

**Đáp án:** Khi cần bảo đảm thứ tự ổn định giữa các phần tử bằng khóa nhưng thứ tự nguồn không thể suy ra chỉ từ chỉ số luồng. Sequence number hoặc metadata thứ tự gốc cung cấp tiêu chí phá hòa xác định.

## Kết luận

Ghép nhiều luồng đã sắp xếp là cách xử lý dữ liệu lớn mà không cần nạp toàn bộ dữ liệu vào RAM. Thuật toán giữ một buffer đọc cho mỗi luồng, một buffer ghi và heap chứa các phần tử đầu chưa tiêu thụ. Với \(k\) luồng, mỗi block \(B\) phần tử và RAM \(M\), điều kiện cơ bản là \((k+1)B\leq M\); chi phí CPU của min-heap là \(O(N\log k)\), còn một lượt đọc và ghi tuần tự có chi phí I/O ở bậc \(\Theta(N/B)\). Khi số run vượt khả năng ghép đồng thời, ta chia thành nhiều lượt với fan-in phù hợp bộ nhớ. Buffering, prefetching và double buffering giúp chồng lấp I/O với tính toán, còn tie-break rõ ràng bảo đảm xử lý khóa trùng và tính ổn định. Thiết kế tốt phải cân bằng fan-in, kích thước buffer, bộ nhớ phụ và số lượt truyền dữ liệu.
