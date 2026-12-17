# Ảnh hưởng của giao dịch phí bị đảo đến trạng thái hợp đồng

> Một khoản thu bị đảo làm thay đổi căn cứ đã dùng để xác nhận nghĩa vụ phí, nhưng không tự tạo ra kết luận rằng hợp đồng chưa từng có hiệu lực hoặc mọi yêu cầu quyền lợi đều bị từ chối. Phải nối giao dịch gốc, phần tiền thực sự bị ảnh hưởng, kỳ phí, quy tắc sản phẩm và dòng thời gian bảo vệ trước khi cập nhật trạng thái.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt đảo tiền ở nguồn thanh toán, đảo ghi nhận thu, sửa phân bổ, hoàn tiền và thông báo giao dịch trùng.
- Truy vết từ một bản đảo tới đúng bên mua, hợp đồng, phần bảo hiểm, kỳ phí và số tiền còn được công nhận.
- Tách thời điểm giao dịch, thời điểm có tác dụng nghiệp vụ và thời điểm hệ thống biết thông tin.
- Xác định kết quả tính lại nghĩa vụ phí mà không tự suy diễn thay đổi hiệu lực pháp lý của hợp đồng.
- Đặc tả xử lý bổ sung, tiền nộp thay thế, đảo một phần, phản hồi muộn và cập nhật đồng thời.
- Bàn giao tác động tới yêu cầu quyền lợi theo phiên bản có hiệu lực tại ngày sự kiện, không nhân đôi khấu trừ phí hoặc hạn mức.
- Viết tiêu chí nghiệm thu bảo toàn lịch sử, ngăn tác động trùng và giải thích được kết luận cho người có quyền.

## 1. Phạm vi: sửa căn cứ phí, không tùy ý viết lại bảo hiểm

Bài học tập trung vào phân tích nghiệp vụ khi một khoản tiền từng được coi là đủ để thanh toán phí sau đó bị đảo, bị điều chỉnh hoặc không còn đủ căn cứ công nhận. Đây không phải hướng dẫn kế toán tổng hợp, xử lý tranh chấp thẻ hoặc đánh giá một hợp đồng thực tế.

Câu hỏi cần giải quyết không chỉ là “còn bao nhiêu tiền?”, mà là:

1. Căn cứ thu nào đã thay đổi, và nguồn nào xác nhận thay đổi đó?
2. Phần tiền nào từng được sử dụng cho nghĩa vụ phí nào?
3. Sau tính lại, nghĩa vụ nào còn thiếu và từ mốc nào phải xem xét?
4. Quy tắc bảo vệ tương ứng cho kết quả gì ở từng thời điểm?
5. Những tác vụ, thông báo hoặc kết luận quyền lợi nào đã dùng căn cứ cũ?
6. Ai được chốt từng kết quả và phần nào còn đang chờ xác minh?

Không dùng trạng thái `REVERSED` của cổng thanh toán làm trạng thái hợp đồng. Một hệ thống có thể đồng thời ghi nhận khoản thu đang tranh chấp, kỳ phí thiếu một phần, hợp đồng trong thời gian gia hạn và hồ sơ quyền lợi đang được xem xét. Đó có thể là bốn kết luận đúng, trả lời bốn câu hỏi khác nhau.

### 1.1 Đọc nguồn đúng giới hạn

Hướng dẫn kênh đóng phí của AIA phân biệt kết quả do đối tác thanh toán cung cấp với xác nhận đóng phí của doanh nghiệp bảo hiểm; tài liệu cũng yêu cầu giữ chứng từ để đối chiếu. Đây là cơ sở để hỏi về các lớp bằng chứng, không phải quy tắc xác định thời điểm có hiệu lực cho mọi hợp đồng. [AIA: Các kênh đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

Điều khoản thanh toán trực tuyến AIA phiên bản V2025.1, hiệu lực 11/09/2025, có phần riêng về từ chối, hủy giao dịch và hoàn trả, bao gồm tình huống sai sót hoặc lỗi kỹ thuật. Không suy ra từ quyền hủy giao dịch thanh toán rằng hợp đồng bảo hiểm tự động bị hủy. [AIA: Điều khoản sử dụng thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).

Điều 12 và Điều 18 của quy tắc sản phẩm PRUYên Tâm Vui Khỏe 2026 lần lượt quy định gia hạn đóng phí và ngày hiệu lực. Ví dụ này cho thấy phải đọc cả điều kiện phí lẫn điều kiện hiệu lực trong đúng sản phẩm; không sao chép cơ chế của sản phẩm đó thành mặc định của module. [Prudential: Quy tắc và điều khoản sản phẩm](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/san-pham-bao-hiem/yen-tam-vui-khoe-tnc.pdf).

Toàn bộ mã hồ sơ, hạn thời gian, số tiền, thẩm quyền và quy tắc ở các ví dụ sau là **dữ kiện giả lập độc lập**. Không dùng chúng làm kết luận về thủ tục, quyền lợi hoặc nghĩa vụ tại một doanh nghiệp cụ thể.

## 2. Gọi đúng sự kiện trước khi chọn hành động

Trong trao đổi vận hành, từ “đảo phí” có thể che giấu nhiều việc khác nhau. BA cần yêu cầu người nghiệp vụ mô tả điều gì đã xảy ra, thay vì nhận một nhãn chung rồi viết cùng một luồng cho tất cả.

| Sự kiện | Điều thực sự thay đổi | Điều chưa được phép suy ra |
|---|---|---|
| Nguồn thanh toán xác nhận đảo tiền | Căn cứ dòng tiền của giao dịch gốc giảm hoặc mất theo số tiền xác nhận | Toàn bộ hợp đồng vô hiệu từ đầu |
| Đối tác báo đang yêu cầu đảo | Có một yêu cầu hoặc tranh chấp chưa có kết quả cuối | Khoản thu đã chắc chắn mất |
| Đảo ghi nhận thu nội bộ bị ghi hai lần | Một lần ghi thừa bị loại khỏi số được công nhận | Khách hàng phải nộp lại khoản đã nộp thật |
| Sửa phân bổ từ kỳ B về kỳ A | Mục đích sử dụng tiền thay đổi theo căn cứ được duyệt | Tiền đã rời khỏi doanh nghiệp |
| Hoàn phần nộp thừa | Tiền dư được trả theo một nghĩa vụ hoàn riêng | Phí đã thanh toán đúng cho kỳ hiện tại bị thiếu |
| Hoàn phí do hủy hợp đồng | Có quyết định và nghĩa vụ hoàn gắn với giao dịch bảo hiểm | Mọi thông báo đảo từ ngân hàng đều là yêu cầu hủy của bên mua |
| Gửi lại thông báo đảo cũ | Thêm một lần tiếp nhận cùng nội dung | Thêm một khoản giảm tiền |
| Sửa kết luận đảo trước đó | Căn cứ hiện tại thay thế hoặc điều chỉnh căn cứ cũ | Có thể xóa bản cũ và dấu vết tác động của nó |

Ví dụ, một giao dịch thu thực tế 10 triệu bị nhập hai lần thành 20 triệu. Đảo dòng ghi thừa 10 triệu đưa số được công nhận về 10 triệu; đây không phải khách hàng vừa rút 10 triệu từ khoản thu thật. Ngược lại, nếu có hai lần chuyển thật riêng biệt thì việc cùng số tiền, ngày và người nộp chưa đủ để kết luận một lần là trùng.

Với bản sửa của nguồn, cần rõ hai cách diễn đạt:

- “Tổng số tiền phải đảo của giao dịch X được sửa từ 4 triệu thành 2 triệu” là bản thay thế kết luận trước.
- “Phát sinh thêm khoản đảo 2 triệu ngoài khoản 4 triệu đã xác nhận” là giao dịch mới.

Không phân biệt được hai cách này có thể làm số đã đảo trở thành 6 triệu khi thực tế chỉ là 2 triệu.

## 3. Đúng chủ thể và đúng nghĩa vụ trước khi tính tiền

### 3.1 Người nộp tiền không đại diện cho mọi quyền của hợp đồng

Phải tách ít nhất các vai trò sau:

| Vai trò | Câu hỏi cần trả lời trong xử lý đảo phí |
|---|---|
| Bên mua bảo hiểm | Ai có nghĩa vụ, quyền yêu cầu thay đổi và quyền nhận thông tin tình trạng hợp đồng? |
| Người được bảo hiểm | Người hoặc đối tượng nào có phạm vi bảo vệ có thể chịu tác động? |
| Người thụ hưởng | Ai có quyền nhận khoản quyền lợi trong trường hợp tương ứng, không đồng nhất với người trả phí? |
| Người thanh toán | Ai đã thực hiện giao dịch, bằng tài khoản hoặc phương tiện nào? |
| Đơn vị thu hộ | Được xác nhận sự kiện nào theo thỏa thuận thu và đối soát? |
| Bộ phận đối soát | Ai xác minh dòng tiền và phiên bản kết quả nguồn? |
| Bộ phận quản lý hợp đồng | Ai áp dụng quy tắc phí, hiệu lực và quyết định thay đổi trạng thái? |
| Bộ phận giải quyết quyền lợi | Ai đánh giá tác động đối với sự kiện, dự phòng, khoản giữ và chi trả cụ thể? |

Một người chồng đóng phí cho hợp đồng do vợ là bên mua không tự có quyền yêu cầu hủy hợp đồng. Việc người nộp thông báo ngân hàng hoàn tiền cũng chưa chứng minh người đó có quyền nhận toàn bộ dữ liệu sức khỏe hoặc hồ sơ quyền lợi của người được bảo hiểm.

Thông báo xử lý phải chia đúng phạm vi: đối soát có thể cần mã giao dịch và chứng từ; bên mua cần biết kỳ phí và việc cần làm; người thụ hưởng không mặc nhiên được xem mọi trao đổi thanh toán đang tranh chấp.

### 3.2 Một giao dịch có thể tài trợ nhiều nghĩa vụ

Đơn vị bị ảnh hưởng có thể là:

- Kỳ phí đầu tiên của một hồ sơ chưa phát hành.
- Kỳ tiếp theo của sản phẩm chính.
- Phí của một quyền lợi bổ trợ có điều kiện duy trì riêng.
- Khoản phí tăng thêm do thay đổi quyền lợi.
- Phần phí của từng thành viên trong hợp đồng nhóm.
- Khoản đóng thêm hoặc hoàn trả tạm ứng, không phải phí định kỳ.

Đừng nối một giao dịch với duy nhất số hợp đồng rồi giảm tất cả quyền lợi. Cần quan hệ tới từng dòng nghĩa vụ đã dùng tiền. Với hợp đồng nhóm, một bản đảo liên quan thành viên M17 không tự tác động M18, trừ khi quy tắc thanh toán của hợp đồng tạo sự phụ thuộc được xác định rõ.

Nếu giao dịch không tìm được liên kết gốc, kết quả đúng là **chưa xác định được phạm vi tác động**, không phải chọn hợp đồng trùng tên gần nhất.

## 4. Tách dòng tiền, nghĩa vụ phí, bảo vệ và quyền lợi

Một mô hình trạng thái có ích cần giữ các trục độc lập.

| Trục | Ví dụ trạng thái | Bằng chứng quyết định |
|---|---|---|
| Sự kiện nguồn | Đã nhận thông báo; đang xác minh; đảo được xác nhận; bản sửa được xác nhận | Bản kết quả có mã và phiên bản của nguồn có thẩm quyền |
| Khoản thu được công nhận | Công nhận toàn phần; giảm một phần; không còn công nhận; đang đối soát | Kết luận nghiệp vụ thu theo kênh và thỏa thuận |
| Phân bổ | Chưa phân bổ; phân bổ một phần; phân bổ đủ; dòng phân bổ bị điều chỉnh | Giao dịch phân bổ và quan hệ với khoản thu |
| Nghĩa vụ phí | Đủ; thiếu; đang đối chiếu; còn thiếu trong gia hạn | Kỳ phí và bộ quy tắc áp dụng |
| Bảo vệ | Chưa bắt đầu; đang bảo vệ; gia hạn theo sản phẩm; thay đổi theo quyết định hợp lệ | Điều khoản, sự kiện và dòng thời gian bảo hiểm |
| Tác vụ rà soát | Chưa phân công; đang xử lý; đã chuyển trách nhiệm; đã đóng | Bản bàn giao và bằng chứng tiếp nhận |
| Yêu cầu quyền lợi | Tiếp nhận; đánh giá; chấp thuận; chờ thanh toán; đã thanh toán | Kết luận của tuyến quyền lợi, không phải riêng trạng thái phí |

Ví dụ “tác vụ đảo đã hoàn thành” chỉ có thể nghĩa là đã ghi tác động tiền và chuyển vấn đề trạng thái cho đúng người. Nó không tự chứng minh hợp đồng đã mất hiệu lực. Tương tự, “đang xác minh khoản thu” không nên được hiển thị thành “không được bảo hiểm” nếu chưa có căn cứ kết luận như vậy.

Phân biệt thêm **tạm giữ thao tác nghiệp vụ** với **tạm dừng bảo vệ**. Dự án có thể chặn gửi một lệnh phát hành mới trong khi căn cứ phí đang được xác minh; việc này không tự thay đổi một trách nhiệm bảo hiểm đã phát sinh hoặc quyết định quyền lợi cho sự kiện quá khứ.

## 5. Bốn thời điểm và hai cách nhìn lịch sử

### 5.1 Lưu riêng các mốc

1. **Thời điểm sự kiện ở nguồn:** khi ngân hàng hoặc đối tác ghi nhận giao dịch được mô tả.
2. **Thời điểm nhận thông tin:** khi doanh nghiệp nhận được bản thông báo có thể xử lý.
3. **Thời điểm ghi nhận nội bộ:** khi kết quả được đối soát, chấp thuận và ghi vào sổ nghiệp vụ.
4. **Thời điểm tác dụng bảo hiểm:** mốc thay đổi quyền, nghĩa vụ hoặc phạm vi được xác định theo căn cứ áp dụng.

Mốc thứ tư không được sao chép máy móc từ ba mốc còn lại. Ngày kế toán của bản điều chỉnh cũng cần giữ riêng nếu khác; không dùng nó thay cho ngày có tác dụng bảo hiểm.

Nếu nguồn gửi vào 12/06 một bản đảo liên quan 10/06, hệ thống cần trả lời được:

- Lúc 11/06, doanh nghiệp đã biết những gì?
- Sau bản xác minh 12/06, dữ kiện về dòng tiền của ngày 10/06 được hiểu thế nào?
- Điều khoản bảo hiểm cho sự kiện ngày 11/06 được áp dụng ra sao?

Đây là ba câu hỏi, không phải một lệnh “đổi ngày hiệu lực về 10/06”.

### 5.2 Giữ được cả lịch sử đã công bố và kết luận được điều chỉnh

Không sửa dòng lịch sử “đã công nhận thu lúc 09:00 ngày 02/06” thành “chưa từng công nhận”. Hãy lưu sự kiện sau đó đã điều chỉnh kết quả ấy, nguyên nhân, người duyệt và phạm vi được tính lại.

Một bản truy vấn lịch sử nên nêu rõ:

- Thời điểm được hỏi về bảo vệ.
- Bộ dữ kiện đã được biết ở thời điểm truy vấn hoặc bộ dữ kiện điều chỉnh hiện tại.
- Phiên bản quy tắc và quyết định được dùng.
- Kết quả nào đã thay thế kết quả nào.
- Những kết luận còn bị giới hạn do tranh chấp hoặc chưa đủ chứng cứ.

Không tạo cảm giác chắc chắn bằng cách giữ màn hình xanh cũ khi nguồn đã mâu thuẫn. Nhưng cũng không đổi sang màu đỏ toàn bộ khách hàng khi vấn đề chỉ là một khoản thu cần xác minh.

## 6. Tính lại tiền từ quan hệ gốc, không từ số dư tổng

### 6.1 Ba phép tính có phạm vi khác nhau

Với một khoản thu, tại một ảnh chụp đã được xác minh:

```text
Tiền còn được công nhận từ khoản thu
= Số được công nhận ban đầu
- Tổng tác động đảo đã xác nhận còn áp dụng
+ Tổng điều chỉnh khôi phục căn cứ đã xác nhận còn áp dụng
```

Đây là phép tổng hợp nghiệp vụ minh họa, không phải mẫu bút toán kế toán. Bản sửa thay thế không được cộng như một giao dịch mới; mọi tác động đều phải có quan hệ gốc và phạm vi.

Với một nghĩa vụ phí:

```text
Tiền đã đáp ứng nghĩa vụ
= Tổng phân bổ còn hợp lệ cho đúng nghĩa vụ

Số còn thiếu
= max(0, Nghĩa vụ đến hạn hợp lệ - Tiền đã đáp ứng nghĩa vụ)
```

Không lấy tiền của mọi kỳ, mọi quyền lợi hoặc mọi hợp đồng của bên mua để tự bù thiếu. Khả dụng ở đâu, được chuyển để làm gì và ai đồng ý là những kiểm soát riêng.

Với một khoản tiền chưa phân bổ:

```text
Khả dụng để phân bổ tiếp
= Tiền còn được công nhận
- Phần đã phân bổ còn hợp lệ
- Phần đang giữ cho mục đích khác theo căn cứ hợp lệ
```

Nếu phép tính cho kết quả bất hợp lý như phân bổ vượt tiền được công nhận, phải mở ngoại lệ đối soát. Không ép số thiếu về 0 để che chênh lệch.

### 6.2 Đảo một phần phải xác định phần nào

Giả sử khoản thu 12 triệu đã phân bổ 9 triệu cho D và 3 triệu cho H. Nguồn chỉ xác nhận đảo 2 triệu, không chỉ định phần phân bổ nào. BA không được mặc nhiên giảm H trước chỉ vì H đứng cuối màn hình.

Cần một trong các căn cứ:

- Giao dịch gốc hoặc lệnh điều chỉnh đã chỉ rõ dòng phân bổ chịu tác động.
- Quy tắc phân bổ ngược được doanh nghiệp phê duyệt và áp dụng đúng sản phẩm/kênh.
- Tuyến có thẩm quyền quyết định phân bổ lại, lưu lý do và quyền liên quan.

Trong khi chờ, có thể biết tổng khoản thu còn 10 triệu nhưng chưa kết luận chính xác từng nghĩa vụ D/H đã đủ bao nhiêu. Kết quả trung gian phải thể hiện giới hạn đó.

### 6.3 Nộp thay thế không xóa giao dịch bị đảo

Khoản mới có mã nguồn, ngày công nhận và phân bổ riêng. Chỉ sau khi được công nhận và phân bổ đúng, nó mới làm giảm thiếu phí. Không sửa giao dịch cũ trở lại thành công chỉ để màn hình về trạng thái đủ.

Nếu sau này bản đảo cũ bị đính chính, tổng tiền có thể trở thành dư. Phải rà soát khoản dư hoặc phân bổ theo quyền, không tự hoàn khoản mới và không tự chuyển nó sang hợp đồng khác.

## 7. Chọn luồng trạng thái theo giai đoạn hợp đồng

| Giai đoạn hoặc tình huống | Việc cần tính lại | Không được tự làm |
|---|---|---|
| Phí đầu tiên, chưa có kết quả phát hành | Điều kiện phí và các điều kiện bắt đầu trách nhiệm có liên quan | Áp dụng cơ chế gia hạn của kỳ tiếp theo hoặc coi chưa phát hành là không có trách nhiệm tạm thời |
| Đã phát hành từ căn cứ phí nay bị điều chỉnh | Sự kiện giao kết, điều khoản và phạm vi rà soát có thẩm quyền | Xóa hợp đồng hoặc tự tuyên bố không có hiệu lực từ đầu |
| Kỳ phí tiếp theo, vẫn trong gia hạn áp dụng | Khoản thiếu, hạn gia hạn gốc và bảo vệ từng phần | Khởi động lại một kỳ gia hạn từ ngày nhận bản đảo |
| Đã qua hạn duy trì | Dòng thời gian phí, căn cứ công nhận thanh toán, thông báo và hậu quả theo sản phẩm | Lấy ngày chạy chương trình làm ngày mất hiệu lực mặc định |
| Khoản đóng thêm hoặc tạm ứng | Đúng tài khoản, nghĩa vụ và quy tắc xử lý khoản đó | Tự coi mọi khoản đảo là thiếu phí định kỳ |
| Phí của một thành viên nhóm | Phạm vi thành viên, phần tham gia và phụ thuộc hợp đồng | Tắt bảo vệ toàn bộ nhóm |
| Khoản thu đang tranh chấp, chưa xác nhận đảo | Mức độ tin cậy, tuyến đối soát, các thao tác cần kiểm soát | Công bố kết luận bất lợi như thể tranh chấp đã được giải quyết |
| Nguồn xác nhận đã báo đảo nhầm | Điều chỉnh căn cứ tiền và các kết quả đã dùng bản nhầm | Xóa lịch sử hoặc tự trả thêm quyền lợi chưa được xét |

Với kỳ tiếp theo của bảo hiểm nhân thọ, phải kiểm tra phạm vi quy định pháp luật về gia hạn và điều khoản sản phẩm. Không dùng một tham số “60 ngày” cho phí đầu tiên, mọi nghiệp vụ hoặc tất cả quyền lợi bổ trợ. Ngay cả khi hợp đồng vẫn được bảo vệ trong gia hạn, dịch vụ như bảo lãnh viện phí trực tiếp có thể có điều kiện riêng; chặn dịch vụ không tự đồng nghĩa từ chối yêu cầu hoàn trả chi phí.

Nếu chưa xác định được căn cứ pháp lý của một thay đổi hồi tố, đầu ra nên là “đề nghị rà soát ảnh hưởng lịch sử”, ghi rõ sự kiện và vấn đề cần quyết định. Đây không phải giấy phép giữ hồ sơ quyền lợi vô thời hạn: phải có người chịu trách nhiệm, hạn theo dõi và tuyến chuyển cấp.

## 8. Luồng xử lý và dữ liệu để bàn giao

```mermaid
flowchart TD
    A["Nhận sự kiện đảo hoặc bản sửa"] --> B["Xác minh nguồn, mã gốc và phiên bản"]
    B --> C{"Đủ căn cứ tác động?"}
    C -->|"Chưa"| D["Mở đối soát, nêu giới hạn kết luận"]
    C -->|"Có"| E["Phân giải trùng và sự kiện thay thế"]
    E --> F["Nối khoản thu với từng dòng phân bổ"]
    F --> G["Tính lại nghĩa vụ và phần còn thiếu"]
    G --> H["Áp quy tắc sản phẩm theo dòng thời gian"]
    H --> I["Đánh giá tác động tới hồ sơ quyền lợi"]
    I --> J["Chốt ảnh chụp, phạm vi và quyền thao tác"]
    J --> K["Ghi kết quả tiền và quyết định được phép"]
    K --> L["Đối chiếu kết quả nguồn, thử lại có kiểm soát"]
    L --> M["Bàn giao, thông báo đúng người và theo dõi"]
    D --> B
```

Mười ba nút thể hiện các kết quả nghiệp vụ; không buộc dự án dùng một kiến trúc tích hợp cụ thể.

### 8.1 Bộ dữ liệu tối thiểu

| Nhóm | Nội dung cần giữ |
|---|---|
| Định danh | Mã khoản thu, mã nguồn, mã sự kiện đảo, quan hệ giao dịch gốc, phiên bản bản sửa |
| Chủ thể | Bên mua, người thanh toán, người được bảo hiểm, quyền lợi hoặc thành viên liên quan |
| Tiền | Số gốc, tiền tệ, số đảo xác nhận, phần khôi phục căn cứ, loại biến động |
| Phân bổ | Mã dòng nghĩa vụ, kỳ phí, phân bổ trước/sau, căn cứ phân bổ ngược |
| Thời gian | Ngày nguồn, ngày nhận, ngày ghi, ngày tác dụng được quyết định và múi giờ |
| Quy tắc | Sản phẩm, phiên bản điều khoản, cấu hình phí/gia hạn, quy tắc chuyển tiếp |
| Bằng chứng | Kết quả nguồn, sao kê hoặc chứng từ liên quan, kết luận đối soát, quyền và người duyệt |
| Tác động | Nghĩa vụ thiếu, kết quả trạng thái riêng từng phạm vi, nhiệm vụ quyền lợi phải rà soát |
| Chốt | Ảnh chụp nguồn, phiên bản sổ, kết quả ghi, phần chưa rõ, người nhận và bằng chứng tiếp nhận |

### 8.2 Ba điểm kiểm tra cuối

**Khi ghi tác động tiền:** bản đảo, quan hệ gốc, tổng đã tác động và sổ phân bổ còn khớp không?

**Khi ghi kết quả trạng thái:** bộ căn cứ tiền, điều khoản và quyết định có thẩm quyền còn là bộ vừa được đánh giá không?

**Khi thực hiện chi trả hoặc khấu trừ:** khoản phí còn thiếu, các lệnh tiền đang tồn tại và sổ hạn mức hiện tại còn cho phép đúng hành động đó không?

Một xác nhận chuyển nhiệm vụ không thay thế kết quả ghi tác động ở hệ thống nguồn. Nếu mất phản hồi, đối chiếu lệnh cũ trước khi gửi lại. Nếu xác minh chắc chắn chưa có kết quả ghi, có thể thử lại cùng ý định sau kiểm tra lại nền; không tự tạo thêm một sự kiện đảo để “chạy cho chắc”.

## 9. Ví dụ hoàn chỉnh: khoản thu kỳ hai bị đảo sau khi đã xác nhận đủ phí

### 9.1 Dữ kiện và quy tắc giả lập

Hợp đồng `POL-REV1209` có:

- Bên mua: Lan. Người được bảo hiểm: Minh.
- Người thanh toán R2: Khoa, có căn cứ nộp hộ trong case; không được quyền thay đổi hợp đồng.
- Người thụ hưởng quyền lợi tử vong D: Vy. Quyền lợi hoàn trả chi phí H của Minh có cơ chế nhận tiền riêng theo hợp đồng.
- Phiên bản `POL/v3` áp dụng từ 01/06/2027; một bản v4 đã được duyệt nhưng chỉ có tác dụng từ 01/07/2027, không thay điều kiện sự kiện tháng 6.
- Kỳ K1 đã được thanh toán đầy đủ. Kỳ tiếp theo K2 đến hạn ngày 01/06/2027, nghĩa vụ D là 9 triệu, H là 3 triệu, tổng 12 triệu.

Bộ quy tắc học tập `REV-L/v4` được cung cấp như sau:

1. Kỳ K2 thuộc cơ chế gia hạn của case, khoảng từ 00:00 ngày 01/06 đến trước 00:00 ngày 31/07/2027, giờ Việt Nam. D và H vẫn được bảo vệ trong khoảng này theo các điều kiện còn lại; không mặc nhiên có bảo lãnh trực tiếp.
2. Số thiếu được tính theo phân bổ còn hợp lệ. Ngày nhận tin đảo không mở một thời gian gia hạn mới.
3. R1/R2 có nguồn công nhận riêng; một bản đảo đã xác nhận chỉ tác động đúng khoản và phân bổ gốc liên quan.
4. Nộp thay thế làm giảm thiếu phí sau công nhận và phân bổ. Không xóa hoặc sửa trạng thái lịch sử của R2.
5. Tính quyền lợi H dùng ngày sự kiện và bản hợp đồng tương ứng. Phí còn thiếu có thể cần xử lý tại thanh toán theo căn cứ riêng, nhưng không tự trừ cùng khoản thiếu trên nhiều yêu cầu.
6. Mọi tác động bất lợi khác ngoài các quy tắc trên phải được chuyển tuyến được giao quyền; không tự động hủy hay khôi phục hợp đồng.

### 9.2 Dòng thời gian và sổ phí

| Mốc 2027 | Sự kiện đã xác định trong case | Dữ kiện và kết quả |
|---|---|---|
| 01/06, 10:00 | R1 được công nhận thu 8 triệu | Phân bổ A1: D/K2 = 8; D còn thiếu 1, H thiếu 3 |
| 02/06, 09:00 | R2 được công nhận thu 4 triệu | A2: D/K2 = 1; A3: H/K2 = 3; K2 đủ 12 |
| 10/06, 16:00 | Nguồn ghi sự kiện đảo R2 toàn bộ 4 triệu | Chưa được doanh nghiệp nhận ở thời điểm này |
| 11/06, 14:00 | Minh có sự kiện điều trị E1 thuộc phạm vi H của case | Cần đánh giá theo POL/v3 và tình trạng K2, không theo ngày nộp hồ sơ |
| 12/06, 08:00 | Nhận `BANK-REV2/1` tham chiếu đúng R2 | Có mã nguồn, số tiền và mốc 10/06; mở xác minh |
| 12/06, 11:00 | Đối soát xác nhận `REC-REV2/1` | Tác động A2 giảm 1, A3 giảm 3; R1 không đổi |
| 13/06 | Tiếp nhận hồ sơ C1 cho E1 | Không từ chối chỉ từ nhãn R2 bị đảo |
| 14/06 | Tuyến quyền lợi xác nhận điều kiện và ghi giữ 22 triệu cho C1 | Kết luận, quyền và khoản giữ là dữ kiện riêng của case |
| 15/06, 10:00 | R3 mới được công nhận thu 4 triệu | A4 phân bổ D/K2 = 1; A5 phân bổ H/K2 = 3; thiếu phí về 0 |
| 15/06, 11:00 | Chốt và bàn giao kết quả rà soát | Tiền kỳ K2 được đáp ứng bởi R1 và R3, không phải R2 |
| 18/06 | Tuyến thanh toán xác nhận trả 22 triệu cho C1 | Đổi giữ thành đã trả theo cùng ý định; không trừ thêm 4 triệu phí đã được bù |

Bản phí sau xác minh ngày 12/06:

| Dòng nghĩa vụ K2 | Đến hạn | Phân bổ còn hợp lệ | Thiếu |
|---|---:|---:|---:|
| D | 9 | 8 từ A1 | 1 |
| H | 3 | 0 | 3 |
| Tổng | 12 | 8 | 4 |

Đơn vị: triệu đồng. Sau R3, D = 8 + 1 = 9; H = 3; tổng hợp lệ 12. Tổng các lần nộp được tiếp nhận là 8 + 4 + 4 = 16 nhưng trừ phần R2 bị đảo 4 thì tiền còn được công nhận là 12. Không gọi 16 là phí đã thanh toán hợp lệ và không làm R3 thành bản sửa của R2.

### 9.3 Kết luận trạng thái và quyền lợi

Ngày 12/06, kết quả đúng của từng trục là:

- `BANK-REV2/1`: đảo R2 được xác minh, áp dụng một lần.
- K2: thiếu 4 triệu, trong khoảng gia hạn của `REV-L/v4`.
- D/H: không bị tự động tắt vào ngày 10/06 hoặc 12/06; case vẫn bảo vệ trong khoảng gia hạn đã nêu, với các điều kiện còn lại.
- E1 ngày 11/06: dùng `POL/v3`, không dùng bản v4 có tác dụng từ 01/07.
- C1: tiếp tục đánh giá theo điều kiện quyền lợi; giao dịch phí bị đảo không phải tự nó là kết luận loại trừ.

Dữ kiện độc lập của H trong năm quyền lợi này: hạn mức chung 100 triệu; đã trả 25 triệu; đang giữ cho hồ sơ khác C0 là 15 triệu. Chi phí đủ điều kiện của C1 là 24 triệu, mức khấu trừ 2 triệu. Không có giới hạn phụ khác trong case.

```text
Đề nghị chi trả C1 sau khấu trừ = 24 - 2 = 22 triệu
Hạn mức còn khả dụng trước giữ C1 = 100 - 25 - 15 = 60 triệu
Giữ cho C1 = min(22, 60) = 22 triệu
Khả dụng sau giữ C1 = 100 - 25 - 15 - 22 = 38 triệu
```

Ngày 18/06, sau xác nhận trả C1, đã trả thành 47 triệu, đang giữ C0 vẫn 15 triệu, khả dụng vẫn 38 triệu. Không vừa giữ 22 vừa tính đã trả 22. Chứng từ bổ sung cho C1 không mở thêm một khoản giữ 22 khác.

Một dự kiến khấu trừ phí thiếu 4 triệu, nếu đã được chuẩn bị trước R3, phải được rà soát lại trước thanh toán. Trong case R3 đã bù đủ trước ngày trả nên C1 nhận 22 triệu theo quyết định. Không đồng thời nhận R3 và khấu trừ thêm cùng 4 triệu để “an toàn”.

### 9.4 Ba quyết định thiết kế và lý do

1. **Lưu khoản thu và phân bổ riêng:** nhờ A2/A3 biết R2 tài trợ nghĩa vụ nào, tránh giảm R1 hoặc quyền lợi của người khác.
2. **Tách kết quả tiền khỏi kết quả bảo vệ:** thiếu phí trong case dẫn tới rà soát gia hạn, không tự chuyển hợp đồng sang mất hiệu lực theo nhãn ngân hàng.
3. **Kiểm tra lại ở thời điểm hành động:** R3 xuất hiện trước trả C1 làm thay đổi căn cứ khấu trừ phí; ảnh chụp ngày 12/06 không đủ dùng nguyên vẹn tới ngày 18/06.

### 9.5 Bản bàn giao đã hoàn chỉnh

Các mã dưới đây là bằng chứng giả lập đã được xác định trong dữ kiện, không phải suy ra từ việc tạo nhiệm vụ.

| Thành phần `HANDOFF-REV1209/01` | Kết quả đã chốt ngày 15/06, 11:00 |
|---|---|
| Người lập và duyệt tiền | REC-09 lập; FIN-02 xác nhận phạm vi R2/A2/A3 |
| Người duyệt phạm vi trạng thái | POL-09, có quyền áp `REV-L/v4` cho K2 và D/H |
| Ảnh chụp căn cứ phí | `SNAP-REV1209/r8`: POL/v3, bản v4 tương lai, REV-L/v4, R1/1, R2/1, BANK-REV2/1, REC-REV2/1, R3/1, A1–A5 và FEE-LEDGER/r8; mỗi tham chiếu giữ đúng bản đã dùng, không chỉ tên giao dịch |
| Căn cứ quyền lợi trong cùng ảnh chụp | E1 ngày 11/06, hồ sơ C1 và kết luận điều kiện ngày 14/06; bản sổ H trước trả có hạn mức 100, đã trả 25, giữ C0 là 15 và HOLD-C1/1 là 22; POL/v3 cho khấu trừ 2. Đây là căn cứ đã có tới 15/06, không gồm PAY-C1/1 ngày 18/06 |
| Tiền | R2 giảm đủ 4 triệu một lần; R1 và R3 còn hợp lệ; D/K2 đủ 9, H/K2 đủ 3 |
| Lịch sử | Kết quả đủ ngày 02/06 được giữ cùng bản điều chỉnh ngày 12/06 và bản bù ngày 15/06 |
| Bảo vệ | Không có quyết định tự hủy; kết quả trong gia hạn ngày 11/06 được giữ theo quy tắc case |
| Hồ sơ quyền lợi | C1 do CLM-09 quản lý, khoản giữ HOLD-C1/1 là 22; đã chuyển thông tin R3 để rà soát phần phí trước trả |
| Chốt ghi và tiếp nhận | Đã đối chiếu lại các bản căn cứ phí/quyền lợi còn hiện hành và quyền của REC-09, FIN-02, POL-09, CLM-09 đúng phạm vi khi ghi/nhận; bản bàn giao được ghi thành công; POL-09 và CLM-09 xác nhận nhận bằng ACK-POL/1, ACK-CLM/1. Số tiền không đổi không thay thế việc kiểm tra bản nguồn và quyền |
| Việc còn mở ở thời điểm bàn giao | Chưa có kết quả thanh toán C1 ngày 18/06; CLM-09 theo dõi, không đánh dấu đã trả từ ACK tiếp nhận |
| Thông báo | Lan nhận nội dung K2 đã được bù đúng kỳ; Khoa chỉ nhận thông tin giao dịch thuộc quyền, không nhận hồ sơ y tế của Minh |

Kết quả thanh toán ngày 18/06 là sự kiện tiếp theo, cập nhật bằng `PAY-C1/1` và bản sổ quyền lợi mới. Nó không được dựng sẵn trong bản bàn giao 15/06 như thể đã xảy ra.

### 9.6 Các nhánh ngoại lệ phải nghiệm thu

- **Chỉ nhận yêu cầu tra soát:** chưa ghi giảm 4 triệu như một bản đảo cuối; ghi rõ chưa đủ căn cứ.
- **BANK-REV2/1 tới hai lần:** hai lần nhận, một tác động; lần sau nối về kết quả đầu.
- **Nguồn sửa tổng đảo còn 2 triệu:** đánh giá bản sửa thay thế, không cộng thêm 2 vào 4; phải xác định lại phần phân bổ chịu tác động.
- **R3 mới báo thành công trên màn hình người nộp:** chưa coi A4/A5 đã tồn tại nếu chưa có căn cứ công nhận/phân bổ.
- **R3 về trong lúc lập dự kiến khấu trừ phí C1:** kiểm tra lại nghĩa vụ thiếu và quyền khấu trừ; không thu hai lần cùng khoản.
- **Bản v4 có hiệu lực tương lai:** không áp điều kiện mới cho E1 ngày 11/06.
- **Mất phản hồi khi ghi giảm A2/A3:** đối chiếu trạng thái nguồn và ý định cũ trước thử lại; không tạo thêm khoản đảo.
- **Xác nhận bản bàn giao chưa được ghi:** nếu tác động đảo và khoản giữ C1 đã thành công độc lập, giữ nguyên hai kết quả đó. Ghi nhận bàn giao chưa hoàn tất, kiểm tra lại căn cứ và quyền rồi chỉ thử lại bước ghi bàn giao; không đảo lại 4 triệu, không tạo khoản giữ 22 triệu mới hoặc tự gán ACK.
- **Có khiếu nại về thời điểm công nhận R2:** giữ riêng dữ kiện tranh chấp và phạm vi quyết định đã có; chuyển đúng thẩm quyền, không tự kết luận gian dối.

### 9.7 Tiêu chí Given–When–Then mẫu

| Mã | Given — dữ kiện | When — hành động | Then — kết quả quan sát được |
|---|---|---|---|
| AC01 | R2 đúng 4 triệu, A2 = 1 và A3 = 3; bản đảo toàn phần đã xác minh | Ghi tác động | Chỉ A2/A3 được điều chỉnh tổng 4; A1 không đổi |
| AC02 | BANK-REV2/1 đã được áp | Nhận lại cùng mã và nội dung | Không giảm thêm tiền, lưu lần tiếp nhận mới |
| AC03 | Chỉ có thông báo đang đề nghị đảo | Chạy tính lại | Không công bố đảo hoàn tất hoặc thiếu phí chắc chắn từ riêng đề nghị |
| AC04 | K2 thiếu 4 ngày 12/06 và thuộc khoảng gia hạn đã nêu | Đánh giá trạng thái | Giữ kết quả gia hạn theo hạn gốc, không mở hạn mới từ 12/06 |
| AC05 | E1 ngày 11/06, v4 chỉ có tác dụng từ 01/07 | Đánh giá C1 | Chọn POL/v3; không dùng v4 dù là bản duyệt mới nhất |
| AC06 | R3/1 đã được công nhận và A4/A5 hợp lệ | Tính K2 ngày 15/06 | D đủ 9, H đủ 3; R2 vẫn có lịch sử bị đảo |
| AC07 | Đã giữ 22 cho C1, có bổ sung cùng yêu cầu | Tiếp nhận bổ sung | Giữ một quan hệ C1, không giữ thêm 22 |
| AC08 | Có dự kiến trừ 4 triệu phí nhưng R3 đã bù đủ | Chuẩn bị trả C1 | Rà soát dự kiến khấu trừ; không tự trừ thêm cùng khoản đã bù |
| AC09 | FEE-LEDGER/r8 đổi trong khi chờ ghi bàn giao | Chốt kết quả | Không công bố kết quả mới từ ảnh chụp cũ; kiểm tra lại và lưu bản kế tiếp |
| AC10 | Đã gửi ý định ghi giảm nhưng mất phản hồi | Thử lại | Đối chiếu cùng ý định, không tạo tác động đảo thứ hai |
| AC11 | Chỉ có ACK của tuyến quyền lợi | Xem tiến độ C1 | Hiển thị đã nhận rà soát, không hiển thị đã thanh toán |
| AC12 | PAY-C1/1 được nguồn xác nhận thành công | Cập nhật sổ H | Chuyển giữ 22 thành đã trả 22; khả dụng vẫn 38, không giảm hai lần |
| AC13 | Ghi bàn giao được xác nhận thất bại trước khi có bản ghi, còn đảo R2 và giữ C1 đã thành công | Chuẩn bị gửi lại bàn giao | Giữ tác động tiền và giữ hạn mức đã có; kiểm tra lại căn cứ/quyền, chỉ thực hiện bước bàn giao chưa ghi, không ghi hoàn tất hoặc ACK trước bằng chứng |

## 10. Bổ sung, sửa nguồn và nhiều hồ sơ chạy đồng thời

### 10.1 Bổ sung phải trả lời đúng điểm thiếu

Nếu thiếu mã giao dịch nguồn, hỏi về mã và chứng từ nguồn; không yêu cầu lại toàn bộ hồ sơ tham gia bảo hiểm. Nếu thiếu quyền nộp hộ, chỉ xử lý phạm vi quyền liên quan. Nếu bản đảo chỉ có số tổng, cần rõ phân bổ nào bị tác động trước khi chốt trạng thái từng quyền lợi.

Mỗi mục bổ sung cần có người chịu trách nhiệm, dữ kiện đang thiếu, phạm vi đang bị hạn chế và điều kiện đóng. Tệp mới đã nhận khác với kết luận mới đã được chấp nhận.

### 10.2 Cùng một khoản thu không được bị đảo qua hai đường

Có thể nhận một bản đảo qua ngân hàng, bản đối soát cuối ngày và yêu cầu của bộ phận kế toán. Nếu cả ba mô tả cùng sự kiện gốc, không phải ba khoản giảm. Khóa nghiệp vụ cần đủ nguồn, giao dịch gốc, loại sự kiện, mã sự kiện và quan hệ thay thế; không chỉ so số tiền.

Ngược lại, hai khoản đảo từng phần khác nhau của cùng giao dịch có thể đều hợp lệ. Phải kiểm soát tổng phần đã tác động không vượt căn cứ có thể đảo, sau khi tính cả những bản bị thay thế.

### 10.3 Hai luồng cần thống nhất nhưng không nhập làm một

Luồng phí xác định tiền và nghĩa vụ. Luồng quyền lợi xác định sự kiện, phạm vi, khoản trả và nguồn hạn mức. Chúng trao đổi bằng kết quả có phạm vi, không tự sửa sổ của nhau qua một cờ “đã xử lý”.

Nếu hai hồ sơ quyền lợi đều dự kiến khấu trừ cùng một khoản phí thiếu, cần nhận diện nghĩa vụ gốc và số đã khấu trừ hoặc đang dành cho việc khấu trừ theo quy tắc. Hủy một dự kiến khấu trừ phí không tự giải phóng khoản giữ quyền lợi; đó là hai sổ khác nhau.

Nếu một khoản quyền lợi đã trả trước khi nhận bản đảo, không tự gửi lệnh thu hồi tiền khách hàng. Ghi nhận tác động và chuyển tuyến có thẩm quyền đánh giá căn cứ, thông báo, tranh chấp và phương án xử lý. Kết luận bất lợi phải có nguồn và lý do, không được sinh từ phép trừ tiền đơn lẻ.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu nghiệp vụ |
|---|---|---|
| Gắn nhãn đảo phí trực tiếp vào toàn hợp đồng | Sai phạm vi bảo vệ | Nối tới nghĩa vụ và quy tắc trạng thái từng phần |
| Coi yêu cầu tra soát là đảo cuối | Báo thiếu phí khi chưa chắc chắn | Tách đề nghị, xác minh và kết quả đã công nhận |
| Đảo bản ghi thu thừa như thể khách hàng rút tiền thật | Yêu cầu nộp lại sai | Phân loại sửa sổ và biến động nguồn riêng |
| Giảm mọi dòng phân bổ cùng tỷ lệ tùy chọn | Thiếu sai quyền lợi hoặc thành viên | Dùng quan hệ gốc hoặc quy tắc phân bổ ngược đã duyệt |
| Cộng bản sửa thay thế vào tổng đảo | Đảo vượt số tiền thật | Lưu quan hệ thay thế và tính tập sự kiện còn áp dụng |
| Xóa dòng công nhận thu ban đầu | Không tái dựng được thông báo cũ | Ghi điều chỉnh mới, giữ lịch sử và lý do |
| Mở lại gia hạn từ ngày bản đảo tới | Duy trì sai hạn | Tính theo nghĩa vụ, hạn gốc và căn cứ được phép |
| Đánh đồng chặn bảo lãnh với không có quyền lợi | Từ chối sai kênh xử lý | Tách điều kiện dịch vụ và trách nhiệm bảo hiểm |
| Coi người nộp là bên mua hoặc người thụ hưởng | Lộ dữ liệu hoặc trao sai quyền | Kiểm tra tư cách theo từng hành động |
| Dùng hợp đồng mới nhất cho sự kiện cũ | Áp sai giới hạn hoặc loại trừ | Chọn phiên bản theo ngày sự kiện và quy tắc chuyển tiếp |
| Đã nhận tiền thay thế vẫn trừ phí thiếu khi trả quyền lợi | Thu trùng nghĩa vụ | Rà lại sổ phí trước khi khấu trừ thực tế |
| Bổ sung hồ sơ quyền lợi tạo thêm khoản giữ | Cạn hạn mức giả | Nối cùng yêu cầu và đối chiếu khoản giữ đang tồn tại |
| Nhận lại callback làm đảo lần nữa | Số tiền âm hoặc thiếu giả | Chống tác động trùng ở mức ý định nghiệp vụ |
| Dùng ACK tiếp nhận làm bằng chứng đã sửa/đã trả | Đóng việc sớm | Theo dõi kết quả từng hệ thống nguồn và phần chưa hoàn tất |
| Thử lại sau mất phản hồi bằng mã mới | Tạo hai lần tác động | Đối chiếu ý định cũ, kiểm tra nền và chỉ thực hiện phần chưa xảy ra |

## 12. Bài thực hành

Các bài độc lập với nhau và với case POL-REV1209. Đơn vị tiền là triệu đồng; các quy tắc và mốc được cho riêng chỉ phục vụ học tập.

### Bài 1 — Phân loại trước khi sửa trạng thái

Có bốn mục sau:

- A: một khoản thu thật 10 đã bị nhập hai lần; đối soát xác nhận xóa tác động ghi thừa 10, tiền thật vẫn còn đủ cho nghĩa vụ 10.
- B: ngân hàng gửi “đề nghị kiểm tra hoàn giao dịch 6”, chưa có kết quả cuối và chưa có xác nhận công nhận thu bị giảm.
- C: R7 có hai bản tiếp nhận cùng mã REV7/1, cùng tổng đảo xác nhận 3 và cùng nội dung.
- D: khoản nộp 15 đã phân bổ đủ 12 cho K1; có quyết định hoàn phần dư 3, không thay nghĩa vụ K1.

**Đầu ra:** với từng mục, nêu loại sự kiện, tác động tiền có thể chốt từ dữ kiện và một kết luận về hợp đồng không được tự suy ra.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

| Mục | Kết quả phù hợp |
|---|---|
| A | Sửa ghi nhận thừa, đưa số được tính từ 20 về 10; nghĩa vụ 10 vẫn đủ. Không yêu cầu khách nộp lại 10 hoặc tự tắt bảo vệ |
| B | Yêu cầu tra soát chưa có kết luận. Mở xác minh, chưa ghi giảm chắc chắn 6 và chưa kết luận hợp đồng mất hiệu lực |
| C | Hai lần nhận cùng một bản đảo; tổng tác động xác nhận là 3 một lần, không phải 6. Cần quan hệ gốc để biết nghĩa vụ nào chịu tác động |
| D | Hoàn tiền dư theo quyết định, còn phân bổ 12 cho K1. Không biến hoàn dư thành thiếu phí K1 |

Cần giữ bằng chứng từng kết luận. Cùng số tiền không đủ để phát hiện trùng nếu thiếu mã nguồn và quan hệ sự kiện.

</details>

### Bài 2 — Đảo từng phần và nộp thay thế

Khoản thu R20 được công nhận 15, đã phân bổ P = 6, A = 4, B = 5; nghĩa vụ của từng dòng đúng bằng các số đó. Bản đảo REV20/1 đã được xác minh giảm 3 và **chỉ rõ** phần bị đảo thuộc dòng B. Sau đó R21 mới được công nhận 2 và được phân bổ hợp lệ toàn bộ cho B. Không có khoản giữ tiền hoặc phân bổ khác.

**Đầu ra:** lập sổ trước đảo, sau đảo và sau R21; tính số thiếu B. Giải thích vì sao không giảm P/A và vì sao không đổi R20 thành giao dịch 14.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Mốc | P hợp lệ | A hợp lệ | B hợp lệ | Tổng hợp lệ | B thiếu |
|---|---:|---:|---:|---:|---:|
| Trước đảo | 6 | 4 | 5 | 15 | 0 |
| Sau REV20/1 | 6 | 4 | 2 | 12 | 3 |
| Sau R21 | 6 | 4 | 4 | 14 | 1 |

Nguồn chỉ rõ B chịu tác động nên không có căn cứ phân bổ đảo sang P/A. R20 còn được công nhận 12 sau bản đảo; R21 là khoản mới 2. Tổng hợp lệ 14 không phải lý do sửa số giao dịch gốc R20 từ 15 thành 14. Kết quả thiếu B = 1 cần được áp vào quy tắc sản phẩm trước khi kết luận về bảo vệ.

</details>

### Bài 3 — Thông tin tới muộn, sự kiện nằm trong gia hạn

Sản phẩm giả lập T có kỳ tiếp theo K3 đến hạn 01/08/2027. Các kỳ trước đã đủ. Quy tắc của bài xác định gia hạn từ 00:00 ngày 01/08 tới trước 00:00 ngày 01/10; bảo vệ T tiếp tục cho sự kiện thuộc khoảng này nếu các điều kiện khác đạt. Sau hạn, nếu thiếu thì tình trạng hiện tại phải được xử lý theo quyết định và quy tắc của sản phẩm, không mở gia hạn mới.

R30 từng được phân bổ đủ K3. Nguồn xác nhận đảo toàn bộ R30 ngày 15/09 nhưng doanh nghiệp chỉ nhận và xác minh ngày 02/10. Không có tiền thay thế. Sự kiện E30 xảy ra 23:30 ngày 30/09, hồ sơ nộp ngày 04/10. Không có tranh chấp về giờ sự kiện; mọi điều kiện khác chưa được đánh giá.

**Đầu ra:** nêu cách nhìn thời gian trước và sau bản đảo, kết luận có thể chốt về E30, việc còn phải làm cho trạng thái hiện tại ngày 03/10 và một thông báo không gây hiểu sai.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Trước khi biết bản đảo, lịch sử hệ thống có thể cho thấy K3 đã đủ. Sau xác minh, cần giữ lịch sử đó đồng thời bổ sung căn cứ R30 bị giảm và tính lại nghĩa vụ K3; không xóa dấu vết đã từng công nhận.

E30 thuộc khoảng gia hạn do bài cho vì 23:30 ngày 30/09 còn trước 00:00 ngày 01/10. Không từ chối E30 chỉ vì ngày nộp 04/10 hoặc trạng thái hiện tại có vấn đề. Đây mới là kết luận về cổng thời gian, chưa phải chấp thuận chi trả toàn bộ.

Ngày 03/10, tiền còn thiếu và đã qua hạn đã cho; cần áp đúng căn cứ để ghi kết quả trạng thái hiện tại, thẩm quyền, thông báo và phạm vi tác động. Không dùng 02/10 làm ngày bắt đầu một kỳ gia hạn mới. Không suy diễn rằng việc xử lý hiện tại tự xóa bảo vệ mà quy tắc bài đã quy định cho E30.

Thông báo phù hợp: “Khoản thu K3 đã có kết quả đảo cần tính lại nghĩa vụ; hồ sơ E30 đang được xét theo thời điểm sự kiện trong khoảng gia hạn của sản phẩm. Kết quả quyền lợi và tình trạng hiện tại được xử lý riêng theo căn cứ tương ứng.”

</details>

### Bài 4 — Phiên bản hợp đồng và hạn mức dùng chung

Hợp đồng H40/v1 áp dụng cho sự kiện trước 00:00 ngày 01/06/2027: hạn mức năm dùng chung 80, khấu trừ mỗi sự kiện 2. H40/v2 áp dụng cho sự kiện từ mốc đó: hạn mức 100, khấu trừ 1; quy tắc năm này không cho tự xóa khoản đã trả hoặc giữ khi đổi phiên bản.

C40 có sự kiện ngày 30/05, chi phí đủ điều kiện 20. Sổ đang có đã trả 35 và giữ cho hồ sơ khác 12. Các điều kiện khác của C40 đã đạt. C40 gửi một tài liệu bổ sung cho cùng sự kiện sau khi đã được giữ. Sau đó C41 là sự kiện độc lập ngày 31/05, số tiền sau khấu trừ là 25, cần xin giữ trên cùng sổ. Chưa có thêm giải phóng hoặc thanh toán nào.

**Đầu ra:** tính giữ C40, tác động của bản bổ sung, khả dụng và số tối đa có thể giữ C41. Viết một tiêu chí chống hai hồ sơ cùng dùng số dư cũ. Một khoản phí bị đảo đang được đối soát riêng, chưa có quyết định thay đổi bảo vệ của hai sự kiện.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

C40 dùng v1 do ngày sự kiện: sau khấu trừ còn 20 − 2 = 18. Khả dụng trước giữ là 80 − 35 − 12 = 33; giữ C40 là 18. Sau giữ khả dụng là 15. Bản bổ sung cùng C40 không tạo lần giữ thứ hai.

C41 ngày 31/05 cũng thuộc v1. Nhu cầu 25 nhưng chỉ có 15 khả dụng tại ảnh chụp sau C40, nên mức tối đa có thể ghi giữ lúc đó là 15 nếu các điều kiện và quy tắc phân bổ khác đạt. Không dùng v2 để tạo thêm 20 hạn mức cho hai sự kiện cũ.

Tiêu chí: Given C40 vừa giữ 18 làm sổ đổi từ L7 sang L8, When C41 chuẩn bị chốt từ L7, Then phải kiểm tra lại L8 và không ghi giữ 25 từ khả dụng cũ 33. Khoản phí đang đối soát phải được chuyển đúng tuyến; nó chưa tự tạo quyết định loại hai sự kiện khỏi bảo vệ hoặc tự giải phóng các khoản giữ hợp lệ.

</details>

### Bài 5 — Thiết kế bàn giao khi bản đảo và khoản bù cùng thay đổi

Dữ kiện hiện tại của một tình huống riêng:

- Bên mua: Dung; người được bảo hiểm: Hà; người thanh toán R50: Quân có quyền nộp hộ, không có quyền đổi hợp đồng; người thụ hưởng quyền lợi D: Mai.
- Kỳ tiếp theo K5 của hợp đồng P50 cần D = 6, H = 4; các kỳ trước đã đủ.
- R50/1 đã được công nhận 10, A50D = 6 và A50H = 4.
- `REV50/1` đã xác minh đảo 4, chỉ vào A50H. R51/1 mới được công nhận 3, phân bổ hợp lệ cho H. Không có nguồn tiền khác.
- Bộ quy tắc `RULE50/v2` quy định tại ngày kiểm tra 12/09 còn trong gia hạn; D/H vẫn bảo vệ theo phạm vi còn lại. Nộp bù chưa đủ không tự khôi phục hoặc làm mất hiệu lực từ đầu.
- Ảnh chụp sổ phí hiện tại L9; nhân viên REC50 có quyền tính/ghi tiền, POL50 có quyền kết luận trạng thái và nhận bàn giao. Chưa có bằng chứng rằng bản bàn giao được ghi thành công hoặc POL50 đã ACK.
- Một hồ sơ quyền lợi E50 ngày 10/09 đang đánh giá điều kiện, chưa có quyết định trả hoặc khấu trừ phí, chưa có khoản giữ hạn mức.

Bốn biến thể sau **độc lập với nhau**, không cộng dồn vào dữ kiện hiện tại:

A. Nguồn gửi `REV50/2` xác nhận **thay thế** bản cũ: R50 thực tế không bị đảo; phân bổ gốc D6/H4 còn hợp lệ. R51 vẫn là tiền mới 3, không có yêu cầu phân bổ thêm hoặc hoàn.

B. Khi sắp ghi bàn giao từ L9, một khoản bù R52/1 được công nhận và phân bổ thêm H = 1 làm sổ thành L10.

C. Nguồn xác nhận tác động REV50/1 đã ghi thành công, nhưng phản hồi lần gửi bàn giao bị mất; chưa biết bản bàn giao đã ghi hoặc đã được nhận chưa.

D. Tác động REV50/1 đã ghi thành công. Khác với C, nơi lưu bàn giao xác nhận lần ghi đã bị từ chối trước khi tạo bản bàn giao; chưa có ACK. Khi chuẩn bị thử lại, POL50 không còn quyền nhận phạm vi trạng thái K5; chưa có người thay thế được duyệt.

**Đầu ra:** thiết kế bản bàn giao điền từ dữ kiện hiện tại, bảng quyết định cho hiện tại và A/B/C/D, nêu phần không được tự kết luận; viết ít nhất bốn Given–When–Then về bản sửa thay thế, nền sổ đổi, mất phản hồi và ghi thất bại kèm quyền thay đổi. Phân biệt thông tin chuẩn bị với kết quả đã xảy ra.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Dữ kiện hiện tại cho D đủ 6; H hợp lệ 0 từ R50 sau đảo cộng 3 từ R51, còn thiếu 1. Tổng phân bổ hợp lệ 9, nghĩa vụ 10. Hiện tại vẫn trong gia hạn của bài; không có căn cứ tự hủy hay khôi phục. Chưa có quyết định quyền lợi E50.

| Thành phần dự thảo bàn giao | Giá trị có thể điền |
|---|---|
| Phạm vi | P50/K5, Dung/Hà; nộp hộ của Quân chỉ liên quan thanh toán |
| Căn cứ | R50/1, A50D, A50H, REV50/1, R51/1, phân bổ H3, RULE50/v2 và L9 |
| Kết quả tiền | D6 đủ; H3 thiếu1; đảo4 áp một lần vào H |
| Kết quả bảo vệ chuẩn bị | Gia hạn tại ngày12/09 theo quy tắc đã cho, không mở hạn mới |
| Việc quyền lợi | E50 chuyển tuyến đánh giá theo ngày10/09; không có chấp thuận trả hoặc khoản giữ được suy ra |
| Quyền và người nhận | REC50 ghi tiền; POL50 kết luận/nhận phạm vi trạng thái |
| Tình trạng bàn giao | Dự thảo hoặc chuẩn bị chốt; chưa có bằng chứng ghi thành công/ACK nên không điền đã hoàn tất |

| Nhánh | Kết quả và hành động |
|---|---|
| Hiện tại | Chốt lại L9 và quyền trước khi ghi; H thiếu1; chỉ chuyển trách nhiệm sau khi có kết quả phù hợp |
| A | REV50/2 thay thế, không cộng như đảo thêm: R50 lại đủ10, phân bổ D6/H4 được giữ theo dữ kiện. R51 có3 chưa được phép phân bổ thừa; cần xử lý khả dụng theo quyền, không tự hoàn. Giữ lịch sử bản1 và điều chỉnh đã áp |
| B | L9 lỗi thời. Kiểm tra L10; sau R52 thì D6/H4 đủ10. Không gửi kết quả “H thiếu1” như hiện tại; giữ dấu vết dự thảo L9 |
| C | Không đảo4 lần nữa. Đối chiếu bản bàn giao theo cùng ý định và nơi nhận; chưa có kết quả thì ghi trạng thái chưa rõ. Chỉ thử lại phần chưa xảy ra sau kiểm tra lại nền và quyền, không tạo ACK giả |
| D | Đã biết chưa có bản bàn giao, không phải kết quả chưa rõ như C. Giữ tác động đảo4 đã thành công và kết quả tính tiền; chưa gửi lại cho POL50 khi quyền đã hết. Chuyển tìm người nhận có quyền theo tuyến phê duyệt, kiểm tra lại nền/quyền trước ghi; chưa đánh dấu bàn giao hoàn tất hoặc suy ra bảo vệ thay đổi |

Bốn tiêu chí mẫu:

1. Given REV50/2 thay thế REV50/1 và xác nhận không có đảo, When tính tập tác động hiện hành, Then không cộng 0 với khoản4 cũ như hai tác động; khôi phục căn cứ đúng phạm vi bằng bản điều chỉnh có dấu vết và rà R51 dư3 theo quyền.
2. Given kết quả chuẩn bị từ L9 còn thiếu H1, When R52 đã làm sổ thành L10 trước chốt, Then không công bố bản L9 như kết quả hiện tại; tính lại đủ10 và lưu ảnh chụp mới.
3. Given REV50/1 đã áp một lần nhưng bàn giao mất phản hồi, When xử lý thử lại, Then không tạo tác động đảo mới và không suy ra đã tiếp nhận; đối chiếu cùng ý định rồi chỉ thực hiện phần chưa có kết quả.
4. Given đã xác minh ghi bàn giao thất bại và POL50 mất quyền nhận K5, When chuẩn bị thử lại, Then giữ nguyên tác động đảo đã thành công, không gửi cho người hết quyền hoặc tạo ACK; chỉ ghi lại phần bàn giao sau khi có người nhận được duyệt và kiểm tra lại căn cứ. Sự cố bàn giao không tự làm hợp đồng mất hiệu lực.

Có thể bổ sung tiêu chí riêng rằng nhân viên thu phí không tự duyệt E50 hoặc ghi một khoản khấu trừ phí lên quyền lợi chưa được chấp thuận.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao thông báo đang đề nghị đảo không tương đương một khoản đảo đã xác minh?
2. Khi nào tổng tiền bị giảm đã rõ nhưng trạng thái phí từng quyền lợi vẫn chưa thể chốt?
3. Vì sao cần giữ cả lịch sử đã công nhận thu và bản điều chỉnh đến sau?
4. Khoản nộp thay thế có thể tự sửa trạng thái giao dịch gốc thành thành công không?
5. Tại sao ngày nhận bản đảo không mặc nhiên là ngày bắt đầu gia hạn mới hoặc ngày mất hiệu lực?
6. Người nộp hộ có tự được yêu cầu hủy hợp đồng hay nhận hồ sơ y tế không?
7. Làm thế nào tránh khấu trừ một khoản phí thiếu trên hai hồ sơ quyền lợi?
8. Mất phản hồi khi ghi tác động khác gì xác minh chắc chắn chưa có kết quả ghi?

<details>
<summary>Gợi ý tự đối chiếu câu hỏi tự kiểm tra</summary>

1. Một bên mới yêu cầu hoặc báo nghi vấn; còn cần nguồn, kết quả và phạm vi được công nhận. Không đánh đồng tiến độ tra soát với kết quả tài chính cuối.
2. Khi chưa xác định dòng phân bổ bị ảnh hưởng hoặc chưa có quy tắc phân bổ ngược/thẩm quyền tương ứng. Có thể biết tiền tổng còn bao nhiêu nhưng chưa biết D/H thiếu gì.
3. Để giải thích doanh nghiệp đã biết gì khi công bố kết quả cũ, điều gì thay đổi sau đó và căn cứ của kết luận hiện tại; không biến điều chỉnh thành xóa dấu vết.
4. Không. Khoản mới có định danh, thời điểm và phân bổ riêng; nó giảm thiếu phí nếu đủ căn cứ, còn lịch sử giao dịch gốc vẫn được giữ.
5. Gia hạn và hiệu lực phụ thuộc nghĩa vụ, điều khoản, sự kiện và thẩm quyền áp dụng. Thời điểm nhận tin chỉ là thời điểm biết thông tin, không tự tạo căn cứ thay đổi bảo vệ.
6. Không mặc nhiên. Quyền thanh toán khác quyền của bên mua, người được bảo hiểm và người thụ hưởng; kiểm tra đúng tư cách cho từng hành động.
7. Theo dõi nghĩa vụ phí gốc, số đã khấu trừ/dự kiến theo căn cứ, khoản bù mới và kiểm tra lại trước thực trả. Không dùng riêng bản sao số thiếu trong từng hồ sơ để trừ độc lập.
8. Mất phản hồi để lại kết quả chưa rõ, có thể đã ghi; phải đối chiếu. Nếu nguồn xác minh chắc chắn chưa ghi, có thể thử lại cùng ý định sau kiểm tra nền; cả hai đều không cho phép tạo thêm tác động trùng.

</details>

## 14. Checklist nghiệm thu đặc tả

- [ ] Đã định nghĩa chính xác loại sự kiện: đảo nguồn, sửa ghi thu, sửa phân bổ hay hoàn tiền.
- [ ] Đã tách yêu cầu tra soát khỏi kết quả đảo được công nhận.
- [ ] Đã nối mã nguồn, giao dịch gốc, bản sửa và quan hệ thay thế.
- [ ] Đã phân biệt bên mua, người nộp, người được bảo hiểm và người thụ hưởng.
- [ ] Đã xác định đúng kỳ phí, phần bảo hiểm, thành viên và tiền tệ.
- [ ] Đã chỉ rõ dòng phân bổ bị tác động hoặc điều kiện phải chuyển xử lý.
- [ ] Đã kiểm soát đảo từng phần, tổng đã đảo và các bản bị thay thế.
- [ ] Đã giữ riêng ngày nguồn, ngày nhận, ngày ghi và ngày tác dụng được quyết định.
- [ ] Đã bảo toàn lịch sử công nhận thu và thông báo trước điều chỉnh.
- [ ] Đã xác định quy tắc sản phẩm, gia hạn và chuyển tiếp đúng phạm vi.
- [ ] Không suy ra hủy, mất hiệu lực hoặc khôi phục từ riêng nhãn giao dịch tiền.
- [ ] Đã xử lý khoản nộp thay thế và khoản dư mà không tự chuyển/hoàn ngoài quyền.
- [ ] Đã phân biệt chặn thao tác hoặc dịch vụ với thay đổi bảo vệ.
- [ ] Đã đánh giá sự kiện quyền lợi bằng bản hợp đồng có tác dụng tại ngày sự kiện.
- [ ] Đã kiểm soát bổ sung và hồ sơ trùng để không tăng khoản giữ hạn mức.
- [ ] Đã ngăn khấu trừ phí hai lần khi có nhiều hồ sơ hoặc tiền bù đến sau.
- [ ] Đã kiểm tra lại nguồn, sổ và quyền tại thời điểm ghi hoặc thực trả tương ứng.
- [ ] Đã tách mất phản hồi, ghi thất bại và tiếp nhận bàn giao.
- [ ] Đã có người nhận, phần còn mở, hạn theo dõi và thông báo đúng đối tượng.
- [ ] Đầu ra giải thích được điều đã biết, điều đã chốt và điều còn cần quyết định.

## 15. Ghi nhớ

Đảo giao dịch phí là một thay đổi của căn cứ tiền; tác động lên bảo hiểm phải được xác định qua nghĩa vụ, điều khoản và dòng thời gian đúng phạm vi. Một thiết kế tốt vừa không để tiền bị dùng hai lần, vừa không dùng một sự kiện tài chính chưa rõ để tự tước hoặc tự tạo quyền lợi.

Bản bàn giao đáng tin cậy không chỉ có trạng thái cuối: nó chỉ ra tiền nào, kỳ nào, người nào, phiên bản nào, quyết định nào đã được ghi và phần nào chưa có kết quả. Đó là điểm nối để quản lý hợp đồng, đối soát và giải quyết quyền lợi cùng làm việc mà không thay kết luận của nhau.

## 16. Tài liệu tham khảo và cách sử dụng

1. [AIA Việt Nam — Các kênh đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html). Dùng để quan sát các lớp chứng từ và xác nhận theo kênh; không suy diễn quy tắc hiệu lực chung.
2. [AIA Việt Nam — Điều khoản và điều kiện sử dụng thanh toán trực tuyến, V2025.1](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html). Tham chiếu các mục từ chối/hủy và hoàn trả; đây là điều kiện của dịch vụ cụ thể, không phải đặc tả chung cho mọi nguồn đảo phí.
3. [Prudential Việt Nam — Quy tắc và điều khoản PRUYên Tâm Vui Khỏe 2026](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/san-pham-bao-hiem/yen-tam-vui-khoe-tnc.pdf). Đọc Điều 12 và Điều 18 như ví dụ cần phân biệt điều kiện phí với hiệu lực; phải đối chiếu đúng phiên bản hợp đồng thực tế khi triển khai.

Các nguồn được kiểm tra ngày 17/12/2026. Sổ tiền, quy trình bàn giao, mã trạng thái, thẩm quyền và toàn bộ bài tập trong bài là thiết kế học tập; không được gán cho các doanh nghiệp được dẫn nguồn.
