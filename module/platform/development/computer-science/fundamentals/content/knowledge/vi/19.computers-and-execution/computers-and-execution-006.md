# Tần số, số lõi, CPI và các giới hạn của việc so sánh CPU

> **Chương:** Máy tính và thực thi  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một máy tính quảng cáo CPU **5 GHz** và **16 lõi**, còn máy khác có CPU **3 GHz** và **8 lõi**. Có thể kết luận máy đầu tiên nhanh hơn \((5/3)\times(16/8)\approx3{,}33\) lần không? **Không.** Con số tần số cho biết số chu kỳ đồng hồ mỗi giây trong một trạng thái hoạt động, còn số lõi cho biết khả năng thực thi nhiều luồng ở mức phần cứng. Chúng **không tự cho biết mỗi lõi hoàn thành bao nhiêu công việc hữu ích trong một chu kỳ**, chương trình có tận dụng được nhiều lõi hay không, hoặc các lõi có thực sự chạy ở tần số công bố trong suốt phép đo.

Để suy luận chính xác hơn, khoa học máy tính và kiến trúc máy tính sử dụng nhiều chỉ số: **instruction count (IC — số lệnh được thực thi)**, **cycles per instruction (CPI — số chu kỳ trung bình trên một lệnh)**, **instructions per cycle (IPC — số lệnh trung bình trên một chu kỳ)**, số **lõi vật lý**, số **luồng phần cứng**, hiệu quả song song, băng thông và độ trễ bộ nhớ, cùng thời gian thực thi thực tế. Dù vậy, không chỉ số nào trong số chúng **tự đủ** để xếp hạng CPU cho mọi bài toán.

Bài học tập trung vào ba câu hỏi nối tiếp: **CPU làm được bao nhiêu việc trong mỗi chu kỳ?**, **bao nhiêu phần công việc có thể chạy đồng thời?**, và **làm sao so sánh công bằng trên workload cụ thể?** Người học sẽ xây dựng mô hình toán đơn giản, nhìn rõ giả định của mô hình, phân tích các ví dụ phản trực giác và thiết kế phép đo có thể kiểm chứng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **tần số xung nhịp**, chu kỳ, đơn vị Hz/GHz và giới hạn của việc dùng GHz làm chỉ số hiệu năng.
2. Sử dụng công thức \(\displaystyle T_{\mathrm{CPU}}\approx IC\times CPI/f\) **đúng phạm vi giả định**, biết các đại lượng và đơn vị tương ứng.
3. Phân biệt **IC, CPI, IPC, clock cycles, elapsed time**, tốc độ thông lượng và thời gian phản hồi.
4. Phân biệt **lõi vật lý**, **luồng phần cứng**, **SMT/Hyper-Threading** và tiến trình/luồng phần mềm.
5. Phân tích ảnh hưởng của **song song hóa**, định luật Amdahl, phần tuần tự, overhead, tranh chấp tài nguyên và tính cân bằng tải.
6. Giải thích vai trò của **cache, RAM, branch prediction, pipeline, SIMD, IPC, turbo boost và thermal throttling** đối với phép so sánh CPU.
7. Nhận diện tác động của **ISA, compiler, ngôn ngữ, cách đếm lệnh, thuật toán và đầu vào** tới IC/CPI và thời gian chạy.
8. Tính toán, kiểm tra đơn vị và đánh giá các ví dụ so sánh một lõi, nhiều lõi, hiệu năng/điện năng.
9. Thiết kế benchmark cho **latency, throughput, cold/warm state, tail latency và năng lượng**, tránh các phép so sai ranh giới.
10. Lựa chọn CPU hoặc cách tối ưu phù hợp với khối lượng công việc thực, thay vì dựa riêng vào GHz, lõi, CPI hay một điểm benchmark tổng hợp.

## 2. Tần số xung nhịp: chu kỳ không phải công việc

### 2.1. Hz là số chu kỳ mỗi giây

**Tần số (frequency)** có đơn vị **hertz (Hz)**, với \(1\ \mathrm{Hz}=1\) chu kỳ/giây. Các bội số thường dùng:

\[
1\ \mathrm{MHz}=10^6\ \mathrm{Hz},\qquad
1\ \mathrm{GHz}=10^9\ \mathrm{Hz}.
\]

Một miền đồng hồ chạy ở **3 GHz** có khoảng **3 tỷ chu kỳ mỗi giây**, trong điều kiện tần số đó được duy trì. Thời gian một chu kỳ:

\[
t_{\mathrm{cycle}}=\frac{1}{f}.
\]

Ví dụ tại \(f=3\times10^9\ \mathrm{cycles/s}\):

\[
t_{\mathrm{cycle}}=\frac{1}{3\times10^9}\ \mathrm{s}
\approx0{,}333\ \mathrm{ns}.
\]

Đây là độ dài **một chu kỳ đồng hồ**, **không phải thời gian hoàn thành một lệnh máy**. Một số lệnh có thể cần nhiều chu kỳ về độ trễ, trong khi CPU có thể cho **nhiều lệnh đang ở các giai đoạn pipeline khác nhau** và hoàn tất trung bình hơn một lệnh mỗi chu kỳ.

### 2.2. Một chu kỳ có thể chứa nhiều hoạt động

CPU hiện đại thường có nhiều giai đoạn: nạp lệnh, giải mã, đổi tên thanh ghi, cấp phát tài nguyên, thực thi, truy cập bộ nhớ và retire/commit kết quả. Những giai đoạn có thể **chồng lấp** giữa nhiều lệnh.

~~~mermaid
flowchart LR
    A["Fetch"] --> B["Decode"]
    B --> C["Schedule / issue"]
    C --> D["Execute"]
    D --> E["Retire"]
~~~

Sơ đồ này chỉ minh họa vai trò; không phải mọi CPU đều có cùng số tầng hay thứ tự vi kiến trúc. Một phép cộng đơn giản có thể được thực thi với độ trễ thấp trong một pipeline, nhưng khi nhiều phép cộng độc lập được phân phối trên nhiều execution unit, **thông lượng có thể cao hơn 1 phép cộng/chu kỳ**. Ngược lại, một cache miss có thể khiến một lệnh chờ dữ liệu nhiều chu kỳ.

Vì vậy không đúng khi suy: “CPU 3 GHz = có thể chạy chính xác 3 tỷ lệnh mỗi giây”. Muốn chuyển chu kỳ sang lượng công việc, còn cần biết **số lệnh được hoàn thành trên một chu kỳ**, và bản thân số lệnh chưa chắc là đơn vị công việc tương đương giữa các kiến trúc.

### 2.3. Các tần số khác nhau trên cùng một CPU

Trong vận hành thực tế có thể gặp:

- **Base frequency:** mốc tần số được công bố theo những điều kiện nguồn điện/nhiệt và loại tải nhất định của nhà sản xuất; không nhất thiết là tần số mọi lõi luôn chạy.
- **Boost/turbo frequency:** tần số có thể đạt trong những điều kiện phù hợp, thường phụ thuộc số lõi hoạt động, nhiệt độ và giới hạn công suất.
- **Effective/observed frequency:** tần số được phần mềm/counter suy ra trong **khoảng thời gian đo**, có thể thay đổi theo tải.
- **Các clock domain:** lõi, bộ nhớ, interconnect hoặc accelerator có thể hoạt động ở miền xung nhịp khác nhau.

Những thuật ngữ quảng cáo cụ thể tùy hãng và thế hệ CPU; chỉ có nhãn GHz trên hộp **không cho biết đường cong tần số dưới tải của chương trình**.

### 2.4. Frequency scaling và mức tải

Nhiều CPU thay đổi tần số và điện áp để cân bằng hiệu năng, điện năng và nhiệt (**DVFS — Dynamic Voltage and Frequency Scaling**). Có những lúc CPU tăng xung ngắn hạn, rồi giảm khi tải kéo dài làm giới hạn công suất/nhiệt trở nên ràng buộc.

Ví dụ giả định:

| Trạng thái | Tần số lõi quan sát |
| --- | ---: |
| Một luồng chạy trong thời gian ngắn, điều kiện mát | 4,8 GHz |
| Nhiều lõi chạy đồng thời, tải lớn liên tục | 3,6 GHz |
| Thiết bị nóng hoặc bị giới hạn nguồn | 2,5 GHz |

Các số trên **chỉ minh họa**, không đại diện cho sản phẩm thực. Chúng cho thấy không thể lấy **tần số boost một lõi** nhân với **tổng số lõi** rồi mặc định nhận thông lượng liên tục của toàn chip.

### 2.5. GHz cao có thể thua GHz thấp

Giả sử hai lõi xử lý **cùng số lệnh IC** cho cùng bài toán:

- Lõi A có \(f_A=4\ \mathrm{GHz}\), \(CPI_A=2\).
- Lõi B có \(f_B=3\ \mathrm{GHz}\), \(CPI_B=1\).

Với mô hình ở mục tiếp theo, tốc độ xử lý lệnh trung bình:

\[
\frac{f_A}{CPI_A}=2\ \mathrm{Ginstr/s},
\qquad
\frac{f_B}{CPI_B}=3\ \mathrm{Ginstr/s}.
\]

Trong điều kiện giả định ấy, **lõi B 3 GHz hoàn thành cùng số lệnh nhanh hơn**, do cần ít chu kỳ hơn cho mỗi lệnh. Nhưng so sánh này vẫn giả định **IC và ý nghĩa của mỗi lệnh tương đương**. Ở hai ISA hoặc compiler khác nhau, giả định ấy có thể sai.

## 3. Công thức thời gian CPU: IC × CPI ÷ tần số

### 3.1. Định nghĩa các đại lượng

Trong một mô hình phân tích tiêu chuẩn của một **luồng công việc xử lý trên một lõi**, đặt:

- \(IC\) (*Instruction Count*): tổng số lệnh máy được hoàn tất theo loại bộ đếm đã định, không phải số dòng mã nguồn.
- \(C\) (*Clock Cycles*): số chu kỳ của miền đồng hồ phù hợp được tính cho việc thực hiện khối công việc.
- \(CPI=C/IC\): số chu kỳ trung bình trên mỗi lệnh.
- \(IPC=IC/C=1/CPI\): số lệnh trung bình hoàn tất trong một chu kỳ, khi dùng đúng cùng phạm vi đếm.
- \(f\): số chu kỳ mỗi giây, giả sử **ổn định** hoặc được thay bằng một tần số hiệu dụng tương thích với \(C\).
- \(T_{\mathrm{CPU}}\): thời gian thực thi CPU của phần công việc được mô hình hóa.

Với \(IC>0\):

\[
\boxed{
T_{\mathrm{CPU}}\approx
\frac{IC\times CPI}{f}
}
\]

Nếu \(C=IC\times CPI\) và \(f=C/T\) được định nghĩa nhất quán trên cùng **khoảng thời gian/miền đo**, quan hệ toán \(T=C/f\) là trực tiếp. Dấu \(\approx\) nhấn mạnh việc áp dụng nó cho một **CPU và chương trình thật** có thể cần tần số thay đổi theo thời gian, counter đúng miền, xử lý idle/preemption và định nghĩa CPU time khác nhau.

### 3.2. Kiểm tra đơn vị

\[
\frac{
\text{instructions}\times
\left(\frac{\text{cycles}}{\text{instruction}}\right)
}{
\frac{\text{cycles}}{\text{second}}
}
=\text{seconds}.
\]

Kiểm tra đơn vị giúp tránh những lỗi như nhân \(IC\) với GHz thay vì chia, hoặc dùng \(3\) thay vì \(3\times10^9\) khi đầu vào tính bằng Hz.

### 3.3. Ví dụ tính thời gian

Giả sử một workload có:

\[
IC=6\times10^9\text{ instructions},
\quad CPI=1{,}5,
\quad f=3\times10^9\text{ cycles/s}.
\]

Số chu kỳ:

\[
C=6\times10^9\times1{,}5=9\times10^9.
\]

Thời gian:

\[
T_{\mathrm{CPU}}=\frac{9\times10^9}{3\times10^9}=3\text{ giây}.
\]

Đây là bài toán mô hình cho **phần tính toán được đo**, không khẳng định rằng một chương trình chạy thật có wall-clock 3 giây khi nó có I/O, bị hệ điều hành ngắt hoặc sử dụng nhiều lõi.

### 3.4. So sánh tỷ lệ thời gian

Với hai CPU A/B chạy cùng workload, mô hình:

\[
\frac{T_A}{T_B}
=
\frac{IC_A}{IC_B}
\times
\frac{CPI_A}{CPI_B}
\times
\frac{f_B}{f_A}.
\]

Nếu cùng số lệnh \(IC_A=IC_B\), yếu tố IC triệt tiêu. Nhưng với compiler/ISA/thuật toán khác nhau, **không nên triệt tiêu IC khi chưa có bằng chứng**. Một kiến trúc dùng ít lệnh hơn không tự bảo đảm nhanh hơn nếu mỗi lệnh tốn nhiều chu kỳ hoặc truy cập bộ nhớ theo cách khác.

### 3.5. Tốc độ và tỷ số speedup

Định nghĩa speedup của B so với A trên cùng công việc:

\[
S_{B/A}=\frac{T_A}{T_B}.
\]

Nếu A mất 12 giây và B mất 8 giây, B có speedup \(12/8=1{,}5\) lần, nghĩa là thời gian giảm \(1-8/12=33{,}3\%\). Đừng nhầm “nhanh hơn 50%” theo **tốc độ** với “thời gian giảm 50%”; hai cách diễn đạt cần định nghĩa rõ đại lượng.

**Tỷ số speedup có ý nghĩa khi cùng hoàn thành bài toán theo cùng tiêu chí đúng.** Nếu B bỏ qua một phần dữ liệu, dùng độ chính xác khác hoặc tính sai, không được coi thời gian thấp hơn là cải thiện hiệu năng hợp lệ.

## 4. CPI và IPC: thông lượng lệnh, không phải độ trễ mỗi lệnh

### 4.1. Một lệnh có thể mất nhiều chu kỳ nhưng IPC vẫn lớn hơn 1

Giả sử một pipeline có thể phát hành nhiều lệnh độc lập mỗi chu kỳ. Một phép nhân có **latency 3 chu kỳ**, nhưng execution unit có thể **nhận một phép nhân mới mỗi chu kỳ**. Nếu đủ phép nhân độc lập và không có giới hạn khác, CPU có thể hoàn tất bình quân một phép nhân/chu kỳ sau khi pipeline đầy.

Sự khác biệt:

- **Latency của lệnh:** khoảng thời gian từ khi bắt đầu thực hiện một lệnh đến khi kết quả sẵn sàng theo định nghĩa vi kiến trúc.
- **Throughput của execution unit:** số thao tác có thể được bắt đầu/hoàn tất bình quân trong một khoảng chu kỳ khi có đủ công việc độc lập.
- **CPI của chương trình:** số chu kỳ đo được chia cho tổng số lệnh của **cả luồng lệnh**.

Không thể lấy latency của một lệnh nhân rồi gọi nó là CPI của cả ứng dụng.

### 4.2. IPC có thể lớn hơn 1

Nếu một luồng về trung bình retire **3 lệnh trên mỗi chu kỳ** trong khoảng đo, \(IPC=3\) và \(CPI=1/3\). Điều này **không có nghĩa có một lệnh chạy trong một phần ba chu kỳ vật lý**. Nó phản ánh **sự chồng lấp và khả năng xử lý nhiều lệnh** trong một CPU superscalar.

Các số IPC chịu ảnh hưởng bởi:

- Độ rộng fetch/decode/dispatch/retire.
- Số execution units và các phụ thuộc giữa lệnh.
- Cache hit/miss và độ trễ bộ nhớ.
- Dự đoán nhánh và chi phí phục hồi khi đoán sai.
- Các giới hạn cổng thực thi, bộ đệm reorder, thanh ghi và tài nguyên khác.

Một lõi có tần số cao nhưng IPC thấp trên workload đang xét có thể kém một lõi tần số thấp hơn nhưng IPC cao.

### 4.3. CPI trung bình theo nhóm lệnh

Trong một mô hình lý tưởng với các loại lệnh i, có \(N_i\) lệnh loại i và “chi phí chu kỳ” \(c_i\) được quy định sao cho tổng chu kỳ có thể phân rã:

\[
C=\sum_i N_i c_i,\qquad
IC=\sum_i N_i,
\]

thì:

\[
CPI=\frac{\sum_i N_i c_i}{\sum_i N_i}.
\]

Đặt \(w_i=N_i/IC\), ta có \(CPI=\sum_i w_i c_i\). Đây là **mô hình trung bình có trọng số**, hữu ích trong bài tập nhập môn nếu đã giả định chi phí các nhóm cộng được.

Trên CPU superscalar, out-of-order, memory-level parallelism hoặc SMT, nhiều lệnh **chồng lấp**; rất khó gán một số chu kỳ độc lập cố định cho từng nhóm rồi cộng chính xác. Các counter kiểu *stalls*, *uops*, cache misses giúp **phân tích nguyên nhân**, nhưng không phải mọi stall event đều cộng được trực tiếp thành chu kỳ wall-clock.

### 4.4. Ví dụ trung bình có trọng số

Giả sử một máy đơn giản thực thi 1.000 lệnh:

| Loại lệnh | Số lượng | Chu kỳ/lệnh trong mô hình |
| --- | ---: | ---: |
| Số học | 500 | 1 |
| Đọc/ghi bộ nhớ | 300 | 2 |
| Nhánh | 200 | 3 |

Tổng chu kỳ mô hình \(=500\times1+300\times2+200\times3=1.700\). Do đó:

\[
CPI=\frac{1700}{1000}=1{,}7,\qquad
IPC\approx0{,}588.
\]

Đây là **bảng chi phí giả định**, không phải CPI đã đo của một CPU hiện đại. Nếu lệnh được overlap hoặc stall có liên hệ nhau, tổng chu kỳ có thể **khác tổng số nhân đơn giản**.

### 4.5. CPI thấp hơn không luôn đồng nghĩa chương trình nhanh hơn

CPU A chạy \(IC_A=10\) tỷ lệnh, \(CPI_A=0{,}5\), \(f_A=2\) GHz:

\[
T_A=\frac{10\times10^9\times0{,}5}{2\times10^9}=2{,}5\ \mathrm{s}.
\]

CPU B chạy \(IC_B=4\) tỷ lệnh, \(CPI_B=1\), \(f_B=2\) GHz:

\[
T_B=\frac{4\times10^9\times1}{2\times10^9}=2\ \mathrm{s}.
\]

Dù CPI của B **cao gấp đôi**, B vẫn hoàn thành công việc nhanh hơn vì cần **ít lệnh hơn**. Bài tập này đặc biệt quan trọng khi so compiler hoặc ISA khác nhau: CPI là chỉ số **chu kỳ trên một lệnh đếm được**, không phải chu kỳ trên **một đơn vị công việc nghiệp vụ**.

### 4.6. IPC cũng không đo trực tiếp hiệu suất ứng dụng

Một CPU có thể retire rất nhiều lệnh liên quan tới **quản lý đối tượng, kiểm tra bounds, scheduling hoặc format dữ liệu**, nhưng vẫn hoàn thành ít đơn hàng hơn mỗi giây so với CPU khác thực hiện cùng kết quả bằng ít lệnh hơn. IPC cao không nói rõ phần nào là **công việc hữu ích**.

Ngược lại, một lệnh SIMD xử lý nhiều phần tử có thể làm lượng công việc hữu ích lớn nhưng instruction count **thấp**, khiến IPC không cao theo cách người dùng mong đợi. Khi đánh giá tối ưu, cần gắn IPC/CPI với **thời gian và output đúng của bài toán**.

## 5. Instruction count: cùng bài toán có thể cần số lệnh khác nhau

### 5.1. Một dòng source không phải một lệnh máy

Ví dụ Python:

~~~python
total = sum(values)
~~~

Câu lệnh này không tương ứng một lệnh CPU duy nhất. Nó gọi một hàm thực hiện một quá trình duyệt, có thể gồm hàng nghìn hoặc hàng triệu lệnh máy tùy dữ liệu, runtime và kiểu phần tử. Tương tự, một vòng lặp C:

~~~c
int sum(const int *values, int n) {
    int total = 0;
    for (int i = 0; i < n; ++i) {
        total += values[i];
    }
    return total;
}
~~~

có thể được compiler chuyển thành mã máy dùng **nhiều lệnh scalar**, **vector SIMD**, vòng lặp unroll hoặc một tổ hợp tùy mục tiêu tối ưu. Không được suy \(IC\) chỉ bằng cách đếm các dòng mã hoặc số lần chạy vòng lặp trong source.

### 5.2. ISA và độ phức tạp của mỗi lệnh

**ISA (Instruction Set Architecture)** định nghĩa tập lệnh và những quy tắc kiến trúc của CPU. Hai ISA có thể biểu diễn cùng một thao tác cấp cao bằng **số và loại lệnh khác nhau**. Ngay trong cùng một ISA, phiên bản compiler hoặc tối ưu hóa có thể thay đổi:

- Số lệnh load/store.
- Tần suất gọi hàm và mức inlining.
- Số nhánh và cách bố trí nhánh.
- Số lệnh SIMD, kích thước vector, hoặc biến thể sử dụng FMA.
- Số lệnh quản lý stack, register spills và kiểm tra runtime.

Vì vậy **IC thấp không tự bảo đảm nhanh** nếu mỗi lệnh có latency/throughput khác, cache kém hoặc CPU chạy ở tần số thấp hơn. **IC cao không tự bảo đảm chậm** nếu lệnh đơn giản và được thực thi song song hiệu quả.

### 5.3. Biên dịch và optimization level

Trong môi trường có công cụ C tương ứng, ví dụ tài liệu có thể trông như:

~~~sh
cc -O0 -c sum.c -o sum_debug.o
cc -O2 -c sum.c -o sum_optimized.o
~~~

Hai cách compile có thể tạo số lệnh khác nhau cho cùng source. `-O0` và `-O2` là các **cờ thường thấy** trong GCC/Clang và một số toolchain tương thích; chúng **không phải quy định của ngôn ngữ C**. Những lệnh này chỉ là ví dụ, không phải lệnh đã chạy trong bài.

Để so CPU A và CPU B, phải ghi lại **compiler, phiên bản, cờ tối ưu, target ISA và thư viện**. Nếu A dùng bản không tối ưu còn B dùng bản vectorized, kết quả chủ yếu phản ánh khác biệt **toolchain**, không thể quy toàn bộ cho GHz hoặc vi kiến trúc.

### 5.4. “Retired instructions” là số đo theo định nghĩa counter

Các công cụ performance counter trên CPU có thể báo **số lệnh đã retire** (*retired instructions*) — các lệnh được xem là đã hoàn thành theo định nghĩa kiến trúc/counter. Nhưng những khái niệm khác cần phân biệt:

| Khái niệm | Ý nghĩa khái quát |
| --- | --- |
| Source statements | Câu lệnh ở ngôn ngữ nguồn |
| Compiler IR operations | Phép toán trong biểu diễn trung gian |
| Architectural instructions | Lệnh theo ISA |
| Retired instructions | Lệnh được counter tính là hoàn tất theo hợp đồng đếm |
| Micro-operations (*uops*) | Các thao tác vi kiến trúc nội bộ của CPU |
| Business operations | Truy vấn, bản ghi, request hoặc kết quả nghiệp vụ |

Một lệnh kiến trúc có thể được thực hiện thông qua một hoặc nhiều micro-operation; đường đi có thể khác giữa CPU, và các công cụ đếm **không có nghĩa tương đương tuyệt đối**. Dùng số `instructions` đo từ một counter khác loại với `cycles` hoặc không cùng phạm vi có thể cho CPI sai.

### 5.5. Ngôn ngữ và runtime tác động IC

Giả sử hai chương trình cùng sắp xếp một triệu số:

- Bản A dùng thư viện tối ưu viết bằng mã native.
- Bản B lặp thủ công ở ngôn ngữ động, thực hiện nhiều kiểm tra kiểu/đối tượng.

IC và CPI của B có thể khác rất lớn, nhưng nguyên nhân bao gồm **thuật toán, thư viện, cách biểu diễn dữ liệu và runtime**, chứ không chỉ CPU. Nếu người dùng quan tâm thời gian hoàn thành thao tác, nên **đo ứng dụng thực tế**; nếu muốn so vi kiến trúc, cần dùng workload được kiểm soát chặt.

### 5.6. Cùng ISA, cùng IC cũng chưa đủ

Giả sử một chuỗi lệnh có nhiều phép nhân **độc lập**, còn chuỗi khác có các phép nhân **phụ thuộc liên tiếp**:

~~~text
Độc lập:       a=a*x; b=b*y; c=c*z; d=d*w
Phụ thuộc:     a=a*x; a=a*y; a=a*z; a=a*w
~~~

Số phép nhân có thể bằng nhau, nhưng chuỗi phụ thuộc thứ hai hạn chế **instruction-level parallelism**, nên CPI/IPC có thể khác. Cùng số lệnh không đảm bảo cùng chu kỳ, ngay cả ở **chính một CPU**.

### 5.7. Một đơn vị so sánh tốt hơn: công việc hoàn thành đúng

Tùy mục tiêu, đơn vị có thể là:

- Số **request HTTP hợp lệ** xử lý mỗi giây.
- Số **bản ghi** được xử lý đúng theo cùng quy tắc.
- Số **khung hình** render với cùng chất lượng.
- Thời gian hoàn thành **một build** với cùng source và cấu hình.
- Thời gian xử lý **một batch** cùng dữ liệu và đáp án.

IC/CPI/IPC hữu ích để **giải thích tại sao** thời gian khác nhau. Chúng không thay thế việc xác minh **đầu ra tương đương** và đo **thời gian thực hiện nhiệm vụ**.

## 6. Lõi, luồng phần cứng, tiến trình và khả năng song song

### 6.1. Một lõi vật lý làm gì?

Một **lõi CPU (CPU core)** chứa các thành phần thực thi lệnh của một hoặc nhiều luồng phần cứng theo thiết kế. Một CPU nhiều lõi có thể xử lý **nhiều chuỗi lệnh độc lập** đồng thời, nhưng hiệu năng tổng còn phụ thuộc vào tài nguyên dùng chung:

- Cache cấp cuối (LLC) và băng thông RAM.
- Bộ điều khiển bộ nhớ, interconnect và các liên kết trong chip.
- Giới hạn công suất và nhiệt của toàn package.
- Băng thông I/O và thiết bị bên ngoài.
- Lịch thực thi của hệ điều hành.

Không phải mọi lõi trên cùng một CPU đều **giống hệt nhau**: một số thiết kế có lõi hiệu năng cao và lõi tiết kiệm điện với khả năng/tần số khác nhau.

### 6.2. Hardware thread khác software thread

**Software thread** là một đơn vị thực thi do chương trình/hệ điều hành quản lý. **Hardware thread** hoặc *logical processor* là một ngữ cảnh phần cứng có thể được OS lên lịch. Một lõi có thể hỗ trợ một hoặc nhiều hardware threads.

**SMT (Simultaneous Multithreading)** cho phép một lõi thực thi công việc từ nhiều luồng phần cứng, nhằm tận dụng các tài nguyên còn rỗi khi một luồng bị chờ. Tên thương mại thường gặp của một công nghệ SMT trên một số CPU là *Hyper-Threading*, nhưng nguyên lý cụ thể và mức hiệu quả phụ thuộc kiến trúc.

Ví dụ giả định:

| CPU | Lõi vật lý | Hardware threads được báo cho OS |
| --- | ---: | ---: |
| CPU X, một thread/lõi | 8 | 8 |
| CPU Y, SMT hai thread/lõi | 8 | 16 |
| CPU Z, nhiều nhóm lõi không đồng nhất | 12 | Tùy số hardware threads mỗi nhóm |

**16 logical processors không đồng nghĩa 16 lõi vật lý độc lập**. Hai hardware threads trên cùng một lõi có thể tranh execution units, cache và băng thông; chúng không nhân đôi mọi tài nguyên của lõi.

### 6.3. Một chương trình một luồng không tự dùng hết nhiều lõi

~~~python
def sum_values(values: list[int]) -> int:
    total = 0
    for x in values:
        total += x
    return total
~~~

Hàm trên, nếu gọi một lần trong một luồng thực thi thông thường, **không tự chia vòng lặp ra nhiều lõi** chỉ vì máy có 32 lõi. Để tận dụng đa lõi, cần một cơ chế tạo nhiều luồng/tiến trình/tác vụ có khả năng chạy song song và chia công việc phù hợp, hoặc một thư viện thực hiện song song hóa.

Một thuật toán tuần tự có thể nhanh hơn trên **một lõi mạnh, tần số cao** so với nhiều lõi chậm hơn mà không được sử dụng. Đó là lý do benchmark **single-thread** và **multi-thread** trả lời các câu hỏi khác nhau.

### 6.4. Concurrency không nhất thiết là parallelism

**Concurrency (đồng thời logic)** nghĩa là nhiều tác vụ có tiến trình thực thi chồng lấp theo cách hệ thống quản lý, ví dụ chia sẻ CPU bằng time-slicing hoặc xen kẽ khi chờ I/O. **Parallelism (song song vật lý)** là nhiều phần công việc thực sự chạy cùng lúc trên các tài nguyên thực thi khác nhau.

Một chương trình `async` nhận hàng nghìn kết nối có thể đạt concurrency cao trên ít lõi nhờ không giữ lõi chờ I/O. Nhưng nếu dùng đúng một luồng để thực hiện các phép toán CPU thuần, số lõi nhiều hơn **không tự làm vòng tính toán ấy nhanh hơn**.

### 6.5. Nhiều lõi thường cải thiện throughput hơn latency của một yêu cầu đơn

Giả sử một service cần 100 ms CPU để xử lý mỗi request tuần tự trên một lõi:

- Một lõi có thể xử lý khoảng 10 request/giây nếu không có overhead khác.
- Tám lõi có thể tăng số request xử lý **đồng thời** nếu tám request độc lập và các tài nguyên khác đủ.
- Nhưng **một request chỉ chạy một luồng** vẫn có thể cần khoảng 100 ms CPU nếu không được song song hóa bên trong.

Đây là ví dụ đơn giản để phân biệt **throughput** và **latency**. Ở tải cao, hàng đợi có thể khiến latency tệ hơn; ở tải thấp, throughput dư không đồng nghĩa một request nhanh hơn.

### 6.6. Các lõi có thể tranh tài nguyên

Nếu mỗi lõi xử lý một luồng đọc dữ liệu lớn liên tục từ RAM, tổng băng thông **không tự tăng tuyến tính theo số lõi**. Khi RAM/interconnect đạt trần, thêm luồng chỉ tăng thời gian chờ và contention.

Tương tự, hai luồng sử dụng nhiều vector execution units trên cùng một lõi SMT có thể tranh tài nguyên mạnh, khiến tổng throughput tăng ít, không tăng hoặc thậm chí giảm do overhead và chính sách lập lịch. **SMT là cơ hội tận dụng phần cứng**, không phải một hệ số speedup cố định.

### 6.7. Đồng bộ có thể giới hạn tốc độ tăng theo lõi

Nếu nhiều luồng cần sửa một cấu trúc dữ liệu chung có mutex, chỉ một luồng có thể vào vùng khóa tại một thời điểm. Khi tăng số worker, thời gian **chờ lock** có thể tăng:

~~~text
Worker 1: compute ── lock ── compute
Worker 2: compute ── wait ── lock ── compute
Worker 3: compute ── wait ── wait ── lock
~~~

Độ dài vùng khóa và mức độ contention quyết định khả năng mở rộng. Hơn nữa, nếu thuật toán cần barrier ở mỗi bước, lõi nhanh có thể phải chờ lõi chậm. Số lõi không thể được nhân trực tiếp vào tốc độ **nếu có phụ thuộc, đồng bộ hoặc tài nguyên dùng chung**.

### 6.8. CPU-bound và I/O-bound

Một workload **CPU-bound** thường bị giới hạn bởi năng lực thực thi tính toán, instruction throughput, cache/memory behavior của CPU. Một workload **I/O-bound** có thể chờ đĩa, mạng hoặc DB, khi đó tăng số lõi có thể ít cải thiện latency nếu nút thắt nằm ở thiết bị khác.

Nhưng “CPU-bound” cũng cần phân tích sâu hơn: chương trình có thể **memory-bound**, tức CPU chờ dữ liệu RAM/cache, không phải thiếu arithmetic units. Nói CPU utilization gần 100% **không chứng minh** execution units đang được sử dụng hiệu quả.

## 7. Định luật Amdahl: thêm lõi không làm biến mất phần tuần tự

### 7.1. Mô hình chia thời gian thành tuần tự và song song

Giả sử một chương trình cần thời gian \(T_1\) khi chạy trên một lõi. Trong thời gian ấy:

- Tỷ lệ \(s\) là phần **tuần tự**, không thể chạy nhanh hơn nhờ tăng số worker trong mô hình.
- Tỷ lệ \(1-s\) là phần **song song hóa hoàn hảo** và có thể chia đều lên p lõi giống nhau.
- Không có overhead tạo/đồng bộ worker, không có contention và không đổi thuật toán.

Khi đó:

\[
T_p=T_1\left(s+\frac{1-s}{p}\right).
\]

Speedup theo định luật **Amdahl**:

\[
\boxed{S(p)=\frac{T_1}{T_p}
=\frac{1}{s+(1-s)/p}.}
\]

Đây là **cận lý tưởng** theo giả định; không nên dùng như phép dự đoán chính xác cho bất kỳ chương trình đa luồng nào.

### 7.2. Tính ví dụ với 20% tuần tự

Giả sử \(s=0{,}2\), \(T_1=100\) giây và p = 4:

\[
T_4=100\left(0{,}2+\frac{0{,}8}{4}\right)
=40\text{ giây}.
\]

Speedup là:

\[
S(4)=\frac{100}{40}=2{,}5.
\]

Dù có **bốn lõi**, chương trình chỉ nhanh **2,5 lần** trong mô hình. Phần 20 giây tuần tự giữ nguyên, phần 80 giây song song giảm lý tưởng còn 20 giây.

### 7.3. Trần speedup khi số lõi rất lớn

Khi \(p\to\infty\):

\[
\lim_{p\to\infty}S(p)=\frac{1}{s}
\quad\text{nếu }s>0.
\]

Nếu 10% thời gian hoàn toàn tuần tự, speedup lý tưởng **không vượt 10 lần** dù tăng từ 1 lên hàng nghìn lõi trong mô hình workload cố định.

| Phần tuần tự \(s\) | p = 2 | p = 4 | p = 8 | p = 32 | Trần \(1/s\) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 50% | 1,33× | 1,60× | 1,78× | 1,94× | 2× |
| 20% | 1,67× | 2,50× | 3,33× | 4,44× | 5× |
| 10% | 1,82× | 3,08× | 4,71× | 7,80× | 10× |
| 5% | 1,90× | 3,48× | 5,93× | 12,55× | 20× |

Các giá trị làm tròn 2 chữ số thập phân và chỉ minh họa công thức. Nếu overhead và contention xuất hiện, speedup thực có thể thấp hơn và thậm chí **giảm** khi thêm lõi.

### 7.4. Parallel efficiency

**Hiệu suất song song (parallel efficiency)** với p worker:

\[
E(p)=\frac{S(p)}{p}.
\]

Nếu speedup trên tám lõi là 5 lần, thì:

\[
E(8)=\frac{5}{8}=62{,}5\%.
\]

Trong mô hình lý tưởng với lõi đồng nhất, chỉ số này cho biết **mức tăng tốc đạt được so với tăng tốc tuyến tính p lần**. Nó không trực tiếp bằng **CPU utilization**, không có nghĩa “37,5% các bóng bán dẫn không làm việc”, và không dùng nguyên dạng nếu các lõi có hiệu năng khác nhau.

### 7.5. Amdahl trên workload cố định, Gustafson trên bài toán tăng kích thước

Amdahl giữ **lượng công việc cơ sở cố định**. Trong một bài toán khoa học hoặc phân tích dữ liệu, khi có thêm CPU, ta có thể muốn **tăng kích thước dữ liệu** trong cùng một ngân sách thời gian, thay vì chỉ chạy nhanh hơn cùng dữ liệu.

Một mô hình khác gọi là **Gustafson's law** xem tỷ lệ phần tuần tự trên tổng thời gian thực thi của hệ thống p processor là \(\alpha\), và speedup theo cách scale workload có dạng:

\[
S_G(p)=p-\alpha(p-1).
\]

Ví dụ \(\alpha=0{,}1\), p = 8, thì \(S_G(8)=8-0{,}1\times7=7{,}3\). Kết quả không mâu thuẫn với Amdahl, vì **định nghĩa workload và tỷ lệ thời gian được giữ cố định khác nhau**.

Không nên dùng con số Gustafson để nói rằng mọi workload 10% tuần tự có thể chạy nhanh 7,3 lần trên 8 lõi. Phải nêu **cách định nghĩa và scale dữ liệu**, cách phần tuần tự tăng theo dữ liệu và giả định chi phí.

### 7.6. Overhead làm speedup thực tế giảm

Thực tế có thể mô hình hóa:

\[
T_p \approx
T_{\mathrm{serial}}
+\frac{T_{\mathrm{parallel}}}{p}
+T_{\mathrm{overhead}}(p).
\]

Trong đó \(T_{\mathrm{overhead}}(p)\) có thể gồm:

- Tạo/hủy thread hoặc task.
- Sao chép/phân phối dữ liệu.
- Đồng bộ barrier, lock, atomic contention.
- Cache coherence, false sharing.
- Load imbalance, worker chậm nhất.
- NUMA remote access, bộ nhớ và I/O tranh chấp.

Với dữ liệu nhỏ, overhead có thể **lớn hơn phần thời gian tiết kiệm** từ song song hóa. Một vòng lặp cộng 100 số không nhất thiết nhanh hơn khi chia cho 32 worker.

### 7.7. Amdahl không phải lý do bỏ qua tối ưu đa lõi

Định luật Amdahl cho thấy nên **tìm phần tuần tự và overhead**, không phải kết luận “đa lõi không có ích”. Các cách cải thiện:

1. Tìm nguyên nhân phần tuần tự: I/O, lock, cấu trúc dữ liệu, thuật toán.
2. Giảm vùng khóa hoặc thiết kế dữ liệu độc lập hơn.
3. Dùng batch đủ lớn để giảm chi phí điều phối.
4. Cân bằng số lượng và kích thước tác vụ.
5. Đo scalability theo số worker thay vì chỉ nhìn p.
6. Phân biệt throughput của nhiều yêu cầu độc lập với latency của một yêu cầu cần nội bộ song song.

Thậm chí một hệ thống với từng request hoàn toàn tuần tự vẫn có thể tận dụng nhiều lõi để phục vụ **nhiều request đồng thời**, nếu hệ thống không vướng nút thắt khác.

## 8. Lõi không đồng nhất, SMT, turbo và giới hạn công suất

### 8.1. Không phải mọi lõi có cùng tốc độ

Một số CPU có **lõi hiệu năng cao (performance cores)** và **lõi tiết kiệm điện (efficiency cores)**. Các lõi có thể khác ở:

- Tần số danh nghĩa và giới hạn boost.
- Pipeline width, instruction throughput và cache.
- Mục tiêu hiệu năng/điện năng.
- Hỗ trợ và hiệu quả của SMT.
- Khả năng chịu tải trong thời gian dài.

Trên CPU không đồng nhất, “12 lõi” không cho biết tổng hiệu năng bằng “12 lần một lõi”. Cần biết loại lõi, **lịch thực thi của OS** và workload được xếp vào những lõi nào.

### 8.2. Bộ lập lịch có thể chuyển luồng giữa các lõi

OS scheduler phân phối software threads tới những processor logic sẵn có. Một luồng có thể di chuyển giữa lõi mạnh và lõi yếu tùy chính sách, tải, affinity, mục tiêu tiết kiệm pin và cơ chế của hệ thống.

Điều này làm số liệu benchmark **dao động**: hai lần chạy cùng mã có thể đi qua các lõi, tần số và trạng thái cache khác nhau. Khi phân tích, nên ghi **CPU model, OS, chính sách nguồn điện, affinity/pinning** nếu sử dụng, và tránh khẳng định pinning luôn tốt hơn cho người dùng thật.

### 8.3. SMT có lợi khi có khoảng trống tài nguyên

Giả sử một hardware thread thường chờ memory, trong khi execution units còn rỗi. Chạy thêm hardware thread trên cùng lõi có thể **lấp những khoảng trống**, giúp throughput tổng tăng.

Nhưng nếu thread đầu đã sử dụng gần hết execution units, cache và băng thông, thread thứ hai có thể **tranh tài nguyên**. Vì vậy:

\[
\text{Throughput với SMT}\neq
\text{Throughput 1 thread}\times
\text{số hardware threads}
\]

theo một quy tắc cố định. Lợi ích/thiệt hại phụ thuộc workload, vi kiến trúc và cách đo; benchmark phải kiểm tra cả **throughput** lẫn **tail latency** nếu là dịch vụ.

### 8.4. Turbo một lõi không phải turbo toàn lõi

Một CPU có thể đạt tần số rất cao khi **một số lõi hoạt động** và còn ngân sách nhiệt/công suất. Khi mọi lõi cùng hoạt động nặng, package có thể phải giảm tần số để không vượt giới hạn.

Ví dụ giả định:

- 1 lõi đang chạy: f = 5,0 GHz.
- 8 lõi cùng chạy tải lớn: mỗi lõi khoảng 3,5 GHz.
- 8 lõi, môi trường nóng kéo dài: khoảng 3,0 GHz.

Nhân **5,0 GHz × 8 lõi** để dự đoán hiệu năng multi-core liên tục là sai ngay trong mô hình này. Ngoài ra, CPI có thể thay đổi giữa hai mức tải vì contention, nên không thể chỉ thay f mà vẫn mặc định giữ CPI cũ.

### 8.5. Thermal throttling

Khi nhiệt độ hoặc giới hạn điện bị chạm tới, CPU có thể giảm tần số hoặc thay đổi chính sách thực thi nhằm bảo vệ thiết bị và đáp ứng giới hạn nguồn. Hiệu năng của một phép đo **30 giây đầu** có thể khác sau **30 phút**.

Một hệ thống tản nhiệt tốt có thể duy trì tần số cao lâu hơn dưới tải, dù CPU và con số quảng cáo GHz giống nhau. Đối với laptop, chế độ pin/cắm nguồn và thiết kế tản nhiệt có thể thay đổi kết quả đáng kể.

### 8.6. Công suất, năng lượng và hiệu năng trên mỗi watt

**Công suất (power)** có đơn vị watt:

\[
P=\frac{E}{t},
\]

trong đó E là năng lượng (joule) tiêu thụ trong thời gian t. Với công suất gần như hằng số trong khoảng đo:

\[
E\approx P\times T.
\]

Giả sử hai cách hoàn thành cùng một công việc:

| Phương án | Công suất CPU trung bình *giả định* | Thời gian | Năng lượng |
| --- | ---: | ---: | ---: |
| A | 100 W | 10 s | 1.000 J |
| B | 60 W | 12 s | 720 J |

A hoàn thành nhanh hơn nhưng **tiêu thụ nhiều năng lượng hơn** trong ví dụ. Nếu tối ưu theo pin hoặc tổng chi phí điện, B có thể phù hợp hơn; nếu deadline dưới 11 giây là bắt buộc, A đáp ứng còn B không.

**Không đồng nhất công suất CPU với công suất toàn máy.** Màn hình, RAM, SSD, mạng, quạt và phần cứng khác cũng tiêu thụ năng lượng; công cụ đo power có phạm vi sensor khác nhau. Một con số TDP/TBP được công bố không phải số watt đo thực tế cho mọi workload.

### 8.7. Mô hình công suất động và giới hạn của nó

Một mô hình điện động thường thấy trong CMOS:

\[
P_{\mathrm{dynamic}}\propto
\alpha C V^2 f,
\]

với \(\alpha\) là hệ số hoạt động chuyển mạch, C là điện dung tương đương, V là điện áp và f là tần số. Mô hình cho trực giác: tăng tần số thường cần cân nhắc điện áp, và công suất có thể tăng **không tuyến tính**.

Đây **không phải công thức đo công suất toàn CPU**: còn có leakage/static power, các miền nguồn, nhiệt độ và cơ chế clock/power gating. Vì vậy “tăng GHz 20% làm chương trình nhanh 20% và công suất chỉ tăng 20%” không phải kết luận có căn cứ.

### 8.8. Số lõi và nhu cầu phần mềm

Khi chọn CPU:

- Công việc có một luồng nặng và vài tác vụ nhẹ: ưu tiên **single-thread performance**, latency và nguồn điện.
- Nhiều job độc lập chạy song song: cân nhắc **throughput đa lõi**, RAM và I/O đủ.
- Công việc memory-bound: băng thông RAM/cache có thể quan trọng hơn thêm lõi.
- Laptop di động: hiệu năng duy trì trên pin và nhiệt có thể quyết định trải nghiệm.
- Server nhiều người dùng: throughput, tail latency, hiệu năng/watt và chi phí vận hành quan trọng.

Không nên kết luận lõi nhiều hơn “lãng phí” nếu workload dùng nhiều tiến trình; cũng không nên mua CPU lõi cao nhất mà bỏ qua **tần số duy trì, loại lõi và tài nguyên hệ thống**.

## 9. Bộ nhớ, cache và băng thông: lý do CPI biến đổi

### 9.1. CPU có thể nhanh nhưng chờ dữ liệu

Một lệnh tính tổng cần nạp phần tử từ bộ nhớ. Nếu dữ liệu đã nằm trong **L1 cache**, truy cập thường nhanh hơn rất nhiều so với trường hợp cần lấy từ DRAM. Một chương trình đọc dữ liệu ngẫu nhiên trong cấu trúc có nhiều con trỏ có thể bị chi phối bởi **cache misses** hơn là thiếu đơn vị cộng.

Sơ đồ khái niệm:

~~~mermaid
flowchart LR
    A["Lõi CPU / registers"] --> B["L1 cache"]
    B --> C["L2 cache"]
    C --> D["L3 / LLC nếu có"]
    D --> E["DRAM"]
    E --> F["Storage / network khi cần dữ liệu ngoài RAM"]
~~~

Không phải mọi hệ thống có đúng ba cấp cache; cấu trúc cache có thể riêng hoặc chia sẻ giữa lõi. Đây là **thứ bậc truy cập điển hình**, không phải đường đi cứng cho mọi yêu cầu tải.

### 9.2. Cache locality

**Spatial locality:** một truy cập có xu hướng gần những địa chỉ sắp được truy cập. Duyệt một mảng liên tiếp thường tận dụng spatial locality và cache-line tốt.

**Temporal locality:** dữ liệu vừa dùng có thể được dùng lại sớm. Một vòng lặp tính toán lặp nhiều lần trên tập dữ liệu nhỏ vừa cache thường hưởng lợi từ temporal locality.

Hai thuật toán cùng \(O(n)\) có thể khác tốc độ rất lớn vì layout:

~~~python
def sum_sequential(values: list[int]) -> int:
    return sum(values)
~~~

Ví dụ trên đơn giản nhưng cần lưu ý: Python list phổ biến lưu **tham chiếu tới object**, không phải array số nguyên đóng gói giống `int[]` của C. Khi tối ưu dữ liệu số quy mô lớn, typed arrays/NumPy hoặc mảng native có thể có layout và vectorization khác.

### 9.3. Latency và bandwidth khác nhau

**Memory latency:** thời gian để hoàn thành một yêu cầu đọc cụ thể, thường tính bằng ns hoặc chu kỳ.

**Memory bandwidth:** lượng dữ liệu có thể chuyển mỗi giây khi có nhiều truy cập phù hợp, thường tính bằng GB/s.

Một hệ thống có bandwidth lớn chưa chắc có latency đọc ngẫu nhiên thấp. Nếu chương trình liên tục **đuổi theo con trỏ**, mỗi lần đọc phụ thuộc địa chỉ nhận được ở lần trước, khó có nhiều yêu cầu memory song song và dễ bị giới hạn bởi **latency**. Nếu đọc một mảng lớn tuần tự có thể có nhiều yêu cầu độc lập, **bandwidth** lại quan trọng.

### 9.4. Ví dụ trần băng thông bộ nhớ

Giả sử một thuật toán phải đọc tuần tự tối thiểu **80 GB dữ liệu** từ RAM và hệ thống có **băng thông hữu hiệu** 40 GB/s cho workload đó. Chỉ thời gian chuyển dữ liệu đã có cận:

\[
T_{\mathrm{memory}}\ge
\frac{80\ \mathrm{GB}}{40\ \mathrm{GB/s}}=2\ \mathrm{s}.
\]

Đây là cận dựa trên giả định dữ liệu thực sự phải đi qua RAM và băng thông đạt được là 40 GB/s, chưa tính chi phí khác. Thêm 16 lõi arithmetic rất nhanh không thể làm việc chuyển **80 GB qua liên kết 40 GB/s** nhanh dưới 2 giây trong cùng mô hình.

### 9.5. Memory-level parallelism

CPU có thể giữ **nhiều yêu cầu cache miss đang chờ** và tiếp tục làm việc với lệnh độc lập. Nếu tải cho phép, độ trễ của các lần miss có thể overlap, nên tổng stall không nhất thiết bằng:

\[
\text{số cache misses}\times
\text{latency của một miss}.
\]

Ngược lại, khi mọi lần tải phụ thuộc nhau, số yêu cầu đồng thời có thể rất thấp. Đây là lý do hai chương trình có **cùng tỷ lệ cache miss** vẫn có CPI rất khác nhau.

### 9.6. Branch prediction và pipeline flush

Các nhánh như `if`, `while` hoặc nhảy điều kiện khiến CPU phải dự đoán luồng thực thi để giữ pipeline bận. Một dự đoán sai có thể làm CPU phải hủy công việc đầu cơ và tiếp tục từ đường đúng.

Một nhánh dễ dự đoán có thể gây chi phí thấp; một nhánh khó dự đoán có thể làm CPI tăng. Tác động còn phụ thuộc depth pipeline, khả năng phục hồi và khả năng overlap với công việc khác.

Không nên xem “mỗi `if` tốn đúng 15 chu kỳ” như chân lý. Muốn tối ưu, phải đo **branch misses** và xem phần code ấy thực sự chiếm bao nhiêu thời gian.

### 9.7. Roofline model: arithmetic intensity và giới hạn tài nguyên

Trong tính toán khoa học, **roofline model** nối:

- **Peak compute throughput** (ví dụ FLOP/s).
- **Memory bandwidth** (byte/s).
- **Arithmetic intensity** \(I\) (số phép tính trên mỗi byte truyền từ cấp bộ nhớ đang xét).

Một cận thông lượng đơn giản:

\[
P_{\mathrm{achievable}}\le
\min\left(
P_{\mathrm{peak}},
I\times B_{\mathrm{memory}}
\right).
\]

Ví dụ một thuật toán có \(I=2\) FLOP/byte, bandwidth hữu hiệu \(B=40\) GB/s. Trần từ bộ nhớ là khoảng \(80\) GFLOP/s. Nếu peak compute của chip là \(400\) GFLOP/s, tăng năng lực arithmetic mà **không tăng intensity/bandwidth** có thể không tăng throughput tương ứng.

Mô hình này dùng **định nghĩa FLOP và byte chuyển dữ liệu nhất quán**; peak FLOP/s của SIMD/accelerator, loại phép tính, chế độ precision và cache level phải được nói rõ. Không dùng một con số peak quảng cáo để kết luận hiệu năng của một thuật toán dùng chủ yếu số nguyên hoặc nhánh.

### 9.8. Cache coherence và false sharing

Khi nhiều lõi đọc/ghi bộ nhớ được chia sẻ, hệ thống phải duy trì những quy tắc nhất quán cache phù hợp với memory model. Một hiện tượng đáng chú ý:

**False sharing** xảy ra khi các luồng sửa **những biến logic khác nhau** nhưng chúng nằm trong cùng một cache line, khiến các lõi phải chuyển quyền sở hữu line qua lại hoặc gây traffic coherence.

Ví dụ hai worker độc lập tăng hai bộ đếm được đặt sát nhau. Dù không có alias tới **cùng một biến**, hai bộ đếm vẫn có thể tranh **cùng cache line**. Padding/alignment hoặc phân tách dữ liệu có thể cải thiện hiệu năng, nhưng làm tăng bộ nhớ và cần chứng cứ đo đạc.

**Aliasing ở tầng ngôn ngữ và false sharing ở tầng cache không phải cùng hiện tượng.** Cả hai đều cho thấy chỉ đếm số lõi hoặc GHz không thể dự đoán hết hiệu năng.

### 9.9. NUMA và đặt dữ liệu

Trên một số máy chủ nhiều socket/NUMA node, truy cập RAM **gần lõi đang chạy** có thể có độ trễ/băng thông khác với truy cập RAM thuộc node khác. Di chuyển thread giữa node hoặc cấp phát dữ liệu ở node không phù hợp có thể làm tốc độ giảm.

Benchmark cần cân nhắc **affinity, memory placement, first-touch policy và tính lặp lại của workload**, nhất là ở máy nhiều CPU socket. Một CPU nhiều lõi có thể có throughput rất cao nhưng một chương trình dùng bộ nhớ từ xa vẫn có latency bất lợi.

## 10. Hiểu đúng thời gian CPU, thời gian thực và các bộ đếm

### 10.1. Wall-clock time là trải nghiệm người dùng

**Elapsed time (wall-clock time)** là khoảng thời gian thực từ khi một thao tác bắt đầu tới khi hoàn thành:

\[
T_{\mathrm{wall}}=
t_{\mathrm{end}}-t_{\mathrm{start}}.
\]

Nó bao gồm thời gian chờ disk, network, scheduling, lock và bất kỳ khoảng dừng nào trong pipeline, tùy điểm đo. Nếu một request HTTP mất 500 ms để trả lời, người dùng thường quan tâm **500 ms wall-clock**, không chỉ số chu kỳ CPU tiêu tốn.

### 10.2. CPU time là thời gian được tính cho xử lý CPU

Nhiều hệ điều hành/công cụ báo:

- **User CPU time:** thời gian CPU cho mã ở user mode.
- **System CPU time:** thời gian CPU trong kernel thay mặt tiến trình/thao tác được đo theo chính sách accounting.
- **Total process CPU time:** tổng thời gian CPU được tính cho các luồng của tiến trình.

Một chương trình có bốn luồng CPU-bound thực sự chạy trên bốn lõi trong **một giây wall-clock** có thể tích lũy **khoảng bốn giây CPU time**. Điều này **không có nghĩa đồng hồ chạy sai**; CPU time cộng mức tiêu thụ trên nhiều processor logic.

Ngược lại, một tiến trình chờ network 10 giây có thể dùng rất ít CPU time nhưng wall-clock gần 10 giây.

### 10.3. CPU utilization không phải IPC

Một công cụ báo **CPU utilization 100%** có thể có những quy ước:

- 100% của **một processor logic**.
- 100% của **tổng khả năng hệ thống**.
- 100% là **một luồng được lên lịch chạy liên tục** theo accounting.

Phải xác định định nghĩa của công cụ. Trên CPU có 16 logical processors, một process dùng 100% **của một core-equivalent** có thể chỉ chiếm khoảng \(1/16\) tổng thời gian processor logic, nếu công cụ chuẩn hóa theo toàn hệ thống.

Ngoài ra, một luồng được lên lịch liên tục nhưng chờ DRAM hoặc có nhiều pipeline stalls vẫn có thể hiện **utilization cao** theo accounting trong khi IPC thấp. Đừng suy “CPU 100%” tương đương “execution units đang đạt peak throughput”.

### 10.4. Clock cycles theo công cụ nào?

Các counter phần cứng có thể có loại như **core cycles**, **reference cycles**, **unhalted cycles**, **fixed-function counters** hoặc sự kiện riêng của vi kiến trúc. Tùy CPU:

- Một counter tăng theo clock thực tế của lõi khi đủ điều kiện.
- Một counter khác có thể tăng theo reference clock không đổi theo turbo.
- Một số counter chỉ đếm khi processor ở trạng thái *unhalted*.
- Bộ đếm có thể áp dụng cho một thread, một lõi hoặc một miền rộng hơn.

Vì vậy nếu lấy `cycles` chia `instructions` để tính CPI, phải xác nhận **counter thực sự thuộc cùng chủ thể, cùng khoảng và cùng chính sách đếm**. Không thể lấy reference cycles của toàn socket chia instructions của một process rồi coi là CPI của process.

### 10.5. Vì sao công thức \(T=IC\times CPI/f\) có phạm vi giới hạn?

Trên một lõi với tần số f ổn định và số chu kỳ C dành cho công việc đang xét, \(T=C/f\) là trực giác đúng. Nhưng trên hệ thống thật:

1. **Tần số thay đổi** theo thời gian vì DVFS/turbo.
2. Process có thể bị **preempt** hoặc chuyển lõi.
3. Multi-thread process có thể cộng **cycles từ nhiều lõi**.
4. Một workload có thời gian **đợi I/O hoặc lock** mà không tiêu tốn cycles tương ứng.
5. Core-cycle counter và clock domain có thể khác tần số hiển thị.

Nếu f biến thiên, mô hình thời gian theo từng khoảng i là:

\[
T\approx\sum_i\frac{C_i}{f_i},
\]

với điều kiện \(C_i\) và \(f_i\) đo nhất quán trên các khoảng thực thi của **cùng luồng/miền CPU**, và chưa tính thời gian chờ ngoài CPU. Lấy một số **tần số quảng cáo** thay cho mọi \(f_i\) có thể gây sai số lớn.

### 10.6. CPU time đa lõi không tính bằng một CPI toàn tiến trình đơn giản

Ví dụ hai luồng độc lập:

- Luồng A chạy một giây trên lõi thứ nhất.
- Luồng B chạy một giây trên lõi thứ hai.

**Wall-clock** của phần chạy song song lý tưởng khoảng **1 giây**, nhưng tổng CPU time khoảng **2 giây**. Nếu cộng \(IC_A+IC_B\) và \(C_A+C_B\) rồi chia cho một f, ta đang mô hình hóa **tổng core-time** chứ không phải tự động tính được **elapsed time**.

Để dự đoán wall-clock của một chương trình đa luồng cần hiểu **lịch song song, đường găng (critical path), đồng bộ, contention và overhead**, không chỉ một tổng instruction count.

### 10.7. Những đại lượng chuẩn khi đọc profiler

| Đại lượng | Diễn giải khái quát | Giới hạn |
| --- | --- | --- |
| Wall time | Thời gian người gọi chờ | Bao gồm I/O/scheduling, không chỉ CPU |
| Process CPU time | Tổng thời gian CPU được accounting cho process | Có thể lớn hơn wall time với nhiều luồng |
| Cycles | Chu kỳ theo counter và phạm vi đã định | Phụ thuộc clock domain, trạng thái và multiplexing |
| Instructions retired | Số lệnh đã hoàn tất theo quy tắc counter | Không đo công việc hữu ích tương đương giữa ISA |
| CPI/IPC | Cycles/instructions hoặc nghịch đảo | Dễ sai nếu counter khác phạm vi |
| Cache misses | Sự kiện thiếu cache theo cấp/loại | Không suy trực tiếp tổng ns stall |
| Branch misses | Sự kiện dự đoán nhánh sai | Chỉ là một nguyên nhân của chi phí |
| Context switches | Số lần chuyển ngữ cảnh được ghi nhận | Số lượng chưa cho biết chi phí của từng lần |
| Page faults | Một loại sự kiện hệ thống bộ nhớ ảo | Có nhiều loại với độ trễ khác nhau |
| LLC bandwidth / DRAM bandwidth | Lưu lượng dữ liệu tại cấp bộ nhớ tương ứng | Phải phân biệt đọc/ghi và định nghĩa đo |

Các chỉ số chỉ hữu ích khi người phân tích trả lời được **counter nào, phạm vi nào, khoảng thời gian nào và phép đo đó đã được chuẩn hóa hay chưa**.

### 10.8. Counter có thể bị multiplex hoặc có sai lệch

Một CPU có số bộ đếm phần cứng giới hạn. Nếu công cụ muốn theo dõi nhiều sự kiện hơn số counter đồng thời hỗ trợ, nó có thể **multiplex**: đo một số sự kiện ở các khoảng khác nhau rồi ngoại suy.

Kết quả cần đọc **thời gian thực sự được đo, hệ số scale và độ tin cậy**. Các phép đo lấy mẫu (*sampling*) có thể làm thay đổi kết quả do overhead, bỏ sót các hàm rất ngắn hoặc bị sai lệch theo tần suất ngắt. Một phép đo hoàn hảo về mặt công cụ không tự giải quyết các lỗi **đặc tả workload và điều kiện thí nghiệm**.

## 11. Các số GHz/lõi/CPI dễ bị hiểu sai khi so CPU

### 11.1. Kịch bản A: một luồng CPU-bound

Giả sử ứng dụng chạy một luồng chính duy nhất, không tạo worker song song cho phần nặng nhất.

| CPU giả định | Lõi | f thực của lõi dùng | IPC trên workload | Tốc độ lệnh mô hình |
| --- | ---: | ---: | ---: | ---: |
| A | 16 | 3,0 GHz | 1,0 | 3,0 G instr/s |
| B | 8 | 4,0 GHz | 1,5 | 6,0 G instr/s |

Nếu IC bằng nhau, không có giới hạn khác và IPC đo nhất quán, B có thể **nhanh gấp đôi cho luồng ấy** dù chỉ có nửa số lõi. Nhưng khi chạy **nhiều tác vụ độc lập**, A vẫn có thể có throughput tổng cao hơn hoặc thấp hơn tùy hiệu năng thực của mọi lõi và tài nguyên chung.

### 11.2. Kịch bản B: mười sáu job độc lập

Nếu có mười sáu tác vụ CPU-bound độc lập và CPU có đủ lõi cùng hiệu năng, chạy song song có thể giảm thời gian hoàn thành cả batch. Song số lõi không đủ: nếu mười sáu luồng đều bão hòa RAM hoặc mỗi lõi giảm turbo khi toàn tải, tốc độ thực có thể khác rất nhiều.

Trong workload mà mỗi job chủ yếu chờ network, CPU có ít lõi vẫn có thể điều phối **rất nhiều I/O đồng thời** mà không cần một lõi riêng cho mỗi job.

### 11.3. Kịch bản C: cùng lõi, khác cách biểu diễn dữ liệu

Thuật toán A dùng mảng dữ liệu liên tiếp, thuật toán B dùng danh sách liên kết phải theo con trỏ. Cả hai có độ phức tạp \(O(n)\), nhưng A thường thuận lợi hơn về spatial locality; B có thể bị latency của mỗi cache miss trên đường phụ thuộc.

Do đó hai máy có cache/memory subsystem khác nhau có thể **đổi thứ hạng** tùy thuật toán, dù GHz và số lõi giống nhau.

### 11.4. Kịch bản D: SIMD thay đổi công việc trên mỗi lệnh

Giả sử CPU A xử lý một phần tử mỗi lệnh scalar, CPU B dùng một vector instruction xử lý nhiều phần tử. B có thể retire **ít lệnh hơn** và đạt throughput dữ liệu cao hơn dù IPC lệnh kiến trúc của nó thấp hơn. Với cùng bài toán số học, số **phần tử/giây** có thể là thước đo thực tế hơn **instructions/giây**.

Việc vectorize được hay không phụ thuộc **loại dữ liệu, căn chỉnh, phụ thuộc vòng lặp, chính sách dấu phẩy động, compiler và hỗ trợ ISA**. Không thể chỉ lấy độ rộng vector danh nghĩa nhân thẳng vào speedup thực.

### 11.5. Kịch bản E: compiler và thuật toán chi phối hơn CPU

Một thuật toán tìm kiếm tuyến tính mất \(O(n)\), còn binary search trên dữ liệu đã sắp xếp mất \(O(\log n)\) lượt so sánh. Với dữ liệu đủ lớn và điều kiện bài toán phù hợp, thay thuật toán có thể đem lại cải thiện lớn hơn đổi CPU.

Tuy vậy binary search yêu cầu **dữ liệu đã sắp xếp**, và việc cập nhật/duy trì thứ tự có chi phí; một chiến lược hash lookup có đánh đổi khác. Không thể gọi một thuật toán nhanh hơn mà bỏ qua tiền điều kiện hoặc công việc chuẩn bị.

### 11.6. Kịch bản F: server với database ở ngoài

Một API nhận yêu cầu, gọi DB, chờ mạng, serialize JSON rồi trả dữ liệu. Nếu 80% wall time là **đợi DB/network**, tăng tốc phần CPU còn lại vô hạn vẫn chỉ giảm thời gian tối đa theo Amdahl:

\[
S_{\max}=\frac{1}{0{,}8}=1{,}25,
\]

trong mô hình tách **80% không thể cải thiện bằng CPU** và **20% CPU được tăng tốc vô hạn**. Đây là bài toán Amdahl về một thành phần cải thiện; phần “tuần tự” ở đây được hiểu là **phần thời gian không bị ảnh hưởng bởi tối ưu đang xét**, không phải kết luận DB luôn là code tuần tự.

Điểm này giải thích vì sao nâng CPU có thể không giải quyết **latency API** nếu nút thắt chủ yếu nằm ở truy vấn hoặc network.

### 11.7. Kịch bản G: CPU cùng tên nhưng điều kiện nguồn điện khác

Một laptop có thể đạt tần số boost trong phép đo ngắn, rồi giảm vì giới hạn nhiệt hoặc nguồn điện. Một desktop có hệ thống làm mát lớn có thể giữ hiệu năng liên tục khác hẳn dù thông số GHz danh nghĩa gần nhau.

So sánh **chạy benchmark 5 giây trên pin** với **30 phút ở nguồn cắm điện** không phải so công bằng CPU thuần nếu không nêu mục đích thực tế.

### 11.8. Bảng kết luận nhanh từ các con số

| Nhận xét nhìn trên thông số | Có được kết luận điều gì? | Chưa đủ kết luận |
| --- | --- | --- |
| A có GHz cao hơn B | A có clock cao hơn ở điều kiện được nêu | A xử lý cùng bài toán nhanh hơn |
| A có nhiều lõi vật lý hơn | Có tiềm năng chạy thêm các luồng song song | A nhanh hơn với một luồng |
| A có nhiều logical processors hơn | OS có thêm ngữ cảnh phần cứng để lập lịch | Tài nguyên thực thi tăng tỷ lệ 1:1 |
| A có CPI thấp hơn trong một phép đo | Ít cycles trên mỗi lệnh được đếm trong phép đo đó | IC bằng nhau hoặc thời gian thấp hơn |
| A có IPC cao hơn | Nhiều lệnh retired trên mỗi cycle theo counter phù hợp | Nhiều kết quả nghiệp vụ hơn |
| A có bandwidth RAM cao hơn | Có thể chuyển nhiều byte/s hơn trong tình huống đo | Mọi access có latency thấp hơn |
| A có score benchmark cao hơn | A tốt hơn theo công thức score/workload được dùng | A tốt hơn ở mọi ứng dụng |
| A có TDP thấp hơn | Một chỉ tiêu thiết kế nhiệt/công suất được công bố | A luôn tiêu thụ ít joule/job hơn |

Kết luận có giá trị phải gắn với **cùng đầu ra, cùng điều kiện đo và cùng workload**.

## 12. Phương pháp benchmark có thể tái lập

### 12.1. Bắt đầu từ câu hỏi sản phẩm

Trước khi đo, xác định người dùng cần cải thiện điều gì:

- **Latency đơn luồng:** thời gian một tác vụ hoàn tất.
- **Throughput:** số tác vụ chính xác hoàn tất mỗi giây.
- **Batch completion time:** thời gian xử lý toàn bộ tập dữ liệu.
- **Tail latency:** P95/P99 dưới mức tải cụ thể.
- **Performance per watt / energy per job:** công việc mỗi watt hoặc joule cho một nhiệm vụ.
- **Khả năng mở rộng:** tốc độ khi tăng số worker/lõi và mức hiệu quả song song.

Mỗi mục tiêu cần kịch bản đo khác nhau. Benchmark tổng hợp chỉ hữu ích khi nó **đại diện cho nhu cầu** đang đánh giá.

### 12.2. Đặc tả dữ liệu đầu vào và tính đúng

Phải đảm bảo hai máy:

1. Nhận **cùng dữ liệu** hoặc một tập sinh từ quy tắc được công bố với seed rõ.
2. Thực hiện **cùng thuật toán/ngữ nghĩa**, hoặc nêu khác biệt khi so triển khai.
3. Sản sinh **kết quả đúng với cùng tiêu chuẩn**.
4. Không bỏ việc chỉ để giảm thời gian.
5. Có cùng chính sách xử lý lỗi, dữ liệu thiếu hoặc độ chính xác số học.

Nếu một compiler tối ưu bỏ một phép tính vì kết quả không được dùng, phép đo có thể đánh giá **thời gian không làm việc** thay vì tốc độ thuật toán. Nếu hai chương trình khác độ chính xác float hoặc khác thuật toán nén, cần nói rõ trước khi so.

### 12.3. Cố định và công bố môi trường

Một bản báo cáo nên ghi:

~~~text
CPU model, stepping (nếu cần), kiến trúc và số lõi
Số physical cores và logical processors
RAM: dung lượng, cấu hình kênh, tốc độ nếu biết
OS, kernel/driver, chế độ nguồn điện
Phiên bản compiler/runtime, build flags, ISA target
Nhiệt độ môi trường hoặc điều kiện làm mát quan trọng
Nguồn điện: pin/cắm, power limits nếu có
Số worker/threads, affinity/NUMA nếu áp dụng
Workload: input size, dữ liệu, kết quả tham chiếu
Khoảng đo: cold start/warm-up/steady state
Thống kê: số lượt chạy, median, spread, P95/P99
Giới hạn: I/O, RAM, thời gian, các yếu tố không kiểm soát
~~~

Không phải mọi bài benchmark nhỏ cần từng thông số chi tiết như một công bố khoa học, nhưng **các điều kiện có thể đổi kết luận** phải được ghi đủ để kiểm tra lại.

### 12.4. Warm-up và trạng thái cache

Một lần chạy đầu có thể phải:

- Nạp executable và thư viện.
- Khởi tạo runtime/JIT, tạo code cache.
- Đọc dữ liệu từ storage vào page cache.
- Chạm vào các trang RAM lần đầu.
- Thiết lập kết nối DB/mạng.

Những lần sau có thể nhanh hơn nhờ warm cache; hoặc chậm hơn nếu nhiệt làm CPU giảm tần số. **Cần đo cả cold và warm khi cả hai đều quan trọng**, không tùy ý bỏ các lượt chậm chỉ để số đẹp.

### 12.5. Số lần lặp và thống kê

Với phép đo ngắn, nhiễu từ OS scheduling và timer có thể lớn. Nên đo **nhiều lần**, báo median và khoảng phân tán, có thể kèm P95/P99 nếu có đủ số mẫu phù hợp.

Không nên khẳng định “P99 tốt hơn” từ **năm lần chạy**. P99 yêu cầu đủ mẫu và cách lấy mẫu phù hợp với traffic, đồng thời cần xem những lần lỗi, timeout hoặc bị gián đoạn có được tính hay không.

### 12.6. Nên dùng timer nào?

Để đo **wall-clock elapsed time** trong Python:

~~~python
from time import perf_counter


def measure_elapsed_seconds(operation) -> tuple[object, float]:
    start = perf_counter()
    result = operation()
    elapsed = perf_counter() - start
    return result, elapsed


result, seconds = measure_elapsed_seconds(lambda: sum(range(10_000)))
assert result == 49_995_000
print(f"Elapsed: {seconds:.6f} s")
~~~

Đây là **mã minh họa**, chưa chạy trong bài. `perf_counter` được thiết kế để đo khoảng thời gian có độ phân giải cao theo runtime, thích hợp cho elapsed time, nhưng số đo vẫn chứa overhead của Python, timer, OS và công việc khác.

Nếu muốn đo **CPU time** của process trong Python có thể tham khảo `time.process_time()`, nhưng nó có phạm vi khác `perf_counter()`. Không nên dùng chênh lệch CPU time để tuyên bố người dùng đã chờ đúng ngần ấy giây trong chương trình có I/O hoặc đa luồng.

### 12.7. Tránh phép đo quá ngắn

Nếu một hàm chỉ tốn vài chục nano giây trong mã native, gọi timer trước/sau từng lượt có thể làm overhead của phép đo áp đảo. Hãy dùng **một vòng lặp đủ lớn hoặc benchmark harness** có cơ chế tránh compiler loại bỏ công việc và hiệu chỉnh overhead.

Trong C/C++, lặp trên hằng số rồi không sử dụng kết quả có thể bị tối ưu toàn bộ. Vì vậy các thư viện benchmark chuyên dụng thường có cách giữ giá trị **quan sát được** để compiler không loại bỏ phép đo, đồng thời hạn chế I/O trong vùng đo.

### 12.8. Kiểm soát nguồn gây nhiễu

Những biến cần cân nhắc:

- Các tiến trình nền, antivirus, cập nhật và indexing.
- CPU thermal state và power management.
- Khác biệt NUMA, affinity và cache warmth.
- GC/JIT và các tác vụ runtime nền.
- Ổ đĩa đang bận, network jitter, DB cache.
- Memory pressure, page faults và paging.
- Branch/data-dependent performance của đầu vào.

Trong nhiều tình huống không thể loại bỏ hết nhiễu; lúc ấy cần **nhiều mẫu, randomization thứ tự thử nghiệm và mô tả hạn chế**, không tự tuyên bố kết quả hoàn toàn chính xác tới từng phần nghìn giây.

### 12.9. So nhiều CPU bằng cách chạy lặp xen kẽ

Nếu phép đo kéo dài, điều kiện môi trường có thể thay đổi theo thời gian. Chỉ chạy CPU A tất cả lượt vào buổi sáng và CPU B vào buổi chiều có thể làm kết quả chịu ảnh hưởng của tải, nhiệt hoặc công suất.

Khi có thể, thiết kế lượt chạy theo nhóm, đảo thứ tự hoặc dùng các mốc đối chứng để phát hiện drift. Tuy nhiên với hai máy vật lý khác nhau, một loạt biến như bo mạch, RAM, tản nhiệt, OS có thể không đồng nhất; phải gọi đó là **so cấu hình hệ thống** nếu không cô lập được CPU.

### 12.10. Đưa kết quả về cùng đơn vị và phân tích nguyên nhân

Một báo cáo tốt có thể ghi:

~~~text
Workload: 5 triệu bản ghi, kết quả tham chiếu đã xác minh
Thời gian CPU A: median X s; P95 Y s (N lượt)
Thời gian CPU B: median Z s; P95 W s (N lượt)
Speedup của B: X/Z (tính từ median theo quy ước nêu rõ)
Throughput: bản ghi/s hoặc request/s
Tần số hiệu dụng và số worker:
Instructions, cycles, IPC (nếu counter đáng tin):
LLC misses, bandwidth, branch misses (nếu có):
Peak RAM và năng lượng (nếu có đo):
Kết luận: workload nào thắng và các giới hạn:
~~~

Các ký hiệu X/Y/Z/W trên là **chỗ điền phép đo**, không phải số liệu có sẵn. Không nên từ một biểu đồ IPC cao đi đến kết luận “CPU tốt hơn mọi mặt”; luôn kết nối counter với **thời gian và kết quả của workload**.

## 13. Các công thức thực hành và một bộ tính mô hình

### 13.1. Tóm tắt các mối quan hệ toán học

| Quan hệ | Công thức | Phạm vi |
| --- | --- | --- |
| Thời gian một chu kỳ | \(t_{\mathrm{cycle}}=1/f\) | Một miền clock có f được xác định |
| CPI | \(CPI=C/IC\) | Cycles và instructions đếm nhất quán, \(IC>0\) |
| IPC | \(IPC=IC/C=1/CPI\) | Cycles và instructions cùng phạm vi, \(C>0\) |
| CPU execution time mô hình | \(T=IC\cdot CPI/f\) | f không đổi hoặc hiệu dụng tương thích |
| Speedup B so với A | \(S=T_A/T_B\) | Hai bên hoàn thành cùng công việc |
| Parallel efficiency | \(E(p)=S(p)/p\) | p worker đồng nhất trong định nghĩa |
| Amdahl | \(S(p)=1/(s+(1-s)/p)\) | Workload cố định, song song hóa lý tưởng |
| Gustafson | \(S_G(p)=p-\alpha(p-1)\) | Mô hình workload tăng theo khả năng xử lý |
| Năng lượng trung bình | \(E\approx P_{\mathrm{avg}}T\) | Power trung bình đo cùng ranh giới với T |
| Cận bandwidth | \(T_{\mathrm{transfer}}\ge D/B_{\mathrm{eff}}\) | D byte thật phải đi qua băng thông hữu hiệu B |

Không nên nhét tất cả vào một công thức duy nhất. Ví dụ trong chương trình nhiều luồng, **Amdahl mô hình hóa lịch song song** còn \(IC\times CPI/f\) mô hình hóa chi phí thực thi trên một lõi/phạm vi phù hợp. Muốn dự đoán cả hệ thống, phải nối chúng bằng **giả định rõ ràng**, không dùng tổng IC đa lõi để thay thế đường găng.

### 13.2. Một bộ tính minh họa không phụ thuộc CPU thực

~~~python
def cpu_seconds(
    instruction_count: float,
    cycles_per_instruction: float,
    frequency_hz: float,
) -> float:
    """Tính thời gian CPU mô hình với tần số ổn định.

    Không dự đoán wall time khi có I/O, preemption hoặc multi-core.
    """
    if instruction_count < 0:
        raise ValueError("IC không được âm")
    if cycles_per_instruction <= 0:
        raise ValueError("CPI phải dương")
    if frequency_hz <= 0:
        raise ValueError("Tần số phải dương")
    return instruction_count * cycles_per_instruction / frequency_hz


def amdahl_speedup(serial_fraction: float, workers: int) -> float:
    """Cận lý tưởng khi workload và phần tuần tự giữ cố định."""
    if not (0 <= serial_fraction <= 1):
        raise ValueError("serial_fraction phải nằm trong [0, 1]")
    if type(workers) is not int or workers < 1:
        raise ValueError("workers phải là số nguyên dương")
    return 1.0 / (
        serial_fraction + (1 - serial_fraction) / workers
    )


assert cpu_seconds(6e9, 1.5, 3e9) == 3.0
assert abs(amdahl_speedup(0.2, 4) - 2.5) < 1e-12
assert amdahl_speedup(1.0, 100) == 1.0
~~~

Đây là **mã ví dụ toán học**, không đo counter hay benchmark phần cứng. Nó giả định đầu vào có nghĩa đúng đơn vị, không xử lý trường hợp `NaN`/`inf` của số thực; nếu dùng trong sản phẩm phải bổ sung validation phù hợp.

### 13.3. Phân tích độ nhạy khi cải thiện từng yếu tố

Trong mô hình:

\[
T=\frac{IC\cdot CPI}{f},
\]

nếu \(IC\) không đổi và CPI giảm từ 2 xuống 1,5, thời gian giảm một tỷ lệ:

\[
\frac{T_{\mathrm{new}}}{T_{\mathrm{old}}}
=\frac{1{,}5}{2}=0{,}75,
\]

nghĩa là **thời gian giảm 25%**, tốc độ tăng \(2/1{,}5\approx1{,}333\) lần.

Nếu f tăng từ 3 lên 4 GHz và mọi điều kiện khác giữ nguyên:

\[
\frac{T_{\mathrm{new}}}{T_{\mathrm{old}}}
=\frac{3}{4}=0{,}75.
\]

Nhưng “mọi điều kiện khác giữ nguyên” là **giả định có thể không đúng**: tăng tần số có thể làm nhiệt/power ràng buộc, còn CPI có thể đổi khi memory latency tính theo chu kỳ hoặc IPC thay đổi theo loại tải.

### 13.4. CPU-bound và giới hạn bởi một thành phần không cải thiện

Nếu một tác vụ dành tỷ lệ r của thời gian cho phần được tối ưu tăng tốc s lần, phần còn lại không đổi, speedup tổng theo một dạng Amdahl:

\[
S_{\mathrm{total}}=
\frac{1}{(1-r)+r/s}.
\]

Ví dụ phần xử lý CPU chiếm 30% wall-clock, CPU mới làm phần ấy nhanh **2 lần**, còn I/O 70% không đổi:

\[
S_{\mathrm{total}}=
\frac{1}{0{,}7+0{,}3/2}
=\frac{1}{0{,}85}\approx1{,}176.
\]

Thời gian giảm khoảng **15%**, không phải 50%. Dạng công thức này rất hữu ích khi quyết định đầu tư nâng CPU hay tối ưu DB/mạng.

### 13.5. Tổng thời gian một pipeline

Một request có thể trải qua:

~~~text
Receive request
  → Parse input
  → Query DB
  → Calculate result
  → Serialize response
  → Send response
~~~

Với các bước **tuần tự không overlap** và bỏ qua overhead khác:

\[
T_{\mathrm{request}}=
T_{\mathrm{receive}}
+T_{\mathrm{parse}}
+T_{\mathrm{DB}}
+T_{\mathrm{compute}}
+T_{\mathrm{serialize}}
+T_{\mathrm{send}}.
\]

Nhưng ở server bất đồng bộ có thể có overlap giữa các yêu cầu, batch/streaming, queueing và nhiều đường găng. Tổng thời gian CPU của tất cả request **không bằng** tổng wall-clock latency theo cách cộng đơn giản. Mô hình là bước đầu để phân rã nút thắt, không thay thế tracing theo đường đi thật.

### 13.6. So tỷ lệ trên cùng workload, không trộn score

Nếu có ba workload W1/W2/W3, mỗi workload được đo bằng thời gian, có thể tính speedup riêng:

\[
S_i=\frac{T_{A,i}}{T_{B,i}}.
\]

Để có một kết quả tổng hợp, cần công bố **trọng số và cách tổng hợp**. Trung bình cộng của các speedup có thể bị thiên lệch khi tỷ lệ rất lớn hoặc khi một workload được đếm nhiều lần. Một cách tổng hợp tỷ lệ thường gặp là **geometric mean**:

\[
G=\left(\prod_{i=1}^{n}S_i\right)^{1/n}.
\]

Geometric mean có tính chất **nhân các tỷ số**, phù hợp trong một số bộ benchmark chuẩn, nhưng không tự phản ánh **thời gian người dùng thực trả** nếu các workload có tần suất hoặc thời lượng rất khác nhau. Một hệ thống thật cần trọng số theo **mức sử dụng và mục tiêu**.

## 14. Case study: một đội kỹ thuật chọn CPU cho ba workload

### 14.1. Ba ứng viên giả định

Một đội có ba cấu hình giả định để chọn. **Mọi số sau đây được tạo cho bài học**, không mô tả sản phẩm bán trên thị trường:

| Cấu hình | Lõi vật lý | Tần số duy trì một luồng trong phép đo giả định | Tần số duy trì toàn lõi giả định | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| A | 8 | 4,0 GHz | 3,4 GHz | Lõi nhanh, ít lõi |
| B | 16 | 3,0 GHz | 2,7 GHz | Nhiều lõi hơn |
| C | 12 | 3,5 GHz | 3,0 GHz | Trung gian, băng thông RAM giả định tốt hơn |

Các lõi được giả sử đồng nhất **bên trong từng cấu hình**. Cấu hình thực tế có thể có lõi không đồng nhất, SMT hoặc giới hạn power khác; trường hợp đó cần mô hình riêng.

### 14.2. Workload W1: một luồng tính toán tuần tự

Giả sử cùng chương trình/cùng IC là \(IC=8\) tỷ lệnh, nhưng CPI đo được trên workload giả định:

| Cấu hình | f một lõi | CPI | Thời gian mô hình |
| --- | ---: | ---: | ---: |
| A | 4,0 GHz | 1,25 | \(8\times1{,}25/4=2{,}50\) s |
| B | 3,0 GHz | 0,90 | \(8\times0{,}90/3=2{,}40\) s |
| C | 3,5 GHz | 1,00 | \(8\times1{,}00/3{,}5\approx2{,}29\) s |

Trong mô hình W1, **C nhanh nhất**, B thứ hai, A thứ ba. Nếu chỉ nhìn GHz sẽ chọn A, còn nếu chỉ nhìn số lõi sẽ chọn B — cả hai đều sai với **thời gian mô hình W1 đã nêu**.

Đây không phải kết luận CPU nào ngoài đời nhanh hơn; CPI trên workload khác có thể đổi và IC có thể không bằng nhau nếu toolchain khác.

### 14.3. Workload W2: nhiều tác vụ độc lập

Giả sử hệ thống có hàng trăm job độc lập, đủ lớn để mọi lõi bận và **chưa** bão hòa bộ nhớ. Một mô hình throughput cực đơn giản cho các lõi tương tự nhau:

\[
Q\propto
N_{\mathrm{cores}}\times
\frac{f_{\mathrm{all-core}}}{CPI_{\mathrm{all-core}}},
\]

nếu IC/job như nhau, mỗi job chạy trên một lõi và các tài nguyên chung không tạo trần. Lấy CPI all-core **giả định** A = 1,20; B = 1,10; C = 1,05:

| Cấu hình | Lõi | f all-core | CPI giả định | \(Nf/CPI\) (tỷ lệnh/s mô hình) |
| --- | ---: | ---: | ---: | ---: |
| A | 8 | 3,4 GHz | 1,20 | 22,67 |
| B | 16 | 2,7 GHz | 1,10 | 39,27 |
| C | 12 | 3,0 GHz | 1,05 | 34,29 |

Trong mô hình **W2 không contention**, B có throughput lớn nhất. Chỉ số cột cuối không phải “tỷ request/giây”; để đổi sang request/s phải biết **IC/request** và không có overhead khác. Nếu job có thể chạy trên nhiều lõi hoặc chia sẻ bộ nhớ theo cách làm CPI thay đổi, công thức đơn giản cần sửa.

### 14.4. Workload W3: streaming bị giới hạn bởi RAM

Giả sử W3 phải đọc **120 GB** qua một vùng RAM và lượng tính toán trên mỗi byte thấp. Băng thông DRAM **hữu hiệu giả định**:

| Cấu hình | Bandwidth hữu hiệu | Cận thời gian chỉ riêng chuyển 120 GB |
| --- | ---: | ---: |
| A | 30 GB/s | ≥ 4,0 s |
| B | 40 GB/s | ≥ 3,0 s |
| C | 60 GB/s | ≥ 2,0 s |

Trong W3, nếu bottleneck thật là RAM bandwidth và không có khác biệt điều kiện khác, C có lợi thế lớn. Dù B nhiều lõi nhất, thêm lõi không thay băng thông 40 GB/s thành 60 GB/s.

**Không được kết luận tổng chương trình W3 chạy đúng 2 giây trên C.** Đây chỉ là **cận chuyển dữ liệu** dựa trên bandwidth hữu hiệu và số byte phải đi qua RAM; còn compute, synchronization, format và I/O.

### 14.5. Tại sao kết luận đổi giữa các workload?

W1 ưu tiên **single-thread latency**, W2 ưu tiên **throughput đa lõi**, W3 ưu tiên **băng thông bộ nhớ**. Ba phần có nút thắt khác nhau, nên thứ hạng có thể khác:

| Workload | Cấu hình thuận lợi nhất *theo mô hình giả định* | Chỉ số giải thích |
| --- | --- | --- |
| W1: một luồng | C | IC, CPI, f một lõi |
| W2: nhiều job CPU độc lập | B | Số lõi × hiệu năng mỗi lõi toàn tải |
| W3: streaming memory-bound | C | DRAM bandwidth hữu hiệu |

Một nhóm có thể chọn B nếu 90% thời gian làm W2 và chấp nhận W1 chậm hơn chút; chọn C nếu W1/W3 quan trọng; hoặc cần nghiên cứu thêm **giá, điện năng, RAM, I/O và yêu cầu vận hành**.

### 14.6. Nếu yêu cầu thêm P99, điện năng và giá

Khi tối ưu sản phẩm thật, bảng quyết định cần thêm:

- Mỗi job có **deadline** không?
- Có **giá điện/điện năng** và mức tiêu thụ trong tải thực không?
- P99 request latency tại **mức request/giây mục tiêu** như thế nào?
- Có cần số worker lớn cho scalability hay một lõi nhanh cho critical path?
- Hệ thống có giới hạn RAM, số kênh bộ nhớ, storage hay NIC không?
- Chênh lệch giá mua/vận hành có đáng để đổi CPU?

Không nên xếp hạng chỉ bằng **một phép nhân GHz×core** khi những điều kiện này mới quyết định giá trị của máy với người dùng.

### 14.7. Một checklist ra quyết định cho team

Để có khuyến nghị đáng tin:

1. Liệt kê **top workloads** từ dữ liệu usage/telemetry thực.
2. Ghi mỗi workload là single-thread, parallel CPU-bound, memory-bound hay I/O-bound.
3. Xác nhận **cùng kết quả** trên tất cả máy.
4. Chạy đo **cold/warm**, latency, throughput theo mức tải và RAM.
5. Dùng counter để giải thích nút thắt thay vì thay thời gian thực bằng counter.
6. Đo/tính **năng lượng cho mỗi job** nếu quan trọng.
7. Kết hợp kết quả bằng **trọng số workload** và ràng buộc giá/deadline.
8. Chọn cấu hình cho **toàn pipeline**, không chỉ thành phần CPU.

## 15. Kết nối với hệ điều hành, mạng và cơ sở dữ liệu

### 15.1. OS scheduler làm thay đổi hiệu năng quan sát

Khi một chương trình có nhiều luồng, OS quyết định tác vụ nào được chạy trên lõi nào, khi nào bị preempt và những lõi nào được ưu tiên. Một task có thể bị chuyển lõi, mất lợi thế cache locality hoặc phải cạnh tranh CPU với tiến trình khác.

Tần số/lõi/CPI là những số cần biết, nhưng **không đủ** để dự đoán wall-clock latency khi máy chạy đồng thời nhiều tiến trình. Đối với dịch vụ đa người dùng, **số request trong hàng đợi** và mức tải hệ thống cũng quan trọng.

### 15.2. Context switch và CPU contention

Nếu có 100 software threads runnable trên máy tám hardware threads, hệ điều hành phải phân chia thời gian chạy theo chính sách. Tăng số thread hơn mức hợp lý có thể tạo overhead **context switching, cache churn, lock contention** mà không tăng throughput.

Không nên suy “100 threads × hiệu năng một thread” thành tổng throughput. Mỗi thread phải được cấp thời gian trên một tài nguyên xử lý hữu hạn, và nhiều thread có thể chờ I/O hoặc mutex thay vì thực sự chạy.

### 15.3. Network latency và xử lý request

Một request gửi qua mạng có thể trải qua:

~~~mermaid
flowchart LR
    A["Client"] --> B["Network / TCP / TLS"]
    B --> C["Server parsing"]
    C --> D["Business logic CPU"]
    D --> E["Database/network I/O"]
    E --> F["Serialize + response"]
~~~

Ngay cả khi CPU mới làm phần business logic nhanh gấp đôi, tổng latency có thể chỉ giảm ít nếu phần lớn thời gian là **network round-trip hoặc chờ DB**. Cần tracing để biết mỗi bước tốn bao lâu và bước nào nằm trên critical path.

### 15.4. Cơ sở dữ liệu: CPU không phải yếu tố duy nhất

Hiệu năng SQL có thể chịu ảnh hưởng của:

- **Query plan** và mức chọn lọc của điều kiện.
- **Index** hiện có và cách đọc bảng.
- **Buffer cache** và truy cập storage.
- **Lock, transaction isolation** và tranh chấp đồng thời.
- Số **network round trips** giữa ứng dụng và DB.
- Cách serialize/deserialize hàng dữ liệu.

Một CPU nhiều lõi có thể tăng số query song song nếu DB CPU-bound, nhưng nếu query đang đợi I/O hoặc một bảng bị lock, nâng CPU có thể không giải quyết nút thắt. Một **index phù hợp** hoặc giảm số round trips có thể mang lại cải thiện lớn hơn.

### 15.5. Hệ thống lưu trữ và page cache

Một chương trình đọc file lớn có thể:

- Chạy nhanh khi dữ liệu nằm sẵn trong OS page cache.
- Chạy chậm khi cần chờ SSD/HDD.
- Bị ảnh hưởng bởi paging nếu RAM không đủ.

Hai lượt chạy cùng code có thể khác nhiều wall-clock dù số lệnh thuật toán không đổi. Muốn so CPU, nên kiểm soát hoặc báo rõ **trạng thái I/O cache**, không gắn mọi khác biệt thời gian vào GHz hay CPI.

### 15.6. CPU trong máy ảo và container

Một ứng dụng chạy trong container hoặc VM có thể thấy nhiều logical processors nhưng bị giới hạn bởi **CPU quota, scheduling, vCPU allocation hoặc chia sẻ host**. VCPU không nhất thiết ánh xạ một-một vào lõi vật lý riêng, và CPU quota có thể giới hạn phần thời gian được chạy.

Trong benchmark cloud:

- Kiểm tra cấu hình vCPU, giới hạn và oversubscription nếu được công bố.
- Nhận diện **steal time** hoặc throttling của scheduler khi có thể.
- Ghi vùng/instance type và các điều kiện có thể tái lập.
- Đo **thời gian thực trên instance thuê** thay vì giả định thông số vCPU = một lõi vật lý tương đương.

Một máy cloud “16 vCPU” không bảo đảm kết quả tương đương một máy on-premise có 16 physical cores và cùng GHz.

### 15.7. GPU và accelerators

Một CPU có GHz/lõi cao hơn không nhất thiết tăng tốc tốt workload chủ yếu chạy trên **GPU, TPU hoặc accelerator khác**. Trong học máy, đồ họa hoặc mã hóa, nhiều phép toán có thể được offload, còn CPU làm orchestration, chuẩn bị dữ liệu và I/O.

Một chương trình có thể bị nghẽn ở **chuyển dữ liệu CPU↔GPU**, batch size hoặc đồng bộ, chứ không phải raw CPU throughput. Cần đo **toàn hành trình**, xác định phần CPU chiếm bao nhiêu wall time và có nằm trên đường găng không.

### 15.8. Dịch vụ nhiều tầng cần đo end-to-end

Một hệ thống có frontend, API, worker, database và hàng đợi thường có latency dạng:

~~~text
Client → Network → Gateway → API → Queue → Worker → DB → Response
~~~

Mỗi tầng có thể chạy trên CPU khác nhau, và nhiều phần thời gian có thể là **đợi hàng đợi, mạng hoặc khóa**. Cộng GHz của các server với nhau không cho biết thời gian end-to-end.

Khi một service chậm, trước hết dùng telemetry/tracing để xác định **stage nào đang chi phối latency hoặc throughput**, sau đó mới kiểm tra CPU counters của stage đó nếu cần.

## 16. Những ngộ nhận cần loại bỏ khi đọc thông số CPU

### 16.1. Bảng ngộ nhận tổng hợp

| Ngộ nhận | Vì sao không chính xác? | Cách hiểu hữu ích |
| --- | --- | --- |
| “GHz càng cao thì CPU càng nhanh trong mọi việc.” | Công việc/chu kỳ, IC, memory và thermal khác nhau. | So **thời gian cùng workload**, xét IPC/CPI và f quan sát. |
| “Một chu kỳ đồng hồ hoàn tất đúng một lệnh.” | Pipeline có thể chồng lấp, superscalar retire nhiều lệnh/chu kỳ. | IPC có thể lớn hơn 1 hoặc nhỏ hơn 1. |
| “5 GHz là 5 tỷ lệnh mỗi giây.” | Hz đo chu kỳ/giây, không phải instruction throughput. | Mô hình lệnh/s cần \(f/CPI\). |
| “CPU 16 lõi nhanh gấp đôi CPU 8 lõi.” | Có phần tuần tự, contention, khác lõi và power. | Dùng Amdahl, đo scalability và all-core throughput. |
| “16 hardware threads là 16 lõi vật lý.” | SMT có thể chia sẻ execution resources trên mỗi lõi. | Ghi tách physical cores, logical processors, SMT. |
| “Một chương trình một luồng sẽ nhanh hơn khi số lõi gấp đôi.” | Một luồng không tự chia thành nhiều worker. | Đo single-thread performance và khả năng song song hóa. |
| “Tần số boost quảng cáo là tần số toàn lõi duy trì.” | Boost phụ thuộc loại tải, nhiệt, power, số lõi active. | Đo effective/sustained frequency trên workload thật. |
| “CPI là latency của từng lệnh.” | CPI là trung bình cycles/instruction của cả phạm vi đo. | Phân biệt latency, throughput và IPC. |
| “CPI thấp là CPU nhanh hơn.” | IC, f và ý nghĩa lệnh có thể khác. | Dùng \(T=IC\times CPI/f\) khi đủ điều kiện. |
| “IPC cao luôn đem lại nhiều request/giây.” | Có lệnh không hữu ích cho nghiệp vụ, I/O và thuật toán khác. | Đo request/s đúng và dùng IPC để chẩn đoán. |
| “IC có thể đếm từ số dòng code.” | Một dòng source có thể sinh nhiều hoặc không có instruction. | IC phải có định nghĩa compiler/ISA/counter. |
| “Cùng source chắc chắn có cùng IC trên mọi CPU.” | Compiler, ISA, tối ưu, thư viện có thể khác. | Kiểm tra toolchain và instruction mix. |
| “Một chỉ số IPC so trực tiếp được giữa các ISA.” | Lệnh có sức biểu đạt và cách đếm khác nhau. | Ưu tiên kết quả workload; counter để giải thích tại từng nền. |
| “CPU utilization 100% nghĩa là đơn vị tính toán đạt peak.” | CPU có thể đang stall do memory hoặc branch. | Cần counter, profiler và measurement phù hợp. |
| “Process dùng 4 giây CPU là wall time 4 giây.” | Nhiều thread chạy song song có thể cộng CPU time. | Phân biệt CPU time với elapsed time. |
| “Nhiều thread luôn giúp chương trình nhanh.” | Thread overhead, lock và memory contention có thể tăng. | Dùng số worker theo workload và đo. |
| “Async có nghĩa chạy song song trên nhiều lõi.” | Async có thể chỉ xen kẽ khi đợi I/O trên một luồng. | Concurrency khác physical parallelism. |
| “Chương trình CPU-bound thì chắc chắn arithmetic-bound.” | Có thể bị giới hạn bởi cache miss/DRAM bandwidth. | Xem memory-bound, compute-bound và critical path. |
| “Bandwidth cao đồng nghĩa latency đọc RAM thấp.” | Byte/s và ns/truy cập là hai đại lượng khác. | Tách sequential throughput và random access latency. |
| “Tổng stall cycles = số cache miss × một latency.” | Miss có thể overlap, events có thể double-count. | Dùng mô hình và counter đúng phạm vi. |
| “TDP trên hộp là công suất điện chính xác khi chạy.” | TDP/TBP mang ý nghĩa thiết kế/công bố khác phép đo tải thực. | Đo watts và joules/job khi mục tiêu cần. |
| “Amdahl nói đa lõi vô ích.” | Nó chỉ giới hạn speedup của workload cố định theo giả định. | Tối ưu phần tuần tự, contention, đồng thời yêu cầu độc lập. |
| “Hiệu suất song song 60% là CPU chỉ dùng 60% thời gian.” | \(E=S/p\) không bằng OS CPU utilization. | Giữ rõ định nghĩa chỉ số. |
| “Điểm benchmark tổng hợp cao là thắng mọi tác vụ.” | Trọng số/đặc tả suite không đại diện mọi ứng dụng. | Đo workload mục tiêu hoặc suite có độ liên quan. |
| “Máy mới chạy benchmark nhanh hơn tức CPU chắc hơn.” | RAM, SSD, cooling, OS, compiler cũng khác. | Phân biệt benchmark **hệ thống** và **CPU cô lập**. |
| “Chạy năm lượt đủ kết luận P99.” | P99 cần đủ mẫu và cách thu thập phù hợp. | Báo N, phân phối và sai số/giới hạn. |
| “Đã so hai máy cùng GHz nên CPU có tốc độ tương đương.” | Vi kiến trúc, IPC, cache, memory và f hiệu dụng khác. | So latency/throughput với cùng workload. |
| “Cùng tên CPU sẽ có hiệu năng giống nhau trên laptop/server.” | Cooling, firmware, power limits và RAM có thể khác. | Đo cấu hình thực ở điều kiện vận hành. |
| “16 vCPU trên cloud = 16 lõi vật lý riêng.” | VCPU có thể bị quota và chia sẻ host. | Kiểm tra instance và throttling, đo thực tế. |
| “CPU nâng cấp sẽ làm truy vấn DB chậm nhanh gấp đôi.” | Query plan, lock, I/O, network có thể là nút thắt. | Trace end-to-end và áp dụng Amdahl. |

### 16.2. Năm câu hỏi phản biện một quảng cáo CPU

**Câu 1 — “Nhanh” theo việc gì?** Một game phụ thuộc main thread, server đa request, build nhiều file và phân tích bảng lớn có bottleneck khác nhau.

**Câu 2 — GHz nào?** Base hay boost một lõi, xung trung bình thực dưới tải nào, chạy trong bao lâu, điều kiện nhiệt ra sao?

**Câu 3 — Bao nhiêu lõi thật và loại lõi nào?** Physical cores, SMT/logical threads, lõi không đồng nhất và power limits toàn tải cần được phân biệt.

**Câu 4 — Cùng bài toán và kết quả chưa?** Nếu compiler, đầu vào, số bản ghi hoặc độ chính xác khác nhau, phép đo không thể quy nguyên nhân đơn giản.

**Câu 5 — Có số đo cuối cùng và độ phân tán chưa?** Thời gian, throughput, P95/P99, RAM, joules/job và cách đo mới cho biết cấu hình đáp ứng mục tiêu gì.

### 16.3. Cách diễn giải đúng một câu “CPU A nhanh hơn 30%”

Một tuyên bố chặt chẽ hơn nên viết:

> Trong benchmark W với dữ liệu D, compiler/runtime R và điều kiện nguồn điện P đã mô tả, CPU A hoàn thành trung vị trong \(T_A\) giây so với \(T_B\) giây của B. Nếu đo đúng cùng công việc, tốc độ của A so với B là \(T_B/T_A\) lần; chúng tôi chưa suy ra thứ hạng ở workload khác.

Nếu muốn nói “thời gian thấp hơn 30%”, cần tính:

\[
\text{Giảm thời gian}=
\frac{T_B-T_A}{T_B}\times100\%.
\]

Nếu nói “throughput cao hơn 30%”, cần có **throughput** hoặc \(T_B/T_A=1{,}30\) trong trường hợp work per operation bằng nhau và không có overlap/queueing khác. **Giảm thời gian 30%** tương ứng speedup \(1/0{,}7\approx1{,}429\), không phải 1,30 lần.

### 16.4. Không đếm thời gian không làm việc thành tối ưu CPU

Một quy trình được tối ưu bằng cách **bỏ bước xác minh, không commit transaction, làm tròn thiếu chính xác hoặc trả dữ liệu stale** có thể ngắn hơn về wall time nhưng không còn hoàn thành **cùng công việc đúng**.

Kiểm thử tính đúng là điều kiện tiền đề cho mọi so sánh hiệu năng. Benchmark không thể bù cho một hậu điều kiện nghiệp vụ bị vi phạm.

## 17. Bài tập có hướng dẫn và đáp án

### Bài 1 — Đổi GHz sang thời gian chu kỳ

**Đề:** Một lõi chạy tại tần số không đổi 2,5 GHz. Một chu kỳ dài bao nhiêu nano giây?

**Lời giải:**

\[
t=\frac{1}{2{,}5\times10^9}\ \mathrm{s}
=0{,}4\ \mathrm{ns}.
\]

**Giải thích:** 2,5 GHz là 2,5 tỷ chu kỳ/s, **không phải** 2,5 tỷ instruction/s. Thời gian chu kỳ không tự nói độ trễ của một load từ RAM hoặc một lệnh phép chia.

### Bài 2 — Tính CPU time từ IC, CPI, f

**Đề:** Chương trình có \(IC=12\) tỷ lệnh, \(CPI=1{,}25\), tần số không đổi 3 GHz. Tính thời gian mô hình.

**Đáp án:**

\[
C=12\times1{,}25=15\text{ tỷ chu kỳ},
\qquad
T=\frac{15}{3}=5\ \mathrm{s}.
\]

Nếu chương trình chờ file thêm 2 giây và khoảng chờ không overlap với phần tính toán, **wall-clock** trong mô hình có thể khoảng **7 giây**, không tự vẫn là 5 giây.

### Bài 3 — Tính CPI và IPC

**Đề:** Trên một lõi, bộ đếm cùng phạm vi ghi nhận 9 tỷ retired instructions và 6 tỷ core cycles. Tính CPI, IPC.

**Đáp án:**

\[
CPI=\frac{6}{9}=\frac{2}{3}\approx0{,}667,
\qquad
IPC=\frac{9}{6}=1{,}5.
\]

IPC = 1,5 không ngụ ý một lệnh “chạy trong 0,667 chu kỳ vật lý”; nó là **tỷ số thông lượng trung bình** trên phạm vi đo.

### Bài 4 — So hai lõi với cùng instruction count

**Đề:** A có 3,6 GHz và CPI 1,2; B có 3,0 GHz và CPI 0,8. Cả hai chạy 6 tỷ instruction theo cùng định nghĩa. Ai nhanh hơn và speedup?

**Giải:**

\[
T_A=\frac{6\times1{,}2}{3{,}6}=2\ \mathrm{s},
\quad
T_B=\frac{6\times0{,}8}{3}=1{,}6\ \mathrm{s}.
\]

B nhanh hơn với speedup \(T_A/T_B=2/1{,}6=1{,}25\) lần, dù GHz thấp hơn. Điều kiện **cùng IC** là giả định của đề, không tự đúng khi so CPU/ISA ngoài đời.

### Bài 5 — CPI thấp vẫn có thể chậm hơn

**Đề:** A: IC = 10 tỷ, CPI = 0,5, f = 2 GHz. B: IC = 4 tỷ, CPI = 1, f = 2 GHz. Chọn máy nhanh hơn.

**Đáp án:** \(T_A=2{,}5\) s; \(T_B=2\) s. **B nhanh hơn 1,25 lần** theo mô hình, dù CPI của B **cao hơn**. Không được đánh giá CPU chỉ bằng CPI mà bỏ IC.

### Bài 6 — CPI trung bình có trọng số

**Đề:** Trong một CPU lý tưởng dùng mô hình chu kỳ cộng được:

| Loại | Số lệnh | Chu kỳ/lệnh |
| --- | ---: | ---: |
| ALU | 400 | 1 |
| Memory | 400 | 3 |
| Branch | 200 | 2 |

Tính CPI trung bình.

**Giải:** tổng chu kỳ \(=400+1200+400=2000\), tổng lệnh \(=1000\), nên \(CPI=2000/1000=2\). **Không dùng** công thức cộng chi phí từng lệnh như số đo chính xác của một CPU out-of-order nếu chưa chứng minh overlap không xảy ra.

### Bài 7 — Amdahl với tám lõi

**Đề:** 15% thời gian là phần tuần tự, phần còn lại song song hóa lý tưởng. Speedup trên 8 lõi?

**Giải:**

\[
S(8)=\frac{1}{0{,}15+0{,}85/8}
=\frac{1}{0{,}25625}
\approx3{,}9024.
\]

Với \(T_1=100\) giây, \(T_8=25{,}625\) giây trong mô hình. Efficiency \(E=3{,}9024/8\approx48{,}78\%\). **Không kết luận 48,78% CPU utilization.**

### Bài 8 — Trần song song hóa

**Đề:** Phần tuần tự chiếm 4% thời gian. Với số lõi tiến tới vô hạn trong mô hình Amdahl, speedup tối đa là bao nhiêu?

**Đáp án:** \(1/0{,}04=25\) lần. Giới hạn này tồn tại ngay cả trước khi tính chi phí đồng bộ, contention và điều kiện vật lý.

### Bài 9 — Sự khác nhau giữa CPU time và wall time

**Đề:** Bốn luồng CPU-bound trên bốn lõi cùng chạy một giây thực, mỗi luồng dùng trọn một lõi trong giây ấy. Dự đoán CPU time của process và wall time.

**Đáp án:** khoảng **4 giây tổng CPU time** và **1 giây wall-clock**, nếu OS accounting theo cách cộng CPU time của bốn luồng và không có overhead đáng kể. Hai đại lượng đo **những thứ khác nhau**.

### Bài 10 — Từ chối suy luận về số luồng

**Đề:** CPU A có 8 physical cores và 16 hardware threads nhờ SMT. CPU B có 12 physical cores, mỗi lõi một hardware thread. Có đủ dữ liệu để khẳng định A hơn B vì 16 > 12 không?

**Đáp án:** không. SMT không nhân đôi tài nguyên lõi; lõi của A/B có thể khác IPC, frequency, cache, memory bandwidth và power. Cần **benchmark mục tiêu**: latency một luồng, throughput nhiều luồng, mức contention và loại công việc.

### Bài 11 — Giới hạn bởi băng thông RAM

**Đề:** Workload cần chuyển 64 GB từ DRAM theo một luồng streaming; băng thông hữu hiệu là 32 GB/s. Cận lý tưởng từ chuyển dữ liệu là bao nhiêu?

**Giải:** \(T\ge64/32=2\) giây. Nếu thuật toán còn nhiều bước tính toán/đồng bộ, **thời gian tổng có thể lớn hơn**. Nếu dữ liệu thực tế nằm trong cache, phải cập nhật giả định “đọc từ DRAM” trước khi áp dụng cận.

### Bài 12 — CPU tốt hơn chỉ cải thiện 30% đường đi

**Đề:** Một request mất 100 ms; 30 ms là tính toán CPU, 70 ms là I/O chờ và không đổi. CPU mới làm phần 30 ms nhanh gấp 3 lần. Latency mới là bao nhiêu?

**Giải:** \(T_{\mathrm{new}}=70+30/3=80\) ms. Speedup tổng là \(100/80=1{,}25\) lần, thời gian giảm **20%**, không phải 3 lần.

### Bài 13 — Tần số giảm khi all-core

**Đề:** Một CPU 8 lõi đạt 4,8 GHz trên một lõi, nhưng chỉ duy trì 3,2 GHz mỗi lõi khi cả tám lõi cùng tải. Giả định IPC và IC/job không đổi và không có tài nguyên chung bị nghẽn. Tổng thông lượng lệnh all-core so với một lõi ở 4,8 GHz gấp bao nhiêu?

**Giải:** tỷ lệ mô hình:

\[
\frac{8\times3{,}2}{4{,}8}
=\frac{25{,}6}{4{,}8}
\approx5{,}33.
\]

Không phải 8 lần. Trong thực tế CPI/IPC cũng có thể thay đổi vì contention, nên ngay cả 5,33 cũng chỉ là **kết quả theo giả định**.

### Bài 14 — Speedup và phần trăm giảm thời gian

**Đề:** Máy A mất 20 giây, máy B mất 14 giây cho cùng công việc. Tính speedup của B và tỷ lệ giảm thời gian.

**Đáp án:** speedup \(20/14\approx1{,}4286\) lần; thời gian giảm \((20-14)/20=30\%\). Cách nói “B nhanh 42,86% theo tốc độ xử lý công việc” khác câu “thời gian giảm 30%”; phải ghi rõ mẫu số và đại lượng.

### Bài 15 — Năng lượng và deadline

**Đề:** A tiêu thụ công suất CPU trung bình 90 W trong 8 giây; B 60 W trong 10 giây cho cùng công việc. Deadline là 9 giây. Tính năng lượng và chọn phương án.

**Giải:** \(E_A=90\times8=720\) J; \(E_B=60\times10=600\) J. B tiết kiệm **120 J** trong mô hình CPU power nhưng **không đáp ứng deadline 9 giây**; A đáp ứng. Nếu không có deadline, B có thể phù hợp khi ưu tiên năng lượng. Đây là công suất CPU giả định, không phải đo cả hệ thống.

### Bài 16 — Kiểm tra một phép so benchmark thiếu điều kiện

**Đề:** Người A đo một chương trình Python đọc 5 GB từ SSD và tổng hợp dữ liệu từ lúc tiến trình khởi động. Người B đo một chương trình C++ chỉ cộng mảng **đã được nạp sẵn vào RAM**. B kết luận “CPU của B có CPI thấp hơn nên nhanh hơn”.

**Gợi ý đáp án:** không thể suy kết luận. Hai phép đo khác **I/O, dữ liệu, runtime, thuật toán, startup và phạm vi thời gian**. Trước tiên phải kiểm tra đầu ra tương đương và đo cùng đường xử lý; rồi có thể dùng counter cycles/instructions trong cùng phạm vi để phân tích CPI. CPI không thể suy từ thời gian wall-clock khi phạm vi khác nhau.

### Bài 17 — Benchmark multi-core với Amdahl và overhead

**Đề:** Một công việc trên một lõi cần 80 giây, gồm 20 giây tuần tự và 60 giây song song lý tưởng. Khi dùng bốn lõi, hệ thống phát sinh thêm 5 giây overhead. Tính thời gian và speedup.

**Giải:**

\[
T_4=20+\frac{60}{4}+5=40\text{ s}.
\]

\[
S(4)=\frac{80}{40}=2.
\]

Nếu bỏ overhead, \(T_4=35\) s và speedup khoảng 2,286. Ví dụ cho thấy tăng lõi **không tự loại bỏ chi phí điều phối** và thực tế còn có thể tệ hơn do contention.

### Bài 18 — Thiết kế một bảng benchmark có ý nghĩa

**Đề:** Một doanh nghiệp có hai CPU ứng viên để chạy dịch vụ API có 80% thời gian phục vụ là chờ DB và 20% là xử lý CPU. Đề xuất một phép đo và các chỉ số tối thiểu.

**Gợi ý:** đo **end-to-end latency** và throughput tại cùng mức tải, cùng DB/dữ liệu nếu có thể; phân tích tracing thành CPU compute, DB wait, network. Chạy đủ mẫu để báo median/P95/P99 và lỗi/timeout. Đo thêm CPU cycles, retired instructions, IPC trên phần CPU nặng **nếu counter đáng tin**; ghi cấu hình power/thermal, số worker, RAM, giới hạn CPU/container. Nếu muốn nâng CPU, dùng Amdahl để dự đoán **trần cải thiện** và so với tối ưu DB.

### Bài 19 — Điểm tổng hợp và workload ưu tiên

**Đề:** CPU A chạy workload W1 nhanh hơn B gấp 2 lần, nhưng W2 chỉ bằng 0,5 lần tốc độ của B. Nếu 90% yêu cầu của ứng dụng thuộc W2, có thể kết luận A tốt hơn vì \((2+0{,}5)/2=1{,}25\) không?

**Đáp án:** không. Trung bình cộng các tỷ số không phản ánh **phân phối request và trọng số latency**, chưa kể W1/W2 có thời lượng khác nhau. Cần tính **tổng thời gian hoặc throughput theo tần suất thực**, với ràng buộc queueing, concurrency và SLO. Một phép tổng hợp không công bố trọng số không đủ để chọn CPU.

### Bài 20 — Tìm nút thắt qua một kết quả profiler

**Đề:** Một chương trình có CPU utilization cao, IPC thấp và rất nhiều LLC misses; chạy nhiều worker không tăng throughput. Nên điều tra điều gì trước?

**Gợi ý:** xem **băng thông RAM, random/pointer-chasing access, cache locality, NUMA, memory contention** và cách dữ liệu được bố trí. Có thể dùng profile memory, đo bandwidth và thử một baseline dùng dữ liệu liên tiếp. Nhưng IPC thấp + LLC misses **chưa đủ kết luận chắc chắn** memory-bound: cần xác minh liên hệ giữa miss, stall và thời gian thật, đồng thời kiểm tra branch, lock và I/O khác.

## 18. Tổng kết: từ thông số CPU đến hiệu năng ứng dụng

### 18.1. Những nguyên tắc cần ghi nhớ

**Một — GHz không phải instruction/s.** Tần số chỉ cho biết chu kỳ/giây. Số lệnh hoàn tất phụ thuộc IPC/CPI, cách CPU tổ chức pipeline và các giới hạn thực thi.

**Hai — CPI là tỷ số đo trên một phạm vi cụ thể.** \(\displaystyle CPI=C/IC\), \(\displaystyle IPC=1/CPI\) nếu các counter nhất quán. Một CPI thấp **không đủ** dự đoán thời gian khi IC và f có thể khác.

**Ba — Công thức thời gian CPU có giả định.** \(\displaystyle T=IC\times CPI/f\) giúp tính đúng đơn vị và phân rã hiệu năng trên một luồng/lõi khi f ổn định hoặc hiệu dụng phù hợp. Với wall time đa luồng và I/O, phải thêm scheduling, waiting, đường găng và phần chạy song song.

**Bốn — Lõi vật lý khác luồng phần cứng.** SMT có thể nâng throughput trong một số workload nhưng không nhân đôi tất cả execution units. Số lõi nhiều không tự làm một đoạn chương trình tuần tự nhanh hơn.

**Năm — Định luật Amdahl giới hạn speedup.** Khi một phần thời gian không bị ảnh hưởng bởi tối ưu, phần ấy trở thành trần hiệu năng. Tăng lõi phải đi cùng phân tích phần tuần tự, đồng bộ và contention.

**Sáu — Bộ nhớ thường là nút thắt.** Cache locality, RAM latency/bandwidth, memory-level parallelism, NUMA và cache coherence có thể làm một CPU nhiều GHz/lõi chạy chậm trên workload cụ thể.

**Bảy — Tần số hoạt động biến đổi.** Turbo, công suất, nhiệt, số lõi đang dùng và cấu hình nguồn điện quyết định f thực; peak boost của một lõi không tương đương all-core sustained frequency.

**Tám — Workload và tính đúng là chuẩn so sánh cuối cùng.** Thuật toán, compiler, ISA, runtime và dữ liệu quyết định IC/CPI cũng như kết quả. Đo thời gian **cùng công việc đúng**, rồi dùng counters để hiểu nguyên nhân.

### 18.2. Bảng chọn chỉ số theo mục tiêu

| Bạn muốn biết điều gì? | Đo/chỉ số ưu tiên | Không thay bằng |
| --- | --- | --- |
| Một hàm tuần tự hoàn thành nhanh hơn không? | Wall time/cpu time của cùng hàm, IC/CPI/f khi cần | Số lõi quảng cáo |
| Server xử lý nhiều request hơn không? | Throughput tại cùng mức tải và SLA, số worker, P95/P99 | GHz×cores |
| Một thuật toán đang bị nghẽn do bộ nhớ không? | Cache miss/stall, bandwidth, latency, profiler, thử layout | Chỉ CPU utilization |
| Nâng CPU có giúp API không? | Trace tỷ lệ CPU/DB/network, Amdahl, end-to-end latency | Benchmark CPU tổng hợp |
| Một hệ thống đa lõi scale tốt không? | Speedup \(S(p)\), efficiency \(E(p)\), overhead, contention | Chỉ đếm thread |
| CPU có tốt cho thiết bị dùng pin không? | Joule/job, watts khi tải thật, deadline, nhiệt | Chỉ GHz hoặc TDP |
| Phiên bản compiler mới có tối ưu thực không? | Cùng đầu vào/đầu ra, thời gian, IC/CPI, bộ nhớ | Chỉ giảm số dòng mã máy |
| Workload đa người dùng ổn định không? | P50/P95/P99, lỗi, queueing, mức tải, nhiệt | Median ở tải thấp |
| Hai kiến trúc khác ISA ai đáp ứng tốt hơn? | Công việc đúng/giây, latency, năng lượng | CPI đơn lẻ không chuẩn hóa |

### 18.3. Các câu hỏi tự kiểm tra

**1. Vì sao CPU 5 GHz không mặc nhiên nhanh hơn CPU 3 GHz?**  
Vì số công việc hoàn thành mỗi chu kỳ, IC, CPI/IPC và các giới hạn memory/power có thể khác. GHz không đo trực tiếp kết quả nghiệp vụ.

**2. Trong công thức \(T=IC\times CPI/f\), IC đo điều gì?**  
Số lệnh máy theo định nghĩa đếm được chọn trong phạm vi đo, không phải số dòng source hay số request.

**3. IPC = 2 có nghĩa mỗi lệnh chỉ mất nửa chu kỳ về latency?**  
Không. Nó nghĩa trung bình hai lệnh đã được hoàn tất trên một chu kỳ theo phạm vi counter; nhiều lệnh có thể chồng lấp trong pipeline.

**4. CPI thấp hơn 20% có bảo đảm thời gian thấp hơn 20% không?**  
Không nếu IC, f hoặc các thành phần ngoài CPU khác. Chỉ với IC/f giữ nguyên và trong mô hình CPU time phù hợp, thời gian CPU tỷ lệ với CPI.

**5. 32 logical processors luôn mạnh gấp đôi 16 physical cores không?**  
Không. Logical processors có thể là SMT hardware threads cùng chia sẻ tài nguyên lõi; physical cores cũng có thể không đồng nhất.

**6. Thế nào là phần tuần tự trong Amdahl?**  
Phần thời gian **không thể được chia đều để tăng tốc nhờ p worker** theo giả định của mô hình workload cố định; hoặc phần không bị ảnh hưởng bởi tối ưu đang xét trong cách áp dụng mở rộng.

**7. Công thức Amdahl cho speedup vô hạn khi s = 0 không?**  
Trong mô hình hoàn hảo, \(S(p)=p\) khi s = 0, nên nó tăng theo p; nhưng tài nguyên vật lý và overhead làm p thực tế hữu hạn và thường giảm hiệu quả.

**8. Memory bandwidth 80 GB/s có nghĩa một lần đọc 8 byte hết 0,1 ns không?**  
Không. Bandwidth là byte/giây khi truyền ở mức thích hợp, còn latency của một truy cập riêng là đại lượng khác, chịu nhiều tầng cache/RAM và phụ thuộc địa chỉ.

**9. Tại sao Amdahl không mâu thuẫn với Gustafson?**  
Hai mô hình giữ cố định những điều khác nhau: lượng công việc cơ sở so với bài toán được scale theo tài nguyên/thời gian song song.

**10. Tại sao tổng process CPU time có thể lớn hơn wall-clock?**  
Vì nhiều luồng có thể chạy trên các lõi khác nhau cùng lúc và CPU time được cộng theo các luồng.

**11. Base clock và boost clock có đủ dự đoán hiệu năng duy trì?**  
Không. Phải biết workload, số lõi, thermal/power limits và tần số thực được duy trì trong khoảng đo.

**12. Tại sao một benchmark chỉ báo một số điểm chưa đủ chọn CPU?**  
Điểm tổng hợp có công thức/trọng số riêng, có thể không phản ánh workload, deadline, RAM, I/O và yêu cầu năng lượng của bạn.

**13. Cache miss có thể làm CPI tăng nhưng không thay IC không?**  
Có. Cùng chuỗi lệnh có thể chờ dữ liệu lâu hơn khi cache misses thay đổi, làm chu kỳ tăng; song counter và hành vi compiler/runtime thực tế vẫn cần kiểm chứng.

**14. Thêm worker có thể làm throughput giảm không?**  
Có. Overhead, contention, cache thrashing, memory bandwidth và synchronization có thể vượt lợi ích của việc chạy thêm việc song song.

**15. Một API 80% thời gian chờ DB có thể giảm latency 50% chỉ bằng tăng tốc CPU phần còn lại không?**  
Không theo mô hình chờ DB không đổi: dù phần CPU bằng 0, latency còn ít nhất khoảng 80% ban đầu, tức giảm tối đa 20%.

**16. Khi nào nên đo joule/job thay vì chỉ wall time?**  
Khi pin, điện năng, nhiệt hoặc chi phí vận hành là mục tiêu đáng kể, đồng thời vẫn phải xét deadline và tính đúng.

### 18.4. Checklist trước khi công bố CPU A nhanh hơn CPU B

1. **Xác định workload** có nghĩa với người dùng và cùng điều kiện đầu vào.
2. **Kiểm tra kết quả đúng** và cùng mức chất lượng/độ chính xác.
3. **Ghi toolchain**, ISA target, phiên bản runtime/compiler và cờ tối ưu.
4. **Ghi cấu hình phần cứng** gồm lõi vật lý, SMT, RAM, storage và cooling quan trọng.
5. **Ghi môi trường OS**, power mode, thermal limits, pin/plugged-in, VM/container nếu có.
6. **Xác định ranh giới đo**: build, startup, cold, warm, CPU time, wall time.
7. **Đo nhiều lần**, báo median/độ phân tán và các phân vị khi đủ dữ liệu.
8. **Đo hiệu năng một luồng và đa luồng** riêng khi cả hai có ý nghĩa.
9. **Theo dõi f thực, cycles, retired instructions, IPC/CPI** chỉ khi counter nhất quán.
10. **Kiểm tra memory/I/O/lock/GC** trước khi quy kết chênh lệch cho lõi CPU.
11. **Tính speedup đúng mẫu số**, nêu rõ giảm thời gian hay tăng throughput.
12. **Báo giới hạn và phạm vi áp dụng**: chỉ workload, dữ liệu, điều kiện đã kiểm chứng.

### 18.5. Kết luận

**Tần số**, **số lõi** và **CPI** đo ba khía cạnh quan trọng nhưng khác nhau của thực thi CPU. Tần số cho biết **chu kỳ mỗi giây**; CPI cho biết **chu kỳ trung bình trên một lệnh được đếm** trong một phạm vi đo; số lõi cho biết **khả năng phân bổ những chuỗi thực thi song song**. Không một đại lượng nào trong ba đại lượng ấy tự trả lời câu hỏi **một chương trình sẽ hoàn thành đúng công việc nhanh tới mức nào**.

Một phép so sánh có cơ sở cần nối mô hình \(\displaystyle T\approx IC\cdot CPI/f\) với cách chương trình **được biên dịch, sắp lịch, song song hóa và truy cập dữ liệu**. Khi nhiều lõi cùng làm việc, phần tuần tự theo **Amdahl**, chi phí đồng bộ và băng thông bộ nhớ có thể giới hạn speedup. Khi vận hành lâu dài, nhiệt và nguồn điện quyết định tần số thực; khi phục vụ request, database, I/O và queueing có thể quyết định latency hơn cả phần CPU.

Thực hành tốt là **đo công việc hữu ích với đầu ra được xác minh**, lấy wall time, throughput, latency phân vị và năng lượng theo nhu cầu, sau đó dùng IC/CPI/IPC, cache counters và profiler để tìm **nguyên nhân**. Tư duy này kết nối trực tiếp **kiến trúc CPU** với **thiết kế thuật toán, cấu trúc dữ liệu, độ phức tạp, tính đúng chương trình, quản lý bộ nhớ, lập lịch hệ điều hành, mạng và cơ sở dữ liệu** — và giúp đưa ra lựa chọn phần cứng dựa trên bằng chứng thay vì chỉ nhìn GHz hoặc số lõi.
