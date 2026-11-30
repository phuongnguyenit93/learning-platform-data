# Phần tuần tự, chi phí phối hợp và định luật Amdahl

Thêm lõi CPU hoặc luồng thực thi không tự động làm chương trình nhanh lên theo cùng tỷ lệ. Một phần công việc có thể phải thực hiện tuần tự; phần còn lại chỉ chạy song song hiệu quả khi chi phí chia việc, truyền dữ liệu, đồng bộ và chờ đợi đủ nhỏ. Định luật Amdahl mô tả giới hạn tăng tốc của một chương trình khi kích thước bài toán được giữ cố định và số bộ xử lý tăng lên.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, chủ đề này kết nối cấu trúc CPU đa lõi, tiến trình/luồng, bộ nhớ, đồng bộ và hiệu năng. Người học sẽ dùng tỷ lệ tuần tự để ước lượng giới hạn lý thuyết, sau đó mở rộng mô hình để hiểu vì sao kết quả đo thực tế thường thấp hơn: công việc phải được chia, dữ liệu phải di chuyển, các luồng phải phối hợp và tài nguyên dùng chung có thể trở thành nút thắt.

## 1. Tuần tự và song song trong một chương trình

Một chương trình thường gồm nhiều thao tác có quan hệ phụ thuộc. Có thao tác chỉ bắt đầu được sau khi thao tác khác hoàn tất; cũng có thao tác độc lập có thể chạy đồng thời trên nhiều lõi.

Ví dụ, khi xử lý một tập dữ liệu:

1. Đọc cấu hình và phân bổ vùng dữ liệu có thể cần thực hiện một lần.
2. Từng phần tử có thể được xử lý độc lập trên nhiều luồng.
3. Kết quả từng luồng có thể cần được kết hợp thành một kết quả chung.
4. Ghi kết quả cuối cùng có thể phải chờ các phần xử lý hoàn tất.

Phần đọc cấu hình, khởi tạo, kết hợp kết quả hoặc ghi dữ liệu có thể tạo thành đoạn tuần tự. Vòng lặp xử lý từng phần tử là ứng viên song song nếu các lần lặp không phụ thuộc lẫn nhau hoặc phụ thuộc được xử lý đúng.

```mermaid
flowchart TD
    A["Khởi tạo và đọc dữ liệu"] --> B["Chia dữ liệu thành các phần"]
    B --> C1["Luồng 1: xử lý phần A"]
    B --> C2["Luồng 2: xử lý phần B"]
    B --> C3["Luồng 3: xử lý phần C"]
    C1 --> D["Đồng bộ và kết hợp kết quả"]
    C2 --> D
    C3 --> D
    D --> E["Ghi kết quả và kết thúc"]
```

Phần xử lý độc lập có thể chạy đồng thời. Các mũi tên thể hiện quan hệ phụ thuộc: bước kết hợp phải đợi những phần cần thiết hoàn tất. Nếu một luồng xử lý lâu hơn hẳn các luồng khác, các luồng nhanh có thể phải chờ tại bước đồng bộ.

### Phân biệt concurrency và parallelism

- **Concurrency (đồng thời):** hệ thống quản lý nhiều tác vụ có tiến triển trong cùng khoảng thời gian; chúng có thể luân phiên trên một lõi CPU.
- **Parallelism (song song):** nhiều thao tác thực sự được thực thi cùng thời điểm trên các đơn vị xử lý khác nhau.

Một chương trình nhiều luồng có concurrency, nhưng chỉ đạt parallelism phần cứng khi có tài nguyên thực thi đồng thời. Trên một lõi, scheduler có thể luân phiên các luồng; việc đó không đồng nghĩa các lệnh của chúng chạy đồng thời.

## 2. Tỷ lệ tuần tự và tỷ lệ có thể song song

Giả sử chạy chương trình trên một bộ xử lý mất \(T_1\) giây. Ta chia thời gian này thành hai phần:

- \(f\): tỷ lệ thời gian thuộc phần tuần tự, không thể chia nhỏ để chạy đồng thời theo mô hình đang xét.
- \(1-f\): tỷ lệ thời gian thuộc phần có thể song song hóa.

Với \(0 \leq f \leq 1\), thời gian trên một bộ xử lý được chuẩn hóa thành:

\[
T_1 = fT_1 + (1-f)T_1
\]

Nếu dùng \(N\) đơn vị xử lý hữu hiệu giống nhau (thường được hiểu là các lõi CPU) và chia đều hoàn hảo phần song song, thời gian lý tưởng của phần này giảm còn \((1-f)T_1/N\). Phần tuần tự vẫn mất \(fT_1\). Do đó:

\[
T_N = fT_1 + \frac{(1-f)T_1}{N}
\]

Tốc độ tăng (speedup) được định nghĩa là thời gian chạy tuần tự chia cho thời gian chạy song song:

\[
S(N) = \frac{T_1}{T_N}
     = \frac{1}{f + \frac{1-f}{N}}
\]

Đây là **định luật Amdahl** trong mô hình lý tưởng. Nó giả định khối lượng công việc cố định, phần tuần tự không giảm, phần song song được chia đều và không phát sinh chi phí phối hợp hay tranh chấp tài nguyên.

## 3. Tính tốc độ tăng theo định luật Amdahl

Giả sử 80% thời gian chạy ban đầu thuộc phần có thể song song, còn 20% là tuần tự. Khi đó \(f=0.2\).

Với 4 bộ xử lý:

\[
S(4)=\frac{1}{0.2+\frac{0.8}{4}}
    =\frac{1}{0.4}=2.5
\]

Chương trình nhanh hơn 2,5 lần trong mô hình lý tưởng. Nó không nhanh hơn 4 lần vì phần tuần tự vẫn chiếm 20% thời gian ban đầu.

Với 8 bộ xử lý:

\[
S(8)=\frac{1}{0.2+\frac{0.8}{8}}
    =\frac{1}{0.3}\approx 3.33
\]

Tăng số bộ xử lý từ 4 lên 8 chỉ cải thiện speedup từ 2,5 lên khoảng 3,33. Lợi ích giảm dần vì phần tuần tự ngày càng chiếm tỷ trọng lớn trong thời gian chạy còn lại.

| Tỷ lệ tuần tự \(f\) | 1 bộ xử lý | 2 bộ xử lý | 4 bộ xử lý | 8 bộ xử lý | 16 bộ xử lý |
|---:|---:|---:|---:|---:|---:|
| 0% | 1.00× | 2.00× | 4.00× | 8.00× | 16.00× |
| 5% | 1.00× | 1.90× | 3.48× | 5.93× | 9.14× |
| 10% | 1.00× | 1.82× | 3.08× | 4.71× | 6.40× |
| 20% | 1.00× | 1.67× | 2.50× | 3.33× | 4.00× |
| 40% | 1.00× | 1.43× | 1.82× | 2.11× | 2.29× |

Bảng cho thấy tỷ lệ tuần tự có ảnh hưởng rất lớn. Với \(f=0.2\), ngay cả khi số bộ xử lý tiến tới vô hạn, speedup vẫn không vượt quá 5 lần. Nếu phần tuần tự tăng lên 40%, giới hạn chỉ còn 2,5 lần.

## 4. Giới hạn tăng tốc khi số bộ xử lý tiến tới vô hạn

Xét giới hạn khi \(N \rightarrow \infty\):

\[
S_{\max}=\lim_{N\to\infty}S(N)=\frac{1}{f}
\]

Đây là giới hạn trên của mô hình Amdahl. Nếu 10% công việc là tuần tự, speedup tối đa là 10 lần; nếu 2% là tuần tự, giới hạn là 50 lần.

Kết quả này có một hệ quả thực tế: tối ưu phần tuần tự có thể đem lại lợi ích lớn hơn việc thêm lõi. Chẳng hạn, nếu phần tuần tự chiếm 30% tổng thời gian, phần song song có thể được làm nhanh tùy ý nhưng chương trình vẫn không thể vượt quá \(1/0.3 \approx 3.33\) lần. Giảm phần tuần tự từ 30% xuống 10% nâng giới hạn lý thuyết từ khoảng 3,33 lên 10 lần.

Không nên hiểu \(f\) chỉ là đoạn mã viết trước vòng lặp song song. Nó là tỷ lệ thời gian không thể được rút ngắn bằng cách tăng số bộ xử lý trong mô hình. Một thao tác có vẻ độc lập trong mã vẫn có thể trở thành tuần tự do phụ thuộc dữ liệu, khóa độc quyền, hàng đợi dùng chung hoặc giới hạn phần cứng.

## 5. Hiệu suất sử dụng bộ xử lý

Speedup cho biết chương trình nhanh hơn bao nhiêu lần. **Parallel efficiency** là đại lượng chuẩn hóa speedup theo số \(N\) bộ xử lý được dùng:

\[
E(N)=\frac{S(N)}{N}
\]

Nếu 8 bộ xử lý đem lại speedup 3,33 lần:

\[
E(8)=\frac{3.33}{8}\approx 0.416
\]

Hiệu suất song song khoảng 41,6%. Nói cách khác, mức tăng tốc đạt được chỉ bằng khoảng 41,6% mức lý tưởng 8 lần. Phần còn lại phản ánh giới hạn tuần tự trong mô hình Amdahl; trong hệ thống thực, nó còn có thể phản ánh chi phí phối hợp và tài nguyên bị tranh chấp.

Khi \(N\) tăng, speedup có thể tiếp tục tăng nhưng efficiency thường giảm. Vì vậy, một chương trình có speedup 6 lần trên 16 luồng chưa chắc sử dụng tài nguyên tốt hơn chương trình đạt speedup 3,5 lần trên 4 luồng. Cần xem đồng thời thời gian chạy, speedup, efficiency và chi phí tài nguyên.

## 6. Chi phí phối hợp làm giảm lợi ích song song

Mô hình Amdahl cơ bản giả định việc tạo luồng, chia dữ liệu, trao đổi kết quả và đồng bộ đều miễn phí. Trong thực tế, các thao tác này tiêu tốn thời gian CPU hoặc làm luồng phải chờ.

Những nhóm chi phí thường gặp:

### Tạo, lập lịch và kết thúc luồng

Tạo worker, cấp phát stack, đăng ký công việc, chuyển ngữ cảnh và thu hồi tài nguyên đều có chi phí. Nếu mỗi tác vụ rất nhỏ, thời gian quản lý có thể lớn hơn thời gian xử lý hữu ích. Một thread pool thường giảm chi phí tạo/hủy luồng lặp lại, nhưng bản thân pool cũng cần hàng đợi, cơ chế đánh thức và đồng bộ.

### Chia việc và mất cân bằng tải

Nếu các phần dữ liệu không có cùng độ phức tạp, một số luồng hoàn thành sớm rồi chờ luồng chậm nhất. Thời gian kết thúc phụ thuộc vào luồng có đường chạy lâu nhất và các điểm đồng bộ. Chia dữ liệu quá thô có thể gây mất cân bằng; chia quá mịn lại làm tăng chi phí lập lịch và quản lý tác vụ.

### Giao tiếp và di chuyển dữ liệu

Luồng có thể cần truyền dữ liệu qua bộ nhớ dùng chung, message queue hoặc mạng. Sao chép dữ liệu, tuần tự hóa, cache miss, truy cập NUMA từ xa và trao đổi thông điệp đều làm tăng thời gian. Trong hệ phân tán, độ trễ mạng thường lớn hơn nhiều so với thao tác bộ nhớ trong cùng máy.

### Đồng bộ và chờ đợi

Mutex, semaphore, condition variable, barrier và atomic operation giúp bảo vệ trạng thái dùng chung hoặc điều phối thứ tự. Nhưng khóa có thể khiến nhiều luồng xếp hàng; barrier khiến tất cả phải đợi luồng chậm nhất; thao tác atomic cạnh tranh trên cùng cache line có thể làm các lõi liên tục chuyển quyền sở hữu cache line.

### Tranh chấp tài nguyên dùng chung

Nhiều luồng có thể tranh chấp băng thông bộ nhớ, cache, bus, bộ điều khiển lưu trữ hoặc một thiết bị I/O. Khi băng thông bộ nhớ đã bão hòa, thêm lõi không làm dữ liệu được đọc nhanh hơn. Nếu nhiều luồng cập nhật các biến độc lập nhưng nằm cùng cache line, false sharing cũng có thể làm giảm hiệu năng.

## 7. Mô hình Amdahl có thêm chi phí phối hợp

Để mô tả thực tế hơn, thêm \(T_{overhead}(N)\) là thời gian phụ trội khi chạy trên \(N\) bộ xử lý:

\[
T_N = T_1\left(f+\frac{1-f}{N}\right)+T_{overhead}(N)
\]

Chuẩn hóa chi phí phụ trội theo thời gian chạy tuần tự:

\[
o(N)=\frac{T_{overhead}(N)}{T_1}
\]

Khi đó:

\[
S(N)=\frac{1}{f+\frac{1-f}{N}+o(N)}
\]

Nếu phần tuần tự là 20%, phần song song là 80%, chạy trên 8 lõi và chi phí phối hợp tương đương 10% thời gian chạy tuần tự ban đầu, ta có:

\[
S(8)=\frac{1}{0.2+0.8/8+0.1}
    =\frac{1}{0.4}=2.5
\]

Mô hình lý tưởng dự đoán khoảng 3,33 lần; khi thêm chi phí phụ trội, kết quả giảm còn 2,5 lần. Đây là mô hình mở rộng để suy luận, không phải công thức đầy đủ cho mọi hệ thống. Chi phí thực tế có thể chồng lấp với công việc hữu ích, thay đổi theo dữ liệu và số luồng, hoặc làm thay đổi cả phần được xem là tuần tự.

```mermaid
flowchart TD
    A["Thời gian chạy song song"] --> B["Công việc tuần tự"]
    A --> C["Công việc song song hữu ích"]
    A --> D["Chi phí phối hợp"]
    A --> E["Thời gian chờ và tranh chấp"]
    C --> F["Speedup thực tế"]
    B --> F
    D --> F
    E --> F
```

Trong phép đo thực tế, một phần chi phí có thể nằm ngay trong thời gian chờ của luồng hoặc trong số chu kỳ CPU đã dùng. Không nên cộng trùng một khoản overhead đã được tính trong phần tuần tự hay thời gian thực thi song song.

## 8. Ví dụ về barrier và khóa dùng chung

Giả sử bốn luồng xử lý bốn phần dữ liệu rồi phải chờ tại một barrier trước khi kết hợp kết quả. Nếu thời gian xử lý của từng luồng lần lượt là 2, 2, 3 và 7 ms, thời điểm barrier được giải phóng bị quyết định bởi luồng mất 7 ms (chưa kể chi phí barrier). Ba luồng còn lại có thể chờ tổng cộng một khoảng thời gian đáng kể.

Tương tự, nếu mọi luồng đều cập nhật một bộ đếm dùng chung dưới cùng mutex:

```c
pthread_mutex_lock(&lock);
total += partial;
pthread_mutex_unlock(&lock);
```

đoạn cập nhật được tuần tự hóa. Khi số luồng tăng, chúng có thể dành nhiều thời gian chờ khóa hơn thời gian cộng số. Nếu phép cộng có thể thay bằng reduction cục bộ, mỗi luồng tích lũy vào biến riêng rồi kết hợp một lần, thời gian giữ khóa và số lần tranh chấp có thể giảm đáng kể.

Mẫu thiết kế reduction:

```text
for each worker i in parallel:
    local_sum[i] = sum(partition[i])

total = 0
for each worker i:
    total += local_sum[i]
```

Vòng tính tổng cục bộ chạy song song; bước kết hợp cuối có thể tuần tự nhưng chỉ xử lý một số nhỏ kết quả, thay vì khóa trên mỗi phần tử. Với lượng dữ liệu đủ lớn, việc giảm tần suất đồng bộ thường quan trọng hơn việc tăng số luồng.

## 9. Ví dụ tính toán: xử lý một mảng số

Giả sử một chương trình tính tổng \(M\) số nguyên. Một phiên bản tuần tự dùng một vòng lặp:

```c
long long sum = 0;
for (size_t i = 0; i < count; ++i) {
    sum += values[i];
}
```

Một phiên bản song song chia mảng thành các đoạn. Mỗi luồng tính tổng cục bộ, sau đó chương trình kết hợp các tổng:

```c
// Pseudocode: mỗi worker nhận một đoạn [begin, end)
void worker(size_t begin, size_t end, long long *partial) {
    long long local = 0;
    for (size_t i = begin; i < end; ++i) {
        local += values[i];
    }
    *partial = local;
}

// Main thread tạo worker, join tất cả, rồi cộng partial[]
```

Nếu mảng đủ lớn, chi phí tạo và join luồng được phân bổ trên nhiều phép cộng. Nếu mảng rất nhỏ, chi phí quản lý luồng và kết hợp có thể lớn hơn thời gian của vòng lặp tuần tự. Nếu mảng lớn đến mức băng thông RAM bão hòa, thêm luồng có thể không tăng thông lượng.

Giả sử đo trên một lõi cho thấy 90% thời gian có thể song song và 10% dành cho khởi tạo/kết hợp không thể rút ngắn trong thiết kế hiện tại. Với 8 lõi, Amdahl dự đoán:

\[
S(8)=\frac{1}{0.1+0.9/8}\approx 4.71
\]

Nếu đo thực tế chỉ đạt 3,2 lần, chênh lệch có thể đến từ overhead, mất cân bằng tải, giới hạn băng thông bộ nhớ, tần số CPU thay đổi hoặc các yếu tố hệ thống khác. Chỉ một con số speedup không đủ để xác định nguyên nhân; cần đo thêm thời gian CPU, mức sử dụng lõi, cache miss, băng thông và thời gian chờ khóa.

## 10. Đo lường speedup đúng cách

Một phép đo có ý nghĩa phải so sánh cùng một bài toán và cùng điều kiện môi trường.

Quy trình cơ bản:

1. Chọn bộ dữ liệu và kết quả cần tính; xác nhận phiên bản tuần tự và song song cho cùng kết quả.
2. Đo thời gian chạy của phiên bản tuần tự tham chiếu \(T_1\). Dùng cùng dữ liệu, compiler, cờ tối ưu hóa và quy tắc đo với phiên bản song song; ghi rõ phần khởi tạo hoặc đọc dữ liệu có được tính vào thời gian hay không.
3. Đo thời gian chạy song song \(T_N\) với nhiều giá trị \(N\), chẳng hạn 1, 2, 4, 8 và 16 luồng.
4. Chạy lặp lại nhiều lần, dùng median hoặc thống kê phù hợp để giảm ảnh hưởng của nhiễu.
5. Tính \(S(N)=T_1/T_N\) và \(E(N)=S(N)/N\).
6. Ghi nhận phần cứng, số lõi vật lý, số luồng phần cứng, cấu hình affinity, compiler, cờ tối ưu hóa, kích thước dữ liệu và tải nền.

Ví dụ bảng ghi kết quả:

| Số luồng \(N\) | Thời gian \(T_N\) (ms) | Speedup \(S(N)\) | Efficiency \(E(N)\) |
|---:|---:|---:|---:|
| 1 | 1000 | 1.00× | 100% |
| 2 | 560 | 1.79× | 89.3% |
| 4 | 330 | 3.03× | 75.8% |
| 8 | 290 | 3.45× | 43.1% |
| 16 | 300 | 3.33× | 20.8% |

Đây là số liệu minh họa. Nó cho thấy hiệu năng tốt lên đến 8 luồng, sau đó 16 luồng còn chậm hơn. Có thể hệ thống đã bão hòa băng thông, tăng tranh chấp hoặc chịu chi phí lập lịch lớn hơn lợi ích từ phần song song bổ sung.

Trên Linux, `time` có thể dùng để đo thời gian tổng quát:

```bash
/usr/bin/time -v ./program --threads 4 --input data.bin
```

Kết quả gồm elapsed time, user CPU time, system CPU time và một số chỉ số tài nguyên. `perf stat` có thể cung cấp thêm số liệu phần cứng nếu kernel và quyền hệ thống cho phép:

```bash
perf stat -e cycles,instructions,cache-misses,context-switches ./program --threads 4
```

Đo benchmark cần tránh các sai lệch như chạy đồng thời nhiều benchmark nặng, dữ liệu đã nằm trong cache ở lần chạy sau, CPU thermal throttling, tần số turbo thay đổi hoặc compiler tối ưu hóa bỏ phần tính toán không ảnh hưởng kết quả quan sát. Hãy xác nhận kết quả đầu ra và thiết kế phép đo đủ dài để overhead của bộ đo không chi phối.

## 11. Strong scaling và weak scaling

Định luật Amdahl mô tả **strong scaling**: giữ nguyên kích thước bài toán, tăng số bộ xử lý và xem thời gian chạy giảm bao nhiêu. Đây là câu hỏi phù hợp khi một công việc cố định cần hoàn thành nhanh hơn.

**Weak scaling** giữ gần như cố định lượng công việc trên mỗi bộ xử lý; tổng kích thước bài toán tăng theo số bộ xử lý. Ví dụ, mỗi lõi xử lý một triệu phần tử; khi tăng từ 4 lên 8 lõi, dữ liệu tăng từ 4 lên 8 triệu phần tử. Mục tiêu là giữ thời gian chạy gần ổn định khi hệ thống mở rộng.

Hai cách đo trả lời hai câu hỏi khác nhau:

| Cách mở rộng | Kích thước bài toán | Mục tiêu |
|---|---|---|
| Strong scaling | Cố định | Giảm thời gian hoàn thành một bài toán |
| Weak scaling | Tăng theo số bộ xử lý | Giữ thời gian khi khối lượng tổng thể tăng |

Vì weak scaling cho phép tăng khối lượng công việc cùng tài nguyên, kết quả có thể được diễn giải bằng định luật Gustafson trong một số mô hình. Điều đó không phủ nhận giới hạn Amdahl; nó trả lời một giả định khác về kích thước bài toán. Khi đánh giá một hệ thống, cần nói rõ đang đo strong scaling hay weak scaling.

## 12. Khi nào thêm lõi không giúp ích?

Thêm lõi hoặc luồng có thể đem lại rất ít lợi ích, thậm chí làm chương trình chậm hơn, trong những tình huống sau:

- Phần tuần tự lớn: bước khởi tạo, phụ thuộc dữ liệu hoặc bước tổng hợp cuối chiếm tỷ trọng đáng kể.
- Công việc quá nhỏ: chi phí tạo luồng, phân phối tác vụ và đồng bộ lớn hơn công việc hữu ích.
- Mất cân bằng tải: một số worker có nhiều việc hơn và quyết định thời điểm kết thúc.
- Tranh chấp khóa: nhiều luồng phải chờ cùng một mutex hoặc cập nhật cùng trạng thái dùng chung.
- Bão hòa bộ nhớ hoặc I/O: các lõi không thể lấy dữ liệu nhanh hơn giới hạn của RAM, thiết bị hoặc mạng.
- False sharing và cache coherence: dữ liệu độc lập nằm cùng cache line khiến các lõi trao đổi quyền sở hữu cache line liên tục.
- Vượt quá số lõi vật lý: SMT/hyper-threading có thể tăng mức sử dụng tài nguyên thực thi, nhưng hai luồng trên cùng lõi vẫn chia sẻ nhiều tài nguyên.
- Chi phí NUMA: luồng truy cập bộ nhớ ở node khác có độ trễ và băng thông khác với bộ nhớ cục bộ.

Do đó, tối ưu song song thường cần xem xét cả thuật toán, bố trí dữ liệu, kích thước tác vụ và cách đồng bộ. Chỉ tăng số worker mà không đo nút thắt sẽ dễ làm phức tạp hệ thống nhưng không cải thiện thời gian hoàn thành.

## 13. Chiến lược giảm phần tuần tự và overhead

Một số hướng cải thiện thường hiệu quả:

1. **Giảm công việc bắt buộc tuần tự:** thay thuật toán tuần tự bằng thuật toán có thể chia nhỏ, nếu vẫn bảo toàn kết quả và yêu cầu chính xác.
2. **Dùng reduction hoặc tổng hợp cục bộ:** mỗi worker xử lý trạng thái riêng, chỉ kết hợp kết quả sau khi hoàn thành.
3. **Giảm số lần đồng bộ:** gom nhiều thao tác thành một batch, tránh khóa trên mỗi phần tử.
4. **Chọn kích thước chunk phù hợp:** chunk quá nhỏ tăng scheduling overhead; chunk quá lớn có thể mất cân bằng tải.
5. **Tái sử dụng worker:** thread pool hoặc task scheduler giảm chi phí tạo và hủy luồng.
6. **Đặt dữ liệu gần nơi xử lý:** cải thiện locality của cache và NUMA, giảm di chuyển dữ liệu.
7. **Tránh chia sẻ không cần thiết:** dùng dữ liệu immutable, ownership rõ ràng hoặc partition theo vùng để giảm contention.
8. **Đo trước và sau:** kiểm tra speedup, efficiency, throughput và độ trễ; không dựa vào số lõi trên cấu hình máy.

Không phải lúc nào loại bỏ đồng bộ cũng đúng. Nếu bỏ khóa khiến chương trình có data race hoặc kết quả sai, tốc độ nhanh hơn không có giá trị. Mục tiêu là giảm đồng bộ không cần thiết trong khi vẫn duy trì tính đúng đắn.

## 14. Checklist phân tích một bài toán song song

Trước khi quyết định tăng số luồng, hãy trả lời:

- [ ] Khối lượng công việc nào thực sự độc lập?
- [ ] Những bước nào nằm trên đường phụ thuộc bắt buộc và tạo thành phần tuần tự?
- [ ] Tỷ lệ tuần tự \(f\) được ước lượng từ phép đo nào?
- [ ] Speedup tối đa \(1/f\) là bao nhiêu trong mô hình Amdahl?
- [ ] Có chi phí tạo worker, lập lịch, truyền dữ liệu hoặc đồng bộ nào đáng kể?
- [ ] Có luồng nào xử lý lâu hơn và khiến các luồng khác chờ không?
- [ ] Tài nguyên dùng chung nào có thể bị bão hòa: khóa, cache, RAM, I/O hay mạng?
- [ ] Đang đánh giá strong scaling hay weak scaling?
- [ ] Kết quả đo có lặp lại được và cùng điều kiện với bản tuần tự không?
- [ ] Việc giảm overhead có giữ nguyên tính đúng đắn và thứ tự cần thiết không?

## 15. Kết nối với CPU, bộ nhớ và hệ phân tán

Định luật Amdahl bắt đầu từ thời gian chạy, nhưng giới hạn thực tế bắt nguồn từ nhiều tầng của hệ thống. CPU có nhiều lõi và nhiều luồng phần cứng; scheduler phân phối luồng phần mềm lên các lõi; cache coherence giữ dữ liệu nhất quán giữa cache; bộ nhớ và I/O cung cấp dữ liệu cho các worker; cơ chế đồng bộ bảo vệ trạng thái dùng chung.

Trên một máy đa lõi, chi phí phối hợp có thể xuất hiện dưới dạng tranh chấp cache line, khóa, băng thông bộ nhớ và NUMA. Trong hệ phân tán, các worker còn phải trao đổi thông điệp qua mạng, xử lý độ trễ, mất gói, lỗi nút và phối hợp kết quả qua nhiều máy. Khi số worker tăng, những chi phí này có thể tăng nhanh hơn phần công việc hữu ích được chia nhỏ.

Vì vậy, đánh giá hiệu năng song song cần kết hợp mô hình và đo lường. Amdahl cho biết phần tuần tự giới hạn tốc độ tăng đến đâu; mô hình overhead giúp giải thích chi phí phối hợp; benchmark và bộ đếm hiệu năng giúp xác định nút thắt trên hệ thống cụ thể. Câu hỏi quan trọng không chỉ là có bao nhiêu lõi, mà là bao nhiêu công việc hữu ích có thể chạy đồng thời và phải trả bao nhiêu chi phí để phối hợp chúng.
