# Tách ảnh hưởng của khởi động, cấp phát, thu gom rác và bộ nhớ đệm

## Vì sao cần tách các nguồn chi phí?

Khi đo hiệu năng một cấu trúc dữ liệu, thời gian quan sát được thường bao gồm nhiều thành phần: khởi động tiến trình, nạp thư viện, biên dịch mã, cấp phát bộ nhớ, thu gom rác, truy cập cache và công việc của chính thao tác cần đo. Nếu chỉ bấm giờ toàn bộ chương trình rồi gán kết quả cho cấu trúc dữ liệu, ta có thể kết luận sai.

Ví dụ, một phép tìm kiếm trên mảng có thể nhanh hơn danh sách liên kết vì dữ liệu nằm liên tiếp và tận dụng cache CPU tốt hơn. Nhưng nếu chương trình tạo mảng lớn bên trong vùng đo còn danh sách liên kết được tạo từ trước, phép so sánh đã tính cả chi phí khởi tạo của một bên. Tương tự, lần chạy đầu của chương trình dùng runtime có JIT có thể chậm do nạp lớp và biên dịch mã; các lần sau nhanh hơn dù thuật toán không đổi.

Trong module cấu trúc dữ liệu, ta quan tâm đến thao tác, bất biến, độ phức tạp thời gian và bộ nhớ. Muốn đánh giá đúng các lựa chọn đó, cần thiết kế thí nghiệm để phân biệt **chi phí của thao tác**, **chi phí quản lý bộ nhớ**, **chi phí khởi động** và **chi phí do hệ thống phân cấp bộ nhớ**.

## Mô hình thời gian quan sát

Một phép đo tổng thể có thể được hình dung như sau:

`T_observed = T_startup + T_setup + T_operation + T_allocation + T_GC + T_cache_effects + T_noise`

Đây là cách phân loại để suy nghĩ, không phải công thức cộng các thành phần độc lập một cách chính xác. Một số chi phí chồng lấn hoặc tương tác với nhau. Chẳng hạn, cấp phát có thể làm tăng áp lực GC; GC có thể làm thay đổi cache; khởi động có thể nạp dữ liệu vào cache trước khi thao tác được đo.

Hãy xác định trước mục tiêu:

- **Thời gian khởi động:** từ lúc yêu cầu chạy chương trình đến khi dịch vụ sẵn sàng nhận công việc.
- **Độ trễ lần đầu:** thời gian xử lý thao tác đầu tiên, có thể gồm nạp dữ liệu, khởi tạo cấu trúc hoặc JIT.
- **Hiệu năng ổn định:** thời gian hoặc thông lượng sau khi hệ thống đã khởi động và đạt trạng thái vận hành đại diện.
- **Chi phí bộ nhớ:** lượng bộ nhớ sử dụng, số byte cấp phát, tần suất GC và thời gian dừng do GC.
- **Hiệu quả truy cập dữ liệu:** ảnh hưởng của cache CPU, TLB, cache của hệ điều hành và thiết bị lưu trữ.

Không có một phép đo duy nhất đại diện cho tất cả mục tiêu. Nếu người dùng cần biết thời gian từ khi mở ứng dụng đến khi có kết quả đầu tiên, phải giữ chi phí khởi động trong phép đo. Nếu muốn so sánh độ phức tạp của thao tác tìm kiếm, cần đo riêng phần thao tác sau khi dữ liệu và cấu trúc đã sẵn sàng.

## 1. Tách chi phí khởi động

### Khởi động bao gồm những gì?

Khi một tiến trình bắt đầu, hệ điều hành và runtime có thể thực hiện nhiều công việc:

- Tạo tiến trình, ánh xạ vùng nhớ và nạp thư viện.
- Khởi tạo runtime, bộ cấp phát, bộ thu gom rác và các thành phần dùng chung.
- Nạp lớp, module, cấu hình hoặc dữ liệu ban đầu.
- Tạo cấu trúc dữ liệu và xây dựng chỉ mục.
- Biên dịch mã theo yêu cầu trong runtime có JIT.
- Tạo kết nối, mở file hoặc khởi tạo thread pool.

Vì vậy, thời gian khởi động không đồng nghĩa với thời gian thực hiện một thao tác dữ liệu. Một chương trình nhỏ có thể mất phần lớn thời gian ở giai đoạn khởi tạo; khi chạy lâu, phần chi phí này được phân bổ trên nhiều yêu cầu.

### Đo thời gian từ tiến trình mới

Để đo cold start, hãy chạy mỗi mẫu trong một tiến trình mới. Bên ngoài tiến trình, dùng đồng hồ đơn điệu độ phân giải cao để đo từ lúc bắt đầu khởi chạy đến khi chương trình phát tín hiệu sẵn sàng.

Ví dụ:

~~~
for each sample:
    start = monotonic_clock()
    process = launch_program()
    wait_until_ready_signal(process)
    elapsed = monotonic_clock() - start
    record(elapsed)
    stop(process)
~~~

Tín hiệu sẵn sàng phải được định nghĩa rõ. Nếu chương trình chỉ mở socket rồi mới nạp dữ liệu nền, “socket đã mở” và “đã sẵn sàng phục vụ truy vấn” là hai mốc khác nhau. Hãy chọn mốc tương ứng với trải nghiệm hoặc hợp đồng dịch vụ cần đánh giá.

Thực hiện nhiều lần khởi chạy độc lập. Không nên chỉ lấy một lần chạy đầu vì hệ điều hành, bộ nhớ đệm file, trạng thái máy và tác vụ nền có thể làm kết quả dao động.

### Đo hiệu năng sau khởi động

Nếu mục tiêu là đo thao tác, hãy tách khởi tạo khỏi vùng bấm giờ:

1. Khởi chạy chương trình.
2. Nạp hoặc tạo dữ liệu kiểm thử.
3. Xây dựng cấu trúc dữ liệu.
4. Thực hiện các lượt warm-up nếu runtime cần ổn định.
5. Bắt đầu đo các thao tác mục tiêu.
6. Ghi kết quả và dừng phép đo.

Điều này không có nghĩa là bỏ qua chi phí khởi tạo trong mọi báo cáo. Hãy báo cáo riêng thời gian khởi động và thời gian thao tác để người đọc biết hệ thống trả giá ở giai đoạn nào.

### JIT và warm-up

Trong runtime có biên dịch JIT, mã có thể được thực thi bằng trình thông dịch hoặc mã chưa tối ưu trước khi được biên dịch thành mã máy tối ưu. Vì thế, vài lần gọi đầu có thể chậm hơn đáng kể.

Warm-up là thực hiện một số thao tác đại diện trước khi đo. Số lượt warm-up nên đủ để hiệu năng và trạng thái biên dịch ổn định, thay vì chọn tùy tiện một con số rồi giả định mọi chương trình đều giống nhau. Có thể theo dõi thời gian từng lô để nhận biết xu hướng ổn định.

Không nên dùng warm-up khi mục tiêu chính là cold start hoặc độ trễ lần đầu. Với dịch vụ thực tế, có thể cần báo cáo cả cold start, first-request latency và steady-state latency.

## 2. Tách chi phí cấp phát bộ nhớ

### Cấp phát nằm ở đâu trong phép đo?

Cấp phát (allocation) là việc yêu cầu vùng nhớ để lưu đối tượng hoặc phần tử mới. Chi phí có thể gồm:

- Tìm vùng nhớ phù hợp trong allocator.
- Cập nhật metadata và căn chỉnh địa chỉ.
- Khởi tạo hoặc xóa nội dung vùng nhớ.
- Mở rộng vùng heap hoặc yêu cầu thêm trang từ hệ điều hành.
- Tạo áp lực lên bộ thu gom rác trong runtime quản lý bộ nhớ.

Hai cách đo có ý nghĩa khác nhau:

**Đo riêng thao tác trên cấu trúc đã tồn tại:** tạo cấu trúc và dữ liệu trước vùng đo, sau đó chỉ đo tìm kiếm, duyệt hoặc cập nhật mục tiêu.

**Đo toàn bộ đường đi của ứng dụng:** bao gồm cấp phát nút, mở rộng mảng, tạo đối tượng và giải phóng hoặc thu gom rác như khi hệ thống chạy thật.

Nếu ứng dụng thực tế phải tạo một nút mới cho mỗi lần thêm vào danh sách liên kết, chi phí cấp phát là một phần của workload và không nên bị loại khỏi phép đo tổng thể. Nhưng nếu đang so sánh riêng chi phí tìm kiếm, hãy chuẩn bị dữ liệu trước để việc cấp phát không làm nhiễu kết quả.

### Ví dụ: mảng động và danh sách liên kết

Giả sử cần thêm `N` phần tử:

- Mảng động có thể cấp phát một vùng liên tục và tăng dung lượng theo từng đợt. Thao tác thêm cuối thường `O(1)` khấu hao, nhưng khi mở rộng có thể sao chép `O(n)` phần tử.
- Danh sách liên kết thường cấp phát một nút cho mỗi phần tử. Mỗi lần thêm tại đầu hoặc tại vị trí đã biết có thể `O(1)` về số liên kết, nhưng có thêm chi phí allocator và metadata của nút.

Nếu chỉ đo thời gian cập nhật liên kết mà không tính cấp phát, ta đang đo một phần của thao tác. Nếu muốn biết chi phí thực tế khi thêm phần tử mới, hãy tính cả cấp phát và ảnh hưởng bộ nhớ.

### Đo số byte cấp phát

Ngoài thời gian, hãy ghi nhận:

- Tổng byte được cấp phát trong một thao tác hoặc một lô.
- Số lần cấp phát.
- Kích thước đối tượng trung bình và phân bố kích thước.
- Dung lượng heap đang dùng và đỉnh sử dụng.
- Số lần mở rộng vùng lưu trữ.

Có thể dùng profiler, bộ đếm của runtime hoặc allocator instrumentation. Cần kiểm tra công cụ có làm thay đổi hành vi chương trình hay không; việc theo dõi từng lần cấp phát có thể tạo overhead đáng kể.

### Tránh để trình biên dịch loại bỏ công việc

Nếu tạo đối tượng nhưng không bao giờ sử dụng kết quả, trình biên dịch có thể tối ưu bỏ một phần hoặc toàn bộ công việc. Benchmark cần tiêu thụ kết quả theo cách mà harness hỗ trợ, chẳng hạn kiểm tra checksum hoặc đưa kết quả vào một biến quan sát được.

Ngược lại, không nên thêm thao tác quá nặng vào vùng đo chỉ để “giữ” kết quả. Phần tiêu thụ kết quả phải đủ nhẹ và được áp dụng như nhau cho các phương án.

## 3. Tách ảnh hưởng của thu gom rác

### GC hoạt động như thế nào?

Trong runtime quản lý bộ nhớ tự động, đối tượng không còn được tham chiếu có thể được thu gom sau đó. GC có thể chạy khi heap đạt ngưỡng, khi áp lực cấp phát tăng hoặc theo chính sách của runtime.

Một số GC dừng các luồng ứng dụng trong một khoảng thời gian (stop-the-world); một số GC thực hiện một phần công việc đồng thời với ứng dụng. Dù cách triển khai khác nhau, GC vẫn có thể ảnh hưởng tới:

- Độ trễ do pause.
- Thông lượng CPU do công việc thu gom.
- Lượng bộ nhớ cần giữ để tránh thu gom quá thường xuyên.
- Locality do đối tượng được di chuyển hoặc vùng nhớ được tái sử dụng.
- Độ trễ đuôi (tail latency) khi một request trùng với giai đoạn GC.

Vì vậy, hai cấu trúc có thời gian thao tác trung bình gần nhau vẫn có thể có p99 khác nhau nếu một cấu trúc tạo nhiều đối tượng tạm.

### Thiết kế hai kiểu thí nghiệm

**Thí nghiệm thao tác với dữ liệu đã cấp phát:** tạo cấu trúc và phần tử trước vùng đo, sau đó đo tìm kiếm hoặc duyệt. Mục tiêu là hạn chế GC phát sinh do khởi tạo dữ liệu trong lúc đo.

**Thí nghiệm workload thực tế có cấp phát:** chạy chuỗi thêm, xóa, cập nhật và truy vấn trong thời gian đủ dài để GC xuất hiện theo điều kiện vận hành. Mục tiêu là đo cả chi phí cấp phát, thu gom và độ trễ mà người dùng có thể gặp.

Hai kết quả trả lời hai câu hỏi khác nhau. Không nên tắt GC trong phép đo rồi dùng kết quả đó làm đại diện cho ứng dụng vốn luôn chạy GC.

### Không ép GC trước từng lần đo một cách tùy tiện

Gọi thủ công hàm yêu cầu GC trước mỗi mẫu có thể tạo một trạng thái heap không giống khi vận hành. Nó cũng thêm thời gian dừng và có thể làm nóng hoặc làm nguội cache theo cách riêng. Một số runtime còn không bảo đảm yêu cầu đó sẽ thực hiện một chu kỳ thu gom đầy đủ ngay lập tức.

Nếu cần đo trạng thái heap sạch, hãy mô tả rõ cách chuẩn bị và đo riêng chi phí chuẩn bị. Với workload dài hạn, nên để GC hoạt động tự nhiên và ghi nhận số lần thu gom, thời gian pause và lượng dữ liệu được thu gom.

### Những số liệu GC nên ghi nhận

| Chỉ số | Ý nghĩa |
|---|---|
| Allocation rate | Tốc độ cấp phát, ví dụ byte/giây |
| Allocated bytes/op | Số byte cấp phát trung bình trên một thao tác |
| GC count | Số chu kỳ thu gom theo từng thế hệ hoặc loại |
| GC pause time | Thời gian ứng dụng bị dừng hoặc bị ảnh hưởng bởi GC |
| Heap occupancy | Lượng heap đang được sử dụng |
| Promotion rate | Tốc độ đối tượng sống lâu được chuyển sang vùng/thế hệ lâu dài |
| Tail latency | Độ trễ p95/p99 để thấy các đợt dừng hiếm nhưng dài |

Tên và khả năng đo các chỉ số phụ thuộc runtime. Hãy ghi rõ công cụ và định nghĩa chỉ số khi báo cáo.

## 4. Tách ảnh hưởng của bộ nhớ đệm

Từ “cache” có thể chỉ nhiều tầng khác nhau. Không nên gộp chúng thành một khái niệm duy nhất.

### Cache CPU và TLB

CPU có nhiều tầng cache, thường gồm L1, L2 và L3/LLC. Cache giữ các dòng dữ liệu gần CPU để giảm thời gian truy cập RAM. TLB lưu ánh xạ địa chỉ ảo sang địa chỉ vật lý; TLB miss có thể phát sinh thêm chi phí tra cứu bảng trang.

Mảng lưu phần tử liên tiếp nên khi truy cập một phần tử, các phần tử lân cận có thể được nạp cùng cache line. Danh sách liên kết thường phải đi theo con trỏ từ nút này sang nút khác; nếu các nút nằm rải rác, CPU khó dự đoán địa chỉ tiếp theo và có thể gặp nhiều cache miss.

Đây là lý do hai cấu trúc có cùng độ phức tạp `O(n)` khi duyệt nhưng thời gian thực tế có thể rất khác nhau.

### Cache nóng và cache lạnh

- **Cache nóng (warm cache):** dữ liệu hoặc phần lớn dữ liệu cần dùng đã có trong cache phù hợp.
- **Cache lạnh (cold cache):** dữ liệu cần dùng chưa có trong cache đó và phải được lấy từ tầng bộ nhớ thấp hơn.

Để đo warm-cache, có thể chạy một hoặc nhiều lượt quét dữ liệu trước khi bắt đầu phép đo. Cần xác định cache nào đang được làm nóng: CPU cache, page cache của hệ điều hành hay cache ứng dụng.

Để đo cold-cache, phải kiểm soát tầng cache cụ thể. Khởi động lại tiến trình không đồng nghĩa đã xóa page cache của hệ điều hành hoặc làm sạch mọi cache phần cứng. Xóa cache hệ điều hành có thể cần quyền quản trị và ảnh hưởng các tiến trình khác; không nên dùng thao tác đó mà không ghi rõ điều kiện thí nghiệm.

Một cách thực tế hơn để khảo sát cache CPU là thay đổi working set:

- Working set nhỏ hơn cache mục tiêu: dữ liệu có thể vừa trong cache sau warm-up.
- Working set lớn hơn LLC: dữ liệu khó nằm trọn trong cache CPU cuối.
- Truy cập tuần tự: khai thác locality không gian và prefetch phần cứng.
- Truy cập ngẫu nhiên: giảm khả năng dự đoán địa chỉ tiếp theo và tăng áp lực cache/TLB.

Kích thước working set phải tính cả metadata và cấu trúc phụ, không chỉ payload.

### Cache ứng dụng và page cache của hệ điều hành

Cache ứng dụng có thể lưu kết quả truy vấn, bản ghi đã đọc hoặc đối tượng đã giải mã. Page cache của hệ điều hành lưu các trang file trong RAM để giảm lần đọc thiết bị lưu trữ. Chúng khác với cache CPU.

Nếu benchmark đọc file, lần đọc đầu có thể cần I/O thiết bị còn lần sau có thể lấy dữ liệu từ page cache. Nếu benchmark gọi API có cache ứng dụng, lần đầu có thể truy vấn nguồn dữ liệu còn lần sau trả về kết quả cache. Cần ghi rõ đang đo đường đi nào.

Không nên gọi kết quả “đọc đĩa lạnh” nếu thực tế chỉ tạo tiến trình mới nhưng file vẫn nằm trong page cache.

## 5. Thiết kế thí nghiệm để tách từng yếu tố

### Xây dựng ma trận thử nghiệm

Thay vì trộn mọi yếu tố trong một lần đo, hãy tạo các kịch bản có mục tiêu rõ:

| Kịch bản | Khởi động | Cấp phát trong vùng đo | GC | Trạng thái cache | Câu hỏi |
|---|---|---|---|---|---|
| A. Cold start | Tiến trình mới | Theo đường khởi động thật | Tự nhiên | Ghi rõ trạng thái | Mất bao lâu để sẵn sàng? |
| B. First operation | Tiến trình mới | Theo thao tác đầu | Tự nhiên | Lần truy cập đầu | Độ trễ lần đầu là bao nhiêu? |
| C. Steady-state | Đã khởi động và warm-up | Không tạo dữ liệu kiểm thử mới | Hạn chế phát sinh từ setup | Warm | Chi phí thao tác ổn định là bao nhiêu? |
| D. Allocation-heavy | Đã khởi động | Có cấp phát như workload | Tự nhiên | Ghi nhận nóng/lạnh | Cấp phát và GC ảnh hưởng ra sao? |
| E. Preallocated | Đã khởi động | Dữ liệu được tạo trước | Theo dõi GC | Warm | Chi phí thao tác khi không cấp phát là bao nhiêu? |
| F. Large/random working set | Đã khởi động | Theo thiết kế workload | Tự nhiên hoặc được ghi nhận | Vượt cache mục tiêu, truy cập ngẫu nhiên | Locality ảnh hưởng ra sao? |

Ma trận không bắt buộc phải chạy đủ mọi tổ hợp. Chọn các kịch bản trực tiếp trả lời câu hỏi thiết kế, và giữ các yếu tố còn lại giống nhau khi so sánh hai cấu trúc.

### Quy trình cho một microbenchmark

Một benchmark thao tác đơn giản có thể tổ chức như sau:

~~~
prepare:
    data = create_test_data()
    structure = build_structure(data)
    queries = create_representative_queries()

warm_up:
    repeat until runtime_is_stable:
        run_operations(structure, queries)

measure:
    gc_before = read_gc_counters()
    alloc_before = read_allocation_counter()
    start = monotonic_clock()

    result = run_operations(structure, queries)
    consume(result)

    elapsed = monotonic_clock() - start
    alloc_after = read_allocation_counter()
    gc_after = read_gc_counters()

report:
    elapsed
    elapsed / operation_count
    alloc_after - alloc_before
    gc_after - gc_before
~~~

Các bước tạo dữ liệu, xây dựng cấu trúc và tạo truy vấn nằm ngoài vùng đo nếu mục tiêu là chi phí thao tác trên cấu trúc đã có. Nếu mục tiêu là đo xây dựng cấu trúc, hãy chuyển riêng bước xây dựng vào vùng đo và không trộn với thời gian truy vấn.

Đồng hồ dùng để đo thời lượng nên là đồng hồ đơn điệu (monotonic clock), không bị nhảy khi đồng hồ hệ thống được chỉnh. Với thao tác rất ngắn, đo một thao tác riêng lẻ có thể bị nhiễu bởi overhead của timer; hãy đo một lô đủ lớn rồi chia cho số thao tác, đồng thời giữ kích thước lô giống nhau giữa các phương án.

### Dùng cùng dữ liệu và cùng thao tác

Khi so sánh mảng và danh sách liên kết:

- Dùng cùng tập giá trị và cùng thứ tự logic.
- Thực hiện cùng số lần tìm kiếm hoặc duyệt.
- Dùng cùng phân bố truy vấn, chẳng hạn cùng các chỉ số hoặc khóa.
- Tách riêng thời gian xây dựng khỏi thời gian truy vấn nếu đang so sánh truy vấn.
- Nếu đo xây dựng, dùng cùng nguồn dữ liệu và tính cả cấp phát cho cả hai.
- Không để một phương án dùng cache kết quả hoặc chỉ mục phụ mà phương án kia không có.

Nếu muốn khảo sát truy cập tuần tự và ngẫu nhiên, tạo hai workload riêng. Đừng thay đổi mẫu truy cập giữa các cấu trúc vì khi đó kết quả không còn là so sánh cùng điều kiện.

## 6. Lặp lại, thống kê và kiểm soát nhiễu

Một lần đo không đủ để kết luận. Hiệu năng có thể thay đổi do scheduler, tác vụ nền, tần số CPU, nhiệt độ, trạng thái cache, GC và các tiến trình khác.

### Cách lấy mẫu

- Chạy nhiều lần độc lập; với chương trình có JIT, cân nhắc nhiều tiến trình mới để tránh chỉ đo một trạng thái runtime.
- Xen kẽ hoặc xáo trộn thứ tự các phương án để tránh một cấu trúc luôn được đo khi máy đang mát hoặc cache vừa được làm nóng.
- Giữ cùng số thao tác, dữ liệu và điều kiện giữa các mẫu.
- Ghi lại từng mẫu thay vì chỉ lưu trung bình.
- Dùng median để giảm ảnh hưởng của một số mẫu ngoại lệ; dùng p95/p99 khi độ trễ đuôi quan trọng.
- Báo cáo độ phân tán, chẳng hạn IQR hoặc khoảng tin cậy, cùng với số mẫu.

Trung bình có thể hữu ích cho tổng thông lượng nhưng dễ bị kéo lệch bởi một lần pause GC dài. Median cho biết mẫu điển hình; p99 cho thấy những lần chậm hiếm nhưng có thể ảnh hưởng trải nghiệm.

### Kiểm soát môi trường

Ghi lại ít nhất:

- CPU, số lõi, RAM và thiết bị lưu trữ.
- Hệ điều hành, runtime, phiên bản compiler và các cờ tối ưu.
- Kích thước heap, chính sách GC và cấu hình allocator nếu có.
- Kích thước dữ liệu, phân bố khóa, tỷ lệ đọc/ghi và mẫu truy cập.
- Số luồng, thời gian warm-up và số lần lặp.
- Trạng thái cache được chủ động tạo ra hoặc cách xác định trạng thái đó.

Tránh chạy benchmark đồng thời với build lớn, quét virus, đồng bộ file hoặc các tác vụ tải CPU/đĩa không liên quan. Nếu môi trường CI dùng chung không kiểm soát được, hãy ghi nhận đó là nguồn nhiễu và tránh diễn giải các chênh lệch nhỏ như kết luận chắc chắn.

### Không trừ chi phí một cách máy móc

Có thể đo thời gian của vòng lặp rỗng để ước lượng overhead harness, nhưng không nên luôn lấy thời gian benchmark trừ thời gian vòng lặp rỗng rồi coi phần còn lại là “thời gian thật”. Trình biên dịch có thể tối ưu hai đoạn mã khác nhau; timer, nhánh, tiêu thụ kết quả và cache cũng tương tác.

Hãy giữ overhead nhỏ bằng cách đo lô đủ lớn, dùng cùng harness cho mọi phương án và báo cáo cách đo. Nếu cần hiệu chỉnh, hãy trình bày cả số đo gốc lẫn phương pháp hiệu chỉnh.

## 7. Đọc kết quả và tránh kết luận sai

Giả sử một phép thử duyệt `N` phần tử có kết quả:

| Cấu trúc | Warm-cache | Working set lớn hơn LLC |
|---|---:|---:|
| Mảng | 8 ms | 31 ms |
| Danh sách liên kết | 19 ms | 86 ms |

Các số trên chỉ là ví dụ minh họa. Kết quả có thể gợi ý mảng hưởng lợi từ truy cập liên tiếp và locality tốt hơn. Tuy nhiên, cần xác minh hai phương án dùng cùng số phần tử, cùng thứ tự duyệt, cùng cách chuẩn bị dữ liệu và cùng cách tính cấp phát.

Nếu danh sách liên kết được cấp phát từng nút còn mảng được cấp phát một lần, chênh lệch có thể gồm cả allocator và bố trí bộ nhớ. Đó có thể là chi phí thật của cách triển khai, nhưng không nên quy toàn bộ chênh lệch cho số phép toán của thuật toán.

### Dùng bộ đếm phần cứng khi cần

Profiler hoặc bộ đếm hiệu năng phần cứng có thể giúp quan sát:

- Cache references và cache misses.
- Số chu kỳ CPU và số instruction.
- Branch misses.
- TLB misses.
- Page faults.
- Memory bandwidth.

Các bộ đếm này giúp kiểm tra giả thuyết, ví dụ danh sách liên kết chậm do nhiều cache miss. Nhưng số liệu phụ thuộc CPU, hệ điều hành, công cụ và cách sự kiện được định nghĩa. Hãy dùng chúng cùng với thời gian đo, không xem một bộ đếm đơn lẻ là bằng chứng đầy đủ.

### Phân biệt tương quan và nguyên nhân

Nếu benchmark có GC pause đồng thời với một mẫu chậm, điều đó chưa chứng minh GC là nguyên nhân duy nhất. Có thể heap lớn hơn làm tăng cache miss, hoặc workload trong mẫu đó tạo nhiều đối tượng hơn. Hãy thiết kế một thí nghiệm đối chứng: giữ workload giống nhau, thay đổi chính sách cấp phát hoặc quan sát các bộ đếm GC qua nhiều lần chạy.

Tương tự, working set lớn hơn LLC thường làm tăng truy cập RAM, nhưng không phải mọi chênh lệch đều do cache. Băng thông bộ nhớ, TLB, prefetch và bố trí dữ liệu cũng có thể góp phần.

## 8. Những sai lầm thường gặp

**Đo từ lúc khởi chạy rồi kết luận về thuật toán.** Thời gian nạp runtime hoặc JIT có thể lấn át thao tác. Hãy báo cáo startup riêng với steady-state.

**Warm-up một benchmark cần đo cold start.** Warm-up loại bỏ chính chi phí cần quan sát. Hãy chọn quy trình theo mục tiêu đo.

**Tạo dữ liệu trong một phương án nhưng tái sử dụng dữ liệu ở phương án kia.** Đây là so sánh không công bằng. Tách setup hoặc tính setup cho cả hai.

**Tắt GC rồi suy ra hiệu năng ứng dụng thật.** Kết quả chỉ mô tả một môi trường đã thay đổi. Hãy có phép đo workload với GC tự nhiên nếu ứng dụng dùng GC.

**Ép GC trước mọi mẫu.** Điều này có thể tạo trạng thái heap và cache không đại diện, đồng thời thêm overhead.

**Khởi động lại tiến trình rồi gọi đó là cold cache.** Page cache của hệ điều hành và cache phần cứng không nhất thiết bị xóa khi tiến trình kết thúc.

**Chỉ đo một lần hoặc chỉ báo cáo trung bình.** Một lần pause hoặc tác vụ nền có thể làm sai kết luận. Hãy lặp lại và báo cáo phân bố.

**Không tiêu thụ kết quả.** Trình biên dịch có thể loại bỏ công việc không tạo ra hiệu ứng quan sát được.

**Dùng dữ liệu quá nhỏ.** Dữ liệu có thể vừa trong cache và không đại diện cho quy mô sản xuất. Hãy thử nhiều kích thước working set.

**Đưa profiler quá nặng vào phép đo.** Công cụ có thể làm thay đổi chính hành vi đang quan sát. Hãy tách profiling chẩn đoán khỏi phép đo thời gian cuối cùng.

## Quy trình thực hành

Khi đánh giá một cấu trúc dữ liệu, hãy thực hiện theo thứ tự:

1. **Nêu câu hỏi đo:** cần biết cold start, first operation, steady-state, chi phí cấp phát hay hiệu quả cache?
2. **Định nghĩa mốc thời gian:** bắt đầu và kết thúc ở đâu; dùng đồng hồ đơn điệu nào?
3. **Chuẩn hóa dữ liệu:** cùng số phần tử, cùng phân bố và cùng thao tác.
4. **Tách setup:** đặt khởi tạo và xây dựng cấu trúc ngoài vùng đo khi không phải đối tượng nghiên cứu.
5. **Thiết kế biến thể cấp phát:** một kịch bản preallocated và một kịch bản có cấp phát theo workload.
6. **Ghi nhận GC:** giữ cấu hình runtime nhất quán và thu thập pause, allocation rate cùng heap usage.
7. **Thiết kế working set:** thử dữ liệu vừa cache và dữ liệu lớn hơn cache mục tiêu; tách truy cập tuần tự và ngẫu nhiên.
8. **Warm-up đúng mục tiêu:** chỉ warm-up khi cần steady-state, không warm-up phép đo cold start.
9. **Lặp lại và xáo trộn:** lấy nhiều mẫu trong điều kiện tương đương.
10. **Báo cáo đủ bối cảnh:** thời gian, phân vị, độ phân tán, byte cấp phát, GC, cache và môi trường.

## Kết luận

Thời gian benchmark không chỉ phản ánh thuật toán. Khởi động có thể chi phối lần chạy đầu; cấp phát làm tăng chi phí bộ nhớ và áp lực GC; GC ảnh hưởng thông lượng lẫn độ trễ đuôi; cache và locality quyết định dữ liệu được lấy từ tầng bộ nhớ nào.

Muốn so sánh cấu trúc dữ liệu công bằng, hãy xác định rõ mục tiêu, giữ workload tương đương và tách từng nguồn chi phí bằng các kịch bản có kiểm soát. Báo cáo cả thời gian thao tác, chi phí bộ nhớ và điều kiện cache sẽ giúp giải thích vì sao một cấu trúc nhanh hơn, đồng thời cho biết kết luận có áp dụng được vào workload thực tế hay không.
