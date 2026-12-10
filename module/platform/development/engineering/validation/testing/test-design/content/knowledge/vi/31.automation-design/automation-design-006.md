# Kiểm soát thời gian, tính ngẫu nhiên và dependency bên ngoài

Test tự động có thể chạy đúng ở máy của một người nhưng thất bại ngẫu nhiên trên CI, chạy lại thì Pass, hoặc phụ thuộc vào một dịch vụ bên ngoài đang chậm. Ba nguồn bất ổn thường gặp là thời gian, dữ liệu ngẫu nhiên và dependency nằm ngoài phạm vi kiểm soát của test. Chúng có thể làm kết quả khác nhau giữa các lần chạy, khiến lỗi khó tái hiện và làm giảm niềm tin vào bộ test.

Kiểm soát các yếu tố này không có nghĩa là loại bỏ mọi biến thiên. Mục tiêu là xác định phần nào cần cố định để kết quả có thể lặp lại, phần nào cần biến thiên có chủ đích để khám phá lỗi, và phần nào cần kiểm tra với hệ thống thật để xác minh tích hợp. Một test tốt phải cho biết nó đang dùng thời gian nào, seed nào, dependency nào, và cần lưu bằng chứng gì để tái hiện khi thất bại.

Bài học này hướng dẫn cách thiết kế test automation có thể kiểm soát thời gian, tính ngẫu nhiên và dependency bên ngoài. Nội dung bao gồm clock abstraction, virtual time, timezone, random seed, property-based testing, test double, contract testing, service virtualization, sandbox, dữ liệu kiểm thử, timeout, retry và cách lưu dấu vết cho những lỗi khó tái hiện.

## 1. Vì sao cần kiểm soát ba nguồn biến thiên?

Một test có thể phụ thuộc vào:

- **Thời gian:** đồng hồ hệ thống, múi giờ, lịch, timer, timeout, thời gian hết hạn hoặc độ trễ xử lý bất đồng bộ.
- **Tính ngẫu nhiên:** dữ liệu được sinh tự động, thứ tự chạy, UUID, số ngẫu nhiên, lựa chọn nhánh hoặc lịch thực thi.
- **Dependency bên ngoài:** API của nhà cung cấp, payment gateway, email service, database dùng chung, message broker, DNS hoặc dịch vụ xác thực.

Nếu các yếu tố này thay đổi ngoài dự kiến, cùng một test có thể tạo kết quả khác nhau dù code không đổi. Đây là một nguyên nhân phổ biến của flaky test.

### 1.1. Flaky test là gì?

Flaky test là test có thể Pass hoặc Fail giữa các lần chạy trong điều kiện code và mục tiêu kiểm thử về cơ bản không đổi. Nguyên nhân có thể nằm ở test, môi trường hoặc sản phẩm.

Ví dụ:

- Test kiểm tra token hết hạn bằng cách đợi đúng 60 giây, nhưng CI bị tải cao nên timer chạy muộn.
- Test tạo dữ liệu ngẫu nhiên và chỉ thất bại với một tổ hợp hiếm.
- Test gọi API bên ngoài và nhận 429 do rate limit.
- Test kiểm tra thứ tự event dù broker chỉ cam kết thứ tự trong một partition.
- Test dùng thời gian địa phương của máy và thất bại khi chạy ở timezone khác.

Flaky test không phải lúc nào cũng là lỗi giả. Một lỗi chỉ xuất hiện dưới tải hoặc ở một seed nhất định có thể là lỗi sản phẩm thật. Vì vậy, cần lưu đủ thông tin để phân biệt.

### 1.2. Tính lặp lại và tính đại diện

Có hai mục tiêu cần cân bằng:

- **Reproducibility:** chạy lại cùng điều kiện để nhận được cùng kết quả hoặc tái hiện cùng lỗi.
- **Representativeness:** kiểm tra hệ thống trong điều kiện đủ gần với cách nó hoạt động thực tế.

Một unit test thường ưu tiên kiểm soát cao: clock giả, seed cố định và dependency thay thế. Một end-to-end test có thể cần đồng hồ thật, dữ liệu thực tế hơn và một số dependency thật trong môi trường sandbox.

Không nên áp dụng một mức kiểm soát giống nhau cho mọi loại test. Chọn theo câu hỏi mà test cần trả lời.

## 2. Xác định ranh giới kiểm soát của test

Trước khi viết test, hãy liệt kê yếu tố nào ảnh hưởng tới kết quả và ai chịu trách nhiệm cung cấp yếu tố đó.

Một bản thiết kế test có thể ghi:

| Yếu tố | Nguồn hiện tại | Cách kiểm soát | Bằng chứng cần lưu |
|---|---|---|---|
| Thời điểm hiện tại | System clock | Inject clock hoặc cố định instant | Instant và timezone |
| Timer | Runtime scheduler | Virtual clock hoặc đồng hồ thật theo mục tiêu | Các mốc kích hoạt |
| Dữ liệu ngẫu nhiên | PRNG | Seed được ghi nhận | Seed và phiên bản generator |
| UUID | UUID provider | Inject generator trong unit test | Giá trị ID hoặc mapping |
| Payment API | Nhà cung cấp | Sandbox hoặc fake có contract | Request, response và correlation ID |
| Email | Email provider | Mail sink hoặc sandbox | Message ID và nội dung |
| Database | Môi trường tích hợp | Database riêng hoặc container | Schema, version và fixture |
| Message broker | Broker dùng chung | Broker cô lập hoặc test container | Topic, partition, offset |

### 2.1. Phân biệt yếu tố đầu vào và kết quả quan sát

Thời gian hiện tại có thể là đầu vào; thời gian tạo bản ghi là kết quả. Seed là đầu vào; dữ liệu được sinh là kết quả. Response từ dependency là đầu vào của code đang kiểm thử; request được gửi đi là kết quả cần quan sát.

Nếu không phân biệt hai phía, test có thể vô tình mock cả thứ cần xác minh. Ví dụ, khi kiểm tra adapter payment, nếu mock luôn response thành công mà không kiểm tra request gửi đi, test không chứng minh adapter đã gọi đúng API.

### 2.2. Xác định mức kiểm soát phù hợp

Có thể phân loại:

- **Controlled:** cố định hoàn toàn trong test, ví dụ clock và seed của unit test.
- **Simulated:** mô phỏng dependency hoặc lịch thực thi, ví dụ fake payment provider.
- **Sandboxed:** dùng dịch vụ thật nhưng tài khoản và dữ liệu thử nghiệm, ví dụ payment sandbox.
- **Real integration:** gọi dependency thật trong môi trường được kiểm soát.
- **Observed:** không điều khiển được nhưng thu thập đủ thông tin để đánh giá, ví dụ kiểm tra độ trễ của một dịch vụ dùng chung.

Mức kiểm soát phải phù hợp với mục tiêu. Không cần gọi payment provider thật để kiểm tra quy tắc tính phí nội bộ; nhưng cần có test tích hợp để xác minh giao thức với provider.

## 3. Kiểm soát thời gian bằng Clock Abstraction

Một lỗi thiết kế phổ biến là code nghiệp vụ tự gọi đồng hồ hệ thống ở nhiều nơi. Khi test cần kiểm tra ngày hết hạn, thời gian tạo hoặc chính sách theo lịch, test khó điều khiển thời điểm và dễ phụ thuộc vào tốc độ chạy.

Clock abstraction đưa việc lấy thời gian hiện tại qua một interface hoặc dịch vụ có thể thay thế.

### 3.1. Dùng clock được inject

Thay vì gọi trực tiếp đồng hồ hệ thống:

~~~text
expiresAt = systemClock.now() + tokenLifetime
~~~

Code có thể nhận một clock:

~~~text
TokenService(clock):
    issue():
        now = clock.now()
        expiresAt = now + tokenLifetime
        return token(expiresAt)
~~~

Trong production, clock thật cung cấp thời gian hiện tại. Trong test, fake clock trả về instant do test chỉ định.

Lợi ích:

- Không cần chờ thời gian thật trôi qua.
- Có thể kiểm tra chính xác thời điểm trước, tại và sau boundary.
- Test chạy nhanh và ổn định hơn.
- Có thể tái hiện lỗi ở một thời điểm lịch sử.
- Không phụ thuộc timezone mặc định của máy.

### 3.2. Phân biệt wall clock và monotonic clock

Hai loại đồng hồ có mục đích khác nhau:

- **Wall clock:** biểu diễn thời gian lịch, ví dụ ngày giờ UTC hoặc local date-time. Dùng cho createdAt, expiresAt và lịch nghiệp vụ.
- **Monotonic clock:** chỉ tăng theo thời gian trôi qua, không bị chỉnh lùi bởi đồng bộ NTP hoặc người vận hành. Dùng đo duration, timeout và latency.

Không nên dùng wall clock để đo thời lượng nếu đồng hồ có thể bị chỉnh. Ví dụ, thời điểm bắt đầu là 10:00:00, hệ thống đồng bộ giờ lùi 5 giây rồi kết thúc ở 10:00:03. Phép trừ wall clock cho kết quả 3 giây dù thời gian thực trôi qua có thể là 8 giây.

Trong test, cần biết code đang dùng loại clock nào và fake clock có mô phỏng đúng semantics không.

### 3.3. Không thay đổi đồng hồ toàn máy để kiểm tra nghiệp vụ

Thay đổi system clock của máy test có thể ảnh hưởng:

- TLS certificate validation.
- Token và session của công cụ khác.
- Log timestamp.
- Database.
- Scheduler và các test chạy song song.
- Cache hoặc dịch vụ dùng chung.

Ưu tiên inject clock vào thành phần đang kiểm thử. Chỉ thay đổi đồng hồ môi trường trong một môi trường cô lập nếu mục tiêu thực sự là kiểm tra hành vi của hệ điều hành hoặc runtime.

## 4. Kiểm thử thời hạn và giá trị biên thời gian

Các quy tắc thời gian thường có boundary rõ: token hết hạn sau một khoảng, ưu đãi kết thúc tại một instant, hoặc tác vụ chạy vào thời điểm đã lên lịch.

Giả sử token hợp lệ khi thời gian hiện tại nhỏ hơn expiresAt. Khi now bằng expiresAt, token đã hết hạn.

Các trường hợp cần kiểm tra:

| Trường hợp | now so với expiresAt | Kỳ vọng |
|---|---|---|
| Trước hạn | expiresAt trừ một đơn vị nhỏ | Hợp lệ |
| Sát trước hạn | Ngay trước boundary theo độ chính xác hỗ trợ | Hợp lệ |
| Đúng hạn | now bằng expiresAt | Hết hạn nếu quy tắc là now < expiresAt |
| Sau hạn | expiresAt cộng một đơn vị nhỏ | Hết hạn |
| Không có expiresAt | Theo quy tắc token không thời hạn hoặc dữ liệu lỗi |
| expiresAt null | Theo schema và chính sách |

Đơn vị nhỏ nhất cần căn cứ vào độ chính xác của hệ thống: nanosecond, millisecond, second hoặc ngày lịch. Không giả định database và runtime giữ cùng precision.

### 4.1. Test không cần sleep

Với fake clock:

1. Đặt thời gian ở T0.
2. Tạo token có lifetime xác định.
3. Xác minh token hợp lệ tại T0.
4. Di chuyển fake clock tới ngay trước expiresAt.
5. Xác minh token còn hợp lệ.
6. Di chuyển tới đúng expiresAt.
7. Xác minh token hết hạn theo hợp đồng.

Test không phải đợi thời gian thật. Việc tiến clock cần được thực hiện qua API của fake clock, không thay đổi đồng hồ hệ điều hành.

### 4.2. Kiểm tra clock skew

Trong hệ thống phân tán, client, application server và database có thể có đồng hồ lệch nhau.

Cần xác định:

- Thành phần nào là nguồn thời gian có thẩm quyền?
- Timestamp do client gửi có được tin cậy không?
- Sai số tối đa được chấp nhận là bao nhiêu?
- Token hoặc chữ ký có tolerance clock skew không?
- Hệ thống xử lý timestamp tương lai thế nào?
- Log có lưu UTC và nguồn đồng hồ không?

Test có thể mô phỏng đồng hồ client nhanh hoặc chậm hơn server để kiểm tra chính sách. Không nên tự thêm tolerance ngoài hợp đồng chỉ để test Pass.

## 5. Timezone, ngày lịch và giờ mùa hè

Thời gian lịch không đồng nghĩa với instant. Một ngày sinh, ngày hóa đơn hoặc ngày học có thể là ngày lịch không gắn với múi giờ. Một thời điểm thanh toán cần biểu diễn instant và thường được lưu theo UTC.

### 5.1. Phân biệt các kiểu thời gian

| Kiểu | Ví dụ | Ý nghĩa |
|---|---|---|
| Date | 2027-03-15 | Một ngày lịch |
| Local time | 09:30 | Giờ trên đồng hồ địa phương |
| Local date-time | 2027-03-15 09:30 | Ngày và giờ nhưng chưa đủ xác định instant |
| Zoned date-time | 2027-03-15 09:30 Asia/Ho_Chi_Minh | Ngày giờ cùng quy tắc múi giờ |
| Instant | 2027-03-15T02:30:00Z | Thời điểm tuyệt đối |

Nếu một ngày lịch bị chuyển thành timestamp UTC rồi đọc ở timezone khác, ngày có thể đổi. Test cần xác minh kiểu dữ liệu và semantics, không chỉ so sánh chuỗi.

### 5.2. Kiểm thử timezone khác nhau

Chạy test trong các timezone khác nhau có thể phát hiện code phụ thuộc timezone mặc định của máy.

Các trường hợp:

- UTC.
- Timezone có offset dương.
- Timezone có offset âm.
- Timezone có lịch sử thay đổi offset.
- Local date-time gần nửa đêm.
- Ngày chuyển tháng hoặc năm.
- Dữ liệu không có timezone.
- Timestamp có offset tường minh.

Với một hệ thống đặt lịch, 09:00 theo giờ địa phương phải tiếp tục là 09:00 theo timezone của người dùng sau khi đổi môi trường chạy. Với giao dịch, cùng một instant phải được biểu diễn nhất quán ở các timezone.

### 5.3. Giờ mùa hè (DST)

Ở các khu vực áp dụng DST, đồng hồ địa phương có thể nhảy tới hoặc lùi lại:

- Một khoảng local time không tồn tại khi đồng hồ tiến lên.
- Một khoảng local time xuất hiện hai lần khi đồng hồ lùi lại.

Test lịch cần quy định cách xử lý local time không tồn tại hoặc mơ hồ:

- Từ chối đầu vào.
- Dịch sang thời điểm hợp lệ gần nhất.
- Chọn offset sớm hơn hoặc muộn hơn.
- Yêu cầu người dùng chọn rõ offset.

Không tự giả định một chính sách chung cho mọi ứng dụng. Nếu ứng dụng chỉ phục vụ timezone không áp dụng DST, vẫn cần tránh phụ thuộc vào timezone mặc định của máy CI.

### 5.4. Test ngày cuối tháng và năm nhuận

Các trường hợp thường bị bỏ sót:

- Ngày 28, 29, 30 và 31.
- Tháng có 28, 29, 30 hoặc 31 ngày.
- Ngày 29 tháng 2 trong năm nhuận.
- Chuyển tháng khi cộng một tháng từ ngày cuối tháng.
- Chuyển năm ở ngày 31 tháng 12.
- Tuần bắt đầu vào ngày khác nhau theo locale.
- Ngày lễ hoặc ngày nghỉ nếu nghiệp vụ dùng calendar.

Ví dụ, cộng một tháng vào ngày 31 có thể được xử lý thành ngày cuối tháng đích hoặc báo lỗi theo thư viện và quy tắc nghiệp vụ. Test phải chỉ rõ expected result.

## 6. Kiểm soát timer, scheduler và tác vụ bất đồng bộ

Timer và scheduler thường làm test chậm hoặc flaky nếu phải chờ thời gian thật. Có thể dùng virtual time hoặc scheduler có thể điều khiển.

### 6.1. Virtual time

Virtual time cho phép test tiến thời gian logic mà không phải đợi thời gian thực. Nó hữu ích cho:

- Retry có backoff.
- Debounce và throttle.
- Cache TTL.
- Scheduled job.
- Token expiry.
- Polling.
- Timeout của tác vụ.
- Workflow có delay.

Ví dụ, retry theo các khoảng 1, 2 và 4 giây có thể được kiểm tra bằng cách tiến virtual clock lần lượt qua các mốc, thay vì chờ tổng cộng 7 giây.

### 6.2. Fake timer có giới hạn

Fake timer thường thay thế timer API của runtime. Tuy nhiên, nó có thể không điều khiển:

- Native timer bên ngoài runtime.
- Worker hoặc thread riêng.
- Network timeout của thư viện.
- Database server timeout.
- Clock trong tiến trình khác.
- Một số microtask hoặc event loop queue.

Khi dùng fake timer, cần biết chính xác phạm vi được thay thế. Một test có thể treo nếu fake timer được bật nhưng không được advance, hoặc có thể bỏ lỡ callback do chưa flush microtask.

### 6.3. Kiểm tra thứ tự callback

Nếu nhiều timer có cùng deadline, thứ tự callback có thể phụ thuộc runtime hoặc hợp đồng thư viện. Không nên kiểm tra một thứ tự cụ thể nếu nó không được cam kết.

Test nên xác minh:

- Callback cần thiết đều được gọi.
- Callback không được gọi trước deadline.
- Không callback nào bị gọi nhiều lần.
- Cancellation hoạt động.
- Các tác động cuối cùng thỏa invariant.
- Thứ tự chỉ được kiểm tra khi API cam kết.

### 6.4. Scheduler và lịch chạy

Với cron hoặc scheduler, cần kiểm tra:

- Biểu thức lịch hợp lệ.
- Thời điểm tiếp theo được tính đúng.
- Job không chạy trùng ngoài chính sách.
- Job chạy trễ được xử lý thế nào.
- Hai instance không cùng thực thi job singleton.
- Job bị bỏ lỡ khi downtime có được chạy bù không.
- Thay đổi timezone hoặc DST có ảnh hưởng lịch không.
- Restart không tạo hai scheduler cùng sở hữu một job.

Một test có thể inject clock và scheduler giả để kiểm tra phép tính lịch; cần test tích hợp riêng cho scheduler thực tế.

## 7. Kiểm thử timeout, polling và eventual consistency

Các test bất đồng bộ thường phải chờ một điều kiện xảy ra: message được xử lý, cache được làm mới hoặc dữ liệu replica hội tụ.

### 7.1. Poll theo điều kiện thay vì sleep cố định

Cách dễ gây flaky:

~~~text
send request
sleep 5 seconds
assert state is completed
~~~

Cách tốt hơn:

~~~text
send request
repeat until deadline:
    read state
    if state == completed:
        assert result
        stop
    wait short interval
fail with diagnostic when deadline is reached
~~~

Polling cần có:

- Deadline tổng.
- Khoảng chờ hoặc backoff.
- Điều kiện dừng rõ.
- Thông tin lần đọc cuối.
- Lỗi cuối cùng có chẩn đoán.
- Giới hạn tổng request để tránh tạo tải quá mức.

Không dùng polling vô hạn vì test có thể treo và chiếm runner.

### 7.2. Chọn timeout phù hợp

Timeout nên dựa trên SLA, phân phối latency và môi trường chạy. Timeout quá ngắn tạo false failure; timeout quá dài làm lỗi thật mất nhiều thời gian mới được phát hiện.

Có thể tách:

- Connect timeout.
- Request timeout.
- Read timeout.
- Test-level deadline.
- Retry budget.
- Deadline của toàn workflow.

Mỗi timeout cần được hiểu ở đúng tầng. Test-level timeout không thay thế timeout của HTTP client hoặc database driver.

### 7.3. Kiểm tra eventual consistency

Nếu hệ thống cam kết dữ liệu hội tụ trong một khoảng thời gian:

1. Ghi dữ liệu ở nguồn có thẩm quyền.
2. Ghi nhận version hoặc sequence.
3. Đọc từ replica hoặc endpoint eventual.
4. Poll tới khi version đạt hoặc vượt version mong đợi.
5. Dừng khi deadline hết.
6. Báo rõ trạng thái cuối và thời gian hội tụ.

Không chỉ đợi một số giây rồi đọc một lần. Có thể replica hội tụ sớm hoặc chậm hơn thời điểm giả định.

### 7.4. Không nhầm timeout với lỗi nghiệp vụ

Một request hết timeout có thể đã được xử lý. Test cần truy vấn trạng thái bằng request ID, operation ID hoặc idempotency key trước khi quyết định retry.

Nếu không có cơ chế tra cứu, đó có thể là khoảng trống trong hợp đồng cần được ghi nhận. Không nên giả định timeout đồng nghĩa request thất bại.

## 8. Kiểm soát tính ngẫu nhiên bằng Seed

Nhiều test dùng dữ liệu ngẫu nhiên để tăng độ đa dạng. Nếu không lưu seed, lỗi chỉ xuất hiện ở một lần chạy có thể rất khó tái hiện.

### 8.1. Seed là gì?

Seed là giá trị khởi tạo bộ sinh số giả ngẫu nhiên (PRNG). Với cùng thuật toán, cùng seed và cùng chuỗi lời gọi, PRNG thường tạo cùng chuỗi giá trị.

Ví dụ:

~~~text
rng = Random(seed=48152)
value1 = rng.next()
value2 = rng.next()
~~~

Khi test thất bại, lưu seed để chạy lại đúng chuỗi dữ liệu đã tạo.

### 8.2. Cố định seed trong test hồi quy

Với một test kiểm tra quy tắc cụ thể, seed cố định giúp kết quả lặp lại. Khi phát hiện lỗi từ seed ngẫu nhiên, có thể chuyển seed đó thành một fixture hồi quy.

Cần lưu:

- Seed.
- Thuật toán hoặc thư viện PRNG.
- Phiên bản thư viện.
- Thứ tự gọi generator.
- Cấu hình generator.
- Phiên bản test và ứng dụng.

Cùng seed nhưng thay thuật toán hoặc thay số lần gọi trước đó có thể tạo chuỗi khác.

### 8.3. Một test hay nhiều test?

Có thể dùng:

- Một seed cố định cho test hồi quy ổn định.
- Một tập seed đại diện chạy thường xuyên.
- Seed thay đổi trong nightly hoặc exploratory suite.
- Seed lưu lại khi thất bại.
- Một lần replay riêng với seed đã lỗi.

Không nên để mỗi lần CI chạy một seed mới mà không lưu lại. Điều đó làm kết quả khó phân tích.

### 8.4. Random seed không phải bí mật bảo mật

Seed của PRNG kiểm thử thường được lưu để tái hiện. Không dùng PRNG thông thường cho token bảo mật, mật khẩu hoặc khóa mật mã.

Nếu code production dùng cryptographically secure random generator, test nên inject một nguồn randomness có thể kiểm soát qua interface trong unit test, đồng thời có test riêng xác minh tích hợp dùng đúng nguồn bảo mật.

## 9. Property-based testing và dữ liệu sinh tự động

Property-based testing kiểm tra các thuộc tính phải đúng trên nhiều dữ liệu được sinh, thay vì chỉ chạy một số ví dụ viết tay.

Ví dụ với hàm chuẩn hóa mã:

- Kết quả luôn theo định dạng quy định.
- Chuẩn hóa hai lần cho cùng kết quả như một lần nếu phép chuẩn hóa idempotent.
- Giá trị hợp lệ không bị biến thành giá trị khác.
- Giá trị ngoài miền bị từ chối.

### 9.1. Property và example

Example-based test:

- Input: chuỗi có khoảng trắng.
- Expected: chuỗi đã trim.

Property-based test:

- Với mọi chuỗi hợp lệ, kết quả không có khoảng trắng đầu và cuối.
- Áp dụng normalize hai lần cho kết quả không đổi.
- Không làm mất ký tự có ý nghĩa theo hợp đồng.

Property-based testing bổ sung cho test ví dụ. Nó không thay thế các ví dụ biên được chọn có chủ đích.

### 9.2. Generator có ràng buộc

Generator nên tạo dữ liệu theo miền mà test muốn kiểm tra:

- Chuỗi có độ dài trong giới hạn.
- Ngày hợp lệ và ngày sát boundary.
- Số trong miền và ngoài miền.
- Cấu trúc object có trường bắt buộc và optional.
- Quan hệ cha-con hợp lệ hoặc cố ý thiếu.
- Chuỗi Unicode.
- Danh sách rỗng, một phần tử và nhiều phần tử.

Nếu generator chỉ tạo dữ liệu hợp lệ, nó không kiểm tra nhánh validation. Nếu chỉ tạo dữ liệu hoàn toàn ngẫu nhiên, phần lớn dữ liệu có thể không có giá trị kiểm thử.

### 9.3. Shrinking

Khi property-based test tìm thấy input gây lỗi, shrinking cố gắng rút gọn input thành ví dụ nhỏ hơn nhưng vẫn tái hiện lỗi.

Ví dụ, một danh sách 500 phần tử gây lỗi có thể được rút thành danh sách 3 phần tử. Một object phức tạp có thể được rút còn một trường có giá trị đặc biệt.

Test report cần lưu cả:

- Input ban đầu.
- Input đã shrink.
- Seed.
- Số lần thử.
- Property thất bại.
- Phiên bản generator.

Input tối giản giúp xác định nguyên nhân và tạo regression test dễ hiểu.

### 9.4. Property phải đúng theo hợp đồng

Không được viết property theo trực giác nếu quy tắc nghiệp vụ có ngoại lệ.

Ví dụ, phép sắp xếp thường có tính idempotent theo thứ tự, nhưng nếu hệ thống có tie-breaker hoặc collation riêng, property cần phản ánh đúng quy tắc đó. Với tiền tệ, không thể giả định phép cộng phân phối qua rounding ở mọi thời điểm.

## 10. Fuzzing và random testing

Fuzzing đưa nhiều đầu vào đa dạng, đôi khi bất thường, vào hệ thống để tìm crash, lỗi parser, vi phạm invariant hoặc vấn đề bảo mật.

### 10.1. Phân biệt random testing và fuzzing

- Random testing sinh dữ liệu ngẫu nhiên để mở rộng không gian đầu vào.
- Fuzzing thường tập trung vào cấu trúc đầu vào, mutation, coverage hoặc phản hồi của chương trình để tìm lỗi sâu hơn.
- Property-based testing kiểm tra một tập thuộc tính trên dữ liệu được sinh.

Các kỹ thuật có thể kết hợp nhưng mục tiêu và oracle khác nhau.

### 10.2. Fuzzing có cấu trúc

Với JSON API, generator có thể tạo:

- Object thiếu trường.
- Kiểu dữ liệu không đúng.
- Array lồng nhau.
- Chuỗi Unicode và escape.
- Giá trị lớn hoặc sâu.
- Trường không được định nghĩa.
- Null, empty và sentinel.
- Tổ hợp trường có điều kiện.

Fuzzing nên giới hạn kích thước và độ sâu để tránh làm cạn tài nguyên test không chủ đích, trừ khi mục tiêu là kiểm tra giới hạn tài nguyên có kiểm soát.

### 10.3. Mutation và seed corpus

Một corpus là tập input ban đầu có giá trị. Fuzzer có thể biến đổi corpus để khám phá các nhánh mới.

Lưu lại input gây lỗi trong corpus hồi quy. Mỗi lỗi cần có:

- Input tái hiện.
- Seed hoặc mutation path nếu công cụ cung cấp.
- Crash hoặc assertion.
- Stack trace và log.
- Phiên bản build.
- Thời gian chạy và giới hạn tài nguyên.

### 10.4. Oracle cho fuzzing

Không chỉ kiểm tra chương trình không crash. Có thể dùng:

- Không có panic hoặc unhandled exception.
- Response tuân theo schema.
- Không rò rỉ dữ liệu nhạy cảm.
- Không vi phạm invariant.
- Không tạo tác động phụ khi validation thất bại.
- Parser không treo hoặc tiêu thụ tài nguyên ngoài giới hạn.
- Kết quả tương đương với implementation tham chiếu nếu có.

## 11. Randomness trong kiểm thử concurrency

Tính ngẫu nhiên có thể được dùng để thay đổi thứ tự thao tác, độ trễ hoặc lịch thực thi. Điều này giúp khám phá race condition, nhưng phải lưu lại đủ thông tin để tái hiện.

### 11.1. Các yếu tố có thể random

- Thời điểm bắt đầu worker.
- Thứ tự request.
- Độ trễ giữa các bước.
- Kích thước batch.
- Thứ tự message.
- Thời điểm retry.
- Điểm crash.
- Dữ liệu dùng chung.

Không random mọi yếu tố cùng lúc ngay từ đầu. Nếu lỗi xuất hiện, cần biết biến nào đã ảnh hưởng tới lịch.

### 11.2. Ghi lại schedule

Một run concurrency nên lưu:

- Seed.
- Số worker.
- Số operation.
- Danh sách operation theo actor.
- Điểm đồng bộ.
- Delay được sinh.
- Invocation và response history.
- Trạng thái cuối.
- Invariant thất bại.

Nếu có deterministic scheduler, lưu schedule hoặc trace do scheduler tạo ra.

### 11.3. Tái hiện lỗi

Khi phát hiện race:

1. Giữ lại seed và trace.
2. Replay cùng lịch nếu công cụ hỗ trợ.
3. Giảm số actor và operation để thu nhỏ lỗi.
4. Xác định invariant bị vi phạm.
5. Tạo test hồi quy có lịch rõ.
6. Giữ thêm stress test để khám phá lịch khác.

Seed một mình có thể chưa đủ nếu lịch phụ thuộc timing hệ điều hành, network hoặc thread scheduling. Khi đó cần lưu trace hoặc tạo hook đồng bộ để biến lịch thành deterministic.

## 12. Dependency bên ngoài và rủi ro trong test

Dependency bên ngoài là thành phần không thuộc phạm vi kiểm soát trực tiếp của test hoặc có vòng đời độc lập.

Ví dụ:

- Payment gateway.
- Email và SMS provider.
- Identity provider.
- Dịch vụ bản đồ hoặc địa chỉ.
- API đối tác.
- DNS, CDN hoặc object storage.
- Database hoặc broker dùng chung.
- Dịch vụ AI hoặc tìm kiếm.

Dependency có thể thay đổi dữ liệu, latency, quota, schema hoặc trạng thái mà test không dự đoán được.

### 12.1. Các rủi ro

- Dịch vụ không sẵn sàng.
- Response thay đổi.
- Rate limit.
- Credentials hết hạn.
- Dữ liệu sandbox bị chia sẻ.
- Network chậm.
- Test tạo giao dịch hoặc gửi thông báo thật.
- Dịch vụ bên ngoài cập nhật phiên bản.
- Chi phí phát sinh.
- Test bị ảnh hưởng bởi test khác.

Cần phân loại dependency theo mức quan trọng và quyết định dùng fake, mock, sandbox hay hệ thống thật.

## 13. Test Double: Dummy, Stub, Spy, Mock và Fake

Test double là đối tượng thay thế dependency thật trong test. Các loại phổ biến:

| Loại | Mục đích | Ví dụ |
|---|---|---|
| Dummy | Được truyền vào nhưng không dùng | Object placeholder cho tham số bắt buộc |
| Stub | Trả kết quả đã định trước | Payment API luôn trả approved |
| Spy | Ghi nhận cách được gọi | Kiểm tra email sender nhận đúng recipient |
| Mock | Đặt kỳ vọng về tương tác | Xác minh adapter gọi endpoint và truyền header |
| Fake | Triển khai đơn giản nhưng có hành vi | In-memory repository có unique constraint cơ bản |

Tên gọi đôi khi được dùng khác nhau giữa framework. Điều quan trọng là hiểu test double thay thế điều gì và bằng chứng nó cung cấp.

### 13.1. Khi nào dùng stub?

Dùng stub khi test cần một response xác định từ dependency để kiểm tra logic phía caller.

Ví dụ, service tính tổng đơn hàng nhận kết quả xác minh coupon từ stub:

- Coupon hợp lệ: trả discount.
- Coupon hết hạn: trả expired.
- Provider timeout: ném lỗi timeout.

Test có thể tập trung vào logic xử lý từng response.

### 13.2. Khi nào dùng mock hoặc spy?

Dùng mock hoặc spy khi hành vi tương tác là một phần của hợp đồng cần kiểm tra:

- Gửi đúng idempotency key.
- Gọi provider đúng một lần.
- Không gọi email khi giao dịch thất bại.
- Gửi đúng correlation ID.
- Không retry lỗi validation.

Không nên kiểm tra quá nhiều chi tiết nội bộ như thứ tự gọi helper private nếu chúng không phải hành vi hợp đồng. Mock quá chặt khiến test dễ hỏng khi refactor dù chức năng vẫn đúng.

### 13.3. Khi nào dùng fake?

Fake phù hợp khi cần hành vi gần thực tế hơn stub nhưng không cần hạ tầng thật.

Ví dụ, fake repository có thể lưu object trong bộ nhớ và mô phỏng:

- Insert.
- Update.
- Query.
- Unique constraint.
- Transaction ở phạm vi đơn giản.
- Version hoặc optimistic lock.

Fake phải được kiểm chứng với implementation thật ở những semantics quan trọng. Một fake quá đơn giản có thể che lỗi do database transaction, collation hoặc isolation.

### 13.4. Không để mock trở thành oracle duy nhất

Nếu test chỉ xác minh mock được gọi đúng, nó không chứng minh API thật hoặc database thật có cùng hành vi. Cần có contract hoặc integration test cho ranh giới quan trọng.

## 14. Chọn mức kiểm thử cho dependency

Có thể chia test thành các mức:

| Mức | Dependency | Mục tiêu |
|---|---|---|
| Unit | Mock, stub hoặc fake | Kiểm tra logic nội bộ nhanh và xác định |
| Component | Fake hoặc service local | Kiểm tra một thành phần cùng dependency gần |
| Contract | Provider hoặc consumer contract | Kiểm tra schema và semantics giao tiếp |
| Integration | Database, broker hoặc sandbox thật | Kiểm tra protocol và cấu hình thực |
| End-to-end | Hệ thống tích hợp đại diện | Kiểm tra luồng nghiệp vụ xuyên nhiều thành phần |
| Resilience | Dependency thật hoặc fault proxy | Kiểm tra timeout, failover và phục hồi |

Không cần mọi test đều gọi dependency thật. Nhưng mỗi dependency quan trọng cần có bằng chứng tích hợp ở một cấp phù hợp.

### 14.1. Test kim tự tháp và tốc độ phản hồi

Một bộ test có thể gồm nhiều unit test, ít hơn component/integration test và một số lượng nhỏ end-to-end test. Mục tiêu là nhận phản hồi nhanh cho lỗi logic và vẫn có đủ test xác minh tích hợp thật.

Tỷ lệ cụ thể phụ thuộc kiến trúc. Không nên áp dụng một tỷ lệ cứng nếu hệ thống có nhiều giao thức hoặc workflow phân tán.

### 14.2. Ranh giới cần test thật

Ưu tiên integration test thật cho:

- Serialization và deserialization.
- HTTP headers, authentication và status code.
- Transaction và isolation.
- Database constraint.
- Broker acknowledgment và delivery semantics.
- TLS và certificate.
- Provider-specific signature.
- Retry semantics.
- Webhook verification.

Các chi tiết này thường khác nhau giữa fake và implementation thật.

## 15. Contract Testing cho API bên ngoài

Contract testing xác minh consumer và provider thống nhất về request, response và các quy tắc giao tiếp.

Một contract có thể mô tả:

- Method và endpoint.
- Headers.
- Authentication.
- Request schema.
- Response schema.
- Status code.
- Error format.
- Required, optional và nullable.
- Idempotency.
- Pagination.
- Rate limit hoặc retry header.
- Webhook signature.

### 15.1. Consumer contract

Consumer xác định những gì nó cần từ provider và cách nó xử lý response. Contract test có thể xác minh:

- Request có đúng field và header không?
- Consumer xử lý response thành công ra sao?
- Consumer xử lý lỗi đã biết thế nào?
- Consumer có phụ thuộc vào field không được cam kết không?
- Consumer có chấp nhận field mới theo chính sách không?

### 15.2. Provider verification

Provider kiểm tra các contract được consumer công bố. Nếu provider thay đổi schema hoặc semantics, test có thể phát hiện trước khi deploy.

Contract test không chứng minh provider luôn sẵn sàng hoặc có hiệu năng đúng. Cần test reliability và performance riêng.

### 15.3. Contract versioning

Lưu contract cùng phiên bản hoặc revision. Khi API thay đổi:

- Xác định thay đổi tương thích hay phá vỡ.
- Chạy lại consumer contract.
- Kiểm tra provider mới với contract đang được hỗ trợ.
- Quản lý thời gian loại bỏ version cũ.
- Không tự cập nhật snapshot contract để làm test Pass nếu chưa xác minh thay đổi là đúng.

## 16. Sandbox và môi trường thử nghiệm của nhà cung cấp

Sandbox là môi trường thử nghiệm do provider cung cấp hoặc được cấu hình để mô phỏng dịch vụ thật. Nó cho phép kiểm tra giao thức và luồng tích hợp mà không tạo tác động production.

### 16.1. Ưu điểm và giới hạn

Ưu điểm:

- Có thể kiểm tra request/response thật theo API của provider.
- Không tạo giao dịch tài chính thật nếu sandbox được thiết kế đúng.
- Có thể mô phỏng một số trạng thái như approved, declined hoặc pending.
- Hỗ trợ kiểm tra authentication và webhook.

Giới hạn:

- Không nhất thiết có latency hoặc availability giống production.
- Dữ liệu có thể được reset.
- Một số lỗi hiếm không mô phỏng được.
- Quota có thể thấp.
- Webhook có thể bị trễ.
- Version hoặc cấu hình có thể khác production.

Không dùng kết quả sandbox để khẳng định availability production.

### 16.2. Dữ liệu sandbox

Mỗi test nên tạo dữ liệu có thể nhận diện:

- External reference riêng.
- Test account hoặc merchant.
- Correlation ID.
- Idempotency key.
- Prefix định danh trong metadata nếu provider cho phép.
- Thời điểm tạo và trạng thái cleanup.

Tránh dùng một tài nguyên sandbox chung cho nhiều test song song nếu các test có thể ghi đè hoặc xóa dữ liệu của nhau.

### 16.3. Mô phỏng trạng thái provider

Nếu sandbox hỗ trợ test card hoặc trigger đặc biệt, ghi rõ input nào tạo trạng thái nào. Không mã hóa logic provider vào test bằng những giả định không có trong tài liệu chính thức.

Nếu cần kiểm tra lỗi không có trong sandbox, dùng fake hoặc fault proxy ở cấp phù hợp và bổ sung test contract cho giao thức thật.

## 17. Service Virtualization và mô phỏng dependency

Service virtualization tạo một dịch vụ mô phỏng dependency với hành vi có thể điều khiển. Nó hữu ích khi provider không có sandbox, khó truy cập hoặc không thể tạo lỗi hiếm.

Có thể mô phỏng:

- Response thành công.
- Validation error.
- Authentication failure.
- Rate limit.
- Timeout.
- Connection reset.
- Response chậm.
- Payload sai schema.
- Webhook lặp.
- Webhook đến sai thứ tự.
- Provider trả pending rồi sau đó completed.

### 17.1. Mô phỏng latency và lỗi

Một virtual service có thể cho phép cấu hình:

| Chế độ | Hành vi |
|---|---|
| Normal | Trả response theo hợp đồng |
| Slow | Trả sau độ trễ được chỉ định |
| Timeout | Không trả trong deadline |
| Connection reset | Đóng kết nối bất ngờ |
| Rate limited | Trả 429 cùng thông tin retry nếu có |
| Invalid payload | Trả JSON sai hoặc thiếu field |
| Duplicate callback | Gửi cùng webhook nhiều lần |
| Out-of-order | Gửi event theo thứ tự khác |

Test cần xác minh ứng dụng phản ứng đúng với từng trường hợp.

### 17.2. Virtual service không thay thế contract test

Một mô phỏng có thể sai so với provider thật. Cần có một tập contract/integration test kiểm tra request, response và authentication với provider hoặc sandbox thực.

Cập nhật virtual service cần được review như code. Không thay response để làm test Pass khi chưa có bằng chứng provider thực sự có semantics đó.

## 18. Quản lý credentials, quota và chi phí

Test gọi dịch vụ ngoài có thể dùng credentials, quota hoặc phát sinh chi phí. Cần thiết kế để kiểm soát phạm vi.

### 18.1. Credentials

- Dùng secret manager hoặc cơ chế CI được phê duyệt.
- Không ghi token vào log.
- Không commit secret vào repository.
- Tách credentials test và production.
- Giới hạn quyền của test account.
- Có quy trình rotate và revoke.
- Xác minh credentials hết hạn hoặc thiếu quyền được xử lý đúng.

### 18.2. Rate limit và quota

Test cần biết:

- Quota theo account, IP hoặc endpoint.
- Header báo giới hạn và thời gian reset.
- Retry-After nếu provider trả.
- Hành vi khi quota cạn.
- Ảnh hưởng của test chạy song song.
- Chiến lược tránh gọi provider không cần thiết.

Không chạy stress test lên provider thật nếu chưa có môi trường và giới hạn được phê duyệt. Dùng virtual service hoặc sandbox cho tải lớn khi phù hợp.

### 18.3. Chi phí

Với API tính phí theo request, token, dung lượng hoặc giao dịch:

- Ước tính chi phí trước khi chạy suite.
- Dùng test account có quota giới hạn.
- Cache response chỉ khi mục tiêu test cho phép.
- Tách smoke test nhỏ khỏi suite chạy thường xuyên.
- Ghi lại số request và usage.
- Có ngưỡng dừng nếu vượt budget.

Không để retry vô hạn tạo chi phí ngoài dự kiến.

## 19. Test data và cleanup khi có dependency ngoài

Dữ liệu thử nghiệm có thể tồn tại ngoài môi trường local: sandbox payment, tài khoản email, webhook, object storage hoặc database dùng chung.

### 19.1. Tạo dữ liệu cô lập

Mỗi test nên có namespace hoặc khóa riêng:

- Tenant riêng.
- Prefix ID riêng.
- Correlation ID riêng.
- External reference duy nhất.
- Test run ID.
- Partition hoặc topic test nếu phù hợp.

Nếu provider không hỗ trợ namespace, cần dùng tài khoản hoặc tài nguyên được chia riêng.

### 19.2. Cleanup an toàn

Cleanup cần:

- Chỉ xóa dữ liệu do test tạo.
- Chạy ngay cả khi assertion thất bại.
- Có thể retry nếu cleanup bị gián đoạn.
- Không xóa tài nguyên của test khác.
- Ghi nhận lỗi cleanup.
- Có TTL hoặc quy trình dọn dữ liệu mồ côi.

Không dùng truy vấn xóa rộng như “xóa mọi dữ liệu test” trên account dùng chung nếu không có điều kiện lọc đủ chặt.

### 19.3. Test song song

Khi test chạy đồng thời:

- Fixture không chia sẻ mutable state ngoài ý muốn.
- Port và tên resource không xung đột.
- Queue và webhook được định tuyến theo test run.
- Cleanup không chạy trước khi test khác hoàn tất.
- Test không phụ thuộc thứ tự chạy.
- Test có thể chạy lại độc lập.

## 20. Kiểm tra webhook và callback bên ngoài

Webhook thường được provider gửi bất đồng bộ. Chúng có thể đến trễ, lặp, sai thứ tự hoặc không đến.

### 20.1. Các tình huống cần kiểm tra

- Webhook hợp lệ với chữ ký đúng.
- Chữ ký sai.
- Timestamp quá cũ hoặc nằm ngoài tolerance.
- Cùng event ID được gửi nhiều lần.
- Event đến trước response đồng bộ.
- Event đến sau khi client timeout.
- Event đến sai thứ tự.
- Endpoint tạm thời không sẵn sàng.
- Provider retry nhiều lần.
- Payload có field mới hoặc field không biết.

### 20.2. Idempotency của consumer

Nếu provider gửi lại cùng event, ứng dụng không được áp dụng tác động nghiệp vụ nhiều lần ngoài hợp đồng.

Test cần xác minh:

- Event ID được lưu hoặc nhận diện.
- Duplicate không tạo duplicate transaction.
- Response HTTP cho provider đúng chính sách.
- Event lỗi có thể retry hoặc dead-letter.
- Event đến sai thứ tự không làm trạng thái lùi trái quy tắc.

### 20.3. Test webhook thật và giả lập

Có thể dùng sandbox để kiểm tra chữ ký, giao thức và luồng provider. Dùng virtual service để mô phỏng duplicate, delay và lỗi hiếm. Hai loại test cung cấp bằng chứng khác nhau và nên được truy vết riêng.

## 21. Kiểm tra DNS, TLS và chứng thư

Dependency bên ngoài còn phụ thuộc DNS và TLS. Một mock HTTP ở tầng application không kiểm tra được các vấn đề này.

### 21.1. DNS

Tình huống:

- DNS phân giải thành công.
- DNS timeout.
- NXDOMAIN.
- Record thay đổi.
- Cache DNS còn giữ địa chỉ cũ.
- Nhiều địa chỉ trả về.
- Resolver không sẵn sàng.

Test cần xác minh client retry hoặc chuyển địa chỉ theo chính sách, không giữ connection lỗi vô hạn.

### 21.2. TLS và certificate

Tình huống:

- Certificate hợp lệ.
- Certificate hết hạn.
- Hostname không khớp.
- Certificate chain không tin cậy.
- CA bundle thiếu hoặc hết hạn.
- Certificate rotation.
- Mutual TLS thiếu hoặc sai client certificate.

Không tắt certificate verification để làm test Pass. Test phải xác minh lỗi TLS được phát hiện và ghi nhận an toàn.

### 21.3. Certificate rotation

Khi provider đổi certificate, client có thể cần reload trust store hoặc connection mới. Test nên kiểm tra:

- Certificate mới được chấp nhận theo trust policy.
- Certificate cũ được loại bỏ đúng thời điểm.
- Connection pool cũ được xử lý.
- Rotation không làm lộ private key hoặc secret.
- Lỗi certificate được cảnh báo rõ.

## 22. Kiểm soát cấu hình và môi trường chạy

Một test phụ thuộc vào biến môi trường hoặc cấu hình mặc định có thể chạy khác nhau trên local và CI.

Cần quản lý:

- Environment variables.
- Timezone.
- Locale.
- Encoding.
- Random seed.
- Endpoint dependency.
- Feature flags.
- Credentials.
- Timeout và retry.
- Version runtime và thư viện.
- Database schema version.
- Test data version.

### 22.1. Fail fast khi thiếu cấu hình

Nếu test tích hợp yêu cầu sandbox URL hoặc credential mà không có, nên báo trạng thái cấu hình thiếu rõ ràng. Không âm thầm chuyển sang production endpoint hoặc bỏ qua assertion.

Có thể phân loại:

- **Required:** thiếu thì test Blocked.
- **Optional:** thiếu thì bỏ qua test có thông báo.
- **Defaulted:** dùng default đã công bố.
- **Secret:** lấy từ secret manager, không in giá trị.

### 22.2. Cấu hình phải được ghi nhận

Report có thể lưu tên profile, endpoint dạng không nhạy cảm, version và feature flags. Không ghi token, password hoặc dữ liệu bí mật.

Cùng một test cần biết đang chạy với provider sandbox nào, schema version nào và timezone nào để tái hiện.

### 22.3. Environment parity

Local, CI, staging và production không nhất thiết giống hệt nhau, nhưng khác biệt có thể ảnh hưởng kết quả. Ghi nhận:

- Runtime version.
- Operating system.
- Database engine/version.
- Browser/driver nếu có.
- Network route.
- Resource limits.
- Timezone và locale.
- Dependency version.

Nếu test chỉ chạy Pass trên máy cá nhân, cần kiểm tra khác biệt môi trường thay vì chỉ tăng retry.

## 23. Thiết kế test matrix cho thời gian, randomness và dependency

Có thể lập ma trận theo yếu tố và hành vi cần xác minh:

| Yếu tố | Trường hợp chuẩn | Trường hợp biên/lỗi | Oracle |
|---|---|---|---|
| Clock | Thời điểm hiện tại hợp lệ | Trước, đúng và sau expiry | Trạng thái theo boundary |
| Timezone | UTC hoặc timezone cấu hình | Offset khác, DST, nửa đêm | Instant và ngày lịch đúng |
| Timer | Callback đúng deadline | Cancel, callback trùng, timer chậm | Số lần và thời điểm callback |
| Polling | Điều kiện xuất hiện sớm | Không hội tụ trước deadline | Dừng đúng hạn, có chẩn đoán |
| Seed | Seed cố định | Seed gây lỗi được replay | Kết quả tái hiện |
| Generator | Dữ liệu hợp lệ | Null, empty, boundary, malformed | Property và validation |
| Fuzzing | Input corpus hợp lệ | Mutation, input sâu hoặc lớn | Không crash, invariant giữ |
| API dependency | Response thành công | Timeout, 429, 5xx, schema lỗi | Retry, error mapping và state |
| Webhook | Event hợp lệ | Duplicate, delay, out-of-order | Idempotency và state transition |
| TLS/DNS | Kết nối hợp lệ | Certificate/DNS lỗi | Fail closed và cảnh báo |
| Cleanup | Xóa tài nguyên test | Cleanup thất bại | Không ảnh hưởng test khác |

Không cần chạy toàn bộ tích Descartes. Chọn tổ hợp theo rủi ro, dependency và loại test.

## 24. Ví dụ thực hành: kiểm thử token hết hạn

Giả sử token có lifetime 15 phút và được coi là hết hạn khi now lớn hơn hoặc bằng expiresAt. Ứng dụng dùng clock abstraction.

### 24.1. Thiết kế test

| Test ID | Thời gian kiểm thử | Kỳ vọng |
|---|---|---|
| TC-TIME-01 | Tại thời điểm phát hành | Token hợp lệ |
| TC-TIME-02 | Trước expiresAt một đơn vị precision | Token hợp lệ |
| TC-TIME-03 | Đúng expiresAt | Token hết hạn |
| TC-TIME-04 | Sau expiresAt | Token hết hạn |
| TC-TIME-05 | Đồng hồ client chậm | Server áp dụng nguồn thời gian có thẩm quyền |
| TC-TIME-06 | Đồng hồ client nhanh | Không tự gia hạn token |
| TC-TIME-07 | Timezone máy chạy thay đổi | Kết quả expiry không đổi |
| TC-TIME-08 | Clock bị điều chỉnh khi đo timeout | Duration dùng monotonic clock |

### 24.2. Test case chi tiết

**TC-TIME-03 — Token hết hạn đúng tại boundary**

- **Requirement ID:** AUTH-TOKEN-EXPIRY-01.
- **Mục tiêu:** Xác minh token không còn hợp lệ khi now bằng expiresAt.
- **Tiền điều kiện:** Token được phát hành với lifetime 15 phút; clock service có thể điều khiển.
- **Input:** Instant phát hành T0; expiresAt = T0 + 15 phút.
- **Bước thực hiện:** Đặt fake clock tại expiresAt; gửi request dùng token.
- **Kết quả mong đợi:** Request bị từ chối theo error contract của token hết hạn.
- **Assertion:** Token không được chấp nhận; không có tác động nghiệp vụ; log không ghi token thô.
- **Bằng chứng:** T0, expiresAt, now, response code và correlation ID.

Không cần sleep 15 phút. Nếu precision của token là giây, boundary cần được kiểm tra ở precision đó.

## 25. Ví dụ thực hành: random test cho tính toán giảm giá

Giả sử hàm tính discount nhận subtotal, discount rate và giới hạn giảm tối đa.

Các property:

- Discount không âm.
- Discount không vượt subtotal.
- Discount không vượt maxDiscount.
- Total không âm.
- Nếu rate bằng 0, discount bằng 0.
- Với cùng input, kết quả phải giống nhau nếu hàm deterministic.
- Làm tròn tuân theo currency policy.

### 25.1. Generator

Tạo dữ liệu có phân bố:

- Subtotal bằng 0.
- Subtotal sát ngưỡng.
- Subtotal lớn.
- Rate bằng 0.
- Rate ở biên hợp lệ.
- Rate ngoài miền.
- Max discount bằng 0.
- Max discount nhỏ hơn subtotal.
- Giá trị decimal với scale khác nhau.
- Mã tiền tệ được hỗ trợ và không hỗ trợ.

Không chỉ random số thực tùy ý. Generator cần tạo decimal theo scale và miền của nghiệp vụ.

### 25.2. Khi test thất bại

Lưu:

- Seed.
- Input đã sinh.
- Input sau shrinking.
- Currency và rounding mode.
- Phiên bản code.
- Expected property.
- Actual result.

Chuyển input tối giản thành regression fixture để lỗi không phụ thuộc vào việc generator tình cờ chọn lại seed đó.

## 26. Ví dụ thực hành: payment provider timeout và webhook trùng

Giả sử ứng dụng tạo payment intent qua provider. Provider có thể đã nhận yêu cầu nhưng response bị timeout. Sau đó webhook báo payment succeeded, và provider có thể gửi lại webhook.

### 26.1. Hợp đồng

- Mỗi payment intent có idempotency key.
- Timeout không được tự coi là payment thất bại chắc chắn.
- Có API hoặc quy trình tra cứu trạng thái.
- Webhook được xác minh chữ ký.
- Event ID được xử lý idempotent.
- Một payment logic chỉ tạo một giao dịch nội bộ.
- Không gửi xác nhận thanh toán trước khi trạng thái được xác minh.

### 26.2. Test matrix

| Test ID | Điều kiện | Kỳ vọng |
|---|---|---|
| TC-PAY-01 | Provider trả approved | Payment chuyển trạng thái đúng |
| TC-PAY-02 | Provider timeout trước khi xử lý | Request có thể retry theo chính sách |
| TC-PAY-03 | Provider commit nhưng response mất | Tra cứu trạng thái; retry không tạo payment mới |
| TC-PAY-04 | Webhook succeeded đến | Cập nhật trạng thái một lần |
| TC-PAY-05 | Cùng webhook gửi hai lần | Không duplicate ledger hoặc notification |
| TC-PAY-06 | Webhook chữ ký sai | Từ chối và không đổi trạng thái |
| TC-PAY-07 | Webhook đến trước response đồng bộ | State machine xử lý không bị lùi |
| TC-PAY-08 | Provider trả 429 | Tuân thủ retry policy và Retry-After |

### 26.3. Chọn dependency cho từng test

- Unit test payment orchestration: fake provider.
- Test adapter HTTP: mock server hoặc contract test.
- Test chữ ký webhook: fixture chữ ký đã biết và sandbox.
- Test giao dịch sandbox: provider sandbox.
- Test timeout sau commit: virtual service hoặc fault proxy.
- Test availability provider: monitoring hoặc resilience test riêng, không dùng unit test.

### 26.4. Test case chi tiết

**TC-PAY-05 — Webhook trùng không tạo giao dịch nội bộ trùng**

- **Requirement ID:** PAY-WEBHOOK-IDEMPOTENCY-01.
- **Tiền điều kiện:** Payment intent tồn tại; webhook event hợp lệ có event ID ổn định.
- **Bước thực hiện:** Gửi webhook succeeded lần đầu; xác minh trạng thái payment và ledger; gửi lại cùng event ID; đọc lại trạng thái.
- **Kết quả mong đợi:** Payment vẫn ở trạng thái succeeded; ledger chỉ có một tác động logic; notification không gửi trùng ngoài chính sách.
- **Assertion:** Event ID đã xử lý được nhận diện; không tạo transaction mới; response cho provider tuân theo contract.
- **Bằng chứng:** Event ID, payment ID, ledger ID, notification ID và audit log.

## 27. Lưu bằng chứng và tái hiện lỗi

Khi test thất bại, cần có đủ dữ liệu để chạy lại hoặc hiểu vì sao không thể tái hiện.

### 27.1. Thông tin cần lưu

- Test ID và run ID.
- Commit hoặc build version.
- Runtime và dependency version.
- Environment profile.
- Timezone và locale.
- Clock instant hoặc timeline.
- Random seed và generator version.
- Input ban đầu và input đã shrink.
- Dependency endpoint hoặc sandbox profile.
- Request/response đã loại bỏ secret.
- Correlation ID.
- Trace và log liên quan.
- Timeout, retry và fault configuration.
- Trạng thái dữ liệu trước/sau.
- Kết quả cleanup.

### 27.2. Không ghi bí mật vào report

Không lưu:

- Password.
- Access token.
- Private key.
- Session cookie.
- Thông tin thẻ thật.
- Dữ liệu cá nhân không cần thiết.
- Header xác thực nguyên văn.

Có thể lưu tên secret reference, phiên bản credential hoặc trạng thái credential hợp lệ mà không lưu giá trị bí mật.

### 27.3. Replay

Replay cần tái tạo càng nhiều điều kiện càng tốt:

- Cùng seed.
- Cùng input.
- Cùng clock timeline.
- Cùng version contract.
- Cùng loại dependency response.
- Cùng thứ tự thao tác nếu lịch có thể điều khiển.

Nếu dependency thật không thể replay, dùng recorded response hoặc virtual service cho phần phân tích, rồi xác minh lại với sandbox khi cần.

## 28. Quản lý flaky test

Khi test không ổn định, không nên chỉ tăng retry hoặc đánh dấu quarantine vĩnh viễn.

### 28.1. Quy trình điều tra

1. Thu thập run ID và môi trường.
2. So sánh các lần Pass và Fail.
3. Kiểm tra timezone, clock, seed và dependency.
4. Kiểm tra dữ liệu chia sẻ và test chạy song song.
5. Xác định failure có tái hiện với seed hoặc trace cũ không.
6. Kiểm tra timeout và polling.
7. Kiểm tra cleanup và thứ tự setup/teardown.
8. Phân loại lỗi test, môi trường hoặc sản phẩm.
9. Sửa nguyên nhân và thêm regression.
10. Theo dõi độ ổn định sau sửa.

### 28.2. Retry test có thể che lỗi

Nếu test fail một lần rồi Pass khi retry, không nên tự động kết luận test flaky. Có thể hệ thống có race condition hoặc lỗi phụ thuộc tải.

Report cần lưu lần chạy đầu và các lần retry. Retry chỉ giúp thu thập thêm bằng chứng; không biến một lần Fail thành Pass nếu yêu cầu nghiệm thu cần mọi lần chạy đều đạt.

### 28.3. Quarantine có thời hạn

Nếu cần đưa test không ổn định ra khỏi blocking suite:

- Ghi nguyên nhân đã biết hoặc giả thuyết.
- Tạo issue theo dõi.
- Gán owner.
- Đặt thời hạn xem xét.
- Giữ test trong một suite riêng nếu có giá trị.
- Không xóa lịch sử Fail.
- Đặt điều kiện đưa test trở lại.

Quarantine không được trở thành nơi chứa mọi test khó sửa.

## 29. Quy trình thiết kế test có kiểm soát

Có thể áp dụng quy trình sau:

1. **Xác định mục tiêu:** test đang xác minh quy tắc thời gian, randomness hay tích hợp dependency?
2. **Liệt kê nguồn biến thiên:** clock, timezone, seed, scheduler, network hoặc provider.
3. **Chọn ranh giới kiểm soát:** inject, fake, virtualize, sandbox hoặc dùng thật.
4. **Định nghĩa oracle:** expected value, property, contract hoặc invariant.
5. **Xác định điều kiện tái hiện:** seed, clock instant, input và dependency response.
6. **Thiết kế boundary:** trước, tại, sau deadline; null, empty, malformed; timeout và retry.
7. **Tạo dữ liệu:** fixture cố định và generator có ràng buộc.
8. **Điều khiển bất đồng bộ:** virtual time, barrier hoặc polling theo deadline.
9. **Cô lập dependency:** test double, sandbox hoặc service virtualization.
10. **Thiết lập giới hạn:** timeout, quota, chi phí, kích thước input và cleanup.
11. **Thu thập bằng chứng:** seed, timeline, request/response, trace và trạng thái.
12. **Replay lỗi:** tái hiện bằng cấu hình đã lưu.
13. **Tạo regression:** giữ input hoặc lịch gây lỗi.
14. **Đánh giá giới hạn:** nêu phần nào đã dùng fake và phần nào đã xác minh với hệ thống thật.

### 29.1. Mẫu test case

| Trường | Nội dung |
|---|---|
| Test ID | Mã test |
| Requirement ID | Yêu cầu nguồn |
| Test level | Unit, component, contract, integration hoặc E2E |
| Variable source | Clock, seed hoặc dependency |
| Control method | Fake clock, fixed seed, sandbox hoặc virtual service |
| Initial state | Trạng thái ban đầu |
| Input | Payload và dữ liệu |
| Timeline | Các mốc thời gian nếu có |
| Random seed | Seed và generator version |
| Dependency behavior | Response hoặc fault profile |
| Expected outcome | Giá trị, property hoặc tập kết quả |
| Timeout / retry | Deadline và chính sách |
| Cleanup | Tài nguyên cần dọn |
| Evidence | Run ID, trace, seed và report |

## 30. Checklist nghiệm thu

- Nguồn thời gian của test đã được xác định chưa?
- Code có inject clock thay vì gọi system clock rải rác không?
- Wall clock và monotonic clock có được dùng đúng mục đích không?
- Boundary trước, tại và sau expiry đã được kiểm tra chưa?
- Timezone, locale, ngày lịch và DST đã được xét chưa?
- Timer và scheduler có thể điều khiển được không?
- Polling có deadline và điều kiện dừng rõ không?
- Eventual consistency có SLA hội tụ để xác minh không?
- Random seed và generator version có được lưu không?
- Input gây lỗi có được shrink và giữ lại không?
- Property có xuất phát từ hợp đồng không?
- Fuzzing có giới hạn tài nguyên và oracle không?
- Randomness bảo mật có được tách khỏi PRNG test không?
- Dependency nào được fake, mock, sandbox hoặc gọi thật đã rõ chưa?
- Contract test có bảo vệ giao thức quan trọng không?
- Sandbox có khác biệt nào so với production cần ghi nhận không?
- Credentials và quota có được quản lý an toàn không?
- Webhook duplicate, delay và out-of-order đã được kiểm tra chưa?
- DNS và TLS có được kiểm tra ở cấp phù hợp không?
- Test data có namespace và cleanup an toàn không?
- Test song song có chia sẻ mutable state không?
- Timeout và retry có thể tạo request hoặc chi phí lặp không?
- Flaky test có lưu bằng chứng và có owner xử lý không?
- Report có đủ thông tin để replay lỗi không?
- Giới hạn của fake và sandbox có được nêu rõ không?

## Kết luận

Thiết kế test automation ổn định cần kiểm soát có chủ đích thời gian, randomness và dependency bên ngoài. Clock abstraction và virtual time giúp kiểm tra boundary mà không phải chờ; seed, generator và shrinking giúp tái hiện đầu vào ngẫu nhiên; test double, contract test, sandbox và service virtualization giúp chọn đúng mức xác minh tích hợp. Các test dùng hệ thống thật vẫn cần thiết ở những ranh giới quan trọng, nhưng phải có quota, credentials, dữ liệu và cleanup được quản lý. Khi lưu clock timeline, seed, dependency profile và trace, nhóm có thể tái hiện lỗi, phân biệt flaky test với lỗi sản phẩm và duy trì niềm tin vào kết quả tự động hóa.
