# Xác định điều kiện khách hàng, kênh, khu vực và phương thức trả tiền

> **Trọng tâm:** Đặc tả điều kiện khách hàng, kênh, khu vực và phương thức trả tiền bằng đúng chủ thể, phạm vi và bằng chứng của lần mua. **Nguyên tắc cốt lõi:** Đủ điều kiện không đồng nghĩa đã có suất hay đã thu tiền; mọi thay đổi trước cam kết phải được đánh giá nhất quán, còn hoàn sau mua bám quyền và phân bổ lịch sử.

## Mục tiêu học tập

- Phân biệt vai trò người đặt, người nhận và chủ phương tiện để xác định đúng đối tượng hưởng chương trình.
- Thiết kế hợp đồng cho bốn chiều điều kiện, nêu nguồn xác nhận, phạm vi, mốc xét và kết quả PASS/FAIL/UNKNOWN.
- Tính khoản giảm, nghĩa vụ và phân bổ từng dòng khi đổi kênh, địa chỉ hoặc nguồn trả trước chấp nhận.
- Kiểm chứng việc giữ suất, tranh hàng cuối, yêu cầu gửi lại và phản hồi cũ mà không tạo cam kết trùng.
- Xác định quyền hoàn từng phần từ tiền đã trả và chính sách đã nhận, không chạy lại điều kiện của giao dịch mới.

Một mã giảm giá có thể đang còn hạn, giỏ đã vượt ngưỡng và sản phẩm đều thuộc danh sách áp dụng nhưng khách vẫn không được giảm. Chương trình có thể chỉ dành cho thành viên đang hoạt động, đơn tạo trên ứng dụng, địa chỉ nhận thuộc một vùng nhất định và số tiền được trả bằng phương thức đủ điều kiện. Nếu bốn phạm vi này chỉ được ghi bằng các nhãn như “khách VIP”, “online”, “nội thành”, “thẻ”, đội phát triển và kiểm thử có thể cùng làm đúng theo cách hiểu riêng nhưng tạo ra bốn kết quả khác nhau.

Bài học tập trung vào việc biến những nhãn đó thành điều kiện có nguồn dữ kiện, cấp áp dụng, thời điểm đánh giá và kết quả kiểm chứng được. Đối tượng cuối cùng không phải là một mã giảm giá đứng riêng, mà là **quyền nhận một lợi ích trên đúng dòng mua trong đúng lần giao dịch**. Các chương trình, mã vùng, số tiền, thời hạn và chính sách trong bài đều là dữ kiện giả định để thực hành đặc tả, không phải quy định pháp luật hoặc mặc định của một nền tảng bán hàng.

## 1. Đặt hợp đồng điều kiện trước khi viết câu “được áp dụng”

Một điều kiện tốt phải trả lời ít nhất bảy câu hỏi:

1. Điều kiện xét người nào, giao dịch nào hoặc phần hàng nào?
2. Giá trị hợp lệ là những giá trị nào và “không thuộc danh sách” có ý nghĩa gì?
3. Nguồn nào có quyền xác nhận giá trị đó?
4. Khi thiếu hoặc chưa xác minh được dữ kiện, kết quả là gì?
5. Điều kiện được xét ở thời điểm nào và được giữ đến lúc nào?
6. Nếu dữ kiện thay đổi, cần tính lại tiền hay chỉ cập nhật thông tin hiển thị?
7. Kết quả nào được lưu để sau này giải thích việc thu tiền, hủy và hoàn từng phần?

Ví dụ, câu “áp dụng cho thành viên dùng ứng dụng, giao nội thành, trả bằng thẻ” chưa xác định được đơn tạo trên web rồi mở lại bằng ứng dụng có hợp lệ hay không. Câu đó cũng chưa nói số dư ví nội bộ cộng với thẻ có được xem là trả bằng thẻ không, hoặc một địa chỉ chưa chọn phường có đủ bằng chứng để kết luận thuộc vùng giao.

Có thể thay câu trên bằng hợp đồng rõ hơn:

| Chiều điều kiện | Hợp đồng minh họa |
|---|---|
| Khách hàng | Tài khoản được dịch vụ thành viên xác nhận đang hoạt động tại lúc chấp nhận đơn; không suy từ nhãn lưu trên thiết bị |
| Kênh | Lần yêu cầu nhận đơn phát sinh từ kênh ứng dụng đã được hệ thống xác thực; không suy từ trang khách truy cập đầu tiên |
| Khu vực | Địa chỉ giao đã chuẩn hóa thuộc tập vùng Z1 hoặc Z2 theo bản đồ vùng V3; phải đủ dữ kiện để ánh xạ |
| Phương thức trả tiền | Toàn bộ nghĩa vụ thanh toán của đơn dùng phương thức thẻ CARD-E đã xác nhận đủ điều kiện; không kết hợp nguồn khác trong chương trình mẫu |

Bốn hàng này nối bằng **AND**. Trong riêng hàng khu vực, Z1 và Z2 nối bằng **OR**. “Khách đạt một trong bốn hàng” là một chương trình khác hoàn toàn, dù tên tiếp thị có thể rất giống nhau.

## 2. Tách quyền khách hàng khỏi nhãn hiển thị và lịch sử chưa chốt

### 2.1. Khách nào là đối tượng được xét?

Người xem trang, tài khoản đặt đơn, người nhận hàng và chủ phương tiện thanh toán có thể khác nhau. Đặc tả cần chỉ rõ vai trò được xét, không dùng một trường `customer` để bao hết.

| Cách gọi | Câu hỏi phải chốt | Ví dụ hệ quả |
|---|---|---|
| Thành viên | Xét tài khoản đặt đơn hay người nhận; trạng thái nào được chấp nhận? | Người nhận là thành viên không tự làm tài khoản khách vãng lai đủ quyền |
| Khách mới | Chưa có đơn được nhận, đơn đã trả hay đơn đã giao; xét trong cửa hàng nào? | Một đơn đang chờ trả tiền có thể phải chiếm quyền “lần đầu” |
| Nhóm khách | Nhóm do đâu xác nhận; hiệu lực từ lúc nào; có chồng nhóm không? | Không tự cho giá thành viên chỉ vì khách chọn nhãn nhóm |
| Khách được mời | Danh sách tài khoản hay danh sách liên hệ; mã có được chuyển nhượng? | Mã công khai không làm mọi người thành người được mời |
| Hạn mức mỗi khách | Đếm đơn, lần dùng hay lượng hàng; có tính quyền đang giữ? | Hai yêu cầu song song không được cùng tiêu quyền một lần |

Trong chương trình chính ở mục 8, chỉ xét thành viên đang hoạt động. Không thêm điều kiện “khách mới” vào chương trình đó. Nếu cần mở rộng thành “thành viên mới”, phải thêm một điều kiện riêng và xác định thế nào là mới.

### 2.2. “Chưa thấy lịch sử” không đồng nghĩa “chưa từng mua”

Giả sử chương trình độc lập NEW-1 chỉ cho một quyền dùng đầu tiên trên mỗi tài khoản. Nếu đơn chờ thanh toán không được tính và cũng không giữ quyền, khách có thể tạo nhiều đơn trước khi trả tiền. Cách đặc tả nhất quán hơn là phân biệt:

- Chưa có giao dịch tính dùng và chưa có quyền đang giữ: có thể xin giữ một quyền.
- Có quyền đang giữ còn hạn: yêu cầu mới không tạo thêm quyền thứ hai.
- Có giao dịch đã tính dùng: không được dùng NEW-1 lần nữa theo chính sách mẫu.
- Yêu cầu cũ gửi lại: trả về giao dịch đã có, không xin quyền mới.
- Đơn hết hạn: khôi phục quyền hay không phải là quy tắc được ghi rõ, không suy từ việc giải phóng tồn.

Không mặc định hủy hoặc hoàn tiền sẽ khôi phục tư cách khách mới. Đây là ba đối tượng khác nhau: lịch sử mua, lượng tồn đang giữ và quyền khuyến mãi. Mỗi đối tượng cần quy tắc chuyển trạng thái riêng.

### 2.3. Chọn mốc kiểm tra và quyền đã cam kết

Nếu khách đang là thành viên lúc nhận đơn nhưng bị hết hạn sau đó, đơn cũ có bị mất ưu đãi không? Trong chính sách mẫu của bài, **không**: trạng thái khách được chốt tại lúc chấp nhận đơn và được lưu trong căn cứ của giao dịch. Một yêu cầu mua mới sau khi hết tư cách phải được xét lại theo dữ kiện mới.

Ngược lại, một giỏ chưa được chấp nhận không có quyền bảo lưu vô hạn. Khi khách đăng xuất, đổi tài khoản hoặc trạng thái thành viên được cập nhật trước điểm nhận đơn, giỏ phải được tính lại phần quyền và tiền bị ảnh hưởng. Nếu tổng thay đổi thì khách phải thấy và xác nhận tổng mới trước khi tạo cam kết.

Không cần lưu mọi thông tin cá nhân để chứng minh quyền. Hồ sơ nghiệp vụ chỉ cần định danh phù hợp, kết quả đủ quyền, phiên bản quy tắc, thời điểm và tham chiếu bằng chứng cần thiết. Không đưa dữ liệu nhạy cảm của người mua vào thông báo từ chối công khai.

## 3. Xác định kênh ở đúng sự kiện, không từ dấu vết tiếp thị

### 3.1. Kênh khám phá, kênh nhận đơn và kênh thanh toán khác nhau

Khách có thể xem quảng cáo trên mạng xã hội, mở web để thêm hàng, đăng nhập ứng dụng để nhận đơn rồi trả tiền qua trang của bên thanh toán. Một chương trình “chỉ trên ứng dụng” cần chọn rõ đang nói tới mốc nào.

| Mốc | Ví dụ dữ kiện | Có đủ để kết luận đơn ứng dụng không? |
|---|---|---|
| Nguồn giới thiệu | Liên kết quảng cáo, chiến dịch tiếp thị | Không, chỉ là đường khách đến |
| Thêm giỏ | Giỏ đầu tiên được tạo trên web | Chỉ đủ nếu chính sách dùng mốc thêm giỏ |
| Yêu cầu nhận đơn | Yêu cầu hợp lệ được nhận qua kênh APP | Là căn cứ của chương trình mẫu |
| Chuyển sang thanh toán | Khách rời ứng dụng tới trang trả tiền | Không tự biến đơn APP thành đơn WEB |
| Hỗ trợ sau mua | Nhân viên mở đơn trong công cụ chăm sóc | Không đổi kênh lịch sử của đơn |

Một tham số khách tự gửi có tên “APP” không tự tạo quyền mua của kênh APP. Đặc tả cần nêu nguồn có thẩm quyền xác nhận kênh, nhưng không cần biến bài toán nghiệp vụ thành hướng dẫn cơ chế xác thực kỹ thuật.

### 3.2. Kênh được phép không đảm bảo mọi quyền khác

Nếu cả APP và WEB đều được mở bán nhưng ưu đãi chỉ cho APP, đơn WEB có thể vẫn mua được với giá không ưu đãi. “Không đủ điều kiện mã” không mặc định là “không được mua sản phẩm”. Hệ thống phải tách:

- Quyền xem và đặt mua lựa chọn bán.
- Quyền tham gia một chương trình.
- Giá nền của kênh.
- Khoản giảm do chương trình.

Ví dụ, giá nền trên APP và WEB trong ca mẫu đều như nhau. Đơn WEB mất khoản giảm 100.000đ nhưng không bị thay bằng một giá nền khác. Nếu cửa hàng thực sự có bảng giá theo kênh, cần chọn đúng bảng giá trước, rồi mới xét khả năng kết hợp với chương trình.

### 3.3. Đổi kênh cần giữ đúng ý định giao dịch

Trước chấp nhận, chuyển từ APP sang WEB tạo ngữ cảnh tính quyền mới. Sau chấp nhận, khách mở lại cùng đơn trên WEB chỉ để trả tiếp không tự tạo đơn mới và không tự mất quyền đã được nhận trên APP.

Nếu khách muốn thay hàng hoặc lượng trên đơn đã nhận, đó là yêu cầu sửa giao dịch, không còn là một giỏ mới chỉ cần thay trường kênh. Cần chính sách sửa đơn rõ ràng; không lấy thao tác mở màn hình làm căn cứ âm thầm tính lại tiền lịch sử.

## 4. Khu vực phải gắn với phạm vi mua và bản đồ vùng có phiên bản

### 4.1. Địa chỉ nào quyết định quyền?

“Khách ở miền Nam” có thể là địa chỉ tài khoản, địa chỉ giao, địa chỉ thanh toán hoặc vị trí thiết bị. Mỗi cách chọn tạo tập khách khác nhau. Trong chương trình mẫu, chỉ địa chỉ nhận hàng đã chuẩn hóa quyết định vùng ưu đãi.

Không dùng IP, ngôn ngữ giao diện hoặc vị trí kho thay cho nơi nhận khi chính sách nói về vùng giao. Khách có thể đang du lịch, mua quà hoặc nhận tại một điểm lấy hàng. Nếu chương trình có quy tắc riêng cho nhận tại điểm, phải định nghĩa vùng của điểm đó, không ghép địa chỉ nhà của khách vào một cách ngầm định.

### 4.2. Thiếu địa chỉ, không ánh xạ được và ngoài vùng là ba kết quả khác

- **Thiếu dữ kiện:** Khách chưa nhập đủ phần địa chỉ cần cho quyết định. Nêu cần bổ sung gì, chưa cam kết khoản giảm theo vùng.
- **Chưa xác minh được:** Dữ kiện đã nhập nhưng dịch vụ vùng chưa trả kết quả có căn cứ. Có thể cho thử lại hoặc giữ giỏ, không tự coi là ngoài vùng hay đủ vùng.
- **Ngoài phạm vi:** Đã ánh xạ thành công và vùng không thuộc tập cho phép. Có thể kết luận không được hưởng ưu đãi vùng đó.

Nếu một chương trình không có ràng buộc vùng, không ép khách nhập thêm dữ liệu chỉ để đánh giá một điều kiện không tồn tại. Việc thu thập đầu vào phải tương xứng với quyết định cần đưa ra.

### 4.3. Tách điều kiện ưu đãi khỏi khả năng giao

Địa chỉ thuộc Z1 có thể đủ quyền giảm nhưng hiện không có phương án giao cho sản phẩm cồng kềnh. Ngược lại, địa chỉ Z3 có thể giao được nhưng không nằm trong vùng ưu đãi.

| Vùng ưu đãi | Khả năng giao | Kết quả cần thể hiện |
|---|---|---|
| Đạt | Có phương án phù hợp | Tiếp tục xét các điều kiện khác của chương trình và giỏ |
| Đạt | Không có phương án | Không nhận đơn với phương án hiện tại, dù quyền chương trình có thể đạt |
| Không đạt | Có phương án | Có thể mua không dùng ưu đãi sau khi khách xác nhận tiền mới |
| Chưa xác định | Chưa xác định | Yêu cầu bổ sung hoặc chờ kiểm tra, không hứa tổng cuối |

Với giỏ giao nhiều nơi, cần chỉ rõ chương trình xét từng nhóm giao hay toàn bộ đơn. Trong chính sách giả định nhiều địa chỉ, nếu ưu đãi chỉ cho các dòng giao Z1 thì không được lấy một dòng Z1 để cho toàn bộ dòng giao Z3 hưởng giảm. Điều kiện đóng góp ngưỡng, phần hưởng và phần phân bổ có thể khác nhau nhưng phải được chỉ ra riêng.

### 4.4. Bản đồ vùng thay đổi sau mua

Lưu mã vùng và phiên bản bản đồ đã dùng lúc chấp nhận. Bản đồ vùng V4 ra sau không tự thay quyền của đơn đã nhận theo V3. Nếu khách chủ động đổi nơi nhận sau mua, việc bảo lưu hay điều chỉnh ưu đãi thuộc chính sách sửa đơn; cần tính và xác nhận điều chỉnh riêng, không cập nhật trực tiếp khoản đã thu như thể chưa từng giao dịch.

## 5. Phương thức trả tiền: chọn phương tiện chưa phải có bằng chứng đủ quyền

### 5.1. Xác định chương trình yêu cầu loại bằng chứng nào

Một ưu đãi có thể xét COD, thẻ, ví, tài khoản ngân hàng hoặc một nhóm phương tiện được xác nhận. “Thẻ” cũng chưa đủ nếu điều kiện thực tế chỉ chấp nhận một nhóm thẻ nhất định. Đặc tả cần nêu đúng mức phân loại phục vụ quyết định và nguồn xác minh.

Không đưa số thẻ đầy đủ hoặc thông tin bảo mật vào hồ sơ khuyến mãi. Bằng chứng nghiệp vụ có thể là mã phương thức, kết quả xác minh nhóm đủ quyền và tham chiếu kiểm chứng. Giao diện chỉ trình bày mức thông tin được phép công bố.

| Trạng thái dữ kiện | Ý nghĩa đối với quyền khuyến mãi |
|---|---|
| Chưa chọn phương thức | Chưa thể kết luận điều kiện phương thức |
| Đã chọn nhóm “thẻ” | Có thể mới là ý định, chưa đủ cho chương trình đòi nhóm xác minh |
| Đã xác minh phương tiện thuộc nhóm hợp lệ | Đạt điều kiện phương tiện, vẫn phải xét tiền, hạn và các chiều khác |
| Đã gửi yêu cầu trả tiền | Chưa có nghĩa thanh toán thành công |
| Có bằng chứng thu thành công | Đã có sự kiện tiền thực tế; xử lý theo đơn và quyền đã nhận |
| Kết quả chưa rõ | Theo dõi và đối soát, không tạo yêu cầu thu mới chỉ vì chờ lâu |

Trong chương trình chính, CARD-E phải được xác minh đủ quyền trước khi nhận đơn ưu đãi. Sau khi đơn được nhận, thu tiền vẫn có thể thất bại hoặc chưa rõ. Không được ghi “đã thanh toán” chỉ vì điều kiện CARD-E đạt.

### 5.2. Phạm vi tiền dùng phương thức đủ điều kiện

Chương trình phải trả lời một câu rất cụ thể: cần trả bằng phương thức hợp lệ cho **toàn bộ nghĩa vụ**, toàn bộ tiền hàng, phần sau số dư hay chỉ tối thiểu một số tiền?

Ví dụ ca độc lập MIX-1: nghĩa vụ 930.000đ, số dư 200.000đ và thẻ 730.000đ.

- Nếu yêu cầu toàn bộ nghĩa vụ bằng thẻ, MIX-1 không đạt.
- Nếu yêu cầu phần còn lại sau số dư bằng thẻ, MIX-1 có thể đạt sau khi kiểm điều kiện khác.
- Nếu yêu cầu thẻ từ 800.000đ, MIX-1 không đạt dù tổng đơn lớn hơn ngưỡng.
- Nếu một giao dịch thẻ bị tách thành nhiều lần thu, phải chỉ rõ xét tổng giao dịch nào và khi nào được coi đủ; không tự nhân quyền ưu đãi theo mỗi lần thu.

Bài mẫu dùng quy tắc đầu tiên để tránh ẩn một chính sách nguồn tiền trong chữ “trả bằng thẻ”. Dùng số dư là một cách trả tiền, không phải khoản giảm giá bổ sung.

### 5.3. Tránh vòng lặp khi số tiền đủ điều kiện phụ thuộc chính ưu đãi

Giả sử chương trình yêu cầu số tiền thẻ từ 950.000đ, giảm 100.000đ, trong khi tổng trước giảm là 1.030.000đ và sau giảm là 930.000đ. Nếu không nêu cơ sở xét, hệ thống có thể vừa kết luận đạt theo số trước giảm vừa kết luận trượt theo số sau giảm.

Cần chọn một cơ sở rõ ràng, chẳng hạn nghĩa vụ trước ưu đãi đang xét nhưng sau các khoản giảm được kết hợp trước đó. Hoặc chương trình có thể yêu cầu nghĩa vụ sau ưu đãi đủ ngưỡng. Hai cách đều phải có ví dụ biên và chính sách được duyệt; không giải bằng việc lặp tính cho đến khi giao diện “ổn định”.

### 5.4. Đổi phương thức ở các giai đoạn khác nhau

Trước nhận đơn, đổi từ CARD-E sang COD làm điều kiện tiền trượt. Tính lại ưu đãi, tổng và phần tiền từng dòng, rồi yêu cầu xác nhận trước khi tạo đơn COD.

Sau nhận đơn, đổi phương thức không được âm thầm giữ cả ưu đãi cũ lẫn phương thức không đạt, cũng không được tự tăng khoản cần thu. Chương trình mẫu **không hỗ trợ đổi phương thức trên đơn đã nhận**. Khách có thể hoàn tất bằng CARD-E trong hạn hoặc yêu cầu kết thúc đơn theo quy trình, rồi tạo giao dịch mới nếu muốn. Đây là lựa chọn chính sách của ca mẫu, không phải quy tắc phổ quát.

## 6. Kết hợp bốn chiều bằng kết quả có ba trạng thái

### 6.1. Không dùng ô trống để đại diện cho “đạt”

Mỗi chiều trả về một trong ba kết quả:

- **PASS:** Có đủ bằng chứng và điều kiện thỏa.
- **FAIL:** Có đủ bằng chứng và điều kiện không thỏa.
- **UNKNOWN:** Thiếu dữ kiện, dữ kiện lỗi thời hoặc chưa kiểm chứng được.

Với chương trình nối bốn chiều bằng AND, toàn bộ PASS mới đủ điều kiện. Có FAIL thì chưa được áp dụng chương trình. Không có FAIL nhưng còn UNKNOWN thì chỉ được trình bày kết quả dự kiến hoặc yêu cầu làm rõ, không cam kết khoản giảm. Nếu có cả FAIL lẫn UNKNOWN, kết luận hiện tại vẫn chưa đủ quyền nhưng không được gắn UNKNOWN thành một lý do từ chối chắc chắn.

Ví dụ tài khoản không là thành viên và địa chỉ chưa đủ dữ kiện: có thể nói cần tài khoản thành viên để dùng chương trình. Không được khẳng định “địa chỉ ngoài vùng” khi chưa ánh xạ được địa chỉ đó.

### 6.2. Điều kiện đạt chưa chắc còn quyền sử dụng

Sau bốn chiều còn có thời hạn, ngưỡng giỏ, tập hàng, hạn mức khách và ngân sách/chỉ tiêu chương trình nếu được quy định. Cần phân biệt:

1. Khách và ngữ cảnh **đủ điều kiện**.
2. Còn **quyền khả dụng** để giữ ưu đãi.
3. Quyền đã **được giữ cho ý định mua** trong một hạn cụ thể.
4. Đơn đã **được chấp nhận** với khoản giảm cụ thể.
5. Đã thu và sau đó đã hoàn bao nhiêu tiền.

Giao diện “bạn đủ điều kiện” không tự đảm bảo suất cuối vẫn còn lúc nhận đơn. Khi cùng tranh một suất, phải có một kết quả nhận quyền có thẩm quyền, không để hai lần kiểm tra độc lập cùng tạo cam kết vượt số còn lại.

### 6.3. Thông báo phải giúp khách chọn, không giả vờ sửa mọi điều kiện

Nếu khách chuyển từ COD sang CARD-E, chỉ điều kiện tiền được xử lý. Không hứa “đổi sang thẻ để chắc chắn giảm 100.000đ” khi tài khoản còn trượt tư cách hoặc chương trình chưa có suất. Thông báo có thể nói: “Chương trình yêu cầu CARD-E; quyền giảm sẽ được kiểm tra lại cùng các điều kiện còn lại trước xác nhận.”

Lý do nội bộ như trạng thái rà soát tài khoản hoặc nguyên nhân kiểm tra phương tiện không nhất thiết được công bố nguyên văn. Đặc tả tách mã lý do, nội dung cho khách và bằng chứng dành cho bộ phận được phép xem.

## 7. Hồ sơ quyết định và các điểm đánh giá lại

Một hồ sơ tối thiểu phục vụ phát triển, kiểm thử và chăm sóc cần có:

| Nhóm dữ kiện | Nội dung cần lưu hoặc tham chiếu |
|---|---|
| Chương trình | Mã, phiên bản điều kiện, thời hạn và chính sách bảo lưu/sửa đơn |
| Ý định mua | Mã yêu cầu, phiên bản giỏ, các dòng và lượng, lựa chọn bán, nơi nhận |
| Khách | Vai trò được xét, kết quả tư cách, nguồn/tham chiếu, mốc đánh giá |
| Kênh | Kênh có thẩm quyền của sự kiện nhận đơn, không chỉ nguồn giới thiệu |
| Vùng | Kết quả chuẩn hóa, vùng, bản đồ vùng, nhóm giao chịu tác động |
| Phương thức | Loại phương thức, kết quả xác minh đủ quyền, phạm vi tiền được trả bằng phương thức đó |
| Quyền ưu đãi | Kết quả từng chiều, suất/hạn mức được giữ, hạn giữ và kết quả dùng quyền |
| Tiền | Cơ sở ngưỡng, phần đủ quyền, khoản giảm, phân bổ từng dòng/lượng, phí và tổng được xác nhận |
| Sau mua | Số đã thu, lượng hủy/trả, nghĩa vụ hoàn đang mở, khoản hoàn đã xác nhận và tham chiếu chống lặp |

Không cần sao chép toàn bộ hồ sơ khách hoặc dữ liệu thanh toán vào mỗi dòng. Cần đủ dấu vết để chứng minh quyết định mà không lưu thừa dữ kiện nhạy cảm.

Các sự kiện cần phân tích lại gồm đổi tài khoản, cập nhật tư cách trước nhận đơn, chuyển kênh nhận đơn, đổi địa chỉ, đổi phương thức, sửa dòng/lượng, hết hạn báo giá hoặc nhận cập nhật quyền khả dụng. Không phải mọi sự kiện đều khiến toàn bộ giỏ phải được dựng lại, nhưng mọi kết quả sau tính lại phải thuộc cùng một ngữ cảnh nhất quán.

Ví dụ giỏ phiên bản 12 dùng Z1/CARD-E, phiên bản 13 đổi sang Z3/COD. Kết quả giảm của phiên bản 12 đến muộn không được gắn vào tổng phí của phiên bản 13. Hai con số cộng được về mặt số học vẫn có thể thuộc hai quyết định không tương thích.

## 8. Sản phẩm mẫu: thành viên đặt trên ứng dụng, giao đúng vùng và trả đúng phương thức

### 8.1. Dữ kiện cố định

Cửa hàng Mộc có chương trình MEMBER-APP-100 phiên bản P3 với chính sách sau:

- Tài khoản đặt đơn phải là thành viên ACTIVE tại thời điểm chấp nhận.
- Kênh chấp nhận đơn phải là APP đã xác minh.
- Một địa chỉ giao duy nhất đã chuẩn hóa thuộc Z1 hoặc Z2 theo bản đồ V3; sản phẩm phải giao được tới địa chỉ đó.
- Toàn bộ nghĩa vụ thanh toán dùng CARD-E đã xác minh đủ quyền; không dùng số dư hay phương thức kết hợp.
- Tiền hàng sau giảm trực tiếp ở dòng, trước MEMBER-APP-100, tối thiểu 900.000đ. Không có giảm trực tiếp ở ca này.
- Giảm cố định 100.000đ vào tiền hàng đủ quyền; cả A và B thuộc tập được hưởng. Phí giao 30.000đ không góp ngưỡng và không được giảm.
- Mỗi tài khoản tối đa một quyền đang giữ hoặc đã dùng. Tồn và quyền chương trình được giữ cùng lần chấp nhận đơn, không nhận một phần giỏ. Nếu không giữ đủ, không để lại một giữ quyền mồ côi.
- Đơn đã nhận giữ căn cứ ưu đãi và phải trả trong 15 phút tính từ điểm chấp nhận. Khi thu thành công trong hạn, chuyển quyền tạm thành quyền đã dùng; không hết hạn lại theo bộ đếm chờ tiền.
- Không hỗ trợ đổi phương thức hoặc sửa thành phần trên đơn đã nhận. Khi chấp thuận trả hàng sau giao, bảo lưu ưu đãi phần còn giữ; phí giao 30.000đ không hoàn trong tình huống mẫu. Trả hàng không khôi phục lượt chương trình.
- Tiền hiển thị đã bao trọn tiền hàng của ca; không có thuế cộng riêng, ngoại tệ hoặc nguồn trả khác.

Giỏ G12 của tài khoản K1 gồm hai A, mỗi chiếc 300.000đ và một B 400.000đ. K1 ACTIVE; yêu cầu nhận đơn đi qua APP; địa chỉ được xác nhận Z1; CARD-E đã được xác minh. Tồn A còn hai chiếc, B còn một chiếc; chương trình còn một suất chung. K2 cũng có một giỏ giống hệt, đủ cả bốn chiều và chưa dùng chương trình.

### 8.2. Tính quyền và tiền của giỏ đủ điều kiện

Bốn chiều của K1 đều PASS. Cơ sở ngưỡng là 2 × 300.000 + 400.000 = **1.000.000đ**, đạt ngưỡng 900.000đ. Phần giảm 100.000đ phân bổ theo tỷ trọng tiền hàng:

| Dòng | Tiền trước giảm chương trình | Tỷ trọng | Giảm phân bổ | Thực trả tiền hàng |
|---|---:|---:|---:|---:|
| A, lượng 2 | 600.000đ | 60% | 60.000đ | 540.000đ |
| B, lượng 1 | 400.000đ | 40% | 40.000đ | 360.000đ |
| Tổng tiền hàng | 1.000.000đ | 100% | 100.000đ | 900.000đ |

Tổng nghĩa vụ D1 = 900.000 + 30.000 = **930.000đ**, toàn bộ trả bằng CARD-E. Mỗi chiếc A có thực trả lịch sử 270.000đ trong ca này, không phát sinh phần dư cần phân xử.

Khoản giảm không thuộc về “phương thức thẻ” như một nguồn tiền riêng. Nó đã làm giảm nghĩa vụ tiền hàng từ 1.000.000đ xuống 900.000đ. CARD-E là cách trả toàn bộ 930.000đ còn phải trả, không được trừ thêm 100.000đ khi tạo yêu cầu thu.

### 8.3. Hai khách tranh suất và hàng cuối

K1 và K2 có thể cùng thấy PASS ở màn hình xem trước. Giả sử quyết định có thẩm quyền chấp nhận K1 trước, tạo D1 với một mã yêu cầu R1, giữ hai A, một B và một suất MEMBER-APP-100.

K2 không còn đủ quyền khả dụng và cũng không còn đủ tồn cho cùng giỏ. Không được tạo một đơn ưu đãi thứ hai hoặc thu 930.000đ cho K2 rồi mới tìm hàng sau. Trong chính sách không nhận một phần giỏ, K2 nhận kết quả không được chấp nhận với lý do và hành động phù hợp; không có lượng tồn hoặc suất mới bị giữ cho lần thất bại đó.

Khi K1 gửi lại R1 với cùng nội dung, hệ thống trả về D1 và trạng thái hiện tại. Không gia hạn 15 phút, không giữ thêm hàng, không dùng thêm một lượt và không tạo khoản thu thứ hai. Khi R1 được gửi với số lượng khác, xử lý xung đột nội dung; không gắn lượng tăng vào quyền đã chấp nhận.

### 8.4. Thu tiền và hoàn một phần

CARD-E xác nhận D1 được thu thành công 930.000đ trong hạn. D1 giao đủ hai A và một B. Sau đó K1 được chấp thuận trả một A, chưa có yêu cầu hoàn nào trước đó.

Nghĩa vụ hoàn tiền hàng là **270.000đ**, bám dòng A và lượng một trong giao dịch gốc. Cửa hàng không chạy lại ngưỡng trên một A + một B rồi thu hồi 100.000đ giảm cũ. Theo chính sách bảo lưu đã nêu, phần còn giữ là một A 270.000đ + B 360.000đ + phí giao 30.000đ = **660.000đ**.

Đối chiếu: 270.000 + 660.000 = 930.000đ. Chỉ khi bên thanh toán xác nhận khoản hoàn RF1 thành công mới ghi đã hoàn 270.000đ. Gửi lại yêu cầu hoặc nhận lặp kết quả RF1 không tăng lượng trả, lũy kế hoàn hoặc số lần dùng chương trình.

Nếu RF1 chưa rõ kết quả, vẫn phải giữ dấu vết nghĩa vụ đang xử lý; không coi 270.000đ đó là quyền hoàn còn trống để phát một lệnh hoàn mới cho cùng chiếc A.

### 8.5. Các nhánh độc lập trước khi nhận đơn

Những dòng dưới đây là các nhánh thử độc lập từ giỏ G12 ban đầu, không diễn ra nối tiếp sau D1:

| Thay đổi duy nhất | Quyền chương trình | Tiền cần trình bày và hành động |
|---|---|---|
| K1 không còn ACTIVE | FAIL khách | Tiền hàng 1.000.000đ, phí 30.000đ, tổng 1.030.000đ; nếu mua không dùng chương trình, cần xác nhận tổng mới |
| Yêu cầu nhận đơn từ WEB | FAIL kênh | Cùng tổng không ưu đãi 1.030.000đ; không suy quyền APP từ giỏ từng mở trong ứng dụng |
| Chưa xác định được vùng vì thiếu dữ kiện địa chỉ | UNKNOWN vùng | Chưa chốt quyền hoặc tổng cuối gắn phương án giao; yêu cầu hoàn thiện địa chỉ cần thiết |
| Địa chỉ Z3, vẫn có phương án giao phí 30.000đ | FAIL vùng | Tổng không ưu đãi 1.030.000đ, chỉ nhận sau khách xác nhận |
| COD thay CARD-E | FAIL phương thức | Tổng không ưu đãi 1.030.000đ; không nhận COD với khoản giảm cũ |
| Số dư 200.000đ và CARD-E phần còn lại | FAIL phạm vi nguồn trả | Chương trình không cho kết hợp; nếu mua không ưu đãi thì nghĩa vụ 1.030.000đ, số dư 200.000đ và phần thẻ 830.000đ sau xác nhận |
| B bị bỏ trước nhận đơn | FAIL ngưỡng | Tiền hàng 600.000đ, phí giả định vẫn 30.000đ, tổng 630.000đ; không giữ phân bổ giảm 60.000đ như đơn đã mua |

Không có một nhánh “khách đổi phương thức nhưng cứ thu tiền cũ rồi xử lý sau”. Việc khách xác nhận tiền mới phải đứng trước cam kết tương ứng.

### 8.6. Gói quy tắc đầu-cuối và lý do thiết kế

Bảng dưới là phần bàn giao có thể dùng trực tiếp để xây ca kiểm thử cho dữ kiện P3/G12. Mỗi hàng nêu tiền hoặc quyền phải quan sát, không chỉ nêu một nhãn “mã hợp lệ”. Các nhánh thay đổi trước nhận ở mục 8.5 và nhánh tiền đến sau kết thúc ở mục 9 vẫn độc lập với đường D1 đã giao dưới đây.

| Quy tắc | Given — Dữ kiện đã biết | When — Sự kiện | Then — Đầu ra và bằng chứng |
|---|---|---|---|
| QT-01 — Đánh giá | G12, K1 ACTIVE, APP, Z1/V3, CARD-E đã xác minh, đủ ngưỡng | Tính quyền trước xác nhận | Bốn PASS, cơ sở 1.000.000đ, giảm 100.000đ, A/B nhận 60.000đ/40.000đ; tổng 930.000đ. Lưu P3, phiên bản G12, kết quả từng nguồn và phạm vi phương thức |
| QT-02 — Cam kết | K1 xác nhận G12/930.000đ; K2 đồng thời xin cùng hàng và suất cuối | Quyết định chấp nhận R1 của K1 có hiệu lực trước | Một D1 giữ hai A, một B và một suất; hạn chờ tiền 15 phút. K2 không được nhận cùng giỏ; giữ tạm của lần thất bại được kết thúc, không thu tiền cho K2 |
| QT-03 — Chống lặp | R1 đã tạo D1 | Nhận lại R1 cùng nội dung, hoặc R1 đổi lượng | Cùng nội dung trả đúng D1/trạng thái hiện tại, không giữ/thu/gia hạn thêm; khác nội dung báo xung đột. Bằng chứng gồm mã ý định và nội dung đã chấp nhận |
| QT-04 — Thu và thực hiện | D1 chưa bị kết thúc, CARD-E xác nhận thu thành công 930.000đ trong hạn | Ghi kết quả thu rồi giao đủ | Ghi một khoản thu, chuyển quyền tạm thành đã dùng theo P3 và giữ phân bổ A 540.000đ/B 360.000đ/phí 30.000đ; mở lại đơn trên WEB không đổi lịch sử APP |
| QT-05 — Nghĩa vụ sau mua | D1 đã giao đủ, một A được chấp thuận trả, chưa có hoàn trước đó | Lập RF1 | Gắn đúng dòng A/lượng một, quyền hoàn 270.000đ; phần còn giữ 660.000đ. RF1 đang chờ không được ghi đã hoàn hoặc phát nghĩa vụ mới cho cùng chiếc |
| QT-06 — Kết quả và quyền còn lại | RF1 đang xử lý | Nhận xác nhận thành công rồi nhận lại cùng kết quả | Một khoản hoàn thành công 270.000đ và một lượng trả; đối chiếu 270.000đ + 660.000đ = 930.000đ. Không khôi phục lượt P3, không xét lại tư cách/vùng/thẻ hiện hành để sửa khoản hoàn |

**Vì sao chọn thiết kế này?**

1. **Chọn đúng sự kiện và chủ thể:** ACTIVE của tài khoản đặt và APP của lần nhận đơn trả lời được quyền giao dịch; nhãn người nhận hoặc nguồn quảng cáo không làm đổi kết quả. Kiểm thử có thể thay từng dữ kiện để chứng minh không dùng nhầm vai trò.
2. **Giữ kết quả ba trạng thái:** UNKNOWN dẫn đến bổ sung hoặc kiểm tra lại, không bị biến thành một khẳng định sai về khách, vùng hoặc phương tiện. Mã lý do nội bộ và thông điệp công khai được tách để không lộ thông tin dư thừa.
3. **Tách xác minh quyền với phân xử khả dụng:** QT-01 có thể PASS cho cả K1/K2, nhưng QT-02 chỉ cam kết trong giới hạn hàng và suất thật. Giữ quyền và tiền cùng dấu vết giao dịch tránh một bên giữ được mã nhưng không có hàng, hoặc ngược lại.
4. **Bảo toàn lịch sử tới lượng trả:** Phân bổ đã nhận đi cùng D1 nên QT-05 không phụ thuộc bản đồ V4, tư cách khách hết hạn hay giá đang bán. Kết quả tiền bất đồng bộ được đối chiếu bằng nghĩa vụ/tham chiếu, không phải bằng số lần nhân viên bấm thử lại.

**Ngoại lệ thiếu bằng chứng phương thức:** Với một giỏ mới giống G12 nhưng dịch vụ xác minh CARD-E chưa có kết quả, phương thức là UNKNOWN. Không lập D1 ưu đãi 930.000đ và không nhận thu với lời hứa sẽ kiểm sau. Giữ giỏ, nêu cần xác minh, hoặc cho khách chủ động chọn mua không P3 nếu các điều kiện mua thông thường cho phép và họ xác nhận tổng 1.030.000đ. Nếu khách đổi ý sang COD trong lúc chờ, phản hồi CARD-E cũ đến sau không được phục hồi khoản giảm vào ngữ cảnh COD.

## 9. Luồng quyết định, thời hạn và kết quả tiền đến muộn

```mermaid
flowchart TD
    A["Nhận ý định mua và phiên bản giỏ"] --> B{"Cùng mã yêu cầu đã có?"}
    B -- "Có, cùng nội dung" --> C["Trả giao dịch cũ và trạng thái hiện tại"]
    B -- "Có, khác nội dung" --> D["Báo xung đột; không tạo tác động mới"]
    B -- "Chưa có" --> E["Xác minh khách, kênh, vùng và phương thức"]
    E --> F{"Đủ bằng chứng cho bốn chiều?"}
    F -- "Không" --> G["Giữ chưa xác định; hỏi đúng dữ kiện hoặc kiểm tra lại"]
    F -- "Có" --> H{"Mọi điều kiện bắt buộc đều đạt?"}
    H -- "Không" --> I["Giải thích phần trượt; đề nghị tổng mới nếu được mua"]
    H -- "Có" --> J["Tính khoản giảm, phân bổ và tổng cần xác nhận"]
    J --> K["Khách xác nhận đúng lựa chọn và tổng"]
    K --> L{"Giữ đủ tồn và quyền ưu đãi tại điểm chấp nhận?"}
    L -- "Không" --> M["Không nhận giỏ; kết thúc mọi giữ tạm liên quan"]
    L -- "Có" --> N["Ghi đơn và căn cứ quyền, tiền, hạn thanh toán"]
    N --> O["Theo dõi thu, thực hiện đơn và nghĩa vụ hoàn theo lịch sử"]
```

Sơ đồ có 15 nút, trong đó việc trả lại giao dịch cũ đi riêng trước các quyết định nhận mới. Điều này không có nghĩa bỏ qua kiểm soát truy cập; nó chỉ nhấn mạnh rằng gửi lại cùng ý định không được xin thêm quyền ưu đãi.

Nếu D1 hết hạn mà chưa có bằng chứng trả thành công, việc kết thúc giữ phải có kết quả quyết định rõ ràng. Giả sử chính sách chương trình cho khôi phục suất sau hết hạn chưa thu: giải phóng hàng và quyền đúng một lần, đồng thời đánh dấu đơn đã kết thúc. Thông báo thu tiền đến sau đó không tự mở lại D1, lấy lại hàng từ K2 hoặc ghi dùng thêm suất.

Phải phân biệt hai ca:

- **Thông báo đến muộn nhưng bằng chứng cho thấy thu thành công trong hạn, và đơn chưa bị kết thúc theo một quyết định có thẩm quyền trái ngược:** xử lý theo trật tự và chính sách phân xử đã được đặc tả; không dùng thời gian nhận thông báo đơn thuần thay thời điểm sự kiện tiền.
- **Đơn đã được quyết định kết thúc, sau đó phát hiện tiền thực đã vào:** ghi đúng khoản thu thực tế và chuyển xử lý nghĩa vụ tiền theo chính sách; không âm thầm coi đơn đang hoạt động trở lại.

Trong nhánh thực hành thứ hai, nếu đơn kết thúc rồi nhận tiền 930.000đ và không còn quyền thực hiện, cửa hàng theo dõi một nghĩa vụ hoàn toàn bộ 930.000đ. Đây là khoản hoàn của tiền đến muộn, độc lập với khoản hoàn 270.000đ sau giao ở mục 8.4; không cộng hai nhánh vào cùng lịch sử D1.

## 10. Bộ tiêu chí nghiệm thu có thể quan sát

Mỗi ca nên nêu đầu vào đủ chi tiết để nhóm khác tái hiện mà không cần hỏi người viết đã “hiểu thành viên” hay “hiểu nội thành” theo nghĩa nào.

| Mã | Dữ kiện hoặc sự kiện kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| AC01 | G12, K1 ACTIVE, APP, Z1/V3, CARD-E đủ quyền | Bốn chiều PASS; cơ sở ngưỡng 1.000.000đ; giảm 100.000đ; tổng 930.000đ |
| AC02 | Người nhận ACTIVE nhưng tài khoản đặt đơn không đủ tư cách | Không lấy quyền người nhận thay tài khoản đặt; khoản giảm chưa được áp dụng |
| AC03 | Tài khoản chưa được xác minh tư cách | UNKNOWN khách, không mặc định PASS hoặc khẳng định chắc chắn không là thành viên |
| AC04 | Giỏ thêm bằng APP nhưng yêu cầu nhận đơn đi qua WEB | Không đạt điều kiện kênh của P3; nếu tiếp tục mua không mã, tổng mới phải được xác nhận |
| AC05 | Đơn đã nhận bằng APP, mở lại trên WEB để hoàn tất CARD-E | Không tự đổi kênh lịch sử, không tạo đơn hoặc khoản thu mới |
| AC06 | Thiếu dữ kiện để ánh xạ địa chỉ | UNKNOWN vùng; không hiển thị chắc chắn ngoài Z1/Z2 và không cam kết tổng cuối |
| AC07 | Địa chỉ đã xác minh Z3 nhưng giao được | Không hưởng MEMBER-APP-100; không nhầm với cấm mua hoặc không giao được |
| AC08 | Địa chỉ Z1 nhưng sản phẩm không có phương án giao | Không nhận đơn chỉ vì điều kiện vùng khuyến mãi đạt |
| AC09 | Khách mới chọn “thẻ”, chưa xác minh CARD-E | Chưa cam kết khoản giảm đòi nhóm phương tiện; tiếp tục bước xác minh thích hợp |
| AC10 | Số dư 200.000đ kết hợp CARD-E | Không đạt quy tắc toàn bộ nghĩa vụ bằng CARD-E; không gọi số dư là khoản giảm |
| AC11 | K1 đổi sang COD trước nhận đơn | Tính lại tổng không ưu đãi 1.030.000đ; không thu hoặc nhận theo 930.000đ cũ |
| AC12 | Hai khách đủ điều kiện cùng tranh một suất và lượng hàng cuối | Tối đa một giao dịch được nhận với các quyền đó; bên thua không có giữ mồ côi hay khoản thu mới |
| AC13 | R1 cùng nội dung gửi lại sau khi đã nhận D1 | Trả D1 và trạng thái hiện tại; không nhân đôi giữ, lượt dùng, khoản thu hoặc hạn 15 phút |
| AC14 | R1 gửi lại với lượng A khác | Phát hiện xung đột; không dùng quyền cũ để nhận lượng tăng |
| AC15 | Kết quả G12/Z1/CARD-E đến sau G13/Z3/COD | Không áp phần giảm cũ vào giỏ mới; thành phần tiền hiển thị thuộc cùng phiên bản |
| AC16 | D1 đã thu 930.000đ và giao đủ, chấp thuận trả một A | Nghĩa vụ hoàn 270.000đ; giữ 660.000đ gồm phí; không xét lại ngưỡng như giỏ mới |
| AC17 | RF1 chưa rõ rồi nhận thành công hai lần | Theo dõi cùng nghĩa vụ và tham chiếu; lũy kế hoàn chỉ 270.000đ, không xử lý lặp lượng trả |
| AC18 | Nhánh đơn đã kết thúc rồi có tiền thực 930.000đ | Không phục hồi hàng/quyền chương trình tự động; ghi thu thực và theo dõi nghĩa vụ hoàn phù hợp một lần |

Ngoài kiểm đúng tổng, cần kiểm các thành phần 60.000đ/40.000đ và thực trả 540.000đ/360.000đ. Hai lỗi phân bổ có thể bù nhau để tổng 930.000đ vẫn đúng nhưng làm sai khoản hoàn một chiếc A.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách viết đặc tả rõ hơn |
|---|---|---|
| Dùng nhãn thành viên từ giao diện làm bằng chứng cuối | Tài khoản hết quyền vẫn nhận giảm | Nêu nguồn xác nhận tư cách và mốc chốt |
| Người nhận đủ quyền thì người đặt cũng đủ quyền | Chuyển ưu đãi sai chủ thể | Định nghĩa vai trò khách được xét |
| Khách chưa có đơn hoàn tất nên không cần giữ lượt đầu | Nhiều đơn song song cùng dùng quyền một lần | Tính cả quyền đang giữ hợp lệ theo chính sách |
| Nguồn quảng cáo hoặc thiết bị quyết định kênh nhận đơn | Đơn web dùng ưu đãi ứng dụng sai phạm vi | Chọn sự kiện kênh và nguồn có thẩm quyền |
| Địa chỉ trống tương đương ngoài vùng | Từ chối sai hoặc yêu cầu khách đổi địa chỉ vô ích | Tách thiếu dữ kiện, chưa xác minh và không đạt |
| Thuộc vùng ưu đãi đồng nghĩa có thể giao | Nhận đơn không thể thực hiện | Kiểm riêng khả năng giao đúng lựa chọn bán |
| Chọn “thẻ” là đã đạt nhóm CARD-E và đã trả tiền | Báo tiền hoặc quyền chưa tồn tại | Tách ý định phương thức, xác minh nhóm, yêu cầu thu và kết quả tiền |
| Số dư trừ vào tiền là ưu đãi bổ sung | Thổi phồng lợi ích và làm sai hoàn nguồn | Tách nguồn trả khỏi khoản giảm nghĩa vụ |
| Trộn các kết quả từ phiên bản giỏ khác nhau | Giá, phí và quyền mỗi thứ đúng riêng nhưng sai khi ghép | Gắn ngữ cảnh quyết định và bỏ kết quả cũ không còn phù hợp |
| PASS điều kiện có nghĩa đã có suất | Hai khách cùng được hứa suất cuối | Kiểm và giữ quyền khả dụng tại điểm chấp nhận |
| Gửi lại yêu cầu thì xin lại quyền hoặc gia hạn | Nhân đôi quyền, giữ hàng lâu hơn cam kết | Nối mã ý định với nội dung và giao dịch đã có |
| Hoàn hàng là tính lại quyền bằng giỏ hiện tại | Thu hồi ưu đãi sai hoặc hoàn theo giá mới | Dùng dòng/lượng, phân bổ và chính sách lịch sử; kiểm lũy kế và nghĩa vụ đang chờ |

## Bài thực hành

### Bài 1. Phân biệt PASS, FAIL và UNKNOWN ở bốn chiều

Chương trình Q1 giảm 50.000đ cho tiền hàng từ 500.000đ, dành cho tài khoản GOLD đang hoạt động, yêu cầu nhận đơn từ APP, giao vùng N1 và toàn bộ nghĩa vụ dùng phương thức PAY-X đã xác minh. Bốn chiều nối AND. Mọi giỏ trong bài có tiền hàng 600.000đ, phí giao 20.000đ, đủ hàng và đủ suất. PAY-X chưa xác minh không được coi là đạt. Các ca độc lập:

| Ca | Tài khoản | Kênh nhận đơn | Vùng giao | Phương thức |
|---|---|---|---|---|
| A | GOLD hoạt động | APP hợp lệ | N1 đã xác minh | PAY-X đủ quyền |
| B | Không thuộc GOLD | APP hợp lệ | N1 đã xác minh | PAY-X đủ quyền |
| C | Chưa có kết quả tư cách | APP hợp lệ | N1 đã xác minh | PAY-X đủ quyền |
| D | GOLD hoạt động | WEB | N1 đã xác minh | PAY-X đủ quyền |
| E | GOLD hoạt động | APP hợp lệ | Thiếu phần địa chỉ cần ánh xạ | PAY-X đủ quyền |
| F | GOLD hoạt động | APP hợp lệ | N2 đã xác minh, vẫn giao được | PAY-X đủ quyền |
| G | GOLD hoạt động | APP hợp lệ | N1 đã xác minh | Khách chọn PAY-X nhưng chưa xác minh |

1. Ghi kết quả của bốn chiều cho từng ca.
2. Ca nào được chốt tổng có giảm, ca nào cần làm rõ, ca nào không đủ quyền theo dữ kiện đã biết?
3. Tính tổng có giảm và tổng không giảm khi phí đã biết là 20.000đ. Với ca E, không tự giả định phí cuối nếu phương án giao còn phụ thuộc địa chỉ.
4. Viết hành động cho khách ở ca F mà không nói cửa hàng không giao được.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. A: PASS/PASS/PASS/PASS. B: FAIL/PASS/PASS/PASS. C: UNKNOWN/PASS/PASS/PASS. D: PASS/FAIL/PASS/PASS. E: PASS/PASS/UNKNOWN/PASS. F: PASS/PASS/FAIL/PASS. G: PASS/PASS/PASS/UNKNOWN, theo thứ tự khách/kênh/vùng/phương thức.
2. Chỉ A đủ bốn chiều để tiếp tục chốt quyền và tổng có giảm, vẫn phải qua điểm nhận có thẩm quyền. C, E, G cần bổ sung hoặc xác minh điều kiện chưa biết, không được hứa chắc khoản giảm. B, D, F không đủ quyền theo dữ kiện đã xác minh. FAIL chương trình không tự có nghĩa cấm mua hàng.
3. Tổng có giảm khi đủ quyền: 600.000 − 50.000 + 20.000 = 570.000đ. Tổng không giảm với phương án giao phí 20.000đ đã biết: 620.000đ. E chưa có đủ địa chỉ cho quyết định vùng và có thể cả phí; chỉ trình bày thành phần đã biết, không đặt 570.000đ hay 620.000đ thành tổng cuối cam kết.
4. Có thể nói địa chỉ N2 vẫn nhận giao nhưng không thuộc vùng N1 của Q1; khách có thể tiếp tục không dùng Q1 sau khi xác nhận 620.000đ, hoặc sửa địa chỉ nếu đó là nơi họ thật sự muốn nhận. Không tự thay địa chỉ cho khách.

</details>

### Bài 2. Một phương thức đủ quyền và hai thời điểm thay đổi

Chương trình Q2 giảm 90.000đ cho giỏ gồm hai C, mỗi chiếc 250.000đ và một D 400.000đ. Cả ba đơn vị đều hưởng; giảm phân bổ theo tỷ trọng tiền hàng. Phí giao 30.000đ không giảm và không hoàn trong ca trả hàng. Tất cả điều kiện khách/kênh/vùng đều đạt. Q2 chỉ chấp nhận toàn bộ nghĩa vụ bằng thẻ PAY-C, không kết hợp nguồn khác. Khi trả hàng sau giao, bảo lưu ưu đãi phần giữ; không có thuế riêng, phí khác hay hoàn trước đó.

Ba nhánh sau độc lập:

- Nhánh I: trước nhận đơn, khách muốn dùng số dư 200.000đ và PAY-C trả phần còn lại. Khách vẫn muốn mua không Q2 nếu được thông báo tổng mới.
- Nhánh II: đơn đã nhận, thu đủ bằng PAY-C và giao đủ; chấp thuận trả một C.
- Nhánh III: trước nhận đơn, khách bỏ một C nhưng vẫn dùng PAY-C. Q2 đòi tiền hàng trước Q2 từ 900.000đ; phí vẫn 30.000đ.

1. Tính nghĩa vụ và phần giảm từng dòng của đơn đủ Q2 ban đầu.
2. Tính nghĩa vụ, số dư và phần PAY-C ở nhánh I; nêu thời điểm khách cần xác nhận.
3. Tính nghĩa vụ hoàn và phần còn giữ ở nhánh II; nêu vì sao không chạy lại ngưỡng 900.000đ.
4. Tính tiền nhánh III và giải thích vì sao khác kết quả còn giữ của nhánh II.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Tiền hàng 900.000đ; C đóng góp 500.000đ và D 400.000đ. Giảm C 50.000đ, giảm D 40.000đ. Thực trả dòng C 450.000đ, mỗi chiếc 225.000đ; D 360.000đ. Nghĩa vụ gồm phí là 450.000 + 360.000 + 30.000 = 840.000đ, toàn bộ bằng PAY-C.
2. Kết hợp nguồn trượt chính sách Q2. Nghĩa vụ không giảm là 930.000đ; số dư 200.000đ và PAY-C 730.000đ. Phải hiển thị mất khoản giảm, thành phần tiền và nguồn trả để khách xác nhận trước khi nhận giao dịch mới; không thu 730.000đ theo một tổng chưa được đồng ý.
3. Hoàn một C là 225.000đ theo lịch sử. Còn giữ một C 225.000đ + D 360.000đ + phí 30.000đ = 615.000đ; 225.000 + 615.000 = 840.000đ. Chính sách sau giao bảo lưu ưu đãi phần giữ, nên không dùng giỏ 650.000đ hiện tại để truy thu mã.
4. Nhánh III là giỏ chưa chấp nhận: tiền hàng 250.000 + 400.000 = 650.000đ, trượt ngưỡng Q2; tổng 680.000đ. Khác 615.000đ vì đây là quyết định mua mới không đủ mã, còn nhánh II xử lý quyền đã cam kết. Hai nhánh độc lập, không cộng tiền hoặc lượng với nhau.

</details>

### Bài 3. Giữ đúng quyền khi dữ kiện đến muộn và suất chỉ còn một

Chương trình Q3 giảm 100.000đ cho giỏ hai E giá 300.000đ/chiếc và một F giá 400.000đ. Phí giao 30.000đ; mọi số tiền không có thuế cộng riêng. Giảm phân bổ theo tỷ trọng tiền hàng, chính sách trả sau giao bảo lưu ưu đãi, phí không hoàn. Q3 yêu cầu ACTIVE, APP, vùng Z1 và toàn bộ tiền bằng CARD-E đủ quyền. Còn một suất Q3, tồn E hai chiếc, F một chiếc. Không nhận một phần giỏ.

K1 có G7 đủ các điều kiện. Trước khi nhận đơn, K1 tạo G8 đổi sang vùng Z3 giao được phí 30.000đ và phương thức COD. Kết quả ưu đãi G7 đến sau phản hồi G8. K2 có một giỏ độc lập đủ điều kiện Q3. Các câu 2–4 dưới đây dùng một nhánh độc lập trong đó K1 quay lại G7, xác nhận hợp lệ và được nhận trước K2 thành O7 với mã R7; không cộng nhánh G8 vào O7.

1. Thiết kế kết quả hiển thị G8 và cách xử lý phản hồi G7 đến muộn.
2. Nêu kết quả tối đa được phép của cuộc đua K1/K2 và những tác động không được xảy ra ở bên thua.
3. R7 được gửi lại cùng nội dung rồi gửi với lượng E tăng lên ba. Đặc tả hai kết quả và hạn giữ.
4. O7 thu đủ 930.000đ, giao đủ rồi chấp thuận trả một E. Nghĩa vụ RF7 đang chờ kết quả; sau đó nhận xác nhận thành công hai lần. Nêu số tiền, trạng thái và bằng chứng cần kiểm.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. G8 trượt vùng và phương thức; giá không giảm 1.000.000đ + phí 30.000đ = 1.030.000đ. Chỉ nhận nếu khách xác nhận ngữ cảnh mới. Phản hồi G7 không được thay khoản giảm, nguồn trả hoặc tổng của G8; dữ liệu hiển thị phải cùng phiên bản và ngữ cảnh. Không nói Z3 không giao được vì đề đã xác nhận có thể giao.
2. Theo giả định K1 được nhận trước, chỉ O7 giữ hai E, một F và một suất. K2 không nhận được cùng giỏ ưu đãi; không tạo thêm đơn, giữ mồ côi, lượt dùng hoặc thu tiền cho lần thất bại. Kết quả xem trước PASS của K2 không thắng quyết định quyền khả dụng.
3. R7 cùng nội dung trả O7 và trạng thái hiện tại, không tăng giữ/lượt/thu hoặc kéo dài hạn. R7 đổi lượng là xung đột nội dung, không nhận thêm một E bằng quyền cũ; ý định mới nếu có phải qua kiểm tra và xác nhận riêng.
4. Thực trả E hai chiếc là 540.000đ, mỗi chiếc 270.000đ; F 360.000đ. RF7 có nghĩa vụ 270.000đ, còn giữ 660.000đ gồm phí. Lúc chưa có kết quả không ghi đã hoàn và không phát một nghĩa vụ mới cho cùng E. Khi xác nhận thành công lặp, chỉ ghi một khoản hoàn 270.000đ, một lượng trả và một tham chiếu nghĩa vụ; tổng hoàn cộng phần giữ vẫn 930.000đ. Không khôi phục suất nếu chính sách chưa cho phép.

</details>

### Bài 4. Thiết kế quyền theo nhóm giao và phối hợp nguồn trả

Đây là chương trình Q4 độc lập với P3, không mang quy tắc toàn bộ đơn của P3 sang Q4. Q4 chỉ dành cho tài khoản đặt GOLD đang hoạt động, lần nhận đơn APP đã xác minh. Mỗi nhóm giao vùng R1 có tiền hàng đủ quyền từ 500.000đ được giảm 10%, tối đa 60.000đ **cho nhóm đó**. Toàn bộ tiền sau giảm cộng phí của nhóm hưởng phải trả bằng CARD-K đã xác minh; nhóm không hưởng có thể dùng COD. Chỉ tiền hàng của chính nhóm R1 góp ngưỡng và nhận giảm; phân bổ theo tỷ trọng. Không có thuế cộng riêng, ưu đãi khác hoặc hoàn trước đó. Phí không giảm, không hoàn. Sau giao, bảo lưu ưu đãi phần giữ; trả hàng không khôi phục lượt. Đủ hàng và đủ suất ở các câu dưới.

Giỏ V1 của K4 GOLD/APP có hai nhóm: N1 giao R1 chứa hai A giá 200.000đ/chiếc và một B giá 200.000đ, phí 20.000đ; N2 giao R2 chứa một C 300.000đ, phí 30.000đ. CARD-K đủ quyền trả toàn bộ N1, COD trả toàn bộ N2. Nguồn thành viên và bản đồ vùng V7 đều có bằng chứng.

1. Viết hợp đồng bốn chiều và chỉ ra phạm vi được góp ngưỡng, nhận giảm và trả bằng CARD-K. Tại sao người nhận GOLD không thay được tư cách K4?
2. Tính giảm, thực trả từng dòng, tổng mỗi nhóm và từng nguồn trả của V1. Không lấy C của N2 để tăng trần hoặc ngưỡng N1.
3. Nhánh độc lập trước nhận: K4 đổi nguồn N1 thành CARD-K 100.000đ và số dư trả phần còn lại; Q4 không cho phối nguồn trên nhóm hưởng. K4 chấp nhận mua không Q4 nếu thấy tổng mới. Tính nghĩa vụ và nguồn trả mới; xử lý phản hồi V1 ưu đãi đến muộn.
4. Nhánh độc lập khác: địa chỉ N1 chưa đủ dữ kiện để kết luận R1/R2, phí N1 cũng chưa xác định; N2 không đổi. Viết kết quả và thông điệp, không tự gán R2 hoặc phí bằng không.
5. Nhánh sau mua độc lập: V1 được nhận, thu đủ hai nguồn và giao đủ; chấp thuận trả B. Tính quyền hoàn, nguồn hoàn và phần còn giữ khi bản đồ vùng đã sang V8. Mô tả RF4 chưa rõ rồi nhận thành công hai lần.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Khách là **tài khoản đặt K4**, lấy GOLD/ACTIVE từ nguồn thành viên tại mốc nhận; kênh là APP của lần nhận được xác minh. Vùng xét **từng nhóm giao** bằng địa chỉ chuẩn hóa/V7. Phương thức xét toàn bộ nghĩa vụ sau giảm và phí của **nhóm hưởng**, không ép N2 dùng thẻ. N1 góp 600.000đ và hưởng trên A/B; C/N2 không góp hay hưởng. GOLD của người nhận không đáp ứng điều kiện dành cho tài khoản đặt, nên không thay bằng chứng K4.
2. N1 có cơ sở 600.000đ, giảm min(10% × 600.000, 60.000) = 60.000đ. A lượng hai nhận 40.000đ, thực trả 360.000đ, mỗi chiếc 180.000đ; B nhận 20.000đ, thực trả 180.000đ. N1 phải trả 540.000 + 20.000 = **560.000đ CARD-K**. N2 không giảm, phải trả 300.000 + 30.000 = **330.000đ COD**. Toàn đơn 890.000đ = 900.000đ tiền hàng − 60.000đ giảm + 50.000đ phí. Phương thức COD của N2 không làm N1 trượt vì Q4 xét nhóm.
3. N1 trượt phạm vi nguồn trả của Q4, dù 100.000đ CARD-K tự nó đủ xác minh loại. Không giảm nên N1 phải trả 600.000 + 20.000 = 620.000đ, gồm 100.000đ CARD-K và 520.000đ số dư; N2 vẫn 330.000đ COD. Tổng mới **950.000đ**. Trình bày mất 60.000đ, từng nhóm và nguồn trả để K4 xác nhận trước nhận đơn mới. Kết quả của V1 không được ghép vào phiên bản phối nguồn mới. Số dư là thanh toán, không phải giảm thêm.
4. Vùng N1 UNKNOWN và phí N1 chưa biết; chưa thể cam kết quyền Q4 hay tổng cuối N1/toàn đơn. Có thể giữ 600.000đ tiền hàng trước Q4 là thành phần đã biết và N2 là 330.000đ theo dữ kiện vẫn hợp lệ; không gọi tổng cộng tạm này là số cuối cần thu. Hỏi đúng phần địa chỉ còn thiếu hoặc cho kiểm tra lại; không khẳng định ngoài R1 và không gán phí 0đ. Sau xác minh phải tính, trình bày và xác nhận bộ tiền cùng ngữ cảnh.
5. B có thực trả lịch sử **180.000đ**, do CARD-K chi trả nên RF4 hoàn về nguồn CARD-K của giao dịch gốc theo luồng hoàn được hỗ trợ. Sau hoàn còn N1: A 360.000đ + phí 20.000đ = 380.000đ; N2 330.000đ, tổng giữ **710.000đ**; 180.000 + 710.000 = 890.000đ. Không dùng V8 hay giỏ N1 còn 400.000đ để truy thu Q4. RF4 gắn B/lượng một và một nghĩa vụ; chưa rõ thì theo dõi tham chiếu, chưa ghi đã hoàn và không tạo nghĩa vụ thứ hai. Kết quả thành công lặp chỉ ghi 180.000đ một lần; không sửa COD N2 hoặc khôi phục lượt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bằng chứng người nhận là thành viên không đủ để xác nhận ưu đãi của tài khoản đặt?
2. Một điều kiện FAIL và một điều kiện UNKNOWN cùng tồn tại thì có được nói cả hai đều không đạt không?
3. Vì sao APP của sự kiện nhận đơn khác với khách từng bấm quảng cáo trong ứng dụng?
4. Địa chỉ thuộc vùng khuyến mãi có bảo đảm sản phẩm giao được không?
5. CARD-E đã xác minh khác gì khoản thu CARD-E đã thành công; việc tách nguồn trả ảnh hưởng quyền ra sao?
6. Tại sao hoàn một phần sau giao không kiểm lại tư cách hoặc bản đồ vùng hiện hành, và timeout hoàn cần xử lý thế nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Chương trình chọn vai trò cụ thể. Khi điều kiện xét tài khoản đặt, quyền của người nhận không chuyển sang tài khoản đó; phải kiểm nguồn và mốc xét đã định cho đúng chủ thể.
2. Không. Có FAIL thì chưa được áp dụng chương trình, nhưng UNKNOWN vẫn là thiếu/chưa có bằng chứng chứ chưa phải một kết luận trượt. Thông điệp chỉ được khẳng định lý do đã xác minh và nêu bước làm rõ phần còn thiếu.
3. APP ở điểm nhận là ngữ cảnh có thẩm quyền của giao dịch; dấu vết quảng cáo chỉ giải thích đường khám phá. Dùng dấu vết thay kênh nhận có thể cho đơn WEB hưởng sai, còn mở lại đơn APP trên web sau nhận không đổi lịch sử.
4. Không. Vùng chương trình và khả năng đáp ứng từng lựa chọn bán là hai quyết định. Khách có thể đủ vùng giảm nhưng không có phương án giao; hoặc giao được ở ngoài vùng giảm và mua với tổng không ưu đãi sau xác nhận.
5. Xác minh chỉ chứng minh loại phương tiện đủ quyền, không chứng minh đã có tiền. Quy tắc phải nêu toàn bộ nghĩa vụ, một nhóm hay phần còn lại dùng phương thức ấy; phối số dư/thẻ có thể đạt hoặc trượt tùy phạm vi chứ không theo tên nút “thẻ”.
6. Đơn đã nhận bảo toàn chính sách và thực trả lịch sử, trừ một điều chỉnh sau mua được quyết định riêng. Kiểm như giỏ mới có thể thu hồi quyền sai. Timeout không chứng minh thất bại: giữ nghĩa vụ và tham chiếu, đối soát kết quả, tránh hoàn mới cùng lượng khi nghĩa vụ cũ chưa rõ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điều kiện xác định đúng vai trò khách, nguồn dữ kiện, mốc xét và phiên bản quy tắc; có đối chứng người đặt khác người nhận.
- [ ] Kênh khám phá, thêm giỏ, nhận đơn và thanh toán được tách; tham số khách tự khai không trở thành bằng chứng cuối.
- [ ] Địa chỉ xét vùng và bản đồ vùng có phiên bản; ca thiếu dữ kiện khác ca ánh xạ thành công ngoài vùng.
- [ ] Điều kiện vùng ưu đãi tách khỏi khả năng giao; giỏ nhiều địa chỉ không dùng một nhóm đạt để mở quyền toàn đơn.
- [ ] Phạm vi tiền phải dùng phương thức hợp lệ được chỉ rõ, gồm số dư, COD và phối nguồn; xác minh không bị gọi là đã thu.
- [ ] AND/OR, cơ sở ngưỡng và kết quả PASS/FAIL/UNKNOWN có bảng đối chứng, không có vòng lặp tự tạo đủ quyền.
- [ ] Đổi tài khoản, kênh, địa chỉ hoặc nguồn trả trước nhận tạo ngữ cảnh mới; kết quả cũ không ghi đè tiền/quyền mới.
- [ ] Chốt đủ hàng và suất tại điểm chấp nhận; cuộc đua suất cuối không tạo thêm cam kết hoặc giữ quyền mồ côi.
- [ ] Cùng mã/cùng nội dung trả đúng giao dịch cũ; khác nội dung báo xung đột, không tăng lượng, thu tiền hay gia hạn.
- [ ] Đơn đã nhận giữ căn cứ khách/kênh/vùng/phương thức và phân bổ từng dòng; ca trả một phần đối chiếu tới lượng và nguồn trả gốc.
- [ ] Hết hạn, thu muộn và kết quả hoàn chưa rõ có nghĩa vụ/tham chiếu riêng; thông báo lặp không nhân đôi tiền hoặc dùng lại quyền.
- [ ] Thông điệp cho khách nêu hành động hữu ích mà không lộ dữ liệu nhạy cảm; bộ kiểm thử lưu đủ bằng chứng nhưng không chép thừa hồ sơ khách hay thẻ.

## 11. Gói bàn giao và kết luận

Một đặc tả điều kiện dùng ưu đãi nên giao được bốn sản phẩm làm việc: bảng nguồn dữ kiện và mốc xét của từng chiều; bảng quyết định PASS/FAIL/UNKNOWN; bộ ví dụ tiền trước và sau cam kết; bộ ca chứng minh không vượt tồn, vượt lượt hoặc nhân đôi tác động khi gửi lại.

Đội phát triển phải biết khách nào được xét, sự kiện nào quyết định kênh, địa chỉ nào quyết định vùng, phần nghĩa vụ nào phải dùng phương thức đủ quyền. Đội kiểm thử phải có dữ kiện đối chứng để chứng minh điều kiện không bị suy từ một nhãn, một kết quả cũ hay một khoản tiền chưa có bằng chứng. Bộ phận vận hành phải truy được quyền đã nhận và thực trả từng dòng khi xử lý hủy, đổi trả và hoàn tiền.

Điểm chốt là giữ riêng **đủ điều kiện**, **còn quyền**, **đã chấp nhận**, **đã thu** và **đã hoàn**. Khi năm kết quả này không bị gộp thành một cờ “mã hợp lệ”, cửa hàng mới có thể giải thích nhất quán vì sao khách được giảm, lúc nào cần xác nhận lại và số tiền nào thuộc về từng phần đơn sau mua.

## Tài liệu tham khảo

Các tài liệu sau dùng để đối chiếu mô hình và giới hạn của từng sản phẩm, không biến P3/Q4 thành hành vi có sẵn của mọi nền tảng. Đặc biệt, chính sách APP-only trong bài là yêu cầu giả định phải được thiết kế và kiểm chứng riêng.

1. [Shopify — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount): Tra cứu phạm vi giảm, điều kiện khách và cơ sở mua tối thiểu; phân biệt ưu đãi với số dư/thẻ quà tặng dùng để thanh toán.
2. [Shopify — Discounts and gift cards in Markets](https://help.shopify.com/en/manual/markets/discounts-and-gift-cards): Đối chiếu điều kiện thị trường và phân khúc khách, tránh đồng nhất vùng giao giả định với mọi cách phân chia thị trường.
3. [Shopify — Managing sales channel settings for discounts](https://help.shopify.com/en/manual/discounts/sales-channel-discounts): Phân biệt quảng bá mã trên kênh với quyền đổi mã; kiểm giới hạn nền tảng trước khi hứa chương trình chỉ cho một kênh.
4. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu khác biệt giữa hủy và hoàn, hoàn từng phần, trạng thái chờ và giới hạn tổng hoàn để đối chiếu vòng đời tiền sau mua.
