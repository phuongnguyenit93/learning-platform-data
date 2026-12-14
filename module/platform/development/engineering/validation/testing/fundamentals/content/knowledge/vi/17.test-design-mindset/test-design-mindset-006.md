# Kiểm tra luồng sử dụng thông thường, ngoại lệ và khôi phục

**Chương:** Tư duy thiết kế ca  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt luồng sử dụng thông thường, luồng thay thế, luồng ngoại lệ và tình huống lỗi kỹ thuật.
2. Xác định kết quả mong đợi cho cả đường đi thành công lẫn các nhánh rẽ có điều kiện.
3. Phân tích trạng thái, điều kiện trước, hành động, hậu điều kiện và bất biến của một hành trình.
4. Thiết kế ca kiểm thử cho dữ liệu không hợp lệ, quyền không đủ, tài nguyên thiếu, timeout, retry và gián đoạn.
5. Kiểm tra khả năng phục hồi: hệ thống có giữ tính nhất quán, cho phép tiếp tục an toàn và tránh tác động trùng hay không.
6. Chọn điểm kiểm tra và bằng chứng phù hợp để xác minh kết quả ở các bước quan trọng.
7. Xây dựng bộ kiểm thử cân bằng theo rủi ro, tránh chỉ kiểm tra happy path hoặc tạo một test khổng lồ khó chẩn đoán.

## 1. Vì sao chỉ kiểm tra luồng thành công là chưa đủ?

Hãy xem một hành trình đặt hàng trực tuyến. Người mua chọn sản phẩm còn hàng, nhập địa chỉ hợp lệ, áp dụng mã giảm giá còn hiệu lực và thanh toán thành công. Nếu test chạy đúng chuỗi thao tác này, nó cho biết hệ thống xử lý được một tình huống phổ biến.

Nhưng người dùng có thể nhập sai mã bưu chính, sản phẩm vừa hết hàng, thẻ bị từ chối, kết nối bị ngắt sau khi cổng thanh toán đã xử lý giao dịch, hoặc người mua bấm nút thanh toán hai lần. Một hệ thống tốt cần phản hồi đúng trong cả những trường hợp đó.

Thiết kế kiểm thử cần xem xét ít nhất bốn nhóm luồng:

- **Luồng thông thường (normal flow):** hành trình phổ biến, điều kiện hợp lệ và kết quả mong đợi chính.
- **Luồng thay thế (alternate flow):** một cách hoàn thành hợp lệ khác, hoặc một nhánh nghiệp vụ được yêu cầu.
- **Luồng ngoại lệ (exception flow):** tình huống không đáp ứng điều kiện hoặc có vấn đề cần xử lý theo quy tắc.
- **Luồng khôi phục (recovery flow):** cách tiếp tục, thử lại, hoàn tác hoặc đưa hệ thống về trạng thái an toàn sau gián đoạn.

Các nhóm này có thể giao nhau. Ví dụ, thanh toán bằng ví điện tử thay cho thẻ là một luồng thay thế hợp lệ; thanh toán bị từ chối là luồng ngoại lệ; kết nối bị ngắt sau khi giao dịch đã được xử lý rồi người dùng kiểm tra trạng thái là luồng khôi phục.

**Mục tiêu của bài kiểm thử không chỉ là chứng minh hành động thành công.** Cần xác minh hệ thống xử lý đúng các điều kiện khác nhau, bảo vệ dữ liệu và trạng thái, thông báo phù hợp, đồng thời có cách phục hồi an toàn khi công việc bị gián đoạn.

## 2. Phân biệt bốn nhóm luồng

| Nhóm luồng | Đặc điểm | Ví dụ đặt hàng | Câu hỏi kiểm thử |
|---|---|---|---|
| Thông thường | Điều kiện phổ biến, dữ liệu hợp lệ, không có sự cố | Mua sản phẩm còn hàng và thanh toán được duyệt | Hành trình chính có hoàn tất đúng không? |
| Thay thế | Nhánh hợp lệ khác với đường chính | Dùng mã khuyến mãi hoặc chọn nhận tại cửa hàng | Nhánh này có tạo đúng kết quả và trạng thái không? |
| Ngoại lệ | Điều kiện không hợp lệ hoặc sự cố ngăn hành động | Mã hết hạn, thiếu quyền, gateway từ chối | Hệ thống từ chối hoặc xử lý tình huống đúng quy tắc không? |
| Khôi phục | Tiếp tục hoặc ổn định lại sau gián đoạn | Retry sau timeout, khôi phục reservation | Có thể tiếp tục an toàn mà không mất hoặc lặp tác động không? |

### 2.1. Luồng thay thế không nhất thiết là lỗi

Người dùng có thể chọn thanh toán bằng thẻ, ví điện tử hoặc chuyển khoản. Nếu tất cả đều được sản phẩm hỗ trợ, mỗi lựa chọn là một nhánh hợp lệ có điều kiện và hậu điều kiện riêng. Test không nên đánh dấu FAIL chỉ vì người dùng không đi theo đường chính.

### 2.2. Luồng ngoại lệ không nhất thiết là lỗi phần mềm

Một thẻ bị từ chối có thể là kết quả nghiệp vụ bình thường. Hệ thống làm đúng khi hiển thị trạng thái từ chối, giữ đơn ở trạng thái phù hợp và không ghi nhận thanh toán thành công. Kết quả của test là PASS nếu hành vi từ chối đúng expected.

### 2.3. Luồng khôi phục kiểm tra điều gì xảy ra sau vấn đề

Một timeout không cho biết chắc chắn giao dịch đã thất bại. Cổng thanh toán có thể đã thu tiền nhưng response bị mất. Luồng khôi phục cần tra cứu giao dịch hoặc retry theo idempotency key, tránh tạo giao dịch thứ hai.

### 2.4. Một hành trình có thể chứa nhiều nhóm luồng

Ví dụ, người dùng chọn phương thức ví điện tử (thay thế), gateway trả PENDING (trạng thái trung gian), callback bị trễ (ngoại lệ vận hành) và hệ thống đối soát sau đó (khôi phục). Hãy phân tích theo sự kiện và trạng thái thay vì cố gán toàn bộ hành trình vào một nhãn duy nhất.

## 3. Bắt đầu từ mục tiêu và mô hình hành trình

Trước khi viết test, cần biết hành trình tồn tại để làm gì và kết quả nào có ý nghĩa với người dùng hoặc nghiệp vụ.

### 3.1. Xác định mục tiêu nghiệp vụ

Ví dụ mục tiêu “người mua có thể đặt hàng” vẫn còn rộng. Có thể làm rõ thành:

- Người mua tạo được đơn từ giỏ hàng hợp lệ.
- Tổng tiền được tính đúng theo giá, giảm giá, phí và thuế.
- Tồn kho không bị bán vượt số lượng có thể cung cấp.
- Đơn chỉ được đánh dấu PAID khi có xác nhận thanh toán hợp lệ.
- Người mua nhận được trạng thái có thể hiểu và tra cứu.

Mục tiêu cần dựa trên yêu cầu và quyết định đã được xác nhận. Không tự biến giả định của người kiểm thử thành quy tắc sản phẩm.

### 3.2. Xác định tác nhân, điều kiện và ranh giới

Ghi rõ:

- Ai bắt đầu hành trình: người mua, quản trị viên hay tác vụ nền?
- Trạng thái ban đầu của tài khoản, đơn hàng, tồn kho và giao dịch?
- Điều kiện nào được xem là hợp lệ?
- Hệ thống hoặc dependency nào tham gia?
- Điểm nào đánh dấu hành trình hoàn tất?
- Bằng chứng nào xác nhận trạng thái cuối?

### 3.3. Vẽ hành trình trước khi liệt kê test

~~~mermaid
flowchart TD
    A["Người mua mở giỏ hàng"] --> B["Kiểm tra sản phẩm và giá"]
    B --> C{"Dữ liệu hợp lệ và còn hàng?"}
    C -->|Không| X["Thông báo lỗi, giữ giỏ có thể sửa"]
    C -->|Có| D["Chọn giao hàng và thanh toán"]
    D --> E{"Phương thức thanh toán"}
    E -->|Thẻ| F["Gửi yêu cầu tới gateway"]
    E -->|Ví điện tử| G["Chuyển sang ví"]
    F --> H{"Kết quả giao dịch"}
    G --> H
    H -->|APPROVED| I["Xác nhận đơn"]
    H -->|DECLINED| J["Giữ đơn chưa thanh toán"]
    H -->|PENDING hoặc timeout| K["Tra cứu và chờ xác nhận"]
    K --> L["Đối soát / retry an toàn"]
    L --> H
    I --> M["Hiển thị đơn hoàn tất"]
~~~

Sơ đồ cho thấy một luồng chính có thể rẽ sang nhiều nhánh. Với mỗi nhánh, cần xác định điều kiện kích hoạt, kết quả trực tiếp, hậu điều kiện và cách quay lại hành trình nếu có.

## 4. Thiết kế luồng thông thường

Luồng thông thường là điểm xuất phát để xác nhận chức năng cốt lõi hoạt động với điều kiện hợp lệ.

### 4.1. Đặc điểm của test luồng thông thường

- Điều kiện trước rõ và có thể tái lập.
- Dữ liệu hợp lệ, đại diện cho cách sử dụng phổ biến.
- Các bước đi theo trình tự nghiệp vụ.
- Expected cụ thể ở những checkpoint quan trọng.
- Hậu điều kiện phản ánh kết quả hoàn chỉnh.
- Không phụ thuộc dữ liệu hoặc test khác.

### 4.2. Ví dụ test case mua hàng thành công

| Thuộc tính | Nội dung |
|---|---|
| ID | ORD-NORMAL-01 |
| Mục tiêu | Xác minh người mua tạo và thanh toán được đơn hợp lệ |
| Tiền điều kiện | Tài khoản hoạt động; sản phẩm còn đủ hàng; địa chỉ hợp lệ; gateway sandbox sẵn sàng |
| Dữ liệu | Sản phẩm P-100, số lượng 2, phương thức thanh toán sandbox APPROVED |
| Bước 1 | Đăng nhập và thêm sản phẩm vào giỏ |
| Bước 2 | Kiểm tra giá và tổng tiền |
| Bước 3 | Chọn địa chỉ và phương thức giao hàng |
| Bước 4 | Xác nhận thanh toán |
| Bước 5 | Mở chi tiết đơn trong lịch sử |
| Expected | Đơn được tạo; tổng tiền chính xác; giao dịch có trạng thái APPROVED; đơn PAID; số lượng tồn kho được cập nhật theo chính sách; người mua thấy mã đơn |
| Bằng chứng | Order ID, transaction ID sandbox, response, trạng thái đơn và trace |

### 4.3. Không chỉ kiểm tra thông báo cuối

Nếu chỉ xác nhận giao diện hiện “Đặt hàng thành công”, test có thể bỏ sót:

- Tổng tiền sai.
- Giao dịch chưa được xác nhận.
- Đơn không lưu được.
- Tồn kho bị trừ hai lần.
- Thông tin chủ sở hữu đơn sai.

Hãy chọn checkpoint dựa trên bất biến nghiệp vụ, nhưng tránh assertion quá sâu vào chi tiết triển khai không thuộc hợp đồng.

## 5. Thiết kế luồng thay thế

Luồng thay thế thường xuất hiện khi người dùng có nhiều cách hợp lệ để đạt cùng mục tiêu hoặc có một nhánh nghiệp vụ khác.

### 5.1. Tìm các lựa chọn hợp lệ

Với một hành trình, hãy xem xét:

- Phương thức thanh toán khác nhau.
- Địa chỉ giao hàng đã lưu hoặc địa chỉ mới.
- Mua với mã giảm giá hoặc không dùng mã.
- Người dùng thường hoặc người dùng có quyền đặc biệt.
- Giao hàng tận nơi hoặc nhận tại cửa hàng.
- Hoàn tất ngay hoặc tiếp tục sau khi lưu nháp.

Chỉ kiểm thử các lựa chọn nằm trong phạm vi sản phẩm. Không suy diễn rằng mọi biến thể có thể tưởng tượng đều phải được hỗ trợ.

### 5.2. Xác định phần chung và phần riêng

Các luồng thay thế có thể dùng chung:

- Tiền điều kiện tài khoản.
- Tạo giỏ hàng.
- Tính giá.
- Tạo đơn.
- Xác nhận kết quả cuối.

Phần riêng có thể là xác thực phương thức, bước chuyển sang nhà cung cấp hoặc quy tắc phí. Tách phần chung giúp giảm lặp lại; vẫn cần test riêng các điều kiện và hậu điều kiện của nhánh.

### 5.3. Ví dụ: nhận hàng tại cửa hàng

Giả sử sản phẩm hỗ trợ hai phương thức:

- Giao tới địa chỉ: cần địa chỉ hợp lệ, phí giao hàng và thông tin người nhận.
- Nhận tại cửa hàng: cần chọn điểm nhận, khung giờ và xác nhận cửa hàng có tồn kho.

Expected của nhánh nhận tại cửa hàng có thể gồm:

- Đơn lưu đúng điểm nhận.
- Không tính phí giao tận nơi nếu chính sách quy định miễn phí.
- Tồn kho được giữ tại đúng cửa hàng.
- Thông báo hướng dẫn nhận hàng được tạo.
- Không tạo vận đơn giao tận nhà.

Nếu chỉ kiểm tra đơn được tạo, test chưa chứng minh nhánh thay thế đã được thực hiện đúng.

### 5.4. Tránh nhân bản test không cần thiết

Nếu hai nhánh có nhiều bước chung, có thể dùng dữ liệu hoặc helper dùng chung. Nhưng không nên gom tất cả vào một test có nhiều điều kiện rẽ khiến failure khó xác định. Tổ chức test theo mục tiêu nghiệp vụ và khác biệt quan trọng của từng nhánh.

## 6. Thiết kế luồng ngoại lệ

Luồng ngoại lệ xác minh hệ thống phản ứng đúng khi điều kiện không đạt hoặc có sự cố.

### 6.1. Các nhóm ngoại lệ cần xem xét

| Nhóm | Ví dụ | Hành vi cần kiểm tra |
|---|---|---|
| Dữ liệu không hợp lệ | Thiếu trường, định dạng sai, giá trị ngoài miền | Từ chối rõ ràng, không tạo trạng thái sai |
| Quyền không đủ | Người dùng truy cập đơn của người khác | Từ chối và không lộ dữ liệu |
| Tài nguyên không sẵn có | Hết hàng, hết quota, hết chỗ | Không cấp vượt giới hạn, thông báo phù hợp |
| Quy tắc nghiệp vụ không thỏa | Mã hết hạn, đơn đã giao không thể hủy | Từ chối theo chính sách |
| Dependency từ chối | Gateway DECLINED, API trả 4xx | Giữ trạng thái nhất quán, hướng dẫn bước tiếp |
| Dependency lỗi | Timeout, 5xx, mất kết nối | Xử lý lỗi, retry/đối soát theo quy tắc |
| Cạnh tranh | Hai người cùng mua sản phẩm cuối | Không bán vượt tồn kho |
| Tác vụ lặp | Double-click, request retry, callback trùng | Không tạo side effect trùng |
| Tình huống thời gian | Token hết hạn, lịch đổi, job chạy trễ | Xác minh ngưỡng và trạng thái theo thời gian |

### 6.2. Expected của một ngoại lệ

Expected không chỉ là “có lỗi”. Cần xác định:

- Hành động có bị từ chối không?
- Response hoặc thông báo có đúng không?
- Dữ liệu có bị thay đổi ngoài ý muốn không?
- Có side effect nào đã xảy ra trước khi lỗi xuất hiện không?
- Hệ thống giữ hoặc hoàn tác trạng thái ra sao?
- Người dùng có thể sửa dữ liệu hoặc thử lại không?
- Log/audit có đủ thông tin điều tra mà không lộ dữ liệu nhạy cảm không?

### 6.3. Ví dụ: sản phẩm hết hàng trong lúc checkout

Tiền điều kiện: giỏ có hai sản phẩm, nhưng tồn kho thay đổi trước khi người mua xác nhận.

Hành động: người mua gửi yêu cầu đặt hàng.

Expected:

- Hệ thống phát hiện không đủ tồn kho tại thời điểm giữ hàng.
- Không xác nhận đơn với số lượng vượt tồn kho.
- Không thu tiền nếu quy tắc yêu cầu kiểm tra tồn kho trước khi charge.
- Giỏ hàng hoặc đơn nháp phản ánh mặt hàng không còn đủ số lượng.
- Người dùng nhận hướng xử lý như giảm số lượng hoặc chọn sản phẩm khác.
- Không phát OrderPaid hoặc OrderConfirmed sai trạng thái.

Test này cần tạo cạnh tranh có kiểm soát hoặc chuẩn bị trạng thái tồn kho phù hợp. Không dựa vào một lần chạy ngẫu nhiên để hy vọng tái hiện race condition.

## 7. Thiết kế luồng khôi phục

Luồng khôi phục kiểm tra hệ thống có thể tiếp tục hoặc trở lại trạng thái an toàn sau gián đoạn.

### 7.1. Các tình huống khôi phục phổ biến

- Người dùng mất mạng sau khi gửi yêu cầu.
- Worker bị dừng giữa quá trình xử lý.
- Dependency timeout sau khi đã xử lý request.
- Callback hoặc event được gửi lặp.
- Database tạm thời không sẵn sàng.
- Job chạy lại sau khi node khởi động.
- Reservation hết hạn trong khi người dùng đang thanh toán.
- Một bước thành công nhưng bước kế tiếp thất bại.

### 7.2. Những thuộc tính cần kiểm tra

1. **Tính nhất quán:** dữ liệu cuối không vi phạm bất biến.
2. **Tính idempotent:** lặp cùng thao tác không tạo tác động trùng ngoài hợp đồng.
3. **Khả năng tiếp tục:** người dùng hoặc hệ thống có thể tra cứu và tiếp tục đúng cách.
4. **Khả năng hoàn tác/bù trừ:** tác động trước đó được rollback hoặc compensation khi cần.
5. **Khả năng quan sát:** log, event và trạng thái giúp biết công việc đã tới đâu.
6. **Giới hạn retry:** không retry vô hạn hoặc tạo tải dây chuyền.
7. **Thông báo:** người dùng nhận trạng thái trung thực, không bị báo thành công giả.

### 7.3. Retry không phải lúc nào cũng an toàn

Nếu một request bị timeout, hệ thống có thể không biết dependency đã xử lý hay chưa. Gửi lại một thao tác tạo giao dịch mới có thể gây charge hai lần.

Trước khi retry, cần xác định:

- Thao tác có idempotency key không?
- Có thể tra cứu trạng thái theo request ID không?
- Dependency có hỗ trợ retry cùng key không?
- Lỗi là tạm thời hay vĩnh viễn?
- Số lần và khoảng cách retry theo chính sách nào?
- Hết retry thì trạng thái và hướng xử lý ra sao?

### 7.4. Ví dụ: timeout sau khi thanh toán

Tình huống: người mua xác nhận thanh toán. Gateway đã xử lý charge thành công nhưng response bị mất trên đường truyền.

Expected của luồng khôi phục:

- Hệ thống không tạo một charge mới chỉ vì không nhận được response.
- Hệ thống tra cứu theo transaction reference hoặc retry an toàn với cùng idempotency key.
- Khi xác định giao dịch APPROVED, đơn được cập nhật đúng một lần.
- Khi chưa xác định được kết quả, đơn ở trạng thái chờ/đang đối soát theo chính sách.
- Không hiển thị “thanh toán thất bại” nếu chưa có bằng chứng thất bại.
- Người dùng có cách kiểm tra trạng thái và không bị yêu cầu trả tiền lần nữa một cách mù quáng.

## 8. Trạng thái trung gian và máy trạng thái

Một luồng không chỉ có trạng thái bắt đầu và kết thúc. Các trạng thái trung gian giúp mô tả điều gì hợp lệ trong quá trình xử lý.

### 8.1. Ví dụ trạng thái đơn hàng

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: xác nhận checkout
    PENDING_PAYMENT --> PAID: gateway APPROVED
    PENDING_PAYMENT --> PAYMENT_DECLINED: gateway DECLINED
    PENDING_PAYMENT --> RECONCILING: timeout / kết quả chưa rõ
    RECONCILING --> PAID: tra cứu APPROVED
    RECONCILING --> PAYMENT_DECLINED: xác nhận DECLINED
    RECONCILING --> PENDING_PAYMENT: tiếp tục an toàn theo chính sách
    PAID --> FULFILLING: bắt đầu chuẩn bị hàng
    FULFILLING --> SHIPPED: bàn giao vận chuyển
    DRAFT --> CANCELLED: hủy hợp lệ
    PENDING_PAYMENT --> CANCELLED: hủy theo chính sách
~~~

Sơ đồ chỉ minh họa. Trạng thái và chuyển trạng thái thật phải theo mô hình nghiệp vụ của sản phẩm.

### 8.2. Kiểm tra chuyển trạng thái hợp lệ

Với mỗi chuyển trạng thái, xác định:

- Trạng thái nguồn.
- Sự kiện kích hoạt.
- Điều kiện cho phép.
- Trạng thái đích.
- Tác dụng phụ phải xảy ra.
- Tác dụng phụ bị cấm.

Ví dụ, từ PENDING_PAYMENT sang PAID chỉ được phép khi có xác nhận hợp lệ. Một callback giả mạo hoặc callback lặp không được phép làm thay đổi trạng thái trái quy tắc.

### 8.3. Kiểm tra chuyển trạng thái không hợp lệ

Hãy thử:

- Hủy đơn đã SHIPPED nếu chính sách cấm.
- Xác nhận thanh toán cho đơn đã CANCELLED.
- Chuyển đơn từ PAYMENT_DECLINED sang SHIPPED.
- Gửi callback có transaction ID không khớp.
- Gửi lại sự kiện cũ sau khi trạng thái đã kết thúc.

Expected có thể là từ chối, bỏ qua event lặp hoặc chuyển sang quy trình điều tra. Cần xác nhận quy tắc cụ thể thay vì đoán.

## 9. Tìm tình huống bằng phân tích điều kiện và rủi ro

Để không bỏ sót nhánh, phân tích điều kiện ảnh hưởng đến hành vi.

### 9.1. Phân hoạch tương đương

Chia dữ liệu thành các nhóm có cách xử lý tương tự. Ví dụ số lượng đặt hàng:

| Nhóm | Giá trị đại diện | Expected |
|---|---:|---|
| Dưới miền | 0 | Từ chối |
| Trong miền | 2 | Chấp nhận nếu đủ hàng |
| Trên miền | 101 khi giới hạn là 100 | Từ chối |
| Không đúng kiểu | "hai" | Báo lỗi validation |
| Thiếu dữ liệu | null | Báo thiếu trường |

### 9.2. Giá trị biên

Với giới hạn số lượng từ 1 đến 100, kiểm tra 0, 1, 2, 99, 100 và 101. Với thời gian, thử ngay trước, tại và sau thời điểm hết hạn. Với số tiền, làm rõ đơn vị và quy tắc làm tròn.

### 9.3. Bảng quyết định

Khi nhiều điều kiện kết hợp, bảng quyết định giúp nhìn thấy các nhánh.

Ví dụ cho phép hủy đơn:

| Điều kiện | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Người yêu cầu là chủ đơn | Có | Có | Có | Không |
| Đơn đã giao | Không | Có | Không | Không |
| Đã qua hạn hủy | Không | Không | Có | Không |
| **Expected** | Cho phép | Từ chối | Từ chối | Từ chối |

Bảng trên giả định chính sách không có ngoại lệ quản trị. Nếu có vai trò hoặc ngoại lệ khác, cần thêm quy tắc đã được phê duyệt.

### 9.4. Phân tích rủi ro

Ưu tiên nhánh có:

- Tác động tài chính hoặc mất dữ liệu.
- Quyền truy cập và dữ liệu riêng tư.
- Nhiều hệ thống phối hợp.
- Retry, timeout hoặc xử lý đồng thời.
- Khả năng phục hồi thấp.
- Lịch sử defect hoặc sự cố.

Không cần tạo test cho mọi tổ hợp có thể tưởng tượng. Chọn tình huống có khả năng xảy ra và tác động đáng kể, đồng thời dùng kỹ thuật phù hợp để giảm số trường hợp mà vẫn giữ bằng chứng.

## 10. Thiết kế test case theo nhánh

### 10.1. Cấu trúc test case

| Trường | Nội dung |
|---|---|
| ID / tên | Nhận diện duy nhất và mô tả nhánh |
| Mục tiêu | Hành vi hoặc rủi ro cần xác minh |
| Căn cứ | Requirement, acceptance criteria, policy hoặc contract |
| Nhóm luồng | Normal, alternate, exception hoặc recovery |
| Tiền điều kiện | Trạng thái, quyền, dữ liệu và dependency |
| Hành động | Bước thực hiện hoặc sự kiện |
| Expected trực tiếp | Response hoặc phản hồi ngay |
| Hậu điều kiện | Trạng thái cuối và bất biến |
| Negative assertion | Điều không được xảy ra |
| Bằng chứng | UI, API, DB, event, log, trace |
| Cleanup | Cách dọn dữ liệu thử |

### 10.2. Ví dụ bộ test thanh toán

| ID | Nhóm luồng | Điều kiện | Expected chính |
|---|---|---|---|
| PAY-01 | Normal | Gateway APPROVED | Một giao dịch thành công, đơn PAID |
| PAY-02 | Alternate | Thanh toán bằng ví điện tử | Đơn hoàn tất theo cùng quy tắc nghiệp vụ |
| PAY-03 | Exception | Gateway DECLINED | Đơn không PAID, thông báo từ chối |
| PAY-04 | Exception | Token hết hạn | Từ chối an toàn, không charge |
| PAY-05 | Recovery | Timeout trước khi gateway nhận request | Không ghi nhận charge; retry theo chính sách |
| PAY-06 | Recovery | Gateway xử lý thành công nhưng response mất | Tra cứu/retry cùng key, không charge trùng |
| PAY-07 | Recovery | Callback hợp lệ được gửi lặp | Trạng thái và side effect chỉ áp dụng một lần |
| PAY-08 | Exception | Callback sai chữ ký | Từ chối, trạng thái đơn không đổi |
| PAY-09 | Exception | Người khác xem đơn | Từ chối truy cập, không lộ dữ liệu |

### 10.3. Giữ test độc lập và dễ chẩn đoán

Mỗi test nên tạo dữ liệu riêng, xác định trạng thái đầu vào và có expected riêng. Không nên để PAY-06 chỉ chạy sau PAY-01 vì nó cần một đơn đã thanh toán, trừ khi mối quan hệ đó là mục tiêu kiểm thử. Nếu có phụ thuộc, ghi rõ và quản lý qua fixture hoặc setup có thể tái lập.

## 11. Kiểm tra khôi phục và bù trừ

Một số hành động không thể rollback đơn giản vì đã tạo side effect bên ngoài. Hệ thống phân tán có thể cần hành động bù trừ (compensation).

### 11.1. Rollback và compensation

- **Rollback:** hoàn tác thay đổi trong một transaction hoặc phạm vi có thể kiểm soát.
- **Compensation:** thực hiện một hành động nghiệp vụ mới để bù cho tác động đã xảy ra.

Ví dụ, nếu hệ thống đã giữ tồn kho nhưng tạo payment intent thất bại, có thể rollback transaction cục bộ hoặc giải phóng reservation. Nếu gateway đã thu tiền nhưng bước xác nhận đơn thất bại, hệ thống có thể cần quy trình refund/đối soát thay vì xóa dấu vết giao dịch.

### 11.2. Kiểm tra failure một phần

Thiết kế test để làm gián đoạn ở những điểm quan trọng:

1. Trước khi ghi dữ liệu.
2. Sau khi ghi đơn nhưng trước khi giữ tồn kho.
3. Sau khi giữ tồn kho nhưng trước khi gọi payment.
4. Sau khi gateway xử lý nhưng trước khi nhận response.
5. Sau khi nhận callback nhưng trước khi cập nhật đơn.
6. Sau khi cập nhật đơn nhưng trước khi phát event.

Với mỗi điểm, xác định trạng thái hợp lệ, cơ chế retry/compensation và tác động không được phép. Dùng fault injection hoặc test double có kiểm soát; không gây lỗi trên production tùy tiện.

### 11.3. Không chấp nhận trạng thái nửa vời vô thời hạn

Một trạng thái trung gian có thể hợp lệ trong một khoảng thời gian, nhưng cần quy tắc xử lý nếu quá hạn:

- Job đối soát chạy lại.
- Reservation hết hạn hoặc được gia hạn.
- Người dùng được hướng dẫn kiểm tra trạng thái.
- Cảnh báo được tạo cho vận hành.
- Giao dịch không rõ kết quả được đưa vào hàng đợi xử lý thủ công.

Test cần xác minh cả điều kiện chuyển tiếp và cách xử lý khi vượt deadline.

## 12. Kiểm tra retry, idempotency và xử lý lặp

### 12.1. Retry có điều kiện

Không phải lỗi nào cũng nên retry:

| Loại lỗi | Cách xử lý thường gặp | Điều cần kiểm tra |
|---|---|---|
| Lỗi mạng tạm thời | Có thể retry theo chính sách | Giới hạn số lần, backoff, không lặp side effect |
| HTTP 429 | Tôn trọng retry-after hoặc quota | Không tạo tải vượt giới hạn |
| HTTP 5xx | Có thể retry có kiểm soát | Trạng thái giao dịch có rõ không |
| Validation 4xx | Thường không retry cùng dữ liệu | Người dùng nhận lỗi có thể sửa |
| Authentication/authorization | Không retry vô hạn | Không bỏ qua kiểm soát quyền |
| Kết quả không xác định | Tra cứu trạng thái trước khi gửi lại | Không tạo giao dịch trùng |

Quy tắc thực tế phải theo hợp đồng của dependency và thiết kế hệ thống.

### 12.2. Idempotency

Một thao tác idempotent cho kết quả nghiệp vụ tương đương khi được thực hiện lặp với cùng định danh yêu cầu theo hợp đồng. Ví dụ, gửi lại cùng yêu cầu tạo payment intent với cùng idempotency key không tạo thêm charge.

Test nên kiểm tra:

- Cùng key và cùng payload: kết quả phù hợp, không nhân đôi tác động.
- Cùng key nhưng payload khác: xử lý theo hợp đồng, thường từ chối xung đột.
- Key khác nhau: được xem là yêu cầu khác nếu quy tắc cho phép.
- Callback/event trùng: consumer không lặp cập nhật hoặc thông báo.
- Retry sau khi service khởi động lại: không mất dấu yêu cầu đã xử lý.

### 12.3. Backoff và giới hạn retry

Khi nhiều request cùng retry liên tục, chúng có thể làm dependency quá tải hơn. Hệ thống thường dùng khoảng chờ tăng dần, jitter và giới hạn số lần. Test cần xác minh chính sách được áp dụng, không yêu cầu một thời gian chính xác nếu thiết kế cho phép dao động trong khoảng.

## 13. Quan sát, bằng chứng và phân loại kết quả

Một test thất bại ở bước cuối không tự cho biết nhánh nào gây ra vấn đề. Cần lưu checkpoint và bằng chứng liên kết.

### 13.1. Điểm quan sát

| Điểm | Điều cần quan sát |
|---|---|
| UI | Thông báo, trạng thái nút, hướng dẫn sửa hoặc tiếp tục |
| API | Status, body, error code, request ID |
| Database | Trạng thái và dữ liệu trước/sau |
| Event/message | Event type, payload, ID, số lần và thứ tự |
| Dependency | Request/response sandbox, transaction reference |
| Log/trace | Correlation ID, thời điểm, bước xử lý, exception |
| Metric | Tỷ lệ lỗi, retry, latency, queue depth |

### 13.2. Phân loại kết quả

- **PASS:** tất cả tiêu chí của nhánh đã kiểm tra đều đạt.
- **FAIL:** có ít nhất một expected không đạt với bằng chứng đủ rõ.
- **BLOCKED:** không thể thực thi do thiếu điều kiện như môi trường hoặc dependency.
- **INCONCLUSIVE:** đã chạy nhưng bằng chứng không đủ để kết luận.
- **NOT RUN:** chưa thực hiện.

Nếu test đang kiểm tra hành vi từ chối hợp lệ, kết quả có thể là PASS dù hệ thống trả lỗi cho người dùng. PASS/FAIL phụ thuộc expected, không phụ thuộc việc response có chữ “error” hay không.

### 13.3. Ghi rõ phạm vi kết luận

Một test retry thanh toán PASS trên sandbox chỉ chứng minh kịch bản đã thử với sandbox và cấu hình đã ghi không tạo charge trùng. Không nên suy rộng sang mọi gateway, mọi timeout và production. Ghi rõ giới hạn của bằng chứng.

## 14. Tổ chức test suite theo luồng

### 14.1. Phân nhóm theo hành trình

Ví dụ suite Checkout:

- Checkout – normal.
- Checkout – alternate payment.
- Checkout – invalid address.
- Checkout – out of stock.
- Checkout – payment declined.
- Checkout – timeout and recovery.
- Checkout – duplicate request.
- Checkout – access control.

Mỗi nhóm có thể chứa nhiều test case theo điều kiện và dữ liệu. Cách đặt tên nên thể hiện mục tiêu và nhánh, giúp đọc báo cáo CI dễ dàng.

### 14.2. Phân tầng theo tốc độ và rủi ro

| Tầng | Ví dụ | Nhịp chạy |
|---|---|---|
| Unit/component | Validation, state transition, idempotency logic | Mỗi thay đổi nhỏ |
| Contract/integration | Gateway contract, persistence, event processing | CI theo thành phần thay đổi |
| E2E smoke | Hành trình mua hàng thành công và nhánh từ chối quan trọng | Pull request hoặc build tích hợp |
| Recovery/reliability | Timeout, restart, retry, partial failure | Theo lịch hoặc trước phát hành có rủi ro |
| Exploratory | Tình huống mới, hành vi khó mô tả trước | Trong refinement, test session và trước phát hành |

Không cần kiểm tra mọi nhánh ở E2E. Logic chi tiết nên được kiểm tra ở cấp thấp; E2E giữ những hành trình và bất biến xuyên hệ thống quan trọng.

### 14.3. Không phụ thuộc thứ tự chạy

Mỗi test nên:

- Tạo hoặc chuẩn bị dữ liệu riêng.
- Không giả định test khác đã chạy trước.
- Có cleanup an toàn.
- Có thể chạy lại độc lập.
- Có timeout và thông tin chẩn đoán.

Nếu cần kiểm thử một chuỗi sự kiện dài, hãy mô tả đó là một kịch bản tích hợp có chủ đích và quản lý trạng thái rõ ràng, thay vì để thứ tự chạy ngầm quyết định kết quả.

## 15. Anti-patterns khi thiết kế luồng

| Anti-pattern | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ test happy path | Bỏ sót ngoại lệ và rủi ro khôi phục | Bổ sung nhánh theo dữ liệu, quyền, dependency và trạng thái |
| Coi mọi response lỗi là FAIL | Test từ chối hợp lệ bị đánh giá sai | So sánh với expected của nhánh |
| Gộp mọi nhánh vào một test lớn | Failure khó khoanh vùng | Tách theo mục tiêu và kết quả nghiệp vụ |
| Retry mọi lỗi | Có thể tạo giao dịch hoặc tác động trùng | Phân loại lỗi, dùng idempotency và giới hạn retry |
| Chỉ kiểm tra response | Bỏ sót trạng thái và side effect | Kiểm tra hậu điều kiện, bất biến và dữ liệu |
| Chờ cố định lâu | Test chậm và vẫn flaky | Chờ theo điều kiện với deadline |
| Bỏ qua trạng thái trung gian | Không phát hiện xử lý bất đồng bộ sai | Kiểm tra chuyển trạng thái và thời hạn |
| Dùng dữ liệu chung | Test tranh chấp và phụ thuộc thứ tự | Cô lập dữ liệu theo run |
| Không kiểm tra phục hồi sau lỗi một phần | Có thể để lại dữ liệu mồ côi | Tạo fault injection có kiểm soát và kiểm tra compensation |
| Tạo expected từ hành vi hiện tại | Có thể hợp thức hóa defect | Dùng yêu cầu và quyết định đã xác nhận |

## 16. Checklist thiết kế ca kiểm thử

### Trước khi viết test

- [ ] Mục tiêu nghiệp vụ và căn cứ đã rõ.
- [ ] Đã xác định luồng thông thường.
- [ ] Đã liệt kê các nhánh thay thế hợp lệ.
- [ ] Đã phân tích ngoại lệ về dữ liệu, quyền, tài nguyên và dependency.
- [ ] Đã xem xét timeout, retry, lặp và gián đoạn.
- [ ] Đã xác định trạng thái trung gian, trạng thái cuối và bất biến.
- [ ] Đã chọn các nhánh theo rủi ro.

### Khi viết và chạy test

- [ ] Mỗi test có tiền điều kiện, hành động và expected riêng.
- [ ] Dữ liệu và môi trường có thể tái lập.
- [ ] Có checkpoint ở bước nghiệp vụ quan trọng.
- [ ] Có negative assertion cho tác động bị cấm.
- [ ] Luồng bất đồng bộ có deadline và cách quan sát.
- [ ] Retry dùng cơ chế an toàn và giới hạn rõ.
- [ ] Bằng chứng đủ để chẩn đoán.

### Sau khi chạy

- [ ] Kết quả PASS/FAIL/BLOCKED/INCONCLUSIVE đúng căn cứ.
- [ ] Failure có bước tái hiện và bằng chứng.
- [ ] Test có thể chạy lại độc lập.
- [ ] Cleanup không che giấu kết quả.
- [ ] Rủi ro chưa kiểm tra được ghi rõ.

## 17. Bài tập vận dụng

### Bài tập 1 — Phân loại các nhánh của đặt lịch khám

**Tình huống:** Người bệnh đặt lịch với bác sĩ. Hệ thống cho phép chọn lịch trống, đổi lịch, hủy lịch và gửi nhắc hẹn. Hãy nêu một luồng thông thường, hai luồng thay thế, ba luồng ngoại lệ và một luồng khôi phục.

**Gợi ý đáp án:**

- Thông thường: chọn lịch trống, xác nhận và nhận mã lịch hẹn.
- Thay thế: đổi sang khung giờ khác; chọn bác sĩ khác cùng chuyên khoa.
- Ngoại lệ: khung giờ vừa được người khác đặt; thông tin bảo hiểm không hợp lệ; người dùng không có quyền truy cập hồ sơ.
- Khôi phục: mất kết nối sau khi gửi yêu cầu, sau đó tra cứu theo request ID để xác định lịch đã tạo hay chưa mà không tạo lịch trùng.

### Bài tập 2 — Thiết kế test phục hồi sau timeout

**Tình huống:** API tạo đơn bị timeout. Không biết server đã lưu đơn hay chưa.

Hãy nêu điều kiện, hành động, expected và bằng chứng cần thu thập.

**Gợi ý đáp án:**

- Tiền điều kiện: giỏ hợp lệ, có request ID/idempotency key duy nhất.
- Hành động: gửi yêu cầu, mô phỏng mất response sau khi server xử lý.
- Expected: client có thể tra cứu hoặc retry cùng key; chỉ một đơn được tạo; trạng thái được trả về nhất quán; không charge trùng.
- Bằng chứng: request ID, order ID, transaction reference, số bản ghi, log/trace và response của lần retry.

### Bài tập 3 — Luồng ngoại lệ khi hết tồn kho

**Tình huống:** Hai người mua cùng đặt sản phẩm cuối cùng.

Hãy xác định bất biến và cách tạo test có kiểm soát.

**Gợi ý đáp án:**

- Bất biến: số lượng được xác nhận không vượt tồn kho; tối đa một đơn nhận sản phẩm cuối theo quy tắc giữ hàng.
- Chuẩn bị tồn kho bằng 1 và hai tài khoản độc lập.
- Đồng bộ thời điểm gửi yêu cầu hoặc dùng barrier để tạo cạnh tranh.
- Quan sát kết quả giữ hàng, trạng thái đơn, response, reservation và tồn kho.
- Một yêu cầu được chấp nhận; yêu cầu còn lại nhận kết quả hết hàng hoặc trạng thái phù hợp; không có reservation âm hoặc đơn vượt tồn.

### Bài tập 4 — Phân biệt lỗi nghiệp vụ và lỗi hệ thống

**Tình huống:** Gateway trả DECLINED và ứng dụng hiển thị “Không thể thanh toán bằng phương thức này”.

Test có nên FAIL không?

**Gợi ý đáp án:**

Không nhất thiết. Nếu mục tiêu là kiểm tra cách xử lý giao dịch bị từ chối, expected có thể chính là từ chối thanh toán, giữ đơn chưa PAID, không phát OrderPaid và cho phép người dùng chọn phương thức khác. Test PASS nếu tất cả tiêu chí đạt.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Luồng thay thế khác luồng ngoại lệ ở điểm nào?  
**Đáp án:** Luồng thay thế là cách thực hiện hợp lệ khác; luồng ngoại lệ xử lý điều kiện không thỏa hoặc sự cố theo quy tắc.

**Câu 2.** Một test có response 4xx có thể PASS không?  
**Đáp án:** Có, nếu mục tiêu là xác minh hệ thống từ chối đúng điều kiện và không tạo tác động trái quy tắc.

**Câu 3.** Vì sao timeout không đồng nghĩa giao dịch thất bại?  
**Đáp án:** Dependency có thể đã xử lý nhưng response bị mất; cần tra cứu hoặc retry an toàn để tránh tác động trùng.

**Câu 4.** Idempotency giúp gì cho luồng khôi phục?  
**Đáp án:** Giúp request/event lặp không tạo thêm tác động nghiệp vụ ngoài mong đợi.

**Câu 5.** Vì sao cần kiểm tra trạng thái trung gian?  
**Đáp án:** Để xác minh hệ thống phản ánh đúng tiến trình bất đồng bộ và không chuyển sớm sang trạng thái cuối sai.

**Câu 6.** Có nên đưa mọi nhánh vào một E2E test duy nhất không?  
**Đáp án:** Không. Nên tách theo mục tiêu và kết quả nghiệp vụ, đồng thời dùng unit/component/integration cho logic và ranh giới phù hợp.

**Câu 7.** Khi nào cần kiểm tra compensation thay vì rollback?  
**Đáp án:** Khi side effect đã xảy ra ngoài transaction hoặc không thể hoàn tác trực tiếp, ví dụ giao dịch thanh toán đã được gateway xử lý.

## Ghi nhớ

Thiết kế ca kiểm thử cần bao phủ luồng thông thường, các nhánh thay thế hợp lệ, ngoại lệ và khả năng khôi phục theo mức rủi ro. Luồng thông thường xác minh giá trị cốt lõi; luồng thay thế xác minh các lựa chọn hợp lệ; luồng ngoại lệ xác minh hệ thống từ chối hoặc xử lý điều kiện bất thường; luồng khôi phục xác minh khả năng tiếp tục an toàn sau gián đoạn.

Hãy mô hình hóa trạng thái và điều kiện chuyển tiếp, kiểm tra cả hậu điều kiện lẫn tác động bị cấm, và dùng bằng chứng ở các checkpoint quan trọng. Với timeout, retry, callback lặp và lỗi một phần, chú ý idempotency, tính nhất quán và compensation. Một bộ test tốt không chỉ hỏi “đường chính có chạy không?” mà còn hỏi “khi điều kiện đổi hoặc có sự cố, hệ thống giữ dữ liệu, quyền lợi và trạng thái đúng bằng cách nào?”.
