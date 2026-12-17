# Thu nợ thất bại do thiếu tiền hoặc tài khoản bị hạn chế

Khi đến kỳ thu nợ, ngân hàng có thể không thu được tiền từ tài khoản thanh toán đã đăng ký. Hai nguyên nhân cần phân biệt là **số dư khả dụng không đủ** và **tài khoản bị hạn chế quyền ghi Nợ**. Thiếu tiền là tình trạng nguồn tiền không đủ cho số tiền thu theo chỉ thị; hạn chế tài khoản là trạng thái pháp lý, vận hành hoặc kiểm soát khiến ngân hàng không được phép hoặc không thể thực hiện ghi Nợ, kể cả khi tài khoản còn đủ tiền.

Việc thu thất bại không làm nghĩa vụ trả nợ biến mất. Ngân hàng phải giữ nguyên số tiền gốc, lãi, phí đã đến hạn chưa được thanh toán; cập nhật trạng thái thu; xác định ngày quá hạn theo hợp đồng; thông báo khách hàng; và thực hiện thu lại theo lịch, thẩm quyền và điều kiện đã thỏa thuận. Không được ghi nhận khoản thu thành công nếu tài khoản chưa thực sự bị ghi Nợ và tiền chưa được xác nhận theo quy tắc hạch toán.

Nội dung này tập trung vào xử lý nghiệp vụ thu nợ thất bại: kiểm tra số dư khả dụng, loại hạn chế tài khoản, thu một phần, thứ tự phân bổ, lịch thử thu lại, tác động dư nợ/lãi/phí, bút toán, tra soát và đối soát.

## 1. Phân biệt thiếu số dư và tài khoản bị hạn chế

| Tình huống | Bản chất | Điều kiện thử thu lại |
|---|---|---|
| Số dư khả dụng thấp hơn số tiền phải thu | Tài khoản có thể hoạt động bình thường nhưng không đủ tiền để thực hiện toàn bộ lệnh thu. | Có thể thử lại theo lịch và quy tắc sản phẩm; thu một phần chỉ khi được phép. |
| Tài khoản bị phong tỏa toàn bộ | Có quyết định hoặc trạng thái khiến không được ghi Nợ trong phạm vi phong tỏa. | Chỉ thử lại khi hạn chế được gỡ hoặc có căn cứ/thẩm quyền cho phép. |
| Tài khoản bị phong tỏa một phần | Một phần số dư bị giữ lại; phần còn lại có thể vẫn sử dụng được tùy phạm vi lệnh. | Kiểm tra số dư khả dụng và phạm vi phong tỏa; không sử dụng phần bị khóa. |
| Tài khoản bị chặn ghi Nợ | Khách hàng có thể xem số dư hoặc nhận tiền nhưng không được thực hiện giao dịch ghi Nợ. | Không tự động thử lại cho đến khi xác minh và gỡ chặn hợp lệ. |
| Tài khoản đóng/ngừng hoạt động | Không còn là tài khoản hợp lệ để thu theo chỉ thị hiện tại. | Yêu cầu khách hàng đăng ký nguồn thu mới và xác minh lại ủy quyền. |
| Tài khoản không hoạt động/ngủ đông | Giao dịch bị hạn chế theo quy tắc sản phẩm hoặc quy định. | Xác minh quy trình kích hoạt và điều kiện giao dịch trước khi thu. |
| Tài khoản bị hạn chế do tuân thủ/AML hoặc yêu cầu cơ quan có thẩm quyền | Giao dịch có thể bị giữ hoặc cấm theo phạm vi kiểm soát. | Không né tránh hạn chế bằng cách đổi kênh hoặc thử liên tục; chờ hướng dẫn hợp lệ. |
| Sai chỉ thị/ủy quyền thu nợ hết hiệu lực | Ngân hàng không có căn cứ hợp lệ để ghi Nợ tài khoản. | Cần có chỉ thị/ủy quyền mới hoặc xác minh lại trước khi thu. |

Một mã lỗi chung như debit not allowed hoặc insufficient funds chưa đủ để kết luận cách xử lý. Cần lấy mã phản hồi chi tiết, trạng thái tài khoản, số dư sổ cái, số dư khả dụng, số tiền bị phong tỏa và phạm vi quyền ghi Nợ.

## 2. Xác định số tiền phải thu tại ngày đến hạn

Trước khi gửi lệnh thu, ngân hàng phải xác định số tiền đến hạn theo hợp đồng và lịch trả nợ:

- Gốc đến hạn.
- Lãi đến hạn trong kỳ.
- Lãi quá hạn hoặc lãi chậm trả nếu có căn cứ.
- Phí đến hạn theo hợp đồng/biểu phí.
- Các khoản điều chỉnh đã được phê duyệt.
- Số tiền đã thu hoặc được phân bổ trước đó cho cùng kỳ.

Số tiền còn phải thu = Tổng nghĩa vụ đến hạn hợp lệ - Số tiền đã thu và phân bổ hợp lệ.

Không cộng lãi dự thu chưa đến hạn vào số tiền phải thu chỉ vì khoản lãi đã được tính trong sổ. Cũng không thu lại phần đã thanh toán thành công ở lần trước. Trước mỗi lần thử thu, phải đọc số dư nghĩa vụ hiện tại sau các khoản thu, đảo và điều chỉnh.

## 3. Số dư sổ cái và số dư khả dụng

Thiếu tiền phải được xác định theo số dư khả dụng, không chỉ theo số dư sổ cái.

Số dư khả dụng thường được xác định từ số dư ghi sổ cộng/trừ các khoản đang chờ xử lý, giữ chỗ, phong tỏa và hạn mức thấu chi được phép sử dụng theo sản phẩm. Cách tính cụ thể phụ thuộc ngân hàng và loại tài khoản.

Ví dụ:

- Số dư sổ cái: 20.000.000 đồng.
- Khoản phong tỏa: 8.000.000 đồng.
- Giao dịch ghi Nợ đang chờ: 5.000.000 đồng.
- Không có hạn mức thấu chi.
- Số dư khả dụng: 7.000.000 đồng.

Nếu số tiền phải thu là 10.000.000 đồng, tài khoản thiếu 3.000.000 đồng cho lệnh thu toàn phần. Không được lấy số dư sổ cái 20 triệu để kết luận đủ tiền. Nếu sản phẩm cho phép thu một phần, số tối đa có thể xem xét là 7 triệu đồng, sau khi kiểm tra các quy tắc ưu tiên và khoản giữ chỗ khác.

Nếu tài khoản có hạn mức thấu chi, chỉ được sử dụng phần thấu chi còn khả dụng khi hợp đồng tài khoản và chỉ thị thu nợ cho phép. Không mặc nhiên làm phát sinh thấu chi để thu nợ.

## 4. Kiểm tra loại hạn chế tài khoản

Khi ngân hàng nhận phản hồi tài khoản bị hạn chế, phải xác định loại hạn chế trước khi xử lý:

| Loại hạn chế | Phạm vi cần xác minh | Hướng xử lý nghiệp vụ |
|---|---|---|
| Phong tỏa toàn bộ | Toàn bộ số dư hay toàn bộ giao dịch ghi Nợ bị chặn; căn cứ, thời hạn, chủ thể ra quyết định. | Không ghi Nợ; theo dõi nghĩa vụ đến hạn và chờ hướng dẫn/gỡ phong tỏa. |
| Phong tỏa một phần | Số tiền bị giữ, tài khoản vẫn được phép sử dụng phần nào. | Chỉ xem xét phần khả dụng ngoài phạm vi phong tỏa nếu chính sách và căn cứ cho phép. |
| Chặn ghi Nợ theo yêu cầu khách hàng | Yêu cầu có áp dụng với lệnh thu nợ đã ủy quyền trước đó không. | Kiểm tra hiệu lực ủy quyền và điều kiện thu; không tự vượt yêu cầu chặn. |
| Chặn theo tuân thủ/phòng chống rửa tiền | Mã vụ việc, phạm vi và chỉ thị của bộ phận có thẩm quyền. | Chuyển xử lý theo quy trình tuân thủ; không cung cấp cách né tránh kiểm soát. |
| Hạn chế do tranh chấp/thi hành án | Văn bản, số tiền và phạm vi tài khoản bị hạn chế. | Tuân thủ phạm vi quyết định; xác minh khoản nào được phép ghi Nợ. |
| Tài khoản đóng hoặc bị khóa do xác thực | Trạng thái tài khoản, người sở hữu và điều kiện mở lại. | Không thử thu trên tài khoản không còn hợp lệ; hướng dẫn đăng ký nguồn thu mới. |
| Tài khoản không hoạt động | Quy tắc kích hoạt, xác minh khách hàng và giới hạn giao dịch. | Chỉ thu sau khi tài khoản được phép giao dịch trở lại. |

Không suy diễn rằng mọi phong tỏa đều cấm mọi khoản ghi Nợ hoặc rằng thu nợ ngân hàng luôn được ưu tiên. Thứ tự ưu tiên và ngoại lệ phải theo văn bản, hợp đồng và quy định áp dụng. Nếu không rõ phạm vi, giữ trạng thái chờ xác minh và chuyển cấp có thẩm quyền.

## 5. Trạng thái nghiệp vụ của một lần thu nợ

Nên phân biệt trạng thái nghĩa vụ phải trả với trạng thái từng lần thử thu:

| Trạng thái lần thu | Ý nghĩa | Tác động |
|---|---|---|
| Scheduled | Đã đến lịch thu nhưng chưa gửi lệnh. | Nghĩa vụ vẫn đến hạn; chưa có biến động tiền. |
| Submitted | Lệnh thu đã gửi đi, đang chờ phản hồi. | Không tạo lần thu mới khi chưa xác định kết quả. |
| Rejected - insufficient funds | Bị từ chối do số dư khả dụng không đủ. | Không ghi nhận đã thu; nghĩa vụ còn nguyên hoặc giảm theo phần thu thành công nếu có. |
| Rejected - account restricted | Bị từ chối do hạn chế quyền ghi Nợ. | Không ghi nhận đã thu; xử lý theo loại hạn chế. |
| Rejected - invalid mandate/account | Chỉ thị hoặc tài khoản không hợp lệ. | Dừng tự động thu theo chỉ thị đó; yêu cầu xác minh/cập nhật. |
| Partial success | Một phần số tiền đã thu theo quy tắc cho phép. | Chỉ phân bổ số tiền thực thu; phần còn lại vẫn phải thu. |
| Pending/unknown | Đã gửi nhưng chưa biết kết quả cuối. | Tra cứu giao dịch gốc; không gửi lệnh mới bằng mã khác. |
| Settled/collected | Tiền đã được ghi Nợ và xác nhận thu thành công. | Phân bổ vào gốc/lãi/phí theo thứ tự hợp lệ. |
| Reversed/returned | Giao dịch đã thu bị đảo hoặc tiền bị trả lại. | Khôi phục nghĩa vụ tương ứng theo số tiền đảo; tính lại phí/lãi nếu cần. |

Một lần thử thu bị từ chối không phải là một khoản thanh toán. Chỉ khi có xác nhận ghi Nợ/thu tiền theo quy tắc ngân hàng mới được cập nhật số đã thu.

## 6. Quy tắc thu toàn phần và thu một phần

Ngân hàng cần xác định rõ sản phẩm có cho phép thu một phần hay không:

- **Chỉ thu toàn phần:** nếu số dư khả dụng thấp hơn tổng số phải thu, từ chối toàn bộ lệnh; không ghi Nợ một phần.
- **Cho phép thu một phần:** thu số tiền được phép theo chính sách, sau đó phân bổ và giữ lại phần nghĩa vụ còn thiếu.
- **Thu một phần theo cấu phần:** có thể chỉ thu phí/lãi hoặc chỉ thu gốc theo điều khoản; không tự chọn cấu phần.
- **Thu theo thứ tự ưu tiên:** nếu tiền không đủ cho toàn bộ nghĩa vụ, phân bổ theo thứ tự đã được quy định trong hợp đồng/chính sách.

Ví dụ khách hàng phải trả 12.000.000 đồng gồm 8.000.000 đồng gốc, 3.500.000 đồng lãi và 500.000 đồng phí. Số dư khả dụng chỉ có 7.000.000 đồng.

Nếu chính sách chỉ thu toàn phần, ngân hàng không ghi Nợ 7 triệu; toàn bộ nghĩa vụ vẫn chưa được thu và xử lý quá hạn theo ngày đến hạn. Nếu chính sách cho phép thu một phần và thứ tự là phí, lãi, gốc, số 7 triệu được phân bổ 500.000 đồng phí, 3.500.000 đồng lãi và 3.000.000 đồng gốc. Phần còn lại là 5.000.000 đồng gốc chưa trả.

Không dùng ví dụ thu một phần để suy ra sản phẩm nào cũng được phép thu một phần. Cần căn cứ điều khoản thu nợ tự động và quy tắc sản phẩm.

## 7. Thứ tự phân bổ khoản tiền thu được

Khi tiền thu được thấp hơn tổng nghĩa vụ, thứ tự phân bổ có thể quyết định khách hàng còn thiếu khoản nào và khoản nào tiếp tục phát sinh lãi/phí. Thứ tự phải theo hợp đồng, quy định và chính sách sản phẩm.

Các cấu phần có thể gồm:

- Phí hợp lệ đã đến hạn.
- Lãi chậm trả hoặc lãi quá hạn theo căn cứ.
- Lãi đến hạn trong kỳ.
- Gốc quá hạn.
- Gốc đến hạn trong kỳ.
- Gốc trả trước hạn.

Không mặc định một thứ tự chung cho mọi khoản vay. Một số sản phẩm ưu tiên lãi trước gốc; một số có thứ tự riêng cho khoản vay có bảo đảm, khoản vay thẻ hoặc khoản vay thu tự động. Hệ thống phải lưu được quy tắc áp dụng tại thời điểm thu.

Nếu khoản tiền được phân bổ cho lãi, dư nợ gốc không giảm. Nếu được phân bổ cho gốc, dư nợ gốc giảm theo số tiền gốc thực thu và ngày giá trị. Phí được thu phải làm giảm khoản phí phải thu tương ứng, không làm giảm gốc.

## 8. Lịch thử thu lại sau khi thiếu tiền

Thử thu lại là việc gửi lại yêu cầu thu theo lịch đã công bố và được phép, sau khi lần trước bị từ chối do thiếu tiền. Cần quy định:

- Có thử lại hay không.
- Số lần tối đa trong một kỳ.
- Khoảng cách giữa các lần thử.
- Khung giờ gửi lệnh.
- Ngày cuối cùng được thử trước khi chuyển xử lý quá hạn.
- Có thu một phần ở lần sau không.
- Phí phát sinh cho mỗi lần thử có được phép thu không.
- Cách thông báo trước/sau mỗi lần thử.

Không thử liên tục trong thời gian ngắn hoặc gửi lệnh lặp vô hạn. Lịch thử lại phải tránh tạo áp lực phí không hợp lý và phải phù hợp điều khoản khách hàng đã chấp nhận.

Ví dụ nghĩa vụ đến hạn ngày 25, lần thu đầu lúc 08:00 bị từ chối do thiếu tiền. Sản phẩm cho phép tối đa hai lần thử lại trong kỳ: ngày 27 và ngày 29. Mỗi lần thử dùng mã lần thu riêng nhưng liên kết cùng nghĩa vụ đến hạn; trước khi gửi phải tính lại số còn phải thu sau các khoản khách hàng đã tự thanh toán.

Nếu khách hàng tự thanh toán đủ vào ngày 26, lịch thử ngày 27 và 29 phải được hủy hoặc bỏ qua. Không tiếp tục ghi Nợ tự động cho nghĩa vụ đã được tất toán.

## 9. Khi nào không được tự động thử lại

Không tự động thử lại khi:

- Tài khoản bị phong tỏa hoặc chặn ghi Nợ và chưa có xác nhận được phép thu.
- Tài khoản đóng, không hợp lệ hoặc ủy quyền thu nợ đã hết hiệu lực.
- Khách hàng đã thanh toán bằng kênh khác và khoản thu đang chờ đối soát.
- Lần thu trước có trạng thái chưa rõ kết quả.
- Có tranh chấp về khoản phải thu hoặc yêu cầu tạm dừng đã được chấp nhận.
- Hệ thống nhận mã lỗi yêu cầu xác minh thủ công.
- Đã vượt số lần thử tối đa hoặc thời hạn thử theo sản phẩm.
- Có chỉ thị của cơ quan có thẩm quyền hoặc bộ phận kiểm soát yêu cầu dừng.

Nếu lệnh trước đang pending/unknown, phải tra cứu mã gốc, sổ phụ và sổ cái trước khi thử lại. Không coi timeout là thất bại và tạo thêm một lệnh thu mới.

## 10. Khách hàng thanh toán bằng kênh khác trong lúc thu tự động

Khách hàng có thể nộp tiền mặt, chuyển khoản, thanh toán tại quầy hoặc dùng một tài khoản khác trong khi lịch thu tự động vẫn đang hoạt động. Trước khi gửi lệnh tự động, ngân hàng phải tính lại số còn phải thu và loại trừ các khoản đã được ghi nhận thành công.

Ví dụ nghĩa vụ kỳ này là 12 triệu đồng. Khách hàng chuyển khoản 5 triệu đồng ngày 26, giao dịch đã được xác nhận và phân bổ 3 triệu gốc, 2 triệu lãi theo thứ tự hợp đồng. Số còn phải thu là 7 triệu đồng. Lần thử tự động tiếp theo chỉ được thu tối đa 7 triệu đồng nếu chính sách cho phép; không được tiếp tục thu 12 triệu đồng.

Nếu khoản chuyển khoản của khách hàng đang chưa rõ kết quả, không tự giảm nghĩa vụ và cũng không gửi lệnh thu đủ lần nữa. Tra cứu giao dịch chuyển tiền gốc để xác định tiền đã vào tài khoản thu hay chưa.

## 11. Tài khoản bị hạn chế nhưng vẫn có số dư

Một tài khoản có thể có số dư sổ cái lớn nhưng số dư khả dụng bằng 0 hoặc quyền ghi Nợ bị khóa. Ví dụ tài khoản có 50 triệu đồng, toàn bộ 50 triệu bị phong tỏa theo quyết định có hiệu lực. Lệnh thu nợ 10 triệu đồng không được thực hiện chỉ vì số dư sổ cái đủ.

Nếu chỉ 20 triệu đồng bị phong tỏa và phần còn lại 30 triệu được phép sử dụng, ngân hàng vẫn phải kiểm tra phạm vi hạn chế, thứ tự ưu tiên và quy tắc thu nợ. Không tự ý dùng phần không bị phong tỏa nếu quyết định hoặc quy định khác cấm ghi Nợ.

Trạng thái hạn chế cần được lưu theo:

- Loại hạn chế và mã căn cứ.
- Chủ thể/yêu cầu ban hành.
- Ngày giờ bắt đầu và thời điểm hết hiệu lực nếu có.
- Số tiền hoặc phạm vi bị hạn chế.
- Giao dịch được phép/không được phép.
- Người/bộ phận có quyền gỡ hoặc thay đổi.
- Chứng từ xác nhận gỡ hạn chế.

Không gỡ hạn chế chỉ để thu nợ nếu không có căn cứ. Nếu khoản vay đến hạn trong thời gian tài khoản bị hạn chế, nghĩa vụ vẫn được theo dõi theo hợp đồng; ngân hàng thực hiện thông báo và xử lý theo quy định.

## 12. Thay đổi tài khoản nguồn thu nợ

Nếu tài khoản cũ thiếu tiền kéo dài, bị đóng hoặc bị hạn chế, khách hàng có thể đề nghị đổi tài khoản thu nợ. Việc thay đổi cần:

- Xác minh chủ tài khoản mới và quyền sử dụng.
- Nhận chỉ thị/ủy quyền ghi Nợ mới.
- Xác định ngày bắt đầu áp dụng.
- Kiểm tra khoản đến hạn và số tiền còn thiếu.
- Kiểm tra tài khoản cũ có lệnh thu đang pending/unknown không.
- Hủy lịch thu cũ theo quy trình sau khi thay đổi có hiệu lực.
- Ghi lịch sử nguồn thu cũ/mới và người phê duyệt.

Không tự động chuyển quyền thu nợ từ tài khoản bị hạn chế sang tài khoản khác của khách hàng nếu chưa có ủy quyền hợp lệ. Nếu tài khoản mới thuộc người khác, cần xác định căn cứ đồng ý và thẩm quyền theo quy định.

## 13. Tác động đến dư nợ, lãi, phí và số dư tài khoản

Thu nợ thất bại do thiếu tiền hoặc bị hạn chế không tự làm giảm dư nợ hay khoản phải thu:

| Sự kiện | Tài khoản nguồn | Dư nợ gốc | Lãi/phí phải thu | Trạng thái nghĩa vụ |
|---|---|---|---|---|
| Lệnh bị từ chối do thiếu tiền | Không ghi Nợ. | Không đổi. | Không đổi; phần đến hạn vẫn còn. | Thu thất bại/đang chờ thử lại hoặc quá hạn theo hợp đồng. |
| Lệnh bị từ chối do hạn chế | Không ghi Nợ. | Không đổi. | Không đổi; phần đến hạn vẫn còn. | Chờ xử lý hạn chế hoặc chuyển xử lý thủ công. |
| Thu một phần được phép | Giảm theo số tiền thực ghi Nợ. | Giảm nếu phần thu được phân bổ vào gốc. | Giảm nếu phần thu được phân bổ vào lãi/phí. | Còn nghĩa vụ chưa thanh toán. |
| Thu đủ thành công | Giảm theo số tiền thu. | Giảm theo phần gốc. | Giảm theo phần lãi/phí. | Kỳ được tất toán nếu không còn khoản phải thu. |
| Khách hàng tự trả qua kênh khác | Giảm theo số tiền thực nhận. | Giảm theo phân bổ gốc. | Giảm theo phân bổ lãi/phí. | Cập nhật số còn phải thu; hủy lần thu tự động không còn cần thiết. |
| Giao dịch thu bị đảo/trả lại | Hoàn lại số tiền đã ghi Nợ nếu có. | Khôi phục phần gốc đã giảm tương ứng. | Khôi phục khoản phải thu tương ứng và tính lại theo chính sách. | Nghĩa vụ trở lại trạng thái chưa thu đối với phần bị đảo. |

Nếu chỉ thu lãi, dư nợ gốc không đổi. Nếu thu gốc, lãi tương lai giảm từ ngày giá trị thu gốc theo hợp đồng. Nếu không thu được tiền, không được ghi nhận thu nhập hoặc thu nợ chỉ dựa trên việc đã gửi lệnh.

## 14. Bút toán minh họa khi thu nợ thành công

Giả sử khách hàng có nghĩa vụ 12.000.000 đồng, được phân bổ gồm 8.000.000 đồng gốc, 3.500.000 đồng lãi và 500.000 đồng phí. Số tiền được ghi Nợ tài khoản thanh toán và thu đủ.

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 12.000.000 |  |
| Cho vay khách hàng/dư nợ gốc |  | 8.000.000 |
| Lãi phải thu đến hạn |  | 3.500.000 |
| Phí phải thu |  | 500.000 |

Tên tài khoản, cách ghi nhận thu nhập lãi/phí và cấu trúc bút toán phải theo chế độ kế toán ngân hàng. Ví dụ chỉ minh họa nguyên tắc giảm tiền gửi nguồn và tất toán đúng các cấu phần phải thu.

## 15. Bút toán khi thu thất bại

Nếu lệnh thu bị từ chối trước khi ghi Nợ tài khoản nguồn, thông thường không có bút toán tiền. Ngân hàng cập nhật trạng thái lần thu và giữ nguyên số dư các khoản phải thu.

Ví dụ nghĩa vụ 12 triệu đồng bị từ chối do số dư khả dụng chỉ có 7 triệu:

- Không ghi Nợ tiền gửi khách hàng.
- Không ghi Có dư nợ gốc.
- Không ghi Có lãi phải thu.
- Không ghi Có phí phải thu.
- Nghĩa vụ đến hạn vẫn là 12 triệu đồng, trừ khi có khoản thu khác được xác nhận.

Nếu ngân hàng tạo reservation/hold cho lệnh thu nhưng lệnh thất bại, phải giải phóng reservation theo trạng thái thực tế. Không ghi nhận reservation như tiền đã thu hoặc như khoản trả nợ.

## 16. Bút toán khi thu một phần

Giả sử chính sách cho phép thu một phần 7.000.000 đồng theo thứ tự phí, lãi, gốc. Nghĩa vụ gồm 500.000 đồng phí, 3.500.000 đồng lãi và 8.000.000 đồng gốc.

Phân bổ:

- Phí: 500.000 đồng.
- Lãi: 3.500.000 đồng.
- Gốc: 3.000.000 đồng.
- Gốc còn phải trả: 5.000.000 đồng.

Bút toán minh họa:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán của khách hàng | 7.000.000 |  |
| Phí phải thu |  | 500.000 |
| Lãi phải thu đến hạn |  | 3.500.000 |
| Cho vay khách hàng/dư nợ gốc |  | 3.000.000 |

Dư nợ gốc giảm 3 triệu đồng; lãi và phí phải thu được tất toán theo số đã phân bổ. Không đánh dấu toàn bộ kỳ trả nợ đã hoàn thành; 5 triệu đồng gốc còn thiếu tiếp tục được theo dõi.

## 17. Bút toán khi giao dịch thu bị đảo

Nếu khoản thu 7 triệu đồng đã được ghi nhận nhưng sau đó bị ngân hàng thanh toán trả lại hoặc bị đảo hợp lệ, phải khôi phục đúng các cấu phần đã phân bổ.

Ví dụ khoản thu 7 triệu đã phân bổ 500.000 đồng phí, 3.500.000 đồng lãi và 3.000.000 đồng gốc. Khi đảo toàn bộ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Phí phải thu | 500.000 |  |
| Lãi phải thu đến hạn | 3.500.000 |  |
| Cho vay khách hàng/dư nợ gốc | 3.000.000 |  |
| Tiền gửi thanh toán của khách hàng/khoản phải trả hoàn tiền |  | 7.000.000 |

Bút toán thực tế tùy cách tiền được hoàn và thời điểm ghi nhận. Phải tham chiếu bút toán thu gốc, khôi phục nghĩa vụ đúng số tiền và tính lại lãi từ ngày giá trị được quy định. Không đảo các khoản thu khác không liên quan.

## 18. Retry cùng lệnh thu và hai lệnh thanh toán hợp lệ

Phải phân biệt retry của cùng một chỉ thị thu nợ với hai chỉ thị thanh toán độc lập cùng trích từ một tài khoản.

### 18.1. Retry cùng một lệnh

Khách hàng có nghĩa vụ trả 12.000.000 đồng. Ngân hàng gửi lệnh thu C-001, nhưng kênh phản hồi timeout. Trước khi gửi lại, phải tra cứu C-001 trong hệ thống thu, sổ phụ và sổ cái.

- Nếu C-001 đã thành công, trả lại trạng thái thành công; không ghi Nợ lần hai.
- Nếu C-001 bị từ chối do thiếu tiền, cập nhật lần thu thất bại; chỉ thử lại theo lịch và quy tắc cho phép.
- Nếu C-001 vẫn chưa rõ kết quả, giữ trạng thái pending/unknown; không tạo lệnh thu mới bằng mã khác.
- Nếu C-001 đã bị đảo/trả lại, khôi phục nghĩa vụ tương ứng trước khi quyết định lần thu tiếp theo.

Retry không phải một lần thu nợ mới và không tạo thêm khoản phải thu, phí hoặc lần giảm dư nợ.

### 18.2. Hai lệnh thanh toán hợp lệ cùng ghi Nợ một tài khoản

Khách hàng có số dư khả dụng 20.000.000 đồng và chủ động xác nhận hai lệnh riêng:

- C-101: trả 7.000.000 đồng cho khoản vay LN-01.
- C-102: trả 8.000.000 đồng cho khoản vay LN-02.

Hai lệnh có mã riêng, chỉ thị riêng và đều hợp lệ. Nếu cả hai thành công, tài khoản bị ghi Nợ tổng 15.000.000 đồng, số dư khả dụng còn 5.000.000 đồng. Đây là hai giao dịch độc lập, không phải retry chỉ vì cùng tài khoản nguồn.

Nếu C-101 bị gửi lại do timeout, ngân hàng chỉ xử lý C-101 một lần; C-102 vẫn được xử lý riêng. Không gộp C-101 và C-102 thành một lệnh, cũng không coi retry C-101 là lệnh thứ ba.

| Tiêu chí | Retry C-101 | Hai lệnh C-101 và C-102 |
|---|---|---|
| Mã lệnh | Cùng mã/khóa nhận diện. | Hai mã khác nhau. |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại. | Hai chỉ thị xác nhận riêng. |
| Ghi Nợ tài khoản | Một lần. | Hai lần theo số tiền riêng. |
| Nghĩa vụ được giảm | Một lần cho khoản vay gắn với C-101. | Giảm từng khoản vay theo từng lệnh. |
| Phí giao dịch | Không thu lặp do retry. | Tính riêng nếu biểu phí và chỉ thị cho phép. |

## 19. Lệnh thu đang chờ hoặc chưa rõ kết quả

Nếu ngân hàng đã gửi lệnh thu nhưng không nhận được phản hồi, không thể kết luận tài khoản chưa bị ghi Nợ. Có thể lệnh đã được thực hiện nhưng phản hồi bị mất hoặc chậm.

Quy trình xử lý:

1. Giữ mã lệnh gốc, số tiền, tài khoản nguồn và nghĩa vụ cần thu.
2. Tra cứu trạng thái trong hệ thống thu nợ và hệ thống tài khoản.
3. Đối chiếu sổ phụ tài khoản nguồn, sổ cái và tài khoản trung gian.
4. Tra cứu ngân hàng/đối tác nếu lệnh qua tuyến ngoài.
5. Xác định đã ghi Nợ, bị từ chối, đang chờ hay đã đảo.
6. Chỉ tạo lần thu tiếp theo khi có kết quả cuối và số còn phải thu được tính lại.

Trong thời gian chưa rõ kết quả, không được ghi nhận khoản thu thành công chỉ từ phản hồi gửi lệnh; cũng không được tạo lệnh mới để thu lại toàn bộ số tiền. Nếu số dư khả dụng bị giữ chỗ, cần theo dõi khoản giữ riêng cho đến khi có kết quả.

## 20. Phí, lãi quá hạn và thông báo khi thu thất bại

Việc thu nợ thất bại có thể làm phát sinh trạng thái quá hạn hoặc phí theo hợp đồng, nhưng không tự động được phép thu phí cho mỗi lần thử thất bại.

Ngân hàng cần xác định:

- Ngày đến hạn gốc/lãi/phí.
- Ngày bắt đầu quá hạn theo hợp đồng và quy định.
- Phần nghĩa vụ nào chưa được thanh toán.
- Lãi quá hạn trên gốc và lãi chậm trả trên lãi có được áp dụng không.
- Phí thu nợ thất bại hoặc phí thông báo có được quy định trong biểu phí/hợp đồng không.
- Có giới hạn số lần thu phí hay miễn phí cho lần thử tự động không.

Thông báo khách hàng nên nêu số tiền đến hạn, số đã thu, số còn thiếu, nguyên nhân thu thất bại nếu được phép thông báo, thời điểm thử lại và cách khách hàng có thể thanh toán qua kênh khác. Không thông báo một khoản đã thu khi giao dịch chưa được xác nhận.

Nếu tài khoản bị hạn chế theo yêu cầu cơ quan có thẩm quyền hoặc kiểm soát tuân thủ, nội dung thông báo phải tuân theo yêu cầu bảo mật và quy trình liên quan. Không tiết lộ thông tin nhạy cảm hoặc hướng dẫn khách hàng né tránh hạn chế.

## 21. Đối soát và quản lý ngoại lệ cuối ngày

Đối soát cần nối lịch trả nợ, từng lần thử thu, số dư tài khoản, sổ cái, khoản phải thu và các khoản thanh toán từ kênh khác.

| Nhóm dữ liệu | Nội dung cần đối chiếu |
|---|---|
| Khoản vay | Mã hợp đồng, facility, dư nợ, lịch gốc/lãi và ngày đến hạn. |
| Nghĩa vụ đến hạn | Gốc, lãi, phí, lãi quá hạn, số đã thu và số còn phải thu. |
| Tài khoản nguồn | Số dư sổ cái, số dư khả dụng, khoản phong tỏa, giao dịch chờ và hạn mức thấu chi. |
| Chỉ thị thu nợ | Mã ủy quyền, tài khoản, phạm vi, ngày hiệu lực và trạng thái. |
| Lần thử thu | Mã lệnh, số tiền, thời điểm, mã phản hồi và kết quả. |
| Sổ cái/sổ phụ | Ghi Nợ tài khoản nguồn, ghi giảm dư nợ, lãi/phí phải thu và bút toán đảo. |
| Kênh khác | Tiền mặt, chuyển khoản, quầy, ví hoặc tài khoản khác đã thanh toán. |
| Hạn chế tài khoản | Loại, phạm vi, số tiền, căn cứ, thời hạn và trạng thái gỡ. |
| Thông báo | Thời điểm gửi, nội dung, kênh và kết quả giao nhận. |

Các sai lệch cần phát hiện:

- Lệnh bị từ chối nhưng hệ thống vẫn ghi nhận đã thu.
- Tài khoản đã ghi Nợ nhưng khoản vay chưa giảm theo phân bổ.
- Khoản vay đã được khách hàng trả qua kênh khác nhưng lịch thu tự động vẫn tiếp tục thu toàn bộ.
- Số dư sổ cái được dùng thay cho số dư khả dụng.
- Tài khoản bị chặn ghi Nợ nhưng hệ thống vẫn gửi lệnh.
- Thu một phần nhưng đánh dấu tất toán toàn kỳ.
- Retry cùng mã tạo hai lần ghi Nợ.
- Hai lệnh độc lập bị gộp thành một.
- Lệnh pending/unknown bị gửi lại bằng mã mới.
- Giao dịch thu bị đảo nhưng dư nợ/lãi/phí không được khôi phục.
- Phí thử thu bị thu nhiều lần không đúng biểu phí.
- Lịch thử lại không bị hủy sau khi nghĩa vụ đã tất toán.

Mỗi ngoại lệ phải có mã khoản vay, mã lệnh, số tiền, tài khoản nguồn, mã lỗi, trạng thái, tuổi tồn, người phụ trách và thời hạn xử lý. Không đóng đối soát chỉ vì tổng tiền thu trong ngày khớp; cần đối chiếu từng nghĩa vụ và từng lần thử.

## 22. Yêu cầu khi tải giao dịch cao

Trong ngày thu nợ hàng loạt, số lượng lệnh lớn có thể cùng trích từ một tài khoản hoặc nhiều khoản vay có lịch thu trùng ngày. Ngân hàng cần bảo đảm tính đúng số dư, không thu trùng và xử lý rõ các trường hợp thiếu tiền/hạn chế.

**Độ trễ:** đo riêng thời gian xác định nghĩa vụ, kiểm tra số dư khả dụng, kiểm tra trạng thái hạn chế, gửi lệnh thu, nhận phản hồi và cập nhật phân bổ. Có thể đặt mục tiêu tham khảo p95 trong 2 giây và p99 trong 5 giây cho xử lý nội bộ ở tải thiết kế; phản hồi từ ngân hàng/đối tác bên ngoài theo SLA riêng. Mục tiêu chính thức cần được ngân hàng thống nhất theo sản phẩm và kênh.

**Tính đúng số dư:** các lệnh độc lập cùng tài khoản nguồn phải được kiểm tra trên số dư khả dụng đã cập nhật sau giao dịch trước đó. Không để hai lệnh cùng đọc một số dư ban đầu rồi cùng ghi Nợ vượt số tiền được phép. Nếu không đủ tiền, áp dụng quy tắc thu toàn phần/thu một phần đã công bố.

**Tính đúng nghĩa vụ:** chỉ phân bổ số tiền thực thu. Một lần thu thất bại không làm giảm gốc/lãi/phí phải thu. Một khoản thanh toán qua kênh khác phải được tính vào số còn phải thu trước lần thử tự động tiếp theo.

**Tính đúng trạng thái hạn chế:** cập nhật phong tỏa/chặn ghi Nợ theo thời điểm hiệu lực; không gửi lệnh khi đã có trạng thái cấm. Nếu hạn chế phát sinh đồng thời với lệnh đang xử lý, tra cứu kết quả và phạm vi áp dụng, không tự suy đoán lệnh đã bị hủy.

**Retry:** cùng mã lệnh và cùng nội dung phải trả kết quả gốc, không tạo lần ghi Nợ hoặc thu phí thứ hai. Hai lệnh riêng có mã và chỉ thị riêng được xử lý độc lập nếu hợp lệ.

**Đối soát sau cao điểm:** tổng hợp lệnh thiếu tiền, lệnh bị hạn chế, lệnh pending/unknown, thu một phần, khoản thu từ kênh khác, retry và lệnh đảo. Theo dõi tuổi tồn, số tiền còn phải thu, số lần thử còn lại và người phụ trách.

## 23. Ví dụ tổng hợp: thiếu tiền và tài khoản bị hạn chế

Khách hàng A có khoản vay LN-01 đến hạn ngày 25, tổng nghĩa vụ 12.000.000 đồng gồm 8.000.000 đồng gốc, 3.500.000 đồng lãi và 500.000 đồng phí. Tài khoản thu nợ có số dư sổ cái 20.000.000 đồng, nhưng 8.000.000 đồng bị phong tỏa và 5.000.000 đồng đang chờ ghi Nợ. Số dư khả dụng là 7.000.000 đồng.

### 23.1. Lần thu đầu bị từ chối do thiếu tiền

Nếu sản phẩm chỉ cho phép thu toàn phần, lệnh 12 triệu bị từ chối. Không ghi Nợ 7 triệu; nghĩa vụ 12 triệu vẫn chưa được thanh toán.

Nếu sản phẩm cho phép thu một phần và thứ tự phân bổ là phí, lãi, gốc, ngân hàng có thể thu 7 triệu: 500.000 đồng phí, 3.500.000 đồng lãi và 3.000.000 đồng gốc. Phần còn lại là 5.000.000 đồng gốc. Dư nợ gốc giảm 3 triệu đồng; lãi và phí phải thu giảm theo số thực thu.

### 23.2. Khách hàng tự nộp tiền

Ngày 26, khách hàng chuyển thêm 5.000.000 đồng vào tài khoản. Khi tiền được xác nhận và số dư khả dụng cập nhật, ngân hàng tính lại số còn phải thu là 5 triệu đồng nếu trước đó đã thu một phần 7 triệu. Lần thử tiếp theo chỉ được thu tối đa số còn thiếu và theo lịch cho phép.

### 23.3. Tài khoản chuyển sang trạng thái chặn ghi Nợ

Nếu trước lần thử tiếp theo tài khoản bị chặn ghi Nợ theo căn cứ hợp lệ, ngân hàng không gửi lệnh thu dù số dư khả dụng đã đủ. Nghĩa vụ khoản vay tiếp tục được theo dõi; ngân hàng xử lý thông báo, nguồn thu thay thế hoặc hướng dẫn khách hàng theo hợp đồng và quy định. Không gỡ chặn chỉ để thu nợ.

### 23.4. Retry và lệnh thanh toán riêng

Nếu lệnh C-001 thu 5 triệu bị timeout, gửi lại C-001 cùng mã không được tạo lần ghi Nợ thứ hai. Nếu khách hàng chủ động lập C-101 trả LN-01 và C-102 trả LN-02 từ cùng tài khoản, hai lệnh được kiểm tra riêng; nếu đều hợp lệ và đủ số dư, cả hai có thể cùng ghi Nợ theo số tiền riêng.

## 24. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| RA-008-01 | Nghĩa vụ đến hạn 12 triệu, số dư khả dụng 7 triệu, chính sách chỉ thu toàn phần. | Lệnh bị từ chối; không ghi Nợ 7 triệu; nghĩa vụ vẫn còn 12 triệu. |
| RA-008-02 | Cùng dữ liệu nhưng chính sách cho phép thu một phần theo thứ tự phí, lãi, gốc. | Thu 7 triệu và phân bổ 500 nghìn phí, 3,5 triệu lãi, 3 triệu gốc; còn 5 triệu gốc. |
| RA-008-03 | Số dư sổ cái đủ nhưng phần lớn bị phong tỏa/giao dịch chờ. | Dùng số dư khả dụng và phạm vi hạn chế; không kết luận đủ tiền theo số dư sổ cái. |
| RA-008-04 | Tài khoản bị phong tỏa toàn bộ. | Không ghi Nợ dù số dư sổ cái đủ; chuyển xử lý theo căn cứ và thẩm quyền. |
| RA-008-05 | Tài khoản bị phong tỏa một phần. | Chỉ xem xét phần được phép sử dụng; tuân thủ phạm vi và thứ tự ưu tiên. |
| RA-008-06 | Tài khoản bị chặn ghi Nợ. | Không gửi lệnh thu tự động cho đến khi có căn cứ gỡ/chấp thuận hợp lệ. |
| RA-008-07 | Tài khoản đóng hoặc ủy quyền thu nợ hết hiệu lực. | Dừng thu theo nguồn cũ; yêu cầu xác minh/cập nhật chỉ thị mới. |
| RA-008-08 | Mã lỗi thu nợ chỉ báo debit not allowed. | Tra cứu chi tiết loại hạn chế và phạm vi; không tự suy đoán hoặc thử lặp liên tục. |
| RA-008-09 | Lệnh thu bị từ chối do thiếu tiền trước khi ghi Nợ. | Không phát sinh bút toán tiền; giữ nguyên nghĩa vụ phải thu. |
| RA-008-10 | Lệnh thu bị từ chối do tài khoản hạn chế. | Không ghi nhận đã thu; giữ nguyên nghĩa vụ và xử lý theo trạng thái hạn chế. |
| RA-008-11 | Lịch thử lại có tối đa hai lần trong kỳ. | Chỉ gửi theo lịch và giới hạn; hủy lần thử còn lại khi nghĩa vụ đã tất toán. |
| RA-008-12 | Khách hàng tự thanh toán qua kênh khác trước lần thử tự động. | Tính lại số còn phải thu; không thu lại số tiền đã thanh toán. |
| RA-008-13 | Một lệnh thu đang pending/unknown. | Tra cứu mã gốc, sổ phụ và sổ cái; không tạo lệnh mới bằng mã khác. |
| RA-008-14 | Khách hàng thay đổi tài khoản nguồn thu nợ. | Xác minh chủ tài khoản, ủy quyền, ngày hiệu lực; hủy lịch nguồn cũ đúng thời điểm. |
| RA-008-15 | Thu một phần theo thứ tự phí, lãi, gốc. | Giảm từng khoản phải thu theo số đã phân bổ; dư nợ gốc chỉ giảm phần phân bổ vào gốc. |
| RA-008-16 | Chỉ thu lãi, không thu gốc. | Lãi phải thu giảm; dư nợ gốc không đổi. |
| RA-008-17 | Giao dịch thu thành công sau đó bị đảo. | Khôi phục đúng các cấu phần đã phân bổ và dư nợ; có tham chiếu bút toán gốc. |
| RA-008-18 | Tài khoản có số dư nhưng bị hạn chế theo yêu cầu có thẩm quyền. | Không vượt hạn chế để thu nợ; xử lý theo chỉ thị hợp lệ. |
| RA-008-19 | Cùng mã lệnh C-001 được gửi lại sau timeout. | Trả trạng thái gốc; chỉ ghi Nợ và phân bổ một lần. |
| RA-008-20 | Hai lệnh C-101 và C-102 có chỉ thị riêng cùng ghi Nợ một tài khoản. | Xử lý độc lập; nếu hợp lệ thì ghi Nợ từng lệnh, tổng số tiền không vượt số dư khả dụng. |
| RA-008-21 | Có hai khoản vay cùng đến hạn và cùng dùng một tài khoản nguồn. | Xác định thứ tự thu theo ủy quyền/hợp đồng; cộng dồn số tiền cần thu và không vượt số dư khả dụng. |
| RA-008-22 | Phí thu nợ thất bại được đề xuất cho mỗi lần retry. | Chỉ thu nếu có căn cứ hợp đồng/biểu phí; không thu lặp không đúng quy định. |
| RA-008-23 | Khoản vay quá hạn sau khi thu thất bại. | Xác định đúng ngày và cấu phần quá hạn; tính lãi/phí theo hợp đồng và quy định. |
| RA-008-24 | Nhiều lệnh thu nợ đồng thời ở tải thiết kế. | Đạt SLA p95/p99; số dư khả dụng được cập nhật tuần tự/nhất quán; không ghi Nợ vượt số tiền được phép. |
| RA-008-25 | Đối soát cuối ngày có lệnh thiếu tiền, hạn chế, pending, partial và reversed. | Có mã khoản vay/lệnh, số tiền, trạng thái, số còn phải thu, người phụ trách và thời hạn xử lý; sổ chi tiết khớp sổ cái. |

Khi nghiệm thu, cần kiểm tra riêng trường hợp thiếu số dư, phong tỏa toàn bộ/một phần, chặn ghi Nợ, tài khoản đóng, ủy quyền hết hiệu lực, thu một phần, thanh toán qua kênh khác, retry, hai lệnh hợp lệ, pending/unknown và giao dịch bị đảo. Chỉ kiểm tra mã lỗi từ chối là chưa đủ; phải đối chiếu số dư khả dụng, phạm vi hạn chế, bút toán, số tiền phân bổ và số nghĩa vụ còn lại.

## 25. Thuật ngữ nghiệp vụ

- **Số dư sổ cái:** số dư đã được ghi nhận trên sổ tài khoản.
- **Số dư khả dụng:** số tiền có thể sử dụng sau khi xét khoản phong tỏa, giữ chỗ, giao dịch chờ và hạn mức được phép.
- **Thu nợ tự động:** chỉ thị ngân hàng ghi Nợ tài khoản nguồn để thu nghĩa vụ khoản vay theo ủy quyền.
- **Thu một phần:** ghi Nợ số tiền thấp hơn tổng nghĩa vụ đến hạn khi sản phẩm/hợp đồng cho phép.
- **Lần thử thu:** một lần gửi yêu cầu thu cho nghĩa vụ đến hạn.
- **Retry:** gửi lại cùng một lệnh với cùng khóa nhận diện và nội dung; không tạo khoản thu thứ hai.
- **Lệnh độc lập:** chỉ thị thanh toán riêng có mã và sự xác nhận riêng.
- **Phong tỏa:** hạn chế quyền sử dụng toàn bộ hoặc một phần số dư theo căn cứ hợp lệ.
- **Chặn ghi Nợ:** trạng thái tài khoản không cho phép thực hiện giao dịch ghi Nợ trong phạm vi xác định.
- **Ủy quyền thu nợ:** sự chấp thuận/căn cứ cho phép ngân hàng ghi Nợ tài khoản để thu khoản phải trả.
- **Nghĩa vụ đến hạn:** phần gốc, lãi, phí khách hàng phải thanh toán theo lịch tại ngày xác định.
- **Khoản phải thu:** số tiền ngân hàng có quyền thu, được theo dõi theo cấu phần gốc/lãi/phí.
- **Pending/unknown:** trạng thái lệnh đã gửi nhưng chưa đủ bằng chứng xác định thành công hay thất bại.
- **Reversal:** bút toán đảo giao dịch đã ghi nhận, khôi phục các số dư liên quan theo số tiền đảo.

Thời điểm thử lại, thu một phần, thứ tự phân bổ, phí, ngày quá hạn và quyền ghi Nợ phải theo hợp đồng, ủy quyền, biểu phí, quy định và chính sách ngân hàng đang có hiệu lực. Nguyên tắc xuyên suốt là thiếu tiền và bị hạn chế là hai nguyên nhân khác nhau; chỉ thu số tiền được phép trên số dư khả dụng; không ghi nhận thu khi chưa có tiền; không retry thành giao dịch thứ hai; và phải giữ chính xác số nghĩa vụ còn lại để đối soát.
