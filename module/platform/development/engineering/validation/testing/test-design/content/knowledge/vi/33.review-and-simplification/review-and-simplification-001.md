# Kiểm tra test có mục tiêu rõ, dữ liệu đủ và oracle đáng tin

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test chỉ có giá trị khi nó nhắm đúng hành vi cần bảo vệ, chuẩn bị đủ dữ liệu để kích hoạt hành vi đó và có cách xác định kết quả đúng dựa trên căn cứ đáng tin. Một test có thể chạy xanh nhiều lần nhưng vẫn vô ích nếu không thể thất bại khi hành vi bị lỗi. Ngược lại, test có thể đỏ thường xuyên chỉ vì dữ liệu thiếu, môi trường không ổn định hoặc assertion phụ thuộc chi tiết không thuộc hợp đồng.

Rà soát test cần xem xét ba thành phần cùng lúc:

1. **Mục tiêu:** test đang chứng minh yêu cầu, quy tắc hay rủi ro nào?
2. **Dữ liệu:** trạng thái ban đầu và input có đủ, hợp lệ, đại diện và cô lập không?
3. **Oracle:** căn cứ nào cho biết kết quả quan sát được là đúng hay sai?

Bài học này hướng dẫn review chất lượng test case, kiểm tra khả năng truy vết, đánh giá fixture và test data, xác minh oracle, nhận diện false positive/false negative, đơn giản hóa test mà vẫn giữ sức phát hiện lỗi và tổ chức review theo bằng chứng.

## 1. Ba trụ cột của một test đáng tin

Một test tốt cần đồng thời có mục tiêu rõ, dữ liệu phù hợp và oracle đáng tin.

| Trụ cột | Câu hỏi review | Dấu hiệu đạt |
|---|---|---|
| Mục tiêu | Test đang bảo vệ điều gì? | Có requirement, business rule, invariant hoặc risk cụ thể |
| Dữ liệu | Input và trạng thái ban đầu có kích hoạt đúng điều kiện không? | Có precondition, dữ liệu cần thiết và biến thể phù hợp |
| Oracle | Làm sao biết kết quả đúng? | Expected result có nguồn căn cứ độc lập, assertion quan sát được |

Thiếu một trụ cột sẽ làm giảm giá trị của cả test:
- Có mục tiêu nhưng thiếu dữ liệu: test không đi tới nhánh cần kiểm tra.
- Có dữ liệu nhưng mục tiêu mơ hồ: test chỉ xác minh một trạng thái tình cờ.
- Có mục tiêu và dữ liệu nhưng oracle sai: test có thể xác nhận nhầm kết quả lỗi là đúng.

## 2. Viết mục tiêu test thành một câu có thể kiểm chứng

Mục tiêu nên nêu điều kiện, hành động và kết quả cần bảo vệ. Tên test có thể dùng cấu trúc:

~~~text
<điều kiện ban đầu> + <hành động> + <kết quả mong đợi>
~~~

Ví dụ:
- Khi đơn đã giao, yêu cầu hủy bị từ chối và trạng thái vẫn DELIVERED.
- Khi số lượng bằng 0, API trả lỗi INVALID_QUANTITY và không tạo order.
- Khi PaymentCaptured được giao lại, chỉ có một payment record.
- Khi user không thuộc tenant sở hữu invoice, response không chứa dữ liệu invoice.

Tên như should work, test order hoặc handles error không mô tả mục tiêu đủ rõ. Reviewer không thể biết test đang bảo vệ quy tắc nào nếu chỉ nhìn tên.

## 3. Mục tiêu phải liên kết với requirement hoặc rủi ro

Mỗi test nên có liên kết tới ít nhất một căn cứ:
- Requirement ID.
- Business rule.
- API/event contract.
- State invariant.
- Risk hoặc defect đã biết.
- Tiêu chí phi chức năng.

Liên kết này trả lời vì sao test tồn tại và giúp phát hiện khoảng trống khi requirement thay đổi.

Ví dụ:

| Test ID | Căn cứ | Hành vi được bảo vệ |
|---|---|---|
| ORD-CANCEL-004 | BR-ORDER-12 | Không hủy đơn đã giao |
| PAY-DUP-002 | EVT-PAYMENT-07 | Event thanh toán duplicate không tạo charge thứ hai |
| AUTH-TENANT-003 | SEC-DATA-04 | Không đọc dữ liệu của tenant khác |
| INV-BOUNDARY-005 | REQ-INVENTORY-09 | Không cho tồn kho âm |

Nếu một test không thể liên kết tới yêu cầu, invariant hoặc rủi ro, hãy hỏi liệu test đó có đang kiểm tra chi tiết implementation không cần thiết hay không. Có thể giữ test kỹ thuật hữu ích, nhưng cần ghi rõ mục tiêu kỹ thuật của nó.

## 4. Phân biệt mục tiêu test với bước thực hiện

Các bước test mô tả cách tạo tình huống; mục tiêu mô tả điều cần chứng minh.

Ví dụ các bước:
1. Tạo order.
2. Gọi payment API.
3. Gửi event vào broker.
4. Đọc lại database.

Các bước này chưa cho biết test kiểm tra điều gì. Mục tiêu có thể là “duplicate PaymentCaptured không làm tăng số payment record”. Khi mục tiêu rõ, reviewer có thể đánh giá từng bước có cần thiết hay không.

Một test có nhiều bước không nhất thiết có mục tiêu lớn. Nếu các bước kiểm tra nhiều quy tắc độc lập, cân nhắc tách test để mỗi failure chỉ ra một hành vi.

## 5. Xác định đúng phạm vi và cấp độ test

Mục tiêu cũng cần phù hợp với cấp độ:

| Cấp độ | Điều nên chứng minh | Điểm quan sát điển hình |
|---|---|---|
| Unit | Một quy tắc hoặc đơn vị logic | Giá trị trả về, state của object |
| Component/service | Hợp đồng giữa các thành phần trong một ranh giới | Response, repository, event recorder |
| Integration | Tương tác thật giữa các thành phần | Database, broker, HTTP dependency |
| Contract | Provider và consumer tuân theo schema/semantics | Request/response hoặc event contract |
| End-to-end | Luồng người dùng trọng yếu hoạt động xuyên hệ thống | UI, API, state cuối và side effect |

Không dùng E2E để kiểm tra hàng trăm biến thể đơn giản của một hàm tính toán nếu unit test có thể làm việc đó rõ và nhanh hơn. Ngược lại, unit test không chứng minh database engine thật thực hiện transaction đúng.

## 6. Kiểm tra precondition và trạng thái ban đầu

Một test case cần ghi rõ điều kiện trước khi hành động:
- Entity tồn tại hay chưa.
- Trạng thái hiện tại.
- Quan hệ dữ liệu liên quan.
- User/role/tenant.
- Cấu hình hoặc feature flag.
- Thời gian, timezone hoặc deadline.
- Dependency đang ở trạng thái nào.
- Lịch sử sự kiện đã áp dụng.

Ví dụ test “không hủy đơn đã giao” phải tạo một order có trạng thái DELIVERED thật sự. Nếu fixture tạo order ở PENDING_PAYMENT, test có thể vẫn nhận lỗi nhưng đang kiểm tra một quy tắc khác.

Rà soát dữ liệu ban đầu bằng cách hỏi: nếu bỏ một field hoặc thay đổi một quan hệ, test có còn kích hoạt cùng quy tắc không? Nếu không, dữ liệu đó là một phần của precondition và cần được thể hiện.

## 7. Dữ liệu đủ nghĩa là đủ để kích hoạt hành vi

Dữ liệu đủ không có nghĩa là tạo thật nhiều dữ liệu. Nó có nghĩa là có tất cả thông tin cần thiết để:
- Đi qua setup và validation không liên quan.
- Đạt tới nhánh hoặc trạng thái mục tiêu.
- Phân biệt expected result với các kết quả sai có thể xảy ra.
- Quan sát invariant và side effect.

Ví dụ kiểm tra giới hạn số lượng đặt hàng cần có product còn bán, user được phép mua, giá hợp lệ và số lượng tồn kho phù hợp. Nếu product đã ngừng bán, test sẽ thất bại ở bước khác trước khi kiểm tra giới hạn số lượng.

## 8. Dùng dữ liệu tối thiểu nhưng có ý nghĩa

Dữ liệu tối thiểu giúp test dễ hiểu và giảm nguyên nhân gây lỗi không liên quan.

Ví dụ, để kiểm tra một order có đúng một payment record:
- Một customer hợp lệ.
- Một order với total xác định.
- Một payment event.
- Một consumer và repository cần thiết.

Không cần tạo lịch sử hàng chục order, nhiều sản phẩm hoặc người dùng phụ nếu chúng không ảnh hưởng tới mục tiêu.

Tuy nhiên, tối thiểu không đồng nghĩa với dữ liệu giả tạo thiếu thực tế. Nếu quy tắc phụ thuộc tenant, currency, trạng thái reservation hoặc quan hệ nhiều dòng, phải giữ đủ những thuộc tính đó.

## 9. Dữ liệu đại diện cho lớp tương đương và biên

Khi review test data, xác định dữ liệu đại diện cho lớp nào:
- Hợp lệ thông thường.
- Không hợp lệ.
- Giá trị biên dưới/trên.
- Giá trị rỗng/null/thiếu.
- Giá trị có định dạng đặc biệt.
- Tổ hợp nhiều trường có quan hệ.

Ví dụ giới hạn quantity từ 1 đến 20:

| Giá trị | Ý nghĩa |
|---:|---|
| -1 | Dưới miền hợp lệ |
| 0 | Ngay dưới biên dưới |
| 1 | Biên dưới hợp lệ |
| 2 | Giá trị hợp lệ thông thường |
| 20 | Biên trên hợp lệ |
| 21 | Ngay trên biên trên |

Không chỉ chọn một giá trị bất kỳ trong miền. Một test với quantity = 5 không chứng minh biên 1 hoặc 20 được xử lý đúng.

## 10. Kiểm tra dữ liệu quan hệ và tính nhất quán

Nhiều quy tắc phụ thuộc quan hệ giữa các bản ghi:
- Order phải thuộc customer.
- Payment phải tham chiếu đúng order.
- Item phải thuộc product và warehouse.
- Invoice phải thuộc tenant.
- Child record phải tham chiếu parent tồn tại.

Test data cần phản ánh quan hệ đó. Một fixture có ID hợp lệ về cú pháp nhưng tham chiếu sai parent có thể kích hoạt lỗi foreign key hoặc authorization trước khi tới mục tiêu.

Với test bảo mật, tạo ít nhất hai tenant hoặc hai principal để chứng minh cách ly dữ liệu. Chỉ tạo một tenant rồi assert “không thấy dữ liệu khác” không chứng minh tenant isolation.

## 11. Kiểm tra dữ liệu có trạng thái và lịch sử

Với state transition, dữ liệu hiện tại có thể chưa đủ. Cần lịch sử hoặc trạng thái trước:
- Đơn đã được giao.
- Payment đã được capture.
- Event ID đã được xử lý.
- Reservation đã hết hạn.
- User đã bị khóa sau một số lần đăng nhập sai.

Test nên chỉ rõ trạng thái được tạo trực tiếp hay được hình thành qua các hành động trước đó. Nếu lịch sử là một phần của contract, tạo lịch sử qua API/service phù hợp. Nếu mục tiêu là test một nhánh đơn vị, có thể dựng state trực tiếp nhưng phải bảo đảm state đó hợp lệ theo model.

## 12. Fixture, builder và factory

Fixture là dữ liệu chuẩn bị cho test. Builder/factory giúp tạo dữ liệu nhất quán và giảm lặp.

Một builder tốt:
- Có default hợp lệ.
- Cho phép override field liên quan.
- Không tự tạo side effect bất ngờ.
- Tạo ID ổn định hoặc duy nhất theo test.
- Biểu đạt quan hệ rõ.
- Không che giấu trạng thái quan trọng.

Ví dụ:

~~~ts
const order = orderBuilder()
  .forCustomer(customerId)
  .withStatus("DELIVERED")
  .withTotalMinor(125000)
  .build();
~~~

Khi đọc test, reviewer phải nhìn thấy điều kiện quan trọng. Nếu trạng thái DELIVERED bị ẩn sâu trong default của factory, tên test và phần arrange có thể gây hiểu nhầm.

## 13. Không để default của fixture quyết định mục tiêu ngầm

Default tiện lợi có thể làm test phụ thuộc vào giá trị không nhìn thấy:
- Currency mặc định.
- Timezone mặc định.
- Tenant mặc định.
- Feature flag mặc định.
- Status mặc định.
- Permission mặc định.

Nếu một default ảnh hưởng đến hành vi được kiểm tra, khai báo rõ trong test hoặc dùng builder có tên mô tả. Không nên phải mở nhiều helper mới biết test đang chạy với cấu hình nào.

## 14. Cô lập dữ liệu giữa các test

Test cần độc lập để có thể chạy riêng, chạy song song hoặc chạy theo thứ tự bất kỳ.

Các kỹ thuật thường dùng:
- Database/schema riêng cho test run.
- Transaction rollback khi phù hợp.
- Fixture ID có namespace theo test.
- In-memory fake có vòng đời rõ.
- Cleanup theo owner/test ID.
- Reset queue/cache giữa các test.

Không dùng chung một record mutable cho nhiều test nếu chúng có thể ghi đè state của nhau. Không dựa vào thứ tự test để tạo dữ liệu cho test tiếp theo.

Một test chỉ chạy xanh khi chạy sau test khác là dấu hiệu phụ thuộc ẩn. Chạy test riêng và đổi thứ tự để phát hiện.

## 15. Cleanup và quản lý vòng đời dữ liệu

Cleanup cần xóa hoặc cô lập dữ liệu test mà không phá dữ liệu khác.

Review:
- Cleanup có chạy khi assertion fail không?
- Có xóa đúng record thuộc test hiện tại không?
- Có cleanup message queue, cache và object storage không?
- Có chờ tác vụ nền hoàn tất trước khi xóa fixture không?
- Có để lại dữ liệu làm test sau thất bại không?

Không dùng thao tác xóa toàn bảng hoặc toàn bucket dùng chung nếu không có môi trường cô lập. Cleanup nên dựa vào namespace hoặc ID cụ thể.

## 16. Dữ liệu hợp lệ và dữ liệu lỗi cần được phân biệt

Test input invalid cần đủ hợp lệ ở những khía cạnh khác để lỗi mục tiêu là nguyên nhân đầu tiên.

Ví dụ kiểm tra email sai định dạng:
- Customer tồn tại.
- Tenant hợp lệ.
- Request có đủ field khác.
- Chỉ email sai.

Nếu request đồng thời thiếu customer ID, sai currency và email sai, kết quả có thể là lỗi đầu tiên theo validation order. Test không còn cô lập được quy tắc email.

Có thể có test nhiều lỗi cùng lúc để kiểm tra error precedence hoặc tổng hợp validation errors, nhưng mục tiêu đó cần được nêu rõ.

## 17. Oracle là gì?

Test oracle là căn cứ hoặc cơ chế xác định output thực tế có đúng hay không. Oracle có thể đến từ:
- Requirement hoặc business rule.
- API/event contract.
- Bảng quyết định hoặc state model.
- Công thức được đặc tả độc lập.
- Dữ liệu chuẩn đã được xác minh.
- Implementation tham chiếu độc lập.
- Invariant hoặc quan hệ bất biến.
- Kết quả từ một hệ thống độc lập đã được tin cậy.

Oracle không nhất thiết là một giá trị hardcode. Với đầu vào sinh tự động, oracle có thể là property phải luôn đúng.

## 18. Oracle phải có căn cứ độc lập

Một rủi ro lớn là test tính expected bằng đúng logic đang được kiểm tra. Nếu cả production code và test helper cùng có một lỗi, test vẫn xanh.

Ví dụ không đáng tin:

~~~ts
const expected = productionPricing.calculateTotal(cart);
const actual = productionPricing.calculateTotal(cart);
assert.equal(actual, expected);
~~~

Hai phía dùng cùng implementation nên phép so sánh không có khả năng phát hiện lỗi tính tiền.

Oracle đáng tin hơn có thể tính expected từ ví dụ đã được nghiệp vụ xác nhận hoặc công thức độc lập:

~~~ts
const expectedMinor = 2 * 12500 + 3000 - 2000;
const actualMinor = productionPricing.calculateTotalMinor(cart);

assert.equal(
  actualMinor,
  expectedMinor,
  "Two item lines plus shipping minus discount should total 26000 minor units"
);
~~~

Ví dụ số liệu chỉ mang tính minh họa; expected thực tế phải theo quy tắc giá, thuế và làm tròn của sản phẩm.

## 19. Tránh oracle trùng lỗi với implementation

Các dấu hiệu oracle có nguy cơ trùng lỗi:
- Gọi lại cùng hàm production để tính expected.
- Copy nguyên đoạn thuật toán vào test helper.
- Dùng cùng mapping hoặc lookup table từ production.
- Sinh expected bằng cùng serializer/deserializer đang test.
- So sánh hai kết quả từ cùng dependency.

Nếu cần một implementation tham chiếu, hãy chọn nguồn độc lập, có kiểm chứng và khác cách triển khai. Với công thức phức tạp, dùng các ví dụ đã được tính và review độc lập hoặc kiểm tra invariant bổ sung.

## 20. Oracle từ ví dụ được phê duyệt

Example-based oracle dùng input và output đã được xác nhận.

Ví dụ bảng tính phí:

| Số lượng | Đơn giá | Phí giao | Giảm giá | Tổng kỳ vọng |
|---:|---:|---:|---:|---:|
| 2 | 12.500 | 3.000 | 2.000 | 26.000 |
| 1 | 50.000 | 0 | 0 | 50.000 |
| 3 | 10.000 | 5.000 | 5.000 | 30.000 |

Test nên truy vết các dòng này tới rule hoặc tài liệu nghiệp vụ đã được phê duyệt. Không tự coi ví dụ do người viết test nghĩ ra là nguồn chuẩn nếu business rule chưa rõ.

## 21. Oracle dựa trên invariant

Invariant là điều kiện phải luôn đúng bất kể input cụ thể nào trong miền hợp lệ.

Ví dụ:
- Số dư không được âm nếu tài khoản không hỗ trợ overdraft.
- Tổng phân bổ không vượt hạn mức.
- Một event ID chỉ được áp dụng một lần.
- Mỗi payment record phải tham chiếu đúng một order.
- Số lượng reservation không vượt tồn kho có thể giữ.
- Tổng các phần sau khi chia phải bằng tổng ban đầu theo quy tắc làm tròn.

Invariant có thể kiểm tra nhiều input và trạng thái hơn một expected value cụ thể. Nhưng cần ghi rõ phạm vi và ngoại lệ. Ví dụ số dư âm có thể hợp lệ với tài khoản có hạn mức thấu chi.

## 22. Oracle dựa trên metamorphic relation

Khi khó biết output chính xác cho mọi input, kiểm tra quan hệ giữa các lần chạy:
- Tăng số lượng thêm một đơn vị làm tổng tăng đúng đơn giá nếu không có chiết khấu theo bậc.
- Sắp xếp lại input không đổi kết quả nếu phép toán được định nghĩa không phụ thuộc thứ tự.
- Encode rồi decode dữ liệu hợp lệ phải khôi phục giá trị.
- Chia một batch thành hai batch phải giữ tổng kết quả nếu contract cho phép.
- Áp dụng cùng một thao tác idempotent hai lần cho kết quả nghiệp vụ như một lần.

Quan hệ metamorphic cũng phải có căn cứ. Nếu chiết khấu theo ngưỡng, tăng số lượng có thể làm đơn giá hiệu dụng thay đổi; không áp dụng quan hệ tuyến tính sai phạm vi.

## 23. Oracle từ differential testing

Differential testing so sánh nhiều implementation độc lập trên cùng input:
- Hai parser khác nhau.
- Hai engine database được hỗ trợ.
- Phiên bản mới và phiên bản tham chiếu.
- Implementation mới với reference implementation đã xác minh.

Khác biệt không tự động có nghĩa một bên sai. Cần xác định semantics chung và chuẩn hóa output trước khi so sánh. Ví dụ database có thể trả thứ tự hàng khác nhau nếu query không có ORDER BY; test phải so sánh tập kết quả thay vì thứ tự tình cờ.

## 24. Oracle cho trạng thái và side effect

Với workflow, output trả về có thể không đủ. Oracle cần kiểm tra:
- Trạng thái aggregate cuối.
- Bản ghi đã commit.
- Event/outbox đã tạo.
- Số lần side effect.
- Không có tác dụng phụ bị cấm.
- Quan hệ giữa các bản ghi.

Ví dụ payment capture:
- Expected: order PAID.
- Expected: đúng một payment record.
- Expected: một OrderPaid event.
- Expected: không có refund request.

Một response 200 không chứng minh cả bốn điều kiện. Chọn điểm quan sát phù hợp cho từng invariant.

## 25. Kiểm tra oracle có thể phát hiện lỗi hay không

Hãy đặt câu hỏi phản thực:

**Nếu implementation có lỗi cụ thể, assertion này có fail không?**

Ví dụ test tính tổng tiền:
- Nếu production bỏ phí giao hàng, oracle phải phát hiện.
- Nếu production áp dụng giảm giá hai lần, oracle phải phát hiện.
- Nếu production làm tròn sai một đơn vị nhỏ nhất, oracle phải phát hiện.

Nếu test chỉ assert total > 0, nhiều lỗi nghiêm trọng vẫn pass. Assertion cần đủ mạnh để phân biệt expected với các kết quả sai có thể xảy ra.

Mutation testing có thể hỗ trợ đánh giá sức phát hiện: cố ý thay đổi toán tử, bỏ điều kiện hoặc đổi giá trị trong code để xem test có fail không. Mutation score là tín hiệu, không phải mục tiêu duy nhất; cần review mutation sống sót để biết assertion thiếu gì.

## 26. False positive và false negative trong test

Trong review test:

- **False positive:** test báo pass dù hành vi sai.
- **False negative:** test báo fail dù hành vi vẫn đáp ứng yêu cầu.

Nguyên nhân false positive:
- Oracle dùng cùng implementation.
- Assertion quá yếu.
- Test không đi tới nhánh mục tiêu.
- Chỉ kiểm tra response nhưng bỏ qua state/side effect.
- Mock thay thế toàn bộ hành vi cần kiểm tra.

Nguyên nhân false negative:
- Assert chi tiết không thuộc hợp đồng.
- Dữ liệu hoặc môi trường không ổn định.
- Thời gian chờ quá ngắn.
- Dựa vào thứ tự không được cam kết.
- Fixture bị chia sẻ hoặc rò rỉ giữa test.

Mục tiêu review là giảm cả hai. Làm assertion lỏng để tránh flaky test có thể biến false negative thành false positive.

## 27. Kiểm tra tính xác định (determinism)

Với cùng code, input và môi trường được kiểm soát, test nên cho kết quả nhất quán.

Nguồn gây không xác định:
- System clock.
- Random seed không được lưu.
- Network hoặc service ngoài.
- Concurrency và race condition.
- Dữ liệu dùng chung.
- Thứ tự collection không ổn định.
- Retry và timeout không được điều khiển.

Giải pháp:
- Inject clock.
- Cố định hoặc lưu random seed.
- Dùng fake dependency cho unit test.
- Dùng barrier/latch cho concurrency.
- Dùng dữ liệu cô lập.
- Poll theo deadline thay vì sleep cố định.
- Ghi environment fingerprint.

Một test có tính xác định không có nghĩa phải mock mọi thứ. Integration test có thể dùng dependency thật trong môi trường được quản lý và có cơ chế đồng bộ rõ.

## 28. Kiểm tra test độc lập và khả năng chạy lại

Test cần chạy được:
- Một mình.
- Trong cả suite.
- Theo thứ tự khác.
- Song song nếu framework hỗ trợ.
- Lặp lại sau khi fail.

Nếu kết quả phụ thuộc test trước đó, tìm state dùng chung, dữ liệu rò rỉ, cache, queue hoặc static variable.

Thử nghiệm review hữu ích:
1. Chạy test riêng.
2. Chạy test hai lần liên tiếp.
3. Đảo thứ tự với test liên quan.
4. Chạy song song nếu môi trường cho phép.
5. Chạy lại trên môi trường sạch.

Không dùng retry của CI để che flaky test. Retry có thể giúp thu thập bằng chứng nhưng test không ổn định vẫn cần được điều tra.

## 29. Kiểm tra test có thật sự đi tới mục tiêu

Một test có thể pass vì nhánh cần kiểm tra chưa được thực thi.

Ví dụ:
- Test lỗi authorization nhưng request bị validation reject trước đó.
- Test timeout nhưng dependency mock trả lỗi ngay lập tức.
- Test duplicate nhưng hai event có ID khác nhau.
- Test rollback nhưng transaction không bao giờ bắt đầu.
- Test boundary nhưng input nằm giữa miền hợp lệ.

Review các bước Arrange/Act và quan sát để chứng minh nhánh mục tiêu đã xảy ra. Có thể dùng event recorder, spy ở ranh giới hợp đồng, state transition hoặc test coverage để hỗ trợ; không dựa duy nhất vào line coverage.

## 30. Coverage không thay thế chất lượng oracle

Line/branch coverage cho biết code nào đã chạy, không chứng minh test có assertion đủ mạnh.

Ví dụ một dòng tính tiền được chạy nhưng test chỉ assert kết quả lớn hơn 0. Coverage cao vẫn có thể bỏ qua sai số.

Kết hợp:
- Requirement coverage.
- Branch/condition coverage khi phù hợp.
- Boundary coverage.
- State/transition coverage.
- Mutation testing hoặc fault injection.
- Review chất lượng expected result và assertion.

Không dùng một tỷ lệ coverage đơn lẻ làm bằng chứng rằng test suite đã đáng tin.

## 31. Đơn giản hóa test mà vẫn giữ khả năng phát hiện lỗi

Simplification là giảm những phần không cần thiết để test dễ hiểu, chạy nhanh và dễ chẩn đoán, trong khi vẫn giữ mục tiêu và sức phát hiện.

Có thể đơn giản hóa:
- Bỏ dữ liệu không liên quan.
- Bỏ bước setup không cần thiết.
- Giảm số mock và tầng helper.
- Tách nhiều mục tiêu độc lập.
- Thay sleep bằng tín hiệu đồng bộ.
- Thay assertion toàn object bằng assertion trên invariant quan trọng.
- Dùng fixture builder rõ ràng.

Không đơn giản hóa bằng cách bỏ precondition cần thiết, bỏ assertion quan trọng hoặc thay dependency cần kiểm tra bằng mock.

## 32. Tìm kịch bản tối thiểu để tái hiện lỗi

Khi test fail, giảm input và bước thực hiện từng phần để tìm nguyên nhân nhỏ nhất:

1. Giữ lại input làm lỗi.
2. Bỏ field không ảnh hưởng.
3. Giảm số bản ghi.
4. Rút ngắn chuỗi event hoặc thao tác.
5. Giảm số dependency giả lập.
6. Giữ lại thứ tự hoặc timing cần thiết để tái hiện.

Đây là quá trình minimization/shrinking. Với property-based testing, framework có thể tự shrink; với integration test, có thể giảm fixture thủ công.

Không bỏ qua điều kiện làm lỗi biến mất. Nếu lỗi chỉ xảy ra khi có hai event cạnh tranh, kịch bản tối thiểu vẫn cần giữ concurrency đó.

## 33. Giữ test đơn mục tiêu nhưng không chia vụn quá mức

Một test tốt thường có một mục tiêu chính, nhưng có thể cần nhiều assertion để chứng minh invariant liên quan.

Ví dụ duplicate payment:
- Order vẫn PAID.
- Chỉ có một payment record.
- Chỉ phát một OrderPaid event.

Ba assertion này cùng phục vụ mục tiêu “duplicate event không lặp tác dụng nghiệp vụ”. Không nhất thiết tách thành ba test nếu chúng cần cùng một kịch bản và failure report vẫn rõ.

Ngược lại, thêm kiểm tra email template, quyền admin và performance vào cùng test sẽ tạo nhiều mục tiêu độc lập. Hãy tách các mục tiêu đó.

## 34. Review mock và test double

Mock/fake/stub cần phản ánh đúng boundary mà test muốn cô lập.

Review:
- Dependency nào đang được thay thế?
- Hành vi mock có phù hợp contract không?
- Mock có trả kết quả quá thuận lợi không?
- Có mock cả thành phần đang là đối tượng kiểm tra không?
- Có assertion trên tương tác thuộc contract không?
- Có integration test kiểm tra semantics thật không?

Một mock trả 200 cho mọi request có thể làm test pass dù request body sai. Mock nên kiểm tra input quan trọng hoặc dùng contract test để xác minh adapter.

Không mock repository trong test nhằm chứng minh persistence đã commit. Không mock toàn bộ consumer khi mục tiêu là xác minh ACK, transaction hoặc redelivery.

## 35. Review assertion theo ba câu hỏi

Với mỗi assertion, hỏi:

1. Assertion này gắn với requirement/invariant nào?
2. Điểm quan sát có thể chứng minh điều kiện đó không?
3. Một lỗi thực tế nào sẽ khiến assertion fail?

Ví dụ:

~~~ts
assert.ok(order.total > 0);
~~~

Assertion này có thể chứng minh tổng dương, nhưng không chứng minh tổng được tính đúng. Nếu mục tiêu là kiểm tra pricing, cần expected total độc lập.

Ví dụ tốt hơn:

~~~ts
assert.equal(
  order.totalMinor,
  26000,
  "Order total should equal item subtotal plus shipping minus discount"
);
~~~

Expected 26000 phải đến từ ví dụ hoặc công thức đã được xác nhận.

## 36. Quy trình review test theo từng bước

Một review có thể thực hiện theo thứ tự:

1. Đọc tên test và xác định mục tiêu.
2. Tìm requirement/risk liên quan.
3. Đọc precondition và test data.
4. Kiểm tra dữ liệu có thực sự kích hoạt nhánh mục tiêu.
5. Đọc hành động và xác minh không có bước thừa.
6. Xác định oracle và nguồn expected result.
7. Kiểm tra assertion có thể phát hiện các lỗi liên quan.
8. Kiểm tra tính độc lập, determinism và cleanup.
9. Đánh giá độ phức tạp và khả năng đọc.
10. Đề xuất thay đổi nhỏ nhất giúp test rõ và đáng tin hơn.

Review nên nêu bằng chứng cụ thể: “test tạo order ở PENDING_PAYMENT nhưng mục tiêu là hủy đơn đã giao” hữu ích hơn “test setup chưa tốt”.

## 37. Phân loại kết quả review

Có thể dùng các mức:

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Blocker | Test không kiểm tra mục tiêu hoặc oracle sai nghiêm trọng | Expected được tính bằng chính hàm production |
| High | Có thể bỏ sót lỗi quan trọng hoặc tạo kết quả sai | Không kiểm tra side effect payment |
| Medium | Khó chẩn đoán, phụ thuộc dữ liệu hoặc thứ tự | Fixture dùng chung, test name mơ hồ |
| Low | Cải thiện readability/maintenance | Message thiếu entity ID |

Mức độ phải dựa trên rủi ro và tác động. Không đánh dấu mọi vấn đề formatting là blocker.

## 38. Mẫu review comment có thể hành động

Một review comment tốt gồm:
- Vị trí hoặc test ID.
- Vấn đề quan sát được.
- Vì sao nó ảnh hưởng tới mục tiêu/oracle/dữ liệu.
- Thay đổi đề xuất.

Ví dụ:

~~~text
Test PAY-DUP-002 gửi hai event có eventId khác nhau nên chưa kiểm tra redelivery
của cùng một event. Hãy gửi lại cùng eventId và cùng payload, sau đó xác minh
payment record và OrderPaid event vẫn chỉ có một.
~~~

Comment nên chỉ ra cách sửa hoặc câu hỏi cần làm rõ. Tránh nhận xét chung như “test yếu” hoặc “cần thêm coverage” mà không nêu hành vi bị bỏ sót.

## 39. Ví dụ hoàn chỉnh: rà soát test tính giá

Yêu cầu: tổng đơn bằng subtotal cộng phí giao hàng trừ giảm giá. Tất cả số tiền dùng đơn vị nhỏ nhất của currency; giảm giá không được làm tổng âm.

### Bản test ban đầu

~~~ts
test("calculates total", () => {
  const cart = makeCart();
  const total = calculateTotal(cart);
  assert.ok(total > 0);
});
~~~

Vấn đề:
- Mục tiêu không nêu quy tắc.
- Không biết dữ liệu cart có những dòng nào.
- Không biết phí giao và giảm giá.
- Oracle chỉ kiểm tra tổng dương nên sai số vẫn pass.
- Không có test cho giới hạn tổng âm.

### Bản test rõ hơn

~~~ts
test("subtracts discount after adding item subtotal and shipping", () => {
  const cart = {
    lines: [
      { quantity: 2, unitPriceMinor: 12500 }
    ],
    shippingMinor: 3000,
    discountMinor: 2000
  };

  const actual = calculateTotalMinor(cart);
  const expected = 26000;

  assert.equal(
    actual,
    expected,
    "Two items (25000) plus shipping (3000) minus discount (2000) should total 26000"
  );
});
~~~

Bổ sung test riêng cho discount lớn hơn subtotal + shipping, expected theo policy là reject hoặc clamp về zero. Không gộp hai quy tắc vào một test nếu chúng có kết quả và mục tiêu khác nhau.

## 40. Ví dụ hoàn chỉnh: rà soát test quyền truy cập

Yêu cầu: user chỉ được đọc invoice thuộc tenant của mình.

Test có mục tiêu cần:
- Tenant A và Tenant B.
- User A có quyền đọc invoice của tenant A.
- Invoice B thuộc tenant B.
- Request dùng credential của user A để đọc invoice B.
- Oracle xác minh response bị từ chối và không tiết lộ invoice data.

Không đủ nếu test chỉ tạo một invoice và gọi endpoint không đăng nhập. Trường hợp đó có thể kiểm tra authentication nhưng chưa kiểm tra tenant isolation.

Assertion nên kiểm tra status/error contract, không có field dữ liệu invoice và không có side effect export. Fixture cần tạo quan hệ tenant/user/invoice rõ ràng.

## 41. Ví dụ hoàn chỉnh: rà soát test bất đồng bộ

Yêu cầu: sau khi nhận OrderPaid event, read model chuyển sang PAID trong tối đa 5 giây.

Test cần:
- Order ban đầu ở PENDING_PAYMENT.
- Event có ID và aggregate ID rõ.
- Consumer thực sự nhận event.
- Clock/deadline được điều khiển hoặc polling có timeout.
- Oracle đọc read model từ điểm quan sát phù hợp.
- Failure message có event ID, order ID và state cuối quan sát.

Nếu test chỉ gọi hàm xử lý đồng bộ trực tiếp, nó không chứng minh broker delivery hoặc eventual consistency. Cần integration test riêng nếu các semantics đó thuộc mục tiêu.

## 42. Các dấu hiệu test nên được đơn giản hóa

- Một test có nhiều mục tiêu không liên quan.
- Setup dài hơn đáng kể so với hành vi cần kiểm tra.
- Một helper che giấu precondition quan trọng.
- Assertion lặp lại cùng invariant.
- Nhiều mock mô phỏng cùng một dependency.
- Test cần đọc nhiều file mới hiểu input.
- Một failure tạo ra hàng chục lỗi thứ cấp.
- Test chỉ chạy được sau một test khác.

Đơn giản hóa bằng cách làm lộ mục tiêu và dữ liệu cần thiết. Không tối ưu số dòng bằng cách ẩn toàn bộ logic vào builder hoặc assertion helper khó đọc.

## 43. Các dấu hiệu test cần bổ sung bằng chứng

- Không có requirement hoặc risk link.
- Input chỉ có happy path dù mục tiêu là boundary.
- Không có assertion về state sau thao tác.
- Oracle chỉ kiểm tra giá trị truthy/non-empty.
- Expected được tính từ production code.
- Test không chứng minh đã đi tới nhánh mục tiêu.
- Side effect quan trọng không được quan sát.
- Không có dữ liệu cho trường hợp negative/unauthorized/duplicate.
- Test phụ thuộc system clock hoặc dữ liệu dùng chung.

Khi thiếu bằng chứng, hãy xác định đúng một khoảng trống chính và bổ sung test hoặc assertion tương ứng. Không thêm nhiều input ngẫu nhiên mà không có lý do.

## 44. Checklist review mục tiêu test

- [ ] Tên test mô tả điều kiện, hành động và kết quả.
- [ ] Mục tiêu gắn với requirement, business rule, invariant hoặc risk.
- [ ] Cấp độ test phù hợp với điều cần chứng minh.
- [ ] Precondition được nêu rõ.
- [ ] Test đi tới đúng nhánh hoặc trạng thái mục tiêu.
- [ ] Một test có một mục tiêu chính.
- [ ] Assertion gắn trực tiếp với mục tiêu.

## 45. Checklist review dữ liệu

- [ ] Input đủ để kích hoạt hành vi mục tiêu.
- [ ] Dữ liệu hợp lệ ở các chiều không được kiểm tra.
- [ ] Giá trị đại diện đúng lớp tương đương hoặc biên.
- [ ] Quan hệ parent/child, tenant và ownership đúng.
- [ ] State/history ban đầu hợp lệ.
- [ ] Fixture default quan trọng được nhìn thấy.
- [ ] Dữ liệu tối thiểu nhưng vẫn đại diện.
- [ ] Test không chia sẻ mutable data ngoài chủ đích.
- [ ] Cleanup an toàn và chạy cả khi test fail.
- [ ] Test chạy độc lập và có thể chạy lại.

## 46. Checklist review oracle

- [ ] Expected result có nguồn căn cứ rõ.
- [ ] Oracle độc lập với logic production đang kiểm tra.
- [ ] Assertion kiểm tra đúng semantics, không chỉ hình thức.
- [ ] Điểm quan sát đủ chứng minh kết quả đã commit.
- [ ] Invariant và side effect quan trọng được kiểm tra.
- [ ] Assertion đủ mạnh để phát hiện lỗi liên quan.
- [ ] Không phụ thuộc thứ tự hoặc thời gian không thuộc contract.
- [ ] Numeric/time tolerance có căn cứ.
- [ ] Failure message có expected, actual và context.
- [ ] Dữ liệu nhạy cảm không bị in vào report.

## 47. Checklist review tính đơn giản và ổn định

- [ ] Setup chỉ có các bước cần thiết.
- [ ] Mock chỉ cô lập dependency ngoài phạm vi.
- [ ] Không có assertion trùng hoặc không liên quan.
- [ ] Test không phụ thuộc thứ tự chạy.
- [ ] Randomness, clock và concurrency được kiểm soát.
- [ ] Test có thể chạy riêng, lặp lại và song song phù hợp.
- [ ] Failure chỉ ra nguyên nhân chính, không tạo lỗi thứ cấp.
- [ ] Test name và ID giúp truy vết.
- [ ] Review comment nêu bằng chứng và hướng sửa.

## 48. Bài tập áp dụng

Một hệ thống đặt hàng có các quy tắc:
- Quantity phải từ 1 đến 20.
- Đơn chỉ được hủy trước khi giao.
- PaymentCaptured chỉ được áp dụng một lần cho mỗi payment operation.
- User chỉ xem được order thuộc tenant của mình.
- Read model phải phản ánh trạng thái mới trong tối đa 3 giây.

Rà soát các test giả định sau:

1. Test quantity chỉ gửi giá trị 5 và assert response 200.
2. Test hủy đơn tạo order bằng factory mặc định, không chỉ rõ status.
3. Test payment tính expected bằng chính hàm tạo payment record.
4. Test tenant chỉ tạo một tenant.
5. Test read model sleep 1 giây rồi đọc một lần.
6. Test duplicate gửi hai event ID khác nhau.

Với mỗi test:
- Viết lại mục tiêu cụ thể.
- Xác định precondition và test data còn thiếu.
- Chọn oracle độc lập.
- Nêu assertion có thể phát hiện lỗi.
- Đề xuất cách đơn giản hóa mà không mất coverage.
- Xếp mức độ vấn đề theo tác động.

**Tiêu chí tự đánh giá:** Reviewer giải thích được vì sao test tồn tại, dữ liệu nào làm hành vi xảy ra, expected result đến từ đâu, assertion có thể phát hiện lỗi gì và test có thể chạy độc lập hay không.

Rà soát test không chỉ là kiểm tra code có dễ đọc. Đó là việc xác nhận test đang chứng minh đúng yêu cầu bằng dữ liệu phù hợp và một oracle có căn cứ. Khi ba yếu tố này rõ ràng, test suite tạo ra bằng chứng đáng tin, giảm kết quả xanh giả, giảm failure gây nhiễu và giúp nhóm tập trung sửa đúng hành vi bị lỗi.
