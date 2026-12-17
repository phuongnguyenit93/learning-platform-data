# Khách hàng cá nhân và các thông tin phục vụ giao dịch

## 1. Vai trò của hồ sơ khách hàng trong nghiệp vụ ngân hàng

Hồ sơ khách hàng cá nhân là tập hợp thông tin giúp ngân hàng xác định một người, đánh giá điều kiện phục vụ, quản lý quan hệ với các sản phẩm và xác định người đó được phép thực hiện hoặc phê duyệt những giao dịch nào. Hồ sơ là nền tảng nghiệp vụ dùng chung cho mở tài khoản, tiền gửi, tín dụng, chuyển tiền, chăm sóc khách hàng, kiểm soát rủi ro và tuân thủ.

Hồ sơ khách hàng không phải là sổ cái của khách hàng. Số dư tiền gửi được ghi nhận trên tài khoản và sổ kế toán; dư nợ được ghi nhận trên khoản vay; hạn mức được quản lý trên cấu trúc hạn mức tương ứng. Hồ sơ cung cấp danh tính, trạng thái, phân loại rủi ro, quan hệ sở hữu và thẩm quyền. Những thông tin này có thể làm một giao dịch đủ điều kiện, cần kiểm tra bổ sung hoặc bị từ chối, nhưng bản thân việc sửa tên, địa chỉ hay số giấy tờ không tạo bút toán tiền.

Một mô hình nghiệp vụ cần phân biệt ít nhất bốn đối tượng:

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ |
|---|---|---|
| Khách hàng | Một chủ thể được ngân hàng nhận diện và quản lý xuyên suốt các sản phẩm | Bà Nguyễn An, mã khách hàng CIF 008621 |
| Hồ sơ khách hàng | Thông tin nhận diện, liên hệ, KYC, rủi ro và trạng thái của khách hàng | Họ tên, giấy tờ định danh, ngày sinh, trạng thái KYC |
| Tài khoản hoặc khoản vay | Đối tượng ghi nhận số dư, nghĩa vụ và giao dịch | Tài khoản thanh toán 0123; khoản vay VAY-45 |
| Quan hệ và thẩm quyền | Xác định khách hàng có vai trò gì đối với tài khoản hoặc sản phẩm | Chủ tài khoản, đồng chủ tài khoản, người đại diện, người được ủy quyền |

Một khách hàng có thể sở hữu nhiều tài khoản, nhiều khoản tiền gửi và nhiều khoản vay. Một tài khoản đồng sở hữu có thể liên quan đến nhiều khách hàng. Một người được ủy quyền giao dịch có thể không phải là chủ sở hữu số tiền. Vì vậy, không được suy ra quyền sở hữu hoặc quyền giao dịch chỉ từ việc một CIF xuất hiện trên hồ sơ hay trên màn hình tra cứu.

Trong toàn bộ vòng đời sản phẩm, ngân hàng cần giữ được mối liên hệ rõ ràng giữa:

- **Ai là khách hàng:** danh tính và mã khách hàng được xác minh.
- **Khách hàng đang có quan hệ gì:** sản phẩm, tài khoản, khoản vay, vai trò và thời hạn của quan hệ.
- **Khách hàng được làm gì:** quyền xem, khởi tạo, rút tiền, nhận tiền, thay đổi thông tin hoặc phê duyệt.
- **Điều kiện nào đang áp dụng:** trạng thái KYC, hạn chế pháp lý, giới hạn giao dịch, phân loại rủi ro và quy tắc của từng sản phẩm.
- **Giao dịch đã làm thay đổi điều gì:** bút toán, số dư, dư nợ, hạn mức đã sử dụng và lịch sử phê duyệt.

## 2. Các nhóm thông tin trong hồ sơ cá nhân

Không phải trường dữ liệu nào cũng có cùng mức độ tin cậy hoặc cùng mục đích sử dụng. Khi thiết kế quy tắc nghiệp vụ, cần chỉ rõ dữ liệu nào dùng để nhận diện, dữ liệu nào dùng để liên hệ, dữ liệu nào là bằng chứng KYC và dữ liệu nào được dùng để ra quyết định sản phẩm.

| Nhóm dữ liệu | Thông tin thường gặp | Mục đích nghiệp vụ và quy tắc cần lưu ý |
|---|---|---|
| Mã và định danh khách hàng | CIF, họ tên, tên trước đây, ngày sinh, giới tính nếu chính sách yêu cầu | CIF là mã tham chiếu ổn định trong phạm vi ngân hàng. Họ tên có thể thay đổi theo giấy tờ hợp lệ; không dùng riêng họ tên làm khóa nhận diện. |
| Giấy tờ định danh | Loại giấy tờ, số giấy tờ, ngày cấp, nơi cấp, ngày hết hạn, ảnh hoặc dữ liệu xác minh | Dùng để xác minh danh tính và kiểm tra hiệu lực. Cần lưu nguồn xác minh, thời điểm, kết quả và lịch sử thay thế giấy tờ. |
| Quốc tịch và cư trú | Quốc tịch, địa chỉ cư trú, địa chỉ liên hệ, quốc gia cư trú thuế khi áp dụng | Có thể ảnh hưởng đến điều kiện mở sản phẩm, khai báo thuế, báo cáo tuân thủ và kiểm soát giao dịch xuyên biên giới. |
| Thông tin liên hệ | Số điện thoại, email, địa chỉ nhận thư, kênh liên hệ ưu tiên | Dùng gửi OTP, thông báo biến động, xác nhận yêu cầu và liên hệ khi cần. Phải phân biệt thông tin đã khai báo với thông tin đã xác minh. |
| Nghề nghiệp và tài chính | Nghề nghiệp, đơn vị công tác, nguồn thu nhập, khoảng thu nhập, nguồn tiền | Hỗ trợ đánh giá phù hợp sản phẩm, hồ sơ tín dụng và kiểm soát nguồn tiền. Cần có nguồn, thời điểm cập nhật và mục đích sử dụng. |
| KYC và rủi ro | Trạng thái nhận biết khách hàng, ngày rà soát gần nhất, ngày cần rà soát lại, mức rủi ro, cảnh báo cần xử lý | Xác định giao dịch có được tiếp tục tự động hay phải kiểm tra bổ sung. Cảnh báo cần được xử lý theo quy trình có thẩm quyền, không tự động biến mọi cảnh báo thành kết luận vi phạm. |
| Thuế và tuân thủ | Tuyên bố cư trú thuế, mã số thuế hoặc thông tin khai báo theo quy định áp dụng | Dùng cho nghĩa vụ khai báo và báo cáo tương ứng. Không được suy đoán quốc tịch hoặc cư trú thuế chỉ từ địa chỉ liên hệ. |
| Quan hệ và đại diện | Chủ sở hữu, đồng chủ sở hữu, người giám hộ, người đại diện, người được ủy quyền | Xác định phạm vi quyền, thời hạn hiệu lực, điều kiện đồng ký và giới hạn được phép thực hiện. |
| Đồng ý và lựa chọn dịch vụ | Đồng ý xử lý dữ liệu theo mục đích, nhận thông tin tiếp thị, lựa chọn thông báo | Phải lưu phiên bản nội dung, thời điểm, kênh và phạm vi đồng ý. Từ chối tiếp thị không đồng nghĩa từ chối thông báo bắt buộc về giao dịch. |

### 2.1. Dữ liệu gốc, dữ liệu khai báo và dữ liệu suy ra

Ngân hàng cần phân biệt ba loại:

1. **Dữ liệu có bằng chứng:** được đối chiếu với giấy tờ hoặc nguồn xác minh được chấp nhận, chẳng hạn họ tên và số định danh trên giấy tờ còn hiệu lực.
2. **Dữ liệu khách hàng khai báo:** khách hàng cung cấp nhưng chưa hoàn tất xác minh, chẳng hạn địa chỉ mới hoặc nghề nghiệp mới.
3. **Dữ liệu đánh giá:** ngân hàng tính toán hoặc phân loại từ nhiều nguồn, chẳng hạn mức rủi ro, nhóm khách hàng hoặc điểm đánh giá tín dụng.

Mỗi trường quan trọng cần có nguồn, thời điểm ghi nhận, trạng thái xác minh và lịch sử thay đổi. Một địa chỉ khách hàng vừa khai báo không nên được hiển thị như địa chỉ đã xác minh. Một mức rủi ro được tính lại cần truy được phiên bản quy tắc và dữ liệu đầu vào tại thời điểm đánh giá.

### 2.2. Mã khách hàng và chống tạo hồ sơ trùng

CIF đại diện cho một khách hàng trong hệ thống quản lý khách hàng của ngân hàng. Một người không nên được tạo nhiều CIF chỉ vì mở thêm tài khoản, đổi số điện thoại, thay giấy tờ hoặc sử dụng kênh giao dịch khác.

Khi tiếp nhận hồ sơ mới, ngân hàng đối chiếu các thuộc tính nhận diện theo chính sách: loại và số giấy tờ, ngày sinh, họ tên, quốc tịch, dữ liệu xác minh sinh trắc học nếu được phép và các dấu hiệu liên quan. Kết quả đối chiếu có thể là:

- Khớp với một hồ sơ đã xác minh: sử dụng CIF hiện có sau khi hoàn tất xác thực theo quy trình.
- Có dấu hiệu trùng nhưng chưa đủ bằng chứng: chuyển kiểm tra thủ công; chưa tự tạo hồ sơ thứ hai hoặc tự gộp hồ sơ.
- Không tìm thấy hồ sơ phù hợp: tạo CIF mới và lưu bằng chứng định danh.
- Có xung đột giữa dữ liệu khách hàng và nguồn xác minh: yêu cầu làm rõ hoặc từ chối bước nghiệp vụ theo chính sách.

Không được tự động gộp hai CIF chỉ vì trùng họ tên hoặc số điện thoại. Việc gộp nhầm có thể làm lẫn chủ sở hữu tài khoản, dư nợ, lịch sử giao dịch, nghĩa vụ thuế và quyền truy cập. Nếu phát hiện hồ sơ trùng đã tồn tại, việc hợp nhất phải có thẩm quyền, lưu dấu vết hai mã trước và sau, bảo toàn lịch sử, cập nhật liên kết sản phẩm và bảo đảm giao dịch cũ vẫn tra cứu được.

## 3. Trạng thái hồ sơ và vòng đời khách hàng

Trạng thái hồ sơ mô tả điều kiện phục vụ khách hàng ở cấp khách hàng. Trạng thái tài khoản mô tả khả năng hoạt động của một tài khoản cụ thể. Hai trạng thái có liên quan nhưng không thay thế nhau.

| Trạng thái hồ sơ | Ý nghĩa | Hướng xử lý nghiệp vụ |
|---|---|---|
| Nháp / chưa hoàn tất | Đã tiếp nhận một phần thông tin nhưng chưa hoàn tất xác minh | Chưa cho phép mở hoặc sử dụng sản phẩm cần định danh hoàn chỉnh, trừ luồng được chính sách cho phép rõ ràng. |
| Chờ xác minh | Đã có dữ liệu và bằng chứng cần kiểm tra | Chỉ thực hiện các bước được phép trong giai đoạn chờ; không coi việc đã gửi hồ sơ là KYC đạt. |
| Hoạt động | Đã đáp ứng điều kiện định danh và các điều kiện phục vụ cơ bản | Có thể đăng ký sản phẩm; từng giao dịch vẫn phải kiểm tra tài khoản, hạn mức, quyền và cảnh báo tại thời điểm thực hiện. |
| Cần cập nhật / rà soát | Có dữ liệu hết hạn, đến kỳ rà soát hoặc cần bổ sung | Áp dụng biện pháp theo chính sách và mức rủi ro; có thể yêu cầu bổ sung thông tin hoặc hạn chế một số nghiệp vụ. |
| Bị hạn chế | Có quyết định hoặc điều kiện nghiệp vụ làm giới hạn một số hoạt động | Phải xác định rõ phạm vi: mở sản phẩm, ghi nợ, ghi có, chuyển tiền, rút tiền hay thay đổi thông tin. |
| Tạm ngừng phục vụ | Tạm dừng một phần hoặc toàn bộ dịch vụ theo căn cứ được phê duyệt | Kiểm tra phạm vi, căn cứ, người phê duyệt và thời điểm hiệu lực trước khi từ chối giao dịch. |
| Đã chấm dứt quan hệ | Ngân hàng đã đóng quan hệ theo quy trình | Vẫn phải lưu hồ sơ, chứng từ và lịch sử theo thời hạn lưu trữ áp dụng; không xóa dấu vết giao dịch. |

Các tên trạng thái trên là cách mô tả nghiệp vụ tham khảo. Ngân hàng cần chuẩn hóa danh mục trạng thái thực tế và định nghĩa rõ quyền được phép ở từng trạng thái. Tránh một cờ chung như “khóa khách hàng” nếu nó không cho biết chính xác hoạt động nào bị chặn.

Ví dụ, khách hàng có thể có hồ sơ hoạt động nhưng một tài khoản bị phong tỏa theo quyết định hợp lệ. Ngược lại, tài khoản có thể đang hoạt động nhưng hồ sơ khách hàng đã đến kỳ rà soát và một số giao dịch mới cần kiểm tra bổ sung. Hệ thống phải đánh giá cả hai lớp điều kiện và các hạn chế cụ thể.

### 3.1. Các mốc cần quản lý

Hồ sơ cần ghi nhận tối thiểu các mốc có ý nghĩa:

- Ngày tiếp nhận và ngày hoàn tất xác minh.
- Ngày cấp, ngày hết hạn và ngày xác minh của giấy tờ.
- Ngày rà soát KYC gần nhất và ngày đến hạn rà soát tiếp theo.
- Ngày bắt đầu và kết thúc hiệu lực của quan hệ đại diện hoặc ủy quyền.
- Thời điểm một hạn chế bắt đầu, được điều chỉnh hoặc được gỡ bỏ.
- Thời điểm dữ liệu thay đổi có hiệu lực và thời điểm ngân hàng thực tế ghi nhận.

Phân biệt **thời điểm có hiệu lực** với **thời điểm ghi nhận** đặc biệt quan trọng. Ví dụ, quyết định chấm dứt ủy quyền có hiệu lực từ ngày 10 nhưng được cập nhật vào hồ sơ ngày 11. Khi tra soát giao dịch ngày 10, ngân hàng phải xác định căn cứ và thời điểm hiệu lực được phê duyệt, không chỉ nhìn giá trị hiện tại trên màn hình.

## 4. Quy tắc hồ sơ khi mở và quản lý sản phẩm

### 4.1. Mở tài khoản thanh toán

Trước khi mở tài khoản, ngân hàng cần xác định đúng khách hàng, kiểm tra hồ sơ định danh, điều kiện mở tài khoản theo sản phẩm và vai trò của người đang yêu cầu mở. Sau khi đạt điều kiện, tài khoản được liên kết với CIF cùng quan hệ chủ tài khoản hoặc đồng chủ tài khoản.

Các quy tắc chính:

- Một CIF có thể liên kết với nhiều tài khoản; mở tài khoản mới không tạo CIF mới nếu khách hàng đã được nhận diện.
- Tên hiển thị trên tài khoản phải lấy từ dữ liệu khách hàng đã được xác minh hoặc theo quy tắc đặt tên sản phẩm. Việc đổi tên hồ sơ phải có căn cứ và không làm mất dấu vết tên tại thời điểm giao dịch cũ.
- Người yêu cầu mở tài khoản phải có quyền đại diện phù hợp. Người nộp hồ sơ hoặc người hỗ trợ thao tác không mặc nhiên là chủ tài khoản.
- Quan hệ đồng sở hữu phải xác định cách thức vận hành: một người được giao dịch, tất cả đồng chủ phải đồng ý, hoặc quy tắc khác được hợp đồng quy định.
- Việc tạo tài khoản không tự sinh số dư. Nếu khách hàng nộp tiền ban đầu, khoản tiền đó phải đi qua giao dịch nộp tiền và bút toán tương ứng.

Nếu giấy tờ định danh hết hạn hoặc thông tin không khớp nguồn xác minh, ngân hàng phải xử lý theo chính sách sản phẩm. Không nên biến việc mở tài khoản thành công ở bước nhập liệu thành bằng chứng rằng tài khoản đã đủ điều kiện giao dịch.

### 4.2. Tiền gửi

Khi mở tiền gửi có kỳ hạn, hồ sơ khách hàng xác định người gửi, tư cách sở hữu và điều kiện nhận biết khách hàng. Hợp đồng tiền gửi hoặc tài khoản tiền gửi lưu các điều khoản riêng như số tiền gốc, kỳ hạn, lãi suất, ngày đáo hạn và chỉ dẫn nhận tiền.

Hồ sơ khách hàng có thể ảnh hưởng đến việc mở mới, thay đổi thông tin người nhận, tất toán hoặc ủy quyền tất toán. Tuy nhiên:

- Thay đổi địa chỉ liên hệ không làm thay đổi số tiền gốc hoặc lãi đã tích lũy.
- Thay đổi giấy tờ định danh không tự động tất toán hoặc tái lập hợp đồng tiền gửi.
- Người được ủy quyền chỉ được tất toán nếu phạm vi ủy quyền bao gồm nghiệp vụ đó và còn hiệu lực.
- Khi khách hàng bị hạn chế, cần kiểm tra căn cứ và phạm vi hạn chế để xác định việc nhận tiền, trả lãi, tái tục hoặc tất toán được phép đến đâu.

Khi tất toán, bút toán phụ thuộc vào sản phẩm và kênh nhận tiền. Ví dụ, tiền gốc và lãi được chuyển về tài khoản thanh toán thì khoản tiền gửi giảm, tài khoản nhận tăng; việc cập nhật hồ sơ khách hàng không phải là sự kiện ghi sổ cho khoản tất toán.

### 4.3. Tín dụng cá nhân

Hồ sơ tín dụng thường sử dụng dữ liệu nhận diện, nghề nghiệp, thu nhập, nguồn trả nợ, tình trạng cư trú, nghĩa vụ hiện hữu và sự đồng ý tra cứu thông tin theo quy định. Ngân hàng cần phân biệt:

- **Dữ liệu khách hàng khai báo:** thu nhập, nơi làm việc hoặc tài sản khách hàng cung cấp.
- **Bằng chứng hỗ trợ:** bảng lương, sao kê, hợp đồng lao động, hồ sơ tài sản hoặc nguồn dữ liệu được chấp nhận.
- **Kết quả thẩm định:** thu nhập được công nhận, nghĩa vụ nợ, khả năng trả nợ, mức rủi ro và đề xuất hạn mức.
- **Quyết định tín dụng:** số tiền, thời hạn, lãi suất, điều kiện giải ngân và thẩm quyền phê duyệt.

Không nên coi trường “thu nhập” trong hồ sơ khách hàng là hạn mức tín dụng. Hạn mức được phê duyệt là một quyết định riêng, có hiệu lực, điều kiện và lịch sử thay đổi riêng. Khi khách hàng cập nhật thu nhập, hệ thống có thể yêu cầu đánh giá lại theo chính sách nhưng không tự động thay đổi dư nợ đã ghi sổ hoặc số tiền trả nợ đến hạn.

Khi giải ngân vào tài khoản thanh toán, ví dụ khoản vay 100.000.000 đồng, nghiệp vụ có thể ghi:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Khoản phải thu cho vay / dư nợ gốc | 100.000.000 | |
| Tiền gửi khách hàng tại tài khoản nhận giải ngân | | 100.000.000 |

Khi khách hàng trả nợ, bút toán tách phần gốc, lãi và phí theo hợp đồng. Hồ sơ cá nhân giúp xác định đúng người vay và điều kiện phục vụ; khoản vay và sổ cái mới là nơi ghi nhận nghĩa vụ và biến động tiền.

## 5. Quan hệ sở hữu, đại diện và quyền giao dịch

### 5.1. Phân biệt chủ tài khoản và người được ủy quyền

Chủ tài khoản là người có quyền và nghĩa vụ gắn với tài khoản theo hợp đồng. Người được ủy quyền thực hiện một số hành vi thay mặt chủ tài khoản trong phạm vi được giao. Người giám hộ hoặc đại diện hợp pháp có căn cứ đại diện theo quy định tương ứng. Các vai trò này không thể gộp thành một thuộc tính “người liên quan”.

Mỗi quan hệ cần quản lý:

- CIF của người có liên quan và CIF của chủ thể được đại diện.
- Loại vai trò và căn cứ xác lập quan hệ.
- Phạm vi hành động: xem số dư, truy vấn, khởi tạo lệnh, rút tiền, thay đổi thông tin, tất toán hoặc phê duyệt.
- Phạm vi sản phẩm và tài khoản áp dụng.
- Hạn mức giao dịch hoặc hạn mức phê duyệt nếu có.
- Ngày bắt đầu, ngày kết thúc, trạng thái và tài liệu chứng minh.
- Cách xử lý khi một bên chấm dứt quan hệ hoặc thay đổi năng lực pháp lý.

Một giấy ủy quyền cho phép rút tiền tại quầy không mặc nhiên cho phép thay đổi số điện thoại nhận OTP hoặc đăng ký người thụ hưởng mới trên kênh số. Quyền phải được kiểm tra theo đúng nghiệp vụ đang yêu cầu.

### 5.2. Đồng sở hữu và đồng phê duyệt

Với tài khoản đồng sở hữu, quy tắc vận hành phải nêu rõ giao dịch nào cần một chữ ký, giao dịch nào cần tất cả đồng chủ hoặc một số lượng chữ ký tối thiểu. Cần tách quyền khởi tạo và quyền phê duyệt nếu sản phẩm yêu cầu kiểm soát hai người.

Ví dụ, tài khoản có hai đồng chủ A và B:

- Nếu hợp đồng cho phép mỗi đồng chủ tự giao dịch, lệnh hợp lệ của A không cần chữ ký của B.
- Nếu hợp đồng yêu cầu đồng ký khi rút trên 50.000.000 đồng, lệnh 20.000.000 đồng của A có thể đủ điều kiện một chữ ký; lệnh 60.000.000 đồng phải có đủ phê duyệt.
- Nếu A chỉ là người được ủy quyền, số tiền thuộc quyền sở hữu của chủ tài khoản; quyền của A bị giới hạn theo giấy ủy quyền và điều kiện sản phẩm.

Hệ thống cần lưu ai đã khởi tạo, ai đã phê duyệt, vai trò và phiên bản quyền có hiệu lực tại thời điểm đó. Nếu quyền bị thu hồi sau giao dịch, việc tra soát giao dịch trước thời điểm thu hồi vẫn phải dựa trên lịch sử quyền.

### 5.3. Thay đổi thông tin và bảo vệ quyền truy cập

Thay đổi họ tên, giấy tờ định danh, số điện thoại hoặc email có mức ảnh hưởng khác nhau. Cập nhật thông tin liên hệ có thể tác động trực tiếp đến xác thực và cảnh báo giao dịch; thay đổi giấy tờ định danh có thể tác động đến định danh và tuân thủ. Vì vậy, ngân hàng nên phân loại thay đổi theo mức rủi ro, yêu cầu xác thực phù hợp, bằng chứng và phê duyệt.

Ví dụ, khi đổi số điện thoại:

1. Xác thực yêu cầu theo kênh được chấp nhận.
2. Kiểm tra dấu hiệu rủi ro và các hạn chế đang áp dụng.
3. Ghi nhận số cũ, số mới, nguồn yêu cầu, thời điểm và người xử lý.
4. Thực hiện các biện pháp bảo vệ theo chính sách, chẳng hạn xác minh bổ sung hoặc thời gian chờ đối với nghiệp vụ nhạy cảm.
5. Gửi thông báo đến kênh liên hệ phù hợp theo chính sách.

Đổi số điện thoại không được tự động thay chủ tài khoản, chuyển quyền sở hữu tài khoản hoặc xóa lịch sử xác thực. Nếu khách hàng không còn truy cập được số cũ, phải có luồng xác minh thay thế được phê duyệt.

## 6. Hồ sơ khách hàng trong quyết định giao dịch

Một giao dịch chỉ được thực hiện khi đồng thời thỏa điều kiện của khách hàng, quan hệ với sản phẩm, tài khoản, hạn mức, quyền phê duyệt và quy tắc giao dịch. Kết quả kiểm tra hồ sơ nên thể hiện rõ điều kiện nào đạt, điều kiện nào cần bổ sung và điều kiện nào khiến giao dịch bị từ chối.

### 6.1. Kiểm tra trước khi ghi nợ hoặc ghi có

Với một lệnh chuyển tiền, các kiểm tra thường bao gồm:

1. Xác định khách hàng đang yêu cầu và xác thực người thao tác.
2. Kiểm tra vai trò của người thao tác trên tài khoản nguồn.
3. Kiểm tra trạng thái hồ sơ và các hạn chế có hiệu lực.
4. Kiểm tra trạng thái tài khoản, quyền ghi nợ và số dư khả dụng.
5. Kiểm tra hạn mức theo giao dịch, ngày, kênh, khách hàng hoặc tài khoản theo chính sách.
6. Kiểm tra người thụ hưởng, mục đích và cảnh báo tuân thủ theo quy tắc áp dụng.
7. Ghi nhận quyết định phê duyệt nếu vượt ngưỡng hoặc cần kiểm soát bổ sung.
8. Chỉ ghi sổ khi giao dịch đạt điều kiện và được chấp nhận xử lý theo quy trình.

Hồ sơ khách hàng không thay thế việc kiểm tra số dư. Một khách hàng có KYC hợp lệ vẫn có thể không chuyển được tiền vì tài khoản bị khóa ghi nợ hoặc số dư khả dụng không đủ. Ngược lại, tài khoản có số dư dương không có nghĩa mọi người liên quan đều có quyền sử dụng số tiền đó.

### 6.2. Số dư, số dư khả dụng và hạn mức

Khi đánh giá giao dịch, cần phân biệt:

- **Số dư sổ cái:** số tiền đã được ghi nhận trên tài khoản theo các bút toán đã hạch toán.
- **Số dư khả dụng:** số tiền có thể sử dụng tại thời điểm kiểm tra sau khi tính các khoản phong tỏa, giữ chỗ, giao dịch đang được bảo đảm và điều kiện thấu chi nếu sản phẩm có.
- **Hạn mức giao dịch:** giới hạn số tiền hoặc số lần giao dịch theo từng phạm vi.
- **Hạn mức tín dụng:** mức cấp tín dụng được phê duyệt, có thể có phần đã sử dụng và phần còn khả dụng.

Một cách diễn đạt minh họa cho tài khoản thanh toán là:

~~~text
Số dư khả dụng
= Số dư sổ cái
  - khoản phong tỏa
  - khoản giữ chỗ hợp lệ
  + phần thấu chi còn được phép sử dụng (nếu có)
~~~

Công thức thực tế phải theo quy tắc sản phẩm và cách ngân hàng xử lý giao dịch chờ. Không được trừ một khoản giữ chỗ hai lần, hoặc vừa trừ giao dịch đã hạch toán khỏi số dư sổ cái vừa tiếp tục trừ nó như một khoản chờ.

Hạn mức có thể được áp dụng ở nhiều cấp: mỗi lệnh, mỗi ngày, mỗi kênh, mỗi tài khoản, mỗi khách hàng, nhóm khách hàng hoặc người thụ hưởng. Quy tắc phải nói rõ phạm vi cộng dồn. Nếu giới hạn theo khách hàng, các tài khoản thuộc cùng CIF cần được tính chung; không để khách hàng vượt hạn mức chỉ bằng cách chia giao dịch sang tài khoản thứ hai.

### 6.3. Phê duyệt

Người phê duyệt phải có quyền còn hiệu lực tại thời điểm phê duyệt và phải đáp ứng ngưỡng giá trị, sản phẩm, loại giao dịch và phạm vi khách hàng. Nếu chính sách yêu cầu hai cấp phê duyệt, một người không được tự hoàn tất cả hai vai trò khi không đáp ứng điều kiện độc lập.

Hồ sơ giao dịch cần giữ:

- Người khởi tạo và phương thức xác thực.
- Người phê duyệt, vai trò và căn cứ thẩm quyền.
- Số tiền, loại giao dịch, tài khoản nguồn và người thụ hưởng được duyệt.
- Phiên bản hạn mức, ủy quyền hoặc quy tắc được dùng để ra quyết định.
- Thời điểm quyết định và lý do từ chối hoặc yêu cầu bổ sung.

Nếu số tiền, người thụ hưởng hoặc tài khoản nguồn thay đổi sau phê duyệt, phải đánh giá lại yêu cầu phê duyệt theo chính sách. Không sử dụng phê duyệt cũ cho một nội dung giao dịch khác.

## 7. Bút toán và biến động số dư: hồ sơ tác động ở đâu?

Hồ sơ khách hàng cung cấp căn cứ xác định chủ thể và quyền; bút toán phát sinh từ nghiệp vụ tài chính trên tài khoản hoặc sản phẩm. Bảng dưới đây minh họa cách tách hai lớp này.

| Nghiệp vụ | Vai trò của hồ sơ | Ví dụ bút toán minh họa |
|---|---|---|
| Nộp tiền mặt vào tài khoản | Xác định người nộp, chủ tài khoản, yêu cầu KYC và kiểm soát nguồn tiền nếu cần | Nợ tiền mặt; Có tiền gửi khách hàng |
| Chuyển tiền nội bộ | Xác định người có quyền ghi nợ, chủ tài khoản nguồn và người thụ hưởng | Nợ tiền gửi khách hàng A; Có tiền gửi khách hàng B |
| Chuyển tiền ra ngân hàng khác | Xác định người ra lệnh, quyền ghi nợ và kiểm tra tuân thủ | Nợ tiền gửi khách hàng; Có tài khoản thanh toán/clearing phải trả theo mô hình hạch toán |
| Thu phí chuyển tiền | Xác định khách hàng và biểu phí áp dụng | Nợ tiền gửi khách hàng; Có thu nhập phí hoặc tài khoản phải trả tương ứng |
| Giải ngân khoản vay | Xác định người vay và tài khoản nhận tiền đã được chỉ định | Nợ dư nợ cho vay; Có tiền gửi khách hàng |
| Thu nợ | Xác định người trả nợ, khoản vay và thứ tự phân bổ tiền | Nợ tiền gửi khách hàng; Có dư nợ gốc, lãi phải thu và phí theo phân bổ |
| Sửa hồ sơ liên hệ | Lưu thay đổi thông tin và lịch sử xác minh | Không phát sinh bút toán tiền gửi hoặc tín dụng |

Ví dụ chuyển tiền nội bộ 5.000.000 đồng từ tài khoản A sang tài khoản B:

~~~text
Nợ  Tiền gửi khách hàng - A       5.000.000
Có  Tiền gửi khách hàng - B                    5.000.000
~~~

Nếu thu thêm phí 2.200 đồng và biểu phí cho phép thu riêng:

~~~text
Nợ  Tiền gửi khách hàng - A           2.200
Có  Thu nhập phí chuyển tiền                      2.200
~~~

Trong ví dụ này, hồ sơ của A giúp xác định người có quyền ra lệnh và các điều kiện giao dịch. Hồ sơ của người nhận giúp xác định đúng người thụ hưởng nếu người nhận thuộc ngân hàng. Hai bút toán chuyển tiền phải cân bằng. Nếu phí được miễn hoặc thu theo cách khác, bút toán phí phải theo cấu hình và điều khoản thực tế.

Việc sửa họ tên hoặc cập nhật giấy tờ không được làm thay đổi số dư sổ cái. Nếu thay đổi hồ sơ kéo theo một nghiệp vụ tài chính khác, nghiệp vụ đó phải có lệnh riêng, căn cứ riêng và bút toán riêng.

## 8. Ngoại lệ nghiệp vụ cần xử lý rõ

| Tình huống | Rủi ro | Quy tắc xử lý cần xác định |
|---|---|---|
| Giấy tờ hết hạn | Không đủ căn cứ định danh cho một số nghiệp vụ | Xác định sản phẩm và giao dịch nào bị ảnh hưởng; yêu cầu cập nhật hoặc kiểm tra bổ sung theo chính sách. |
| Họ tên không khớp giữa hồ sơ và giấy tờ | Nhận diện sai người hoặc trả tiền sai người | Không tự sửa theo dữ liệu nhập; yêu cầu bằng chứng và phê duyệt thay đổi. |
| Hai hồ sơ có dấu hiệu cùng một người | Phân tán lịch sử và hạn mức, có thể lẫn tài sản | Tạm dừng hợp nhất tự động; xác minh, phê duyệt và bảo toàn liên kết giao dịch. |
| Khách hàng đổi số điện thoại hoặc mất quyền truy cập kênh cũ | Chiếm quyền tài khoản hoặc chặn xác thực hợp lệ | Dùng quy trình xác minh thay thế; đánh giá giao dịch nhạy cảm trong thời gian bảo vệ theo chính sách. |
| Ủy quyền hết hạn hoặc bị thu hồi | Người không còn quyền tiếp tục giao dịch | Kiểm tra ngày hiệu lực và thời điểm thu hồi; chặn giao dịch mới thuộc phạm vi đã hết quyền. |
| Khách hàng là người chưa thành niên hoặc cần người đại diện | Giao dịch vượt quyền đại diện | Kiểm tra giấy tờ, độ tuổi, loại tài sản và phạm vi quyền của người đại diện theo quy định áp dụng. |
| Khách hàng qua đời | Giao dịch do người không còn quyền thực hiện; xử lý tài sản sai | Áp dụng quy trình tiếp nhận và xác minh thông tin, kiểm tra căn cứ pháp lý và thẩm quyền xử lý tài sản. |
| Tài khoản đồng sở hữu có tranh chấp | Giao dịch không đáp ứng điều kiện đồng ý | Áp dụng đúng điều khoản vận hành và quyết định hạn chế hợp lệ; không tự suy đoán một đồng chủ có quyền thay tất cả. |
| Hồ sơ đến kỳ rà soát KYC | Dữ liệu rủi ro hoặc nguồn tiền có thể đã thay đổi | Phân loại giao dịch được tiếp tục, cần bổ sung hoặc phải kiểm tra; lưu lý do và người quyết định. |
| Có cảnh báo tuân thủ | Bỏ lọt giao dịch cần xem xét hoặc từ chối sai khách hàng | Chuyển đúng cấp xử lý; chỉ chặn hoặc cho phép theo kết quả và thẩm quyền được quy định. |
| Hồ sơ được cập nhật trong lúc giao dịch đang xử lý | Giao dịch dùng dữ liệu hoặc quyền đã lỗi thời | Xác định thời điểm chốt điều kiện; với thay đổi nhạy cảm phải kiểm tra lại trước khi ghi sổ nếu chính sách yêu cầu. |

### 8.1. Hồ sơ bị hạn chế nhưng có giao dịch ghi có

Không nên giả định mọi hạn chế đều cấm cả ghi nợ lẫn ghi có. Một quyết định có thể chỉ chặn rút tiền hoặc chuyển tiền ra, trong khi vẫn cho phép nhận tiền, trả lãi hoặc hoàn tiền. Mỗi quyết định hạn chế cần nêu rõ:

- Phạm vi tài khoản hoặc sản phẩm áp dụng.
- Hướng giao dịch bị ảnh hưởng: ghi nợ, ghi có hoặc cả hai.
- Loại giao dịch bị cấm và loại giao dịch được phép.
- Căn cứ, người phê duyệt, thời điểm bắt đầu và thời điểm kết thúc.
- Quy tắc xử lý giao dịch đang chờ tại thời điểm hạn chế có hiệu lực.

Ví dụ, nếu chỉ có hạn chế ghi nợ, khoản tiền đến hợp lệ có thể vẫn được ghi có theo quy định. Số dư sổ cái tăng nhưng khách hàng chưa chắc được quyền sử dụng số tiền đó. Màn hình và thông báo cần thể hiện đúng số dư và trạng thái khả dụng để tránh gây hiểu nhầm.

### 8.2. Cập nhật hồ sơ không hồi tố giao dịch đã hoàn tất

Khi khách hàng đổi tên hoặc giấy tờ, lịch sử giao dịch phải giữ thông tin tham chiếu và bằng chứng tại thời điểm phát sinh. Báo cáo hiện tại có thể hiển thị tên mới theo quy tắc tra cứu, nhưng chứng từ và nhật ký phải cho phép xác định khách hàng đã được nhận diện như thế nào khi giao dịch được thực hiện.

Nếu phát hiện thông tin sai tại thời điểm giao dịch, việc điều chỉnh phải theo quy trình sửa sai có kiểm soát. Không sửa trực tiếp hồ sơ hiện tại để làm như dữ liệu lịch sử chưa từng tồn tại.

## 9. Giao dịch gửi lại và hai lệnh hợp lệ là hai tình huống khác nhau

Đây là quy tắc quan trọng khi xử lý chuyển tiền qua ứng dụng, API, ATM hoặc kênh có thể mất kết nối. Ngân hàng phải phân biệt **một lệnh bị gửi lại do không nhận được phản hồi** với **hai lệnh độc lập mà khách hàng thực sự xác nhận**.

### 9.1. Một lệnh bị gửi lại

Khách hàng tạo một lệnh chuyển 3.000.000 đồng. Kênh gửi lệnh đến ngân hàng, giao dịch đã được ghi sổ nhưng phản hồi bị mất do lỗi mạng. Ứng dụng gửi lại cùng yêu cầu vì chưa nhận được kết quả.

Nếu yêu cầu gửi lại có cùng mã tham chiếu duy nhất của lệnh và cùng nội dung nghiệp vụ, ngân hàng phải nhận diện đó là lần truyền lại của cùng một lệnh. Kết quả trả về phải là trạng thái hoặc mã giao dịch ban đầu. Không được ghi nợ lần thứ hai.

Nếu mã tham chiếu được dùng lại nhưng số tiền, tài khoản nguồn hoặc người thụ hưởng thay đổi, yêu cầu phải bị từ chối như một xung đột tham chiếu và được ghi nhận để tra soát. Không được coi nội dung đã thay đổi là phần cập nhật âm thầm của lệnh cũ.

### 9.2. Hai lệnh hợp lệ cùng trừ tiền

Khách hàng có số dư khả dụng 10.000.000 đồng và chủ động xác nhận hai lệnh riêng:

- Lệnh A: chuyển 3.000.000 đồng cho người nhận X, mã lệnh A.
- Lệnh B: chuyển 4.000.000 đồng cho người nhận Y, mã lệnh B.

Đây là hai yêu cầu độc lập, có mã lệnh và nội dung riêng. Nếu cả hai đều đáp ứng quyền, hạn mức, kiểm soát rủi ro và số dư khả dụng, ngân hàng phải xử lý cả hai. Tổng tiền ghi nợ là 7.000.000 đồng, số dư giảm theo hai bút toán hợp lệ.

Không được gộp hai lệnh chỉ vì cùng CIF, cùng tài khoản nguồn, cùng số tiền hoặc được tạo gần nhau. Ngược lại, không được xử lý hai lần cùng một lệnh chỉ vì kênh gửi lại thông điệp.

### 9.3. Kiểm soát khi hai lệnh đến đồng thời

Giả sử số dư khả dụng là 10.000.000 đồng và hai lệnh độc lập cùng yêu cầu chuyển 7.000.000 đồng. Nếu cả hai cùng đọc số dư 10.000.000 đồng trước khi ghi nợ, hệ thống có thể chấp nhận sai cả hai và tạo tổng ghi nợ 14.000.000 đồng.

Quy tắc nghiệp vụ cần bảo đảm việc kiểm tra và giữ chỗ hoặc ghi nợ được thực hiện như một quyết định nguyên tử trên cùng tài khoản. Khi một lệnh đã chiếm 7.000.000 đồng, lệnh còn lại phải kiểm tra số dư khả dụng mới là 3.000.000 đồng và bị từ chối do không đủ tiền, trừ khi tài khoản có thấu chi hợp lệ. Không được để hai lệnh cùng sử dụng một phần số dư.

Phải phân biệt hai kiểm soát:

- **Chống xử lý lặp:** cùng một mã lệnh và cùng nội dung chỉ tạo tối đa một hiệu ứng tài chính.
- **Kiểm soát cạnh tranh số dư:** hai mã lệnh khác nhau vẫn phải cạnh tranh trên cùng số dư, hạn mức và giới hạn giao dịch.

Hai kiểm soát này giải quyết hai lỗi nghiệp vụ khác nhau. Chống xử lý lặp không thay thế kiểm soát số dư đồng thời; kiểm soát số dư đồng thời cũng không đủ để nhận diện một thông điệp bị gửi lại.

## 10. Yêu cầu khi tải giao dịch cao và kết quả chưa rõ

Khi lưu lượng giao dịch tăng cao, việc tra cứu hồ sơ, kiểm tra quyền và ghi sổ phải đáp ứng đồng thời yêu cầu thời gian phản hồi và tính đúng của tiền. Không được rút ngắn kiểm tra bằng cách chấp nhận dữ liệu hồ sơ cũ đối với điều kiện có thể làm giao dịch trái phép hoặc vượt hạn mức.

### 10.1. Độ trễ cần đo theo từng nghiệp vụ

Ngân hàng cần định nghĩa mục tiêu độ trễ cho từng hành trình, ví dụ tra cứu hồ sơ, kiểm tra quyền, tạo lệnh, ghi sổ và truy vấn trạng thái. Nên theo dõi tối thiểu:

- Độ trễ p50, p95 và p99 theo kênh và loại giao dịch.
- Thời gian từ lúc khách hàng xác nhận đến lúc có trạng thái cuối cùng.
- Tỷ lệ yêu cầu hết thời gian chờ, lỗi tạm thời và giao dịch ở trạng thái chưa rõ.
- Thời gian tra cứu một CIF và các quan hệ tài khoản liên quan.
- Thời gian hoàn tất đối soát các giao dịch chờ hoặc chưa rõ kết quả.

Ngưỡng cụ thể phải do ngân hàng xác lập theo SLA, mức độ rủi ro, giờ cao điểm và năng lực vận hành. Ví dụ, một sản phẩm có thể đặt mục tiêu p95 dưới 2 giây cho tra cứu hồ sơ và dưới 5 giây cho phản hồi tiếp nhận lệnh; đây chỉ là ngưỡng minh họa, không phải chuẩn chung cho mọi ngân hàng. Phải tách thời gian phản hồi “đã tiếp nhận” khỏi thời gian “đã ghi sổ thành công”.

### 10.2. Tính đúng của số dư được ưu tiên trong quyết định ghi nợ

Trong tải cao, nhiều lệnh có thể cùng tác động lên một tài khoản. Ngân hàng phải bảo đảm:

- Mỗi lệnh đã ghi sổ chỉ làm thay đổi số dư đúng một lần.
- Tổng ghi nợ không vượt số dư khả dụng và hạn mức được phép.
- Số dư hiển thị được xác định rõ là số dư sổ cái hay số dư khả dụng và có thời điểm cập nhật.
- Khoản giữ chỗ được giải phóng hoặc chuyển thành bút toán đúng một lần khi lệnh hoàn tất hoặc bị hủy.
- Giao dịch ghi nợ và ghi có trong cùng nghiệp vụ phải cân bằng theo quy tắc hạch toán.
- Việc tra cứu hồ sơ hoặc hạn mức có thể dùng dữ liệu đọc tối ưu, nhưng quyết định ghi nợ phải kiểm tra lại các điều kiện quan trọng tại điểm chốt giao dịch.

Nếu một lệnh chuyển tiền được giữ chỗ 3.000.000 đồng, số dư khả dụng phải giảm tương ứng trong thời gian chờ. Khi lệnh thành công, khoản giữ chỗ được chuyển thành ghi nợ mà không trừ thêm lần nữa. Khi lệnh thất bại và không có bút toán, khoản giữ chỗ phải được giải phóng để số dư khả dụng trở lại chính xác.

### 10.3. Xử lý trạng thái chưa rõ kết quả

Một tình huống thường gặp là ngân hàng đã ghi sổ nhưng kênh giao dịch bị timeout trước khi nhận phản hồi. Kênh không thể kết luận giao dịch thất bại chỉ từ việc hết thời gian chờ. Cần có trạng thái trung gian như **đang xử lý** hoặc **chưa rõ kết quả**, cùng khả năng tra cứu theo mã lệnh.

Luồng xử lý nên gồm:

1. Giữ nguyên mã tham chiếu của lệnh ban đầu khi kênh truy vấn hoặc gửi lại.
2. Tra cứu trạng thái theo mã lệnh, tài khoản nguồn, số tiền, thời điểm và mã giao dịch ngân hàng nếu đã có.
3. Đối chiếu trạng thái ở kênh nhận lệnh, hệ thống ghi sổ và hệ thống thanh toán/clearing liên quan.
4. Nếu đã ghi sổ, trả lại kết quả của giao dịch ban đầu; không tạo lệnh mới.
5. Nếu xác nhận chưa ghi sổ và không còn xử lý dở dang, cho phép tiếp tục theo quy tắc retry của cùng lệnh.
6. Nếu chưa thể kết luận, giữ trạng thái chờ tra soát; không tự động ghi nợ lần nữa hoặc thông báo chắc chắn rằng tiền đã đến người nhận.
7. Khi đối soát hoàn tất, cập nhật trạng thái cuối cùng, giải phóng giữ chỗ nếu cần và thông báo theo chính sách.

Đối soát phải so khớp tối thiểu mã lệnh, số tiền, tài khoản nguồn, người thụ hưởng, thời điểm, mã bút toán nợ, mã bút toán có và trạng thái thanh toán. Các trường hợp chỉ có bút toán nợ, thiếu bút toán có hoặc có kết quả thanh toán nhưng chưa cập nhật kênh phải được đưa vào danh sách ngoại lệ để xử lý có thẩm quyền.

Không được giải quyết trạng thái chưa rõ bằng cách yêu cầu khách hàng tạo một lệnh mới ngay lập tức. Cách làm đó có thể tạo hai lệnh hợp lệ và khiến khách hàng bị trừ tiền hai lần. Trước khi cho phép lệnh mới, cần xác định lệnh cũ đã thất bại hoặc đã được xử lý theo cách có thể kiểm chứng.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây tập trung vào kết quả nghiệp vụ mà người dùng và vận hành có thể kiểm chứng. Giá trị hạn mức, thời gian xử lý và điều kiện KYC cụ thể phải lấy từ chính sách sản phẩm đã được phê duyệt.

### 11.1. Tạo và duy trì hồ sơ

1. **Nhận diện khách hàng hiện hữu:** Với khách hàng đã có CIF và giấy tờ hợp lệ, khi khách hàng mở thêm tài khoản, hệ thống liên kết tài khoản mới với CIF hiện có và không tạo CIF thứ hai.
2. **Nghi ngờ hồ sơ trùng:** Khi dữ liệu mới có dấu hiệu trùng với một hồ sơ nhưng chưa đủ bằng chứng, hồ sơ được chuyển kiểm tra; hệ thống không tự gộp và không âm thầm tạo một danh tính đã xác minh.
3. **Lưu bằng chứng:** Khi cập nhật giấy tờ định danh, hệ thống lưu loại giấy tờ, nguồn xác minh, kết quả, thời điểm và lịch sử giá trị trước đó.
4. **Phân biệt dữ liệu:** Thông tin khách hàng khai báo nhưng chưa xác minh được hiển thị đúng trạng thái và không được dùng thay cho dữ liệu định danh đã xác minh ở nghiệp vụ yêu cầu xác minh.
5. **Lịch sử thay đổi:** Khi sửa họ tên hoặc giấy tờ, người có thẩm quyền có thể tra cứu giá trị trước, giá trị sau, căn cứ, người thực hiện và thời điểm hiệu lực.

### 11.2. Trạng thái và quan hệ

6. **Hạn chế có phạm vi:** Khi hồ sơ bị hạn chế ghi nợ nhưng vẫn cho phép ghi có theo quyết định, giao dịch ghi nợ bị chặn và giao dịch ghi có hợp lệ được xử lý theo chính sách.
7. **Ủy quyền hết hạn:** Khi người được ủy quyền gửi lệnh sau thời điểm hết hiệu lực, giao dịch bị từ chối dù tài khoản còn đủ số dư.
8. **Ủy quyền đúng phạm vi:** Người được ủy quyền chỉ thực hiện được các nghiệp vụ, tài khoản và giới hạn được ghi trong quan hệ ủy quyền còn hiệu lực.
9. **Đồng sở hữu:** Giao dịch vượt ngưỡng đồng ký chỉ được thực hiện sau khi có đủ số phê duyệt theo điều khoản tài khoản.
10. **Thay đổi quyền:** Khi ủy quyền bị thu hồi, lệnh mới trong phạm vi bị thu hồi không được chấp nhận; lịch sử giao dịch trước thời điểm thu hồi vẫn tra cứu được.

### 11.3. Giao dịch, số dư và hạch toán

11. **Không phát sinh bút toán từ sửa hồ sơ:** Khi khách hàng chỉ cập nhật địa chỉ hoặc số điện thoại, số dư sổ cái, dư nợ và hạn mức đã sử dụng không tự thay đổi.
12. **Chuyển tiền nội bộ:** Khi lệnh chuyển tiền 5.000.000 đồng thành công, tài khoản nguồn giảm 5.000.000 đồng, tài khoản nhận tăng 5.000.000 đồng và cặp bút toán cân bằng.
13. **Phí riêng:** Nếu có phí 2.200 đồng theo biểu phí, phí được ghi nhận đúng một lần và được thể hiện tách biệt với số tiền chuyển.
14. **Hạn mức khách hàng:** Khi giới hạn được áp dụng ở cấp CIF, giao dịch từ các tài khoản khác nhau của cùng CIF được cộng dồn đúng phạm vi và kỳ hạn quy định.
15. **Hai lệnh độc lập:** Với số dư khả dụng 10.000.000 đồng, hai lệnh riêng 3.000.000 đồng và 4.000.000 đồng có đủ điều kiện phải được xử lý thành hai giao dịch và ghi nợ tổng cộng 7.000.000 đồng.
16. **Cạnh tranh số dư:** Với số dư khả dụng 10.000.000 đồng, hai lệnh độc lập cùng yêu cầu 7.000.000 đồng không được cùng ghi nợ nếu không có thấu chi hợp lệ; chỉ số lệnh đáp ứng kiểm tra số dư nguyên tử mới được thành công.
17. **Gửi lại cùng lệnh:** Khi cùng mã lệnh và cùng nội dung được gửi lại sau timeout, hệ thống trả kết quả của lệnh ban đầu và không tạo thêm bút toán.
18. **Xung đột mã lệnh:** Khi cùng mã lệnh được dùng với số tiền hoặc người thụ hưởng khác, yêu cầu bị từ chối và có dấu vết để tra soát.
19. **Giữ chỗ:** Khi lệnh thất bại trước ghi sổ, khoản giữ chỗ được giải phóng đúng một lần; khi lệnh thành công, giữ chỗ chuyển thành ghi nợ mà không làm giảm số dư lần thứ hai.

### 11.4. Tải cao và đối soát

20. **Đo độ trễ:** Báo cáo vận hành phân biệt độ trễ tra cứu hồ sơ, tiếp nhận lệnh, ghi sổ và trả trạng thái; có p95, p99 và tỷ lệ timeout theo kênh.
21. **Trạng thái chưa rõ:** Khi kênh timeout sau khi gửi lệnh, khách hàng hoặc nhân viên tra cứu được trạng thái theo mã lệnh; timeout không tự động được hiển thị là thất bại.
22. **Không retry mù:** Khi chưa xác định lệnh cũ đã thất bại, hệ thống không tạo một lệnh mới với mã khác chỉ để thay thế lệnh đang chưa rõ kết quả.
23. **Đối soát ngoại lệ:** Giao dịch thiếu một vế bút toán hoặc lệch trạng thái giữa kênh và hệ thống thanh toán xuất hiện trong danh sách đối soát với đủ mã tham chiếu, số tiền và tài khoản liên quan.
24. **Khôi phục trạng thái:** Sau khi đối soát xác nhận kết quả, trạng thái giao dịch, số dư, giữ chỗ và thông báo khách hàng được cập nhật nhất quán; không phát sinh bút toán lặp.

## 12. Ví dụ xuyên suốt

Chị An có CIF 008621, một tài khoản thanh toán A với số dư sổ cái 12.000.000 đồng. Tài khoản có khoản giữ chỗ hợp lệ 2.000.000 đồng, không có thấu chi, nên số dư khả dụng là 10.000.000 đồng. Hồ sơ của chị An đang hoạt động, giấy tờ định danh còn hiệu lực. Chị An là chủ tài khoản và đã xác thực trên kênh số.

Chị An tạo hai lệnh chuyển riêng: lệnh A chuyển 3.000.000 đồng cho người nhận X; lệnh B chuyển 4.000.000 đồng cho người nhận Y. Hai lệnh có mã tham chiếu riêng. Cả hai đều nằm trong hạn mức và không có cảnh báo cần xử lý.

Khi lệnh A được ghi sổ, số dư sổ cái giảm từ 12.000.000 xuống 9.000.000 đồng. Số dư khả dụng còn 7.000.000 đồng sau khi trừ khoản giữ chỗ 2.000.000 đồng. Lệnh B tiếp tục được kiểm tra trên số dư khả dụng mới; nếu đạt các điều kiện, lệnh B ghi nợ thêm 4.000.000 đồng. Số dư sổ cái còn 5.000.000 đồng và số dư khả dụng còn 3.000.000 đồng.

Nếu phản hồi của lệnh B bị mất và kênh gửi lại cùng mã lệnh B, ngân hàng trả trạng thái của giao dịch B đã có. Số dư không giảm thêm 4.000.000 đồng. Nếu chị An chủ động tạo lệnh C mới chuyển 1.000.000 đồng cho người nhận Z với mã riêng, đây là một lệnh hợp lệ mới và được đánh giá trên số dư khả dụng hiện tại.

Nếu trong lúc đó hồ sơ của chị An được cập nhật số điện thoại, thay đổi này được ghi lịch sử và áp dụng cho xác thực theo quy trình. Nó không làm thay đổi các bút toán của A, B hoặc C. Nếu có quyết định hạn chế ghi nợ có hiệu lực trước khi lệnh C được chốt, lệnh C phải được kiểm tra theo phạm vi hạn chế đó; hai giao dịch A và B đã hoàn tất vẫn giữ nguyên lịch sử và bút toán.

Qua ví dụ này, hồ sơ khách hàng trả lời câu hỏi “ai được phép yêu cầu giao dịch và điều kiện phục vụ nào đang áp dụng”; tài khoản và sổ cái trả lời câu hỏi “tiền đã thay đổi bao nhiêu”; mã lệnh và đối soát trả lời câu hỏi “đây là một lệnh được gửi lại hay một lệnh độc lập, và kết quả cuối cùng là gì”.
