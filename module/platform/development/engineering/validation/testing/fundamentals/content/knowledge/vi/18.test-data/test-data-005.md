# Dữ liệu cho trạng thái có sẵn và chuỗi thao tác

> **Dữ liệu kiểm thử** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Nhiều phép kiểm thử không bắt đầu từ một hệ thống trống. Chúng cần tài khoản đã có lịch sử, đơn hàng đang ở một trạng thái cụ thể, tồn kho đã được giữ chỗ, phiên đăng nhập đã hết hạn hoặc một chuỗi sự kiện đã diễn ra. Dữ liệu kiểm thử vì thế phải mô tả được cả **trạng thái ban đầu** và **chuỗi thao tác tạo ra hoặc làm thay đổi trạng thái đó**. Bài học hướng dẫn thiết kế, tạo, quản lý, tái lập và làm sạch dữ liệu cho các tình huống có trạng thái và thứ tự hành động.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao dữ liệu kiểm thử cần biểu diễn trạng thái ban đầu, lịch sử và thứ tự thao tác.
2. Phân biệt dữ liệu tĩnh, fixture, dữ liệu được tạo theo kịch bản và dữ liệu phát sinh trong quá trình thực thi.
3. Mô tả trạng thái của một đối tượng kiểm thử bằng thuộc tính, quan hệ và các điều kiện liên quan.
4. Thiết kế dữ liệu cho một trạng thái có sẵn mà không phải thực hiện thủ công một chuỗi dài mỗi lần chạy test.
5. Xác định chuỗi thao tác, sự kiện, thời điểm và kết quả trung gian cần kiểm tra.
6. Chuẩn bị dữ liệu cho các luồng thành công, thất bại, hủy bỏ, thử lại và thực thi đồng thời.
7. Quản lý tính duy nhất, tính nhất quán, khả năng tái lập và vòng đời dữ liệu.
8. Chọn giữa seed data, fixture, factory, API setup, database setup và thao tác qua giao diện theo mục tiêu kiểm thử.
9. Xử lý cleanup, reset, cô lập dữ liệu và các rủi ro khi nhiều test dùng chung trạng thái.
10. Ghi nhận dữ liệu và chuỗi thao tác đủ rõ để người khác tái hiện kết quả.

## 1. Tình huống mở đầu: kiểm thử hủy một đơn hàng đã giao

Một ứng dụng thương mại điện tử có chức năng hủy đơn hàng. Tester tạo một tài khoản mới, đăng nhập và mở trang đơn hàng. Danh sách trống, vì vậy không thể kiểm tra việc hủy đơn.

Để kiểm tra, tester cần một đơn hàng có sẵn. Nhưng chỉ tạo đơn là chưa đủ. Nếu đơn đang ở trạng thái chờ thanh toán, quy tắc hủy có thể khác với đơn đã giao. Nhóm cần xác định trạng thái ban đầu và lịch sử phù hợp.

Ví dụ, một trường hợp cần kiểm tra:

1. Đơn hàng đã được thanh toán.
2. Kho đã xác nhận hàng.
3. Đơn đã được bàn giao cho đơn vị vận chuyển.
4. Trạng thái giao hàng đã chuyển thành Đã giao.
5. Người dùng gửi yêu cầu hủy.
6. Hệ thống từ chối yêu cầu theo quy tắc nghiệp vụ.

Nếu tester chỉ tạo một bản ghi đơn hàng và sửa trực tiếp trường trạng thái thành Đã giao, dữ liệu có thể thiếu lịch sử giao dịch, bản ghi vận chuyển, thời điểm hoặc quan hệ cần thiết. Giao diện có thể hiển thị đơn đã giao, nhưng dịch vụ xử lý hủy có thể dựa vào dữ liệu khác và cho kết quả không đại diện.

Đây là điểm quan trọng: **trạng thái nhìn thấy của một đối tượng và lịch sử thao tác tạo ra trạng thái đó không phải lúc nào cũng thay thế được cho nhau.**

Để kiểm thử đáng tin cậy, nhóm cần biết:

- Trạng thái ban đầu cần có là gì?
- Những thuộc tính và quan hệ nào phải nhất quán?
- Chuỗi thao tác nào tạo ra trạng thái đó?
- Có thể seed trạng thái trực tiếp hay phải đi qua luồng nghiệp vụ?
- Dữ liệu có thể tái tạo, chạy lặp và làm sạch an toàn không?

## 2. Trạng thái có sẵn và chuỗi thao tác là gì?

### 2.1. Trạng thái có sẵn (pre-existing state)

**Trạng thái có sẵn** là trạng thái của hệ thống hoặc đối tượng kiểm thử đã tồn tại trước khi test case bắt đầu thực hiện bước chính.

Ví dụ:

- Tài khoản đã được xác minh email.
- Người dùng đang đăng nhập và có phiên hợp lệ.
- Tài khoản đã bị khóa sau nhiều lần nhập sai.
- Giỏ hàng đã có ba sản phẩm.
- Đơn hàng đang chờ thanh toán.
- Đơn hàng đã được giao.
- Sản phẩm chỉ còn một đơn vị trong kho.
- Mã giảm giá đã hết hạn.
- Hồ sơ đã được phê duyệt.
- Hợp đồng đã hết hiệu lực.
- Một giao dịch đang ở trạng thái chờ đối soát.

Trạng thái này có thể được tạo bởi test case trước, dữ liệu seed, fixture, API setup, quy trình nghiệp vụ hoặc một hệ thống phụ trợ.

### 2.2. Chuỗi thao tác (action sequence)

**Chuỗi thao tác** là một dãy hành động hoặc sự kiện được thực hiện theo thứ tự, có thể làm thay đổi trạng thái của đối tượng hoặc tạo ra kết quả cần quan sát.

Ví dụ:

- Tạo tài khoản → xác minh email → đăng nhập.
- Thêm sản phẩm → áp mã → đặt hàng → thanh toán.
- Gửi yêu cầu → timeout → thử lại → nhận callback.
- Tạo đơn → giữ hàng → xác nhận thanh toán → bàn giao vận chuyển.
- Nhập sai mật khẩu nhiều lần → tài khoản bị khóa → yêu cầu mở khóa.
- Tạo phiên → hết hạn → gửi request → nhận yêu cầu đăng nhập lại.

Một chuỗi thao tác có thể bao gồm hành động của người dùng, request API, sự kiện bất đồng bộ, phản hồi từ dịch vụ ngoài hoặc thao tác của người quản trị.

### 2.3. Mối quan hệ giữa trạng thái và chuỗi thao tác

Trạng thái có thể được mô tả như kết quả của các sự kiện trước đó. Có thể biểu diễn khái quát:

~~~text
Trạng thái ban đầu
    + chuỗi hành động / sự kiện
    + quy tắc chuyển trạng thái
    = trạng thái kết quả
~~~

Ví dụ với tài khoản:

~~~mermaid
stateDiagram-v2
    [*] --> PendingVerification
    PendingVerification --> Active: Xác minh email
    Active --> Locked: Vượt giới hạn đăng nhập sai
    Locked --> Active: Mở khóa theo chính sách
    Active --> Disabled: Quản trị viên vô hiệu hóa
~~~

Nếu mục tiêu là kiểm tra hành vi khi tài khoản bị khóa, test cần có trạng thái Locked trước khi thử đăng nhập. Trạng thái này có thể được tạo bằng chuỗi nhập sai mật khẩu hoặc bằng fixture được kiểm soát. Lựa chọn phụ thuộc vào điều test cần chứng minh.

### 2.4. Trạng thái không chỉ là một trường dữ liệu

Một đơn hàng có thể có trường status = SHIPPED, nhưng trạng thái nghiệp vụ đầy đủ có thể còn phụ thuộc:

- Bản ghi thanh toán.
- Chi tiết từng dòng hàng.
- Số lượng đã giữ hoặc đã trừ khỏi kho.
- Bản ghi vận chuyển.
- Mốc thời gian.
- Người hoặc dịch vụ thực hiện chuyển trạng thái.
- Lịch sử sự kiện.
- Quan hệ với khách hàng và địa chỉ.

Nếu chỉ cập nhật một trường, dữ liệu có thể không nhất quán. Test có thể thất bại do fixture sai hoặc vượt qua sai cách nếu logic chỉ đọc trường đó. Cần hiểu đối tượng và các bất biến dữ liệu liên quan.

## 3. Phân biệt các loại dữ liệu dùng trong kịch bản có trạng thái

| Loại dữ liệu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Dữ liệu tĩnh (static data) | Dữ liệu nền ít thay đổi, được dùng chung có kiểm soát | Danh mục sản phẩm, loại tiền tệ, cấu hình thuế thử |
| Seed data | Dữ liệu được nạp vào môi trường để tạo trạng thái nền | Tài khoản mẫu, sản phẩm, vai trò, cấu hình cửa hàng |
| Fixture | Bộ dữ liệu và trạng thái được chuẩn bị cho một test hoặc nhóm test | Đơn hàng đã thanh toán cùng các dòng hàng và giao dịch |
| Factory / data builder | Cơ chế tạo dữ liệu theo tham số | Tạo tài khoản ACTIVE hoặc đơn hàng có số tiền xác định |
| Scenario data | Dữ liệu được thiết kế theo một kịch bản và chuỗi thao tác cụ thể | Mã giảm giá còn hạn, giỏ hàng đủ điều kiện và thanh toán sandbox |
| Runtime data | Dữ liệu phát sinh khi test chạy | ID đơn hàng, session token thử nghiệm, mã giao dịch |
| Historical data | Dữ liệu lịch sử cần để tái hiện trạng thái | Lịch sử đăng nhập, sự kiện thanh toán, lần giao hàng |
| Reference data | Dữ liệu tham chiếu dùng để xác định quy tắc | Mã quốc gia, trạng thái, loại tài khoản |

Các loại này có thể kết hợp. Một fixture có thể dùng seed data, gọi factory để tạo đối tượng riêng và phát sinh runtime data khi test chạy.

### 3.1. Fixture không chỉ là một tập bản ghi

Một fixture có chất lượng cần xác định:

- Đối tượng nào được tạo.
- Thuộc tính nào có giá trị cụ thể.
- Quan hệ giữa các đối tượng.
- Trạng thái và lịch sử cần thiết.
- Thời điểm hoặc mốc thời gian.
- Cách truy cập dữ liệu trong test.
- Cách dọn dữ liệu sau test.

Ví dụ fixture “đơn đã giao” có thể gồm khách hàng thử, đơn hàng, dòng hàng, giao dịch đã thanh toán, kiện hàng, mã vận đơn và các sự kiện chuyển trạng thái. Nếu thiếu một quan hệ bắt buộc, fixture có thể không hợp lệ.

### 3.2. Factory và builder giúp tạo biến thể

Thay vì sao chép một bộ dữ liệu lớn cho từng test, factory hoặc builder cho phép tạo đối tượng với các thuộc tính cần thiết.

Ví dụ mô tả:

~~~text
createCustomer(status = ACTIVE)
createOrder(customer = customer, status = PAID)
createShipment(order = order, status = DELIVERED)
~~~

Đây là ví dụ giả định về API tạo dữ liệu, không phải cú pháp của một framework cụ thể. Factory nên đặt giá trị mặc định hợp lệ, cho phép ghi đè những thuộc tính cần kiểm tra và tránh tạo ra dữ liệu ngầm khó hiểu.

## 4. Mô tả trạng thái ban đầu một cách chính xác

### 4.1. Xác định đối tượng và chủ sở hữu trạng thái

Trước khi chuẩn bị dữ liệu, xác định:

- Đối tượng chính: tài khoản, đơn hàng, giao dịch, hồ sơ hay phiên.
- Chủ sở hữu: người dùng, tổ chức, cửa hàng hoặc tenant nào.
- Đối tượng liên quan: dòng hàng, thanh toán, vận chuyển, quyền hoặc lịch sử.
- Trạng thái hiện tại và trạng thái phụ thuộc.
- Những quy tắc bất biến phải luôn đúng.

Ví dụ, một đơn hàng thuộc khách hàng A phải có các dòng hàng hợp lệ, tổng tiền khớp chi tiết, giao dịch liên quan đúng đơn và bản ghi vận chuyển tương ứng nếu trạng thái là Đã giao.

### 4.2. Xác định các thuộc tính cần có

Có thể chia thành:

- **Identity:** ID duy nhất, mã tham chiếu.
- **State:** trạng thái nghiệp vụ hiện tại.
- **Ownership:** chủ sở hữu hoặc tenant.
- **Relationship:** quan hệ tới các đối tượng khác.
- **Time:** created_at, updated_at, expires_at hoặc event time.
- **Quantity/value:** số lượng, số tiền, hạn mức.
- **Version:** phiên bản dữ liệu, schema hoặc optimistic lock.
- **History:** lịch sử sự kiện hoặc thay đổi.
- **Access:** vai trò và quyền liên quan.

Không cần điền mọi thuộc tính nếu chúng không ảnh hưởng đến phép thử. Tuy nhiên, phải xác định các thuộc tính được hệ thống dùng để quyết định hành vi.

### 4.3. Xác định bất biến dữ liệu (data invariants)

Bất biến là điều kiện phải đúng đối với dữ liệu ở một trạng thái hợp lệ.

Ví dụ:

- Tổng tiền đơn bằng tổng các dòng hàng cộng phí và trừ giảm giá theo quy tắc.
- Giao dịch PAID phải có tham chiếu thanh toán hợp lệ.
- Đơn DELIVERED phải có thông tin giao hàng phù hợp.
- Tài khoản LOCKED phải có trạng thái khóa và căn cứ theo chính sách.
- Phiên đã hết hạn không được dùng để truy cập tài nguyên được bảo vệ.
- Một mã idempotency đã xử lý không được tạo giao dịch mới khi request được gửi lại theo cùng hợp đồng.

Nếu fixture vi phạm bất biến, test có thể đang kiểm tra một trạng thái không thể xuất hiện trong sản phẩm thật. Trước khi chạy, cần xác minh dữ liệu nền là hợp lệ hoặc cố ý không hợp lệ theo mục tiêu.

### 4.4. Trạng thái hợp lệ và trạng thái bất thường

Không phải mọi trạng thái test đều phải hợp lệ. Có thể cần:

- Trạng thái hợp lệ để kiểm tra luồng bình thường.
- Trạng thái biên để kiểm tra điều kiện chuyển đổi.
- Trạng thái không nhất quán có chủ đích để kiểm tra khả năng phát hiện và phục hồi.
- Trạng thái bị gián đoạn giữa hai bước.
- Trạng thái cũ sau nâng cấp hoặc migration.

Khi tạo dữ liệu bất thường, phải ghi rõ vì sao trạng thái đó được tạo và test đang xác minh hành vi nào. Không nên vô tình dùng dữ liệu hỏng cho một test nhằm kiểm tra luồng bình thường.

## 5. Chọn cách tạo trạng thái có sẵn

Có nhiều cách chuẩn bị trạng thái. Không có một phương pháp phù hợp cho mọi cấp độ kiểm thử.

### 5.1. Tạo qua giao diện người dùng

Tester thực hiện các bước như người dùng thật để tạo trạng thái.

**Phù hợp khi:**

- Mục tiêu bao gồm hành trình người dùng.
- Cần xác nhận các bước trước đó hoạt động đúng.
- Test end-to-end hoặc acceptance.
- Trạng thái chỉ có thể tạo qua quy trình nghiệp vụ được kiểm soát.

**Ưu điểm:**

- Đi qua luồng thật.
- Có thể phát hiện vấn đề ở các bước chuẩn bị.
- Dễ liên hệ với hành vi người dùng.

**Giới hạn:**

- Tốn thời gian.
- Phụ thuộc giao diện và môi trường.
- Có thể làm test dài và dễ flaky.
- Khó tạo trạng thái hiếm hoặc rất cũ.

Nếu mục tiêu là kiểm tra riêng việc hủy đơn đã giao, không nhất thiết phải tạo lại toàn bộ lịch sử qua giao diện trong mọi lần chạy. Có thể dùng fixture đã được xác minh để giảm thời gian.

### 5.2. Tạo qua API hoặc service setup

Một API hỗ trợ test hoặc service setup có thể tạo đối tượng và trạng thái cần thiết.

**Phù hợp khi:**

- Cần tạo dữ liệu nhanh và có thể tái lập.
- Có API nội bộ được kiểm soát.
- Muốn tránh phụ thuộc giao diện trước khi chạy test chính.
- Cần tạo nhiều biến thể dữ liệu.

Cần phân biệt API sản phẩm công khai với API hỗ trợ test. API setup không nên vô tình trở thành đường tắt có quyền vượt qua quy tắc bảo mật trong production. Quyền và khả năng sử dụng phải giới hạn ở môi trường phù hợp.

### 5.3. Seed hoặc fixture qua database

Có thể nạp dữ liệu trực tiếp qua migration seed, script fixture hoặc công cụ quản lý test data.

**Phù hợp khi:**

- Cần trạng thái lịch sử hoặc dữ liệu lớn.
- Muốn tạo trạng thái trước khi test bắt đầu.
- Phép thử tập trung vào một hành vi sau trạng thái đó.
- Cần dữ liệu lặp lại ổn định trong môi trường cô lập.

**Rủi ro:**

- Bỏ qua logic nghiệp vụ tạo trạng thái.
- Tạo bản ghi không nhất quán.
- Phụ thuộc schema nội bộ.
- Gây lỗi khi schema thay đổi.
- Có thể làm sai lệch audit trail hoặc trigger.

Chỉ dùng cách này khi có cơ chế được nhóm chấp thuận, biết rõ schema và kiểm tra tính toàn vẹn. Tránh sửa trực tiếp database production hoặc dữ liệu người dùng thật.

### 5.4. Dùng factory hoặc data builder

Factory có thể đóng gói quy tắc tạo dữ liệu hợp lệ và tạo ra trạng thái phổ biến.

Ví dụ:

~~~text
customer = CustomerFactory.active()
order = OrderFactory.paid(customer)
shipment = ShipmentFactory.delivered(order)
~~~

Ưu điểm là test dễ đọc và dữ liệu nhất quán. Cần bảo đảm factory không che giấu quá nhiều hành động hoặc tạo ra quan hệ không mong muốn. Các giá trị quan trọng vẫn nên được nêu rõ trong test hoặc tên factory.

### 5.5. Tạo trạng thái bằng chuỗi thao tác

Nếu mục tiêu là xác minh quá trình chuyển trạng thái hoặc lịch sử sự kiện, hãy thực hiện chuỗi hành động thật.

Ví dụ:

~~~text
Tạo đơn
  -> thanh toán sandbox
  -> xác nhận thanh toán
  -> tạo vận đơn
  -> cập nhật giao hàng
  -> xác nhận đã giao
  -> thử yêu cầu hủy
~~~

Cách này cung cấp bằng chứng cho các chuyển đổi. Tuy nhiên, nếu test chỉ cần bắt đầu ở trạng thái Đã giao, có thể tạo fixture hợp lệ và dành một test riêng xác minh chuỗi chuyển đổi.

### 5.6. Kết hợp nhiều phương pháp

Một chiến lược phổ biến:

1. Seed dữ liệu nền và cấu hình dùng chung.
2. Dùng factory tạo đối tượng riêng cho từng test.
3. Dùng API setup để tạo trạng thái trước.
4. Thực hiện các bước chính qua giao diện hoặc API tùy mục tiêu.
5. Xác minh kết quả và cleanup dữ liệu.

Cách kết hợp giúp cân bằng tốc độ, tính đại diện và khả năng tái lập.

## 6. Thiết kế chuỗi thao tác theo mục tiêu kiểm thử

### 6.1. Xác định điểm bắt đầu và điểm kết thúc

Một chuỗi thao tác nên nêu:

- Trạng thái bắt đầu.
- Sự kiện hoặc hành động theo thứ tự.
- Điều kiện giữa các bước.
- Kết quả mong đợi sau mỗi bước quan trọng.
- Trạng thái kết thúc.
- Side effect và dữ liệu liên quan.
- Điều kiện dừng hoặc nhánh thay thế.

Ví dụ với đặt hàng:

| Bước | Hành động | Trạng thái mong đợi |
| --- | --- | --- |
| 1 | Tạo giỏ hàng | CART_OPEN |
| 2 | Thêm sản phẩm | CART_WITH_ITEMS |
| 3 | Xác nhận địa chỉ | ADDRESS_CONFIRMED |
| 4 | Tạo đơn | PENDING_PAYMENT |
| 5 | Thanh toán thành công | PAID |
| 6 | Xác nhận kho | PROCESSING |
| 7 | Bàn giao vận chuyển | SHIPPED |
| 8 | Xác nhận giao hàng | DELIVERED |

Test case có thể dừng ở bước 5 nếu mục tiêu là kiểm tra thanh toán. Không phải mọi test đều cần chạy đến cuối chuỗi.

### 6.2. Phân biệt hành động với sự kiện

Hành động thường là thao tác được một tác nhân yêu cầu, ví dụ người dùng bấm Thanh toán. Sự kiện là điều xảy ra trong hệ thống, ví dụ PaymentAuthorized hoặc ShipmentDelivered.

Một hành động có thể tạo ra một hoặc nhiều sự kiện. Một sự kiện có thể đến trễ, lặp lại hoặc đến sai thứ tự. Test cần xác định đang kiểm tra hành động gửi đi, sự kiện nhận vào hay kết quả cuối.

### 6.3. Ghi nhận thứ tự và thời điểm

Một số quy tắc phụ thuộc thời gian:

- Mã giảm giá hết hạn.
- Phiên đăng nhập hết hạn.
- Hạn thanh toán.
- Thời gian giữ hàng.
- SLA gửi thông báo.
- Thứ tự callback.
- Ngày bắt đầu và kết thúc hợp đồng.

Dữ liệu thời gian nên xác định rõ múi giờ, nguồn đồng hồ và thời điểm tương đối. Nếu có thể, dùng clock giả lập hoặc thời gian điều khiển trong test thay vì chờ đồng hồ thực. Không giả định đồng hồ client và server luôn giống nhau.

### 6.4. Kiểm tra kết quả trung gian

Không chỉ kiểm tra trạng thái cuối. Một chuỗi thao tác có thể kết thúc đúng nhưng từng bước trung gian đã sai và được sửa lại theo cách che giấu lỗi.

Ví dụ thanh toán:

1. Request được gửi.
2. Hệ thống ghi nhận PROCESSING.
3. Gateway phản hồi thành công.
4. Backend cập nhật PAID.
5. Đơn được phép chuyển sang xử lý.

Cần xác định bước nào phải quan sát để phát hiện giao dịch bị ghi nhận sớm, gửi trùng hoặc cập nhật sai thứ tự.

## 7. Dữ liệu cho các chuỗi thành công, thất bại và phục hồi

### 7.1. Luồng thành công

Dữ liệu phải thỏa điều kiện của mọi bước:

- Tài khoản đang hoạt động.
- Sản phẩm còn hàng.
- Mã giảm giá hợp lệ.
- Địa chỉ giao hàng đủ thông tin.
- Sandbox chấp nhận thanh toán.
- Dịch vụ vận chuyển phản hồi hợp lệ.

Luồng thành công là baseline để so sánh các luồng lỗi.

### 7.2. Luồng thất bại

Có thể tạo trạng thái hoặc dữ liệu để làm một bước thất bại:

- Tài khoản không đủ quyền.
- Sản phẩm hết hàng.
- Mã giảm giá hết hạn.
- Thanh toán bị từ chối.
- Dịch vụ ngoài timeout.
- Callback có chữ ký không hợp lệ.
- Phiên đã hết hạn.
- Địa chỉ không được hỗ trợ.

Khi thiết kế, xác định failure xảy ra ở bước nào, trạng thái trước đó cần giữ lại ra sao và side effect nào không được xảy ra.

### 7.3. Luồng hủy bỏ và bù trừ

Một quy trình có thể cần hủy hoặc bù trừ sau khi đã thực hiện một phần.

Ví dụ:

- Giữ hàng → thanh toán thất bại → giải phóng hàng.
- Tạo giao dịch → yêu cầu bị hủy → không tạo đơn đã thanh toán.
- Tạo đơn → phát hiện không thể giao → hủy đơn và hoàn tiền theo chính sách.
- Cập nhật một dịch vụ thành công → dịch vụ tiếp theo thất bại → chạy hành động bù trừ.

Dữ liệu cần cho phép kiểm tra cả trạng thái trước, trong và sau hành động bù trừ. Chỉ kiểm tra thông báo “đã hủy” có thể bỏ sót tồn kho hoặc giao dịch chưa được khôi phục.

### 7.4. Luồng thử lại (retry)

Để kiểm tra retry, cần xác định:

- Request đầu tiên đã được xử lý đến đâu?
- Timeout xảy ra trước hay sau khi dịch vụ tạo side effect?
- Request thứ hai có cùng idempotency key không?
- Hệ thống có trả kết quả cũ hay tạo thao tác mới?
- Có giới hạn số lần retry hoặc khoảng chờ không?
- Trạng thái cuối và số lượng side effect là gì?

Một test retry tốt cần quan sát số giao dịch, số đơn hoặc số lần gửi thông báo, không chỉ kiểm tra response HTTP.

### 7.5. Luồng bất đồng bộ và callback

Với message queue hoặc callback:

- Sự kiện có thể đến trễ.
- Sự kiện có thể bị gửi lặp.
- Thứ tự có thể khác dự kiến.
- Consumer có thể xử lý một phần rồi lỗi.
- Message có thể bị đưa vào dead-letter queue.
- Một sự kiện cũ có thể đến sau trạng thái mới hơn.

Test data cần có ID sự kiện, thời gian, phiên bản và trạng thái trước đó để kiểm tra duplicate, ordering và khả năng phục hồi.

## 8. Ví dụ test case với trạng thái có sẵn

### 8.1. Kiểm tra hủy đơn đã giao

Giả định chính sách đã được chủ sản phẩm xác nhận: đơn ở trạng thái DELIVERED không thể hủy trực tiếp; người dùng cần đi qua quy trình trả hàng riêng.

| Trường | Nội dung |
| --- | --- |
| ID | ORDER-CANCEL-DELIVERED-01 |
| Mục tiêu | Xác nhận yêu cầu hủy bị từ chối với đơn đã giao |
| Căn cứ | ORDER-CANCEL-REQ-04 |
| Tiền điều kiện | Khách hàng A sở hữu đơn ORD-TEST-001; đơn có thanh toán và vận đơn hợp lệ; trạng thái DELIVERED |
| Dữ liệu | Đơn test có ít nhất một dòng hàng; giao dịch PAID; vận đơn DELIVERED |
| Bước 1 | Đăng nhập bằng khách hàng A |
| Mong đợi 1 | Người dùng chỉ thấy đơn thuộc tài khoản A |
| Bước 2 | Mở đơn ORD-TEST-001 |
| Mong đợi 2 | Chi tiết đơn hiển thị trạng thái Đã giao |
| Bước 3 | Gửi yêu cầu hủy đơn |
| Mong đợi 3 | Hệ thống từ chối hủy theo chính sách; không đổi trạng thái đơn; không tạo hoàn tiền |
| Cleanup | Giữ fixture chuẩn hoặc xóa toàn bộ dữ liệu liên quan theo quy trình |
| Bằng chứng | ID đơn, trạng thái trước/sau, response và audit event đã làm sạch |

Nếu test cần xác minh cả chuỗi chuyển trạng thái đến DELIVERED, hãy thiết kế một test khác thực hiện các bước thanh toán và vận chuyển. Test hiện tại tập trung vào hành vi hủy khi trạng thái đã có sẵn.

### 8.2. Kiểm tra tài khoản đã bị khóa

| Trường | Nội dung |
| --- | --- |
| ID | AUTH-LOCK-02 |
| Mục tiêu | Xác nhận tài khoản LOCKED không thể tạo phiên đăng nhập |
| Tiền điều kiện | Tài khoản test tồn tại, trạng thái LOCKED, chưa có phiên hợp lệ |
| Dữ liệu | Username test; mật khẩu đúng được quản lý trong test secret |
| Bước | Mở trang đăng nhập, nhập thông tin đúng và gửi |
| Mong đợi | Đăng nhập bị từ chối theo chính sách; không tạo session; sự kiện được ghi nhận phù hợp |
| Cleanup | Reset trạng thái tài khoản theo fixture; thu hồi token/session nếu có |

Có hai cách chuẩn bị trạng thái LOCKED:

- Gọi chuỗi nhập sai mật khẩu đến ngưỡng khóa. Cách này kiểm tra cả quy tắc khóa tài khoản.
- Tạo fixture tài khoản LOCKED. Cách này tập trung vào hành vi đăng nhập khi trạng thái đã khóa.

Nếu mục tiêu là kiểm tra chức năng khóa tài khoản, dùng fixture LOCKED sẽ bỏ qua chính hành vi cần xác minh. Nếu mục tiêu chỉ là kiểm tra đăng nhập với tài khoản đã khóa, fixture có thể phù hợp hơn.

## 9. Dữ liệu cho thứ tự thao tác và chuyển trạng thái

### 9.1. Cùng hành động, khác thứ tự

Hai chuỗi có cùng tập hành động nhưng thứ tự khác nhau có thể tạo kết quả khác:

- Áp mã giảm giá → thay đổi giỏ hàng.
- Thay đổi giỏ hàng → áp mã giảm giá.

Nếu hệ thống không tính lại điều kiện sau khi giỏ thay đổi, hai chuỗi có thể cho tổng tiền không nhất quán.

Tương tự:

- Gửi thanh toán → hủy đơn.
- Hủy đơn → gửi thanh toán.

Nhóm cần xác định chuỗi nào hợp lệ, chuỗi nào phải bị từ chối và trạng thái cuối mong đợi.

### 9.2. Thiết kế dữ liệu theo trạng thái và sự kiện

Một bảng sự kiện có thể giúp mô tả lịch sử:

| Event ID | Đối tượng | Sự kiện | Thời điểm | Trạng thái sau |
| --- | --- | --- | --- | --- |
| EVT-01 | ORD-01 | OrderCreated | 09:00:00 | PENDING_PAYMENT |
| EVT-02 | ORD-01 | PaymentAuthorized | 09:00:05 | PAID |
| EVT-03 | ORD-01 | StockReserved | 09:00:06 | PROCESSING |
| EVT-04 | ORD-01 | ShipmentDispatched | 11:30:00 | SHIPPED |
| EVT-05 | ORD-01 | DeliveryConfirmed | 15:45:00 | DELIVERED |

Thời điểm và tên sự kiện chỉ là dữ liệu minh họa. Trong dự án thật, dùng schema và quy tắc sự kiện đã được xác nhận.

### 9.3. Kiểm tra sự kiện trùng và sai thứ tự

Có thể chuẩn bị các bộ dữ liệu:

- Cùng một event ID được gửi hai lần.
- Event cũ đến sau event mới.
- Thiếu một event trung gian.
- Event có timestamp sớm hơn trạng thái đã ghi.
- Hai event xung đột đến gần như đồng thời.

Expected result phụ thuộc chính sách: bỏ qua duplicate, xử lý idempotent, giữ trạng thái mới nhất, đưa vào hàng chờ điều tra hoặc yêu cầu đối soát. Không tự giả định một chính sách chung cho mọi hệ thống.

## 10. Dữ liệu thời gian và trạng thái phụ thuộc thời điểm

### 10.1. Dùng mốc thời gian có chủ đích

Ví dụ mã giảm giá hết hạn lúc 23:59:59 theo múi giờ đã xác định. Test có thể cần:

- Trước thời điểm hết hạn.
- Đúng thời điểm biên.
- Sau thời điểm hết hạn.
- Client gửi request trước nhưng server nhận sau.
- Callback đến sau khi trạng thái đã thay đổi.

Phải ghi rõ thời gian là UTC hay giờ địa phương và hệ thống lấy thời điểm nào làm căn cứ.

### 10.2. Kiểm soát đồng hồ

Nếu có thể, dùng clock abstraction hoặc cơ chế điều khiển thời gian trong môi trường test. Điều này giúp:

- Kiểm tra phiên hết hạn mà không chờ lâu.
- Tạo lịch sử ở quá khứ.
- Kiểm tra ngày chuyển tháng/năm.
- Kiểm tra múi giờ và daylight saving khi có áp dụng.
- Tái hiện sự kiện đến trễ.

Không nên thay đồng hồ hệ thống dùng chung trong môi trường mà các test khác đang chạy.

### 10.3. Tránh dữ liệu hết hạn ngoài ý muốn

Fixture chứa token, mã giảm giá hoặc phiên đăng nhập có thời hạn có thể tự hết hạn trước khi test chạy. Cần:

- Tạo dữ liệu gần thời điểm thực thi.
- Dùng thời gian điều khiển.
- Gia hạn theo chính sách test.
- Ghi thời hạn rõ.
- Tránh dùng một fixture lâu dài cho trạng thái có thời hạn ngắn.

## 11. Tính duy nhất, cô lập và thực thi song song

### 11.1. Tạo dữ liệu riêng cho từng test

Nếu nhiều test dùng cùng một tài khoản, giỏ hàng hoặc đơn hàng, chúng có thể làm thay đổi trạng thái của nhau.

Ví dụ:

- Test A hủy đơn.
- Test B đang kiểm tra cập nhật địa chỉ trên chính đơn đó.
- Test C chạy song song và xóa dữ liệu dùng chung.

Kết quả có thể flaky hoặc không tái hiện được.

Giải pháp:

- Tạo dữ liệu riêng theo test hoặc worker.
- Dùng namespace/prefix cho ID test.
- Không dùng chung đối tượng có thể thay đổi nếu không có khóa hoặc cơ chế cô lập.
- Thiết kế cleanup theo chủ sở hữu.
- Dùng fixture chỉ đọc cho dữ liệu nền thực sự ổn định.

### 11.2. Tính duy nhất và ID ổn định

Dữ liệu có thể cần:

- ID duy nhất theo lần chạy.
- Mã tham chiếu có thể truy vết.
- Correlation ID cho chuỗi request.
- Event ID cho message.
- Idempotency key cho thao tác có side effect.
- Prefix xác định suite hoặc test run.

Không nên dùng ID ngẫu nhiên mà không lưu lại. Nếu test fail, cần biết ID nào để truy vết log và dọn dữ liệu.

### 11.3. Cô lập theo tenant và quyền

Với hệ thống nhiều tenant, dữ liệu cần gắn đúng tenant. Một test kiểm tra quyền truy cập phải có ít nhất hai chủ thể khác nhau và dữ liệu phân biệt được.

Ví dụ:

- Tenant A có đơn A-01.
- Tenant B có đơn B-01.
- User A có quyền trong tenant A.
- User B có quyền trong tenant B.

Expected result có thể là User A không đọc hoặc sửa được đơn B-01. Không dùng một tài khoản quản trị có quyền toàn hệ thống để kiểm tra hành vi của user thông thường.

### 11.4. Thực thi song song

Khi suite chạy song song:

- Mỗi test cần namespace riêng.
- Không để cleanup của test này xóa dữ liệu test khác.
- Tránh dùng chung hạn mức hoặc mã chỉ được sử dụng một lần.
- Kiểm soát tranh chấp tài nguyên.
- Ghi nhận test run ID.
- Thiết kế dữ liệu cho phép xác định chủ sở hữu và thời điểm tạo.

Nếu mục tiêu chính là kiểm tra tranh chấp đồng thời, dữ liệu dùng chung có chủ đích phải được quản lý như một phần của kịch bản; không để sự chia sẻ xảy ra tình cờ.

## 12. Reset, cleanup và vòng đời dữ liệu

### 12.1. Vì sao cần cleanup?

Dữ liệu tồn dư có thể làm thay đổi kết quả lần chạy sau:

- Tài khoản đã bị khóa.
- Mã giảm giá đã được sử dụng.
- Đơn hàng đã chuyển trạng thái.
- Số lượng tồn kho đã thay đổi.
- Session hoặc token vẫn còn hiệu lực.
- Queue còn message cũ.
- File hoặc bản ghi tạm vẫn tồn tại.

Cleanup giúp test độc lập và giảm lỗi do trạng thái cũ.

### 12.2. Các chiến lược reset

| Chiến lược | Cách thực hiện | Khi phù hợp |
| --- | --- | --- |
| Transaction rollback | Chạy thao tác trong transaction và rollback sau test | Test ở lớp hỗ trợ transaction và không cần side effect ngoài transaction |
| Truncate/reset schema | Làm sạch database test rồi nạp lại seed | Môi trường cô lập, suite có quyền reset |
| Delete by test run ID | Xóa đối tượng thuộc một lần chạy | Dữ liệu liên quan nhiều dịch vụ hoặc không thể rollback |
| Snapshot restore | Khôi phục snapshot trạng thái nền | Cần trạng thái lớn, phức tạp và lặp lại |
| API cleanup | Gọi API được phép để xóa/đóng dữ liệu test | Có API quản lý dữ liệu test an toàn |
| Expiration/TTL | Dữ liệu tự hết hạn theo chính sách | Dữ liệu tạm, cache hoặc fixture có vòng đời rõ |

Không có chiến lược nào an toàn cho mọi hệ thống. Trước khi reset, xác nhận môi trường và phạm vi dữ liệu; không thực hiện xóa trên production hoặc vùng dùng chung ngoài quyền hạn.

### 12.3. Cleanup phải có thể kiểm chứng

Sau cleanup, kiểm tra:

- Đối tượng test đã được xóa hoặc về trạng thái nền.
- Quan hệ và dữ liệu phụ đã được xử lý.
- Message hoặc job còn tồn không.
- Session/token đã thu hồi chưa.
- File, cache và dữ liệu tạm có cần dọn không.
- Cleanup có vô tình ảnh hưởng dữ liệu ngoài test không.

Nếu cleanup thất bại, ghi nhận như một vấn đề test infrastructure hoặc data management. Không âm thầm bỏ qua vì nó có thể làm sai các lần chạy tiếp theo.

## 13. Lựa chọn cách chuẩn bị dữ liệu theo mục tiêu

| Mục tiêu test | Cách chuẩn bị thường phù hợp | Lý do |
| --- | --- | --- |
| Kiểm tra hành trình tạo đơn từ đầu | Thao tác qua UI/API nghiệp vụ | Cần xác minh cả chuỗi tạo trạng thái |
| Kiểm tra hủy đơn đã giao | Fixture trạng thái DELIVERED đã xác minh | Tập trung vào hành vi hủy |
| Kiểm tra logic khóa tài khoản | Chuỗi đăng nhập sai đến ngưỡng | Cần xác minh cơ chế khóa |
| Kiểm tra đăng nhập khi tài khoản đã khóa | Fixture LOCKED | Trạng thái khóa là tiền điều kiện |
| Kiểm tra sự kiện callback trùng | Event fixture hoặc message test harness | Cần điều khiển ID và thứ tự sự kiện |
| Kiểm tra migration dữ liệu | Snapshot/seed dữ liệu phiên bản cũ | Cần trạng thái lịch sử có thể tái lập |
| Kiểm tra dữ liệu lớn | Factory hoặc generator có kiểm soát | Cần số lượng và phân bố dữ liệu |
| Kiểm tra retry/idempotency | Chuỗi request với cùng key và quan sát side effect | Cần xác nhận không tạo thao tác trùng |

Quyết định cần dựa trên mục tiêu. Nếu test nhằm kiểm tra cả chuỗi tạo trạng thái, dùng fixture sẽ bỏ qua phần cần xác minh. Nếu test chỉ tập trung vào hành vi sau trạng thái, lặp lại toàn bộ chuỗi ở mọi test có thể gây tốn kém và tạo nhiễu.

## 14. Quy trình thiết kế và quản lý dữ liệu cho trạng thái và chuỗi thao tác

~~~mermaid
flowchart TD
    A["Xác định mục tiêu test"] --> B["Xác định trạng thái ban đầu"]
    B --> C["Liệt kê thuộc tính, quan hệ và bất biến"]
    C --> D["Xác định chuỗi hành động / sự kiện"]
    D --> E["Chọn cách tạo: fixture, factory, API hoặc UI"]
    E --> F["Tạo dữ liệu riêng và kiểm tra tính hợp lệ"]
    F --> G["Thực thi chuỗi và quan sát trạng thái trung gian"]
    G --> H["Xác minh kết quả cuối và bằng chứng"]
    H --> I["Cleanup / reset / lưu trạng thái cần thiết"]
    I --> J["Ghi lại phiên bản dữ liệu và khả năng tái lập"]
~~~

### Bước 1. Bắt đầu từ mục tiêu kiểm thử

Viết một câu nêu rõ hành vi cần xác minh. Ví dụ: “Người dùng không thể hủy đơn đã giao”.

### Bước 2. Xác định trạng thái ban đầu

Liệt kê trạng thái và các điều kiện cần có. Ví dụ đơn DELIVERED, thuộc khách hàng test, có giao dịch PAID và vận đơn hợp lệ.

### Bước 3. Xác định bất biến và quan hệ

Kiểm tra các bản ghi liên quan, tổng tiền, trạng thái, lịch sử và quyền. Xác định thuộc tính nào được phép thay đổi trong test.

### Bước 4. Chọn cách tạo trạng thái

Chọn fixture nếu trạng thái là tiền điều kiện; chọn chuỗi thao tác nếu quá trình chuyển trạng thái là đối tượng kiểm thử; kết hợp khi cần.

### Bước 5. Tạo và xác minh dữ liệu

Tạo ID duy nhất, lưu tham chiếu và xác minh dữ liệu thỏa điều kiện trước khi chạy test chính. Nếu setup fail, đánh dấu test bị blocked do chuẩn bị dữ liệu.

### Bước 6. Thực thi và quan sát

Chạy các hành động theo thứ tự. Ghi trạng thái trung gian khi quan trọng, response, event ID và side effect.

### Bước 7. Đối chiếu kết quả

So sánh actual result với expected result theo căn cứ. Xác minh cả trạng thái chính và các side effect liên quan.

### Bước 8. Cleanup và ghi nhận

Dọn dữ liệu theo chiến lược đã chọn, kiểm tra cleanup, lưu test run ID, fixture version, build và bằng chứng.

## 15. Ví dụ xuyên suốt: thử lại thanh toán sau timeout

### 15.1. Bối cảnh và quy tắc giả định

Một cửa hàng trực tuyến gọi cổng thanh toán. Cổng có thể xử lý giao dịch thành công nhưng phản hồi bị mất do timeout mạng.

Giả định nghiệp vụ và kỹ thuật đã được thống nhất:

- Mỗi ý định thanh toán có một idempotency key.
- Gửi lại cùng key không tạo thêm giao dịch.
- Nếu chưa biết kết quả, đơn giữ trạng thái PAYMENT_PENDING hoặc trạng thái tương đương.
- Hệ thống có thể truy vấn hoặc đối soát kết quả với cổng thanh toán.
- Chỉ khi có xác nhận hợp lệ mới chuyển đơn sang PAID.

Đây là quy tắc ví dụ. Dự án thật phải dùng hợp đồng và chính sách đã được phê duyệt.

### 15.2. Dữ liệu cần chuẩn bị

| Đối tượng | Trạng thái / thuộc tính | Mục đích |
| --- | --- | --- |
| Customer | ACTIVE | Người mua hợp lệ |
| Order | PENDING_PAYMENT | Đơn chưa được xác nhận thanh toán |
| Order line | Sản phẩm còn hàng, số lượng và giá đã biết | Kiểm tra tổng tiền |
| Payment intent | Chưa có kết quả cuối; có idempotency key | Nhận diện cùng một ý định thanh toán |
| Gateway sandbox | Có khả năng trả thành công nhưng mô phỏng mất response | Tạo tình huống timeout sau side effect |
| Event log | Có correlation ID | Theo dõi chuỗi request và callback |

### 15.3. Chuỗi thao tác

1. Tạo đơn và xác nhận trạng thái PENDING_PAYMENT.
2. Gửi yêu cầu thanh toán với key K-TEST-001.
3. Sandbox ghi nhận giao dịch thành công nhưng không trả response trong thời hạn.
4. Ứng dụng nhận timeout và hiển thị trạng thái đang xử lý hoặc thông báo theo chính sách.
5. Gửi lại yêu cầu với cùng key K-TEST-001.
6. Cổng trả lại kết quả của giao dịch đã xử lý hoặc hệ thống đối soát lấy được kết quả.
7. Backend cập nhật đơn sang PAID đúng một lần.

### 15.4. Kết quả cần kiểm tra

- Chỉ có một giao dịch thành công.
- Không tạo hai khoản thu.
- Đơn chuyển sang PAID sau khi có xác nhận hợp lệ.
- Trạng thái không bị kẹt vô thời hạn.
- Lịch sử giao dịch có thể truy vết.
- Response và thông báo không khẳng định thất bại khi kết quả chưa được xác định.
- Retry không tạo side effect trùng.

### 15.5. Biến thể dữ liệu

- Timeout trước khi gateway xử lý.
- Timeout sau khi gateway xử lý thành công.
- Callback thành công đến trước request retry.
- Callback đến sau request retry.
- Cùng key nhưng payload khác.
- Key mới được gửi cho cùng đơn.
- Callback trùng được gửi nhiều lần.

Mỗi biến thể có thể cần fixture và chuỗi sự kiện riêng. Cần xác định trạng thái cuối và số side effect mong đợi cho từng biến thể.

## 16. Ghi nhận dữ liệu để tái hiện lỗi

Một báo cáo lỗi liên quan đến trạng thái và chuỗi thao tác cần mô tả nhiều hơn một ảnh chụp màn hình.

### 16.1. Thông tin nên lưu

- Test case ID và test run ID.
- Build, môi trường và phiên bản dịch vụ.
- ID các đối tượng test đã làm sạch thông tin nhạy cảm.
- Trạng thái ban đầu.
- Fixture hoặc factory version.
- Dữ liệu đầu vào và cấu hình.
- Chuỗi thao tác theo thứ tự.
- Thời điểm và múi giờ.
- Request ID, event ID, correlation ID.
- Trạng thái trung gian và cuối.
- Expected result và actual result.
- Bằng chứng: log, trace, response, ảnh hoặc video.
- Kết quả cleanup.

### 16.2. Ví dụ báo cáo

> **Tiêu đề:** Retry thanh toán sau timeout tạo thêm giao dịch dù dùng cùng idempotency key.  
> **Tiền điều kiện:** Đơn ORD-TEST-203 ở trạng thái PENDING_PAYMENT; payment intent có key K-TEST-203.  
> **Chuỗi thao tác:** Gửi request lần đầu; sandbox xử lý thành công nhưng làm mất response; chờ client timeout; gửi lại request với cùng key.  
> **Mong đợi:** Hệ thống trả lại kết quả của giao dịch trước hoặc kết quả đối soát; chỉ một giao dịch được ghi nhận.  
> **Thực tế:** Có hai transaction reference khác nhau cùng được đánh dấu thành công.  
> **Bằng chứng:** Correlation ID, gateway transaction reference, event log và trạng thái đơn đã loại thông tin nhạy cảm.  
> **Ảnh hưởng:** Có nguy cơ thu tiền trùng.  
> **Ghi chú:** Cần xác minh sandbox và môi trường có đúng cấu hình mô phỏng timeout sau side effect không.

Báo cáo cho phép nhóm tái tạo điều kiện và phân tích chuỗi, thay vì chỉ ghi “retry lỗi”.

## 17. Những lỗi thường gặp khi quản lý dữ liệu có trạng thái

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ sửa trường status trong database | Dữ liệu liên quan và lịch sử không nhất quán | Tạo fixture hợp lệ và kiểm tra bất biến |
| Không ghi trạng thái ban đầu | Người khác không tái hiện được | Ghi tiền điều kiện và ID đối tượng |
| Dùng chung một tài khoản cho nhiều test | Test ảnh hưởng lẫn nhau | Tạo dữ liệu riêng hoặc cô lập theo run |
| Dùng chuỗi thao tác dài cho mọi test | Chạy chậm và tăng flaky | Dùng fixture cho tiền điều kiện, giữ test chuỗi riêng |
| Dùng fixture khi mục tiêu là kiểm tra chuyển trạng thái | Bỏ qua chính hành vi cần xác minh | Thực hiện chuỗi sự kiện thật |
| Không ghi thời gian và múi giờ | Lỗi hết hạn hoặc callback khó tái hiện | Kiểm soát clock và ghi timestamp rõ |
| Không kiểm tra trạng thái trung gian | Bỏ sót side effect sai trước khi trạng thái cuối đúng | Xác minh các mốc quan trọng |
| Cleanup xóa dữ liệu test khác | Gây lỗi ngẫu nhiên | Dùng owner ID hoặc test run namespace |
| Không kiểm tra cleanup | Dữ liệu cũ làm sai lần chạy sau | Xác minh reset và trạng thái nền |
| Dùng ID ngẫu nhiên không lưu | Không truy vết được log và dữ liệu | Ghi test run ID và object ID |
| Dùng dữ liệu thật nhạy cảm | Rủi ro riêng tư và bảo mật | Dùng dữ liệu giả lập hoặc ẩn danh |
| Bỏ qua duplicate hoặc thứ tự event | Không phát hiện lỗi bất đồng bộ | Thiết kế dữ liệu event trùng, trễ và sai thứ tự |

## 18. Bài thực hành: chuẩn bị dữ liệu cho quy trình trả hàng

### Bối cảnh

Một cửa hàng trực tuyến cho phép khách gửi yêu cầu trả hàng sau khi nhận hàng. Quy tắc giả định đã được xác nhận:

- Chỉ đơn đã giao mới được tạo yêu cầu trả hàng.
- Yêu cầu phải nằm trong thời hạn trả hàng được quy định.
- Mỗi dòng hàng có thể có số lượng trả không vượt số lượng đã mua.
- Yêu cầu được duyệt sẽ chuyển sang bước nhận hàng hoàn.
- Sau khi nhận và kiểm tra hàng, hệ thống xử lý hoàn tiền theo chính sách.

### Nhiệm vụ

1. Mô tả trạng thái ban đầu cần có để kiểm tra yêu cầu trả hàng được chấp nhận.
2. Liệt kê các đối tượng và quan hệ dữ liệu cần chuẩn bị.
3. Thiết kế một fixture cho đơn đã giao và một fixture cho đơn đang vận chuyển.
4. Viết chuỗi thao tác để kiểm tra luồng trả hàng thành công.
5. Thiết kế biến thể cho yêu cầu quá hạn và số lượng trả vượt số lượng đã mua.
6. Xác định cách cleanup và dữ liệu nào cần giữ lại làm bằng chứng.
7. Giải thích trường hợp nào nên dùng fixture và trường hợp nào cần chạy chuỗi thao tác thật.

### Gợi ý phân tích

**1. Trạng thái ban đầu**

- Khách hàng ACTIVE và sở hữu đơn.
- Đơn ở trạng thái DELIVERED.
- Giao dịch thanh toán hợp lệ.
- Có dòng hàng và số lượng đã mua.
- Có thời điểm giao hàng làm căn cứ tính thời hạn.
- Chưa có yêu cầu trả hàng trùng cho cùng dòng hàng hoặc đã có trạng thái theo quy tắc.

**2. Đối tượng và quan hệ**

Customer → Order → OrderLine; Order → Payment; Order → Shipment → DeliveryEvent; OrderLine → ReturnRequest → ReturnItem; ReturnRequest → Refund.

Các quan hệ cụ thể cần theo schema thực tế.

**3. Fixture**

- Fixture A: đơn DELIVERED, giao trong thời hạn, một dòng hàng số lượng 2, chưa trả.
- Fixture B: đơn SHIPPED, chưa có DeliveryEvent xác nhận giao.

**4. Chuỗi thành công**

Tạo yêu cầu trả hàng → xác nhận số lượng và lý do → gửi yêu cầu → nhân viên duyệt → ghi nhận nhận hàng hoàn → kiểm tra hàng → xử lý hoàn tiền → xác nhận trạng thái cuối.

Sau mỗi bước quan trọng, kiểm tra trạng thái và dữ liệu liên quan.

**5. Biến thể**

- Đơn giao quá thời hạn: yêu cầu bị từ chối theo chính sách.
- Số lượng trả lớn hơn số lượng đã mua: hệ thống từ chối.
- Đơn chưa giao: không cho tạo yêu cầu trả.
- Gửi yêu cầu lặp: không tạo hai yêu cầu nếu chính sách quy định idempotency.
- Một phần dòng hàng đã trả: số lượng còn được phép trả phải được tính đúng.

**6. Cleanup và bằng chứng**

Dùng ID theo test run; dọn yêu cầu, hoàn tiền giả lập và fixture nếu không cần giữ. Lưu trạng thái trước/sau, event ID, mã yêu cầu và kết quả xử lý đã làm sạch dữ liệu nhạy cảm.

**7. Lựa chọn phương pháp**

Dùng fixture để kiểm tra riêng việc từ chối đơn chưa giao hoặc đã quá hạn. Dùng chuỗi thao tác thật khi mục tiêu là xác minh quá trình duyệt, nhận hàng, kiểm tra và hoàn tiền.

## 19. Tự kiểm tra kiến thức

**Câu 1.** Trạng thái có sẵn là gì?

**Đáp án:** Là trạng thái của hệ thống hoặc đối tượng đã tồn tại trước khi test case bắt đầu bước chính, chẳng hạn tài khoản bị khóa hoặc đơn đã giao.

**Câu 2.** Chuỗi thao tác khác trạng thái có sẵn thế nào?

**Đáp án:** Chuỗi thao tác là dãy hành động hoặc sự kiện làm thay đổi trạng thái; trạng thái có sẵn là điểm bắt đầu hoặc trạng thái đã được chuẩn bị trước khi test chính thực thi.

**Câu 3.** Khi nào nên dùng fixture thay cho việc chạy toàn bộ chuỗi thao tác?

**Đáp án:** Khi trạng thái trước đó chỉ là tiền điều kiện và mục tiêu test tập trung vào hành vi sau trạng thái đó. Fixture cần hợp lệ và có thể tái lập.

**Câu 4.** Khi nào không nên dùng fixture?

**Đáp án:** Khi mục tiêu chính là kiểm tra quá trình chuyển trạng thái, thứ tự sự kiện, side effect hoặc quy tắc tạo trạng thái. Dùng fixture sẽ bỏ qua hành vi cần xác minh.

**Câu 5.** Vì sao chỉ cập nhật trường status trong database có thể không đủ?

**Đáp án:** Vì trạng thái có thể phụ thuộc quan hệ, lịch sử, giao dịch, thời điểm và các bất biến dữ liệu khác. Sửa một trường có thể tạo dữ liệu không hợp lệ.

**Câu 6.** Test retry cần kiểm tra điều gì ngoài response?

**Đáp án:** Cần kiểm tra số side effect, giao dịch, đơn hàng hoặc thông báo được tạo, trạng thái cuối và khả năng xử lý duplicate theo hợp đồng.

**Câu 7.** Tại sao mỗi test nên có dữ liệu riêng khi chạy song song?

**Đáp án:** Để tránh test thay đổi hoặc xóa dữ liệu của nhau, giảm flaky và giúp kết quả có thể tái hiện.

**Câu 8.** Cleanup thất bại có thể ảnh hưởng gì?

**Đáp án:** Dữ liệu tồn dư có thể thay đổi tiền điều kiện của lần chạy sau, gây kết quả sai hoặc làm hỏng dữ liệu của test khác.

## 20. Tổng kết

Dữ liệu cho trạng thái có sẵn và chuỗi thao tác cần mô tả được cả **điểm bắt đầu**, **lịch sử cần thiết** và **cách trạng thái thay đổi**:

- Trạng thái có sẵn là tiền điều kiện của phép thử; chuỗi thao tác là các hành động/sự kiện tạo hoặc thay đổi trạng thái.
- Fixture, seed data, factory, API setup và thao tác qua UI là những cách chuẩn bị dữ liệu với ưu điểm và giới hạn khác nhau.
- Trạng thái hợp lệ cần có thuộc tính, quan hệ, thời gian và bất biến nhất quán.
- Khi mục tiêu là kiểm tra trạng thái sau cùng, fixture có thể giúp test nhanh và tập trung. Khi mục tiêu là kiểm tra quá trình chuyển đổi, phải thực hiện chuỗi thao tác phù hợp.
- Chuỗi thao tác cần kiểm soát thứ tự, thời điểm, sự kiện trùng, sự kiện trễ, retry và kết quả trung gian.
- Dữ liệu cần có ID duy nhất, namespace theo test run, cô lập khi chạy song song và có cleanup an toàn.
- Test result cần lưu trạng thái ban đầu, fixture version, dữ liệu, chuỗi thao tác, môi trường, bằng chứng và trạng thái sau cùng.
- Cleanup phải được xác minh; dữ liệu test không được ảnh hưởng người dùng hoặc môi trường ngoài phạm vi được phép.
- Báo cáo cần đủ chi tiết để tái hiện, đồng thời bảo vệ secret và dữ liệu nhạy cảm.

**Nguyên tắc thực hành:** trước khi chuẩn bị dữ liệu, hãy xác định test đang cần một trạng thái làm tiền điều kiện hay cần kiểm chứng chính chuỗi thao tác tạo ra trạng thái đó. Chọn đúng cách chuẩn bị, giữ dữ liệu nhất quán và ghi lại lịch sử cần thiết sẽ giúp test ổn định, tái hiện được và cung cấp bằng chứng đáng tin cậy.
