# Kiểm tra điều kiện thanh toán theo thị trường áp dụng

Chuyển tiền quốc tế phải đáp ứng điều kiện của các thị trường liên quan đến người chuyển, người hưởng, đồng tiền thanh toán và tuyến ngân hàng tham gia. Một lệnh có đủ số tài khoản, BIC/SWIFT và số tiền vẫn có thể không được thực hiện nếu mục đích thanh toán không được phép, thiếu chứng từ bắt buộc, bên chuyển không đủ điều kiện mua ngoại tệ, người hưởng không thể nhận đồng tiền đó hoặc ngân hàng trung gian không chấp nhận tuyến.

Điều kiện thanh toán không phải một danh sách cố định dùng cho mọi quốc gia. Ngân hàng cần xác định **thị trường áp dụng cho từng giao dịch**, sau đó kiểm tra đúng quy định, sản phẩm, tuyến thanh toán và chính sách đang có hiệu lực tại ngày giao dịch. Cùng một khách hàng có thể được chuyển tiền cho mục đích học phí tại một thị trường nhưng cần hồ sơ khác khi chuyển tiền đầu tư, thanh toán hàng hóa hoặc hỗ trợ thân nhân. Cùng một quốc gia cũng có thể có điều kiện khác nhau theo đồng tiền, loại khách hàng, nơi cư trú, loại giao dịch và kênh thanh toán.

Trong bài này, “thị trường” bao gồm quốc gia/vùng lãnh thổ của người chuyển và người hưởng, quốc gia của ngân hàng tham gia, đồng tiền và hệ thống thanh toán được sử dụng. Các ví dụ về thị trường A/B chỉ minh họa cách phân tích; không đại diện cho quy định hiện hành của một quốc gia cụ thể. Khi triển khai nghiệp vụ thực tế, phải dùng nguồn pháp lý, hướng dẫn của cơ quan quản lý, quy tắc hệ thống thanh toán, điều khoản đại lý và chính sách ngân hàng đã được xác minh.

## 1. Xác định thị trường áp dụng cho một lệnh chuyển tiền

Một giao dịch quốc tế có thể chịu tác động của nhiều khu vực pháp lý. Không thể chỉ nhìn quốc gia của ngân hàng chuyển hoặc quốc gia của người hưởng rồi kết luận toàn bộ điều kiện.

| Yếu tố | Câu hỏi nghiệp vụ | Ảnh hưởng có thể có |
|---|---|---|
| Thị trường người chuyển | Người chuyển là cá nhân/tổ chức ở đâu, cư trú hay không cư trú, tài khoản mở tại đâu? | Điều kiện được chuyển tiền, hồ sơ chứng minh mục đích, nguồn tiền và quyền sử dụng ngoại tệ |
| Thị trường người hưởng | Người hưởng cư trú ở đâu, tài khoản nhận mở tại đâu? | Khả năng nhận tiền, thông tin bắt buộc, hạn chế nhận ngoại tệ hoặc yêu cầu khai báo |
| Đồng tiền nguồn | Tài khoản nguồn được ghi nợ bằng đồng tiền nào? | Điều kiện mua/bán ngoại tệ, tỷ giá, hạn mức và chứng từ ngoại hối |
| Đồng tiền thanh toán | Đồng tiền nào được gửi qua ngân hàng đại lý hoặc hệ thống thanh toán? | Tuyến clearing, tài khoản đại lý, giờ hoạt động, phí và ngày quyết toán |
| Đồng tiền người hưởng nhận | Người hưởng nhận nguyên tệ hay ngân hàng hưởng quy đổi? | Tỷ giá, phí, số tiền thực nhận và quy tắc ghi có |
| Ngân hàng trung gian | Có ngân hàng đại lý hoặc tổ chức trung gian ở quốc gia khác không? | Sàng lọc, quy tắc dữ liệu, phí và điều kiện chấp nhận của trung gian |
| Mục đích thanh toán | Giao dịch là học phí, y tế, hàng hóa, dịch vụ, đầu tư, vay nợ hay mục đích khác? | Hồ sơ chứng minh, giới hạn, phê duyệt và mã mục đích |
| Kênh/tuyến | Chuyển qua mạng thanh toán nào, chuyển nhanh hay chuyển thường? | Trường dữ liệu, thời gian, giới hạn, loại tiền và cách trả kết quả |

### Không đồng nhất quốc gia, nơi cư trú và nơi mở tài khoản

Quốc tịch, nơi cư trú, nơi thành lập pháp nhân, nơi mở tài khoản và nơi phát sinh nghĩa vụ thanh toán là các thuộc tính khác nhau. Chúng có thể dẫn đến yêu cầu hồ sơ khác nhau.

Ví dụ, một cá nhân mang quốc tịch nước X nhưng cư trú tại nước Y và sử dụng tài khoản tại ngân hàng ở nước Z. Điều kiện chuyển tiền có thể phụ thuộc nơi cư trú, loại tài khoản và mục đích, chứ không chỉ phụ thuộc quốc tịch. Tương tự, một doanh nghiệp thành lập tại nước A có thể thanh toán từ tài khoản tại nước B cho nhà cung cấp ở nước C; ngân hàng phải xác định vai trò và nghĩa vụ của từng thị trường.

### Thị trường áp dụng phải được xác định trước khi kiểm tra hồ sơ

Ngân hàng nên tạo hồ sơ điều kiện cho từng giao dịch dựa trên:

- Quốc gia/vùng lãnh thổ liên quan đến người chuyển, người hưởng và ngân hàng trung gian.
- Đồng tiền ghi nợ, đồng tiền thanh toán và đồng tiền nhận.
- Loại khách hàng, tình trạng cư trú và loại tài khoản nguồn/đích.
- Mục đích kinh tế và bản chất nghĩa vụ thanh toán.
- Tuyến thanh toán dự kiến và ngân hàng đại lý liên quan.
- Ngày giao dịch, ngày giá trị dự kiến và phiên bản quy định/chính sách có hiệu lực.

Nếu thiếu một dữ kiện làm thay đổi thị trường áp dụng, ví dụ chưa rõ người hưởng nhận USD hay đồng nội tệ, không thể kết luận lệnh đủ điều kiện. Cần làm rõ trước khi báo khách hàng số tiền, phí, thời gian hoặc cam kết thực hiện.

## 2. Hồ sơ điều kiện theo từng thị trường

Ngân hàng cần quản lý bộ quy tắc có hiệu lực theo thời gian. Mỗi bộ quy tắc nên cho biết giao dịch nào thuộc phạm vi, dữ liệu nào bắt buộc, chứng từ nào cần có, điều kiện nào phải kiểm tra và kết quả nào cho phép tiếp tục.

| Nhóm quy tắc | Nội dung cần quản lý |
|---|---|
| Phạm vi thị trường | Quốc gia/vùng lãnh thổ, cư trú, ngân hàng, đồng tiền và tuyến áp dụng |
| Đối tượng | Cá nhân, doanh nghiệp, tổ chức tài chính, tổ chức phi lợi nhuận hoặc nhóm khách hàng đặc thù |
| Mục đích | Danh mục mục đích được phép, điều kiện và mã khai báo |
| Hồ sơ | Hóa đơn, hợp đồng, giấy báo học phí, chứng từ y tế, hồ sơ đầu tư, giấy phép hoặc tài liệu khác |
| Ngoại hối | Điều kiện mua/bán ngoại tệ, đồng tiền được chuyển, hạn mức và tỷ giá |
| Giới hạn | Giới hạn theo giao dịch, ngày, kỳ, khách hàng hoặc loại mục đích |
| Sàng lọc | Danh sách cấm/hạn chế, cảnh báo AML, gian lận và yêu cầu kiểm tra tăng cường |
| Thuế/phí | Thuế khấu trừ, phí ngân hàng, phí đại lý và cách phân bổ |
| Tuyến thanh toán | Ngân hàng trung gian, hệ thống thanh toán, mã định tuyến và trường bắt buộc |
| Lịch xử lý | Giờ cắt, ngày làm việc, ngày nghỉ và ngày giá trị |
| Phê duyệt | Cấp phê duyệt, trường hợp cần ý kiến pháp chế/tuân thủ/ngoại hối |
| Hiệu lực | Ngày bắt đầu, ngày kết thúc, nguồn ban hành và người phê duyệt thay đổi |

### Quản lý phiên bản và ngày hiệu lực

Điều kiện có thể thay đổi do quy định, hạn mức, danh sách ngân hàng, đồng tiền được hỗ trợ hoặc chính sách của ngân hàng đại lý. Mỗi thay đổi phải có:

- Nguồn ban hành và căn cứ áp dụng.
- Nội dung cũ và nội dung mới.
- Ngày/giờ bắt đầu hiệu lực và thời điểm kết thúc phiên bản cũ.
- Phạm vi giao dịch bị ảnh hưởng.
- Người kiểm tra, người phê duyệt và ngày triển khai.
- Cách xử lý lệnh đã tiếp nhận nhưng chưa gửi hoặc đang chờ quyết toán.

Lệnh đã gửi phải giữ bản chụp dữ liệu và quy tắc dùng tại thời điểm gửi. Khi tra soát giao dịch cũ, không dùng phiên bản hiện tại để viết lại hồ sơ lịch sử. Nếu quy định mới có hiệu lực với giao dịch đang chờ, ngân hàng phải xác định rõ quy tắc chuyển tiếp và cách xử lý do bộ phận có thẩm quyền phê duyệt.

## 3. Kiểm tra người chuyển và quyền sử dụng tiền

Trước khi kiểm tra mục đích, ngân hàng phải xác định người yêu cầu có quyền sử dụng tài khoản nguồn và đáp ứng điều kiện của thị trường gửi tiền.

### Hồ sơ người chuyển

| Dữ liệu | Nội dung kiểm tra |
|---|---|
| Chủ tài khoản nguồn | Tên, mã khách hàng, loại tài khoản và đồng tiền |
| Tư cách pháp lý | Cá nhân, pháp nhân, tổ chức hoặc người đại diện |
| Tình trạng cư trú | Thuộc nhóm cư trú/không cư trú theo định nghĩa áp dụng cho giao dịch |
| Người lập/ký lệnh | Có quyền yêu cầu chuyển và sử dụng tài khoản không? |
| Người phê duyệt | Có đúng ma trận phê duyệt và hạn mức không? |
| Nguồn tiền | Tiền lương, thu nhập, tiền bán hàng, khoản vay, tiền đầu tư hoặc nguồn khác |
| Mục đích | Nghĩa vụ kinh tế thực tế và đối tượng nhận |
| Lịch sử giao dịch | Giao dịch trước đó có cùng mục đích, cùng chứng từ hoặc dấu hiệu bất thường không? |
| Trạng thái tài khoản | Có đủ số dư khả dụng, không bị phong tỏa/hạn chế ghi nợ trái với giao dịch không? |

### Quyền đại diện và phê duyệt

Đối với khách hàng cá nhân, phải xác thực chủ tài khoản hoặc người được ủy quyền theo sản phẩm. Đối với doanh nghiệp, cần kiểm tra người lập lệnh, người ký, người duyệt, giới hạn số tiền và tổ hợp chữ ký. Hồ sơ chứng minh mục đích không thay thế quyền phê duyệt trên tài khoản.

Ví dụ, một doanh nghiệp có hợp đồng mua hàng hợp lệ trị giá 200.000 USD nhưng người ký lệnh chỉ được phê duyệt đến 100.000 USD. Giao dịch vẫn chưa đủ điều kiện phê duyệt dù chứng từ thương mại đầy đủ. Cần chữ ký/phê duyệt bổ sung đúng thẩm quyền trước khi gửi.

### Nguồn tiền và số dư khả dụng

Ngân hàng cần phân biệt số dư đã ghi sổ, số dư khả dụng và khoản tiền đã cam kết cho các lệnh đang xử lý. Khi chuyển ngoại tệ, số tiền cần kiểm tra có thể gồm:

- Số tiền chuyển theo đồng tiền thanh toán.
- Số tiền nguồn phải ghi nợ sau quy đổi.
- Phí ngân hàng chuyển và phí khác thu trước.
- Khoản giữ chỗ cho các lệnh chưa hoàn tất.
- Hạn mức hoặc giới hạn theo mục đích/thị trường nếu áp dụng.

Không cho phép nhiều lệnh đồng thời cùng sử dụng một số dư cũ. Nếu một lệnh đã giữ chỗ hoặc ghi nợ, lệnh khác phải tính phần tiền đã cam kết. Nếu cần mua ngoại tệ, kiểm tra khả năng cung ứng và hạn mức ngoại tệ trước khi chấp nhận cam kết tỷ giá.

## 4. Kiểm tra người hưởng và ngân hàng nhận

Thông tin người hưởng phải đủ để ngân hàng hưởng xác định đúng người nhận và đáp ứng yêu cầu dữ liệu của tuyến thanh toán.

Các trường thường gặp:

- Tên pháp lý của người hưởng.
- Số tài khoản hoặc IBAN; loại định danh phải rõ ràng.
- Địa chỉ người hưởng nếu thị trường/tuyến yêu cầu.
- Tên và địa chỉ ngân hàng hưởng.
- BIC/SWIFT hoặc mã định tuyến theo tuyến thanh toán.
- Ngân hàng trung gian/đại lý nếu cần.
- Quốc gia người hưởng và quốc gia ngân hàng nhận.
- Đồng tiền tài khoản nhận và đồng tiền người hưởng muốn nhận.

### Kiểm tra nhất quán

| Trường | Kiểm tra nghiệp vụ |
|---|---|
| Tên người hưởng | Khớp hồ sơ, kết quả xác nhận tên hoặc chứng từ thanh toán khi dịch vụ hỗ trợ |
| Tài khoản/IBAN | Đúng định dạng, quốc gia, ngân hàng và loại tài khoản |
| BIC/SWIFT | Ánh xạ đúng ngân hàng hưởng hoặc ngân hàng trung gian theo đúng trường |
| Địa chỉ | Đủ trường bắt buộc và nhất quán với thị trường yêu cầu |
| Đồng tiền | Ngân hàng hưởng có thể nhận đồng tiền đó hoặc tuyến có cơ chế quy đổi |
| Quốc gia | Phù hợp với thông tin ngân hàng, người hưởng và mục đích |
| Ngân hàng trung gian | Tuyến đại lý được ngân hàng chuyển chấp nhận và hỗ trợ đồng tiền |

Định dạng đúng không chứng minh tài khoản tồn tại hoặc thuộc người hưởng. Nếu không có dịch vụ xác nhận tài khoản/tên, cần thể hiện rõ giới hạn xác minh cho khách hàng và áp dụng quy tắc của ngân hàng. Không cam kết chắc chắn tiền sẽ được ghi có chỉ dựa vào BIC hợp lệ.

### Thay đổi thông tin người hưởng

Nếu người hưởng thay đổi tài khoản, ngân hàng, quốc gia hoặc đồng tiền nhận, các điều kiện thị trường có thể thay đổi theo. Không chỉ sửa thông tin trên lệnh đã được duyệt. Cần kiểm tra lại:

- Thị trường áp dụng và tuyến thanh toán.
- Tên, tài khoản, BIC/IBAN và địa chỉ.
- Mục đích và hồ sơ hỗ trợ.
- Sàng lọc và điều kiện nhận tiền.
- Phí, tỷ giá, ngày giá trị và thời gian dự kiến.
- Quyền phê duyệt lại của người chuyển.

Lưu cả phiên bản cũ và mới, người thay đổi, thời điểm, kết quả xác minh và phê duyệt. Lệnh đã gửi không được sửa đích nhận trực tiếp; phải tra cứu khả năng hủy/thu hồi theo tuyến.

## 5. Kiểm tra mục đích chuyển tiền và chứng từ

Mục đích thanh toán quyết định loại hồ sơ cần thu thập và điều kiện được phép chuyển theo thị trường. Cần ghi nhận bản chất kinh tế thực tế, không chỉ chọn một mã mục đích chung để vượt qua kiểm tra.

| Nhóm mục đích | Ví dụ | Hồ sơ có thể cần kiểm tra |
|---|---|---|
| Học tập/đào tạo | Học phí, phí nhập học, chi phí học tập | Thông báo học phí, thư nhập học, thông tin cơ sở đào tạo, kỳ học và người học |
| Y tế | Viện phí, phẫu thuật, điều trị, thuốc/dịch vụ y tế | Hóa đơn/ước tính viện phí, thư tiếp nhận điều trị, thông tin cơ sở y tế và bệnh nhân |
| Sinh hoạt/hỗ trợ thân nhân | Chi phí sinh hoạt, hỗ trợ người thân ở nước ngoài | Quan hệ giữa người chuyển và người nhận, thông tin cư trú và mục đích theo yêu cầu |
| Hàng hóa | Thanh toán nhập khẩu, mua hàng | Hợp đồng, hóa đơn thương mại, chứng từ vận tải/hải quan khi cần, điều khoản thanh toán |
| Dịch vụ | Phí tư vấn, phần mềm, vận chuyển, bảo hiểm hoặc dịch vụ khác | Hợp đồng dịch vụ, hóa đơn, biên bản nghiệm thu hoặc chứng từ nghĩa vụ |
| Đầu tư | Góp vốn, đầu tư ra nước ngoài, nhận vốn đầu tư | Hồ sơ pháp lý, chấp thuận/đăng ký theo yêu cầu, chứng từ nguồn vốn và tài liệu giao dịch |
| Vay và trả nợ | Giải ngân, trả gốc/lãi, phí khoản vay | Hợp đồng vay, lịch trả nợ, thông báo đến hạn và thông tin chủ nợ |
| Thu nhập/hoàn trả | Chuyển tiền thu nhập, hoàn tiền, hoàn chi phí | Chứng từ phát sinh quyền nhận, bảng kê và tài liệu liên quan |
| Mục đích khác | Các nghĩa vụ không thuộc nhóm trên | Giải trình bản chất, chứng từ và xác nhận của bộ phận có thẩm quyền |

Danh sách hồ sơ trong bảng là ví dụ về loại bằng chứng thường gặp, không phải yêu cầu bắt buộc giống nhau ở mọi thị trường. Ngân hàng phải căn cứ mục đích, khách hàng, đồng tiền, quy định và chính sách áp dụng để xác định tài liệu nào thực sự cần.

### Kiểm tra nội dung chứng từ

Chứng từ cần được đối chiếu với lệnh chuyển:

- Người mua/người trả có liên quan đến chủ tài khoản nguồn không?
- Người bán/đơn vị thụ hưởng có khớp với người hưởng trên lệnh không?
- Số hợp đồng, hóa đơn hoặc mã hồ sơ có nhất quán không?
- Đồng tiền, số tiền và điều kiện thanh toán có phù hợp không?
- Thời hạn thanh toán đã đến chưa; có khoản trả trước hoặc trả theo đợt không?
- Hàng hóa/dịch vụ hoặc nghĩa vụ có thuộc phạm vi được phép chuyển không?
- Chứng từ còn hiệu lực, có dấu hiệu sửa chữa hoặc trùng sử dụng không?

Nếu hóa đơn ghi người bán là Công ty A nhưng tài khoản nhận đứng tên Công ty B, phải làm rõ quan hệ đại lý thu hộ, công ty liên kết, chuyển nhượng khoản phải thu hoặc lý do khác và thu thập bằng chứng theo quy trình. Không tự coi hai tên gần giống là cùng một người hưởng.

### Chuyển tiền nhiều đợt và chứng từ dùng lặp

Một hợp đồng có thể thanh toán theo nhiều đợt. Hồ sơ cần thể hiện tổng giá trị hợp đồng, các đợt đã trả, số còn phải trả và đợt hiện tại. Ngân hàng phải kiểm soát việc sử dụng cùng một hóa đơn/chứng từ cho nhiều giao dịch để tránh thanh toán vượt nghĩa vụ.

Nếu khách hàng gửi lại chứng từ đã dùng, cần tra cứu các mã lệnh trước đó, số tiền đã thanh toán, trạng thái quyết toán và số dư nghĩa vụ. Không từ chối mọi giao dịch dùng cùng hợp đồng, vì có thể là các đợt hợp lệ; cũng không chấp nhận thanh toán lặp toàn bộ giá trị chỉ vì chứng từ vẫn còn hiệu lực.

### Mục đích thay đổi sau khi lập lệnh

Nếu khách hàng thay đổi mục đích, người hưởng hoặc chứng từ sau phê duyệt, giao dịch phải được đánh giá lại theo điều kiện mới. Không dùng phê duyệt cũ cho một mục đích khác. Nếu lệnh đã gửi, thực hiện tra soát/hủy/thu hồi theo tuyến; không sửa dữ liệu lịch sử để biến giao dịch đã gửi thành mục đích mới.

## 6. Điều kiện ngoại hối và đồng tiền thanh toán

Một giao dịch có thể hợp lệ về mục đích nhưng vẫn không thể thực hiện nếu người chuyển không đủ điều kiện mua/bán ngoại tệ, đồng tiền không được hỗ trợ hoặc thiếu chứng từ ngoại hối.

### Các đồng tiền cần phân biệt

| Loại tiền | Ý nghĩa |
|---|---|
| Đồng tiền tài khoản nguồn | Đồng tiền số dư bị ghi nợ |
| Đồng tiền khách hàng yêu cầu chuyển | Đồng tiền thể hiện nghĩa vụ thanh toán |
| Đồng tiền thanh toán qua ngân hàng đại lý | Đồng tiền ngân hàng chuyển sử dụng để quyết toán |
| Đồng tiền tài khoản người hưởng | Đồng tiền tài khoản nhận được duy trì |
| Đồng tiền người hưởng thực nhận | Có thể giống đồng tiền chuyển hoặc được quy đổi theo ngân hàng hưởng |

Các đồng tiền này có thể giống hoặc khác nhau. Báo giá cần chỉ rõ số tiền nguồn, tỷ giá, số tiền chuyển, phí và số tiền dự kiến người hưởng nhận. Nếu ngân hàng hưởng tự quy đổi, ngân hàng chuyển không thể cam kết tỷ giá cuối cùng của ngân hàng nhận trừ khi có thỏa thuận rõ.

### Kiểm tra quyền mua/bán ngoại tệ

Theo thị trường áp dụng, ngân hàng có thể phải xác định:

- Người chuyển có được mua ngoại tệ cho mục đích đã khai báo không?
- Mục đích có thuộc nhóm được phép chuyển hoặc cần điều kiện bổ sung không?
- Có giới hạn số tiền theo người, mục đích, kỳ hoặc hồ sơ không?
- Có yêu cầu chứng từ chứng minh nhu cầu ngoại tệ không?
- Đồng tiền có được phép chuyển qua tuyến và ngân hàng đại lý không?
- Có cần phê duyệt hoặc xác nhận của bộ phận ngoại hối/tuân thủ không?

Không tự áp dụng một hạn mức chung cho mọi khách hàng hoặc mọi mục đích. Nếu có hạn mức theo thị trường, phải tính cả các giao dịch trước đó trong kỳ và các lệnh đang chờ theo đúng quy tắc.

### Báo giá và chốt tỷ giá

Trước khi khách hàng xác nhận, ngân hàng phải thể hiện:

- Số tiền và đồng tiền nguồn.
- Số tiền chuyển và đồng tiền thanh toán.
- Tỷ giá, thời điểm báo giá và thời hạn hiệu lực.
- Phí ngân hàng chuyển và lựa chọn phí của ngân hàng trung gian/ngân hàng hưởng nếu có.
- Số tiền ước tính bị ghi nợ và số tiền người hưởng dự kiến nhận.
- Điều kiện làm báo giá hết hiệu lực hoặc cần báo giá lại.

Nếu khách hàng xác nhận sau khi báo giá hết hạn, cần lấy tỷ giá mới và yêu cầu xác nhận lại. Không âm thầm áp dụng tỷ giá khác với tỷ giá khách hàng đã chấp thuận. Nếu tỷ giá được chốt sau khi kiểm tra chứng từ, phải thông báo rõ thời điểm chốt và cơ chế hủy nếu khách hàng không đồng ý.

### Làm tròn và chênh lệch quy đổi

Số tiền quy đổi có thể có phần thập phân và được làm tròn theo đồng tiền. Phải lưu:

- Số tiền nguồn trước quy đổi.
- Tỷ giá và độ chính xác tỷ giá.
- Số tiền quy đổi trước làm tròn.
- Số tiền sau làm tròn.
- Quy tắc làm tròn và tài khoản ghi nhận chênh lệch nếu có.

Không làm tròn riêng từng phần theo cách tạo ra chênh lệch không giải thích được giữa số tiền ghi nợ, số tiền thanh toán và số tiền nhận. Đối chiếu phải dựa trên số tiền nguyên tệ và quy tắc quy đổi đã được phê duyệt.

## 7. Sàng lọc, hạn chế và yêu cầu tuân thủ

Chuyển tiền quốc tế có thể liên quan đến các quy định về phòng, chống rửa tiền, chống tài trợ khủng bố, trừng phạt, kiểm soát xuất khẩu, chống gian lận và các hạn chế theo thị trường. Phạm vi sàng lọc và quyết định xử lý phải theo pháp luật áp dụng, chính sách ngân hàng và tuyến thanh toán.

### Các đối tượng và nội dung cần sàng lọc

Tùy quy định, ngân hàng có thể phải kiểm tra:

- Người chuyển, chủ sở hữu hưởng lợi và người đại diện.
- Người hưởng cuối cùng và các bên liên quan trong giao dịch.
- Ngân hàng hưởng, ngân hàng trung gian và tổ chức tham gia tuyến.
- Quốc gia/vùng lãnh thổ, khu vực bị hạn chế hoặc rủi ro cao.
- Mục đích, hàng hóa, dịch vụ hoặc đối tượng giao dịch.
- Mô hình giao dịch bất thường, chia nhỏ giao dịch hoặc nguồn tiền không phù hợp.

Kết quả sàng lọc có thể là không có cảnh báo, cần kiểm tra bổ sung, cảnh báo trùng tên hoặc có dấu hiệu thuộc diện cấm/hạn chế. Không được coi mọi kết quả trùng tên là kết luận vi phạm; cần xác minh định danh theo quy trình. Ngược lại, không tự bỏ qua cảnh báo chỉ vì khách hàng là khách hàng lâu năm.

### Xử lý cảnh báo

| Kết quả | Hướng xử lý nghiệp vụ |
|---|---|
| Không có cảnh báo | Tiếp tục các kiểm tra còn lại |
| Trùng tên không đủ thông tin | Thu thập thuộc tính định danh bổ sung và chuyển cấp kiểm tra |
| Cần chứng từ/giải trình thêm | Đưa lệnh về trạng thái chờ; nêu rõ tài liệu còn thiếu |
| Nghi ngờ giao dịch bất thường | Chuyển bộ phận tuân thủ/AML theo quy trình; hạn chế thông tin tiết lộ cho khách hàng theo quy định |
| Thuộc diện cấm hoặc phải phong tỏa | Dừng hoặc áp dụng biện pháp theo căn cứ và cấp có thẩm quyền |
| Ngân hàng trung gian từ chối | Tra cứu lý do và tuyến thay thế được phép; không lách kiểm soát bằng cách đổi thông tin giả |

Không tiết lộ thông tin báo cáo giao dịch đáng ngờ hoặc nội dung bị cấm tiết lộ. Thông báo cho khách hàng phải theo mẫu và nội dung được pháp chế/tuân thủ cho phép.

### Không chia nhỏ để né giới hạn

Nếu một nghĩa vụ 150.000 USD vượt giới hạn hoặc cần phê duyệt, khách hàng không được chia thành nhiều lệnh nhỏ chỉ để né điều kiện. Ngân hàng phải xem xét tổng nghĩa vụ, cùng người hưởng, cùng hợp đồng, thời gian gần nhau và các giao dịch liên quan. Tuy nhiên, nhiều đợt thanh toán có căn cứ thương mại độc lập và lịch thanh toán hợp lệ vẫn có thể được xử lý riêng.

## 8. Giới hạn số tiền và cấp phê duyệt

Giới hạn có thể đến từ nhiều nguồn: quy định thị trường, hệ thống thanh toán, ngân hàng đại lý, sản phẩm, hạn mức khách hàng và quyền phê duyệt nội bộ. Cần áp dụng giới hạn chặt chẽ nhất trong các điều kiện có liên quan, đồng thời hiểu rõ cách tính từng loại giới hạn.

| Loại giới hạn | Ví dụ kiểm soát |
|---|---|
| Giới hạn theo lệnh | Số tiền tối đa cho một giao dịch trên một tuyến |
| Giới hạn theo ngày/kỳ | Tổng số tiền được chuyển trong ngày/tháng/năm |
| Giới hạn theo mục đích | Hạn mức hoặc điều kiện riêng cho học phí, y tế, đầu tư, trả nợ |
| Giới hạn theo khách hàng | Phân loại cá nhân/doanh nghiệp, cư trú/không cư trú |
| Giới hạn theo kênh | Internet banking, quầy, API doanh nghiệp hoặc kênh khác |
| Giới hạn theo người ký | Số tiền người lập/ký được phê duyệt |
| Giới hạn tuyến | Số tiền, đồng tiền hoặc thời gian hệ thống thanh toán hỗ trợ |
| Giới hạn ngân hàng đại lý | Hạn mức quan hệ đại lý, đồng tiền và số dư tài khoản nostro |

### Tổng hợp hạn mức đã sử dụng

Hạn mức còn lại không chỉ bằng hạn mức tối đa trừ các giao dịch đã quyết toán. Phải xác định chính sách có tính cả lệnh đã được phê duyệt, đang giữ chỗ, đã ghi nợ nhưng chưa quyết toán và giao dịch đã bị trả lại hay không.

Ví dụ minh họa, hạn mức nội bộ theo ngày là 100.000 USD. Khách hàng đã có lệnh 40.000 USD được ghi nợ nhưng đang chờ quyết toán và lệnh 20.000 USD đã hoàn tất. Nếu chính sách tính cả lệnh đang chờ, hạn mức còn lại là 40.000 USD. Không được coi lệnh 40.000 USD là chưa sử dụng chỉ vì ngân hàng hưởng chưa xác nhận cuối cùng.

### Phê duyệt ngoại lệ

Một số giao dịch cần phê duyệt bổ sung do số tiền lớn, mục đích đặc biệt, chứng từ không theo mẫu hoặc tuyến rủi ro. Hồ sơ phê duyệt phải nêu:

- Điều kiện thông thường không đáp ứng hoặc cần ngoại lệ nào.
- Căn cứ cho phép xem xét ngoại lệ.
- Số tiền, đồng tiền, người hưởng và mục đích.
- Chứng từ và kết quả sàng lọc.
- Người đề xuất, người kiểm tra và người phê duyệt.
- Thời hạn và phạm vi của phê duyệt.

Phê duyệt nội bộ không thể hợp pháp hóa giao dịch bị pháp luật cấm. Nếu quy định không cho phép, phải từ chối hoặc chuyển xử lý theo thẩm quyền, không dùng chữ ký cấp cao để bỏ qua.

## 9. Phí ngân hàng và cách phân bổ chi phí

Chuyển tiền quốc tế có thể phát sinh phí tại ngân hàng chuyển, ngân hàng trung gian và ngân hàng hưởng. Khách hàng cần được thông báo loại phí và cách phân bổ theo tuyến.

Các lựa chọn phổ biến trong một số tuyến điện chuyển tiền quốc tế:

| Mã phân bổ phí | Ý nghĩa thông thường | Tác động |
|---|---|---|
| OUR | Người chuyển chịu phí theo thỏa thuận tuyến | Ngân hàng chuyển có thể thu thêm khoản phí dự kiến/đã xác định để người hưởng nhận gần đủ số tiền lệnh |
| SHA | Người chuyển chịu phí ngân hàng chuyển; người hưởng chịu phí ngân hàng trung gian/ngân hàng hưởng theo quy tắc | Số tiền người hưởng nhận có thể thấp hơn số tiền lệnh |
| BEN | Người hưởng chịu các phí liên quan theo tuyến | Phí có thể bị khấu trừ từ số tiền chuyển |

Ý nghĩa thực tế và khả năng lựa chọn phụ thuộc tuyến, đồng tiền và thỏa thuận ngân hàng đại lý. Không mặc định mọi tuyến hỗ trợ cả ba lựa chọn hoặc phí trung gian có thể xác định trước.

### Minh họa số tiền

Giả sử khách hàng yêu cầu chuyển 10.000 USD. Phí ngân hàng chuyển là 15 USD; phí trung gian/ngân hàng hưởng ước tính 20 USD:

| Cách phân bổ | Tài khoản nguồn có thể bị ghi nợ | Số tiền lệnh gửi | Số tiền người hưởng có thể nhận |
|---|---:|---:|---:|
| OUR | 10.035 USD | 10.000 USD | Gần 10.000 USD nếu phí đã được thu đủ và tuyến thực hiện đúng |
| SHA | 10.015 USD | 10.000 USD | Có thể còn 9.980 USD nếu phí trung gian/ngân hàng hưởng khấu trừ 20 USD |
| BEN | Theo cấu trúc phí tuyến; có thể ghi nợ 10.000 USD và khấu trừ phí từ khoản chuyển | 10.000 USD trước khấu trừ | Có thể còn 9.965 USD nếu tổng phí 35 USD được khấu trừ từ khoản chuyển |

Đây là số liệu giả định để giải thích cơ chế, không phải biểu phí. Trước khi khách hàng xác nhận, phải hiển thị khoản nào chắc chắn, khoản nào ước tính và số tiền người hưởng có thể nhận.

### Phí bị thu khi giao dịch thất bại

Nếu giao dịch bị từ chối hoặc trả lại, cách hoàn phí phụ thuộc biểu phí, nguyên nhân, thời điểm và điều khoản. Không mặc định hoàn toàn bộ phí khi ngân hàng đã thực hiện dịch vụ tra soát/điện chuyển. Cũng không giữ phí nếu chính sách quy định phải hoàn khi giao dịch không được chấp nhận. Mỗi khoản phí phải có mã loại và căn cứ.

## 10. Lịch thanh toán, giờ cắt và ngày giá trị

Ngày khách hàng lập lệnh, ngày ngân hàng chuyển ghi nợ, ngày ngân hàng đại lý xử lý, ngày quyết toán và ngày ngân hàng hưởng ghi có có thể khác nhau. Giao dịch quốc tế còn chịu lịch nghỉ và giờ hoạt động của nhiều thị trường.

### Các mốc thời gian

| Mốc | Ý nghĩa |
|---|---|
| Thời điểm khách hàng gửi lệnh | Lúc ngân hàng nhận yêu cầu qua kênh |
| Thời điểm đủ hồ sơ/phê duyệt | Lúc các điều kiện để gửi được đáp ứng |
| Giờ cắt của ngân hàng chuyển | Mốc quyết định lệnh vào ngày xử lý hiện tại hay ngày làm việc kế tiếp |
| Ngày giá trị của ngân hàng chuyển | Ngày ngân hàng chuyển dự kiến ghi nhận nghĩa vụ/định giá theo tuyến |
| Ngày quyết toán liên ngân hàng | Ngày tiền được quyết toán giữa các tổ chức |
| Ngày ghi có ngân hàng hưởng | Ngày ngân hàng hưởng hạch toán vào tài khoản người nhận |
| Ngày người hưởng sử dụng được tiền | Phụ thuộc chính sách ghi có, kiểm tra và khả năng sử dụng của ngân hàng hưởng |

Không cam kết người hưởng nhận tiền cùng ngày chỉ vì ngân hàng chuyển đã gửi điện. Cần phân biệt thời gian xử lý của ngân hàng chuyển với thời gian của ngân hàng trung gian/ngân hàng hưởng.

### Lịch nghỉ và múi giờ

Một giao dịch có thể đi qua nhiều quốc gia có ngày nghỉ khác nhau. Ngân hàng cần kiểm tra:

- Lịch làm việc của ngân hàng chuyển.
- Lịch hệ thống thanh toán theo đồng tiền.
- Lịch của ngân hàng trung gian/đại lý.
- Lịch ngân hàng hưởng.
- Múi giờ áp dụng cho giờ cắt và ngày giá trị.
- Ngày nghỉ đặc biệt hoặc gián đoạn dịch vụ đã được thông báo.

Ví dụ, khách hàng gửi lệnh vào chiều thứ Sáu theo giờ địa phương của ngân hàng chuyển. Ngân hàng đại lý sử dụng đồng tiền thanh toán có ngày nghỉ vào thứ Hai, còn ngân hàng hưởng hoạt động vào thứ Hai. Lệnh có thể chỉ được xử lý vào ngày làm việc tiếp theo của tuyến đại lý. Ngày ngân hàng chuyển ghi nợ không đồng nghĩa ngày người hưởng được sử dụng tiền.

### Lệnh sau giờ cắt

Nếu lệnh đến sau giờ cắt hoặc thiếu chứng từ, ngân hàng cần xác định ngày xử lý dự kiến mới và cập nhật ngày giá trị, báo giá/tỷ giá nếu cần. Không giữ nguyên cam kết tỷ giá hoặc ngày nhận tiền cũ nếu điều kiện báo giá đã hết hiệu lực.

## 11. Kiểm tra trước khi chấp nhận và gửi thanh toán

Một giao dịch chỉ được chuyển sang trạng thái sẵn sàng gửi khi đã hoàn tất các điều kiện áp dụng cho thị trường và tuyến.

Quy trình kiểm tra nghiệp vụ:

1. Xác định thị trường người chuyển, người hưởng, ngân hàng trung gian và đồng tiền.
2. Chọn phiên bản quy tắc thị trường có hiệu lực tại ngày dự kiến giao dịch.
3. Xác minh chủ tài khoản nguồn, người lập/ký lệnh và cấp phê duyệt.
4. Kiểm tra số dư khả dụng, hạn mức và khoản tiền đã cam kết cho lệnh khác.
5. Xác minh người hưởng, tài khoản/IBAN, ngân hàng hưởng, BIC và ngân hàng trung gian.
6. Xác định mục đích kinh tế và đối chiếu chứng từ.
7. Kiểm tra điều kiện ngoại hối, đồng tiền được phép chuyển và khả năng cung ứng.
8. Sàng lọc các bên, quốc gia, ngân hàng và nội dung giao dịch theo quy định.
9. Kiểm tra giới hạn số tiền, phí, tỷ giá, giờ cắt và ngày giá trị.
10. Hiển thị thông tin cuối cùng để khách hàng xác nhận và hoàn tất phê duyệt.
11. Ghi nhận lệnh với mã tham chiếu; giữ chỗ hoặc ghi nợ theo quy tắc sản phẩm.
12. Gửi thông điệp qua tuyến đã chọn và theo dõi đến trạng thái cuối.

### Kết quả kiểm tra

| Kết quả | Ý nghĩa | Trạng thái đề xuất |
|---|---|---|
| Đạt | Hồ sơ, quyền, mục đích, ngoại hối, sàng lọc và tuyến đều đáp ứng | Sẵn sàng gửi |
| Thiếu hồ sơ | Còn chứng từ bắt buộc hoặc dữ liệu chưa đủ | Chờ bổ sung |
| Cần phê duyệt | Giao dịch vượt hạn mức hoặc thuộc nhánh cần duyệt | Chờ phê duyệt |
| Cần kiểm tra tuân thủ | Có cảnh báo cần xác minh | Chờ kiểm tra theo quy trình |
| Không đủ điều kiện | Mục đích/tuyến/đồng tiền không được phép hoặc không thể đáp ứng | Từ chối có lý do |
| Dịch vụ ngoài khả dụng | Tuyến hoặc hệ thống xác nhận đang gián đoạn | Chờ hoặc chọn tuyến khác nếu được phép và khách hàng xác nhận |
| Đã gửi, chưa rõ kết quả | Thông điệp đã gửi nhưng chưa có kết quả cuối | Tra soát, không gửi lệnh thay thế |

Không dùng một trạng thái chung “pending” cho thiếu hồ sơ, chờ duyệt, chờ sàng lọc và chờ quyết toán. Mỗi trạng thái cần có chủ sở hữu, lý do, thời điểm bắt đầu và hạn xử lý.

## 12. Bút toán và biến động số dư

Chuyển tiền quốc tế có thể bao gồm ghi nợ tài khoản khách hàng, thu phí, mua/bán ngoại tệ, ghi nhận khoản phải trả qua ngân hàng đại lý, quyết toán nostro và xử lý trả lại. Bút toán cụ thể phụ thuộc đồng tiền, thời điểm ghi sổ và sơ đồ tài khoản của ngân hàng.

### Ví dụ chuyển tiền có quy đổi ngoại tệ

Giả sử khách hàng có tài khoản VND và yêu cầu chuyển 10.000 USD. Ngân hàng báo tỷ giá minh họa 25.000 VND/USD, phí chuyển 150.000 VND thu riêng. Giả định ngân hàng ghi nợ khi chấp nhận lệnh và sử dụng tài khoản phải trả ngân hàng đại lý:

- Tiền quy đổi: 10.000 × 25.000 = 250.000.000 VND.
- Tổng ghi nợ tài khoản khách hàng: 250.150.000 VND.
- Số tiền thanh toán qua tuyến: 10.000 USD.

Bút toán minh họa theo góc nhìn sổ kế toán:

| Tài khoản kế toán minh họa | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi thanh toán của khách hàng | Nợ | 250.000.000 VND |
| Phải trả ngân hàng đại lý/clearing ngoại tệ (quy đổi theo sổ) | Có | 250.000.000 VND |
| Tiền gửi thanh toán của khách hàng | Nợ | 150.000 VND |
| Thu nhập phí dịch vụ | Có | 150.000 VND |

Sơ đồ trên rút gọn phần hạch toán ngoại hối và tài khoản nostro. Trong thực tế, ngân hàng có thể ghi nhận tài sản/phải trả ngoại tệ, chênh lệch tỷ giá và tài khoản đại lý theo quy trình riêng. Không dùng bút toán minh họa thay cho sơ đồ tài khoản đã phê duyệt.

### Khi ngân hàng đại lý quyết toán

Khi khoản tiền được quyết toán, ngân hàng chuyển giảm nghĩa vụ phải trả/clearing và ghi giảm số dư tài khoản nostro hoặc tài khoản quyết toán tương ứng. Số dư tài khoản khách hàng không bị ghi nợ lần nữa nếu đã ghi nợ khi chấp nhận lệnh.

### Khi giao dịch bị trả lại

Nếu ngân hàng đại lý/ngân hàng hưởng trả tiền:

- Ghi nhận tiền hoàn về đúng tài khoản nostro/clearing.
- Ghi Có lại tài khoản khách hàng theo số tiền và đồng tiền thực nhận hoàn về, sau khi xác định tỷ giá và phí liên quan.
- Xử lý phí theo chính sách, không tự hoàn hoặc giữ phí ngoài căn cứ.
- Lưu mã lệnh gốc, mã trả lại, lý do, đồng tiền và số tiền.

Nếu tỷ giá hoàn khác tỷ giá ban đầu, chênh lệch ngoại hối phải được ghi nhận theo quy tắc ngân hàng. Không ghi Có khách hàng theo một con số quy đổi giả định mà bỏ qua số tiền ngoại tệ thực tế đã quay về.

## 13. Từ chối, hủy, sửa đổi và trả lại

Không phải mọi giao dịch chưa hoàn tất đều có thể hủy. Khả năng sửa/hủy phụ thuộc trạng thái và quy tắc tuyến.

| Trạng thái | Cách xử lý |
|---|---|
| Chưa xác thực/chưa phê duyệt | Khách hàng có thể sửa hoặc hủy theo kênh |
| Đã phê duyệt nhưng chưa ghi nợ/gửi | Có thể hủy theo quyền và quy trình; lưu lý do |
| Đã ghi nợ nhưng chưa gửi | Kiểm tra khả năng hủy; nếu hủy, hoàn/đảo khoản ghi nợ có liên kết |
| Đã gửi, chưa quyết toán | Gửi yêu cầu hủy/thu hồi theo tuyến; không cam kết thành công |
| Đã quyết toán, ngân hàng hưởng đã ghi có | Không sửa thông tin trực tiếp; thực hiện tra soát/thu hồi nếu có căn cứ |
| Bị ngân hàng trung gian/ngân hàng hưởng trả lại | Đối chiếu tiền hoàn về và ghi nhận hoàn/đảo theo số thực nhận |
| Chưa rõ kết quả | Tra cứu cùng mã tham chiếu; không phát lệnh mới hoặc hoàn tiền mù |

### Sửa đổi thông tin trước và sau khi gửi

Trước khi gửi, nếu khách hàng thay đổi người hưởng, số tài khoản, đồng tiền hoặc mục đích, phải kiểm tra lại các điều kiện bị ảnh hưởng và phê duyệt lại nếu nội dung trọng yếu thay đổi.

Sau khi gửi, thông điệp đã được chuyển đi không được sửa trực tiếp trong hồ sơ như thể chưa từng gửi. Ngân hàng phải kiểm tra khả năng hủy/sửa theo tuyến, giữ nguyên dữ liệu gốc và lập giao dịch thay thế chỉ sau khi xử lý trạng thái cũ.

### Trả lại và hoàn tiền

Thông điệp trả lại cần được đối chiếu với lệnh gốc, lý do, số tiền, đồng tiền và phí. Tiền có thể quay về chậm hơn thông báo trả lại; ngân hàng chỉ hoàn vào tài khoản nguồn khi có căn cứ ghi nhận tiền đã về hoặc quy trình ứng trước được phê duyệt.

Nếu giao dịch bị trả lại do sai thông tin người hưởng, khách hàng phải xác nhận lại thông tin trước khi lập lệnh mới. Không sao chép nguyên dữ liệu cũ rồi gửi lại mà không sửa nguyên nhân trả lại.

## 14. Phân biệt lệnh gửi lại với hai giao dịch hợp lệ

Một lệnh chuyển tiền quốc tế có thể được gửi lại khi kênh không nhận được phản hồi. Nếu cùng một lệnh bị gửi hai lần, khách hàng có nguy cơ bị ghi nợ trùng, phát sinh phí hai lần và ngân hàng có thể gửi hai thông điệp thanh toán. Tuy nhiên, hai lệnh có cùng người hưởng và số tiền vẫn có thể là hai nghĩa vụ độc lập.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Một lệnh bị gửi lại do timeout | Cùng mã lệnh/khóa chống trùng, cùng tài khoản nguồn, người hưởng, đồng tiền, số tiền và mục đích | Trả trạng thái gốc; không ghi nợ, thu phí hoặc gửi thông điệp lần hai |
| Cùng khóa nhưng nội dung thay đổi | Tài khoản đích, ngân hàng, đồng tiền, số tiền hoặc mục đích khác | Báo xung đột; không ghi đè lệnh gốc |
| Hai lệnh độc lập | Hai mã lệnh riêng, mỗi lệnh được xác thực/phê duyệt riêng | Xử lý riêng nếu mỗi nghĩa vụ hợp lệ và tổng số dư/hạn mức đáp ứng |
| Hai đợt thanh toán cùng hợp đồng | Hai mã lệnh và đợt thanh toán riêng, có số dư nghĩa vụ tương ứng | Có thể thực hiện từng đợt; đối chiếu tổng đã trả với hợp đồng |
| Lệnh cũ bị từ chối, khách hàng tạo lệnh mới sau khi sửa dữ liệu | Lệnh cũ đã kết thúc; lệnh mới có mã riêng | Kiểm tra lại toàn bộ điều kiện và xử lý lệnh mới |

Ví dụ, doanh nghiệp có nghĩa vụ thanh toán 50.000 USD cho nhà cung cấp. Một lệnh 50.000 USD đã được ghi nợ và gửi đi, nhưng ngân hàng chuyển timeout khi chờ phản hồi. Người lập lệnh bấm gửi lại. Nếu cùng mã lệnh, hệ thống phải tra cứu trạng thái gốc và không tạo thêm lần ghi nợ hoặc lệnh thanh toán.

Nếu hợp đồng quy định thanh toán thành hai đợt riêng, một đợt 30.000 USD và một đợt 20.000 USD, mỗi đợt có chứng từ/điều kiện đến hạn, mã lệnh và phê duyệt riêng, đó là hai giao dịch hợp lệ. Không gộp thành retry chỉ vì cùng người hưởng và tổng số tiền bằng nhau.

Khóa chống trùng phải được duy trì xuyên suốt từ kênh khách hàng đến hệ thống thanh toán và đối soát. Khi cùng khóa nhưng nội dung khác, phải trả xung đột. Hai mã khác nhau phải được đánh giá độc lập nhưng tổng ghi nợ và hạn mức phải được kiểm soát trên cùng tài khoản nguồn.

## 15. Tải cao, độ trễ và đối soát giao dịch chưa rõ kết quả

Trong đợt thanh toán cuối tháng, ngày đến hạn hợp đồng hoặc thời điểm thị trường sắp hết giờ cắt, số lượng lệnh quốc tế có thể tăng mạnh. Ngân hàng phải duy trì tính đúng của số dư, hạn mức, tỷ giá, phí, dữ liệu người hưởng và trạng thái quyết toán.

### Các yêu cầu nghiệp vụ khi tải cao

- Mỗi lệnh có mã tham chiếu duy nhất và khóa chống trùng được dùng xuyên suốt.
- Hai lệnh độc lập cùng trừ tiền trên một tài khoản phải được kiểm tra tổng số dư khả dụng, khoản giữ chỗ và hạn mức.
- Lệnh gửi lại cùng mã không tạo thêm bút toán ghi nợ, phí, giao dịch ngoại hối hoặc thông điệp thanh toán.
- Dữ liệu người hưởng, ngân hàng hưởng, ngân hàng trung gian, đồng tiền, tỷ giá và phí được cố định theo phiên bản khách hàng đã xác nhận.
- Quy tắc thị trường được chọn theo ngày hiệu lực và không thay đổi giữa chừng khi xử lý lệnh đã được chấp nhận, trừ trường hợp quy định chuyển tiếp yêu cầu.
- Các giao dịch chờ sàng lọc, chờ chứng từ, chờ phê duyệt và chờ quyết toán phải có trạng thái riêng.
- Không cho phép một lệnh bị gửi đồng thời qua hai tuyến nếu chưa có kết quả cuối của tuyến đầu.
- Mọi bút toán gốc, phí, ngoại hối, clearing và hoàn trả phải nối được với mã lệnh.

### Độ trễ và SLA

Không đo duy nhất thời gian từ lúc khách hàng bấm gửi đến lúc màn hình phản hồi. Cần đo riêng:

1. Thời gian xác định thị trường và tra cứu điều kiện.
2. Thời gian sàng lọc người chuyển, người hưởng, ngân hàng và quốc gia.
3. Thời gian kiểm tra chứng từ và phê duyệt.
4. Thời gian báo giá/chốt tỷ giá và phí.
5. Thời gian kiểm tra số dư, hạn mức và ghi nợ/giữ chỗ.
6. Thời gian gửi thông điệp đến tuyến thanh toán.
7. Thời gian nhận xác nhận tiếp nhận và quyết toán.
8. Thời gian cập nhật số dư, trạng thái và đối soát.

SLA nên có p95, p99, thông lượng theo thị trường/tuyến, tỷ lệ timeout và tuổi tồn của giao dịch chưa rõ. Thời gian xử lý nội bộ phải tách khỏi thời gian chờ ngân hàng trung gian hoặc ngân hàng hưởng. Giá trị mục tiêu cụ thể phụ thuộc tuyến và cam kết vận hành; không tự lấy một con số minh họa làm SLA chung.

Đạt độ trễ mà sai tỷ giá, sai người hưởng, ghi nợ trùng hoặc thiếu hồ sơ bắt buộc vẫn là không đạt. Khi hệ thống sàng lọc hoặc tra cứu thị trường bị gián đoạn, chỉ được tiếp tục theo cơ chế dự phòng đã phê duyệt; không bỏ qua kiểm soát bắt buộc để duy trì tốc độ.

### Đối soát lệnh chưa rõ kết quả

Khi đã ghi nợ nhưng chưa nhận phản hồi cuối, ngân hàng phải tra cứu:

- Mã lệnh và lịch sử xác thực/phê duyệt.
- Phiên bản dữ liệu người hưởng và ngân hàng hưởng đã gửi.
- Hồ sơ thị trường, mục đích, chứng từ và kết quả sàng lọc.
- Báo giá, tỷ giá, phí và số tiền nguồn.
- Sổ chi tiết tài khoản nguồn và tài khoản phí.
- Sổ cái, tài khoản ngoại hối, tài khoản nostro/clearing.
- Thông điệp thanh toán, mã tham chiếu ngân hàng trung gian và phản hồi ngân hàng hưởng.
- Trạng thái quyết toán, trả lại hoặc yêu cầu thu hồi.

Quy trình:

1. Giữ nguyên mã lệnh và khóa chống trùng ban đầu.
2. Xác định đã giữ chỗ, ghi nợ, chốt tỷ giá và gửi thông điệp hay chưa.
3. Tra cứu trạng thái trên tuyến bằng mã tham chiếu gốc.
4. Nếu thành công, hoàn tất trạng thái và không gửi lại.
5. Nếu đang xử lý, tiếp tục tra soát và giữ khoản tiền theo quy tắc.
6. Nếu thất bại trước ghi nợ, kết thúc lệnh và giải phóng giữ chỗ.
7. Nếu thất bại sau ghi nợ và tiền đã về, ghi Có lại tài khoản nguồn theo số tiền/đồng tiền thực nhận, xử lý chênh lệch ngoại hối và phí.
8. Nếu ngân hàng hưởng đã ghi có nhầm người, mở yêu cầu thu hồi theo tuyến; không tự ghi nợ tài khoản người nhận.
9. Nếu chưa xác định được kết quả, giữ trạng thái chưa rõ, giao chủ sở hữu và theo dõi tuổi tồn; không tạo lệnh thay thế.

### Đối soát cuối ngày

| Lớp dữ liệu | Nội dung đối chiếu |
|---|---|
| Hồ sơ giao dịch | Người chuyển, người hưởng, mục đích, chứng từ, thị trường và phiên bản quy tắc |
| Phê duyệt | Người lập/ký/duyệt, hạn mức, ngoại lệ và thời điểm |
| Ngoại hối | Đồng tiền nguồn, tỷ giá, số tiền quy đổi, chênh lệch và phí |
| Sổ chi tiết khách hàng | Số dư đầu kỳ, ghi nợ, phí, hoàn tiền và số dư cuối kỳ |
| Sổ cái | Tiền gửi, phí, ngoại hối, phải trả, nostro/clearing và quyết toán |
| Hệ thống thanh toán | Mã lệnh, mã tham chiếu, ngân hàng trung gian/hưởng, trạng thái gửi và quyết toán |
| Tra soát | Giao dịch chờ, trả lại, thu hồi, sai thông tin và kết quả xử lý |

Các sai khác cần có mã lệnh, thị trường, đồng tiền, số tiền, trạng thái, chủ sở hữu và hạn xử lý. Không sửa trực tiếp số dư hoặc tỷ giá trên giao dịch gốc để làm khớp. Điều chỉnh phải có lý do, tài khoản đối ứng, mã tham chiếu và phê duyệt.

## 16. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra điều kiện thị trường, hồ sơ, quyền, ngoại hối, tuyến thanh toán, số dư và đối soát. Quy định cụ thể phải lấy từ nguồn chính thức và phiên bản có hiệu lực; các số tiền minh họa không phải hạn mức chung.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| IT-01 | Lệnh chuyển có nước gửi, nước nhận, đồng tiền nguồn và đồng tiền nhận | Xác định đầy đủ thị trường áp dụng trước khi kết luận điều kiện |
| IT-02 | Người chuyển có quốc tịch khác nơi cư trú và nơi mở tài khoản | Áp dụng đúng thuộc tính cư trú/tài khoản theo quy tắc, không suy từ quốc tịch |
| IT-03 | Giao dịch qua ngân hàng trung gian ở thị trường thứ ba | Bổ sung kiểm tra tuyến, ngân hàng trung gian và quy tắc có liên quan |
| IT-04 | Quy tắc thị trường được cập nhật có ngày hiệu lực | Lệnh dùng đúng phiên bản theo thời điểm; lưu lịch sử và nguồn |
| IT-05 | Thiếu dữ liệu về đồng tiền người hưởng nhận | Chưa kết luận đủ điều kiện; yêu cầu làm rõ trước báo giá cuối |
| IT-06 | Doanh nghiệp có hợp đồng hợp lệ nhưng người ký vượt hạn mức | Yêu cầu phê duyệt/chữ ký đúng thẩm quyền; không gửi lệnh |
| IT-07 | Tài khoản nguồn có khoản giữ chỗ và lệnh quốc tế đang chờ | Số dư khả dụng tính cả nghĩa vụ đã cam kết theo chính sách |
| IT-08 | Mục đích học phí có thông báo học phí và hồ sơ người học | Đối chiếu người học, cơ sở đào tạo, kỳ học, số tiền và người hưởng |
| IT-09 | Mục đích y tế có thông báo viện phí | Đối chiếu người bệnh, cơ sở y tế, nghĩa vụ và số tiền |
| IT-10 | Thanh toán hàng hóa có hợp đồng/hóa đơn và chứng từ liên quan | Người mua, người bán, số tiền, đồng tiền, đợt thanh toán và nghĩa vụ khớp |
| IT-11 | Hóa đơn ghi người bán A nhưng tài khoản nhận đứng tên B | Yêu cầu chứng minh quan hệ thu hộ/chuyển nhượng hoặc căn cứ hợp lệ; không tự coi cùng chủ thể |
| IT-12 | Cùng hóa đơn được dùng cho nhiều đợt | Đối chiếu tổng giá trị, các đợt đã trả và số còn phải trả; ngăn thanh toán vượt nghĩa vụ |
| IT-13 | Mục đích thay đổi sau phê duyệt | Đánh giá lại hồ sơ, điều kiện và phê duyệt; không dùng phê duyệt cũ |
| IT-14 | Giao dịch cần mua ngoại tệ | Kiểm tra mục đích, chứng từ, hạn mức và khả năng cung ứng trước khi cam kết |
| IT-15 | Báo giá tỷ giá đã hết hiệu lực | Lấy báo giá mới và yêu cầu khách hàng xác nhận lại |
| IT-16 | Đồng tiền nguồn và đồng tiền nhận khác nhau | Lưu số tiền nguồn, tỷ giá, số tiền chuyển, phí và số tiền dự kiến nhận |
| IT-17 | Quy đổi 10.000 USD ở tỷ giá giả định 25.000 VND/USD, phí 150.000 VND thu riêng | Ghi nợ nguồn tổng 250.150.000 VND; số tiền chuyển 10.000 USD |
| IT-18 | Kết quả sàng lọc có trùng tên nhưng thiếu dữ liệu phân biệt | Chuyển xác minh; không tự kết luận vi phạm hoặc bỏ qua |
| IT-19 | Giao dịch thuộc diện cấm/hạn chế theo căn cứ áp dụng | Dừng hoặc áp dụng biện pháp theo đúng thẩm quyền; không dùng phê duyệt nội bộ để lách |
| IT-20 | Nghĩa vụ 150.000 USD được chia thành nhiều lệnh nhỏ để né hạn mức | Đánh giá tổng nghĩa vụ và giao dịch liên quan; xử lý theo quy tắc chống chia nhỏ |
| IT-21 | Hạn mức ngày 100.000 USD, có lệnh 40.000 USD đang chờ và 20.000 USD đã hoàn tất | Hạn mức còn lại 40.000 USD nếu chính sách tính cả lệnh chờ |
| IT-22 | Giao dịch dùng phí OUR/SHA/BEN | Hiển thị đúng khoản phí người gửi/người hưởng chịu theo tuyến; không mặc định mọi tuyến hỗ trợ mọi lựa chọn |
| IT-23 | Lệnh qua nhiều thị trường có lịch nghỉ khác nhau | Ngày xử lý và ngày giá trị phản ánh giờ cắt/lịch của các bên tham gia |
| IT-24 | Lệnh gửi sau giờ cắt | Cập nhật ngày xử lý dự kiến và báo giá/tỷ giá nếu cần; không giữ cam kết hết hiệu lực |
| IT-25 | Lệnh bị từ chối trước ghi nợ do thiếu chứng từ | Không ghi nợ; không phát sinh clearing; lưu lý do và trạng thái chờ/từ chối phù hợp |
| IT-26 | Lệnh đã ghi nợ và gửi đi nhưng ngân hàng hưởng trả lại | Đối chiếu tiền thực hoàn, đồng tiền, phí và chênh lệch tỷ giá; ghi Có lại theo giao dịch gốc |
| IT-27 | Cùng lệnh bị gửi lại sau timeout với cùng mã và nội dung | Trả trạng thái gốc; không ghi nợ, thu phí, đổi ngoại tệ hoặc gửi thông điệp lần hai |
| IT-28 | Cùng khóa nhưng thay đổi người hưởng, đồng tiền hoặc số tiền | Báo xung đột; không ghi đè lệnh gốc |
| IT-29 | Hai đợt thanh toán hợp lệ cho cùng hợp đồng, có mã và chứng từ từng đợt | Xử lý riêng; tổng thanh toán không vượt nghĩa vụ còn lại |
| IT-30 | Hai lệnh độc lập cùng trừ tiền trên một tài khoản nguồn | Kiểm tra tổng số dư/hạn mức và khoản giữ chỗ; không dùng chung số dư cũ |
| IT-31 | Tải cao với nhiều tuyến và nhiều đồng tiền | p95/p99 đạt SLA; không sai thị trường, tỷ giá, phí, người hưởng hoặc ghi nợ trùng |
| IT-32 | Giao dịch đã ghi nợ nhưng chưa rõ quyết toán cuối ngày | Tra cứu mã tham chiếu; có chủ sở hữu, số tiền, đồng tiền, trạng thái và hạn xử lý |
| IT-33 | Đối chiếu sổ chi tiết, sổ cái, nostro/clearing và hệ thống thanh toán | Ghi nợ, phí, ngoại hối, quyết toán và hoàn trả khớp theo mã giao dịch |
| IT-34 | Quy định thị trường thay đổi trong khi lệnh đã gửi đang chờ | Áp dụng quy tắc chuyển tiếp được phê duyệt; giữ nguyên lịch sử và bằng chứng |

### Những lỗi nghiệp vụ cần tránh

- Chỉ xác định thị trường theo quốc gia của ngân hàng chuyển mà bỏ qua người hưởng, đồng tiền và ngân hàng trung gian.
- Đồng nhất quốc tịch với nơi cư trú hoặc nơi mở tài khoản.
- Dùng một bộ chứng từ cho mọi mục đích và mọi thị trường.
- Coi hợp đồng/hóa đơn hợp lệ là đủ mà không kiểm tra quyền người ký, hạn mức và số đã thanh toán.
- Dùng mã mục đích chung để che giấu bản chất kinh tế của giao dịch.
- Dùng lãi suất/tỷ giá hoặc hạn mức hiện tại cho lệnh đã được chốt theo phiên bản cũ mà không xét quy tắc chuyển tiếp.
- Coi kiểm tra định dạng IBAN/BIC là bằng chứng người hưởng và tài khoản đã được xác minh.
- Bỏ qua sàng lọc hoặc chia nhỏ giao dịch để né giới hạn.
- Cam kết số tiền người hưởng nhận khi phí trung gian hoặc tỷ giá tại ngân hàng hưởng chưa cố định.
- Coi ngày ghi nợ của ngân hàng chuyển là ngày người hưởng chắc chắn sử dụng được tiền.
- Gửi lại cùng lệnh sau timeout hoặc hoàn tiền khi chưa tra cứu trạng thái gốc.
- Gộp hai đợt thanh toán hợp lệ vì cùng hợp đồng/người hưởng, hoặc coi retry là lệnh mới.
- Đánh giá tải cao chỉ bằng tốc độ mà không kiểm tra số dư, hạn mức, tỷ giá, phí, hồ sơ và đối soát.

Một lệnh chuyển tiền quốc tế chỉ được chấp nhận khi ngân hàng xác định đúng thị trường áp dụng, người chuyển có quyền và đủ điều kiện, người hưởng/tuyến nhận hợp lệ, mục đích và chứng từ phù hợp, ngoại hối và sàng lọc đạt, hạn mức/phí/tỷ giá/ngày giá trị đã được xác nhận. Mã lệnh, phiên bản quy tắc, chứng từ, bút toán và phản hồi thanh toán phải liên kết để giải thích giao dịch đã được gửi, quyết toán, trả lại hay còn chưa rõ kết quả.
