# Hành vi không được bảo đảm và giới hạn chẩn đoán của runtime

Khi một chương trình chạy, người phát triển thường dựa vào những điều đã quan sát được: một thao tác có vẻ luôn hoàn tất trong vài mili giây, một thread thường được đánh thức trước thread khác, một tệp tạm thường tự biến mất sau khi tiến trình kết thúc, hoặc một lỗi chỉ xuất hiện khi tải cao. Nhưng điều đã xảy ra trong vài lần chạy không tự trở thành cam kết của runtime. Khi môi trường, lịch thực thi, phiên bản, tải hoặc trạng thái tài nguyên thay đổi, chương trình có thể biểu hiện khác.

Muốn xử lý lỗi và phục hồi đúng, cần phân biệt **điều được bảo đảm bởi hợp đồng**, **điều chỉ thường xảy ra**, **điều phụ thuộc implementation hoặc môi trường**, và **điều không có kết quả được bảo đảm**. Đồng thời phải hiểu giới hạn của log, stack trace, dump, metric và tracing: chúng cung cấp bằng chứng về một phần trạng thái đã quan sát, nhưng hiếm khi tự chứng minh toàn bộ nguyên nhân. Một chẩn đoán đáng tin cần tách sự kiện đã biết khỏi giả thuyết, kiểm tra các ranh giới quan sát và chọn biện pháp phục hồi phù hợp với mức độ chắc chắn.

Trong module **RUNTIME_FUNDAMENTALS**, bài này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các thuật ngữ như *undefined behavior* có ý nghĩa chính thức trong một số đặc tả ngôn ngữ hoặc nền tảng; không nên áp chúng như một nhãn chung cho mọi hành vi lạ của runtime. Trọng tâm ở đây là hợp đồng vận hành, tính không xác định, giới hạn quan sát và cách xây dựng hệ thống có thể phục hồi.

## 1. Hợp đồng và điều runtime thực sự bảo đảm

### 1.1. Hợp đồng là ranh giới của kỳ vọng

Một runtime, API, giao thức hoặc dịch vụ thường định nghĩa một **contract** (hợp đồng): đầu vào được chấp nhận, trạng thái hợp lệ, kết quả có thể trả về, lỗi có thể phát sinh, thứ tự thao tác và những điều kiện mà thành phần sử dụng được phép dựa vào.

Ví dụ, một API có thể bảo đảm:

- Một thao tác trả về mã thành công khi dữ liệu đã được chấp nhận vào buffer nội bộ.
- Một callback hoàn tất được gọi tối đa một lần.
- Một mutex chỉ có một owner tại một thời điểm.
- Một stream trả số byte thực tế đã đọc, có thể nhỏ hơn số byte yêu cầu.
- Một giao dịch đã commit sẽ tồn tại theo mức durability được công bố.

Các cam kết này có phạm vi cụ thể. “Dữ liệu đã được chấp nhận vào buffer” không đồng nghĩa dữ liệu đã đến thiết bị; “callback được gọi tối đa một lần” không có nghĩa callback chắc chắn được gọi trong mọi trường hợp.

### 1.2. Điều quan sát được không tự là contract

Giả sử một chương trình chạy thử 1.000 lần và thấy worker A luôn được scheduler chạy trước worker B. Nếu tài liệu không cam kết thứ tự đó, chương trình không được dựa vào nó. Một phiên bản runtime mới, số core khác hoặc tải hệ thống khác có thể làm thứ tự thay đổi.

~~~text
Quan sát trong một môi trường:
  A thường chạy trước B
          │
          ▼
Không đủ để kết luận:
  Runtime bảo đảm A luôn chạy trước B
~~~

Một hành vi lặp lại thường xuyên có thể chỉ là kết quả tình cờ của implementation, tải, timing hoặc phần cứng hiện tại.

### 1.3. Các lớp hợp đồng

Một chương trình có thể phụ thuộc vào nhiều lớp:

| Lớp | Ví dụ về điều được định nghĩa |
|---|---|
| Ứng dụng | Quy tắc nghiệp vụ, thứ tự thao tác, trạng thái hợp lệ |
| Runtime/API | Semantics của task, stream, lock, callback, exception |
| Hệ điều hành | Quyền truy cập, process lifecycle, file handle, signal |
| Giao thức | Framing, ACK, timeout, ordering, retry |
| Lưu trữ/thiết bị | Atomicity, durability, cache và lỗi thiết bị |
| Phần cứng | Kiến trúc bộ nhớ, instruction behavior, giới hạn thiết bị |

Một bảo đảm ở lớp này không tự mở rộng sang lớp khác. Ví dụ, giao thức mạng có thể bảo đảm byte được giao theo thứ tự trên một kết nối nhưng không bảo đảm ứng dụng xử lý message theo thứ tự nếu server đưa chúng vào nhiều worker.

### 1.4. Đọc contract theo điều kiện

Cam kết thường chỉ đúng khi một số điều kiện được thỏa mãn:

- Handle còn mở và thuộc đúng owner.
- Dữ liệu đầu vào nằm trong phạm vi được hỗ trợ.
- Caller tuân thủ quy tắc đồng bộ.
- Hệ thống không vượt quota hoặc giới hạn tài nguyên.
- API được dùng đúng thread hoặc executor.
- Transaction và storage sync hoàn tất theo quy trình.

Khi điều kiện không còn đúng, không thể tiếp tục áp dụng kết luận của contract như thể không có gì thay đổi.

## 2. Các mức độ cam kết và hành vi không xác định

### 2.1. Được đặc tả và được bảo đảm

Một hành vi được đặc tả khi contract mô tả rõ điều kiện và kết quả. Nếu caller tuân thủ tiền điều kiện, caller có thể dựa vào hậu điều kiện đã công bố.

Ví dụ: một API queue bảo đảm FIFO cho các phần tử đã enqueue thành công trong cùng một producer theo một phạm vi cụ thể. Chương trình có thể dựa vào thứ tự đó trong đúng phạm vi được nêu.

### 2.2. Phụ thuộc implementation hoặc môi trường

Một số chi tiết có thể khác giữa implementation, hệ điều hành, kiến trúc hoặc cấu hình:

- Kích thước buffer mặc định.
- Số worker trong pool.
- Chính sách ưu tiên scheduler.
- Cách runtime chọn executor cho continuation.
- Giới hạn số file handle.
- Cách hệ thống xử lý một loại lỗi thiết bị.

Nếu contract công bố rằng một chi tiết do implementation lựa chọn, chương trình phải đọc cấu hình hoặc tài liệu của implementation đang chạy, hoặc tránh phụ thuộc vào chi tiết đó.

### 2.3. Unspecified behavior

Trong một số đặc tả chính thức, *unspecified behavior* chỉ trường hợp đặc tả cho phép nhiều khả năng mà không yêu cầu implementation phải chọn hay công bố một lựa chọn cố định. Chương trình phải hoạt động đúng với mọi kết quả được phép.

Ở mức runtime nói chung, có thể dùng cách diễn đạt rộng hơn là **hành vi không được quy định đủ chi tiết**. Nhưng không nên tự gắn nhãn thuật ngữ chính thức nếu contract không dùng thuật ngữ đó.

Ví dụ khái niệm: nếu một API không cam kết thứ tự giữa hai task độc lập, task A có thể chạy trước B hoặc B trước A. Cả hai đều hợp lệ; logic ứng dụng không được yêu cầu một thứ tự không có trong hợp đồng.

### 2.4. Implementation-defined behavior

Trong những đặc tả có dùng thuật ngữ *implementation-defined behavior*, implementation được phép chọn một trong các hành vi và phải tài liệu hóa lựa chọn đó. Điều quan trọng là lựa chọn có thể khác giữa implementation, nhưng người dùng có thể tìm thấy lựa chọn trong tài liệu tương ứng.

Trong thực tế vận hành, hãy xác định phiên bản runtime, hệ điều hành, cấu hình và tài liệu implementation thay vì suy ra hành vi từ một máy khác.

### 2.5. Undefined behavior

*Undefined behavior* là thuật ngữ có nghĩa chính thức trong một số đặc tả, đặc biệt ở cấp ngôn ngữ hoặc nền tảng: khi chương trình vi phạm điều kiện được quy định, đặc tả không đặt ra yêu cầu về hành vi tiếp theo.

Điều này không đơn giản có nghĩa “runtime sẽ báo lỗi” hoặc “chương trình chắc chắn crash”. Kết quả có thể biểu hiện bất kỳ cách nào, và việc quan sát thấy một kết quả ổn định không làm hành vi trở nên hợp lệ.

Không nên gọi mọi race condition, timeout, lỗi mạng hoặc hành vi khác nhau giữa hệ điều hành là undefined behavior theo nghĩa chính thức. Hãy dùng thuật ngữ đúng với contract đang xét.

### 2.6. So sánh các mức

| Mức | Ý nghĩa | Cách thiết kế |
|---|---|---|
| Được bảo đảm | Contract xác định kết quả hoặc giới hạn rõ | Có thể dựa vào trong điều kiện đã nêu |
| Implementation-defined | Implementation chọn và công bố lựa chọn | Kiểm tra tài liệu/cấu hình của implementation |
| Unspecified | Nhiều kết quả được phép, không có lựa chọn cố định bắt buộc | Không phụ thuộc một kết quả cụ thể |
| Không được contract quy định | Thiếu cam kết ở phạm vi đang dùng | Tránh suy đoán; yêu cầu contract rõ hơn hoặc xử lý mọi khả năng |
| Undefined behavior theo đặc tả | Không có yêu cầu về hành vi sau khi vi phạm điều kiện | Loại bỏ nguyên nhân; không cố phục hồi bằng cách dựa vào biểu hiện quan sát |

## 3. Hành vi phụ thuộc môi trường

### 3.1. Runtime không hoạt động trong khoảng trống

Hành vi thực tế phụ thuộc vào:

- Phiên bản runtime và thư viện.
- Hệ điều hành và kernel.
- Kiến trúc CPU và memory model.
- Số core và cấu hình scheduler.
- Dung lượng RAM, swap và giới hạn tiến trình.
- Loại filesystem và thiết bị lưu trữ.
- Mạng, proxy, DNS và dịch vụ bên ngoài.
- Environment variables, quyền và sandbox.
- Tải hệ thống và các tiến trình cạnh tranh tài nguyên.

Hai máy chạy cùng binary có thể có kết quả vận hành khác nhau nếu một trong các điều kiện trên khác.

### 3.2. Timing và scheduling

Các chương trình đồng thời thường không có một thứ tự thực thi cố định giữa các task độc lập. Timing bị ảnh hưởng bởi scheduler, interrupt, I/O completion, cache miss, page fault và tải của hệ thống.

Một race condition có thể không xuất hiện trong test nhẹ nhưng xuất hiện khi:

- Số worker tăng.
- Thread bị preempt ở một điểm khác.
- I/O hoàn tất nhanh hoặc chậm hơn.
- Logging thay đổi timing.
- CPU có số core hoặc memory topology khác.

Không nên coi việc lỗi “không tái hiện trên máy dev” là bằng chứng lỗi đã biến mất.

### 3.3. Resource exhaustion

Một thao tác từng thành công có thể thất bại khi:

- Hết bộ nhớ.
- Hết file descriptor/handle.
- Hết connection pool slot.
- Queue đầy.
- Hết dung lượng đĩa hoặc quota.
- Hết worker hoặc thread slot.
- Bị giới hạn CPU/time bởi container hoặc supervisor.

Nếu contract cho phép lỗi tài nguyên, ứng dụng cần xử lý lỗi đó như một kết quả có thể xảy ra, không xem là bất khả thi chỉ vì môi trường test chưa gặp.

### 3.4. Platform differences

Các nền tảng có thể khác về:

- Case sensitivity của filesystem.
- Quyền và cách xóa file đang mở.
- Signal và process termination.
- Kích thước kiểu dữ liệu hoặc alignment.
- Newline và encoding mặc định.
- Semantics của rename và durability.
- Chính sách scheduling và priority.

Phần mềm đa nền tảng nên dựa vào abstraction/contract được hỗ trợ và kiểm tra các khác biệt có ảnh hưởng đến tính đúng đắn.

## 4. Fault, error và failure

### 4.1. Fault là nguyên nhân hoặc điều kiện lỗi

**Fault** là khiếm khuyết hoặc điều kiện bất thường có thể gây ra sai lệch. Ví dụ:

- Một bit bị lỗi trong bộ nhớ hoặc lưu trữ.
- Một dependency ngừng phản hồi.
- Một thread truy cập dữ liệu không đúng đồng bộ.
- Cấu hình sai.
- Dữ liệu đầu vào bị hỏng.
- Một giả định về thứ tự thực thi không đúng.

### 4.2. Error là trạng thái sai được phát hiện

**Error** là trạng thái hoặc kết quả không đúng mà một thành phần phát hiện được. Ví dụ, checksum không khớp, file không mở được, request timeout hoặc transaction bị rollback.

Error có thể được phát hiện ngay, phát hiện muộn hoặc không được phát hiện.

### 4.3. Failure là dịch vụ không đáp ứng yêu cầu

**Failure** là biểu hiện bên ngoài khi hệ thống không cung cấp hành vi mà người dùng hoặc thành phần khác mong đợi. Ví dụ:

- Tiến trình dừng.
- Request không có response đúng hạn.
- Dữ liệu trả về sai.
- Một side effect xảy ra hai lần.
- Hệ thống tiếp tục chạy nhưng không xử lý được công việc.

~~~text
Fault
  │ có thể kích hoạt
  ▼
Error
  │ có thể lan truyền
  ▼
Failure

Không phải mọi fault đều được phát hiện.
Không phải mọi error đều dẫn đến failure.
~~~

Một hệ thống có thể che chắn fault hoặc phục hồi error trước khi người dùng quan sát failure. Ngược lại, một fault không được phát hiện có thể tạo silent data corruption.

### 4.4. Failure mode khác nhau

| Failure mode | Biểu hiện |
|---|---|
| Fail-stop | Thành phần dừng và không tiếp tục cung cấp dịch vụ |
| Crash failure | Tiến trình hoặc node kết thúc bất ngờ |
| Omission failure | Không gửi, nhận hoặc xử lý một thông điệp dự kiến |
| Timing failure | Phản hồi quá sớm, quá muộn hoặc ngoài deadline |
| Value/response failure | Thành phần trả kết quả sai hoặc không hợp lệ |
| Fail-slow | Thành phần vẫn hoạt động nhưng chậm bất thường |
| Partial failure | Một phần hệ thống lỗi trong khi phần khác vẫn chạy |

Phân loại giúp chọn biện pháp. Restart có thể xử lý crash, nhưng không sửa response sai; retry có thể giúp omission tạm thời, nhưng có thể làm lặp side effect; timeout phát hiện timing failure nhưng không chứng minh thao tác đã dừng.

## 5. Partial failure và trạng thái không chắc chắn

### 5.1. Một phần hệ thống có thể lỗi trong khi phần khác vẫn chạy

Trong phần mềm phân tán, một client có thể mất kết nối đến server trong khi server vẫn hoạt động. Một service có thể truy cập database nhưng không truy cập được message broker. Một worker có thể hoàn tất xử lý nhưng không gửi được ACK.

Đây là **partial failure**: không có một trạng thái toàn cục đơn giản “hệ thống còn sống” hoặc “hệ thống đã chết”.

### 5.2. Timeout không cho biết kết quả cuối

Nếu client timeout sau khi gửi request, server có thể:

- Chưa nhận request.
- Đang xử lý.
- Đã commit nhưng response mất.
- Đã thất bại nhưng chưa gửi lỗi.

Client chỉ biết không nhận được phản hồi trong deadline. Nó không thể suy ra chắc chắn trạng thái nghiệp vụ.

### 5.3. Unknown outcome cần được biểu diễn

Nếu hệ thống không thể xác định thao tác đã xảy ra hay chưa, hãy giữ trạng thái **unknown outcome** thay vì ép thành success hoặc failure.

Các cách giải quyết có thể gồm:

- Tra cứu operation ID.
- Dùng idempotency key để retry an toàn.
- Đối soát với nguồn dữ liệu có thẩm quyền.
- Chờ trạng thái cuối được công bố.
- Chuyển sang xử lý thủ công nếu side effect không thể tự xác định.

### 5.4. Không dùng một health check để kết luận mọi thứ

Liveness chỉ cho biết tiến trình còn sống theo phép kiểm tra. Readiness cho biết nó có sẵn sàng nhận việc. Dependency health cho biết một dependency có phản hồi. Những kiểm tra này không chứng minh một request cụ thể đã commit hoặc dữ liệu đã đúng.

## 6. Nondeterminism và lỗi khó tái hiện

### 6.1. Nondeterminism là gì?

**Nondeterminism** là tình huống cùng một đầu vào hoặc cùng một thao tác logic có thể tạo kết quả khác nhau do yếu tố thay đổi như lịch thực thi, timing, dữ liệu bên ngoài hoặc thứ tự sự kiện.

Không phải mọi nondeterminism đều là lỗi. Một hệ thống concurrent có thể cho phép nhiều thứ tự thực thi hợp lệ. Lỗi xuất hiện khi chương trình dựa vào một thứ tự không được bảo đảm hoặc không bảo vệ invariant trước các interleaving hợp lệ.

### 6.2. Heisenbug

**Heisenbug** là cách gọi không chính thức cho lỗi thay đổi hoặc biến mất khi ta quan sát, debug hoặc thêm instrumentation. Ví dụ:

- Thêm log làm thay đổi timing và race không còn xuất hiện.
- Debugger làm thread chạy chậm hơn.
- Bật tracing làm tăng latency và thay đổi thứ tự hoàn tất.
- Chạy test lặp lại vô tình thay đổi lịch scheduler.

Không nên kết luận rằng instrumentation “sửa” lỗi. Nó có thể chỉ làm thay đổi điều kiện kích hoạt.

### 6.3. Race condition

Race condition xảy ra khi kết quả phụ thuộc vào thứ tự hoặc timing của các thao tác cạnh tranh. Nếu có data race theo memory model cụ thể, hậu quả có thể nghiêm trọng hơn việc chọn một thứ tự khác; cần tuân theo contract của runtime/ngôn ngữ liên quan.

Ví dụ khái niệm:

~~~text
Thread A: kiểm tra state == READY
Thread B: chuyển state sang STOPPING
Thread A: sử dụng resource đã bị đóng
~~~

Nếu check và use không được đồng bộ thành một thao tác hợp lệ, A có thể dùng tài nguyên sau khi B đã đóng.

### 6.4. Timing bug không nhất thiết là race data

Một lỗi có thể đến từ deadline, timeout, thứ tự message, retry hoặc trạng thái bên ngoài thay đổi, dù không có truy cập bộ nhớ đồng thời sai. Cần xác định loại cạnh tranh: memory race, resource race, protocol race hay timing race.

## 7. Giới hạn của log

### 7.1. Log chỉ ghi những gì ứng dụng quyết định ghi

Log không phải bản ghi toàn bộ sự thật. Nó chỉ chứa các sự kiện mà code hoặc runtime đã ghi lại, trong phạm vi cấu hình và khả năng thu thập.

Một lỗi có thể xảy ra giữa hai dòng log. Nếu không có event tương ứng, việc log không có dòng lỗi không chứng minh lỗi không xảy ra.

### 7.2. Log có thể mất hoặc đến muộn

Log có thể được buffer, ghi bất đồng bộ, gửi qua mạng hoặc gom theo batch. Khi process crash, phần log còn trong buffer có thể mất. Log collector có thể nhận trễ hoặc drop dữ liệu khi quá tải.

Thứ tự hiển thị log cũng có thể khác thứ tự sự kiện thực tế nếu nhiều thread ghi đồng thời hoặc các máy có đồng hồ lệch nhau.

### 7.3. Timestamp không phải thứ tự tuyệt đối

Đồng hồ wall-clock có thể bị điều chỉnh bởi đồng bộ thời gian, người quản trị hoặc môi trường ảo. Hai máy có thể lệch thời gian. Vì vậy, timestamp đơn thuần không đủ để xác định thứ tự chính xác của sự kiện phân tán.

Có thể kết hợp:

- Monotonic clock để đo thời lượng trong một tiến trình.
- Sequence number hoặc logical clock để biểu diễn thứ tự theo giao thức.
- Correlation/trace ID để nối sự kiện thuộc cùng một thao tác.
- Timestamp để hỗ trợ con người đối chiếu gần đúng.

### 7.4. Log có thể làm thay đổi hành vi

Logging tốn CPU, lock, I/O và bộ nhớ. Thêm log vào vùng cạnh tranh có thể làm thay đổi timing, giảm hoặc tăng xác suất race. Logging quá nhiều còn có thể làm đầy đĩa hoặc gây backpressure.

Log nên có mức độ phù hợp, cấu trúc ổn định, giới hạn dung lượng và tránh chứa secret hoặc dữ liệu cá nhân không cần thiết.

## 8. Giới hạn của stack trace và crash dump

### 8.1. Stack trace cho biết gì?

Stack trace thường mô tả chuỗi frame đang hoạt động tại thời điểm lấy mẫu hoặc tại thời điểm exception/crash được ghi nhận. Nó có thể giúp xác định đường gọi, nhưng không nhất thiết cho biết:

- Toàn bộ lịch sử đã dẫn đến lỗi.
- Thread nào trước đó đã thay đổi dữ liệu.
- Request bên ngoài nào kích hoạt lỗi.
- Tác dụng phụ nào đã commit.
- Vì sao trạng thái đã trở nên sai.

### 8.2. Stack trace có thể thiếu hoặc không chính xác hoàn toàn

Một số frame có thể bị tối ưu hóa, inline, loại bỏ symbol hoặc không thể unwind do stack corruption. Dump có thể không chứa đủ memory, module hoặc symbol để diễn giải chính xác.

Nếu không có symbol phù hợp với đúng binary và đúng build, địa chỉ trong dump có thể khó ánh xạ về hàm hoặc dòng mã.

### 8.3. Dump là ảnh chụp một thời điểm

Crash dump hoặc memory dump ghi lại một phần trạng thái tại thời điểm thu thập. Nó không tự ghi lại mọi sự kiện trước đó và có thể không chứa dữ liệu nằm ở máy khác hoặc trong dịch vụ bên ngoài.

Dump cũng có thể chứa secret, token, nội dung người dùng hoặc dữ liệu nhạy cảm. Cần giới hạn quyền truy cập, thời gian lưu, nơi chuyển và quy trình redaction.

### 8.4. Một stack trace không chứng minh root cause

Frame trên cùng có thể là nơi lỗi được phát hiện, không phải nơi tạo ra lỗi. Ví dụ, một hàm đọc dữ liệu có thể phát hiện cấu trúc đã bị hỏng từ thao tác ghi trước đó ở một thread khác.

Phân tích root cause cần kết hợp stack, log, trace, input, state transition, version và điều kiện môi trường.

## 9. Giới hạn của metrics, tracing và telemetry

### 9.1. Metrics là phép tổng hợp

Metric như CPU utilization, request latency, queue depth hoặc error rate giúp nhận biết xu hướng và bất thường. Nhưng metric tổng hợp không cho biết chính xác request nào hoặc thao tác nào tạo ra vấn đề.

Một CPU utilization thấp không chứng minh ứng dụng khỏe; tiến trình có thể đang deadlock hoặc chờ dependency. CPU cao cũng không tự chứng minh có infinite loop; có thể là workload hợp lệ hoặc retry storm.

### 9.2. Distributed tracing có thể thiếu span

Trace nối các span qua service, nhưng có thể thiếu một phần do sampling, exporter failure, context propagation sai hoặc component không instrument. Trace không đầy đủ không có nghĩa thành phần đó không được thực thi.

Trace ID giúp nối thao tác nhưng không tự bảo đảm thứ tự chính xác giữa các máy hoặc chứng minh transaction đã commit.

### 9.3. Sampling và aggregation

Sampling giảm chi phí telemetry nhưng có thể bỏ qua đúng request hiếm gây lỗi. Aggregation có thể che mất outlier hoặc nhóm lỗi khác nhau thành cùng một chỉ số.

Với sự cố hiếm, cần chiến lược giữ lại dữ liệu có chọn lọc, ví dụ tăng sampling khi có lỗi, ghi operation ID và lưu metadata tối thiểu để tra cứu.

### 9.4. Observability không thay thế correctness

Có log, metric và trace không làm hệ thống tự đúng. Observability giúp nhìn thấy trạng thái và điều tra; correctness cần contract, invariant, synchronization, transaction và validation.

## 10. Phân biệt triệu chứng, tương quan và nguyên nhân

### 10.1. Triệu chứng

Triệu chứng là điều quan sát được:

- Request timeout tăng.
- Một worker dừng phản hồi.
- Queue depth tăng.
- Process restart.
- Checksum mismatch.
- Một số khách hàng nhận dữ liệu cũ.

### 10.2. Tương quan

Hai sự kiện có thể xuất hiện cùng thời điểm, ví dụ CPU tăng khi request timeout. Điều này chưa chứng minh CPU tăng gây timeout; cả hai có thể cùng do retry storm hoặc dependency chậm.

### 10.3. Root cause

Root cause là điều kiện hoặc chuỗi điều kiện thực sự tạo ra failure trong phạm vi điều tra. Một sự cố có thể có nhiều nguyên nhân góp phần:

- Một assumption về ordering không được bảo đảm.
- Một queue không có giới hạn.
- Retry thiếu backoff.
- Một lock được giữ trong lúc chờ I/O.
- Một dependency chậm và không có deadline tổng thể.

### 10.4. Viết kết luận có mức độ chắc chắn

Nên phân biệt:

- **Đã xác nhận:** có bằng chứng trực tiếp và đủ phạm vi.
- **Có khả năng:** nhiều bằng chứng phù hợp nhưng còn giả thuyết khác.
- **Chưa xác định:** dữ liệu quan sát không đủ phân biệt các khả năng.
- **Bị bác bỏ:** bằng chứng không phù hợp với giả thuyết.

Không nên viết “nguyên nhân chắc chắn là X” nếu chỉ có một timestamp tương quan hoặc một stack frame.

## 11. Khôi phục không đồng nghĩa che giấu lỗi

### 11.1. Recovery cần giữ invariant

Một hệ thống phục hồi đúng phải đưa trạng thái trở lại một trạng thái hợp lệ theo contract. Restart process có thể giải phóng một số tài nguyên, nhưng không tự khôi phục transaction dang dở hoặc sửa dữ liệu đã hỏng.

### 11.2. Fail fast và fail safe

- **Fail fast:** phát hiện điều kiện không hợp lệ và dừng sớm thay vì tiếp tục tạo trạng thái khó kiểm soát.
- **Fail safe:** khi không thể tiếp tục bình thường, chuyển về trạng thái an toàn theo nghiệp vụ.

Ví dụ, nếu cấu hình bảo mật không đọc được, một dịch vụ có thể từ chối khởi động thay vì dùng cấu hình mặc định yếu. Một thiết bị điều khiển có thể chuyển về trạng thái an toàn khi mất liên lạc.

Không phải hệ thống nào cũng nên fail fast ngay lập tức; cần cân nhắc khả năng chịu lỗi và tác động nghiệp vụ.

### 11.3. Containment

**Fault containment** giới hạn phạm vi ảnh hưởng của lỗi:

- Cô lập worker lỗi.
- Đặt giới hạn thời gian và tài nguyên cho task.
- Tách process hoặc sandbox.
- Dùng bounded queue.
- Cách ly dữ liệu đầu vào lỗi.
- Không chia sẻ trạng thái mutable quá rộng.

Containment giúp một lỗi cục bộ không lan thành failure toàn hệ thống.

### 11.4. Recovery theo mức

Một số mức phục hồi:

1. Retry một thao tác idempotent.
2. Khởi động lại một worker hoặc connection.
3. Recreate cache có thể tái tạo.
4. Rollback transaction chưa commit.
5. Replay message từ durable queue.
6. Khôi phục checkpoint.
7. Restart process hoặc instance.
8. Chuyển sang failover hoặc chế độ degraded.
9. Đối soát hoặc phục hồi dữ liệu từ nguồn có thẩm quyền.

Chọn mức nhỏ nhất có thể khôi phục invariant. Restart toàn bộ tiến trình có thể làm gián đoạn dịch vụ và không xử lý được lỗi dữ liệu đã commit sai.

## 12. Retry, fallback và nguy cơ tạo lỗi mới

### 12.1. Retry có thể khuếch đại lỗi

Khi dependency chậm, retry ngay lập tức làm tăng tải và tạo thêm timeout. Một lỗi ban đầu nhỏ có thể biến thành outage rộng hơn.

Retry cần:

- Phân loại lỗi có thể thử lại.
- Backoff và jitter.
- Deadline tổng thể.
- Retry budget.
- Idempotency hoặc deduplication với side effect.

### 12.2. Fallback có thể làm dữ liệu sai lệch

Fallback dùng cache hoặc giá trị mặc định có thể giữ dịch vụ hoạt động, nhưng cần ghi nhận dữ liệu cũ hoặc độ chính xác giảm. Nếu fallback không phù hợp với nghiệp vụ, nó có thể biến lỗi rõ ràng thành kết quả sai khó phát hiện.

### 12.3. Circuit breaker

Circuit breaker có thể ngừng gọi dependency đang lỗi liên tục để tránh làm tình trạng xấu hơn. Nhưng mở circuit không sửa dependency và không tự giải quyết request đang có kết quả chưa xác định.

### 12.4. Không retry lỗi không thể phục hồi bằng retry

Validation error, permission denied hoặc version conflict thường cần sửa đầu vào, cấp quyền hoặc đọc lại trạng thái. Gửi cùng request lặp lại chỉ tạo tải mà không thay đổi điều kiện.

## 13. Reproducibility và điều tra lỗi khó tái hiện

### 13.1. Ghi lại điều kiện môi trường

Để so sánh hai lần chạy, cần lưu những thông tin có liên quan:

- Build/version và dependency version.
- OS, kernel, architecture.
- Cấu hình runtime và feature flags.
- Giới hạn CPU/RAM/handle/quota.
- Cấu hình thread pool, queue và timeout.
- Input hoặc fingerprint của input.
- Operation/correlation ID.
- Trạng thái dependency và network.
- Thời điểm và sequence của các sự kiện quan trọng.

Không cần thu thập mọi thông tin trong mọi request; chọn metadata đủ để phân biệt các giả thuyết và tuân thủ chính sách dữ liệu.

### 13.2. Deterministic replay

Nếu hệ thống có thể lưu event đầu vào, sequence và trạng thái cần thiết, có thể tái phát lại một phần luồng sự kiện để điều tra. Tuy nhiên, replay chỉ tái hiện chính xác nếu những yếu tố ảnh hưởng đến kết quả cũng được kiểm soát hoặc mô phỏng:

- Thứ tự event.
- Kết quả dependency.
- Clock/timer.
- Random seed.
- Scheduling hoặc interleaving liên quan.
- State ban đầu.

Replay một log nghiệp vụ không nhất thiết tái tạo chính xác race ở mức thread.

### 13.3. Fault injection

Fault injection chủ động tạo điều kiện lỗi trong môi trường kiểm thử:

- Ngắt kết nối.
- Tăng latency.
- Trả lỗi hoặc response không đầy đủ.
- Làm đầy queue hoặc disk quota.
- Dừng worker giữa các giai đoạn.
- Kill process tại các điểm checkpoint.
- Làm dependency chậm hoặc không phản hồi.

Mục tiêu là xác minh hệ thống giữ invariant và phục hồi theo contract, không chỉ kiểm tra đường chạy thành công.

### 13.4. Stress test và repeated test

Lặp test với concurrency, tải và timing khác nhau có thể tăng cơ hội kích hoạt lỗi. Nhưng test không tái hiện được lỗi không chứng minh lỗi không tồn tại. Cần kết hợp kiểm tra logic, instrumentation, fault injection và phân tích contract.

### 13.5. Không để instrumentation trở thành điều kiện bắt buộc

Nếu lỗi biến mất khi bật debug hoặc log, hãy xem đó là manh mối về timing hoặc layout, không phải bằng chứng đã sửa. Có thể cần sampling ít tác động, ring buffer, trace có điều kiện hoặc tái hiện trên build gần production.

## 14. Giới hạn của kiểm tra và test

### 14.1. Test chỉ bao phủ các trường hợp đã chạy

Một bộ test pass chứng minh các trường hợp được chạy trong điều kiện đó đã pass. Nó không chứng minh mọi lịch thực thi, mọi đầu vào, mọi môi trường hoặc mọi failure mode đều đúng.

### 14.2. Test có thể không phản ánh production

Production có thể khác test về:

- Dung lượng dữ liệu.
- Số client và worker.
- Độ trễ mạng.
- Tỷ lệ lỗi dependency.
- Quyền truy cập.
- Quota và giới hạn tài nguyên.
- Phiên bản OS/runtime.
- Thời gian chạy và chu kỳ cập nhật.

### 14.3. Kiểm thử invariant

Thay vì chỉ kiểm tra một output cụ thể, có thể kiểm tra invariant phải luôn đúng:

- Không có hai owner cùng giữ mutex độc quyền.
- Số dư không âm nếu nghiệp vụ cấm âm.
- Một idempotency key không tạo hai bản ghi nghiệp vụ.
- Queue không vượt giới hạn cấu hình.
- Một message chỉ được ACK sau khi side effect được commit theo hợp đồng.
- Sau shutdown, không còn worker dùng tài nguyên đã đóng.

Kiểm thử invariant thường có giá trị hơn việc chỉ kiểm tra một thứ tự thực thi cụ thể không được bảo đảm.

## 15. Khi nào cần fail, retry, degrade hoặc quarantine?

| Tình huống | Hành động có thể phù hợp | Lý do |
|---|---|---|
| Input sai định dạng | Reject/fail request | Retry cùng input không sửa được |
| Dependency lỗi tạm thời, thao tác idempotent | Retry có backoff trong deadline | Có thể phục hồi mà không lặp side effect |
| Kết quả thao tác có thể đã commit nhưng ACK mất | Tra cứu/đối soát bằng operation ID | Tránh suy đoán và duplicate effect |
| Cache lỗi nhưng có thể tái tạo | Rebuild cache hoặc chạy degraded | Cache không phải nguồn dữ liệu có thẩm quyền |
| Dữ liệu đầu vào hỏng | Quarantine và ghi nhận | Tránh làm hỏng thêm trạng thái |
| Worker lỗi cô lập | Restart worker sau khi kiểm tra state | Giới hạn phạm vi ảnh hưởng |
| Invariant dữ liệu bị vi phạm | Fail closed, dừng ghi và phục hồi | Tránh tiếp tục khuếch đại corruption |
| Dependency quá tải kéo dài | Circuit breaker và load shedding | Bảo vệ hệ thống khỏi retry storm |
| Không thể xác định side effect đã xảy ra | Giữ unknown outcome và đối soát | Không tạo thêm tác dụng phụ bằng retry mù |

Không có một chiến lược phục hồi phù hợp cho mọi lỗi. Quyết định phụ thuộc vào tính idempotent, mức độ quan trọng của dữ liệu, khả năng tái tạo và tác động của việc tiếp tục chạy.

## 16. Ví dụ tổng hợp: lỗi chỉ xuất hiện khi tải cao

Một dịch vụ xử lý request bằng worker pool. Trong test đơn giản, mọi request đều thành công. Khi production có tải cao, latency tăng, timeout xuất hiện và đôi khi người dùng nhận kết quả trùng.

### 16.1. Những gì đã biết

- Request timeout tăng khi queue depth tăng.
- Một số client gửi lại request sau timeout.
- Server có log ghi nhận một số request cùng payload gần nhau.
- Một số phản hồi đến sau khi client đã timeout.

### 16.2. Những gì chưa thể kết luận

- Không thể kết luận server chưa xử lý request chỉ vì client timeout.
- Payload giống nhau không chứng minh hai request là cùng một ý định nghiệp vụ.
- Log thiếu response không chứng minh server không commit.
- Queue depth tăng cùng latency không tự chứng minh queue là root cause duy nhất.

### 16.3. Các giả thuyết cần kiểm tra

1. Client retry với idempotency key mới mỗi lần.
2. Server kiểm tra dedup key không nguyên tử khi request đến đồng thời.
3. Worker pool bị bão hòa do dependency chậm.
4. Retry ở nhiều tầng làm số lần gọi tăng.
5. Response bị mất sau khi transaction commit.

### 16.4. Bằng chứng cần thu thập

- Operation ID ổn định qua các lần retry.
- Attempt ID riêng cho mỗi lần gửi.
- Thời điểm nhận, bắt đầu xử lý, commit và gửi response.
- Queue wait time và worker utilization.
- Dedup record cùng transaction status.
- Retry count, deadline và backoff.
- Trace giữa client, server và database.

### 16.5. Biện pháp

- Giữ cùng idempotency key cho một operation.
- Dùng atomic claim/unique constraint ở server.
- Giới hạn retry bằng deadline và budget.
- Thêm backoff/jitter.
- Tách queue và giới hạn concurrency theo dependency.
- Tra cứu operation status khi outcome không xác định.
- Chỉ báo thành công khi đạt mức xác nhận nghiệp vụ đã định nghĩa.

Ví dụ cho thấy chẩn đoán cần nhiều lớp bằng chứng. Một metric hoặc log đơn lẻ có thể chỉ ra nơi cần điều tra, không tự xác định root cause.

## 17. Quy trình chẩn đoán có kỷ luật

1. **Ghi triệu chứng chính xác.** Ai quan sát, thao tác nào, kết quả nào sai và trong khoảng thời gian nào?
2. **Xác định contract liên quan.** API, runtime, OS, protocol hoặc storage cam kết điều gì?
3. **Tách sự kiện khỏi giả thuyết.** Điều gì được log/dump xác nhận và điều gì mới chỉ suy đoán?
4. **Xác định phạm vi ảnh hưởng.** Một request, worker, process, instance hay toàn hệ thống?
5. **Lập timeline.** Dùng operation ID, sequence và monotonic duration khi phù hợp.
6. **Kiểm tra môi trường.** Version, config, resource limit, dependency và tải.
7. **Xem failure mode.** Crash, omission, timing, fail-slow, wrong value hay partial failure?
8. **Bảo vệ dữ liệu.** Xác định transaction/side effect đã commit chưa trước khi retry hoặc rollback.
9. **Tạo giả thuyết cạnh tranh.** Nêu bằng chứng ủng hộ, phản bác và dữ liệu còn thiếu.
10. **Thử nghiệm có kiểm soát.** Reproduce, fault injection hoặc thay đổi một yếu tố mỗi lần.
11. **Chọn recovery giữ invariant.** Retry, restart, rollback, replay, quarantine hoặc fail safe.
12. **Xác minh sau phục hồi.** Kiểm tra trạng thái nghiệp vụ và dữ liệu, không chỉ kiểm tra process đã sống lại.

## 18. Các lỗi tư duy thường gặp

| Lỗi suy luận | Vì sao sai | Cách sửa |
|---|---|---|
| “Máy tôi luôn chạy như vậy nên runtime bảo đảm” | Quan sát không phải contract | Kiểm tra tài liệu và điều kiện bảo đảm |
| “Timeout nghĩa là server chưa làm gì” | Response có thể mất sau commit | Dùng unknown outcome và operation status |
| “Không có log lỗi nghĩa là không có lỗi” | Log có thể thiếu, buffer hoặc bị drop | Kết hợp nhiều nguồn bằng chứng |
| “Stack frame trên cùng là root cause” | Đó có thể chỉ là nơi phát hiện | Dựng timeline và tìm nơi invariant bị phá |
| “Crash dump chứa toàn bộ lịch sử” | Dump là snapshot một thời điểm | Kết hợp event log, trace và state |
| “Metric CPU thấp nghĩa là khỏe” | Có thể deadlock hoặc chờ dependency | Quan sát queue, latency và progress |
| “Test pass chứng minh mọi interleaving đúng” | Test chỉ bao phủ lịch đã chạy | Kiểm tra invariant và stress/fault injection |
| “Restart là đã phục hồi dữ liệu” | Restart không rollback/repair mọi side effect | Kiểm tra transaction và trạng thái bền vững |
| “Retry sẽ giải quyết lỗi tạm thời” | Retry có thể lặp side effect và tăng tải | Idempotency, budget, backoff và dedup |
| “Thêm log làm lỗi biến mất nghĩa là đã sửa” | Log có thể thay đổi timing | Xem xét Heisenbug và dùng instrumentation ít tác động |
| “Undefined behavior nghĩa là chắc chắn crash” | Đặc tả không đặt yêu cầu về kết quả | Loại bỏ vi phạm, không dựa vào biểu hiện |
| “Mọi lỗi đều nên phục hồi và tiếp tục” | Có lỗi cần fail safe để giữ invariant | Chọn hành động theo mức độ chắc chắn và tác động |

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một hành vi quan sát lặp lại chưa chắc là contract?

**Trả lời:** Nó có thể chỉ là kết quả của implementation, scheduler, môi trường hoặc timing hiện tại. Chỉ cam kết được tài liệu hóa trong contract mới là cơ sở đáng tin để phụ thuộc.

**Câu 2.** Implementation-defined và unspecified khác nhau thế nào trong các đặc tả dùng hai thuật ngữ này?

**Trả lời:** Implementation-defined yêu cầu implementation chọn và tài liệu hóa lựa chọn; unspecified cho phép nhiều kết quả mà không yêu cầu lựa chọn cố định được công bố.

**Câu 3.** Undefined behavior có nghĩa chương trình chắc chắn crash không?

**Trả lời:** Không. Trong đặc tả dùng thuật ngữ này, không có yêu cầu về hành vi sau khi vi phạm điều kiện; crash chỉ là một biểu hiện có thể xảy ra.

**Câu 4.** Fault, error và failure khác nhau thế nào?

**Trả lời:** Fault là nguyên nhân/điều kiện bất thường; error là trạng thái sai được phát hiện; failure là dịch vụ không đáp ứng yêu cầu bên ngoài.

**Câu 5.** Partial failure là gì?

**Trả lời:** Một phần hệ thống hoặc dependency lỗi trong khi các phần khác vẫn hoạt động, khiến không có trạng thái toàn cục đơn giản để suy ra kết quả.

**Câu 6.** Vì sao timeout thường tạo unknown outcome?

**Trả lời:** Request có thể đã được xử lý và commit nhưng response bị mất hoặc đến muộn; client không có đủ bằng chứng để kết luận success hay failure.

**Câu 7.** Log thiếu một sự kiện có chứng minh sự kiện đó không xảy ra không?

**Trả lời:** Không. Log có thể không được ghi, nằm trong buffer chưa flush, bị drop hoặc không được thu thập.

**Câu 8.** Stack trace có luôn chỉ ra root cause không?

**Trả lời:** Không. Nó thường chỉ ra nơi exception/crash được phát hiện hoặc stack tại thời điểm chụp, trong khi trạng thái sai có thể được tạo trước đó.

**Câu 9.** Vì sao instrumentation có thể làm Heisenbug biến mất?

**Trả lời:** Logging, tracing hoặc debugger thay đổi timing, scheduling và contention, làm interleaving gây lỗi không còn xuất hiện.

**Câu 10.** Retry có thể tạo thêm failure như thế nào?

**Trả lời:** Retry có thể lặp side effect nếu request đã được xử lý, hoặc khuếch đại tải khi dependency đang quá tải.

**Câu 11.** Restart process có tự bảo đảm dữ liệu đã phục hồi không?

**Trả lời:** Không. Cần kiểm tra transaction, durable state, message và side effect; restart chỉ khởi tạo lại tiến trình.

**Câu 12.** Vì sao nên kiểm tra invariant thay vì chỉ kiểm tra một thứ tự thực thi cụ thể?

**Trả lời:** Runtime có thể cho phép nhiều interleaving hợp lệ. Invariant mô tả điều phải luôn đúng bất kể thứ tự thực thi nào được contract cho phép.

## 20. Tóm lược tư duy

Runtime chỉ bảo đảm những gì được nêu trong contract và trong các điều kiện đi kèm. Hành vi từng quan sát được có thể phụ thuộc implementation, môi trường, timing hoặc tải. Các thuật ngữ *unspecified*, *implementation-defined* và *undefined behavior* có phạm vi chính thức trong những đặc tả nhất định; không nên dùng chúng thay thế cho mọi loại lỗi vận hành.

Fault có thể tạo error, và error có thể dẫn đến failure, nhưng các bước này không phải lúc nào cũng được phát hiện hoặc quan sát đầy đủ. Partial failure, timeout và nondeterminism khiến một thành phần không thể suy ra trạng thái của toàn hệ thống chỉ từ kết nối hoặc một health check.

Log, stack trace, dump, metric và trace là các nguồn bằng chứng có giới hạn. Chúng có thể thiếu sự kiện, thay đổi timing, chỉ phản ánh một thời điểm hoặc không đủ để chứng minh root cause. Chẩn đoán tốt tách sự kiện đã xác nhận khỏi giả thuyết, dựng timeline và kiểm tra contract.

Phục hồi cần giữ invariant: chọn retry khi an toàn, đối soát khi outcome chưa rõ, cô lập lỗi khi có thể, và fail safe khi tiếp tục có thể làm hỏng dữ liệu. Test, replay và fault injection giúp tăng độ tin cậy nhưng không chứng minh mọi lịch thực thi đều đúng. Đây là nền tảng để hiểu hành vi không được bảo đảm và giới hạn chẩn đoán của runtime trong chương trình và phần mềm nói chung.
