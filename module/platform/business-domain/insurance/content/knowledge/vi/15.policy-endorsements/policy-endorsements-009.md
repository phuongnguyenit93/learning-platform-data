# Quản lý yêu cầu thay đổi đang xử lý khi sự kiện bảo hiểm xảy ra

> **Trọng tâm:** Một yêu cầu sửa đổi còn nằm trong hàng chờ không tự chứng minh rằng quyền lợi mới đã áp dụng, nhưng cũng không đủ để kết luận rằng mọi thay đổi đều chưa có hiệu lực. BA bảo hiểm phải nối đúng loại yêu cầu, điều kiện hiệu lực, thời điểm sự kiện và bằng chứng xử lý để bảo vệ quyền lợi đã tồn tại, không tự tạo quyền lợi hồi tố và không làm mất lịch sử khi các luồng giao nhau.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân loại tác động của yêu cầu đang chờ lên phạm vi bảo hiểm, chủ thể nhận quyền lợi, nghĩa vụ phí và dữ liệu liên hệ.
2. Phân biệt các mốc yêu cầu, nhận hồ sơ, đủ điều kiện, chấp thuận, có hiệu lực, ghi nhận hệ thống và xảy ra sự kiện.
3. Xác định bộ điều kiện và phiên bản áp dụng tại sự kiện thay vì lấy trạng thái hợp đồng mới nhất trên màn hình.
4. Thiết kế hai luồng phối hợp giữa sửa đổi hợp đồng và giải quyết quyền lợi mà không dừng toàn bộ hồ sơ một cách máy móc.
5. Kiểm soát tiền thu chờ, hồ sơ bổ sung, yêu cầu trùng và các hồ sơ cùng dùng một hạn mức khi có thay đổi giữa kỳ.
6. Xử lý bằng chứng đến muộn, thời gian chưa rõ và sai sót ghi nhận bằng quyết định có thẩm quyền, có thể đối chiếu lại.
7. Viết dữ liệu bàn giao, tiêu chí nghiệm thu và thông báo khách hàng cho những tình huống giao cắt khó giải thích.

## 1. Phạm vi: giải quyết giao cắt, không làm lại toàn bộ nghiệp vụ sửa đổi

Bài học tập trung vào câu hỏi: **nếu sự kiện bảo hiểm phát sinh khi một yêu cầu thay đổi chưa hoàn tất toàn bộ quá trình xử lý, hệ thống và con người phải dựa vào điều gì để ra quyết định?** Các yêu cầu có thể liên quan tăng số tiền bảo hiểm, thêm quyền lợi bổ trợ, đổi người thụ hưởng, chuyển bên mua, sửa nghề nghiệp hoặc chấm dứt một phần hợp đồng. Không thể dùng cùng một câu trả lời cho tất cả.

Đầu ra cần thiết không chỉ là trạng thái “đang xử lý”. BA cần giúp các bộ phận trả lời được bốn việc cụ thể: phần quyền lợi nào đã có căn cứ, phần nào thực sự còn phải xác minh, ai chịu trách nhiệm chốt điều kiện còn thiếu và dữ liệu nào phải giữ nguyên để có thể kiểm tra sau này. Đây là phân tích nghiệp vụ bảo hiểm, không phải hướng dẫn xây một công cụ quản lý công việc chung.

Phạm vi pháp lý phải gắn với đúng hợp đồng và sản phẩm. Điều 17–18 Luật Kinh doanh bảo hiểm đặt nội dung về chủ thể, quyền lợi, thời điểm hiệu lực và bằng chứng hợp đồng trong cùng cấu trúc cần xem xét. Không có căn cứ từ một ô trạng thái xử lý để thay thế các nội dung đó. Xem [bản hợp nhất 31/VBHN-VPQH năm 2026, Điều 17–18](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=11).

Ví dụ về sự khác nhau giữa các mốc: Điều 27 của bộ điều khoản Manulife Liên kết đơn vị đóng phí định kỳ, phiên bản 7, gắn thay đổi số tiền bảo hiểm với mốc kỷ niệm tháng kế tiếp sau chấp thuận; trong khi Điều 30.2 mô tả ngày chấm dứt trước hạn theo ngày nhận đủ yêu cầu hợp lệ sau khi được chấp thuận. Chỉ dùng đây để minh họa rằng **loại thay đổi khác nhau có thể có căn cứ thời gian khác nhau**, không áp các mốc này cho sản phẩm khác. [Điều khoản chính thức Manulife, Điều 27 và 30](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-phu-quy/XanhPhuQuy_TnC.pdf#page=20).

Một ví dụ khác: theo Điều 11.1 SUN–Vững Vàng, yêu cầu đổi người thụ hưởng được đặt trong thời gian hợp đồng có hiệu lực, khi người được bảo hiểm còn sống và đồng ý bằng văn bản; thay đổi chỉ áp dụng khi công ty chấp nhận. Điều 11.5 lại gắn khôi phục với xác nhận chấp thuận bằng văn bản và các điều kiện riêng, không bảo hiểm sự kiện trong khoảng mất hiệu lực. Hai cơ chế này không phải quy tắc chung cho mọi sửa đổi. [Quy tắc chính thức SUN–Vững Vàng, Điều 11](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-sun-vung-vang.pdf#page=11).

Các mô hình, trạng thái, ca và con số trong phần còn lại là **thiết kế và dữ liệu học tập giả lập**. Chúng không mô tả thủ tục bắt buộc của hai doanh nghiệp trên, không thay tư vấn pháp lý cho một tranh chấp thực tế. Khi triển khai, phải xác nhận lại điều khoản, quy định chuyển tiếp và thẩm quyền áp dụng đối với sản phẩm cụ thể.

## 2. Bắt đầu bằng bản chất thay đổi và đúng vai trò

Một hợp đồng có thể ghi nhận ba người khác nhau: bà An là bên mua, ông Bình là người được bảo hiểm và chị Chi là người thụ hưởng của quyền lợi tử vong. An có thể gửi yêu cầu thay đổi theo quyền của bên mua, nhưng không vì vậy mà được tự nhận mọi khoản quyền lợi, tự ký thay Bình ở mọi tình huống hoặc xem toàn bộ dữ liệu sức khỏe của mọi người liên quan.

| Loại yêu cầu đang xử lý | Câu hỏi khi sự kiện xuất hiện | Điều không được tự suy ra |
|---|---|---|
| Tăng số tiền hoặc nâng hạn mức | Phần tăng đã có hiệu lực với loại sự kiện này chưa? | Đã nhận tiền nghĩa là mức tăng đã được bảo hiểm |
| Thêm quyền lợi bổ trợ | Đã được nhận bảo hiểm, đúng người và đã qua điều kiện riêng chưa? | Hợp đồng chính có hiệu lực nên mọi bổ trợ đề nghị thêm cũng có |
| Giảm quyền lợi hoặc bỏ bổ trợ | Mốc giảm/bỏ theo điều khoản nằm trước hay sau sự kiện? | Nhân viên bấm hoàn tất sau thì quyền lợi cũ luôn tồn tại tới lúc đó |
| Đổi người thụ hưởng | Chỉ định nào áp dụng cho quyền lợi phát sinh từ sự kiện? | Người gửi yêu cầu hoặc số tài khoản mới là người đương nhiên được hưởng |
| Chuyển bên mua | Quyền, nghĩa vụ nào đã chuyển và vào lúc nào? | Đổi bên mua làm thay người được bảo hiểm hoặc khởi tạo lại hạn mức |
| Cập nhật nghề nghiệp, địa điểm rủi ro | Thay đổi thực tế có tác động gì theo điều khoản? | Chưa cập nhật màn hình nghĩa là rủi ro thực tế chưa thay đổi |
| Sửa giấy tờ, thông tin liên hệ | Là cùng chủ thể hay thay chủ thể, kênh nào còn được xác minh? | Đổi số giấy tờ tạo ra một người mới và một hạn mức mới |
| Chấm dứt hoặc khôi phục hiệu lực | Điều kiện và mốc hiệu lực riêng của nghiệp vụ là gì? | Tất cả yêu cầu đều lấy ngày duyệt hoặc đều lấy ngày nhận |

Cần lưu **người gửi**, **người có quyền yêu cầu**, **người phải đồng ý**, **người được bảo hiểm chịu tác động**, **người có quyền nhận tiền** và **người thực tế nhận thay nếu hợp lệ** thành các vai trò phân biệt được. Một người có thể giữ nhiều vai trò, nhưng quan hệ đó phải được chứng minh, không suy theo việc họ là người đang trò chuyện với nhân viên.

Riêng đổi người thụ hưởng còn phải kiểm tra yêu cầu về đồng ý, thông báo và xác nhận theo Điều 41; bảo hiểm nhóm có quy định riêng tại Điều 42. Không dùng việc đang thiếu một bước nghiệp vụ làm lý do bỏ qua nghĩa vụ xác nhận hoặc tự kết luận tranh chấp. [Luật Kinh doanh bảo hiểm, Điều 41–42](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=22).

Việc gắn đúng vai trò có tác dụng ngay khi sự kiện xảy ra. Nếu Bình nhập viện, luồng xem xét chi phí y tế phải bám Bình và quyền lợi y tế. Một yêu cầu đang chờ đổi người thụ hưởng tử vong không tự trở thành trở ngại đối với hồ sơ y tế này, trừ khi có quan hệ tác động cụ thể cần xử lý theo hợp đồng.

## 3. Bảy mốc thời gian và hai câu hỏi phải hỏi riêng

### 3.1. Không dùng một trường “ngày thay đổi” cho tất cả

| Mốc | Ý nghĩa nghiệp vụ | Bằng chứng gợi ý | Rủi ro nếu dùng nhầm |
|---|---|---|---|
| `requested_at` | Người có quyền lập yêu cầu | Bản yêu cầu có ngày và dấu xác thực | Lấy ý định làm sự chấp thuận |
| `received_at` | Doanh nghiệp nhận được yêu cầu | Nhật ký kênh tiếp nhận | Đồng nhất nhận tệp với hồ sơ hợp lệ |
| `requirements_met_at` | Đủ bộ điều kiện đầu vào được quy định | Danh mục hồ sơ và kết quả xác minh | Làm mất ý nghĩa lần bổ sung sau |
| `accepted_at` | Có quyết định của đúng thẩm quyền | Quyết định, xác nhận, phạm vi được chấp nhận | Nhầm chấp thuận có điều kiện với vô điều kiện |
| `effective_at` | Thay đổi bắt đầu tác động theo căn cứ áp dụng | Điều khoản, điều kiện đã thỏa và văn bản xác nhận | Tạo quyền lợi hoặc cắt quyền lợi sai ngày |
| `recorded_at` | Hệ thống ghi nhận dữ liệu | Lịch sử cập nhật | Dùng tốc độ nhập liệu làm thời hạn bảo hiểm |
| `event_at` | Sự kiện dùng để xác định trách nhiệm đã xảy ra | Chứng từ và định nghĩa quyền lợi | Dùng ngày nộp hồ sơ quyền lợi thay cho sự kiện |

Ngoài ra phải giữ **ngày khách hàng biết sự kiện**, **ngày thông báo**, **ngày tiếp nhận hồ sơ quyền lợi** và **ngày nhận bằng chứng mới**. Những mốc này có vai trò riêng, không được ép vào bảy trường trên chỉ để làm dữ liệu gọn hơn. Chúng có thể liên quan thời hạn hoặc nghĩa vụ thông báo, nhưng không tự sửa thời điểm phát sinh quyền lợi.

### 3.2. “Ngày sự kiện” phải được định nghĩa theo quyền lợi

Với một quyền lợi nằm viện, căn cứ có thể là lần nhập viện theo quy tắc sản phẩm; với một quyền lợi khác, cần ngày chẩn đoán, ngày tai nạn, ngày được xác nhận tình trạng hoặc một mốc được định nghĩa riêng. BA không tự chọn mốc nào có lợi cho việc khớp bản ghi. Cùng một hồ sơ chứng từ có thể cung cấp nhiều ngày phục vụ các quyền lợi khác nhau.

Ví dụ giả lập: nhập viện tối 14/12, phẫu thuật 16/12 và ra viện 20/12. Nếu quyền lợi A của sản phẩm xác định phiên bản theo lần nhập viện, không tách chi phí sau ngày 15 sang quyền lợi mới chỉ vì ngày 15 là mốc nâng hạn mức. Nếu quyền lợi B lại có sự kiện được định nghĩa độc lập, phải đánh giá B theo chính định nghĩa của B. “Một lần nằm viện” không thay thế mọi loại sự kiện bảo hiểm.

### 3.3. Hai câu hỏi lịch sử không thể trả lời bằng một ảnh màn hình

1. **Theo các căn cứ có giá trị hiện đã xác minh, điều gì áp dụng tại thời điểm sự kiện?** Đây là câu hỏi để quyết định quyền lợi hiện tại.
2. **Tại ngày ra quyết định trước đó, doanh nghiệp đã biết gì và dựa vào bằng chứng nào?** Đây là câu hỏi để giải thích, kiểm soát sửa sai và xử lý khiếu nại.

Hai câu trả lời có thể khác nhau khi bằng chứng đến muộn. Không nên xóa quyết định cũ để tạo cảm giác hệ thống luôn biết đúng từ đầu. Cần một phiên bản kết luận mới, chỉ rõ bằng chứng mới làm thay đổi điều gì, do ai phê duyệt và ảnh hưởng đến những khoản đã duyệt hoặc đã chi nào.

Nếu thời gian ghi ở hai múi giờ, phải giữ giá trị gốc và cách quy đổi. Nếu chứng từ chỉ có ngày, không được tự bịa giờ 00:00 để thắng một tranh luận tại ranh giới hiệu lực. Trường hợp khoảng thời gian có thể nằm cả hai bên mốc phải chuyển xác minh theo phạm vi, cùng với các bước vẫn có thể làm độc lập.

## 4. “Đang xử lý” không phải một kết luận về bảo hiểm

Một trạng thái giao diện thường gộp quá nhiều nghĩa. Cùng nhãn “đang xử lý” có thể là thiếu chữ ký, đang tái thẩm định, đã chấp thuận nhưng chưa tới ngày áp dụng, hoặc đã tới ngày áp dụng nhưng cập nhật vào hệ thống bị chậm. Tác động đối với hồ sơ quyền lợi của bốn trường hợp rất khác nhau.

| Trạng thái vận hành của yêu cầu | Thông tin còn thiếu | Cách dùng trong đánh giá sự kiện |
|---|---|---|
| Đã nhận, chưa xác minh | Thẩm quyền, tính đầy đủ, phạm vi | Không lấy yêu cầu làm bản hợp đồng mới |
| Cần bổ sung | Một số điều kiện đầu vào | Nêu đúng phần còn thiếu, không lùi ngày nhận ban đầu |
| Đang thẩm định | Có chấp nhận thay đổi không, điều kiện nào | Giữ riêng bảo vệ đã có và phần đang xin tăng |
| Chấp thuận có điều kiện | Điều kiện còn phải hoàn thành | Không đổi thành chấp thuận vô điều kiện vì đã thu tiền |
| Đã chấp thuận, chờ hiệu lực | Mốc áp dụng chưa đến hoặc điều kiện chưa phát sinh | Xét sự kiện trước mốc theo căn cứ đang áp dụng |
| Có căn cứ hiệu lực, chờ ghi nhận kỹ thuật | Dữ liệu vận hành chưa được cập nhật | Kiểm chứng căn cứ và thực hiện quy trình xác nhận ngoại lệ |
| Không được chấp thuận hoặc đã rút hợp lệ | Xử lý tiền, thông báo, hồ sơ liên quan | Không xóa lịch sử và không mặc nhiên phủ nhận quyền lợi cũ |
| Đã hoàn tất hành chính | Có thể vẫn còn nghĩa vụ sau quyết định | Không xem đóng yêu cầu là đã chi quyền lợi hoặc đã hoàn tiền |

Thiết kế hữu ích là tách **trạng thái công việc**, **kết quả thẩm định**, **điều kiện hiệu lực** và **kết quả bàn giao**. Không cần bắt buộc bốn màn hình khác nhau; điều bắt buộc là không đánh đồng ý nghĩa. Một yêu cầu có thể đã xong thẩm định nhưng vẫn còn bước thông báo, đối soát hoặc áp dụng theo lịch.

Khi sự kiện xuất hiện, phải mở một **đánh giá giao cắt**. Đánh giá này ghi loại quan hệ giữa yêu cầu thay đổi và hồ sơ quyền lợi: không liên quan, có thể thay đổi phạm vi, có thể thay đổi người nhận, có thể thay đổi phí hoặc có xung đột bằng chứng. Không gắn mặc định toàn bộ yêu cầu của cả gia đình vào mọi hồ sơ chỉ vì cùng bên mua.

Điểm dừng chỉ có giá trị khi ghi được lý do, phần bị ảnh hưởng, bằng chứng còn cần, người chịu trách nhiệm và thời điểm xem xét lại. Một nhãn “chờ xử lý thay đổi” không đủ để giải thích vì sao một khoản chi phí cụ thể chưa được quyết định.

## 5. Bộ bằng chứng để chọn đúng phiên bản

Một bộ hồ sơ đủ dùng cần nối được yêu cầu thay đổi với **đúng hợp đồng, đúng người, đúng quyền lợi, đúng thời kỳ và đúng điều kiện**. Số yêu cầu trùng tên hoặc một biên nhận tiền riêng lẻ không làm được việc này.

| Nhóm bằng chứng | Nội dung tối thiểu cần đối chiếu | Tác dụng khi có sự kiện |
|---|---|---|
| Hợp đồng nền | Phiên bản điều khoản, phụ lục, đối tượng và khoảng hiệu lực | Xác định bảo vệ đã tồn tại trước sửa đổi |
| Yêu cầu | Nội dung khách thật sự yêu cầu, người ký, phạm vi và lần sửa | Không xử lý một bản nháp thành yêu cầu cuối |
| Đồng ý, thẩm quyền | Người phải đồng ý, đại diện, phạm vi ủy quyền | Chặn thay đổi không đúng quyền |
| Thẩm định | Kết quả, điều kiện, loại trừ hoặc đề nghị khác | Phân biệt đề nghị khách gửi với kết quả được nhận |
| Chấp thuận và hiệu lực | Văn bản, mốc hiệu lực, căn cứ chọn mốc | Tách ngày xử lý khỏi ngày tác động |
| Tiền | Giao dịch thực nhận, số phải thu, phân bổ, tiền chờ | Không dùng trạng thái tiền để tự mở quyền lợi |
| Sự kiện | Định nghĩa áp dụng và chứng từ xác minh mốc | Chọn phiên bản theo sự kiện thay vì ngày nộp |
| Quyền lợi trước đó | Hồ sơ gốc, chi trả, giữ chỗ, đảo đã xác nhận | Không cấp lại hạn mức đã sử dụng |
| Trao đổi và thông báo | Bản đã gửi, người nhận, thời điểm và phạm vi | Giải thích điều gì đã được thông báo thực sự |

### 5.1. Chụp lại căn cứ, không sao chép tràn lan dữ liệu nhạy cảm

Ảnh chụp nghiệp vụ ở đây là bộ tham chiếu bất biến hoặc phiên bản có thể truy hồi: mã điều khoản, bản xác nhận, dữ kiện sự kiện và kết quả đối chiếu. Không có nghĩa phải đính kèm toàn bộ hồ sơ y tế vào mọi yêu cầu sửa địa chỉ. Chỉ người có nhiệm vụ và quyền phù hợp mới được xem nội dung cần thiết.

Ví dụ, đội sửa đổi cần biết phát hiện một sự kiện mới có thể ảnh hưởng điều kiện của phần tăng, nhưng không đương nhiên cần toàn bộ kết quả xét nghiệm. Gói bàn giao có thể chỉ nêu mã hồ sơ, thời điểm đã xác minh, loại tác động và kênh truy cập hạn chế cho người có quyền. Ngược lại, đội quyền lợi cần biết chính xác phần tăng chưa đủ điều kiện nào, không chỉ nhận một nhãn “tái thẩm định”.

### 5.2. Khi hồ sơ bổ sung đến muộn

Phải phân biệt ba việc:

- **Bổ sung để chứng minh điều đã xảy ra:** giấy ra viện cung cấp mốc nhập viện trước đó; không biến ngày tải giấy thành ngày nhập viện.
- **Bổ sung để hoàn thành điều kiện yêu cầu:** chữ ký còn thiếu được hoàn thành sau; không mặc nhiên coi điều kiện đã đủ từ lần gửi đầu.
- **Bổ sung để yêu cầu một phương án mới:** khách đổi nội dung tăng thêm, đổi người hoặc đổi phạm vi; cần phiên bản yêu cầu mới, không âm thầm sửa bản cũ.

Cùng tên “bổ sung” nhưng tác động thời gian khác nhau. BA phải xác nhận loại bằng chứng với bộ phận có thẩm quyền trước khi thiết kế quy tắc tự động suy ngày.

## 6. Ma trận quyết định: phiên bản nào và phần nào được tiếp tục?

Một phép so sánh đơn giản `event_at < effective_at` chỉ hữu ích sau khi đã xác định đúng hai vế. Không thể tính ngày hiệu lực từ trạng thái tùy ý rồi dùng phép so sánh để hợp thức hóa kết quả.

| Tình huống đã xác minh | Căn cứ dùng để đánh giá | Công việc tiếp tục | Công việc cần kiểm soát riêng |
|---|---|---|---|
| Sự kiện trước hiệu lực phần tăng | Bảo vệ đã có tại sự kiện | Thu thập hồ sơ, đánh giá phần cũ | Không cấp phần tăng chỉ vì quyết định chi trả diễn ra sau |
| Đã chấp thuận nhưng hiệu lực ở tương lai | Bản đang áp dụng tại sự kiện | Xem xét quyền lợi theo bản phù hợp | Giữ lịch áp dụng, xem điều kiện duy trì theo sản phẩm |
| Hiệu lực đã được chứng minh, nhập liệu muộn | Căn cứ hiệu lực và lịch sử đã xác minh | Xử lý qua nhánh kiểm soát ngoại lệ | Chốt đúng thẩm quyền trước khi phát hành bản kỹ thuật thay thế |
| Có điều khoản cho phép mốc theo hồ sơ hợp lệ | Điều khoản và bằng chứng về hồ sơ hợp lệ | Đánh giá theo chính căn cứ đó | Không áp quy tắc “chờ duyệt nên bản cũ luôn thắng” |
| Thời điểm sự kiện chưa xác định được | Khoảng thời gian và các khả năng | Làm các phần không phụ thuộc điểm chưa rõ | Chưa chốt phần trách nhiệm bị thay đổi bởi ranh giới |
| Bằng chứng mới mâu thuẫn quyết định cũ | Hồ sơ điều chỉnh có truy vết | Đánh giá lại phạm vi bị ảnh hưởng | Không xóa chi trả, không tự trích tiền thu hồi |
| Đổi liên hệ, không đổi quyền lợi | Căn cứ quyền lợi và chủ thể không đổi | Xét quyền lợi bình thường | Xác minh kênh thông báo, người được quyền nhận tin |
| Đổi người có quyền nhận quyền lợi còn tranh chấp | Phiên bản chỉ định và căn cứ pháp lý tương ứng | Xác định trách nhiệm và các phần độc lập | Phần người nhận cần xử lý riêng theo thẩm quyền |

Một sự kiện có thể làm ảnh hưởng điều kiện tiếp tục một yêu cầu đang chờ. Ví dụ, một phương án tăng có điều kiện sức khỏe hoặc yêu cầu chủ thể còn sống ở một mốc xác định. BA phải nêu câu hỏi để nghiệp vụ quyết định, không tiếp tục chạy tự động chỉ vì đã có lịch áp dụng, nhưng cũng không tự đặt thêm một điều kiện mà hợp đồng không có.

Phải giữ đối xứng giữa tăng và giảm. Không được đòi đủ xác nhận để mở quyền lợi tăng nhưng lại cắt quyền lợi cũ ngay từ lúc khách mới gửi đề nghị giảm. Ngược lại, nếu căn cứ hợp lệ xác định mốc giảm/bỏ trước lúc sự kiện, việc hệ thống chậm ghi nhận không tự kéo dài bảo vệ. Hai chiều đều cần bằng chứng và cùng nguyên tắc lựa chọn căn cứ.

## 7. Quy trình hai luồng và các điểm giao bắt buộc

```mermaid
flowchart TD
    A["Nhận thông báo sự kiện"] --> B["Nhận diện hợp đồng, người và quyền lợi"]
    B --> C["Tìm yêu cầu thay đổi liên quan"]
    C --> D{"Có tác động đến hồ sơ này?"}
    D -- "Không" --> E["Tiếp tục quyền lợi, giữ tham chiếu đối chiếu"]
    D -- "Có hoặc chưa rõ" --> F["Lưu căn cứ và các mốc thời gian"]
    F --> G["Luồng quyền lợi: xác minh sự kiện và chi phí"]
    F --> H["Luồng sửa đổi: xác minh điều kiện và hiệu lực"]
    G --> I["Xác định phần đã có căn cứ, phần còn vướng"]
    H --> J["Kết luận phạm vi áp dụng có thẩm quyền"]
    I --> K{"Căn cứ giao cắt đã đủ?"}
    J --> K
    K -- "Chưa" --> L["Bổ sung có mục tiêu, giao người xử lý và lịch xem lại"]
    L --> F
    K -- "Đủ" --> M["Chọn phiên bản tại sự kiện"]
    M --> N["Kiểm tra khấu trừ, hồ sơ trùng và hạn mức dùng chung"]
    N --> O["Duyệt và chốt quyền sử dụng hạn mức"]
    O --> P["Chi trả, đối soát và thông báo đúng đối tượng"]
    E --> M
    P --> Q["Lưu kết luận và bàn giao nghĩa vụ còn mở"]
```

### 7.1. Luồng quyền lợi không chờ vô thời hạn luồng sửa đổi

Ngay khi tiếp nhận sự kiện, bộ phận quyền lợi vẫn có thể kiểm tra người được bảo hiểm, thu thập chứng từ, xác minh chi phí, tìm hồ sơ trùng và xem tình trạng phí theo căn cứ. Nếu một phần chưa phụ thuộc kết quả sửa đổi, cần đánh giá khả năng xử lý phần đó theo quy trình được phê duyệt. Không hứa chi một phần khi chưa có cơ sở cho việc tách chi, nhưng cũng không lấy sự tồn tại của yêu cầu khác làm lý do ngừng mọi việc.

Điểm tạm dừng phải bám **quyết định cụ thể**: chẳng hạn chưa thể xác định người nhận khoản tử vong, hoặc chưa thể xác định mức trần của phần tăng. Cần phân biệt việc chưa thể ra quyết định chi với việc vẫn có thể tiếp nhận và hoàn thiện bằng chứng. Thời hạn xử lý phải theo căn cứ áp dụng; một trạng thái nội bộ không tự tạo quyền kéo dài thời hạn.

### 7.2. Luồng sửa đổi không sửa kết quả để khớp sự kiện

Khi biết đã có sự kiện, nhân viên không được lùi ngày chấp thuận, ghi bổ sung chữ ký như đã có trước đó hoặc đổi ngày hiệu lực chỉ để làm kết quả có vẻ nhất quán. Nếu có căn cứ thật cho hiệu lực khác ngày ghi nhận, phải đi nhánh điều chỉnh có thẩm quyền, giữ cả bản gốc và bản kết luận mới.

Không xóa yêu cầu đang chờ chỉ vì nó chưa được áp dụng cho sự kiện này. Nó có thể còn giá trị cho tương lai nếu sản phẩm cho phép và các điều kiện vẫn thỏa. Nếu sự kiện làm yêu cầu không còn phù hợp hoặc làm hợp đồng chấm dứt theo căn cứ, phải xử lý rõ kết quả, tiền và thông báo, thay vì để yêu cầu treo mãi trong lịch tự động.

### 7.3. Điểm chốt chung trước quyết định

Gói giao cắt phải có ít nhất: mã hồ sơ quyền lợi, mã yêu cầu thay đổi, bản yêu cầu cuối hợp lệ, mốc sự kiện đã xác minh, căn cứ hiệu lực, quyền lợi bị tác động, kết luận chọn phiên bản và người phê duyệt. Nếu thông tin sự kiện thay đổi sau đó, cần xác định chính gói nào phải đánh giá lại, không chạy lại toàn bộ hợp đồng không phân biệt.

Một quyết định đã được lưu chưa đồng nghĩa các hệ thống sau đã nhận thành công. Quyền lợi, quản lý hợp đồng, thu phí và thanh toán cần có trạng thái bàn giao và đối soát riêng. Khi mất phản hồi, tra cứu kết quả bằng mã đã có trước khi tạo giao dịch mới.

## 8. Ví dụ hoàn chỉnh: nâng hạn mức đang chờ áp dụng và một lần nhập viện trước mốc

### 8.1. Dữ kiện và quy tắc giả lập

Toàn bộ tên, mã, số tiền và quy tắc dưới đây chỉ phục vụ học tập, không lấy từ điều khoản Manulife hoặc Sun Life. Các ngày giờ dùng cùng múi giờ Việt Nam. Không có tranh chấp về tính hợp lệ của phí hợp đồng nền, thẩm quyền yêu cầu hoặc danh tính; các điều kiện khác của quyền lợi đều thỏa, trừ những điểm được nêu riêng.

| Đối tượng | Dữ kiện của ca |
|---|---|
| Hợp đồng | `HD-309`, năm quyền lợi từ 01/01/2026 đến hết 31/12/2026 |
| Chủ thể | Bà An là bên mua; ông Bình là người được bảo hiểm; chị Chi là người thụ hưởng tử vong, không dùng chỉ định này để tự quyết định người nhận y tế |
| Quyền lợi đang xét | Y tế `YT`, hoàn chi phí đủ điều kiện; người nhận y tế được xác minh riêng theo hợp đồng |
| Phiên bản hiện hữu | `YT-V3`, hạn mức năm 120.000.000 đồng |
| Mức khấu trừ | 2.000.000 đồng một đợt điều trị đủ điều kiện, tính một lần cho cả đợt |
| Đồng chi trả | Khách chịu 20% sau khấu trừ; phần tính chi là 80% |
| Sử dụng trước ca | Đã chi 78.000.000 đồng trong cùng năm quyền lợi |
| Hồ sơ khác | `HS-0` đang giữ chỗ hợp lệ 8.000.000 đồng, là sự kiện khác của Bình và cùng hạn mức năm |
| Yêu cầu thay đổi | `YC-75` xin tăng hạn mức năm từ 120.000.000 lên 180.000.000 đồng |
| Kết quả sửa đổi | Có thẩm quyền chấp thuận 13/12; hiệu lực 00:00 ngày 15/12; điều kiện hiệu lực đã đủ |
| Quy tắc tăng giữa kỳ | Không đặt lại năm quyền lợi; dùng chung lịch sử sử dụng; không có thời gian chờ mới cho phần tăng trong ca này |
| Quy tắc sự kiện | Đợt nhập viện dùng phiên bản tại thời điểm nhập viện cho toàn bộ đợt và các chứng từ bổ sung của đợt đó |
| Trần cho sự kiện cũ | Tổng quyền lợi của đợt phát sinh trước mốc tăng vẫn chịu trần cũ; phần tăng không cấp thêm cho đợt cũ |
| Phần tiền sửa đổi | 900.000 đồng nhận trước, gắn `YC-75`; kết quả phân bổ phí được quản lý riêng và không quyết định ngày bảo vệ |

Quy tắc trần cũ của đợt cũ trong bảng là giả định đã được xác nhận cho sản phẩm học tập, không phải kết luận áp cho mọi trường hợp nâng hạn mức. Nếu một sản phẩm thực tế quy định khác, BA phải mô hình hóa đúng sản phẩm đó, thay vì sao chép con số 120 triệu từ ví dụ.

### 8.2. Dòng thời gian có cả ngày biết và ngày xảy ra

| Thời điểm | Điều gì xảy ra? | Cách ghi nhận cần giữ |
|---|---|---|
| 05/12, 10:00 | An lập đề nghị tăng | `requested_at`; chưa phải sự chấp thuận |
| 06/12, 09:00 | Doanh nghiệp nhận yêu cầu | `received_at`; còn thiếu một bằng chứng theo quy trình giả lập |
| 12/12, 11:00 | Nhận đủ hồ sơ và xác minh hoàn thành | `requirements_met_at`; không ghi đè ngày nhận 06/12 |
| 13/12, 15:00 | Chấp thuận tăng, xác định hiệu lực 15/12 | `accepted_at` và `effective_at` khác nhau |
| 14/12, 16:00 | Bình nhập viện đợt `DT-14` | Đây là mốc sự kiện của đợt theo quy tắc giả lập |
| 15/12, 00:00 | `YT-V4` bắt đầu áp dụng cho sự kiện mới | Không biến đợt 14/12 thành sự kiện mới |
| 15/12, 09:00 | Gia đình thông báo, mở `HS-14` | Ngày biết/thông báo không thay `event_at` |
| 16/12, 08:00 | Hệ thống quản lý hợp đồng hoàn tất ghi nhận V4 | `recorded_at`, muộn hơn hiệu lực có căn cứ |
| 16/12, 10:00 | Hồ sơ `HS-14` có 60.000.000 chi phí đủ điều kiện | Đánh giá theo V3 và số dư chung phù hợp |
| 16/12, 14:00 | Bổ sung 10.000.000 chi phí của cùng `DT-14` | Bổ sung vào hồ sơ gốc, không tạo đợt mới |
| 17/12 | `HS-0` được chi đủ 8.000.000 | Chuyển giữ chỗ thành đã chi một lần |
| 18/12, buổi sáng | Khoản duyệt của `HS-14` được chi, đối soát thành công | Không còn đồng thời là giữ chỗ và đã chi |
| 18/12, 18:00 | Bình có sự kiện y tế độc lập `SK-18`, được sản phẩm cho phép | Xét V4; không gộp thành đợt `DT-14` và cũng không tạo năm quyền lợi mới |

Tại lúc có thông báo ngày 15/12, `YC-75` vẫn hiện “đang xử lý” vì chưa xong ghi nhận kỹ thuật. Nếu lấy nhãn đó để bác mọi khả năng hiệu lực mới, hồ sơ sau 15/12 có thể bị xử lý sai. Nếu lấy màn hình mới nhất ngày 16/12 áp thẳng cho đợt nhập viện 14/12, hồ sơ cũ cũng sai. Cần cả thời điểm sự kiện lẫn căn cứ hiệu lực, không chọn một trong hai.

### 8.3. Quyết định cho đợt nhập viện ngày 14/12

Lần đánh giá đầu, chi phí đủ điều kiện là 60.000.000 đồng. Không có phần chi phí bị loại trừ khác trong dữ kiện. Các phép tính đều dùng đồng Việt Nam:

```text
Phần quyền lợi trước giới hạn năm:
(60.000.000 - 2.000.000) x 80% = 46.400.000

Sức chứa còn dùng được cho đợt cũ tại điểm chốt:
120.000.000 - 78.000.000 đã chi - 8.000.000 giữ chỗ = 34.000.000

Số được duyệt cho HS-14:
min(46.400.000, 34.000.000) = 34.000.000
```

Không dùng hạn mức 180.000.000 đồng chỉ vì người xử lý đang ở ngày 16/12. Không trừ khoản 900.000 đồng nộp trước cho yêu cầu tăng vào tiền quyền lợi, vì dữ kiện không cho phép bù trừ này. Một khoản phí và một khoản quyền lợi là hai nghĩa vụ khác nhau, cần căn cứ riêng nếu được bù trừ.

Chênh lệch giữa số theo công thức và số được duyệt là 12.400.000 đồng. Phần này phát sinh do giới hạn năm còn lại trong ca, không phải do mức khấu trừ tăng từ 2.000.000 thành 14.400.000 đồng. Thông báo phải trình bày đúng nguyên nhân để khách có thể kiểm tra.

### 8.4. Chứng từ bổ sung không tạo hạn mức lần hai

Chứng từ thêm lúc 14:00 ngày 16/12 thuộc cùng đợt `DT-14`. Tổng chi phí đủ điều kiện trở thành 70.000.000 đồng. Tính lũy kế cả đợt để tránh khấu trừ sai hoặc thanh toán trùng:

```text
Quyền lợi tính lại trước giới hạn năm:
(70.000.000 - 2.000.000) x 80% = 54.400.000

Tổng được duyệt lũy kế cho HS-14 vẫn tối đa: 34.000.000
Đã duyệt và đang giữ chỗ cho chính HS-14: 34.000.000
Phần được duyệt thêm lần bổ sung:                  0
```

Không lấy 10.000.000 đồng bổ sung trừ khấu trừ riêng thêm một lần. Không tính riêng 80% của chứng từ rồi tạo một hồ sơ mới dùng hạn mức V4. Số 34.000.000 đang giữ chỗ cho hồ sơ gốc phải được nhận diện là quyền đã cấp cho chính hồ sơ đó, không trừ lặp khi tính tổng quyền lũy kế rồi kết luận tổng quyền chỉ còn 0.

Kết quả là hồ sơ có giá trị chi phí và kết quả tính quyền lợi đã cập nhật, nhưng số thanh toán thêm bằng 0. Cần lưu lý do và thông báo, không xóa chứng từ bổ sung hoặc gọi nó là hồ sơ trùng chỉ vì không tạo tiền chi thêm. Hồ sơ có nội dung mới khác với một lần tải lại cùng hóa đơn.

### 8.5. Đối soát hạn mức và sự kiện mới sau mốc tăng

Đến sáng 18/12, hai khoản giữ chỗ đã được chi thành công: 8.000.000 của `HS-0` và 34.000.000 của `HS-14`. Hệ thống phải chuyển trạng thái sử dụng, không vừa cộng vào đã chi vừa để nguyên trong giữ chỗ.

| Mốc kiểm soát | Hạn mức tham chiếu | Đã chi | Giữ chỗ đang có hiệu lực | Phần còn dùng theo tham chiếu |
|---|---:|---:|---:|---:|
| Trước chốt `HS-14`, theo V3 cho đợt cũ | 120.000.000 | 78.000.000 | 8.000.000 | 34.000.000 |
| Sau chốt `HS-14`, trước chi, theo V3 | 120.000.000 | 78.000.000 | 42.000.000 | 0 |
| Sau khi hai hồ sơ được chi, theo trần cũ | 120.000.000 | 120.000.000 | 0 | 0 |
| Xét sự kiện mới sau 15/12, theo V4 | 180.000.000 | 120.000.000 | 0 | 60.000.000 |

Sự kiện độc lập `SK-18` có hồ sơ `HS-18`, chi phí đủ điều kiện 50.000.000 đồng. Dữ kiện xác nhận đây không phải hóa đơn mới của đợt `DT-14`, không phải hồ sơ nộp trùng và mọi điều kiện khác đều thỏa. Theo quy tắc của ca, mức khấu trừ của sự kiện độc lập này được áp dụng một lần:

```text
Quyền lợi trước giới hạn năm:
(50.000.000 - 2.000.000) x 80% = 38.400.000

Hạn mức V4 còn trước quyết định: 60.000.000
Duyệt cho HS-18: min(38.400.000, 60.000.000) = 38.400.000
Còn lại sau khi chốt: 60.000.000 - 38.400.000 = 21.600.000
```

Tổng sử dụng năm sau khi `HS-18` được chi là 158.400.000 đồng, không vượt hạn mức mới 180.000.000 đồng. Phần trước ngày nâng vẫn được kiểm soát theo quy tắc đợt cũ; phần mới không được xem là một năm độc lập có thêm 180.000.000 đồng. Khi có nhiều tầng giới hạn trong sản phẩm thực tế, từng tầng phải có quy tắc riêng về đối tượng, thời kỳ và cách xử lý thay đổi.

### 8.6. Ba quyết định thiết kế và lý do

1. **Lưu riêng hiệu lực nghiệp vụ và ngày ghi nhận.** Nhờ vậy có thể giải thích đúng cả hồ sơ 14/12 lẫn 18/12. Nếu chỉ giữ ngày cập nhật 16/12, hai hồ sơ có thể cùng bị chọn nhầm phiên bản theo hai hướng khác nhau.
2. **Gắn chứng từ vào đợt gốc và tính lũy kế.** Nhờ vậy khoản bổ sung 10 triệu không tạo khấu trừ mới hoặc quyền dùng hạn mức mới. Điều kiện này quan trọng hơn việc hai bản tải lên có cùng tên tệp hay không.
3. **Một sổ sử dụng hạn mức liên tục, có tham chiếu phiên bản.** Việc tăng 120 lên 180 chỉ thêm sức chứa theo quy tắc đã thỏa thuận, không xóa 78 triệu đã chi và không nhân đôi 8 triệu đang giữ chỗ. Đổi yêu cầu hay đổi người xử lý không tạo một nguồn hạn mức khác.

### 8.7. Ba ngoại lệ độc lập, không cộng dồn vào kết quả ca chính

- **Ngoại lệ A: giấy ra viện chứng minh nhập viện thực tế là 15/12 lúc 08:00.** Giữ bản khai 14/12 và bằng chứng sửa. Chuyển đánh giá lại theo căn cứ đã xác minh, có phê duyệt; với giả định của ca, sự kiện này thuộc V4. Không sửa âm thầm kết quả cũ. Phải tính lại cùng toàn bộ sử dụng liên quan trước khi phát hành quyết định thay thế, không chỉ đổi 120 thành 180 trong một ô.
- **Ngoại lệ B: `HS-0` bị rút hợp lệ trước khi chốt `HS-14`, chưa chi gì.** Giải phóng đúng 8.000.000 giữ chỗ, nên sức chứa trần cũ còn 42.000.000. Với tổng chi phí 70.000.000, phần theo công thức là 54.400.000, tổng duyệt cho `HS-14` là 42.000.000. Nếu đã duyệt 34.000.000 trước đó, có thể duyệt bổ sung 8.000.000 sau khi kiểm tra các điều kiện; không tính số này đồng thời với ca chính.
- **Ngoại lệ C: thông báo phần tăng đã hiệu lực ngày 15/12 được gửi lặp ba lần.** Cùng một quyết định và cùng phiên bản chỉ tạo một lần thay đổi sức chứa. Hạn mức không thành 240 hoặc 300 triệu. Các lần nhận được lưu để đối soát; không tạo ba yêu cầu tăng và không tự tạo ba khoản thu phí.

## 9. Tiền nhận trước, sự kiện mới và hồ sơ chưa đủ điều kiện

Một giao dịch tiền có thể đến trước hồ sơ, trước kết quả thẩm định hoặc trước ngày hiệu lực. BA phải trả lời được tiền đó thuộc nghĩa vụ nào, đang chờ điều kiện gì, có được phân bổ chưa và cần làm gì nếu yêu cầu bị từ chối, khách rút hoặc phương án được chấp nhận khác với đề nghị ban đầu.

| Tình trạng tiền/yêu cầu | Cách mô tả đúng | Kiểm soát cần có |
|---|---|---|
| Đã nhận tiền, đang thẩm định phần tăng | Đã nhận khoản chờ theo yêu cầu, chưa xác nhận phạm vi tăng | Không gửi thông báo “đã được bảo hiểm mức mới” |
| Phần tăng được chấp thuận nhưng chờ hiệu lực | Phí và thời điểm áp dụng là hai kết quả riêng | Giữ căn cứ hiệu lực, lịch áp dụng và phân bổ tiền |
| Chấp thuận phương án khác | Cần sự đồng ý và khoản phí theo phương án tương ứng nếu quy định | Không dùng tiền nhận cho đề nghị cũ để tự chấp nhận phương án mới |
| Yêu cầu không được tiếp tục | Tiền cần đối soát và xử lý theo căn cứ | Tách quyền được hoàn, lệnh hoàn và hoàn đã thành công |
| Mất phản hồi phân bổ hoặc hoàn | Chưa rõ kết quả của giao dịch đã gửi | Tra cứu trước, không thu hoặc trả thêm lần nữa |

Trong ca chính, 900.000 đồng không quyết định quyền lợi đợt nhập viện 14/12. Nếu có nhầm phân bổ khoản này, cần sửa đúng luồng tiền theo thẩm quyền; việc sửa một giao dịch không làm biến đổi ngày nhập viện. Ngược lại, không nên giữ tiền vô thời hạn chỉ vì hồ sơ quyền lợi tồn tại nếu căn cứ không yêu cầu như vậy.

Khi sự kiện mới có thể làm ảnh hưởng kết quả thẩm định còn mở, thông tin phải được chuyển đến người có thẩm quyền. Cần lưu thời điểm phát sinh và thời điểm biết, không đánh đồng việc doanh nghiệp biết muộn với việc khách chắc chắn che giấu. Đánh giá nghĩa vụ cung cấp thông tin, tác động điều khoản và quyền lợi cần bằng chứng riêng, không dựa vào suy đoán của một quy tắc tự động.

Nếu yêu cầu đã đủ căn cứ hiệu lực nhưng áp dụng kỹ thuật chậm, không dùng việc chưa hạch toán tiền trên một màn hình làm lý do duy nhất phủ nhận quyền lợi. Phải xác minh điều kiện thực sự: nghĩa vụ nào cần thanh toán, đã hoàn thành theo phương thức nào và quy tắc sản phẩm liên hệ việc đó với hiệu lực ra sao. Có sản phẩm, loại thay đổi hoặc cấu phần mà quan hệ này khác nhau.

## 10. Các giao cắt khó cần mô hình hóa riêng

### 10.1. Đổi người thụ hưởng còn xử lý khi có sự kiện tử vong

Phải xác định yêu cầu nào là yêu cầu cuối hợp lệ, có đủ đồng ý và căn cứ áp dụng nào. Không chuyển tiền cho người đang hiển thị mới nhất chỉ vì bản ghi đó được cập nhật sau khi nhận hồ sơ tử vong. Cũng không suy rằng việc nhân viên chưa hoàn tất một tác vụ hành chính tự phủ nhận mọi hiệu lực có căn cứ. Nếu có tranh chấp, cần đường xử lý đúng thẩm quyền, không để BA tự phân xử quyền dân sự.

Trước khi xử lý người nhận, vẫn có thể cần xác định phạm vi trách nhiệm và số tiền quyền lợi. Việc có thể tách các phần xử lý hoặc chi trả đến đâu phải theo căn cứ và quy trình được duyệt. Người có quyền được hưởng, người nhận thay và chủ tài khoản nhận tiền không phải ba tên gọi có thể đổi qua lại.

### 10.2. Yêu cầu giảm hoặc chấm dứt được ghi nhận sau sự kiện

Một loại yêu cầu có thể lấy mốc theo bằng chứng nhận đủ hồ sơ hợp lệ hoặc một mốc khác đã thỏa thuận. Vì thế, không được áp quy tắc chung “chưa đóng tác vụ thì bản cũ chắc chắn còn hiệu lực”. Phải đưa căn cứ của đúng loại yêu cầu vào kết luận, chỉ rõ liệu đủ điều kiện có thật sự tồn tại ở mốc được dẫn hay không.

Ví dụ giả lập độc lập: điều khoản của sản phẩm X quy định sau khi yêu cầu chấm dứt được chấp thuận, mốc chấm dứt là ngày nhận đủ yêu cầu hợp lệ. Đã xác minh nhận đủ ngày 10, sự kiện ngày 11, quyết định ngày 12. Không thể chỉ lấy ngày quyết định 12 để kết luận sự kiện ngày 11 luôn được bảo vệ. Nhánh này cần áp đúng điều khoản và xem toàn bộ căn cứ liên quan, không dùng cho ca y tế chính hay sản phẩm khác.

### 10.3. Khôi phục còn chờ và phần bảo vệ đã mất hiệu lực

Trước hết phải chứng minh tình trạng mất hiệu lực, thời kỳ liên quan và điều kiện khôi phục của hợp đồng. Không lấy quy trình xử lý phần tăng trên một hợp đồng đang hiệu lực áp sang khôi phục. Tiền quá hạn nhận được không tự có cùng ý nghĩa với xác nhận bảo vệ lại, trừ khi căn cứ áp dụng quy định như vậy.

Một phần bổ trợ còn hiệu lực độc lập hay chấm dứt theo hợp đồng chính cũng phải được xác minh theo sản phẩm. Không tự đặt rằng tất cả cấu phần luôn đi cùng nhau. Khi phạm vi bảo vệ bị gián đoạn, ghi rõ khoảng thời gian; không dùng một trường “active” hiện tại để xóa khoảng trống trong lịch sử.

### 10.4. Thay đổi thực tế về rủi ro nhưng yêu cầu khai báo đến sau

Cần tách ngày nghề nghiệp, địa điểm hoặc mục đích sử dụng thay đổi trong thực tế khỏi ngày khách thông báo và ngày doanh nghiệp ghi nhận. Bằng chứng sự kiện có thể cho thấy yếu tố rủi ro khác với dữ liệu màn hình. Đó là lý do phải đánh giá nghĩa vụ và điều khoản tương ứng, không tự coi màn hình cũ là chứng cứ tuyệt đối.

Không tự suy rằng mọi khác biệt đều dẫn đến từ chối hoặc giảm quyền lợi. Phải có căn cứ, thẩm quyền và diễn giải được tác động. Một thay đổi thông tin liên hệ thuần túy không được tự biến thành thay đổi địa điểm rủi ro được bảo hiểm.

## 11. Bổ sung, trùng và nhiều hồ sơ cùng sử dụng một giới hạn

Ba câu hỏi cần hỏi trước khi cấp thêm quyền sử dụng hạn mức:

1. Đây có phải **cùng một chứng từ** được gửi lại hay không?
2. Đây có phải **chứng từ mới của cùng sự kiện** hay không?
3. Đây có phải **sự kiện độc lập**, nhưng dùng chung một hoặc nhiều giới hạn với các hồ sơ khác hay không?

Trả lời câu thứ ba là “độc lập” không có nghĩa hồ sơ có giới hạn riêng. Cùng người, cùng quyền lợi, cùng năm hoặc cùng nhóm quyền lợi có thể dẫn đến một sổ sử dụng chung theo quy tắc sản phẩm. Ngược lại, cùng bên mua nhưng khác người được bảo hiểm không tự động dùng chung một hạn mức nếu hợp đồng không quy định.

### 11.1. Tính lũy kế và tách tổng quyền khỏi số trả thêm

```text
Tổng quyền lũy kế của hồ sơ gốc
= kết quả tính lại trên toàn bộ chứng từ hợp lệ của cùng phạm vi
  sau khi áp khấu trừ, đồng chi trả và các giới hạn tương ứng

Số có thể duyệt thêm
= max(0, tổng quyền lũy kế được phép - phần đã duyệt còn hiệu lực của hồ sơ)
```

Công thức trên là mô hình kiểm soát, không phải một công thức quyền lợi phổ quát. Nếu có khoản điều chỉnh giảm, tổng quyền mới có thể thấp hơn phần đã duyệt. Không được chỉ ép số trả thêm về 0 rồi bỏ qua chênh lệch cần xử lý; phải mở luồng điều chỉnh có căn cứ. Nếu tiền đã chi, xử lý thu hồi hoặc bù trừ cần thẩm quyền, không tự trích tài khoản khách.

### 11.2. Giữ chỗ là quyền sử dụng, không phải tiền đã chi

Trước điểm chốt, hai nhân viên cùng nhìn số dư 20 triệu có thể cùng dự định duyệt 15 triệu. Nếu chỉ kiểm tra lúc mở màn hình, tổng hai quyết định thành 30 triệu. Cần kiểm tra lại tại điểm cấp quyền sử dụng và chặn cùng dùng một phần sức chứa. Cơ chế kỹ thuật cụ thể tùy hệ thống; yêu cầu nghiệp vụ là chỉ những quyết định hợp lệ, không trùng, mới cùng chiếm hạn mức.

Khi giữ chỗ chuyển sang đã chi, tổng sử dụng không tăng thêm một lần nữa. Khi hồ sơ bị rút hoặc quyết định bị hủy đúng thẩm quyền, chỉ giải phóng phần giữ chỗ thực sự còn tồn tại, không giải phóng khoản đã chi như thể tiền chưa rời doanh nghiệp. Việc có một bản tin “hủy” không đủ nếu hệ thống chi đã hoàn tất thanh toán.

### 11.3. Thay đổi phiên bản không tạo một người hoặc một năm mới

Sửa mã giấy tờ của Bình, đổi bên mua An sang người khác hay tăng hạn mức giữa kỳ không tự đặt lại lịch sử của Bình. Cần giữ khóa chủ thể nghiệp vụ ổn định cùng lịch sử ánh xạ được kiểm chứng. Nếu phải hợp nhất hai bản ghi cùng người, phải đối soát các hồ sơ và sử dụng liên quan trước khi cho phép duyệt mới.

Một số sản phẩm có cả giới hạn theo đợt, theo năm, theo bệnh và nhóm quyền lợi. Chọn đúng phiên bản cho một tầng không có nghĩa đã hoàn thành tất cả tầng. Mỗi tầng phải chỉ rõ phạm vi cộng dồn, quy tắc thay đổi và cách giải thích số dư. Không dựng một công thức chung bằng cách lấy số nhỏ nhất của những giới hạn không cùng bản chất.

## 12. Gói bàn giao và thông báo có thể giải thích

Một hồ sơ giao cắt chỉ được coi là đã bàn giao khi bên nhận biết **đang cần quyết định gì** và có thể truy hồi căn cứ. Gửi một tệp Excel ghi “vướng thay đổi” cho nhiều phòng không tạo ra trách nhiệm rõ ràng.

| Nội dung bàn giao | Giá trị minh họa từ ca chính | Vì sao cần |
|---|---|---|
| Phạm vi | `HD-309`, Bình, `YT`, đợt `DT-14` | Chặn dùng quyết định cho nhầm người/quyền lợi |
| Liên kết | `YC-75` ↔ `HS-14`, không thay mã hồ sơ gốc | Tìm lịch sử bổ sung và chống trùng |
| Sự kiện | Nhập viện 14/12/2026 lúc 16:00, nguồn chứng từ xác minh | Chọn đúng phiên bản |
| Thay đổi | Được chấp thuận 13/12, hiệu lực 15/12, ghi nhận 16/12 | Giải thích trạng thái hàng chờ |
| Căn cứ | Quy tắc giả lập V3/V4 và điều kiện đã xác nhận | Không suy từ nhãn màn hình |
| Kết luận | Đợt `DT-14` dùng V3, bổ sung vẫn cùng đợt | Không áp phần tăng cho sự kiện cũ |
| Hạn mức | Đã chi 78 triệu, `HS-0` giữ 8 triệu trước điểm chốt | Tái lập được 34 triệu được duyệt |
| Tiền | 900.000 chờ/phân bổ phí sửa đổi được theo dõi riêng | Không bù trừ hoặc mở quyền lợi tùy ý |
| Điều còn mở | Đối soát chi, thông báo và lịch áp dụng cho sự kiện mới | Không đóng cả công việc khi mới xong một quyết định |
| Trách nhiệm | Người phê duyệt kết luận, người nhận bàn giao và thời điểm | Tránh hồ sơ treo không có chủ |

Thông báo cho khách cần phân biệt **yêu cầu đã nhận**, **đã được chấp thuận**, **bắt đầu áp dụng từ mốc nào**, **quyền lợi đang xem xét** và **khoản tiền đã chi**. Không đặt một dòng “hợp đồng đã cập nhật thành công” vào thông báo quyền lợi rồi để khách tự suy mức mới áp dụng cho đợt cũ.

Thông báo giả lập cho ca chính có thể diễn đạt: “Đề nghị tăng hạn mức đã được chấp thuận với mốc áp dụng 15/12/2026. Đợt nhập viện bắt đầu 14/12/2026 được xem xét theo điều kiện của đợt tại mốc nhập viện. Kết quả tính lũy kế và giới hạn còn dùng được cho đợt này được trình bày kèm theo.” Sau đó phải nêu rõ các số tiền, lý do giới hạn và kênh phản hồi đã được doanh nghiệp xác nhận, không tự bịa số điện thoại hoặc thời hạn cam kết.

Không gửi chi tiết y tế cho người thụ hưởng tử vong chỉ vì họ có tên trên hợp đồng. Không gửi toàn bộ lịch sử đổi người thụ hưởng cho một đại lý chỉ đang hỗ trợ thu phí. Người nhận thông báo và mức chi tiết cần theo vai trò, phạm vi cho phép và nhiệm vụ cụ thể.

## 13. Tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây là yêu cầu cho sản phẩm giả lập, cần điều chỉnh theo căn cứ thực tế trước khi dùng trong đặc tả triển khai.

**AC1 — Phân biệt hàng chờ với hiệu lực**

- Given: một yêu cầu đã chấp thuận, hiệu lực 15/12, ghi nhận kỹ thuật 16/12.
- When: xem hồ sơ của sự kiện 14/12 và sự kiện mới 18/12.
- Then: hệ thống truy hồi căn cứ cho từng mốc; không quyết định chung theo nhãn “đang xử lý” hoặc bản mới nhất.

**AC2 — Bổ sung không sửa ngày nhận ban đầu**

- Given: nhận yêu cầu 06/12, đủ hồ sơ ngày 12/12.
- When: nhập kết quả kiểm tra hồ sơ.
- Then: giữ cả hai mốc với bằng chứng; chỉ dùng mốc được điều khoản của loại yêu cầu quy định để xác định tác động.

**AC3 — Định nghĩa đúng sự kiện**

- Given: quy tắc của `YT` lấy lần nhập viện làm căn cứ phiên bản cho cả đợt.
- When: chi phí phẫu thuật trong đợt có ngày sau mốc tăng.
- Then: không tự tách phần chi phí ấy sang phiên bản mới; có thể truy hồi quy tắc đã dùng.

**AC4 — Đã nhận tiền chưa phải mở quyền lợi**

- Given: tiền sửa đổi đã nhận nhưng phần tăng chưa đủ điều kiện hiệu lực.
- When: phát sinh thông báo sự kiện.
- Then: luồng tiền vẫn được đối soát nhưng không tự biến thành bằng chứng nhận bảo hiểm phần tăng.

**AC5 — Đợt cũ trong ca chính**

- Given: chi phí đủ điều kiện 60 triệu, khấu trừ 2 triệu, tỷ lệ chi 80%, sức chứa 34 triệu.
- When: chốt lần đầu `HS-14`.
- Then: kết quả trước giới hạn là 46,4 triệu và số duyệt là 34 triệu; lý do giới hạn không được ghi nhầm thành khấu trừ.

**AC6 — Bổ sung vào đợt gốc**

- Given: bổ sung 10 triệu của cùng đợt, đã duyệt 34 triệu và trần cũ không đổi.
- When: tính lại lũy kế.
- Then: chi phí là 70 triệu, kết quả trước giới hạn 54,4 triệu, tổng duyệt vẫn 34 triệu, số thêm 0; không tạo giữ chỗ mới.

**AC7 — Giải phóng giữ chỗ có căn cứ**

- Given: nhánh độc lập `HS-0` rút hợp lệ trước điểm chốt, chưa được chi.
- When: giải phóng 8 triệu và tính lại `HS-14` với tổng chi phí 70 triệu.
- Then: sức chứa trần cũ là 42 triệu; ghi nhận số bổ sung tối đa 8 triệu nếu trước đó đã duyệt 34 triệu và không có thay đổi khác.

**AC8 — Hạn mức năm liên tục**

- Given: V4 là 180 triệu, sử dụng lũy kế đã chi 120 triệu, không còn giữ chỗ.
- When: xét sự kiện mới có quyền lợi trước giới hạn 38,4 triệu.
- Then: duyệt 38,4 triệu và còn 21,6 triệu; không cấp thêm một quỹ 180 triệu độc lập.

**AC9 — Thông báo lặp không tăng trách nhiệm lặp**

- Given: nhận ba bản tin cùng quyết định hiệu lực V4.
- When: áp dụng và đối soát các bản tin.
- Then: chỉ một phiên bản có tác động tương ứng, không tăng hạn mức ba lần, không tạo ba khoản phí.

**AC10 — Xác minh phần thời gian chưa rõ**

- Given: chứng từ chỉ xác định sự kiện nằm trong khoảng có thể trước hoặc sau ranh giới hiệu lực.
- When: đánh giá giao cắt.
- Then: không tự gán 00:00; ghi bằng chứng cần bổ sung, người xử lý, phần quyết định bị ảnh hưởng và phần việc vẫn tiếp tục.

**AC11 — Điều khoản mốc đặc thù**

- Given: loại chấm dứt X có mốc theo hồ sơ hợp lệ sau chấp thuận như ví dụ độc lập.
- When: sự kiện nằm giữa ngày nhận đủ và ngày quyết định.
- Then: truy hồi điều khoản X và kết luận có thẩm quyền; không áp mặc định “ngày duyệt là ngày hiệu lực” của loại khác.

**AC12 — Hai hồ sơ cạnh tranh cùng hạn mức**

- Given: sức chứa còn 20 triệu, hai hồ sơ độc lập cùng dự định duyệt 15 triệu.
- When: cả hai đi tới điểm chốt.
- Then: kiểm tra lại quyền sử dụng; tổng quyền được cấp không vượt 20 triệu theo quy tắc phân xử đã duyệt, không cùng xác nhận 30 triệu.

**AC13 — Bằng chứng mới không xóa quyết định cũ**

- Given: đã có kết luận và sau đó nhận bằng chứng hợp lệ làm thay đổi mốc sự kiện.
- When: đánh giá lại.
- Then: lưu kết luận thay thế, lý do, thẩm quyền và tác động tiền; không ghi đè lịch sử hoặc tự tạo lệnh thu hồi.

**AC14 — Phạm vi truy cập và người nhận**

- Given: bên mua, người được bảo hiểm và người thụ hưởng là ba người khác nhau.
- When: bàn giao và thông báo kết quả.
- Then: chỉ gửi đúng thông tin cho người được quyền nhận; người thụ hưởng tử vong không tự trở thành người nhận mọi dữ liệu y tế hoặc tiền hoàn phí.

## 14. Lỗi thường gặp và cách sửa

| Lỗi phân tích hoặc xử lý | Hậu quả cụ thể | Cách sửa cần đặc tả |
|---|---|---|
| Lấy trạng thái “đang xử lý” làm bằng chứng chưa có hiệu lực cho mọi loại | Bác quyền lợi có căn cứ hiệu lực nhưng ghi nhận muộn | Tách trạng thái công việc, điều kiện và hiệu lực; có nhánh xác minh ngoại lệ |
| Lấy bản hợp đồng mới nhất để xét mọi hồ sơ | Áp phần tăng cho sự kiện cũ hoặc cắt quyền lợi đã phát sinh | Chọn phiên bản theo định nghĩa sự kiện và lịch sử hiệu lực |
| Lấy ngày nộp hồ sơ quyền lợi làm ngày sự kiện | Hồ sơ đến muộn được chuyển nhầm sang điều kiện mới | Lưu riêng ngày xảy ra, biết, thông báo và nhận hồ sơ |
| Gán giờ 00:00 khi chứng từ chỉ có ngày | Tạo độ chính xác giả tại ranh giới | Giữ mức độ chính xác, xác minh nếu điều đó làm đổi kết quả |
| Coi đã nhận tiền là đã nhận bảo hiểm phần tăng | Mở trách nhiệm chưa được chấp thuận hoặc chưa đủ điều kiện | Nối tiền với nghĩa vụ, nhưng quyết định hiệu lực theo căn cứ riêng |
| Chạy tiếp lịch áp dụng sau sự kiện mà không kiểm tra điều kiện còn liên quan | Áp sửa đổi không còn phù hợp với tình trạng hợp đồng | Đánh giá tác động theo sản phẩm và thẩm quyền, không tự thêm điều kiện |
| Dừng toàn bộ quyền lợi vì có một yêu cầu đổi liên hệ | Tạo chậm trễ không liên quan trách nhiệm | Kiểm tra quan hệ tác động, xử lý phần độc lập theo quy trình được duyệt |
| Lùi ngày chấp thuận để khớp mong muốn | Mất tính tin cậy của lịch sử và căn cứ quyết định | Giữ bản gốc; điều chỉnh có bằng chứng và người phê duyệt |
| Tạo hồ sơ mới cho hóa đơn bổ sung cùng đợt | Khấu trừ lặp, dùng hạn mức sai phiên bản hoặc trả trùng | Liên kết đợt gốc, tính lũy kế và số thêm |
| Đặt lại hạn mức khi tăng giữa kỳ hoặc đổi giấy tờ | Chi vượt vì lịch sử sử dụng biến mất | Giữ sổ liên tục và ánh xạ chủ thể, tầng giới hạn theo sản phẩm |
| Vừa giữ chỗ vừa cộng khoản đã chi cho cùng quyết định | Số dư bị giảm hai lần và từ chối nhầm hồ sơ sau | Chuyển trạng thái sử dụng một lần, đối soát bằng mã quyết định |
| Áp quy tắc tăng cho giảm, chấm dứt hoặc khôi phục | Chọn sai mốc trách nhiệm theo hai hướng | Phân loại nghiệp vụ trước, tra căn cứ riêng cho từng loại |
| Nhìn nhận thông tin đến muộn là bằng chứng gian dối | Đưa ra kết luận không có cơ sở và xử lý sai khách hàng | Tách thời điểm xảy ra, thời điểm biết và nghĩa vụ cần chứng minh |
| Gửi cả hồ sơ y tế cho mọi người đứng tên hợp đồng | Lộ thông tin không cần thiết, sai vai trò | Gói bàn giao tối thiểu, quyền xem và người nhận được kiểm tra riêng |

## 15. Bài thực hành

Mỗi bài dưới đây là tình huống độc lập. Không mang số dư, điều kiện hoặc kết quả của bài khác vào nếu đề không yêu cầu. Các quy tắc là giả lập và dữ kiện đã nêu được coi là đã xác minh, trừ những phần đề chỉ rõ còn thiếu.

### Bài 1 — Đã chấp thuận nhưng chưa tới mốc áp dụng

Hợp đồng `BT-01` đang bảo hiểm tử vong với số tiền 800.000.000 đồng. Yêu cầu tăng lên 1.200.000.000 được chấp thuận vô điều kiện ngày 08/12, hiệu lực 00:00 ngày 12/12; ngày nhập hệ thống là 13/12. Người được bảo hiểm tử vong ngày 11/12 lúc 22:00. Quy tắc của bài lấy thời điểm tử vong, không có cơ chế bảo vệ trước mốc cho phần tăng. Không có khoản nợ, tạm ứng hoặc yếu tố làm đổi số tiền; các điều kiện khác đều thỏa. Hồ sơ quyền lợi đến ngày 15/12.

Hãy xác định phiên bản, số tiền theo dữ kiện và hai mốc không được dùng thay thời điểm sự kiện. Có được trả 400 triệu tăng thêm chỉ vì quyết định chi trả diễn ra sau ngày 12/12 không?

<details>
<summary>Đáp án và giải thích bài 1</summary>

Sự kiện là 22:00 ngày 11/12, trước 00:00 ngày 12/12, nên áp mức cũ 800.000.000 đồng theo giả định của bài. Phần tăng 400.000.000 đồng chưa áp dụng cho sự kiện này. Không dùng ngày nhập hệ thống 13/12 hoặc ngày nhận hồ sơ 15/12 thay cho ngày tử vong; ngày quyết định chi trả sau đó cũng không làm thay đổi thứ tự thời gian.

Cần lưu chấp thuận và hiệu lực riêng, nối yêu cầu tăng với hồ sơ quyền lợi và xử lý trạng thái tương lai của yêu cầu theo căn cứ hợp đồng. Không tự kết luận trong hệ thống rằng người đã mất tiếp tục có một phần tăng chờ áp dụng; nhưng việc cập nhật đó không làm xóa bảo vệ cũ đã dùng để giải quyết sự kiện.

</details>

### Bài 2 — Hiệu lực có căn cứ nhưng ghi nhận muộn

Quyền lợi giả lập `BT-02` được nâng hạn mức từ 100.000.000 lên 150.000.000 đồng. Đã có chấp thuận đúng thẩm quyền, mọi điều kiện đủ và hiệu lực 00:00 ngày 10/12; hệ thống chỉ cập nhật ngày 12/12 vì lỗi hàng đợi. Sự kiện độc lập xảy ra ngày 11/12. Lịch sử dùng chung trong cùng năm là 80.000.000 đã chi và 10.000.000 đang giữ chỗ cho hồ sơ khác. Theo đúng các điều kiện chi phí, khấu trừ và đồng chi trả của bài, số quyền lợi trước hạn mức của hồ sơ mới đã được tính hợp lệ là 50.000.000 đồng. Không có giao dịch khác.

Tính số có thể duyệt cho hồ sơ mới và phần còn lại sau khi chốt. Nêu điều phải kiểm chứng trước khi bỏ qua trạng thái màn hình cũ, và cách tránh cộng hai lần khoản 10 triệu.

<details>
<summary>Đáp án và giải thích bài 2</summary>

Phải kiểm chứng văn bản chấp thuận, phạm vi quyền lợi, điều kiện đã đủ và mốc hiệu lực 10/12, đồng thời xác nhận ngày sự kiện là 11/12. Theo dữ kiện đã cho, bản mới áp dụng; ngày cập nhật 12/12 không tự lùi hiệu lực đến ngày 12.

Sức chứa còn: 150.000.000 − 80.000.000 − 10.000.000 = 60.000.000 đồng. Duyệt min(50.000.000, 60.000.000) = 50.000.000 đồng. Còn 10.000.000 đồng sau khi chốt hồ sơ mới, khi khoản giữ chỗ cũ vẫn tồn tại. Không cấp lại 150 triệu độc lập với lịch sử. Khi khoản giữ chỗ cũ được chi, chuyển 10 triệu từ giữ chỗ sang đã chi, không cộng cả hai trạng thái vào tổng sử dụng.

</details>

### Bài 3 — Chứng từ bổ sung sau ngày tăng

Đợt điều trị `DT-B3` bắt đầu trước ngày nâng hạn mức. Quy tắc giả lập xác định toàn bộ đợt theo bản cũ. Bản cũ có hạn mức năm 90.000.000 đồng; trước đợt đã chi 55.000.000, không có giữ chỗ của hồ sơ khác. Khấu trừ 1.000.000 một đợt và tỷ lệ chi 80% sau khấu trừ. Đã nhận chi phí đủ điều kiện 30.000.000, duyệt và chi theo công thức 23.200.000. Sau ngày nâng hạn mức lên 140.000.000, khách bổ sung 20.000.000 chi phí đủ điều kiện của chính đợt này. Không có biến động nào khác.

Tính quyền lợi trước giới hạn lũy kế, tổng được chi tối đa cho đợt và số chi thêm. Giải thích vì sao không lấy hạn mức 140 triệu và vì sao không trừ thêm khấu trừ trên riêng chứng từ 20 triệu.

<details>
<summary>Đáp án và giải thích bài 3</summary>

Tổng chi phí hợp lệ của đợt là 50.000.000 đồng. Quyền lợi trước giới hạn: (50.000.000 − 1.000.000) × 80% = 39.200.000 đồng. Trần còn dành cho cả đợt theo bản cũ: 90.000.000 − 55.000.000 = 35.000.000 đồng. Tổng chi tối đa của đợt là 35.000.000; đã chi 23.200.000 nên số có thể chi thêm là 11.800.000 đồng.

Khoản đã chi 23,2 triệu là của chính đợt đang tính lũy kế, nên không trừ nó một lần nữa khi xác định trần cho cả đợt rồi lại trừ lần hai để tính số thêm. Chứng từ bổ sung không tạo sự kiện mới theo giả định. Khấu trừ chỉ một lần cho cả đợt, và ngày nộp bổ sung không thay ngày bắt đầu đợt. Hạn mức mới 140 triệu không cấp thêm cho đợt cũ theo quy tắc đã cho.

</details>

### Bài 4 — Mốc theo hồ sơ hợp lệ, không theo ngày bấm hoàn tất

Sản phẩm giả lập `BT-04` có quy tắc: sau khi yêu cầu chấm dứt bổ trợ được chấp thuận, ngày chấm dứt là ngày doanh nghiệp nhận đủ yêu cầu hợp lệ. Hệ thống nhận một bản thiếu chữ ký ngày 04/12; chữ ký hợp lệ được bổ sung và hồ sơ đủ ngày 07/12. Thẩm quyền chấp thuận ngày 09/12, tác vụ kỹ thuật đóng ngày 10/12. Sự kiện của bổ trợ xảy ra ngày 08/12. Không có căn cứ khác làm thay đổi kết quả thời gian.

Mốc chấm dứt nào cần được xem xét theo quy tắc của bài? Có thể khẳng định bổ trợ còn hiệu lực tới ngày 10/12 vì tác vụ chưa đóng hay không? Nếu thời điểm nhận đủ ngày 07/12 bị tranh chấp, cần làm gì thay vì sửa lùi ngày tùy ý?

<details>
<summary>Đáp án và giải thích bài 4</summary>

Theo quy tắc giả lập và việc đã được chấp thuận, mốc chấm dứt cần áp dụng là ngày nhận đủ yêu cầu hợp lệ 07/12, không phải bản thiếu chữ ký 04/12, ngày chấp thuận 09/12 hoặc ngày đóng tác vụ 10/12. Sự kiện 08/12 nằm sau mốc chấm dứt theo dữ kiện; không có cơ sở từ việc hàng chờ còn mở để khẳng định bổ trợ vẫn bảo vệ tới ngày 10.

Kết luận trách nhiệm phải được thực hiện theo toàn bộ điều kiện và thẩm quyền, không chỉ dựa một trạng thái. Nếu ngày nhận đủ bị tranh chấp, giữ bản gốc, kiểm tra chứng từ/chữ ký và nhật ký tiếp nhận, ghi phạm vi chưa rõ và người xử lý. Không tự lùi ngày cho phù hợp mong muốn; phần hồ sơ quyền lợi và công việc không phụ thuộc tranh chấp vẫn tiếp tục theo quy trình.

</details>

### Bài 5 — Bằng chứng mới và hai hồ sơ dùng chung sức chứa

Quyền lợi `BT-05` dùng hạn mức năm chung, còn 20.000.000 đồng có thể cấp tại điểm chốt. Hai hồ sơ độc lập `A` và `B` cùng đề nghị 15.000.000. Quy tắc phân xử giả lập đã được phê duyệt: cấp theo thứ tự cam kết hợp lệ; có thể duyệt một phần vì thiếu sức chứa. `A` chốt trước và được cấp 15.000.000; `B` chốt sau. Sau đó một bằng chứng mới hợp lệ cho thấy mốc sự kiện của `A` khác bản khai ban đầu và có thể đổi phiên bản áp dụng; chưa có kết luận thay thế, chưa trả tiền cho A.

Tại lúc B chốt lần đầu, số tối đa là bao nhiêu? Có được tự giải phóng 15 triệu của A ngay khi nhận bằng chứng để cấp B đủ 15 triệu không? Nêu các bước đối với A và cách xử lý lại B nếu sau đó phần giữ chỗ của A thật sự được giải phóng đúng thẩm quyền.

<details>
<summary>Đáp án và giải thích bài 5</summary>

Ở điểm chốt lần đầu, B chỉ còn tối đa 5.000.000 đồng vì A đã được cấp hợp lệ 15.000.000 và tổng sức chứa là 20.000.000. Không thể cùng xác nhận cả hai hồ sơ 15 triệu. Phải lưu phần B chưa được cấp và lý do theo quy tắc giả lập.

Bằng chứng mới chưa phải quyết định hủy quyền đã cấp cho A. Cần xác minh sự kiện, chọn lại căn cứ nếu cần, phê duyệt kết luận thay thế và xác nhận đúng số giữ chỗ được giải phóng; không sửa lịch sử. Nếu sau đó thực sự giải phóng toàn bộ 15 triệu của A, B có thể được xem xét cấp thêm tối đa 10 triệu để đạt tổng đề nghị 15 triệu, sau khi kiểm tra lại các hồ sơ khác và các điều kiện tại điểm chốt mới. Không tự động cấp lại 15 triệu bổ sung cho B vì B đã có 5 triệu, cũng không giữ đồng thời quyền cũ của A và cấp phần đó lần hai.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao “đang xử lý” không đủ để kết luận một thay đổi đã hoặc chưa tác động đến sự kiện?
2. Ngày sự kiện, ngày biết sự kiện, ngày nhận hồ sơ và ngày ghi nhận hệ thống khác nhau ở đâu?
3. Cần những bằng chứng nào để sử dụng hiệu lực khác với ngày cập nhật kỹ thuật?
4. Vì sao tiền nhận trước cho phần tăng không tự quyết định quyền lợi của một đợt điều trị?
5. Khi hóa đơn mới thuộc cùng đợt cũ, phải tính lại như thế nào để tránh khấu trừ và hạn mức sai?
6. Tăng hạn mức giữa kỳ có làm mất các khoản đã chi và giữ chỗ của năm hiện tại không?
7. Khi bằng chứng mới làm đổi mốc sự kiện, vì sao không được xóa kết luận cũ hoặc giải phóng giữ chỗ ngay?
8. Một yêu cầu đổi người thụ hưởng tử vong đang có tranh chấp có đương nhiên làm dừng toàn bộ quyền lợi y tế của cùng người không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Nhãn đó có thể biểu thị thiếu hồ sơ, đang thẩm định, chờ mốc tương lai hoặc chỉ chậm ghi nhận; cần loại yêu cầu, điều kiện và căn cứ hiệu lực cụ thể.
2. Sự kiện là mốc theo định nghĩa quyền lợi; biết sự kiện là nhận thức của chủ thể; nhận hồ sơ là mốc xử lý; ghi nhận là thời điểm dữ liệu vào hệ thống. Một mốc không tự thay mốc khác.
3. Cần điều khoản đúng phiên bản, yêu cầu hợp lệ, đồng ý/thẩm quyền, chấp thuận và điều kiện đã thỏa, mốc áp dụng và dấu vết xử lý; nếu còn mâu thuẫn phải đi nhánh xác minh.
4. Thực nhận, phân bổ nghĩa vụ và chấp nhận trách nhiệm bảo hiểm là những việc khác nhau. Phải xác định điều kiện phí có liên quan thế nào đến hiệu lực của đúng loại thay đổi.
5. Nối với đợt gốc, xác minh chứng từ mới hay trùng, tính trên chi phí lũy kế, áp khấu trừ đúng số lần và giới hạn đúng phiên bản, sau đó trừ phần đã được duyệt còn hiệu lực để ra số thêm.
6. Không tự động. Cần sổ sử dụng liên tục và quy tắc sản phẩm về phần tăng, thời kỳ và các tầng giới hạn; đổi phiên bản không tạo một năm mới nếu không có căn cứ.
7. Bằng chứng mới cần được xác minh và chuyển thành kết luận có thẩm quyền. Lịch sử cũ cần để giải thích quyết định trước; giải phóng giữ chỗ sai có thể làm hai hồ sơ cùng dùng một nguồn.
8. Không đương nhiên. Phải xác định mối liên quan cụ thể tới phạm vi, người có quyền nhận và điều kiện chi của hồ sơ y tế; tiếp tục phần độc lập theo quy trình, không áp một lệnh dừng toàn hợp đồng vô căn cứ.

</details>

## 17. Checklist nghiệm thu

- [ ] Đã phân loại đúng yêu cầu: tăng, giảm, thêm, bỏ, chuyển chủ thể, sửa dữ liệu, chấm dứt hay khôi phục.
- [ ] Đã xác định bên mua, người được bảo hiểm, người thụ hưởng, người yêu cầu và người có quyền nhận tiền.
- [ ] Đã chỉ rõ hợp đồng, người, quyền lợi và thời kỳ bị ảnh hưởng; không lấy phạm vi toàn gia đình theo thói quen.
- [ ] Đã đọc đúng phiên bản điều khoản và các xác nhận sửa đổi liên quan.
- [ ] Đã lưu riêng ngày lập, nhận, đủ hồ sơ, chấp thuận, hiệu lực và ghi nhận kỹ thuật.
- [ ] Đã phân biệt ngày xảy ra, ngày biết, ngày thông báo và ngày tiếp nhận hồ sơ quyền lợi.
- [ ] Đã xác định sự kiện theo định nghĩa của quyền lợi, không chọn ngày tiện cho hệ thống.
- [ ] Đã xử lý độ chính xác thời gian và múi giờ, không bịa giờ cho chứng từ chỉ có ngày.
- [ ] Đã chứng minh điều kiện hiệu lực thay vì suy từ nhãn công việc hoặc biên nhận tiền.
- [ ] Đã kiểm tra tác động của sự kiện mới lên các điều kiện còn mở của yêu cầu.
- [ ] Đã có ảnh chụp căn cứ và đường truy hồi lịch sử, không xóa bản ghi để hợp thức hóa kết quả.
- [ ] Đã tách phần quyền lợi có căn cứ và phần còn vướng, kèm lý do, người xử lý và lịch xem lại.
- [ ] Đã quản lý tiền chờ, tiền được phân bổ, quyền hoàn và hoàn đã chi thành các kết quả riêng.
- [ ] Đã phân biệt chứng từ gửi lại, bổ sung cùng đợt và sự kiện độc lập.
- [ ] Đã tính quyền lợi lũy kế, số duyệt thêm, khấu trừ và đồng chi trả đúng phạm vi.
- [ ] Đã giữ lịch sử hạn mức liên tục theo người, quyền lợi, nhóm và thời kỳ được quy định.
- [ ] Đã kiểm tra quyền sử dụng tại điểm chốt, chống hai hồ sơ cùng chiếm một phần hạn mức.
- [ ] Đã đối soát chuyển giữ chỗ sang đã chi, giải phóng và điều chỉnh theo đúng thẩm quyền.
- [ ] Đã có nhánh bằng chứng đến muộn, kết luận thay thế, tác động tiền và thông báo lại nếu cần.
- [ ] Đã bàn giao kết luận, nghĩa vụ còn mở và thông báo đúng đối tượng với thông tin tối thiểu cần thiết.

## 18. Kết luận

Quản lý giao cắt giữa một yêu cầu sửa đổi và một sự kiện bảo hiểm là bài toán về **căn cứ, thời gian và phạm vi trách nhiệm**. Không thể giải bằng cách chọn bản mới nhất, chọn ngày nhập liệu hoặc dừng mọi hồ sơ cho đến khi hàng chờ hết việc. Cần biết đúng điều gì thay đổi, với ai, theo điều kiện nào và từ lúc nào, đồng thời giữ được bảo vệ và lịch sử sử dụng đã tồn tại.

Một đặc tả tốt giúp người xử lý tái lập được kết quả từ chứng từ đến phiên bản, từ phiên bản đến khấu trừ và hạn mức, rồi từ quyền được duyệt đến khoản đã chi. Khi bằng chứng thay đổi, hệ thống cho phép sửa kết luận bằng thẩm quyền và dấu vết rõ ràng, chứ không viết lại quá khứ. Đó là cách tránh cả hai sai lầm đối lập: hứa bảo vệ chưa có căn cứ và bỏ qua quyền lợi đã có căn cứ.

## 19. Tài liệu tham khảo

1. [Văn phòng Quốc hội — Luật Kinh doanh bảo hiểm, bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đối chiếu Điều 17–18 về cấu trúc, bằng chứng và Điều 41–42 về chủ thể chỉ định. Không dùng một trạng thái nội bộ thay các căn cứ này.
2. [Manulife Việt Nam — Quy tắc, điều kiện và điều khoản sản phẩm Liên kết đơn vị, đóng phí định kỳ, phiên bản 7](https://www.manulife.com.vn/content/dam/insurance/vn/documents/service-docs/san-pham/xanh-phu-quy/XanhPhuQuy_TnC.pdf). Đối chiếu Điều 27 và 30 để thấy mốc tác động có thể khác theo nghiệp vụ; không áp điều kiện sản phẩm này cho ca giả lập hoặc mọi sản phẩm.
3. [Sun Life Việt Nam — Quy tắc và điều khoản SUN–Vững Vàng](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-dieu-khoan-sun-vung-vang.pdf). Điều 11.1 và 11.5 là hai ví dụ riêng về đổi thụ hưởng và khôi phục, không phải bộ quy tắc chung cho mọi sửa đổi đang chờ.
