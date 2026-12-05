# Cấp phát, thu gom rác và biến động do môi trường chạy

Hai lần chạy cùng một thuật toán trên cùng bộ dữ liệu vẫn có thể cho thời gian và mức dùng bộ nhớ khác nhau. Một nguyên nhân quan trọng là vòng đời dữ liệu: chương trình tạo bao nhiêu đối tượng, giữ chúng trong bao lâu, giải phóng chúng khi nào và bộ cấp phát phải làm bao nhiêu công việc. Với ngôn ngữ có garbage collector (GC), chi phí còn phụ thuộc thời điểm thu gom, lượng dữ liệu còn sống và cách GC phối hợp với các luồng đang chạy.

Bên cạnh đó, môi trường chạy có thể thay đổi giữa các lần đo: JIT chưa khởi động ổn định, GC vừa chạy, CPU thay đổi tần số, tiến trình bị hệ điều hành tạm dừng, cache lạnh, page fault hoặc luồng chạy trên NUMA node khác. Nếu không tách các yếu tố này, benchmark dễ gán nhầm biến động của môi trường thành đặc tính của thuật toán.

Bài học này trình bày cách phân tích cấp phát, thu gom rác và biến động môi trường trong đo thực nghiệm. Mục tiêu là xây dựng phép đo có thể giải thích: biết chương trình cấp phát bao nhiêu, giữ lại bao nhiêu, GC làm gì, và những yếu tố chạy nền nào có thể làm thay đổi kết quả.

Bài học thuộc chương **Phân tích thực nghiệm** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cấp phát, bộ nhớ đang sống, bộ nhớ được giữ lại và dung lượng heap đã cam kết.
- Mô tả đường đi cấp phát qua stack, heap, allocator và các vùng nhớ cục bộ theo luồng.
- Giải thích vòng đời đối tượng và các cơ chế thu gom rác phổ biến.
- Phân biệt allocation rate, live set, retained heap và số lần GC.
- Phân tích tác động của GC pause, concurrent collection và allocation pressure.
- Nhận diện biến động do JIT, CPU, scheduler, cache, page fault và NUMA.
- Thiết kế benchmark kiểm soát warm-up, trạng thái heap, GC và môi trường chạy.
- Báo cáo thời gian, độ trễ, bộ nhớ và biến động bằng các số đo phù hợp.

## 1. Bộ nhớ của một tiến trình và vòng đời dữ liệu

Một chương trình sử dụng nhiều vùng nhớ với mục đích và vòng đời khác nhau. Cách bố trí chính xác phụ thuộc ngôn ngữ, compiler, runtime và ABI, nhưng mô hình khái quát thường gồm:

~~~text
Tiến trình
├── Code và dữ liệu tĩnh
├── Stack của từng luồng
├── Heap / vùng cấp phát động
├── Runtime metadata và JIT code
└── Mapping, buffer và vùng nhớ thư viện
~~~

### 1.1. Stack

Stack thường chứa khung gọi hàm, địa chỉ trả về, biến cục bộ có thời gian sống gắn với lời gọi và một số giá trị tạm. Việc tạo hoặc hủy một stack frame thường chỉ cần điều chỉnh con trỏ stack, nên chi phí nhỏ và có tính dự đoán tốt.

Tuy nhiên, không phải mọi biến cục bộ đều chắc chắn nằm trên stack. Compiler có thể giữ biến trong thanh ghi, loại bỏ biến, hoặc chuyển đối tượng sang heap nếu nó thoát khỏi phạm vi an toàn của lời gọi. Quy tắc cụ thể phụ thuộc ngôn ngữ và tối ưu hóa.

### 1.2. Heap

Heap phục vụ dữ liệu có vòng đời động, không gắn đơn giản với một lời gọi hàm. Ví dụ:

- Danh sách hoặc cây được tạo trong lúc chạy.
- Đối tượng được trả về từ hàm và tiếp tục được dùng.
- Buffer có kích thước xác định từ dữ liệu đầu vào.
- Cấu trúc chia sẻ giữa nhiều luồng.

Cấp phát heap thường cần tìm hoặc lấy một vùng đủ lớn, cập nhật metadata và có thể đồng bộ với luồng khác. Giải phóng có thể trả vùng nhớ về allocator, gộp các khối trống hoặc để lại vùng cho lần cấp phát sau. Vì thế, chi phí không nhất thiết là hằng số độc lập với trạng thái allocator.

### 1.3. Đối tượng và vùng nhớ có thể không trùng nhau

Một đối tượng logic có thể gồm header, trường dữ liệu, padding để căn chỉnh và tham chiếu đến các đối tượng khác. Dung lượng đối tượng nhìn từ chương trình có thể nhỏ hơn dung lượng thực tế tiêu thụ trong heap.

Ví dụ, một nút danh sách có hai tham chiếu và một số nguyên không chỉ tốn đúng tổng kích thước các trường. Runtime có thể thêm header, alignment và metadata. Nếu tạo hàng triệu nút nhỏ, overhead trên mỗi đối tượng có thể trở thành phần đáng kể.

### 1.4. Cấp phát không đồng nghĩa với tăng bộ nhớ tiến trình

Allocator có thể tái sử dụng một khối đã giải phóng. Vì vậy, chương trình có thể cấp phát rất nhiều byte trong suốt thời gian chạy nhưng kích thước heap đang dùng hoặc resident set size (RSS) không tăng tương ứng.

Ngược lại, runtime có thể giữ các trang heap đã xin từ hệ điều hành để tái sử dụng, nên RSS vẫn cao sau khi đối tượng đã không còn sống. Cần phân biệt số byte được cấp phát tích lũy với bộ nhớ còn sống và bộ nhớ tiến trình đang giữ.

## 2. Đường đi của một lần cấp phát

Một lệnh tạo đối tượng ở cấp ngôn ngữ có thể đi qua nhiều lớp:

1. Chương trình yêu cầu tạo đối tượng với kích thước và alignment cụ thể.
2. Runtime hoặc allocator tìm vùng nhớ phù hợp.
3. Nếu vùng hiện tại còn chỗ, con trỏ cấp phát có thể chỉ cần tăng lên.
4. Nếu vùng hiện tại hết chỗ, allocator tìm block khác, lấy thêm trang hoặc xin bộ nhớ từ hệ điều hành.
5. Runtime khởi tạo header và trường dữ liệu theo quy tắc của ngôn ngữ.
6. Đối tượng được trả về để chương trình sử dụng.

Đường đi nhanh có thể rất ngắn; đường đi chậm có thể cần khóa, tìm kiếm, mở rộng heap hoặc kích hoạt GC. Do đó, thời gian trung bình của một lệnh cấp phát phụ thuộc cả kích thước yêu cầu, trạng thái heap và mức tranh chấp.

### 2.1. Bump-pointer allocation

Trong một vùng cấp phát tuyến tính còn đủ chỗ, allocator có thể dùng con trỏ hiện tại:

~~~text
allocate(size):
    p = next_free
    next_free = align(p + size)
    return p
~~~

Nếu không cần kiểm tra phức tạp, thao tác này gần với vài phép toán số học và một phép kiểm tra giới hạn. Đây là lý do cấp phát trong một số runtime có thể rất nhanh khi vùng cấp phát còn chỗ.

Khi hết vùng, chương trình phải đi qua đường slow path: lấy vùng mới, xử lý collection hoặc yêu cầu runtime cấp thêm bộ nhớ. Benchmark chỉ đo một đoạn ngắn có thể vô tình chỉ đo fast path hoặc chỉ đo thời điểm vừa xảy ra slow path.

### 2.2. Free list và allocator tổng quát

Một allocator tổng quát có thể quản lý các khối trống bằng free list hoặc các lớp kích thước. Khi cấp phát, nó tìm khối phù hợp; khi giải phóng, nó cập nhật cấu trúc quản lý và có thể gộp các khối liền kề.

Phân mảnh ngoài xuất hiện khi tổng vùng trống đủ lớn nhưng bị chia thành nhiều khối rời rạc, không có khối đơn lẻ đủ lớn cho yêu cầu. Phân mảnh trong xuất hiện khi khối được cấp lớn hơn kích thước yêu cầu, phần dư không dùng được cho đối tượng đó.

### 2.3. Arena, pool và thread-local allocation

Nếu chương trình tạo nhiều đối tượng cùng kích thước hoặc có vòng đời tương tự, có thể dùng pool hoặc arena để giảm chi phí quản lý từng đối tượng. Arena cấp phát nhiều đối tượng từ một vùng lớn và giải phóng cả vùng khi pha xử lý kết thúc. Pool tái sử dụng các khối có kích thước phù hợp.

Một số runtime dùng vùng cấp phát cục bộ theo luồng (thread-local allocation buffer) để giảm tranh chấp khóa giữa các luồng. Khi vùng cục bộ hết chỗ, luồng mới cần xin vùng khác từ allocator chung.

Các kỹ thuật này có thể tăng tốc nhưng cũng có đánh đổi: giữ vùng nhớ lâu hơn, tăng fragmentation, làm RSS cao hoặc khiến một luồng giữ nhiều vùng không dùng đến. Đánh giá cần đo cả thời gian và bộ nhớ.

## 3. Vòng đời đối tượng và khả năng thoát

Vòng đời đối tượng bắt đầu khi vùng nhớ được cấp phát và kết thúc khi chương trình không còn cần đối tượng đó theo mô hình quản lý bộ nhớ.

### 3.1. Tham chiếu và đối tượng còn sống

Trong hệ thống quản lý bộ nhớ tự động, một đối tượng thường được xem là còn sống nếu có thể đi tới nó từ các gốc (GC roots), chẳng hạn:

- Biến tham chiếu đang hoạt động trên stack hoặc trong thanh ghi được runtime nhận diện.
- Trường tĩnh hoặc biến toàn cục.
- Đối tượng đang được runtime hoặc luồng thực thi giữ.
- Một số tham chiếu trong cấu trúc nội bộ của VM.

Một đối tượng không còn được tham chiếu từ bất kỳ gốc nào có thể trở thành rác, nhưng thời điểm thu hồi không nhất thiết ngay sau khi tham chiếu cuối cùng biến mất.

### 3.2. Escape và thời gian sống

Đối tượng thoát (escape) khỏi phạm vi tạo ra khi nó được lưu vào cấu trúc sống lâu hơn, trả về cho bên gọi, hoặc chia sẻ sang luồng khác. Đối tượng không thoát có thể được compiler tối ưu bằng cách loại bỏ cấp phát hoặc thay đối tượng bằng các giá trị riêng lẻ, nếu ngôn ngữ và runtime cho phép.

Ví dụ:

~~~text
function sumPair(a, b):
    pair = Pair(a, b)
    return pair.left + pair.right
~~~

Nếu compiler chứng minh `pair` không thoát khỏi hàm, nó có thể không cần tạo đối tượng heap thực sự. Nhưng không nên mặc định tối ưu này xảy ra; cần xem ngôn ngữ, runtime và mã máy hoặc công cụ đo.

### 3.3. Allocation rate và live set

Hai đại lượng cần phân biệt:

- **Allocation rate:** lượng byte mới được cấp phát trên một đơn vị thời gian, ví dụ MB/s.
- **Live set:** lượng bộ nhớ thuộc về các đối tượng còn sống tại một thời điểm hoặc sau khi collection hoàn tất.

Một chương trình có allocation rate cao nhưng live set nhỏ nếu liên tục tạo đối tượng tạm rồi bỏ. Chương trình khác có allocation rate thấp nhưng live set lớn vì giữ một cache hoặc đồ thị đối tượng lâu dài.

### 3.4. Retained heap

Retained heap là lượng bộ nhớ sẽ có thể được giải phóng nếu một đối tượng hoặc một nhóm đối tượng không còn được giữ bởi tham chiếu. Một đối tượng gốc có thể giữ gián tiếp một cây lớn thông qua các tham chiếu con.

Ví dụ, một mục trong cache chỉ chiếm vài chục byte nhưng tham chiếu đến một cấu trúc dữ liệu lớn. Xóa mục cache có thể giải phóng cả cấu trúc; ngược lại, một tham chiếu vô tình bị giữ có thể khiến toàn bộ cấu trúc vẫn sống.

Không nên đồng nhất retained heap với kích thước của riêng đối tượng gốc hoặc với số byte đã cấp phát trong suốt chương trình.


## 4. Thu gom rác tự động

Garbage collector xác định những đối tượng không còn cần thiết theo quy tắc reachability của runtime và thu hồi vùng nhớ để tái sử dụng. GC giảm nhu cầu giải phóng thủ công nhưng vẫn tiêu tốn CPU, băng thông bộ nhớ và có thể ảnh hưởng độ trễ.

### 4.1. Mark-and-sweep

Một mô hình GC cơ bản gồm hai pha:

1. **Mark:** bắt đầu từ các GC roots, lần theo tham chiếu và đánh dấu các đối tượng có thể truy cập.
2. **Sweep:** quét heap, thu hồi các đối tượng không được đánh dấu.

Ưu điểm là có thể thu gom các cấu trúc tham chiếu phức tạp và chu trình đối tượng. Chi phí mark phụ thuộc số đối tượng còn truy cập được và số tham chiếu phải duyệt; chi phí sweep có thể phụ thuộc kích thước vùng heap cần quét.

### 4.2. Copying collector

Copying collector chia vùng nhớ thành các không gian. Đối tượng còn sống được sao chép sang vùng đích; vùng nguồn sau đó có thể được tái sử dụng toàn bộ.

Cách này có thể cấp phát nhanh và tránh phân mảnh trong vùng được sao chép. Tuy nhiên, chi phí collection phụ thuộc lượng dữ liệu sống phải di chuyển, và cần dành không gian đích đủ lớn.

### 4.3. Generational GC

Nhiều runtime phân chia heap theo tuổi đối tượng. Giả định thường gặp là phần lớn đối tượng chết sớm, còn đối tượng sống lâu chỉ chiếm một phần nhỏ.

- **Young generation:** chứa đối tượng mới; collection thường xuyên và quét vùng tương đối nhỏ.
- **Old generation:** chứa đối tượng sống lâu; collection thường ít hơn nhưng có thể tốn kém hơn.

Khi đối tượng cũ tham chiếu đối tượng mới, runtime phải ghi nhận thông tin đó bằng card table, remembered set hoặc cơ chế tương tự để collection vùng trẻ không bỏ sót tham chiếu.

Giả định “đa số đối tượng chết trẻ” không đúng với mọi workload. Nếu ứng dụng liên tục tạo cấu trúc sống lâu hoặc promotion quá nhiều, chi phí có thể tăng ở vùng old generation.

### 4.4. Concurrent và parallel collection

GC parallel dùng nhiều luồng để hoàn tất một pha nhanh hơn, nhưng các luồng GC vẫn tiêu thụ CPU và băng thông bộ nhớ. GC concurrent thực hiện một phần công việc đồng thời với ứng dụng để giảm thời gian dừng, nhưng cần phối hợp với các lần ghi tham chiếu và có thể phải quét lại hoặc sửa trạng thái.

Một collector concurrent không có nghĩa là “không có pause”. Nhiều collector vẫn có các pha stop-the-world ngắn để thiết lập, kết thúc hoặc đồng bộ.

### 4.5. Reference counting

Reference counting duy trì số tham chiếu đến mỗi đối tượng. Khi số đếm về 0, đối tượng có thể được thu hồi ngay.

Cách này có thể cho thời điểm giải phóng dễ dự đoán hơn, nhưng mỗi thao tác tăng/giảm tham chiếu có chi phí. Chu trình tham chiếu có thể không được thu hồi nếu không có cơ chế phát hiện chu trình bổ sung. Một số hệ thống kết hợp reference counting với tracing collector.

### 4.6. Destructor, finalizer và tài nguyên ngoài heap

Bộ nhớ không phải tài nguyên duy nhất. Đối tượng có thể giữ file handle, socket, khóa, GPU buffer hoặc kết nối cơ sở dữ liệu. Thu gom bộ nhớ không đảm bảo tài nguyên ngoài heap được giải phóng đúng lúc.

Nên dùng cơ chế đóng tài nguyên xác định như `close`, `dispose`, RAII hoặc `try/finally` theo ngôn ngữ. Finalizer hoặc callback khi GC thu gom thường không phù hợp để quản lý tài nguyên cần giải phóng đúng hạn.

## 5. Chi phí GC và các đại lượng cần theo dõi

GC ảnh hưởng cả throughput lẫn latency. Một phép đo chỉ ghi thời gian tổng có thể không cho biết nguyên nhân chậm.

### 5.1. Allocation pressure

Allocation pressure là mức độ tạo đối tượng mới so với khả năng tái sử dụng hoặc thu gom. Allocation rate cao có thể làm vùng cấp phát nhanh đầy và khiến GC chạy thường xuyên.

Nếu mỗi yêu cầu cấp phát A byte và hệ thống xử lý R yêu cầu mỗi giây, lượng cấp phát xấp xỉ:

~~~text
allocation_rate = A * R bytes/second
~~~

Ví dụ, mỗi yêu cầu tạo 40 KiB và hệ thống xử lý 5.000 yêu cầu/giây thì allocation rate xấp xỉ 200.000 KiB/s, tức khoảng 195 MiB/s theo đơn vị nhị phân. Đây là lượng byte mới được tạo, không phải live heap tăng cùng tốc độ.

### 5.2. Live set và heap occupancy

Live set đo dữ liệu còn sống. Heap occupancy thường mô tả lượng heap đang được sử dụng hoặc chiếm chỗ theo cách định nghĩa của runtime. Hai giá trị này có thể khác nhau do rác chưa được thu gom, vùng trống trong heap, fragmentation và metadata.

Khi đo, cần biết số liệu được lấy trước GC, sau GC hay trong một thời điểm bất kỳ. So sánh hai lần chạy ở hai trạng thái collection khác nhau có thể gây kết luận sai.

### 5.3. Pause time và tổng thời gian GC

Các chỉ số hữu ích gồm:

- Số lần young/minor collection và old/major collection.
- Tổng thời gian GC trong phiên chạy.
- Thời gian pause lớn nhất, trung vị và các phân vị cao.
- Thời gian concurrent GC và mức CPU GC sử dụng.
- Số byte được cấp phát giữa các lần collection.
- Số byte sống, promotion và lượng dữ liệu di chuyển.

Tổng thời gian GC nhỏ không đảm bảo độ trễ tốt. Một pause dài duy nhất có thể gây timeout dù tổng thời gian thu gom không lớn.

### 5.4. Throughput và thời gian dừng

Throughput ứng dụng có thể giảm nếu GC dùng nhiều CPU hoặc bộ nhớ bandwidth. Pause time ảnh hưởng trực tiếp các yêu cầu đang chờ nếu collector dừng luồng ứng dụng.

Với dịch vụ tương tác, nên báo cáo p50, p95, p99 hoặc phân vị phù hợp của latency cùng throughput. Trung bình có thể che khuất các đợt pause hiếm nhưng rất dài.

### 5.5. Ví dụ phân biệt allocation và live set

Một vòng lặp tạo chuỗi tạm rồi chỉ giữ kết quả cuối:

~~~text
result = empty
for i in 1..N:
    temp = format(i)
    result = combine(result, temp)
~~~

Nếu `temp` của vòng trước không còn được tham chiếu, các đối tượng đó có thể trở thành rác. Allocation tích lũy có thể lớn theo N, trong khi live set chỉ gồm result, temp hiện tại và một số đối tượng runtime.

Ngược lại, nếu chương trình thêm mọi temp vào một danh sách và giữ danh sách đến cuối, live set tăng theo N. Cùng số lần tạo đối tượng nhưng vòng đời khác nhau dẫn đến áp lực heap và GC khác nhau.

## 6. Biến động do môi trường chạy

Thời gian đo không chỉ phản ánh thuật toán. Nó còn bao gồm tác động của runtime, hệ điều hành và phần cứng.

### 6.1. JIT compilation và warm-up

Trong runtime có just-in-time compiler, mã được biên dịch hoặc tối ưu trong khi chương trình chạy. Các lần đầu có thể thực thi qua interpreter hoặc mã ít tối ưu; sau khi một phương thức đủ nóng, runtime có thể biên dịch phiên bản nhanh hơn.

Warm-up không chỉ làm thời gian giảm. JIT có thể thay đổi cách inline, layout mã, escape analysis và chiến lược cấp phát. Benchmark đo ngay lần chạy đầu có thể phản ánh startup; benchmark đo sau warm-up phản ánh trạng thái ổn định hơn.

Cần xác định câu hỏi đo là cold start, thời gian khởi động, steady-state throughput hay latency của một yêu cầu sau khi hệ thống đã nóng.

### 6.2. CPU frequency, turbo và thermal throttling

Tần số CPU có thể thay đổi theo tải, giới hạn công suất và nhiệt độ. Một benchmark ngắn có thể chạy ở turbo cao, trong khi benchmark dài làm CPU nóng và giảm tần số.

Các tiến trình khác cũng cạnh tranh công suất và tài nguyên CPU. Vì vậy, cần ghi lại model CPU, chính sách nguồn, trạng thái nhiệt nếu có thể và thời lượng chạy.

### 6.3. Scheduler và context switch

Hệ điều hành có thể tạm dừng tiến trình để chạy tác vụ khác. Thread migration giữa các lõi làm mất một phần trạng thái cache cục bộ; context switch cũng có thể làm thay đổi working set.

Nếu benchmark có nhiều luồng, scheduler và affinity ảnh hưởng cách luồng được phân bố. Một lần chạy trên cùng số lõi nhưng placement khác có thể có thời gian khác.

### 6.4. Cache và TLB

Cache CPU giữ các dòng dữ liệu và lệnh gần đây. TLB lưu ánh xạ địa chỉ ảo sang địa chỉ vật lý. Cold cache hoặc TLB miss có thể làm một lượt chạy đầu chậm hơn những lượt sau.

Kích thước working set, thứ tự truy cập, cache contention và page size đều ảnh hưởng. Khi benchmark một thuật toán có truy cập dữ liệu lớn, cần phân biệt phép đo cold-cache và warm-cache nếu cả hai đều có ý nghĩa.

### 6.5. Page fault và cấp phát trang

Lần đầu chạm vào một trang bộ nhớ có thể kích hoạt page fault để hệ điều hành cấp trang hoặc nạp nội dung. Một phép đo chỉ tính thời gian cấp phát địa chỉ ảo nhưng chưa ghi vào từng trang có thể bỏ sót chi phí chạm trang.

First-touch policy trên hệ thống NUMA có thể đặt trang vật lý gần node của CPU đầu tiên truy cập. Nếu một luồng khác ở node xa dùng dữ liệu, truy cập có thể phải đi qua liên kết liên node và chậm hơn.

### 6.6. NUMA và vị trí bộ nhớ

Trên máy NUMA, thời gian truy cập RAM phụ thuộc node chứa trang và node đang chạy luồng. Khởi tạo dữ liệu trên một node rồi xử lý trên node khác có thể tạo remote-memory access.

Để benchmark có thể lặp lại, cần kiểm soát hoặc ghi lại CPU affinity, memory policy, số socket và cách khởi tạo dữ liệu. Không phải hệ thống nào cũng có NUMA; nếu không có, bỏ qua yếu tố này thay vì giả định.

### 6.7. I/O và tác vụ nền

Đọc tệp, ghi log, đồng bộ đĩa, network traffic và tiến trình nền có thể chen vào thời gian đo. Nếu benchmark tạo dữ liệu ngay trước vùng đo, chi phí page cache hoặc I/O có thể lẫn vào kết quả thuật toán.

Hãy xác định rõ benchmark đo phần lõi trong RAM hay toàn bộ đường đi gồm đọc, parse, cấp phát, xử lý và ghi kết quả.


## 7. Thiết kế benchmark có kiểm soát

Một benchmark tốt xác định trước đại lượng cần đo, tạo workload đại diện và kiểm soát các yếu tố có thể làm thay đổi kết quả. Không nên bắt đầu bằng việc chạy một vòng lặp rồi lấy một con số thời gian duy nhất.

### 7.1. Xác định câu hỏi đo

Trước tiên hãy chọn một câu hỏi cụ thể:

- Chi phí cấp phát mỗi đối tượng là bao nhiêu?
- Allocation rate thay đổi thế nào khi tăng số yêu cầu?
- Live set sau collection là bao nhiêu?
- GC chiếm bao nhiêu CPU hoặc gây pause bao lâu?
- Pool/arena có giảm latency nhưng tăng bộ nhớ giữ lại không?
- Kết quả thay đổi thế nào giữa cold start và steady state?

Mỗi câu hỏi cần một phép đo phù hợp. Thời gian tổng không đủ để trả lời tất cả.

### 7.2. Tách setup khỏi vùng đo

Nếu muốn đo thao tác xử lý, hãy tạo dữ liệu và cấu hình môi trường trước vùng đo. Nếu muốn đo end-to-end, giữ setup trong vùng đo và ghi rõ điều đó.

Ví dụ khung benchmark:

~~~text
prepare_input()
warm_up_if_measuring_steady_state()
reset_or_record_gc_state()

start_measurement()
run_workload()
stop_measurement()

record_latency_throughput_allocations_gc_memory()
~~~

Không nên ép GC giữa các vòng đo mà không giải thích mục đích. Việc gọi GC thủ công có thể làm thay đổi heap, cache và lịch chạy; nó không đại diện cho hành vi tự nhiên của ứng dụng.

### 7.3. Kiểm soát JIT và warm-up

Với runtime có JIT, cần chạy đủ warm-up để đạt trạng thái steady-state nếu đó là mục tiêu. Nên quan sát thời gian qua nhiều vòng để xem đã ổn định hay chưa, thay vì chọn tùy ý một số vòng cố định.

Nếu mục tiêu là startup, không warm-up trước khi đo. Khi đó cần chạy tiến trình mới cho từng mẫu hoặc dùng phương pháp đo startup được kiểm soát.

Không gộp cold-start và steady-state vào một trung bình duy nhất vì chúng mô tả hai tình huống triển khai khác nhau.

### 7.4. Kiểm soát GC và trạng thái heap

Có thể chọn một trong các cách:

- Đo workload trong điều kiện GC tự nhiên và ghi lại mọi collection.
- Tạo một snapshot hoặc mốc heap trước vùng đo để so sánh các lần chạy.
- Đo riêng allocation-heavy workload và workload ít cấp phát.
- Ghi rõ có gọi GC chủ động hay không.

Nếu so sánh hai thuật toán, hãy chạy chúng trong trạng thái heap tương đương hoặc lặp đủ nhiều để trạng thái ngẫu nhiên không chi phối. Không nên để thuật toán A chạy ngay sau một major collection còn thuật toán B chạy khi heap đã đầy mà không kiểm soát thứ tự.

### 7.5. Lặp lại và thống kê

Thời gian chạy có thể biến động. Hãy chạy nhiều lần độc lập, lưu các mẫu thô và báo cáo thống kê phù hợp:

- Median (p50): ít nhạy với một số ngoại lệ lớn.
- p90, p95, p99: mô tả phần đuôi latency.
- Mean và standard deviation: hữu ích khi phân bố và mục tiêu phù hợp.
- Min: chỉ nên dùng như tham khảo cho trạng thái ít nhiễu, không đại diện trải nghiệm thường gặp.

Với benchmark latency, phân bố thường lệch phải do GC, scheduler hoặc I/O. Trung bình có thể bị kéo lên bởi một số pause dài; chỉ báo cáo mean sẽ che mất hình dạng phân bố.

### 7.6. Ngẫu nhiên hóa thứ tự và tránh bias

Nếu so sánh nhiều phiên bản, hãy luân phiên hoặc ngẫu nhiên hóa thứ tự chạy để một phiên bản không luôn được đo trong trạng thái CPU mát, cache nóng hoặc heap rỗng hơn.

Dữ liệu đầu vào cũng cần đa dạng và có seed được ghi lại. Nếu thuật toán có hành vi phụ thuộc dữ liệu, một mẫu duy nhất có thể tạo kết quả thiên lệch.

### 7.7. Ghi lại môi trường

Một báo cáo benchmark nên ghi:

- CPU, số lõi, socket, RAM và hệ điều hành.
- Phiên bản runtime, VM, compiler và thư viện.
- Tham số heap, GC, allocator và JIT nếu có.
- Số luồng, affinity và chính sách NUMA.
- Phiên bản mã nguồn, cấu hình build và cờ tối ưu hóa.
- Nguồn dữ liệu, kích thước, phân bố và seed.
- Trạng thái warm-up, cache, page cache và GC.

Nếu không ghi phiên bản runtime và cấu hình GC, kết quả khó tái tạo sau khi nâng cấp môi trường.

## 8. Các phép đo bộ nhớ cần phân biệt

Một báo cáo nên phân biệt ít nhất các đại lượng sau:

| Đại lượng | Ý nghĩa | Câu hỏi trả lời |
| --- | --- | --- |
| Allocation bytes | Tổng byte mới được cấp phát trong khoảng đo | Chương trình tạo bao nhiêu dữ liệu mới? |
| Allocation count | Số đối tượng hoặc block được tạo | Có quá nhiều đối tượng nhỏ không? |
| Allocation rate | Byte cấp phát trên giây | Tốc độ tạo rác là bao nhiêu? |
| Live heap | Dữ liệu còn sống sau một mốc hoặc collection | Ứng dụng thực sự giữ bao nhiêu? |
| Retained heap | Dữ liệu được giữ gián tiếp bởi một gốc/tham chiếu | Điều gì ngăn bộ nhớ được giải phóng? |
| Heap committed/reserved | Vùng heap runtime đã xin hoặc dành trước | Runtime đang giữ bao nhiêu vùng nhớ? |
| RSS | Trang vật lý đang resident cho tiến trình theo hệ điều hành | Tiến trình chiếm bao nhiêu RAM thực tế? |

Các chỉ số này không cộng hoặc thay thế trực tiếp cho nhau. RSS có thể bao gồm code, stack, native allocation, memory mapping và heap; live heap thường chỉ là một phần.

### 8.1. Đo mức cấp phát

Có thể đếm byte và số lần cấp phát trong một khoảng workload. Khi so sánh hai cách cài đặt, hãy chuẩn hóa theo một đơn vị công việc:

~~~text
bytes_per_operation = allocated_bytes / completed_operations
allocations_per_operation = allocation_count / completed_operations
~~~

Chuẩn hóa theo thao tác hoàn thành giúp so sánh khi throughput giữa các phiên bản khác nhau. Nếu chỉ so allocation bytes trên giây, một phiên bản xử lý nhanh hơn có thể trông như cấp phát nhiều hơn dù mỗi yêu cầu tạo ít đối tượng hơn.

### 8.2. Đo live set và retained heap

Đo live heap tại cùng một điểm trong vòng đời ứng dụng, chẳng hạn sau khi hoàn tất workload và sau một collection theo quy trình được công bố. Để tìm retained heap, cần phân tích đồ thị tham chiếu hoặc dùng heap profiler để xác định các đường tham chiếu giữ đối tượng.

Một snapshot duy nhất không luôn chỉ ra nguyên nhân. So sánh snapshot trước/sau một pha, xem dominator tree hoặc retained size có thể cho biết cấu trúc nào giữ phần lớn heap.

### 8.3. Đo RSS và bộ nhớ native

RSS hữu ích khi quan tâm lượng RAM tiến trình chiếm trên hệ điều hành. Tuy nhiên, RSS không đồng nghĩa với số byte đối tượng sống. Native buffer, thư viện, stack, JIT code, mapped file và trang heap trống có thể vẫn nằm trong RSS.

Nếu RSS cao sau khi GC, không nhất thiết có rò rỉ đối tượng. Runtime có thể giữ trang để tái sử dụng. Cần xem live heap, retained heap, native memory và xu hướng RSS qua thời gian trước khi kết luận.

## 9. Ví dụ benchmark: tạo đối tượng tạm và tái sử dụng buffer

Giả sử một parser đọc nhiều bản ghi. Cách A tạo một đối tượng token cho mỗi trường; cách B tái sử dụng một buffer hoặc đối tượng mutable trong phạm vi xử lý một bản ghi.

~~~text
# Cách A: tạo đối tượng tạm
for record in records:
    token = new Token(record.field)
    consume(token)

# Cách B: tái sử dụng vùng đệm
buffer = new TokenBuffer()
for record in records:
    buffer.set(record.field)
    consume(buffer)
~~~

Cách B có thể giảm allocation count và allocation rate. Nhưng nếu `consume` giữ tham chiếu đến buffer thay vì chỉ đọc nội dung ngay, các kết quả trước có thể bị ghi đè và thuật toán sai. Muốn tái sử dụng an toàn, cần xác định rõ quyền sở hữu và thời gian sống của dữ liệu.

### 9.1. Các đại lượng cần so sánh

- Thời gian xử lý mỗi bản ghi và throughput.
- Byte cấp phát trên mỗi bản ghi.
- Số đối tượng trên mỗi bản ghi.
- Live heap và retained heap sau workload.
- Số lần GC và tổng/p99 pause time.
- RSS và native memory nếu buffer dùng vùng native.

### 9.2. Kết quả có thể đánh đổi

Tái sử dụng buffer có thể giảm GC nhưng tăng trạng thái mutable, yêu cầu đồng bộ hoặc giới hạn xử lý song song. Nếu một buffer dùng chung giữa các luồng, lock contention có thể xóa mất lợi ích. Nếu mỗi luồng có buffer riêng, bộ nhớ có thể tăng theo số luồng.

Vì vậy, không thể kết luận cách B tốt hơn chỉ vì cấp phát ít hơn. Cần kiểm tra tính đúng đắn, thời gian, bộ nhớ và khả năng mở rộng cùng lúc.

## 10. Ví dụ: GC pause và tail latency

Một dịch vụ xử lý yêu cầu với thời gian thường khoảng vài mili giây. Trong một số thời điểm, GC thực hiện pha stop-the-world và tạm dừng các luồng ứng dụng. Các yêu cầu đang chờ có thể bị kéo dài, tạo ra p99 cao dù p50 gần như không đổi.

Giả sử một tập mẫu latency có phần lớn yêu cầu quanh 5 ms nhưng một số yêu cầu bị kéo dài lên 80 ms khi GC pause. Mean sẽ tăng, nhưng median có thể vẫn gần 5 ms. Nếu chỉ nhìn p50, vấn đề tail latency bị bỏ sót; nếu chỉ nhìn max, một ngoại lệ duy nhất có thể làm báo cáo quá nhạy.

Nên đối chiếu timeline latency với GC log hoặc sự kiện profiler. Nếu các đỉnh latency trùng thời điểm pause, có bằng chứng về mối liên hệ. Tuy nhiên, tương quan thời gian chưa luôn chứng minh GC là nguyên nhân duy nhất; scheduler, I/O hoặc CPU contention có thể cùng xảy ra.

## 11. Thiết kế thí nghiệm để cô lập nguyên nhân

Khi kết quả biến động, thay đổi một nhóm yếu tố có kiểm soát để xác định nguyên nhân:

1. Giữ input và runtime cố định, thay đổi allocation rate.
2. Giữ allocation rate gần cố định, thay đổi live set.
3. Giữ workload cố định, thay đổi heap limit hoặc GC configuration.
4. So sánh cold-start và steady-state riêng.
5. So sánh một luồng và nhiều luồng.
6. So sánh local memory và remote NUMA placement nếu nền tảng hỗ trợ.
7. Tách xử lý trong RAM khỏi đọc/ghi tệp.

Không thay nhiều yếu tố cùng lúc rồi quy kết thay đổi thời gian cho một nguyên nhân. Nếu thay heap size, số luồng và runtime đồng thời, không thể biết yếu tố nào tạo ra khác biệt.

### 11.1. Ma trận thí nghiệm

| Yếu tố | Mức thử | Đại lượng quan sát |
| --- | --- | --- |
| Allocation rate | Thấp / vừa / cao | GC frequency, CPU, throughput |
| Live set | Nhỏ / gần heap limit / lớn | Pause, occupancy, RSS |
| Warm-up | Cold / warm / steady | Startup và latency |
| Luồng | 1 / nhiều | Contention, throughput, allocation per op |
| Heap limit | Nhỏ / vừa / lớn | Collection frequency và pause |
| Truy cập bộ nhớ | Local / remote NUMA | Latency và bandwidth |

Mỗi cấu hình nên được lặp lại, có seed và thông số môi trường được lưu lại.

## 12. Đọc kết quả và chẩn đoán

Một số dấu hiệu thường gặp:

- **Allocation rate cao, live set thấp:** workload tạo nhiều đối tượng tạm. Xem có thể giảm object churn hoặc gộp thao tác không.
- **Live set tăng qua các pha:** có thể ứng dụng đang giữ dữ liệu lâu hơn dự kiến hoặc có tham chiếu không cần thiết.
- **GC thường xuyên nhưng pause ngắn:** có thể collector đang thu gom vùng trẻ thường xuyên; xem tổng CPU GC và throughput.
- **Pause dài, heap gần giới hạn:** có thể cần xem live set, promotion, old-generation collection hoặc cấu hình heap.
- **RSS cao nhưng live heap thấp:** xem native memory, heap committed, fragmentation và trang runtime giữ lại.
- **Thời gian giảm sau vài vòng:** có thể do JIT, cache warm-up hoặc page cache, không nhất thiết do thuật toán thay đổi.
- **Một luồng nhanh nhưng nhiều luồng chậm:** xem allocator contention, lock, false sharing, GC coordination và băng thông RAM.
- **p50 ổn định nhưng p99 dao động:** xem GC pause, scheduler, I/O và các sự kiện hiếm.

Các dấu hiệu này là giả thuyết chẩn đoán, không phải kết luận tự động. Hãy đối chiếu log, profiler và thí nghiệm kiểm soát.

## 13. Các lỗi thường gặp

- **Đồng nhất allocation với bộ nhớ đang dùng:** byte cấp phát tích lũy có thể lớn trong khi live set nhỏ.
- **Đồng nhất RSS với live heap:** RSS gồm nhiều vùng nhớ ngoài đối tượng heap.
- **Cho rằng GC không có chi phí:** GC tiêu thụ CPU, băng thông và có thể gây pause.
- **Giả định GC luôn chạy ngay khi đối tượng hết tham chiếu:** thời điểm thu gom do runtime quyết định.
- **Đo một lần rồi kết luận:** JIT, GC, scheduler và cache tạo biến động giữa các lần chạy.
- **Không phân biệt startup và steady-state:** hai chế độ trả lời hai câu hỏi hiệu năng khác nhau.
- **Ép GC giữa các mẫu mà không ghi rõ:** làm thay đổi trạng thái runtime và có thể tạo benchmark không đại diện.
- **Chỉ báo cáo mean:** có thể che khuất tail latency và pause dài.
- **Tối ưu giảm allocation nhưng làm sai vòng đời:** tái sử dụng buffer có thể ghi đè dữ liệu còn cần dùng.
- **Bỏ qua bộ nhớ native và tài nguyên ngoài heap:** socket, file handle hoặc GPU buffer không tự được quản lý giống đối tượng heap.
- **Không kiểm soát số luồng và NUMA:** placement khác nhau có thể thay đổi thời gian truy cập.
- **Thay nhiều yếu tố cùng lúc:** không xác định được nguyên nhân tạo ra khác biệt.

## 14. Bài tập tự kiểm tra

### Bài 1: Allocation rate

Một yêu cầu tạo 24 KiB dữ liệu mới. Hệ thống xử lý 4.000 yêu cầu mỗi giây. Tính allocation rate xấp xỉ theo MiB/s.

**Gợi ý trả lời:** 24 × 4.000 = 96.000 KiB/s. Chia 1.024 được khoảng 93,75 MiB/s. Đây là lượng cấp phát mới, không phải live heap tăng mỗi giây.

### Bài 2: Allocation và live set

Một vòng lặp tạo 10 triệu đối tượng tạm nhưng chỉ giữ lại 100 đối tượng cuối cùng. Có thể kết luận heap live set là 10 triệu đối tượng không? Vì sao?

**Gợi ý trả lời:** không. Nếu các đối tượng trước không còn được tham chiếu, chúng có thể trở thành rác. Allocation count tích lũy là 10 triệu nhưng live set sau collection có thể chỉ gần 100 đối tượng cộng dữ liệu phụ trợ.

### Bài 3: RSS sau GC

Sau một đợt GC, live heap giảm từ 2 GB xuống 500 MB nhưng RSS vẫn gần 2 GB. Nêu hai lý do có thể xảy ra.

**Gợi ý trả lời:** runtime giữ các trang heap đã xin để tái sử dụng; RSS còn chứa native memory, stack, code hoặc mapping. Cần đo thêm committed heap và native allocation.

### Bài 4: Tail latency

p50 của dịch vụ ổn định nhưng p99 tăng đột biến. Những sự kiện nào cần kiểm tra?

**Gợi ý trả lời:** GC pause, scheduler/context switch, page fault, I/O, lock contention, CPU throttling và các sự kiện nền trùng với thời điểm latency tăng.

### Bài 5: Warm-up

Bạn muốn đo cold-start của một ứng dụng có JIT. Có nên chạy warm-up trước vùng đo không? Vì sao?

**Gợi ý trả lời:** không. Warm-up sẽ thay đổi trạng thái JIT và làm mất chi phí startup. Cần chạy tiến trình mới theo một quy trình cold-start nhất quán.

### Bài 6: Tái sử dụng buffer

Một phiên bản giảm allocation bằng cách dùng chung một buffer giữa nhiều luồng. Nêu hai nguy cơ cần kiểm tra.

**Gợi ý trả lời:** race condition hoặc ghi đè dữ liệu trước khi luồng khác sử dụng xong; lock contention khi đồng bộ. Buffer riêng theo luồng tránh một số race nhưng làm tăng bộ nhớ theo số luồng.

### Bài 7: Thiết kế thí nghiệm

Bạn nghi GC làm tăng p99. Hãy đề xuất các số liệu cần ghi để kiểm tra giả thuyết.

**Gợi ý trả lời:** timestamp latency từng yêu cầu hoặc histogram p50/p95/p99; GC start/end và pause duration; số collection, allocation rate, heap occupancy/live set; CPU và throughput; đối chiếu timeline và lặp lại với workload cố định.

## Kết luận

Chi phí cấp phát phụ thuộc đường đi allocator, kích thước và vòng đời đối tượng, trạng thái heap, mức tranh chấp và khả năng tái sử dụng vùng nhớ. Với GC, cần phân biệt allocation rate, live set, retained heap, heap occupancy và RSS. GC giúp thu hồi đối tượng không còn reachable nhưng vẫn tiêu tốn CPU, băng thông và đôi khi tạo pause ảnh hưởng trực tiếp đến tail latency.

Kết quả thực nghiệm còn chịu tác động của JIT, warm-up, tần số CPU, scheduler, cache, TLB, page fault, NUMA và I/O. Một benchmark đáng tin cậy phải xác định rõ đang đo cold-start hay steady-state, kiểm soát trạng thái heap, lặp nhiều lần, ghi phân vị latency và thu thập chỉ số cấp phát/GC phù hợp.

Khi thấy biến động, hãy coi đó là tín hiệu cần chẩn đoán bằng dữ liệu: tách allocation khỏi live memory, tách GC pause khỏi thời gian xử lý, và tách hiệu năng thuật toán khỏi trạng thái môi trường. Chỉ sau khi kiểm soát các yếu tố này, ta mới có thể so sánh công bằng hai cách cài đặt và giải thích được vì sao một phiên bản nhanh hoặc ổn định hơn.
