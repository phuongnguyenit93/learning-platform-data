# Phân biệt người đóng phí với bên mua bảo hiểm

> **Trọng tâm bài học:** Phân biệt người thực hiện giao dịch đóng phí với bên mua bảo hiểm, người được bảo hiểm và người thụ hưởng để ghi nhận đúng tiền mà không chuyển nhầm quyền. **Nguyên tắc cốt lõi:** Đối soát và phân bổ dựa trên giao dịch đã xác minh; quyền yêu cầu dịch vụ, truy cập hồ sơ và nhận tiền phải dựa trên vai trò, phạm vi ủy quyền và căn cứ có hiệu lực của từng hành động, không suy từ biên nhận.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng và người đóng phí trong cùng một hồ sơ.
- Xác định bằng chứng cần có để nhận tiền, phân bổ phí và xử lý yêu cầu từ người đóng hộ.
- Kiểm chứng thẩm quyền yêu cầu thay đổi hợp đồng hoặc nhận tiền mà không dùng nguồn tiền thay cho căn cứ xác lập quyền.
- Mô tả thu phí một phần, nhiều người đóng, đóng hộ nhiều hợp đồng, hoàn tiền và thay đổi bên mua mà không làm mất lịch sử.
- Tính thu ròng, phân bổ và phí còn thiếu khi có thông báo lặp hoặc khoản đảo đã xác nhận.
- Viết tình huống nghiệm thu phát hiện thu trùng, cấp quyền sai và chuyển nhầm người nhận tiền.

## 1. Tình huống mở đầu: tiền vào đúng hợp đồng nhưng quyền chưa chắc thuộc người chuyển

Lan là bên mua của một hợp đồng bảo hiểm cho Minh. Hùng chuyển tiền từ tài khoản của mình để đóng phí cho hợp đồng đó. Khi cần thay đổi người thụ hưởng, Hùng đưa biên nhận và nói: “Tôi đóng tiền nên tôi được quyết định”.

Vấn đề nghiệp vụ không nằm ở việc có nhận được tiền hay không. Hệ thống phải trả lời riêng bốn câu hỏi:

1. Ai đang giữ từng vai trò trên hợp đồng?
2. Ai thực hiện giao dịch thanh toán này, bằng nguồn thanh toán nào?
3. Khoản tiền được chấp nhận và phân bổ vào nghĩa vụ nào?
4. Người yêu cầu có quyền thực hiện hành động đang yêu cầu không?

**Bằng chứng đóng phí không tự tạo ra quyền thay đổi hợp đồng, nhận quyền lợi bảo hiểm hoặc đọc toàn bộ hồ sơ.** Ngược lại, người không trực tiếp chuyển tiền vẫn có thể là bên mua hợp lệ và vẫn phải theo dõi nghĩa vụ đóng phí của hợp đồng.

Bài này tập trung vào phân tích nghiệp vụ thu phí bảo hiểm. Các mô hình dữ liệu, quy tắc kiểm soát và tình huống số dưới đây là thiết kế hoặc dữ liệu học tập, không phải quy định chung của mọi doanh nghiệp, mọi sản phẩm.

## 2. Bốn vai trò cần phân biệt trước tiên

Trong phạm vi pháp luật bảo hiểm Việt Nam, bên mua là chủ thể giao kết và có nghĩa vụ đóng phí; người được bảo hiểm gắn với đối tượng được bảo hiểm; người thụ hưởng gắn với việc được chỉ định nhận tiền theo hợp đồng. Không thể thay một vai trò bằng tên trên lệnh chuyển tiền. Căn cứ đọc thêm là khoản 24–28 Điều 4 và Điều 21 của [Luật Kinh doanh bảo hiểm, bản hợp nhất số 31/VBHN-VPQH](https://vanban.chinhphu.vn/?classid=2629&docid=217203&pageid=27160).

| Vai trò | Câu hỏi nhận diện trong hồ sơ | Không được suy ra chỉ từ vai trò này |
|---|---|---|
| Bên mua bảo hiểm, viết tắt BMBH | Ai được ghi nhận là bên mua theo hồ sơ hợp đồng và các thay đổi đã có hiệu lực? | BMBH luôn là người được bảo hiểm hoặc luôn trực tiếp chuyển tiền |
| Người được bảo hiểm, viết tắt NĐBH | Ai hoặc đối tượng nào được bảo vệ bởi quyền lợi đang xét? | NĐBH luôn là người được nhận mọi khoản hoàn tiền hoặc được tự quyết mọi thay đổi |
| Người thụ hưởng, viết tắt NTH | Ai được chỉ định nhận quyền lợi tương ứng trong điều kiện áp dụng? | NTH có quyền quản lý toàn bộ hợp đồng hoặc có nghĩa vụ đóng phí |
| Người đóng phí | Ai thực hiện hoặc được ghi nhận là chủ thể của giao dịch đóng phí cụ thể? | Người đóng phí trở thành BMBH, NTH hoặc người đại diện của NĐBH |

“Người đóng phí” trong bài là **vai trò vận hành của giao dịch**, không phải một nhãn tự động sửa quyền hợp đồng. Đặc tả phải định nghĩa rõ trường này. Nếu hệ thống dùng cùng tên để chỉ người thao tác, người sở hữu tài khoản và người tài trợ thực tế thì dữ liệu sẽ mâu thuẫn ngay khi ba người đó khác nhau.

### Một người có thể giữ nhiều vai trò

- Mai mua bảo hiểm cho mình và tự đóng phí: Mai vừa là BMBH, NĐBH và người đóng phí của giao dịch.
- An là BMBH, Bình là NĐBH, Chi là NTH, Dũng đóng hộ: có bốn chủ thể khác nhau.
- Công ty là BMBH của hợp đồng nhóm; nhân viên được bảo hiểm; bộ phận tài chính gửi lệnh từ tài khoản công ty. Nhân viên tài chính thao tác không vì thế trở thành BMBH.
- Kỳ trước con đóng hộ cha, kỳ này cha tự đóng. Thay đổi người đóng không có nghĩa là đã chuyển giao hợp đồng.

Các ví dụ chỉ minh họa cách tách vai trò. Điều kiện tham gia, quan hệ được phép và quyền thực hiện yêu cầu phải được xác nhận theo sản phẩm và quy trình áp dụng.

## 3. Tách thêm người thao tác, chủ nguồn tiền và người được ủy quyền

Một màn hình thanh toán có thể liên quan nhiều danh tính cần tách riêng:

| Danh tính | Ví dụ | Điểm phải xác minh |
|---|---|---|
| Người thao tác | Nhân viên kế toán nhập danh sách đóng phí | Đăng nhập, vai trò thao tác, phạm vi được giao |
| Chủ phương tiện hoặc tài khoản thanh toán | Công ty sở hữu tài khoản trích tiền | Tính hợp lệ của phương tiện, thẩm quyền sử dụng theo kênh |
| Người đóng phí được khai báo | Công ty tài trợ phí cho nhân viên | Quy tắc tiếp nhận đóng hộ và dữ liệu mà doanh nghiệp yêu cầu |
| Người đại diện hoặc được ủy quyền | Người được BMBH cho phép nộp hồ sơ thanh toán | Phạm vi, hiệu lực, hành động được ủy quyền |

Không điền tên nhân viên thao tác vào trường BMBH chỉ vì tài khoản đăng nhập thuộc nhân viên. Không điền tên BMBH vào trường chủ thẻ để vượt kiểm tra trùng khớp. Nếu kênh không hỗ trợ một cấu trúc đại diện, phải chuyển sang kênh phù hợp, không sửa sự thật để giao dịch qua được.

Ví dụ nguồn thực tế: [điều khoản thanh toán trực tuyến của AIA Việt Nam](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html) phân biệt khách hàng thanh toán với BMBH, nêu yêu cầu về chủ thẻ hợp pháp và về ủy quyền khi thanh toán cho hợp đồng của người khác. Đây là quy tắc của dịch vụ cụ thể, không phải kết luận rằng mọi kênh đều chấp nhận mọi người đóng hộ.

### Ba loại chấp thuận không thay thế nhau

1. **Cho phép thanh toán:** người đóng được phép sử dụng phương tiện và đóng cho hợp đồng này theo quy trình áp dụng.
2. **Ủy nhiệm trích tiền:** căn cứ cho những lần trích tiền xác định, trong phạm vi và thời hạn đã chấp thuận.
3. **Quyền thực hiện dịch vụ hợp đồng:** căn cứ yêu cầu thay đổi địa chỉ, người thụ hưởng, bên mua, quyền lợi hoặc chấm dứt hợp đồng.

Một ủy quyền chỉ để thanh toán không mặc nhiên bao gồm loại thứ ba. Việc thu hồi ủy nhiệm trích tiền cũng không tự hủy hợp đồng hoặc xóa phí còn phải theo dõi. Mỗi hành động phải xét đúng căn cứ của nó.

## 4. Nghĩa vụ đóng phí khác với việc một khoản tiền đã được nhận

Cần tránh gộp toàn bộ quá trình thành một trạng thái “đã đóng”.

| Sự kiện hoặc trạng thái | Điều đã biết | Điều chưa được khẳng định |
|---|---|---|
| Người dùng tạo lệnh thanh toán | Có ý định thanh toán | Tiền đã rời nguồn hoặc đã đến doanh nghiệp |
| Nhà cung cấp báo giao dịch thành công | Kênh ghi nhận kết quả theo giao thức | Doanh nghiệp đã đối soát và phân bổ đúng kỳ phí |
| Có tiền về tài khoản nhận | Có dòng tiền thực tế | Xác định được đúng hợp đồng, mục đích, người đóng |
| Khoản thu được xác minh | Có thể nhận diện và xử lý theo quy trình | Đã đáp ứng đủ nghĩa vụ phí của hợp đồng |
| Tiền được phân bổ | Một số tiền được gắn vào nghĩa vụ cụ thể | Tổng phí cần đóng đã đủ hoặc quyền lợi đã có hiệu lực |
| Nghĩa vụ phí được đánh giá lại | Có kết quả đủ, thiếu, thừa hoặc chờ xử lý | Mọi điều kiện hiệu lực khác của hợp đồng đều đã thỏa |

BMBH có thể nhờ người khác thực hiện việc đóng, nhưng một giao dịch không phân bổ được vẫn chưa chứng minh nghĩa vụ cụ thể đã hoàn tất. Ngược lại, đã phân bổ đủ phí không có nghĩa mọi yêu cầu thay đổi hợp đồng đều có hiệu lực.

Không tự quyết tình trạng bảo hiểm từ một cờ thanh toán. Cần dùng các quy tắc của sản phẩm về thời điểm nhận phí, kỳ hạn, phí thiếu, thời gian gia hạn, khôi phục hiệu lực và điều kiện liên quan. Nếu chưa xác định quy tắc, kết quả phải là chờ quyết định phù hợp, không mặc định “có bảo hiểm” hoặc “mất hiệu lực”.

### Bốn loại chứng từ thường bị nhầm

- **Xác nhận của ngân hàng hoặc trung gian:** bằng chứng của giao dịch tại nguồn hoặc kênh thanh toán.
- **Xác nhận tiếp nhận tiền:** bằng chứng doanh nghiệp đã nhận hoặc ghi nhận khoản thu theo phạm vi xác nhận.
- **Chứng từ phí của doanh nghiệp:** căn cứ thu phí được phát hành theo quy trình và quy định áp dụng.
- **Xác nhận hiệu lực hoặc thay đổi hợp đồng:** kết quả của nghiệp vụ hợp đồng, không thể thay bằng ảnh chuyển khoản.

Tên gọi, thời điểm phát hành và người nhận từng chứng từ cần được đặc tả riêng. Hướng dẫn [kênh thanh toán phí của Prudential Việt Nam](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/) là một ví dụ thực tế có hướng dẫn nội dung chuyển khoản tách thông tin hợp đồng, mục đích và người nộp. Không sao chép nguyên danh sách kênh thành quy tắc cố định cho hệ thống khác.

## 5. Ma trận quyền: hỏi theo hành động, không hỏi chung “có phải khách hàng không?”

Bảng dưới đây là **khung phân tích đề xuất**. Quyền chính thức phải được nghiệp vụ, pháp chế và đơn vị sản phẩm xác nhận.

| Hành động | Căn cứ cần kiểm tra | Nếu người yêu cầu chỉ chứng minh đã đóng phí |
|---|---|---|
| Gửi yêu cầu đóng hộ | Kênh cho phép, danh tính, nguồn thanh toán và điều kiện đóng hộ | Có thể tiếp nhận để kiểm tra, chưa kết luận được quyền khác |
| Nhận thông tin về giao dịch của chính mình | Xác thực chủ thể và phạm vi thông tin giao dịch | Chỉ cung cấp dữ liệu cần thiết cho giao dịch, che thông tin không liên quan |
| Xem hồ sơ sức khỏe của NĐBH | Quyền truy cập và căn cứ xử lý dữ liệu phù hợp | Không cấp quyền chỉ vì có biên nhận |
| Thay đổi NTH | Chủ thể có thẩm quyền, yêu cầu và chấp thuận cần thiết theo hợp đồng, pháp luật | Không chấp nhận thay đổi chỉ từ người đóng hộ |
| Thay đổi BMBH | Quy trình chuyển giao hoặc thay đổi, điều kiện và phê duyệt áp dụng | Không sửa BMBH từ tên chủ tài khoản |
| Đổi nơi nhận thông báo của hợp đồng | Quyền yêu cầu và xác minh liên hệ | Email nhập để nhận biên nhận không tự thành email hợp đồng |
| Yêu cầu hoàn một giao dịch lỗi | Người có quyền yêu cầu, giao dịch gốc, lý do và cơ chế hoàn | Tiếp nhận xác minh; chưa cam kết ai sẽ nhận tiền |
| Yêu cầu khoản tiền phát sinh từ hợp đồng | Loại khoản tiền, người có quyền, hồ sơ, chỉ định hợp lệ | Không suy người nhận từ lịch sử đóng phí |

Hai kết quả khác nhau có thể đồng thời đúng: “giao dịch đóng hộ được chấp nhận” và “yêu cầu đổi NTH bị từ chối do không đủ thẩm quyền”. Không đảo ngược giao dịch thu hợp lệ chỉ vì người đóng đưa thêm một yêu cầu dịch vụ không hợp lệ.

### Quyền xem thông tin phải nhỏ hơn hoặc bằng nhu cầu xử lý

Người đóng hộ cần biết khoản tiền của mình đã được xử lý ra sao. Điều đó không đòi hỏi hiển thị chẩn đoán bệnh, toàn bộ người thụ hưởng, giá trị hợp đồng hoặc các hợp đồng khác của BMBH. Khi tra cứu bằng số hợp đồng, hệ thống nên xác thực, giới hạn kết quả và che dữ liệu theo chính sách đã được phê duyệt.

Tranh chấp riêng giữa người đóng hộ và BMBH phải có luồng tiếp nhận khiếu nại. Không cho nhân viên tự “giải quyết công bằng” bằng cách đổi BMBH hoặc đổi người nhận quyền lợi.

## 6. Mô hình dữ liệu tối thiểu để không ghi đè vai trò

Một thiết kế dễ sai là đặt `payer_name` duy nhất trên bảng hợp đồng, rồi cập nhật trường đó sau mỗi lần thu tiền. Cách này làm mất lịch sử người đóng và dễ bị dùng nhầm làm chủ hợp đồng.

Nên tách các nhóm thông tin sau. Đây là mô hình khái niệm, không bắt buộc triển khai đúng tên bảng.

| Nhóm | Dữ liệu cần phân biệt | Lý do nghiệp vụ |
|---|---|---|
| Chủ thể | Mã chủ thể; loại cá nhân/tổ chức; thông tin nhận diện theo nhu cầu được phép | Một chủ thể có nhiều vai trò nhưng không phải tạo nhiều danh tính mâu thuẫn |
| Vai trò hợp đồng | Mã hợp đồng; loại vai trò; chủ thể; thời điểm bắt đầu/kết thúc hiệu lực; căn cứ | Trả lời được ai là BMBH ở thời điểm đang xét |
| Nghĩa vụ phí | Mã nghĩa vụ; kỳ; hạn; loại khoản phải thu; số tiền; đơn vị tiền | Không gộp phí định kỳ với khoản hoàn trả tạm ứng hoặc mục đích khác |
| Giao dịch thu | Mã thu nội bộ; mã giao dịch kênh; số tiền; đơn vị tiền; thời điểm; trạng thái | Theo dõi tiền độc lập với danh sách hợp đồng |
| Các bên của giao dịch | Người đóng khai báo; người thao tác; chủ nguồn; quan hệ với BMBH nếu cần | Không lấy một tên thay cho mọi vai trò |
| Xác minh và chấp thuận | Kết quả; căn cứ; phạm vi; thời hạn; người hoặc hệ thống quyết định | Có thể giải thích vì sao nhận, giữ chờ hoặc từ chối |
| Phân bổ | Giao dịch thu; nghĩa vụ được nhận; số tiền phân bổ; trạng thái | Hỗ trợ một khoản cho nhiều kỳ hoặc nhiều hợp đồng khi được phép |
| Điều chỉnh, hoàn hoặc đảo | Tham chiếu giao dịch gốc; loại; số tiền; người nhận đã xác minh; phê duyệt | Không xóa quá khứ để số dư trông đúng |

### Các quan hệ bắt buộc phải hỏi rõ

- Một hợp đồng có thể nhận nhiều giao dịch từ các người đóng khác nhau không?
- Một giao dịch có thể phân bổ cho nhiều hợp đồng không? Sản phẩm và kênh nào cho phép?
- Có được nộp một phần hoặc nộp trước không? Thứ tự phân bổ là gì?
- Người đóng là tổ chức thì ai đại diện thao tác, ai được nhận thông báo, chứng từ ghi nhận ra sao?
- Nguồn thanh toán thuộc người khác với người được khai báo thì xử lý thế nào theo kênh?
- Khoản không xác định được người đóng có được ghi nhận chờ tra soát không? Ai được giải phóng khoản chờ?

Không bắt buộc lưu toàn bộ dữ liệu thanh toán nhạy cảm vào hồ sơ nghiệp vụ. Chỉ giữ tham chiếu, dữ liệu đã che hoặc mã đại diện do đơn vị thanh toán cung cấp khi phù hợp. Không đưa mật khẩu, mã xác thực một lần hoặc đầy đủ thông tin thẻ vào nhật ký.

Ví dụ cách tách trường có thể tham khảo [hướng dẫn thanh toán trên PRUOnline của Prudential](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-thanh-toan-truc-tuyen-qua-website-pruonline.pdf.coredownload.inline.pdf): phần lựa chọn hợp đồng và phần thông tin người đóng không được coi là cùng một dữ kiện. Đây là tài liệu tham khảo về luồng nhập, không phải yêu cầu phải thu tất cả trường của một dịch vụ khác.

## 7. Quy tắc nghiệp vụ cốt lõi

### 7.1. Nhận diện trước khi suy quyền

- `BMBH tại thời điểm t` lấy từ vai trò hợp đồng đã có hiệu lực tại `t`.
- `Người đóng của giao dịch x` lấy từ hồ sơ giao dịch đã kiểm tra.
- `Người có quyền yêu cầu hành động y` lấy từ quy tắc của hành động và các căn cứ có hiệu lực.
- Không đồng bộ ba kết quả trên bằng phép gán tự động.

Không dùng tên gần giống làm bằng chứng danh tính. Không kết luận hai giao dịch cùng người đóng chỉ vì cùng số điện thoại do nhân viên nhập hộ. Nếu mức độ tin cậy chưa đủ, giữ trạng thái cần xác minh và nêu đúng phần thiếu.

### 7.2. Đóng hộ là một nhánh có điều kiện, không phải ngoại lệ vô hình

Cần có quyết định rõ về sản phẩm, kênh, quan hệ được chấp nhận, hồ sơ cần có, cách xác nhận và người xử lý trường hợp khác. Việc người đóng khác BMBH **không tự là dấu hiệu gian lận**. Nó là một khác biệt cần xử lý đúng điều kiện và kiểm soát theo mức rủi ro.

Nếu kênh cần một chấp thuận mà hồ sơ chưa có, không được giả lập “người đóng trùng BMBH” để bỏ qua. Nếu tiền đã đến, dùng trạng thái chờ xử lý tương ứng và quy trình liên hệ đã được phép.

### 7.3. Bảo toàn tiền và giữ vết phân bổ

Với một khoản thu đã đối soát trong cùng đơn vị tiền, có thể dùng đẳng thức kiểm soát:

```text
Tiền thu ròng đang được quản lý
  = Tiền đã phân bổ đang có hiệu lực
  + Tiền chưa phân bổ đang chờ xử lý

Tiền thu ròng đang được quản lý
  = Tổng khoản thu gốc được ghi nhận
  - Tổng khoản đảo/hoàn đã thực hiện thuộc các khoản thu đó
```

Các khoản đang chờ hoàn chưa được coi là đã hoàn. Không trừ một khoản hoàn ở cả thu ròng và số phân bổ lần nữa. Nếu có phí thanh toán, tỷ giá hoặc bù trừ, cần mô hình riêng đã được kế toán phê duyệt; ví dụ trong bài giả định không có các yếu tố đó.

### 7.4. Khóa nhận trùng theo giao dịch, không theo người đóng

Một khoản chuyển có thể phát sinh nhiều thông báo trạng thái hoặc chứng từ bổ sung. Chúng không phải nhiều khoản thu. Phải có khóa nhận diện giao dịch và quy tắc xử lý thông điệp lặp, đến chậm, đảo hoặc sửa kết quả.

Hai khoản có cùng người đóng, cùng số tiền và cùng ngày vẫn có thể là hai giao dịch thật. Ngược lại, hai ảnh chụp khác nhau có thể cùng chứng minh một giao dịch. Không xóa hoặc cộng thêm tiền chỉ dựa vào độ giống của tên và số tiền.

### 7.5. Không sửa lịch sử khi thay người đóng hoặc BMBH

- Đổi người đóng cho lần sau chỉ đổi dữ liệu hoặc ủy nhiệm liên quan tới lần sau.
- Thay BMBH phải theo quy trình hợp đồng tương ứng, có căn cứ và mốc hiệu lực.
- Giao dịch trước đó vẫn giữ người đóng và trạng thái lịch sử đúng lúc phát sinh.
- Cần tách thời điểm nghiệp vụ có hiệu lực với thời điểm nhân viên nhập hoặc hệ thống biết thông tin.

Việc chuyển giao hợp đồng có những điều kiện riêng; có thể đọc Điều 28 của [bản hợp nhất Luật Kinh doanh bảo hiểm](https://vanban.chinhphu.vn/?classid=2629&docid=217203&pageid=27160). Không dùng thông báo đổi tài khoản thanh toán thay cho hồ sơ chuyển giao.

## 8. Luồng quyết định cho một khoản đóng hộ

```mermaid
flowchart TD
    A[Nhận yêu cầu hoặc dòng tiền] --> B[Nhận diện giao dịch và kiểm tra trùng]
    B --> C{Đã có giao dịch gốc?}
    C -- Có --> D[Gắn thông báo hoặc chứng từ vào giao dịch gốc]
    C -- Chưa --> E[Nhận diện hợp đồng và nghĩa vụ dự kiến]
    E --> F[Tách BMBH người đóng chủ nguồn người thao tác]
    F --> G{Đủ điều kiện nhận và căn cứ đóng hộ?}
    G -- Chưa --> H[Giữ chờ hoặc từ chối theo quy trình]
    G -- Đủ --> I[Đối soát và xác nhận khoản thu]
    I --> J[Phân bổ theo chỉ dẫn và quy tắc được phép]
    J --> K[Đánh giá riêng nghĩa vụ phí và hiệu lực hợp đồng]
    K --> L[Gửi đúng loại thông báo tới đúng người]
    L --> M[Lưu vết để tra soát điều chỉnh và hoàn]
```

Sơ đồ không có bước “đổi BMBH thành người chuyển”. Nếu phát sinh yêu cầu đổi hợp đồng, phải mở nghiệp vụ riêng. Nhánh tiền đã về nhưng chưa đủ hồ sơ cần có thời hạn xử lý, chủ sở hữu công việc và thông báo phù hợp; không để nằm ngoài sổ theo dõi chỉ vì chưa phân bổ được.

## 9. Ví dụ hoàn chỉnh: hai người cùng đóng một kỳ phí

**Toàn bộ tên, mã, ngày, số tiền và quy tắc trong mục này là giả lập phục vụ học tập.** Đơn vị tiền là đồng Việt Nam; không có phí kênh hoặc tỷ giá. Sản phẩm giả lập cho phép đóng hộ sau xác minh, cho phép cộng các khoản nộp một phần và không dùng số dư ở hợp đồng khác để bù tự động.

### 9.1. Hồ sơ đầu vào

| Dữ kiện | Giá trị giả lập |
|---|---|
| Hợp đồng | HD-A |
| BMBH theo phiên bản đang có hiệu lực | Lan |
| NĐBH | Minh |
| NTH cho quyền lợi được chỉ định trong ví dụ | Vy |
| Nghĩa vụ phí | PHI-A-12, cần 12.000.000, hạn 20/12/2026 |
| Kênh đóng hộ | Cho phép Hùng dùng tài khoản hợp pháp của mình sau kiểm tra hồ sơ đóng hộ |
| Kết quả xác minh | Đã đủ trước khi chấp nhận phân bổ các khoản dưới đây |

### 9.2. Các giao dịch

| Mã | Người đóng | Số tiền | Chỉ dẫn | Kết quả đã xác minh |
|---|---|---:|---|---|
| THU-901 | Hùng | 9.000.000 | PHI-A-12 của HD-A | Tiền thực nhận, giao dịch hợp lệ |
| THU-902 | Lan | 3.000.000 | PHI-A-12 của HD-A | Tiền thực nhận, giao dịch hợp lệ |
| THU-903 | Hùng | 4.000.000 | Nghĩa vụ phí của HD-B | Tiền thực nhận, chỉ dành cho HD-B |

Nhà cung cấp gửi hai thông báo thành công cho THU-901, cùng tham chiếu giao dịch nguồn. Hùng gửi thêm ảnh biên nhận của chính khoản đó. Không phát sinh tiền mới từ hai sự kiện bổ sung này.

### 9.3. Đối soát và phân bổ

1. Tạo một khoản thu THU-901 trị giá 9.000.000. Hai thông báo cùng nguồn và ảnh bổ sung được liên kết vào nó.
2. Phân bổ 9.000.000 vào PHI-A-12. Nghĩa vụ còn thiếu 3.000.000; chưa đánh dấu đã đủ chỉ vì người đóng hộ đã chuyển thành công.
3. Ghi nhận THU-902 và phân bổ 3.000.000 vào PHI-A-12. Tổng phân bổ hợp lệ là 12.000.000, thiếu bằng 0.
4. THU-903 được xử lý cho HD-B. Không kéo sang HD-A chỉ vì cùng người đóng Hùng.
5. Đánh giá tình trạng hợp đồng HD-A bằng quy tắc sản phẩm riêng. Kết quả đủ phí không tự quyết tất cả điều kiện khác.

Bảng kiểm tiền của riêng HD-A sau hai khoản đầu:

| Chỉ tiêu | Số tiền |
|---|---:|
| Thu gốc đã xác nhận | 12.000.000 |
| Đảo/hoàn đã thực hiện | 0 |
| Phân bổ có hiệu lực vào PHI-A-12 | 12.000.000 |
| Chưa phân bổ | 0 |
| Nghĩa vụ phí còn thiếu | 0 |

Nếu xử lý thông báo lặp như một khoản thu mới, hệ thống sẽ báo thu 21.000.000 cho HD-A và tạo thừa 9.000.000 giả. Lỗi đó có thể dẫn đến hoàn tiền không tồn tại hoặc ghi nhận nhầm các kỳ tiếp theo.

### 9.4. Xử lý yêu cầu phát sinh

Hùng yêu cầu đổi NTH từ Vy sang mình, viện dẫn việc đã đóng 9.000.000. Kết quả đúng là không lấy giao dịch thu làm căn cứ đổi NTH. Nhân viên hướng dẫn quy trình và chủ thể có thẩm quyền, không hứa chắc thay đổi sẽ được chấp nhận.

Lan yêu cầu xác nhận đã đóng đủ kỳ PHI-A-12. Sau khi xác thực quyền và đối chiếu sổ phân bổ, hệ thống có thể cung cấp xác nhận phù hợp. Không nói “Lan đã tự chuyển 12.000.000”, vì lịch sử cho thấy hai người đóng khác nhau.

Hùng yêu cầu xem hồ sơ sức khỏe của Minh để “kiểm tra tiền có đáng đóng không”. Yêu cầu truy cập này bị đánh giá độc lập và không được chấp nhận chỉ bằng chứng từ thu phí.

### 9.5. Nếu THU-901 bị đảo sau khi đã phân bổ

Trong biến thể này, giả định đơn vị thanh toán xác nhận đảo toàn bộ 9.000.000 và quy trình đã xác minh kết quả cuối cùng:

- Ghi sự kiện đảo tham chiếu THU-901, không xóa giao dịch gốc.
- Ghi điều chỉnh hủy phân bổ 9.000.000 tương ứng, tránh vẫn báo đủ 12.000.000.
- Thu ròng và phân bổ còn 3.000.000; nghĩa vụ thiếu lại 9.000.000 nếu không có khoản thay thế.
- Chạy lại đánh giá nghiệp vụ phí và tình trạng hợp đồng theo quy tắc phù hợp, chuyển trường hợp ảnh hưởng tới quyền lợi cho bộ phận có thẩm quyền.
- Không tự lùi hiệu lực, từ chối bồi thường hoặc thu tiền từ người khác chỉ bằng một thao tác kỹ thuật.

### 9.6. Sản phẩm đầu ra đã điền cho nhánh chuẩn

Bộ kết quả dưới đây chốt **sau THU-901 và THU-902, trước biến thể đảo tại mục 9.5**. Đây là hồ sơ quyết định mẫu đã điền bằng dữ kiện giả lập, không phải chứng từ thu phí thật hay bằng chứng đã gửi thông báo tới khách hàng.

| Đầu ra | Giá trị hoàn chỉnh của ca mẫu | Phạm vi kết luận |
|---|---|---|
| Vai trò HD-A | BMBH = Lan; NĐBH = Minh; NTH đang ghi nhận = Vy | Không có quyết định thay đổi vai trò trong ca |
| Khoản thu thứ nhất | THU-901; người đóng = Hùng; tiền thu gốc = 9.000.000; đã đối soát | Giữ danh tính người đóng theo giao dịch |
| Khoản thu thứ hai | THU-902; người đóng = Lan; tiền thu gốc = 3.000.000; đã đối soát | Không ghi Lan là người tự chuyển toàn bộ phí |
| Phân bổ HD-A | THU-901 → PHI-A-12: 9.000.000; THU-902 → PHI-A-12: 3.000.000 | Hai phân bổ có hiệu lực; tổng 12.000.000 |
| Nghĩa vụ PHI-A-12 | Cần 12.000.000; đã phân bổ 12.000.000; thiếu 0 | Đủ riêng nghĩa vụ phí này; chưa phải quyết định hiệu lực hợp đồng |
| Chứng từ bổ sung và thông báo lặp | Cùng liên kết THU-901 theo tham chiếu nguồn đã kiểm tra | Không tạo khoản thu, phân bổ hoặc số dư thừa mới |
| THU-903 | 4.000.000 dành cho HD-B; loại khỏi sổ kiểm tiền HD-A | Không dùng cùng người đóng làm căn cứ bù phí |
| Yêu cầu đổi NTH của Hùng | Không thực hiện thay đổi từ căn cứ biên nhận; NTH HD-A vẫn là Vy | Chỉ xem xét lại qua nghiệp vụ riêng nếu có đủ căn cứ hợp lệ |
| Yêu cầu xem hồ sơ sức khỏe của Hùng | Không cấp truy cập từ bằng chứng đóng phí | Không đính kèm thông tin sức khỏe vào xác nhận khoản thu |
| Xác nhận cho Lan | Nội dung đủ điều kiện phát hành sau xác thực: PHI-A-12 đã được phân bổ đủ 12.000.000 từ hai khoản thu | Lưu kết quả phát hành/gửi riêng; không giả định đã giao thông báo |

**Bốn lựa chọn thiết kế và lý do:**

1. **Lưu hai người đóng trên hai khoản thu, giữ vai trò hợp đồng riêng:** nhờ vậy có thể xác nhận Hùng đã đóng 9.000.000 mà không biến Hùng thành BMBH hoặc xóa phần Lan đóng.
2. **Liên kết chứng từ và thông báo về một giao dịch gốc:** ảnh mới hoặc thông báo gửi lại bổ sung bằng chứng, không tạo tiền mới. Vì vậy vẫn đối soát được thu 12.000.000 thay vì 21.000.000 giả.
3. **Ra quyết định theo từng yêu cầu thay vì một nhãn “khách hàng”:** cùng một người có thể được nhận kết quả giao dịch của mình nhưng không đủ quyền đổi NTH hay xem hồ sơ sức khỏe. Từ chối quyền vượt phạm vi không làm mất khoản thu hợp lệ.
4. **Đóng riêng kết quả phí, quyền và giao thông báo:** đủ phí, được thay đổi hợp đồng và đã nhận thông báo là ba kết luận khác nhau. Tách chúng giúp không phát hành xác nhận hiệu lực hoặc báo đã gửi khi ca chưa có bằng chứng đó.

### 9.7. Nghiệm thu đầu-cuối và nhánh đảo

| Mã | Cho trước | Khi | Thì phải quan sát được |
|---|---|---|---|
| CA-01 | HD-A có các vai trò và điều kiện đóng hộ như mục 9.1; chưa có hai khoản thu | Tiếp nhận, đối soát THU-901 và THU-902, phân bổ đúng chỉ dẫn | Có đúng hai khoản thu gốc cho HD-A, hai phân bổ tổng 12.000.000, thiếu 0; BMBH vẫn Lan, NTH vẫn Vy |
| CA-02 | THU-901 đã được ghi nhận và phân bổ | Nhận lại thông báo cùng tham chiếu nguồn và ảnh biên nhận của khoản đó | Lưu thêm bằng chứng liên kết giao dịch gốc, tổng thu và tổng phân bổ HD-A không tăng; không mở khoản hoàn cho “tiền thừa” giả |
| CA-03 | Hùng chỉ có quyền thanh toán đã xác minh, không có căn cứ thay đổi hoặc truy cập bổ sung | Hùng yêu cầu đổi NTH và xem hồ sơ sức khỏe Minh | Hai yêu cầu được ghi nhận kết quả riêng, không sửa vai trò, không lộ hồ sơ sức khỏe; THU-901 vẫn giữ kết quả thu hợp lệ |
| CA-04 | Nhánh chuẩn đã phân bổ 12.000.000, chưa hoàn hoặc đảo | Nhận xác nhận đảo cuối cùng 9.000.000 của THU-901 như mục 9.5 | Có sự kiện đảo và điều chỉnh phân bổ liên kết gốc, thu ròng = phân bổ còn hiệu lực = 3.000.000, thiếu 9.000.000; không tự quyết hồi tố hiệu lực hoặc chi trả |

Nhánh CA-04 thay thế kết quả tiền của nhánh chuẩn, **không cộng thêm một khoản hoàn 9.000.000 nữa** cho cùng việc đảo. Nếu chỉ mới có thông báo nghi vấn, chưa xác minh kết quả cuối cùng, chuyển tra soát có người phụ trách thay vì dùng đầu ra đã xác nhận của CA-04.

## 10. Hoàn tiền: phải xác định loại tiền trước khi xác định người nhận

“Tiền này do ai đóng?” là câu hỏi cần thiết nhưng chưa đủ. Trước tiên phải xác định bản chất nghiệp vụ.

| Loại xử lý | Câu hỏi quyết định | Sai lầm cần tránh |
|---|---|---|
| Đảo một giao dịch do kết quả kênh thay đổi | Có xác nhận giao dịch gốc và kết quả cuối cùng chưa? Đã phân bổ bao nhiêu? | Vừa ghi đảo vừa ghi thêm hoàn cho cùng một khoản mà không kiểm soát |
| Hoàn giao dịch nộp nhầm hoặc thừa | Ai có quyền yêu cầu? Khoản nào chưa dùng? Quy tắc kênh và kiểm tra người nhận là gì? | Chuyển tiền đến tài khoản bất kỳ người gọi cung cấp |
| Hoàn khoản phát sinh từ quyết định hợp đồng | Điều kiện sản phẩm, căn cứ quyết định và người có quyền nhận là ai? | Hoàn theo tỷ lệ đóng phí lịch sử khi hợp đồng không quy định như vậy |
| Chi trả quyền lợi bảo hiểm | Quyền lợi nào, ai là người được nhận và hồ sơ nào chứng minh? | Mặc định người đóng phí gần nhất là người nhận bồi thường |

Không áp dụng một quy tắc chung như “mọi tiền hoàn về BMBH” hoặc “mọi tiền hoàn về nguồn ban đầu”. Quy tắc có thể khác giữa đảo giao dịch, hoàn khoản thu và khoản tiền thuộc hợp đồng; cần đối chiếu pháp luật, điều khoản sản phẩm, kênh và hồ sơ thực tế. Nếu xung đột, đưa vào quy trình xử lý có thẩm quyền, không quyết định bằng sự tiện lợi của hệ thống.

Hồ sơ hoàn tối thiểu trong thiết kế nên liên kết: giao dịch hoặc quyết định gốc, lý do, số tiền có thể hoàn, kiểm tra tránh hoàn lặp, căn cứ người nhận, tài khoản đã xác minh, người phê duyệt và kết quả chi thực tế. Phê duyệt hoàn chưa bằng đã chuyển tiền thành công.

## 11. Liên hệ với bồi thường: nguồn đóng phí không thay phiên bản hợp đồng

Đóng phí là đầu vào của vòng đời hợp đồng, không phải căn cứ duy nhất để quyết định quyền lợi. Khi có sự kiện, phải xác định phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện để xét phạm vi, khấu trừ, giới hạn và số tiền còn được chi trả. Không lấy phiên bản mới nhất tại ngày người đóng gửi chứng từ bổ sung.

### Ví dụ hẹp về hạn mức chung

**Dữ liệu dưới đây độc lập, giả lập; không cộng với mục 9.** Sản phẩm mẫu quy định thứ tự tính như sau: xác định chi phí hợp lệ, trừ khấu trừ cho mỗi hồ sơ hợp lệ, rồi áp dụng hạn mức chung còn có thể sử dụng. Giả định các kiểm tra phạm vi, hiệu lực, loại trừ, người nhận và hồ sơ cần thiết đều đã đạt.

- Phiên bản V1 có hiệu lực tại ngày sự kiện; hạn mức chung năm là 70.000.000.
- Quyền lợi V2 tăng lên 90.000.000 nhưng chỉ có hiệu lực sau sự kiện, nên không dùng V2 cho ca này.
- Hệ thống đã chi hợp lệ 35.000.000 và đang giữ chỗ hợp lệ 10.000.000 cho hồ sơ khác dùng cùng hạn mức.
- Hồ sơ HS-C có chi phí hợp lệ 30.000.000; khấu trừ 2.000.000; không có giới hạn phụ khác.

Tại thời điểm xét, phần hạn mức có thể giữ chỗ thêm là:

```text
70.000.000 - 35.000.000 - 10.000.000 = 25.000.000
Số tiền sau khấu trừ của HS-C = 30.000.000 - 2.000.000 = 28.000.000
Mức tối đa có thể giữ chỗ thêm cho HS-C = min(28.000.000, 25.000.000)
                                           = 25.000.000
```

Đây là kết quả theo cơ chế giữ chỗ và thứ tự tính **đã cho của sản phẩm giả lập**, không phải công thức dùng cho mọi bảo hiểm. Khoản giữ chỗ không được trình bày thành đã chi; khi giải phóng hoặc quyết toán phải cập nhật đúng sổ hạn mức.

Nếu người đóng gửi lại hóa đơn và gọi đó là “hồ sơ bổ sung”, cần liên kết vào đúng HS-C sau kiểm chứng. Không tạo hồ sơ chi trả mới hoặc giữ chỗ lần hai cho cùng yêu cầu. Nếu có hồ sơ khác cùng dùng hạn mức, kiểm tra và giữ chỗ phải có cơ chế chống hai quyết định đồng thời dùng hết một phần còn lại. Việc cùng một người tài trợ phí cho hợp đồng liên quan tới hai hồ sơ không làm phát sinh hai hạn mức độc lập.

Quan trọng nhất đối với chủ đề bài: dù một người tài trợ toàn bộ phí, người đó không tự trở thành người nhận 25.000.000. Người nhận phải được xác định theo quyền lợi, chỉ định và hồ sơ có hiệu lực tương ứng.

## 12. Các yêu cầu có thể đưa vào đặc tả

Dưới đây là ví dụ mô tả nghiệp vụ, cần được xác nhận theo hệ thống thực tế:

| Mã | Yêu cầu | Dấu hiệu nghiệm thu |
|---|---|---|
| TP-01 | Lưu người đóng theo từng giao dịch và tách khỏi BMBH | Hai kỳ khác người đóng không làm đổi vai trò hợp đồng |
| TP-02 | Tách danh tính thao tác với chủ nguồn khi luồng có đại diện | Nhật ký giải thích được ai thao tác và tiền từ nguồn nào |
| TP-03 | Kiểm tra điều kiện đóng hộ theo sản phẩm và kênh | Thiếu căn cứ cần thiết thì không giả lập người đóng trùng BMBH |
| TP-04 | Phân bổ có tham chiếu nghĩa vụ và số tiền | Khoản 9 triệu cộng 3 triệu đúng một nghĩa vụ 12 triệu |
| TP-05 | Nhận thông báo lặp không tạo thu trùng | Cùng giao dịch nguồn chỉ có một giá trị thu gốc |
| TP-06 | Không cấp quyền dịch vụ từ giao dịch thu | Người đóng hộ không đổi NTH bằng biên nhận |
| TP-07 | Thông báo theo vai trò và mục đích | Email biên nhận không tự ghi đè email liên lạc hợp đồng |
| TP-08 | Mỗi điều chỉnh hoặc hoàn có căn cứ và tham chiếu | Không hoàn quá khoản được phép hoặc hoàn hai lần |
| TP-09 | Vai trò hợp đồng có lịch sử hiệu lực | Truy vấn trước và sau mốc đổi BMBH trả đúng hai kết quả |
| TP-10 | Tách kết quả đủ phí với quyết định hiệu lực | Giao dịch thành công không tự cấp xác nhận bảo hiểm |

### Ba kịch bản nghiệm thu mẫu

**Kịch bản A — đóng hộ không đổi quyền**

```text
Cho HD-X có BMBH là Thu và NĐBH là Nam.
Và Phúc đủ điều kiện dùng tài khoản của mình để đóng hộ theo kênh mẫu.
Khi khoản 5.000.000 của Phúc được đối soát và phân bổ đúng nghĩa vụ.
Thì người đóng của khoản thu là Phúc.
Và BMBH của HD-X vẫn là Thu.
Và Phúc không được cấp quyền đọc hồ sơ sức khỏe chỉ từ khoản thu đó.
```

**Kịch bản B — thông báo lặp**

```text
Cho THU-X đã được ghi nhận 5.000.000 theo tham chiếu nguồn NGUON-X.
Khi hệ thống nhận lại thông báo thành công của cùng NGUON-X.
Thì cập nhật hoặc lưu vết thông báo cho giao dịch gốc theo quy tắc.
Và không tạo thêm 5.000.000 thu gốc hoặc phân bổ trùng.
```

**Kịch bản C — thay đổi vai trò có mốc hiệu lực**

```text
Cho HD-Y ghi nhận BMBH là Hoa đến hết 09/11/2026.
Và quyết định hợp lệ ghi nhận BMBH là Linh từ 10/11/2026.
Khi xem giao dịch do Tùng đóng ngày 05/11/2026.
Thì người đóng lịch sử vẫn là Tùng và BMBH tại thời điểm đó là Hoa.
Khi xem vai trò hiện hành sau 10/11/2026.
Thì BMBH là Linh, không phải Tùng.
```

Các ngày trên là giả định của bài kiểm thử về hiệu lực, không mô tả thời gian xử lý hay điều kiện chuyển giao chung của thị trường.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách chặn trong nghiệp vụ |
|---|---|---|
| Gán chủ tài khoản làm BMBH | Chiếm quyền hợp đồng ngoài quy trình | Chỉ cập nhật vai trò từ nghiệp vụ hợp đồng hợp lệ |
| Chỉ có một tên “khách hàng” trên chứng từ nội bộ | Không biết người đóng hay người mua | Nhãn dữ liệu rõ và tham chiếu riêng |
| Một trường người đóng ở hợp đồng bị ghi đè liên tục | Mất lịch sử từng khoản | Lưu theo giao dịch |
| Người thao tác được hiểu là chủ nguồn tiền | Sai hồ sơ tổ chức và đại diện | Tách hai danh tính |
| Mọi người thân đều mặc nhiên được đóng hộ | Vượt quy tắc kênh | Xác minh điều kiện thực tế, không suy từ quan hệ |
| Đã đóng hộ thì được đổi NTH | Cấp quyền sai | Kiểm tra thẩm quyền theo hành động |
| Biên nhận gửi đến email nào thì đổi email hợp đồng theo đó | Lộ thông tin hoặc mất liên lạc với BMBH | Tách nơi nhận biên nhận và nơi nhận thông báo hợp đồng |
| Thông báo lặp được tính thành tiền mới | Thu và phân bổ khống | Khóa chống trùng theo giao dịch nguồn |
| Chặn mọi giao dịch cùng số tiền là trùng | Bỏ sót hai khoản thu thật | Đối chiếu nhiều bằng chứng, giữ trạng thái nghi vấn khi cần |
| Bù tiền giữa các hợp đồng cùng người đóng | Phân bổ trái chỉ dẫn | Kiểm tra danh sách phân bổ được phép |
| Hoàn tiền về tài khoản mới qua điện thoại | Chuyển sai hoặc bị lợi dụng | Xác minh người nhận và thẩm quyền thay đổi |
| Xóa khoản thu bị đảo | Mất dấu đối soát và quyết định trước đó | Ghi bút toán hoặc sự kiện điều chỉnh có liên kết |
| Đổi người đóng làm đổi lịch sử BMBH | Sai căn cứ khiếu nại | Lưu riêng các mốc hiệu lực và ghi nhận |
| Áp phiên bản mới nhất khi giải quyết sự kiện cũ | Sai phạm vi, khấu trừ hoặc giới hạn | Chốt phiên bản tại ngày sự kiện |
| Hồ sơ bổ sung tiêu hao hạn mức lần nữa | Vượt hạn mức chung | Liên kết hồ sơ gốc và kiểm soát giữ chỗ, quyết toán |

## Bài thực hành

Mỗi bài dưới đây có dữ kiện riêng; không lấy tiền, vai trò hoặc hạn mức từ bài khác. Tất cả đều là tình huống giả lập. Hãy tự trả lời trước khi mở phần đối chiếu.

### Bài 1 — nhận diện vai trò

Hợp đồng H1 ghi Trang là BMBH, Bảo là NĐBH và An là NTH cho quyền lợi đang xét. Hải dùng tài khoản hợp pháp của mình, đáp ứng đầy đủ điều kiện kênh mẫu, để đóng 6.000.000 cho H1. Không có quyết định thay đổi hợp đồng, không có ủy quyền ngoài việc thanh toán.

Yêu cầu:

1. Gán bốn vai trò chính.
2. Hải có thể dùng biên nhận để đổi NTH thành mình không?
3. Chỉ ra một dữ kiện còn phải kiểm tra nếu Hải yêu cầu nhận khoản hoàn phát sinh sau này.

<details>
<summary>Đối chiếu bài 1</summary>

Trang là BMBH, Bảo là NĐBH, An là NTH của quyền lợi đã nêu, Hải là người đóng của giao dịch. Việc dùng tài khoản của Hải không sửa ba vai trò hợp đồng. Biên nhận không đủ căn cứ đổi NTH. Khi có yêu cầu hoàn, trước hết cần xác định loại khoản hoàn và căn cứ người có quyền nhận; sau đó mới kiểm tra giao dịch, tài khoản và hồ sơ liên quan. Không mặc định hoàn cho Hải hay Trang khi đề chưa nêu loại hoàn và quy tắc.

</details>

### Bài 2 — hai người đóng, một thông báo lặp

Nghĩa vụ P2 là 10.000.000. Sản phẩm giả lập cho phép nộp một phần và cộng các khoản hợp lệ. Giao dịch G21 do Mai đóng 4.000.000; G22 do Sơn đóng 6.000.000. Cả hai đã nhận và phân bổ đúng P2. Kênh gửi lại thông báo thành công của chính G21, không có dòng tiền mới. Không có hoàn, đảo hoặc phí kênh.

Yêu cầu: tính thu gốc, phân bổ, thiếu phí; nêu cách lưu thông báo lặp và điều không được kết luận về hiệu lực hợp đồng.

<details>
<summary>Đối chiếu bài 2</summary>

Thu gốc là 10.000.000; phân bổ có hiệu lực vào P2 là 10.000.000; thiếu phí bằng 0. Thông báo lặp được gắn với G21, không cộng thêm 4.000.000. Giữ đúng hai người đóng ở hai giao dịch. Có thể kết luận nghĩa vụ P2 đã đủ theo dữ kiện, nhưng không tự kết luận toàn bộ điều kiện hiệu lực hợp đồng đều đã thỏa.

</details>

### Bài 3 — chuyển khoản gộp thiếu chỉ dẫn

Công ty C chuyển 18.000.000; ngân hàng đã xác nhận nhận tiền. Nội dung ghi “đóng cho ba hợp đồng H31, H32, H33” nhưng không ghi số tiền từng hợp đồng. Phí cần theo dõi lần lượt là 5.000.000, 7.000.000 và 8.000.000. Quy tắc giả lập cho phép thanh toán gộp khi có chỉ dẫn hợp lệ, nhưng cấm tự chọn thứ tự phân bổ khi thiếu tiền. Hồ sơ đóng hộ đã đủ; không có khoản thu khác.

Yêu cầu:

1. Có được tự phân bổ đủ H31, H32 rồi đưa phần còn lại cho H33 không?
2. Tổng thiếu so với cả ba nghĩa vụ là bao nhiêu?
3. Trạng thái và bước tiếp theo nên là gì?

<details>
<summary>Đối chiếu bài 3</summary>

Không. Tổng nghĩa vụ là 20.000.000; khoản nhận 18.000.000 nên còn chênh 2.000.000, nhưng chưa được gán số thiếu đó riêng cho H33. Theo quy tắc đã cho, giữ khoản thu nhận được ở trạng thái chờ chỉ dẫn phân bổ hoặc trạng thái tương đương có kiểm soát. Yêu cầu bổ sung chỉ dẫn qua quy trình được phép; ghi người chịu trách nhiệm và thời hạn xử lý. Không xóa khoản tiền đã nhận và không tự đánh dấu bất kỳ hợp đồng nào đủ phí.

</details>

### Bài 4 — đổi bên mua và yêu cầu hoàn

H4 có BMBH là Đức đến hết 14/10/2026; quyết định hợp lệ ghi nhận BMBH là Hạnh từ 15/10/2026. Tâm đã đóng hộ 8.000.000 ngày 10/10/2026. Ngày 20/10, Tâm yêu cầu “hủy hợp đồng và hoàn vào tài khoản bạn tôi”. Không có ủy quyền dịch vụ hợp đồng cho Tâm. Đề bài không cung cấp loại khoản hoàn, điều kiện sản phẩm hoặc quyết định hoàn.

Yêu cầu: xác định người đóng, BMBH tại ngày thu, BMBH hiện tại; nêu xử lý phù hợp với yêu cầu của Tâm và những gì chưa thể quyết định.

<details>
<summary>Đối chiếu bài 4</summary>

Người đóng lịch sử là Tâm; BMBH tại ngày thu là Đức; BMBH từ 15/10 là Hạnh. Không sửa quá khứ thành Hạnh đã đóng. Tâm chưa chứng minh thẩm quyền yêu cầu hủy hợp đồng; không xử lý hủy chỉ vì Tâm có biên nhận. Có thể tiếp nhận để giải thích, xác minh và hướng dẫn đúng quy trình. Chưa xác định được có khoản nào được hoàn, số tiền bao nhiêu, ai có quyền nhận hoặc được chuyển đến tài khoản nào. Không chuyển cho bạn Tâm theo cuộc gọi.

</details>

### Bài 5 — quyền lợi và người đóng hộ

Dữ liệu độc lập: V1 có hiệu lực tại ngày sự kiện của H5, hạn mức năm 50.000.000; V2 tăng lên 80.000.000 nhưng có hiệu lực sau sự kiện. Theo V1, chi phí hợp lệ trừ khấu trừ 1.000.000 rồi giới hạn theo số dư chung. Đã chi 20.000.000, đang giữ chỗ hợp lệ 5.000.000 cho hồ sơ khác. Hồ sơ HS5 có chi phí hợp lệ 30.000.000, không có giới hạn phụ. Toàn bộ điều kiện phạm vi khác đã đạt. Người được nhận theo hồ sơ là Ngọc; người đóng phí là Quân. Một hóa đơn bổ sung được xác minh là chứng từ của chính HS5, không phải yêu cầu mới; tổng chi phí hợp lệ 30.000.000 đã bao gồm hóa đơn này.

Yêu cầu: chọn phiên bản, tính mức có thể giữ chỗ thêm tại thời điểm xét, xử lý chứng từ bổ sung và xác định có thể trả cho Quân chỉ vì Quân đóng phí không.

<details>
<summary>Đối chiếu bài 5</summary>

Dùng V1. Số còn có thể giữ chỗ là 50.000.000 − 20.000.000 − 5.000.000 = 25.000.000. Sau khấu trừ, HS5 còn 29.000.000; theo thứ tự tính đã cho, mức có thể giữ chỗ thêm là 25.000.000. Chứng từ bổ sung liên kết HS5, không tạo yêu cầu mới hoặc giữ chỗ thêm lần nữa. Người nhận theo dữ kiện là Ngọc, không tự chuyển cho Quân. Nếu dữ kiện về người nhận thay đổi thì phải xác minh theo quy trình, không lấy lịch sử thu phí thay thế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên chủ tài khoản chuyển tiền không đủ để xác định BMBH?
2. Người được ủy quyền đóng phí có mặc nhiên được đổi email nhận thông báo hợp đồng không?
3. Hai lần đóng bằng nhau từ cùng người có luôn là giao dịch trùng không?
4. Vì sao cần tách “đã nhận tiền” khỏi “đã phân bổ”?
5. Khi đổi BMBH, có sửa người đóng của các giao dịch cũ không?
6. Một khoản hoàn được phê duyệt có nên coi ngay là đã chuyển thành công không?
7. Người đóng bổ sung chứng từ cho hồ sơ bồi thường có làm phát sinh hạn mức mới không?
8. Khi hai hồ sơ cùng dùng một hạn mức, việc ai đóng phí có quyết định hồ sơ nào được dùng hạn mức không?

<details>
<summary>Gợi ý trả lời</summary>

1. Đây là bằng chứng nguồn thanh toán của giao dịch; vai trò BMBH phải dựa vào hồ sơ hợp đồng có hiệu lực.
2. Không. Phải kiểm tra phạm vi ủy quyền và quyền của hành động đổi liên hệ.
3. Không. Cần đối chiếu tham chiếu nguồn, dòng tiền và bằng chứng, không chỉ tên và số tiền.
4. Có tiền nhưng chưa xác định đúng nghĩa vụ thì chưa thể kết luận nghĩa vụ đó đã được đáp ứng.
5. Không. Giữ lịch sử đúng sự kiện, chỉ cập nhật vai trò theo căn cứ và mốc hiệu lực.
6. Không. Phê duyệt, gửi lệnh và chi thành công là các trạng thái cần phân biệt.
7. Không. Phải kiểm chứng, liên kết hồ sơ gốc và kiểm soát trùng.
8. Không. Phải dùng quy tắc sản phẩm, hồ sơ, sổ hạn mức và kiểm soát xử lý đồng thời.

</details>

## Checklist nghiệm thu

### Vai trò và thẩm quyền

- [ ] Định nghĩa riêng BMBH, NĐBH, NTH, người đóng, người thao tác và chủ nguồn khi cần.
- [ ] Nêu được chủ thể nào giữ từng vai trò và tại thời điểm nào.
- [ ] Không tự cấp quyền hợp đồng từ biên nhận thanh toán.
- [ ] Đã xác định điều kiện đóng hộ theo sản phẩm, kênh và loại nguồn tiền.
- [ ] Phạm vi ủy quyền thanh toán, trích tiền và dịch vụ hợp đồng được tách biệt.

### Tiền, phân bổ và chứng từ

- [ ] Mỗi khoản thu có mã và tham chiếu nguồn để nhận diện trùng.
- [ ] Mỗi phân bổ chỉ rõ hợp đồng, nghĩa vụ và số tiền.
- [ ] Có quy tắc cho thiếu, thừa, nộp trước, gộp và tiền chưa xác định.
- [ ] Không bù giữa các hợp đồng chỉ vì cùng người đóng.
- [ ] Tách nhận tiền, đối soát, phân bổ, đủ phí và đánh giá hiệu lực.
- [ ] Có cách bảo toàn tiền và theo dõi khoản chờ chưa xử lý.
- [ ] Chứng từ kênh, chứng từ thu và xác nhận hợp đồng không bị dùng thay nhau.

### Dữ liệu, thay đổi và chi tiền

- [ ] Thông báo đến đúng người với đúng phạm vi dữ liệu.
- [ ] Không lưu bí mật thanh toán trong hồ sơ hoặc nhật ký nghiệp vụ.
- [ ] Thay đổi BMBH có căn cứ và lịch sử hiệu lực độc lập với người đóng.
- [ ] Hoàn, đảo và chi quyền lợi có phân loại, người nhận được xác minh và kiểm soát lặp.
- [ ] Điều chỉnh không xóa giao dịch hoặc quyết định gốc.
- [ ] Người tiếp nhận khiếu nại không tự quyết tranh chấp bằng cách sửa vai trò.
- [ ] Khi liên quan bồi thường, dùng phiên bản tại ngày sự kiện và kiểm soát hồ sơ bổ sung, yêu cầu trùng, hạn mức chung.
- [ ] Các quy tắc chưa rõ có người phụ trách xác nhận, không được lấp bằng giả định ngầm.

**Điểm chốt:** theo tiền để đối soát giao dịch; theo vai trò và căn cứ có hiệu lực để xác định quyền. Hai đường này phải liên kết được nhưng không được gộp thành một.

## Tài liệu tham khảo

Các nguồn chính thức được đối chiếu để xây dựng phần phân biệt vai trò và ví dụ về kênh thanh toán:

1. [Luật Kinh doanh bảo hiểm, văn bản hợp nhất số 31/VBHN-VPQH ngày 13/03/2026](https://vanban.chinhphu.vn/?classid=2629&docid=217203&pageid=27160): mở văn bản đính kèm, tra khoản 24–28 Điều 4, Điều 21 và Điều 28 cho khái niệm, nghĩa vụ và chuyển giao; bản đọc đối chiếu cũng có trên [Công báo điện tử](https://congbaocdn.chinhphu.vn/180507251028987904/2026/3/30/469116-1774605511_v1_1774865125_signed.pdf).
2. [AIA Việt Nam — Điều khoản và điều kiện thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html): ví dụ điều kiện của một dịch vụ cụ thể đối với người dùng khác BMBH và nguồn thanh toán.
3. [Prudential Việt Nam — Kênh thanh toán phí bảo hiểm](https://www.prudential.com.vn/vi/cham-soc-khach-hang/kenh-thanh-toan-phi-bao-hiem/): ví dụ nội dung nhận diện khoản nộp và mục đích thanh toán.
4. [Prudential Việt Nam — Hướng dẫn thanh toán qua PRUOnline, cập nhật 12/11/2024](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/pruonline/huong-dan-thanh-toan-truc-tuyen-qua-website-pruonline.pdf.coredownload.inline.pdf): ví dụ tách thông tin người đóng khỏi lựa chọn hợp đồng.

Các quy trình đề xuất, bảng dữ liệu và toàn bộ bài tính trong bài là phần tổng hợp phục vụ học tập. Khi đưa vào hệ thống thật, phải xác nhận văn bản áp dụng, điều khoản đúng sản phẩm và phiên bản quy trình của kênh; không coi ví dụ của một doanh nghiệp là quy định chung.
