# Quản lý seed, timeout và mức song song như tham số có thể truy vết

Một đợt kiểm thử có thể cho kết quả khác nhau dù mã nguồn không đổi vì dữ liệu khởi tạo khác, bộ sinh dữ liệu ngẫu nhiên dùng seed khác, thời gian chờ không phù hợp hoặc số lượng test chạy đồng thời thay đổi. Seed, timeout và mức song song vì vậy cần được xem là tham số của lần chạy, có giá trị hiệu lực, nguồn gốc, giới hạn và bằng chứng đi kèm.

Quản lý tốt ba nhóm tham số này giúp nhóm tái lập lỗi, phân biệt defect sản phẩm với vấn đề dữ liệu hoặc tài nguyên, kiểm soát thời gian pipeline và giảm flaky test. Mục tiêu không phải là cố định mọi thứ trong mọi hoàn cảnh. Mục tiêu là biết lần chạy đã sử dụng điều kiện nào, hiểu vì sao chúng được chọn và có thể tái tạo điều kiện đó khi cần.

## 1. Ba nhóm tham số và vai trò trong vận hành kiểm thử

### 1.1. Seed: xác định dữ liệu hoặc chuỗi ngẫu nhiên

Từ seed có thể được dùng theo hai nghĩa cần phân biệt:

- **Seed dữ liệu:** mã hoặc phiên bản dùng để tạo trạng thái ban đầu của database, fixture, tenant hoặc tập dữ liệu kiểm thử.
- **Seed ngẫu nhiên:** giá trị khởi tạo bộ sinh số giả ngẫu nhiên (PRNG) để một chuỗi dữ liệu hoặc lựa chọn ngẫu nhiên có thể được tái tạo.

Hai loại seed có liên quan nhưng không thay thế nhau. Một lần chạy có thể dùng cùng dataset seed nhưng random seed khác để tạo nhiều biến thể đầu vào. Ngược lại, cùng random seed nhưng dataset ban đầu khác vẫn có thể tạo ra kết quả khác.

### 1.2. Timeout: giới hạn thời gian cho một công việc

Timeout quy định thời gian tối đa mà một thao tác hoặc giai đoạn được phép chờ. Các timeout có thể áp dụng cho kết nối, request, bước thao tác, test case, setup, teardown, thu thập artifact hoặc toàn bộ job.

Timeout quá ngắn tạo lỗi giả khi hệ thống chỉ đang chậm; timeout quá dài làm pipeline bị treo lâu, che khuất vấn đề và giữ tài nguyên không cần thiết. Mỗi timeout cần có phạm vi, đơn vị, giá trị, lý do và hành vi khi hết hạn.

### 1.3. Mức song song: số công việc được thực hiện đồng thời

Mức song song có thể là số worker, process, thread, browser session, shard hoặc request đồng thời. Tăng song song thường rút ngắn thời gian hoàn tất, nhưng cũng tăng mức cạnh tranh tài nguyên, tải lên dịch vụ phụ thuộc và nguy cơ xung đột dữ liệu.

Một cấu hình có 8 worker không nhất thiết đồng nghĩa chỉ có 8 request đang chạy. Một test có thể mở nhiều request hoặc nhiều browser context. Vì vậy cần phân biệt số test worker với giới hạn đồng thời ở các tài nguyên bên dưới.

### 1.4. Vì sao phải ghi nhận cả ba?

Ba nhóm tham số tương tác với nhau. Cùng random seed nhưng thứ tự thực thi khác do song song có thể làm test phụ thuộc trạng thái chia sẻ cho kết quả khác. Timeout 30 giây có thể đủ với một worker nhưng không đủ khi 12 worker cùng tranh database. Dataset seed giống nhau không bảo đảm dữ liệu được cô lập nếu nhiều test cùng cập nhật một bản ghi.

Do đó, hồ sơ một lần chạy cần ghi ít nhất:

- Seed dữ liệu và phiên bản quy trình tạo dữ liệu.
- Random seed, thuật toán PRNG và phiên bản thư viện nếu có dùng.
- Timeout theo từng phạm vi và deadline tổng thể.
- Số worker, số shard, giới hạn đồng thời và cách phân phối test.
- Phiên bản mã nguồn, test suite, runtime và môi trường.
- Run ID, attempt ID và kết quả của từng lần thử.

## 2. Thiết kế seed dữ liệu có thể tái lập

Seed dữ liệu mô tả cách tạo hoặc khôi phục trạng thái đầu vào. Một seed hữu ích phải dẫn đến một trạng thái dữ liệu có thể nhận diện, kiểm tra và tái tạo.

### 2.1. Phân biệt seed, fixture và snapshot

Các khái niệm này thường bị dùng lẫn:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Seed ID | Định danh bộ dữ liệu hoặc lần khởi tạo. | checkout-smoke-v4 |
| Seed script revision | Phiên bản logic tạo dữ liệu. | commit hoặc version của script |
| Fixture | Các bản ghi hoặc file đầu vào có cấu trúc xác định. | Khách hàng, sản phẩm, đơn hàng mẫu |
| Snapshot | Ảnh chụp trạng thái tại một thời điểm. | Database snapshot đã làm sạch |
| Migration/schema revision | Phiên bản cấu trúc dữ liệu. | schema revision của dịch vụ |
| Run namespace | Phạm vi dữ liệu riêng cho một lần chạy. | qa-run-8421 |

Seed ID chỉ là nhãn. Để tái lập, cần biết script hoặc fixture revision, schema tương thích, các tham số tạo dữ liệu và cách áp dụng seed. Snapshot có thể khôi phục nhanh, nhưng cần biết nó được tạo từ phiên bản nào và có chứa dữ liệu nhạy cảm hay không.

### 2.2. Ưu tiên dữ liệu tổng hợp và có nguồn gốc rõ

Dùng dữ liệu tổng hợp hoặc fixture được kiểm soát trong repository khi có thể. Mỗi bộ dữ liệu nên có:

- Mục đích và phạm vi test.
- Seed ID và phiên bản.
- Schema hoặc migration revision tương thích.
- Các bước khởi tạo và xác minh.
- Điều kiện cleanup hoặc reset.
- Quy tắc cô lập giữa các lần chạy.
- Owner chịu trách nhiệm cập nhật.

Không sao chép dữ liệu production vào môi trường kiểm thử nếu không có quy trình được phê duyệt để làm sạch, ẩn danh và kiểm soát truy cập. Dữ liệu kiểm thử cần đủ đại diện cho hành vi cần xác minh nhưng không nên mang theo thông tin cá nhân hoặc bí mật không cần thiết.

### 2.3. Làm cho seed có tính lặp lại

Một quy trình seed tốt nên có thể chạy nhiều lần theo cùng trạng thái mong đợi. Có thể chọn một trong các chiến lược:

- **Reset rồi seed:** đưa namespace hoặc database về trạng thái sạch, sau đó tạo dữ liệu từ đầu.
- **Tạo namespace riêng:** tạo tenant, schema hoặc tập bản ghi theo run ID.
- **Restore snapshot:** khôi phục một snapshot đã kiểm chứng rồi áp dụng các bước bổ sung.
- **Upsert có kiểm soát:** tạo hoặc cập nhật bản ghi theo khóa ổn định, có quy tắc rõ cho dữ liệu thừa.

Tránh phụ thuộc vào dữ liệu còn sót từ lần chạy trước. Nếu seed script chỉ thêm dữ liệu mà không xác định cách xử lý bản ghi cũ, chạy lặp có thể tạo bản ghi trùng và làm kết quả thay đổi.

### 2.4. Cô lập dữ liệu giữa các test

Một test nên tự chuẩn bị dữ liệu mà nó cần hoặc nhận một fixture được quản lý rõ ràng. Tránh để test B phụ thuộc vào việc test A đã chạy và tạo bản ghi trước đó, trừ khi đây là một kịch bản end-to-end có chủ đích.

Khi chạy song song, có thể gắn namespace vào từng run, worker hoặc test case. Ví dụ:

~~~text
run_id: qa-8421
worker_id: worker-03
test_id: checkout-refund-014
namespace: qa-8421-worker-03-checkout-refund-014
~~~

Namespace giúp tránh hai test cùng sửa một tài khoản hoặc đơn hàng. Nếu hệ thống không hỗ trợ namespace, cần dùng khóa dữ liệu riêng, transaction rollback, fixture bất biến hoặc cơ chế khóa phù hợp.

### 2.5. Xác minh seed sau khi khởi tạo

Không xem việc script seed thoát mã 0 là bằng chứng đầy đủ. Nên có bước xác minh hậu khởi tạo, ví dụ:

- Các entity bắt buộc tồn tại.
- Số lượng bản ghi nằm trong phạm vi mong đợi.
- Quan hệ khóa ngoại và trạng thái nghiệp vụ hợp lệ.
- Dataset revision và schema revision tương thích.
- Test account có đúng role hoặc scope.
- Không có dữ liệu thừa từ lần chạy trước.
- Namespace đúng với run ID hiện tại.

Lưu kết quả xác minh và liên kết với lần chạy. Nếu seed không đạt, chặn test và phân loại đây là lỗi dữ liệu hoặc setup, không đánh dấu các test chưa chạy là Failed.

## 3. Quản lý random seed cho dữ liệu ngẫu nhiên

Random seed hữu ích khi test tạo dữ liệu ngẫu nhiên, chọn thứ tự, sinh chuỗi, tạo đồ thị, mô phỏng sự kiện hoặc chạy property-based testing. Ghi lại seed giúp tái tạo chuỗi giả ngẫu nhiên trong điều kiện phù hợp.

### 3.1. Ghi nhận đủ thông tin để tái tạo

Chỉ ghi một con số seed đôi khi chưa đủ. Cần cân nhắc lưu:

- Giá trị random seed ở dạng chính xác, không bị làm tròn.
- Thuật toán hoặc loại PRNG.
- Phiên bản runtime và thư viện sinh dữ liệu.
- Phiên bản test code và data generator.
- Tham số đầu vào của generator.
- Thứ tự gọi generator nếu có ý nghĩa.
- Worker hoặc test ID được gán seed đó.

Ví dụ, cùng một số seed nhưng thuật toán PRNG khác nhau sẽ tạo chuỗi khác. Thay đổi phiên bản thư viện hoặc thứ tự gọi random cũng có thể làm chuỗi đầu vào khác đi.

### 3.2. Dùng seed cố định và seed thay đổi đúng mục đích

Có hai chế độ thường dùng:

| Chế độ | Cách dùng | Ưu điểm | Giới hạn |
|---|---|---|---|
| Seed cố định | Dùng seed đã biết cho smoke hoặc regression quan trọng. | Dễ tái lập và so sánh. | Có thể bỏ sót một số trường hợp biên ngẫu nhiên. |
| Seed thay đổi | Sinh seed mới theo từng run hoặc theo lịch. | Khám phá nhiều tổ hợp đầu vào. | Phải lưu seed và bằng chứng của mọi lỗi để tái tạo. |

Có thể kết hợp hai chế độ: dùng seed cố định cho test ổn định chạy trong pull request, đồng thời chạy tập seed đa dạng theo lịch hoặc trong một chiến dịch fuzzing. Khi seed thay đổi phát hiện lỗi, lưu lại seed gây lỗi và chuyển thành một regression case có thể chạy lặp.

### 3.3. Tạo seed ổn định theo test case

Nếu tất cả worker dùng chung một random generator toàn cục, kết quả có thể phụ thuộc vào thứ tự lập lịch. Khi test chạy song song, worker nào lấy số ngẫu nhiên trước có thể thay đổi theo thời điểm.

Một cách giảm phụ thuộc là tạo seed con xác định từ master seed và định danh test case:

~~~text
master_seed = 481516
test_seed = derive(master_seed, stable_test_id)
rng = PRNG(test_seed)
~~~

Hàm derive cần ổn định và được version hóa. Không nên dùng hash có thể thay đổi giữa runtime hoặc process nếu muốn tái lập xuyên môi trường. Mỗi test có generator riêng giúp kết quả ít phụ thuộc vào thứ tự chạy của test khác.

Nếu test có nhiều luồng ngẫu nhiên độc lập, có thể derive seed con cho từng mục đích, chẳng hạn dữ liệu khách hàng, thứ tự sự kiện và payload API. Ghi các seed con hoặc đủ thông tin để tính lại chúng.

### 3.4. Tái hiện lỗi do random seed

Khi test thất bại với seed thay đổi, lưu:

1. Master seed và seed con của test.
2. Test ID và test code revision.
3. Generator algorithm và phiên bản.
4. Dataset seed và trạng thái dữ liệu ban đầu.
5. Cấu hình, timeout, worker và shard.
6. Log, trace, input đã sinh và bước assertion thất bại.

Sau đó chạy lại test đơn lẻ với cùng dữ liệu và random seed. Nếu vẫn không tái hiện, so sánh runtime, phiên bản generator, thứ tự thực thi, đồng hồ, dữ liệu ngoài và trạng thái phụ thuộc.

### 3.5. Seed không loại bỏ mọi tính không xác định

Một random seed cố định không bảo đảm toàn bộ lần chạy luôn giống nhau. Kết quả còn có thể phụ thuộc vào:

- Race condition và thứ tự lập lịch thread/process.
- Timestamp hiện tại, timezone hoặc dữ liệu hết hạn.
- API bên ngoài và dữ liệu thay đổi theo thời gian.
- ID do hệ thống sinh, thứ tự trả về không được bảo đảm.
- Tài nguyên, tải và thời điểm phản hồi.
- Các generator hoặc thư viện không dùng chung thuật toán.

Vì vậy, random seed là một phần của hồ sơ tái lập. Nó cần đi cùng dữ liệu, phiên bản, cấu hình, thứ tự thực thi và bằng chứng.

## 4. Thiết kế timeout theo phạm vi

Timeout nên phản ánh giới hạn của một thao tác cụ thể và ngân sách thời gian của toàn bộ lần chạy. Đặt một timeout lớn duy nhất cho mọi thứ thường làm khó chẩn đoán.

### 4.1. Các lớp timeout

| Phạm vi | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| Connect timeout | Thời gian thiết lập kết nối. | Kết nối database hoặc API |
| Read/response timeout | Thời gian chờ phản hồi sau khi kết nối. | HTTP request |
| Step/action timeout | Thời gian cho một thao tác trong test. | Click, chờ element, truy vấn |
| Setup/seed timeout | Thời gian chuẩn bị môi trường và dữ liệu. | Migration, restore snapshot |
| Test-case timeout | Tổng thời gian cho một test case. | Một luồng tạo và hoàn tiền |
| Teardown timeout | Thời gian dọn dữ liệu và giải phóng tài nguyên. | Xóa namespace |
| Artifact timeout | Thời gian lưu report, trace hoặc video. | Upload artifact |
| Suite/job deadline | Ngân sách tổng cho cả tập test hoặc pipeline stage. | Regression job |

Mỗi lớp cần quy định điều gì xảy ra khi hết hạn: hủy request, dừng test case, gửi tín hiệu hủy cho worker, lưu artifact, chạy cleanup hoặc đánh dấu job timeout.

### 4.2. Quan hệ giữa các timeout

Timeout cấp thấp thường nên nhỏ hơn timeout cấp cao để hệ thống có thời gian xử lý và báo lỗi rõ ràng. Ví dụ:

~~~text
HTTP read timeout
       <
Step timeout
       <
Test-case timeout
       <
Suite/job deadline
~~~

Đây là quan hệ tham khảo; timeout connect và read có thể cùng nằm trong ngân sách của một request. Cần tính tổng thời gian thực tế, bao gồm retry, backoff và cleanup.

Ví dụ, một test case có ngân sách 90 giây có thể dành tối đa 10 giây cho setup, 60 giây cho các thao tác, 10 giây cho assertion cuối và 10 giây cho cleanup. Nếu một request bên trong được retry ba lần, tổng thời gian request và backoff vẫn phải nằm trong ngân sách của test case.

Không đặt timeout con dài hơn deadline cha nếu thao tác đó không thể hoàn tất trước khi cha bị hủy. Khi deadline cha hết, cần có cơ chế truyền cancellation xuống request và worker con.

### 4.3. Chọn giá trị từ dữ liệu đo

Timeout nên được chọn dựa trên thời gian thực tế của hệ thống:

- Thu thập thời lượng qua nhiều lần chạy đại diện.
- Xem phân vị p50, p90, p95 hoặc p99 tùy mục đích.
- Phân tích các lần chạy chậm do tải bình thường và các outlier do sự cố.
- Chọn biên an toàn theo độ biến động và SLA của phụ thuộc.
- Đánh giá lại khi thay đổi môi trường, dữ liệu hoặc mức song song.

Không dùng trung bình đơn lẻ làm căn cứ duy nhất vì một số ít lần chạy rất chậm có thể làm lệch giá trị. Ngược lại, chọn p99 cho mọi thao tác cũng có thể làm timeout quá dài. Timeout của request quan trọng có thể khác timeout của bước chờ giao diện hoặc setup dữ liệu.

### 4.4. Dùng điều kiện chờ thay vì sleep cố định

Với kiểm thử giao diện hoặc bất đồng bộ, chờ một khoảng thời gian cố định thường tạo flaky test. Thay vào đó, chờ một điều kiện quan sát được trong giới hạn timeout:

- Element xuất hiện hoặc đạt trạng thái mong đợi.
- Job chuyển sang trạng thái hoàn tất.
- Record được ghi và có thể đọc lại.
- Event hoặc message xuất hiện.
- API trả về trạng thái nghiệp vụ cuối.

Điều kiện chờ cần có polling interval hợp lý, timeout rõ ràng và thông báo khi hết hạn. Polling quá dày có thể tạo tải lên hệ thống; polling quá thưa làm tăng thời gian phản hồi.

### 4.5. Timeout phải hỗ trợ hủy và cleanup

Hết thời gian không có nghĩa công việc đã dừng. Request có thể tiếp tục chạy ở server, browser có thể còn mở, transaction có thể giữ lock và worker có thể chưa giải phóng tài nguyên.

Cần thiết kế cancellation và cleanup:

1. Đánh dấu test hoặc job hết hạn.
2. Gửi tín hiệu hủy tới các thao tác đang chạy.
3. Chờ trong một khoảng grace period.
4. Thu log và trạng thái cần thiết.
5. Thực hiện teardown an toàn.
6. Giải phóng browser, process, connection và namespace.
7. Ghi rõ cleanup thành công hay còn tài nguyên sót.

Cleanup có ngân sách riêng. Nếu cleanup thất bại, ghi nhận để xử lý dữ liệu hoặc tài nguyên tồn dư; không âm thầm coi test đã kết thúc hoàn toàn.

## 5. Retry, backoff và ngân sách thời gian

Retry có thể giúp xử lý một số lỗi tạm thời, nhưng cũng có thể che giấu defect và kéo dài pipeline. Timeout và retry phải được thiết kế cùng nhau.

### 5.1. Chỉ retry khi có lý do

Các trường hợp có thể cân nhắc retry gồm lỗi kết nối tạm thời, giới hạn tốc độ có hướng dẫn retry hoặc sự cố hạ tầng đã được phân loại. Không nên retry tự động mọi assertion failure, lỗi dữ liệu hoặc lỗi logic sản phẩm.

Trước khi retry, xác định thao tác có an toàn để lặp hay không. Một request tạo thanh toán hoặc tạo đơn hàng có thể đã thành công ở server dù client timeout. Retry không có idempotency key có thể tạo giao dịch trùng.

### 5.2. Ghi lại từng attempt

Báo cáo cần lưu kết quả của từng lần thử:

| Attempt | Kết quả | Thời lượng | Ghi chú |
|---|---|---:|---|
| 1 | Timeout | 30 giây | Request không nhận phản hồi |
| 2 | Passed | 12 giây | Lần retry thành công |

Trạng thái cuối có thể theo chính sách của runner, nhưng không được xóa trạng thái ban đầu. Một test Pass sau retry vẫn cần được nhận diện là đã có lần thất bại trước đó.

### 5.3. Tính ngân sách retry

Giả sử mỗi lần thử có timeout tối đa T, có R lần retry và backoff giữa các lần là B1, B2, ... Tổng ngân sách tối đa cần tính gần đúng:

~~~text
total_budget = (R + 1) * T + sum(backoff)
~~~

Công thức này chưa bao gồm setup, teardown, queue wait và upload artifact. Deadline job cần lớn hơn tổng các ngân sách thành phần cộng khoảng dự phòng, hoặc runner phải dừng sớm theo deadline và lưu trạng thái phần chưa chạy.

Dùng exponential backoff và jitter khi nhiều worker có thể retry cùng lúc, để tránh tất cả cùng gửi lại request tại một thời điểm. Backoff cần có giới hạn trên và tuân theo retry-after nếu dịch vụ cung cấp.

## 6. Chọn mức song song theo năng lực hệ thống

Mức song song là quyết định cân bằng giữa tốc độ và độ ổn định. Số worker tối ưu phụ thuộc vào loại test, tài nguyên runner, dịch vụ phụ thuộc và cách test sử dụng dữ liệu.

### 6.1. Phân biệt các cấp song song

- **Song song ở cấp pipeline:** nhiều pipeline hoặc job chạy cùng lúc.
- **Song song ở cấp shard:** một test suite được chia thành nhiều phần độc lập.
- **Song song ở cấp worker:** một job chạy nhiều test case đồng thời.
- **Song song trong một test:** nhiều request, thread hoặc tác vụ bất đồng bộ được tạo cùng lúc.

Ví dụ, 3 pipeline, mỗi pipeline 4 worker, mỗi test có thể tạo 2 request đồng thời có thể tạo ra tải lớn hơn nhiều so với con số “4 worker” trên dashboard. Cần hiểu tổng concurrency trên tài nguyên dùng chung.

### 6.2. Xác định giới hạn tài nguyên

Trước khi tăng worker, xem xét:

- CPU và bộ nhớ của runner.
- Số browser process và browser context.
- Số kết nối database và connection pool.
- Khả năng xử lý request của dịch vụ test.
- Rate limit của API bên ngoài.
- I/O, disk, network và artifact upload.
- Số tenant, tài khoản và bản ghi dữ liệu có thể cô lập.
- Số pipeline khác đang dùng chung môi trường.

Giới hạn an toàn thường là giá trị nhỏ nhất trong các giới hạn tài nguyên quan trọng, sau khi chừa capacity cho hệ thống nền và các tác vụ khác.

Một mô hình ước lượng đơn giản:

~~~text
effective_workers =
    min(
        configured_workers,
        cpu_capacity,
        memory_capacity,
        database_capacity,
        dependency_capacity,
        isolated_data_capacity
    )
~~~

Đây là cách tư duy, không phải công thức đo capacity chính xác. Cần benchmark và quan sát tải thực tế để xác định giới hạn phù hợp.

### 6.3. Tăng song song từng bước

Không nên tăng từ 2 lên 32 worker chỉ dựa trên số CPU. Thử theo các mức nhỏ, ví dụ 1, 2, 4, 6, 8, rồi đo:

- Tổng thời gian suite.
- Throughput test hoàn tất mỗi phút.
- Tỷ lệ Pass/Fail và flaky.
- CPU, memory, I/O và network.
- Connection pool, queue depth và response time của phụ thuộc.
- Thời gian setup, seed, cleanup và artifact upload.

Nếu tăng worker nhưng tổng thời gian không giảm, có thể hệ thống đã bão hòa hoặc test đang chờ một phụ thuộc dùng chung. Nếu flaky tăng, kiểm tra dữ liệu chia sẻ và race condition trước khi tăng timeout.

### 6.4. Giới hạn concurrency theo phụ thuộc

Có thể đặt giới hạn riêng cho từng tài nguyên. Ví dụ, 8 test worker nhưng chỉ cho phép tối đa 3 request đồng thời tới sandbox thanh toán. Một semaphore hoặc rate limiter có thể kiểm soát giới hạn này.

Không dùng một giới hạn toàn cục để thay thế mọi giới hạn tài nguyên. Database, API đối tác và browser grid có năng lực khác nhau. Ghi nhận concurrency limit trong snapshot để người điều tra biết tải thực tế đã được giới hạn thế nào.

## 7. Chạy song song an toàn với dữ liệu và test độc lập

Tăng worker chỉ an toàn khi test không gây ảnh hưởng không kiểm soát lẫn nhau.

### 7.1. Các kiểu xung đột thường gặp

- Hai test cùng cập nhật một tài khoản hoặc đơn hàng.
- Test này xóa dữ liệu mà test kia đang đọc.
- Các test dùng chung một browser session hoặc file tạm.
- Seed script chạy đồng thời và reset dữ liệu của worker khác.
- Các test phụ thuộc thứ tự hoặc trạng thái toàn cục.
- Nhiều worker cùng gọi API ngoài và vượt rate limit.

### 7.2. Biện pháp cô lập

Ưu tiên các biện pháp sau:

- Tạo dữ liệu riêng theo run ID, worker ID hoặc test ID.
- Dùng tenant/schema/database riêng khi chi phí cho phép.
- Dùng fixture bất biến cho dữ liệu chỉ đọc.
- Dùng transaction hoặc rollback nếu hệ thống hỗ trợ và không làm sai hành vi cần kiểm thử.
- Khóa tài nguyên dùng chung khi không thể cô lập.
- Làm cho setup và teardown idempotent.
- Đảm bảo test có thể chạy độc lập và theo thứ tự bất kỳ.

Khóa chỉ nên dùng khi thực sự cần thiết. Khóa quá rộng có thể loại bỏ lợi ích song song và tạo deadlock. Nếu dùng lock, cần timeout, owner, lease và cơ chế giải phóng khi worker chết.

### 7.3. Phân phối test theo shard

Sharding chia test suite thành các phần chạy trên nhiều job. Có thể chia theo:

- Số lượng test case.
- Thời lượng lịch sử.
- Module hoặc component.
- Tag hoặc tầng kiểm thử.
- Nhóm test có phụ thuộc đặc biệt.

Chia đều số lượng test chưa chắc chia đều thời gian. Nếu một shard chứa nhiều test end-to-end dài, các shard khác có thể hoàn tất sớm rồi chờ. Dùng thời lượng lịch sử để cân bằng, nhưng giữ thuật toán phân phối có thể tái tạo và ghi shard assignment trong hồ sơ lần chạy.

## 8. Kết hợp seed, timeout và song song trong một cấu hình

Các tham số nên được quản lý tập trung, có schema và có giá trị hiệu lực sau khi hợp nhất các nguồn cấu hình. Một ví dụ:

~~~yaml
run:
  run_id: "<run-id>"
  attempt_id: "<attempt-id>"
  environment: "staging"

data:
  dataset_seed_id: "checkout-fixture-v4"
  seed_script_revision: "<seed-script-revision>"
  random_master_seed: 481516
  prng_algorithm: "PCG64"
  prng_library_version: "<library-version>"
  namespace_strategy: "per-test"

timeouts:
  connect_seconds: 5
  request_seconds: 15
  step_seconds: 20
  setup_seconds: 60
  test_case_seconds: 120
  teardown_seconds: 20
  artifact_seconds: 30
  job_deadline_seconds: 1800

parallelism:
  workers: 4
  shards: 2
  max_database_connections: 8
  max_payment_api_requests: 2
  distribution: "duration-balanced"

retry:
  count: 0
  backoff: "exponential-with-jitter"
  preserve_attempt_results: true
~~~

Các giá trị trên chỉ minh họa. Tên khóa, đơn vị và phạm vi phải được chuẩn hóa trong dự án. Không nên đặt timeout hoặc worker count theo ví dụ mà chưa đo năng lực môi trường.

### 8.1. Ghi nguồn và giá trị hiệu lực

Với mỗi tham số quan trọng, lưu:

- Giá trị sau parse và validation.
- Nguồn thắng: default, file, environment hoặc CLI.
- Phiên bản tệp cấu hình hoặc resolver.
- Run ID, attempt ID và shard.
- Thời điểm tạo snapshot.
- Lý do hoặc ticket nếu có override ngoại lệ.

Nếu CLI tăng workers từ 4 lên 8 cho một lần benchmark, báo cáo cần thể hiện đó là override có chủ đích. Nếu CI inject timeout khác local, provenance giúp xác định nguyên nhân ngay.

### 8.2. Manifest cho lần chạy

Một manifest có thể kết nối các tham số với kết quả:

~~~yaml
run_id: "qa-8421"
attempt_id: "attempt-01"
commit: "<commit-sha>"
test_suite_revision: "<suite-revision>"
environment: "staging"

data:
  dataset_seed_id: "checkout-fixture-v4"
  dataset_revision: "<dataset-revision>"
  random_master_seed: 481516
  prng_algorithm: "PCG64"
  namespace: "qa-8421"

execution:
  worker_count: 4
  shard_count: 2
  shard_id: 1
  timeout_profile: "ci-regression-v2"
  test_case_timeout_seconds: 120
  job_deadline_seconds: 1800
  retry_count: 0

runtime:
  runner_image: "<runner-image-digest>"
  runtime_version: "<runtime-version>"
  test_framework_version: "<framework-version>"

artifacts:
  effective_config_uri: "<config-snapshot-uri>"
  seed_verification_uri: "<seed-report-uri>"
  test_report_uri: "<test-report-uri>"
  logs_uri: "<logs-uri>"
~~~

Không đưa credential hoặc dữ liệu nhạy cảm vào manifest. Nếu random seed hoặc dữ liệu đầu vào có thể tiết lộ thông tin bảo mật, áp dụng chính sách lưu trữ và quyền truy cập phù hợp.

## 9. Tái lập một lần chạy thất bại

Khi test thất bại, mục tiêu là tái tạo điều kiện có liên quan và thu hẹp khác biệt. Không chỉ chạy lại cùng test name rồi hy vọng lỗi xuất hiện.

### 9.1. Hồ sơ cần thu thập

Một gói tái lập nên có:

- Commit, build, test suite revision và test ID.
- Dataset seed ID, seed script revision và schema revision.
- Random seed, PRNG algorithm và phiên bản generator.
- Input đã sinh hoặc cách sinh lại input.
- Timeout theo phạm vi, deadline và retry history.
- Worker count, shard ID, concurrency limits và test assignment.
- Runner image, runtime, browser và framework version.
- Môi trường, config revision và feature flags liên quan.
- Log, trace, request correlation ID và kết quả assertion.

### 9.2. Quy trình replay

1. Chọn test ID và attempt thất bại.
2. Khôi phục đúng dataset hoặc namespace đầu vào.
3. Dùng cùng random seed và generator version.
4. Khôi phục config snapshot và timeout profile.
5. Chọn cùng worker/shard nếu lỗi có thể liên quan tới concurrency.
6. Chạy đơn lẻ để xác định lỗi có tái hiện khi cô lập không.
7. Chạy lại trong điều kiện song song tương đương nếu nghi ngờ race condition.
8. So sánh log và trace giữa lần gốc và lần replay.

Nếu replay đơn lẻ Pass nhưng chạy song song Fail, ưu tiên điều tra dữ liệu dùng chung, thứ tự lập lịch và giới hạn tài nguyên. Nếu cả hai đều Fail với cùng input, điều tra logic sản phẩm, test assertion hoặc điều kiện môi trường.

### 9.3. Khi không thể tái hiện chính xác

Có thể không tái lập được nếu phụ thuộc bên ngoài đã thay đổi, dữ liệu đã hết hạn, snapshot không còn, runtime đã bị nâng cấp hoặc hệ thống có tính không xác định. Khi đó, ghi rõ yếu tố không thể khôi phục và mức độ tin cậy của kết quả replay.

Đừng tuyên bố lỗi đã biến mất chỉ vì một lần chạy lại thành công. Cần xác định nguyên nhân, kiểm tra điều kiện liên quan và bổ sung regression case khi phù hợp.

## 10. Chẩn đoán timeout và flaky test

Timeout và flaky test thường có biểu hiện giống nhau nhưng nguyên nhân khác nhau. Một test có thể timeout vì sản phẩm chậm, runner thiếu tài nguyên, phụ thuộc quá tải hoặc điều kiện chờ được thiết kế sai.

### 10.1. Phân biệt các dạng timeout

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Connect timeout | DNS, mạng, firewall, endpoint hoặc dịch vụ chưa sẵn sàng. |
| Read timeout | Server chậm, queue dài, phụ thuộc bị nghẽn hoặc response bị treo. |
| Step timeout | Điều kiện UI/API chưa đạt, locator sai hoặc đồng bộ không đúng. |
| Test-case timeout | Test quá nhiều bước, thao tác bị treo hoặc timeout con quá dài. |
| Setup timeout | Seed, migration, restore hoặc khởi tạo môi trường chậm. |
| Teardown timeout | Cleanup bị khóa, tài nguyên đang được dùng hoặc thao tác xóa chậm. |
| Job deadline | Tổng thời lượng suite, queue wait, retry hoặc artifact vượt ngân sách. |

Ghi timeout scope và thao tác đang chờ trong báo cáo. Chỉ ghi “timeout after 120s” không đủ để xác định request, test case hay toàn bộ job đã hết hạn.

### 10.2. Đọc timeout cùng telemetry

Khi timeout xảy ra, so sánh:

- Thời lượng thao tác và phân vị lịch sử.
- CPU, memory, disk và network của runner.
- Queue depth, connection pool và response time của phụ thuộc.
- Worker count và số request đồng thời.
- Log ứng dụng và trace theo correlation ID.
- Số lần retry, backoff và thời gian chờ queue.
- Tình trạng cleanup sau khi hủy.

Nếu timeout chỉ xuất hiện khi tăng worker, có thể runner hoặc phụ thuộc đã bão hòa. Nếu timeout xuất hiện ở một test bất kể mức song song, kiểm tra logic chờ, dữ liệu hoặc defect sản phẩm.

### 10.3. Không chữa flaky test bằng timeout vô hạn

Tăng timeout có thể phù hợp khi có bằng chứng rằng thời gian xử lý hợp lệ đã tăng. Nhưng nếu nguyên nhân là race condition, dữ liệu chia sẻ hoặc chờ sai điều kiện, timeout lớn hơn chỉ làm lỗi xuất hiện muộn hơn.

Mỗi lần điều chỉnh timeout cần ghi lý do, giá trị cũ/mới, phạm vi áp dụng và bằng chứng đo. Theo dõi tỷ lệ timeout và thời lượng sau thay đổi để xác nhận nó cải thiện độ tin cậy mà không kéo dài pipeline không cần thiết.

## 11. Đo lường hiệu quả của seed, timeout và song song

Không đánh giá ba tham số chỉ bằng một chỉ số tổng thời gian. Cần theo dõi cả tốc độ, độ ổn định và khả năng tái lập.

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Seed setup duration | Thời gian khởi tạo dữ liệu. | Tìm seed script hoặc snapshot tốn thời gian. |
| Seed verification failure | Tỷ lệ seed không đạt kiểm tra sau khởi tạo. | Phát hiện dữ liệu sai hoặc quy trình setup không ổn định. |
| Replay success rate | Tỷ lệ lỗi được tái hiện trong điều kiện đã khôi phục. | Đánh giá chất lượng metadata và bằng chứng. |
| Timeout rate theo scope | Tỷ lệ timeout ở connect, step, test hoặc job. | Xác định lớp đang nghẽn. |
| p50/p95/p99 duration | Phân bố thời lượng test và thao tác. | Chọn timeout và phát hiện regression hiệu năng. |
| Throughput | Số test hoàn tất trên một đơn vị thời gian. | Đánh giá lợi ích khi tăng worker. |
| Flaky rate | Mức không ổn định qua các lần chạy tương đương. | Tìm race condition hoặc phụ thuộc ẩn. |
| Resource saturation | Mức sử dụng CPU, memory, DB connection, I/O. | Xác định điểm bão hòa. |
| Cleanup failure rate | Tỷ lệ lần chạy không giải phóng tài nguyên đầy đủ. | Ngăn dữ liệu và tài nguyên tồn dư. |

Luôn ghi mẫu số, khoảng thời gian và cách tính. Ví dụ, timeout rate cần tính trên số thao tác thực sự có timeout được bật, và nên tách timeout do test runner với timeout do API client.

### 11.1. Tìm điểm song song tối ưu

Có thể benchmark cùng một bộ test ở nhiều mức worker và vẽ quan hệ giữa worker count với wall-clock duration, throughput và flaky rate. Điểm tối ưu thường nằm trước khi tài nguyên hoặc phụ thuộc bị bão hòa.

Không tối ưu thời gian bằng cách bỏ qua test quan trọng, giảm assertion hoặc tăng retry không kiểm soát. Một pipeline nhanh nhưng không còn phản ánh chất lượng sản phẩm không phải là cải thiện vận hành.

## 12. Ví dụ thực tế: replay lỗi tạo đơn hàng

Giả sử một test tạo đơn hàng thỉnh thoảng thất bại khi chạy regression với 8 worker. Test sử dụng dữ liệu khách hàng được tạo ngẫu nhiên và có timeout 30 giây.

**Thu thập:** Báo cáo ghi dataset seed ID, random seed, PRNG version, test ID, worker ID, shard, timeout profile và trace. Lần lỗi cho thấy hai test cùng dùng một tài khoản khách hàng.

**Replay đơn lẻ:** Kỹ sư khôi phục fixture và random seed, chạy test riêng với 1 worker. Test Pass ổn định.

**Replay song song:** Chạy lại với 8 worker và cùng namespace ban đầu. Lỗi xuất hiện khi một test thay đổi trạng thái tài khoản trong lúc test khác đang tạo đơn.

**Phân tích:** Bằng chứng cho thấy đây là xung đột dữ liệu khi chạy song song, không phải timeout của dịch vụ tạo đơn. Tăng timeout sẽ không giải quyết được nguyên nhân.

**Khắc phục:** Tạo tài khoản riêng theo test ID hoặc namespace, bảo đảm setup/cleanup độc lập và giữ giới hạn concurrency phù hợp. Chạy lại ở các mức worker để xác minh.

**Bảo trì:** Lưu random seed gây lỗi và bổ sung regression case cho việc tạo đơn đồng thời trên các tài khoản riêng. Theo dõi flaky rate và cleanup để phát hiện tái phát.

Ví dụ này cho thấy cần ghi seed, timeout và worker cùng một hồ sơ. Chỉ có một giá trị seed sẽ không giải thích được xung đột do dữ liệu chia sẻ; chỉ có worker count sẽ không cho biết test nào cùng truy cập một tài khoản.

## 13. Checklist vận hành

### Trước khi chạy

- [ ] Chọn dataset seed ID và seed script revision.
- [ ] Xác định random seed, PRNG và phiên bản generator nếu dùng dữ liệu ngẫu nhiên.
- [ ] Xác nhận dữ liệu có thể reset hoặc cô lập theo run/test.
- [ ] Thiết lập timeout theo từng scope và job deadline.
- [ ] Tính ngân sách cho retry, backoff, setup, teardown và artifact.
- [ ] Chọn worker, shard và concurrency limit theo capacity.
- [ ] Xác minh test độc lập và dữ liệu không bị chia sẻ ngoài ý muốn.
- [ ] Kiểm tra giới hạn API, database và tài nguyên runner.

### Trong khi chạy

- [ ] Ghi run ID, attempt ID, seed và worker/shard assignment.
- [ ] Theo dõi thời lượng và timeout theo đúng scope.
- [ ] Giữ kết quả của từng attempt nếu có retry.
- [ ] Thu log, trace và telemetry đủ để replay.
- [ ] Theo dõi tài nguyên và concurrency của phụ thuộc.
- [ ] Thực hiện cancellation và cleanup khi timeout.

### Sau khi chạy

- [ ] Lưu effective configuration và provenance.
- [ ] Ghi seed dữ liệu, random seed và phiên bản generator.
- [ ] Lưu timeout profile, worker count, shard và giới hạn concurrency.
- [ ] Xác minh cleanup và kiểm tra dữ liệu tồn dư.
- [ ] Lưu seed gây lỗi để tái hiện và tạo regression case khi phù hợp.
- [ ] Đánh giá timeout rate, throughput, flaky rate và resource saturation.

## 14. Những lỗi thường gặp và cách tránh

**Chỉ lưu random seed mà không lưu thuật toán hoặc phiên bản generator.** Cùng seed có thể tạo chuỗi khác sau khi thay runtime hoặc thư viện. Lưu đầy đủ metadata generator.

**Dùng chung một PRNG toàn cục cho test song song.** Thứ tự lập lịch có thể thay đổi chuỗi số ngẫu nhiên. Tạo generator riêng theo test ID hoặc worker và derive seed ổn định.

**Dùng một database seed cho mọi worker nhưng không cô lập bản ghi.** Các test có thể cập nhật hoặc xóa dữ liệu của nhau. Dùng namespace hoặc dữ liệu riêng và xác minh cleanup.

**Đặt timeout lớn để giảm số lần Fail.** Timeout lớn có thể che khuất thao tác bị treo. Đo thời lượng, phân loại scope và sửa nguyên nhân trước khi điều chỉnh.

**Chỉ đặt timeout cho request mà không có deadline tổng.** Một test có thể retry nhiều lần và kéo dài vô hạn theo góc nhìn pipeline. Đặt ngân sách cấp test và job, tính cả backoff và cleanup.

**Tăng worker vượt capacity của phụ thuộc.** Pipeline có thể chậm hơn và flaky hơn. Benchmark từng mức, đo resource saturation và giới hạn concurrency riêng theo dịch vụ.

**Retry thao tác không idempotent.** Có thể tạo giao dịch hoặc bản ghi trùng nếu server đã xử lý request trước khi client timeout. Dùng idempotency key hoặc xác minh trạng thái trước retry.

**Không lưu shard assignment và worker ID.** Khó tái tạo race condition. Ghi test assignment, worker, shard và concurrency limit.

**Bỏ qua cleanup khi timeout.** Tài nguyên và dữ liệu tồn dư làm hỏng lần chạy sau. Thiết kế cancellation, teardown và kiểm tra hậu cleanup.

## 15. Lộ trình trưởng thành

Có thể triển khai theo từng mức:

1. **Mức 1 — Ghi nhận:** lưu seed dữ liệu, random seed, timeout và worker count cho mỗi lần chạy.
2. **Mức 2 — Tái lập:** version hóa seed script, generator, timeout profile và cách phân phối test; hỗ trợ replay theo run/attempt ID.
3. **Mức 3 — Cô lập:** tạo namespace theo run/test, làm setup/teardown idempotent và loại bỏ phụ thuộc thứ tự.
4. **Mức 4 — Tối ưu có đo lường:** benchmark worker, theo dõi capacity, phân vị thời gian, timeout và flaky rate.
5. **Mức 5 — Vận hành liên tục:** tự động lưu manifest, giữ lịch sử retry, phát hiện drift và dùng lỗi được tái hiện để bổ sung regression suite.

Mỗi mức cần có bằng chứng hoàn thành, chẳng hạn một lỗi random có thể replay, một test chạy độc lập trên nhiều worker, hoặc một báo cáo benchmark có throughput và flaky rate.

## Kết luận

Seed, timeout và mức song song là những tham số có thể làm thay đổi kết quả, thời gian và độ ổn định của một đợt kiểm thử. Để vận hành đáng tin cậy, cần phân biệt seed dữ liệu với random seed, đặt timeout theo phạm vi và ngân sách, chọn mức song song theo capacity và cô lập dữ liệu giữa các test.

Mỗi lần chạy nên lưu giá trị hiệu lực, nguồn gốc, phiên bản công cụ, run/attempt ID, worker và shard assignment cùng bằng chứng liên quan. Khi có lỗi, nhóm có thể khôi phục dữ liệu, tái tạo chuỗi ngẫu nhiên, replay trong điều kiện tương đương và xác định liệu nguyên nhân đến từ sản phẩm, dữ liệu, thời gian chờ hay cạnh tranh tài nguyên.
