# Đối chiếu test với mô hình và quy tắc nghiệp vụ

Trong **VALIDATION_TESTING_TEST_DESIGN**, test case cần phản ánh đúng cách miền nghiệp vụ vận hành. Một test có thể chạy ổn định và assertion có vẻ hợp lý nhưng vẫn kiểm tra sai nếu nó không khớp với quy tắc, trạng thái hoặc luồng nghiệp vụ đã được xác nhận. Vì vậy, review test không chỉ đọc từng test riêng lẻ; cần đối chiếu chúng với mô hình và quy tắc nghiệp vụ để xác định hành vi nào được bao phủ, hành vi nào còn thiếu và expected result có đúng hay không.

Mô hình nghiệp vụ (business model) biểu diễn các khái niệm và quan hệ trong miền, chẳng hạn Customer, Order, Payment, ownership và trạng thái. Mô hình quy trình mô tả các bước và điều kiện của workflow. Mô hình trạng thái mô tả trạng thái cùng các chuyển tiếp được phép. Mô hình quyết định thể hiện điều kiện và hành động tương ứng. Quy tắc nghiệp vụ diễn đạt các ràng buộc mà hệ thống phải duy trì, ví dụ “đơn chỉ được giao sau khi thanh toán thành công” hoặc “tổng tiền hoàn không vượt tổng tiền đã thu”.

Đối chiếu test với các mô hình này giúp bảo đảm test dùng đúng tiền điều kiện, hành động, expected result và bất biến. Nó cũng giúp phát hiện test chỉ phản ánh cách implementation hiện tại hoạt động, trong khi hành vi đó có thể sai so với nghiệp vụ.

Sau bài học, người học có thể:

- Xác định các mô hình và nguồn quy tắc cần dùng khi review test.
- Liên kết test case với entity, quan hệ, workflow, state, decision và invariant.
- Kiểm tra precondition, input, action và expected result theo quy tắc nghiệp vụ.
- Tìm transition, decision rule, lớp dữ liệu và bất biến chưa có test.
- Phát hiện test không còn phù hợp khi mô hình hoặc quy tắc thay đổi.
- Phân biệt mô hình mô tả, mô hình thiết kế và nguồn yêu cầu có thẩm quyền.
- Đánh giá coverage ở mức rule, state, transition, decision và quan hệ dữ liệu.
- Xử lý trường hợp mô hình và tài liệu nghiệp vụ không thống nhất.
- Xây dựng ma trận truy vết từ mô hình và quy tắc tới test và bằng chứng.
- Ghi nhận gap, assumption và quyết định review có thể kiểm tra lại.

## 1. Vì sao phải đối chiếu test với mô hình nghiệp vụ?

Test case thường được viết từ một yêu cầu riêng, một bug report hoặc một ví dụ cụ thể. Nếu không đặt test trong mô hình tổng thể, nhóm có thể bỏ sót quan hệ giữa các quy tắc hoặc tạo expected không phù hợp với vòng đời của đối tượng.

Ví dụ, một test xác minh API trả 200 OK khi cập nhật đơn hàng. Điều đó chưa chứng minh:

- Trạng thái hiện tại có cho phép cập nhật không.
- Actor có quyền trên đơn hàng đó không.
- Tổng tiền và trạng thái thanh toán có còn nhất quán không.
- Sự kiện phát ra có đúng với transition không.
- Những trường không được phép sửa có được giữ nguyên không.

Mô hình và quy tắc cho biết các điều kiện liên quan. Test cần kiểm tra kết quả ở đúng phạm vi đó.

### Những vấn đề thường phát hiện

- Test dùng trạng thái ban đầu không thể tồn tại theo business rule.
- Test kỳ vọng một transition bị cấm.
- Test bỏ sót một nhánh trong decision table.
- Test kiểm tra entity nhưng bỏ qua quan hệ ownership hoặc tenant.
- Test xác minh response nhưng không kiểm tra invariant dữ liệu.
- Test vẫn dùng ngưỡng cũ sau khi quy tắc nghiệp vụ thay đổi.
- Test chỉ bao phủ đường đi chính mà không kiểm tra nhánh lỗi hoặc điều kiện từ chối.

### Mô hình bổ sung cho test oracle

Test oracle là cơ sở xác định kết quả nào là đúng. Business rule, state model, decision table và process model có thể cung cấp expected result độc lập với implementation. Nếu expected được suy ra từ chính code đang kiểm tra, cùng một lỗi có thể xuất hiện ở cả implementation và test.

## 2. Xác định mô hình và nguồn quy tắc cần đối chiếu

Không phải dự án nào cũng có một bộ mô hình hoàn chỉnh. Hãy dùng các nguồn hiện có và ghi rõ phạm vi, phiên bản, chủ sở hữu cùng mức độ thẩm quyền.

### Domain model

Domain model mô tả:

- Entity và value object.
- Thuộc tính và kiểu dữ liệu.
- Quan hệ sở hữu hoặc liên kết.
- Aggregate và ranh giới cập nhật.
- Invariant của miền.

Ví dụ: Order có một Customer, một hoặc nhiều OrderItem, Payment và trạng thái fulfillment. Test cần tạo các quan hệ hợp lệ và kiểm tra invariant trên aggregate.

### Process/workflow model

Process model mô tả:

- Các bước nghiệp vụ.
- Vai trò thực hiện từng bước.
- Điều kiện vào/ra.
- Nhánh thành công và thất bại.
- Tác động hoặc sự kiện được tạo.

Ví dụ checkout gồm tạo đơn, giữ hàng, thanh toán, xác nhận và gửi yêu cầu giao hàng. Test cần kiểm tra thứ tự, điều kiện và cách xử lý khi một bước thất bại.

### State model

State model mô tả trạng thái và transition:

- Trạng thái ban đầu.
- Sự kiện kích hoạt.
- Guard condition.
- Trạng thái đích.
- Side effect hoặc invariant đi kèm.

Ví dụ Order có thể đi từ PENDING_PAYMENT sang CONFIRMED khi payment được capture; không được chuyển sang SHIPPED nếu chưa có điều kiện fulfillment.

### Decision table hoặc rule matrix

Decision table biểu diễn tổ hợp điều kiện và hành động. Nó hữu ích khi expected phụ thuộc nhiều điều kiện như vai trò, trạng thái, số tiền, thời hạn hoặc loại khách hàng.

### Data model và schema

Data model/schema cho biết kiểu, ràng buộc, quan hệ, nullability, uniqueness và referential integrity. Đây là nguồn để kiểm tra tính khả thi của fixture và expected persistence.

### Policy và contract

Security policy, pricing policy, API contract, SLA và quy định vận hành có thể đặt ra các quy tắc mà test phải tuân thủ. Xác định phiên bản có hiệu lực và nguồn phê duyệt.

### Bảng chọn mô hình

| Câu hỏi review | Mô hình/nguồn phù hợp |
|---|---|
| Entity nào tồn tại và liên kết ra sao? | Domain model, data model |
| Bước nào phải xảy ra trước? | Process/workflow model |
| Trạng thái nào được chuyển sang trạng thái nào? | State machine |
| Điều kiện nào quyết định kết quả? | Decision table, rule matrix |
| Dữ liệu nào bắt buộc hoặc duy nhất? | Schema, validation rules |
| Ai được thực hiện hành động nào? | Authorization policy |
| Response và side effect nào là hợp đồng? | API/event contract |

## 3. Xác định nguồn có thẩm quyền và phiên bản

Mô hình có thể cũ, tài liệu có thể chưa đồng bộ và implementation có thể đang chứa defect. Trước khi dùng mô hình làm oracle, xác định nguồn nào có thẩm quyền.

### Ghi metadata nguồn

Với mỗi mô hình hoặc quy tắc, ghi:

- ID hoặc tên tài liệu.
- Phiên bản hoặc revision.
- Ngày hiệu lực.
- Chủ sở hữu nghiệp vụ/kỹ thuật.
- Trạng thái phê duyệt.
- Phạm vi sản phẩm hoặc tenant áp dụng.

### Phân biệt các loại nguồn

- **Approved business rule:** quy tắc đã được chủ sở hữu nghiệp vụ xác nhận.
- **Requirement/acceptance criteria:** yêu cầu và điều kiện nghiệm thu.
- **Domain/process/state model:** biểu diễn cấu trúc và hành vi.
- **Implementation behavior:** hành vi hiện tại của phần mềm.
- **Existing test:** giả định và expected đã được ghi trước đó.

Implementation và test hiện có là bằng chứng về hành vi đang chạy, không tự động là nguồn chuẩn để giải quyết mâu thuẫn nghiệp vụ.

### Khi các nguồn không thống nhất

Ví dụ:

- State model cho phép PENDING_PAYMENT sang CANCELLED.
- Process document nói chỉ được hủy trước khi gửi yêu cầu giao hàng.
- Test cũ cho phép hủy bất cứ lúc nào.

Không tự chọn một cách hiểu. Ghi rõ các nguồn, phiên bản, điều kiện khác biệt và câu hỏi cần chủ sở hữu xác nhận. Sau quyết định, cập nhật mô hình hoặc test theo quy trình thay đổi.

## 4. Chuẩn hóa test case thành các phần có thể đối chiếu

Để đối chiếu nhất quán, đưa test về cấu trúc chung.

| Thành phần | Nội dung cần xác định |
|---|---|
| Requirement/Rule ID | Quy tắc được kiểm tra |
| Model element | Entity, relation, process step, state hoặc decision |
| Preconditions | Trạng thái và quan hệ ban đầu |
| Actor/context | Vai trò, tenant, scope hoặc kênh |
| Input/event | Dữ liệu hoặc sự kiện đầu vào |
| Action | Hành động được kích hoạt |
| Expected result | Kết quả được quy tắc/mô hình quy định |
| Invariants | Điều kiện luôn phải giữ |
| Observable evidence | Response, state, event, audit hoặc persistence |

### Chuẩn hóa cách diễn đạt

Ví dụ test hiện có ghi “xác nhận đơn thành công”. Để review, cần làm rõ:

~~~text
Rule: Order can be confirmed only after successful payment capture
Initial state: Order = PENDING_PAYMENT
Payment state: CAPTURED
Actor: checkout service
Action: confirm order
Expected: Order = CONFIRMED
Invariant: total and order items remain unchanged
Evidence: order state, payment reference, confirmation event
~~~

Nếu thiếu trạng thái thanh toán hoặc actor, test chưa đủ rõ để đối chiếu.

## 5. Đối chiếu test với domain model và quan hệ dữ liệu

Domain model giúp xác định fixture có hợp lệ, hành động tác động lên entity nào và invariant nào phải giữ.

### Entity và thuộc tính

Với mỗi test, kiểm tra:

- Entity liên quan có đúng loại không?
- Trường bắt buộc có được chuẩn bị không?
- Giá trị có đúng miền và kiểu không?
- Trường do server quản lý có bị input test thay đổi trái phép không?
- Giá trị sau Act có khớp rule không?

### Quan hệ

Kiểm tra:

- Owner có đúng entity không?
- Foreign key có hợp lệ không?
- Quan hệ một-nhiều hoặc nhiều-nhiều có đúng cardinality không?
- Tenant hoặc organization scope có nhất quán không?
- Xóa hoặc cập nhật entity có ảnh hưởng đúng các entity liên quan không?

### Aggregate invariant

Ví dụ:

- Order total bằng tổng các line item sau discount và tax.
- Refunded amount không vượt captured amount.
- Số lượng reserved không vượt available inventory.
- Một payment reference chỉ liên kết với operation theo uniqueness rule.

Test cần xác minh invariant sau thao tác, không chỉ kiểm tra trường vừa được cập nhật.

### Fixture không thể tồn tại

Nếu test tạo một Order không có Customer trong khi domain model yêu cầu quan hệ bắt buộc, fixture đó không đại diện trạng thái hợp lệ. Nếu mục tiêu là kiểm tra dữ liệu hỏng, cần ghi rõ đây là trạng thái corruption hoặc persistence fault injection.

## 6. Đối chiếu test với process và workflow model

Process model mô tả thứ tự và điều kiện giữa các bước. Test cần kiểm tra cả luồng chính lẫn nhánh lỗi.

### Kiểm tra thứ tự bước

Ví dụ checkout:

1. Kiểm tra giỏ hàng.
2. Kiểm tra tồn kho.
3. Tạo đơn ở trạng thái chờ thanh toán.
4. Yêu cầu thanh toán.
5. Xác nhận đơn sau khi capture thành công.
6. Phát sự kiện fulfillment.

Test cần xác minh fulfillment không được phát trước khi điều kiện thanh toán thỏa mãn.

### Kiểm tra guard condition

Mỗi bước có thể có điều kiện:

- Customer còn hoạt động.
- Sản phẩm còn hàng.
- Payment được capture.
- Địa chỉ giao hàng hợp lệ.
- Actor có quyền.

Review test xem guard được kiểm tra ở đúng boundary và expected result có tương ứng khi guard false không.

### Kiểm tra nhánh lỗi và compensation

Nếu payment thất bại sau khi inventory đã reserve:

- Reservation có được release không?
- Order chuyển sang trạng thái nào?
- Có event nào được phát?
- Retry có thể tiếp tục workflow không?
- Có compensation record hoặc audit không?

Test chỉ kiểm tra response payment failure mà không kiểm tra trạng thái reservation có thể bỏ sót lỗi quy trình.

### Process coverage

Đếm bước được kiểm tra là chưa đủ. Cần xác định:

- Mỗi bước quan trọng có test không?
- Mỗi guard có cả nhánh true và false không?
- Mỗi lỗi giữa bước có expected recovery không?
- Có test cho thứ tự sai hoặc event đến muộn không?

## 7. Đối chiếu test với state model

State model là nguồn quan trọng để kiểm tra transition hợp lệ, transition bị cấm và trạng thái cuối.

### Thành phần transition

Mỗi transition nên xác định:

- Source state.
- Event/command.
- Guard condition.
- Target state.
- Side effect.
- Invariant.

Ví dụ:

~~~text
PENDING_PAYMENT
    -- PaymentCaptured [amount matches order total] -->
CONFIRMED

PENDING_PAYMENT
    -- CancelRequested [not shipped] -->
CANCELLED

SHIPPED
    -- CancelRequested -->
REJECTED
~~~

### Kiểm tra transition hợp lệ

Với mỗi transition:

- Có test cho source state đúng không?
- Có test cho event/command kích hoạt không?
- Có test guard đúng và guard sai không?
- Có kiểm tra target state không?
- Có kiểm tra side effect và invariant không?

### Kiểm tra transition bị cấm

Không chỉ test đường được phép. Cần kiểm tra lệnh sai trạng thái không làm thay đổi state hoặc phát side effect trái phép.

Ví dụ, SHIPPED không được chuyển về CANCELLED nếu rule cấm. Expected phải xác định lỗi trả về, trạng thái giữ nguyên và không tạo refund/shipment reversal ngoài quy trình.

### Kiểm tra state coverage và transition coverage

| Loại coverage | Câu hỏi |
|---|---|
| State coverage | Mỗi trạng thái quan trọng có được quan sát trong test không? |
| Transition coverage | Mỗi transition hợp lệ có test không? |
| Invalid transition coverage | Transition bị cấm có được từ chối không? |
| Guard coverage | Điều kiện đúng/sai có được kiểm tra không? |
| Transition pair | Có kiểm tra chuỗi hai transition liên tiếp quan trọng không? |

State coverage 100% không có nghĩa transition coverage 100%. Một test có thể vào được mọi trạng thái nhưng bỏ qua nhiều đường chuyển giữa chúng.

## 8. Đối chiếu test với decision table và business rule

Khi kết quả phụ thuộc nhiều điều kiện, decision table giúp phát hiện tổ hợp thiếu hoặc expected sai.

### Ví dụ quy tắc giảm giá

Giả sử:

- Thành viên VIP được giảm 10%.
- Thành viên thường được giảm 5%.
- Không phải thành viên không được giảm.
- Đơn dưới mức tối thiểu không áp dụng giảm giá.

| Thành viên | Đơn đạt ngưỡng | Expected |
|---|---|---|
| VIP | Có | Giảm 10% |
| VIP | Không | Không giảm |
| Thường | Có | Giảm 5% |
| Thường | Không | Không giảm |
| Không | Có | Không giảm |
| Không | Không | Không giảm |

Review test cần so sánh các tổ hợp đã có với bảng. Nếu chỉ có test VIP và thường ở mức đơn đạt ngưỡng, các nhánh không đạt ngưỡng và không thành viên còn thiếu.

### Rule precedence

Nếu nhiều rule có thể áp dụng đồng thời, xác định thứ tự ưu tiên:

- Coupon và membership discount có cộng dồn không?
- Refund policy có ưu tiên hơn promotion không?
- Quyền quản trị có vượt hạn chế theo resource không?

Test cần kiểm tra tổ hợp xung đột và expected theo precedence đã xác nhận.

### Rule boundary

Với ngưỡng số tiền, thời gian hoặc số lượng, kiểm tra:

- Ngay dưới ngưỡng.
- Đúng ngưỡng.
- Ngay trên ngưỡng.

Đừng chỉ kiểm tra một ví dụ nằm giữa lớp hợp lệ.

## 9. Đối chiếu test với invariant và constraint

Invariant là điều kiện phải luôn đúng trong phạm vi được xác định. Constraint có thể được áp dụng ở domain, database hoặc service boundary.

### Ví dụ invariant

- Tổng số tiền không thay đổi sau chuyển tiền nội bộ.
- Tổng hoàn tiền không vượt tổng đã thu.
- Một đơn chỉ có một payment capture thành công theo policy.
- User chỉ truy cập tài nguyên trong tenant scope.
- Quantity reserved không vượt inventory available.
- Trạng thái terminal không quay lại trạng thái trước nếu không có workflow phục hồi rõ ràng.

### Cách đối chiếu

1. Liệt kê invariant từ domain rule.
2. Xác định thao tác có thể làm invariant thay đổi.
3. Kiểm tra test có assertion trước/sau hoặc property tương ứng.
4. Kiểm tra cả thành công, lỗi và cạnh tranh nếu liên quan.
5. Xác minh bằng chứng từ nguồn dữ liệu có thẩm quyền.

### Invariant xuyên nhiều entity

Một test chỉ đọc Order có thể bỏ sót Payment hoặc Inventory không nhất quán. Với invariant xuyên aggregate, cần integration test hoặc query bằng chứng phù hợp để quan sát toàn bộ phạm vi.

### Constraint kỹ thuật và business rule

Database unique constraint có thể bảo vệ một phần quy tắc “mỗi email chỉ có một tài khoản”, nhưng test cũng cần xác minh API trả lỗi phù hợp và không tạo side effect. Đừng coi constraint kỹ thuật là toàn bộ business behavior.

## 10. Tìm khoảng trống coverage từ mô hình

Sau khi mapping test với mô hình, lập danh sách phần tử chưa được bao phủ.

### Coverage theo mô hình

| Thành phần mô hình | Cách tìm khoảng trống |
|---|---|
| Entity | Entity quan trọng chưa có test tạo/đọc/sửa/xóa |
| Relationship | Ownership, cardinality hoặc tenant relation chưa được kiểm tra |
| Process step | Bước quan trọng chưa có test |
| Process branch | Nhánh success/failure chưa có test |
| State | Trạng thái quan trọng chưa được quan sát |
| Transition | Transition hợp lệ hoặc bị cấm chưa có test |
| Guard | Điều kiện true/false chưa được kiểm tra |
| Decision rule | Tổ hợp điều kiện chưa có đại diện |
| Invariant | Chưa có assertion sau thao tác |
| Event/side effect | Message hoặc side effect chưa được xác minh |

### Không dùng một con số coverage duy nhất

Một báo cáo có thể tách:

- Requirement coverage.
- Business rule coverage.
- State coverage.
- Transition coverage.
- Decision/condition coverage.
- Invariant coverage.
- Risk coverage.

Mỗi số đo trả lời một câu hỏi khác nhau. Coverage cao ở một chiều không chứng minh các chiều khác đã đầy đủ.

### Ưu tiên gap

Ưu tiên khoảng trống theo:

- Tác động nghiệp vụ.
- Khả năng xảy ra.
- Mức phơi nhiễm.
- Lịch sử defect.
- Khó phát hiện hoặc phục hồi.
- Mức độ thay đổi gần đây của rule/model.

## 11. Phát hiện test lỗi thời khi mô hình thay đổi

Khi rule hoặc model thay đổi, test liên quan có thể trở nên sai, thiếu hoặc dư thừa.

### Ví dụ thay đổi rule

Phiên bản trước cho phép hủy đơn tới trạng thái CONFIRMED. Phiên bản mới chỉ cho phép hủy trước khi payment capture.

Test cũ có thể vẫn:

- Tạo đơn CONFIRMED.
- Gọi cancel.
- Kỳ vọng CANCELLED.

Test đó không còn phù hợp với rule mới nếu không có điều kiện ngoại lệ.

### Impact analysis

Khi model thay đổi:

1. Xác định model element và rule ID thay đổi.
2. Tìm các test liên kết với element/rule đó.
3. Kiểm tra precondition, action và expected bị ảnh hưởng.
4. Kiểm tra các test gián tiếp phụ thuộc entity hoặc transition.
5. Cập nhật, bổ sung hoặc loại bỏ test có căn cứ.
6. Chạy regression liên quan.

### Version hóa test và model

Ghi phiên bản model hoặc requirement mà test dựa vào. Khi test còn tồn tại qua nhiều phiên bản, xác định test nào là regression cho phiên bản cũ và test nào kiểm tra hành vi hiện hành.

Không âm thầm sửa expected mà không ghi thay đổi rule hoặc quyết định nghiệp vụ.

## 12. Xử lý mâu thuẫn giữa model, rule và test

Mâu thuẫn cần được mô tả chính xác theo cùng một điều kiện, không chỉ dựa trên tên hoặc câu chữ gần giống.

### Các loại mâu thuẫn

- Domain model và schema không cùng mô tả quan hệ.
- Process model cho phép bước mà state model cấm.
- Decision table có hai rule cùng match nhưng action khác nhau.
- Business rule và acceptance criteria đặt ngưỡng khác nhau.
- Test expected khác với rule hiện hành.
- Test precondition tạo trạng thái không thể tồn tại.

### Ví dụ

Business rule: “Chỉ đơn chưa giao mới được hủy.”

State model: SHIPPED → CANCELLED bị cấm.

Test cũ: SHIPPED + CancelRequested → CANCELLED.

Đây là mâu thuẫn trực tiếp. Ghi:

- Rule ID và phiên bản.
- State transition liên quan.
- Test ID và precondition.
- Expected đang xung đột.
- Tác động nếu giữ test.
- Owner cần xác nhận hoặc sửa.

### Quy tắc giải quyết

- Không tự sửa mô hình nếu không có quyền sở hữu.
- Không dùng implementation hiện tại làm oracle khi đang điều tra defect.
- Nếu nguồn chuẩn chưa rõ, đánh dấu blocked/clarification required.
- Sau khi có quyết định, cập nhật test và traceability cùng nhau.

## 13. Ví dụ thực hành: checkout và thanh toán

### Mô hình quy trình

~~~text
CartValidated
    -> InventoryReserved
    -> OrderCreated(PENDING_PAYMENT)
    -> PaymentRequested
    -> PaymentCaptured
    -> OrderConfirmed
    -> FulfillmentRequested
~~~

Nhánh lỗi:

~~~text
PaymentDeclined
    -> Order remains unconfirmed
    -> Inventory reservation released
    -> No fulfillment event
~~~

### Bộ test đối chiếu

| Test ID | Precondition/event | Expected | Model element |
|---|---|---|---|
| TC-CHECKOUT-01 | Cart hợp lệ, inventory đủ, payment captured | Order CONFIRMED | Main process |
| TC-CHECKOUT-02 | Inventory không đủ | Không tạo order được xác nhận | Inventory guard |
| TC-CHECKOUT-03 | Payment declined | Order không CONFIRMED, release reservation | Failure branch |
| TC-CHECKOUT-04 | Payment callback lặp | Không capture/confirm trùng | Idempotency invariant |
| TC-CHECKOUT-05 | Cancel sau SHIPPED | Từ chối theo state policy | Invalid transition |

### Phát hiện gap

Nếu không có test TC-CHECKOUT-03, process failure branch chưa được bao phủ. Nếu chỉ có test main process, không chứng minh được reservation được release khi payment thất bại.

Nếu test TC-CHECKOUT-05 kỳ vọng hủy thành công trong khi state model cấm, cần làm rõ và sửa expected theo nguồn có thẩm quyền.

## 14. Ví dụ thực hành: quy tắc refund

Giả sử business rules:

- Chỉ payment CAPTURED mới được refund.
- Refund amount phải lớn hơn 0.
- Tổng refund không vượt captured amount.
- Refund lớn hơn ngưỡng cần manager approval.

### Decision model

| Payment captured? | Amount hợp lệ? | Vượt ngưỡng duyệt? | Expected |
|---|---|---|---|
| Không | Có | Không | Từ chối |
| Có | Không | Không | Từ chối |
| Có | Có | Không | Cho phép xử lý |
| Có | Có | Có | Chờ manager approval |

### Invariants

- Refunded total không vượt captured total.
- Mỗi refund có reference duy nhất.
- Refund pending approval chưa được gửi tới provider.
- Refund thành công phải có transaction/provider reference.

### Test cần đối chiếu

- Payment DECLINED + refund request → từ chối.
- Amount bằng 0 hoặc âm → validation error.
- Amount vượt số tiền còn có thể refund → từ chối.
- Amount dưới ngưỡng → xử lý theo policy.
- Amount đúng ngưỡng → expected theo quy tắc biên đã xác nhận.
- Amount vượt ngưỡng → chờ approval, chưa gọi provider.
- Manager không có quyền → không thể approve.

Review cần xác minh mỗi rule và boundary có test, đồng thời các expected không xung đột.

## 15. Đánh giá chất lượng mapping và bằng chứng

Một test có liên kết tới model vẫn có thể yếu nếu nó không thực sự kiểm tra phần tử được liên kết.

### Mapping yếu

Ví dụ test được gắn với “Order state transition” nhưng chỉ assert response status 200. Test chưa chứng minh target state, guard, invariant hoặc event.

### Mapping tốt

Test chỉ rõ:

- State ban đầu.
- Event/command.
- Guard condition.
- Target state.
- Invariant.
- Side effect.
- Nguồn quan sát.

### Đánh giá bằng chứng

Hỏi:

- Assertion có quan sát đúng boundary không?
- Có đọc dữ liệu từ nguồn đáng tin cậy không?
- Có kiểm tra side effect bị cấm không?
- Có xác minh event hoặc audit khi rule yêu cầu không?
- Có phân biệt response thành công với persistence thành công không?

### Test double và mô hình

Mock có thể xác minh tương tác nhưng không chứng minh database constraint hoặc transaction. Nếu model chứa invariant persistence, cần repository/integration test phù hợp. Mỗi lớp test cung cấp loại bằng chứng riêng.

## 16. Ưu tiên review theo thay đổi và rủi ro

Không cần rà soát mọi test với cùng độ sâu trong mọi lần thay đổi. Tập trung vào mô hình và quy tắc bị ảnh hưởng.

### Thay đổi có tác động rộng

- Thay đổi state machine hoặc transition.
- Thay đổi pricing, tax hoặc refund rule.
- Thay đổi role/permission hoặc tenant boundary.
- Thay đổi schema và relationship.
- Thay đổi event contract hoặc workflow orchestration.
- Thay đổi retry, timeout hoặc consistency rule.

### Chọn test để review

Ưu tiên:

- Test trực tiếp liên kết với rule thay đổi.
- Test ở boundary của các service bị ảnh hưởng.
- Test regression từng phát hiện lỗi liên quan.
- Test có expected hoặc fixture được sao chép ở nhiều nơi.
- Test rủi ro cao dù không liên kết trực tiếp nhưng phụ thuộc model element thay đổi.

### Ghi rõ phạm vi chưa review

Nếu chỉ review một phần workflow hoặc một nhóm test, ghi phạm vi và gap còn lại. Không kết luận toàn bộ model đã được bao phủ từ một tập con.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ đối chiếu tên test với tên rule | Không biết test có kiểm tra đúng điều kiện không | So sánh precondition, action, expected và evidence |
| Dùng implementation làm nguồn chuẩn | Có thể hợp thức hóa defect hiện tại | Xác định nguồn requirement/model có thẩm quyền |
| Chỉ kiểm tra state coverage | Bỏ sót transition và guard | Đo state, transition, invalid transition và guard riêng |
| Chỉ test happy path | Bỏ sót nhánh lỗi và compensation | Đối chiếu toàn bộ process branch |
| Bỏ qua quan hệ entity | Fixture sai hoặc tenant/owner bị bỏ sót | Kiểm tra domain relation và invariant |
| Coi schema là toàn bộ business rule | Bỏ sót response và side effect | Kiểm tra cả API/domain contract |
| Expected dùng giả định không ghi | Test mâu thuẫn và khó review | Ghi rule ID, version và assumption |
| Không cập nhật test khi model đổi | Regression test lỗi thời | Impact analysis và version traceability |
| Mapping test nhưng không có assertion phù hợp | Coverage báo cáo cao giả tạo | Đánh giá evidence thực tế |
| Xóa test overlap giữa nhiều lớp | Mất bằng chứng ở boundary khác | Giữ test có mục tiêu và evidence độc lập |
| Tự giải quyết mâu thuẫn nguồn | Test có thể xác nhận sai hành vi | Ghi clarification và chờ owner |

## 18. Mẫu đối chiếu model-rule-test và ma trận truy vết

### Mẫu model element

| Trường | Nội dung |
|---|---|
| Model ID | Mã mô hình |
| Model type | Domain, process, state, decision hoặc data |
| Element ID | Entity, relation, step, state, transition hoặc rule |
| Description | Ý nghĩa nghiệp vụ |
| Preconditions/guards | Điều kiện áp dụng |
| Expected behavior | Hành vi được mô hình quy định |
| Invariants | Điều kiện phải giữ |
| Version/owner | Phiên bản và chủ sở hữu |

### Mẫu review test

~~~text
Review ID:
Test ID:
Requirement / Business Rule ID:
Model ID / Element ID:
Model version:

Model expectation:
Precondition in test:
Input/event:
Action:
Expected result:
Invariant:
Side effects:
Evidence source:

Alignment:
- Aligned
- Partial
- Missing
- Contradictory
- Blocked

Gap/conflict:
Impact/risk:
Recommendation:
Owner:
Decision:
~~~

### Ma trận truy vết ví dụ

| Model element | Business rule | Test ID | Coverage | Evidence |
|---|---|---|---|---|
| Order state: PENDING_PAYMENT | Chỉ capture thành công mới confirm | TC-CHECKOUT-01 | Covered | Order state, payment reference |
| Payment failure branch | Declined phải release reservation | TC-CHECKOUT-03 | Covered | Reservation state, event |
| Transition SHIPPED → CANCELLED | Không được phép | TC-CHECKOUT-05 | Covered | Rejection, state unchanged |
| Refund threshold decision | Vượt ngưỡng cần approval | TC-REFUND-06 | Partial | Approval state; thiếu provider-call assertion |
| Order total invariant | Total bằng tổng line items sau điều chỉnh | — | Missing | Chưa có assertion invariant |

### Trạng thái alignment

- **Aligned:** test khớp model/rule và có bằng chứng phù hợp.
- **Partial:** chỉ kiểm tra một phần điều kiện hoặc kết quả.
- **Missing:** model element chưa có test phù hợp.
- **Contradictory:** test có precondition/expected xung đột với model/rule.
- **Blocked:** nguồn chưa rõ hoặc chưa có quyết định để xác định expected.

Không dùng trạng thái Covered chỉ vì một Test ID được điền vào ma trận.

## 19. Quy trình đối chiếu test với mô hình và quy tắc

1. **Chốt phạm vi:** xác định feature, workflow và phiên bản đang review.
2. **Thu thập nguồn:** domain/process/state/decision/data model và business rule có thẩm quyền.
3. **Lập danh sách phần tử:** entity, relation, step, state, transition, guard, decision và invariant.
4. **Chuẩn hóa test:** ghi precondition, actor, input, action, expected và evidence.
5. **Mapping:** liên kết mỗi test với model element và rule tương ứng.
6. **Đánh giá alignment:** aligned, partial, missing, contradictory hoặc blocked.
7. **Tìm gap:** kiểm tra entity, branch, transition, guard, decision, boundary và invariant chưa có test.
8. **Đánh giá bằng chứng:** xác minh assertion quan sát đúng state, response và side effect.
9. **Phân tích thay đổi:** tìm test bị ảnh hưởng khi model/rule đổi.
10. **Giải quyết mâu thuẫn:** ghi nguồn, version, owner và quyết định.
11. **Ưu tiên:** tập trung vào rule và risk có tác động cao.
12. **Cập nhật truy vết:** ghi test mới/sửa, evidence và coverage delta.

## 20. Checklist trước khi hoàn tất

- [ ] Phạm vi và phiên bản model/rule đã được chốt.
- [ ] Nguồn có thẩm quyền và owner được xác định.
- [ ] Entity và relationship quan trọng được đối chiếu.
- [ ] Fixture và precondition có thể tồn tại theo domain model.
- [ ] Process step và nhánh lỗi quan trọng có test.
- [ ] State, transition hợp lệ và transition bị cấm có coverage.
- [ ] Guard condition được kiểm tra cả true và false khi cần.
- [ ] Decision table có test cho các tổ hợp quan trọng.
- [ ] Boundary và rule precedence được kiểm tra.
- [ ] Invariant được xác minh sau thao tác.
- [ ] Response, persisted state, event và side effect nhất quán.
- [ ] Test expected không dựa vào implementation làm nguồn chuẩn duy nhất.
- [ ] Test bị ảnh hưởng bởi model change đã được rà soát.
- [ ] Mâu thuẫn giữa model, rule và test được ghi rõ.
- [ ] Không tự chọn expected khi nguồn chính thức chưa thống nhất.
- [ ] Mỗi mapping có bằng chứng thực sự phù hợp.
- [ ] Coverage gap được ưu tiên theo rủi ro.
- [ ] Requirement, model, rule, risk, test và evidence có liên kết.

## Kết luận

Đối chiếu test với mô hình và quy tắc nghiệp vụ giúp xác nhận test đang kiểm tra đúng cấu trúc dữ liệu, workflow, state transition, decision và invariant mà hệ thống phải tuân thủ. Mapping chỉ có giá trị khi precondition, input, action, expected và bằng chứng thật sự phù hợp với phần tử mô hình được liên kết. Khi phiên bản và nguồn có thẩm quyền được xác định, nhóm có thể phát hiện test thiếu, test lỗi thời và expected mâu thuẫn, sau đó ưu tiên sửa theo rủi ro và giữ traceability xuyên suốt.
