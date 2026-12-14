# Tiền điều kiện, hậu điều kiện và quy tắc nghiệp vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tiền điều kiện (precondition)**, **hậu điều kiện (postcondition)** và **quy tắc nghiệp vụ (business rule)** khi đọc một yêu cầu phần mềm.
2. Nhận diện **bất biến (invariant)** và hiểu vì sao một ràng buộc phải đúng trước và sau nhiều thao tác.
3. Mô tả trạng thái ban đầu, hành động, kết quả và tác động lên dữ liệu bằng ngôn ngữ có thể kiểm thử.
4. Chuyển các điều kiện thành ca kiểm thử dương, âm, giá trị biên và tình huống đồng thời.
5. Viết tiêu chí chấp nhận rõ ràng, xác định nguồn đối chiếu kết quả (test oracle) và ghi nhận bằng chứng đủ để kết luận.

## 1. Vì sao cần tách ba khái niệm?

Một yêu cầu thường được diễn đạt ngắn: “Khách hàng có thể đặt lịch bảo dưỡng xe nếu còn chỗ”. Câu này chưa nói rõ:

- Người đặt lịch phải đăng nhập hay không? Xe có cần thuộc tài khoản của họ?
- “Còn chỗ” được xác định tại lúc mở màn hình, lúc nhấn nút hay lúc máy chủ ghi nhận giao dịch?
- Đặt lịch thành công phải trả về mã gì, cập nhật số chỗ thế nào?
- Nếu hết chỗ giữa lúc khách xem lịch và lúc xác nhận, hệ thống xử lý ra sao?
- Nếu khách nhấn hai lần hoặc mạng mất phản hồi, có tạo hai lịch hẹn không?

Nếu chỉ viết một test case “mở trang, chọn giờ, nhấn đặt”, người kiểm thử có thể bỏ qua phần quan trọng nhất: **trạng thái hệ thống trước thao tác, chính sách chi phối thao tác và điều hệ thống phải bảo đảm sau thao tác**.

Ba khái niệm giúp phân chia câu hỏi:

| Khái niệm | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Tiền điều kiện** | Trước khi thao tác bắt đầu, trạng thái hoặc điều kiện nào phải đúng? | Khách đã đăng nhập; xe còn hoạt động; khung giờ được công bố. |
| **Quy tắc nghiệp vụ** | Chính sách nào quyết định thao tác được chấp nhận, bị từ chối hoặc xử lý thế nào? | Mỗi khung giờ chỉ nhận tối đa 2 xe. |
| **Hậu điều kiện** | Sau khi thao tác kết thúc, trạng thái, dữ liệu và kết quả nào phải đúng? | Có một lịch hẹn được xác nhận; số chỗ đã dùng tăng đúng một; trả mã lịch hẹn. |

Ba khái niệm liên quan nhưng không thay thế nhau. Quy tắc nghiệp vụ có thể tạo ra điều kiện cần trước thao tác và xác định hậu điều kiện của từng nhánh. Một tiền điều kiện cũng có thể mô tả trạng thái dữ liệu cần thiết để thực thi ca kiểm thử, nhưng không phải mọi tiền điều kiện đều là chính sách nghiệp vụ.

## 2. Tình huống xuyên suốt: đặt lịch bảo dưỡng xe

Ta xây dựng một ví dụ nhỏ về hệ thống đặt lịch tại gara. Các quy tắc dưới đây là **giả định đã được chủ sản phẩm xác nhận cho bài học**, không phải quy định chung của mọi gara.

### 2.1. Bối cảnh và từ vựng

- Khách hàng đăng nhập và chọn một xe trong danh sách xe của tài khoản.
- Gara công bố các khung giờ nhận xe. Mỗi khung giờ có sức chứa tối đa **2 lịch hẹn đã xác nhận**.
- Một lịch hẹn có trạng thái: **PENDING** (đang xử lý), **CONFIRMED** (đã xác nhận), **CANCELLED** (đã hủy) hoặc **REJECTED** (bị từ chối).
- Sức chứa được tính từ số lịch **CONFIRMED** của khung giờ. Lịch **CANCELLED** và **REJECTED** không chiếm chỗ.
- Máy chủ là nguồn thời gian có thẩm quyền. Tất cả mốc thời gian trong ví dụ dùng múi giờ **Asia/Ho_Chi_Minh**.

Các quy tắc:

| Mã | Quy tắc nghiệp vụ |
| --- | --- |
| BR-01 | Chỉ tài khoản đã đăng nhập và xe đang hoạt động, thuộc tài khoản đó, mới được yêu cầu đặt lịch. |
| BR-02 | Khung giờ phải được gara công bố và thời điểm bắt đầu phải **sau thời điểm hiện tại của máy chủ**. |
| BR-03 | Mỗi khung giờ có tối đa **2 lịch hẹn CONFIRMED**. Khi đã đủ chỗ, yêu cầu mới phải bị từ chối. |
| BR-04 | Hủy lịch chỉ được chấp nhận nếu yêu cầu hủy được máy chủ nhận **ít nhất 2 giờ trước giờ bắt đầu**. Đúng mốc 2 giờ vẫn được hủy. |
| BR-05 | Gửi lại cùng một yêu cầu đặt lịch với cùng **request_id** không được tạo thêm lịch; hệ thống trả lại kết quả của lần xử lý đầu. |

### 2.2. Hành trình một yêu cầu đặt lịch

~~~mermaid
flowchart TD
    A["Khách gửi yêu cầu đặt lịch"] --> B{"Tài khoản hợp lệ và xe thuộc tài khoản?"}
    B -->|"Không"| X["Từ chối: không đủ điều kiện"]
    B -->|"Có"| C{"Khung giờ được công bố và còn ở tương lai?"}
    C -->|"Không"| Y["Từ chối: khung giờ không hợp lệ"]
    C -->|"Có"| D{"Còn sức chứa khi xử lý giao dịch?"}
    D -->|"Không"| Z["Từ chối: đã đủ chỗ"]
    D -->|"Có"| E["Tạo một lịch CONFIRMED"]
    E --> F["Trả mã lịch hẹn và thông tin xác nhận"]
~~~

Sơ đồ mô tả các nhánh chính, chưa thể hiện hết các lỗi kỹ thuật như timeout, lỗi cơ sở dữ liệu hoặc gửi lại request. Những trường hợp đó cần được mô tả riêng trong hậu điều kiện và ca kiểm thử.

## 3. Tiền điều kiện (precondition)

**Tiền điều kiện** mô tả trạng thái hoặc giả định cần có trước khi một thao tác được thực hiện để thao tác đó có ý nghĩa và có thể được đánh giá. Trong tài liệu yêu cầu và test case, tiền điều kiện thường bao gồm trạng thái tài khoản, dữ liệu đã chuẩn bị, quyền truy cập, cấu hình và trạng thái ban đầu của đối tượng.

Ví dụ, tiền điều kiện cho ca đặt lịch thành công:

1. Khách hàng **CUST-101** đã đăng nhập và phiên còn hiệu lực.
2. Xe **CAR-201** thuộc **CUST-101** và có trạng thái **ACTIVE**.
3. Khung giờ **SLOT-301** đã được gara công bố, bắt đầu sau thời điểm hiện tại.
4. Khung giờ hiện có 1 lịch **CONFIRMED**, sức chứa tối đa là 2.
5. Không có yêu cầu đặt lịch đang xử lý khác làm thay đổi trạng thái khung giờ trong lúc chuẩn bị ca.

Khi viết tiền điều kiện, nên dùng trạng thái có thể xác minh. “Khách hàng phù hợp” là mơ hồ; “tài khoản đang hoạt động, có quyền đặt lịch, xe thuộc tài khoản và xe ở trạng thái ACTIVE” có thể kiểm tra được.

### 3.1. Tiền điều kiện của test case khác với quy tắc nghiệp vụ

Đây là điểm dễ nhầm nhất. Trong TC đặt lịch thành công, “khung giờ còn chỗ” là trạng thái ban đầu cần thiết. Nhưng BR-03 mới là chính sách quy định gara không nhận quá hai lịch đã xác nhận.

Khi thiết kế TC từ chối vì hết chỗ, ta cố ý chuẩn bị trạng thái **2/2 lịch đã xác nhận**. Trạng thái ấy không thỏa điều kiện để đặt thành công, nhưng lại là dữ liệu hợp lệ để kiểm tra nhánh từ chối theo BR-03.

| Nội dung | Dùng trong ca đặt lịch thành công | Dùng trong ca kiểm tra hết chỗ |
| --- | --- | --- |
| Trạng thái ban đầu | 1/2 lịch đã xác nhận | 2/2 lịch đã xác nhận |
| Tiền điều kiện để thực thi ca | Tài khoản, xe, khung giờ và môi trường đã được chuẩn bị | Tài khoản, xe và khung giờ đã được chuẩn bị; khung giờ cố ý đầy |
| Quy tắc được kiểm tra | BR-01, BR-02, BR-03 | BR-03 |
| Kỳ vọng | Thêm đúng một lịch xác nhận | Từ chối và không tăng số lịch xác nhận |

Nếu ghi “khung giờ còn chỗ” thành tiền điều kiện chung cho mọi ca đặt lịch, người kiểm thử có thể vô tình loại bỏ chính tình huống hết chỗ cần kiểm tra.

### 3.2. Các loại tiền điều kiện thường gặp

- **Tiền điều kiện về danh tính và quyền:** đã đăng nhập, có vai trò phù hợp, sở hữu đối tượng cần thao tác.
- **Tiền điều kiện về dữ liệu:** xe đang hoạt động, đơn hàng tồn tại, tài khoản có số dư, hồ sơ đã được tạo.
- **Tiền điều kiện về trạng thái:** lịch đang **CONFIRMED**, phiếu đang **OPEN**, khung giờ còn sức chứa.
- **Tiền điều kiện về thời gian:** còn trong thời gian đăng ký, chưa đến giờ bắt đầu, phiên chưa hết hạn.
- **Tiền điều kiện về môi trường:** dịch vụ phụ thuộc hoạt động, dữ liệu thử được cô lập, đồng hồ máy chủ có thể kiểm soát.

Không nên gom tất cả vào một câu dài. Tách thành các điều kiện độc lập giúp dễ chuẩn bị dữ liệu, dễ xác định nguyên nhân khi ca bị chặn và dễ tái hiện lỗi.

### 3.3. Tiền điều kiện không phải lúc nào cũng là điều kiện hệ thống được phép tin tưởng

Một test case có thể giả định tài khoản đã đăng nhập để tập trung kiểm tra quy tắc sức chứa. Nhưng hệ thống vẫn phải tự xác thực quyền ở phía máy chủ; không được chỉ dựa vào việc giao diện ẩn nút khi khách chưa đăng nhập.

Tương tự, người kiểm thử có thể chuẩn bị một khung giờ còn chỗ, nhưng tại thời điểm nhận request, máy chủ phải kiểm tra lại sức chứa. Trạng thái có thể thay đổi giữa lúc người dùng mở trang và lúc xác nhận. Tiền điều kiện của ca mô tả **điểm xuất phát**, không bảo đảm trạng thái đó còn nguyên trong suốt thao tác.

## 4. Hậu điều kiện (postcondition)

**Hậu điều kiện** mô tả điều phải đúng sau khi thao tác kết thúc, xét theo nhánh thành công hoặc nhánh thất bại đã định nghĩa. Hậu điều kiện có thể nói về:

- Trạng thái của đối tượng: lịch hẹn chuyển sang **CONFIRMED**.
- Dữ liệu được tạo, cập nhật hoặc giữ nguyên: có đúng một bản ghi lịch hẹn.
- Quan hệ giữa các giá trị: số lịch đã xác nhận tăng từ 1 lên 2, không vượt sức chứa.
- Kết quả trả về: có mã lịch hẹn, thông tin khung giờ và trạng thái.
- Tác động bên ngoài: thông báo xác nhận được xếp hàng gửi hoặc đã gửi, nếu yêu cầu quy định điều đó.
- Nhánh từ chối: không có lịch xác nhận mới, sức chứa không thay đổi, trả lý do từ chối phù hợp.

Hậu điều kiện phải nói rõ **khi nào** được đánh giá. Với xử lý bất đồng bộ, phản hồi API có thể trả về **PENDING** trước khi tác vụ hoàn tất; cần xác định thời điểm hoàn thành, trạng thái cuối và giới hạn chờ. Không nên mong đợi một kết quả đồng bộ nếu thiết kế hệ thống không cam kết như vậy.

### 4.1. Hậu điều kiện của nhánh thành công

Với yêu cầu đặt lịch hợp lệ khi khung giờ còn một chỗ:

1. Có đúng một lịch hẹn mới gắn với khách, xe và khung giờ đã chọn.
2. Lịch có trạng thái **CONFIRMED**.
3. Số lịch **CONFIRMED** của khung giờ tăng đúng một, từ 1 lên 2.
4. Không có khung giờ nào vượt sức chứa.
5. Phản hồi chứa mã lịch hẹn duy nhất và dữ liệu nhất quán với bản ghi đã lưu.

### 4.2. Hậu điều kiện của nhánh từ chối

Với yêu cầu khi khung giờ đã đủ 2/2 chỗ:

1. Không tạo lịch **CONFIRMED** mới cho yêu cầu này.
2. Số lịch **CONFIRMED** vẫn là 2.
3. Không trả về mã lịch hẹn thành công giả.
4. Phản hồi chỉ rõ khung giờ đã đủ chỗ theo hợp đồng API hoặc thông báo giao diện đã thống nhất.

“Không tạo lịch mới” không có nghĩa hệ thống tuyệt đối không ghi bất kỳ dữ liệu nào: hệ thống có thể lưu nhật ký kiểm toán, lịch sử request hoặc bản ghi từ chối. Điều cần khẳng định là **không phát sinh tác động nghiệp vụ trái quy tắc**, chẳng hạn thêm một lịch xác nhận hay chiếm thêm chỗ.

### 4.3. Hậu điều kiện khi hệ thống gặp lỗi kỹ thuật

Giả sử máy chủ lỗi trong lúc ghi lịch. Yêu cầu phải xác định một trong các hành vi an toàn:

- Giao dịch chưa commit: không có lịch xác nhận mới và sức chứa không đổi.
- Giao dịch đã commit nhưng phản hồi bị mất: khi gửi lại cùng **request_id**, hệ thống trả lại kết quả của lần đầu, không tạo lịch thứ hai.
- Trạng thái không thể xác định do phụ thuộc lỗi: trả kết quả trung gian hoặc lỗi theo hợp đồng; không báo thành công khi chưa có bằng chứng commit.

Đây là lý do cần định nghĩa hậu điều kiện cho cả thành công, từ chối nghiệp vụ và lỗi kỹ thuật. Nếu chỉ mô tả nhánh thành công, người kiểm thử khó biết dữ liệu phải được giữ nguyên ra sao khi thao tác không hoàn tất.

## 5. Quy tắc nghiệp vụ (business rule)

**Quy tắc nghiệp vụ** là chính sách hoặc ràng buộc xuất phát từ hoạt động của tổ chức, lĩnh vực hoặc thỏa thuận với người dùng. Quy tắc quyết định hệ thống được phép làm gì, trong điều kiện nào, và phải xử lý ngoại lệ ra sao.

Một quy tắc tốt có:

- Mã hoặc tên định danh ổn định, ví dụ **BR-03**.
- Chủ sở hữu nghiệp vụ hoặc nguồn phê duyệt.
- Điều kiện áp dụng và phạm vi rõ ràng.
- Kết quả khi điều kiện đúng và khi điều kiện sai.
- Dữ liệu, thời điểm và múi giờ liên quan nếu có.
- Cách xác minh hoặc tiêu chí chấp nhận.

Ví dụ BR-03 “mỗi khung giờ có tối đa hai lịch đã xác nhận” cần làm rõ cách tính: chỉ đếm **CONFIRMED**, không đếm **CANCELLED** và **REJECTED**. Nếu không định nghĩa, hai nhóm có thể viết hai phép tính khác nhau mà đều nghĩ mình đúng.

### 5.1. Quy tắc nghiệp vụ khác với cách triển khai

| Quy tắc nghiệp vụ | Chi tiết triển khai có thể thay đổi |
| --- | --- |
| Khung giờ không được vượt quá 2 lịch xác nhận. | Dùng transaction, khóa hàng, ràng buộc cơ sở dữ liệu hoặc cơ chế điều phối phù hợp. |
| Hủy được nếu còn ít nhất 2 giờ trước giờ bắt đầu. | Cách máy chủ tính thời gian, thư viện ngày giờ và cấu trúc API. |
| Gửi lại cùng **request_id** không tạo lịch trùng. | Bảng idempotency, khóa duy nhất, cache hoặc lưu kết quả request. |

Người kiểm thử cần xác minh hành vi được yêu cầu, không gắn kỳ vọng vào một cấu trúc mã nguồn cụ thể trừ khi có yêu cầu kỹ thuật riêng. Nhiều cách triển khai có thể đáp ứng cùng một quy tắc; ngược lại, một triển khai có vẻ hợp lý vẫn có thể vi phạm chính sách.

### 5.2. Quy tắc có thể xuất hiện ở nhiều điểm trong luồng

BR-03 có thể được phản ánh trên giao diện bằng việc ẩn khung giờ đã đầy, ở API bằng phản hồi từ chối, và ở tầng dữ liệu bằng việc ngăn giao dịch vượt sức chứa. Ba điểm này cùng phục vụ một quy tắc, nhưng kiểm tra một điểm không tự động chứng minh các điểm còn lại đúng.

Ví dụ:

- Giao diện hiển thị “Hết chỗ” là bằng chứng về thông tin người dùng nhìn thấy.
- API từ chối request là bằng chứng về hành vi của dịch vụ.
- Dữ liệu lưu có đúng hai lịch xác nhận là bằng chứng về trạng thái nghiệp vụ sau thao tác.

Kết luận về BR-03 cần chọn các điểm quan sát đủ mạnh để chứng minh điều quy tắc cam kết.

## 6. Bất biến (invariant): điều phải luôn đúng

**Bất biến** là một điều kiện phải được duy trì qua mọi trạng thái hợp lệ của hệ thống hoặc một đối tượng. Bất biến thường rộng hơn hậu điều kiện của một thao tác đơn lẻ: mỗi thao tác thành công phải giữ cho hệ thống tiếp tục thỏa bất biến.

Trong ví dụ đặt lịch:

- **0 <= confirmed_count(slot) <= 2**.
- Một **request_id** không ánh xạ tới nhiều lịch hẹn đã xác nhận.
- Một mã lịch hẹn chỉ định danh một lịch duy nhất.
- Lịch **CANCELLED** không được tính vào số chỗ đang chiếm.

Phân biệt bằng câu hỏi:

| Khái niệm | Phạm vi câu hỏi |
| --- | --- |
| Tiền điều kiện | Trước thao tác cụ thể này, trạng thái nào cần có? |
| Hậu điều kiện | Sau thao tác cụ thể này, điều gì phải đúng? |
| Quy tắc nghiệp vụ | Chính sách nào điều khiển quyết định hoặc kết quả? |
| Bất biến | Qua mọi chuyển trạng thái hợp lệ, điều gì không được phép bị phá vỡ? |

BR-03 và bất biến sức chứa liên quan chặt chẽ. BR-03 diễn đạt chính sách nhận tối đa hai lịch; bất biến **confirmed_count <= 2** diễn đạt thuộc tính trạng thái phải luôn được giữ. Một quy tắc có thể được biểu diễn thành nhiều bất biến kỹ thuật hoặc tiêu chí kiểm thử.

## 7. Mô hình hóa thao tác bằng tiền điều kiện – hành động – hậu điều kiện

Một cách viết ngắn gọn cho ca kiểm thử:

**Given (tiền điều kiện):** khách hàng hợp lệ, xe đang hoạt động, khung giờ được công bố và có một lịch xác nhận.

**When (hành động):** khách gửi yêu cầu đặt lịch cho khung giờ ấy.

**Then (hậu điều kiện):** có đúng hai lịch xác nhận, lịch mới có mã duy nhất, phản hồi thành công; sức chứa không vượt hai.

Dạng này giúp người viết kiểm tra xem đã có đủ ba phần hay chưa. Tuy nhiên, Given–When–Then không thay thế việc định nghĩa quy tắc nghiệp vụ, dữ liệu và oracle. Nếu “khung giờ hợp lệ” không được định nghĩa ở nơi khác, Given vẫn còn mơ hồ.

### 7.1. Ví dụ tiêu chí chấp nhận cho nhánh thành công

~~~gherkin
Feature: Đặt lịch bảo dưỡng xe

Scenario: Đặt chỗ cuối cùng của khung giờ
  Given khách hàng CUST-101 đã đăng nhập
  And xe CAR-201 thuộc CUST-101 và có trạng thái ACTIVE
  And khung giờ SLOT-301 đã được công bố và còn ở tương lai
  And SLOT-301 đang có đúng 1 lịch CONFIRMED
  When CUST-101 gửi yêu cầu đặt lịch cho CAR-201 tại SLOT-301
  Then hệ thống tạo đúng 1 lịch CONFIRMED mới
  And số lịch CONFIRMED của SLOT-301 bằng 2
  And phản hồi chứa mã lịch hẹn duy nhất
~~~

### 7.2. Ví dụ tiêu chí chấp nhận cho nhánh từ chối

~~~gherkin
Scenario: Không nhận thêm lịch khi khung giờ đã đầy
  Given khách hàng CUST-102 đã đăng nhập
  And xe CAR-202 thuộc CUST-102 và có trạng thái ACTIVE
  And khung giờ SLOT-302 đã được công bố và còn ở tương lai
  And SLOT-302 đang có đúng 2 lịch CONFIRMED
  When CUST-102 gửi yêu cầu đặt lịch cho CAR-202 tại SLOT-302
  Then hệ thống từ chối vì khung giờ đã đủ chỗ
  And không tạo lịch CONFIRMED mới
  And số lịch CONFIRMED của SLOT-302 vẫn bằng 2
~~~

### 7.3. Bảng quyết định cho quy tắc đặt lịch

Bảng quyết định giúp thấy các tổ hợp điều kiện và kết quả mà không cần viết một đoạn mô tả dài:

| Điều kiện | Trường hợp A | Trường hợp B | Trường hợp C | Trường hợp D |
| --- | --- | --- | --- | --- |
| Tài khoản đã đăng nhập | Có | Có | Có | Không |
| Xe thuộc tài khoản và ACTIVE | Có | Có | Không | Không xét |
| Khung giờ đã công bố, ở tương lai | Có | Có | Có | Có |
| Số lịch CONFIRMED hiện tại | 1 | 2 | 1 | 1 |
| Kết quả | Chấp nhận | Từ chối đầy chỗ | Từ chối xe không hợp lệ | Từ chối chưa xác thực |
| Hậu điều kiện nghiệp vụ | Tăng lên 2, có mã lịch | Giữ 2, không lịch mới | Giữ nguyên số chỗ | Giữ nguyên số chỗ |

“Không xét” nghĩa là điều kiện phía sau không làm thay đổi kết quả trong trường hợp đó; nó không có nghĩa hệ thống được phép bỏ qua kiểm tra bảo mật. Bảng quyết định giúp rà soát nhánh, nhưng cần bổ sung giá trị biên, thời gian, lỗi kỹ thuật và tổ hợp đồng thời khi rủi ro yêu cầu.

## 8. Chuyển điều kiện thành ca kiểm thử

### 8.1. Bộ ca kiểm thử cơ bản

Mỗi ca dưới đây dùng dữ liệu độc lập hoặc được đặt lại đúng trạng thái trước khi chạy. Tất cả thời điểm được tính theo đồng hồ máy chủ.

| ID | Trạng thái ban đầu / tiền điều kiện | Hành động | Hậu điều kiện mong đợi |
| --- | --- | --- | --- |
| TC-01 | Khách hợp lệ, xe ACTIVE, slot tương lai có 0/2 lịch | Đặt lịch | Một lịch CONFIRMED; số chỗ 1/2; trả mã lịch. |
| TC-02 | Khách hợp lệ, xe ACTIVE, slot tương lai có 1/2 lịch | Đặt lịch | Một lịch mới CONFIRMED; số chỗ 2/2. |
| TC-03 | Khách hợp lệ, xe ACTIVE, slot tương lai có 2/2 lịch | Đặt lịch | Từ chối; vẫn 2/2; không lịch mới. |
| TC-04 | Tài khoản chưa đăng nhập hoặc phiên hết hạn | Gửi yêu cầu đặt lịch | Từ chối xác thực; không tạo lịch. |
| TC-05 | Khách đăng nhập nhưng xe không thuộc tài khoản hoặc không ACTIVE | Đặt lịch | Từ chối theo BR-01; không tạo lịch. |
| TC-06 | Slot chưa công bố hoặc thời điểm bắt đầu không ở tương lai | Đặt lịch | Từ chối theo BR-02; không tạo lịch. |
| TC-07 | Slot 1/2; hai khách hợp lệ gửi đồng thời | Gửi hai yêu cầu cạnh tranh chỗ cuối | Chỉ một lịch mới được xác nhận; cuối cùng đúng 2/2. |
| TC-08 | Một request đã được ghi nhận thành công nhưng phản hồi bị mất | Gửi lại cùng **request_id** | Trả lại kết quả ban đầu; chỉ một lịch và một mã xác nhận. |
| TC-09 | Lịch CONFIRMED bắt đầu sau đúng 2 giờ | Gửi yêu cầu hủy | Hủy thành công; trạng thái CANCELLED; giải phóng một chỗ. |
| TC-10 | Lịch CONFIRMED bắt đầu sau 1 giờ 59 phút 59 giây | Gửi yêu cầu hủy | Từ chối; lịch vẫn CONFIRMED; chỗ vẫn được tính. |

TC-07 cần gửi yêu cầu thật sự đồng thời ở điểm xử lý có thể cạnh tranh. Nếu request thứ hai chỉ được gửi sau khi request đầu hoàn tất, ca đó kiểm tra luồng tuần tự, chưa kiểm tra đầy đủ tranh chấp chỗ cuối. TC-08 phải giữ nguyên **request_id**; đổi mã sẽ kiểm tra một yêu cầu khác và không chứng minh tính idempotent.

### 8.2. Kiểm tra giá trị biên cho quy tắc thời gian

BR-04 cho phép hủy khi còn **ít nhất 2 giờ**. Các giá trị sát ngưỡng:

| Thời gian còn lại khi máy chủ nhận yêu cầu | Kết quả mong đợi |
| --- | --- |
| 2 giờ 00 phút 01 giây | Cho phép hủy |
| 2 giờ 00 phút 00 giây | Cho phép hủy |
| 1 giờ 59 phút 59 giây | Từ chối hủy |

Phải xác định rõ “thời gian còn lại” được tính theo thời điểm máy chủ **nhận** hay thời điểm khách bấm nút. Trong bài học, BR-04 đã chọn thời điểm máy chủ nhận yêu cầu. Nếu yêu cầu thực tế chưa nói rõ, đây là câu hỏi cần chủ sản phẩm quyết định trước khi kết luận PASS/FAIL.

Đối với BR-02, điều kiện “bắt đầu sau thời điểm hiện tại” có nghĩa thời điểm bắt đầu bằng đúng thời điểm máy chủ hiện tại phải bị từ chối. Khi kiểm thử, cần dùng đồng hồ giả lập hoặc dữ liệu thời gian được kiểm soát; dùng thời gian thực không cố định có thể làm ca biên không lặp lại được.

## 9. Viết một test case đủ chi tiết để tái hiện

**TC-03 — Từ chối đặt lịch khi khung giờ đã đủ chỗ**

| Trường | Nội dung |
| --- | --- |
| Mục tiêu | Xác minh BR-03: không tạo lịch xác nhận thứ ba trong một khung giờ có sức chứa 2. |
| Tiền điều kiện | Khách **CUST-102** đăng nhập; xe **CAR-202** thuộc khách và ACTIVE; slot **SLOT-302** đã công bố, bắt đầu trong tương lai; slot có đúng 2 lịch CONFIRMED. |
| Dữ liệu | Một request đặt lịch mới, **request_id=REQ-9003**; khách và xe chưa có lịch tương ứng trong slot này. |
| Các bước | (1) Đọc số lịch CONFIRMED ban đầu; (2) gửi request đặt lịch; (3) ghi nhận phản hồi; (4) đọc lại trạng thái lịch và số chỗ từ nguồn dữ liệu được cấp quyền. |
| Kết quả mong đợi | API/giao diện thông báo hết chỗ theo hợp đồng; không có lịch CONFIRMED mới; số lịch vẫn bằng 2; không trả mã lịch xác nhận thành công. |
| Điểm quan sát | Phản hồi dịch vụ, danh sách lịch đã xác nhận, trạng thái slot. |
| Bằng chứng | Mã ca, request ID, thời điểm, dữ liệu ban đầu, phản hồi, dữ liệu sau thao tác và phiên bản môi trường. |
| Tiêu chuẩn PASS | Tất cả điều kiện mong đợi đều đúng và tiền điều kiện đã được xác minh. |

Nếu giao diện hiện “Hết chỗ” nhưng dữ liệu sau thao tác có lịch thứ ba, ca phải **FAIL**. Nếu không có quyền quan sát dữ liệu và yêu cầu cần chứng minh sức chứa thực tế, bằng chứng hiện tại chưa đủ để PASS; cần bổ sung điểm kiểm tra hoặc ghi BLOCKED/chưa kết luận theo quy trình.

## 10. Test oracle, truy vết và quản lý thay đổi

### 10.1. Chọn nguồn xác định đúng/sai

Nguồn xác định kết quả mong đợi (test oracle) có thể là:

- Quy tắc nghiệp vụ được phê duyệt, như BR-01 đến BR-05.
- Tiêu chí chấp nhận đã thống nhất với chủ sản phẩm.
- Hợp đồng API quy định mã phản hồi, cấu trúc dữ liệu và lỗi.
- Trạng thái lưu ở nguồn dữ liệu có thẩm quyền.
- Tính toán độc lập hoặc quan sát người dùng khi yêu cầu liên quan trải nghiệm.

Không lấy chính đầu ra đang kiểm tra làm nguồn duy nhất cho kỳ vọng. Ví dụ, số chỗ trên giao diện có thể bị cache; nếu muốn chứng minh sức chứa, phải đối chiếu trạng thái có thẩm quyền ở phía máy chủ.

### 10.2. Bảng truy vết

| Nhu cầu | Quy tắc | Tiền điều kiện trọng yếu | Hậu điều kiện trọng yếu | Ca kiểm thử |
| --- | --- | --- | --- | --- |
| Khách đặt được lịch hợp lệ | BR-01, BR-02 | Tài khoản, xe, slot hợp lệ | Lịch CONFIRMED và có mã | TC-01, TC-02 |
| Không nhận vượt sức chứa | BR-03 | Slot ở trạng thái 1/2, 2/2 hoặc cạnh tranh | Số lịch luôn không vượt 2 | TC-02, TC-03, TC-07 |
| Không tạo lịch trùng khi gửi lại | BR-05 | Request đầu đã commit, phản hồi bị mất | Một lịch, cùng mã khi retry | TC-08 |
| Chỉ hủy đúng hạn | BR-04 | Lịch đang CONFIRMED; thời điểm được kiểm soát | CANCELLED hoặc giữ CONFIRMED | TC-09, TC-10 |

Truy vết cho biết quy tắc nào chưa có ca, ca nào chưa chạy, và kết quả nào chưa có bằng chứng đủ mạnh. Nó cũng giúp đánh giá ảnh hưởng khi quy tắc thay đổi: nếu sức chứa đổi từ 2 lên 3, các ca TC-02/03/07 và oracle liên quan đều cần được xem xét.

### 10.3. Khi quy tắc thay đổi, cập nhật cả tiền điều kiện và hậu điều kiện

Giả sử chủ sản phẩm đổi BR-03 từ tối đa 2 lịch lên tối đa 3 lịch. Không chỉ sửa một con số trong tài liệu:

1. Cập nhật quy tắc và tiêu chí chấp nhận có phê duyệt.
2. Xem lại dữ liệu chuẩn bị: ca “còn chỗ cuối” chuyển từ 1/2 thành 2/3.
3. Xem lại hậu điều kiện: thành công phải đạt 3/3, nhánh đầy phải giữ 3/3.
4. Cập nhật test case, test data, expected result và các kiểm tra bất biến.
5. Xác định các báo cáo lỗi, suite tự động hoặc hướng dẫn vận hành đang phụ thuộc vào giới hạn cũ.

Nếu chỉ sửa kỳ vọng trong test mà không cập nhật nguồn yêu cầu, nhóm có thể tạo ra hai “sự thật” khác nhau. Mỗi thay đổi cần có chủ sở hữu, phiên bản và dấu vết quyết định.

## 11. Những lỗi thường gặp khi mô tả điều kiện

| Cách viết hoặc cách làm | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| “Người dùng hợp lệ” | Không chỉ ra đăng nhập, quyền và trạng thái dữ liệu nào cần có. | Nêu từng điều kiện có thể xác minh. |
| “Đặt lịch thành công” | Không mô tả trạng thái, dữ liệu và phản hồi sau thao tác. | Nêu trạng thái CONFIRMED, mã lịch, số chỗ và điểm quan sát. |
| “Nếu còn chỗ thì đặt được” | Chưa xác định sức chứa, cách đếm và thời điểm kiểm tra. | Viết BR cụ thể, ví dụ tối đa 2 lịch CONFIRMED tại lúc commit. |
| Dùng “còn chỗ” làm tiền điều kiện của tất cả ca | Loại bỏ nhánh hết chỗ khỏi phạm vi kiểm thử. | Chuẩn bị trạng thái khác nhau theo mục tiêu từng ca. |
| Chỉ kiểm tra giao diện báo hết chỗ | Không chứng minh dữ liệu nghiệp vụ không bị thay đổi sai. | Đối chiếu API và trạng thái lưu khi cần. |
| Bỏ qua nhánh lỗi và từ chối | Không biết hệ thống có tạo dữ liệu dở dang hay không. | Mô tả hậu điều kiện cho từng nhánh, kể cả khi thất bại. |
| Không ghi thời điểm/múi giờ | Ca biên thời gian khó lặp lại, dễ có kết quả không ổn định. | Dùng thời gian máy chủ có kiểm soát và ghi múi giờ. |
| Dùng cùng request ID và request mới lẫn lộn | Không phân biệt retry với thao tác mới. | Nêu rõ định danh request và mục tiêu ca. |

## 12. Bài tập thực hành

### Bài tập 1 — Phân loại các câu

Phân loại mỗi câu là tiền điều kiện, quy tắc nghiệp vụ, hậu điều kiện hay bất biến:

1. Khách đã đăng nhập trước khi gửi yêu cầu.
2. Một khung giờ có tối đa hai lịch xác nhận.
3. Sau khi đặt thành công, hệ thống trả mã lịch hẹn.
4. Số lịch xác nhận của mọi khung giờ luôn nằm trong khoảng từ 0 đến sức chứa.
5. Khung giờ đã được gara công bố và bắt đầu trong tương lai.

**Gợi ý tự đối chiếu:** (1) tiền điều kiện; (2) quy tắc nghiệp vụ; (3) hậu điều kiện; (4) bất biến; (5) tiền điều kiện của ca thành công và đồng thời là điều kiện được BR-02 quy định.

### Bài tập 2 — Tìm chỗ mơ hồ

Yêu cầu viết: “Khách có thể hủy lịch trước giờ hẹn”. Hãy nêu ít nhất bốn câu hỏi cần làm rõ trước khi thiết kế test case.

**Gợi ý tự đối chiếu:** Hủy trước giờ bao lâu? Đúng mốc có được hủy không? Thời điểm tính là lúc nhấn nút hay máy chủ nhận request? Lịch ở trạng thái nào mới được hủy? Hủy có giải phóng chỗ ngay không? Nếu request gửi lặp thì xử lý thế nào?

### Bài tập 3 — Viết tiền điều kiện và hậu điều kiện

Với TC đặt lịch thành công ở slot 1/2, hãy viết ba tiền điều kiện có thể xác minh và ba hậu điều kiện có thể quan sát.

**Gợi ý tự đối chiếu:** Tiền điều kiện có thể gồm tài khoản đã đăng nhập, xe ACTIVE thuộc tài khoản, slot đã công bố và có 1/2 lịch. Hậu điều kiện gồm đúng một lịch CONFIRMED mới, số lịch tăng lên 2, phản hồi có mã lịch khớp với bản ghi lưu.

### Bài tập 4 — Diễn giải kết quả

Ca kiểm thử gửi request khi slot đã đầy. API trả lỗi “Hết chỗ”, nhưng dữ liệu lưu lại xuất hiện một lịch CONFIRMED thứ ba. Kết luận thế nào?

**Gợi ý tự đối chiếu:** **FAIL** theo BR-03 và hậu điều kiện nhánh từ chối. Giao diện/API báo đúng chưa đủ nếu trạng thái nghiệp vụ đã vi phạm sức chứa. Thu thập request ID, trạng thái trước/sau, thời điểm và bản ghi mới để điều tra.

### Bài tập 5 — Kiểm tra thời điểm biên

BR-04 cho phép hủy nếu còn ít nhất 2 giờ. Hãy nêu ba giá trị thời gian cần thử và kỳ vọng tương ứng.

**Gợi ý tự đối chiếu:** 2 giờ 00 phút 01 giây: cho phép; đúng 2 giờ: cho phép; 1 giờ 59 phút 59 giây: từ chối. Tất cả tính tại thời điểm máy chủ nhận request.

## Ghi nhớ để áp dụng

Khi thiết kế một ca kiểm thử, hãy mô tả rõ **trạng thái trước thao tác**, **quy tắc quyết định**, **hành động được thực hiện** và **trạng thái sau thao tác**. Tiền điều kiện giúp chuẩn bị đúng tình huống; quy tắc nghiệp vụ xác định hành vi phải tuân theo; hậu điều kiện nêu bằng chứng cần quan sát; bất biến bảo vệ tính đúng đắn xuyên suốt nhiều thao tác.

Một ca chỉ có thể được đánh giá đáng tin cậy khi kỳ vọng có nguồn đối chiếu rõ, dữ liệu và thời điểm có thể tái lập, và điểm quan sát đủ sức chứng minh điều cần kiểm tra. Đó là nền tảng để biến yêu cầu thành test case có thể thực thi, phân tích kết quả và kiểm soát chất lượng phần mềm.
