# Phân biệt xác nhận dữ liệu hợp lệ với thực thi hành động nghiệp vụ

Một request có thể đúng cú pháp, đúng schema và chứa đủ thông tin nhưng hành động mà người dùng yêu cầu vẫn không được phép thực hiện. Ví dụ, lệnh chuyển tiền có số tiền hợp lệ và hai mã tài khoản đúng định dạng, nhưng tài khoản nguồn có thể không đủ số dư; người gửi có thể không có quyền; hoặc giao dịch có thể đã được xử lý trước đó.

Vì vậy, cần phân biệt **xác nhận tính hợp lệ** (*validation*) với **thực thi hành động nghiệp vụ** (*business action execution*). Validation đánh giá dữ liệu hoặc một yêu cầu theo các điều kiện đã xác định. Execution thực hiện một lệnh làm thay đổi trạng thái nghiệp vụ hoặc hệ thống bên ngoài.

Hai bước thường liên quan nhưng không đồng nghĩa. Một yêu cầu vượt qua validation chưa chắc thực thi thành công; ngược lại, một hành động có thể cần kiểm tra lại điều kiện ngay tại thời điểm ghi để tránh dữ liệu thay đổi giữa lúc kiểm tra và lúc thực hiện.

## 1. Hai câu hỏi khác nhau

Validation và execution trả lời hai câu hỏi:

- **Validation:** Yêu cầu này có đúng hình dạng, đáp ứng điều kiện và được chấp nhận theo ngữ cảnh kiểm tra hiện tại không?
- **Execution:** Hệ thống có thực hiện lệnh được yêu cầu, cập nhật trạng thái và xử lý các tác động liên quan không?

Ví dụ, một request đặt hàng:

```json
{
  "customerId": "C1024",
  "items": [
    { "productId": "P10", "quantity": 2 }
  ],
  "shippingAddressId": "ADDR-8"
}
```

Validation có thể kiểm tra:

- JSON đúng cấu trúc và kiểu dữ liệu.
- `customerId`, `productId` và `shippingAddressId` có định dạng hợp lệ.
- Mỗi `quantity` là số nguyên dương.
- Khách hàng tồn tại và đang hoạt động.
- Địa chỉ thuộc khách hàng hoặc được phép sử dụng.
- Sản phẩm hiện đang được phép bán.

Execution có thể:

- Xác nhận giá và số lượng theo dữ liệu có hiệu lực.
- Giữ hoặc trừ tồn kho.
- Tạo đơn hàng.
- Ghi nhận thanh toán hoặc tạo yêu cầu thanh toán.
- Phát sự kiện để gửi email, cập nhật vận chuyển hoặc thông báo cho hệ thống khác.

Một request có thể qua các kiểm tra ban đầu nhưng thất bại khi giữ hàng vì một đơn khác vừa lấy mất số lượng còn lại. Điều đó không mâu thuẫn: validation đã đánh giá một trạng thái tại thời điểm kiểm tra, còn execution phải bảo vệ điều kiện tại thời điểm thay đổi dữ liệu.

## 2. Validation thường là đánh giá điều kiện; execution là một command

Trong thiết kế hệ thống, validation thường được tổ chức như phép đánh giá điều kiện và trả về kết quả. Với cùng dữ liệu và cùng ngữ cảnh, phép kiểm tra nên cho kết quả có thể giải thích và kiểm thử được.

Execution thường được biểu diễn bằng một command (*lệnh*): `PlaceOrder`, `TransferFunds`, `ApproveInvoice` hoặc `CancelBooking`. Command thể hiện ý định thay đổi trạng thái.

```text
Request / Command
       |
       v
Parse + Schema Validation
       |
       v
Domain / Policy Validation
       |
       v
Kết quả kiểm tra
   |           |
   | hợp lệ   | không hợp lệ
   v           v
Execute      Trả lỗi có cấu trúc
   |
   v
Thay đổi trạng thái
   |
   v
Commit / Events / Side effects
```

Sơ đồ là một cách tổ chức thường gặp. Trong hệ thống thực tế, một số kiểm tra phải được lặp lại hoặc đặt ngay trong transaction để bảo đảm an toàn khi dữ liệu thay đổi đồng thời.

### 2.1. Validation không nên âm thầm thực hiện hành động

Một hàm tên `validateOrder()` không nên đồng thời trừ tồn kho, tạo đơn, thu tiền hoặc gửi email. Nếu hàm vừa kiểm tra vừa thực hiện side effect, người gọi khó biết điều gì đã xảy ra khi hàm trả lỗi giữa chừng.

Tách trách nhiệm giúp:

- Có thể kiểm tra dữ liệu mà không tạo thay đổi nghiệp vụ.
- Hiển thị lỗi trước khi người dùng xác nhận hành động.
- Tái sử dụng quy tắc trong API, UI, batch và công cụ quản trị.
- Kiểm thử điều kiện mà không phải giả lập mọi tích hợp bên ngoài.
- Xác định rõ ranh giới transaction và thời điểm commit.

Điều này không có nghĩa mọi validation đều tuyệt đối không có I/O. Một kiểm tra có thể đọc database hoặc gọi dịch vụ tra cứu. Nhưng cần phân biệt rõ **đọc để đánh giá** với **ghi để thay đổi**, đồng thời hiểu rằng dữ liệu đọc có thể thay đổi trước lúc thực thi.

### 2.2. Execution không chỉ là gọi một hàm

Một hành động nghiệp vụ có thể bao gồm nhiều bước cần phối hợp:

- Kiểm tra điều kiện tại thời điểm ghi.
- Cập nhật một hoặc nhiều aggregate hoặc bảng dữ liệu.
- Ghi lịch sử/audit.
- Ghi sự kiện vào outbox.
- Commit transaction.
- Chuyển tiếp sự kiện đến hệ thống bên ngoài.

Vì vậy, execution cần hợp đồng rõ về tính nguyên tử, khả năng thử lại, xử lý lỗi và trạng thái kết quả.

## 3. Phân biệt các loại điều kiện cần kiểm tra

Không phải mọi validation đều có cùng nguồn thông tin hoặc cùng thời điểm.

| Loại kiểm tra | Ví dụ | Thường thực hiện ở đâu |
| --- | --- | --- |
| Cú pháp/parse | JSON sai dấu ngoặc | Parser trước khi tạo request object |
| Schema | Thiếu `customerId`, `quantity` là chuỗi | API boundary, DTO hoặc schema validator |
| Quy tắc tĩnh của miền | Số lượng phải lớn hơn 0 | Domain value object hoặc validator |
| Quy tắc theo trạng thái hiện tại | Đơn chỉ được hủy khi còn ở trạng thái `PENDING` | Domain service/aggregate, trong transaction phù hợp |
| Authorization | Người gọi có quyền duyệt hóa đơn này không | Security/policy layer và kiểm tra tài nguyên |
| Điều kiện đồng thời | Tồn kho vẫn đủ tại thời điểm trừ | Database transaction, khóa hoặc cập nhật có điều kiện |
| Điều kiện tích hợp | Nhà cung cấp thanh toán chấp nhận giao dịch | Execution workflow và xử lý phản hồi ngoài |

### 3.1. Kiểm tra tĩnh và kiểm tra phụ thuộc trạng thái

Một số điều kiện chỉ phụ thuộc request, ví dụ `quantity` phải là số nguyên dương. Chúng có thể được kiểm tra trước khi truy cập dữ liệu.

Một số điều kiện phụ thuộc trạng thái có thể thay đổi, ví dụ tồn kho, số dư, quyền đang hiệu lực hoặc trạng thái đơn. Kết quả kiểm tra có thể hết hiệu lực ngay sau khi đọc.

### 3.2. Authorization không đồng nghĩa với schema validation

Schema có thể xác nhận `actorId` là chuỗi hợp lệ, nhưng không thể từ đó kết luận người gửi được phép sửa tài nguyên. Authorization cần danh tính đã xác thực, quyền, quan hệ với tài nguyên và chính sách hiện hành.

Không tin `userId`, `role` hoặc `isAdmin` do client gửi lên như bằng chứng quyền hạn. Những dữ liệu này phải được xác lập từ ngữ cảnh bảo mật đáng tin cậy.

## 4. Hợp đồng của hành động: precondition, postcondition và invariant

Một cách mô tả chính xác hành động là nêu điều kiện trước, kết quả sau và bất biến phải được bảo toàn.

- **Precondition:** điều kiện phải đúng trước khi hành động được thực hiện.
- **Postcondition:** điều kiện được bảo đảm sau khi hành động hoàn tất thành công.
- **Invariant:** điều kiện phải luôn đúng đối với trạng thái hợp lệ của miền.

Ví dụ lệnh chuyển tiền:

**Precondition:**

- Tài khoản nguồn và đích tồn tại, đang hoạt động.
- Người gọi có quyền sử dụng tài khoản nguồn.
- Số tiền lớn hơn 0.
- Số dư khả dụng đủ cho số tiền và phí.

**Postcondition khi thành công:**

- Số dư nguồn giảm theo số tiền và phí.
- Số dư đích tăng theo số tiền nhận.
- Một giao dịch chuyển tiền được ghi nhận.

**Invariant:**

- Không tạo giao dịch với số tiền âm hoặc bằng 0.
- Không để số dư nguồn vượt quá giới hạn thấu chi đã quy định.
- Một khóa idempotency chỉ đại diện cho một yêu cầu logic trong phạm vi được xác định.

Validation có thể kiểm tra một số precondition trước. Execution phải bảo đảm các precondition quan trọng vẫn đúng khi cập nhật và postcondition được giữ sau commit.

## 5. Ví dụ: kiểm tra đặt hàng và thực thi đặt hàng

Giả sử một sản phẩm còn 8 đơn vị. Khách hàng gửi yêu cầu mua 3 đơn vị.

### 5.1. Validation ban đầu

```java
ValidationResult validate(PlaceOrderRequest request) {
    if (request.items().isEmpty()) {
        return ValidationResult.invalid("ORDER_ITEMS_REQUIRED");
    }

    for (OrderItemRequest item : request.items()) {
        if (item.quantity() <= 0) {
            return ValidationResult.invalid("QUANTITY_MUST_BE_POSITIVE");
        }

        if (!productCatalog.isSellable(item.productId())) {
            return ValidationResult.invalid("PRODUCT_NOT_SELLABLE");
        }
    }

    return ValidationResult.valid();
}
```

Đây là mã minh họa. Nó kiểm tra cấu trúc và một số điều kiện tra cứu. Nếu cần kiểm tra tồn kho ở đây, kết quả vẫn chỉ là quan sát tại thời điểm đọc.

### 5.2. Execution phải giữ hàng nguyên tử

Không nên chỉ làm theo trình tự “đọc tồn kho, thấy đủ, rồi trừ” nếu nhiều request có thể chạy đồng thời. Hai request cùng đọc 8 đơn vị và mỗi request muốn lấy 6 đơn vị có thể đều vượt qua kiểm tra riêng, dẫn đến tổng số lượng cấp phát là 12.

Một cách bảo vệ là cập nhật có điều kiện trong database:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
```

Ứng dụng kiểm tra số dòng bị cập nhật. Nếu là 1, số lượng đã được giữ thành công; nếu là 0, điều kiện không còn đúng hoặc sản phẩm không tồn tại. Cần phân biệt các trường hợp đó nếu hợp đồng nghiệp vụ yêu cầu thông báo khác nhau.

Việc tạo đơn và giữ hàng thường cần nằm trong cùng transaction hoặc một quy trình có cơ chế bù trừ rõ ràng. Câu SQL trên là một kỹ thuật minh họa; cách triển khai thực tế còn phụ thuộc schema, isolation level và mô hình reservation.

### 5.3. Kiểm tra trước không thay thế kiểm tra tại điểm ghi

Validation ban đầu hữu ích để báo lỗi sớm, chẳng hạn sản phẩm đã ngừng bán hoặc số lượng không hợp lệ. Nhưng điều kiện dễ thay đổi như tồn kho phải được bảo vệ ngay khi giữ hàng.

Đây là khác biệt giữa trải nghiệm kiểm tra trước và tính đúng đắn của execution. Hệ thống có thể kiểm tra trước nhiều lần, nhưng chỉ một thao tác nguyên tử hoặc transaction thích hợp mới bảo vệ được invariant trước các request cạnh tranh.

## 6. TOCTOU: trạng thái thay đổi giữa kiểm tra và sử dụng

TOCTOU (*Time Of Check To Time Of Use*) là lỗi xảy ra khi một điều kiện được kiểm tra ở thời điểm T1 nhưng trạng thái thay đổi trước khi sử dụng ở T2.

```text
Request A                 Request B
---------                 ---------
Đọc tồn kho = 8
                          Đọc tồn kho = 8
Kiểm tra cần 6: đạt
                          Kiểm tra cần 6: đạt
Trừ 6
                          Trừ 6
```

Nếu hai lần trừ không được bảo vệ bằng transaction hoặc cập nhật có điều kiện, hệ thống có thể bán vượt tồn kho.

Các giải pháp tùy bài toán:

- Transaction với isolation level phù hợp.
- Khóa hàng hoặc khóa tài nguyên trong lúc cập nhật.
- Optimistic concurrency bằng version number.
- Conditional update với điều kiện trong câu lệnh ghi.
- Reservation có thời hạn, sau đó xác nhận hoặc giải phóng.
- Constraint database bảo vệ invariant ở tầng lưu trữ.

Không có một giải pháp chung cho mọi workload. Cần chọn dựa trên mức cạnh tranh, độ dài transaction, khả năng retry và yêu cầu nhất quán.

## 7. Hành động là chuyển trạng thái, không chỉ là kiểm tra trường

Nhiều quy tắc nghiệp vụ phụ thuộc trạng thái hiện tại của đối tượng. Ví dụ hóa đơn có thể chuyển từ `DRAFT` sang `SUBMITTED`, rồi `APPROVED` hoặc `REJECTED`.

Một request `ApproveInvoice` có thể đúng schema nhưng không hợp lệ nếu hóa đơn đã bị hủy. Domain model có thể mô tả các chuyển trạng thái được phép:

```text
DRAFT ----submit----> SUBMITTED
                         |
              +----------+----------+
              |                     |
           approve                reject
              |                     |
              v                     v
          APPROVED               REJECTED
```

Validation có thể trả lời “hóa đơn hiện tại có vẻ đang ở trạng thái `SUBMITTED` không?”. Execution phải thực hiện chuyển trạng thái theo cách bảo vệ tính nhất quán, ví dụ cập nhật có điều kiện `WHERE status = 'SUBMITTED'` hoặc kiểm tra version trong transaction.

Không nên cho phép client gửi trực tiếp trạng thái đích tùy ý như `status: APPROVED` rồi ghi vào database. Hãy nhận một command có ý nghĩa (`ApproveInvoice`) và để domain logic quyết định chuyển trạng thái có hợp lệ không.

## 8. Validation trước, nhưng quyết định cuối cùng ở ranh giới thực thi

Một thiết kế thường có hai mức kiểm tra:

1. **Pre-validation:** phát hiện lỗi có thể xác định sớm, trước khi người dùng xác nhận hoặc trước khi bắt đầu transaction.
2. **Execution-time checks:** kiểm tra lại các điều kiện quan trọng trong cùng transaction hoặc thao tác nguyên tử với thay đổi trạng thái.

Ví dụ, giao diện có thể hiển thị “có thể đặt 3 sản phẩm” dựa trên số lượng đọc được. Khi người dùng nhấn Đặt hàng, backend phải kiểm tra và giữ số lượng trong transaction. Nếu không còn hàng, backend trả kết quả thất bại có thể xử lý, và giao diện cập nhật thông tin.

Pre-validation cải thiện phản hồi. Execution-time checks bảo vệ invariant. Hai bước bổ trợ cho nhau.

## 9. Dry-run, preview và validate-only

Nhiều hệ thống cung cấp chế độ `validate-only`, `dry-run` hoặc `preview`. Các chế độ này cho phép người dùng xem hành động dự kiến mà chưa áp dụng thay đổi.

Ví dụ với triển khai cấu hình:

- Parse và kiểm tra schema.
- Kiểm tra policy.
- Tính toán tài nguyên cần thay đổi.
- So sánh trạng thái hiện tại với trạng thái mong muốn.
- Trả kế hoạch dự kiến.

Dry-run hữu ích cho review và phát hiện lỗi sớm, nhưng không bảo đảm execution sau đó sẽ thành công. Trạng thái hệ thống có thể thay đổi, quyền có thể bị thu hồi, tài nguyên có thể hết hoặc API bên ngoài có thể lỗi.

### 9.1. Nêu rõ phạm vi của kết quả preview

Kết quả preview nên ghi rõ:

- Những lớp kiểm tra đã chạy.
- Dữ liệu hoặc phiên bản trạng thái được dùng để đánh giá.
- Những điều kiện chưa thể kiểm tra.
- Những thay đổi dự kiến.
- Kết quả là ước lượng hay cam kết được bảo vệ bằng reservation.

Không nên hiển thị một nhãn chung “Valid” nếu chỉ mới kiểm tra schema mà người dùng có thể hiểu là hành động chắc chắn thực hiện được.

### 9.2. Reservation là một hành động riêng

Nếu cần bảo đảm tài nguyên còn sẵn sau khi preview, hệ thống có thể tạo reservation. Nhưng reservation làm thay đổi trạng thái và chiếm tài nguyên; nó không còn là một phép kiểm tra thuần túy.

Reservation cần thời hạn, cơ chế giải phóng, xử lý hết hạn và khả năng chống tạo trùng. Tên API nên thể hiện rõ tác động, chẳng hạn `ReserveInventory`, thay vì đặt nó dưới một hàm `validate`.

## 10. Tính lặp an toàn và idempotency

Execution có thể thất bại ở phía client dù server đã thực hiện xong. Ví dụ server tạo đơn hàng và commit, nhưng phản hồi bị mất trên mạng. Client thử gửi lại; nếu không có cơ chế chống lặp, hệ thống có thể tạo hai đơn.

Idempotency giúp nhiều lần gửi cùng một yêu cầu logic tạo ra hiệu quả tương đương một lần, trong phạm vi được định nghĩa.

Một request có thể mang khóa idempotency:

```http
POST /orders
Idempotency-Key: 8f2b1d...
Content-Type: application/json
```

Server thường lưu khóa cùng định danh người gọi, loại hành động, fingerprint request và kết quả đã xử lý. Khi nhận lại cùng khóa:

- Nếu request giống và đã hoàn tất, trả lại kết quả đã lưu.
- Nếu cùng khóa nhưng payload khác, từ chối theo hợp đồng.
- Nếu request đang được xử lý, trả trạng thái phù hợp hoặc cho client thử lại sau.

Chi tiết lưu khóa phải được bảo vệ bằng transaction và unique constraint để hai request đồng thời không cùng thực thi. Idempotency không thay thế validation; nó bảo vệ execution trước việc gửi lại.

## 11. Transaction và side effects bên ngoài

Một hành động có thể cập nhật database rồi gọi hệ thống bên ngoài. Nếu database commit thành công nhưng gửi email thất bại, trạng thái có thể không đồng bộ.

Không nên giả định một transaction database có thể tự rollback email, HTTP request hoặc thao tác trên nhà cung cấp thanh toán. Các side effect ngoài database cần chiến lược riêng.

### 11.1. Transaction cho thay đổi dữ liệu nội bộ

Các cập nhật cần cùng thành công hoặc cùng thất bại nên được đặt trong transaction khi có thể. Ví dụ tạo đơn, ghi dòng hàng và giữ số lượng trong database có thể cần một transaction thống nhất.

### 11.2. Transactional outbox

Một cách phổ biến để phối hợp thay đổi database với phát sự kiện là ghi sự kiện vào bảng outbox trong cùng transaction với dữ liệu nghiệp vụ. Một worker riêng đọc outbox rồi gửi sự kiện đến broker hoặc dịch vụ ngoài.

```text
Business command
       |
       v
Database transaction
  - update order
  - update inventory
  - insert outbox event
       |
       v
     Commit
       |
       v
Outbox publisher
       |
       v
Message broker / External service
```

Outbox giảm nguy cơ dữ liệu đã commit nhưng sự kiện bị mất. Publisher có thể gửi lặp, vì vậy consumer vẫn cần xử lý idempotent hoặc deduplication.

### 11.3. Saga và compensation

Nếu một hành động trải qua nhiều dịch vụ không cùng transaction, có thể dùng saga: mỗi bước có hành động tiếp theo và hành động bù trừ nếu quy trình không thể hoàn tất. Compensation không phải rollback vật lý hoàn hảo; nó là một hành động nghiệp vụ mới để đưa hệ thống về trạng thái chấp nhận được.

Ví dụ, đặt vé và thu tiền ở hai dịch vụ: nếu thu tiền thành công nhưng xác nhận vé thất bại, quy trình có thể yêu cầu hoàn tiền. Việc hoàn tiền cũng có thể thất bại tạm thời và cần retry, audit cùng trạng thái quy trình.

## 12. Kết quả validation và kết quả execution nên được phân biệt

Không nên dùng một Boolean duy nhất cho mọi trạng thái của quy trình.

Ví dụ các kết quả validation:

- `VALID`: dữ liệu vượt qua các quy tắc đã chạy.
- `INVALID`: có một hoặc nhiều điều kiện không thỏa.
- `INDETERMINATE`: chưa thể kết luận vì thiếu dữ liệu hoặc dịch vụ kiểm tra không sẵn sàng.

Kết quả execution có thể gồm:

- `SUCCEEDED`: hành động hoàn tất theo hợp đồng.
- `REJECTED`: hành động không được thực hiện do điều kiện nghiệp vụ.
- `CONFLICT`: trạng thái đã thay đổi hoặc version không còn khớp.
- `RETRYABLE_FAILURE`: lỗi tạm thời có thể thử lại theo chính sách.
- `FAILED`: lỗi không thể hoàn tất và không được phân loại là retryable.
- `PENDING`: hành động đã được chấp nhận nhưng quy trình bất đồng bộ chưa hoàn tất.

Tên trạng thái cụ thể tùy hệ thống. Điều quan trọng là không đánh đồng “validation hợp lệ” với “execution thành công”, hoặc “đã tiếp nhận” với “đã hoàn tất”.

### 12.1. Ví dụ response tách hai ý nghĩa

Kết quả validate-only:

```json
{
  "validationStatus": "VALID",
  "checks": [
    { "name": "schema", "status": "PASSED" },
    { "name": "customer", "status": "PASSED" },
    { "name": "product", "status": "PASSED" }
  ],
  "execution": "NOT_STARTED"
}
```

Kết quả thực thi:

```json
{
  "executionStatus": "REJECTED",
  "reasonCode": "INSUFFICIENT_STOCK",
  "message": "The available quantity changed before reservation."
}
```

Hai response có thể đúng cùng lúc: request vượt qua các kiểm tra trước đó, nhưng điều kiện tồn kho thay đổi trước khi reservation được thực hiện.

## 13. Liên hệ với lập trình khai báo

Trong lập trình khai báo, ta thường mô tả điều kiện, bất biến, trạng thái mong muốn hoặc tiêu chí mà một kết quả phải đáp ứng. Engine hoặc runtime chịu trách nhiệm diễn giải mô tả và thực hiện công việc theo mô hình của nó.

Validation là nơi các điều kiện được đánh giá: dữ liệu có đáp ứng schema không, trạng thái có cho phép chuyển đổi không, các invariant có còn đúng không.

Execution là nơi hệ thống thực hiện command: cập nhật dữ liệu, chuyển trạng thái, cấp phát tài nguyên hoặc gọi dịch vụ ngoài. Một mô tả khai báo có thể được engine dùng để lập kế hoạch, nhưng khi áp dụng trạng thái, hệ thống vẫn phải quản lý transaction, concurrency và side effects.

### 13.1. Quy tắc có thể khai báo, hành động vẫn có vòng đời

Ví dụ một policy có thể mô tả:

```text
approveInvoice is allowed when:
  invoice.status == SUBMITTED
  actor has permission "invoice:approve"
  invoice.total <= actor.approvalLimit
```

Policy engine có thể đánh giá điều kiện và trả quyết định cho phép/từ chối. Nhưng quyết định `ALLOW` không tự chuyển hóa đơn sang `APPROVED`. Command handler vẫn phải thực hiện chuyển trạng thái có kiểm soát, kiểm tra version và ghi audit.

Nếu điều kiện thay đổi giữa lúc policy trả `ALLOW` và lúc ghi, execution phải phát hiện xung đột hoặc đánh giá lại theo hợp đồng. Quyết định cho phép không phải giấy bảo đảm vô thời hạn.

### 13.2. Validation có thể được dùng trong nhiều đường thực thi

Cùng một quy tắc có thể được sử dụng bởi:

- UI để hiển thị sớm điều kiện.
- API để trả lỗi đầu vào.
- Batch job để lọc bản ghi trước khi xử lý.
- Command handler để bảo vệ hành động.
- Policy engine để quyết định quyền.

Tuy nhiên, nơi có trách nhiệm cuối cùng phải kiểm tra lại các điều kiện quan trọng tại ranh giới thay đổi trạng thái. Một kiểm tra ở UI không thể thay thế kiểm tra ở backend.

## 14. Thiết kế API rõ ràng giữa validate và execute

Nếu sản phẩm cần cho người dùng kiểm tra trước một hành động, có thể cung cấp endpoint riêng:

```http
POST /orders/validate
POST /orders
```

Endpoint validate trả kết quả kiểm tra và có thể kèm cảnh báo. Endpoint execute nhận command, thực hiện kiểm tra cần thiết lần cuối và thay đổi trạng thái.

Một API khác có thể dùng cùng endpoint với chế độ `dryRun`, nhưng phải làm rõ rằng chế độ đó không tạo thay đổi và không giữ tài nguyên. Nếu cần reservation, hãy đặt nó thành một hành động riêng với vòng đời và API tương ứng.

### 14.1. Không để tên endpoint gây hiểu nhầm

- `GET /orders/validate` thường không phù hợp nếu body chứa một command phức tạp; chọn phương thức và hợp đồng phù hợp.
- `POST /orders/validate` nên không tạo đơn hoặc giữ hàng nếu tên và tài liệu cam kết chỉ kiểm tra.
- `POST /orders` cần nêu rõ kết quả có thể là hoàn tất đồng bộ hay được tiếp nhận để xử lý bất đồng bộ.
- `POST /inventory/reservations` là một command có side effect và cần trả reservation ID/thời hạn.

### 14.2. Phân biệt lỗi dữ liệu và lỗi trạng thái

Có thể dùng mã lỗi khác nhau:

- `400` hoặc `422` cho dữ liệu không đáp ứng hợp đồng/điều kiện request theo quy ước API.
- `403` khi chủ thể không được phép thực hiện hành động.
- `404` khi tài nguyên không tồn tại hoặc được ẩn theo chính sách.
- `409` khi trạng thái hiện tại xung đột với hành động hoặc version đã gửi.
- `503` hoặc mã phù hợp cho dịch vụ phụ thuộc tạm thời không sẵn sàng.

Việc chọn status code cụ thể phụ thuộc hợp đồng API; điều quan trọng là client có thể phân biệt lỗi cần sửa payload, lỗi quyền, xung đột trạng thái và lỗi có thể thử lại.

## 15. Kiểm thử validation và execution riêng biệt

Hai trách nhiệm cần các loại kiểm thử khác nhau.

### 15.1. Kiểm thử validation

Kiểm tra:

- Dữ liệu hợp lệ được chấp nhận.
- Dữ liệu sai schema bị từ chối.
- Điều kiện miền tĩnh hoạt động đúng.
- Trạng thái hoặc policy không cho phép được báo đúng mã lỗi.
- Nhiều lỗi độc lập có thể được tổng hợp khi phù hợp.
- Validator không tạo side effect ngoài hợp đồng.

Với kiểm tra phụ thuộc trạng thái, dùng fixture hoặc test double có thể kiểm soát kết quả đọc. Cần ghi rõ kết quả phụ thuộc snapshot nào.

### 15.2. Kiểm thử execution

Kiểm tra:

- Command hợp lệ tạo đúng thay đổi trạng thái.
- Command bị từ chối không để lại thay đổi một phần ngoài hợp đồng.
- Transaction rollback khi bước nội bộ thất bại.
- Hai command cạnh tranh không phá invariant.
- Gửi lặp cùng idempotency key không tạo hiệu quả lặp.
- Outbox event được ghi cùng transaction và consumer xử lý lặp an toàn.
- Timeout hoặc lỗi ngoài được chuyển thành trạng thái có thể theo dõi.

### 15.3. Kiểm thử TOCTOU và concurrency

Viết integration test với hai request đồng thời cùng tranh một tài nguyên. Ví dụ, tồn kho có 5 đơn vị và hai request cùng đặt 4. Kết quả hợp lệ phải bảo đảm không có tổng reservation vượt 5.

Kiểm thử này cần database hoặc môi trường concurrency thực tế; mock repository đơn giản thường không chứng minh được transaction và khóa hoạt động đúng.

### 15.4. Kiểm thử side effects

Xác nhận email, message, webhook hoặc payment call chỉ được phát theo trạng thái đã xác định. Với transactional outbox, kiểm tra dữ liệu nghiệp vụ và outbox được commit cùng nhau. Với saga, kiểm tra cả bước bù trừ và retry.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Request hợp lệ nghĩa là hành động chắc chắn thành công. | Trạng thái, quyền hoặc tài nguyên có thể thay đổi trước execution. |
| Validation và execution chỉ là hai tên cho cùng một hàm. | Validation đánh giá điều kiện; execution thực hiện command và side effects. |
| Kiểm tra tồn kho trước khi đặt hàng là đủ. | Cần bảo vệ tồn kho tại thời điểm reservation/ghi bằng transaction hoặc cập nhật nguyên tử. |
| Dry-run bảo đảm apply sẽ thành công. | Dry-run chỉ phản ánh dữ liệu và điều kiện quan sát được tại thời điểm kiểm tra. |
| Hàm validate có thể giữ tài nguyên mà không cần đổi tên. | Reservation thay đổi trạng thái và cần được mô hình hóa như một command riêng. |
| Nếu transaction database commit thì email cũng được gửi nguyên tử. | Tác động ngoài database cần outbox, retry, idempotency hoặc compensation. |
| Client đã validate thì server không cần kiểm tra. | Client không phải ranh giới tin cậy; server phải bảo vệ quy tắc. |
| `ALLOW` từ policy có hiệu lực mãi. | Quyền và trạng thái có thể đổi; execution phải kiểm tra lại điều kiện cần thiết. |
| Retry một command luôn an toàn. | Cần idempotency hoặc cơ chế chống lặp để tránh thực hiện nhiều lần. |

## 17. Quy trình thiết kế từ validation đến execution

Khi triển khai một hành động nghiệp vụ, hãy đi theo các bước:

1. **Định nghĩa command:** nêu rõ ý định thay đổi, chủ thể và tài nguyên đích.
2. **Xác định hợp đồng dữ liệu:** schema, kiểu và trường bắt buộc.
3. **Liệt kê precondition:** điều kiện tĩnh, domain, authorization và trạng thái.
4. **Xác định invariant:** điều gì không được vi phạm dù có nhiều request đồng thời?
5. **Thiết kế validation sớm:** lỗi nào có thể phát hiện trước và thông báo ra sao?
6. **Thiết kế execution nguyên tử:** transaction, conditional update, khóa hoặc version check nào bảo vệ trạng thái?
7. **Thiết kế side effects:** outbox, idempotency, retry hoặc saga có cần thiết không?
8. **Định nghĩa kết quả:** phân biệt valid, rejected, conflict, pending, succeeded và failure.
9. **Kiểm thử riêng từng lớp:** schema/domain validation, command execution, concurrency và side effects.
10. **Ghi nhận và quan sát:** audit actor, command ID, correlation ID, trạng thái và lý do thất bại mà không làm lộ dữ liệu nhạy cảm.

## Kết luận

Validation xác nhận dữ liệu hoặc yêu cầu đáp ứng những điều kiện đã định nghĩa trong phạm vi và thời điểm kiểm tra. Execution thực hiện command, thay đổi trạng thái và quản lý các tác động liên quan. Một yêu cầu vượt qua validation không phải cam kết rằng hành động sẽ thành công, nhất là khi điều kiện phụ thuộc tồn kho, số dư, quyền hoặc trạng thái có thể thay đổi.

Thiết kế tốt tách kiểm tra sớm khỏi hành động, nhưng vẫn bảo vệ precondition và invariant tại ranh giới ghi bằng transaction, cập nhật nguyên tử hoặc cơ chế đồng thời phù hợp. Khi có side effect bên ngoài, cần idempotency, outbox, retry hoặc compensation theo yêu cầu. Phân biệt rõ hai giai đoạn giúp hệ thống khai báo dễ giải thích, tránh thay đổi ngoài ý muốn và giữ tính đúng đắn khi nhiều hành động xảy ra đồng thời.
