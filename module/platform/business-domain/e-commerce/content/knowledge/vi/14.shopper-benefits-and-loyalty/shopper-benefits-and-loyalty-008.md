# Xử lý thay đổi quyền lợi giữa lúc thêm giỏ và lúc tạo đơn

> **Trọng tâm bài học:** Xử lý chênh lệch quyền giữa giỏ và mốc chấp nhận bằng bản so sánh theo dòng, sự đồng ý đúng phiên bản và kết quả giữ đủ nguồn lực. **Nguyên tắc cốt lõi:** Quyền dự kiến có thể phải xét lại, nhưng dữ liệu hiện tại không được tự viết lại cam kết đơn; yêu cầu gửi lại và hoàn một phần phải bám cùng lịch sử đã chốt.

## Mục tiêu học tập

- Phân biệt dự tính trên giỏ, báo giá chờ xác nhận và cam kết đơn để chỉ ra quyền nào đã được bảo lưu.
- Xác định mốc hiệu lực, thời gian nhận biết và mốc quyết định khi hạng, mã hoặc điểm thay đổi trong checkout.
- Tính và giải thích chênh lệch theo từng dòng, phí, nguồn quyền và tiền hoàn, kể cả khi hai bản có cùng tổng.
- Đặc tả xác nhận đúng phiên bản và phân xử giữ hàng/quyền khi có tab cũ, lượt cuối hoặc phản hồi chưa xác định.
- Kiểm chứng sổ tiền, lượng và quyền từ giỏ đến hoàn một phần, không nhân hiệu ứng khi yêu cầu hoặc kết quả được gửi lại.

## 1. Một giỏ hàng không tự đóng băng quyền lợi

Khách thêm hàng khi đang thuộc hạng Vàng, mã giảm còn hiệu lực và tài khoản còn đủ điểm. Đến khi tạo đơn, hạng có thể đã hết kỳ, chương trình đã kết thúc, điểm đã hết hạn hoặc lượt ưu đãi cuối đã được dùng ở một đơn khác. Nếu đơn sao chép nguyên kết quả trên giỏ, cửa hàng có thể cấp quyền không còn hợp lệ. Nếu cứ tính lại mà không giải thích, khách có thể bị tăng tiền hoặc mất quyền đã được cửa hàng thực sự cam kết.

Bài toán không chỉ là “lấy dữ liệu mới nhất”. Người phân tích phải xác định **đâu là kết quả dự kiến, đâu là báo giá có thời hạn, đâu là quyền đã được chấp nhận**, rồi xử lý đúng sự kiện làm thay đổi từng loại. Một dữ kiện mới đến sau không đương nhiên được quyền sửa một cam kết cũ.

Trong phạm vi thương mại điện tử, đầu ra cần trả lời được bốn câu hỏi:

1. Khách đang thấy quyền lợi nào, áp lên những dòng và số lượng nào?
2. Dữ kiện hoặc điều kiện nào đã thay đổi trước khi đơn được chấp nhận?
3. Khách cần xác nhận lại điều gì, và cửa hàng phải giữ được những nguồn lực nào?
4. Sau khi chấp nhận, dòng đơn lưu căn cứ nào để giao, hủy và hoàn một phần không bị tính lại tùy tiện?

Không coi nhãn “Vàng”, ảnh chụp giỏ hay việc đã phát sinh số đơn là bằng chứng duy nhất của quyền hưởng. Cần biết sự kiện nghiệp vụ gắn với chúng và chính sách đã công bố cho lần mua đó.

## 2. Tách ba mức cam kết và ba loại thời gian

### 2.1. Ba mức cam kết thường bị trộn lẫn

| Mức | Ý nghĩa nghiệp vụ | Có thể thay đổi thế nào? | Không được suy diễn |
|---|---|---|---|
| Dự tính trên giỏ | Quyền và tiền được tính từ dữ kiện tại lần xem hoặc sửa giỏ | Có thể tính lại khi khách thay đổi giỏ hoặc trước khi gửi yêu cầu đặt | Hiển thị mã thành công không có nghĩa đã giữ một lượt mã |
| Báo giá chờ xác nhận | Một bộ kết quả có phiên bản, phạm vi và thời hạn để khách kiểm tra | Hết hạn hoặc thay đầu vào phải được xử lý theo chính sách báo giá | Có mã báo giá không đồng nghĩa tất cả hàng và quyền đã được giữ |
| Cam kết đơn đã chấp nhận | Cửa hàng chấp nhận số lượng, giá và quyền cụ thể theo điều kiện đặt | Thay đổi sau đó phải đi qua nghiệp vụ sửa, hủy, trả hoặc ngoại lệ được quy định | Hạng hiện tại hay bảng giá mới không tự viết lại số tiền lịch sử |

Một hệ thống có thể không cung cấp báo giá bảo đảm giá. Khi đó cần nói rõ đây là báo giá **chờ kiểm tra lần cuối**, không dùng lời hứa “đã giữ ưu đãi” nếu chưa có căn cứ để thực hiện lời hứa ấy.

Ngược lại, nếu doanh nghiệp bảo đảm giá trong một thời gian, người phân tích phải ghi rõ điều kiện bảo đảm. Ví dụ: bảo đảm số tiền cho đúng giỏ, địa chỉ và phương thức đã chốt trong 60 giây; không bảo đảm nếu khách thêm hàng, đổi người nhận làm đổi vùng giao hoặc đổi phương thức thanh toán có liên quan ưu đãi. Đây là một chính sách cụ thể, không phải mặc định của mọi báo giá.

### 2.2. Thời gian hiệu lực, thời gian biết tin và thời gian quyết định

Một hạng có thể hết hiệu lực lúc 12:00 nhưng dữ liệu đồng bộ đến bộ phận tính ưu đãi lúc 12:02. Hai thời điểm này không đồng nghĩa. Cần phân biệt:

- **Thời gian hiệu lực:** kỳ hạng hoặc chương trình có giá trị từ lúc nào đến trước lúc nào.
- **Thời gian nhận biết:** hệ thống nhận được thông tin thay đổi vào lúc nào.
- **Thời gian quyết định:** cửa hàng xét và chấp nhận quyền cho lần mua vào lúc nào.

Chính sách phải chỉ ra dùng loại thời gian nào cho từng phép xét. Không lấy thời gian nhận tin làm thời gian hết hạng chỉ vì dữ liệu đến muộn; cũng không tự hủy một đơn đã cam kết chỉ vì vừa nhận bản cập nhật hồi tố. Với dữ liệu hồi tố ảnh hưởng giao dịch đã chấp nhận, cần nhánh đối soát hoặc giải quyết ngoại lệ có thẩm quyền.

Khoảng hiệu lực nên có cách hiểu duy nhất. Ví dụ `[11:00:00, 12:00:00)` theo UTC+7 nghĩa là có hiệu lực đúng 11:00 và không còn hiệu lực đúng 12:00. Trên màn hình cần hiển thị dễ hiểu; trong đặc tả phải đủ chính xác để kiểm thử hai phía của biên.

### 2.3. “Tạo đơn” cần được định nghĩa bằng kết quả

Một yêu cầu đặt có thể trải qua các trạng thái:

```text
Khách gửi yêu cầu
→ Hệ thống đang xác minh
→ Chờ khách xác nhận thay đổi, hoặc bị từ chối
→ Chấp nhận đơn với bản giá và quyền đã chốt
```

Số đơn có thể được cấp ở bước “đang xác minh”. Vì vậy, trong bài này, **mốc chấp nhận đơn** là khi kiểm tra cuối đã đạt, khách đã đồng ý với bản cần đồng ý và hàng/quyền cần giữ đã được cam kết đủ theo chính sách. Không đồng nhất mốc đó với lúc khách nhấn nút hay lúc giao diện nhận số tham chiếu.

## 3. Lập bản đồ những thay đổi thực sự tác động đến quyền

Mỗi loại thay đổi cần gắn với phạm vi bị ảnh hưởng. Không phải mọi cập nhật hồ sơ đều buộc tính lại toàn giỏ; cũng không phải mọi thay đổi đều chỉ ảnh hưởng một nhãn giao diện.

| Nhóm thay đổi | Ví dụ | Phần cần xét lại trước chấp nhận | Dữ kiện cần giải thích |
|---|---|---|---|
| Hạng hoặc nhóm khách | Vàng hết kỳ, tài khoản được liên kết với lịch sử mua trước | Mức giảm, quyền khách mới, hỗ trợ giao, hạn mức theo nhóm | Chủ thể hưởng, kỳ hạng, mốc xét, bản chính sách |
| Hiệu lực chương trình | Mã kết thúc, cấu hình giảm mới bắt đầu | Điều kiện dùng, tập dòng nhận giảm, mức trần | Phiên bản chương trình và thời gian hiệu lực |
| Quyền dùng có giới hạn | Lượt mã cuối bị đơn khác giữ | Có thể giữ/dùng thêm hay không | Lượt khả dụng, đang giữ, đã dùng và chủ thể giới hạn |
| Số dư điểm | Điểm hết hạn hoặc được tiêu ở kênh khác | Số điểm còn được phép giữ cho đơn này | Lô điểm, hạn dùng, lượng giữ và lượng đã trừ |
| Dòng giỏ | Thêm, bớt, đổi biến thể, tách số lượng | Nền xét ngưỡng và phân bổ lại giảm trên từng đơn vị | Bản giỏ, định danh dòng, số lượng và giá nền |
| Điều kiện giao | Đổi địa chỉ sang vùng khác | Hỗ trợ giao, phạm vi phục vụ, khả năng giữ hàng đúng kho | Địa chỉ/vùng dùng để xét và giá giao tương ứng |
| Điều kiện trả tiền | Đổi phương thức làm mất ưu đãi có điều kiện | Tiền cần thu, điều kiện được hưởng theo phương thức | Phương thức đã chọn, mốc kiểm tra và cam kết |
| Khả năng thực hiện | Hàng hoặc quà cuối không còn | Số lượng có thể nhận, điều kiện bộ/quà và tổng tiền | Nguồn giữ hàng, nghĩa vụ còn thiếu, phương án khách chọn |

Không dùng cùng một cờ `benefit_changed` cho mọi tình huống mà không có chi tiết. Cờ đó không đủ để giải thích khách bị tăng bao nhiêu, dòng nào đổi và hành động tiếp theo là gì.

Một thay đổi không liên quan không nên phá một báo giá còn hợp lệ. Ví dụ đổi ảnh đại diện không làm mất hỗ trợ giao. Ngược lại, một thay đổi không làm đổi tổng tiền vẫn có thể làm đổi số được hoàn của từng dòng. Phạm vi so sánh phải dựa trên tác động thương mại, không chỉ so tổng cuối.

## 4. Chọn chính sách tái kiểm tra và bảo lưu trước khi vẽ luồng

### 4.1. Ba lựa chọn cần phân biệt

| Lựa chọn | Khi nào phù hợp trong đặc tả? | Điều kiện cần làm rõ |
|---|---|---|
| Tính lại tại mốc chấp nhận | Giỏ chỉ là dự kiến, quyền chưa được bảo đảm | Mốc cuối, cách thông báo chênh lệch, yêu cầu đồng ý và xử lý nguồn lực |
| Bảo lưu theo báo giá có thời hạn | Doanh nghiệp chủ động bảo đảm một phạm vi xác định | Cái gì được bảo lưu, điều kiện vô hiệu, nguồn lực được giữ và hạn giữ |
| Xét lại một phần | Chỉ một số quyền được chốt sớm, quyền khác phải xét muộn | Ranh giới từng lớp, tránh bảo lưu giá nhưng vô tình cấp lượt không còn |

Không có một lựa chọn đúng cho tất cả sản phẩm. Quan trọng là lựa chọn phải được mô tả đủ để cùng một giỏ tại cùng mốc cho ra cùng kết quả, và khách không bị nhận một cam kết khác với điều họ vừa đồng ý.

Ví dụ “bảo lưu giảm hạng” chưa đủ. Phải trả lời: bảo lưu mức phần trăm hay cả số tiền? Nếu giỏ đổi số lượng thì có áp lại trần? Có bảo lưu miễn phí giao khi đổi địa chỉ không? Có bảo lưu mã đã hết lượt không? Khi giữ hết hạn thì được gia hạn theo chính sách nào, hay phải báo giá lại?

### 4.2. Ma trận mốc xét cho một cửa hàng giả định

Bài sử dụng chính sách mẫu sau cho các ví dụ chính. Đây là dữ kiện tình huống, không phải khẳng định về mọi nền tảng:

| Quyền hoặc nguồn lực | Khi thêm/sửa giỏ | Khi xem bản kiểm tra cuối | Khi chấp nhận đơn | Sau chấp nhận |
|---|---|---|---|---|
| Giảm theo hạng | Dự tính theo dữ liệu có hiệu lực | Tính và trình bày lại | Kiểm tra và chốt hạng/bản chính sách | Không đổi chỉ vì khách đổi hạng |
| Mã M50 | Báo có thể áp; chưa giữ lượt | Tính điều kiện và chênh lệch | Kiểm tra hiệu lực và giữ/dùng đúng lượt theo chính sách | Dùng bản đã chốt để giải thích giá và hoàn |
| Hỗ trợ giao | Dự tính từ giỏ và vùng giao | Tính lại đúng nền đã định | Chốt mức hỗ trợ và phí khách chịu | Trả một phần không tự truy thu trong ca chính |
| Điểm chọn đổi | Hiển thị dự kiến có thể dùng | Kiểm tra số có thể sử dụng | Giữ/trừ theo đúng mốc của chính sách điểm | Theo dõi hoàn điểm/thu hồi điểm riêng với hoàn tiền |
| Hàng và quà | Hiển thị khả dụng tại lần tính | Kiểm tra sơ bộ | Cam kết đủ lượng cần giữ; thiếu thì không chấp nhận giả | Xử lý thiếu/hủy/giao theo dòng và phần lượng |

Nếu một hệ thống giữ lượt từ bước xem bản cuối, cần thay ma trận cho đúng thực tế và thể hiện thời hạn giải phóng. Không vừa ghi “chưa giữ” vừa lấy chỗ giữ ấy làm căn cứ cho phép khách đi qua cạnh tranh lượt cuối.

### 4.3. Khi chưa xác minh được quyền

“Không liên lạc được nguồn hạng” khác với “khách không thuộc hạng Vàng”. “Chưa biết kết quả giữ điểm” khác với “giữ thất bại”. Đặc tả cần trạng thái chưa xác định và đường phục hồi.

Có thể cho khách tiếp tục với phương án không dùng quyền nếu chính sách cho phép và khách chủ động chấp nhận báo giá tương ứng. Không âm thầm bỏ ưu đãi vì lỗi kỹ thuật rồi thu mức cao hơn. Cũng không tự cấp quyền đầy đủ vì tạm không xác minh được, trừ khi có chính sách bảo đảm cụ thể và cơ chế chịu trách nhiệm đã được doanh nghiệp chấp thuận.

## 5. Tính lại theo từng lớp và so sánh bản cũ với bản mới

### 5.1. Giữ thứ tự tính có thể giải thích

Một bản kết quả nên thể hiện ít nhất:

```text
Dòng hàng × số lượng × giá nền đã xác định
→ Giảm theo hạng trên tập đủ điều kiện
→ Mã giảm trên nền và tập nhận giảm đã quy định
→ Quyền điểm nếu được mô hình hóa như giảm giá
→ Tiền hàng thực trả theo từng đơn vị
→ Phí giao và hỗ trợ giao theo nền đã quy định
→ Tổng nghĩa vụ phải thu
→ Phần trả bằng số dư/nguồn khác nếu có, không nhầm thành giảm giá
```

Thứ tự này là ví dụ cần chốt theo chính sách của cửa hàng. Nếu chương trình xét ngưỡng trước giảm hạng hoặc nếu điểm đóng vai trò nguồn trả thay vì giảm giá, công thức sẽ khác. Không chỉ thay tên dòng trên màn hình mà giữ nguyên phép cộng cũ.

Số dư mua hàng là nguồn chi trả khi chính sách xác định như vậy; dùng số dư không làm giảm giá trị hàng của đơn. Điểm có thể có mô hình riêng, nên mỗi ví dụ phải khai báo rõ cách dùng. Không chuyển một phần tiền đáng hoàn về điểm chỉ vì đơn từng có tham gia chương trình khách hàng thân thiết.

### 5.2. So sánh điều khách thực sự nhận và phải trả

Bản so sánh nên đi từ tổng xuống dòng:

| Thành phần | Cần so sánh gì? | Vì sao tổng cuối chưa đủ? |
|---|---|---|
| Hàng | Mã hàng, biến thể, lượng được nhận | Một món bị loại có thể được che bởi phí hoặc giảm khác |
| Tiền theo dòng | Giá nền, từng lớp giảm, tiền thực trả, phần phân bổ theo đơn vị | Hai bản cùng tổng có thể cho tiền hoàn một món khác nhau |
| Quyền phi tiền | Quà, lượt hỗ trợ, quyền được mua, điểm dự kiến tích | Quyền có thể mất dù tiền không đổi |
| Nguồn chi trả | Tiền ngoài, số dư, điểm đã chọn theo mô hình | Không được tự đổi nguồn để giữ nguyên số phải chuyển |
| Phí | Giao hàng, phần được hỗ trợ, phần khách chịu | Không được giấu mất giảm hàng bằng một lớp hỗ trợ khác |
| Điều kiện xử lý sau mua | Căn cứ trả một phần, xử lý quà và mức hỗ trợ đã chốt | Khách cần hiểu điều kiện thương mại thay đổi nếu có |

Không cần yêu cầu khách chấp nhận lại mọi bản thay đổi nội bộ không có tác động. Nhưng người phân tích phải định nghĩa thế nào là thay đổi trọng yếu: tăng tiền, giảm số lượng/quà, đổi nguồn trả, đổi điều kiện có ảnh hưởng quyền lợi hoặc đổi phân bổ theo dòng cần được minh bạch theo chính sách đã chọn.

### 5.3. Hành động khi phát hiện thay đổi

Đầu ra không chỉ là thông báo. Cần xác định rõ khách có thể:

- Chấp nhận đúng bản mới đã hiển thị.
- Sửa giỏ, chọn mã/quyền khác rồi nhận bản tính mới.
- Không tiếp tục đặt; các chỗ giữ tạm phải được giải phóng đúng quy tắc.
- Chọn một phương án thực hiện khác đã được cửa hàng cung cấp, chẳng hạn bỏ quà chưa giữ được hoặc giảm lượng hàng. Phương án này phải có báo giá riêng, không tự chọn thay khách.

Một nút “Tiếp tục” cần gắn với đúng bản giá. Nếu giá thay đổi sau khi khách đọc màn hình nhưng trước khi bấm, không được dùng lần bấm ấy để suy ra khách đã đồng ý với bản họ chưa thấy.

## 6. Ví dụ hoàn chỉnh: Vàng hết kỳ và mã hết hạn giữa giỏ với đơn

### 6.1. Dữ kiện đủ để tự tính

Cửa hàng bán đơn bằng đồng Việt Nam. Các con số dưới đây là giá và phí dùng trực tiếp trong bài, không phát sinh lớp thuế hay phí khác:

- Dòng A: một máy, giá nền 600.000đ.
- Dòng B: hai bình cùng biến thể, giá nền 200.000đ mỗi bình. Mỗi đơn vị B phải truy vết được khi trả một phần.
- Tổng giá nền hàng là 1.000.000đ. A và B đều thuộc tập được giảm hạng và nhận phân bổ M50.
- Hạng Vàng giảm 10%, tối đa 80.000đ mỗi đơn. Hạng Bạc giảm 5%, tối đa 60.000đ mỗi đơn.
- Khách thuộc Vàng đến trước 12:00:00, rồi chuyển Bạc từ đúng 12:00:00; mọi thời điểm dùng UTC+7.
- M50 giảm 50.000đ nếu tiền hàng sau giảm hạng còn ít nhất 900.000đ. Mã có hiệu lực đến trước 12:00:00. Một lượt áp được phân xử tại mốc chấp nhận, không được giữ chỉ vì đã nhập mã trên giỏ.
- Phí giao gốc là 30.000đ. Cửa hàng hỗ trợ đủ 30.000đ nếu tiền hàng sau giảm hạng và mã còn ít nhất 900.000đ. Quy tắc hỗ trợ này vẫn còn hiệu lực sau 12:00.
- Các khoản giảm cấp đơn phân bổ theo tỷ trọng giá trị dòng ở nền tương ứng. Trong bộ số này các tỷ trọng đều cho kết quả nguyên, không có phần dư cần phân xử.
- Giỏ chỉ là dự tính; cửa hàng không bảo lưu quyền Vàng hoặc hiệu lực M50 từ lúc thêm giỏ. Bản kiểm tra cuối có thời hạn 60 giây để khách xác nhận nhưng vẫn phải xác minh điều kiện và khả năng giữ tại mốc chấp nhận.
- Trong ca chính không dùng điểm hoặc số dư mua hàng. Tồn để phục vụ là một A, hai B và không có khách khác cạnh tranh. Hàng giữ sau chấp nhận có thời hạn 15 phút để hoàn thành bước thanh toán theo chính sách mẫu.
- Khi trả một B hợp lệ sau khi đã giao, hoàn đúng tiền hàng thực trả đã phân bổ cho B. Trong ca này không thu hồi hỗ trợ giao, không áp lại mức giảm của hạng hiện tại và không có phí xử lý trả hàng.

### 6.2. Bản Q17 trên giỏ lúc 11:59:40

Giảm Vàng lý thuyết là 100.000đ nhưng chạm trần 80.000đ. Tỷ trọng A:B là 600.000:400.000 = 60%:40%, nên phân bổ giảm hạng A 48.000đ, B 32.000đ, tức 16.000đ mỗi B.

Tiền hàng sau giảm hạng là 920.000đ, đủ ngưỡng M50. Phân bổ mã theo giá sau giảm hạng vẫn có tỷ trọng 60%:40%: A nhận 30.000đ, B nhận 20.000đ, tức 10.000đ mỗi B.

| Khoản | A, một đơn vị | B, hai đơn vị | Toàn giỏ |
|---|---:|---:|---:|
| Giá nền | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm hạng Vàng | 48.000đ | 32.000đ | 80.000đ |
| Sau giảm hạng | 552.000đ | 368.000đ | 920.000đ |
| Phân bổ M50 | 30.000đ | 20.000đ | 50.000đ |
| Tiền hàng thực trả | 522.000đ | 348.000đ | 870.000đ |

Mỗi B có tiền hàng thực trả 174.000đ. Vì tiền hàng sau cả hai lớp giảm chỉ còn 870.000đ, giỏ chưa đủ ngưỡng hỗ trợ giao 900.000đ. Khách chịu phí giao 30.000đ.

**Tổng Q17 = 870.000 + 30.000 = 900.000đ.** Q17 chưa giữ hàng, chưa dùng lượt M50, chưa tạo một cam kết mua ở hạng Vàng.

### 6.3. Bản Q18 khi kiểm tra lại lúc 12:00:05

Tại mốc này khách đã thuộc Bạc, và M50 đã hết hiệu lực. Không được vì mã vẫn nằm trong ô nhập mà cấp thêm lượt. Giảm Bạc bằng 5% × 1.000.000 = 50.000đ, chưa chạm trần 60.000đ.

| Khoản | A, một đơn vị | B, hai đơn vị | Toàn giỏ |
|---|---:|---:|---:|
| Giá nền | 600.000đ | 400.000đ | 1.000.000đ |
| Giảm hạng Bạc | 30.000đ | 20.000đ | 50.000đ |
| Sau giảm hạng | 570.000đ | 380.000đ | 950.000đ |
| Phân bổ M50 | 0đ | 0đ | 0đ |
| Tiền hàng thực trả | 570.000đ | 380.000đ | 950.000đ |

Tiền hàng 950.000đ đủ ngưỡng hỗ trợ giao nên khách chịu phí giao 0đ. **Tổng Q18 = 950.000đ**, tăng 50.000đ so với Q17, không phải tăng 80.000đ. Mất thêm 80.000đ giảm hàng được bù một phần bằng 30.000đ hỗ trợ giao.

Màn hình cần thể hiện ít nhất: giảm hạng từ 80.000 xuống 50.000đ; M50 không còn áp vì đã qua thời điểm kết thúc; phí giao khách chịu từ 30.000 xuống 0đ; tổng mới 950.000đ. Không chỉ đưa thông báo “Ưu đãi thay đổi” rồi để khách tự tìm chênh lệch.

### 6.4. Từ xác nhận mới đến hoàn một B

Khách đọc Q18 và chấp nhận lúc 12:00:20. Kiểm tra cuối xác nhận đúng bản giỏ, hạng Bạc, không M50, quyền hỗ trợ giao còn hợp lệ và đủ tồn A:1, B:2. Cửa hàng chấp nhận đơn O18, giữ đúng lượng A:1, B:2, lưu Q18 và các phân bổ theo dòng. Khách trả thành công 950.000đ lúc 12:00:35; sau đó cửa hàng giao đủ hàng.

Nếu khách gửi lại yêu cầu đặt vì chưa thấy phản hồi, cùng ý định đặt O18 phải cho cùng kết quả hoặc trạng thái đang xử lý. Không tạo O19, không giữ thêm A:1/B:2 và không ghi thêm một khoản thu 950.000đ do lần gửi lại.

Sau giao, khách được duyệt trả một B. Tiền hàng thực trả của B ở O18 là 190.000đ, không phải 174.000đ của Q17. Hồ sơ R18 hoàn 190.000đ một lần; sau hoàn thành công:

```text
Tiền đã thu thành công                950.000đ
Tiền hoàn thành công                 190.000đ
Tiền ròng giữ lại                    760.000đ
Hàng khách còn giữ: A 570.000 + B 190.000 = 760.000đ
Phí giao khách chịu theo cam kết             0đ
```

Một kết quả hoàn thành công đến hai lần không được ghi 380.000đ. Việc khách trở lại hạng Vàng trước ngày trả cũng không làm đổi hạn mức hoàn B sang giá tính theo Vàng.

### 6.5. Nhánh độc lập: cùng tổng nhưng khác quyền theo dòng

Nhánh này thay đổi **duy nhất** giả định hiệu lực M50: mã vẫn còn hiệu lực sau 12:00; các dữ kiện khác giữ nguyên. Không cộng kết quả của nhánh này vào O18 ở trên.

Ở hạng Bạc, sau giảm hạng có 950.000đ, đủ M50. Phân bổ M50: A 30.000đ, B 20.000đ. Tiền hàng thành A 540.000đ và hai B 360.000đ, tổng 900.000đ; mỗi B 180.000đ. Đủ ngưỡng hỗ trợ giao nên phí khách chịu 0đ. Tổng mới bằng 900.000đ, đúng bằng Q17.

| So sánh | Q17: Vàng + M50 | Nhánh: Bạc + M50 |
|---|---:|---:|
| A thực trả | 522.000đ | 540.000đ |
| Mỗi B thực trả | 174.000đ | 180.000đ |
| Hỗ trợ giao | 0đ | 30.000đ |
| Phí giao khách chịu | 30.000đ | 0đ |
| Tổng khách phải trả | 900.000đ | 900.000đ |

Nếu chỉ kiểm tra `total_old == total_new`, hệ thống bỏ sót việc tiền hoàn một B đã đổi 6.000đ và bản chất quyền hỗ trợ giao cũng đổi. Theo chính sách minh bạch của tình huống này, vẫn hiển thị bản phân bổ và lý do thay đổi để khách xác nhận bản cuối; không giả vờ hai giao dịch là một chỉ vì cùng tổng.

### 6.6. Sản phẩm mẫu: sổ quyết định cho cùng ý định mua

Đặt tên ý định mua là I18, giỏ G18 có một A và hai B; định danh hai đơn vị B là B-1/B-2. Q17 và Q18 là hai bản của cùng nội dung hàng, không phải hai đơn. Xác nhận của khách ở ca chính phủ Q18; quyền được chốt tại 12:00:20, không phải lúc hiển thị Q17. Bảng sau tiếp nối **ca chính**, không cộng với nhánh M50 còn hiệu lực ở mục 6.5.

| Mốc | Bằng chứng quyết định | Hàng và quyền phải đối chiếu | Sổ tiền của O18 |
|---|---|---|---|
| CS00 — xem lúc 11:59:40 | G18/Q17 là dự tính Vàng và M50 | Chưa giữ A/B, chưa giữ hoặc dùng lượt M50 | Chưa có thu; dự tính 900.000đ chưa phải nghĩa vụ được chấp nhận |
| CS01 — xem lại lúc 12:00:05 | G18/Q18 thể hiện Bạc, không mã, hỗ trợ giao 30.000đ | Vẫn chưa cam kết tồn; khách thấy lý do tăng tổng 50.000đ | Bản đề nghị 950.000đ; chưa tự tạo khoản thu thêm |
| CS02 — chấp nhận lúc 12:00:20 | Khách đồng ý Q18; điều kiện cuối và đủ hàng đều đạt; gắn I18 với O18 | Giữ A:1/B:2 một lần, khả dụng của nguồn ca chính còn A:0/B:0; không sử dụng M50 | Nghĩa vụ 950.000đ, thu thành công 0đ; đơn đang chờ thanh toán trong hạn giữ |
| CS03 — gửi lại I18/Q18 | Trả lại O18 hoặc trạng thái của nó | Không giữ thêm A/B, không cấp lượt mã | Nghĩa vụ vẫn 950.000đ; không mở một nghĩa vụ thứ hai |
| CS04 — thu 12:00:35 và giao đủ | Đối chiếu đúng khoản thu của O18, sau đó thực hiện đủ hàng | Khi mới thu, hàng vẫn được cam kết, không trở lại khả dụng; khi xuất giao, chuyển lượng giữ sang đã xuất một lần | Thu thành công 950.000đ; hoàn thành công 0đ |
| CS05 — duyệt R18 cho B-1 | Dùng tiền hàng Q18: B-1 = 190.000đ, chính sách không truy thu hỗ trợ giao | Nhận B-1 vào khu kiểm tra; chưa mặc định đưa về tồn bán; khách còn A và B-2 | Quyền hoàn 190.000đ; lệnh HT18 đang xử lý vẫn chiếm hạn mức này |
| CS06 — HT18 thành công và gửi lại kết quả | Một nghĩa vụ R18/HT18, chỉ ghi thành công một lần | Không ghi thêm một B trả, không đổi quyền theo hạng hiện tại | Hoàn thành công 190.000đ; tiền ròng 760.000đ = A 570.000đ + B-2 190.000đ |

Trong CS05, khi HT18 chưa có kết quả, tiền thực tế đã giữ vẫn là 950.000đ, còn nghĩa vụ hoàn chưa hoàn tất là 190.000đ. Chỉ CS06 mới chứng minh tiền ròng thực tế còn 760.000đ. Tách hai trạng thái này để vận hành không coi “đã duyệt hoàn” là “khách đã nhận tiền”.

### 6.7. Vì sao chọn bốn quyết định thiết kế này?

1. **Tách Q17/Q18 khỏi cam kết O18:** giỏ cũ là căn cứ giải thích thay đổi, không phải lệnh giữ quyền. Nhờ vậy sự đồng ý cho 900.000đ không bị dùng để thu 950.000đ, và bản đề nghị còn 60 giây không bị hiểu thành bảo đảm hàng.
2. **So theo từng đơn vị B thay vì chỉ tổng:** Q17 cho B 174.000đ, Q18 cho B 190.000đ; nhánh cùng tổng ở mục 6.5 cho B 180.000đ. Truy vết đơn vị và phân bổ đã chốt ngăn dùng nhầm bản khi trả một B.
3. **Một kết quả chấp nhận phủ hàng và quyền cần thiết:** nếu thiếu B thì giữ được A hoặc xác minh được hạng vẫn chưa đủ để cam kết toàn đơn. Phần giữ dở phải có kết quả giải phóng được theo dõi; không để việc tính giá thành công che một đơn không thể giao.
4. **Tách cam kết, thực thu và hoàn đang chờ:** thanh toán muộn không chứng minh còn hàng, còn chấp thuận R18 không chứng minh đã hoàn tiền. Lịch sử I18/O18/R18/HT18 nối các sổ mà không làm các trạng thái ấy thay thế nhau.

### 6.8. Bộ Given–When–Then và nhánh biên có kết quả xác định

| Mã | Given — dữ kiện đã có | When — sự kiện | Then — kết quả kiểm chứng |
|---|---|---|---|
| CS-G1 | Q17 chỉ là dự tính; Vàng và M50 kết thúc loại trừ lúc 12:00 | Kiểm tra cuối đúng 12:00 | Không cấp Vàng/M50; Q18 dùng Bạc, tổng 950.000đ; chờ xác nhận bản mới |
| CS-G2 | Khách chỉ đồng ý Q17 | Gửi nút cũ khi Q18 đã được tính | Không thu 950.000đ bằng đồng ý cũ; hiển thị chênh lệch cùng bản cần xác nhận |
| CS-G3 | Đã đồng ý Q18, đủ điều kiện và đủ A:1/B:2 | Chấp nhận I18 | Một O18, giữ A:1/B:2 một lần, phân bổ 570.000/190.000/190.000đ |
| CS-G4 | CS02 đã xảy ra nhưng trình duyệt mất phản hồi | Gửi lại cùng I18 và nội dung | Trả O18/trạng thái hiện tại; không tạo thêm đơn, giữ hay nghĩa vụ thu |
| CS-G5 | Nhánh độc lập: một B đã bị khách khác giữ trước chấp nhận | Yêu cầu giữ đủ hai B | Không chấp nhận đủ giỏ; phương án một B có tổng 790.000đ phải được khách đồng ý riêng |
| CS-G6 | O18 thu và giao đủ; R18 chỉ nhận B-1 đủ điều kiện | Duyệt hoàn, rồi yêu cầu R18 được gửi lại khi HT18 còn chờ | Một hạn mức 190.000đ đang xử lý, không mở thêm 190.000đ; không dùng Q17 hay hạng ngày trả |
| CS-G7 | HT18 đã thành công | Kết quả thành công cùng khoản hoàn đến lần nữa | Hoàn lũy kế vẫn 190.000đ; tiền ròng 760.000đ; lượng trả vẫn một B |
| CS-G8 | Nhánh độc lập: hết giữ trước khi thu, toàn bộ hàng của O18 đã giải phóng, một B đã thuộc khách khác; chính sách nhánh chọn không khôi phục đơn | Nhận một khoản thu thực tế 950.000đ của O18 sau đó | Ghi đúng khoản đã thu, không tạo lại giữ; mở một nghĩa vụ hoàn khoản thu không thể thực hiện 950.000đ, không ghi đã hoàn cho tới khi được xác nhận |

CS-G8 thay thế lịch sử từ trước CS04, **không** nối sau CS06 và không cộng khoản 190.000đ của ca trả B. Trong nhánh này, khi khoản hoàn toàn bộ còn chờ, thu đã xác nhận là 950.000đ và hoàn thành công là 0đ. Khi khoản hoàn 950.000đ được xác nhận thành công, tiền ròng của đơn không thực hiện là 0đ; gửi lại thông báo không tạo khoản thứ hai. Không có lượng hàng giao cho khách này; lượng đã giải phóng không được lấy lại từ cam kết của khách khác.

## 7. Xác nhận đúng phiên bản, không xác nhận một con số trôi nổi

### 7.1. Một lần đồng ý cần trỏ đến bộ dữ kiện nào?

Tối thiểu cần liên hệ được:

- Ý định đặt: cùng một lần mua nào đang được xử lý.
- Phiên bản giỏ: dòng, biến thể, lượng và địa chỉ/phương thức có liên quan.
- Phiên bản báo giá: toàn bộ giá theo dòng, giảm, phí, quyền và nguồn chi trả.
- Căn cứ quyền: nhóm/hạng có hiệu lực, bản chương trình, mốc và lý do đủ/không đủ điều kiện.
- Thời hạn và phạm vi cam kết: báo giá còn hiệu lực đến đâu, giữ những gì và không giữ gì.
- Xác nhận của khách: hành động nào thể hiện đồng ý với bản nào, ở thời điểm nào.

Các dữ kiện này là yêu cầu nghiệp vụ; không bắt buộc tất cả được đặt trong một bảng hay một lời gọi kỹ thuật. Điều quan trọng là đối soát được chúng khi xử lý thành công, thất bại hoặc lặp lại.

### 7.2. Ba tình huống mất đồng bộ giao diện

**Tab cũ gửi Q17 sau khi Q18 đã hiện ở tab mới:** Q17 không được làm căn cứ thu 950.000đ. Trả lại trạng thái cần xác nhận bản mới hoặc kết quả của chính ý định đã chấp nhận, tùy lịch sử; không tạo đơn mới từ nút cũ.

**Khách đồng ý Q18 nhưng đồng thời tăng B từ hai lên ba:** hành động đồng ý chỉ phủ bản hai B. Bản ba B cần tính và xác nhận lại theo phạm vi thay đổi; không tự thêm 190.000đ vào nghĩa vụ cũ rồi coi đã được đồng ý.

**Một phản hồi giá cũ đến sau phản hồi mới:** giao diện không được ghi đè Q18 bằng Q17 chỉ vì phản hồi Q17 đến muộn hơn. Màn hình cần biết bản đang hiển thị, bản khách đã xác nhận và bản được chấp nhận cho đơn.

### 7.3. Trạng thái yêu cầu đặt khi chưa biết kết quả

Khi mất phản hồi, có thể đơn đã chấp nhận nhưng trình duyệt chưa biết. Khách cần thấy trạng thái đang xác minh và cách lấy lại kết quả, thay vì bị hướng dẫn lập tức bấm một lần mua mới.

Gửi lại cùng ý định và cùng nội dung phải không tạo hiệu ứng mới. Gửi cùng ý định nhưng đổi nội dung quan trọng cần bị phân biệt, không âm thầm dùng một phần bản cũ và một phần bản mới. Nếu ý định trước đã chấp nhận O18, thay số lượng thuộc luồng sửa hoặc một lần mua khác có ý thức, không thuộc thao tác phục hồi phản hồi.

## 8. Giữ hàng, lượt ưu đãi và điểm mà không tạo cam kết nửa vời

### 8.1. Một quyết định chấp nhận cần nhất quán trên nhiều nguồn lực

Giả sử đơn cần A:1, B:2 và một lượt mã. Không thể thông báo chấp nhận đủ đơn khi chỉ giữ được A và lượt mã còn B đã bị người khác lấy. Phải có kết quả nghiệp vụ rõ ràng:

- Chấp nhận đủ phạm vi khách đã đồng ý và ghi nhận tất cả lượng giữ cần thiết; hoặc
- Chưa chấp nhận, giải phóng phần đã giữ theo cơ chế bảo đảm rồi yêu cầu khách chọn phương án khác; hoặc
- Chấp nhận một phạm vi khác **chỉ sau** khi khách đồng ý báo giá/phương án mới đó.

Không nhất thiết mọi hệ thống thực hiện một giao dịch kỹ thuật duy nhất. Nhưng với người mua và vận hành, không được tồn tại một kết quả “đã chấp nhận đủ” trong khi nguồn lực chưa đủ và không có nghĩa vụ xử lý được định nghĩa.

Nếu giải phóng đang chờ, phần ấy vẫn phải được theo dõi. Không báo đã trả lại lượt/điểm vào khả dụng trong khi chưa xác nhận, cũng không giữ vô thời hạn mà không có cơ chế phục hồi.

### 8.2. Nhánh hàng cuối

Nhánh độc lập từ trước khi O18 được chấp nhận: tồn B chỉ có hai, một khách khác đã giữ một B, nên còn một. O18 cần hai B. Việc Q18 vẫn còn trong 60 giây không tự sinh thêm B.

Cửa hàng không chấp nhận O18 đủ hai B. Nếu đề nghị giảm còn một B, cần tính lại: nền hàng là 800.000đ; Bạc giảm 40.000đ; hàng thực trả 760.000đ; M50 hết hạn; không đủ ngưỡng hỗ trợ giao 900.000đ; phí khách chịu 30.000đ. Tổng phương án mới là 790.000đ. Chỉ giữ A:1/B:1 và tạo đơn theo phương án đó khi khách đồng ý, không đơn giản bớt 190.000đ khỏi Q18 để ra 760.000đ.

### 8.3. Nhánh lượt cuối và yêu cầu gửi lại

Với một mã còn hiệu lực nhưng chỉ còn một lượt, hai giỏ có thể cùng được hiển thị “dự kiến áp mã”. Tại mốc giữ/dùng đã định, chỉ một quyết định được chiếm lượt cuối. Giỏ còn lại phải nhận kết quả không đủ lượt và một báo giá mới, hoặc một phương án khác khách chọn.

Nếu người thắng gửi lại cùng yêu cầu, họ không tiêu thêm lượt. Nếu người thua gửi lại sau một lỗi phản hồi, hệ thống phải phân biệt “quyết định trước là không được lượt” với “chưa rõ đã giữ hay chưa”. Không suy trạng thái chỉ từ việc hiện tại lượt khả dụng bằng 0.

### 8.4. Nhánh điểm hết hạn

Ví dụ độc lập, không gộp vào O18: tài khoản có 2.000 điểm; 1.500 điểm hết hiệu lực đúng 12:00 và 500 điểm còn hiệu lực sau đó. Cửa hàng quy định 100 điểm đổi giảm 1.000đ, theo bước 100 điểm; giỏ chỉ dự tính và chưa giữ điểm.

Lúc 11:59:40 khách chọn đổi 1.000 điểm để giảm 10.000đ. Tại 12:00:05 chỉ còn 500 điểm khả dụng, nên không thể giữ đủ 1.000 điểm theo lựa chọn cũ. Cửa hàng có thể đề nghị dùng 500 điểm để giảm 5.000đ hoặc không dùng điểm, nhưng phải có bản giá và lựa chọn rõ ràng. Không tự bù 500 điểm thiếu bằng số dư mua hàng; không âm thầm tăng tiền ngoài thêm 5.000đ.

Nếu có chính sách giữ điểm trước hạn, cần nêu rõ điểm đã giữ được sử dụng qua biên hạn hay bị vô hiệu. Không lấy quy tắc của điểm chưa giữ áp ngược cho điểm đã được bảo lưu, và không mặc định giữ điểm làm gia hạn vô hạn cho cả lô.

## 9. Sau chấp nhận: đừng mở lại phép tính quyền một cách tùy tiện

### 9.1. Thanh toán đến sau không tự thay mốc chốt

O18 đã được chấp nhận và giữ đủ hàng. Khách trả trong hạn 15 phút thì dùng cam kết O18; việc hạng đổi trong khoảng ấy không phải lý do tự tăng hoặc giảm giá của O18.

Nhánh độc lập: nếu giữ hàng hết hạn trước khi thanh toán được xác nhận, cần xác định đơn còn được khôi phục theo điều kiện nào. Một khoản thu đến muộn không tự khôi phục tồn đã giải phóng, không tự lấy lại lượt đã được đơn khác dùng và không tự cho phép giao vượt tồn.

Kết quả có thể là khôi phục khi kiểm tra đủ điều kiện theo chính sách bảo lưu có căn cứ, chờ khách chọn báo giá mới nếu được phép, hoặc xử lý hoàn khoản thu thừa/không thể thực hiện. Phải tách **đã nhận tiền** khỏi **đã có khả năng thực hiện đơn**. Không âm thầm chuyển một báo giá đã hết hiệu lực thành đơn khác với số tiền bổ sung chưa được khách chấp nhận.

### 9.2. Hủy và trả một phần dùng bản của chính đơn

Với O18, trả một B bắt đầu từ phân bổ 190.000đ. Không lấy Q17 còn nằm trong giỏ, không áp M50 hiện đang có một đợt mới và không dùng hạng của ngày trả để tính lại phần đã mua.

Nếu chính sách có thu hồi hỗ trợ giao hoặc điều chỉnh quyền sau trả, phải mô tả nó thành một quyết định riêng có căn cứ và cách phân bổ rõ. Không mặc định mọi quyền đều được giữ, cũng không mặc định mọi quyền đều mất khi giá trị hàng còn giữ xuống dưới ngưỡng.

Ví dụ chính đã quy định không truy thu hỗ trợ giao khi trả một phần. Vì thế sau trả B, giữ lại A+B bằng 760.000đ là kết quả đúng của ca chính; không cộng lại 30.000đ giao rồi hoàn chỉ 160.000đ.

### 9.3. Khôi phục quyền và hoàn tiền không phải một thao tác

Hủy đơn có thể giải phóng một lượt đã giữ nhưng chưa dùng; một đơn đã thực hiện rồi trả hàng có thể không được khôi phục lượt. Quy tắc phụ thuộc trạng thái quyền và chính sách, không phụ thuộc riêng việc “đã hoàn tiền”.

Với điểm, cần phân biệt trả lại điểm đã đổi với thu hồi điểm tích từ đơn. Với số dư, phải biết đó là nguồn đã chi trả thực sự hay một quyền khuyến mãi. Hồ sơ phải tránh tình trạng vừa hoàn tiền theo toàn giá trị hàng vừa trả lại toàn bộ nguồn giảm, làm khách nhận hơn phần được phép.

## 10. Dữ liệu và đầu ra để giải thích cùng một quyết định

### 10.1. Bản ghi nghiệp vụ tối thiểu

| Nhóm dữ kiện | Nội dung cần giữ theo giao dịch | Dùng để trả lời |
|---|---|---|
| Nhận diện mua | Ý định đặt, đơn đã chấp nhận, bản giỏ và bản báo giá | Lần gửi lại có thuộc cùng lần mua không? |
| Chủ thể quyền | Khách/chủ thể hưởng theo chính sách, kỳ nhóm/hạng đã dùng | Vì sao được Vàng hoặc Bạc tại mốc xét? |
| Chính sách | Phiên bản, khoảng hiệu lực, thứ tự tính, mốc kiểm tra | Vì sao mã hoặc hỗ trợ giao còn/không còn? |
| Giá và lượng | Đơn vị hàng, giá nền, từng lớp giảm, phân bổ, tiền thực trả | Vì sao một B được hoàn 190.000đ? |
| Cam kết | Thời điểm chấp nhận, phạm vi bảo lưu, thời hạn, xác nhận khách | Khách đã đồng ý bản 900.000 hay 950.000đ? |
| Nguồn lực | Giữ hàng/quyền/điểm, lượng, liên kết, hạn giữ, trạng thái | Có đang chiếm nguồn lực cho một đơn chưa chấp nhận không? |
| Tiền | Nghĩa vụ thu, khoản thu/hoàn đã xác nhận, đang xử lý và đối soát | Mất phản hồi có gây thu hoặc hoàn lặp không? |
| Thay đổi | Bản trước/sau, lý do chênh lệch, phương án khách chọn | Hệ thống đã giải thích và xin xác nhận điều gì? |

Giữ dữ liệu đủ dùng, không sao chép toàn bộ hồ sơ cá nhân chỉ để lưu nhãn hạng. Người vận hành cần xem căn cứ quyền và giao dịch liên quan; không cần mặc nhiên xem mọi lịch sử riêng tư của khách ở các kênh khác.

### 10.2. Ba bề mặt cần khớp nhau

**Giỏ và màn hình kiểm tra:** phân biệt dự tính với đã cam kết; hiển thị lý do đổi và hành động tiếp theo; không xóa sạch mã khách đã nhập mà không giải thích.

**Đơn và lịch sử khách:** thể hiện kết quả đã chấp nhận, không tự cập nhật thành mức giảm hiện hành. Nếu có điều chỉnh sau mua thì hiện riêng điều chỉnh, không sửa mất bản gốc.

**Công cụ vận hành:** xem được trạng thái chưa xác định, quyền đang giữ, phần giải phóng chờ và hồ sơ hoàn liên quan. Một nút xử lý lại không được tự tạo thêm khoản thu/hoàn hoặc giữ mới khi chưa biết kết quả lần trước.

### 10.3. Sơ đồ quyết định từ giỏ đến đơn

```mermaid
flowchart TD
    A["Khách gửi ý định đặt cùng bản giỏ và báo giá"] --> B{"Ý định này đã được chấp nhận?"}
    B -->|"Đã có"| C["Trả đơn hoặc trạng thái của cùng lần mua"]
    B -->|"Chưa có"| D["Xác minh quyền có hiệu lực và tính theo từng dòng"]
    D --> E{"Đủ dữ kiện để quyết định?"}
    E -->|"Chưa rõ"| F["Chờ xác minh hoặc đề nghị phương án khác để khách chọn"]
    E -->|"Đủ"| G{"Bản khách đồng ý còn phù hợp?"}
    G -->|"Không"| H["Hiển thị chênh lệch và tạo bản chờ xác nhận mới"]
    H --> I{"Khách chấp nhận đúng bản mới?"}
    I -->|"Không"| J["Không chấp nhận đơn và giải phóng giữ tạm đúng quy tắc"]
    I -->|"Có"| D
    G -->|"Có"| K["Phân xử giữ đủ hàng và quyền cần thiết"]
    K --> L{"Giữ đủ đúng phạm vi?"}
    L -->|"Không"| M["Theo dõi giải phóng phần giữ và đề nghị báo giá phù hợp"]
    M --> H
    L -->|"Có"| N["Chấp nhận một đơn với bản giá và quyền lịch sử"]
    N --> O["Thu tiền và thực hiện trong điều kiện đã chốt"]
    O --> P["Hủy hoặc trả theo dòng và phần lượng của đơn"]
```

Sơ đồ không có nghĩa có thể lặp vô hạn để ép khách chấp nhận. Khi báo giá liên tục thay đổi hoặc nguồn quyền chưa xác minh được, cần thông báo rõ chưa thể chấp nhận và giữ trạng thái có thể phục hồi. Cạnh từ xác nhận quay lại kiểm tra nhằm tránh dùng một xác nhận đã lỗi thời, không phải để tự đổi chính sách sau mỗi vòng.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

Các ca dưới đây dùng dữ kiện ở mục 6 khi có nhắc Q17/O18. Những ca thay đổi một điều kiện là nhánh độc lập, không cộng tiền và lượng giữa các ca.

| Mã | Tình huống | Kết quả cần quan sát |
|---|---|---|
| AC01 | Xem Q17 lúc 11:59:40 | Giảm Vàng 80.000đ, M50 50.000đ, hàng 870.000đ, phí 30.000đ, tổng 900.000đ; chưa giữ lượt/hàng |
| AC02 | Kiểm tra lại đúng 12:00:00 | Vàng và M50 không còn hiệu lực theo khoảng kết thúc loại trừ; không chờ đến 12:00:01 mới áp biên |
| AC03 | Q18 lúc 12:00:05 | Bạc giảm 50.000đ, không M50, hàng 950.000đ, phí khách 0đ, tổng 950.000đ |
| AC04 | Tổng tăng từ Q17 sang Q18 | Giải thích cả thay đổi giảm hạng, mã và hỗ trợ giao; chưa tự thu mức tăng |
| AC05 | Khách không chấp nhận Q18 | Không tạo cam kết đơn 950.000đ; không giữ vô thời hạn tài nguyên tạm |
| AC06 | Khách chấp nhận Q18 và đủ điều kiện cuối | Một đơn O18 với A 570.000đ, mỗi B 190.000đ; giữ A:1/B:2 đúng một lần |
| AC07 | Gửi lại cùng ý định trong khi chấp nhận đang xử lý | Một kết quả ổn định hoặc trạng thái đang xác minh; không tạo đơn/giữ/lượt phụ |
| AC08 | Gửi lại sau khi O18 đã chấp nhận | Trả chính O18; không bắt đầu một lần mua mới từ Q17 |
| AC09 | Cùng ý định nhưng đổi số lượng khi gửi lại | Không ghép lượng mới vào bản đã đồng ý; nhận diện xung đột hoặc luồng sửa phù hợp |
| AC10 | Nhánh M50 còn hiệu lực sau 12:00 | Tổng vẫn 900.000đ nhưng A 540.000đ, mỗi B 180.000đ, phí 0đ; bản quyền và phân bổ mới được hiển thị |
| AC11 | Phản hồi Q17 đến sau Q18 | Không làm màn hình quay lại giá cũ hoặc ghi nhận khách đã đồng ý Q17 thay cho Q18 |
| AC12 | Khách sửa địa chỉ có ảnh hưởng phí | Báo giá lại đúng vùng và quyền hỗ trợ; xác nhận cũ không phủ điều kiện mới |
| AC13 | Không xác minh được hạng | Trạng thái chưa xác định, không tự coi Bạc hoặc tự cấp Vàng; phương án thay thế cần lựa chọn rõ |
| AC14 | Nguồn hạng nhận tin muộn nhưng hiệu lực đã biết là 12:00 | Quyết định trước chấp nhận theo căn cứ thời gian đúng; ghi nhận vấn đề dữ liệu, không lấy giờ nhận tin thay giờ hiệu lực |
| AC15 | Nhánh B chỉ còn một khi đơn cần hai | Không chấp nhận đủ hai B; đề nghị A:1/B:1 tổng 790.000đ và chờ đồng ý |
| AC16 | Hai giỏ tranh một lượt mã còn hiệu lực | Chỉ một quyết định giữ/dùng lượt cuối; giỏ còn lại nhận kết quả/báo giá không mã đúng chính sách |
| AC17 | Giữ được lượt nhưng không giữ đủ hàng | Không thông báo chấp nhận đủ; phần giữ được giải phóng hoặc có trạng thái phục hồi theo dõi được |
| AC18 | Nhánh 1.000 điểm đã chọn nhưng chỉ còn 500 khả dụng | Không dùng đủ 1.000; đưa lựa chọn 500 hoặc không dùng cùng số tiền tương ứng; không tự đổi sang số dư |
| AC19 | Đơn đã chấp nhận, hạng đổi trước thanh toán trong hạn | Không tự đổi giá hoặc yêu cầu trả thêm chỉ vì hạng hiện tại khác |
| AC20 | Thanh toán xác nhận sau hết hạn giữ, hàng đã thuộc khách khác | Không hồi sinh tồn hoặc lượt giả; tách khoản đã thu khỏi khả năng thực hiện và xử lý ngoại lệ đúng chính sách |
| AC21 | O18 đã thu 950.000đ, trả hợp lệ một B | Hạn mức hoàn theo dòng là 190.000đ; không dùng 174.000đ của Q17 hoặc giá niêm yết 200.000đ |
| AC22 | Hoàn 190.000đ còn chờ rồi cùng yêu cầu được gửi lại | Khoản đang xử lý vẫn chiếm hạn mức; không phát sinh thêm khoản hoàn đầy đủ |
| AC23 | Kết quả hoàn thành công đến hai lần | Chỉ ghi hoàn 190.000đ; tiền ròng 760.000đ và lượng trả một B |
| AC24 | Có cập nhật hạng hồi tố sau khi O18 đã chấp nhận | Không sửa mất bản lịch sử hoặc tự thu bổ sung; chuyển nhánh đối soát/ngoại lệ có thẩm quyền nếu cần |

Các tiêu chí cần kiểm tra cả màn hình và kết quả giao dịch. Chỉ nhìn tổng tiền ở màn hình thành công không phát hiện được lượt mã bị giữ hai lần, hàng bị giữ thừa hoặc phân bổ hoàn đang dùng Q17.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả cụ thể | Cách sửa yêu cầu |
|---|---|---|
| Coi thêm giỏ là đã bảo lưu ưu đãi | Cấp M50 sau khi hết hiệu lực dù chưa có cam kết giữ | Nêu rõ giỏ là dự tính và mốc giữ/dùng từng quyền |
| Chỉ ghi “kiểm tra lại khi tạo đơn” | Mỗi bộ phận hiểu tạo đơn ở một thời điểm | Định nghĩa kết quả chấp nhận, phân biệt số tham chiếu và cam kết |
| Dùng nhóm hiện tại cho mọi bước | Đơn đang thực hiện bị tăng tiền khi khách hết kỳ hạng | Lưu bản hạng/chính sách tại mốc chấp nhận và dùng lịch sử |
| Dùng thời gian nhận tin thay hiệu lực | Cấp sai quyền trong khoảng đồng bộ chậm | Tách thời gian hiệu lực, nhận biết và quyết định |
| Chỉ so tổng cũ với tổng mới | Bỏ sót thay đổi từ B 174.000đ sang 180.000đ khi cùng tổng 900.000đ | So theo dòng, quyền, phí, nguồn trả và điều kiện trọng yếu |
| Âm thầm tăng số phải thu | Khách bị tính giá chưa từng đồng ý | Bản chênh lệch rõ và hành động xác nhận đúng phiên bản |
| Tự dùng tối đa điểm còn lại | Thay lựa chọn tiêu điểm của khách | Đề nghị phương án có báo giá và để khách chọn |
| Giữ lượt mã nhưng bỏ qua giữ hàng | Khách khác mất lượt dù đơn không thể thực hiện | Quy định nhất quán chấp nhận/không chấp nhận và theo dõi giải phóng |
| Coi mất phản hồi là thất bại hoàn toàn | Gửi lại tạo đơn, thu tiền hoặc giữ lần hai | Phục hồi theo cùng ý định và trạng thái chưa xác định |
| Dùng nút cũ cho bản giá mới | Suy ra sự đồng ý cho mức tiền khách chưa thấy | Ràng buộc xác nhận với bản giỏ/báo giá và phạm vi |
| Khôi phục đơn chỉ vì tiền đến muộn | Bán vượt tồn hoặc cấp lại lượt đã dùng nơi khác | Kiểm tra khả năng thực hiện và đi nhánh ngoại lệ rõ |
| Trả một phần theo bản giỏ còn lưu | Hoàn B 174.000đ thay vì 190.000đ ở O18 | Dùng phân bổ của đơn đã chấp nhận, đúng đơn vị và lịch sử hoàn |
| Tự thu hồi mọi hỗ trợ sau trả | Hoàn thiếu 30.000đ dù ca chính không cho truy thu giao | Tách chính sách hậu mãi khỏi xét quyền trước mua |
| Sửa trực tiếp bản gốc khi có điều chỉnh | Không còn giải thích được khách đã đồng ý và trả gì | Giữ bản lịch sử, ghi điều chỉnh/ngoại lệ riêng có căn cứ |

## Bài thực hành

### Bài 1. Hai báo giá và một quyền hết hạn

Một giỏ độc lập có X: một món 500.000đ và Y: hai món 250.000đ mỗi món. Hạng Kim giảm 12%, trần 90.000đ; hạng Bạc giảm 4%, trần 60.000đ. Khách chuyển từ Kim sang Bạc đúng 18:00. Mã N40 giảm 40.000đ khi hàng sau giảm hạng còn ít nhất 900.000đ; mã hết hiệu lực đúng 18:00. Phí giao 25.000đ; hỗ trợ đủ phí nếu hàng sau cả hai lớp giảm từ 950.000đ trở lên. Mọi thời điểm theo UTC+7. Các dòng đều đủ điều kiện; phân bổ giảm theo tỷ trọng giá trị dòng ở nền tương ứng. Giỏ chưa bảo lưu quyền.

1. Tính tiền từng dòng, mỗi Y, phí và tổng lúc 17:59:30.
2. Tính lại lúc 18:00:00 và giải thích chênh lệch theo từng lớp.
3. Nếu khách chỉ đồng ý bản trước 18:00, cửa hàng được tự thu tổng mới hay không?
4. Sau khi khách đồng ý bản mới, đơn đã thu đủ và được trả một Y, tính số hoàn. Giả định không thu hồi hỗ trợ giao và không có phí trả.

<details>
<summary>Phần tự đối chiếu bài 1</summary>

Trước 18:00: nền 1.000.000đ, giảm Kim lý thuyết 120.000đ nhưng trần 90.000đ. X và dòng hai Y mỗi bên chiếm 50%, nhận giảm 45.000đ. Hàng còn 910.000đ, đủ N40; X và dòng Y mỗi bên nhận 20.000đ mã. X thực trả 435.000đ, hai Y 435.000đ, mỗi Y 217.500đ. Hàng 870.000đ không đủ hỗ trợ giao 950.000đ, phí 25.000đ, tổng 895.000đ.

Đúng 18:00: Bạc giảm 4% × 1.000.000 = 40.000đ, mỗi dòng nhận 20.000đ. X 480.000đ, hai Y 480.000đ, mỗi Y 240.000đ; N40 hết hạn nên không giảm thêm. Hàng 960.000đ đủ hỗ trợ giao, phí khách 0đ, tổng 960.000đ. Giảm hàng ít hơn 90.000đ nhưng phí khách giảm 25.000đ; tổng tăng 65.000đ.

Không tự thu 960.000đ bằng sự đồng ý cho bản 895.000đ. Cần cho khách xem thay đổi và chấp nhận đúng bản mới, rồi kiểm tra cuối và cam kết nguồn lực cần thiết.

Sau khi đơn mới đã thu đủ và khách được trả một Y, hạn mức hoàn hàng của đơn vị ấy là 240.000đ. Sau hoàn tiền ròng 720.000đ = X 480.000 + một Y 240.000; phí khách đã chốt 0đ và không bị truy thu theo giả định.

</details>

### Bài 2. Chỗ giữ cuối và yêu cầu không biết kết quả

Tình huống độc lập: mã L30 giảm 30.000đ, còn hiệu lực và chỉ còn một lượt cho toàn chương trình. Hai khách K và M đều có giỏ A: một món 300.000đ, B: một món 200.000đ. Mã áp lên cả hai dòng sau giá nền, không có giảm khác; phí giao 20.000đ không được hỗ trợ. Có một A và hai B để phục vụ. Hai giỏ mới chỉ hiển thị dự kiến đủ mã và hàng.

K gửi yêu cầu đặt với bản có mã nhưng không nhận phản hồi. Lịch sử nghiệp vụ sau đó xác nhận yêu cầu K đã được chấp nhận, giữ A:1/B:1 và dùng đúng lượt L30 theo chính sách của tình huống. K chưa trả tiền. M đồng thời gửi yêu cầu đặt. K gửi lại cùng ý định vì lo chưa tạo đơn.

1. Tính số tiền theo dòng và tổng của đơn K đã chấp nhận.
2. M có thể được chấp nhận đủ A+B với mã không? Phân biệt hai lý do thiếu.
3. K gửi lại phải nhận kết quả gì, và những hiệu ứng nào tuyệt đối không được lặp?
4. Nếu chỗ giữ của K hết hạn theo chính sách, A được giải phóng và M đã giữ A, rồi khoản trả của K mới đến, cần những quyết định nghiệp vụ nào? Không tự giả định được khôi phục đơn.

<details>
<summary>Phần tự đối chiếu bài 2</summary>

L30 phân bổ A 18.000đ và B 12.000đ theo tỷ lệ 60%:40%. A thực trả 282.000đ, B 188.000đ, tiền hàng 470.000đ; cộng phí 20.000đ, K phải trả 490.000đ.

M không được chấp nhận đủ giỏ có mã: A khả dụng bằng 0 do K giữ, và lượt L30 không còn theo chính sách đã dùng. Hai lý do phải được phân biệt; có B còn lại không làm toàn giỏ đủ khả năng thực hiện. Nếu đề nghị phương án chỉ B hoặc không mã, phải báo giá riêng để M chọn, không tự biến yêu cầu A+B của M thành đơn B.

K gửi lại cùng ý định nhận cùng đơn hoặc trạng thái thanh toán của nó. Không tạo thêm đơn, không giữ thêm A/B, không tiêu thêm lượt mã và không mở thêm nghĩa vụ thu 490.000đ chỉ vì yêu cầu lặp. Nếu kết quả còn chưa xác định thì giữ trạng thái xác minh, không đoán là thất bại.

Khoản trả K đến sau hết hạn cần đối chiếu đúng giao dịch và đúng ý định. Xác nhận số đã thu và kết quả chỗ giữ; kiểm tra chính sách khôi phục và khả năng thực hiện hiện tại; không lấy A đã cam kết cho M hoặc tự khôi phục lượt L30. Nếu không thể thực hiện, phải đi phương án xử lý khoản thu và thông báo/cho khách chọn theo chính sách. Mọi báo giá thay thế, nghĩa vụ trả thêm hoặc thay hàng cần căn cứ đồng ý riêng. Nhánh này không có một kết quả tiền hoàn duy nhất nếu chưa biết chính sách phục hồi, nhưng chắc chắn không được vừa coi đơn K đã thực hiện đủ vừa coi A đã thuộc M.

</details>

### Bài 3. Đặc tả khoảng hiệu lực, đổi nguồn quyền và trả một phần

Tình huống độc lập để viết đặc tả: khách T mua P: một món 400.000đ và Q: hai món 150.000đ mỗi món. Đến trước 10:00 khách hạng Vàng, giảm 10% không trần trên cả hai dòng; từ đúng 10:00 chuyển Bạc giảm 5%. Không có mã. Phí giao 20.000đ, không có hỗ trợ. Điểm đổi theo mô hình giảm giá sau giảm hạng, 100 điểm giảm 1.000đ; các bước hợp lệ là 100 điểm. Giảm từ điểm phân bổ theo tỷ trọng tiền dòng sau giảm hạng.

Lúc 09:59:40, giỏ chọn đổi 1.000 điểm, tổng khả dụng có 1.200 điểm. Trong số này 800 điểm hết hạn đúng 10:00; 400 điểm còn hiệu lực. Chưa có chỗ giữ điểm. Lúc 10:00:05 khách xem lại. Sau khi được giải thích, khách chọn dùng 400 điểm và đồng ý bản mới. Giả định tại mốc chấp nhận đủ tồn P:1/Q:2 và đủ 400 điểm; sau đó đơn thu đủ, giao đủ. Khi trả một Q, chính sách hoàn tiền hàng thực trả theo đơn vị và trả lại phần điểm đã đổi phân bổ cho Q; không truy thu phí. Trong bộ số này phân bổ điểm phải theo **số điểm nguyên**, không tự sinh điểm lẻ. Quy tắc phần dư: lấy phần nguyên, phần dư cấp theo phần lẻ giảm dần; hòa thì theo thứ tự P, Q-1, Q-2 đã chốt.

1. Tính tổng dự tính lúc 09:59:40 và phương án sau 10:00 khi khách chọn 400 điểm.
2. Phân bổ 400 điểm xuống P, Q-1, Q-2 và tiền giảm tương ứng. Chỉ dùng các bước 100 điểm cho lựa chọn tổng; phân bổ trong đơn được phép theo từng điểm nguyên và mỗi điểm tương ứng 10đ.
3. Tính tiền mặt được hoàn và số điểm được trả khi trả Q-1. Tách hai sổ, không hoàn cả phần giảm điểm bằng tiền.
4. Viết các quyết định để xử lý: tab cũ gửi 1.000 điểm; hai tab đồng thời dùng cùng 400 điểm; kết quả hoàn đến hai lần; dữ liệu đổi hạng đến muộn sau khi đã chấp nhận.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

Trước 10:00: hàng 700.000đ giảm Vàng 70.000đ còn 630.000đ. Dự tính đổi 1.000 điểm giảm 10.000đ; hàng thực trả 620.000đ, cộng giao 20.000đ thành 640.000đ. Chưa có nghĩa 1.000 điểm đã được bảo lưu.

Sau 10:00: Bạc giảm 35.000đ, hàng sau hạng là 665.000đ. Chỉ còn 400 điểm khả dụng, khách chọn đổi cả 400 điểm giảm 4.000đ. Hàng thực trả 661.000đ, cộng phí giao 20.000đ thành 681.000đ. Tổng tăng 41.000đ so với dự tính: giảm hạng ít đi 35.000đ, giảm từ điểm ít đi 6.000đ.

Sau hạng: P 380.000đ, Q-1 và Q-2 mỗi đơn vị 142.500đ. Tỷ trọng bằng 4:1,5:1,5 trên tổng 7. Phân bổ 400 điểm lý tưởng là P 228,571428… điểm, mỗi Q 85,714285… điểm. Lấy nguyên được 228/85/85, còn hai điểm dư. Hai Q có phần lẻ lớn hơn P, nên kết quả P 228 điểm, Q-1 86, Q-2 86. Tổng đúng 400 điểm. Tương ứng giảm P 2.280đ, mỗi Q 860đ; P thực trả 377.720đ, mỗi Q 141.640đ; tổng hàng 661.000đ.

Trả Q-1: hoàn tiền hàng thực trả 141.640đ và trả lại 86 điểm theo chính sách, không hoàn 142.500đ bằng tiền đồng thời trả 86 điểm. Điểm được trả vào trạng thái/hạn dùng nào cần chính sách hoàn điểm cụ thể; không tự bịa một kỳ hạn mới. Tiền ròng sau hoàn tiền là 539.360đ = P 377.720 + Q-2 141.640 + phí 20.000; phần 86 điểm hoàn và 314 điểm còn tiêu phải được ghi riêng.

Tab cũ mang lựa chọn 1.000 điểm không đủ điều kiện; không tự trừ vượt khả dụng hoặc tự thu 681.000đ dựa vào sự đồng ý cho bản 640.000đ. Hai tab cùng một ý định phải phục hồi một kết quả; hai ý định khác nhau cạnh tranh cùng 400 điểm thì chỉ lượng đủ khả dụng mới được giữ, không âm điểm. Kết quả hoàn đến hai lần chỉ tạo một khoản 141.640đ và một lần trả 86 điểm cho Q-1. Dữ liệu hạng đến muộn cần phân biệt trước hay sau mốc chấp nhận; không sửa mất bản đơn đã chốt mà phải đối soát theo căn cứ hiệu lực và cơ chế ngoại lệ phù hợp.

</details>

### Bài 4. Thiết kế bản thay thế khi vừa đổi quyền vừa thiếu một đơn vị

Tình huống độc lập: khách U mua P: một món 450.000đ và Q: ba món 150.000đ mỗi món. Hạng Vàng giảm 10%, Bạc giảm 5%, đều không trần và áp trên mọi đơn vị. Khách chuyển Vàng sang Bạc đúng 20:00 theo UTC+7. Mã D30 giảm 30.000đ nếu hàng sau giảm hạng từ 800.000đ, mã hết hiệu lực đúng 20:00. Phí giao 30.000đ; hỗ trợ đủ phí nếu hàng sau hạng và mã từ 800.000đ. Phân bổ các lớp giảm theo tỷ trọng tiền của các đơn vị đủ điều kiện; không dùng điểm/số dư và không có phí/thuế khác. Giỏ chỉ dự tính, bản kiểm tra chưa giữ hàng hoặc bảo đảm quyền.

Lúc 19:59:40, V1 hiển thị P:1/Q:3. Lúc 20:00:05, V2 vẫn là P:1/Q:3 nhưng phải xét quyền hiện hành. Trước khi chấp nhận, khách khác giữ một Q trong nguồn ban đầu P:1/Q:3, nên chỉ còn P:1/Q:2. Cửa hàng đề nghị V3 với P:1/Q:2. U đồng ý V3, kiểm tra cuối đủ điều kiện và đơn O-U được chấp nhận một lần, thu đủ, giao đủ. Sau đó U trở lại Vàng nhưng được nhận trả đúng Q-1; chính sách dùng phân bổ đơn gốc, không tính lại giá hàng còn giữ, không hoàn phí giao và không thu phí trả. Lệnh hoàn đang chờ khi U gửi lại hồ sơ trả.

1. Lập bảng tiền của V1, V2, V3: giảm hạng, mã, tiền từng đơn vị, phí khách chịu và tổng; giải thích chênh lệch giữa các bản.
2. Lập sổ ít nhất năm mốc từ xem V1 đến O-U được giao; chỉ ra bản giỏ/báo giá khách đồng ý và khi nào hàng thật sự được giữ. Nếu đã giữ P nhưng kết quả giữ Q chưa rõ, được thông báo chấp nhận đủ hay chưa?
3. Đặc tả cách xử lý tab cũ gửi V2, U gửi lại cùng ý định V3 sau mất phản hồi và cùng ý định nhưng đổi Q từ hai thành ba; không trộn phục hồi kết quả với sửa đơn.
4. Tính quyền hoàn Q-1, số tiền ròng sau hoàn thành công; mô tả trạng thái khi hoàn còn chờ và kết quả thành công bị gửi hai lần.
5. Viết bốn tiêu chí Given–When–Then phủ biên 20:00, thiếu Q, đồng ý sai phiên bản và hoàn gửi lại; mỗi tiêu chí phải có con số hoặc trạng thái quan sát được.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

**1. Ba bản giá:** nền V1/V2 là 900.000đ, còn nền V3 là 750.000đ. Không gộp việc thiếu một Q vào phép tính chỉ đổi hạng.

| Khoản | V1: Vàng, P:1/Q:3 | V2: Bạc, P:1/Q:3 | V3: Bạc, P:1/Q:2 |
|---|---:|---:|---:|
| Giảm hạng | 90.000đ | 45.000đ | 37.500đ |
| Hàng sau hạng | 810.000đ | 855.000đ | 712.500đ |
| Giảm D30 | 30.000đ | 0đ, hết hiệu lực | 0đ, hết hiệu lực |
| P thực trả | 390.000đ | 427.500đ | 427.500đ |
| Mỗi Q thực trả | 130.000đ | 142.500đ | 142.500đ |
| Tiền hàng thực trả | 780.000đ | 855.000đ | 712.500đ |
| Phí khách chịu | 30.000đ | 0đ | 30.000đ |
| Tổng đề nghị/đã chốt | 810.000đ | 855.000đ | 742.500đ |

V1 phân bổ giảm hạng P 45.000đ, mỗi Q 15.000đ; D30 tiếp tục P 15.000đ, mỗi Q 5.000đ. V2 tăng 45.000đ so với V1: mất 45.000đ giảm hạng và 30.000đ mã nhưng được hỗ trợ giao thêm 30.000đ. V3 ít hơn V2 112.500đ, không phải 142.500đ, vì bớt một Q làm mất hỗ trợ giao 30.000đ. Ngưỡng được xét trên đúng tiền hàng của từng bản.

**2. Sổ mốc mẫu:** xem V1: chưa giữ; xem V2: chưa giữ, chưa được chấp nhận bằng đồng ý V1; phát hiện thiếu Q: V2 không thể thực hiện đủ và cần V3; U đồng ý V3 và kiểm tra đủ: gắn ý định I-U với O-U, giữ P:1/Q:2 một lần; thu 742.500đ thành công: hàng vẫn được cam kết; xuất/giao: chuyển đúng lượng đã giữ sang đã xuất một lần. Bản được chốt là V3, không dùng V2 chỉ vì khách từng nhìn thấy nó.

Nếu giữ P rồi chưa biết kết quả Q, trạng thái là đang xác minh, không được báo chấp nhận đủ. Cần lấy lại kết quả giữ Q của cùng lần xử lý. Nếu thật sự không đủ thì không chấp nhận phạm vi cũ; giải phóng phần đã giữ theo kết quả được theo dõi và chỉ đề nghị phương án khác qua một bản mới. Không ghi P đã về khả dụng trong khi giải phóng P còn chờ.

**3. Ba loại yêu cầu:** tab cũ V2 không cho phép tạo O-U ba Q hoặc thu 855.000đ; trước chấp nhận phải yêu cầu xác nhận V3, còn sau chấp nhận cùng ý định phải trả O-U/V3. Gửi lại cùng I-U/V3 phục hồi một đơn và trạng thái thu của nó, không giữ thêm hoặc mở nghĩa vụ 742.500đ lần hai. Cùng I-U nhưng đổi sang ba Q là xung đột nội dung, không được chắp ba Q vào xác nhận hai Q; sau khi đã chấp nhận phải qua sửa đơn hoặc một ý định mua mới có chủ đích và đủ điều kiện.

**4. Hoàn và đối soát:** Q-1 của O-U có tiền thực trả 142.500đ; hạng Vàng ngày trả không đổi hạn mức ấy. Khi lệnh hoàn còn chờ, số đã thu là 742.500đ, hoàn thành công 0đ, nghĩa vụ hoàn đang xử lý 142.500đ. Gửi lại chỉ phục hồi hồ sơ đó. Khi thành công, hoàn lũy kế 142.500đ và tiền ròng 600.000đ = P 427.500đ + Q-2 142.500đ + phí giao 30.000đ. Thông báo thành công lặp không làm số hoàn thành 285.000đ hoặc ghi hai Q đã trả; hàng nhận về cần kết quả kiểm tra tồn riêng.

**5. Bốn GWT mẫu:** (a) Given giỏ chưa bảo lưu Vàng/D30, When xét đúng 20:00, Then V2 dùng Bạc, không D30, tổng 855.000đ; (b) Given chỉ còn Q:2, When yêu cầu V2 cần Q:3, Then không chấp nhận đủ, đề nghị V3 742.500đ chờ đồng ý; (c) Given chỉ đồng ý V2, When cửa hàng có V3 khác số lượng/phí, Then chưa tạo cam kết V3 cho tới khi U đồng ý đúng bản và kiểm tra cuối đạt; (d) Given hoàn Q-1 142.500đ còn chờ, When gửi lại hồ sơ rồi kết quả thành công đến hai lần, Then một khoản hoàn 142.500đ, một Q trả, tiền ròng cuối 600.000đ. Đây là tiêu chí nghiệp vụ cần triển khai và kiểm thử, không phải tuyên bố một hệ thống đã chạy đạt.

</details>

## Câu hỏi tự kiểm tra

1. Báo giá còn 60 giây có luôn chứng minh quyền và hàng đã được bảo lưu không?
2. Vì sao hai báo giá cùng tổng vẫn có thể cần khách xác nhận lại?
3. Thời gian nhận được thông tin đổi hạng khác thời gian hiệu lực như thế nào khi xét một đơn chưa chấp nhận?
4. Khi cùng ý định gửi lại nhưng số lượng khác, vì sao không thể vừa phục hồi đơn cũ vừa dùng số lượng mới?
5. Khoản thu đến sau hết hạn giữ chứng minh điều gì, và không chứng minh điều gì?
6. Khi trả một phần sau đổi hạng, căn cứ nào quyết định tiền hoàn và trạng thái nào phải tách khỏi “đã hoàn thành”?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Không.** Cần đọc đúng phạm vi bảo đảm và mốc giữ. Trong ca chính, 60 giây là thời hạn bản chờ xác nhận, vẫn phải xác minh tại chấp nhận; không sinh hàng hoặc lượt ưu đãi chỉ vì bản còn hạn.
2. **Vì quyền theo dòng, phí, nguồn chi trả hoặc điều kiện hậu mãi có thể khác.** Mục 6.5 cùng tổng 900.000đ nhưng mỗi B từ 174.000đ thành 180.000đ và hỗ trợ giao đổi 30.000đ; chỉ so tổng sẽ giấu thay đổi tiền hoàn.
3. **Giờ nhận tin là lúc hệ thống biết, còn hiệu lực là lúc quyền bắt đầu/kết thúc.** Khi có đủ căn cứ hiệu lực, đơn chưa chấp nhận phải dùng mốc xét đã quy định; không kéo dài Vàng tới giờ nhận tin. Nếu thiếu dữ kiện thì thể hiện chưa xác định, không đoán một hạng thay thế.
4. **Vì phục hồi cùng ý định phải bảo toàn nội dung đã quyết định.** Chắp lượng mới vào đơn cũ làm mất phạm vi đồng ý và có thể giữ/thu sai; cần nhận diện xung đột hoặc một luồng sửa/mua mới rõ ràng.
5. **Chứng minh có khoản tiền thực tế cần đối chiếu, không chứng minh còn đủ hàng hay còn quyền.** Phải xác định trạng thái giữ và chính sách khôi phục, sau đó thực hiện phương án có căn cứ; nếu không thực hiện được thì xử lý nghĩa vụ hoàn riêng, không hồi sinh tồn.
6. **Dùng phân bổ từng đơn vị và chính sách của đơn đã chấp nhận.** Tách quyền hoàn đã duyệt, lệnh hoàn đang xử lý và tiền hoàn đã xác nhận thành công; khoản còn chờ phải chiếm hạn mức để lần gửi lại không mở khoản thứ hai.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt dự tính giỏ, báo giá chờ và cam kết đơn; mỗi mức có phạm vi bảo lưu rõ.
- [ ] Nêu đúng mốc chấp nhận và điều kiện đạt; số tham chiếu không bị coi là cam kết đủ hàng.
- [ ] Kiểm tra ngay tại biên kết thúc loại trừ và tách thời gian hiệu lực, nhận biết, quyết định.
- [ ] Bản so sánh khớp từng đơn vị, các lớp giảm, phí và nguồn trả; có ca cùng tổng nhưng khác phân bổ.
- [ ] Sự đồng ý trỏ đúng giỏ/báo giá, số lượng và điều kiện; tab cũ không phủ bản mới.
- [ ] Khi hạng/mã/điểm chưa xác minh được, có trạng thái chưa rõ và đường phục hồi, không âm thầm bỏ hoặc cấp quyền.
- [ ] Phân xử hàng cuối/lượt cuối không vượt khả dụng; giữ dở và giải phóng chờ đều truy vết được.
- [ ] Gửi lại cùng ý định không tăng số đơn, lượng giữ, lượt dùng hoặc nghĩa vụ thu; đổi nội dung được phân biệt.
- [ ] Đã thu trong hạn vẫn giữ hàng được cam kết cho tới khi chuyển sang đã xuất, không trả nhầm về khả dụng.
- [ ] Thu muộn sau hết giữ không tự khôi phục nguồn lực; phương án thay thế/hoàn có căn cứ và trạng thái rõ.
- [ ] Hoàn từng đơn vị dùng phân bổ đơn gốc; điểm, lượt và hỗ trợ hậu mãi được xét theo chính sách riêng.
- [ ] Hoàn đang chờ chiếm hạn mức; kết quả lặp không tăng tiền/lượng trả; tiền ròng khớp hàng còn giữ và phí cam kết.

## Kết luận

Xử lý thay đổi quyền lợi không phải chọn giữa “giữ giá cũ bằng mọi giá” và “luôn lấy giá mới”. Cần xác định mức cam kết, mốc xét và phạm vi mỗi quyền; tính lại theo đúng dòng hàng; cho khách đồng ý với bản thực sự được chấp nhận; rồi giữ hàng và quyền một cách nhất quán. Sau đó, đơn đã chốt là căn cứ cho thực hiện và hoàn một phần, còn thay đổi về hạng, chương trình hoặc dữ liệu đến muộn phải được xử lý bằng quyết định rõ ràng thay vì viết lại lịch sử.

## Tài liệu tham khảo

Các nguồn sau dùng đối chiếu cách mô hình hóa kiểm tra giỏ, cảnh báo và yêu cầu lặp; mức giảm Vàng/Bạc, thời hạn và chính sách hoàn trong bài là dữ kiện riêng của tình huống, không phải mặc định của các nền tảng này.

1. [commercetools — Cart preparation and review](https://docs.commercetools.com/learning-implement-checkout/custom-checkout/cart-preparation-and-review). Tra cứu cập nhật giá/khuyến mãi, mã có thể mất hiệu lực sau khi thêm giỏ và kiểm tra quy tắc trước checkout; giúp lập danh sách việc phải xét lại trước cam kết.
2. [Shopify Storefront API — CartWarning](https://shopify.dev/docs/api/storefront/latest/objects/CartWarning). Tra cứu cách một thay đổi giỏ có thể hoàn tất nhưng vẫn trả cảnh báo với mã, thông điệp và đối tượng bị ảnh hưởng; dùng phân biệt thao tác thành công với quyền giảm còn áp dụng và thiết kế giải thích cụ thể.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu nguyên tắc gửi lại cùng yêu cầu mà không tạo hiệu ứng thứ hai và cách phân biệt nội dung khác; việc bảo toàn ý định đặt, giữ hàng và hoàn theo dòng vẫn cần đặc tả riêng, không được suy là do cổng tiền tự bảo đảm toàn bộ.
