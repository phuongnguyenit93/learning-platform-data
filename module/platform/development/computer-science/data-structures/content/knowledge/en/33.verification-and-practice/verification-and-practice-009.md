# Đếm phép so sánh, lần cấp phát và lượng bộ nhớ bên cạnh đo thời gian

Khi so sánh hai cấu trúc dữ liệu, chỉ đo thời gian chạy có thể dẫn đến kết luận sai. Một lần chạy nhanh hơn có thể do dữ liệu vừa nằm trong cache, do bộ cấp phát may mắn, hoặc do workload vô tình chứa nhiều trường hợp dễ. Ngược lại, một cấu trúc có số phép so sánh thấp hơn vẫn có thể chậm vì cấp phát nhiều nút, di chuyển nhiều byte hoặc gây cache miss.

Để hiểu nguyên nhân, hãy đo thời gian cùng với các đại lượng giải thích được chi phí: **số phép so sánh, số lần cấp phát, số byte được yêu cầu, lượng bộ nhớ đang dùng và mức đỉnh bộ nhớ**. Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, các phép đo này giúp kiểm chứng nhận định về độ phức tạp, bất biến và sự phù hợp của mảng, danh sách liên kết, bảng băm, cây và heap với workload thực tế.

## 1. Vì sao cần nhiều hơn một con số thời gian?

Thời gian là kết quả tổng hợp của nhiều thành phần:

\[
T \approx
C_{\text{cmp}}t_{\text{cmp}}
+ C_{\text{hash}}t_{\text{hash}}
+ A t_{\text{alloc}}
+ \frac{D_{\text{moved}}}{\text{bandwidth}}
+ T_{\text{cache}} + T_{\text{other}}.
\]

Trong đó:

- \(C_{\text{cmp}}\): số lần gọi phép so sánh khóa.
- \(C_{\text{hash}}\): số lần tính mã băm.
- \(A\): số yêu cầu cấp phát bộ nhớ thành công.
- \(D_{\text{moved}}\): lượng byte được sao chép hoặc di chuyển.
- Các \(t\) biểu diễn chi phí trung bình tương ứng; chúng thay đổi theo kiểu dữ liệu và phần cứng.

Đây là mô hình tư duy, không phải công thức dự đoán chính xác. Các thành phần có thể chồng lấp do CPU thực thi ngoài thứ tự, cache, prefetch và tối ưu của trình biên dịch. Mục đích là chỉ ra rằng cùng một độ phức tạp Big-O vẫn có thể có chi phí thực tế khác nhau.

Ví dụ, tìm kiếm trong vector đã sắp xếp và cây tìm kiếm cân bằng đều có số phép so sánh tăng theo \(O(\log N)\). Nhưng vector truy cập bộ nhớ liên tục, trong khi cây phải đi theo các con trỏ giữa những nút có thể nằm rải rác. Số lần so sánh tương tự không đảm bảo thời gian tương tự.

## 2. Những đại lượng nên ghi nhận

### 2.1. Phép so sánh

Đếm số lần gọi comparator cho biết thuật toán đã thực hiện bao nhiêu bước quyết định dựa trên thứ tự khóa. Đại lượng này hữu ích khi so sánh:

- Tìm kiếm tuyến tính với tìm kiếm nhị phân.
- Cây tìm kiếm với vector đã sắp xếp.
- Các cách xây heap hoặc sắp xếp.
- Số lần so sánh khi chèn, xóa và tái cân bằng.

Phải định nghĩa rõ một lần so sánh là gì. Với số nguyên, một phép so sánh thường có chi phí nhỏ và ổn định. Với chuỗi, một phép so sánh từ điển có thể dừng ở byte đầu tiên khác nhau hoặc phải đọc gần hết chuỗi. Vì vậy, có thể cần đo thêm số byte hoặc ký tự đã kiểm tra.

Với bảng băm, không nên chỉ đếm phép so sánh. Hãy ghi riêng:

- Số lần gọi hàm băm.
- Số lần gọi phép so sánh bằng nhau (equality).
- Số lần dò bucket hoặc probe nếu cấu trúc cho phép quan sát.

Một lần băm chuỗi dài có thể tốn nhiều công việc hơn một lần băm số nguyên. Một lần dò bảng có thể kiểm tra nhiều vị trí trước khi tìm thấy khóa hoặc xác định khóa không tồn tại.

### 2.2. Lần cấp phát và giải phóng

Số lần gọi allocator cho biết cấu trúc tạo bao nhiêu vùng nhớ riêng. Nó giúp nhận diện các thiết kế có cấp phát theo từng nút so với thiết kế gom dữ liệu thành một vùng lớn.

Nên ghi nhận ít nhất:

- Số lần cấp phát thành công.
- Tổng số byte được yêu cầu cấp phát.
- Số lần giải phóng.
- Số byte đang còn được cấp phát tại thời điểm đo.
- Mức byte đang cấp phát cao nhất trong một pha đo (peak live bytes).

Số lần cấp phát không đồng nghĩa số lần gọi hệ điều hành. Allocator có thể giữ một vùng lớn rồi chia thành nhiều khối nhỏ, hoặc tái sử dụng khối đã giải phóng. Ngược lại, một lần cấp phát lớn có thể yêu cầu hệ thống mở rộng heap hoặc ánh xạ thêm trang.

### 2.3. Bộ nhớ: size, capacity và footprint

Không có một con số duy nhất đại diện cho “bộ nhớ của cấu trúc”. Cần phân biệt:

| Đại lượng | Ý nghĩa |
|---|---|
| Payload | Bộ nhớ chứa giá trị logic của các phần tử |
| Size | Số phần tử hiện đang lưu |
| Capacity | Dung lượng đã dành sẵn, có thể lớn hơn size |
| Allocated bytes | Tổng byte mà allocator đã cấp cho container |
| Live bytes | Byte hiện còn được cấp phát tại thời điểm đo |
| Peak live bytes | Mức live bytes lớn nhất trong một pha |
| RSS | Bộ nhớ vật lý thường trú của toàn tiến trình theo hệ điều hành |

Ví dụ, vector có 1 triệu số nguyên 32 bit có payload khoảng 4 MB. Nếu capacity là 1,5 triệu phần tử, vùng lưu trữ của vector khoảng 6 MB, chưa tính đối tượng vector và các dữ liệu khác của tiến trình.

Một nút danh sách liên kết chứa một số nguyên 32 bit và hai con trỏ 64 bit cần ít nhất 20 byte dữ liệu trường. Căn chỉnh có thể làm kích thước nút thành 24 byte hoặc lớn hơn; allocator còn có metadata và phân mảnh. Do đó, danh sách có thể tốn bộ nhớ nhiều lần so với vector lưu cùng số giá trị.

RSS bao gồm nhiều thứ ngoài cấu trúc đang đo: stack, thư viện, code, allocator arena, các trang file-backed được ánh xạ và những đối tượng khác. Page cache của hệ điều hành là một khái niệm rộng hơn RSS của riêng tiến trình; không nên mặc định mọi dữ liệu nằm trong page cache đều được tính vào RSS. RSS hữu ích để đo tác động toàn tiến trình, nhưng khó quy toàn bộ cho một container nếu không cô lập phép đo.

### 2.4. Thời gian và thông lượng

Thời gian vẫn là chỉ số quan trọng, nhưng cần đo đúng:

- Dùng đồng hồ đơn điệu như std::chrono::steady_clock.
- Đo riêng xây dựng, truy vấn, cập nhật và duyệt; không gộp chúng nếu muốn biết pha nào tốn chi phí.
- Ghi nhận thời gian wall-clock và, khi cần, CPU time.
- Lặp lại nhiều lần, báo median và các phân vị như p90 hoặc p95; tránh kết luận từ một lần chạy.
- Tính thông lượng, chẳng hạn số truy vấn mỗi giây, nếu đó là mục tiêu của ứng dụng.

Độ trễ trung bình có thể che giấu các lần chậm bất thường. Với dịch vụ tương tác, p95 hoặc p99 có thể quan trọng hơn median.

## 3. Những gì cần đếm ở từng cấu trúc

| Cấu trúc | So sánh nên đếm | Cấp phát và bộ nhớ cần chú ý |
|---|---|---|
| Vector | So sánh khi tìm kiếm/sắp xếp | Số lần tăng capacity, byte vùng liên tục, byte phải di chuyển khi chèn |
| Danh sách liên kết | So sánh khi tìm nút | Thường một lần cấp phát mỗi nút; byte con trỏ, padding và metadata allocator |
| Bảng băm | Hash calls, equality checks, số probe | Bucket array, node hoặc slot, rehash, load factor và vùng dư |
| Cây cân bằng | Comparator calls khi tìm/chèn/xóa | Thường một node allocation mỗi phần tử; con trỏ và metadata cân bằng |
| Heap | So sánh khi sift-up/sift-down | Capacity của mảng nền, số lần mở rộng và byte di chuyển khi reallocate |
| B+ tree | So sánh trong nút và số trang đọc/ghi | Số trang/nút, mức lấp đầy, split/merge và bộ đệm trang |

Đại lượng cần đếm phụ thuộc câu hỏi. Nếu so sánh cấu trúc trong RAM, cache miss và byte di chuyển có thể quan trọng. Nếu dữ liệu nằm trên SSD, số trang đọc/ghi và mức truy cập tuần tự cần được đo thêm.

## 4. Đếm phép so sánh bằng comparator

Khi thuật toán nhận comparator, có thể bọc comparator để đếm số lần nó được gọi. Ví dụ sau dùng C++:

~~~cpp
#include <algorithm>
#include <cstddef>
#include <vector>

struct CountingLess {
    std::size_t* calls;

    bool operator()(int a, int b) const {
        ++(*calls);
        return a < b;
    }
};

int main() {
    std::vector<int> values{8, 2, 7, 1, 5, 3};
    std::size_t comparisons = 0;

    std::sort(values.begin(), values.end(),
              CountingLess{&comparisons});

    // comparisons là số lần comparator được gọi trong lần sort này.
}
~~~

Con số đếm phản ánh số lần thuật toán gọi comparator trong lần chạy cụ thể. Nó không phải số phép so sánh máy ở mọi tầng: trình biên dịch có thể tối ưu biểu thức bên trong comparator, còn một phép so sánh chuỗi có thể kiểm tra nhiều ký tự.

Nếu dùng comparator cho cây tìm kiếm, hãy đặt bộ đếm vào comparator được truyền cho cây. Để đo riêng pha truy vấn, ghi lại bộ đếm sau khi xây dựng rồi lấy hiệu trước và sau pha truy vấn. Không nên cộng chung so sánh lúc xây cây với so sánh lúc tìm khóa nếu mục tiêu là so sánh chi phí truy vấn.

## 5. Đếm lần cấp phát bằng allocator

Trong C++, container chuẩn cho phép truyền allocator. Một allocator đếm có thể ghi lại số yêu cầu và lượng byte mà container xin cấp. Ví dụ dưới đây minh họa allocator đơn giản cho benchmark một luồng:

~~~cpp
#include <algorithm>
#include <cstddef>
#include <memory>

struct AllocationStats {
    std::size_t calls = 0;
    std::size_t dealloc_calls = 0;
    std::size_t bytes_requested = 0;
    std::size_t live_bytes = 0;
    std::size_t peak_live_bytes = 0;
};

template<class T>
class CountingAllocator {
public:
    using value_type = T;

    AllocationStats* stats = nullptr;

    CountingAllocator() noexcept = default;
    explicit CountingAllocator(AllocationStats& s) noexcept
        : stats(&s) {}

    template<class U>
    CountingAllocator(const CountingAllocator<U>& other) noexcept
        : stats(other.stats) {}

    T* allocate(std::size_t n) {
        T* p = std::allocator<T>{}.allocate(n);
        if (stats) {
            const std::size_t bytes = n * sizeof(T);
            ++stats->calls;
            stats->bytes_requested += bytes;
            stats->live_bytes += bytes;
            stats->peak_live_bytes =
                std::max(stats->peak_live_bytes, stats->live_bytes);
        }
        return p;
    }

    void deallocate(T* p, std::size_t n) noexcept {
        if (stats) {
            ++stats->dealloc_calls;
            stats->live_bytes -= n * sizeof(T);
        }
        std::allocator<T>{}.deallocate(p, n);
    }

    template<class U>
    bool operator==(const CountingAllocator<U>& other) const noexcept {
        return stats == other.stats;
    }

    template<class U>
    bool operator!=(const CountingAllocator<U>& other) const noexcept {
        return !(*this == other);
    }

    template<class>
    friend class CountingAllocator;
};
~~~

Có thể truyền allocator này cho vector:

~~~cpp
#include <vector>

AllocationStats stats;
{
    std::vector<int, CountingAllocator<int>> values{
        CountingAllocator<int>{stats}
    };
    values.reserve(10000);
    for (int i = 0; i < 10000; ++i) {
        values.push_back(i);
    }

    // Đọc stats.calls, stats.bytes_requested,
    // stats.live_bytes và stats.peak_live_bytes tại đây.
}
// Sau khi values bị hủy, live_bytes trở về 0 nếu mọi khối
// cấp phát đều đi qua allocator này.
~~~

Với vector đã reserve đủ dung lượng, thường chỉ có một lần cấp phát vùng phần tử; nếu bỏ reserve, vector có thể cấp phát lại nhiều lần theo chiến lược tăng capacity của thư viện. Kết quả cụ thể không phải cam kết giống nhau giữa mọi implementation.

Allocator đếm ở trên chỉ theo dõi các yêu cầu đi qua allocator được truyền vào. Nó không tính đối tượng container, metadata nội bộ của allocator, phân mảnh, stack hoặc các cấp phát của thành phần khác. Đối với cây, allocator có thể được rebind sang kiểu node nội bộ; allocator có constructor chuyển đổi nên bộ đếm vẫn được giữ.

Đây là bộ đếm cho benchmark một luồng. Nếu nhiều luồng cùng dùng allocator, các bộ đếm cần atomic hoặc được tách theo luồng rồi cộng sau; việc thêm atomic vào từng lần cấp phát lại làm thay đổi chi phí đo.

## 6. Đo bộ nhớ của container như thế nào?

### 6.1. Vector

Với vector, cần ghi cả size() và capacity():

\[
\text{buffer bytes} \approx capacity \times sizeof(T).
\]

Đây là ước lượng vùng lưu phần tử, không bao gồm allocator metadata. Hai vector có cùng size nhưng capacity khác nhau có thể có footprint khác nhau.

Khi vector tăng capacity, nó thường cấp phát vùng mới, di chuyển hoặc sao chép phần tử rồi giải phóng vùng cũ. Để đánh giá, ghi lại số lần cấp phát, tổng byte được yêu cầu và tổng byte di chuyển. Gọi reserve trước có thể giảm cấp phát lặp, nhưng dự trữ quá nhiều làm tăng bộ nhớ giữ lại.

### 6.2. Danh sách liên kết và cây

Với danh sách và cây, sizeof(container) gần như không phản ánh dung lượng các node. Cần dùng allocator đếm hoặc ước lượng:

\[
\text{memory} \approx
N \times (\text{payload}+\text{links}+\text{metadata}+\text{padding}).
\]

Đây vẫn chỉ là ước lượng. Kích thước node thực tế phụ thuộc thư viện, kiến trúc, kiểu khóa và căn chỉnh.

### 6.3. Bảng băm

Ghi nhận size, bucket_count và load_factor. Bucket array có chi phí gần tỷ lệ với bucket_count; node hoặc slot chứa khóa và giá trị có chi phí riêng. Khi rehash, container có thể phải cấp vùng bucket mới và chuyển các phần tử sang bucket mới.

Hai bảng băm có cùng số phần tử nhưng load factor khác nhau có thể có bộ nhớ và số probe khác nhau. Load factor thấp thường giảm va chạm nhưng tốn nhiều bucket hơn.

### 6.4. Bộ nhớ đỉnh

Bộ nhớ đỉnh có thể lớn hơn bộ nhớ sau khi xây dựng. Ví dụ, vector đang tăng capacity có thể tạm thời giữ cả buffer cũ và buffer mới trong lúc chuyển dữ liệu. Rehash bảng băm cũng có thể cần bucket array cũ và mới cùng tồn tại trong một khoảng thời gian.

Nếu ứng dụng có giới hạn RAM, peak memory có thể quan trọng hơn footprint ổn định sau khi hoàn tất.

## 7. Tách pha benchmark và tránh làm sai phép đo

Một benchmark hữu ích cần tách ít nhất bốn pha:

| Pha | Việc đo |
|---|---|
| Build | Thời gian xây cấu trúc, so sánh, cấp phát, byte yêu cầu và peak memory |
| Query | Thời gian truy vấn, comparator/hash/equality calls, số kết quả |
| Update | Thời gian thêm/sửa/xóa, số cấp phát/giải phóng và byte di chuyển |
| Traverse | Thời gian duyệt, số phần tử xử lý và checksum kết quả |

Quy trình gợi ý:

1. Tạo dữ liệu đầu vào xác định bằng seed cố định. Lưu lại kích thước, phân bố khóa, tỷ lệ khóa trùng và tỷ lệ truy vấn hit/miss.
2. Dùng cùng một tập dữ liệu và cùng thứ tự thao tác khi so sánh các cấu trúc.
3. Chạy warm-up để thư viện, code và dữ liệu có cơ hội được nạp vào cache trước khi đo các lượt ổn định.
4. Đo riêng từng pha; reset bộ đếm trước mỗi pha và ghi nhận chênh lệch sau pha.
5. Chạy nhiều lần trong bản build tối ưu hóa; báo median, p95 hoặc khoảng biến thiên, không chỉ lần nhanh nhất.
6. Giữ kết quả truy vấn trong checksum hoặc xuất một giá trị tổng hợp sau vùng đo để trình biên dịch không loại bỏ công việc.
7. Không in log, cấp phát chuỗi báo cáo hoặc đọc tệp trong vòng lặp đang đo nếu đó không phải chi phí của workload cần đánh giá.
8. Ghi rõ CPU, RAM, hệ điều hành, compiler, cờ tối ưu, phiên bản thư viện và trạng thái cache.

**Không dùng bản chạy có instrumentation để kết luận thời gian production.** Mỗi lần tăng bộ đếm cũng tốn lệnh và có thể làm thay đổi cache. Hãy dùng một lượt chạy có bộ đếm để hiểu số thao tác, và một lượt chạy không instrumentation để đo thời gian thực tế. Nếu cần đo memory bằng allocator tùy chỉnh, hãy báo rõ allocator đó có thể làm thay đổi layout và hiệu năng.

Đối với benchmark đa luồng, ghi cả số luồng, cách chia dữ liệu, mức tranh chấp, throughput và độ trễ từng luồng. Bộ đếm toàn cục dùng atomic có thể trở thành điểm tranh chấp và làm sai lệch kết quả. Có thể dùng bộ đếm riêng theo luồng rồi cộng sau khi các luồng kết thúc.

## 8. Ví dụ so sánh workload tìm kiếm

Giả sử có \(N=1\,000\,000\) số nguyên khác nhau và thực hiện \(Q=10\,000\) truy vấn tìm khóa. Nếu truy vấn thành công và phân bố đều trên vector chưa sắp xếp, tìm kiếm tuyến tính cần trung bình xấp xỉ:

\[
\frac{N+1}{2} \approx 500\,000
\]

lần so sánh cho mỗi truy vấn, tức khoảng 5 tỷ lần so sánh cho 10.000 truy vấn.

Nếu vector đã sắp xếp, binary search cần khoảng 20 lần so sánh cho mỗi truy vấn ở kích thước này, tức xấp xỉ 200.000 lần so sánh cho cả lô. Tuy nhiên, cần tính chi phí sắp xếp ban đầu, khoảng \(O(N\log N)\), và chi phí chèn/xóa giữa vector.

Bảng băm có thể thực hiện tra cứu kỳ vọng gần \(O(1)\), nhưng cần ghi riêng số lần băm và equality checks. Cây cân bằng có \(O(\log N)\) phép so sánh mỗi truy vấn, đồng thời phải theo con trỏ giữa các node. Vector đã sắp xếp có thể cần ít byte metadata và locality tốt hơn, nhưng cập nhật có thể đắt.

Ví dụ này không kết luận một cấu trúc thắng mọi trường hợp. Nếu chỉ xây dữ liệu một lần rồi chạy hàng triệu truy vấn, chi phí sort có thể được phân bổ trên nhiều truy vấn. Nếu dữ liệu thay đổi liên tục, bảng băm hoặc cây có thể phù hợp hơn. Nếu cần truy vấn theo khoảng và duyệt theo thứ tự, vector đã sắp xếp hoặc cây có lợi thế so với bảng băm.

## 9. Đọc kết quả đo và giải thích nguyên nhân

Hãy đọc các chỉ số cùng nhau:

| Quan sát | Nguyên nhân có thể | Điều nên kiểm tra |
|---|---|---|
| So sánh ít nhưng thời gian cao | Cache miss, pointer chasing, khóa hoặc cấp phát đắt | Cache miss, layout, thời gian chờ |
| So sánh nhiều nhưng thời gian thấp | Dữ liệu liên tục, phép so sánh rẻ, vector hóa tốt | Bytes moved, cache locality |
| Cấp phát rất nhiều | Một node cho mỗi phần tử, cấp phát nhỏ lẻ | Allocator, pool, arena, cấu trúc dạng mảng |
| Tổng byte cấp phát cao nhưng live bytes thấp | Cấp phát/giải phóng lặp lại | Reuse buffer, reserve, object pooling |
| Peak memory cao | Reallocation hoặc rehash giữ hai vùng cùng lúc | Capacity, bucket growth, thời điểm giải phóng |
| Thời gian dao động lớn | Cache lạnh, lịch CPU, cấp phát hệ thống, tải nền | Warm-up, nhiều lần chạy, môi trường đo |
| Query nhanh nhưng build chậm | Cấu trúc cần sort hoặc xây nhiều chỉ mục | Số lần sử dụng sau build, bulk-build |

Đừng cố tối ưu một bộ đếm chỉ vì nó lớn. Nếu comparator rẻ và dữ liệu nằm trong cache, giảm vài phép so sánh có thể không đáng kể. Ngược lại, giảm một lần cấp phát nhỏ lẻ trên mỗi phần tử có thể cải thiện cả thời gian, bộ nhớ và phân mảnh.

## 10. Những giới hạn và lỗi thường gặp

- **Đồng nhất số lần allocator gọi với số lần gọi hệ điều hành.** Allocator có thể phục vụ nhiều yêu cầu từ một arena đã cấp trước.
- **Dùng sizeof(container) làm tổng bộ nhớ.** Con số đó thường chỉ là kích thước đối tượng container, không bao gồm vùng động.
- **Chỉ ghi tổng byte cấp phát.** Tổng byte tích lũy không phải bộ nhớ đang dùng; cần cả live bytes và peak live bytes.
- **Đếm comparator nhưng bỏ qua hash/equality.** Bảng băm không được mô tả đầy đủ bằng số phép so sánh thứ tự.
- **So sánh workload khác nhau.** Khóa trùng, tỷ lệ hit/miss và phân bố truy vấn làm thay đổi số thao tác.
- **Đo thời gian bằng bản instrumented.** Bộ đếm làm thay đổi workload và có thể làm kết quả chậm đi.
- **Chỉ báo trung bình.** Độ trễ đuôi và các lần rehash/reallocation có thể bị che khuất.
- **Bỏ qua chi phí xây dựng.** Một cấu trúc truy vấn nhanh có thể không phù hợp nếu phải xây lại thường xuyên.
- **Đo RSS rồi quy hết cho container.** RSS phản ánh toàn tiến trình, không chỉ đối tượng đang thử nghiệm.
- **Đặt kiểm thử thời gian cứng trong unit test.** Thời gian thay đổi theo máy, tải và môi trường; unit test nên kiểm tra tính đúng, benchmark riêng dùng để theo dõi hiệu năng.

## 11. Checklist cho một báo cáo benchmark

Một báo cáo có thể tái lập nên nêu:

1. Cấu trúc và implementation được so sánh.
2. Kích thước dữ liệu, kiểu khóa/giá trị, phân bố dữ liệu và seed.
3. Tỷ lệ build, query, update, traversal và hit/miss.
4. Số comparator calls, hash calls, equality checks và probe nếu đo được.
5. Số lần cấp phát/giải phóng, tổng byte cấp phát, live bytes và peak live bytes.
6. size, capacity, bucket_count, load factor hoặc số node/trang phù hợp với cấu trúc.
7. Thời gian từng pha, số lần lặp, median và phân vị.
8. Phần cứng, hệ điều hành, compiler, cờ tối ưu và allocator.
9. Những gì chưa đo được, ví dụ cache miss, byte di chuyển hoặc metadata allocator.
10. Kết luận gắn với workload cụ thể, không khái quát thành “cấu trúc A luôn nhanh hơn B”.

## 12. Ghi nhớ

Đo thời gian cho biết một workload hoàn thành nhanh hay chậm; đếm phép so sánh, hash, equality và probe giúp giải thích lượng công việc thuật toán; đếm cấp phát và byte bộ nhớ giúp hiểu chi phí quản lý dữ liệu. Cần phân biệt payload, capacity, live bytes, peak memory và RSS vì mỗi đại lượng trả lời một câu hỏi khác nhau.

Hãy tách build, query, update và traversal; dùng dữ liệu xác định; chạy nhiều lần; đo thời gian trong bản không instrumentation và đếm thao tác trong bản có instrumentation. So sánh phải giữ nguyên workload và nêu rõ giả định của cấu trúc.

Một báo cáo tốt không chỉ nói cấu trúc nào nhanh hơn. Nó giải thích cấu trúc đó thực hiện bao nhiêu công việc, cấp phát bao nhiêu bộ nhớ, giữ bao nhiêu dữ liệu ở đỉnh và vì sao những chi phí ấy phù hợp hoặc không phù hợp với workload đang xét.
