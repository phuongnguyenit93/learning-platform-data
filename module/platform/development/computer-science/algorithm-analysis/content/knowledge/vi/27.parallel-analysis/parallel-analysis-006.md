# Tăng tốc, hiệu suất và chi phí phụ do song song hóa

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Định nghĩa speedup, efficiency và overhead của thuật toán song song.
- Phân biệt tăng tốc lý tưởng, tăng tốc thực tế và tăng tốc siêu tuyến tính.
- Dùng định luật Amdahl để đánh giá giới hạn khi kích thước bài toán cố định.
- Dùng định luật Gustafson để phân tích bài toán mở rộng theo số bộ xử lý.
- Phân tích work, span và đường găng để ước lượng mức song song tối đa.
- Giải thích cost-optimality và lý do không nên cấp phát quá nhiều bộ xử lý.
- Nhận diện chi phí tạo tác vụ, lập lịch, đồng bộ, giao tiếp và di chuyển dữ liệu.
- Chọn độ hạt tác vụ và chiến lược cân bằng tải phù hợp.
- Phân tích băng thông bộ nhớ, cache coherence, false sharing và NUMA.
- Đánh giá strong scaling và weak scaling bằng thí nghiệm có kiểm soát.

## 1. Vì sao số bộ xử lý không quyết định trực tiếp thời gian chạy?

Song song hóa chia công việc thành nhiều phần để nhiều lõi CPU, bộ xử lý hoặc máy tính có thể thực hiện đồng thời. Nếu các phần độc lập và chi phí phối hợp nhỏ, thời gian chạy có thể giảm đáng kể.

Tuy nhiên, chương trình song song còn phải trả chi phí:

- Chia bài toán thành tác vụ.
- Tạo, đưa vào hàng đợi và lập lịch tác vụ.
- Trao đổi dữ liệu giữa các lõi hoặc máy.
- Đồng bộ để bảo đảm thứ tự và tính nhất quán.
- Chờ các tác vụ chậm hơn.
- Tranh chấp CPU, cache, RAM, mạng và thiết bị I/O.

Một chương trình có thể chạy trên 16 lõi nhưng không nhanh hơn chương trình một lõi nếu phần lớn thời gian bị dùng cho đồng bộ hoặc chờ dữ liệu.

Vì vậy, phân tích song song cần xem cả lượng công việc hữu ích lẫn chi phí để tổ chức việc thực hiện công việc đó.

## 2. Thời gian tuần tự và thời gian song song

Gọi:

- \(T_1\): thời gian chạy trên một bộ xử lý cho cùng bài toán.
- \(T_p\): thời gian chạy trên \(p\) bộ xử lý.
- \(p\): số bộ xử lý hoặc đơn vị thực thi song song.

Khi so sánh, cần dùng cùng đầu vào, cùng yêu cầu đầu ra và cùng điều kiện đo. Nếu thuật toán tuần tự và thuật toán song song khác nhau về chiến lược, phải nêu rõ điều đó.

Thời gian lý tưởng khi công việc được chia đều, không có phụ thuộc và không có chi phí phụ là:

\[
T_p=\frac{T_1}{p}.
\]

Đây là mốc tham chiếu. Trong chương trình thực tế, thời gian thường lớn hơn do phần tuần tự, mất cân bằng tải, giao tiếp và đồng bộ.

## 3. Speedup

Speedup đo mức giảm thời gian chạy:

\[
\boxed{S_p=\frac{T_1}{T_p}.}
\]

Ví dụ, nếu thuật toán tuần tự chạy trong 80 giây và phiên bản dùng 8 lõi chạy trong 15 giây:

\[
S_8=\frac{80}{15}\approx5.33.
\]

Chương trình nhanh hơn khoảng 5,33 lần so với mốc tuần tự.

Speedup lý tưởng tuyến tính là:

\[
S_p=p.
\]

Nếu dùng 8 lõi và đạt speedup 8, thời gian đã giảm đúng theo tỷ lệ số lõi. Đây là trường hợp lý tưởng, không phải kết quả mặc định.

## 4. Hiệu suất song song

Hiệu suất (parallel efficiency) cho biết mức sử dụng hiệu quả các bộ xử lý:

\[
\boxed{E_p=\frac{S_p}{p}=\frac{T_1}{pT_p}.}
\]

Nếu \(S_8=5.33\), hiệu suất là:

\[
E_8=\frac{5.33}{8}\approx0.666.
\]

Tức hiệu suất xấp xỉ 66,6% so với mốc tăng tốc tuyến tính.

Có thể diễn giải:

- \(E_p\) gần 1: các bộ xử lý được sử dụng hiệu quả.
- \(E_p\) thấp: một phần đáng kể tài nguyên bị chờ hoặc dùng cho chi phí phụ.
- \(E_p\) giảm khi \(p\) tăng: bài toán có thể đã chạm giới hạn tuần tự, giao tiếp hoặc băng thông.

Trong mô hình lý tưởng cùng một thuật toán và cùng đầu vào, \(E_p\leq1\). Khi đo thực tế, speedup siêu tuyến tính có thể khiến giá trị tính được lớn hơn 1 do hiệu ứng cache, bộ nhớ hoặc thay đổi thuật toán; cần giải thích nguyên nhân trước khi kết luận.

## 5. Ví dụ tính speedup và efficiency

Giả sử một tác vụ chạy tuần tự mất 120 giây. Khi dùng các số lõi khác nhau, đo được:

| Số lõi \(p\) | Thời gian \(T_p\) | Speedup \(S_p\) | Efficiency \(E_p\) |
|---:|---:|---:|---:|
| 1 | 120 s | 1.00 | 100% |
| 2 | 66 s | 1.82 | 91% |
| 4 | 38 s | 3.16 | 79% |
| 8 | 25 s | 4.80 | 60% |
| 16 | 21 s | 5.71 | 36% |

Thời gian vẫn giảm khi tăng số lõi, nhưng lợi ích biên ngày càng nhỏ. Từ 8 lên 16 lõi, thời gian chỉ giảm từ 25 xuống 21 giây.

Điều này gợi ý chương trình đã gặp một hoặc nhiều giới hạn: phần tuần tự, băng thông bộ nhớ, tranh chấp tài nguyên hoặc chi phí đồng bộ.

## 6. Định luật Amdahl

Định luật Amdahl phân tích giới hạn speedup khi kích thước bài toán cố định.

Giả sử:

- \(f\) là tỷ lệ thời gian tuần tự không thể song song hóa.
- \(1-f\) là tỷ lệ công việc có thể chia đều cho \(p\) bộ xử lý.

Chuẩn hóa thời gian tuần tự thành 1. Khi dùng \(p\) bộ xử lý, thời gian lý tưởng là:

\[
T_p=f+\frac{1-f}{p}.
\]

Vì vậy:

\[
\boxed{S_p=\frac{1}{f+\frac{1-f}{p}}.}
\]

Khi \(p\) tiến đến vô hạn:

\[
\boxed{S_{\max}=\frac1f.}
\]

Phần tuần tự đặt ra giới hạn trên cho speedup, dù số bộ xử lý có thể tăng rất lớn.

## 7. Ví dụ định luật Amdahl

Giả sử 10% thời gian chương trình là tuần tự:

\[
f=0.1.
\]

Khi dùng 8 bộ xử lý:

\[
S_8=
\frac{1}{0.1+\frac{0.9}{8}}
=
\frac{1}{0.2125}
\approx4.71.
\]

Dù có 8 bộ xử lý, speedup lý tưởng theo mô hình Amdahl chỉ khoảng 4,71 lần.

Giới hạn khi số bộ xử lý tiến đến vô hạn là:

\[
S_{\max}=\frac1{0.1}=10.
\]

Nếu phần tuần tự tăng lên 20%, giới hạn speedup chỉ còn 5 lần. Vì vậy, giảm phần tuần tự thường quan trọng hơn việc chỉ tăng số lõi.

## 8. Phần tuần tự có thể nằm ở đâu?

Phần tuần tự không chỉ là một vòng lặp rõ ràng. Nó có thể xuất hiện trong:

- Khởi tạo dữ liệu.
- Đọc cấu hình hoặc phân tích đầu vào.
- Tạo cấu trúc dữ liệu chung.
- Một bước phụ thuộc kết quả của tất cả tác vụ trước.
- Ghi kết quả theo thứ tự bắt buộc.
- Một vùng critical section được bảo vệ bằng khóa.
- Đồng bộ tại barrier.
- Gộp kết quả sau khi các tác vụ hoàn thành.

Một chương trình có thể có nhiều vòng lặp song song nhưng vẫn bị giới hạn bởi một bước tuần tự ngắn nằm trên đường thực thi quan trọng.

Cần đo và lập hồ sơ theo từng pha để xác định phần nào thực sự giới hạn speedup.

## 9. Định luật Gustafson

Amdahl xét bài toán cố định. Trong nhiều ứng dụng, khi có thêm bộ xử lý, người dùng muốn giải bài toán lớn hơn trong thời gian gần như cố định.

Định luật Gustafson phân tích trường hợp mở rộng kích thước bài toán theo số bộ xử lý.

Gọi \(\alpha\) là tỷ lệ thời gian tuần tự trong lần chạy song song trên \(p\) bộ xử lý. Speedup theo mô hình scaled-size là:

\[
\boxed{S_G(p)=p-\alpha(p-1).}
\]

Nếu phần tuần tự nhỏ, speedup có thể gần \(p\) khi kích thước bài toán tăng cùng tài nguyên.

Ví dụ, với \(p=16\) và phần tuần tự \(\alpha=0.05\):

\[
S_G(16)=16-0.05(15)=15.25.
\]

Kết quả gần tuyến tính vì mô hình giả định phần công việc song song có thể tăng theo số bộ xử lý trong khi phần tuần tự không tăng tương ứng.

## 10. Amdahl và Gustafson trả lời hai câu hỏi khác nhau

| Mô hình | Câu hỏi | Kích thước bài toán |
|---|---|---|
| Amdahl | Bài toán cố định có thể chạy nhanh hơn bao nhiêu? | Giữ nguyên |
| Gustafson | Có thể xử lý bài toán lớn hơn đến mức nào khi tăng tài nguyên? | Tăng theo số bộ xử lý |

Không nên dùng hai công thức thay thế cho nhau.

Nếu người dùng cần xử lý cùng một tập dữ liệu nhanh hơn, Amdahl là mô hình khởi đầu phù hợp.

Nếu hệ thống có thể tăng số dữ liệu xử lý khi bổ sung máy hoặc lõi, cần đánh giá scaled speedup và weak scaling.

Cả hai mô hình đều lý tưởng hóa. Chúng chưa tự động tính chi phí giao tiếp, tranh chấp, lập lịch và băng thông.

## 11. Work và span

Mô hình work-span mô tả cấu trúc phụ thuộc của thuật toán song song.

- **Work \(W\):** tổng số công việc hữu ích nếu thực hiện tuần tự.
- **Span \(D\):** độ dài đường phụ thuộc dài nhất, còn gọi là critical path.

Với \(p\) bộ xử lý, thời gian không thể nhỏ hơn:

\[
T_p\geq\frac Wp
\]

vì \(p\) bộ xử lý không thể thực hiện nhiều hơn \(p\) đơn vị công việc mỗi đơn vị thời gian trong mô hình đơn giản.

Đồng thời:

\[
T_p\geq D
\]

vì các thao tác trên đường găng phải tuân theo thứ tự phụ thuộc.

Do đó:

\[
\boxed{T_p\geq\max(W/p,D).}
\]

Trong mô hình lập lịch greedy lý tưởng, một cận trên phổ biến có dạng:

\[
T_p\leq W/p+O(D).
\]

Các công thức này bỏ qua chi phí giao tiếp, đồng bộ và tài nguyên dùng chung; chúng mô tả giới hạn do cấu trúc công việc.

## 12. Parallelism và đường găng

Parallelism của thuật toán được định nghĩa:

\[
\boxed{\mathcal{P}=\frac WD.}
\]

Đây là mức song song trung bình tối đa theo mô hình work-span.

Nếu \(W=1{,}000{,}000\) thao tác và \(D=10{,}000\), parallelism là 100.

Dùng nhiều hơn khoảng 100 bộ xử lý không thể tiếp tục tăng tốc đáng kể trong mô hình lý tưởng này, vì đường găng đã trở thành giới hạn.

Ví dụ, một phép tính tổng tuần tự:

~~~text
sum = 0
for i = 1 to n:
    sum = sum + A[i]
~~~

có chuỗi phụ thuộc qua biến tổng: kết quả cộng trước ảnh hưởng đến kết quả cộng sau.

Có thể dùng reduction theo cây để giảm span từ \(O(n)\) xuống \(O(\log n)\), với điều kiện phép toán có tính kết hợp và thứ tự được xử lý đúng theo yêu cầu.

## 13. Cost-optimality

Một thuật toán song song không chỉ cần chạy nhanh. Nó còn cần sử dụng tổng tài nguyên hợp lý.

Chi phí xử lý trên \(p\) bộ xử lý thường được đo bằng:

\[
C_p=pT_p.
\]

Nếu thuật toán tuần tự tương ứng có work \(W\), thuật toán song song được gọi là cost-optimal khi:

\[
pT_p=\Theta(W).
\]

Nói cách khác, tổng thời gian bộ xử lý tiêu thụ chỉ lớn hơn work tuần tự một hệ số hằng số.

Nếu:

\[
pT_p\gg W,
\]

thuật toán đang lãng phí nhiều tài nguyên do giao tiếp, đồng bộ, mất cân bằng hoặc cách chia tác vụ không phù hợp.

Cost-optimality không đồng nghĩa speedup tuyến tính ở mọi số bộ xử lý. Một thuật toán có thể cost-optimal nhưng vẫn không tận dụng tốt một số cấu hình nhỏ do đường găng.

## 14. Overhead của song song hóa

Overhead là phần công việc hoặc thời gian phát sinh khi chuyển từ thực thi tuần tự sang song song.

Một cách đo tổng chi phí phụ là:

\[
\boxed{T_o=pT_p-T_1.}
\]

Trong đó \(T_1\) là thời gian của phiên bản tuần tự tương ứng trên cùng đầu vào.

Overhead có thể bao gồm:

- Tạo và kết thúc thread hoặc task.
- Lập lịch và chuyển ngữ cảnh.
- Gửi thông điệp hoặc sao chép dữ liệu.
- Đồng bộ và chờ khóa.
- Chờ barrier.
- Xử lý tranh chấp cache và bộ nhớ.
- Tác vụ bị nhàn rỗi do mất cân bằng tải.

Đây là cách đo tổng hợp. Nó không chỉ ra nguyên nhân cụ thể, nên cần thêm profiler hoặc bộ đếm phần cứng để phân tách các thành phần.

## 15. Mô hình thời gian có overhead

Một mô hình khái quát hơn cho thời gian song song là:

\[
T_p
\approx
\frac{W}{p}
+
T_{\text{serial}}
+
T_{\text{comm}}
+
T_{\text{sync}}
+
T_{\text{schedule}}
+
T_{\text{imbalance}}.
\]

Trong đó:

- \(W/p\): phần công việc lý tưởng được chia đều.
- \(T_{\text{serial}}\): phần tuần tự.
- \(T_{\text{comm}}\): thời gian truyền dữ liệu.
- \(T_{\text{sync}}\): thời gian đồng bộ.
- \(T_{\text{schedule}}\): thời gian quản lý và lập lịch.
- \(T_{\text{imbalance}}\): thời gian chờ do các tác vụ hoàn thành không đồng đều.

Các thành phần có thể chồng lấp nhau. Vì vậy, công thức này là khung phân tích, không phải lúc nào cũng là phép cộng trực tiếp của các số đo độc lập.

Mục tiêu tối ưu là giảm những thành phần chi phối trong workload thực tế.

## 16. Độ hạt của tác vụ

Độ hạt (granularity) mô tả kích thước công việc hữu ích trong mỗi tác vụ.

- Tác vụ mịn: mỗi task chỉ làm ít thao tác.
- Tác vụ thô: mỗi task thực hiện nhiều thao tác hơn.

Nếu task quá nhỏ:

- Chi phí tạo task có thể lớn hơn công việc.
- Hàng đợi lập lịch bị truy cập liên tục.
- Đồng bộ xảy ra quá thường xuyên.
- Dữ liệu được truyền qua lại nhiều lần.

Nếu task quá lớn:

- Có ít task hơn số bộ xử lý.
- Một số lõi có thể nhàn rỗi.
- Tác vụ dài nhất quyết định thời gian hoàn thành.
- Khó cân bằng tải khi thời gian mỗi task khác nhau.

Một lựa chọn tốt tạo đủ task để phân phối đều, nhưng mỗi task vẫn đủ lớn để chi phí quản lý nhỏ so với công việc hữu ích.

## 17. Ví dụ chọn kích thước task

Giả sử cần xử lý một triệu bản ghi. Mỗi bản ghi cần 100 phép toán đơn giản. Chi phí tạo và đưa một task vào hàng đợi tương đương 2.000 phép toán.

Nếu mỗi task chỉ xử lý 10 bản ghi, số task là 100.000 và chi phí quản lý quy đổi là:

\[
100{,}000\times2{,}000
=
200{,}000{,}000.
\]

Trong khi đó, công việc hữu ích là:

\[
1{,}000{,}000\times100
=
100{,}000{,}000.
\]

Chi phí quản lý lớn gấp đôi công việc hữu ích.

Nếu mỗi task xử lý 1.000 bản ghi, chỉ có 1.000 task. Chi phí quản lý quy đổi là 2.000.000, nhỏ hơn nhiều.

Các con số trên là ví dụ mô hình hóa. Trong chương trình thật, chi phí task không nhất thiết quy đổi chính xác thành số phép toán, nhưng phép tính cho thấy lý do cần chọn độ hạt phù hợp.

## 18. Cân bằng tải

Cân bằng tải (load balancing) phân phối công việc sao cho các bộ xử lý có lượng việc tương đối đồng đều.

Nếu một bộ xử lý nhận quá nhiều việc, những bộ xử lý khác có thể hoàn thành sớm và phải chờ.

Thời gian hoàn thành thường bị chi phối bởi worker hoặc task cuối cùng:

\[
T_p\approx\max_i T_i
\]

trong mô hình các worker thực hiện độc lập và không tính overhead khác.

Các chiến lược phổ biến:

- **Static scheduling:** chia công việc trước khi chạy.
- **Dynamic scheduling:** worker lấy thêm việc khi hoàn thành task hiện tại.
- **Work stealing:** worker nhàn rỗi lấy task từ hàng đợi của worker khác.

Static scheduling có overhead thấp và phù hợp khi thời gian task dự đoán được. Dynamic scheduling linh hoạt hơn khi thời gian task biến động, nhưng tốn chi phí hàng đợi và điều phối.

## 19. Đồng bộ và critical section

Các tác vụ song song đôi khi cần truy cập dữ liệu chung. Nếu nhiều tác vụ cập nhật cùng một trạng thái mà không có quy tắc đồng bộ, kết quả có thể sai do race condition.

Các cơ chế thường dùng:

- Mutex hoặc lock.
- Semaphore.
- Atomic operation.
- Barrier.
- Condition variable.
- Reduction và các cấu trúc dữ liệu thread-safe.

Một critical section là vùng mã chỉ cho phép số lượng giới hạn tác vụ truy cập đồng thời, thường là một tác vụ.

Nếu phần lớn công việc nằm trong critical section, các worker sẽ xếp hàng chờ khóa. Khi đó, số lõi tăng không giúp tăng thông lượng.

Nên giảm thời gian giữ khóa, giảm phạm vi dữ liệu chia sẻ và ưu tiên dữ liệu cục bộ theo worker khi có thể.

## 20. Barrier và chi phí chờ

Barrier buộc các worker chờ cho đến khi tất cả worker trong nhóm đến cùng một điểm đồng bộ.

Barrier hữu ích khi thuật toán chia thành các pha:

1. Mỗi worker tính phần riêng.
2. Tất cả hoàn thành pha hiện tại.
3. Dữ liệu được tổng hợp hoặc trao đổi.
4. Bắt đầu pha tiếp theo.

Nếu một worker có workload dài hơn nhiều worker khác, các worker hoàn thành sớm sẽ chờ ở barrier.

Thời gian chờ này là một dạng mất cân bằng tải và overhead đồng bộ.

Có thể giảm chi phí bằng cách:

- Chia task cân bằng hơn.
- Dùng pipeline nếu các pha có thể chồng lấp.
- Dùng đồng bộ cục bộ thay cho barrier toàn cục.
- Thay barrier bằng cơ chế thông báo theo phụ thuộc khi phù hợp.

## 21. Chi phí giao tiếp

Trong chương trình phân tán hoặc hệ thống nhiều máy, các worker phải trao đổi dữ liệu qua mạng.

Một mô hình đơn giản cho một thông điệp kích thước \(m\) byte là:

\[
T_{\text{message}}\approx\alpha+\beta m,
\]

trong đó:

- \(\alpha\): độ trễ khởi động thông điệp.
- \(\beta\): thời gian truyền trên mỗi byte, gần nghịch đảo băng thông hiệu dụng.

Nếu gửi \(q\) thông điệp nhỏ, chi phí độ trễ có thể gần \(q\alpha\), ngay cả khi tổng số byte không lớn.

Gom nhiều dữ liệu vào một thông điệp có thể giảm số lần khởi động. Tuy nhiên, gom quá nhiều có thể tăng độ trễ phản hồi và bộ nhớ đệm.

Trong môi trường nhiều lõi cùng một máy, giao tiếp cũng có chi phí: dữ liệu phải di chuyển qua cache coherence fabric, RAM hoặc liên kết giữa socket.

## 22. Băng thông bộ nhớ là giới hạn

Một số thuật toán có ít phép toán trên mỗi byte dữ liệu. Chúng thường bị giới hạn bởi băng thông RAM thay vì năng lực tính toán CPU.

Ví dụ, phép cộng hai mảng:

~~~text
for i = 0 to n - 1:
    C[i] = A[i] + B[i]
~~~

Mỗi phần tử cần đọc hai giá trị và ghi một giá trị. Nếu số phép toán trên mỗi byte thấp, CPU có thể chờ dữ liệu ngay cả khi còn nhiều lõi trống.

Khi băng thông bộ nhớ đã bão hòa, thêm worker có thể không làm tăng thông lượng. Thậm chí, tranh chấp cache và bộ điều khiển RAM có thể làm thời gian tăng.

Vì vậy, cần đo băng thông thực tế và lượng dữ liệu truyền, không chỉ đo số lõi CPU.

## 23. Cache coherence và false sharing

Trong hệ thống đa lõi, các lõi có cache riêng. Khi một lõi ghi dữ liệu, hệ thống phải duy trì tính nhất quán giữa các bản sao cache.

Cache coherence tạo chi phí khi nhiều lõi ghi vào cùng một vùng dữ liệu hoặc cùng cache line.

False sharing xảy ra khi hai worker cập nhật hai biến độc lập nhưng hai biến nằm trên cùng cache line. Về mặt logic, chúng không chia sẻ biến; nhưng phần cứng vẫn phải chuyển quyền sở hữu cache line qua lại.

Ví dụ:

~~~text
worker 1 updates counterA
worker 2 updates counterB
~~~

Nếu counterA và counterB nằm cạnh nhau trong cùng cache line, cập nhật đồng thời có thể gây cache-line bouncing.

Một số cách giảm false sharing:

- Tách các biến được cập nhật thường xuyên sang cache line khác nhau.
- Dùng bộ đếm cục bộ theo worker rồi tổng hợp cuối pha.
- Tránh ghi nhiều lần vào cùng cấu trúc chia sẻ.
- Đo cache coherence traffic nếu công cụ hỗ trợ.

Padding có thể giảm false sharing nhưng làm tăng dung lượng bộ nhớ; chỉ nên dùng khi có bằng chứng từ đo lường.

## 24. NUMA và vị trí dữ liệu

Trong hệ thống NUMA (Non-Uniform Memory Access), mỗi socket hoặc node CPU có vùng RAM gần nó. Truy cập RAM cục bộ thường nhanh hơn truy cập RAM gắn với node khác.

Nếu worker chạy trên một socket nhưng dữ liệu được cấp phát trên socket khác, hệ thống có thể phải truyền dữ liệu qua liên kết NUMA.

Một số nguyên tắc:

- Khởi tạo dữ liệu trên node sẽ xử lý nó khi hệ điều hành dùng first-touch placement.
- Giữ worker gần vùng dữ liệu của nó.
- Chia dữ liệu theo partition để giảm truy cập từ xa.
- Hạn chế cấu trúc chia sẻ được ghi từ nhiều socket.
- Đo local/remote memory access nếu phần cứng hỗ trợ.

NUMA locality có thể quan trọng với thuật toán xử lý mảng lớn, cơ sở dữ liệu trong bộ nhớ và máy chủ nhiều socket.

## 25. Ví dụ: nhân ma trận song song

Nhân hai ma trận vuông \(A\) và \(B\) kích thước \(n\times n\) có work:

\[
W=\Theta(n^3).
\]

Một cách song song hóa đơn giản là chia các hàng của ma trận kết quả \(C\) cho các worker. Mỗi worker tính một nhóm hàng:

~~~text
parallel for each row i of C:
    for each column j:
        C[i, j] = 0
        for k = 0 to n - 1:
            C[i, j] += A[i, k] * B[k, j]
~~~

Nếu mỗi hàng độc lập và dữ liệu được chia đều, phần tính toán có thể gần:

\[
O(n^3/p).
\]

Nhưng worker vẫn cần đọc các phần của \(A\) và \(B\). Nếu bố trí dữ liệu hoặc thứ tự vòng lặp không tận dụng cache, băng thông RAM có thể trở thành nút thắt.

Chia ma trận thành tile giúp tăng reuse. Mỗi tile dữ liệu được dùng nhiều lần trước khi bị đẩy khỏi cache.

Khi chạy nhiều máy, còn phải phân phối tile qua mạng. Lượng giao tiếp và topology của mạng ảnh hưởng đến khả năng mở rộng.

## 26. Strong scaling và weak scaling

Hai cách đo khả năng mở rộng phổ biến:

### Strong scaling

Giữ nguyên kích thước bài toán \(N\), tăng số bộ xử lý \(p\).

Câu hỏi: cùng một bài toán có thể chạy nhanh hơn bao nhiêu khi thêm tài nguyên?

Speedup:

\[
S_p=\frac{T_1(N)}{T_p(N)}.
\]

Strong scaling thường bị giới hạn bởi phần tuần tự và overhead khi số worker tăng.

### Weak scaling

Tăng kích thước bài toán cùng số bộ xử lý để giữ lượng công việc trên mỗi worker gần như không đổi.

Nếu mỗi worker xử lý \(n\) phần tử, tổng đầu vào có thể tăng gần \(pn\).

Câu hỏi: khi tài nguyên và dữ liệu tăng cùng tỷ lệ, thời gian chạy có giữ gần ổn định không?

Weak scaling phù hợp với mô phỏng lớn, xử lý dữ liệu phân tán và bài toán có thể chia thành các miền độc lập.

## 27. Tăng tốc siêu tuyến tính

Đôi khi đo được:

\[
S_p>p.
\]

Đây là speedup siêu tuyến tính (superlinear speedup).

Nó có thể xuất hiện khi:

- Dữ liệu của mỗi worker vừa cache riêng trong khi phiên bản tuần tự bị cache miss nhiều.
- Thuật toán song song dùng chiến lược tìm kiếm hoặc phân nhánh khác.
- Một số phép tính bị loại bỏ nhờ pruning hoặc thứ tự khám phá khác.
- Phiên bản tuần tự và song song có cách đo hoặc điều kiện chạy khác nhau.

Speedup siêu tuyến tính không có nghĩa một bộ xử lý thực hiện hơn một đơn vị công việc mỗi đơn vị thời gian trong cùng mô hình lý tưởng. Cần kiểm tra baseline, kích thước cache, số thao tác thực tế và cách đo.

## 28. Quy trình đánh giá hiệu năng song song

Một thí nghiệm có thể thực hiện theo các bước:

1. Xác định phiên bản tuần tự làm baseline.
2. Dùng cùng đầu vào và cùng yêu cầu đầu ra.
3. Đo thời gian tuần tự \(T_1\).
4. Chạy với các số worker \(p=1,2,4,8,\ldots\) phù hợp phần cứng.
5. Lặp lại nhiều lần, có warm-up nếu runtime cần khởi tạo.
6. Báo cáo median và phân vị như p95 khi thời gian biến động.
7. Tính speedup \(S_p=T_1/T_p\).
8. Tính efficiency \(E_p=S_p/p\).
9. Ghi CPU utilization, bộ nhớ, băng thông và thời gian chờ.
10. Đo số task, kích thước task và chi phí lập lịch.
11. Đo thời gian đồng bộ và giao tiếp nếu có thể.
12. Vẽ strong scaling hoặc weak scaling đúng với mục tiêu.
13. Kiểm tra kết quả đầu ra và tính đúng đắn ở mọi cấu hình.
14. Ghi rõ CPU, số socket, số lõi, RAM, runtime, compiler và cấu hình thread.

Không nên chỉ chạy một lần rồi lấy kết quả làm kết luận. Nhiễu do hệ điều hành, nhiệt độ, tần số CPU và tiến trình khác có thể làm sai lệch phép đo.

## 29. Cách tìm nút thắt khi speedup thấp

Nếu tăng số worker nhưng speedup thấp, có thể kiểm tra theo thứ tự:

- **Phần tuần tự:** có pha nào chỉ chạy trên một worker không?
- **Đường găng:** có chuỗi phụ thuộc dài không?
- **Granularity:** task có quá nhỏ so với chi phí quản lý không?
- **Load balance:** có worker nào nhận quá nhiều việc không?
- **Synchronization:** khóa hoặc barrier có khiến worker chờ không?
- **Communication:** dữ liệu trao đổi có quá nhiều hoặc quá nhỏ không?
- **Memory bandwidth:** RAM đã bão hòa chưa?
- **Cache coherence:** có nhiều cập nhật dữ liệu chia sẻ không?
- **NUMA:** worker có thường truy cập RAM từ xa không?
- **I/O:** các worker có chờ cùng một thiết bị không?

Mỗi nguyên nhân cần bằng chứng đo lường. Không nên tăng số thread chỉ vì CPU utilization thấp; nguyên nhân có thể là phụ thuộc dữ liệu hoặc chờ I/O.

## 30. Những lỗi thường gặp

- **Đồng nhất số lõi với speedup.** Có \(p\) lõi không có nghĩa thời gian giảm \(p\) lần.
- **Bỏ qua phần tuần tự.** Phần tuần tự đặt giới hạn Amdahl.
- **Dùng Amdahl cho bài toán đã tăng kích thước mà không nói rõ.** Cần phân biệt fixed-size và scaled-size.
- **Nhầm speedup với efficiency.** Speedup đo tỷ lệ thời gian; efficiency chuẩn hóa speedup theo số worker.
- **Chỉ đếm work mà bỏ qua span.** Đường găng giới hạn tốc độ ngay cả khi có nhiều worker.
- **Chia task quá nhỏ.** Chi phí lập lịch có thể vượt công việc hữu ích.
- **Chia task quá lớn.** Worker nhàn rỗi khi thời gian xử lý không đều.
- **Dùng lock toàn cục cho dữ liệu có thể phân vùng.** Điều này tạo điểm nghẽn tuần tự.
- **Coi giao tiếp là miễn phí.** Trao đổi dữ liệu có latency và giới hạn băng thông.
- **Bỏ qua băng thông RAM.** Nhiều worker có thể tranh chấp cùng bộ điều khiển bộ nhớ.
- **Không xét false sharing và NUMA.** Dữ liệu logic độc lập vẫn có thể gây di chuyển cache line hoặc truy cập RAM từ xa.
- **So sánh hai phiên bản với baseline khác nhau.** Speedup chỉ có ý nghĩa khi điều kiện so sánh rõ ràng.
- **Kết luận từ một lần chạy.** Thời gian cần được đo lặp và báo cáo phân bố.

## 31. Tự kiểm tra

### Câu 1

Nếu \(T_1=100\) giây và \(T_8=20\) giây, speedup và efficiency là bao nhiêu?

**Đáp án:**

\[
S_8=\frac{100}{20}=5,
\qquad
E_8=\frac58=0.625=62.5\%.
\]

### Câu 2

Nếu 20% thời gian là tuần tự, speedup tối đa theo Amdahl là bao nhiêu?

**Đáp án:**

\[
S_{\max}=\frac1{0.2}=5.
\]

### Câu 3

Work \(W\) và span \(D\) khác nhau như thế nào?

**Đáp án:** Work là tổng công việc hữu ích; span là độ dài đường phụ thuộc dài nhất. Work quyết định lượng công việc tổng, còn span giới hạn tốc độ do các phụ thuộc tuần tự.

### Câu 4

Vì sao task quá nhỏ có thể làm chương trình chậm hơn?

**Đáp án:** Mỗi task cần chi phí tạo, lập lịch, quản lý và đồng bộ. Khi công việc hữu ích quá nhỏ, overhead có thể lớn hơn phần tính toán.

### Câu 5

False sharing là gì?

**Đáp án:** Hai worker cập nhật các biến độc lập nhưng các biến nằm trên cùng cache line, khiến cơ chế cache coherence phải chuyển quyền sở hữu line qua lại và làm giảm hiệu năng.

### Câu 6

Strong scaling và weak scaling khác nhau ở điểm nào?

**Đáp án:** Strong scaling giữ nguyên kích thước bài toán và tăng số worker; weak scaling tăng kích thước bài toán cùng số worker để giữ công việc trên mỗi worker gần ổn định.

## Kết luận

Hiệu quả song song phụ thuộc vào phần công việc có thể chạy đồng thời và chi phí phối hợp giữa các worker. Speedup \(S_p=T_1/T_p\) và efficiency \(E_p=S_p/p\) đo kết quả thực tế; định luật Amdahl cho thấy phần tuần tự giới hạn speedup của bài toán cố định, còn Gustafson mô tả khả năng mở rộng khi tăng kích thước bài toán. Mô hình work-span bổ sung giới hạn do đường găng, trong khi cost-optimality kiểm tra tổng tài nguyên đã tiêu thụ. Granularity, cân bằng tải, đồng bộ, giao tiếp, băng thông bộ nhớ, cache coherence và NUMA đều có thể làm tăng overhead. Đánh giá đúng cần đo lặp, dùng baseline nhất quán, tính speedup và efficiency, đồng thời quan sát tài nguyên và mẫu truy cập để tìm nút thắt thực sự.
