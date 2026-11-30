# Song song mức lệnh, SIMD, đa lõi và tính toán trên GPU

Một chương trình xử lý một triệu phần tử có thể chạy theo nhiều cách. CPU có thể tìm các lệnh độc lập để thực thi chồng lấp; một lệnh vector có thể cộng nhiều phần tử cùng lúc; nhiều lõi CPU có thể chia nhau các phần dữ liệu; GPU có thể chạy hàng nghìn luồng nhẹ trên một tập phép toán lớn. Các cách này đều khai thác tính song song, nhưng hoạt động ở những cấp khác nhau và có chi phí riêng.

**Song song mức lệnh (Instruction-Level Parallelism – ILP)** khai thác các lệnh độc lập bên trong một luồng. **SIMD (Single Instruction, Multiple Data)** áp dụng cùng một lệnh lên nhiều phần tử dữ liệu. **Đa lõi (multicore)** cho phép nhiều luồng phần mềm thực thi đồng thời trên các lõi CPU. **GPU computing** tận dụng số lượng lớn đơn vị thực thi và mô hình SIMT (Single Instruction, Multiple Threads) để xử lý nhiều phần tử theo nhóm.

Một ứng dụng hiện đại có thể dùng cả bốn cấp: CPU thực hiện ILP trong mỗi lõi, SIMD trong từng lõi, nhiều lõi chạy các luồng song song, rồi GPU xử lý một kernel dữ liệu lớn. Muốn tăng tốc hiệu quả, lập trình viên cần nhận diện phần việc có thể song song, tổ chức dữ liệu phù hợp, giảm đồng bộ và đo cả chi phí truyền dữ liệu. Bài học này kết nối các cơ chế đó với hiệu năng, khả năng mở rộng và những giới hạn thực tế của hệ thống máy tính.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ILP, SIMD, thread-level parallelism và SIMT/GPU computing.
2. Giải thích pipeline, superscalar, out-of-order execution, dependency và branch prediction.
3. Mô tả SIMD lanes, vector width và quá trình tự vector hóa của compiler.
4. Giải thích cách đa lõi thực thi nhiều luồng và vì sao cần đồng bộ dữ liệu dùng chung.
5. Nhận diện race condition, false sharing, chi phí cache coherence và NUMA.
6. Mô tả mô hình SIMT, warp/wavefront, divergence, occupancy và memory coalescing trên GPU.
7. Phân tích chi phí truyền dữ liệu giữa CPU và GPU cùng overhead khởi chạy kernel.
8. Tính speedup, efficiency và giới hạn theo Amdahl hoặc Gustafson.
9. Dùng mô hình Roofline ở mức khái niệm để phân biệt workload bị giới hạn bởi tính toán hay băng thông bộ nhớ.
10. Chọn cấp song song phù hợp và đề xuất cách đo hiệu năng.

## 1. Bốn cấp độ song song

### 1.1. Song song mức lệnh (ILP)

ILP tồn tại bên trong một luồng lệnh. Nếu hai lệnh không phụ thuộc dữ liệu và không xung đột tài nguyên, CPU có thể thực hiện chúng chồng lấp hoặc đồng thời trên các đơn vị thực thi khác nhau.

Ví dụ:

~~~c
a = x + y;
b = p * q;
c = a - 1;
~~~

Phép tính tạo a và phép tính tạo b độc lập; CPU có thể bắt đầu cả hai trước khi phép tính c sử dụng a hoàn tất. ILP được khai thác chủ yếu nhờ thiết kế vi kiến trúc CPU và khả năng compiler sắp xếp lệnh.

### 1.2. Song song dữ liệu (SIMD)

SIMD áp dụng một thao tác lên nhiều phần tử cùng lúc. Thay vì cộng từng cặp số theo từng lệnh scalar, CPU dùng một lệnh vector để cộng nhiều lane.

Ví dụ một vector 256 bit có thể chứa tám số nguyên 32 bit. Một lệnh cộng vector có thể cộng tám cặp số nguyên trong cùng thao tác kiến trúc.

### 1.3. Song song mức luồng (TLP) trên đa lõi

Thread-Level Parallelism (TLP) chia công việc thành nhiều luồng. Mỗi luồng có thể chạy trên một lõi CPU khác nhau. Ví dụ, một luồng xử lý các phần tử 0–999, một luồng xử lý 1000–1999.

TLP phù hợp khi công việc có thể chia thành các phần tương đối độc lập hoặc có thể phối hợp bằng cơ chế đồng bộ. Nếu các luồng thường xuyên chờ khóa hoặc tranh chấp cùng dữ liệu, lợi ích song song sẽ giảm.

### 1.4. GPU và SIMT

GPU thường tổ chức nhiều luồng phần mềm thành nhóm để thực thi trên các đơn vị xử lý song song. Trong mô hình SIMT, các luồng trong một nhóm thường thực hiện cùng một lệnh tại một thời điểm, nhưng có thể dùng dữ liệu và chỉ số khác nhau.

SIMT có nét giống SIMD, nhưng mô hình lập trình thể hiện nhiều luồng logic riêng. Phần cứng GPU gom và lập lịch các luồng theo nhóm, thường gọi là warp hoặc wavefront tùy kiến trúc.

### 1.5. So sánh nhanh

| Cấp song song | Đơn vị khai thác | Cơ chế điển hình | Ví dụ |
| --- | --- | --- | --- |
| ILP | Lệnh trong một luồng | Pipeline, superscalar, out-of-order | Hai phép cộng/nhân độc lập |
| SIMD | Nhiều phần tử trong một lệnh | Vector register và vector instruction | Cộng 8 số nguyên 32 bit |
| Multicore/TLP | Nhiều luồng | Scheduler, core, synchronization | Chia mảng cho 8 worker |
| GPU/SIMT | Nhiều luồng nhẹ theo nhóm | Warp/wavefront và nhiều execution lane | Nhân ma trận, xử lý ảnh |

Các cấp này có thể phối hợp. Một luồng CPU có thể chứa lệnh SIMD, chạy trên một lõi trong khi nhiều luồng khác chạy trên các lõi còn lại. GPU cũng có thể thực hiện nhiều lệnh vector nội bộ trong từng đơn vị thực thi.

## 2. Song song mức lệnh bên trong CPU

### 2.1. Instruction pipeline

CPU chia quá trình thực thi lệnh thành các giai đoạn, ví dụ:

1. **Fetch:** lấy lệnh từ bộ nhớ lệnh/cache.
2. **Decode:** giải mã lệnh và xác định thao tác cần thực hiện.
3. **Rename/Dispatch:** ánh xạ toán hạng và đưa lệnh vào các hàng đợi thực thi ở CPU có hỗ trợ out-of-order.
4. **Execute:** thực hiện phép toán trên đơn vị phù hợp.
5. **Writeback/Retire:** ghi kết quả và hoàn tất lệnh theo quy tắc kiến trúc.

Một lệnh có thể đang execute trong khi lệnh sau được decode. Pipeline giúp tăng số lệnh hoàn tất trong một khoảng thời gian; nó không nhất thiết làm giảm latency của một lệnh đơn lẻ.

~~~text
Pipeline 5 giai đoạn (mô hình minh họa)

Chu kỳ:   1       2       3       4       5       6       7
I1:      Fetch   Decode  Execute  Mem     Write
I2:              Fetch   Decode   Execute Mem     Write
I3:                      Fetch    Decode  Execute Mem     Write
I4:                               Fetch   Decode  Execute Mem
~~~

Đây là mô hình đơn giản để minh họa sự chồng lấp. CPU thực tế có thể có pipeline sâu hơn, nhiều pipeline song song, cache, branch prediction và nhiều đơn vị thực thi.

### 2.2. Superscalar

CPU **superscalar** có thể phát hành nhiều lệnh trong một chu kỳ nếu các lệnh đó độc lập và tài nguyên thực thi sẵn sàng. Một CPU có độ rộng phát hành bốn lệnh có khả năng phát hành tối đa bốn lệnh mỗi chu kỳ trong điều kiện lý tưởng.

Độ rộng phát hành không đồng nghĩa mọi chương trình đều đạt số lệnh đó. Dependency, branch, cache miss, giới hạn đơn vị thực thi và tài nguyên nội bộ có thể khiến số lệnh thực tế thấp hơn nhiều.

### 2.3. Out-of-order execution

CPU hỗ trợ **out-of-order execution (OoO)** có thể thực thi một lệnh độc lập phía sau trước khi một lệnh phía trước hoàn tất, miễn là kết quả kiến trúc cuối cùng vẫn tuân theo quy tắc quan sát được của ISA.

Ví dụ:

~~~text
I1: Load R1, [A]       ; có thể phải chờ cache miss
I2: Add  R2, R3, R4    ; độc lập với I1
I3: Mul  R5, R6, R7    ; độc lập với I1 và I2
I4: Add  R8, R1, R9    ; phụ thuộc kết quả I1
~~~

Trong lúc I1 chờ dữ liệu, CPU có thể thực hiện I2 và I3. I4 phải chờ R1. Khi hoàn tất, kết quả thường được retire theo thứ tự kiến trúc để duy trì hành vi đúng của chương trình.

### 2.4. Dependency và hazard

ILP bị giới hạn bởi quan hệ phụ thuộc giữa các lệnh:

- **RAW (Read After Write):** lệnh sau đọc giá trị mà lệnh trước phải ghi. Đây là phụ thuộc dữ liệu thực.
- **WAR (Write After Read):** lệnh sau ghi vào vị trí mà lệnh trước cần đọc.
- **WAW (Write After Write):** hai lệnh ghi cùng vị trí theo thứ tự cần bảo toàn.

Register renaming có thể loại bỏ một số phụ thuộc tên kiểu WAR/WAW bằng cách dùng thanh ghi vật lý khác nhau, nhưng không loại bỏ phụ thuộc dữ liệu RAW thực.

Các hazard khác:

- **Structural hazard:** nhiều lệnh cùng cần một tài nguyên phần cứng tại một thời điểm.
- **Data hazard:** lệnh cần kết quả chưa sẵn sàng.
- **Control hazard:** CPU chưa biết chắc nhánh tiếp theo sẽ đi theo hướng nào.

### 2.5. Branch prediction và speculative execution

Nhánh điều kiện làm CPU khó biết lệnh tiếp theo trước khi điều kiện được tính xong. **Branch predictor** dự đoán hướng nhánh dựa trên lịch sử. CPU có thể thực hiện suy đoán (speculative execution) để giữ pipeline bận.

Nếu dự đoán đúng, công việc đã thực hiện có thể được giữ lại và retire. Nếu dự đoán sai, CPU loại bỏ kết quả suy đoán chưa được commit và chuyển sang đường thực thi đúng. Chi phí dự đoán sai có thể là nhiều chu kỳ pipeline bị mất.

Ví dụ vòng lặp có điều kiện dữ liệu khó đoán có thể làm branch misprediction tăng. Compiler có thể dùng if-conversion hoặc vector mask trong một số trường hợp, nhưng biến đổi phải giữ đúng semantics.

### 2.6. Giới hạn ILP

Một luồng có thể chứa nhiều lệnh nhưng không phải mọi lệnh đều độc lập. ILP bị giới hạn bởi:

- Chuỗi phụ thuộc dữ liệu.
- Nhánh khó dự đoán.
- Cache miss và độ trễ bộ nhớ.
- Giới hạn số đơn vị thực thi.
- Độ rộng decode/issue/retire.
- Register pressure và hàng đợi lệnh.
- Tài nguyên chia sẻ trong CPU.

Compiler và CPU cùng khai thác ILP, nhưng không thể tạo song song tùy ý khi chương trình có phụ thuộc thực.

## 3. SIMD: một lệnh, nhiều dữ liệu

### 3.1. Vector lanes

SIMD dùng thanh ghi vector chứa nhiều phần tử. Một lệnh vector áp dụng cùng phép toán cho từng lane.

Ví dụ vector 256 bit:

~~~text
256-bit vector register
┌────────┬────────┬────────┬────────┬────────┬────────┬────────┬────────┐
│ int32  │ int32  │ int32  │ int32  │ int32  │ int32  │ int32  │ int32  │
│ lane 0 │ lane 1 │ lane 2 │ lane 3 │ lane 4 │ lane 5 │ lane 6 │ lane 7 │
└────────┴────────┴────────┴────────┴────────┴────────┴────────┴────────┘

Vector add:
A[0..7] + B[0..7] → C[0..7]
~~~

Nếu phần tử có 32 bit, vector 256 bit chứa tám phần tử. Với phần tử 64 bit, nó chứa bốn phần tử. Số lane phụ thuộc vector width và kiểu dữ liệu.

### 3.2. ISA SIMD phổ biến

Một số tập lệnh vector thường gặp:

- **x86 SSE:** vector 128 bit.
- **x86 AVX/AVX2:** vector 256 bit cho nhiều kiểu dữ liệu.
- **x86 AVX-512:** vector 512 bit trên CPU hỗ trợ.
- **ARM NEON:** SIMD 128 bit trên nhiều CPU ARM.
- **ARM SVE/SVE2:** vector length có thể thay đổi theo triển khai.
- **RISC-V Vector Extension:** mô hình vector với độ dài vector phụ thuộc phần cứng.

Không phải CPU nào cũng hỗ trợ mọi ISA. Chương trình cần được biên dịch cho tập lệnh đích phù hợp hoặc dùng runtime dispatch để chọn đường mã theo khả năng CPU. Dùng lệnh AVX-512 trên CPU không hỗ trợ có thể khiến chương trình lỗi lệnh không hợp lệ.

### 3.3. Scalar loop và vector loop

Mã scalar:

~~~c
void add_scalar(const float *a, const float *b, float *c, int n) {
    for (int i = 0; i < n; ++i) {
        c[i] = a[i] + b[i];
    }
}
~~~

Về mặt logic, vòng lặp xử lý từng phần tử. Compiler có thể tự vector hóa nếu chứng minh được các lần lặp độc lập, con trỏ không alias theo cách cản trở tối ưu và điều kiện kiểu dữ liệu phù hợp.

Một lệnh vector có thể xử lý nhiều phần tử liên tiếp; phần dư cuối mảng được xử lý bằng scalar loop hoặc masked vector operation.

### 3.4. Auto-vectorization của compiler

Compiler có thể vector hóa vòng lặp khi:

- Các lần lặp độc lập hoặc dependency được chứng minh an toàn.
- Dữ liệu có kiểu và layout phù hợp.
- Không có aliasing không được kiểm soát.
- Chi phí vectorization có lợi với kích thước vòng lặp.
- ISA đích hỗ trợ thao tác cần thiết.

Ví dụ GCC có thể báo thông tin vectorization:

~~~sh
gcc -O3 -march=native -fopt-info-vec-optimized -c vector.c
~~~

Tùy compiler, tùy chọn chẩn đoán khác nhau. Clang có các tùy chọn loop-vectorize remarks. Việc compiler báo đã vector hóa không bảo đảm chương trình nhanh hơn trong mọi workload; cần đo thực tế.

### 3.5. Ví dụ AVX2 bằng intrinsic

Ví dụ sau cộng tám số nguyên 32 bit trong mỗi lần lặp. Nó yêu cầu CPU hỗ trợ AVX2 và được biên dịch với cờ phù hợp.

~~~c
#include <immintrin.h>
#include <stddef.h>
#include <stdint.h>

void add_i32_avx2(const int32_t *a,
                  const int32_t *b,
                  int32_t *c,
                  size_t n) {
    size_t i = 0;

    for (; i + 8 <= n; i += 8) {
        __m256i va = _mm256_loadu_si256((const __m256i *)(a + i));
        __m256i vb = _mm256_loadu_si256((const __m256i *)(b + i));
        __m256i vc = _mm256_add_epi32(va, vb);
        _mm256_storeu_si256((__m256i *)(c + i), vc);
    }

    for (; i < n; ++i) {
        c[i] = a[i] + b[i];
    }
}
~~~

Biên dịch trên môi trường GCC/Clang x86 có AVX2:

~~~sh
gcc -O3 -mavx2 -c vector_avx2.c
~~~

- Mỗi vector 256 bit chứa tám lane 32 bit.
- Các hàm loadu/storeu không yêu cầu địa chỉ căn chỉnh 32 byte, dù căn chỉnh phù hợp có thể hữu ích tùy CPU.
- Vòng lặp cuối xử lý số phần tử không đủ một vector.
- Phép cộng số nguyên vector có semantics theo bit-width; tràn số có dấu trong C vẫn cần được xem xét theo quy tắc ngôn ngữ khi viết phiên bản scalar tương đương.

Intrinsic cho phép lập trình viên kiểm soát rõ lệnh vector, nhưng làm mã phụ thuộc ISA. Với ứng dụng đa nền tảng, nên cân nhắc auto-vectorization, thư viện vector portable hoặc runtime dispatch.

### 3.6. SIMD không phải lúc nào cũng nhanh hơn

SIMD có thể không giúp nhiều nếu:

- Vòng lặp bị giới hạn bởi băng thông bộ nhớ thay vì năng lực tính toán.
- Dữ liệu không liên tục hoặc truy cập ngẫu nhiên.
- Có dependency giữa các phần tử.
- Có nhiều nhánh phân kỳ và khó chuyển thành mask.
- Chi phí chuẩn bị/đóng gói dữ liệu lớn hơn lợi ích.
- Vector width lớn làm tăng register pressure hoặc giảm tần số hoạt động trên một số CPU.

SIMD tăng lượng công việc trên mỗi lệnh, nhưng vẫn cần dữ liệu được nạp và lưu. Tối ưu tính toán mà không tối ưu truy cập bộ nhớ có thể không cải thiện thời gian tổng thể.

## 4. Song song đa lõi và đa luồng

### 4.1. Chia công việc thành các phần

Trên CPU đa lõi, hệ điều hành có thể lập lịch nhiều luồng cùng chạy. Một cách phổ biến là chia mảng thành các đoạn:

~~~text
Mảng có 16 phần tử

Thread 0: [0 1 2 3]
Thread 1: [4 5 6 7]
Thread 2: [8 9 10 11]
Thread 3: [12 13 14 15]

Mỗi luồng xử lý một đoạn độc lập.
~~~

Nếu các phần độc lập và dữ liệu được phân phối hợp lý, thời gian xử lý có thể giảm khi thêm lõi. Nhưng phải tính chi phí tạo luồng, chia việc, đồng bộ, cache miss và kết hợp kết quả.

### 4.2. Data parallelism và task parallelism

- **Data parallelism:** nhiều luồng thực hiện cùng thao tác trên các phần dữ liệu khác nhau, ví dụ xử lý ảnh theo tile.
- **Task parallelism:** các luồng thực hiện các công việc khác nhau, ví dụ một luồng đọc dữ liệu, một luồng giải mã và một luồng ghi kết quả.

Data parallelism thường dễ chia đều khi mỗi phần tử có chi phí tương tự. Task parallelism phù hợp pipeline hoặc hệ thống có các giai đoạn công việc khác nhau, nhưng cân bằng tải và đồng bộ có thể phức tạp hơn.

### 4.3. OpenMP: song song hóa vòng lặp

OpenMP cung cấp chỉ thị để compiler/runtime tạo nhóm luồng và chia công việc. Ví dụ tính tổng mảng:

~~~c
#include <omp.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    const int n = 1000000;
    double *values = malloc((size_t)n * sizeof(*values));
    if (values == NULL) {
        return 1;
    }

    for (int i = 0; i < n; ++i) {
        values[i] = 1.0;
    }

    double sum = 0.0;

    #pragma omp parallel for reduction(+:sum) schedule(static)
    for (int i = 0; i < n; ++i) {
        sum += values[i];
    }

    printf("sum = %.0f\n", sum);
    free(values);
    return 0;
}
~~~

Biên dịch với GCC:

~~~sh
gcc -O2 -fopenmp sum.c -o sum
~~~

- parallel for tạo vùng song song và chia các iteration giữa các luồng.
- reduction(+:sum) tạo giá trị tổng cục bộ cho các luồng rồi kết hợp, tránh nhiều luồng ghi đồng thời vào cùng biến sum.
- schedule(static) chia iteration theo lịch tĩnh; các kiểu schedule khác phù hợp workload có thời gian mỗi iteration không đều.

Ví dụ giả định dữ liệu đủ lớn để bù overhead tạo và đồng bộ luồng. Với mảng nhỏ, phiên bản tuần tự có thể nhanh hơn.

### 4.4. Race condition và đồng bộ

Khi nhiều luồng truy cập cùng dữ liệu, cần xác định quyền đọc/ghi. Nếu nhiều luồng cập nhật một biến mà không đồng bộ, kết quả có thể phụ thuộc thứ tự thực thi.

Ví dụ lỗi:

~~~c
long counter = 0;

void worker(void) {
    for (int i = 0; i < 100000; ++i) {
        counter++;
    }
}
~~~

Nếu nhiều luồng gọi worker, thao tác counter++ không tự động là một thao tác nguyên tử. Nó có thể gồm đọc, cộng và ghi; cập nhật của luồng này có thể ghi đè cập nhật của luồng khác.

Các giải pháp gồm:

- Mutex để bảo vệ vùng dữ liệu dùng chung.
- Atomic operation cho cập nhật đơn giản.
- Reduction để kết hợp kết quả cục bộ.
- Message passing để giảm chia sẻ trạng thái.
- Chia ownership để mỗi luồng ghi vùng dữ liệu riêng.

Đồng bộ quá nhiều có thể làm luồng chờ nhau, giảm song song. Cần giữ critical section ngắn và tránh khóa toàn cục trên đường xử lý nóng.

### 4.5. False sharing

**False sharing** xảy ra khi các luồng cập nhật các biến khác nhau nhưng các biến nằm trên cùng cache line. Giao thức cache coherence phải chuyển quyền sở hữu cache line giữa các lõi dù về mặt logic các luồng không chia sẻ cùng biến.

Ví dụ hai bộ đếm độc lập đặt cạnh nhau trong bộ nhớ có thể cùng nằm trong một cache line. Mỗi lõi ghi bộ đếm riêng nhưng cache line bị ping-pong giữa các lõi, làm hiệu năng giảm.

Cách giảm false sharing:

- Gom dữ liệu theo luồng hoặc theo lõi.
- Căn chỉnh/padding các cấu trúc nóng theo cache line khi đo đạc chứng minh cần thiết.
- Dùng reduction hoặc tổng hợp theo lô thay vì cập nhật biến chung liên tục.
- Tránh thêm padding tràn lan vì nó tăng dung lượng và áp lực cache.

Kích thước cache line phụ thuộc kiến trúc; không giả định mọi CPU đều dùng cùng một giá trị.

### 4.6. Cache coherence và memory consistency

Cache coherence bảo đảm các lõi phối hợp bản sao cache của cùng địa chỉ theo giao thức phần cứng. Nhưng nó không có nghĩa mọi thao tác bộ nhớ của nhiều luồng luôn được quan sát theo một thứ tự trực giác.

**Memory consistency model** quy định thứ tự đọc/ghi mà phần mềm có thể quan sát. Ngôn ngữ lập trình và kiến trúc có thể cho phép reorder; ứng dụng cần dùng atomic, mutex và memory ordering đúng để tạo quan hệ đồng bộ.

Vì vậy, cache coherence không thay thế mutex hoặc atomic. Một chương trình không có data race theo mô hình ngôn ngữ vẫn cần tuân thủ giao thức đồng bộ để bảo đảm tính đúng.

### 4.7. NUMA và vị trí dữ liệu

Trong hệ thống nhiều socket hoặc NUMA, mỗi CPU có vùng RAM gần nó. Truy cập bộ nhớ local thường có độ trễ thấp hơn truy cập RAM remote qua interconnect.

Nếu luồng chạy trên socket 0 nhưng phần lớn dữ liệu được cấp phát trên socket 1, hiệu năng có thể giảm do truy cập remote và tranh chấp liên kết. Chính sách first-touch, affinity và phân vùng dữ liệu có thể giúp đặt dữ liệu gần luồng xử lý.

## 5. GPU computing và mô hình SIMT

### 5.1. CPU và GPU được tối ưu cho kiểu công việc khác nhau

CPU thường có ít lõi mạnh hơn, cache lớn và cơ chế điều khiển phức tạp để xử lý nhiều loại nhánh, độ trễ thấp và workload tuần tự. GPU thường có rất nhiều đơn vị thực thi, được tổ chức để duy trì throughput cao trên số lượng lớn luồng.

| Đặc điểm | CPU | GPU |
| --- | --- | --- |
| Mục tiêu thiết kế | Latency thấp và hiệu năng tổng quát | Throughput cao trên nhiều phần tử |
| Đơn vị thực thi | Ít lõi mạnh, mỗi lõi có cơ chế điều khiển phức tạp | Nhiều đơn vị xử lý/nhóm thực thi |
| Điều khiển nhánh | Linh hoạt cho luồng điều khiển phức tạp | Hiệu quả nhất khi các luồng trong nhóm đi cùng nhánh |
| Bộ nhớ | Cache phân cấp lớn, bộ nhớ hệ thống | Nhiều loại bộ nhớ với băng thông cao và đặc tính riêng |
| Workload phù hợp | Logic tuần tự, tác vụ đa dạng, điều phối | Ma trận, vector, ảnh, mô phỏng và xử lý dữ liệu song song lớn |

Đây là xu hướng tổng quát, không phải ranh giới tuyệt đối. CPU cũng có vector unit; GPU cũng có cache và cơ chế xử lý nhánh; một số CPU có nhiều lõi và GPU có thể chạy workload tổng quát.

### 5.2. SIMT, warp và wavefront

Trong mô hình SIMT, lập trình viên tạo nhiều luồng logic. GPU gom các luồng thành nhóm thực thi, thường gọi là warp trên một số kiến trúc NVIDIA hoặc wavefront trên một số kiến trúc AMD.

Các luồng trong nhóm thường thực hiện cùng lệnh trên dữ liệu riêng. Phần cứng quản lý trạng thái luồng và lập lịch nhóm để che giấu độ trễ bộ nhớ: khi một nhóm chờ dữ liệu, nhóm khác có thể được chạy.

Kích thước warp/wavefront và chi tiết thực thi phụ thuộc kiến trúc, không nên giả định một con số chung cho mọi GPU.

### 5.3. Divergence

Nếu các luồng trong cùng warp đi theo các nhánh khác nhau, GPU có thể phải thực thi từng đường nhánh với mask phù hợp. Điều này gọi là **branch divergence**.

Ví dụ:

~~~c
if (thread_id % 2 == 0) {
    result[thread_id] = expensive_a();
} else {
    result[thread_id] = expensive_b();
}
~~~

Nếu các luồng trong một warp chia đều hai nhánh, phần cứng có thể thực thi đường A cho nhóm lane tương ứng rồi đường B cho các lane còn lại. Trong thời gian đó, một số lane không hoạt động. Hiệu quả giảm so với trường hợp cả warp đi cùng nhánh.

Không phải mọi nhánh đều gây chi phí lớn. Nếu các luồng trong warp cùng chọn một hướng, hoặc compiler chuyển điều kiện thành predication phù hợp, divergence có thể thấp.

### 5.4. Memory coalescing

GPU đạt hiệu năng bộ nhớ tốt khi các luồng trong warp truy cập các địa chỉ gần nhau và có thể được gộp thành ít giao dịch bộ nhớ hơn. Đây là **memory coalescing**.

~~~text
Truy cập coalesced (minh họa):
Thread 0 -> A[0]
Thread 1 -> A[1]
Thread 2 -> A[2]
Thread 3 -> A[3]
... địa chỉ liên tiếp

Truy cập phân tán:
Thread 0 -> A[0]
Thread 1 -> A[1024]
Thread 2 -> A[2048]
Thread 3 -> A[3072]
... nhiều vùng cách xa
~~~

Truy cập coalesced thường sử dụng băng thông tốt hơn. Truy cập phân tán có thể tạo nhiều transaction nhỏ hoặc giao dịch không hiệu quả. Cách tối ưu phụ thuộc kích thước transaction, cache, kiểu dữ liệu và kiến trúc GPU.

### 5.5. Occupancy

**Occupancy** là tỷ lệ số warp đang hoạt động trên một multiprocessor so với số warp tối đa mà phần cứng có thể hỗ trợ tại thời điểm đó.

Occupancy bị giới hạn bởi:

- Số thanh ghi mỗi thread và tổng register file.
- Dung lượng shared memory mỗi block.
- Số thread/block.
- Giới hạn số block/warp của multiprocessor.
- Các ràng buộc phần cứng khác.

Occupancy cao có thể giúp GPU che giấu latency, nhưng không phải lúc nào cũng tối đa hóa hiệu năng. Một kernel có occupancy thấp vẫn có thể nhanh nếu dùng tài nguyên hiệu quả và có đủ instruction-level parallelism. Tối ưu occupancy mà làm tăng spill register hoặc tăng công việc không cần thiết có thể khiến chương trình chậm hơn.

### 5.6. Shared memory và phân vùng dữ liệu

Một số GPU cung cấp shared memory ở cấp block, cho phép các thread trong cùng block chia sẻ dữ liệu với latency thấp hơn so với global memory trong nhiều trường hợp. Shared memory hữu ích khi nhiều thread tái sử dụng cùng tile dữ liệu, chẳng hạn phép nhân ma trận.

Tuy nhiên, shared memory có dung lượng hữu hạn và cần đồng bộ trong block. Nếu nhiều thread truy cập cùng bank theo mẫu xung đột, bank conflict có thể làm giảm thông lượng. Cần thiết kế tile, layout và đồng bộ phù hợp với kiến trúc.

## 6. Đường đi dữ liệu giữa CPU và GPU

### 6.1. Host và device memory

Trong mô hình GPU rời thông thường:

- **Host:** CPU và RAM hệ thống.
- **Device:** GPU và bộ nhớ riêng của GPU, thường gọi là device memory/VRAM.

Ứng dụng thường cấp phát buffer ở cả hai phía, sao chép dữ liệu từ host sang device, chạy kernel trên GPU rồi sao chép kết quả về host.

~~~text
RAM hệ thống (Host)
      │
      │ H2D copy
      ▼
Bộ nhớ GPU (Device)
      │
      │ GPU kernel đọc/tính/ghi
      ▼
Bộ nhớ GPU (Device)
      │
      │ D2H copy
      ▼
RAM hệ thống (Host)
~~~

Liên kết giữa CPU và GPU có thể là PCIe, NVLink hoặc interconnect khác tùy nền tảng. Chi phí truyền dữ liệu có thể lớn so với thời gian kernel, đặc biệt khi dữ liệu nhỏ hoặc chỉ xử lý một lần.

### 6.2. Kernel launch overhead

Khởi chạy kernel có overhead để runtime/driver thiết lập công việc và đưa lệnh tới GPU. Nếu kernel chỉ thực hiện vài phép toán trên ít phần tử, overhead có thể lớn hơn thời gian tính toán.

Một cách cải thiện là gom nhiều công việc nhỏ thành kernel lớn hơn, tái sử dụng dữ liệu trên GPU hoặc dùng batching. Nhưng gom quá nhiều có thể tăng bộ nhớ tạm, latency và độ phức tạp.

### 6.3. Pinned memory và asynchronous copy

Một số runtime hỗ trợ pinned/page-locked host memory để tăng hiệu quả truyền dữ liệu và cho phép copy bất đồng bộ với điều kiện phù hợp. Pinned memory không bị hệ điều hành di chuyển/paging theo cách thông thường trong thời gian được pin, vì vậy dùng quá nhiều có thể làm giảm linh hoạt quản lý RAM.

Asynchronous copy và stream cho phép chồng lấp copy với tính toán khi phần cứng và dependency cho phép. Muốn overlap hiệu quả, cần buffer riêng, quản lý lifetime và đồng bộ đúng thời điểm.

### 6.4. Unified/managed memory

Một số nền tảng cung cấp unified hoặc managed memory, cho phép CPU và GPU truy cập không gian bộ nhớ được quản lý thống nhất hơn. Runtime có thể di chuyển trang hoặc đồng bộ quyền truy cập giữa các thiết bị.

Điều này đơn giản hóa lập trình, nhưng không loại bỏ chi phí di chuyển dữ liệu hoặc page fault giữa CPU/GPU. Hiệu năng vẫn phụ thuộc locality, truy cập và chính sách runtime.

## 7. Ví dụ CUDA: cộng hai vector

Ví dụ dưới đây minh họa cấu trúc cơ bản của một chương trình CUDA. Mỗi thread xử lý một phần tử; block và grid tạo ra nhiều thread để xử lý toàn mảng.

~~~cuda
#include <cuda_runtime.h>
#include <stdio.h>
#include <stdlib.h>

#define CUDA_CHECK(call) do {                                      \
    cudaError_t err = (call);                                      \
    if (err != cudaSuccess) {                                      \
        fprintf(stderr, "CUDA error: %s\n", cudaGetErrorString(err)); \
        exit(EXIT_FAILURE);                                        \
    }                                                              \
} while (0)

__global__ void vector_add(const float *a,
                           const float *b,
                           float *c,
                           int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i < n) {
        c[i] = a[i] + b[i];
    }
}

int main(void) {
    const int n = 1 << 20;
    const size_t bytes = (size_t)n * sizeof(float);

    float *h_a = (float *)malloc(bytes);
    float *h_b = (float *)malloc(bytes);
    float *h_c = (float *)malloc(bytes);

    if (!h_a || !h_b || !h_c) {
        fprintf(stderr, "Host allocation failed\n");
        return 1;
    }

    for (int i = 0; i < n; ++i) {
        h_a[i] = (float)i;
        h_b[i] = 2.0f * (float)i;
    }

    float *d_a = NULL;
    float *d_b = NULL;
    float *d_c = NULL;

    CUDA_CHECK(cudaMalloc((void **)&d_a, bytes));
    CUDA_CHECK(cudaMalloc((void **)&d_b, bytes));
    CUDA_CHECK(cudaMalloc((void **)&d_c, bytes));

    CUDA_CHECK(cudaMemcpy(d_a, h_a, bytes, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d_b, h_b, bytes, cudaMemcpyHostToDevice));

    const int threads_per_block = 256;
    const int blocks = (n + threads_per_block - 1) / threads_per_block;

    vector_add<<<blocks, threads_per_block>>>(d_a, d_b, d_c, n);
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaDeviceSynchronize());

    CUDA_CHECK(cudaMemcpy(h_c, d_c, bytes, cudaMemcpyDeviceToHost));

    printf("c[10] = %.1f\n", h_c[10]);

    CUDA_CHECK(cudaFree(d_a));
    CUDA_CHECK(cudaFree(d_b));
    CUDA_CHECK(cudaFree(d_c));

    free(h_a);
    free(h_b);
    free(h_c);
    return 0;
}
~~~

Biên dịch bằng CUDA compiler trong môi trường đã cài CUDA Toolkit:

~~~sh
nvcc vector_add.cu -o vector_add
./vector_add
~~~

Kết quả kiểm tra mẫu:

~~~text
c[10] = 30.0
~~~

Giải thích:

- Kernel vector_add được gọi với grid gồm nhiều block, mỗi block có 256 thread.
- threadIdx.x là chỉ số thread trong block; blockIdx.x là chỉ số block trong grid.
- Công thức tính i tạo chỉ số toàn cục.
- Điều kiện i < n bảo vệ phần tử cuối khi số phần tử không chia hết kích thước block.
- Dữ liệu được sao chép H2D trước kernel và D2H sau khi kernel hoàn tất.
- cudaDeviceSynchronize chờ kernel hoàn tất và giúp phát hiện lỗi thực thi bất đồng bộ.

Ví dụ dùng cấp phát và copy đồng bộ để dễ hiểu. Ứng dụng sản xuất cần cân nhắc stream, pinned memory, tái sử dụng buffer và kiểm tra chi phí copy. Không phải bài toán nào cũng nhanh hơn khi chuyển sang GPU.

## 8. Đo hiệu năng song song

### 8.1. Speedup

**Speedup** cho biết chương trình nhanh hơn bao nhiêu lần so với phiên bản tham chiếu:

\[
S(p)=\frac{T(1)}{T(p)}
\]

Trong đó \(T(1)\) là thời gian chạy tuần tự hoặc baseline được chọn, còn \(T(p)\) là thời gian chạy với p đơn vị xử lý. Cần dùng cùng workload và cách đo nhất quán.

Nếu chương trình mất 10 giây trên một lõi và 3 giây trên bốn lõi:

\[
S(4)=\frac{10}{3}\approx 3{,}33
\]

Đây là speedup 3,33 lần, thấp hơn mức lý tưởng 4 lần.

### 8.2. Parallel efficiency

\[
E(p)=\frac{S(p)}{p}
\]

Với ví dụ trên:

\[
E(4)=\frac{3{,}33}{4}\approx 0{,}833=83{,}3\%
\]

Efficiency cho biết mức sử dụng hiệu quả tương đối của p đơn vị xử lý theo mô hình speedup. Nó không phải phần trăm CPU utilization.

### 8.3. Amdahl's Law

Amdahl's Law mô tả giới hạn speedup khi một phần chương trình không thể song song hóa:

\[
S(p)=\frac{1}{(1-f)+\frac{f}{p}}
\]

Trong đó f là tỷ lệ thời gian có thể song song hóa, còn \(1-f\) là phần tuần tự.

Nếu 90% chương trình có thể song song hóa và dùng 8 lõi:

\[
S(8)=\frac{1}{0{,}1+\frac{0{,}9}{8}}
\approx 4{,}71
\]

Dù có 8 lõi, speedup tối đa theo giả định này chỉ khoảng 4,71 lần. Khi p tiến tới vô hạn, giới hạn là:

\[
S_{\max}=\frac{1}{1-f}
\]

Amdahl nhấn mạnh rằng phần tuần tự và chi phí đồng bộ có thể giới hạn lợi ích khi tăng số lõi.

### 8.4. Gustafson's Law

Gustafson xét tình huống khi quy mô bài toán tăng theo số bộ xử lý, trong khi thời gian chạy được giữ gần cố định bằng cách giao thêm việc song song.

\[
S_G(p)=p-\alpha(p-1)
\]

Trong đó \(\alpha\) là tỷ lệ thời gian tuần tự trong lần chạy song song theo mô hình của định luật. Góc nhìn này phù hợp khi hệ thống nhiều lõi cho phép xử lý dữ liệu lớn hơn thay vì chỉ chạy cùng một bài toán nhanh hơn.

Amdahl và Gustafson không mâu thuẫn; chúng dùng giả định và câu hỏi khác nhau: tăng tốc một workload cố định hay tăng kích thước workload theo năng lực hệ thống.

## 9. Roofline: tính toán hay băng thông bộ nhớ là nút thắt?

### 9.1. Operational intensity

Một chương trình có thể bị giới hạn bởi năng lực tính toán (compute-bound) hoặc băng thông bộ nhớ (memory-bound).

**Operational intensity** là số phép toán thực hiện trên mỗi byte dữ liệu được chuyển từ bộ nhớ theo định nghĩa đo đã chọn, thường biểu diễn FLOP/byte.

- Intensity thấp: ít phép tính trên mỗi byte; dễ bị giới hạn bởi băng thông.
- Intensity cao: nhiều phép tính trên mỗi byte; có khả năng bị giới hạn bởi throughput tính toán.

### 9.2. Mô hình Roofline

Mô hình Roofline ước lượng hiệu năng tối đa bằng giá trị nhỏ hơn giữa đỉnh tính toán và giới hạn do băng thông:

\[
Performance \leq
\min(Peak\ Compute,\ Bandwidth \times Operational\ Intensity)
\]

~~~text
Hiệu năng
  ^
  |                         __________ Peak compute
  |                       /
  |                     /
  |                   /
  |                 /
  |_______________/__________________> Operational intensity
       giới hạn băng thông
~~~

Đây là mô hình khái niệm. Đỉnh tính toán và băng thông phải được lấy từ cùng nền tảng, kiểu dữ liệu và điều kiện đo phù hợp. Cache reuse, locality, vectorization, NUMA và truyền host-device có thể làm thay đổi điểm vận hành.

### 9.3. Hướng tối ưu theo nút thắt

Nếu compute-bound:

- Dùng SIMD hoặc GPU phù hợp.
- Giảm số phép toán không cần thiết.
- Tăng ILP và vectorization.
- Tận dụng thư viện tối ưu cho phép toán phổ biến.

Nếu memory-bound:

- Cải thiện locality và layout dữ liệu.
- Giảm số lần đọc/ghi.
- Tái sử dụng dữ liệu trong cache hoặc shared memory.
- Gộp truy cập để tăng coalescing trên GPU.
- Tránh false sharing và truy cập NUMA remote.
- Tăng operational intensity khi thuật toán cho phép.

## 10. Chọn cấp song song phù hợp

| Đặc điểm workload | Cấp song song có thể phù hợp | Lý do và điều kiện |
| --- | --- | --- |
| Một luồng có nhiều phép tính độc lập | ILP | CPU có thể thực thi chồng lấp nếu dependency và tài nguyên cho phép |
| Cùng phép toán trên mảng số liên tục | SIMD | Vector lanes xử lý nhiều phần tử trong một lệnh |
| Nhiều phần dữ liệu độc lập trên CPU | Multicore/TLP | Chia workload cho nhiều luồng và lõi |
| Ma trận lớn, xử lý ảnh, mô phỏng | GPU/SIMT | Nhiều luồng nhẹ và throughput cao nếu dữ liệu đủ lớn |
| Pipeline nhiều giai đoạn khác nhau | Task parallelism | Mỗi nhóm luồng phụ trách một giai đoạn |
| Workload nhỏ, nhiều nhánh và phụ thuộc | Có thể chạy tuần tự trên CPU | Overhead song song có thể lớn hơn lợi ích |
| Tác vụ cần latency thấp, điều khiển phức tạp | CPU | Ít overhead truyền và điều phối hơn trong nhiều trường hợp |

Không nên chọn GPU chỉ vì GPU có nhiều đơn vị xử lý. Nếu dữ liệu phải sao chép qua bus, kernel nhỏ hoặc workload có nhiều nhánh phân kỳ, CPU có thể nhanh hơn. Tương tự, SIMD không giúp nếu dữ liệu bị giới hạn bởi băng thông hoặc các phần tử phụ thuộc nhau.

## 11. Các chi phí và giới hạn thường gặp

### 11.1. Chi phí tạo luồng và phân chia công việc

Tạo luồng, đánh thức luồng, lập lịch và kết hợp kết quả đều tốn thời gian. Với tác vụ rất nhỏ, chi phí này có thể lớn hơn công việc cần xử lý. Thread pool, batching và task granularity phù hợp có thể giảm overhead.

### 11.2. Synchronization overhead

Mutex, barrier, atomic và condition variable giúp bảo đảm đúng nhưng có chi phí. Nếu mọi luồng phải đợi một điểm đồng bộ thường xuyên, chương trình có thể gần như chạy tuần tự ở các đoạn đó.

### 11.3. Load imbalance

Nếu một luồng nhận phần việc nặng hơn nhiều luồng khác, các lõi nhanh sẽ rảnh khi chờ luồng chậm nhất. Dynamic scheduling hoặc work stealing có thể cải thiện cân bằng, nhưng thêm chi phí điều phối.

### 11.4. Memory bandwidth saturation

Nhiều lõi cùng đọc/ghi RAM có thể bão hòa bộ điều khiển bộ nhớ. Thêm lõi không làm băng thông tăng tuyến tính; khi đã đạt giới hạn, speedup dừng hoặc giảm.

### 11.5. GPU transfer và launch overhead

Dữ liệu nhỏ, kernel ngắn hoặc copy qua lại thường xuyên có thể khiến GPU không có lợi. Cần đo toàn bộ pipeline: cấp phát, H2D, kernel, D2H và đồng bộ.

### 11.6. Power và thermal limits

Khi nhiều lõi hoặc đơn vị GPU hoạt động mạnh, công suất và nhiệt độ tăng. CPU/GPU có thể giảm tần số để nằm trong giới hạn điện/nhiệt. Kết quả benchmark dài có thể khác phép đo ngắn do thermal throttling và power management.

## 12. Quy trình đo và tối ưu

Một quy trình thực tế:

1. **Xác định baseline:** chạy phiên bản tuần tự hoặc cấu hình hiện tại trên workload đại diện.
2. **Profile:** tìm đoạn chiếm nhiều thời gian; tách CPU time, wait time, memory và I/O.
3. **Phân loại:** compute-bound, memory-bound, latency-bound hay synchronization-bound.
4. **Chọn cấp song song:** ILP, SIMD, multicore, GPU hoặc phối hợp.
5. **Đo chi phí phụ:** thread startup, scheduling, data copy, kernel launch và synchronization.
6. **Kiểm tra tính đúng:** so kết quả với baseline, kiểm tra race, overflow và sai số số thực.
7. **Đo nhiều lần:** dùng warm-up phù hợp, cùng input, ghi median và phân vị khi cần.
8. **Tối ưu từng thay đổi:** tránh đổi nhiều yếu tố cùng lúc khiến khó xác định nguyên nhân.

Công cụ có thể gồm:

- Compiler optimization/vectorization reports.
- Linux perf để quan sát cycles, instructions, cache misses và scheduling.
- Sanitizer hoặc công cụ phát hiện data race.
- Profiler của GPU như Nsight hoặc công cụ tương ứng của nhà cung cấp.
- Bộ benchmark của ứng dụng với input đại diện.

Không nên chỉ so thời gian kernel GPU với thời gian CPU nếu ứng dụng thực tế còn phải sao chép dữ liệu và đồng bộ. Hãy đo end-to-end latency và throughput.

## 13. Bài tập tự kiểm tra

### Bài 1: nhận diện cấp song song

CPU thực hiện một lệnh cộng vector trên tám cặp số nguyên trong một thanh ghi 256 bit. Đây là cấp song song nào?

**Gợi ý:** SIMD. Một lệnh áp dụng cùng thao tác trên nhiều lane dữ liệu.

### Bài 2: ILP

Hai lệnh đầu độc lập nhưng lệnh thứ ba dùng kết quả lệnh thứ nhất. CPU superscalar có thể khai thác phần song song nào?

**Gợi ý:** Hai lệnh độc lập có thể được phát hành/thực thi chồng lấp nếu tài nguyên sẵn sàng; lệnh thứ ba phải chờ kết quả phụ thuộc.

### Bài 3: tính SIMD lanes

Một thanh ghi vector rộng 512 bit xử lý số nguyên 32 bit. Có bao nhiêu lane?

**Gợi ý:**

\[
512/32=16\ \text{lane}
\]

### Bài 4: Amdahl

Một chương trình có 80% thời gian có thể song song hóa. Nếu dùng 4 lõi, speedup lý tưởng theo Amdahl là bao nhiêu?

**Gợi ý:**

\[
S(4)=\frac{1}{0{,}2+\frac{0{,}8}{4}}
=\frac{1}{0{,}4}=2{,}5
\]

### Bài 5: false sharing

Hai luồng cập nhật hai biến khác nhau nhưng hiệu năng giảm khi chạy đa lõi. Hai biến có thể nằm cùng cache line. Hiện tượng gì xảy ra?

**Gợi ý:** False sharing. Cache coherence phải chuyển quyền sở hữu cache line giữa các lõi dù các biến logic khác nhau.

### Bài 6: GPU divergence

Trong một warp, một nửa thread đi nhánh if, nửa còn lại đi nhánh else. Vì sao throughput có thể giảm?

**Gợi ý:** GPU có thể phải thực thi từng đường nhánh với mask; một phần lane không hoạt động trong mỗi lượt.

### Bài 7: memory coalescing

Các thread trong warp đọc các phần tử liên tiếp của mảng. Vì sao thường hiệu quả hơn việc mỗi thread đọc một địa chỉ cách xa nhau?

**Gợi ý:** Truy cập liên tiếp có thể được gộp thành ít giao dịch bộ nhớ hơn, tận dụng băng thông và cache tốt hơn.

### Bài 8: CPU hay GPU?

Một tác vụ xử lý 100 phần tử, mỗi phần tử chỉ có vài phép toán và dữ liệu phải copy sang GPU rồi copy về. Vì sao CPU có thể nhanh hơn?

**Gợi ý:** Chi phí kernel launch và H2D/D2H copy có thể lớn hơn thời gian tính toán. GPU có lợi hơn khi khối lượng đủ lớn hoặc dữ liệu được giữ trên device để tái sử dụng.

### Bài 9: memory-bound hay compute-bound?

Một vòng lặp đọc nhiều mảng lớn, thực hiện một phép cộng và ghi kết quả cho mỗi phần tử. Nút thắt có thể là gì?

**Gợi ý:** Có thể memory-bound vì lượng byte di chuyển lớn so với số phép toán. Cần đo operational intensity và băng thông thực tế.

### Bài 10: chọn schedule

Một vòng lặp OpenMP có thời gian mỗi iteration gần như bằng nhau. Vì sao schedule(static) có thể phù hợp?

**Gợi ý:** Chia phần việc trước với overhead điều phối thấp và cân bằng tải tương đối tốt khi iteration đồng đều. Nếu thời gian iteration biến thiên lớn, dynamic/guided có thể phù hợp hơn.

## 14. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **ILP** | Song song mức lệnh bên trong một luồng |
| **Pipeline** | Chia quá trình thực thi lệnh thành các giai đoạn có thể chồng lấp |
| **Superscalar** | CPU có thể phát hành nhiều lệnh trong một chu kỳ |
| **Out-of-order execution** | Thực thi lệnh ngoài thứ tự khi dependency cho phép |
| **RAW/WAR/WAW** | Các loại phụ thuộc đọc/ghi giữa lệnh |
| **Branch prediction** | Dự đoán hướng nhánh để giảm stall |
| **SIMD** | Một lệnh xử lý nhiều phần tử dữ liệu |
| **Vector lane** | Phần tử dữ liệu được xử lý trong thanh ghi vector |
| **Auto-vectorization** | Compiler tự biến đổi vòng lặp thành thao tác vector |
| **TLP** | Song song mức luồng |
| **Data/task parallelism** | Chia dữ liệu / chia công việc theo tác vụ |
| **OpenMP** | API/chỉ thị hỗ trợ lập trình song song trên CPU |
| **Race condition** | Kết quả phụ thuộc thứ tự truy cập đồng thời không được đồng bộ |
| **False sharing** | Các luồng sửa dữ liệu khác nhau nhưng chung cache line |
| **Cache coherence** | Cơ chế phối hợp bản sao cache giữa các lõi |
| **NUMA** | Truy cập bộ nhớ có chi phí phụ thuộc vị trí CPU |
| **SIMT** | Mô hình nhiều luồng logic thực thi theo nhóm lệnh |
| **Warp / wavefront** | Nhóm thread được GPU lập lịch/thực thi cùng nhau |
| **Divergence** | Các thread trong nhóm đi theo các nhánh khác nhau |
| **Memory coalescing** | Gộp truy cập bộ nhớ của nhiều thread thành giao dịch hiệu quả |
| **Occupancy** | Tỷ lệ warp hoạt động so với khả năng tối đa của đơn vị GPU |
| **Kernel launch** | Khởi chạy một kernel GPU |
| **H2D / D2H** | Truyền dữ liệu host-to-device / device-to-host |
| **Speedup / efficiency** | Mức tăng tốc / hiệu quả tương đối khi tăng số đơn vị xử lý |
| **Amdahl / Gustafson** | Mô hình giới hạn speedup với workload cố định / workload tăng theo năng lực |
| **Roofline** | Mô hình ước lượng giới hạn hiệu năng theo compute và bandwidth |

Song song hóa hiệu quả bắt đầu bằng việc hiểu **đơn vị nào đang được chạy song song và dữ liệu di chuyển ra sao**. ILP giúp CPU chồng lấp lệnh; SIMD tăng số phần tử trên mỗi lệnh; đa lõi chạy nhiều luồng; GPU khai thác throughput trên số lượng lớn thread. Nhưng mọi cấp đều chịu giới hạn từ dependency, bộ nhớ, đồng bộ, cân bằng tải và chi phí điều phối. Hãy đo workload đầu-cuối, xác định nút thắt rồi chọn đúng cơ chế; số lõi, độ rộng vector hay số thread lớn chỉ có ích khi chúng làm tăng công việc hữu ích hoàn thành trong cùng khoảng thời gian.
