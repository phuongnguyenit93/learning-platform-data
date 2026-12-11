# Bổ sung test tái hiện lỗi vào bộ kiểm thử phù hợp

Khi một defect được xác nhận, việc sửa code mới chỉ giải quyết một phần công việc. Nếu không bổ sung một test có thể tái hiện hành vi sai, lỗi có thể quay lại trong lần thay đổi sau mà pipeline không phát hiện. Test hồi quy cho defect cần mô tả đúng điều kiện đã gây lỗi, kiểm tra hành vi mà sản phẩm cam kết và được đặt vào bộ kiểm thử phù hợp để tiếp tục chạy ở những lần build sau.

Một test tái hiện lỗi tốt phải chứng minh được hai điều: nó thất bại trên phiên bản còn lỗi vì đúng hành vi cần sửa, và nó pass sau khi fix được áp dụng. Test cần giữ điều kiện quan trọng của defect nhưng vẫn đủ ổn định, độc lập và dễ hiểu. Nếu test chỉ pass vì mock bỏ qua phần gây lỗi, hoặc fail do môi trường không sẵn sàng, nó không bảo vệ được hành vi đã từng hỏng.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, bổ sung test tái hiện lỗi giúp kết quả sửa defect được xác minh và duy trì trong regression suite. Bài học này trình bày cách chuyển bằng chứng defect thành test, chọn đúng test layer và suite, thiết kế assertion, xác nhận red-green, tích hợp CI và bảo trì test theo thời gian.

## 1. Vì sao cần bổ sung test cho defect đã sửa?

Một defect đã được sửa có thể tái xuất hiện khi:

- Code liên quan được refactor hoặc tối ưu.
- Một dependency hoặc thư viện được nâng phiên bản.
- Schema, API contract hoặc cấu hình thay đổi.
- Một nhánh điều kiện bị bỏ sót khi thêm tính năng mới.
- Test fixture hoặc dữ liệu thay đổi khiến đường lỗi xuất hiện lại.
- Một thành phần khác làm thay đổi thứ tự xử lý hoặc concurrency.

Nếu chỉ kiểm tra thủ công một lần sau khi fix, bằng chứng đó không tự động bảo vệ các build sau. Regression test biến điều kiện phát hiện defect thành một kiểm tra có thể chạy lặp lại trong test suite.

Test mới cũng là tài liệu thực thi về hành vi từng bị sai. Tên test, dữ liệu và assertion giải thích điều gì cần tiếp tục đúng, giúp developer hiểu lý do một nhánh code hoặc một invariant phải được giữ.

## 2. Bắt đầu từ bằng chứng defect

Không viết test chỉ dựa trên tiêu đề ticket như “retry bị lỗi” hoặc “API không ổn định”. Trước tiên, thu thập thông tin đủ để mô tả defect chính xác:

- Defect ID và component/feature liên quan.
- Test case hoặc scenario ban đầu phát hiện lỗi.
- Build, commit SHA, cấu hình và môi trường.
- Preconditions và dữ liệu đầu vào.
- Các bước tái hiện theo đúng thứ tự.
- Expected result theo requirement hoặc contract.
- Actual result đã quan sát.
- Tần suất tái hiện và điều kiện ảnh hưởng.
- Log, trace, screenshot, request ID và artifact.
- Workaround hoặc biện pháp tạm thời nếu có.

Tách sự kiện đã quan sát khỏi giả thuyết nguyên nhân. Ví dụ, “request retry tạo hai order record” là hành vi có thể quan sát; “do transaction race giữa hai worker” có thể là giả thuyết cần điều tra. Test nên bảo vệ hành vi nghiệp vụ đã xác nhận, trừ khi defect thực sự liên quan đến một contract kỹ thuật cụ thể.

## 3. Viết lại defect thành một hành vi có thể kiểm tra

Một defect report thường kể lại sự cố. Test case cần chuyển nó thành điều kiện, hành động và kết quả có thể kiểm tra tự động.

Có thể dùng cấu trúc:

1. **Given:** trạng thái ban đầu và dữ liệu cần thiết.
2. **When:** hành động hoặc chuỗi hành động làm xuất hiện defect.
3. **Then:** kết quả đúng mà hệ thống phải bảo đảm.

Ví dụ:

- Given: một yêu cầu tạo đơn hàng hợp lệ với idempotency key K.
- When: client gửi lại cùng yêu cầu với cùng key K sau khi không nhận được response đầu tiên.
- Then: hệ thống trả về cùng order identity và chỉ tạo một order cùng side effect tương ứng.

Cấu trúc này giữ trọng tâm vào hành vi. Nó cũng làm rõ test phải tạo ra điều kiện nào để lỗi có thể xuất hiện và assertion nào chứng minh defect đã được khắc phục.

## 4. Xác minh test có thể tái hiện lỗi trước khi sửa

Trước khi dùng test làm regression guard, cần chạy nó trên revision còn defect nếu có thể. Test phải fail vì assertion liên quan tới lỗi, không phải vì setup, timeout, thiếu dữ liệu hoặc lỗi runner.

Quy trình red-green:

1. Tạo test từ bằng chứng defect.
2. Chạy riêng test trên revision có lỗi.
3. Xác nhận test fail đúng assertion hoặc invariant dự kiến.
4. Lưu report và artifact của lần tái hiện.
5. Áp dụng fix.
6. Chạy lại test và xác nhận pass.
7. Chạy các test liên quan để phát hiện side effect.

Nếu không thể checkout revision cũ, có thể dùng môi trường tái hiện hoặc fixture đã lưu. Ghi rõ cách tái hiện và mức độ tin cậy. Không tuyên bố test đã chứng minh được defect nếu nó chưa từng fail trên hành vi lỗi và không có bằng chứng tương đương.

## 5. Phân biệt failure đúng với failure do test setup

Một test fail trên revision cũ chưa đủ để chứng minh nó bắt được defect. Cần xem failure signature.

Failure có ý nghĩa thường là:

- Assertion về order ID, state, count hoặc response không đạt.
- Invariant dữ liệu bị vi phạm.
- Một event/side effect xuất hiện nhiều lần.
- API trả status/body trái contract.
- Kết quả tính toán sai ở điều kiện đầu vào đã mô tả.

Failure không chứng minh defect nếu nó đến từ:

- Database hoặc broker chưa ready.
- Test account không tồn tại.
- Fixture seed thất bại.
- Port bị chiếm bởi run khác.
- Mock server không khởi động.
- Timeout quá ngắn hoặc runner bị mất.
- Assertion phụ thuộc vào thứ tự không được bảo đảm.

Ghi failure category và artifact cho lần red. Nếu test fail do setup, sửa test harness trước rồi chạy lại để xác nhận nó thực sự bắt được defect.

## 6. Chọn test layer phù hợp

Đặt test ở layer thấp nhất có thể tái hiện defect một cách đáng tin cậy, nhưng phải giữ đủ thành phần tạo ra lỗi.

| Layer | Phù hợp khi defect nằm ở | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Unit test | Thuật toán, điều kiện, state transition trong một đơn vị | Nhanh, cô lập, dễ xác định nguyên nhân | Không xác minh wiring hoặc dependency thật |
| Component/service test | Tương tác giữa các lớp trong một service | Kiểm tra logic và cấu hình gần thực tế | Dependency có thể vẫn được thay thế |
| Integration test | Transaction, database, broker, cache hoặc nhiều module | Xác minh tương tác thật giữa thành phần | Chậm hơn và cần quản lý môi trường |
| API/contract test | Request/response, schema, status và contract giữa service | Bảo vệ giao diện công khai | Có thể không kiểm tra side effect nội bộ |
| End-to-end test | Luồng xuyên nhiều service hoặc hệ thống | Kiểm tra hành vi tổng thể | Chậm, nhiều dependency và khó chẩn đoán |

Không đẩy mọi defect lên end-to-end test. Nếu lỗi nằm ở hàm tính thuế độc lập, unit test thường đủ. Nếu lỗi chỉ xuất hiện khi transaction và unique constraint tương tác với database thật, unit test có thể không tái hiện được; cần integration test.

## 7. Đặt test vào suite sở hữu hành vi

Test nên nằm trong suite mà nhóm chịu trách nhiệm duy trì hành vi liên quan:

- Test logic nghiệp vụ thuộc suite unit hoặc domain.
- Test transaction/database thuộc integration suite của service.
- Test contract thuộc suite API/provider-consumer.
- Test browser flow thuộc UI/E2E suite.
- Test retry, timeout và failover thuộc suite reliability hoặc resilience.
- Test migration thuộc suite upgrade/schema compatibility.

Đặt test theo component hoặc capability đang sở hữu contract, không chỉ theo team đã sửa code. Nếu defect đi qua nhiều service, chọn một test chính bảo vệ contract bị vi phạm và thêm test bổ trợ ở layer khác khi chúng kiểm tra rủi ro độc lập.

Tránh tạo một thư mục regression riêng chứa mọi test defect không có cấu trúc. Sau một thời gian, thư mục đó trở thành nơi khó tìm, khó chọn chạy và không rõ ownership.

## 8. Giữ assertion ở mức hành vi công khai

Test nên kiểm tra kết quả mà consumer hoặc nghiệp vụ được quyền dựa vào. Tránh khóa test vào chi tiết triển khai không thuộc contract, như tên private method, thứ tự gọi helper hoặc số lần một internal method được gọi nếu điều đó không phải yêu cầu.

Ví dụ, nếu defect là tạo hai order khi retry, assertion phù hợp có thể kiểm tra:

- Hai response tham chiếu cùng order ID.
- Chỉ có một order record cho idempotency key.
- Side effect được công bố, như outbox event, chỉ xuất hiện một lần.
- Trạng thái nghiệp vụ cuối đúng.

Không nhất thiết kiểm tra service gọi một repository method đúng hai lần hoặc dùng một class cụ thể. Nếu implementation thay đổi nhưng contract vẫn đúng, regression test nên tiếp tục pass.

## 9. Chọn dữ liệu test tối thiểu nhưng giữ điều kiện gây lỗi

Test data cần đủ để tái hiện defect và tránh các yếu tố không liên quan.

Một fixture tốt thường:

- Chỉ chứa các field cần cho đường lỗi.
- Có ID hoặc namespace riêng cho test.
- Có giá trị biên nếu defect phụ thuộc boundary.
- Có trạng thái ban đầu rõ ràng.
- Có thể tạo lại từ code hoặc fixture version.
- Có cleanup hoặc rollback xác định.
- Không dùng dữ liệu production hoặc secret.

Không đơn giản hóa dữ liệu đến mức loại bỏ nguyên nhân. Nếu defect chỉ xảy ra khi hai record cùng key hoặc khi một account có trạng thái pending, fixture phải giữ điều kiện đó.

Nếu dữ liệu gốc chứa thông tin nhạy cảm, tạo fixture tổng hợp có cùng cấu trúc và điều kiện nghiệp vụ, đồng thời loại bỏ dữ liệu cá nhân.

## 10. Bảo đảm test độc lập và xác định

Regression test cần cho kết quả ổn định khi chạy riêng, chạy cùng suite hoặc chạy song song.

Các nguyên tắc:

- Không phụ thuộc thứ tự test khác.
- Tạo dữ liệu riêng hoặc dùng namespace theo test/run.
- Không chia sẻ mutable fixture giữa test nếu không có cơ chế cô lập.
- Không dựa vào thời gian hệ thống thực nếu có thể dùng clock giả lập.
- Seed random và ghi seed khi randomness là một phần của scenario.
- Chờ điều kiện bằng polling có deadline thay vì sleep cố định.
- Cleanup tài nguyên ngay cả khi assertion fail.
- Không phụ thuộc vào một service ngoài không được kiểm soát nếu có thể dùng contract fixture.

Nếu defect là race condition, không loại bỏ concurrency khỏi test chỉ để nó ổn định. Cần thiết kế đồng bộ và điều kiện quan sát được để kích hoạt race có kiểm soát, đồng thời đặt deadline và lưu diagnostics.

## 11. Ví dụ: test hồi quy cho idempotency khi tạo đơn hàng

Giả sử defect đã xác nhận: client gửi lại cùng yêu cầu tạo đơn với cùng idempotency key sau timeout, nhưng hệ thống tạo hai order record và phát hai event. Test integration có thể kiểm tra contract và side effect.

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderIdempotencyRegressionTest {

    @Test
    void retryWithSameKeyReturnsOriginalOrderAndCreatesOneSideEffect() {
        String idempotencyKey = UUID.randomUUID().toString();
        CreateOrderRequest request = OrderFixtures.validRequest();

        OrderResponse first =
            orderApi.createOrder(request, idempotencyKey);

        OrderResponse retry =
            orderApi.createOrder(request, idempotencyKey);

        assertAll(
            () -> assertEquals(first.orderId(), retry.orderId()),
            () -> assertEquals(
                1L,
                orderRepository.countByIdempotencyKey(idempotencyKey)
            ),
            () -> assertEquals(
                1L,
                outboxRepository.countByAggregateId(first.orderId())
            )
        );
    }
}
~~~

Đây là ví dụ minh họa, giả định test harness có API client, fixture và repository test adapter. Trong suite contract chỉ kiểm tra những gì consumer quan sát được; kiểm tra repository/outbox phù hợp hơn ở integration suite.

Test tạo key mới cho mỗi lần thực thi để không phụ thuộc dữ liệu từ run trước. Hai request trong cùng scenario dùng cùng key vì chúng đại diện cho retry của cùng một logical operation. Trên revision còn lỗi, test phải bắt được order hoặc side effect bị nhân đôi. Sau fix, cả identity và count phải đúng.

Ví dụ trên kiểm tra semantics khi cùng key được gửi lại. Nếu defect cụ thể là server đã commit nhưng response đầu tiên bị mất trên đường truyền, hãy thêm proxy hoặc fault hook trong integration test để drop response sau commit rồi để client retry. Chỉ bỏ qua response trong test client khi cách đó thực sự mô phỏng đúng failure boundary đang cần xác minh.

## 12. Kiểm tra điều kiện biên liên quan đến defect

Một test tái hiện lỗi chính nên được bổ sung các trường hợp biên nếu chúng bảo vệ cùng invariant và không làm suite phình to không cần thiết.

Với idempotency, có thể cân nhắc:

- Cùng key, cùng payload, request lặp tuần tự.
- Cùng key, cùng payload, request đồng thời.
- Cùng key nhưng payload khác theo contract.
- Key hết hạn hoặc nằm ngoài retention window.
- Request đầu timeout sau khi server đã commit.
- Worker restart giữa commit và publish event.
- Hai instance nhận cùng key gần như đồng thời.

Không phải mọi biến thể đều thuộc một test case. Tách chúng thành test rõ mục tiêu, chọn layer phù hợp và chỉ đưa vào suite khi contract hoặc risk yêu cầu.

## 13. Kiểm thử lỗi đồng thời và timing

Một số defect chỉ xuất hiện khi nhiều request hoặc worker tương tác. Sleep ngẫu nhiên không phải cách đáng tin cậy để tái hiện race.

Có thể dùng:

- Barrier/latch để đồng bộ các request trước critical operation.
- Controlled executor với số worker cố định.
- Hook/test seam tại boundary được thiết kế cho kiểm thử.
- Database constraint hoặc transaction để xác minh invariant.
- Deadline tổng và timeout cho từng task.
- Repetition có giới hạn cùng seed và diagnostics.

Không thêm hook chỉ để kiểm soát private implementation nếu có thể kiểm tra qua contract. Nếu cần fault point hoặc test hook, giữ nó trong test profile và không để lộ ra môi trường production.

Với concurrency test, ghi số request thực sự được phát, số request hoàn tất, error và state cuối. Nếu worker không tới được barrier hoặc bị timeout, phân loại đó là test infrastructure failure thay vì kết luận defect đã tái hiện.

## 14. Kiểm thử xử lý bất đồng bộ

Defect trong queue, event handler hoặc background worker thường không hoàn tất ngay sau API response. Test phải đợi điều kiện nghiệp vụ terminal.

Ví dụ, API trả 202 Accepted chỉ có nghĩa request đã được tiếp nhận. Regression test cần poll operation status hoặc chờ event có correlation ID đến khi:

- Operation đạt trạng thái completed/failed theo contract.
- Side effect được xác nhận.
- Không còn duplicate hoặc missing event.
- Deadline của scenario chưa hết.

Không dùng Thread.sleep(5000) rồi giả định worker đã xong. Poll với timeout hữu hạn, log trạng thái quan sát và trả failure reason khi deadline hết.

Nếu test dùng message broker, tạo consumer group hoặc topic namespace riêng, commit offset rõ ràng và cleanup subscription sau test.

## 15. Khi nào dùng parameterized test?

Parameterized test phù hợp khi cùng một invariant cần kiểm tra trên nhiều input hoặc điều kiện có cấu trúc giống nhau.

Ví dụ:

- Các giá trị biên của số lượng, tiền tệ hoặc ngày.
- Các role khác nhau có cùng quy tắc authorization.
- Các trạng thái đơn hàng có cùng transition contract.
- Các loại timeout hoặc retryable error theo một policy.

Không gom các scenario khác bản chất vào một parameterized test chỉ để giảm số dòng. Tên test và report phải cho biết bộ dữ liệu nào thất bại. Dùng display name có tham số, và đảm bảo mỗi case có fixture độc lập.

## 16. Tránh test overfit theo một lần tái hiện

Một regression test có thể quá hẹp nếu chỉ mã hóa đúng một input tình cờ xuất hiện trong log. Nó cũng có thể quá rộng nếu thêm nhiều assertion không liên quan.

Để tránh overfit:

- Xác định invariant hoặc contract bị vi phạm.
- Giữ điều kiện cần thiết để kích hoạt lỗi.
- Kiểm tra kết quả có ý nghĩa đối với consumer.
- Thêm boundary case khi chúng liên quan cùng nguyên nhân hoặc risk.
- Không assert toàn bộ object nếu chỉ một số field thuộc contract.
- Không phụ thuộc vào thứ tự hoặc timestamp không được bảo đảm.
- Review xem test có fail nếu defect tái xuất hiện dưới biến thể tương đương không.

Nếu defect do một giá trị boundary cụ thể, test nên giữ boundary đó. Có thể thêm một case lân cận để xác minh quy tắc tổng quát, nhưng không cần tạo ma trận mọi giá trị nếu không có rủi ro tương ứng.

## 17. Không dùng mock để bỏ qua chính nguyên nhân gây lỗi

Mock giúp cô lập unit và component test, nhưng có thể che mất defect nếu hành vi lỗi nằm trong dependency bị mock.

Ví dụ, nếu lỗi do unique constraint hoặc transaction isolation của database, mock repository không thể chứng minh database thực thi constraint đúng. Nếu lỗi do broker redelivery, mock callback đơn giản không kiểm tra semantics giao nhận thật.

Hãy chọn dependency thật ở test layer cần xác minh. Dùng containerized database/broker, ephemeral environment hoặc integration test sandbox khi phù hợp. Mock vẫn hữu ích cho các lỗi nằm trong logic của service, miễn là mock không loại bỏ điều kiện gây defect.

## 18. Chứng minh test có khả năng phát hiện lỗi

Ngoài việc test pass sau fix, review test xem nó có thực sự bắt được defect hay không.

Một số cách xác minh:

- Chạy test trên revision lỗi và xác nhận red đúng assertion.
- Tạm bỏ phần fix trong local/branch thử nghiệm để xem test có fail lại không.
- Thực hiện mutation có kiểm soát trên điều kiện liên quan.
- Thay đổi input để tạo lại invariant bị vi phạm.
- Xác nhận test không pass chỉ vì mock trả sẵn kết quả mong muốn.

Không cần đưa code lỗi vào nhánh chính hoặc lưu một regression test cố tình fail trong CI. Bằng chứng red có thể được lưu trong run record của revision lỗi hoặc môi trường thử nghiệm riêng. Nếu dùng mutation, chỉ áp dụng thay đổi thử nghiệm trong workspace cô lập và không commit mutation đó.

## 19. Xác định phạm vi regression sau khi thêm test

Test mới bảo vệ defect cụ thể, nhưng fix có thể ảnh hưởng tới những luồng lân cận. Chọn regression scope dựa trên root cause và dependency graph.

Có thể chạy theo thứ tự:

1. Test mới tái hiện defect.
2. Test cùng class hoặc cùng module.
3. Test contract của API hoặc component bị thay đổi.
4. Integration test cho dependency/transaction liên quan.
5. Regression suite của luồng nghiệp vụ có liên quan.
6. Full suite hoặc bộ test release theo policy.

Nếu thay đổi nằm trong logic tính tiền, có thể cần test discount, tax, rounding và refund. Nếu thay đổi nằm trong retry middleware, cần test timeout, idempotency, cancellation và các client dùng middleware đó.

Không chỉ chạy test mới rồi kết luận fix an toàn. Cũng không nhất thiết chạy full suite sau mọi thay đổi nhỏ nếu pipeline đã có selection rule đáng tin cậy; cần ghi rõ phạm vi đã chạy và phần chưa chạy.

## 20. Đặt tên và gắn metadata cho test

Tên test nên mô tả điều kiện và kết quả, không chỉ nhắc ticket.

Tên tốt:

- retryWithSameKeyReturnsOriginalOrder
- rejectsUpdateWhenVersionIsStale
- preservesCommittedRecordsAfterWorkerRestart
- deniesCrossTenantReadForRegularUser

Tên kém hữu ích:

- bug4821
- testFix
- regressionTest2
- shouldWork

Có thể gắn metadata hoặc tag theo convention của dự án:

~~~java
@Tag("regression")
@Tag("order")
@Tag("defect-4821")
@Test
void retryWithSameKeyReturnsOriginalOrder() {
    // arrange, act, assert
}
~~~

Không để tag ticket trở thành cách duy nhất để chọn test. Tag theo capability, suite và loại kiểm thử giúp selection vẫn có ý nghĩa sau khi ticket đóng hoặc ID defect thay đổi.

## 21. Liên kết test với defect và requirement

Traceability giúp người xem hiểu test được thêm vì lý do gì và test bảo vệ requirement nào.

Một test record nên liên kết:

- Defect ID.
- Requirement, acceptance criterion hoặc contract.
- Test case ID và suite.
- Commit/PR đã sửa lỗi.
- Run ID chứng minh red và green.
- Artifact của attempt tái hiện và attempt sau fix.
- Owner của test và component.
- Ngày tạo hoặc thay đổi.

Có thể đặt defect ID trong annotation, test metadata hoặc comment ngắn theo convention. Tránh nhồi toàn bộ lịch sử ticket vào tên test. Nguồn sự thật vẫn là defect tracker và test management system; test code chỉ giữ liên kết ổn định.

## 22. Tích hợp vào CI/CD

Regression test cần chạy ở thời điểm phù hợp với chi phí và mức độ rủi ro:

- Unit test chạy trên mọi pull request hoặc commit theo policy.
- Component/integration test chạy ở pipeline tương ứng với service.
- Contract test chạy khi provider hoặc consumer thay đổi.
- E2E và reliability test chạy theo risk, schedule hoặc release gate.
- Test chậm có thể chạy song song hoặc trên pipeline riêng, nhưng kết quả và trạng thái chưa chạy phải được công bố.

Nếu test mới có tag regression, xác định pipeline nào thực thi tag đó. Một test được thêm nhưng không nằm trong bất kỳ selection rule nào sẽ không bảo vệ được defect.

Khi pipeline chọn test theo impact analysis, lưu selection manifest và revision của rule. Nếu test không chạy do selection, báo cáo cần ghi not selected cùng lý do thay vì coi toàn suite đã pass.

## 23. Theo dõi test mới có ổn định không

Sau khi thêm, theo dõi test qua nhiều run để xác nhận nó không tạo flaky noise.

Metrics có thể gồm:

- First-attempt pass rate.
- Retry rate và passed-after-retry rate.
- Failure category distribution.
- Duration và timeout frequency.
- Tỷ lệ test bị blocked hoặc interrupted.
- Tỷ lệ artifact đầy đủ.
- Số lần test được chọn chạy trong CI.
- Defect tái xuất hiện sau khi test được thêm.

Nếu test fail ngẫu nhiên, điều tra seed, shared state, test data, time dependency, resource contention và async wait. Không tăng retry limit hoặc timeout vô hạn để làm pipeline xanh. Nếu cần quarantine tạm thời, ghi owner, lý do, thời hạn và cách vẫn bảo đảm rủi ro được kiểm soát.

## 24. Bảo trì khi requirement hoặc implementation thay đổi

Regression test có thể trở nên lỗi thời khi contract thay đổi. Khi đó, không xóa test chỉ vì nó fail sau một thay đổi mới.

Quy trình review:

1. Xác định requirement/contract cũ có còn hiệu lực không.
2. Xác định thay đổi mới đã được phê duyệt chưa.
3. Kiểm tra test đang bảo vệ invariant nào.
4. Cập nhật expected result nếu contract thực sự thay đổi.
5. Giữ liên kết defect và lịch sử lý do thay đổi.
6. Chạy lại test trên revision mới.
7. Xóa test chỉ khi hành vi không còn áp dụng và có test/kiểm soát thay thế.

Nếu test được sửa để pass mà không có thay đổi requirement được phê duyệt, có nguy cơ test đang che defect tái xuất hiện.

## 25. Quản lý test trùng lặp và phạm vi quá rộng

Hai test cùng kiểm tra một invariant ở cùng layer với dữ liệu gần như giống nhau có thể tạo chi phí bảo trì không cần thiết. Tuy nhiên, test ở hai layer khác nhau có thể cung cấp bằng chứng độc lập.

Khi review test mới:

- Tìm test hiện có theo behavior, requirement và failure signature.
- Xác định test hiện tại có tái hiện được defect không.
- Nếu có, bổ sung scenario vào test hiện tại khi vẫn rõ nghĩa.
- Nếu không, thêm test mới với tên và mục tiêu riêng.
- Không xóa test cũ nếu nó bảo vệ một invariant khác.
- Đánh giá thời gian chạy và chi phí fixture.

Mục tiêu là bảo vệ hành vi quan trọng với tập test dễ hiểu, có ownership và có tín hiệu failure rõ ràng.

## 26. Khi không thể tái hiện defect trong môi trường test

Một số lỗi phụ thuộc vào production scale, dữ liệu hiếm, race window hoặc hệ thống ngoài. Không nên viết test giả vờ tái hiện chính xác khi môi trường không có điều kiện tương đương.

Có thể chọn các cách:

- Tạo fixture tổng hợp giữ cùng invariant và trạng thái liên quan.
- Dùng recorded request/event đã redact để replay.
- Tạo deterministic fault point trong test profile.
- Dùng contract test để bảo vệ hành vi quan sát được.
- Thêm telemetry/assertion hoặc health check để phát hiện tái diễn.
- Chạy test trên sandbox gần production hơn.
- Ghi rõ giới hạn và risk còn lại nếu chưa có test tự động đủ tin cậy.

Nếu chưa chứng minh test có thể bắt lỗi, đánh dấu là partial coverage hoặc follow-up. Không gọi nó là regression test đã xác minh đầy đủ.

## 27. Bảo mật và dữ liệu trong regression fixture

Bằng chứng defect đôi khi chứa token, cookie, dữ liệu cá nhân, payload hoặc thông tin khách hàng. Khi chuyển thành fixture:

- Tạo dữ liệu tổng hợp thay cho dữ liệu thật.
- Giữ cấu trúc và điều kiện cần cho defect, bỏ định danh cá nhân.
- Không commit secret hoặc credential.
- Dùng secret manager cho integration environment.
- Redact artifact trước khi lưu hoặc chia sẻ.
- Giới hạn quyền truy cập fixture đặc biệt.
- Ghi nguồn và quy trình làm sạch dữ liệu nếu dùng recorded traffic.

Không đưa raw production dump vào repository chỉ để tái hiện một lỗi. Fixture phải có thể chia sẻ và chạy trong môi trường test theo chính sách dữ liệu.

## 28. Những sai lầm thường gặp

**Chỉ sửa code mà không thêm regression test:** lỗi có thể quay lại. Chuyển defect thành test có thể chạy lặp lại.

**Viết test sau khi fix nhưng không xác nhận red:** không biết test có bắt được hành vi cũ không. Chạy trên revision lỗi hoặc môi trường tái hiện.

**Chọn sai test layer:** mock loại bỏ dependency gây lỗi. Đặt test ở layer giữ đủ điều kiện defect.

**Assert chi tiết implementation:** refactor vô hại làm test fail. Kiểm tra contract và invariant.

**Fixture dùng chung:** test phụ thuộc thứ tự hoặc chạy song song gây flaky. Cô lập namespace và dữ liệu.

**Dùng sleep cố định:** timing thay đổi làm test không ổn định. Poll điều kiện với deadline.

**Chỉ kiểm tra response:** bỏ sót duplicate side effect hoặc dữ liệu sai. Kiểm tra invariant cần thiết ở đúng layer.

**Test quá rộng:** failure khó chẩn đoán và suite chậm. Tách scenario theo behavior.

**Test quá hẹp:** chỉ bắt một input tình cờ. Xác định invariant và thêm boundary case liên quan.

**Thêm tag nhưng CI không chạy tag:** regression test không bảo vệ build. Kiểm tra selection rule và pipeline.

**Quarantine không thời hạn:** test flaky bị bỏ quên. Ghi owner, deadline và biện pháp kiểm soát.

**Sửa expected để làm test xanh:** có thể che defect. Chỉ thay expected khi contract được cập nhật và phê duyệt.

## 29. Checklist bổ sung regression test cho defect

**Trước khi viết**

- [ ] Có defect ID và bằng chứng tái hiện.
- [ ] Ghi rõ revision, environment, preconditions và test data.
- [ ] Phân biệt observed behavior với giả thuyết root cause.
- [ ] Xác định invariant hoặc contract bị vi phạm.
- [ ] Chọn test layer và suite sở hữu behavior.

**Khi thiết kế test**

- [ ] Dùng tên mô tả điều kiện và kết quả.
- [ ] Fixture tối thiểu nhưng giữ điều kiện gây lỗi.
- [ ] Assertion kiểm tra behavior và side effect cần thiết.
- [ ] Test độc lập, deterministic và cleanup an toàn.
- [ ] Có timeout cho async/concurrency.
- [ ] Không phụ thuộc secret hoặc dữ liệu production.
- [ ] Xem xét boundary case cùng invariant.

**Khi xác minh**

- [ ] Test fail trên revision lỗi vì đúng assertion.
- [ ] Lưu artifact của lần red.
- [ ] Test pass sau fix.
- [ ] Chạy test liên quan và regression scope đã chọn.
- [ ] Chạy lặp để kiểm tra ổn định khi cần.
- [ ] Xác minh CI thực sự chọn chạy test mới.

**Sau khi thêm**

- [ ] Liên kết defect, requirement và test ID.
- [ ] Ghi owner và suite.
- [ ] Theo dõi retry, flaky rate và duration.
- [ ] Review khi contract thay đổi.
- [ ] Cập nhật tài liệu và selection rule nếu cần.

## 30. Nguyên tắc vận hành

Bổ sung test tái hiện lỗi vào bộ kiểm thử phù hợp cần tuân thủ các nguyên tắc sau:

1. **Bắt đầu từ bằng chứng:** dùng điều kiện và kết quả đã quan sát trong defect.
2. **Xác định invariant:** mô tả hành vi cần bảo vệ theo requirement hoặc contract.
3. **Chứng minh red-green:** test bắt được lỗi trên revision cũ và pass sau fix.
4. **Chọn đúng layer:** giữ đủ dependency và điều kiện tạo ra defect.
5. **Kiểm tra hành vi:** ưu tiên contract và side effect có ý nghĩa hơn chi tiết implementation.
6. **Dữ liệu độc lập:** fixture có namespace, seed và cleanup xác định.
7. **Kết quả ổn định:** tránh sleep cố định, shared mutable state và dependency không kiểm soát.
8. **CI thực thi test:** tag, suite và selection rule phải đưa test vào pipeline phù hợp.
9. **Truy vết được:** liên kết defect, requirement, revision, run và artifact.
10. **Bảo trì có lý do:** chỉ thay expected hoặc xóa test khi contract thay đổi được xác nhận.

Một regression test có giá trị khi nó tái hiện được điều kiện từng làm hệ thống sai, phát hiện lại lỗi nếu hành vi đó quay trở lại và tiếp tục chạy ổn định trong bộ kiểm thử sở hữu chức năng. Khi bằng chứng red-green, fixture và liên kết defect được giữ đầy đủ, mỗi lần sửa lỗi đều bổ sung thêm một lớp bảo vệ có thể kiểm chứng cho các thay đổi sau này.
