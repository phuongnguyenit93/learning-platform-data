# Xác định điểm khách có thể thay đổi sản phẩm, địa chỉ và phương thức trả tiền

> Trọng tâm là xác định thay đổi còn được phép ở đâu, áp dụng cho phần nào của giao dịch và làm thay đổi những cam kết nào với khách. Nguyên tắc cốt lõi: không lấy việc một ô còn sửa được trên giao diện làm bằng chứng rằng giá, hàng, tiền và giao nhận đều có thể sửa an toàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập quy tắc thay đổi sản phẩm, địa chỉ và phương thức trả tiền theo bằng chứng thực tế của từng dòng đơn và từng giao dịch tiền.
- Phân biệt cập nhật giỏ chưa chốt với điều chỉnh một đơn đã được chấp nhận, tránh ghi đè lịch sử giao dịch.
- Tính lại tiền phải trả, quyền dùng ưu đãi, lượng giữ hàng và phần hoàn khi khách đề nghị thay đổi một phần đơn.
- Viết kết quả nghiệp vụ cho tranh chấp hàng cuối, yêu cầu sửa gửi lại và kết quả thanh toán đến muộn.
- Xác định thông tin khách phải xác nhận lại, điểm khóa thay đổi và đầu mối xử lý khi hệ thống chưa thể quyết định ngay.

## 1. Điểm thay đổi là điểm quyết định, không chỉ là một màn hình

Khách có thể muốn đổi cỡ áo sau khi thêm giỏ, sửa người nhận khi đã đặt hàng hoặc chuyển từ thẻ sang trả khi nhận hàng. Ba yêu cầu này có vẻ là sửa thông tin, nhưng tác động không giống nhau:

| Nhóm thay đổi | Điều thực sự thay đổi | Rủi ro nếu chỉ cập nhật trường hiển thị |
|---|---|---|
| Sản phẩm, biến thể, số lượng | Đối tượng bán, giá, quyền hưởng ưu đãi, lượng hàng được giữ và nghĩa vụ giao | Giữ nhầm cỡ, bán vượt tồn, tính thiếu tiền hoặc hoàn sai một phần |
| Địa chỉ giao hàng | Nơi thực hiện nghĩa vụ, vùng phục vụ, phí giao, lịch dự kiến, có thể cả điều kiện ưu đãi | Đơn đã trả tiền nhưng không giao được, thu sai phí, hai kiện đi hai địa chỉ ngoài ý muốn |
| Phương thức trả tiền | Cách thu, điều kiện chấp nhận, hạn mức hoặc phí theo chính sách và trạng thái khoản thu | Thu hai lần, giao COD dù khách đã trả trước, nhầm hủy lần thu với hủy đơn |

Một **điểm thay đổi** phải trả lời được sáu câu hỏi:

1. Khách đang đề nghị sửa đối tượng nào: giỏ, phiên chốt đơn, đơn đã tạo, dòng hàng hay kiện giao?
2. Những bằng chứng nào đã có: giữ hàng, chấp nhận bán, thu tiền, đóng gói, bàn giao vận chuyển?
3. Phần nào còn có thể thay đổi và ai có quyền quyết định?
4. Phải kiểm tra lại giá, ưu đãi, tồn, tiền hoặc vùng giao nào?
5. Khi nào thay đổi có hiệu lực, khách phải chấp nhận lại điều gì?
6. Nếu yêu cầu thất bại, mất phản hồi hoặc bị gửi lại, giao dịch đang ở trạng thái nào?

Không phải cửa hàng nào cũng cho sửa đơn đã đặt. Có thể chọn chính sách chỉ cho hủy phần chưa thực hiện rồi mua lại; cũng có thể hỗ trợ quy trình điều chỉnh. BA phải chốt lựa chọn cụ thể, không biến một khả năng của giao diện thành quyền lợi mặc định.

Các chính sách và số liệu dưới đây là giả định phục vụ học tập. Bài không quy định điều kiện pháp lý đổi trả hoặc cách một cổng thanh toán cụ thể vận hành.

## 2. Xác định mốc theo ba chiều độc lập

Một nhãn tổng như “Đang xử lý” không đủ để quyết định khách được sửa gì. Cần theo dõi ít nhất ba chiều:

- **Cam kết thương mại:** mới có giỏ, đang xác nhận điều kiện, đơn đã chấp nhận hay đã hủy một phần.
- **Hàng và đáp ứng:** chưa giữ, đang giữ, đã phân bổ, đang đóng gói, đã bàn giao hoặc đã giao từng phần.
- **Tiền:** chưa khởi tạo thu, đang xử lý, kết quả chưa rõ, đã thu, đang hoàn hoặc đã hoàn.

Ví dụ, một đơn chưa giao có thể đã thu tiền. Một đơn đã giao một kiện có thể vẫn còn dòng khác chưa đóng gói. Vì vậy không suy ra “chưa nhận hàng thì sửa được mọi thứ” hoặc “đã thanh toán thì không thể thay đổi bất kỳ thông tin nào”.

| Mốc nghiệp vụ | Sản phẩm/số lượng | Địa chỉ giao | Phương thức trả tiền |
|---|---|---|---|
| Giỏ chưa được xác nhận | Cho sửa theo khả năng bán; tính lại tiền | Cho nhập/chọn; kiểm tra mức đầy đủ cần cho báo giá | Có thể chọn trong danh sách còn đủ điều kiện |
| Đã có bản tính nhưng chưa chấp nhận | Sửa làm bản tính cũ hết hiệu lực | Sửa có thể làm đổi phí, vùng phục vụ và lịch | Sửa có thể làm đổi điều kiện, phí hoặc ưu đãi |
| Đang xử lý yêu cầu chốt | Không sửa trực tiếp cùng yêu cầu; xác định kết quả hoặc hủy theo quy trình | Không ghi đè dữ kiện của yêu cầu đang xử lý | Không tự mở lần thu độc lập khi kết quả cũ chưa rõ |
| Đơn đã chấp nhận, phần hàng chưa khóa thực hiện | Theo chính sách điều chỉnh hoặc hủy phần được phép | Có thể đề nghị đổi nếu vùng/kiện còn đủ điều kiện | Theo trạng thái tiền, không theo nút chọn cũ |
| Đã khóa đóng gói/bàn giao một phần | Chỉ xét phần chưa khóa; không thay hàng trong kiện đã bàn giao | Không tự đổi nhãn của kiện đã bàn giao; xử lý qua đầu mối phù hợp | Không thay lịch sử tiền; quyết định về khoản còn phải thu nếu có |
| Đã giao | Không sửa lượng đã đặt để biểu diễn trả hàng | Sửa sổ địa chỉ không đổi địa chỉ lịch sử | Trả/hoàn là quy trình riêng, không phải “đổi phương thức” của khoản thu cũ |

“Đã tạo đơn” cần có nghĩa rõ trong hệ thống đang phân tích. Nếu hệ thống tạo mã đơn trước khi chấp nhận cam kết, phải thể hiện đơn đang chờ và quy tắc tại mốc đó; không dùng bảng trên để tự suy rằng mọi mã đơn đã là cam kết bán chắc chắn.

### 2.1. Khóa thay đổi theo phạm vi nhỏ nhất có ý nghĩa

Khi L1 đã bàn giao còn L2 chưa đóng gói, khóa toàn đơn có thể quá chặt, nhưng mở toàn đơn lại nguy hiểm. Cần chỉ rõ:

- Thay đổi áp dụng cho toàn đơn, một dòng hay một phần số lượng của dòng.
- Dòng đang chia nhiều kiện có những phần lượng nào đã khóa.
- Địa chỉ mới áp dụng cho các kiện chưa khóa nào; khách có chấp nhận việc phần đã giao đi nơi cũ không.
- Ưu đãi hoặc phí toàn đơn có bị ảnh hưởng bởi thay đổi cục bộ không.

Phạm vi ghi nhỏ không có nghĩa phạm vi kiểm tra cũng nhỏ. Hủy một dòng có thể làm điều kiện mã toàn đơn không còn đạt; chuyển một kiện có thể phát sinh phí riêng. Quy tắc phải xét các phụ thuộc này trước khi chấp nhận.

## 3. Thay đổi sản phẩm phải bảo toàn giá, hàng và quyền ưu đãi

### 3.1. Trong giỏ: sửa lựa chọn, chưa sửa cam kết đã tồn tại

Một thay đổi giỏ hợp lệ tạo ra phiên bản lựa chọn mới. Sản phẩm cha không đủ để giữ hàng; phải xác định chào bán, biến thể, đơn vị và số lượng cụ thể.

Ví dụ, đổi áo xanh cỡ M sang cỡ L không phải chỉ thay chữ “M” thành “L”. Cỡ L có thể có giá khác, chỉ còn tại kho khác hoặc không thuộc chương trình giảm. Cần kiểm tra lại toàn bộ phần chịu ảnh hưởng và hiển thị kết quả mới.

Không mặc định thêm vào giỏ đã giữ hàng. Nếu cửa hàng có giữ tạm trong giỏ hoặc phiên chốt, phải nêu mốc tạo giữ, thời hạn và hành vi khi sửa. Nếu không có giữ tạm thì thông báo “còn hàng” chỉ phản ánh dữ kiện tại lần kiểm tra, không bảo đảm khách giữ được đơn vị cuối.

### 3.2. Tại phiên chốt: bản tính cũ không còn là sự chấp nhận mới

Khi lượng, biến thể, địa chỉ hoặc cách trả làm thay đổi điều kiện giao dịch, bản tính mới cần liên kết với đúng phiên bản giỏ. Không để khách xác nhận màn hình của phiên bản cũ nhưng hệ thống tạo đơn bằng phiên bản mới.

Bản tính cần làm rõ tối thiểu:

- Giá và lượng từng dòng, giảm giá trực tiếp và phần ưu đãi phân bổ.
- Phí giao cùng phạm vi của phí; phí hoặc ưu đãi theo phương thức trả nếu chính sách có.
- Tổng khách phải trả, thời điểm thu và điều kiện làm bản tính hết hiệu lực.
- Những dòng thiếu hàng hoặc thay đổi điều kiện; không âm thầm xóa chúng để chốt phần còn lại.

Một mã giảm toàn giỏ có ngưỡng phải được tính lại theo chính sách trước chấp nhận. Sau khi đơn đã được chấp nhận, việc điều chỉnh ưu đãi khi hủy/trả là một chính sách khác, không được mặc định dùng lại quy tắc giỏ mới.

### 3.3. Sau chấp nhận: ghi điều chỉnh, không viết lại quá khứ

Có hai mô hình dễ kiểm soát:

1. **Không cho sửa trực tiếp:** khách hủy phần còn đủ điều kiện rồi đặt đơn mới. Phải giải thích phần tiền cần hoàn, thời gian xử lý theo kết quả thực tế và việc hàng mới chưa chắc còn.
2. **Có quy trình điều chỉnh:** lưu đề nghị mới, so sánh với bản đã chốt, xác định phần chênh tiền và nguồn hàng; chỉ cập nhật nghĩa vụ có hiệu lực sau khi đạt các điều kiện đã công bố.

Dù chọn mô hình nào, vẫn cần giữ lịch sử dòng ban đầu, lượng đã giao, lượng đang yêu cầu hủy/trả và tiền thực trả. Không giảm `số lượng đặt` từ 2 xuống 1 để biểu diễn việc khách đã trả 1 sau giao; cách đó làm mất dấu một đơn vị từng được giao và có thể mở quyền hoàn thêm.

### 3.4. Đổi sang biến thể cuối cùng không được chiếm hàng hai lần

Giả định khách đang giữ một áo M và muốn đổi sang áo L chỉ còn một chiếc. Hai yêu cầu khác nhau cùng muốn áo L không thể cùng nhận kết quả thành công.

Bộ quy tắc cần xác định:

- Khả năng lấy áo L được kiểm tra cùng quyết định giữ, không chỉ đọc lượng rồi ghi thành công ở bước sau.
- Nếu không lấy được L, giữ M còn hiệu lực hay được hủy phải theo chính sách đã nêu; không làm mất M mà không có kết quả cho khách.
- Nếu giữ được L và thay đổi được chấp nhận, lượng M được giải phóng đúng một lần; lượng L chỉ được giữ một lần cho phần thay thế.
- Nếu quy trình nhiều bước không thể hoàn tất ngay, ghi trạng thái chuyển đổi có chủ sở hữu và thời hạn xử lý. Không hứa việc đổi đã xong trong lúc cả hai phía chưa nhất quán.
- Yêu cầu đổi được gửi lại trả cùng kết quả hoặc tiến độ; không giữ thêm L hay nhả M lần nữa.

## 4. Thay đổi địa chỉ là thay đổi điều kiện giao, không chỉ nội dung liên hệ

### 4.1. Phân biệt ba loại cập nhật

| Loại cập nhật | Cần xác định | Không được suy ra |
|---|---|---|
| Cập nhật sổ địa chỉ của khách | Giá trị mặc định dùng cho giao dịch tương lai | Mọi đơn đang chạy tự đổi theo |
| Sửa địa chỉ giao của một đơn/kiện | Phạm vi hàng chưa khóa, vùng phục vụ, phí và lịch | Sửa địa chỉ thanh toán hoặc các kiện đã bàn giao |
| Sửa thông tin liên hệ nhỏ | Có ảnh hưởng giao nhận, xác minh chủ thể hoặc thông báo không | Mọi sửa tên/số điện thoại đều không cần kiểm soát |

Địa chỉ giao và địa chỉ thanh toán có mục đích riêng. Khách sửa nơi nhận hàng không đồng nghĩa hệ thống được viết lại thông tin của khoản thanh toán đã xử lý. Phải xác định tác động với phương thức thực tế, không đoán rằng hai địa chỉ bắt buộc luôn giống nhau hoặc hoàn toàn độc lập.

### 4.2. Trước chấp nhận: tính lại đủ điều kiện

Một địa chỉ mới có thể:

- Nằm ngoài vùng phục vụ hoặc không hỗ trợ phương thức giao đã chọn.
- Thay đổi kho có khả năng đáp ứng, số kiện, phí và lịch dự kiến.
- Không đủ điều kiện COD, ưu đãi giao hàng hoặc chương trình theo khu vực.
- Thiếu dữ kiện để giao, cần khách hoàn thiện trước khi chấp nhận.

Nếu phí tăng hoặc cam kết giao thay đổi, khách cần thấy tổng và điều kiện mới trước khi tiếp tục. Không giữ lời hứa “giao ngày mai” từ địa chỉ cũ trong khi dùng cước và tuyến của địa chỉ mới.

### 4.3. Sau chấp nhận: yêu cầu đổi phải có kết quả riêng

Một đề nghị đổi địa chỉ có thể được chấp nhận, từ chối hoặc đang xét. Trong trạng thái đang xét, thông tin theo dõi phải phân biệt **địa chỉ hiện đang có hiệu lực** với **địa chỉ khách đề nghị**.

Nếu cửa hàng cho sửa trước mốc khóa đóng gói, kiểm tra mốc khóa phải nằm trong quyết định chấp nhận thay đổi. Không dùng kết quả đọc “chưa khóa” rồi vẫn sửa khi kho đã bàn giao ở khoảng giữa hai bước.

Nếu kiện đã bàn giao, không tự báo “đã đổi địa chỉ” chỉ vì sửa trường trên đơn. Có thể tạo đề nghị chuyển hướng để đơn vị thực hiện xác nhận, hoặc từ chối và giải thích phương án theo chính sách. Kết quả chưa được xác nhận phải giữ là đang yêu cầu, không biến thành cam kết giao tới nơi mới.

Với đơn chia kiện, kết quả cần nói rõ: kiện nào sẽ đi địa chỉ mới, kiện nào vẫn theo địa chỉ cũ, có phí nào thay đổi và khách đã chấp nhận việc nhận nhiều nơi chưa. Nếu chính sách chỉ cho đổi toàn phần chưa giao cùng nhau, một kiện không đủ điều kiện phải làm đề nghị không được chấp nhận theo phạm vi đó, không tự chọn sửa một nửa.

## 5. Thay đổi phương thức trả tiền phải căn cứ khoản thu đang tồn tại

### 5.1. Trước khi khởi tạo thu

Khách có thể chọn lại phương thức trong các lựa chọn đủ điều kiện. Hệ thống phải đánh giá lại những chính sách có liên quan: giới hạn COD, vùng giao, thời hạn giữ, phụ phí hoặc ưu đãi. Nếu chỉ thay lựa chọn và không làm đổi giá, vẫn cần chốt phương thức thực tế trước bước khởi tạo thu.

Việc đổi thẻ được lưu hoặc chọn một ví khác không tự tạo quyền hưởng lại cùng một ưu đãi nhiều lần. Quy tắc dùng ưu đãi phải gắn với giao dịch, khách và phạm vi theo chính sách đã chốt, không chỉ gắn với số lần bấm chọn.

### 5.2. Đang xử lý hoặc chưa rõ kết quả

Mất phản hồi không chứng minh thu tiền đã thất bại. Trước khi cho mở lần thu bằng phương thức mới, cần xác định trạng thái lần cũ hoặc đưa vào quy trình chuyển đổi có kiểm soát.

| Trạng thái lần thu cũ | Kết quả nghiệp vụ cần mô tả |
|---|---|
| Chưa tạo lần thu | Có thể khởi tạo theo lựa chọn mới sau kiểm tra |
| Đã xác nhận thất bại cuối, không có khoản thu | Có thể thử phương thức khác theo điều kiện đơn và giữ hàng còn hiệu lực |
| Đang xử lý/chưa rõ | Theo dõi giao dịch gốc; không coi như thất bại để tạo thu hoặc COD độc lập |
| Được xác nhận hủy/vô hiệu theo cơ chế phương thức | Có thể xét phương thức thay thế theo chính sách và kiểm soát kết quả muộn |
| Đã thu thành công | Không ghi đè thành “chưa trả COD”; xét hoàn/điều chỉnh tiền bằng nghiệp vụ riêng |

Các tên trạng thái cụ thể phụ thuộc hệ thống thanh toán. BA cần mô tả bằng chứng chấp nhận được và người chịu trách nhiệm đối soát, không chỉ đặt tên “FAILED” cho mọi lỗi mạng.

### 5.3. Chuyển trả trước sang COD không được tạo hai nghĩa vụ thu

Giả định cửa hàng cho đổi sang COD chỉ khi xác nhận không có khoản trả trước thành công và không còn lần thu cũ có thể được thực hiện theo cơ chế đã chọn. Khi chấp nhận đổi:

- Đơn vẫn là cùng một giao dịch bán, không tạo đơn mới để tiện xử lý.
- Ghi COD còn phải thu đúng số tiền theo bản có hiệu lực.
- Chặn việc khởi tạo trả trước mới từ liên kết cũ và theo dõi kết quả muộn theo cùng đơn.
- Nếu một khoản thu cũ đến muộn trái với trạng thái kỳ vọng, đưa vào nhánh ngoại lệ đối soát. Không vừa giữ khoản thu vừa để nhân viên giao tiếp tục thu COD như chưa có gì xảy ra.

Nếu đơn đã thu đủ nhưng khách muốn “đổi sang COD”, đó không phải một lựa chọn có thể sửa nhãn. Cần chính sách có cho hoàn tiền và lập nghĩa vụ thu mới hay không, điều kiện giao hàng, phạm vi và sự xác nhận rõ của khách. Nếu không hỗ trợ, từ chối với lý do phù hợp và giữ nguyên khoản đã thu.

Không thay lịch sử một khoản hoàn về đúng phương thức ban đầu bằng một phương thức khách mới chọn trên đơn. Việc có thể hoàn qua kênh khác cần là quy trình riêng được cho phép và kiểm soát, không nằm trong quyền sửa lựa chọn thanh toán thông thường.

## 6. Thiết kế một luồng thay đổi có thể theo dõi tới kết quả

```mermaid
flowchart TD
    A["Khách đề nghị thay đổi trên phiên bản hiện tại"] --> B["Xác định dòng, phần lượng, kiện và lần thu liên quan"]
    B --> C{"Phạm vi còn được phép thay đổi?"}
    C -->|Không| D["Từ chối rõ phạm vi và giữ cam kết có hiệu lực"]
    C -->|Có| E["Kiểm tra lại giá, ưu đãi, tồn và điều kiện giao trả tiền"]
    E --> F{"Có khác biệt cần khách xác nhận?"}
    F -->|Có| G["Hiển thị bản điều chỉnh và chờ chấp nhận"]
    F -->|Không| H["Kiểm tra lại phiên bản và mốc khóa thực hiện"]
    G --> H
    H --> I{"Đủ bằng chứng và nguồn lực để áp dụng?"}
    I -->|Chưa rõ| J["Giữ yêu cầu đang xử lý có chủ sở hữu"]
    I -->|Không| D
    I -->|Có| K["Áp dụng thay đổi và ghi chênh tiền, lượng giữ"]
    K --> L["Thông báo kết quả theo cùng mã yêu cầu"]
    J --> H
```

Đây là sơ đồ nghiệp vụ, không yêu cầu mọi hệ thống dùng cùng kiến trúc. Thứ tự thu phần chênh, giữ nguồn hàng mới và áp dụng có thể khác, nhưng phải thể hiện điểm còn tạm thời và cách phục hồi khi không hoàn tất.

### 6.1. Hồ sơ thay đổi tối thiểu

| Nội dung | Ví dụ giá trị hoặc ý nghĩa |
|---|---|
| Mã đề nghị | CHG-21, gắn đúng khách và đơn |
| Phiên bản gốc | Đơn phiên bản 3; không áp đề nghị của bản 2 lên bản 4 một cách im lặng |
| Phạm vi | Đổi địa chỉ cho hai kiện chưa khóa, không sửa dòng đã giao |
| Nội dung trước/sau | Địa chỉ có hiệu lực và địa chỉ đề nghị; biến thể cũ/mới nếu có |
| Kết quả tính lại | Chênh tiền, thay đổi ưu đãi, giữ hàng và lịch |
| Chấp nhận của khách | Đúng bản tính và điều kiện được hiển thị |
| Trạng thái xử lý | Đề nghị, cần xác nhận, đang thực hiện, thành công hoặc từ chối |
| Bằng chứng cuối | Phiên bản áp dụng, kết quả tiền, phân bổ hàng, thông báo |

Gửi lại CHG-21 với cùng nội dung phải tìm được cùng hồ sơ. Cùng mã nhưng nội dung khác cần kết quả xung đột, không tự sửa đề nghị đang chạy. Hai đề nghị khác nhau cùng dựa trên một phiên bản phải được kiểm tra lại thứ tự và phụ thuộc; không để cả hai cùng thành công bằng cách đè kết quả của nhau.

### 6.2. Kết quả chưa rõ không được trở thành việc bỏ quên

Một yêu cầu đang xử lý cần có đầu mối, dữ kiện để kiểm chứng và điều kiện kết thúc. Nếu thời hạn giữ hoặc chờ xác nhận hết, phải xác định được trạng thái tiền thực tế trước khi đóng theo hướng thành công hay thất bại.

Không tự coi quá thời hạn phản hồi là đã hoàn tiền. Không giải phóng và cộng khả dụng lặp chỉ vì một thông báo hết hạn bị gửi lại. Khi khách muốn tiếp tục mua sau khi giữ hết hạn, phải kiểm tra lại khả năng đáp ứng, không lấy hàng đã được người khác giữ hợp lệ.

## 7. Ví dụ hoàn chỉnh: đổi trước chốt, đổi sau thu và trả một phần

### 7.1. Dữ kiện và chính sách giả định

Cửa hàng Sen bán hai dòng hàng. Mọi giá trong ví dụ đã là giá cần trả cho tiền hàng, không cộng thêm khoản thuế hoặc phí khác ngoài phí giao được nêu.

| Dòng | Hàng | Số lượng | Giá một đơn vị | Trước giảm |
|---|---|---:|---:|---:|
| L1 | Áo xanh cỡ M | 2 | 300.000 đồng | 600.000 đồng |
| L2 | Túi đen | 1 | 400.000 đồng | 400.000 đồng |
| Tổng | | | | 1.000.000 đồng |

Chính sách của bộ ví dụ:

- Trước chấp nhận, mã GIAM100 giảm 100.000 đồng nếu tiền hàng trước giảm đạt 800.000 đồng. Cả hai dòng đủ điều kiện; phân bổ theo tỷ lệ giá trước giảm.
- Phí giao địa chỉ A là 30.000 đồng; địa chỉ B trong vùng hỗ trợ là 50.000 đồng. Đổi địa chỉ không làm đổi điều kiện mã hoặc kho đáp ứng trong ví dụ này.
- Sau chấp nhận, cửa hàng không hỗ trợ thêm/đổi sản phẩm trực tiếp. Cho hủy phần chưa khóa theo quy trình; sau giao chỉ xét trả theo chính sách.
- Cho đề nghị đổi địa chỉ toàn bộ phần chưa giao trước mốc khóa đóng gói nếu khách chấp nhận phí mới. Khi đang xử lý thay đổi này, tạm ngừng chuyển phần đó sang thực hiện.
- Đơn trả trước được thu theo bản đã chấp nhận. Phần phí tăng sau đổi địa chỉ cần được thu bổ sung thành công trước khi áp dụng. Khoản thu chưa rõ phải được đối soát, không tạo thêm lần thu độc lập.
- Khi chấp nhận trả một áo đã giao, giữ nguyên ưu đãi phân bổ cho hàng còn lại, không thu hồi mã. Phí giao đã thực hiện không hoàn trong nhánh này. Các nhánh dưới độc lập, trừ luồng C đã nêu diễn tiến liên tiếp.

### 7.2. Bản tính gốc

| Thành phần | L1 | L2 | Tổng |
|---|---:|---:|---:|
| Tiền hàng trước giảm | 600.000 | 400.000 | 1.000.000 |
| Giảm phân bổ | 60.000 | 40.000 | 100.000 |
| Tiền hàng khách trả | 540.000 | 360.000 | 900.000 |

Tổng trả ở A là **930.000 đồng**. Mỗi áo có tiền thực trả **270.000 đồng**. Số này phải được giữ làm căn cứ khi xét trả một phần, không lấy giá hiện tại hoặc chia đều giảm 100.000 đồng cho ba đơn vị bất kể giá khác nhau.

### 7.3. Nhánh A: bỏ một áo khi còn ở giỏ

Khách giảm L1 từ 2 xuống 1 trước khi chấp nhận. Tiền hàng còn `300.000 + 400.000 = 700.000 đồng`, dưới ngưỡng 800.000. Mã GIAM100 không còn hợp lệ theo chính sách giỏ.

Bản tính mới tại A là **730.000 đồng**, gồm 700.000 tiền hàng và 30.000 phí giao. Phải hiển thị mất ưu đãi và yêu cầu khách xác nhận lại. Không trừ ngay 270.000 khỏi bản cũ để báo 660.000 đồng: đó là đem căn cứ hoàn sau chấp nhận áp cho giỏ mới chưa đạt điều kiện mã.

Nếu chưa có giữ hàng thì không phát sinh giải phóng tồn từ việc sửa giỏ. Nếu phiên có giữ tạm, chỉ nhả đúng một áo thuộc giữ của phiên đó theo quy tắc đã công bố; không đụng giữ của khách khác.

### 7.4. Nhánh B: đổi địa chỉ khi chưa chấp nhận

Giữ nguyên hai áo và một túi; khách chọn B. Tiền hàng sau giảm vẫn là 900.000 đồng; phí tăng lên 50.000. Bản tính mới là **950.000 đồng**.

Điều kiện nghiệm thu là khách thấy và chấp nhận 950.000 cùng lịch giao mới trước khi tạo cam kết. Hệ thống không được thu 930.000 từ bản cũ rồi hiển thị đơn 950.000 mà không giải thích khoản còn thiếu.

### 7.5. Luồng C: đã thu 930.000, đổi địa chỉ rồi trả một áo

Khách đã chấp nhận đơn O-21 tại A và đã thu thành công 930.000 đồng. Hàng chưa khóa đóng gói.

| Mốc | Kết quả hàng/giao | Kết quả tiền | Điều khách được biết |
|---|---|---|---|
| C1: nhận CHG-21 đổi sang B | Xác định toàn bộ phần chưa giao còn được đổi; tạm ngừng chuyển sang thực hiện trong lúc xử lý | Chưa có thu bổ sung | Đã nhận đề nghị, địa chỉ B chưa có hiệu lực |
| C2: khách chấp nhận bản điều chỉnh | Giữ nguyên hàng, kho và ưu đãi; phí giao đề nghị là 50.000 | Chênh cần thu 20.000, tổng mục tiêu 950.000 | Phải trả thêm 20.000 theo đúng điều kiện |
| C3: thu bổ sung thành công, hoàn tất thay đổi | Địa chỉ B và phí mới có hiệu lực, lưu phiên bản mới; mở lại thực hiện | Tổng đã thu 950.000 | Đã đổi thành công cho toàn bộ phần được nêu |
| C4: giao đủ theo B | Hai áo và một túi đã giao | Chưa có hoàn | Tiền không tự thay đổi chỉ vì xác nhận giao |
| C5: chấp nhận trả một áo | Ghi yêu cầu trả 1/2 áo, không sửa lịch sử hai áo đã giao | Quyền được hoàn 270.000, chưa coi đã hoàn | Đã duyệt, còn chờ kết quả thực hiện tiền |
| C6: hoàn thành hoàn tiền | Một áo đã trả theo kết quả xử lý; áo còn lại và túi vẫn được giữ | Hoàn 270.000 một lần; khách thực chi 680.000 | Đã hoàn đúng khoản cho đúng yêu cầu |

Đối soát cuối: **270.000 tiền áo giữ lại + 360.000 tiền túi + 50.000 phí giao = 680.000 đồng**, bằng `950.000 − 270.000`.

Bốn lựa chọn thiết kế:

1. **Phiên bản đơn tách khỏi đề nghị:** khách và nhân viên biết A vẫn có hiệu lực ở C1, không giao theo B khi chưa chấp nhận xong.
2. **Phần chênh có giao dịch riêng liên kết O-21/CHG-21:** giải thích được vì sao có khoản thu 20.000 nhưng không có một đơn mua mới.
3. **Tạm khóa chuyển sang thực hiện trong quá trình đổi:** tránh kho bàn giao tới A trong lúc khoản phí cho B đang được xử lý.
4. **Hoàn dựa trên tiền dòng đã chốt:** trả một áo không làm mất mã của áo/túi giữ lại vì chính sách sau bán của ví dụ đã quy định như vậy.

Các ngoại lệ cần có kết quả rõ:

- Thu bổ sung thất bại cuối, không có tiền mới: từ chối đề nghị; giữ A và bản phí cũ, mở lại thực hiện theo lựa chọn mà khách đã được thông báo. Không để trạng thái “đổi thành công” trong lịch sử.
- Thu bổ sung chưa rõ: giữ đề nghị đang xử lý và tạm ngừng thực hiện trong phạm vi đã công bố; đầu mối đối soát giải quyết theo cùng giao dịch 20.000. Không tạo 20.000 mới khi khách bấm lại.
- Đã thu 20.000 nhưng áp dụng thất bại không thể khắc phục: ghi nhận khoản tiền đã thu, nghĩa vụ hoàn 20.000 và kết quả không đổi địa chỉ; xử lý tới kết quả, không âm thầm mở giao đi A trong khi khách đang tin sẽ nhận ở B.
- Kho đã khóa trước khi đề nghị được chấp nhận: từ chối theo mốc khóa hoặc đưa sang quy trình yêu cầu chuyển hướng; không hứa đổi xong bằng thao tác sửa địa chỉ trên đơn.
- Cùng CHG-21 gửi lại sau C3: trả bản đã thành công, không thu thêm 20.000 và không tạo phiên bản điều chỉnh lặp.

## 8. Tiêu chí nghiệm thu tại các điểm thay đổi

### AC1 — Sửa giỏ làm mất quyền dùng mã

**Given** giỏ gốc ở mục 7 còn chưa được chấp nhận, **When** khách bỏ một áo, **Then** bản tính mới tại A là 730.000 đồng, mã GIAM100 không áp dụng và bản tính 930.000 cũ không còn được dùng để chấp nhận giỏ đã sửa.

### AC2 — Hai khách cùng đổi sang biến thể cuối

**Given** biến thể L còn đúng một đơn vị có thể giữ và hai yêu cầu đổi độc lập cùng muốn lấy nó, **When** hệ thống quyết định giữ, **Then** tối đa một yêu cầu nhận quyền giữ hợp lệ. Yêu cầu thua có kết quả rõ về hàng cũ và tiền, không bị báo đổi thành công rồi thiếu hàng ở phía sau.

### AC3 — Sửa địa chỉ trong lúc kho khóa

**Given** khách gửi đề nghị đổi B nhưng chưa được chấp nhận, **When** phần hàng đã chạm mốc khóa theo chính sách, **Then** hệ thống không áp đổi trực tiếp bằng quyết định dựa trên trạng thái cũ. Khách nhận kết quả từ chối hoặc đang yêu cầu chuyển hướng đúng với quy trình thực tế.

### AC4 — Phí tăng cần được xác nhận

**Given** hai áo và một túi chưa chốt ở A, **When** khách chọn B, **Then** tổng mới là 950.000 đồng và phải được chấp nhận. Không dùng sự chấp nhận tổng 930.000 để tự động thu thêm.

### AC5 — Không đổi sang COD khi trả trước chưa rõ

**Given** lần thu trả trước của O-21 đang chưa rõ kết quả, **When** khách yêu cầu COD, **Then** không tạo nghĩa vụ COD độc lập trong khi lần cũ vẫn có thể thu. Yêu cầu được theo dõi và giải quyết dựa trên bằng chứng, không bị gán “thất bại” chỉ do mất phản hồi.

### AC6 — Yêu cầu đổi gửi lại không tăng tiền

**Given** CHG-21 đã thu bổ sung 20.000 và áp dụng thành công, **When** khách gửi lại cùng mã/cùng nội dung, **Then** trả cùng kết quả và tổng đã thu vẫn là 950.000. Cùng mã nhưng đổi địa chỉ sang C phải được phát hiện xung đột, không âm thầm sửa CHG-21.

### AC7 — Không sửa phần đã bàn giao trong đơn chia kiện

**Given** kiện L1 đã bàn giao còn L2 chưa khóa, **When** khách đề nghị đổi địa chỉ cả đơn, **Then** áp chính sách phạm vi đã công bố. Nếu chỉ hỗ trợ đổi phần chưa khóa, khách phải thấy và chấp nhận L1 vẫn tới địa chỉ cũ; không tự báo toàn đơn đã đổi.

### AC8 — Hoàn một phần không sửa lịch sử đặt hàng

**Given** luồng C đã giao hai áo và một túi, **When** trả một áo được chấp nhận, **Then** giữ dữ kiện hai áo từng được đặt/giao, ghi riêng lượng trả và quyền hoàn 270.000. Yêu cầu hoàn gửi lại không tạo lần hoàn mới; yêu cầu mới cho áo còn lại phải kiểm tra lượng và tiền đã dành cho các yêu cầu đang xử lý.

## Lỗi thường gặp và cách sửa

| Cách mô tả sai | Hệ quả | Cách sửa |
|---|---|---|
| “Chưa giao thì được sửa mọi trường” | Ghi đè giá đã chấp nhận, bỏ qua tiền đã thu hoặc hàng đang khóa | Tách bằng chứng hàng, tiền và phạm vi điều chỉnh |
| Đổi biến thể chỉ cập nhật tên | Giữ kho cho M nhưng giao L, hoặc bán quá chiếc cuối | Kiểm tra chào bán/biến thể và chuyển lượng giữ có kết quả rõ |
| Sửa địa chỉ mặc định thì sửa mọi đơn | Lịch sử và các kiện đang vận chuyển bị thay ngoài ý định khách | Tách sổ địa chỉ khỏi đề nghị đổi đơn/kiện |
| Địa chỉ mới chỉ cần hợp lệ cú pháp | Nhận đơn ngoài vùng, sai cước hoặc hứa lịch không thực hiện được | Kiểm tra phục vụ, phương thức, phí, ưu đãi và lịch liên quan |
| Timeout là thu thất bại, cho chọn COD ngay | Trả trước đến muộn cộng thêm thu khi giao | Đối soát cùng lần thu và kiểm soát một nghĩa vụ thu có hiệu lực |
| Giảm số lượng đặt để thể hiện trả | Mất lịch sử và có thể hoàn vượt phần khách đã mua | Ghi riêng đặt, giao, hủy, trả và tiền từng phần |
| Cùng mã sửa nhưng nội dung mới được phép đè | Một đề nghị đã thu tiền bị đổi phạm vi không có chấp nhận | Cùng mã/cùng nội dung là gửi lại; khác nội dung là xung đột |
| Thu thêm thành công là sửa đơn chắc chắn thành công | Tiền đã thu nhưng địa chỉ/hàng vẫn cũ, khách không biết | Liên kết tác động tiền với kết quả thay đổi, có nhánh phục hồi và nghĩa vụ hoàn |

## Bài thực hành

### Bài 1 — Phân biệt sửa giỏ với trả hàng

Dùng dữ kiện và chính sách mục 7. Hai ca độc lập:

- Ca A: khách bỏ một áo khi còn giỏ, địa chỉ A.
- Ca B: khách đã trả 930.000, nhận đủ ở A, sau đó trả một áo và yêu cầu đã được chấp nhận; phí giao không hoàn, không thu hồi ưu đãi sau bán.

Tính tổng khách phải trả trong ca A, số hoàn và thực chi còn lại trong ca B. Giải thích vì sao hai kết quả không thể dùng chung phép trừ “một áo”.

### Bài 2 — Đổi địa chỉ sau khi thu tiền

Một đơn đã thu 620.000 đồng gồm 600.000 tiền hàng và 20.000 phí giao. Địa chỉ mới đủ điều kiện nhưng phí là 45.000 đồng; hàng chưa khóa. Chính sách cho đổi nếu khách chấp nhận và trả đủ phần tăng, không có ưu đãi hoặc khoản khác thay đổi.

Lập bốn kết quả cho: chưa xác nhận; khách chấp nhận nhưng thu bổ sung thất bại cuối và không phát sinh tiền; thu bổ sung thành công rồi áp đổi thành công; mất phản hồi của lần thu bổ sung. Mỗi kết quả phải nêu địa chỉ có hiệu lực, khoản tiền và tình trạng yêu cầu. Không tự giả định mất phản hồi nghĩa là không có thu.

### Bài 3 — Sửa một phần khi đơn đã chia kiện

Đơn O-38 có L1 một áo thực trả 200.000 đồng trong kiện K1 đã bàn giao đi địa chỉ A; L2 hai bình trong kiện K2 chưa khóa, giá thực trả 180.000 đồng/bình. Phí K1 là 20.000 đồng và phí K2 là 20.000 đồng. Đã thu đủ 600.000 đồng, gồm 560.000 tiền hàng và 40.000 phí giao. Chính sách không cho đổi K1; cho đề nghị đổi K2 sang B nếu khách xác nhận nhận hai nơi và phí K2 mới là 35.000 đồng. Không có giá hoặc ưu đãi khác thay đổi.

Đối soát số tiền đã thu từ giá từng dòng và phí, rồi mô tả phạm vi được đổi và phần chênh phí. Viết hai tiêu chí nghiệm thu cho yêu cầu đổi toàn đơn và cho yêu cầu đổi riêng K2. Nêu vì sao việc khách đã đồng ý trả thêm phí không tự tạo quyền chuyển hướng K1.

### Bài 4 — Thiết kế thay đổi đồng thời hàng và phương thức trả

Đơn O-46 có một áo M giá 400.000 đồng, không giảm giá, phí giao tới A là 20.000 đồng. Một áo M đang được giữ hợp lệ cho đơn; thời hạn giữ chưa hết trong toàn bộ diễn tiến dưới đây, hàng chưa khóa đóng gói. Lần trả trước P-46 trị giá 420.000 đồng đang chưa rõ kết quả. Khách gửi CHG-46 đề nghị đổi sang áo L cùng giá và chuyển sang COD, giữ nguyên địa chỉ A.

Chính sách của ca: hai thay đổi phải được chấp nhận cùng nhau; chỉ bắt đầu giữ L sau khi xác nhận lần trả trước cũ đã hủy cuối và không còn có thể thu. Khi đó vẫn phải giữ được L trước khi nhả M. Nếu một điều kiện không đạt thì giữ nguyên bản gốc; không tạo thu COD hoặc giải phóng M chỉ vì đã nhận đề nghị. Chưa có giữ chỗ nào cho L của khách này.

Khi CHG-46 đang chờ xác minh tiền, khách K khác giữ hợp lệ chiếc L cuối. Sau đó P-46 được xác nhận đã thu thành công 420.000 đồng; khách ban đầu gửi lại CHG-46 với nội dung không đổi. Không có yêu cầu hủy đơn hoặc hoàn tiền nào khác trong ca.

Lập bảng tại ba điểm: nhận đề nghị, K giữ chiếc L cuối, xác nhận P-46 thành công rồi nhận yêu cầu lặp. Mỗi dòng nêu biến thể/giữ hàng có hiệu lực, địa chỉ, tiền đã xác nhận, nghĩa vụ COD và trạng thái thay đổi. Viết ba tiêu chí nghiệm thu bảo vệ chiếc L của K, tránh thu hai lần và tránh báo đổi thành công khi chỉ một điều kiện được đáp ứng. Không coi việc khách muốn COD là một yêu cầu hủy giao dịch đã thu.

<details>
<summary>Gợi ý tự đối chiếu bài thực hành</summary>

**Bài 1.** Ca A còn giỏ nên phải kiểm tra lại quyền dùng mã: tiền hàng 700.000 dưới ngưỡng, tổng 730.000. Ca B là trả sau chấp nhận, dùng phân bổ cũ và chính sách không thu hồi mã: hoàn 270.000, thực chi còn 660.000 = 270.000 áo giữ lại + 360.000 túi + 30.000 phí. Một ca thay bộ điều kiện trước mua; ca kia thực hiện quyền trả trên bản đã chốt nên không được tự trộn chính sách.

**Bài 2.** Phần cần thu thêm là `45.000 − 20.000 = 25.000 đồng`; tổng sau đổi thành công là 645.000. Khi chưa xác nhận, địa chỉ cũ còn hiệu lực, đã thu 620.000, đề nghị chưa áp. Nếu khách chấp nhận nhưng lần bổ sung thất bại cuối và chắc chắn chưa phát sinh tiền, đề nghị không thành công, giữ bản cũ và kết quả 620.000 theo chính sách được thông báo. Khi thu 25.000 và áp đổi thành công, địa chỉ mới có hiệu lực, tổng thu 645.000. Khi mất phản hồi, chưa thể kết luận đã thu 25.000 hay chưa; theo dõi cùng lần thu, giữ đề nghị đang xử lý và xử lý khóa thực hiện theo quy trình, không tạo khoản 25.000 thứ hai.

**Bài 3.** Tiền hàng là 200.000 + 2 × 180.000 = 560.000; cộng phí 40.000 đúng số đã thu 600.000. Phạm vi được đề nghị đổi chỉ là K2; chênh phí 15.000, tổng mục tiêu 615.000 nếu mọi điều kiện đổi được chấp nhận. Tiêu chí thứ nhất: đề nghị đổi toàn đơn không được báo thành công toàn bộ vì K1 đã bàn giao. Tiêu chí thứ hai: đổi riêng K2 chỉ có hiệu lực khi khách đã xác nhận nhận K1 ở A/K2 ở B, chấp nhận phần phí tăng và hoàn tất điều kiện tiền; K1 vẫn giữ địa chỉ lịch sử. Đồng ý phần chênh tiền chỉ giải quyết điều kiện tài chính của K2, không chứng minh K1 có thể được chuyển hướng hoặc đã được đơn vị vận chuyển xác nhận chuyển hướng.

**Bài 4.** Tổng gốc là `400.000 + 20.000 = 420.000 đồng`. Chính sách yêu cầu đồng thời đủ điều kiện tiền và hàng, không cho áp một nửa đề nghị:

| Điểm quan sát | Hàng và địa chỉ có hiệu lực | Tiền và nghĩa vụ thu | Kết quả CHG-46 |
|---|---|---|---|
| Nhận đề nghị, P-46 chưa rõ | M vẫn giữ cho O-46; địa chỉ A; chưa giữ L | Chưa có kết quả thu cuối của 420.000; không khẳng định đã thu hoặc thất bại; COD bằng 0 | Chờ xác minh, chưa có thay đổi có hiệu lực |
| K giữ chiếc L cuối | M vẫn giữ cho O-46; chiếc L thuộc giữ hợp lệ của K; địa chỉ A | P-46 vẫn chưa rõ theo diễn tiến; COD bằng 0 | Không thể cam kết đổi sang L; ghi điều kiện hàng không đạt, tiếp tục xác minh P-46 |
| P-46 thành công, CHG-46 được gửi lại | O-46 vẫn là M tại A; không lấy L của K, không nhả M vì một đề nghị bị từ chối | Đã thu 420.000 đúng một lần; COD bằng 0; ca này chưa phát sinh nghĩa vụ hoàn | Từ chối gói thay đổi theo điều kiện đã công bố; lần gửi lại trả cùng kết quả, không xử lý như mua mới |

Ba tiêu chí có thể viết: (1) **Given** L cuối đang được K giữ hợp lệ, **When** xét CHG-46, **Then** không chuyển giữ đó cho O-46 hoặc báo O-46 đã đổi L. (2) **Given** P-46 đã thu 420.000, **When** kết quả thu hoặc CHG-46 được gửi lại, **Then** tổng thu vẫn 420.000 và không sinh nghĩa vụ COD 420.000. (3) **Given** chính sách đổi hai điều kiện cùng nhau, **When** lần thu cũ không bị hủy và L không còn khả dụng, **Then** giữ bản M/A, báo đề nghị bị từ chối và không nhả giữ M do đề nghị này. Việc chuyển sang COD không đạt điều kiện không tự hủy O-46 hoặc tự tạo khoản hoàn; hủy/hoàn cần một yêu cầu và căn cứ riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phần đơn chưa khóa có thể được sửa nhưng vẫn cần kiểm tra ưu đãi của toàn đơn?
2. Địa chỉ đề nghị và địa chỉ có hiệu lực phải được thể hiện khác nhau thế nào khi đang chờ thu bổ sung?
3. Vì sao một bản đọc trạng thái “chưa bàn giao” trước đó không đủ để chấp nhận thay đổi ở thời điểm hiện tại?
4. Khi khách chọn phương thức mới, điều gì phân biệt việc đổi lựa chọn trước thu với việc xử lý một khoản đã thu thành công?
5. Vì sao phải phân biệt gửi lại cùng mã/cùng nội dung với hai đề nghị khác mã cùng dựa trên một phiên bản đơn?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Phạm vi sửa nhỏ không loại bỏ phụ thuộc toàn đơn.** Hủy hoặc đổi một dòng có thể làm mất ngưỡng mã hay thay cách phân bổ phí. Phải đánh giá phần chịu ảnh hưởng theo chính sách điều chỉnh đã chấp nhận, không tự áp lại chính sách giỏ mới cho đơn cũ.
2. **Địa chỉ đề nghị là mục tiêu chưa được cam kết; địa chỉ có hiệu lực vẫn là bản đang áp dụng.** Hiển thị rõ đang chờ điều kiện tiền và tạm khóa thực hiện theo quy trình đã công bố; chỉ báo đổi thành công khi đủ bằng chứng áp dụng. Không để kho suy địa chỉ cần dùng từ một trường chưa phân biệt hai vai trò này.
3. **Trạng thái có thể đổi giữa lúc kiểm tra và quyết định.** Kho có thể khóa hoặc bàn giao sau lần đọc cũ. Quyết định thay đổi phải kiểm chứng lại mốc khóa cùng phiên bản/phạm vi liên quan, hoặc đưa sang quy trình chuyển hướng nếu không còn đủ điều kiện sửa trực tiếp.
4. **Trước thu, đang chọn cách thực hiện một nghĩa vụ chưa hoàn tất; sau thu, đã có lịch sử tiền không thể viết lại bằng nhãn lựa chọn.** Cần theo dõi khoản đã thu, chính sách hoàn/điều chỉnh và nghĩa vụ còn phải thu. Không đổi một khoản trả trước thành COD chưa trả chỉ vì khách chọn phương thức khác.
5. **Gửi lại là tiếp tục cùng đề nghị; hai mã khác nhau có thể là hai thay đổi cạnh tranh.** Trường hợp đầu không được lặp tác động. Trường hợp sau vẫn phải kiểm tra phiên bản, thứ tự và phụ thuộc; hai mã riêng không bảo đảm cả hai cùng được áp lên bản gốc rồi ghi đè nhau.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại thay đổi xác định rõ đang sửa giỏ, phiên chốt, đơn, phần lượng hay kiện giao.
- [ ] Quyết định cho sửa dựa trên ba chiều cam kết, hàng và tiền, không chỉ nhãn trạng thái tổng.
- [ ] Bảng trước/sau có giá, ưu đãi, phí, lịch và tổng phải trả của đúng phạm vi bị ảnh hưởng.
- [ ] Thay đổi làm mất điều kiện mã trước chấp nhận được phân biệt với chính sách hủy/trả sau chấp nhận.
- [ ] Chuyển giữ sang biến thể cuối không bán vượt tồn; thất bại có kết quả rõ cho giữ hàng cũ.
- [ ] Địa chỉ mặc định, địa chỉ đề nghị và địa chỉ có hiệu lực của từng kiện không bị đánh đồng.
- [ ] Mốc khóa và phiên bản được kiểm chứng khi chấp nhận; kiện đã bàn giao không bị sửa trực tiếp bằng trạng thái cũ.
- [ ] Kết quả thu chưa rõ được đối soát theo giao dịch gốc; không tạo thu mới hoặc COD độc lập chỉ do mất phản hồi.
- [ ] Cùng mã/cùng nội dung không lặp thu, giữ, nhả hoặc hoàn; khác nội dung có kết quả xung đột.
- [ ] Tiền bổ sung và kết quả áp thay đổi có liên kết; thu được nhưng áp thất bại có nghĩa vụ xử lý tới kết quả.
- [ ] Lượng đặt/giao gốc được bảo toàn; quyền hủy/trả/hoàn xét cả phần đã xử lý và đang được dành cho yêu cầu khác.

## 9. Ghi nhớ khi bàn giao yêu cầu

Với mỗi thay đổi, bộ mô tả cần nói được **đang sửa cái gì, còn quyền sửa không, tác động gì và bằng chứng nào cho thấy đã áp thành công**. Nên kèm bảng trước/sau, bản tính đúng phạm vi và tiêu chí cho kết quả muộn hoặc yêu cầu gửi lại.

Giỏ hàng, đơn, địa chỉ, lần thu và kiện giao không có cùng một điểm khóa. Giữ các đối tượng này liên kết bằng mã và phiên bản giúp khách được thay đổi trong phạm vi thực sự còn cho phép, đồng thời bảo vệ giá đã chốt, phần hàng được giữ và số tiền còn có thể thu hoặc hoàn.

## Tài liệu tham khảo

1. [Shopify Help Center — Editing orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders). Tra cứu điều chỉnh sản phẩm, số lượng và phí giao, cùng xử lý phần cần thu thêm hoặc hoàn lại; đây là khả năng của một nền tảng, không phải quyền sửa mặc định cho mọi cửa hàng.
2. [Stripe — How Payment Intents and Setup Intents work](https://docs.stripe.com/payments/paymentintents/lifecycle). Đối chiếu các trạng thái xử lý, thành công và hủy của lần thanh toán để đặt điều kiện đổi phương thức; không suy mất phản hồi mạng là thất bại cuối.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu nguyên tắc gửi lại an toàn và đối chiếu nội dung theo khóa yêu cầu; cơ chế kỹ thuật cần kết hợp quy tắc phiên bản và định danh nghiệp vụ của đề nghị thay đổi.
