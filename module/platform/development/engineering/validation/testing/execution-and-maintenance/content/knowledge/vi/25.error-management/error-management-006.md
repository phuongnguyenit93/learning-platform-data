# Xử lý lỗi không tái hiện được hoặc chỉ xuất hiện ở một môi trường

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, nhóm kiểm thử cần xử lý cả lỗi có thể tái hiện ổn định lẫn lỗi chỉ xuất hiện ngẫu nhiên hoặc trong một môi trường cụ thể. Những lỗi này thường khó điều tra vì lần chạy tiếp theo có thể pass, máy cá nhân không gặp lỗi như CI, hoặc chỉ một phiên bản runtime, hệ điều hành, browser hay dịch vụ phụ trợ bị ảnh hưởng.

Không tái hiện được không có nghĩa là lỗi không tồn tại. Một lần chạy pass cũng không xóa bằng chứng của lần fail trước đó. Mục tiêu là bảo toàn dữ liệu của lần lỗi, xác định điều kiện có liên quan, tăng khả năng tái hiện, phân loại đúng nguồn gây lỗi và xác minh bản sửa trong chính môi trường từng phát hiện vấn đề.

## 1. Nhận diện hai dạng lỗi khó tái hiện

Có hai dạng thường gặp, đôi khi cùng xuất hiện:

**Lỗi không ổn định (intermittent failure)** xuất hiện trong một số lần chạy nhưng không phải mọi lần. Ví dụ, một test API thất bại 2 lần trong 50 lần chạy, một UI test timeout khi runner tải cao, hoặc một job thỉnh thoảng bị mất kết nối với database. Nguyên nhân có thể phụ thuộc thời gian, thứ tự thực thi, tải, race condition, dữ liệu hoặc dịch vụ bên ngoài.

**Lỗi đặc thù môi trường (environment-specific failure)** chỉ xuất hiện trên một nền tảng hoặc tổ hợp cấu hình. Ví dụ, test đọc file pass trên Windows nhưng fail trên Linux, một browser engine xử lý khác, hoặc runtime mới thay đổi hành vi của thư viện. Lỗi có thể tái hiện ổn định trong môi trường đó nhưng không xuất hiện ở môi trường khác.

| Dạng lỗi | Dấu hiệu | Câu hỏi điều tra chính |
|---|---|---|
| Intermittent | Cùng commit và cấu hình nhưng kết quả thay đổi giữa các lần | Điều kiện nào khiến lỗi xuất hiện? Tần suất và cách phân bố ra sao? |
| Đặc thù môi trường | Một hoặc vài ô môi trường fail, các ô khác pass | Khác biệt nào giữa môi trường liên quan đến hành vi lỗi? |
| Kết hợp | Chỉ fail ngẫu nhiên trên một môi trường | Có tương tác giữa khác biệt môi trường và thời điểm/tải/thứ tự không? |

Trước khi chọn cách xử lý, xác định lỗi thuộc loại nào và phạm vi đã quan sát. Không gọi một lỗi là flaky chỉ vì nó xảy ra trên CI mà không tái hiện trên máy cá nhân. Lỗi có thể là defect ổn định trong điều kiện CI cụ thể.

## 2. Bảo toàn bằng chứng của lần thất bại đầu tiên

Khi lỗi xuất hiện, ưu tiên lưu lại bằng chứng trước khi chạy lại, restart dịch vụ hoặc dọn môi trường. Các thao tác này có thể làm mất trạng thái cần thiết để điều tra.

Thông tin tối thiểu nên thu thập:

| Nhóm | Dữ liệu cần giữ |
|---|---|
| Định danh | Run ID, job ID, commit SHA, branch, test ID, module và shard |
| Kết quả | Expected/actual, assertion, exit code, trạng thái từng attempt, thời lượng |
| Môi trường | OS, kiến trúc CPU, runtime, browser, compiler, package manager, runner/image |
| Dependency | Lockfile, image digest, phiên bản database, cache và dịch vụ phụ trợ |
| Dữ liệu | Fixture, migration, seed, namespace, trạng thái ban đầu và dữ liệu đầu vào đã che thông tin nhạy cảm |
| Cấu hình | Biến môi trường không bí mật, feature flag, timezone, locale, timeout và concurrency |
| Bằng chứng kỹ thuật | Log gốc, stack trace, test report, trace ID, request ID, metric, screenshot/video nếu phù hợp |
| Lịch sử | Số lần chạy, lần fail/pass, retry, thứ tự test và thay đổi gần đây |

Ghi timestamp có timezone, ưu tiên UTC khi đối chiếu nhiều hệ thống. Giữ log của runner và dịch vụ phụ trợ trong cùng khoảng thời gian. Nếu có request ID hoặc trace ID, dùng chúng để nối log qua nhiều thành phần.

Không chỉ lưu ảnh chụp màn hình hoặc một dòng stack trace. Screenshot cho thấy giao diện ở một thời điểm nhưng thường không đủ để giải thích request nào thất bại. Tương tự, stack trace chỉ ra nơi lỗi được phát hiện, chưa chắc là nơi tạo ra nguyên nhân.

Giữ cả kết quả lần chạy đầu tiên và các lần retry. Nếu test fail rồi pass khi retry, trạng thái đó là dữ liệu quan trọng để đánh giá tính ổn định. Không ghi đè report cũ bằng report mới nhất.

## 3. Xác nhận phạm vi và điều kiện lỗi

Trước khi cố tái hiện, mô tả lỗi bằng một câu có điều kiện rõ ràng:

> Test `checkout_applies_tax` thỉnh thoảng timeout trên runner Linux với 4 worker khi gọi tax sandbox; các lần chạy trên máy phát triển chưa ghi nhận lỗi.

Câu mô tả tốt xác định test, triệu chứng, môi trường và điều kiện đã biết. Tránh ghi “CI lỗi ngẫu nhiên” vì câu này không đủ để chọn phép thử tiếp theo.

Tiếp theo, phân biệt các phạm vi:

- Một test đơn lẻ hay toàn bộ suite?
- Một module hay nhiều module?
- Một shard/worker hay mọi worker?
- Một runner cụ thể hay mọi runner cùng image?
- Một môi trường cố định hay một nhóm cấu hình?
- Một thời điểm, khung tải hoặc thứ tự test cụ thể?
- Chỉ xảy ra khi chạy song song hay cả khi chạy tuần tự?
- Có liên quan đến dữ liệu cũ, cache hoặc dịch vụ dùng chung không?

Phạm vi càng rõ, số giả thuyết cần kiểm tra càng ít. Nếu lỗi chỉ xuất hiện trên shard 3, so sánh manifest test, worker, tài nguyên và log của shard đó với các shard còn lại trước khi thay đổi toàn bộ pipeline.

## 4. Tăng khả năng tái hiện lỗi không ổn định

Lỗi intermittent thường cần nhiều lần chạy trong điều kiện được kiểm soát. Hãy bắt đầu bằng việc cố định các đầu vào có thể kiểm soát:

1. Dùng cùng commit và artifact.
2. Dùng cùng runtime, dependency và cấu hình dịch vụ.
3. Dùng cùng dữ liệu ban đầu và seed ngẫu nhiên nếu có.
4. Giữ số worker, concurrency, timeout và thứ tự test theo lần lỗi ban đầu.
5. Chạy đủ nhiều lần và ghi lại kết quả từng lần.
6. Nếu lỗi chỉ xuất hiện khi có tải, tái tạo tải với mức và nhịp tương đương.

Sau khi xác nhận được hiện tượng, thay đổi từng yếu tố một để khoanh vùng. Ví dụ, chạy cùng suite với 1 worker rồi 4 worker; hoặc giữ concurrency nhưng chuyển từ database dùng chung sang schema riêng. Nếu đồng thời đổi runtime, seed, worker và timeout, kết quả pass không cho biết yếu tố nào đã loại bỏ lỗi.

### 4.1. Chạy lặp có kế hoạch

Đặt trước số lần chạy hoặc thời hạn quan sát, thay vì dừng ngay khi có một lần pass. Với lỗi hiếm, cần nhiều lần thử hơn. Nếu xác suất lỗi ở mỗi lần chạy độc lập là `p`, xác suất không thấy lỗi sau `n` lần là:

\[
P(\text{không thấy lỗi}) = (1-p)^n
\]

Ví dụ, nếu lỗi thực sự xuất hiện ở khoảng 5% số lần chạy và các lần thử độc lập, cần khoảng 59 lần chạy để có xác suất ít nhất 95% quan sát được lỗi một lần. Đây chỉ là ước lượng: các lần chạy có thể không độc lập, tải thay đổi theo thời gian và tỷ lệ lỗi thật chưa biết. Không thấy lỗi sau một số lần thử không chứng minh lỗi đã được loại bỏ.

Ghi kết quả theo dạng bảng:

| Lần chạy | Commit | Môi trường | Worker | Seed | Kết quả | Ghi chú |
|---:|---|---|---:|---:|---|---|
| 1 | `abc123` | Linux image A | 4 | 731 | Fail | Timeout ở request tax |
| 2 | `abc123` | Linux image A | 4 | 731 | Pass | Không có timeout |
| 3 | `abc123` | Linux image A | 4 | 731 | Pass | Runner tải thấp |
| 4 | `abc123` | Linux image A | 4 | 731 | Fail | Cùng loại timeout |

Đây là dữ liệu minh họa. Bảng thực tế cần thêm run ID, thời điểm, artifact và số liệu tải để có thể kiểm tra lại.

### 4.2. Dùng seed và dữ liệu xác định

Nếu test tạo dữ liệu ngẫu nhiên, ghi seed của từng lần chạy và cho phép phát lại seed đó. Seed giúp tái tạo chuỗi dữ liệu nhưng không tự tái tạo thứ tự thread, trạng thái mạng hoặc tải nền. Với lỗi phụ thuộc thứ tự thực thi, cần ghi cả thứ tự test và worker assignment.

Không dùng một seed cố định duy nhất trong mọi kiểm thử dài hạn nếu mục tiêu là khám phá nhiều trường hợp ngẫu nhiên. Có thể dùng seed xác định cho tái hiện lỗi và tiếp tục chạy các seed khác trong bộ kiểm thử định kỳ. Lưu seed nào gây lỗi để tạo test hồi quy có đầu vào ổn định.

### 4.3. Tăng quan sát đúng điểm

Thêm log có cấu trúc, correlation ID, trace span, metric và thời điểm ở ranh giới quan trọng. Ví dụ: thời gian chờ connection pool, thời gian gọi API, số lần retry, trạng thái transaction và worker ID. Log nên cho biết sự kiện nào xảy ra trước/sau, không chỉ ghi một thông báo chung như “operation failed”.

Instrumentation cũng có thể thay đổi timing. Tránh thêm sleep hoặc breakpoint vào lần đo chuẩn; bật debug trace ở một lần tái hiện riêng và ghi rõ cấu hình đó. Nếu tăng log làm lỗi biến mất, đó có thể là dấu hiệu race condition hoặc timing sensitivity cần điều tra.

## 5. Điều tra lỗi chỉ xuất hiện trên một môi trường

Đừng chỉ so sánh tên môi trường như “Linux” và “Windows”. Thu thập manifest thực tế của runner và dịch vụ, sau đó so sánh từng chiều.

| Chiều khác biệt | Ví dụ nguyên nhân | Cách kiểm tra |
|---|---|---|
| Hệ điều hành/filesystem | Phân biệt hoa thường, path separator, quyền thực thi, newline | Kiểm tra tên file, quyền, đường dẫn và lệnh shell |
| Runtime/compiler | Thay đổi hành vi, warning, xử lý concurrency hoặc API | Ghi phiên bản chính xác; chạy cùng test trên từng phiên bản |
| Browser/driver | Khác engine, timing, rendering hoặc API hỗ trợ | Pin browser/driver; lưu console và network log |
| Locale/timezone | Định dạng ngày, số, ký tự và thời điểm hết hạn | Ghi locale/timezone; chạy test với cấu hình cố định và ma trận cần thiết |
| Dependency | Lockfile khác, package manager khác, binary tải động | Cài sạch theo lockfile; so sánh dependency tree và checksum |
| Database/service | Khác phiên bản, extension, collation, isolation level | So sánh image, schema, cấu hình và query plan liên quan |
| Tài nguyên | CPU/RAM/IO/connection limit khác nhau | Đo mức đỉnh, quota, pool và thời gian chờ |
| Mạng | DNS, proxy, TLS, rate limit, latency hoặc firewall | Dùng request ID, trace, log proxy và đo thời gian kết nối |
| Bảo mật/quyền | User runner thiếu quyền, certificate hoặc secret khác | So sánh danh tính job và quyền tối thiểu được cấp |
| Cache/artifact | Cache cũ hoặc build không giống nhau | Chạy clean build; ghi cache key và artifact digest |

Chạy test trên cùng commit trong môi trường lỗi và môi trường đạt. Nếu có thể, dùng cùng container image hoặc toolchain để giảm khác biệt. Tuy nhiên, container không thay thế được kiểm tra native khi sản phẩm hỗ trợ nhiều hệ điều hành; mount filesystem, network, kiến trúc CPU và giới hạn tài nguyên vẫn có thể khác.

Không giả định CI là nguồn chân lý và máy cá nhân là sai, hoặc ngược lại. Cả hai đều là môi trường cần được mô tả. Nếu sản phẩm cam kết hỗ trợ một nền tảng, lỗi chỉ xuất hiện trên nền tảng đó vẫn là lỗi cần xử lý.

## 6. Phân biệt defect sản phẩm, lỗi test và lỗi hạ tầng

Một triệu chứng giống nhau có thể đến từ nhiều lớp. Phân loại đúng giúp chọn người xử lý và tránh dùng retry để che defect.

| Nhóm | Dấu hiệu thường gặp | Bằng chứng cần tìm | Hướng xử lý |
|---|---|---|---|
| Defect sản phẩm | Hành vi vi phạm yêu cầu, thường có điều kiện tái hiện hoặc trace chỉ ra logic sai | Expected/actual, request/trace, dữ liệu và test xác nhận | Tạo defect, sửa logic và thêm regression test |
| Lỗi thiết kế test | Phụ thuộc thứ tự, assertion không đúng, fixture dùng chung hoặc chờ cố định | Test chạy riêng so với chạy trong suite, trạng thái fixture, lịch thực thi | Sửa test, cô lập dữ liệu và đồng bộ theo điều kiện |
| Lỗi dữ liệu/môi trường | Chỉ fail với seed, schema, locale, quyền hoặc cấu hình nhất định | Environment manifest, seed, migration và config diff | Chuẩn hóa hoặc bổ sung môi trường kiểm thử |
| Lỗi hạ tầng | Runner mất kết nối, OOM, dịch vụ gián đoạn hoặc quota bị chạm | Runner event, metric, service log, exit code | Khắc phục hạ tầng và chạy lại có kiểm soát |
| Dependency bên ngoài | API sandbox, DNS hoặc dịch vụ dùng chung không ổn định | Trace, status phía dịch vụ, latency và lịch sự cố | Dùng stub phù hợp cho test tầng thấp; quản lý dependency tích hợp |

Không phân loại lỗi là hạ tầng chỉ vì nó xảy ra trên CI. Nếu ứng dụng không xử lý đúng một lỗi mạng được phép xảy ra, phần xử lý lỗi đó vẫn có thể là defect sản phẩm. Tương tự, không gọi test flaky khi lỗi assertion tái hiện ổn định trong cùng điều kiện.

## 7. Điều tra race condition và phụ thuộc thứ tự

Race condition xuất hiện khi kết quả phụ thuộc vào thứ tự hoặc thời điểm các thao tác đồng thời. Dấu hiệu thường gặp:

- Test pass khi chạy riêng nhưng fail khi chạy cùng suite.
- Lỗi tăng khi số worker hoặc tải tăng.
- Log cho thấy thao tác đọc/ghi chồng lấn hoặc trạng thái thay đổi ngoài dự kiến.
- Retry làm lỗi biến mất nhưng không có thay đổi mã nguồn.
- Test chỉ fail ở runner chậm hoặc nhanh hơn do timing khác nhau.

Quy trình kiểm tra:

1. Chạy test lỗi riêng lẻ với cùng dữ liệu và seed.
2. Chạy cùng test cùng nhóm test có khả năng chia sẻ trạng thái.
3. Đảo thứ tự hoặc thay đổi số worker có kiểm soát.
4. Kiểm tra fixture, global state, database row, file, port, queue và tài khoản dùng chung.
5. Ghi timestamp và worker ID ở các thao tác đọc/ghi quan trọng.
6. Tạo dữ liệu hoặc namespace riêng theo test/worker, rồi xác minh lỗi còn xuất hiện không.

Nếu tài nguyên phải dùng chung, xác định cơ chế đồng bộ và phạm vi khóa. Khóa toàn cục có thể giảm race condition nhưng làm mất lợi ích chạy song song. Nên cô lập dữ liệu hoặc thu hẹp vùng đồng bộ khi có thể.

Tránh dùng `sleep` để ép thứ tự. Sleep chỉ thay đổi xác suất timing và có thể làm lỗi khó tái hiện hơn. Dùng barrier, latch, event hoặc điều kiện đồng bộ có timeout rõ ràng để tạo đúng tình huống cạnh tranh.

## 8. Điều tra timeout, tải và giới hạn tài nguyên

Timeout không tự cho biết thành phần nào chậm. Chia thời gian tổng thành các đoạn: khởi động runner, khởi tạo dịch vụ, lấy connection, gửi request, xử lý server, chờ queue và cleanup. Trace hoặc metric theo từng đoạn giúp xác định phần thời gian bị tiêu thụ.

Kiểm tra:

- CPU/RAM trung bình và đỉnh, OOM event, throttling và swap.
- Disk I/O, dung lượng tạm và thời gian ghi artifact.
- Số kết nối database, pool wait, lock, deadlock và query latency.
- Request rate, API quota, rate limit, DNS/TLS/connect timeout và latency mạng.
- Queue depth, thời gian chờ worker và số job đồng thời.
- Timeout từng test, timeout dịch vụ và timeout toàn job.

Phân biệt **queue time** với **execution time**. Job chờ runner lâu không phải là test thực thi chậm. Tăng timeout test không giải quyết tình trạng runner thiếu capacity. Ngược lại, nếu test đang chờ connection hoặc dịch vụ, tăng timeout có thể chỉ che một nút thắt cần sửa.

So sánh tải ở lần fail và lần pass. Nếu chỉ fail khi có nhiều pipeline chạy đồng thời, thử giới hạn concurrency trong môi trường thử nghiệm và quan sát connection pool, CPU/RAM và latency. Sau đó kiểm tra khả năng mở rộng của hệ thống; không coi giảm concurrency là bản sửa cuối cùng nếu nó chỉ né được defect.

## 9. Kiểm tra dữ liệu, trạng thái và dịch vụ phụ trợ

Máy phát triển thường chứa dữ liệu tồn tại lâu ngày, còn CI tạo môi trường sạch. Test có thể vô tình dựa vào bản ghi cũ, thứ tự ID hoặc trạng thái còn lại từ lần chạy trước.

Hãy xác minh:

- Database có được tạo mới hoặc reset theo cùng quy trình không?
- Migration có chạy đầy đủ và đúng phiên bản không?
- Fixture có phụ thuộc vào thứ tự test hoặc ID tự tăng không?
- Test có dùng chung tenant, account, session, bucket, queue hoặc file không?
- Cleanup có chạy khi test fail, timeout hoặc bị hủy không?
- Dữ liệu có bị job khác thay đổi trong khi test đang chạy không?
- Dịch vụ phụ trợ có cùng phiên bản và trạng thái sẵn sàng không?

Dùng dữ liệu tổng hợp và seed có thể phát lại. Cấp namespace theo run ID, môi trường và shard, ví dụ `run42-linux-shard2`, để các worker không ghi đè trạng thái của nhau. Với dịch vụ dùng chung, ghi lại phiên bản, endpoint, health status và giới hạn tài nguyên.

## 10. Cách tiếp cận khi không thể tái hiện trên máy cá nhân

Nếu lỗi chỉ xuất hiện trên CI, không nên cố làm cho máy cá nhân “giống CI” bằng nhiều thay đổi không được ghi nhận. Thay vào đó, dùng bằng chứng để tái tạo từng phần điều kiện:

1. Checkout đúng commit đã fail và xác nhận working tree sạch.
2. Đọc environment manifest của runner: OS, kiến trúc, runtime, dependency và image.
3. Dùng cùng lệnh, tham số, seed, timezone, locale và số worker.
4. Khởi chạy cùng phiên bản dịch vụ phụ trợ hoặc container tương đương.
5. Tái tạo dữ liệu ban đầu và trạng thái cache có liên quan.
6. Chạy test đơn lẻ, rồi chạy trong cùng suite/shard để kiểm tra phụ thuộc thứ tự.
7. Nếu vẫn không tái hiện, chạy trên runner cùng loại hoặc môi trường staging có tài nguyên tương đương.
8. Ghi lại điều kiện nào chưa thể tái tạo và mức độ chắc chắn của kết luận.

Không đóng lỗi chỉ vì test pass trên máy cá nhân. Có thể giữ trạng thái “chưa tái hiện được” với bằng chứng ban đầu, mức độ ảnh hưởng, số lần thử và kế hoạch thu thập thêm dữ liệu. Nếu lỗi ảnh hưởng đến luồng quan trọng, cần đánh giá rủi ro dựa trên bằng chứng hiện có và chính sách phát hành.

## 11. Quy trình xử lý lỗi đặc thù môi trường

Với lỗi chỉ xuất hiện trên một môi trường, thực hiện theo trình tự:

1. **Xác nhận phạm vi hỗ trợ:** môi trường đó có nằm trong cam kết sản phẩm hoặc ma trận phát hành không?
2. **Xác minh nhãn môi trường:** lấy phiên bản thực tế từ runner, không chỉ dựa vào tên job.
3. **So sánh manifest:** xác định khác biệt về OS, runtime, dependency, browser, database, locale, quyền và tài nguyên.
4. **Thu hẹp chiều khác biệt:** giữ nguyên commit và test, thay một yếu tố mỗi lần khi có thể.
5. **Tái hiện trên môi trường mục tiêu:** chạy lại cùng test và giữ bằng chứng.
6. **Sửa đúng lớp:** mã nguồn, test, cấu hình, dữ liệu, image hoặc hạ tầng tùy nguyên nhân đã xác minh.
7. **Kiểm tra chéo:** chạy trên môi trường lỗi và ít nhất một môi trường đại diện khác để phát hiện hồi quy.
8. **Cập nhật ma trận:** thêm hoặc điều chỉnh test nếu khác biệt môi trường là một rủi ro cần kiểm soát lâu dài.

Nếu sản phẩm không hỗ trợ môi trường gây lỗi, nhóm vẫn cần xác định liệu đó là môi trường ngoài phạm vi hay cấu hình triển khai thực tế đang dùng nhầm. Ghi rõ quyết định hỗ trợ và giới hạn thay vì âm thầm bỏ qua lỗi.

## 12. Retry, quarantine và cách tránh che giấu lỗi

Retry có thể hữu ích để thu thập thêm dữ liệu hoặc phục hồi một gián đoạn hạ tầng đã xác định. Nhưng retry cũng có thể che lỗi sản phẩm hoặc race condition nếu chỉ hiển thị kết quả cuối.

Quy tắc nên áp dụng:

- Lưu kết quả attempt đầu tiên và mọi retry.
- Giới hạn số lần retry và ghi rõ lý do được phép retry.
- Phân biệt retry do lỗi hạ tầng với retry do test assertion fail.
- Theo dõi tỷ lệ `retry_pass` theo test, môi trường và phiên bản.
- Không chuyển test thành pass sạch khi nó chỉ pass sau retry.
- Không tăng timeout hoặc retry vô hạn để đạt pipeline xanh.

Nếu cần quarantine một test để bảo vệ luồng phát hành, ghi rõ test ID, owner, lý do, phạm vi ảnh hưởng, ticket, thời hạn xem xét và test thay thế nếu có. Test bị quarantine vẫn xuất hiện trong report và dashboard; không được xóa khỏi thống kê chất lượng.

Chỉ gỡ quarantine sau khi có bằng chứng: nguyên nhân đã được sửa, test chạy ổn định qua số lần phù hợp, và các môi trường bắt buộc đều được xác minh. Nếu lỗi chỉ do hạ tầng, ghi rõ điều kiện đó và cách bảo đảm hạ tầng được theo dõi.

## 13. Quyết định mức độ ưu tiên và quản lý defect

Mức độ ưu tiên không chỉ phụ thuộc vào việc lỗi có tái hiện được hay không. Cần xem xét ảnh hưởng người dùng, phạm vi môi trường, khả năng mất dữ liệu, bảo mật, tần suất quan sát và khả năng có đường vòng.

| Mức đánh giá | Ví dụ | Hành động gợi ý |
|---|---|---|
| Nghiêm trọng | Lỗi dữ liệu, giao dịch sai, lỗ hổng bảo mật hoặc luồng phát hành trọng yếu | Chặn phát hành theo chính sách, điều tra ngay và giữ bằng chứng đầy đủ |
| Cao | Chức năng chính fail trên môi trường được hỗ trợ hoặc CI không thể xác minh release | Ưu tiên xử lý, chỉ cho phép ngoại lệ theo phê duyệt rõ ràng |
| Trung bình | Lỗi có workaround, phạm vi hẹp hoặc chỉ ảnh hưởng một cấu hình ít dùng nhưng vẫn được hỗ trợ | Ghi owner, thời hạn và điều kiện chấp nhận rủi ro |
| Thấp | Vấn đề ít ảnh hưởng, không chặn luồng quan trọng và có bằng chứng rõ | Đưa vào backlog và theo dõi xu hướng |

Đây là khung tham khảo; dùng thang severity/priority chính thức của tổ chức nếu đã có. Không hạ mức độ chỉ vì lỗi khó tái hiện. Một lỗi hiếm nhưng gây mất dữ liệu vẫn có thể có tác động nghiêm trọng.

Defect nên lưu: điều kiện đã biết, tỷ lệ tái hiện, môi trường, bước thực hiện, expected/actual, bằng chứng, giả thuyết hiện tại, điều chưa biết, owner và bước tiếp theo. Cập nhật kết luận khi có dữ liệu mới; phân biệt giả thuyết với nguyên nhân đã xác minh.

## 14. Sơ đồ quyết định điều tra

```mermaid
flowchart TD
    A[Nhận test hoặc pipeline failure] --> B[Lưu log, report, run và environment manifest]
    B --> C{Lỗi có tái hiện trong cùng điều kiện?}
    C -->|Có| D[Thu hẹp test, dữ liệu và thay đổi liên quan]
    C -->|Không| E[Chạy lặp có kiểm soát và tăng quan sát]
    E --> F{Có điều kiện liên quan rõ?}
    F -->|Chưa| G[Giữ trạng thái chưa xác định, bổ sung bằng chứng]
    F -->|Có| H[So sánh môi trường, tải, seed và thứ tự]
    D --> I[Phân loại defect, test, dữ liệu hay hạ tầng]
    H --> I
    G --> E
    I --> J[Khắc phục đúng lớp và thêm regression test]
    J --> K[Xác minh trên môi trường từng phát hiện lỗi]
    K --> L{Đạt tiêu chí ổn định?}
    L -->|Không| E
    L -->|Có| M[Cập nhật defect, bằng chứng và trạng thái]
```

Sơ đồ thể hiện một vòng điều tra có thể lặp lại. Nếu chưa có đủ bằng chứng, kết quả hợp lệ là tiếp tục quan sát và giữ trạng thái chưa xác định, không ép kết luận chỉ để đóng ticket.

## 15. Ví dụ 1: Test chỉ fail trên Linux

Một test đọc file cấu hình pass trên máy Windows nhưng fail trên runner Linux với lỗi “file not found”. Cùng commit và test được dùng ở cả hai nơi.

Các bước điều tra:

1. Lưu đường dẫn thực tế mà test tìm kiếm và tên file trong artifact build.
2. So sánh filesystem: Linux phân biệt hoa thường, còn cấu hình mặc định trên một số hệ thống Windows không phân biệt.
3. Phát hiện test tham chiếu `Config.json` trong khi file trong repository tên `config.json`.
4. Sửa tên tham chiếu để khớp chính xác và kiểm tra các đường dẫn tương tự.
5. Chạy test trên Linux và Windows, sau đó chạy suite liên quan trong CI.

Trong ví dụ này, lỗi có thể tái hiện ổn định trên Linux; nó không phải flaky test. Việc Windows pass không chứng minh file reference đúng trên mọi nền tảng được hỗ trợ.

## 16. Ví dụ 2: Test thỉnh thoảng timeout trên CI

Một integration test gọi API thanh toán sandbox thất bại 3 lần trong 40 lần chạy trên CI. Lần lỗi có thời lượng gần bằng timeout cấu hình; local không gặp lỗi.

Nhóm có thể:

1. Giữ request ID, trace, service log và timestamp của cả ba lần fail.
2. So sánh latency của span gọi sandbox giữa lần fail và pass.
3. Ghi queue time, số worker, connection pool và tải nền của runner.
4. Chạy lại cùng commit với số worker cố định và cùng seed; không đổi timeout ngay lập tức.
5. Nếu trace cho thấy sandbox phản hồi chậm, xác minh log phía sandbox hoặc chạy một phép thử đối chứng với stub ở tầng unit/component.
6. Giữ integration test thật để tiếp tục kiểm tra hợp đồng và độ tin cậy của kết nối; không thay tất cả bằng stub.

Nếu nguyên nhân là sandbox bên ngoài, phân loại lần lỗi đó là dependency/hạ tầng theo bằng chứng. Nếu ứng dụng không xử lý timeout đúng theo yêu cầu, tạo defect sản phẩm riêng. Hai vấn đề có thể cùng tồn tại.

## 17. Xác minh bản sửa

Một bản sửa chỉ được xem là có hiệu quả khi kiểm tra được điều kiện từng gây lỗi và các tác động liên quan.

Trước khi xác nhận:

- Có test hồi quy tái hiện lỗi hoặc một kịch bản kiểm tra thay thế có lý do rõ ràng.
- Test mới fail trước bản sửa nếu lỗi có thể tái hiện ở revision cũ.
- Test đạt sau bản sửa trên môi trường từng phát hiện lỗi.
- Đã chạy lặp đủ để đánh giá lỗi intermittent theo rủi ro và tần suất quan sát.
- Đã kiểm tra môi trường đại diện khác để tránh sửa riêng một nền tảng và gây hồi quy nơi khác.
- Đã chạy các test liên quan và quality gate bắt buộc.
- Report, log, seed, commit và artifact sau sửa được liên kết với defect.

Với lỗi hiếm, không nên tuyên bố “đã hết lỗi” chỉ vì không thấy lỗi trong một số lần chạy. Mô tả chính xác số lần thử, điều kiện, thời gian quan sát và giới hạn còn lại. Có thể kết luận “không tái hiện trong 100 lần chạy trên runner X với cấu hình Y” thay vì khẳng định tuyệt đối.

## 18. Theo dõi sau khi đóng defect

Một số lỗi chỉ xuất hiện khi tải, thời gian hoặc trạng thái môi trường tích lũy. Sau khi đóng defect, theo dõi thêm trong các pipeline phù hợp:

- Tỷ lệ fail và retry theo test, module, shard và môi trường.
- Thời lượng p50/p95 và số lần timeout.
- Runner OOM, mất kết nối, quota và dịch vụ phụ trợ.
- Số test bị quarantine, tuổi ticket và thời hạn xử lý.
- Tỷ lệ lỗi tái xuất hiện sau nâng cấp runtime, dependency hoặc image.

Nếu cùng lỗi xuất hiện lại, liên kết lần mới với defect cũ và so sánh điều kiện. Không tạo nhiều ticket trùng nhau mà không giữ mối quan hệ giữa chúng; đồng thời không gộp các triệu chứng khác nguyên nhân chỉ vì thông báo lỗi giống nhau.

## 19. Checklist xử lý lỗi khó tái hiện

- [ ] Đã lưu bằng chứng của lần fail đầu tiên trước khi retry hoặc dọn môi trường.
- [ ] Đã ghi run ID, commit, test ID, môi trường, shard, worker và thời điểm.
- [ ] Đã mô tả triệu chứng, phạm vi và tần suất quan sát.
- [ ] Đã giữ lại cả kết quả lần đầu và mọi retry.
- [ ] Đã cố định commit, dependency, seed, dữ liệu và cấu hình trong phép tái hiện.
- [ ] Đã chạy lặp có kế hoạch và ghi kết quả từng lần.
- [ ] Đã so sánh manifest thực tế giữa môi trường lỗi và môi trường đạt.
- [ ] Đã kiểm tra thứ tự test, concurrency, tài nguyên, mạng và dịch vụ phụ trợ.
- [ ] Đã phân biệt defect sản phẩm, lỗi test, dữ liệu/môi trường và lỗi hạ tầng.
- [ ] Retry/quarantine có giới hạn, owner, lý do và thời hạn; không che lỗi.
- [ ] Mức độ ưu tiên phản ánh tác động, không chỉ khả năng tái hiện.
- [ ] Bản sửa được xác minh trên môi trường từng phát hiện lỗi và môi trường liên quan.
- [ ] Kết luận nêu rõ số lần thử, phạm vi và giới hạn còn lại.
- [ ] Dashboard và defect được cập nhật để theo dõi tái xuất hiện.

Xử lý lỗi không tái hiện được hoặc chỉ xuất hiện ở một môi trường đòi hỏi kỷ luật về bằng chứng và phép thử có kiểm soát. Khi nhóm giữ lại lần fail đầu tiên, mô tả đúng điều kiện, so sánh môi trường thực tế và xác minh bản sửa trong phạm vi đã xảy ra lỗi, các sự cố khó tái hiện sẽ trở thành vấn đề có thể điều tra, quản lý và cải thiện qua từng vòng kiểm thử.
