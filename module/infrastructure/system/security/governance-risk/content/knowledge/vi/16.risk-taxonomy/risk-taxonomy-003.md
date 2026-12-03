# Operational risk

## Mở đầu: rủi ro vận hành phát sinh từ công việc hằng ngày

Một nhân viên hỗ trợ khách hàng nhận được yêu cầu khẩn cấp qua email, tưởng rằng người gửi là quản lý nên xuất dữ liệu khách hàng và gửi đến địa chỉ bên ngoài. Một nhóm vận hành khác triển khai thay đổi cấu hình mạng mà chưa kiểm thử đầy đủ, khiến dịch vụ giao dịch gián đoạn. Ở một tình huống khác, nhà cung cấp đám mây gặp sự cố kéo dài, làm tổ chức không thể truy cập hệ thống dù hạ tầng nội bộ vẫn hoạt động. Ba tình huống có nguyên nhân khác nhau nhưng đều ảnh hưởng đến hoạt động và có thể gây tổn thất cho tổ chức.

Những tình huống này thuộc phạm vi **operational risk (rủi ro vận hành)**: nguy cơ tổn thất hoặc không đạt mục tiêu do con người, quy trình, hệ thống hoặc sự kiện bên ngoài. Trong quản trị an toàn thông tin, rủi ro vận hành có thể dẫn đến lộ dữ liệu, sai lệch dữ liệu, gián đoạn dịch vụ, mất khả năng khôi phục, vi phạm nghĩa vụ hoặc suy giảm niềm tin.

**Taxonomy rủi ro** là hệ thống phân loại có cấu trúc, giúp tổ chức mô tả và nhóm các rủi ro theo những tiêu chí nhất quán. Một taxonomy tốt giúp các đơn vị nhận diện cùng một loại vấn đề bằng ngôn ngữ chung, tổng hợp dữ liệu, so sánh mức độ phơi nhiễm, xác định chủ sở hữu và báo cáo xu hướng. Nếu không có taxonomy, cùng một tình huống có thể được một đơn vị gọi là rủi ro công nghệ, đơn vị khác gọi là rủi ro con người, còn đơn vị thứ ba ghi là rủi ro tuân thủ; việc tổng hợp và ưu tiên xử lý sẽ khó chính xác.

Trong module **SECURITY_GOVERNANCE_RISK**, phân loại rủi ro vận hành hỗ trợ tổ chức nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Taxonomy cần gắn với vai trò chịu trách nhiệm, kiểm soát, chỉ số và bằng chứng để phục vụ quyết định quản lý cũng như kiểm toán.

## 1. Operational risk là gì?

Rủi ro vận hành là khả năng xảy ra tổn thất hoặc ảnh hưởng bất lợi do quy trình nội bộ không đầy đủ hoặc thất bại, con người, hệ thống hoặc sự kiện bên ngoài. Phạm vi áp dụng cụ thể có thể khác nhau theo ngành và khung quản trị. Trong một số khung quản lý rủi ro tài chính, rủi ro pháp lý được tính trong rủi ro vận hành, trong khi rủi ro chiến lược và danh tiếng có thể được quản lý riêng. Tổ chức cần quy định rõ ranh giới trong taxonomy của mình.

Trong bối cảnh an toàn thông tin, rủi ro vận hành có thể phát sinh khi:

- Nhân viên mắc lỗi, thiếu kỹ năng, vi phạm quy định hoặc bị lừa đảo.
- Quy trình phê duyệt, kiểm tra, bàn giao hoặc giám sát thiếu bước quan trọng.
- Hệ thống, phần mềm, hạ tầng hoặc thiết bị gặp lỗi hay bị cấu hình sai.
- Dữ liệu không chính xác, bị thay đổi trái phép, thất lạc hoặc chia sẻ sai mục đích.
- Nhà cung cấp, đối tác hoặc dịch vụ bên ngoài không đáp ứng cam kết.
- Sự kiện vật lý, thiên tai, mất điện, cháy, ngập hoặc gián đoạn kết nối ảnh hưởng đến hoạt động.
- Thay đổi công nghệ hoặc nghiệp vụ không được đánh giá, kiểm thử và kiểm soát phù hợp.

Rủi ro vận hành không đồng nghĩa với sự cố đã xảy ra. Rủi ro mô tả một tình huống có thể xảy ra trong tương lai; sự cố là sự kiện đã xảy ra; vấn đề hiện hữu là điểm yếu hoặc thiếu sót đang tồn tại cần được xử lý. Ba khái niệm liên quan nhưng cần được ghi nhận riêng để tổ chức vừa quản lý nguy cơ vừa xử lý thực tế.

### Rủi ro vận hành, rủi ro an toàn thông tin và rủi ro công nghệ

Các phạm vi này giao nhau nhưng không hoàn toàn trùng nhau:

| Khái niệm | Trọng tâm | Ví dụ |
| --- | --- | --- |
| Rủi ro vận hành | Tổn thất do con người, quy trình, hệ thống hoặc sự kiện bên ngoài | Nhập sai dữ liệu thanh toán do quy trình đối chiếu thiếu bước xác nhận. |
| Rủi ro an toàn thông tin | Ảnh hưởng đến tính bảo mật, toàn vẹn, sẵn sàng và yêu cầu bảo vệ thông tin | Tài khoản bị chiếm đoạt dẫn đến lộ hồ sơ khách hàng. |
| Rủi ro công nghệ/ICT | Thất bại hoặc điểm yếu trong công nghệ, hạ tầng, phần mềm, dữ liệu và dịch vụ ICT | Lỗi lưu trữ làm mất khả năng truy cập cơ sở dữ liệu. |

Một rủi ro an toàn thông tin thường là một phần của rủi ro vận hành khi nguyên nhân hoặc sự kiện liên quan đến con người, quy trình, hệ thống hay bên ngoài. Tuy nhiên, không phải mọi rủi ro vận hành đều là rủi ro an toàn thông tin. Ví dụ, sai sót trong đối soát thủ công có thể gây tổn thất tài chính dù không có vi phạm bảo mật. Ngược lại, rủi ro an toàn thông tin có thể gây ra hậu quả pháp lý, danh tiếng hoặc chiến lược vượt ra ngoài phạm vi vận hành.

## 2. Vì sao cần taxonomy rủi ro vận hành?

**Tạo ngôn ngữ chung.** Các đơn vị sử dụng cùng định nghĩa và nhóm phân loại để mô tả tình huống tương tự. Điều này giảm sự khác biệt do cách gọi hoặc cách tổ chức.

**Nhận diện điểm mù.** Taxonomy gợi ý các nhóm nguyên nhân và sự kiện cần xem xét, giúp đơn vị không chỉ tập trung vào lỗi công nghệ mà bỏ qua con người, quy trình, nhà cung cấp hoặc điều kiện vật lý.

**Tổng hợp và so sánh.** Tổ chức có thể tổng hợp số lượng rủi ro, tổn thất, sự cố, điểm yếu và kiểm soát theo nhóm, đơn vị, tài sản hoặc dịch vụ.

**Ưu tiên nguồn lực.** Phân loại hỗ trợ xác định nhóm rủi ro tập trung, tài sản chịu ảnh hưởng lớn và kiểm soát cần đầu tư trước.

**Xác định trách nhiệm.** Taxonomy giúp liên kết rủi ro với chủ sở hữu quy trình, chủ sở hữu tài sản, chủ sở hữu rủi ro và đơn vị kiểm soát.

**Theo dõi xu hướng và nguyên nhân gốc.** Khi sự cố được phân loại nhất quán, tổ chức có thể nhận ra lỗi lặp lại, điểm yếu có tính hệ thống hoặc sự phụ thuộc vào một nhà cung cấp.

**Hỗ trợ báo cáo và kiểm toán.** Hồ sơ có cấu trúc giúp người quản lý truy xuất vì sao một rủi ro được xếp nhóm, tiêu chí đánh giá nào được sử dụng và biện pháp nào đang kiểm soát nó.

Taxonomy không tự làm giảm rủi ro. Giá trị của nó nằm ở việc giúp tổ chức nhận diện, so sánh, giao trách nhiệm và sử dụng dữ liệu tốt hơn để đưa ra hành động.

## 3. Cấu trúc taxonomy: phân loại theo nhiều chiều

Không nên cố gắng xếp mọi rủi ro vào một nhãn duy nhất. Một tình huống thường có nhiều khía cạnh: nguyên nhân, sự kiện, tài sản, quy trình và hậu quả. Cách thực tế là sử dụng taxonomy nhiều chiều, trong đó một chiều chính phục vụ tổng hợp và các chiều khác dùng để phân tích.

### 3.1. Chiều nguyên nhân: con người, quy trình, hệ thống và bên ngoài

Đây là nhóm phân loại nền tảng của rủi ro vận hành:

| Nhóm nguyên nhân | Mô tả | Ví dụ trong an toàn thông tin |
| --- | --- | --- |
| Con người (people) | Hành vi, năng lực, sai sót, gian lận hoặc thiếu nhận thức | Nhân viên gửi nhầm tệp khách hàng; quản trị viên dùng tài khoản chia sẻ; nhân viên bị lừa lấy thông tin xác thực. |
| Quy trình (process) | Thiết kế, tài liệu, phê duyệt, bàn giao hoặc thực hiện quy trình không phù hợp | Không có bước xác nhận người nhận trước khi xuất dữ liệu; không rà soát quyền khi nhân viên chuyển bộ phận. |
| Hệ thống/công nghệ (systems/technology) | Lỗi phần mềm, hạ tầng, cấu hình, tích hợp, dữ liệu hoặc năng lực kỹ thuật | Lỗi cập nhật làm hỏng dịch vụ; cấu hình lưu trữ cho phép truy cập công khai; bản sao lưu không thể khôi phục. |
| Sự kiện bên ngoài (external events) | Sự kiện ngoài khả năng kiểm soát trực tiếp của tổ chức | Nhà cung cấp ngừng dịch vụ; thiên tai làm mất kết nối; tấn công từ bên ngoài; gián đoạn điện diện rộng. |

Một sự kiện có thể có nhiều nguyên nhân. Ví dụ, nhân viên triển khai sai cấu hình (con người), vì quy trình thay đổi không yêu cầu kiểm tra độc lập (quy trình), trên nền tảng thiếu cơ chế ngăn cấu hình không an toàn (hệ thống). Khi phân loại, cần chọn nguyên nhân chính theo bằng chứng và ghi thêm các yếu tố góp phần thay vì buộc tình huống chỉ có một nguyên nhân.

### 3.2. Chiều sự kiện: điều gì có thể xảy ra?

Nhóm theo sự kiện giúp mô tả dạng thất bại hoặc hành vi có thể gây tổn thất. Một taxonomy vận hành cho an toàn thông tin có thể gồm:

| Nhóm sự kiện | Mô tả | Ví dụ |
| --- | --- | --- |
| Gian lận nội bộ hoặc lạm dụng quyền | Người bên trong cố ý sử dụng quyền hoặc tài sản sai mục đích | Quản trị viên sao chép dữ liệu khách hàng trái phép. |
| Gian lận hoặc tấn công từ bên ngoài | Đối tượng bên ngoài lừa đảo, xâm nhập, chiếm đoạt hoặc phá hoại | Phishing dẫn đến chiếm đoạt tài khoản; ransomware mã hóa máy chủ. |
| Quan hệ lao động và hành vi nhân sự | Hành vi hoặc thiếu sót liên quan đến nhân viên, nhà thầu và điều kiện làm việc | Nhân viên rời tổ chức nhưng tài khoản chưa bị thu hồi; vi phạm quy tắc xử lý dữ liệu. |
| Thất bại quy trình và thực thi | Quy trình không đầy đủ, không được tuân thủ hoặc không có kiểm tra cần thiết | Phê duyệt sai người; thay đổi sản xuất không có kiểm thử hoặc phương án quay lui. |
| Gián đoạn hệ thống và hạ tầng | Công nghệ hoặc dịch vụ không hoạt động như dự kiến | Hỏng thiết bị lưu trữ, lỗi phần mềm, mất kết nối hoặc hết dung lượng. |
| Lỗi dữ liệu và xử lý thông tin | Dữ liệu bị mất, sai, trùng, thay đổi hoặc sử dụng sai mục đích | Đồng bộ lỗi làm sai số dư; tệp dữ liệu gửi nhầm bên nhận. |
| Quản lý tài sản và vật lý | Tài sản vật lý hoặc môi trường làm việc bị mất, hỏng hoặc truy cập trái phép | Máy tính xách tay bị mất; phòng máy chủ bị ngập; thiết bị lưu trữ bị lấy cắp. |
| Nhà cung cấp và bên thứ ba | Dịch vụ, kiểm soát hoặc nghĩa vụ của bên ngoài thất bại | Nhà cung cấp không thông báo sự cố đúng hạn; dịch vụ SaaS ngừng hoạt động. |
| Quản lý thay đổi và dự án | Thiết kế, triển khai, chuyển đổi hoặc nâng cấp không kiểm soát | Di chuyển dữ liệu thiếu đối chiếu; triển khai bản vá gây gián đoạn kéo dài. |
| Ứng phó và phục hồi | Tổ chức không phát hiện, khống chế hoặc khôi phục đúng khả năng | Cảnh báo không được xử lý; bản sao lưu bị mã hóa cùng hệ thống chính. |

Danh mục này là một mô hình tham khảo. Tổ chức có thể điều chỉnh theo ngành, quy mô và mục tiêu; cần tránh tạo quá nhiều nhóm nhỏ khiến người dùng khó chọn hoặc các nhóm chồng lấn không có quy tắc phân định.

### 3.3. Chiều tài sản và quy trình chịu ảnh hưởng

Một rủi ro cần được liên kết với tài sản hoặc hoạt động cụ thể để xác định người chịu trách nhiệm và hậu quả. Các nhóm có thể gồm:

- Dữ liệu và hồ sơ thông tin.
- Ứng dụng, phần mềm và giao diện tích hợp.
- Hạ tầng tính toán, lưu trữ, mạng và thiết bị đầu cuối.
- Danh tính, tài khoản và quyền truy cập.
- Dịch vụ kinh doanh và quy trình vận hành.
- Nhà cung cấp, đối tác và chuỗi cung ứng.
- Cơ sở vật lý, địa điểm và thiết bị.
- Năng lực giám sát, ứng phó và phục hồi.

Một rủi ro có thể ảnh hưởng nhiều tài sản. Ví dụ, lỗi dịch vụ định danh tập trung có thể làm gián đoạn nhiều ứng dụng dù các ứng dụng đó không có lỗi riêng. Taxonomy cần hỗ trợ ghi nhận quan hệ phụ thuộc để tổ chức không đánh giá từng hệ thống một cách cô lập.

### 3.4. Chiều hậu quả: điều gì bị ảnh hưởng?

Hậu quả cần được phân loại để đánh giá tác động theo mục tiêu tổ chức:

| Nhóm tác động | Câu hỏi đánh giá | Ví dụ |
| --- | --- | --- |
| Tài chính | Có phát sinh chi phí, mất doanh thu hoặc nghĩa vụ bồi thường không? | Chi phí khôi phục, điều tra, thuê chuyên gia hoặc hoàn tiền. |
| Hoạt động/dịch vụ | Dịch vụ hoặc quy trình bị gián đoạn bao lâu, ở mức nào? | Không xử lý được đơn hàng trong giờ cao điểm. |
| Khách hàng và cá nhân | Quyền, lợi ích hoặc trải nghiệm của khách hàng bị ảnh hưởng ra sao? | Dữ liệu cá nhân bị lộ hoặc khách hàng không truy cập được tài khoản. |
| Pháp lý và tuân thủ | Có vi phạm luật, quy định, hợp đồng hoặc nghĩa vụ thông báo không? | Không đáp ứng thời hạn thông báo sự cố theo nghĩa vụ áp dụng. |
| Danh tiếng và niềm tin | Mức độ tin cậy của khách hàng, đối tác hoặc thị trường suy giảm thế nào? | Khách hàng mất niềm tin sau sự cố dữ liệu. |
| An toàn con người và môi trường | Có ảnh hưởng đến sức khỏe, an toàn hoặc môi trường không? | Hệ thống điều khiển lỗi gây nguy cơ cho người vận hành. |
| Tính bảo mật, toàn vẹn, sẵn sàng | Thông tin có bị tiết lộ, thay đổi hoặc không thể truy cập không? | Lộ hồ sơ, sửa dữ liệu giao dịch hoặc mất khả năng truy cập. |

Một sự kiện có thể tạo ra nhiều hậu quả. Không nên chọn duy nhất “tác động tài chính” nếu sự kiện đồng thời ảnh hưởng đến khách hàng, dịch vụ và nghĩa vụ pháp lý.

## 4. Taxonomy nhiều chiều trong sổ đăng ký rủi ro

Một bản ghi rủi ro nên giữ các chiều phân loại riêng để hỗ trợ nhiều góc nhìn. Ví dụ:

| Trường | Mục đích | Giá trị minh họa |
| --- | --- | --- |
| Risk ID | Định danh duy nhất | OR-042 |
| Tên rủi ro | Mô tả ngắn | Truy cập trái phép dữ liệu khách hàng qua tài khoản hỗ trợ |
| Nhóm nguyên nhân chính | Con người/quy trình/hệ thống/bên ngoài | Quy trình |
| Yếu tố góp phần | Các nguyên nhân bổ sung | Con người, hệ thống |
| Nhóm sự kiện | Loại sự kiện có thể xảy ra | Lạm dụng quyền truy cập |
| Tài sản/quy trình | Đối tượng chịu ảnh hưởng | CRM, hồ sơ khách hàng, quy trình hỗ trợ |
| Dịch vụ/đơn vị | Phạm vi hoạt động | Dịch vụ chăm sóc khách hàng |
| Nhóm tác động | Hậu quả có thể xảy ra | Quyền riêng tư, pháp lý, danh tiếng |
| Chủ sở hữu rủi ro | Người chịu trách nhiệm theo dõi | Quản lý dịch vụ CRM |
| Kiểm soát chính | Biện pháp đang có | Tài khoản định danh riêng, MFA, nhật ký truy cập |
| Mức rủi ro | Kết quả đánh giá theo phương pháp | Cao |
| Rủi ro còn lại | Mức sau khi xét kiểm soát | Trung bình |
| Trạng thái xử lý | Tình trạng kế hoạch | Đang giảm thiểu |

Một bản ghi có thể được gắn nhiều nhãn phụ nhưng nên có quy tắc chọn nhóm chính. Ví dụ, nếu sự kiện là nhân viên gửi nhầm dữ liệu do thiếu bước xác nhận người nhận, tổ chức có thể chọn “thất bại quy trình” làm nhóm chính, gắn “con người” là yếu tố góp phần và “tiết lộ dữ liệu” là loại sự kiện/hậu quả theo taxonomy tương ứng.

Không nên trộn nguyên nhân, sự kiện và hậu quả vào cùng một danh sách phân loại. “Phishing” là một phương thức tấn công hoặc sự kiện; “thiếu đào tạo” là nguyên nhân góp phần; “lộ dữ liệu” là sự kiện/hậu quả; “tổn thất tài chính” là một loại tác động. Tách các chiều giúp phân tích nguyên nhân gốc và chọn kiểm soát chính xác hơn.

## 5. Cách viết một rủi ro vận hành rõ ràng

Một mô tả rủi ro tốt nên nêu được nguyên nhân, sự kiện và tác động. Có thể dùng cấu trúc:

**Do [nguyên nhân hoặc điều kiện], [sự kiện] có thể xảy ra, dẫn đến [tác động đối với tài sản, dịch vụ hoặc mục tiêu].**

Ví dụ:

> Do quy trình thu hồi quyền không nhận được thông báo thay đổi nhân sự kịp thời, tài khoản của nhân viên đã chuyển bộ phận có thể tiếp tục truy cập dữ liệu khách hàng, dẫn đến tiết lộ hoặc sử dụng dữ liệu ngoài mục đích và phát sinh nghĩa vụ xử lý sự cố.

Mô tả này giúp người đọc thấy:

- Nguyên nhân: quy trình thông báo và thu hồi quyền không kịp thời.
- Sự kiện: tài khoản không còn phù hợp vẫn truy cập được dữ liệu.
- Tài sản: dữ liệu khách hàng.
- Tác động: tiết lộ hoặc sử dụng sai mục đích, nghĩa vụ xử lý sự cố.

### Tránh viết rủi ro quá chung

| Mô tả yếu | Vấn đề | Mô tả tốt hơn |
| --- | --- | --- |
| Rủi ro bị hacker tấn công | Không nêu tài sản, điều kiện và hậu quả | Do máy chủ công khai chưa được vá lỗi nghiêm trọng, kẻ tấn công có thể khai thác để chiếm quyền điều khiển và làm lộ dữ liệu khách hàng. |
| Nhân viên mắc lỗi | Không nêu lỗi nào và ảnh hưởng gì | Do quy trình xuất dữ liệu thiếu bước kiểm tra người nhận, nhân viên có thể gửi tệp chứa thông tin cá nhân đến địa chỉ không được phép. |
| Hệ thống có thể hỏng | Không xác định hệ thống, nguyên nhân và tác động | Do cụm lưu trữ không có dự phòng độc lập, lỗi thiết bị có thể làm gián đoạn cơ sở dữ liệu giao dịch và kéo dài thời gian khôi phục. |
| Rủi ro nhà cung cấp | Quá rộng, không thể giao trách nhiệm cụ thể | Do hợp đồng và quy trình giám sát chưa quy định rõ thời hạn thông báo sự cố, tổ chức có thể không nhận được thông tin kịp thời để bảo vệ dữ liệu và dịch vụ. |

Mô tả cần đủ cụ thể để đánh giá và giao trách nhiệm nhưng không nên giả định nguyên nhân chưa có bằng chứng. Khi chưa xác định nguyên nhân gốc, ghi rõ giả thuyết cần kiểm chứng và cập nhật sau điều tra.

## 6. Các nhóm rủi ro vận hành trong môi trường an toàn thông tin

Phần này đi sâu vào những nhóm thường gặp để người học có thể áp dụng taxonomy khi kiểm kê và đánh giá.

### 6.1. Rủi ro con người và hành vi

Rủi ro con người phát sinh từ sai sót, thiếu kỹ năng, thiếu nhận thức, hành vi cố ý hoặc bị thao túng. Ví dụ:

- Nhân viên nhấp vào liên kết lừa đảo và nhập thông tin xác thực.
- Người dùng gửi nhầm dữ liệu qua email hoặc công cụ cộng tác.
- Quản trị viên dùng tài khoản chia sẻ, không bảo vệ thông tin xác thực.
- Nhân viên cố ý sao chép dữ liệu khi chuẩn bị nghỉ việc.
- Nhà thầu dùng thiết bị cá nhân không đáp ứng yêu cầu để truy cập hệ thống.
- Người vận hành bỏ qua cảnh báo vì không được đào tạo hoặc quá tải.

Kiểm soát có thể gồm đào tạo theo vai trò, xác thực mạnh, quyền tối thiểu, phân tách nhiệm vụ, kiểm tra người nhận, giám sát hành vi, kênh báo cáo an toàn và quy trình xử lý vi phạm. Đào tạo đơn lẻ không đủ nếu quy trình và công nghệ vẫn cho phép một lỗi đơn giản gây hậu quả nghiêm trọng.

### 6.2. Rủi ro quy trình

Rủi ro quy trình xuất hiện khi quy trình không được thiết kế đầy đủ, không rõ trách nhiệm, không có bước xác minh hoặc không được cập nhật. Ví dụ:

- Cấp quyền không yêu cầu chủ sở hữu dữ liệu phê duyệt.
- Thay đổi sản xuất không có đánh giá tác động hoặc phương án quay lui.
- Không đối chiếu dữ liệu sau khi di chuyển hệ thống.
- Không có quy trình quản lý ngoại lệ và thời hạn.
- Sự cố không được phân loại hoặc chuyển cấp đúng lúc.
- Bản sao lưu được tạo nhưng không có lịch kiểm thử khôi phục.

Biện pháp thường gồm chuẩn hóa quy trình, phân định RACI, điểm kiểm soát bắt buộc, kiểm tra độc lập, tự động hóa xác nhận và rà soát định kỳ. Cần kiểm tra quy trình có thực sự được thực hiện trong thực tế, không chỉ tồn tại trên tài liệu.

### 6.3. Rủi ro hệ thống và công nghệ

Nhóm này bao gồm lỗi phần mềm, phần cứng, cấu hình, tích hợp, năng lực, hiệu năng, giám sát và vận hành:

- Lỗi phần mềm hoặc bản cập nhật gây sai lệch dữ liệu.
- Cấu hình đám mây mở quyền truy cập công khai.
- Hết dung lượng lưu trữ khiến giao dịch thất bại.
- Hệ thống định danh trung tâm ngừng hoạt động làm nhiều ứng dụng không thể đăng nhập.
- Lỗi đồng bộ thời gian khiến nhật ký khó đối chiếu.
- Hệ thống cũ hết hỗ trợ và không còn bản vá.
- Cơ chế sao lưu phụ thuộc cùng miền quản trị với hệ thống chính.

Kiểm soát có thể gồm kiến trúc dự phòng, cấu hình chuẩn, quản lý thay đổi, kiểm thử, giám sát, quản lý dung lượng, vá lỗi, sao lưu độc lập và kế hoạch phục hồi.

### 6.4. Rủi ro gian lận và hành vi ác ý

Gian lận có thể đến từ bên trong hoặc bên ngoài. Động cơ có thể là lợi ích tài chính, trả đũa, đánh cắp dữ liệu hoặc phá hoại. Tình huống gồm lạm dụng tài khoản đặc quyền, sửa hồ sơ, tạo giao dịch giả, đánh cắp thông tin xác thực, ransomware và chiếm đoạt email doanh nghiệp.

Kiểm soát cần tập trung vào phân tách nhiệm vụ, quản lý danh tính đặc quyền, xác thực mạnh, phê duyệt giao dịch nhạy cảm, giám sát hành vi, bảo vệ nhật ký, xác minh yêu cầu bất thường và quy trình điều tra. Không nên chỉ dựa vào việc nhân viên đã ký cam kết bảo mật.

### 6.5. Rủi ro dữ liệu

Rủi ro dữ liệu có thể ảnh hưởng đến tính bảo mật, toàn vẹn, sẵn sàng, chất lượng và nguồn gốc:

- Dữ liệu bị gửi sai người nhận hoặc chia sẻ vượt mục đích.
- Dữ liệu bị sửa trái phép hoặc sai lệch do lỗi đồng bộ.
- Bản sao lưu không đầy đủ hoặc không thể đọc.
- Dữ liệu được lưu quá thời hạn hoặc không được hủy khi hết mục đích.
- Dữ liệu thử nghiệm chứa thông tin thật chưa được xử lý phù hợp.
- Không biết dữ liệu được sao chép đến nhà cung cấp hoặc vùng lưu trữ nào.

Biện pháp gồm phân loại, quyền truy cập, mã hóa, kiểm tra toàn vẹn, quản lý nguồn gốc, tối thiểu hóa dữ liệu, lưu giữ và hủy, sao lưu và giám sát luồng dữ liệu.

### 6.6. Rủi ro bên thứ ba và chuỗi cung ứng

Tổ chức có thể phụ thuộc vào nhà cung cấp đám mây, phần mềm, dịch vụ quản lý, đối tác xử lý dữ liệu hoặc nhà thầu hỗ trợ. Rủi ro xuất hiện khi nhà cung cấp bị xâm phạm, ngừng dịch vụ, thay đổi điều kiện, sử dụng nhà thầu phụ không được kiểm soát hoặc không đáp ứng nghĩa vụ.

Kiểm soát cần gồm thẩm định trước khi ký, phân loại mức độ trọng yếu, điều khoản bảo mật, quyền kiểm toán, thông báo sự cố, giám sát dịch vụ, quản lý truy cập bên thứ ba, kế hoạch liên tục và phương án thoát. Đánh giá cần xem xét cả nhà cung cấp phụ và phụ thuộc tập trung.

### 6.7. Rủi ro vật lý và môi trường

Thiết bị và dữ liệu có thể bị ảnh hưởng bởi mất điện, cháy, ngập, nhiệt độ, hỏng điều hòa, trộm cắp hoặc truy cập trái phép vào khu vực hạn chế. Biện pháp có thể gồm kiểm soát ra vào, camera phù hợp, cảm biến môi trường, nguồn điện dự phòng, bảo vệ thiết bị, lưu trữ bản sao ở địa điểm khác và diễn tập phục hồi.

Rủi ro vật lý không chỉ ảnh hưởng trung tâm dữ liệu. Thiết bị di động, tài liệu giấy, phòng họp, khu vực tiếp khách và địa điểm làm việc từ xa cũng có thể tạo ra điểm phơi nhiễm.

### 6.8. Rủi ro thay đổi, dự án và chuyển đổi

Thay đổi hệ thống hoặc quy trình có thể tạo rủi ro tạm thời hoặc lâu dài:

- Yêu cầu bảo mật bị bỏ sót trong thiết kế.
- Di chuyển dữ liệu không đầy đủ hoặc sai cấu trúc.
- Thay đổi không được kiểm thử với tải thực tế.
- Tài khoản thử nghiệm hoặc quyền tạm thời không được thu hồi.
- Hệ thống cũ và mới cùng hoạt động nhưng đồng bộ không nhất quán.
- Kế hoạch chuyển đổi thiếu phương án quay lui.

Kiểm soát gồm đánh giá rủi ro từ đầu dự án, phê duyệt kiến trúc, kiểm thử, kiểm soát triển khai, xác nhận sau thay đổi và đóng quyền tạm thời.

### 6.9. Rủi ro ứng phó và phục hồi

Ngay cả khi sự kiện đã được phát hiện, tổ chức vẫn có thể chịu tổn thất lớn nếu không phản ứng đúng cách:

- Cảnh báo không có người tiếp nhận.
- Vai trò chỉ huy sự cố không rõ.
- Nhật ký bị xóa hoặc không đồng bộ.
- Quyết định cô lập hệ thống bị chậm.
- Bản sao lưu bị ảnh hưởng cùng môi trường sản xuất.
- Kế hoạch khôi phục không phản ánh phụ thuộc thực tế.
- Bài học sau sự cố không được chuyển thành hành động.

Biện pháp gồm quy trình ứng phó, phân cấp sự cố, diễn tập, bảo vệ bằng chứng, liên lạc dự phòng, sao lưu độc lập, kiểm thử khôi phục và theo dõi hành động sau sự cố.

## 7. Phân biệt rủi ro, nguyên nhân, sự kiện, vấn đề và sự cố

Việc phân biệt các khái niệm giúp taxonomy phản ánh đúng trạng thái:

| Khái niệm | Định nghĩa thực hành | Ví dụ |
| --- | --- | --- |
| Nguyên nhân (cause) | Điều kiện hoặc điểm yếu làm tăng khả năng sự kiện xảy ra | Không có MFA cho tài khoản quản trị. |
| Mối đe dọa (threat) | Tác nhân hoặc tình huống có khả năng gây hại | Kẻ tấn công sử dụng thông tin xác thực bị đánh cắp. |
| Sự kiện rủi ro (risk event) | Điều có thể xảy ra và ảnh hưởng mục tiêu | Tài khoản quản trị bị chiếm đoạt. |
| Hậu quả (consequence) | Tác động nếu sự kiện xảy ra | Dữ liệu bị truy cập trái phép, dịch vụ bị gián đoạn. |
| Điểm yếu/vấn đề (issue) | Thiếu sót hoặc điều kiện bất lợi đang tồn tại | Tài khoản quản trị hiện chưa bật MFA. |
| Sự cố (incident) | Sự kiện đã xảy ra cần được xử lý | Có đăng nhập trái phép bằng tài khoản quản trị. |
| Kiểm soát (control) | Biện pháp thay đổi khả năng hoặc tác động của rủi ro | MFA, giám sát đăng nhập, quyền tối thiểu. |

Một điểm yếu đang tồn tại có thể tạo ra một hoặc nhiều rủi ro. Khi sự kiện xảy ra, tổ chức cần mở quy trình quản lý sự cố và đồng thời cập nhật hồ sơ rủi ro để đánh giá khả năng tái diễn hoặc tác động còn lại.

### Sơ đồ quan hệ

\`\`\`mermaid
flowchart TD
    A[Nguyên nhân hoặc điểm yếu] --> B[Tạo điều kiện cho sự kiện]
    C[Mối đe dọa hoặc tác nhân] --> B
    B --> D[Sự kiện rủi ro có thể xảy ra]
    D --> E[Hậu quả đối với tài sản và mục tiêu]
    F[Kiểm soát] -. giảm khả năng .-> D
    F -. giảm tác động .-> E
    D --> G{Sự kiện đã xảy ra?}
    G -->|Chưa| H[Quản lý rủi ro và theo dõi]
    G -->|Rồi| I[Quản lý sự cố, khắc phục và cập nhật rủi ro]
\`\`\`

## 8. Đánh giá và ưu tiên rủi ro vận hành

Taxonomy giúp phân loại; đánh giá rủi ro giúp xác định mức độ cần quan tâm và hành động. Phương pháp cụ thể phải theo tiêu chí tổ chức đã phê duyệt.

### 8.1. Đánh giá khả năng xảy ra

Khả năng xảy ra có thể được đánh giá định tính hoặc định lượng. Tổ chức cần xác định thang đo, khoảng thời gian và bằng chứng sử dụng. Các yếu tố có thể xem xét:

- Tần suất sự kiện tương tự đã xảy ra.
- Mức độ phơi nhiễm của tài sản và dịch vụ.
- Khả năng khai thác điểm yếu hoặc mức độ dễ mắc lỗi.
- Mức độ phổ biến của mối đe dọa.
- Năng lực và độ tin cậy của kiểm soát.
- Thay đổi gần đây trong con người, quy trình, hệ thống hoặc nhà cung cấp.

Không nên dùng số lần sự cố đã ghi nhận như đại diện duy nhất cho khả năng xảy ra. Dữ liệu có thể thiếu do tổ chức chưa phát hiện hoặc chưa có cơ chế báo cáo tốt.

### 8.2. Đánh giá tác động

Tác động cần xem xét trên nhiều chiều, chẳng hạn tài chính, hoạt động, khách hàng, pháp lý, danh tiếng, dữ liệu và an toàn con người. Có thể đánh giá theo hậu quả lớn nhất hợp lý, theo nhiều chiều riêng hoặc theo phương pháp tổng hợp được phê duyệt.

Ví dụ, một sự cố làm lộ dữ liệu của 200 khách hàng có thể có chi phí xử lý trực tiếp không lớn nhưng tác động quyền riêng tư và nghĩa vụ thông báo đáng kể. Không nên chỉ dùng tổn thất tài chính để xếp mức.

### 8.3. Rủi ro vốn có và rủi ro còn lại

**Rủi ro vốn có (inherent risk)** là mức rủi ro trước khi xét đến hiệu lực của các kiểm soát cụ thể. **Rủi ro còn lại (residual risk)** là mức rủi ro sau khi xét đến kiểm soát đang có và hiệu lực thực tế của chúng.

Không nên giảm điểm rủi ro chỉ vì một kiểm soát đã được ghi trong chính sách. Cần có bằng chứng cho thấy kiểm soát được thiết kế phù hợp và vận hành đúng. Nếu kiểm soát chưa được kiểm tra, cần ghi nhận độ không chắc chắn hoặc dùng cách đánh giá thận trọng theo phương pháp của tổ chức.

### 8.4. Ma trận khả năng và tác động

Ví dụ minh họa ma trận 5 × 5:

| Khả năng \\ Tác động | 1 - Không đáng kể | 2 - Nhỏ | 3 - Trung bình | 4 - Lớn | 5 - Nghiêm trọng |
| --- | --- | --- | --- | --- | --- |
| 5 - Rất thường xuyên | Trung bình | Cao | Cao | Rất cao | Rất cao |
| 4 - Có khả năng cao | Thấp | Trung bình | Cao | Rất cao | Rất cao |
| 3 - Có thể xảy ra | Thấp | Trung bình | Cao | Cao | Rất cao |
| 2 - Ít khả năng | Thấp | Thấp | Trung bình | Cao | Cao |
| 1 - Hiếm | Thấp | Thấp | Trung bình | Trung bình | Cao |

Ma trận chỉ là ví dụ, không phải chuẩn chung. Tổ chức cần định nghĩa rõ mỗi mức và quy tắc xếp loại, bao gồm cách xử lý tác động rất lớn dù khả năng thấp. Với rủi ro có hậu quả nghiêm trọng, không nên để điểm trung bình che khuất kịch bản cần báo cáo.

### 8.5. Ví dụ đánh giá một rủi ro

**Tình huống:** Do quy trình thu hồi quyền khi nhân viên chuyển bộ phận không tự động nhận thông tin từ hệ thống nhân sự, tài khoản cũ có thể tiếp tục truy cập dữ liệu khách hàng ngoài nhu cầu công việc, dẫn đến truy cập trái phép và ảnh hưởng quyền riêng tư.

| Thành phần | Đánh giá minh họa |
| --- | --- |
| Nguyên nhân chính | Quy trình |
| Yếu tố góp phần | Hệ thống nhân sự và IAM chưa đồng bộ; chủ sở hữu dữ liệu chưa rà soát thường xuyên |
| Sự kiện | Tài khoản giữ quyền cũ tiếp tục truy cập dữ liệu |
| Tài sản | Hồ sơ khách hàng và hệ thống CRM |
| Tác động | Quyền riêng tư, tuân thủ, danh tiếng và chi phí xử lý |
| Rủi ro vốn có | Cao |
| Kiểm soát hiện có | Rà soát quyền theo quý, xác nhận của quản lý, nhật ký truy cập |
| Điểm yếu kiểm soát | Chưa có thông báo tự động khi thay đổi vị trí |
| Rủi ro còn lại | Trung bình đến cao cho đến khi quy trình được cải thiện và xác minh |
| Chủ sở hữu rủi ro | Quản lý dịch vụ CRM hoặc vai trò được giao |
| Hành động | Tích hợp luồng thông báo, rà soát tài khoản chuyển vị trí, xác minh quyền |

Điểm số và tên vai trò chỉ minh họa. Trong thực tế, tổ chức cần dùng thang đo, ma trận phân quyền và dữ liệu đã được phê duyệt.

## 9. Liên kết taxonomy với kiểm soát và phương án ứng phó

Phân loại đúng giúp tổ chức chọn biện pháp phù hợp với nguyên nhân và sự kiện. Một sự kiện có thể cần nhiều kiểm soát thuộc các lớp khác nhau.

| Nhóm rủi ro | Kiểm soát phòng ngừa | Kiểm soát phát hiện | Kiểm soát khắc phục |
| --- | --- | --- | --- |
| Con người | Đào tạo theo vai trò, quyền tối thiểu, xác thực mạnh | Phân tích hành vi, báo cáo email đáng ngờ, rà soát truy cập | Thu hồi quyền, đào tạo bổ sung, xử lý vi phạm và khắc phục quy trình |
| Quy trình | Chuẩn hóa, phân tách nhiệm vụ, phê duyệt | Kiểm tra mẫu, giám sát thời hạn và ngoại lệ | Sửa quy trình, bổ sung điểm kiểm soát, xác minh lại |
| Hệ thống/công nghệ | Cấu hình chuẩn, kiểm thử, dự phòng, vá lỗi | Giám sát, cảnh báo, kiểm tra tính toàn vẹn | Khôi phục, vá lỗi, quay lui và thay thế thành phần |
| Bên thứ ba | Thẩm định, hợp đồng, giới hạn quyền và yêu cầu bảo mật | Theo dõi SLA, báo cáo kiểm soát, rà soát truy cập | Kích hoạt kế hoạch liên tục, yêu cầu khắc phục hoặc chuyển nhà cung cấp |
| Vật lý/môi trường | Kiểm soát ra vào, nguồn điện và điều kiện môi trường | Cảm biến, camera phù hợp, cảnh báo thiết bị | Di chuyển, phục hồi tại địa điểm dự phòng và thay thế thiết bị |
| Dữ liệu | Phân loại, mã hóa, quyền truy cập và kiểm tra dữ liệu | DLP, nhật ký, đối chiếu và cảnh báo bất thường | Khôi phục, thu hồi chia sẻ, xử lý dữ liệu và thông báo theo nghĩa vụ |

### Bốn phương án ứng phó

- **Giảm thiểu (mitigate):** bổ sung hoặc cải thiện kiểm soát để giảm khả năng xảy ra hoặc mức tác động.
- **Tránh (avoid):** dừng, loại bỏ hoặc thay đổi hoạt động tạo ra rủi ro.
- **Chuyển giao/chia sẻ (transfer/share):** chuyển một phần tác động hoặc trách nhiệm theo hợp đồng, bảo hiểm hay thỏa thuận; tổ chức vẫn giữ trách nhiệm quản lý phù hợp.
- **Chấp nhận (accept):** người có thẩm quyền chấp nhận rủi ro còn lại trong phạm vi và thời hạn được phê duyệt.

Việc lựa chọn cần xem xét chi phí, lợi ích, khả năng thực hiện, phụ thuộc và rủi ro mới phát sinh. Nếu rủi ro còn lại vượt khẩu vị, cần chuyển cấp thay vì mặc nhiên chấp nhận.

## 10. Chỉ số và dữ liệu để theo dõi rủi ro vận hành

Taxonomy giúp tổng hợp dữ liệu sự cố và rủi ro. Một số chỉ số tham khảo:

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
| --- | --- | --- |
| Con người | Số sự cố do gửi nhầm dữ liệu; tỷ lệ nhân viên hoàn thành đào tạo; tỷ lệ báo cáo phishing | Theo dõi hành vi và năng lực nhận diện |
| Quy trình | Tỷ lệ thay đổi trọng yếu có phê duyệt và kiểm thử; số ngoại lệ quá hạn | Phát hiện quy trình yếu hoặc bị bỏ qua |
| Hệ thống | Thời gian gián đoạn; số lỗi nghiêm trọng; tỷ lệ lỗ hổng quá hạn | Theo dõi độ tin cậy và mức phơi nhiễm công nghệ |
| Dữ liệu | Số sự cố mất/lộ/sai dữ liệu; tỷ lệ tập dữ liệu nhạy cảm có chủ sở hữu | Theo dõi bảo vệ và quản trị dữ liệu |
| Nhà cung cấp | Số sự cố dịch vụ; tỷ lệ nhà cung cấp trọng yếu được đánh giá đúng kỳ | Theo dõi phụ thuộc bên thứ ba |
| Phục hồi | Tỷ lệ kiểm thử đạt RTO/RPO; số bản sao lưu không kiểm thử | Đánh giá khả năng phục hồi thực tế |
| Quản trị | Tỷ lệ rủi ro trọng yếu có owner và kế hoạch; số quyết định chấp nhận hết hạn | Theo dõi trách nhiệm và rủi ro còn lại |

Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, mẫu số, chủ sở hữu, tần suất, mục tiêu và ngưỡng cảnh báo. Cần kết hợp chỉ số dẫn dắt với chỉ số kết quả. Ví dụ, tỷ lệ thay đổi được kiểm thử là chỉ số về quy trình; số sự cố phát sinh sau thay đổi là chỉ số kết quả.

Không nên dùng số lượng sự cố đơn lẻ để kết luận tổ chức an toàn hơn hoặc kém hơn. Số sự cố được ghi nhận tăng có thể do mức rủi ro tăng, nhưng cũng có thể do cơ chế phát hiện và báo cáo được cải thiện. Cần phân tích cùng phạm vi tài sản, mức độ nghiêm trọng, thời gian phát hiện, tổn thất và nguyên nhân gốc.

### Phân tích sự cố và tổn thất

Khi có sự cố vận hành, hồ sơ nên lưu:

- Ngày giờ, hệ thống, dịch vụ và phạm vi bị ảnh hưởng.
- Nhóm nguyên nhân, nhóm sự kiện và các yếu tố góp phần.
- Tài sản và mục tiêu bị ảnh hưởng.
- Thời gian gián đoạn, số người hoặc hồ sơ bị ảnh hưởng.
- Tổn thất trực tiếp và chi phí xử lý nếu có thể xác định.
- Kiểm soát đã hoạt động, thất bại hoặc chưa tồn tại.
- Nguyên nhân gốc và hành động khắc phục.
- Người chịu trách nhiệm và thời hạn.

Thông tin sự cố cần được phân loại và bảo vệ theo chính sách. Phân tích nguyên nhân nên tập trung vào điều kiện hệ thống và quy trình tạo ra sự kiện, không chỉ quy trách nhiệm cho cá nhân thao tác cuối cùng.

## 11. Quy trình sử dụng taxonomy trong quản lý rủi ro

Một quy trình thực hành có thể gồm:

1. **Xác định bối cảnh:** làm rõ mục tiêu, dịch vụ, tài sản, quy trình và bên liên quan.
2. **Mô tả tình huống:** viết rủi ro theo cấu trúc nguyên nhân – sự kiện – tác động.
3. **Chọn nhóm nguyên nhân:** con người, quy trình, hệ thống/công nghệ hoặc sự kiện bên ngoài; ghi các yếu tố góp phần.
4. **Chọn nhóm sự kiện:** xác định dạng thất bại hoặc hành vi có thể xảy ra.
5. **Liên kết tài sản và quy trình:** ghi hệ thống, dữ liệu, dịch vụ và phụ thuộc liên quan.
6. **Phân loại hậu quả:** xem xét tác động tài chính, hoạt động, khách hàng, pháp lý, danh tiếng, dữ liệu và an toàn.
7. **Đánh giá rủi ro:** sử dụng phương pháp và thang đo được phê duyệt.
8. **Ghi kiểm soát và chủ sở hữu:** xác định ai chịu trách nhiệm và bằng chứng hiện có.
9. **Chọn phương án ứng phó:** giảm thiểu, tránh, chuyển giao/chia sẻ hoặc chấp nhận.
10. **Theo dõi rủi ro còn lại:** cập nhật trạng thái, chỉ số, thời hạn và điều kiện báo cáo.
11. **Rà soát taxonomy:** điều chỉnh khi xuất hiện nhóm rủi ro mới hoặc các nhóm hiện tại không còn phù hợp.

Taxonomy cần đủ ổn định để so sánh theo thời gian nhưng đủ linh hoạt để phản ánh công nghệ, mô hình hoạt động và mối đe dọa mới. Mọi thay đổi danh mục nên được quản lý phiên bản và có hướng dẫn ánh xạ dữ liệu cũ sang danh mục mới.

## 12. Tình huống thực tế: phân loại rủi ro từ một sự cố phishing

Một nhân viên phòng tài chính nhận email giả mạo nhà cung cấp, yêu cầu cập nhật tài khoản nhận thanh toán. Nhân viên mở liên kết, nhập thông tin đăng nhập và phê duyệt một yêu cầu chuyển tiền bất thường. Hệ thống phát hiện giao dịch sau khi lệnh đã được gửi.

**Bước 1 — Ghi nhận sự kiện.** Đây là sự cố đã xảy ra, cần được quản lý theo quy trình ứng phó sự cố và quy trình xử lý gian lận. Tổ chức ghi thời gian, tài khoản, giao dịch, dữ liệu và hệ thống bị ảnh hưởng.

**Bước 2 — Mô tả rủi ro liên quan.** Do quy trình xác minh thay đổi thông tin tài khoản nhà cung cấp chưa yêu cầu xác nhận qua kênh độc lập, kẻ gian có thể giả mạo yêu cầu thay đổi thông tin thanh toán, dẫn đến chuyển tiền sai người nhận và tổn thất tài chính.

**Bước 3 — Phân loại theo nguyên nhân.** Nhóm nguyên nhân chính là quy trình; yếu tố góp phần gồm con người và hệ thống xác thực. Nhóm sự kiện là gian lận từ bên ngoài kết hợp chiếm đoạt thông tin xác thực. Tài sản liên quan gồm tài khoản email, hệ thống thanh toán và hồ sơ nhà cung cấp.

**Bước 4 — Phân loại tác động.** Tác động gồm tài chính, hoạt động, dữ liệu và danh tiếng. Nếu thông tin cá nhân hoặc dữ liệu xác thực bị truy cập, cần đánh giá thêm nghĩa vụ liên quan.

**Bước 5 — Đánh giá và xử lý sự cố.** Nhóm ứng phó khóa tài khoản bị ảnh hưởng, thu hồi phiên đăng nhập, liên hệ ngân hàng và nhà cung cấp, bảo toàn bằng chứng và xác định giao dịch có thể thu hồi hay không.

**Bước 6 — Đánh giá rủi ro vận hành.** Chủ sở hữu quy trình đánh giá khả năng tái diễn, phạm vi giao dịch, kiểm soát hiện có và rủi ro còn lại. Sự cố được liên kết với hồ sơ rủi ro để theo dõi cải tiến.

**Bước 7 — Chọn kiểm soát.** Tổ chức bổ sung xác minh thay đổi thông tin nhà cung cấp qua số liên hệ đã đăng ký, phân tách người tạo và người duyệt giao dịch, cảnh báo thay đổi tài khoản, đào tạo phishing và xác thực mạnh.

**Bước 8 — Theo dõi hiệu lực.** Tổ chức kiểm tra mẫu thay đổi thông tin thanh toán, rà soát quyền, theo dõi cảnh báo và diễn tập tình huống. Hành động chỉ được đóng khi kiểm soát mới có bằng chứng hoạt động.

Tình huống này cho thấy một sự kiện có thể có nhiều nhãn phân loại. Nếu chỉ ghi “lỗi người dùng”, tổ chức có thể bỏ qua điểm yếu của quy trình xác minh và kiểm soát giao dịch. Taxonomy nhiều chiều giúp tìm nguyên nhân có thể xử lý ở cấp hệ thống.

## 13. Quản trị và duy trì taxonomy

Taxonomy cần có chủ sở hữu và quy tắc sử dụng. Nếu mỗi đơn vị tự thêm nhóm hoặc thay đổi định nghĩa, dữ liệu tổng hợp sẽ mất tính so sánh.

### 13.1. Chủ sở hữu và quản trị thay đổi

Một mô hình trách nhiệm có thể gồm:

| Vai trò | Trách nhiệm |
| --- | --- |
| Chức năng quản lý rủi ro/GRC | Quản lý taxonomy, định nghĩa, hướng dẫn, phiên bản và báo cáo tổng hợp |
| CISO/an toàn thông tin | Bảo đảm nhóm rủi ro an toàn thông tin được mô tả phù hợp và liên kết với kiểm soát |
| Chủ sở hữu quy trình/tài sản | Áp dụng phân loại cho rủi ro trong phạm vi và phản hồi nhóm chưa phù hợp |
| Chủ sở hữu rủi ro | Xác nhận mô tả, nhóm chính, yếu tố góp phần và trạng thái |
| Phân tích dữ liệu hoặc quản trị dữ liệu | Bảo đảm dữ liệu phân loại có chất lượng, nhất quán và truy xuất |
| Kiểm toán nội bộ | Đánh giá độc lập cách taxonomy được quản trị và áp dụng |

Đề xuất thêm, sửa hoặc loại bỏ một nhóm cần nêu lý do, ví dụ thực tế, tác động đến báo cáo và cách ánh xạ hồ sơ hiện có. Thay đổi được phê duyệt theo thẩm quyền và thông báo cho người sử dụng.

### 13.2. Tiêu chí cho một taxonomy tốt

- **Đầy đủ:** bao phủ các nguồn và loại sự kiện quan trọng đối với tổ chức.
- **Không chồng lấn quá mức:** có quy tắc chọn nhóm chính và cho phép nhãn phụ khi cần.
- **Có phân cấp:** nhóm lớn và nhóm con được tổ chức nhất quán.
- **Dễ hiểu:** tên, định nghĩa và ví dụ đủ rõ để các đơn vị chọn giống nhau.
- **Có thể mở rộng:** thêm nhóm mới mà không phá vỡ cấu trúc hiện tại.
- **Ổn định:** định nghĩa thay đổi có kiểm soát để dữ liệu theo thời gian có thể so sánh.
- **Có thể hành động:** nhóm phân loại hỗ trợ xác định chủ sở hữu, kiểm soát và báo cáo.

### 13.3. Xử lý trường hợp thuộc nhiều nhóm

Một rủi ro có thể liên quan đến nhiều nhóm. Tổ chức có thể quy định:

1. Chọn một nhóm nguyên nhân chính dựa trên yếu tố có đóng góp lớn nhất hoặc là trọng tâm xử lý.
2. Ghi các nguyên nhân góp phần ở trường riêng.
3. Gắn loại sự kiện và hậu quả theo các chiều khác.
4. Ghi rõ cơ sở phân loại nếu có tranh luận.
5. Cho phép chức năng quản lý rủi ro rà soát các trường hợp phức tạp.

Không nên sao chép một rủi ro thành nhiều bản ghi chỉ để gắn nhiều nhóm, vì có thể làm tăng số lượng giả tạo và khó xác định mức rủi ro tổng thể. Nếu một tình huống chứa nhiều kịch bản độc lập với chủ sở hữu hoặc kiểm soát khác nhau, có thể tách thành các rủi ro riêng và liên kết bằng mã sự kiện hoặc dịch vụ.

## 14. Bằng chứng phục vụ quản trị và kiểm toán

Tổ chức nên duy trì bằng chứng cho thấy taxonomy được định nghĩa, áp dụng và sử dụng trong quyết định:

- Tài liệu taxonomy có phiên bản, định nghĩa, phân cấp và ví dụ.
- Quy tắc phân loại nhóm chính, nhãn phụ và xử lý trường hợp chồng lấn.
- Sổ đăng ký rủi ro có trường phân loại, chủ sở hữu, tài sản, kiểm soát và rủi ro còn lại.
- Hồ sơ sự cố và tổn thất được phân loại theo cùng phương pháp.
- Hướng dẫn và bằng chứng đào tạo người dùng taxonomy.
- Hồ sơ đề xuất, phê duyệt và lịch sử thay đổi taxonomy.
- Báo cáo xu hướng theo nhóm, đơn vị, tài sản và loại tác động.
- Hồ sơ rà soát chất lượng dữ liệu và xử lý bản ghi phân loại sai.
- Biên bản quyết định ưu tiên và kế hoạch xử lý dựa trên kết quả phân tích.

Người đánh giá cần có khả năng truy xuất từ báo cáo tổng hợp đến bản ghi gốc, hiểu định nghĩa nhóm và kiểm tra cách phân loại được áp dụng. Khi taxonomy thay đổi, cần giữ lịch sử và quy tắc ánh xạ để giải thích biến động báo cáo giữa các kỳ.

## 15. Những sai lầm thường gặp

- **Chỉ phân loại theo công nghệ.** Rủi ro vận hành còn xuất phát từ con người, quy trình, nhà cung cấp và môi trường vật lý.
- **Trộn nguyên nhân, sự kiện và hậu quả.** Điều này làm khó phân tích nguyên nhân gốc và chọn kiểm soát.
- **Tạo quá nhiều nhóm nhỏ.** Người dùng khó lựa chọn và dữ liệu trở nên phân mảnh.
- **Nhóm quá rộng hoặc thiếu định nghĩa.** Các đơn vị có thể xếp tình huống khác nhau vào cùng một nhãn mà không có ý nghĩa phân tích.
- **Bắt buộc mỗi rủi ro chỉ có một nhãn tổng thể.** Một tình huống có thể có nhiều nguyên nhân và hậu quả; cần taxonomy nhiều chiều.
- **Đếm sự cố như rủi ro.** Sự cố là sự kiện đã xảy ra; cần hồ sơ sự cố và hồ sơ rủi ro liên quan được liên kết.
- **Đánh giá chỉ dựa vào số sự cố đã ghi nhận.** Dữ liệu thiếu hoặc khả năng phát hiện yếu có thể làm mức rủi ro bị đánh giá thấp.
- **Giảm điểm vì kiểm soát tồn tại trên giấy.** Cần đánh giá thiết kế và hiệu lực vận hành bằng bằng chứng.
- **Không có chủ sở hữu cho rủi ro.** Phân loại mà không giao trách nhiệm sẽ không tạo ra hành động.
- **Không quản lý phiên bản taxonomy.** Định nghĩa thay đổi âm thầm khiến xu hướng không còn so sánh được.
- **Chỉ báo cáo điểm trung bình.** Rủi ro có tác động nghiêm trọng có thể bị che khuất trong tổng hợp.

## 16. Tự kiểm tra taxonomy operational risk

Khi đánh giá cách tổ chức phân loại rủi ro vận hành, hãy tự hỏi:

1. Taxonomy có bao phủ con người, quy trình, hệ thống và sự kiện bên ngoài không?
2. Có phân biệt nguyên nhân, mối đe dọa, sự kiện, vấn đề, sự cố và hậu quả không?
3. Mỗi rủi ro có được mô tả theo cấu trúc nguyên nhân – sự kiện – tác động không?
4. Rủi ro có liên kết với tài sản, quy trình, dịch vụ và phụ thuộc không?
5. Có quy tắc chọn nhóm chính, ghi yếu tố góp phần và xử lý trường hợp nhiều nhóm không?
6. Định nghĩa và ví dụ có đủ rõ để các đơn vị phân loại nhất quán không?
7. Rủi ro vốn có, kiểm soát hiện có và rủi ro còn lại có được ghi riêng không?
8. Có chủ sở hữu, phương án ứng phó, thời hạn và chỉ số theo dõi không?
9. Dữ liệu sự cố và tổn thất có thể liên kết với sổ đăng ký rủi ro không?
10. Taxonomy có chủ sở hữu, quản lý phiên bản và cơ chế cập nhật không?
11. Báo cáo có thể truy ngược đến hồ sơ và bằng chứng nguồn không?

Nếu một câu trả lời chưa rõ, hãy xác định định nghĩa, dữ liệu hoặc trách nhiệm còn thiếu và bổ sung theo cơ chế quản trị taxonomy.

## Kết luận

Operational risk bao gồm nguy cơ tổn thất do con người, quy trình, hệ thống hoặc sự kiện bên ngoài. Trong an toàn thông tin, các rủi ro này có thể ảnh hưởng đến dữ liệu, dịch vụ, khách hàng, nghĩa vụ và khả năng phục hồi. Taxonomy giúp tổ chức phân loại nhất quán theo nguyên nhân, sự kiện, tài sản, quy trình và hậu quả, từ đó nhận diện điểm mù, tổng hợp xu hướng và giao trách nhiệm.

Để taxonomy có giá trị, tổ chức cần mô tả rủi ro theo cấu trúc nguyên nhân – sự kiện – tác động, phân biệt rủi ro với vấn đề và sự cố, đánh giá rủi ro vốn có và rủi ro còn lại dựa trên bằng chứng, rồi liên kết kết quả với kiểm soát, chủ sở hữu và phương án ứng phó. Khi danh mục được quản trị và cập nhật có kiểm soát, các quyết định về rủi ro vận hành có thể được giải thích, theo dõi và kiểm toán một cách nhất quán.
