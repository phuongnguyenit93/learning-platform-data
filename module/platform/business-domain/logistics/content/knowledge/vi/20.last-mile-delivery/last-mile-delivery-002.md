# Liên hệ người nhận theo hướng dẫn và điều kiện dịch vụ

> **Trọng tâm bài học:** Chuyển hướng dẫn liên hệ người nhận thành quy tắc về kênh, thời điểm, thẩm quyền và bằng chứng cho đúng kiện, đúng lần giao. **Nguyên tắc cốt lõi:** Liên hệ thành công chỉ hỗ trợ quyết định giao; không thay thế quét bàn giao, POD hay chứng từ COD, và không cho phép tiết lộ thông tin hoặc thay đổi dịch vụ vượt phạm vi đã được xác nhận.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và lượt liên hệ khi xác định phạm vi cập nhật.
- Lập quy tắc liên hệ theo điều kiện dịch vụ, kênh được phép, mức xác minh và quyền phê duyệt hướng dẫn mới.
- Thiết kế nhật ký và điều kiện chuyển trạng thái mà không dùng kết quả liên hệ thay cho bằng chứng giao hàng.
- Kiểm chứng luồng giao một phần khi sự kiện trùng, sai thứ tự hoặc phát sinh trong lúc mất kết nối.
- Tính riêng tiền phải thu cho phần đã giao và lệch tiền bàn giao, rồi viết tiêu chí nghiệm thu truy vết được hàng và tiền.

## 1. Liên hệ là một bước kiểm soát giao hàng, không phải bằng chứng đã giao

Ở chặng cuối, một cuộc gọi, tin nhắn hoặc thông báo trên ứng dụng có thể giúp xác nhận người nhận sẵn sàng, hướng dẫn vị trí tiếp cận, thống nhất cách nhận hàng và làm rõ khoản tiền cần thu. Tuy nhiên, liên hệ thành công không đồng nghĩa giao hàng thành công; liên hệ không thành công cũng không tự động chứng minh đã đến địa chỉ giao.

Phân tích nghiệp vụ cần trả lời bốn câu hỏi:

- Đơn vị vận chuyển phải liên hệ trong trường hợp nào, bằng kênh nào, vào thời điểm nào?
- Ai được đưa hướng dẫn, hướng dẫn có hiệu lực với kiện nào và có vượt điều kiện dịch vụ không?
- Kết quả liên hệ được dùng để quyết định bước tiếp theo ra sao?
- Nhật ký nào đủ để kiểm tra quyết định đó khi có khiếu nại, giao một phần, mất kết nối hoặc lệch COD?

Trong luồng logistics từ tiếp nhận đơn, xử lý kho, chia kiện, trung chuyển đến giao nhận, liên hệ người nhận là điểm nối giữa **kế hoạch giao**, **thông tin đã nhận bàn giao** và **điều kiện thực tế ở địa chỉ đích**. Người giao cần thấy đúng hướng dẫn, đúng phiên bản và đúng phạm vi; người điều phối cần biết việc gì đã xảy ra mà không phải suy đoán từ một dòng ghi chú tự do.

Bài học dùng hàng hóa thông thường và dữ liệu minh họa. Các số lần gọi, khung giờ, thời gian chờ và quyền thay đổi địa chỉ phải được cấu hình theo hợp đồng, loại dịch vụ và quy trình đã được phê duyệt. Không coi các giá trị ví dụ trong bài là chính sách chung của ngành.

### 1.1. Các đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa trong bước liên hệ | Ví dụ minh họa |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc thực hiện giao hàng từ bên gửi; có thể gồm nhiều sản phẩm và nhiều kiện | ĐH-730 có hai mặt hàng |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét và bàn giao | K-730-A và K-730-B |
| Vận đơn | Hồ sơ vận chuyển xác định phạm vi dịch vụ, địa chỉ, người nhận và liên kết kiện | VĐ-730 gồm hai kiện trong mô hình của ví dụ |
| Lần giao | Một lần thực hiện giao đã được tạo theo quy trình; có mã riêng, nhân viên, thời điểm và kết quả | LG-730-01 |
| Lượt liên hệ | Một tương tác có chủ đích qua điện thoại, tin nhắn hoặc kênh được phép | LH-730-01 là cuộc gọi trước khi đến |

Một vận đơn có thể có nhiều lần giao, một lần giao có thể có nhiều lượt liên hệ. Một lượt liên hệ có thể đề cập cả hai kiện, nhưng không được suy ra cả hai đã giao chỉ vì cùng nằm trên một vận đơn. Cách một hay nhiều vận đơn liên kết với đơn hàng phụ thuộc mô hình của đơn vị vận chuyển; BA phải ghi nhận mô hình đang áp dụng thay vì mặc định quan hệ một-một.

Một thông báo giao tự động có thể được gửi khi tuyến vừa bắt đầu mà chưa có lần giao cụ thể. Khi đó nhật ký nên liên kết vận đơn và tuyến, để trống mã lần giao nếu thực sự chưa có. Không tạo một “lần giao thất bại” chỉ nhằm gắn thông báo vào hệ thống.

## 2. Chuyển điều kiện dịch vụ thành quy tắc liên hệ có thể thực hiện

### 2.1. Phân biệt nghĩa vụ, khuyến nghị và lựa chọn

Câu “gọi trước khi giao” chưa đủ để thiết kế quy trình. Cần làm rõ đây là:

- **Nghĩa vụ bắt buộc:** thiếu liên hệ hợp lệ thì chưa được thực hiện một bước nhất định, chẳng hạn giao tại điểm có kiểm soát ra vào.
- **Khuyến nghị vận hành:** nên báo trước để giảm thời gian chờ, nhưng không ngăn việc giao trực tiếp nếu điều kiện khác đều đạt.
- **Lựa chọn của người nhận:** người nhận đã chọn kênh hoặc khung giờ trong phạm vi dịch vụ hỗ trợ.

Phải phân biệt yêu cầu **thử liên hệ** với yêu cầu **phải xác nhận hai chiều**. Cuộc gọi không được trả lời có thể chứng minh đã thử gọi, nhưng không đáp ứng yêu cầu “chỉ giao sau khi người nhận xác nhận”. Ngược lại, một dịch vụ không yêu cầu xác nhận hai chiều không nên bị biến thành bắt buộc gọi thành công chỉ vì nhân viên quen làm như vậy.

| Thuộc tính chính sách cần xác định | Câu hỏi nghiệp vụ cần chốt |
|---|---|
| Thời điểm liên hệ | Trước khi rời điểm phát, trước khi đến, tại địa chỉ hay khi có ngoại lệ? |
| Kênh và thứ tự dự phòng | Gọi, SMS, ứng dụng; kênh nào dùng khi kênh đầu thất bại? |
| Khung giờ | Dựa trên giờ địa phương nào? Trường hợp lịch hẹn khác múi giờ được hiển thị ra sao? |
| Tiêu chí một lượt hợp lệ | Hệ thống đã thực sự khởi tạo tương tác hay mới bấm nút? Lỗi kỹ thuật có được tính không? |
| Khoảng chờ và số lượt | Có khoảng nghỉ giữa các lượt không? Có giới hạn chống gọi dồn dập không? |
| Điều kiện được tiếp tục giao | Chỉ cần đã thử liên hệ, cần xác nhận hay được tiếp cận trực tiếp theo điều kiện khác? |
| Định nghĩa lần giao không thành công | Có cần bằng chứng đã đến điểm giao? Có được ghi nhận từ xa khi người nhận chủ động xin đổi lịch không? |
| Quyền nhận thay và để hàng | Dịch vụ nào cho phép, cần xác minh và bằng chứng gì? |
| Quyền thay đổi | Ai được đổi lịch, điểm giao, số điện thoại, người nhận, COD? Ai phê duyệt? |
| Xử lý ngoại lệ | Sau khi hết lượt liên hệ, chuyển ai, chờ đến khi nào và bước nào không được tự động làm? |

Không dùng thời lượng cuộc gọi đơn lẻ để kết luận “đã nói chuyện đúng người”. Kết nối vào hộp thư thoại hoặc nhầm người vẫn có thể tạo thời lượng. Cũng không đặt một ngưỡng giây tùy ý rồi coi đó là chuẩn bằng chứng cho mọi kênh.

### 2.2. Hướng dẫn giao hàng cần có nguồn và phạm vi

Hướng dẫn có thể đến từ bên gửi, người nhận, điều phối viên hoặc quy định của điểm giao. Mỗi hướng dẫn nên lưu ít nhất:

- Người hoặc hệ thống cung cấp; thời điểm tiếp nhận; kênh tiếp nhận.
- Phạm vi áp dụng: vận đơn, một kiện cụ thể, lần giao hiện tại hay các lần sau.
- Nội dung được chuẩn hóa, phần ghi chú bổ sung và thời hạn hiệu lực.
- Trạng thái xác minh, thẩm quyền cần có và kết quả phê duyệt nếu cần.
- Phiên bản mà người giao đã nhận, kể cả khi người giao đang ngoại tuyến.

Ví dụ, “gọi khi đến cổng B” là hướng dẫn tiếp cận. “Chuyển sang địa chỉ khác” là yêu cầu thay đổi điểm giao, có thể ảnh hưởng vùng phục vụ, tuyến và phí. Hai yêu cầu này không nên dùng chung một nút “cập nhật ghi chú” để tránh bỏ qua kiểm soát thay đổi.

### 2.3. Xử lý xung đột thay vì chỉ chọn hướng dẫn mới nhất

Thời điểm mới hơn không đồng nghĩa thẩm quyền cao hơn. Nếu điều kiện dịch vụ yêu cầu giao trực tiếp cho người đã xác minh, lời nhắn “cứ để ngoài cổng” chưa đủ để bỏ qua điều kiện ấy. Nếu người tự xưng là người nhận đề nghị đổi số tài khoản thu hộ, người giao không được coi đó là cập nhật COD thông thường.

Quy trình nên đánh giá theo thứ tự:

1. Yêu cầu có nằm trong phạm vi được hỗ trợ và các ràng buộc an toàn, bảo mật, dịch vụ không?
2. Người yêu cầu có thẩm quyền với thay đổi đó không, và đã được xác minh bằng cách được chấp thuận chưa?
3. Yêu cầu có ảnh hưởng người trả phí, địa chỉ, người chịu trách nhiệm hoặc tiền thu hộ không?
4. Hướng dẫn có còn hiệu lực và áp dụng cho đúng kiện, đúng lần giao không?
5. Nếu mâu thuẫn chưa giải quyết được, ai chịu trách nhiệm quyết định và người giao phải giữ hàng ở trạng thái nào?

Kết quả có thể là chấp nhận, chờ phê duyệt, từ chối kèm lý do hoặc chuyển hỗ trợ. Không ép nhân viên chọn giữa “đã giao” và “thất bại” khi tình huống thực tế là “đang chờ xác minh hướng dẫn”.

## 3. Luồng liên hệ từ nhận tuyến đến kết thúc lần giao

```mermaid
flowchart TD
    A["Nhận tuyến, quét kiện và tải hướng dẫn hiệu lực"] --> B["Kiểm tra kênh, khung giờ và yêu cầu liên hệ"]
    B --> C["Thực hiện liên hệ được phép và lưu kết quả"]
    C --> D{"Đủ điều kiện liên hệ theo dịch vụ?"}
    D -->|Chưa đủ| E["Thử kênh dự phòng hoặc chờ xử lý theo chính sách"]
    E --> F["Giữ hàng, ghi lý do và chuyển điều phối khi cần"]
    D -->|Đủ| G{"Có hướng dẫn mới cần duyệt?"}
    G -->|Có| H["Xác minh nguồn, phạm vi và quyền phê duyệt"]
    H --> I{"Đã được chấp thuận?"}
    I -->|Chưa hoặc bị từ chối| F
    I -->|Đã duyệt| J["Bàn giao từng kiện đủ điều kiện, lập POD và ghi thu COD"]
    G -->|Không| J
    J --> K["Kết thúc đúng phạm vi lần giao, bàn giao kiện còn lại và đối soát tiền"]
```

Sơ đồ thể hiện cổng quyết định nghiệp vụ, không mặc định mọi dịch vụ đều phải gọi thành công. Nhánh chưa đủ điều kiện phải có người xử lý và lý do rõ ràng; không được lặp liên hệ vô hạn hoặc đổi thành lý do giao thất bại khi chưa đủ bằng chứng.

### Bước 1: Nhận đúng thông tin đã bàn giao

Trước khi liên hệ, người giao kiểm tra các kiện đã nhận vào tuyến, thông tin người nhận, khoản COD cần thu, lịch hẹn và hướng dẫn hiệu lực. Nhật ký quét mã chứng minh kiện được nhận bàn giao cho tuyến hoặc nhân viên; không chứng minh thông tin liên hệ đúng hoặc người nhận đã sẵn sàng.

Nếu thiếu một kiện so với vận đơn, cần xử lý thiếu kiện theo quy trình. Không nói “đơn hàng của anh/chị đã đủ” chỉ vì màn hình có tiêu đề vận đơn. Một thông báo gửi cho nhiều kiện phải phản ánh đúng số kiện dự kiến giao trong lần này.

### Bước 2: Chọn kênh và thời điểm theo dịch vụ

Hệ thống ưu tiên kênh đã được phép, hạn chế hiển thị số thật nếu có giải pháp che số và kiểm tra khung giờ liên hệ. Khi có lịch hẹn, nội dung báo dự kiến đến phải phân biệt rõ với cam kết giao vào giờ cố định.

Nếu giao chậm hơn dự kiến hoặc tuyến thay đổi, thông báo lại theo ngưỡng đã được định nghĩa. Không gửi các mốc dự kiến mâu thuẫn từ nhiều hệ thống mà không đánh dấu bản cập nhật thay thế.

### Bước 3: Xác nhận đủ thông tin, không thu thập dư thừa

Sau khi kết nối, nhân viên chỉ trao đổi thông tin cần để giao hàng: người đang trao đổi có liên quan đến vận đơn không, vị trí tiếp cận, sự sẵn sàng nhận và khoản COD đã được hệ thống xác nhận. Không đọc đầy đủ nội dung hàng, địa chỉ chi tiết hoặc thông tin thanh toán cho một người chưa xác định có liên quan.

Nếu dịch vụ có mã xác nhận giao hàng, luồng xác thực phải nêu rõ thời điểm sử dụng. Không xin mật khẩu, mã xác thực ngân hàng hoặc mã đăng nhập của người nhận. Việc người nhận đọc một mã trong cuộc gọi cũng không tự thay thế bằng chứng bàn giao vật lý.

**Mẫu lời thoại minh họa, không phải yêu cầu phải gọi trong mọi dịch vụ:**

> Tôi là nhân viên giao hàng của đơn vị vận chuyển, đang phụ trách kiện có mã đuôi 730. Anh/chị có đang chờ kiện này không? Tôi dự kiến đến trong khung thời gian đang hiển thị trên thông báo. Xin xác nhận lối vào hoặc điểm gặp trong phạm vi địa chỉ giao đã đăng ký.

Nếu nhầm người, nhân viên dừng trao đổi thông tin đơn và đánh dấu “sai liên hệ”; không tiếp tục đọc địa chỉ để nhờ người lạ xác nhận.

### Bước 4: Chuẩn hóa kết quả liên hệ

Kết quả cần mô tả điều thực sự quan sát được:

- Không kết nối do lỗi kỹ thuật hoặc không có mạng.
- Có tín hiệu nhưng không được trả lời.
- Số không hợp lệ, sai người hoặc bị từ chối kết nối.
- Kết nối đúng người và đã xác nhận tiếp nhận thông tin.
- Đề nghị nhận thay, đổi lịch, đổi điểm giao hoặc yêu cầu khác.
- Từ chối nhận; cần ghi rõ phạm vi và lý do do người nhận cung cấp.

Không sử dụng “khách bận” cho cả trường hợp không nghe máy và trường hợp đã trao đổi, xin hẹn lại. Một người không trả lời cuộc gọi chưa chắc đã từ chối nhận hàng.

### Bước 5: Quyết định bước tiếp theo

Quyết định dựa trên kết quả liên hệ, điều kiện dịch vụ và bằng chứng của lần giao. Nếu cần điều phối phê duyệt, hệ thống gửi một yêu cầu có chủ sở hữu và thời hạn xử lý. Nếu được tiếp tục, người giao thực hiện bàn giao và thu tiền theo quy trình tương ứng.

### Bước 6: Kết thúc bằng đúng loại bằng chứng

- Nhật ký liên hệ chứng minh thao tác liên hệ và kết quả đã ghi nhận.
- Nhật ký quét mã chứng minh sự kiện nhận diện, xử lý hoặc bàn giao kiện theo loại quét.
- Bằng chứng giao hàng (POD) chứng minh việc bàn giao theo điều kiện dịch vụ.
- Bảng kê COD và chứng từ thu tiền dùng để đối chiếu tiền phải thu, đã thu và đã bàn giao.

Không cho phép một cuộc gọi thành công tự tạo POD, một lượt quét “đến điểm” tự tạo khoản thu tiền hoặc một khoản thu tự đóng tất cả kiện trong vận đơn.

## 4. Ma trận quyết định cho các tình huống thường gặp

| Kết quả hoặc yêu cầu | Cách xử lý cần thiết kế | Không được suy diễn |
|---|---|---|
| Không nghe máy trước khi đến | Thử kênh dự phòng hoặc tiếp tục đến theo đúng chính sách; lưu số lượt và thời điểm | Chưa đủ để gắn “không có người tại địa chỉ” |
| Không liên hệ được tại điểm giao | Ghi nhận việc đã đến bằng bằng chứng được quy định; thực hiện lượt liên hệ và thời gian chờ theo dịch vụ; chuyển bước tiếp theo khi đủ điều kiện | Vị trí thiết bị một mình không chứng minh không có người nhận |
| Số sai hoặc nhầm người | Ngừng tiết lộ thông tin; chuyển hỗ trợ xác minh từ nguồn có thẩm quyền | Không tự thay số bằng số được người lạ cung cấp |
| Người nhận xin giao sau | Lưu đề nghị, khung giờ, khả năng đáp ứng; chỉ xác nhận lịch mới khi được chấp thuận | Chưa chắc phải tạo một lần giao vật lý thất bại |
| Nhờ bảo vệ hoặc người nhà nhận | Kiểm tra quyền nhận thay, cách xác minh, COD và POD cần có | Không coi mọi người ở cùng địa chỉ là người nhận hợp lệ |
| Đề nghị để hàng không có người nhận | Kiểm tra dịch vụ có hỗ trợ và đã có ủy quyền hợp lệ chưa | Lời nhắn không tự động xóa trách nhiệm bảo quản |
| Đề nghị đổi địa chỉ | Tạo yêu cầu thay đổi; đánh giá vùng phục vụ, phí, tuyến và thẩm quyền phê duyệt | Không âm thầm sửa địa chỉ gốc rồi coi lần giao cũ vẫn như kế hoạch |
| Từ chối nhận một kiện | Xác định đúng kiện, dịch vụ có cho giao một phần không và COD có phân bổ được không | Không đánh dấu từ chối toàn bộ vận đơn khi chỉ một kiện bị từ chối |
| Yêu cầu mở kiểm tra | Thực hiện theo điều kiện kiểm hàng đã được xác nhận, hoặc chuyển hỗ trợ khi có tranh chấp | Người giao không tự cho phép mở hàng trái điều kiện dịch vụ |
| Người nhận tranh chấp COD | Giữ nguyên số phải thu đã có thẩm quyền xác nhận; đối chiếu với hỗ trợ; ghi nhận chênh lệch | Không tự giảm COD theo tin nhắn hay ảnh chuyển tiền chưa được xác nhận |

BA phải làm rõ mỗi nhánh ai được quyết định: người giao, điều phối, bộ phận hỗ trợ hay bên gửi. Người giao cần một thao tác phù hợp để báo ngoại lệ mà không phải khai sai kết quả nhằm tiếp tục tuyến.

### 4.1. Từ lời đề nghị sang cam kết vận hành

“Khách xin giao lúc 18 giờ” là một đề nghị, chưa chắc là lịch hẹn đã được chấp nhận. Mô hình nên tách:

1. **Đề nghị của người nhận:** nội dung gốc, người đề nghị, thời điểm và kênh.
2. **Quyết định nghiệp vụ:** được chấp nhận, bị từ chối hoặc còn chờ; lý do và người quyết định.
3. **Cam kết đã thông báo:** khung thời gian thực tế được xác nhận cho người nhận.
4. **Kế hoạch thực hiện:** tuyến hoặc lần giao sẽ đáp ứng cam kết đó.

Nếu không đáp ứng được chính xác giờ yêu cầu, phải thông báo phương án được hỗ trợ, không ghi “đã hẹn” chỉ để đóng công việc.

## 5. Dữ liệu và mô hình trạng thái phục vụ kiểm tra

### 5.1. Nhật ký liên hệ tối thiểu

| Nhóm dữ liệu | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Mã sự kiện, mã lượt liên hệ, mã vận đơn, danh sách kiện liên quan, mã lần giao nếu có | Không gộp nhầm hai lượt gọi hoặc hai lần giao |
| Ngữ cảnh | Nhân viên, tuyến, loại dịch vụ, phiên bản chính sách, phiên bản hướng dẫn | Giải thích vì sao thao tác được cho phép tại thời điểm đó |
| Thời gian | Thời điểm phát sinh, thời điểm máy chủ nhận, múi giờ hoặc độ lệch giờ | Phân biệt trình tự nghiệp vụ và trình tự đồng bộ |
| Kênh và người liên quan | Điện thoại/SMS/ứng dụng, số đã che, vai trò người trả lời, mức xác minh | Đủ kiểm tra mà không phát tán dữ liệu cá nhân |
| Kết quả kỹ thuật | Yêu cầu đã được gửi hay lỗi, trạng thái nhà cung cấp, mã tham chiếu nếu có | Không đếm lỗi mạng như cuộc gọi đã thực hiện |
| Kết quả nghiệp vụ | Đúng người, không trả lời, sai số, xin đổi lịch, từ chối một phần | Quyết định bước tiếp theo |
| Hướng dẫn mới | Nội dung, phạm vi, hiệu lực, trạng thái phê duyệt | Tránh áp dụng ghi chú tùy tiện |
| Liên kết bằng chứng | Sự kiện quét, POD, yêu cầu hỗ trợ hoặc chứng từ có liên quan | Truy vết quyết định mà không trộn các loại chứng cứ |

Ghi âm cuộc gọi không phải mặc định của mọi dịch vụ. Nếu tổ chức sử dụng, phải có chính sách được phê duyệt về thông báo, quyền truy cập, thời gian lưu và phạm vi sử dụng. Không yêu cầu thu thập hoặc lưu vô hạn chỉ để “có bằng chứng”. Các màn hình và báo cáo chỉ nên cho người có nhiệm vụ xem dữ liệu cần thiết.

Một SMS có trạng thái “đã gửi” không chứng minh đã đến máy; “đã đến máy” không chứng minh người nhận đã đọc; “đã đọc” cũng không mặc nhiên chứng minh người đọc có thẩm quyền đổi hướng dẫn giao. Cần đặt tên trạng thái đúng mức bằng chứng mà hệ thống thực sự có.

### 5.2. Tách ba trục thay vì tạo một trạng thái tổng hợp mơ hồ

**Trục liên hệ** ghi nhận kết quả từng lượt và tổng hợp khả năng liên hệ cho phạm vi phù hợp.

**Trục lần giao** ghi nhận đang thực hiện, đang chờ xác minh, đã kết thúc thành công, kết thúc một phần hoặc không thành công theo mô hình được phê duyệt.

**Trục kiện và COD** ghi nhận từng kiện đã bàn giao hay còn giữ, cùng nghĩa vụ tiền phải thu và kết quả đối soát.

Ví dụ, một lần giao có thể đồng thời là:

```text
Liên hệ: đã xác nhận với đúng người
Kiện A: đã bàn giao, có POD hợp lệ
Kiện B: chưa bàn giao, người nhận xin hẹn lại
Lần giao hiện tại: kết thúc một phần
COD: đã thu cho A, chưa tất toán toàn bộ vận đơn
```

Đây không phải dữ liệu mâu thuẫn. Mâu thuẫn xuất hiện khi hệ thống dùng một ô “liên hệ thành công” để tự chuyển cả vận đơn thành “đã giao, đã thu đủ”.

### 5.3. Điều kiện chuyển trạng thái cần chỉ rõ

Ví dụ quy tắc minh họa:

- Chỉ ghi một lượt **đã thử gọi hợp lệ** khi có bằng chứng khởi tạo theo chính sách; thao tác bấm nút nhưng bị lỗi trước khi gọi không được tính như một cuộc gọi không trả lời.
- Chỉ ghi **đã xác nhận hướng dẫn** khi biết người cung cấp, phạm vi, kết quả xác minh và quyền chấp thuận tương ứng.
- Chỉ kết thúc lần giao với lý do **không có người nhận tại địa chỉ** khi có các điều kiện hiện diện, liên hệ và chờ theo dịch vụ; không chỉ dựa vào số cuộc gọi.
- Chỉ ghi kiện **đã giao** khi đáp ứng yêu cầu bàn giao và POD; liên hệ chỉ là một tiền điều kiện nếu chính sách có quy định.
- Chỉ ghi **đã thu đủ** theo số phải thu được phép áp dụng cho phạm vi đã giao, không dựa vào lời xác nhận “đã chuyển rồi”.

Đơn vị vận chuyển có thể dùng tên trạng thái khác. Nội dung cần thống nhất là sự kiện nào đủ điều kiện, bằng chứng nào bắt buộc và ai có quyền xử lý ngoại lệ.

## 6. Sản phẩm mẫu: liên hệ, giao một phần và COD

### 6.1. Dữ kiện và chính sách riêng của ví dụ

Vận đơn VĐ-730 thuộc đơn hàng ĐH-730, có hai kiện hàng thông thường. Hai kiện được quét bàn giao cho nhân viên N07 trên cùng một tuyến:

| Kiện | COD đã được xác nhận cho kiện |
|---|---:|
| K-730-A | 320.000 đồng |
| K-730-B | 180.000 đồng |
| Tổng | 500.000 đồng |

**Chỉ trong tình huống này**, dịch vụ cho phép giao một phần, COD được phân bổ sẵn theo kiện và không có phí bổ sung tại lần giao. Nếu chưa có phân bổ được phê duyệt, người giao không được tự chia COD theo số kiện hoặc giá trị ước tính.

Lần giao LG-730-01 có các diễn biến:

1. Nhân viên gọi trước khi đến nhưng không có người trả lời, tạo lượt LH-730-01.
2. Nhân viên đến địa chỉ, ghi nhận sự kiện đến điểm theo quy trình rồi thực hiện lượt LH-730-02. Người nhận trả lời, được xác minh theo dịch vụ và đề nghị nhận A hôm nay, B vào ngày sau.
3. Chính sách cho phép xử lý một phần trong phạm vi này; điều phối xác nhận khung giao lại B. Hướng dẫn mới chỉ áp dụng B, không thay đổi trạng thái A.
4. Nhân viên bàn giao A, thu đúng 320.000 đồng và ghi POD cho A. B không được bàn giao, vẫn do nhân viên giữ.
5. Cuối tuyến, nhân viên bàn giao B về điểm phát bằng quét nhận và bàn giao số tiền đã thu theo bảng kê COD.

### 6.2. Kết quả đúng cần có

- LH-730-01 vẫn là “không trả lời”; không bị sửa thành thành công khi có cuộc gọi sau.
- LH-730-02 là lượt đã kết nối đúng người, có đề nghị giao một phần và liên kết quyết định chấp thuận.
- A có trạng thái đã giao với POD của A; B chưa giao và có lịch được chấp thuận. LG-730-01 kết thúc một phần, không chuyển toàn vận đơn thành đã giao.
- COD phải thu của phần đã giao là 320.000 đồng; đã thu 320.000 đồng; chênh lệch thu của phần này là 0 đồng.
- COD 180.000 đồng của B chưa đến bước thu trong lần giao hiện tại. Không gọi khoản này là thiếu tiền đã thu, cũng không xóa khỏi nghĩa vụ tương lai của B.
- Trách nhiệm bảo quản B chuyển từ N07 về điểm phát khi có sự kiện bàn giao hợp lệ, không phải khi người nhận xin hẹn lại.
- Việc người giao đã thu 320.000 đồng không đồng nghĩa đã bàn giao 320.000 đồng về quỹ. Cần kết quả đối soát riêng.

Nếu bảng kê ghi đã thu 320.000 đồng nhưng nhân viên chỉ bàn giao 300.000 đồng, chênh lệch bàn giao là:

```text
Chênh lệch bàn giao COD = Tiền đã thu phải bàn giao - Tiền thực nhận được xác nhận
                       = 320.000 - 300.000
                       = 20.000 đồng thiếu cần xử lý
```

Khoản thiếu 20.000 đồng không liên quan đến 180.000 đồng của B chưa thu. Bộ phận phụ trách phải mở ngoại lệ tiền, giữ nguyên chứng cứ thu và xác nhận thực nhận; không sửa ngược trạng thái giao A thành “chưa giao” để làm bảng kê cân.

### 6.3. Giữ phạm vi khi người nhận đổi ý

Giả sử sau khi nhận A, người nhận gọi lại xin hủy B. Đó là yêu cầu mới chỉ cho B, cần xác minh và xử lý theo quy trình từ chối hoặc hủy phần còn lại. Không xóa lịch sử đã chấp thuận giao lại, không hoàn tác POD của A và không tự trừ tiền khỏi phần A đã thu. Nếu việc này phát sinh một quy trình hoàn tiền riêng, cần liên kết đúng hồ sơ thay vì ghi đè giao dịch cũ.

### 6.4. Bộ quy tắc đầu ra để bàn giao cho vận hành và kiểm thử

Đầu ra sau đây áp dụng riêng cho VĐ-730 và LG-730-01 ở mục 6.1; nhánh thiếu tiền chỉ áp dụng khi thực nhận là 300.000 đồng như mục 6.2. Mỗi quy tắc nêu điều kiện, thao tác và kết quả quan sát được, để không phải suy diễn từ ghi chú cuộc gọi.

| Mã | Cho trước | Khi | Thì / bằng chứng phải lưu |
|---|---|---|---|
| QL-01 | N07 đã nhận A và B bằng quét bàn giao | LH-730-01 không được trả lời trước khi đến | Lưu kết quả không trả lời của lượt này; chưa kết luận không có người ở địa chỉ và không đổi chủ thể giữ kiện |
| QL-02 | Có sự kiện đến điểm, người nhận được xác minh qua LH-730-02 | Đề nghị nhận A, hẹn lại B được điều phối chấp thuận | Lưu nguồn yêu cầu và quyết định; hướng dẫn giao lại chỉ áp dụng B; không sửa kết quả LH-730-01 |
| QL-03 | Chính sách cho giao một phần và COD đã phân bổ 320.000/180.000 đồng | A được bàn giao, có POD hợp lệ và thu 320.000 đồng | Chỉ A đã giao; ghi thu A 320.000 đồng; B chưa giao, giữ nghĩa vụ 180.000 đồng; LG-730-01 kết thúc một phần |
| QL-04 | B vẫn do N07 giữ sau lần giao | Điểm phát nhận B và xác nhận quét bàn giao | Chuyển trách nhiệm bảo quản B sang điểm phát tại sự kiện nhận; đề nghị hẹn lại trước đó không tự chuyển trách nhiệm |
| QL-05 | Có khoản đã thu A 320.000 đồng | Bộ phận nhận tiền xác nhận chỉ nhận 300.000 đồng | Mở lệch bàn giao thiếu 20.000 đồng, liên kết bảng kê và chứng từ; không sửa POD A hay cộng COD chưa thu của B |
| QL-06 | LH-730-02 gửi lại cùng mã, cùng nội dung sau mất mạng | Máy chủ nhận bản lặp hoặc POD A đến trước nhật ký này | Bản lặp không tăng số lượt; POD chờ đối chiếu nếu thiếu tiền điều kiện bắt buộc; chỉ chấp nhận khi kiểm tra được chuỗi bằng chứng đúng lần giao |

Hồ sơ kết thúc phải truy ra được hai lượt liên hệ, quyết định điều phối cho B, POD và chứng từ thu của A, quét nhận lại B và bảng kê tiền. Người rà soát chỉ cần quyền xem bằng chứng đúng nhiệm vụ; số liên hệ trên báo cáo được che, không đưa ghi âm hoặc thông tin riêng của người nhận vào ghi chú phát tán rộng.

### 6.5. Ba lựa chọn thiết kế và lý do

1. **Giữ lượt liên hệ như lịch sử độc lập:** LH-730-01 không bị ghi đè bởi LH-730-02, vì hai lượt giải thích hai quyết định khác nhau và cần chống đếm trùng khi đồng bộ.
2. **Khóa phạm vi theo kiện và phiên bản quyết định:** yêu cầu hẹn lại chỉ tác động B, vì cập nhật cả vận đơn sẽ làm mất kết quả giao A và tạo nghĩa vụ COD sai cho lần giao hiện tại.
3. **Tách sổ hàng khỏi sổ tiền:** POD A, quét nhận B và xác nhận thực nhận tiền là ba chứng cứ khác nhau; vì vậy thiếu tiền mở ngoại lệ COD, không hoàn tác việc đã giao hàng hoặc tự chuyển trách nhiệm bảo quản B.

## 7. Quét trùng, cập nhật sai thứ tự và mất kết nối

Các lỗi này thường làm kết quả liên hệ bị áp dụng sai, dù nhân viên thực hiện đúng tại hiện trường. Phân tích cần bảo vệ tính đúng của sự kiện và trách nhiệm, không chỉ yêu cầu “ứng dụng tự đồng bộ”.

### 7.1. Gửi lại sự kiện không phải là một lượt liên hệ mới

Khi điện thoại mất mạng, một sự kiện LH-730-02 có thể được gửi nhiều lần sau khi kết nối lại. Cần mã sự kiện ổn định để hệ thống nhận biết bản gửi lại và chỉ ghi nhận tác động nghiệp vụ một lần.

- Cùng mã sự kiện, cùng nội dung: xác nhận đã nhận, không cộng thêm lượt.
- Cùng mã sự kiện nhưng nội dung khác: báo xung đột và kiểm tra; không âm thầm ghi đè.
- Khác mã sự kiện, cùng người nhận và gần nhau về thời gian: chưa đủ kết luận trùng, vì có thể thực sự gọi lại. Cần nguồn tham chiếu hoặc rà soát theo quy tắc.

Tương tự, quét hai lần cùng kiện tại cùng bước không được tạo hai kiện, hai lần giao hay hai khoản COD. Nhưng quét cùng mã ở hai công đoạn khác nhau có thể là hai sự kiện hợp lệ, không được loại bỏ chỉ vì trùng mã kiện.

### 7.2. Thứ tự nhận dữ liệu khác thứ tự xảy ra

Ví dụ tại hiện trường đã ghi lần lượt: đến điểm, liên hệ thành công, giao A. Do mạng yếu, máy chủ nhận POD trước nhật ký liên hệ.

Nếu dịch vụ yêu cầu liên hệ hợp lệ trước bàn giao, hệ thống phải thể hiện dữ liệu còn chờ đối chiếu hoặc ngoại lệ thiếu tiền điều kiện theo quy tắc, thay vì bịa một cuộc gọi để hoàn thiện chuỗi. Khi nhật ký đến sau, đối chiếu mã lần giao, thời điểm phát sinh, phiên bản chính sách và bằng chứng. Chỉ công nhận chuỗi hợp lệ khi kiểm tra đủ điều kiện; không mặc định mọi bản gửi muộn đều đáng tin.

Một sự kiện “không trả lời” phát sinh sớm nhưng đến máy chủ muộn không được kéo trạng thái của A từ đã giao về thất bại. Nó vẫn là lịch sử của lượt liên hệ trước đó. Việc sửa kết quả bàn giao cần một quy trình điều chỉnh có thẩm quyền, không phải một cập nhật bất kỳ có thời điểm nhận mới hơn.

### 7.3. Ngoại tuyến và hướng dẫn đã cũ

Ứng dụng nên cho thấy dữ liệu nào đang dùng bản đã tải, dữ liệu nào đã xác nhận đồng bộ. Trong lúc ngoại tuyến:

- Lưu sự kiện bền vững cùng thời điểm, người thao tác và phiên bản hướng dẫn đang áp dụng.
- Phân biệt “chờ gửi”, “máy chủ đã nhận” và “đã được nghiệp vụ chấp nhận”.
- Không hiển thị “đổi lịch đã chốt” nếu yêu cầu mới chỉ nằm trên thiết bị mà cần điều phối phê duyệt.
- Với thay đổi nhạy cảm như điểm giao, người nhận thay hoặc COD, chỉ tiếp tục theo phạm vi ngoại tuyến đã được phê duyệt; nếu không, chờ xác minh hoặc chuyển hỗ trợ bằng kênh được phép.
- Sau khi có mạng, đối chiếu mọi thay đổi phát sinh trong khoảng mất kết nối; không áp dụng ngầm hướng dẫn mới để viết lại lịch sử cũ.

Nếu máy chủ đã nhận yêu cầu dừng giao trong lúc thiết bị ngoại tuyến, phải xem thời điểm hiệu lực, thời điểm thông báo đến người giao và bằng chứng thực hiện. Đây là ngoại lệ cần điều tra trách nhiệm, không thể kết luận người giao đã bỏ qua chỉ vì máy chủ có một ghi chú sớm hơn thời điểm đồng bộ.

## 8. Tiêu chí nghiệm thu và đo chất lượng vận hành

### 8.1. Tiêu chí nghiệm thu tiêu biểu

| Tình huống kiểm thử | Khi thực hiện | Kết quả phải quan sát được |
|---|---|---|
| Gọi không thành công trước khi đến | Ghi một lượt không trả lời nhưng chưa có bằng chứng đến điểm | Không tự chuyển sang lý do “không có người tại địa chỉ”; bước tiếp theo theo chính sách dịch vụ |
| Chính sách yêu cầu xác nhận hai chiều | SMS mới có xác nhận gửi thành công | Chưa thỏa điều kiện người nhận đã xác nhận; không mở bước bị ràng buộc chỉ bằng trạng thái gửi |
| Sai người nhận cuộc gọi | Nhân viên chọn “sai người” | Kết thúc trao đổi, lưu kết quả, chuyển xác minh; không tạo hướng dẫn giao hợp lệ từ người đó |
| Xin đổi lịch cần phê duyệt | Người giao lưu đề nghị | Hiển thị đang chờ, chưa thay lịch cam kết; chỉ sau chấp thuận mới phát hành hướng dẫn mới |
| Nhận thay không được dịch vụ cho phép | Người nghe máy đề nghị giao cho bảo vệ | Không cho hoàn tất giao theo nhánh nhận thay; có đường chuyển hỗ trợ và lưu lý do |
| Giao một phần như VĐ-730 | Giao A, thu 320.000 đồng, hẹn lại B được chấp thuận | Chỉ A có POD và tiền thu; B còn nghĩa vụ giao/thu; lần giao kết thúc một phần |
| Đồng bộ lại một sự kiện | Gửi hai lần cùng mã LH-730-02 | Chỉ một lượt liên hệ có tác động; không tăng số lần gọi hay số lần giao |
| Gửi lại sự kiện với dữ liệu khác | Cùng mã sự kiện nhưng kết quả thay đổi | Phát hiện xung đột; có hồ sơ xử lý, không sửa lịch sử âm thầm |
| POD đến trước nhật ký liên hệ | Đồng bộ các sự kiện sai thứ tự | Đối chiếu tiền điều kiện theo thời điểm phát sinh và bằng chứng; không tạo dữ liệu giả, không kết luận chỉ theo thứ tự nhận |
| Sự kiện không trả lời cũ đến muộn | Kiện đã giao có POD hợp lệ | Lưu sự kiện cũ nhưng không lùi trạng thái giao kiện; điều chỉnh chính thức phải qua quyền riêng |
| Đề nghị đổi COD khi ngoại tuyến | Nhân viên nhập khoản thu mới chưa được duyệt | Không thay số phải thu có hiệu lực; hiện yêu cầu chờ xử lý hoặc hướng dẫn dừng phù hợp |
| Bảng kê thực nhận thiếu tiền | Thu A 320.000 đồng, thực nhận 300.000 đồng | Mở lệch bàn giao 20.000 đồng, không cộng 180.000 đồng chưa thu của B và không sửa POD A |

Với tiêu chí phụ thuộc số lượt hoặc thời gian chờ, bộ dữ liệu kiểm thử phải nêu rõ phiên bản chính sách và các mốc ranh giới. Ví dụ, nếu dịch vụ yêu cầu khoảng chờ được cấu hình, cần kiểm tra trước ngưỡng, đúng ngưỡng và sau ngưỡng, không chỉ kiểm thử trường hợp thuận lợi.

### 8.2. Chỉ số phải giữ đúng mẫu số và đơn vị

- **Tỷ lệ liên hệ đúng người:** số lượt xác nhận đúng người trên số lượt liên hệ hợp lệ, hoặc số vận đơn có ít nhất một lượt đúng người trên số vận đơn cần liên hệ. Hai cách đo khác nhau, phải đặt tên và mẫu số rõ ràng.
- **Tỷ lệ tuân thủ quy trình liên hệ:** số lần giao đủ bằng chứng theo chính sách trên số lần giao thuộc diện phải tuân thủ. Nêu cách xử lý dữ liệu còn chờ đồng bộ, không coi mặc định là đạt.
- **Tỷ lệ giao thành công lần đầu:** tính theo kiện hoặc vận đơn với định nghĩa lần giao đã chốt. Không dùng số cuộc gọi làm số lần giao.
- **Tỷ lệ đổi lịch được đáp ứng:** so khung lịch đã được chấp thuận với kết quả thực hiện, không lấy mọi lời đề nghị làm cam kết.
- **Tỷ lệ ngoại lệ thông tin liên hệ:** tách sai số, sai người, thiếu số và lỗi kênh để tìm đúng đầu mối sửa.
- **Lệch COD sau bàn giao:** đo riêng khoản thiếu/thừa thực nhận so với đã thu phải bàn giao. Không gộp COD của kiện chưa giao vào khoản thiếu tiền.

Không nên thưởng theo “đủ số cuộc gọi” đơn thuần. Cơ chế đó có thể khuyến khích gọi dồn dập, đánh sai kết quả hoặc tạo lượt giả. Cần đối chiếu chất lượng bằng chứng, khiếu nại và kết quả giao thực tế.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| 1. Chọn “gọi thành công” rồi tự đóng kiện đã giao | Trộn bằng chứng trao đổi với bàn giao; mất khả năng xác định hàng còn ở đâu | Tách kết quả liên hệ và giao kiện. Sai: cuộc gọi tạo POD → Đúng: chỉ ghi đã giao khi có bàn giao và POD đáp ứng dịch vụ |
| 2. Không nghe máy trước khi đến nhưng ghi “không có người tại địa chỉ” | Suy diễn một lý do giao thất bại từ kết quả kênh liên lạc; có thể tính sai lần giao | Lưu “không trả lời”; chỉ dùng lý do vắng người khi đủ bằng chứng đến điểm, liên hệ và chờ theo chính sách |
| 3. Dùng tin nhắn mới nhất để đổi địa chỉ, người nhận hoặc COD ngay | Nhầm độ mới với thẩm quyền; hàng hoặc tiền có thể chuyển sai phạm vi | Lưu yêu cầu chờ xác minh, giữ phiên bản có hiệu lực và chỉ áp dụng quyết định được phê duyệt cho đúng kiện |
| 4. Mỗi lần gửi lại nhật ký đều cộng một lượt gọi | Mất mạng tạo bản lặp; hệ thống kết luận đã hết lượt liên hệ dù chưa thực hiện | Dùng mã sự kiện ổn định và đối chiếu nội dung; cùng mã/cùng nội dung chỉ một tác động, khác nội dung phải báo xung đột |
| 5. Một kiện được nhận thì đánh dấu cả vận đơn đã giao | Gộp trạng thái nhiều kiện, làm biến mất hàng còn phải giữ hoặc giao lại | Tổng hợp theo danh sách kiện. Sai: A có POD nên VĐ-730 giao đủ → Đúng: A đã giao, B chưa giao, lần giao kết thúc một phần |
| 6. Cộng COD chưa thu của kiện hẹn lại vào khoản thiếu tiền bàn giao | Trộn nghĩa vụ tương lai với tiền đã thu; bảng kê ghi thiếu tiền quá thực tế | Đối chiếu theo hai lớp: phần đã giao phải thu với đã thu, rồi đã thu phải bàn giao với thực nhận; ca mẫu chỉ thiếu bàn giao 20.000 đồng |
| 7. Ghi số thật, nội dung hàng hoặc bản ghi âm vào nhóm trao đổi rộng | Thu thập và chia sẻ vượt nhu cầu giao hàng; người không có nhiệm vụ xem được dữ liệu người nhận | Che số, giới hạn quyền và thời gian lưu; nhầm người thì dừng tiết lộ, chuyển nguồn có thẩm quyền xác minh thay vì nhờ người lạ tra hộ |

## Bài thực hành

Các tình huống dưới đây độc lập, dùng mã giả định và không cộng dồn hàng hoặc tiền giữa các bài. Chỉ lập sản phẩm phân tích, không thực hiện liên hệ thật.

### Bài 1. Phân loại kết quả liên hệ

VĐ-101 có một kiện K-101 và lần giao LG-101-01. Chính sách minh họa yêu cầu xác nhận hai chiều trước bàn giao; nếu chưa xác nhận thì chuyển hỗ trợ, không tự giao. Nhật ký có một cuộc gọi được khởi tạo hợp lệ nhưng không ai trả lời, một SMS mới có trạng thái “đã gửi”, chưa có bằng chứng đến địa chỉ và chưa có POD.

**Yêu cầu đầu ra:** Lập bảng bốn dòng cho: lượt đã thử gọi hợp lệ, xác nhận hai chiều, bằng chứng đã đến điểm, quyền bàn giao. Với mỗi dòng ghi đạt/chưa đủ bằng chứng và bước tiếp theo; không tự thêm một lần giao.

### Bài 2. Giải quyết hướng dẫn có phạm vi khác nhau

VĐ-215 có K-215, COD có hiệu lực 500.000 đồng. Dịch vụ chỉ cho giao trực tiếp người nhận đã xác minh, không hỗ trợ nhận thay. Người nhận được xác minh đề nghị ba việc: gặp tại cổng B trong cùng địa chỉ đã đăng ký; nhờ hàng xóm nhận thay; giảm COD xuống 400.000 đồng. Hướng dẫn lối vào trong địa chỉ được phép cập nhật; thay COD chỉ được áp dụng sau quyết định của bộ phận có thẩm quyền và hiện chưa có quyết định đó.

**Yêu cầu đầu ra:** Lập ma trận ba dòng gồm yêu cầu, chấp nhận/từ chối/chờ phê duyệt, điều kiện và thông điệp cho người giao. Nêu phạm vi cập nhật và số tiền vẫn có hiệu lực, không hứa đáp ứng việc chưa được duyệt.

### Bài 3. Nghiệm thu đồng bộ sai thứ tự và xung đột

LG-318-01 có một kiện K-318. Chính sách yêu cầu xác nhận người nhận trước bàn giao. Dùng thứ tự thời gian giả định t1 < t2 < t3 < t4 < t5 < t6:

- E1: liên hệ đúng người và đủ xác minh, phát sinh t1 nhưng máy chủ nhận t4.
- E2: sự kiện quét giao K-318 kèm POD đáp ứng dịch vụ, phát sinh t2 và máy chủ nhận t3.
- Máy chủ nhận lại E2 cùng mã, cùng nội dung ở t5.
- Ở t6, có bản E1 cùng mã nhưng đổi kết quả thành “không trả lời”; chưa có quyết định điều chỉnh được phép.
- Không có chứng từ thu tiền trong bộ dữ liệu này.

**Yêu cầu đầu ra:** Viết bốn tiêu chí nghiệm thu có điều kiện và kết quả tương ứng sau t3, t4, t5, t6. Nêu cách chống quét trùng, kiểm tra thứ tự phát sinh và xử lý xung đột mà không bịa liên hệ hoặc tự ghi thu COD.

### Bài 4. Tổng hợp trách nhiệm hàng và tiền

Vận đơn VĐ-842 gồm kiện C và D. Chính sách minh họa cho phép giao một phần khi đã phân bổ COD: C là 240.000 đồng, D là 160.000 đồng. Không có khoản phí khác trong lần giao. Mỗi kiện đã giao phải có POD riêng. Người giao không được tự duyệt thay đổi COD.

Trong lần giao LG-842-01:

- Trước khi đến, một cuộc gọi không được trả lời.
- Tại địa chỉ, người nhận được xác minh và đồng ý nhận C; đề nghị giao D vào ngày sau. Điều phối đã chấp thuận lịch cho D.
- Người giao bàn giao C, có POD hợp lệ và thu 240.000 đồng. D được giữ lại rồi bàn giao về điểm phát bằng quét nhận.
- Do mất mạng, sự kiện giao C đến máy chủ trước nhật ký liên hệ tại điểm. Nhật ký này sau đó được gửi hai lần với cùng mã sự kiện, cùng nội dung.
- Cuối tuyến, bảng kê ghi đã thu 240.000 đồng, bộ phận nhận tiền xác nhận thực nhận 230.000 đồng.
- Một tin nhắn chưa được xác minh yêu cầu đổi COD của D xuống 100.000 đồng.

**Yêu cầu đầu ra:** Lập hồ sơ kết thúc lần giao gồm năm mục đánh số tương ứng:

1. Có bao nhiêu lần giao trong dữ kiện? Bản gửi lại nhật ký có được tính thêm lượt liên hệ không?
2. Trạng thái C, D và kết quả lần giao nên thể hiện ra sao?
3. Tiền nào đã thu, tiền nào chưa đến bước thu, khoản nào là lệch bàn giao?
4. Hệ thống nên xử lý thứ tự đồng bộ và tin nhắn đổi COD thế nào?
5. Những bằng chứng nào dùng để xác định trách nhiệm hàng và tiền?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1

| Nội dung | Đánh giá | Bước tiếp theo và lý do |
|---|---|---|
| Lượt đã thử gọi hợp lệ | Đạt một lượt | Giữ nhật ký không trả lời vì có bằng chứng đã khởi tạo; không đổi thành đã nói chuyện |
| Xác nhận hai chiều | Chưa đủ bằng chứng | Cuộc gọi không trả lời và SMS đã gửi chưa chứng minh người nhận xác nhận; chuyển hỗ trợ theo chính sách |
| Bằng chứng đã đến điểm | Chưa đủ bằng chứng | Không dùng nhật ký gọi để điền thay sự kiện đến địa chỉ; chưa gắn lý do vắng người |
| Quyền bàn giao | Chưa đạt điều kiện | Chưa cho hoàn tất bàn giao vì thiếu xác nhận bắt buộc, chưa có POD; giữ hàng theo trách nhiệm hiện có |

Chỉ có một lần giao LG-101-01 đã nêu. Chuyển hỗ trợ là bước của lần giao, không tự tạo lần giao thất bại mới.

### Đáp án Bài 2

| Yêu cầu | Quyết định | Điều kiện / thông điệp cho người giao |
|---|---|---|
| Gặp ở cổng B | Chấp nhận trong phạm vi hướng dẫn tiếp cận | Lưu nguồn đã xác minh và phiên bản chỉ cho K-215 tại địa chỉ cũ; không phải đổi địa chỉ |
| Hàng xóm nhận | Từ chối theo dịch vụ hiện tại | Chưa được giao nhận thay; cần nhận trực tiếp người đã xác minh hoặc chuyển hỗ trợ về phương án được phép |
| Thu 400.000 đồng | Chờ phê duyệt, chưa áp dụng | COD có hiệu lực vẫn 500.000 đồng; không tự thu giảm, không cam kết giảm với người nhận |

Ba đề nghị có mức ảnh hưởng khác nhau nên không dùng một thao tác “đã cập nhật ghi chú” để chấp nhận cả ba. Nếu người nhận tranh chấp tiền, người giao giữ hàng và chuyển ngoại lệ theo chính sách thay vì ép kết thúc đã giao.

### Đáp án Bài 3

1. **Sau t3:** Khi E2 đã tới mà thiếu E1 bắt buộc, lưu sự kiện và POD, hiển thị chờ đối chiếu tiền điều kiện; chưa công nhận chuỗi giao hợp lệ. Không tạo cuộc gọi giả vì chưa có bằng chứng liên hệ.
2. **Sau t4:** Khi E1 đến, kiểm tra đúng LG-318-01, K-318, nguồn, xác minh, thời điểm phát sinh t1 trước t2 và chính sách áp dụng. Với dữ kiện hợp lệ đã cho, chấp nhận chuỗi giao và POD; thứ tự máy chủ nhận t3/t4 không làm đảo thứ tự thực hiện.
3. **Sau t5:** E2 lặp cùng mã, cùng nội dung chỉ được xác nhận lại; số sự kiện giao có tác động vẫn là một. Không tạo kiện, lần giao hoặc khoản thu COD mới từ quét trùng, nhất là khi dữ liệu chưa có chứng từ thu.
4. **Sau t6:** Bản E1 khác nội dung phải mở xung đột, giữ cả dấu vết bản đã chấp nhận và bản bị tranh chấp để rà soát có thẩm quyền. Không áp dụng “bản nhận sau thắng”, không tự lùi kiện sang thất bại; nếu tính hợp lệ của tiền điều kiện bị nghi ngờ thì gắn ngoại lệ chờ xử lý, không âm thầm coi xung đột đã được giải quyết.

### Đáp án Bài 4

1. Dữ kiện mô tả một lần giao LG-842-01 và hai lượt liên hệ thực tế. Hai bản gửi cùng mã của nhật ký tại điểm chỉ là một sự kiện; không tạo lượt gọi hoặc lần giao mới.
2. C đã giao và có POD; D chưa giao, có lịch được chấp thuận và đã bàn giao lại điểm phát. Lần giao kết thúc một phần. Không chuyển cả vận đơn sang đã giao hoặc từ chối toàn bộ.
3. C đã thu 240.000 đồng. COD 160.000 đồng của D chưa đến bước thu và vẫn theo giá trị có hiệu lực. Lệch bàn giao là 240.000 − 230.000 = **10.000 đồng thiếu**, không phải 170.000 đồng.
4. Hệ thống đối chiếu các sự kiện bằng mã lần giao, thời điểm phát sinh và bằng chứng; bản đến muộn không mặc nhiên là sự kiện xảy ra muộn. Nếu thiếu tiền điều kiện bắt buộc thì hiển thị chờ đối chiếu/ngoại lệ theo quy tắc, không tự tạo một lượt liên hệ. Tin nhắn chưa xác minh chỉ là yêu cầu cần kiểm tra, chưa có quyền thay COD của D.
5. Nhật ký quét bàn giao xác định ai giữ C, D ở từng bước; nhật ký liên hệ và quyết định điều phối giải thích việc giao một phần; POD chứng minh C đã bàn giao; chứng từ thu và bảng kê thực nhận xác định tiền đã thu, đã bàn giao và khoản lệch cần xử lý. Mỗi bằng chứng có một phạm vi, không thay thế lẫn nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không dùng số cuộc gọi làm số lần giao, kể cả khi mỗi cuộc gọi có mã riêng?
2. Cuộc gọi có thời lượng dài có đủ chứng minh đã xác nhận với đúng người nhận không? Vì sao?
3. “SMS đã gửi”, “đã đến máy” và “đã đọc” khác nhau thế nào về bằng chứng? Trạng thái nào tự cho phép đổi hướng dẫn giao?
4. Hướng dẫn mới hơn nhưng trái điều kiện dịch vụ có tự thay thế hướng dẫn đang có hiệu lực không?
5. Vì sao vị trí thiết bị tại địa chỉ chưa đủ để kết luận “không có người nhận”?
6. Khi gọi nhầm người, cần dừng tiết lộ những gì? Vì sao không mặc định ghi âm và lưu mọi cuộc gọi vô hạn?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Một lần giao có thể có nhiều lượt liên hệ, hoặc thông báo tuyến có thể chưa gắn lần giao nào. Mã riêng chỉ định danh tương tác, không chứng minh đã thực hiện thêm một lần giao; phải dựa định nghĩa lần giao và bằng chứng vận hành.
2. Không. Thời lượng có thể do hộp thư thoại hoặc nói chuyện nhầm người; cần kết quả xác minh được dịch vụ chấp nhận cùng nguồn và phạm vi hướng dẫn.
3. Ba trạng thái lần lượt phản ánh việc gửi, chuyển tới thiết bị và bằng chứng đọc mà kênh thực sự cung cấp. Không trạng thái nào tự cho phép thay hướng dẫn, vì còn phải kiểm tra người có thẩm quyền, xác minh và quyền thay đổi cụ thể.
4. Không. Độ mới không thay thẩm quyền hoặc điều kiện dịch vụ; phải lưu yêu cầu, đánh giá phạm vi và chờ quyết định nếu vượt quyền để tránh giao sai hàng hoặc thu sai tiền.
5. Vị trí chỉ hỗ trợ chứng minh thiết bị đã đến một khu vực, không chứng minh đã tiếp cận đúng người hoặc hoàn thành nghĩa vụ chờ/liên hệ. Cần bộ bằng chứng đến điểm, liên hệ và điều kiện kết thúc theo chính sách.
6. Dừng đọc chi tiết địa chỉ, nội dung hàng, khoản thanh toán và thông tin riêng của vận đơn cho người không liên quan; ghi “sai người” và chuyển xác minh. Ghi âm/lưu trữ phải có mục đích, thông báo, phạm vi truy cập và thời hạn được phê duyệt, vì thu thập vô hạn làm tăng phơi lộ dữ liệu mà không tự tạo bằng chứng giao hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chính sách chỉ rõ liên hệ là nghĩa vụ, khuyến nghị hay lựa chọn; phân biệt thử liên hệ và xác nhận hai chiều bằng trường hợp kiểm thử riêng.
- [ ] Kênh, khung giờ, thứ tự dự phòng và giới hạn số lượt/khoảng chờ có nguồn phê duyệt, phiên bản và kiểm thử ranh giới trước/đúng/sau ngưỡng.
- [ ] Nhật ký gắn đúng vận đơn, danh sách kiện và lần giao nếu có; không tạo lần giao giả chỉ để gắn thông báo tự động.
- [ ] Luồng sai người dừng tiết lộ; màn hình che số và quyền xem/lưu bằng chứng chỉ phục vụ nhiệm vụ được phép.
- [ ] Yêu cầu đổi lịch, địa chỉ, nhận thay và COD lưu nguồn, xác minh, phạm vi, hiệu lực, người duyệt; đề nghị chờ duyệt chưa thành cam kết.
- [ ] Liên hệ, quét đến điểm và POD không tự thay thế nhau; kiểm thử không nghe máy trước khi đến không tạo lý do vắng người tại địa chỉ.
- [ ] Giao một phần cập nhật từng kiện, POD và COD tương ứng; lần giao không đóng giao đủ khi còn kiện chưa bàn giao.
- [ ] Gửi lại cùng mã/cùng nội dung chỉ có một tác động; cùng mã/khác nội dung mở xung đột; sự kiện cũ tới muộn không tự lùi trạng thái giao.
- [ ] Ngoại tuyến lưu bền vững thời điểm phát sinh và phiên bản hướng dẫn, phân biệt chờ gửi/đã nhận/đã chấp nhận; thay đổi nhạy cảm không vượt quyền ngoại tuyến.
- [ ] Đối soát tách COD chưa thu khỏi tiền đã thu phải bàn giao; quét nhận kiện về và xác nhận nhận tiền xác định riêng người chịu trách nhiệm hàng và tiền.

## Kết luận

Liên hệ người nhận phải được mô hình hóa như một chuỗi sự kiện có kênh, nguồn, phạm vi và thẩm quyền rõ ràng. Giá trị của nhật ký không nằm ở việc “đã gọi đủ lần”, mà ở khả năng chứng minh vì sao bước giao tiếp theo được phép thực hiện. Khi tách đúng đơn hàng, kiện hàng, vận đơn, lần giao và lượt liên hệ, hệ thống mới xử lý được giao một phần, hướng dẫn thay đổi, dữ liệu đến muộn và lệch COD mà không làm sai lịch sử bàn giao hoặc trách nhiệm của các bên.

## Tài liệu tham khảo

Các trang hãng dưới đây dùng để tra cứu ví dụ về lựa chọn giao và giới hạn dịch vụ cụ thể, không phải chính sách mặc định cho mọi đơn vị. Các quy tắc và số tiền trong bài là mô hình minh họa, phải đối chiếu hợp đồng áp dụng khi triển khai.

1. [DHL Express — On Demand Delivery, Việt Nam](https://delivery.dhl.com/on-demand-delivery.xhtml?ctrycode=VN). Tra cứu các lựa chọn thông báo, đổi ngày, điểm nhận hoặc địa chỉ khác và yêu cầu ủy quyền giao không chữ ký; dùng để phân biệt lựa chọn người nhận với quyền thay đổi dịch vụ.
2. [FedEx Việt Nam — Can I change the delivery address of my package?](https://www.fedex.com/en-vn/customer-support/faq/receiving/delivery-options-fedex/change-fedex-delivery-address.html). Tra cứu điều kiện yêu cầu đổi địa chỉ và khả năng phát sinh phí; dùng để thiết kế bước đánh giá, không biến lời đề nghị thành thay đổi đã được chấp nhận.
3. [FedEx Việt Nam — Delivery Signature Options](https://www.fedex.com/en-vn/shipping/signature-options.html). Tra cứu sự khác nhau giữa các phương án chữ ký và người có thể ký nhận theo dịch vụ; dùng để kiểm tra hướng dẫn nhận thay thay vì mặc định ai ở địa chỉ cũng được nhận.
4. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/). Tra cứu mô hình sự kiện chuỗi cung ứng, thời điểm phát sinh và thời điểm ghi nhận; dùng làm nền cho việc phân biệt lịch sử quét với thứ tự đồng bộ. Bài không yêu cầu mọi hệ thống giao hàng phải triển khai EPCIS.
