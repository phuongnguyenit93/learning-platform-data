# Kích thước tập dữ liệu đang dùng và tỉ lệ trúng bộ nhớ đệm

Hiệu năng của chương trình không chỉ phụ thuộc tổng kích thước dữ liệu mà còn phụ thuộc phần dữ liệu thực sự được truy cập trong một khoảng thời gian. Một chương trình có thể xử lý tệp rất lớn nhưng tại mỗi thời điểm chỉ làm việc trên một tập nhỏ vừa cache; ngược lại, một chương trình có dữ liệu tổng thể vừa RAM vẫn có thể liên tục bỏ lỡ cache nếu truy cập rải rác và ít tái sử dụng.

Tập dữ liệu đang dùng (working set) mô tả các khối hoặc trang mà chương trình thực sự cần trong một cửa sổ truy cập. Tỉ lệ trúng cache (cache hit ratio) cho biết phần truy cập được phục vụ từ cache thay vì phải đi xuống tầng bộ nhớ chậm hơn. Hai khái niệm liên hệ chặt chẽ: working set, mẫu truy cập và dung lượng cache cùng quyết định số lần hit/miss.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích I/O và tính cục bộ cần xét cách dữ liệu được sử dụng chứ không chỉ đếm số phần tử. Bài này định nghĩa working set theo cửa sổ thời gian, phân biệt kích thước dữ liệu với kích thước tập hoạt động, tính hit/miss ratio, giải thích locality và các loại cache miss, rồi liên hệ với độ trễ trung bình, thrashing và cách đo thực nghiệm.

## 1. Tổng kích thước dữ liệu và working set

Gọi `D` là tập toàn bộ dữ liệu của chương trình. Kích thước dữ liệu tổng thể có thể là số byte, số phần tử, số trang hoặc số cache line. Nhưng tại thời điểm `t`, chương trình thường chỉ truy cập một phần của `D`.

Working set phụ thuộc vào một cửa sổ truy cập. Với cửa sổ có độ dài `Δ`, đặt `W(t,Δ)` là tập các trang hoặc khối phân biệt được tham chiếu trong khoảng gần nhất kết thúc tại `t`. Kích thước working set là:

`WS(t,Δ) = |W(t,Δ)|`.

Nếu tính theo byte thay vì số khối, ta cộng kích thước của các khối trong tập. Cần nêu rõ đơn vị và cửa sổ: working set 200 trang trong 10.000 tham chiếu khác với working set 200 trang trong 100 tham chiếu.

Khái niệm này không đồng nghĩa với toàn bộ dữ liệu đã cấp phát. Một mảng có thể chiếm 8 GB nhưng vòng lặp hiện tại chỉ truy cập một đoạn 64 KB; ngược lại, một cấu trúc dữ liệu nhỏ hơn RAM có thể tạo working set lớn hơn cache cấp gần CPU nếu các phần tử được truy cập phân tán.

## 2. Cửa sổ truy cập và working set thay đổi theo thời gian

Working set không nhất thiết cố định. Một chương trình có thể chuyển pha:

- Pha khởi tạo đọc cấu hình và nạp dữ liệu ban đầu.
- Pha xử lý chính lặp lại trên một nhóm bảng hoặc khối dữ liệu.
- Pha ghi kết quả truy cập một vùng khác.
- Pha kết thúc giải phóng hoặc flush dữ liệu.

Do đó `WS(t,Δ)` thay đổi theo `t`. Một cửa sổ quá ngắn có thể bỏ lỡ chu kỳ tái sử dụng dài; cửa sổ quá dài có thể gộp nhiều pha và làm working set trông lớn hơn mức cần cho pha hiện tại.

Trong hệ điều hành, working-set model thường dùng cửa sổ tham chiếu gần đây để ước lượng các trang một tiến trình cần giữ trong RAM. Trong phân tích cache, cùng ý tưởng có thể áp dụng ở mức cache line, page hoặc block, nhưng phải xác định tầng bộ nhớ đang xét.

## 3. Tỉ lệ trúng và tỉ lệ trượt cache

Giả sử trong một khoảng đo có `A` lần truy cập cache, trong đó `H` lần hit và `M` lần miss. Khi đó:

`A = H + M`.

Tỉ lệ trúng (hit ratio) là:

`hit ratio = H/A`.

Tỉ lệ trượt (miss ratio) là:

`miss ratio = M/A = 1 - hit ratio`.

Ví dụ, nếu có 1.000.000 lần truy cập và 950.000 lần hit, hit ratio là 95% và miss ratio là 5%. Cần ghi rõ số đếm này thuộc cache L1, L2, LLC, page cache của hệ điều hành hay một cache ứng dụng; các tầng khác nhau có tỉ lệ khác nhau.

Nếu các truy cập có trọng số hoặc chi phí khác nhau, hit ratio đếm đơn thuần chưa đủ mô tả thời gian. Một miss ở L1 có thể được phục vụ nhanh từ L2; một miss ở LLC có thể phải truy cập RAM. Với thiết bị lưu trữ, một lần đọc ngẫu nhiên có độ trễ khác nhiều so với một lần đọc tuần tự theo khối.

## 4. Working set ảnh hưởng hit ratio như thế nào?

Gọi `C` là dung lượng cache hữu hiệu, tính cùng đơn vị với working set. Khi working set của pha hiện tại nhỏ hơn đáng kể `C`, và mẫu truy cập có tái sử dụng, cache có thể giữ phần lớn khối đang cần. Sau giai đoạn warm-up, hit ratio thường cao.

Nếu working set lớn hơn `C`, cache không thể giữ đồng thời toàn bộ khối đang hoạt động. Khi chương trình quay lại một khối đã bị thay thế, nó có thể miss lại. Nếu working set dao động quanh dung lượng cache, thay đổi nhỏ về dữ liệu hoặc lịch truy cập có thể làm miss ratio tăng mạnh.

Tuy nhiên, không thể kết luận chỉ từ bất đẳng thức `WS>C` rằng hit ratio chắc chắn thấp. Nếu một số khối trong working set được truy cập rất thường xuyên còn các khối khác hiếm khi dùng, cache vẫn có thể giữ nhóm nóng và đạt hit ratio cao. Ngược lại, working set nhỏ hơn cache nhưng chương trình chỉ quét mỗi khối một lần thì hit ratio sau lần nạp đầu có thể gần 0 vì không có tái sử dụng.

Vì vậy, cần kết hợp ba thông tin: kích thước working set, tần suất truy cập từng khối và khoảng cách giữa các lần tái sử dụng.

## 5. Ví dụ: cùng dữ liệu, hai mẫu truy cập

Giả sử chương trình có 100.000 phần tử, mỗi cache line chứa 16 phần tử và cache có thể giữ 1.024 line.

**Mẫu A — quét tuần tự lặp lại:** chương trình quét toàn bộ mảng nhiều lần. Trong một lượt, mỗi line thường gây một compulsory miss rồi các phần tử còn lại trên line được phục vụ từ cache. Nếu mảng lớn hơn cache, các lượt sau có thể tiếp tục miss nhiều, nhưng truy cập tuần tự vẫn tận dụng mỗi line cho nhiều phần tử.

**Mẫu B — truy cập ngẫu nhiên lặp lại trên tập nóng:** chương trình chọn ngẫu nhiên 500 line và lặp lại nhiều lần trên đúng 500 line đó. Sau warm-up, nếu không có tác nhân khác chiếm cache đáng kể, tập nóng có thể nằm vừa trong cache và hit ratio tăng cao.

Hai chương trình có cùng tổng dữ liệu 100.000 phần tử, nhưng working set và mẫu truy cập khác nhau. Chỉ biết kích thước mảng không đủ để dự đoán hit ratio.

## 6. Tính cục bộ thời gian và không gian

**Tính cục bộ thời gian (temporal locality):** một khối vừa được truy cập có khả năng được truy cập lại trong tương lai gần. Vòng lặp lặp đi lặp lại trên một bảng nhỏ là ví dụ điển hình.

**Tính cục bộ không gian (spatial locality):** khi một địa chỉ được truy cập, các địa chỉ lân cận có khả năng sớm được truy cập. Duyệt mảng liên tiếp tận dụng cache line chứa nhiều phần tử cạnh nhau.

Working set nhỏ thường có ích khi kết hợp với locality. Nếu các khối được tái sử dụng trước khi bị thay thế, hit ratio có thể cao. Nếu truy cập rải rác, mỗi lần chạm một khối mới, dữ liệu vừa nạp có thể không được dùng lại.

Một kỹ thuật thiết kế phổ biến là blocking/tiling: chia dữ liệu thành các tile để phần dữ liệu đang xử lý vừa với cache mục tiêu. Khi tính toán xong tile, chương trình chuyển sang tile kế tiếp. Cách này cải thiện locality mà không nhất thiết giảm tổng số phép toán.

## 7. Ba loại cache miss thường gặp

Khi phân tích cache, thường phân biệt ba loại miss cơ bản:

- **Compulsory miss (cold miss):** lần đầu tiên một block được truy cập. Cache chưa từng chứa block đó, nên phải nạp dữ liệu.
- **Capacity miss:** working set hoặc tập block được tái sử dụng vượt dung lượng cache; block bị đẩy ra vì cache không đủ chỗ.
- **Conflict miss:** nhiều block ánh xạ vào cùng một set hoặc vị trí theo chính sách ánh xạ, khiến chúng thay thế lẫn nhau dù tổng dung lượng cache có thể còn chỗ ở set khác.

Trong hệ đa lõi còn có thể có coherence miss do một bản sao cache bị vô hiệu hóa để duy trì tính nhất quán. Khi đọc số liệu phần cứng, cần biết bộ đếm đang gộp các loại miss hay tách riêng.

## 8. Khoảng cách tái sử dụng và khả năng dự đoán hit

Reuse distance (khoảng cách tái sử dụng) của một lần truy cập block là số block phân biệt được truy cập kể từ lần tham chiếu trước gần nhất tới chính block đó. Nếu block chưa từng được truy cập, reuse distance được xem là vô hạn.

Trong cache fully associative dùng chính sách LRU với dung lượng `C` block, một lần truy cập lại sẽ hit nếu reuse distance nhỏ hơn `C`; nếu có ít nhất `C` block phân biệt khác được truy cập trước đó, block cũ đã bị đẩy khỏi cache và lần truy cập lại sẽ miss.

Phân phối reuse distance giúp giải thích hit ratio tốt hơn chỉ biết working set trung bình. Hai workload có cùng số block hoạt động có thể có khoảng cách tái sử dụng khác nhau: một workload lặp lại ngay trên vài block nóng, workload kia luân phiên qua toàn bộ block trước khi quay lại.

## 9. Hit ratio không đồng nghĩa với thời gian truy cập

Hit ratio chỉ cho biết tần suất hit/miss, không trực tiếp cho biết thời gian chờ. Một miss có thể được phục vụ từ tầng cache kế tiếp hoặc phải đi tới RAM; mỗi trường hợp có miss penalty khác nhau.

Với hai tầng cache, một công thức đơn giản cho thời gian truy cập bộ nhớ trung bình (AMAT) là:

`AMAT = t_L1 + m_L1 · (t_L2 + m_L2 · t_mem)`.

Trong đó `t_L1` là thời gian kiểm tra L1, `m_L1` là miss ratio L1, `t_L2` là thời gian kiểm tra L2 khi L1 miss, `m_L2` là miss ratio có điều kiện tại L2 và `t_mem` là chi phí truy cập bộ nhớ chính sau khi L2 miss.

Ví dụ, nếu L1 hit time là 1 ns, miss ratio L1 là 5%, và chi phí phần còn lại khi L1 miss là 80 ns, AMAT xấp xỉ `1 + 0,05·80 = 5 ns`. Một hit ratio 95% nghe có vẻ cao, nhưng 5% miss với penalty lớn vẫn ảnh hưởng đáng kể đến thời gian trung bình.

Trong thực tế, truy cập có thể chồng lấp, prefetch, out-of-order execution và nhiều request đồng thời. Công thức AMAT là mô hình giải thích đơn giản; không phải lúc nào cũng bằng trực tiếp latency quan sát của toàn chương trình.

## 10. Working set quá lớn và hiện tượng thrashing

Trong hệ thống bộ nhớ ảo, nếu tổng working set của các tiến trình đang chạy vượt số frame RAM có thể cấp, hệ điều hành có thể liên tục phải thay trang. Một trang vừa bị đưa ra ngoài lại sớm được tham chiếu và phải nạp vào; thời gian dành cho paging tăng, còn tiến độ tính toán giảm. Hiện tượng này gọi là thrashing.

Ở mức cache, một vòng truy cập tuần hoàn qua nhiều block hơn dung lượng cache có thể tạo capacity thrashing: mỗi block bị thay trước khi được dùng lại. Conflict thrashing có thể xảy ra ngay cả khi tổng working set nhỏ hơn dung lượng cache, nếu các địa chỉ liên tục ánh xạ vào cùng set.

Khi nghi ngờ thrashing, cần xem working set theo thời gian, page fault hoặc cache miss theo pha, mức sử dụng bộ nhớ và số tiến trình đồng thời. Chỉ nhìn tổng dung lượng dữ liệu không đủ để xác định nguyên nhân.

## 11. Cách đo working set và hit ratio

Một phép đo có thể làm theo quy trình:

1. **Chọn tầng cần đo:** L1, L2, LLC, page cache, TLB hay cache ứng dụng.
2. **Chọn đơn vị:** byte, cache line, page hoặc block; không trộn các đơn vị.
3. **Xác định cửa sổ:** số tham chiếu gần đây hoặc khoảng thời gian dùng để tính working set.
4. **Ghi truy cập:** thu thập số hit, miss và tổng số truy cập; nếu có thể, ghi thêm địa chỉ/block để phân tích reuse distance.
5. **Tách các pha:** warm-up, steady state, quét tuần tự, truy cập ngẫu nhiên và các pha xử lý khác.
6. **Đo chi phí:** latency, throughput, byte truyền, page fault hoặc stall cycles bên cạnh hit ratio.
7. **Lặp lại:** chạy nhiều lần với cùng workload và cùng cấu hình cache để kiểm tra độ ổn định.
8. **So sánh:** thay đổi kích thước working set, thứ tự truy cập hoặc blocking nhưng giữ các yếu tố khác tương đương.

Phần cứng thường cung cấp performance counters cho số lần truy cập và cache miss. Bộ đếm có thể phụ thuộc kiến trúc CPU, chính sách prefetch, loại truy cập và cách sự kiện được định nghĩa. Cần đọc đúng ý nghĩa bộ đếm trước khi chuyển số liệu thành hit ratio.

## 12. Ví dụ đọc kết quả và chọn cách tối ưu

Giả sử một chương trình xử lý ma trận lớn có hit ratio LLC thấp và nhiều lần nạp block. Có thể thử chia ma trận thành tile sao cho các tile đang hoạt động vừa cache, rồi đo lại:

- Kích thước tile và working set của một vòng tính toán.
- LLC hit/miss ratio trước và sau thay đổi.
- Thời gian chạy, băng thông bộ nhớ và số cache stall.
- Kết quả có giữ nguyên khi thay đổi kích thước ma trận hay không.

Nếu hit ratio tăng nhưng thời gian không giảm, có thể bottleneck nằm ở tính toán, băng thông ghi, đồng bộ hoặc một tầng bộ nhớ khác. Nếu hit ratio giảm nhưng throughput tăng nhờ truy cập tuần tự và prefetch hiệu quả, chương trình vẫn có thể nhanh hơn. Vì vậy, không tối ưu một con số đơn lẻ.

## 13. Những lỗi thường gặp

**Đồng nhất working set với kích thước dữ liệu đã cấp phát.** Working set chỉ tính các block được tham chiếu trong cửa sổ đã chọn.

**Không ghi rõ cửa sổ `Δ`.** Hai working set chỉ so sánh được khi đơn vị và cách chọn cửa sổ tương thích.

**Cho rằng working set nhỏ hơn cache luôn tạo hit ratio cao.** Điều đó còn phụ thuộc tái sử dụng, warm-up, ánh xạ và tác nhân khác dùng cache.

**Cho rằng working set lớn hơn cache luôn tạo hit ratio thấp.** Một nhóm block nóng có thể chiếm phần lớn truy cập dù còn nhiều block hiếm dùng.

**Chỉ báo hit ratio.** Cần báo miss penalty, AMAT, latency hoặc throughput vì miss ở các tầng có chi phí khác nhau.

**Nhầm cache miss với page fault hoặc I/O đĩa.** Đây là sự kiện ở các tầng khác nhau trong hệ thống bộ nhớ.

**Bỏ qua compulsory, capacity và conflict miss.** Các loại miss gợi ý những hướng tối ưu khác nhau.

## 14. Quy trình phân tích working set và cache hit ratio

Khi đánh giá một chương trình, hãy thực hiện:

1. **Mô tả dữ liệu tổng thể:** số byte, phần tử, trang hoặc cache line.
2. **Mô tả pha chạy:** xác định dữ liệu được truy cập trong từng giai đoạn.
3. **Định nghĩa working set:** chọn cửa sổ `Δ` và tính số block phân biệt `WS(t,Δ)`.
4. **Đo hit/miss:** tính `H/A` và `M/A` tại đúng tầng cache.
5. **Phân tích locality:** xác định tái sử dụng theo thời gian và không gian.
6. **So với dung lượng:** so sánh working set và phân phối reuse distance với dung lượng cache hữu hiệu.
7. **Phân loại miss:** xác định compulsory, capacity, conflict hoặc coherence miss nếu bộ đếm cho phép.
8. **Ước lượng chi phí:** kết hợp hit time, miss penalty, AMAT, latency và throughput.
9. **Thử thay đổi:** điều chỉnh thứ tự truy cập, blocking hoặc kích thước tile rồi đo lại.
10. **Công bố giới hạn:** ghi rõ phần cứng, tầng cache, đơn vị, cửa sổ đo, warm-up và bộ đếm được sử dụng.

Working set mô tả tập block đang được dùng trong một cửa sổ truy cập; hit ratio đo phần truy cập được phục vụ từ cache. Kích thước dữ liệu tổng thể không quyết định trực tiếp hit ratio: locality, tần suất tái sử dụng, dung lượng cache và chính sách thay thế đều quan trọng. Để giải thích hiệu năng, cần kết hợp working set, miss ratio, miss penalty và số liệu thời gian thay vì tối ưu một chỉ số riêng lẻ.
