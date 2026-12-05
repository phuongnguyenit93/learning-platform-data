# Trình bày môi trường, số mẫu, sai số và những giả định chưa kiểm chứng

Một kết quả benchmark chỉ có ý nghĩa khi người đọc biết nó được tạo ra trong điều kiện nào, dựa trên bao nhiêu mẫu, biến động ra sao và những giả định nào vẫn chưa được kiểm chứng. Một câu như “thuật toán A nhanh hơn B 18%” chưa đủ để đánh giá nếu không biết CPU, runtime, dữ liệu, số lần chạy, cách tổng hợp thời gian và độ bất định của phép đo.

Phân tích thực nghiệm bổ sung bằng chứng cho mô hình lý thuyết về thời gian, bộ nhớ, I/O và khả năng mở rộng. Nó không thay thế chứng minh độ phức tạp. Kết quả đo luôn gắn với một môi trường, một workload và một quy trình cụ thể; trình bày đầy đủ các yếu tố đó giúp người khác tái lập, phát hiện thiên lệch và xác định phạm vi mà kết luận có thể áp dụng.

Bài học này hướng dẫn cách lập báo cáo thực nghiệm có thể kiểm tra: mô tả môi trường, xác định đơn vị mẫu và số lần lặp, lượng hóa sai số, trình bày giả định chưa kiểm chứng và tách kết quả quan sát khỏi diễn giải. Các nguyên tắc áp dụng cho benchmark thuật toán tuần tự, song song, xử lý I/O và hệ thống có trạng thái runtime phức tạp.

Bài học thuộc chương **Phân tích thực nghiệm** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập danh mục môi trường phần cứng, hệ điều hành, runtime, compiler và cấu hình chạy.
- Phân biệt một mẫu phép đo, một lần chạy độc lập và một đơn vị workload.
- Chọn số lần lặp phù hợp với mức biến động và độ chính xác mong muốn.
- Phân biệt sai số ngẫu nhiên, sai số hệ thống, độ phân tán và độ bất định.
- Trình bày trung vị, phân vị, độ lệch chuẩn và khoảng tin cậy đúng ngữ cảnh.
- Phân biệt ý nghĩa thống kê với ý nghĩa thực tiễn.
- Ghi rõ giả định đã kiểm chứng, giả định chưa kiểm chứng và giới hạn của kết luận.
- Viết báo cáo benchmark đủ thông tin để người khác tái lập.

## 1. Vì sao kết quả thực nghiệm cần ngữ cảnh?

Thời gian chạy không phải một hằng số chỉ phụ thuộc vào mã nguồn. Nó phụ thuộc đầu vào, phần cứng, hệ điều hành, compiler, runtime, cấu hình, trạng thái cache, tải nền và cách đo. Thay đổi một yếu tố có thể làm kết quả khác đi dù thuật toán không đổi.

Ví dụ, hai báo cáo cùng đo phép sắp xếp một triệu số nguyên có thể khác nhau vì:

- Một máy dùng CPU có nhiều cache hơn hoặc xung nhịp khác.
- Một bản build bật tối ưu hóa, bản còn lại chạy chế độ debug.
- Runtime của một phép đo đã warm-up và phép đo kia mới khởi động.
- Một lần chạy đọc dữ liệu từ RAM, lần khác phải đọc từ SSD.
- Một phép đo tính cả thời gian tạo dữ liệu, phép đo kia chỉ tính phần sắp xếp.
- Một tiến trình bị tác vụ nền chiếm CPU hoặc bộ nhớ.

Nếu không ghi lại điều kiện, người đọc không biết khác biệt đến từ thuật toán hay môi trường. Một báo cáo tốt phải trả lời ba câu hỏi: **đã đo cái gì, đo trong điều kiện nào, và mức chắc chắn của kết quả là bao nhiêu?**

### 1.1. Kết quả đo và mô hình lý thuyết

Phân tích tiệm cận mô tả tốc độ tăng khi kích thước đầu vào tăng, thường bỏ qua hệ số hằng và chi tiết phần cứng. Benchmark đo chi phí thực tế ở các kích thước hữu hạn trên một nền tảng cụ thể.

Hai góc nhìn bổ sung cho nhau:

- Lý thuyết giúp dự đoán xu hướng theo n và giải thích cấu trúc chi phí.
- Thực nghiệm cho biết hệ số hằng, chi phí cấp phát, cache, I/O và các hiệu ứng của triển khai.

Một thuật toán O(n log n) có thể chậm hơn thuật toán O(n²) ở đầu vào nhỏ do hệ số hằng và overhead. Nhưng một vài phép đo ở n nhỏ không chứng minh thuật toán bậc hai sẽ tiếp tục nhanh hơn khi n tăng.

### 1.2. Kết luận phải giới hạn theo phạm vi đo

Nếu đo trên một CPU, một hệ điều hành và một tập dữ liệu, kết luận trực tiếp chỉ áp dụng cho điều kiện đó. Có thể đề xuất rằng kết quả có khả năng khái quát sang hệ thống tương tự, nhưng cần nói rõ đây là giả thuyết và cần kiểm chứng thêm.

Không nên viết “A luôn nhanh hơn B” nếu chỉ đo một workload hoặc một máy. Có thể viết “trong cấu hình và workload đã mô tả, A có trung vị thời gian thấp hơn B; các lần chạy cho thấy ...”.

## 2. Mô tả môi trường thực nghiệm

Môi trường cần được mô tả đủ chi tiết để người khác tái tạo các điều kiện có ảnh hưởng đến kết quả. Không phải báo cáo nào cũng cần liệt kê mọi linh kiện, nhưng các yếu tố có khả năng tác động đến phép đo phải được ghi lại.

### 2.1. Phần cứng

Thông tin thường cần có:

- Model CPU, kiến trúc và số lõi vật lý/luồng logic.
- Số socket và cấu hình NUMA nếu có.
- Dung lượng RAM, loại bộ nhớ và tốc độ nếu liên quan.
- Thiết bị lưu trữ và loại kết nối nếu đo I/O.
- GPU hoặc accelerator nếu thuật toán sử dụng.
- Giới hạn công suất, chế độ nguồn và điều kiện nhiệt nếu có ảnh hưởng.

Với thuật toán nhạy cache, có thể ghi thêm dung lượng các tầng cache và kích thước cache line. Với thuật toán song song, số lõi khả dụng và cách phân bố luồng đặc biệt quan trọng.

### 2.2. Hệ điều hành và cấu hình hệ thống

Ghi phiên bản hệ điều hành, kernel, kiến trúc 64-bit/32-bit, chính sách lập lịch nếu đã thay đổi, CPU affinity, memory policy và các giới hạn tài nguyên như container quota.

Một container có thể nhìn thấy nhiều CPU logic nhưng chỉ được cấp quota tương đương một phần lõi. Nếu chỉ ghi số CPU của máy chủ, người đọc có thể hiểu sai tài nguyên thực sự mà benchmark được phép dùng.

Nếu có thay đổi governor, pin CPU, tắt dịch vụ nền hoặc cô lập lõi, hãy ghi rõ. Không cần khẳng định một cấu hình là tối ưu; mục tiêu là làm cho điều kiện đo minh bạch.

### 2.3. Compiler, runtime và thư viện

Nêu:

- Tên và phiên bản compiler hoặc interpreter.
- Cờ tối ưu hóa, chế độ debug/release và target architecture.
- Phiên bản runtime, VM, JIT hoặc garbage collector.
- Phiên bản thư viện phụ thuộc quan trọng.
- Cấu hình heap, thread pool, GC và số luồng.
- Các biến môi trường có thể ảnh hưởng thực thi.

Một bản build release và một bản build debug có thể khác rất lớn. So sánh chúng như hai thuật toán là không công bằng nếu mục tiêu là đánh giá chất lượng thuật toán.

### 2.4. Mã nguồn và quy trình build

Báo cáo nên chỉ ra commit, tag hoặc mã định danh phiên bản của mã nguồn, cùng lệnh build và cấu hình. Nếu mã nguồn thay đổi giữa các lần đo, phải ghi rõ thay đổi nào được đưa vào.

Có thể dùng hash commit hoặc checksum của artifact để nhận diện chính xác phiên bản đã đo. Nếu build phụ thuộc thư viện ngoài, cần khóa phiên bản hoặc lưu manifest.

### 2.5. Môi trường dữ liệu

Mô tả dữ liệu đầu vào gồm:

- Kích thước n và cách định nghĩa n.
- Kiểu dữ liệu, miền giá trị và định dạng lưu trữ.
- Phân bố hoặc cấu trúc đầu vào: ngẫu nhiên, đã sắp xếp, lệch, thưa, dày.
- Seed sinh dữ liệu nếu có yếu tố ngẫu nhiên.
- Dữ liệu nằm trong RAM, page cache hay phải đọc từ thiết bị lưu trữ.
- Cách chuẩn bị, nạp, parse và xác thực dữ liệu.

Nếu thuật toán có trường hợp tốt/xấu theo thứ tự dữ liệu, chỉ báo cáo kích thước n là chưa đủ. Cần mô tả đặc điểm đầu vào quyết định đường chạy.

### 2.6. Bảng mô tả môi trường

| Nhóm | Trường nên ghi | Ví dụ định dạng |
| --- | --- | --- |
| Phần cứng | CPU, lõi, RAM, NUMA | Model CPU; 8 lõi; 32 GB; 2 node |
| Hệ điều hành | OS, kernel, kiến trúc | Linux; kernel version; x86-64 |
| Build | Compiler, cờ tối ưu, commit | Compiler version; `-O2`; commit hash |
| Runtime | VM/JIT/GC/heap | Runtime version; GC mode; heap limit |
| Luồng | Số worker, affinity | 1/4/8 worker; pinning policy |
| Dữ liệu | n, phân bố, seed | n=10^6; uniform; seed=... |
| I/O | Thiết bị, cache, block | NVMe; cold/warm page cache; block size |

Các giá trị trong bảng chỉ là ví dụ về cách ghi. Báo cáo thật phải dùng thông tin đã quan sát hoặc đo được, không điền theo phỏng đoán.

## 3. Đơn vị mẫu và số lần lặp

Một trong những lỗi phổ biến nhất là ghi “chạy 100 lần” mà không nói 100 lần đó là gì. Đơn vị mẫu có thể là một thao tác, một batch, một tiến trình mới hoặc một lần chạy độc lập toàn bộ workload. Các đơn vị này không thể thay thế lẫn nhau.

### 3.1. Một phép đo, một lần chạy và một lần lặp độc lập

Phân biệt ba cấp:

- **Quan sát (observation):** một giá trị được ghi, chẳng hạn latency của một yêu cầu.
- **Lần chạy (run):** một phiên thực thi benchmark với một cấu hình và workload cụ thể.
- **Lặp độc lập (independent repetition):** một lần chạy mới được khởi tạo theo quy trình đã định, có thể gồm tiến trình mới, trạng thái heap mới và dữ liệu được chuẩn bị lại.

Một lần chạy có thể tạo hàng triệu quan sát nhưng chúng thường chịu chung trạng thái CPU, heap, cache và tải hệ thống. Không được xem hàng triệu yêu cầu trong cùng một phiên là hàng triệu lần chạy độc lập.

Nếu mục tiêu là latency của yêu cầu trong dịch vụ đang chạy, quan sát từng yêu cầu có ý nghĩa. Nếu mục tiêu là khả năng tái lập kết quả benchmark giữa các phiên, số lần chạy độc lập mới là đơn vị quan trọng.

### 3.2. Pseudoreplication

Pseudoreplication xảy ra khi nhiều quan sát phụ thuộc nhau bị xem như các mẫu độc lập. Ví dụ, đo 10.000 vòng lặp liên tiếp trong một tiến trình rồi tính khoảng tin cậy như thể đó là 10.000 thí nghiệm độc lập sẽ làm độ bất định có vẻ nhỏ giả tạo.

Các quan sát gần nhau có thể tương quan vì cùng cache, cùng JIT state, cùng GC cycle hoặc cùng tải nền. Cách xử lý có thể là:

- Tổng hợp thành một thống kê cho mỗi lần chạy độc lập.
- Dùng thiết kế block hoặc mô hình thống kê có xét cấu trúc phụ thuộc.
- Tách các phiên chạy theo thời gian hoặc khởi động lại tiến trình khi phù hợp.

Đơn vị phân tích phải khớp với cách thu thập mẫu và câu hỏi nghiên cứu.

### 3.3. Số lần lặp không có một con số đúng cho mọi benchmark

Chạy quá ít lần khiến kết quả nhạy với nhiễu. Chạy rất nhiều lần có thể tốn thời gian mà không cải thiện nhiều nếu sai số hệ thống đang chi phối.

Số mẫu nên được quyết định dựa trên:

- Mức biến động quan sát được trong thử nghiệm thăm dò.
- Mức chênh lệch nhỏ nhất có ý nghĩa thực tiễn cần phát hiện.
- Độ tin cậy mong muốn của khoảng ước lượng.
- Chi phí một lần chạy và tổng ngân sách thí nghiệm.
- Mức độc lập giữa các mẫu.

Có thể bắt đầu bằng một pilot nhỏ để ước lượng độ lệch chuẩn hoặc độ phân tán, sau đó xác định số lần lặp cho thí nghiệm chính. Không nên dừng lấy mẫu ngay khi kết quả vừa đạt mức ý nghĩa mong muốn mà không có quy tắc dừng được xác định trước.

### 3.4. Ước lượng số mẫu cho trung bình

Nếu mục tiêu là ước lượng trung bình với sai số biên E, độ lệch chuẩn σ đã biết hoặc được ước lượng đủ tin cậy, và các mẫu độc lập gần phân phối chuẩn, một công thức lập kế hoạch gần đúng là:

~~~text
n ≈ (z * sigma / E)^2
~~~

Trong đó z là phân vị chuẩn tương ứng với mức tin cậy hai phía, σ là độ lệch chuẩn và E là nửa độ rộng khoảng tin cậy mong muốn. Nếu σ chưa biết, dùng pilot để ước lượng và cập nhật kế hoạch; với mẫu nhỏ cần dùng phân phối t hoặc phương pháp phù hợp.

Công thức này không sửa được pseudoreplication, sai số hệ thống hoặc workload không đại diện. Nó chỉ hỗ trợ lập kế hoạch dưới các giả định thống kê đã nêu.

### 3.5. Ví dụ về số mẫu

Một pilot gồm 12 lần chạy độc lập cho độ lệch chuẩn thời gian khoảng 4 ms. Ta muốn ước lượng trung bình với sai số biên khoảng 2 ms ở mức tin cậy 95%. Dùng z xấp xỉ 1,96 để lập kế hoạch ban đầu:

~~~text
n ≈ (1.96 * 4 / 2)^2
  ≈ 15.37
~~~

Ta cần khoảng 16 mẫu theo xấp xỉ này; trong thực tế nên dự phòng thêm vì σ chỉ là ước lượng từ pilot và mẫu nhỏ có thể cần hệ số t lớn hơn. Nếu dữ liệu lệch mạnh hoặc có outlier, cần cân nhắc median, bootstrap hoặc mô hình khác thay vì áp dụng máy móc công thức trung bình.

### 3.6. Đo nhiều kích thước đầu vào

Khi nghiên cứu xu hướng theo n, mỗi kích thước cần đủ mẫu để đánh giá biến động. Không nên lấy một mẫu ở n nhỏ, mười mẫu ở n vừa và một mẫu ở n lớn rồi so sánh mà không giải thích.

Chọn các kích thước thể hiện vùng quan tâm: dữ liệu vừa cache, vượt cache, vừa RAM, vượt RAM hoặc các mốc mà thuật toán đổi hành vi. Nếu số lượng kích thước lớn, có thể dùng thiết kế thăm dò trước rồi tập trung mẫu ở các vùng có thay đổi đáng kể.

## 4. Warm-up, thứ tự chạy và thiết kế so sánh

Trạng thái trước khi đo ảnh hưởng đến kết quả. Thiết kế thứ tự chạy giúp giảm nguy cơ một thuật toán luôn được đo trong điều kiện thuận lợi hơn.

### 4.1. Cold-start và steady-state

Cold-start đo chi phí từ trạng thái tiến trình mới, bao gồm nạp thư viện, khởi tạo runtime, biên dịch JIT ban đầu hoặc tạo cấu trúc dữ liệu cần thiết. Steady-state đo khi hệ thống đã hoạt động ổn định hơn.

Đây là hai câu hỏi khác nhau. Một dịch vụ chạy liên tục có thể quan tâm steady-state throughput và tail latency; một công cụ CLI chạy một lần có thể quan tâm tổng cold-start time.

Không được loại bỏ warm-up khỏi báo cáo nếu nó có ảnh hưởng. Hãy nêu số vòng warm-up, điều kiện kết thúc warm-up và liệu warm-up có chạy cùng workload với phép đo hay không.

### 4.2. Paired design

Nếu so sánh A và B trên cùng workload, có thể dùng thiết kế ghép cặp: mỗi cặp chạy trên cùng đầu vào hoặc seed, trong điều kiện gần nhau, rồi tính chênh lệch trong cặp.

~~~text
for each seed in planned_seeds:
    measure A on seed
    measure B on same seed
    record paired_difference(A, B)
~~~

Thiết kế ghép cặp giúp giảm ảnh hưởng của độ khó khác nhau giữa các đầu vào. Tuy nhiên, thứ tự A rồi B có thể gây bias do cache, nhiệt hoặc trạng thái runtime; nên luân phiên hoặc ngẫu nhiên hóa thứ tự trong từng cặp.

### 4.3. Randomized order và blocking

Randomize order giúp tránh một phiên bản luôn chạy đầu tiên hoặc cuối cùng. Blocking gom các lần đo gần nhau về điều kiện môi trường tương tự, rồi so sánh trong block.

Ví dụ, mỗi block chạy cả A và B, nhưng thứ tự trong block được đảo ngẫu nhiên. Nếu nhiệt độ hoặc tải nền trôi theo thời gian, blocking giúp giảm ảnh hưởng của xu hướng đó.

### 4.4. Carry-over effects

Một lần chạy có thể ảnh hưởng lần chạy kế tiếp: heap còn nóng, cache còn dữ liệu, file nằm trong page cache, GC vừa thu gom, CPU còn nóng hoặc allocator giữ vùng nhớ.

Nếu không thể reset trạng thái, hãy dùng cùng quy trình giữa các phiên bản, ghi nhận thứ tự và cân nhắc khoảng nghỉ hoặc tái khởi động. Khoảng nghỉ không tự đảm bảo mọi trạng thái đã trở về ban đầu; cần xác định trạng thái nào thực sự được reset.

### 4.5. Benchmark nhiều phiên bản

Khi có nhiều biến thể, tránh chỉ chạy theo thứ tự A, B, C trong mọi vòng. Có thể dùng thứ tự ngẫu nhiên có seed, Latin square hoặc block cân bằng để mỗi phiên bản xuất hiện ở nhiều vị trí.

Nếu số phiên bản lớn, cần kiểm soát vấn đề so sánh nhiều cặp. Càng thử nhiều biến thể, xác suất tìm thấy một khác biệt “có ý nghĩa” chỉ do ngẫu nhiên càng tăng.

## 5. Các loại sai số và độ bất định

Sai số là chênh lệch giữa kết quả đo và đại lượng mà ta muốn biết. Trong thực nghiệm thuật toán, cần phân biệt ít nhất sai số ngẫu nhiên và sai số hệ thống.

### 5.1. Sai số ngẫu nhiên

Sai số ngẫu nhiên làm kết quả dao động giữa các lần đo. Nguồn có thể gồm:

- Scheduler chuyển luồng hoặc tiến trình.
- Tác vụ nền cạnh tranh CPU, RAM hoặc I/O.
- GC xảy ra ở thời điểm khác nhau.
- Tần số CPU và nhiệt độ thay đổi.
- Nhiễu từ mạng hoặc thiết bị lưu trữ.

Lặp lại và thống kê giúp ước lượng độ phân tán do các nguồn này. Tuy nhiên, lặp lại nhiều không loại bỏ được sai số hệ thống.

### 5.2. Sai số hệ thống

Sai số hệ thống làm kết quả lệch theo một hướng hoặc theo một quy luật ổn định. Ví dụ:

- Timer có độ phân giải thấp hoặc không đơn điệu.
- Benchmark luôn đo A với cache nóng và B với cache lạnh.
- Một phiên bản được build tối ưu, phiên bản kia không.
- Đoạn setup vô tình nằm trong thời gian của một thuật toán.
- Bộ đếm thời gian có overhead đáng kể so với thao tác được đo.

Tăng số mẫu không làm sai số hệ thống biến mất. Cần hiệu chuẩn, thiết kế lại phép đo hoặc ghi rõ giới hạn.

### 5.3. Độ phân giải và overhead của đồng hồ

Nếu thao tác chỉ mất vài nano giây nhưng đồng hồ đo có overhead hoặc độ phân giải lớn hơn, phép đo từng thao tác không đáng tin. Có thể đo một batch đủ lớn rồi chia cho số thao tác, đồng thời kiểm tra overhead của harness.

Dùng đồng hồ monotonic cho thời lượng vì đồng hồ lịch có thể bị điều chỉnh. Tránh đo bằng timestamp wall-clock nếu hệ thống có thể đồng bộ thời gian trong lúc chạy.

### 5.4. Độ chính xác, độ chụm và độ đúng

- **Độ chụm (precision):** các phép đo lặp lại gần nhau đến mức nào.
- **Độ đúng (accuracy):** kết quả gần đại lượng thật hoặc chuẩn tham chiếu đến mức nào.
- **Độ phân giải (resolution):** thay đổi nhỏ nhất mà công cụ đo có thể phân biệt.

Một timer có thể cho các mẫu rất ổn định nhưng luôn lệch do overhead; khi đó độ chụm cao không đồng nghĩa độ đúng cao.

### 5.5. Độ bất định của phép đo

Độ bất định mô tả phạm vi giá trị hợp lý của đại lượng cần ước lượng, dựa trên dữ liệu và mô hình đo. Một kết quả nên được trình bày kèm khoảng tin cậy hoặc khoảng bất định thích hợp, thay vì chỉ một con số thập phân.

Khoảng tin cậy 95% theo cách diễn giải tần suất có nghĩa là quy trình tạo khoảng, nếu lặp lại nhiều lần dưới giả định mô hình đúng, sẽ bao phủ tham số thật trong khoảng 95% các lần. Nó không có nghĩa xác suất tham số cố định nằm trong khoảng cụ thể đã tính là 95% theo cách diễn giải đó.

## 6. Thống kê mô tả và khoảng tin cậy

Chọn thống kê theo phân bố và câu hỏi. Không có một con số tóm tắt phù hợp cho mọi dữ liệu benchmark.

### 6.1. Trung bình và độ lệch chuẩn

Với các mẫu x₁,...,xₙ, trung bình mẫu là:

~~~text
mean = (x1 + x2 + ... + xn) / n
~~~

Độ lệch chuẩn mẫu mô tả mức phân tán quanh trung bình. Mean hữu ích khi đại lượng quan tâm là kỳ vọng và phân bố không quá lệch hoặc khi dùng phương pháp suy luận phù hợp.

Nếu dữ liệu latency có đuôi dài, vài pause lớn có thể kéo mean lên. Hãy báo thêm median và phân vị cao.

### 6.2. Median và percentile

Median là phân vị 50%. p95 là giá trị mà khoảng 95% quan sát không vượt quá nó theo định nghĩa percentile được dùng. Các phân vị phù hợp để mô tả tail latency.

Phân vị cao cần đủ mẫu. Với chỉ 20 quan sát, p99 gần như không có ý nghĩa ổn định; không nên báo nhiều chữ số chính xác cho phân vị mà dữ liệu không hỗ trợ.

Khi so sánh percentile, phải dùng cùng phương pháp nội suy hoặc định nghĩa percentile trong công cụ phân tích.

### 6.3. Khoảng tin cậy cho trung bình

Nếu các lần chạy độc lập gần phân phối chuẩn hoặc số mẫu đủ lớn theo điều kiện thích hợp, khoảng tin cậy cho trung bình có dạng:

~~~text
mean ± t_(n-1, 1-alpha/2) * s / sqrt(n)
~~~

Trong đó s là độ lệch chuẩn mẫu và t là phân vị của phân phối t Student. Với n lớn, t có thể gần z của phân phối chuẩn.

Cần nêu số mẫu n, mức tin cậy, phương pháp tính và đơn vị. Nếu mẫu phụ thuộc mạnh, phân bố lệch hoặc có ngoại lệ nặng, công thức đơn giản có thể không phù hợp.

### 6.4. Bootstrap cho median hoặc thống kê phức tạp

Bootstrap lấy mẫu lại có hoàn lại từ dữ liệu quan sát để ước lượng phân bố của một thống kê như median, percentile hoặc chênh lệch ghép cặp.

Quy trình khái quát:

1. Lấy một mẫu bootstrap cùng kích thước từ các đơn vị mẫu độc lập.
2. Tính thống kê cần quan tâm.
3. Lặp nhiều lần với seed được ghi lại.
4. Dùng các phân vị của phân bố bootstrap để tạo khoảng theo phương pháp đã chọn.

Nếu dữ liệu có cấu trúc nhóm hoặc phụ thuộc theo lần chạy, phải bootstrap theo đúng đơn vị độc lập (ví dụ resample các run, không resample từng request như thể độc lập). Bootstrap không khắc phục dữ liệu thiên lệch hoặc thiết kế thí nghiệm sai.

### 6.5. Sai số chuẩn và độ lệch chuẩn

Độ lệch chuẩn mô tả phân tán của dữ liệu. Sai số chuẩn của trung bình mô tả độ bất định của ước lượng trung bình và trong trường hợp độc lập có dạng s/√n.

Khi tăng n, sai số chuẩn thường giảm nhưng độ lệch chuẩn của từng lần chạy không nhất thiết giảm. Không nên ghi “độ lệch chuẩn của kết quả trung bình” khi thực chất đang báo sai số chuẩn.

### 6.6. Báo số chữ số có ý nghĩa

Không nên báo 12 chữ số thập phân khi timer, độ biến động và số mẫu chỉ hỗ trợ độ chính xác vài phần trăm. Làm tròn nhất quán với độ bất định giúp tránh tạo cảm giác chính xác giả.


## 7. So sánh hai thuật toán và ý nghĩa của khác biệt

Khi so sánh A và B, câu hỏi không chỉ là “khác biệt có xuất hiện trong mẫu không?” mà còn là “khác biệt có đủ lớn để quan trọng trong ứng dụng không?”.

### 7.1. Chênh lệch tuyệt đối và tương đối

Nếu thời gian của A là t_A và của B là t_B, chênh lệch tuyệt đối có thể viết:

~~~text
delta = t_B - t_A
~~~

Nếu muốn diễn tả A nhanh hơn B bao nhiêu phần trăm theo thời gian B làm mốc:

~~~text
improvement_percent = (t_B - t_A) / t_B * 100%
~~~

Cần ghi rõ mẫu số. “Nhanh hơn 20%” có thể bị hiểu nhầm với “thời gian giảm 20%” hoặc “throughput tăng 20%”. Speedup thường được định nghĩa t_B/t_A; phần trăm giảm thời gian là (t_B-t_A)/t_B. Hai cách diễn đạt không đồng nhất.

### 7.2. Speedup và throughput

Nếu B là baseline và A là phiên bản mới:

~~~text
speedup = time_baseline / time_new
~~~

Speedup 1,25 nghĩa là baseline mất thời gian gấp 1,25 lần phiên bản mới. Nếu mỗi thao tác có cùng khối lượng công việc, throughput có thể tăng theo tỷ lệ tương ứng; trong hệ thống bị giới hạn bởi tải hoặc độ trễ, không nên suy ra trực tiếp mà không đo.

### 7.3. Ý nghĩa thống kê và ý nghĩa thực tiễn

Một khác biệt nhỏ có thể trở nên “có ý nghĩa thống kê” khi số mẫu rất lớn, nhưng lại không đáng kể về mặt vận hành. Ngược lại, một cải thiện lớn có thể có khoảng tin cậy rộng nếu mẫu ít và biến động cao.

Hãy báo cả:

- Ước lượng chênh lệch hoặc speedup.
- Khoảng tin cậy hoặc khoảng bất định.
- Mức cải thiện nhỏ nhất có ý nghĩa thực tiễn (nếu đã xác định).
- Chi phí đánh đổi như bộ nhớ, năng lượng, độ phức tạp triển khai hoặc tail latency.

### 7.4. Phân tích cặp ghép

Với cùng seed hoặc cùng input, tính chênh lệch trong mỗi cặp:

~~~text
d_i = time_B_i - time_A_i
~~~

Sau đó phân tích phân bố d_i. Nếu các cặp độc lập với nhau và thiết kế phù hợp, khoảng tin cậy của trung bình chênh lệch có thể phản ánh trực tiếp mức cải thiện. Nếu quan tâm tỷ lệ và thời gian dương, có thể phân tích log ratio hoặc ratio theo phương pháp phù hợp.

Không nên chỉ so mean A với mean B rồi bỏ qua cấu trúc cặp đã thu thập; ghép cặp có thể loại bỏ biến động do độ khó input chung.

### 7.5. Nhiều phép thử và multiple comparisons

Nếu thử hàng chục cấu hình, kích thước đầu vào và phiên bản rồi chỉ báo trường hợp tốt nhất, có nguy cơ chọn được kết quả nổi bật do ngẫu nhiên. Đây là vấn đề multiple comparisons và selection bias.

Cách giảm rủi ro:

- Xác định trước giả thuyết chính và chỉ số chính.
- Phân biệt phân tích xác nhận với phân tích thăm dò.
- Báo số lượng cấu hình và phép so sánh đã thử.
- Dùng điều chỉnh đa kiểm định khi phù hợp, hoặc thiết kế thí nghiệm xác nhận độc lập.
- Không chỉ công bố cấu hình thắng mà bỏ qua các cấu hình còn lại.

### 7.6. Outlier và quy tắc loại mẫu

Một mẫu rất chậm có thể do GC, context switch, page fault hoặc lỗi đo. Không được tự động xóa chỉ vì nó làm kết quả kém đẹp.

Nếu cần loại mẫu, hãy:

1. Đặt tiêu chí trước khi xem kết quả so sánh cuối cùng.
2. Ghi rõ số mẫu và lý do loại.
3. Giữ dữ liệu thô để người khác kiểm tra.
4. Báo kết quả có và không có mẫu bị loại nếu điều đó ảnh hưởng kết luận.

Nếu outlier là một phần tự nhiên của workload (ví dụ GC pause trong dịch vụ thực tế), loại nó có thể làm benchmark mất ý nghĩa.

## 8. Giả định đã kiểm chứng và giả định chưa kiểm chứng

Mọi thí nghiệm đều dựa trên giả định. Vấn đề không phải loại bỏ mọi giả định, mà là phân loại chúng và không trình bày giả định như sự thật đã được xác nhận.

### 8.1. Ba trạng thái nên phân biệt

- **Đã kiểm chứng (verified):** có phép đo, kiểm tra hoặc bằng chứng cụ thể hỗ trợ trong phạm vi đã nêu.
- **Chưa kiểm chứng (unverified):** được dùng để thiết kế hoặc diễn giải nhưng chưa có dữ liệu trực tiếp xác nhận.
- **Không áp dụng (not applicable):** yếu tố không liên quan đến cấu hình hoặc workload này, kèm lý do nếu dễ gây hiểu nhầm.

Có thể thêm trạng thái “được kiểm chứng một phần” nếu chỉ xác nhận trong một số cấu hình hoặc một phần miền đầu vào.

### 8.2. Ví dụ giả định về môi trường

| Giả định | Cách kiểm chứng | Nếu chưa kiểm chứng, cần ghi gì? |
| --- | --- | --- |
| Benchmark dùng đủ 8 lõi | Kiểm tra quota, affinity và mức sử dụng CPU | Số lõi nhìn thấy và quota chưa xác nhận |
| Dữ liệu nằm trong RAM | Kiểm tra working set, page fault và cache trạng thái | Chưa xác nhận cache nóng; phép đo có thể gồm I/O |
| JIT đã ổn định | Theo dõi compilation và thời gian qua các vòng | Số vòng warm-up và dấu hiệu chưa ổn định |
| GC không xảy ra trong vùng đo | Đối chiếu GC log hoặc counter | Chưa có trace đủ chi tiết để loại trừ GC |
| Hai bản build tương đương | So compiler flags, commit và cấu hình | Khác biệt build chưa được kiểm soát |
| Mẫu độc lập | Kiểm tra thiết kế lấy mẫu và cấu trúc run | Các quan sát trong cùng run có thể tương quan |

### 8.3. Giả định về workload

Một benchmark có thể giả định dữ liệu đại diện cho tải thực tế. Nếu chưa có dữ liệu production hoặc mô tả workload độc lập, đây chỉ là giả định.

Cần ghi:

- Nguồn tạo workload và lý do chọn phân bố.
- Tỷ lệ các trường hợp thường gặp và hiếm.
- Kích thước, độ lệch, locality và tương quan giữa các phần tử.
- Có bao gồm trường hợp xấu hoặc adversarial không.
- Dữ liệu có bị lọc hoặc tiền xử lý trước benchmark không.

Nếu dữ liệu được sinh ngẫu nhiên, lưu seed giúp tái lập một mẫu cụ thể nhưng không chứng minh phân bố đó đại diện cho dữ liệu thực.

### 8.4. Giả định về công cụ đo

Một phép đo có thể dựa trên giả định timer đủ chính xác, profiler có overhead nhỏ hoặc counter phần cứng được đọc đúng. Hãy ghi nguồn công cụ, phiên bản và cách hiệu chuẩn.

Profiler có thể làm thay đổi chương trình: thêm instrumentation, lấy mẫu stack, ghi event hoặc dừng luồng. Khi đo với profiler, nên có phép đo đối chứng không profiler để ước lượng overhead.

### 8.5. Giả định về mô hình chi phí

Nếu báo cáo kết luận “thuật toán là O(n log n)”, hãy chỉ rõ đây là kết quả từ phân tích hay suy đoán dựa trên đường cong thực nghiệm. Fit dữ liệu đo với n log n không phải chứng minh toán học.

Tương tự, giả định một phép so sánh có chi phí hằng số hoặc mọi truy cập RAM có thời gian giống nhau có thể không đúng trên phần cứng thực. Hãy nêu mô hình trừu tượng đang dùng và các hiệu ứng mà mô hình bỏ qua.

### 8.6. Bảng sổ đăng ký giả định

Một bảng assumptions register giúp theo dõi trạng thái:

| ID | Giả định | Trạng thái | Bằng chứng hoặc giới hạn | Ảnh hưởng nếu sai |
| --- | --- | --- | --- | --- |
| A1 | CPU quota không giới hạn benchmark | Chưa kiểm chứng | Chưa đọc quota container | Throughput có thể bị giới hạn |
| A2 | Dữ liệu đã ở RAM | Đã kiểm chứng một phần | Không có major page fault sau warm-up | Cold run vẫn có thể khác |
| A3 | JIT ổn định sau warm-up | Chưa kiểm chứng | Chưa lưu compilation log | Thời gian có thể tiếp tục thay đổi |

Các dòng trên là ví dụ cách trình bày, không phải kết luận về một môi trường cụ thể. Trong báo cáo thật, chỉ ghi trạng thái dựa trên bằng chứng đã thu thập.

## 9. Khả năng tái lập và tái sử dụng kết quả

Một thí nghiệm có thể tái lập khi người khác có đủ thông tin và artifact để thực hiện lại quy trình với cùng điều kiện hoặc điều kiện tương đương. Tái lập không đảm bảo kết quả số học giống hệt, vì môi trường có thể còn nhiễu.

### 9.1. Lưu dữ liệu thô

Nên lưu từng mẫu hoặc từng run, không chỉ lưu bảng tổng hợp. Dữ liệu thô giúp kiểm tra outlier, tính lại median, khoảng tin cậy hoặc cách loại mẫu.

Tối thiểu nên lưu:

- ID run và timestamp.
- Phiên bản mã, cấu hình và seed.
- Kích thước đầu vào và thông tin workload.
- Thời gian, throughput, latency và chỉ số bộ nhớ.
- Sự kiện GC, page fault hoặc lỗi nếu có.
- Trạng thái warm-up và thứ tự chạy.

Tránh chỉ ghi một con số tổng hợp vào log rồi xóa các mẫu gốc.

### 9.2. Lưu script và cấu hình

Lưu script chạy benchmark, script chuẩn bị dữ liệu, lệnh build, tham số runtime và cấu hình máy. Nếu có bước thủ công, mô tả rõ thao tác và thứ tự.

Một script tự động hóa tốt giảm sai khác do thao tác con người và làm rõ chính xác phần nào nằm trong vùng đo.

### 9.3. Phiên bản hóa dữ liệu

Với dữ liệu lớn, không nhất thiết phải nhúng toàn bộ vào báo cáo. Có thể ghi URI nội bộ hoặc mã định danh artifact, checksum, định dạng và cách tạo. Nếu dữ liệu không thể chia sẻ, cần nêu giới hạn tái lập và cung cấp generator/seed khi có thể.

### 9.4. Ghi nhận sai lệch khi tái lập

Nếu lần tái lập không khớp, đừng chỉ báo “không tái lập được”. Hãy so sánh môi trường, phiên bản, workload, thứ tự chạy, số mẫu và công cụ đo. Ghi rõ phần nào giống, phần nào khác và sai lệch xuất hiện ở đại lượng nào.

Kết quả không khớp có thể chỉ ra phụ thuộc môi trường, biến thiên ngẫu nhiên hoặc thiếu thông tin trong quy trình gốc.


## 10. Mẫu báo cáo benchmark

Một báo cáo ngắn vẫn có thể đầy đủ nếu nó có cấu trúc rõ ràng. Mẫu sau giúp người đọc kiểm tra môi trường, workload, số mẫu, độ bất định và giới hạn suy luận.

### 10.1. Câu hỏi và giả thuyết

Nêu câu hỏi chính, ví dụ: “Phiên bản B có giảm thời gian xử lý mỗi bản ghi so với A trên workload W hay không?”. Ghi giả thuyết trước khi chạy nếu thí nghiệm có mục tiêu xác nhận.

Nêu đại lượng chính (primary metric), đại lượng phụ và mức cải thiện nhỏ nhất có ý nghĩa thực tiễn. Điều này hạn chế việc chọn chỉ số thuận lợi sau khi xem kết quả.

### 10.2. Phương pháp

Mô tả:

- Thuật toán/phiên bản được so sánh và commit.
- Input, kích thước, phân bố, seed và cách tạo dữ liệu.
- Môi trường phần cứng/phần mềm và cấu hình.
- Phạm vi vùng đo: setup, parse, xử lý, ghi kết quả.
- Warm-up, số mẫu pilot và số run chính thức.
- Đơn vị mẫu, thiết kế ghép cặp hoặc thứ tự ngẫu nhiên.
- Timer, profiler, counter và phương pháp thống kê.
- Quy tắc loại mẫu được định trước.

### 10.3. Kết quả

Báo số mẫu thực tế, thống kê trung tâm, độ phân tán và khoảng bất định. Nếu có so sánh A/B, nêu chênh lệch tuyệt đối, tỷ lệ hoặc speedup cùng chiều định nghĩa.

Ví dụ bảng minh họa:

| Phiên bản | Số run độc lập | Median (ms) | IQR (ms) | p95 (ms) | Byte cấp phát/op |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 30 | 12,4 | 0,8 | 14,1 | 8.192 |
| B | 30 | 10,9 | 0,7 | 12,3 | 5.120 |

Theo median trong ví dụ, B giảm thời gian khoảng (12,4-10,9)/12,4 ≈ 12,1% so với A. Đây chỉ là mô tả mẫu; muốn kết luận về quần thể hoặc mức cải thiện ổn định cần phân tích khoảng tin cậy, thiết kế ghép cặp và kiểm tra giả định. Không suy ra số liệu minh họa này từ một hệ thống thực.

### 10.4. Giả định và giới hạn

Liệt kê giả định đã kiểm chứng, chưa kiểm chứng và không áp dụng. Với mỗi giả định chưa kiểm chứng, ghi tác động có thể có đến kết luận.

Ví dụ:

- Đã kiểm chứng: hai phiên bản dùng cùng commit dữ liệu và cùng kích thước input.
- Đã kiểm chứng một phần: CPU affinity giống nhau, nhưng chưa kiểm soát được tác vụ nền.
- Chưa kiểm chứng: workload đại diện cho phân bố production.
- Giới hạn: chỉ đo một model CPU và một runtime version.

Không viết “không có nhiễu” chỉ vì đã chạy trên máy riêng. Có thể nói “không quan sát thấy tải nền đáng kể theo các chỉ số đã thu thập”, rồi nêu những yếu tố chưa đo.

### 10.5. Kết luận có giới hạn

Kết luận nên trả lời câu hỏi đã đặt ra và giới hạn theo bằng chứng:

- Phiên bản nào có số đo tốt hơn trên cấu hình đã thử?
- Chênh lệch ước lượng là bao nhiêu và khoảng bất định thế nào?
- Có đánh đổi về bộ nhớ, I/O hoặc tail latency không?
- Giả định nào có thể làm thay đổi kết luận?
- Cần thí nghiệm tiếp theo nào để mở rộng phạm vi?

Tránh khái quát từ một benchmark sang mọi máy, mọi dữ liệu hoặc mọi kích thước đầu vào.

## 11. Ví dụ hoàn chỉnh: so sánh hai cách xử lý dữ liệu

Giả sử nhóm phát triển hai cách xử lý danh sách bản ghi. A tạo đối tượng tạm cho mỗi trường; B dùng buffer tái sử dụng. Câu hỏi là B có giảm thời gian xử lý mà vẫn giữ đúng kết quả và mức dùng bộ nhớ chấp nhận được hay không.

### 11.1. Thiết kế

- Cùng một tập input gồm nhiều kích thước và cùng checksum kết quả mong đợi.
- Cùng CPU, OS, runtime, compiler flags và commit của phần dùng chung.
- Warm-up trước khi đo steady-state; cold-start được đo riêng nếu cần.
- Mỗi run xử lý cùng seed; thứ tự A/B được ngẫu nhiên hóa trong từng block.
- 30 run độc lập cho mỗi cấu hình trong ví dụ minh họa.
- Ghi median, IQR, p95, allocation/op, GC count và RSS.

Số 30 là lựa chọn minh họa cho một thiết kế; thí nghiệm thật cần căn cứ pilot, độ biến động và mức hiệu ứng cần phát hiện.

### 11.2. Kiểm tra tính đúng đắn trước hiệu năng

Mỗi run phải xác minh checksum hoặc so sánh đầu ra với kết quả tham chiếu. Nếu buffer bị tái sử dụng sai vòng đời, dữ liệu có thể bị ghi đè; khi đó thời gian nhanh hơn không có giá trị vì thuật toán không còn đúng.

### 11.3. Diễn giải

Nếu B có median thấp hơn, allocation/op thấp hơn và khoảng tin cậy của chênh lệch không chứa 0 theo phương pháp đã chọn, đó là bằng chứng hỗ trợ B nhanh hơn trong workload này. Tuy nhiên, cần xem p95/p99 và bộ nhớ giữ lại. B có thể giảm cấp phát nhưng tăng buffer sống lâu hoặc giảm khả năng song song.

Nếu khoảng tin cậy rộng, kết quả chưa đủ chính xác để phân biệt hai phiên bản. Có thể cần thêm run độc lập, giảm nhiễu hoặc cải thiện thiết kế. Không nên chỉ tăng số lần chạy nếu sai số hệ thống như thứ tự chạy hoặc quota CPU chưa được kiểm soát.

### 11.4. Giới hạn kết luận

Một báo cáo hợp lệ có thể kết luận: “Trong cấu hình phần cứng/phần mềm và tập workload đã mô tả, B có median thời gian thấp hơn A khoảng 12%, đồng thời giảm byte cấp phát trên mỗi bản ghi. Chưa xác nhận kết quả trên các CPU khác, workload production hoặc chế độ cold-start.”

Cách diễn đạt này nêu rõ điều quan sát được và phạm vi chưa được xác nhận.

## 12. Những lỗi thường gặp khi báo cáo

- **Không mô tả môi trường:** người đọc không thể xác định kết quả có thể tái lập trên hệ thống nào.
- **Ghi số lần chạy nhưng không ghi đơn vị mẫu:** 100 request trong một process không tương đương 100 run độc lập.
- **Xem mọi request là độc lập:** tương quan trong cùng run làm khoảng tin cậy quá hẹp.
- **Chạy quá ít mẫu nhưng báo nhiều chữ số:** độ chính xác hiển thị vượt quá bằng chứng.
- **Tăng số mẫu để xử lý sai số hệ thống:** lặp lại không sửa timer sai hoặc thứ tự chạy thiên lệch.
- **Chỉ báo mean:** bỏ qua median, percentile và tail latency khi phân bố lệch.
- **Chỉ báo p-value:** không cho biết kích thước hiệu ứng hoặc ý nghĩa thực tiễn.
- **Loại outlier sau khi xem kết quả:** tạo thiên lệch và làm mất tính minh bạch.
- **Chọn kết quả tốt nhất trong nhiều cấu hình:** dễ mắc selection bias và multiple comparisons.
- **Gộp cold-start với steady-state:** che khuất hai chế độ vận hành khác nhau.
- **Không ghi seed hoặc phiên bản dữ liệu:** không tái tạo được workload.
- **Trình bày giả định như sự thật:** kết luận trở nên mạnh hơn dữ liệu hỗ trợ.
- **Suy ra độ phức tạp tiệm cận từ vài điểm đo:** fit đường cong không thay thế chứng minh.
- **Không kiểm tra đầu ra:** phiên bản nhanh nhưng sai vẫn bị báo cáo nhầm là cải thiện.

## 13. Bài tập tự kiểm tra

### Bài 1: Mô tả môi trường

Bạn đo thuật toán song song trên một máy có 16 luồng logic nhưng tiến trình chạy trong container có quota 4 CPU. Báo cáo nên ghi số nào và vì sao?

**Gợi ý trả lời:** ghi cả 16 luồng logic mà máy nhìn thấy và quota 4 CPU mà tiến trình thực sự được phép sử dụng. Nếu chỉ ghi 16, người đọc có thể đánh giá sai mức song song khả dụng.

### Bài 2: Đơn vị mẫu

Một benchmark đo 50.000 request trong cùng một process. Có thể nói đã có 50.000 lần chạy độc lập không?

**Gợi ý trả lời:** không. Đó là 50.000 quan sát request trong một run. Chúng có thể phụ thuộc cùng trạng thái runtime, cache, GC và tải hệ thống.

### Bài 3: Số mẫu cho trung bình

Pilot cho độ lệch chuẩn σ ≈ 3 ms. Muốn sai số biên E ≈ 1,5 ms ở mức 95%, dùng z ≈ 1,96. Ước lượng số mẫu ban đầu theo công thức gần đúng.

**Gợi ý trả lời:** n ≈ (1,96×3/1,5)² ≈ 15,37, nên cần khoảng 16 mẫu độc lập theo xấp xỉ. Có thể cần nhiều hơn vì σ ước lượng từ pilot và mẫu nhỏ cần phân phối t.

### Bài 4: Sai số hệ thống

Phiên bản A luôn chạy trước B. Sau vài vòng, B có thời gian thấp hơn. Nêu một nguyên nhân gây bias và cách sửa.

**Gợi ý trả lời:** B có thể hưởng lợi từ cache nóng, JIT hoặc trạng thái CPU khác. Luân phiên/ngẫu nhiên hóa thứ tự A/B trong các block và giữ quy trình warm-up tương đương.

### Bài 5: Diễn giải khoảng tin cậy

Khoảng tin cậy 95% cho chênh lệch trung bình là [-0,2 ms; 1,4 ms]. Có thể khẳng định A nhanh hơn B không?

**Gợi ý trả lời:** chưa thể theo hướng đó nếu chênh lệch được định nghĩa là B-A; khoảng chứa 0 nên dữ liệu chưa phân biệt rõ dấu chênh lệch ở mức tin cậy đã chọn. Cần xem định nghĩa dấu và kích thước hiệu ứng.

### Bài 6: Giả định chưa kiểm chứng

Benchmark giả định dữ liệu đại diện cho production nhưng chỉ dùng dữ liệu ngẫu nhiên đồng đều. Cần trình bày thế nào?

**Gợi ý trả lời:** ghi giả định đại diện production là chưa kiểm chứng; mô tả phân bố uniform và nêu kết luận chỉ áp dụng trực tiếp cho workload đã thử. Cần thu thập hoặc xây dựng workload production để xác nhận.

### Bài 7: Outlier

Một run chậm gấp 5 lần vì GC pause. Có nên xóa run đó không?

**Gợi ý trả lời:** không tự động. Nếu GC là một phần hành vi tự nhiên của ứng dụng, run phải được giữ. Nếu có lỗi đo độc lập với workload, áp dụng quy tắc loại đã định trước, ghi lý do và báo phân tích nhạy cảm có/không có mẫu.

### Bài 8: Ý nghĩa thực tiễn

Một triệu mẫu cho thấy B nhanh hơn A 0,1% với khoảng tin cậy rất hẹp. Điều đó có đủ để chọn B không?

**Gợi ý trả lời:** chưa chắc. Cần so với mức cải thiện tối thiểu có ý nghĩa, chi phí triển khai, bộ nhớ, độ phức tạp và các chỉ số phụ. Ý nghĩa thống kê không đồng nghĩa lợi ích vận hành đáng kể.

## Kết luận

Báo cáo thực nghiệm đáng tin cậy phải ghi rõ môi trường phần cứng/phần mềm, phiên bản mã và runtime, workload, cách đo, đơn vị mẫu và số lần lặp. Cần phân biệt quan sát trong một run với các run độc lập, tránh pseudoreplication và thiết kế thứ tự chạy để giảm carry-over effects.

Sai số ngẫu nhiên có thể được mô tả bằng độ phân tán và khoảng bất định; sai số hệ thống cần được phát hiện bằng hiệu chuẩn và thiết kế kiểm soát. Hãy chọn mean, median, percentile, khoảng tin cậy hoặc bootstrap theo đúng phân bố và đơn vị mẫu. Luôn báo kích thước hiệu ứng cùng ý nghĩa thực tiễn, không chỉ một p-value hay phần trăm cải thiện.

Cuối cùng, ghi riêng giả định đã kiểm chứng, chưa kiểm chứng và không áp dụng. Lưu dữ liệu thô, seed, script, cấu hình và phiên bản để người khác có thể tái lập. Kết luận phải giới hạn theo môi trường và workload đã thử; vài điểm benchmark không chứng minh độ phức tạp tiệm cận và cũng không đảm bảo kết quả đúng trên mọi hệ thống.
