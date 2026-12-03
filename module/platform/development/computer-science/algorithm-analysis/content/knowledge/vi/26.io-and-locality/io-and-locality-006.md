# Ghép nhiều luồng dữ liệu để tận dụng bộ nhớ trong

Nhiều hệ thống tạo ra các luồng dữ liệu riêng biệt nhưng cần xử lý chúng như một dòng thống nhất. Ví dụ, một cơ sở dữ liệu có nhiều đoạn dữ liệu đã sắp xếp, một dịch vụ nhận log từ nhiều máy, hoặc một chương trình đọc nhiều tệp sự kiện theo thời gian. Nếu từng luồng đã được sắp xếp theo cùng một khóa, ta có thể ghép chúng thành một luồng có thứ tự bằng thuật toán trộn nhiều đường (k-way merge).

Khi dữ liệu lớn hơn bộ nhớ trong, cách ghép quyết định số lần đọc và ghi khối dữ liệu. Thay vì đọc một bản ghi rồi chuyển sang luồng khác liên tục, thuật toán cấp bộ đệm cho nhiều luồng, đọc tuần tự từng khối, giữ một phần dữ liệu trong RAM và chỉ ghi khối đầu ra khi đã đầy. Nhờ vậy, bộ nhớ trong được dùng để giảm truy cập I/O ngẫu nhiên và tăng tính cục bộ.

Sau bài học, người học có thể:

- Mô tả bài toán ghép nhiều luồng đã sắp xếp và điều kiện để kết quả vẫn có thứ tự.
- Phân biệt chi phí CPU với chi phí đọc/ghi khối trong mô hình bộ nhớ ngoài.
- Tính số luồng có thể ghép đồng thời từ dung lượng RAM và kích thước khối.
- Thiết kế bộ đệm đầu vào, đầu ra và cấu trúc chọn phần tử nhỏ nhất.
- Phân tích số phép so sánh và số lần truyền khối của k-way merge.
- Giải thích cách ghép nhiều lượt khi số luồng vượt quá khả năng cấp bộ đệm.
- Đánh giá tính cục bộ, đọc trước, ghi theo lô và backpressure trong pipeline nhiều nguồn.

## 1. Bài toán ghép nhiều luồng đã sắp xếp

Giả sử có \(k\) luồng dữ liệu:

\[
S_1,S_2,\ldots,S_k.
\]

Mỗi luồng đã được sắp xếp tăng dần theo cùng một khóa. Ta cần tạo một luồng đầu ra chứa tất cả bản ghi của các luồng đầu vào, mỗi bản ghi xuất hiện đúng một lần và thứ tự toàn cục vẫn tăng dần.

Ví dụ:

    S1:  2,  8, 13, 20
    S2:  1,  7, 15
    S3:  3,  9, 10, 18

Kết quả ghép:

    1, 2, 3, 7, 8, 9, 10, 13, 15, 18, 20

Mỗi luồng chỉ cần được đọc theo thứ tự từ đầu đến cuối. Tại mỗi thời điểm, phần tử đầu tiên chưa tiêu thụ của một luồng là phần tử nhỏ nhất còn lại trong luồng đó. Do đó, phần tử nhỏ nhất toàn cục phải là phần tử nhỏ nhất trong số các đầu luồng hiện tại.

Điều kiện quan trọng là mọi luồng phải dùng cùng một thứ tự so sánh. Nếu một luồng sắp xếp theo thời gian UTC còn luồng khác theo chuỗi thời gian địa phương, hoặc cách chuẩn hóa khóa khác nhau, phép ghép có thể không tạo ra thứ tự mà ứng dụng mong muốn.

## 2. Vì sao cần ghép nhiều luồng?

Ghép nhiều luồng xuất hiện trong nhiều quy trình:

- Cơ sở dữ liệu tạo nhiều run đã sắp xếp trong quá trình external sort.
- Hệ thống log nhận dữ liệu từ nhiều máy và cần hợp nhất theo dấu thời gian.
- Công cụ xử lý dữ liệu lớn đọc nhiều phân vùng hoặc nhiều tệp đã sắp xếp.
- Bộ lập chỉ mục ghép các danh sách posting theo mã tài liệu.
- Pipeline phân tích hợp nhất nhiều nguồn sự kiện thành một dòng có thứ tự.

Nếu nối tuần tự toàn bộ luồng này rồi mới sắp xếp, chương trình có thể phải đọc lại và sắp xếp tất cả bản ghi. Khi từng luồng đã có thứ tự, k-way merge tận dụng thứ tự sẵn có và chỉ cần chọn phần tử nhỏ nhất trong các đầu luồng.

Với \(N\) bản ghi tổng cộng, mỗi bản ghi được đọc một lần và ghi một lần trong một lượt ghép. Chi phí I/O của lượt ghép vì thế có thể tỷ lệ với \(N\), nếu bộ đệm được tổ chức để truyền theo khối.

## 3. Mô hình bộ nhớ ngoài

Để phân tích I/O, dùng mô hình bộ nhớ ngoài (external-memory model):

- \(N\): tổng số bản ghi cần xử lý.
- \(M\): số bản ghi hoặc đơn vị dữ liệu có thể giữ trong bộ nhớ trong.
- \(B\): số bản ghi trong một khối I/O.
- \(k\): số luồng đầu vào được ghép đồng thời.

Một lần đọc hoặc ghi một khối \(B\) bản ghi được tính là một phép I/O. Chi phí CPU để so sánh và cập nhật cấu trúc dữ liệu được phân tích riêng.

Nếu dữ liệu lớn hơn RAM, đọc từng bản ghi riêng có thể gây nhiều thao tác I/O nhỏ. Bộ đệm gom \(B\) bản ghi thành một khối, nên một lần đọc đưa nhiều dữ liệu vào RAM và một lần ghi đẩy nhiều dữ liệu ra thiết bị.

Trong mô hình này, một lượt quét tuần tự \(N\) bản ghi cần xấp xỉ:

\[
\left\lceil\frac{N}{B}\right\rceil
\]

phép đọc khối. Nếu vừa đọc vừa ghi toàn bộ dữ liệu, chi phí I/O xấp xỉ:

\[
2\left\lceil\frac{N}{B}\right\rceil.
\]

Khi chỉ quan tâm bậc tiệm cận, một lượt quét tuần tự có chi phí \(\Theta(N/B)\) I/O.

## 4. Cấp bộ đệm cho các luồng

Để ghép \(k\) luồng theo khối, cách cơ bản là cấp:

- Một bộ đệm đầu vào kích thước \(B\) cho mỗi luồng.
- Một bộ đệm đầu ra kích thước \(B\).
- Một cấu trúc nhỏ lưu phần tử đầu hiện tại của mỗi luồng và trạng thái đọc.

Phần bộ nhớ dành cho các bộ đệm là:

\[
(k+1)B.
\]

Để mọi bộ đệm cùng nằm trong RAM:

\[
(k+1)B\le M.
\]

Do đó số luồng đầu vào tối đa theo ngân sách bộ đệm cơ bản là:

\[
k\le \left\lfloor\frac{M}{B}\right\rfloor-1.
\]

Trong thực tế cần dành thêm RAM cho heap hoặc cây chọn, metadata, bộ đệm của hệ điều hành và các cấu trúc khác. Vì vậy, fan-in thường được chọn nhỏ hơn giới hạn lý thuyết.

Nếu dùng hai bộ đệm cho mỗi luồng để đọc trước trong khi xử lý bộ đệm hiện tại, lượng RAM tăng lên. Ví dụ, cấp hai khối đầu vào cho mỗi luồng và một khối đầu ra cần:

\[
(2k+1)B\le M.
\]

Đọc trước có thể giảm thời gian chờ I/O, nhưng làm giảm số luồng có thể ghép đồng thời.

## 5. Chọn phần tử tiếp theo bằng quét tuyến tính

Cách đơn giản nhất là giữ một phần tử đầu hiện tại của mỗi luồng. Mỗi bước:

1. So sánh tối đa \(k\) phần tử đầu.
2. Chọn phần tử nhỏ nhất.
3. Ghi nó vào bộ đệm đầu ra.
4. Đọc phần tử tiếp theo từ chính luồng vừa được chọn.
5. Lặp cho đến khi mọi luồng hết dữ liệu.

Nếu có \(N\) bản ghi, mỗi bước quét tối đa \(k\) phần tử, nên số phép so sánh có cận:

\[
O(Nk).
\]

Cách này phù hợp khi \(k\) rất nhỏ hoặc số bản ghi ít. Khi \(k\) lớn, quét tất cả đầu luồng ở mỗi bước gây nhiều phép so sánh không cần thiết.

## 6. Dùng min-heap để ghép k luồng

Min-heap lưu phần tử đầu hiện tại của mỗi luồng. Gốc heap luôn chứa phần tử nhỏ nhất. Mỗi bước:

1. Lấy phần tử ở gốc heap và ghi vào đầu ra.
2. Đọc phần tử tiếp theo từ cùng luồng đó.
3. Thay phần tử ở gốc bằng phần tử mới.
4. Nếu luồng đã hết, loại nút đó khỏi heap.
5. Khôi phục tính chất min-heap.

Giả mã:

    mergeStreams(streams):
        heap = empty min-heap

        for each stream i:
            if stream i has a first record:
                heap.insert((key(first record), i, first record))

        while heap is not empty:
            (key, i, record) = heap.extractMin()
            outputBuffer.append(record)

            if outputBuffer is full:
                flush outputBuffer

            if stream i has another record:
                nextRecord = stream i.readNext()
                heap.insert((key(nextRecord), i, nextRecord))

        flush remaining outputBuffer

Khởi tạo heap cần \(O(k)\) hoặc \(O(k\log k)\) tùy cách xây dựng. Mỗi bản ghi được đưa vào và lấy ra một số lần hằng số; mỗi thao tác heap tốn \(O(\log k)\). Vì vậy chi phí CPU là:

\[
O(N\log k).
\]

Bộ nhớ cho heap là \(O(k)\) phần tử đầu, ngoài các bộ đệm đầu vào và đầu ra.

## 7. Phân tích I/O của một lượt k-way merge

Giả sử tất cả \(k\) bộ đệm đầu vào và bộ đệm đầu ra vừa trong RAM. Mỗi luồng được đọc tuần tự. Tổng số bản ghi đọc là \(N\), nên số khối đọc là xấp xỉ \(N/B\). Đầu ra cũng có \(N\) bản ghi, nên cần xấp xỉ \(N/B\) khối ghi.

Do đó:

\[
IO_{\mathrm{merge}}(N)=
\Theta\left(\frac{N}{B}\right)
\]

cho một lượt ghép, không kể số khối cuối cùng chưa đầy.

Đáng chú ý, số luồng \(k\) ảnh hưởng đến chi phí CPU qua heap, nhưng nếu tất cả bộ đệm được cấp đủ, số phép I/O vẫn tuyến tính theo tổng kích thước dữ liệu. Tăng fan-in giúp giảm số lượt ghép trong external sort, nhưng làm heap lớn hơn và tăng áp lực RAM.

Nếu đọc từng bản ghi bằng thao tác I/O riêng, số lần đọc có thể lên đến \(N\), thay vì \(N/B\). Bộ đệm giúp gom truy cập thành các khối lớn và tận dụng băng thông tuần tự.

## 8. Ghép nhiều hơn số luồng có thể giữ trong RAM

Nếu có \(R\) luồng đã sắp xếp nhưng RAM chỉ cho phép ghép \(k<R\) luồng cùng lúc, cần ghép theo nhiều lượt:

1. Chia \(R\) luồng thành các nhóm, mỗi nhóm tối đa \(k\) luồng.
2. Ghép từng nhóm thành một luồng mới đã sắp xếp.
3. Lặp lại trên các luồng mới cho đến khi chỉ còn một luồng.

Sau mỗi lượt, số luồng giảm xấp xỉ một hệ số \(k\). Số lượt cần thiết là:

\[
P=\left\lceil\log_k R\right\rceil
\]

với \(k>1\), bỏ qua các chi tiết làm tròn và nhóm cuối.

Mỗi lượt đọc và ghi toàn bộ \(N\) bản ghi, nên chi phí I/O tổng quát là:

\[
IO=O\left(\frac{N}{B}\left\lceil\log_k R\right\rceil\right).
\]

Nếu dữ liệu ban đầu chưa được sắp xếp, bước tạo các run ban đầu cũng cần được tính. Khi đã có \(R\) run đã sắp xếp, công thức trên mô tả phần ghép.

## 9. External merge sort và lựa chọn fan-in

External merge sort thường tạo các run ban đầu bằng cách đọc từng đoạn vừa RAM, sắp xếp trong bộ nhớ rồi ghi ra đĩa. Nếu RAM chứa \(M\) bản ghi, số run ban đầu xấp xỉ:

\[
R_0=\left\lceil\frac{N}{M}\right\rceil.
\]

Ở mỗi lượt trộn, số run giảm theo fan-in \(k\). Với bộ đệm cơ bản, \(k\) có bậc \(M/B\), vì cần một khối cho mỗi luồng và một khối đầu ra. Số lượt trộn có bậc:

\[
\Theta\left(\log_{M/B}\frac{N}{B}\right)
\]

trong miền tham số thông thường của external sorting.

Chi phí I/O tối ưu tiệm cận cho sắp xếp ngoài bộ nhớ có dạng:

\[
\Theta\left(
\frac{N}{B}
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right),
\]

thường viết gọn:

\[
\Theta\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
\]

khi số lượt trộn chi phối. Công thức giả định \(M\) đủ lớn so với \(B\), các khối có kích thước đồng nhất và mô hình tính chi phí một lần đọc/ghi khối.

Tăng \(M\) hoặc \(B\) làm thay đổi fan-in và số lượt trộn. Tăng RAM cho phép giữ nhiều bộ đệm hơn và ghép nhiều run hơn trong một lượt, giảm số lần phải đọc/ghi lại toàn bộ dữ liệu.

## 10. Ví dụ tính fan-in và số lượt

Giả sử:

- RAM có thể giữ \(M=1.000.000\) bản ghi.
- Một khối có \(B=10.000\) bản ghi.
- Có \(R=100\) run đã sắp xếp.

Nếu dành một khối cho mỗi luồng và một khối đầu ra, giới hạn lý thuyết là:

\[
k\le\frac{1.000.000}{10.000}-1=99.
\]

Với fan-in 99, có thể ghép 99 run ở lượt đầu và run còn lại ở lượt tiếp theo, sau đó ghép hai kết quả. Trong thực tế, cần trừ RAM cho heap, metadata, ứng dụng và các bộ đệm phụ, nên có thể chọn fan-in thấp hơn.

Nếu chỉ chọn fan-in 10, số lượt ghép cần xấp xỉ:

\[
\lceil\log_{10}100\rceil=2.
\]

Nếu chọn fan-in 99, số lượt vẫn có thể cần 2 vì 100 run chưa thể ghép trong một lượt với giới hạn 99. Ví dụ cho thấy fan-in lớn không bảo đảm luôn giảm số lượt nếu số run vượt giới hạn vừa đủ; cần xét phép chia nhóm và cấu hình thực tế.

## 11. Cây chọn và tournament tree

Min-heap là cấu trúc phổ biến, nhưng có thể dùng cây chọn (tournament tree). Mỗi lá lưu đầu luồng; nút trong lưu luồng có khóa nhỏ hơn giữa hai nhánh con. Gốc cho biết luồng chứa phần tử nhỏ nhất.

Khi lấy một phần tử từ luồng \(i\), chỉ cần cập nhật đường từ lá \(i\) lên gốc. Cây có chiều cao \(O(\log k)\), nên mỗi lần cập nhật cần \(O(\log k)\) phép so sánh.

Tournament tree có thể có hằng số thao tác tốt trong một số cài đặt vì đường cập nhật được xác định trực tiếp. Heap thường gọn và có sẵn trong thư viện. Cả hai đều cho cận CPU \(O(N\log k)\) và bộ nhớ \(O(k)\).

Nếu khóa có thể bằng nhau, cần quy tắc phá hòa ổn định. Có thể so sánh bộ ba:

\[
(\text{khóa},\text{mã luồng},\text{số thứ tự trong luồng}).
\]

Quy tắc này tạo thứ tự toàn phần và giúp kết quả có tính xác định. Nếu cần tính ổn định toàn cục theo thứ tự ban đầu, mã luồng và chỉ số bản ghi cần được chọn theo quy tắc phù hợp với ngữ nghĩa dữ liệu.

## 12. Tận dụng tính cục bộ bằng bộ đệm

Tính cục bộ không gian xuất hiện khi các bản ghi gần nhau trên đĩa được đọc cùng một khối. Tính cục bộ thời gian xuất hiện khi dữ liệu vừa đọc được dùng lại trước khi bị thay thế.

Trong k-way merge:

- Mỗi luồng được đọc tuần tự theo từng khối, tận dụng cục bộ không gian.
- Bộ đệm giữ các bản ghi đã đọc trong RAM, tránh đọc lặp lại cùng khối.
- Heap chỉ giữ một phần tử đầu mỗi luồng, nên metadata điều khiển nhỏ so với toàn bộ dữ liệu.
- Đầu ra được tích lũy thành khối trước khi ghi, giảm số lần ghi nhỏ.

Nếu mỗi luồng chỉ đọc một bản ghi rồi gọi hệ thống I/O, chương trình có thể tạo nhiều truy cập nhỏ và giảm hiệu quả thiết bị lưu trữ. Đọc theo khối giúp hệ thống thực hiện truy cập tuần tự và tận dụng băng thông.

## 13. Đọc trước và ghi theo lô

Trong khi CPU xử lý các bản ghi hiện có trong bộ đệm, hệ thống có thể đọc trước khối kế tiếp. Khi bộ đệm hiện tại gần cạn, dữ liệu mới đã sẵn sàng và giảm thời gian chờ.

Một thiết kế double buffering dùng hai khối cho mỗi luồng:

1. CPU tiêu thụ khối A.
2. Bộ phận I/O đọc khối tiếp theo vào B.
3. Khi A hết, đổi vai trò A và B.
4. Tiếp tục đọc trước vào khối còn lại.

Đọc trước hiệu quả khi thiết bị và CPU có thể hoạt động chồng lấp. Nếu RAM hạn chế, dùng hai khối mỗi luồng làm giảm fan-in khả dụng. Nếu luồng chậm hoặc bị ngắt quãng, bộ đệm có thể không được lấp đầy đúng thời điểm.

Đầu ra cũng nên được ghi theo khối. Khi bộ đệm đầu ra đầy, ghi một lần rồi tái sử dụng vùng nhớ. Ghi theo lô giúp giảm số system call và cải thiện hiệu suất ghi tuần tự.

## 14. Luồng dữ liệu không đồng tốc và backpressure

Trong hệ thống thực, các nguồn có thể phát dữ liệu với tốc độ khác nhau. Một luồng có thể nhanh, một luồng có thể chậm do mạng hoặc thiết bị. Nếu bộ tiêu thụ đòi phần tử tiếp theo từ luồng chậm, các luồng nhanh có thể tiếp tục tạo dữ liệu và làm bộ đệm tăng không giới hạn.

Backpressure (áp lực ngược) là cơ chế điều tiết tốc độ giữa nguồn và bộ tiêu thụ:

- Giới hạn dung lượng bộ đệm cho từng luồng.
- Tạm dừng hoặc giảm tốc nguồn khi bộ đệm đầy.
- Ưu tiên đọc luồng sắp cạn bộ đệm khi cần duy trì tiến độ.
- Đặt timeout hoặc chính sách xử lý khi một nguồn không phát dữ liệu.
- Ghi nhận trạng thái kết thúc, lỗi và khoảng trống của từng nguồn.

Nếu mục tiêu là ghép theo thứ tự khóa, không thể tùy ý bỏ qua luồng đang chậm nếu phần tử tiếp theo của nó có thể nhỏ hơn các phần tử đã nhận từ luồng khác. Hệ thống phải có đủ thông tin để biết một luồng chưa phát dữ liệu không thể đưa ra khóa nhỏ hơn, chẳng hạn watermark hoặc giới hạn khóa tối thiểu tiếp theo. Nếu không có bảo đảm đó, việc phát đầu ra có thứ tự có thể phải chờ.

## 15. Ghép luồng sự kiện theo thời gian

Giả sử có ba máy phát log, mỗi máy gửi sự kiện theo dấu thời gian tăng dần. Ta muốn hợp nhất thành một dòng thời gian toàn cục.

Nếu mỗi nguồn bảo đảm sự kiện đến theo thứ tự và không có sự kiện cũ đến muộn, k-way merge trực tiếp được. Nhưng trong hệ thống phân tán, mạng có thể trễ và các máy có thể gửi sự kiện không đồng tốc. Khi đó, dấu thời gian của phần tử tiếp theo chưa nhận có thể nhỏ hơn phần tử đã thấy ở nguồn khác.

Một watermark \(w_i\) của nguồn \(i\) có thể biểu thị rằng nguồn đó sẽ không còn phát sự kiện có thời gian nhỏ hơn \(w_i\). Hệ thống có thể an toàn phát các sự kiện có khóa không vượt quá watermark nhỏ nhất của mọi nguồn đang hoạt động, tùy định nghĩa watermark và quy tắc xử lý sự kiện muộn.

Điều này cho thấy ghép luồng trực tuyến cần cả cấu trúc dữ liệu và hợp đồng về thứ tự đến. Heap chỉ chọn nhỏ nhất trong những phần tử đã biết; nó không thể chứng minh rằng một nguồn im lặng sẽ không phát ra phần tử nhỏ hơn.

## 16. Chi phí CPU và I/O cần được tách riêng

Với \(N\) bản ghi và \(k\) luồng:

- Chi phí CPU dùng min-heap hoặc tournament tree: \(O(N\log k)\) phép so sánh/cập nhật.
- Chi phí I/O của một lượt ghép có bộ đệm đầy đủ: \(\Theta(N/B)\) khối đọc và \(\Theta(N/B)\) khối ghi.
- Bộ nhớ bộ đệm cơ bản: \((k+1)B\), cộng \(O(k)\) metadata.

Một biểu thức tổng quát:

\[
T_{\mathrm{total}}
=T_{\mathrm{CPU}}+T_{\mathrm{I/O}}+T_{\mathrm{wait}},
\]

trong đó \(T_{\mathrm{wait}}\) là thời gian chờ thiết bị hoặc nguồn dữ liệu. Trong mô hình I/O thuần túy, ta đếm số khối và không trực tiếp đo thời gian chờ. Trong hệ thống thực, độ trễ thiết bị, băng thông, hàng đợi và mức độ chồng lấp CPU/I/O ảnh hưởng thời gian đồng hồ.

Nếu CPU có thể xử lý trong lúc thiết bị đọc trước, thời gian tổng có thể gần với thành phần lớn hơn giữa thời gian CPU và I/O thay vì tổng đơn giản. Nhưng nếu pipeline bị chặn bởi nguồn chậm, thời gian chờ vẫn có thể chi phối.

## 17. Khi nào ghép nhiều luồng không phù hợp?

K-way merge phù hợp khi các luồng đã sắp xếp theo cùng khóa và có thể đọc tuần tự. Nó không tự giải quyết các tình huống sau:

- Một hoặc nhiều luồng chưa được sắp xếp.
- Các luồng dùng quy tắc so sánh hoặc chuẩn hóa khóa khác nhau.
- Không có giới hạn về bộ đệm và nguồn có thể phát dữ liệu nhanh vô hạn.
- Một nguồn trực tuyến không cung cấp watermark hoặc bảo đảm khóa tối thiểu tiếp theo.
- Số luồng quá lớn so với RAM, khiến phải tạo thêm nhiều lượt trộn.
- Bản ghi có kích thước biến đổi lớn, làm một khối không chứa được số lượng bản ghi cố định.

Nếu luồng chưa sắp xếp, cần sắp xếp riêng hoặc dùng một cấu trúc khác. Nếu số luồng vượt fan-in, ghép theo nhiều tầng. Nếu bản ghi có kích thước biến đổi, ngân sách nên tính theo byte thay vì chỉ số bản ghi.

## 18. Quy trình thiết kế và phân tích

Khi cần ghép nhiều nguồn dữ liệu, hãy lần lượt:

1. **Xác định thứ tự chung.** Các luồng có được sắp xếp theo cùng khóa và cùng quy tắc so sánh không?
2. **Đếm dữ liệu.** Có bao nhiêu luồng, tổng \(N\) bản ghi và kích thước bản ghi?
3. **Xác định mô hình I/O.** Kích thước khối \(B\), bộ nhớ khả dụng \(M\), và chi phí đọc/ghi.
4. **Tính fan-in.** Dành ít nhất một khối cho mỗi luồng và một khối đầu ra; trừ phần RAM cho metadata và ứng dụng.
5. **Chọn cấu trúc chọn nhỏ nhất.** Dùng quét tuyến tính cho \(k\) nhỏ, heap hoặc tournament tree khi \(k\) lớn.
6. **Định nghĩa chính sách hòa.** Xác định thứ tự khi nhiều luồng có khóa bằng nhau.
7. **Tổ chức bộ đệm.** Đọc theo khối, ghi theo khối; cân nhắc double buffering và read-ahead.
8. **Tính chi phí CPU.** Với heap, dùng \(O(N\log k)\); tính thêm chi phí so sánh khóa nếu khóa dài.
9. **Tính chi phí I/O.** Một lượt ghép đọc và ghi toàn bộ dữ liệu; nhiều lượt làm tăng số lần truyền.
10. **Xử lý nguồn không đồng tốc.** Đặt giới hạn bộ đệm, backpressure, watermark hoặc chính sách chờ.
11. **Đo thực nghiệm.** Ghi số khối đọc/ghi, tỷ lệ bộ đệm trúng, thời gian CPU, thời gian chờ và fan-in thực tế.

## 19. Những lỗi thường gặp

**Ghép các luồng chưa được sắp xếp.** Chọn phần tử nhỏ nhất trong các đầu luồng chỉ đúng nếu mỗi luồng đã có thứ tự tăng theo cùng khóa.

**Cấp quá nhiều luồng mà không dành bộ đệm đầu ra.** Mỗi luồng cần vùng đọc; đầu ra cũng cần vùng ghi. Bỏ quên bộ đệm đầu ra có thể làm fan-in vượt RAM.

**Đếm bản ghi thay cho khối I/O.** Đọc \(N\) bản ghi theo từng thao tác nhỏ có thể tốn nhiều I/O hơn đọc theo khối \(B\) bản ghi.

**Cho rằng tăng fan-in luôn miễn phí.** Heap lớn hơn, nhiều bộ đệm hơn và ít RAM cho ứng dụng hơn. Fan-in phải cân bằng số lượt trộn với chi phí bộ nhớ và CPU.

**Dùng quét tuyến tính cho số luồng rất lớn.** Mỗi bản ghi phải so sánh với tối đa \(k\) đầu luồng, tạo chi phí \(O(Nk)\). Heap giảm phần chọn còn \(O(N\log k)\).

**Không xử lý khóa bằng nhau.** Nếu cần kết quả ổn định, phải quy định cách phá hòa bằng mã luồng hoặc số thứ tự bản ghi.

**Bỏ qua nguồn chậm trong ghép trực tuyến.** Phần tử nhỏ hơn có thể còn nằm ở nguồn chưa phát dữ liệu. Cần watermark hoặc một bảo đảm thứ tự đến trước khi phát kết quả.

**Nhầm chi phí I/O với thời gian CPU.** Một thuật toán có ít phép so sánh vẫn có thể chậm do đọc/ghi nhiều lượt hoặc chờ nguồn dữ liệu.

## 20. Bài tập tự kiểm tra

### Bài 1. Tính bộ đệm và fan-in

RAM dành cho ghép là \(M=256\) MiB, khối đọc/ghi có kích thước \(B=1\) MiB. Nếu dành một khối cho mỗi luồng và một khối đầu ra, fan-in tối đa theo mô hình đơn giản là bao nhiêu?

**Gợi ý:** Dùng điều kiện \((k+1)B\le M\); trong thực tế còn phải dành chỗ cho heap và metadata.

### Bài 2. Chi phí CPU và I/O

Có \(k=64\) luồng và tổng cộng \(N=10^8\) bản ghi. Hãy nêu bậc chi phí CPU của min-heap và số khối đọc/ghi nếu mỗi khối chứa \(B=10^4\) bản ghi, giả sử ghép trong một lượt.

**Gợi ý:** CPU là \(O(N\log k)\); số khối đọc và ghi mỗi chiều xấp xỉ \(N/B\).

### Bài 3. Nhiều lượt trộn

Có 1.000 run đã sắp xếp nhưng fan-in chỉ bằng 10. Cần khoảng bao nhiêu lượt ghép để còn một run? Nếu mỗi lượt đọc và ghi toàn bộ dữ liệu, số lượt ảnh hưởng thế nào đến I/O?

**Gợi ý:** Dùng \(\lceil\log_{10}1000\rceil\), rồi nhân số lượt với chi phí một lượt.

### Bài 4. Nguồn sự kiện trực tuyến

Ba nguồn log đều phát dấu thời gian tăng dần, nhưng một nguồn có thể gửi sự kiện muộn qua mạng. Vì sao heap chỉ giữ đầu hiện tại của mỗi nguồn chưa đủ để phát ra thứ tự toàn cục an toàn? Watermark giúp giải quyết điều gì?

**Gợi ý:** Xét sự kiện nhỏ hơn có thể vẫn chưa đến từ nguồn chậm.

### Bài 5. Đọc trước và RAM

Một hệ thống muốn dùng hai khối đầu vào cho mỗi luồng để đọc trước và một khối đầu ra. Hãy viết bất đẳng thức RAM và so sánh fan-in với thiết kế chỉ dùng một khối đầu vào mỗi luồng.

**Gợi ý:** Dùng \((2k+1)B\le M\) và so sánh với \((k+1)B\le M\).

## 21. Kết luận

Ghép nhiều luồng đã sắp xếp cho phép tạo một dòng dữ liệu có thứ tự mà không cần sắp xếp lại toàn bộ bản ghi. Min-heap hoặc tournament tree chọn phần tử nhỏ nhất trong các đầu luồng với chi phí CPU \(O(N\log k)\), trong khi bộ đệm theo khối giúp một lượt ghép chỉ cần \(\Theta(N/B)\) khối đọc và cùng bậc khối ghi.

Số luồng ghép đồng thời bị giới hạn bởi RAM dành cho bộ đệm: tối thiểu cần một khối cho mỗi luồng và một khối đầu ra. Khi số run vượt fan-in, phải ghép qua nhiều lượt, làm tăng I/O. Thiết kế tốt cần cân bằng fan-in, kích thước bộ đệm, đọc trước, ghi theo lô, chi phí CPU và tốc độ nguồn; với luồng trực tuyến, còn phải có cơ chế watermark hoặc bảo đảm tương đương để không phát dữ liệu sai thứ tự.
