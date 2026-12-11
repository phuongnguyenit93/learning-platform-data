# Ngăn test không ổn định quay lại mà không phát hiện

Sửa một flaky test chỉ giải quyết vấn đề trước mắt. Nếu nhóm không giữ lại điều kiện từng làm test thất bại, không có regression phù hợp và không theo dõi kết quả từng attempt trong CI, cùng nguồn biến thiên có thể quay lại sau một thay đổi nhỏ về code, dữ liệu, runner hoặc mức song song. Pipeline vẫn có thể xanh vì retry pass, trong khi failure ban đầu đã bị che khuất.

Ngăn tái phát cần một vòng kiểm soát liên tục: ghi lại failure và điều kiện gây lỗi, biến điều kiện đó thành regression có thể tái lập, loại bỏ nguồn biến thiên ở đúng lớp, thêm guardrail vào code review và CI, rồi theo dõi tín hiệu sau khi test trở lại gate. Mục tiêu không phải ép mọi test chạy tuần tự hoặc tăng timeout cho tất cả; mục tiêu là giữ test ổn định trong điều kiện sử dụng thực tế và tiếp tục phát hiện lỗi sản phẩm.

Bài học này tập trung vào việc duy trì độ ổn định sau khi đã xử lý một flaky test. Nội dung bao gồm thiết kế regression, cô lập dữ liệu và tài nguyên, kiểm soát thời gian/randomness, bảo vệ concurrency, quan sát CI, retry/quarantine có quản lý, ownership và kiểm tra hiệu quả lâu dài.

## Kết quả học tập

Sau bài học, người học có thể:

- Chuyển một flaky failure đã điều tra thành regression có khả năng phát hiện tái phát.
- Lưu điều kiện gây lỗi như seed, test order, mức song song và môi trường.
- Chọn regression ở đúng tầng: unit, integration, contract, concurrency hoặc end-to-end.
- Ngăn state leak và tranh chấp tài nguyên giữa test.
- Kiểm soát clock, randomness, dependency và service readiness.
- Thiết lập CI telemetry để phát hiện fail-then-pass và xu hướng flaky rate.
- Thiết kế retry, quarantine và re-entry gate có thời hạn, owner và bằng chứng.
- Đưa các guardrail phù hợp vào code review, fixture và pipeline template.
- Theo dõi hiệu quả sau sửa và phát hiện flaky test quay lại.
- Phân biệt việc làm test ổn định với việc vô tình che lỗi concurrency của sản phẩm.

## 1. Tái phát flaky test có nghĩa là gì?

Một test được xem là có nguy cơ tái phát khi nguồn biến thiên từng gây failure xuất hiện trở lại hoặc kết quả của test bắt đầu thay đổi giữa các attempt. Tái phát không nhất thiết có cùng stack trace như lần trước. Một thay đổi ở runner, thứ tự test hoặc dependency có thể làm cùng một lỗi gốc biểu hiện bằng một timeout hay assertion khác.

Ví dụ:

- Test từng fail vì hai worker dùng chung một email. Sau khi đổi email theo test ID, một fixture mới lại dùng chung database record.
- Test từng fail do chờ UI bằng sleep cố định. Nhóm thay bằng explicit wait, nhưng một assertion khác vẫn đọc trạng thái trước khi request hoàn tất.
- Test từng fail do test order. Nhóm reset database nhưng bỏ sót static cache hoặc system property.
- Test từng fail khi chạy song song. Nhóm tắt parallel execution, khiến pipeline xanh nhưng race condition của sản phẩm không còn được kiểm tra.
- Retry từng che failure đầu tiên. Một cấu hình CI mới chỉ hiển thị kết quả cuối cùng nên flaky rate không được ghi nhận.

### 1.1. Phân biệt sửa lỗi với phòng ngừa tái phát

| Hoạt động | Mục tiêu | Bằng chứng hoàn tất |
|---|---|---|
| Sửa lỗi trước mắt | Làm failure đã biết biến mất | Test chạy đúng trong điều kiện tái hiện |
| Regression | Phát hiện lại điều kiện từng gây lỗi | Test fail khi tái tạo defect cũ và pass sau fix |
| Guardrail | Ngăn cùng loại lỗi được đưa vào suite | Review rule, fixture hoặc cấu hình tự động kiểm tra |
| Monitoring | Phát hiện dấu hiệu ổn định suy giảm | CI lưu attempt, flaky outcome và xu hướng |
| Governance | Đảm bảo vấn đề có owner và không bị quên | Ticket, thời hạn quarantine và tiêu chí đóng |

Một thay đổi chỉ có thể được xem là đã kiểm soát khi có regression phù hợp và cách phát hiện tái phát trong các lần chạy tiếp theo.

### 1.2. Xác định nguồn lỗi trước khi chọn guardrail

Không dùng cùng một biện pháp cho mọi flaky test. Nếu nguồn lỗi là test data dùng chung, cần namespace và cleanup. Nếu nguồn lỗi là race condition trong sản phẩm, cần regression concurrency và sửa cơ chế đồng bộ. Nếu nguồn lỗi là runner thiếu tài nguyên, cần đo resource pressure và điều chỉnh capacity hoặc scheduling.

Guardrail đặt sai tầng có thể làm test xanh nhưng không bảo vệ được hành vi cần kiểm tra.

## 2. Lưu hồ sơ failure làm cơ sở phòng ngừa

Sau khi điều tra, lưu một hồ sơ đủ để người khác hiểu và tái tạo điều kiện gây lỗi. Không chỉ ghi “đã tăng timeout” hoặc “đã sửa flaky”.

### 2.1. Metadata cần giữ

- Test ID, suite, module và owner.
- Run ID, worker/shard ID và từng attempt.
- Commit, build artifact và dependency version.
- JDK, browser/driver, OS và runner image.
- Service/container image và config revision.
- Test data namespace, fixture version và random seed.
- Test order, mức song song, fork và thread count.
- Timeout, retry policy và thời điểm failure.
- Assertion/exception, log, trace và artifact.
- Điều kiện tái hiện và điều kiện làm failure biến mất.

Metadata cần gắn với đúng attempt. Không lấy thông tin môi trường hiện tại để thay cho metadata của lần failure cũ.

### 2.2. Ghi rõ cơ chế đã xác nhận

Một hồ sơ hữu ích mô tả chuỗi:

~~~text
Điều kiện kích hoạt:
  Hai worker chạy cùng lúc và dùng chung account test.

Cơ chế:
  Worker A cập nhật trạng thái account trong khi worker B đang kiểm tra trạng thái ban đầu.

Biểu hiện:
  Worker B nhận trạng thái đã thay đổi và assertion thất bại.

Sửa:
  Mỗi test dùng account/namespace riêng; test concurrency nghiệp vụ được tách thành case có chủ đích.

Regression:
  Chạy hai test độc lập song song và xác minh dữ liệu không giao thoa.
  Chạy test concurrency có chủ đích để xác minh sản phẩm xử lý cập nhật đồng thời đúng contract.
~~~

Nếu nguyên nhân chưa được xác nhận, ghi rõ giả thuyết và phần còn thiếu. Đừng biến phỏng đoán thành “root cause” chỉ để đóng ticket.

### 2.3. Lưu reproduction input

Giữ lại seed, fixture, thứ tự test, request payload đã được phép lưu và cấu hình có liên quan. Nếu dữ liệu có thể chứa thông tin nhạy cảm, tạo fixture tổng hợp tương đương thay vì lưu dữ liệu thật.

Reproduction input phải đủ nhỏ và ổn định để dùng trong regression. Không phụ thuộc vào một database snapshot khổng lồ hoặc service ngoài không kiểm soát nếu có thể mô phỏng cơ chế ở tầng thấp hơn.

## 3. Thiết kế regression để bắt đúng lỗi cũ

Regression tốt tái hiện điều kiện gây lỗi ở tầng nhỏ nhất có thể, đồng thời giữ một kiểm tra ở tầng cao hơn nếu hành vi xuyên hệ thống quan trọng.

### 3.1. Chọn đúng tầng kiểm thử

| Nguồn lỗi | Regression phù hợp | Bằng chứng cần xác minh |
|---|---|---|
| Logic xử lý thời gian | Unit test với Clock được inject | Kết quả tại thời điểm biên |
| Race condition trong class | Unit/concurrency test có đồng bộ rõ | Invariant sau nhiều lịch thực thi |
| Transaction/database | Integration test với DB thật phù hợp | Commit, rollback, isolation và constraint |
| Contract của service | Contract/API test | Request/response và error contract |
| Test data dùng chung | Integration test chạy song song | Namespace và dữ liệu không giao thoa |
| UI wait/locator | UI test với điều kiện chờ theo trạng thái | Element/action đúng và response hoàn tất |
| Service readiness | Integration/CI smoke test | Health/readiness trước khi test bắt đầu |
| Runner/tooling | CI validation trên runner image | Version, process, exit code và resource |

Không cần biến mọi flaky test thành end-to-end test. Một regression nhỏ, deterministic và tập trung vào cơ chế thường nhanh và dễ bảo trì hơn. Giữ thêm một smoke test ở tầng cao nếu lỗi từng xuất hiện do wiring giữa nhiều thành phần.

### 3.2. Regression phải thất bại khi defect cũ quay lại

Trước khi chấp nhận regression, kiểm tra nó có thực sự nhạy với defect:

1. Xác định điều kiện gây lỗi cũ.
2. Trong môi trường test cô lập, tái tạo điều kiện đó.
3. Xác minh regression thất bại khi áp dụng phiên bản có defect hoặc mô phỏng trạng thái lỗi.
4. Áp dụng fix.
5. Xác minh regression pass.
6. Chạy lại trong điều kiện đại diện, gồm mức song song hoặc thứ tự từng gây lỗi.

Nếu regression luôn pass kể cả khi defect được tái tạo, nó chưa bảo vệ được lỗi đó.

### 3.3. Kiểm tra invariant thay vì chi tiết ngẫu nhiên

Với lỗi concurrency, xác định invariant nghiệp vụ cần luôn đúng. Ví dụ: một mã giao dịch chỉ được ghi nhận một lần; tổng số dư không được mất cập nhật; mỗi message chỉ tạo một kết quả nghiệp vụ theo contract.

Regression nên xác minh invariant sau nhiều request đồng thời. Không chỉ assert một log line hoặc thứ tự thread cụ thể vì scheduling có thể thay đổi hợp lệ.

### 3.4. Tạo lịch thực thi có kiểm soát

Không dùng sleep để cố gắng tạo race condition. Dùng barrier, latch, semaphore hoặc test hook để đồng bộ các thread tại điểm cần kiểm tra.

Ví dụ với Java:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<Result> operation = () -> {
    ready.countDown();
    if (!start.await(5, TimeUnit.SECONDS)) {
        throw new TimeoutException("Workers did not reach start barrier");
    }
    return service.updateBalance(accountId, amount);
};

Future<Result> first = executor.submit(operation);
Future<Result> second = executor.submit(operation);

if (!ready.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Workers were not ready");
}
start.countDown();

Result firstResult = first.get(10, TimeUnit.SECONDS);
Result secondResult = second.get(10, TimeUnit.SECONDS);

assertBalanceInvariant(accountId, firstResult, secondResult);
~~~

Đây là ví dụ khung: cần cấu hình executor, xử lý exception, shutdown và fixture trong test thực tế. Barrier tạo điểm bắt đầu gần đồng thời; nó không bảo đảm một lịch CPU cụ thể. Nếu cần kiểm tra một interleaving cụ thể, đặt test hook ở ranh giới đồng bộ có kiểm soát.

### 3.5. Tránh regression phụ thuộc vào implementation detail

Không assert thứ tự thread, tên thread, thời gian chính xác hoặc số lần scheduler chuyển context nếu đó không phải contract. Regression nên kiểm tra kết quả quan sát được và invariant cần bảo vệ.

## 4. Ngăn state leak và xung đột test data

Một nguồn flaky phổ biến là test để lại trạng thái mà test sau hoặc worker khác nhìn thấy. Phòng ngừa cần được thực hiện trong fixture, namespace và cleanup.

### 4.1. Dùng dữ liệu riêng theo test/run/worker

Tạo ID hoặc namespace ổn định, duy nhất cho từng test invocation. Có thể dùng:

~~~text
test-data/<run-id>/<test-id>/<attempt-id>/
~~~

Đối với dữ liệu nghiệp vụ, dùng key tổng hợp hoặc tenant/schema riêng theo khả năng của hệ thống. Với test concurrency, chỉ chia sẻ dữ liệu khi việc tranh chấp là điều test chủ đích kiểm tra.

### 4.2. Cleanup theo ownership

Cleanup chỉ xóa dữ liệu do test/attempt sở hữu. Tránh câu lệnh xóa theo điều kiện quá rộng như “xóa mọi record test” khi nhiều worker dùng chung database.

Gắn owner tag hoặc namespace vào record, queue message, file và container. Cleanup nên idempotent để có thể chạy lại sau timeout hoặc worker crash.

### 4.3. Reset shared state

- Khôi phục system property sau test.
- Xóa MDC/log context trong finally.
- Reset singleton/cache khi fixture sở hữu chúng.
- Đóng thread pool, executor và browser.
- Xóa file tạm trong thư mục riêng.
- Hoàn tác feature flag hoặc config override của test.

Nếu không thể reset an toàn giữa test, cô lập bằng process hoặc container riêng. Không dùng static mutable state giữa test chạy song song.

### 4.4. Kiểm tra cleanup khi test fail

Cleanup phải chạy cả khi assertion fail, timeout hoặc setup một phần. Dùng try/finally, framework lifecycle hoặc resource scope phù hợp. Tuy nhiên, cleanup không được che exception gốc; ghi lỗi cleanup riêng và giữ trạng thái để điều tra nếu việc xóa có thể phá bằng chứng.

### 4.5. TTL cho dữ liệu mồ côi

Worker có thể chết trước cleanup. Dữ liệu test nên có owner, run ID và TTL hoặc cơ chế garbage collection có kiểm soát. Job cleanup cần xác minh lease/owner trước khi xóa để không xóa tài nguyên đang được attempt khác dùng.

## 5. Kiểm soát thời gian, randomness và thứ tự

Thời gian và randomness là nguồn biến thiên dễ bị bỏ sót. Đưa chúng thành dependency có thể điều khiển và ghi lại.

### 5.1. Inject Clock

Code nghiệp vụ phụ thuộc thời gian nên nhận Clock hoặc abstraction tương đương thay vì gọi trực tiếp thời gian hệ thống ở nhiều nơi.

~~~java
class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Unit test có thể dùng Clock.fixed để kiểm tra chính xác thời điểm biên. Integration test vẫn cần một số trường hợp với clock thật để kiểm tra wiring và timezone.

### 5.2. Ghi và tái sử dụng random seed

Nếu test sinh dữ liệu ngẫu nhiên, ghi seed vào report và log. Khi failure xảy ra, chạy lại với seed đó để tái lập. Đừng cố định một seed duy nhất cho toàn bộ suite nếu mục tiêu là khám phá nhiều input; có thể dùng seed thay đổi theo run nhưng luôn ghi lại seed của từng attempt.

### 5.3. Không phụ thuộc thứ tự không được bảo đảm

Nếu API hoặc collection không cam kết thứ tự, test nên so sánh tập hợp hoặc sắp xếp theo field ổn định trước khi assert. Nếu thứ tự là một phần contract, hãy assert nó rõ ràng.

### 5.4. Quản lý test order

Mặc định nên thiết kế test độc lập với thứ tự. Nếu một workflow cần nhiều bước phụ thuộc, mô hình hóa thành một test scenario có setup/teardown rõ ràng thay vì dựa vào thứ tự ngầm giữa các test case.

Có thể giữ test order cố định để tái lập một failure đã biết, nhưng không dùng nó để che state leak lâu dài.

## 6. Bảo vệ concurrency mà không che lỗi sản phẩm

Một biện pháp phòng ngừa sai có thể khiến suite xanh nhưng làm mất khả năng phát hiện lỗi đồng thời. Phải phân biệt concurrency ngoài ý muốn giữa các test với concurrency hợp lệ trong sản phẩm.

### 6.1. Cô lập test, không tuần tự hóa toàn bộ hệ thống

Nếu hai test cùng ghi một file tạm, tạo thư mục riêng cho từng test. Nếu hai test dùng cùng account và tranh chấp state, cấp account riêng. Những thay đổi này loại bỏ xung đột của test harness.

Không tự động tắt parallel execution cho cả suite nếu lỗi chỉ nằm ở một fixture hoặc tài nguyên cụ thể. Việc tuần tự hóa toàn bộ suite làm tăng thời gian và có thể che race condition cần được kiểm thử.

### 6.2. Giữ concurrency test có chủ đích

Với sản phẩm xử lý nhiều request đồng thời, cần test riêng cho:

- Cập nhật cùng một entity.
- Idempotency khi nhận request lặp.
- Transaction conflict và retry.
- Message redelivery hoặc xử lý song song.
- Lock, lease và ownership.
- Giới hạn tài nguyên khi tải tăng.

Test cần tạo concurrency theo cách có kiểm soát, assert invariant nghiệp vụ và giữ trace/log đủ để điều tra.

### 6.3. Tách resource contention của test khỏi race của sản phẩm

Ví dụ, nếu hai test dùng chung một account, hãy cấp account riêng để kiểm tra suite isolation. Sau đó tạo một concurrency test riêng dùng cùng account có chủ đích để kiểm tra hành vi cập nhật đồng thời của sản phẩm. Hai mục tiêu cần được kiểm soát và báo cáo riêng.

### 6.4. Dùng lock có phạm vi hẹp

Nếu một tài nguyên không thể cô lập ngay, dùng lock ở đúng tài nguyên và ghi nhận lý do. Lock phải bao phủ cả thao tác setup, execute và cleanup cần bảo vệ. Có kế hoạch bỏ lock khi fixture hoặc sản phẩm đã được sửa để tránh khóa lâu dài ngoài ý muốn.

## 7. Dependency và môi trường có thể tái lập

Flaky test có thể quay lại khi dependency hoặc runner thay đổi dù code test không đổi. Cần giảm biến động môi trường và lưu version thực tế.

### 7.1. Pin version quan trọng

- JDK vendor/version và JVM options.
- Browser và driver.
- Container image bằng tag bất biến hoặc digest khi phù hợp.
- Gradle/Maven Wrapper.
- Plugin và dependency test.
- Database/broker/service image.
- Locale, timezone và encoding.

Pin version không có nghĩa giữ mãi phiên bản cũ. Nó giúp thay đổi có chủ đích, review được và có thể rollback khi phát sinh failure.

### 7.2. Readiness thay cho sleep

Service container cần health/readiness check trước khi test chạy. Kiểm tra đúng điều kiện ứng dụng sẵn sàng nhận request, không chỉ process đã mở port.

Với dependency bất đồng bộ, chờ trạng thái có ý nghĩa và có deadline. Không poll quá dày hoặc tạo side effect mỗi lần poll.

### 7.3. Dependency ngoài

Với API ngoài không ổn định, quyết định rõ test nào cần xác minh tích hợp thật và test nào có thể dùng stub/contract test. Không dùng mock để thay thế toàn bộ integration coverage; cũng không để mọi unit test phụ thuộc internet hoặc sandbox.

### 7.4. Ghi metadata môi trường

Mỗi CI run nên lưu runner image, JDK, browser, dependency version, config revision và service image. Khi flaky rate tăng sau một thay đổi môi trường, nhóm có thể khoanh vùng mà không phải suy đoán.

## 8. CI telemetry để phát hiện flaky test quay lại

Một test có thể trở nên flaky nhiều tuần sau khi sửa. CI cần giữ dữ liệu attempt và phát hiện sự suy giảm trước khi failure trở thành nhiễu thường xuyên.

### 8.1. Lưu outcome của từng attempt

Tách rõ:

- Pass lần đầu.
- Fail rồi pass sau retry.
- Fail mọi attempt.
- Skip/disabled.
- Abort/cancel/timeout ở cấp job.

Fail rồi pass phải được ghi nhận là tín hiệu flaky hoặc retried pass, không chỉ hiển thị kết quả xanh cuối cùng.

### 8.2. Chỉ số theo dõi

- Số test có ít nhất một fail-then-pass.
- Flaky rate theo test, suite, module và owner.
- Số attempt trên mỗi test.
- Failure rate theo runner image/JDK/browser.
- Failure rate theo worker count, shard và test order.
- Tỷ lệ timeout, assertion failure, infrastructure failure và tool crash.
- Thời gian test nằm trong quarantine.
- Thời gian từ phát hiện đến khắc phục.
- Số lần tái phát sau khi đã đóng defect.

### 8.3. Đặt ngưỡng theo rủi ro

Không có một ngưỡng flaky rate phù hợp cho mọi suite. Test smoke trên luồng thanh toán quan trọng có thể cần chính sách nghiêm hơn test visual không blocking. Chọn ngưỡng dựa trên:

- Tác động nếu lỗi sản phẩm bị bỏ sót.
- Tần suất chạy và cỡ mẫu.
- Mức độ nhiễu pipeline hiện tại.
- Khả năng phân loại failure tự động.
- Thời gian và chi phí điều tra.

Đừng đặt ngưỡng dựa trên một tuần dữ liệu ít attempt. Ghi rõ số lần chạy cùng tỷ lệ.

### 8.4. Dashboard cần dẫn đến hành động

Dashboard hữu ích khi hiển thị test, owner, failure category, attempt history, runner/environment và ticket liên quan. Một bảng xếp hạng chỉ có phần trăm nhưng không có owner hoặc đường dẫn bằng chứng sẽ khó tạo ra thay đổi.

### 8.5. Phát hiện thay đổi đột ngột

Theo dõi thay đổi flaky rate sau:

- Commit hoặc release.
- Runner image update.
- JDK/browser upgrade.
- Thay đổi mức song song.
- Dependency/container image update.
- Thay đổi fixture hoặc test framework.

Đối chiếu với baseline trong điều kiện tương đương. Một thay đổi đồng thời chỉ là tín hiệu điều tra, cần xác nhận cơ chế trước khi quy trách nhiệm.

## 9. Retry không được che giấu tái phát

Retry có thể giúp pipeline tiếp tục khi gặp lỗi hạ tầng transient, nhưng retry làm mất khả năng phát hiện nếu chỉ giữ kết quả cuối.

### 9.1. Ghi cả lần fail đầu tiên

Mỗi attempt phải có ID và artifact riêng. Report tổng hợp thể hiện:

~~~text
Test: OrderApiTest.createOrder
Attempt 1: FAILED - connection timeout
Attempt 2: PASSED
Final classification: RETRIED_PASS / FLAKY_CANDIDATE
Evidence: links to both attempt artifacts
~~~

Không thay failure đầu tiên bằng pass cuối cùng.

### 9.2. Phân loại lý do retry

Retry policy nên phân biệt:

- Infrastructure transient đã nhận diện.
- Worker crash hoặc mất kết nối.
- Test assertion failure.
- Timeout chưa rõ nguyên nhân.
- Product error hoặc business response sai.

Không retry assertion fail như một thao tác mặc định. Với lỗi chưa rõ, retry có giới hạn để thu thêm bằng chứng nhưng phải giữ trạng thái chưa xác định.

### 9.3. Giới hạn retry và backoff

Đặt số lần retry tối đa, deadline tổng thể và backoff phù hợp. Retry đồng loạt có thể làm tăng tải dependency đang lỗi. Dùng jitter nếu nhiều worker cùng retry một service.

Retry không được tạo side effect trùng. Dùng idempotency key hoặc đối soát trước khi thực thi lại các thao tác tạo dữ liệu/giao dịch.

### 9.4. Gate dựa trên kết quả ban đầu và phân loại

Với suite quan trọng, có thể giữ gate fail nếu test fail lần đầu dù retry pass, hoặc yêu cầu phân loại failure trước khi chấp nhận run. Chính sách cụ thể tùy mức rủi ro, nhưng không nên biến mọi retried pass thành pass bình thường.

## 10. Quarantine có quản lý và đưa test trở lại gate

Quarantine có thể giảm nhiễu trong lúc sửa nhưng phải là trạng thái tạm thời có trách nhiệm rõ.

### 10.1. Thông tin bắt buộc

- Test ID và suite.
- Lý do quarantine và bằng chứng failure.
- Phân loại tạm thời: test, product, infra hay chưa rõ.
- Owner chịu trách nhiệm.
- Ticket/defect liên quan.
- Ngày bắt đầu và hạn xem xét.
- Job riêng tiếp tục chạy test.
- Điều kiện đưa test trở lại gate.

### 10.2. Không quarantine để che defect sản phẩm

Nếu failure có thể cho thấy dữ liệu mất, giao dịch trùng, race condition hoặc vi phạm invariant, cần xử lý như rủi ro sản phẩm. Có thể tách test ra khỏi gate chỉ khi có đánh giá rủi ro và kiểm soát thay thế phù hợp.

### 10.3. Tự động nhắc hạn

CI hoặc hệ thống quản lý test có thể cảnh báo khi quarantine sắp hết hạn, ticket không có cập nhật hoặc test không còn được chạy. Trạng thái quarantine không nên tồn tại vô thời hạn mà không có quyết định mới.

### 10.4. Tiêu chí re-entry

Trước khi đưa test trở lại gate:

1. Fix hoặc guardrail đã được review.
2. Regression tái hiện điều kiện cũ và bắt được defect.
3. Test chạy lặp trong điều kiện đại diện.
4. Test chạy theo thứ tự/mức song song từng gây failure.
5. Attempt history không còn failure không giải thích được trong mẫu đã xác định.
6. Owner xác nhận bằng chứng và cập nhật ticket.

Số lần lặp cần dựa trên tần suất failure trước đó và mức độ rủi ro, không dùng một con số chung cho mọi test.

## 11. Guardrail trong code review và thiết kế test

Phòng ngừa hiệu quả nhất là phát hiện pattern rủi ro ngay khi viết hoặc sửa test.

### 11.1. Checklist review test

Reviewer nên kiểm tra:

- Test có độc lập với test khác không?
- Test data có namespace riêng không?
- Có dùng sleep cố định thay cho điều kiện chờ không?
- Assertion có phụ thuộc thứ tự không được bảo đảm không?
- Clock/random seed có kiểm soát và ghi nhận không?
- Cleanup có chạy khi fail/timeout không?
- Resource có được đóng và reset không?
- Parallel execution có thể gây ghi đè dữ liệu không?
- Retry có giữ artifact và failure ban đầu không?
- Test có kiểm tra contract/invariant thay vì implementation detail không?

### 11.2. Fixture chuẩn dùng chung

Tạo fixture/helper được kiểm tra kỹ cho:

- Tạo dữ liệu riêng theo invocation.
- Tạo và cleanup namespace.
- Inject Clock hoặc random generator.
- Chờ service readiness.
- Thu log/trace theo attempt.
- Quản lý browser/driver và container lifecycle.
- Khôi phục system property và thread context.

Fixture dùng chung giảm lỗi lặp lại nhưng cũng có thể trở thành nguồn lỗi chung. Cần có test cho fixture và tài liệu về lifecycle/ownership.

### 11.3. Static analysis và lint

Có thể dùng rule hoặc custom lint để phát hiện một số pattern:

- Thread.sleep trong test.
- Hard-coded shared filename hoặc account.
- Không có timeout cho wait/polling.
- Dùng current time trực tiếp trong logic test cần deterministic.
- Retry annotation không có lý do hoặc policy.
- Tài nguyên mở nhưng không đóng.

Không phải mọi sleep hoặc shared resource đều sai. Rule nên có phạm vi và cơ chế suppress kèm lý do, tránh tạo cảnh báo nhiễu khiến reviewer bỏ qua.

### 11.4. Template test mới

Template nên yêu cầu rõ arrange/act/assert, test data ownership, timeout, cleanup và evidence. Với test bất đồng bộ, template nên khuyến khích chờ trạng thái nghiệp vụ thay vì sleep.

## 12. Kiểm tra sức khỏe test suite định kỳ

Flaky test có thể quay lại dần dần khi code, dependency và hạ tầng thay đổi. Cần một nhịp review suite riêng.

### 12.1. Review theo chu kỳ

Theo chu kỳ phù hợp với tần suất chạy:

- Xem test fail-then-pass và failure lặp.
- Kiểm tra quarantine quá hạn.
- Xác định test có thời gian chạy tăng bất thường.
- So sánh flaky rate trước/sau thay đổi môi trường.
- Kiểm tra fixture/helper dùng chung.
- Xem test không còn chạy hoặc không còn assertion có ý nghĩa.
- Cập nhật owner và ticket.

### 12.2. Theo dõi test chậm và timeout

Test chậm không nhất thiết flaky, nhưng duration tăng có thể là tín hiệu sớm của latency regression hoặc resource contention. Theo dõi median và tail duration, không chỉ trung bình.

Timeout cần gắn với SLA hoặc giới hạn nghiệp vụ phù hợp. Không tăng timeout tự động mỗi khi test fail.

### 12.3. Kiểm tra test sau thay đổi nền tảng

Khi nâng JDK, browser, database, runner image hoặc test framework, chạy một bộ kiểm tra ổn định:

- Smoke test.
- Test từng flaky trước đây.
- Suite có concurrency.
- Test phụ thuộc time/locale.
- Test dùng container hoặc external dependency.

Giữ baseline để so sánh và ghi lại version thực tế của runner.

## 13. Ví dụ vòng phòng ngừa tái phát

### 13.1. Shared account gây fail khi chạy song song

**Failure cũ:** hai test dùng cùng account; một test đổi trạng thái trong khi test kia assert trạng thái ban đầu.

**Fix:** tạo account riêng theo test invocation.

**Regression:**

1. Chạy hai test song song với account riêng.
2. Xác minh mỗi test chỉ đọc/ghi account của mình.
3. Chạy test concurrency riêng với một account chung có chủ đích.
4. Xác minh invariant của sản phẩm khi hai request cùng cập nhật account.

**Guardrail:** fixture bắt buộc nhận invocation ID; code review kiểm tra hard-coded test account; CI lưu worker và data namespace.

### 13.2. UI wait gây timeout thất thường

**Failure cũ:** test dùng sleep 1 giây rồi kiểm tra alert.

**Fix:** chờ alert visible và response hoàn tất với deadline.

**Regression:** mô phỏng response chậm trong môi trường test; xác minh test chờ đến khi điều kiện đúng và vẫn fail khi quá deadline.

**Guardrail:** lint cảnh báo sleep trong UI test; fixture cung cấp wait helper; CI lưu browser trace của failure.

### 13.3. Random seed không được lưu

**Failure cũ:** dữ liệu ngẫu nhiên tạo ra trường hợp biên nhưng không thể tái lập.

**Fix:** ghi seed cho mỗi attempt và hỗ trợ truyền seed khi chạy lại.

**Regression:** giữ seed từng gây lỗi làm test case cố định; tiếp tục chạy thêm seed mới trong job khám phá.

**Guardrail:** reporter luôn ghi seed; CI artifact lưu seed và input đã sanitize.

### 13.4. Retry che lỗi network hoặc sản phẩm

**Failure cũ:** attempt đầu fail, retry pass và pipeline chỉ báo xanh.

**Fix:** lưu trạng thái từng attempt và phân loại fail-then-pass.

**Regression:** test reporter xác minh history có đủ attempt; CI dashboard tính flaky outcome.

**Guardrail:** gate theo policy; retry có giới hạn; ticket được tạo hoặc cập nhật khi flaky rate vượt ngưỡng.

## 14. Đo hiệu quả phòng ngừa

Sau khi thêm regression và guardrail, cần xác định chúng có thực sự giảm tái phát hay chỉ làm test ít chạy hơn.

### 14.1. Chỉ số kết quả

- Số lần test đã sửa tái phát.
- Flaky rate theo test/suite trong một cửa sổ thời gian.
- Số fail-then-pass bị phát hiện.
- Số failure được phân loại thành product defect.
- Tỷ lệ regression bắt được defect mô phỏng.
- Số quarantine quá hạn.
- Thời gian trung bình để phân loại và xử lý flaky failure.
- Tỷ lệ test có owner và metadata đầy đủ.

### 14.2. Chỉ số không nên tối ưu đơn lẻ

Không chỉ tối ưu pipeline pass rate. Pass rate có thể tăng khi:

- Retry nhiều hơn.
- Test bị quarantine.
- Test bị bỏ qua.
- Assertion bị nới lỏng.
- Parallel execution bị tắt.

Những thay đổi đó có thể giảm tín hiệu chất lượng. Đọc pass rate cùng số attempt, flaky outcome, skipped/quarantined count và defect escape.

### 14.3. Xác minh regression có sức phát hiện

Đối với một regression quan trọng, có thể dùng mutation hoặc fault injection trong môi trường test để kiểm tra nó có fail khi điều kiện defect được đưa trở lại. Không cần làm cho mọi test; ưu tiên regression bảo vệ concurrency, transaction, dữ liệu và luồng nghiệp vụ quan trọng.

## 15. Quy trình vận hành phòng ngừa

Một vòng vận hành có thể thực hiện như sau:

1. Ghi nhận flaky failure và bảo toàn tất cả attempt.
2. Xác nhận hoặc ghi rõ giả thuyết nguyên nhân.
3. Lưu reproduction input và điều kiện môi trường.
4. Chọn regression ở tầng nhỏ nhất có thể.
5. Kiểm tra regression fail khi defect được tái tạo và pass sau fix.
6. Sửa nguồn biến thiên ở test, fixture, sản phẩm hoặc hạ tầng.
7. Thêm guardrail phù hợp vào review, fixture, lint hoặc CI.
8. Cập nhật retry/quarantine policy nếu cần.
9. Đưa test trở lại gate khi đạt tiêu chí re-entry.
10. Theo dõi flaky rate, fail-then-pass và điều kiện chạy sau sửa.
11. Review định kỳ các test từng flaky và các quarantine đang mở.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Flaky failure được xác nhận"] --> B["Lưu attempt và điều kiện gây lỗi"]
    B --> C["Tạo regression tái hiện defect"]
    C --> D["Sửa đúng lớp và thêm guardrail"]
    D --> E["Regression và chạy trong điều kiện đại diện"]
    E --> F{"Regression ổn định và bắt được defect cũ?"}
    F -->|Chưa| C
    F -->|Đạt| G["Đưa test trở lại CI gate"]
    G --> H["Theo dõi attempt và flaky rate"]
    H --> I{"Có dấu hiệu tái phát?"}
    I -->|Có| B
    I -->|Không| J["Review định kỳ và duy trì"]
    J --> H
~~~

## 16. Những sai lầm thường gặp

- **Đóng ticket ngay khi retry pass:** failure ban đầu có thể vẫn còn.
- **Không lưu reproduction input:** lần tái phát phải điều tra lại từ đầu.
- **Regression chỉ kiểm tra đường chạy bình thường:** không tái tạo điều kiện gây lỗi cũ.
- **Regression luôn pass kể cả khi defect quay lại:** test không có sức phát hiện.
- **Tắt parallel execution toàn suite:** che race và làm chậm pipeline.
- **Dùng một fixture chung không có ownership:** tạo nguồn state leak mới.
- **Cleanup quá rộng:** xóa dữ liệu của worker khác.
- **Không ghi random seed hoặc test order:** không thể tái lập.
- **Chỉ lưu kết quả cuối cùng:** fail-then-pass biến thành pass bình thường.
- **Quarantine không owner hoặc không hạn:** test bị loại khỏi gate vô thời hạn.
- **Đặt flaky threshold giống nhau cho mọi suite:** bỏ qua rủi ro và cỡ mẫu.
- **Tối ưu pass rate:** có thể khuyến khích bỏ test hoặc nới assertion.
- **Không kiểm tra sau nâng cấp runner/JDK/browser:** nguồn biến thiên mới không được phát hiện.
- **Không theo dõi test đã sửa:** lỗi quay lại mà không ai nhận trách nhiệm.

## Checklist ngăn flaky test tái phát

- [ ] Có hồ sơ failure với test/run/attempt và điều kiện gây lỗi.
- [ ] Root cause được xác nhận hoặc ghi rõ mức độ chưa chắc chắn.
- [ ] Regression tái hiện được defect cũ trong môi trường kiểm soát.
- [ ] Regression pass sau fix và fail khi điều kiện defect được đưa lại.
- [ ] Regression nằm ở đúng tầng và có kiểm tra hành vi/invariant cần bảo vệ.
- [ ] Test data, file, account và namespace có ownership riêng.
- [ ] Cleanup chạy khi pass, fail, timeout và setup một phần.
- [ ] Clock, random seed, locale và test order được kiểm soát/ghi nhận.
- [ ] Test độc lập với thứ tự ngoài các scenario có chủ đích.
- [ ] Concurrency test của sản phẩm vẫn được giữ khi cô lập test harness.
- [ ] Runner, JDK, browser, dependency và service image được ghi version.
- [ ] CI lưu từng attempt và đánh dấu fail-then-pass.
- [ ] Retry có giới hạn, phân loại lỗi và không che assertion fail.
- [ ] Quarantine có owner, ticket, thời hạn và tiêu chí re-entry.
- [ ] Dashboard hiển thị flaky rate cùng số attempt và điều kiện chạy.
- [ ] Có cảnh báo khi test đã sửa bắt đầu fail lại.
- [ ] Review định kỳ test flaky, test chậm và quarantine quá hạn.
- [ ] Đánh giá hiệu quả bằng flaky recurrence và defect detection, không chỉ pass rate.

## Kết luận

Ngăn flaky test quay lại đòi hỏi nhiều hơn một lần sửa. Hãy lưu điều kiện gây failure, tạo regression thực sự tái hiện defect, loại bỏ nguồn biến thiên ở đúng lớp và thêm guardrail vào fixture, review cùng CI. Mỗi attempt cần được giữ lại để fail-then-pass không biến thành một kết quả xanh giả tạo; quarantine phải có owner và thời hạn; các test concurrency của sản phẩm vẫn phải kiểm tra được hành vi đồng thời hợp lệ. Theo dõi flaky rate, attempt history và test từng sửa sau mỗi thay đổi môi trường giúp nhóm phát hiện tái phát sớm và duy trì niềm tin vào test suite.
