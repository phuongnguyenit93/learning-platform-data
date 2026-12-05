# Lặp thí nghiệm, kiểm soát hạt giống và tái hiện kết quả

*Chương: Phân tích thực nghiệm*

Một lần chạy thuật toán không đủ để mô tả đáng tin cậy hiệu năng của nó. Thời gian có thể thay đổi do tải hệ thống, cache, bộ biên dịch JIT, cấp phát bộ nhớ, thứ tự thực thi, dữ liệu đầu vào và các lựa chọn ngẫu nhiên bên trong thuật toán. Vì vậy, phân tích thực nghiệm cần lặp lại phép đo, kiểm soát các nguồn biến thiên và lưu đủ thông tin để người khác có thể tái hiện quy trình.

Với thuật toán ngẫu nhiên, **hạt giống** (random seed) giúp xác định chuỗi giả ngẫu nhiên được tạo ra. Ghi seed cho phép chạy lại một lần thử trong cùng điều kiện, nhưng chỉ ghi seed chưa đủ để bảo đảm tái hiện: còn cần biết thuật toán sinh số ngẫu nhiên, phiên bản thư viện, cách khởi tạo luồng ngẫu nhiên, cấu hình, dữ liệu và môi trường chạy.

Một báo cáo thực nghiệm có thể đáng tin cậy hơn khi:

1. Chạy nhiều lần với quy tắc chọn seed được xác định trước.
2. Phân biệt biến thiên do thuật toán ngẫu nhiên với biến thiên do hệ thống.
3. Dùng cùng tập dữ liệu và điều kiện đo khi so sánh các thuật toán.
4. Báo cáo phân phối kết quả thay vì chỉ một con số thuận lợi.
5. Lưu mã, seed, cấu hình, dữ liệu, phiên bản và lệnh chạy.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Lặp thí nghiệm và kiểm soát seed giúp phân biệt hiệu năng điển hình, biến thiên thống kê và các yếu tố môi trường khi đánh giá thuật toán.

## 1. Vì sao phải lặp thí nghiệm?

Thời gian chạy đo được không chỉ phụ thuộc thuật toán. Một phép đo có thể bị ảnh hưởng bởi:

- Lịch lập lịch của hệ điều hành và tải từ tiến trình khác.
- Tần số CPU thay đổi theo nhiệt độ và cơ chế tăng tốc.
- Cache CPU, cache hệ thống tệp và trạng thái bộ nhớ.
- JIT compilation, tải thư viện và khởi tạo runtime.
- Garbage collection, cấp phát bộ nhớ và page fault.
- Vị trí dữ liệu trên đĩa và trạng thái cache thiết bị.
- Hạt giống hoặc quyết định ngẫu nhiên của thuật toán.
- Thứ tự chạy các phiên bản cần so sánh.

Nếu một thuật toán chạy 1,2 giây trong một lần và 1,5 giây trong lần khác, không thể kết luận ngay rằng phiên bản mã đã thay đổi. Sai khác có thể đến từ môi trường đo.

Lặp thí nghiệm giúp ước lượng mức biến thiên. Thay vì chỉ có một số đo \(t\), ta thu được:

\[
t_1,t_2,\ldots,t_r
\]

và có thể tính trung bình, trung vị, độ lệch chuẩn, phân vị hoặc khoảng tin cậy phù hợp.

## 2. Phân biệt instance, lần chạy và lần lặp

Ba khái niệm cần tách riêng:

- **Instance:** một đầu vào cụ thể của bài toán, gồm dữ liệu và các tham số.
- **Run/trial:** một lần thực thi thuật toán trên một instance với một cấu hình và trạng thái ngẫu nhiên cụ thể.
- **Replication/repetition:** một lần lặp có chủ đích để ước lượng biến thiên, có thể dùng seed khác hoặc chạy lại cùng seed.

Ví dụ, benchmark có 20 đồ thị khác nhau, mỗi đồ thị chạy thuật toán ngẫu nhiên 30 lần với 30 seed. Khi đó có 20 instance và 600 lần chạy. Không nên gọi 600 lần chạy là 600 instance độc lập.

Nếu mục tiêu là đánh giá hiệu năng trên phân phối đầu vào, cần lấy nhiều instance. Nếu mục tiêu là đo biến thiên nội tại của thuật toán ngẫu nhiên trên một instance cố định, cần lặp nhiều seed trên cùng instance. Hai thiết kế trả lời hai câu hỏi khác nhau.

## 3. Hạt giống ngẫu nhiên là gì?

Nhiều thuật toán ngẫu nhiên không lấy bit ngẫu nhiên vật lý cho mỗi quyết định. Chúng dùng bộ sinh số giả ngẫu nhiên (pseudorandom number generator, PRNG), tạo chuỗi số từ một trạng thái ban đầu.

Hạt giống \(s\) dùng để khởi tạo trạng thái PRNG:

\[
R_1,R_2,\ldots=\operatorname{PRNG}(s).
\]

Với cùng thuật toán PRNG, cùng seed và cùng quy tắc gọi, chuỗi được tạo ra thường có thể tái tạo.

Seed không phải là bằng chứng rằng các giá trị là ngẫu nhiên thật hoặc độc lập về mặt toán học. Nó là đầu vào xác định cho một quy trình giả ngẫu nhiên. Chất lượng thống kê của PRNG là một vấn đề riêng.

## 4. Ghi seed để chạy lại một thí nghiệm

Giả sử thuật toán chọn pivot ngẫu nhiên trong quicksort. Một lần chạy dùng seed \(s=481516\). Nếu môi trường và cách gọi PRNG không thay đổi, chạy lại với seed đó có thể tạo cùng chuỗi pivot và cùng đường thực thi.

Mã giả:

~~~text
run_experiment(input, seed):
    rng = PRNG(seed)
    result = randomized_algorithm(input, rng)
    return result
~~~

Một bản ghi thí nghiệm nên lưu:

- Seed đầy đủ, không chỉ một phần rút gọn.
- Tên và phiên bản PRNG.
- Cách chuyển seed thành trạng thái ban đầu.
- Số luồng ngẫu nhiên được tạo.
- Quy tắc cấp seed cho từng luồng hoặc worker.
- Phiên bản thuật toán và thư viện.

Nếu chỉ ghi seed mà thư viện đổi thuật toán PRNG ở phiên bản sau, chuỗi số có thể thay đổi. Vì vậy, seed cần đi cùng thông tin về bộ sinh.

## 5. Cùng seed không luôn bảo đảm cùng kết quả

Cùng seed chỉ tái tạo được chuỗi PRNG trong những điều kiện phù hợp. Kết quả cuối vẫn có thể khác nếu:

- PRNG hoặc thư viện được cập nhật.
- Số lần gọi PRNG thay đổi do sửa mã.
- Thứ tự gọi PRNG thay đổi do lịch song song.
- Các luồng chia sẻ cùng một bộ sinh và cạnh tranh truy cập.
- Kiểu số, quy tắc làm tròn hoặc kiến trúc phần cứng thay đổi.
- Thuật toán có hành vi không xác định do race condition hoặc undefined behavior.

Với chương trình song song, một seed toàn cục có thể không đủ. Nếu worker nhận số ngẫu nhiên theo thứ tự phụ thuộc lịch chạy, thay đổi số lõi có thể làm mỗi worker nhận chuỗi khác nhau.

Để tăng khả năng tái hiện, nên dùng cơ chế stream riêng cho từng worker hoặc một cách sinh số ngẫu nhiên có thể chia tách và lập chỉ mục xác định.

## 6. Seed cố định và seed thay đổi trả lời câu hỏi nào?

**Dùng một seed cố định** phù hợp khi:

- Gỡ lỗi một kết quả bất thường.
- So sánh hai phiên bản mã trên cùng chuỗi quyết định ngẫu nhiên.
- Tạo một ví dụ có thể chạy lại.
- Kiểm tra hồi quy sau khi sửa chương trình.

**Dùng nhiều seed khác nhau** phù hợp khi:

- Ước lượng phân phối kết quả của thuật toán ngẫu nhiên.
- Đo xác suất gặp trường hợp xấu.
- So sánh độ ổn định giữa các lần chạy.
- Ước lượng thời gian kỳ vọng hoặc phân vị thời gian.

Chỉ dùng một seed cố định có thể làm kết luận phụ thuộc vào một chuỗi giả ngẫu nhiên cụ thể. Ngược lại, chỉ thay seed mà không lưu lại từng seed khiến kết quả khó tái hiện.

Một thiết kế tốt thường lưu một danh sách seed được tạo trước, dùng danh sách đó cho mọi lần chạy và công bố danh sách hoặc quy tắc sinh danh sách.

## 7. Chọn seed trước khi xem kết quả

Không nên thử nhiều seed, chọn seed cho kết quả đẹp nhất rồi chỉ báo cáo seed đó như thể nó đại diện cho thuật toán.

Đó là một dạng selection bias:

1. Chạy nhiều lần.
2. Quan sát kết quả.
3. Chỉ giữ lần có thời gian hoặc chất lượng tốt nhất.
4. Bỏ qua các lần còn lại.

Nếu mục tiêu là tìm nghiệm tốt nhất trong ngân sách nhiều lần chạy, việc chọn lần tốt nhất có thể là một chiến lược hợp lệ. Nhưng khi đó phải báo rõ ngân sách số lần chạy và so sánh với phương pháp khác có ngân sách tương đương. Không được dùng kết quả tốt nhất để thay thế thống kê hiệu năng của một lần chạy.

Đối với benchmark hiệu năng trung bình, nên xác định trước seed, số lần lặp, điều kiện dừng và chỉ số tổng hợp.

## 8. Independent replications: các lần lặp độc lập

Một cách thiết kế là chạy thuật toán nhiều lần với seed độc lập:

\[
s_1,s_2,\ldots,s_r.
\]

Ta thu được các phép đo:

\[
X_1,X_2,\ldots,X_r.
\]

Nếu các lần chạy được thiết kế độc lập và cùng phân phối, trung bình mẫu:

\[
\overline X=\frac1r\sum_{i=1}^{r}X_i
\]

là một ước lượng của kỳ vọng.

Độ lệch chuẩn mẫu:

\[
s=\sqrt{\frac{1}{r-1}
\sum_{i=1}^{r}(X_i-\overline X)^2}
\]

đo mức phân tán giữa các lần chạy.

Giả định độc lập cần được xem xét. Nếu các lần chạy dùng cùng trạng thái PRNG, cùng cache hoặc phụ thuộc kết quả trước đó, chúng có thể không phải các replication độc lập.

## 9. Paired experiments: so sánh theo cặp

Khi so sánh thuật toán A và B, thay vì chạy hai nhóm hoàn toàn riêng, ta có thể ghép từng phép đo theo cùng điều kiện:

- Cùng instance.
- Cùng seed hoặc cùng nguồn ngẫu nhiên tương ứng.
- Cùng ngân sách và cấu hình.
- Cùng trạng thái khởi tạo nếu có thể.

Với cặp thứ \(i\), ghi:

\[
A_i,\qquad B_i
\]

và tính chênh lệch:

\[
D_i=A_i-B_i.
\]

Phân tích trực tiếp \(D_i\) thường loại bớt biến thiên chung do độ khó của instance hoặc chuỗi ngẫu nhiên. Đây là paired design.

Ví dụ, một đồ thị cụ thể có thể khó với cả hai thuật toán. Nếu chạy A và B trên cùng đồ thị, độ khó chung phần nào được triệt tiêu khi so sánh chênh lệch. Nếu dùng hai tập đồ thị khác nhau, khác biệt đầu vào có thể bị nhầm với khác biệt thuật toán.

## 10. Common random numbers

Common random numbers (CRN) là kỹ thuật dùng cùng nguồn ngẫu nhiên cho hai hệ thống cần so sánh. Mục tiêu là tạo tương quan dương giữa hai phép đo để giảm phương sai của hiệu.

Gọi \(X_A\) và \(X_B\) là chi phí của hai thuật toán trên cùng instance và nguồn ngẫu nhiên tương ứng. Phương sai của hiệu:

\[
\operatorname{Var}(X_A-X_B)
=\operatorname{Var}(X_A)
+\operatorname{Var}(X_B)
-2\operatorname{Cov}(X_A,X_B).
\]

Nếu covariance dương, phương sai của hiệu có thể giảm so với chạy độc lập.

CRN không phải lúc nào cũng tốt. Nếu cách dùng ngẫu nhiên của A và B khác nhau, việc ghép seed có thể không tạo ra cặp tương ứng có ý nghĩa; covariance cũng có thể âm. Cần kiểm tra thiết kế và báo rõ cách đồng bộ nguồn ngẫu nhiên.

## 11. Ví dụ paired benchmark cho randomized quicksort

Giả sử so sánh hai phiên bản quicksort:

- A chọn pivot bằng PRNG kiểu cũ.
- B dùng chiến lược chọn pivot đã được tối ưu.

Thiết kế:

1. Tạo trước 50 instance mảng với kích thước và phân phối đã xác định.
2. Với mỗi instance, tạo 20 seed.
3. Chạy A và B trên cùng cặp (instance, seed).
4. Lưu thời gian, số phép so sánh, số lần đổi chỗ và kết quả kiểm tra thứ tự.
5. Tính chênh lệch thời gian theo từng cặp.

Nếu B nhanh hơn trên phần lớn các cặp và khoảng tin cậy của chênh lệch không bao gồm 0 theo phương pháp đã chọn, đó là bằng chứng thực nghiệm về cải thiện trên thiết kế thử. Nó vẫn không chứng minh một cận worst-case cho mọi mảng.

## 12. Warm-up và trạng thái khởi động

Lần chạy đầu tiên có thể bao gồm chi phí không xuất hiện ở các lần sau:

- Tải thư viện và nạp mã.
- JIT compilation.
- Khởi tạo cache.
- Cấp phát bộ nhớ ban đầu.
- Tạo thread pool.
- Đọc dữ liệu từ đĩa vào cache.

Nếu mục tiêu là đo thời gian steady-state, nên thực hiện warm-up trước khi bắt đầu ghi số đo chính thức.

Tuy nhiên, warm-up cũng phải được mô tả. Nếu ứng dụng thực tế thường chỉ chạy một lần rồi thoát, chi phí cold-start là một phần quan trọng và không nên loại bỏ.

Nên tách:

- Cold-start latency: thời gian từ khởi động đến kết quả đầu tiên.
- Warm steady-state latency: thời gian sau khi runtime và cache đã ổn định.
- Throughput: số đơn vị công việc xử lý trên một đơn vị thời gian khi chạy liên tục.

## 13. Cache và thứ tự chạy

Cache có thể làm thay đổi mạnh thời gian đo. Một lần chạy sau có thể nhanh hơn vì dữ liệu đã nằm trong:

- CPU cache.
- Page cache của hệ điều hành.
- Cache của thư viện hoặc ứng dụng.
- Cache thiết bị lưu trữ.

Nếu A luôn chạy trước B, B có thể hưởng lợi từ cache do A làm nóng. Khi đó, kết quả có thể thiên lệch về B.

Các cách giảm thiên lệch:

- Đổi thứ tự A/B giữa các block thử nghiệm.
- Ngẫu nhiên hóa thứ tự chạy.
- Dùng cùng quy trình warm-up.
- Tách benchmark cold-cache và warm-cache.
- Ghi rõ cache được giữ nóng hay được làm lạnh theo cách nào.

Không nên tuyên bố đã xóa toàn bộ cache nếu chỉ gọi một lệnh làm sạch một tầng cache. Hệ thống có nhiều tầng và một số trạng thái không thể kiểm soát hoàn toàn từ user space.

## 14. Kiểm soát tải hệ thống và môi trường

Để giảm nhiễu, cần giữ môi trường càng ổn định càng tốt:

- Hạn chế tiến trình nền nặng.
- Dùng cùng máy và cùng chế độ nguồn.
- Ghi CPU, RAM, thiết bị lưu trữ và hệ điều hành.
- Kiểm soát số luồng và affinity nếu phù hợp.
- Theo dõi nhiệt độ hoặc hiện tượng thermal throttling.
- Dùng cùng phiên bản compiler, runtime và thư viện.
- Ghi giới hạn bộ nhớ và cấu hình container/VM.

Không phải lúc nào cũng cần khóa mọi yếu tố. Quan trọng là xác định yếu tố nào có thể ảnh hưởng đến câu hỏi nghiên cứu, kiểm soát hoặc đo nó, và ghi lại các giới hạn còn lại.

## 15. Ngẫu nhiên hóa thứ tự chạy

Nếu luôn chạy cấu hình A rồi B, yếu tố thời gian như tải máy, nhiệt độ hoặc cache có thể gắn với một thuật toán cụ thể.

Một thiết kế crossover có thể:

1. Chia các lần thử thành block.
2. Trong mỗi block, chạy cả A và B.
3. Ngẫu nhiên hóa thứ tự AB hoặc BA.
4. Lặp nhiều block.

Ví dụ thứ tự:

~~~text
Block 1: B, A
Block 2: A, B
Block 3: B, A
Block 4: A, B
~~~

Thứ tự này giúp giảm ảnh hưởng của xu hướng thời gian. Với nhiều thuật toán, có thể dùng hoán vị ngẫu nhiên cân bằng để mỗi thuật toán xuất hiện ở nhiều vị trí.

## 16. Chọn số lần lặp

Không có một số lần lặp cố định phù hợp cho mọi benchmark. Số lần cần thiết phụ thuộc:

- Độ biến thiên của phép đo.
- Mức khác biệt cần phát hiện.
- Mức tin cậy mong muốn.
- Phân phối thời gian và outlier.
- Chi phí mỗi lần chạy.

Nếu quan tâm trung bình và các giả định xấp xỉ chuẩn phù hợp, sai số chuẩn của trung bình là:

\[
\operatorname{SE}(\overline X)=\frac{s}{\sqrt r}.
\]

Khoảng tin cậy \(100(1-\alpha)\%\) dạng t:

\[
\overline X\pm
t_{r-1,1-\alpha/2}\frac{s}{\sqrt r}.
\]

Với ít lần chạy, phân phối lệch hoặc outlier mạnh, khoảng tin cậy t có thể không phù hợp. Có thể cân nhắc bootstrap, mô hình phân phối khác hoặc tăng số lần lặp.

Nên xác định trước quy tắc dừng, ví dụ số lần lặp tối thiểu và độ rộng khoảng tin cậy mục tiêu. Không nên chạy mãi đến khi kết quả đạt mức có ý nghĩa mong muốn rồi dừng mà không khai báo quy tắc, vì điều đó có thể làm sai lệch mức tin cậy.

## 17. Trung bình, trung vị và phân vị

Thời gian chạy thường có phân phối lệch phải: phần lớn lần chạy nhanh, một số lần bị chậm do GC, page fault hoặc tải hệ thống.

Các thống kê thường dùng:

- Mean: nhạy với outlier, hữu ích khi tổng thời gian/kỳ vọng là đại lượng quan tâm.
- Median: mô tả lần chạy ở giữa, bền vững hơn với outlier.
- P90/P95/P99: mô tả đuôi phân phối và tail latency.
- Min: có thể phản ánh điều kiện thuận lợi nhất, nhưng không đại diện hiệu năng điển hình.
- Max: phản ánh trường hợp chậm nhất đã quan sát, không phải worst-case toán học.

Không nên chỉ chọn thống kê cho kết quả có lợi. Hãy chọn chỉ số dựa trên mục tiêu ứng dụng và báo đủ để người đọc hiểu phân phối.

## 18. Seed cho chương trình song song

Một PRNG dùng chung cho nhiều worker có thể gây:

- Tranh chấp khóa khi truy cập trạng thái PRNG.
- Thứ tự lấy số phụ thuộc lịch chạy.
- Khó tái hiện khi số worker thay đổi.
- Các worker vô tình nhận chuỗi trùng hoặc tương quan.

Các chiến lược thường dùng:

1. **Một stream cho mỗi worker:** khởi tạo PRNG riêng cho từng worker.
2. **Seed con từ master seed:** dùng hàm dẫn xuất xác định để tạo seed con theo worker ID.
3. **Splittable PRNG:** dùng bộ sinh hỗ trợ chia stream có kiểm soát.
4. **Counter-based generator:** xác định số giả ngẫu nhiên từ seed, counter và định danh stream, giảm phụ thuộc thứ tự gọi.

Chỉ tăng seed theo worker ID không tự động chứng minh các stream độc lập hoặc không chồng lặp. Cần dùng cơ chế được thiết kế cho mục tiêu đó và ghi tên thuật toán.

Nếu muốn tái hiện đúng kết quả song song, nên ghi số worker, cách gán stream, scheduler hoặc các điều kiện ảnh hưởng thứ tự thực thi.

## 19. Phân biệt tái lập và lặp lại

Thuật ngữ có thể được dùng hơi khác nhau giữa các lĩnh vực. Trong bài học này, dùng quy ước thực hành:

- **Repeatability (lặp lại):** cùng nhóm, cùng mã, cùng dữ liệu và môi trường gần như giống nhau có thể chạy lại và thu kết quả nhất quán.
- **Reproducibility (tái hiện):** người khác có thể dùng mô tả, mã và dữ liệu được cung cấp để thực hiện lại quy trình và thu kết quả tương thích.
- **Replicability (tái lập độc lập):** một nhóm khác có thể kiểm tra kết luận bằng cách triển khai hoặc thu thập dữ liệu độc lập.

Một số chuẩn ngành định nghĩa các từ này khác nhau; vì vậy, khi viết báo cáo, nên mô tả cụ thể thao tác có thể lặp lại thay vì chỉ dựa vào nhãn.

## 20. Seed không thay thế hồ sơ thí nghiệm

Để tái hiện một lần chạy, cần lưu nhiều hơn seed:

| Thành phần | Thông tin nên lưu |
|---|---|
| Mã nguồn | Commit hash, tag hoặc archive |
| Dữ liệu | File, checksum, nguồn và quy trình tạo |
| Thuật toán | Phiên bản, tham số, cờ bật/tắt |
| PRNG | Tên, phiên bản, seed và stream |
| Chạy song song | Số worker, cách chia stream, cấu hình scheduler |
| Compiler/runtime | Phiên bản, flags, thư viện |
| Máy chạy | CPU, RAM, GPU, ổ đĩa, hệ điều hành |
| Môi trường | Container/VM, biến môi trường, giới hạn tài nguyên |
| Đo lường | Đồng hồ, warm-up, repetitions, timeout |
| Kết quả | Log thô, exit code, thời gian, bộ nhớ và chất lượng nghiệm |

Một file cấu hình máy chạy có thể thay đổi theo thời gian; vì vậy nên lưu snapshot hoặc mô tả đủ phiên bản cần thiết.

## 21. Ví dụ: thiết kế thí nghiệm cho thuật toán ngẫu nhiên

Giả sử cần so sánh hai thuật toán tìm đường trên đồ thị có bước chọn cạnh ngẫu nhiên.

Thiết kế:

1. Xác định các nhóm instance theo số đỉnh, số cạnh và mật độ.
2. Chọn trước tập instance và lưu checksum.
3. Chọn 30 seed cho mỗi instance.
4. Chạy A và B trên cùng cặp instance/seed nếu CRN có ý nghĩa.
5. Ngẫu nhiên hóa thứ tự A/B trong từng block.
6. Thực hiện warm-up theo quy tắc cố định.
7. Ghi thời gian, bộ nhớ, số bước, chất lượng đường và trạng thái thành công.
8. Lặp theo số seed đã định trước.
9. Báo median, mean, P95, độ lệch chuẩn hoặc khoảng tin cậy phù hợp.
10. Lưu log và cấu hình để chạy lại từng trường hợp.

Nếu A có thời gian trung bình thấp hơn B nhưng P95 cao hơn đáng kể, kết luận cần phản ánh cả mức điển hình và tail latency. Nếu chất lượng nghiệm A biến thiên lớn giữa seed, cần báo phân phối chất lượng thay vì chỉ giá trị tốt nhất.

## 22. Kiểm tra tính đúng đắn trước khi đo hiệu năng

Một benchmark chỉ có ý nghĩa nếu thuật toán trả kết quả hợp lệ. Trước khi ghi thời gian:

- Kiểm tra kết quả có thỏa ràng buộc.
- So sánh với lời giải chính xác trên instance nhỏ.
- Dùng property-based tests hoặc invariant khi phù hợp.
- Kiểm tra các trường hợp biên.
- Ghi riêng lần chạy thất bại, timeout hoặc trả kết quả không hợp lệ.

Không được loại các lần chạy thất bại khỏi báo cáo mà không nói rõ. Nếu thuật toán có xác suất thất bại, xác suất đó là một chỉ số chất lượng cần đo hoặc chứng minh.

## 23. Outlier và lần chạy bất thường

Outlier có thể do:

- GC hoặc page fault.
- Tiến trình nền chiếm CPU.
- Cache miss hoặc I/O chậm.
- Một seed tạo instance nội bộ khó.
- Lỗi cấu hình hoặc lỗi đo.

Không nên xóa outlier chỉ vì nó làm kết quả xấu. Trước khi loại, cần:

1. Xác định nguyên nhân có bằng chứng.
2. Đặt quy tắc loại trước khi phân tích kết quả nếu có thể.
3. Lưu dữ liệu thô và ghi lại lần bị loại.
4. Báo thống kê có và không có các điểm đó nếu ảnh hưởng đáng kể.

Nếu outlier là một phần của phân phối hiệu năng thực tế, nó cần được giữ lại khi mục tiêu là đánh giá độ tin cậy hoặc tail latency.

## 24. Nhiều lần chạy và kiểm định giả thuyết

Khi so sánh A và B, có thể kiểm tra giả thuyết:

- \(H_0\): không có khác biệt theo đại lượng được định nghĩa.
- \(H_1\): có khác biệt.

Với paired design, có thể phân tích dãy chênh lệch \(D_i=A_i-B_i\). Nếu điều kiện phân phối phù hợp, dùng paired t-test; nếu không, cân nhắc kiểm định phi tham số hoặc bootstrap.

Giá trị p không đo độ lớn tác động và không chứng minh một thuật toán tốt hơn trên mọi instance. Cần báo effect size, khoảng tin cậy và phạm vi dữ liệu.

Nếu thử nhiều thuật toán, nhiều cấu hình hoặc nhiều chỉ số rồi chỉ báo so sánh tốt nhất, nguy cơ false positive tăng. Nên xác định trước câu hỏi chính, hoặc điều chỉnh cho multiple comparisons khi thực hiện nhiều kiểm định.

## 25. Timeout và dữ liệu bị kiểm duyệt

Nếu một lần chạy bị dừng sau timeout \(T_{\max}\), ta không biết thời gian hoàn tất thực tế; chỉ biết:

\[
T_{\mathrm{run}}>T_{\max}.
\]

Đây là quan sát bị kiểm duyệt phải được ghi nhận, không được thay bằng thời gian timeout rồi xem như một lần hoàn tất chính xác.

Khi báo benchmark:

- Ghi số lần hoàn tất và số lần timeout.
- Nêu timeout cho từng cấu hình.
- Không tính objective của lần chạy chưa có nghiệm như nghiệm hợp lệ.
- Dùng phương pháp thống kê phù hợp nếu phân tích thời gian đến sự kiện.

Nếu chỉ tính trung bình trên các lần hoàn tất, thuật toán có nhiều timeout có thể trông nhanh giả tạo. Cần báo tỷ lệ hoàn tất cùng thời gian có điều kiện.

## 26. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ chạy một lần | Không ước lượng được biến thiên | Lặp theo thiết kế đã định |
| Chỉ ghi seed | Không đủ để tái tạo PRNG, mã và môi trường | Lưu PRNG, phiên bản, stream, cấu hình và dữ liệu |
| Chọn seed tốt nhất sau khi xem kết quả | Tạo selection bias | Định trước seed hoặc báo rõ ngân sách best-of-k |
| Dùng cùng seed rồi kết luận các lần độc lập | Các lần có thể tương quan | Phân biệt paired và independent replications |
| Luôn chạy A trước B | Cache và tải máy có thể thiên lệch | Ngẫu nhiên hóa hoặc cân bằng thứ tự |
| Bỏ warm-up không nhất quán | Lần đầu có thêm chi phí khởi tạo/JIT | Nêu và chuẩn hóa warm-up |
| Chỉ báo mean | Có thể che tail và outlier | Báo median, phân vị và độ phân tán |
| Xóa outlier tùy ý | Làm thay đổi kết luận | Có quy tắc, lý do và giữ log thô |
| Không lưu seed con trong chương trình song song | Không biết worker đã dùng stream nào | Lưu quy tắc cấp stream và định danh worker |
| Gọi benchmark là chứng minh worst-case | Tập thử không bao phủ mọi instance | Tách thực nghiệm khỏi bảo đảm lý thuyết |
| Bỏ timeout và lần chạy lỗi | Làm thiên lệch thống kê | Báo tỷ lệ hoàn tất và dữ liệu kiểm duyệt |
| Dừng khi p-value vừa đủ nhỏ | Gây sai lệch do optional stopping | Định trước kế hoạch phân tích hoặc dùng phương pháp tuần tự phù hợp |

## 27. Quy trình thiết kế thí nghiệm có thể tái hiện

1. **Nêu câu hỏi.** Đo thời gian, throughput, chất lượng nghiệm, độ ổn định hay xác suất thất bại?
2. **Chọn đơn vị thử.** Instance, seed, worker, block hay một lần chạy hoàn chỉnh?
3. **Chọn dữ liệu.** Nêu nguồn, kích thước, phân phối và checksum.
4. **Chọn PRNG.** Ghi tên, phiên bản, seed và cách tạo stream.
5. **Lập danh sách seed.** Chọn trước số seed và quy tắc sinh; lưu đầy đủ.
6. **Chọn thiết kế lặp.** Independent, paired hoặc common random numbers; giải thích vì sao.
7. **Kiểm soát môi trường.** Warm-up, cache, thứ tự chạy, tải hệ thống, CPU và runtime.
8. **Định trước chỉ số.** Mean, median, phân vị, CI, gap, throughput hoặc memory.
9. **Định trước quy tắc dừng.** Số lần chạy, timeout và điều kiện loại dữ liệu.
10. **Kiểm tra tính đúng đắn.** Xác minh nghiệm và ghi lần thất bại.
11. **Lưu dữ liệu thô.** Ghi từng seed, từng lần chạy và mọi cấu hình.
12. **Phân tích và công bố.** Báo thống kê, giới hạn, mã và hướng dẫn tái hiện.

## 28. Bài tập tự kiểm tra

### Bài 1

Một thuật toán ngẫu nhiên chạy 20 lần trên cùng một instance với 20 seed. Có bao nhiêu instance?

**Đáp án:** Một instance và 20 lần chạy. Các seed tạo replication để đo biến thiên nội tại trên instance đó.

### Bài 2

Vì sao cùng seed chưa đủ để tái hiện kết quả?

**Đáp án:** Cần biết PRNG, phiên bản, cách khởi tạo stream, thứ tự gọi, mã, dữ liệu, cấu hình và môi trường; chương trình song song còn phụ thuộc cách gán stream và lịch thực thi.

### Bài 3

Paired experiment có lợi gì khi so sánh hai thuật toán?

**Đáp án:** Ghép kết quả trên cùng instance/điều kiện giúp loại bớt biến thiên chung và phân tích trực tiếp chênh lệch theo cặp.

### Bài 4

Common random numbers giảm phương sai của hiệu khi nào?

**Đáp án:** Khi hai phép đo được ghép có covariance dương; phương sai hiệu có số hạng \(-2\operatorname{Cov}(X_A,X_B)\).

### Bài 5

Vì sao không nên chỉ báo thời gian tốt nhất trong 100 lần chạy?

**Đáp án:** Giá trị tốt nhất không mô tả hiệu năng điển hình và có thể tạo selection bias; cần báo phân phối hoặc thống kê phù hợp với mục tiêu.

### Bài 6

Một lần chạy timeout sau 60 giây. Có thể xem thời gian hoàn tất chính xác là 60 giây không?

**Đáp án:** Không. Chỉ biết thời gian hoàn tất lớn hơn 60 giây; đây là quan sát bị kiểm duyệt.

### Bài 7

Repeatability và reproducibility luôn có cùng định nghĩa trong mọi ngành không?

**Đáp án:** Không. Quy ước khác nhau giữa lĩnh vực; báo cáo nên mô tả rõ ai chạy lại, dùng mã/dữ liệu/môi trường nào và mức tương đồng mong đợi.

## 29. Kết luận

Lặp thí nghiệm giúp ước lượng biến thiên và tránh kết luận từ một lần chạy may mắn. Seed cho phép tái tạo chuỗi giả ngẫu nhiên trong điều kiện xác định, nhưng cần lưu cả PRNG, phiên bản, stream, mã, dữ liệu và môi trường. Independent replications phù hợp để ước lượng phân phối; paired experiments và common random numbers có thể giảm nhiễu khi so sánh hai thuật toán nếu cách ghép có ý nghĩa.

Một benchmark đáng tin cậy cần kiểm soát warm-up, cache, tải hệ thống và thứ tự chạy; định trước số lần lặp, seed, timeout và chỉ số thống kê; lưu cả kết quả thất bại và dữ liệu thô. Trung bình, trung vị, phân vị và khoảng tin cậy trả lời các câu hỏi khác nhau, nên cần chọn theo mục tiêu. Cuối cùng, tái hiện kết quả đòi hỏi hồ sơ đầy đủ về mã, dữ liệu, cấu hình, phiên bản và quy trình. Khi tách rõ hiệu năng quan sát khỏi bảo đảm lý thuyết, kết quả thực nghiệm trở nên minh bạch và có thể kiểm tra lại.
