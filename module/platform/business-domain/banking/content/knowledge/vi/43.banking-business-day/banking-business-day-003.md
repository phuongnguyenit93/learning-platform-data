# Ngày lịch thay đổi trong khi ngày nghiệp vụ còn mở

Ngày lịch chuyển sang ngày mới lúc 00:00 theo múi giờ của ngân hàng, nhưng ngày nghiệp vụ có thể vẫn giữ nguyên cho đến khi quy trình đóng ngày hoàn tất. Vì vậy, một giao dịch có dấu thời gian sau nửa đêm vẫn có thể thuộc ngày nghiệp vụ trước đó nếu giao dịch được ghi sổ trong phiên ngày còn mở và quy tắc sản phẩm cho phép. Ngược lại, việc ngày nghiệp vụ chưa đóng không có nghĩa mọi kênh hoặc mọi tuyến thanh toán vẫn nhận và quyết toán giao dịch của ngày cũ.

Khi phân tích một giao dịch qua thời điểm đổi ngày, phải tách ít nhất năm thông tin: dấu thời gian thực tế, ngày lịch, ngày nghiệp vụ, ngày hạch toán và ngày giá trị. Hạn mức ngày, cut-off của kênh, lịch thanh toán và ngày tính lãi cũng có thể dùng những mốc khác nhau. Không suy ra tất cả các ngày này từ một trường ngày duy nhất.

Bài này dùng tình huống ngân hàng tại Việt Nam: ngày lịch D chuyển sang D+1 lúc 00:00, trong khi phiên ngày nghiệp vụ D vẫn mở đến khi quy trình đóng ngày hoàn tất. Mục tiêu là xác định giao dịch được nhận, duyệt, giữ tiền, ghi sổ và tính hạn mức ra sao trong khoảng thời gian đó; đồng thời bảo đảm sao kê, sổ cái và đối soát giải thích được vì sao dấu thời gian thuộc D+1 nhưng ngày hạch toán vẫn là D.

## 1. Phân biệt các loại ngày và thời điểm

| Trường thông tin | Ý nghĩa | Dùng để quyết định |
|---|---|---|
| Dấu thời gian tạo yêu cầu | Thời điểm khách hàng hoặc nhân viên khởi tạo chỉ thị. | Xác định khi nào ý định giao dịch được gửi đến ngân hàng. |
| Dấu thời gian xác thực/phê duyệt | Thời điểm khách hàng hoặc người duyệt hoàn tất xác nhận. | Xác định khi nào chỉ thị đủ quyền để tiếp tục. |
| Dấu thời gian tiếp nhận | Thời điểm ngân hàng nhận lệnh hợp lệ từ kênh. | Xác định thời điểm ngân hàng chịu trách nhiệm xử lý theo điều kiện dịch vụ. |
| Dấu thời gian ghi sổ | Thời điểm bút toán được ghi nhận có hiệu lực. | Truy nguyên thứ tự giao dịch và trạng thái số dư. |
| Ngày lịch | Ngày theo lịch dân sự tại múi giờ được quy định. | Hiển thị ngày giao dịch, lịch làm việc và một số hạn mức theo ngày. |
| Ngày nghiệp vụ | Ngày đang được hệ thống ngân hàng xử lý trong phiên sổ sách. | Gom giao dịch vào chu kỳ vận hành, báo cáo và đóng ngày. |
| Ngày hạch toán | Ngày ghi nhận nghiệp vụ trong sổ kế toán. | Xác định kỳ ghi nhận kế toán và báo cáo sổ cái. |
| Ngày giá trị | Ngày có hiệu lực cho tính lãi, sử dụng tiền hoặc quyết toán theo sản phẩm. | Tính lãi tiền gửi, lãi vay và nghĩa vụ thanh toán. |
| Ngày hạn mức | Ngày mà giao dịch tiêu thụ hạn mức ngày của khách hàng/tài khoản. | Cộng dồn và đặt lại hạn mức theo chính sách. |
| Ngày thanh toán tuyến | Ngày mà hệ thống thanh toán hoặc ngân hàng đối tác quyết toán. | Xác định thời điểm tiền đến/đi thực tế trên tuyến. |

Các trường có thể trùng nhau nhưng không mặc nhiên phải trùng. Một giao dịch được khởi tạo vào D, duyệt vào D+1, ghi sổ trong phiên nghiệp vụ D, nhưng có ngày giá trị D+1 vì đã qua cut-off của sản phẩm. Nếu chỉ lưu một ngày duy nhất, ngân hàng khó giải thích được số dư, lãi, hạn mức và trạng thái thanh toán.

## 2. Ngày nghiệp vụ là phiên làm việc của ngân hàng

Ngày nghiệp vụ là mốc điều hành sổ sách mà ngân hàng dùng để gom giao dịch, chạy kiểm soát, lập báo cáo và thực hiện quy trình cuối ngày. Ngày này thường được mở, duy trì, đóng và chuyển sang ngày tiếp theo theo lịch vận hành.

Một ngày nghiệp vụ có thể:
- Bắt đầu trước hoặc sau 00:00 tùy lịch vận hành.
- Tiếp tục mở sau khi ngày lịch đã đổi.
- Có thời gian ngừng nhận một số loại giao dịch để chạy đối soát.
- Được đóng sau khi các kiểm soát và xử lý cuối ngày hoàn tất.
- Chuyển sang ngày nghiệp vụ tiếp theo sau khi trạng thái đóng được xác nhận.

Không giả định mọi ngân hàng đều đóng ngày lúc 00:00. Giờ mở/đóng, múi giờ và quy tắc xử lý trong thời gian chuyển ngày phải được xác định trong lịch vận hành của ngân hàng và từng sản phẩm.

## 3. Ví dụ qua nửa đêm khi ngày nghiệp vụ D còn mở

Giả định:
- Ngày lịch D là 15/12.
- Ngày lịch D+1 là 16/12.
- Múi giờ ngân hàng là Asia/Ho_Chi_Minh (UTC+7).
- Phiên ngày nghiệp vụ D vẫn mở đến 02:00 ngày 16/12.
- Quy tắc của sản phẩm chuyển tiền nội bộ: lệnh được xác thực và ghi sổ trước thời điểm đóng phiên thì mang ngày nghiệp vụ/ngày hạch toán D.
- Ngày giá trị của lệnh được xác định riêng theo điều kiện sản phẩm; ví dụ này dùng D+1.

Diễn biến:

| Thời điểm địa phương | Sự kiện | Ngày nghiệp vụ đang mở |
|---|---|---|
| 15/12 23:58 | Khách hàng tạo lệnh chuyển tiền. | D |
| 16/12 00:00 | Ngày lịch chuyển sang D+1. | Vẫn là D |
| 16/12 00:07 | Khách hàng hoàn tất xác thực. | Vẫn là D |
| 16/12 00:10 | Ngân hàng tiếp nhận và kiểm tra lệnh. | Vẫn là D |
| 16/12 00:12 | Lệnh được ghi sổ thành công. | Vẫn là D |
| 16/12 02:00 | Quy trình đóng ngày D hoàn tất. | Chuyển sang D+1 |

Theo giả định này, giao dịch có dấu thời gian ghi sổ 16/12 00:12, ngày nghiệp vụ D và ngày hạch toán D; ngày giá trị là D+1. Đây không phải sai ngày nếu chính sách sản phẩm và quy tắc ngày nghiệp vụ cho phép, đồng thời khách hàng được thông báo rõ ngày giá trị.

Nếu cùng lệnh chỉ được duyệt sau khi phiên D đã đóng, ngân hàng không được tự gán ngày hạch toán D chỉ vì khách hàng đã tạo yêu cầu lúc 23:58. Phải áp dụng quy tắc cho lệnh chờ qua ngày: ghi sổ vào D+1, giữ ngày tạo ban đầu để truy nguyên và xác định ngày giá trị theo sản phẩm.

## 4. Thời điểm nào quyết định ngày nghiệp vụ?

Ngân hàng phải xác định rõ sự kiện làm chốt ngày nghiệp vụ. Có thể là thời điểm lệnh được tiếp nhận hợp lệ, thời điểm đủ phê duyệt, thời điểm ghi sổ hoặc một mốc khác theo sản phẩm. Quy tắc phải nhất quán và không được thay đổi tùy tiện sau khi biết kết quả giao dịch.

| Trường hợp | Câu hỏi nghiệp vụ phải trả lời |
|---|---|
| Lệnh được tạo trước nửa đêm nhưng xác thực sau nửa đêm | Ngày nghiệp vụ dựa trên thời điểm tạo hay thời điểm đủ xác thực? |
| Lệnh đủ xác thực trước nửa đêm nhưng được ghi sổ sau nửa đêm | Có giữ ngày nghiệp vụ tại thời điểm tiếp nhận hay dùng phiên ghi sổ? |
| Lệnh đang chờ người duyệt khi ngày lịch đổi | Ngày nào được dùng nếu người duyệt xác nhận trong phiên D còn mở? |
| Lệnh đã giữ tiền nhưng chưa ghi sổ | Khoản giữ chiếm dụng hạn mức ngày nào và khi nào được giải phóng? |
| Lệnh được nhận trước cut-off nhưng tuyến thanh toán đã đóng | Ngày hạch toán và ngày thanh toán có thể khác nhau ra sao? |
| Lệnh bị từ chối sau nửa đêm | Hạn mức và khoản giữ của ngày nào được hoàn lại? |

Đối với từng sản phẩm, tài liệu nghiệp vụ phải ghi:
- Sự kiện chốt ngày.
- Múi giờ dùng để xác định ngày.
- Giờ cut-off và cách xử lý tại đúng thời điểm biên.
- Quy tắc cho giao dịch đang chờ.
- Quy tắc khi phiên đóng trước khi giao dịch hoàn tất.
- Cách hiển thị ngày cho khách hàng.
- Cách xử lý sửa đổi, hủy, đảo và hoàn sau ngày đóng.

Không dùng dấu thời gian tạo yêu cầu để mặc nhiên gán ngày hạch toán nếu quy tắc chốt ngày dựa trên thời điểm ghi sổ.

## 5. Trạng thái phiên ngày nghiệp vụ

Có thể mô hình hóa phiên ngày nghiệp vụ bằng các trạng thái sau:

| Trạng thái | Ý nghĩa | Quy tắc giao dịch |
|---|---|---|
| Chưa mở | Phiên ngày chưa bắt đầu. | Không ghi sổ vào ngày đó; lệnh được xếp lịch theo quy tắc sản phẩm. |
| Đang mở | Phiên ngày đang nhận và ghi sổ. | Nhận giao dịch theo giờ hoạt động và cut-off từng tuyến. |
| Đang đóng | Ngừng hoặc hạn chế tiếp nhận; xử lý hàng đợi, kiểm soát và đối soát. | Giao dịch mới có thể bị từ chối hoặc xếp sang ngày tiếp theo; không tự ghi vào ngày đang đóng. |
| Đã đóng | Sổ ngày đã chốt. | Không ghi thêm giao dịch thông thường vào ngày đã đóng. |
| Đang mở ngày mới | Phiên ngày kế tiếp đã được kích hoạt. | Giao dịch mới được gán ngày theo quy tắc của phiên mới. |
| Đóng lỗi/chờ xử lý | Quy trình cuối ngày chưa hoàn tất. | Giữ trạng thái kiểm soát; không tự tuyên bố ngày đã đóng hoặc tự mở ngày mới khi chưa đủ điều kiện. |

Việc ngày lịch đã đổi không tự chuyển trạng thái phiên từ Đang mở sang Đã đóng. Ngược lại, ngày nghiệp vụ có thể đã chuyển sang Đang đóng trước 00:00 theo lịch vận hành. Trạng thái phiên là dữ liệu điều khiển chính thức cho việc ghi sổ.

## 6. Phân biệt thời điểm đổi ngày với cut-off của từng kênh

Một ngày nghiệp vụ còn mở không có nghĩa mọi kênh đều còn nhận mọi loại giao dịch.

Ví dụ:
- Ứng dụng số có thể tiếp tục nhận lệnh chuyển tiền nội bộ.
- Quầy đã đóng cửa và không còn tiếp nhận chỉ thị giấy.
- Tuyến thanh toán liên ngân hàng đã qua cut-off nên lệnh được ghi nhận chờ xử lý ngày tiếp theo.
- Giao dịch ngoại tệ có thể đã qua giờ chốt tỷ giá.
- Lệnh thu nợ tự động có thể vẫn chạy theo lịch riêng.
- Một số giao dịch thẻ vẫn được tiếp nhận nhưng quyết toán theo lô sau đó.

Cần phân biệt giờ nhận lệnh, giờ xác thực, giờ ghi sổ, giờ cut-off của tuyến và giờ quyết toán. Không trả lời khách hàng rằng “ngày nghiệp vụ còn mở nên giao dịch chắc chắn được thanh toán trong ngày”.

## 7. Múi giờ và thời điểm chuẩn

Ngân hàng cần xác định múi giờ chuẩn cho từng hoạt động:
- Múi giờ của ngân hàng hoặc pháp nhân vận hành.
- Múi giờ của chi nhánh/kênh tiếp nhận.
- Múi giờ của hệ thống thanh toán.
- Múi giờ của thị trường ngoại hối hoặc đối tác.
- Múi giờ hiển thị cho khách hàng.

Đối với giao dịch trong nước tại Việt Nam, ví dụ này sử dụng UTC+7. Với giao dịch xuyên biên giới, múi giờ của ngân hàng nhận hoặc lịch thanh toán có thể khác. Dữ liệu kiểm toán nên lưu dấu thời gian chuẩn có múi giờ/UTC và thời gian địa phương để có thể dựng lại chính xác thời điểm xảy ra.

Không so sánh hai chuỗi thời gian địa phương từ hai múi giờ khác nhau mà không quy đổi. Nếu một thị trường có thay đổi giờ mùa hè, ngày lịch địa phương có thể có ngày 23 hoặc 25 giờ; quy tắc ngày nghiệp vụ phải dựa trên lịch và múi giờ đã cấu hình, không giả định mỗi ngày luôn đúng 24 giờ.

## 8. Ảnh hưởng đến ngày hạch toán và sổ cái

Ngày hạch toán xác định giao dịch thuộc kỳ sổ kế toán nào. Khi ngày lịch đổi nhưng phiên nghiệp vụ D còn mở, giao dịch có thể vẫn được ghi vào ngày hạch toán D theo quy tắc đã công bố.

Cần kiểm soát:
- Một bộ bút toán phải dùng ngày hạch toán nhất quán theo sự kiện chốt.
- Các dòng Nợ/Có của cùng bộ phải cân bằng trong cùng đồng tiền hạch toán.
- Không để một phía của bộ bút toán vào D và phía còn lại vào D+1 nếu không có mô hình clearing/điều chỉnh được thiết kế rõ.
- Sổ phụ khách hàng và GL phải phản ánh cùng kết quả theo quy tắc đồng bộ.
- Báo cáo ngày D phải bao gồm đúng giao dịch được gán ngày hạch toán D, kể cả khi dấu thời gian thực tế sau 00:00.
- Báo cáo theo thời điểm thực tế phải vẫn cho thấy giao dịch xảy ra vào ngày lịch D+1.

Không sửa dấu thời gian thực tế về 23:59 ngày D để làm cho giao dịch có vẻ thuộc ngày cũ. Phải giữ thời điểm thực và ngày hạch toán riêng biệt.

## 9. Ví dụ số dư và bút toán qua nửa đêm

Giả định tài khoản nguồn A có 500.000.000 đồng, tài khoản nhận B có 20.000.000 đồng. Lệnh chuyển tiền nội bộ 80.000.000 đồng được ghi sổ lúc 00:12 ngày lịch D+1, trong khi ngày nghiệp vụ D vẫn mở. Phí là 10.000 đồng, thuế trên phí giả định 1.000 đồng. Tổng ghi nợ là 80.011.000 đồng.

Theo quy tắc ví dụ:
- Dấu thời gian ghi sổ: 16/12 00:12.
- Ngày nghiệp vụ: 15/12 (D).
- Ngày hạch toán: 15/12 (D).
- Ngày giá trị: 16/12 (D+1).
- Ngày hạn mức: xác định riêng theo chính sách hạn mức của sản phẩm.

Bút toán:

| Bút toán | Nợ | Có |
|---|---:|---:|
| Ghi nợ tài khoản nguồn A | Tiền gửi khách hàng A: 80.011.000 | |
| Ghi có tài khoản nhận B | | Tiền gửi khách hàng B: 80.000.000 |
| Ghi nhận phí | | Thu nhập phí: 10.000 |
| Ghi nhận thuế trên phí | | Thuế phải nộp: 1.000 |
| **Tổng** | **80.011.000** | **80.011.000** |

Biến động số dư:
- Tài khoản A: 500.000.000 − 80.011.000 = 419.989.000 đồng.
- Tài khoản B: 20.000.000 + 80.000.000 = 100.000.000 đồng.
- Tổng Nợ bằng tổng Có: 80.011.000 đồng.

Ngày hạch toán D không làm thay đổi dấu thời gian thực tế 16/12 00:12. Ngày giá trị D+1 có thể khiến hiệu lực tính lãi hoặc quyền sử dụng tiền bắt đầu theo ngày D+1, tùy sản phẩm. Phí và thuế là giả định minh họa; sơ đồ tài khoản thực tế theo chính sách ngân hàng.

## 10. Ngày hạn mức có thể khác ngày nghiệp vụ

Hạn mức ngày cần có định nghĩa riêng. Có ngân hàng đặt lại hạn mức theo ngày lịch tại múi giờ khách hàng/tài khoản; có sản phẩm dùng ngày nghiệp vụ; một số giới hạn có thể tính theo chu kỳ 24 giờ hoặc theo ngày làm việc của tuyến. Không được mặc nhiên dùng ngày hạch toán làm khóa cộng dồn hạn mức.

Ví dụ khách hàng có hạn mức 100 triệu/ngày:
- Đã chuyển 90 triệu vào ngày lịch D.
- Tạo lệnh 20 triệu lúc 23:58 ngày D.
- Xác thực và ghi sổ lúc 00:12 ngày D+1.
- Ngày nghiệp vụ vẫn là D.

Có hai chính sách có thể dẫn đến kết quả khác nhau:

| Chính sách hạn mức | Lệnh 20 triệu được tính vào ngày nào? | Hệ quả |
|---|---|---|
| Theo ngày lịch địa phương | D+1, nếu sự kiện tiêu thụ hạn mức là lúc ghi nhận/giữ hạn mức lúc 00:12. | Hạn mức D+1 bị sử dụng 20 triệu; 90 triệu trước đó thuộc D. |
| Theo ngày nghiệp vụ | D, vì phiên D vẫn mở khi lệnh được ghi nhận theo quy tắc. | Tổng sử dụng D thành 110 triệu; phải có ngoại lệ hoặc từ chối nếu vượt giới hạn. |

Đây là ví dụ về hai chính sách khác nhau, không phải ngân hàng được tùy chọn tùy giao dịch. Mỗi sản phẩm phải công bố ngày hạn mức và sự kiện tiêu thụ hạn mức. Nếu lệnh đã giữ hạn mức trước nửa đêm, việc chuyển ngày không được làm khoản giữ biến mất rồi cho phép dùng lại cùng phần hạn mức.

## 11. Phân biệt reset hạn mức với đóng ngày kế toán

Đặt lại hạn mức và đóng ngày kế toán là hai sự kiện độc lập:
- Hạn mức theo ngày lịch có thể reset lúc 00:00 dù ngày nghiệp vụ cũ vẫn mở.
- Hạn mức theo ngày nghiệp vụ chỉ reset khi ngày nghiệp vụ mới được kích hoạt.
- Đóng sổ kế toán có thể diễn ra sau khi một số hạn mức đã reset.
- Một giao dịch đang chờ có thể tiếp tục chiếm dụng hạn mức cũ hoặc mới theo quy tắc sản phẩm.
- Retry của giao dịch cũ không được tiêu thụ hạn mức lần thứ hai.

Nếu hệ thống reset hạn mức tại 00:00 nhưng báo cáo ngày nghiệp vụ D vẫn tiếp tục nhận giao dịch, báo cáo phải thể hiện rõ giao dịch thuộc ngày hạch toán D nhưng tiêu thụ hạn mức D+1 nếu đó là chính sách đã chọn.

## 12. Giao dịch đang chờ qua thời điểm đổi ngày

Một lệnh có thể đã được tạo hoặc giữ tiền trước nửa đêm nhưng chưa được ghi sổ. Cần xác định:
- Lệnh đã đủ xác thực và phê duyệt chưa.
- Khoản giữ đã được tạo chưa và giữ bao nhiêu.
- Hạn mức đã bị chiếm dụng chưa.
- Phiên ngày D còn mở hay đã chuyển sang Đang đóng.
- Cut-off của kênh/tuyến đã qua chưa.
- Ngày hạch toán được chốt ở sự kiện nào.
- Nếu chuyển sang D+1, khoản giữ cũ được duy trì hay giải phóng.
- Khách hàng có cần xác nhận lại nếu phí, tỷ giá hoặc ngày giá trị thay đổi không.

Không tự chuyển lệnh chờ sang ngày mới mà không kiểm tra hiệu lực của chỉ thị, tỷ giá, phí và hạn mức. Nếu quyết định phê duyệt hoặc báo giá đã hết hiệu lực, phải yêu cầu xác nhận/phê duyệt lại theo quy tắc.

## 13. Lệnh được khởi tạo trước nửa đêm nhưng duyệt sau nửa đêm

Ví dụ doanh nghiệp lập lệnh 300 triệu lúc 23:55 ngày D, cần hai người duyệt. Người thứ nhất duyệt 23:58, người thứ hai duyệt 00:08 ngày D+1, trong khi phiên D còn mở đến 02:00.

Ngân hàng cần xác định:
- Thời điểm đủ hai chữ ký có phải sự kiện chốt ngày không.
- Nếu đủ chữ ký trước 02:00, lệnh có được gán ngày nghiệp vụ D không.
- Hạn mức ngày tính theo ngày lịch hay ngày nghiệp vụ.
- Lệnh có còn trong cut-off của tuyến thanh toán không.
- Báo giá, phí và điều kiện giao dịch có còn hiệu lực tại 00:08 không.
- Nếu người duyệt thứ hai xác nhận sau 02:00, lệnh chuyển sang ngày nào.

Nếu chính sách quy định ngày hạch toán dựa trên thời điểm đủ phê duyệt và ghi sổ, lệnh có thể thuộc D khi hoàn tất trước khi D đóng. Nếu chính sách dựa trên thời điểm khởi tạo/tiếp nhận, cần có quy tắc rõ về thời hạn hoàn tất phê duyệt. Không suy luận chỉ từ việc người lập đã bấm gửi trước nửa đêm.

## 14. Lệnh được tiếp nhận trước cut-off nhưng tuyến thanh toán đã đóng

Một giao dịch có thể được ngân hàng tiếp nhận và ghi nhận trong ngày nghiệp vụ D nhưng tuyến thanh toán liên ngân hàng đã hết giờ xử lý. Khi đó:
- Ngày hạch toán có thể là D theo phiên ngân hàng.
- Khoản tiền có thể được ghi nợ khách hàng hoặc giữ chờ theo sản phẩm.
- Clearing/phải trả thanh toán có thể tồn tại đến phiên tuyến tiếp theo.
- Ngày thanh toán/ngày giá trị có thể là D+1 hoặc ngày làm việc kế tiếp.
- Khách hàng phải được thông báo rõ trạng thái và thời điểm dự kiến.

Không ghi Có tài khoản nhận cuối cùng chỉ vì ngân hàng đã ghi Nợ khách hàng. Nếu tuyến chưa quyết toán, dùng tài khoản clearing/phải trả phù hợp và theo dõi mã giao dịch đến khi có kết quả.

## 15. Ngày giá trị và tính lãi

Ngày giá trị không nhất thiết trùng ngày lịch, ngày nghiệp vụ hoặc ngày hạch toán. Đối với tiền gửi và khoản vay, chênh lệch một ngày có thể ảnh hưởng tiền lãi.

Cần xác định:
- Ngày giá trị của giao dịch ghi Có tiền gửi.
- Ngày giá trị của giao dịch ghi Nợ.
- Ngày bắt đầu/kết thúc tính lãi.
- Quy tắc ngày nghỉ và ngày không làm việc.
- Cơ sở ngày tính lãi của sản phẩm.
- Cách xử lý giao dịch bị trả lại hoặc đảo sau ngày giá trị.
- Có tính lãi hồi tố hay điều chỉnh lãi khi ngày giá trị thay đổi không.

Ví dụ một khoản tiền được ghi sổ lúc 00:12 ngày D+1 nhưng ngày giá trị là D+1. Sổ cái có thể ghi hạch toán D theo phiên còn mở, nhưng lãi tiền gửi của người nhận bắt đầu từ D+1 nếu điều khoản quy định như vậy. Không dùng ngày hạch toán D để tự động tính lãi từ D.

Nếu ngày giá trị được điều chỉnh sau khi đã tính lãi, phải tính lại phần lãi chênh lệch và ghi nhận bút toán điều chỉnh có căn cứ. Không sửa trực tiếp số dư gốc để che phần lãi sai.

## 16. Giao dịch tiền gửi, tiền gửi có kỳ hạn và ngày đáo hạn

Khi ngày lịch đổi nhưng ngày nghiệp vụ còn mở, các giao dịch tiền gửi có thể liên quan:
- Nộp/rút tiền mặt.
- Chuyển vào tài khoản tiết kiệm.
- Mở tiền gửi có kỳ hạn.
- Tái tục tiền gửi.
- Tất toán trước hạn.
- Chi trả gốc và lãi khi đáo hạn.

Ngày hạch toán và ngày giá trị cần được xác định theo sản phẩm. Nếu khách hàng đặt lệnh tái tục trước nửa đêm nhưng giao dịch chỉ đủ điều kiện sau khi ngày lịch đổi, ngân hàng phải xác định ngày đáo hạn cũ, ngày tái tục mới, lãi suất áp dụng và thời điểm hiệu lực. Không tự áp dụng lãi suất hoặc ngày đáo hạn của D nếu điều kiện sản phẩm đã chuyển sang D+1.

Nếu ngày đáo hạn rơi vào ngày nghỉ, quy tắc chuyển ngày phải theo hợp đồng và lịch sản phẩm. Ngày lịch đổi trong khi phiên D còn mở không tự thay đổi quy tắc đáo hạn.

## 17. Thu nợ tự động và lịch trả nợ qua nửa đêm

Lệnh thu nợ tự động có thể chạy trong cửa sổ cuối ngày hoặc đầu ngày mới. Cần phân biệt:
- Ngày đến hạn theo hợp đồng.
- Ngày chạy thu nợ.
- Ngày nghiệp vụ ghi sổ.
- Ngày giá trị của khoản thu.
- Ngày phân loại quá hạn nếu khách hàng không đủ tiền.
- Ngày hạn mức tài khoản bị chiếm dụng (nếu có thấu chi).

Ví dụ khoản vay đến hạn ngày D, lệnh thu tự động chạy lúc 00:20 ngày lịch D+1 trong khi phiên nghiệp vụ D còn mở. Nếu chính sách thu nợ quy định thu trong phiên D và ngày giá trị là D, giao dịch có thể được gán ngày D theo quy tắc. Nếu chính sách quy định ngày thu theo thời điểm thực tế, ngày thu là D+1. Hệ thống phải không thu cùng nghĩa vụ hai lần khi batch được chạy lại sau nửa đêm.

Nếu tài khoản đã bị ghi nợ nhưng sổ khoản vay chưa cập nhật, phải giữ trạng thái tra soát và đối chiếu mã thu nợ gốc. Không chạy lại lệnh mới chỉ vì ngày lịch đã đổi.

## 18. Ngày giá trị và ngày thanh toán của ngoại tệ

Giao dịch ngoại tệ có thể phụ thuộc lịch nghỉ và cut-off của từng đồng tiền/thị trường. Ngày nghiệp vụ của ngân hàng tại Việt Nam không tự quyết định ngày thanh toán của mọi đồng tiền.

Cần lưu:
- Đồng tiền giao dịch.
- Múi giờ và lịch của thị trường liên quan.
- Ngày giao dịch, ngày giá trị và ngày thanh toán.
- Tỷ giá và thời điểm chốt.
- Phí và quy tắc làm tròn.
- Ngày nghỉ của ngân hàng đại lý.
- Trạng thái xác nhận thanh toán từ đối tác.

Nếu ngày lịch tại Việt Nam đã là D+1 nhưng thị trường/đối tác vẫn đang ở ngày D, không được gán ngày giá trị chỉ dựa vào đồng hồ địa phương của một kênh. Áp dụng lịch đồng tiền và điều khoản giao dịch tương ứng.

## 19. Lệnh retry sau nửa đêm và chống ghi nhận trùng

Retry là việc gửi lại cùng một chỉ thị do timeout, mất phản hồi hoặc không biết kết quả cuối. Retry không phải giao dịch mới chỉ vì dấu thời gian gửi lại thuộc ngày lịch D+1.

| Tiêu chí | Retry cùng lệnh | Hai lệnh độc lập |
|---|---|---|
| Mã giao dịch gốc | Cùng mã tham chiếu/khóa chống lặp. | Hai mã riêng. |
| Ý định khách hàng | Một chỉ thị được gửi lại để tra cứu hoặc tiếp tục. | Hai chỉ thị được xác nhận riêng. |
| Dấu thời gian | Lần gửi lại có thể thuộc ngày lịch mới. | Mỗi lệnh có thời điểm tạo riêng. |
| Ngày nghiệp vụ | Tra cứu ngày đã gán cho giao dịch gốc. | Gán theo quy tắc chốt ngày của từng lệnh. |
| Ngày hạn mức | Không tiêu thụ lần thứ hai; giữ phân bổ ban đầu theo chính sách. | Mỗi lệnh tiêu thụ hạn mức theo ngày được xác định. |
| Bút toán | Một bộ bút toán có hiệu lực. | Mỗi lệnh có bộ bút toán riêng. |
| Phí | Không thu lần hai do retry. | Thu theo từng lệnh nếu biểu phí quy định. |

Ví dụ TRF-001 được ghi sổ thành công lúc 23:59 ngày D nhưng phản hồi bị mất. Khách hàng gửi lại cùng mã lúc 00:05 ngày D+1:
- Ngân hàng tra cứu TRF-001 và bộ bút toán gốc.
- Trả lại trạng thái đã ghi sổ.
- Không ghi nợ tài khoản thêm lần nữa.
- Không tiêu thụ hạn mức D+1 lần nữa.
- Không thu phí lần thứ hai.
- Báo cáo vẫn gắn giao dịch với ngày nghiệp vụ/ngày hạn mức gốc theo chính sách.

Nếu khách hàng tạo TRF-002 với chỉ thị mới, dù cùng số tiền và người nhận, đó là giao dịch độc lập. Lệnh mới phải kiểm tra số dư và hạn mức theo ngày được quy định; không gộp với retry TRF-001.

Nếu cùng mã TRF-001 được gửi lại nhưng đổi số tiền hoặc tài khoản nhận, báo xung đột nội dung và không ghi đè dữ liệu gốc.

## 20. Hai lệnh độc lập cùng đến sát thời điểm đổi ngày

Giả định khách hàng có hạn mức 100 triệu theo ngày lịch địa phương:
- Lệnh TRF-101 60 triệu được ghi nhận lúc 23:58 ngày D.
- Lệnh TRF-102 50 triệu được gửi lúc 00:02 ngày D+1.
- Ngày nghiệp vụ D vẫn còn mở.

Nếu chính sách hạn mức là ngày lịch và sự kiện tiêu thụ hạn mức là thời điểm ghi nhận/giữ hạn mức:
- TRF-101 tiêu thụ 60 triệu của D.
- TRF-102 tiêu thụ 50 triệu của D+1.
- Mỗi ngày không vượt hạn mức 100 triệu.
- Tuy nhiên, số dư tài khoản vẫn phải được kiểm tra liên tục; việc reset hạn mức không tạo thêm tiền.

Nếu chính sách hạn mức là ngày nghiệp vụ:
- Cả hai lệnh có thể cùng thuộc D.
- Tổng sử dụng là 110 triệu.
- Lệnh thứ hai cần ngoại lệ hoặc bị từ chối nếu hạn mức không cho phép.

Hai kết quả khác nhau xuất phát từ định nghĩa ngày hạn mức, không phải từ việc ngày hạch toán tự thay đổi. Phải công bố chính sách cho khách hàng và áp dụng nhất quán trên mọi kênh.

## 21. Giao dịch đã giữ tiền nhưng chưa ghi sổ

Khoản giữ có thể được tạo trước nửa đêm và còn tồn tại sau khi ngày lịch đổi. Cần theo dõi:
- Mã giao dịch gốc.
- Số tiền gốc và phí được giữ.
- Ngày tạo khoản giữ.
- Ngày hạn mức bị chiếm dụng.
- Ngày nghiệp vụ của yêu cầu.
- Thời hạn khoản giữ.
- Trạng thái phê duyệt và ghi sổ.
- Điều kiện giải phóng hoặc chuyển tiếp.

Không tự giải phóng khoản giữ chỉ vì ngày lịch mới bắt đầu. Không tạo một khoản giữ mới cho cùng lệnh khi khách hàng retry. Nếu lệnh hết hạn hoặc bị từ chối, giải phóng khoản giữ đúng một lần và khôi phục hạn mức theo chính sách.

Nếu lệnh được ghi sổ sau khi phiên D đóng, phải xác định giao dịch thuộc D+1 hay có quy trình điều chỉnh ngày D được phê duyệt. Không tự backdate để tránh ghi nhận lệnh sang ngày mới.

## 22. Hủy, đảo và hoàn sau khi ngày nghiệp vụ đã đóng

Hủy trước ghi sổ, đảo sau ghi sổ và hoàn tiền là các sự kiện khác nhau:
- Hủy trước ghi sổ không tạo bút toán cuối; giải phóng khoản giữ.
- Đảo sau ghi sổ tạo bộ bút toán mới liên kết giao dịch gốc.
- Hoàn tiền là dòng tiền trả lại, có ngày hạch toán/ngày giá trị riêng.
- Điều chỉnh ngày giá trị có thể làm phát sinh lãi hoặc phí chênh lệch.

Nếu giao dịch ngày D bị đảo vào D+1 sau khi D đã đóng, thông thường phải ghi nhận bút toán đảo vào ngày đang mở theo chính sách, liên kết mã gốc và lưu ngày giá trị phù hợp. Không sửa hoặc xóa bộ bút toán của ngày D đã khóa chỉ để làm số dư lịch sử trông như chưa từng có giao dịch.

Nếu ngân hàng có quy trình mở lại ngày đã đóng để sửa sai trọng yếu, phải có thẩm quyền, lý do, phạm vi, dấu vết và kiểm soát đóng lại. Đây là ngoại lệ kế toán riêng, không phải cách xử lý mặc định.

## 23. Quy trình đóng ngày và chuyển sang ngày nghiệp vụ mới

Trước khi chuyển ngày nghiệp vụ, ngân hàng thường cần:
1. Xác định thời điểm ngừng nhận giao dịch cho từng kênh/tuyến.
2. Hoàn tất hoặc phân loại lệnh đã tiếp nhận.
3. Xác định giao dịch đang chờ phê duyệt, ghi sổ hoặc quyết toán.
4. Đối chiếu số dư khách hàng, sổ phụ và GL.
5. Đối chiếu tài khoản clearing/suspense.
6. Xử lý các khoản giữ và lệnh chưa rõ kết quả.
7. Tổng hợp phí, lãi, thuế và các bút toán cuối ngày.
8. Kiểm tra tổng Nợ/Có và báo cáo kiểm soát.
9. Đóng phiên D theo quyền và quy trình.
10. Kích hoạt ngày nghiệp vụ D+1 và các hạn mức/lịch tương ứng.

Nếu một bước trọng yếu chưa hoàn tất, phiên có thể ở trạng thái Đang đóng hoặc Đóng lỗi/chờ xử lý. Không đánh dấu ngày D đã đóng chỉ vì đồng hồ đã qua 00:00.

## 24. Báo cáo và đối soát khi dấu thời gian thuộc D+1 nhưng hạch toán D

Báo cáo phải cho phép lọc theo nhiều chiều:
- Ngày lịch của dấu thời gian.
- Ngày nghiệp vụ.
- Ngày hạch toán.
- Ngày giá trị.
- Ngày hạn mức.
- Kênh và tuyến thanh toán.
- Trạng thái giao dịch.
- Mã giao dịch gốc và mã retry.

Ví dụ giao dịch ghi sổ lúc 00:12 ngày D+1 nhưng hạch toán D phải xuất hiện:
- Trong báo cáo sổ cái/ngày nghiệp vụ D nếu quy tắc gán ngày là D.
- Trong báo cáo sự kiện theo thời gian thực vào ngày lịch D+1.
- Trong báo cáo lãi theo ngày giá trị D+1 nếu ngày giá trị là D+1.
- Trong báo cáo hạn mức D hoặc D+1 tùy chính sách ngày hạn mức.

Không cộng cùng giao dịch vào cả hai báo cáo ngày D và D+1 nếu báo cáo đang tổng hợp cùng một chiều dữ liệu. Báo cáo phải ghi rõ trường ngày dùng làm tiêu chí lọc.

## 25. Dữ liệu và dấu vết cần lưu

| Nhóm dữ liệu | Thông tin cần lưu |
|---|---|
| Phiên ngày | Mã phiên, ngày nghiệp vụ, trạng thái mở/đóng, thời điểm bắt đầu/kết thúc. |
| Thời gian | Dấu thời gian tạo, xác thực, tiếp nhận, ghi sổ, phản hồi và múi giờ. |
| Ngày | Ngày lịch, ngày nghiệp vụ, ngày hạch toán, ngày giá trị, ngày hạn mức và ngày thanh toán. |
| Kênh/tuyến | Kênh tạo lệnh, chi nhánh, tuyến thanh toán, cut-off và lịch ngày nghỉ. |
| Chỉ thị | Mã giao dịch, tài khoản nguồn/nhận, số tiền, đồng tiền, phí và nội dung. |
| Quyền | Người lập, người xác thực, người duyệt, thời điểm và phiên bản ủy quyền. |
| Số dư | Số dư sổ/khả dụng trước sau, khoản giữ và thời điểm giải phóng. |
| Hạn mức | Hạn mức chuẩn, ngày hạn mức, số đã dùng, khoản giữ và phần còn lại. |
| Kế toán | Bộ bút toán, ngày hạch toán, tài khoản Nợ/Có, ngày giá trị và trạng thái. |
| Ngoại lệ | Lệnh qua nửa đêm, timeout, retry, từ chối, đảo/hoàn và điều chỉnh ngày. |
| Đối soát | Kết quả khớp sổ phụ/GL/clearing, chênh lệch, người xử lý và thời điểm đóng. |

Dữ liệu phải cho phép dựng lại tại thời điểm giao dịch: phiên ngày nào đang mở, kênh nào còn nhận, cut-off nào áp dụng, giao dịch đã đủ phê duyệt chưa, ngày nào được gán và vì sao.

## 26. Tải cao, độ trễ và tính đúng của số dư

Khoảng thời gian qua nửa đêm có thể đồng thời xảy ra reset hạn mức, chạy batch, đóng sổ, giải phóng khoản giữ và tiếp nhận lệnh mới. Đây là lúc dễ phát sinh việc hai giao dịch cùng dùng một số dư cũ hoặc một lệnh bị tính hạn mức hai lần.

Ngân hàng cần bảo đảm:
- Một phiên ngày chỉ có một trạng thái có hiệu lực tại một thời điểm.
- Việc chuyển từ D sang D+1 được ghi nhận một lần và có dấu thời gian.
- Mỗi giao dịch có một ngày nghiệp vụ/ngày hạch toán theo quy tắc đã chốt.
- Hạn mức được reset theo đúng loại ngày đã cấu hình.
- Lệnh đang giữ tiền không bị bỏ khỏi số dư khả dụng khi đổi ngày.
- Retry không tạo bút toán, khoản giữ hoặc lần tiêu thụ hạn mức thứ hai.
- Hai lệnh độc lập vẫn được kiểm tra cộng dồn theo ngày hạn mức.
- Sổ phụ, GL và clearing không có kết quả lệch một phía kéo dài.
- Giao dịch chưa rõ kết quả được tra cứu theo mã gốc trước khi phát lại.

Các chỉ tiêu vận hành cần theo dõi:
- Thời gian xác định phiên/ngày nghiệp vụ hiện hành.
- Thời gian gán ngày cho lệnh qua nửa đêm.
- Thời gian cập nhật hạn mức sau reset.
- Thời gian đồng bộ trạng thái giữa kênh, sổ phụ và GL.
- Độ trễ p95/p99 của lệnh trong cửa sổ đổi ngày.
- Số giao dịch sai ngày hạch toán/ngày giá trị.
- Số khoản giữ không được chuyển tiếp hoặc giải phóng đúng.
- Số lần ghi nợ trùng, tiêu thụ hạn mức trùng và giao dịch lệch một phía.

Ngưỡng cụ thể phụ thuộc SLA của ngân hàng. Ví dụ minh họa: 95% lệnh đủ điều kiện được gán ngày và trả trạng thái tiếp nhận trong 2 giây; 99% giao dịch đã ghi sổ được phản ánh nhất quán trên kênh và sổ phụ trong 5 giây; mọi giao dịch ghi một phía được đưa vào danh sách đối soát trong chu kỳ vận hành. Không đánh đổi tính đúng của số dư hoặc ngày giá trị để đạt độ trễ thấp.

## 27. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Ngày lịch đổi, phiên D còn mở | 00:00 ngày D+1, phiên D đóng lúc 02:00. | Ngày nghiệp vụ vẫn là D đến khi phiên được đóng hợp lệ. |
| Giao dịch ghi sổ sau nửa đêm | Lệnh đủ điều kiện và ghi sổ lúc 00:12 trước khi D đóng. | Gán ngày nghiệp vụ/ngày hạch toán theo quy tắc phiên D; giữ dấu thời gian thực D+1. |
| Lệnh tạo trước, duyệt sau nửa đêm | Tạo 23:58, duyệt 00:07, D còn mở. | Gán ngày theo sự kiện chốt đã công bố; không mặc định lấy ngày tạo. |
| Lệnh duyệt sau khi D đóng | Tạo lúc 23:58 nhưng duyệt sau 02:00. | Không tự ghi lùi vào D; áp dụng quy tắc ngày D+1 hoặc ngoại lệ có thẩm quyền. |
| Ngày giá trị khác ngày hạch toán | Hạch toán D, ngày giá trị D+1. | Lưu hai trường riêng; tính lãi theo ngày giá trị. |
| Ngày hạn mức theo ngày lịch | Lệnh ghi nhận 00:12 D+1. | Tiêu thụ hạn mức D+1 nếu chính sách chọn ngày lịch và sự kiện tiêu thụ là thời điểm này. |
| Ngày hạn mức theo ngày nghiệp vụ | Lệnh ghi nhận khi phiên D còn mở. | Tiêu thụ hạn mức D; không reset trước khi ngày nghiệp vụ chuyển theo chính sách. |
| Hạn mức đã giữ trước nửa đêm | Lệnh giữ 20 triệu ở D, ghi sổ sau 00:00. | Không làm khoản giữ biến mất hoặc cho phép dùng lại 20 triệu. |
| Retry sau nửa đêm | TRF-001 thành công ở D, gửi lại cùng mã ở D+1. | Tra cứu kết quả gốc; không ghi nợ, thu phí hoặc tiêu thụ hạn mức lần hai. |
| Hai lệnh độc lập hai ngày | TRF-101 60 triệu lúc 23:58 D, TRF-102 50 triệu lúc 00:02 D+1. | Áp dụng ngày hạn mức theo chính sách; kiểm tra số dư liên tục và xử lý đúng giới hạn. |
| Hai lệnh độc lập cùng ngày nghiệp vụ | Hạn mức theo ngày nghiệp vụ, hai lệnh cùng phiên D. | Cộng dồn cả hai vào hạn mức D dù dấu thời gian thuộc hai ngày lịch. |
| Cut-off kênh số | Phiên D còn mở nhưng cut-off sản phẩm đã qua. | Áp dụng trạng thái chờ/từ chối hoặc ngày giá trị tiếp theo theo điều kiện sản phẩm. |
| Cut-off liên ngân hàng | Ngân hàng tiếp nhận lệnh nhưng tuyến đã đóng. | Theo dõi clearing; không thông báo người nhận đã được ghi có cuối cùng. |
| Quầy đã đóng, số vẫn mở | Khách hàng gửi lệnh số sau giờ quầy. | Kiểm tra điều kiện kênh số riêng; vẫn dùng đúng phiên và ngày hạn mức. |
| Phiên đang đóng | EOD đã chuyển sang trạng thái Đang đóng. | Không ghi lệnh mới vào D nếu quy tắc không cho phép; xử lý hàng đợi theo ngày tiếp theo. |
| Đóng ngày lỗi | Batch đối soát chưa hoàn tất. | Giữ trạng thái Đóng lỗi/chờ xử lý; không tự kích hoạt ngày mới nếu điều kiện chưa đạt. |
| Múi giờ | Sự kiện có UTC và giờ Việt Nam. | Hiển thị và gán ngày theo múi giờ được quy định; không lệch một ngày do quy đổi. |
| Giao dịch ngoại tệ | Ngày tại Việt Nam khác ngày thị trường/đối tác. | Dùng lịch và cut-off đồng tiền/tuyến; lưu ngày giao dịch và ngày thanh toán riêng. |
| Thu nợ qua nửa đêm | Khoản đến hạn D, batch thu lúc 00:20 D+1 khi D còn mở. | Gán ngày theo quy tắc thu nợ; không thu trùng khi batch chạy lại. |
| Tiền gửi có kỳ hạn đáo hạn | Lệnh tái tục phát sinh qua nửa đêm. | Xác định đúng ngày đáo hạn, lãi suất và ngày hiệu lực; không áp dụng nhầm phiên. |
| Đảo sau khi D đóng | Giao dịch D bị đảo ở D+1. | Ghi bộ bút toán đảo ở ngày đang mở theo chính sách; liên kết giao dịch gốc, không sửa lịch sử D. |
| Sửa ngày giá trị | Có căn cứ điều chỉnh ngày giá trị sau ghi sổ. | Tính lại lãi/chi phí và tạo bút toán điều chỉnh; lưu người duyệt. |
| Lệnh chưa rõ kết quả | Timeout sau khi gửi, ngày lịch đã đổi. | Tra cứu mã gốc, khoản giữ và bút toán; không tạo lệnh mới. |
| Số dư không đủ sau khoản giữ | Lệnh khác phát sinh giữ tiền trước khi lệnh qua nửa đêm ghi sổ. | Tính lại số dư khả dụng; từ chối nếu không đủ cả tiền chuyển và phí. |
| Hai lệnh đồng thời | Hai lệnh cùng ghi Nợ một tài khoản sát 00:00. | Không dùng chung số dư cũ; lệnh sau kiểm tra lại số dư và hạn mức. |
| Bút toán qua ngày | Giao dịch thuộc D nhưng dấu thời gian D+1. | Các dòng Nợ/Có cân bằng, ngày hạch toán thống nhất và ngày giá trị riêng nếu cần. |
| Báo cáo ngày D | Có giao dịch dấu thời gian D+1 nhưng hạch toán D. | Giao dịch xuất hiện trong báo cáo D theo ngày hạch toán và trong báo cáo thời gian thực D+1 theo timestamp. |
| Báo cáo hạn mức | Hạn mức reset theo ngày lịch trong khi phiên D còn mở. | Báo cáo thể hiện ngày hạn mức riêng; không cộng nhầm hoặc đếm hai lần. |
| Tải cao qua nửa đêm | Nhiều lệnh, reset hạn mức và EOD chạy đồng thời. | Không ghi trùng, không vượt số dư/hạn mức, p95/p99 trong SLA. |
| Đối soát cuối ngày | Có giao dịch D+1 timestamp, D booking, D+1 value date và một retry. | Khớp sổ phụ, GL, clearing, hạn mức và mã giao dịch; chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi ngân hàng xác định rõ phiên ngày nghiệp vụ đang mở; phân biệt ngày lịch, ngày nghiệp vụ, ngày hạch toán, ngày giá trị và ngày hạn mức; gán ngày theo đúng sự kiện chốt và múi giờ; áp dụng cut-off riêng của từng kênh/tuyến; giữ số dư, khoản giữ và hạn mức chính xác qua nửa đêm; retry không tạo giao dịch hoặc bút toán thứ hai; hai lệnh độc lập được xử lý theo đúng ngày hạn mức; và báo cáo, sổ phụ, GL cùng đối soát giải thích được mọi giao dịch có dấu thời gian D+1 nhưng thuộc ngày hạch toán D.
