# Flaky test là gì và cách phân biệt với lỗi sản phẩm chập chờn

Một test có thể pass ở lần chạy này nhưng fail ở lần chạy khác dù nhóm tin rằng code, dữ liệu và cấu hình không đổi. Hiện tượng đó thường được gọi là flaky test. Nó làm giảm độ tin cậy của pipeline: một lần fail có thể bị bỏ qua vì retry pass, còn một lỗi sản phẩm thật có thể bị gán nhầm là “test chập chờn”.

Flaky test mô tả sự không ổn định của kết quả kiểm thử qua những lần thực thi được cho là tương đương. Tên gọi này mô tả hiện tượng, chưa xác định nguyên nhân. Nguồn biến thiên có thể nằm trong test, dữ liệu, môi trường, dependency hoặc chính sản phẩm. Một lỗi sản phẩm chập chờn cũng có thể chỉ xuất hiện dưới tải, thứ tự hoặc timing nhất định; test phát hiện được lỗi đó không phải là bằng chứng cho thấy test sai.

Muốn phân biệt đúng, cần giữ lại từng attempt, tái lập trong điều kiện có kiểm soát, tìm yếu tố làm thay đổi kết quả và kiểm tra xem failure có phản ánh hành vi nghiệp vụ sai hay chỉ là lỗi quan sát/đồng bộ của test. Không nên dùng việc retry pass làm tiêu chí duy nhất để kết luận test flaky.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích flaky test và phân biệt hiện tượng với nguyên nhân.
- Phân biệt flaky test do test/harness với lỗi sản phẩm xảy ra không ổn định.
- Nhận diện nguồn biến thiên từ dữ liệu, thứ tự, song song, thời gian, môi trường và dependency.
- Thiết kế lần chạy lặp có ghi nhận seed, attempt và metadata.
- Dùng chạy riêng, chạy theo thứ tự, chạy song song và thay đổi có kiểm soát để khoanh vùng.
- Đọc assertion, log, trace và trạng thái nghiệp vụ để đánh giá tính đúng của failure.
- Ước lượng mức độ flaky mà không diễn giải quá mức từ một số lần chạy nhỏ.
- Quyết định khi nào sửa test, sửa sản phẩm, điều tra hạ tầng hoặc quarantine tạm thời.
- Quản lý retry và quarantine mà không che giấu defect.
- Theo dõi flaky rate và xác nhận hiệu quả sau khi sửa.

## 1. Flaky test là gì?

Flaky test là test có kết quả không ổn định giữa các lần thực thi trong những điều kiện được kỳ vọng là tương đương. Ví dụ, cùng một commit và cùng test data, test đôi khi pass, đôi khi fail mà không có thay đổi chủ đích nào trong code hoặc cấu hình.

Một test flaky có thể:

- Pass khi chạy riêng nhưng fail khi chạy cùng suite.
- Pass khi chạy tuần tự nhưng fail khi chạy song song.
- Fail ở CI nhưng pass trên máy phát triển.
- Fail ở lần đầu nhưng pass khi retry.
- Chỉ fail với một random seed hoặc một thứ tự test.
- Thất bại theo thời điểm do race condition hoặc eventual consistency.

### 1.1. Flaky là mô tả tính ổn định, không phải kết luận về lỗi

Khi một test pass/fail không nhất quán, ta biết kết quả có biến thiên. Ta chưa biết biến thiên đến từ đâu. Có thể là:

1. Test không đồng bộ đúng với ứng dụng.
2. Test dùng dữ liệu hoặc tài nguyên chung.
3. Sản phẩm có race condition hoặc lỗi phụ thuộc timing.
4. Service bên ngoài không ổn định.
5. Runner thiếu tài nguyên hoặc môi trường bị thay đổi.
6. Công cụ kiểm thử, browser hoặc driver có vấn đề.

Vì vậy, không nên gắn nhãn “test flaky” để đóng defect ngay khi thấy retry pass. Cần điều tra nguồn biến thiên và đánh giá failure có đại diện cho hành vi sản phẩm hay không.

### 1.2. Phân biệt ba câu hỏi

Khi một test có kết quả không ổn định, hãy tách ba câu hỏi:

- **Hiện tượng:** kết quả test có thay đổi giữa các attempt không?
- **Nguyên nhân:** yếu tố nào làm kết quả thay đổi?
- **Ý nghĩa sản phẩm:** failure có cho thấy người dùng hoặc hệ thống có thể gặp hành vi sai không?

Một test có thể flaky do race condition thật của sản phẩm. Trong trường hợp đó, test không ổn định nhưng failure vẫn là defect cần sửa.

## 2. Phân biệt flaky test với lỗi sản phẩm chập chờn

Đây là phân biệt quan trọng nhất. Cả hai đều có thể tạo ra kết quả lúc pass, lúc fail, nhưng cách xử lý khác nhau.

| Tiêu chí | Flaky do test/harness | Lỗi sản phẩm chập chờn |
|---|---|---|
| Hành vi được kiểm tra | Assertion, locator, wait hoặc setup không phản ánh đúng trạng thái | Sản phẩm thực sự vi phạm yêu cầu trong một số điều kiện |
| Dấu hiệu thường gặp | Test đọc quá sớm, selector mơ hồ, dữ liệu dùng chung | Race condition, mất cập nhật, deadlock, timeout hoặc sai state |
| Khi chạy thủ công | Có thể khó tái hiện vì harness tạo điều kiện khác | Có thể tái hiện khi tạo đúng tải, thứ tự hoặc timing |
| Bằng chứng | Log cho thấy test thao tác sai, dữ liệu chưa sẵn sàng hoặc cleanup lỗi | Trace/log cho thấy code path hoặc trạng thái nghiệp vụ sai |
| Hướng sửa | Sửa đồng bộ, fixture, assertion, isolation hoặc harness | Sửa code, transaction, concurrency, timeout hoặc thiết kế hệ thống |

### 2.1. Ví dụ flaky do test

UI test bấm nút Submit rồi lập tức kiểm tra thông báo thành công. Ứng dụng cần thời gian gửi request và cập nhật giao diện. Nếu test đọc DOM trước khi cập nhật, nó có thể fail dù ứng dụng vẫn hoạt động đúng.

Test này cần chờ điều kiện có ý nghĩa, chẳng hạn alert xuất hiện hoặc response hoàn tất, thay vì sleep một khoảng cố định rồi giả định trạng thái đã sẵn sàng.

Một ví dụ khác là test tìm phần tử bằng selector khớp nhiều node. Khi DOM thay đổi thứ tự, test có thể thao tác nhầm phần tử. Đây là vấn đề của locator hoặc hợp đồng UI test.

### 2.2. Ví dụ lỗi sản phẩm chập chờn

Hai request đồng thời cập nhật cùng một số dư. Trong một số lịch thực thi, cả hai request đều đọc giá trị cũ rồi ghi đè kết quả của nhau. Test có thể pass khi request chạy lần lượt và fail khi chạy song song.

Nếu người dùng thật cũng có thể gửi hai request đồng thời, đây là lỗi concurrency của sản phẩm. Việc test chỉ fail trong một số lịch thực thi không làm lỗi đó trở thành false positive.

### 2.3. Một test flaky vẫn có thể là test tốt

Test có thể phát hiện lỗi race condition hiếm mà sản phẩm thật sự mắc phải. Nếu test phản ánh một điều kiện hợp lệ và failure cho thấy kết quả nghiệp vụ sai, cần sửa sản phẩm hoặc thiết kế lại kiểm thử concurrency để tái hiện rõ hơn.

Không quarantine một test chỉ vì nó khó tái lập nếu failure có ý nghĩa đối với người dùng. Hãy giữ bằng chứng và đánh giá rủi ro sản phẩm trước khi quyết định.

## 3. Nguồn biến thiên thường gặp

Tìm nguyên nhân bắt đầu bằng việc phân loại yếu tố có thể thay đổi giữa các attempt.

### 3.1. Timing và đồng bộ

- Test chờ bằng sleep cố định.
- Assertion chạy trước khi UI/API hoàn tất cập nhật.
- Animation, debounce hoặc polling chưa kết thúc.
- Eventual consistency khiến dữ liệu xuất hiện trễ.
- Timeout quá thấp so với thời gian thực tế.
- Thread hoặc process chưa hoàn tất nhưng test đã đọc kết quả.

### 3.2. Trạng thái và dữ liệu dùng chung

- Test phụ thuộc thứ tự chạy.
- Một test sửa static field hoặc system property nhưng không phục hồi.
- Nhiều worker dùng chung record, schema, queue hoặc file.
- Cleanup không chạy khi test fail.
- Fixture phụ thuộc dữ liệu còn sót từ lần chạy trước.
- Cache hoặc singleton giữ state giữa test.

### 3.3. Concurrency và race condition

- Nhiều thread truy cập cùng tài nguyên.
- Test chạy song song nhưng tài nguyên không được cô lập.
- Lock không bao phủ đúng critical section.
- Shared mutable state không được đồng bộ.
- Process hoặc worker cũ vẫn chạy sau khi coordinator retry.
- Message được xử lý trùng hoặc sai thứ tự.

### 3.4. Môi trường và hạ tầng

- CPU throttling, memory pressure hoặc GC pause.
- Runner image, JDK, browser hoặc driver khác version.
- Network latency, DNS, TLS hoặc proxy.
- Container restart, service chưa Ready hoặc health check thiếu.
- Disk đầy, file permission hoặc filesystem khác biệt.
- Clock, locale, timezone hoặc encoding không nhất quán.

### 3.5. Dependency và dịch vụ ngoài

- API sandbox rate limit hoặc gián đoạn.
- Database/broker bị quá tải.
- Dữ liệu bên ngoài thay đổi.
- Test phụ thuộc một endpoint không kiểm soát được.
- Service trả lỗi tạm thời hoặc response không xác định.

### 3.6. Randomness

- Random seed không được lưu.
- Test sinh dữ liệu ngẫu nhiên nhưng log không ghi giá trị đã dùng.
- Thứ tự collection/map không được đảm bảo.
- Test dựa vào thời gian hiện tại hoặc UUID mà không kiểm soát.

## 4. Phân loại failure trước khi sửa

Không bắt đầu bằng cách tăng timeout hoặc thêm retry. Trước tiên, phân loại failure dựa trên bằng chứng.

| Nhóm | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Assertion không đúng | Expected/actual khác nhau | Kiểm tra yêu cầu, test data và trạng thái sản phẩm |
| Synchronization | Timeout, element chưa xuất hiện, response chưa về | Kiểm tra wait condition và lifecycle bất đồng bộ |
| Test isolation | Chạy riêng pass, chạy suite fail | Kiểm tra shared state, order và cleanup |
| Concurrency | Chỉ fail khi chạy song song | Kiểm tra race condition ở test và sản phẩm |
| Infrastructure | Runner/service restart, resource pressure | Kiểm tra runner, container, network và dependency |
| External dependency | Lỗi theo endpoint hoặc thời điểm | Kiểm tra quota, availability, response và sandbox |
| Tooling | Browser/driver crash, fork JVM chết | Kiểm tra version, process log và compatibility |
| Product intermittent | Request hợp lệ tạo kết quả nghiệp vụ sai không ổn định | Tái hiện với trace và tải/đồng thời phù hợp |

Một failure có thể thuộc nhiều nhóm. Ví dụ, CPU pressure ở runner làm test chậm; test có timeout quá thấp; đồng thời sản phẩm cũng có latency bất thường. Ghi nhận các yếu tố góp phần thay vì ép mọi lỗi vào một nguyên nhân duy nhất.

## 5. Quy trình tái lập có kiểm soát

Mục tiêu của reproduction là tìm điều kiện làm failure xuất hiện và phân biệt các giả thuyết. Chạy lại nhiều lần mà không lưu điều kiện thường chỉ tạo thêm dữ liệu khó diễn giải.

### 5.1. Giữ nguyên đầu vào

Trước khi chạy lại, ghi:

- Commit và build artifact.
- Test ID và suite.
- JDK, build tool, browser/driver và OS image.
- Dependency version và service image.
- Test data namespace và fixture version.
- Random seed.
- Locale, timezone và clock.
- Số worker, shard và test order.
- Timeout và retry policy.
- Run ID, worker ID và attempt ID.

Không giả định “cùng commit” nghĩa là môi trường hoàn toàn giống nhau. Runner image, dependency động hoặc service bên ngoài có thể đã thay đổi.

### 5.2. Chạy test riêng

Chạy test thất bại một mình trong cùng môi trường và cùng data namespace nếu có thể. Nếu pass khi chạy riêng nhưng fail trong suite, ưu tiên điều tra thứ tự, shared state, cleanup và concurrency.

Chạy riêng không chứng minh test đúng; nó chỉ giúp phân biệt một số nguồn biến thiên.

### 5.3. Chạy theo thứ tự

Nếu nghi ngờ test order:

1. Chạy test B riêng.
2. Chạy A rồi B.
3. Chạy B rồi A.
4. Chạy A và B trong process mới.
5. So sánh state trước/sau từng test.

Nếu chỉ A→B gây lỗi, kiểm tra tài nguyên A để lại và cleanup trước khi B bắt đầu.

### 5.4. Chạy tuần tự và song song

So sánh:

- Một worker, một fork.
- Nhiều worker nhưng dữ liệu riêng.
- Nhiều worker cùng sử dụng dependency.
- Mức song song tăng dần.

Nếu failure chỉ xuất hiện khi chạy song song, xác định shared resource và critical section. Sau đó phân biệt test harness đang ghi đè dữ liệu với sản phẩm có lỗi concurrency thực sự.

### 5.5. Lặp lại với seed cố định

Nếu test dùng random data, lưu seed và cho phép chạy lại với seed đó. Khi tìm được seed gây lỗi, giữ lại làm regression input. Nếu lỗi biến mất khi cố định seed, điều đó cho thấy randomness có liên quan nhưng chưa chỉ ra code nào sai.

### 5.6. Không thay nhiều biến cùng lúc

Không đồng thời tăng timeout, giảm worker, đổi browser, reset database và sửa fixture rồi kết luận đã tìm được nguyên nhân. Thay từng yếu tố hoặc thiết kế ma trận có kiểm soát để biết yếu tố nào tác động.

## 6. Đo độ flaky và diễn giải kết quả lặp

Số lần pass/fail giúp mô tả mức độ không ổn định, nhưng cần cẩn trọng khi diễn giải.

### 6.1. Failure rate quan sát

Nếu một test fail 3 lần trong 100 attempt, failure rate quan sát là 3%. Đây là mô tả mẫu đã chạy, không phải bảo đảm xác suất thật của mọi môi trường.

Ghi cả số lần chạy và số lần fail:

| Test | Attempts | Failures | Failure rate quan sát |
|---|---:|---:|---:|
| Test A | 100 | 3 | 3% |
| Test B | 20 | 2 | 10% |
| Test C | 5 | 1 | 20% |

Test C có tỷ lệ quan sát cao nhưng mẫu rất nhỏ. Không nên xếp mức độ nghiêm trọng chỉ theo tỷ lệ mà bỏ qua số lần chạy, tác động và điều kiện.

### 6.2. Không có failure không chứng minh test ổn định

Nếu chạy n lần mà không fail, vẫn có thể tồn tại failure hiếm. Với giả định các lần chạy độc lập và cùng điều kiện, quy tắc gần đúng “3/n” cho giới hạn trên 95% của failure rate khi quan sát 0 failure. Ví dụ 0/100 chỉ gợi ý tỷ lệ có thể dưới khoảng 3%, không chứng minh bằng 0.

Giả định độc lập thường không hoàn toàn đúng: các lần chạy có thể dùng cùng runner, cache, service hoặc seed. Vì vậy, dùng con số này như trực giác về giới hạn mẫu, không phải chứng nhận chất lượng.

### 6.3. Phân tầng theo điều kiện

Tỷ lệ chung có thể che giấu điều kiện gây lỗi. Phân tách theo:

- Runner image hoặc host.
- JDK/browser version.
- Worker count.
- Shard hoặc test order.
- Random seed.
- Service dependency và thời điểm.
- Data fixture hoặc namespace.

Ví dụ, test có thể pass 100% khi chạy tuần tự nhưng fail 8% khi chạy với 8 worker. Tỷ lệ tổng hợp không cho thấy mối liên hệ rõ như phân tầng.

### 6.4. Lưu từng attempt

Không chỉ lưu kết quả cuối cùng sau retry. Mỗi attempt cần có:

- Trạng thái và failure category.
- Thời gian bắt đầu/kết thúc.
- Stack trace và assertion.
- Log/trace/artifact.
- Environment metadata.
- Seed, order, worker và shard.
- Lý do retry hoặc cancellation.

Nếu attempt đầu fail, attempt sau pass, report tổng hợp cần thể hiện cả hai.

## 7. Phân biệt lỗi test với lỗi sản phẩm bằng bằng chứng

Đây là bước đánh giá ý nghĩa của failure. Không chỉ hỏi “có tái lập được không?” mà còn hỏi “failure có phản ánh hành vi không đúng của sản phẩm trong một điều kiện hợp lệ không?”.

### 7.1. Kiểm tra assertion và yêu cầu

- Expected có đúng với yêu cầu hiện tại không?
- Test có dùng đúng dữ liệu và trạng thái đầu vào không?
- Assertion có kiểm tra điều người dùng quan tâm hay chi tiết nội bộ không ổn định?
- Test có giả định thứ tự hoặc thời gian không được bảo đảm không?
- Response/state được đọc có thuộc đúng request/test attempt không?

Assertion sai hoặc quá chặt có thể tạo false positive. Nhưng nếu assertion thất bại vì sản phẩm trả kết quả nghiệp vụ sai, đó là defect.

### 7.2. Kiểm tra cơ chế chờ

Tránh sleep cố định như một đồng bộ hóa tổng quát:

~~~java
Thread.sleep(2000);
assertTrue(order.isCompleted());
~~~

Thời gian hai giây có thể quá ngắn trên runner chậm và quá dài trên runner nhanh. Thay vào đó, chờ điều kiện có ý nghĩa với timeout rõ:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .until(() -> orderRepository.isCompleted(orderId));
~~~

Ví dụ dùng Awaitility. Điều kiện phải là trạng thái cần xác minh và có truy vấn an toàn; không poll một endpoint gây side effect hoặc tạo tải quá mức.

### 7.3. Kiểm tra trạng thái nghiệp vụ

Nếu test fail khi hai request cập nhật cùng dữ liệu, kiểm tra:

- Có mất update hoặc ghi đè dữ liệu không?
- Có vi phạm invariant nghiệp vụ không?
- Transaction isolation và optimistic/pessimistic locking có đúng không?
- Request retry có tạo side effect trùng không?
- Kết quả sai có thể xảy ra với người dùng thật không?

Nếu có, failure có ý nghĩa sản phẩm ngay cả khi chỉ xuất hiện dưới timing hiếm.

### 7.4. Đối chiếu nhiều nguồn

Kết hợp:

- Test report và assertion.
- Application log với correlation ID.
- Distributed trace và downstream span.
- Database state hoặc transaction evidence.
- Container/runner log.
- Browser console/network trace cho UI.

Không có log không chứng minh sự kiện không xảy ra. Kiểm tra sampling, flush, collector và thời điểm cleanup.

### 7.5. Dấu hiệu nghiêng về lỗi harness

- Locator khớp nhiều phần tử hoặc phụ thuộc DOM order.
- Test đọc trạng thái trước khi UI/API hoàn tất.
- Test dùng chung file, account hoặc database record.
- Teardown đóng browser trước khi capture.
- Assertion phụ thuộc timestamp/UUID không được kiểm soát.
- Test pass khi dùng đúng wait condition và dữ liệu riêng, không cần thay đổi sản phẩm.

### 7.6. Dấu hiệu nghiêng về lỗi sản phẩm

- Request hợp lệ trả kết quả nghiệp vụ sai.
- Trace cho thấy race condition hoặc transaction conflict.
- Failure xảy ra khi tải/đồng thời hợp lệ.
- Database state vi phạm invariant sau request.
- Lỗi có thể quan sát qua API hoặc UI ngoài test harness.
- Thay đổi sản phẩm hoặc concurrency control làm failure biến mất trong điều kiện tương đương.

Đây là dấu hiệu định hướng, không phải checklist tự động kết luận. Một lỗi sản phẩm có thể chỉ lộ ra khi test harness tạo đúng điều kiện hiếm.

## 8. Các ví dụ chẩn đoán

### 8.1. UI test lúc pass lúc fail

**Hiện tượng:** test click Save, đôi khi không thấy thông báo thành công.

**Giả thuyết test:** test kiểm tra alert trước khi response hoàn tất.

**Giả thuyết sản phẩm:** request lưu dữ liệu đôi khi thất bại hoặc bị mất.

**Bằng chứng cần lấy:** browser trace, network response, console log, request ID và trạng thái record sau thao tác.

**Cách phân biệt:** nếu response 200 và record đã lưu nhưng alert xuất hiện sau assertion, sửa wait/locator. Nếu response 500 hoặc record không được lưu trong một số attempt, điều tra sản phẩm.

### 8.2. API test chỉ fail khi chạy song song

**Hiện tượng:** test tạo user với email cố định. Khi chạy một worker thì pass; khi chạy nhiều worker thì thỉnh thoảng nhận conflict.

**Giả thuyết test/data:** nhiều worker cùng tạo một email.

**Giả thuyết sản phẩm:** hệ thống xử lý uniqueness hoặc transaction chưa đúng.

**Bằng chứng:** worker ID, payload, database constraint, request trace và data namespace.

**Cách phân biệt:** dùng email riêng theo worker để kiểm tra isolation. Sau đó chạy test concurrency với cùng business key có chủ đích để xác minh sản phẩm có xử lý xung đột đúng contract không.

### 8.3. Test fail sau một test khác

**Hiện tượng:** test B pass riêng nhưng fail khi chạy sau A.

**Giả thuyết:** A để lại system property, static state, database record hoặc file tạm.

**Bằng chứng:** thứ tự test, setup/teardown log, state trước/sau và file output.

**Cách phân biệt:** chạy B trong process mới; chạy A→B; xác minh cleanup; chạy B→A. Nếu cleanup của A làm B ổn định, nguyên nhân nằm ở isolation/lifecycle.

### 8.4. Test chỉ fail trên CI

**Hiện tượng:** local pass, CI fail với timeout.

**Giả thuyết:** runner CPU throttling hoặc service readiness chậm.

**Giả thuyết sản phẩm:** hệ thống có latency tail vượt SLA trong tải CI tương đương.

**Bằng chứng:** runner resource metrics, service trace, JDK/browser/image version, timeout layer và test duration breakdown.

**Cách phân biệt:** chạy cùng artifact trên runner có tài nguyên tương đương; đo thời gian từng đoạn; không chỉ tăng timeout để làm pass.

### 8.5. Retry pass sau khi attempt đầu fail

**Hiện tượng:** attempt đầu gặp connection reset, attempt hai pass.

**Không thể kết luận ngay:** đây có thể là lỗi network tạm thời, service restart, race trong test setup hoặc lỗi sản phẩm được retry che khuất.

**Bằng chứng:** giữ log cả hai attempt, request ID, container event, service health, retry timing và side effect.

**Cách phân biệt:** xác minh request đầu đã tạo dữ liệu chưa; kiểm tra service/network ở thời điểm đó; chạy lại có kiểm soát. Nếu retry có thể tạo side effect trùng, cần idempotency hoặc đối soát.

## 9. Kỹ thuật sửa flaky test

Chỉ sửa sau khi có giả thuyết hợp lý. Mục tiêu là loại bỏ nguồn biến thiên không mong muốn mà vẫn giữ khả năng phát hiện lỗi sản phẩm.

### 9.1. Chờ theo điều kiện

Ưu tiên explicit wait hoặc polling có deadline thay cho sleep cố định. Điều kiện chờ cần gắn với trạng thái cần xác minh: element visible, response hoàn tất, message được consume hoặc record đạt trạng thái mong muốn.

Không tăng timeout vô hạn. Nếu hệ thống không đạt điều kiện trong giới hạn hợp lý, test phải fail với bằng chứng rõ.

### 9.2. Dữ liệu riêng cho từng test

- Tạo record với ID duy nhất theo run/test/worker.
- Dùng schema/tenant/namespace riêng khi cần.
- Không phụ thuộc vào dữ liệu của test trước.
- Cleanup chỉ dữ liệu do test sở hữu.
- Ghi seed và fixture version.

Nếu test cần xác minh xung đột trên cùng một business key, tạo tình huống dùng chung có chủ đích trong test đó; không để các test không liên quan tranh chấp ngoài ý muốn.

### 9.3. Cô lập shared state

- Khôi phục system property trong finally.
- Reset static state và singleton giữa test nếu thiết kế cho phép.
- Không dùng shared mutable object giữa worker.
- Dùng lock khi tài nguyên thật sự phải dùng chung.
- Tắt song song có phạm vi hẹp khi test không thể cô lập ngay, đồng thời tạo defect để xử lý nguyên nhân.

### 9.4. Assertion ổn định

Assert vào hành vi hoặc contract ổn định. Tránh phụ thuộc:

- Thứ tự phần tử không được đảm bảo.
- Nội dung timestamp chính xác khi không inject clock.
- ID ngẫu nhiên không có ý nghĩa nghiệp vụ.
- CSS class hoặc cấu trúc DOM nội bộ thay đổi thường xuyên.
- Message lỗi phụ thuộc locale hoặc implementation detail.

### 9.5. Clock và randomness có thể kiểm soát

Inject Clock cho code phụ thuộc thời gian. Cố định seed khi cần tái lập dữ liệu ngẫu nhiên. Nếu test xác minh tính ngẫu nhiên, dùng tiêu chí thống kê phù hợp thay vì kỳ vọng một chuỗi cụ thể.

### 9.6. Dependency và service readiness

Dùng health check/readiness thay vì sleep. Pin version service image, ghi lại endpoint/version và tách dữ liệu theo run. Nếu dependency ngoài không ổn định, cân nhắc contract test hoặc stub có kiểm soát cho test không cần xác minh dependency đó.

## 10. Dùng JUnit để phát hiện và khoanh vùng

JUnit Jupiter hỗ trợ lặp test, lifecycle callback và kiểm soát execution mode. Các công cụ này hữu ích cho chẩn đoán, nhưng không thay thế việc tìm nguyên nhân.

### 10.1. Lặp test có giới hạn

~~~java
@RepeatedTest(20)
void createsOrder() {
    // Arrange with isolated data for this invocation
    // Execute the operation
    // Assert the business outcome
}
~~~

Repeated test giúp quan sát failure rate trong cùng một process/config. Cần đảm bảo mỗi invocation có dữ liệu riêng hoặc reset đúng trạng thái; nếu không, các lần lặp tự gây nhiễu lẫn nhau.

### 10.2. Chẩn đoán song song

Có thể tạm chạy test tuần tự để xem failure có liên quan concurrency hay không:

~~~java
@Execution(ExecutionMode.SAME_THREAD)
class SharedResourceTest {
    // Tests that temporarily require serialized execution
}
~~~

Đây là biện pháp khoanh vùng hoặc giới hạn phạm vi nếu tài nguyên buộc phải dùng chung. Nó không sửa race condition trong sản phẩm và không đảm bảo tuần tự hóa process/CI job khác.

### 10.3. Ghi attempt và seed

Dùng extension hoặc listener để ghi:

- Unique test ID.
- Repetition index hoặc retry attempt.
- Random seed.
- Worker/thread ID.
- Start/end time.
- Failure category và exception.

Đảm bảo context được xóa sau test để không rò sang invocation khác.

### 10.4. Giữ failure đầu tiên

Nếu framework hoặc CI có retry, lưu report và log từng attempt. Kết quả tổng hợp cần phân biệt:

- Fail rồi pass sau retry.
- Fail tất cả attempt.
- Pass ngay lần đầu.
- Bị abort/cancel hoặc không chạy.

Không chuyển “fail rồi pass” thành một kết quả xanh không có chú thích.

## 11. Retry và quarantine

Retry và quarantine là công cụ quản lý vận hành, không phải cách chữa nguyên nhân.

### 11.1. Retry khi nào?

Retry có thể hữu ích khi:

- Lỗi hạ tầng transient được nhận diện.
- Cần thu thêm bằng chứng để phân loại failure.
- Chính sách cho phép một lần retry có giới hạn.

Retry không nên được dùng để:

- Che assertion fail có ý nghĩa nghiệp vụ.
- Biến lỗi sản phẩm chập chờn thành pass.
- Lặp vô hạn đến khi một attempt pass.
- Bỏ qua side effect có thể bị tạo trùng.

### 11.2. Ghi rõ flaky outcome

Nếu attempt đầu fail nhưng retry pass, đánh dấu trạng thái như FLAKY hoặc RETRIED_PASS theo hệ thống. Lưu failure đầu tiên, nguyên nhân chưa rõ và liên kết đến defect theo dõi.

### 11.3. Quarantine có thời hạn

Có thể tạm đưa test flaky ra khỏi gate blocking nếu nó gây nhiễu nghiêm trọng cho pipeline, nhưng cần:

- Lý do và bằng chứng.
- Owner chịu trách nhiệm.
- Defect/ticket liên kết.
- Phạm vi suite bị ảnh hưởng.
- Ngày quarantine và hạn xem xét.
- Chạy test trong job riêng để vẫn thu kết quả.
- Điều kiện đưa test trở lại gate.

Không xóa test hoặc ngừng chạy mà không có kế hoạch. Nếu failure có khả năng là lỗi sản phẩm nghiêm trọng, không quarantine để che rủi ro; cần đánh giá theo mức độ ảnh hưởng.

### 11.4. Tiêu chí đưa test trở lại

Test chỉ nên được đưa lại gate sau khi:

- Nguồn biến thiên đã được sửa hoặc kiểm soát.
- Chạy lặp trong điều kiện đại diện.
- Chạy theo thứ tự và mức song song phù hợp.
- Không còn failure không giải thích được trong mẫu quan sát.
- Report và owner xác nhận đã xử lý.

Số lần pass cần thiết phụ thuộc rủi ro và tần suất lỗi trước đó; không có một con số chung phù hợp mọi test.

## 12. Theo dõi flaky test trong CI/CD

CI nên ghi nhận flaky outcome riêng thay vì chỉ pass/fail cuối cùng.

### 12.1. Chỉ số nên theo dõi

- Số test có ít nhất một lần fail rồi pass sau retry.
- Flaky rate theo test, suite và module.
- Số attempt trung bình trên một test.
- Tỷ lệ fail theo runner image/JDK/browser.
- Tỷ lệ fail theo worker count và shard.
- Test bị quarantine và thời gian nằm trong quarantine.
- Thời gian từ phát hiện đến sửa.
- Số failure được xác nhận là defect sản phẩm.

### 12.2. Tránh xếp hạng sai

Test chạy rất nhiều lần có nhiều cơ hội phát hiện failure hơn test ít chạy. Khi so sánh, ghi cả số attempt và số failure. Phân tầng theo môi trường và điều kiện để không quy lỗi cho test chỉ vì nó được chạy trong suite nặng hơn.

### 12.3. Lưu lịch sử attempt

Lịch sử giúp thấy test có xu hướng xấu đi sau một thay đổi hoặc chỉ fail trên một runner. Giữ metadata và artifact theo retention đủ dài để so sánh trước/sau sửa.

### 12.4. Cảnh báo có mục tiêu

Đặt cảnh báo khi flaky rate vượt ngưỡng do nhóm xác định, hoặc khi một test bắt đầu có fail-then-pass liên tục. Cảnh báo nên dẫn đến owner và hành động cụ thể, không chỉ gửi một bảng xếp hạng dài.

## 13. Quy trình xử lý flaky test

Một quy trình thực tế:

1. Ghi nhận test, run ID, attempt và failure ban đầu.
2. Giữ log, report, trace, seed và metadata môi trường.
3. Xác minh test có thực sự chạy cùng code, config và data không.
4. Chạy riêng test trong điều kiện tương đương.
5. Chạy test theo thứ tự nghi vấn và trong process mới.
6. So sánh tuần tự với song song.
7. Kiểm tra dữ liệu, cleanup, clock, randomness và dependency.
8. Đánh giá failure có phản ánh hành vi sản phẩm sai không.
9. Viết giả thuyết và phép thử phân biệt test/harness với product defect.
10. Sửa nguyên nhân ở đúng lớp.
11. Chạy regression và lặp lại có kiểm soát.
12. Nếu cần quarantine tạm thời, ghi owner, deadline và kế hoạch đưa lại gate.
13. Theo dõi flaky rate sau sửa.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Test có kết quả không ổn định"] --> B["Giữ từng attempt và metadata"]
    B --> C["Chạy riêng, theo thứ tự và song song"]
    C --> D["Phân loại nguồn biến thiên"]
    D --> E{"Failure có phản ánh hành vi sản phẩm sai?"}
    E -->|Có hoặc chưa loại trừ| F["Điều tra defect sản phẩm"]
    E -->|Không, harness/test sai đã rõ| G["Sửa test hoặc môi trường"]
    F --> H["Sửa nguyên nhân và regression"]
    G --> H
    H --> I["Chạy lặp có kiểm soát"]
    I --> J{"Kết quả ổn định và đúng contract?"}
    J -->|Có| K["Đưa lại gate và theo dõi"]
    J -->|Chưa| D
~~~

## 14. Những sai lầm thường gặp

- **Gọi mọi fail-then-pass là flaky test vô hại:** có thể là lỗi sản phẩm chập chờn.
- **Retry đến khi pass:** che failure và làm mất tín hiệu chất lượng.
- **Tăng timeout ngay lập tức:** có thể che deadlock, latency regression hoặc wait sai.
- **Dùng sleep cố định:** vẫn có thể fail trên runner chậm và làm suite chậm trên runner nhanh.
- **Chỉ chạy test riêng:** bỏ qua state leak và race trong suite.
- **Chỉ chạy tuần tự:** có thể che lỗi concurrency thật.
- **Không lưu random seed:** không tái lập được input gây lỗi.
- **Không lưu attempt đầu:** mất bằng chứng khi retry pass.
- **Dùng dữ liệu chung:** test có thể ghi đè hoặc xóa dữ liệu của nhau.
- **Quarantine không thời hạn:** test bị loại khỏi kiểm soát chất lượng vô thời hạn.
- **Sửa test để chấp nhận kết quả sai:** làm giảm khả năng phát hiện defect.
- **Chỉ nhìn tỷ lệ phần trăm:** bỏ qua cỡ mẫu và điều kiện chạy.
- **Coi không tái lập được là không phải lỗi:** race hiếm vẫn có thể ảnh hưởng người dùng.
- **Thay nhiều yếu tố cùng lúc:** không xác định được nguyên nhân.
- **Không theo dõi sau sửa:** failure có thể quay lại trong một điều kiện khác.

## Checklist phân biệt flaky test và lỗi sản phẩm chập chờn

- [ ] Ghi rõ test ID, run ID, worker, attempt và commit.
- [ ] Giữ log/report/trace của mọi attempt, kể cả lần fail trước retry.
- [ ] Ghi JDK, browser, OS, runner image và dependency version.
- [ ] Ghi test data namespace, fixture version và random seed.
- [ ] Xác minh timeout, retry policy và test order.
- [ ] Chạy riêng test trong điều kiện tương đương.
- [ ] Chạy theo thứ tự nghi vấn và kiểm tra cleanup/state leak.
- [ ] So sánh chạy tuần tự và song song.
- [ ] Kiểm tra assertion, locator và điều kiện chờ.
- [ ] Kiểm tra request/trace và trạng thái nghiệp vụ khi failure xảy ra.
- [ ] Xác định failure có thể ảnh hưởng người dùng trong điều kiện hợp lệ không.
- [ ] Phân biệt lỗi test, sản phẩm, dependency, runner và tooling.
- [ ] Thay đổi từng yếu tố có kiểm soát khi tái lập.
- [ ] Báo cáo cả số attempt và số failure; không suy diễn từ mẫu quá nhỏ.
- [ ] Nếu retry pass, vẫn lưu trạng thái fail-then-pass và liên kết defect.
- [ ] Quarantine có owner, lý do, thời hạn và kế hoạch khôi phục.
- [ ] Regression xác minh đúng lớp nguyên nhân đã được sửa.
- [ ] Theo dõi flaky rate sau khi test trở lại gate.

## Kết luận

Flaky test là hiện tượng kết quả kiểm thử thay đổi giữa các lần chạy được cho là tương đương; nó chưa cho biết lỗi nằm ở test hay sản phẩm. Muốn phân biệt, hãy giữ từng attempt và điều kiện thực thi, tái lập bằng chạy riêng/theo thứ tự/song song, kiểm tra dữ liệu và đồng bộ, rồi đối chiếu assertion với trạng thái nghiệp vụ và trace. Nếu failure cho thấy sản phẩm vi phạm yêu cầu trong điều kiện hợp lệ, đó là lỗi sản phẩm chập chờn cần được xử lý dù khó tái lập. Retry và quarantine chỉ hỗ trợ vận hành tạm thời; sửa đúng nguyên nhân, regression có kiểm soát và theo dõi sau sửa mới khôi phục được niềm tin vào test suite.
