# Nạp trước dữ liệu và ảnh hưởng của mẫu truy cập tuần tự, ngẫu nhiên

CPU có thể thực hiện phép tính nhanh hơn rất nhiều so với thời gian cần để lấy dữ liệu từ RAM. Để giảm khoảng chờ, hệ thống dùng nhiều tầng bộ nhớ đệm và cố gắng đưa dữ liệu đến gần CPU trước khi lệnh cần dùng đến. Một kỹ thuật quan trọng là **nạp trước dữ liệu (prefetching)**: dự đoán dữ liệu sắp được truy cập rồi đưa dữ liệu đó vào cache hoặc bộ đệm phù hợp.

Hiệu quả của prefetching phụ thuộc mạnh vào **mẫu truy cập bộ nhớ (memory access pattern)**. Khi chương trình đọc các phần tử liên tiếp, phần cứng thường dễ nhận ra hướng truy cập và nạp các cache line tiếp theo. Khi chương trình nhảy đến những vị trí khó dự đoán, dữ liệu có thể đến muộn, cache miss tăng và CPU phải chờ. Truy cập ngẫu nhiên không phải lúc nào cũng chậm, nhưng thường khó tận dụng prefetcher tuần tự và có thể làm giảm locality.

Bài học này giải thích cache line, locality, hardware/software prefetch, read-ahead ở tầng lưu trữ, rồi so sánh truy cập tuần tự, theo stride, ngẫu nhiên và pointer chasing. Qua ví dụ mảng, danh sách liên kết và benchmark, người học sẽ thấy cách bố trí dữ liệu và thứ tự duyệt ảnh hưởng đến latency, throughput, cache miss, TLB miss và băng thông bộ nhớ.

## 1. Vì sao CPU cần nạp trước dữ liệu?

Một lệnh cộng hai số nguyên có thể hoàn tất rất nhanh nếu các toán hạng đã nằm trong thanh ghi hoặc cache gần lõi. Nhưng nếu dữ liệu cần đọc chưa có trong cache và phải lấy từ DRAM, CPU có thể phải chờ nhiều chu kỳ hoặc thực hiện công việc khác trong lúc yêu cầu bộ nhớ đang được xử lý.

Hệ thống bộ nhớ thường có nhiều tầng:

    CPU registers
         |
         v
    L1 cache
         |
         v
    L2 cache
         |
         v
    Last-level cache (thường là L3)
         |
         v
    DRAM
         |
         v
    Storage (SSD/HDD)

Đây là sơ đồ khái quát. Cấu trúc cache, số tầng, cache dùng chung hay riêng và cách kết nối phụ thuộc vi kiến trúc CPU. Storage không phải một tầng cache CPU thông thường; dữ liệu từ tệp còn đi qua filesystem, page cache và I/O stack.

Nếu CPU yêu cầu một địa chỉ mà cache chưa chứa, đó là **cache miss** ở tầng đang xét. Dữ liệu được lấy từ tầng thấp hơn, có thể đồng thời đưa vào các cache cấp trên. Nếu chương trình có thể dự đoán địa chỉ sẽ dùng tiếp theo, hệ thống có cơ hội bắt đầu tải sớm để khi lệnh cần dữ liệu, nó đã ở gần CPU hơn.

### 1.1. Latency và bandwidth

Hai khái niệm cần phân biệt:

- **Latency (độ trễ):** thời gian từ khi yêu cầu dữ liệu được phát ra đến khi dữ liệu cần thiết có thể được sử dụng.
- **Bandwidth (băng thông):** lượng dữ liệu có thể được truyền trong một đơn vị thời gian.

Một truy cập phụ thuộc vào kết quả của truy cập trước thường bị giới hạn bởi latency. Một vòng lặp đọc nhiều cache line độc lập có thể khai thác bandwidth, vì nhiều yêu cầu bộ nhớ có thể được thực hiện đồng thời.

Prefetching chủ yếu giúp che giấu latency bằng cách phát yêu cầu sớm. Nó không làm DRAM có latency vật lý bằng cache, cũng không tạo ra băng thông vô hạn. Nếu prefetch quá nhiều, nó có thể chiếm bandwidth và cache của những dữ liệu hữu ích khác.

### 1.2. Cache line

CPU cache thường trao đổi dữ liệu theo đơn vị **cache line**, không phải từng byte độc lập. Kích thước cache line phổ biến trên nhiều CPU hiện đại là 64 byte, nhưng phần mềm không nên giả định mọi kiến trúc đều dùng đúng kích thước đó nếu chưa kiểm tra nền tảng.

Nếu một chương trình đọc một phần tử trong cache line, các byte lân cận cũng có thể được đưa vào cache. Vì vậy, khi duyệt một mảng liên tiếp, nhiều phần tử tiếp theo có thể đã nằm trong cùng cache line.

Ví dụ với mảng số nguyên 32-bit và cache line 64 byte, một cache line có thể chứa 16 phần tử liên tiếp. Sau khi nạp line chứa phần tử đầu tiên, việc đọc những phần tử lân cận có thể không cần yêu cầu DRAM mới.

## 2. Locality: cơ sở để dự đoán dữ liệu

Prefetching tận dụng tính đều đặn của chương trình. Hai dạng locality kinh điển:

- **Temporal locality (tính cục bộ theo thời gian):** dữ liệu vừa được truy cập có khả năng được truy cập lại trong thời gian gần.
- **Spatial locality (tính cục bộ theo không gian):** dữ liệu ở gần địa chỉ vừa truy cập có khả năng được truy cập tiếp.

Ví dụ temporal locality: biến tổng trong vòng lặp được đọc và ghi lặp lại. Ví dụ spatial locality: duyệt các phần tử liên tiếp của một mảng.

Cache có thể tận dụng cả hai dạng locality. Hardware prefetcher thường đặc biệt hữu ích khi mẫu truy cập có tính tuần tự hoặc stride ổn định, vì nó có thể dự đoán địa chỉ cache line kế tiếp.

### 2.1. Locality không phải quy luật tuyệt đối

Không phải mọi dữ liệu gần nhau đều được sử dụng, và không phải dữ liệu đã dùng sẽ được dùng lại. Một chương trình quét một mảng rất lớn đúng một lần có spatial locality tốt nhưng temporal locality thấp. Một chương trình liên tục truy cập một bảng tra nhỏ có temporal locality cao.

Thiết kế hiệu năng cần xem:

- Dữ liệu được truy cập lại bao lâu sau lần trước?
- Những địa chỉ nào thường được truy cập gần nhau?
- Working set có vừa cache hay không?
- Mẫu truy cập có thể dự đoán được không?
- Các worker có chia sẻ cache line hoặc tranh chấp cache không?

## 3. Hardware prefetching

**Hardware prefetcher** là logic trong bộ xử lý theo dõi các yêu cầu bộ nhớ và dự đoán những cache line có thể cần trong tương lai. Khi nhận ra một mẫu phù hợp, nó phát yêu cầu nạp dữ liệu trước khi lệnh tải thông thường yêu cầu.

Ví dụ, chương trình đọc lần lượt:

    A[0], A[1], A[2], A[3], A[4], ...

Nếu phần cứng nhận ra chuỗi địa chỉ tăng đều, nó có thể nạp các cache line kế tiếp trước khi vòng lặp chạm đến chúng.

### 3.1. Stream prefetcher

Stream prefetcher theo dõi luồng truy cập liên tiếp hoặc gần liên tiếp. Khi phát hiện chương trình đang đi theo một hướng, nó có thể yêu cầu các line ở phía trước.

Ví dụ:

~~~c
for (size_t i = 0; i < n; ++i) {
    sum += values[i];
}
~~~

Các địa chỉ được đọc tăng đều theo kích thước phần tử. Đây là mẫu phù hợp để hardware prefetcher phát hiện.

### 3.2. Stride prefetcher

Một số prefetcher nhận ra mẫu có khoảng cách cố định (stride), ví dụ cứ mỗi 64 byte hoặc một số cache line lại truy cập một địa chỉ mới.

Ví dụ:

~~~c
for (size_t i = 0; i < n; i += 16) {
    sum += values[i];
}
~~~

Nếu sizeof(values[0]) là 4 byte, stride theo byte là 64 byte. Mẫu này có thể được nhận diện nếu phù hợp với khả năng của bộ xử lý.

### 3.3. Giới hạn của hardware prefetcher

Hardware prefetcher không biết ý nghĩa dữ liệu của ứng dụng. Nó chỉ suy luận từ mẫu địa chỉ và trạng thái vi kiến trúc. Vì vậy:

- Mẫu ngẫu nhiên có thể khó dự đoán.
- Pointer chasing có thể không cho biết địa chỉ tiếp theo trước khi lần đọc hiện tại hoàn tất.
- Nhiều stream cùng lúc có thể vượt khả năng theo dõi.
- Stride quá lớn hoặc mẫu thay đổi liên tục có thể không được nhận diện.
- Prefetch sai có thể chiếm cache line và băng thông.
- Prefetcher có thể bị giới hạn hoặc điều chỉnh khác nhau giữa các CPU.

Không có một quy tắc phần mềm đảm bảo hardware prefetcher luôn hoạt động theo cùng cách trên mọi CPU. Khi cần tối ưu, phải đo trên phần cứng đích.

## 4. Software prefetching

**Software prefetch** là khi mã chương trình chủ động gợi ý cho CPU rằng một địa chỉ có thể sẽ được dùng trong tương lai. Trên một số compiler, có thể dùng intrinsic hoặc builtin như __builtin_prefetch để phát ra chỉ thị prefetch phù hợp với kiến trúc.

Ví dụ GCC/Clang trên nền tảng hỗ trợ:

~~~c
for (size_t i = 0; i < n; ++i) {
    if (i + 16 < n) {
        __builtin_prefetch(&values[i + 16], 0, 1);
    }
    sum += values[i];
}
~~~

Lời gọi trên là gợi ý nạp trước địa chỉ tương lai. Tham số thứ hai bằng 0 biểu thị ý định đọc; tham số locality là gợi ý về khả năng tái sử dụng. Cách ánh xạ chính xác phụ thuộc compiler và kiến trúc. Chỉ thị prefetch thường không phải thao tác đồng bộ chờ dữ liệu hoàn tất.

### 4.1. Prefetch distance

**Prefetch distance** là khoảng cách giữa vị trí hiện tại và vị trí được yêu cầu nạp trước. Nếu khoảng cách quá ngắn, dữ liệu có thể chưa kịp đến trước khi được sử dụng. Nếu quá xa, dữ liệu có thể bị đẩy khỏi cache trước khi dùng hoặc chiếm cache quá sớm.

Không có một khoảng cách tối ưu chung. Nó phụ thuộc:

- Latency bộ nhớ.
- Số lệnh và lượng công việc giữa prefetch và lần sử dụng.
- Khả năng phát nhiều yêu cầu bộ nhớ đồng thời.
- Cache capacity và cache replacement.
- Mức độ tranh chấp giữa các luồng.

### 4.2. Khi nào software prefetch hữu ích?

Software prefetch có thể giúp khi:

- Mẫu địa chỉ có thể dự đoán nhưng phần cứng không nhận ra đủ tốt.
- Dữ liệu được truy cập qua cấu trúc phức tạp nhưng ứng dụng biết trước địa chỉ.
- Có đủ công việc độc lập để che giấu thời gian chờ.
- Đo đạc cho thấy memory latency là bottleneck.

Nó có thể làm chương trình chậm hơn nếu prefetch thừa, sai địa chỉ, quá gần, quá xa hoặc làm tăng áp lực cache/bandwidth. Nên bắt đầu từ mã đơn giản để hardware prefetcher làm việc, sau đó chỉ thêm software prefetch khi benchmark chứng minh có lợi.

## 5. Prefetch ở tầng lưu trữ và read-ahead

Từ prefetching cũng được dùng ở các tầng ngoài CPU cache. Cần phân biệt:

- **CPU hardware prefetch:** nạp cache line từ tầng cache/DRAM theo mẫu địa chỉ bộ nhớ.
- **Software prefetch:** chương trình đưa gợi ý nạp trước đến CPU hoặc runtime.
- **Storage read-ahead:** hệ điều hành, filesystem hoặc thiết bị đọc trước các block/tệp kế tiếp khi dự đoán ứng dụng sẽ tiếp tục đọc tuần tự.
- **Application-level prefetch:** ứng dụng yêu cầu tải dữ liệu từ mạng, database hoặc storage trước khi người dùng hoặc thuật toán cần đến.

Ví dụ, khi đọc một tệp lớn tuần tự, kernel có thể tăng lượng dữ liệu đọc trước vào page cache. Khi ứng dụng đọc một trang web có ảnh kế tiếp, trình duyệt có thể tải tài nguyên trước. Đây là prefetch ở tầng khác, có latency, kích thước đơn vị và chính sách riêng.

### 5.1. Read-ahead và truy cập tệp

Với I/O tệp, truy cập tuần tự thường giúp hệ điều hành dự đoán các block tiếp theo. Read-ahead có thể:

- Gửi yêu cầu đọc nhiều block liên tiếp.
- Giữ dữ liệu trong page cache trước khi ứng dụng gọi read tiếp.
- Gom I/O để giảm chi phí yêu cầu nhỏ lẻ.
- Tận dụng khả năng đọc tuần tự của thiết bị lưu trữ.

Truy cập ngẫu nhiên vào tệp lớn có thể làm read-ahead kém hiệu quả vì block kế tiếp khó dự đoán. Một số hệ điều hành và filesystem có API hoặc hint để ứng dụng mô tả mẫu truy cập, nhưng hiệu quả phụ thuộc thiết bị và workload.

### 5.2. Prefetch không đồng nghĩa cache

Cache giữ bản sao dữ liệu để tái sử dụng. Prefetch là hành động đưa dữ liệu vào một tầng lưu trữ trước khi có yêu cầu demand load. Dữ liệu được prefetch thường đi vào cache hoặc buffer, nhưng hai khái niệm mô tả hai chức năng khác nhau.

Prefetch không bảo đảm dữ liệu sẽ còn trong cache khi cần. Một cache line khác có thể thay thế nó trước đó.

## 6. Truy cập tuần tự (sequential access)

Truy cập tuần tự là mẫu chương trình đọc hoặc ghi các địa chỉ gần nhau theo một thứ tự đều đặn, thường là tăng dần qua mảng hoặc vùng nhớ.

Ví dụ:

~~~c
for (size_t i = 0; i < n; ++i) {
    output[i] = input[i] * 2;
}
~~~

Đặc điểm:

- Địa chỉ kế tiếp dễ dự đoán.
- Mỗi cache line thường được sử dụng nhiều byte.
- Hardware prefetcher có cơ hội nạp các line kế tiếp.
- TLB và page table có thể được tái sử dụng tốt khi truy cập các trang liên tiếp.
- Bộ nhớ có thể truyền dữ liệu theo luồng với băng thông cao.

Đây là lý do vòng lặp duyệt mảng liên tiếp thường có hiệu năng tốt và dễ tối ưu bằng vectorization.

### 6.1. Duyệt row-major và column-major

Ngôn ngữ và thư viện có quy tắc bố trí mảng đa chiều khác nhau. Trong C, mảng hai chiều được lưu theo row-major: các phần tử cùng hàng nằm liên tiếp.

Ví dụ:

~~~c
int matrix[ROWS][COLS];

for (size_t row = 0; row < ROWS; ++row) {
    for (size_t col = 0; col < COLS; ++col) {
        sum += matrix[row][col];
    }
}
~~~

Vòng lặp trong thay đổi col, nên truy cập liên tiếp trong bộ nhớ. Nếu đổi thứ tự:

~~~c
for (size_t col = 0; col < COLS; ++col) {
    for (size_t row = 0; row < ROWS; ++row) {
        sum += matrix[row][col];
    }
}
~~~

Địa chỉ giữa hai lần đọc liên tiếp cách nhau khoảng COLS * sizeof(int) byte. Khi COLS lớn, mỗi lần đọc có thể chạm một cache line hoặc trang khác, làm giảm hiệu quả locality và prefetch.

Trong ngôn ngữ hoặc thư viện dùng column-major, ví dụ một số cách bố trí ma trận trong Fortran hoặc BLAS, thứ tự vòng lặp phù hợp có thể đảo ngược. Luôn cần biết layout thực tế của dữ liệu.

### 6.2. Streaming và giới hạn băng thông

Khi chương trình đọc một mảng lớn một lần rồi bỏ, dữ liệu có thể không được tái sử dụng nhiều. Hardware prefetch giúp đưa line tiếp theo đến đúng lúc, nhưng tổng tốc độ vẫn bị giới hạn bởi băng thông bộ nhớ.

Một vòng lặp đơn giản có thể trở thành memory-bound: CPU có khả năng tính toán còn dư nhưng chờ dữ liệu hoặc băng thông DRAM. Tối ưu thêm phép toán số học không nhất thiết cải thiện tốc độ; cần giảm lượng dữ liệu phải truyền hoặc tăng mức tái sử dụng trong cache.

## 7. Truy cập theo stride

Truy cập theo stride là truy cập các địa chỉ cách nhau một khoảng cố định. Stride có thể được đo bằng phần tử hoặc byte.

Ví dụ với mảng int 32-bit:

| Bước lặp | Chỉ số | Khoảng cách byte |
|---|---|---:|
| 1 | i += 1 | 4 |
| 2 | i += 2 | 8 |
| 4 | i += 4 | 16 |
| 16 | i += 16 | 64 |
| 1024 | i += 1024 | 4096 |

Stride nhỏ có thể vẫn sử dụng tốt các cache line. Stride bằng kích thước cache line có thể chỉ dùng một phần nhỏ dữ liệu mỗi line. Stride lớn hơn có thể chạm nhiều trang bộ nhớ và gây áp lực lên TLB.

### 7.1. Cache-line utilization

Giả sử cache line có 64 byte và phần tử là int 4 byte:

- Stride 1: mỗi line có thể cung cấp 16 phần tử được dùng.
- Stride 16: mỗi line chỉ cung cấp một phần tử được dùng tại thời điểm duyệt đó.

Nếu chương trình chỉ lấy một phần tử trên mỗi line, phần còn lại của line có thể không được dùng trước khi bị thay thế. Đây là lãng phí băng thông cache line.

### 7.2. Stride lớn và TLB

TLB (Translation Lookaside Buffer) cache các ánh xạ từ địa chỉ ảo sang địa chỉ vật lý. Nếu mỗi lần truy cập đi đến một trang khác, TLB có thể không giữ đủ ánh xạ và gây TLB miss. Khi đó CPU cần thực hiện page-table walk hoặc chờ cơ chế dịch địa chỉ tương ứng.

Ví dụ stride 4096 byte trên trang 4 KiB có thể khiến mỗi lần truy cập chạm một trang mới, tùy căn chỉnh và kích thước trang. Nếu working set trải trên rất nhiều trang, TLB miss có thể trở thành chi phí đáng kể.

Huge pages có thể giảm số lượng mục TLB cần thiết cho một vùng nhớ lớn, nhưng không phải giải pháp tự động: chúng có yêu cầu cấp phát, phân mảnh, quản trị bộ nhớ và có thể thay đổi trade-off. Cần đo trước khi dùng.

## 8. Truy cập ngẫu nhiên (random access)

Truy cập ngẫu nhiên là mẫu trong đó địa chỉ tiếp theo không dễ suy ra từ địa chỉ hiện tại hoặc thứ tự lặp. Ví dụ:

~~~c
for (size_t i = 0; i < n; ++i) {
    sum += values[random_index[i]];
}
~~~

Nếu random_index chứa một hoán vị hoặc các chỉ số phân tán rộng, mỗi lần đọc có thể chạm cache line khác nhau. Hardware prefetcher tuần tự khó dự đoán line tiếp theo chỉ từ địa chỉ vừa đọc.

Tuy nhiên, cần phân biệt hai trường hợp:

- **Random independent loads:** chương trình đã có sẵn nhiều địa chỉ ngẫu nhiên độc lập và có thể phát nhiều yêu cầu tải cùng lúc.
- **Dependent pointer chasing:** địa chỉ tiếp theo chỉ được biết sau khi dữ liệu hiện tại được đọc.

Hai trường hợp có thể cùng phân tán dữ liệu nhưng khả năng khai thác memory-level parallelism khác nhau rất lớn.

### 8.1. Random access không luôn đồng nghĩa cache miss

Nếu tập chỉ số ngẫu nhiên nhỏ và vừa cache, dữ liệu có thể được tái sử dụng và phần lớn truy cập vẫn là cache hit. Nếu tập dữ liệu lớn hơn cache nhiều lần và truy cập phân tán, cache miss có thể tăng.

Hiệu năng còn phụ thuộc:

- Kích thước working set.
- Phân phối xác suất của chỉ số.
- Mức độ lặp lại địa chỉ.
- Số yêu cầu bộ nhớ độc lập.
- TLB reach và kích thước trang.
- NUMA node chứa dữ liệu.
- Mức độ tranh chấp cache giữa các lõi.

### 8.2. Random independent loads và memory-level parallelism

CPU hiện đại có thể duy trì nhiều yêu cầu bộ nhớ đang chờ. Khả năng có nhiều cache miss độc lập đang được xử lý gọi là **memory-level parallelism (MLP)**.

Nếu chương trình biết trước nhiều địa chỉ độc lập, CPU có thể phát nhiều load và chờ chúng cùng lúc. Điều này giúp che giấu latency dù các địa chỉ là ngẫu nhiên.

Nếu mỗi load phụ thuộc vào kết quả load trước, CPU khó phát yêu cầu tiếp theo trước khi có địa chỉ mới. Khi đó, độ trễ của từng lần truy cập có thể nối tiếp và trở thành nút thắt.

## 9. Pointer chasing

Pointer chasing là kiểu truy cập trong đó địa chỉ của phần tử tiếp theo được lấy từ nội dung phần tử hiện tại. Danh sách liên kết là ví dụ điển hình:

~~~c
struct Node {
    int value;
    struct Node *next;
};

long sum_list(const struct Node *node) {
    long sum = 0;
    while (node != NULL) {
        sum += node->value;
        node = node->next;
    }
    return sum;
}
~~~

CPU phải đọc node hiện tại để biết con trỏ next, rồi mới có địa chỉ node kế tiếp. Nếu các node nằm rải rác trong heap, mỗi lần có thể cần một cache miss phụ thuộc lần trước.

### 9.1. Vì sao pointer chasing khó prefetch?

Với mảng, địa chỉ phần tử kế tiếp được tính từ base address và chỉ số. CPU có thể biết trước nhiều địa chỉ. Với danh sách liên kết, địa chỉ kế tiếp nằm trong dữ liệu chưa đọc xong.

Chuỗi phụ thuộc:

    Đọc node A
         |
         v
    Lấy con trỏ đến B
         |
         v
    Đọc node B
         |
         v
    Lấy con trỏ đến C
         |
         v
    Đọc node C

Mỗi bước phụ thuộc kết quả bước trước. Đây là lý do một danh sách liên kết lớn, phân tán có thể chậm hơn mảng dù số phép toán số học giống nhau.

### 9.2. Cải thiện pointer chasing

Một số hướng:

- Lưu node trong một vùng liên tục hoặc arena allocator để tăng locality.
- Dùng chỉ số thay con trỏ nếu dữ liệu có thể biểu diễn bằng mảng.
- Nhóm nhiều node có liên quan vào cùng một block.
- Dùng cấu trúc cây hoặc bảng tra có bố trí cache-aware.
- Nếu biết trước nhiều nhánh cần đọc, phát nhiều prefetch độc lập; nhưng không thể loại bỏ hoàn toàn phụ thuộc dữ liệu của một chuỗi pointer chase đơn.

## 10. So sánh mảng, danh sách liên kết và cấu trúc dữ liệu

| Cấu trúc | Bố trí dữ liệu | Mẫu truy cập thường gặp | Đặc điểm cache |
|---|---|---|---|
| Mảng liên tục | Phần tử liền kề | Tuần tự hoặc stride | Spatial locality tốt |
| Vector động | Vùng liên tục, có capacity | Tuần tự | Thường tốt khi duyệt |
| Danh sách liên kết | Node có thể rải rác | Pointer chasing | Khó prefetch, nhiều cache miss |
| Cây nhị phân pointer-based | Node phân tán | Nhánh phụ thuộc key | Địa chỉ node kế tiếp phụ thuộc kết quả |
| Hash table | Bucket và entry | Tra cứu theo hash | Có thể ngẫu nhiên; phụ thuộc load factor và layout |
| B-tree/B+ tree | Node nhiều key, thường theo page/block | Tìm kiếm theo node | Có thể tăng locality so với cây nhị phân pointer-based |

Không có cấu trúc dữ liệu tối ưu cho mọi thao tác. Danh sách liên kết có thể thuận tiện khi chèn/xóa node đã có vị trí; mảng tốt cho duyệt tuần tự và truy cập theo chỉ số. Cần xét cả độ phức tạp thuật toán và chi phí bộ nhớ thực tế.

## 11. AoS và SoA: bố trí dữ liệu ảnh hưởng mẫu truy cập

Hai cách bố trí phổ biến trong xử lý dữ liệu:

- **Array of Structures (AoS):** mảng các cấu trúc, mỗi phần tử chứa nhiều trường.
- **Structure of Arrays (SoA):** mỗi trường có một mảng riêng.

Ví dụ AoS:

~~~c
struct Particle {
    float x, y, z;
    float vx, vy, vz;
};

struct Particle particles[N];
~~~

Ví dụ SoA:

~~~c
struct Particles {
    float x[N], y[N], z[N];
    float vx[N], vy[N], vz[N];
};
~~~

Nếu một vòng lặp chỉ xử lý tọa độ x, SoA cho phép đọc một mảng x liên tục, không phải tải các trường y, z và vận tốc không cần dùng. Điều này có thể cải thiện cache utilization và vectorization.

Nếu mỗi thao tác luôn cần tất cả trường của một particle, AoS có thể phù hợp vì các trường của một phần tử nằm gần nhau. Lựa chọn phụ thuộc mẫu truy cập và cách thuật toán dùng dữ liệu.

## 12. Vectorization và prefetch

Vectorization cho phép một lệnh xử lý nhiều phần tử dữ liệu cùng lúc bằng SIMD. Truy cập liên tục và căn chỉnh phù hợp có thể giúp compiler tạo load/store vector hiệu quả.

Ví dụ:

~~~c
for (size_t i = 0; i < n; ++i) {
    out[i] = a[i] + b[i];
}
~~~

Vòng lặp này có hai luồng đọc tuần tự và một luồng ghi tuần tự. Compiler có thể vectorize nếu không có phụ thuộc hoặc aliasing cản trở. Hardware prefetcher cũng có thể nhận ra các stream tuần tự.

Nếu dữ liệu truy cập ngẫu nhiên, vector gather/scatter có thể được dùng trên một số kiến trúc, nhưng thường phức tạp hơn load/store liên tục và có thể bị giới hạn bởi cache miss hoặc TLB.

## 13. Memory bandwidth, latency và Roofline intuition

Một chương trình có thể bị giới hạn bởi:

- Năng lực tính toán của CPU.
- Băng thông bộ nhớ.
- Latency của các lần truy cập phụ thuộc.
- TLB và page walk.
- Đồng bộ hoặc tranh chấp tài nguyên.

Một vòng lặp cộng hai mảng rồi ghi kết quả có ít phép toán trên mỗi byte dữ liệu. Nó thường dễ bị giới hạn bởi băng thông bộ nhớ. Một phép tính phức tạp trên dữ liệu đã nằm trong cache có thể bị giới hạn bởi năng lực tính toán.

**Arithmetic intensity** là số phép toán tính toán trên mỗi byte dữ liệu được chuyển. Roofline model dùng arithmetic intensity cùng peak compute và memory bandwidth để hình dung giới hạn hiệu năng. Đây là mô hình phân tích; hiệu năng thực tế còn phụ thuộc cache, latency, vectorization, NUMA và các giới hạn khác.

Prefetching có thể giúp vòng lặp tuần tự tiến gần giới hạn băng thông nếu trước đó bị stall do latency. Khi đã đạt băng thông tối đa, thêm prefetch thường không cải thiện throughput và có thể làm tăng cạnh tranh tài nguyên.

## 14. TLB, page size và mẫu truy cập

CPU dùng địa chỉ ảo trong chương trình. MMU dịch địa chỉ ảo sang địa chỉ vật lý thông qua page table; TLB cache các kết quả dịch thường dùng để tránh phải tra bảng trang nhiều lần.

Một chương trình có thể có cache locality ở mức byte nhưng vẫn có TLB locality kém nếu truy cập phân tán qua nhiều trang. Ví dụ, truy cập một phần tử ở mỗi trang 4 KiB có thể tạo nhiều lần dịch địa chỉ khác nhau.

### 14.1. TLB reach

**TLB reach** là lượng bộ nhớ có thể được ánh xạ bởi các mục TLB đang có hiệu lực. Một cách ước lượng đơn giản:

\[
\text{TLB reach} \approx
\text{số mục TLB} \times \text{kích thước trang}
\]

Đây chỉ là mô hình gần đúng vì CPU có nhiều TLB cho các cấp trang, loại truy cập và mức cache khác nhau.

Nếu working set vượt TLB reach và mẫu truy cập phân tán, TLB miss có thể tăng. Page-table walk làm tăng latency truy cập bộ nhớ.

### 14.2. Huge pages

Huge pages tăng kích thước trang để một mục TLB bao phủ vùng nhớ lớn hơn. Điều này có thể hữu ích với workload truy cập vùng nhớ lớn và tương đối ổn định.

Trade-off:

- Giảm áp lực TLB và số lần page-table walk.
- Có thể tăng lãng phí bộ nhớ nếu chỉ dùng một phần trang lớn.
- Cấp phát và quản lý có thể khó hơn, đặc biệt khi bộ nhớ bị phân mảnh.
- Có thể thay đổi hành vi NUMA, copy-on-write và hệ thống quản lý bộ nhớ.

Không nên bật huge pages chỉ vì thấy TLB miss. Cần đo và kiểm tra yêu cầu của ứng dụng, hệ điều hành và môi trường triển khai.

## 15. NUMA và vị trí dữ liệu

Trên hệ thống nhiều socket hoặc NUMA node, RAM được chia thành các vùng gần những CPU khác nhau. CPU truy cập RAM local thường có độ trễ thấp hơn và băng thông cao hơn so với RAM remote.

Một luồng có thể chạy trên CPU node 0 nhưng truy cập vùng nhớ được cấp phát trên node 1. Đây là **remote memory access**.

Prefetch không loại bỏ khác biệt local/remote. Nó có thể bắt đầu yêu cầu sớm hơn, nhưng dữ liệu vẫn phải đi qua kết nối giữa các node và chịu giới hạn băng thông tương ứng.

### 15.1. First-touch policy

Trên nhiều hệ thống Linux NUMA, chính sách first-touch thường đặt trang vật lý gần node của CPU thực hiện lần ghi đầu tiên vào trang đó, tùy cấu hình và memory policy.

Nếu một luồng khởi tạo toàn bộ mảng lớn rồi nhiều luồng khác xử lý trên các node khác nhau, dữ liệu có thể tập trung ở node của luồng khởi tạo. Chia việc khởi tạo theo cùng partition với công việc xử lý có thể cải thiện locality.

### 15.2. Affinity và phân phối công việc

CPU affinity giới hạn hoặc gợi ý nơi luồng được phép chạy. Giữ worker gần dữ liệu có thể giảm truy cập remote, nhưng affinity quá cứng làm giảm khả năng scheduler cân bằng tải khi một node bận.

Thiết kế NUMA-aware có thể:

- Chia dữ liệu thành partition theo node.
- Khởi tạo dữ liệu trên node sẽ xử lý nó.
- Giữ worker gần partition trong thời gian hợp lý.
- Trao đổi dữ liệu giữa node qua batch thay vì nhiều truy cập nhỏ.
- Đo local/remote memory traffic trước và sau tối ưu.

## 16. False sharing và cạnh tranh cache line

Khi nhiều luồng ghi các biến khác nhau nằm trên cùng cache line, cơ chế coherence phải chuyển quyền sở hữu line giữa các lõi. Hiện tượng này gọi là **false sharing**.

Ví dụ:

~~~c
struct Counters {
    long count_a;
    long count_b;
};

struct Counters counters;
~~~

Nếu worker A cập nhật count_a liên tục và worker B cập nhật count_b, hai biến có thể nằm trên cùng cache line. Dù chúng là hai biến riêng biệt, cache line vẫn phải được đồng bộ giữa các lõi.

Một cách giảm false sharing là padding hoặc tách counter theo vùng cache line, nhưng kích thước line phụ thuộc kiến trúc. Cần dùng profiler hoặc benchmark để xác nhận vấn đề trước khi thay đổi layout.

False sharing khác với data race:

- Data race là lỗi đồng bộ và có thể làm chương trình không đúng.
- False sharing là vấn đề hiệu năng do nhiều lõi tranh chấp cùng cache line.

## 17. Khi prefetch có thể gây hại

Prefetching không phải lúc nào cũng có lợi. Một số tình huống:

### 17.1. Cache pollution

Nếu prefetch những line không được sử dụng, chúng có thể chiếm chỗ của dữ liệu hữu ích. Khi đó, các line nóng bị đẩy khỏi cache và chương trình phát sinh thêm demand miss.

### 17.2. Bandwidth contention

Yêu cầu prefetch vẫn tiêu thụ tài nguyên bộ nhớ. Nhiều luồng prefetch quá mạnh có thể tranh băng thông với demand load, thiết bị khác hoặc tiến trình khác.

### 17.3. Prefetch quá sớm hoặc quá muộn

- Quá muộn: dữ liệu chưa đến khi lệnh cần dùng.
- Quá sớm: dữ liệu có thể bị thay thế trước khi sử dụng.
- Quá nhiều: tạo áp lực lên miss-status holding registers, queue và cache.

### 17.4. Mẫu truy cập đã được phần cứng xử lý tốt

Nếu hardware prefetcher đã phát hiện luồng tuần tự, thêm software prefetch có thể không mang lại lợi ích. Nó thậm chí làm tăng số lệnh và áp lực tài nguyên.

### 17.5. Địa chỉ không hợp lệ

Một số intrinsic prefetch có ngữ nghĩa gợi ý và không gây lỗi truy cập như một load thông thường, nhưng không nên dựa vào hành vi ngoài hợp đồng compiler/kiến trúc. Địa chỉ tính toán vẫn phải an toàn theo quy tắc ngôn ngữ và API; tránh tạo con trỏ vượt ngoài phạm vi đối tượng chỉ để prefetch.

## 18. Đọc tuần tự hay ngẫu nhiên: bảng so sánh

| Đặc điểm | Tuần tự | Stride cố định | Ngẫu nhiên độc lập | Pointer chasing |
|---|---|---|---|---|
| Dự đoán địa chỉ | Dễ | Có thể nhận diện nếu stride phù hợp | Khó nếu phân tán | Khó vì phụ thuộc dữ liệu |
| Spatial locality | Thường cao | Tùy stride | Thường thấp | Thường thấp nếu node phân tán |
| Hardware prefetch | Thường hiệu quả | Có thể hiệu quả | Thường hạn chế | Khó che giấu chuỗi phụ thuộc |
| TLB locality | Tốt nếu đi qua trang liên tiếp | Tùy khoảng cách trang | Có thể kém | Có thể kém |
| MLP | Thường cao nhờ nhiều load độc lập | Có thể cao | Cao nếu nhiều địa chỉ độc lập | Thường thấp trong một chuỗi |
| Bottleneck phổ biến | Bandwidth | Cache/TLB utilization | Latency, TLB và cache miss | Latency phụ thuộc |

Bảng mang tính khái quát. Một truy cập ngẫu nhiên có working set nhỏ vẫn có thể cache hit; một vòng tuần tự với nhiều luồng có thể bị giới hạn băng thông; pointer chasing trong arena liên tục có thể có locality tốt hơn node rải rác.

## 19. Ví dụ C: so sánh tuần tự và stride

Đoạn mã dưới đây minh họa hai mẫu truy cập trên cùng mảng:

~~~c
#include <stddef.h>
#include <stdint.h>

uint64_t sum_sequential(const uint64_t *values, size_t n) {
    uint64_t sum = 0;
    for (size_t i = 0; i < n; ++i) {
        sum += values[i];
    }
    return sum;
}

uint64_t sum_stride(const uint64_t *values, size_t n, size_t stride) {
    uint64_t sum = 0;
    for (size_t i = 0; i < n; i += stride) {
        sum += values[i];
    }
    return sum;
}
~~~

Để so sánh công bằng:

- Cấp phát và khởi tạo dữ liệu trước vùng đo.
- Giữ cùng working set hoặc ghi rõ số byte thực sự được đọc.
- Chạy nhiều lần và phân biệt cold-cache với warm-cache.
- Không so sánh tổng thời gian nếu hai vòng lặp xử lý số phần tử khác nhau mà không chuẩn hóa.
- Dùng kết quả trả về để tránh compiler loại bỏ phép tính.
- Kiểm tra compiler optimization và assembly nếu kết quả bất ngờ.

Stride lớn làm giảm số phần tử được đọc. Vì vậy, cần báo cáo cả thời gian mỗi lần lặp, số byte thực tế và throughput theo byte hoặc phần tử.

## 20. Ví dụ C: pointer chasing

Một benchmark pointer chasing có thể tạo một chu trình các node theo thứ tự ngẫu nhiên. Mỗi node trỏ đến node tiếp theo; vòng lặp chỉ biết địa chỉ tiếp theo sau khi đọc con trỏ hiện tại.

~~~c
#include <stddef.h>
#include <stdint.h>

typedef struct Node {
    size_t next;
    uint64_t value;
} Node;

uint64_t chase(const Node *nodes, size_t start, size_t steps) {
    size_t index = start;
    uint64_t sum = 0;

    for (size_t i = 0; i < steps; ++i) {
        sum += nodes[index].value;
        index = nodes[index].next;
    }

    return sum;
}
~~~

Để tạo benchmark hợp lệ, mảng nodes phải được khởi tạo sao cho next chứa chỉ số hợp lệ và tạo thành chu trình nếu muốn số bước cố định. Nếu mọi node được nối theo thứ tự liên tiếp, mẫu truy cập sẽ gần tuần tự chứ không còn ngẫu nhiên.

Khi hoán vị thứ tự node:

- Mỗi bước phụ thuộc vào lần đọc trước.
- CPU khó phát nhiều load độc lập trong cùng một chuỗi.
- Working set lớn hơn cache có thể làm latency nổi bật.
- Kết quả giúp quan sát khác biệt giữa truy cập tuần tự và pointer chasing.

Đây là benchmark vi mô. Nó không đại diện đầy đủ cho mọi cây, hash table hoặc workload ứng dụng.

## 21. Thiết kế benchmark bộ nhớ đáng tin cậy

Benchmark memory access dễ bị sai nếu không kiểm soát compiler, cache và dữ liệu.

### 21.1. Tránh dead-code elimination

Nếu kết quả vòng lặp không được sử dụng, compiler có thể loại bỏ toàn bộ phép tính. Hãy trả kết quả ra ngoài hàm, in/checksum hoặc dùng cơ chế benchmark phù hợp để kết quả có thể quan sát được.

Không nên đánh dấu mọi biến là volatile để "chống tối ưu" vì volatile thay đổi ngữ nghĩa truy cập và có thể làm benchmark không còn đo hành vi mong muốn. Dùng cách tiêu thụ kết quả có kiểm soát.

### 21.2. Kiểm soát warm-up và cache state

Warm-cache và cold-cache đo hai tình huống khác nhau:

- Warm-cache: dữ liệu đã được truy cập gần đây, có thể còn trong cache.
- Cold-cache: dữ liệu không có trong cache mục tiêu hoặc cache state đã được làm lạnh theo phương pháp cụ thể.

Không thể giả định chỉ chạy một vòng lặp mới là cold-cache. Hệ thống có thể giữ dữ liệu trong cache hoặc page cache. Việc flush cache cũng không đơn giản và thường cần công cụ đặc thù.

Hãy nêu rõ phương pháp tạo cache state, kích thước working set và số lần lặp.

### 21.3. Đo thời gian và thống kê

- Dùng timer độ phân giải cao.
- Thực hiện warm-up khi đo steady-state.
- Chạy nhiều lần và báo median, phân vị hoặc độ phân tán.
- Hạn chế tải nền và ghi lại cấu hình CPU.
- Cố định compiler version, flags, runtime và kích thước dữ liệu.
- Đo throughput và latency phù hợp với mục tiêu.

Một lần đo duy nhất có thể bị ảnh hưởng bởi scheduler, thermal throttling, tần số CPU, cache state hoặc tiến trình nền.

### 21.4. Đo bằng hardware performance counters

Các công cụ như perf trên Linux có thể thu thập một số performance counter, tùy CPU:

~~~sh
perf stat -e cycles,instructions,cache-references,cache-misses \
  ./memory_benchmark
~~~

Có thể dùng thêm event về TLB, stalled cycles, memory load hoặc bandwidth nếu bộ xử lý và kernel hỗ trợ. Tên event và cách diễn giải phụ thuộc vi kiến trúc. Không nên so sánh trực tiếp các event không tương đương giữa các CPU khác nhau.

## 22. Cách đọc kết quả benchmark

Một số mẫu diễn giải:

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Tuần tự nhanh, random chậm rõ | Locality và khả năng prefetch khác nhau |
| Stride tăng làm throughput theo byte giảm | Mỗi cache line dùng ít dữ liệu hơn hoặc TLB locality kém |
| Pointer chase chậm dù số phép toán ít | Load phụ thuộc nối tiếp và latency chi phối |
| Thêm worker không tăng throughput | Băng thông DRAM đã bão hòa hoặc contention tăng |
| Software prefetch không cải thiện | Hardware prefetch đã đủ, hoặc workload bị giới hạn bởi yếu tố khác |
| Software prefetch làm chậm | Cache pollution, bandwidth contention hoặc prefetch distance sai |
| Huge pages giảm TLB miss nhưng thời gian không đổi | TLB không phải bottleneck chính |

Các quan sát chỉ tạo giả thuyết. Cần kết hợp counter, profiling và benchmark có kiểm soát để xác nhận nguyên nhân.

## 23. Hướng tối ưu theo mẫu truy cập

| Mẫu truy cập | Hướng tối ưu thường thử |
|---|---|
| Tuần tự | Giữ dữ liệu liên tục, vectorize, chia block phù hợp |
| Stride lớn | Xem lại layout, giảm số trang chạm, đổi thứ tự vòng lặp |
| Ngẫu nhiên độc lập | Tăng MLP nếu thuật toán cho phép, batch truy vấn, tối ưu layout/index |
| Pointer chasing | Dùng arena, compact node, array-based structure hoặc cache-aware tree |
| NUMA remote | Partition dữ liệu, first-touch và affinity có kiểm soát |
| Nhiều luồng ghi biến lân cận | Kiểm tra false sharing, padding hoặc local reduction |

Tối ưu tốt thường bắt đầu bằng việc thay đổi thuật toán hoặc layout dữ liệu. Chèn prefetch thủ công là bước sau, khi đã xác định được latency và mẫu địa chỉ là nguyên nhân đáng kể.

## 24. Truy cập tuần tự và ngẫu nhiên trên SSD/HDD

Mẫu truy cập cũng ảnh hưởng đến lưu trữ, nhưng cơ chế khác CPU cache.

### 24.1. HDD

HDD có đĩa quay và đầu đọc cơ học. Truy cập ngẫu nhiên thường cần di chuyển đầu đọc và chờ sector quay đến vị trí phù hợp. Vì vậy, nhiều I/O nhỏ ngẫu nhiên có thể chậm hơn đáng kể so với đọc tuần tự một vùng liên tục.

Đọc tuần tự cho phép thiết bị truyền một dải block liên tiếp sau khi định vị ban đầu. Hệ điều hành có thể dùng read-ahead để gửi yêu cầu tiếp theo trước khi ứng dụng cần.

### 24.2. SSD và NVMe

SSD không có đầu đọc cơ học, nên không chịu seek time theo cách của HDD. Truy cập ngẫu nhiên thường ít bất lợi hơn so với HDD, nhưng vẫn có chi phí:

- Độ trễ NAND và controller.
- Độ lớn I/O và mức độ gom request.
- Queue depth và khả năng xử lý song song của thiết bị.
- Garbage collection, wear leveling và write amplification.
- Filesystem, block layer và chi phí syscall.

Một workload random nhỏ I/O vẫn có thể đạt throughput thấp hoặc latency cao nếu queue depth thấp, metadata nhiều hoặc thiết bị đang bận. Vì vậy, không nên kết luận SSD làm cho mọi truy cập ngẫu nhiên nhanh như tuần tự.

### 24.3. Read-ahead và I/O pattern hints

Trên Linux/POSIX, ứng dụng có thể gợi ý mẫu truy cập tệp qua posix_fadvise:

~~~c
posix_fadvise(fd, 0, 0, POSIX_FADV_SEQUENTIAL);
~~~

Hoặc gợi ý truy cập ngẫu nhiên:

~~~c
posix_fadvise(fd, 0, 0, POSIX_FADV_RANDOM);
~~~

Đây là hint cho hệ điều hành; nó không bảo đảm một chính sách cụ thể được áp dụng hay cải thiện hiệu năng. Ngữ nghĩa và hiệu quả phụ thuộc hệ điều hành, filesystem, thiết bị và workload.

Với memory mapping, một số hệ thống có madvise để mô tả mẫu truy cập vùng nhớ. Trên Windows có các cờ mở tệp gợi ý sequential scan hoặc random access. Các API này thuộc tầng OS/storage, khác với chỉ thị CPU prefetch.

## 25. Memory-mapped file và page fault

Với memory-mapped file, ứng dụng ánh xạ nội dung tệp vào không gian địa chỉ ảo. Khi truy cập một trang chưa được đưa vào RAM, có thể phát sinh page fault để kernel nạp dữ liệu từ storage vào page cache và cập nhật ánh xạ.

Điều này tạo thêm một tầng hành vi:

1. CPU thực hiện load từ địa chỉ ảo.
2. TLB không có ánh xạ hoặc trang chưa resident.
3. Page fault chuyển điều khiển vào kernel.
4. Kernel tìm hoặc đọc trang từ storage.
5. Kernel cập nhật page table và tiếp tục lệnh.

Page fault không phải lúc nào cũng là lỗi chương trình. **Minor fault** có thể xử lý mà không cần đọc dữ liệu từ thiết bị; **major fault** thường cần I/O để lấy trang. Chi tiết phân loại phụ thuộc hệ điều hành.

Nếu chương trình quét file memory-mapped tuần tự, kernel có thể dự đoán và read-ahead các trang tiếp theo. Truy cập ngẫu nhiên trên file lớn có thể gây nhiều major fault và làm latency tăng.

Không nên nhầm page fault với cache miss:

- Cache miss là dữ liệu chưa có trong một tầng CPU cache.
- TLB miss là thiếu ánh xạ địa chỉ trong TLB.
- Page fault là sự kiện do MMU/kernel xử lý khi ánh xạ hoặc quyền trang cần can thiệp.
- Major page fault có thể kéo theo I/O storage; cache miss thông thường không nhất thiết làm phát sinh page fault.

## 26. Mẫu truy cập trong database và hệ phân tích dữ liệu

Database thường kết hợp nhiều mẫu truy cập:

- Quét bảng hoặc cột theo thứ tự.
- Tìm kiếm qua index.
- Tra cứu key ngẫu nhiên.
- Duyệt cây B-tree/B+ tree.
- Đọc các page trong buffer pool.
- Quét log tuần tự.

### 26.1. Table scan và index lookup

Table scan đọc nhiều page liên tiếp và thường tận dụng read-ahead, cache line và băng thông. Index lookup có thể truy cập một số node theo đường đi phụ thuộc key, sau đó đọc page dữ liệu tương ứng.

Index giúp tránh quét toàn bộ bảng khi cần ít bản ghi, nhưng có thể tạo nhiều truy cập phân tán. Nếu truy vấn cần phần lớn bảng, sequential scan đôi khi nhanh hơn nhiều index lookup riêng lẻ.

### 26.2. Row store và column store

Row-oriented storage lưu các trường của một bản ghi gần nhau. Nó phù hợp khi truy vấn thường lấy nhiều trường của một số ít bản ghi.

Column-oriented storage lưu cùng một cột gần nhau. Nó phù hợp khi phân tích cần quét một số ít cột trên rất nhiều bản ghi, vì không cần đọc các trường không dùng.

Đây là ví dụ ở tầng database của cùng nguyên tắc locality: tổ chức dữ liệu nên phù hợp với mẫu truy cập phổ biến.

### 26.3. Buffer pool và cache

Database thường quản lý buffer pool riêng để giữ các page dữ liệu thường dùng. Khi truy vấn đọc một page, database có thể lấy từ buffer pool hoặc yêu cầu hệ điều hành đọc từ file.

Có nhiều tầng cache:

- Buffer pool của database.
- Page cache của hệ điều hành.
- Cache của thiết bị hoặc controller.
- CPU cache khi xử lý cấu trúc trong RAM.

Một truy vấn "cache hit" ở buffer pool không có nghĩa dữ liệu đang nằm trong L1/L2 cache. Mỗi tầng có hit/miss và chi phí khác nhau.

## 27. Cân bằng giữa locality và tính linh hoạt

Truy cập tuần tự thường có locality tốt, nhưng không phải thuật toán nào cũng có thể chuyển thành tuần tự mà không đổi chi phí khác.

Ví dụ:

- Sắp xếp lại dữ liệu để duyệt liên tiếp có thể cần bước preprocess và bộ nhớ bổ sung.
- Dùng SoA có thể cải thiện quét một trường nhưng làm thao tác cần toàn bộ bản ghi phức tạp hơn.
- Gom request thành batch giảm overhead nhưng có thể tăng thời gian chờ của request đầu tiên.
- Dùng prefetch có thể che giấu latency nhưng tăng traffic bộ nhớ.

Khi thiết kế, cần cân nhắc tổng chi phí của cả vòng đời dữ liệu: xây dựng cấu trúc, cập nhật, truy vấn, đồng bộ và giải phóng. Không nên tối ưu một vòng lặp riêng lẻ nếu chi phí chuyển đổi dữ liệu lớn hơn phần thời gian tiết kiệm.

## 28. Bài thực hành: quan sát mẫu truy cập

Mục tiêu là so sánh truy cập tuần tự, stride và pointer chasing trên cùng máy, rồi giải thích kết quả bằng locality và latency.

### Phần A — Chuẩn bị

1. Tạo chương trình C cấp phát một mảng lớn hơn L1/L2 cache; có thể thử thêm kích thước gần và lớn hơn last-level cache.
2. Khởi tạo dữ liệu trước vùng đo.
3. Viết hàm tính tổng tuần tự và hàm tính tổng theo stride.
4. Tạo một chu trình node theo thứ tự ngẫu nhiên để đo pointer chasing.
5. Đảm bảo mỗi hàm trả về kết quả được sử dụng.

### Phần B — Thử working set

Chạy với nhiều kích thước:

- Nhỏ hơn L1.
- Lớn hơn L1 nhưng có thể nằm trong L2.
- Lớn hơn L2 nhưng có thể nằm trong LLC.
- Lớn hơn LLC và phải lấy dữ liệu từ DRAM.

Cache size thực tế cần kiểm tra theo CPU. Không suy luận chỉ từ kích thước mảng vì cache có thể được chia sẻ với lõi khác và một phần dung lượng đã bị dữ liệu khác sử dụng.

### Phần C — Thử mẫu truy cập

1. Đo duyệt tuần tự.
2. Đo stride 2, 4, 16 và stride tương ứng một hoặc nhiều cache line.
3. Đo random index với tập chỉ số cố định.
4. Đo pointer chasing theo chu trình hoán vị ngẫu nhiên.
5. Chuẩn hóa kết quả theo số phần tử và số byte thực sự đọc.

### Phần D — Thu thập counter

Nếu hệ thống hỗ trợ, dùng profiler/performance counters để quan sát:

- Cycles và instructions.
- Cache references và cache misses.
- TLB misses hoặc page walks.
- Stalled cycles liên quan đến memory.
- Memory bandwidth.

Không phải CPU nào cũng cung cấp cùng event. Hãy đọc tài liệu của perf và CPU đích để chọn event đúng.

### Phần E — Thử software prefetch

1. Bắt đầu từ phiên bản không có software prefetch.
2. Thêm prefetch cho địa chỉ tương lai trong vòng lặp có thể dự đoán.
3. Thử vài prefetch distance.
4. Đo lại cùng dữ liệu và điều kiện cache.
5. Loại bỏ prefetch nếu throughput không cải thiện hoặc latency/traffic xấu đi.

### Câu hỏi phân tích

- Vì sao duyệt tuần tự thường có throughput cao?
- Vì sao stride bằng cache line có thể dùng ít byte hữu ích trên mỗi line?
- Random independent loads khác pointer chasing ở khả năng MLP ra sao?
- Khi working set vừa cache, chênh lệch giữa các mẫu truy cập thay đổi thế nào?
- Software prefetch có cải thiện không? Nếu có, ở kích thước working set nào?
- Có dấu hiệu TLB miss hoặc memory bandwidth saturation không?

## 29. Checklist tối ưu memory access

Trước khi thay đổi mã, hãy kiểm tra:

1. Working set có kích thước bao nhiêu so với các tầng cache?
2. Dữ liệu được bố trí liên tục hay rải rác?
3. Vòng lặp truy cập tuần tự, stride hay ngẫu nhiên?
4. Địa chỉ tiếp theo độc lập hay phụ thuộc load hiện tại?
5. Mỗi cache line có bao nhiêu byte hữu ích được sử dụng?
6. Có TLB miss hoặc page fault đáng kể không?
7. Dữ liệu được cấp phát trên NUMA node nào?
8. Có false sharing giữa các worker không?
9. Hardware prefetch đã đủ tốt chưa?
10. Software prefetch có làm tăng cache pollution hoặc bandwidth contention không?
11. Workload bị giới hạn bởi latency, bandwidth hay compute?
12. Benchmark có giữ nguyên dữ liệu, compiler flags và cache state giữa các lần chạy không?

## 30. Những nhầm lẫn thường gặp

- **Prefetch không làm dữ liệu biến mất khỏi độ trễ bộ nhớ.** Nó cố gắng bắt đầu tải sớm để che giấu một phần latency.
- **Hardware prefetch không dự đoán hoàn hảo mọi địa chỉ.** Mẫu ngẫu nhiên và pointer chasing có thể khó xử lý.
- **Truy cập ngẫu nhiên không luôn cache miss.** Working set nhỏ hoặc có tái sử dụng vẫn có thể cache hit.
- **Random independent loads khác pointer chasing.** Trường hợp đầu có thể phát nhiều yêu cầu độc lập; trường hợp sau có phụ thuộc địa chỉ nối tiếp.
- **Cache miss, TLB miss và page fault là ba sự kiện khác nhau.** Chúng có thể liên quan nhưng không đồng nghĩa.
- **Stride nhỏ và stride lớn có tác động khác nhau.** Stride lớn có thể dùng ít byte hữu ích trên mỗi cache line và chạm nhiều trang.
- **Prefetch quá sớm có thể làm dữ liệu bị thay thế trước khi sử dụng.** Prefetch quá nhiều có thể gây cache pollution.
- **SSD không loại bỏ mọi chi phí của truy cập ngẫu nhiên.** Queue, controller, I/O size và filesystem vẫn ảnh hưởng.
- **Snapshot, cache và prefetch không phải cùng một khái niệm.** Cache giữ dữ liệu để tái sử dụng; prefetch đưa dữ liệu đến sớm.
- **Một benchmark ngắn không đủ kết luận.** Cần kiểm soát warm-up, working set, compiler và tải nền.

## 31. Tự kiểm tra

1. Prefetching là gì và khác demand load như thế nào?
2. Cache line là gì? Vì sao duyệt mảng liên tiếp tận dụng spatial locality?
3. Temporal locality và spatial locality khác nhau ra sao?
4. Hardware stream prefetcher và stride prefetcher dự đoán dữ liệu như thế nào?
5. Software prefetch có thể hữu ích trong trường hợp nào và gây hại trong trường hợp nào?
6. Prefetch CPU khác storage read-ahead ở tầng nào?
7. Vì sao truy cập tuần tự thường đạt throughput tốt?
8. Stride ảnh hưởng cache-line utilization và TLB như thế nào?
9. Random independent loads có thể khai thác MLP ra sao?
10. Vì sao pointer chasing khó che giấu latency?
11. AoS và SoA phù hợp với mẫu truy cập nào?
12. False sharing khác data race như thế nào?
13. NUMA và first-touch ảnh hưởng vị trí dữ liệu ra sao?
14. Page fault khác cache miss và TLB miss như thế nào?
15. Vì sao table scan có thể nhanh hơn nhiều index lookup khi truy vấn phần lớn dữ liệu?
16. Cần kiểm soát những yếu tố nào để benchmark prefetch đáng tin cậy?

Khi trả lời được các câu hỏi này, người học có thể nhận diện mẫu truy cập tuần tự, stride, ngẫu nhiên và pointer chasing; giải thích cách hardware/software prefetch tận dụng locality; phân tích cache line, TLB, NUMA, latency và bandwidth; đồng thời đo và lựa chọn cách bố trí dữ liệu phù hợp với workload thực tế.
