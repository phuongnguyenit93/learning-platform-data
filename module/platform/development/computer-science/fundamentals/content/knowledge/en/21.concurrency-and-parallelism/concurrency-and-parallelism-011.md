# Chi phí phối hợp, phần tuần tự và giới hạn tăng tốc theo Amdahl

Một chương trình xử lý một triệu bản ghi trên một lõi mất 100 giây. Nếu có 8 lõi, liệu nó sẽ hoàn thành trong 12,5 giây? Một ứng dụng chấm bài chạy với 16 worker có chắc nhanh gấp đôi khi tăng lên 32 worker? Khi nhiều luồng cùng cập nhật một bộ đếm, vì sao bổ sung luồng có thể khiến chương trình **chậm hơn**? Và tại sao một thuật toán có 95% công việc song song hóa được vẫn không thể tăng tốc vô hạn khi thêm CPU?

Trả lời những câu hỏi này cần phân biệt ba nguồn giới hạn:

1. **Phần tuần tự bắt buộc:** các bước phải chạy theo thứ tự hoặc không thể phân chia.
2. **Chi phí phối hợp:** tạo tác vụ, phân chia công việc, giao tiếp, đồng bộ, hợp nhất kết quả và điều phối.
3. **Tranh chấp tài nguyên và mất cân bằng:** CPU, băng thông bộ nhớ, cache, ổ đĩa, mạng, khóa hoặc một worker chậm.

**Định luật Amdahl** (*Amdahl's law*) cho một giới hạn tăng tốc lý tưởng đối với bài toán **có khối lượng công việc cố định**, khi một phần của chương trình vẫn phải chạy tuần tự. Đây là công cụ để **suy luận về lựa chọn tối ưu**, không phải lời hứa rằng công thức luôn dự đoán chính xác thời gian thực thi.

Bài thuộc chương **Đồng thời và song song** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Theo định hướng module, người học xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, rồi liên hệ với hệ điều hành, mạng, cơ sở dữ liệu và bài toán thực tế. Các ví dụ sử dụng công thức toán học, bảng, sơ đồ, Python 3.10+ và những tình huống xử lý dữ liệu của nền tảng học tập.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **concurrency** (đồng thời ở mức tiến triển) với **parallelism** (thực thi song song thật sự).
2. Định nghĩa **thời gian thực thi, speedup, efficiency, throughput, latency** và phạm vi phép đo.
3. Xác định **phần tuần tự s**, **phần song song p = 1−s** trong mô hình Amdahl và nêu rõ giả định.
4. Suy ra công thức Amdahl, tính tăng tốc ở N đơn vị xử lý và giới hạn khi N tiến tới vô hạn.
5. Giải thích **lợi ích giảm dần** khi thêm worker/lõi và tại sao tăng tốc **không nhất thiết tuyến tính**.
6. Dùng số đo thực tế để ước lượng **phần tuần tự hiệu dụng** một cách thận trọng.
7. Phân tích **chi phí tạo tác vụ, lập lịch, khóa, barrier, giao tiếp, reduction, cache, bandwidth và I/O**.
8. Kết nối Amdahl với **work–span model**, đường găng, load imbalance và kích thước tác vụ.
9. Phân biệt **strong scaling**, **weak scaling**, cách nhìn của **Gustafson**, và mô hình giới hạn tài nguyên.
10. Thiết kế benchmark có baseline, warm-up, input cố định, độ đo thống nhất và đánh giá trường hợp chạy chậm hơn.
11. So sánh ứng dụng của thread, process, async I/O, GPU và hệ thống phân tán theo workload.
12. Đề xuất thay đổi có căn cứ cho pipeline chấm bài, xử lý dữ liệu và các dịch vụ chịu tải.

## 2. Đồng thời không đồng nghĩa song song

**Concurrency (đồng thời)** mô tả một hệ thống có nhiều công việc cùng đang tiến triển về mặt logic, có thể **xen kẽ** trên một lõi. **Parallelism (song song)** mô tả nhiều phép tính hoặc thao tác thực sự chạy **cùng lúc** trên nhiều đơn vị thực thi.

```text
Một CPU core, hai tác vụ xen kẽ:
Thời gian --->
Core 0:  [AAA][BB][AA][BBB][AAA]

Hai CPU core, công việc cùng thực thi:
Thời gian --->
Core 0:  [AAAAAAAAAAAAAAA]
Core 1:  [BBBBBBBBBBBBBBB]
```

Đồng thời là một cách **tổ chức điều khiển và chờ đợi**; song song là một thuộc tính **thực thi trong thời gian thực**. Một event loop đơn luồng có thể xử lý hàng nghìn kết nối I/O nhờ xen kẽ khi chờ, dù chỉ có một callback Python CPU-bound chạy ở một thời điểm. Ngược lại, nhiều process tính toán có thể thực sự chạy trên nhiều lõi.

### 2.1. Nhiều worker không đủ chứng minh parallelism

Một chương trình mở 32 worker có thể vẫn không tận dụng 32 lõi vì:

- Máy chỉ có 4 lõi hoặc container bị giới hạn CPU quota.
- Worker đang chờ I/O, khóa hoặc một hàng đợi chung.
- Runtime có giới hạn thực thi bytecode CPU-bound trong các thread.
- Công việc không đủ lớn để bù chi phí lập lịch.
- Phần lớn thời gian dành cho một bước tuần tự.

**Số worker cấu hình không phải số đơn vị xử lý thực sự có năng lực độc lập.**

### 2.2. Mục đích dùng concurrency có thể không phải tăng tốc CPU

Một HTTP server dùng async I/O để **không chặn** khi chờ DB hoặc socket; mục tiêu là phục vụ nhiều yêu cầu với tài nguyên hữu hạn, cải thiện khả năng phản hồi hoặc throughput. Điều này khác với mục tiêu **tính toán một phép nhân ma trận nhanh hơn** trên nhiều lõi.

| Mục tiêu | Cách tiếp cận hay cân nhắc | Chỉ số quan trọng |
| --- | --- | --- |
| Tăng tốc một tác vụ CPU | Phân chia tính toán thực sự | Time-to-solution, speedup |
| Phục vụ nhiều kết nối I/O | Async I/O, bounded concurrency | Throughput, p95/p99 latency |
| Giảm chậm vì dependency | Hủy/chồng lấp thời gian chờ khi có thể | End-to-end latency |
| Nâng khả năng xử lý batch | Worker pool/process/GPU | Tổng thời gian batch, công suất |
| Duy trì tính đúng khi nhiều thao tác | Transaction, lock, queue | Bất biến, lỗi, khả năng phục hồi |

## 3. Định nghĩa speedup và efficiency

Giả sử giữ **cùng một đầu vào và cùng khối lượng công việc hợp lệ**, đo:

- `T1`: thời gian hoàn thành với cấu hình chuẩn một đơn vị xử lý.
- `TN`: thời gian hoàn thành với N đơn vị xử lý theo cấu hình so sánh.

**Speedup (hệ số tăng tốc)**:

\[
S(N)=\frac{T_1}{T_N}.
\]

**Parallel efficiency (hiệu suất song song)**:

\[
E(N)=\frac{S(N)}{N}=\frac{T_1}{N T_N}.
\]

Trong mô hình lý tưởng không có chi phí và chia đều hoàn toàn, `S(N)=N` và `E(N)=1` (100%).

### 3.1. Ví dụ cơ bản

Một phép tính mất 80 giây trên một đơn vị xử lý và 20 giây trên bốn đơn vị:

\[
S(4)=80/20=4,\qquad E(4)=4/4=1.
\]

Nếu chạy bốn đơn vị mất 25 giây:

\[
S(4)=80/25=3{,}2,\qquad E(4)=3{,}2/4=0{,}8.
\]

Đây là **speedup 3,2×**, không phải 4×, và efficiency khoảng 80%.

### 3.2. Speedup nhỏ hơn một

Nếu `T1 = 10 s` và `T8 = 13 s`:

\[
S(8)=10/13\approx0{,}769.
\]

Chương trình **chậm đi** khi dùng tám đơn vị theo phép đo này; đây gọi là *parallel slowdown*. Nguyên nhân có thể là overhead, tranh chấp, mất cân bằng hoặc phương án song song tạo nhiều việc hơn.

### 3.3. Không so sánh hai công việc khác nhau mà gọi là speedup

Nếu chương trình một lõi xử lý 1.000 phần tử, còn phiên bản tám lõi xử lý 8.000 phần tử, tỷ lệ thời gian không còn là speedup theo định nghĩa **fixed-size workload** thông thường. Đó có thể là thí nghiệm **weak scaling** hoặc throughput scaling, cần báo cáo khác.

## 4. Thời gian, throughput và latency

Ba đại lượng thường bị trộn:

| Đại lượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Elapsed time / wall time** | Mất bao lâu từ bắt đầu tới hoàn tất công việc? | Chấm một batch trong 12 giây |
| **Throughput** | Hoàn thành bao nhiêu đơn vị công việc mỗi giây? | 300 bài nộp/giây |
| **Latency** | Một yêu cầu đơn lẻ chờ từ khi vào đến khi có kết quả bao lâu? | p95 latency 800 ms |

Thêm worker có thể tăng **throughput** nhưng làm **latency từng yêu cầu** tăng do queue, lock hoặc tài nguyên chia sẻ bị bão hòa.

### 4.1. Ví dụ throughput nhưng latency tệ hơn

| Cấu hình | Throughput | p95 latency | Diễn giải |
| --- | --- | --- | --- |
| 2 worker | 100 req/s | 80 ms | Tải thấp |
| 8 worker | 250 req/s | 180 ms | Throughput tăng, tail latency cũng tăng |
| 32 worker | 260 req/s | 1.200 ms | Gần bão hòa và tranh chấp |

**Dữ liệu trong bảng là giả định minh họa.** Kết luận “32 worker là tốt nhất” chỉ vì thông lượng lớn nhất có thể sai nếu hệ thống có SLO độ trễ.

### 4.2. Tốc độ xử lý và số công việc đang chờ

Khi producer tạo request nhanh hơn consumer phục vụ trong thời gian dài, queue sẽ tăng. Dù số worker nhiều, một điểm nghẽn DB/đĩa không tăng năng lực tương ứng có thể quyết định throughput cuối.

Để tính tốc độ tăng hợp lý, nên xác định **công việc nào đang được cải thiện** và **công việc nào vẫn giữ nguyên hoặc trở nên nặng hơn**.

## 5. Phần tuần tự và phần song song

Giả sử một công việc gồm:

```text
Đọc cấu hình (tuần tự)      5 giây
Xử lý các khối độc lập      90 giây
Hợp nhất & ghi kết quả      5 giây
----------------------------------
Một đơn vị xử lý           100 giây
```

Nếu chỉ khối 90 giây có thể chia đều cho nhiều đơn vị và phần còn lại **không đổi**, ta có:

\[
s=\frac{5+5}{100}=0{,}10,\qquad p=0{,}90.
\]

Với N đơn vị xử lý, thời gian lý tưởng:

\[
T_N=T_1\left(s+\frac{p}{N}\right).
\]

Ví dụ N=10:

\[
T_{10}=100\left(0{,}10+\frac{0{,}90}{10}\right)=19\ \text{giây}.
\]

Speedup là:

\[
S(10)=\frac{100}{19}\approx5{,}263,
\]

chứ không phải 10.

### 5.1. Phần tuần tự không chỉ là đoạn code một luồng

Những nguồn tuần tự có thể bao gồm:

- Tạo dữ liệu đầu vào trước khi các worker bắt đầu.
- Các bước có **phụ thuộc dữ liệu** bắt buộc.
- Đọc/ghi qua một tài nguyên độc quyền nếu thiết kế không cho phép đồng thời.
- Khóa toàn cục trên đường nóng của tác vụ.
- Kết hợp kết quả qua một bước duy nhất.
- Giai đoạn khởi tạo hoặc dọn dẹp không phân chia.

Ngược lại, một hàm trông “tuần tự” vẫn có thể được tối ưu bằng cấu trúc dữ liệu, thuật toán hoặc batch, không nhất thiết phải giữ nguyên `s` về lâu dài.

### 5.2. Không đánh giá `s` bằng số dòng code

Nếu 2% số dòng code chiếm 70% thời gian chạy, tối ưu các dòng đó mới có tác dụng lớn. `s` là **tỷ lệ thời gian thực thi** trên cấu hình chuẩn được định nghĩa, không phải tỷ lệ dòng lệnh, hàm hay số tập tin.

## 6. Suy ra định luật Amdahl

Gọi:

- `T1`: tổng thời gian công việc trên cấu hình chuẩn một đơn vị.
- `s`: tỷ lệ thời gian phần **không tăng tốc được**, `0≤s≤1`.
- `p=1−s`: tỷ lệ thời gian phần có thể song song hóa lý tưởng.
- `N≥1`: số đơn vị xử lý hiệu dụng được xét.

Giả thiết:

1. Khối lượng công việc và đầu vào **giữ cố định**.
2. Phần tuần tự mất đúng `sT1` bất kể N.
3. Phần song song được chia đều, giảm từ `pT1` xuống `pT1/N`.
4. Bỏ qua overhead tạo task, giao tiếp, khóa, tranh chấp, mất cân bằng và thay đổi bộ nhớ/cache.
5. Các đơn vị xử lý tương đương trong phần công việc song song được chia.

Khi đó:

\[
T_N=sT_1+\frac{(1-s)T_1}{N}.
\]

Chia `T1` cho hai vế:

\[
\boxed{S_A(N)=\frac{T_1}{T_N}
=\frac{1}{s+\frac{1-s}{N}}}.
\]

Đây là **định luật Amdahl** cho mô hình hai phần với khối lượng cố định.

### 6.1. Một dạng đại số tương đương

Nhân cả tử và mẫu với N:

\[
S_A(N)=\frac{N}{1+s(N-1)}.
\]

Dạng này làm rõ: nếu `s=0` thì `S_A(N)=N`; nếu `s>0` thì mẫu tăng theo N, hạn chế speedup.

### 6.2. Kiểm tra ranh giới

- Với `N=1`: `S_A(1)=1`.
- Với `s=0`: `S_A(N)=N` trong mô hình lý tưởng.
- Với `s=1`: `S_A(N)=1` cho mọi N.
- Với `0<s<1` và N tăng: `S_A(N)` tăng nhưng lợi ích bổ sung giảm dần.

Những kết quả này là **kết luận trong mô hình**, không phải bảo đảm rằng triển khai thực tế với N worker luôn nhanh hơn phiên bản một worker.

## 7. Giới hạn khi số đơn vị xử lý tăng vô hạn

Nếu `s>0`:

\[
\lim_{N\to\infty}S_A(N)
=\frac{1}{s}.
\]

Vì phần song song trong giới hạn lý tưởng gần bằng 0, phần tuần tự `sT1` vẫn còn và trở thành cận dưới của thời gian.

| Tỷ lệ tuần tự s | Tỷ lệ có thể song song p | Giới hạn tăng tốc lý tưởng |
| --- | --- | --- |
| 50% | 50% | 2× |
| 20% | 80% | 5× |
| 10% | 90% | 10× |
| 5% | 95% | 20× |
| 2% | 98% | 50× |
| 1% | 99% | 100× |
| 0% | 100% | Không có cận `1/s` hữu hạn trong mô hình |

**Mẫu số 0 khi s=0** không có nghĩa có thể chạy trong 0 giây trên phần cứng thực tế. Nó chỉ nói công thức `1/s` không áp một cận hữu hạn khi *giả thiết hoàn toàn không có phần tuần tự và không có overhead*.

### 7.1. Giới hạn không phải mức sẽ đạt được

Nếu `s=0,05`, giới hạn là 20×. Không có nghĩa 20 lõi đạt 20×:

\[
S_A(20)=\frac{1}{0{,}05+\frac{0{,}95}{20}}
\approx10{,}256.
\]

Để tiến gần 20× cần N lớn hơn nhiều, và trong thực tế overhead/điểm nghẽn tài nguyên có thể ngăn điều đó.

## 8. Bảng Amdahl: thêm lõi có lợi ích giảm dần

Với `s=0,10`, các giá trị lý tưởng:

| N | Thời gian tương đối `T_N/T_1` | Tăng tốc `S_A(N)` | Efficiency `E(N)` |
| ---: | ---: | ---: | ---: |
| 1 | 1,00000 | 1,000× | 100,0% |
| 2 | 0,55000 | 1,818× | 90,9% |
| 4 | 0,32500 | 3,077× | 76,9% |
| 8 | 0,21250 | 4,706× | 58,8% |
| 16 | 0,15625 | 6,400× | 40,0% |
| 32 | 0,128125 | 7,805× | 24,4% |
| 64 | 0,1140625 | 8,767× | 13,7% |
| ∞ | 0,10000 | Tiệm cận 10× | Không còn định nghĩa efficiency theo N hữu hạn |

Số liệu trong bảng là **tính toán mô hình**, không phải benchmark đã chạy. Thấy rằng:

- Từ 1 lên 2 đơn vị, tăng tốc đạt ~1,818×.
- Từ 8 lên 16 đơn vị, speedup chỉ tăng từ ~4,706× lên 6,4×.
- Từ 32 lên 64 đơn vị, tốc độ tăng thêm tương đối nhỏ.
- Efficiency giảm vì phần tuần tự ngày càng chiếm tỷ lệ lớn trong tổng thời gian của cấu hình song song.

### 8.1. Nguyên tắc lợi ích biên

Lợi ích của lõi tiếp theo là:

\[
\Delta S(N)=S_A(N+1)-S_A(N).
\]

Với `s>0`, `ΔS(N)` có xu hướng giảm khi N tăng: đầu tư thêm lõi ngày càng ít cải thiện một công việc cố định.

Đây là lý do lựa chọn số worker cần dựa trên **mục tiêu latency/throughput và chi phí tài nguyên**, thay vì mục tiêu “càng nhiều càng tốt”.

## 9. Efficiency và chi phí tài nguyên

Trong mô hình Amdahl:

\[
E_A(N)=\frac{S_A(N)}{N}
=\frac{1}{1+s(N-1)}.
\]

Giả sử `s=0,1`:

- `N=2`: hiệu suất ≈90,9%.
- `N=8`: hiệu suất ≈58,8%.
- `N=32`: hiệu suất ≈24,4%.

Efficiency là một chỉ báo xem **năng lực xử lý được bổ sung có được dùng hiệu quả cho công việc này không**. Nó không phản ánh mọi vấn đề chi phí như RAM worker, điện, licensing, network hoặc độ trễ tail latency.

### 9.1. Efficiency thấp không nhất thiết là sai

Với một bài toán có deadline cứng, tổ chức có thể chấp nhận chi phí tăng để giảm thời gian từ 30 giây xuống 20 giây dù efficiency giảm. Ngược lại, dịch vụ batch không khẩn có thể chạy lâu hơn trên ít lõi để tiết kiệm tài nguyên.

Quyết định cần xét:

\[
\text{Giá trị của việc hoàn thành sớm}
\quad \text{so với}\quad
\text{chi phí CPU, RAM, mạng và độ phức tạp}.
\]

Không có một ngưỡng efficiency tối ưu cho mọi ứng dụng.

## 10. Ước lượng phần tuần tự từ số đo

Đôi khi ta biết `N`, `T1`, `TN` nhưng chưa biết `s`. Nếu giả sử mô hình Amdahl lý tưởng đúng, có thể giải ngược:

\[
S_A(N)=\frac{N}{1+s(N-1)}.
\]

Suy ra:

\[
\boxed{s=\frac{\frac{N}{S_A(N)}-1}{N-1}}
\quad\text{với }N>1.
\]

### 10.1. Ví dụ

Một workload mất 100 giây với một đơn vị xử lý và 25 giây với bốn đơn vị:

\[
S(4)=100/25=4.
\]

Nếu áp công thức đảo:

\[
s=\frac{4/4-1}{4-1}=0.
\]

Đây là tốc độ tuyến tính lý tưởng của mô hình. Nếu `T4=40` giây thì:

\[
S(4)=2{,}5,\qquad
s=\frac{4/2{,}5-1}{3}=0{,}20.
\]

### 10.2. Phần tuần tự suy ngược chỉ là “hiệu dụng”

Trong benchmark thật, slowdowns do khóa, cache, network hoặc task creation cũng làm `S(N)` thấp. Nếu gán mọi tổn thất cho `s`, ta đang đo một **serial fraction hiệu dụng theo mô hình**, **không** đo trực tiếp tỷ lệ mã bắt buộc chạy tuần tự.

Ví dụ có thể có:

```text
Code thực sự tuần tự:        4% thời gian T1
Overhead với N worker:       12 giây
Phần song song:              hiệu suất phân phối không đều
Kết quả đo:
  tốc độ thấp hơn mô hình s=0,04.
```

Nghịch đảo Amdahl sẽ gộp nhiều nguyên nhân thành một tỷ lệ giả định. Để tìm nguyên nhân gốc, cần **profiling và đo riêng overhead**.

### 10.3. Khi phép ước lượng cho giá trị ngoài [0,1]

Nếu benchmark quan sát `S(N)>N` (superlinear speedup), công thức đảo có thể cho `s<0`. Không nên kết luận “phần tuần tự âm”. Điều đó chỉ báo **giả thiết mô hình không còn phù hợp** hoặc phép so sánh có nhiễu/khác cache, input, thuật toán.

Nếu `S(N)<1`, công thức có thể cho `s>1`, phản ánh **slowdown**, không có nghĩa hơn 100% thời gian là tuần tự.

## 11. Vì sao mô hình Amdahl lý tưởng thường lạc quan?

Amdahl đơn giản bỏ qua các chi phí phát sinh khi triển khai song song. Thực tế:

```text
Tổng thời gian chạy song song =
    Công việc tuần tự bắt buộc
  + Công việc có thể chia / năng lực xử lý hiệu dụng
  + Chi phí chia/giao tác vụ
  + Chi phí đồng bộ/giao tiếp/gộp
  + Chờ tranh chấp & mất cân bằng
  + Chi phí runtime/OS/hardware khác
```

Một mô hình mở rộng đơn giản, khi giữ cùng workload và quy chiếu về `T1`:

\[
T_N = sT_1+\frac{(1-s)T_1}{N}+O(N),
\]

trong đó `O(N)` là **chi phí bổ sung không âm** do cách triển khai trong mô hình giả định này.

Khi đó:

\[
S_{\mathrm{real}}(N)
=\frac{T_1}{sT_1+\frac{(1-s)T_1}{N}+O(N)}
=\frac{1}{s+\frac{1-s}{N}+\frac{O(N)}{T_1}}.
\]

### 11.1. Phép tính mẫu

Giả sử `T1=100` giây, `s=0,1`, `N=8`:

\[
T_{8,\mathrm{ideal}}=10+90/8=21{,}25\ \mathrm{s}.
\]

Nếu chi phí phối hợp giả định là `O(8)=8` giây:

\[
T_8=21{,}25+8=29{,}25\ \mathrm{s},
\]

\[
S(8)=100/29{,}25\approx3{,}419.
\]

So với speedup lý tưởng `100/21,25≈4,706`, phối hợp làm tốc độ tăng nhỏ hơn đáng kể.

### 11.2. Không coi `O(N)` là một hằng số phổ quát

Nhiều loại overhead phụ thuộc:

- N và số tác vụ.
- Số byte phải truyền.
- Số lần chạm barrier/lock.
- Bố cục cache/NUMA.
- Hệ điều hành và runtime.
- Kích thước input và phân bố dữ liệu.

Một số overhead có dạng gần `O(N)`, `O(\log N)` hoặc gần hằng số **trong một mô hình thuật toán cụ thể**, nhưng ký hiệu `O(N)` trong phương trình trên là **tên hàm chi phí**, không phải khẳng định chi phí có độ phức tạp tuyến tính Big-O theo N.

### 11.3. Vì sao có thể đo speedup vượt mô hình?

Đôi khi phiên bản song song chạy **nhanh hơn dự báo** vì tổng dữ liệu vừa trong cache của nhiều lõi thay vì không vừa cache của một lõi, hoặc vì thay đổi thuật toán/bố trí dữ liệu. Khi đó không còn đúng giả định “chi phí thêm chỉ không âm, công việc và hiệu suất xử lý mỗi phép giống nhau”.

**Superlinear speedup có thể quan sát được**, nhưng thường cần điều tra cache, NUMA, số liệu đo, khác thuật toán hoặc input. Nó không chứng minh Amdahl sai trong phạm vi giả định của định luật.

## 12. Phân loại chi phí phối hợp

Những chi phí thường gặp:

| Chi phí | Phát sinh ở đâu? | Tác động |
| --- | --- | --- |
| **Spawn/setup** | Tạo thread/process, nạp worker, mở kết nối | Tăng thời gian khởi đầu |
| **Scheduling/context switch** | OS/runtime điều phối task | CPU overhead, cache bị thay |
| **Partitioning** | Chia dữ liệu và công việc | Copy, phân phối, metadata |
| **Communication** | Truyền dữ liệu giữa worker/process/máy | Latency, bandwidth, serialization |
| **Synchronization** | Lock, atomic, barrier, condition | Chờ, giảm song song |
| **Reduction/merge** | Hợp nhất kết quả partial | Thời gian cộng dồn/đường găng |
| **Load imbalance** | Worker có lượng việc/độ khó khác | Worker nhanh phải chờ worker chậm |
| **Contention** | Cạnh tranh CPU, cache, RAM, disk, DB | Throughput giới hạn, latency tăng |
| **Coordination failures** | Retry, timeout, task bị hủy/lặp | Làm lại, mất công, lỗi đúng đắn |

Các chi phí này có thể chồng lấn; ví dụ một lock làm worker chờ, trong khi việc chờ còn kéo theo context switch. Khi đo, cần tránh **cộng trùng thời gian** từ các công cụ profiling có cách hạch toán khác nhau.

### 12.1. “Chờ” vẫn là chi phí end-to-end

Một worker không dùng CPU khi chờ barrier có thể hiển thị CPU usage thấp, nhưng **thời gian hoàn thành toàn job vẫn tăng**. Speedup thường dùng **wall time**, nên thời gian bị block vẫn ảnh hưởng trực tiếp.

## 13. Tạo thread/process và vòng đời worker

Tạo một thread hoặc process có chi phí cho:

- Cấu trúc quản lý task, stack và metadata.
- Khởi tạo runtime hoặc nạp module.
- Thiết lập vùng nhớ/địa chỉ, handle và kênh IPC.
- Scheduling và đồng bộ khi bắt đầu/dừng.

### 13.1. Chia quá vụn sẽ mất thời gian vào setup

Giả sử một tác vụ mất 50 microsecond tính toán nhưng mất 200 microsecond để tạo và phối hợp. Nếu mỗi task tạo process riêng, overhead có thể **lớn hơn chính công việc**.

Ngược lại, một phép xử lý mất vài giây có thể dễ bù overhead hơn. **Task granularity** (độ hạt tác vụ) cần đủ lớn so với chi phí phân phối.

### 13.2. Worker pool tái sử dụng

Thay vì tạo/huỷ mỗi process cho từng bản ghi, có thể khởi tạo một số worker cố định và đưa nhiều tác vụ vào pool:

```text
Tạo N worker một lần
      |
      v
Queue hữu hạn các job
      |
      +--> Worker 1: job 1, job 4, job 7...
      +--> Worker 2: job 2, job 5, job 8...
      +--> Worker N: ...
      |
      v
Gộp các kết quả
```

Pool giúp **khấu hao chi phí khởi động**, nhưng còn cần giới hạn queue, xử lý worker crash, retry và đảm bảo đóng tài nguyên.

### 13.3. Pool không loại bỏ chi phí IPC

Với process pool, việc truyền một cấu trúc Python lớn thường phải qua cơ chế serialize/copy hoặc shared memory được cấu hình rõ. Nếu task thực chất chỉ cộng hai số, serialize và IPC có thể tốn nhiều hơn phép tính.

Không nên mặc định “process độc lập = tăng tốc CPU” cho mọi đầu vào.

## 14. Đồng bộ hóa: khóa, atomic và barrier

Khi nhiều worker cùng truy cập dữ liệu mutable, cần bảo toàn **bất biến** của chương trình. Phối hợp để đúng có thể làm giảm tốc độ.

### 14.1. Lock tạo một đoạn truy cập độc quyền

```python
import threading


class SafeCounter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = threading.Lock()

    def add(self, amount: int) -> None:
        with self._lock:
            self._value += amount

    def value(self) -> int:
        with self._lock:
            return self._value


counter = SafeCounter()
workers = [
    threading.Thread(target=lambda: [counter.add(1) for _ in range(1_000)])
    for _ in range(4)
]
for worker in workers:
    worker.start()
for worker in workers:
    worker.join()
assert counter.value() == 4_000
```

Ví dụ đảm bảo cập nhật theo lock đối với biến chung, **không có mục tiêu chứng minh tăng tốc**. Nếu mọi worker đều phải giữ cùng một lock ở gần như mọi phép tính, lock có thể trở thành **điểm tuần tự nóng**.

### 14.2. Cấu trúc thuật toán tốt hơn một lock toàn cục

Giả sử cần cộng một triệu số:

- Thiết kế A: mọi worker cập nhật `global_sum` dưới lock cho **mỗi phần tử**.
- Thiết kế B: mỗi worker tính `local_sum` trên khối của mình, rồi gộp một lần.

Trong thiết kế B, số lần cần phối hợp toàn cục có thể giảm từ gần **một triệu** xuống gần **N lần cộng partial sums**. Đây thường là ví dụ điển hình cho nguyên tắc:

**Giảm số điểm phối hợp trên đường nóng, chứ không chỉ thêm worker.**

### 14.3. Barrier

**Barrier** là điểm đồng bộ mà các worker cần đạt đến trước khi đi tiếp. Nếu ba worker mất lần lượt 1, 1 và 10 giây ở một giai đoạn, những worker nhanh có thể phải chờ worker 10 giây.

```text
Worker A: [work 1s][wait 9s] | barrier
Worker B: [work 1s][wait 9s] | barrier
Worker C: [work 10s]        | barrier
```

Barrier không tự sai: nó có thể cần cho tính đúng. Nhưng barrier quá thường xuyên làm **load imbalance** trở thành thời gian chờ của toàn hệ.

### 14.4. Deadlock và livelock

- **Deadlock:** các worker chờ nhau theo chu trình, không thể tiến triển.
- **Livelock:** các worker vẫn hoạt động/phản ứng nhưng không hoàn thành công việc hữu ích theo tiêu chuẩn cần đạt.
- **Starvation:** một worker ít hoặc không được cấp cơ hội tiến triển dù hệ thống khác vẫn chạy.

Các lỗi này có thể khiến tốc độ giảm cực mạnh hoặc không hoàn tất. **Amdahl chỉ phân tích tốc độ khi chương trình đúng và kết thúc**, không chứng minh một thiết kế đồng thời không bị deadlock.

## 15. Giao tiếp và phân phối dữ liệu

Một công việc song song phải có cách đưa dữ liệu tới các worker và lấy kết quả về.

### 15.1. Truyền dữ liệu không miễn phí

Ví dụ:

```text
Master có dữ liệu 2 GiB
     |
     +--> gửi 2 GiB tới Worker A
     +--> gửi 2 GiB tới Worker B
     +--> gửi 2 GiB tới Worker C
     +--> gửi 2 GiB tới Worker D
```

Nếu sao chép toàn bộ 2 GiB cho mỗi worker, tổng dữ liệu truyền có thể lớn, gây pressure bộ nhớ/network ngay cả khi tính toán từng worker nhanh. Cách bố trí dữ liệu khác có thể chỉ cần **gửi các phần disjoint**, hoặc dùng shared memory có kiểm soát.

### 15.2. Mô hình latency + bandwidth

Một cách ước lượng thời gian gửi message kích thước m byte:

\[
T_{\mathrm{message}}\approx\alpha+\beta m,
\]

trong đó:

- `α` là chi phí cố định của một lần gửi (latency/setup).
- `β` là thời gian truyền/serialize trên mỗi byte theo mô hình.

Chia một bản tin thành nhiều message nhỏ có thể tăng tổng `α`; gộp quá lớn có thể tăng bộ nhớ tạm và độ trễ chờ batch. Mô hình trên bỏ qua contention, congestion và sự chồng lấp truyền/tính toán.

### 15.3. Tính toán/truyền dữ liệu có thể chồng lấp?

Có thể, **nếu** thuật toán, API và phần cứng hỗ trợ. Nếu phải đợi tất cả dữ liệu tới mới bắt đầu, thời gian truyền nằm trực tiếp trên đường găng; nếu xử lý theo chunk, một phần công việc có thể chồng lấp.

Không được trừ toàn bộ thời gian I/O khỏi tổng runtime chỉ vì dùng từ khóa `async`.

## 16. Mất cân bằng tải và worker chậm nhất

Nếu chia việc đều theo **số phần tử** nhưng mỗi phần tử có chi phí khác nhau, các worker không hoàn tất đồng thời.

### 16.1. Ví dụ

Giả sử có 4 worker và các thời gian xử lý khối là:

```text
Worker A:  2 giây
Worker B:  2 giây
Worker C:  2 giây
Worker D: 14 giây
```

Nếu cần đợi tất cả worker trước khi gộp, giai đoạn này mất **ít nhất 14 giây**, không phải trung bình 5 giây. Tổng 20 giây công việc nếu chia đều lý tưởng có thể cần 5 giây; phân phối mất cân bằng khiến **đường găng dài gần gấp ba**.

### 16.2. Static vs dynamic scheduling

| Cách chia | Ưu điểm | Điểm yếu |
| --- | --- | --- |
| **Static partition** | Ít overhead, locality tốt khi chi phí đều | Khó thích ứng dữ liệu không đồng đều |
| **Dynamic task queue** | Worker rảnh lấy task mới, giảm idle | Tốn queue/scheduling, có thể tranh chấp |
| **Work stealing** | Worker lấy việc từ worker khác khi rảnh | Tốn metadata, đồng bộ và giảm locality trong vài tình huống |
| **Ước lượng trọng số khối** | Cân bằng theo chi phí dự đoán | Ước lượng sai vẫn làm lệch |

Một cách cân bằng tốt **không nhất thiết tối ưu mọi workload**, vì overhead của dynamic scheduling có thể cao nếu từng task quá nhỏ.

### 16.3. “Straggler” trong hệ phân tán

Trong cụm máy, một worker có thể chậm vì CPU khác nhau, GC, network, local disk hoặc máy bị quá tải. Đôi khi người ta dùng speculative execution để khởi chạy bản sao task chậm, nhưng điều này **làm tăng công việc tổng**, có thể gây hiệu ứng trùng và không phù hợp task có side effect không idempotent.

## 17. Work–span model: tổng công việc và đường găng

Amdahl là một mô hình rất hữu ích nhưng đơn giản. Với một **đồ thị phụ thuộc tác vụ (DAG)**, ta còn có thể xét:

- **Work W:** tổng số đơn vị công việc nếu thực hiện hết mọi nút một lần.
- **Span D** (*critical path length*): tổng công việc trên đường phụ thuộc dài nhất; đây là **cận dưới thời gian** ngay cả khi có vô số bộ xử lý.
- **P:** số đơn vị xử lý có thể thực hiện công việc phù hợp.

```mermaid
flowchart LR
    A["Đọc dữ liệu: 2"] --> B["Xử lý khối 1: 6"]
    A --> C["Xử lý khối 2: 8"]
    A --> D["Xử lý khối 3: 4"]
    B --> E["Gộp: 3"]
    C --> E
    D --> E
```

Trong sơ đồ:

- `W = 2+6+8+4+3=23` đơn vị thời gian công việc.
- Đường găng đi qua **đọc 2 → khối 2 mất 8 → gộp 3**, nên `D=13`.

Với P bộ xử lý, mọi lịch chạy hợp lệ thỏa:

\[
\boxed{T_P\ge \max(W/P,\ D)}.
\]

Vì tổng W công việc phải được xử lý trên P đơn vị, và không lịch nào rút ngắn được **đường phụ thuộc bắt buộc D**.

### 17.1. Giới hạn tăng tốc từ work–span

Với mô hình đơn vị thực thi và công việc không đổi, `T1=W`:

\[
S(P)=W/T_P\le\min(P,\ W/D).
\]

Đại lượng `W/D` đôi khi gọi là **parallelism trung bình của DAG** hoặc **available parallelism**: mức tăng tốc tối đa do phụ thuộc tác vụ, ngay cả nếu P rất lớn.

Trong ví dụ, `W/D=23/13≈1,769`. Dù có 16 lõi, sơ đồ phụ thuộc không thể đạt 16× nếu không thay thuật toán/phụ thuộc.

### 17.2. Cận trên lịch greedy trong mô hình lý tưởng

Với các giả thiết chuẩn của DAG và scheduler greedy/work-conserving không có overhead bổ sung, một cận thường dùng:

\[
T_P\le W/P+D.
\]

Đây là cận toán học cho mô hình work–span, **không tự là thời gian bảo đảm trên một OS thực** có I/O, cache, network và tài nguyên không đồng nhất.

### 17.3. Amdahl và work–span liên hệ thế nào?

Trong mô hình Amdahl, phần tuần tự `sT1` nằm trên mọi đường hoàn tất, nên đó là một thành phần của **span**; nhưng span còn có thể bao gồm các phụ thuộc giữa các nhiệm vụ tưởng là “song song”.

**Số lõi không thể vượt qua đường găng; muốn tăng tốc mạnh, cần rút ngắn đường găng hoặc thay đổi cấu trúc phụ thuộc.**

## 18. Phần tuần tự do cấu trúc thuật toán

Nhiều chương trình có phụ thuộc dữ liệu khiến thứ tự là điều kiện cần cho tính đúng.

### 18.1. Tổng tiền tố (prefix sum)

Với dãy:

```text
Input:  [2, 5, 1, 3]
Prefix: [2, 7, 8, 11]
```

Thuật toán tuần tự có thể dùng:

```python
def prefix_sums(values: list[int]) -> list[int]:
    out: list[int] = []
    acc = 0
    for value in values:
        acc += value
        out.append(acc)
    return out


assert prefix_sums([2, 5, 1, 3]) == [2, 7, 8, 11]
```

Nếu trực tiếp chia các phần mà **không xử lý phụ thuộc giữa các prefix**, kết quả sai. Nhưng tồn tại các thuật toán **parallel scan** dùng các bước tổng hợp/phân phối theo cây, có work/span khác. Điều này cho thấy “không song song được” đôi khi chỉ đúng với **một cách cài đặt**, không phải với **bài toán toán học**.

### 18.2. Cấu trúc dữ liệu ảnh hưởng phần tuần tự

Một hệ thống giữ toàn bộ trạng thái trong một dictionary dùng chung và khóa toàn cục có thể tạo phần tuần tự lớn. Chuyển thành nhiều shard độc lập, cập nhật theo key hoặc thiết kế data-parallel có thể giảm contention, nếu bài toán cho phép.

Thay đổi như vậy phải bảo toàn **điều kiện đúng**, ví dụ hai cập nhật cùng một học viên không được làm mất dữ liệu hoặc phá quy tắc điểm số.

## 19. Độ hạt của task và điểm hòa vốn chi phí phối hợp

**Task granularity** là độ lớn trung bình của phần việc giao cho một worker. Chia quá thô làm thiếu việc cho một số worker; chia quá nhỏ làm tăng chi phí quản lý.

Giả sử có M công việc độc lập, mỗi công việc cần c đơn vị thời gian để tính và h đơn vị thời gian để phân phối/thu hồi kết quả. Nếu dùng N worker, một mô hình đơn giản cho chi phí:

\[
T_N\approx T_{\mathrm{setup}}+\frac{Mc}{N}+\frac{Mh}{N}
+T_{\mathrm{merge}},
\]

**chỉ khi** overhead h trên mỗi task được thực hiện song song cùng năng lực với phần tính toán. Nếu có một dispatcher **tuần tự** phải xử lý h cho mỗi task, mô hình thích hợp hơn có thể là:

\[
T_N\gtrsim Mh+\frac{Mc}{N},
\]

và có thể còn thêm các bước tuần tự khác.

### 19.1. Vì sao khác vị trí overhead lại khác scaling?

- Nếu overhead **phân bố đều và overlap**, tăng N có thể giảm cả phần c và một phần h.
- Nếu **master** phải serialize/dispatch mọi task theo một đường duy nhất, `Mh` trở thành cận dưới rất rõ.
- Nếu mọi worker tranh cùng một lock để lấy job, thời gian chờ tăng theo contention.

Do đó không đủ nói “mỗi task tốn 1 ms overhead” để tính speedup; cần biết **overhead nằm trên đường găng nào** và có thể overlap không.

### 19.2. Gộp nhiều phần tử vào một task

Giả sử xử lý mỗi phần tử tốn 10 microsecond, dispatch mỗi task tốn 100 microsecond:

| Kích thước chunk | Tính toán/chunk | Dispatch/chunk | Tỷ lệ dispatch so với tính toán |
| ---: | ---: | ---: | ---: |
| 1 | 10 µs | 100 µs | 1000% |
| 10 | 100 µs | 100 µs | 100% |
| 100 | 1000 µs | 100 µs | 10% |
| 1000 | 10000 µs | 100 µs | 1% |

Số liệu là **giả định mô hình**. Chunk lớn giảm số lần dispatch, nhưng có thể làm **mất cân bằng tải và tăng peak memory**; không thể chọn kích thước chunk chỉ bằng một cột tỷ lệ.

### 19.3. Chọn kích thước theo workload

Với phần tử có thời gian xử lý đồng đều, chunk lớn thường ít overhead. Với phần tử có độ khó biến thiên mạnh, chunk nhỏ hơn có thể giúp worker rảnh lấy việc và cân bằng. Điểm tối ưu là **đánh đổi giữa quản lý task, locality và thời gian worker chờ nhau**.

## 20. Tranh chấp trên shared state và tính đúng

Một phép tính có thể song song hóa nhưng phải cập nhật **bộ đếm, cache hoặc hàng đợi** dùng chung. Nếu mỗi thao tác cần khóa, thời gian thực sẽ gồm cả **lock acquisition, contention, waiting và cache coherence**.

### 20.1. Một bộ đếm toàn cục làm nghẽn

```text
Worker 1: tính -> lock -> counter += 1 -> unlock
Worker 2: tính -> chờ lock -> counter += 1 -> unlock
Worker 3: tính -> chờ lock -> counter += 1 -> unlock
...
```

Khi phần tính toán ngắn hơn thời gian phối hợp, tăng số worker có thể chỉ khiến **nhiều worker chờ nhau**. Một phương án thường tốt hơn:

1. Mỗi worker có **local counter**.
2. Worker tính trên dữ liệu riêng.
3. Sau cùng gộp `N` bộ đếm trong một reduction.

### 20.2. Đồng bộ là chi phí để bảo toàn bất biến

Không nên “tối ưu” bằng cách bỏ khóa nếu điều đó làm chương trình race và sai. Mục tiêu là **thay đổi cách chia dữ liệu hoặc thay đổi thuật toán** để giảm cần đồng bộ, không đánh đổi tính đúng lấy benchmark đẹp.

### 20.3. Lock contention khác deadlock

- **Contention:** nhiều worker muốn cùng khóa, nhưng vẫn tiến triển.
- **Deadlock:** phụ thuộc chu trình khiến worker không thể tiếp tục.
- **Starvation:** có worker không được phục vụ đủ lâu.

Contention làm throughput giảm; deadlock có thể làm thời gian hoàn thành **vô hạn hoặc không có kết quả**. Cách điều tra và sửa chúng khác nhau.

## 21. Cache, băng thông bộ nhớ và false sharing

Ngay cả khi phần tính toán không cần khóa, nhiều lõi vẫn chia sẻ **bộ điều khiển bộ nhớ, cache hierarchy, NUMA topology và băng thông RAM**.

### 21.1. Memory-bound workload

Giả sử mỗi phép tính chỉ cộng 1 vào một số nhưng phải đọc/ghi lượng dữ liệu lớn. Khi tốc độ truyền từ RAM đã gần bão hòa, thêm lõi **không tăng băng thông tương ứng**.

Một mô hình đơn giản:

\[
T_{\mathrm{memory}}\gtrsim
\frac{\text{Byte bắt buộc truyền qua tầng nhớ đang xét}}
{\text{Băng thông duy trì được}}.
\]

Nếu tổng băng thông của vùng tài nguyên đó không tăng theo N, công việc memory-bound sẽ **không đạt scaling tuyến tính** dù từng lõi còn khả năng tính toán.

### 21.2. Cache locality

Phân dữ liệu thành các khối liên tục cho mỗi worker có thể tăng **spatial locality** và giảm việc truy cập rải rác. Tuy nhiên nếu chia làm những khối quá lớn khiến một số worker rảnh, load imbalance lại tăng.

### 21.3. False sharing

**False sharing** xảy ra khi các worker sửa **các biến logic khác nhau**, nhưng biến đó nằm trên **cùng cache line**; giao thức cache coherence có thể khiến cache line liên tục chuyển trạng thái giữa các lõi.

```text
Cache line (ví dụ 64 byte, tùy CPU)
┌─────────────────────────────────┐
│ counter_A │ counter_B │ padding  │
└─────────────────────────────────┘
     ^             ^
  Worker A      Worker B

Không cùng biến, nhưng cùng cache line.
```

Đây không nhất thiết là data race: mỗi worker có thể chỉ sửa biến của mình một cách đúng. Nhưng **performance** vẫn giảm do cache-line ownership. Một cách khắc phục có thể là **padding/alignment hoặc bố trí dữ liệu khác** cho counters thường xuyên cập nhật.

### 21.4. NUMA

Trong hệ nhiều socket/NUMA node, truy cập bộ nhớ gần lõi có thể nhanh hơn truy cập bộ nhớ thuộc node khác. Chuyển worker giữa các CPU hoặc đặt data sai node có thể tăng memory latency và giảm bandwidth.

Không thể tính số worker tối ưu mà bỏ qua **memory placement**, đặc biệt với workload lớn hoặc hệ nhiều CPU socket.

### 21.5. Superlinear speedup có thể do cache

Một dataset quá lớn đối với cache của một lõi nhưng vừa trong cache phân tán của nhiều lõi có thể khiến **bản song song giảm memory misses** đáng kể, đôi khi quan sát `S(N)>N`.

Điều này không phải “phép màu”: tổng hệ thống cache đang **khác** hoặc thuật toán thực tế làm ít I/O hơn, trái với giả thiết tốc độ xử lý mỗi đơn vị và lượng công việc hiệu dụng không đổi.

## 22. Song song hóa I/O và điểm nghẽn dùng chung

Một chương trình có thể mở nhiều yêu cầu mạng/đĩa đồng thời và tận dụng thời gian chờ. Nhưng nếu tất cả dùng **một đĩa đã bão hòa**, throughput không thể tăng vô hạn.

### 22.1. Hai trường hợp khác nhau

**Trường hợp A: nhiều nguồn độc lập chờ mạng**

```text
Request 1: [wait remote 1 s]
Request 2: [wait remote 1 s]
Request 3: [wait remote 1 s]
Request 4: [wait remote 1 s]
```

Nếu có thể phát đồng thời và các dịch vụ thực sự độc lập, tổng thời gian của một batch có thể giảm gần 4× so với gọi tuần tự. Đây là **chồng lấp thời gian chờ**, không có nghĩa CPU đã làm gấp bốn lần số phép tính mỗi giây.

**Trường hợp B: một DB chỉ xử lý 100 giao dịch/giây**

Đẩy 1000 giao dịch/giây tới DB không tự làm DB chạy 1000 giao dịch/giây. Queue, timeout, retry và lock có thể khiến **latency tăng mạnh**.

### 22.2. Little's Law và concurrency

Trong hệ ổn định với phạm vi đo nhất quán:

\[
L=\lambda W,
\]

trong đó `L` là số công việc trung bình đang ở trong hệ, `λ` là throughput trung bình, `W` là thời gian trung bình trong hệ.

Nếu giữ throughput cố định mà thời gian xử lý/chờ tăng, số request in-flight cần giữ có thể tăng; chúng còn tiêu thụ **RAM, FD và connection pool**.

Quan hệ này **không hứa** mở thêm concurrency sẽ tăng `λ` nếu dependency đã đạt giới hạn.

### 22.3. Mục tiêu cần chọn chính xác

- Với **một batch I/O**, quan tâm `wall time` và concurrency hữu ích.
- Với **dịch vụ trực tuyến**, quan tâm throughput, p95/p99 latency, tỷ lệ lỗi và budget.
- Với **data pipeline**, quan tâm áp lực queue, băng thông giữa các stage, backpressure và điểm chặn.

Không gộp các metric trên thành một “speedup” duy nhất không có định nghĩa.

## 23. Pipeline parallelism và luật của stage chậm nhất

Một pipeline có các stage `A → B → C`; mỗi stage xử lý item khác nhau cùng lúc:

```text
Thời gian:    t0     t1     t2     t3     t4
Stage A:     A(1)   A(2)   A(3)   A(4)
Stage B:            B(1)   B(2)   B(3)
Stage C:                   C(1)   C(2)
```

Sau khi pipeline “đầy”, các stage có thể hoạt động đồng thời trên **những item khác nhau**, tăng throughput. Nhưng **latency của một item** vẫn bao gồm thời gian đi qua những stage của nó.

### 23.1. Throughput bị stage nghẽn chặn

Giả sử theo mô hình đơn giản không có overhead, mỗi stage chỉ xử lý một item tại một thời điểm:

- A: 100 item/giây.
- B: 40 item/giây.
- C: 80 item/giây.

Throughput bền vững của toàn pipeline **không thể vượt 40 item/giây** nếu không tăng năng lực B hoặc thay thiết kế.

### 23.2. Vì sao chỉ nhân đôi A ít hiệu quả?

Nếu A được tăng từ 100 lên 200 item/giây mà B vẫn 40, năng lực end-to-end không được cải thiện trong mô hình này. Thay vào đó, queue trước B có thể tăng nhanh hơn nếu A không chịu backpressure.

Đây là phiên bản thực tế của tư duy Amdahl: **tối ưu phần không nằm trên điểm nghẽn có thể không tạo cải thiện toàn hệ thống**.

### 23.3. Pipeline không biến một item thành ba item

Pipeline song song hóa **giữa các item** khác với chia **một item** thành nhiều phép tính. Khi nói “gấp ba tốc độ”, phải làm rõ đó là **throughput của nhiều item** hay **latency của một item**.

## 24. Python: thread, process, GIL và async

Khi chọn hiện thực trong Python, phải xét **runtime và workload**.

### 24.1. Thread cho I/O-bound

Nhiều thread có thể chờ I/O xen kẽ, phù hợp khi dùng API blocking có thể giải phóng luồng thực thi hoặc kernel chờ.

```python
from concurrent.futures import ThreadPoolExecutor
import time


def wait_for_simulated_io(value: int) -> int:
    time.sleep(0.05)  # Chỉ mô phỏng chờ; không gọi mạng thật.
    return value * value


def run_thread_example() -> list[int]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(wait_for_simulated_io, range(8)))


assert run_thread_example() == [i * i for i in range(8)]
```

Đoạn mã thể hiện **cấu trúc thực thi các thao tác chờ độc lập**. Nó không chứng minh một hệ thống mạng thật sẽ chạy nhanh gấp bốn, và `sleep` chỉ là mô phỏng, không đại diện mọi chi phí I/O.

### 24.2. Thread CPU-bound và GIL

Ở các build CPython truyền thống có **Global Interpreter Lock (GIL)**, nhiều thread không thực thi song song phần lớn **Python bytecode CPU-bound** trên nhiều lõi như mong đợi. Những thư viện native có thể giải phóng GIL, và một số build/runtime khác có hành vi khác; do vậy kết luận cần gắn với **phiên bản/build Python và loại công việc**.

**GIL không tự bảo đảm tính nguyên tử cho mọi cập nhật nhiều bước**; ứng dụng vẫn phải dùng đồng bộ phù hợp.

### 24.3. Process cho CPU-bound

Nhiều process Python có thể thực hiện tính toán trên nhiều lõi độc lập, nhưng phải trả:

- Khởi động process, import modules.
- Serialization/marshalling dữ liệu.
- IPC hoặc shared memory.
- Bộ nhớ riêng và copy-on-write theo nền tảng.
- Thu thập kết quả và xử lý worker lỗi.

Với task rất nhỏ, các chi phí này có thể khiến phiên bản dùng process **chậm hơn chạy một process**.

### 24.4. Async I/O

`asyncio` giúp nhiều coroutine **xen kẽ khi chờ I/O** trong một hoặc ít thread theo cách runtime sử dụng. Từ khóa `async` không tự làm phép tính CPU-bound chạy song song.

```python
import asyncio


async def one_operation(value: int) -> int:
    await asyncio.sleep(0.05)  # Giả lập I/O bất đồng bộ.
    return value + 1


async def main() -> list[int]:
    return list(await asyncio.gather(
        *(one_operation(i) for i in range(5))
    ))


assert asyncio.run(main()) == [1, 2, 3, 4, 5]
```

`asyncio.run` dành cho điểm vào khi **chưa có event loop đang chạy**. Trong notebook/server có event loop hiện hữu, tích hợp theo API của môi trường thay vì gọi lồng tùy ý.

### 24.5. Bảng lựa chọn khởi đầu

| Workload | Cơ chế thường cân nhắc | Cần đo thêm |
| --- | --- | --- |
| CPU-bound Python thuần | Process pool, thuật toán/vectorization | IPC, data transfer, overhead |
| Nhiều I/O blocking | Thread pool hữu hạn | FD, queue, latency, GIL behavior |
| I/O có API bất đồng bộ | `asyncio`/event loop | Backpressure, số task chờ |
| Native numeric kernels | Thư viện vectorized/multithread | Số thread nội bộ, bandwidth |
| Batch trên nhiều máy | Distributed workers | Serialization, mạng, stragglers |

## 25. GPU và các bộ tăng tốc

GPU có thể thực thi nhiều phép tính giống nhau trên những tập dữ liệu lớn, nhưng không phải một bộ tăng tốc phổ quát:

- Có chi phí **chuyển dữ liệu host ↔ device**.
- Có chi phí **khởi chạy kernel**, cấp phát/đồng bộ.
- Workload có nhánh phụ thuộc khó vectorize có thể kém hiệu quả.
- Bộ nhớ GPU có giới hạn dung lượng/bandwidth riêng.
- Một số kernel bị giới hạn bởi memory bandwidth hoặc occupancy.

### 25.1. Suy nghĩ theo Amdahl

Giả sử một workload có:

```text
10%: chuẩn bị dữ liệu và kiểm tra trên CPU
80%: ma trận có thể tăng tốc bằng GPU
10%: chuyển/gộp kết quả
```

Ngay cả nếu phần GPU lý tưởng nhanh vô hạn, phần 20% khác vẫn khiến speedup tối đa **5×** nếu các phần đó giữ nguyên và chưa tính overhead bổ sung.

Nếu truyền dữ liệu sang GPU tốn thêm nhiều thời gian, speedup thực tế có thể thấp hơn hoặc thậm chí chậm đi so với CPU.

### 25.2. Data residency

Nếu một pipeline thực hiện nhiều phép tính liên tiếp trên cùng dữ liệu GPU, giữ dữ liệu **trên device** có thể giảm chi phí truyền giữa các bước. Nếu mỗi phép tính lại tải dữ liệu từ RAM sang GPU rồi tải về, tổng thời gian truyền có thể chi phối.

Đây là lý do cần tối ưu **đường đi dữ liệu end-to-end**, không chỉ tốc độ của một GPU kernel.

## 26. Hệ thống phân tán và chi phí mạng

Chia một bài toán sang nhiều máy có thể có năng lực CPU/RAM lớn hơn, nhưng phải đối mặt với:

- Độ trễ và băng thông giữa máy.
- Serialize/deserialize.
- Metadata, scheduling và phân chia dữ liệu.
- Worker chậm và sự cố mạng.
- Đồng bộ giữa các stage.
- Phát lại job khi một worker lỗi.

### 26.1. Map–reduce ở mức khái niệm

```text
               Dữ liệu đầu vào
               /      |       \
              v       v        v
            Map A   Map B    Map C
              \       |       /
               v      v      v
              Shuffle / partition
                       |
                       v
                 Reduce / output
```

Các tác vụ map có thể song song, nhưng **shuffle và reduce** có thể bị giới hạn bởi network, disk, skew hoặc một key cực lớn.

### 26.2. Data skew

Giả sử 90% bản ghi thuộc cùng một key và quy tắc reducer bắt buộc key đó xử lý ở một reducer. Dù tạo 100 reducer, một reducer vẫn phải xử lý hầu hết dữ liệu. Đây là **mất cân bằng tải do phân bố input**, không nhất thiết do phần cứng yếu.

Có thể cần **pre-aggregation, key salting (nếu phép toán cho phép), thay thuật toán hoặc phân vùng đặc biệt**. Nhưng với phép toán không kết hợp/không giao hoán, gộp/tách khác thứ tự có thể làm thay đổi kết quả.

### 26.3. Hỏng worker và tính đúng

Một hệ thống phân tán có thể retry task bị lỗi; nếu task có side effect (ví dụ ghi điểm vào DB), phát lại có thể **tạo kết quả trùng**. Cần idempotency hoặc transaction phù hợp, không chỉ tối ưu speedup.

### 26.4. Tốc độ mạng là tài nguyên chia sẻ

Nếu mỗi worker cần truyền 10 GiB về một coordinator duy nhất, coordinator/network có thể là **điểm nghẽn tuần tự**. Thay vì gửi mọi raw record, có thể gửi kết quả tổng hợp nhỏ hơn **nếu** nghiệp vụ cho phép.

## 27. Strong scaling và weak scaling

**Strong scaling:** giữ **tổng kích thước bài toán cố định**, tăng số đơn vị xử lý và đo thời gian giảm như thế nào.

**Weak scaling:** tăng khối lượng bài toán tỷ lệ với số đơn vị xử lý, sao cho **khối lượng trên mỗi đơn vị** gần như giữ nguyên, rồi đo thời gian/throughput.

### 27.1. Strong scaling minh họa

```text
Một triệu bản ghi cố định:
N = 1, 2, 4, 8, 16
Mỗi cấu hình xử lý đúng một triệu bản ghi.
Đo T1, T2, T4, T8, T16.
```

Đây là phạm vi tự nhiên của Amdahl **fixed-size**. Khi N lớn, mỗi worker nhận ít việc, overhead và phần tuần tự chiếm tỷ trọng cao hơn.

### 27.2. Weak scaling minh họa

```text
N = 1: 100 nghìn bản ghi
N = 2: 200 nghìn bản ghi
N = 4: 400 nghìn bản ghi
N = 8: 800 nghìn bản ghi
```

Nếu thời gian gần không đổi, hệ có **weak scaling tốt**: đã xử lý nhiều dữ liệu hơn trong thời gian tương đương.

Không được gọi tỷ lệ `T(100.000,1)/T(800.000,8)` là speedup strong scaling vì số lượng việc khác nhau.

### 27.3. Gustafson's law: bài toán lớn hơn trên nhiều bộ xử lý

Trong một mô hình chuẩn hóa **thời gian chạy của bài toán đã mở rộng trên N bộ xử lý**, giả sử `s'` là tỷ phần tuần tự quan sát được trong thời gian song song, có thể viết **scaled speedup theo Gustafson**:

\[
\boxed{S_G(N)=s'+N(1-s')=N-s'(N-1)}.
\]

Điểm khác với Amdahl:

- Amdahl thường xem **công việc giữ nguyên** và quan sát thời gian giảm.
- Gustafson xem **bài toán được mở rộng** khi có thêm tài nguyên, nên phần song song có thể tăng cùng N.

Hai luật **không mâu thuẫn**, vì chúng trả lời **hai câu hỏi khác nhau**.

### 27.4. Ví dụ Gustafson

Với `N=16` và `s'=0,05`:

\[
S_G(16)=16-0{,}05(15)=15{,}25.
\]

Con số này là **scaled speedup trong mô hình Gustafson**, không phải tuyên bố bài toán nhỏ cố định chạy nhanh gấp 15,25 lần. Cần biết tỷ phần thời gian `s'` được đo ở **cấu hình và bài toán đã mở rộng**.

### 27.5. Chọn mô hình theo câu hỏi

| Câu hỏi | Mô hình ưu tiên |
| --- | --- |
| Một job cố định giảm thời gian bao nhiêu khi thêm lõi? | Amdahl, strong scaling |
| Khi thêm worker, có xử lý dữ liệu lớn hơn trong cùng thời gian không? | Weak scaling, Gustafson |
| Các task có phụ thuộc phức tạp tạo đường găng nào? | Work–span |
| Nhiều máy trao đổi m byte có tốn bao lâu? | Communication model và profiling |
| Nhiều service tranh DB/đĩa tới điểm bão hòa? | Queueing, throughput, resource bottlenecks |

## 28. Amdahl mở rộng cho phần được tăng tốc k lần

Không phải mọi cải tiến đều là “N lõi cho phần song song”. Ta có thể tối ưu **một thành phần chiếm tỷ lệ p** của thời gian ban đầu để nó chạy nhanh hơn k lần, còn phần `1−p` không đổi:

\[
\boxed{S_{\mathrm{improve}}=\frac{1}{(1-p)+p/k}}.
\]

Đây là dạng Amdahl áp dụng cho **tối ưu một bộ phận**.

### 28.1. Ví dụ chọn nơi tối ưu

Giả sử một chương trình dành:

```text
Parse dữ liệu:     20%
Tính toán:         70%
Ghi kết quả:       10%
```

Nếu tăng tốc parse **10×**, nhưng các phần khác không đổi:

\[
S=\frac{1}{0{,}8+0{,}2/10}
=\frac{1}{0{,}82}\approx1{,}220.
\]

Nếu tăng tốc tính toán **2×**:

\[
S=\frac{1}{0{,}3+0{,}7/2}
=\frac{1}{0{,}65}\approx1{,}538.
\]

Tối ưu phần 70% dù chỉ nhanh gấp hai có thể tạo lợi ích toàn bộ **lớn hơn** tối ưu phần 20% nhanh gấp mười.

### 28.2. Một phiên bản có nhiều pha

Nếu `T1` gồm những pha `f_i`, `Σ f_i=1`, và pha i được tăng tốc `k_i` lần với chi phí mới `O`:

\[
T_{\mathrm{new}}
=T_1\sum_i \frac{f_i}{k_i}+O,
\qquad
S=\frac{1}{\sum_i f_i/k_i+O/T_1}.
\]

Đây là mô hình cộng thời gian **chỉ khi các pha được biểu diễn thành những phần không chồng lấp theo mốc đo và cách cải tiến phù hợp giả định**. Nếu có overlap hoặc thay đổi cấu trúc việc, phải mô hình lại.

### 28.3. “Tối ưu đoạn nóng” quan trọng hơn “tối ưu đoạn dễ”

Một hàm chạy nhanh gấp 100 nhưng chỉ chiếm 0,1% thời gian ban đầu tạo lợi ích tối đa rất nhỏ, ngay cả khi loại bỏ gần toàn bộ thời gian hàm đó. **Profiling trước khi tối ưu** giúp tránh dành công sức vào phần không quyết định hiệu năng end-to-end.

## 29. Khi có overhead tăng theo N, số worker tối ưu có thể hữu hạn

Trong mô hình Amdahl lý tưởng, tăng N không làm tăng thời gian; tốc độ chỉ **tiệm cận một giới hạn**. Nhưng trong chương trình thật, thêm worker có thể tăng overhead.

Giả sử một mô hình minh họa:

\[
T_N=10+\frac{90}{N}+0{,}4(N-1),
\]

với thời gian tính bằng giây, N là số worker nguyên dương, phần tuần tự 10 giây, phần chia được 90 giây và overhead tăng 0,4 giây cho mỗi worker bổ sung. Đây là **hàm giả định**, không phải quy luật OS.

### 29.1. Một bảng thời gian

| N worker | Phần tuần tự | Phần chia lý tưởng | Overhead | Tổng thời gian |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 10 s | 90 s | 0 s | 100 s |
| 2 | 10 s | 45 s | 0,4 s | 55,4 s |
| 4 | 10 s | 22,5 s | 1,2 s | 33,7 s |
| 8 | 10 s | 11,25 s | 2,8 s | 24,05 s |
| 15 | 10 s | 6 s | 5,6 s | 21,6 s |
| 16 | 10 s | 5,625 s | 6 s | 21,625 s |
| 32 | 10 s | 2,8125 s | 12,4 s | 25,2125 s |
| 64 | 10 s | 1,40625 s | 25,2 s | 36,60625 s |

Ở đây 15 worker nhanh hơn 32 hoặc 64 worker: **lợi ích phân chia bị overhead tăng vượt qua**.

### 29.2. Tìm điểm tối ưu trong mô hình liên tục

Tạm xem N là biến thực dương:

\[
\frac{dT_N}{dN}=-\frac{90}{N^2}+0{,}4.
\]

Đặt đạo hàm bằng 0:

\[
N^2=\frac{90}{0{,}4}=225,\qquad N=15.
\]

Vì đạo hàm thứ hai `180/N³>0` tại N>0 nên đó là cực tiểu của mô hình liên tục. Với N nguyên, so sánh 14, 15, 16 cho thấy N=15 tối ưu trong mô hình này.

### 29.3. Điểm tối ưu thực tế

Không thể lấy con số 15 áp vào mọi chương trình. Trong hệ thống thật, overhead thường **không tuyến tính** và đường cong có thể có nhiều ngưỡng do NUMA/cache, CPU quota, số socket, I/O hoặc băng thông. Dùng mô hình để **hình thành giả thuyết**, rồi đo nhiều cấu hình.

## 30. Python: tính bảng Amdahl một cách tái lập

Hàm sau tính trực tiếp các đại lượng lý tưởng, không cần tạo thread/process.

```python
import math


def amdahl_speedup(serial_fraction: float, workers: int) -> float:
    if not 0.0 <= serial_fraction <= 1.0:
        raise ValueError("serial_fraction phải trong [0, 1]")
    if workers < 1:
        raise ValueError("workers phải >= 1")
    return 1.0 / (
        serial_fraction + (1.0 - serial_fraction) / workers
    )


def amdahl_efficiency(serial_fraction: float, workers: int) -> float:
    return amdahl_speedup(serial_fraction, workers) / workers


def amdahl_limit(serial_fraction: float) -> float:
    if not 0.0 <= serial_fraction <= 1.0:
        raise ValueError("serial_fraction phải trong [0, 1]")
    return math.inf if serial_fraction == 0 else 1.0 / serial_fraction


assert amdahl_speedup(0.1, 1) == 1.0
assert math.isclose(amdahl_speedup(0.1, 8), 4.705882352941177)
assert math.isclose(amdahl_efficiency(0.1, 8), 0.5882352941176471)
assert amdahl_limit(0.1) == 10.0
assert math.isinf(amdahl_limit(0))
```

### 30.1. In bảng thử nghiệm lý thuyết

```python
def show_table(serial_fraction: float) -> None:
    print(f"s = {serial_fraction:.2f}")
    print(f"{'N':>4} {'speedup':>12} {'efficiency':>12}")
    for workers in (1, 2, 4, 8, 16, 32, 64):
        speedup = amdahl_speedup(serial_fraction, workers)
        efficiency = amdahl_efficiency(serial_fraction, workers)
        print(f"{workers:4d} {speedup:12.3f} {efficiency:12.1%}")


show_table(0.10)
```

Kết quả chỉ mô tả **đường cong Amdahl lý tưởng**. Thay `s` để thấy mức nhạy cảm với tỷ lệ tuần tự: từ `s=0,10` xuống `s=0,01` có thể mang lại **khác biệt rất lớn** ở N cao.

### 30.2. Ước lượng `s` từ speedup đo được

```python
def effective_serial_fraction(speedup: float, workers: int) -> float:
    if workers <= 1:
        raise ValueError("Cần ít nhất 2 đơn vị để ước lượng s")
    if speedup <= 0 or not math.isfinite(speedup):
        raise ValueError("speedup phải hữu hạn và dương")
    return (workers / speedup - 1.0) / (workers - 1.0)


assert math.isclose(effective_serial_fraction(2.5, 4), 0.2)
assert math.isclose(effective_serial_fraction(4.0, 4), 0.0)
```

**Cảnh báo:** đây là `s` **hiệu dụng theo phương trình Amdahl**, không tự là tỷ lệ code tuần tự. Nếu kết quả âm hoặc lớn hơn 1, chương trình và phép đo không phù hợp với giả định lý tưởng của phép đảo.

### 30.3. Một hàm mô hình hóa chi phí bổ sung

```python
def modeled_time(
    baseline_seconds: float,
    serial_fraction: float,
    workers: int,
    extra_overhead_seconds: float = 0.0,
) -> float:
    if baseline_seconds <= 0 or not math.isfinite(baseline_seconds):
        raise ValueError("baseline phải hữu hạn và dương")
    if extra_overhead_seconds < 0:
        raise ValueError("overhead phải không âm trong mô hình này")
    speedup_ideal = amdahl_speedup(serial_fraction, workers)
    return baseline_seconds / speedup_ideal + extra_overhead_seconds


assert math.isclose(modeled_time(100, 0.1, 8, 8), 29.25)
```

Phải lấy overhead từ **giả định hoặc phép đo riêng**; nó không tự xuất hiện chỉ vì truyền số worker vào hàm.

## 31. Thiết kế benchmark thực tế

Một benchmark đáng tin cậy cần trả lời: **“Đã đo đúng cùng công việc chưa, và công việc có thực sự hoàn thành đúng không?”**

### 31.1. Chọn một định nghĩa tốc độ tăng

Với strong scaling:

\[
S_{\mathrm{measured}}(N)
=\frac{\operatorname{time}(\text{same workload},1)}
{\operatorname{time}(\text{same workload},N)}.
\]

Tính đúng:

- Đầu vào và kết quả nghiệp vụ phải tương đương.
- Không bỏ bớt dữ liệu ở phiên bản song song.
- Phải chờ tất cả worker hoàn tất, không đo chỉ thời điểm submit job.
- Phải tính cả phần chia việc, kết quả merge và cleanup cần cho hoàn tất.

### 31.2. Bước đo chuẩn

1. **Định nghĩa công việc:** dữ liệu, n, thuật toán, output/checksum, error handling.
2. **Định nghĩa cấu hình:** N worker/lõi, runtime/build, affinity, CPU quota, RAM và storage.
3. **Warm-up có mục đích:** cache/JIT/import rồi xác định warm-up có tính vào kết quả không.
4. **Chọn công cụ thời gian:** `time.perf_counter()` cho elapsed time, profiler khi cần.
5. **Lặp nhiều lần:** báo median và độ phân tán; giữ điều kiện đo tương đương.
6. **Giám sát hệ thống:** CPU usage/throttling, memory, queue, lock wait, I/O.
7. **Kiểm tra kết quả:** output đúng, không race, không thiếu công việc hoặc lỗi bị nuốt.
8. **Tính speedup và efficiency:** cùng một baseline.
9. **Thử nhiều N:** ví dụ 1,2,4,8,16,32 theo năng lực thực tế.
10. **Giải thích** chỗ đường cong đổi hướng thay vì chỉ chọn cấu hình nhanh nhất.

### 31.3. Hàm đo lặp một callable đồng bộ

```python
from statistics import median
from time import perf_counter
from collections.abc import Callable


def measure_runs(action: Callable[[], object], repeats: int = 7) -> list[float]:
    if repeats <= 0:
        raise ValueError("repeats phải dương")
    samples: list[float] = []
    for _ in range(repeats):
        start = perf_counter()
        action()
        samples.append(perf_counter() - start)
    return samples


def summarize(samples: list[float]) -> float:
    if not samples:
        raise ValueError("Cần ít nhất một mẫu")
    return median(samples)


measurements = measure_runs(lambda: sum(range(10_000)))
assert len(measurements) == 7
assert all(sample >= 0 for sample in measurements)
print("Median elapsed seconds:", summarize(measurements))
```

Ví dụ đo phương pháp chứ **không phải benchmark đa lõi**. Hàm `measure_runs` giả định callable không cần reset state. Với action có side effect, phải thiết kế **reset đầu vào** hoặc dùng process/job riêng cho mỗi lần để tránh các lượt chạy không tương đương.

### 31.4. Đừng benchmark chỉ việc tạo future

Sai về phạm vi:

```python
# Sai nếu muốn đo thời gian hoàn tất toàn bộ:
# start = perf_counter()
# futures = [executor.submit(work, x) for x in inputs]
# elapsed = perf_counter() - start
# "elapsed" chỉ đo việc submit, không đo xử lý xong.
```

Đúng theo mục tiêu end-to-end là **đợi tất cả future/result hoàn tất** trước khi lấy mốc kết thúc, đồng thời xử lý ngoại lệ worker.

### 31.5. Cẩn thận nested parallelism

Một process pool có 8 worker, mỗi worker gọi thư viện số học tự tạo 8 thread, có thể tạo **tới hàng chục thread tính toán** tranh cùng lõi. Kết quả có thể tệ hơn do oversubscription.

Nên quan sát **số thread thực và cấu hình thư viện native** thay vì chỉ đọc `max_workers=8`.

### 31.6. Kiểm soát cache và input

Nếu lần thứ nhất phải đọc dữ liệu từ disk còn lần sau đã có trong page cache, speedup có thể phản ánh **cache warm-up** hơn là thuật toán song song. Cần cố định điều kiện hoặc tách riêng thí nghiệm cold/warm cache.

### 31.7. Không lấy một mẫu làm bằng chứng tối ưu

Khả năng nhiễu gồm scheduling, CPU frequency scaling, GC, I/O, mạng, antivirus, thermal throttling và process nền. Một benchmark có thể cần **confidence interval hoặc phân phối mẫu**, nhưng ít nhất nên báo median và vài phân vị/độ phân tán thay vì một con số đơn lẻ.

## 32. Mẫu bảng báo cáo speedup

| N | Median time (s) | Speedup vs N=1 | Efficiency | CPU throttled? | Ghi chú |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 100,0 | 1,00× | 100,0% | Không | Baseline |
| 2 | 55,0 | 1,82× | 90,9% | Không | Chia hai khối |
| 4 | 32,0 | 3,13× | 78,1% | Không | Có IPC |
| 8 | 22,0 | 4,55× | 56,8% | Không | Gần bão hòa memory |
| 16 | 25,0 | 4,00× | 25,0% | Có | Oversubscription/throttling khả dĩ |

**Đây là dữ liệu giả định để minh họa cách báo cáo**, không phải kết quả chạy trên hệ thống cụ thể. Các cột speedup tính theo baseline 100 giây; `100/32=3,125` được hiển thị làm tròn thành 3,13×.

### 32.1. Đọc kết quả

- Từ 1 tới 8 worker, thời gian giảm mạnh dù efficiency dần thấp hơn.
- Từ 8 tới 16 worker, thời gian **tăng**, có thể do throttling, memory bandwidth, lock, scheduler hoặc overhead.
- Cột “CPU throttled?” chỉ là một dấu hiệu; cần kết hợp profiling để xác định nguyên nhân.

### 32.2. Nếu input khác kích thước

Không thể dùng bảng trên để so tốc độ nếu mỗi dòng N lại xử lý số bản ghi khác nhau, trừ khi định nghĩa lại thành **weak scaling** hoặc **throughput trên công việc chuẩn hóa**.

## 33. Đánh giá overhead bằng đường cong thực nghiệm

Giả sử đã ước lượng phần tuần tự **từ profiling độc lập** là `s=0,08`, `T1=200 s`. Với N worker, thời gian Amdahl dự đoán:

\[
T_{A}(N)=200\left(0{,}08+\frac{0{,}92}{N}\right).
\]

Định nghĩa **residual theo mô hình**:

\[
R(N)=T_{\mathrm{measured}}(N)-T_A(N).
\]

### 33.1. Residual dùng để gợi ý điều tra

| N | Amdahl lý tưởng (s) | Thực đo giả định (s) | Residual (s) |
| ---: | ---: | ---: | ---: |
| 2 | 108 | 112 | +4 |
| 4 | 62 | 70 | +8 |
| 8 | 39 | 53 | +14 |
| 16 | 27,5 | 54 | +26,5 |

Residual tăng theo N gợi ý overhead/contension tăng hoặc giả thiết `s`, chi phí chia phần hay tốc độ xử lý đơn vị không còn đúng.

### 33.2. Residual không phải đo trực tiếp “thời gian lock”

Nó có thể gồm:

- Synchronization, IPC, cache, NUMA.
- Load imbalance.
- Đo timing không đúng cùng workload.
- Thay đổi thuật toán, cấp phát, GC.
- Tốc độ CPU thay đổi theo cấu hình.

Muốn phân biệt từng nguyên nhân, phải đo **lock wait, CPU time, IPC bytes, cache misses, bandwidth, worker imbalance, queue lag** bằng profiler/metrics phù hợp.

### 33.3. Khi residual âm

Nếu `T_measured<T_A`, đây có thể do cache tốt hơn, công việc hiệu dụng ít hơn, baseline chưa warm-up hoặc nhiễu. **Không gọi residual âm là overhead vật lý âm**; hãy kiểm tra giả thiết và cách đo.

## 34. Case study: chấm bài thực hành trên nền tảng học tập

Giả sử hệ thống cần chấm **20.000 lượt nộp** trong một đợt. Pipeline:

```text
Đọc danh sách lượt nộp
     |
     v
Kiểm tra cấu hình & nạp test
     |
     v
Chấm từng lượt nộp độc lập (có thể song song)
     |
     v
Gộp kết quả, tính thống kê, lưu DB
     |
     v
Phát thông báo
```

### 34.1. Đo baseline và tách tỷ lệ

Giả sử trên một process:

| Giai đoạn | Thời gian |
| --- | ---: |
| Khởi tạo/đọc cấu hình | 10 s |
| Chấm lượt nộp | 160 s |
| Gộp/kết xuất kết quả | 20 s |
| Commit DB và hoàn tất | 10 s |
| **Tổng** | **200 s** |

Nếu chỉ pha chấm 160 giây thực sự có thể chia đều, thì:

\[
s=\frac{10+20+10}{200}=0{,}20.
\]

Speedup lý tưởng tối đa:

\[
S_{\max}=1/s=5.
\]

Với 8 worker:

\[
T_{8,\mathrm{ideal}}=40+160/8=60\ \mathrm{s},
\quad S_A(8)=200/60\approx3{,}333.
\]

### 34.2. Thêm chi phí thực tế

Giả sử lúc có 8 worker:

- 15 giây để phân phát input, nạp tài nguyên riêng và gửi kết quả.
- 8 giây chờ vì một số bài khó hơn.
- 12 giây overhead khác do kiểm tra, coordination và I/O.

Nếu các khoản này **không chồng lấp** với 60 giây ở mô hình:

\[
T_8=60+15+8+12=95\ \mathrm{s},
\quad S(8)=200/95\approx2{,}105.
\]

**Đây là số liệu giả định có điều kiện không overlap.** Nếu một số chi phí overlap với chấm bài thì phải đo/mô hình lại, không cộng cứng.

### 34.3. Chỉ tăng worker có thể làm DB nghẽn

Nếu mọi worker cập nhật DB sau **mỗi test case**, DB có thể trở thành đường găng. Một thay đổi:

1. Worker tính kết quả trên dữ liệu riêng.
2. Worker tạo bản ghi kết quả **gọn** và gửi về.
3. Bộ ghi có **bounded batch/transaction** phù hợp.
4. Lưu theo **idempotency key** để worker retry không tạo trùng.
5. Chỉ xác nhận kết quả sau điểm commit đã công bố.

Thiết kế này giảm số lần coordination với DB, nhưng batch quá lớn có thể làm tăng **memory peak hoặc thời gian giữ transaction**.

### 34.4. Đặt deadline và khả năng phục hồi

Một học viên có thể nộp chương trình **treo hoặc tốn CPU**. Worker chấm bài cần:

- Giới hạn CPU time/wall time/memory theo sandbox thích hợp.
- Cách dừng tác vụ chấm quá hạn.
- Lưu trạng thái job để có thể retry khi worker chết.
- Tránh chạy code không tin cậy không có ranh giới bảo vệ.
- Phân biệt **bài sai, timeout chấm và lỗi hạ tầng**.

Đây là điểm Amdahl kết nối **hiệu năng** với **đúng đắn, bảo mật và quản lý tài nguyên**: một phép chấm “song song nhanh” không có giá trị nếu gây mất kết quả hoặc mở lỗ hổng thực thi mã.

### 34.5. Cải thiện phần tuần tự

Nếu tối ưu pha gộp/commit từ 30 giây xuống 10 giây, còn khởi tạo 10 giây và chấm 160 giây không đổi, thời gian một đơn vị mới là:

\[
T'_1=10+160+10=180\ \mathrm{s}.
\]

Giới hạn Amdahl mới:

\[
S'_{\max}=180/(10+10)=9.
\]

**Điểm đáng chú ý:** cải thiện một thành phần tuần tự có thể **nâng trần speedup** rất mạnh so với việc thêm lõi trong thiết kế ban đầu. Nhưng phải so **thời gian tuyệt đối** khi đánh giá lợi ích; tốc độ tối đa chuẩn hóa theo baseline mới không tự là kết quả đã đạt được.

## 35. Case study: tìm điểm nghẽn trong dịch vụ web đồng thời

Một API phục vụ bài học có:

```text
Request nhận -> xác thực -> đọc DB -> tạo response
```

Giả sử tại tải cao:

| Tầng | Triệu chứng | Tăng worker có tác dụng? |
| --- | --- | --- |
| CPU app | CPU busy trên phần parse/serialize | Có thể nếu CPU quota/lõi còn và workload chia được |
| DB pool | Chờ lấy connection lâu | Thêm worker có thể làm tệ hơn |
| DB query | Index thiếu và truy vấn chậm | Tối ưu query/index thường quan trọng hơn |
| Socket | Hết FD hoặc ephemeral ports | Cần pool/lifecycle/limit phù hợp |
| Memory | Buffer request tăng theo concurrency | Giảm concurrency/streaming |
| Lock | Một mutex toàn cục chặn cache | Giảm chia sẻ/đổi thiết kế |

### 35.1. Không lấy “request/giây” làm speedup của một request

Nếu tăng worker từ 4 lên 8 làm throughput tăng 1,5 lần nhưng p99 latency tăng 3 lần, hệ thống không thể gọi đơn giản là “nhanh hơn 1,5×” cho mọi mục tiêu. Nó xử lý **nhiều request hơn mỗi giây** nhưng **các request chậm nhất tệ hơn**.

### 35.2. Thêm worker gây queueing nhiều hơn

Khi DB đã đạt throughput tối đa, tăng lượng truy vấn đang chờ chỉ làm tăng **W** trong `L=λW`, từ đó số request in-flight và memory/FD cũng tăng. Sự cố có thể biểu hiện như OOM dù nguyên nhân gốc là **độ trễ DB**.

### 35.3. Cách quyết định

1. Đo throughput và p95/p99 latency theo số worker.
2. Xem CPU thực, quota, lock wait và pool wait.
3. Đo độ dài queue và tỷ lệ request fail/retry.
4. Tìm stage nghẽn; tối ưu stage đó hoặc áp dụng backpressure.
5. Chỉ tăng worker khi còn **năng lực xử lý thật** và kết quả đo end-to-end tốt hơn.

## 36. Bài tập có lời giải

### Bài 1 — Đồng thời và song song

**Đề:** Một event loop đơn luồng phục vụ 1.000 socket bằng cách chuyển qua tác vụ khác trong lúc chờ I/O. Có bắt buộc 1.000 đoạn mã CPU thực thi cùng một thời điểm không?

**Lời giải:** Không. Hệ thống có **concurrency** vì nhiều tác vụ tiến triển xen kẽ khi chờ; chưa chắc có **parallelism** CPU. Một event loop đơn luồng có thể chỉ thực thi một callback Python tại một thời điểm.

### Bài 2 — Speedup và efficiency

**Đề:** Một công việc chạy 120 giây trên một đơn vị, 40 giây trên 6 đơn vị. Tính speedup và efficiency.

**Lời giải:**

\[
S(6)=120/40=3,\qquad E(6)=3/6=0{,}5.
\]

Speedup là 3×; efficiency 50%.

### Bài 3 — Slowdown

**Đề:** Một công việc mất 8 giây trên một lõi và 12 giây khi chạy 8 worker. Speedup bằng bao nhiêu?

**Lời giải:** `S(8)=8/12≈0,667`. Vì `S<1`, cấu hình tám worker **chậm hơn**, có thể do overhead hoặc tranh chấp; chưa đủ để xác định nguyên nhân cụ thể.

### Bài 4 — Amdahl 20% tuần tự

**Đề:** `s=0,20`, `N=8`. Tăng tốc lý tưởng?

**Lời giải:**

\[
S_A(8)=\frac{1}{0{,}2+0{,}8/8}
=\frac{1}{0{,}3}\approx3{,}333.
\]

Không phải 8× vì 20% thời gian chuẩn không được tăng tốc.

### Bài 5 — Giới hạn tăng tốc

**Đề:** Nếu `s=0,05`, số lõi tiến tới vô hạn thì speedup tối đa theo Amdahl?

**Lời giải:** `1/0,05=20×`, vì phần tuần tự vẫn còn.

### Bài 6 — Tính thời gian ở bốn lõi

**Đề:** `T1=100 s`, `s=0,10`, `N=4`, bỏ qua overhead. `T4` bằng bao nhiêu?

**Lời giải:** `T4=100(0,1+0,9/4)=32,5 s`; speedup `100/32,5≈3,077×`.

### Bài 7 — Tăng lõi không chạm trần ngay

**Đề:** `s=0,05`, `N=20`. Tại sao speedup không đạt 20×?

**Lời giải:** `S_A(20)=1/(0,05+0,95/20)≈10,256×`. Giá trị 20× là **giới hạn tiệm cận khi N tăng vô hạn**, không phải giá trị tại N=20.

### Bài 8 — Efficiency theo mô hình

**Đề:** Với `s=0,1` và `N=16`, efficiency lý tưởng?

**Lời giải:** `S_A(16)=6,4` nên `E(16)=6,4/16=0,4=40%`.

### Bài 9 — Suy ngược phần tuần tự

**Đề:** Chạy một đơn vị mất 100 giây, bốn đơn vị mất 40 giây. Dùng phép đảo Amdahl ước lượng `s`.

**Lời giải:** `S(4)=2,5`; `s=(4/2,5−1)/(4−1)=0,2`. Đó là **tỷ lệ tuần tự hiệu dụng trong mô hình**, có thể bao gồm overhead thực tế.

### Bài 10 — Một phép đo khác

**Đề:** `T1=100 s`, `T8=30 s`. Ước lượng `s_eff` theo Amdahl.

**Lời giải:** `S(8)=10/3≈3,333`; `s_eff=(8/(10/3)−1)/7=(2,4−1)/7=0,2`.

### Bài 11 — Speedup superlinear

**Đề:** Một công việc chạy 100 giây trên một lõi, 20 giây trên bốn lõi. Phép đảo Amdahl cho `s` bằng bao nhiêu và nên kết luận gì?

**Lời giải:** `S=5>4`; `s=(4/5−1)/3≈−0,0667`. Không có “phần tuần tự âm”: **mô hình lý tưởng không giải thích được phép đo**. Cần kiểm tra cache, input, thuật toán, warm-up, dữ liệu và nhiễu.

### Bài 12 — Tối ưu một thành phần

**Đề:** Phần cần tối ưu chiếm 70% thời gian; tăng tốc phần đó 2×, còn lại giữ nguyên. Speedup toàn chương trình?

**Lời giải:** `S=1/(0,3+0,7/2)=1/0,65≈1,538×`.

### Bài 13 — Nhiều pha cải thiện

**Đề:** Một chương trình có pha A chiếm 20%, pha B chiếm 80%. A nhanh hơn 5×, B nhanh hơn 2×. Bỏ overhead. Speedup?

**Lời giải:** `T_new/T1=0,2/5+0,8/2=0,04+0,4=0,44`; `S=1/0,44≈2,273×`.

### Bài 14 — Chi phí phối hợp

**Đề:** `T1=100 s`, `s=0,1`, `N=8` và overhead bổ sung không overlap là 8 giây. Tính thời gian và speedup.

**Lời giải:** `T_A=10+90/8=21,25 s`. `T8=29,25 s`; `S≈3,419×`.

### Bài 15 — Residual quan sát

**Đề:** `T1=100 s`, `s=0,1`, `N=4`, thời gian thực đo 40 giây. Residual so với Amdahl?

**Lời giải:** `T_A=32,5 s`; `R=40−32,5=+7,5 s`. Residual gợi ý thời gian chưa được mô hình hóa hoặc giả thiết sai, **không chứng minh toàn bộ 7,5 giây là chờ khóa**.

### Bài 16 — Task quá nhỏ

**Đề:** Mỗi task tính toán 10 µs nhưng cần 100 µs dispatch theo cùng mô hình. Dispatch bằng bao nhiêu lần thời gian tính toán?

**Lời giải:** `100/10=10` lần (1000%). Với task nhỏ như vậy, cần cân nhắc **gộp chunk** hoặc thay cách dispatch.

### Bài 17 — Barrier

**Đề:** Bốn worker cùng làm một giai đoạn mất lần lượt 2, 2, 2 và 14 giây, sau đó barrier. Giai đoạn hoàn tất sau ít nhất bao lâu?

**Lời giải:** Ít nhất **14 giây** nếu tất cả bắt đầu cùng lúc; ba worker đầu chờ khoảng 12 giây. **Trung bình thời gian không quyết định thời gian hoàn tất khi phải chờ tất cả.**

### Bài 18 — Work–span

**Đề:** DAG có `W=23`, `D=13` và `P=4`. Cận dưới thời gian và cận trên speedup?

**Lời giải:**

\[
T_4\ge\max(23/4,13)=13,\qquad S_4\le23/13≈1{,}769.
\]

Phụ thuộc/đường găng chặn speedup trước khi số lõi trở thành yếu tố chính.

### Bài 19 — Available parallelism

**Đề:** Một DAG có tổng work `W=120`, span `D=20`. Dù có 1.000 lõi, speedup tối đa theo work–span là gì?

**Lời giải:** `W/D=120/20=6×` trong mô hình DAG với công việc và trọng số giữ nguyên. Nhiều lõi hơn không rút ngắn đường găng D.

### Bài 20 — Pipeline throughput

**Đề:** Pipeline ba stage A, B, C lần lượt có công suất 60, 20 và 40 item/giây. Bỏ overhead, throughput bền vững tối đa?

**Lời giải:** `min(60,20,40)=20` item/giây. Tăng A từ 60 lên 120 không tăng giới hạn này nếu B vẫn 20.

### Bài 21 — Strong hay weak scaling?

**Đề:** Thử nghiệm 1 lõi xử lý 100 nghìn phần tử, 8 lõi xử lý cũng 100 nghìn phần tử. Đây là strong hay weak scaling?

**Lời giải:** **Strong scaling**, vì tổng công việc giữ nguyên khi tăng số lõi.

### Bài 22 — Weak scaling

**Đề:** Với 1, 2, 4, 8 worker, tổng dữ liệu lần lượt là 100k, 200k, 400k, 800k; thời gian gần bằng nhau. Có thể kết luận gì?

**Lời giải:** Có **weak scaling tốt** trong miền thử nghiệm, vì xử lý nhiều công việc hơn theo tỷ lệ tài nguyên mà thời gian gần ổn định. Không lấy tỷ số thời gian với input khác để gọi speedup strong scaling.

### Bài 23 — Gustafson

**Đề:** `N=16`, `s'=0,05` trong mô hình Gustafson. Tính scaled speedup.

**Lời giải:** `S_G(16)=16−0,05(15)=15,25`. Đây là scaled speedup của bài toán mở rộng, không phải lời hứa thời gian của bài toán cố định giảm 15,25 lần.

### Bài 24 — Python GIL

**Đề:** Trên CPython truyền thống có GIL, tăng từ 1 lên 8 thread cho vòng lặp Python thuần CPU-bound có chắc tăng tốc 8× không?

**Lời giải:** **Không.** GIL và overhead có thể ngăn Python bytecode CPU-bound chạy song song trên nhiều lõi theo cách kỳ vọng. Có thể dùng process, thư viện native giải phóng GIL hoặc thuật toán khác; phải đo theo phiên bản/build/runtime.

### Bài 25 — GPU

**Đề:** 80% thời gian chương trình có thể đưa lên GPU và làm phần đó nhanh vô hạn, 20% còn lại giữ nguyên. Giới hạn speedup?

**Lời giải:** `1/0,2=5×`. Trong thực tế còn overhead truyền dữ liệu/khởi chạy GPU.

### Bài 26 — False sharing

**Đề:** Hai worker sửa hai biến `counter_A`, `counter_B` riêng, không có race nhưng chương trình vẫn chậm khi dùng hai lõi. Một khả năng ở tầng cache?

**Lời giải:** **False sharing**: hai biến nằm trên cùng cache line, việc ghi gây cache coherence traffic giữa lõi. Xem bố trí dữ liệu, padding/alignment và đo cache misses/coherence nếu có công cụ.

### Bài 27 — Nested parallelism

**Đề:** Pool 8 process, mỗi process gọi thư viện ma trận tạo 8 thread tính toán. Điều gì có thể xảy ra trên máy 8 lõi?

**Lời giải:** Có thể có khoảng **64 thread tính toán** tranh 8 lõi, gây oversubscription, context switch, cache/bandwidth contention. Cần điều chỉnh số process/thread nội bộ và benchmark.

### Bài 28 — DB là điểm nghẽn

**Đề:** App server tăng worker gấp bốn nhưng DB chỉ xử lý được 100 giao dịch/giây và đã bão hòa. Throughput end-to-end có chắc tăng bốn lần?

**Lời giải:** Không. DB vẫn là **bottleneck**; queue và latency có thể tăng. Tối ưu query, giảm số round-trip, giới hạn request hoặc mở rộng DB theo kiến trúc phù hợp.

### Bài 29 — Benchmark không đợi kết quả

**Đề:** Một người chỉ đo thời gian tạo danh sách `future = [pool.submit(...)]` rồi kết luận 1 triệu tác vụ xử lý trong 10 ms. Sai ở đâu?

**Lời giải:** Họ chỉ đo **submit/scheduling**, không đợi công việc hoàn tất. Phải chờ tất cả future, xác nhận kết quả, tính cả merge và đường lỗi.

### Bài 30 — Số worker tối ưu trong mô hình có overhead

**Đề:** `T_N=10+90/N+0,4(N−1)` với N dương. Xấp xỉ N tối ưu liên tục?

**Lời giải:** `dT/dN=−90/N²+0,4`. Cho bằng 0 suy ra `N=15`. Với worker nguyên, so các N lân cận; N=15 là tối ưu trong mô hình này, **không áp cho hệ thống khác**.

### Bài 31 — Tối ưu đường găng

**Đề:** Có hai đề xuất: tăng gấp đôi số worker khi đang chờ một bước gộp độc quyền 40 giây; hoặc giảm bước gộp xuống 10 giây. Nên kiểm tra đề xuất nào trước?

**Lời giải:** Cần đo T thực tế, nhưng bước gộp độc quyền 40 giây nằm trên đường găng và là **cận dưới rõ ràng**. Giảm nó có khả năng nâng giới hạn speedup mạnh, trong khi thêm worker không xóa 40 giây ấy. Vì vậy nên ưu tiên khảo sát tối ưu gộp/giảm coordination.

### Bài 32 — Không thay tính đúng lấy speedup

**Đề:** Bỏ mutex giúp throughput gấp đôi nhưng đôi khi bộ đếm lượt nộp thiếu 1–2%. Có gọi là tối ưu thành công không?

**Lời giải:** **Không.** Kết quả sai làm benchmark không còn so sánh cùng chức năng. Cần thuật toán đúng như local aggregation, atomic/lock/transaction với phạm vi hợp lý.

### Bài 33 — Memory bandwidth

**Đề:** Thêm lõi làm throughput tăng đến 8 lõi rồi gần như đi ngang; profiler cho thấy RAM bandwidth đã bão hòa. Giải thích?

**Lời giải:** Công việc **memory-bound** và các lõi chia sẻ băng thông hữu hạn. Tăng lõi không làm băng thông RAM tăng tuyến tính. Tối ưu locality, giảm dữ liệu truyền, blocking hoặc cấu trúc dữ liệu có thể hữu ích hơn.

### Bài 34 — Tính chi phí bản tin

**Đề:** Mô hình `T_msg=α+βm` với `α=2 ms`, `β=1 µs/KiB` và `m=1000 KiB`. Thời gian một lần gửi được ước lượng?

**Lời giải:** `βm=1000 µs=1 ms`; `T_msg≈2+1=3 ms`. Đây là mô hình đơn giản bỏ qua congestion và overlap.

### Bài 35 — Throughput tăng, latency tăng

**Đề:** Tăng từ 8 lên 32 worker làm throughput 250→260 req/s nhưng p95 latency 100→900 ms. Có thể chỉ nói “phiên bản 32 worker tốt hơn”?

**Lời giải:** **Không.** Throughput chỉ tăng 4% trong khi p95 latency tăng chín lần; cần mục tiêu SLO/chi phí và kiểm tra queue, contention hoặc bottleneck. Thực hiện so sánh nhiều metric.

## 37. Những sai lầm phổ biến khi áp dụng Amdahl

| Sai lầm | Vì sao sai/thiếu? | Cách xử lý |
| --- | --- | --- |
| Có N worker thì nhanh N× | Có phần tuần tự và overhead | Tính `S_A(N)`, rồi benchmark |
| Đồng thời luôn là song song CPU | Có thể chỉ xen kẽ I/O | Phân biệt concurrency/parallelism |
| s là tỷ lệ dòng code tuần tự | Phụ thuộc thời gian thực tế | Profile trên workload chuẩn |
| s=0,1, N=10 nên speedup=10 | Phần tuần tự không mất đi | Thay vào công thức |
| Giới hạn `1/s` đạt ngay tại N=1/s | Đó là tiệm cận | Tính `S_A(N)` ở N hữu hạn |
| Amdahl đo cả chi phí lock/network | Công thức gốc bỏ overhead | Dùng mô hình mở rộng và profiling |
| Residual chính là lock wait | Nhiều yếu tố góp vào residual | Đo lock, IPC, cache, scheduler riêng |
| Nhiều task thật nhỏ càng cân bằng | Dispatch/setup có thể chi phối | Điều chỉnh chunk granularity |
| Tạo thread là miễn phí | Có stack, scheduling, metadata | Dùng pool và giới hạn concurrency |
| Thread CPU-bound Python chắc chạy đa lõi | Phụ thuộc runtime/GIL | Đo và chọn process/native khi cần |
| `async` làm tính toán CPU song song | Async thường nhường quyền khi chờ I/O | Dùng cơ chế CPU parallel phù hợp |
| Copy toàn bộ dữ liệu cho mỗi worker không tốn gì | Serialize/IPC/RAM/network rất tốn | Phân vùng và locality |
| Bỏ khóa để cải thiện speedup | Có thể phá bất biến | Giảm sharing chứ không bỏ tính đúng |
| Barrier không tốn thời gian | Worker nhanh phải đợi worker chậm | Cân bằng và giảm barrier |
| FIFO queue đảm bảo xử lý hoàn tất theo thứ tự | Nhiều worker có thời gian khác nhau | Chỉ cam kết theo cơ chế thật |
| Thêm lõi luôn tăng memory bandwidth | RAM/cache/NUMA có giới hạn | Profile bottleneck và bố trí dữ liệu |
| Một phép tính nhanh trên GPU thì app nhanh tương ứng | Transfer/host work có thể chi phối | Đo end-to-end và residency |
| Phân tán qua nhiều máy không có overhead | Network, shuffle, straggler, retry | Giảm dữ liệu truyền và đo |
| Weak scaling và strong scaling là một | Kích thước công việc khác nhau | Nêu rõ loại scaling |
| Gustafson phủ nhận Amdahl | Hai luật có giả định/câu hỏi khác | Dùng đúng phạm vi |
| Cấu hình N=32 nhanh nhất ở một input thì luôn tối ưu | Input/tải/affinity thay đổi | Benchmark miền workload đại diện |
| Chỉ cần đo thời gian submit task | Chưa hoàn thành việc | Chờ kết quả và xác minh output |
| Speedup tốt nghĩa là hệ thống đúng | Có thể bỏ qua dữ liệu hoặc race | Kiểm thử tính đúng, retry và lỗi |
| Tối ưu chỉ metric CPU là đủ | Throughput/latency/độ bền có thể khác | Đo end-to-end/SLO |

## 38. Checklist thiết kế và đánh giá song song hóa

Trước khi kết luận nên bổ sung worker, hãy kiểm:

1. **Mục tiêu:** giảm latency của một job hay tăng throughput nhiều job?
2. **Loại workload:** CPU-bound, I/O-bound, memory-bound hay hỗn hợp?
3. **Strong/weak scaling:** tổng input có giữ nguyên trong thí nghiệm không?
4. **Tính đúng:** phiên bản song song có trả đầy đủ kết quả không?
5. **Baseline:** `T1` đo theo cùng runtime, thuật toán và input chưa?
6. **Phần tuần tự:** có profiling và bản đồ phụ thuộc chưa?
7. **Đường găng:** `D` hoặc bước độc quyền nào đặt cận dưới?
8. **Chia việc:** partition có cân bằng theo chi phí thực không?
9. **Task granularity:** thời gian tính toán có lớn so với dispatch không?
10. **Spawn/setup:** có tái sử dụng thread/process pool không?
11. **IPC:** truyền bao nhiêu byte, bao nhiêu message và lần serialize?
12. **Synchronization:** có khóa nóng, barrier thường xuyên hay deadlock?
13. **Locality:** cache, false sharing, NUMA, dữ liệu có bị copy quá nhiều?
14. **Memory bandwidth:** có gần ngưỡng bão hòa chưa?
15. **CPU capacity:** số lõi/affinity/quota thực sự khả dụng là bao nhiêu?
16. **Nested parallelism:** thư viện native có tự tạo nhiều thread không?
17. **I/O:** DB, disk và network có phải bottleneck dùng chung không?
18. **Backpressure:** queue và số tác vụ chờ có giới hạn không?
19. **Failure:** worker crash/retry có làm mất/trùng kết quả không?
20. **Timing:** có đợi mọi worker, merge và cleanup trước khi dừng đồng hồ?
21. **Nhiễu đo:** warm-up, cache, GC, CPU frequency, môi trường nền?
22. **Số lần chạy:** median, phân vị và độ phân tán có đủ chưa?
23. **Speedup/Efficiency:** tính từ cùng baseline và N hiệu dụng chưa?
24. **Residual:** đã tách lỗi giả định khỏi overhead có thể đo chưa?
25. **Tối ưu giai đoạn nào:** phần có tỷ lệ thời gian lớn hoặc đường găng?
26. **Chi phí:** RAM, tài nguyên máy và độ phức tạp vận hành có tăng hợp lý?
27. **SLO:** p95/p99 latency, error rate và deadline có tốt hơn?
28. **Giải pháp đơn giản:** có thể tối ưu thuật toán hoặc cấu trúc dữ liệu trước?
29. **Khả năng mở rộng:** thử N đủ rộng để thấy điểm nghẽn/slowdown?
30. **Báo cáo:** có ghi rõ điều kiện, giới hạn và kết quả chưa được chứng minh?

### Bảng ghi nhớ ngắn

| Khái niệm | Công thức/ý nghĩa |
| --- | --- |
| Speedup | `S(N)=T1/TN` |
| Parallel efficiency | `E(N)=S(N)/N` |
| Amdahl | `S_A(N)=1/[s+(1−s)/N]` |
| Giới hạn Amdahl | `S_max=1/s` nếu `s>0` |
| Amdahl có overhead | `T_N=sT1+(1−s)T1/N+O(N)` trong mô hình đã nêu |
| Đảo Amdahl | `s=(N/S−1)/(N−1)` nếu `N>1` |
| Work–span | `T_P≥max(W/P,D)` |
| Giới hạn DAG | `S_P≤min(P,W/D)` |
| Gustafson | `S_G(N)=N−s'(N−1)` theo bài toán mở rộng |
| Tối ưu một pha | `S=1/[(1−p)+p/k]` |
| Little's Law | `L=λW` trong hệ ổn định |

## 39. Kết luận

**Song song hóa không đồng nghĩa nhân thời gian chạy với 1/N.** Khi một chương trình có phần tuần tự, định luật Amdahl cho thấy tăng tốc lý tưởng của bài toán cố định bị giới hạn bởi:

\[
\boxed{S_A(N)=\frac{1}{s+\frac{1-s}{N}}},
\qquad
\lim_{N\to\infty}S_A(N)=\frac{1}{s}\quad(s>0).
\]

Tuy nhiên, **đường găng, chi phí tạo tác vụ, giao tiếp, khóa/barrier, mất cân bằng, cache, NUMA, băng thông bộ nhớ và I/O** có thể làm tốc độ thực thấp hơn mô hình, thậm chí chạy chậm đi khi tăng worker. Một số cải tiến về cache hoặc thuật toán có thể tạo quan sát vượt mô hình Amdahl đơn giản; khi đó phải xem lại **giả thiết và cách đo**, không suy ra “phần tuần tự âm”.

Quy trình hiệu quả là **xác định mục tiêu và công việc cố định, đo baseline, tìm phần tuần tự/đường găng, chia dữ liệu hợp lý, giảm số điểm phối hợp, dùng worker vừa đủ, bảo toàn tính đúng và đo end-to-end**. Với workload lớn có thể mở rộng theo số máy, phân biệt strong scaling/Amdahl với weak scaling/Gustafson; với dịch vụ trực tuyến, phải đặt throughput cạnh **latency, error rate và giới hạn tài nguyên**.

Trong nền tảng học tập, từ bài toán chấm hàng nghìn lượt nộp đến API truy cập cơ sở dữ liệu, tư duy Amdahl giúp trả lời câu hỏi quan trọng hơn “thêm bao nhiêu worker?”: **phần công việc nào đang thật sự quyết định thời gian hoàn thành, và thiết kế nào giảm được phần đó mà không đánh đổi tính đúng, độ tin cậy hoặc tài nguyên một cách vô ích?**
