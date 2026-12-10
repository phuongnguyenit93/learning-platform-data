# Chọn mô hình trạng thái, luồng hoặc quan hệ dữ liệu

Trong **VALIDATION_TESTING_TEST_DESIGN**, mô hình giúp chuyển yêu cầu và quy tắc nghiệp vụ thành cấu trúc có thể phân tích, từ đó thiết kế test case có phạm vi và expected result rõ ràng. Không phải hành vi nào cũng phù hợp với cùng một loại mô hình. Có yêu cầu tập trung vào trạng thái hiện tại và sự kiện làm thay đổi trạng thái; có yêu cầu mô tả trình tự công việc, nhánh xử lý và điểm kết thúc; có yêu cầu xoay quanh các thực thể dữ liệu, quan hệ và ràng buộc toàn vẹn.

Ba cách mô hình hóa thường dùng là **mô hình trạng thái**, **mô hình luồng** và **mô hình quan hệ dữ liệu**. Chọn đúng mô hình giúp làm rõ loại lỗi cần tìm và tiêu chí bao phủ phù hợp. Một quy trình đặt hàng có thể cần mô hình luồng để kiểm tra trình tự, mô hình trạng thái để kiểm tra vòng đời đơn hàng và mô hình quan hệ dữ liệu để kiểm tra liên kết giữa đơn, khách hàng, sản phẩm và giao dịch.

Sau bài học, người học có thể:

- Giải thích mục đích của kiểm thử theo mô hình (model-based testing).
- Phân biệt mô hình trạng thái, mô hình luồng và mô hình quan hệ dữ liệu.
- Chọn mô hình theo câu hỏi kiểm thử, loại quy tắc và rủi ro.
- Xác định thành phần, quy tắc và mức trừu tượng cần có trong mỗi mô hình.
- Chuyển mô hình thành test case và tiêu chí bao phủ phù hợp.
- Kết hợp nhiều mô hình khi một hành vi có cả trình tự, trạng thái và quan hệ dữ liệu.
- Nhận diện mô hình thiếu, quá chi tiết hoặc chứa giả định chưa được xác nhận.

## 1. Kiểm thử theo mô hình là gì?

Kiểm thử theo mô hình (model-based testing, MBT) sử dụng một biểu diễn có cấu trúc của hành vi hoặc dữ liệu hệ thống để thiết kế, chọn hoặc sinh test. Mô hình là bản mô tả có chủ đích về phần hệ thống cần kiểm tra. Nó có thể được vẽ thành sơ đồ, ghi bằng bảng, biểu thức, máy trạng thái hoặc cấu trúc dữ liệu.

Mô hình không nhất thiết mô tả toàn bộ sản phẩm. Nó cần đủ chính xác để trả lời câu hỏi kiểm thử đang đặt ra:

- Những trạng thái nào được phép và sự kiện nào làm thay đổi chúng?
- Những bước nào phải diễn ra, nhánh nào được chọn và điều gì xảy ra khi một bước lỗi?
- Những thực thể nào liên kết với nhau và ràng buộc dữ liệu nào phải luôn đúng?

Từ mô hình, nhóm có thể:

- Xác định các trường hợp cần kiểm tra.
- Nhận diện đường đi, chuyển tiếp hoặc quan hệ chưa được bao phủ.
- Tạo test âm cho hành vi không được phép.
- Đánh giá tác động khi yêu cầu thay đổi.
- Sinh dữ liệu hoặc chuỗi sự kiện có kiểm soát nếu có công cụ hỗ trợ.

### Mô hình không thay thế yêu cầu

Mô hình là cách diễn giải yêu cầu, không phải nguồn sự thật độc lập. Mọi trạng thái, nhánh, quan hệ và ràng buộc cần truy ngược được về yêu cầu, quy tắc nghiệp vụ hoặc quyết định đã được xác nhận.

Nếu mô hình có một nhánh chưa rõ, người thiết kế cần ghi nhận câu hỏi. Không tự thêm hành vi chỉ vì nó có vẻ hợp lý về mặt kỹ thuật.

### Mô hình cần có mức trừu tượng phù hợp

Một mô hình quá tổng quát có thể bỏ sót điều kiện quan trọng. Một mô hình quá chi tiết có thể tạo ra số lượng trạng thái, đường đi hoặc quan hệ khó quản lý.

Ví dụ, nếu mục tiêu là kiểm tra việc khách hàng có thể hủy đơn trước khi xuất kho, mô hình nghiệp vụ có thể chỉ cần các trạng thái Chờ xử lý, Đã giữ hàng, Đã xuất kho và Đã hủy. Không nhất thiết phải đưa mọi cờ kỹ thuật, số lần retry hoặc tên hàm nội bộ vào sơ đồ.

## 2. Chọn mô hình dựa trên câu hỏi kiểm thử

Điểm bắt đầu tốt nhất là xác định loại câu hỏi cần trả lời. Sau đó chọn mô hình thể hiện trực tiếp yếu tố quyết định hành vi.

| Câu hỏi cần trả lời | Mô hình phù hợp | Trọng tâm kiểm thử |
|---|---|---|
| Đối tượng đang ở trạng thái nào? Sự kiện nào được phép tiếp theo? | Trạng thái | Trạng thái, chuyển tiếp, guard, trạng thái không hợp lệ |
| Công việc diễn ra theo trình tự nào? Nhánh nào được chọn? | Luồng | Thứ tự bước, điều kiện rẽ nhánh, vòng lặp, xử lý lỗi |
| Dữ liệu nào liên kết với dữ liệu nào? Quan hệ có đúng không? | Quan hệ dữ liệu | Khóa, tham chiếu, số lượng liên kết, tính duy nhất, toàn vẹn |
| Quyết định phụ thuộc nhiều điều kiện ra sao? | Bảng quyết định | Tổ hợp điều kiện và hành động |
| Các đầu vào nào có thể kết hợp? | Mô hình dữ liệu và ràng buộc | Miền hợp lệ, phụ thuộc, tổ hợp bị cấm |

Ba mô hình chính có thể dùng cùng nhau. Bảng quyết định cũng có thể bổ sung cho mô hình trạng thái hoặc luồng khi một chuyển tiếp hay nhánh phụ thuộc nhiều điều kiện.

### Chọn mô hình trạng thái khi

- Đối tượng có vòng đời với các trạng thái xác định.
- Một sự kiện chỉ hợp lệ trong một số trạng thái.
- Cùng một thao tác tạo kết quả khác nhau tùy trạng thái hiện tại.
- Cần kiểm tra chuyển tiếp bị cấm, trạng thái cuối hoặc hành vi sau sự kiện lặp.
- Trạng thái thay đổi theo sự kiện bất đồng bộ hoặc theo thời gian.

Ví dụ: một giao dịch có thể ở Chờ thanh toán, Đang xác thực, Đã thu tiền, Thất bại hoặc Đã hoàn tiền. Yêu cầu hoàn tiền có thể chỉ được chấp nhận khi giao dịch đã thu tiền và còn trong thời hạn.

### Chọn mô hình luồng khi

- Hành vi được mô tả bằng chuỗi hoạt động.
- Thứ tự thực hiện ảnh hưởng kết quả.
- Có nhánh điều kiện, vòng lặp, bước song song hoặc điểm hội tụ.
- Cần kiểm tra bước bị bỏ qua, thực hiện sai thứ tự hoặc không được thực hiện khi điều kiện không thỏa.
- Nhiều vai trò hoặc dịch vụ cùng tham gia một quy trình.

Ví dụ: đặt hàng gồm chọn sản phẩm, xác nhận giỏ hàng, thanh toán, giữ hàng, bàn giao và gửi thông báo. Mục tiêu là kiểm tra thứ tự và nhánh khi thanh toán thất bại.

### Chọn mô hình quan hệ dữ liệu khi

- Yêu cầu nói về liên kết giữa thực thể hoặc bản ghi.
- Một bản ghi phải tham chiếu tới bản ghi khác.
- Có quan hệ một-một, một-nhiều hoặc nhiều-nhiều.
- Cần kiểm tra dữ liệu mồ côi, trùng lặp, thiếu liên kết hoặc xóa dây chuyền.
- Tính hợp lệ phụ thuộc vào nhiều trường hoặc nhiều thực thể.

Ví dụ: mỗi dòng đơn hàng phải tham chiếu một sản phẩm hợp lệ; một đơn thuộc về một khách hàng; một giao dịch thanh toán gắn với một đơn; tổng các dòng hàng phải khớp tổng tiền theo quy tắc.

## 3. Mô hình trạng thái

Mô hình trạng thái biểu diễn vòng đời của một đối tượng. Nó tập trung vào trạng thái hiện tại, sự kiện, điều kiện cho phép chuyển tiếp và trạng thái sau sự kiện.

### Thành phần chính

| Thành phần | Ý nghĩa | Câu hỏi thiết kế |
|---|---|---|
| Trạng thái (state) | Điều kiện hiện tại của đối tượng | Đối tượng đang ở trạng thái nào? |
| Sự kiện (event) | Điều xảy ra và có thể kích hoạt chuyển tiếp | Điều gì đã xảy ra? |
| Chuyển tiếp (transition) | Thay đổi từ trạng thái nguồn sang trạng thái đích | Trạng thái tiếp theo là gì? |
| Guard | Điều kiện phải đúng để chuyển tiếp được phép | Khi nào sự kiện được chấp nhận? |
| Hành động | Tác động phát sinh khi chuyển tiếp | Hệ thống cập nhật hoặc phát ra điều gì? |
| Trạng thái đầu/cuối | Điểm bắt đầu hoặc kết thúc vòng đời | Vòng đời bắt đầu và kết thúc ở đâu? |

### Ví dụ: vòng đời thanh toán

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Processing: Submit payment
    Processing --> Captured: Provider success
    Processing --> Failed: Provider decline
    Failed --> Processing: Retry allowed
    Captured --> Refunded: Refund approved
    Captured --> [*]: No refund required
    Refunded --> [*]
~~~

Sơ đồ là ví dụ giản lược. Trong hệ thống thực tế, cần bổ sung timeout, callback lặp, trạng thái đối soát và quy tắc retry nếu chúng thuộc phạm vi.

### Chuyển tiếp hợp lệ và không hợp lệ

Với mỗi sự kiện, xác định trạng thái nguồn được phép:

| Trạng thái hiện tại | Sự kiện | Trạng thái đích | Kết quả |
|---|---|---|---|
| Pending | Submit payment | Processing | Cho phép |
| Processing | Provider success | Captured | Cho phép |
| Processing | Provider decline | Failed | Cho phép |
| Failed | Retry allowed | Processing | Cho phép nếu còn lượt thử |
| Pending | Refund approved | Không xác định trong luồng này | Từ chối hoặc xử lý theo hợp đồng |
| Captured | Refund approved | Refunded | Cho phép nếu thỏa điều kiện hoàn tiền |

Test không chỉ kiểm tra các chuyển tiếp hợp lệ. Các sự kiện đến sai trạng thái cần được kiểm tra để xác minh hệ thống từ chối hoặc xử lý an toàn theo hợp đồng.

### Guard và điều kiện chuyển tiếp

Một sự kiện có thể hợp lệ về loại nhưng không hợp lệ trong điều kiện hiện tại. Ví dụ, Retry chỉ được phép khi:

- giao dịch đang ở Failed;
- số lần thử chưa vượt giới hạn;
- thời hạn retry chưa hết;
- phương thức thanh toán vẫn được hỗ trợ.

Test cần thay đổi từng điều kiện để xác minh guard. Nếu nhiều điều kiện cùng sai, tạo test riêng cho thứ tự ưu tiên hoặc tổng hợp lỗi khi cần.

### Khi nào mô hình trạng thái chưa đủ?

Mô hình trạng thái chỉ của giao dịch không mô tả đầy đủ trình tự toàn bộ quy trình đặt hàng hoặc quan hệ giữa giao dịch với đơn và khách hàng. Khi mục tiêu vượt khỏi vòng đời một đối tượng, bổ sung mô hình luồng hoặc quan hệ dữ liệu.

## 4. Mô hình luồng

Mô hình luồng biểu diễn trình tự hoạt động và các nhánh xử lý. Nó phù hợp khi kết quả phụ thuộc vào việc các bước diễn ra theo thứ tự nào, có điều kiện nào được kiểm tra và hệ thống xử lý ngoại lệ ra sao.

### Thành phần chính

| Thành phần | Ý nghĩa |
|---|---|
| Điểm bắt đầu/kết thúc | Ranh giới quy trình |
| Hoạt động | Bước xử lý hoặc hành động |
| Nhánh quyết định | Điểm chọn đường đi theo điều kiện |
| Hợp nhất | Điểm các nhánh quay lại một luồng chung |
| Fork/Join | Tách và đồng bộ các hoạt động song song |
| Vòng lặp | Nhóm bước được lặp theo điều kiện |
| Swimlane | Phân chia trách nhiệm theo vai trò hoặc hệ thống |
| Luồng lỗi | Nhánh xử lý khi bước thất bại hoặc timeout |

### Ví dụ: quy trình đặt hàng

~~~mermaid
flowchart TD
    A([Bắt đầu]) --> B[Chọn sản phẩm]
    B --> C[Kiểm tra tồn kho]
    C --> D{Còn hàng?}
    D -- Không --> E[Thông báo hết hàng]
    E --> Z([Kết thúc])
    D -- Có --> F[Tạo đơn chờ thanh toán]
    F --> G[Thực hiện thanh toán]
    G --> H{Thanh toán thành công?}
    H -- Không --> I[Giữ đơn ở trạng thái chờ hoặc thất bại theo chính sách]
    I --> Z
    H -- Có --> J[Yêu cầu giữ hàng]
    J --> K{Giữ hàng thành công?}
    K -- Không --> L[Chạy nhánh xử lý lỗi hoặc bù trừ]
    L --> Z
    K -- Có --> M[Bàn giao quy trình giao hàng]
    M --> N([Kết thúc])
~~~

Sơ đồ giúp nhìn thấy các nhánh chính, nhưng cần quy tắc chi tiết cho thời hạn thanh toán, tồn kho thay đổi giữa lúc kiểm tra và giữ hàng, cũng như cách bù trừ khi giữ hàng thất bại sau khi đã thu tiền.

### Kiểm thử thứ tự

Với mỗi luồng, kiểm tra:

- Bước bắt buộc có được thực hiện không?
- Bước có xảy ra trước điều kiện cho phép không?
- Có thể bỏ qua bước nào theo một nhánh hợp lệ?
- Một lỗi có dẫn tới đúng nhánh xử lý không?
- Sau nhánh lỗi, quy trình có tiếp tục hoặc kết thúc theo quy tắc không?

Ví dụ, hệ thống không được bàn giao đơn giao hàng trước khi xác nhận giữ hàng. Một test gửi yêu cầu bàn giao sớm cần kiểm tra hành vi từ chối và trạng thái dữ liệu sau đó.

### Kiểm thử nhánh và vòng lặp

Với nhánh quyết định, cần ít nhất một test cho mỗi kết quả quan trọng. Với vòng lặp retry, kiểm tra:

- Không cần retry khi lần đầu thành công.
- Retry khi lỗi tạm thời và còn lượt thử.
- Dừng khi hết số lần thử.
- Không retry lỗi không thể khôi phục nếu chính sách quy định.
- Không tạo tác động trùng khi gửi lại cùng yêu cầu.

Không chạy vòng lặp vô hạn trong test. Xác định giới hạn, điều kiện dừng và kết quả cuối.

### Luồng song song

Nếu hai hoạt động có thể diễn ra song song, mô hình cần chỉ rõ điều kiện đồng bộ. Ví dụ, sau thanh toán, gửi thông báo và yêu cầu kho giữ hàng có thể chạy song song. Trạng thái quy trình chỉ được chuyển tiếp khi điều kiện cần thiết đã đạt.

Test cần kiểm tra:

- Cả hai nhánh thành công.
- Một nhánh chậm hơn nhánh còn lại.
- Một nhánh thất bại.
- Hai nhánh hoàn tất theo thứ tự khác nhau.
- Một sự kiện được gửi lại.

## 5. Mô hình quan hệ dữ liệu

Mô hình quan hệ dữ liệu mô tả thực thể, thuộc tính, định danh và mối liên kết giữa các thực thể. Nó phù hợp để kiểm tra tính toàn vẹn, tính duy nhất, số lượng quan hệ và các quy tắc dữ liệu xuyên nhiều bản ghi.

### Thành phần chính

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Thực thể (entity) | Đối tượng dữ liệu có danh tính | Customer, Order, Product |
| Thuộc tính | Dữ liệu mô tả thực thể | customerId, orderDate |
| Khóa chính | Định danh duy nhất một bản ghi | orderId |
| Khóa ngoại | Tham chiếu tới thực thể khác | Order.customerId |
| Quan hệ | Liên kết giữa các thực thể | Customer có nhiều Order |
| Cardinality | Số lượng liên kết được phép | 1:N, 1:1, N:M |
| Constraint | Quy tắc toàn vẹn | Không có Order tham chiếu Customer không tồn tại |

### Ví dụ: quan hệ đơn hàng

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    ORDER ||--o{ PAYMENT : has
    ORDER ||--o{ SHIPMENT : may_have
~~~

Sơ đồ minh họa:

- Một khách hàng có thể tạo nhiều đơn hàng.
- Một đơn hàng có ít nhất một dòng hàng.
- Một sản phẩm có thể xuất hiện trong nhiều dòng hàng.
- Một đơn có thể có một hoặc nhiều bản ghi thanh toán tùy thiết kế giao dịch.
- Một đơn có thể có vận đơn khi quy trình giao hàng được khởi tạo.

Cardinality chính xác phải lấy từ mô hình dữ liệu và quy tắc nghiệp vụ thực tế. Ví dụ, nếu mỗi đơn chỉ được có một giao dịch thanh toán chính, quan hệ Order-Payment cần được điều chỉnh tương ứng.

### Các câu hỏi kiểm thử quan hệ

- Có thể tạo bản ghi con khi bản ghi cha chưa tồn tại không?
- Có thể tạo hai bản ghi có cùng khóa duy nhất không?
- Một thực thể có bắt buộc phải có bản ghi liên quan không?
- Có thể xóa bản ghi cha khi bản ghi con vẫn tham chiếu không?
- Khi xóa hoặc vô hiệu hóa bản ghi cha, dữ liệu con được giữ, xóa hay chuyển trạng thái?
- Một quan hệ có thể thay đổi sau khi giao dịch hoàn tất không?
- Tổng hoặc trạng thái giữa các bản ghi có phải nhất quán không?

### Quan hệ không chỉ là khóa ngoại

Một quan hệ dữ liệu có thể được bảo đảm bằng khóa ngoại trong cơ sở dữ liệu, bằng kiểm tra ứng dụng hoặc bằng quy trình bất đồng bộ. Test cần xác định ranh giới kiểm tra:

- Tại API: từ chối tham chiếu không hợp lệ.
- Tại dịch vụ: kiểm tra thực thể và trạng thái nghiệp vụ.
- Tại cơ sở dữ liệu: bảo đảm ràng buộc toàn vẹn.
- Qua tích hợp: xử lý khi dữ liệu tham chiếu đến muộn hoặc không tồn tại.

Không giả định một lớp đã bảo vệ thì lớp khác không cần kiểm tra. API và cơ sở dữ liệu có thể cần các test khác nhau.

## 6. So sánh mô hình trạng thái, luồng và quan hệ dữ liệu

| Tiêu chí | Trạng thái | Luồng | Quan hệ dữ liệu |
|---|---|---|---|
| Đơn vị chính | Đối tượng có vòng đời | Quy trình hoặc hoạt động | Thực thể và liên kết |
| Tập trung vào | Trạng thái hiện tại và chuyển tiếp | Trình tự, nhánh, vòng lặp, song song | Khóa, cardinality, toàn vẹn |
| Câu hỏi chính | Sự kiện này có hợp lệ ở trạng thái hiện tại không? | Bước này có diễn ra đúng thứ tự và nhánh không? | Bản ghi có liên kết đúng và nhất quán không? |
| Lỗi thường tìm | Chuyển tiếp trái phép, trạng thái sai, sự kiện lặp | Bỏ bước, sai thứ tự, nhánh thiếu, lỗi phục hồi | Mồ côi, trùng, thiếu liên kết, vi phạm ràng buộc |
| Bao phủ phù hợp | Trạng thái, chuyển tiếp, cặp chuyển tiếp | Nút, cạnh, nhánh, đường đi | Thực thể, quan hệ, cardinality, constraint |
| Ví dụ | Giao dịch Chờ → Đã thu tiền | Đặt hàng → Thanh toán → Giữ hàng | Order tham chiếu Customer và OrderItem |

### Một quy tắc có thể cần hơn một mô hình

Yêu cầu “chỉ giao đơn đã thanh toán và đã xuất kho” có thể được nhìn theo ba cách:

- Mô hình trạng thái: điều kiện chuyển đơn sang Đang giao.
- Mô hình luồng: bước thanh toán và xuất kho phải hoàn tất trước bước bàn giao.
- Mô hình dữ liệu: bản ghi giao hàng phải tham chiếu một đơn có trạng thái và bản ghi xuất kho hợp lệ.

Các mô hình bổ sung góc nhìn cho nhau. Chúng không nên tạo ra ba định nghĩa khác nhau của cùng một quy tắc.

## 7. Cây quyết định để chọn mô hình

Có thể dùng trình tự sau khi đọc yêu cầu:

1. Yêu cầu có nói về vòng đời, trạng thái hiện tại hoặc sự kiện làm thay đổi trạng thái không? Nếu có, bắt đầu bằng mô hình trạng thái.
2. Yêu cầu có mô tả nhiều bước, thứ tự, nhánh hoặc vòng lặp không? Nếu có, dùng mô hình luồng.
3. Yêu cầu có nói về thực thể, bản ghi, khóa, liên kết hoặc số lượng quan hệ không? Nếu có, dùng mô hình quan hệ dữ liệu.
4. Nếu một quy tắc có cả các yếu tố trên, chọn mô hình chính theo câu hỏi cần kiểm tra và bổ sung mô hình phụ cho các quan hệ còn lại.
5. Nếu kết quả phụ thuộc nhiều điều kiện tại một điểm quyết định, bổ sung bảng quyết định.

### Ví dụ chọn mô hình theo yêu cầu

| Yêu cầu | Mô hình chính | Mô hình bổ sung |
|---|---|---|
| Giao dịch chỉ được hoàn tiền sau khi đã thu tiền | Trạng thái | Bảng quyết định cho quyền và thời hạn |
| Đơn phải qua thanh toán trước khi bàn giao | Luồng | Trạng thái thanh toán và đơn |
| Mỗi OrderItem phải tham chiếu Product tồn tại | Quan hệ dữ liệu | Ràng buộc dữ liệu và API |
| Người dùng chỉ được sửa hồ sơ khi có quyền và hồ sơ đang nháp | Bảng quyết định hoặc trạng thái tùy trọng tâm | Quan hệ người dùng-hồ sơ |
| Sau khi hủy đơn, hàng phải được giải phóng và vận đơn không được tạo mới | Trạng thái | Luồng bù trừ và quan hệ dữ liệu |

## 8. Kết hợp mô hình cho một quy trình thực tế

Giả sử hệ thống bán hàng có yêu cầu:

- Khách hàng tạo đơn với ít nhất một dòng hàng.
- Đơn chỉ được xác nhận sau khi thanh toán thành công.
- Hàng phải được giữ trước khi xuất kho.
- Đơn đã hủy không được bàn giao giao hàng.
- Mỗi dòng hàng phải tham chiếu sản phẩm tồn tại.

Không nên ép toàn bộ yêu cầu vào một sơ đồ duy nhất. Có thể phân chia như sau:

### Mô hình luồng cho quy trình

~~~mermaid
flowchart TD
    A([Bắt đầu]) --> B[Chọn sản phẩm]
    B --> C[Kiểm tra dòng hàng và tồn kho]
    C --> D[Tạo đơn chờ thanh toán]
    D --> E[Thanh toán]
    E --> F{Thành công?}
    F -- Không --> G[Xử lý thanh toán thất bại]
    F -- Có --> H[Yêu cầu giữ hàng]
    H --> I{Giữ thành công?}
    I -- Không --> J[Nhánh xử lý lỗi hoặc bù trừ]
    I -- Có --> K[Xuất kho và bàn giao]
    K --> L([Kết thúc])
    G --> L
    J --> L
~~~

### Mô hình trạng thái cho đơn

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Submit order
    PendingPayment --> Confirmed: Payment captured and stock reserved
    PendingPayment --> PaymentFailed: Payment declined
    Confirmed --> ReadyForDelivery: Stock dispatched
    Draft --> Cancelled: Cancel
    PendingPayment --> Cancelled: Cancel allowed
    Confirmed --> Cancelled: Cancel policy permits
    ReadyForDelivery --> [*]
    Cancelled --> [*]
~~~

Sơ đồ này giả định chỉ xác nhận đơn khi cả thanh toán và giữ hàng đã thành công. Nếu hệ thống xác nhận đơn ngay sau thanh toán rồi giữ hàng bất đồng bộ, cần thêm trạng thái trung gian và quy tắc phục hồi.

### Mô hình quan hệ dữ liệu

~~~mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    ORDER ||--o{ PAYMENT : records
    ORDER ||--o| SHIPMENT : creates
~~~

Mô hình dữ liệu giúp xác định các kiểm tra như OrderItem tham chiếu Product hợp lệ, Order thuộc Customer hợp lệ và Shipment chỉ được tạo khi các điều kiện quy trình đã đạt.

### Ma trận phân công mục tiêu cho từng mô hình

| Mục tiêu | Mô hình | Câu hỏi kiểm tra |
|---|---|---|
| Đơn không được xác nhận trước khi thanh toán và giữ hàng | Trạng thái | Chuyển tiếp có bị chặn khi một điều kiện chưa đạt? |
| Thanh toán thất bại đi đúng nhánh | Luồng | Quy trình có bỏ qua giữ hàng và bàn giao không? |
| Dòng hàng tham chiếu sản phẩm tồn tại | Quan hệ dữ liệu | Có thể tạo OrderItem với productId không tồn tại không? |
| Đơn hủy không tạo vận đơn | Trạng thái + dữ liệu | Trạng thái hủy có chặn chuyển tiếp và tạo liên kết Shipment không? |

## 9. Chuyển mô hình thành test case

Mô hình chỉ hữu ích khi các phần tử của nó được chuyển thành test có thể thực thi và đánh giá.

### Với mô hình trạng thái

Mỗi test nên ghi:

- Trạng thái ban đầu.
- Sự kiện.
- Guard hoặc điều kiện.
- Trạng thái mong đợi.
- Hành động phụ và bất biến cần giữ.

Ví dụ:

~~~text
Test ID: TC-MBT-STATE-01
Mục tiêu: Không cho hoàn tiền khi giao dịch chưa được thu tiền
Trạng thái ban đầu: Payment = Pending
Sự kiện: RefundRequested
Expected:
- Yêu cầu hoàn tiền bị từ chối theo hợp đồng.
- Payment vẫn ở Pending.
- Không tạo bản ghi Refund thành công.
~~~

### Với mô hình luồng

Mỗi test nên ghi:

- Điểm bắt đầu.
- Chuỗi hoạt động hoặc đường đi.
- Kết quả của từng nhánh quyết định.
- Điểm kết thúc.
- Bước hoặc tác động không được phép xảy ra.

Ví dụ:

~~~text
Test ID: TC-MBT-FLOW-01
Mục tiêu: Không bàn giao đơn khi thanh toán bị từ chối
Đường đi:
1. Tạo đơn hợp lệ.
2. Gửi yêu cầu thanh toán.
3. Nhà cung cấp trả kết quả từ chối.
Expected:
- Quy trình đi vào nhánh thanh toán thất bại.
- Không yêu cầu xuất kho.
- Không tạo vận đơn.
~~~

### Với mô hình quan hệ dữ liệu

Mỗi test nên ghi:

- Thực thể và bản ghi ban đầu.
- Quan hệ cần kiểm tra.
- Thao tác tạo, sửa hoặc xóa.
- Cardinality và constraint.
- Kết quả dữ liệu sau thao tác.

Ví dụ:

~~~text
Test ID: TC-MBT-DATA-01
Mục tiêu: Từ chối dòng hàng tham chiếu sản phẩm không tồn tại
Dữ liệu:
- Order ORD-100 tồn tại.
- Product SKU-404 không tồn tại.
Thao tác:
- Tạo OrderItem tham chiếu ORD-100 và SKU-404.
Expected:
- Yêu cầu bị từ chối theo hợp đồng.
- Không tạo OrderItem mồ côi.
- Dữ liệu Order hiện có không bị thay đổi ngoài dự kiến.
~~~

## 10. Chọn tiêu chí bao phủ phù hợp

Không dùng một tiêu chí bao phủ cho cả ba loại mô hình. Mỗi mô hình có đơn vị bao phủ khác nhau.

| Mô hình | Tiêu chí bao phủ | Ý nghĩa |
|---|---|---|
| Trạng thái | State coverage | Mỗi trạng thái quan trọng được đạt tới |
| Trạng thái | Transition coverage | Mỗi chuyển tiếp quan trọng được thực hiện |
| Trạng thái | Transition-pair coverage | Các cặp chuyển tiếp liên tiếp quan trọng được kiểm tra |
| Luồng | Node/activity coverage | Mỗi hoạt động quan trọng được thực thi |
| Luồng | Edge/branch coverage | Mỗi cạnh hoặc kết quả quyết định được đi qua |
| Luồng | Path coverage | Các đường đi được kiểm tra trong phạm vi xác định |
| Quan hệ dữ liệu | Entity/relationship coverage | Thực thể và loại quan hệ được kiểm tra |
| Quan hệ dữ liệu | Cardinality coverage | Các trường hợp số lượng liên kết được kiểm tra |
| Quan hệ dữ liệu | Constraint coverage | Ràng buộc toàn vẹn được xác minh cả đúng và sai |

### Bao phủ trạng thái và chuyển tiếp

State coverage không bảo đảm transition coverage. Một trạng thái có thể được đạt tới qua một đường đi nhưng các đường chuyển tiếp khác vẫn lỗi.

Transition coverage cũng chưa bảo đảm cặp chuyển tiếp. Một lỗi có thể chỉ xuất hiện khi một sự kiện đến sau một sự kiện cụ thể. Với rủi ro cao, bổ sung cặp chuyển tiếp hoặc chuỗi sự kiện đại diện.

### Bao phủ nhánh và đường đi

Branch coverage đảm bảo mỗi kết quả quyết định được thực thi. Path coverage có thể tăng số lượng test rất nhanh khi có nhiều nhánh và vòng lặp. Đường đi đầy đủ thường không khả thi với quy trình lớn hoặc có vòng lặp vô hạn.

Hãy giới hạn độ sâu vòng lặp, chọn đường đi quan trọng và ưu tiên nhánh lỗi có hậu quả lớn. Ghi rõ phạm vi path coverage thay vì tuyên bố đã kiểm tra mọi đường đi khi chưa thể chứng minh.

### Bao phủ quan hệ và ràng buộc dữ liệu

Với mô hình dữ liệu, kiểm tra:

- Mỗi loại quan hệ có ít nhất một trường hợp hợp lệ.
- Cardinality tối thiểu và tối đa.
- Tham chiếu không tồn tại.
- Quan hệ trùng lặp khi phải duy nhất.
- Thiếu quan hệ bắt buộc.
- Hành vi khi cập nhật hoặc xóa bản ghi cha.
- Tính nhất quán giữa các bản ghi liên quan.

Một test tạo được bản ghi cha-con hợp lệ không chứng minh rằng hệ thống ngăn được bản ghi mồ côi. Cần có test âm cho constraint.

## 11. Rủi ro khi chọn hoặc dùng sai mô hình

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng mô hình trạng thái cho toàn bộ quy trình nhiều bước | Khó thấy thứ tự và nhánh hoạt động | Bổ sung mô hình luồng |
| Dùng mô hình luồng để mô tả mọi vòng đời đối tượng | Khó biểu diễn sự kiện đến ngoài quy trình hoặc trạng thái lâu dài | Bổ sung mô hình trạng thái |
| Chỉ dùng mô hình dữ liệu để suy ra hành vi | Bỏ qua điều kiện chuyển trạng thái và thứ tự xử lý | Kết hợp trạng thái hoặc luồng |
| Gộp nhiều loại mô hình vào một sơ đồ | Khó đọc và khó xác định tiêu chí bao phủ | Tách theo góc nhìn, liên kết bằng ID chung |
| Mô hình không truy vết về yêu cầu | Có thể kiểm thử hành vi không được xác nhận | Gắn Requirement ID và Rule ID |
| Mô hình quá chi tiết | Số trạng thái, nhánh và đường đi tăng mạnh | Chọn mức trừu tượng theo mục tiêu |
| Mô hình quá tổng quát | Bỏ sót guard, ngoại lệ và quan hệ | Bổ sung chi tiết ở điểm rủi ro cao |
| Chỉ kiểm tra đường đi thành công | Bỏ sót nhánh từ chối và phục hồi | Bao phủ nhánh lỗi, timeout và trạng thái không hợp lệ |
| Chỉ kiểm tra dữ liệu tồn tại | Bỏ sót cardinality, duy nhất và toàn vẹn | Kiểm tra cả quan hệ và constraint |
| Xem bao phủ mô hình là bằng chứng không còn lỗi | Bao phủ chỉ phản ánh các phần đã mô hình hóa | Rà soát độ đúng và đầy đủ của mô hình |

## 12. Kiểm tra chất lượng mô hình trước khi sinh test

Trước khi dùng mô hình, review các câu hỏi:

1. Mô hình có phản ánh đúng yêu cầu và phiên bản đang áp dụng không?
2. Phạm vi và đối tượng được mô hình hóa có rõ không?
3. Mọi trạng thái, hoạt động hoặc thực thể đều có ý nghĩa và định nghĩa?
4. Có chuyển tiếp, nhánh hoặc quan hệ nào thiếu điều kiện?
5. Có đường đi hoặc tổ hợp nào bị đánh dấu không hợp lệ mà chưa có căn cứ?
6. Trạng thái đầu, kết thúc, lỗi và phục hồi có được thể hiện?
7. Mô hình có mô tả xử lý bất đồng bộ hoặc dữ liệu đến sai thứ tự khi cần?
8. Các ID trong mô hình có liên kết với yêu cầu, quy tắc và test case?
9. Có thể xác định expected result từ mô hình mà không phải suy đoán?
10. Mức trừu tượng có phù hợp với rủi ro và khả năng thực thi?

### Mô hình phải có khả năng kiểm chứng

Một sơ đồ đẹp nhưng không xác định được đầu vào, điều kiện hoặc kết quả chưa đủ để sinh test. Với mỗi phần tử quan trọng, người thiết kế cần chỉ ra:

- Cách đưa hệ thống tới phần tử đó.
- Hành động hoặc dữ liệu kích hoạt.
- Bằng chứng để xác nhận kết quả.
- Yêu cầu hoặc quy tắc làm căn cứ.

Nếu không thể quan sát trực tiếp một trạng thái nội bộ, có thể dùng API, sự kiện, log, bản ghi hoặc hành vi bên ngoài làm oracle, miễn là phương pháp quan sát đáng tin cậy và được xác định trước.

## 13. Quy trình thực hành chọn mô hình

### Bước 1: Đọc và phân rã yêu cầu

Tách yêu cầu thành các phát biểu về vòng đời, trình tự, quyết định, dữ liệu và quan hệ. Đánh dấu nguồn và điều kiện chưa rõ.

### Bước 2: Xác định câu hỏi kiểm thử

Viết câu hỏi cụ thể: cần kiểm tra chuyển trạng thái, thứ tự hoạt động hay tính toàn vẹn của liên kết dữ liệu? Nếu có nhiều câu hỏi, có thể cần nhiều mô hình.

### Bước 3: Chọn mô hình chính

Chọn trạng thái, luồng hoặc quan hệ dữ liệu theo hành vi trung tâm. Tránh tạo mô hình chỉ vì công cụ có sẵn.

### Bước 4: Xác định mô hình bổ sung

Nếu một quy tắc liên quan đến nhiều góc nhìn, bổ sung mô hình phụ. Dùng ID chung để liên kết cùng một yêu cầu qua các sơ đồ.

### Bước 5: Chọn mức chi tiết

Giữ những yếu tố ảnh hưởng quyết định, rủi ro hoặc khả năng quan sát. Đưa chi tiết triển khai không cần thiết ra khỏi mô hình nghiệp vụ.

### Bước 6: Xác định tiêu chí bao phủ

Chọn state/transition, node/edge/branch hoặc entity/relationship/constraint coverage. Với rủi ro cao, bổ sung chuỗi chuyển tiếp, đường đi lỗi và giao điểm dữ liệu.

### Bước 7: Tạo test case

Chuyển phần tử mô hình thành trạng thái ban đầu, dữ liệu, thao tác, expected result và hậu điều kiện. Gắn Model Element ID và Requirement ID.

### Bước 8: Kiểm tra mô hình và bộ test

Review tính đúng, đủ, khả năng đạt tới và khả năng quan sát. Đảm bảo test âm kiểm tra đúng hành vi bị cấm và không tạo tác động dữ liệu ngoài ý muốn.

### Bước 9: Cập nhật khi yêu cầu thay đổi

Khi thêm trạng thái, nhánh hoặc quan hệ mới, xác định các phần tử và test bị ảnh hưởng. Không chỉ sửa sơ đồ; cần cập nhật ma trận truy vết và tiêu chí bao phủ.

## 14. Mẫu tài liệu mô hình và truy vết

### Mẫu chọn mô hình

| Trường | Nội dung |
|---|---|
| Requirement ID | Mã yêu cầu nguồn |
| Câu hỏi kiểm thử | Điều cần chứng minh |
| Đối tượng/phạm vi | Quy trình, đối tượng hoặc dữ liệu |
| Mô hình chính | Trạng thái, luồng hoặc quan hệ dữ liệu |
| Mô hình bổ sung | Bảng quyết định hoặc mô hình liên quan |
| Lý do chọn | Vì sao mô hình thể hiện tốt hành vi |
| Giả định | Điều chưa được xác nhận |
| Rủi ro | Hậu quả nếu hành vi sai |
| Tiêu chí bao phủ | Đơn vị bao phủ cần đạt |

### Mẫu phần tử mô hình

| Model Element ID | Loại phần tử | Mô tả | Điều kiện | Requirement/Rule ID |
|---|---|---|---|---|
| ST-PAY-01 | State | Chờ thanh toán | Đơn chưa có khoản thu thành công | REQ-PAY-01 |
| ST-PAY-02 | Transition | Chờ thanh toán → Đã thu tiền | Nhà cung cấp xác nhận thành công | RULE-PAY-02 |
| FL-ORD-03 | Activity | Yêu cầu giữ hàng | Thanh toán đạt điều kiện | REQ-ORD-04 |
| DATA-REL-01 | Relationship | Order tham chiếu Customer | Customer phải tồn tại | RULE-DATA-01 |

### Mẫu test case theo mô hình

~~~text
Test ID:
Tên:
Mục tiêu:
Requirement ID:
Model Element ID:
Risk ID:

Mô hình:
- Loại: State / Flow / Data relationship
- Trạng thái, đường đi hoặc quan hệ:

Tiền điều kiện:
Dữ liệu đầu vào:
Thao tác:
1.
2.

Expected result:
- Trạng thái hoặc bước tiếp theo:
- Quan hệ/dữ liệu sau thao tác:
- Mã lỗi hoặc hành động từ chối:
- Tác động không được xảy ra:

Bằng chứng:
Hậu điều kiện:
~~~

### Ma trận truy vết

| Requirement ID | Model Element ID | Test ID | Tiêu chí bao phủ |
|---|---|---|---|
| REQ-PAY-01 | ST-PAY-01 | TC-MBT-STATE-01 | State coverage |
| RULE-PAY-02 | ST-PAY-02 | TC-MBT-STATE-02 | Transition coverage |
| REQ-ORD-04 | FL-ORD-03 | TC-MBT-FLOW-01 | Activity/branch coverage |
| RULE-DATA-01 | DATA-REL-01 | TC-MBT-DATA-01 | Relationship/constraint coverage |

Ma trận cần được cập nhật khi mô hình hoặc yêu cầu thay đổi. Một test có thể bao phủ nhiều phần tử, và một phần tử có thể cần nhiều test để bao phủ nhánh hợp lệ, nhánh lỗi và giá trị biên.

## 15. Checklist trước khi hoàn tất thiết kế theo mô hình

- [ ] Câu hỏi kiểm thử và phạm vi được xác định rõ.
- [ ] Mô hình được chọn theo bản chất hành vi: trạng thái, luồng hoặc quan hệ dữ liệu.
- [ ] Mô hình bổ sung được dùng khi yêu cầu có nhiều góc nhìn.
- [ ] Mọi phần tử quan trọng truy vết được về yêu cầu hoặc quy tắc.
- [ ] Trạng thái có sự kiện, guard và chuyển tiếp rõ.
- [ ] Luồng có điểm bắt đầu, kết thúc, nhánh, vòng lặp và xử lý lỗi phù hợp.
- [ ] Mô hình dữ liệu có thực thể, khóa, cardinality và constraint.
- [ ] Các giả định và tổ hợp chưa xác định được ghi nhận.
- [ ] Tiêu chí bao phủ phù hợp với loại mô hình.
- [ ] Có test cho hành vi hợp lệ và hành vi bị cấm.
- [ ] Expected result có thể quan sát và có oracle đáng tin cậy.
- [ ] Mô hình không quá chi tiết hoặc quá tổng quát so với mục tiêu.
- [ ] Ma trận truy vết liên kết Requirement ID, Model Element ID và Test ID.
- [ ] Ảnh hưởng của thay đổi mô hình được đánh giá trên bộ test liên quan.

## Kết luận

Mô hình trạng thái phù hợp để kiểm tra vòng đời và chuyển tiếp; mô hình luồng phù hợp để kiểm tra trình tự, nhánh và hoạt động; mô hình quan hệ dữ liệu phù hợp để kiểm tra liên kết và tính toàn vẹn giữa các thực thể. Khi chọn mô hình theo câu hỏi kiểm thử, bổ sung các góc nhìn cần thiết và dùng tiêu chí bao phủ riêng cho từng loại, nhóm có thể chuyển yêu cầu thành test case rõ ràng, có thể quan sát và truy vết.
