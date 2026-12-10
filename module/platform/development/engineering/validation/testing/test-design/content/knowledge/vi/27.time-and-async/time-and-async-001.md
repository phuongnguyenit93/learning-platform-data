# Mô hình hóa sự kiện có thể xảy ra trước, đúng hoặc sau thời hạn

## Mục tiêu

Nhiều quy tắc nghiệp vụ phụ thuộc vào thời điểm một sự kiện xảy ra so với một mốc thời hạn. Một yêu cầu thanh toán có thể đến trước hạn, đúng tại hạn hoặc sau hạn; một mã giảm giá có thể được dùng ở giây cuối cùng; một yêu cầu hủy có thể cạnh tranh với tiến trình xác nhận; một worker có thể xử lý message sau khi deadline đã hết. Nếu chỉ kiểm tra một thời điểm thông thường, test dễ bỏ sót lỗi ở ranh giới và lỗi do lịch chạy bất đồng bộ.

Thiết kế test cần xác định chính xác thời gian nào đang được so sánh, sự kiện nào là căn cứ, ranh giới có bao gồm hay không, và thứ tự quan sát được khi nhiều hành động xảy ra gần như đồng thời. Một timestamp được tạo ở client, một timestamp được server nhận, thời điểm ghi database và thời điểm worker xử lý có thể khác nhau. Chúng không thể thay thế cho nhau nếu contract chưa quy định.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này hướng dẫn mô hình hóa sự kiện trước, đúng tại và sau deadline; phân biệt thời gian lịch với thời gian đo khoảng; thiết kế clock seam; xử lý timezone, độ chính xác và clock skew; kiểm thử timeout, retry, cancellation, queue và race condition; cùng cách tạo test bất đồng bộ có thể tái lập và truy vết rõ ràng.

## 1. Vì sao ranh giới thời gian dễ gây lỗi?

Một điều kiện thời gian thường chỉ khác nhau ở một toán tử:

~~~text
eventTime < deadline
eventTime <= deadline
~~~

Hai biểu thức này xử lý khác nhau khi eventTime bằng deadline. Nếu yêu cầu không nói rõ sự kiện tại đúng hạn được chấp nhận hay bị từ chối, test không thể tự chọn expected result một cách đáng tin cậy.

Các lỗi thời gian thường xuất hiện ở:

- Mốc bắt đầu hoặc kết thúc một khoảng hiệu lực.
- Hạn thanh toán, hạn đăng ký, hạn nộp hoặc thời điểm hết hạn.
- Timeout của request, lock, lease hoặc job.
- Thời gian chờ retry và backoff.
- Sự kiện được tạo ở một hệ thống nhưng xử lý ở hệ thống khác.
- Nhiều worker xử lý cùng một tài nguyên.
- Thay đổi ngày, tháng, năm hoặc timezone.
- Sai khác độ chính xác giữa milliseconds, microseconds và seconds.
- Đồng hồ hệ thống bị điều chỉnh hoặc lệch giữa các máy.

### 1.1. Ba lớp câu hỏi cần trả lời

Khi thiết kế test, làm rõ ba lớp:

1. **Mốc thời gian:** deadline được lưu ở đâu, theo timezone nào, với độ chính xác nào?
2. **Quy tắc so sánh:** trước hạn, đúng hạn và sau hạn được xử lý thế nào?
3. **Thứ tự xử lý:** khi event, timeout và cancellation cạnh tranh, hành động nào thắng và trạng thái cuối là gì?

Nếu chỉ có câu trả lời cho lớp thứ hai mà không rõ mốc thời gian hoặc thứ tự xử lý, test vẫn có thể không xác định.

## 2. Mô hình hóa deadline và thời điểm sự kiện

Đặt:

- T là deadline theo contract.
- E là thời điểm sự kiện được chọn làm căn cứ.
- Δ là độ lệch rất nhỏ tương ứng với độ chính xác được hỗ trợ.

Ba trường hợp cơ bản:

~~~text
Before: E = T - Δ
At:     E = T
After:  E = T + Δ
~~~

Δ không nên được chọn tùy tiện. Nếu timestamp chỉ có độ chính xác đến giây, dùng một giây hoặc một đơn vị nhỏ nhất được biểu diễn. Nếu hệ thống hỗ trợ milliseconds, có thể dùng một millisecond. Khi dữ liệu bị làm tròn hoặc truncate ở tầng trung gian, cần tính đến độ chính xác thực tế sau chuyển đổi.

### 2.1. Xác định sự kiện nào quyết định

Một quy trình có thể có nhiều timestamp:

- Client tạo yêu cầu.
- Server nhận yêu cầu.
- Server xác thực và chấp nhận yêu cầu.
- Database commit thay đổi.
- Message broker nhận message.
- Worker bắt đầu xử lý.
- Worker hoàn tất xử lý.

Ví dụ, một hồ sơ được nộp trước hạn nhưng được worker xử lý sau hạn. Nếu quy tắc dựa trên thời điểm server nhận hồ sơ, hồ sơ vẫn đúng hạn. Nếu quy tắc dựa trên thời điểm xử lý, kết quả có thể khác. Cần dùng đúng timestamp theo yêu cầu.

### 2.2. Phân biệt thời điểm xảy ra và thời điểm ghi nhận

Event time mô tả lúc sự kiện được cho là xảy ra. Processing time mô tả lúc hệ thống xử lý sự kiện. Ingestion time mô tả lúc hệ thống nhận hoặc đưa sự kiện vào pipeline.

| Thời điểm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Event time | Sự kiện xảy ra khi nào? | Người dùng nhấn gửi |
| Ingestion time | Hệ thống nhận dữ liệu khi nào? | API gateway nhận request |
| Processing time | Thành phần xử lý khi nào? | Worker bắt đầu xử lý message |
| Commit time | Thay đổi có hiệu lực trong storage khi nào? | Transaction commit |

Không dùng timestamp client làm bằng chứng duy nhất cho deadline nếu client có thể chỉnh đồng hồ hoặc gửi dữ liệu trễ. Nếu contract chọn server receipt time, server phải tạo và lưu mốc đó nhất quán.

### 2.3. Ghi rõ đơn vị và độ chính xác

Một timestamp có thể được biểu diễn theo:

- Epoch seconds.
- Epoch milliseconds.
- Timestamp có fractional seconds.
- Local date-time không có offset.
- Timestamp kèm UTC offset.
- Timestamp kèm tên timezone.

Test cần xác định cách chuyển đổi giữa các biểu diễn. So sánh một timestamp millisecond với một timestamp đã truncate xuống giây có thể làm sai kết quả đúng ở ranh giới.

### 2.4. Quy tắc bao gồm biên

Hai kiểu khoảng thời gian thường gặp:

- Khoảng đóng ở đầu, mở ở cuối: [start, end).
- Khoảng đóng ở cả hai đầu: [start, end].

Ví dụ, một ưu đãi có hiệu lực từ 09:00 đến 17:00 có thể được mô hình hóa là start <= now và now < end. Khi đó, tại 17:00 chính xác ưu đãi đã hết hiệu lực. Nếu yêu cầu nói hết hạn sau 17:00, điều kiện có thể khác.

Đừng suy ra cách bao gồm biên từ cách diễn đạt tự nhiên như “đến 17 giờ”. Chuyển câu chữ thành quy tắc có thể kiểm tra và xác nhận với chủ sở hữu yêu cầu.

## 3. Bảng quyết định cho sự kiện trước, đúng và sau hạn

Bảng quyết định giúp nhìn rõ expected result tại mỗi vùng.

Ví dụ: hồ sơ chỉ được chấp nhận nếu server nhận trước hoặc đúng deadline.

| Trường hợp | E < T | E = T | E > T | Kết quả |
|---|---:|---:|---:|---|
| Sự kiện trước hạn | Có | Không | Không | Chấp nhận |
| Sự kiện đúng hạn | Không | Có | Không | Chấp nhận |
| Sự kiện sau hạn | Không | Không | Có | Từ chối |

Điều kiện tương ứng:

~~~text
accepted = eventTime <= deadline
~~~

Nếu hợp đồng chỉ chấp nhận trước hạn:

~~~text
accepted = eventTime < deadline
~~~

### 3.1. Test case tối thiểu

| ID | Event time | Deadline | Expected |
|---|---|---|---|
| TIME-01 | T - Δ | T | Chấp nhận |
| TIME-02 | T | T | Chấp nhận |
| TIME-03 | T + Δ | T | Từ chối |

Ba test này là bộ tối thiểu để phân biệt điều kiện nghiêm ngặt và điều kiện bao gồm biên. Nếu có timezone hoặc độ chính xác khác nhau, bổ sung test cho từng cách biểu diễn.

### 3.2. Thêm trạng thái nghiệp vụ

Deadline không phải lúc nào cũng là điều kiện duy nhất. Một yêu cầu có thể đã bị hủy, đã được xử lý hoặc đã bị khóa. Ví dụ:

| Trạng thái hiện tại | Event trước hạn | Event đúng hạn | Event sau hạn |
|---|---|---|---|
| Pending | Có thể chấp nhận | Theo policy | Từ chối |
| Approved | Không xử lý lặp | Không xử lý lặp | Không xử lý lặp |
| Cancelled | Từ chối hoặc ghi nhận late event | Theo policy | Từ chối |
| Expired | Từ chối | Từ chối nếu expiration đã commit | Từ chối |

Bảng này chỉ là khung. Cần quy định ưu tiên giữa trạng thái đã commit và timestamp sự kiện. Một event có event time trước hạn nhưng đến sau khi hồ sơ đã chuyển sang Expired cần một rule riêng.

### 3.3. Kiểm tra cả kết quả và side effect

Với event sau hạn, không chỉ assert response là “expired”. Cần xác minh:

- Không thay đổi trạng thái được bảo vệ.
- Không phát event thành công.
- Không tạo giao dịch hoặc khoản ghi nhận.
- Có lưu lý do từ chối nếu audit là yêu cầu.
- Retry cùng event không tạo side effect khác.

## 4. Boundary value analysis cho thời gian

Giá trị biên cần bám theo độ chính xác và cách lưu của hệ thống.

### 4.1. Chọn Δ theo precision

| Precision thực tế | Ví dụ Δ |
|---|---|
| Giây | 1 giây |
| Millisecond | 1 millisecond |
| Microsecond | 1 microsecond |
| Ngày lịch | 1 ngày lịch, không mặc định bằng 24 giờ |

Đối với ngày lịch, khoảng cách giữa hai ngày không luôn tương đương một số giờ cố định ở mọi timezone do quy tắc đổi giờ. Nếu yêu cầu nói “ngày tiếp theo theo lịch địa phương”, hãy tạo test bằng LocalDate/zone phù hợp thay vì cộng cứng 24 giờ.

### 4.2. Kiểm tra ngay trước, đúng tại và ngay sau

Với deadline 12:00:00.000 và precision millisecond:

- 11:59:59.999.
- 12:00:00.000.
- 12:00:00.001.

Nếu tầng lưu trữ chỉ giữ giây, cả ba giá trị có thể bị làm tròn hoặc truncate thành cùng một giá trị. Test cần kiểm tra sau khi đi qua đúng đường dữ liệu production, không chỉ gọi hàm so sánh bằng timestamp trong bộ nhớ.

### 4.3. Kiểm tra các biên phụ

- Deadline bằng thời điểm hiện tại.
- Deadline đã ở quá khứ trước khi request bắt đầu.
- Deadline ở tương lai rất xa.
- Giá trị min/max được hỗ trợ.
- Timestamp thiếu offset khi contract yêu cầu offset.
- Timestamp không parse được.
- Giá trị null hoặc field bị thiếu.
- Timestamp có fractional precision vượt giới hạn.
- Thời gian trùng với đầu/cuối ngày địa phương.

### 4.4. Kiểm tra làm tròn và truncate

Giả sử deadline được lưu ở giây nhưng client gửi milliseconds. Nếu hệ thống truncate, một event ở 12:00:00.900 có thể trở thành 12:00:00. Nếu hệ thống round, kết quả có thể thành 12:00:01. Hai hành vi có thể dẫn tới quyết định khác nhau.

Test cần xác định:

- Nơi nào thực hiện normalization.
- Dùng rounding hay truncation.
- So sánh trước hay sau normalization.
- Cả hai timestamp có được chuẩn hóa theo cùng quy tắc không.
- Quy tắc đó có được áp dụng ở mọi service không.

## 5. Clock: đồng hồ lịch và đồng hồ đo khoảng

Không phải mọi phép đo thời gian đều nên dùng cùng loại clock.

### 5.1. Wall clock

Wall clock biểu diễn thời gian lịch, thường được đọc dưới dạng UTC instant hoặc local time. Nó phù hợp với deadline theo ngày giờ, timestamp tạo bản ghi, thời điểm hết hạn được công bố và lịch chạy.

Wall clock có thể bị điều chỉnh bởi đồng bộ thời gian, quản trị hệ thống hoặc thay đổi cấu hình. Vì vậy, chênh lệch giữa hai lần đọc wall clock không phải lúc nào cũng là phép đo duration đáng tin.

### 5.2. Monotonic clock

Monotonic clock chỉ dùng để đo khoảng thời gian và được kỳ vọng không chạy lùi trong tiến trình. Nó phù hợp cho timeout, elapsed time, retry delay và giới hạn thời gian chạy.

Không dùng timestamp monotonic để lưu deadline nghiệp vụ lâu dài hoặc hiển thị cho người dùng. Giá trị monotonic thường chỉ có ý nghĩa trong một hệ thống hoặc tiến trình cụ thể.

### 5.3. Chọn đúng clock

| Nhu cầu | Clock phù hợp | Lý do |
|---|---|---|
| Hạn nộp hồ sơ theo ngày giờ | Wall clock / instant | So sánh với thời điểm lịch |
| Timeout request 2 giây | Monotonic clock | Đo duration ổn định |
| Thời điểm tạo audit record | Wall clock UTC | Cần mốc thời gian có thể lưu và trao đổi |
| Chờ retry 500 ms | Monotonic scheduler hoặc duration source | Tránh bị ảnh hưởng bởi chỉnh đồng hồ lịch |
| Hiển thị lịch hẹn địa phương | Zoned date-time | Cần timezone và quy tắc lịch |
| Đo thời gian xử lý | Monotonic clock | Đo elapsed duration |

### 5.4. Không trộn hai miền clock

Không so sánh trực tiếp một deadline dạng UTC instant với một giá trị monotonic. Cũng không cộng duration vào monotonic rồi lưu thành timestamp lịch nếu chưa chuyển qua clock phù hợp.

Một thiết kế có thể dùng wall clock để xác định deadline nghiệp vụ, sau đó tính khoảng còn lại và dùng monotonic clock để điều khiển timeout trong một lần xử lý. Cần xác định cách xử lý nếu wall clock thay đổi trong lúc chờ.

## 6. Kiểm soát clock trong test

Nếu code đọc trực tiếp thời gian hệ thống, test có thể chạy khác nhau tùy thời điểm. Clock injection giúp test xác định mốc thời gian.

### 6.1. Inject clock

Thay vì gọi thời gian hiện tại ở nhiều nơi, cung cấp một interface:

~~~text
interface Clock:
    instant()
~~~

Production dùng system clock. Test dùng fixed hoặc adjustable clock.

~~~text
clock = FixedClock("2026-12-10T12:00:00Z")
service = SubmissionService(repository, clock)
~~~

Test có thể điều khiển thời điểm và tái lập đúng một case.

### 6.2. Fixed clock

Fixed clock luôn trả về cùng một instant. Nó phù hợp cho test logic thuần về deadline, expiration và timestamp tạo bản ghi.

Ví dụ:

~~~text
clock = FixedClock(T)
result = service.submit(requestWithDeadline(T))
assert result == Accepted
~~~

### 6.3. Adjustable hoặc mutable clock

Adjustable clock cho phép test tiến hoặc lùi thời gian theo kịch bản. Nó hữu ích cho expiry, retry và trạng thái thay đổi theo thời gian.

~~~text
clock.set(T - delta)
assert service.checkStatus() == Active

clock.set(T)
assert service.checkStatus() == Active

clock.set(T + delta)
assert service.checkStatus() == Expired
~~~

Chỉ dùng lùi thời gian khi test cần mô phỏng wall clock correction hoặc clock skew. Với logic duration, ưu tiên monotonic fake clock không chạy lùi.

### 6.4. Fake scheduler

Fake scheduler cho phép đăng ký callback tại một duration và kích hoạt chúng có chủ đích. Test có thể tiến thời gian mà không phải chờ thực tế.

Scheduler cần xác định:

- Callback chạy tại đúng deadline hay sau deadline?
- Nếu nhiều callback cùng thời điểm, thứ tự được bảo đảm hay không?
- Cancel trước khi callback chạy có ngăn callback không?
- Callback đăng ký trong lúc callback khác đang chạy được xử lý thế nào?
- Exception trong callback có ảnh hưởng callback khác không?

### 6.5. Một nguồn thời gian cho mỗi test

Tránh một phần code dùng fixed clock còn phần khác gọi system clock trực tiếp. Điều này tạo test khó hiểu vì các thành phần quan sát thời gian khác nhau. Truyền cùng clock hoặc scheduler qua các component liên quan.

## 7. Mô hình hóa sự kiện bất đồng bộ

Trong hệ thống bất đồng bộ, thời điểm gửi, nhận, bắt đầu xử lý và hoàn tất có thể khác nhau. Test phải xác định event nào làm thay đổi trạng thái và deadline được kiểm tra ở bước nào.

### 7.1. Các mốc trong một luồng

~~~text
Client creates event
        |
        v
API receives event
        |
        v
Event accepted / persisted
        |
        v
Message queued
        |
        v
Worker starts processing
        |
        v
Side effect committed
~~~

Mỗi bước có thể có timestamp riêng. Ví dụ, hồ sơ được nhận trước hạn nhưng xử lý sau hạn. Nếu contract quyết định bằng receipt time, worker phải dùng timestamp nhận đã lưu, không đọc giờ hiện tại rồi từ chối hồ sơ.

### 7.2. Event time và processing time

Với event streaming hoặc message processing, event time có thể đến trễ hoặc ngoài thứ tự. Processing time phản ánh thời điểm worker xử lý. Một cửa sổ sự kiện có thể dựa trên event time, trong khi timeout của worker dựa trên processing time.

Test cần tạo trường hợp:

- Event time trước hạn, processing time sau hạn.
- Event time sau hạn, processing time trước hoặc gần hạn.
- Event đến trễ.
- Event đến không theo thứ tự.
- Duplicate event.
- Event có timestamp thiếu hoặc không đáng tin.

Expected result phải dựa vào contract của pipeline.

### 7.3. Persist timestamp tại boundary

Nếu quyết định deadline phải nhất quán qua nhiều worker, lưu timestamp được chọn cùng event hoặc record. Worker sau đó dùng giá trị đã persist. Không để mỗi worker tự suy ra thời điểm xảy ra từ clock cục bộ.

### 7.4. Late-arriving event

Một event có event time trước deadline nhưng đến hệ thống sau deadline được gọi là late-arriving trong nhiều pipeline. Cần định nghĩa:

- Chấp nhận theo event time.
- Từ chối theo ingestion time.
- Chấp nhận trong grace period.
- Đưa vào luồng điều chỉnh hoặc reconciliation.
- Ghi nhận nhưng không thay đổi trạng thái chính.

Test cần bao phủ từng rule đã chọn và kiểm tra side effect.

## 8. Grace period, lateness và deadline mở rộng

Một số quy trình có khoảng gia hạn hoặc cho phép event đến trễ trong giới hạn. Mô hình hóa rõ thay vì nới điều kiện bằng một số cộng tùy tiện.

### 8.1. Grace period

Giả sử deadline T và grace period G. Nếu chấp nhận tới hết grace period:

~~~text
accepted = eventTime <= T + G
~~~

Nếu khoảng grace là mở ở cuối:

~~~text
accepted = eventTime < T + G
~~~

### 8.2. Phân biệt deadline nghiệp vụ và timeout kỹ thuật

Deadline nghiệp vụ quyết định người dùng còn đủ điều kiện hay không. Timeout kỹ thuật giới hạn một request hoặc một lần xử lý. Một request có thể bắt đầu trước deadline nghiệp vụ nhưng bị timeout kỹ thuật trước khi hoàn tất.

Không tự động gia hạn deadline nghiệp vụ vì timeout kỹ thuật. Cần xác định nếu request đã được tiếp nhận hoặc commit thì kết quả có được giữ không.

### 8.3. Test cho grace period

| ID | Event time | Expected |
|---|---|---|
| GRACE-01 | T | Chấp nhận |
| GRACE-02 | T + G - Δ | Chấp nhận |
| GRACE-03 | T + G | Theo quy tắc bao gồm biên |
| GRACE-04 | T + G + Δ | Từ chối |

Nếu G bằng 0, kiểm tra hành vi có khớp với deadline gốc hay không.

### 8.4. Gia hạn deadline

Nếu deadline có thể được gia hạn, test cần xác định:

- Ai có quyền gia hạn.
- Deadline cũ hay mới áp dụng cho event đã nhận.
- Gia hạn có hiệu lực từ lúc được commit hay từ thời điểm nhập.
- Worker đã đọc deadline cũ có phải tải lại không.
- Hai lần gia hạn đồng thời được giải quyết thế nào.

Lưu lịch sử thay đổi deadline nếu audit hoặc truy vết yêu cầu.

## 9. Timeout và cancellation

Timeout xảy ra khi một hoạt động không hoàn thành trong khoảng thời gian được phép. Cancellation là yêu cầu dừng hoạt động. Chúng có liên quan nhưng không giống nhau.

### 9.1. Timeout không luôn có nghĩa hoạt động đã thất bại

Client timeout khi chờ thanh toán không chứng minh nhà cung cấp chưa thu tiền. Request có thể đã được xử lý nhưng response bị mất. Hệ thống cần trạng thái không chắc chắn, truy vấn kết quả hoặc retry idempotent theo contract.

### 9.2. Các điểm kiểm tra timeout

- Ngay trước timeout.
- Đúng tại timeout.
- Ngay sau timeout.
- Dependency hoàn tất trước timeout.
- Dependency hoàn tất đồng thời hoặc gần timeout.
- Dependency hoàn tất sau timeout.
- Timeout khi đang chờ lock hoặc queue.
- Timeout sau khi side effect đã commit.

### 9.3. Cancellation

Cancellation có thể đến từ người dùng, client disconnect, shutdown hoặc deadline. Test cần xác định:

- Cancellation có được truyền tới dependency không?
- Tài nguyên đang dùng có được giải phóng không?
- Side effect đã commit có được giữ không?
- Có được retry tự động không?
- Kết quả cuối có thể phân biệt cancelled, timed out và failed không?

Không giả định cancellation luôn đảo ngược một side effect đã xảy ra.

### 9.4. Pseudocode cho timeout xác định

~~~text
test "times out when operation exceeds its deadline":
    scheduler = FakeScheduler()
    operation = DeferredOperation()
    result = service.run(operation, timeout = 5 seconds)

    scheduler.advanceBy(5 seconds)

    assert result.state == TimedOut
    assert operation.wasCancelled
~~~

Pseudocode giả định contract quy định timeout tại đúng 5 giây và yêu cầu hủy operation. Nếu operation có thể hoàn tất đồng thời, cần test riêng quy tắc phân xử.

## 10. Race condition tại deadline

Race condition xuất hiện khi kết quả phụ thuộc vào thứ tự hoặc thời điểm tương đối của các thao tác cạnh tranh. Test chỉ đặt clock trước/đúng/sau có thể chưa đủ nếu hai thread hoặc worker có thể cùng cập nhật trạng thái.

### 10.1. Ví dụ event và expiration cạnh tranh

Một hồ sơ đang Pending. Một worker nhận event xác nhận, trong khi worker khác chuyển hồ sơ thành Expired. Cả hai có thể đọc Pending rồi cùng ghi kết quả khác nhau.

Các tình huống cần kiểm tra:

- Event commit trước expiration.
- Expiration commit trước event.
- Cả hai đọc cùng trạng thái ban đầu.
- Event được nhận trước hạn nhưng commit sau expiration.
- Hai event giống nhau xử lý đồng thời.

### 10.2. Xác định điểm tuyến tính hóa

Điểm tuyến tính hóa là thời điểm logic mà thao tác được xem như đã xảy ra nguyên tử. Có thể là transaction commit, compare-and-set thành công hoặc ghi trạng thái có điều kiện.

Nếu rule dựa trên thời điểm commit, test cần quan sát transaction và concurrency control. Nếu rule dựa trên receipt time, record cần lưu receipt time và logic chuyển trạng thái phải dùng đúng giá trị đó.

### 10.3. Dùng synchronization thay cho sleep

Để tạo race có chủ đích:

- Dùng barrier để hai worker cùng dừng trước thao tác cập nhật.
- Dùng latch hoặc deferred promise để điều khiển thứ tự.
- Dùng transaction test và hook ở boundary.
- Dùng scheduler ảo khi logic chạy trên scheduler có thể thay thế.

Sleep cố định không bảo đảm hai thread đến đúng điểm cần kiểm tra. Nó làm test chậm và dễ flaky.

### 10.4. Assertion cho race

Không chỉ kiểm tra một request thành công. Kiểm tra invariant:

- Chỉ một trạng thái cuối hợp lệ được commit.
- Không có hai giao dịch hoặc hai side effect trùng.
- Một transition không hợp lệ bị từ chối.
- Retry không làm thay đổi kết quả đã commit.
- Audit hoặc event phản ánh đúng transition đã thắng.

### 10.5. Lặp lại và kiểm tra concurrency

Chạy cùng scenario nhiều lần có thể tăng khả năng phát hiện race, nhưng không chứng minh absence of race. Kết hợp test điều khiển thứ tự, concurrency stress test và kiểm tra invariant ở storage.

## 11. Timezone và thời gian lịch

Deadline theo ngày giờ địa phương có thể phụ thuộc timezone. Một local time không có timezone không đủ để xác định một instant duy nhất.

### 11.1. Lưu instant và timezone nghiệp vụ

Với deadline đã xác định, lưu instant UTC giúp so sánh nhất quán. Nếu quy tắc gắn với ngày giờ địa phương, cần giữ timezone hoặc thông tin lịch gốc để tính đúng.

Ví dụ, “hết hạn lúc 17:00 giờ địa phương của chi nhánh” cần timezone của chi nhánh. Không dùng timezone của server hoặc browser nếu chúng có thể khác.

### 11.2. Daylight saving time

Ở timezone có daylight saving time, một local time có thể:

- Không tồn tại khi đồng hồ nhảy tới.
- Xuất hiện hai lần khi đồng hồ lùi lại.

Test cần xác định policy cho local time mơ hồ hoặc không tồn tại: từ chối, chọn offset sớm/muộn, điều chỉnh tới thời điểm hợp lệ tiếp theo hoặc dùng quy tắc khác đã công bố.

### 11.3. Ngày lịch không bằng duration cố định

Một ngày lịch có thể dài 23 hoặc 25 giờ ở timezone có DST. Nếu nghiệp vụ nói “đến hết ngày địa phương”, hãy tính theo calendar và timezone, không cộng cứng 24 giờ.

### 11.4. Bộ test timezone

- UTC.
- Offset dương và âm.
- Hai timezone có cùng instant nhưng local date khác nhau.
- Chuyển ngày/tháng/năm.
- Ngày nhuận.
- Thời điểm DST không tồn tại.
- Thời điểm DST xuất hiện hai lần.
- Deadline được tạo ở một timezone và đọc ở timezone khác.

## 12. Clock skew và hệ thống phân tán

Trong hệ thống nhiều máy, clock của các node có thể lệch nhau. Đồng bộ NTP làm giảm sai lệch nhưng không bảo đảm mọi node có cùng thời gian chính xác tại mọi thời điểm.

### 12.1. Vì sao clock skew quan trọng?

Giả sử API node A nhận event trước deadline theo clock của A, nhưng worker node B đọc clock sau deadline theo clock của B. Nếu mỗi node tự quyết định bằng giờ cục bộ, cùng một event có thể được chấp nhận ở một nơi và từ chối ở nơi khác.

### 12.2. Chọn nguồn thời gian có thẩm quyền

Các lựa chọn có thể gồm:

- Server nhận request tạo receipt timestamp.
- Database tạo timestamp tại thời điểm ghi.
- Một service thời gian được quản lý.
- Event source có timestamp đáng tin và được xác thực.

Chọn nguồn dựa trên contract, threat model và khả năng kỹ thuật. Không mặc định database time luôn phù hợp cho mọi nghiệp vụ hoặc client time luôn đáng tin.

### 12.3. Tolerance window

Một số hệ thống chấp nhận sai lệch trong một cửa sổ nhỏ. Nếu dùng tolerance, quy định:

- Độ lệch tối đa.
- Hướng sai lệch được chấp nhận.
- Nguồn timestamp nào được phép.
- Cách xử lý khi lệch vượt ngưỡng.
- Cách ghi nhận và giám sát skew.

Không thêm tolerance chỉ để test bớt flaky. Nó làm thay đổi điều kiện nghiệp vụ hoặc bảo mật.

### 12.4. Test skew

Giả lập node A nhanh hơn hoặc chậm hơn node B một khoảng xác định. Gửi cùng event qua các đường xử lý và kiểm tra kết quả nhất quán theo nguồn thời gian có thẩm quyền. Kiểm tra cả skew nằm trong và ngoài tolerance nếu contract có quy định.

## 13. Retry, backoff và lịch chạy

Retry thường phụ thuộc vào thời gian chờ và deadline tổng. Test cần kiểm tra số lần thử, thời điểm thử, jitter và hành vi khi hết thời gian.

### 13.1. Exponential backoff

Một chính sách phổ biến tăng thời gian chờ theo số lần thử:

~~~text
delay(n) = min(initialDelay * multiplier^n, maxDelay)
~~~

Nếu có jitter, thời gian thực tế nằm trong một khoảng hoặc được chọn theo thuật toán cụ thể. Test không nên giả định một giá trị chính xác nếu contract chỉ quy định khoảng.

### 13.2. Các test case retry

| ID | Tình huống | Expected |
|---|---|---|
| RETRY-01 | Lần đầu thành công | Không retry |
| RETRY-02 | Lần đầu lỗi tạm thời, lần sau thành công | Retry theo policy |
| RETRY-03 | Lỗi không retryable | Dừng và trả lỗi |
| RETRY-04 | Hết retry budget | Dừng đúng giới hạn |
| RETRY-05 | Deadline tổng hết trước lần tiếp theo | Không bắt đầu attempt mới |
| RETRY-06 | Retry cùng request có side effect | Giữ idempotency theo contract |
| RETRY-07 | Retry delay ở giới hạn max | Không vượt maxDelay |

### 13.3. Không chờ thời gian thật

Dùng fake scheduler hoặc clock có thể điều khiển để tiến từng khoảng delay. Test xác minh attempt tiếp theo chưa chạy trước thời điểm, chạy khi đến thời điểm và không chạy sau khi cancellation hoặc deadline đã kết thúc.

### 13.4. Jitter có thể kiểm thử thế nào?

Nếu generator random delay, inject nguồn random có seed hoặc stub. Kiểm tra delay nằm trong giới hạn và thuật toán tuân policy. Với property test, sinh nhiều seed để kiểm tra phân phối ở mức phù hợp; không dựa vào một lần chạy ngẫu nhiên.

## 14. Queue, lease và worker

Message queue và distributed worker thường dùng deadline, visibility timeout hoặc lease. Các mốc này cần được phân biệt.

### 14.1. Queue delay

Message có thể được enqueue trước hạn nhưng dequeue sau hạn. Contract cần nói worker có được xử lý message đó không. Nếu deadline là thời hạn nghiệp vụ, worker có thể cần kiểm tra timestamp đã persist. Nếu deadline là thời hạn xử lý, cần kiểm tra thời gian bắt đầu hoặc hoàn tất.

### 14.2. Lease expiration

Lease cho phép một worker sở hữu tài nguyên trong một khoảng. Khi lease hết hạn, worker khác có thể tiếp quản. Test cần xác minh:

- Owner hợp lệ trước hạn.
- Owner cũ không thể commit sau khi lease đã hết và bị thay thế.
- Worker mới có thể lấy lease theo policy.
- Renewal trước hạn và tại biên được xử lý đúng.
- Hai worker không đồng thời có quyền commit.

### 14.3. Fencing token

Trong một số thiết kế, mỗi lần cấp lease có một token tăng dần. Storage từ chối thao tác từ worker có token cũ. Test nên mô phỏng worker cũ tiếp tục chạy sau khi lease mới được cấp và xác minh token cũ không ghi đè trạng thái mới.

### 14.4. Visibility timeout và redelivery

Nếu worker không ack trước visibility timeout, message có thể được giao lại. Test cần kiểm tra:

- Worker hoàn tất và ack trước hạn.
- Worker xử lý lâu hơn timeout.
- Message được giao lại.
- Worker cũ tiếp tục sau khi redelivery.
- Idempotency ngăn side effect trùng.

Không coi redelivery là lỗi nếu đó là semantics của broker. Điều cần bảo vệ là kết quả nghiệp vụ cuối cùng.

## 15. Thiết kế harness bất đồng bộ xác định

Harness cần điều khiển thời gian, lịch thực thi và trạng thái để test có thể tái lập.

### 15.1. Thành phần harness

- Clock hoặc time provider.
- Scheduler hoặc executor có thể điều khiển.
- Deferred task/promise để dừng và tiếp tục thao tác.
- Fake queue hoặc broker khi phù hợp.
- Barrier/latch để đồng bộ nhiều worker.
- Fixture và reset state.
- Deadline của chính test runner để tránh test treo vô hạn.

### 15.2. Điều khiển thứ tự thay vì chờ đoán

Thay vì:

~~~text
startWorker()
sleep(100 milliseconds)
expireRecord()
~~~

dùng tín hiệu đồng bộ:

~~~text
startWorker()
await workerReachedCheckpoint
advanceClockTo(deadline)
releaseWorker()
assert finalState
~~~

Harness phải có checkpoint quan sát được ở boundary cần kiểm tra. Không thêm hook test-only vào logic nghiệp vụ nếu có thể điều khiển qua dependency hoặc synchronization primitive.

### 15.3. Flush microtask và scheduled task

Một số runtime có nhiều hàng đợi: microtask, timer, event loop hoặc executor. Fake scheduler cần quy định thao tác advance có chạy callback ngay, flush microtask hay chỉ đưa timer tới trạng thái ready. Test cần gọi bước flush phù hợp và không dựa vào thứ tự không được runtime bảo đảm.

### 15.4. Cleanup

Khi test thất bại hoặc bị timeout:

- Hủy task còn chạy nếu có thể.
- Đóng connection và worker.
- Khôi phục fake clock hoặc scheduler.
- Xóa fixture và message còn tồn.
- Giải phóng barrier/latch để không làm treo test khác.

## 16. Ví dụ hoàn chỉnh: nộp hồ sơ đúng hạn qua queue

Giả sử yêu cầu:

- Hồ sơ được coi là nộp đúng hạn nếu API nhận trước hoặc đúng deadline.
- API lưu receipt timestamp do server tạo.
- Worker có thể xử lý sau deadline nhưng phải dùng receipt timestamp.
- Hồ sơ đã được chấp nhận không bị từ chối chỉ vì queue chậm.
- Event trùng không tạo hồ sơ hoặc side effect trùng.

### 16.1. Bảng test

| ID | Receipt time | Processing time | Tình huống | Expected |
|---|---|---|---|---|
| SUB-01 | T - Δ | T - Δ | Nhận và xử lý trước hạn | Chấp nhận |
| SUB-02 | T | T + Δ | Nhận đúng hạn, worker xử lý trễ | Chấp nhận |
| SUB-03 | T + Δ | T + 2Δ | API nhận sau hạn | Từ chối |
| SUB-04 | T - Δ | T + 2Δ | Queue delay dài | Chấp nhận theo receipt time |
| SUB-05 | T | T | Đúng biên | Chấp nhận nếu biên bao gồm |
| SUB-06 | T - Δ | T + Δ | Message được giao lặp | Chỉ một hồ sơ |

### 16.2. Pseudocode

~~~text
test "accepts a submission received at deadline even if worker runs later":
    clock.set(T)
    apiResult = api.submit(validPayload)
    assert apiResult.status == Accepted
    receiptTime = repository.savedSubmission.receivedAt
    assert receiptTime == T

    clock.set(T + delta)
    queue.deliverNext()
    worker.processNext()

    assert repository.savedSubmission.status == Accepted
    assert eventStore.count("SubmissionAccepted") == 1
~~~

Pseudocode giả định server receipt time là nguồn quyết định. Nếu contract dùng commit time hoặc processing time, expected phải được thiết kế khác.

### 16.3. Truy vết

| Requirement | Test | Bằng chứng |
|---|---|---|
| Nhận đúng hạn được chấp nhận | SUB-02, SUB-05 | Receipt timestamp và response |
| Queue delay không làm hồ sơ hợp lệ bị từ chối | SUB-04 | Processing time sau hạn, trạng thái vẫn Accepted |
| Event trùng không tạo side effect trùng | SUB-06 | Một record và một event hiệu lực |
| Sau hạn bị từ chối | SUB-03 | Response từ chối và không tạo hồ sơ được chấp nhận |

## 17. Ví dụ hoàn chỉnh: timeout thanh toán và kết quả không chắc chắn

Giả sử API gửi yêu cầu charge tới nhà cung cấp. Client timeout sau 3 giây, nhưng nhà cung cấp có thể đã xử lý giao dịch.

### 17.1. Quy tắc cần xác định

- Timeout không được coi mặc định là decline.
- Request có idempotency key.
- Hệ thống truy vấn trạng thái hoặc retry cùng key theo policy.
- Không tạo charge thứ hai có hiệu lực.
- Trạng thái cuối có thể là Approved, Declined hoặc PendingReconciliation.

### 17.2. Các test quan trọng

| ID | Tình huống | Expected |
|---|---|---|
| PAY-T01 | Provider trả Approved trước timeout | Approved |
| PAY-T02 | Provider trả Declined trước timeout | Declined |
| PAY-T03 | Không có response tới timeout, provider chưa charge | Timeout/Unknown; xử lý theo policy |
| PAY-T04 | Provider đã charge nhưng response bị mất | Truy vấn hoặc retry idempotent; không charge lặp |
| PAY-T05 | Response đến ngay sau timeout | Theo quy tắc phân xử và trạng thái đã commit |
| PAY-T06 | Client retry cùng request | Cùng idempotency key hoặc kết quả giao dịch cũ |

### 17.3. Assertion

Kiểm tra payment state, số giao dịch có hiệu lực, idempotency key, request gửi đi và reconciliation record. Chỉ kiểm tra HTTP timeout không đủ để chứng minh không có giao dịch trùng.

## 18. Flaky test và nguyên nhân thời gian

Test flaky có thể pass hoặc fail không ổn định dù code không thay đổi. Với test thời gian và bất đồng bộ, nguyên nhân thường gồm:

- Dùng system clock thay vì fixed clock.
- Sleep cố định và giả định scheduler chạy đúng lúc.
- Test phụ thuộc thứ tự thực thi thread.
- Chia sẻ global clock hoặc mutable state.
- Test chạy song song nhưng dùng chung port, queue hoặc database record.
- Timeout test runner quá sát thời gian thực tế.
- Clock của container hoặc môi trường test không đồng bộ.
- Test không cleanup task hoặc message còn lại.
- So sánh timestamp với precision không thống nhất.

### 18.1. Điều tra flaky

Ghi lại:

- Timestamp đầu vào và nguồn clock.
- Thời gian bắt đầu/kết thúc từng bước.
- Scheduler hoặc worker ID.
- Event order và correlation ID.
- Timeout cấu hình và thời gian thực tế.
- State trước/sau.
- Seed hoặc random state nếu có.

Tái lập với cùng seed và thứ tự được điều khiển. Chạy lại nhiều lần có thể cung cấp tín hiệu nhưng không thay thế việc xác định race hoặc thiếu đồng bộ.

### 18.2. Không tăng timeout để che lỗi

Tăng timeout có thể giảm một số false failure do môi trường, nhưng có thể che deadlock, starvation hoặc xử lý chậm. Đo baseline, xác định giới hạn contract và tách timeout của hoạt động với timeout của test runner.

## 19. Quy trình thiết kế test thời gian và bất đồng bộ

1. **Đọc quy tắc:** xác định deadline, timeout, grace period và điều kiện chấp nhận.
2. **Chọn event timestamp:** event time, receipt time, processing time hay commit time.
3. **Xác định nguồn clock:** wall clock, monotonic clock hoặc timestamp do storage cấp.
4. **Xác định precision:** đơn vị, rounding, truncation và normalization.
5. **Định nghĩa biên:** trước, đúng tại, sau; khoảng đóng/mở.
6. **Lập bảng quyết định:** kết hợp thời gian với trạng thái và điều kiện khác.
7. **Xác định thứ tự cạnh tranh:** event, timeout, cancellation, expiration và retry.
8. **Thiết kế seam:** clock, scheduler, queue, executor và dependency có thể điều khiển.
9. **Tạo test xác định:** fixed clock, fake scheduler, barrier và deferred task.
10. **Kiểm tra side effect:** state, event, payment, audit và idempotency.
11. **Kiểm tra phân tán:** timezone, late event, clock skew, lease và redelivery khi liên quan.
12. **Lưu bằng chứng:** timestamp, clock source, event order, correlation ID và kết quả.
13. **Chuyển lỗi thành regression:** giữ test tối thiểu tái lập được race hoặc boundary defect.

## 20. Checklist trước khi chốt test

- [ ] Deadline và nguồn timestamp được mô tả rõ.
- [ ] Đã phân biệt event time, ingestion time, processing time và commit time.
- [ ] Quy tắc tại đúng deadline được xác nhận.
- [ ] Có test trước, đúng tại và sau deadline.
- [ ] Δ phù hợp với precision thực tế của hệ thống.
- [ ] Rounding/truncation được kiểm tra qua đường dữ liệu thực.
- [ ] Wall clock và monotonic clock được dùng đúng mục đích.
- [ ] Clock được inject hoặc kiểm soát trong test.
- [ ] Async task và timer được điều khiển bằng scheduler hoặc synchronization phù hợp.
- [ ] Không dựa vào sleep cố định để tạo race.
- [ ] Timeout, cancellation và late completion có expected result riêng.
- [ ] Side effect sau timeout được kiểm tra, nhất là payment và message.
- [ ] Retry, backoff, jitter và idempotency được kiểm tra theo policy.
- [ ] Queue delay, redelivery, lease và worker cũ được xem xét khi có liên quan.
- [ ] Timezone, DST, ngày lịch và local time mơ hồ được xử lý theo contract.
- [ ] Clock skew và nguồn thời gian có thẩm quyền được xác định cho hệ thống phân tán.
- [ ] Race test kiểm tra invariant và trạng thái cuối, không chỉ response.
- [ ] Harness cleanup task, scheduler, queue và fixture kể cả khi test fail.
- [ ] Bằng chứng đủ để tái lập: timestamp, clock source, event order và correlation ID.
- [ ] Test được truy vết đến requirement hoặc risk tương ứng.

Mô hình hóa sự kiện trước, đúng tại và sau deadline giúp biến một quy tắc thời gian thành các trường hợp có expected result rõ ràng. Khi kết hợp đúng timestamp, clock phù hợp, scheduler có thể điều khiển và assertion trên trạng thái cùng side effect, test có thể phát hiện lỗi biên, timeout, xử lý trễ và race condition mà không phụ thuộc vào thời điểm chạy thực tế. Đây là nền tảng để kiểm thử các quy trình bất đồng bộ một cách tái lập và có thể truy vết.
