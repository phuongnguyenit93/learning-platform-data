# Xác định thời hạn lưu kết quả chống trùng phù hợp với hành trình mua

> **Trọng tâm bài học:** Chọn thời hạn theo hành trình gửi lại và từng lớp bằng chứng của một lần xác nhận mua, không chỉ theo lịch dọn dữ liệu. **Nguyên tắc cốt lõi:** Rút gọn phản hồi không làm yêu cầu cũ thành ý định mới; đơn, giữ hàng, ưu đãi và nghĩa vụ tiền phải tiếp tục truy được về đúng nguồn.

## Mục tiêu học tập

- Phân biệt hạn chấp nhận mới, hạn gửi lại, hạn giữ phản hồi, hạn giữ tồn và thời gian xử lý nghĩa vụ tiền.
- Thiết kế chính sách nhiều lớp với mốc bắt đầu, điều kiện rút gọn và hành vi sau hạn rõ ràng.
- Kiểm chứng một lần xác nhận không phát sinh thêm đơn, giữ hàng, lượt ưu đãi hoặc khoản thu sau khi phản hồi đã rút gọn.
- Xử lý hồ sơ chưa rõ, tiền đến muộn và nguồn gửi lại nội bộ mà không hồi sinh quyền hàng đã kết thúc.
- Viết tiêu chí nghiệm thu trước, đúng và sau hạn; phân biệt tra cứu đơn cũ với một xác nhận mua mới.

## 1. Thời hạn lưu là một cam kết nghiệp vụ, không chỉ là thời gian dọn dữ liệu

Khách nhấn xác nhận mua, cửa hàng đã chấp nhận đơn nhưng phản hồi bị mất khi điện thoại đổi mạng. Khách quay lại sau vài phút và nhấn thử lại. Hệ thống cần trả về kết quả của lần xác nhận trước, không tạo một đơn khác, không giữ thêm hàng và không dùng mã ưu đãi lần nữa. Việc này chỉ làm được khi còn đủ bằng chứng để nhận ra hai lần truyền thuộc cùng một ý định mua.

Nếu cửa hàng chỉ giữ kết quả chống trùng trong vài phút vì muốn tiết kiệm dung lượng, khoảng thời gian đó có thể ngắn hơn hành trình thật của người mua. Ngược lại, lưu nguyên mọi phản hồi chứa thông tin cá nhân không thời hạn cũng không phải thiết kế tốt. Bài toán cần giải là **giữ loại bằng chứng nào, trong bao lâu, theo mốc nào và làm gì khi bằng chứng chi tiết đã được rút gọn**.

Trong bài này, “chống trùng” chỉ việc cùng một yêu cầu nghiệp vụ được gửi lại không tạo thêm tác động thuộc phạm vi đã cam kết. Nó không có nghĩa hai giỏ giống nhau luôn là cùng một lần mua, cũng không bảo đảm mọi hệ thống bên ngoài có cùng thời hạn nhớ kết quả. Một người có thể chủ động mua lại đúng hai món cũ; lần mua mới phải được xác nhận mới và kiểm tra lại điều kiện hiện tại.

Đầu ra người phân tích cần bàn giao không phải câu “đặt thời hạn ba ngày”, mà là bộ quy tắc giải thích được:

- Ba ngày tính từ lúc nào, áp dụng cho việc gửi lại nào và kênh nào.
- Đơn đã được chấp nhận nhưng chưa trả được phản hồi được bảo vệ ra sao.
- Kết quả chưa rõ có bị xóa như một phản hồi đã kết thúc không.
- Sau khi hết hạn trả lại phản hồi cũ, hệ thống còn nhận diện mã cũ bằng gì.
- Một lần đặt gửi lại có thể khiến giữ hàng, trừ lượt mã hoặc thu tiền thêm lần nữa không.
- Khi người mua trở lại sau khoảng nghỉ dài, họ được xem đơn cũ, tiếp tục việc đang dở hay phải xác nhận một lần mua mới.

Các khoảng thời gian và số tiền dưới đây là **giả định học tập của từng ca**. Không có thời hạn chung phù hợp mọi cửa hàng, phương thức thanh toán hoặc nhà cung cấp. Chính sách lưu hồ sơ tài chính và dữ liệu cá nhân cần được xác nhận riêng; chúng không được suy từ một con số chống trùng trong bài.

## 2. Tách các loại thời hạn thường bị gọi chung là “hết hạn”

### 2.1. Một thời hạn không đại diện cho cả hành trình

| Đối tượng | Câu hỏi thời hạn cần trả lời | Hết hạn không tự có nghĩa gì? |
| :--- | :--- | :--- |
| Báo giá hoặc bản giỏ đã xác nhận | Khách còn được chấp nhận giá và điều kiện này đến khi nào? | Không xóa đơn đã chấp nhận theo giá đó |
| Giữ tồn | Phần hàng được dành tạm đến mốc nào? | Không xóa nghĩa vụ tiền đã thu và không tạo quyền giữ mới |
| Yêu cầu chấp nhận đơn | Cửa hàng còn cho phép chốt yêu cầu này hay đã kết thúc khả năng chốt? | Không mặc nhiên cho rằng trước đó chưa từng tạo đơn |
| Bản ghi nhận diện gửi lại | Còn nhận ra yêu cầu thuộc lần xác nhận nào? | Không phải thời hạn sống của đơn hàng |
| Bản phản hồi đã lưu | Có thể trả nguyên nội dung phản hồi trước đến khi nào? | Không phải bằng chứng duy nhất về tác động đã xảy ra |
| Khả năng tra cứu kết quả | Khách hoặc nhân viên còn lấy được kết luận đặt hàng bằng cách nào? | Không nhất thiết phải lưu nguyên mọi trường của phản hồi ban đầu |
| Một lần thử thanh toán | Còn chờ, hủy hoặc tra cứu lần thử này trong phạm vi nào? | Không phải thời hạn chống tạo đơn trùng của cửa hàng |
| Lượt ưu đãi đã dành hoặc đã dùng | Khi nào nhả, dùng hoặc phục hồi quyền ưu đãi? | Không tự nhả vì bản phản hồi chống trùng bị dọn |
| Hồ sơ đơn và chứng từ tiền | Cần lưu bằng chứng giao dịch phục vụ những mục đích đã xác định bao lâu? | Không cho phép phơi bày thông tin đó qua mã yêu cầu cũ không có kiểm tra quyền |

Một giỏ có báo giá hết hiệu lực sau 20 phút vẫn có thể dẫn tới một đơn đã được chấp nhận hợp lệ ở phút thứ 10. Khách gửi lại ở phút thứ 30 phải biết kết quả của lần mua đã chốt. Không được chạy lại giá hiện tại rồi kết luận yêu cầu cũ thất bại, vì điều đó thay đổi lịch sử.

Tương tự, việc quyền giữ hàng đã hết không chứng minh đơn chưa được tạo hoặc tiền chưa được thu. Cần đọc đúng bằng chứng của lần xác nhận. Có thể kết quả đặt đã thất bại nhưng xuất hiện tiền muộn cần xử lý; đó là một nghĩa vụ riêng, không phải lý do tự chấp nhận lại đơn bằng mã cũ.

### 2.2. “Lưu kết quả” có ít nhất ba mức

**Mức phản hồi đầy đủ:** giữ nội dung đã phát hành, có thể gồm mã đơn, số tiền, thông điệp và các trường đã công bố. Cần chốt rõ có cam kết trả lại nguyên phản hồi hay chỉ trả lại cùng kết quả nghiệp vụ. Không nên lưu trường nhạy cảm chỉ vì nó từng xuất hiện trên một màn hình.

**Mức kết luận và liên kết:** giữ danh tính lần xác nhận, kết luận có hay không có đơn, mã đơn hoặc hồ sơ ngoại lệ và phiên bản căn cứ. Khi khách quay lại, hệ thống dựng màn hình từ kết luận đó và dữ liệu được phép xem hiện tại. Đây không phải giả vờ rằng phản hồi dựng lại là bản nguyên văn của ngày trước.

**Mức dấu vết tối thiểu chống tái sử dụng:** giữ đủ để biết mã cũ không còn được chấp nhận như yêu cầu mới, dù không còn trả đầy đủ nội dung giao dịch qua đường gửi lại. Có thể hướng người có quyền sang tra cứu đơn hoặc quy trình hỗ trợ. Dấu vết tối thiểu vẫn có thể là dữ liệu cần bảo vệ; “tối thiểu” không đồng nghĩa vô hại.

Đơn gốc, liên kết nguồn và sổ tác động nghiệp vụ là các bằng chứng khác với bộ nhớ phản hồi. Dọn bản phản hồi không được xóa ngầm quan hệ giữa lần xác nhận và đơn đã tạo.

## 3. Xác định danh tính đang được giữ trước khi chọn số ngày

### 3.1. Nhận diện một lần xác nhận mua

Một kết quả chống trùng phải gắn với **một lần xác nhận của một chủ thể trong một phạm vi xác định**, không chỉ một chuỗi mã đứng riêng. Bản mô tả nghiệp vụ nên trả lời được các trường sau:

| Nhóm thông tin | Nội dung cần xác định | Vì sao ảnh hưởng thời hạn? |
| :--- | :--- | :--- |
| Phạm vi | Cửa hàng, người bán hoặc miền giao dịch nào quản lý lần xác nhận | Cùng chuỗi mã ở phạm vi khác không được trả nhầm kết quả |
| Chủ thể | Tài khoản hoặc quan hệ được xác minh để xem và tiếp tục | Khách đổi thiết bị không có nghĩa mất quyền, nhưng có mã không tự tạo quyền |
| Ý định | Mã lần xác nhận mua và thời điểm phát hành | Cần phân biệt gửi lại với lần mua chủ động mới |
| Căn cứ khách xác nhận | Phiên bản giỏ, dòng, lượng, giá, phí, lựa chọn giao và ưu đãi liên quan | Mã cũ với nội dung đổi phải là xung đột, không kéo dài thời hạn rồi ghi đè |
| Trạng thái quyết định | Chưa quyết định, đang xử lý, đã chấp nhận, đã từ chối hoặc cần đối soát | Không thể dọn mọi trạng thái cùng một cách |
| Kết quả | Mã đơn, lý do từ chối hoặc hồ sơ chưa rõ | Kết quả đã chốt cần được truy lại sau khi bản phản hồi chi tiết rút gọn |
| Tác động liên quan | Giữ hàng, sử dụng ưu đãi, lần thử và khoản thu | Có thể còn tác động sống sau khi cửa nhận yêu cầu đã đóng |
| Mốc thời hạn | Hết quyền chấp nhận, hết khả năng gửi lại, xét rút gọn, đóng đối soát | Mỗi mốc bảo vệ một quyết định khác nhau |

Không nhất thiết gom toàn bộ các trường vào một bản ghi vật lý. Đây là danh mục yêu cầu và quan hệ phải truy được, không phải thiết kế bắt buộc một bảng duy nhất.

### 3.2. Hết hạn mã không biến giỏ cũ thành lần mua mới

Cần phân biệt ba yêu cầu của khách:

1. **“Tôi chưa biết lần trước có mua được không.”** Đây là tra cứu hoặc gửi lại cùng lần xác nhận, phải hướng về kết quả cũ.
2. **“Tôi muốn tiếp tục việc thanh toán của đơn đã có.”** Đây là bước tiếp theo trên đúng đơn với điều kiện tiền còn phù hợp, không phải tạo lại đơn.
3. **“Tôi muốn mua thêm giống lần trước.”** Đây là ý định mới, cần xác nhận mới, định danh mới và kiểm tra lại tồn, giá, ưu đãi.

Nếu ứng dụng tự sinh mã mới sau khi không tìm thấy mã cũ, cả ba trường hợp có thể bị biến thành trường hợp thứ ba. Hệ quả là có hai đơn, hai giữ chỗ hoặc hai khoản thu trong khi khách chỉ muốn biết lần mua đầu đã thành công hay chưa.

## 4. Vẽ hành trình gửi lại và thu thập bằng chứng vận hành

### 4.1. Đi từ các điểm khách có thể mất dấu kết quả

Không chỉ khảo sát thao tác nhấn hai lần liên tiếp. Cần xem cả:

- Mạng mất sau khi máy chủ chấp nhận nhưng trước khi màn hình hiện mã đơn.
- Ứng dụng đóng, điện thoại hết pin hoặc khách đăng nhập lại trên thiết bị khác.
- Khách đi qua trang thanh toán rồi trở lại cửa hàng bằng một đường khác.
- Trình duyệt mở lại tab cũ; người mua bấm từ lịch sử, thông báo hoặc bản nháp đã lưu.
- Khách ở vùng mạng kém, chỉ quay lại khi có kết nối ổn định.
- Hàng đợi truyền lại sau gián đoạn dịch vụ hoặc sau khi hệ thống phục hồi.
- Nhân viên nhận cuộc gọi hỗ trợ rồi gửi lại thao tác từ công cụ nội bộ.
- Công việc xử lý hàng loạt còn lưu yêu cầu cũ và có thể được chạy lại.
- Thiết bị ngoại tuyến giữ bản xác nhận chưa được máy chủ chấp nhận.

Mỗi nguồn cần có chủ sở hữu trả lời: nó có thể gửi lại tối đa đến khi nào, có tôn trọng thời hạn máy chủ không, người vận hành có thể chạy lại thủ công hay không. Một nguồn không có giới hạn gửi lại là một rủi ro chưa được giải quyết, không phải số liệu để lấy trung bình.

### 4.2. Bộ dữ liệu cần hỏi để chốt thời hạn

| Bằng chứng cần thu | Cách dùng trong quyết định | Cảnh báo khi diễn giải |
| :--- | :--- | :--- |
| Khoảng cách từ xác nhận đến lần gửi lại cuối | Ước lượng nhu cầu khách cần được hỗ trợ | Trung bình ngắn không loại bỏ đuôi dài có rủi ro lớn |
| Số lần kết quả chưa rõ và thời gian đối soát | Xác định chính sách bảo vệ hồ sơ chưa kết thúc | Không coi thời gian kết thúc thông thường là hạn cứng cho ca bất thường |
| Thời hạn hàng đợi và cách chạy lại | Chốt cửa tiếp nhận bản tin cũ | Cấu hình đang dùng cần được kiểm tra, không chỉ nghe mô tả |
| Chu kỳ hỗ trợ và khôi phục dịch vụ | Bảo đảm nhân viên không tạo bản sao khi xử lý ca cũ | Hỗ trợ muộn có thể cần tra cứu thay vì được phép thực hiện lại |
| Cam kết của luồng thanh toán liên quan | Tách thời hạn một lần thử tiền khỏi lần xác nhận mua | Không lấy thời hạn của nhà cung cấp làm bảo đảm đầu-cuối của cửa hàng |
| Dung lượng và dữ liệu nhạy cảm trong phản hồi | Chọn rút gọn thay vì giữ bản đầy đủ vô hạn | Tiết kiệm dung lượng không đủ để biện minh mất bằng chứng chống trùng |
| Tỷ lệ sự cố và mức ảnh hưởng tiền/hàng | Xác định mức bảo vệ và cảnh báo cần thiết | Không bỏ qua món hàng cuối hoặc khoản thu lớn vì ít gặp |

Người phân tích không phải tự đoán số ngày khi thiếu dữ liệu. Có thể đề xuất chính sách tạm thời với các giả định cụ thể, ca thử bắt buộc và người chịu trách nhiệm xác nhận. Những nguồn chưa kiểm chứng cần được ghi là khoảng trống, không trình bày như bảo đảm đã có.

### 4.3. Một sơ đồ quyết định bằng ngôn ngữ nghiệp vụ

```mermaid
flowchart TD
    A["Nhận mã lần xác nhận"] --> B{"Đúng chủ thể và phạm vi?"}
    B -- "Không" --> C["Từ chối truy cập, không lộ kết quả"]
    B -- "Có" --> D{"Mã thuộc lượt đã đóng?"}
    D -- "Có" --> E["Chặn thực thi cũ, chuyển tra cứu có kiểm quyền"]
    D -- "Không" --> F{"Dữ kiện khớp bản xác nhận?"}
    F -- "Không" --> G["Báo xung đột, giữ nguyên bằng chứng"]
    F -- "Có" --> H{"Đã có kết luận?"}
    H -- "Có" --> I["Trả cùng kết luận hoặc liên kết đúng đơn"]
    H -- "Chưa rõ" --> J["Đối soát cùng hồ sơ, không thực hiện độc lập"]
    E --> K{"Khách muốn mua thêm rõ ràng?"}
    K -- "Có" --> L["Xác nhận mới, kiểm giá, tồn và quyền ưu đãi mới"]
    K -- "Không" --> M["Theo dõi đơn cũ hoặc hồ sơ đang xác minh"]
```

Luồng trên không cho phép “không tìm thấy” trở thành bằng chứng “chưa từng thực hiện”. Đây là điểm quyết định quan trọng nhất khi dữ liệu được rút gọn hoặc hết hạn.

## 5. Thiết kế các mốc thời gian theo trạng thái

### 5.1. Phân biệt đồng hồ tuyệt đối và đồng hồ trượt

**Thời hạn tuyệt đối** tính từ một mốc cố định, chẳng hạn lúc máy chủ phát hành lần xác nhận hoặc lúc chấp nhận hợp lệ. Cùng một lần mua có một mốc kết thúc cửa tiếp nhận, không được kéo dài chỉ vì có người gửi lặp.

**Thời hạn trượt** kéo dài theo một hoạt động đủ điều kiện. Nó có thể hữu ích cho phiên làm việc hoặc trải nghiệm xem, nhưng không nên được mặc định áp dụng cho mọi bản ghi chống trùng. Nếu mọi bản tin lặp đều gia hạn dữ liệu, một nguồn lỗi có thể giữ hồ sơ mãi mãi và làm sai kế hoạch rút gọn.

Có thể dùng cả hai cho hai mục đích khác nhau. Ví dụ, trang hỗ trợ có phiên truy cập riêng, còn cửa chấp nhận lại lần xác nhận cũ vẫn đóng ở hạn tuyệt đối đã công bố. Việc nhân viên mở màn hình không làm hồi sinh quyền chấp nhận một yêu cầu đã đóng.

### 5.2. Chọn mốc bắt đầu đúng cho từng loại bằng chứng

| Mốc | Phù hợp để tính điều gì? | Sai lầm cần tránh |
| :--- | :--- | :--- |
| Phát hành lần xác nhận | Thời gian yêu cầu còn đủ mới để được xét chấp nhận | Khách ở ngoại tuyến lâu vẫn có thể tạo đơn với điều kiện đã hết |
| Máy chủ nhận lần đầu hợp lệ | Đo thời gian xử lý và hạn giải quyết theo cam kết | Mọi lần nhận lại đều đặt lại mốc đầu tiên |
| Chốt kết luận đặt hàng | Khoảng giữ bản phản hồi đầy đủ hoặc kết luận đã hoàn tất | Dọn kết quả đang xử lý trước khi có kết luận |
| Kết thúc đối soát | Xét rút gọn dữ liệu phục vụ hồ sơ bất thường | Lấy lúc phát hiện sự cố thay cho lúc đã giải quyết xong |
| Đóng khả năng gửi lại của các nguồn | Xét khi nào không còn bản tin cũ hợp lệ có thể gây tác động | Chỉ biết khách đã thoát màn hình là coi mọi nguồn đã dừng |
| Hết mục đích lưu một loại dữ liệu | Dọn trường chi tiết theo chính sách dữ liệu được duyệt | Đồng nhất việc dọn trường cá nhân với xóa kết luận giao dịch |

Nếu các mốc có thể bị sửa bởi người dùng hoặc kênh không đáng tin cậy, cần quy tắc về nguồn thời gian có thẩm quyền. Thời điểm trên thiết bị giúp giải thích hành trình, nhưng không tự thay thế mốc mà cửa hàng dùng để quyết định còn được chấp nhận hay không.

### 5.3. Hồ sơ chưa rõ không được biến mất vì đồng hồ chạy hết

Phân nhóm kết quả tối thiểu như sau:

| Trạng thái nghiệp vụ | Khi gần đến hạn rút gọn | Hành vi nhận lại cùng yêu cầu |
| :--- | :--- | :--- |
| Chưa từng đủ điều kiện để chấp nhận, không có tác động | Có thể kết thúc cửa tiếp nhận theo chính sách, giữ bằng chứng cần thiết | Báo đã hết quyền tiếp tục; lần mua mới cần xác nhận mới |
| Đang xử lý | Không xóa bằng chứng sở hữu và các tác động đang làm | Trả đang xử lý hoặc cho tra cứu, không khởi chạy độc lập |
| Đã chấp nhận | Có thể rút gọn phản hồi, giữ kết luận và liên kết đơn | Dẫn về cùng đơn, không tạo thêm giữ hàng hay tiền |
| Đã từ chối chắc chắn, đã kiểm tra tác động | Có thể rút gọn theo hạn riêng của kết luận từ chối | Không tự mở lại cùng lần xác nhận do điều kiện hiện tại tốt hơn |
| Không rõ đã chấp nhận hay chưa | Giữ hồ sơ ngoại lệ, phân công và cảnh báo quá hạn | Đưa về đối soát cùng hồ sơ, không đoán thất bại |
| Đặt hàng đã kết thúc nhưng tiền có kết quả muộn | Giữ liên kết sang nghĩa vụ xử lý tiền | Không tạo lại đơn; giải quyết tiền theo đúng giao dịch nguồn |

Gia hạn do ngoại lệ phải có căn cứ, người phụ trách, mốc xem xét và điều kiện kết thúc. “Giữ tới khi rõ” không được trở thành một cách quên hồ sơ. Cần có báo cáo quá hạn xử lý và luồng giải quyết, nhưng không ép đóng bằng cách ghi thất bại khi chưa đủ bằng chứng.

## 6. Lập chính sách nhiều lớp thay vì một con số duy nhất

### 6.1. Xác định bảo đảm trước, chọn cách lưu sau

Có thể mô tả chính sách theo bốn lớp:

1. **Cửa tiếp nhận:** yêu cầu cũ còn được xét chấp nhận mới đến mốc nào.
2. **Cửa gửi lại và tra kết quả:** trong bao lâu khách được hỏi cùng lần xác nhận và nhận cùng kết luận nghiệp vụ.
3. **Lớp ngăn tái thực hiện sau rút gọn:** dùng liên kết đơn, dấu vết tối thiểu hoặc quy tắc từ chối mã thuộc lượt đã đóng để không coi yêu cầu cũ là mới.
4. **Hồ sơ nghiệp vụ lâu hơn:** bằng chứng đơn, hàng, ưu đãi, thu và hoàn được giữ theo mục đích riêng; quyền xem và trường dữ liệu có thể khác lớp phản hồi.

Không bắt buộc lớp thứ ba luôn là một bản ghi riêng tồn tại mãi mãi. Nếu một định danh có thời hạn do máy chủ kiểm soát và mọi đường thực thi đều từ chối nó sau hạn, có thể dựa vào việc đóng phạm vi đó. Tuy nhiên, cần chứng minh đường cũ không còn được chấp nhận khi bản ghi chi tiết đã bị dọn. Nếu không có khả năng phân biệt hoặc từ chối định danh cũ, xóa toàn bộ bằng chứng đồng nghĩa thu hẹp bảo đảm; phải nêu rõ giới hạn và thay đổi luồng trước khi dọn.

Một câu “cam kết chống trùng 72 giờ” vẫn chưa đủ nếu sau giờ thứ 72 máy chủ coi chuỗi mã đó như mới. Nó chỉ nêu thời gian nhớ, chưa nêu hậu quả khi quên.

### 6.2. Bảng chính sách mẫu để các bên duyệt

| Thành phần chính sách | Giá trị cần chốt | Bằng chứng nghiệm thu |
| :--- | :--- | :--- |
| Đối tượng được nhận diện | Một lần xác nhận mua trong đúng cửa hàng và chủ thể | Cùng chuỗi ở người khác không truy được đơn |
| Mốc hết quyền chấp nhận | Hạn theo bản xác nhận do cửa hàng phát hành | Yêu cầu lần đầu đến sau hạn không tạo đơn theo điều kiện cũ |
| Cam kết trả kết quả | Cùng kết luận nghiệp vụ hay nguyên phản hồi | Sau rút gọn vẫn trả đúng đơn và không giả nội dung lịch sử |
| Thời hạn giữ phản hồi đầy đủ | Khoảng tính từ kết luận cuối đã xác định | Dọn chi tiết không làm mất liên kết lần xác nhận–đơn |
| Thời hạn nhận gửi lại hợp lệ | Bao phủ hành trình và các nguồn đã xác định | Lần gửi lại cuối trong phạm vi vẫn không phát sinh tác động mới |
| Điều kiện không được rút gọn | Đang xử lý, chưa rõ, có tranh chấp hoặc nghĩa vụ cần bằng chứng | Tác vụ dọn bỏ qua hoặc giữ phần bằng chứng còn cần theo chính sách |
| Hành vi sau cửa gửi lại | Từ chối thực thi mã cũ, cho tra cứu qua đường phù hợp | Cùng yêu cầu cũ không trở thành một lần mua mới |
| Lần mua mới | Có xác nhận và định danh mới | Giá, tồn và ưu đãi được kiểm tra lại |
| Tác động xuống các hệ thống liên quan | Mỗi giữ hàng, lượt mã, thu và hoàn có liên kết nguồn | Một đơn nhưng hai giữ hàng vẫn bị phát hiện là lỗi |
| Chủ sở hữu | Người chịu trách nhiệm cam kết và ngoại lệ | Hồ sơ quá hạn có nơi tiếp nhận, không trôi giữa đội |

### 6.3. Không dùng một phép lấy lớn nhất thiếu ngữ nghĩa

Có thể dùng một bảng các khoảng cần bảo vệ để hỗ trợ tính mốc sớm nhất được rút gọn, nhưng không nên cộng tất cả thời gian một cách máy móc. Khoảng 24 giờ gửi lại của ứng dụng có thể tính từ lần xác nhận, còn 48 giờ xử lý đối soát tính từ lúc phát hiện bất thường. Chúng không cùng mốc và cũng không áp dụng cho mọi ca.

Cách làm đúng là lập các kịch bản cụ thể, đặt chúng trên cùng trục thời gian, chỉ ra khi nào các nguồn hết quyền gây tác động, khi nào kết quả đã chắc chắn và khi nào từng loại chi tiết hết mục đích sử dụng. Chọn mốc rút gọn không sớm hơn những điều kiện còn cần thiết của đúng hồ sơ đó.

## 7. Ví dụ hoàn chỉnh: khách quay lại sau khi bản phản hồi đầy đủ đã được rút gọn

### 7.1. Dữ kiện và chính sách giả định

Cửa hàng một người bán có đơn `O-827` với lần xác nhận `K-827`. Khách xác nhận bản giỏ `V7`:

| Dòng | Số lượng | Đơn giá | Thành tiền trước giảm | Giảm được phân bổ | Tiền hàng phải trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1 — Áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 — Bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao là 30.000 đồng; tổng phải trả 750.000 đồng. Giảm cấp đơn 80.000 đồng được phân bổ theo giá trị hàng trước giảm: 60.000 cho L1 và 20.000 cho L2. Hai áo tương đương, mỗi áo thực trả 270.000 đồng. Chính sách ca cho phép trả một áo và hoàn 270.000 đồng; không hoàn phí giao, không tính lại ưu đãi phần khách giữ.

Chính sách thời hạn của **riêng ca này**:

- Bản xác nhận V7 còn đủ điều kiện để lần đầu được chấp nhận trong 20 phút từ lúc phát hành.
- Khách được gửi lại để tra cùng kết quả trong 72 giờ từ mốc xác nhận do cửa hàng ghi nhận. Hết 20 phút không làm mất quyền hỏi kết quả của lần đã chấp nhận.
- Phản hồi đầy đủ được giữ 24 giờ từ lúc kết luận đặt hàng. Sau đó có thể rút gọn thành kết luận, liên kết đơn và căn cứ chống trùng nếu hồ sơ đã rõ.
- Định danh K-827 không được dùng cho lần mua mới. Sau 72 giờ, đường thực thi từ chối yêu cầu mang định danh thuộc lượt đã đóng; khách dùng đường tra cứu đơn có kiểm tra quyền.
- Cửa hàng giữ quan hệ nguồn K-827–O-827 trong hồ sơ đơn theo chính sách hồ sơ riêng. Bài không ấn định thời hạn pháp lý cho hồ sơ đó.
- Hồ sơ chưa rõ hoặc có đối soát chưa xong không được xóa bằng chứng cần để ngăn thực hiện thêm. Cần xử lý ngoại lệ có người phụ trách.
- Mọi nguồn gửi lại trong ca, gồm ứng dụng và công cụ hỗ trợ, chịu cùng cửa đóng 72 giờ. Không có một đường nội bộ âm thầm bỏ qua hạn này.

### 7.2. Diễn tiến và kết quả đúng

| Mốc tương đối | Điều xảy ra | Bằng chứng phải còn | Kết quả nghiệp vụ |
| :--- | :--- | :--- | :--- |
| T0 | Khách xác nhận K-827/V7 | Chủ thể, phạm vi, V7, hạn tiếp nhận | Bắt đầu đúng một lần quyết định |
| T0 + 2 giây | Cửa hàng chấp nhận O-827, giữ đủ ba đơn vị, dành đúng một lượt mã | Kết luận nhận đơn, quan hệ nguồn, ba phần giữ hàng | Một đơn và một bộ tác động tương ứng |
| T0 + 3 giây | Phản hồi tới khách bị mất | Kết luận đã chấp nhận dù chưa biết khách đã đọc | Không đảo đơn thành thất bại vì mất phản hồi |
| T0 + 5 phút | Khách gửi lại cùng K-827/V7 | Phản hồi và kết luận cũ | Trả O-827; không giữ thêm hàng hoặc trừ thêm lượt mã |
| T0 + 25 giờ | Khách đổi thiết bị và hỏi lại sau khi phản hồi đầy đủ đã rút gọn | Kết luận, liên kết O-827 và quyền chủ thể | Dẫn tới O-827 qua màn hình được phép; không cần dựng lại nguyên phản hồi cũ |
| T0 + 50 giờ | Một yêu cầu cùng K-827 nhưng tăng áo lên ba chiếc | Căn cứ V7 hoặc bằng chứng so sánh phù hợp | Báo xung đột; không sửa O-827 hay thay bằng chứng đã chốt |
| T0 + 73 giờ | Tab cũ gửi lại K-827/V7 | Cửa lượt đã đóng và đường tra cứu đơn | Không thực hiện như yêu cầu mới; hướng khách tra O-827 |
| Ngày thứ 5 | Khách chủ động mua thêm giỏ giống cũ | Xác nhận mới K-828, điều kiện hiện tại | Được xét như lần mua mới; không lấy giá V7 hoặc bảo đảm tồn cũ |
| Sau khi nhận hàng | Khách trả một áo của O-827 | Dòng nguồn, phân bổ giá, khoản thu và quyền trả | Hoàn theo 270.000 đã chốt, không theo thời hạn lưu phản hồi đặt hàng |

Trong ca, khoản thu 750.000 đồng chỉ ghi nhận một lần theo giao dịch tiền nguồn. Sau khi hoàn một áo thành công 270.000 đồng, thu ròng là 480.000 đồng. Phần khách giữ gồm một áo 270.000, một bình 180.000 và phí giao không hoàn 30.000, cũng bằng 480.000 đồng.

Kết quả khớp tiền không đủ để chứng minh chống trùng. Cần kiểm thêm giữ hàng chỉ cho hai áo và một bình, lượt mã chỉ dùng một lần, lần thu chỉ được khởi tạo/xác nhận theo quy trình của đúng đơn. Một hệ thống có một O-827 nhưng giữ sáu đơn vị vẫn thất bại.

### 7.3. Trạng thái đơn hiện tại khác kết quả đặt ban đầu

Ở giờ thứ 25, O-827 có thể đã chuyển sang đang chuẩn bị, đã thanh toán hoặc giao một phần. Khi khách hỏi lại K-827, câu trả lời nên phân biệt:

- **Kết luận của lần xác nhận:** đã chấp nhận, tạo O-827 với cam kết V7.
- **Tình trạng hiện tại của O-827:** được đọc từ các bằng chứng hiện hành theo quyền.

Không trả một thông điệp “đang chờ thanh toán” đã cũ mà không giải thích, nếu tiền đã được xác nhận thành công. Cũng không sửa bản kết quả lịch sử thành “đã giao” rồi coi đó là phản hồi nguyên bản. Hai lớp trả lời có mục đích khác nhau.

### 7.4. Bốn lựa chọn thiết kế cần giải thích được

1. **Tách 20 phút chấp nhận khỏi 72 giờ tra kết quả:** bảo vệ giá chưa chốt nhưng không làm khách mất dấu một đơn đã chấp nhận hợp lệ.
2. **Rút gọn sau 24 giờ thay vì xóa toàn bộ:** giảm dữ liệu phản hồi phải giữ, vẫn truy được một kết luận và một đơn duy nhất.
3. **Đóng khả năng thực thi mã cũ sau 72 giờ:** tránh việc hết bộ nhớ chi tiết biến K-827 thành một ý định mới. Muốn mua thêm phải có xác nhận mới.
4. **Giữ lịch sử hàng và tiền độc lập với phản hồi đặt:** trả một phần ở ngày sau vẫn dựa trên tiền thực trả của đơn gốc, không phụ thuộc phản hồi chống trùng còn đầy đủ hay không.

### 7.5. Nhánh ngoại lệ: ngày thứ ba vẫn chưa rõ đã có đơn hay chưa

Giả sử đây là một ca độc lập `K-829`, không phải diễn tiến cộng thêm vào O-827. Có bằng chứng đã yêu cầu giữ hàng, nhưng kết quả chấp nhận đơn không đọc được và chưa biết tiền có được thu hay không.

Khi tiến gần giờ thứ 72, không được xóa hồ sơ rồi để lần gửi lại tạo một đơn mới. Cần:

- Đóng quyền tự động chấp nhận mới theo yêu cầu cũ, nhưng giữ nhận diện và các liên kết cần cho đối soát.
- Đưa khách về cùng hồ sơ đang xác minh, không tuyên bố “chắc chắn thất bại” khi chưa có bằng chứng.
- Truy các tác động riêng: có đơn nào trỏ về K-829, giữ hàng nào còn hiệu lực, lượt mã nào đã dùng, giao dịch tiền nào đã thành công hoặc còn chưa rõ.
- Chốt kết luận từ bằng chứng có thẩm quyền. Nếu đã có đơn, liên kết lại đúng đơn; nếu chắc chắn không có đơn, xử lý các tác động còn sót và thông báo kết quả rõ.
- Chỉ xét rút gọn sau khi điều kiện của hồ sơ ngoại lệ được đáp ứng; ghi người xử lý và mốc kiểm tra tiếp theo.

Đây là bảo vệ một nghĩa vụ chưa rõ, không phải gia hạn vô điều kiện quyền dùng báo giá cũ. Khách có thể muốn mua một lần mới trong lúc chờ; cần giải thích rủi ro, xác định đó là ý định riêng và không che mất hồ sơ cũ.

### 7.6. Bản bàn giao đủ để triển khai và nghiệm thu

Với ca O-827, có thể chốt bộ quyết định sau. Đây là chính sách của tình huống, không phải cấu hình dùng chung cho mọi cửa hàng.

| Điểm cần bàn giao | Quyết định và bằng chứng kiểm chứng |
| :--- | :--- |
| Nhận diện và căn cứ | K-827 thuộc đúng chủ thể/cửa hàng, gắn V7; thay hai áo bằng ba áo là xung đột, không sửa căn cứ cũ |
| Chấp nhận mới | Cửa 20 phút bảo vệ điều kiện chưa chốt; O-827 đã chấp nhận ở T0 + 2 giây không bị hủy vì cửa này hết |
| Rút gọn phản hồi | 24 giờ tính từ kết luận đặt; chỉ rút gọn khi đã rõ, vẫn giữ kết luận, quan hệ K-827–O-827, căn cứ so sánh và quyền truy cập |
| Gửi lại và đóng lượt | Trong cửa 72 giờ trả cùng kết luận; từ đúng T0 + 72 giờ không thực thi lượt cũ, kể cả qua công cụ hỗ trợ |
| Hàng, ưu đãi và tiền | Chỉ một đơn, giữ đúng hai áo và một bình, dùng một lượt mã, ghi một khoản thu 750.000; hỏi lại không tạo tác động mới |
| Hậu mãi và ngoại lệ | Hoàn một áo theo 270.000 đã chốt, thu ròng 480.000; hồ sơ K-829 chưa rõ có người xử lý và giữ bằng chứng cần cho đối soát, không gia hạn giá cũ |

Nghiệm thu bản bàn giao bằng AC-01, AC-03, AC-04, AC-06, AC-09 và AC-13 ở mục 12. Nếu chỉ trả lại cùng mã đơn nhưng giữ thêm ba đơn vị, dùng thêm một lượt mã hoặc khởi thu lại thì vẫn phải đánh trượt, dù giao diện nhìn giống lần đầu.

## 8. Sau khi hết hạn: quyết định hành vi thay vì chỉ quyết định xóa

### 8.1. Bốn tình huống đầu vào không được gom chung

| Tình huống | Phân loại đúng | Hành vi cần đặc tả |
| :--- | :--- | :--- |
| Còn bản kết luận và cùng dữ kiện | Gửi lại lần cũ | Trả cùng kết luận, cập nhật tình trạng hiện tại ở phần riêng |
| Không còn phản hồi đầy đủ nhưng có liên kết đơn | Tra cứu kết quả đã rút gọn | Kiểm quyền rồi dẫn đúng đơn, không tạo lại |
| Định danh thuộc lượt đã đóng, không cho thực thi nữa | Yêu cầu cũ quá cửa tiếp nhận | Báo không thể tiếp tục bằng mã này; cung cấp đường tìm kết quả phù hợp |
| Không có bằng chứng đủ để biết yêu cầu có từng thực hiện | Thiếu thông tin hoặc sự cố lưu bằng chứng | Vào quy trình xác minh; không diễn giải thành thất bại chắc chắn |

Một giao diện báo “phiên đã hết, đặt lại” là nguy hiểm nếu không phân biệt bốn tình huống. Với người mua, “đặt lại” có thể chỉ là cách xem kết quả; với hệ thống, nó có thể là đồng ý thu thêm tiền. Nội dung và nút thao tác phải nói rõ đang tra cứu đơn cũ hay xác nhận một lần mua khác.

### 8.2. Khi người mua muốn mua lại thật

Lần mua mới cần có bằng chứng ý định rõ ràng, không được tự suy từ thời gian đã trôi. Yêu cầu nghiệp vụ có thể quy định:

- Hiện đơn cũ hoặc thông báo còn hồ sơ chưa rõ nếu có quyền và đủ bằng chứng.
- Cho khách chọn mua thêm bằng một bước xác nhận riêng.
- Lập căn cứ mới về giá, tồn, phí giao, quyền ưu đãi và phương thức thanh toán.
- Dùng định danh mới cho lần xác nhận mới.
- Giữ quan hệ “mua lại từ đơn” nếu cần cho trải nghiệm, nhưng không đồng nhất hai nghĩa vụ hàng và tiền.

Giỏ giống hệt không có nghĩa là lần gửi lại; giỏ khác không có nghĩa được phép ghi đè kết quả đã gắn với mã cũ. Cần đồng thời xét danh tính ý định và dữ kiện đã xác nhận.

### 8.3. Khách mua không đăng nhập và đổi thiết bị

Không nên lấy thời hạn cookie làm thời hạn duy nhất của kết quả. Khách có thể mất cookie nhưng đơn vẫn tồn tại. Cần một đường khôi phục được duyệt, với mức xác minh phù hợp trước khi trả thông tin đơn.

Mã lần xác nhận không phải mật khẩu vĩnh viễn. Sau khi rút gọn, không vì muốn tiện tra cứu mà trả địa chỉ, số điện thoại hoặc chi tiết hàng hóa cho bất kỳ ai biết một chuỗi mã. Đặc tả phải nêu thông tin nào được trả trước xác minh, thông tin nào chỉ được trả sau khi đúng chủ thể và phạm vi đã được xác nhận.

## 9. Bảo vệ tác động xuống tồn, ưu đãi và tiền trong suốt thời hạn

### 9.1. Một cửa chống trùng không thay thế mọi lớp bằng chứng

Nếu lớp tiếp nhận yêu cầu giữ K-827 trong 72 giờ nhưng hệ thống giữ hàng chỉ nhớ quan hệ nguồn một giờ, một lần khôi phục có thể tạo giữ chỗ thứ hai. Do đó, nghiệm thu cần theo tác động thật, không chỉ theo số phản hồi giống nhau.

| Tác động | Bằng chứng phải truy được | Kết quả gửi lại mong muốn |
| :--- | :--- | :--- |
| Tạo đơn | Lần xác nhận nguồn và mã đơn đã chấp nhận | Cùng một kết luận và cùng mã đơn |
| Giữ hàng | Dòng, phần số lượng, nguồn giữ và trạng thái quyền giữ | Không có thêm một giữ chỗ cho cùng tác động |
| Dành hoặc dùng ưu đãi | Chủ thể quyền, chương trình, lần xác nhận/đơn và tác động | Không trừ thêm lượt; hết bản phản hồi không nhả mã đã dùng |
| Bắt đầu thanh toán | Đơn, mục đích, lần thử có kiểm soát | Không khởi thêm lần thu chỉ vì mất phản hồi đặt hàng |
| Ghi nhận thu | Tham chiếu giao dịch nguồn và số tiền thực tế | Thông báo trùng không cộng thu lần hai |
| Hoàn do thất bại hoặc trả hàng | Nghĩa vụ hoàn, nguồn thu và phần quyền còn lại | Không tạo khoản hoàn độc lập khi khoản cũ còn đang chờ |

Thời hạn ghi nhớ của một dịch vụ thanh toán không chứng minh đơn và ưu đãi được bảo vệ lâu như vậy. Ngược lại, hồ sơ đơn tồn tại lâu không tự ngăn một lần thu mới được tạo thiếu kiểm soát. Người phân tích cần chỉ ra ai giữ bằng chứng nào và dùng nó trong quyết định nào.

### 9.2. Thu muộn sau khi lần mua đã không được chấp nhận

Một ca hàng cuối có thể đã nhả quyền giữ và từ chối chấp nhận yêu cầu cũ; sau đó xuất hiện bằng chứng thu tiền thành công đến muộn. Không được dùng khoản tiền này để tự hồi sinh đơn và lấy quyền hàng của người đã được giữ hợp lệ sau đó.

Đầu ra đúng phụ thuộc chính sách của ca, nhưng phải thể hiện riêng:

- Kết luận lần xác nhận cũ đã không được chấp nhận hoặc đang cần xác minh.
- Giao dịch tiền thực sự đã xảy ra và quan hệ nguồn.
- Nghĩa vụ xử lý tiền còn mở, chẳng hạn hoàn theo đúng giao dịch sau xác minh.
- Việc nhận lại bản tin không tạo thêm đơn, giữ hàng, khoản thu hoặc nghĩa vụ hoàn trùng.

Hết hạn phản hồi đặt hàng không xóa tiền thật. Cũng không được giả vờ thu chưa xảy ra chỉ vì thông báo đến ngoài cửa gửi lại của ứng dụng.

### 9.3. Thời hạn lưu kết quả không phải hạn cho phép bỏ qua sự kiện

Cần tách **yêu cầu thực thi một lần mua cũ** khỏi **bằng chứng về một tác động đã xảy ra**. Yêu cầu cũ quá hạn có thể bị từ chối thực hiện mới. Bằng chứng thu hoặc giao đến muộn vẫn phải được tiếp nhận vào quy trình xác minh/đối soát thích hợp, dù không được tự ghi đè trạng thái hiện tại.

Nếu cùng một cơ chế đóng hạn chặn cả hai loại, cửa hàng có thể mất khả năng nhận ra tiền đã thu ngoài dự kiến. Đặc tả tích hợp phải cho biết thông tin muộn được đối chiếu ở đâu, ai giải quyết và tác động nào cần bị chặn đến khi có kết luận.

## 10. Dọn dữ liệu, đổi chính sách và khôi phục sau sự cố

### 10.1. Điều kiện dọn phải kiểm tra trên bằng chứng, không chỉ ngày tạo

Một yêu cầu dọn có thể gồm các câu hỏi:

1. Hồ sơ đã có kết luận cuối cùng ở phạm vi cần dọn chưa?
2. Còn nguồn gửi lại nào hợp lệ có thể gây thực hiện mới không?
3. Khi phản hồi đầy đủ không còn, có đường trả kết luận hoặc từ chối mã cũ mà không tạo tác động mới không?
4. Còn giữ hàng, ưu đãi, lần thử tiền hay khoản thu cần đối soát không?
5. Trường dữ liệu nào thực sự hết mục đích sử dụng và trường nào còn cần cho nghĩa vụ đã xác định?
6. Người có quyền có thể tra kết quả bằng đường khác không, và đường đó có ngăn lộ dữ liệu không?

Dọn có thể nghĩa là xóa một số trường, chuyển sang bản rút gọn, giảm quyền truy cập hoặc kết thúc cửa nhận lại. Không nên mặc định mọi trường phải sống và chết cùng lúc.

### 10.2. Rút ngắn thời hạn không được làm mất cam kết đã phát hành

Giả sử cửa hàng muốn đổi cửa gửi lại từ 72 giờ xuống 24 giờ. Những lần xác nhận trước đó có thể đã được phát hành theo cam kết cũ. Cần quyết định và truyền đạt rõ:

- Chính sách mới áp dụng từ lần xác nhận nào, theo phiên bản nào.
- Lần xác nhận cũ tiếp tục theo hạn đã gắn hay có phương án chuyển đổi bảo vệ tương đương.
- Công cụ hỗ trợ, ứng dụng cũ và tác vụ chạy lại đã dùng quy tắc mới chưa.
- Không có khoảng mà bản phản hồi bị dọn theo hạn mới nhưng mã cũ vẫn được thực thi theo hạn cũ.
- Các hồ sơ chưa rõ vẫn được bảo vệ theo tình trạng thực tế, không bị dọn hàng loạt để đạt mục tiêu dung lượng.

Kéo dài thời hạn cũng cần kiểm tra: bằng chứng cũ đã bị xóa không tự quay lại. Không được công bố bảo đảm dài hơn cho dữ liệu quá khứ nếu không đủ bằng chứng để thực hiện bảo đảm đó.

### 10.3. Khôi phục dữ liệu không được khôi phục quyền thực hiện đã kết thúc

Sau sự cố, bản sao khôi phục có thể chứa kết quả cũ hơn thực tế hoặc thiếu các lần chấp nhận xảy ra gần sự cố. Đây không phải lý do an toàn để mở lại mọi mã không thấy trong bản sao.

Yêu cầu nghiệp vụ cần có trạng thái xác minh đối với khoảng dữ liệu chưa chắc chắn, đối chiếu đơn và tác động liên quan, đồng thời kiểm soát cửa thực thi cũ. Một bản ghi từng bị rút gọn có thể xuất hiện lại sau phục hồi; quyền truy cập và chính sách dọn vẫn phải được áp dụng, không mặc nhiên công khai dữ liệu cũ chỉ vì nó quay lại.

Ở mức bàn giao, cần ca thử chứng minh rằng việc khôi phục không tạo đơn thứ hai từ một yêu cầu đã thành công, không cấp thêm lượt mã và không chiếm lại sản phẩm cuối thuộc người khác. Bài không quy định một kiến trúc sao lưu cụ thể; điều phải giữ là các nghĩa vụ và ranh giới quyết định.

## 11. Dữ liệu hiển thị và vận hành cần giải thích được gì?

### 11.1. Màn hình cho người mua

Người mua cần câu trả lời dễ hiểu hơn tên kỹ thuật của bộ nhớ chống trùng:

| Tình trạng có bằng chứng | Cách giải thích thích hợp | Thao tác không nên khuyến khích |
| :--- | :--- | :--- |
| Đã có đơn | “Lần xác nhận này đã tạo đơn O-827” và đường xem được phép | Bấm xác nhận lại để thử tạo một đơn khác |
| Đang xử lý | “Đang xác minh kết quả, chưa cần đặt lại” với đường theo dõi | Tự đổi mã và thực hiện lại toàn bộ |
| Cửa yêu cầu đã đóng, có thể tra cứu | “Không thể tiếp tục bằng lượt cũ; kiểm tra lịch sử đơn” | Gợi ý rằng hết hạn đồng nghĩa chắc chắn chưa mua |
| Nội dung không khớp | Yêu cầu xác nhận lại dữ kiện theo lần mua mới nếu khách muốn | Sửa ngầm đơn cũ bằng dữ liệu vừa gửi |
| Chắc chắn không được chấp nhận | Nêu kết quả rõ và khả năng bắt đầu một lần mới | Hiển thị “thất bại” trong khi tiền còn chưa được giải quyết mà không nói rõ |

Thông điệp cần tách kết quả đặt hàng và nghĩa vụ tiền. Có thể đơn không được chấp nhận nhưng vẫn có hồ sơ hoàn tiền đang xử lý; không nên che điều đó dưới một nhãn “hết phiên”.

### 11.2. Màn hình cho hỗ trợ và đối soát

Nhân viên cần thấy được tối thiểu:

- Lần xác nhận nguồn, phạm vi và chủ thể đã xác minh.
- Phiên bản chính sách và các mốc có hiệu lực, không chỉ “còn hạn/hết hạn”.
- Kết luận cuối và liên kết đơn hoặc hồ sơ ngoại lệ.
- Phản hồi đang ở dạng đầy đủ hay rút gọn; giới hạn dữ liệu có thể truy cập.
- Các tác động tồn, ưu đãi và tiền đã xác định; phần nào còn chưa rõ.
- Hành động được phép: tra cứu, chuyển đối soát, hỗ trợ thanh toán trên đơn có sẵn hoặc lập lần mua mới sau xác nhận.
- Người phụ trách và tuổi hồ sơ bất thường.

Không nên có nút “thử lại” duy nhất không nói rõ tác động. Thử gửi lại phản hồi, tra cứu kết quả thanh toán và tạo một lần thu mới là ba hành động khác nhau, cần quyền và điều kiện khác nhau.

### 11.3. Chỉ tiêu giúp cải tiến chính sách

Có thể theo dõi các nhóm kết quả: gửi lại còn trong hạn, yêu cầu sau cửa đóng, tìm được đơn qua liên kết rút gọn, xung đột cùng mã khác dữ kiện, hồ sơ chưa rõ quá hạn và số tác động trùng thực tế. Khi công bố tỷ lệ, cần nêu mẫu số và khoảng đo.

Nếu thấy nhiều khách quay lại muộn hơn cửa tra cứu, giải pháp có thể là cải thiện đường khôi phục đơn hoặc thời gian giữ kết luận, không nhất thiết giữ nguyên toàn bộ phản hồi lâu hơn. Nếu thấy tác vụ nội bộ phát lại yêu cầu quá cũ, giải pháp có thể là sửa quyền gửi lại và quy trình hỗ trợ, không chỉ tăng dung lượng bộ nhớ.

## 12. Tiêu chí nghiệm thu theo hành trình và ranh giới thời gian

Các tiêu chí dưới đây dùng chính sách giả định O-827 ở mục 7. “Tại hạn” phải được quy định rõ là được nhận hay bị đóng; ví dụ này quy định cửa tra kết quả nhận khi thời điểm máy chủ **nhỏ hơn** mốc T0 + 72 giờ, và đường thực thi cũ đóng từ đúng mốc đó. Hợp đồng thực tế có thể chọn quy ước khác nhưng phải nhất quán.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | K-827/V7 đã tạo O-827, phản hồi bị mất | Gửi lại sau 5 phút | Trả cùng kết luận và O-827; không thêm đơn, giữ hàng, lượt mã hoặc lần thu ngoài quy trình |
| AC-02 | Bản xác nhận hết quyền chấp nhận mới sau 20 phút, O-827 đã chốt hợp lệ | Hỏi kết quả sau 25 phút | Không xét lại giá để phủ nhận đơn cũ; trả kết luận đã chấp nhận |
| AC-03 | Phản hồi đầy đủ đã rút gọn sau 24 giờ | Chủ thể có quyền hỏi lại ở giờ 25 | Tra đúng O-827 từ kết luận và liên kết; không yêu cầu xác nhận mua mới để xem kết quả |
| AC-04 | K-827 đã gắn V7 với hai áo | Gửi cùng K-827 với ba áo | Báo xung đột, giữ nguyên bằng chứng và đơn đã chốt |
| AC-05 | Chính sách đóng cửa ở T0 + 72 giờ | Gửi trước mốc đó một khoảng nhỏ nhưng hợp lệ | Trả kết luận theo hợp đồng; không tạo tác động mới |
| AC-06 | Cửa thực thi lượt cũ đóng từ T0 + 72 giờ | Gửi đúng mốc hoặc sau mốc | Không coi mã cũ như mới; cung cấp đường tra cứu phù hợp |
| AC-07 | Mã cũ không còn phản hồi đầy đủ | Một người khác biết mã và yêu cầu thông tin | Không tiết lộ dữ liệu đơn ngoài quyền; mã không thay xác minh chủ thể |
| AC-08 | Khách chủ động muốn mua thêm giỏ giống cũ | Xác nhận mới với mã K-828 | Kiểm tra điều kiện hiện tại và ghi nhận một ý định mới, không gộp vào O-827 |
| AC-09 | K-829 còn chưa rõ kết luận và các tác động | Tác vụ rút gọn đến hạn | Không xóa bằng chứng cần cho đối soát, có cảnh báo và người phụ trách |
| AC-10 | Đơn đã bị từ chối vì không giữ được hàng cuối | Bằng chứng thu thành công đến muộn | Không hồi sinh quyền hàng; xác minh và xử lý nghĩa vụ tiền đúng nguồn |
| AC-11 | Công cụ hỗ trợ còn giữ yêu cầu K-827 | Nhân viên gửi lại sau cửa đóng | Không có đường bỏ qua hạn để tạo lại đơn; chuyển tra cứu/đối soát theo quyền |
| AC-12 | Kết quả phản hồi không còn nhưng liên kết nguồn còn | Dọn dữ liệu chi tiết hoặc phục hồi sau sự cố | Vẫn không phát sinh tác động lần hai; các phần chưa chắc chắn bị chặn để xác minh |
| AC-13 | O-827 đã thu 750.000 và khách trả một áo hợp lệ | Hoàn thành công 270.000 rồi nhận thông báo lặp | Tổng hoàn vẫn 270.000, thu ròng 480.000; không phụ thuộc bản phản hồi đặt còn hay đã rút gọn |
| AC-14 | Chính sách mới rút cửa gửi lại xuống 24 giờ | Xét một lần xác nhận thuộc phiên bản cũ | Áp dụng đúng cam kết đã xác định hoặc phương án chuyển đổi đã duyệt; không tạo khoảng hở dọn–thực thi |
| AC-15 | Hai lần chấp nhận cùng tới gần mốc đóng | Quyết định được chốt | Có đúng một kết luận hiệu lực cho cùng ý định; thời điểm hiển thị của thiết bị không tạo hai quyền |
| AC-16 | Không đủ bằng chứng để biết mã cũ từng thực hiện hay chưa | Khách hỏi lại | Không trả “chưa có nên tạo mới” như kết luận chắc chắn; đưa vào luồng xác minh và nói rõ giới hạn |

Để kiểm ranh giới thời gian, bộ dữ kiện phải dùng cùng nguồn thời gian và quy ước làm tròn. Thử ở trước hạn, đúng hạn và sau hạn; đồng thời thử lúc kết luận vừa được chốt nhưng phản hồi chưa tới. Chỉ thử yêu cầu đầu tiên thành công rồi gửi lại ngay là chưa đủ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Chọn thời hạn theo dung lượng hiện còn | Khách quay lại sau khoảng nghỉ bình thường có thể tạo đơn trùng | Chốt hành trình và cam kết trước; rút gọn loại dữ liệu thay vì xóa mọi bằng chứng |
| Dùng hạn giữ tồn làm hạn nhận diện yêu cầu | Có thể quên đơn hoặc tiền đã xảy ra trong lúc giữ hàng hết hiệu lực | Tách thời hạn giữ hàng, kết luận đơn và nghĩa vụ tiền |
| Tính hạn từ lần nhận gần nhất cho mọi bản tin | Nguồn lặp lỗi gia hạn dữ liệu mãi và làm mốc không thể giải thích | Dùng mốc tuyệt đối cho cửa nghiệp vụ; gia hạn ngoại lệ có căn cứ riêng |
| Xóa hồ sơ đang xử lý vì đã đủ số ngày | Mất dấu tác động chưa rõ, lần gửi lại được chạy mới | Có điều kiện chặn dọn theo trạng thái, hồ sơ đối soát và người phụ trách |
| Không còn bản ghi thì coi như chưa từng thực hiện | Lỗ hổng đúng tại ranh giới dọn dữ liệu | Giữ liên kết/tối thiểu cần thiết hoặc đóng định danh cũ trên mọi đường thực thi |
| Lấy thời hạn nhà cung cấp tiền làm bảo đảm toàn bộ | Đơn, tồn hoặc mã có thể được thực hiện lại ngoài phạm vi nhà cung cấp bảo vệ | Nghiệm thu riêng từng tác động và liên kết đầu-cuối của cửa hàng |
| Cho công cụ nội bộ bỏ qua cửa đóng | Nhân viên hỗ trợ vô tình tạo bản sao dù ứng dụng đã chặn | Cùng hợp đồng về ý định và thời hạn; quyền nội bộ chỉ mở đúng thao tác được duyệt |
| Trả nguyên phản hồi cũ như trạng thái hiện tại | Khách tưởng chưa trả tiền hoặc chưa giao khi thực tế đã đổi | Tách kết luận lịch sử và tình trạng hiện tại; nêu phản hồi đã dựng từ bản rút gọn khi cần |
| Dùng mã cũ với giỏ sửa và lưu đè kết quả | Mất cam kết giá, khó tính quyền hoàn và tranh chấp | Coi khác dữ kiện là xung đột; lần mua mới có xác nhận mới |
| Tăng thời hạn hôm nay và hứa bảo vệ dữ liệu đã xóa hôm qua | Công bố bảo đảm không thể thực hiện với lịch sử cũ | Chốt phiên bản áp dụng, chỉ hứa điều có bằng chứng và đường xử lý tương ứng |
| Giữ mọi dữ liệu cá nhân không thời hạn để “chống trùng” | Phạm vi dữ liệu vượt nhu cầu, quyền tra cứu cũ kéo dài ngoài mục đích | Phân lớp dữ liệu, rút gọn trường và áp dụng quyền riêng cho hồ sơ còn cần |
| Chỉ đếm số đơn mà bỏ qua giữ hàng và tiền | Có một đơn nhưng mất thêm lượt mã hoặc chiếm đôi tồn | Đối chiếu từng sổ tác động theo nguồn, gồm trường hợp đang chờ và đến muộn |

Các lỗi này có chung một gốc: lấy vòng đời một bản ghi kỹ thuật thay cho vòng đời một ý định mua và các nghĩa vụ phát sinh từ nó. Sửa đúng cần quay lại câu hỏi nghiệp vụ, không chỉ sửa một cấu hình thời gian.

## Bài thực hành

Các bài dưới đây độc lập với nhau và độc lập với O-827, trừ khi đề nêu rõ. Không cộng tiền, thời gian hoặc tác động giữa các bài.

### Bài 1 — Phản hồi đã mất nhưng đơn còn

**Dữ kiện:** Lần xác nhận K-A tạo O-A thành công. Phản hồi đầy đủ được giữ 12 giờ, kết luận và liên kết đơn được giữ cho cửa tra kết quả 48 giờ. Mọi định danh hết cửa tra đều bị từ chối thực thi như yêu cầu mới. Sau 20 giờ, khách có quyền gửi lại đúng nội dung; đơn đã được thanh toán từ giờ thứ hai.

**Yêu cầu:** Nêu kết quả cần trả, thông tin lịch sử và thông tin hiện tại cần tách, cùng ba tác động không được lặp. Có cần khôi phục nguyên phản hồi ban đầu mới được giúp khách không?

<details>
<summary>Tự đối chiếu bài 1</summary>

Khách cần nhận kết luận lần K-A đã tạo O-A, kèm đường xem đơn theo quyền. Không cần giữ nguyên toàn bộ phản hồi mới được làm việc này vì đề đã cho còn kết luận và liên kết. Tuy nhiên, không được tuyên bố phần dựng lại là bản phản hồi nguyên văn.

Kết luận lịch sử là đã chấp nhận O-A theo căn cứ lúc xác nhận; trạng thái hiện tại là đã thanh toán. Ít nhất việc tạo đơn, giữ hàng và dùng lượt ưu đãi không được lặp; nếu có luồng tiền liên quan cũng không được khởi thu mới chỉ vì khách hỏi kết quả. Hết hạn bản phản hồi 12 giờ không đồng nghĩa hết quyền tra kết quả 48 giờ.

</details>

### Bài 2 — Mốc thời gian không cùng ý nghĩa

**Dữ kiện:** Báo giá còn hiệu lực 15 phút từ lúc phát hành. Yêu cầu được chấp nhận ở phút thứ 10. Cửa gửi lại để tra kết quả là 36 giờ từ lúc xác nhận. Bộ phản hồi đầy đủ giữ 8 giờ từ kết luận chấp nhận. Hệ thống nhận lại ở phút thứ 20, giờ thứ 9 và giờ thứ 37. Định danh cũ bị đóng khả năng thực thi từ mốc 36 giờ; vẫn có đường tra cứu đơn sau xác minh.

**Yêu cầu:** Lập ba dòng kết quả, nêu bằng chứng cần còn ở từng mốc. Giải thích vì sao không tính lại giá ở phút 20 và vì sao giờ 37 không được coi mã cũ là mới.

<details>
<summary>Tự đối chiếu bài 2</summary>

| Lúc nhận lại | Kết quả | Bằng chứng cần dùng |
| :--- | :--- | :--- |
| Phút 20 | Trả kết luận đã chấp nhận theo lần xác nhận cũ | Kết luận và căn cứ giá đã chốt; phản hồi còn đầy đủ |
| Giờ 9 | Trả cùng kết luận hoặc dẫn đúng đơn từ bản rút gọn | Nhận diện lần xác nhận, căn cứ so sánh, kết luận, liên kết và quyền chủ thể |
| Giờ 37 | Không thực thi lần cũ; chuyển tra cứu đơn phù hợp | Cửa lượt đã đóng, cách xác minh và liên kết hồ sơ còn được phép sử dụng |

Báo giá 15 phút chỉ giới hạn việc chấp nhận mới; đơn đã được chấp nhận ở phút 10 không bị xét lại giá khi hỏi kết quả. Sau 36 giờ, quên bản phản hồi không tạo một ý định mua mới. Muốn mua thêm phải có một xác nhận mới và kiểm tra điều kiện hiện tại.

</details>

### Bài 3 — Đến hạn dọn khi tiền chưa rõ

**Dữ kiện:** K-B không được chấp nhận vì không giữ được sản phẩm cuối, nhưng có một lần thử tiền P-B chưa rõ kết quả. Ứng dụng hết quyền gửi lại sau 48 giờ. Tác vụ dọn dự kiến xóa toàn bộ hồ sơ K-B ở giờ thứ 48. Giờ thứ 49 nhận bằng chứng một khoản thu 420.000 đồng đã thành công theo P-B. Hàng cuối đã thuộc một lần mua hợp lệ khác. Chính sách ca quy định không thay thế bằng hàng khác và phải hoàn toàn bộ khoản thu ngoài dự kiến sau xác minh.

**Yêu cầu:** Chỉ ra lỗi trong việc dọn, kết quả đơn và hàng phải giữ, nghĩa vụ tiền cần có và hành vi khi cùng bằng chứng thu đến lần hai. Không giả định khoản hoàn đã thành công.

<details>
<summary>Tự đối chiếu bài 3</summary>

Xóa toàn bộ ở giờ 48 làm mất liên kết đang cần để xác minh lần thử tiền và có thể khiến bằng chứng muộn bị bỏ rơi hoặc xử lý thành một đơn mới. Cửa yêu cầu cũ đóng không xóa sự thật tiền đã phát sinh. Hồ sơ cần giữ phần nhận diện, liên kết P-B và trách nhiệm xử lý ngoại lệ cho đến khi đủ điều kiện rút gọn theo chính sách.

Kết luận không chấp nhận đơn và quyền hàng của người mua khác không tự đổi. Sau xác minh, ghi một nghĩa vụ hoàn 420.000 đồng gắn với khoản thu nguồn; theo dõi lần thực hiện và kết quả riêng. Khi khoản hoàn còn chờ, vẫn có nghĩa vụ mở, chưa được nói tiền đã về khách. Bằng chứng thu lặp không cộng thu lần hai và không tạo thêm một nghĩa vụ hoàn 420.000 đồng độc lập. Thu ròng chỉ giảm khi có căn cứ kết quả hoàn theo quy ước đã chốt, không giảm vì mới lập ý định hoàn.

</details>

### Bài 4 — Thiết kế chính sách nhiều lớp cho hành trình dài

**Dữ kiện:** Một cửa hàng giả định có các ràng buộc đã được các bên xác nhận:

- Bản xác nhận chỉ được chấp nhận mới trong 30 phút.
- Ứng dụng và công cụ hỗ trợ có thể gửi lại cùng lần xác nhận trong 96 giờ; mọi đường thực thi đều chặn mã thuộc lượt đã đóng sau cửa này.
- Phản hồi chi tiết có thể chứa dữ liệu cá nhân không cần cho việc tra kết luận sau 24 giờ.
- Hồ sơ đã có kết luận có thể truy lại từ liên kết đơn, chủ thể và căn cứ lần xác nhận.
- Hồ sơ chưa rõ không có thời gian giải quyết cố định, nhưng có người phụ trách và hạn xem xét từng 12 giờ.
- Một đơn mẫu đã thu 650.000 đồng; nếu khách muốn mua lại sau 7 ngày, giá và quyền mã có thể khác. Đơn cũ vẫn có thể được xem theo quyền.

**Yêu cầu:** Bàn giao bảng chính sách gồm cửa chấp nhận, phản hồi đầy đủ, kết luận rút gọn, hồ sơ chưa rõ, hành vi sau 96 giờ và lần mua sau 7 ngày. Viết bốn tiêu chí Given–When–Then, trong đó một tiêu chí phải kiểm tác động ngoài số đơn. Có được đưa tất cả hồ sơ vào một hạn xóa 96 giờ không?

<details>
<summary>Tự đối chiếu bài 4</summary>

Một phương án phù hợp với dữ kiện đã cho:

| Thành phần | Quy tắc bàn giao |
| :--- | :--- |
| Chấp nhận mới | Chỉ trong 30 phút theo mốc có thẩm quyền; hết cửa không hủy kết luận đã chốt |
| Phản hồi chi tiết | Có thể rút gọn sau 24 giờ đối với trường đã hết mục đích, nhưng không làm mất bằng chứng còn cần |
| Kết luận rút gọn | Hỗ trợ cùng kết luận trong 96 giờ, dựa vào nhận diện, chủ thể, căn cứ và liên kết đơn |
| Chưa rõ | Giữ bằng chứng cần để đối soát, người phụ trách và kiểm tra lại mỗi 12 giờ; không gia hạn quyền báo giá cũ |
| Sau 96 giờ | Không thực thi mã cũ như mới; cho tra cứu hồ sơ bằng đường có kiểm quyền |
| Mua sau 7 ngày | Khách xác nhận ý định mới, nhận mã mới, kiểm tra lại giá/tồn/mã; không mặc định thu thêm 650.000 từ yêu cầu cũ |

Bốn tiêu chí mẫu:

1. **Given** một đơn đã được chấp nhận trong 30 phút, **When** khách hỏi kết quả ở giờ thứ hai, **Then** trả kết luận đã chấp nhận, không xét lại quyền báo giá để phủ nhận đơn.
2. **Given** phản hồi đã rút gọn sau 24 giờ, **When** chủ thể đúng gửi lại ở giờ 50, **Then** tìm đúng đơn từ kết luận và liên kết, không tạo lại để có phản hồi.
3. **Given** lần xác nhận đã tạo một giữ hàng hai sản phẩm và dùng một lượt mã, **When** cùng yêu cầu được gửi lại ba lần trong cửa 96 giờ, **Then** vẫn chỉ có đúng bộ giữ hai sản phẩm và một lượt sử dụng đó, không chỉ kiểm có một mã đơn.
4. **Given** hồ sơ chưa rõ còn lần thử tiền chưa đối soát, **When** đến giờ 96 và tác vụ dọn chạy, **Then** cửa thực thi cũ đóng nhưng bằng chứng phục vụ đối soát không bị xóa; hồ sơ có người phụ trách và mốc xem xét tiếp theo.

Không thể đưa mọi hồ sơ vào cùng một hạn xóa 96 giờ. Các lớp có mục đích khác nhau, hồ sơ chưa rõ có điều kiện kết thúc khác hồ sơ đã có kết luận, còn hồ sơ đơn chịu chính sách lưu riêng. Con số 96 giờ chỉ có ý nghĩa khi đi cùng hành vi đóng cửa, truy kết luận và bảo vệ tác động đã phát sinh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ nguyên phản hồi đầy đủ và giữ khả năng trả đúng kết luận là hai cam kết khác nhau?
2. Một bản phản hồi được mở xem mỗi ngày có nên tự kéo dài cửa chấp nhận đơn cũ không? Vì sao?
3. Sau khi hết cửa gửi lại, “không tìm thấy mã” có đủ chứng minh trước đó chưa tạo đơn không?
4. Vì sao thời hạn chống lặp của nhà cung cấp thanh toán không quyết định thời hạn bảo vệ toàn bộ lần mua?
5. Một thông báo thu đến sau hạn thực thi yêu cầu cũ có được loại bỏ chỉ vì đến muộn không?
6. Khi rút cửa gửi lại từ 72 giờ xuống 24 giờ, cần giải quyết điều gì đối với lần xác nhận đã phát hành theo chính sách cũ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Phản hồi đầy đủ là một tập trường đã phát hành; kết luận là ý nghĩa nghiệp vụ và liên kết đến đúng đơn. Có thể rút gọn trường chi tiết nhưng vẫn trả đúng kết luận nếu giữ đủ căn cứ và kiểm quyền; không được gọi màn hình dựng lại là bản phản hồi nguyên văn.
2. Không mặc nhiên. Hoạt động xem có thể duy trì một phiên truy cập riêng nhưng không tạo ý định mua hoặc quyền dùng giá cũ. Cửa chấp nhận cần mốc có thẩm quyền; nếu cho mọi lần xem/gửi lại kéo dài thì nguồn lỗi có thể giữ quyền không giới hạn.
3. Không. Có thể phản hồi đã bị rút gọn, liên kết bị thiếu hoặc dữ liệu phục hồi chưa đầy đủ. Phải tra bằng chứng có thẩm quyền hoặc mở hồ sơ xác minh, không tự tạo lại từ khoảng trống dữ liệu.
4. Nhà cung cấp chỉ bảo vệ đúng thao tác và phạm vi mà họ công bố. Đơn, giữ hàng và lượt ưu đãi có sổ tác động riêng; cửa hàng phải bảo vệ và kiểm chứng quan hệ nguồn ở từng sổ thay vì suy từ hạn của một lần gọi tiền.
5. Không. Hạn thực thi cũ chặn việc tạo tác động mua mới, còn thông báo có thể là bằng chứng tiền thật đã xảy ra. Cần xác minh đúng nguồn, chống cộng lặp và xử lý nghĩa vụ tiền mà không hồi sinh đơn hoặc quyền giữ hàng đã hết.
6. Cần xác định phiên bản áp dụng và tiếp tục bảo vệ cam kết cũ hoặc có phương án chuyển đổi được duyệt. Không được dọn ở giờ 24 trong khi một kênh vẫn được thực thi mã cũ đến giờ 72; hồ sơ chưa rõ phải giữ bằng chứng theo nghĩa vụ còn mở.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mốc phân biệt rõ chấp nhận mới, gửi lại, phản hồi đầy đủ, giữ tồn và đối soát tiền; không dùng một hạn cho tất cả.
- [ ] Mốc bắt đầu, nguồn thời gian, phiên bản chính sách và quy ước đúng tại hạn đều được chỉ rõ.
- [ ] Danh tính lần xác nhận gắn đúng chủ thể/phạm vi và căn cứ giỏ; cùng mã khác dữ kiện trả xung đột, không ghi đè.
- [ ] Hành trình đã xét mất phản hồi, đổi thiết bị, tab cũ, hàng đợi và công cụ hỗ trợ, có người xác nhận cửa gửi lại của từng nguồn.
- [ ] Rút gọn phản hồi vẫn giữ khả năng trả kết luận hoặc chuyển tra cứu an toàn, không giả bản dựng lại là phản hồi nguyên văn.
- [ ] Từ đúng cửa đóng, mọi đường thực thi đều không coi định danh cũ là mới, dù không còn dữ liệu phản hồi chi tiết.
- [ ] Hồ sơ đang xử lý/chưa rõ có điều kiện chặn dọn, người phụ trách, mốc xem xét và tiêu chí kết thúc cụ thể.
- [ ] Gửi lại được kiểm riêng số đơn, lượng giữ hàng, lượt ưu đãi, lần thử tiền và khoản thu, không chỉ so mã đơn.
- [ ] Thu muộn sau khi không giữ được hàng cuối được xác minh và xử lý nghĩa vụ tiền, không lấy hàng đã thuộc lần mua khác.
- [ ] Hoàn một phần vẫn truy tiền thực trả, phân bổ gốc và giao dịch nguồn; thông báo lặp không tăng thu hoặc hoàn.
- [ ] Đổi chính sách và phục hồi dữ liệu không mở lại mã đã đóng hoặc tạo khoảng hở giữa dọn dữ liệu và quyền thực thi.
- [ ] Tra cứu sau hạn kiểm quyền và giới hạn trường hiển thị; mua lại thật có xác nhận mới và kiểm điều kiện hiện tại.

## Kết luận

Thời hạn tốt không phải thời hạn dài nhất. Đó là chính sách cho phép người mua tìm lại đúng kết quả trong hành trình đã cam kết, ngăn yêu cầu cũ tạo nghĩa vụ mới sau khi dữ liệu được rút gọn và giữ đủ bằng chứng để giải quyết những phần hàng, ưu đãi và tiền vẫn còn sống.

## Tài liệu tham khảo

1. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra mục yêu cầu đến muộn, vòng đời định danh và cùng mã nhưng khác ý định để đối chiếu chính sách bảo vệ lần xác nhận; không lấy ví dụ hạ tầng làm thời hạn mặc định cho cửa hàng.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách API/phiên bản xử lý kết quả đã lưu, khác tham số và tái dùng mã sau khi bị dọn; dùng để xác minh ranh giới nhà cung cấp, không thay cam kết chống tạo đơn trùng đầu-cuối.
3. [PayPal Developer — Idempotency](https://developer.paypal.com/api/rest/reference/idempotency/): Tra phạm vi hỗ trợ, thời gian lưu cần đọc theo từng API và việc trả trạng thái hiện tại; đối chiếu sự khác nhau giữa kết quả lịch sử, phản hồi nguyên văn và tình trạng giao dịch lúc tra cứu.
