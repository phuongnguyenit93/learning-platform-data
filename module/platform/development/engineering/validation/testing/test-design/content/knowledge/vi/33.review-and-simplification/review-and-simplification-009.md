# Đánh giá thiết kế bằng lỗi thực tế hoặc mutant phù hợp

Trong **VALIDATION_TESTING_TEST_DESIGN**, việc một test chạy xanh chưa đủ để chứng minh test có khả năng phát hiện lỗi. Test có thể đi qua đúng dòng code nhưng assertion quá yếu, dữ liệu không kích hoạt điều kiện quan trọng hoặc oracle lặp lại cùng sai lầm với implementation. Muốn đánh giá sức phát hiện, hãy đặt test trước một thay đổi có chủ đích làm hành vi sai và xem test có phát hiện được hay không.

Hai nguồn bằng chứng hữu ích là **lỗi thực tế** và **mutant phù hợp**:

- Lỗi thực tế là defect đã từng xảy ra trong sản phẩm, được tái hiện bằng input và trạng thái cụ thể.
- Mutant là một biến thể nhỏ, có chủ đích của logic, đại diện cho một cách implementation có thể sai.

Lỗi thực tế cho biết test có bảo vệ được một failure mode đã xuất hiện hay không. Mutant giúp khảo sát thêm những sai lệch có khả năng xảy ra ngay cả khi chưa từng có incident tương ứng. Cả hai đều cần gắn với yêu cầu, rủi ro và expected result rõ ràng.

Bài học này hướng dẫn đánh giá test design bằng regression từ defect, mutation testing, cách chọn mutant sát nghiệp vụ, diễn giải kết quả killed/survived, nhận diện mutant tương đương hoặc không thể kích hoạt, và biến kết quả đánh giá thành cải tiến test có mục tiêu.

## 1. Vì sao cần đánh giá sức phát hiện của test?

Một test có thể pass vì:
- Input không đi tới nhánh đang có lỗi.
- Precondition khác với điều kiện phát sinh lỗi.
- Assertion chỉ kiểm tra giá trị quá chung như non-empty hoặc greater than zero.
- Expected result được tính bằng cùng logic với production.
- Test chỉ kiểm tra response nhưng bỏ qua dữ liệu đã commit hoặc side effect.
- Mock thay thế chính boundary đang cần xác minh.
- Test không quan sát được kết quả cuối của workflow.

Đánh giá bằng lỗi thực tế hoặc mutant giúp trả lời câu hỏi: **nếu hành vi này bị thay đổi theo cách cụ thể, test có thất bại vì đúng lý do không?**

Đây là cách kiểm tra chất lượng thiết kế test, không phải chỉ đo số dòng code đã chạy.

## 2. Hai nguồn bằng chứng bổ sung cho nhau

| Nguồn | Bằng chứng cung cấp | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Lỗi thực tế | Test tái hiện defect đã xảy ra | Gần với hành vi và điều kiện vận hành thật | Chỉ phản ánh các lỗi đã được phát hiện và ghi nhận |
| Mutant | Test phát hiện một sai lệch được tạo có chủ đích | Có thể khảo sát nhiều dạng lỗi có hệ thống | Chất lượng phụ thuộc việc chọn mutant có ý nghĩa |

Không nên xem một nguồn là thay thế hoàn toàn nguồn kia. Regression test cho incident quan trọng bảo vệ điều đã học được từ sự cố. Mutant mở rộng việc đánh giá sang những sai lệch tương tự hoặc những điều kiện chưa từng xảy ra.

## 3. Bắt đầu từ yêu cầu và rủi ro

Trước khi tạo mutant, xác định hành vi cần bảo vệ:
- Requirement hoặc business rule ID.
- Điều kiện đầu vào và trạng thái ban đầu.
- Hành động được thực hiện.
- Expected result.
- Invariant hoặc side effect cần giữ.
- Mức độ tác động nếu hành vi sai.

Ví dụ:

~~~text
Requirement: INV-RESERVE-04
Rule: Không thể giữ số lượng lớn hơn tồn kho khả dụng.
Given: Available quantity = 5.
When: Request reserve quantity = 6.
Then: Request bị từ chối; available quantity vẫn là 5;
      không tạo reservation.
~~~

Từ rule này có thể tạo mutant đổi phép so sánh, bỏ kiểm tra số lượng hoặc làm sai cập nhật tồn kho. Mỗi mutant cần liên hệ với một cách rule có thể bị vi phạm.

## 4. Lỗi thực tế là gì?

Lỗi thực tế là một sai lệch đã được quan sát trong hệ thống, có bằng chứng như:
- Incident hoặc defect ticket.
- Log/trace đã được làm sạch dữ liệu nhạy cảm.
- Request hoặc event gây lỗi.
- Trạng thái trước và sau lỗi.
- Phiên bản code bị ảnh hưởng.
- Điều kiện môi trường hoặc cấu hình.
- Cách sửa đã được xác minh.

Không dùng mô tả chung như “thanh toán đôi khi lỗi” làm test case. Cần tìm điều kiện cụ thể: cùng một event bị giao lại, response timeout sau khi provider đã capture, hay hai request đồng thời dùng chung idempotency key.

## 5. Chuyển defect thành regression test

Một regression test cho defect nên tái hiện trigger và xác minh hành vi đúng sau khi sửa.

Quy trình:

1. Xác định phiên bản hoặc trạng thái từng có lỗi.
2. Thu thập input, state và thứ tự thao tác cần thiết.
3. Rút gọn kịch bản nhưng giữ nguyên điều kiện làm lỗi xuất hiện.
4. Xác định expected result theo requirement hoặc contract.
5. Viết test và chứng minh test fail trên phiên bản có defect nếu có thể.
6. Xác minh test pass sau khi fix.
7. Giữ test trong suite phù hợp để ngăn lỗi quay lại.

Test nên thất bại vì hành vi sai, không phải vì setup lỗi, môi trường thiếu service hoặc fixture không còn hợp lệ.

## 6. Tạo kịch bản tái hiện tối thiểu

Incident thực tế thường có nhiều request, user, service và dữ liệu. Regression test nên giữ phần tối thiểu cần để tái hiện:
- Input gây lỗi.
- Trạng thái ban đầu.
- Quan hệ dữ liệu có liên quan.
- Thứ tự sự kiện hoặc thao tác.
- Timing/concurrency nếu đó là điều kiện cần.
- Dependency response hoặc fault cần thiết.

Không loại bỏ điều kiện cạnh tranh nếu defect chỉ xảy ra khi hai thao tác đồng thời. Không giữ hàng loạt dữ liệu không liên quan chỉ vì chúng có trong log incident.

Với event duplicate, kịch bản tối thiểu có thể là một order, một payment event và hai lần giao lại cùng event ID. Hai event ID khác nhau sẽ kiểm tra hai thao tác riêng, không tái hiện duplicate delivery của cùng event.

## 7. Chứng minh regression test thật sự bắt được lỗi

Khi có thể chạy trên phiên bản trước khi fix:
- Test phải fail trên code lỗi với assertion dự kiến.
- Test phải pass trên code đã sửa.
- Failure không được do môi trường hoặc fixture khác nhau.

Nếu không thể chạy phiên bản cũ, ghi lý do và xác minh bằng cách tạo điều kiện tương đương hoặc một mutant mô phỏng chính sai lệch. Không tuyên bố test đã chứng minh khả năng tái hiện nếu chỉ mới chạy pass trên code hiện tại.

Một regression test có thể được viết sau khi fix nhưng vẫn yếu nếu expected result không phân biệt được hành vi lỗi cũ và hành vi đúng mới.

## 8. Mutant và mutation testing

Mutant là một phiên bản của chương trình được thay đổi nhỏ, có chủ đích. Mutation testing chạy test suite trên các mutant để xem test có phát hiện thay đổi đó hay không.

Ví dụ code gốc:

~~~ts
if (requestedQuantity > availableQuantity) {
  throw new InsufficientStockError();
}
~~~

Mutant:

~~~ts
if (requestedQuantity >= availableQuantity) {
  throw new InsufficientStockError();
}
~~~

Mutant đã thay đổi hành vi ở trường hợp request bằng đúng lượng tồn kho. Nếu rule cho phép giữ hết lượng còn lại, test với requestedQuantity bằng availableQuantity phải phát hiện mutant.

Mutant chỉ có ý nghĩa nếu nó đại diện cho một lỗi có thể xảy ra và có thể quan sát qua hợp đồng cần kiểm tra.

## 9. Phân biệt mutant với lỗi cú pháp hoặc build

Một mutation có ích phải tạo ra chương trình có thể được kiểm tra theo cách có ý nghĩa. Nếu thay đổi làm code không biên dịch, lỗi build không chứng minh assertion đã phát hiện sai lệch nghiệp vụ.

Phân loại:
- **Valid mutant:** code vẫn biên dịch/chạy được và có semantics thay đổi.
- **Invalid mutant:** code không biên dịch hoặc không thể chạy vì mutation làm hỏng cú pháp/kiểu.
- **Equivalent mutant:** code thay đổi về hình thức nhưng không thay đổi hành vi quan sát được trong miền xét.
- **Unreachable mutant:** vị trí bị đổi không thể được kích hoạt trong điều kiện test hoặc cấu hình đang xét.

Invalid mutant cần được loại khỏi mẫu đánh giá mutation adequacy hoặc báo riêng theo quy ước công cụ. Không tính lỗi compile như một kill có giá trị cho test logic.

## 10. Các kết quả thường gặp của mutation run

| Kết quả | Ý nghĩa | Hành động review |
|---|---|---|
| Killed | Test thất bại do mutant làm thay đổi hành vi được quan sát | Xem assertion và failure để xác nhận test bắt đúng sai lệch |
| Survived | Suite vẫn pass trên mutant | Kiểm tra thiếu input, đường chạy, oracle hoặc assertion |
| No coverage | Test không thực thi vùng code đã mutate | Bổ sung đường chạy nếu vùng đó thuộc mục tiêu/rủi ro |
| Timed out | Mutant hoặc test không kết thúc trong giới hạn | Xác minh timeout do hành vi mutant hay do hạ tầng/test |
| Invalid | Mutant không tạo được chương trình hợp lệ | Loại hoặc sửa mutation operator |
| Equivalent | Không có khác biệt hành vi có thể quan sát trong miền xét | Ghi bằng chứng và loại khỏi mẫu tính score theo policy |

Tên trạng thái và cách công cụ báo cáo có thể khác nhau. Luôn đọc quy ước của công cụ trước khi tính score.

## 11. Killed mutant có nghĩa gì?

Một mutant được xem là killed khi test suite phát hiện thay đổi và thất bại. Tuy nhiên, cần xem failure:
- Assertion có kiểm tra đúng hành vi đã bị đổi không?
- Test có fail do một lỗi setup không liên quan?
- Mutant có làm service crash trước khi tới assertion?
- Test có thất bại vì timing hoặc môi trường không ổn định?

Một failure do đúng invariant bị vi phạm là bằng chứng tốt. Một failure do import error, fixture không khởi tạo hoặc timeout hạ tầng không chứng minh test có oracle tốt.

Vì vậy, không chỉ đếm trạng thái KILLED; hãy kiểm tra nguyên nhân của các kill quan trọng, đặc biệt trên luồng nghiệp vụ rủi ro cao.

## 12. Survived mutant là tín hiệu để điều tra

Survived mutant có thể chỉ ra:
- Không có test chạy tới dòng code.
- Test có chạy nhưng input không phân biệt code gốc với mutant.
- Assertion quá yếu.
- Oracle dùng cùng logic bị mutate.
- Kết quả thay đổi nhưng không được quan sát.
- Mutant không ảnh hưởng tới hành vi thuộc contract.

Không lập tức thêm assertion cho mọi mutant sống sót. Trước hết xác định mutant có thể tạo lỗi thực tế hay không và hành vi đó có thuộc phạm vi được bảo vệ không.

## 13. Mutant tương đương (equivalent mutant)

Mutant tương đương là thay đổi code nhưng không tạo khác biệt hành vi trong miền đầu vào hoặc môi trường được xét.

Ví dụ, nếu biến quantity đã được xác nhận luôn lớn hơn 0 trước một nhánh, thay đổi biểu thức ở nhánh chỉ phân biệt giá trị âm có thể không tạo khác biệt trên miền reachable.

Equivalent mutant khó xác định tự động. Cần căn cứ:
- Precondition và invariant.
- Miền input hợp lệ.
- Ngữ nghĩa ngôn ngữ/compiler.
- Các đường chạy có thể tới vị trí mutate.
- Output và side effect quan sát được.

Không gọi một mutant là equivalent chỉ vì khó viết test để kill nó. Nếu chưa đủ bằng chứng, đánh dấu cần điều tra thay vì tự loại.

## 14. Mutant không thể kích hoạt

Mutant có thể sống sót vì code path không được chạy:
- Feature flag tắt.
- Cấu hình test không bật adapter.
- Test chỉ đi qua cache.
- Input bị validation reject trước khi tới đoạn mutate.
- Dependency mock bỏ qua implementation đó.
- Code path chỉ chạy trên platform khác.

Đây là vấn đề coverage/đường đi, không nhất thiết là oracle yếu. Hãy kiểm tra coverage hoặc instrumentation để biết test có chạm tới vị trí mutate không.

Nếu code path thuộc cam kết sản phẩm, bổ sung test kích hoạt phù hợp. Nếu nó nằm ngoài phạm vi hoặc không reachable theo contract, ghi rationale.

## 15. Mutation operator phổ biến

Mutation operator là quy tắc tạo biến thể code. Một số nhóm thường dùng:

| Nhóm | Thay đổi | Lỗi có thể mô phỏng |
|---|---|---|
| Boundary | > thành >=, < thành <= | Sai lệch một đơn vị tại biên |
| Boolean | && thành ||, đảo điều kiện | Nhánh được cho phép/từ chối sai |
| Arithmetic | + thành -, * thành / | Tính tiền, số lượng hoặc tỷ lệ sai |
| Constant | Thay hằng số hoặc giới hạn | Sai timeout, limit, fee hoặc threshold |
| Return value | Thay kết quả bằng true/false/null/default | Trả kết quả sai hoặc bỏ dữ liệu |
| Conditional removal | Xóa một guard/validation | Chấp nhận input hoặc state không hợp lệ |
| Comparison | Đổi comparator hoặc operand | Sắp xếp, chọn max/min hoặc quyền truy cập sai |
| Exception | Bỏ throw hoặc đổi nhánh lỗi | Lỗi không được từ chối đúng cách |
| State update | Bỏ hoặc đổi assignment | State transition bị thiếu hoặc sai |

Chọn operator theo ngôn ngữ và domain. Không phải mọi operator đều phù hợp với mọi module.

## 16. Chọn mutant phù hợp với quy tắc nghiệp vụ

Mutant phù hợp nên thỏa:
- Có thể xuất hiện từ lỗi lập trình thông thường.
- Thay đổi một điều kiện hoặc phép tính có ý nghĩa.
- Nằm trong code liên quan tới requirement/risk.
- Có thể kích hoạt bằng input/trạng thái hợp lệ.
- Tạo khác biệt quan sát được theo contract.
- Có expected result đủ rõ để xác định đúng/sai.

Ví dụ:
- Inventory: requested > available thành requested >= available.
- Pricing: trừ discount trước khi cộng shipping khi thứ tự có ý nghĩa.
- Authorization: bỏ điều kiện tenant ownership.
- Payment: bỏ kiểm tra idempotency key đã xử lý.
- State machine: cho phép CANCELLED chuyển sang SHIPPED.
- Pagination: đổi > thành >= ở cursor boundary.
- Retry: đổi số lần thử tối đa hoặc bỏ giới hạn retry.

Một mutant chỉ đổi tên biến hoặc thay cấu trúc code nhưng không đổi hành vi không giúp đánh giá sức phát hiện.

## 17. Ví dụ mutant biên cho tồn kho

Rule: yêu cầu giữ hàng bằng đúng số lượng khả dụng được chấp nhận; yêu cầu lớn hơn bị từ chối.

Code gốc:

~~~ts
function canReserve(requested, available) {
  return requested <= available;
}
~~~

Mutant:

~~~ts
function canReserve(requested, available) {
  return requested < available;
}
~~~

Test data cần có ít nhất:

| Requested | Available | Expected |
|---:|---:|---|
| 4 | 5 | Cho phép |
| 5 | 5 | Cho phép |
| 6 | 5 | Từ chối |

Nếu chỉ test requested = 4 và available = 5, cả code gốc và mutant đều trả true. Test sẽ không phân biệt được hai implementation. Case bằng biên là test cần thiết để kill mutant.

## 18. Ví dụ mutant cho quyền truy cập tenant

Rule: user chỉ đọc resource thuộc tenant của mình.

Code gốc:

~~~ts
return invoice.tenantId === currentUser.tenantId;
~~~

Mutant:

~~~ts
return true;
~~~

Test phù hợp cần:
- Tenant A và Tenant B.
- User thuộc tenant A.
- Invoice thuộc tenant B.
- Request của user A đọc invoice B.
- Expected: bị từ chối và response không tiết lộ invoice data.

Nếu fixture chỉ có một tenant, test có thể pass cả trên code gốc lẫn mutant vì không có resource cross-tenant để kiểm tra.

## 19. Ví dụ mutant cho idempotency

Rule: cùng một payment operation được xử lý lặp lại không tạo thêm payment record hoặc event.

Code gốc minh họa:

~~~ts
if (inbox.hasProcessed(event.id)) {
  return;
}
await applyPayment(event);
await inbox.markProcessed(event.id);
~~~

Mutant bỏ guard duplicate:

~~~ts
await applyPayment(event);
await inbox.markProcessed(event.id);
~~~

Test phải gửi lại cùng event ID và payload. Expected:
- Order giữ trạng thái hợp lệ.
- Chỉ một payment record.
- Chỉ một OrderPaid event.
- Không tạo side effect thanh toán lần hai.

Nếu test gửi hai event ID khác nhau, đó là hai event riêng và không chứng minh duplicate detection.

## 20. Ví dụ mutant cho state transition

Rule: order đã DELIVERED không được chuyển ngược về CANCELLED.

Code gốc:

~~~ts
if (currentState === "DELIVERED") {
  throw new InvalidTransitionError();
}
~~~

Mutant bỏ điều kiện từ chối:

~~~ts
if (false) {
  throw new InvalidTransitionError();
}
~~~

Test cần:
- Tạo order ở DELIVERED.
- Gọi thao tác cancel.
- Assert domain error hoặc response contract.
- Đọc lại order và xác minh vẫn DELIVERED.
- Xác minh không phát event OrderCancelled hoặc refund nếu không được phép.

Chỉ assert exception mà không đọc lại state có thể bỏ sót side effect xảy ra trước khi exception được ném.

## 21. Mutant arithmetic cho pricing

Giả sử rule:

~~~text
total = subtotal + shipping - discount
~~~

Các mutant có thể gồm:
- Cộng discount thay vì trừ.
- Bỏ shipping.
- Nhân discount hai lần.
- Dùng integer division sai.
- Đổi thứ tự làm tròn.
- Thay mức phí bằng constant sai.

Chọn test data sao cho từng sai lệch tạo expected khác biệt. Nếu shipping = 0, mutant bỏ shipping có thể sống sót. Nếu discount = 0, mutant bỏ discount hoặc đổi dấu discount có thể không bị phát hiện.

Một bộ test giá tốt nên có các giá trị khác 0 và các case biên làm lộ từng thành phần, đồng thời có expected được tính độc lập từ rule đã xác nhận.

## 22. Mutant cho validation và error handling

Các thay đổi có thể mô phỏng:
- Bỏ kiểm tra trường bắt buộc.
- Nới giới hạn min/max.
- Chấp nhận enum không hỗ trợ.
- Map dependency timeout thành success.
- Bỏ error mapping và trả lỗi chung.
- Retry cả lỗi permanent.
- Nuốt exception rồi trả giá trị mặc định.

Test cần kiểm tra cả response/error code lẫn state và side effect. Ví dụ khi quantity không hợp lệ, không chỉ mong API trả 4xx; còn phải xác minh không tạo order hoặc reservation.

## 23. Mutant cho concurrency và transaction

Một số mutant có thể mô phỏng:
- Bỏ unique check.
- Bỏ optimistic version check.
- Đọc balance trước transaction rồi ghi không có điều kiện.
- Bỏ lock hoặc compare-and-set.
- Commit state trước khi ghi outbox.
- ACK message trước khi commit.

Những mutant này thường cần integration/concurrency test, không thể đánh giá đầy đủ bằng unit test chỉ dùng mock.

Test phải điều khiển interleaving bằng barrier/latch hoặc cơ chế tương đương. Một test chạy hai request tuần tự có thể không kích hoạt race condition.

## 24. Đánh giá oracle khi mutant sống sót

Nếu mutant đã được kích hoạt nhưng test vẫn pass, xem lại oracle:
- Expected value có độc lập không?
- Assertion có đủ cụ thể không?
- Có kiểm tra đúng field hoặc state không?
- Có bỏ qua side effect quan trọng không?
- Có dùng tolerance quá rộng không?
- Có so sánh đúng identity/key không?
- Có xác minh kết quả đã commit không?

Ví dụ mutant bỏ phí giao hàng vẫn sống sót khi assertion chỉ kiểm tra total > 0. Cải tiến không phải thêm một assertion bất kỳ, mà là kiểm tra total bằng expected cụ thể theo công thức nghiệp vụ.

## 25. Đánh giá dữ liệu khi mutant sống sót

Nếu mutant sống sót, so sánh input với điều kiện làm hai phiên bản khác nhau:
- Mutant đổi > thành >=: cần input bằng biên.
- Mutant bỏ kiểm tra discount: cần discount khác 0.
- Mutant bỏ tenant filter: cần resource thuộc tenant khác.
- Mutant bỏ idempotency: cần gửi cùng operation ID nhiều lần.
- Mutant đổi timezone: cần timestamp gần ranh giới ngày hoặc DST nếu có liên quan.

Dữ liệu phải làm output của code gốc và mutant khác nhau. Một test case không có sức phân biệt không thể giết mutant dù assertion được viết đúng cú pháp.

## 26. Đánh giá đường chạy và điểm quan sát

Khi mutant sống sót, kiểm tra theo thứ tự:

1. Test có chạy tới vùng code bị mutate không?
2. Input có kích hoạt điều kiện khác biệt không?
3. Thay đổi có lan tới output/state/side effect không?
4. Test có đọc đúng điểm quan sát không?
5. Oracle có so sánh đủ chính xác không?

Nếu test không chạm tới code, đây là coverage/path gap. Nếu code đã chạy nhưng input không làm kết quả khác, đây là test data gap. Nếu output đã khác nhưng assertion vẫn pass, đây là oracle/assertion gap.

Phân loại đúng giúp sửa đúng chỗ thay vì thêm test trùng lặp.

## 27. Mutation score và cách diễn giải

Một cách tính thường gặp:

~~~text
Mutation score =
  killed valid non-equivalent mutants
  ----------------------------------- x 100%
  all valid non-equivalent mutants
~~~

Tùy công cụ, mẫu số có thể được biểu diễn qua killed và survived sau khi loại equivalent/invalid; no coverage và timeout có thể có quy tắc riêng. Hãy dùng định nghĩa của công cụ và ghi rõ những loại mutant bị loại hoặc tính vào mẫu số.

Ví dụ: có 80 valid non-equivalent mutants; 60 bị kill và 20 survived. Mutation score là 75%.

Score này chỉ mô tả tập mutant đã chọn. Nó không có nghĩa 75% mọi lỗi có thể có đã được phát hiện hoặc sản phẩm an toàn 75%.

## 28. Vì sao không chạy theo score tuyệt đối?

Mutation score cao có thể gây hiểu nhầm nếu:
- Mutant được chọn quá dễ hoặc không sát nghiệp vụ.
- Mutant tương đương không được phân loại đúng.
- Nhiều mutant không ảnh hưởng contract.
- Test fail do compile/setup thay vì assertion.
- Chỉ chạy trên một phần code.
- Test suite có assertion quá chặt vào implementation.

Score thấp cũng cần được diễn giải:
- Có thể vùng code quan trọng thiếu test.
- Có thể operator tạo mutant không phù hợp.
- Có thể nhiều mutant không thể kích hoạt trong test environment.
- Có thể cần thêm integration test thay vì unit test.

Đọc từng mutant sống sót quan trọng hơn việc chỉ nhìn một con số tổng.

## 29. Ưu tiên mutant theo rủi ro

Không cần mutate mọi dòng code với mức ưu tiên như nhau. Ưu tiên:
- Quy tắc tính tiền, số dư, tồn kho và hạn mức.
- Authorization và tenant isolation.
- State transition quan trọng.
- Idempotency, retry và xử lý duplicate.
- Transaction, outbox và message acknowledgment.
- Boundary của thời gian, giới hạn và pagination.
- Error handling ảnh hưởng tới side effect.

Có thể dùng các yếu tố:
- Tác động khi lỗi.
- Khả năng xảy ra lỗi.
- Mức độ phổ biến của luồng.
- Lịch sử incident.
- Độ khó phát hiện ngoài production.

Ghi lý do chọn mutant để reviewer hiểu vì sao một mutant được ưu tiên hơn mutant khác.

## 30. Mutation theo thay đổi code (change-focused)

Khi một pull request sửa logic rủi ro cao, ưu tiên mutant tại vùng vừa thay đổi:
- Điều kiện vừa thêm/sửa.
- Toán tử so sánh.
- Công thức.
- Mapping enum/error.
- State update.
- Retry/timeout condition.
- Authorization predicate.

Change-focused mutation giảm chi phí và tập trung vào nơi regression có khả năng xuất hiện. Vẫn cần test tổng thể phù hợp để phát hiện tác động lan sang thành phần khác.

## 31. Mutation testing theo tầng

| Tầng | Mục tiêu | Cách dùng mutant |
|---|---|---|
| Unit | Kiểm tra logic thuần | Boundary, boolean, arithmetic, return value |
| Component | Kiểm tra quy tắc trong service | Bỏ guard, đổi state transition, sai mapping |
| Integration | Kiểm tra tương tác thật | Bỏ transaction/outbox/unique constraint behavior |
| Contract | Kiểm tra schema/semantics | Bỏ field check, đổi error mapping hoặc protocol handling |
| E2E | Kiểm tra luồng người dùng trọng yếu | Chỉ chọn số ít mutant đại diện cho hành vi xuyên hệ thống |

Mutation ở tầng thấp thường nhanh và dễ chẩn đoán. Mutant liên quan persistence, broker hoặc concurrency cần tầng integration tương ứng.

## 32. Mutation test và line/branch coverage khác nhau

Line/branch coverage trả lời code nào đã chạy. Mutation testing hỏi test có phát hiện khi semantics của code bị thay đổi không.

Một nhánh có thể được chạy nhưng test không phân biệt kết quả:

~~~ts
if (quantity <= available) {
  reserve(quantity);
}
~~~

Test với quantity = 2, available = 5 chạy nhánh cho phép. Nhưng nếu mutant đổi <= thành <, test vẫn pass. Branch coverage có thể đạt mà boundary mutant vẫn sống sót.

Do đó, coverage và mutation testing bổ sung nhau. Không dùng mutation score thay thế requirement coverage, boundary analysis hoặc state-transition coverage.

## 33. Mutant thủ công khi công cụ không hỗ trợ

Không phải mọi defect domain đều được tạo bởi mutation operator tự động. Có thể tạo mutant thủ công trong một bản thay đổi tạm thời hoặc branch/worktree riêng:
- Bỏ tenant predicate.
- Đổi trạng thái đích.
- Bỏ outbox insert.
- Đổi retry condition.
- Bỏ idempotency guard.

Quy trình cần:
- Ghi mô tả mutation và lý do.
- Giữ thay đổi trong phạm vi cô lập.
- Chạy test liên quan.
- Ghi assertion/failure phát hiện mutation.
- Hoàn tác mutant sau đánh giá.

Không để mutant thủ công lọt vào nhánh sản phẩm hoặc commit phát hành. Kết quả nên lưu như evidence của review.

## 34. Phân biệt test kill mutant với test bắt đúng defect

Một mutant có thể làm chương trình crash và test fail, nhưng failure đó chưa chắc tương ứng với invariant cần bảo vệ.

Ví dụ:
- Mutant bỏ null guard làm setup throw trước khi hành động.
- Test fail ở fixture initialization.
- Công cụ ghi mutant là killed.

Đây không phải bằng chứng tốt rằng test kiểm tra đúng behavior. Cần xem stack trace và failure location. Nếu test fail trước khi tới assertion mục tiêu, phân loại kill đó là không có giá trị hoặc cần điều tra theo quy ước review.

## 35. Khi mutant timeout

Timeout có thể do:
- Mutant tạo vòng lặp vô hạn hoặc deadlock.
- Test suite quá chậm.
- Runner quá tải.
- Dependency ngoài không phản hồi.
- Timeout cấu hình quá thấp.

Không tự động coi mọi timeout là kill. Kiểm tra:
- Timeout xảy ra chỉ với mutant hay cả baseline?
- Có trace hoặc thread dump cho thấy mutant gây nontermination không?
- Test có deadline hợp lý không?
- Runner có lỗi tài nguyên không?

Nếu mutant tạo hành vi không kết thúc thuộc rủi ro cần kiểm tra, timeout có thể là bằng chứng phát hiện sau khi xác minh nguyên nhân. Nếu hạ tầng gây timeout, kết quả là inconclusive.

## 36. Quản lý mutant equivalent và không xác định

Equivalent mutant cần rationale:
- Điều kiện tiền đề làm thay đổi không thể xảy ra.
- Hai biểu thức tương đương theo semantics.
- Output khác nhau nhưng không thuộc contract quan sát.
- Code path không reachable theo cấu hình được hỗ trợ.

Nếu chưa chứng minh được equivalence, giữ mutant trong danh sách điều tra. Không loại mutant sống sót chỉ để tăng mutation score.

Có thể duy trì danh mục:

| Mutant ID | Vị trí | Loại | Trạng thái | Lý do |
|---|---|---|---|---|
| M-INV-01 | inventory guard | Boundary | Killed | Test exact available quantity |
| M-PAY-02 | inbox guard | Conditional removal | Survived | Cần test cùng event ID |
| M-AUTH-03 | tenant predicate | Conditional removal | Killed | Test cross-tenant access |
| M-UTIL-04 | helper expression | Equivalent candidate | Review | Cần chứng minh miền input |

ID và nội dung chỉ là ví dụ. Danh mục thật cần liên kết commit, file, test và evidence.

## 37. Biến mutant sống sót thành cải tiến test

Không chỉ ghi “survived” rồi dừng. Chuyển kết quả thành hành động:

1. Xác định mutant đại diện cho sai lệch nào.
2. Kiểm tra test hiện tại có chạy tới vị trí mutate không.
3. Tìm input làm code gốc và mutant khác nhau.
4. Xác định oracle cần quan sát.
5. Bổ sung hoặc chỉnh test ở tầng phù hợp.
6. Chạy lại test trên code gốc và mutant.
7. Ghi kết quả và liên kết tới requirement/risk.

Nếu mutant không thuộc contract hoặc tương đương, ghi lý do loại. Nếu mutant biểu diễn một lỗi có tác động cao nhưng không có test phù hợp, tạo test mới hoặc đưa khoảng trống vào kế hoạch.

## 38. Không sửa test chỉ để làm score tăng

Một số thay đổi có thể tăng score nhưng làm suite kém tin cậy:
- Thêm assertion vào implementation detail.
- Assert mọi method call.
- Hardcode nhiều giá trị không thuộc contract.
- Tạo test chỉ để chạm dòng code mà không có expected behavior.
- Loại mutant sống sót mà không có bằng chứng equivalent.

Mỗi cải tiến test cần trả lời: requirement hoặc risk nào được bảo vệ tốt hơn sau thay đổi? Nếu không có câu trả lời, score tăng chưa chắc có ý nghĩa.

## 39. Đánh giá chất lượng failure khi mutant bị kill

Review một kill:
- Test ID và requirement liên quan.
- Mutant mô phỏng sai lệch gì.
- Test input/state nào kích hoạt.
- Expected result đến từ đâu.
- Assertion nào thất bại.
- Actual result trên mutant là gì.
- Failure có xảy ra ở đúng điểm quan sát không.

Failure message cần đủ cụ thể để thấy mutant đã vi phạm điều kiện nào. Nếu chỉ thấy một exception chung, hãy điều tra xem test có bắt đúng behavior hay không.

## 40. Sử dụng lịch sử defect để thiết kế mutant

Incident trước đây có thể gợi ý mutation operator phù hợp:

| Lỗi từng gặp | Mutant tương ứng | Test cần có |
|---|---|---|
| Sai một đơn vị tại ngưỡng tồn kho | <= thành < | Request bằng đúng available quantity |
| Gửi payment hai lần khi retry | Bỏ idempotency guard | Cùng operation key được gửi lại |
| Lộ dữ liệu tenant khác | Bỏ tenant predicate | User A đọc resource tenant B |
| Event không được phát sau commit | Bỏ outbox insert | Commit state và xác minh outbox |
| Hủy đơn sau giao hàng | Bỏ state guard | Cancel khi order DELIVERED |
| Phí giao hàng bị bỏ khỏi tổng | Bỏ shipping component | Cart có shipping khác 0 |

Lịch sử defect giúp chọn mutant thực tế hơn so với tạo biến thể code tùy ý.

## 41. Kiểm tra cả lỗi được sửa và tác động phụ

Regression test cần chứng minh defect đã được sửa. Nhưng thay đổi để sửa defect có thể làm hỏng hành vi liên quan.

Ví dụ, sửa điều kiện tồn kho để cho phép quantity bằng available không được làm:
- Cho phép quantity lớn hơn available.
- Cho phép quantity bằng 0.
- Làm available âm.
- Tạo reservation trùng khi request retry.

Thiết kế một nhóm test quanh rule:
- Case bình thường.
- Biên đúng bằng.
- Ngay trên biên.
- Biên dưới.
- Lặp request hoặc cạnh tranh nếu liên quan.

Không chỉ viết một test đúng với input của incident nếu thay đổi code có thể ảnh hưởng các lớp lân cận.

## 42. Mutation testing cho API và contract

Các mutant có thể:
- Bỏ required field validation.
- Đổi status code.
- Bỏ error code mapping.
- Đổi default hoặc enum handling.
- Bỏ tenant filter.
- Bỏ idempotency key check.
- Không trả field bắt buộc.

Test contract nên kiểm tra cả schema và semantics. Ví dụ response vẫn có field status nhưng đổi từ PENDING_PAYMENT sang PAID sai thời điểm thì schema test đơn thuần không phát hiện.

## 43. Mutation testing cho event và message consumer

Mutant phù hợp:
- Bỏ deduplication.
- ACK trước commit.
- Bỏ sequence/version guard.
- Bỏ kiểm tra schema version.
- Đổi retryable thành permanent hoặc ngược lại.
- Không ghi DLQ metadata.
- Phát event trước khi transaction commit.

Test cần quan sát:
- State sau khi xử lý.
- Inbox/outbox record.
- ACK/NACK hoặc redelivery.
- Số lần side effect.
- Trạng thái sau crash/restart nếu thuộc scope.

## 44. Mutation testing cho thời gian và bất đồng bộ

Mutant có thể:
- Đổi now >= expiresAt thành now > expiresAt.
- Dùng local time thay UTC.
- Bỏ deadline.
- Đổi retry delay hoặc retry count.
- Xử lý event đến muộn như event mới nhất.
- Bỏ watermark hoặc allowed-lateness guard.

Test nên dùng virtual clock và dữ liệu ở đúng biên thời gian. Test bằng system clock thật có thể flaky và không chứng minh chính xác điều kiện.

## 45. Chọn phạm vi chạy mutation phù hợp

Mutation run có chi phí cao hơn test thông thường. Có thể phân tầng:

- Pull request: mutant ở code thay đổi và logic rủi ro cao.
- Nightly: mutation trên package hoặc component quan trọng.
- Release review: chọn tập mutant đại diện cho payment, authorization, persistence, event và state machine.
- Incident follow-up: chạy tập mutant liên quan defect đã sửa.

Đặt giới hạn thời gian và song song phù hợp. Nếu mutation run bị cắt giữa chừng, báo rõ số mutant chưa chạy; không coi chúng là survived hoặc killed.

## 46. Chọn test suite nhỏ để chẩn đoán mutant

Khi mutant sống sót hoặc chạy chậm:
- Chạy test gần nhất với component trước.
- Sau đó chạy integration test cần thiết.
- Cuối cùng chạy regression suite rộng hơn.

Một test nhỏ giúp xác định oracle hoặc dữ liệu thiếu. Nhưng kết luận cuối cần xét cả test ở tầng cao hơn nếu behavior phụ thuộc persistence, broker hoặc network.

Không bỏ qua test suite tổng thể sau khi thêm regression test. Test mới có thể gây xung đột fixture hoặc tăng thời gian chạy.

## 47. Lập báo cáo mutation có ý nghĩa

Báo cáo nên có:
- Component/package và commit.
- Requirement/risk được đánh giá.
- Số valid mutants được tạo.
- Killed, survived, equivalent, invalid, no coverage và timeout.
- Quy tắc tính score.
- Các mutant sống sót quan trọng.
- Test ID đã kill mutant.
- Gap và hành động tiếp theo.

Ví dụ:

| Chỉ số | Kết quả |
|---|---:|
| Valid non-equivalent mutants | 40 |
| Killed | 32 |
| Survived | 8 |
| Equivalent/invalid đã loại | Báo riêng |
| Mutation score theo mẫu số trên | 80% |

Không chỉ báo score. Liệt kê các mutant sống sót thuộc logic critical để reviewer thấy rủi ro cụ thể.

## 48. Đánh giá mutant theo mức độ rủi ro

Một mutant ở helper format log có thể ít quan trọng hơn mutant bỏ tenant predicate. Có thể xếp:

- **Critical:** có thể gây mất tiền, lộ dữ liệu, hỏng dữ liệu hoặc phá invariant trọng yếu.
- **High:** ảnh hưởng luồng nghiệp vụ chính hoặc khả năng phục hồi.
- **Medium:** ảnh hưởng một chức năng có phạm vi giới hạn.
- **Low:** khác biệt kỹ thuật ít tác động hoặc không thuộc hành vi cam kết.

Ưu tiên sửa gap ở mutant Critical/High trước. Đừng dùng số lượng mutant làm đại diện cho mức độ nghiêm trọng.

## 49. Quy trình review bằng lỗi thực tế hoặc mutant

Một lượt đánh giá có thể thực hiện:

1. Chọn requirement, risk hoặc defect có tác động.
2. Mô tả điều kiện ban đầu và expected result.
3. Chọn lỗi thực tế cần tái hiện hoặc giả thuyết mutant.
4. Kiểm tra mutant có hợp lệ và có thể quan sát không.
5. Chạy test hiện tại trên baseline.
6. Chạy test trên defect/mutant trong môi trường cô lập.
7. Đọc failure và phân loại kết quả.
8. Nếu survived, xác định gap là path, data, oracle hay observation.
9. Bổ sung/chỉnh test và chạy lại.
10. Ghi evidence, score convention và phần còn chưa được kiểm tra.

## 50. Mẫu ghi nhận một mutant

~~~text
Mutant ID: INV-BOUNDARY-M01
Requirement: INV-RESERVE-04
Location: inventory/reservation guard
Mutation: requested <= available becomes requested < available
Risk: Rejects a reservation that exactly consumes available stock
Trigger data: requested=5, available=5
Expected: Reservation accepted; available becomes 0
Observed on mutant: Reservation rejected
Test: INV-RESERVE-BOUNDARY-002
Result: KILLED
Evidence: Assertion on reservation result and persisted available quantity
~~~

Mẫu này giúp người review hiểu mutant đại diện cho lỗi nào và test đã phát hiện bằng bằng chứng gì.

## 51. Mẫu ghi nhận một defect thực tế

~~~text
Defect ID: PAY-INC-014
Requirement: PAY-IDEMPOTENCY-02
Trigger: Provider commits capture, response is lost, client retries same operation
Initial state: Order=PENDING_PAYMENT
Expected: One capture and one payment record
Observed before fix: Two captures
Regression test: PAY-RETRY-UNKNOWN-003
Oracle: Provider capture ledger + persisted payment count
Result before fix: FAIL
Result after fix: PASS
~~~

Không ghi secret, token, dữ liệu cá nhân hoặc thông tin khách hàng thật trong fixture/report. Dùng dữ liệu đã làm sạch và ID giả lập.

## 52. Anti-pattern khi đánh giá bằng mutant

1. **Chạy mutant ngẫu nhiên không có mục tiêu.** Score không phản ánh risk.
2. **Tính compile error là kill.** Không chứng minh test phát hiện hành vi sai.
3. **Loại mọi mutant sống sót là equivalent.** Che giấu khoảng trống test.
4. **Chỉ nhìn mutation score.** Bỏ qua mutant critical còn sống.
5. **Chọn input không phân biệt code gốc và mutant.** Test không thể kill mutant.
6. **Không xác minh test đi tới code đã mutate.** Nhầm path gap với oracle gap.
7. **Chỉ assert exception.** Không kiểm tra state/side effect.
8. **Dùng expected từ cùng implementation.** Mutant có thể sống sót vì oracle lặp lỗi.
9. **Đếm timeout hạ tầng là kill.** Làm score sai.
10. **Sửa assertion theo implementation detail.** Test brittle và sai trọng tâm.
11. **Không giữ regression test cho incident.** Lỗi cũ có thể quay lại.
12. **Không ghi cách tính score.** Không thể so sánh các run.

## 53. Checklist đánh giá bằng lỗi thực tế

- [ ] Defect có ID hoặc nguồn evidence.
- [ ] Trigger và trạng thái ban đầu được tái hiện.
- [ ] Kịch bản tối thiểu vẫn giữ điều kiện làm lỗi xuất hiện.
- [ ] Expected result có nguồn căn cứ.
- [ ] Test fail trên phiên bản có defect nếu có thể xác minh.
- [ ] Test pass sau khi fix.
- [ ] Assertion phát hiện đúng invariant bị vi phạm.
- [ ] State và side effect được quan sát.
- [ ] Regression test được liên kết với requirement/risk.
- [ ] Dữ liệu incident đã được làm sạch.

## 54. Checklist đánh giá bằng mutant

- [ ] Mutant đại diện cho lỗi có thể xảy ra.
- [ ] Mutant liên kết với requirement/risk.
- [ ] Mutant hợp lệ về cú pháp và có semantics thay đổi.
- [ ] Input làm code gốc và mutant cho kết quả khác nhau.
- [ ] Test chạy tới vị trí bị mutate.
- [ ] Expected result độc lập với implementation.
- [ ] Killed mutant fail vì đúng hành vi bị đổi.
- [ ] Survived mutant được phân tích path/data/oracle/observation.
- [ ] Equivalent mutant có rationale.
- [ ] Invalid/no-coverage/timeout được phân loại riêng.
- [ ] Score dùng đúng convention và mẫu số rõ.
- [ ] Mutant Critical/High được ưu tiên xử lý.

## 55. Checklist chuyển kết quả thành cải tiến

- [ ] Gap được mô tả bằng hành vi cụ thể.
- [ ] Test mới có một mục tiêu rõ.
- [ ] Test data kích hoạt đúng sai lệch.
- [ ] Oracle có căn cứ độc lập.
- [ ] Assertion kiểm tra state/side effect cần thiết.
- [ ] Test chạy ổn định và độc lập.
- [ ] Regression suite liên quan vẫn pass.
- [ ] Evidence gồm test ID, mutant/defect ID và kết quả.
- [ ] Các giới hạn còn lại được ghi rõ.

## 56. Bài tập áp dụng

Một dịch vụ đặt hàng có các quy tắc:
- Có thể giữ toàn bộ tồn kho khả dụng nhưng không được giữ nhiều hơn.
- Một payment operation chỉ được capture một lần.
- User chỉ được xem order trong tenant của mình.
- Order đã giao không thể hủy.
- Tổng tiền bằng subtotal cộng shipping trừ discount.

Hãy đánh giá thiết kế test bằng các tình huống:

1. Mutant đổi requested <= available thành requested < available.
2. Mutant bỏ idempotency guard.
3. Mutant bỏ tenant ownership predicate.
4. Mutant bỏ state guard cho DELIVERED.
5. Mutant bỏ shipping khỏi total.
6. Một defect cũ tạo hai payment record khi response timeout sau capture.

Với mỗi tình huống, ghi:
- Requirement/risk liên quan.
- Điều kiện và dữ liệu kích hoạt.
- Expected result độc lập.
- Test ID và assertion cần phát hiện.
- Kết quả dự kiến: killed, survived hoặc regression fail/pass.
- Nếu survived, gap thuộc path, data, oracle hay observation.
- Mức độ rủi ro và hành động cải tiến.

**Tiêu chí tự đánh giá:** Mutant đại diện cho sai lệch thực tế; test có dữ liệu phân biệt code đúng và code sai; oracle độc lập; failure xảy ra vì invariant bị vi phạm; kết quả sống sót được phân tích thay vì loại bỏ tùy tiện; mutation score được diễn giải trong phạm vi của tập mutant.

Đánh giá test bằng lỗi thực tế và mutant giúp chuyển câu hỏi “test có chạy không?” thành “test có phát hiện được sai lệch quan trọng không?”. Khi mỗi lỗi hoặc mutant được chọn theo requirement và risk, dữ liệu có khả năng kích hoạt nó, còn oracle có căn cứ độc lập, kết quả đánh giá trở thành bằng chứng cụ thể để cải thiện test design thay vì chỉ là một tỷ lệ coverage.
