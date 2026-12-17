# Trả lại kết quả nhất quán khi cùng yêu cầu được gửi lại

> **Trọng tâm bài học:** Đặc tả kết quả của một lần xác nhận mua khi khách hoặc mạng gửi lại, đồng thời tách quyết định gốc khỏi tình hình hiện tại. **Nguyên tắc cốt lõi:** Mỗi lần trả lời phải dựa trên cùng bằng chứng cam kết, kiểm tra lại quyền xem và không tạo thêm tác động đơn, hàng, ưu đãi hoặc tiền.

## Mục tiêu học tập

- Phân biệt danh tính lần xác nhận, dữ kiện đã chấp thuận, lần truyền và đơn được chấp nhận.
- Thiết kế bảng quyết định trả kết quả cho yêu cầu đang xử lý, đã có quyết định, khác nội dung hoặc thiếu bằng chứng.
- Xây dựng phản hồi tách cam kết giá gốc khỏi trạng thái giao, thu và hoàn hiện tại.
- Kiểm chứng riêng các bất biến đơn, giữ tồn, dùng ưu đãi, thu và hoàn khi cùng yêu cầu lặp lại.
- Đặc tả đường tra cứu an toàn khi hết thời hạn gửi lại, mất quyền xem hoặc chưa xác định được kết quả.

## 1. Một lần mua không được biến thành hai quyết định chỉ vì khách chưa thấy phản hồi

Khách bấm “Đặt hàng”, màn hình quay một lúc rồi báo hết thời gian chờ. Khách bấm lại, ứng dụng tự gửi lại hoặc nhân viên hỗ trợ kiểm tra hộ. Tại thời điểm đó, hệ thống có thể chưa nhận yêu cầu đầu, đang xử lý, đã chấp nhận đơn nhưng mất phản hồi, hoặc đang chờ kết quả từ thanh toán. Người dùng không thể phân biệt các khả năng ấy chỉ bằng thông báo lỗi kết nối.

Bài toán của phân tích nghiệp vụ không dừng ở “đừng tạo hai mã đơn”. Cần trả lời rõ: **Khi nhận lại cùng một yêu cầu mua, hệ thống phải cho khách biết kết quả nào, dựa trên bằng chứng nào, và không được lặp lại những tác động nào?**

Nếu yêu cầu đầu đã tạo đơn O-830 với tổng phải trả 750.000 đồng, lần gửi lại không được trả một đơn mới giá 780.000 đồng vì bảng giá vừa đổi. Nhưng nếu O-830 sau đó đã hủy một phần, cũng không được dùng bản phản hồi gốc để nói toàn đơn vẫn đang chờ giao. Hai trách nhiệm phải đi cùng nhau:

- Giữ nhất quán **quyết định cho lần xác nhận mua ban đầu**: có được chấp nhận không, liên quan đơn nào, với cam kết giá và hàng nào.
- Trình bày chính xác **tình hình hiện tại của đơn và các nghĩa vụ liên quan**, nếu giao diện trả kèm thông tin hiện tại.

Nhất quán không đồng nghĩa mọi lần trả về cùng từng ký tự. Đó là không tạo ra những sự thật nghiệp vụ mâu thuẫn về cùng một lần mua, không nhân đôi hàng hoặc tiền và không dùng dữ liệu mới để viết lại lời hứa cũ.

Phạm vi bài này là kết quả nghiệp vụ của yêu cầu đặt hàng. Cơ chế tạo khóa, giao thức truyền tin và cấu trúc lưu trữ cụ thể do thiết kế giải pháp quyết định. Các mã và chính sách trong ví dụ là giả định học tập, không phải quy tắc chung của một nhà cung cấp thanh toán.

## 2. Xác định chính xác “cùng yêu cầu” và “cùng kết quả”

### 2.1. Bốn danh tính khác nhau

| Đối tượng | Câu hỏi nó trả lời | Có thay đổi khi gửi lại không? |
| --- | --- | --- |
| Ý định mua đã được khách xác nhận | Khách đang xác nhận lần mua nào? | Không, nếu chỉ cố biết kết quả của lần mua cũ |
| Dữ kiện được xác nhận | Khách đồng ý mua gì, giá nào, nhận ở đâu và theo điều kiện nào? | Không được âm thầm thay đổi trong một lần gửi lại |
| Lần truyền yêu cầu | Đây là lần gửi qua mạng thứ mấy? | Có thể có nhiều lần |
| Đơn hàng được chấp nhận | Cam kết bán nào đã hình thành? | Cùng yêu cầu hợp lệ chỉ liên kết một cam kết đặt hàng theo chính sách đã chọn |

Một khóa nhận diện lần xác nhận mua giúp liên kết các lần truyền, nhưng bản thân khóa không chứng minh người gọi có quyền xem đơn. Hệ thống còn phải kiểm tra phạm vi cửa hàng, chủ thể mua và dữ kiện đã gắn với yêu cầu đó.

Ví dụ, hai lần gửi đều mang `PUR-830-A`, cùng khách, cùng phiên bản giỏ đã xác nhận và cùng các thông tin nghiệp vụ đã ràng buộc thì có thể là gửi lại. Nếu lần sau thay địa chỉ giao làm đổi phí hoặc tăng số lượng, đó không còn là yêu cầu cùng nội dung. Không được lấy khóa giống nhau làm lý do bỏ qua khác biệt.

### 2.2. Kết quả có nhiều lớp

| Lớp kết quả | Nội dung | Yêu cầu nhất quán |
| --- | --- | --- |
| Tiếp nhận | Yêu cầu có được nhận diện hợp lệ và ghi nhận hay không | Không nhầm tiếp nhận với chấp nhận bán |
| Quyết định đặt hàng | Đang xác định, đã chấp nhận hoặc không chấp nhận | Không xuất hiện hai quyết định cuối trái nhau cho cùng lần xác nhận |
| Cam kết đã chấp nhận | Mã đơn, phiên bản dữ kiện, giá và phạm vi hàng | Không tính lại từ giỏ hoặc danh mục hiện hành khi trả kết quả cũ |
| Tiến độ hiện tại | Đã thu, đang giao, đã hủy, đang trả, đã hoàn | Có thể đổi theo sự kiện mới có căn cứ, phải chỉ rõ đây là thông tin hiện tại |
| Khả năng trình bày | Người hỏi có quyền xem gì; dữ liệu còn được phép hiển thị gì | Không làm lộ kết quả riêng tư chỉ vì biết khóa |

Một lần gửi lại có thể nhận được câu trả lời đầy đủ hơn lần trước. “Đã tiếp nhận, đang xác định” rồi “Đã chấp nhận, đơn O-830” là diễn tiến hợp lệ. “Đã chấp nhận O-830” rồi “Không có đơn vì hàng hiện đã hết” là mâu thuẫn nếu cam kết O-830 chưa từng bị xử lý qua một nghiệp vụ thay đổi độc lập.

### 2.3. Chốt danh sách dữ kiện có ý nghĩa nghiệp vụ

Không nên đặc tả “hai gói tin giống hệt là cùng yêu cầu” rồi bỏ qua mục đích. Đổi thứ tự trường không tạo ý định mua mới; thay dòng hàng hoặc chấp thuận mức phí khác thì có thể làm thay đổi ý định.

BA cần cùng các bên xác định dữ kiện nào được ràng buộc với lần xác nhận mua: phiên bản giỏ, dòng và số lượng, biến thể, phương án nhận hàng, địa chỉ có ảnh hưởng cam kết, phí đã chấp thuận, mã ưu đãi, quyền lợi áp dụng, tiền tệ và lựa chọn thanh toán trong phạm vi hợp đồng.

Không phải mọi thay đổi đều xử lý giống nhau. Chẳng hạn một mã theo dõi giao diện không ảnh hưởng giao dịch có thể được bỏ qua khi đối chiếu; một yêu cầu gói quà tính phí không được bỏ qua. Danh sách này phải được chốt rõ, không để mỗi màn hình tự hiểu.

## 3. Thiết kế hợp đồng trả kết quả trước khi chọn thông báo lỗi

### 3.1. Những điều một phản hồi cần giải thích được

Một phản hồi hữu ích phải cho khách hoặc nhân viên trả lời được ít nhất năm câu hỏi:

1. Tôi đang xem kết quả của lần xác nhận mua nào?
2. Yêu cầu đang chờ xác định hay đã có quyết định cuối?
3. Nếu đã chấp nhận, đơn nào là đơn của tôi và cam kết nào được giữ?
4. Tôi cần chờ, tra cứu, sửa dữ kiện để xác nhận mới hay thực hiện bước tiếp theo nào?
5. Việc gửi lại vừa rồi có tạo thêm đơn, giữ thêm tồn, dùng thêm ưu đãi hoặc thu thêm tiền không?

Không nhất thiết hiển thị toàn bộ mã kỹ thuật cho khách. Tuy vậy, dữ liệu và bằng chứng phía vận hành phải đủ để liên kết câu trả lời trên màn hình với quyết định thực tế.

### 3.2. Tách quyết định ban đầu khỏi bản cập nhật hiện tại

Một cấu trúc nghiệp vụ có thể gồm hai phần:

```json
{
  "purchase_request": {
    "reference": "PUR-830-A",
    "decision": "ACCEPTED",
    "accepted_order": "O-830",
    "confirmed_basket_version": 7,
    "accepted_price_version": 1,
    "accepted_total_vnd": 750000
  },
  "current_order_summary": {
    "order": "O-830",
    "summary_version": 12,
    "fulfillment": "DELIVERED",
    "successful_collected_vnd": 750000,
    "successful_refunded_vnd": 270000,
    "net_collected_vnd": 480000
  }
}
```

Đây là mẫu trao đổi yêu cầu, không phải lược đồ bắt buộc. `accepted_total_vnd` trả lời cam kết đã chốt khi mua; `net_collected_vnd` trả lời dòng tiền thực tế ở bản cập nhật 12. Hai số khác nhau không mâu thuẫn vì chúng có phạm vi và thời điểm khác nhau.

Nếu không đủ điều kiện lấy bản cập nhật hiện tại, hệ thống có thể chỉ trả quyết định gốc và chỉ dẫn tới trang đơn. Không được gắn dữ liệu tổng hợp cũ nhãn “hiện tại” hoặc chắp trạng thái từ nhiều thời điểm thành một ảnh tưởng như đồng nhất.

### 3.3. Trình bày theo quyền, không trả lại mù quáng một gói dữ liệu cũ

Phản hồi gốc có thể từng có địa chỉ đầy đủ, số liên hệ hoặc thông tin chỉ được xem khi đã đăng nhập. Khi khách gửi lại sau khi phiên truy cập hết hiệu lực, hệ thống không được trả toàn bộ dữ liệu ấy chỉ vì nhận ra `PUR-830-A`.

Tính nhất quán nghiệp vụ vẫn được giữ bằng liên kết nội bộ tới quyết định cũ. Phần hiển thị có thể yêu cầu xác minh lại hoặc chỉ hiện thông báo chung không tiết lộ đơn của người khác. Kiểm tra quyền xem diễn ra ở lúc trả kết quả, không chỉ ở lần xử lý đầu tiên.

Tương tự, không ghi khóa bí mật, thông tin thẻ đầy đủ hoặc dữ liệu xác thực vào thông báo và bản xuất hỗ trợ. Mục tiêu là truy vết đúng giao dịch, không tạo một đường vòng để lấy dữ liệu khách hàng.

## 4. Ma trận xử lý các lần gửi lại

| Bằng chứng khi nhận lại | Kết quả nghiệp vụ nên trả | Không được làm |
| --- | --- | --- |
| Cùng danh tính và dữ kiện; chưa có quyết định, đang có xử lý hợp lệ | Đang xác định, cùng tham chiếu theo dõi, hướng dẫn chờ hoặc tra cứu | Khởi tạo một luồng độc lập vì phản hồi trước chậm |
| Cùng danh tính và dữ kiện; đã chấp nhận | Trả liên kết tới đúng đơn và cam kết đã chấp nhận; có thể kèm tình hình hiện tại có nhãn rõ | Tạo đơn mới, tính lại giá từ giỏ đang dùng |
| Cùng danh tính và dữ kiện; đã không chấp nhận theo quyết định cuối | Trả lại kết quả không chấp nhận của lần xác nhận đó và bước tiếp theo phù hợp | Tự biến lần gửi lại thành lần mua mới vì bây giờ còn hàng |
| Cùng danh tính nhưng dữ kiện nghiệp vụ khác | Báo khác nội dung của lần xác nhận; hướng dẫn kiểm tra rồi xác nhận một lần mua mới nếu muốn | Trả đơn cũ như thể yêu cầu thay đổi đã được thực hiện |
| Không đủ quyền nhận kết quả | Trả yêu cầu xác minh hoặc thông tin tối thiểu theo chính sách | Tiết lộ khách, địa chỉ, tổng đơn của người khác |
| Đang không truy xuất được bằng chứng quyết định | Báo chưa xác định được kết quả và giữ đường tra cứu an toàn | Kết luận không có đơn chỉ vì một lần tìm không thấy |
| Khóa đã hết thời hạn hỗ trợ gửi lại nhưng vẫn còn dấu vết giao dịch liên quan | Hướng dẫn tra cứu/khôi phục có kiểm soát; không coi hết hạn là chứng minh chưa mua | Dùng lại khóa cũ để mở đơn thứ hai một cách ngầm định |
| Khách chủ động xác nhận mua thêm với danh tính lần mua mới | Xử lý như lần mua mới, kiểm tra lại điều kiện hiện tại | Trả lại đơn cũ chỉ vì giỏ có cùng sản phẩm |

Ma trận phải được chuyển thành lời giải thích trên từng kênh. Ứng dụng không nên nói “Đặt hàng thất bại, thử lại” trong khi trang web cùng tài khoản đã thấy đơn được chấp nhận. Nhân viên hỗ trợ cũng cần biết “thử lại” đang nghĩa là tra lại cùng lần mua hay xác nhận một lần mua mới.

Sơ đồ sau mô tả cách chọn câu trả lời, không yêu cầu một kiến trúc hay một mã lỗi cụ thể. Kiểm tra không đủ quyền phải dừng trước khi lộ kết quả riêng; lỗi truy xuất bằng chứng không được đi vào nhánh tạo đơn mới.

```mermaid
flowchart TD
    A["Nhận lần gửi lại và nhận diện chủ thể"] --> B{"Đủ quyền nhận kết quả?"}
    B -- "Không" --> C["Yêu cầu xác minh hoặc trả thông tin tối thiểu"]
    B -- "Có" --> D{"Cùng danh tính và dữ kiện đã ràng buộc?"}
    D -- "Khác dữ kiện" --> E["Báo khác nội dung, không đổi đơn cũ"]
    D -- "Cùng yêu cầu" --> F{"Đọc được bằng chứng quyết định?"}
    F -- "Chưa đọc được" --> G["Giữ trạng thái chưa rõ và đường xác minh"]
    F -- "Có" --> H{"Quyết định của lần mua?"}
    H -- "Chưa cuối" --> I["Trả đang xác định cùng tham chiếu"]
    H -- "Không chấp nhận cuối" --> J["Trả quyết định cũ, mua mới cần xác nhận mới"]
    H -- "Đã chấp nhận" --> K["Trả cùng đơn và cam kết giá gốc"]
    K --> L["Bổ sung hiện tại theo phiên bản và quyền xem nếu có"]
    C --> M["Không phát sinh lại tác động mua từ việc trả kết quả"]
    E --> M
    G --> M
    I --> M
    J --> M
    L --> M
```

Một lần mua mới do khách chủ động xác nhận nằm ngoài nhánh tra lại trong sơ đồ. Nó có danh tính riêng và phải qua kiểm tra điều kiện hiện tại; không được ghép vào đơn cũ chỉ vì hàng giống nhau.

## 5. Ba loại ổn định khác nhau: quyết định, tham chiếu và nội dung trình bày

### 5.1. Quyết định ổn định

Khi đã chấp nhận, kết quả đặt hàng không trở lại “chưa được chấp nhận” chỉ do kho hết hàng sau đó, giá hiện tại thay đổi hoặc trang giỏ bị làm mới. Nếu phát hiện lỗi cần hủy hoặc điều chỉnh đơn, đó phải là một nghiệp vụ có quyền, điều kiện, lịch sử và cách xử lý tiền riêng.

Tương tự, một quyết định không chấp nhận cuối cùng không tự đổi sang chấp nhận vì khách gửi lại vào ngày có hàng. Muốn mua lúc ấy, khách phải được cho biết đây là lần xác nhận mới với giá và điều kiện hiện tại. Cửa hàng có thể thiết kế cơ chế chờ hàng hoặc yêu cầu còn hiệu lực, nhưng phải công bố rằng quyết định trước chỉ là đang chờ, không phải từ chối cuối.

### 5.2. Tham chiếu ổn định

Mọi lần gửi lại đã nhận diện đúng phải chỉ về cùng yêu cầu và, nếu được chấp nhận, cùng đơn. Mã theo dõi của từng lần truyền có thể khác nhưng không được thay vai trò mã đơn.

Một thông báo như “Đã ghi nhận mã X-102” dễ gây nhầm nếu X-102 chỉ là mã lần truyền, trong khi lần trước hiện X-101. Nên ghi rõ mã dùng để theo dõi yêu cầu hoặc trả mã đơn đã chấp nhận. Nhân viên cần tra được quan hệ nhiều lần truyền → một lần xác nhận → một đơn.

### 5.3. Nội dung có thể thay đổi có kiểm soát

Những thay đổi trình bày hợp lệ gồm ngôn ngữ, cách định dạng tiền, địa chỉ trang xem đơn hoặc bản cập nhật trạng thái hiện tại. Chúng không được làm thay đổi ý nghĩa của quyết định cũ.

Ví dụ, lúc đầu hiện “Đã nhận đơn O-830, tổng chốt 750.000 đồng”. Một ngày sau có thể hiện “Lần mua này đã tạo O-830. Đơn đã giao; đã hoàn 270.000 đồng”. Không nên tiếp tục hiện nút thanh toán 750.000 đồng nếu bằng chứng hiện tại cho thấy đã thu đủ.

Nhất quán vì thế cần được nghiệm thu bằng quan hệ và bất biến nghiệp vụ, không chỉ so sánh hai bản phản hồi như hai chuỗi văn bản.

## 6. “Đang xử lý”, “chưa rõ” và “không chấp nhận” phải dẫn tới ba hành vi khác nhau

### 6.1. Đang có một xử lý hợp lệ

Hệ thống biết yêu cầu thuộc lần mua nào và công việc chưa kết thúc. Phản hồi cần chỉ rõ đang xác định, cách theo dõi và việc khách không cần xác nhận một lần mua mới ngay. Nếu cho phép hủy chờ, đó là một thao tác riêng có điều kiện, không phải xóa dấu vết rồi tái sử dụng yêu cầu.

Các lần gửi đồng thời cùng nội dung không được tạo hai quyết định cạnh tranh. Một lần có thể chờ lâu hơn hoặc chỉ nhận trạng thái đang xử lý, nhưng sau khi có kết quả cuối thì đều phải truy được cùng kết quả đó.

### 6.2. Chưa rõ vì thiếu bằng chứng hoặc mất khả năng truy cập

“Chưa tìm thấy trong lần đọc này” khác “đã xác minh không tồn tại”. Hệ thống có thể đã ghi đơn nhưng phần tra cứu cập nhật chậm, hoặc có một khoản thu chưa được đối chiếu về yêu cầu.

Trạng thái chưa rõ phải có chủ thể hoặc cơ chế tiếp tục xác minh, nguồn cần đối chiếu, giới hạn chờ và hướng xử lý khi quá hạn. Không nên để khách tự giải quyết bằng cách dùng mã mới rồi hy vọng giao dịch cũ không tồn tại.

Nếu khách thực sự muốn mua thêm trong lúc kết quả cũ chưa rõ, giao diện phải giúp họ hiểu nguy cơ có hai cam kết nếu cả hai đều hợp lệ. Không được đánh tráo thao tác “kiểm tra lại đơn cũ” thành “tạo thêm đơn” bằng một nút duy nhất.

### 6.3. Không chấp nhận cuối cùng

Phải xác định được không có cam kết bán đã chấp nhận cho yêu cầu này. Nếu đã phát sinh thu tiền ngoài ý muốn hoặc giữ quyền chưa được giải phóng, các nghĩa vụ ấy vẫn cần được hiển thị và xử lý, dù kết quả đặt hàng là không chấp nhận.

Không nên dùng câu “Không có gì xảy ra” khi tiền đang chờ hoàn. Có thể nói rõ “Yêu cầu mua không được chấp nhận; khoản thu liên quan đang được xử lý hoàn”, kèm tham chiếu theo quyền xem. Một nhãn đặt hàng không được xóa sự thật dòng tiền.

## 7. Những bất biến phải bảo vệ phía sau câu trả lời nhất quán

| Phạm vi | Bất biến cần kiểm chứng | Ví dụ kiểm tra |
| --- | --- | --- |
| Đơn | Một lần xác nhận hợp lệ không tạo thêm đơn vì gửi lại | Mất phản hồi rồi gửi ba lần vẫn liên kết O-830 |
| Cam kết giá | Trả kết quả cũ dùng đúng giá, phí và phân bổ đã chốt | Giá niêm yết tăng không đổi tổng chấp nhận 750.000 |
| Tồn | Cùng yêu cầu không giữ thêm cùng phần số lượng | Hai áo của O-830 chỉ có tổng lượng giữ hiệu lực 2, không phải 4 |
| Ưu đãi | Cùng yêu cầu không dùng hai lần cùng quyền hạn mức | Một lần sử dụng mã cấp đơn theo chính sách, không tăng theo số lần nhận yêu cầu |
| Thu | Gửi lại không khởi tạo thêm tác động thu độc lập cho cùng nghĩa vụ | Một khoản đã thu 750.000 không bị thu lại do khách mở lại màn hình |
| Hoàn | Trả kết quả đặt hàng không phát sinh thêm khoản hoàn hoặc quyền hoàn | Khoản hoàn 270.000 sau trả một áo không nhân đôi khi tra lại đơn |
| Trạng thái | Bản phản hồi cũ không làm lùi sự thật mới | Đã giao không bị đổi về mới nhận chỉ vì yêu cầu đặt được phát lại |
| Quyền xem | Biết khóa không đủ quyền đọc kết quả | Tài khoản khác không xem được địa chỉ và chi tiết O-830 |

Đừng chỉ đếm tổng số đơn. Có thể chỉ có một đơn nhưng hai lần giữ tồn, hai lần trừ điểm hoặc hai khoản thu thật. BA cần yêu cầu bằng chứng ở từng sổ nghiệp vụ.

Mặt khác, không được gộp hai khoản thu thật khác nhau chỉ vì chúng cùng số tiền. Nếu một lỗi đã làm xuất hiện hai khoản thu 750.000, trả một mã đơn duy nhất không tự sửa được lỗi tiền; cần đối soát, xác định khoản thừa và xử lý theo quy trình được phép. Câu trả lời nhất quán phải phản ánh cả ngoại lệ thay vì che bằng số tổng mong muốn.

## 8. Ví dụ hoàn chỉnh: đơn đã hình thành nhưng phản hồi đầu bị mất

### 8.1. Dữ kiện được khách xác nhận

Cửa hàng bán theo mô hình chấp nhận khi giữ được hàng và chốt được điều kiện bán. Thanh toán là trục theo dõi riêng; ca này khoản thu thành công sau khi đơn được chấp nhận. Các chính sách bên dưới chỉ áp dụng cho ví dụ:

| Thành phần | Dữ kiện |
| --- | --- |
| Yêu cầu mua | `PUR-830-A`, cùng khách K-83, cùng cửa hàng |
| Phiên bản giỏ được xác nhận | V7 |
| Dòng L1 | 2 áo × 300.000 = 600.000 đồng |
| Dòng L2 | 1 bình × 200.000 = 200.000 đồng |
| Ưu đãi cấp đơn | 80.000 đồng, phân bổ theo giá trị hàng trước giảm |
| Phân bổ ưu đãi | L1: 60.000; L2: 20.000 đồng |
| Giá trị hàng thực trả | L1: 540.000; L2: 180.000 đồng |
| Phí giao đã chấp thuận | 30.000 đồng cho toàn đơn |
| Tổng chốt | 540.000 + 180.000 + 30.000 = 750.000 đồng |
| Chính sách trả | Được trả một phần; dùng phân bổ lúc đặt, không xét lại ưu đãi phần giữ; không hoàn phí giao trong ca này |

Mỗi áo của L1 có tiền thực trả 270.000 đồng. Việc giữ tồn cho đơn là 2 áo và 1 bình. Một lần dùng ưu đãi cấp đơn được ghi nhận theo chính sách; số lượng hàng không bị nhầm thành số lần sử dụng mã.

### 8.2. Diễn tiến lần đầu và lần gửi lại

| Mốc | Sự kiện có bằng chứng | Kết quả nghiệp vụ đúng |
| --- | --- | --- |
| E01 | Nhận `PUR-830-A`, dữ kiện V7 hợp lệ | Ghi nhận lần xác nhận và bắt đầu xử lý |
| E02 | Hai phần hàng được giữ đủ cho 2 áo và 1 bình; giá được chốt | Chấp nhận đơn O-830, phiên bản giá P1, tổng 750.000 |
| E03 | Phản hồi cho thiết bị bị mất | Quyết định O-830 vẫn có hiệu lực; mất phản hồi không xóa đơn |
| E04 | Khách gửi lại `PUR-830-A` cùng V7 | Trả quyết định đã chấp nhận O-830; không chạy lại một lần mua độc lập |
| E05 | Nhận kết quả khoản thu C-830 thành công 750.000 | Trạng thái tiền cập nhật, liên kết đúng O-830 |
| E06 | Thiết bị lại gửi `PUR-830-A` cùng V7 | Vẫn trả O-830 và P1; nếu kèm hiện tại thì thể hiện đã thu 750.000 |

Tại E04, giả sử giá áo niêm yết đã tăng lên 320.000 hoặc mã giảm vừa hết lượt cho người mua mới. Những thay đổi đó không được dùng để từ chối lại O-830 đã chấp nhận. Chúng áp dụng cho một lần mua mới, không phải phép tra kết quả lần xác nhận đã chốt.

Nếu E04 xảy ra sớm hơn E02 và quyết định còn đang hình thành, phản hồi phải là đang xác định, không được khẳng định O-830 đã được chấp nhận khi chưa có bằng chứng. Khi E02 hoàn tất, việc tra lại cùng yêu cầu mới trả được kết quả cuối.

### 8.3. Sau giao hàng và trả một phần

O-830 được giao đủ. Khách trả một áo thuộc L1, được duyệt hoàn theo chính sách. Khoản hoàn RF-830-1 thành công 270.000 đồng từ khoản thu C-830. Khi đó:

```text
Hàng thực trả ban đầu = 540.000 + 180.000 = 720.000 đồng
Tổng đã thu thành công = 720.000 + 30.000 = 750.000 đồng
Giá trị áo được hoàn = 540.000 / 2 = 270.000 đồng
Tổng đã hoàn thành công = 270.000 đồng
Thu ròng = 750.000 - 270.000 = 480.000 đồng
Hàng khách giữ = 270.000 + 180.000 = 450.000 đồng
Hàng giữ + phí không hoàn = 450.000 + 30.000 = 480.000 đồng
```

Khách mở lại màn hình cũ và gửi lại `PUR-830-A`. Câu trả lời hợp lệ có thể là:

> Lần xác nhận này đã tạo đơn O-830 với tổng chốt 750.000 đồng. Đơn đã giao; một áo đã được trả và hoàn thành công 270.000 đồng. Không tạo đơn hoặc khoản thanh toán mới.

Không được trả “Đặt thành công, vui lòng thanh toán 750.000 đồng” dựa nguyên vào nút hành động của phản hồi trước khi thu tiền. Cũng không được sửa tổng chốt ban đầu thành 480.000 rồi làm mất căn cứ giải thích ưu đãi và khoản hoàn.

### 8.4. Bản bàn giao kết quả tối thiểu

| Câu hỏi nghiệm thu | Bằng chứng cần nhìn thấy |
| --- | --- |
| Cùng yêu cầu có chỉ về một đơn không? | `PUR-830-A` và các lần truyền đều liên kết O-830 |
| Tổng chấp nhận lấy từ đâu? | V7, P1, các dòng và phân bổ 60.000/20.000, phí 30.000 |
| Có giữ hàng lặp không? | Tổng lượng giữ hiệu lực trước xuất đúng 2 áo và 1 bình; lịch sử hết hiệu lực được tách riêng |
| Có dùng ưu đãi lặp không? | Một tác động sử dụng theo chính sách cho O-830, không tăng ở E04/E06 |
| Có thu/hoàn lặp không? | C-830 thu 750.000; RF-830-1 hoàn 270.000; các lần tra lại không tạo tác động tiền |
| Kết quả ban đầu và hiện tại có bị trộn không? | Quyết định chấp nhận và tổng P1 tách khỏi trạng thái giao/trả và thu ròng hiện tại |
| Người xem có đúng quyền không? | Mỗi lần nhận kết quả được kiểm tra quyền; bản hỗ trợ không lộ thông tin ngoài nhiệm vụ |

### 8.5. Những nhánh không được ép thành “gửi lại thành công”

- **Cùng `PUR-830-A` nhưng đổi số áo từ 2 thành 3:** báo khác dữ kiện; không trả O-830 như thể áo thứ ba đã được mua. Nếu khách muốn mua thêm, cần xác nhận mới với điều kiện hiện tại.
- **Cùng khóa nhưng thuộc tài khoản khác:** không tiết lộ O-830 để chứng minh khóa đã tồn tại. Quyền xem và cách báo lỗi phải theo phạm vi đã thiết kế.
- **Đơn chấp nhận nhưng khoản thu chưa rõ:** trả quyết định đơn đúng sự thật, đồng thời báo tiền đang xác định; không tự mở khoản thu thứ hai từ thao tác gửi lại yêu cầu đặt.
- **Bản tra cứu hiện tại tạm không đọc được:** trả quyết định gốc nếu còn bằng chứng và quyền; phần hiện tại phải đánh dấu chưa cập nhật, không đoán “chưa thanh toán”.
- **Hai khách tranh chiếc áo cuối ở một ca khác:** chỉ khách giữ được hàng theo quyết định hiệu lực được chấp nhận; gửi lại của khách không thắng không được tước giữ tồn của người thắng. Nếu tiền của người không được chấp nhận đến muộn, mở nghĩa vụ xử lý tiền riêng, không tự hồi sinh đơn thiếu hàng.

### 8.6. Vì sao chọn bộ quy tắc này?

1. **Gắn mọi lần truyền với PUR-830-A và O-830:** khách có thể đổi thiết bị nhưng không đổi sự đồng ý mua. Liên kết này giúp nhân viên chứng minh lần gửi E04 không phải một lần mua độc lập, thay vì chỉ suy đoán từ giỏ giống nhau.
2. **Giữ V7 và P1 bất biến cho cam kết đã chấp nhận:** 750.000 đồng phải giải thích được từ đúng giá, phân bổ và phí lúc mua. Nếu lấy giỏ hiện tại, E04 có thể trả tổng mới hoặc từ chối một cam kết hợp lệ vì mã đã hết lượt.
3. **Tách phần quyết định và phần hiện tại:** quyết định vẫn là chấp nhận O-830; thu ròng có thể từ 750.000 thành 480.000 sau trả hàng. Cách tách này vừa giữ lịch sử giá vừa ngăn màn hình cũ yêu cầu thu thêm khoản đã trả.
4. **Kiểm từng tác động thay vì chỉ đếm mã đơn:** bảng ở mục 8.4 nối được giữ 2 áo, 1 bình, quyền ưu đãi, C-830 và RF-830-1. Nhờ đó, một lỗi thu hai lần vẫn bị phát hiện dù liên kết đơn trông đúng; không dùng một mã đơn để che ngoại lệ tiền.

Ví dụ này hoàn chỉnh khi bảng phản hồi, bằng chứng ở mục 8.4 và các nhánh ở mục 8.5 cùng được bàn giao. Chỉ hiển thị câu “đã có O-830” mà không kiểm lượng giữ, ưu đãi và tiền chưa đủ nghiệm thu tính nhất quán.

## 9. Hành trình khách hàng và nhân viên khi kết quả chưa đến

### 9.1. Trên màn hình đặt hàng

Nút “Kiểm tra lại kết quả” nên tiếp tục theo dõi cùng lần xác nhận, không ngầm tạo danh tính mua mới. Nếu khách sửa nội dung, giao diện phải thể hiện sự khác biệt giữa sửa một bản nháp chưa chấp nhận và đề nghị thay đổi một đơn đã hình thành.

Khi đang chờ, lời nhắn nên cho biết yêu cầu đã được ghi nhận hoặc chưa đủ bằng chứng để xác nhận, cách theo dõi và việc có cần thao tác thêm không. Không nên đặt thông báo chung “Thanh toán thất bại” cho cả tình huống mất phản hồi đặt hàng lẫn khoản thu bị từ chối thật.

Nếu cần khách xác nhận mua mới, phải nêu rõ điều kiện mới và quan hệ với lần cũ. Không lấy sự im lặng hoặc thao tác tải lại trang làm sự đồng ý với giá mới.

### 9.2. Khi đổi thiết bị hoặc chuyển kênh hỗ trợ

Khách có thể thoát ứng dụng rồi mở web. Hợp đồng nghiệp vụ phải xác định có thể tìm lại lần xác nhận bằng cách nào sau khi xác minh đúng người. Không bắt khách nhớ một mã chỉ tồn tại trong bộ nhớ tạm của thiết bị nếu nền tảng muốn hỗ trợ tra cứu xuyên kênh.

Nhân viên cần phân biệt ba thao tác: tra cứu kết quả cũ, đề nghị thay đổi đơn có sẵn và tạo đơn mới thay khách theo thẩm quyền. Ba thao tác không được dùng cùng nút “làm lại” mà không giải thích.

Một mã giao dịch ngân hàng do khách cung cấp là dữ kiện để tra cứu, không đủ để tự suy ra đơn chưa tồn tại hoặc cấp quyền xem toàn bộ đơn. Cần đối chiếu nguồn tiền, chủ thể và liên kết đã được xác minh.

### 9.3. Khi khách nhận hai thông báo khác nhau

Nếu thông báo đầu nói đang xác định còn thông báo sau xác nhận O-830, đó có thể là diễn tiến bình thường. Nếu hai thông báo xác nhận hai đơn khác nhau cho cùng một lần mua, phải mở ngoại lệ và kiểm tra từng tác động, không yêu cầu khách tự chọn một mã để bỏ qua mã còn lại.

Thông báo đến muộn cần dẫn người xem tới tình trạng hiện tại thay vì tiếp tục kêu gọi thao tác đã không còn hợp lệ. Tuy nhiên, bản thông báo lịch sử vẫn là bằng chứng đã từng gửi gì; không xóa nó để làm cho lịch sử có vẻ nhất quán.

## 10. Thời hạn, gián đoạn và phục hồi kết quả

Một hệ thống có thể giới hạn thời gian hỗ trợ gửi lại bằng khóa ban đầu. Giới hạn kỹ thuật đó không tự xóa đơn, khoản thu hay quyền lợi đã phát sinh. BA phải phân biệt:

| Thời hạn | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| Thời gian theo dõi xử lý | Bao lâu khách chờ trước khi chuyển bước xác minh | Quá thời gian là chắc chắn thất bại |
| Thời hạn hỗ trợ gửi lại tự động | Trong bao lâu yêu cầu cũ được trả theo cơ chế tự động đã công bố | Hết hạn nghĩa là có thể tạo đơn mới không cần kiểm tra |
| Thời gian giữ tồn/ưu đãi tạm | Bao lâu quyền chờ còn hiệu lực | Phản hồi chậm tự kéo dài mọi quyền giữ |
| Thời gian lưu bằng chứng giao dịch | Theo chính sách và nghĩa vụ áp dụng của đơn vị | Luôn bằng thời hạn khóa hoặc luôn được giữ dữ liệu cá nhân đầy đủ |

Khi phải phục hồi sau sự cố, mục tiêu là tái lập liên kết với sự thật có bằng chứng: yêu cầu, đơn đã chấp nhận, phân bổ hàng, ưu đãi và giao dịch tiền. Không được tạo một “kết quả mới cho đẹp” rồi bỏ qua tác động cũ.

Nếu không thể xác định an toàn, trả trạng thái chưa xác định cùng đường xử lý ngoại lệ. Điều này kém thuận tiện hơn câu “thử đặt lại”, nhưng tránh chuyển rủi ro mua trùng sang khách mà không báo.

Với dữ liệu đã được xử lý theo chính sách lưu giữ, hệ thống phải nói đúng mức khả năng xác minh còn lại và chỉ hiển thị dữ liệu được phép. Không giữ vô thời hạn toàn bộ phản hồi chứa thông tin cá nhân chỉ để đạt mục tiêu gửi lại; thiết kế bằng chứng tối thiểu và quyền truy cập phải được xem cùng nhau.

## 11. Tiêu chí nghiệm thu theo bất biến và diễn tiến

Các tiêu chí sau là ví dụ cho hợp đồng nghiệp vụ đã mô tả, không ấn định mã lỗi hoặc giải pháp lưu trữ:

| Mã | Cho trước | Khi | Thì |
| --- | --- | --- | --- |
| AC01 | O-830 đã được chấp nhận nhưng phản hồi bị mất | Nhận lại cùng `PUR-830-A`, cùng dữ kiện và đúng quyền | Trả quyết định gắn O-830, không tạo đơn khác |
| AC02 | Cùng yêu cầu đang xử lý, chưa có quyết định cuối | Hai lần gửi cùng đến | Không có hai quyết định chấp nhận độc lập; có phản hồi chờ hoặc cùng kết quả cuối theo hợp đồng |
| AC03 | Tổng P1 của O-830 là 750.000 | Giá hiện tại và lượt mã giảm đã thay đổi | Kết quả cũ vẫn dùng P1; không xét lại như một lần mua mới |
| AC04 | O-830 đã thu thành công 750.000 | Khách mở lại yêu cầu đặt cũ | Không tạo khoản thu mới; hành động hiển thị không yêu cầu trả lại khoản đã thu |
| AC05 | Cùng khóa đã gắn V7 và 2 áo | Lần sau gửi 3 áo | Trả kết quả khác nội dung, không nhận thêm áo và không giả vờ đã đáp ứng |
| AC06 | Quyết định không chấp nhận đã cuối | Hàng về lại và khách gửi lại cùng yêu cầu | Không tự tạo cam kết mới; hướng dẫn xác nhận mới nếu khách muốn mua |
| AC07 | Yêu cầu còn đang xác định kết quả | Một lần tra cứu tạm không đọc được dữ liệu | Không kết luận không có đơn; giữ đường xác minh và không mở tác động mua mới |
| AC08 | Đơn chấp nhận nhưng khoản thu chưa rõ | Nhận lại yêu cầu đặt | Trả đúng hai lớp kết quả; không đồng nhất chấp nhận đơn với thu thành công |
| AC09 | Một lần xác nhận mới được khách chủ động đồng ý | Nội dung giống lần mua trước | Không gộp nhầm vào đơn cũ; kiểm tra điều kiện hiện tại cho lần mua mới |
| AC10 | O-830 đã giao và hoàn một áo 270.000 | Trả kết quả cùng yêu cầu cũ | Giữ tổng chấp nhận 750.000 và liên kết O-830; phần hiện tại, nếu có, thể hiện hoàn 270.000 và thu ròng 480.000 |
| AC11 | Lần xác nhận chỉ có một tác động giữ 2 áo và 1 bình | Nhận nhiều lần truyền | Sổ tồn không tăng lượng giữ theo số lần truyền |
| AC12 | Có một lần dùng ưu đãi hợp lệ của O-830 | Phát lại yêu cầu đặt và thông báo kết quả | Không dùng thêm hạn mức mã hoặc trừ thêm điểm cho cùng lần mua |
| AC13 | Người gửi biết khóa nhưng không có quyền với chủ thể mua | Hỏi lại kết quả | Không lộ mã đơn hay dữ liệu riêng ngoài mức chính sách cho phép |
| AC14 | Khóa vượt thời hạn gửi lại tự động và còn bằng chứng đơn | Khách quay lại kiểm tra | Không ngầm tái sử dụng khóa để tạo đơn mới; cung cấp đường tra cứu theo quyền |
| AC15 | Chỉ có một đơn nhưng phát hiện hai khoản thu thật | Kiểm tra tính nhất quán | Ghi ngoại lệ tiền và xử lý theo quy trình; không báo mọi thứ đúng chỉ vì có một mã đơn |
| AC16 | Nguồn tổng hợp hiện tại tạm chưa cập nhật | Trả quyết định gốc cùng phần trạng thái | Không gắn dữ liệu cũ nhãn hiện tại; nêu phiên bản hoặc tình trạng chưa cập nhật phù hợp |

Cần kiểm tra cả phản hồi mà khách thấy và sổ bằng chứng phía sau. Một ảnh màn hình hiện đúng O-830 chưa chứng minh không có lượng giữ thừa hoặc khoản thu thứ hai.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa |
| --- | --- | --- |
| Mọi lỗi kết nối đều ghi đặt thất bại | Khách đặt mới dù đơn cũ đã hình thành | Phân biệt lỗi truyền với quyết định nghiệp vụ; có đường kiểm tra cùng yêu cầu |
| Cùng khóa là trả mọi dữ liệu cũ | Người khác có thể lấy chi tiết đơn; dữ kiện đã đổi bị bỏ qua | Kiểm tra chủ thể, phạm vi, quyền và nội dung đã ràng buộc |
| Gửi lại thì chạy lại tính giá | Một lần mua có hai tổng tiền hoặc mất ưu đãi đã chấp nhận | Trả căn cứ giá của cam kết cũ; lần mua mới mới xét điều kiện hiện tại |
| Chỉ lưu mã đơn, không lưu quan hệ lần xác nhận | Không biết hai lần truyền là gửi lại hay mua thêm | Có liên kết rõ lần xác nhận, dữ kiện và đơn, cùng dấu vết quyết định |
| Chỉ đếm một đơn là đủ | Giữ hàng, trừ điểm hoặc thu tiền có thể lặp | Kiểm riêng từng tác động và từng nguồn bằng chứng |
| Luôn trả nguyên cả phản hồi trước đó | Nút trả tiền hoặc hủy có thể sai trạng thái hiện tại | Tách quyết định gốc và hành động hiện tại; đánh giá lại quyền thao tác |
| Nhất quán nghĩa là không bao giờ đổi khỏi đang xử lý | Khách mắc kẹt dù đã có quyết định | Cho phép tiến từ chưa quyết định tới kết quả có căn cứ, cùng liên kết |
| Hết hạn khóa đồng nghĩa chưa mua | Tạo cam kết trùng với giao dịch vẫn còn | Tách thời hạn cơ chế gửi lại khỏi vòng đời đơn và bằng chứng |
| Cùng sản phẩm nghĩa là cùng yêu cầu | Chặn nhầm nhu cầu mua thêm thật | Dựa vào danh tính lần xác nhận và sự đồng ý, không chỉ so giỏ |
| Đơn bị từ chối thì không cần quan tâm khoản thu muộn | Tiền khách không được giải quyết | Giữ ngoại lệ tiền, liên kết nguồn và nghĩa vụ hoàn độc lập |
| Đã có kết quả cũ thì khỏi kiểm tra quyền xem | Phiên hết hạn vẫn truy được địa chỉ, thông tin riêng | Kiểm tra quyền ở lúc trả kết quả; tách bằng chứng nội bộ khỏi phần hiển thị |
| Sửa kết quả lịch sử để khớp tình hình mới | Không giải thích được chốt giá, hủy và hoàn | Lưu quyết định cũ, ghi thay đổi qua nghiệp vụ và phiên bản phù hợp |

## Bài thực hành

Các bài sau độc lập với O-830 và độc lập với nhau. Chỉ dùng chính sách đã nêu trong từng đề, không cộng tiền hoặc quyền của các bài lại.

### Bài 1. Phản hồi bị mất và giá vừa thay đổi

Khách xác nhận `BUY-A1` cho 1 túi giá 400.000 đồng, giảm trực tiếp 40.000 đồng, phí giao 20.000 đồng. Đơn OA-1 được chấp nhận với tổng 380.000 đồng nhưng phản hồi không tới thiết bị. Trước lần gửi lại cùng dữ kiện, giá niêm yết tăng lên 450.000 và chương trình giảm kết thúc. Khách vẫn có quyền xem OA-1.

Yêu cầu:

1. Viết nội dung kết quả lần gửi lại, nêu rõ số tiền và mã đơn.
2. Nêu căn cứ dữ liệu phải dùng và những điều không được chạy lại như một lần mua mới.
3. Chỉ ra bằng chứng tồn, ưu đãi và tiền cần kiểm ngoài số lượng đơn.
4. Nếu khách thay số lượng thành 2 nhưng giữ `BUY-A1`, kết quả khác gì?

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

1. Trả quyết định đã chấp nhận OA-1, tổng chốt 380.000 đồng. Nếu chưa có dữ kiện thu tiền thì không nói đã thanh toán; có thể dẫn khách tới tình trạng hiện tại của đơn.
2. Dùng bản khách xác nhận và cam kết giá OA-1: 400.000 − 40.000 + 20.000 = 380.000. Không lấy giá 450.000 và điều kiện ưu đãi hiện tại để quyết định lại lần mua cũ.
3. Kiểm tổng lượng giữ hiệu lực đúng một túi; tác động quyền giảm theo chính sách không nhân đôi; không có khoản thu độc lập chỉ phát sinh vì gửi lại. Nếu thực tế có khoản thu trùng, phải ghi ngoại lệ, không bỏ qua vì OA-1 duy nhất.
4. Đó là cùng danh tính nhưng khác dữ kiện nghiệp vụ. Không trả OA-1 như thể đã mua hai túi, cũng không tự tạo OA-2. Cần báo khác nội dung và cho khách kiểm tra OA-1 trước khi xác nhận một nhu cầu mới.

</details>

### Bài 2. Một mã theo dõi, ba lần hỏi kết quả

`BUY-B2` có một lần xử lý hợp lệ đang chạy. Lần hỏi H1 nhận “đang xác định”. H2 không đọc được nguồn quyết định. Sau đó có bằng chứng OB-2 đã được chấp nhận; khoản thanh toán PB-2 còn chưa xác định kết quả. Không có quyết định hủy và khách chưa xác nhận mua thêm.

Yêu cầu đầu ra: lập bảng phản hồi cho H1, H2 và lần hỏi H3 sau khi có OB-2; phân biệt quyết định đơn với tiền; nêu ít nhất ba hành động phải bị chặn. Viết một thông báo ngắn cho khách tại H3 mà không cam kết tiền đã thu.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Lần hỏi | Kết quả phù hợp |
| --- | --- |
| H1 | Đang xác định cho BUY-B2, cùng tham chiếu và đường theo dõi |
| H2 | Chưa xác định được kết quả ở lần tra này; không kết luận không có đơn và không tạo lần mua mới |
| H3 | Đã chấp nhận OB-2; PB-2 còn đang xác định, không khẳng định đã thu hay đã thất bại |

Phải chặn tạo đơn mới từ H2, mở thêm tác động thu độc lập chỉ vì PB-2 chưa rõ và ghi đơn không tồn tại do lỗi đọc. Cũng không được dùng H1 cũ để làm lùi quyết định OB-2 đã có bằng chứng.

Thông báo mẫu: “Lần xác nhận này đã tạo đơn OB-2. Kết quả thanh toán đang được kiểm tra; bạn chưa cần tạo một lần đặt hàng mới. Xem tiến độ tại đơn này.” Cách theo dõi phải thực sự tồn tại trong thiết kế được nghiệm thu, không chỉ là lời hứa trên giao diện.

</details>

### Bài 3. Tổng gốc và hoàn một phần ở lần quay lại

Đơn OC-3 của `BUY-C3` gồm 2 hộp trà giá 150.000 đồng/hộp và 1 cốc giá 100.000 đồng. Giảm cấp đơn 40.000 đồng phân bổ theo giá trị trước giảm: dòng trà nhận 30.000, cốc nhận 10.000. Phí giao 20.000 đồng. Đã thu đủ. Sau giao, khách trả một hộp trà; chính sách không xét lại ưu đãi phần giữ và không hoàn phí giao. Khoản hoàn được xác nhận thành công trước khi khách gửi lại yêu cầu đặt ban đầu.

Yêu cầu:

1. Tính tổng chốt, tiền hoàn và thu ròng.
2. Thiết kế hai phần kết quả: quyết định lần mua ban đầu và tình hình hiện tại.
3. Nêu vì sao không sửa tổng chấp nhận thành thu ròng, cũng không tiếp tục yêu cầu trả tổng chấp nhận.
4. Viết hai tiêu chí kiểm chứng gửi lại không làm phát sinh thu/hoàn mới.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Tiền trà thực trả là 300.000 − 30.000 = 270.000, tức 135.000 đồng/hộp. Cốc thực trả 90.000. Tổng chốt = 270.000 + 90.000 + 20.000 = 380.000 đồng. Hoàn một hộp 135.000; thu ròng = 245.000. Hàng giữ 135.000 + 90.000 = 225.000, cộng phí 20.000 cũng bằng 245.000.

Phần quyết định giữ BUY-C3 → OC-3, bản giá gốc và tổng chấp nhận 380.000. Phần hiện tại thể hiện đã giao, đã thu 380.000, hoàn thành công 135.000 và thu ròng 245.000, với phiên bản hoặc mốc cập nhật phù hợp. Tổng gốc giải thích cam kết, còn thu ròng giải thích dòng tiền; thay cái này bằng cái kia sẽ mất dấu phép hoàn.

Hai tiêu chí mẫu:

- Cho trước khoản thu gốc đã thành công 380.000, khi nhận lại cùng BUY-C3 và dữ kiện, thì không có khoản thu mới và hành động hiển thị không yêu cầu trả lại 380.000.
- Cho trước khoản hoàn 135.000 đã thành công, khi khách gửi lại yêu cầu đặt hoặc tra lại nhiều lần, thì tổng hoàn vẫn 135.000; không tạo thêm giao dịch hay quyền hoàn chỉ từ thao tác tra cứu.

</details>

### Bài 4. Bàn giao quy tắc cho sáu tình huống khác nhau

Cửa hàng muốn một bảng quyết định thống nhất cho web, ứng dụng và hỗ trợ. Xét sáu tình huống độc lập:

| Ca | Dữ kiện |
| --- | --- |
| D1 | BUY-D1 đã không chấp nhận cuối vì không giữ được hàng; nay hàng đã về; khách chỉ bấm kiểm tra lại |
| D2 | BUY-D2 đã chấp nhận OD-2; người hỏi hiện là tài khoản khác và không được ủy quyền |
| D3 | BUY-D3 đã chấp nhận OD-3 với 1 sản phẩm; lần sau giữ khóa nhưng đổi thành 2 |
| D4 | BUY-D4 vượt thời hạn gửi lại tự động; vẫn còn bằng chứng liên kết OD-4 |
| D5 | Khách chủ động xác nhận mua thêm, tạo BUY-D5-NEW; giỏ giống hệt một đơn cũ đã chấp nhận |
| D6 | Chỉ có OD-6 cho BUY-D6 nhưng đối soát xác minh có hai khoản thu thật cùng 500.000 đồng cho nghĩa vụ 500.000 |

Yêu cầu: với mỗi ca, nêu kết quả trả, tác động mới được hoặc không được phát sinh, và bằng chứng cần lưu. Sau đó viết ba tiêu chí Given–When–Then cho các ca dễ gây mua trùng hoặc lộ dữ liệu. Không tự quyết định phương thức xử lý khoản tiền thừa khi đề chưa nêu thẩm quyền.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

| Ca | Kết quả và tác động | Bằng chứng |
| --- | --- | --- |
| D1 | Trả quyết định không chấp nhận của BUY-D1. Mua khi hàng về cần sự xác nhận mới với điều kiện hiện tại | Quyết định từ chối cuối, căn cứ không giữ được hàng, quan hệ với lần xác nhận |
| D2 | Không trả chi tiết OD-2 ngoài mức cho phép; yêu cầu xác minh hoặc từ chối theo chính sách, không xử lý lại mua | Chủ thể yêu cầu, kết quả kiểm tra quyền và dấu vết truy cập phù hợp |
| D3 | Báo khác nội dung; không âm thầm thêm sản phẩm vào OD-3 hay mở đơn thứ hai | Nội dung đã gắn BUY-D3 và khác biệt có ý nghĩa nghiệp vụ |
| D4 | Đi theo đường tra cứu/khôi phục có kiểm soát; không coi hết hạn là quyền tạo lại | Liên kết còn lại tới OD-4, phạm vi thời hạn và kết quả xác minh |
| D5 | Xử lý lần mua mới sau kiểm tra hàng, giá và quyền hiện tại; không gộp vì giỏ giống | Sự đồng ý mua thêm, danh tính mới và cam kết được chấp nhận nếu có |
| D6 | Giữ liên kết một đơn nhưng báo ngoại lệ hai khoản thu; chặn thu thêm và chuyển xử lý tiền thừa theo quyền | Hai tham chiếu khoản thu thật, nghĩa vụ 500.000, lịch sử đối soát và quyết định xử lý được phê duyệt |

Ba tiêu chí mẫu:

1. Cho trước D1 đã từ chối cuối, khi khách chỉ kiểm tra lại sau khi có hàng, thì không tự tạo đơn; nếu khách chọn mua mới, phải xác nhận điều kiện hiện tại bằng lần xác nhận mới.
2. Cho trước D2 không có quyền xem, khi người hỏi cung cấp đúng khóa, thì không nhận được mã đơn, địa chỉ hoặc chi tiết riêng ngoài mức chính sách cho phép; liên kết nghiệp vụ cũ không bị xóa hoặc xử lý lại.
3. Cho trước D6 có hai khoản thu thật, khi trả kết quả cùng yêu cầu, thì không tạo khoản thu thứ ba và không báo “đã đúng hoàn toàn”; ngoại lệ phải trỏ được tới cả hai khoản và người chịu trách nhiệm xử lý. Không tự ghi khoản hoàn đã thành công khi mới phát hiện thừa tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “cùng kết quả” không có nghĩa mọi lần trả về cùng từng ký tự?
2. Khi quyết định đã chấp nhận nhưng phần tổng hợp hiện tại tạm không đọc được, nên giữ điều gì và tuyệt đối không kết luận điều gì?
3. Biết khóa của lần mua khác với có quyền xem kết quả ở điểm nào?
4. Vì sao cùng giỏ và cùng khách vẫn có thể là hai lần mua hợp lệ khác nhau?
5. Hết thời hạn gửi lại tự động có chứng minh được đơn cũ chưa từng tồn tại không? Vì sao?
6. Vì sao một mã đơn duy nhất chưa đủ chứng minh cơ chế gửi lại đã bảo vệ đúng quyền lợi khách?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Tính nhất quán nằm ở quyết định, tham chiếu đơn và cam kết của cùng lần xác nhận. Ngôn ngữ, cách định dạng hay phần tình hình hiện tại có thể đổi có căn cứ; không được vì thế tính lại tổng chấp nhận hoặc tạo cam kết mới.
2. Giữ quyết định gốc, đơn và giá đã có bằng chứng theo quyền xem; phần hiện tại phải nêu chưa cập nhật hoặc dẫn tới đường tra cứu. Không kết luận chưa thanh toán, chưa giao hay không có đơn chỉ vì lần đọc này thất bại.
3. Khóa giúp liên kết các lần truyền với một ý định mua; nó không thay xác minh chủ thể và phạm vi quyền. Trả lại gói dữ liệu cũ khi phiên đã hết hạn có thể làm lộ đơn và địa chỉ, nên quyền xem phải kiểm ở mỗi lần trả kết quả.
4. Khách có thể chủ động xác nhận mua thêm cùng sản phẩm. Cần danh tính và bằng chứng đồng ý của lần mới, rồi kiểm hàng, giá và quyền hiện tại; chỉ so dữ liệu giỏ sẽ gộp nhầm hai nhu cầu thật.
5. Không. Đó là giới hạn một cơ chế tự động, không phải sự thật về đơn, khoản thu hay nghĩa vụ đã phát sinh. Cần tra cứu hoặc phục hồi theo bằng chứng còn được phép giữ; không ngầm tạo lại đơn bằng khóa cũ.
6. Một đơn vẫn có thể bị giữ hàng, dùng mã, trừ điểm hoặc thu tiền hai lần. Phải kiểm từng sổ tác động và tham chiếu nguồn; nếu đã có hai khoản thu thật, cần mở ngoại lệ và xử lý theo quyền, không xóa một khoản để ép kết quả trông đúng.

</details>

## Checklist nghiệm thu

- [ ] Nhận diện được lần xác nhận theo chủ thể và phạm vi cửa hàng, không dùng mã lần truyền thay cho mã lần mua.
- [ ] Danh sách dữ kiện ràng buộc phân biệt được thay đổi có ý nghĩa như số lượng, phí và địa chỉ với dữ kiện trình bày.
- [ ] Gửi lại cùng nội dung khi đã chấp nhận luôn trỏ đúng đơn và phiên bản cam kết, không tính lại theo giỏ hiện tại.
- [ ] Đang xử lý, chưa rõ và không chấp nhận cuối có phản hồi cùng bước theo dõi khác nhau, không cùng bị gọi là thất bại.
- [ ] Cùng khóa nhưng khác dữ kiện bị báo rõ, không âm thầm sửa đơn cũ hoặc tạo đơn mới.
- [ ] Quyết định gốc tách khỏi phần hiện tại; mỗi phần tổng hợp có nguồn hoặc phiên bản đủ để giải thích.
- [ ] Kiểm độc lập lượng giữ, sử dụng ưu đãi, khoản thu và khoản hoàn, không chỉ kiểm tổng số đơn.
- [ ] Kết quả cũ không làm lùi trạng thái mới và không khôi phục nút thu tiền khi khoản tương ứng đã thu đủ.
- [ ] Quyền xem được đánh giá lại ở lúc trả kết quả; biết khóa không mở được dữ liệu riêng của người khác.
- [ ] Hết thời hạn tự động hoặc lỗi tra cứu không cho phép ngầm mở một cam kết mua mới; có đường xác minh an toàn.
- [ ] Lần mua thêm thật được ghi nhận bằng sự đồng ý và danh tính mới, không bị gộp chỉ vì giỏ giống nhau.
- [ ] Ca trả một phần chứng minh tổng gốc 750.000, hoàn 270.000 và thu ròng 480.000 không bị cộng, trừ hoặc phát sinh lại khi hỏi nhiều lần.

## 12. Bản bàn giao nghiệp vụ cần chốt được gì?

Trước khi chuyển yêu cầu sang thiết kế và kiểm thử, BA nên bàn giao một hợp đồng rõ về danh tính lần xác nhận, phạm vi chủ thể/cửa hàng, dữ kiện được ràng buộc và cách phân biệt gửi lại với mua thêm. Tiếp đó là bảng kết quả cho từng trạng thái có bằng chứng: đang xác định, đã chấp nhận, không chấp nhận cuối, khác nội dung, không đủ quyền hoặc không thể xác minh an toàn.

Bản bàn giao cần mô tả các phần bất biến của quyết định và phần hiện tại có thể đổi; nguồn của tổng tiền; liên kết tới đơn, tồn, ưu đãi, khoản thu và hoàn; cách theo dõi khi kết quả chưa rõ; giới hạn thời gian và đường xử lý ngoại lệ. Những câu “cùng yêu cầu thì trả cùng kết quả” hoặc “chống trùng theo khóa” không thay thế được các nội dung này.

Một sản phẩm tốt giúp nhân viên trả lời được cả hai câu: “Lần mua ấy cuối cùng đã tạo ra gì?” và “Bây giờ khách còn nghĩa vụ hay quyền lợi nào?”. Hai câu trả lời phải cùng dựa vào một lịch sử có thể giải thích, nhưng không được bị ép thành một số tiền hoặc một nhãn duy nhất.

Khi khách bấm lại chỉ vì chưa thấy phản hồi, hệ thống cần giúp họ biết sự thật của lần mua cũ. Chỉ khi khách thực sự xác nhận một lần mua mới, hệ thống mới được xử lý một ý định mua mới với những điều kiện mới tương ứng.

## Tài liệu tham khảo

1. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách nhận diện lần gửi lại, đối chiếu tham số và hành vi kết quả theo phiên bản API; không lấy thời hạn hoặc cách lưu phản hồi của nhà cung cấp làm quy tắc chung cho vòng đời đơn.
2. [Amazon Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra tính tương đương về ý nghĩa, yêu cầu đến muộn và trường hợp cùng định danh nhưng khác ý định; dùng để đặt câu hỏi cho hợp đồng nghiệp vụ của lần mua.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần và trạng thái khoản hoàn để đối chiếu riêng tiền đã thu, đang hoàn và đã hoàn; chính sách giá, ưu đãi và hoàn phí trong bài vẫn là giả định của ca học tập.
