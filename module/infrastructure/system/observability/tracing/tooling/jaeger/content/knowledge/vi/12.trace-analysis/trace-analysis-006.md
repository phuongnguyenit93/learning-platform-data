# Phân tích đường găng (critical path) của độ trễ toàn yêu cầu

Độ trễ của một request phân tán là thời gian từ lúc thao tác gốc bắt đầu đến khi nó hoàn tất. Trong khoảng thời gian đó, ứng dụng có thể gọi nhiều dịch vụ, truy vấn database, chờ message broker hoặc chạy nhiều nhánh song song. Cộng thời lượng của tất cả span thường cho ra một con số lớn hơn nhiều so với thời gian người dùng thực sự chờ.

**Critical path (đường găng)** là chuỗi công việc và thời gian chờ có quan hệ phụ thuộc quyết định thời điểm request hoàn tất. Phân tích đường găng giúp xác định phần nào thực sự giới hạn độ trễ đầu cuối, phần nào chạy song song và phần nào có thể tối ưu mà chưa làm request nhanh hơn.

Trong Jaeger v2, trace cung cấp timeline, thời lượng span, quan hệ cha-con, attributes và events để phân tích đường găng. Jaeger giúp quan sát dữ liệu; người phân tích vẫn cần hiểu quan hệ phụ thuộc của ứng dụng để xác định nhánh nào thực sự chặn kết quả cuối cùng. Một span dài hoặc có nhiều child span không tự động có nghĩa đó là critical path.

## 1. Độ trễ toàn request và đường găng

Root span thường đại diện cho request hoặc operation cấp cao nhất được instrument. Độ trễ quan sát của root span được tính bằng:

\[
L_{\text{request}} = t_{\text{end,root}} - t_{\text{start,root}}
\]

Đây là thời gian span tồn tại, không nhất thiết bằng toàn bộ thời gian người dùng cảm nhận. Nếu instrumentation bắt đầu sau khi request đã vào hệ thống hoặc kết thúc trước khi response được gửi xong, root span sẽ không bao phủ toàn bộ hành trình đó. Hãy chọn đúng ranh giới operation khi instrument.

Trong một request, các thao tác con có thể:

- Chạy tuần tự: thao tác sau chỉ bắt đầu khi thao tác trước hoàn tất.
- Chạy song song: nhiều nhánh cùng chạy và request chờ một hoặc nhiều nhánh hoàn tất.
- Chạy bất đồng bộ: message được gửi đi, consumer xử lý sau đó, có thể không nằm trong thời gian chờ của request ban đầu.
- Chờ tài nguyên: thread chờ lock, connection pool, queue, network hoặc scheduler dù không có child span tương ứng.

Critical path là đường phụ thuộc dài nhất từ điểm bắt đầu tới điểm hoàn tất của operation. Với các nhánh song song mà request phải chờ tất cả, nhánh hoàn tất muộn nhất quyết định thời điểm tiếp tục. Các nhánh ngắn hơn vẫn tiêu thụ tài nguyên nhưng không cộng toàn bộ thời lượng vào độ trễ đầu cuối.

~~~text
Root request: POST /checkout
  |
  +--> Validate request (25 ms)
  |
  +--> Inventory lookup (310 ms) --------+
  |                                      |
  +--> Pricing lookup (180 ms) ----------+--> Payment (410 ms) --> Serialize
                                                                |
                                                                v
                                                           Response
~~~

Trong ví dụ, Inventory và Pricing chạy song song. Nếu checkout cần cả hai kết quả trước khi thanh toán, request phải chờ nhánh Inventory lâu hơn. Tối ưu Pricing từ 180 ms xuống 100 ms không làm giảm độ trễ toàn request khi Inventory vẫn mất 310 ms. Tối ưu Inventory có thể tác động trực tiếp tới critical path.

## 2. Inclusive duration và exclusive time

Jaeger hiển thị duration của một span từ thời điểm bắt đầu đến thời điểm kết thúc. Đây là **inclusive duration**: thời gian bao gồm cả các child span nằm bên trong khoảng thời gian của nó.

Ví dụ, root span kéo dài 850 ms và có một child span gọi database kéo dài 300 ms. Duration của root vẫn là 850 ms; không thể cộng 850 + 300 rồi kết luận request mất 1.150 ms. Child span đã nằm trong khoảng thời gian của root.

**Exclusive time** (còn gọi là self time trong một số giao diện phân tích) là phần thời gian của span không được bao phủ bởi các child span trực tiếp. Với span có nhiều child span chồng lấn, phải trừ độ dài của hợp các khoảng child, không được cộng duration từng child rồi trừ vì như vậy có thể trừ cùng một khoảng thời gian nhiều lần.

Với span \(S\) có khoảng thời gian \([s_S,e_S]\), tập child interval được cắt theo khoảng của parent:

\[
I_i = [s_i,e_i] \cap [s_S,e_S]
\]

Exclusive time được ước lượng:

\[
T_{\text{exclusive}}(S)
= (e_S-s_S) - \left|\bigcup_i I_i\right|
\]

Trong đó \(\left|\bigcup_i I_i\right|\) là tổng độ dài của hợp các khoảng child span trực tiếp sau khi đã loại phần chồng lấn.

Exclusive time không đồng nghĩa với CPU time. Phần này có thể bao gồm xử lý đồng bộ, chờ lock, chờ connection pool, scheduling, network hoặc thời gian chờ mà ứng dụng chưa tạo child span để mô tả. Nếu cần phân biệt CPU với waiting, phải kết hợp thêm metric runtime, profiler, log và instrumentation chi tiết hơn.

## 3. Đọc timeline để nhận diện thao tác tuần tự và song song

Trong Jaeger UI, mở một trace và quan sát biểu đồ timeline/Gantt:

1. Xác định root span và ghi lại start time, end time cùng duration.
2. Mở rộng cây span để xem các child span theo từng dịch vụ.
3. So sánh thời điểm bắt đầu và kết thúc của các span cùng cấp.
4. Tìm những span nối tiếp nhau và những span có khoảng thời gian chồng lấn.
5. Kiểm tra span cha có chờ kết quả của các nhánh con hay không bằng cách đối chiếu logic ứng dụng.
6. Mở span dài hoặc bất thường để đọc attributes, events và lỗi.

Một số dấu hiệu thường gặp:

| Hình dạng timeline | Cách diễn giải ban đầu |
| --- | --- |
| Các span con nối tiếp nhau, ít hoặc không chồng lấn | Các thao tác có thể đang chạy tuần tự |
| Nhiều span con bắt đầu gần nhau và chồng lấn | Có khả năng ứng dụng chạy song song |
| Root span dài nhưng ít child span | Có thể thiếu instrumentation, có thời gian chờ trong mã cha hoặc chờ tài nguyên |
| Một child span chiếm gần hết thời lượng root | Nhánh đó có khả năng nằm trên critical path |
| Khoảng trống lớn giữa hai child span | Có thể là thời gian xử lý của parent, chờ scheduler, retry hoặc bước chưa được instrument |
| Child span có duration lớn hơn phần còn lại nhưng kết thúc sớm | Có thể là nhánh song song không quyết định thời điểm hoàn tất |

Timeline chỉ cho biết thời gian và cấu trúc span đã được ghi. Nó không tự chứng minh hai thao tác có phụ thuộc nghiệp vụ hay không. Ví dụ, hai child span có timestamp nối tiếp nhau có thể là hai tác vụ độc lập được scheduler chạy lần lượt; ngược lại, hai span chồng lấn có thể thuộc hai nhánh không cần kết quả của nhau. Hãy kết hợp mã xử lý hoặc kiến thức về workflow để xác định dependency.

## 4. Ví dụ tính critical path cho request checkout

Giả sử root span **POST /checkout** kéo dài 850 ms. Timeline có các span con:

| Span | Khoảng thời gian tương đối | Duration | Quan hệ |
| --- | ---: | ---: | --- |
| Validate request | 10–35 ms | 25 ms | Chạy trước các dependency |
| Inventory lookup | 40–350 ms | 310 ms | Song song với Pricing |
| Pricing lookup | 45–225 ms | 180 ms | Song song với Inventory |
| Payment authorize | 360–770 ms | 410 ms | Bắt đầu sau khi Inventory và Pricing hoàn tất |
| Serialize response | 790–820 ms | 30 ms | Chạy trước khi trả response |

Các khoảng thời gian của child span phủ tổng cộng 775 ms. Khoảng còn lại 75 ms thuộc exclusive time của root span, gồm các đoạn trước, giữa và sau những child span. Những đoạn này có thể là xử lý của checkout, điều phối và thời gian chờ chưa được instrument thành span con.

Vì Inventory và Pricing chạy song song, chỉ nhánh chậm hơn quyết định thời điểm hoàn tất nhóm dependency này. Critical path trong ví dụ:

\[
T_{\text{critical}}
= 75 + 25 + \max(310,180) + 410 + 30
= 850\text{ ms}
\]

Pricing mất 180 ms nhưng hoàn tất trước Inventory. Nếu giảm Pricing xuống 100 ms, critical path vẫn là 850 ms. Nếu giảm Inventory từ 310 ms xuống 200 ms, độ trễ ước tính giảm 110 ms. Nếu giảm Inventory xuống 150 ms, Pricing trở thành nhánh chậm hơn và critical path mới là:

\[
75 + 25 + \max(150,180) + 410 + 30
= 720\text{ ms}
\]

Ví dụ này giả định request phải chờ cả Inventory và Pricing, các nhóm thao tác được nối tuần tự như mô tả và phần exclusive time nằm trên luồng điều phối của request. Trong hệ thống thực tế, cần xác nhận các điều kiện phụ thuộc trước khi dùng phép tính này.

## 5. Từ cây span tới đồ thị phụ thuộc

Trace thường được trình bày như cây span cha-con, nhưng xử lý phân tán có thể là một đồ thị phụ thuộc phức tạp hơn:

- Một thao tác có thể tạo nhiều nhánh song song.
- Một consumer có thể xử lý batch gồm nhiều message.
- Một span có thể có links tới nhiều span context khác.
- Một công việc bất đồng bộ có thể bắt đầu sau khi root request đã kết thúc.
- Nhiều service có thể cùng tham gia một bước fan-in hoặc fan-out.

Để tìm critical path chính xác, cần dựng một **dependency DAG** (đồ thị có hướng không chu trình) từ các operation và quan hệ nhân quả thực tế. Mỗi node đại diện cho phần công việc hoặc khoảng chờ không bị tính trùng; cạnh thể hiện thao tác nào phải hoàn tất trước khi thao tác khác có thể tiếp tục.

Với một DAG có trọng số thời gian, critical path là đường có tổng trọng số lớn nhất từ điểm bắt đầu tới điểm hoàn tất. Parent-child và span links là bằng chứng quan trọng để dựng quan hệ, nhưng không phải mọi link đều là dependency chặn request. Một link có thể chỉ biểu thị nguồn gốc hoặc tương quan, không có nghĩa span hiện tại phải đợi span được link hoàn tất.

Quy trình phân tích:

1. Xác định root operation và điều kiện để nó trả kết quả.
2. Liệt kê các operation cần thiết cho kết quả đó.
3. Phân nhóm operation theo quan hệ tuần tự, song song, fan-in hoặc bất đồng bộ.
4. Tách inclusive duration khỏi exclusive time để không cộng trùng thời gian parent-child.
5. Xác định các nhánh mà root phải chờ và nhánh nào có quyền quyết định thời điểm hoàn tất.
6. Tính đường dài nhất trên các phụ thuộc đó, sau đó đối chiếu với root duration.

Nếu tổng critical path nhỏ hơn root duration đáng kể, hãy tìm khoảng chờ chưa được mô tả, instrumentation thiếu, scheduler delay hoặc sai lệch đồng hồ. Nếu phép tính lớn hơn root duration, có thể đã cộng trùng span lồng nhau, cộng các nhánh chạy song song hoặc hiểu sai quan hệ phụ thuộc.

## 6. Phân biệt thời gian xử lý và thời gian chờ

Một span kéo dài 500 ms không nhất thiết tiêu tốn 500 ms CPU. Nó có thể chờ một dependency hoặc tài nguyên bên ngoài trong phần lớn thời gian đó.

Khi mở span dài trong Jaeger, kiểm tra:

- Attributes về hệ thống phụ thuộc, operation, endpoint, mã trạng thái và timeout.
- Events đánh dấu retry, fallback, cache miss hoặc các mốc nội bộ.
- Child span có mô tả lời gọi RPC, database hoặc thao tác queue hay không.
- Khoảng trống giữa các child span và phần exclusive time của parent.
- Metric runtime như CPU, GC pause, thread pool, connection pool và queue depth tại cùng thời điểm.

Ví dụ, span **inventory.reserve** mất 600 ms. Nếu child span gọi database chỉ mất 40 ms, 560 ms còn lại có thể là thời gian chờ connection, lock, retry hoặc logic chưa được instrument. Cần kiểm tra metric connection pool và log cùng trace context trước khi tối ưu truy vấn database.

Một khoảng trống giữa hai span không nhất thiết là lỗi. Nó có thể là thời gian thực thi trong mã chưa được instrument. Hãy bổ sung child span ở ranh giới có ý nghĩa nếu cần phân biệt rõ các bước, nhưng tránh tạo span cho mọi hàm nhỏ khiến trace quá lớn và khó đọc.

## 7. Fan-out, fan-in và công việc song song

Fan-out xảy ra khi một request khởi chạy nhiều nhánh, chẳng hạn lấy tồn kho, giá và khuyến mãi cùng lúc. Fan-in xảy ra khi request chờ hoặc tổng hợp kết quả từ các nhánh đó.

Nếu request phải chờ tất cả nhánh, độ trễ của nhóm gần bằng nhánh hoàn tất muộn nhất cộng thời gian điều phối:

\[
T_{\text{fan-in}} \approx \max(T_1,T_2,\ldots,T_n)
\]

Nếu request chỉ cần một số lượng kết quả tối thiểu, ví dụ chờ hai trong ba replica, critical path phụ thuộc vào nhánh thứ hai hoàn tất chứ không nhất thiết là nhánh chậm nhất. Nếu request dùng timeout và fallback, điều kiện hoàn tất có thể thay đổi khi timeout xảy ra.

Khi phân tích:

- Xác định request chờ tất cả nhánh, một nhánh cụ thể hay một quorum.
- Tìm nhánh kết thúc muộn nhất trong số các nhánh bắt buộc.
- Xác định retry có làm nhánh chậm hơn hoặc tạo thêm thao tác tuần tự không.
- Kiểm tra một nhánh chậm có thực sự giữ response lại hay chỉ chạy nền.
- Đánh giá tác động tới CPU, connection pool và downstream khi tăng song song.

Chạy song song có thể giảm latency nhưng tăng tải đồng thời lên dependency. Nếu nhiều request cùng fan-out tới một database hoặc dịch vụ giới hạn connection, độ trễ của tất cả nhánh có thể tăng do contention. Khi đó, critical path giúp nhận ra điểm nghẽn chung thay vì chỉ tối ưu từng span riêng lẻ.

## 8. Công việc bất đồng bộ, message broker và span links

Một message được publish trong request có thể được consumer xử lý sau đó. Nếu request chỉ cần xác nhận publish, consumer không nằm trên critical path của request ban đầu. Nếu request chờ consumer hoàn tất rồi mới trả response, thời gian chờ message và xử lý consumer có thể nằm trên critical path.

Span link biểu thị quan hệ giữa các span context nhưng không tự chứng minh quan hệ chặn. Khi dùng Jaeger:

1. Xem span producer và thời điểm publish.
2. Tìm consumer span qua trace context hoặc link.
3. Xác định request ban đầu đã kết thúc trước hay sau consumer.
4. Kiểm tra ứng dụng có chờ acknowledgement hoặc kết quả consumer không.
5. Chỉ đưa thời gian queue/consumer vào critical path nếu kết quả của nó thực sự cần cho response được đo.

Độ trễ giữa publish và consume có thể là queue wait, lịch chạy consumer hoặc thời gian broker giữ message. Nếu không có span mô tả bước chờ, khoảng cách timestamp chỉ là một chỉ dấu; cần kết hợp broker metrics như consumer lag, queue age và retry count.

## 9. Sai lệch đồng hồ giữa các dịch vụ

Trace phân tán thường kết hợp timestamp từ nhiều máy hoặc container. Nếu đồng hồ các host không đồng bộ, timeline có thể hiển thị child span bắt đầu trước parent, hai thao tác có thứ tự không hợp lý hoặc duration suy ra từ timestamp không khớp thực tế.

Khi thấy thời gian âm, khoảng chồng lấn bất thường hoặc thứ tự span không hợp lý:

- Kiểm tra đồng bộ thời gian trên node bằng NTP hoặc chrony.
- So sánh log và metric của các dịch vụ tại cùng thời điểm.
- Dùng parent context và quan hệ nghiệp vụ để xác định thứ tự nhân quả, không dựa duy nhất vào timestamp.
- Tránh tính queue delay giữa hai host nếu chưa đánh giá clock skew.
- Kiểm tra timestamp được tạo ở ứng dụng và việc chuyển đổi thời gian trong collector/storage.

Quan hệ cha-con hoặc span link giúp biểu diễn quan hệ nhân quả, nhưng không sửa được timestamp sai. Đồng bộ đồng hồ là điều kiện quan trọng để so sánh thời gian giữa các dịch vụ.

## 10. Sampling và span bị thiếu làm sai lệch đường găng

Critical path chỉ đáng tin khi trace có đủ span của các thao tác quan trọng. Nếu một dịch vụ không instrument, propagation bị đứt hoặc processor lọc span, timeline có thể có khoảng trống lớn và khiến người phân tích quy nhầm thời gian đó cho parent.

Head sampling quyết định giữ trace ngay khi root span bắt đầu. Nếu trace bị loại, Jaeger không có dữ liệu để phân tích. Tail sampling có thể giữ trace dựa trên trạng thái hoặc latency sau khi nhận đủ span, nhưng cần Collector gom dữ liệu của cùng trace và có đủ thời gian chờ quyết định.

Khi phân tích một trace đại diện:

- Xác nhận các dịch vụ quan trọng đều xuất span.
- Kiểm tra trace ID có nhất quán qua HTTP/RPC/message context.
- Kiểm tra processor không lọc nhầm span hoặc attributes cần cho điều tra.
- Đối chiếu số liệu request, span accepted/exported và lỗi exporter.
- So sánh nhiều trace ở cùng endpoint và điều kiện tải để tránh kết luận từ một mẫu bất thường.

Trace thiếu span có thể khiến critical path nhìn ngắn hơn thực tế. Ngược lại, cộng duration của các span lồng nhau hoặc các nhánh song song có thể khiến đường găng bị ước lượng dài hơn thực tế.

## 11. Quy trình tìm bottleneck bằng Jaeger

Một quy trình điều tra thực tế:

1. **Chọn request đại diện:** tìm trace chậm theo service, operation, khoảng thời gian hoặc điều kiện lỗi.
2. **Đo root latency:** ghi lại duration và xác nhận root span bao phủ đúng ranh giới request.
3. **Tìm các nhánh bắt buộc:** đọc span tree, links và logic ứng dụng để xác định các dependency mà response phải chờ.
4. **Đánh dấu tuần tự và song song:** so sánh start/end time của các span và xác minh quan hệ phụ thuộc.
5. **Ước lượng exclusive time:** loại phần thời gian đã được child span bao phủ, tính cả khoảng overlap để tránh trừ hai lần.
6. **Tìm nhánh quyết định:** xác định chuỗi thao tác hoặc nhánh fan-in kết thúc muộn nhất.
7. **Đi sâu vào span dài:** xem attributes, events, retry, timeout và dependency.
8. **Đối chiếu metric:** kiểm tra CPU, GC, connection pool, queue depth, network và storage ở cùng thời điểm.
9. **Đề xuất thay đổi có mục tiêu:** ưu tiên nhánh nằm trên critical path và xác định số millisecond có thể tiết kiệm.
10. **Đo lại:** so sánh p50, p95, p99 và trace sau thay đổi dưới tải tương đương.

Jaeger UI cung cấp timeline và cấu trúc trace để hỗ trợ các bước này. Không nên giả định mọi phiên bản Jaeger tự động tính hoặc hiển thị một con số critical path chuẩn. Với yêu cầu tính toán chính xác hoặc phân tích hàng loạt, có thể xuất dữ liệu trace và dựng dependency DAG bằng công cụ phân tích riêng; cần giữ nguyên timestamp, parent context và links trong quá trình xuất.

## 12. Ví dụ quyết định ưu tiên tối ưu

Giả sử critical path của checkout là:

| Thành phần | Thời gian trên đường găng |
| --- | ---: |
| Xử lý riêng của root span | 75 ms |
| Validate request | 25 ms |
| Nhánh Inventory trong nhóm song song | 310 ms |
| Payment authorize | 410 ms |
| Serialize response | 30 ms |
| **Tổng** | **850 ms** |

Pricing mất 180 ms nhưng chạy song song và kết thúc trước Inventory, nên không được cộng thêm vào đường găng hiện tại.

Các lựa chọn tối ưu:

- Giảm Pricing từ 180 ms xuống 100 ms: không giảm latency đầu cuối trong tình huống hiện tại.
- Giảm Inventory từ 310 ms xuống 250 ms: tiết kiệm khoảng 60 ms nếu các dependency khác không đổi.
- Giảm Payment từ 410 ms xuống 300 ms: tiết kiệm khoảng 110 ms.
- Giảm cả Inventory xuống dưới 180 ms: lúc đó Pricing trở thành nhánh chậm nhất của nhóm song song; tối ưu Inventory thêm nữa chưa làm nhóm này nhanh hơn nếu Pricing vẫn ở 180 ms.

Đây là cách chọn ưu tiên dựa trên tác động đến response. Tuy vậy, một nhánh ngoài critical path vẫn có thể cần tối ưu vì nó tiêu thụ tài nguyên, làm tăng tải hệ thống hoặc trở thành critical path khi lưu lượng thay đổi.

## 13. Các lỗi phân tích critical path thường gặp

| Kết luận sai | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Cộng duration của root và tất cả child span | Child span đã nằm trong inclusive duration của parent | Dùng exclusive time và quan hệ phụ thuộc |
| Cộng tất cả span song song | Các nhánh chồng lấn thời gian | Với nhánh bắt buộc chạy song song, xác định nhánh kết thúc muộn nhất |
| Span dài nhất luôn là bottleneck | Span có thể chạy nền hoặc không chặn response | Xác minh dependency và điều kiện hoàn tất của root |
| Parent exclusive time là CPU time | Nó còn chứa waiting, scheduling và công việc chưa instrument | Đối chiếu profiler và metric runtime |
| Link luôn là quan hệ chặn | Link chỉ biểu thị quan hệ liên kết/nhân quả | Xác minh ứng dụng có chờ span được link hay không |
| Khoảng trống giữa span là network latency | Có thể là xử lý của parent, queue wait hoặc clock skew | Bổ sung instrumentation và kiểm tra đồng hồ/metric |
| Trace có ít span nghĩa là request ít bước | Sampling hoặc processor có thể đã loại span | Kiểm tra sampling, propagation và pipeline |
| Tối ưu span ngắn nhất sẽ làm request nhanh hơn | Span đó có thể không nằm trên đường găng | Ưu tiên thao tác quyết định thời điểm hoàn tất |

## 14. Bài thực hành

Tạo một dịch vụ checkout có root span **POST /checkout** và các child span **validate**, **inventory.lookup**, **pricing.lookup**, **payment.authorize** và **serialize**. Cấu hình Inventory và Pricing chạy song song; Payment chỉ bắt đầu sau khi cả hai hoàn tất. Gửi trace qua OTLP tới Jaeger v2.

Thực hiện:

1. Tìm một trace thành công và ghi lại root duration.
2. Dùng timeline xác định các span tuần tự và các span song song.
3. Tính exclusive time của root bằng cách lấy root duration trừ hợp các khoảng child span.
4. Xác định nhánh chậm hơn giữa Inventory và Pricing.
5. Tính critical path theo chuỗi validate, nhánh song song chậm nhất, Payment và Serialize cùng phần exclusive time phù hợp.
6. Tăng độ trễ Pricing nhưng giữ nó ngắn hơn Inventory. Quan sát vì sao root latency ít thay đổi.
7. Tăng độ trễ Inventory vượt Payment hoặc làm Payment chậm hơn. Xác định nhánh nào trở thành bottleneck.
8. Bổ sung một khoảng chờ không có child span, sau đó thêm instrumentation cho bước chờ để phân biệt xử lý với waiting.
9. Đối chiếu trace với metric runtime và kiểm tra đồng bộ đồng hồ nếu timeline giữa các dịch vụ không hợp lý.

Người học hoàn thành khi giải thích được root latency, inclusive duration và exclusive time; phân biệt được thao tác tuần tự, song song và bất đồng bộ; xác định được nhánh quyết định thời gian trả response; và đề xuất được thay đổi có tác động đo lường được tới critical path.

## 15. Tài liệu tham khảo

- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): xem trace, span và timeline trong Jaeger UI.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): mô hình ingest, storage và query của Jaeger v2.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, parent-child và context.
- [OpenTelemetry – Trace API](https://opentelemetry.io/docs/specs/otel/trace/api/): timestamp, span context, links và span lifecycle.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): quan hệ trace qua ranh giới dịch vụ.
- [OpenTelemetry – Sampling](https://opentelemetry.io/docs/concepts/sampling/): tác động của sampling tới dữ liệu trace được lưu.
