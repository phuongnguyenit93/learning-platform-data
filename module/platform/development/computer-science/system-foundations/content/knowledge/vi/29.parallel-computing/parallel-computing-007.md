# Chi phí truyền dữ liệu, đồng bộ và hợp nhất kết quả

## 1. Vì sao chương trình song song không tự động chạy nhanh hơn?

Chia một công việc cho nhiều lõi hoặc nhiều máy có thể rút ngắn thời gian tính toán. Nhưng các phần việc thường cần trao đổi dữ liệu, chờ nhau và kết hợp kết quả. Nếu chi phí phối hợp lớn, chương trình dùng nhiều bộ xử lý vẫn có thể chậm hơn phiên bản tuần tự.

Một chương trình song song thường phải trả ba nhóm chi phí:

- **Truyền dữ liệu (communication):** di chuyển dữ liệu giữa lõi CPU, vùng nhớ, socket hoặc máy tính.
- **Đồng bộ (synchronization):** phối hợp thứ tự thực thi, bảo vệ trạng thái dùng chung và chờ các phần việc liên quan.
- **Hợp nhất kết quả (result aggregation):** kết hợp các kết quả cục bộ thành kết quả cuối cùng hoặc phân phối kết quả cho các bên cần dùng.

Các chi phí này xuất hiện ở cả hệ thống đa lõi dùng bộ nhớ chung lẫn cụm máy dùng bộ nhớ phân tán. Trên máy đa lõi, dữ liệu có thể phải di chuyển giữa cache và các socket NUMA; trên cụm máy, dữ liệu có thể đi qua mạng với độ trễ lớn hơn nhiều.

Thiết kế song song tốt vì vậy không chỉ tối đa hóa số luồng. Nó cần giảm lượng dữ liệu phải di chuyển, hạn chế các điểm đồng bộ toàn cục, chia việc cân bằng và chọn cách hợp nhất phù hợp với cấu trúc kết quả.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối kiến trúc đa lõi, cache coherence, bộ nhớ NUMA, luồng, mạng, hệ phân tán và phân tích hiệu năng.

## 2. Mô hình thời gian thực thi song song

Một mô hình gần đúng để phân tích thời gian chạy trên \(p\) bộ xử lý là:

\[
T_p \approx T_{\text{compute}} + T_{\text{comm}} +
T_{\text{sync}} + T_{\text{imbalance}} + T_{\text{serial}}
\]

Trong đó:

- \(T_{\text{compute}}\): thời gian thực hiện phần tính toán được chia cho các bộ xử lý.
- \(T_{\text{comm}}\): thời gian truyền dữ liệu và trao đổi thông điệp.
- \(T_{\text{sync}}\): thời gian chờ barrier, khóa, atomic hoặc các điểm phối hợp.
- \(T_{\text{imbalance}}\): thời gian bị lãng phí vì một số bộ xử lý hết việc sớm và phải chờ phần chậm nhất.
- \(T_{\text{serial}}\): phần công việc không thể hoặc chưa được song song hóa.

Đây là mô hình tư duy. Trong thực tế, một số thao tác tính toán và truyền dữ liệu có thể chồng lấp, cache có thể che giấu một phần độ trễ, còn contention làm các thành phần tương tác với nhau. Vì vậy không phải lúc nào cũng cộng được các đại lượng độc lập một cách chính xác.

Mục tiêu của phân tích là tìm phần chi phí đang chi phối thời gian chạy. Tăng số lõi chỉ giúp nếu phần tính toán có thể chia nhỏ đủ nhiều và chi phí phối hợp không tăng nhanh hơn lợi ích.

## 3. Độ trễ và băng thông của truyền dữ liệu

Hai đại lượng quan trọng khi truyền dữ liệu là:

- **Latency (độ trễ):** thời gian cần để một thao tác truyền bắt đầu có kết quả hoặc một thông điệp đến đích.
- **Bandwidth (băng thông):** lượng dữ liệu có thể truyền trong một đơn vị thời gian.

Một mô hình đơn giản cho thời gian gửi thông điệp kích thước \(n\) byte:

\[
T_{\text{message}} \approx \alpha + \beta n
\]

Trong đó:

- \(\alpha\) là chi phí độ trễ cố định của một lần truyền.
- \(\beta\) là thời gian truyền trên mỗi byte, thường xấp xỉ nghịch đảo băng thông hiệu dụng.
- \(n\) là số byte được truyền.

Mô hình này thường được gọi là mô hình latency-bandwidth hoặc alpha-beta. Nó chưa tính đầy đủ chi phí đóng gói, sao chép bộ đệm, tranh chấp mạng, định tuyến, hàng đợi và giao thức.

Ví dụ, gửi 8 byte và gửi 8 MiB đều phải trả một phần latency. Với thông điệp rất nhỏ, \(\alpha\) có thể chiếm phần lớn thời gian. Với thông điệp lớn, thành phần \(\beta n\) thường quan trọng hơn.

Hệ quả thiết kế:

- Nhiều thông điệp nhỏ có thể đắt hơn một số ít thông điệp lớn dù tổng số byte bằng nhau.
- Gom dữ liệu thành batch có thể giảm số lần trả latency.
- Gom quá nhiều có thể tăng bộ nhớ đệm, thời gian chờ gom đủ dữ liệu và độ trễ đầu-cuối.
- Truyền dữ liệu không cần thiết vẫn tốn băng thông và thời gian xử lý ở cả hai đầu.

## 4. Truyền dữ liệu trong bộ nhớ chung

Trên một máy đa lõi, các luồng thường chia sẻ không gian địa chỉ. Việc truyền dữ liệu có thể diễn ra qua vùng nhớ chung, nhưng không có nghĩa dữ liệu luôn được mọi lõi truy cập với chi phí như nhau.

Khi một lõi ghi vào cache line mà lõi khác đang giữ bản sao, giao thức cache coherence phải phối hợp trạng thái các bản sao. Cache line có thể được chuyển quyền sở hữu giữa các lõi. Nếu nhiều lõi liên tục ghi cùng một vị trí, chi phí coherence có thể lớn hơn phép tính thực tế.

Các nguồn chi phí phổ biến:

- Cache miss và truy cập RAM.
- Cache line phải di chuyển giữa các lõi.
- False sharing khi biến độc lập nằm cùng cache line.
- Tranh chấp trên một bộ đếm hoặc cấu trúc dùng chung.
- Truy cập bộ nhớ từ xa trong hệ thống NUMA.

Ví dụ, tám luồng cùng tăng một biến atomic toàn cục có thể tranh chấp trên cùng cache line. Mỗi lần tăng rất nhỏ, nhưng việc chuyển quyền sở hữu cache line có thể trở thành bottleneck.

Một cách thường hiệu quả hơn là mỗi luồng cập nhật bộ đếm cục bộ, sau đó hợp nhất các bộ đếm khi kết thúc. Cách này giảm số lần ghi vào một vị trí dùng chung.

## 5. Truyền dữ liệu trong bộ nhớ phân tán

Trong cụm máy, mỗi tiến trình thường có vùng nhớ riêng. Một tiến trình không thể đọc trực tiếp biến trong bộ nhớ của tiến trình khác; dữ liệu phải được gửi qua cơ chế giao tiếp như MPI hoặc mạng.

Một thông điệp thường cần:

1. Chuẩn bị dữ liệu trong buffer gửi.
2. Đóng gói hoặc mô tả dữ liệu theo giao diện truyền.
3. Đưa dữ liệu vào runtime hoặc network stack.
4. Truyền qua liên kết mạng.
5. Nhận thông điệp và đặt dữ liệu vào buffer đích.
6. Kiểm tra trạng thái và tiếp tục tính toán.

Ngoài latency và bandwidth, còn có chi phí CPU cho serialization, copy, protocol processing, memory allocation và xử lý thông điệp. Nếu dữ liệu nằm trên máy khác, chi phí này thường cao hơn nhiều so với truy cập cache cục bộ.

MPI cung cấp các thao tác point-to-point như send/receive và các collective như broadcast, reduce, gather. Các API này giúp diễn đạt giao tiếp, nhưng ứng dụng vẫn phải chọn đúng thời điểm, lượng dữ liệu và cấu trúc trao đổi.

## 6. Granularity: kích thước phần việc

**Granularity (độ hạt)** mô tả kích thước của một đơn vị công việc được giao cho một luồng hoặc một tiến trình.

- **Fine-grained:** nhiều phần việc nhỏ, mỗi phần hoàn thành nhanh.
- **Coarse-grained:** ít phần việc lớn, mỗi phần thực hiện lâu hơn.

Phần việc quá nhỏ có thể làm chi phí tạo task, lập lịch, truyền thông điệp và đồng bộ lớn hơn thời gian tính toán. Phần việc quá lớn có thể gây mất cân bằng vì một số worker nhận khối lượng nặng hơn hoặc không thể chia nhỏ thêm.

Một nguyên tắc thực dụng là mỗi đơn vị công việc nên chứa đủ tính toán để bù chi phí phối hợp, nhưng vẫn đủ nhỏ để hệ thống phân phối và cân bằng tải.

Ví dụ, khi xử lý một mảng có hàng triệu phần tử, chia thành các chunk vài nghìn phần tử thường có chi phí lập lịch thấp hơn việc tạo một task riêng cho từng phần tử. Kích thước chunk tối ưu phụ thuộc số phép tính trên mỗi phần tử, độ trễ bộ nhớ và số worker.

## 7. Chi phí truyền dữ liệu và quy tắc chia việc

Có thể chia dữ liệu theo nhiều cách:

- **Block partitioning:** mỗi worker nhận một đoạn liên tiếp.
- **Cyclic partitioning:** các phần tử được phân phối luân phiên giữa worker.
- **Block-cyclic:** chia thành block rồi phân phối luân phiên các block.
- **Domain decomposition:** chia miền dữ liệu thành các vùng không gian hoặc lưới.
- **Task decomposition:** chia theo tác vụ hoặc công việc độc lập thay vì theo đoạn dữ liệu.

Block partitioning thường tận dụng locality tốt khi dữ liệu liên tiếp trong bộ nhớ và khối lượng công việc gần đồng đều. Cyclic hoặc block-cyclic có thể cân bằng tốt hơn khi chi phí xử lý thay đổi theo vị trí phần tử, nhưng có thể làm truy cập bộ nhớ kém tuần tự.

Với mô phỏng lưới, mỗi worker có thể sở hữu một vùng ô và cần trao đổi **halo/ghost cells** ở biên với các vùng lân cận. Kích thước vùng biên so với vùng tính toán quyết định tỷ lệ truyền dữ liệu.

## 8. Tỷ lệ tính toán trên truyền dữ liệu

Một chỉ số hữu ích là **communication-to-computation ratio** hoặc tỷ lệ byte truyền trên lượng công việc tính toán. Tên và cách đo có thể khác nhau giữa lĩnh vực, nhưng câu hỏi cốt lõi là: mỗi đơn vị tính toán cần di chuyển bao nhiêu dữ liệu?

Với bài toán lưới ba chiều, nếu chia miền thành các khối lớn, phần dữ liệu nội bộ tăng theo thể tích còn halo tăng theo diện tích bề mặt. Khối càng lớn thì tỷ lệ bề mặt trên thể tích thường càng nhỏ, giúp giảm chi phí trao đổi tương đối.

Ví dụ, một miền hình lập phương cạnh \(L\) có thể tích tỷ lệ \(L^3\), trong khi diện tích biên tỷ lệ \(L^2\). Khi L tăng, tỷ lệ biên/thể tích giảm xấp xỉ theo \(1/L\).

Điều này giải thích vì sao chia bài toán thành quá nhiều miền nhỏ có thể làm lượng halo trao đổi tăng đáng kể so với công việc nội bộ.

## 9. Đồng bộ là gì?

**Synchronization (đồng bộ)** là việc phối hợp các luồng hoặc tiến trình để bảo đảm thứ tự, quyền truy cập và thời điểm thực hiện phù hợp.

Các lý do cần đồng bộ:

- Tránh nhiều luồng ghi đè dữ liệu của nhau.
- Bảo vệ invariant của cấu trúc dùng chung.
- Bảo đảm dữ liệu được công bố trước khi luồng khác đọc.
- Chờ tất cả phần việc hoàn tất trước bước tiếp theo.
- Phối hợp producer và consumer.
- Bảo đảm thứ tự của các giai đoạn trong thuật toán.

Đồng bộ có thể đúng về mặt logic nhưng vẫn đắt. Mỗi điểm đồng bộ có thể khiến luồng phải chờ, thực hiện atomic operation, chuyển trạng thái cache hoặc đánh thức worker khác.

Không nên thêm barrier ở mọi chỗ để “cho chắc”. Hãy xác định quan hệ dữ liệu nào thực sự cần bảo đảm và dùng primitive nhỏ nhất đáp ứng được yêu cầu.

## 10. Barrier và chi phí chờ phần chậm nhất

**Barrier** là điểm mà tất cả thành viên trong một nhóm phải đến trước khi bất kỳ thành viên nào được phép đi tiếp.

~~~mermaid
sequenceDiagram
    participant T1 as Worker 1
    participant T2 as Worker 2
    participant T3 as Worker 3
    T1->>T1: Hoàn thành phần việc
    T1->>T1: Chờ tại barrier
    T2->>T2: Hoàn thành phần việc
    T2->>T2: Chờ tại barrier
    T3->>T3: Hoàn thành phần việc chậm nhất
    T3-->>T1: Giải phóng barrier
    T3-->>T2: Giải phóng barrier
    T3->>T3: Tiếp tục pha tiếp theo
~~~

Thời gian chờ tại barrier phụ thuộc worker đến cuối cùng. Nếu một worker xử lý 10 ms và worker khác xử lý 30 ms, nhóm không thể bắt đầu pha kế tiếp trước khi worker chậm hoàn tất.

Barrier còn có chi phí triển khai: cập nhật bộ đếm, atomic operation, cache coherence, đánh thức luồng hoặc trao đổi thông điệp trong cụm máy. Với barrier toàn cục lặp lại nhiều lần, chi phí có thể tăng đáng kể khi số worker tăng.

Nếu các phần việc không cần chờ nhau, có thể bỏ barrier hoặc dùng đồng bộ theo từng nhóm nhỏ. Nhưng chỉ bỏ barrier khi không có phụ thuộc dữ liệu giữa các pha.

## 11. Mutex, atomic và critical section

Một **critical section** là đoạn mã truy cập trạng thái dùng chung cần được bảo vệ.

- **Mutex/lock:** cho phép một luồng giữ quyền truy cập độc quyền trong một thời điểm.
- **Atomic operation:** cập nhật một đối tượng nguyên tử theo memory order xác định.
- **Critical directive/region:** cơ chế ngôn ngữ hoặc runtime để bảo vệ đoạn mã, thường được hiện thực bằng lock hoặc primitive tương đương.

Ví dụ OpenMP:

~~~cpp
long long total = 0;

#pragma omp parallel
{
    long long local = compute_local_sum();

    #pragma omp critical
    {
        total += local;
    }
}
~~~

Mỗi luồng tính tổng cục bộ rồi vào critical để cộng vào total. Cách này đúng nếu vùng critical được runtime bảo vệ, nhưng mọi luồng vẫn phải lần lượt giành quyền cập nhật một biến chung.

Một cách khác là dùng reduction, để runtime quản lý các giá trị cục bộ và hợp nhất chúng theo cơ chế phù hợp:

~~~cpp
long long total = 0;

#pragma omp parallel for reduction(+:total)
for (long long i = 0; i < count; ++i) {
    total += values[i];
}
~~~

Reduction thường tránh được việc tất cả luồng ghi liên tục vào cùng một biến trong vòng lặp. Tuy nhiên, cách hiện thực và thứ tự kết hợp phụ thuộc compiler/runtime; với số thực dấu phẩy động, kết quả có thể khác phép cộng tuần tự do thứ tự cộng thay đổi.

## 12. Race condition và chi phí sửa lỗi bằng đồng bộ

Nếu hai luồng cùng cập nhật một biến thường mà không có đồng bộ, chương trình có thể có data race. Trong C++, data race trên đối tượng không atomic dẫn đến undefined behavior.

Ví dụ:

~~~cpp
int counter = 0;

#pragma omp parallel for
for (int i = 0; i < 100000; ++i) {
    counter++;
}
~~~

Nhiều luồng thực hiện read-modify-write trên counter, nên kết quả không được bảo đảm. Có thể sửa bằng atomic hoặc reduction:

~~~cpp
int counter = 0;

#pragma omp parallel for reduction(+:counter)
for (int i = 0; i < 100000; ++i) {
    counter++;
}
~~~

Đồng bộ giúp bảo vệ tính đúng đắn, nhưng đặt atomic trên từng lần lặp có thể làm giảm tốc độ do contention. Reduction thường phù hợp hơn khi mục tiêu là tổng hợp các giá trị độc lập.

## 13. Hợp nhất kết quả (reduction)

**Reduction** kết hợp nhiều giá trị cục bộ thành một kết quả chung bằng một phép toán như sum, min, max, product, logical AND/OR hoặc phép kết hợp do ứng dụng định nghĩa.

Ví dụ tính tổng:

\[
S = \sum_{i=0}^{N-1} x_i
\]

Chia mảng thành p phần:

\[
S_j = \sum_{i \in P_j} x_i
\]

Sau đó:

\[
S = \sum_{j=0}^{p-1} S_j
\]

Thay vì mỗi phần tử cập nhật một biến toàn cục, mỗi worker tính S_j riêng. Cuối cùng các kết quả nhỏ được kết hợp.

~~~mermaid
flowchart TD
    D["Dữ liệu đầu vào"]
    P1["Worker 1: tính S1"]
    P2["Worker 2: tính S2"]
    P3["Worker 3: tính S3"]
    P4["Worker 4: tính S4"]
    R["Reduction: S = S1 + S2 + S3 + S4"]
    O["Kết quả cuối"]
    D --> P1
    D --> P2
    D --> P3
    D --> P4
    P1 --> R
    P2 --> R
    P3 --> R
    P4 --> R
    R --> O
~~~

Reduction đặc biệt hiệu quả khi mỗi worker tạo ra một lượng kết quả nhỏ so với lượng dữ liệu đầu vào. Ví dụ, đếm số phần tử thỏa điều kiện chỉ cần một số nguyên cục bộ cho mỗi worker, rồi cộng các số đó.

## 14. Điều kiện để reduction đúng

Phép toán kết hợp nên có tính **kết hợp (associative)**:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Tính kết hợp cho phép thay đổi cách nhóm các kết quả mà vẫn giữ kết quả theo đại số.

Nếu thứ tự có thể thay đổi, phép toán giao hoán (commutative) cũng hữu ích:

\[
a \oplus b = b \oplus a
\]

Sum số nguyên không tràn, min và max là các ví dụ dễ dùng. Nhưng cộng số nguyên có độ rộng cố định có thể tràn; nếu phép tràn có hành vi không xác định hoặc bị cấm theo ngôn ngữ, không thể bỏ qua vấn đề đó.

Phép cộng số thực dấu phẩy động không có tính kết hợp chính xác do làm tròn:

\[
(a+b)+c \ne a+(b+c)
\]

Vì vậy, reduction song song trên floating point có thể cho kết quả khác phép tính tuần tự hoặc khác giữa các lần chạy nếu thứ tự kết hợp thay đổi. Nếu cần kết quả tái lập, cần chọn thuật toán reduction có thứ tự xác định hoặc phương pháp số học phù hợp, đồng thời hiểu chi phí và giới hạn chính xác.

## 15. Gather, reduce và all-reduce

Trong môi trường phân tán, các collective operation giúp nhiều tiến trình phối hợp:

| Thao tác | Kết quả |
|---|---|
| Broadcast | Một tiến trình gửi cùng dữ liệu đến mọi tiến trình |
| Scatter | Một tiến trình phân phối các phần dữ liệu cho các tiến trình |
| Gather | Thu thập dữ liệu từ nhiều tiến trình về một tiến trình |
| Allgather | Mọi tiến trình nhận tập dữ liệu được ghép từ tất cả tiến trình |
| Reduce | Kết hợp giá trị từ nhiều tiến trình và trả kết quả về một tiến trình gốc |
| Allreduce | Kết hợp giá trị và phân phối kết quả cho mọi tiến trình |
| Alltoall | Mỗi tiến trình trao đổi một phần dữ liệu với từng tiến trình khác |

Reduce phù hợp khi chỉ một tiến trình cần kết quả cuối. Allreduce phù hợp khi mọi tiến trình cần cùng kết quả, ví dụ mỗi bước huấn luyện phân tán cần tổng hợp gradient.

Allgather có thể tạo dữ liệu đầu ra lớn vì mỗi tiến trình nhận dữ liệu của tất cả tiến trình. Alltoall có thể tạo lượng giao tiếp lớn và gây áp lực lên mạng nếu số tiến trình hoặc kích thước dữ liệu tăng.

Chọn collective theo nơi cần kết quả. Nếu chỉ rank 0 cần kết quả, không nên dùng Allreduce rồi bỏ kết quả ở các rank còn lại.

## 16. Ví dụ MPI_Reduce

Ví dụ sau giả định mỗi tiến trình đã tính local_sum từ phần dữ liệu riêng. MPI_Reduce cộng các giá trị và đưa tổng về rank 0:

~~~c
#include <mpi.h>
#include <stdio.h>

int main(int argc, char **argv) {
    MPI_Init(&argc, &argv);

    int rank;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);

    double local_sum = compute_local_sum();
    double global_sum = 0.0;

    MPI_Reduce(
        &local_sum,
        &global_sum,
        1,
        MPI_DOUBLE,
        MPI_SUM,
        0,
        MPI_COMM_WORLD
    );

    if (rank == 0) {
        printf("sum = %.12f\n", global_sum);
    }

    MPI_Finalize();
    return 0;
}
~~~

Đây là đoạn minh họa phần reduction; hàm compute_local_sum cần được cung cấp bởi chương trình và phải tính trên phần dữ liệu mà tiến trình sở hữu.

MPI_Reduce là collective: mọi tiến trình thuộc communicator phải tham gia lời gọi tương ứng theo đúng thứ tự collective. Nếu một tiến trình bỏ qua hoặc gọi collective khác thứ tự, chương trình có thể deadlock hoặc có hành vi không hợp lệ.

Không cần thêm barrier sau MPI_Reduce chỉ để bảo đảm rank 0 có kết quả: khi lời gọi trả về theo ngữ nghĩa của collective, receive buffer ở root đã chứa kết quả. Nếu có yêu cầu đồng bộ khác cho pha tiếp theo, hãy xác định rõ yêu cầu đó.

## 17. Chi phí của reduction dạng cây và dạng vòng

Một cách hợp nhất phổ biến là **tree reduction**. Các worker kết hợp kết quả theo từng tầng:

~~~text
Tầng 1:   (R0 + R1)       (R2 + R3)
                \           /
Tầng 2:          (R0 + R1 + R2 + R3)
~~~

Với p tiến trình, cây cân bằng có khoảng \(\log_2 p\) tầng. Mô hình đơn giản cho thông điệp nhỏ có thể gần:

\[
T_{\text{tree}} \approx \alpha \log_2 p
\]

Nếu mỗi bước truyền thêm n byte, mô hình còn có thành phần băng thông. Chi tiết phụ thuộc thuật toán collective và topology.

Với thông điệp lớn, ring allreduce có thể tận dụng băng thông tốt. Trong mô hình đơn giản với p tiến trình và n byte mỗi tiến trình, thời gian thường được xấp xỉ:

\[
T_{\text{ring}} \approx 2(p-1)\alpha +
2\frac{p-1}{p}n\beta
\]

Đây là mô hình lý tưởng hóa cho ring reduce-scatter cộng allgather; không phải dự báo chính xác cho mọi MPI implementation. Cấu trúc mạng, số node, số NIC, kích thước message và contention đều ảnh hưởng kết quả.

Không có một thuật toán collective tối ưu cho mọi kích thước thông điệp và mọi topology. Thư viện MPI thường chọn thuật toán theo số tiến trình, kích thước dữ liệu và cấu hình.

## 18. Hợp nhất kết quả không nhất thiết là một phép cộng

Nhiều bài toán cần kết hợp cấu trúc dữ liệu phức tạp:

- Histogram: cộng từng bin tương ứng.
- Top-k: gộp danh sách ứng viên rồi chọn k phần tử tốt nhất.
- Search: chọn kết quả đầu tiên hoặc tập kết quả theo tiêu chí.
- Graph processing: hợp nhất frontier hoặc cập nhật trạng thái đỉnh.
- Machine learning: cộng hoặc trung bình gradient.
- Mô phỏng: ghép các vùng lưới và xử lý giá trị biên.

Cách hợp nhất cần được thiết kế theo cấu trúc dữ liệu. Nếu mỗi worker tạo một bản sao đầy đủ của kết quả lớn rồi gửi tất cả về một tiến trình, chi phí mạng và bộ nhớ có thể bùng nổ.

Một số chiến lược:

- Mỗi worker chỉ gửi phần kết quả cần thiết.
- Hợp nhất cục bộ trong một node trước khi gửi lên cấp cao hơn.
- Dùng cây phân cấp hoặc topology-aware reduction.
- Dùng streaming aggregation khi dữ liệu đến liên tục.
- Dùng sketch hoặc summary có kích thước nhỏ nếu bài toán chấp nhận xấp xỉ.
- Lưu kết quả phân tán nếu không cần một bản sao toàn cục.

## 19. Local aggregation: hợp nhất sớm hay muộn?

Giả sử 100 worker đếm số lần xuất hiện của một từ. Có hai cách:

1. Mỗi lần gặp từ, worker gửi một thông điệp nhỏ về máy chủ trung tâm.
2. Mỗi worker tự đếm trong bộ nhớ cục bộ, rồi gửi một số đếm sau khi hoàn thành một batch.

Cách thứ hai giảm số thông điệp từ hàng triệu xuống khoảng một thông điệp mỗi worker hoặc mỗi batch. Máy chủ chỉ cần cộng các số đếm.

Tuy nhiên, local aggregation có tradeoff:

- Cần bộ nhớ để giữ trạng thái cục bộ.
- Kết quả toàn cục được cập nhật chậm hơn.
- Nếu worker lỗi trước khi gửi, phần kết quả chưa hợp nhất có thể mất.
- Nếu cần quan sát tiến độ gần thời gian thực, batch quá lớn làm dữ liệu cập nhật bị trễ.

Chọn tần suất hợp nhất theo yêu cầu freshness, độ tin cậy và chi phí truyền. Không phải mọi hệ thống đều nên chờ đến cuối; một số hệ thống cần checkpoint hoặc gửi summary định kỳ.

## 20. Cân bằng tải và thời gian chờ

Giả sử bốn worker được giao lần lượt 100, 100, 100 và 400 đơn vị công việc. Ba worker đầu hoàn tất sớm nhưng vẫn phải chờ worker cuối tại barrier hoặc trước khi kết quả cuối có thể được hợp nhất.

Thời gian chạy bị chi phối bởi phần việc lâu nhất:

\[
T_{\text{phase}} \approx \max(T_1,T_2,\ldots,T_p) + T_{\text{coordination}}
\]

Các chiến lược phân phối:

- **Static scheduling:** chia việc trước khi chạy; chi phí lập lịch thấp và locality dễ dự đoán.
- **Dynamic scheduling:** worker lấy chunk mới khi hoàn thành; cân bằng tốt với công việc không đều nhưng có chi phí điều phối.
- **Guided scheduling:** kích thước chunk giảm dần; cân bằng giữa overhead và khả năng thích nghi.
- **Work stealing:** worker rảnh lấy việc từ hàng đợi của worker khác; hữu ích với task graph hoặc đệ quy không đều.

Chunk nhỏ tăng khả năng cân bằng nhưng tăng số lần cấp phát và lấy task. Chunk lớn giảm overhead nhưng có thể làm một worker giữ phần việc nặng quá lâu.

## 21. Đồng bộ theo pha và pipeline

Một số thuật toán được chia thành các pha: tính toán, trao đổi dữ liệu biên, cập nhật trạng thái và lặp lại. Barrier toàn cục giữa mỗi pha dễ hiểu nhưng có thể làm mọi worker chờ worker chậm nhất.

Một cách khác là pipeline: khi một phần dữ liệu đã sẵn sàng, worker tiếp theo bắt đầu xử lý mà không đợi toàn bộ batch hoàn thành.

~~~mermaid
gantt
    title Pipeline ba giai đoạn
    dateFormat X
    axisFormat %s
    section Batch 1
    Đọc dữ liệu       :a1, 0, 2
    Tính toán         :a2, 2, 5
    Ghi kết quả       :a3, 5, 7
    section Batch 2
    Đọc dữ liệu       :b1, 2, 4
    Tính toán         :b2, 5, 8
    Ghi kết quả       :b3, 8, 10
    section Batch 3
    Đọc dữ liệu       :c1, 4, 6
    Tính toán         :c2, 8, 11
    Ghi kết quả       :c3, 11, 13
~~~

Pipeline có thể tăng throughput khi các giai đoạn dùng tài nguyên khác nhau và có thể chạy chồng lấp. Nhưng nó cần buffer giữa các giai đoạn, backpressure và quy tắc xử lý lỗi. Nếu một giai đoạn chậm hơn hẳn, hàng đợi trước giai đoạn đó sẽ tăng.

## 22. Giảm chi phí truyền dữ liệu

Một số kỹ thuật thường hữu ích:

- **Data locality:** xử lý dữ liệu trên node hoặc NUMA domain đang giữ dữ liệu.
- **Batching:** gom nhiều mục thành một lần truyền để giảm latency cố định.
- **Compression:** giảm số byte truyền khi chi phí nén/giải nén thấp hơn lợi ích mạng.
- **Data partitioning:** đặt dữ liệu gần nơi tính toán và giảm trao đổi xuyên vùng.
- **Replication:** giữ bản sao đọc gần worker khi chi phí đồng bộ bản sao chấp nhận được.
- **Zero-copy hoặc buffer reuse:** giảm số lần sao chép khi API và vòng đời buffer cho phép.
- **Fusion:** gộp nhiều bước xử lý để tránh ghi rồi đọc lại dữ liệu trung gian.
- **Local reduction:** kết hợp dữ liệu cục bộ trước khi gửi ra mạng.

Mỗi kỹ thuật có điều kiện áp dụng. Nén có thể làm tăng CPU; replication tăng chi phí cập nhật và tính nhất quán; zero-copy có thể làm phức tạp quyền sở hữu buffer; batching có thể tăng latency của phần tử đầu tiên trong batch.

## 23. NUMA và vị trí dữ liệu

Máy chủ nhiều socket có thể dùng kiến trúc **Non-Uniform Memory Access (NUMA)**. Mỗi socket có bộ điều khiển bộ nhớ và vùng RAM gần nó. Một lõi truy cập RAM cục bộ thường có độ trễ và băng thông tốt hơn truy cập RAM gắn với socket khác.

Nếu luồng chạy trên socket 0 nhưng dữ liệu được cấp phát và khởi tạo trên socket 1, nó có thể phải truy cập bộ nhớ từ xa. Nhiều luồng cùng đọc hoặc ghi vùng nhớ từ xa có thể làm nghẽn liên kết liên socket.

Các nguyên tắc:

- Giữ worker gần vùng dữ liệu mà nó xử lý.
- Dùng first-touch phù hợp: khởi tạo trang nhớ trên node dự kiến sẽ sử dụng.
- Cân nhắc pinning/affinity khi workload ổn định.
- Tránh di chuyển task và dữ liệu liên tục giữa NUMA node.
- Đo local/remote memory traffic trước khi tối ưu.

NUMA locality đặc biệt quan trọng với workload băng thông bộ nhớ cao như xử lý mảng lớn, phân tích dữ liệu và mô phỏng khoa học.

## 24. False sharing và dữ liệu dùng chung

False sharing xảy ra khi các luồng cập nhật những biến logic độc lập nhưng các biến nằm trên cùng cache line. Giao thức coherence theo dõi quyền sở hữu ở mức cache line, vì vậy các lần ghi vẫn có thể gây invalidation và di chuyển line.

Ví dụ, nếu mỗi worker tăng một bộ đếm riêng nhưng các bộ đếm đặt sát nhau trong một mảng, nhiều bộ đếm có thể nằm chung cache line.

Cách giảm:

- Dùng padding hoặc căn chỉnh để tách dữ liệu thường xuyên ghi.
- Gom trạng thái theo worker.
- Hợp nhất kết quả sau một giai đoạn thay vì cập nhật một vùng chung liên tục.
- Tránh đặt cờ điều khiển và dữ liệu nóng không liên quan cạnh nhau.

Padding làm tăng footprint bộ nhớ, có thể gây lãng phí cache. Chỉ áp dụng sau khi đo false sharing bằng profiler hoặc bộ đếm hiệu năng.

## 25. Amdahl, overhead và giới hạn tăng tốc

Định luật Amdahl mô tả giới hạn tăng tốc khi một phần chương trình vẫn tuần tự. Nếu s là tỷ lệ tuần tự và p là số bộ xử lý:

\[
S(p) = \frac{1}{s + \frac{1-s}{p}}
\]

Khi p tăng rất lớn, tốc độ tối đa tiến gần \(1/s\). Trong chương trình thực tế, truyền dữ liệu, đồng bộ và mất cân bằng tải làm tăng overhead:

\[
T_p = T_{\text{ideal}}(p) + T_{\text{overhead}}(p)
\]

Do đó speedup thực tế có thể thấp hơn nhiều so với mô hình Amdahl cơ bản. Thêm worker có thể làm tăng contention, số thông điệp, chi phí reduction và thời gian barrier.

Gustafson đưa ra góc nhìn khác: nếu kích thước bài toán tăng cùng số bộ xử lý, phần công việc song song có thể tăng trong khi phần tuần tự vẫn tương đối nhỏ. Nhưng ngay cả khi tăng kích thước bài toán, dữ liệu trao đổi và đồng bộ vẫn phải được kiểm soát.

## 26. Ví dụ thiết kế: tính tổng một mảng lớn

Giả sử cần tính tổng mảng N số. Thiết kế kém là mọi worker cùng cộng từng phần tử vào một biến toàn cục được bảo vệ bằng mutex hoặc atomic.

Thiết kế tốt hơn:

1. Chia mảng thành p đoạn.
2. Mỗi worker đọc đoạn của mình theo thứ tự tuần tự.
3. Mỗi worker tích lũy vào biến local_sum.
4. Sau khi hoàn thành, mỗi worker đóng góp một giá trị.
5. Runtime thực hiện reduction thành tổng cuối.

~~~cpp
#include <omp.h>
#include <cstddef>
#include <cstdint>

std::uint64_t parallel_sum(const std::uint64_t* values,
                          std::size_t count) {
    std::uint64_t total = 0;

    #pragma omp parallel for reduction(+:total) schedule(static)
    for (std::size_t i = 0; i < count; ++i) {
        total += values[i];
    }

    return total;
}
~~~

Ví dụ giả định tổng không vượt giới hạn uint64_t và vùng dữ liệu không bị thay đổi đồng thời. schedule(static) phù hợp khi mỗi phần tử có chi phí xử lý gần như nhau và dữ liệu liên tiếp.

Bài toán này có lượng tính toán rất nhỏ trên mỗi byte đọc. Nó có thể nhanh chóng bị giới hạn bởi băng thông bộ nhớ thay vì năng lực ALU. Khi số luồng tăng vượt khả năng cung cấp băng thông RAM, tốc độ có thể không tăng thêm.

## 27. Ví dụ thiết kế: mô phỏng lưới phân tán

Với mô phỏng lưới, mỗi node giữ một miền con. Ở mỗi bước thời gian:

1. Tính giá trị cho các ô nội bộ chỉ phụ thuộc dữ liệu cục bộ.
2. Gửi các ô biên (halo) đến node lân cận.
3. Nhận halo từ các node khác.
4. Cập nhật các ô sát biên.
5. Chuyển sang bước thời gian tiếp theo.

Nếu mỗi bước đều dùng barrier toàn cụm, mọi node phải chờ node chậm nhất. Có thể dùng nonblocking communication để chồng lấp trao đổi halo với tính toán nội bộ:

~~~text
post nonblocking receives for halo
post nonblocking sends for halo

compute interior cells

wait for halo communication to complete

compute boundary cells
advance to next step
~~~

Cách này có thể che giấu một phần latency truyền dữ liệu. Tuy nhiên, mức overlap phụ thuộc MPI implementation, network progress, kích thước vùng nội bộ và cách chương trình gọi progress/test/wait. Nếu miền con quá nhỏ, không còn đủ phần nội bộ để tính trong lúc truyền.

## 28. Đo lường và chẩn đoán bottleneck

Không thể kết luận chương trình bị giới hạn bởi truyền dữ liệu chỉ vì có nhiều lời gọi send hoặc barrier. Cần đo:

| Chỉ số | Dấu hiệu cần quan sát |
|---|---|
| Wall-clock time | Thời gian hoàn thành toàn chương trình |
| Speedup / efficiency | Lợi ích khi tăng số worker |
| Communication volume | Byte gửi/nhận theo worker và theo pha |
| Message count | Số thông điệp; nhiều message nhỏ có thể tăng latency |
| Time in synchronization | Thời gian chờ barrier, lock, collective |
| Load imbalance | Chênh lệch thời gian hoàn thành giữa worker |
| Memory bandwidth | Mức sử dụng băng thông RAM |
| Cache misses/coherence | Cache miss, invalidation và contention |
| Queue depth | Số task hoặc message đang chờ |
| Tail latency | P95/P99 thời gian hoàn thành task hoặc request |

Đo cả thời gian cục bộ lẫn thời gian tổng. Với MPI, cần cẩn thận khi tổng hợp timestamp giữa các node vì đồng hồ có thể không đồng bộ hoàn hảo. Có thể đo thời lượng cục bộ bằng đồng hồ monotonic rồi tổng hợp các duration.

Chạy benchmark nhiều lần, dùng cùng dữ liệu đầu vào và ghi lại cấu hình phần cứng, số luồng, affinity, compiler và runtime. Không nên chỉ chọn lần chạy nhanh nhất.

## 29. Các lỗi thiết kế thường gặp

- **Chia việc quá nhỏ:** overhead lập lịch và truyền thông điệp lớn hơn phần tính toán.
- **Chia việc quá lớn:** mất cân bằng tải, worker chậm giữ cả nhóm lại.
- **Gửi từng phần tử:** tạo nhiều message nhỏ và trả latency lặp lại.
- **Cập nhật biến toàn cục liên tục:** tạo contention trên cache line hoặc lock.
- **Đặt barrier không cần thiết:** tăng thời gian chờ giữa các pha độc lập.
- **Dùng Allreduce khi chỉ một worker cần kết quả:** truyền kết quả thừa tới mọi tiến trình.
- **Hợp nhất ở một nút duy nhất:** tạo bottleneck mạng, CPU và bộ nhớ.
- **Bỏ qua thứ tự phép toán:** floating-point reduction có thể khác kết quả tuần tự.
- **Không kiểm soát queue:** producer nhanh hơn consumer làm bộ nhớ tăng không giới hạn.
- **Bỏ qua NUMA và locality:** dữ liệu phải đi xa hơn cần thiết.
- **Tối ưu bằng padding trước khi đo:** tăng footprint mà chưa chắc giảm false sharing.
- **Cho rằng nonblocking communication luôn overlap:** runtime có thể cần tiến triển truyền thông và phần việc nội bộ có thể quá nhỏ.

## 30. Quy trình thiết kế thuật toán song song có chi phí phối hợp thấp

1. Xác định dữ liệu đầu vào, kết quả cần tạo và các phụ thuộc giữa phần việc.
2. Ước lượng lượng tính toán trên mỗi byte dữ liệu phải di chuyển.
3. Chọn cách chia dữ liệu và task sao cho có locality tốt.
4. Chọn granularity đủ lớn để amortize latency và đủ nhỏ để cân bằng tải.
5. Giữ trạng thái cập nhật cục bộ khi có thể.
6. Chỉ đồng bộ tại các phụ thuộc dữ liệu thực sự cần.
7. Dùng reduction, gather hoặc allreduce theo đúng nơi cần kết quả.
8. Thiết kế phép hợp nhất có ngữ nghĩa xác định; xem xét tính kết hợp và sai số số học.
9. Dùng batching, hierarchical aggregation hoặc pipeline khi phù hợp.
10. Giới hạn queue và buffer; có backpressure khi producer có thể vượt consumer.
11. Đo communication volume, synchronization time, imbalance và memory traffic.
12. Tăng số worker theo từng bước và kiểm tra speedup, efficiency cùng tail latency.
13. So sánh với phiên bản tuần tự đã tối ưu; song song hóa không có ích nếu tổng chi phí lớn hơn phần thời gian tiết kiệm được.

## 31. Ghi nhớ

- Thời gian chạy song song gồm tính toán, truyền dữ liệu, đồng bộ, mất cân bằng và phần tuần tự.
- Mô hình alpha-beta ước lượng thời gian truyền bằng latency cố định cộng chi phí theo số byte.
- Truyền dữ liệu trong bộ nhớ chung vẫn tốn chi phí cache coherence, NUMA và false sharing.
- Granularity quá nhỏ làm tăng overhead; quá lớn có thể gây mất cân bằng tải.
- Barrier buộc nhóm chờ worker chậm nhất và có thể trở thành bottleneck.
- Mutex, atomic và critical section bảo vệ trạng thái nhưng có thể tạo contention.
- Reduction giúp mỗi worker tính cục bộ rồi hợp nhất kết quả, giảm cập nhật toàn cục.
- Phép reduction cần ngữ nghĩa kết hợp phù hợp; floating-point addition không kết hợp chính xác.
- Gather, reduce và allreduce có phạm vi phân phối kết quả khác nhau.
- Tree và ring là các chiến lược collective với tradeoff latency/bandwidth.
- Local aggregation, batching, locality và pipeline có thể giảm chi phí trao đổi.
- NUMA placement và false sharing ảnh hưởng lớn đến hiệu năng đa lõi.
- Amdahl cho thấy phần tuần tự và overhead giới hạn speedup.
- Đo communication volume, synchronization time, load imbalance và memory bandwidth trước khi tối ưu.

