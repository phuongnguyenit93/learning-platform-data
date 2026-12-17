# Xử lý hàng ngừng bán khi đang nằm trong giỏ hoặc đơn chưa hoàn tất

> **Trọng tâm:** Phân xử quyền tiếp tục mua và thực hiện từng dòng khi sản phẩm ngừng bán, thay vì xóa giỏ hoặc hủy cả đơn. **Nguyên tắc cốt lõi:** Tách quyền nhận đơn mới, cam kết đã chấp nhận, quyền giao hàng và nghĩa vụ tiền; quyết định dựa trên phạm vi chặn, thứ tự hiệu lực và phần số lượng thực sự bị ảnh hưởng.

## Mục tiêu học tập

- Phân biệt ngừng nhận đơn mới với cấm tiếp tục thực hiện giao dịch.
- Xác định thời điểm kiểm tra lại quyền mua ở giỏ, lúc tạo đơn, lúc xác nhận tiền và trước khi giao.
- Thiết kế kết quả nhất quán khi trạng thái sản phẩm thay đổi cùng lúc giữ tồn hoặc thanh toán.
- Tính lại giỏ trước khi khách chấp nhận và tính phần phải hoàn của đơn đã xác nhận.
- Viết tiêu chí nghiệm thu cho chiếc cuối, yêu cầu gửi lại, tiền đến muộn và đơn chỉ bị ảnh hưởng một phần.

## 1. Vấn đề cần giải quyết

Một sản phẩm bị ngừng bán không có nghĩa mọi giao dịch liên quan phải bị xóa. Hàng có thể đang ở giỏ của khách, trong lượt thanh toán, trong đơn chờ tiền về hoặc trong đơn đã trả tiền nhưng chưa giao. Mỗi vị trí gắn với một mức cam kết khác nhau.

Ví dụ, cửa hàng dừng nhận mua mẫu bình giữ nhiệt cũ để chuyển sang mẫu mới. Khách đã thanh toán trước thời điểm dừng vẫn có thể được giao hàng. Ngược lại, nếu chính lô hàng đó bị chặn vì không được phép giao tiếp, việc khách đã trả tiền không đủ để tiếp tục giao. Phân tích nghiệp vụ phải phân biệt hai tình huống thay vì dùng một cờ `active = false` cho tất cả.

Bài học thuộc chương **Điều kiện mở bán** của nghiệp vụ thương mại điện tử. Phạm vi là quyết định có tiếp tục mua, giữ hàng, thu tiền, giao hàng hoặc hoàn tiền cho **từng dòng giỏ hàng và từng dòng đơn**. Các chính sách dưới đây là thiết kế minh họa cho một cửa hàng, không phải quy định áp dụng chung cho mọi doanh nghiệp.

## 2. Ba câu hỏi trước khi chọn cách xử lý

### 2.1. Ngừng bán cái gì?

Đối tượng bị chặn phải có phạm vi rõ. Một lệnh ngừng bán có thể nhắm vào toàn bộ sản phẩm, một biến thể, một lô, một nhà bán, một kênh hoặc một vùng giao hàng.

| Phạm vi | Ví dụ | Hệ quả cần phân biệt |
|---|---|---|
| Sản phẩm | Dừng kinh doanh toàn bộ mẫu bình A | Tất cả biến thể bị chặn theo chính sách đã chọn |
| Biến thể | Chỉ dừng bình A màu đỏ, dung tích 500 ml | Không làm màu xanh mất quyền mua |
| Lô tồn kho | Chặn lô L17 của bình A | Chỉ giữ/giao từ lô khác nếu quy trình cho phép và còn hàng |
| Nhà bán hoặc chào bán | Nhà bán S1 ngừng cung cấp bình A | Không tự chuyển đơn sang S2 vì có thể khác giá, bảo hành và bên chịu trách nhiệm |
| Kênh hoặc thị trường | Dừng nhận đơn trên ứng dụng tại khu vực Z | Không suy ra mọi đơn trên website đều bị hủy |

Nếu đơn chưa gán lô mà lệnh chặn chỉ áp dụng cho một lô, phải kiểm tra khả năng lấy hàng từ lô hợp lệ. Không đánh đồng “chưa biết lô” với “chắc chắn an toàn để giao”.

### 2.2. Vì sao ngừng bán?

Một cách phân loại đủ dùng cho phân tích là:

| Loại quyết định | Ý nghĩa nghiệp vụ | Chính sách minh họa |
|---|---|---|
| Ẩn khỏi danh mục | Không quảng bá hoặc không xuất hiện trong tìm kiếm | Chưa đủ cơ sở để kết luận đường dẫn trực tiếp hay giỏ cũ bị chặn |
| Ngừng nhận đơn mới | Không nhận thêm cam kết mua từ thời điểm hiệu lực | Có thể tiếp tục thực hiện các dòng đã được chấp nhận trước đó |
| Tạm dừng để kiểm tra | Chưa có kết luận cuối cùng | Chặn đơn mới; các dòng chưa giao được giữ ở trạng thái chờ quyết định có hạn |
| Chặn thực hiện/giao hàng | Không được tiếp tục giao phần hàng thuộc phạm vi chặn | Dừng xử lý phần chưa giao và giải quyết tiền tương ứng |

Tên nội bộ như “discontinued”, “disabled” hay “unpublished” không tự tạo ra chính sách. BA cần chốt ý nghĩa với người phụ trách kinh doanh và vận hành. Một thao tác ẩn danh mục không nên vô tình trở thành thao tác hủy hàng nghìn đơn.

### 2.3. Cửa hàng đã cam kết đến đâu?

Giỏ hàng thường chỉ lưu ý định mua. Tạo một lượt thanh toán chưa chắc đã là chấp nhận đơn; giữ tồn cũng chưa chắc là chấp nhận đơn. Cửa hàng phải quy định một **mốc chấp nhận** rõ ràng.

Trong tình huống xuyên suốt bài này, cửa hàng chọn:

1. Giỏ hàng không giữ tồn và không bảo đảm quyền mua.
2. Khi khách xác nhận đặt hàng, hệ thống kiểm tra điều kiện bán và khả năng giữ tồn.
3. Chỉ khi cả hai thành công, dòng đơn được ghi nhận `ACCEPTED`. Mốc `accepted_at` và phiên bản điều kiện bán được lưu cùng dòng.
4. Dòng đã được chấp nhận trước khi **ngừng nhận đơn mới** được tiếp tục, nếu giữ tồn còn hiệu lực và không có lệnh chặn giao hàng.
5. Nếu giữ tồn hết hạn, quyền tiếp tục theo mốc cũ cũng hết. Muốn mua lại phải qua điều kiện hiện hành.

Đây là một lựa chọn thiết kế, không phải định nghĩa bắt buộc của “đặt hàng”. Nếu doanh nghiệp chỉ chấp nhận khi tiền đã được xác nhận, ma trận xử lý phải đổi theo mốc đó.

## 3. Mô hình thông tin tối thiểu

### 3.1. Quyết định ngừng bán

Một quyết định nên lưu đủ dữ kiện để áp dụng và giải thích được kết quả:

| Dữ kiện | Mục đích |
|---|---|
| Mã quyết định và phiên bản | Truy ra chính sách đã áp dụng, tránh thông báo cũ ghi đè quyết định mới |
| Đối tượng/phạm vi | Sản phẩm, biến thể, lô, nhà bán, kênh, thị trường |
| Loại chặn | Chặn đơn mới, tạm dừng, hay chặn cả việc giao phần chưa giao |
| Thời điểm có hiệu lực | Phân biệt giao dịch trước và sau mốc chặn |
| Mã lý do nội bộ và lý do hiển thị | Giải thích phù hợp cho vận hành và khách hàng |
| Cách xử lý dòng hiện hữu | Tiếp tục, chờ quyết định, hủy phần chưa giao hoặc chuyển xử lý ngoại lệ |
| Người/phân quyền phê duyệt | Ai được áp dụng, dỡ bỏ và quyết định ngoại lệ |
| Hạn xử lý nếu tạm dừng | Không để đơn và tiền của khách bị treo vô thời hạn |

Mốc do máy chủ có thẩm quyền ghi nhận dùng để phân xử. Đồng hồ trên điện thoại của khách không quyết định quyền mua. Với hai thao tác xảy ra sát nhau, cần một thứ tự xử lý đáng tin cậy, chẳng hạn phiên bản điều kiện được kiểm tra tại thời điểm chấp nhận dòng đơn, thay vì chỉ so hai chuỗi thời gian từ các máy khác nhau.

### 3.2. Dữ liệu ở dòng giỏ và dòng đơn

Dòng giỏ cần mã chào bán/biến thể, số lượng, giá lần nhìn thấy gần nhất và kết quả kiểm tra quyền mua mới nhất. “Giá lần nhìn thấy” chỉ phục vụ giải thích thay đổi, không biến giỏ cũ thành cam kết giá hoặc quyền mua vĩnh viễn.

Dòng đơn đã được chấp nhận cần lưu ảnh chụp giao dịch:

- Mã hàng, biến thể, người bán và phạm vi giao hàng của đơn.
- Số lượng đặt, giữ, đã giao, đã hủy và đã hoàn trả.
- Giá và các khoản giảm đã phân bổ cho dòng tại lúc xác nhận.
- Tiền thực thu phân bổ cho dòng và lịch sử hoàn tiền đã thành công/đang chờ.
- `accepted_at`, phiên bản điều kiện bán đã dùng và mã giữ tồn có thời hạn.
- Lý do chặn mới, quyết định xử lý và mã thao tác hủy/hoàn liên quan.

Không lấy giá hoặc trạng thái hiện tại trong danh mục để thay cho ảnh chụp giao dịch cũ. “Sản phẩm hiện không bán” và “dòng đơn lúc đặt không hợp lệ” là hai kết luận khác nhau.

## 4. Ma trận xử lý theo vị trí của hàng

Ma trận sau áp dụng theo mốc chấp nhận và chính sách minh họa ở mục 2.3. “Tiếp tục” luôn có điều kiện không xuất hiện một lệnh chặn nghiêm ngặt hơn.

| Vị trí của dòng | Ngừng nhận đơn mới | Chặn thực hiện/giao hàng |
|---|---|---|
| Đang ở giỏ, chưa tạo đơn được chấp nhận | Đánh dấu không thể mua; không đưa dòng đó vào đặt hàng mới | Chặn mua và hiển thị lý do phù hợp |
| Đang mở trang thanh toán nhưng chưa chấp nhận dòng | Kiểm tra lại; không chấp nhận dựa trên trang đã mở từ trước | Chặn chấp nhận và không phát sinh yêu cầu thu tiền mới cho dòng bị chặn |
| Đã chấp nhận, đang chờ thanh toán, giữ tồn còn hạn | Cho tiếp tục theo mốc đã chấp nhận | Dừng phần chưa giao; vô hiệu hóa khả năng tiếp tục thanh toán trong khả năng kiểm soát |
| Đã chấp nhận nhưng giữ tồn đã hết hạn | Không tự phục hồi theo quyền cũ; kiểm tra lại như yêu cầu mới | Không giữ hoặc thu tiền mới |
| Đã trả tiền, chưa giao | Tiếp tục thực hiện theo ảnh chụp đơn | Chặn xuất hàng; hủy phần không được giao và giải quyết tiền |
| Đã giao một phần | Giữ nguyên phần đã thực hiện; tiếp tục phần còn lại nếu đủ điều kiện | Chỉ chặn được phần chưa giao; phần đã giao đi theo quy trình xử lý sau giao riêng |
| Đã bàn giao cho đơn vị vận chuyển | Không tự động hủy vận chuyển | Ghi yêu cầu chặn/thu hồi theo khả năng thực tế; theo dõi kết quả, không coi yêu cầu là đã chặn thành công |

Các trạng thái ở trên phải được xác định cho từng dòng hoặc từng phần số lượng. Một đơn có A bị chặn và B vẫn hợp lệ không nên bị gom thành “đơn không hợp lệ” nếu doanh nghiệp cho phép khách giữ B.

## 5. Trải nghiệm giỏ hàng: báo rõ, không làm mất dấu

### 5.1. Khi khách mở lại giỏ

Khi khách xem giỏ, thay số lượng, áp mã giảm hoặc sang thanh toán, cần kiểm tra lại quyền mua. Một sự kiện đẩy về giao diện có thể giúp báo sớm nhưng không thay thế kiểm tra ở máy chủ lúc tạo đơn.

Với dòng đã ngừng nhận đơn mới:

- Giữ dòng ở khu vực “không thể đặt mua” để khách hiểu điều gì xảy ra, hoặc xóa có thông báo rõ theo thiết kế đã thống nhất.
- Không tính dòng bị chặn vào số tiền sắp thanh toán, ngưỡng ưu đãi hoặc số lượng giữ tồn mới.
- Nếu khách chọn “chỉ mua hàng còn hợp lệ”, phải hiển thị giỏ và tổng tiền mới trước khi xác nhận.
- Cho phép bỏ dòng, lưu để xem lại hoặc chọn sản phẩm khác. Không tự chọn biến thể hay nhà bán thay thế rồi thu tiền.

Ví dụ thông báo cho ngừng nhận đơn mới: “Bình A đỏ hiện không nhận đơn mới. Dòng này chưa được đặt. Hai mặt hàng còn lại vẫn có thể mua.” Với quyết định đang kiểm tra, không hứa ngày mở bán lại nếu chưa có dữ kiện.

### 5.2. Không âm thầm đổi tổng tiền

Giỏ cũ có A giá 450.000đ và B giá 300.000đ. Mã giảm 75.000đ áp dụng khi giá trị hàng hợp lệ từ 700.000đ. Nếu A bị chặn trước khi chấp nhận đơn:

| Khoản | Trước kiểm tra lại | Sau khi chỉ chọn B |
|---|---:|---:|
| Hàng hợp lệ | 750.000đ | 300.000đ |
| Giảm theo mã | 75.000đ | 0đ |
| Phí giao minh họa | 0đ | 30.000đ |
| Khách cần xác nhận | 675.000đ | 330.000đ |

Giả định cửa hàng miễn phí giao từ 700.000đ và không có thuế/phụ phí riêng trong ví dụ. Hệ thống phải nêu rằng ưu đãi và phí giao đã thay đổi. Không chỉ bỏ A rồi chuyển thẳng sang thanh toán 330.000đ mà không cho khách nhìn và chấp nhận tổng mới.

Quy tắc tính lại này dành cho **giỏ chưa được xác nhận**. Đơn đã được chấp nhận cần chính sách khác để không tự ý sửa cam kết cũ.

## 6. Đơn chờ thanh toán: giữ quyền có giới hạn

### 6.1. Phân biệt giữ tồn, chấp nhận đơn và thu tiền

Một thiết kế có thể giữ hàng trong 15 phút cho đơn đã được chấp nhận. Dòng A được chấp nhận lúc 09:59:50, hạn giữ 10:14:50; quyết định ngừng nhận đơn mới có hiệu lực sau đó lúc 10:00:00. Theo chính sách bài này, dòng A vẫn được thanh toán trong hạn.

Đổi lại, cửa hàng không cho:

- Tăng số lượng A theo quyền cũ. Phần tăng là nhu cầu mới và phải qua điều kiện hiện hành.
- Thay biến thể bị chặn bằng biến thể khác mà giữ nguyên dấu chấp nhận cũ.
- Gia hạn giữ tồn vô hạn chỉ vì liên kết thanh toán vẫn mở.
- Tạo đơn khác có số lượng tương tự rồi kế thừa mốc chấp nhận của đơn trước.

Nếu khách giảm số lượng, phần giảm được giải phóng một lần; phần còn lại chỉ được tiếp tục nếu chính sách cho phép. Nếu sửa địa chỉ hoặc nhà bán làm thay đổi phạm vi điều kiện bán, cần đánh giá lại phần bị thay đổi thay vì coi mọi chỉnh sửa là vô hại.

### 6.2. Tiền đến sau khi quyền mua hết hiệu lực

Đóng nút thanh toán trên website không bảo đảm không có tiền đến sau đó. Khách có thể đã mở trang của bên thanh toán, đã chuyển khoản hoặc đã gửi yêu cầu trước lúc hết hạn.

Khi nhận kết quả tiền, xử lý theo trạng thái thực tại và sự kiện đã xác minh:

1. Kiểm tra kết quả thuộc đúng giao dịch, đúng đơn, đúng số tiền và chưa xử lý trước đó.
2. Nếu dòng vẫn được chấp nhận, giữ tồn còn hợp lệ và không bị chặn giao, xác nhận thanh toán theo luồng bình thường.
3. Nếu quyền đã hết hoặc dòng đã bị hủy, ghi nhận tiền đã đến nhưng không tự khôi phục đơn hay lấy hàng của khách khác.
4. Áp dụng luồng hoàn/giải phóng khoản giữ tiền phù hợp với loại giao dịch; thông báo trạng thái thực cho khách.
5. Nếu chưa xác định được kết quả thu tiền, để trạng thái đang đối soát. Không coi “chưa nhận callback” là “không thu tiền”.

Với giao dịch mới chỉ giữ hạn mức thanh toán, có thể cần giải phóng khoản giữ thay vì tạo một khoản hoàn. Với tiền đã thu, cần một yêu cầu hoàn. Với thu hộ khi giao, không có tiền đã thu ở thời điểm hủy thì không tạo hoàn tiền ảo. Cách gọi của đơn vị thanh toán có thể khác, nhưng sổ giao dịch phải phản ánh đúng sự kiện tiền.

## 7. Đơn đã trả tiền: xử lý phần bị ảnh hưởng

### 7.1. Ngừng nhận đơn mới không đồng nghĩa hủy đơn đã nhận

Nếu dòng đã được chấp nhận và trả tiền hợp lệ, chỉ việc sản phẩm bị gỡ khỏi danh mục không làm thay đổi giá hoặc tự động tạo hoàn tiền. Kho vẫn được xử lý dòng đó theo chính sách đã chốt. Màn hình vận hành nên tách:

- Trạng thái danh mục hiện tại: không nhận đơn mới.
- Quyết định thực hiện dòng đơn: được tiếp tục theo mốc chấp nhận cũ.

Nếu sản phẩm không còn khả năng cung cấp dù chưa có lệnh chặn giao, đó là ngoại lệ thiếu hàng/cung ứng. Không ghi lý do “khách hủy” để làm đẹp số liệu.

### 7.2. Chặn giao hàng cần đi đến từng phần số lượng

Giả sử một dòng đặt ba chiếc, một chiếc đã giao và hai chiếc chưa giao. Lệnh chặn giao mới không thể làm chiếc đã giao quay về trạng thái chưa giao. Với hai chiếc còn lại, cần xác định đang giữ trong kho, đang soạn, đã đóng gói hay đã bàn giao vận chuyển để chọn hành động có thể thực hiện.

Một yêu cầu hủy phải có kết quả rõ:

- Hủy thành công phần chưa bàn giao: chặn xuất hàng, cập nhật số lượng hủy và giải quyết tiền tương ứng.
- Đã bàn giao nhưng đang yêu cầu chặn vận chuyển: trạng thái chờ kết quả, chưa hứa đã hủy thành công.
- Không chặn được vận chuyển: chuyển sang quy trình sau giao được doanh nghiệp quy định, không ghi nhận tồn đã quay về khi chưa nhận hàng.

Hàng bị chặn theo lô cần được chuyển sang vùng tồn không khả dụng hoặc xử lý tương đương. “Giải phóng giữ tồn” chỉ bỏ quyền giữ của đơn; nó không tự làm lô bị chặn trở thành hàng được phép bán.

### 7.3. Tính hoàn tiền từ giao dịch đã xác nhận

Đơn D có giá đã bao gồm các khoản thu của hàng; bỏ qua phí giao, thuế tách riêng và phụ phí để tập trung phép phân bổ:

| Dòng | Số lượng | Giá hàng | Giảm phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|
| A | 2 | 600.000đ | 60.000đ | 540.000đ |
| B | 1 | 400.000đ | 40.000đ | 360.000đ |
| Tổng | 3 | 1.000.000đ | 100.000đ | 900.000đ |

Chính sách đã công bố của ví dụ: khi cửa hàng buộc hủy hàng vì không thể giao, phần ưu đãi phân bổ của hàng khách giữ lại không bị thu hồi. Giảm giá được phân bổ theo giá trị hàng lúc xác nhận; hai chiếc A cùng giá nên mỗi chiếc thực trả 270.000đ.

- Cả hai A bị hủy trước giao: hoàn 540.000đ; B vẫn có tiền hàng 360.000đ.
- Một A đã giao, một A chưa giao bị hủy: hoàn 270.000đ cho chiếc bị hủy; không hoàn cả dòng 540.000đ.
- Không tính lại B thành 400.000đ chỉ vì đơn còn lại không đạt ngưỡng cũ, trừ khi đó thật sự là chính sách áp dụng đã được thống nhất và thông báo đúng.
- Nếu 270.000đ cho một A đã hoàn thành công, lần xử lý lại cùng yêu cầu không được tạo thêm 270.000đ.

Ở giao dịch thực, cần tách tiền hàng, thuế, phí giao, phụ phí và từng nguồn tiền. Ví dụ này không xác định thay doanh nghiệp việc có hoàn phí giao hay không. Nếu phí giao đã thu 30.000đ, BA phải chốt phí nào được hoàn khi hủy toàn bộ, hủy một phần, đã giao một phần hoặc do lỗi cửa hàng. Không tự chia đều phí giao theo số dòng nếu chưa có quy tắc.

Với tiền hỗn hợp, hoàn về từng nguồn theo quy tắc được chọn. Hoàn tiền thật và khôi phục voucher/quyền ưu đãi là hai việc khác nhau, phải có kết quả riêng. Đơn bị cửa hàng hủy không nên bị ghi như khách đã dùng thêm một lượt mã giảm nếu chính sách quy định trả lại lượt dùng.

## 8. Kiểm soát các cuộc đua thay đổi trạng thái

### 8.1. Ngừng bán cùng lúc với đặt hàng

Không thể chỉ kiểm tra một lần lúc khách mở trang. Cần một điểm quyết định phía máy chủ nơi hệ thống vừa xét quyền mua vừa cam kết số lượng tồn theo một kết quả nhất quán. Cách triển khai kỹ thuật có thể khác, nhưng phải đáp ứng bất biến nghiệp vụ:

> Mỗi dòng chỉ được chấp nhận khi quyền mua hợp lệ tại điểm quyết định và tồn cần thiết được giữ thành công; hệ thống không công bố thành công nếu chỉ một điều kiện đạt.

Nếu giữ tồn thành công nhưng chưa thể chấp nhận dòng vì điều kiện đã bị chặn, phần giữ tạm phải được giải phóng hoặc hết hạn theo luồng có thể theo dõi. Nếu đã bắt đầu yêu cầu thanh toán, phải dừng/đối soát giao dịch đó; không để khách bị thu tiền cho một dòng chưa được chấp nhận mà không có cách giải quyết.

### 8.2. Hai khách tranh chiếc cuối

Biến thể A còn đúng một đơn vị có thể bán. Khách K1 và K2 cùng nhấn đặt hàng; đúng lúc đó có quyết định ngừng nhận đơn mới.

| Thứ tự quyết định được ghi nhận | Kết quả mong đợi |
|---|---|
| K1 được chấp nhận và giữ chiếc cuối trước lệnh ngừng; K2 đến sau | K1 tiếp tục theo quyền cũ; K2 không được chấp nhận |
| Lệnh ngừng có hiệu lực trước cả hai lần quyết định | Cả hai bị từ chối; không ai được cấp giữ tồn mới |
| K1 và K2 đều đến trước lệnh ngừng, nhưng K1 giữ thành công trước | Chỉ K1 được chấp nhận; K2 thiếu tồn, không có giữ tồn âm |
| K1 gửi lại cùng yêu cầu sau lệnh ngừng | Trả kết quả lần đầu nếu đó là cùng thao tác đã thành công; không tạo đơn mới và không giữ thêm hàng |

Kết quả lần đầu được trả lại chỉ cho cùng khách và cùng nội dung yêu cầu đã xác định. Dùng cùng mã yêu cầu nhưng đổi số lượng/giỏ hàng phải bị phát hiện xung đột, không được “mượn” thành công cũ để mua thêm hàng.

### 8.3. Hủy và thanh toán cùng đến

Một dòng chờ thanh toán bị chặn giao đúng lúc xác nhận tiền đến. Không đủ để hai luồng cùng đọc trạng thái “chờ tiền” rồi một luồng ghi “đã hủy”, luồng khác ghi “đã trả tiền, chờ giao”.

Cần kết quả nghiệp vụ cuối cùng không mâu thuẫn:

- Quyết định chặn giao không bị callback thanh toán làm mất hiệu lực.
- Sự kiện tiền đã đến vẫn được ghi nhận dù dòng đã hủy.
- Không giao hàng bị chặn; tiền đã thu được chuyển xử lý hoàn theo chính sách.
- Callback trùng chỉ cập nhật một giao dịch tiền và một nhu cầu hoàn tương ứng.
- Lệnh hoàn trùng không tạo nhiều khoản hoàn vượt nghĩa vụ còn lại.

Không cần buộc mọi hệ thống hoàn tất trong một lần gọi. Có thể có trạng thái trung gian “đã hủy, đang xác minh tiền” hoặc “đã hủy, hoàn tiền đang xử lý”, nhưng giao diện và vận hành phải biết việc nào đã chắc chắn, việc nào chưa.

```mermaid
flowchart TD
    A["Yêu cầu đặt hàng"] --> B{"Đã có kết quả cho cùng mã yêu cầu?"}
    B -->|Có, cùng nội dung| C["Trả lại kết quả đã lưu"]
    B -->|Chưa| D{"Quyền mua hiện hành hợp lệ?"}
    D -->|Không| E["Từ chối dòng và giải thích"]
    D -->|Có| F{"Giữ được số lượng cần thiết?"}
    F -->|Không| G["Không chấp nhận dòng thiếu tồn"]
    F -->|Có| H["Chấp nhận dòng và lưu căn cứ"]
    H --> I{"Xuất hiện chặn giao trước bàn giao?"}
    I -->|Không| J["Tiếp tục thanh toán và thực hiện"]
    I -->|Có| K["Dừng giao phần bị ảnh hưởng"]
    K --> L{"Đã có tiền thực thu?"}
    L -->|Có| M["Hủy và xử lý hoàn theo phần được duyệt"]
    L -->|Chưa rõ| N["Đối soát tiền, không giao"]
    L -->|Không| O["Hủy và đóng khả năng thu mới"]
```

Sơ đồ là các quyết định nghiệp vụ, không yêu cầu một công nghệ giao dịch cụ thể. Nếu chỉ một dòng bị chặn, phải hỏi/chốt lựa chọn tiếp tục phần hợp lệ trước khi thu số tiền khác với số khách đã xác nhận.

## 9. Điểm kiểm tra trong vận hành và giao tiếp

### 9.1. Không chỉ quét đơn một lần

Sau lệnh ngừng bán, một tác vụ rà soát có thể tìm các giỏ/đơn liên quan để báo sớm và cập nhật quyết định. Tuy nhiên, vẫn cần kiểm tra ở các điểm gây cam kết thực:

| Điểm kiểm tra | Quyết định cần bảo vệ |
|---|---|
| Mở giỏ, sửa số lượng, sang thanh toán | Khách thấy đúng khả năng mua và tổng tiền |
| Chấp nhận dòng đơn | Không nhận nhu cầu mới đã bị chặn |
| Nhận kết quả thanh toán | Ghi đúng tiền, không phục hồi dòng đã mất quyền |
| Gia hạn hoặc tái giữ tồn | Không dùng mốc cũ để vượt lệnh chặn |
| Phân bổ kho/soạn hàng/bàn giao | Không giao phần thuộc lệnh chặn thực hiện |
| Hủy và hoàn tiền | Không giải phóng, hủy hoặc hoàn lặp |

Đơn mới có thể xuất hiện trong lúc rà soát. Vì vậy, một danh sách quét sạch tại một thời điểm không thay cho kiểm soát tại điểm chấp nhận và bàn giao.

### 9.2. Thông báo phải khớp sự thật

Với giỏ: nêu mặt hàng nào không thể mua, phần nào còn mua được và tổng tiền thay đổi ra sao.

Với đơn chờ thanh toán được tiếp tục: nêu hạn còn được thanh toán và không hứa tự gia hạn.

Với dòng đã hủy nhưng tiền chưa rõ: nói đang kiểm tra thanh toán; không nói “đã hoàn” khi mới lập yêu cầu. Khi hoàn đang xử lý, nêu số tiền, mã tham chiếu và trạng thái có thật; không tự đặt thời gian tiền về nếu chưa có cam kết của phương thức thanh toán.

Với đơn có phần đã giao: tách rõ phần đã giao, phần bị hủy và phần tiếp tục. Thông báo “đơn đã hủy” cho toàn bộ đơn khi khách vẫn nhận B dễ gây tranh chấp và khiến khách yêu cầu hoàn cả khoản không thuộc phần hủy.

### 9.3. Dỡ lệnh ngừng bán

Mở bán lại tạo điều kiện cho yêu cầu mới; không tự khôi phục đơn đã hủy, không thu tiền lại và không giữ lại tồn cho giỏ cũ. Giỏ còn lưu có thể được đánh giá lại theo giá, tồn và điều kiện mới. Nếu khách muốn mua, cần một lần xác nhận phù hợp với giao dịch mới.

Quyết định mở lại phải có phiên bản/thứ tự mới. Một thông báo ngừng bán cũ đến muộn không được ghi đè trạng thái mở lại hiện hành.

## 10. Tiêu chí nghiệm thu trọng tâm

1. **Giỏ cũ sau ngừng nhận đơn:** Cho một dòng A nằm trong giỏ nhưng chưa được chấp nhận. Khi A bị ngừng nhận đơn mới rồi khách đặt hàng, A bị từ chối dù giao diện chưa kịp cập nhật; không giữ tồn và không thu tiền mới cho A.
2. **Chỉ một dòng bị chặn:** Cho giỏ có A và B, chỉ A bị chặn. Khi khách chọn mua B, hệ thống trình bày lại ưu đãi/phí giao/tổng tiền cho B và chỉ tạo đơn sau khi khách xác nhận tổng mới.
3. **Giữ quyền cũ có hạn:** Cho A đã được chấp nhận trước mốc ngừng, giữ tồn còn hạn. Khi khách thanh toán đúng hạn và không có lệnh chặn giao, A được tiếp tục. Khi giữ tồn đã hết hạn, cùng liên kết cũ không được tự chấp nhận lại A.
4. **Chiếc cuối và ngừng bán:** Cho tồn khả dụng bằng một và hai khách cùng mua. Kết quả chỉ có tối đa một đơn vị được chấp nhận; không có dòng được chấp nhận sau điểm chặn nếu không có quyền hợp lệ từ trước.
5. **Gửi lại yêu cầu:** Cho một yêu cầu đã chấp nhận trước mốc ngừng. Khi nhận lại cùng mã và cùng nội dung, hệ thống trả lại kết quả cũ, không tạo thêm dòng, giữ thêm tồn hay thu tiền lần hai.
6. **Thay nội dung với mã cũ:** Cho mã yêu cầu đã dùng để mua một A. Khi gửi lại mã đó nhưng số lượng hai A, hệ thống phát hiện xung đột; không coi phần tăng là giao dịch đã được chấp nhận.
7. **Chặn giao sau trả tiền:** Cho A đã thu tiền nhưng chưa bàn giao. Khi có lệnh chặn giao áp dụng cho A, không được bàn giao; hệ thống tạo quyết định hủy/hoàn đúng phần bị ảnh hưởng và theo dõi tới kết quả.
8. **Callback tiền sau hủy:** Cho A đã bị hủy, sau đó tiền đến và callback bị gửi hai lần. Hệ thống ghi một khoản thu thực, không phục hồi A và không tạo hai khoản hoàn cho cùng nghĩa vụ.
9. **Hủy một phần số lượng:** Cho hai A thực trả tổng cộng 540.000đ, một đã giao, một bị hủy trước giao. Khoản hoàn tiền hàng là 270.000đ; số lượng đã giao vẫn bằng một, số lượng hủy bằng một.
10. **Tồn bị chặn:** Khi hủy đơn giữ hàng thuộc lô bị chặn, quyền giữ của đơn được giải phóng nhưng hàng không trở thành tồn được phép bán của giỏ mới.
11. **Đã bàn giao vận chuyển:** Khi gửi yêu cầu chặn giao cho kiện đã bàn giao, hệ thống hiển thị đang chờ kết quả. Chỉ sau kết quả vận hành phù hợp mới ghi nhận bước tiếp theo, không coi gửi yêu cầu là đã thu hồi hàng.
12. **Mở bán lại:** Khi gỡ lệnh chặn, đơn đã hủy không tự phục hồi và không phát sinh thu tiền. Một yêu cầu mua lại phải qua điều kiện hiện hành và xác nhận của khách.

## Sản phẩm mẫu: từ giỏ cũ đến hủy một phần đã trả tiền

### Dữ kiện và chính sách đầu vào

Cửa hàng có biến thể A đỏ giá 300.000đ/chiếc và B giá 400.000đ/chiếc. Giỏ G gồm hai A và một B, tổng 1.000.000đ; mã giảm 100.000đ cho giỏ từ 900.000đ được phân bổ theo giá trị hàng. Không có phí giao, thuế tách riêng hoặc nguồn tiền khác trong ca này. Khi cửa hàng buộc hủy một phần, ưu đãi của phần còn giữ được bảo lưu. Tồn A khả dụng ban đầu bằng hai; B đủ tồn. Mốc chấp nhận và quyền giữ tồn theo mục 2.3.

Tại thứ tự quyết định 501, yêu cầu R1 của khách K1 được chấp nhận thành đơn D1 và giữ hai A đến 10:14. Tại thứ tự 502 lúc 10:00, quyết định V8 ngừng nhận đơn mới cho A đỏ có hiệu lực. Khách K2 có cùng loại giỏ nhưng chưa được chấp nhận. D1 thanh toán thành công 900.000đ lúc 10:03; lượng giữ tạm được chuyển thành lượng phân bổ cho đơn đã trả tiền, không bị tác vụ hết hạn chờ thanh toán hủy lúc 10:14. Một A đã giao lúc 10:30; A còn lại vẫn ở kho. Lúc 10:40, quyết định V9 chặn giao A đỏ có hiệu lực; B không thuộc phạm vi. Chưa có khoản hoàn nào trước đó. Sau khi hủy A còn lại và lập H1, bên thanh toán xác nhận H1 thành công 270.000đ lúc 10:45.

### Đầu ra hoàn chỉnh cần bàn giao cho phát triển và kiểm thử

| Quy tắc | Điều kiện | Kết quả phải quan sát được |
|---|---|---|
| R-01 — Chấp nhận | R1 được quyết định trước V8, giữ đủ hai A | D1 lưu thứ tự 501, phiên bản điều kiện đã dùng và mã giữ; tiền hàng A 540.000đ, B 360.000đ |
| R-02 — Gửi lại | K1 gửi lại R1 cùng nội dung sau V8 | Trả đúng D1; không có đơn, giữ tồn hay khoản thu mới. Nếu đổi số lượng với R1, trả xung đột nội dung |
| R-03 — Giỏ chưa cam kết | K2 đặt sau V8 | Không chấp nhận A. Nếu K2 chọn chỉ mua B, hiển thị 400.000đ, không còn mã giảm và chỉ thu sau xác nhận mới; không tự đặt thay K2 |
| R-04 — Tiền cho D1 | Tiền đến lúc 10:03 trong hạn giữ, chưa có V9 | Ghi một khoản thu 900.000đ cho D1; tiếp tục thực hiện, không kiểm lại điều kiện mã giảm bằng giỏ hiện tại |
| R-05 — Chặn phần chưa giao | V9 áp dụng khi một A đã giao, một A ở kho | Giữ một A ở trạng thái đã giao; hủy một A chưa giao, giải phóng quyền giữ nhưng đưa lượng bị chặn về tồn không khả dụng; B tiếp tục |
| R-06 — Nghĩa vụ hoàn | Một A bị cửa hàng hủy, đã thu đủ tiền | Yêu cầu hoàn H1 là 270.000đ về nguồn thu ban đầu; B giữ ưu đãi 40.000đ. Lặp H1 không làm tăng nghĩa vụ, chưa xác nhận hoàn thành thì chỉ báo đang xử lý |

**Kết quả tiền và số lượng sau khi H1 hoàn thành:** Một A đã giao tương ứng 270.000đ; một A bị hủy tương ứng 270.000đ đã hoàn; một B được tiếp tục với 360.000đ. Tiền thu 900.000đ trừ tiền hoàn 270.000đ bằng 630.000đ, đúng tổng tiền hàng còn được thực hiện. Dòng A có đặt hai, đã giao một, đã hủy một và không còn lượng chờ giao. Không xuất hiện khoản giảm bổ sung hay khoản thu bù 40.000đ từ B.

Tiêu chí nghiệm thu dùng trực tiếp:

- **Given** R1 đã tạo D1 ở thứ tự 501, **When** cùng R1 đến lại sau thứ tự 502, **Then** kết quả vẫn trỏ D1 và tổng giữ A không tăng quá hai.
- **Given** K2 chưa có dòng được chấp nhận trước V8, **When** chọn tiếp tục chỉ với B, **Then** màn hình yêu cầu xác nhận 400.000đ trước khi tạo cam kết và thu tiền cho B.
- **Given** D1 đã thu 900.000đ và một A đã giao, **When** V9 được áp dụng, **Then** không bàn giao A còn lại, hoàn đúng 270.000đ một lần và B không bị hủy theo.
- **Given** H1 đang xử lý, **When** vận hành nhận lại cùng yêu cầu hoặc chưa có xác nhận từ bên thanh toán, **Then** chỉ theo dõi H1; không tạo khoản hoàn mới và không thông báo “đã hoàn thành”.

### Vì sao chọn các quyết định này?

1. **Tách cam kết khỏi giỏ:** K1 có bằng chứng chấp nhận còn K2 chỉ có ý định mua; cùng sản phẩm và cùng thời điểm mở giỏ không tạo cùng quyền tiếp tục.
2. **Chốt theo dòng và phần số lượng:** V9 không thể đảo ngược sự kiện một A đã giao, cũng không phải lý do hủy B. Mô hình số lượng ngăn vừa tính cả dòng đã giao vừa hoàn cả dòng.
3. **Giữ ảnh chụp giá và giảm:** Hoàn dựa trên 270.000đ thực trả cho một A, không dựa giá danh mục 300.000đ hay ngưỡng mã của giỏ sau hủy; nhờ đó không thu hồi ưu đãi trái chính sách đã chọn.
4. **Tách kết quả hàng, tồn và tiền:** Hủy thành công không đồng nghĩa hàng lại bán được hoặc khách đã nhận hoàn. Ba kết quả có thể hoàn tất ở các thời điểm khác nhau nhưng vẫn phải đối chiếu được.

**Nhánh ngoại lệ:** Nếu A thứ hai đã bàn giao vận chuyển trước V9, không dùng ngay kết quả “hủy thành công ở kho”. Ghi đang yêu cầu chặn/thu hồi, giữ dữ kiện đã bàn giao và theo dõi kết quả. Nếu không chặn được, chuyển quy trình sau giao riêng; nghĩa vụ tiền cần được phê duyệt theo kết quả và chính sách thực tế, không ghi giả tồn đã về. Với A thứ nhất đã giao, việc có phải thu hồi hàng hay không cũng thuộc quy trình sau giao, không suy ra từ thao tác hủy phần chưa giao.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Hệ quả hoặc nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Dùng một cờ ẩn sản phẩm để hủy mọi đơn liên quan | Nhầm ngừng quảng bá với chặn giao; hủy cả cam kết còn được phép thực hiện | Chốt loại quyết định, phạm vi và mốc hiệu lực; đối chiếu ma trận giỏ/chấp nhận/đã giao trước mỗi hành động |
| Chỉ kiểm tra quyền mua khi khách mở giỏ | Trang cũ vẫn tạo đơn sau lệnh chặn, hoặc hai khách cùng được hứa chiếc cuối | Kiểm quyền tại điểm chấp nhận gắn với kết quả giữ tồn; kiểm lại trước bàn giao đối với lệnh chặn giao |
| Bỏ A khỏi giỏ và lập tức thu tổng mới cho B | Quyền mã giảm/phí giao thay đổi mà khách chưa đồng ý; số tiền thu không phải số tiền đã xác nhận | Tính lại hàng hợp lệ, ưu đãi và phí; trình bày chênh lệch và lấy xác nhận trước cam kết mới |
| Hoàn nguyên giá hiện tại hoặc hoàn cả dòng khi chỉ hủy một chiếc | Mất ảnh chụp giảm giá và nhầm phần số lượng; hoàn vượt tiền thực trả của phần bị hủy | Dùng phân bổ lúc xác nhận, lượng hủy được duyệt và tiền đã hoàn/đang chờ; ví dụ một A ở mục 7.3 chỉ hoàn 270.000đ |
| Callback tiền tự chuyển dòng đã hủy về chờ giao | Trộn trạng thái tiền với quyền giao; kho giao hàng đang bị chặn | Ghi nhận tiền thật một lần nhưng giữ chặn giao; tạo/theo dõi nghĩa vụ hoàn, không tự khôi phục đơn |
| Coi gửi lệnh hủy/hoàn là đã hoàn tất | Hàng vẫn trên đường hoặc hoàn thất bại nhưng khách đã được báo kết quả chắc chắn | Lưu trạng thái yêu cầu, kết quả xác nhận và lý do thất bại riêng; có đầu mối xử lý việc còn treo |
| Giải phóng giữ tồn rồi đưa ngay lô bị chặn về tồn bán được | Nhầm quyền giữ của đơn với khả năng bán của hàng; hàng bị chặn xuất hiện ở đơn mới | Bỏ giữ của đơn một lần nhưng duy trì trạng thái không khả dụng theo lô/phạm vi; chỉ mở bán sau quyết định hợp lệ mới |

## Bài thực hành

### Bài 1. Ba vị trí của cùng một sản phẩm

Cửa hàng dừng nhận đơn mới cho A lúc 14:00. Giỏ không tạo cam kết; dòng chỉ được chấp nhận khi kiểm quyền và giữ đủ tồn thành công. Dòng đã chấp nhận trước lệnh ngừng được tiếp tục nếu giữ còn hạn; hết giữ thì phải xét điều kiện hiện hành như yêu cầu mới. Không có lệnh chặn giao. K1 có A trong giỏ từ 13:50; K2 đã được chấp nhận một A lúc 13:58, giữ tồn đến 14:13; K3 đã được chấp nhận lúc 13:40 nhưng giữ tồn hết lúc 13:55 và chưa trả tiền.

Lúc 14:02 cả ba cùng thử thanh toán. Hãy nêu kết quả từng khách và giải thích vì sao tuổi của giỏ hoặc đơn không đủ để quyết định.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

K1 không được nhận đơn mới vì giỏ chưa tạo cam kết. K2 được tiếp tục trong hạn giữ tồn nếu các điều kiện còn lại đạt. K3 không được khôi phục quyền đã hết bằng liên kết cũ; muốn mua phải kiểm tra như yêu cầu mới, và A hiện đã ngừng nhận. Mốc chấp nhận cùng hiệu lực giữ tồn mới quyết định quyền tiếp tục, không phải thời điểm thêm giỏ hoặc việc từng có mã đơn.

</details>

### Bài 2. Hủy một phần, không thu hồi giảm giá của hàng giữ lại

Đơn có ba A, giá gốc mỗi chiếc 200.000đ và một B giá 400.000đ. Mã giảm 100.000đ được phân bổ tỷ lệ giá trị hàng; không có phí giao hay khoản thu riêng. Đơn đã thu đủ 900.000đ. Cửa hàng bảo lưu ưu đãi của phần khách giữ lại khi chính cửa hàng buộc hủy. Một A đã giao; hai A chưa giao bị chặn giao. Chưa có khoản hoàn trước đó.

Hãy tính phần giảm và tiền thực trả mỗi A, số tiền hoàn cho hai A bị hủy và tiền hàng còn lại sau hoàn. Nếu khách nhận được hai thông báo cùng một yêu cầu hoàn, số tiền cần hoàn có thay đổi không?

<details>
<summary>Đáp án gợi ý Bài 2</summary>

Tổng hàng 1.000.000đ. Ba A có giảm phân bổ 60.000đ, tức mỗi A giảm 20.000đ và thực trả 180.000đ. B giảm 40.000đ, thực trả 360.000đ. Hai A bị hủy được hoàn 360.000đ. Sau hoàn, tiền hàng còn lại là 540.000đ cho một A đã giao và một B. Thông báo hoặc yêu cầu xử lý bị lặp không làm tăng nghĩa vụ hoàn; không được tạo khoản hoàn thứ hai cho cùng hai A đó.

</details>

### Bài 3. Tiền đến trong lúc hủy

A đã được chấp nhận và đang chờ thanh toán. Lúc 16:00, A bị chặn giao; hệ thống đóng khả năng thanh toán mới và hủy phần chưa giao. Lúc 16:01 nhận kết quả cho biết tiền đã thu thành công từ yêu cầu khách gửi trước đó. Lúc 16:02 cùng kết quả đến lại. Tác vụ kho đang chuẩn bị soạn hàng từ dữ liệu tải trước 16:00.

Hãy chỉ ra bốn điều không được xảy ra và các trạng thái cần thể hiện cho khách/vận hành.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

Không phục hồi quyền giao chỉ vì tiền đến; không bỏ qua tiền thật vì đơn đã hủy; không ghi hai khoản thu hoặc hai khoản hoàn do callback trùng; không cho kho bàn giao dựa riêng vào dữ liệu cũ. Dòng giữ trạng thái hủy/chặn giao, khoản thu được ghi nhận một lần, nghĩa vụ hoàn được xử lý một lần và có trạng thái đang xử lý cho tới khi xác nhận kết quả. Kho cần thấy lệnh chặn trước bước bàn giao, còn khách phải phân biệt “đã hủy hàng” với “đã nhận lại tiền”.

</details>

### Bài 4. Thiết kế kết quả cho chiếc cuối và yêu cầu gửi lại

Biến thể X chỉ còn một chiếc bán được, giá 500.000đ, không giảm giá hoặc phí riêng. Giỏ không giữ tồn; chính sách chấp nhận tại lúc kiểm quyền và giữ tồn thành công. Máy chủ ghi thứ tự: (700) yêu cầu R-A của K-A chấp nhận một X và giữ đến 11:15; (701) lệnh ngừng nhận đơn mới cho X; (702) yêu cầu R-B của K-B; (703) K-A gửi lại R-A cùng nội dung; (704) K-A gửi R-A nhưng đổi số lượng thành hai. Không có lệnh chặn giao. Lúc 11:16 tiền 500.000đ đến cho yêu cầu thanh toán cũ của K-A, sau khi giữ tồn đã hết và dòng đã hủy.

Hãy lập bảng kết quả cho năm sự kiện 700–704 và tiền đến muộn; nêu số đơn, lượng giữ còn hiệu lực và tiền đã thu cuối cùng. Viết ba tiêu chí Given–When–Then kiểm thử: gửi lại đúng nội dung, dùng mã cũ với nội dung mới và tiền sau hủy. Không giả định được tái giữ X sau lệnh chặn.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Sự kiện | Kết quả |
|---|---|
| 700 | Tạo đúng một đơn cho K-A, chấp nhận một X và giữ một chiếc đến 11:15 |
| 701 | Ngừng mọi chấp nhận mới cho X; không tự hủy quyền cũ khi giữ còn hạn |
| 702 | Từ chối R-B; không tạo dòng được chấp nhận hoặc giữ tồn mới |
| 703 | Trả kết quả đơn của R-A; tổng đơn và tổng giữ không tăng |
| 704 | Trả xung đột nội dung; không cấp thêm một chiếc, không sửa đơn cũ thành hai |
| 11:16 | Ghi một khoản thu 500.000đ, giữ dòng ở trạng thái hủy và xử lý hoàn 500.000đ; không tái giữ X |

Cuối chuỗi chỉ có một đơn đã tạo cho R-A, hiện đã hủy; không có giữ tồn còn hiệu lực, tiền thực thu 500.000đ và nghĩa vụ hoàn 500.000đ chưa được coi là hoàn thành nếu chưa có xác nhận. Tiền đến không phục hồi quyền đã hết.

- **Given** R-A đã tạo đơn một X, **When** nhận R-A cùng nội dung ở 703, **Then** trả cùng mã đơn và lượng giữ vẫn một trong hạn.
- **Given** R-A gắn với một X, **When** nhận R-A cho hai X ở 704, **Then** báo xung đột và không thay đổi cam kết một X.
- **Given** đơn đã hủy sau hết giữ, **When** xác minh thu 500.000đ lúc 11:16, **Then** ghi khoản thu một lần, không giao/tái giữ và theo dõi hoàn 500.000đ một lần dù kết quả tiền gửi lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “ẩn khỏi tìm kiếm” chưa đủ để kết luận giỏ cũ không được đặt mua?
2. Giữ tồn và chấp nhận dòng đơn có nhất thiết là cùng một cam kết không? BA cần chốt dữ kiện gì?
3. Vì sao ngừng nhận đơn mới và chặn giao hàng có kết quả khác nhau cho một dòng đã trả tiền?
4. Nếu khách tăng số lượng trên dòng được chấp nhận trước lệnh ngừng, phần tăng có được kế thừa quyền cũ không?
5. Tại sao phải ghi tiền đến sau hủy nhưng không tự khôi phục quyền giao?
6. Khi mở bán lại, vì sao không tự phục hồi đơn đã hủy hoặc tự thu tiền từ giỏ cũ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Ẩn là quyết định khả năng khám phá sản phẩm; đường dẫn trực tiếp hay kênh khác có thể vẫn được mua. Cần loại chặn và phạm vi quyền bán, không suy từ hiển thị giao diện.
2. Không nhất thiết. Cửa hàng có thể giữ tạm trước khi chấp nhận; BA phải chốt điểm chấp nhận, bằng chứng/phiên bản quyết định, thời hạn giữ và điều kiện quyền cũ hết hiệu lực để không hứa quá mức.
3. Ngừng đơn mới chỉ hạn chế cam kết mới theo chính sách minh họa, còn chặn giao nhắm vào phần chưa được thực hiện dù đã có tiền. Tách hai quyền tránh hủy sai đơn hoặc giao hàng không còn được phép giao.
4. Không. Phần tăng là nhu cầu mới và phải xét điều kiện hiện hành; dùng mã hoặc mốc chấp nhận cũ để tăng lượng sẽ vượt phạm vi cam kết ban đầu.
5. Tiền thật tạo nghĩa vụ cần đối soát/hoàn, trong khi dòng đã mất quyền thực hiện. Bỏ qua tiền làm mất dấu nghĩa vụ; khôi phục đơn lại có thể chiếm hàng người khác hoặc vượt lệnh chặn.
6. Mở lại chỉ cho phép xét yêu cầu mới. Đơn cũ đã đóng và giỏ chưa phải cam kết, nên cần kiểm lại giá, tồn, ưu đãi và sự xác nhận hiện tại của khách trước thu tiền hoặc giữ hàng.

</details>

## Checklist nghiệm thu

- [ ] Chứng minh quyết định ngừng bán có phạm vi, loại chặn, thời điểm/thứ tự hiệu lực và phiên bản truy vết được.
- [ ] Kiểm thử riêng giỏ cũ, lượt thanh toán chưa chấp nhận, dòng đã chấp nhận trong hạn và dòng hết giữ.
- [ ] Kiểm quyền mua và giữ tồn tại điểm chấp nhận; với một chiếc cuối không có hai đơn vị được cam kết.
- [ ] Xác nhận dòng bị chặn bị loại khỏi tổng giỏ/điều kiện ưu đãi mới và khách đồng ý tổng đã tính lại trước đặt hàng.
- [ ] Đối chiếu chính sách quyền cũ: ngừng nhận mới không vô tình hủy dòng còn hợp lệ, chặn giao không bị callback tiền ghi đè.
- [ ] Kiểm yêu cầu cùng mã/cùng nội dung chỉ có một kết quả; cùng mã/khác nội dung trả xung đột mà không tăng lượng.
- [ ] Kiểm tiền đến muộn được ghi một lần, không tự tái giữ hàng hoặc phục hồi dòng đã hủy.
- [ ] Tính hoàn bằng ảnh chụp giá/giảm và phần số lượng hủy; cộng tiền đã hoàn và đang xử lý để không hoàn trùng.
- [ ] Kiểm giải phóng giữ tồn không biến lô bị chặn thành tồn bán được; phần đã bàn giao không bị ghi giả là đã thu hồi.
- [ ] Tách thông báo hủy hàng, yêu cầu hoàn và hoàn thành công; mọi việc đang chờ có đầu mối theo dõi và căn cứ kết thúc.
- [ ] Kiểm mở bán lại không khôi phục đơn/thu tiền tự động và quyết định cũ đến muộn không ghi đè phiên bản mới.

## Kết luận

Điểm cốt lõi không phải là xóa một sản phẩm khỏi màn hình, mà là xác định **phạm vi bị chặn, mốc đã cam kết và nghĩa vụ còn lại của từng dòng**. Giỏ được tính lại trước khi khách xác nhận; đơn đã nhận được xử lý theo ảnh chụp và chính sách đã chốt; tiền thực thu và hàng thực giao luôn được ghi nhận dù các thông báo đến chậm hoặc lặp. Khi làm rõ những điểm này, cửa hàng có thể ngừng bán mà không bán vượt quyền, hủy nhầm phần hợp lệ hoặc hoàn sai tiền của khách.

## Tài liệu tham khảo

Các nguồn sau là ví dụ chính thức để đối chiếu ranh giới trạng thái và xử lý tiền, không phải bằng chứng rằng mọi nền tảng tự có chính sách minh họa trong bài. Mốc chấp nhận, bảo lưu ưu đãi và quyền tiếp tục của đơn cũ phải được doanh nghiệp chốt riêng.

1. [Shopify Help Center — Product status and availability](https://help.shopify.com/en/manual/products/product-status): Tra cứu khác biệt giữa trạng thái sản phẩm, khả năng được tìm thấy và khả năng mua theo kênh; hữu ích khi phân biệt ẩn danh mục với ngừng bán.
2. [Shopify Help Center — Canceling orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/canceling-orders): Đối chiếu hủy xử lý đơn với hoàn tiền, hoàn tồn và các hạn chế khi đã thực hiện hoặc có dịch vụ hoàn tất đơn bên ngoài; không đồng nhất “đã gửi lệnh hủy” với mọi nghĩa vụ đã xong.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hủy giao dịch chưa hoàn tất, hoàn một phần tiền đã thu và trạng thái hoàn; dùng để tách hủy dòng hàng khỏi kết quả tiền thực tế.
4. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tham khảo việc nhận diện yêu cầu thử lại và phát hiện thay tham số; BA vẫn phải định nghĩa phạm vi, thời gian lưu và hiệu lực chống lặp cho đặt hàng, giữ tồn và hoàn tiền của hệ thống mình.
