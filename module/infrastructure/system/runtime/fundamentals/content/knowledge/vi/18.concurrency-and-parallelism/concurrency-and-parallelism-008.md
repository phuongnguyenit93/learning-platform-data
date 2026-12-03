# Tính không xác định và khó khăn khi tái hiện sự cố

## 1. Vì sao lỗi đồng thời thường khó tái hiện?

Một chương trình chạy tuần tự thường thực hiện các thao tác theo một thứ tự dễ quan sát: bước sau bắt đầu sau khi bước trước hoàn tất. Trong chương trình đồng thời, nhiều luồng hoặc tác vụ có thể tiến triển chồng lấp. Thứ tự xen kẽ của chúng phụ thuộc scheduler, thời điểm I/O hoàn tất, tranh chấp khóa, bộ nhớ đệm, tải hệ thống và nhiều yếu tố khác.

Một lỗi có thể chỉ xuất hiện khi hai thao tác chạm đúng thời điểm, khi một luồng bị tạm dừng giữa hai bước hoặc khi một sự kiện đến trước một sự kiện khác. Chạy lại cùng đầu vào chưa chắc tạo lại cùng thứ tự xen kẽ. Vì vậy, lỗi có thể xuất hiện một lần rồi biến mất trong các lần thử tiếp theo.

**Tính không xác định (nondeterminism)** trong bối cảnh này là việc cùng một đầu vào và trạng thái ban đầu có thể dẫn tới những thứ tự thực thi hoặc kết quả quan sát khác nhau, do nhiều diễn tiến hợp lệ có thể xảy ra. Điều đó không đồng nghĩa chương trình luôn sai: nếu các thao tác độc lập hoặc được đồng bộ đúng, nhiều thứ tự thực thi vẫn có thể cho cùng kết quả hợp lệ.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này tập trung vào nguồn gốc của tính không xác định, vì sao sự cố đồng thời khó tái hiện và cách thiết kế, quan sát, kiểm thử để tìm nguyên nhân.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt nondeterminism, race condition, data race và hành vi không được bảo đảm.
2. Giải thích cách scheduler và thứ tự xen kẽ tạo ra những kết quả khác nhau.
3. Nhận diện lỗi phụ thuộc thời gian, memory visibility, I/O và sự kiện phân tán.
4. Giải thích vì sao log hoặc thao tác debug có thể làm lỗi biến mất.
5. Thiết kế cách tái hiện và thu thập bằng chứng cho sự cố đồng thời.
6. Chọn kỹ thuật kiểm thử như stress test, race detector, deterministic scheduler, record/replay và model checking.

## 2. Nondeterminism không đồng nghĩa với lỗi

Một chương trình đồng thời có thể có nhiều lịch thực thi hợp lệ. Nếu các lịch đó đều bảo toàn bất biến và tạo ra kết quả tương đương theo hợp đồng, sự khác nhau về thứ tự không phải lỗi.

Ví dụ, hai tác vụ ghi vào hai tệp độc lập:

~~~text
Task A: write(fileA)
Task B: write(fileB)
~~~

Task A chạy trước B hay B chạy trước A đều có thể hợp lệ vì chúng không phụ thuộc nhau.

Ngược lại, nếu hai tác vụ cùng tăng một bộ đếm bằng chuỗi đọc, tính và ghi không đồng bộ, một số lịch xen kẽ có thể làm mất cập nhật. Khi đó, kết quả phụ thuộc lịch và có thể vi phạm yêu cầu nghiệp vụ.

### 2.1. Kết quả khác nhau có thể vẫn hợp lệ

Một hệ thống xử lý nhiều yêu cầu độc lập có thể hoàn tất chúng theo thứ tự khác nhau giữa các lần chạy. Nếu hợp đồng chỉ yêu cầu mỗi yêu cầu được xử lý đúng một lần và trả kết quả đúng cho từng yêu cầu, thứ tự hoàn tất thay đổi có thể chấp nhận được.

Nếu hợp đồng yêu cầu giữ thứ tự đầu vào, runtime hoặc ứng dụng phải có cơ chế sắp xếp, đánh số hoặc tuần tự hóa đầu ra. Không nên giả định thứ tự hoàn tất luôn bằng thứ tự nhận.

### 2.2. Khi nào khác biệt trở thành lỗi?

Khác biệt trở thành lỗi khi một lịch hợp lệ về mặt thực thi làm vi phạm điều mà chương trình cam kết, chẳng hạn:

- Bộ đếm mất cập nhật.
- Một yêu cầu được xử lý hai lần.
- Dữ liệu được đọc trước khi khởi tạo xong.
- Tài nguyên bị giải phóng khi luồng khác còn sử dụng.
- Một tác vụ chờ vô hạn vì điều kiện đánh thức bị bỏ lỡ.
- Kết quả được công bố trước khi mọi bước cần thiết hoàn tất.

Điểm cần kiểm tra là **bất biến và hợp đồng của chương trình**, không phải chỉ việc thứ tự chạy có giống lần trước hay không.

## 3. Các khái niệm dễ nhầm lẫn

| Khái niệm | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| **Nondeterminism** | Có nhiều diễn tiến hoặc kết quả hợp lệ từ cùng trạng thái ban đầu | Hai worker hoàn tất theo thứ tự khác nhau |
| **Race condition** | Kết quả phụ thuộc thứ tự hoặc thời điểm của các sự kiện cạnh tranh | Kiểm tra trạng thái rồi cập nhật trong hai bước không được bảo vệ |
| **Data race** | Các luồng truy cập cùng vị trí dữ liệu, có ít nhất một thao tác ghi, nhưng thiếu đồng bộ theo mô hình bộ nhớ | Một luồng ghi biến thường, luồng khác đọc đồng thời |
| **Lost update** | Một cập nhật bị ghi đè do nhiều luồng cùng dựa trên giá trị cũ | Hai lần tăng cùng đọc 10 rồi cùng ghi 11 |
| **Deadlock** | Các luồng chờ nhau theo vòng phụ thuộc và không thể tiến triển | A giữ khóa 1 chờ khóa 2; B giữ khóa 2 chờ khóa 1 |
| **Starvation** | Một luồng hoặc nhóm công việc liên tục không được cấp tài nguyên cần thiết | Worker ưu tiên thấp không bao giờ nhận CPU |
| **Heisenbug** | Lỗi thay đổi hoặc biến mất khi quan sát, debug hoặc thêm log | Thêm log làm thay đổi timing và lỗi không còn xuất hiện |
| **Flaky test** | Bài kiểm thử lúc đạt lúc thất bại dù đầu vào tưởng như giống nhau | Kiểm thử đồng thời thất bại ngẫu nhiên trên CI |

Các khái niệm có liên quan nhưng không đồng nhất. Một race condition có thể xảy ra mà không có data race theo định nghĩa của mô hình bộ nhớ, ví dụ hai thao tác I/O hợp lệ nhưng thứ tự hoàn tất làm sai nghiệp vụ. Một data race có thể dẫn tới hành vi không được bảo đảm, nhưng không phải mọi nondeterminism đều là data race.

## 4. Scheduler tạo ra những thứ tự xen kẽ khác nhau

Scheduler quyết định luồng nào được chạy, khi nào bị tạm dừng và khi nào tiếp tục. Quyết định này có thể phụ thuộc:

- Luồng đang runnable hay bị chặn.
- Độ ưu tiên và chính sách lập lịch.
- CPU đang rảnh hay bận.
- Luồng vừa chờ I/O hay vừa được đánh thức.
- Context switch, timer interrupt và tải của hệ thống.
- Số lõi, affinity và các luồng khác đang tranh tài nguyên.

Vì những yếu tố này thay đổi theo từng lần chạy, cùng chương trình có thể tạo ra lịch xen kẽ khác nhau.

### 4.1. Ví dụ về lost update

Giả sử biến count bắt đầu bằng 0 và hai luồng cùng thực hiện count = count + 1 bằng thao tác thường:

~~~text
Lịch 1:
Thread A: read count -> 0
Thread A: write count = 1
Thread B: read count -> 1
Thread B: write count = 2
Kết quả: 2

Lịch 2:
Thread A: read count -> 0
Thread B: read count -> 0
Thread A: write count = 1
Thread B: write count = 1
Kết quả: 1
~~~

Đầu vào giống nhau, nhưng thứ tự xen kẽ khác nhau làm kết quả khác nhau. Nếu yêu cầu là đếm đủ hai lần, cần atomic read-modify-write hoặc khóa phù hợp.

### 4.2. Điểm chuyển ngữ cảnh có thể nằm ở bất kỳ đâu

Một luồng có thể bị tạm dừng sau khi đọc một biến nhưng trước khi ghi kết quả, sau khi kiểm tra điều kiện nhưng trước khi hành động, hoặc giữa hai bước cập nhật cấu trúc dữ liệu. Nếu lập luận đúng đắn chỉ dựa trên giả định “luồng kia chắc chưa chạy tới đây”, thiết kế có thể thất bại khi scheduler chọn một lịch khác.

### 4.3. Tăng số lõi không chỉ làm chương trình nhanh hơn

Trên một lõi, các luồng vẫn có thể xen kẽ do scheduler. Trên nhiều lõi, chúng còn có thể thực sự chạy đồng thời. Một lỗi chỉ xuất hiện khi hai thao tác thực hiện đồng thời trên hai lõi có thể không tái hiện trên môi trường một lõi hoặc môi trường máy phát triển ít tải.

## 5. Timing và các cửa sổ cạnh tranh

Nhiều lỗi xuất hiện trong một khoảng thời gian rất ngắn giữa hai thao tác. Khoảng đó thường được gọi là **race window** hoặc cửa sổ cạnh tranh.

Ví dụ, chương trình kiểm tra một đối tượng chưa bị hủy rồi mới sử dụng:

~~~text
if objectIsAlive(object):
    use(object)
~~~

Nếu một luồng khác có thể hủy đối tượng giữa bước kiểm tra và bước sử dụng, điều kiện ban đầu không còn bảo đảm an toàn. Đây là dạng lỗi **check-then-act** hoặc TOCTOU (time-of-check to time-of-use).

### 5.1. Vì sao lỗi chỉ xuất hiện dưới tải?

Tải cao có thể:

- Làm thời gian xử lý của một luồng dài hơn.
- Tăng số lần context switch.
- Khiến hai luồng chạm cùng dữ liệu gần nhau hơn.
- Làm hàng đợi và khóa bị tranh chấp.
- Thay đổi thứ tự hoàn tất I/O.
- Kéo dài thời gian một tài nguyên ở trạng thái trung gian.

Một race window hiếm có thể xuất hiện thường xuyên hơn khi số thao tác và số luồng tăng.

### 5.2. Vì sao thêm sleep không phải cách sửa?

Thêm một khoảng chờ có thể làm thay đổi xác suất lỗi, nhưng không tạo ra bảo đảm đồng bộ. Trên máy khác hoặc dưới tải khác, lịch thực thi vẫn có thể thay đổi. Nếu chương trình cần một sự kiện hoàn tất, hãy chờ sự kiện hoặc điều kiện bằng primitive đồng bộ phù hợp thay vì đoán thời gian bằng sleep.

## 6. Memory visibility và thứ tự bộ nhớ

Ngay cả khi hai luồng không ghi cùng lúc vào một biến, chúng vẫn cần một giao thức để dữ liệu do luồng này ghi trở nên nhìn thấy đúng lúc với luồng kia.

Ví dụ:

~~~text
Thread A:
    payload = prepareData()
    ready = true

Thread B:
    if ready:
        consume(payload)
~~~

Nếu ready và payload không được đồng bộ theo mô hình bộ nhớ của nền tảng, Thread B có thể không có bảo đảm nhìn thấy dữ liệu đã chuẩn bị như chương trình mong đợi. Việc một luồng “đã chạy dòng ghi trước” theo mã nguồn không đủ để chứng minh luồng khác quan sát đúng thứ tự.

### 6.1. Happens-before

**Happens-before** là quan hệ thứ tự logic do mô hình bộ nhớ xác định. Nếu thao tác A happens-before thao tác B, các bảo đảm đồng bộ tương ứng cho phép suy luận rằng hiệu ứng của A được thiết lập trước B theo mô hình.

Quan hệ này có thể được tạo bởi:

- Release/acquire trên cùng trạng thái nguyên tử khi thao tác đọc nhận giá trị được công bố.
- Unlock và lock tương ứng trên cùng cơ chế khóa.
- Gửi tín hiệu và nhận tín hiệu theo hợp đồng đồng bộ.
- Các primitive như barrier, latch, semaphore hoặc condition variable khi được sử dụng đúng.

### 6.2. Atomicity không tự động là visibility

Một atomic load có thể đọc giá trị nguyên vẹn, nhưng nếu dùng ordering không tạo quan hệ đồng bộ thì dữ liệu khác không tự động được công bố cùng với giá trị đó. Tính nguyên tử và khả năng nhìn thấy dữ liệu là hai yêu cầu khác nhau.

### 6.3. Không dựa vào thứ tự dòng lệnh để suy ra thứ tự giữa các luồng

Compiler và CPU có thể sắp xếp lại một số thao tác khi vẫn bảo toàn ngữ nghĩa mà mô hình bộ nhớ cho phép. Muốn đồng bộ, cần dùng primitive có hợp đồng rõ ràng thay vì giả định mọi lần đọc/ghi sẽ được quan sát theo đúng thứ tự văn bản.

## 7. I/O và sự kiện bên ngoài làm thay đổi diễn tiến

Không phải nguồn nondeterminism nào cũng đến từ scheduler CPU. Thời điểm hoàn tất I/O thường phụ thuộc tài nguyên bên ngoài:

- Gói mạng đến lúc nào.
- Máy chủ phụ thuộc phản hồi nhanh hay chậm.
- Ổ lưu trữ hoàn tất ghi khi nào.
- Thiết bị gửi interrupt hoặc event vào thời điểm nào.
- Người dùng thao tác hoặc hủy yêu cầu lúc nào.
- Một timeout cạnh tranh với phản hồi thành công ra sao.

Ví dụ, một yêu cầu gửi tới dịch vụ ngoài có thể nhận phản hồi trước deadline trong lần chạy này, nhưng timeout xảy ra trước trong lần chạy khác. Nếu cả hai sự kiện đều có thể cập nhật trạng thái, ứng dụng cần xác định rõ sự kiện nào thắng và sự kiện đến muộn được xử lý thế nào.

### 7.1. Timeout không chứng minh thao tác bên ngoài chưa xảy ra

Nếu client timeout khi chờ phản hồi, server có thể đã hoàn tất thao tác nhưng phản hồi bị trễ hoặc thất lạc. Retry mù quáng có thể thực hiện tác vụ hai lần. Cần mã định danh yêu cầu, idempotency key hoặc giao thức xác nhận phù hợp để xử lý trường hợp kết quả không rõ.

### 7.2. Callback và completion có thể đến theo thứ tự khác dự kiến

Khi nhiều I/O hoặc tác vụ nền đang hoạt động, thứ tự callback có thể khác thứ tự khởi chạy. Nếu kết quả cần giữ thứ tự, ứng dụng phải gắn sequence number hoặc sắp xếp lại theo hợp đồng.

## 8. Nondeterminism trong hệ thống phân tán

Trong hệ thống có nhiều máy, tiến trình hoặc dịch vụ, việc tái hiện sự cố còn khó hơn vì không có một đồng hồ toàn cục hoàn hảo và thông điệp có thể trễ, lặp, mất hoặc đến sai thứ tự.

Các yếu tố thường gặp:

- Độ trễ mạng thay đổi.
- Retry và timeout.
- Thông điệp trùng hoặc đến muộn.
- Máy khởi động lại giữa giao dịch.
- Đồng hồ các máy lệch nhau.
- Một dịch vụ hoàn tất công việc nhưng client chưa nhận được phản hồi.
- Partition mạng làm các thành phần có quan sát khác nhau.

### 8.1. Thứ tự thời gian và thứ tự nhân quả

Timestamp trên hai máy không đủ để chứng minh sự kiện nào gây ra sự kiện nào vì đồng hồ có thể lệch. Trong nhiều trường hợp, cần theo dõi **causality**: sự kiện B được tạo ra sau khi nhận thông điệp từ A hay không.

Sequence number, request ID, trace ID, parent-child span và logical clock có thể giúp dựng quan hệ nhân quả. Chúng bổ sung thông tin cho timestamp thay vì chỉ dựa vào thời gian tường.

### 8.2. Retry và xử lý lặp

Một thông điệp có thể được gửi lại khi người gửi không nhận được xác nhận. Bên nhận có thể đã xử lý thông điệp đầu tiên. Nếu thao tác không idempotent, lần gửi lại có thể tạo tác dụng phụ trùng lặp.

Để tái hiện và xử lý:

- Ghi lại ID thông điệp và số lần thử.
- Xác định điểm xác nhận được gửi và nhận.
- Dùng deduplication hoặc idempotency khi phù hợp.
- Ghi trạng thái xử lý bền vững trước khi xác nhận nếu hợp đồng yêu cầu.
- Kiểm tra trường hợp tiến trình chết giữa xử lý và gửi ACK.

### 8.3. Đồng hồ monotonic và wall clock

Wall clock dùng để biểu diễn ngày giờ, có thể thay đổi do đồng bộ thời gian hoặc điều chỉnh hệ thống. Monotonic clock phù hợp hơn để đo khoảng thời gian vì không lùi theo cách thông thường.

Khi phân tích timeout và latency, nên dùng đồng hồ monotonic cho thời lượng trong một tiến trình. Khi đối chiếu sự kiện nhiều máy, cần kết hợp timestamp với ID và quan hệ nhân quả, đồng thời tính đến sai lệch đồng hồ.

## 9. Floating-point và kết quả song song

Ngay cả khi không có data race, việc chia một phép tính thành nhiều phần chạy song song có thể làm thứ tự phép toán thay đổi. Với số thực dấu phẩy động, phép cộng không có tính kết hợp hoàn toàn do làm tròn.

Ví dụ:

~~~text
(a + b) + c
không nhất thiết bằng
a + (b + c)
~~~

Nếu runtime chia dữ liệu thành các nhóm khác nhau hoặc các worker hoàn tất theo thứ tự khác nhau, thứ tự reduction có thể thay đổi và kết quả cuối khác một vài bit.

### 9.1. Kết quả khác nhau có thể nằm trong sai số cho phép

Đối với một số bài toán khoa học, đồ họa hoặc thống kê, sai khác nhỏ có thể được chấp nhận nếu nằm trong tolerance được định nghĩa. Cần kiểm tra sai số tuyệt đối, tương đối hoặc tiêu chí miền ứng dụng thay vì so sánh bit-for-bit một cách máy móc.

### 9.2. Khi cần kết quả tái lập chính xác

Có thể cần:

- Cố định thứ tự reduction.
- Dùng thuật toán cộng bù hoặc accumulator chính xác hơn.
- Chia partition và kết hợp kết quả theo cấu trúc cố định.
- Cố định số worker và cách chia dữ liệu.
- Ghi lại phiên bản thư viện toán và cấu hình phần cứng.

Những lựa chọn này có thể giảm khả năng mở rộng hoặc tăng chi phí tính toán. Cần xác định rõ yêu cầu là kết quả chính xác tuyệt đối, ổn định trong tolerance hay chỉ cần thống kê hợp lệ.

## 10. Heisenbug và hiệu ứng của việc quan sát

**Heisenbug** là lỗi thay đổi biểu hiện khi ta cố quan sát hoặc debug. Trong hệ thống đồng thời, thêm log, breakpoint hoặc lệnh in có thể làm thay đổi:

- Thời gian chạy của từng luồng.
- Số lần context switch.
- Thứ tự lấy và nhả khóa.
- Thời điểm I/O hoàn tất tương đối với timeout.
- Tần suất một race window xuất hiện.

Một lỗi do timing có thể biến mất khi debug vì thao tác quan sát làm chậm luồng đang chạy nhanh hơn. Ngược lại, instrumentation cũng có thể tạo ra một lịch mới làm lỗi xuất hiện thường xuyên hơn.

### 10.1. Vì sao breakpoint có thể che lỗi?

Khi debugger dừng một luồng, các luồng khác có thể tiếp tục chạy hoặc cũng bị dừng tùy chế độ. Điều đó thay đổi lịch xen kẽ. Một lỗi cần hai luồng chạy gần đồng thời có thể không còn xuất hiện khi một luồng bị giữ tại breakpoint.

### 10.2. Log cũng là một hoạt động đồng thời

Logger có thể dùng khóa, hàng đợi hoặc I/O. Nếu nhiều luồng ghi log, chính logger có thể làm thay đổi contention và timing. Log đồng bộ trên đường nóng đôi khi làm lỗi biến mất; log bất đồng bộ có thể làm thứ tự dòng log khác thứ tự sự kiện thực.

Không nên coi thứ tự dòng log là bằng chứng duy nhất về thứ tự nhân quả nếu logger có buffer hoặc nhiều worker ghi.

### 10.3. Instrumentation có chi phí

Race detector, profiler và tracing có thể làm chương trình chậm hơn hoặc thay đổi layout bộ nhớ. Đây là công cụ quan trọng nhưng cần hiểu giới hạn: lỗi biến mất khi bật công cụ không chứng minh chương trình đúng.

## 11. Vì sao chạy lại cùng đầu vào vẫn có thể thất bại khác nhau?

Đầu vào chỉ là một phần của trạng thái ban đầu. Một lần chạy còn phụ thuộc:

- Lịch scheduler và thứ tự đánh thức luồng.
- Số lõi khả dụng, affinity và mức tải của máy.
- Thời điểm I/O, timeout và phản hồi dịch vụ ngoài.
- Trạng thái cache, pool, allocator và bộ nhớ.
- Dữ liệu tồn tại từ lần chạy trước.
- Random seed và nguồn entropy.
- Phiên bản runtime, compiler, thư viện và cấu hình.
- Trạng thái mạng, cơ sở dữ liệu, tệp và thiết bị.
- Tín hiệu hủy, shutdown hoặc tác vụ nền.

Nếu chỉ lưu payload đầu vào mà không lưu các điều kiện quan trọng khác, việc tái hiện có thể không đủ thông tin.

### 11.1. Khác biệt môi trường

Một lỗi chỉ xảy ra trên máy CI có thể liên quan số lõi, thứ tự chạy test, tải nền, giới hạn CPU hoặc phiên bản runtime. Máy phát triển nhanh hơn có thể làm race window ngắn lại; máy chậm hơn có thể làm một luồng bị chặn lâu hơn.

### 11.2. Tương tác giữa các bài kiểm thử

Một test có thể để lại thread nền, dữ liệu dùng chung hoặc trạng thái toàn cục ảnh hưởng test chạy sau. Khi test chạy riêng thì đạt, nhưng khi chạy cả suite lại thất bại. Cần kiểm tra việc cleanup, isolation và thứ tự phụ thuộc giữa test.

## 12. Thiết kế để giảm nondeterminism không cần thiết

Không phải lúc nào cũng cần làm toàn bộ chương trình deterministic. Mục tiêu thực tế là **giảm những khác biệt không cần thiết và làm rõ những khác biệt được phép xảy ra**.

### 12.1. Xác định bất biến và hợp đồng

Trước tiên, ghi rõ:

- Dữ liệu nào được chia sẻ?
- Ai sở hữu và ai có quyền thay đổi?
- Thứ tự nào bắt buộc, thứ tự nào không quan trọng?
- Một công việc được xử lý một lần hay có thể retry?
- Khi timeout và completion cùng xảy ra, trạng thái nào thắng?
- Khi hủy, kết quả một phần được giữ hay loại bỏ?
- Điều kiện nào xác định tác vụ hoàn tất?

Một hợp đồng rõ giúp phân biệt nondeterminism được phép với lỗi.

### 12.2. Giảm vùng chia sẻ

Các kỹ thuật thường dùng:

- Dữ liệu bất biến sau khi công bố.
- Chia dữ liệu theo worker hoặc partition.
- Ownership rõ ràng và chuyển quyền sở hữu thay vì chia sẻ tùy tiện.
- Message passing hoặc queue thay cho nhiều luồng cùng sửa một cấu trúc.
- Cập nhật nguyên tử hoặc khóa cho trạng thái dùng chung.
- Gom nhiều thay đổi vào một vùng tới hạn ngắn.

Giảm chia sẻ thường giúp giảm số lịch xen kẽ cần xem xét.

### 12.3. Đồng bộ bằng sự kiện, không bằng phỏng đoán thời gian

Nếu luồng B cần chờ luồng A hoàn tất, hãy dùng join, future, latch, barrier, condition variable hoặc cơ chế sự kiện tương ứng. Không dùng sleep với một khoảng thời gian đoán trước để hy vọng A đã xong.

### 12.4. Làm cho thao tác có thể retry an toàn

Nếu hệ thống có timeout, hủy hoặc retry, hãy xác định tác vụ có idempotent không. Với thao tác có tác dụng phụ, có thể dùng ID yêu cầu ổn định, deduplication, transaction hoặc trạng thái tiến trình bền vững.

## 13. Thu thập bằng chứng khi sự cố xảy ra

Muốn điều tra lỗi đồng thời, cần thu thập đủ ngữ cảnh để dựng lại những gì đã xảy ra mà không làm thay đổi timing quá mức.

Thông tin hữu ích:

| Nhóm | Dữ liệu nên ghi |
| --- | --- |
| **Nhận diện** | Process ID, thread/worker ID, task ID, request ID, trace ID |
| **Sự kiện** | Tên sự kiện, trạng thái trước/sau, đối tượng hoặc tài nguyên liên quan |
| **Thời gian** | Timestamp, thời lượng monotonic, deadline và timeout |
| **Quan hệ** | Parent task, message ID, sequence number, correlation ID |
| **Đồng bộ** | Khóa đang chờ/đang giữ, kết quả CAS, trạng thái atomic, barrier hoặc event |
| **Tài nguyên** | Queue depth, số worker, CPU, bộ nhớ, số kết nối và trạng thái I/O |
| **Môi trường** | Phiên bản runtime, build, cấu hình, số lõi và giới hạn tài nguyên |
| **Kết quả** | Mã lỗi, exception, cancellation reason, retry count và trạng thái cuối |

### 13.1. Ghi log có cấu trúc

Thay vì chỉ ghi câu văn tự do, nên dùng trường có thể truy vấn:

~~~text
event=task_claimed
request_id=req-42
task_id=task-7
worker_id=worker-2
sequence=18
timestamp=...
~~~

Sequence number và ID giúp nối sự kiện cùng một công việc. Timestamp hỗ trợ phân tích thời gian nhưng không tự chứng minh quan hệ nhân quả.

### 13.2. Trace phân tán

Với yêu cầu đi qua nhiều dịch vụ, trace ID và span ID giúp nối các giai đoạn. Parent-child span biểu diễn quan hệ gọi hoặc tạo công việc. Cần ghi nhận retry, timeout và các nhánh song song; một trace chỉ có timestamp mà thiếu quan hệ sẽ khó giải thích vì sao sự kiện xảy ra.

### 13.3. Snapshot trạng thái

Khi có thể, thu thập:

- Thread dump hoặc stack trace của các luồng.
- Trạng thái task và queue.
- Các khóa đang chờ hoặc chủ sở hữu khóa nếu công cụ hỗ trợ.
- Heap snapshot hoặc thông tin tài nguyên khi sự cố liên quan bộ nhớ.
- Thống kê scheduler, context switch và CPU.

Snapshot thường chỉ là một thời điểm, nên có thể cần nhiều mẫu theo thời gian để nhận ra deadlock, starvation hoặc queue tăng.

## 14. Kỹ thuật tái hiện và thu hẹp lỗi

Không có một kỹ thuật duy nhất giải quyết mọi lỗi. Có thể kết hợp nhiều cách theo loại sự cố.

### 14.1. Stress test

Chạy nhiều lần với số worker, số lõi và tải khác nhau để tăng cơ hội xuất hiện lịch hiếm.

Nên thay đổi có kiểm soát:

- Số luồng và số tác vụ đồng thời.
- Kích thước đầu vào.
- Tốc độ tạo và hoàn tất công việc.
- Độ trễ I/O mô phỏng.
- Thời gian timeout.
- Tần suất hủy và retry.
- Tải CPU và bộ nhớ nền.

Stress test giúp tăng xác suất phát hiện lỗi nhưng không chứng minh mọi lịch đều an toàn.

### 14.2. Thêm điểm nhường có kiểm soát trong môi trường thử nghiệm

Có thể chèn yield, barrier hoặc hook kiểm thử tại những điểm quan trọng để buộc các luồng đi qua một số thứ tự xen kẽ. Ví dụ, tạm dừng luồng A sau khi đọc trạng thái rồi cho B cập nhật trước khi A tiếp tục.

Kỹ thuật này giúp kiểm tra race window cụ thể. Không nên giữ các điểm dừng tùy tiện trong bản phát hành nếu chúng làm thay đổi hiệu năng hoặc hành vi.

### 14.3. Giảm bài toán

Thu nhỏ số luồng, số đối tượng và số bước cho tới khi vẫn tái hiện được lỗi. Một ví dụ tối giản thường giúp thấy bất biến nào bị vi phạm và loại bỏ nhiễu từ các thành phần không liên quan.

### 14.4. Cố định các yếu tố có thể kiểm soát

Trong kiểm thử, có thể cố định:

- Input và dữ liệu ban đầu.
- Random seed.
- Phiên bản runtime và thư viện.
- Số worker.
- Cấu hình timeout.
- Mô phỏng độ trễ I/O.
- Lịch tác vụ nếu scheduler kiểm thử hỗ trợ.

Việc cố định các yếu tố này giúp thu hẹp không gian biến thiên, nhưng không đồng nghĩa toàn bộ lịch CPU đã được cố định.

## 15. Deterministic scheduler và systematic concurrency testing

Một **deterministic scheduler** trong môi trường kiểm thử có thể kiểm soát điểm chuyển giữa các tác vụ, thay vì để hệ điều hành quyết định hoàn toàn. Nhờ đó, cùng một kịch bản điều phối có thể chạy lại với cùng thứ tự sự kiện.

### 15.1. Thử nhiều lịch xen kẽ

Với một số tác vụ nhỏ, công cụ kiểm thử có thể liệt kê hoặc khám phá các thứ tự xen kẽ khác nhau:

~~~text
Thread A: A1 -> A2
Thread B: B1 -> B2

Một số lịch:
A1, A2, B1, B2
A1, B1, A2, B2
B1, A1, B2, A2
B1, B2, A1, A2
~~~

Không phải mọi hoán vị đều hợp lệ: thứ tự nội bộ của từng luồng vẫn phải được giữ và các quan hệ đồng bộ tạo ra ràng buộc. Công cụ có thể khám phá các lịch phù hợp với những ràng buộc đó.

### 15.2. Partial-order reduction

Nếu hai thao tác độc lập và không ảnh hưởng trạng thái chung, hoán đổi thứ tự của chúng có thể không tạo ra hành vi mới cần kiểm tra. Một số công cụ dùng **partial-order reduction** để tránh khám phá nhiều lịch tương đương.

Điều này giúp giảm không gian kiểm thử, nhưng vẫn có thể tăng rất nhanh khi số luồng và sự kiện tăng.

### 15.3. Model checking

Model checking kiểm tra một mô hình trạng thái và chuyển tiếp để tìm xem có lịch nào vi phạm thuộc tính đã mô tả không, ví dụ:

- Không có hai worker cùng nhận một job.
- Bộ đếm không vượt giới hạn.
- Mọi yêu cầu cuối cùng đều hoàn tất hoặc bị từ chối.
- Không tồn tại trạng thái deadlock trong phạm vi mô hình.

Kết quả chỉ áp dụng cho mô hình, giả định và phạm vi trạng thái đã kiểm tra. Nếu mô hình bỏ sót I/O, timeout hoặc trạng thái thực tế, lỗi ngoài mô hình vẫn có thể xảy ra.

## 16. Record/replay và deterministic replay

**Record/replay** ghi lại những sự kiện cần thiết để chạy lại một diễn tiến. Tùy công cụ, dữ liệu có thể gồm:

- Thứ tự chuyển ngữ cảnh hoặc sự kiện đồng bộ.
- Kết quả đọc I/O.
- Random value hoặc seed.
- Thông điệp nhận từ bên ngoài.
- Tín hiệu, timeout và sự kiện timer.
- Các quyết định lập lịch cần thiết.

Khi replay, môi trường phát lại các sự kiện đã ghi để tái tạo diễn tiến gần hoặc đúng như lần chạy ban đầu theo phạm vi bảo đảm của công cụ.

### 16.1. Không phải record/replay nào cũng ghi toàn bộ trạng thái

Một số công cụ chỉ ghi sự kiện ở cấp ứng dụng; một số ghi các sự kiện đồng bộ; một số cần hỗ trợ từ hệ điều hành hoặc phần cứng để tái tạo thứ tự thực thi. Nếu một đầu vào bên ngoài không được ghi lại, replay có thể đi theo nhánh khác.

### 16.2. Chi phí và giới hạn

- Ghi sự kiện có thể tăng dung lượng log và chi phí thời gian.
- Instrumentation có thể thay đổi timing.
- Replay có thể phụ thuộc phiên bản binary, runtime, kiến trúc hoặc môi trường.
- Tương tác với thiết bị và dịch vụ ngoài có thể khó tái tạo.
- Một số hệ thống không hỗ trợ replay chính xác cho mọi nguồn nondeterminism.

Record/replay là công cụ mạnh khi có thể xác định và ghi lại các nguồn biến thiên cần thiết; nó không phải lời bảo đảm rằng mọi sự cố đều tái hiện được.

## 17. Công cụ phát hiện lỗi đồng thời

Các công cụ khác nhau phát hiện những lớp lỗi khác nhau:

| Công cụ/kỹ thuật | Có thể hỗ trợ phát hiện | Giới hạn |
| --- | --- | --- |
| **Race detector** | Truy cập dữ liệu xung đột thiếu đồng bộ trong phạm vi công cụ theo dõi | Có overhead; không chứng minh mọi lịch đều đúng |
| **Thread sanitizer** | Một số data race và lỗi đồng bộ trong chương trình được hỗ trợ | Phụ thuộc compiler/runtime và đường chạy đã thực hiện |
| **Lock-order checker** | Thứ tự lấy khóa có nguy cơ tạo deadlock | Có thể cần khai báo hoặc quan sát đầy đủ các đường khóa |
| **Stress/fuzz testing** | Lịch hiếm, đầu vào và timing bất thường | Không bao phủ hết mọi lịch |
| **Model checker** | Vi phạm thuộc tính trong mô hình hữu hạn | Kết quả phụ thuộc độ chính xác và phạm vi mô hình |
| **Profiler/tracer** | Contention, thời gian chờ, queue và độ trễ | Instrumentation có thể làm thay đổi timing |
| **Thread dump** | Trạng thái stack, chờ khóa và luồng bị chặn tại thời điểm chụp | Snapshot không cho biết toàn bộ lịch sử |

Không nên coi việc một công cụ không báo lỗi là bằng chứng tuyệt đối rằng không có lỗi. Nên kết hợp kiểm tra tĩnh, kiểm thử có điều phối, stress test, quan sát production và lập luận về bất biến.

## 18. Phân tích sự cố theo trình tự

Khi lỗi đồng thời xuất hiện, một quy trình điều tra có thể thực hiện như sau:

1. **Mô tả triệu chứng:** kết quả sai, timeout, deadlock, crash, duplicate hay mất cập nhật.
2. **Xác định phạm vi:** tiến trình, thread, worker, task, service và tài nguyên liên quan.
3. **Thu thập bằng chứng:** log có cấu trúc, trace, thread dump, mã lỗi và cấu hình môi trường.
4. **Xác định bất biến bị vi phạm:** ví dụ một job chỉ được claim một lần hoặc dữ liệu phải được khởi tạo trước khi đọc.
5. **Dựng thứ tự sự kiện:** dùng sequence, quan hệ nhân quả và synchronization event; không dựa riêng timestamp.
6. **Thu hẹp race window:** xác định thao tác kiểm tra, đọc, ghi, giải phóng hoặc timeout có thể xen kẽ.
7. **Tạo kịch bản tái hiện:** cố định đầu vào, seed, cấu hình và các điểm điều phối cần thiết.
8. **Kiểm tra các lịch liên quan:** stress test, deterministic scheduler hoặc model checking nếu phù hợp.
9. **Sửa hợp đồng đồng bộ:** dùng ownership, atomic, lock, message passing hoặc transaction phù hợp.
10. **Thêm kiểm thử hồi quy:** xác nhận cả kết quả và bất biến dưới nhiều lịch.

### 18.1. Sửa nguyên nhân, không chỉ làm lỗi khó xuất hiện

Tăng sleep, thêm log, giảm số worker hoặc thay đổi thứ tự khởi chạy có thể làm lỗi ít xuất hiện nhưng không nhất thiết sửa nguyên nhân. Cần sửa giao thức dữ liệu và đồng bộ để mọi lịch được phép đều giữ đúng bất biến.

### 18.2. Kiểm tra đường lỗi và shutdown

Nhiều race chỉ xuất hiện khi hủy, timeout hoặc shutdown:

- Một worker bị hủy trong khi giữ tài nguyên.
- Callback đến sau khi đối tượng sở hữu đã kết thúc.
- Tiến trình đóng queue khi worker còn đang ghi.
- Retry bắt đầu trước khi lần trước được xác định đã kết thúc.
- Cleanup chạy đồng thời với tác vụ đang sử dụng dữ liệu.

Hãy kiểm tra cả đường thành công, thất bại, timeout, retry và dừng dịch vụ.

## 19. Thiết kế kiểm thử để tránh flaky test

Một bài kiểm thử đồng thời tốt không nên phụ thuộc vào một khoảng sleep ngẫu nhiên. Thay vào đó, hãy điều khiển tiến trình bằng sự kiện có thể quan sát.

Ví dụ, thay vì:

~~~text
startWorker()
sleep(100 milliseconds)
assert(resultIsReady())
~~~

có thể dùng:

~~~text
startWorker()
waitUntil(completionSignal, deadline)
assert(resultIsReady())
~~~

### 19.1. Dùng barrier để tạo đúng tình huống cạnh tranh

Nếu muốn kiểm tra hai worker cùng đi tới một điểm trước khi tiếp tục, dùng barrier hoặc latch trong môi trường kiểm thử:

~~~text
Worker A:
    prepareSharedInput()
    barrier.wait()
    performOperationA()

Worker B:
    prepareSharedInput()
    barrier.wait()
    performOperationB()
~~~

Barrier giúp tạo điều kiện hai luồng bắt đầu phần thao tác gần nhau hơn. Nó không bảo đảm thứ tự bên trong phần thao tác và không thay thế đồng bộ cần thiết trong mã sản phẩm.

### 19.2. Tránh phụ thuộc thứ tự test

Mỗi test nên tạo và dọn trạng thái riêng, chờ worker kết thúc và đóng tài nguyên. Không để luồng nền hoặc callback từ test trước tiếp tục tác động test sau.

### 19.3. Deadline kiểm thử phải có giới hạn

Một test chờ sự kiện nên có deadline để khi lỗi xảy ra, test thất bại với thông tin chẩn đoán thay vì treo vô hạn. Deadline nên đủ rộng cho môi trường CI nhưng vẫn phát hiện được tác vụ không tiến triển.

## 20. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Cùng đầu vào thì chương trình đồng thời phải có cùng thứ tự chạy.”**  
Scheduler, I/O, tải và đồng bộ có thể tạo ra thứ tự xen kẽ khác nhau.

**Nhầm lẫn 2 — “Nondeterminism luôn là lỗi.”**  
Nhiều thứ tự hoàn tất khác nhau vẫn hợp lệ nếu bất biến và hợp đồng được giữ.

**Nhầm lẫn 3 — “Mọi race condition đều là data race.”**  
Race condition có thể liên quan thứ tự sự kiện hoặc I/O mà không phải data race trên một vị trí bộ nhớ.

**Nhầm lẫn 4 — “Chạy test nhiều lần không lỗi nghĩa là đã an toàn.”**  
Lịch hiếm có thể chưa xuất hiện. Stress test tăng cơ hội phát hiện nhưng không chứng minh mọi lịch đúng.

**Nhầm lẫn 5 — “Thêm sleep là sửa được timing bug.”**  
Sleep chỉ thay đổi xác suất và timing; nó không tạo quan hệ đồng bộ.

**Nhầm lẫn 6 — “Timestamp cho biết chắc sự kiện nào xảy ra trước trên nhiều máy.”**  
Đồng hồ có thể lệch. Cần request ID, sequence, trace và quan hệ nhân quả.

**Nhầm lẫn 7 — “Atomic là đủ để đồng bộ mọi dữ liệu.”**  
Atomicity và memory ordering là hai khía cạnh khác nhau; dữ liệu liên quan cần được công bố theo giao thức đúng.

**Nhầm lẫn 8 — “Log luôn phản ánh thứ tự thực tế.”**  
Logger có thể buffer hoặc ghi qua worker khác; thứ tự dòng log có thể khác thứ tự sự kiện.

**Nhầm lẫn 9 — “Nếu lỗi biến mất khi debug thì lỗi đã hết.”**  
Breakpoint và instrumentation có thể thay đổi lịch thực thi và che lỗi.

**Nhầm lẫn 10 — “Record/replay tái hiện được mọi thứ.”**  
Khả năng replay phụ thuộc nguồn nondeterminism nào được ghi lại và bảo đảm của công cụ.

## 21. Tự kiểm tra kiến thức

### Tình huống A: cùng đầu vào, kết quả khác nhau

Hai worker xử lý hai yêu cầu độc lập và hoàn tất theo thứ tự khác nhau ở mỗi lần chạy. Đây có nhất thiết là lỗi không?

**Gợi ý:** không. Nếu hợp đồng không yêu cầu thứ tự hoàn tất và mỗi kết quả vẫn đúng, khác biệt thứ tự là nondeterminism được phép.

### Tình huống B: bộ đếm mất cập nhật

Hai luồng cùng tăng một biến bằng đọc, cộng và ghi thông thường. Có thể xảy ra kết quả thấp hơn số lần tăng không?

**Gợi ý:** có. Hai luồng có thể cùng đọc giá trị cũ rồi ghi đè nhau. Dùng RMW nguyên tử hoặc khóa.

### Tình huống C: lỗi biến mất khi thêm log

Một race chỉ xuất hiện khi chạy nhanh và biến mất khi thêm log. Điều gì có thể giải thích?

**Gợi ý:** log làm thay đổi timing, contention hoặc thứ tự xen kẽ. Đây có thể là heisenbug; cần tìm giao thức đồng bộ thiếu thay vì bỏ log.

### Tình huống D: timeout và retry

Client timeout nhưng server có thể đã hoàn tất thao tác. Vì sao retry có thể nguy hiểm?

**Gợi ý:** lần đầu có thể đã tạo tác dụng phụ; lần retry có thể thực hiện lần thứ hai. Cần idempotency hoặc deduplication.

### Tình huống E: timestamp phân tán

Máy A ghi sự kiện lúc 10:00:00.010, máy B ghi sự kiện lúc 10:00:00.005. Có thể kết luận B xảy ra trước A không?

**Gợi ý:** chưa thể nếu chưa biết độ lệch đồng hồ. Dùng quan hệ gửi/nhận thông điệp, sequence hoặc logical clock để suy luận nhân quả.

### Tình huống F: kiểm thử flaky

Một test dùng sleep 50 ms rồi kiểm tra kết quả của worker. Vì sao test có thể lúc đạt lúc thất bại?

**Gợi ý:** thời gian hoàn tất phụ thuộc tải và scheduler. Dùng completion signal hoặc future với deadline.

### Tình huống G: kết quả số thực khác nhau

Một phép reduction song song cho kết quả khác vài bit giữa các lần chạy nhưng nằm trong tolerance đã định. Đây có nhất thiết là data race không?

**Gợi ý:** không. Thứ tự cộng floating-point có thể khác do tính không kết hợp hoàn toàn; cần kiểm tra yêu cầu độ chính xác và giao thức dữ liệu riêng.

## 22. Ghi nhớ cốt lõi

**Sự cố đồng thời khó tái hiện vì cùng đầu vào có thể đi qua nhiều lịch thực thi và nhiều thứ tự sự kiện khác nhau.** Nhiệm vụ của thiết kế và kiểm thử là bảo đảm mọi diễn tiến được phép đều giữ đúng bất biến.

- Scheduler, timing, I/O, memory ordering và sự kiện phân tán đều có thể làm thay đổi thứ tự quan sát.
- Nondeterminism không tự động là lỗi; race condition, data race, deadlock và starvation là những vấn đề khác nhau cần phân loại.
- Log, breakpoint và profiler có thể thay đổi timing, khiến lỗi biến mất hoặc xuất hiện theo cách khác.
- Tái hiện cần nhiều hơn payload: phải xét seed, môi trường, cấu hình, sự kiện đồng bộ, timeout và trạng thái bên ngoài.
- Stress test, race detector, deterministic scheduler, model checking và record/replay bổ trợ nhau nhưng không công cụ nào chứng minh mọi lịch đều đúng.
- Dùng sự kiện đồng bộ thay cho sleep; ghi ID, sequence và quan hệ nhân quả thay vì dựa riêng timestamp.
- Sửa bất biến và giao thức đồng bộ ở nguyên nhân gốc; không chỉ điều chỉnh timing để lỗi ít xuất hiện.

Khi hiểu rõ nguồn biến thiên và có đủ bằng chứng về thứ tự sự kiện, ta có thể biến một lỗi “lúc có lúc không” thành một kịch bản có thể phân tích, kiểm thử và ngăn tái diễn. Đây là kiến thức nền tảng về **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
