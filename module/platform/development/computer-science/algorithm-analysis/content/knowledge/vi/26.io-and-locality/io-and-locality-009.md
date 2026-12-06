# Kích thước tập dữ liệu đang dùng và tỉ lệ trúng bộ nhớ đệm

Hai chương trình có thể thực hiện cùng số phép toán nhưng có thời gian chạy rất khác nhau vì chúng truy cập dữ liệu theo những cách khác nhau. Một chương trình liên tục dùng lại một vùng dữ liệu nhỏ có thể giữ phần lớn dữ liệu trong cache. Chương trình khác quét một vùng lớn hoặc nhảy giữa nhiều địa chỉ có thể phải chờ bộ nhớ thường xuyên. Để hiểu khác biệt này, cần phân biệt kích thước toàn bộ dữ liệu với kích thước tập dữ liệu đang được dùng trong một giai đoạn, rồi xem tập đang dùng có phù hợp với dung lượng cache hay không.

Tỉ lệ trúng cache (cache hit ratio) cho biết phần truy cập được phục vụ ở một tầng cache. Tỉ lệ trượt (miss ratio) cho biết phần còn lại phải đi xuống tầng bộ nhớ chậm hơn. Hai đại lượng này gắn với mẫu truy cập, kích thước cache, kích thước dòng cache, cách ánh xạ và chính sách thay thế. Vì vậy, chỉ biết tổng số byte của dữ liệu chưa đủ để dự đoán hiệu năng.

Bài học thuộc chương **I/O và tính cục bộ** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kích thước toàn bộ tập dữ liệu với working set của một giai đoạn thực thi.
- Mô tả cache line, các tầng cache và dung lượng hữu hiệu.
- Tính hit ratio, miss ratio và thời gian truy cập bộ nhớ trung bình.
- Giải thích vai trò của tính cục bộ theo thời gian và không gian.
- Dùng reuse distance để hiểu khi nào một lần truy cập có thể trúng cache.
- Phân tích ví dụ quét mảng, duyệt ma trận và truy cập bảng băm.
- Thiết kế benchmark thay đổi working set và đo hit/miss một cách có kiểm soát.

## 1. Kích thước dữ liệu và working set

### 1.1. Kích thước toàn bộ dữ liệu

Gọi D là tổng kích thước dữ liệu của bài toán, tính bằng byte hoặc số phần tử. D có thể là kích thước tệp, mảng, bảng dữ liệu, đồ thị hoặc cơ sở dữ liệu. D cho biết lượng dữ liệu tồn tại, nhưng không cho biết chương trình đang dùng bao nhiêu dữ liệu tại một thời điểm.

Ví dụ, một ứng dụng có thể lưu bảng 20 GB trên SSD nhưng tại một thời điểm chỉ xử lý một nhóm bản ghi vài MB. Ngược lại, một thuật toán có thể liên tục truy cập ngẫu nhiên vào nhiều vùng phân tán của toàn bộ bảng. Hai workload có cùng D nhưng working set khác nhau.

### 1.2. Working set

Working set là tập các khối dữ liệu mà chương trình thực sự tham chiếu trong một khoảng quan sát hoặc trong một pha tính toán. Gọi W(t, Δ) là tập các khối khác nhau được truy cập trong Δ tham chiếu gần nhất trước thời điểm t:

~~~text
W(t, Δ) = {block x | x được tham chiếu trong cửa sổ Δ gần nhất}
~~~

Kích thước working set có thể đo bằng số khối, số byte hoặc số trang. Nếu mỗi khối có B byte và working set chứa k khối khác nhau, kích thước biểu diễn là kB byte. Trong thực tế, các khối có thể có kích thước khác nhau ở các tầng: cache line, trang bộ nhớ ảo hoặc block lưu trữ.

Tham số Δ xác định cửa sổ quan sát. Δ nhỏ nhấn mạnh dữ liệu nóng trong một đoạn ngắn; Δ lớn có thể bao gồm nhiều pha và làm working set có vẻ lớn hơn. Vì vậy, khi nói một chương trình có working set 8 MB, cần nói rõ đó là pha nào hoặc cửa sổ nào.

### 1.3. Working set thay đổi theo pha

Một chương trình thường có nhiều pha:

1. Đọc và phân tích đầu vào.
2. Xây dựng cấu trúc dữ liệu.
3. Thực hiện truy vấn hoặc vòng lặp chính.
4. Ghi kết quả.

Mỗi pha có thể dùng tập dữ liệu khác nhau. Chẳng hạn, pha xây dựng chỉ mục có thể truy cập gần như toàn bộ dữ liệu, còn pha truy vấn chỉ dùng một tập khóa và nút cây thường xuyên. Đánh giá cả chương trình bằng một kích thước working set duy nhất có thể che khuất khác biệt giữa các pha.

### Ví dụ

Một bảng có 100 triệu bản ghi, mỗi bản ghi trung bình 64 byte, có kích thước dữ liệu thô khoảng 6,4 GB. Nếu một truy vấn chỉ cần một tập con gồm 50.000 bản ghi, phần dữ liệu thô đang dùng tương đương khoảng 3,2 MB. Con số 3,2 MB chưa tính chỉ mục, con trỏ, metadata và các khối phụ trợ, nhưng nó mô tả vùng hoạt động của truy vấn tốt hơn con số 6,4 GB.

## 2. Cache và các tầng bộ nhớ

Bộ nhớ máy tính được tổ chức thành nhiều tầng có dung lượng và độ trễ khác nhau. Một mô hình khái quát:

~~~text
Thanh ghi CPU
    ↓
Cache L1
    ↓
Cache L2
    ↓
Cache L3 / LLC
    ↓
RAM
    ↓
SSD / đĩa / lưu trữ từ xa
~~~

Các tầng gần CPU thường nhanh hơn và nhỏ hơn. Cache giữ các dòng dữ liệu được dự đoán sẽ cần lại, để CPU không phải truy cập RAM cho mọi lần đọc. RAM lại có thể được hỗ trợ bởi page cache của hệ điều hành và tầng lưu trữ.

### 2.1. Cache line

Cache thường truyền và lưu dữ liệu theo dòng (cache line), không phải từng byte độc lập. Gọi B là kích thước một cache line. Khi một lệnh đọc một byte trong line chưa có ở cache, phần cứng thường nạp cả line chứa byte đó.

Ví dụ, nếu B = 64 byte và một mảng gồm số nguyên 8 byte được duyệt tuần tự, một line có thể chứa 8 phần tử liên tiếp. Sau khi line được nạp, các phần tử còn lại trong line có thể được đọc mà không cần nạp thêm line từ tầng dưới.

Kích thước B trong ví dụ chỉ để minh họa; khi đo trên máy thật, hãy đọc thông số của nền tảng hoặc đo hành vi thay vì mặc định mọi hệ thống có cùng kích thước line.

### 2.2. Dung lượng cache

Gọi C là dung lượng cache của một tầng và B là kích thước line. Số line tối đa của cache là:

~~~text
L = C / B
~~~

Nếu C = 256 KiB và B = 64 byte, cache có 4.096 line. Tuy nhiên, chương trình không nhất thiết sử dụng được toàn bộ C cho dữ liệu của riêng mình. Cache còn chứa lệnh, stack, dữ liệu của luồng khác và các vùng đang hoạt động khác. Cấu trúc ánh xạ và xung đột cũng có thể khiến một số line bị đẩy ra sớm.

Do đó, điều kiện working set nhỏ hơn C là một chỉ báo thuận lợi, không phải bảo đảm mọi truy cập đều trúng cache. Cần xét working set thực tế của từng tầng, số line có thể dùng, associativity và mẫu tham chiếu.

### 2.3. Cache theo tập và tính kết hợp

Cache có thể ánh xạ một line bộ nhớ vào một vị trí duy nhất (direct-mapped), vào một nhóm vị trí (set-associative) hoặc vào bất kỳ vị trí nào (fully associative). Trong cache set-associative, mỗi set có một số way cố định. Hai địa chỉ khác nhau có thể cùng ánh xạ vào một set; nếu số line hoạt động trong set vượt số way, chúng có thể thay thế lẫn nhau dù tổng working set vẫn nhỏ hơn dung lượng cache.

Điều này giải thích hiện tượng conflict miss: working set về tổng thể có vẻ vừa cache nhưng cách bố trí địa chỉ làm các line cạnh tranh trong cùng set. Tăng dung lượng cache có thể không giải quyết triệt để nếu xung đột ánh xạ vẫn tồn tại.

## 3. Hit ratio và miss ratio

Với một tầng cache, gọi H là số lần truy cập được phục vụ trực tiếp từ tầng đó và M là số lần truy cập bị trượt, với tổng N = H+M. Khi tính trên cùng một loại tham chiếu:

~~~text
hit_ratio  h = H / N
miss_ratio m = M / N = 1 - h
~~~

Ví dụ, trong 1.000.000 lần truy cập, nếu 950.000 lần trúng L1 và 50.000 lần trượt L1, thì:

~~~text
h_L1 = 0,95 = 95%
m_L1 = 0,05 = 5%
~~~

Hit ratio càng cao thường càng tốt vì nhiều truy cập được phục vụ ở tầng nhanh. Tuy nhiên, hit ratio không cho biết đầy đủ thời gian: một workload có 99% hit nhưng 1% miss phải chờ rất lâu có thể vẫn chậm hơn workload có hit ratio thấp hơn nhưng miss penalty nhỏ.

### 3.1. Hit ratio có điều kiện ở từng tầng

Với nhiều tầng cache, cần phân biệt:

- Hit ratio L1: tỷ lệ trong tất cả yêu cầu mà L1 phục vụ.
- Hit ratio L2 có điều kiện: tỷ lệ trong số yêu cầu đã trượt L1 mà L2 phục vụ.
- Hit ratio L3 có điều kiện: tỷ lệ trong số yêu cầu đã trượt L1 và L2 mà L3 phục vụ.

Nếu L1 có hit ratio 95%, L2 có hit ratio 80% trong các yêu cầu đi tới L2, thì tỷ lệ yêu cầu ban đầu được L2 phục vụ là 5% × 80% = 4%. Không được cộng trực tiếp 95% và 80% vì hai tỷ lệ có mẫu số khác nhau.

### 3.2. Các loại cache miss

Một cách phân loại phổ biến gồm:

1. **Compulsory miss:** lần truy cập đầu tiên đến một line; line chưa từng được nạp.
2. **Capacity miss:** working set cần dùng vượt khả năng chứa hữu hiệu của cache, khiến line bị thay thế trước khi được dùng lại.
3. **Conflict miss:** các line cạnh tranh cùng set hoặc vị trí ánh xạ.

Ở hệ thống đa lõi còn có coherence miss hoặc invalidation do giao thức nhất quán cache. Một line có thể bị vô hiệu hóa vì lõi khác ghi vào vùng dữ liệu được chia sẻ. Các bộ đếm phần cứng có thể phân loại miss theo cách riêng của nhà sản xuất, vì vậy phải đọc định nghĩa sự kiện trước khi diễn giải.


## 4. Thời gian truy cập trung bình

Hit ratio cho biết tần suất trúng, còn thời gian truy cập trung bình kết hợp cả thời gian hit và chi phí miss.

Với một tầng cache, gọi:

- T_hit: thời gian phục vụ một lần hit.
- T_miss: phần chi phí bổ sung khi miss để lấy dữ liệu từ tầng dưới.
- h: hit ratio; m = 1-h là miss ratio.

Mô hình đơn giản cho thời gian truy cập trung bình (Average Memory Access Time, AMAT) là:

~~~text
AMAT = T_hit + m * T_miss
~~~

Nếu T_hit = 4 ns, miss ratio m = 0,05 và miss penalty T_miss = 60 ns, ta có:

~~~text
AMAT = 4 + 0,05 * 60 = 7 ns
~~~

Đây là mô hình tuần tự đơn giản. CPU hiện đại có thể chồng lấp nhiều truy cập, thực hiện out-of-order hoặc dùng prefetch, nên thời gian quan sát của cả chương trình không luôn bằng AMAT nhân với số lần truy cập. Dù vậy, AMAT giúp hiểu tác động của hit ratio và miss penalty.

### 4.1. Nhiều tầng cache

Với L1, L2 và RAM, đặt:

- T1: thời gian tra L1.
- T2: chi phí tra L2 khi đã trượt L1.
- Tm: chi phí lấy dữ liệu từ RAM khi đã trượt L2.
- m1: tỷ lệ trượt L1 trên mọi yêu cầu.
- m2: tỷ lệ trượt L2 trong các yêu cầu đã tới L2.

Khi các tầng được truy cập tuần tự, công thức là:

~~~text
AMAT = T1 + m1 * (T2 + m2 * Tm)
~~~

Ví dụ, T1 = 4 ns, T2 = 12 ns, Tm = 80 ns, m1 = 0,05 và m2 = 0,20. Khi đó:

~~~text
AMAT = 4 + 0,05 * (12 + 0,20 * 80)
      = 4 + 0,05 * 28
      = 5,4 ns
~~~

Tỷ lệ yêu cầu được phục vụ ở RAM là m1*m2 = 0,01, tức 1% tổng số yêu cầu. Tỷ lệ yêu cầu được L2 phục vụ là m1*(1-m2) = 0,04, tức 4%. Các tỷ lệ này là tỷ lệ toàn cục; m2 ban đầu là hit/miss có điều kiện trên những yêu cầu đã trượt L1.

### 4.2. Khi nào hit ratio cao vẫn chưa đủ?

Một miss ở RAM có thể đắt hơn nhiều so với một hit ở L2. Vì vậy, cần xem miss penalty ở tầng nào. Ngoài ra, một chương trình có thể có hit ratio cao nhưng chỉ thực hiện ít công việc hữu ích mỗi lần nạp line; hoặc bị giới hạn bởi băng thông khi quét dữ liệu lớn. Hãy xem đồng thời độ trễ, số byte truyền, số miss và lượng công việc hoàn thành.

## 5. Tính cục bộ của truy cập

Cache hiệu quả khi mẫu truy cập có tính cục bộ (locality). Hai dạng chính là locality theo thời gian và locality theo không gian.

### 5.1. Tính cục bộ theo thời gian

Temporal locality xuất hiện khi một vị trí dữ liệu được truy cập lại trong khoảng thời gian ngắn. Ví dụ:

- Biến đếm được cập nhật trong mỗi vòng lặp.
- Phần tử đầu của hàng đợi được kiểm tra nhiều lần.
- Nút gốc và các nút gần gốc của cây tìm kiếm được truy vấn thường xuyên.
- Một bảng tra cứu nhỏ được dùng lặp lại trong nhiều bước.

Nếu line vẫn còn trong cache tại lần truy cập tiếp theo, lần truy cập đó có thể hit. Khoảng cách giữa hai lần dùng lại và dung lượng cache quyết định line có còn được giữ hay không.

### 5.2. Tính cục bộ theo không gian

Spatial locality xuất hiện khi một vị trí được truy cập thì các vị trí gần nó cũng có khả năng được truy cập sớm. Ví dụ, duyệt các phần tử liên tiếp trong mảng thường tận dụng tốt một cache line vì nhiều phần tử nằm cạnh nhau.

Cache nạp cả line nên một miss có thể phục vụ nhiều lần truy cập kế tiếp. Nếu chương trình chỉ dùng một byte trong line 64 byte rồi chuyển sang line xa, phần lớn dữ liệu được nạp có thể bị lãng phí.

### 5.3. Hai dạng locality hỗ trợ nhau

Một vòng lặp lặp lại nhiều lần trên một mảng nhỏ có cả temporal locality (dùng lại các phần tử) và spatial locality (các phần tử gần nhau). Một lượt quét mảng lớn chỉ có thể tận dụng spatial locality; nếu không quay lại dữ liệu, temporal locality thấp.

Không nên đồng nhất “working set vừa cache” với “hit ratio chắc chắn cao”. Nếu chương trình chỉ truy cập mỗi line đúng một lần, lần đầu vẫn là compulsory miss. Cache chỉ giúp nếu các lần truy cập tiếp theo có thể tận dụng line đã nạp.

## 6. Working set so với dung lượng cache

Giả sử working set hiện tại gồm k line và cache có L line có thể dùng. Trong mô hình cache fully associative với chính sách LRU, nếu working set ổn định và k <= L, sau khi các line được nạp, các lần truy cập lặp lại đến tập đó có thể hit. Nếu k > L, một số line phải bị đẩy ra; mức miss phụ thuộc thứ tự tham chiếu.

### 6.1. Tỷ lệ working set trên cache

Có thể dùng tỷ lệ:

~~~text
rho = working_set_size / effective_cache_capacity
~~~

- rho nhỏ hơn 1 với khoảng dư đáng kể: có cơ hội giữ working set trong cache.
- rho gần 1: các dữ liệu phụ, mã lệnh, stack và hoạt động khác có thể làm tập nóng không còn vừa.
- rho lớn hơn 1: không thể giữ toàn bộ working set cùng lúc ở tầng đó; cần xem mẫu truy cập để biết miss tăng đến mức nào.

Đây là chỉ báo định hướng, không phải công thức trực tiếp cho hit ratio. Một workload tuần tự có thể đạt throughput tốt dù working set lớn hơn cache vì mỗi line được dùng hiệu quả trước khi bị thay thế. Một workload truy cập vòng tròn qua L+1 line trong cache L line theo LRU có thể miss gần như mọi lần.

### 6.2. Ví dụ vòng truy cập L+1 line

Giả sử cache chứa được L line và chương trình lặp theo thứ tự:

~~~text
line_0, line_1, ..., line_L,
line_0, line_1, ..., line_L, ...
~~~

Khi dùng LRU fully associative, trước khi quay lại `line_0`, chương trình đã tham chiếu L line khác nhau. `line_0` bị đẩy khỏi cache. Tương tự, mỗi line bị đẩy trước lần dùng tiếp theo. Sau giai đoạn khởi động, mọi truy cập trong vòng lặp đều có thể miss dù working set chỉ lớn hơn cache một line.

Nếu working set chỉ có L line và thứ tự truy cập không có dữ liệu cạnh tranh, sau lần nạp đầu, toàn bộ line có thể được giữ và các vòng lặp sau hit. Một khác biệt nhỏ về kích thước tập đang dùng có thể làm thay đổi mạnh hành vi.

### 6.3. Dung lượng hữu hiệu

Dung lượng cache công bố không phải lúc nào cũng là dung lượng có thể dành trọn cho một working set:

- Một phần cache chứa mã lệnh, stack và dữ liệu khác.
- Cache chia set có thể gặp conflict miss.
- Nhiều lõi hoặc tiến trình cùng chia sẻ tầng cache cuối.
- Dữ liệu bị ghi từ lõi khác có thể gây invalidation hoặc coherence traffic.
- Chính sách thay thế và prefetch có thể thay đổi line nào còn được giữ.

Khi lập mô hình, có thể dùng C_eff là dung lượng hữu hiệu ước lượng cho workload. Hãy nói rõ C_eff là giả định hoặc giá trị đo, không xem nó là thông số cố định phổ quát của CPU.

## 7. Reuse distance và dự đoán hit

Reuse distance (khoảng cách tái sử dụng) của một lần truy cập đến line x là số line khác nhau được tham chiếu kể từ lần truy cập trước đến x. Nó đếm các line khác nhau, không đếm tổng số lần truy cập.

Trong cache fully associative dùng LRU và có L line, lần truy cập lại x sẽ hit nếu reuse distance nhỏ hơn L. Nếu có ít nhất L line khác nhau được dùng sau lần trước của x, x đã bị đẩy khỏi cache trước khi được dùng lại.

### Ví dụ

Chuỗi truy cập:

~~~text
A, B, C, A, D, A
~~~

- Lần truy cập A thứ hai: giữa hai lần A chỉ có B và C, reuse distance = 2.
- Lần truy cập A thứ ba: kể từ A gần nhất, có D được tham chiếu; reuse distance = 1.

Với cache LRU fully associative có 3 line, cả hai lần truy cập lại A đều hit nếu không có tham chiếu nào khác ngoài chuỗi trên. Với cache chỉ có 2 line, lần A thứ hai có reuse distance 2 nên miss; lần A cuối có reuse distance 1 nên hit nếu trạng thái còn lại phù hợp.

### 7.1. Từ reuse distance đến miss ratio

Nếu thu thập được phân bố reuse distance của workload, có thể ước lượng miss ratio của cache LRU fully associative với L line bằng tỷ lệ các lần truy cập có reuse distance ít nhất L, cộng với compulsory misses không có lần truy cập trước.

Đồ thị miss ratio theo dung lượng cache (miss-ratio curve) cho biết tăng dung lượng từ L lên L+Δ có thể giảm miss bao nhiêu. Nó hữu ích khi lựa chọn kích thước cache, chia vùng dữ liệu hoặc đánh giá nhiều workload.

### 7.2. Giới hạn của mô hình

Reuse distance đơn giản nhất phù hợp với cache fully associative và LRU. Cache set-associative cần xét riêng từng set và số way; chính sách thay thế thực tế có thể không phải LRU chính xác. Prefetch, coherence, write policy và nhiều lõi cũng làm hành vi phức tạp hơn. Vì vậy, reuse distance là công cụ phân tích hữu ích, không thay thế hoàn toàn phép đo trên máy thật.


## 8. Ví dụ phân tích các mẫu truy cập

### 8.1. Quét mảng tuần tự

Giả sử mảng có N phần tử, mỗi phần tử 8 byte và cache line dài 64 byte. Một line chứa 8 phần tử liên tiếp. Với vòng lặp:

~~~text
sum = 0
for i = 0 .. N-1:
    sum += A[i]
~~~

Chương trình đọc tuần tự và thường sử dụng hầu hết byte của mỗi line. Nếu mảng lớn hơn cache và chỉ quét một lần, số miss gần bằng số line được đọc, tức khoảng N/8 line thay vì N lần nạp line. Sau mỗi miss, các phần tử còn lại trong line thường được phục vụ từ cache. Hit ratio tính theo lần đọc phần tử có thể xấp xỉ 7/8 sau khi tính cả lần đầu mỗi line là miss, tùy cách căn chỉnh và hành vi phần cứng.

Dù working set toàn mảng lớn hơn cache, quét tuần tự vẫn có thể đạt băng thông cao nhờ spatial locality và prefetch. Điều này cho thấy working set vượt C không đồng nghĩa mọi truy cập đều miss.

### 8.2. Truy cập theo bước nhảy

Nếu chương trình chỉ đọc `A[0], A[8], A[16], ...` với mỗi phần tử 8 byte và line 64 byte, mỗi lần đọc có thể nằm trên một line khác nhau. Nếu không có lần dùng lại các phần tử khác trong line, phần lớn byte được nạp không được tận dụng. Số miss có thể gần bằng số lần truy cập.

Stride lớn làm giảm hiệu quả spatial locality. Tuy nhiên, stride không tự nó quyết định miss: nếu working set nhỏ và được dùng lặp lại, các line vẫn có thể nằm trong cache. Cần xem cả khoảng cách truy cập lẫn tần suất tái sử dụng.

### 8.3. Duyệt ma trận theo hàng và theo cột

Giả sử ma trận N × N được lưu theo row-major, tức các phần tử cùng hàng nằm liên tiếp trong bộ nhớ. Hai cách duyệt:

~~~text
# Duyệt theo hàng
for i = 0 .. N-1:
    for j = 0 .. N-1:
        use(A[i][j])

# Duyệt theo cột
for j = 0 .. N-1:
    for i = 0 .. N-1:
        use(A[i][j])
~~~

Trong cách duyệt theo hàng, vòng lặp trong đọc các phần tử liên tiếp nên tận dụng gần như toàn bộ cache line. Trong cách duyệt theo cột, hai lần đọc liên tiếp cách nhau N phần tử; khi N đủ lớn, mỗi lần có thể chạm một line khác nhau. Nếu ma trận lớn hơn cache hữu hiệu và line của cột trước không còn được giữ đến lần truy cập cột kế tiếp, cách duyệt theo cột có thể tạo gần một miss cho mỗi phần tử, trong khi cách theo hàng gần một miss cho mỗi line.

Nếu ma trận dùng column-major, kết luận đảo lại. Điều quan trọng là thứ tự duyệt phải phù hợp với cách bố trí dữ liệu.

### 8.4. Bảng băm và cấu trúc con trỏ

Một bảng băm có thể có số phần tử vừa cache nhưng các bucket hoặc nút được cấp phát rời rạc. Truy vấn phải đi theo con trỏ đến nhiều vùng bộ nhớ không gần nhau, làm spatial locality thấp. Nếu các khóa nóng lặp lại và số bucket đang dùng vừa cache, temporal locality có thể cải thiện hit ratio.

Cây tìm kiếm cân bằng, danh sách liên kết và đồ thị dùng con trỏ thường có mẫu truy cập phụ thuộc dữ liệu: địa chỉ kế tiếp chỉ biết sau khi đọc nút hiện tại. CPU khó prefetch chính xác như khi quét mảng. Một cấu trúc phẳng hoặc lưu các nút gần nhau theo thứ tự duyệt có thể cải thiện locality mà không đổi bậc số phép toán.

## 9. Khi working set tăng qua các ngưỡng cache

Giả sử một workload lặp đi lặp lại trên một tập line gần như cố định. Khi working set nhỏ hơn dung lượng hữu hiệu L1, sau giai đoạn nạp ban đầu, phần lớn truy cập có thể hit L1. Khi tập nóng vượt L1 nhưng còn vừa L2, nhiều truy cập sẽ trượt L1 nhưng hit L2. Khi vượt cả L2 và L3, tỷ lệ truy cập phải xuống RAM có thể tăng rõ rệt.

Đồ thị thời gian truy cập theo working set đôi khi có các vùng hoặc “bậc” gần các ngưỡng dung lượng cache. Nhưng ngưỡng quan sát được không nhất thiết bằng đúng dung lượng công bố vì còn có associativity, line size, dữ liệu khác cạnh tranh, phần cứng prefetch và cách phân bổ bộ nhớ.

### Ví dụ định tính

Một vòng lặp lặp lại nhiều lần qua vùng dữ liệu nóng có kích thước W:

- W nhỏ hơn C_L1 hữu hiệu: phần lớn truy cập lặp lại có thể được phục vụ từ L1.
- W lớn hơn C_L1 nhưng nhỏ hơn C_L2 hữu hiệu: L1 miss tăng, L2 hit có thể cao.
- W lớn hơn C_L2 nhưng nhỏ hơn LLC hữu hiệu: nhiều yêu cầu phải xuống LLC.
- W lớn hơn LLC: có thể tăng truy cập RAM; mẫu truy cập và khả năng tái sử dụng quyết định mức phạt.

Đây là mô hình định hướng. Nếu workload có nhiều pha, cần đo từng pha vì working set có thể đổi liên tục.

## 10. Cải thiện locality và giảm miss

### 10.1. Duyệt tuần tự và sắp xếp dữ liệu

Ưu tiên truy cập các phần tử liên tiếp khi thuật toán cho phép. Mảng liên tục thường tận dụng cache line tốt hơn cấu trúc liên kết có nhiều con trỏ. Khi dữ liệu có thể sắp xếp theo khóa hoặc nhóm truy vấn, việc đặt các phần tử thường được dùng cùng nhau gần nhau có thể giảm số line cần nạp.

Tuy nhiên, sắp xếp hoặc tái bố trí dữ liệu có chi phí tiền xử lý. Nếu chỉ chạy một truy vấn, chi phí xây dựng có thể lớn hơn lợi ích. Nếu workload lặp lại nhiều lần, chi phí này có thể được khấu hao qua các truy vấn.

### 10.2. Blocking hoặc tiling

Blocking chia một bài toán lớn thành các tile nhỏ để vùng dữ liệu của tile có cơ hội vừa cache. Ví dụ, nhân ma trận có thể xử lý từng khối con thay vì quét toàn bộ hàng/cột theo thứ tự gây nhiều miss.

~~~text
for ii = 0 .. N-1 step T:
    for jj = 0 .. N-1 step T:
        for kk = 0 .. N-1 step T:
            multiply the T-by-T tiles
~~~

Kích thước tile T cần được chọn để dữ liệu đầu vào, đầu ra và phần phụ trợ của tile vừa trong cache hữu hiệu. Nếu tile quá lớn, nó lại gây capacity miss; nếu quá nhỏ, overhead vòng lặp và số lần truy cập metadata tăng. Cần tính số byte của tất cả tile cùng lúc, không chỉ một ma trận con.

### 10.3. Giảm footprint của working set

Các kỹ thuật có thể gồm:

- Chỉ giữ các trường dữ liệu cần cho pha hiện tại (structure of arrays hoặc projection).
- Dùng kiểu dữ liệu vừa đủ để giảm số byte mỗi phần tử.
- Giải phóng hoặc tái sử dụng buffer khi pha trước kết thúc.
- Tránh tạo bản sao lớn không cần thiết.
- Chia batch để số bản ghi đang hoạt động vừa tầng cache phù hợp.

Giảm kích thước phần tử có thể làm nhiều phần tử nằm trên một line và giảm working set. Nhưng phải bảo đảm kiểu dữ liệu mới vẫn đủ miền giá trị và độ chính xác.

### 10.4. Prefetch và truy cập song song

Prefetch đưa dữ liệu vào cache trước khi CPU cần. Nó có thể hữu ích với mẫu truy cập tuần tự hoặc stride dự đoán được. Prefetch không khắc phục tốt mọi truy cập phụ thuộc con trỏ hoặc truy cập ngẫu nhiên; nạp quá sớm còn có thể đẩy dữ liệu hữu ích ra khỏi cache và tiêu tốn băng thông.

Nhiều luồng có thể tăng mức song song bộ nhớ, nhưng cũng cạnh tranh cache, băng thông và TLB. Nếu các luồng ghi vào các biến khác nhau nhưng cùng cache line, false sharing có thể gây trao đổi line dù không có chia sẻ biến logic. Bố trí dữ liệu theo luồng và tránh ghi chung một line có thể giảm hiện tượng này.


## 11. Working set trong bộ nhớ ảo và tầng lưu trữ

Ý tưởng working set không chỉ áp dụng cho CPU cache. Hệ điều hành cũng quản lý các trang bộ nhớ và page cache để tránh đọc lại dữ liệu từ thiết bị lưu trữ.

### 11.1. Trang bộ nhớ và page fault

Bộ nhớ ảo chia không gian địa chỉ thành các trang. Khi chương trình truy cập một trang chưa có trong RAM hoặc chưa được ánh xạ phù hợp, hệ thống có thể phát sinh page fault. Page fault có nhiều loại: có trường hợp chỉ cần thiết lập ánh xạ hoặc cấp phát trang, có trường hợp phải đọc dữ liệu từ tệp hoặc swap. Vì vậy, không phải mọi page fault đều có cùng chi phí.

Nếu tập trang đang hoạt động lớn hơn số khung trang RAM có thể dành cho tiến trình, hệ thống có thể liên tục đẩy trang ra rồi đọc lại. Hiện tượng thrashing xảy ra khi phần lớn thời gian dành cho việc di chuyển trang thay vì thực hiện công việc hữu ích.

### 11.2. Page cache của hệ điều hành

Khi nhiều lần đọc cùng vùng tệp, page cache có thể giữ các trang tệp trong RAM. Lần đọc sau có thể được phục vụ từ RAM mà không cần truy cập SSD hoặc đĩa. Ta có thể định nghĩa hit ratio cho page cache tương tự cache CPU, nhưng đơn vị truy cập, chính sách và chi phí khác nhau.

Không được cộng trực tiếp hit ratio CPU cache với hit ratio page cache: chúng đếm các loại yêu cầu ở các tầng khác nhau. Một lần đọc tệp được phục vụ từ page cache vẫn có thể tạo cache miss ở CPU khi chương trình xử lý các byte trong RAM.

### 11.3. Kích thước working set của nhiều tầng

Một workload có thể có các working set khác nhau:

- Working set cache line: các line CPU được tham chiếu trong một cửa sổ lệnh hoặc giai đoạn ngắn.
- Working set trang: các trang ảo đang hoạt động.
- Working set block tệp: các block tệp hoặc trang page cache được đọc lặp lại.

Khi phân tích, hãy chọn đúng đơn vị. Một chương trình có thể có working set cache line lớn nhưng vẫn có working set trang vừa RAM; hoặc ngược lại, một chương trình quét tệp lớn có thể tận dụng cache line tốt trong từng buffer nhưng vẫn tạo nhiều I/O lưu trữ.

## 12. Ví dụ tổng hợp: dự đoán tầng phục vụ truy cập

Giả sử một workload thực hiện 1.000.000 yêu cầu đọc dữ liệu. Dùng mô hình minh họa:

- L1 hit time: 4 ns.
- L2 lookup cost khi trượt L1: 12 ns.
- RAM penalty khi trượt L2: 80 ns.
- L1 hit ratio: 95%.
- L2 hit ratio có điều kiện trên yêu cầu trượt L1: 80%.

Số yêu cầu ở mỗi tầng:

| Nơi phục vụ | Tỷ lệ trên tổng yêu cầu | Số yêu cầu |
| --- | ---: | ---: |
| L1 | 95% | 950.000 |
| L2 | 5% × 80% = 4% | 40.000 |
| RAM | 5% × 20% = 1% | 10.000 |

AMAT theo mô hình tuần tự:

~~~text
AMAT = 4 + 0,05 * (12 + 0,20 * 80)
      = 5,4 ns
~~~

Nếu cải thiện locality làm L1 hit ratio tăng từ 95% lên 98%, trong khi các thông số khác giữ nguyên, miss ratio L1 giảm từ 5% xuống 2%. Khi đó:

~~~text
AMAT = 4 + 0,02 * (12 + 0,20 * 80)
      = 4,56 ns
~~~

Mức giảm từ 5,4 ns xuống 4,56 ns là 0,84 ns trên mỗi yêu cầu theo mô hình. Nếu chương trình có nhiều yêu cầu bộ nhớ độc lập và chồng lấp, mức cải thiện thời gian toàn chương trình có thể nhỏ hơn hoặc lớn hơn tỷ lệ này tùy nút thắt khác. Phải đo workload hoàn chỉnh để xác nhận.

## 13. Thiết kế benchmark cho working set và hit ratio

Một benchmark hữu ích cần thay đổi kích thước working set quanh các ngưỡng cache và giữ mẫu truy cập rõ ràng.

### 13.1. Thay đổi kích thước theo bậc

Chọn nhiều kích thước vùng dữ liệu, chẳng hạn tăng gấp đôi mỗi lần: 16 KiB, 32 KiB, 64 KiB, 128 KiB, 256 KiB, 512 KiB, rồi tiếp tục đến khi vượt LLC hoặc RAM. Các giá trị chỉ là ví dụ; nên chọn quanh dung lượng cache thực tế của máy được đo.

Với mỗi kích thước W, chạy ít nhất các mẫu:

- **Tuần tự:** đọc các phần tử theo địa chỉ tăng dần.
- **Stride:** đọc mỗi s phần tử để thay đổi số byte giữa các truy cập.
- **Ngẫu nhiên:** truy cập chỉ mục được xáo trộn trong working set.
- **Lặp nóng:** chạy nhiều vòng trên cùng working set để đo sau warm-up.
- **Quét một lượt:** chỉ đọc mỗi phần tử một lần để phân biệt spatial locality với temporal locality.

### 13.2. Đo hit và miss

Nếu nền tảng cung cấp bộ đếm hiệu năng phần cứng (performance monitoring counters), có thể thu thập số lần truy cập và miss ở L1, L2, LLC, số byte đọc từ RAM hoặc các sự kiện liên quan. Tên sự kiện và cách đếm phụ thuộc CPU, nên cần tra định nghĩa của bộ đếm đang dùng.

Khi không có bộ đếm phù hợp, có thể đo thời gian, băng thông và số lần page fault; nhưng thời gian không tự cho biết hit ratio. Không nên suy ra một tỷ lệ hit chính xác chỉ từ một số đo thời gian.

### 13.3. Kiểm soát thí nghiệm

- Khởi tạo dữ liệu ngoài vùng thời gian đo nếu muốn đo riêng vòng truy cập.
- Đo riêng cold-cache và warm-cache nếu hai trạng thái đều quan trọng.
- Chạy warm-up, lặp nhiều lần và báo cáo trung vị hoặc phân vị phù hợp.
- Giữ cố định số luồng, CPU affinity và chính sách NUMA khi so sánh.
- Ghi lại kích thước phần tử, stride, cách bố trí dữ liệu và thứ tự truy cập.
- Ngăn trình biên dịch loại bỏ công việc không tạo kết quả quan sát được.
- Theo dõi page fault, cấp phát, tần số CPU và hoạt động nền.
- Tách thời gian tạo dữ liệu, chuyển đổi định dạng và ghi kết quả khỏi phần đo cần nghiên cứu.

### 13.4. Đọc đường cong kết quả

Nếu thời gian mỗi phần tử tăng mạnh khi W vượt một ngưỡng, có thể working set đã vượt dung lượng hữu hiệu của một tầng cache. Nếu miss ratio tăng nhưng thời gian không tăng tương ứng, có thể truy cập được chồng lấp hoặc tầng kế tiếp vẫn đủ nhanh. Nếu tuần tự nhanh hơn ngẫu nhiên ở cùng W, spatial locality, prefetch và băng thông có thể đang tạo khác biệt.

Không nên kết luận cache capacity chỉ từ một điểm gãy duy nhất. Hãy đối chiếu với bộ đếm, lặp lại nhiều mẫu truy cập và xem xét TLB, NUMA, prefetch cùng các yếu tố khác.

## 14. Những lỗi thường gặp

- **Dùng tổng kích thước dữ liệu thay cho working set:** D lớn không có nghĩa mọi dữ liệu đều được dùng trong cùng một pha.
- **Coi working set nhỏ hơn cache là đủ:** xung đột ánh xạ, dữ liệu khác và chính sách thay thế có thể vẫn gây miss.
- **Coi working set lớn hơn cache là mọi lần truy cập đều miss:** quét tuần tự vẫn tận dụng line và prefetch tốt.
- **Cộng các hit ratio có điều kiện:** tỷ lệ L2 trên yêu cầu trượt L1 phải nhân với miss ratio L1 để đổi sang tỷ lệ toàn cục.
- **Chỉ nhìn hit ratio:** miss penalty, băng thông và mức song song bộ nhớ cũng ảnh hưởng thời gian.
- **Đánh đồng CPU cache miss với page fault:** hai sự kiện thuộc các tầng và có chi phí rất khác nhau.
- **Không nêu kích thước line và đơn vị:** số byte, số phần tử, số line và số trang không thể thay thế nhau nếu chưa quy đổi.
- **Benchmark một kích thước duy nhất:** không phát hiện được các ngưỡng khi working set vượt từng tầng cache.
- **Không phân biệt cold và warm:** lần chạy đầu có compulsory miss, các lần sau có thể dùng lại dữ liệu.
- **Bỏ qua cấu trúc dữ liệu:** số phép toán giống nhau nhưng bố trí liên tục hay rời rạc có thể tạo số miss khác nhau.
- **Coi số đo thời gian là hit ratio:** cần bộ đếm hoặc mô hình bổ sung để ước lượng tỷ lệ hit.

## 15. Bài tập tự kiểm tra

### Bài 1: Tính hit ratio

Một tầng cache nhận 200.000 yêu cầu và có 12.000 miss. Tính hit ratio và miss ratio.

**Gợi ý trả lời:** miss ratio = 12.000/200.000 = 6%; hit ratio = 94%.

### Bài 2: Working set và cache line

Một working set gồm 2.048 line, mỗi line 64 byte. Tính kích thước working set. Nếu cache có 128 KiB, tập đó có vừa cache theo dung lượng danh nghĩa không?

**Gợi ý trả lời:** 2.048 × 64 = 131.072 byte = 128 KiB. Nó vừa đúng dung lượng danh nghĩa, nhưng không có chỗ cho code, stack, dữ liệu khác và xung đột set; vì vậy không thể bảo đảm toàn bộ tập nóng luôn nằm trong cache.

### Bài 3: AMAT hai tầng

L1 hit time là 3 ns, L2 lookup cost là 10 ns, RAM penalty là 70 ns. L1 miss ratio là 0,08; L2 miss ratio có điều kiện là 0,25. Tính AMAT.

**Gợi ý trả lời:** AMAT = 3 + 0,08 × (10 + 0,25 × 70) = 3 + 2,2 = 5,2 ns.

### Bài 4: Reuse distance

Với chuỗi line `A, B, C, A, D, A`, reuse distance của lần truy cập A thứ hai và thứ ba là bao nhiêu? Trong cache LRU fully associative có 3 line, các lần truy cập lại A có hit không?

**Gợi ý trả lời:** lần A thứ hai có reuse distance 2 (B và C); lần A thứ ba có reuse distance 1 (D). Cả hai đều nhỏ hơn 3 nên hit trong cache fully associative LRU 3 line, giả sử chỉ có chuỗi này tác động đến cache.

### Bài 5: Duyệt ma trận

Ma trận lưu theo row-major. Vì sao vòng lặp trong chạy theo cột thường gây nhiều cache miss hơn vòng lặp trong chạy theo hàng?

**Gợi ý trả lời:** các phần tử cùng hàng nằm liên tiếp nên duyệt hàng tận dụng nhiều phần tử trên một line. Duyệt cột nhảy theo khoảng cách bằng kích thước một hàng, có thể chỉ dùng một phần tử trên mỗi line.

### Bài 6: Thiết kế benchmark

Bạn muốn biết ngưỡng working set làm L1 miss tăng. Hãy nêu ba yếu tố cần thay đổi hoặc kiểm soát.

**Gợi ý trả lời:** thay đổi W qua các mức dưới và trên dung lượng L1; so sánh truy cập tuần tự, stride và ngẫu nhiên; giữ cố định CPU/luồng, warm-up, trạng thái cache và đo bộ đếm L1 hit/miss phù hợp.

## Kết luận

Kích thước toàn bộ dữ liệu D cho biết quy mô dữ liệu tồn tại, còn working set W mô tả các khối thực sự được dùng trong một pha hoặc cửa sổ tham chiếu. Working set nhỏ và có locality tốt có thể được giữ trong cache, nhưng kết quả còn phụ thuộc cache line, dung lượng hữu hiệu, associativity, chính sách thay thế và các dữ liệu cạnh tranh.

Hit ratio h = H/N và miss ratio m = 1-h mô tả tỷ lệ truy cập ở một tầng. Để hiểu tác động lên thời gian, cần kết hợp miss ratio với hit time và miss penalty qua công thức AMAT. Với nhiều tầng, hit ratio ở tầng dưới thường là tỷ lệ có điều kiện trên các yêu cầu đã trượt tầng trên.

Tính cục bộ theo thời gian giúp tái sử dụng line; tính cục bộ theo không gian giúp tận dụng các byte lân cận được nạp cùng line. Reuse distance giải thích khi nào line còn trong cache LRU, còn benchmark theo nhiều kích thước working set cho thấy các ngưỡng thực tế. Khi tối ưu, hãy xem đồng thời mẫu truy cập, kích thước working set, tỷ lệ hit/miss, miss penalty và chi phí bố trí dữ liệu để đánh giá hiệu năng của thuật toán theo workload cụ thể.
