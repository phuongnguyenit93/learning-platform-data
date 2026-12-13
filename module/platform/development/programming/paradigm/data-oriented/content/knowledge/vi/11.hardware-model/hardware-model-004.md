# Độ trễ truy cập và băng thông bộ nhớ

## 1. Vì sao phần cứng ảnh hưởng đến cách tổ chức dữ liệu?

Trong **Data Oriented Programming (DOP)**, ta mô tả dữ liệu rõ ràng, gom những giá trị thường được xử lý cùng nhau và thiết kế phép biến đổi theo cách có thể quan sát, kiểm thử. Một lý do quan trọng là CPU không truy cập mọi dữ liệu với chi phí như nhau. Tốc độ chương trình phụ thuộc đáng kể vào việc dữ liệu nằm ở đâu, được truy cập theo mẫu nào và có thể đưa đến CPU nhanh đến đâu.

Hai khái niệm cần phân biệt:

- **Độ trễ truy cập bộ nhớ (memory latency):** thời gian chờ để một lần truy cập lấy được dữ liệu cần thiết. Nó đặc biệt quan trọng khi bước tiếp theo phải chờ kết quả của bước trước.
- **Băng thông bộ nhớ (memory bandwidth):** lượng dữ liệu có thể được truyền trong một đơn vị thời gian. Nó đặc biệt quan trọng khi chương trình đọc/ghi khối dữ liệu lớn và có đủ công việc độc lập để duy trì luồng truyền.

Một hệ thống có băng thông rất cao vẫn có thể chậm khi chương trình phải chờ từng lần đọc ngẫu nhiên phụ thuộc lẫn nhau. Ngược lại, một lần truy cập có độ trễ cao không nhất thiết làm giảm thông lượng tối đa nếu có nhiều yêu cầu độc lập đang được xử lý song song.

Sau bài này, bạn có thể:

1. Giải thích hệ phân cấp bộ nhớ và vai trò của cache line.
2. Phân biệt độ trễ, thông lượng và băng thông; nhận diện chương trình bị giới hạn bởi truy cập hay bởi tính toán.
3. Hiểu tính cục bộ không gian, tính cục bộ thời gian, working set và memory-level parallelism.
4. Đọc các mẫu truy cập tuần tự, ngẫu nhiên, pointer chasing và xử lý theo lô.
5. Đánh giá khi nào bố trí AoS/SoA, NUMA, prefetch hoặc tránh false sharing có ích.
6. Thiết kế benchmark bộ nhớ có kiểm soát và diễn giải kết quả mà không nhầm số đo tổng hợp với hiệu năng ứng dụng.

## 2. Hệ phân cấp bộ nhớ

CPU có các tầng lưu trữ với dung lượng, độ trễ và chi phí khác nhau. Các giá trị thường được minh họa theo thứ tự sau:

~~~text
          CPU core
       +-------------+
       | Registers   |  Rất nhỏ, rất nhanh
       +-------------+
       | L1 cache    |
       +-------------+
       | L2 cache    |
       +-------------+
       | L3 / LLC    |  Có thể được nhiều core chia sẻ
       +-------------+
              |
              v
       Main memory (DRAM)
              |
              v
       SSD / persistent storage
~~~

Các tầng gần CPU thường có dung lượng nhỏ hơn nhưng có thể cung cấp dữ liệu nhanh hơn. Cache giữ các cache line được dự đoán sẽ cần dùng lại; khi truy cập không tìm thấy dữ liệu ở một tầng, phần cứng có thể phải tìm ở tầng thấp hơn.

| Tầng | Đặc điểm | Vai trò thường gặp |
|---|---|---|
| Register | Nằm trong core, số lượng rất hạn chế | Toán hạng đang được lệnh CPU sử dụng |
| L1 cache | Rất nhỏ và gần core; thường tách instruction/data | Phục vụ các truy cập nóng với độ trễ thấp |
| L2 cache | Lớn hơn L1, thường gắn với từng core | Giữ working set lớn hơn L1 |
| L3 / LLC | Lớn hơn, thường được chia sẻ giữa một số core | Giảm số lần phải truy cập DRAM |
| DRAM | Dung lượng lớn hơn cache rất nhiều | Chứa working set của tiến trình và hệ điều hành |
| SSD / storage | Dung lượng bền vững, độ trễ cao hơn DRAM nhiều | Dữ liệu cần lưu lâu dài, không phải nơi CPU tải từng toán hạng thông thường |

Đây là mô hình khái quát. Số tầng, dung lượng, cách chia sẻ, chính sách inclusive/exclusive, độ trễ và đường truyền khác nhau giữa kiến trúc CPU. Một số bộ xử lý có cache L3 chia sẻ; một số hệ thống có nhiều socket và nhiều miền NUMA. Vì vậy, hãy xem thông số phần cứng của máy mục tiêu thay vì coi sơ đồ là cấu hình bắt buộc.

### Vì sao cache line quan trọng?

CPU thường chuyển dữ liệu giữa cache và tầng thấp hơn theo **cache line**, tức một khối byte liên tiếp, thay vì chỉ lấy đúng một biến. Trên nhiều CPU x86-64 phổ biến, cache line có kích thước 64 byte; kích thước thực tế phụ thuộc kiến trúc.

~~~text
Một cache line minh họa 64 byte

+--------+--------+--------+--------+--------+--------+--------+--------+
| byte 0 | byte 8 | byte16 | byte24 | byte32 | byte40 | byte48 | byte56 |
+--------+--------+--------+--------+--------+--------+--------+--------+
  dữ liệu liền kề có thể được đưa vào cache cùng nhau
~~~

Nếu chương trình đọc một phần tử rồi tiếp tục đọc các phần tử kế bên, các giá trị tiếp theo có thể đã nằm trong cache. Nếu chương trình chỉ dùng một trường nhỏ trong mỗi cache line rồi nhảy sang một địa chỉ xa, nhiều byte được tải có thể không đem lại ích lợi.

Cache line cũng liên quan đến ghi dữ liệu. Nhiều core có thể cùng giữ bản sao một line; giao thức coherence phải phối hợp khi một core ghi. Hai biến độc lập về logic nhưng nằm cùng cache line có thể gây **false sharing** nếu các core liên tục ghi vào từng biến.

## 3. Độ trễ và băng thông không phải một đại lượng

Hãy hình dung lấy dữ liệu từ một băng chuyền:

- **Latency** giống thời gian từ lúc đặt yêu cầu đến khi món hàng đầu tiên đến tay.
- **Bandwidth** giống số lượng hàng có thể nhận được mỗi giây sau khi luồng đã hoạt động ổn định.

Hai đại lượng có thể thay đổi độc lập. Một đường truyền có thể có độ trễ khởi đầu lớn nhưng sau đó chuyển nhiều dữ liệu mỗi giây. Một thao tác truy cập ngẫu nhiên nhỏ có thể tốn nhiều thời gian chờ dù chỉ cần vài byte.

| Thuộc tính | Đơn vị thường dùng | Câu hỏi |
|---|---|---|
| Latency | ns, cycles | Một lần đọc phụ thuộc mất bao lâu để có kết quả? |
| Bandwidth | GB/s, bytes/s | Mỗi giây có thể truyền bao nhiêu dữ liệu? |
| Throughput | operations/s, records/s | Mỗi giây hoàn thành bao nhiêu thao tác hoặc bản ghi? |
| Working set | bytes, MiB, GiB | Tập dữ liệu đang được dùng thường xuyên có kích thước bao nhiêu? |

Không thể suy ra độ trễ của một lần truy cập chỉ từ con số GB/s. Tương tự, benchmark latency của một chuỗi đọc phụ thuộc không cho biết băng thông tối đa của các luồng truy cập độc lập.

### 3.1. Ví dụ định lượng đơn giản

Giả sử chương trình xử lý 10 triệu bản ghi, mỗi bản ghi đọc 8 byte và ghi 4 byte. Lượng dữ liệu logic tối thiểu là:

\[
10{,}000{,}000 \times (8 + 4)
= 120{,}000{,}000 \text{ bytes}
\]

Nếu luồng xử lý thực sự phải truyền 120 MB từ DRAM và băng thông hiệu dụng đo được là 40 GB/s theo đơn vị thập phân, giới hạn lý tưởng do băng thông là:

\[
\frac{0.12 \text{ GB}}{40 \text{ GB/s}} = 0.003 \text{ s}
\]

Kết quả 3 ms chỉ là **cận dưới minh họa**, chưa tính chi phí vòng lặp, cache miss, đồng bộ, phân bổ bộ nhớ, write allocate, dữ liệu phụ, hệ điều hành hay việc dữ liệu có thể đã nằm trong cache. Nếu 120 MB là lượng logic nhưng DRAM chỉ phải truyền ít hơn do cache, phép chia này không mô tả traffic DRAM thật. Nếu phải đọc ngẫu nhiên và chờ từng lần, thời gian có thể bị chi phối bởi latency thay vì băng thông.

## 4. Tính cục bộ: lý do cache có thể giúp

Phần cứng không biết ý nghĩa nghiệp vụ của một object. Cache khai thác mẫu truy cập để giữ dữ liệu có khả năng được dùng lại. Hai dạng tính cục bộ cơ bản:

- **Tính cục bộ thời gian (temporal locality):** dữ liệu vừa được truy cập có khả năng sẽ được truy cập lại sớm. Ví dụ, bộ đếm đang được cập nhật liên tục hoặc một cấu hình được đọc trong nhiều lần xử lý.
- **Tính cục bộ không gian (spatial locality):** dữ liệu gần địa chỉ vừa được truy cập có khả năng sẽ được truy cập tiếp. Ví dụ, duyệt các phần tử liên tiếp trong một mảng.

~~~text
Temporal locality:
  read A -> compute -> read A again
  lần đọc sau có thể dùng bản A còn trong cache

Spatial locality:
  read A -> read A+1 -> read A+2 -> read A+3
  các giá trị liền kề có thể cùng nằm trong cache line
~~~

### 4.1. Duyệt tuần tự

~~~cpp
long long sumSequential(const std::vector<int>& values) {
    long long total = 0;
    for (std::size_t i = 0; i < values.size(); ++i) {
        total += values[i];
    }
    return total;
}
~~~

Mảng vector lưu các phần tử liên tiếp. CPU có thể tận dụng cache line, phần cứng prefetcher và khả năng thực hiện nhiều lần đọc độc lập. Truy cập theo chỉ số tăng dần thường tạo mẫu dễ dự đoán.

### 4.2. Truy cập theo con trỏ

~~~cpp
struct Node {
    int value;
    Node* next;
};

long long sumLinked(const Node* node) {
    long long total = 0;
    while (node != nullptr) {
        total += node->value;
        node = node->next;
    }
    return total;
}
~~~

Các node có thể nằm rải rác trong heap. CPU phải đọc con trỏ `next` của node hiện tại mới biết địa chỉ node tiếp theo. Đây là **pointer chasing**: các lần đọc phụ thuộc nhau nên khó có nhiều yêu cầu bộ nhớ độc lập đang chờ đồng thời. Nếu node không nằm trong cache, mỗi bước có thể phải chờ một lần truy cập tầng thấp.

Điều này không có nghĩa linked list luôn chậm hoặc không nên dùng. Nó phù hợp khi cần chèn/xóa node qua tham chiếu đã có và cấu trúc truy cập phù hợp. Nhưng nếu tác vụ chủ yếu là duyệt toàn bộ dữ liệu, mảng liên tục thường thân thiện với cache và dễ vector hóa hơn.

## 5. Working set và cache miss

**Working set** là tập dữ liệu mà một khoảng xử lý đang sử dụng thường xuyên. Kích thước working set so với dung lượng cache ảnh hưởng lớn đến tỷ lệ cache hit.

- Nếu working set vừa với L1, L2 hoặc LLC và được tái sử dụng tốt, nhiều lần đọc có thể được phục vụ từ cache.
- Nếu working set lớn hơn cache, dữ liệu có thể bị đẩy ra trước khi được dùng lại.
- Nếu chương trình liên tục truy cập các vùng dữ liệu xa nhau, cache line được nạp có thể ít được sử dụng.
- Nếu nhiều luồng cạnh tranh cùng một cache, working set hiệu dụng của từng luồng có thể giảm.

Một **cache hit** là tìm thấy dữ liệu ở tầng cache đang kiểm tra. **Cache miss** là không tìm thấy ở tầng đó và phải tìm ở tầng thấp hơn. Miss ở L1 chưa có nghĩa phải tới DRAM: dữ liệu có thể có trong L2 hoặc LLC.

| Loại miss thường được nhắc đến | Ý nghĩa |
|---|---|
| Compulsory / cold miss | Lần đầu truy cập một cache line chưa được nạp |
| Capacity miss | Working set vượt khả năng giữ dữ liệu của cache |
| Conflict miss | Các địa chỉ cạnh tranh cùng tập/set cache theo cách bố trí của cache |
| Coherence miss / invalidation | Dữ liệu bị vô hiệu hóa hoặc cần đồng bộ do core khác ghi |

Đây là phân loại khái niệm thường dùng; bộ đếm hiệu năng của CPU không phải lúc nào cũng ánh xạ một-một với các nhóm này. Cần đọc tài liệu bộ xử lý và công cụ profiling khi diễn giải hardware counters.

### Dung lượng cache không phải toàn bộ câu chuyện

Hai thuật toán có working set cùng kích thước vẫn có thể khác hiệu năng vì:

- Một thuật toán tái sử dụng dữ liệu tốt, thuật toán kia chỉ đọc một lần.
- Một thuật toán đọc liên tục, thuật toán kia nhảy theo địa chỉ khó dự đoán.
- Một thuật toán có nhiều yêu cầu độc lập, thuật toán kia phải chờ kết quả từng lần đọc.
- Một thuật toán gây tranh chấp coherence giữa core, thuật toán kia phân vùng dữ liệu rõ.

Do đó, chỉ nhìn kích thước mảng hoặc thông số cache chưa đủ để dự đoán thời gian chạy.

## 6. Memory-level parallelism: che giấu độ trễ bằng nhiều yêu cầu độc lập

CPU hiện đại có thể giữ nhiều thao tác tải dữ liệu đang chờ. Nếu chương trình cung cấp nhiều địa chỉ độc lập, phần cứng có thể phát hành nhiều yêu cầu cùng lúc và tận dụng băng thông trong khi chờ một yêu cầu hoàn tất. Khả năng này thường được gọi là **memory-level parallelism (MLP)**.

~~~text
Nhiều lần đọc độc lập:
  load A ----\
  load B -----+---- chờ đồng thời ----> kết quả
  load C -----+
  load D ----/

Pointer chasing:
  load A -> lấy địa chỉ B -> load B
                       -> lấy địa chỉ C -> load C
  mỗi địa chỉ phụ thuộc kết quả trước
~~~

Một phép quét mảng lớn có thể đạt băng thông cao dù latency của DRAM vẫn tồn tại, bởi CPU và bộ điều khiển nhớ có nhiều yêu cầu đang bay. Một chuỗi pointer chasing có thể đạt băng thông thấp hơn nhiều vì chỉ có ít yêu cầu độc lập.

### 6.1. Latency hiding không xóa latency

Nếu một phép tính phải chờ đúng giá trị của lần đọc hiện tại trước khi xác định địa chỉ tiếp theo, không thể che giấu hoàn toàn độ trễ bằng cách tăng số luồng đọc độc lập. Có thể thay đổi cấu trúc dữ liệu hoặc thuật toán để giảm phụ thuộc, nhưng không phải mọi bài toán đều cho phép.

Ví dụ, tìm kiếm trên cấu trúc cây có các nhánh phụ thuộc khóa và node tiếp theo. Một cách bố trí node liên tục, cache-aware tree hoặc tìm theo batch trên nhiều khóa có thể cải thiện locality/MLP, tùy workload.

### 6.2. Prefetch

Prefetch là đưa dữ liệu vào cache trước khi chương trình thực sự cần. CPU có thể tự nhận ra mẫu truy cập tuần tự; một số kiến trúc và ngôn ngữ cho phép gợi ý prefetch thủ công.

Prefetch có thể giúp khi địa chỉ tương lai dự đoán được và còn đủ thời gian để tải. Nó có thể vô ích hoặc gây hại khi:

- Địa chỉ dự đoán sai, làm cache chứa dữ liệu không cần.
- Prefetch quá sớm, dữ liệu bị đẩy khỏi cache trước khi sử dụng.
- Prefetch quá muộn, không che được latency.
- Nó chiếm tài nguyên bộ nhớ hoặc làm tăng traffic không cần thiết.

Hãy bắt đầu bằng bố trí dữ liệu và mẫu truy cập rõ ràng; chỉ dùng prefetch thủ công sau khi profiling chỉ ra vấn đề và phép đo chứng minh cải thiện.

## 7. Băng thông bộ nhớ và giới hạn thông lượng

Băng thông được tính bằng lượng dữ liệu truyền chia cho thời gian:

\[
\text{Bandwidth} =
\frac{\text{Bytes transferred}}{\text{Elapsed time}}
\]

Ví dụ, nếu hệ thống thực sự truyền 8 GB trong 0,2 giây, băng thông trung bình là 40 GB/s theo đơn vị thập phân. Khi đo, cần nói rõ đó là:

- **Băng thông lý thuyết:** ước lượng từ tốc độ truyền của bộ nhớ, số kênh và cấu hình phần cứng.
- **Băng thông đo được:** thông lượng của một benchmark cụ thể trong điều kiện chạy cụ thể.
- **Băng thông hiệu dụng của ứng dụng:** lượng traffic hữu ích mà ứng dụng đạt được, có thể không giống traffic DRAM thật.

Không nên lấy thông số tối đa của nhà sản xuất rồi coi đó là băng thông mọi chương trình đều đạt được. Kết quả phụ thuộc số kênh nhớ, số DIMM, tốc độ thực tế, CPU, số core, NUMA, kiểu truy cập, tỷ lệ đọc/ghi, cache và các tiến trình khác đang chạy.

### 7.1. Bài toán memory-bound và compute-bound

Một chương trình **memory-bound** bị giới hạn chủ yếu bởi việc đưa dữ liệu tới CPU, do latency, bandwidth hoặc mẫu truy cập. Một chương trình **compute-bound** bị giới hạn chủ yếu bởi năng lực tính toán.

Một mô hình trực quan là **arithmetic intensity**:

\[
\text{Arithmetic intensity} =
\frac{\text{Operations}}{\text{Bytes transferred}}
\]

Nếu mỗi byte được tải chỉ phục vụ một vài phép toán, ứng dụng có thể bị giới hạn bởi băng thông. Nếu dữ liệu được tái sử dụng nhiều lần và có nhiều phép tính trên mỗi byte, ứng dụng có cơ hội bị giới hạn bởi năng lực CPU.

Mô hình Roofline biểu diễn giới hạn hiệu năng gần đúng:

\[
\text{Performance} \leq
\min(\text{Peak compute},
\text{Memory bandwidth} \times \text{Arithmetic intensity})
\]

Đây là mô hình định hướng, không thay thế profiling. Nó thường hữu ích cho kernel số học/vector, nhưng ứng dụng có nhánh rẽ, đồng bộ, latency ngẫu nhiên, cache miss hoặc I/O có thể không được mô tả đầy đủ chỉ bằng một điểm arithmetic intensity.

### 7.2. Ví dụ xử lý mảng

~~~cpp
void addArrays(
    const float* a,
    const float* b,
    float* output,
    std::size_t count
) {
    for (std::size_t i = 0; i < count; ++i) {
        output[i] = a[i] + b[i];
    }
}
~~~

Với mỗi phần tử, chương trình đọc hai giá trị 4 byte và ghi một giá trị 4 byte, tức tối thiểu 12 byte dữ liệu logic cho một phép cộng. Arithmetic intensity theo phép cộng là thấp. Khi mảng đủ lớn để traffic chủ yếu đến từ DRAM, tốc độ có thể bị giới hạn bởi băng thông thay vì số phép cộng CPU có thể thực hiện.

Nhưng nếu mảng nhỏ nằm trong cache, hoặc kết quả được dùng tiếp ngay trong pipeline, traffic DRAM thật có thể thấp hơn. Khi đó, cần phân biệt số byte logic của thuật toán với số byte thực sự di chuyển qua từng tầng bộ nhớ.

## 8. Mẫu truy cập và cách tổ chức dữ liệu

Một cấu trúc dữ liệu có thể thuận tiện về mặt mô hình nhưng tạo nhiều lần tải không cần thiết. DOP khuyến khích xem dữ liệu nào được truy cập cùng nhau, ở tần suất nào và bởi phép xử lý nào.

### 8.1. Array of Structures (AoS)

AoS lưu nhiều object hoàn chỉnh liên tiếp:

~~~cpp
struct Particle {
    float x, y, z;
    float vx, vy, vz;
};

std::vector<Particle> particles;

void updatePositions(std::vector<Particle>& particles, float dt) {
    for (Particle& p : particles) {
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.z += p.vz * dt;
    }
}
~~~

Mỗi particle chứa vị trí và vận tốc cạnh nhau. AoS thuận tiện khi hầu hết thao tác cần tất cả trường của một particle. Nó cũng giúp truyền một object cho hàm và giữ nhóm dữ liệu gần nhau.

Nếu một phép xử lý chỉ cần trường `x` của hàng triệu particle, CPU vẫn đọc các cache line chứa cả `y`, `z` và vận tốc. Một phần dữ liệu được tải có thể không được sử dụng trong vòng lặp đó.

### 8.2. Structure of Arrays (SoA)

SoA tách mỗi trường thành một mảng:

~~~cpp
struct Particles {
    std::vector<float> x, y, z;
    std::vector<float> vx, vy, vz;
};

void updatePositions(Particles& p, float dt) {
    const std::size_t count = p.x.size();
    for (std::size_t i = 0; i < count; ++i) {
        p.x[i] += p.vx[i] * dt;
        p.y[i] += p.vy[i] * dt;
        p.z[i] += p.vz[i] * dt;
    }
}
~~~

SoA có thể có lợi khi xử lý theo từng trường trên nhiều phần tử: các giá trị cùng loại nằm liên tiếp, giảm tải trường không cần và tạo điều kiện cho vectorization/SIMD. Nó cũng phù hợp với batch processing.

Đổi lại, nếu thao tác thường xuyên cần mọi trường của một phần tử, SoA có thể phải truy cập nhiều vùng mảng riêng. Việc tạo/xóa một phần tử và duy trì các mảng cùng chiều dài cũng cần được kiểm soát.

### 8.3. AoS hay SoA?

| Mẫu công việc | Cấu trúc có thể phù hợp | Lý do |
|---|---|---|
| Đọc và cập nhật mọi trường của từng entity | AoS | Các trường một entity nằm gần nhau |
| Quét cùng một trường trên hàng triệu entity | SoA | Dữ liệu trường đó liên tục |
| Kernel SIMD xử lý nhiều giá trị cùng loại | SoA hoặc AoSoA | Dễ tải vector liên tục |
| Entity có nhiều loại component thay đổi độc lập | ECS/SoA theo component | Chỉ duyệt nhóm entity có component cần thiết |
| API cần object đầy đủ cho một entity | AoS hoặc view được dựng từ SoA | Hợp đồng bên ngoài không bắt buộc trùng layout bên trong |

Không có quy tắc “SoA luôn nhanh hơn AoS”. Chọn theo mẫu đọc/ghi thật, đo cache miss, bandwidth, số phép toán và chi phí chuyển đổi. Có thể dùng **AoSoA (Array of Structures of Arrays)** để chia thành block vừa với vector width hoặc cache, nhưng độ phức tạp chỉ đáng có khi benchmark chứng minh lợi ích.

## 9. NUMA: vị trí bộ nhớ theo socket và node

Trong máy nhiều socket hoặc hệ thống NUMA, mỗi CPU node có vùng DRAM cục bộ và có thể truy cập bộ nhớ của node khác qua liên kết liên socket. Truy cập bộ nhớ từ node khác thường có độ trễ cao hơn hoặc băng thông thấp hơn so với truy cập local, tùy hệ thống.

~~~text
NUMA node 0                       NUMA node 1
+--------------------+            +--------------------+
| CPU cores          |            | CPU cores          |
| Local memory       |<---------->| Local memory       |
+--------------------+ interconnect +-----------------+

Core trên node 0:
  đọc local memory  -> thường thuận lợi hơn
  đọc memory node 1 -> remote NUMA access
~~~

### First-touch và affinity

Một số hệ điều hành dùng chính sách **first-touch**: trang bộ nhớ thường được cấp ở NUMA node của CPU đầu tiên chạm/ghi trang đó, tùy chính sách hệ thống. Nếu một thread khởi tạo toàn bộ mảng rồi nhiều thread ở node khác xử lý, phần lớn dữ liệu có thể nằm trên một node và gây remote access.

Các kỹ thuật thường được cân nhắc:

- Chia dữ liệu theo vùng để thread xử lý chủ yếu phần dữ liệu gần node của nó.
- Khởi tạo hoặc first-touch dữ liệu trên đúng nhóm thread dự kiến sử dụng.
- Đặt CPU affinity khi workload cần vị trí chạy ổn định.
- Đo local/remote access và băng thông theo node trước khi tối ưu.

NUMA không chỉ là vấn đề máy chủ nhiều socket; một số CPU và hệ thống bộ nhớ hiện đại có topology phức tạp hơn một vùng DRAM đồng nhất. Tuy nhiên, không nên thêm code quản lý NUMA cho một ứng dụng nhỏ nếu profiler không chỉ ra remote memory là nút thắt.

## 10. False sharing và tranh chấp cache line

**False sharing** xảy ra khi hai thread cập nhật hai biến khác nhau về logic nhưng các biến nằm trên cùng cache line. Giao thức coherence phải trao đổi quyền sở hữu line giữa các core, dù các thread không thực sự chia sẻ biến.

~~~text
Một cache line
+----------------------+----------------------+
| counter của thread A | counter của thread B |
+----------------------+----------------------+
          ^                       ^
       Core A                  Core B

Hai biến khác nhau, nhưng cùng cache line có thể gây
cache-line bouncing khi cả hai liên tục ghi.
~~~

Hướng xử lý:

- Cho mỗi thread ghi vào vùng dữ liệu riêng rồi gộp kết quả sau batch.
- Căn chỉnh hoặc padding các biến nóng để tránh cùng cache line, nếu phép đo xác nhận false sharing.
- Giảm tần suất ghi vào trạng thái chia sẻ; dùng local accumulation.
- Dùng công cụ profiler/hardware counter để xác nhận thay vì thêm padding theo phỏng đoán.

Ví dụ `alignas(64)` thường được dùng minh họa trên hệ thống có cache line 64 byte, nhưng không phải giá trị portable cho mọi kiến trúc. C++ có thể cung cấp `std::hardware_destructive_interference_size` trên các implementation hỗ trợ; cần kiểm tra khả năng dùng của compiler và thư viện chuẩn mục tiêu.

False sharing khác với **true sharing**: trong true sharing, nhiều thread thật sự cần đọc/ghi cùng một biến hoặc cùng trạng thái logic. Padding không giải quyết được tranh chấp logic; cần thay đổi giao thức đồng bộ hoặc ownership.

## 11. Xử lý theo lô để tận dụng locality và bandwidth

Xử lý từng bản ghi qua nhiều tầng gọi, mỗi lần lại đọc dữ liệu từ nhiều nơi, có thể tạo overhead lớn. **Batch processing** gom một nhóm bản ghi, đọc các trường cần thiết thành vùng liên tục, xử lý rồi ghi kết quả theo lô.

~~~text
Xử lý từng item:
  read -> validate -> compute -> write
  read -> validate -> compute -> write
  read -> validate -> compute -> write

Xử lý theo batch:
  read block
       |
       v
  validate block
       |
       v
  compute block
       |
       v
  write block
~~~

Lợi ích tiềm năng:

- Giảm số lần gọi API/DB hoặc chi phí điều phối cho từng phần tử.
- Tăng khả năng đọc/ghi tuần tự và tái sử dụng dữ liệu trong cache.
- Tạo cơ hội vectorization và SIMD trên nhiều phần tử cùng kiểu.
- Giảm lock/transaction overhead nếu hệ thống hỗ trợ thao tác batch an toàn.

Batch quá lớn cũng có nhược điểm: working set phình lên, tăng độ trễ phản hồi, giữ nhiều bộ nhớ và làm một lỗi ảnh hưởng nhiều bản ghi. Hãy chọn kích thước batch theo cache, giới hạn bộ nhớ, SLA và khả năng retry/rollback.

### Batch không tự tạo tính nguyên tử

Một batch gồm 1.000 bản ghi có thể được ghi thành nhiều chunk hoặc nhiều transaction. Nếu chunk thứ ba thất bại, hai chunk trước có thể đã commit. Hợp đồng cần xác định:

- Tất cả hoặc không gì cả (atomic batch), nếu hệ thống hỗ trợ và kích thước phù hợp.
- Chấp nhận thành công từng phần, trả kết quả theo từng bản ghi.
- Có thể retry từng chunk bằng ID/idempotency key riêng.
- Cách checkpoint và tiếp tục sau khi worker dừng.

Tối ưu bộ nhớ không được làm mất ngữ nghĩa lỗi và tính đúng đắn của dữ liệu.

## 12. Cách đo latency và bandwidth

Benchmark cần trả lời một câu hỏi cụ thể. Một benchmark tuần tự lớn đo thông lượng đọc mảng; một pointer-chasing benchmark đo latency của các lần đọc phụ thuộc. Hai kết quả không thể thay thế nhau.

### 12.1. Đo latency phụ thuộc

Để đo latency, có thể tạo chuỗi truy cập mà địa chỉ kế tiếp phụ thuộc dữ liệu vừa đọc, ví dụ một danh sách liên kết được xáo trộn. Mục tiêu là hạn chế CPU phát hành nhiều lần đọc độc lập và đo thời gian trung bình mỗi bước.

Thiết kế cần lưu ý:

- Kích thước dữ liệu phải được thay đổi để kiểm tra khi working set nằm trong L1, L2, LLC rồi vượt cache.
- Thứ tự truy cập cần tránh việc phần cứng dự đoán dễ dàng nếu muốn mô phỏng truy cập ngẫu nhiên.
- Đo đủ số bước và lặp nhiều lần để giảm nhiễu.
- Ngăn compiler loại bỏ kết quả hoặc biến vòng lặp thành phép tính khác.
- Phân biệt thời gian một lần đọc với chi phí tạo cấu trúc dữ liệu.

Latency có thể báo bằng nanosecond mỗi bước hoặc cycles/load. Cần ghi rõ cách đo và môi trường.

### 12.2. Đo băng thông

Để đo bandwidth, dùng các luồng đọc/ghi tuần tự trên vùng dữ liệu đủ lớn, thường vượt LLC nếu mục tiêu là đo DRAM. Có thể tham khảo phương pháp benchmark STREAM, nhưng phải chọn biến thể và cấu hình phù hợp với hệ thống.

Một phép đo cơ bản:

\[
\text{Bandwidth} =
\frac{\text{Số byte thực sự được tính trong phép đo}}
{\text{Thời gian chạy}}
\]

Hãy công bố rõ cách đếm byte: đọc, ghi hay tổng traffic; tính theo dữ liệu logic hay theo mô hình traffic DRAM. Với phép copy, có thể có cả đọc nguồn và ghi đích, nhưng write allocate và cache policy có thể tạo traffic khác với con số logic.

### 12.3. Những điều cần kiểm soát

| Yếu tố | Vì sao quan trọng |
|---|---|
| Warm-up | JIT, page fault, cache lạnh và khởi tạo có thể làm lượt đầu khác các lượt sau |
| Kích thước dữ liệu | Cần biết dữ liệu nằm trong cache nào hay ở DRAM |
| CPU frequency / turbo | Tần số thay đổi theo tải và nhiệt độ |
| CPU affinity | Thread chạy trên core/node khác có thể làm kết quả thay đổi |
| NUMA placement | Local/remote memory có độ trễ và băng thông khác |
| Số thread | Băng thông thường tăng đến một ngưỡng rồi bão hòa |
| Background load | Tiến trình khác cạnh tranh core, cache và memory controller |
| Compiler optimization | Compiler có thể vector hóa, loại bỏ hoặc biến đổi vòng lặp |
| Repetition và thống kê | Cần nhiều lần đo, xem median/percentile và độ phân tán |
| Correctness | Benchmark phải tính/kiểm tra kết quả để tránh đo một phép tính đã bị loại bỏ |

Không nên chỉ đo một lần bằng đồng hồ quanh một vòng lặp rất ngắn. Hãy chạy đủ lâu, lặp lại, dùng thống kê phù hợp và ghi cấu hình máy, compiler, flags, dữ liệu, số thread và cách pin thread nếu có.

## 13. Từ profiling đến quyết định tối ưu

Một quy trình thực tế:

**Bước 1 — Xác định mục tiêu.** Đang cần giảm latency mỗi request, tăng số bản ghi mỗi giây hay giảm bộ nhớ?

**Bước 2 — Tìm vùng chiếm thời gian.** Dùng profiler để biết CPU đang tính toán, chờ memory, chờ I/O hay đồng bộ.

**Bước 3 — Kiểm tra mẫu truy cập.** Đọc tuần tự hay ngẫu nhiên? Có pointer chasing? Có nhiều trường tải nhưng không dùng? Working set vượt cache?

**Bước 4 — Đưa ra giả thuyết.** Ví dụ chuyển AoS sang SoA sẽ giảm traffic vì kernel chỉ dùng hai trường; hoặc batch sẽ giảm số lần truy cập và overhead gọi.

**Bước 5 — Thay đổi nhỏ và đo lại.** Giữ cùng dữ liệu, cùng môi trường, xác nhận kết quả đúng và so sánh median/percentile.

**Bước 6 — Kiểm tra chi phí phụ.** Bố trí mới có làm tăng chi phí cập nhật, chuyển đổi dữ liệu, bộ nhớ, độ phức tạp hoặc latency ở đường khác không?

**Bước 7 — Giữ thay đổi khi có lợi ích thực.** Ghi lại workload, máy đo, số đo trước/sau và giới hạn áp dụng.

### Bằng chứng có thể tìm trong profiler

- Tỷ lệ cache miss ở L1/L2/LLC.
- DRAM bandwidth so với mức băng thông hệ thống có thể đạt.
- Cycles stalled do memory hoặc backend.
- Số lần tải/ghi và mức song song của memory request.
- Cache-line contention/coherence traffic.
- Phân bố local/remote NUMA access.
- Thời gian dành cho allocation, GC, lock và I/O.

Tên counter và cách diễn giải khác nhau giữa Intel, AMD, ARM và công cụ. Không nên lấy một counter đơn lẻ làm bằng chứng tuyệt đối; đối chiếu nhiều chỉ số và profile cấp ứng dụng.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| CPU có GHz cao thì mọi truy cập dữ liệu đều nhanh | Chờ cache miss hoặc DRAM có thể chiếm phần lớn thời gian |
| Băng thông cao đồng nghĩa latency thấp | Đây là hai đại lượng khác nhau |
| Mỗi cache miss đều đi tới DRAM | Miss ở L1 có thể được đáp ứng bởi L2 hoặc LLC |
| Đọc 4 byte chỉ tải đúng 4 byte | Phần cứng thường truyền theo cache line |
| Truy cập tuần tự và ngẫu nhiên cùng lượng byte sẽ mất thời gian như nhau | Locality, prefetch và MLP làm khác biệt lớn |
| SoA luôn nhanh hơn AoS | Phụ thuộc trường được dùng cùng nhau và mẫu cập nhật |
| Tăng số thread luôn tăng bandwidth | Memory controller và DRAM có thể bão hòa |
| Thêm prefetch luôn giảm latency | Prefetch sai hoặc quá sớm có thể lãng phí cache/băng thông |
| Padding mọi struct sẽ tăng hiệu năng | Padding tăng footprint và có thể làm locality xấu hơn |
| NUMA chỉ là vấn đề của lập trình kernel | Ứng dụng nhiều thread trên máy NUMA cũng có thể bị remote access |
| Benchmark mảng nhỏ phản ánh bandwidth DRAM | Dữ liệu có thể nằm trọn trong cache |
| Đạt thông số băng thông lý thuyết là điều mọi ứng dụng nên đạt | Mẫu truy cập, tính toán, đồng bộ và traffic thực tế giới hạn kết quả |

## 15. Bài tập thực hành

### Bài tập A — Phân biệt latency và bandwidth

Một benchmark đọc lần lượt 1 GiB mảng trong thời gian ngắn; benchmark khác đi theo chuỗi con trỏ ngẫu nhiên trên 1 GiB node. Giải thích vì sao hai phép đo có thể cho thông lượng rất khác dù cùng kích thước dữ liệu. Nêu cách báo kết quả cho từng benchmark.

**Tiêu chí đạt:** phân biệt throughput tuần tự với latency mỗi lần đọc phụ thuộc, và không dùng một kết quả thay cho kết quả kia.

### Bài tập B — Working set và cache

Viết một chương trình quét mảng số nguyên với kích thước tăng dần từ nhỏ đến lớn. Đo thời gian mỗi phần tử và vẽ/ghi nhận điểm thay đổi khi kích thước vượt các tầng cache. Giải thích vì sao các ranh giới thực tế không nhất thiết trùng hoàn toàn với dung lượng cache danh nghĩa.

**Tiêu chí đạt:** có warm-up, lặp đo, kiểm tra kết quả và ghi rõ môi trường.

### Bài tập C — AoS và SoA

Tạo dữ liệu particle với vị trí và vận tốc. Viết hai phiên bản cập nhật chỉ trường vị trí: một dùng AoS, một dùng SoA. Đo trên cùng số phần tử và so sánh thời gian, lượng dữ liệu đọc hữu ích, khả năng vectorization và chi phí chuyển đổi.

**Tiêu chí đạt:** không kết luận theo cảm tính; nêu rõ workload nào có thể hưởng lợi từ từng layout.

### Bài tập D — False sharing

Tạo hai thread tăng hai bộ đếm độc lập. Đặt hai biến cạnh nhau rồi thử phiên bản căn chỉnh/padding. Đo nhiều lần và kiểm tra kết quả đúng. Giải thích cache-line bouncing và vì sao kích thước căn chỉnh phải dựa trên nền tảng.

**Tiêu chí đạt:** phân biệt false sharing với hai thread cùng ghi một biến thật sự.

### Bài tập E — Batch và bandwidth

Một API xử lý 100.000 bản ghi. So sánh đọc/ghi từng bản ghi với các batch có kích thước khác nhau. Đo throughput, p95 latency, bộ nhớ cực đại và hành vi khi một batch có lỗi.

**Tiêu chí đạt:** giải thích được batch lớn có thể tăng throughput nhưng làm tăng latency hoặc footprint; xác định chính sách thành công từng phần/atomic batch.

## 16. Checklist tự đánh giá

- [ ] Phân biệt được latency, bandwidth, throughput và working set.
- [ ] Hiểu dữ liệu được truyền theo cache line và vai trò của cache hierarchy.
- [ ] Xác định được locality thời gian, locality không gian và pointer chasing.
- [ ] Phân biệt cache miss ở các tầng và không mặc định mọi miss đều đi DRAM.
- [ ] Hiểu memory-level parallelism và giới hạn của chuỗi truy cập phụ thuộc.
- [ ] Biết khi nào AoS, SoA hoặc AoSoA có thể phù hợp.
- [ ] Nhận diện false sharing, true sharing và remote NUMA access.
- [ ] Đánh giá batch theo cả throughput, latency, bộ nhớ và ngữ nghĩa lỗi.
- [ ] Benchmark tách latency khỏi bandwidth, có warm-up, lặp và kiểm tra kết quả.
- [ ] Mọi quyết định tối ưu đều có profiling hoặc số đo đại diện làm căn cứ.

## Kết luận

**Độ trễ** cho biết phải chờ bao lâu để nhận dữ liệu; **băng thông** cho biết có thể truyền bao nhiêu dữ liệu trong một đơn vị thời gian. CPU giảm chi phí truy cập bằng hệ phân cấp cache, tận dụng locality, prefetch và nhiều yêu cầu bộ nhớ độc lập. Nhưng truy cập ngẫu nhiên phụ thuộc, working set lớn, NUMA và false sharing có thể làm hiệu năng giảm mạnh dù thông số băng thông lý thuyết cao.

Tư duy hướng dữ liệu giúp ta tổ chức dữ liệu theo mẫu truy cập: dùng cấu trúc liên tục khi cần quét, cân nhắc SoA cho xử lý theo trường, batch để tăng locality và kiểm soát ownership để tránh tranh chấp. Hãy đo riêng latency và bandwidth, profile trên workload đại diện, rồi mới chọn tối ưu. Mục tiêu là cải thiện hiệu năng thực tế mà vẫn giữ hợp đồng dữ liệu và hành vi hệ thống dễ hiểu.
