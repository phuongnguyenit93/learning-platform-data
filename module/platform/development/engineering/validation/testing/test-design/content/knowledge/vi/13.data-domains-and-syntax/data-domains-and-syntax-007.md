# Ràng buộc liên trường và quan hệ tổng thể của dữ liệu

Một trường dữ liệu có thể hợp lệ khi được kiểm tra riêng nhưng toàn bộ bản ghi vẫn không hợp lệ vì các trường không nhất quán với nhau. Ví dụ, ngày kết thúc sớm hơn ngày bắt đầu, số lượng âm nhưng tổng tiền vẫn dương, phương thức thanh toán là chuyển khoản nhưng lại thiếu thông tin tài khoản nhận, hoặc địa chỉ giao hàng thuộc một quốc gia trong khi mã bưu chính được nhập theo định dạng của quốc gia khác. Các lỗi này không thể phát hiện đầy đủ nếu chỉ kiểm tra từng trường độc lập.

**Ràng buộc liên trường (cross-field constraints)** quy định mối quan hệ giữa hai hoặc nhiều trường trong cùng một bản ghi hoặc giữa các đối tượng liên quan. **Quan hệ tổng thể của dữ liệu (data relationships)** mô tả cách nhiều bản ghi, thực thể và tập hợp phải liên kết để tạo thành một trạng thái nghiệp vụ nhất quán. Thiết kế kiểm thử cần xác minh cả giá trị của từng trường, mối quan hệ giữa các trường và tính toàn vẹn của dữ liệu trên toàn bộ giao dịch.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, chủ đề này giúp chuyển các quy tắc dữ liệu thành test case có điều kiện, dữ liệu đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Người thiết kế cần nhận diện ràng buộc bắt buộc, điều kiện phụ thuộc, quan hệ cha-con, tính duy nhất, số lượng phần tử, quy tắc tổng hợp, thời gian và trạng thái. Một test case tốt phải kiểm tra được cả trường hợp dữ liệu hợp lệ, dữ liệu mâu thuẫn và tác dụng phụ khi hệ thống từ chối.

## 1. Vì sao kiểm tra từng trường là chưa đủ?

Kiểm tra từng trường thường xác minh kiểu dữ liệu, định dạng, độ dài, miền giá trị hoặc tính bắt buộc. Những kiểm tra này cần thiết nhưng không chứng minh rằng các trường kết hợp với nhau tạo thành một dữ liệu hợp lệ.

Ví dụ một biểu mẫu đặt lịch có hai trường:

- startDate: ngày bắt đầu.
- endDate: ngày kết thúc.

Cả hai trường đều có thể là ngày hợp lệ theo lịch. Tuy nhiên, nếu endDate đứng trước startDate thì khoảng thời gian không hợp lệ. Đây là ràng buộc giữa hai trường.

Một số ví dụ khác:

| Trường hoặc đối tượng | Kiểm tra riêng | Ràng buộc tổng thể cần kiểm tra |
|---|---|---|
| startDate, endDate | Mỗi giá trị là ngày hợp lệ | endDate không sớm hơn startDate |
| quantity, unitPrice, total | Mỗi giá trị có kiểu số hợp lệ | total khớp phép tính quantity × unitPrice theo quy tắc làm tròn |
| paymentMethod, bankAccount | Mỗi trường đúng định dạng | bankAccount bắt buộc khi paymentMethod là chuyển khoản |
| country, postalCode | Mỗi trường không rỗng | postalCode phù hợp quy tắc của country |
| order, orderItems | Mỗi bản ghi tồn tại | Đơn hàng phải có số dòng hàng tối thiểu và mỗi dòng thuộc đúng đơn |
| customerId, addressId | Hai mã định danh tồn tại | Địa chỉ phải thuộc khách hàng đang tạo đơn |
| startTime, endTime, timeZone | Mỗi giá trị có thể phân tích | Khoảng thời gian hợp lệ khi diễn giải trong múi giờ đã xác định |
| status, approvedBy | Mỗi trường thuộc miền cho phép | Đơn ở trạng thái APPROVED phải có thông tin phê duyệt hợp lệ |

Một test chỉ gửi startDate và endDate hợp lệ về định dạng nhưng đảo thứ tự sẽ phát hiện lỗi mà kiểm tra từng trường không thấy.

### 1.1. Ba cấp độ kiểm tra dữ liệu

Có thể chia kiểm tra dữ liệu thành ba cấp độ để tránh bỏ sót:

1. **Cấp trường (field-level):** kiểu, định dạng, độ dài, miền giá trị, null và tính bắt buộc.
2. **Cấp bản ghi (record-level):** quan hệ giữa các trường trong cùng đối tượng, chẳng hạn ngày bắt đầu và kết thúc hoặc tổng tiền và các thành phần.
3. **Cấp quan hệ và giao dịch (relationship/transaction-level):** quan hệ giữa nhiều bản ghi, số lượng phần tử, tính duy nhất, quyền sở hữu, toàn vẹn tham chiếu và cập nhật đồng bộ.

Các cấp độ có thể được kiểm tra ở nhiều lớp của hệ thống. API có thể kiểm tra điều kiện đầu vào, domain service kiểm tra quy tắc nghiệp vụ và cơ sở dữ liệu bảo vệ các ràng buộc toàn vẹn. Test cần xác định lớp chịu trách nhiệm và nguồn bằng chứng phù hợp.

### 1.2. Phân biệt lỗi cú pháp và lỗi ngữ nghĩa

- **Lỗi cú pháp (syntax error):** giá trị không thể phân tích theo định dạng hoặc cấu trúc yêu cầu. Ví dụ ngày là chuỗi không có định dạng hợp lệ.
- **Lỗi ngữ nghĩa (semantic error):** giá trị riêng lẻ có thể phân tích nhưng mâu thuẫn với quy tắc hoặc dữ liệu liên quan. Ví dụ ngày kết thúc trước ngày bắt đầu.
- **Lỗi quan hệ (relationship error):** các bản ghi tồn tại nhưng liên kết không đúng. Ví dụ địa chỉ tồn tại nhưng thuộc khách hàng khác.
- **Lỗi toàn vẹn (integrity error):** thao tác làm vi phạm ràng buộc của tập dữ liệu hoặc giao dịch. Ví dụ tạo hai bản ghi có cùng khóa nghiệp vụ duy nhất.

Phân biệt các loại lỗi giúp chọn test data và expected result chính xác. Không nên dùng một thông báo chung cho mọi lỗi nếu hợp đồng yêu cầu chỉ rõ trường hoặc quan hệ gây lỗi.

## 2. Phân loại ràng buộc liên trường

Ràng buộc có thể được mô tả bằng quan hệ logic, phép tính, điều kiện phụ thuộc hoặc quy tắc giữa các trạng thái.

### 2.1. Ràng buộc so sánh

Ràng buộc so sánh xác định thứ tự hoặc quan hệ giữa các giá trị:

- endDate phải lớn hơn hoặc bằng startDate.
- minQuantity không được lớn hơn maxQuantity.
- discountAmount không vượt quá eligibleAmount.
- ngày giao dự kiến không sớm hơn ngày đặt.
- thời điểm kết thúc phiên không trước thời điểm bắt đầu phiên.

Ví dụ:

| Điều kiện | Hợp lệ | Không hợp lệ |
|---|---|---|
| startDate ≤ endDate | 10/05 đến 12/05 | 12/05 đến 10/05 |
| min ≤ max | 1 và 10 | 10 và 1 |
| paidAmount ≤ orderTotal | 700.000 và 700.000 | 750.000 và 700.000 |
| discount ≤ discountCap | 50.000 và 100.000 | 120.000 và 100.000 |

Cần xác định có cho phép bằng nhau không. “Không sớm hơn” bao gồm trường hợp bằng nhau; “muộn hơn” thì không.

### 2.2. Ràng buộc phụ thuộc có điều kiện

Một trường chỉ bắt buộc hoặc chỉ được phép có giá trị khi trường khác nhận một giá trị nhất định.

Ví dụ:

- Nếu paymentMethod = BANK_TRANSFER thì bankAccount hoặc bankReference phải có.
- Nếu customerType = BUSINESS thì taxCode bắt buộc.
- Nếu deliveryMethod = PICKUP thì shippingAddress không bắt buộc.
- Nếu invoiceRequired = true thì invoiceName và invoiceAddress phải hợp lệ.
- Nếu accountType = COMPANY thì companyName không được để trống.

Bảng ví dụ:

| Điều kiện | Trường phụ thuộc | Quy tắc |
|---|---|---|
| paymentMethod = BANK_TRANSFER | bankReference | Bắt buộc |
| paymentMethod = CASH | bankReference | Không cần; xử lý theo chính sách trường |
| customerType = BUSINESS | taxCode | Bắt buộc và đúng định dạng |
| customerType = PERSONAL | taxCode | Không bắt buộc |
| deliveryMethod = PICKUP | shippingAddress | Không yêu cầu địa chỉ giao |
| deliveryMethod = DELIVERY | shippingAddress | Bắt buộc và thuộc khách hàng |

Không nên mặc định trường không áp dụng phải là null nếu hợp đồng cho phép bỏ trường hoặc lưu giá trị rỗng. Cần xác định rõ sự khác biệt giữa không có trường, null, chuỗi rỗng và giá trị mặc định.

### 2.3. Ràng buộc loại trừ lẫn nhau

Một số trường không được cùng có giá trị hoặc chỉ một lựa chọn được phép xuất hiện.

Ví dụ:

- Chọn pickup thì không được đồng thời chọn delivery.
- Chỉ một trong email hoặc số điện thoại được dùng làm định danh đăng nhập chính nếu chính sách yêu cầu đúng một.
- Một yêu cầu không thể vừa ở trạng thái APPROVED vừa REJECTED.
- Một bản ghi không thể đồng thời khai báo discountType = PERCENT và discountType = FIXED_AMOUNT nếu mô hình chỉ cho phép một loại.

Có thể mô tả bằng các quy tắc:

- Exactly one: đúng một lựa chọn được bật.
- At most one: tối đa một lựa chọn được bật.
- At least one: ít nhất một lựa chọn được bật.
- Mutually exclusive: các lựa chọn loại trừ nhau.
- Required together: các trường phải cùng có hoặc cùng vắng mặt.

Các quy tắc này thường cần test tổ hợp thay vì test từng trường.

### 2.4. Ràng buộc đồng xuất hiện

Một nhóm trường phải cùng được cung cấp hoặc cùng vắng mặt. Ví dụ, nếu nhập mã quốc gia của số điện thoại thì phải có số điện thoại; nếu nhập thông tin người nhận thay thế thì cần cả tên và số liên hệ.

| Nhóm trường | Quy tắc đồng xuất hiện |
|---|---|
| recipientName, recipientPhone | Cả hai cùng có khi dùng người nhận thay thế |
| bankName, bankAccountNumber | Cả hai cùng có khi chọn thanh toán bằng tài khoản |
| latitude, longitude | Phải cùng có hoặc cùng vắng mặt |
| startDate, endDate | Cả hai bắt buộc khi tạo khoảng thời gian |
| taxCode, companyName | Cùng bắt buộc khi hóa đơn cho doanh nghiệp |

Cần kiểm tra từng tổ hợp: cả hai có, cả hai thiếu, chỉ trường thứ nhất có, chỉ trường thứ hai có. Đây là một dạng bảng quyết định nhỏ.

### 2.5. Ràng buộc tính toán và tổng hợp

Các trường có thể liên hệ qua công thức:

- lineTotal = quantity × unitPrice − lineDiscount.
- orderTotal = tổng lineTotal + shippingFee + tax − orderDiscount.
- remainingAmount = invoiceAmount − paidAmount.
- availableQuantity = onHandQuantity − reservedQuantity.
- allocatedBudget = tổng ngân sách đã phân bổ không vượt budgetLimit.

Khi kiểm thử, phải xác định nguồn giá trị có thẩm quyền. Nếu total do máy chủ tính, test nên kiểm tra máy chủ không tin total do client gửi. Nếu total được lưu để tối ưu truy vấn, test cần xác minh nó được cập nhật nhất quán với các dòng chi tiết.

### 2.6. Ràng buộc theo trạng thái

Trường được phép cập nhật có thể phụ thuộc trạng thái hiện tại:

- Chỉ sửa địa chỉ giao khi đơn còn ở PENDING_PAYMENT hoặc trạng thái được cho phép.
- approvedBy chỉ được gán khi trạng thái chuyển sang APPROVED.
- shippedAt chỉ có giá trị khi đơn đã bàn giao cho vận chuyển.
- cancelledAt phải có khi đơn ở CANCELLED theo mô hình dữ liệu.
- paymentCompletedAt phải có khi paymentStatus = SUCCEEDED.

Cần phân biệt trường bắt buộc ở trạng thái hiện tại với trường có thể chưa xuất hiện ở trạng thái trước đó. Một bản ghi đang xử lý dở có thể hợp lệ dù một số trường chưa được điền.

## 3. Phân loại quan hệ giữa các bản ghi và thực thể

Ràng buộc liên trường thường nằm trong một bản ghi; quan hệ tổng thể mở rộng sang nhiều bản ghi. Các quan hệ cần kiểm thử gồm tham chiếu, số lượng, tính duy nhất, quyền sở hữu và tính nhất quán giữa các thực thể.

### 3.1. Quan hệ một-một, một-nhiều và nhiều-nhiều

| Loại quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| Một-một (1:1) | Một bản ghi liên kết tối đa hoặc đúng một bản ghi khác | Một tài khoản có một hồ sơ mở rộng |
| Một-nhiều (1:N) | Một bản ghi cha có nhiều bản ghi con | Một đơn hàng có nhiều dòng hàng |
| Nhiều-nhiều (N:M) | Nhiều bản ghi ở hai phía có thể liên kết với nhau | Người dùng tham gia nhiều nhóm và mỗi nhóm có nhiều người dùng |

Quan hệ phải được hiểu theo nghiệp vụ, không chỉ dựa trên cấu trúc bảng. Ví dụ, một đơn có nhiều dòng hàng, nhưng mỗi dòng hàng chỉ thuộc một đơn. Một sản phẩm có thể xuất hiện trong nhiều dòng hàng thuộc các đơn khác nhau.

### 3.2. Khóa chính và khóa ngoại

- **Khóa chính (primary key):** định danh duy nhất một bản ghi.
- **Khóa ngoại (foreign key):** tham chiếu đến bản ghi có liên quan.
- **Ràng buộc duy nhất (unique constraint):** ngăn các giá trị hoặc tổ hợp giá trị trùng theo phạm vi xác định.

Các test cần kiểm tra:

- Tham chiếu đến bản ghi tồn tại được chấp nhận.
- Tham chiếu đến bản ghi không tồn tại bị từ chối hoặc xử lý theo quy tắc.
- Xóa bản ghi cha có hành vi đúng: cascade, restrict, set null hoặc soft delete theo chính sách.
- Không tạo trùng khóa nghiệp vụ.
- Quan hệ giữa bản ghi con và cha không thể bị chuyển sang đối tượng khác trái quyền.

### 3.3. Quyền sở hữu và phạm vi tenant

Một bản ghi có thể tồn tại nhưng không thuộc người dùng hoặc tổ chức đang thực hiện thao tác. Đây là ràng buộc quan hệ quan trọng.

Ví dụ, khách hàng CUS-A gửi orderId của khách hàng CUS-B. Cả hai ID đều tồn tại, nhưng quan hệ sở hữu không đúng. Hệ thống phải từ chối theo chính sách truy cập và không làm lộ dữ liệu của CUS-B.

Test cần phân biệt:

- ID không tồn tại.
- ID tồn tại nhưng thuộc người dùng khác.
- ID thuộc cùng tenant nhưng ngoài phạm vi quyền.
- ID thuộc tenant khác.
- ID thuộc đúng người dùng và đúng phạm vi.

Các trường hợp này có thể có mã phản hồi khác nhau theo hợp đồng, nhưng đều cần kiểm tra rằng dữ liệu không bị đọc hoặc thay đổi trái phép.

### 3.4. Cardinality và số lượng phần tử

Quan hệ tập hợp thường có giới hạn số lượng:

- Đơn hàng phải có ít nhất một dòng hàng.
- Một giỏ hàng có tối đa N dòng hàng.
- Một tài khoản có tối đa một hồ sơ đang hoạt động.
- Một phiếu phê duyệt cần ít nhất một người phê duyệt.
- Một nhóm phải có ít nhất một quản trị viên.

Các giới hạn này cần được kiểm tra ở ba vùng: dưới mức tối thiểu, đúng mức tối thiểu và trên mức tối thiểu; tương tự cho giới hạn tối đa. Nếu số lượng phụ thuộc cấu hình hoặc vai trò, phải ghi cấu hình hiệu lực trong test.

### 3.5. Quan hệ nhiều-nhiều và bản ghi liên kết

Với quan hệ nhiều-nhiều, thường có bảng hoặc thực thể liên kết. Ví dụ user-group:

- Một user có thể thuộc nhiều group.
- Một group có thể có nhiều user.
- Cặp userId và groupId không được trùng nếu quan hệ chỉ được ghi một lần.
- Người dùng chỉ được thêm vào group khi có quyền.
- Xóa thành viên không được xóa user hoặc group gốc.

Test cần kiểm tra cả bản ghi liên kết và hai phía của quan hệ. Một API có thể trả thành công nhưng tạo bản ghi liên kết trùng hoặc không cập nhật số lượng thành viên.

## 4. Mô hình hóa phụ thuộc dữ liệu

Trước khi viết test case, hãy biểu diễn các trường và thực thể có quan hệ. Một đồ thị phụ thuộc giúp tìm điểm cần kiểm tra và thứ tự chuẩn bị dữ liệu.

### 4.1. Đồ thị phụ thuộc giữa các trường

Ví dụ tạo hóa đơn:

~~~mermaid
flowchart TD
    TYPE["customerType"] --> TAX["taxCode required?"]
    TYPE --> NAME["companyName required?"]
    METHOD["paymentMethod"] --> BANK["bankReference required?"]
    INVOICE["invoiceRequired"] --> INAME["invoiceName required?"]
    INVOICE --> IADDR["invoiceAddress required?"]
    START["startDate"] --> END["endDate >= startDate"]
    QTY["quantity"] --> TOTAL["lineTotal calculation"]
    PRICE["unitPrice"] --> TOTAL
    DISC["discount"] --> TOTAL
~~~

Mũi tên biểu thị phụ thuộc logic, không nhất thiết là luồng dữ liệu một chiều. Ví dụ, thay đổi paymentMethod có thể làm thay đổi việc bankReference có bắt buộc hay không. Thay đổi quantity, unitPrice hoặc discount có thể làm thay đổi lineTotal.

### 4.2. Đồ thị quan hệ giữa thực thể

Ví dụ đơn hàng:

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ADDRESS : owns
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    ORDER ||--o{ PAYMENT : has
    ORDER ||--o{ SHIPMENT : has
    WAREHOUSE ||--o{ INVENTORY : stores
    PRODUCT ||--o{ INVENTORY : stocked_as
~~~

Sơ đồ cho biết các quan hệ cơ bản cần được xác minh. Cardinality thực tế có thể khác: một đơn có thể có nhiều lần thanh toán thử, nhiều kiện giao hoặc nhiều kho cung ứng. Phải dùng mô hình đã được xác nhận của hệ thống.

### 4.3. Xác định thứ tự tạo dữ liệu

Khi dữ liệu có quan hệ cha-con, setup thường cần tạo dữ liệu theo thứ tự:

1. Tạo tenant hoặc tổ chức.
2. Tạo khách hàng thuộc tenant.
3. Tạo địa chỉ thuộc khách hàng.
4. Tạo sản phẩm và kho.
5. Tạo tồn kho cho sản phẩm tại kho.
6. Tạo đơn thuộc khách hàng.
7. Tạo dòng hàng tham chiếu sản phẩm.
8. Tạo giao dịch hoặc vận đơn nếu test cần.

Khi teardown, thứ tự có thể đảo ngược tùy ràng buộc tham chiếu. Nếu dùng soft delete hoặc lịch sử giao dịch, cần thực hiện cleanup qua API hoặc fixture manager thay vì xóa trực tiếp dữ liệu mà hệ thống cần giữ.

## 5. Xây dựng bảng ràng buộc dữ liệu

Một bảng ràng buộc giúp chuyển quy tắc tự nhiên thành điều kiện kiểm tra có thể truy vết.

| Constraint ID | Phạm vi | Điều kiện | Kết quả khi vi phạm |
|---|---|---|---|
| CON-01 | Date range | endDate >= startDate | Từ chối và chỉ rõ khoảng ngày không hợp lệ |
| CON-02 | Payment | BANK_TRANSFER yêu cầu bankReference | Từ chối nếu thiếu tham chiếu |
| CON-03 | Invoice | invoiceRequired = true yêu cầu invoiceName và invoiceAddress | Từ chối nếu thiếu một trường bắt buộc |
| CON-04 | Order | Một đơn có ít nhất một orderItem | Không tạo đơn rỗng |
| CON-05 | Ownership | address.customerId = order.customerId | Từ chối địa chỉ thuộc khách khác |
| CON-06 | Amount | orderTotal khớp các thành phần tính tiền | Máy chủ tính lại hoặc từ chối theo hợp đồng |
| CON-07 | Uniqueness | Một transactionReference chỉ được ghi nhận một lần | Từ chối hoặc trả kết quả idempotent |
| CON-08 | Inventory | reservedQuantity không vượt onHandQuantity | Không tạo reservation vượt tồn kho |
| CON-09 | State | shippedAt chỉ có khi đơn đã SHIPPED hoặc trạng thái phù hợp | Từ chối cập nhật mâu thuẫn |
| CON-10 | Cardinality | Mỗi hồ sơ chỉ có một bản ghi đang hoạt động | Từ chối tạo bản ghi hoạt động trùng |

Bảng nên bổ sung nguồn quy tắc, chủ sở hữu, mức rủi ro và test case xác minh trong tài liệu dự án. Nếu quy tắc chưa rõ, ghi trạng thái cần xác nhận thay vì tự gán kết quả.

## 6. Thiết kế test cho ràng buộc phụ thuộc có điều kiện

Các trường phụ thuộc tạo ra nhiều tổ hợp. Bảng quyết định là cách hiệu quả để xác định những tổ hợp cần kiểm tra.

Giả sử biểu mẫu thanh toán có hai phương thức:

- BANK_TRANSFER: yêu cầu bankReference.
- CASH: không yêu cầu bankReference.

### 6.1. Bảng quyết định

| Điều kiện / hành động | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| paymentMethod | BANK_TRANSFER | BANK_TRANSFER | CASH | CASH |
| bankReference có giá trị? | Có | Không | Có | Không |
| **Chấp nhận yêu cầu** | X |  | X | X |
| **Từ chối vì thiếu bankReference** |  | X |  |  |

R1 kiểm tra phương thức chuyển khoản có tham chiếu. R2 kiểm tra trường bắt buộc bị thiếu. R3 và R4 xác minh trường này không bắt buộc với tiền mặt; nếu trường được cung cấp trong trường hợp CASH, hệ thống phải xử lý theo hợp đồng, ví dụ bỏ qua hoặc từ chối trường không áp dụng.

### 6.2. Test case minh họa

| Test ID | paymentMethod | bankReference | Kết quả |
|---|---|---|---|
| TC-PAY-01 | BANK_TRANSFER | Có giá trị hợp lệ | Chấp nhận |
| TC-PAY-02 | BANK_TRANSFER | Thiếu | Từ chối và chỉ rõ trường bắt buộc |
| TC-PAY-03 | CASH | Thiếu | Chấp nhận |
| TC-PAY-04 | CASH | Có giá trị | Theo chính sách trường không áp dụng đã xác nhận |
| TC-PAY-05 | Không hỗ trợ | Có giá trị | Từ chối phương thức không hợp lệ |

Cần kiểm tra null, trường bị bỏ qua và chuỗi rỗng riêng nếu API phân biệt chúng. Không giả định chúng có cùng ý nghĩa.

## 7. Thiết kế test cho ràng buộc tính toán và tổng hợp

Các phép tính liên trường thường gây lỗi do làm tròn, thứ tự áp dụng giảm giá, kiểu số, độ chính xác hoặc việc tin dữ liệu từ client.

### 7.1. Xác định công thức có thẩm quyền

Giả sử một dòng hàng được tính:

\[
\text{lineTotal} =
(\text{quantity} \times \text{unitPrice}) - \text{lineDiscount}
\]

Và đơn hàng:

\[
\text{orderTotal} =
\sum \text{lineTotal} + \text{shippingFee} + \text{tax} - \text{orderDiscount}
\]

Cần làm rõ:

- quantity có phải số nguyên dương không?
- unitPrice được lấy từ client hay catalog?
- lineDiscount có vượt giá trị trước giảm không?
- Làm tròn ở từng dòng hay chỉ ở tổng đơn?
- Thuế được tính trước hay sau giảm giá?
- Phí vận chuyển có thuộc cơ sở tính thuế không?
- Tiền được lưu theo đơn vị nhỏ nhất nào?
- orderTotal do server tính hay client gửi lên chỉ để tham khảo?

Không có một thứ tự tính đúng cho mọi nghiệp vụ. Test oracle phải dựa vào công thức được phê duyệt.

### 7.2. Ví dụ dữ liệu và kết quả

Giả sử:

- quantity = 2.
- unitPrice = 100.000 đồng.
- lineDiscount = 10.000 đồng.
- shippingFee = 20.000 đồng.
- tax = 0.
- orderDiscount = 5.000 đồng.

Khi đó:

- Giá trị trước giảm của dòng hàng là 200.000 đồng.
- lineTotal là 190.000 đồng.
- orderTotal là 205.000 đồng.

Test cần xác minh cả giá trị tính toán và các bất biến:

- lineDiscount không âm và không lớn hơn giá trị được phép giảm.
- orderDiscount không làm tổng tiền âm.
- Tổng đơn khớp các thành phần.
- Client không thể gửi orderTotal thấp hơn rồi khiến máy chủ ghi nhận sai.
- Thay đổi quantity hoặc giá làm tổng được tính lại.
- Từ chối dữ liệu không hợp lệ không để lại đơn hoặc giao dịch một phần.

### 7.3. Kiểm tra biên và sai số làm tròn

Với công thức có nhiều thành phần, kiểm tra:

- Giá trị bằng 0 nếu quy tắc cho phép.
- Giá trị nhỏ nhất và lớn nhất của quantity.
- Discount bằng 0, bằng mức tối đa và vượt mức tối đa.
- Tổng tiền đúng ngưỡng thuế hoặc miễn phí vận chuyển.
- Phép nhân tạo ra phần thập phân.
- Nhiều dòng hàng có sai số làm tròn cộng dồn.

Nếu tiền được lưu theo đơn vị nguyên, hãy tính expected result theo quy tắc làm tròn đã xác nhận. Không so sánh số thực bằng phép bằng tuyệt đối nếu hệ thống dùng kiểu số dấu phẩy động; với tiền, ưu tiên biểu diễn theo đơn vị nhỏ nhất hoặc kiểu decimal chính xác.

### 7.4. Kiểm tra dữ liệu do client gửi

Nếu server là nguồn tính tổng tiền, gửi các trường dẫn xuất sai để xác minh server không tin chúng:

- quantity hợp lệ nhưng client gửi lineTotal nhỏ hơn.
- unitPrice bị sửa thấp hơn giá catalog.
- orderTotal không bằng tổng dòng hàng.
- discountAmount vượt giới hạn.
- shippingFee bị thay bằng 0 dù địa chỉ không đủ điều kiện miễn phí.

Expected result có thể là server bỏ qua giá trị dẫn xuất từ client và tính lại, hoặc từ chối request theo hợp đồng. Cần xác minh dữ liệu được lưu và số tiền thanh toán thực tế, không chỉ response.

## 8. Thiết kế test cho quan hệ cha-con và tính toàn vẹn tham chiếu

Quan hệ cha-con cần kiểm tra sự tồn tại, quyền sở hữu, số lượng phần tử và hành vi khi xóa hoặc cập nhật.

### 8.1. Ví dụ đơn hàng và dòng hàng

Giả sử một đơn phải có ít nhất một dòng hàng. Mỗi dòng hàng tham chiếu một sản phẩm đang bán.

| Tình huống | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Không có dòng hàng | orderItems = [] | Từ chối tạo đơn |
| Một dòng hợp lệ | Một sản phẩm ACTIVE, quantity hợp lệ | Chấp nhận |
| Nhiều dòng hợp lệ | Nhiều sản phẩm ACTIVE | Chấp nhận trong giới hạn |
| Dòng tham chiếu productId không tồn tại | ID không có trong catalog | Từ chối |
| Sản phẩm tồn tại nhưng đã ngừng bán | Product status = INACTIVE | Từ chối hoặc xử lý theo chính sách |
| Dòng hàng trùng sản phẩm | Hai dòng cùng productId | Gộp hoặc giữ riêng theo quy tắc đã xác nhận |
| Dòng hàng thuộc đơn khác | orderItem.orderId không khớp | Từ chối liên kết sai |

### 8.2. Xóa bản ghi cha

Khi xóa hoặc vô hiệu hóa bản ghi cha, cần xác định hành vi của bản ghi con:

- **Cascade delete:** xóa cha thì xóa con.
- **Restrict:** không cho xóa cha khi còn con.
- **Set null:** giữ con nhưng bỏ tham chiếu nếu trường cho phép null.
- **Soft delete:** đánh dấu không hoạt động nhưng giữ lịch sử.
- **Archive:** chuyển dữ liệu sang vùng lưu trữ theo chính sách.

Test cần xác minh cả dữ liệu con và hành vi API. Không nên chỉ kiểm tra cha không còn trong danh sách. Với dữ liệu tài chính hoặc kiểm toán, xóa cascade có thể không được phép.

### 8.3. Cập nhật quan hệ

Một bản ghi con có thể bị chuyển sang cha khác. Cần kiểm tra:

- Người thực hiện có quyền thay đổi liên kết không.
- Đối tượng cha mới có tồn tại và đang hoạt động không.
- Thay đổi có làm vi phạm giới hạn số lượng không.
- Tổng hợp ở cha cũ và cha mới có được cập nhật không.
- Lịch sử và audit log có ghi nhận thay đổi không.

Ví dụ chuyển địa chỉ giao từ khách hàng A sang đơn của khách hàng B không được phép chỉ vì cả hai địa chỉ đều tồn tại.

## 9. Ràng buộc duy nhất và tính nhất quán giữa nhiều bản ghi

Một trường có thể không duy nhất một mình nhưng tổ hợp nhiều trường phải duy nhất. Ví dụ, số hóa đơn có thể duy nhất trong phạm vi từng tenant hoặc mã sản phẩm duy nhất trong từng cửa hàng.

### 9.1. Duy nhất đơn và duy nhất theo tổ hợp

| Quy tắc | Ví dụ |
|---|---|
| Unique đơn trường | email không được trùng trong phạm vi tài khoản |
| Unique tổ hợp | tenantId + invoiceNumber phải duy nhất |
| Unique có điều kiện | Chỉ một hồ sơ ACTIVE cho mỗi customerId |
| Unique theo thời gian | Một reservation đang hoạt động cho mỗi orderId và productId |
| Idempotency | Cùng idempotencyKey trong cùng phạm vi không tạo giao dịch mới |

Test cần xác minh phạm vi duy nhất. Hai tenant khác nhau có thể được phép dùng cùng invoiceNumber nếu quy tắc là duy nhất theo tenant. Nếu chỉ kiểm tra trùng toàn hệ thống, test có thể áp đặt một quy tắc sai.

### 9.2. Kiểm tra trùng trong điều kiện đồng thời

Hai request có thể cùng kiểm tra “chưa tồn tại” rồi cùng tạo bản ghi. Kiểm tra tuần tự không đủ để phát hiện lỗi race condition.

Một test concurrency có thể:

1. Chuẩn bị hai request tạo cùng khóa nghiệp vụ duy nhất.
2. Đồng bộ thời điểm gửi để hai request chạy gần như đồng thời.
3. Xác minh chỉ một bản ghi được tạo.
4. Xác minh request còn lại nhận kết quả xung đột hoặc idempotent theo hợp đồng.
5. Đọc lại dữ liệu để chắc chắn không có bản ghi trùng.
6. Kiểm tra không có tác dụng phụ kép như gửi hai hóa đơn hoặc giữ hai lần tài nguyên.

Ràng buộc unique ở cơ sở dữ liệu có thể là lớp bảo vệ cuối cùng, nhưng API vẫn cần ánh xạ lỗi phù hợp và giữ giao dịch nhất quán.

## 10. Ràng buộc thời gian và tính hợp lệ theo thời điểm

Quan hệ thời gian thường liên quan nhiều trường và trạng thái:

- startAt không sau endAt.
- createdAt không sau updatedAt.
- approvedAt chỉ tồn tại khi có quyết định phê duyệt.
- validFrom không sau validUntil.
- reservationExpiresAt phải sau reservedAt.
- shippedAt không sớm hơn confirmedAt theo quy tắc quy trình.

Cần xác định múi giờ, độ chính xác, đồng hồ tham chiếu và cách diễn giải thời điểm. Một chuỗi ngày hợp lệ về định dạng có thể biểu diễn một thời điểm khác nếu thiếu múi giờ.

### 10.1. Giá trị bằng nhau tại biên thời gian

Giả sử khoảng hiệu lực là từ validFrom đến validUntil, bao gồm cả hai mốc:

| Trường hợp | Thời điểm | Kết quả |
|---|---|---|
| Trước validFrom | validFrom trừ một đơn vị thời gian | Chưa có hiệu lực |
| Đúng validFrom | Bằng validFrom | Có hiệu lực |
| Trong khoảng | Giữa hai mốc | Có hiệu lực |
| Đúng validUntil | Bằng validUntil | Có hiệu lực |
| Sau validUntil | validUntil cộng một đơn vị thời gian | Hết hiệu lực |

Nếu hợp đồng dùng khoảng nửa mở [validFrom, validUntil), giá trị đúng validUntil phải bị coi là hết hiệu lực. Phải ghi rõ quy tắc khoảng đóng hay nửa mở trước khi tạo expected result.

### 10.2. Thời gian giữa nhiều hệ thống

Nếu các dịch vụ dùng đồng hồ khác nhau, test có thể thấy timestamp lệch. Cần xác định:

- Nguồn thời gian có thẩm quyền.
- Mức sai lệch đồng hồ được chấp nhận.
- Timestamp được tạo ở client hay server.
- Có lưu UTC và chuyển múi giờ khi hiển thị không.
- Thời hạn đồng bộ giữa các dịch vụ.
- Hành vi khi sự kiện đến trễ hoặc có timestamp cũ hơn trạng thái hiện tại.

Không so sánh timestamp tuyệt đối nếu hợp đồng cho phép sai số. Dùng khoảng dung sai được xác nhận và kiểm tra thứ tự nghiệp vụ.

## 11. Quy trình thiết kế test cho ràng buộc liên trường

Một quy trình có hệ thống giúp tránh bỏ sót mối quan hệ quan trọng.

### Bước 1: Thu thập quy tắc từ yêu cầu và mô hình dữ liệu

Đọc tiêu chí chấp nhận, quy tắc nghiệp vụ, API schema, mô hình thực thể và ràng buộc cơ sở dữ liệu trong phạm vi được giao. Liệt kê các trường, thực thể và điều kiện ảnh hưởng lẫn nhau.

### Bước 2: Phân loại ràng buộc

Gắn nhãn từng quy tắc: so sánh, phụ thuộc có điều kiện, loại trừ, đồng xuất hiện, tính toán, trạng thái, tham chiếu, cardinality, uniqueness hoặc thời gian.

### Bước 3: Vẽ phụ thuộc và quan hệ

Dùng bảng hoặc đồ thị để thấy trường nào phụ thuộc trường nào, thực thể nào tham chiếu thực thể khác và quan hệ có cardinality ra sao.

### Bước 4: Xác định miền và tổ hợp cần kiểm tra

Với từng ràng buộc, chọn các lớp hợp lệ/không hợp lệ, giá trị biên và tổ hợp điều kiện. Dùng bảng quyết định khi nhiều điều kiện cùng quyết định một kết quả.

### Bước 5: Xác định expected result ở mọi lớp

Ghi phản hồi, trường lỗi, trạng thái, dữ liệu được lưu, dữ liệu không được thay đổi và tác dụng phụ. Nếu có nhiều cách hiểu, ghi câu hỏi cần xác nhận.

### Bước 6: Chuẩn bị dữ liệu và dependency

Tạo dữ liệu cha trước con, thiết lập quan hệ và trạng thái nền, cấu hình dịch vụ phụ thuộc, quyền truy cập và nguồn dữ liệu kiểm chứng.

### Bước 7: Thực thi và xác minh tính toàn vẹn

Kiểm tra response, truy vấn lại dữ liệu, xác minh quan hệ và các bất biến. Với giao dịch nhiều bước, kiểm tra rollback hoặc compensation khi một ràng buộc bị vi phạm.

### Bước 8: Liên kết và lưu bằng chứng

Gắn Constraint ID, Requirement ID, Test Case ID, dữ liệu dùng và kết quả chạy. Giữ các test có giá trị để chạy hồi quy khi quy tắc thay đổi.

## 12. Kỹ thuật chọn tổ hợp cho nhiều ràng buộc

Khi có nhiều trường và nhiều miền giá trị, số tổ hợp tăng nhanh. Không phải lúc nào cũng cần chạy toàn bộ, nhưng phải chọn dựa trên quan hệ và rủi ro.

### 12.1. Bao phủ từng điều kiện

Bảo đảm mỗi điều kiện được kiểm tra ở cả trạng thái thỏa và không thỏa, trong khi các điều kiện còn lại được giữ ở giá trị hợp lệ đại diện. Cách này hữu ích để xác định từng ràng buộc riêng.

### 12.2. Bao phủ cặp (pairwise)

Bao phủ cặp chọn bộ dữ liệu sao cho mọi cặp giá trị giữa hai điều kiện đều xuất hiện ít nhất một lần. Kỹ thuật này giảm số tổ hợp khi có nhiều trường, nhưng không chứng minh mọi tổ hợp ba hoặc nhiều điều kiện đều đúng.

Dùng pairwise khi nhiều trường tương đối độc lập. Với ràng buộc có quan hệ mạnh, ví dụ paymentMethod quyết định bankReference có bắt buộc hay không, phải giữ các tổ hợp logic quan trọng dù thuật toán pairwise không tự hiểu ngữ nghĩa.

### 12.3. Bảng quyết định

Khi nhiều điều kiện cùng quyết định hành động, tạo bảng quyết định để liệt kê các quy tắc. Bảng giúp phát hiện tổ hợp thiếu, hành động mâu thuẫn và điều kiện không ảnh hưởng.

### 12.4. Giá trị biên

Với ngưỡng số hoặc thời gian, dùng BVA hai hoặc ba giá trị quanh biên. Nếu một điều kiện liên trường phụ thuộc ngưỡng, giữ các trường khác cố định và kiểm tra sát dưới, đúng tại, sát trên.

### 12.5. Kiểm thử dựa trên thuộc tính

Property-based testing có thể sinh nhiều bộ dữ liệu và kiểm tra các thuộc tính luôn phải đúng, chẳng hạn:

- orderTotal không âm.
- reservedQuantity không vượt onHandQuantity.
- endDate luôn không trước startDate.
- Tổng các phần phân bổ bằng tổng được phân bổ.
- Mỗi transactionReference chỉ có tối đa một kết quả ghi nhận thành công trong phạm vi duy nhất.

Khi test thất bại, framework nên lưu seed và thu nhỏ dữ liệu về trường hợp đơn giản nhất để tái hiện. Test dựa trên thuộc tính bổ sung cho test case có ví dụ cố định, không thay thế các expected result nghiệp vụ cụ thể.

## 13. Ví dụ xuyên suốt: tạo đơn hàng có nhiều dòng và địa chỉ giao

Giả sử hệ thống tạo đơn với các quy tắc minh họa:

- Đơn thuộc một khách hàng đang hoạt động.
- Địa chỉ giao hàng phải thuộc chính khách hàng đó.
- Đơn phải có ít nhất một dòng hàng.
- Mỗi dòng tham chiếu sản phẩm đang bán và có số lượng nguyên dương.
- Tổng tiền do máy chủ tính từ giá có thẩm quyền.
- Phí giao hàng phụ thuộc khu vực và điều kiện phục vụ.
- Đơn được tạo cùng các dòng hàng trong một giao dịch nghiệp vụ nhất quán.

### 13.1. Mô hình dữ liệu

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ADDRESS : owns
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : priced_as
    ADDRESS ||--o{ ORDER : ships_to
    ORDER ||--o{ PAYMENT : paid_by
~~~

### 13.2. Bảng ràng buộc

| Constraint ID | Quy tắc | Trường / thực thể liên quan |
|---|---|---|
| ORD-C01 | customer phải tồn tại và ACTIVE | order.customerId, customer.status |
| ORD-C02 | address thuộc customer của đơn | order.addressId, order.customerId, address.customerId |
| ORD-C03 | Đơn có ít nhất một dòng hàng | order, orderItems |
| ORD-C04 | Sản phẩm ở mỗi dòng phải ACTIVE | orderItem.productId, product.status |
| ORD-C05 | quantity là số nguyên dương | orderItem.quantity |
| ORD-C06 | Giá dùng để tính lấy từ nguồn có thẩm quyền | product.price, orderItem.unitPrice |
| ORD-C07 | Tổng đơn khớp các dòng và phí | lineTotal, shippingFee, orderTotal |
| ORD-C08 | Không giữ hàng vượt tồn kho | quantity, inventory.available |

### 13.3. Test case đại diện

| Test ID | Thay đổi dữ liệu | Kết quả mong đợi |
|---|---|---|
| TC-ORD-D01 | Customer tồn tại và ACTIVE, address cùng chủ | Chấp nhận nếu các điều kiện khác hợp lệ |
| TC-ORD-D02 | Address thuộc khách hàng khác | Từ chối; không tạo đơn |
| TC-ORD-D03 | orderItems rỗng | Từ chối do thiếu dòng hàng |
| TC-ORD-D04 | Một productId không tồn tại | Từ chối; không lưu đơn một phần |
| TC-ORD-D05 | Product tồn tại nhưng INACTIVE | Từ chối dòng hàng |
| TC-ORD-D06 | quantity = 0 hoặc âm | Từ chối dòng hàng |
| TC-ORD-D07 | Client gửi unitPrice thấp hơn catalog | Server tính lại hoặc từ chối theo hợp đồng |
| TC-ORD-D08 | orderTotal client gửi không khớp | Server không ghi nhận tổng tiền sai |
| TC-ORD-D09 | Quantity vượt tồn kho | Từ chối hoặc trả kết quả hết hàng |
| TC-ORD-D10 | Hai request cùng giữ đơn vị hàng cuối | Tối đa một reservation thành công |

### 13.4. Kịch bản dữ liệu không nhất quán

**Mục tiêu:** bảo đảm hệ thống không tạo đơn khi địa chỉ không thuộc khách hàng.

Tiền điều kiện:

- CUSTOMER-A và CUSTOMER-B đều tồn tại và ACTIVE.
- ADDRESS-B thuộc CUSTOMER-B.
- CUSTOMER-A có quyền tạo đơn.
- Sản phẩm và tồn kho hợp lệ.

Thao tác:

1. CUSTOMER-A gửi yêu cầu tạo đơn.
2. Request tham chiếu addressId của ADDRESS-B.
3. Máy chủ xác minh quan hệ sở hữu.

Kết quả mong đợi:

- Request bị từ chối theo hợp đồng.
- Không tạo order record.
- Không tạo order item.
- Không giữ tồn kho.
- Không phát sự kiện OrderCreated.
- Dữ liệu của CUSTOMER-B không bị tiết lộ trong thông báo lỗi.

Kiểm tra tất cả tác dụng phụ là cần thiết. Nếu API trả lỗi nhưng đã giữ tồn kho trước khi kiểm tra quyền sở hữu địa chỉ, hệ thống vẫn vi phạm tính toàn vẹn.

### 13.5. Kịch bản tính tổng sai

**Mục tiêu:** bảo đảm server không tin tổng tiền do client gửi.

Tiền điều kiện:

- Sản phẩm đang bán với giá có thẩm quyền là 100.000 đồng.
- Số lượng là 2.
- Không có giảm giá hoặc phí bổ sung trong ví dụ.
- Tài khoản và địa chỉ hợp lệ.

Thao tác:

1. Client gửi quantity = 2.
2. Client gửi unitPrice = 1.000 đồng và orderTotal = 2.000 đồng.
3. Server tra giá từ nguồn có thẩm quyền.

Kết quả mong đợi phụ thuộc hợp đồng:

- Server bỏ qua giá client và tính tổng từ giá có thẩm quyền, hoặc
- Server từ chối do dữ liệu giá không khớp.

Trong cả hai cách, không được tạo giao dịch thanh toán với số tiền 2.000 đồng nếu giá có thẩm quyền tạo ra tổng khác. Test phải xác minh order record, payment intent và các sự kiện phát sinh.

## 14. Kiểm tra tính nguyên tử và tác dụng phụ

Khi một ràng buộc bị vi phạm giữa một giao dịch nhiều bước, hệ thống cần bảo đảm không để lại dữ liệu dở dang ngoài chính sách.

### 14.1. Tính nguyên tử

Tính nguyên tử (atomicity) nghĩa là một nhóm thay đổi được xem như một đơn vị: tất cả cùng thành công hoặc được xử lý rollback/bù trừ theo thiết kế.

Ví dụ tạo đơn gồm:

1. Tạo order.
2. Tạo order items.
3. Giữ tồn kho.
4. Tạo payment intent.
5. Phát OrderCreated.

Nếu bước 2 thất bại, cần xác định order có bị rollback không. Nếu bước 3 thành công nhưng bước 4 thất bại, hệ thống có giải phóng reservation hay giữ trạng thái chờ xử lý? Đây là quy tắc nghiệp vụ và kiến trúc cần được xác nhận.

### 14.2. Những gì cần kiểm tra khi từ chối

Khi dữ liệu không hợp lệ, xác minh:

- Không tạo bản ghi cha nếu quy tắc yêu cầu từ chối toàn bộ.
- Không tạo bản ghi con mồ côi.
- Không thay đổi số lượng tồn kho.
- Không tạo giao dịch hoặc reservation ngoài ý muốn.
- Không phát sự kiện báo thành công.
- Không cập nhật tổng hợp hoặc cache thành giá trị sai.
- Audit log ghi nhận theo chính sách nhưng không chứa dữ liệu nhạy cảm.

### 14.3. Rollback và compensation

Trong một database transaction, rollback có thể khôi phục các thay đổi chưa commit. Với nhiều hệ thống, hành động đã thực hiện ở dịch vụ khác có thể không rollback trực tiếp được; hệ thống cần compensation.

Test cần kiểm tra kết quả cuối cùng, lịch sử thao tác và tính idempotent của hành động bù trừ. Không chỉ xác minh bản ghi cuối cùng không còn; cần bảo đảm reservation đã giải phóng, giao dịch đã hủy hoặc hoàn tiền theo chính sách và không có tác dụng phụ trùng.

## 15. Viết test case và expected result cho ràng buộc liên trường

Một test case nên nói rõ ràng buộc nào đang được kiểm tra và cách tạo dữ liệu để kích hoạt nó.

### 15.1. Trường cần có

| Trường | Nội dung |
|---|---|
| Test Case ID | Mã duy nhất |
| Requirement / Constraint ID | Yêu cầu và ràng buộc nguồn |
| Relationship scope | Các trường hoặc thực thể liên quan |
| Preconditions | Trạng thái và dữ liệu nền |
| Input data | Giá trị cụ thể và quan hệ giữa chúng |
| Action | Thao tác thực hiện |
| Expected response | Kết quả API hoặc giao diện |
| Expected data state | Dữ liệu được tạo, cập nhật hoặc giữ nguyên |
| Expected side effects | Sự kiện, reservation, thông báo hoặc audit |
| Verification source | API, database, event log hoặc dịch vụ có thẩm quyền |
| Cleanup | Cách khôi phục và dọn dữ liệu |

### 15.2. Given–When–Then

Ví dụ ràng buộc ngày:

~~~gherkin
Scenario: Từ chối khoảng thời gian có ngày kết thúc trước ngày bắt đầu
  Given người dùng có quyền tạo lịch
  And startDate là 2026-12-12
  And endDate là 2026-12-10
  When người dùng gửi yêu cầu tạo lịch
  Then hệ thống từ chối yêu cầu vì khoảng ngày không hợp lệ
  And không tạo bản ghi lịch
  And không phát sự kiện ScheduleCreated
~~~

Ví dụ ràng buộc sở hữu:

~~~gherkin
Scenario: Không cho khách hàng dùng địa chỉ của khách hàng khác
  Given CUSTOMER-A đang hoạt động
  And ADDRESS-B thuộc CUSTOMER-B
  When CUSTOMER-A tạo đơn với ADDRESS-B
  Then hệ thống từ chối theo chính sách quyền sở hữu
  And không tạo đơn hoặc dòng hàng
  And không giữ tồn kho
~~~

Các ví dụ giả định quy tắc đã được xác nhận. Nếu thông báo lỗi, mã trạng thái hoặc hành vi lưu trữ chưa được quy định, cần làm rõ trước khi chốt expected result chi tiết.

## 16. Truy vết ràng buộc và quản lý thay đổi

Ràng buộc liên trường thường được nhắc trong nhiều tài liệu: yêu cầu nghiệp vụ, schema API, mô hình dữ liệu và code. Cần có ID ổn định để biết test nào bị ảnh hưởng khi một quy tắc thay đổi.

Ví dụ ma trận:

| Requirement ID | Constraint ID | Test Case ID | Bằng chứng |
|---|---|---|---|
| BR-ORD-01 | ORD-C02 | TC-ORD-D02 | API response, không có order record |
| BR-ORD-02 | ORD-C03 | TC-ORD-D03 | Validation response, không có order item |
| BR-ORD-03 | ORD-C07 | TC-ORD-D08 | Order total và payment intent |
| BR-INV-01 | ORD-C08 | TC-ORD-D10 | Reservation và inventory ledger |
| BR-PAY-02 | PAY-C04 | TC-PAY-02 | Payment record và idempotency key |

Khi quy tắc thay đổi, cần xem xét:

- Miền dữ liệu của trường có đổi không?
- Điều kiện phụ thuộc có đổi không?
- Quan hệ hoặc cardinality có đổi không?
- Dữ liệu cũ có còn hợp lệ không?
- API schema hoặc database constraint có cần migration không?
- Test case nào cần cập nhật hoặc chạy hồi quy?
- Có cần chuyển đổi dữ liệu hoặc xử lý bản ghi lịch sử không?

Một thay đổi như cho phép nhiều địa chỉ hóa đơn có thể ảnh hưởng mô hình quan hệ, API, dữ liệu fixture, quyền và test tạo hóa đơn. Chỉ sửa một test đầu vào có thể không đủ.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra từng trường | Bỏ sót dữ liệu mâu thuẫn giữa các trường | Lập danh sách ràng buộc liên trường |
| Gộp null, thiếu và chuỗi rỗng | Bỏ sót khác biệt của hợp đồng API | Kiểm tra từng biểu diễn riêng khi có ý nghĩa |
| Không kiểm tra quyền sở hữu | Có thể liên kết dữ liệu của người khác | Kiểm tra tenant, owner và phạm vi truy cập |
| Không xác định nguồn giá trị có thẩm quyền | Client có thể gửi giá hoặc tổng sai | Xác minh server tính lại hoặc đối chiếu nguồn chuẩn |
| Bỏ qua cardinality | Tạo đơn rỗng hoặc vượt giới hạn phần tử | Kiểm tra dưới, đúng và trên giới hạn |
| Chỉ kiểm tra dữ liệu cha | Bản ghi con có thể mồ côi hoặc sai liên kết | Kiểm tra quan hệ hai chiều và cleanup |
| Không kiểm tra unique trong đồng thời | Tạo dữ liệu trùng do race condition | Chạy test cạnh tranh và đọc lại dữ liệu |
| Chỉ xác minh response | Tác dụng phụ sai vẫn có thể tồn tại | Kiểm tra database, event, reservation và ledger |
| Không xác định làm tròn | Expected result không ổn định | Chốt kiểu số, đơn vị và thứ tự tính |
| Bỏ qua thời gian và múi giờ | Lỗi biên thời gian khó tái hiện | Ghi clock, timezone và độ chính xác |
| Không kiểm tra rollback hoặc compensation | Dữ liệu dở dang sau khi từ chối | Xác minh trạng thái cuối và mọi tác dụng phụ |
| Rút gọn tổ hợp quá sớm | Bỏ sót tương tác giữa các điều kiện | Kết hợp decision table, pairwise và risk-based testing |

## 18. Checklist rà soát trước khi chốt test design

**Ràng buộc liên trường**
- Đã xác định các trường so sánh, phụ thuộc, loại trừ và đồng xuất hiện chưa?
- Điều kiện bắt buộc có phụ thuộc vào loại, trạng thái hoặc phương thức không?
- Các công thức và quy tắc làm tròn đã rõ chưa?
- Ràng buộc thời gian có xác định múi giờ và biên bao gồm không?
- Null, trường thiếu và chuỗi rỗng đã được phân biệt chưa?

**Quan hệ giữa thực thể**
- Quan hệ 1:1, 1:N và N:M đã được mô tả đúng chưa?
- Khóa ngoại, quyền sở hữu và phạm vi tenant đã được kiểm tra chưa?
- Cardinality tối thiểu/tối đa đã có test biên chưa?
- Quy tắc unique đơn trường, tổ hợp và có điều kiện đã rõ chưa?
- Xóa, vô hiệu hóa và cập nhật quan hệ có hành vi xác định chưa?

**Tính toàn vẹn và tác dụng phụ**
- Dữ liệu cha-con có thể bị tạo một phần không?
- Khi từ chối, có rollback hoặc compensation đúng không?
- Có kiểm tra sự kiện, reservation, payment intent và audit log không?
- Test đồng thời có xác minh không tạo bản ghi hoặc tác dụng phụ trùng không?
- Nguồn dữ liệu có thẩm quyền cho từng kết quả đã rõ chưa?

**Test và truy vết**
- Mỗi ràng buộc có Constraint ID và liên kết yêu cầu không?
- Có test hợp lệ, không hợp lệ và giá trị biên không?
- Có kiểm tra từng điều kiện và tổ hợp rủi ro cao không?
- Expected result có nêu response, trạng thái, dữ liệu và side effect không?
- Dữ liệu có thể tái tạo, cô lập và dọn dẹp không?
- Có bằng chứng đủ để xác định chính xác ràng buộc bị vi phạm không?

## 19. Kết luận

Ràng buộc liên trường và quan hệ tổng thể giúp bảo đảm dữ liệu không chỉ đúng ở từng giá trị riêng lẻ mà còn nhất quán khi kết hợp thành bản ghi, tập hợp và quy trình nghiệp vụ. Cần nhận diện các quy tắc so sánh, phụ thuộc có điều kiện, loại trừ, đồng xuất hiện, tính toán, trạng thái, tham chiếu, cardinality, uniqueness và thời gian.

Thiết kế test nên bắt đầu từ mô hình phụ thuộc và quan hệ, sau đó chọn dữ liệu đại diện, giá trị biên và tổ hợp theo rủi ro. Mỗi test phải xác minh phản hồi cùng dữ liệu được lưu, quan hệ giữa các thực thể và tác dụng phụ. Khi ràng buộc có ID ổn định và liên kết với yêu cầu, test case và bằng chứng, nhóm có thể đánh giá độ bao phủ có ý nghĩa, phát hiện dữ liệu mâu thuẫn và duy trì tính toàn vẹn khi hệ thống thay đổi.
