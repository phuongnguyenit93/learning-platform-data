# Đọc assertion failure, exception và stacktrace theo nguyên nhân gốc

Khi một test thất bại, test report thường hiển thị assertion failure, exception hoặc stacktrace. Những dòng này cho biết điều gì đã xảy ra trong lần chạy, nhưng không phải lúc nào cũng chỉ ra ngay nguyên nhân gốc. Assertion có thể thất bại vì dữ liệu fixture sai; exception có thể được bọc qua nhiều lớp; stacktrace có thể bắt đầu ở thư viện hoặc framework; một lỗi cleanup có thể che mất lỗi đầu tiên; và một lỗi bất đồng bộ có thể chỉ xuất hiện ở thread khác.

Phân tích đúng cần nối ba loại bằng chứng: **điều kiện mà test mong đợi, đường thực thi đã xảy ra và trạng thái hệ thống tại thời điểm lỗi**. Không dừng ở dòng assertion màu đỏ hoặc exception cuối cùng trong report. Hãy xác định test đã kiểm tra điều gì, giá trị thực tế đến từ đâu, exception được ném ở đâu, nguyên nhân được truyền qua những lớp nào và bằng chứng nào xác nhận giả thuyết.

Bài này hướng dẫn đọc assertion failure, exception và stacktrace theo một quy trình có thể lặp lại; phân biệt vị trí phát hiện với vị trí gây lỗi; xử lý cause chain, suppressed exception và lỗi bất đồng bộ; rồi tổng hợp kết quả thành defect report có thể tái hiện và truy vết.

## 1. Phân biệt failure symptom với root cause

Một failure report có thể thể hiện ba lớp thông tin:

- **Symptom:** biểu hiện quan sát được, ví dụ expected 200 nhưng actual 500, test timeout hoặc một field là null.
- **Failure location:** nơi test framework phát hiện sai lệch hoặc nơi exception được ném/propagate.
- **Root cause:** điều kiện hoặc defect tạo ra sai lệch, ví dụ fixture thiếu record, mapping sai, transaction bị rollback, quyền không đủ hoặc race condition.

Ví dụ, test có assertion:

~~~java
assertEquals("ACTIVE", account.getStatus());
~~~

Report cho biết expected là ACTIVE, actual là PENDING. Dòng assertion là nơi phát hiện sai lệch. Nhưng nguyên nhân có thể là:

- Test chưa gọi bước kích hoạt account.
- Event kích hoạt chưa được consumer xử lý.
- Worker bị lỗi trước khi cập nhật trạng thái.
- Test đọc replica chưa đồng bộ.
- Fixture tạo account ở trạng thái PENDING nhưng test giả định ACTIVE.
- Application có defect trong transition rule.

Không thể kết luận root cause chỉ từ expected/actual. Cần lần theo nguồn tạo giá trị actual và đối chiếu trạng thái ở các bước trước.

## 2. Đọc cấu trúc một assertion failure

Một assertion failure thường chứa:

- Tên test hoặc test case ID.
- Thông điệp assertion.
- Expected value.
- Actual value.
- Vị trí file và dòng assertion.
- Diff hoặc representation của object.
- Stacktrace của test framework.

Ví dụ:

~~~text
org.opentest4j.AssertionFailedError:
expected: <ACTIVE> but was: <PENDING>
    at org.junit.jupiter.api.AssertionFailureBuilder.build(...)
    at org.junit.jupiter.api.Assertions.assertEquals(...)
    at com.example.account.AccountServiceTest.activatesAccount(AccountServiceTest.java:84)
~~~

Cách đọc:

1. Assertion thất bại vì hai giá trị không bằng nhau.
2. Expected là ACTIVE, actual là PENDING.
3. Framework tạo AssertionFailedError để biểu diễn sai lệch.
4. Frame trong test class cho biết assertion nằm ở dòng 84.
5. Cần đọc các dòng trước assertion để biết actual được lấy từ đâu và hành động nào được thực hiện.

Dòng 84 không nhất thiết là nơi application bị lỗi. Nó chỉ là nơi test so sánh kết quả với kỳ vọng.

## 3. Xác minh expected có đúng không

Khi assertion fail, đừng mặc định expected value luôn đúng. Hãy đối chiếu expected với requirement, API contract hoặc business rule có version.

Các câu hỏi cần trả lời:

- Expected lấy từ requirement, fixture hay được hard-code?
- Requirement đang áp dụng có đúng phiên bản không?
- Test đang kiểm tra đúng role, tenant và trạng thái ban đầu không?
- Expected có phụ thuộc timezone, locale, rounding hoặc thứ tự không?
- Business rule có thay đổi nhưng test chưa được cập nhật không?
- Expected có được tính bằng cùng logic với code đang kiểm tra không?

Nếu expected được tạo bằng cách gọi lại cùng function production, test có thể lặp lại cùng defect ở cả hai phía. Với logic quan trọng, dùng giá trị độc lập hoặc oracle đã được review.

## 4. Xác minh actual đến từ đâu

Actual value có thể được lấy từ nhiều nguồn:

- Return value của method.
- Field trong object sau mutation.
- API response.
- Database query.
- Cache hoặc read replica.
- Message/event được consumer xử lý.
- File hoặc output process.
- Clock, random generator hoặc external service.

Lần ngược từng bước:

1. Xác định biểu thức tạo actual.
2. Xác định object/resource mà biểu thức đọc.
3. Xác định nơi object được tạo hoặc tải.
4. Xác định thao tác nào cập nhật trạng thái.
5. Xác định dependency nào cung cấp dữ liệu.
6. Kiểm tra dữ liệu ngay trước và sau thao tác liên quan.

Nếu actual lấy từ database, lưu query hoặc repository method, transaction context và record ID đã pseudonymize. Nếu actual lấy từ API, giữ request ID, status, response schema và correlation ID đã làm sạch.

## 5. Phân biệt các loại assertion phổ biến

Mỗi assertion có semantics riêng. Đọc đúng loại assertion giúp tránh điều tra sai hướng.

| Assertion | Điều được kiểm tra | Lỗi thường gặp |
|---|---|---|
| Equality | Hai giá trị bằng nhau theo equality semantics | Sai value, precision hoặc equals implementation |
| Identity | Hai reference là cùng object | Nhầm equals với cùng instance |
| Null/not null | Trạng thái nullability | Fixture thiếu dữ liệu hoặc mapping sai |
| True/false | Điều kiện boolean | Điều kiện nghiệp vụ hoặc setup sai |
| Collection contains | Có phần tử mong đợi | Dữ liệu thiếu hoặc equality sai |
| Collection order | Thứ tự phần tử | Query/collection không có ordering contract |
| Exception assertion | Có exception đúng loại được ném | Exception không xảy ra hoặc sai loại |
| Timeout assertion | Hoàn tất trong giới hạn | Chậm thật, đồng bộ sai hoặc test dùng timeout không phù hợp |
| Floating point | Giá trị số trong tolerance | Sai precision/rounding hoặc đơn vị |

Với số thực, kiểm tra tolerance và đơn vị. Với collection, xác định thứ tự có phải một phần của contract không. Với object, kiểm tra equality semantics có bao gồm field cần thiết không.

## 6. Đọc diff của object và collection

Assertion framework có thể hiển thị diff giữa expected và actual. Hãy tìm field đầu tiên khác nhau và xem các field liên quan.

Ví dụ:

~~~text
expected: Customer(
  id=USER_01,
  status=ACTIVE,
  region=APAC
)
 but was: Customer(
  id=USER_01,
  status=PENDING,
  region=APAC
)
~~~

Ở đây chỉ có status khác. Hãy điều tra transition status trước, không cần xem lại mọi field không liên quan.

Với collection, report có thể chỉ ra phần tử thiếu, thừa hoặc sai thứ tự. Phân biệt:

- Set membership sai: dữ liệu thiếu/thừa.
- Thứ tự sai: sort hoặc query order.
- Duplicate: fixture hoặc join tạo bản ghi lặp.
- So sánh object fail: equality/toString hoặc một field khác.
- Collection rỗng: filter, pagination hoặc dữ liệu chưa được tạo.

Nếu framework chỉ in object hash hoặc địa chỉ reference, cải thiện assertion message hoặc dùng recursive comparison phù hợp.

## 7. Đọc exception và phân biệt loại lỗi

Trong Java, các nhóm thường gặp:

- **Checked exception:** API khai báo caller cần xử lý hoặc truyền tiếp.
- **RuntimeException:** lỗi runtime không bắt buộc khai báo trong method signature.
- **Error:** vấn đề nghiêm trọng ở runtime/JVM hoặc điều kiện mà ứng dụng thường không nên cố xử lý như lỗi nghiệp vụ.
- **Assertion failure:** test framework báo kỳ vọng không đạt; thường được biểu diễn bằng một loại Error riêng của framework.

Không phải mọi exception đều là defect trong application. Một test có thể cố ý kích hoạt validation exception để kiểm tra error handling. Ngược lại, một exception bị catch và chuyển thành response 200 vẫn có thể che defect.

Đọc exception type cùng message, cause, frame và test intent. Tên exception một mình không đủ để kết luận.

## 8. Đọc stacktrace từ trên xuống và từ dưới lên

Stacktrace Java thường liệt kê frame từ nơi exception được ném ra lên các caller. Để hiểu luồng:

- Đọc phần đầu để biết exception hiện tại và message.
- Tìm frame đầu tiên thuộc code ứng dụng hoặc test.
- Đọc các frame tiếp theo để hiểu caller chain.
- Tìm phần `Caused by` để xem nguyên nhân được bọc.
- Tìm `Suppressed` để biết lỗi phát sinh trong cleanup hoặc close.
- Đối chiếu line number với đúng source/build đang chạy.

Ví dụ:

~~~text
java.lang.IllegalStateException: Cannot activate account
    at com.example.account.AccountService.activate(AccountService.java:117)
    at com.example.account.AccountController.activate(AccountController.java:52)
    at com.example.account.AccountServiceTest.activatesAccount(AccountServiceTest.java:84)
Caused by: java.sql.SQLException: duplicate key value
    at org.postgresql.jdbc.PgStatement.execute(...)
    at com.example.account.AccountRepository.insertAudit(AccountRepository.java:203)
    at com.example.account.AccountService.activate(AccountService.java:109)
~~~

Exception ngoài cùng là IllegalStateException được ném tại AccountService.java:117. Cause bên trong là SQLException, xuất hiện trong lúc insert audit. Đây là manh mối kỹ thuật mạnh hơn về lỗi dữ liệu/constraint. Nhưng vẫn cần kiểm tra key nào trùng, fixture nào tạo record và tại sao audit insert lại xảy ra.

## 9. Frame đầu tiên không luôn là root cause

Frame đầu tiên thường cho biết vị trí exception được tạo hoặc ném. Nó không chứng minh nơi gây ra điều kiện lỗi.

Ví dụ:

~~~text
java.lang.NullPointerException:
Cannot invoke "Profile.getName()" because "profile" is null
    at com.example.ui.ProfilePresenter.render(ProfilePresenter.java:61)
    at com.example.ui.ProfileController.show(ProfileController.java:29)
    at com.example.ui.ProfilePresenterTest.rendersProfile(ProfilePresenterTest.java:73)
~~~

Dòng 61 là nơi code sử dụng profile null. Root cause có thể là:

- Repository trả null thay vì Optional/empty result.
- Test chưa chuẩn bị profile.
- Mapper loại bỏ profile do filter.
- Cache key sai nên trả empty value.
- Controller không xử lý trường hợp không tồn tại.

Cần lần theo nguồn của profile trước khi chọn cách sửa. Thêm null check có thể ngăn exception nhưng vẫn che lỗi repository hoặc setup.

## 10. Phân tích cause chain

Exception có thể được bọc nhiều lớp để thêm ngữ cảnh:

~~~text
CompletionException
  Caused by: ServiceUnavailableException
    Caused by: SocketTimeoutException
~~~

Mỗi lớp có vai trò:

- CompletionException: wrapper do API bất đồng bộ.
- ServiceUnavailableException: application/service layer diễn giải dependency không sẵn sàng.
- SocketTimeoutException: thao tác network không hoàn tất đúng hạn.

Không phải lúc nào deepest cause cũng là root cause nghiệp vụ. Socket timeout có thể do service quá tải, DNS, firewall, request body lớn hoặc timeout config sai. Cần dùng cause chain để thu hẹp hướng điều tra, sau đó đối chiếu metric và trace.

Khi code bọc exception, giữ cause gốc:

~~~java
try {
    repository.save(entity);
} catch (SQLException e) {
    throw new PersistenceException("Unable to save account", e);
}
~~~

Không tạo exception mới chỉ với message rồi bỏ mất cause:

~~~java
throw new PersistenceException("Unable to save account");
~~~

Cách thứ hai làm mất stacktrace của SQLException và khiến việc điều tra khó hơn.

## 11. Root cause kỹ thuật và root cause quy trình

Một exception cấp thấp không luôn trả lời câu hỏi “vì sao defect xảy ra”.

Ví dụ:

- Kỹ thuật: database từ chối duplicate key.
- Gần nguyên nhân: hai worker cùng tạo audit record cho cùng operation.
- Nguyên nhân hệ thống: retry không có idempotency hoặc claim độc quyền.
- Nguyên nhân quy trình: test plan không bao gồm retry đồng thời sau timeout.

Tùy phạm vi phân tích, root cause có thể là defect code, dữ liệu, cấu hình, môi trường, dependency hoặc thiếu kiểm soát quy trình. Đừng dừng ở câu “database lỗi” nếu database đang thực hiện đúng constraint đã định nghĩa.

Ghi rõ mức kết luận: symptom, technical cause, contributing factors và process gap nếu có. Tránh gộp tất cả vào một nhãn “backend issue”.

## 12. Đọc phần Caused by và exception wrapping

Khi thấy nhiều phần `Caused by`:

1. Ghi lại exception ngoài cùng và message.
2. Đọc từng cause theo thứ tự.
3. Tìm cause đầu tiên thuộc code/framework mà nhóm kiểm soát.
4. Tìm cause thấp hơn cho biết lỗi ở tầng I/O, persistence hoặc parsing.
5. Kiểm tra mỗi lớp có thêm ngữ cảnh hay làm mất thông tin.
6. Xác định lớp nào có thể hành động hoặc retry.
7. Đối chiếu log/trace ở cùng thời điểm.

Wrapper có thể hữu ích khi thêm operation ID hoặc domain context. Nhưng nếu wrapper chỉ lặp message, stacktrace sẽ dài mà không tăng giá trị. Thiết kế exception nên phân biệt loại lỗi và giữ cause.

## 13. Đọc Suppressed exception

Java try-with-resources có thể giữ exception chính và thêm lỗi xảy ra khi đóng resource dưới dạng suppressed exception.

Ví dụ:

~~~text
java.io.IOException: Failed while reading input
    at com.example.ImportService.importFile(ImportService.java:72)
    Suppressed: java.io.IOException: Failed to close stream
        at com.example.ImportService.openInput(ImportService.java:41)
Caused by: java.nio.file.NoSuchFileException: input.csv
~~~

Exception chính cho biết file không tồn tại. Lỗi close là suppressed, phát sinh khi cleanup. Không bỏ qua suppressed exception nếu nó cho thấy resource leak hoặc cleanup không hoàn tất; nhưng cũng không nhầm nó thành nguyên nhân đầu tiên.

Khi có nhiều suppressed exception, xem chúng theo từng resource và thứ tự close. Điều này hữu ích với database connection, stream, transaction hoặc test fixture teardown.

## 14. Lỗi trong setup, test body và teardown

Một test có nhiều giai đoạn:

~~~text
BeforeAll / BeforeEach
        |
        v
Test body
        |
        v
AfterEach / AfterAll
        |
        v
Report result
~~~

Failure có thể xuất hiện ở bất kỳ giai đoạn nào:

- Setup fail: test body chưa chạy hoặc chỉ chạy một phần.
- Test body fail: assertion hoặc exception trong hành động được kiểm tra.
- Teardown fail: cleanup, transaction rollback hoặc resource close lỗi.
- Multiple failure: body và cleanup cùng fail.

Đọc report để xác định lifecycle phase. Nếu setup fail, assertion trong test body có thể chưa được thực hiện. Nếu teardown fail, kết quả nghiệp vụ có thể đã đạt nhưng test vẫn bị đánh dấu lỗi vì resource không được giải phóng.

Không sửa assertion nếu lỗi thực sự nằm ở fixture setup hoặc cleanup. Ghi riêng failure chính và cleanup failure.

## 15. Đọc stacktrace của lỗi bất đồng bộ

Với Future, CompletableFuture hoặc executor, exception có thể được bọc hoặc chuyển sang thread khác.

Ví dụ:

~~~java
CompletableFuture<Result> future =
    CompletableFuture.supplyAsync(() -> service.load());

Result result = future.join();
~~~

Nếu supplier ném exception, `join()` có thể ném CompletionException với cause là exception gốc. Với `Future.get()`, caller có thể nhận ExecutionException. Stacktrace ở caller cho thấy nơi chờ kết quả; cause cho thấy lỗi trong worker.

Cần kiểm tra:

- Task có thực sự được submit không?
- Worker thread có bắt exception rồi bỏ qua không?
- Future có được await không?
- Có timeout trước khi worker hoàn tất không?
- Có cancellation hoặc interrupt không?
- Exception có bị log rồi vẫn trả success không?
- Có race giữa test teardown và worker completion không?

Một test kết thúc trước khi background task hoàn tất có thể tạo failure ở test khác hoặc làm lỗi biến mất khỏi report.

## 16. Không nuốt exception trong worker

Code như sau có thể che failure:

~~~java
executor.submit(() -> {
    try {
        service.process();
    } catch (Exception e) {
        logger.warn("Processing failed", e);
    }
});
~~~

Nếu caller không giữ Future hoặc kiểm tra kết quả, test có thể PASS dù worker đã fail.

Cách tốt hơn là giữ Future và await:

~~~java
Future<?> task = executor.submit(service::process);

assertDoesNotThrow(() -> task.get(5, TimeUnit.SECONDS));
~~~

Nếu test mong worker thất bại, hãy lấy cause và assert đúng loại/message. Luôn shutdown executor và chờ task kết thúc trong cleanup có giới hạn. Không bỏ qua exception chỉ để pipeline xanh.

## 17. Đọc lỗi timeout và interruption

Timeout có thể xuất hiện ở nhiều lớp:

- Test framework timeout.
- Future wait timeout.
- HTTP client timeout.
- Database query timeout.
- Queue/worker deadline.
- Overall pipeline timeout.

Xác định timeout thuộc lớp nào và công việc phía sau có thực sự dừng không. Ví dụ `Future.get(timeout)` ném TimeoutException chỉ nói caller chờ quá lâu; task có thể vẫn chạy. Nếu muốn cancel, cần gọi cancellation API và worker phải hỗ trợ cooperative cancellation.

InterruptedException thường biểu thị thread bị interrupt trong lúc blocking. Không nuốt interrupt; giữ lại interrupt status hoặc truyền exception theo đúng abstraction. Khi thấy timeout lặp lại trên CI, kiểm tra resource pressure, deadlock, external dependency và polling strategy trước khi chỉ tăng timeout.

## 18. Đọc stacktrace khi lỗi xảy ra trong framework hoặc reflection

Stacktrace có thể chứa nhiều frame từ:

- JUnit engine.
- Reflection.
- Proxy/AOP.
- Dependency injection.
- ORM.
- Serialization.
- HTTP client.
- Bytecode instrumentation.
- Test runner hoặc agent.

Các frame framework thường mô tả cách lời gọi được thực thi, không nhất thiết là nơi có defect. Tìm frame ứng dụng đầu tiên, rồi đọc cả caller và callee. Nếu stacktrace chỉ có frame framework, xem cause chain, callback/handler được gọi và test context.

Với proxy/AOP, method thực tế có thể được gọi qua generated class. Đọc frame ngay trước/sau proxy để tìm class ứng dụng đã đăng ký interceptor hoặc callback.

Không xóa toàn bộ frame framework khỏi evidence; chúng có thể cần để hiểu transaction, retry, security filter hoặc async dispatch.

## 19. Đảm bảo line number khớp đúng build

Line number trong stacktrace chỉ đáng tin khi source và artifact cùng revision.

Các nguyên nhân line number sai:

- CI chạy artifact từ commit khác.
- Source map hoặc debug symbol không khớp.
- Code đã được generate hoặc instrument.
- Jar được build lại với nội dung khác nhưng giữ version name.
- Test report được lấy từ cache của build trước.
- Local checkout đã thay đổi sau lần chạy.

Ghi commit SHA, build ID, artifact checksum, runtime version và test report ID. Khi mở line number, dùng đúng commit/build. Không điều tra theo source mới nhất nếu test chạy trên artifact cũ.

Với code minified hoặc generated, dùng source map/debug metadata đúng build và xác nhận mapping trước khi kết luận.

## 20. So sánh failure giữa local và CI

Nếu test chỉ fail trên CI, so sánh điều kiện chạy:

| Yếu tố | Local | CI cần kiểm tra |
|---|---|---|
| Runtime | JDK/runtime local | Version và vendor trên runner |
| Dependency | Local cache | Lockfile, resolved graph, cache source |
| OS/architecture | Máy developer | Runner image và architecture |
| Locale/timezone | Thiết lập máy | Env và default timezone |
| Resource | CPU/memory local | Quota, parallelism, contention |
| Network | VPN/proxy local | DNS, proxy, firewall, route |
| Data | DB local | Dataset, schema, seed và isolation |
| Order | Chạy riêng | Suite order và parallel execution |
| Build | Workspace hiện tại | Commit và artifact thực tế |

Chạy lại đúng command, profile và seed nếu có thể. Không thay đổi đồng thời timeout, parallelism và dataset vì sẽ không biết yếu tố nào làm lỗi biến mất.

## 21. Phân tích lỗi chỉ xuất hiện khi chạy cả suite

Một test pass khi chạy riêng nhưng fail trong suite thường gợi ý state leakage hoặc phụ thuộc thứ tự.

Kiểm tra:

- Static mutable field hoặc singleton.
- Cache không được reset.
- System property hoặc default locale/timezone bị thay đổi.
- Database fixture còn từ test trước.
- Port, file path, queue hoặc topic dùng chung.
- Mock/stub không được reset.
- Background task chưa kết thúc.
- Test chạy song song cùng sửa một resource.

Thu hẹp bằng cách chạy class/package liên quan, đảo thứ tự hoặc chia đôi tập test để tìm test gây rò state. Giữ lại seed/order nếu framework shuffle. Sửa fixture ownership và cleanup thay vì chỉ khóa thứ tự để che lỗi.

## 22. Phân tích lỗi flaky

Một test flaky có kết quả không ổn định trong điều kiện được cho là tương đương. Nhưng lỗi sản phẩm do race condition cũng có thể chỉ xuất hiện thỉnh thoảng.

Ghi lại:

- Tần suất fail theo số lần chạy.
- Commit/build/runner.
- Random seed và test order.
- Timestamp và timezone.
- Parallelism.
- Request/trace ID.
- External dependency status.
- Attempt history và retry.
- State trước/sau test.

Chạy lại nhiều lần có kiểm soát và chỉ thay đổi một yếu tố mỗi lần. Nếu lỗi liên quan đến dữ liệu cạnh tranh hoặc xử lý đồng thời, coi đó là defect tiềm năng cho đến khi có bằng chứng chứng minh chỉ test harness sai.

Không dùng retry để xóa dấu vết failure. Giữ kết quả từng attempt và phân tích nguyên nhân.

## 23. Dùng log và trace để kiểm chứng giả thuyết

Stacktrace cho biết call path trong một process; log và distributed trace cho biết sự kiện xảy ra giữa nhiều component.

Khi có request ID hoặc trace ID, đối chiếu:

- Thời điểm request vào gateway.
- Authentication/authorization decision.
- Service nhận request.
- Downstream call và latency.
- Database query/transaction.
- Message publish/consume.
- Retry attempt.
- Response status.
- Cleanup hoặc compensation.

Dùng timestamp có timezone và lưu ý clock skew. Correlation ID cần được truyền xuyên service. Không đưa token hoặc dữ liệu cá nhân vào report; dùng evidence đã masking.

Một giả thuyết root cause chỉ mạnh khi khớp cả stacktrace, log/trace và trạng thái dữ liệu.

## 24. Dùng debugger để xác nhận nguyên nhân

Debugger hữu ích khi report cho biết vị trí nhưng chưa rõ trạng thái biến.

Quy trình:

1. Checkout đúng commit.
2. Dùng cùng build/profile và fixture.
3. Đặt breakpoint tại frame ứng dụng đầu tiên.
4. Đặt breakpoint tại nơi dữ liệu được tạo hoặc biến đổi.
5. Quan sát argument, local variable và object state.
6. Step qua các lời gọi liên quan.
7. Xác định điều kiện đầu tiên lệch khỏi contract.
8. Kiểm tra exception được catch/wrap ở đâu.
9. Chạy lại với instrumentation tối thiểu để xác nhận.

Với lỗi timing hoặc concurrency, breakpoint có thể làm thay đổi lịch thực thi và khiến lỗi biến mất. Dùng logging có cấu trúc, tracing hoặc recorder phù hợp khi cần quan sát mà ít làm thay đổi timing.

## 25. Cải thiện assertion để report chỉ rõ điều gì sai

Assertion tốt cần nêu:

- Đối tượng hoặc operation đang được kiểm tra.
- Expected và actual.
- ID test/record đã pseudonymized.
- Điều kiện hoặc bước nghiệp vụ liên quan.
- Không in secret hoặc toàn bộ object nhạy cảm.

Ví dụ:

~~~java
assertEquals(
    AccountStatus.ACTIVE,
    account.getStatus(),
    "Account USER_01 should be ACTIVE after activation"
);
~~~

Thông điệp này dễ hiểu hơn một assertion không có context. Nhưng không nên nhồi quá nhiều dữ liệu vào message. Tránh log toàn bộ entity nếu có email, token hoặc thông tin cá nhân.

Với collection, dùng assertion cung cấp diff. Với object phức tạp, dùng recursive comparison có cấu hình rõ. Với số thực, nêu tolerance và đơn vị.

## 26. Dùng assertThrows đúng mục tiêu

JUnit 5 cung cấp `assertThrows` để kiểm tra exception được mong đợi:

~~~java
@Test
void rejectsInvalidEmail() {
    ValidationException exception = assertThrows(
        ValidationException.class,
        () -> service.register("not-an-email")
    );

    assertEquals("INVALID_EMAIL", exception.getCode());
}
~~~

Kiểm tra loại exception và error code ổn định theo contract. Tránh assert toàn bộ message nếu message có thể thay đổi theo locale hoặc chứa dữ liệu động.

Nếu cần kiểm tra exception không xảy ra, đặt hành động trong phạm vi test rõ ràng và giữ assertion cho kết quả sau hành động. Đừng bắt mọi Exception rồi chỉ assert rằng có exception; điều đó có thể làm test pass với lỗi không liên quan.

## 27. Dùng assertAll và nhiều assertion có liên quan

`assertAll` giúp đánh giá nhiều điều kiện độc lập và hiển thị tất cả failure trong cùng nhóm:

~~~java
assertAll(
    () -> assertEquals("USER_01", result.getUserRef()),
    () -> assertEquals(AccountStatus.ACTIVE, result.getStatus()),
    () -> assertNotNull(result.getActivatedAt())
);
~~~

Chỉ nhóm các assertion có cùng ngữ cảnh và có thể đánh giá an toàn. Nếu assertion đầu fail khiến giá trị tiếp theo không hợp lệ hoặc gây exception phụ, dùng assertion tuần tự hoặc chia test riêng.

Không dùng assertAll để gom một test quá lớn có nhiều hành động và side effect không liên quan. Một test nên có mục tiêu rõ và failure dễ khoanh vùng.

## 28. Phân biệt assertion failure với exception do test setup

Ví dụ:

~~~java
@Test
void updatesProfile() {
    User user = userRepository.findById(USER_ID).orElseThrow();
    profileService.update(user, request);
    assertEquals("New title", user.getProfile().getTitle());
}
~~~

Nếu `orElseThrow()` ném NoSuchElementException, assertion chưa chạy. Đây là setup/data failure hoặc lookup failure, không phải assertion mismatch.

Report cần chỉ ra test fail ở bước chuẩn bị dữ liệu. Kiểm tra fixture load, transaction visibility, tenant, ID và test order. Không sửa expected value khi code chưa tới assertion.

Một test harness tốt có thể phân biệt rõ setup failure, action failure, assertion failure và teardown failure.

## 29. Xác định lỗi đầu tiên và failure dây chuyền

Một defect có thể tạo nhiều lỗi tiếp theo:

~~~text
Fixture seed failed
       |
       v
Record missing
       |
       v
Service returns empty
       |
       v
UI renders fallback
       |
       v
Assertion expected data but got empty
~~~

Failure cuối cùng có thể là assertion ở UI, nhưng nguyên nhân đầu tiên là fixture seed thất bại.

Khi có nhiều test fail:

1. Sắp xếp theo timestamp và dependency.
2. Tìm failure đầu tiên trong cùng run.
3. Kiểm tra lỗi setup/environment dùng chung.
4. Xác định test nào phụ thuộc resource bị lỗi.
5. Phân biệt primary failure với cascade failure.
6. Chỉ tạo defect riêng khi có nguyên nhân độc lập hoặc behavior khác nhau.

Không tự động coi test fail đầu tiên theo thứ tự report là root cause; report có thể sắp xếp theo suite hoặc tên test. Dùng timestamp, trace và dependency graph.

## 30. Đọc exception do resource và cleanup

Một test có thể fail vì resource không được giải phóng:

- Connection pool cạn.
- File handle bị giữ.
- Executor chưa shutdown.
- Temporary file không được xóa.
- Lock không được release.
- Transaction không rollback.
- Container hoặc browser session không đóng.

Nếu lỗi xuất hiện sau nhiều test hoặc chỉ khi chạy suite dài, xem xét leak. Kiểm tra teardown và suppressed exception. Cleanup cần idempotent và có timeout; không được che exception chính bằng exception cleanup mà không ghi nhận cả hai.

## 31. Tổng hợp root cause thành defect report

Một defect report nên tách rõ quan sát và kết luận:

~~~yaml
defect:
  title: Account activation remains pending
  test_case_id: CASE-ACCOUNT-017
  run_id: RUN-2026-042
  build_id: build-4.8.2
  environment: staging

  observed:
    assertion: "expected ACTIVE but was PENDING"
    file: AccountServiceTest.java
    line: 84
    exception: AssertionFailedError

  trace:
    request_id: req-7a21
    operation: activate-account
    service_error: AUDIT_INSERT_FAILED
    cause: DuplicateKeyException

  reproduction:
    - Seed account fixture USER_01
    - Invoke activation operation
    - Read account status

  root_cause:
    statement: "Duplicate audit key prevents activation transaction from committing"
    confidence: medium

  expected:
    status: ACTIVE

  actual:
    status: PENDING

  evidence:
    - sanitized-junit-report
    - sanitized-stacktrace
    - trace-reference
    - database-state-reference
~~~

Ví dụ minh họa: cần xác minh thêm key trùng được tạo từ đâu và transaction semantics trước khi nâng confidence lên high. Không đưa secret hoặc dữ liệu cá nhân vào report. Dùng Evidence ID và reference có kiểm soát.

## 32. Đánh giá confidence của kết luận

Có thể phân loại mức độ chắc chắn:

- **Low:** chỉ có symptom hoặc một assertion failure.
- **Medium:** stacktrace/cause và một số log hỗ trợ giả thuyết.
- **High:** tái hiện được và có bằng chứng nhất quán từ code, log/trace, dữ liệu và trạng thái hệ thống.
- **Confirmed:** đã xác định điều kiện gây lỗi, có reproduction hoặc regression test chứng minh, và thay đổi khắc phục loại bỏ failure theo tiêu chí đã định.

Đây là cách phân loại nội bộ minh họa; nhóm cần dùng taxonomy của quy trình defect nếu đã có. Confidence không phải severity. Một lỗi nghiêm trọng vẫn có thể có root cause chưa xác định.

## 33. Checklist đọc assertion, exception và stacktrace

~~~markdown
# Failure analysis checklist

## Assertion
- [ ] Xác định test case và assertion type
- [ ] Đọc expected và actual
- [ ] Xác minh expected theo requirement/contract
- [ ] Lần nguồn tạo actual và trạng thái trước assertion
- [ ] Kiểm tra equality, precision, ordering và nullability

## Exception and stacktrace
- [ ] Ghi exception type và message
- [ ] Tìm frame đầu tiên thuộc code ứng dụng/test
- [ ] Đọc caller chain và line number theo đúng build
- [ ] Đọc toàn bộ Caused by
- [ ] Kiểm tra Suppressed exception
- [ ] Xác định setup, test body, async worker hay teardown
- [ ] Kiểm tra wrapper exception và lỗi bị nuốt

## Correlation and reproduction
- [ ] Đối chiếu log/trace bằng request ID hoặc trace ID
- [ ] Ghi commit, build, runtime và environment
- [ ] Ghi fixture, seed, test order và parallelism
- [ ] Tái hiện với điều kiện tương đương
- [ ] Phân biệt primary failure và cascade failure
- [ ] Kiểm tra flaky/retry/timeout nếu có

## Defect and evidence
- [ ] Tách symptom, failure location và root cause
- [ ] Ghi confidence và contributing factors
- [ ] Evidence đã được masking/redaction
- [ ] Có bước tái hiện và expected/actual rõ
- [ ] Có regression test hoặc kế hoạch xác minh fix
~~~

Checklist cần điều chỉnh theo framework, loại test và quy trình defect của nhóm.

## 34. Duy trì phân tích failure trong CI/CD

Pipeline nên thu thập đủ bằng chứng khi test fail:

- JUnit/XML report với test ID và assertion details.
- Stacktrace đầy đủ, gồm cause và suppressed exception.
- Application log có correlation ID.
- Distributed trace hoặc request reference.
- Build/commit/runtime/runner metadata.
- Test data version, seed và environment manifest.
- Attempt history khi có retry.
- Screenshot/HAR/video đã được sanitize nếu cần.
- Defect link và owner.

Dashboard nên phân biệt assertion failure, unexpected exception, setup failure, timeout, infrastructure failure, skipped và flaky retry. Không gộp mọi trạng thái thành “test failed” vì hướng xử lý khác nhau.

Có thể tự động nhóm failure theo exception type, top application frame, normalized message và test case ID. Nhưng nhóm tự động chỉ là gợi ý: hai failure có cùng exception type có thể có root cause khác nhau, còn một root cause có thể tạo nhiều exception khác nhau. Người review cần xác nhận trước khi gộp defect.

## 35. Nguyên tắc kết luận

Đọc assertion failure bắt đầu từ expected và actual, nhưng phải xác minh cả hai được tạo ra đúng cách. Đọc exception cần phân biệt loại lỗi, message, wrapper và cause chain. Đọc stacktrace cần tìm frame ứng dụng, caller chain, suppressed exception và đúng source/build. Không mặc định dòng assertion, frame đầu tiên hoặc deepest cause chính là root cause.

Nguyên nhân gốc được xác nhận khi giả thuyết phù hợp với đường thực thi, trạng thái dữ liệu, log/trace và điều kiện chạy; tốt hơn nữa là có thể tái hiện và được kiểm chứng bằng regression test. Khi chưa đủ bằng chứng, ghi rõ symptom, giả thuyết, confidence và thông tin còn thiếu thay vì kết luận chắc chắn.

Chuỗi phân tích nên duy trì từ **test intent → expected/actual → assertion location → exception/cause chain → application call path → runtime state/log/trace → reproduction → root cause → regression evidence**. Cách tiếp cận này giúp nhóm xử lý failure theo nguyên nhân, giảm sửa chữa dựa trên triệu chứng và giữ kết quả kiểm thử có thể giải thích, tái lập và truy vết.
