# Chọn mô hình phù hợp với quy tắc hoặc tương tác cần kiểm tra

Thiết kế kiểm thử hiệu quả bắt đầu bằng việc hiểu **hành vi nào cần được kiểm chứng**. Có yêu cầu tập trung vào miền giá trị đầu vào, có yêu cầu phụ thuộc vào nhiều điều kiện, có yêu cầu mô tả vòng đời trạng thái, và có yêu cầu chỉ đúng khi nhiều thành phần phối hợp theo một trình tự nhất định. Mỗi dạng hành vi cần một cách mô hình hóa phù hợp để người kiểm thử nhìn thấy các trường hợp cần kiểm tra và xác định được kết quả mong đợi.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, mô hình hóa hành vi giúp chuyển yêu cầu và quy tắc nghiệp vụ thành test case có dữ liệu, kỳ vọng và liên kết truy vết rõ ràng. Các mô hình thường dùng gồm phân lớp tương đương, phân tích giá trị biên, bảng quyết định, mô hình chuyển trạng thái, luồng nghiệp vụ và sơ đồ tương tác. Không có một mô hình duy nhất phù hợp cho mọi yêu cầu. Việc lựa chọn phụ thuộc vào hình dạng của quy tắc, đối tượng cần quan sát và rủi ro nếu hành vi sai.

## 1. Mô hình hóa để làm rõ hành vi cần kiểm tra

Mô hình kiểm thử là cách biểu diễn có cấu trúc một phần hành vi của hệ thống. Mô hình có thể dùng bảng, sơ đồ, tập hợp lớp dữ liệu hoặc chuỗi sự kiện. Nó giúp:

- Làm rõ điều kiện, dữ liệu, trạng thái và tương tác liên quan đến yêu cầu.
- Nhận diện các nhánh, trường hợp biên, chuyển đổi hợp lệ và tình huống lỗi.
- Giải thích vì sao một test case cần tồn tại và nó kiểm chứng quy tắc nào.
- Giảm việc bỏ sót trường hợp do chỉ đọc mô tả nghiệp vụ bằng văn bản.
- Tạo cơ sở để trao đổi với chủ sở hữu nghiệp vụ, nhà phát triển và các bên tích hợp.

Một mô hình luôn có phạm vi và mức trừu tượng nhất định. Sơ đồ vòng đời đơn hàng có thể mô tả các trạng thái nghiệp vụ nhưng không cần mô tả mọi lời gọi API. Sơ đồ trình tự có thể mô tả thông điệp giữa các dịch vụ nhưng không nhất thiết liệt kê toàn bộ giá trị hợp lệ của một trường dữ liệu. Mô hình tốt là mô hình thể hiện đủ thông tin để suy ra và đánh giá các trường hợp kiểm thử thuộc phạm vi.

Trước khi vẽ sơ đồ hoặc lập bảng, hãy xác định bốn điều:

1. **Đối tượng được kiểm tra:** một trường dữ liệu, một quy tắc nghiệp vụ, một thực thể có vòng đời hay một luồng đi qua nhiều thành phần?
2. **Tác nhân hoặc sự kiện kích hoạt:** người dùng nhập dữ liệu, một lệnh được gọi, thời gian hết hạn hay một dịch vụ gửi sự kiện?
3. **Điều kiện chi phối:** giá trị đầu vào, tổ hợp điều kiện, trạng thái hiện tại, quyền truy cập hay thứ tự tương tác?
4. **Kết quả có thể quan sát:** phản hồi, dữ liệu được lưu, trạng thái mới, thông điệp gửi đi hoặc tác động đến tài nguyên?

Nếu chưa trả lời được những câu hỏi này, cần làm rõ yêu cầu trước khi xây dựng mô hình. Mô hình không thể bù đắp cho quy tắc nghiệp vụ còn mơ hồ.

## 2. Chọn mô hình theo hình dạng của hành vi

Bảng dưới đây là điểm bắt đầu để lựa chọn mô hình chính. Một yêu cầu phức tạp có thể cần nhiều mô hình bổ trợ.

| Câu hỏi cần trả lời | Mô hình phù hợp | Trường hợp kiểm thử có thể suy ra |
|---|---|---|
| Đầu vào được chia thành những nhóm hợp lệ và không hợp lệ nào? | Phân lớp tương đương | Đại diện từ mỗi lớp có cách xử lý khác nhau |
| Lỗi có thể xảy ra ở điểm chuyển giữa các miền giá trị nào? | Phân tích giá trị biên | Giá trị ngay dưới, tại và ngay trên biên |
| Kết quả phụ thuộc vào tổ hợp nhiều điều kiện nào? | Bảng quyết định | Mỗi quy tắc hoặc tổ hợp điều kiện tạo ra hành động khác nhau |
| Hành vi phụ thuộc vào trạng thái hiện tại và sự kiện nào? | Mô hình chuyển trạng thái | Trạng thái hợp lệ, chuyển đổi hợp lệ và chuyển đổi bị cấm |
| Quy trình có những nhánh và đường đi nghiệp vụ nào? | Lưu đồ hoặc mô hình hoạt động | Đường đi chính, nhánh thay thế, nhánh lỗi và điểm hội tụ |
| Các tác nhân hoặc thành phần trao đổi thông điệp theo thứ tự nào? | Sơ đồ trình tự hoặc mô hình tương tác | Thứ tự gọi, phản hồi, timeout, thử lại và sự kiện đến muộn |

### Đầu vào và miền giá trị: phân lớp tương đương, giá trị biên

Chọn phân lớp tương đương (*equivalence partitioning*) khi nhiều giá trị được kỳ vọng xử lý theo cùng một quy tắc. Mỗi lớp là một nhóm giá trị có cùng cách xử lý trong phạm vi đang xét. Chọn phân tích giá trị biên (*boundary value analysis*) khi lỗi có khả năng tập trung ở giới hạn giữa các lớp, chẳng hạn ngưỡng số lượng, độ dài chuỗi, hạn mức hoặc thời điểm hiệu lực.

Ví dụ, số lượng sản phẩm trong một đơn hàng phải là số nguyên từ 1 đến 20. Có thể chia thành lớp hợp lệ `1..20`, lớp thấp hơn 1, lớp cao hơn 20 và lớp sai kiểu. Sau đó kiểm tra các giá trị biên `0`, `1`, `2`, `19`, `20`, `21`. Phân lớp giúp chọn đại diện cho từng miền; phân tích biên tập trung vào điểm dễ có lỗi so sánh hoặc kiểm tra giới hạn.

Hai kỹ thuật này thích hợp khi câu hỏi chính là “giá trị nào được chấp nhận?”. Chúng không đủ để mô tả một quyết định phụ thuộc đồng thời vào quyền người dùng, trạng thái tài khoản và điều kiện của sản phẩm. Khi nhiều điều kiện cùng chi phối kết quả, hãy bổ sung bảng quyết định.

### Tổ hợp điều kiện: bảng quyết định

Chọn bảng quyết định (*decision table*) khi một hành động phụ thuộc vào nhiều điều kiện có thể kết hợp. Mỗi cột quy tắc biểu diễn một tổ hợp điều kiện và kết quả tương ứng. Mô hình này đặc biệt hữu ích cho chính sách giảm giá, phân quyền, điều kiện phê duyệt, phí vận chuyển và quy tắc chấp nhận giao dịch.

Bảng quyết định giúp nhìn thấy:

- Những tổ hợp điều kiện tạo ra hành động khác nhau.
- Những điều kiện không ảnh hưởng đến một quy tắc cụ thể (ký hiệu `–`, thường gọi là *don't care*).
- Những tổ hợp chưa được mô tả hoặc quy tắc mâu thuẫn.
- Những trường hợp cần xác nhận thứ tự ưu tiên khi nhiều điều kiện cùng không đạt.

Nếu một yêu cầu chỉ có một ngưỡng số lượng, bảng quyết định có thể quá nặng; phân tích giá trị biên đơn giản hơn. Ngược lại, nếu kết quả phụ thuộc vào nhiều điều kiện độc lập, một danh sách vài ví dụ rời rạc dễ bỏ sót tổ hợp hơn bảng quyết định.

### Vòng đời và sự kiện: mô hình chuyển trạng thái

Chọn mô hình chuyển trạng thái (*state transition model*) khi cùng một sự kiện có thể tạo ra kết quả khác nhau tùy trạng thái hiện tại, hoặc khi hệ thống phải kiểm soát thứ tự các bước trong vòng đời đối tượng. Ví dụ: đơn hàng, yêu cầu hoàn tiền, tài khoản, đăng ký khóa học, phiếu hỗ trợ hoặc quy trình phê duyệt.

Mô hình cần xác định trạng thái, sự kiện kích hoạt, điều kiện bảo vệ (*guard*), trạng thái kế tiếp và tác động đi kèm. Từ đó có thể kiểm tra cả trạng thái lẫn chuyển đổi. Mô hình này đặc biệt quan trọng khi có thao tác lặp, sự kiện đến trễ, chuyển đổi bị cấm hoặc xử lý đồng thời.

Nếu câu hỏi chính là “người dùng hoặc dịch vụ nào gọi thành phần nào trước?”, sơ đồ trình tự sẽ thể hiện rõ hơn. Mô hình trạng thái mô tả vòng đời của đối tượng; sơ đồ trình tự mô tả sự trao đổi giữa các bên trong một kịch bản.

### Đường đi nghiệp vụ: lưu đồ hoặc mô hình hoạt động

Chọn lưu đồ hoặc mô hình hoạt động (*activity model*) khi cần mô tả các bước, nhánh lựa chọn, điều kiện rẽ nhánh và điểm hội tụ của một quy trình. Mô hình này giúp xác định các kịch bản đầu-cuối như tạo đơn, xác nhận thông tin, thanh toán, xử lý thất bại và gửi thông báo.

Mô hình hoạt động phù hợp để kiểm tra đường đi chính, đường đi thay thế, nhánh lỗi và các điểm có thể bị bỏ qua. Nó không thay thế bảng quyết định khi cần liệt kê chính xác các tổ hợp điều kiện, cũng không thay thế mô hình trạng thái khi cần kiểm tra những sự kiện đến từ nhiều thời điểm trong vòng đời.

### Tương tác giữa các thành phần: sơ đồ trình tự

Chọn sơ đồ trình tự (*sequence diagram*) khi hành vi phụ thuộc vào thứ tự thông điệp giữa người dùng, giao diện, API, dịch vụ nội bộ, hệ thống ngoài hoặc hàng đợi sự kiện. Mô hình giúp xác định ai khởi tạo hành động, ai phản hồi, bước nào đồng bộ, bước nào bất đồng bộ và điều gì xảy ra nếu một bên không phản hồi.

Sơ đồ trình tự đặc biệt hữu ích để thiết kế kiểm thử cho timeout, thử lại, thông điệp trùng lặp, phản hồi sai thứ tự, dịch vụ phụ thuộc không sẵn sàng và lỗi một phần. Nếu chỉ kiểm tra kết quả cuối trên giao diện, các lỗi về thứ tự hoặc tác động phụ giữa các thành phần có thể không được phát hiện.

## 3. Ví dụ chọn mô hình cho quy tắc áp dụng mã giảm giá

Giả sử một cửa hàng trực tuyến có quy tắc: mã giảm giá chỉ được áp dụng khi mã đang hoạt động, thời điểm hiện tại nằm trong thời hạn hiệu lực, tổng tiền hàng đủ mức tối thiểu và giỏ hàng có ít nhất một sản phẩm thuộc danh mục được áp dụng. Khi tất cả điều kiện đều đúng, hệ thống tính giảm giá theo cấu hình mã. Nếu bất kỳ điều kiện nào không đạt, hệ thống từ chối áp dụng mã và không thay đổi tổng tiền.

Đây là một quy tắc có nhiều điều kiện kết hợp, vì vậy bảng quyết định là mô hình chính. Nếu thời hạn hiệu lực có điểm bắt đầu và kết thúc cụ thể, phân tích giá trị biên là mô hình bổ trợ. Nếu mã giảm giá có trạng thái như `ACTIVE`, `EXHAUSTED` hoặc `EXPIRED`, mô hình chuyển trạng thái có thể cần thiết để kiểm tra vòng đời mã.

### Bảng quyết định minh họa

| Điều kiện / quy tắc | R1 | R2 | R3 | R4 | R5 |
|---|:---:|:---:|:---:|:---:|:---:|
| Mã giảm giá đang hoạt động | Có | Không | Có | Có | Có |
| Thời điểm nằm trong hạn sử dụng | Có | – | Không | Có | Có |
| Tổng tiền đạt mức tối thiểu | Có | – | – | Không | Có |
| Giỏ hàng có sản phẩm đủ điều kiện | Có | – | – | – | Không |
| **Hành động** | Áp dụng mã | Từ chối | Từ chối | Từ chối | Từ chối |

Các quy tắc R2 đến R5 lần lượt cô lập một điều kiện không đạt để xác định nguyên nhân từ chối. Dấu `–` cho biết điều kiện đó không cần xét trong quy tắc đang mô tả. Nếu hệ thống phải hiển thị thông báo cụ thể theo từng nguyên nhân, mỗi nguyên nhân cần có kết quả mong đợi riêng. Nếu nhiều điều kiện cùng không đạt, thứ tự ưu tiên thông báo phải được quy định trước; không nên suy đoán từ bảng.

### Bổ sung kiểm thử biên cho thời hạn và giá trị đơn hàng

Giả sử mã giảm giá có hiệu lực trong khoảng `[2026-12-01 00:00, 2026-12-31 00:00)` theo múi giờ được quy định, và yêu cầu tổng tiền tối thiểu là 500.000 đồng. Có thể thiết kế các trường hợp sau:

| ID | Dữ liệu hoặc thời điểm | Kết quả mong đợi |
|---|---|---|
| COUPON-01 | Đúng thời điểm bắt đầu hiệu lực; tổng tiền 500.000 đồng; có sản phẩm đủ điều kiện | Chấp nhận áp dụng mã |
| COUPON-02 | Ngay trước thời điểm bắt đầu hiệu lực | Từ chối vì chưa đến thời hạn |
| COUPON-03 | Đúng thời điểm kết thúc hiệu lực | Từ chối vì thời điểm kết thúc không thuộc khoảng hiệu lực |
| COUPON-04 | Tổng tiền 499.999 đồng; các điều kiện khác hợp lệ | Từ chối vì chưa đạt mức tối thiểu |
| COUPON-05 | Tổng tiền 500.000 đồng; các điều kiện khác hợp lệ | Chấp nhận áp dụng mã |

Khi thực thi, cần cố định múi giờ và độ chính xác của thời gian. Nếu hệ thống làm tròn tổng tiền trước khi so ngưỡng, quy tắc làm tròn phải được xác nhận và kiểm tra riêng. Giá trị biên chỉ có ý nghĩa khi người thiết kế biết chính xác đơn vị và quy tắc so sánh.

## 4. Ví dụ chọn mô hình cho vòng đời đơn hàng

Một đơn hàng có thể trải qua các trạng thái `DRAFT`, `PENDING_PAYMENT`, `PAID`, `PACKING`, `SHIPPED`, `DELIVERED`, `CANCELLED` và `REFUNDED`. Hành vi phụ thuộc vào trạng thái hiện tại và sự kiện như thanh toán thành công, thanh toán thất bại, hết hạn thanh toán, xác nhận đóng gói, giao hàng hoặc chấp nhận hoàn tiền. Vì vậy, mô hình chuyển trạng thái là mô hình chính.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: Xác nhận đặt hàng
    PENDING_PAYMENT --> PAID: Thanh toán thành công
    PENDING_PAYMENT --> CANCELLED: Thanh toán thất bại hoặc hết hạn
    PAID --> PACKING: Bắt đầu chuẩn bị hàng
    PACKING --> SHIPPED: Bàn giao đơn vị vận chuyển
    SHIPPED --> DELIVERED: Xác nhận giao thành công
    PAID --> REFUNDED: Hoàn tiền được chấp nhận
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
```

Sơ đồ là ví dụ giản lược. Quy tắc thực tế có thể cho phép hủy ở một số trạng thái trước khi giao, hoặc yêu cầu thêm trạng thái `RETURN_REQUESTED`. Những chuyển đổi đó phải lấy từ nghiệp vụ đã xác nhận.

### Suy ra trường hợp kiểm thử chuyển trạng thái

| ID | Trạng thái trước | Sự kiện | Kết quả mong đợi |
|---|---|---|---|
| ORDER-01 | `PENDING_PAYMENT` | Nhận xác nhận thanh toán thành công hợp lệ | Chuyển sang `PAID`; ghi nhận giao dịch thanh toán tương ứng |
| ORDER-02 | `PENDING_PAYMENT` | Hết thời hạn thanh toán | Chuyển sang `CANCELLED`; giải phóng hàng đã giữ theo đúng quy tắc |
| ORDER-03 | `CANCELLED` | Nhận lại sự kiện thanh toán thành công đến muộn | Xử lý theo chính sách sự kiện đến muộn; không tự chuyển trạng thái nếu chuyển đổi đó không được cho phép |
| ORDER-04 | `SHIPPED` | Nhận xác nhận giao thành công | Chuyển sang `DELIVERED`; lưu thời điểm giao |
| ORDER-05 | `DELIVERED` | Nhận yêu cầu chuyển lại sang `PACKING` | Từ chối hoặc xử lý theo quy trình điều chỉnh đã phê duyệt; không âm thầm quay lui trạng thái |
| ORDER-06 | `PAID` | Nhận cùng một thông điệp xác nhận thanh toán hai lần | Chỉ ghi nhận một giao dịch logic; không nhân đôi số tiền hoặc tác động đơn hàng |

Khi thiết kế test case, nên phân biệt ba mức bao phủ:

- **Bao phủ trạng thái:** mỗi trạng thái quan trọng đã được đi tới ít nhất một lần.
- **Bao phủ chuyển đổi:** mỗi chuyển đổi hợp lệ và các chuyển đổi không hợp lệ quan trọng đã được kiểm tra.
- **Bao phủ chuỗi chuyển đổi:** kiểm tra các cặp hoặc chuỗi sự kiện liên tiếp để phát hiện lỗi chỉ xuất hiện khi một số bước xảy ra theo thứ tự nhất định.

Bao phủ trạng thái không đảm bảo bao phủ chuyển đổi. Ví dụ, test suite có thể đi qua cả `PAID` và `CANCELLED` nhưng chưa từng kiểm tra sự kiện hết hạn đến sau khi thanh toán thành công. Với nghiệp vụ rủi ro cao, cần xác định rõ mức bao phủ mong muốn trước khi thực thi.

## 5. Ví dụ chọn mô hình cho tương tác thanh toán

Một giao dịch thanh toán thường đi qua nhiều thành phần: người mua, giao diện, dịch vụ đơn hàng, dịch vụ tồn kho và cổng thanh toán. Sơ đồ trình tự giúp xác định thứ tự trao đổi và các điểm có thể xảy ra lỗi.

```mermaid
sequenceDiagram
    actor Buyer as Người mua
    participant Web as Giao diện
    participant Order as Dịch vụ đơn hàng
    participant Stock as Dịch vụ tồn kho
    participant Pay as Cổng thanh toán
    Buyer->>Web: Xác nhận đặt hàng
    Web->>Order: Tạo yêu cầu đơn hàng
    Order->>Stock: Giữ sản phẩm
    Stock-->>Order: Kết quả giữ hàng
    Order->>Pay: Khởi tạo thanh toán
    Pay-->>Order: Thông tin phiên thanh toán
    Order-->>Web: Trả thông tin thanh toán
    Buyer->>Pay: Hoàn tất thanh toán
    Pay-->>Order: Sự kiện thanh toán
    Order->>Order: Kiểm tra giao dịch và cập nhật đơn
    Order-->>Web: Trạng thái đơn hàng
```

Sơ đồ trên mô tả đường đi thành công. Từ đây, nhóm kiểm thử có thể bổ sung các nhánh lỗi và bất đồng bộ:

- Dịch vụ tồn kho không giữ được sản phẩm: đơn hàng không được chuyển sang bước thanh toán theo quy tắc đã xác nhận.
- Cổng thanh toán không phản hồi: kiểm tra timeout, trạng thái đơn hàng và cách thử lại.
- Thanh toán thành công nhưng thông điệp gửi về bị trễ: kiểm tra trạng thái trung gian và khả năng đối soát.
- Cùng một thông điệp được gửi nhiều lần: kiểm tra tính idempotent, tức xử lý lặp không tạo thêm tác động nghiệp vụ.
- Phản hồi thất bại đến sau phản hồi thành công: kiểm tra quy tắc xác thực giao dịch và thứ tự sự kiện.
- Dịch vụ đơn hàng cập nhật thành công nhưng gửi thông báo thất bại: kiểm tra khả năng thử lại thông báo mà không tạo đơn hàng trùng.

Sơ đồ trình tự giúp xác định **thứ tự và trách nhiệm giữa các thành phần**. Mô hình trạng thái bổ sung câu trả lời về **trạng thái đơn hàng được phép sau mỗi sự kiện**. Hai mô hình này kết hợp sẽ tạo ra test case chặt chẽ hơn so với chỉ kiểm tra một phản hồi cuối cùng.

## 6. Kết hợp các mô hình cho một yêu cầu

Một yêu cầu thực tế thường chứa nhiều dạng hành vi. Ví dụ “người mua có thể thanh toán đơn hàng trong thời hạn, với số tiền đúng và chỉ một lần” có ít nhất bốn khía cạnh:

| Khía cạnh cần kiểm tra | Mô hình chính | Mô hình bổ trợ |
|---|---|---|
| Số tiền thanh toán phải khớp số tiền phải thu | Phân lớp tương đương và giá trị biên | Bảng quyết định nếu còn điều kiện về phí hoặc giảm giá |
| Đơn hàng chỉ được thanh toán khi ở trạng thái cho phép | Bảng quyết định hoặc mô hình chuyển trạng thái | Phân lớp cho trạng thái đầu vào |
| Đơn hàng chuyển trạng thái theo kết quả thanh toán | Mô hình chuyển trạng thái | Sơ đồ trình tự cho thông điệp từ cổng thanh toán |
| Không ghi nhận thanh toán hai lần | Mô hình chuyển trạng thái và sơ đồ trình tự | Kiểm thử rủi ro với thông điệp lặp, đến trễ và đồng thời |

Không nên cố nhồi mọi chi tiết vào một sơ đồ. Hãy dùng mô hình chính để trả lời câu hỏi trọng tâm, sau đó liên kết mô hình bổ trợ bằng cùng một mã yêu cầu, sự kiện hoặc test condition. Cách này giữ cho mỗi mô hình dễ đọc mà vẫn bảo đảm các góc nhìn khớp nhau.

Một cách kiểm tra tính nhất quán là đối chiếu cùng một kịch bản giữa các mô hình. Nếu sơ đồ trình tự cho thấy cổng thanh toán có thể gửi sự kiện thành công sau khi đơn đã hết hạn, mô hình trạng thái phải quy định hệ thống xử lý chuyển đổi đó ra sao. Nếu bảng quyết định cho phép thanh toán khi đơn đã hủy nhưng mô hình trạng thái cấm chuyển từ `CANCELLED` sang `PAID`, hai mô hình đang mâu thuẫn và cần được làm rõ.

## 7. Chọn độ sâu mô hình theo rủi ro

Không phải mọi quy tắc đều cần mô hình chi tiết như nhau. Kiểm thử theo rủi ro giúp xác định phần nào cần mô hình hóa sâu, phần nào cần nhiều tổ hợp hơn và phần nào cần kiểm tra tương tác ở mức đầu-cuối.

Đánh giá rủi ro có thể xem xét:

- **Tác động:** lỗi có làm mất tiền, sai dữ liệu, lộ thông tin, vượt hạn mức hoặc gián đoạn hoạt động không?
- **Khả năng xảy ra:** logic có nhiều nhánh, thay đổi thường xuyên, phụ thuộc dịch vụ ngoài hoặc từng phát sinh lỗi không?
- **Khả năng phát hiện:** lỗi có thể bị bỏ qua trong thời gian dài hoặc chỉ xuất hiện trong dữ liệu đối soát không?

Ví dụ, với thanh toán, nhóm nên ưu tiên kiểm tra sự kiện trùng, đến muộn, sai số tiền và lỗi một phần vì chúng có thể tạo ra sai lệch tài chính. Với một nhãn mô tả ít ảnh hưởng, kiểm tra đường đi chính và các giá trị đầu vào cơ bản có thể là đủ trong phạm vi đã thống nhất.

Rủi ro không thay đổi ý nghĩa của mô hình; nó quyết định **mô hình cần chi tiết đến đâu và cần kiểm tra bao phủ ở mức nào**. Có thể dùng một bảng quyết định rút gọn cho tính năng ít rủi ro, nhưng cần kiểm tra đầy đủ các tổ hợp quan trọng cho quy tắc ảnh hưởng đến quyền, tiền hoặc dữ liệu không thể khôi phục.

## 8. Quy trình lựa chọn và xây dựng mô hình

Áp dụng quy trình sau cho một yêu cầu hoặc nhóm quy tắc:

1. **Tách hành vi cần kiểm chứng.** Xác định đầu vào, điều kiện, trạng thái, đường đi và thành phần tham gia. Không gộp nhiều hành vi độc lập thành một câu kiểm thử chung.
2. **Xác định câu hỏi trọng tâm.** Hành vi phụ thuộc chủ yếu vào giá trị, tổ hợp điều kiện, trạng thái, luồng nghiệp vụ hay thứ tự tương tác?
3. **Chọn mô hình chính.** Dùng phân lớp và giá trị biên cho miền dữ liệu; bảng quyết định cho tổ hợp điều kiện; mô hình trạng thái cho vòng đời; lưu đồ cho đường đi; sơ đồ trình tự cho thông điệp.
4. **Chọn mô hình bổ trợ khi cần.** Bổ sung mô hình nếu một góc nhìn chưa thể hiện được điều kiện, trạng thái hoặc tác động phụ quan trọng.
5. **Ghi rõ quy tắc và giả định.** Mô tả ý nghĩa từng trạng thái, điều kiện, nhánh, sự kiện, đơn vị và điểm biên. Đưa các điểm chưa rõ cho chủ sở hữu nghiệp vụ xác nhận.
6. **Xác định mục tiêu bao phủ.** Chọn lớp, biên, quy tắc, trạng thái, chuyển đổi, đường đi hoặc thông điệp cần kiểm tra dựa trên phạm vi và rủi ro.
7. **Suy ra test condition và test case.** Mỗi trường hợp cần có tiền điều kiện, dữ liệu, thao tác, kết quả mong đợi và nguồn truy vết.
8. **Đối chiếu tính nhất quán.** Kiểm tra các mô hình có mâu thuẫn hay bỏ sót tình huống giao nhau không; rà soát cả đường đi thành công, từ chối và lỗi.
9. **Cập nhật khi quy tắc đổi.** Xác định mô hình, test case và bằng chứng nào bị ảnh hưởng; giữ liên kết để có thể chạy lại kiểm thử phù hợp.

### Mẫu ghi nhận quyết định chọn mô hình

| Trường | Nội dung cần ghi |
|---|---|
| Mã yêu cầu | Mã duy nhất hoặc liên kết tới yêu cầu gốc |
| Hành vi cần kiểm tra | Mô tả ngắn hành vi và phạm vi |
| Dạng phụ thuộc | Giá trị, tổ hợp điều kiện, trạng thái, luồng hoặc tương tác |
| Mô hình chính | Tên mô hình và lý do lựa chọn |
| Mô hình bổ trợ | Mô hình bổ sung và góc nhìn nó làm rõ |
| Mục tiêu bao phủ | Lớp, biên, quy tắc, trạng thái, chuyển đổi hoặc thông điệp cần kiểm tra |
| Oracle | Nguồn xác thực kết quả mong đợi |
| Rủi ro và giả định | Tác động, khả năng xảy ra, điểm chưa được xác nhận |
| Liên kết test case | ID các test condition và test case được suy ra |

## 9. Sai lầm thường gặp khi chọn mô hình

- **Dùng một mô hình cho mọi loại yêu cầu.** Bảng quyết định không thể diễn tả đầy đủ thứ tự thông điệp; sơ đồ trình tự cũng không thay thế phân tích miền giá trị.
- **Chọn mô hình theo thói quen thay vì theo câu hỏi kiểm thử.** Hãy xác định hành vi phụ thuộc vào điều gì trước khi chọn công cụ biểu diễn.
- **Vẽ quá nhiều chi tiết không liên quan.** Mô hình khó đọc sẽ che khuất các nhánh quan trọng và làm việc rà soát tốn thời gian.
- **Chỉ mô hình hóa đường đi thành công.** Cần xem xét nhánh từ chối, lỗi, timeout, thử lại, sự kiện lặp và chuyển đổi không hợp lệ khi chúng thuộc phạm vi.
- **Bỏ qua điều kiện bảo vệ và tác động phụ.** Một chuyển trạng thái có thể đúng về nhãn nhưng sai về dữ liệu, tài nguyên hoặc quyền.
- **Không thống nhất thuật ngữ và trạng thái.** Cùng một trạng thái có tên khác nhau trong các mô hình sẽ làm sai test case và truy vết.
- **Coi mọi tổ hợp là hợp lệ.** Cần đánh dấu tổ hợp không thể xảy ra, điều kiện không áp dụng và quy tắc chưa rõ; không tự tạo hành vi cho các trường hợp chưa được xác nhận.
- **Không cập nhật mô hình khi yêu cầu thay đổi.** Test case có thể tiếp tục kiểm tra một hành vi đã lỗi thời nếu liên kết truy vết không được duy trì.

## 10. Tự rà soát trước khi chuyển sang thiết kế test case

Trước khi sử dụng mô hình để tạo test case, hãy xác nhận:

- Mô hình trả lời đúng câu hỏi cần kiểm chứng và có phạm vi rõ ràng.
- Các đầu vào, điều kiện, trạng thái, sự kiện và thành phần liên quan đã được xác định.
- Mô hình thể hiện cả nhánh quan trọng, trường hợp biên và tình huống lỗi thuộc phạm vi.
- Những tổ hợp không thể xảy ra hoặc chưa được xác nhận đã được ghi rõ.
- Các trạng thái và chuyển đổi có ý nghĩa nhất quán giữa các mô hình.
- Kết quả mong đợi có thể quan sát và có nguồn xác thực.
- Mục tiêu bao phủ phản ánh mức rủi ro của hành vi.
- Có thể lần từ từng test case về mô hình và yêu cầu gốc.

Khi mô hình đã được rà soát, người kiểm thử có thể dùng nó để tạo dữ liệu, bước thực hiện và kết quả mong đợi một cách nhất quán. Việc chọn đúng mô hình giúp tập trung vào các nhánh có ý nghĩa, phát hiện sớm điểm mơ hồ trong quy tắc và duy trì khả năng truy vết khi hệ thống thay đổi.
