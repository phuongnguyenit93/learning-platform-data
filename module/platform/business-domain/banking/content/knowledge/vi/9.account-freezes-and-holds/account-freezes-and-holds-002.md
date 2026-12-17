# Nguồn yêu cầu phong tỏa và hồ sơ xác nhận thẩm quyền

Phong tỏa tài khoản là biện pháp hạn chế quyền sử dụng tiền hoặc tài sản trong phạm vi được xác định. Ngân hàng không thể chỉ dựa vào câu nói “tài khoản cần bị khóa” để thực hiện. Trước khi áp dụng, phải xác định yêu cầu đến từ đâu, ai có thẩm quyền ban hành hoặc phê duyệt, văn bản có xác thực hay không, đối tượng và tài sản nào bị tác động, số tiền và thời hạn bao nhiêu, cũng như giao dịch nào được phép tiếp tục.

Trong nghiệp vụ, cần phân biệt **nguồn yêu cầu**, **căn cứ áp dụng** và **quyết định thực thi**. Nguồn yêu cầu cho biết ai gửi thông tin đến ngân hàng. Căn cứ áp dụng là quy định pháp luật, hợp đồng hoặc chính sách cho phép ngân hàng hạn chế tài sản. Quyết định thực thi là hồ sơ đã được kiểm tra và phê duyệt đúng thẩm quyền để vận hành trên tài khoản. Một email được gửi từ địa chỉ có vẻ thuộc cơ quan nhà nước vẫn chưa tự chứng minh người gửi có thẩm quyền hoặc nội dung có hiệu lực.

Phong tỏa cũng không đồng nghĩa với chuyển quyền sở hữu tiền cho ngân hàng hay bên yêu cầu. Trong trường hợp thông thường, ngân hàng giữ nguyên số dư đã ghi sổ và hạn chế quyền giao dịch theo phạm vi quyết định. Việc chuyển tiền, thu giữ, khấu trừ hoặc thi hành nghĩa vụ là sự kiện nghiệp vụ khác, cần căn cứ và bút toán riêng.

## 1. Phân biệt phong tỏa với các biện pháp hạn chế khác

Các trạng thái dưới đây có thể tạo ra biểu hiện tương tự trên ứng dụng, nhưng căn cứ, phạm vi và cách xử lý khác nhau:

| Biện pháp | Mục đích | Tác động nghiệp vụ điển hình |
|---|---|---|
| Phong tỏa theo yêu cầu có thẩm quyền | Bảo toàn tiền/tài sản hoặc thi hành quyết định theo căn cứ pháp lý | Hạn chế sử dụng một phần hoặc toàn bộ tài sản trong phạm vi văn bản |
| Giữ tiền/giữ chỗ giao dịch | Bảo đảm một giao dịch đang chờ hoàn tất, ví dụ cấp phép thẻ hoặc lệnh thanh toán | Giảm số dư khả dụng; thường được giải phóng hoặc chuyển thành ghi nợ theo trạng thái giao dịch |
| Hạn chế ghi nợ | Ngăn tiền đi ra nhưng có thể vẫn nhận ghi có | Chặn một chiều hoặc nhóm giao dịch ghi nợ theo quyết định |
| Hạn chế theo kênh | Ngăn giao dịch trên ATM, ứng dụng, web, quầy hoặc API cụ thể | Kênh khác chỉ bị ảnh hưởng nếu phạm vi quyết định bao gồm |
| Tạm khóa để xác minh gian lận | Giảm rủi ro trong khi ngân hàng kiểm tra dấu hiệu bất thường | Biện pháp tạm thời theo chính sách, thời hạn và cấp phê duyệt nội bộ |
| Cầm cố/ký quỹ/bảo đảm nghĩa vụ | Bảo đảm thực hiện nghĩa vụ theo hợp đồng | Gắn tài sản với nghĩa vụ, hạn chế giải tỏa hoặc sử dụng theo thỏa thuận |
| Đóng tài khoản | Kết thúc quan hệ tài khoản | Ngừng sử dụng tài khoản và xử lý số dư/nghĩa vụ còn lại theo quy trình |
| Khấu trừ hoặc thi hành nghĩa vụ | Thanh toán một nghĩa vụ có căn cứ | Làm thay đổi số dư bằng bút toán ghi nợ/ghi có hoặc chuyển giao tài sản |

Không dùng một mã trạng thái chung cho mọi trường hợp. Nếu hệ thống chỉ ghi “blocked”, nhân viên có thể nhầm khoản giữ chỗ thẻ với phong tỏa pháp lý, tự giải phóng khoản tiền cần giữ hoặc từ chối sai khoản ghi có hợp lệ.

## 2. Các nguồn yêu cầu thường gặp

Nguồn yêu cầu phải được phân loại ngay khi tiếp nhận vì mỗi nguồn có quy tắc xác minh và thẩm quyền khác nhau. Danh sách dưới đây là các nhóm nghiệp vụ thường gặp; tên cơ quan, hình thức văn bản, điều kiện và thủ tục cụ thể phải đối chiếu quy định hiện hành và quy trình pháp chế/tuân thủ của ngân hàng.

| Nguồn yêu cầu | Ví dụ tình huống | Căn cứ cần kiểm tra |
|---|---|---|
| Cơ quan tiến hành tố tụng hoặc cơ quan có thẩm quyền theo pháp luật | Quyết định/lệnh phong tỏa phục vụ điều tra, tố tụng hoặc bảo toàn tài sản | Tư cách cơ quan ban hành, thẩm quyền người ký, căn cứ pháp lý, người/tài sản bị áp dụng, phạm vi và thời hạn |
| Cơ quan thi hành án hoặc cơ quan thực thi quyết định | Yêu cầu phong tỏa, khấu trừ hoặc xử lý tài sản để thi hành nghĩa vụ | Quyết định thi hành, phạm vi tài sản, số tiền phải thực hiện, thứ tự và điều kiện xử lý |
| Cơ quan quản lý nhà nước có thẩm quyền | Yêu cầu theo lĩnh vực quản lý, thuế, xử phạt hoặc biện pháp hành chính | Văn bản và điều khoản trao thẩm quyền, người ký, đối tượng, số tiền và thời hạn |
| Cơ quan thực hiện biện pháp phòng, chống rửa tiền hoặc biện pháp trừng phạt theo quy định | Yêu cầu ngăn giao dịch hoặc phong tỏa tài sản thuộc diện áp dụng | Danh sách/định danh, căn cứ áp dụng, phạm vi tài sản, thời điểm và hướng dẫn báo cáo |
| Khách hàng hoặc chủ thể có quyền đối với tài khoản | Đề nghị khóa tiền, giữ lại số dư, ngừng thanh toán hoặc yêu cầu ngân hàng không giải ngân | Danh tính, quyền định đoạt, điều khoản sản phẩm, phạm vi và sự chấp thuận hợp lệ của các chủ thể liên quan |
| Bên nhận bảo đảm hoặc bên có quyền theo hợp đồng | Yêu cầu duy trì tài sản bảo đảm, không giải tỏa tiền ký quỹ | Hợp đồng, thỏa thuận bảo đảm, điều kiện phát sinh quyền, thông báo và thẩm quyền yêu cầu |
| Ngân hàng tự khởi tạo theo kiểm soát nội bộ | Dấu hiệu chiếm đoạt, tài khoản bị truy cập trái phép, nghi ngờ giao dịch gian lận | Chính sách, dấu hiệu xác minh, cấp phê duyệt, thời hạn rà soát và điều kiện gỡ |
| Ngân hàng khác, đối tác thanh toán hoặc bên thứ ba | Đề nghị giữ tiền do tranh chấp, tra soát hoặc nghi ngờ chuyển nhầm | Quy tắc của mạng lưới/thỏa thuận, quyền yêu cầu, sự đồng ý của khách hàng hoặc căn cứ pháp lý tương ứng |

### Yêu cầu của cơ quan nhà nước

Không chỉ nhìn tên cơ quan hoặc con dấu. Ngân hàng phải xác định văn bản thuộc loại nào, cơ quan có thẩm quyền đối với loại tài sản/giao dịch đó hay không, người ký có quyền ban hành hoặc ký thay hay không và văn bản có đủ nội dung để thực thi.

Một văn bản có thể yêu cầu phong tỏa toàn bộ tài khoản, phong tỏa một số tiền xác định, phong tỏa tài sản thuộc một chủ thể hoặc chỉ ngăn một loại giao dịch. Không được tự mở rộng từ “phong tỏa số tiền 200 triệu đồng” thành “phong tỏa toàn bộ mọi tài khoản của khách hàng” nếu văn bản và căn cứ không cho phép.

### Yêu cầu từ khách hàng

Khách hàng có thể yêu cầu ngân hàng khóa thẻ, tạm ngừng kênh, giữ tiền cho một giao dịch hoặc thiết lập tài khoản ký quỹ. Cần kiểm tra người yêu cầu có phải chủ tài khoản hoặc người đại diện/được ủy quyền hợp lệ, có đủ quyền theo quy tắc đồng chủ hay không và yêu cầu có đúng sản phẩm không.

Đề nghị tự nguyện của một người không tự động cho phép phong tỏa tài sản thuộc quyền của người khác. Với tài khoản đồng chủ, tài khoản tổ chức hoặc tài khoản có quy tắc chữ ký chung, ngân hàng phải áp dụng đúng thỏa thuận và hồ sơ quyền giao dịch.

### Yêu cầu từ bên thứ ba

Một đối tác, người chuyển tiền, người nhận tiền hoặc bên tranh chấp có thể đề nghị ngân hàng giữ tiền. Bản thân yêu cầu này không mặc nhiên tạo quyền phong tỏa. Ngân hàng cần xác định có quy tắc thanh toán, thỏa thuận hợp đồng, sự đồng ý hợp lệ của khách hàng hoặc văn bản của cơ quan có thẩm quyền làm căn cứ hay không.

Ví dụ, người gửi tiền cho rằng đã chuyển nhầm và yêu cầu ngân hàng lập tức phong tỏa tài khoản nhận. Ngân hàng có thể tiếp nhận tra soát và liên hệ theo quy trình, nhưng không tự coi yêu cầu của người gửi là lệnh phong tỏa có hiệu lực. Nếu chưa có căn cứ ghi nợ hoặc giữ tiền, ngân hàng không được tự lấy lại khoản tiền đã ghi có.

### Yêu cầu do ngân hàng tự khởi tạo

Ngân hàng có thể áp dụng biện pháp tạm thời theo chính sách quản lý gian lận, bảo mật hoặc rủi ro vận hành. Hồ sơ phải nêu rõ dấu hiệu đã phát hiện, căn cứ chính sách, người phê duyệt, phạm vi và thời hạn rà soát. Không biến một cảnh báo chưa xác minh thành phong tỏa pháp lý; cũng không dùng quyết định nội bộ để thay thế yêu cầu của cơ quan có thẩm quyền khi pháp luật yêu cầu phải có văn bản đó.

## 3. Xác minh cơ quan ban hành và người ký

Xác minh thẩm quyền gồm hai lớp độc lập:

1. **Thẩm quyền của cơ quan/tổ chức:** cơ quan có chức năng và thẩm quyền ban hành loại yêu cầu đó đối với đối tượng, tài sản và tình huống cụ thể hay không.
2. **Thẩm quyền của người ký/người gửi:** cá nhân ký văn bản hoặc gửi yêu cầu có quyền đại diện, ký thay, ký thừa lệnh hoặc thực hiện nghiệp vụ đó hay không.

Việc xác minh phải dựa trên căn cứ pháp lý và quy trình nội bộ. Nhân viên tiếp nhận không tự diễn giải rằng chức danh cao đồng nghĩa có quyền ban hành mọi loại quyết định.

### Kiểm tra cơ quan và phạm vi thẩm quyền

Ngân hàng cần xác định:

- Tên đầy đủ, loại hình và đơn vị trực thuộc của cơ quan ban hành.
- Chức năng, thẩm quyền theo quy định áp dụng cho loại quyết định.
- Địa bàn, đối tượng và loại tài sản nằm trong phạm vi thẩm quyền.
- Văn bản pháp lý được viện dẫn có phù hợp với biện pháp yêu cầu hay không.
- Có điều kiện, thủ tục hoặc thời hạn bắt buộc nào cần được đáp ứng trước khi thực hiện hay không.

Nếu văn bản do đơn vị cấp dưới, chi nhánh hoặc người được ủy quyền ban hành, phải xác định căn cứ phân cấp/ủy quyền và phạm vi của căn cứ đó. Nếu chưa thể xác minh, chuyển pháp chế/tuân thủ hoặc đầu mối được phân công; không tự phê duyệt bằng suy đoán.

### Kiểm tra người ký và chữ ký

Các nội dung cần kiểm tra gồm:

- Họ tên, chức danh và đơn vị công tác của người ký.
- Vai trò người ký: ký trực tiếp, ký thay, thừa lệnh hay theo ủy quyền.
- Quyết định bổ nhiệm, phân công hoặc ủy quyền nếu cần để xác nhận phạm vi ký.
- Chữ ký tay, con dấu hoặc chữ ký điện tử theo phương thức văn bản được ban hành.
- Tính toàn vẹn của văn bản, phụ lục và các trang đính kèm.
- Dấu hiệu sửa chữa, tẩy xóa, ghép trang hoặc sai khác giữa bản nhận và bản xác thực.

Với văn bản điện tử, cần xác minh chữ ký số/chứng thư và tính toàn vẹn theo quy trình ngân hàng. Ảnh chụp chữ ký hoặc hình con dấu dán trong PDF không tự chứng minh tài liệu là bản điện tử hợp lệ.

### Xác minh kênh gửi và tính xác thực

Yêu cầu có thể đến qua văn bản giấy, hệ thống điện tử chính thức, cổng trao đổi văn bản, thư điện tử hoặc kênh nghiệp vụ đã được thỏa thuận. Kênh nhận phải nằm trong danh mục được ngân hàng chấp nhận cho loại yêu cầu đó.

Khi cần xác nhận lại, nhân viên phải sử dụng thông tin liên hệ chính thức đã được ngân hàng xác minh độc lập, chẳng hạn danh bạ cơ quan hoặc đầu mối đã đăng ký. Không chỉ gọi số điện thoại hoặc bấm liên kết có trong một email đáng ngờ để tự xác thực email đó.

Nếu yêu cầu được truyền đạt qua điện thoại hoặc phương tiện khẩn cấp, phải áp dụng đúng quy trình cho phép loại yêu cầu đó. Ghi nhận người gọi, chức vụ, thời điểm, số liên hệ đã xác minh, nội dung và người tiếp nhận; yêu cầu văn bản/bằng chứng chính thức bổ sung theo thời hạn và quy định. Không tự coi mọi cuộc gọi khẩn là căn cứ đủ để phong tỏa.

## 4. Kiểm tra nội dung văn bản và đối tượng bị áp dụng

Một văn bản có chữ ký hợp lệ vẫn có thể chưa đủ điều kiện thực thi nếu nội dung không xác định rõ tài khoản, người bị áp dụng hoặc phạm vi tiền. Trước khi chuyển thành quyết định vận hành, ngân hàng cần kiểm tra tính đầy đủ và nhất quán của các trường sau:

| Trường nội dung | Câu hỏi cần xác minh |
|---|---|
| Số, ký hiệu và ngày văn bản | Văn bản có định danh, ngày ban hành và phiên bản rõ ràng không? |
| Cơ quan ban hành | Đúng tên, đơn vị và thẩm quyền không? |
| Người ký | Đúng người, chức danh và phạm vi ký không? |
| Căn cứ pháp lý | Có viện dẫn căn cứ và biện pháp tương ứng không? |
| Chủ thể bị áp dụng | Tên, mã định danh, ngày sinh/mã số doanh nghiệp hoặc thông tin khác có đủ để phân biệt không? |
| Tài khoản/tài sản | Có số tài khoản, ngân hàng, chi nhánh, loại tài sản hoặc tiêu chí tra cứu hợp lệ không? |
| Số tiền và đồng tiền | Phong tỏa toàn bộ hay một số tiền cụ thể? Có nêu đồng tiền không? |
| Phạm vi quyền | Chặn ghi nợ, chặn giao dịch, giữ số dư, phong tỏa tài sản hay yêu cầu xử lý khác? |
| Thời hạn | Bắt đầu khi nào, hết hạn khi nào, điều kiện gia hạn hoặc gỡ là gì? |
| Giao dịch ngoại lệ | Có khoản ghi có, chi phí, sinh hoạt, lương, trả nợ hoặc giao dịch được phép riêng không? |
| Đầu mối xử lý | Có đơn vị/cá nhân để trao đổi nghiệp vụ qua kênh đã xác minh không? |
| Tài liệu kèm theo | Có danh sách tài khoản, phụ lục, chứng cứ hoặc quyết định liên quan được dẫn chiếu không? |

### Định danh đúng khách hàng

Không chỉ so tên. Ngân hàng cần dùng các thuộc tính phù hợp để phân biệt người trùng tên: mã khách hàng, số định danh, ngày sinh, quốc tịch, mã số doanh nghiệp, địa chỉ hoặc dữ liệu khác được phép xử lý. Nếu văn bản chỉ có tên phổ biến và không đủ thông tin để xác định chính xác, phải đưa vào trạng thái cần làm rõ.

Không phong tỏa tài khoản của người có tên gần giống hoặc cùng tên nếu chưa có căn cứ nhận diện đáng tin cậy. Nếu văn bản mô tả chủ thể nhưng không nêu số tài khoản, ngân hàng chỉ tra cứu trong phạm vi pháp luật và quy trình cho phép; không mở rộng sang người liên quan hoặc pháp nhân có quan hệ sở hữu chỉ vì có liên hệ với đối tượng.

### Tài khoản đồng chủ và tài khoản tổ chức

Với tài khoản đồng chủ, phải xác định quyết định áp dụng đối với một đồng chủ, tất cả đồng chủ hay toàn bộ số tiền trong tài khoản. Không tự chia tỷ lệ số dư theo số người đứng tên nếu văn bản và hợp đồng không quy định.

Với tài khoản doanh nghiệp, chủ tài khoản là pháp nhân. Yêu cầu nhắm đến một cổ đông, UBO, giám đốc hoặc người đại diện không tự động đồng nghĩa tài khoản của pháp nhân phải bị phong tỏa. Cần căn cứ cụ thể xác định tài sản của pháp nhân có thuộc phạm vi quyết định hay không. Ngược lại, nếu quyết định áp dụng đối với chính pháp nhân, không được bỏ sót tài khoản chỉ vì người đại diện đã thay đổi.

## 5. Xác định phạm vi, số tiền và thời điểm phong tỏa

Sau khi xác minh nguồn và nội dung, ngân hàng phải chuyển yêu cầu thành phạm vi vận hành có thể kiểm tra. Phạm vi thường gồm chủ thể, tài khoản, loại tài sản, số tiền, đồng tiền, loại giao dịch và thời gian.

### Phong tỏa toàn bộ hay một phần

| Nội dung yêu cầu | Cách hiểu nghiệp vụ |
|---|---|
| Phong tỏa toàn bộ tài khoản | Hạn chế sử dụng toàn bộ số dư/tài sản thuộc phạm vi tài khoản theo nội dung quyết định |
| Phong tỏa số tiền cố định | Giữ đúng số tiền được nêu; phần còn lại chỉ được sử dụng nếu quyết định cho phép và không có hạn chế khác |
| Phong tỏa tài sản cụ thể | Áp dụng đúng loại tiền gửi, khoản đầu tư hoặc tài sản được mô tả |
| Phong tỏa trên nhiều tài khoản | Xác định từng tài khoản, cách phân bổ số tiền và tổng số tiền không vượt phạm vi yêu cầu |
| Chặn một nhóm giao dịch | Từ chối đúng loại giao dịch được nêu, không suy ra toàn bộ tài khoản bị khóa |

Ví dụ, văn bản yêu cầu phong tỏa 200 triệu đồng trong tài khoản có số dư 350 triệu đồng. Nếu không có yêu cầu phong tỏa toàn bộ và không có căn cứ khác, ngân hàng phải giữ 200 triệu đồng; 150 triệu đồng còn lại chỉ được sử dụng theo quy tắc của văn bản, sản phẩm và các hạn chế khác. Không phong tỏa cả 350 triệu đồng chỉ vì thao tác hệ thống dễ hơn.

Nếu số dư hiện có chỉ là 120 triệu đồng, ngân hàng phải ghi nhận số đã phong tỏa được, phần còn thiếu và cách xử lý khoản ghi có tiếp theo theo đúng nội dung quyết định. Không tự giả định mọi khoản tiền đến trong tương lai đều bị giữ để bù phần thiếu nếu văn bản không nêu hoặc pháp chế chưa xác nhận cách áp dụng.

### Nhiều tài khoản và nhiều đồng tiền

Khi quyết định áp dụng trên nhiều tài khoản, phải xác định cách phân bổ: tài khoản nào được ưu tiên, có thể phân bổ từng phần hay phải giữ trên tài khoản cụ thể. Tổng số tiền bị giữ phải được kiểm soát để không vượt số tiền yêu cầu.

Với tài khoản ngoại tệ, phải xác định số tiền theo nguyên tệ. Không tự quy đổi VND sang USD hoặc ngược lại để đáp ứng số tiền phong tỏa nếu văn bản không cho phép hoặc không có hướng dẫn về tỷ giá và thời điểm quy đổi. Nếu phải quy đổi, lưu nguồn tỷ giá, thời điểm, cách làm tròn, số tiền nguyên tệ bị giữ và người phê duyệt.

### Thời điểm hiệu lực và thời hạn

Hồ sơ cần phân biệt:

- Thời điểm ngân hàng nhận được yêu cầu.
- Thời điểm xác minh tính xác thực và thẩm quyền.
- Thời điểm quyết định được phê duyệt để thực thi nội bộ.
- Thời điểm hạn chế có hiệu lực theo văn bản/căn cứ.
- Thời điểm hệ thống và các kênh đã áp dụng xong.
- Thời điểm hết hạn, gia hạn, thay thế hoặc gỡ bỏ.

Nếu văn bản có hiệu lực từ thời điểm cụ thể, ngân hàng phải áp dụng theo yêu cầu và quy định, đồng thời lưu dấu vết thời điểm thực tế tiếp nhận/thực thi. Không tự hồi tố để thay đổi các giao dịch đã hoàn tất trước thời điểm hiệu lực nếu không có căn cứ.

## 6. Hồ sơ chứng cứ xác nhận thẩm quyền

Hồ sơ phong tỏa phải đủ để người kiểm tra độc lập trả lời được: ai yêu cầu, ai có quyền yêu cầu, văn bản nào làm căn cứ, đã xác minh bằng cách nào, tài sản nào bị tác động và ngân hàng đã thực thi đúng đến đâu.

Một bộ hồ sơ nên có các nhóm thông tin sau:

| Nhóm hồ sơ | Thành phần cần lưu |
|---|---|
| Văn bản gốc | Bản giấy/bản điện tử nhận được, phụ lục, danh sách tài khoản, tài liệu đính kèm |
| Thông tin nguồn | Cơ quan/tổ chức gửi, đơn vị, đầu mối, kênh nhận, thời điểm nhận |
| Xác minh cơ quan | Căn cứ xác định chức năng/thẩm quyền và kết quả kiểm tra |
| Xác minh người ký | Họ tên, chức danh, căn cứ phân công/ủy quyền, kết quả kiểm tra chữ ký/con dấu |
| Xác minh kênh | Kết quả xác thực hệ thống, chữ ký số, đầu mối gọi lại hoặc mã tiếp nhận |
| Định danh đối tượng | Mã khách hàng, giấy tờ định danh, mã doanh nghiệp, thông tin phân biệt |
| Xác định tài sản | Số tài khoản, loại sản phẩm, đồng tiền, số dư và các khoản giữ chỗ liên quan |
| Phân tích phạm vi | Toàn bộ/một phần, số tiền, loại giao dịch, thời hạn và ngoại lệ |
| Ý kiến kiểm soát | Kết luận pháp chế/tuân thủ/vận hành khi cần, các điểm còn chưa rõ |
| Phê duyệt | Người lập, người kiểm tra, người phê duyệt và thời điểm |
| Bằng chứng thực thi | Mã hạn chế, trạng thái trên hệ thống, thời điểm đồng bộ, kết quả kiểm tra các kênh |
| Trao đổi và thay đổi | Văn bản làm rõ, gia hạn, sửa đổi, thay thế, giải tỏa và thông báo |
| Đối soát | Số tiền đã giữ, số dư còn lại, khoản đến sau, giao dịch đang chờ và sai khác |

### Nhật ký xác minh

Nhật ký nên ghi rõ ai thực hiện từng bước và bằng chứng nào được dùng:

- Thời điểm tiếp nhận và người nhận.
- Kênh nhận và mã hồ sơ.
- Người kiểm tra cơ quan, người ký và nội dung.
- Nguồn độc lập dùng để xác minh và kết quả.
- Các điểm mâu thuẫn hoặc thiếu sót được phát hiện.
- Người được hỏi ý kiến và kết luận.
- Người phê duyệt, phạm vi phê duyệt và thời điểm.
- Người thực thi trên hệ thống và kết quả kiểm tra.

Không chỉ lưu một ghi chú “đã xác minh”. Ghi rõ xác minh bằng phương thức nào, dựa trên tài liệu gì và ai chịu trách nhiệm.

### Bảo mật và quyền truy cập

Hồ sơ có thể chứa thông tin điều tra, dữ liệu cá nhân, thông tin tài khoản và yêu cầu không tiết lộ. Ngân hàng cần giới hạn quyền truy cập theo vai trò, lưu lịch sử xem/sửa/tải và tuân thủ thời hạn lưu trữ. Thông tin gửi khách hàng phải phù hợp nội dung được phép tiết lộ; không tiết lộ việc điều tra hoặc báo cáo nếu có yêu cầu bảo mật hoặc quy định cấm thông báo.

## 7. Quy trình tiếp nhận, xác minh và thực thi

Quy trình nghiệp vụ nên tách rõ tiếp nhận, xác minh, phê duyệt, thực thi và hậu kiểm. Việc chia bước giúp tránh tình trạng nhân viên nhận văn bản tự áp dụng ngay mà không có kiểm soát thứ hai.

1. **Tiếp nhận:** tạo mã hồ sơ, ghi nguồn, kênh, thời điểm và bản gốc; bảo toàn tệp, phong bì, chữ ký số hoặc thông tin truyền nhận.
2. **Phân loại:** xác định yêu cầu từ cơ quan nhà nước, khách hàng, bên thứ ba, hợp đồng hay kiểm soát nội bộ; chọn quy trình và SLA phù hợp.
3. **Xác minh nguồn và thẩm quyền:** kiểm tra cơ quan, người ký, chữ ký/con dấu, kênh gửi, căn cứ và tính toàn vẹn.
4. **Định danh đối tượng:** đối chiếu chủ thể và tài khoản; xử lý trường hợp trùng tên, tài khoản đồng chủ hoặc pháp nhân.
5. **Làm rõ phạm vi:** xác định số tiền, đồng tiền, loại tài sản, loại giao dịch, thời điểm, thời hạn và ngoại lệ.
6. **Thẩm định nội bộ:** chuyển pháp chế/tuân thủ hoặc cấp có thẩm quyền khi nội dung chưa rõ, có xung đột hoặc cần diễn giải.
7. **Phê duyệt:** người có thẩm quyền xác nhận nội dung thực thi, phạm vi và thời điểm hiệu lực.
8. **Thực thi:** tạo hạn chế trên đúng tài khoản/sản phẩm, đồng bộ các kênh và lưu mã trạng thái.
9. **Hậu kiểm:** kiểm tra các kênh, số dư, khoản giữ chỗ, giao dịch đang chờ và tài khoản liên quan.
10. **Theo dõi:** quản lý thời hạn, yêu cầu bổ sung, gia hạn, sửa đổi, giải tỏa và nghĩa vụ báo cáo.

### Khi văn bản thiếu hoặc mâu thuẫn

Nếu thiếu số tài khoản, không rõ đồng tiền, số tiền không khớp giữa phần nội dung và phụ lục, người ký không rõ thẩm quyền hoặc thời hạn mâu thuẫn, hồ sơ phải chuyển trạng thái cần làm rõ. Ngân hàng cần liên hệ đầu mối đã xác minh hoặc chuyển cấp pháp chế/tuân thủ.

Không tự chọn cách hiểu rộng nhất để giảm rủi ro vận hành. Cũng không tự bỏ qua văn bản chỉ vì có một trường thiếu nếu pháp luật hoặc quy trình cho phép yêu cầu làm rõ và vẫn cần biện pháp tạm thời. Cách xử lý trong thời gian chờ phải do cấp có thẩm quyền quyết định, có căn cứ và thời hạn.

### Yêu cầu khẩn cấp hoặc thông báo chưa có bản chính

Một số tình huống có thể có trao đổi khẩn cấp trước khi văn bản đầy đủ đến ngân hàng. Ngân hàng phải có quy trình riêng xác định loại thông tin nào được chấp nhận, người nào có thể xác nhận, cách gọi lại qua kênh độc lập, biện pháp tạm thời được phép, thời hạn nhận văn bản và cấp phê duyệt.

Không mặc định tin nhắn, cuộc gọi hoặc ảnh chụp không xác thực là đủ căn cứ. Nếu quy định cho phép hành động tạm thời, phải ghi rõ đó là biện pháp tạm thời, không thay thế văn bản chính thức, và theo dõi việc hoàn thiện hồ sơ đúng hạn.

## 8. Tác động đến số dư, bút toán và giao dịch

Phong tỏa thường là thay đổi quyền sử dụng tài sản, không phải một giao dịch làm chuyển tiền. Vì vậy, phải tách số dư kế toán khỏi số tiền bị hạn chế sử dụng.

### Phong tỏa không tự tạo bút toán ghi nợ

Ví dụ, tài khoản tiền gửi có số dư đã ghi sổ 500 triệu đồng. Ngân hàng nhận và xác minh hợp lệ quyết định phong tỏa 200 triệu đồng. Nếu biện pháp được thực hiện bằng khoản phong tỏa/giữ hạn mức ngoài sổ chi tiết:

- Số dư đã ghi sổ vẫn là 500 triệu đồng.
- Số tiền bị hạn chế là 200 triệu đồng.
- Phần còn lại tối đa 300 triệu đồng có thể được sử dụng nếu không có hạn chế khác và quyết định cho phép.
- Không ghi nợ 200 triệu đồng chỉ để thể hiện trạng thái phong tỏa.

Nếu quyết định yêu cầu phong tỏa toàn bộ tài khoản, số dư đã ghi sổ vẫn có thể là 500 triệu đồng nhưng số tiền được phép ghi nợ bằng 0. Nếu quyết định yêu cầu chuyển giao hoặc khấu trừ 200 triệu đồng, đó là nghiệp vụ khác và chỉ hạch toán khi điều kiện thực hiện đã phát sinh.

### Ví dụ bút toán chuyển tiền đến

Tài khoản đang bị phong tỏa toàn bộ quyền ghi nợ nhưng vẫn được phép nhận ghi có. Một khoản chuyển đến hợp lệ 30 triệu đồng được tiếp nhận:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tài khoản thanh toán/đối soát phù hợp | Nợ | 30.000.000 VND |
| Tiền gửi thanh toán của khách hàng | Có | 30.000.000 VND |

Nếu số dư trước đó là 500 triệu đồng, số dư đã ghi sổ sau giao dịch là 530 triệu đồng. Việc khoản ghi có mới có bị đưa vào phạm vi phong tỏa hay không phụ thuộc nội dung quyết định: phong tỏa toàn bộ tài khoản, phong tỏa số tiền cố định hay chỉ phong tỏa số dư tại một thời điểm. Không tự suy luận rằng khoản đến sau luôn được tự do sử dụng hoặc luôn bị phong tỏa.

### Phí, lãi và thu nợ

Phong tỏa không tự trả lời việc ngân hàng có được trừ phí, thu nợ, tính lãi hoặc khấu trừ nghĩa vụ khác hay không. Cần kiểm tra nội dung quyết định, hợp đồng và quy định:

- Phí quản lý hoặc phí giao dịch là khoản ghi nợ; nếu bị cấm ghi nợ thì không tự động thu.
- Lãi tiền gửi có thể tiếp tục được tính và ghi có theo hợp đồng, trừ khi căn cứ áp dụng có quy định khác.
- Thu nợ tự động là giao dịch ghi nợ; chỉ thực hiện nếu được phép theo phạm vi quyết định và hợp đồng.
- Khoản thuế hoặc nghĩa vụ pháp lý phải có căn cứ riêng, không tự coi là ngoại lệ mặc định.
- Phí hoặc nghĩa vụ chưa thu có thể được theo dõi phải thu nếu chính sách và kế toán cho phép; không tạo bút toán giả.

### Lệnh đang xử lý khi nhận yêu cầu

Ngân hàng phải xác định trạng thái của lệnh tại thời điểm hạn chế có hiệu lực:

| Trạng thái lệnh | Cách xử lý cần xem xét |
|---|---|
| Chưa tiếp nhận hoặc chưa xác thực | Áp dụng hạn chế khi tiếp nhận nếu thuộc phạm vi |
| Đã tiếp nhận, chưa ghi nợ | Kiểm tra thời điểm hiệu lực; từ chối/chờ theo căn cứ và quy tắc |
| Đã giữ chỗ, chưa ghi nợ | Giữ hoặc giải phóng theo trạng thái và quyết định; không coi là đã ghi nợ |
| Đã ghi nợ, chưa gửi thanh toán | Xác định khả năng hủy; nếu đảo, phải có bút toán đối ứng liên kết |
| Đã gửi thanh toán, chưa quyết toán | Tra cứu hệ thống thanh toán; không phát lệnh mới hoặc hoàn tiền mù |
| Đã quyết toán thành công | Giữ lịch sử; quyết định mới không tự đảo giao dịch đã hoàn tất |
| Đã thất bại sau khi ghi nợ | Hoàn/đảo theo quy trình và căn cứ xác nhận thất bại |

Mốc áp dụng phải được xác định theo căn cứ và loại giao dịch: thời điểm nhận lệnh, xác thực, phê duyệt, ghi nợ hoặc gửi thanh toán. Không tự hồi tố phong tỏa để đảo một giao dịch đã hoàn tất nếu không có căn cứ.

## 9. Phân biệt lệnh gửi lại với hai lệnh hợp lệ

Khi khách hàng gửi lại lệnh do timeout, ngân hàng phải tra cứu mã lệnh gốc trước khi xử lý. Phong tỏa đang có hiệu lực không làm mất nguyên tắc chống ghi nhận trùng.

| Trường hợp | Dấu hiệu | Kết quả |
|---|---|---|
| Một lệnh bị gửi lại | Cùng mã lệnh/khóa chống trùng và cùng nội dung | Trả trạng thái giao dịch gốc; không tạo thêm bút toán |
| Cùng khóa nhưng nội dung khác | Số tiền, tài khoản hoặc người nhận thay đổi | Báo xung đột; không ghi đè lệnh gốc |
| Hai lệnh độc lập | Mã lệnh khác nhau, mỗi lệnh có xác thực/phê duyệt riêng | Đánh giá riêng; nếu phong tỏa chặn cả hai thì cả hai bị chặn theo phạm vi |
| Lệnh mới sau khi gỡ phong tỏa | Mã lệnh mới và thời điểm mới | Kiểm tra quyết định còn hiệu lực khác, số dư và quyền giao dịch rồi xử lý |

Ví dụ, tài khoản có 300 triệu đồng. Một lệnh chuyển 40 triệu đồng đã ghi nợ trước thời điểm phong tỏa nhưng phản hồi bị timeout. Ứng dụng gửi lại cùng mã lệnh. Ngân hàng phải trả trạng thái gốc và không ghi nợ thêm 40 triệu đồng. Nếu quyết định phong tỏa đến sau thời điểm lệnh đã được ghi nợ và gửi thanh toán, ngân hàng tra soát trạng thái, không tự coi lần gửi lại là một giao dịch mới.

Nếu khách hàng lập hai lệnh độc lập 40 triệu đồng và 25 triệu đồng, hai mã riêng và xác thực riêng, mỗi lệnh được đánh giá theo phạm vi và thời điểm phong tỏa. Nếu cả hai được gửi sau khi phong tỏa toàn bộ có hiệu lực, cả hai bị chặn; nếu chúng được thực hiện hợp lệ trước thời điểm hiệu lực, xử lý theo quy tắc và trạng thái từng lệnh. Không gộp hai lệnh độc lập chỉ vì giống số tiền hoặc người thụ hưởng.

## 10. Sửa đổi, gia hạn và giải tỏa

Phong tỏa không được duy trì vô thời hạn chỉ vì hồ sơ chưa được đóng. Ngân hàng cần theo dõi ngày hết hạn, điều kiện gia hạn, văn bản sửa đổi và điều kiện giải tỏa theo đúng nguồn yêu cầu.

### Sửa đổi hoặc gia hạn

Khi nhận văn bản mới, phải xác minh thẩm quyền và tính xác thực như lần đầu. Sau đó so sánh với quyết định đang có hiệu lực:

- Văn bản mới thay thế toàn bộ hay chỉ sửa một phần?
- Số tiền phong tỏa tăng, giảm hay giữ nguyên?
- Có thêm hoặc bớt tài khoản, chủ thể hay loại tài sản?
- Thời hạn được gia hạn từ ngày nào đến ngày nào?
- Có thay đổi điều kiện xử lý khoản ghi có hoặc giao dịch đang chờ?
- Có yêu cầu giữ nguyên các phần khác của quyết định cũ hay không?

Không coi một email thông báo “tiếp tục phong tỏa” là gia hạn hợp lệ nếu quy trình yêu cầu văn bản hoặc thẩm quyền cụ thể. Không tự kéo dài thời hạn chỉ vì ngân hàng chưa nhận được văn bản giải tỏa, trừ khi căn cứ pháp lý hoặc quyết định cho phép duy trì cho đến khi có thông báo khác.

### Giải tỏa

Giải tỏa cần căn cứ tương ứng với căn cứ phong tỏa. Có thể là văn bản của cơ quan có thẩm quyền, quyết định thay thế, điều kiện hợp đồng đã hoàn tất hoặc quyết định nội bộ được phê duyệt. Việc khách hàng yêu cầu, gọi điện hoặc nộp giấy tờ không tự động gỡ phong tỏa pháp lý.

Trước khi giải tỏa:

1. Xác minh văn bản/điều kiện giải tỏa và người ban hành có thẩm quyền.
2. Xác định đúng quyết định gốc và phạm vi được gỡ.
3. Kiểm tra có quyết định khác còn hiệu lực trên cùng tài khoản/tài sản không.
4. Phê duyệt và ghi nhận thời điểm hiệu lực.
5. Cập nhật trạng thái trên các hệ thống và kênh.
6. Tính lại số dư khả dụng, khoản giữ chỗ và hạn mức; không thay đổi số dư đã ghi sổ chỉ vì gỡ.
7. Xử lý các lệnh đang chờ, phí và khoản phải thu theo quy tắc.
8. Thông báo cho khách hàng nếu được phép và lưu bằng chứng.

Nếu chỉ giải tỏa 100 triệu đồng trong tổng số 200 triệu đồng bị phong tỏa, phần còn lại 100 triệu đồng tiếp tục bị hạn chế. Nếu có hai quyết định độc lập, gỡ quyết định thứ nhất không được xóa quyết định thứ hai.

## 11. Tải cao, độ trễ và đối soát giao dịch chưa rõ kết quả

Trong tình huống nhiều yêu cầu phong tỏa đến đồng thời hoặc một quyết định cần áp dụng trên nhiều tài khoản và kênh, ngân hàng phải bảo đảm không có giao dịch ghi nợ lọt qua sau thời điểm hiệu lực. Đồng thời, các khoản ghi có hợp lệ phải được hạch toán đúng, không mất hoặc ghi trùng.

Các yêu cầu nghiệp vụ:

- Mỗi quyết định có mã, phiên bản, phạm vi và thời điểm hiệu lực; mọi kênh phải dùng cùng trạng thái có hiệu lực.
- Khi phong tỏa một số tiền cố định trên nhiều tài khoản, tổng số tiền đã giữ không được vượt yêu cầu; việc phân bổ phải nhất quán.
- Hai yêu cầu cùng tham chiếu một quyết định không được tạo hai khoản giữ trùng.
- Một khoản ghi có gửi lại cùng mã tham chiếu chỉ được hạch toán một lần.
- Một lệnh ghi nợ mới trong phạm vi bị chặn phải bị từ chối dù số dư vẫn dương.
- Giao dịch đã ghi nợ trước đó phải giữ mã tham chiếu và được tra soát; không tự xóa hoặc phát lệnh thay thế.
- Việc sửa đổi/gỡ hạn chế phải được đồng bộ theo thời điểm hiệu lực và không làm mất các quyết định khác còn áp dụng.

### Độ trễ và tính nhất quán

SLA nên tách thời gian tiếp nhận yêu cầu, xác minh/phê duyệt, áp dụng hạn chế trên hệ thống và đồng bộ đến các kênh. Với giao dịch, đo riêng thời gian kiểm tra quyết định, trả kết quả cho lệnh ghi nợ và hạch toán khoản ghi có.

Ngân hàng nên quy định p95, p99, thông lượng giờ cao điểm, tỷ lệ timeout và thời gian đồng bộ theo từng mốc. Giá trị mục tiêu phải được phê duyệt theo sản phẩm và quy trình; không dùng một con số minh họa làm cam kết chung.

Đạt tốc độ áp dụng mà vẫn để một kênh cho phép ghi nợ sau thời điểm hiệu lực là không đạt. Tương tự, chặn đúng giao dịch nhưng làm mất khoản ghi có hợp lệ hoặc ghi có hai lần cũng là không đạt. Nếu kênh chưa đồng bộ được quyết định, phải áp dụng cơ chế dự phòng đã phê duyệt; không để trạng thái cũ tự động cho phép giao dịch thuộc phạm vi chặn.

### Đối soát cuối ngày

Đối soát cần nối được yêu cầu, quyết định, trạng thái hạn chế, giao dịch và số dư:

| Nguồn | Nội dung cần đối chiếu |
|---|---|
| Hồ sơ yêu cầu | Nguồn, văn bản, cơ quan, người ký, căn cứ và kênh nhận |
| Hồ sơ phê duyệt | Người kiểm tra, người duyệt, phạm vi và thời điểm hiệu lực |
| Hệ thống quản lý hạn chế | Mã quyết định, tài khoản, số tiền, đồng tiền, trạng thái và lịch sử |
| Kênh giao dịch | Mã lệnh, loại giao dịch, thời điểm, kết quả cho phép/từ chối |
| Sổ chi tiết tài khoản | Bút toán ghi nợ/ghi có, khoản giữ chỗ và số dư |
| Sổ cái | Tổng phát sinh và số dư cuối kỳ theo tài khoản kiểm soát |
| Hệ thống thanh toán | Mã tham chiếu, trạng thái gửi, quyết toán, trả lại hoặc tra soát |
| Tài khoản trung gian | Khoản chưa phân bổ, chưa quyết toán hoặc đang chờ xử lý |

Các sai khác cần có chủ sở hữu và hạn xử lý:

- Văn bản đã được duyệt nhưng một kênh chưa áp dụng hạn chế.
- Hạn chế đã hết hiệu lực nhưng hệ thống vẫn chặn giao dịch.
- Số tiền giữ trên nhiều tài khoản vượt tổng số tiền yêu cầu.
- Khoản ghi có hợp lệ đã có tại hệ thống thanh toán nhưng chưa có bút toán khách hàng.
- Giao dịch đã ghi nợ nhưng trạng thái quyết toán chưa rõ.
- Một lệnh bị gửi lại tạo thêm khoản giữ hoặc bút toán.
- Phí bị trừ dù không nằm trong ngoại lệ được phép.
- Gỡ một quyết định làm mất nhầm quyết định khác còn hiệu lực.

Không sửa số dư trực tiếp hoặc xóa lịch sử quyết định để làm báo cáo khớp. Mọi điều chỉnh phải liên kết mã giao dịch gốc, mã quyết định, lý do, tài khoản đối ứng và người phê duyệt.

## 12. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận nguồn yêu cầu và thẩm quyền được kiểm tra trước khi thực thi, phạm vi phong tỏa được áp dụng chính xác và số dư/giao dịch được bảo toàn. Tên cơ quan, loại văn bản, thời hạn và cấp phê duyệt cụ thể phải lấy từ quy định hiện hành và chính sách ngân hàng.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| FH-01 | Nhận văn bản phong tỏa từ cơ quan có thẩm quyền qua kênh chính thức | Lưu bản gốc, nguồn, thời điểm nhận, số văn bản và mã hồ sơ |
| FH-02 | Người ký văn bản có chức danh nhưng chưa xác minh phạm vi ký | Chuyển xác minh; không coi chức danh là bằng chứng đủ thẩm quyền |
| FH-03 | Văn bản điện tử có chữ ký số | Kiểm tra chứng thư, tính toàn vẹn, hiệu lực và lưu kết quả xác minh |
| FH-04 | Nhận email có hình con dấu/chữ ký nhưng không qua kênh đã xác minh | Chưa thực thi như văn bản hợp lệ; xác minh qua đầu mối độc lập |
| FH-05 | Yêu cầu qua điện thoại khẩn cấp | Chỉ áp dụng biện pháp tạm thời nếu quy trình/căn cứ cho phép; ghi người gọi, xác minh, thời điểm và hạn nhận văn bản |
| FH-06 | Văn bản thiếu số tài khoản hoặc thông tin định danh chưa đủ | Đưa vào trạng thái cần làm rõ; không phong tỏa nhầm người trùng tên |
| FH-07 | Văn bản nêu số tiền 200 triệu VND trong tài khoản có 350 triệu VND | Giữ đúng 200 triệu theo phạm vi; không tự phong tỏa toàn bộ nếu không có căn cứ |
| FH-08 | Số dư chỉ có 120 triệu VND so với yêu cầu giữ 200 triệu | Ghi số đã giữ, phần còn thiếu và xử lý khoản đến sau theo nội dung quyết định; không tự mở rộng |
| FH-09 | Quyết định áp dụng với một tài khoản của khách hàng có nhiều tài khoản | Chỉ áp dụng đúng tài khoản/phạm vi được nêu |
| FH-10 | Văn bản nhắm đến UBO/người đại diện nhưng tài khoản đứng tên pháp nhân | Không tự động phong tỏa tài khoản pháp nhân nếu chưa có căn cứ xác định tài sản thuộc phạm vi |
| FH-11 | Tài khoản đồng chủ bị yêu cầu phong tỏa | Xác định rõ phạm vi đối với một đồng chủ hay toàn bộ tài khoản; không tự chia tỷ lệ |
| FH-12 | Phong tỏa số tiền xác định trên nhiều tài khoản | Tổng số tiền bị giữ không vượt số tiền yêu cầu; có quy tắc phân bổ và dấu vết |
| FH-13 | Tài khoản ngoại tệ bị yêu cầu giữ số tiền nguyên tệ | Giữ đúng đồng tiền; không tự quy đổi nếu thiếu căn cứ/tỷ giá được duyệt |
| FH-14 | Phong tỏa có thời điểm hiệu lực trong tương lai | Giao dịch trước và sau mốc hiệu lực được xử lý đúng; lưu thời điểm đồng bộ |
| FH-15 | Tài khoản bị phong tỏa nhưng nhận chuyển khoản đến hợp lệ | Ghi có theo phạm vi được phép; số dư đã ghi sổ tăng đúng và trạng thái hạn chế vẫn còn |
| FH-16 | Phong tỏa không yêu cầu chuyển giao tài sản | Không tạo bút toán ghi nợ chỉ để thể hiện phong tỏa |
| FH-17 | Phí quản lý đến kỳ trong thời gian chặn ghi nợ | Chỉ thu nếu có căn cứ/ngoại lệ hợp lệ; nếu không thì theo dõi phải thu hoặc xử lý theo chính sách |
| FH-18 | Lệnh chuyển tiền đã ghi nợ trước khi phong tỏa nhưng chưa rõ quyết toán | Tra cứu mã tham chiếu; không xóa bút toán, gửi lệnh mới hoặc hoàn tiền mù |
| FH-19 | Một lệnh chuyển tiền bị gửi lại cùng mã trong thời gian phong tỏa | Trả trạng thái gốc; không tạo thêm bút toán hoặc khoản giữ |
| FH-20 | Hai lệnh chuyển tiền độc lập có mã và xác thực riêng | Đánh giá từng lệnh theo thời điểm/phạm vi; không gộp chỉ vì giống số tiền |
| FH-21 | Nhận văn bản sửa đổi số tiền hoặc phạm vi phong tỏa | Xác minh và áp dụng phần thay đổi từ đúng thời điểm; giữ lịch sử quyết định cũ |
| FH-22 | Nhận yêu cầu gia hạn | Kiểm tra thẩm quyền, căn cứ và thời hạn; không tự gia hạn chỉ vì chưa có giải tỏa |
| FH-23 | Nhận văn bản giải tỏa một phần | Chỉ gỡ phần được nêu; phần còn lại tiếp tục bị hạn chế |
| FH-24 | Có hai quyết định độc lập cùng áp dụng, một quyết định được gỡ | Quyết định còn hiệu lực vẫn được thực thi |
| FH-25 | Tải cao với yêu cầu áp dụng trên nhiều tài khoản/kênh | p95/p99 đạt SLA; không có giao dịch ghi nợ lọt phạm vi hoặc khoản ghi có bị mất/ghi trùng |
| FH-26 | Đối soát cuối ngày phát hiện số tiền giữ, bút toán hoặc trạng thái lệnh không khớp | Có mã quyết định, mã giao dịch, chủ sở hữu và hạn xử lý; chỉ đóng khi có bằng chứng |

### Những lỗi nghiệp vụ cần tránh

- Coi mọi yêu cầu từ bên ngoài là lệnh phong tỏa có hiệu lực.
- Chỉ kiểm tra con dấu/chữ ký mà không xác minh cơ quan và người ký có thẩm quyền.
- Xác minh email bằng chính số điện thoại hoặc liên kết đáng ngờ trong email đó.
- Nhầm yêu cầu tra soát của người chuyển tiền với căn cứ phong tỏa tài khoản người nhận.
- Phong tỏa tài khoản pháp nhân chỉ vì UBO hoặc người đại diện bị nêu tên.
- Phong tỏa toàn bộ số dư khi văn bản chỉ yêu cầu giữ một số tiền.
- Tự quy đổi ngoại tệ hoặc tự giữ các khoản tiền đến trong tương lai khi chưa có căn cứ.
- Ghi nợ số tiền phong tỏa dù chưa có yêu cầu chuyển giao/khấu trừ.
- Tự động trừ phí hoặc thu nợ mà không kiểm tra ngoại lệ.
- Coi timeout là thất bại và gửi lại lệnh đã ghi nợ.
- Gỡ phong tỏa theo yêu cầu miệng của khách hàng hoặc gỡ nhầm các quyết định khác.
- Đánh giá đạt tải cao chỉ theo tốc độ mà không kiểm tra phạm vi hạn chế, số dư và đối soát.

Một hồ sơ phong tỏa đạt yêu cầu phải chứng minh được nguồn yêu cầu, thẩm quyền cơ quan và người ký, tính xác thực của văn bản, đối tượng và tài sản bị áp dụng, số tiền/phạm vi/thời hạn, cấp phê duyệt và bằng chứng thực thi. Khi những thông tin này được liên kết với giao dịch và bút toán, ngân hàng có thể giải thích rõ vì sao tài khoản bị hạn chế, khoản tiền nào vẫn được nhận, khoản nào không được sử dụng và khi nào quyền giao dịch được khôi phục.
