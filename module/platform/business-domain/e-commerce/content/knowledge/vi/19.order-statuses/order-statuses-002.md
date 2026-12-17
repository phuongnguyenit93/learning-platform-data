# Xác định ý nghĩa nghiệp vụ của đơn mới, đã xác nhận và đã hoàn tất

> **Trọng tâm bài học:** Định nghĩa ba trạng thái theo yêu cầu đã ghi nhận, phiên bản cam kết đã chấp nhận và nghĩa vụ thực hiện đã kết thúc. **Nguyên tắc cốt lõi:** Mỗi nhãn phải có bằng chứng và giới hạn rõ, không dùng nó thay cho trạng thái tiền, từng phần hàng hoặc quyền hậu mãi.

## Mục tiêu học tập

- Phân biệt điều được bảo đảm và điều không được bảo đảm bởi ba nhãn mới, đã xác nhận và đã hoàn tất.
- Xây dựng cửa xác nhận theo phương thức trả trước hoặc thu khi giao, gắn với phiên bản cam kết có hiệu lực.
- Kiểm chứng điều kiện hoàn tất bằng số lượng từng dòng, bằng chứng giao và các nghĩa vụ tiền thuộc chính sách đã chọn.
- Đặc tả tác động một lần khi yêu cầu tạo đơn, xác nhận hoặc bằng chứng giao được gửi lại.
- Thiết kế lời giải thích và tiêu chí nghiệm thu cho đơn giao nhiều kiện, hủy một phần và trả sau hoàn tất.

## 1. Ba nhãn quen thuộc nhưng không có một ý nghĩa chung cho mọi cửa hàng

Khách vừa bấm “Đặt hàng”, trang cảm ơn đã hiện mã đơn, kho chưa giữ được sản phẩm cuối và tiền mới ở trạng thái chờ xử lý. Đơn này có thể được gọi là “mới”, nhưng chưa đủ căn cứ nói rằng cửa hàng đã nhận lời giao hàng. Ở một đơn khác, nhân viên đã chấp nhận thực hiện nhưng khách chọn thu tiền khi giao; không thể kết luận “đã xác nhận” nghĩa là “đã thanh toán”. Một đơn đã giao đủ vẫn có thể phát sinh trả một phần sau đó; vì vậy “đã hoàn tất” cũng không đồng nghĩa với “không còn bất kỳ nghiệp vụ nào trong tương lai”.

Khi phân tích nghiệp vụ thương mại điện tử, nhiệm vụ không phải là chọn ba từ dễ hiểu rồi nối chúng bằng mũi tên. Phải xác định mỗi nhãn khẳng định điều gì về cam kết bán hàng, dựa trên bằng chứng nào, còn cho phép hành động nào và tác động ra sao đến tiền, tồn kho, ưu đãi cùng quyền lợi khách hàng.

Trong bài này, ba nhãn được xét trên **trục thương mại của đơn hàng**:

- **Đơn mới:** hệ thống đã ghi nhận một yêu cầu đặt hàng hợp lệ theo quy tắc tiếp nhận, nhưng người bán chưa chấp nhận cam kết thực hiện theo chính sách đang áp dụng.
- **Đã xác nhận:** người bán đã chấp nhận một phiên bản cam kết bán hàng xác định; các điều kiện nhận đơn bắt buộc của phiên bản đó đã được đáp ứng hoặc có ngoại lệ được phê duyệt rõ ràng.
- **Đã hoàn tất:** cam kết thực hiện của đơn đã kết thúc theo một tập điều kiện hoàn tất được định nghĩa trước, có bằng chứng, không chỉ do thời gian trôi qua hoặc một người đổi nhãn.

Đây là **bộ định nghĩa đề xuất để phân tích**, không phải chuẩn bắt buộc của mọi nền tảng. Có cửa hàng gộp tiếp nhận và chấp nhận thành một giao dịch, có nơi cần xét duyệt. Nếu hệ thống dùng cùng một chữ với ý nghĩa khác, phải ghi nhận khác biệt thay vì áp đặt tên gọi trong bài.

Đầu ra cần dùng được khi đặc tả là một “hợp đồng trạng thái”: người đọc nhìn nhãn biết chắc điều gì đã xảy ra, điều gì chưa được bảo đảm và điều kiện nào cho phép chuyển tiếp.

## 2. Chọn đối tượng và thời điểm trước khi định nghĩa nhãn

### 2.1. Đơn hàng không phải giỏ hàng, lần thanh toán hay kiện giao

Một giỏ hàng có thể được tính giá nhiều lần nhưng chưa tạo nghĩa vụ bán hàng. Một lần thanh toán có thể thất bại rồi được thử lại mà không sinh đơn mới. Một đơn có thể có hai kiện, trong đó một kiện đã giao và kiện còn lại đang chờ hàng. Ba nhãn trong bài không được dùng để thay thế trạng thái của các đối tượng đó.

| Đối tượng | Câu hỏi trạng thái của nó cần trả lời | Vì sao không dùng thay trạng thái thương mại của đơn? |
|---|---|---|
| Yêu cầu tạo đơn | Yêu cầu đã được nhận và xử lý chưa? | Gửi lại cùng yêu cầu không được tạo thêm một cam kết bán |
| Đơn hàng | Người bán đang cam kết điều gì và cam kết đã kết thúc chưa? | Đây là đối tượng chính của ba nhãn |
| Dòng và đơn vị hàng | Còn phải giao, đã giao hay đã hủy bao nhiêu? | Đầu đơn có thể che khuất phần việc còn lại |
| Lần thanh toán | Đang chờ, được chấp thuận, đã thu hay thất bại? | Một đơn có nhiều lần thử, nhiều khoản thu hoặc hoàn |
| Giữ tồn | Số lượng nào được dành cho đơn, đến khi nào? | Có giữ tồn chưa chắc đã nhận đơn; đã nhận đơn chưa chắc mọi loại hàng đều dùng cơ chế giữ tồn |
| Nhóm giao hoặc kiện | Đã bàn giao, đã giao hay giao thất bại? | Một kiện kết thúc không làm cả đơn kết thúc |
| Hồ sơ trả hoặc hoàn | Yêu cầu đã duyệt, đã nhận hàng trả, đã hoàn tiền chưa? | Có thể mở sau khi cam kết giao hàng ban đầu đã kết thúc |

Phải chỉ rõ “đơn mới” nghĩa là đơn đã tồn tại trong hệ thống người bán hay chỉ là yêu cầu đang chờ tạo đơn. Trong bộ định nghĩa của bài, mã đơn ổn định đã tồn tại khi đơn ở trạng thái mới. Một lỗi trước khi tạo đơn không phải là đơn mới bị mất.

### 2.2. Tách thời điểm xảy ra khỏi thời điểm hệ thống biết

Thông báo giao hàng có thể đến muộn. Nếu hàng được giao chiều hôm trước nhưng hệ thống chỉ nhận bằng chứng sáng hôm sau, cần giữ cả:

- Thời điểm nghiệp vụ thực tế theo nguồn chứng minh.
- Thời điểm tiếp nhận và ghi nhận trong hệ thống.
- Thời điểm hệ thống quyết định chuyển trạng thái thương mại.

Không tự sửa lịch sử thành “hệ thống đã hoàn tất từ hôm qua” nếu lúc đó các điều kiện khác chưa được kiểm chứng. Báo cáo thời gian giao, thời gian xử lý và thời gian đơn ở trạng thái xác nhận sẽ có kết quả khác nhau nếu trộn các mốc này.

### 2.3. Tách trạng thái chuẩn khỏi chữ hiển thị

Một mã trạng thái nội bộ ổn định có thể hiển thị là “Đã nhận đơn”, “Cửa hàng đã xác nhận” hoặc “Đang chuẩn bị hàng”. Tuy nhiên, nếu “Đã nhận đơn” lúc thì nghĩa là đã nhận yêu cầu, lúc lại nghĩa là đã chấp nhận bán, khách sẽ hiểu sai mức độ cam kết.

Đặc tả cần có hai cột riêng:

1. Mã và định nghĩa nghiệp vụ dùng để điều khiển hệ thống.
2. Nhãn và lời giải thích dùng cho từng nhóm người xem.

Đổi lời hiển thị không được âm thầm đổi điều kiện giữ tồn, quyền hủy hay thời hạn chờ thanh toán.

## 3. Đơn mới: đã ghi nhận yêu cầu, chưa chắc đã nhận lời thực hiện

### 3.1. Điều tối thiểu phải được bảo đảm

Với định nghĩa đang dùng, đơn mới bảo đảm rằng:

- Có một định danh đơn ổn định và liên kết đến ý định đặt hàng của khách.
- Có bản chụp đủ dữ liệu để biết khách đã yêu cầu mua gì: dòng hàng, biến thể, số lượng, giá và ưu đãi được thông báo tại thời điểm tiếp nhận.
- Có thông tin kênh bán, khách mua hoặc phiên mua, địa chỉ và phương thức thực hiện cần thiết cho loại đơn đó.
- Có thời điểm tiếp nhận và các điều kiện còn phải kiểm tra trước khi chấp nhận.
- Có kết quả xử lý nhất quán khi khách gửi lại cùng yêu cầu tạo đơn.

Những dữ liệu bắt buộc phải đủ đến mức nào phụ thuộc loại hàng và luồng bán. Đơn hàng số không cần địa chỉ giao kiện; đơn cần khảo sát có thể chưa chốt phí lắp đặt. Điều quan trọng là công khai phần nào đã chốt, phần nào chỉ là ước tính và phần nào sẽ cần khách đồng ý lại.

### 3.2. Những điều không được tự suy từ nhãn “mới”

Đơn mới không tự chứng minh rằng:

- Đã thu được tiền, hoặc thậm chí đã có một yêu cầu thu tiền thành công.
- Đã có đủ tồn để thực hiện.
- Người bán đã chấp nhận giá cuối cùng trong mọi mô hình kinh doanh.
- Khách còn chắc chắn được dùng một mã ưu đãi có giới hạn lượt.
- Đã có ngày giao được bảo đảm.

Nếu quy trình tiếp nhận đã thực hiện một số việc trên, phải lưu bằng chứng của từng việc. Không biến “mới” thành vùng mơ hồ chứa cả đơn thiếu dữ liệu, đơn hết hàng và đơn đã thu tiền mà không có khả năng phân loại.

### 3.3. Các chính sách cần chốt cho giai đoạn mới

| Điểm quyết định | Ví dụ lựa chọn chính sách | Nội dung phải đặc tả |
|---|---|---|
| Giữ tồn | Giữ tạm ngay khi tiếp nhận hoặc chỉ giữ khi chấp nhận | Phạm vi giữ, thời hạn, cách giải phóng, cách xử lý tranh chấp đơn vị cuối |
| Thanh toán trước | Yêu cầu thanh toán trong một thời hạn hoặc chỉ thu sau xác nhận | Mốc tính thời hạn, kết quả đến muộn, hoàn tiền nếu không nhận đơn |
| Ưu đãi | Giữ quyền tạm thời rồi tiêu thụ khi xác nhận | Không giữ trùng khi gửi lại; trả quyền đúng chính sách khi hết hạn |
| Chấp nhận | Tự động sau kiểm tra hoặc cần người duyệt | Kiểm tra nào bắt buộc, ai có quyền duyệt ngoại lệ |
| Hết thời gian chờ | Hết hạn hoặc chuyển hàng đợi xem xét | Không gọi là “hoàn tất” chỉ vì hết thời gian |
| Chỉnh sửa | Khách được sửa trước xác nhận hoặc phải gửi yêu cầu thay đổi | Dữ liệu nào làm mất hiệu lực báo giá, giữ tồn hoặc lần thanh toán cũ |

Ví dụ, nếu giữ tồn hết hạn trước khi kết quả thu tiền đến, việc tiền về không tự làm đơn đủ điều kiện xác nhận. Hệ thống phải kiểm tra lại khả năng thực hiện và chọn một nhánh được phê duyệt: nhận đơn với nguồn hàng khác, đề nghị thay đổi với khách hoặc xử lý khoản tiền theo chính sách. Nhãn “mới” không phải lý do để bỏ qua tiền đã thực thu.

## 4. Đã xác nhận: chấp nhận một cam kết cụ thể, không phải xác nhận mọi thứ

### 4.1. Đối tượng được chấp nhận là phiên bản cam kết

Một cam kết bán hàng thường bao gồm:

- Các dòng, biến thể, số lượng được người bán chấp nhận.
- Giá hàng, các khoản giảm, phí và tổng nghĩa vụ theo phiên bản được chốt.
- Điều kiện thanh toán được phép, chẳng hạn trả trước hay thu khi giao.
- Cách thực hiện, địa chỉ hoặc điểm nhận, nhóm giao nếu đã xác định.
- Điều kiện giao dự kiến, hạn chế và các ngoại lệ đã được khách chấp nhận.
- Quy tắc áp dụng khi đổi, hủy, thiếu hàng hoặc hoàn một phần.

Không cần giả định mọi hệ thống lưu các dữ liệu này vào đúng một bảng. Nhưng nghiệp vụ phải dựng lại được phiên bản nào đã được xác nhận và ai chấp thuận thay đổi về sau.

Đơn xác nhận lúc 10 giờ với hai sản phẩm không có nghĩa người bán đã xác nhận thêm sản phẩm mà khách đưa vào lúc 11 giờ. Sửa một trường số lượng trực tiếp mà không ghi phiên bản thay đổi sẽ làm nhãn “đã xác nhận” mất nghĩa.

### 4.2. Cửa kiểm soát trước khi xác nhận

Một bảng kiểm nhận đơn nên mô tả điều kiện bằng dữ liệu quan sát được:

| Nhóm kiểm tra | Ví dụ điều kiện chấp nhận | Bằng chứng cần giữ |
|---|---|---|
| Nội dung mua | Mọi dòng thuộc danh mục được phép bán qua kênh này | Phiên bản dòng và kết quả kiểm tra |
| Giá và quyền lợi | Giá đã chốt, ưu đãi hợp lệ, khách đã đồng ý nếu có thay đổi | Bản chụp tính tiền, phân bổ giảm và chấp thuận thay đổi |
| Khả năng thực hiện | Đã có giữ tồn hợp lệ hoặc hình thức cung ứng được phép | Tham chiếu giữ tồn, nguồn cung hoặc loại hàng đặt trước |
| Thanh toán | Đáp ứng điều kiện của phương thức đã chọn | Khoản thu, quyền thu hợp lệ hoặc điều kiện thu khi giao được duyệt |
| Giao nhận | Địa chỉ, phạm vi phục vụ và hạn chế hàng phù hợp | Kết quả kiểm tra giao nhận của phiên bản được nhận |
| Kiểm soát rủi ro | Đã hoàn thành các kiểm tra mà chính sách yêu cầu | Quyết định kiểm tra hoặc ngoại lệ được phê duyệt |

“Đã có giữ tồn” là ví dụ phù hợp cho hàng có sẵn, không phải định nghĩa phổ quát cho hàng đặt trước hay hàng sản xuất theo đơn. Nếu cho phép nhận đơn chưa có hàng, hệ thống phải thể hiện đúng lời hứa thay vì giả vờ đã giữ một tồn kho không tồn tại.

### 4.3. Xác nhận không đồng nghĩa đã thu tiền

Hai trường hợp hợp lệ có thể cùng mang nhãn đã xác nhận:

- Đơn trả trước: cửa hàng chỉ chấp nhận sau khi khoản thu bắt buộc đã thành công và các điều kiện khác đạt.
- Đơn thu khi giao: cửa hàng chấp nhận nghĩa vụ giao hàng dù chưa thu tiền; quyền thực hiện dựa trên chính sách thu khi giao.

Một kết quả “đã được phép thu” cũng không tự bằng “đã thu”. Nếu doanh nghiệp cho phép xác nhận dựa trên quyền thu còn hiệu lực, cần có quy tắc khi quyền đó hết hạn trước lúc thu thực tế.

Không dùng một nút “Xác nhận thanh toán” để đồng thời xác nhận đơn, giữ tồn và đánh dấu đã thu nếu các sự kiện này không thực sự xảy ra cùng nhau.

### 4.4. Xác nhận không phải một bước trang trí trước đóng gói

Ngay sau xác nhận, các nhóm vận hành có thể dựa vào cam kết để giữ năng lực giao, chuẩn bị hàng hoặc phát sinh chi phí. Vì vậy cần chốt:

- Hành động nào được mở sau xác nhận.
- Thông tin nào được gửi cho khách.
- Khách còn được tự hủy không, và giới hạn theo từng dòng hoặc đơn vị là gì.
- Thay đổi giá, số lượng, địa chỉ nào cần đánh giá lại.
- Nếu xác nhận nhầm thì xử lý bằng nghiệp vụ điều chỉnh nào, không chỉ sửa trạng thái lùi về mới.

Nếu có thông báo gửi khách, kết quả gửi phải tách khỏi quyết định nhận đơn. Dịch vụ gửi thư lỗi không được khiến hệ thống âm thầm nhận đơn lần thứ hai khi thử gửi lại.

## 5. Đã hoàn tất: phải tuyên bố rõ kết thúc nghĩa vụ nào

### 5.1. Chọn một định nghĩa có thể kiểm chứng

Doanh nghiệp có thể dùng “hoàn tất” theo phạm vi hẹp hoặc rộng. Ví dụ:

- Kết thúc thực hiện thương mại: toàn bộ phần hàng được chấp nhận đã có kết quả cuối được công nhận; các nghĩa vụ tiền đã biết thuộc giai đoạn này đã được xử lý theo chính sách.
- Kết thúc cả vòng đời hậu mãi: không còn yêu cầu trả, hoàn, khiếu nại đang mở và đã qua các khoảng thời gian liên quan.

Không được dùng cùng một mã trạng thái cho cả hai mà không phân biệt. Phạm vi thứ hai có thể kéo dài hơn rất nhiều, và việc không có hồ sơ hậu mãi đang mở hôm nay không bảo đảm không phát sinh hồ sơ ngày mai.

**Trong ví dụ xuyên suốt của bài, “đã hoàn tất” là kết thúc cam kết thực hiện thương mại hiện có, không phải hết mọi quyền hậu mãi.** Một yêu cầu trả hợp lệ phát sinh sau đó được theo dõi ở trục hậu mãi, không xóa việc đơn đã được giao xong trước đây.

### 5.2. Bộ điều kiện minh họa dùng trong bài

Đối với cửa hàng bán hàng có sẵn được dùng trong tình huống minh họa, đơn chỉ được chuyển hoàn tất khi đồng thời:

1. Đơn đã được chấp nhận và phiên bản cam kết hiện có là phiên bản đang có hiệu lực.
2. Mỗi đơn vị thuộc cam kết đó đã được giao thành công hoặc đã hủy hợp lệ; không còn số lượng phải giao chưa có kết quả cuối.
3. Có ít nhất một đơn vị được giao thành công. Đơn hủy toàn bộ được phân loại là đã hủy, không được tính là hoàn tất bán hàng thành công.
4. Không còn nhóm giao đang được xử lý hoặc chưa rõ kết quả đối với phần hàng còn hiệu lực.
5. Các khoản tiền phải thu thuộc cam kết đã được thu và ghi nhận theo điểm hoàn tất tài chính mà cửa hàng đã chọn; không còn khoản hoàn do hủy đã duyệt nhưng chưa hoàn thành.
6. Không có ngoại lệ hoặc hồ sơ hậu mãi đã mở mà chính sách quy định phải chặn hoàn tất.
7. Bằng chứng và quyết định hoàn tất được lưu đủ để kiểm tra lại.

Điều kiện số 5 là **lựa chọn của tình huống**, không phải lời khẳng định rằng mọi cửa hàng đều chờ tiền về tài khoản ngân hàng mới hoàn tất. Có nơi hoàn tất khi hãng vận chuyển xác nhận đã thu tiền, còn đối soát chuyển tiền theo dõi riêng. Nếu chọn cách đó, phải dùng đúng sự kiện “đã thu từ khách” và không hiển thị thành “đã nhận đủ tiền đối soát”.

### 5.3. Kiểm tra theo số lượng, không chỉ theo nhãn kiện

Với mỗi dòng hàng, xác định:

```text
Số lượng cam kết = Số lượng đã giao được công nhận
                 + Số lượng hủy hợp lệ
                 + Số lượng còn phải giải quyết
```

“Còn phải giải quyết” bao gồm cả chưa xuất, đang vận chuyển, giao thất bại đang chờ quyết định và những lượng chưa có kết quả được chấp nhận. Đơn chưa đạt cửa hoàn tất nếu bất kỳ dòng nào còn giá trị này lớn hơn 0.

Nếu hệ thống có luồng thay thế, giao bù hoặc đổi hàng, phải xác định các nghĩa vụ đó thuộc cam kết cũ hay một cam kết mới được liên kết. Không dùng công thức đơn giản rồi bỏ rơi một lần giao bù đã hứa với khách.

Trả hàng sau khi giao không làm số lượng “đã giao được công nhận” tự biến mất. Nó tạo thông tin hậu mãi về những đơn vị đã giao. Nếu cần số lượng khách đang giữ, phải tính một chỉ tiêu riêng thay vì sửa lại lịch sử giao hàng.

### 5.4. Đóng đơn bằng tay không được bỏ qua nghĩa vụ đang mở

Một người có quyền quản lý có thể cần đóng ngoại lệ. Tuy nhiên, phải phân biệt:

- Xác nhận rằng điều kiện hoàn tất thông thường thực sự đã đủ.
- Quyết định chấp nhận ngoại lệ, ví dụ ghi nhận một khoản phải thu theo luồng riêng.
- Ngừng thực hiện phần còn lại bằng hủy hoặc một cách giải quyết được phê duyệt.

Quyền “đóng” không cho phép biến một khoản chưa thu thành đã thu hoặc một kiện mất thành đã giao. Trường hợp ngoại lệ cần lý do, người phê duyệt, bằng chứng và kết quả cụ thể của nghĩa vụ liên quan. Các báo cáo phải còn phân biệt được hoàn tất thông thường với đóng ngoại lệ.

## 6. Ma trận ý nghĩa và hành động ở ba trạng thái

Bảng sau tiếp tục dùng bộ chính sách minh họa trong bài. Mỗi lựa chọn cần được thay bằng chính sách thật khi áp dụng.

| Nội dung | Đơn mới | Đã xác nhận | Đã hoàn tất |
|---|---|---|---|
| Khẳng định chính | Đã ghi nhận yêu cầu mua | Đã chấp nhận phiên bản cam kết | Cam kết hiện có đã kết thúc theo cửa hoàn tất |
| Có thể chưa thu tiền? | Có | Có, nếu phương thức cho phép | Theo chính sách hoàn tất; ví dụ của bài yêu cầu nghĩa vụ đã biết được xử lý |
| Có thể chưa giữ tồn? | Có, nếu tiếp nhận cho phép | Chỉ khi mô hình cung ứng cho phép | Không còn nghĩa vụ giữ tồn để giao phần cam kết đã kết thúc |
| Khách sửa giỏ hiện tại | Không tự sửa đơn đã tạo | Không tự sửa đơn đã tạo | Không tự sửa đơn lịch sử |
| Sửa giá hoặc dòng | Qua điều chỉnh và tính lại nếu được phép | Qua thay đổi cam kết, không sửa âm thầm | Không ghi đè giao dịch cũ; dùng nghiệp vụ hậu mãi hoặc điều chỉnh phù hợp |
| Hủy | Theo điều kiện chờ chấp nhận | Xét từng đơn vị, tiến độ xử lý và hạn chế | Không gọi trả hàng sau giao là hủy trước giao |
| Hoạt động vận hành | Kiểm tra điều kiện nhận đơn | Chuẩn bị, giao và giải quyết phần chưa xong | Hậu mãi, tra cứu, đối soát hoặc ngoại lệ được liên kết |
| Khi gửi lại cùng thao tác | Trả về cùng kết quả tiếp nhận | Không xác nhận, giữ tồn hay tiêu thụ ưu đãi lần nữa | Không gửi lại tác động hoàn tất như một giao dịch mới |

Đọc bảng theo cả phần khẳng định và phần không bảo đảm. Ví dụ, đã xác nhận cho phép vận hành chuẩn bị hàng nhưng không khẳng định đã xuất kho. Đã hoàn tất cho phép báo cáo cam kết đã kết thúc nhưng không được dùng để từ chối mọi yêu cầu trả.

## 7. Đặc tả chuyển trạng thái bằng sự kiện, cửa kiểm soát và tác động

### 7.1. Tách yêu cầu chuyển khỏi sự kiện đã chuyển

“Xác nhận đơn” là một yêu cầu hành động. “Đơn đã được xác nhận” là kết quả sau khi các điều kiện đạt và quyết định được ghi nhận thành công. Khi kiểm tra hết hàng hoặc thanh toán chưa đủ điều kiện, yêu cầu xác nhận có thể bị từ chối mà trạng thái không thay đổi.

Tương tự, nút “Hoàn tất” không phải bằng chứng giao hàng. Nó chỉ là cách yêu cầu hệ thống đánh giá cửa hoàn tất, hoặc mở một quy trình ngoại lệ được phân quyền riêng.

| Trạng thái trước | Sự kiện hoặc yêu cầu | Cửa kiểm soát | Kết quả chính |
|---|---|---|---|
| Chưa có đơn | Tiếp nhận yêu cầu tạo đơn | Dữ liệu đủ, ý định chưa tạo đơn khác, điều kiện tiếp nhận đạt | Tạo đơn mới và ghi bản chụp |
| Mới | Chấp nhận cam kết | Đủ điều kiện nhận đơn của phiên bản hiện tại | Đã xác nhận; ghi quyết định và các tác động liên quan |
| Mới | Từ chối hoặc hết hạn hợp lệ | Lý do và quyền xử lý phù hợp | Nhánh từ chối hoặc hết hạn; giải quyết giữ tồn, ưu đãi và tiền |
| Đã xác nhận | Bổ sung bằng chứng giao hoặc hủy | Bằng chứng hợp lệ, đúng dòng và phiên bản | Cập nhật nghĩa vụ; đánh giá lại cửa hoàn tất |
| Đã xác nhận | Đề nghị hoàn tất | Tất cả điều kiện hoàn tất đạt | Đã hoàn tất một lần |
| Đã xác nhận | Hủy toàn bộ hợp lệ | Không còn phần phải giao, chính sách hủy đạt | Nhánh đã hủy; không gán bán hàng hoàn tất |
| Đã hoàn tất | Khách yêu cầu trả một phần | Kiểm tra quyền và dữ liệu hậu mãi | Mở hồ sơ hậu mãi; giữ lịch sử hoàn tất ban đầu |

Ba nhãn không tạo thành toàn bộ tập trạng thái. Từ chối, hết hạn, hủy toàn bộ hoặc đóng ngoại lệ phải có cách biểu diễn riêng. Cố ép mọi nhánh vào “mới → xác nhận → hoàn tất” sẽ làm báo cáo thành công bị phồng và che mất nghĩa vụ hoàn tiền.

Sơ đồ sau thể hiện các cửa quyết định của bộ chính sách trong bài. Nút kiểm tra là bước đánh giá, không phải một trạng thái thương mại mới:

```mermaid
flowchart TD
    A["Yêu cầu đặt hàng hợp lệ"] --> B["Mới: có mã đơn và bản chụp"]
    B --> C{"Đạt cửa chấp nhận theo phương thức?"}
    C -- "Chưa đạt và còn được chờ" --> B
    C -- "Từ chối hoặc hết hạn có căn cứ" --> X["Nhánh không nhận đơn: giải quyết tồn, ưu đãi và tiền"]
    C -- "Đạt" --> D["Đã xác nhận đúng phiên bản cam kết"]
    D --> E{"Mỗi dòng đã có kết quả cuối?"}
    E -- "Chưa" --> F["Theo dõi phần giao và ngoại lệ còn mở"]
    F --> E
    E -- "Toàn bộ hủy trước giao" --> H["Đã hủy: không tính hoàn tất bán hàng"]
    E -- "Có hàng đã giao" --> G{"Đạt cửa tiền và mọi điều kiện chặn?"}
    G -- "Chưa" --> F
    G -- "Đạt" --> I["Đã hoàn tất cam kết thực hiện"]
    I --> J["Hậu mãi hợp lệ được theo dõi riêng"]
```

### 7.2. Mô tả tác động cùng quyết định

Khi xác nhận thành công, có thể cần chốt quyền dùng ưu đãi, chuyển giữ tồn tạm sang hình thức dành hàng cho đơn hoặc mở nhiệm vụ chuẩn bị hàng. Không phải mọi cửa hàng có cùng tác động, nhưng một tác động đã chọn phải có quy tắc:

- Chỉ thực hiện một lần cho cùng quyết định nghiệp vụ.
- Có thể theo dõi thành công, thất bại và việc thử lại.
- Không đưa cho người dùng hai kết luận mâu thuẫn khi một bước phụ chậm.
- Nếu không thể hoàn thành tác động bắt buộc, có cách xử lý ngoại lệ hoặc khôi phục rõ ràng.

Về yêu cầu nghiệp vụ, cần bảo đảm không xuất hiện hai đơn cùng được chấp nhận dựa trên cùng một đơn vị tồn cuối. Cách triển khai kỹ thuật có thể khác nhau, nhưng trạng thái xác nhận không được chỉ dựa vào một ảnh tồn đã cũ.

### 7.3. Đừng cho phép lùi trạng thái chỉ để sửa màn hình

Nếu nhân viên bấm nhầm xác nhận, đưa mã từ xác nhận về mới không tự trả lại quyền ưu đãi, không giải phóng đúng tồn và không hủy công việc đã gửi kho. Cần một nghiệp vụ đảo hoặc điều chỉnh có phạm vi rõ ràng.

Một phiên bản thay đổi được phê duyệt không nhất thiết đòi hỏi đơn đi lùi về mới. Hệ thống có thể giữ trạng thái thương mại đã xác nhận và ghi “thay đổi cam kết đang chờ” ở dữ liệu riêng, chặn hành động liên quan trong thời gian xét duyệt. Điều quan trọng là trạng thái hiện tại không nói dối về phần cam kết vẫn còn hiệu lực.

## 8. Ví dụ hoàn chỉnh: một đơn được nhận, hủy một phần rồi hoàn tất

### 8.1. Dữ kiện và chính sách của ca chính

Cửa hàng bán ba đơn vị hàng trong đơn `DH-610`:

| Dòng | Số lượng | Đơn giá | Thành tiền gốc |
|---|---:|---:|---:|
| Ba lô X | 2 | 400.000 đồng | 800.000 đồng |
| Bình nước Y | 1 | 200.000 đồng | 200.000 đồng |
| Tổng hàng | 3 | | 1.000.000 đồng |

Ưu đãi của đơn là 100.000 đồng, được phân bổ theo giá trị gốc:

- Dòng ba lô nhận 80.000 đồng giảm, tương ứng 40.000 đồng mỗi chiếc. Giá trị sau giảm của mỗi ba lô là 360.000 đồng.
- Bình nước nhận 20.000 đồng giảm, giá trị sau giảm là 180.000 đồng.
- Phí giao là 20.000 đồng. Tổng tiền phải trả ban đầu bằng 920.000 đồng.

Chính sách được chốt riêng cho ca này:

1. Khi tạo đơn, hệ thống giữ tạm đủ số lượng trong một khoảng chờ do cấu hình quy định.
2. Đơn trả trước chỉ được xác nhận khi đã thu đủ tiền và giữ tồn vẫn hợp lệ.
3. Khách được hủy những đơn vị chưa bàn giao vận chuyển; ưu đãi đã phân bổ cho phần còn lại được giữ nguyên, không tính lại ngưỡng.
4. Hủy một ba lô trước giao được hoàn 360.000 đồng. Phí giao 20.000 đồng giữ nguyên vì phần hàng còn lại vẫn được giao.
5. Cửa hoàn tất dùng bộ điều kiện ở mục 5, bao gồm hoàn xong khoản tiền do hủy đã duyệt.
6. Sau khi đơn hoàn tất, bình nước vẫn có thể được xét trả theo chính sách hậu mãi. Nếu được chấp nhận trong ca này, hoàn 180.000 đồng; không hoàn phí giao.

Không đem quy tắc giữ ưu đãi hoặc phí giao của ví dụ áp dụng ngầm cho mọi cửa hàng. Đây là những quyết định cần được người có thẩm quyền nghiệp vụ chốt.

### 8.2. Diễn tiến và ý nghĩa của nhãn

| Mốc | Sự thật mới được ghi nhận | Trạng thái thương mại | Lý do |
|---|---|---|---|
| A | Tạo `DH-610`, chốt bản chụp và giữ tạm 2 X, 1 Y | Mới | Người bán chưa nhận cam kết theo cửa trả trước |
| B | Khoản thu 920.000 đồng thành công, giữ tồn còn hợp lệ, các điều kiện khác đạt | Đã xác nhận | Chấp nhận phiên bản cam kết v1 |
| C | Khách hủy 1 X chưa bàn giao; duyệt hủy và khoản hoàn 360.000 đồng | Đã xác nhận | Vẫn còn 1 X, 1 Y phải giao; khoản hoàn chưa hoàn thành |
| D | Kiện thứ nhất giao thành công 1 X | Đã xác nhận | Bình Y còn phải giao |
| E | Kiện thứ hai giao thành công 1 Y | Đã xác nhận | Lượng hàng đã kết thúc nhưng khoản hoàn do hủy vẫn đang chờ |
| F | Khoản hoàn 360.000 đồng được xác nhận thành công, không có chặn khác | Đã hoàn tất | Mọi điều kiện của chính sách đã đạt |

Ở mốc F, đối chiếu số lượng theo cam kết ban đầu:

```text
Ba lô X: 2 = 1 đã giao + 1 hủy hợp lệ + 0 còn phải giải quyết
Bình Y:  1 = 1 đã giao + 0 hủy hợp lệ + 0 còn phải giải quyết
```

Đối chiếu tiền đã biết tại cửa hoàn tất:

```text
Giá trị hàng giữ lại theo cam kết thực hiện = 360.000 + 180.000 = 540.000
Phí giao còn hiệu lực                    = 20.000
Nghĩa vụ tiền hiện có                    = 560.000
Tiền thực thu trừ hoàn thành công        = 920.000 - 360.000 = 560.000
```

Hai phía khớp nhau. Việc khớp tiền không thay thế kiểm tra bằng chứng giao hàng, và việc giao đủ không thay thế xác minh hoàn tiền.

### 8.3. Hậu mãi sau hoàn tất không viết lại lịch sử

Sau mốc F, khách yêu cầu trả bình Y. Khi yêu cầu được duyệt nhưng chưa hoàn tiền:

- Trạng thái thương mại vẫn phản ánh cam kết giao hàng đã kết thúc tại F.
- Hồ sơ hậu mãi thể hiện phần trả bình và khoản hoàn đang xử lý.
- Màn hình tổng hợp có thể hiển thị “Đã hoàn tất · Đang xử lý trả hàng”, thay vì chỉ đưa một nhãn “Hoàn tất” gây hiểu lầm.
- Tiền hoàn sau giao không được lẫn với khoản hoàn do hủy ba lô trước đó.

Khi bình được trả và khoản hoàn 180.000 đồng thành công theo chính sách ca này:

```text
Tổng hoàn thành công = 360.000 + 180.000 = 540.000
Thu ròng còn lại     = 920.000 - 540.000 = 380.000
Giải thích thu ròng  = 360.000 của 1 ba lô khách giữ + 20.000 phí giao
```

Không đổi dữ liệu gốc thành đơn ban đầu chỉ có một ba lô. Hồ sơ phải còn giải thích được ba đơn vị đã đặt, một đơn vị hủy, hai đơn vị giao và một đơn vị trả sau giao.

### 8.4. Sản phẩm bàn giao và lý do thiết kế

Bản bàn giao của ca chính gồm bảng hợp đồng trạng thái dưới đây, lịch sử A–F, đối chiếu số lượng và tiền ở trên, cùng các ca nghiệm thu mục 11. Bộ này đủ để người thiết kế màn hình, vận hành và kiểm thử dùng chung một ý nghĩa:

| Nhãn | Bảo đảm trong DH-610 | Không được suy ra | Căn cứ và tác động |
|---|---|---|---|
| Mới | Có một đơn ổn định cho ý định đặt hàng, bản chụp 2 X và 1 Y, giữ tạm theo chính sách | Chưa bảo đảm đã nhận cam kết hoặc đã thu tiền | Mã ý định, DH-610, bản chụp v1 và giữ tạm; gửi lại trả cùng đơn |
| Đã xác nhận | Đã chấp nhận v1 sau thu 920.000 và kiểm tra giữ tồn; sau hủy hợp lệ, v2 còn 1 X và 1 Y | Chưa bảo đảm mọi kiện đã giao; chưa bảo đảm hoàn do hủy đã xong | Quyết định nhận v1, thay đổi v2, liên kết khoản thu và giữ tồn; công việc kho chỉ theo phần còn hiệu lực |
| Đã hoàn tất | Đã giao 1 X và 1 Y, hủy hợp lệ 1 X, hoàn do hủy thành công 360.000; không còn chặn theo ca | Chưa hết quyền trả bình Y; không khẳng định không bao giờ còn hoàn tiền | Quyết định F trỏ v2, bằng chứng từng kiện và khoản hoàn; mở hậu mãi riêng nếu có |

Bốn lựa chọn thiết kế cần giải thích với người duyệt nghiệp vụ:

1. **Lưu phiên bản được chấp nhận:** v1 chứng minh lời hứa ban đầu, v2 chứng minh phần hủy có hiệu lực; nếu sửa số lượng gốc thành 1 X, không thể giải thích khoản hoàn 360.000.
2. **Tổng hợp theo từng dòng và lượng:** hai bằng chứng giao khác nhau mới chứng minh 1 X và 1 Y đã kết thúc; chỉ nhãn kiện đầu tiên sẽ làm đơn hoàn tất ở mốc D quá sớm.
3. **Chọn cửa tiền minh bạch:** ca này chờ khoản hoàn do hủy thành công, nên E vẫn xác nhận và F mới hoàn tất. Một cửa hàng chọn cửa khác phải thay điều kiện rõ ràng, không để từng màn hình tự hiểu.
4. **Giữ hậu mãi độc lập:** trả bình sau F không phủ nhận việc đã giao trước đó; lịch sử hoàn tất vẫn còn, còn hồ sơ trả giải thích khoản hoàn thêm 180.000 và thu ròng 380.000.

**Nhánh ngoại lệ của ca chính:** nếu khoản hoàn 360.000 thất bại tại E, đơn chưa vượt cửa tiền của chính sách. Giữ nguyên phần giao đã được công nhận, ghi nghĩa vụ 360.000 chưa giải quyết và giao người xử lý khoản hoàn. Một thông báo thất bại lặp không sinh nghĩa vụ mới; một lần thử thay thế phải liên kết cùng nghĩa vụ và chỉ bắt đầu theo kết quả đã xác minh, không song song tùy tiện với một giao dịch còn chưa rõ kết quả. Khi có đúng một khoản hoàn thành công 360.000 và không còn chặn, mới ghi F một lần. Không đánh dấu tiền đã hoàn chỉ để cho phép đóng đơn.

## 9. Các trường hợp biên làm lộ định nghĩa chưa đủ

### 9.1. Hai khách mua đơn vị cuối

Đây là ca độc lập, không cộng số liệu với `DH-610`. Sản phẩm Z chỉ còn một đơn vị thực sự khả dụng. Hai yêu cầu tạo đơn gần nhau cùng nhìn thấy thông tin còn hàng.

Cần chốt một trong các chính sách nhận đơn, chẳng hạn chỉ đơn có quyền giữ tồn hợp lệ mới được xác nhận. Khi đó:

- Có thể cả hai yêu cầu được tiếp nhận thành đơn mới nếu chính sách cho phép chờ xét.
- Không được xác nhận cả hai dựa trên cùng đơn vị tồn đó.
- Đơn không giữ được tồn phải được thông báo và xử lý ở nhánh phù hợp: chờ nguồn hàng được phép, đề nghị thay thế hoặc từ chối.
- Nếu đơn không được nhận đã thu tiền, vẫn phải giải quyết tiền; đổi nhãn thành hết hạn không xóa khoản thu.

Tiêu chí cốt lõi là quyền thực hiện không được cấp trùng, chứ không phải giao diện nào cập nhật nhanh hơn.

### 9.2. Khách bấm đặt hàng lại vì chờ lâu

Cùng một ý định đặt hàng có thể được gửi lại do mất mạng. Đặc tả cần cho biết đâu là cùng ý định và đâu là một lần mua mới thật sự. Với cùng ý định đã được nhận:

- Trả lại mã đơn và kết quả hiện tại.
- Không tạo thêm đơn, không giữ thêm tồn, không tiêu thụ thêm một lượt ưu đãi.
- Nếu khoản thu cũng được gửi lại, không được coi đó là quyền tự động thu thêm.

Một khách chủ động mua lại sau khi đã xem kết quả cũ là ý định mới. Không chặn mọi giao dịch giống giỏ và số tiền chỉ vì chúng trông giống nhau.

### 9.3. Nhân viên xác nhận trong lúc khách hủy

Chỉ ghi thời gian ai bấm trước trên màn hình là chưa đủ. Phải xác định điểm quyết định có hiệu lực và cách đánh giá phiên bản hiện hành.

Ví dụ, nếu hủy đã được chấp thuận trước khi yêu cầu xác nhận được ghi nhận, hệ thống không được nhận lại toàn bộ cam kết cũ. Nếu xác nhận có hiệu lực trước, yêu cầu hủy phải được xét theo quy tắc hủy của đơn đã xác nhận. Cả hai bên nhận kết quả nhất quán; không vừa hủy và giải phóng hàng vừa mở lệnh kho cho cùng lượng.

### 9.4. Chỉ một trong hai kiện đã giao

Không lấy thông báo “đã giao” đầu tiên làm tín hiệu hoàn tất cả đơn. Phải gắn bằng chứng vào đúng nhóm giao, dòng và số lượng. Mọi đơn vị thuộc cam kết còn hiệu lực đều cần kết quả.

Nếu kiện thứ hai thất lạc, đơn có thể tiếp tục ở trạng thái xác nhận với ngoại lệ thực hiện, cho đến khi có quyết định giao bù, hủy phần còn lại hoặc cách giải quyết khác. Tạo nhãn “hoàn tất một phần” mà không giải thích nghĩa vụ còn lại chỉ đổi tên vấn đề.

### 9.5. Tiền đã thu nhưng đơn bị từ chối

Nhánh từ chối không phải nhánh hoàn tất bán hàng. Trạng thái thương mại có thể là đã từ chối trong khi thanh toán đang chờ hoàn. Màn hình và hàng đợi vận hành phải làm nổi bật nghĩa vụ hoàn đó.

Không bắt buộc giữ đơn ở mới chỉ để nhắc nhân viên hoàn tiền nếu hệ thống có trục tiền và hàng đợi ngoại lệ rõ ràng. Nhưng cũng không được chuyển đã từ chối rồi làm mất dấu khoản tiền còn phải trả khách.

### 9.6. Nhận lại bằng chứng cũ sau khi đã hoàn tất

Một thông báo giao hàng trùng không tạo lần hoàn tất thứ hai. Một thông báo cũ “giao thất bại” đến sau bằng chứng giao thành công không được tự kéo đơn về xác nhận. Cần đánh giá nguồn, thứ tự nghiệp vụ và quan hệ với kết quả đã được công nhận.

Nếu bằng chứng đã công nhận thực sự sai, phải có quy trình sửa sai giữ dấu vết và giải quyết nghĩa vụ phát sinh. Không xóa lịch sử để làm như quyết định cũ chưa từng tồn tại.

### 9.7. Hết thời hạn trả hàng không phải bằng chứng giao thành công

Nếu doanh nghiệp muốn “đóng toàn bộ vòng đời” sau một thời hạn, đó là khái niệm bổ sung. Bộ đếm thời gian không thay thế bằng chứng giao hoặc nghĩa vụ tiền còn mở. Cũng không được tự suy rằng mọi loại quyền hậu mãi đều hết chỉ vì một mốc nội bộ đã đến.

## 10. Dữ liệu và màn hình cần có để ba nhãn giải thích được

### 10.1. Dữ liệu tối thiểu cho lịch sử quyết định

| Nhóm dữ liệu | Câu hỏi cần giải thích |
|---|---|
| Định danh đơn và ý định tạo đơn | Tại sao đây là một đơn, không phải hai đơn do gửi lại? |
| Phiên bản cam kết và phiên bản chính sách | Xác nhận nội dung nào, theo điều kiện nào? |
| Trạng thái trước, sau và lý do | Điều gì thực sự thay đổi? |
| Sự kiện căn cứ | Bằng chứng nào cho phép quyết định? |
| Người hoặc tiến trình quyết định | Ai chấp nhận và ai duyệt ngoại lệ? |
| Thời điểm xảy ra, nhận và quyết định | Vì sao số liệu có độ trễ? |
| Liên kết tác động | Giữ tồn, ưu đãi, nhiệm vụ thực hiện và tiền đã được xử lý thế nào? |
| Phần nghĩa vụ còn mở | Vì sao chưa được hoàn tất dù đã giao phần lớn? |

Không chỉ lưu cột trạng thái hiện tại. Nếu trạng thái bị sửa, người kiểm tra cần biết quyết định cũ, lý do sửa và dữ liệu thay thế.

Một bản ghi quyết định minh họa có thể được mô tả ở mức nghiệp vụ như sau:

```text
Đơn: DH-610
Chuyển: ĐÃ_XÁC_NHẬN -> ĐÃ_HOÀN_TẤT
Cam kết đang xét: v2, đã hủy hợp lệ 1 ba lô
Bằng chứng hàng: giao 1 X, giao 1 Y; không còn lượng phải giải quyết
Bằng chứng tiền: thu 920.000, hoàn do hủy 360.000 đã thành công
Cửa kiểm soát: không còn khoản hoàn đã duyệt chờ xử lý; không có chặn khác
Quyết định: kết thúc cam kết thực hiện, vẫn bảo lưu luồng hậu mãi
```

Đây không phải lược đồ cơ sở dữ liệu bắt buộc. Mục đích là chứng minh người khác có thể đọc hồ sơ và hiểu vì sao nhãn được gán.

### 10.2. Hiển thị cho khách và vận hành

Với khách, lời giải thích cần giúp họ biết bước tiếp theo và quyền hành động. Ví dụ:

- Mới: “Đã ghi nhận yêu cầu. Cửa hàng đang kiểm tra khả năng thực hiện.”
- Đã xác nhận: “Cửa hàng đã nhận đơn theo thông tin được xác nhận. Xem tiến độ từng phần hàng bên dưới.”
- Đã hoàn tất: “Phần thực hiện của đơn đã kết thúc. Bạn vẫn có thể xem điều kiện và gửi yêu cầu hậu mãi phù hợp.”

Không dùng lời hứa “chắc chắn giao đúng ngày” nếu định nghĩa xác nhận không bao gồm bảo đảm đó. Không dùng “không thể thay đổi” như một kết luận tuyệt đối nếu vẫn có quy trình thay đổi được xét duyệt.

Với vận hành, bổ sung lý do chờ: thiếu bằng chứng giao, còn lượng chưa xử lý, hoàn do hủy chưa xong hoặc có hồ sơ đang chặn. Nhãn đầu đơn chỉ là điểm vào, không phải toàn bộ thông tin để xử lý.

### 10.3. Báo cáo phải gọi đúng chỉ tiêu

Các chỉ tiêu “đơn đã tạo”, “đơn được chấp nhận”, “đơn hoàn tất thực hiện”, “đơn hủy toàn bộ” và “đơn có hậu mãi” trả lời các câu hỏi khác nhau. Một đơn có thể vừa thuộc nhóm hoàn tất thực hiện vừa có hậu mãi; không nhất thiết là lỗi dữ liệu.

Cần xác định đơn được tính theo thời điểm nào và có đếm lại khi điều chỉnh không. Không lấy số đơn từng vào trạng thái xác nhận cộng với số đơn hiện ở xác nhận, vì đó là hai cách đếm khác nhau. Không gọi tiền trên đơn hoàn tất là doanh thu kế toán đã ghi nhận nếu chưa có quy tắc kế toán tương ứng.

## 11. Tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây dựa trên chính sách ca chính, không thay thế quyết định nghiệp vụ của cửa hàng khác.

### 11.1. Ghi nhận đơn và nhận lại yêu cầu

```text
Cho trước ý định đặt hàng K đã tạo thành DH-610 ở trạng thái mới,
khi hệ thống nhận lại cùng ý định K với nội dung không thay đổi,
thì trả về DH-610 và trạng thái hiện tại,
và không tạo thêm đơn, không giữ tồn hoặc tiêu thụ ưu đãi thêm lần nữa.
```

Nếu nội dung của cùng mã ý định bị thay đổi, tiêu chí riêng phải quy định từ chối xung đột hoặc yêu cầu tạo ý định mới. Không âm thầm trả về một đơn có nội dung khác với điều khách đang nghĩ.

### 11.2. Xác nhận đơn trả trước

```text
Cho trước đơn mới cần trả trước 920.000 đồng,
khi đã thu đủ tiền nhưng quyền giữ tồn đã hết hiệu lực,
thì không tự xác nhận chỉ vì tiền đã về,
và ghi nhận ngoại lệ cần giải quyết khả năng thực hiện cùng khoản tiền thực thu.
```

```text
Cho trước DH-610 còn giữ tồn hợp lệ cho 2 X và 1 Y,
khi khoản thu 920.000 đồng thành công và mọi điều kiện nhận đơn khác đạt,
thì ghi nhận một quyết định xác nhận cho phiên bản cam kết hiện tại,
và việc xử lý lại cùng sự kiện không tạo tác động xác nhận trùng.
```

### 11.3. Chặn hoàn tất khi còn nghĩa vụ

```text
Cho trước một đơn có hai nhóm giao và mới một nhóm giao thành công,
khi đánh giá cửa hoàn tất,
thì đơn chưa được hoàn tất,
và lý do chỉ rõ phần số lượng chưa có kết quả cuối.
```

```text
Cho trước DH-610 đã giao 1 X và 1 Y, hủy hợp lệ 1 X,
nhưng khoản hoàn 360.000 đồng do hủy mới được duyệt và chưa thành công,
khi đánh giá cửa hoàn tất,
thì vẫn ở đã xác nhận theo chính sách của ca này,
và không trình bày khoản hoàn đang chờ thành tiền đã trả khách.
```

### 11.4. Hoàn tất và hậu mãi

```text
Cho trước DH-610 đã kết thúc đủ số lượng, khoản hoàn do hủy đã thành công,
không còn chặn khác và thu ròng là 560.000 đồng,
khi đánh giá cửa hoàn tất,
thì đơn được hoàn tất một lần và lưu đủ bằng chứng.
```

```text
Cho trước DH-610 đã hoàn tất và bình Y đủ điều kiện xét trả,
khi khách gửi yêu cầu trả bình,
thì mở hồ sơ hậu mãi liên kết đúng đơn vị hàng,
không từ chối chỉ vì trạng thái thương mại là đã hoàn tất,
và không xóa thời điểm hoàn tất thực hiện ban đầu.
```

### 11.5. Không cấp trùng đơn vị tồn cuối

```text
Cho trước sản phẩm Z chỉ còn một đơn vị khả dụng,
khi hai đơn cùng xin xác nhận theo chính sách cần giữ tồn,
thì tối đa một đơn có cam kết được chấp nhận dựa trên đơn vị đó,
và đơn còn lại có kết quả nghiệp vụ rõ ràng, không bị xác nhận thiếu căn cứ.
```

Bộ tiêu chí cần quan sát được cả trạng thái và tác động. Chỉ kiểm tra chữ trên màn hình mà không kiểm tra giữ tồn, tiền hoặc phiên bản cam kết sẽ bỏ sót lỗi quan trọng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Mới” nghĩa là tạo trong hôm nay | Trộn tuổi bản ghi với mức cam kết, khiến đơn chờ lâu biến mất khỏi hàng cần nhận | Định nghĩa mới bằng quyết định chưa chấp nhận; thêm thời gian chờ và cảnh báo riêng |
| “Đã xác nhận” tự đồng nghĩa đã thanh toán | Không biểu diễn được đơn thu khi giao; báo cáo tiền ghi thu không có bằng chứng | Tách cửa nhận theo phương thức và trục tiền; COD có thể xác nhận trong khi thực thu bằng 0 |
| Kho in phiếu là hoàn tất | Dùng bằng chứng chuẩn bị thay cho giao thành công; khách còn chờ nhưng hệ thống đóng việc | Chỉ cho phiếu mở tác vụ kho; cửa hoàn tất kiểm đúng kết quả hàng và nghĩa vụ tiền đã chọn |
| Một kiện giao xong là cả đơn xong | Thông báo đầu tiên che lượng chưa giao của kiện khác | Gắn bằng chứng theo dòng, lượng và nhóm giao; DH-610 tại D còn bình Y nên chưa hoàn tất |
| Không còn lượng phải giao là hoàn tất thành công | Đơn hủy toàn bộ cũng thỏa điều kiện này, làm phồng số đơn bán thành công | Tách kết quả hủy/từ chối; trong chính sách bài, hoàn tất bán hàng còn cần có ít nhất một đơn vị đã giao |
| Đổi xác nhận lùi về mới để đảo mọi tác động | Nhãn lùi không tự hủy việc kho, trả quyền ưu đãi hoặc giải phóng đúng tồn | Dùng nghiệp vụ điều chỉnh có quyền và phạm vi, kiểm từng tác động cùng lịch sử phiên bản |
| Hoàn tất thì không cho mở yêu cầu trả | Trộn kết thúc thực hiện với kết thúc quyền hậu mãi, từ chối sai một yêu cầu hợp lệ | Kiểm quyền trả theo đơn vị và chính sách; giữ mốc hoàn tất, mở hồ sơ trả và trạng thái tổng hợp riêng |
| Một cột trạng thái đủ cho mọi báo cáo | Không truy được tiền, phần giao và hồ sơ trả; chỉ tiêu “đang ở” bị cộng với “từng vào” | Định nghĩa chỉ tiêu và thời điểm; tổng hợp từ sự thật chi tiết, giữ lịch sử quyết định và không tự gọi thu ròng là doanh thu kế toán |

## Bài thực hành

Các bài là những tình huống độc lập. Mỗi bài dùng chính sách của đề mình, không ghép tiền hoặc số lượng với DH-610.

### Bài 1. Phân biệt lời hứa của ba nhãn

**Dữ kiện:** Cửa hàng tạo đơn `N-21` với một đèn giá 300.000 đồng, phí giao 20.000 đồng, tổng 320.000 đồng và một mã ý định mua ổn định. Phương thức là thu khi giao; sau kiểm tra địa chỉ và giữ được một đèn, cửa hàng có thể nhận đơn dù chưa thu tiền. Chưa có quyết định nhận đơn. Trang theo dõi đang ghi “Mới: cửa hàng đã cam kết giao ngày mai và đã nhận đủ 320.000 đồng”.

**Đầu ra:** (1) Chỉ ra hai khẳng định thiếu căn cứ và viết lại lời nhắn; (2) xác định bằng chứng cần thêm để chuyển xác nhận; (3) nêu số tiền được phép hiển thị là đã thu trước lúc giao.

<details>
<summary>Đáp án gợi ý bài 1</summary>

1. “Đã cam kết giao ngày mai” và “đã nhận đủ” đều thiếu căn cứ. Có thể viết: “Đã ghi nhận yêu cầu N-21, tổng cần thanh toán khi giao là 320.000 đồng. Cửa hàng đang kiểm tra để nhận đơn.” Mã đơn chứng minh tiếp nhận, không chứng minh lời hứa ngày giao hoặc thu tiền.
2. Cần quyết định chấp nhận gắn với đúng bản chụp, địa chỉ đủ điều kiện và giữ một đèn còn hiệu lực; các kiểm tra khác mà chính sách yêu cầu phải đạt. Sau đó nhãn xác nhận nói cửa hàng đã nhận cam kết, không tự nói đèn đã bàn giao.
3. Đã thu là 0 đồng theo dữ kiện; 320.000 là khoản dự kiến thu khi giao. Ghi riêng hai con số để không dùng một cam kết thanh toán thay bằng chứng tiền.

</details>

### Bài 2. Đánh giá cửa hoàn tất khi còn khoản hoàn

**Dữ kiện:** Đơn trả trước `F-32` có 3 hộp giống nhau, mỗi hộp 150.000 đồng, giảm cấp đơn 45.000 đồng chia đều, phí giao 15.000 đồng giữ nguyên khi hủy một hộp. Đã thu đủ lúc xác nhận. Hai hộp đã giao trong hai kiện, một hộp chưa bàn giao đã được hủy hợp lệ; không còn việc giao hoặc chặn khác. Chính sách chỉ hoàn tất khi có hàng đã giao và các khoản hoàn do hủy đã thành công. Khoản hoàn một hộp đang chờ, sau đó thành công; cùng thông báo thành công được gửi lại hai lần.

**Đầu ra:** (1) Tính tổng ban đầu, khoản hoàn và thu ròng cuối; (2) xác định nhãn trước và sau kết quả hoàn; (3) viết một tiêu chí kiểm tra thông báo lặp không làm tăng hoàn hoặc tạo quyết định hoàn tất thứ hai.

<details>
<summary>Đáp án gợi ý bài 2</summary>

1. Mỗi hộp sau giảm là 150.000 − 15.000 = 135.000 đồng. Tổng đã thu là 450.000 − 45.000 + 15.000 = 420.000; hoàn một hộp 135.000; thu ròng cuối 285.000 = 2 × 135.000 + 15.000. Giữ phân bổ và phí đã công bố, không lấy giá chưa giảm để hoàn.
2. Khi hoàn chờ: vẫn đã xác nhận theo cửa tiền đề bài dù lượng còn phải giao bằng 0. Khi hoàn thành công và không còn chặn: đã hoàn tất. Bảo toàn số lượng 3 = 2 giao + 1 hủy, không sửa số đặt gốc thành 2.
3. **Cho trước** giao dịch hoàn R-32 đã thành công 135.000 và quyết định hoàn tất D-32 đã ghi nhận, **khi** nhận lại hai thông báo cùng giao dịch, **thì** tổng hoàn vẫn 135.000, thu ròng vẫn 285.000, không tạo thêm nghĩa vụ hoàn hoặc D-32 mới. Số thông báo không phải số giao dịch kinh tế.

</details>

### Bài 3. Đơn vị cuối và tiền đến muộn

**Dữ kiện:** Sản phẩm U còn một đơn vị, giá 600.000 đồng, không giảm và không phí. K1 tạo `R-41` ở trạng thái mới, giữ tạm U nhưng hết hạn trước khi thu có kết quả. U sau đó được cấp hợp lệ cho `R-42` và đơn này đã xác nhận. Khoản thu C-41 của R-41 báo thành công 600.000 đồng muộn; không còn nguồn hàng thay thế và cửa hàng đã quyết định không nhận R-41. Cùng ý định K1, cùng nội dung được gửi lại; kết quả C-41 cũng được gửi lại. Chính sách yêu cầu hoàn đủ nếu không nhận đơn đã thu.

**Đầu ra:** Lập bảng kết quả cho R-41, R-42 và tiền C-41; nêu điều không được làm với giữ tồn, lượt ưu đãi và số đơn; viết ba tiêu chí nghiệm thu cho tiền đến muộn, gửi lại và hoàn đang chờ.

<details>
<summary>Đáp án gợi ý bài 3</summary>

| Đối tượng | Kết quả phải thể hiện | Lý do |
|---|---|---|
| R-41 | Nhánh không nhận theo quyết định đã có, không gán xác nhận hoặc hoàn tất bán hàng | Tiền về không tái tạo quyền giữ U đã hết hạn |
| R-42 | Giữ cam kết đã nhận và quyền đối với U hợp lệ | Không tước hàng chỉ vì kết quả tiền của đơn khác đến muộn |
| C-41 | Một khoản thực thu 600.000 và nghĩa vụ hoàn 600.000; hoàn chờ tách khỏi hoàn thành công | Không được che tiền bằng nhãn từ chối, cũng không được giả ghi đã hoàn |

Không tạo đơn thứ hai cho K1, không giữ thêm U, không tiêu thụ lượt ưu đãi nếu không có quyền phát sinh; bài này không có ưu đãi để tự suy ra một tác động khấu trừ. Khi C-41 lặp, tổng thu vẫn 600.000. Khi hoàn thành công một lần, thu ròng của R-41 về 0.

- **Cho trước** R-42 sở hữu giữ tồn hợp lệ và R-41 không được nhận, **khi** C-41 báo thu thành công muộn, **thì** không xác nhận R-41 hoặc cấp U lần hai; ghi ngoại lệ tiền và nghĩa vụ hoàn 600.000.
- **Cho trước** K1 đã liên kết R-41, **khi** nhận lại cùng K1/cùng nội dung và C-41, **thì** trả cùng R-41 với kết quả hiện tại, tổng thu không tăng và không sinh thêm nghĩa vụ hoàn.
- **Cho trước** khoản hoàn cho C-41 còn chờ, **khi** hiển thị hoặc thử xử lý lại, **thì** hiện đúng nghĩa vụ chưa xong, không báo khách đã nhận tiền và không tạo một khoản hoàn độc lập khác trong lúc kết quả cũ chưa rõ.

</details>

### Bài 4. Tổng hợp hợp đồng ý nghĩa cho ba nhãn

Một cửa hàng cho phép đơn trả trước và thu khi giao. Khi tiếp nhận, hệ thống tạo mã đơn và giữ tồn tạm. Cửa hàng xác nhận đơn thu khi giao sau kiểm tra điều kiện nhận đơn, không chờ thu tiền. Với đơn trả trước, phải có đủ tiền và giữ tồn hợp lệ.

Đơn có thể giao nhiều kiện. Cửa hàng chọn kết thúc cam kết thực hiện khi mọi đơn vị đã giao hoặc hủy hợp lệ, có ít nhất một đơn vị đã giao, đã có bằng chứng thu tiền thuộc nghĩa vụ hiện tại và không còn khoản hoàn do hủy đang chờ. Tiền hãng vận chuyển chưa chuyển về cửa hàng được theo dõi ở đối soát, không phải chặn hoàn tất trong chính sách bài tập này. Hậu mãi phát sinh sau hoàn tất được quản lý riêng.

Hãy tạo bốn đầu ra:

1. Bảng định nghĩa mới, đã xác nhận, đã hoàn tất: điều bảo đảm, điều không bảo đảm và bằng chứng cần có.
2. Bảng chuyển trạng thái, bao gồm ít nhất một nhánh không thành công ngoài ba nhãn.
3. Sáu tiêu chí nghiệm thu kiểm tra được cả nhãn và tác động.
4. Lời giải thích cho khách của ba trạng thái, không hứa nhiều hơn dữ liệu bảo đảm.

Xét riêng các tình huống, không cộng chúng thành một đơn:

- T1: Đơn thu khi giao đủ điều kiện nhận đơn nhưng chưa thu đồng nào.
- T2: Đơn trả trước đã thu đủ nhưng giữ tồn hết hạn trước khi nhận được kết quả thanh toán.
- T3: Đơn xác nhận có hai kiện; một kiện đã giao, một kiện đang vận chuyển.
- T4: Mọi hàng đã giao hoặc hủy, nhưng còn khoản hoàn do hủy chưa thực hiện thành công.
- T5: Đơn đã hoàn tất; khách mở một yêu cầu trả hợp lệ.
- T6: Toàn bộ hàng bị hủy trước giao; không còn lượng phải giao.

Dừng lại và tự xây dựng đầu ra trước khi mở phần đối chiếu. Không chỉ trả lời tên trạng thái; giải thích điều kiện còn thiếu và nghĩa vụ cần tiếp tục theo dõi.

<details>
<summary>Đáp án gợi ý bài 4: sáu tình huống độc lập</summary>

| Tình huống | Kết luận theo chính sách đề bài | Điểm phải quan sát thêm |
|---|---|---|
| T1 | Có thể đã xác nhận | Điều kiện thu khi giao đã đạt; không hiển thị đã thanh toán |
| T2 | Không tự xác nhận | Phải giải quyết nguồn hàng và tiền đã thu; có kết quả ngoại lệ rõ |
| T3 | Chưa hoàn tất | Lượng trong kiện thứ hai còn nghĩa vụ thực hiện |
| T4 | Chưa hoàn tất theo chính sách đã cho | Khoản hoàn do hủy chưa thành công vẫn chặn |
| T5 | Giữ lịch sử hoàn tất, mở hậu mãi | Không coi hoàn tất là mất quyền yêu cầu trả |
| T6 | Nhánh đã hủy, không phải hoàn tất thành công | Giải phóng đúng tồn, xử lý tiền và ưu đãi theo chính sách |

Với T1, không cần đợi hãng vận chuyển chuyển tiền để xác nhận đơn. Với cửa hoàn tất của đơn thu khi giao trong đề, phải có bằng chứng đã thu từ khách; việc đối soát chuyển tiền là khía cạnh khác. Phân biệt hai mốc đó là một phần của định nghĩa, không phải chi tiết có thể để người lập trình tự đoán.

</details>

<details>
<summary>Đáp án gợi ý bài 4: bốn đầu ra bàn giao</summary>

Mỗi trạng thái cần chỉ ra đối tượng, phát biểu nghiệp vụ được bảo đảm, điều kiện vào, điều kiện thoát, hành động được phép và phần không bảo đảm. Mỗi lần chuyển cần có sự kiện, cửa kiểm soát, người có quyền, dữ liệu phiên bản, tác động và quy tắc xử lý lặp.

Một tiêu chí tốt không chỉ nói “đơn hiển thị đã xác nhận”. Nó còn kiểm tra cam kết nào được nhận, tồn có bị cấp trùng không, tiền có bị ghi nhận sai không và yêu cầu gửi lại có tạo tác động thêm không. Một lời giải thích cho khách cũng phải giữ cùng nghĩa đó, chỉ đơn giản hóa cách diễn đạt chứ không thay đổi lời hứa.

**Đầu ra 1 và 4: hợp đồng trạng thái và lời giải thích cho khách.**

| Nhãn | Điều bảo đảm và bằng chứng | Điều không bảo đảm | Lời giải thích cho khách |
|---|---|---|---|
| Mới | Một mã đơn cho ý định mua, bản chụp và giữ tạm theo đề; có kết quả tiếp nhận | Chưa chấp nhận bán, chưa chắc đã thu | “Đã ghi nhận yêu cầu. Cửa hàng đang kiểm tra để nhận đơn.” |
| Đã xác nhận | Quyết định nhận đúng phiên bản, giữ tồn hợp lệ; trả trước có đủ tiền, COD đạt điều kiện nhận | Chưa giao xong; COD chưa chắc đã thu | “Cửa hàng đã nhận đơn. Bạn có thể theo dõi từng phần hàng và tình trạng thanh toán.” |
| Đã hoàn tất | Mọi đơn vị đã giao hoặc hủy, có hàng đã giao, có bằng chứng thu cho nghĩa vụ hiện tại và hoàn do hủy đã xong | Không chấm dứt mọi quyền hậu mãi; không chứng minh hãng đã chuyển tiền về cửa hàng | “Phần thực hiện của đơn đã kết thúc. Yêu cầu hậu mãi đủ điều kiện vẫn được tiếp nhận.” |

**Đầu ra 2: chuyển trạng thái tối thiểu.**

| Từ | Điều kiện hoặc sự kiện | Đến và tác động cần kiểm |
|---|---|---|
| Chưa có đơn | Tiếp nhận hợp lệ, ý định chưa có đơn | Mới; tạo một mã, bản chụp và giữ tạm theo chính sách |
| Mới | Đạt cửa nhận theo phương thức và phiên bản | Đã xác nhận; ghi quyết định một lần, mở công việc đúng phạm vi |
| Mới | Không đạt cửa nhận và đã có quyết định không tiếp tục | Từ chối/hết hạn theo chính sách; giải quyết giữ tồn, quyền ưu đãi và tiền thực thu |
| Đã xác nhận | Giao/hủy hợp lệ bổ sung bằng chứng nhưng còn chặn | Giữ xác nhận; nêu lượng hoặc tiền chưa giải quyết |
| Đã xác nhận | Đạt toàn bộ cửa hoàn tất và có hàng đã giao | Đã hoàn tất một lần, lưu căn cứ |
| Đã xác nhận | Hủy toàn bộ trước giao có hiệu lực | Đã hủy; không tăng chỉ tiêu hoàn tất bán hàng, xử lý các tác động liên quan |
| Đã hoàn tất | Yêu cầu trả đạt điều kiện xét | Giữ lịch sử hoàn tất, mở hồ sơ hậu mãi, chưa tự ghi hoàn tiền thành công |

**Đầu ra 3: sáu tiêu chí quan sát được cả nhãn và tác động.**

1. **Cho trước** đơn COD mới giữ tồn còn hiệu lực và mọi điều kiện nhận đạt, **khi** chấp nhận phiên bản hiện tại, **thì** xác nhận một lần nhưng số thực thu vẫn 0 nếu chưa có bằng chứng thu; không gửi công việc kho trùng khi quyết định được xử lý lại.
2. **Cho trước** T2 đã thu đủ nhưng giữ tồn hết hạn, **khi** đánh giá nhận đơn, **thì** không xác nhận tự động, giữ khoản thu thật và mở ngoại lệ nguồn hàng/tiền; không cấp tồn giả.
3. **Cho trước** T3 còn lượng của kiện thứ hai đang vận chuyển, **khi** kiện thứ nhất báo giao thành công, **thì** đơn chưa hoàn tất, lượng còn mở vẫn đúng và không bị xóa khi tổng hợp đầu đơn.
4. **Cho trước** T4 chỉ còn khoản hoàn do hủy đang chờ, **khi** đánh giá hoàn tất, **thì** cửa tiền chưa đạt; khi khoản hoàn thành công và mọi điều kiện khác đạt, chỉ tạo một quyết định hoàn tất, không cộng lại khoản hoàn khi thông báo lặp.
5. **Cho trước** T5 có yêu cầu trả hợp lệ, **khi** tiếp nhận, **thì** giữ mốc hoàn tất và mở hồ sơ đúng đơn vị; khoản hoàn chỉ được ghi thành công khi có kết quả phù hợp, không phải khi tạo yêu cầu.
6. **Cho trước** T6 đã hủy toàn bộ trước giao, **khi** tổng hợp kết quả, **thì** phân loại đã hủy thay vì hoàn tất bán hàng; kiểm giải phóng đúng giữ tồn và giải quyết tiền/ưu đãi theo chính sách, không làm lại tác động khi cùng quyết định hủy lặp.

Các đầu ra phải thống nhất: nếu bảng định nghĩa cho COD xác nhận trước thu nhưng tiêu chí lại đòi thực thu ngay lúc nhận đơn, hợp đồng còn mâu thuẫn và chưa bàn giao được.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đơn được gọi là mới dù đã tồn tại hai ngày không nhất thiết là lỗi trạng thái?
2. Quyết định xác nhận gắn với mã đơn hay với phiên bản cam kết cụ thể có ý nghĩa gì khi khách đổi số lượng?
3. Tại sao bằng chứng thu COD từ khách và tiền đối soát đã về cửa hàng cần tách nhau khi định nghĩa hoàn tất?
4. Vì sao đơn hủy toàn bộ không nên được tính hoàn tất bán hàng chỉ vì không còn lượng phải giao?
5. Một thông báo giao thất bại đến sau giao thành công có luôn bị bỏ qua không? Phân biệt lặp/cũ với đính chính có căn cứ.
6. Nếu dịch vụ gửi thư xác nhận lỗi, có nên chạy lại quyết định nhận đơn và giữ tồn để gửi thư lần nữa không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Trong định nghĩa bài, mới nói người bán chưa chấp nhận cam kết, không nói tuổi bản ghi. Hai ngày có thể là cảnh báo chậm xử lý, nhưng phải có chỉ tiêu thời gian riêng, không đổi nghĩa nhãn để che chậm.
2. Phải biết phiên bản được nhận: mã đơn chỉ nhận diện hồ sơ, không chứng minh phần thêm sau đã được người bán chấp nhận. Thay đổi số lượng cần xét lại giá, nguồn hàng và các quyền theo chính sách, giữ phiên bản cũ để truy vết.
3. Hãng xác nhận đã thu chứng minh một mốc khác với chuyển tiền đối soát. Doanh nghiệp phải chọn mốc nào chặn hoàn tất; dùng đúng bằng chứng của mốc đã chọn, không báo “đã nhận tiền đối soát” chỉ từ xác nhận thu khách.
4. Hủy toàn bộ kết thúc nghĩa vụ giao theo kết quả không thành công, không có phần bán đã giao. Tách kết quả giúp không tăng sai chỉ tiêu hoàn tất, đồng thời vẫn theo dõi tiền còn phải hoàn và tác động giải phóng tồn.
5. Không luôn bỏ qua. Thông báo cũ/lặp không tự ghi đè bằng chứng mới, còn đính chính đã xác minh phải đi qua quyết định sửa sai và giải quyết nghĩa vụ liên quan. Giữ nguồn, đối tượng và lịch sử thay vì tin mọi thông báo cuối cùng đến.
6. Không. Quyết định nhận đơn và kết quả gửi thông báo là hai đối tượng; chỉ thử lại việc gửi theo cùng quyết định. Nhận lại hoặc giữ lại hàng lần nữa sẽ tạo tác động trùng dù mục tiêu chỉ là chuyển thông tin cho khách.

</details>

## Checklist nghiệm thu

- [ ] Ba nhãn đều nêu điều bảo đảm, điều không bảo đảm và đối tượng được xét, không dùng tuổi bản ghi để định nghĩa mới.
- [ ] Mỗi quyết định xác nhận liên kết phiên bản dòng, giá, thanh toán và điều kiện thực hiện mà người bán thực sự chấp nhận.
- [ ] Cửa trả trước và cửa thu khi giao được đặc tả riêng; xác nhận không tự ghi số đã thu nếu thiếu bằng chứng.
- [ ] Điều kiện hoàn tất nói rõ nghĩa vụ nào kết thúc và mốc tiền nào được chọn, kể cả hoàn do hủy còn chờ.
- [ ] Số lượng từng dòng thỏa cam kết bằng giao được công nhận, hủy hợp lệ và phần còn phải giải quyết; một kiện không đại diện cả đơn.
- [ ] Hủy toàn bộ, từ chối, hết hạn và đóng ngoại lệ có kết quả riêng, không bị ép thành hoàn tất bán hàng.
- [ ] Hai yêu cầu tranh đơn vị cuối không được cùng xác nhận dựa trên một quyền giữ tồn; tiền đến muộn có nhánh giải quyết rõ.
- [ ] Gửi lại cùng ý định/cùng nội dung không tạo thêm đơn, giữ tồn hoặc tiêu thụ ưu đãi; cùng mã khác nội dung có kết quả xung đột rõ.
- [ ] Sự kiện thu, hoàn hoặc giao lặp không cộng tác động lần hai; thông báo cũ và đính chính được phân biệt có căn cứ.
- [ ] Yêu cầu hậu mãi sau hoàn tất được xét theo quyền liên quan, giữ lịch sử giao và không tự coi tạo hồ sơ là hoàn tiền thành công.
- [ ] Lời hiển thị cho khách, hàng đợi vận hành và chỉ tiêu báo cáo dùng cùng hợp đồng ý nghĩa, không hứa quá bằng chứng.
- [ ] Readback lịch sử chỉ ra sự kiện, nguồn, phiên bản, quyết định và nghĩa vụ còn mở; quyền đóng ngoại lệ không tạo tiền hoặc giao hàng giả.

## 12. Tóm tắt để áp dụng khi phân tích yêu cầu mới

“Mới” trả lời liệu yêu cầu đặt hàng đã được ghi nhận; “đã xác nhận” trả lời liệu người bán đã chấp nhận một cam kết cụ thể; “đã hoàn tất” trả lời liệu nghĩa vụ thuộc phạm vi đã chọn đã kết thúc đủ điều kiện. Chúng không lần lượt có nghĩa là vừa tạo, đã trả tiền và không bao giờ còn việc phải làm.

Trước khi dùng ba nhãn để điều khiển hệ thống, hãy viết rõ:

- Cam kết và phiên bản nào đang được xét.
- Điều kiện tiếp nhận, chấp nhận và kết thúc của từng phương thức bán.
- Cách tổng hợp số lượng từng dòng, tiền thu và tiền hoàn đã biết.
- Nhánh hết hạn, từ chối, hủy toàn bộ và ngoại lệ, thay vì ép mọi đơn đi đến hoàn tất thành công.
- Quy tắc cho đơn vị tồn cuối, yêu cầu lặp và các sự kiện đến muộn.
- Quyền hậu mãi vẫn được theo dõi thế nào sau khi phần thực hiện đã kết thúc.

Một trạng thái tốt không cần gánh mọi sự thật của đơn hàng. Nó cần nói đúng một phần sự thật có ý nghĩa, giữ lời hứa nhất quán và cho phép truy lại đủ bằng chứng khi có tranh chấp.

## Tài liệu tham khảo

1. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status): Tra cứu việc phân biệt trạng thái đơn, thanh toán, thực hiện và trả hàng; dùng để kiểm tra giới hạn của nhãn tổng hợp, không coi tên nhãn Shopify là định nghĩa bắt buộc cho cửa hàng trong bài.
2. [WooCommerce — Order Statuses](https://woocommerce.com/document/managing-orders/order-statuses/): Tra cứu ý nghĩa và luồng các trạng thái đơn trên một nền tảng cụ thể; đối chiếu khi lập bảng ánh xạ giữa nhãn của hệ thống và hợp đồng nghiệp vụ đã chốt.
3. [commercetools — Carts and Orders overview](https://docs.commercetools.com/api/carts-orders-overview): Tra cứu quan hệ giỏ, đơn và thanh toán cùng nhóm trạng thái đơn; giúp xác định đúng đối tượng trước khi đặt cửa chuyển hoặc tổng hợp báo cáo.
