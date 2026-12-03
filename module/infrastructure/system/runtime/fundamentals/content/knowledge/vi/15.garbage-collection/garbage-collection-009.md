# Đánh đổi giữa thông lượng, độ trễ và dung lượng heap

Thu gom rác (garbage collection — GC) giúp runtime thu hồi bộ nhớ của những đối tượng không còn cần thiết theo quy tắc quản lý của nó. Nhưng việc tìm đối tượng còn sống, xác định vùng có thể thu hồi và tái sử dụng bộ nhớ đều tiêu tốn tài nguyên. GC có thể tạm dừng ứng dụng, chạy đồng thời với ứng dụng hoặc kết hợp nhiều chiến lược. Mỗi lựa chọn tạo ra một cách cân bằng khác nhau giữa **thông lượng**, **độ trễ** và **dung lượng heap**.

Không có cấu hình GC tối ưu cho mọi phần mềm. Một dịch vụ tương tác cần phản hồi nhanh có thể ưu tiên pause ngắn và ổn định; một tác vụ batch có thể chấp nhận pause dài hơn để đạt thông lượng cao; một thiết bị giới hạn RAM phải kiểm soát heap footprint rất chặt. Cấu hình phù hợp phải xuất phát từ workload, mục tiêu vận hành và số liệu đo.

Bài học thuộc chương **Thu gom rác** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các khái niệm GC trong bài mô tả nguyên tắc chung; chi tiết phụ thuộc collector, hệ điều hành, kiến trúc và cách runtime quản lý đối tượng.

## 1. Ba mục tiêu cần cân bằng

### 1.1. Thông lượng (throughput)

**Thông lượng ứng dụng** mô tả lượng công việc hữu ích hoàn thành trong một đơn vị thời gian, chẳng hạn số request/giây, số bản ghi/giây hoặc số batch hoàn tất mỗi phút.

GC ảnh hưởng đến thông lượng theo hai cách:

- Collector có thể dừng ứng dụng trong một khoảng thời gian; trong khoảng đó ứng dụng không hoàn thành công việc thông thường.
- Collector có thể chạy song song hoặc đồng thời với ứng dụng, nhưng vẫn tiêu thụ CPU, băng thông bộ nhớ và có thể gây tranh chấp cache.

Vì vậy, một collector có pause ngắn chưa chắc tạo thông lượng cao nhất. Nếu nó tiêu tốn nhiều CPU chạy nền, ứng dụng có thể hoàn thành ít công việc hơn trong cùng thời gian.

### 1.2. Độ trễ (latency)

**Độ trễ** là thời gian từ khi một công việc được yêu cầu đến khi công việc đó có kết quả. Với dịch vụ tương tác, cần quan tâm không chỉ giá trị trung bình mà cả các phân vị như p95, p99 và độ trễ cực đại.

Một đợt GC tạm dừng ứng dụng có thể làm mọi request đang chờ bị kéo dài. Nếu pause xảy ra đúng lúc hệ thống đang tải cao, nó có thể tạo ra một cụm request chậm, làm tăng tail latency dù thời gian pause trung bình không lớn.

### 1.3. Dung lượng heap (heap footprint)

**Heap** là vùng mà runtime dùng để quản lý các đối tượng động. Dung lượng heap có thể được quan sát theo nhiều đại lượng:

- Heap reserved: phạm vi địa chỉ ảo đã dành cho heap.
- Heap committed: phần backing/cam kết bộ nhớ mà runtime hoặc OS đã cấp theo định nghĩa nền tảng.
- Heap used: phần heap hiện đang được runtime tính là đã sử dụng.
- Live set: phần đối tượng còn sống sau khi GC xác định và thu hồi rác.
- RSS/PSS: lượng trang resident được tính cho tiến trình theo công cụ và hệ điều hành.

Các đại lượng này không đồng nghĩa. Heap reserved lớn không có nghĩa toàn bộ vùng đó đang chiếm RAM; heap used giảm sau GC cũng không bảo đảm RSS giảm ngay.

### 1.4. Bảng nhìn nhanh

| Mục tiêu | Muốn đạt điều gì? | GC có thể gây đánh đổi |
| --- | --- | --- |
| Throughput | Hoàn thành nhiều công việc hữu ích mỗi giây | CPU dành cho GC hoặc thời gian pause làm giảm thời gian ứng dụng |
| Latency | Mỗi request phản hồi nhanh, đặc biệt p95/p99 | Pause dài, đồng bộ hoặc tranh chấp tài nguyên làm tăng độ trễ |
| Heap footprint | Giữ bộ nhớ trong giới hạn | Heap quá nhỏ làm GC thường xuyên; heap quá lớn giữ nhiều vùng và tăng áp lực RAM |

## 2. GC làm gì và vì sao cần thời gian?

Một collector điển hình cần xác định dữ liệu nào còn sống, sau đó thu hồi hoặc tái sử dụng vùng chứa dữ liệu không còn cần thiết. Tùy thuật toán, công việc có thể gồm:

1. **Xác định root:** tìm các tham chiếu bắt đầu từ stack, thanh ghi, biến toàn cục, handle hoặc cấu trúc runtime được định nghĩa là root.
2. **Theo dõi reachability:** xác định những đối tượng còn có thể được truy cập từ các root.
3. **Phân loại vùng nhớ:** xác định object/page/region nào còn live và phần nào có thể thu hồi.
4. **Thu hồi hoặc tái sử dụng:** đưa vùng chứa garbage về free list, pool, region hoặc cấu trúc quản lý khác.
5. **Tùy collector, di chuyển hoặc nén:** có thể chuyển object sống để gom vùng trống, cập nhật tham chiếu hoặc giảm phân mảnh.

Các bước trên cần đọc dữ liệu, duyệt đồ thị tham chiếu, đồng bộ với thay đổi của ứng dụng hoặc di chuyển dữ liệu. Chi phí tăng theo workload và thuật toán, không chỉ theo tổng dung lượng heap.

### 2.1. Live set và garbage

- **Live set:** các đối tượng vẫn được xem là reachable hoặc còn sống theo quy tắc collector tại thời điểm thu gom.
- **Garbage:** các đối tượng không còn reachable hoặc đã đủ điều kiện thu hồi theo mô hình quản lý.
- **Allocation rate:** tốc độ tạo đối tượng mới, thường đo bằng byte/giây hoặc object/giây.

Một ứng dụng có thể có heap lớn nhưng live set nhỏ nếu phần lớn đối tượng chỉ sống ngắn. Ngược lại, ứng dụng có live set lớn cần giữ nhiều dữ liệu lâu dài, khiến phần heap có thể thu hồi ít hơn.

### 2.2. Allocation rate ảnh hưởng tới tần suất GC

Nếu ứng dụng tạo đối tượng nhanh, vùng cấp phát trống sẽ cạn nhanh hơn. Collector phải chạy thường xuyên hơn hoặc runtime phải mở rộng heap để tiếp tục cấp phát.

Ví dụ, nếu ứng dụng tạo trung bình 200 MB đối tượng mỗi giây và vùng có thể dùng trước đợt GC tiếp theo là 1 GB, vùng đó có thể bị tiêu thụ trong khoảng vài giây nếu không có cơ chế khác. Đây chỉ là phép hình dung; collector có thể thu gom theo vùng, theo thế hệ hoặc theo ngưỡng khác.

## 3. Heap nhỏ và heap lớn tạo ra những đánh đổi gì?

### 3.1. Heap nhỏ

Ưu điểm có thể có:

- Giới hạn mức bộ nhớ runtime được phép giữ.
- Giảm nguy cơ tiến trình chiếm quá nhiều RAM trên máy hoặc container nhỏ.
- Có thể buộc ứng dụng phát hiện sớm tình trạng giữ dữ liệu quá mức.

Đánh đổi:

- Vùng cấp phát nhanh cạn hơn, GC có thể xảy ra thường xuyên.
- Tần suất thu gom cao làm tăng tổng thời gian CPU dành cho GC.
- Nếu live set gần bằng heap capacity, collector có ít không gian để làm việc và có thể phải thu gom dày hơn.
- Một số collector cần vùng trống để sao chép hoặc di chuyển object; heap quá chật có thể làm giảm hiệu quả hoặc gây lỗi cấp phát.

### 3.2. Heap lớn

Ưu điểm có thể có:

- Có thêm khoảng trống trước khi cần GC, giảm tần suất thu gom trong một số workload.
- Cho phép giữ working set lớn hơn và tránh thu gom quá sớm.
- Một số collector có thể làm việc hiệu quả hơn khi có đủ không gian dự phòng.

Đánh đổi:

- Heap reserved/committed có thể tăng, gây áp lực lên RAM và giới hạn container.
- Nhiều dữ liệu rác có thể tích tụ trước lần thu gom tiếp theo.
- Một số thuật toán có thể phải quét nhiều vùng hoặc xử lý lượng dữ liệu lớn hơn trong một chu kỳ.
- Heap lớn có thể khiến thời gian khởi động, footprint và hành vi khi thiếu RAM khó dự đoán hơn.

**Heap lớn không tự động làm pause dài hơn, và heap nhỏ không tự động làm GC nhanh hơn.** Thời gian pause phụ thuộc collector, live set, lượng dữ liệu cần quét/di chuyển, cấu trúc tham chiếu và mục tiêu pause. Heap size chỉ là một trong các yếu tố.

### 3.3. So sánh

| Khía cạnh | Heap nhỏ | Heap lớn |
| --- | --- | --- |
| Tần suất GC | Có thể cao hơn | Có thể thấp hơn |
| Khoảng trống cho cấp phát | Ít hơn | Nhiều hơn |
| Bộ nhớ có thể giữ | Bị giới hạn chặt hơn | Có thể tăng đáng kể |
| Áp lực khi live set lớn | Dễ tiến gần giới hạn | Có thêm không gian nhưng vẫn cần đủ RAM |
| Rủi ro vận hành | GC dày, allocation failure | Memory pressure, paging hoặc vượt quota |
| Kết quả tối ưu | Phụ thuộc workload và collector | Phụ thuộc workload và collector |

## 4. Stop-the-world: pause và chi phí dễ quan sát

Một số giai đoạn GC cần tạm dừng các luồng ứng dụng để collector quan sát hoặc thay đổi trạng thái bộ nhớ an toàn. Khoảng dừng này thường được gọi là **stop-the-world (STW) pause**.

Trong pause:

- Luồng ứng dụng không tiếp tục thực hiện công việc thông thường.
- Collector thực hiện một phần công việc cần trạng thái ổn định.
- Sau khi hoàn tất, ứng dụng tiếp tục.

STW không nhất thiết có nghĩa toàn bộ chu kỳ GC chỉ gồm một pause. Nhiều collector chia công việc thành các giai đoạn: một số giai đoạn dừng ngắn, một số giai đoạn chạy đồng thời với ứng dụng.

### 4.1. Pause ảnh hưởng tới tail latency

Giả sử một API thường phản hồi trong 20 ms. Nếu một pause kéo dài 100 ms xảy ra khi request đang xử lý, request đó có thể chậm hơn đáng kể so với bình thường. Nhiều request đồng thời có thể bị ảnh hưởng cùng lúc.

Vì vậy, khi đánh giá collector cho dịch vụ tương tác, cần xem:

- Pause trung bình.
- Pause lớn nhất.
- p95/p99 của pause.
- Tổng thời gian pause trong cửa sổ đo.
- Tần suất pause.
- Tương quan giữa pause và p95/p99 latency của request.

Chỉ nhìn pause trung bình có thể che mất một số đợt pause hiếm nhưng rất dài.

## 5. Concurrent và incremental GC: giảm pause nhưng có chi phí khác

### 5.1. Concurrent collection

Với **concurrent GC**, một phần công việc thu gom chạy đồng thời với các luồng ứng dụng. Cách này có thể giảm thời gian STW, nhưng collector và ứng dụng cùng tiêu thụ CPU và truy cập bộ nhớ.

Collector có thể cần:

- Write barrier hoặc read barrier để theo dõi tham chiếu thay đổi.
- Cơ chế ghi nhận object/region bị sửa trong lúc collector đang quét.
- Đồng bộ ở các mốc bắt đầu/kết thúc pha concurrent.
- Nhiều bộ nhớ dự phòng để tiếp tục cấp phát khi GC đang chạy.

Đánh đổi:

- Pause có thể ngắn hơn.
- CPU tổng thể dành cho GC có thể tăng.
- Throughput ứng dụng có thể giảm nếu CPU bị tranh chấp.
- Collector có thể cần thêm bộ nhớ hoặc vùng dự phòng.

### 5.2. Incremental collection

Với **incremental GC**, công việc thu gom được chia thành các phần nhỏ, xen kẽ với hoạt động ứng dụng. Mục tiêu là tránh một pause đơn lẻ quá dài.

Ví dụ, thay vì quét một vùng rất lớn trong một lần, collector xử lý một phần nhỏ rồi cho ứng dụng chạy tiếp. Cách này có thể cải thiện khả năng đáp ứng, nhưng cần duy trì trạng thái tiến độ và xử lý tham chiếu thay đổi giữa các lát công việc.

### 5.3. Không có bữa trưa miễn phí

Concurrent và incremental GC thường chuyển một phần chi phí từ pause lớn sang:

- Nhiều lần pause nhỏ.
- CPU chạy collector đồng thời.
- Barrier trong đường ghi/đọc của ứng dụng.
- Metadata và buffer theo dõi thay đổi.
- Công việc bổ sung nếu object bị sửa trong lúc collector đang quét.

Vì vậy, phải đo cả latency, throughput và heap footprint; không thể đánh giá chỉ dựa trên thời gian pause.

## 6. Parallel GC: nhiều worker cùng thu gom

**Parallel GC** dùng nhiều luồng collector để thực hiện một số công việc GC cùng lúc. Nó có thể giảm thời gian hoàn tất một pha thu gom khi có nhiều CPU và workload phù hợp.

Nhưng parallel không đồng nghĩa concurrent:

- **Parallel:** nhiều worker GC chạy song song với nhau; ứng dụng có thể vẫn bị dừng trong pha đó.
- **Concurrent:** GC chạy đồng thời với ứng dụng.

Một collector có thể vừa parallel vừa có các pha concurrent. Khi tăng số worker GC, thời gian pha có thể giảm nhưng CPU dành cho collector tăng, tranh chấp bộ nhớ/cache cũng có thể tăng.

## 7. Generational GC: tận dụng vòng đời đối tượng

Nhiều collector dùng giả thuyết rằng phần lớn đối tượng mới tạo sẽ sớm trở thành garbage. **Generational GC** chia heap thành các thế hệ hoặc nhóm tuổi:

- Vùng chứa đối tượng mới tạo (young generation hoặc nursery).
- Vùng chứa đối tượng sống lâu hơn (old/tenured generation).

Collector thường thu gom vùng trẻ thường xuyên hơn; đối tượng sống qua nhiều chu kỳ có thể được promote sang vùng già.

Ưu điểm có thể có:

- Thu gom nhanh nhóm đối tượng ngắn hạn mà không phải quét toàn bộ heap.
- Tận dụng việc phần lớn object chết sớm.
- Giảm công việc cho một số workload tạo nhiều object tạm.

Đánh đổi:

- Cần theo dõi tham chiếu từ vùng già sang vùng trẻ bằng remembered set/card table hoặc cơ chế tương đương.
- Promote quá nhiều object có thể làm old generation tăng nhanh.
- Nếu workload giữ nhiều object lâu, lợi ích của giả thuyết “chết trẻ” giảm.
- Các đợt major/full collection vẫn có thể tốn thời gian đáng kể.

Generational GC là chiến lược tổ chức công việc, không phải bảo đảm mọi ứng dụng đều có cùng tỷ lệ object chết trẻ.

## 8. Compaction, sweeping và fragmentation

Sau khi xác định garbage, collector có thể thu hồi theo nhiều cách:

- **Sweep:** đánh dấu vùng/object không còn dùng là free; có thể để lại các khoảng trống rải rác.
- **Compaction:** di chuyển object sống để gom vùng trống, thường cần cập nhật tham chiếu.
- **Copying collection:** sao chép object sống sang vùng đích, rồi tái sử dụng vùng nguồn.
- **Region evacuation:** di chuyển object sống ra khỏi một số region để có thể thu hồi toàn bộ region.

Compaction có thể giảm external fragmentation và tạo vùng trống lớn hơn, nhưng phải di chuyển dữ liệu và cập nhật tham chiếu. Sweep có thể tránh chi phí di chuyển nhưng để lại các vùng trống phân mảnh tùy allocator.

Một collector có thể dùng chiến lược khác nhau theo vùng hoặc theo chu kỳ. Chi phí GC không chỉ là “đếm object rác”; việc duy trì layout bộ nhớ cũng ảnh hưởng tới throughput, latency và footprint.

## 9. Các chỉ số cần theo dõi

Không nên điều chỉnh GC dựa trên một chỉ số duy nhất. Một bộ quan sát hữu ích gồm:

| Chỉ số | Nó trả lời điều gì? | Dùng để hiểu |
| --- | --- | --- |
| Allocation rate | Ứng dụng tạo object nhanh đến mức nào? | Áp lực cấp phát và tần suất GC |
| Live set after GC | Còn bao nhiêu dữ liệu sống sau thu gom? | Nhu cầu bộ nhớ thực sự của workload |
| Heap used before/after GC | Mỗi chu kỳ thu hồi được bao nhiêu? | Hiệu quả thu gom và headroom |
| GC frequency | GC xảy ra bao lâu một lần? | Nhịp thu gom và tác động lên workload |
| Pause duration | Ứng dụng bị dừng bao lâu? | Tail latency và độ đáp ứng |
| Total pause time | Tổng thời gian ứng dụng bị dừng trong cửa sổ đo | Tác động cộng dồn của STW |
| GC CPU time | Collector dùng bao nhiêu CPU? | Đánh đổi throughput, đặc biệt với concurrent/parallel GC |
| Promotion rate | Bao nhiêu object chuyển sang vùng sống lâu? | Áp lực lên old generation |
| Reclaimed bytes | Mỗi chu kỳ thu hồi được bao nhiêu dung lượng? | Khả năng thu hồi so với allocation |
| Heap committed/reserved | Runtime đang giữ hoặc cam kết bao nhiêu vùng? | Heap footprint và giới hạn bộ nhớ |
| RSS/PSS | Tiến trình đang có bao nhiêu trang resident được tính? | Áp lực RAM thực tế theo OS |
| Allocation failure / OOM | Có yêu cầu cấp phát nào không được đáp ứng? | Thiếu headroom hoặc vượt giới hạn |

Các công cụ có thể đặt tên hoặc tính chỉ số khác nhau. Cần đọc định nghĩa của runtime/OS trước khi so sánh.

## 10. Tính thông lượng GC theo một cửa sổ đo

Với collector có các pause STW rõ ràng, có thể ước lượng tỷ lệ thời gian ứng dụng không bị dừng:

```text
Application availability ≈
    (Elapsed time - Total STW pause time) / Elapsed time
```

Ví dụ trong cửa sổ 60 giây:

- Tổng thời gian STW là 3 giây.
- Thời gian còn lại ứng dụng không bị STW là 57 giây.
- Availability theo phép tính đơn giản là 57/60 = 95%.

Nếu dùng “GC pause overhead” theo tỷ lệ thời gian:

```text
STW pause ratio = 3 / 60 = 5%
```

Đây **không phải application throughput thực tế**. Ứng dụng có thể không dùng hết CPU trong 57 giây còn lại, hoặc có thể bị tranh chấp CPU với collector concurrent, I/O và các tiến trình khác. Muốn đo throughput thật, cần đếm công việc hoàn thành trong cùng cửa sổ thời gian.

Với concurrent GC, pause ratio có thể thấp nhưng collector vẫn dùng CPU trong lúc ứng dụng chạy. Do đó nên theo dõi đồng thời:

- Công việc ứng dụng hoàn tất mỗi giây.
- CPU time của ứng dụng và collector.
- Tổng pause và phân phối pause.
- Allocation rate và live set.
- Độ trễ request/batch.

## 11. Vì sao live set quan trọng hơn chỉ nhìn heap capacity?

Heap capacity cho biết runtime có thể dùng hoặc đã dành bao nhiêu dung lượng theo cách đo. Nhưng **live set** cho biết lượng dữ liệu mà ứng dụng thực sự cần giữ sau khi GC đã thu hồi garbage.

Ví dụ:

- Ứng dụng A có heap 4 GB nhưng live set sau GC là 500 MB.
- Ứng dụng B có heap 4 GB nhưng live set sau GC là 3,5 GB.

Hai ứng dụng có cùng heap capacity nhưng mức độ tự do của collector rất khác. A có nhiều khoảng trống để cấp phát; B gần giới hạn hơn và có thể cần heap lớn hơn, giảm giữ dữ liệu hoặc thay đổi workload.

Nếu live set tăng liên tục theo thời gian dù tải không tăng, cần điều tra object retention, cache không giới hạn hoặc memory leak logic. Tăng heap có thể trì hoãn triệu chứng nhưng không giải quyết nguyên nhân giữ dữ liệu.

## 12. Cân bằng ba mục tiêu theo loại workload

| Loại workload | Ưu tiên thường gặp | Hướng cân nhắc |
| --- | --- | --- |
| API tương tác, giao diện, dịch vụ cần phản hồi nhanh | p95/p99 latency ổn định | Pause ngắn, incremental/concurrent nếu phù hợp; giới hạn allocation burst và giữ headroom |
| Batch hoặc xử lý dữ liệu ngoại tuyến | Throughput tổng và thời gian hoàn tất | Có thể chấp nhận pause dài hơn nếu tổng công việc/giây cao; đo GC CPU và thời gian toàn batch |
| Container hoặc máy có RAM hạn chế | Heap footprint và tránh OOM | Đặt heap theo memory budget, theo dõi RSS và native memory, tránh heap quá sát giới hạn |
| Ứng dụng có live set lớn | Khả năng giữ dữ liệu và headroom | Đo live set, giảm retention không cần thiết, chọn collector phù hợp với dung lượng |
| Hệ thống cần deadline nghiêm ngặt | Độ trễ dự đoán được | Cân nhắc collector có pause bound phù hợp hoặc thiết kế vùng/tác vụ tránh cấp phát không kiểm soát |
| Tải tạo nhiều object ngắn hạn | Throughput cấp phát và GC trẻ | Generational/region strategy có thể phù hợp; kiểm tra promotion và allocation rate |

Đây là hướng cân nhắc, không phải công thức chọn collector. Cần kiểm thử trên đúng phiên bản runtime, phần cứng, giới hạn container và phân bố tải thật.

## 13. Ví dụ: dịch vụ API xử lý đơn hàng

Giả sử một dịch vụ API nhận đơn, tạo nhiều đối tượng tạm để xác thực, tính giá và dựng phản hồi. Một phần dữ liệu được giữ lâu hơn trong cache.

### 13.1. Quan sát ban đầu

Trong tải thử nghiệm:

- Allocation rate tăng mạnh khi số request tăng.
- Phần lớn đối tượng request chết ngay sau khi trả phản hồi.
- Live set sau GC tương đối ổn định, nhưng cache chiếm một phần đáng kể.
- Một số đợt GC tạo pause làm p99 latency tăng.

Điều này gợi ý áp lực đến từ allocation rate và cách collector xử lý vùng object ngắn hạn, trong khi live set không nhất thiết tăng theo cùng tỷ lệ.

### 13.2. Thay đổi heap

Nếu heap quá nhỏ, collector có thể chạy thường xuyên và làm tổng pause tăng. Tăng heap có thể giảm tần suất GC, nhưng phải kiểm tra:

- Heap committed có vượt memory budget của container không?
- RSS và native memory có còn headroom không?
- Pause mỗi chu kỳ có thay đổi không?
- p99 latency có thực sự cải thiện không?
- Khi tải tăng đột biến, hệ thống có bị paging hoặc OOM không?

### 13.3. Thay đổi chiến lược GC

Nếu pause là nguyên nhân chính của tail latency, có thể thử collector incremental hoặc concurrent phù hợp. Sau đó cần đo:

- Pause p95/p99 và tổng pause.
- CPU time collector.
- Throughput request/giây.
- Allocation rate và live set.
- Heap committed và RSS.

Nếu pause giảm nhưng CPU collector tăng khiến số request/giây giảm, cấu hình mới có thể không phù hợp. Nếu throughput giữ ổn định và p99 cải thiện trong giới hạn RAM, nó có thể là lựa chọn tốt hơn cho dịch vụ này.

### 13.4. Giảm lượng object tạo ra

Ngoài việc đổi collector, có thể giảm allocation không cần thiết:

- Tránh tạo bản sao payload không cần.
- Tái sử dụng buffer khi vòng đời và quyền sở hữu rõ ràng.
- Giới hạn cache và đặt eviction policy.
- Giảm object tạm lặp lại trong đường xử lý nóng.
- Xử lý theo lô hoặc streaming khi phù hợp.

Giảm allocation rate có thể làm GC ít phải chạy hơn mà không cần tăng heap. Tuy nhiên, tái sử dụng object quá mức có thể làm trạng thái khó quản lý hoặc tăng thời gian giữ object; cần đo trước và sau thay đổi.

## 14. Quy trình điều chỉnh GC có kiểm soát

Một quy trình thực tế:

1. **Xác định mục tiêu:** đặt ngưỡng throughput, p95/p99 latency và memory budget.
2. **Chọn workload đại diện:** gồm tải bình thường, burst, giờ cao điểm và giai đoạn idle.
3. **Đo baseline:** allocation rate, live set, heap used/committed, pause, GC CPU, RSS/PSS và throughput ứng dụng.
4. **Xác định nút thắt:** pause dài, GC quá thường xuyên, live set tăng, heap thiếu headroom hay collector tranh CPU.
5. **Thay đổi một nhóm tham số:** heap limit, ngưỡng thu gom, số worker, chế độ collector hoặc cấu trúc allocation.
6. **Chạy lại cùng workload:** so sánh cùng thời lượng, dữ liệu và giới hạn tài nguyên.
7. **Kiểm tra trade-off:** cải thiện latency có làm giảm throughput hoặc tăng memory footprint không?
8. **Kiểm tra ổn định dài hạn:** theo dõi sau warm-up, khi live set đạt trạng thái ổn định và khi tải biến động.
9. **Giữ cấu hình có bằng chứng:** ghi lại phiên bản runtime, collector, giới hạn heap, môi trường và kết quả.

Không nên thay đổi nhiều tham số cùng lúc rồi suy đoán nguyên nhân. Cũng không nên tối ưu chỉ bằng một microbenchmark ngắn nếu vấn đề xảy ra ở tải dài hạn hoặc trong môi trường container.

## 15. Các lỗi suy luận thường gặp

| Nhận định | Vì sao chưa đủ căn cứ? | Cần kiểm tra |
| --- | --- | --- |
| Heap lớn hơn luôn nhanh hơn | Có thể giảm GC frequency nhưng tăng footprint và memory pressure | Throughput, pause, RSS, commit và OOM |
| Heap nhỏ hơn luôn tiết kiệm RAM | Có thể gây GC dày và tăng CPU/độ trễ | GC frequency, live set và allocation rate |
| Pause ngắn nghĩa là GC tốt hơn | Collector có thể chạy concurrent và tiêu thụ nhiều CPU | GC CPU, application throughput và latency |
| GC chạy nhiều nghĩa là memory leak | Có thể do allocation rate cao dù live set ổn định | Live set sau GC, object retention và allocation profile |
| RSS cao nghĩa là heap đang đầy | RSS có thể gồm native memory, shared pages và allocator retention | Heap used/committed, PSS, native memory |
| GC xong phải trả RAM cho OS | Collector/allocator có thể giữ vùng để tái sử dụng | Heap reserved/committed, RSS và chính sách release |
| Chỉ cần xem pause trung bình | Tail pause hiếm có thể chi phối p99 latency | Max, p95/p99 pause và tương quan request latency |
| Concurrent GC không ảnh hưởng ứng dụng | Collector vẫn dùng CPU, cache và băng thông bộ nhớ | CPU saturation, throughput và barrier overhead |

## 16. Tự kiểm tra

**Câu 1.** Một collector có pause rất ngắn nhưng dùng nhiều CPU chạy đồng thời. Có thể kết luận throughput ứng dụng cao hơn không?

**Trả lời:** Không. Cần đo lượng công việc ứng dụng hoàn tất và CPU time của collector. Pause ngắn chỉ cho biết thời gian dừng trực tiếp thấp.

**Câu 2.** Heap tăng từ 2 GB lên 4 GB và số lần GC giảm. Có chắc cấu hình mới tốt hơn không?

**Trả lời:** Không. Cần kiểm tra RSS, memory budget, pause từng chu kỳ, throughput, p99 latency và hành vi khi tải tăng.

**Câu 3.** Allocation rate cao nhưng live set sau GC ổn định. Điều đó có chứng minh memory leak không?

**Trả lời:** Không. Có thể ứng dụng tạo nhiều object ngắn hạn rồi GC thu hồi được. Cần xem live set và object retention theo thời gian.

**Câu 4.** Vì sao dịch vụ API cần xem p99 latency thay vì chỉ latency trung bình?

**Trả lời:** Một số pause hiếm nhưng dài có thể ảnh hưởng một nhóm request và làm tail latency tăng mạnh dù trung bình vẫn thấp.

**Câu 5.** Generational GC có lợi thế gì khi phần lớn object chỉ sống ngắn?

**Trả lời:** Collector có thể thu gom vùng đối tượng mới thường xuyên mà không phải quét toàn bộ heap mỗi lần, tận dụng giả thuyết nhiều object chết trẻ.

**Câu 6.** Sau GC, heap used giảm nhưng RSS không giảm. Có nhất thiết là lỗi không?

**Trả lời:** Không. Runtime có thể giữ heap/arena và các trang resident để tái sử dụng. Cần phân biệt heap used, committed, reserved và RSS.

**Ghi nhớ:** **Thông lượng** đo công việc hữu ích hoàn thành; **độ trễ** đo thời gian chờ của từng công việc; **dung lượng heap** phản ánh không gian runtime dùng hoặc giữ để quản lý đối tượng. Heap nhỏ có thể làm GC thường xuyên, heap lớn có thể tăng footprint; collector concurrent/incremental có thể giảm pause nhưng tiêu thụ thêm CPU và metadata. Hãy đo allocation rate, live set, pause distribution, GC CPU, throughput và RSS cùng nhau trước khi điều chỉnh GC trong runtime của phần mềm nói chung.
