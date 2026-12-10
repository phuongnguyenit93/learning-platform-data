# Giới hạn suy luận từ một lịch thực thi hoặc một lần chạy

Kiểm thử đồng thời (concurrency testing) phải đối mặt với một khó khăn khác với kiểm thử tuần tự: cùng một chương trình và cùng một dữ liệu đầu vào có thể tạo ra nhiều kết quả quan sát được tùy theo cách các luồng, tác vụ hoặc tiến trình được xen kẽ. Một lần chạy thành công chỉ cho biết một lịch thực thi cụ thể đã không làm lộ lỗi. Nó không chứng minh các lịch khác cũng an toàn.

Ví dụ, hai người học cùng đăng ký vào khóa học chỉ còn một chỗ. Trong một lần chạy, hệ thống có thể xử lý yêu cầu A xong trước rồi mới xử lý B, nên chỉ một người được ghi danh. Lần chạy đó có thể PASS. Nhưng nếu hai yêu cầu cùng đọc số chỗ trước khi một yêu cầu cập nhật, cả hai có thể cùng được chấp nhận. Một lịch chạy tuần tự không bộc lộ lỗi này.

**Lịch thực thi (execution schedule)** mô tả thứ tự các bước của những tác vụ đồng thời được thực hiện và cách chúng xen kẽ. **Một lần chạy (run)** chỉ quan sát một lịch cụ thể dưới một cấu hình, tải, dữ liệu và môi trường nhất định. Vì vậy, không thể suy rộng từ “test đã PASS một lần” thành “không có race condition”, “không thể mất cập nhật” hoặc “mọi thứ tự đều đúng”.

Bài học này tập trung vào giới hạn của suy luận từ một lịch hoặc một lần chạy. Người kiểm thử cần hiểu những gì một lần PASS thực sự chứng minh, xây dựng oracle dựa trên bất biến và hợp đồng, chủ động tạo các lịch cạnh tranh có ý nghĩa, và kết hợp kiểm thử có kiểm soát với stress test, lặp lại và khám phá lịch thực thi. Mục tiêu là thu thập bằng chứng mạnh hơn mà không tuyên bố rằng một số lần chạy hữu hạn đã chứng minh mọi lịch đều an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao một lần chạy đồng thời chỉ cung cấp bằng chứng cho lịch đã quan sát.
- Phân biệt đầu vào, lịch thực thi, kết quả và trạng thái môi trường.
- Nhận diện race condition, lost update, check-then-act và lỗi đồng bộ hóa.
- Mô tả quan hệ happens-before và các điểm xen kẽ có thể làm thay đổi kết quả.
- Viết oracle dựa trên bất biến, tính nguyên tử và hợp đồng nghiệp vụ.
- Thiết kế test có kiểm soát bằng barrier, latch, hook hoặc scheduler.
- Phân biệt kiểm thử lặp/stress với khám phá lịch có hệ thống.
- Dùng history và linearizability để đánh giá thao tác đồng thời khi phù hợp.
- Phân tích vì sao một lỗi chỉ xuất hiện ở một số lịch.
- Ghi nhận giới hạn bao phủ lịch và mức độ tin cậy của kết quả.
- Tránh kết luận tuyệt đối từ một lần PASS hoặc một số lần lặp hữu hạn.

## 1. Một lần chạy chỉ là một quan sát

Trong kiểm thử tuần tự, cùng đầu vào và cùng trạng thái ban đầu thường tạo cùng chuỗi thao tác. Trong kiểm thử đồng thời, scheduler, hệ điều hành, runtime, tải máy và thời điểm I/O có thể thay đổi thứ tự xen kẽ.

Giả sử hai tác vụ cùng thực hiện:

~~~text
Tác vụ A: đọc số chỗ -> kiểm tra còn chỗ -> giảm số chỗ -> ghi danh
Tác vụ B: đọc số chỗ -> kiểm tra còn chỗ -> giảm số chỗ -> ghi danh
~~~

Nếu A hoàn tất trước khi B đọc, B sẽ thấy trạng thái mới. Nếu cả A và B cùng đọc trạng thái cũ trước khi một bên ghi, cả hai có thể cùng kết luận còn chỗ.

Một lần chạy có thể tình cờ tạo lịch:

~~~text
A: read
A: check
A: update
A: enroll
B: read
B: check
B: reject
~~~

Lịch này không bộc lộ lỗi vượt sức chứa. Nhưng một lịch khác có thể là:

~~~text
A: read
B: read
A: check
B: check
A: update
B: update
A: enroll
B: enroll
~~~

Nếu thao tác kiểm tra và cập nhật không nguyên tử, lịch thứ hai có thể làm số ghi danh vượt giới hạn.

### 1.1. PASS nói lên điều gì?

Khi test đồng thời PASS, kết luận chính xác là:

- Với phiên bản mã, cấu hình, dữ liệu và môi trường đã dùng;
- dưới lịch thực thi được scheduler tạo ra hoặc test ép buộc;
- các assertion đã quan sát đều đúng.

Kết quả đó không chứng minh:

- Mọi lịch xen kẽ đều đúng.
- Không có race condition ở đường đi chưa được kích hoạt.
- Không có deadlock hoặc starvation trong mọi điều kiện tải.
- Không có lỗi chỉ xuất hiện trên kiến trúc, runtime hoặc số lõi khác.
- Tác vụ luôn hoàn tất trong một giới hạn thời gian chưa được kiểm tra.

Hãy ghi rõ phạm vi quan sát thay vì mở rộng kết luận vượt quá bằng chứng.

### 1.2. Một lần FAIL cũng cần được diễn giải cẩn thận

Một lần chạy thất bại là bằng chứng có giá trị rằng một điều kiện cụ thể đã làm lộ sai khác. Tuy nhiên, cần phân biệt:

- Lỗi sản phẩm có thể tái hiện bằng lịch và dữ liệu đã lưu.
- Timeout do hệ thống chậm hoặc môi trường quá tải.
- Lỗi test do barrier, latch hoặc cleanup thiết lập sai.
- Assertion phụ thuộc vào một thứ tự mà hợp đồng không cam kết.
- Tác động từ test khác dùng chung dữ liệu hoặc tài nguyên.

Một thất bại không tái hiện được vẫn cần được ghi nhận và điều tra. Không nên loại bỏ chỉ vì chạy lại thấy PASS.

## 2. Đầu vào không phải là toàn bộ điều kiện của một lần chạy

Khi nói “cùng một đầu vào”, người kiểm thử đôi khi chỉ nghĩ đến request hoặc dữ liệu. Với hệ thống đồng thời, còn nhiều yếu tố có thể thay đổi:

- Lịch xen kẽ các bước của từng tác vụ.
- Số lượng thread, worker hoặc process.
- Số lõi CPU và mức tải của máy.
- Thời điểm hoàn tất I/O và callback.
- Trạng thái cache, connection pool và queue.
- Thời điểm GC, context switch hoặc timer.
- Thứ tự message được giao và retry.
- Mức độ tranh chấp lock và tài nguyên.
- Phiên bản runtime, driver và hệ điều hành.

Hai lần chạy có cùng request nhưng khác lịch có thể cho kết quả khác. Ngược lại, hai lần chạy cùng seed hoặc cùng dữ liệu chưa chắc tạo cùng lịch nếu scheduler và môi trường không được kiểm soát.

### 2.1. Phân biệt bốn thành phần

| Thành phần | Mô tả | Ví dụ |
|---|---|---|
| Đầu vào nghiệp vụ | Request và dữ liệu ban đầu | Hai người học đăng ký một khóa học |
| Trạng thái ban đầu | Trạng thái hệ thống trước khi chạy | Khóa học còn một chỗ |
| Lịch thực thi | Thứ tự xen kẽ các bước | Cả hai request cùng đọc trước khi cập nhật |
| Môi trường | Runtime, máy, tải và dependency | 4 worker, database test, CI đang tải |

Khi test thất bại, cần lưu đủ thông tin để biết phần nào đã thay đổi.

### 2.2. Cùng kết quả không có nghĩa cùng lịch

Hai lịch khác nhau có thể cùng tạo kết quả đúng. Việc quan sát cùng trạng thái cuối không chứng minh mọi thứ tự đều đã được thử. Có thể test chưa tạo được lịch nguy hiểm hoặc assertion chỉ kiểm tra một phần trạng thái.

Ngược lại, kết quả khác nhau không tự động là lỗi. Nếu hợp đồng cho phép hai tác vụ độc lập hoàn tất theo bất kỳ thứ tự nào, thứ tự event có thể khác mà trạng thái nghiệp vụ vẫn hợp lệ.

## 3. Lịch thực thi và điểm xen kẽ

Một tác vụ đồng thời thường gồm nhiều bước nhỏ: đọc dữ liệu, tính toán, kiểm tra điều kiện, ghi trạng thái, phát event hoặc trả kết quả. Scheduler có thể chuyển quyền thực thi giữa các bước.

### 3.1. Lịch tuần tự và lịch xen kẽ

Với hai tác vụ A và B, lịch tuần tự có thể là:

~~~text
A1 -> A2 -> A3 -> B1 -> B2 -> B3
~~~

Hoặc:

~~~text
B1 -> B2 -> B3 -> A1 -> A2 -> A3
~~~

Lịch xen kẽ có thể là:

~~~text
A1 -> B1 -> A2 -> B2 -> A3 -> B3
~~~

Một lịch xen kẽ chỉ nguy hiểm khi thứ tự đó làm lộ sự phụ thuộc hoặc tranh chấp mà code không xử lý đúng. Không phải mọi hoán vị bước đều hợp lệ; thứ tự bên trong mỗi tác vụ và các quan hệ đồng bộ hóa có thể ràng buộc lịch.

### 3.2. Không gian lịch tăng rất nhanh

Khi có nhiều tác vụ và nhiều điểm có thể chuyển quyền, số lịch có thể tăng theo cấp số nhân hoặc giai thừa tùy mô hình. Nếu mỗi tác vụ có nhiều bước, số cách xen kẽ hợp lệ nhanh chóng vượt khả năng kiểm tra hết.

Vì vậy, kiểm thử thực tế cần:

- Ưu tiên các điểm tranh chấp và ranh giới đồng bộ hóa.
- Tạo lịch đại diện cho các rủi ro đã biết.
- Dùng invariant để kiểm tra nhiều lịch.
- Khám phá lịch có hệ thống trong phạm vi nhỏ khi có thể.
- Dùng stress test để tăng cơ hội gặp lịch hiếm.
- Ghi rõ phần lịch chưa được bao phủ.

Một số công cụ dùng partial order reduction để tránh thử các lịch chỉ khác thứ tự của thao tác độc lập. Kỹ thuật này hữu ích khi mô hình hóa được quan hệ phụ thuộc, nhưng không loại bỏ nhu cầu xác định đúng các sự kiện có ảnh hưởng lẫn nhau.

## 4. Quan hệ happens-before và đồng bộ hóa

Quan hệ **happens-before** mô tả một thao tác được bảo đảm xảy ra trước thao tác khác theo mô hình bộ nhớ hoặc cơ chế đồng bộ của nền tảng. Đây là cơ sở để phân biệt thứ tự được bảo đảm với thứ tự chỉ tình cờ quan sát.

Ví dụ:

- Một thread ghi dữ liệu rồi unlock mutex.
- Thread khác lock cùng mutex rồi đọc dữ liệu.
- Cơ chế đồng bộ có thể bảo đảm việc ghi trước đó được nhìn thấy sau khi lock thành công.

Nếu không có quan hệ đồng bộ thích hợp, test không nên giả định thread B sẽ thấy mọi thay đổi của thread A chỉ vì A thường chạy trước trong môi trường phát triển.

### 4.1. Các cơ chế tạo thứ tự

Tùy ngôn ngữ và runtime:

- Mutex hoặc lock.
- Semaphore.
- Atomic operation.
- Channel hoặc message passing.
- Future/Promise completion.
- Latch, barrier và condition variable.
- Transaction và khóa ở database.

Mỗi cơ chế có semantics riêng. Test cần dùng đúng cơ chế được sản phẩm sử dụng và hiểu giới hạn của nó.

### 4.2. Không dùng sleep để tạo happens-before

Ví dụ:

~~~text
thread A: write sharedValue
thread A: sleep(10ms)
thread B: read sharedValue
~~~

Sleep không tạo quan hệ đồng bộ hóa giữa hai thread. Nó chỉ thay đổi cơ hội scheduler chạy từng thread. Test có thể PASS trên một máy và thất bại trên máy khác.

Nếu cần thread B đọc sau khi A ghi, dùng latch, barrier, lock hoặc cơ chế đồng bộ được thiết kế cho mục đích đó.

### 4.3. Data race và race condition

**Data race** thường chỉ việc nhiều luồng truy cập cùng vùng nhớ, ít nhất một truy cập là ghi, mà không có đồng bộ hóa phù hợp theo mô hình bộ nhớ. Trong một số ngôn ngữ, data race có thể dẫn đến hành vi không xác định hoặc vi phạm memory model.

**Race condition** rộng hơn: kết quả phụ thuộc vào thứ tự hoặc thời điểm thực thi. Nó có thể xảy ra ngay cả khi từng thao tác bộ nhớ riêng lẻ là atomic, ví dụ check-then-act gồm hai thao tác atomic nhưng không được gộp thành một giao dịch nguyên tử.

Test cần xác định loại rủi ro:

- Data race ở bộ nhớ chia sẻ.
- Lost update.
- Check-then-act.
- Double execution.
- Deadlock hoặc livelock.
- Starvation.
- Thứ tự event sai.
- Tính nhất quán giữa nhiều tài nguyên.

## 5. Ví dụ: lost update

Giả sử hai tác vụ cùng tăng bộ đếm:

~~~javascript
let count = 0;

async function increment() {
  const current = count;
  await yieldControl();
  count = current + 1;
}
~~~

Nếu A và B cùng đọc count bằng 0, cả hai tính 1 rồi cùng ghi 1. Kết quả cuối là 1 dù đã gọi increment hai lần. Đây là lost update.

### 5.1. Vì sao một lần chạy có thể không phát hiện?

Nếu A chạy hết trước khi B đọc:

~~~text
A: read 0
A: write 1
B: read 1
B: write 2
~~~

Kết quả là 2 và test PASS. Lịch này không chứng minh phép tăng an toàn; nó chỉ không tạo ra sự xen kẽ gây mất cập nhật.

### 5.2. Lịch làm lộ lỗi

~~~text
A: read 0
B: read 0
A: write 1
B: write 1
~~~

Kết quả là 1. Một test có barrier sau bước đọc có thể chủ động buộc cả hai tác vụ cùng đọc giá trị cũ trước khi cho phép ghi.

### 5.3. Oracle

Nếu hợp đồng quy định hai lần increment đồng thời phải được ghi nhận đầy đủ:

- Kết quả cuối phải bằng 2.
- Không có cập nhật nào bị mất.
- Nếu có audit hoặc event, số lượng phải theo hợp đồng.

Không chỉ kiểm tra hai Promise đều resolve. Hai thao tác có thể cùng trả thành công nhưng trạng thái cuối sai.

## 6. Ví dụ: check-then-act và giới hạn sức chứa

Giả sử khóa học còn một chỗ. Logic:

~~~javascript
async function enroll(learnerId) {
  const seats = await repository.getRemainingSeats();
  if (seats <= 0) throw new CourseFull();

  await repository.setRemainingSeats(seats - 1);
  await repository.createEnrollment(learnerId);
}
~~~

Hai request có thể cùng đọc 1. Cả hai cùng vượt qua điều kiện, cùng ghi 0 và cùng tạo ghi danh. Giá trị remainingSeats cuối có thể trông hợp lệ nhưng số ghi danh thực tế là 2.

### 6.1. Bất biến nghiệp vụ

Nếu sức chứa ban đầu là C và số ghi danh đang hoạt động là E:

\[
0 \le E \le C
\]

Nếu có reservation:

\[
activeEnrollments + activeReservations \le capacity
\]

Test cần kiểm tra bất biến trên trạng thái cuối và các trạng thái quan trọng trong quá trình xử lý nếu hợp đồng yêu cầu.

### 6.2. Lịch cần tạo

1. A và B cùng gửi yêu cầu.
2. Cả hai cùng đọc số chỗ bằng 1.
3. Cả hai cùng đánh giá còn chỗ.
4. Cho phép hai tác vụ tiếp tục cập nhật.
5. Chờ cả hai hoàn tất.
6. Đọc số ghi danh, reservation và số chỗ còn lại.

Kỳ vọng chỉ một yêu cầu được xác nhận. Yêu cầu còn lại bị từ chối hoặc retry theo hợp đồng. Test không nên yêu cầu A luôn thắng nếu hệ thống không có chính sách ưu tiên.

### 6.3. Cách sửa có thể kiểm tra

Một giải pháp có thể là cập nhật có điều kiện trong một transaction:

~~~sql
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE id = @course_id
  AND remaining_seats > 0;
~~~

Caller cần kiểm tra số hàng được cập nhật và tạo enrollment trong cùng transaction hoặc cơ chế bảo đảm nhất quán. Test với repository giả trong bộ nhớ không đủ chứng minh locking và transaction của database thật; cần integration test trên database phù hợp.

## 7. Oracle cho kiểm thử đồng thời

Trong kiểm thử đồng thời, việc kiểm tra kết quả cụ thể của một lần chạy đôi khi quá chặt hoặc quá lỏng. Hãy xác định oracle từ hợp đồng và bất biến.

### 7.1. Invariant

Invariant là điều kiện phải luôn đúng trong các trạng thái được quy định:

- Sức chứa không bị vượt.
- Số dư tài khoản không âm nếu nghiệp vụ không cho phép âm.
- Một idempotency key không tạo hai giao dịch thành công.
- Mỗi reservation chỉ được xác nhận hoặc giải phóng theo quy tắc.
- Trạng thái terminal không quay về trạng thái trước nếu hợp đồng cấm.
- Mỗi message được xử lý theo semantics giao nhận đã cam kết.

Invariant thường mạnh hơn việc kiểm tra một giá trị cụ thể từ một lịch.

### 7.2. Kết quả hợp lệ có thể không duy nhất

Nếu hai người học cùng tranh một chỗ, hệ thống có thể chấp nhận A hoặc B tùy lịch. Khi không có quy tắc ưu tiên, test nên kiểm tra:

- Chính xác một người được xác nhận.
- Người còn lại nhận kết quả từ chối hợp lệ.
- Không vượt sức chứa.
- Không tạo tác dụng phụ trùng.

Đừng hard-code người thắng nếu hợp đồng không quy định.

### 7.3. Kiểm tra cả kết quả và lịch sử

Trạng thái cuối có thể che giấu lỗi trung gian. Ví dụ, hệ thống tạo hai reservation rồi xóa một cái; trạng thái cuối có thể đúng nhưng đã phát hai event xác nhận.

Khi tác dụng phụ là một phần hợp đồng, kiểm tra thêm:

- Lịch sử trạng thái.
- Số lần event được phát.
- Giao dịch thanh toán.
- Audit log.
- Reservation được tạo và giải phóng.
- Các lần retry hoặc callback.

### 7.4. Oracle không nên phụ thuộc lịch tình cờ

Nếu test mong đợi A chạy trước B chỉ vì A thường được khởi chạy trước, test đang giả định một lịch mà scheduler không cam kết. Hãy dùng barrier để tạo thứ tự khi mục tiêu cần thứ tự cụ thể, hoặc viết oracle chấp nhận mọi kết quả hợp lệ khi thứ tự không được quy định.

## 8. History và linearizability

Với các thao tác đồng thời có thể được mô hình như thao tác nguyên tử, **linearizability** là một tiêu chí mạnh: mỗi thao tác có thể được xem như xảy ra tại một thời điểm tức thời nằm giữa lúc gọi và lúc trả về, và thứ tự các thao tác hoàn tất phải phù hợp với thứ tự thực tế đã xảy ra.

Một history ghi lại:

- Thời điểm hoặc thứ tự gọi thao tác.
- Đầu vào của thao tác.
- Thời điểm hoặc thứ tự trả kết quả.
- Kết quả hoặc lỗi.
- Quan hệ chồng lấn giữa các thao tác.

### 8.1. Ví dụ

~~~text
Client A: invoke reserveSeat()
Client B: invoke reserveSeat()
Client A: return CONFIRMED
Client B: return FULL
~~~

Với một chỗ còn lại, history này có thể phù hợp với một mô hình tuần tự: A được xử lý trước, B sau.

Nếu cả A và B đều trả CONFIRMED, history không thể được giải thích bằng mô hình có sức chứa một chỗ nếu hai thao tác đều tạo reservation hoạt động.

### 8.2. Khi nào dùng linearizability?

Phù hợp với:

- Counter hoặc register chia sẻ.
- Reservation và giới hạn sức chứa.
- Khóa duy nhất.
- Idempotency key.
- API cập nhật trạng thái cần hành vi nguyên tử.

Không phải mọi hệ thống đều cần linearizability. Một số hệ thống chấp nhận eventual consistency, cập nhật trễ hoặc kết quả tạm thời. Khi đó, dùng tiêu chí phù hợp với hợp đồng thay vì áp đặt linearizability.

### 8.3. Kiểm tra history

Một checker có thể thử xem history quan sát được có tương đương với ít nhất một thứ tự tuần tự hợp lệ hay không, đồng thời giữ các ràng buộc real-time. Với nhiều thao tác, số cách sắp xếp tăng nhanh nên cần giới hạn phạm vi, dùng mô hình tham chiếu và tối ưu tìm kiếm.

Không nên chỉ sắp xếp các kết quả theo thời gian trả về rồi kết luận. Cần xem cả khoảng thời gian gọi/trả và quy tắc tuần tự hợp lệ.

## 9. Tạo lịch có kiểm soát bằng synchronization primitive

Muốn kiểm tra một race condition cụ thể, cần tạo điểm xen kẽ có chủ đích. Barrier, latch, semaphore và hook test có thể làm điều này.

### 9.1. Barrier

Barrier giữ nhiều tác vụ tại một điểm cho tới khi tất cả đã tới. Sau đó chúng cùng được phép tiếp tục.

Ví dụ:

~~~text
barrier = Barrier(parties = 2)

task A:
    valueA = readSharedValue()
    barrier.wait(timeout)
    writeSharedValue(valueA + 1)

task B:
    valueB = readSharedValue()
    barrier.wait(timeout)
    writeSharedValue(valueB + 1)
~~~

Nếu cả hai cùng đọc trước barrier, lịch lost update được tạo có chủ đích. Test có thể kiểm tra giá trị cuối bằng 2.

### 9.2. Latch

Latch cho phép test chờ một hoặc nhiều tác vụ báo đã tới một điểm:

1. Tạo latch với số lần đếm phù hợp.
2. Mỗi tác vụ giảm latch khi tới điểm kiểm soát.
3. Test chờ latch với deadline.
4. Khi tất cả đã sẵn sàng, test phát tín hiệu cho phép tiếp tục.

Không chờ vô hạn. Nếu một tác vụ không tới điểm kiểm soát, test phải timeout và báo tác vụ nào chưa sẵn sàng.

### 9.3. Semaphore

Semaphore có thể giới hạn số tác vụ được vào một vùng cùng lúc. Test có thể xác minh giới hạn concurrency hoặc tạo tranh chấp khi số permit nhỏ hơn số tác vụ.

### 9.4. Hook kiểm thử

Có thể thêm hook hoặc test seam tại các điểm quan trọng:

- Sau khi đọc trạng thái.
- Trước khi ghi.
- Sau khi ghi nhưng trước khi phát event.
- Trước khi commit transaction.
- Sau khi nhận message nhưng trước khi acknowledge.

Hook nên chỉ tồn tại trong cấu hình test hoặc được inject qua abstraction. Không để test hook vô tình thay đổi timing hoặc semantics production.

### 9.5. Cleanup khi test thất bại

Nếu một tác vụ dừng ở barrier và test timeout, các tác vụ còn lại có thể bị treo. Cần:

- Dùng timeout cho barrier/latch.
- Có cơ chế hủy hoặc giải phóng tác vụ đang chờ.
- Chờ tất cả tác vụ kết thúc trước teardown.
- Dọn dữ liệu và tài nguyên dùng chung.
- Báo rõ tác vụ nào không tới được điểm đồng bộ.

## 10. Kiểm thử có kiểm soát, stress test và khám phá lịch

Ba cách tiếp cận này bổ sung cho nhau nhưng không thay thế nhau.

| Cách tiếp cận | Cách hoạt động | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Lịch có kiểm soát | Ép các tác vụ tới điểm cụ thể rồi điều phối tiếp | Tái lập một interleaving mục tiêu | Chỉ bao phủ lịch đã thiết kế |
| Stress/repetition | Chạy nhiều tác vụ và lặp nhiều lần dưới tải | Tăng cơ hội gặp race hiếm | Không bảo đảm gặp lịch nguy hiểm |
| Systematic schedule exploration | Công cụ khám phá nhiều thứ tự thực thi trong mô hình hoặc runtime hỗ trợ | Có thể bao phủ lịch có hệ thống trong phạm vi | Không gian lịch lớn; phụ thuộc mô hình và công cụ |

### 10.1. Stress test

Stress test có thể:

- Tăng số worker.
- Tăng số request đồng thời.
- Lặp nhiều vòng.
- Tạo tải đọc/ghi cạnh tranh.
- Thay đổi thời điểm khởi chạy.
- Thử trên nhiều số lõi hoặc cấu hình.

Nếu một test chạy 10.000 lần và không thất bại, kết luận phù hợp là “không quan sát thấy lỗi trong 10.000 lần chạy với cấu hình này”. Không kết luận “không có race condition”.

### 10.2. Systematic schedule exploration

Một số framework cho phép điều khiển scheduler hoặc khám phá các điểm yield có thể xảy ra. Cách này có thể tìm lỗi nhanh hơn stress ngẫu nhiên vì tập trung vào lịch khác nhau.

Phạm vi vẫn phụ thuộc:

- Các điểm chuyển lịch mà công cụ quan sát được.
- Mô hình hóa thư viện và I/O.
- Số tác vụ và độ sâu khám phá.
- Giới hạn trạng thái.
- Cơ chế giảm lịch tương đương.

Kết quả phải ghi rõ mô hình và giới hạn khám phá.

### 10.3. Lặp lại với seed

Nếu công cụ hỗ trợ seed cho scheduler hoặc generator, hãy lưu seed của lần thất bại để tái tạo. Nhưng seed chỉ giúp tái lập nếu các yếu tố liên quan khác cũng được kiểm soát: phiên bản runtime, số worker, cấu hình, dữ liệu và thứ tự test.

Không phải mọi scheduler đều có thể tái lập lịch chỉ bằng seed. Khi không có khả năng đó, lưu trace sự kiện hoặc instrumentation cần thiết.

## 11. Coverage cho đồng thời không chỉ là line coverage

Line và branch coverage cho biết mã đã chạy, nhưng không mô tả đầy đủ các quan hệ xen kẽ.

Một test có thể đi qua cả nhánh true và false nhưng luôn thực hiện tuần tự, không kiểm tra tranh chấp giữa hai thao tác.

### 11.1. Các chiều bao phủ nên xem xét

- Từng tác vụ được chạy.
- Điểm chia sẻ dữ liệu được truy cập đồng thời.
- Điểm đồng bộ hóa được kiểm tra.
- Thứ tự trước/sau giữa các thao tác được tạo.
- Các interleaving tại ranh giới đọc-ghi.
- Tranh chấp lock hoặc tài nguyên.
- Retry, timeout và cancellation trong lúc cạnh tranh.
- Thứ tự event và message.
- Lịch sử thao tác và invariant cuối cùng.

### 11.2. Đánh dấu điểm xen kẽ quan trọng

Trong code hoặc thiết kế test, xác định các đoạn:

- Read-modify-write.
- Check-then-act.
- Nhiều cập nhật cùng một aggregate.
- Commit transaction và phát event.
- Nhận message và acknowledge.
- Acquire/release resource.
- Đọc cache và cập nhật cache.

Tạo test để ép xen kẽ tại những điểm có thể làm thay đổi kết quả.

### 11.3. Không đếm lịch một cách máy móc

Số lịch được thử không nói lên chất lượng nếu tất cả đều tương đương hoặc bỏ qua vùng rủi ro. Một lịch được thiết kế để ép hai tác vụ cùng đọc dữ liệu trước khi ghi có thể giá trị hơn hàng nghìn lịch ngẫu nhiên không chạm tới điểm tranh chấp.

Hãy báo cáo các loại tương tác và bất biến đã kiểm tra, không chỉ số lần chạy.

## 12. Kiểm tra deadlock, livelock và starvation

Một lần chạy thành công không chứng minh hệ thống không thể deadlock hoặc starvation. Các lỗi này phụ thuộc thứ tự khóa, tải và lịch.

### 12.1. Deadlock

Deadlock xảy ra khi các tác vụ chờ nhau theo một chu trình và không thể tiếp tục.

Ví dụ:

~~~text
Thread A giữ Lock 1, chờ Lock 2
Thread B giữ Lock 2, chờ Lock 1
~~~

Test có thể tạo lịch:

1. A lấy Lock 1.
2. B lấy Lock 2.
3. A yêu cầu Lock 2.
4. B yêu cầu Lock 1.
5. Chờ có giới hạn và thu thập thread dump hoặc lock state.

### 12.2. Livelock

Các tác vụ vẫn hoạt động và liên tục nhường nhau nhưng không đạt tiến triển. Test cần kiểm tra tiến triển (progress), không chỉ kiểm tra thread còn sống.

### 12.3. Starvation

Một tác vụ bị trì hoãn liên tục vì các tác vụ khác luôn được ưu tiên. Một lần chạy ngắn có thể không phát hiện. Cần tải kéo dài, theo dõi thời gian chờ và xác định tiêu chí công bằng nếu hợp đồng có cam kết.

### 12.4. Timeout là bằng chứng, không phải chẩn đoán đầy đủ

Khi test timeout, cần thu thập:

- Thread/task đang chạy hoặc chờ.
- Lock và resource đang giữ.
- Stack trace hoặc task trace.
- Thời gian chờ.
- Số lần retry.
- Trạng thái của dependency.

Không kết luận deadlock chỉ từ timeout nếu chưa loại trừ tải cao, dependency chậm hoặc test bị block ở một điểm khác.

## 13. Thứ tự message và xử lý lặp

Hệ thống message thường có thể giao lại, giao trễ hoặc xử lý đồng thời. Một lần chạy xử lý đúng thứ tự không chứng minh mọi thứ tự giao nhận đều an toàn.

### 13.1. Message đến sai thứ tự

Ví dụ:

- OrderCreated
- OrderPaid
- OrderCancelled

Nếu OrderCancelled đến trước OrderPaid, consumer cần tuân theo quy tắc nghiệp vụ: bỏ qua, lưu trạng thái chờ, áp dụng version check hoặc từ chối event cũ. Test cần tạo các thứ tự hợp lệ theo broker và hợp đồng.

### 13.2. Message lặp

Nếu cùng message được giao hai lần:

- Không tạo hai đơn hàng.
- Không thu tiền hai lần.
- Không phát hai event xác nhận nếu hợp đồng yêu cầu idempotent.
- Offset hoặc acknowledgement được cập nhật đúng.

### 13.3. Race giữa xử lý và acknowledge

Nếu consumer acknowledge trước khi commit dữ liệu, crash có thể làm mất message dù xử lý chưa hoàn tất. Nếu commit xong nhưng chưa acknowledge, message có thể được giao lại. Test cần kiểm tra semantics at-least-once, at-most-once hoặc exactly-once ở phạm vi mà hệ thống thực sự cam kết.

Không dùng thuật ngữ exactly-once chung chung nếu chỉ có idempotent consumer hoặc transaction trong một ranh giới. Ghi rõ phạm vi bảo đảm.

## 14. Phân tích một lần chạy thất bại

Khi lỗi chỉ xuất hiện trong một số lần chạy, cần giữ lại bằng chứng của chính lần thất bại.

### 14.1. Thông tin cần lưu

- Phiên bản mã và dependency.
- Dữ liệu đầu vào và trạng thái ban đầu.
- Số tác vụ và cấu hình concurrency.
- Seed nếu có.
- Trace các bước và thời điểm tương đối.
- Các barrier, hook hoặc scheduler point đã kích hoạt.
- Kết quả từng tác vụ.
- Trạng thái dữ liệu cuối và audit/event log.
- Môi trường, số lõi và tải.
- Stack trace hoặc thread dump nếu có timeout.

Không chỉ lưu ảnh chụp cuối hoặc thông báo “flaky”. Cần biết thứ tự thao tác đã tạo ra lỗi.

### 14.2. Rút gọn lịch

Khi đã có trace dài, hãy cố rút gọn:

1. Giữ các tác vụ liên quan trực tiếp đến lỗi.
2. Loại bỏ các bước không ảnh hưởng đến trạng thái.
3. Giữ nguyên thứ tự tương đối cần thiết.
4. Giảm dữ liệu và số lượng vòng lặp.
5. Kiểm tra lỗi còn tái hiện.
6. Chuyển lịch tối thiểu thành test có kiểm soát nếu có thể.

Lịch tối thiểu giúp hiểu nguyên nhân và tạo regression test ổn định hơn.

### 14.3. Không bỏ qua lỗi chỉ vì chạy lại PASS

Nếu lần đầu thất bại nhưng lần sau PASS, lỗi có thể phụ thuộc lịch hiếm. Hãy giữ trace, tìm điểm xen kẽ và tạo test có kiểm soát. Nếu chưa tái hiện, ghi rõ là chưa tái hiện được thay vì đánh dấu false alarm.

## 15. Ví dụ xuyên suốt: hai người học tranh một chỗ

Giả sử khóa học có sức chứa 30 và đang có 29 ghi danh hoạt động. Hai người học A và B gửi request gần như đồng thời.

### 15.1. Hợp đồng

- Số ghi danh hoạt động không vượt 30.
- Mỗi người học chỉ có một ghi danh hoạt động cho khóa học.
- Mỗi request được xác nhận hoặc từ chối theo kết quả reservation.
- Không phát event xác nhận cho request bị từ chối.
- Không tạo thanh toán trùng nếu khóa học có phí.

### 15.2. Một lịch tuần tự có thể PASS

~~~text
A: reserve -> success
A: save enrollment
A: publish confirmed
B: reserve -> full
B: return rejected
~~~

Kết quả đúng nhưng chỉ phản ánh lịch này.

### 15.3. Lịch cạnh tranh cần thử

~~~text
A: read active count = 29
B: read active count = 29
A: evaluate capacity
B: evaluate capacity
A: create reservation
B: create reservation
A: save enrollment
B: save enrollment
~~~

Nếu reservation không nguyên tử, hệ thống có thể tạo 31 ghi danh.

### 15.4. Test có kiểm soát

1. Thiết lập 29 ghi danh.
2. Dùng hai tác vụ A và B.
3. Đặt barrier ngay sau khi cả hai đọc số ghi danh hoặc số chỗ.
4. Chỉ giải phóng barrier khi cả hai đã tới.
5. Chờ hai request hoàn tất với deadline.
6. Đọc trạng thái enrollment và reservation từ nguồn dữ liệu thật của test.
7. Kiểm tra invariant và event.

### 15.5. Kỳ vọng

- Có đúng một ghi danh mới được xác nhận.
- Tổng ghi danh hoạt động không vượt 30.
- Request còn lại nhận kết quả từ chối hoặc retry theo hợp đồng.
- Chỉ phát một event xác nhận.
- Không tạo reservation hoặc khoản thanh toán rò rỉ.

Test không cần quy định A hay B phải thắng. Nếu sản phẩm có chính sách ưu tiên rõ, bổ sung assertion cho chính sách đó.

## 16. Lập kế hoạch kiểm thử theo rủi ro

Không thể thử mọi lịch. Hãy chọn các lịch dựa trên khả năng gây hậu quả và cấu trúc code.

| Rủi ro | Điểm xen kẽ cần tạo | Oracle |
|---|---|---|
| Lost update | Hai tác vụ cùng đọc trước khi ghi | Không mất cập nhật |
| Vượt giới hạn | Hai request cùng kiểm tra tài nguyên cuối | Invariant capacity |
| Double charge | Retry sau timeout khi provider đã xử lý | Một giao dịch theo idempotency key |
| Event sai thứ tự | Consumer nhận event chuyển trạng thái lệch thứ tự | State machine và version guard |
| Double processing | Hai worker nhận cùng message | Tác dụng phụ không trùng theo hợp đồng |
| Deadlock | Hai thread lấy lock theo thứ tự đối nghịch | Tiến triển trong deadline và không giữ lock chu trình |
| Starvation | Một tác vụ cạnh tranh liên tục với tác vụ khác | Giới hạn thời gian chờ nếu được cam kết |
| Read stale | Đọc trong khi ghi hoặc projection đang cập nhật | Consistency contract |

Ưu tiên test có thể tạo lịch nguy hiểm một cách tái lập. Sau đó dùng stress và khám phá lịch để tìm những trường hợp chưa được mô hình hóa.

## 17. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Một lần PASS được xem là chứng minh an toàn | Bỏ qua các lịch khác | Ghi phạm vi lịch đã quan sát và mở rộng chiến lược |
| Chỉ tăng số lần chạy | Có thể lặp cùng loại lịch vô ích | Tạo điểm xen kẽ có chủ đích và đa dạng hóa môi trường |
| Dùng sleep để điều phối thread | Không tạo quan hệ đồng bộ hóa | Dùng barrier, latch, lock hoặc hook |
| Hard-code thread nào phải thắng | Test phụ thuộc scheduler | Kiểm tra invariant hoặc hợp đồng ưu tiên thực |
| Chỉ kiểm tra Promise resolve | Bỏ qua trạng thái cuối sai | Kiểm tra dữ liệu, event và tác dụng phụ |
| Chỉ dùng fake repository để chứng minh transaction | Bỏ sót locking và isolation thật | Bổ sung integration test với database |
| Chạy stress nhưng không lưu seed/trace | Không tái hiện được lỗi | Lưu cấu hình, lịch và trace |
| Timeout bị coi là deadlock ngay | Chẩn đoán sai nguyên nhân | Thu thập thread/task/lock state |
| Bỏ qua lỗi vì rerun PASS | Lỗi hiếm vẫn tồn tại | Điều tra lần thất bại và rút gọn lịch |
| Báo số lịch như thước đo duy nhất | Không phản ánh chất lượng lịch | Báo các loại tương tác, invariant và giới hạn |
| Áp đặt linearizability cho hệ thống eventual consistency | Test từ chối hành vi được phép | Dùng consistency model đúng hợp đồng |

## 18. Checklist giới hạn suy luận và thiết kế test đồng thời

- [ ] Đã phân biệt đầu vào, trạng thái ban đầu, lịch và môi trường.
- [ ] Kết luận PASS chỉ giới hạn ở lịch và cấu hình đã quan sát.
- [ ] Các điểm đọc-ghi, check-then-act và tác dụng phụ được xác định.
- [ ] Invariant nghiệp vụ được viết rõ và có nguồn.
- [ ] Test không giả định thứ tự mà scheduler không cam kết.
- [ ] Các lịch cạnh tranh quan trọng được tạo bằng synchronization primitive.
- [ ] Không dùng sleep để thay thế happens-before.
- [ ] Có test cho lost update, double processing hoặc tranh chấp phù hợp với rủi ro.
- [ ] Kết quả và tác dụng phụ được kiểm tra, không chỉ trạng thái Promise.
- [ ] Integration test dùng dependency thật khi cần xác minh transaction hoặc locking.
- [ ] Stress test có giới hạn, cấu hình và cách lưu trace.
- [ ] Systematic schedule exploration được ghi rõ phạm vi nếu sử dụng.
- [ ] Timeout được chẩn đoán bằng trạng thái task, lock và trace.
- [ ] Lần chạy thất bại được lưu kể cả khi rerun PASS.
- [ ] Có thể rút gọn lịch để tạo regression test.
- [ ] Báo cáo nêu rõ các lịch, trạng thái và rủi ro chưa được bao phủ.

## Kết luận

Một lần chạy đồng thời chỉ chứng minh rằng một lịch cụ thể đã đáp ứng các assertion trong môi trường cụ thể. Nó không chứng minh mọi lịch xen kẽ đều an toàn. Hãy xác định các điểm tranh chấp, viết oracle từ invariant và hợp đồng, dùng barrier hoặc cơ chế đồng bộ để tạo lịch có chủ đích, rồi bổ sung stress test và khám phá lịch trong phạm vi có kiểm soát. Khi có lỗi, lưu trace và trạng thái để rút gọn lịch và tái hiện. Báo cáo cần nêu rõ điều đã kiểm tra và giới hạn còn lại, tránh suy rộng từ một lần PASS thành bảo đảm tuyệt đối về tính đúng đắn đồng thời.
