# Cùng một sản phẩm được phục vụ tại quầy và trên kênh số

Một sản phẩm ngân hàng có thể được khách hàng sử dụng tại quầy giao dịch hoặc trên kênh số. Kênh tiếp nhận khác nhau, nhưng quyền của khách hàng, điều kiện sản phẩm, cách tính phí, hạn mức, cách ghi nhận số dư và kết quả nghiệp vụ phải nhất quán theo hợp đồng và biểu phí có hiệu lực.

Bài này dùng sản phẩm chuyển tiền nội bộ từ tài khoản thanh toán sang một tài khoản khác trong cùng ngân hàng. Khách hàng có thể yêu cầu giao dịch tại quầy hoặc tự thực hiện trên ứng dụng ngân hàng số. Hai kênh có cách xác thực và lưu chứng từ khác nhau; khi lệnh hợp lệ được ghi sổ, số tiền ghi nợ, số tiền ghi có, phí và tác động đến số dư phải được tính theo cùng quy tắc sản phẩm.

Cần phân biệt ba lớp:
- **Sản phẩm:** quy định dịch vụ ngân hàng mà khách hàng được sử dụng, gồm điều kiện, phí, hạn mức, thời điểm xử lý và quyền/nghĩa vụ.
- **Kênh:** nơi khách hàng khởi tạo hoặc được hỗ trợ thực hiện giao dịch, như quầy, ứng dụng di động hoặc Internet Banking.
- **Giao dịch:** chỉ thị cụ thể có mã tham chiếu, tài khoản nguồn, tài khoản nhận, số tiền, phí, trạng thái và bút toán.

Không coi việc chuyển từ quầy sang ứng dụng là một sản phẩm mới. Cũng không dùng kênh số để bỏ qua điều kiện tài khoản hoặc quyền phê duyệt đã áp dụng tại quầy.

## 1. Phạm vi sản phẩm minh họa

Sản phẩm được chọn là chuyển tiền nội bộ bằng VND:
- Tài khoản nguồn và tài khoản thụ hưởng đều mở tại cùng ngân hàng.
- Người chuyển có quyền định đoạt tài khoản nguồn.
- Tài khoản nhận hợp lệ và có thể nhận tiền.
- Giao dịch được ghi nợ tài khoản nguồn và ghi có tài khoản thụ hưởng khi đủ điều kiện.
- Phí được thu theo biểu phí có hiệu lực tại thời điểm giao dịch.
- Khách hàng có thể lập lệnh tại quầy hoặc trên kênh số.

Ví dụ nội dung chỉ thị: chuyển 20.000.000 đồng từ tài khoản thanh toán của khách hàng An sang tài khoản của khách hàng Bình. Cả hai tài khoản đều hoạt động, cùng đồng tiền VND và không bị phong tỏa.

Các ví dụ về phí, hạn mức và thời gian xử lý dưới đây là giả định học tập. Khi triển khai sản phẩm thực tế, phải dùng hợp đồng, biểu phí, quy định nội bộ và SLA đã được ngân hàng phê duyệt.

## 2. Những quy tắc phải nhất quán giữa hai kênh

| Quy tắc sản phẩm | Tại quầy | Trên kênh số | Kết quả phải thống nhất |
|---|---|---|---|
| Điều kiện tài khoản nguồn | Nhân viên kiểm tra trạng thái và quyền giao dịch. | Kênh số kiểm tra trạng thái và quyền của người đăng nhập. | Tài khoản đủ điều kiện mới được ghi nợ. |
| Người có quyền ra lệnh | Đối chiếu giấy tờ, chữ ký và ủy quyền. | Đối chiếu người dùng, thiết bị và quyền giao dịch đã đăng ký. | Chỉ người có thẩm quyền mới được tạo lệnh. |
| Tài khoản thụ hưởng | Nhân viên nhập/kiểm tra thông tin người nhận. | Khách hàng chọn người nhận đã lưu hoặc nhập mới. | Tài khoản nhận phải hợp lệ, đúng ngân hàng và đúng đồng tiền. |
| Số tiền | Nhân viên nhập theo chỉ thị đã ký. | Khách hàng nhập và xác nhận trên ứng dụng. | Số tiền ghi nợ phải khớp chỉ thị được xác nhận. |
| Phí | Thông báo theo biểu phí tại quầy. | Hiển thị trước khi khách hàng xác nhận. | Cùng biểu phí, trừ khi có mức phí theo kênh được công bố rõ. |
| Hạn mức | Kiểm tra hạn mức giao dịch, ngày và khách hàng. | Kiểm tra hạn mức giao dịch, ngày và người dùng. | Không vượt hạn mức sản phẩm/khách hàng; giới hạn kênh chỉ là điều kiện bổ sung. |
| Phê duyệt | Có thể cần kiểm soát viên duyệt theo ngưỡng. | Có thể cần xác thực giao dịch hoặc người duyệt thứ hai. | Cấp phê duyệt phải đạt cùng yêu cầu rủi ro của sản phẩm. |
| Thời điểm ghi sổ | Theo giờ hoạt động và quy tắc xử lý tại quầy. | Có thể nhận lệnh ngoài giờ; xử lý theo lịch và SLA. | Ngày giá trị và thời điểm ghi sổ phải theo quy tắc công bố. |
| Hủy/đảo giao dịch | Lập yêu cầu hủy/điều chỉnh theo trạng thái. | Gửi yêu cầu hủy/tra soát trên kênh số nếu được hỗ trợ. | Không xóa giao dịch đã ghi sổ; phải có giao dịch đảo/hoàn hợp lệ. |
| Biên nhận | Phiếu giao dịch hoặc chứng từ điện tử. | Biên nhận điện tử và mã giao dịch. | Cùng thể hiện số tiền, phí, người nhận, thời gian và trạng thái. |

Nếu một quy tắc được phép khác theo kênh, ví dụ hạn mức số thấp hơn quầy hoặc biểu phí chuyển tiền trực tuyến ưu đãi, khác biệt phải được cấu hình thành điều kiện được phê duyệt và thông báo trước khi khách hàng xác nhận. Nhân viên không tự giảm phí hoặc nâng hạn mức tại quầy để giải quyết một yêu cầu bị từ chối trên ứng dụng.

## 3. Hồ sơ khách hàng và quyền sử dụng từng kênh

Quyền giao dịch được xác định từ hồ sơ khách hàng, loại tài khoản và đăng ký dịch vụ kênh. Một người có thể là chủ tài khoản nhưng chưa chắc đã có quyền sử dụng mọi kênh hoặc mọi loại giao dịch.

### 3.1. Khách hàng cá nhân

Hồ sơ cần xác định:
- Chủ tài khoản và thông tin định danh còn hiệu lực.
- Người được ủy quyền (nếu có), phạm vi và thời hạn ủy quyền.
- Chữ ký mẫu và điều kiện giao dịch tại quầy.
- Số điện thoại, thiết bị và phương thức xác thực đã đăng ký cho kênh số.
- Hạn mức chuyển tiền theo ngày, theo giao dịch và theo kênh.
- Trạng thái tài khoản, trạng thái dịch vụ và các hạn chế giao dịch.

Nếu khách hàng đến quầy nhưng giấy tờ không còn hợp lệ hoặc chữ ký không khớp, nhân viên phải dừng xử lý theo quy định. Việc khách hàng vẫn đăng nhập được ứng dụng không thay thế yêu cầu xác minh tại quầy.

### 3.2. Khách hàng doanh nghiệp

Hồ sơ doanh nghiệp có thể quy định:
- Người đại diện theo pháp luật.
- Người được ủy quyền lập lệnh.
- Người kiểm soát hoặc người duyệt lệnh.
- Quy tắc một chữ ký hoặc nhiều chữ ký.
- Hạn mức theo người lập, người duyệt, tài khoản và ngày.
- Danh sách người dùng kênh số và quyền riêng của từng người.
- Quy tắc ký hồ sơ giấy tại quầy.

Ví dụ doanh nghiệp quy định lệnh trên 100 triệu đồng cần người lập và hai người duyệt. Tại quầy, việc người đại diện mang giấy tờ đến không tự động bỏ yêu cầu hai chữ ký nếu quy chế tài khoản còn hiệu lực. Trên kênh số, người lập không được tự duyệt lệnh của chính mình nếu ma trận quyền yêu cầu tách biệt.

### 3.3. Quyền của nhân viên ngân hàng

Nhân viên quầy có thể tiếp nhận và nhập lệnh nhưng không mặc nhiên có quyền duyệt mọi giao dịch. Cần phân biệt:
- Người tiếp nhận hồ sơ.
- Người nhập lệnh.
- Người kiểm soát dữ liệu và chữ ký.
- Người phê duyệt ngoại lệ hoặc giao dịch vượt ngưỡng.
- Người ghi nhận kết quả và trả chứng từ.

Nhân viên không được dùng tài khoản nội bộ hoặc quyền hỗ trợ để thay khách hàng xác nhận giao dịch trên ứng dụng. Mọi thao tác thay mặt khách hàng phải có căn cứ và dấu vết đúng quy trình.

## 4. Hạn mức sản phẩm và giới hạn theo kênh

Cần phân biệt giới hạn của sản phẩm với giới hạn bổ sung của kênh:

- **Hạn mức sản phẩm:** số tiền tối đa theo hợp đồng hoặc chính sách chuyển tiền.
- **Hạn mức khách hàng/tài khoản:** giới hạn giao dịch theo khách hàng, tài khoản hoặc nhóm tài khoản.
- **Hạn mức kênh:** giới hạn riêng của quầy, ứng dụng hoặc Internet Banking do ngân hàng phê duyệt.
- **Hạn mức người dùng:** giới hạn của người lập hoặc người duyệt trong tài khoản doanh nghiệp.
- **Hạn mức còn khả dụng trong ngày:** phần chưa được sử dụng sau khi tính các lệnh thành công và khoản đang chờ chiếm hạn mức.

Ví dụ minh họa:
- Hạn mức sản phẩm: tối đa 500 triệu đồng/giao dịch.
- Hạn mức tổng của khách hàng: 300 triệu đồng/ngày, cộng dồn mọi kênh.
- Hạn mức kênh số: 100 triệu đồng/giao dịch.
- Hạn mức tại quầy: tối đa 500 triệu đồng/giao dịch nhưng vẫn chịu hạn mức tổng ngày và quyền phê duyệt.

Khách hàng đã chuyển 200 triệu trên kênh số trong ngày. Nếu tiếp tục yêu cầu chuyển 150 triệu tại quầy, tổng ngày dự kiến thành 350 triệu và vượt hạn mức 300 triệu. Giao dịch tại quầy không được chấp nhận chỉ vì hạn mức riêng của quầy còn đủ. Khách hàng cần được thông báo và xử lý theo cơ chế tăng hạn mức hợp lệ nếu ngân hàng cho phép.

Hạn mức ngày phải được tính chung giữa quầy và kênh số. Không tạo hai bộ đếm độc lập khiến khách hàng dùng 300 triệu ở mỗi kênh trong cùng ngày khi chính sách chỉ cho phép 300 triệu tổng.

## 5. Phí và nội dung thông báo trước xác nhận

Phí là thuộc tính của sản phẩm/biểu phí có hiệu lực. Nếu sản phẩm quy định cùng một mức phí ở mọi kênh, quầy và kênh số phải thu như nhau. Nếu ngân hàng có chính sách phí riêng theo kênh, mức phí phải được công bố, có ngày hiệu lực và hiển thị trước khi khách hàng ký hoặc xác nhận.

Thông tin cần thể hiện:
- Số tiền chuyển.
- Phí chuyển tiền.
- Thuế trên phí (nếu có).
- Tổng số tiền bị ghi nợ tài khoản nguồn.
- Người thụ hưởng và số tài khoản nhận.
- Thời điểm dự kiến ghi có.
- Điều kiện hủy, tra soát và xử lý giao dịch chưa rõ kết quả.

Không hiển thị “phí 0 đồng” trên ứng dụng rồi thu phí tại quầy cho cùng điều kiện sản phẩm, trừ khi khác biệt đã được công bố và khách hàng đã chọn đúng dịch vụ. Không thu phí hai lần vì một lệnh được gửi lại sau timeout.

## 6. Luồng phục vụ tại quầy

Một giao dịch chuyển tiền tại quầy thường có các bước nghiệp vụ:

1. Khách hàng xuất trình giấy tờ và yêu cầu chuyển tiền.
2. Nhân viên xác minh chủ tài khoản, người được ủy quyền và quyền định đoạt.
3. Nhân viên kiểm tra tài khoản nguồn, trạng thái và số dư khả dụng.
4. Nhân viên xác minh tài khoản thụ hưởng, ngân hàng, đồng tiền và số tiền.
5. Hệ thống tính phí, thuế, tổng tiền ghi nợ và kiểm tra hạn mức ngày.
6. Khách hàng đọc và ký chỉ thị/phiếu chuyển tiền.
7. Nhân viên nhập lệnh đúng nội dung đã ký.
8. Kiểm soát viên phê duyệt nếu giao dịch thuộc ngưỡng hoặc yêu cầu kiểm soát kép.
9. Ngân hàng ghi nợ/ghi có theo quy tắc sản phẩm.
10. Nhân viên giao biên nhận có mã tham chiếu và trạng thái.

Nếu khách hàng thay đổi người nhận hoặc số tiền sau khi ký, phải lập chỉ thị xác nhận mới hoặc sửa đổi theo quy trình được phép. Không tự sửa nội dung lệnh đã ký mà không có dấu vết.

## 7. Luồng phục vụ trên kênh số

Trên ứng dụng hoặc Internet Banking, khách hàng tự khởi tạo lệnh:

1. Đăng nhập bằng thông tin xác thực đã đăng ký.
2. Chọn tài khoản nguồn.
3. Chọn người nhận hoặc nhập thông tin tài khoản thụ hưởng.
4. Nhập số tiền và nội dung chuyển tiền.
5. Kênh hiển thị phí, tổng số tiền ghi nợ và thời gian xử lý dự kiến.
6. Khách hàng xác nhận giao dịch bằng phương thức xác thực giao dịch được ngân hàng chấp thuận.
7. Hệ thống kiểm tra quyền người dùng, hạn mức, số dư và trạng thái tài khoản.
8. Lệnh được tiếp nhận, phê duyệt nếu cần và ghi sổ theo quy tắc.
9. Khách hàng nhận biên nhận điện tử và mã tham chiếu.
10. Kênh cập nhật trạng thái cuối hoặc thông báo giao dịch đang chờ xử lý.

Đăng nhập thành công không có nghĩa giao dịch đã được xác nhận. Xác thực đăng nhập và xác thực giao dịch có thể là hai bước khác nhau. Với tài khoản doanh nghiệp, người lập lệnh có thể phải chờ người duyệt đăng nhập riêng để phê duyệt.

## 8. Cùng một chỉ thị, hai cách tiếp nhận

Giả sử khách hàng An yêu cầu chuyển 20.000.000 đồng từ tài khoản 0123456789 sang tài khoản 0987654321 của Bình.

Tại quầy:
- An xuất trình giấy tờ và ký phiếu chuyển tiền.
- Nhân viên xác minh chữ ký, nhập đúng tài khoản nhận và số tiền.
- Phiếu giao dịch ghi phí và tổng tiền ghi nợ.
- Kiểm soát viên duyệt nếu quy định yêu cầu.
- Khách hàng nhận biên nhận giấy hoặc điện tử.

Trên kênh số:
- An đăng nhập và chọn cùng tài khoản nguồn.
- An chọn cùng tài khoản nhận và nhập 20.000.000 đồng.
- Ứng dụng hiển thị phí và tổng tiền ghi nợ.
- An xác thực giao dịch và nhận mã tham chiếu điện tử.

Hai lệnh có thể có mã giao dịch riêng vì được tạo ở hai kênh khác nhau. Tuy nhiên, khi mỗi lệnh được xác nhận độc lập, ngân hàng phải xử lý theo đúng chỉ thị. Nếu khách hàng chỉ có một ý định và gửi lại cùng yêu cầu do mất phản hồi, phải nhận diện đó là retry của giao dịch gốc, không phải một lệnh mới.

## 9. Ví dụ biến động số dư giống nhau ở hai kênh

Giả định trước giao dịch:
- Tài khoản An có số dư sổ 50.000.000 đồng.
- Không có khoản phong tỏa, giữ chỗ hoặc giao dịch đang chờ.
- Tài khoản Bình có số dư 2.000.000 đồng.
- Chuyển tiền nội bộ 20.000.000 đồng.
- Phí là 5.000 đồng và thuế trên phí là 500 đồng.
- Phí được thu từ tài khoản An cùng lúc với khoản chuyển.

### 9.1. Bảng biến động

| Chỉ tiêu | Trước giao dịch | Biến động | Sau giao dịch |
|---|---:|---:|---:|
| Số dư tài khoản An | 50.000.000 | -20.005.500 | 29.994.500 |
| Số dư tài khoản Bình | 2.000.000 | +20.000.000 | 22.000.000 |
| Thu nhập phí | 0 | +5.000 | 5.000 |
| Thuế trên phí phải nộp | 0 | +500 | 500 |

Tổng giá trị được đối chiếu:
- Giảm tiền gửi của An: 20.005.500 đồng.
- Tăng tiền gửi của Bình: 20.000.000 đồng.
- Phần phí: 5.000 đồng.
- Phần thuế trên phí: 500 đồng.
- Tổng ghi nhận đối ứng: 20.005.500 đồng.

Dù lệnh được lập ở quầy hay kênh số, nếu cùng điều kiện sản phẩm và cùng biểu phí thì số dư cuối phải giống nhau.

### 9.2. Bút toán minh họa

Giả định giao dịch nội bộ được ghi sổ thành công và phí/thuế được ghi nhận ngay:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản An | Tiền gửi khách hàng An: 20.005.500 | |
| Ghi có tài khoản Bình | | Tiền gửi khách hàng Bình: 20.000.000 |
| Ghi nhận phí chuyển tiền | | Thu nhập phí: 5.000 |
| Ghi nhận thuế trên phí | | Thuế phải nộp: 500 |
| **Tổng** | **20.005.500** | **20.005.500** |

Tên tài khoản và cách hạch toán thuế/phí phụ thuộc sơ đồ kế toán, quy định thuế và chính sách ngân hàng. Ví dụ nhằm thể hiện bản chất: tài khoản nguồn bị ghi nợ tổng số tiền, tài khoản nhận được ghi có số tiền chuyển, phí và thuế được theo dõi riêng.

Không ghi nợ An 20 triệu rồi thu phí 5.500 đồng bằng một giao dịch thứ hai nếu sản phẩm quy định thu cùng lúc, trừ khi quy trình hạch toán có chủ đích và khách hàng được thông báo. Không ghi có Bình 20.005.500 đồng nếu chỉ thị chuyển là 20 triệu.

## 10. Kiểm tra số dư khả dụng và khoản giữ

Số dư sổ và số dư khả dụng có thể khác nhau. Trước khi nhận lệnh, ngân hàng cần tính:

**Số dư khả dụng = Số dư sổ − Khoản phong tỏa − Khoản giữ − Nghĩa vụ đã cam kết chiếm dụng số dư theo quy tắc.**

Ví dụ:
- Số dư sổ tài khoản An: 50.000.000 đồng.
- Khoản giữ cho giao dịch thẻ chưa quyết toán: 5.000.000 đồng.
- Số dư khả dụng: 45.000.000 đồng.
- Lệnh chuyển: 44.000.000 đồng.
- Phí và thuế: 5.500 đồng.

Tổng tiền cần ghi nợ là 44.005.500 đồng, thấp hơn số dư khả dụng 45 triệu. Lệnh có thể được chấp nhận nếu các điều kiện khác đạt; sau ghi sổ, số dư sổ còn 5.994.500 đồng và số dư khả dụng còn 994.500 đồng nếu khoản giữ 5 triệu vẫn tồn tại.

Nếu khách hàng yêu cầu chuyển 45 triệu đồng và phải trả thêm 5.500 đồng phí/thuế, tổng 45.005.500 đồng vượt số dư khả dụng. Không được chỉ kiểm tra số tiền chuyển mà bỏ qua phí khi xác định đủ tiền.

## 11. Hạn mức và quyền phê duyệt theo kênh

Mỗi giao dịch cần kiểm tra:
- Hạn mức tối đa một lệnh.
- Tổng số tiền đã sử dụng trong ngày.
- Lệnh đang chờ đã chiếm dụng hạn mức.
- Quyền của chủ tài khoản/người được ủy quyền.
- Quyền lập và duyệt của người dùng doanh nghiệp.
- Ngưỡng cần kiểm soát viên hoặc cấp phê duyệt cao hơn.
- Các hạn chế theo trạng thái tài khoản hoặc cảnh báo tuân thủ.

Ví dụ doanh nghiệp có hạn mức tổng ngày 300 triệu, đã chuyển 200 triệu trên ứng dụng. Một lệnh 150 triệu tại quầy phải bị chặn hoặc chuyển xử lý theo quy trình xin tăng hạn mức; không được bỏ qua bộ đếm vì giao dịch đến từ kênh khác.

Nếu kênh số có giới hạn 100 triệu/lệnh và quầy cho phép 500 triệu/lệnh, đây là khác biệt kênh có chủ đích. Khách hàng chuyển 150 triệu tại quầy vẫn phải chịu hạn mức ngày, kiểm soát mục đích và cấp phê duyệt tương ứng. Quầy không được dùng như đường vòng để né hạn mức rủi ro hoặc xác thực bắt buộc.

## 12. Thông tin người nhận và kiểm soát thay đổi

Thông tin người thụ hưởng cần có:
- Tên người nhận.
- Số tài khoản.
- Ngân hàng nhận (nếu liên ngân hàng).
- Đồng tiền.
- Nội dung chuyển.
- Quan hệ với người chuyển nếu chính sách yêu cầu xác minh.

Tại quầy, nhân viên phải đọc lại thông tin quan trọng cho khách hàng xác nhận trước khi ký. Trên kênh số, màn hình xác nhận phải hiển thị rõ tài khoản nhận và tên hiển thị phù hợp dịch vụ xác minh người nhận.

Nếu thay đổi tài khoản thụ hưởng sau khi khách hàng xác nhận:
- Lệnh cũ phải được hủy hợp lệ trước khi ghi sổ hoặc xử lý theo trạng thái thực tế.
- Lệnh mới cần chỉ thị/xác nhận mới.
- Không sửa đè tài khoản nhận của lệnh đã được phê duyệt.
- Nếu lệnh cũ đã ghi sổ, phải xử lý tra soát/thu hồi hoặc giao dịch hoàn theo quy định, không thể đổi người nhận bằng thao tác sửa trường dữ liệu.

## 13. Trạng thái giao dịch phải thống nhất giữa quầy và số

| Trạng thái | Ý nghĩa | Thông tin hiển thị |
|---|---|---|
| Mới tạo | Chưa gửi yêu cầu xử lý cuối cùng. | Chưa ghi nợ. |
| Chờ xác thực | Chờ khách hàng ký/xác thực giao dịch. | Chưa được coi là lệnh hợp lệ hoàn chỉnh. |
| Chờ phê duyệt | Thiếu chữ ký/người duyệt theo ma trận quyền. | Chưa ghi sổ nếu chưa đủ phê duyệt. |
| Đã tiếp nhận | Ngân hàng nhận lệnh và kiểm tra điều kiện. | Có mã tham chiếu, chưa khẳng định ghi sổ. |
| Đang xử lý | Đang kiểm tra hoặc thực hiện bút toán. | Chưa thông báo thành công cuối cùng. |
| Đã ghi sổ | Tài khoản nguồn và tài khoản nhận đã được cập nhật theo mô hình giao dịch. | Hiển thị số tiền, phí, ngày giá trị và biên nhận. |
| Chờ xử lý tiếp | Lệnh hợp lệ nhưng đang chờ bước thanh toán/đối soát theo tuyến. | Nêu rõ tiền đã bị giữ/ghi nợ hay chưa. |
| Bị từ chối | Không đạt điều kiện hoặc không được phê duyệt. | Lý do và tác động số dư/hạn mức. |
| Đã hủy | Lệnh bị hủy hợp lệ trước khi ghi sổ hoặc theo quy tắc. | Xác nhận khoản giữ đã giải phóng nếu có. |
| Chưa rõ kết quả | Timeout hoặc thiếu xác nhận cuối. | Mã tra cứu; không yêu cầu khách tạo lệnh mới ngay. |
| Đã đảo/hoàn | Có giao dịch đảo hoặc hoàn được ghi nhận. | Liên kết mã gốc, số tiền hoàn và ngày giá trị. |

Không để màn hình quầy hiển thị “thành công” trong khi ứng dụng hiển thị “đang xử lý” cho cùng một giao dịch đã có kết quả cuối. Hai kênh phải tra cứu cùng trạng thái giao dịch gốc.

## 14. Hủy trước ghi sổ, đảo sau ghi sổ

Hủy và đảo là hai sự kiện khác nhau:

- **Hủy trước ghi sổ:** lệnh chưa tạo bút toán cuối; nếu có khoản giữ thì giải phóng khoản giữ theo quy tắc.
- **Đảo sau ghi sổ:** giao dịch đã ảnh hưởng số dư; cần tạo bút toán đảo có tham chiếu đến giao dịch gốc và lý do được duyệt.
- **Hoàn tiền:** một giao dịch ghi có mới trả lại tiền; không nhất thiết xóa giao dịch gốc.
- **Thu hồi chuyển tiền:** yêu cầu bên nhận/ngân hàng nhận hoàn trả; kết quả phụ thuộc trạng thái tiền và quy định tuyến.

Ví dụ An chuyển 20 triệu cho Bình và giao dịch đã ghi sổ. An gọi điện yêu cầu hủy vì nhập nhầm người nhận. Ngân hàng không được xóa dòng ghi sổ hoặc sửa người nhận. Cần tiếp nhận yêu cầu tra soát/thu hồi; nếu tiền được hoàn lại, ghi nhận giao dịch hoàn và cập nhật số dư theo số thực nhận.

## 15. Phân biệt retry cùng lệnh với hai lệnh hợp lệ

Đây là kiểm soát bắt buộc trên cả quầy và kênh số. Một giao dịch có thể được gửi lại do ứng dụng mất kết nối, quầy không nhận được phản hồi hoặc nhân viên tra cứu chậm. Retry cùng lệnh không được tạo lần ghi nợ thứ hai.

| Tiêu chí | Retry cùng lệnh | Hai lệnh hợp lệ độc lập |
|---|---|---|
| Ý định khách hàng | Một chỉ thị, được gửi lại để tra cứu/tiếp tục. | Hai chỉ thị riêng, khách hàng xác nhận hai lần. |
| Mã lệnh gốc | Cùng mã yêu cầu hoặc khóa chống lặp của giao dịch. | Hai mã lệnh riêng. |
| Kênh gửi | Có thể cùng kênh hoặc khách hàng tiếp tục tra cứu ở kênh khác. | Có thể cùng hoặc khác kênh; phải có hai chỉ thị độc lập. |
| Nội dung | Cùng tài khoản nguồn, người nhận, số tiền và nội dung cốt lõi. | Mỗi lệnh có nội dung và xác nhận riêng. |
| Số lần ghi nợ | Một lần. | Mỗi lệnh ghi nợ một lần nếu đủ điều kiện. |
| Phí | Không thu lại do retry. | Có thể thu phí cho từng lệnh theo biểu phí. |
| Tra cứu | Trả lại trạng thái của giao dịch gốc. | Tra cứu riêng từng mã. |

Ví dụ tài khoản An có 40 triệu đồng, không có khoản giữ:
- An tạo lệnh TRF-001 chuyển 15 triệu qua ứng dụng.
- Ngân hàng ghi sổ thành công, nhưng ứng dụng mất kết nối trước khi hiển thị kết quả.
- An mở ứng dụng lại hoặc đến quầy yêu cầu tra cứu TRF-001.
- Nhân viên/quầy tra cứu mã gốc, xác nhận đã ghi sổ và trả kết quả.
- Số dư An còn 25 triệu, không ghi nợ thêm 15 triệu.

Nếu An chủ động lập hai lệnh riêng TRF-001 và TRF-002, mỗi lệnh 15 triệu, có hai lần xác nhận riêng:
- Lệnh đầu làm số dư còn 25 triệu.
- Lệnh thứ hai làm số dư còn 10 triệu.
- Cả hai đều hợp lệ nếu hạn mức, số dư và quyền giao dịch đủ.
- Hai giao dịch có hai mã và hai bộ bút toán.

Không gộp hai lệnh độc lập thành một lệnh chỉ vì cùng số tiền/người nhận. Cũng không coi một lần retry cùng mã là lệnh thứ hai chỉ vì nó được gửi từ kênh khác.

Nếu cùng mã lệnh được gửi lại nhưng thay đổi số tiền hoặc người nhận, phải báo xung đột nội dung. Không sửa đè dữ liệu gốc; yêu cầu khách hàng lập lệnh mới và xác nhận lại.

## 16. Chuyển tiếp giữa quầy và kênh số

Khách hàng có thể bắt đầu giao dịch ở một kênh rồi dùng kênh khác để tra cứu hoặc tiếp tục. Cần phân biệt:
- Tra cứu trạng thái lệnh đã tạo.
- Bổ sung thông tin còn thiếu cho cùng hồ sơ nếu quy trình cho phép.
- Phê duyệt lệnh doanh nghiệp bởi người duyệt trên kênh số.
- Tạo một lệnh thanh toán mới.

Ví dụ doanh nghiệp lập lệnh tại quầy nhưng cần người duyệt thứ hai đang ở xa. Nếu ngân hàng cho phép phê duyệt điện tử cho lệnh đó, người duyệt phải xem đúng mã lệnh, số tiền và người nhận đã được lập tại quầy. Việc duyệt không tạo một giao dịch chuyển tiền thứ hai.

Nếu khách hàng chỉ đến quầy để hỏi kết quả của lệnh số, nhân viên phải tra cứu mã giao dịch gốc. Không lập phiếu chuyển tiền mới chỉ để “chắc chắn tiền đi”.

## 17. Giao dịch ngoài giờ và khác biệt về thời điểm phục vụ

Kênh số có thể tiếp nhận yêu cầu ngoài giờ quầy, nhưng điều đó không có nghĩa mọi loại giao dịch đều được ghi có tức thời. Cần phân biệt:
- Thời gian kênh nhận lệnh.
- Thời gian ngân hàng kiểm tra và phê duyệt.
- Thời điểm ghi sổ tài khoản nguồn.
- Thời điểm ghi có tài khoản nhận.
- Thời gian thanh toán liên ngân hàng (nếu có).
- Ngày giá trị và thời điểm bắt đầu tính lãi/phí.

Với chuyển tiền nội bộ trong cùng ngân hàng, giao dịch có thể được ghi sổ ngay nếu tài khoản và hệ thống phục vụ. Trong thời gian bảo trì hoặc khi tài khoản nhận bị hạn chế, lệnh có thể chờ xử lý hoặc bị từ chối theo quy tắc.

Với chuyển tiền liên ngân hàng, giờ cut-off và lịch thanh toán của tuyến có thể làm thay đổi thời điểm ngân hàng nhận ghi có. Không hứa “tức thời 24/7” nếu tuyến thanh toán hoặc trạng thái người nhận không bảo đảm điều đó. Thông tin trên cả quầy và kênh số phải giải thích cùng một quy tắc thời gian.

## 18. Trường hợp ngoại lệ cần xử lý giống nhau

| Ngoại lệ | Tại quầy | Trên kênh số | Kết quả nghiệp vụ |
|---|---|---|---|
| Số dư không đủ | Thông báo và không nhập/không gửi lệnh. | Từ chối trước ghi sổ. | Không ghi nợ; không thu phí nếu biểu phí không cho phép. |
| Tài khoản nguồn bị phong tỏa | Kiểm tra lý do và quyền giải tỏa. | Không cho giao dịch nếu hạn chế áp dụng. | Không bỏ qua phong tỏa chỉ vì khách hàng có mặt tại quầy. |
| Tài khoản nhận không tồn tại/không hoạt động | Xác minh lại thông tin. | Báo lỗi hoặc từ chối. | Không ghi có; nếu tiền đã đi thì xử lý theo trạng thái tuyến. |
| Người yêu cầu không đủ quyền | Đối chiếu giấy tờ/ủy quyền. | Từ chối do thiếu quyền hoặc chữ ký. | Không thực hiện giao dịch. |
| Vượt hạn mức | Trình cấp có thẩm quyền nếu được phép. | Từ chối hoặc yêu cầu phê duyệt theo chính sách. | Không chia nhỏ để né ngưỡng. |
| Chữ ký/ủy quyền không hợp lệ | Dừng xử lý và yêu cầu hồ sơ đúng. | Người dùng không có quyền không thể xác nhận. | Không ghi sổ. |
| Phí thay đổi | Thông báo mức phí có hiệu lực. | Hiển thị phí trước xác nhận. | Khách hàng phải xác nhận lại nếu tổng tiền ghi nợ thay đổi. |
| Timeout/mất phản hồi | Tra cứu mã giao dịch. | Tra cứu mã giao dịch. | Không tạo lệnh mới trước khi xác định kết quả. |
| Tài khoản nhận bị phong tỏa | Xác định có được ghi có hay phải trả lại. | Hiển thị trạng thái phù hợp. | Không thông báo đã nhận tự do nếu tiền đang bị giữ. |
| Giao dịch bị đảo/hoàn | Cung cấp mã giao dịch gốc và kết quả. | Hiển thị giao dịch hoàn liên kết. | Cập nhật số dư theo tiền thực hoàn và ngày giá trị. |

Không cho phép quầy xử lý một ngoại lệ mà kênh số từ chối chỉ vì nhân viên có thể nhập tay, trừ khi có quy trình ngoại lệ được phê duyệt và có dấu vết đầy đủ.

## 19. Khi kênh phục vụ bị gián đoạn

Nếu ứng dụng không hoạt động, khách hàng có thể chuyển sang quầy để tạo lệnh mới, nhưng trước hết cần xác định lệnh cũ có được ngân hàng tiếp nhận hay chưa. Nếu ứng dụng đã gửi lệnh và không nhận phản hồi, quầy phải tra cứu theo mã/ thông tin giao dịch và không tạo lệnh thứ hai một cách mù quáng.

Nếu quầy ngừng hoạt động, kênh số vẫn có thể tiếp nhận lệnh nếu sản phẩm và trạng thái tài khoản cho phép. Tuy nhiên:
- Quyền phê duyệt doanh nghiệp vẫn phải đủ.
- Hạn mức tổng ngày vẫn được tính chung.
- Giao dịch đang chờ vẫn chiếm dụng số dư/hạn mức nếu quy tắc quy định.
- Thời gian bảo trì hoặc sự cố phải được thông báo.
- Không chuyển trạng thái thành công khi chưa có bút toán hoặc xác nhận cuối.

Khi kênh hoạt động lại, các lệnh đã tiếp nhận phải được đối soát theo mã gốc và trạng thái; không phát lại toàn bộ hàng đợi mà không kiểm tra giao dịch đã hoàn tất.

## 20. Đối soát giao dịch đa kênh

Đối soát phải nối được hồ sơ khách hàng, kênh tạo lệnh, chỉ thị, bút toán và số dư cuối. Các trường cần đối chiếu:
- Mã giao dịch gốc và mã tham chiếu kênh.
- Kênh khởi tạo: quầy, ứng dụng, Internet Banking.
- Người lập, người xác thực, người duyệt và nhân viên xử lý.
- Tài khoản nguồn, tài khoản nhận và đồng tiền.
- Số tiền chuyển, phí, thuế và tổng tiền ghi nợ.
- Hạn mức trước/sau giao dịch và số đã sử dụng trong ngày.
- Trạng thái tiếp nhận, phê duyệt, ghi sổ, ghi có, đảo/hoàn.
- Thời điểm tạo, xác nhận, ghi sổ, ngày giá trị.
- Bút toán Nợ/Có và số dư trước/sau.
- Mã retry và các lần tra cứu cùng giao dịch gốc.
- Các khoản giữ được tạo/giải phóng.

Ví dụ nếu sổ tài khoản An đã giảm 20.005.500 đồng nhưng báo cáo kênh số hiển thị lệnh thất bại, phải tra cứu mã giao dịch và bút toán. Nếu giao dịch đã ghi sổ, cập nhật lại trạng thái cho cả quầy và kênh số. Nếu chỉ có khoản giữ mà chưa ghi sổ, không báo đã chuyển thành công và phải xử lý giải phóng/tiếp tục theo trạng thái thực tế.

Không chỉ so tổng số giao dịch theo kênh. Một giao dịch có thể được tạo trên ứng dụng, tra cứu tại quầy và hoàn tất ở hệ thống sổ cái. Nếu báo cáo đếm mỗi lần truy cập như một giao dịch mới, số liệu kênh và số lượng chuyển tiền sẽ sai.

## 21. Tải cao, độ trễ và tính đúng của số dư

Các thời điểm trả lương, cuối tháng, ngày lễ hoặc chiến dịch thanh toán có thể tạo nhiều lệnh đồng thời trên cùng một tài khoản. Ngân hàng cần bảo đảm:
- Kiểm tra số dư khả dụng tại thời điểm chấp nhận cuối cùng.
- Tổng lệnh thành công và khoản đang giữ không vượt số dư/hạn mức.
- Hai kênh không dùng hai bản số dư cũ khác nhau để cùng chấp nhận lệnh.
- Hạn mức ngày được cộng dồn xuyên kênh.
- Một mã giao dịch chỉ ghi nợ/ghi có một lần.
- Phí và thuế được tính đúng một lần.
- Trạng thái cuối được đồng bộ giữa quầy và kênh số.
- Giao dịch chưa rõ kết quả được đưa vào danh sách tra soát.

Các chỉ tiêu độ trễ cần được ngân hàng thống nhất theo loại giao dịch và SLA. Ví dụ minh họa cho chuyển tiền nội bộ:
- 95% lệnh đủ điều kiện có kết quả chấp nhận/từ chối trong 2 giây.
- 99% lệnh đã ghi sổ được hiển thị trạng thái cuối trên cả hai kênh trong 5 giây.
- Giao dịch lệch một phía được đưa vào danh sách đối soát trong chu kỳ vận hành.
- Không đánh đổi tính đúng số dư để đạt thời gian phản hồi.

Đây là ngưỡng ví dụ, không phải chuẩn chung. Nếu giao dịch cần phê duyệt thủ công, kiểm tra bổ sung hoặc xử lý ngoại lệ, SLA phải nêu rõ thời gian chờ và trạng thái.

### 21.1. Hai lệnh độc lập đồng thời

Tài khoản An có 25.000.000 đồng, không có khoản giữ. Hai lệnh độc lập từ hai kênh, mỗi lệnh 15.000.000 đồng, được gửi gần như đồng thời:
- Lệnh thứ nhất được chấp nhận và ghi nợ, số dư còn 10.000.000 đồng.
- Lệnh thứ hai phải kiểm tra lại số dư sau lệnh thứ nhất.
- Nếu phí làm tổng tiền ghi nợ vượt 10 triệu, lệnh thứ hai bị từ chối vì không đủ số dư.
- Không được để hai kênh cùng đọc số dư 25 triệu và cùng chấp nhận 15 triệu.

Nếu khách hàng có 40 triệu đồng và hai lệnh độc lập mỗi lệnh 15 triệu, cả hai có thể thành công; số dư cuối còn 10 triệu trước phí. Đó là hai lệnh hợp lệ, không phải retry.

### 21.2. Retry cùng lệnh trong tải cao

Nếu một lệnh đã ghi sổ nhưng phản hồi bị trễ, lần gửi lại phải trả kết quả giao dịch gốc. Không tạo thêm một khoản giữ, không ghi nợ thêm và không tăng số lượng giao dịch thành công.

## 22. Chỉ tiêu vận hành theo kênh

Báo cáo quản trị cần tách hiệu quả kênh và chất lượng sản phẩm:
- Số lệnh được khởi tạo tại quầy và trên kênh số.
- Số lệnh được ghi sổ thành công, bị từ chối, hủy hoặc chưa rõ kết quả.
- Tổng tiền chuyển, phí và thuế theo kênh.
- Thời gian xử lý p50/p95/p99.
- Tỷ lệ lệnh cần kiểm soát viên/người duyệt.
- Tỷ lệ lỗi do hồ sơ, chữ ký, xác thực, tài khoản nhận, số dư hoặc hạn mức.
- Số giao dịch retry và tỷ lệ retry được nhận diện đúng.
- Số giao dịch trùng, sai phí, sai ngày giá trị hoặc lệch trạng thái.
- Số giao dịch chuyển kênh để tra cứu hoặc tiếp tục.
- Số vụ tra soát và thời gian đóng tra soát.

Không đánh giá kênh số tốt hơn chỉ vì số lệnh cao hơn hoặc thời gian nhập ngắn hơn. Cần so sánh tỷ lệ thành công, sai sót, khiếu nại, giao dịch trùng và chi phí phục vụ trên cùng phạm vi sản phẩm.

## 23. Hồ sơ và dấu vết kiểm toán

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Hồ sơ khách hàng | CIF, chủ tài khoản, người đại diện, người được ủy quyền, chữ ký và trạng thái định danh. |
| Đăng ký kênh | Kênh được phép dùng, thiết bị/người dùng, ngày đăng ký, trạng thái và giới hạn. |
| Quyền giao dịch | Người lập, người duyệt, số chữ ký, hạn mức và phạm vi tài khoản. |
| Sản phẩm/biểu phí | Phiên bản điều kiện, mức phí, thuế, hạn mức và ngày hiệu lực. |
| Chỉ thị | Mã giao dịch, tài khoản nguồn/nhận, số tiền, nội dung, kênh và thời điểm xác nhận. |
| Xác thực/phê duyệt | Phương thức xác thực, người duyệt, kết quả và thời điểm. |
| Số dư/hạn mức | Số dư trước/sau, khoản giữ, hạn mức ngày trước/sau và phần còn khả dụng. |
| Bút toán | Tài khoản Nợ/Có, phí, thuế, ngày hạch toán và ngày giá trị. |
| Trạng thái | Tiếp nhận, chờ duyệt, ghi sổ, ghi có, từ chối, hủy, đảo/hoàn, chưa rõ. |
| Retry/tra soát | Mã gốc, mã lần gửi, nội dung yêu cầu, kết quả tra cứu và người xử lý. |
| Biên nhận | Số chứng từ, kênh phát hành, thời điểm và nội dung đã thông báo. |

Hồ sơ phải chứng minh được ai đã ra lệnh, qua kênh nào, đã xác thực/duyệt ra sao, điều kiện sản phẩm nào có hiệu lực, tiền bị ghi nợ bao nhiêu, người nhận được ghi có bao nhiêu và trạng thái cuối là gì.

## 24. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Cùng chỉ thị tại quầy | An chuyển 20 triệu, phí 5.000 và thuế 500, đủ quyền và số dư. | Ghi nợ 20.005.500; ghi có người nhận 20 triệu; số dư và phí khớp. |
| Cùng chỉ thị trên kênh số | Cùng tài khoản, người nhận, số tiền và biểu phí như tại quầy. | Tác động số dư và phí giống giao dịch tại quầy. |
| Phí theo kênh được công bố | Biểu phí quy định mức ưu đãi trên kênh số. | Hiển thị đúng mức phí trước xác nhận; áp dụng theo ngày hiệu lực. |
| Thiếu quyền tại quầy | Người đến quầy không phải chủ tài khoản/không có ủy quyền. | Không nhận lệnh để ghi sổ; hướng dẫn bổ sung quyền hợp lệ. |
| Thiếu quyền trên kênh số | Người dùng doanh nghiệp chỉ có quyền lập, chưa có quyền duyệt. | Lệnh chờ người duyệt; không ghi sổ trước khi đủ phê duyệt. |
| Tài khoản doanh nghiệp cần hai chữ ký | Chỉ có một người duyệt. | Không thực hiện; giữ trạng thái chờ phê duyệt. |
| Hạn mức tổng xuyên kênh | Đã chuyển 200 triệu số; yêu cầu thêm 150 triệu tại quầy, hạn mức ngày 300 triệu. | Từ chối/chuyển quy trình tăng hạn mức; không tách bộ đếm theo kênh. |
| Vượt hạn mức kênh số | Lệnh 150 triệu, giới hạn kênh số 100 triệu. | Kênh số từ chối hoặc yêu cầu quy trình được công bố; không tự giảm số tiền. |
| Đủ số dư kể cả phí | Số dư khả dụng 45 triệu, lệnh 44 triệu, phí/thuế 5.500. | Có thể chấp nhận; tổng ghi nợ 44.005.500; số dư khả dụng tính lại đúng. |
| Thiếu tiền do phí | Số dư khả dụng 45 triệu, lệnh 45 triệu và phí/thuế 5.500. | Từ chối; không chỉ kiểm tra số tiền chuyển. |
| Có khoản giữ | Số dư sổ 50 triệu, khoản giữ 5 triệu. | Số dư khả dụng là 45 triệu; kiểm tra lệnh trên số dư khả dụng. |
| Người nhận không hợp lệ | Số tài khoản không tồn tại/không nhận tiền. | Không ghi có; trả lý do hoặc chuyển tra soát nếu tiền đã đi. |
| Tài khoản nguồn bị phong tỏa | Tài khoản có hạn chế giao dịch. | Cả hai kênh áp dụng cùng quy tắc; không cho quầy bỏ qua. |
| Thay đổi người nhận sau xác nhận | Khách hàng yêu cầu sửa số tài khoản nhận. | Hủy lệnh cũ nếu còn được phép và lập chỉ thị mới; không sửa đè giao dịch đã ghi sổ. |
| Retry cùng mã qua ứng dụng | TRF-001 đã thành công, phản hồi mất, khách hàng gửi lại. | Chỉ một lần ghi nợ/ghi có; trả trạng thái giao dịch gốc. |
| Tra cứu retry tại quầy | Lệnh tạo ở kênh số, khách hàng đến quầy hỏi kết quả. | Tra cứu cùng mã gốc; không lập lệnh chuyển mới. |
| Hai lệnh độc lập qua hai kênh | TRF-001 và TRF-002, mỗi lệnh 15 triệu, hai xác nhận riêng, số dư đủ. | Hai lần ghi nợ hợp lệ; hai mã và hai bộ bút toán. |
| Cùng mã thay đổi số tiền | Retry TRF-001 nhưng số tiền khác lệnh gốc. | Báo xung đột; không ghi đè lệnh gốc. |
| Hủy trước ghi sổ | Lệnh chưa ghi sổ và được hủy hợp lệ. | Không có bút toán cuối; giải phóng khoản giữ nếu có. |
| Đảo sau ghi sổ | Lệnh đã ghi nợ/ghi có, có căn cứ đảo. | Tạo bút toán đảo liên kết mã gốc; không xóa lịch sử. |
| Giao dịch ngoài giờ | Kênh số nhận lệnh ngoài giờ quầy. | Thể hiện đúng trạng thái nhận/chờ/ghi sổ và ngày giá trị; không hứa ghi có tức thời nếu tuyến không bảo đảm. |
| Kênh số gián đoạn | Ứng dụng timeout sau khi gửi lệnh. | Khi tra cứu ở quầy, tìm mã gốc; không phát sinh lệnh mới do thiếu phản hồi. |
| Quầy gián đoạn | Khách hàng dùng kênh số khi quầy ngừng phục vụ. | Kiểm tra cùng hạn mức, quyền và điều kiện sản phẩm. |
| Hai lệnh đồng thời vượt số dư | Số dư 25 triệu, hai lệnh độc lập mỗi lệnh 15 triệu. | Chỉ lệnh đủ điều kiện theo thứ tự được ghi sổ; lệnh còn lại kiểm tra lại số dư và bị từ chối nếu thiếu. |
| Hai lệnh đồng thời đủ số dư | Số dư 40 triệu, hai lệnh độc lập mỗi lệnh 15 triệu, bỏ qua phí. | Cả hai có thể thành công; số dư còn 10 triệu. |
| Trạng thái khác nhau giữa kênh | Giao dịch đã ghi sổ nhưng một kênh vẫn báo đang xử lý. | Cả hai tra cứu cùng trạng thái giao dịch gốc; không tạo lệnh khác. |
| Sai phí hoặc thu hai lần | Một giao dịch có retry nhưng bị tính phí hai lần. | Phát hiện và điều chỉnh/hoàn phí theo căn cứ; phí chỉ thu đúng một lần. |
| Đối soát cuối ngày | Có lệnh quầy, lệnh số, retry, hủy và đảo. | Khớp mã giao dịch, bút toán, số dư, phí, hạn mức và trạng thái; mọi chênh lệch có người xử lý. |
| Tải cao | Nhiều lệnh trên cùng tài khoản từ quầy và số. | Không vượt số dư/hạn mức, không ghi trùng, trạng thái nhất quán; p95/p99 trong ngưỡng đã thống nhất. |

Nghiệm thu chỉ đạt khi cùng một sản phẩm áp dụng đúng điều kiện, phí, hạn mức và cách ghi sổ trên cả hai kênh; hồ sơ khách hàng và quyền phê duyệt được kiểm tra theo đúng kênh; số dư và phí thay đổi chính xác; một retry chỉ tạo một giao dịch có hiệu lực; hai chỉ thị độc lập được ghi nhận riêng; và trạng thái, biên nhận, bút toán cùng kết quả đối soát thống nhất giữa quầy và kênh số.
