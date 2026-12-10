# Tách lỗi trong test harness khỏi lỗi đồng thời của sản phẩm

## Mục tiêu

Một test đồng thời thất bại không tự động chứng minh sản phẩm có race condition. Lỗi có thể nằm trong code được kiểm tra, nhưng cũng có thể do test harness tạo thứ tự thực thi không xác định, dùng mock không an toàn với nhiều thread, chia sẻ fixture giữa các test, quan sát trạng thái quá sớm hoặc mô phỏng scheduler sai với runtime thật. Hai nhóm lỗi có thể tạo ra cùng một triệu chứng: test lúc pass, lúc fail, timeout ngẫu nhiên hoặc kết quả cuối không nhất quán.

Muốn kết luận đúng, cần kiểm tra cả hai hệ thống: sản phẩm và bộ công cụ đang kiểm tra sản phẩm. Test harness cũng là một chương trình có state, lịch thực thi, synchronization và cleanup. Nếu harness có race, nó có thể báo lỗi giả hoặc che lỗi thật. Nếu harness không tái lập được một interleaving quan trọng, test có thể pass dù sản phẩm vẫn có defect.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này trình bày cách phân biệt lỗi đồng thời của sản phẩm với lỗi của harness; xác định triệu chứng và bằng chứng; thiết kế test xác định bằng barrier, latch, fake scheduler và controlled executor; kiểm tra mock, fixture, assertion và teardown; tái lập bằng runtime thật; cùng quy trình điều tra flaky concurrency test. Mục tiêu là mỗi kết luận đều dựa trên bằng chứng có thể tái lập và truy vết tới hành vi cần bảo vệ.

## 1. Vì sao hai nguồn lỗi dễ bị nhầm?

Concurrency test thường điều khiển nhiều luồng, task hoặc worker cùng truy cập dữ liệu. Khi kết quả sai, test có thể chỉ nhìn thấy trạng thái cuối và không biết ai đã tạo ra thứ tự thao tác đó.

Ví dụ, hai worker cùng cập nhật số lượng tồn kho. Test mong đợi số lượng cuối là 8 nhưng đôi khi nhận 9. Có ít nhất hai khả năng:

- **Product defect:** hai worker đọc cùng giá trị cũ rồi ghi đè nhau vì sản phẩm thiếu atomic update hoặc transaction phù hợp.
- **Harness defect:** test dùng một fake repository không thread-safe, hoặc assertion đọc trạng thái trước khi worker thứ hai hoàn tất.

Nếu chỉ tăng số lần chạy và thấy lỗi lặp lại, vẫn chưa đủ để xác định nguồn. Cần kiểm tra điểm ghi dữ liệu, thứ tự thực thi, khả năng đồng bộ và độ tin cậy của phép quan sát.

### 1.1. Hai hệ thống cần được đánh giá

**Sản phẩm đang được kiểm tra**

- Thread, task, process hoặc worker.
- Shared state và dữ liệu dùng chung.
- Lock, atomic operation, transaction và queue.
- Quy tắc thứ tự, tính nguyên tử và invariant nghiệp vụ.
- Hành vi khi timeout, retry, cancellation hoặc shutdown.

**Test harness**

- Test runner và lịch chạy test.
- Barrier, latch, executor, scheduler và fake clock.
- Mock, spy, stub, fake repository và shared fixture.
- Cách khởi tạo, quan sát và reset state.
- Timeout của test, cleanup và việc thu thập log.

Một test chỉ đáng tin khi cả hai phía đều được kiểm soát đủ để giải thích kết quả.

### 1.2. Phân biệt symptom và root cause

Triệu chứng như flaky, timeout, deadlock hoặc assertion mismatch chỉ mô tả điều quan sát được. Root cause phải chỉ ra thành phần nào vi phạm contract và bằng cách nào.

| Triệu chứng | Có thể là product defect | Có thể là harness defect |
|---|---|---|
| Giá trị cuối sai | Lost update, race, visibility | Assertion đọc quá sớm, fake không thread-safe |
| Test timeout | Deadlock, starvation, lock contention | Barrier không đủ participant, worker pool bị chặn |
| Thứ tự event sai | Thiếu ordering guarantee | Test giả định thứ tự không được bảo đảm |
| Chỉ fail khi chạy song song | Shared state trong sản phẩm | Test dùng chung fixture hoặc mock |
| Chỉ fail trên CI | Race phụ thuộc tải hoặc CPU | Timeout quá ngắn, resource contention |
| Retry làm kết quả khác | Không idempotent, duplicate processing | Test gửi lặp do setup hoặc callback chạy hai lần |
| Test treo khi teardown | Worker không dừng | Harness không đóng executor hoặc không release latch |

Không dùng một dòng trong bảng để kết luận. Dùng nó để lập giả thuyết cần kiểm tra.

## 2. Nhận diện concurrency defect của sản phẩm

Product concurrency defect xảy ra khi hành vi đồng thời vi phạm contract hoặc invariant của sản phẩm.

### 2.1. Các dạng defect thường gặp

- **Race condition:** kết quả phụ thuộc vào thứ tự thao tác không được kiểm soát.
- **Lost update:** một cập nhật ghi đè cập nhật khác.
- **Dirty hoặc stale read:** một luồng đọc dữ liệu chưa commit hoặc dữ liệu cũ.
- **Visibility defect:** thay đổi của một thread không được thread khác quan sát theo memory model.
- **Non-atomic operation:** một thao tác logic bị chia thành nhiều bước có thể xen kẽ.
- **Deadlock:** các luồng chờ tài nguyên theo vòng.
- **Livelock:** các luồng liên tục phản ứng nhưng không tiến triển.
- **Starvation:** một luồng hoặc request không được cấp tài nguyên trong thời gian cần thiết.
- **Duplicate processing:** cùng một logical command tạo side effect nhiều lần.
- **Ordering defect:** event hoặc transition xảy ra sai thứ tự so với contract.
- **Resource ownership defect:** hai worker cùng nghĩ mình sở hữu một lease hoặc lock.

### 2.2. Bắt đầu từ invariant

Invariant là điều kiện phải luôn đúng, kể cả khi nhiều thao tác chạy đồng thời. Ví dụ:

- Số dư không được âm nếu nghiệp vụ cấm overdraft.
- Một đơn chỉ có một lần capture thanh toán hiệu lực.
- Một reservation chỉ thuộc một owner tại một thời điểm.
- Tổng số lượng đã phân bổ không vượt tồn kho.
- Một transition chỉ được commit một lần.
- Mỗi idempotency key chỉ tạo một kết quả nghiệp vụ có hiệu lực.

Invariant giúp phân biệt lỗi thực với khác biệt thứ tự vô hại. Nếu event order khác nhau nhưng invariant và contract đều được giữ, đó có thể không phải defect.

### 2.3. Xác định điểm tuyến tính hóa

Với một thao tác được xem là nguyên tử, xác định thời điểm logic mà nó có hiệu lực: transaction commit, atomic compare-and-set, append vào log hoặc cập nhật trạng thái có điều kiện.

Khi điều tra, cần trả lời:

- Hai operation có thể cùng vượt qua điều kiện kiểm tra không?
- Điểm commit nào quyết định winner?
- Có thể quan sát trạng thái trung gian không?
- Kết quả trả về có khớp với trạng thái đã commit không?

Nếu không chỉ ra được điểm tuyến tính hóa hoặc contract ordering, test có thể đang khẳng định một thứ tự mà hệ thống không hứa hẹn.

## 3. Nhận diện lỗi của test harness

Harness defect là lỗi trong code hỗ trợ kiểm thử hoặc cách test sử dụng công cụ, khiến test không phản ánh đúng hành vi sản phẩm.

### 3.1. Shared state trong test

Hai test hoặc hai worker có thể cùng sửa:

- Một static variable hoặc singleton.
- Một in-memory database dùng chung.
- Một collection không thread-safe.
- Một file hoặc thư mục fixture.
- Một mock có bộ đếm hoặc danh sách lời gọi.
- Một clock hoặc scheduler mutable.

Nếu test không cô lập dữ liệu, một test có thể làm thay đổi điều kiện của test khác. Kết quả có thể chỉ xuất hiện khi test runner chạy song song.

### 3.2. Mock hoặc fake không thread-safe

Mock có thể giữ danh sách invocation, sequence trả về hoặc expectation nội bộ. Nếu framework hoặc mock object không hỗ trợ truy cập đồng thời, test có thể nhận dữ liệu thiếu, đếm sai hoặc hỏng state.

Fake repository tự viết cũng có thể dùng map/list thông thường mà không có synchronization. Khi sản phẩm gọi fake từ nhiều worker, harness đã tạo một dependency có semantics khác với storage thật.

### 3.3. Assertion đọc quá sớm

Test khởi chạy hai task rồi ngay lập tức assert số event là hai. Nếu test chưa chờ cả hai task hoàn tất hoặc chưa đợi condition, assertion có thể đọc được một event và báo lỗi.

Dùng join, await, latch hoặc condition có deadline để xác định điểm quan sát. Không dùng một khoảng sleep tùy ý làm bằng chứng rằng mọi worker đã xong.

### 3.4. Barrier hoặc latch được cấu hình sai

Nếu barrier yêu cầu ba participant nhưng test chỉ khởi chạy hai worker, test sẽ treo. Nếu latch được đếm xuống trước khi worker đến checkpoint, test có thể không còn đồng bộ theo ý định. Nếu latch không được release trong nhánh lỗi, các worker khác có thể treo đến test timeout.

### 3.5. Scheduler giả không mô phỏng runtime

Fake scheduler có thể chạy callback ngay khi advance clock, trong khi runtime thật đưa callback vào queue và thực thi sau. Nếu test giả định fake scheduler phản ánh mọi semantics của event loop, nó có thể bỏ sót race hoặc tạo thứ tự không tồn tại trong production.

### 3.6. Cleanup không hoàn tất

Test kết thúc nhưng worker, timer, subscription hoặc executor vẫn chạy. Tài nguyên còn sót có thể tác động test kế tiếp hoặc làm tiến trình test không thoát.

### 3.7. Timeout test quá ngắn

Timeout của test runner là giới hạn bảo vệ harness. Nếu đặt quá sát thời gian thông thường, CI tải cao có thể làm test fail dù sản phẩm không vi phạm timeout nghiệp vụ. Ngược lại, timeout quá dài làm deadlock bị phát hiện muộn.

Phải tách timeout của test runner khỏi timeout mà sản phẩm đang được kiểm tra.

## 4. Phân biệt test không xác định với product race

Test không xác định (nondeterministic test) cho kết quả khác nhau dù input và code không đổi. Product race có thể gây nondeterminism, nhưng harness cũng có thể là nguồn.

### 4.1. Các câu hỏi phân loại ban đầu

1. Test có thất bại khi chạy riêng lẻ không?
2. Test có thất bại khi chạy song song với test khác không?
3. Có thể tạo lại lỗi bằng một interleaving được điều khiển không?
4. Fake/mock có được truy cập từ nhiều thread không?
5. Test có chờ đúng điều kiện kết thúc của tất cả worker không?
6. Kết quả có vi phạm invariant hay chỉ khác thứ tự không được bảo đảm?
7. Khi thay fake bằng dependency thật hoặc một fake thread-safe, lỗi còn xuất hiện không?

### 4.2. Chạy riêng và chạy song song

So sánh ba chế độ:

- Chạy test một mình.
- Chạy test cùng nhóm test liên quan nhưng tuần tự.
- Chạy test trong suite song song.

Nếu chỉ suite song song thất bại, ưu tiên điều tra shared state giữa test, resource collision và cleanup. Tuy vậy, tải cao cũng có thể làm lộ product race vốn khó xuất hiện khi chạy riêng.

### 4.3. Thay đổi harness có kiểm soát

Thay từng yếu tố một:

- Mock bằng fake thread-safe.
- Fake bằng dependency thật trong integration test.
- Scheduler ảo bằng scheduler/runtime thật.
- Shared fixture bằng fixture riêng.
- Sleep bằng synchronization primitive.

Nếu thay đổi harness làm lỗi biến mất, đó là tín hiệu mạnh nhưng chưa phải bằng chứng cuối cùng. Có thể harness mới đã vô tình thay đổi interleaving và che product defect.

### 4.4. Giữ cùng interleaving khi so sánh

Khi có thể, điều khiển cùng một thứ tự thao tác trên cả phiên bản harness cũ và mới. So sánh state transition, operation log và invariant. Nếu thứ tự không còn tương đương, kết luận từ việc lỗi biến mất sẽ yếu.

## 5. Dùng synchronization primitive để điều khiển thứ tự

Test concurrency nên tạo ra thứ tự thao tác có chủ đích thay vì hy vọng scheduler chọn đúng thời điểm.

### 5.1. Barrier

Barrier cho phép nhiều worker cùng dừng tại một điểm và chỉ tiếp tục khi đủ participant.

Ví dụ, hai worker cùng đọc giá trị ban đầu trước khi được phép cập nhật:

~~~text
barrier = Barrier(parties = 2)

worker A:
    valueA = repository.read()
    barrier.wait()
    repository.write(valueA - 1)

worker B:
    valueB = repository.read()
    barrier.wait()
    repository.write(valueB - 1)
~~~

Nếu cả hai đọc cùng giá trị rồi ghi đè nhau, test có thể làm lộ lost update. Tuy nhiên, barrier chỉ tạo interleaving cần thiết; cần assertion trên invariant và storage thật hoặc fake phù hợp để xác định defect nằm ở đâu.

### 5.2. Latch hoặc event

Latch cho phép test chờ worker đến một checkpoint và chủ động release:

~~~text
entered = CountDownLatch(2)
continueWork = CountDownLatch(1)

worker:
    entered.countDown()
    continueWork.await()
    performUpdate()

start two workers
assert entered.await(testDeadline)
continueWork.countDown()
join both workers
~~~

Mọi wait phải có deadline của test để lỗi harness không treo vô hạn. Nếu worker ném exception trước checkpoint, test phải thu được exception và release các participant còn lại trong cleanup.

### 5.3. Deferred promise hoặc controllable future

Deferred promise cho phép test quyết định khi nào dependency hoàn tất. Nó hữu ích cho completion/timeout race, late response và cancellation.

### 5.4. Executor có thể điều khiển

Một controllable executor giữ task trong queue để test chọn task nào chạy trước. Nó phù hợp cho logic scheduling, nhưng không thay thế kiểm thử trên executor thật khi hành vi phụ thuộc thread pool, memory visibility hoặc lock của runtime.

### 5.5. Khi nào dùng lock trong harness?

Lock có thể bảo vệ state của fake hoặc fixture. Nhưng không dùng cùng một lock để vô tình tuần tự hóa mọi thao tác sản phẩm nếu mục tiêu là kiểm tra concurrency. Harness phải bảo vệ state của chính nó mà vẫn giữ được interleaving sản phẩm cần kiểm tra.

## 6. Kiểm tra mock, spy và fake dưới tải đồng thời

Test double là một phần của harness và có thể tạo lỗi riêng.

### 6.1. Xác minh thread-safety

Kiểm tra tài liệu của framework hoặc implementation:

- Invocation recording có thread-safe không?
- Sequence response có được bảo đảm khi nhiều thread gọi không?
- Callback có thể chạy đồng thời không?
- Reset mock có thể diễn ra khi invocation đang chạy không?
- Argument captor có giữ đầy đủ lời gọi không?

Không suy ra thread-safety chỉ từ việc mock hoạt động trong unit test tuần tự.

### 6.2. Không assert thứ tự tuyệt đối nếu không có contract

Hai worker có thể gọi cùng dependency theo thứ tự khác nhau qua mỗi lần chạy. Nếu contract chỉ yêu cầu cả hai request được xử lý, assertion về thứ tự có thể làm test flaky.

Khi thứ tự là yêu cầu nghiệp vụ, cần tạo synchronization hoặc sequence number ở boundary và kiểm tra đúng cam kết đó.

### 6.3. Fake repository

Fake repository dùng trong concurrency test nên có semantics rõ:

- Operation nào atomic?
- Read có nhìn thấy write đã commit không?
- Có unique constraint hoặc compare-and-set không?
- Transaction được mô phỏng đến mức nào?
- Concurrent save có thể ghi đè không?

Nếu fake không mô phỏng transaction hoặc isolation của production, đừng dùng kết quả fake để kết luận database thật an toàn.

### 6.4. Tránh assertion dựa vào invocation count nội bộ

Một request có thể được retry nội bộ hoặc chia thành nhiều operation. Chỉ assert số lần gọi ở boundary khi số lần có ý nghĩa như “không charge hai lần” hoặc “chỉ phát một event hiệu lực”. Đếm lời gọi helper không phải bằng chứng về số side effect.

## 7. Cô lập fixture và test chạy song song

Test isolation là điều kiện để kết quả không phụ thuộc test nào chạy trước.

### 7.1. Mỗi test có namespace dữ liệu riêng

Dùng identifier duy nhất hoặc schema/database riêng theo test. Nếu không thể, xóa dữ liệu đúng phạm vi và đảm bảo test không chạy đồng thời trên cùng resource.

### 7.2. Không chia sẻ mutable fixture

Một object fixture dùng chung có thể bị test khác sửa trong lúc assertion đang chạy. Tạo fixture mới cho mỗi test hoặc cung cấp immutable data.

### 7.3. Tài nguyên ngoài tiến trình

Các resource dễ xung đột:

- Port mạng cố định.
- File tạm có tên cố định.
- Queue hoặc topic dùng chung.
- Database record có key cố định.
- Redis key hoặc distributed lock.
- Tài khoản sandbox và quota giới hạn.

Dùng namespace riêng, cấp phát động hoặc serialize test nếu resource không hỗ trợ cô lập.

### 7.4. Teardown phải chờ công việc kết thúc

Teardown không chỉ gửi stop signal. Nó phải chờ worker kết thúc hoặc ghi nhận rõ task còn sống và làm test fail theo policy. Nếu teardown trả về khi worker còn chạy, test sau có thể bị ảnh hưởng.

### 7.5. Kiểm tra test isolation

Chạy test theo nhiều thứ tự, chạy lặp và chạy song song. Có thể randomize order để phát hiện phụ thuộc ẩn. Khi một test fail chỉ sau test khác, lưu seed hoặc order để tái lập.

## 8. Phân biệt race condition với thứ tự không được bảo đảm

Không phải mọi thứ tự khác nhau đều là lỗi.

### 8.1. Contract ordering

Một số contract yêu cầu:

- Commit trước khi publish event.
- Authorization trước khi đọc tài nguyên.
- Một state transition hoàn tất trước transition kế tiếp.
- Không gửi payment trước khi order được xác nhận.

Các thứ tự này cần test trực tiếp.

### 8.2. Thứ tự không được bảo đảm

Nếu hai notification độc lập không có ordering guarantee, test không nên đòi notification A luôn xuất hiện trước B. Có thể kiểm tra cả hai đều xuất hiện và payload đúng.

### 8.3. Dùng invariant thay vì thứ tự giả định

Khi thứ tự không quan trọng, kiểm tra:

- Không mất event.
- Không tạo duplicate có hiệu lực.
- Trạng thái cuối hợp lệ.
- Tổng số lượng bảo toàn.
- Mọi operation hoàn tất trong giới hạn.

### 8.4. Phân biệt eventual consistency

Một read ngay sau write có thể trả dữ liệu cũ nếu hệ thống có eventual consistency. Nếu contract cho phép độ trễ, test phải chờ condition trong một deadline xác định và kiểm tra cuối cùng đạt trạng thái yêu cầu. Không assert read tức thời nếu sản phẩm không cam kết strong consistency.

## 9. Tái lập lỗi bằng controlled interleaving

Khi có giả thuyết product race, tạo một lịch thực thi xác định để ép các bước quan trọng xen kẽ.

### 9.1. Ví dụ lost update

Giả sử số dư ban đầu là 100. Hai thao tác đồng thời rút 30 và 50. Nếu cả hai đọc 100 rồi ghi lần lượt 70 và 50, một cập nhật bị mất. Kết quả đúng theo quy tắc tuần tự phải là 20 nếu cả hai giao dịch đều được chấp nhận.

Test cần:

1. Tạo account với balance 100.
2. Dùng hook hoặc barrier để cả hai thao tác đọc trước khi cho phép ghi.
3. Release hai thao tác.
4. Chờ cả hai hoàn tất.
5. Kiểm tra balance, ledger và số giao dịch được commit.
6. Kiểm tra invariant balance bằng initial balance trừ tổng debit đã commit.

Nếu test dùng fake repository có map không thread-safe, lặp lại với repository thật hoặc fake đã được xác minh để tách nguồn lỗi.

### 9.2. Ví dụ duplicate message

Hai worker nhận cùng message do redelivery. Điều khiển cả hai đi qua bước đọc “chưa xử lý” trước khi commit. Sau đó cho cả hai tiếp tục và kiểm tra chỉ một business effect được tạo.

Nếu test chỉ dùng mock đếm handler call, nó có thể báo hai lần gọi dù broker delivery hai lần là hợp lệ. Cần kiểm tra kết quả nghiệp vụ hoặc idempotency store.

### 9.3. Ví dụ stale result

Request A bắt đầu trước và bị trì hoãn. Request B bắt đầu sau, hoàn tất trước. Sau đó A trả kết quả cũ. Kiểm tra version hoặc conditional update ngăn A ghi đè B.

### 9.4. Ví dụ deadlock

Dùng hai worker và latch để mỗi worker giữ một lock rồi chờ lock còn lại. Test runner cần timeout hữu hạn, thu thread dump hoặc lock owner khi hết hạn và giải phóng latch trong cleanup nếu có thể.

## 10. Chẩn đoán timeout và deadlock của harness

Một test bị timeout có thể do sản phẩm deadlock hoặc do harness tự khóa.

### 10.1. Kiểm tra participant count

- Barrier parties có bằng số worker thực sự khởi chạy không?
- Có worker nào fail trước khi tới barrier?
- Có nhánh exception không release latch?
- Thread pool có đủ worker để chạy các task đang chờ nhau không?

Một lỗi thường gặp là submit N task vào pool có N-1 thread, trong khi mỗi task giữ thread để chờ task khác được schedule. Đây là deadlock do cách test dựng executor.

### 10.2. Thu thập thread dump

Khi timeout:

- Ghi thread name và state.
- Xem stack trace tại thời điểm treo.
- Xác định lock đang giữ và lock đang chờ.
- Xác định thread nào là test runner, worker sản phẩm và worker harness.
- Kiểm tra có thread đang chờ latch hoặc future do test tạo không.

Stack trace thường giúp phân biệt product lock cycle với harness wait không được release.

### 10.3. Phân tích wait-for graph

~~~text
Thread A holds Lock 1, waits for Lock 2
Thread B holds Lock 2, waits for Lock 1
~~~

Đây là vòng chờ có thể chỉ ra deadlock. Nếu một thread đang chờ CountDownLatch do test tạo và không có participant nào còn khả năng release, nguyên nhân nằm ở harness hoặc cách phối hợp test.

### 10.4. Không chỉ tăng timeout

Tăng test timeout có thể hữu ích nếu CI thiếu tài nguyên, nhưng không sửa được barrier sai, deadlock hoặc task bị bỏ quên. Trước khi điều chỉnh, đo thời gian từng giai đoạn và xác định thread nào không tiến triển.

## 11. Phân biệt lỗi memory visibility với lỗi quan sát của test

Một thread ghi dữ liệu không có nghĩa thread khác sẽ quan sát ngay nếu thiếu synchronization theo memory model.

### 11.1. Product visibility defect

Nếu sản phẩm chia sẻ mutable state mà không dùng synchronization phù hợp, một thread có thể đọc giá trị cũ hoặc không thấy cập nhật theo cách contract yêu cầu.

### 11.2. Harness observation defect

Test có thể đọc biến kết quả trước khi worker publish kết quả, hoặc đọc qua một collection không thread-safe. Đây là lỗi trong cách test quan sát, không nhất thiết là lỗi memory visibility của sản phẩm.

### 11.3. Dùng happens-before

Synchronization primitive như join, latch, lock hoặc concurrent queue có thể thiết lập quan hệ happens-before theo runtime. Test nên dùng primitive phù hợp để đảm bảo kết quả worker được publish trước khi assertion đọc.

Không thêm volatile hoặc lock vào sản phẩm chỉ để làm test pass nếu chưa chứng minh đó là yêu cầu của contract. Cũng không đọc shared variable không đồng bộ rồi kết luận sản phẩm vi phạm memory model.

### 11.4. Kiểm tra qua boundary an toàn

Ưu tiên lấy kết quả qua future completion, concurrent collection hoặc API có synchronization rõ ràng. Nếu test cần kiểm tra visibility của một primitive cụ thể, viết test chuyên biệt cho primitive và memory semantics, tách khỏi test nghiệp vụ.

## 12. Kiểm tra harness bằng chính test của harness

Harness quan trọng cần có contract và test riêng. Không nên mặc định công cụ hỗ trợ test luôn đúng.

### 12.1. Test barrier và latch

- Đủ participant thì tất cả được release.
- Thiếu participant thì timeout có kiểm soát.
- Một participant bị exception thì các participant khác không treo vô hạn.
- Reset barrier chỉ xảy ra theo semantics đã định.
- Countdown nhiều lần không làm state sai.

### 12.2. Test fake scheduler

- Task chưa đến hạn không chạy.
- Task đúng hạn được đưa vào ready queue.
- Task sau hạn được xử lý theo contract.
- Cancel timer ngăn callback nếu scheduler cam kết điều đó.
- Callback ném exception không làm mất task khác ngoài policy.
- Advance time không chạy callback nhiều lần.
- Callback schedule thêm task có thứ tự xác định.

### 12.3. Test fake repository

- Concurrent read/write có semantics rõ.
- Unique key được bảo vệ.
- Atomic update không mất cập nhật.
- Snapshot hoặc iteration không làm hỏng khi có writer.
- Cleanup fixture không xóa dữ liệu của test khác.

### 12.4. Test mock wrapper

Nếu nhóm có wrapper riêng quanh mocking framework, test việc ghi nhận concurrent invocation, argument capture, reset và verification. Giữ wrapper đơn giản để tránh tạo một mocking framework thứ hai.

### 12.5. Mutation hoặc fault injection cho harness

Có thể cố ý tạo lỗi như bỏ synchronization trong fake, không release latch hoặc gọi callback hai lần để xác minh test harness phát hiện được. Đây là cách đánh giá độ nhạy của harness, nhưng phải thực hiện trong test riêng và cô lập.

## 13. Dùng stress test và repetition đúng cách

Chạy lặp nhiều lần có thể tăng khả năng bắt lỗi hiếm, nhưng không thay thế kiểm soát interleaving.

### 13.1. Stress test

Stress test tạo nhiều worker, request hoặc message trong thời gian dài. Nó hữu ích để tìm race phụ thuộc tải, contention, starvation và resource leak.

### 13.2. Lặp có seed

Nếu test sinh dữ liệu hoặc thứ tự ngẫu nhiên, ghi seed để tái lập. Khi fail, lưu sequence thao tác và seed cùng với trạng thái đầu.

### 13.3. Controlled test và stress test bổ trợ nhau

- Controlled interleaving kiểm tra một race đã giả thuyết.
- Stress test tìm tương tác chưa dự đoán.
- Integration test kiểm tra semantics của database, broker hoặc runtime thật.
- Observability giúp xác định nơi xảy ra sai lệch.

Không xem stress test pass là chứng minh không có race. Nó chỉ nói chưa quan sát được lỗi trong phạm vi và thời gian chạy đó.

### 13.4. Không biến retry thành kết luận

Nếu test fail 1 trong 1000 lần, ghi tỷ lệ và điều kiện. Không loại flaky test chỉ bằng cách retry đến khi pass. Retry có thể làm mất bằng chứng và che defect.

## 14. Quy trình điều tra một concurrency test thất bại

1. **Đóng băng bằng chứng:** lưu commit, test name, seed, test order, runtime, cấu hình và log.
2. **Phân loại triệu chứng:** assertion mismatch, timeout, deadlock, duplicate side effect hay resource leak.
3. **Kiểm tra harness:** fixture, mock/fake, barrier, latch, scheduler, executor, timeout và teardown.
4. **Chạy cô lập:** chạy riêng test, tuần tự với nhóm liên quan và song song toàn suite.
5. **Xác định invariant:** viết rõ điều kiện nào bị vi phạm và tại boundary nào.
6. **Tái lập thứ tự:** tạo controlled interleaving với synchronization primitive.
7. **So sánh dependency:** dùng fake thread-safe hoặc integration dependency thật khi cần.
8. **Thu thập trace:** thread dump, operation ID, state transition, lock owner và event order.
9. **Thử giả thuyết từng bước:** thay một yếu tố harness mỗi lần, giữ cùng scenario nếu có thể.
10. **Kết luận nguồn lỗi:** product, harness, môi trường hoặc chưa đủ bằng chứng.
11. **Sửa đúng tầng:** sửa logic sản phẩm hoặc sửa harness; tránh thêm delay ngẫu nhiên để che lỗi.
12. **Giữ regression:** tạo test nhỏ tái lập nguyên nhân và một test tích hợp nếu semantics phụ thuộc runtime thật.

## 15. Ví dụ: xác định lỗi lost update

Giả sử hệ thống quản lý số lượng tồn kho. Hai đơn hàng cùng đặt một sản phẩm khi số lượng còn 1. Yêu cầu là không được xác nhận cả hai đơn.

### 15.1. Kịch bản

| Bước | Worker A | Worker B |
|---|---|---|
| 1 | Đọc stock = 1 | |
| 2 | | Đọc stock = 1 |
| 3 | Kiểm tra đủ hàng | |
| 4 | | Kiểm tra đủ hàng |
| 5 | Ghi stock = 0, xác nhận đơn | |
| 6 | | Ghi stock = 0, xác nhận đơn |

Trạng thái cuối stock bằng 0 nhưng hai đơn đều được xác nhận. Chỉ kiểm tra stock không âm sẽ bỏ sót defect; invariant cần thêm rằng tổng quantity đã reserve không vượt stock ban đầu.

### 15.2. Test xác định

- Tạo stock bằng 1.
- Dùng barrier để hai worker cùng đọc trước khi cập nhật.
- Release cả hai.
- Chờ cả hai hoàn tất.
- Assert đúng một đơn được xác nhận.
- Assert một đơn bị từ chối vì hết hàng.
- Assert stock và reservation ledger nhất quán.

### 15.3. Tách harness defect

Chạy scenario với:

- Repository fake thread-safe có semantics đã định.
- Repository integration trên database thật.
- Fake không thread-safe chỉ trong test harness self-test để xác minh harness có thể phát hiện sai lệch của double.

Nếu fake không thread-safe tạo kết quả sai nhưng database thật không tái lập cùng lịch, chưa thể kết luận sản phẩm an toàn. Cần kiểm tra transaction hoặc atomic update mà production thực sự sử dụng.

## 16. Ví dụ: timeout trong test nhưng không có product deadlock

Một test tạo hai worker vào fixed thread pool chỉ có một thread. Worker đầu tiên chạy và chờ latch do worker thứ hai sẽ release. Worker thứ hai nằm trong queue, không thể được schedule vì thread duy nhất đang bị chặn.

### 16.1. Triệu chứng

- Test timeout sau thời gian cố định.
- Thread dump cho thấy worker đang chờ latch.
- Task thứ hai chưa bắt đầu.
- Không có lock cycle trong code sản phẩm.

### 16.2. Root cause

Harness dùng pool nhỏ hơn số worker cần đồng thời chạy. Đây là starvation/deadlock do test setup.

### 16.3. Cách sửa

- Cấp đủ worker cho scenario.
- Dùng executor controllable hoặc virtual thread nếu phù hợp.
- Tránh giữ worker slot trong khi chờ một task chỉ có thể chạy trên cùng pool.
- Giữ timeout hữu hạn và thu thread dump khi fail.

Không tăng timeout vì task thứ hai sẽ không bao giờ được schedule trong cấu hình đó.

## 17. Ví dụ: assertion sai do eventual consistency

Một command ghi record vào primary store và phát event để cập nhật read model. Test gọi command rồi đọc read model ngay lập tức. Thỉnh thoảng read model chưa được cập nhật và test fail.

### 17.1. Xác định contract

Nếu sản phẩm cam kết eventual consistency trong một khoảng, read model có thể cũ ngay sau command. Test cần đợi condition đạt trong deadline được quy định.

### 17.2. Phân biệt với mất event

- Nếu read model cập nhật trong deadline, test assertion tức thời là lỗi harness.
- Nếu event bị mất hoặc worker không xử lý, đó có thể là product defect.
- Nếu không có SLA hoặc consistency contract rõ, expected result chưa đủ xác định.

### 17.3. Cách test

Dùng polling có deadline và log trạng thái từng lần đọc. Không dùng sleep cố định rồi giả định read model đã đồng bộ. Khi hết deadline, lưu event ID, consumer offset và read model state để điều tra.

## 18. Bằng chứng cần có trước khi kết luận

Một báo cáo concurrency defect nên có dữ liệu đủ để người khác tái lập.

### 18.1. Bằng chứng sản phẩm

- Invariant hoặc requirement bị vi phạm.
- Operation và actor tham gia.
- State trước và sau.
- Event order hoặc interleaving.
- Điểm commit hoặc điểm tuyến tính hóa.
- Side effect thực tế.
- Thread dump hoặc trace nếu có deadlock.

### 18.2. Bằng chứng harness

- Cấu hình executor, scheduler và timeout.
- Barrier/latch participant count.
- Mock/fake được dùng và thread-safety của nó.
- Fixture scope và dữ liệu chia sẻ.
- Assertion được thực thi khi nào.
- Worker còn sống sau teardown hay không.
- Test order và seed.

### 18.3. Mức độ kết luận

| Kết luận | Bằng chứng tối thiểu |
|---|---|
| Product defect | Reproduction cho thấy invariant/contract bị vi phạm ở code hoặc dependency sản phẩm |
| Harness defect | Reproduction cho thấy test setup, fake, assertion hoặc cleanup tạo lỗi độc lập với hành vi sản phẩm |
| Environment issue | Lỗi gắn với tài nguyên hoặc cấu hình môi trường và có bằng chứng cụ thể |
| Inconclusive | Chưa tái lập được hoặc chưa tách được các giả thuyết |

Ghi Inconclusive khi bằng chứng chưa đủ. Không ép kết luận chỉ để đóng test failure.

## 19. Anti-pattern cần tránh

| Anti-pattern | Vì sao không đáng tin | Cách làm phù hợp |
|---|---|---|
| Dùng sleep để tạo interleaving | Scheduler và tải làm thay đổi timing | Barrier, latch hoặc controlled executor |
| Retry test tới khi pass | Che tỷ lệ lỗi và mất bằng chứng | Lưu seed, order và lần fail |
| Mock mọi dependency | Không kiểm tra semantics đồng thời thật | Giữ dependency thuần thật và test adapter riêng |
| Fake repository không thread-safe | Tạo race của harness | Xác định và kiểm tra semantics fake |
| Assert thứ tự không thuộc contract | Fail khi scheduler đổi thứ tự hợp lệ | Assert invariant và kết quả cuối |
| Đọc shared state không đồng bộ | Assertion có thể thấy dữ liệu cũ | Join, future, latch hoặc concurrent collection |
| Bỏ qua worker sau teardown | Worker cũ tác động test sau | Chờ termination và kiểm tra thread còn sống |
| Tăng timeout vô hạn | Deadlock bị phát hiện muộn | Deadline hữu hạn và thread dump |
| Chỉ chạy test trên fake | Bỏ sót isolation/transaction thật | Integration test tại boundary rủi ro cao |
| Thêm lock toàn cục để test ổn định | Tuần tự hóa và che product race | Chỉ bảo vệ state của harness |
| Xem mọi thứ tự khác nhau là lỗi | Đòi hỏi ordering không có trong contract | Làm rõ guarantee và kiểm tra invariant |
| Xem stress test pass là bằng chứng an toàn | Không gian interleaving chưa được bao phủ | Kết hợp controlled test, stress và integration |

## 20. Checklist trước khi chốt concurrency test

- [ ] Test liên kết với requirement hoặc invariant cụ thể.
- [ ] Đã xác định actor, shared state và điểm commit.
- [ ] Đã phân biệt product code với code của harness.
- [ ] Fixture được cô lập và không chia sẻ mutable state ngoài ý muốn.
- [ ] Mock, spy và fake có semantics thread-safety rõ.
- [ ] Barrier/latch có đúng participant count và timeout hữu hạn.
- [ ] Worker exception không khiến participant khác treo vô hạn.
- [ ] Assertion chỉ chạy sau khi điều kiện hoàn tất hoặc đồng bộ đã được xác lập.
- [ ] Không dùng sleep cố định làm cơ chế đồng bộ chính.
- [ ] Executor có đủ worker để thực thi scenario.
- [ ] Scheduler ảo không bị xem là bản sao hoàn hảo của runtime thật.
- [ ] Cleanup chờ worker, timer, subscription và executor kết thúc.
- [ ] Test chạy riêng, tuần tự và song song khi cần kiểm tra isolation.
- [ ] Có controlled interleaving cho race quan trọng.
- [ ] Có integration test cho transaction, isolation, broker hoặc runtime semantics liên quan.
- [ ] Assertion kiểm tra invariant và side effect, không chỉ invocation count.
- [ ] Eventual consistency được kiểm tra bằng condition và deadline.
- [ ] Khi timeout, có thread dump hoặc dữ liệu wait/lock đủ để điều tra.
- [ ] Seed, test order, runtime và cấu hình được lưu khi test fail.
- [ ] Kết luận product, harness, environment hoặc inconclusive dựa trên bằng chứng.
- [ ] Regression test tái lập được root cause sau khi sửa.

Một concurrency test đáng tin phải chứng minh được cả điều kiện thực thi lẫn điều kiện quan sát. Hãy bảo vệ state của harness, điều khiển interleaving bằng synchronization, chờ worker hoàn tất và kiểm tra invariant tại boundary phù hợp. Khi test thất bại, phân tích thread, task, fixture và dependency để xác định nguồn lỗi trước khi sửa. Cách làm này giúp tránh sửa sản phẩm vì lỗi của test, đồng thời tránh đổ lỗi cho harness khi sản phẩm thực sự vi phạm contract đồng thời.
