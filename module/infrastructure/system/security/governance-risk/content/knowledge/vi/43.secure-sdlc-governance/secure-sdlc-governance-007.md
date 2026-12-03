# Vulnerability exception

Vulnerability exception (ngoại lệ xử lý lỗ hổng) là quyết định có kiểm soát cho phép một tài sản, thành phần phần mềm hoặc phiên bản sản phẩm tạm thời chưa đáp ứng yêu cầu khắc phục lỗ hổng theo chính sách, tiêu chuẩn hoặc thời hạn xử lý đã đặt ra. Ngoại lệ có thể cần thiết khi bản vá chưa sẵn sàng, việc cập nhật có nguy cơ làm gián đoạn dịch vụ, nhà cung cấp chưa cung cấp bản sửa, hoặc tổ chức cần thêm thời gian để kiểm thử và triển khai phương án thay thế. Ngoại lệ chỉ có giá trị khi phạm vi, lý do, rủi ro, biện pháp bù trừ, người phê duyệt và ngày hết hạn được xác định rõ.

Trong Secure SDLC governance, quản lý ngoại lệ lỗ hổng giúp đội phát triển, vận hành, an toàn thông tin và chủ sở hữu nghiệp vụ xử lý xung đột giữa yêu cầu khắc phục và tính liên tục của sản phẩm. Ngoại lệ cần được xem xét xuyên suốt vòng đời phát triển: từ thư viện bên thứ ba trong quá trình build, container image, mã nguồn, môi trường kiểm thử, release candidate đến dịch vụ production. Một ngoại lệ không làm lỗ hổng biến mất, không tự động chứng minh rủi ro đã được chấp nhận hợp lệ và không thay thế kế hoạch khắc phục. Nó là quyết định tạm thời có giới hạn, cần được giám sát và kết thúc bằng việc khắc phục, thay thế, thu hẹp phạm vi hoặc một quyết định governance mới.

## 1. Vulnerability exception là gì?

Vulnerability exception là hồ sơ ghi nhận lý do một lỗ hổng chưa thể được xử lý theo yêu cầu thông thường, cùng với đánh giá rủi ro và các điều kiện cho phép tiếp tục vận hành trong một khoảng thời gian nhất định. Ngoại lệ có thể áp dụng cho một lỗ hổng cụ thể trên một tài sản, một phiên bản phần mềm, một thành phần phụ thuộc hoặc một nhóm tài sản có cùng đặc điểm.

Ví dụ, công cụ quét phát hiện một thư viện có lỗ hổng nghiêm trọng trong ứng dụng đang phục vụ khách hàng. Bản cập nhật đã có nhưng thay đổi giao diện lập trình có thể ảnh hưởng đến chức năng thanh toán. Nhóm phát triển cần thời gian kiểm thử tương thích. Tổ chức có thể xem xét ngoại lệ ngắn hạn nếu đánh giá được phạm vi thực tế, đường phơi nhiễm, khả năng khai thác, tác động, biện pháp bù trừ và phương án cập nhật có mốc cụ thể.

Ngoại lệ không nên được cấp chỉ vì nhóm chưa có thời gian, backlog đang lớn hoặc việc vá lỗi gây bất tiện. Người đề nghị phải chứng minh vì sao không thể khắc phục đúng hạn, đã xem xét phương án thay thế nào và rủi ro trong thời gian chờ sẽ được quản lý ra sao.

### 1.1. Phân biệt exception với false positive, accepted risk và remediation

| Khái niệm | Ý nghĩa | Cách xử lý |
|---|---|---|
| Vulnerability finding | Phát hiện có dấu hiệu điểm yếu cần xác minh | Xác nhận tài sản, phiên bản, khả năng ảnh hưởng và mức độ liên quan |
| False positive | Phát hiện không phản ánh lỗ hổng thực tế trong phạm vi đã kiểm tra | Ghi bằng chứng kỹ thuật, người xác minh và lý do đóng hoặc loại khỏi phạm vi |
| Not affected / not applicable | Thành phần hoặc phiên bản không bị ảnh hưởng theo điều kiện cụ thể | Ghi phiên bản, cấu hình, dependency và căn cứ xác minh |
| Vulnerability exception | Cho phép tạm thời chưa khắc phục theo điều kiện và thời hạn được duyệt | Đánh giá risk, áp dụng compensating controls, theo dõi và hết hạn |
| Risk acceptance | Quyết định của cấp có thẩm quyền chấp nhận residual risk trong phạm vi xác định | Ghi người quyết định, lý do, thời hạn, điều kiện và ngày rà soát |
| Remediation | Hành động loại bỏ hoặc giảm điểm yếu | Vá, nâng cấp, cấu hình lại, thay thế hoặc loại bỏ thành phần |
| Mitigation | Biện pháp làm giảm khả năng khai thác hoặc tác động trong khi lỗ hổng còn tồn tại | Giới hạn truy cập, vô hiệu hóa chức năng, phân đoạn hoặc giám sát tăng cường |

False positive là kết luận kỹ thuật về độ chính xác của phát hiện. Vulnerability exception là quyết định quản trị khi lỗ hổng có liên quan nhưng chưa được khắc phục. Risk acceptance là quyết định chấp nhận phần rủi ro còn lại theo thẩm quyền. Các khái niệm này không thể dùng thay cho nhau.

### 1.2. Ngoại lệ không phải là đóng lỗ hổng

Khi ngoại lệ được phê duyệt, finding vẫn cần được theo dõi ở trạng thái phù hợp, chẳng hạn “exception approved” hoặc “temporarily accepted”. Không nên đổi trạng thái thành “fixed” hoặc xóa khỏi báo cáo lỗ hổng. Chỉ đóng remediation khi có bằng chứng xác minh lỗ hổng đã được xử lý hoặc thành phần bị ảnh hưởng đã được loại bỏ khỏi phạm vi.

## 2. Vì sao Secure SDLC cần quy trình ngoại lệ?

Trong phát triển và vận hành phần mềm, lỗ hổng có thể xuất hiện ở mã nguồn, thư viện, image, hệ điều hành, cấu hình, API, pipeline, công cụ build hoặc dịch vụ bên thứ ba. Tổ chức cần xử lý nhanh, nhưng việc triển khai bản sửa không kiểm thử có thể tạo lỗi chức năng, mất dữ liệu hoặc gián đoạn dịch vụ. Quy trình ngoại lệ giúp đưa ra quyết định minh bạch khi hai mục tiêu này xung đột.

- Bảo đảm lỗ hổng không bị bỏ qua hoặc che giấu trong backlog.
- Buộc đơn vị xác định phạm vi và mức rủi ro thực tế.
- Đặt điều kiện kiểm soát tạm thời trong thời gian chờ khắc phục.
- Phân định người đề nghị, người đánh giá và người có thẩm quyền chấp nhận.
- Bảo vệ release gate bằng một quy trình quyết định có thể truy xuất.
- Giữ kế hoạch remediation, owner và deadline sau khi ngoại lệ được duyệt.
- Cảnh báo trước ngày hết hạn và chuyển cấp khi điều kiện không còn đúng.
- Cung cấp bằng chứng cho lãnh đạo, khách hàng, kiểm toán và hoạt động assurance.

Quy trình này đặc biệt quan trọng khi sản phẩm có nhiều nhóm phát triển, dependency bên ngoài, nhiều môi trường triển khai hoặc yêu cầu bảo mật khác nhau theo khách hàng. Một quyết định ngoại lệ cần được áp dụng nhất quán, không phụ thuộc vào việc nhóm nào phát hiện hoặc ai đang quản lý release.

## 3. Phạm vi áp dụng trong vòng đời phần mềm

Vulnerability exception có thể phát sinh ở nhiều giai đoạn của Secure SDLC. Cần xác định giai đoạn, môi trường và đối tượng áp dụng vì rủi ro của cùng một lỗ hổng có thể khác nhau giữa build/test và production.

| Giai đoạn | Ví dụ phát hiện | Nội dung cần xem xét |
|---|---|---|
| Requirements / design | Thành phần hoặc kiến trúc có điểm yếu đã biết | Có thể thay đổi thiết kế trước khi phát triển không? |
| Coding | Static analysis phát hiện lỗi trong mã nguồn | Có thể sửa trước khi merge không? Có ảnh hưởng đến luồng xử lý khác không? |
| Dependency management | Thư viện trực tiếp hoặc gián tiếp có advisory | Phiên bản có thực sự được sử dụng? Có bản vá hoặc phiên bản thay thế không? |
| Build / CI | Image hoặc artifact chứa package có lỗ hổng | Có thể chặn pipeline, loại package hoặc tạo artifact mới không? |
| Test / staging | Dynamic test phát hiện lỗ hổng | Có thể khắc phục và kiểm thử lại trước release không? |
| Release approval | Lỗ hổng chưa đạt ngưỡng release policy | Có điều kiện release, phạm vi giới hạn hoặc quyết định cấp cao không? |
| Production | Lỗ hổng mới được công bố hoặc phát hiện sau triển khai | Phơi nhiễm hiện tại, khả năng khai thác, mitigation và thời hạn xử lý |
| Maintenance / end of life | Thành phần không còn được hỗ trợ | Nâng cấp, thay thế, cô lập hoặc chấp nhận rủi ro có thời hạn |

### 3.1. Môi trường phát triển và kiểm thử

Môi trường không production vẫn có thể chứa dữ liệu thật, secret, thông tin xác thực hoặc kết nối tới hệ thống production. Không nên mặc định rủi ro thấp chỉ vì môi trường được gắn nhãn development hoặc staging. Cần xác minh dữ liệu, quyền truy cập, network path và khả năng artifact được chuyển sang production.

### 3.2. Thành phần bên thứ ba và open source

Lỗ hổng có thể nằm trong dependency trực tiếp, dependency bắc cầu, base image, package hệ điều hành hoặc dịch vụ do nhà cung cấp quản lý. Hồ sơ ngoại lệ cần ghi component, version, nguồn advisory, dependency path, sản phẩm bị ảnh hưởng và cách xác định các bản build đang sử dụng thành phần đó.

### 3.3. Firmware, thiết bị và sản phẩm khó cập nhật

Với firmware, thiết bị IoT/OT hoặc sản phẩm triển khai tại khách hàng, việc cập nhật có thể cần cửa sổ bảo trì, kiểm thử tương thích và phối hợp với nhà cung cấp. Ngoại lệ cần xem xét khả năng cô lập, giới hạn chức năng, kiểm soát truy cập vật lý và kế hoạch thay thế. Không nên dùng cùng một thời hạn mặc định cho mọi loại sản phẩm.

## 4. Khi nào có thể xem xét ngoại lệ?

Ngoại lệ chỉ nên được xem xét khi có lý do cụ thể, có thể kiểm chứng và tổ chức đã đánh giá các lựa chọn khắc phục hợp lý. Một số tình huống có thể gồm:

- Bản vá chưa được nhà cung cấp phát hành hoặc chưa có phiên bản ổn định.
- Bản vá có nguy cơ gây mất tương thích hoặc ảnh hưởng chức năng trọng yếu, cần thời gian kiểm thử có căn cứ.
- Thành phần cũ không còn được hỗ trợ và cần kế hoạch thay thế theo dự án.
- Hệ thống cần cửa sổ bảo trì đã được phê duyệt để triển khai thay đổi.
- Việc nâng cấp phụ thuộc vào một thành phần khác hoặc nhà cung cấp bên ngoài.
- Có giới hạn kỹ thuật được chứng minh khiến bản sửa chưa thể áp dụng ngay.
- Lỗ hổng chỉ ảnh hưởng trong điều kiện cụ thể và tổ chức có thể chứng minh điều kiện khai thác không hiện diện trong phạm vi hiện tại, đồng thời duy trì kiểm soát phù hợp.

Các lý do trên chỉ tạo cơ sở để thẩm định, không tự động bảo đảm ngoại lệ được duyệt. Người đề nghị cần đưa ra bằng chứng về giới hạn, thời gian cần thiết, phương án thay thế và cách giảm rủi ro.

### 4.1. Những lý do không đủ căn cứ

- “Chưa có người xử lý” mà không có phân công hoặc kế hoạch nguồn lực.
- “Không có sự cố nào xảy ra” được dùng làm bằng chứng duy nhất rằng lỗ hổng không nguy hiểm.
- “Công cụ quét báo nhiều lỗi” nên nhóm muốn bỏ qua một số finding mà không xác minh.
- “Không thể cập nhật” nhưng không cung cấp phiên bản, dependency, kiểm thử hoặc xác nhận của nhà cung cấp.
- “Release đã gần đến hạn” nhưng không có đánh giá tác động và thẩm quyền quyết định.
- “Khách hàng chưa yêu cầu” trong khi chính sách hoặc nghĩa vụ áp dụng vẫn yêu cầu khắc phục.
- “Lỗ hổng đã tồn tại lâu” được dùng để hợp thức hóa việc tiếp tục trì hoãn.
- “Đã tạo ticket” nhưng không có người chịu trách nhiệm, deadline hoặc biện pháp tạm thời.

### 4.2. Khi nào phải từ chối ngoại lệ?

Tổ chức cần từ chối hoặc chuyển cấp theo quy trình nếu lỗ hổng có nguy cơ khai thác đang diễn ra, có bằng chứng bị xâm phạm, tác động vượt risk appetite, vi phạm nghĩa vụ bắt buộc, không có biện pháp bù trừ khả thi hoặc không thể xác định phạm vi. Trường hợp không đủ thông tin cũng không nên được xem là mặc nhiên an toàn; cần giữ release gate hoặc áp dụng quyết định khẩn cấp theo chính sách đã phê duyệt.

## 5. Xác minh lỗ hổng trước khi lập exception

Trước khi yêu cầu ngoại lệ, nhóm kỹ thuật cần xác minh phát hiện để tránh tạo exception cho finding không liên quan hoặc thiếu dữ liệu.

Thông tin cần kiểm tra:

- Finding ID, nguồn phát hiện và ngày phát hiện.
- CVE hoặc mã advisory nếu có, tên package và phiên bản bị ảnh hưởng.
- Dependency trực tiếp hay bắc cầu, đường phụ thuộc và phiên bản thực tế trong artifact.
- Sản phẩm, repository, branch, build, image digest và môi trường bị ảnh hưởng.
- Chức năng hoặc module có thực sự nạp hay sử dụng thành phần bị ảnh hưởng không.
- Điều kiện khai thác và yêu cầu quyền truy cập.
- Bản vá, phiên bản an toàn hoặc workaround do nhà cung cấp công bố.
- Kết quả kiểm thử và lý do chưa thể triển khai bản sửa.
- Các tài sản hoặc release khác có cùng dependency.

### 5.1. Xác minh khả năng bị ảnh hưởng

Không nên chỉ dựa vào tên package hoặc một điểm số scanner. Cần xác minh phiên bản, cách đóng gói, cấu hình, chức năng được sử dụng và điều kiện ảnh hưởng. Nếu kết luận “not affected”, lưu bằng chứng kỹ thuật, phạm vi và người xác minh. Nếu lỗ hổng thực sự áp dụng nhưng chưa khắc phục được, mới chuyển sang quy trình exception.

### 5.2. Sử dụng CVSS và thông tin threat đúng cách

CVSS giúp mô tả mức độ nghiêm trọng kỹ thuật theo một bộ tiêu chí, nhưng không thay thế đánh giá rủi ro của sản phẩm. Cần xem thêm khả năng khai thác thực tế, exploit maturity, mức độ phơi nhiễm, tài sản, dữ liệu, quyền truy cập, biện pháp hiện có và tác động nghiệp vụ. Cảnh báo từ nhà cung cấp, threat intelligence hoặc bằng chứng khai thác đang diễn ra có thể làm thay đổi ưu tiên và quyết định ngoại lệ.

### 5.3. Xác định chính xác phạm vi

Một exception không nên áp dụng chung cho mọi sản phẩm chỉ vì chúng dùng cùng package. Cần liệt kê từng sản phẩm, version, image digest hoặc nhóm tài sản được bao phủ, cùng tiêu chí xác định thành viên của nhóm. Khi không thể lập danh sách đầy đủ, cần nêu cách kiểm kê và giới hạn của phạm vi.

## 6. Đánh giá rủi ro của lỗ hổng

Đánh giá rủi ro cần xác định điều gì có thể xảy ra trong khoảng thời gian lỗ hổng chưa được xử lý. Không nên lấy CVSS làm risk rating duy nhất hoặc mặc định một điểm số thấp có thể được miễn trừ.

### 6.1. Các yếu tố likelihood

- Có exploit công khai hoặc bằng chứng khai thác thực tế không?
- Lỗ hổng có thể bị khai thác từ Internet, mạng nội bộ hay chỉ qua quyền truy cập đặc biệt?
- Điều kiện khai thác có hiện diện trong cấu hình và chức năng đang sử dụng không?
- Có yêu cầu xác thực, tương tác người dùng hoặc quyền cao trước đó không?
- Thành phần có đang chạy trong production và có thể truy cập từ đường dẫn liên quan không?
- Có threat actor hoặc hoạt động tấn công nhắm vào sản phẩm/ngành không?
- Biện pháp hiện có có ngăn hoặc làm khó việc khai thác không?

### 6.2. Các yếu tố impact

- Dữ liệu nào có thể bị xem, sửa, xóa hoặc tiết lộ?
- Dịch vụ hoặc chức năng nghiệp vụ nào có thể bị gián đoạn?
- Lỗ hổng có thể dẫn đến thực thi mã, leo thang quyền, truy cập trái phép hoặc từ chối dịch vụ không?
- Có ảnh hưởng tới tenant, khách hàng hoặc môi trường dùng chung không?
- Có nghĩa vụ pháp lý, hợp đồng, thông báo hoặc yêu cầu chuyên ngành liên quan không?
- Khả năng phục hồi và phạm vi lan truyền nếu thành phần bị xâm phạm ra sao?

### 6.3. Xem xét tính trọng yếu của tài sản

Một lỗ hổng trên công cụ nội bộ ít quyền có thể có mức tác động khác với cùng lỗ hổng trên gateway Internet, nền tảng định danh hoặc dịch vụ xử lý thanh toán. Cần liên kết exception với asset/service owner và phân loại dữ liệu để đánh giá impact trong bối cảnh cụ thể.

### 6.4. Inherent risk và residual risk

Inherent risk là rủi ro trước khi tính đến kiểm soát. Residual risk là phần rủi ro còn lại sau khi xem xét các biện pháp đang thực sự được triển khai và xác minh. Một biện pháp dự kiến triển khai trong tương lai không được tính như kiểm soát đã có hiệu lực. Nếu control bù trừ mới chỉ được lên kế hoạch, phải ghi rõ trạng thái và rủi ro trong khoảng thời gian trước khi triển khai.

## 7. Compensating controls và mitigation

Compensating control là biện pháp thay thế hoặc bổ sung giúp giảm khả năng khai thác hoặc tác động khi biện pháp khắc phục chính chưa thể thực hiện. Mitigation có thể là một control, một thay đổi kiến trúc hoặc một giới hạn vận hành. Biện pháp bù trừ phải xử lý đường khai thác hoặc hậu quả cụ thể của lỗ hổng.

Ví dụ các nhóm biện pháp có thể xem xét:

| Nhóm | Ví dụ | Điều cần xác minh |
|---|---|---|
| Exposure reduction | Gỡ dịch vụ khỏi Internet, giới hạn nguồn truy cập hoặc tắt chức năng bị ảnh hưởng | Quy tắc có áp dụng trên mọi đường truy cập không? |
| Access control | Yêu cầu xác thực mạnh, giảm quyền, giới hạn tài khoản quản trị | Có tài khoản dịch vụ hoặc đường truy cập thay thế không? |
| Network isolation | Phân đoạn, chặn luồng không cần thiết hoặc cô lập thành phần | Luồng nghiệp vụ hợp lệ có còn được kiểm soát không? |
| Feature restriction | Tắt module hoặc endpoint dễ bị ảnh hưởng | Chức năng đã thực sự bị vô hiệu hóa trong mọi môi trường chưa? |
| Configuration mitigation | Thay đổi cấu hình để loại bỏ điều kiện khai thác | Có được kiểm thử và quản lý thay đổi không? |
| WAF / virtual patching | Quy tắc lọc hoặc chặn mẫu yêu cầu liên quan | Có bao phủ đường khai thác và được cập nhật khi threat thay đổi không? |
| Monitoring | Tăng giám sát log, cảnh báo và hành vi bất thường | Có owner, ngưỡng, thời gian phản ứng và kiểm thử cảnh báo không? |
| Data protection | Giảm dữ liệu, phân quyền, mã hóa hoặc hạn chế truy xuất | Biện pháp có giảm đúng hậu quả của kịch bản không? |
| Operational restriction | Giới hạn người dùng, thời gian hoặc quy trình sử dụng | Có thể thực thi và kiểm tra việc tuân thủ không? |

### 7.1. Tiêu chí cho một compensating control tốt

- Gắn trực tiếp với nguyên nhân, đường khai thác hoặc hậu quả của lỗ hổng.
- Bao phủ đúng tài sản, phiên bản, môi trường và đường truy cập.
- Có owner, operator, tần suất và tiêu chí hiệu lực.
- Có thể kiểm tra bằng cấu hình, log, kiểm thử hoặc bằng chứng vận hành.
- Được duy trì trong suốt thời hạn exception.
- Có phương án khi control thất bại hoặc không còn phù hợp.
- Không tạo ra rủi ro lớn hơn ở chức năng khác.

### 7.2. Không đánh đồng giám sát với phòng ngừa

Giám sát có thể phát hiện hành vi khai thác nhưng không nhất thiết ngăn lỗ hổng bị khai thác. Nếu exception dựa vào monitoring, cần xác định khả năng phát hiện, thời gian phản ứng, người trực, khả năng cô lập và mức thiệt hại có thể xảy ra trước khi xử lý. Với lỗ hổng có tác động tức thời lớn, chỉ giám sát có thể không đủ.

### 7.3. Kiểm thử biện pháp bù trừ

Biện pháp cần được kiểm tra trên đúng môi trường và đường truy cập. Có thể dùng kiểm thử cấu hình, xác minh rule, kiểm tra quyền, thử nghiệm chức năng an toàn hoặc lấy mẫu log. Kết quả kiểm thử, giới hạn và người xác nhận cần được lưu cùng hồ sơ exception.

## 8. Điều kiện và giới hạn của exception

Ngoại lệ cần có ranh giới cụ thể để tránh mở rộng ngoài quyết định ban đầu.

### 8.1. Phạm vi

Ghi rõ sản phẩm, repository, package, version, image digest, tài sản, môi trường, tenant, vùng triển khai và khách hàng bị ảnh hưởng nếu phù hợp. Nêu rõ những đối tượng không thuộc phạm vi. Nếu có nhiều phiên bản, cần xác định phiên bản nào đang được cho phép tạm thời.

### 8.2. Mục đích và lý do

Nêu vì sao chưa thể remediation, các lựa chọn đã xem xét, bằng chứng kỹ thuật, phụ thuộc và tác động nếu triển khai bản sửa ngay. Tránh lý do chung chung hoặc chỉ dựa trên lịch phát hành.

### 8.3. Thời hạn

Ghi ngày bắt đầu hiệu lực, ngày hết hạn, ngày rà soát và mốc remediation. Thời hạn phải tương xứng với rủi ro và giới hạn trong chính sách. Không để exception vô thời hạn hoặc tự động gia hạn.

### 8.4. Điều kiện bắt buộc

Có thể yêu cầu hoàn thành control bù trừ trước khi release, giảm phạm vi tính năng, bổ sung giám sát, cung cấp bằng chứng định kỳ hoặc xử lý ngay khi có advisory mới. Điều kiện cần có người chịu trách nhiệm và tiêu chí kiểm tra.

### 8.5. Trigger thu hồi

Quyết định cần nêu điều kiện khiến exception bị thu hồi sớm, ví dụ có exploit mới, phát hiện khai thác đang diễn ra, control bù trừ thất bại, phạm vi triển khai mở rộng hoặc rủi ro vượt appetite. Khi trigger xảy ra, owner phải thông báo và thực hiện phương án đã định.

## 9. Quy trình đề nghị, thẩm định và phê duyệt

Quy trình exception cần tách người đề nghị, người đánh giá kỹ thuật, risk owner và người phê duyệt theo thẩm quyền. Nhóm phát triển không nên tự phê duyệt ngoại lệ cho chính release của mình nếu chính sách yêu cầu độc lập.

```mermaid
flowchart TD
    A[Phát hiện vulnerability] --> B[Xác minh finding và phạm vi]
    B --> C{Có thể remediation đúng hạn?}
    C -->|Có| D[Tạo remediation task và theo dõi]
    C -->|Chưa| E[Lập exception request]
    E --> F[Đánh giá risk và phương án thay thế]
    F --> G[Thiết kế compensating controls]
    G --> H[Security và risk owner thẩm định]
    H --> I{Đủ điều kiện và đúng thẩm quyền?}
    I -->|Không| J[Từ chối, giữ release gate hoặc yêu cầu xử lý]
    I -->|Có| K[Phê duyệt có thời hạn và điều kiện]
    K --> L[Triển khai control và ghi exception register]
    L --> M[Giám sát, rà soát và remediation]
    M --> N{Đã khắc phục hoặc đến hạn?}
    N -->|Đã khắc phục| O[Kiểm chứng và đóng exception]
    N -->|Đến hạn chưa khắc phục| P[Hết hạn, escalation hoặc dừng hoạt động]
    P --> Q[Quyết định mới hoặc thực hiện phương án thoát]
```

### 9.1. Bước 1 – Tạo finding và xác minh

Ghi nguồn phát hiện, package/version, tài sản, môi trường, mức độ, ngày phát hiện và trạng thái xác minh. Xác định có exploit hoặc advisory mới không. Nếu phát hiện không áp dụng, ghi rõ căn cứ xác minh thay vì tạo exception.

### 9.2. Bước 2 – Đề nghị ngoại lệ

Requester nêu lý do, phạm vi, thời gian cần thiết, kế hoạch remediation, phương án thay thế và hậu quả nếu không được cấp. Hồ sơ phải liên kết với finding ID và tài sản hoặc sản phẩm cụ thể.

### 9.3. Bước 3 – Đánh giá kỹ thuật và risk

Security/AppSec xác minh khả năng ảnh hưởng, điều kiện khai thác và control có thể áp dụng. Risk owner đánh giá likelihood, impact, residual risk, nghĩa vụ và mức phù hợp với appetite/tolerance. Các giả định và giới hạn cần được ghi lại.

### 9.4. Bước 4 – Xác định mitigation và điều kiện

Đề xuất control bù trừ, người thực hiện, thời gian triển khai, bằng chứng và trigger thu hồi. Nếu chưa có mitigation hiệu lực, cần xác định biện pháp tạm thời trước khi exception có hiệu lực hoặc trước khi release.

### 9.5. Bước 5 – Thẩm định liên chức năng

Tham vấn product/service owner, engineering, operations, security, GRC, privacy, legal hoặc compliance tùy tác động. Nếu liên quan dữ liệu khách hàng, nghĩa vụ hợp đồng hoặc sản phẩm cung cấp cho bên ngoài, cần xem xét điều kiện thông báo và cam kết dịch vụ.

### 9.6. Bước 6 – Phê duyệt đúng thẩm quyền

Người phê duyệt dựa trên severity, residual risk, criticality, phạm vi, thời hạn, số lần gia hạn và chính sách. Exception vượt ngưỡng cần chuyển cấp. Phê duyệt phải được ghi nhận rõ; im lặng hoặc không phản hồi không được coi là đồng ý.

### 9.7. Bước 7 – Đăng ký và triển khai điều kiện

GRC hoặc đầu mối được phân công ghi quyết định vào exception register, cấu hình cảnh báo và liên kết ticket remediation. Control owner xác nhận biện pháp bù trừ đã được triển khai. Release owner chỉ tiếp tục theo điều kiện release policy và quyết định đã được duyệt.

### 9.8. Bước 8 – Giám sát, rà soát và kết thúc

Theo dõi threat, control, phạm vi và tiến độ remediation. Trước ngày hết hạn, đánh giá khả năng hoàn tất. Khi đã sửa, kiểm chứng bằng scan/test và xác nhận mọi tài sản trong phạm vi đã được xử lý. Nếu chưa sửa, exception phải hết hạn hoặc có quyết định mới theo quy trình; không tự kéo dài.

## 10. Vulnerability exception trong release gate

Release gate là điểm kiểm soát trước khi artifact hoặc phiên bản được triển khai. Exception có thể là một phần của quyết định release, nhưng cần có điều kiện rõ và không được làm suy yếu tiêu chuẩn bảo mật một cách tùy tiện.

### 10.1. Điều kiện release cần được định nghĩa trước

Chính sách Secure SDLC nên xác định mức độ finding nào chặn release, trường hợp nào có thể trình exception, cấp phê duyệt và điều kiện tối thiểu. Không nên để từng dự án tự diễn giải ngưỡng theo áp lực deadline.

### 10.2. Các kiểm tra trước khi cho phép release

- Finding đã được xác minh và gắn với artifact/version cụ thể.
- Phạm vi và rủi ro đã được đánh giá.
- Exception đã được phê duyệt đúng thẩm quyền và còn hiệu lực.
- Compensating controls đã được triển khai và kiểm tra.
- Điều kiện release, giới hạn sử dụng và monitoring đã được cấu hình.
- Remediation task có owner, deadline và milestone.
- Quyết định và bằng chứng có thể truy xuất từ pipeline hoặc release record.

### 10.3. Liên kết với CI/CD

Pipeline có thể kiểm tra exception ID, trạng thái phê duyệt, phạm vi artifact, ngày hết hạn và điều kiện bắt buộc trước khi cho phép release. Việc tích hợp cần bảo đảm ID không thể được tái sử dụng cho artifact hoặc phiên bản ngoài phạm vi. Nếu dịch vụ exception không khả dụng, hành vi mặc định cần theo release policy, không tự động cho qua.

### 10.4. Không để exception trở thành đường bypass cố định

Nếu mọi release đều có thể đi qua bằng cách tạo exception nhanh, release gate sẽ mất ý nghĩa. Cần theo dõi tỷ lệ exception, mức độ lặp lại, số lần gia hạn và nhóm sản phẩm thường xuyên sử dụng ngoại lệ. Xu hướng tăng có thể cho thấy chất lượng dependency management, patching hoặc kế hoạch kỹ thuật cần được cải thiện.

## 11. Thời hạn, rà soát và gia hạn

Thời hạn là yếu tố bắt buộc của vulnerability exception. Ngày hết hạn phải phản ánh mức rủi ro và thời gian cần thiết để remediation, không chỉ ngày thuận tiện của dự án.

### 11.1. Nguyên tắc đặt thời hạn

- Lỗ hổng có exploit đang hoạt động hoặc phơi nhiễm Internet cần thời hạn ngắn và kiểm soát chặt; có thể không đủ điều kiện exception.
- Tài sản trọng yếu hoặc dữ liệu nhạy cảm cần cấp phê duyệt cao hơn và rà soát thường xuyên hơn.
- Phụ thuộc nhà cung cấp cần có mốc giao hàng hoặc phương án thay thế có bằng chứng.
- Thời gian kiểm thử bản vá cần được giải thích bằng kế hoạch test và tiêu chí chấp nhận.
- Exception dài hạn cần có đánh giá lại kiến trúc hoặc kế hoạch loại bỏ thành phần không còn hỗ trợ.
- Thời hạn phải tuân thủ nghĩa vụ pháp lý, hợp đồng và yêu cầu khách hàng.

### 11.2. Lịch cảnh báo

Có thể thiết lập nhiều mốc nhắc trước ngày hết hạn. Ví dụ tham khảo:

| Mốc | Người nhận | Hành động |
|---|---|---|
| Trước 30 ngày | Requester, remediation owner | Xác nhận tiến độ và phụ thuộc |
| Trước 14 ngày | Risk owner, control owner, GRC | Rà soát residual risk, mitigation và khả năng đóng |
| Trước 7 ngày | Approver và service owner | Quyết định phương án nếu chưa hoàn tất |
| Ngày hết hạn | Owner và GRC | Xác nhận đã khắc phục, có quyết định mới hoặc kích hoạt phương án hết hạn |
| Sau hạn theo ngưỡng | Cấp quản lý cao hơn | Escalation và theo dõi hành động khẩn cấp |

Chu kỳ cảnh báo cần phù hợp với độ dài exception và thời gian cần thiết để phê duyệt. Ngoại lệ ngắn hạn có thể cần cảnh báo sớm hơn theo tỷ lệ thời gian còn lại.

### 11.3. Điều kiện gia hạn

Gia hạn là quyết định mới, cần đánh giá lại:

- Lý do chưa remediation và bằng chứng tiến độ.
- Thay đổi về exploit, threat, asset, môi trường hoặc dữ liệu.
- Hiệu lực thực tế của compensating controls.
- Residual risk và thẩm quyền chấp nhận.
- Mốc remediation mới, nguồn lực và phương án dự phòng.
- Số lần gia hạn trước đó và nguyên nhân kéo dài.
- Nghĩa vụ pháp lý hoặc hợp đồng có giới hạn thời gian hay không.

Không nên gia hạn tự động hoặc chỉ đổi ngày trên register. Nếu không có căn cứ, phải từ chối gia hạn, thu hẹp phạm vi, tắt chức năng, cô lập tài sản hoặc dừng hoạt động theo chính sách.

### 11.4. Xử lý khi exception hết hạn

Khi đến ngày hết hạn mà chưa có quyết định mới hợp lệ, exception không còn hiệu lực. Đơn vị phải thực hiện remediation, dừng hoặc giới hạn hoạt động theo phương án đã phê duyệt. Việc đã gửi đề nghị gia hạn không tự động cho phép tiếp tục release hoặc vận hành. Không ghi lùi ngày hoặc xóa lịch sử để che khoảng thời gian không có quyết định hợp lệ.

## 12. Thu hồi exception trước hạn

Exception có thể bị thu hồi khi điều kiện ban đầu không còn đúng hoặc rủi ro tăng đáng kể. Các trigger có thể gồm:

- Có bằng chứng khai thác thực tế hoặc exploit mới làm tăng likelihood.
- Nhà cung cấp công bố advisory mới hoặc thay đổi đánh giá mức độ nghiêm trọng.
- Compensating control thất bại, bị vô hiệu hóa hoặc không còn bao phủ.
- Phạm vi triển khai mở rộng sang tài sản, khách hàng hoặc môi trường chưa được duyệt.
- Phát hiện lỗ hổng liên quan hoặc điểm yếu mới làm tăng impact.
- Xảy ra incident hoặc near miss liên quan.
- Thay đổi pháp lý, hợp đồng hoặc chính sách khiến exception không còn hợp lệ.
- Người phê duyệt rút lại quyết định theo thẩm quyền.

Khi thu hồi, cần ghi lý do, thời điểm, người quyết định, phạm vi và hành động tức thời. Có thể yêu cầu rollback, tắt chức năng, cô lập hệ thống, nâng cấp khẩn cấp hoặc ngừng release. Risk owner và service owner phải đánh giá ảnh hưởng đến khách hàng và hoạt động.

## 13. Trạng thái và dữ liệu trong vulnerability exception register

Exception register là nguồn theo dõi tập trung, giúp biết lỗ hổng nào đang được chấp nhận tạm thời, ai chịu trách nhiệm và khi nào cần hành động.

### 13.1. Các trường thông tin cần có

| Trường | Nội dung |
|---|---|
| Exception ID | Mã định danh duy nhất |
| Finding / Vulnerability ID | Mã finding, CVE hoặc advisory nếu có |
| Product / service | Sản phẩm, dịch vụ hoặc thành phần bị ảnh hưởng |
| Component / version | Package, dependency, image digest hoặc phiên bản |
| Asset / environment | Tài sản và môi trường thuộc phạm vi |
| Source / detected date | Nguồn phát hiện và ngày phát hiện |
| Severity / exploit context | Mức độ kỹ thuật và thông tin khai thác liên quan |
| Business impact | Tác động nghiệp vụ và dữ liệu |
| Exception rationale | Lý do chưa thể remediation |
| Inherent / residual risk | Đánh giá rủi ro và rationale |
| Compensating controls | Biện pháp bù trừ, owner, trạng thái và bằng chứng |
| Requester / remediation owner | Người đề nghị và người chịu trách nhiệm sửa |
| Risk owner / approver | Người sở hữu risk và người phê duyệt |
| Approval reference | Quyết định, điều kiện và ngày phê duyệt |
| Effective / expiration date | Ngày bắt đầu và ngày hết hạn |
| Review date | Ngày rà soát tiếp theo |
| Remediation plan / milestones | Kế hoạch, mốc và deadline |
| Renewal history | Lịch sử gia hạn và lý do |
| Revocation trigger | Điều kiện thu hồi sớm |
| Evidence references | Bằng chứng kỹ thuật, phê duyệt và kiểm tra |
| Status | Trạng thái hiện tại theo workflow |

### 13.2. Trạng thái tham khảo

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Hồ sơ đang được chuẩn bị |
| Submitted | Đã trình thẩm định |
| Under review | Đang đánh giá kỹ thuật và risk |
| Rejected | Đề nghị bị từ chối; remediation hoặc phương án khác phải tiếp tục |
| Approved | Ngoại lệ được duyệt và còn hiệu lực theo điều kiện |
| Active with conditions | Đang có hiệu lực nhưng phải đáp ứng các điều kiện bổ sung |
| Expiring | Sắp hết hạn, cần rà soát và quyết định |
| Renewal pending | Đang chờ quyết định gia hạn; không tự kéo dài hiệu lực cũ |
| Expired | Đã hết hạn mà không có quyết định mới có hiệu lực |
| Revoked | Bị thu hồi trước hạn |
| Remediated / pending verification | Đã triển khai bản sửa nhưng đang chờ xác minh |
| Closed | Đã xác minh khắc phục hoặc kết thúc theo quyết định hợp lệ |

Tên trạng thái có thể điều chỉnh theo công cụ, nhưng cần phân biệt rõ phê duyệt, đang có hiệu lực, chờ gia hạn, hết hạn, bị thu hồi và đã khắc phục. Không nên dùng một trạng thái “Closed” cho cả trường hợp lỗ hổng đã sửa và trường hợp rủi ro được chấp nhận.

### 13.3. Không ghi đè lịch sử

Khi thay đổi phạm vi, ngày hết hạn, mức risk, control hoặc approver, cần lưu giá trị cũ, giá trị mới, người thay đổi, thời điểm và lý do. Lịch sử giúp xác định quyết định nào có hiệu lực tại một thời điểm và hỗ trợ điều tra khi sự cố xảy ra.

## 14. Vai trò và trách nhiệm

Quản lý exception cần tách trách nhiệm kỹ thuật, trách nhiệm rủi ro và thẩm quyền phê duyệt.

| Vai trò | Trách nhiệm |
|---|---|
| Requester / development team | Xác minh finding, giải thích lý do, lập hồ sơ và cung cấp thông tin kỹ thuật |
| Remediation owner | Lập kế hoạch, thực hiện bản sửa, cập nhật milestone và cung cấp bằng chứng |
| Application / service owner | Chịu trách nhiệm về sản phẩm, phạm vi release, tác động nghiệp vụ và phương án vận hành |
| Security / AppSec | Xác minh lỗ hổng, threat, điều kiện khai thác và tính phù hợp của mitigation |
| Risk owner | Đánh giá residual risk, theo dõi điều kiện và đề xuất xử lý |
| Control owner | Duy trì compensating controls và bằng chứng trong thời hạn exception |
| GRC | Quản lý workflow, register, deadline, escalation và báo cáo |
| Release manager / Change manager | Kiểm tra điều kiện release và liên kết exception với artifact/change |
| Legal / Privacy / Compliance | Xem xét nghĩa vụ, cam kết khách hàng, dữ liệu và điều kiện pháp lý khi liên quan |
| Approver / senior management | Quyết định theo thẩm quyền, điều kiện, thời hạn hoặc từ chối |
| Internal Audit / Assurance | Đánh giá độc lập chương trình và bằng chứng theo mandate; không thay management vận hành control |

### 14.1. Ma trận RACI tham khảo

| Hoạt động | Requester | AppSec | Risk owner | Service owner | GRC | Approver |
|---|---|---|---|---|---|---|
| Xác minh finding | R | A/R | I | C | I | I |
| Lập exception request | R | C | C | A | C | I |
| Đánh giá technical risk | C | A/R | C | C | I | I |
| Đánh giá residual risk | C | R/C | A/R | C | C | I |
| Thiết kế compensating control | R | R/C | C | A | C | I |
| Phê duyệt exception | I | C | R (trình) | C | C | A |
| Duy trì mitigation | I | C | C | A | C | I |
| Remediation | C | C | I | A | I | I |
| Theo dõi expiry và escalation | I | C | C | C | A/R | I |
| Xác minh khắc phục và đóng | C | R/C | C | R | A theo workflow | I |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Ma trận phải được điều chỉnh theo phân quyền thực tế. Người đề nghị không nên tự phê duyệt ngoại lệ của chính mình nếu chính sách yêu cầu kiểm soát độc lập.

## 15. Bằng chứng và audit trail

Một quyết định exception cần có bằng chứng đủ để người khác tái dựng lý do, phạm vi, đánh giá và điều kiện. Bằng chứng có thể gồm:

- Scanner output, advisory hoặc vendor bulletin.
- SBOM, dependency tree, package/version và artifact digest.
- Kết quả xác minh khả năng ảnh hưởng hoặc điều kiện khai thác.
- Risk assessment và rationale về likelihood/impact.
- Kết quả xem xét các phương án remediation/thay thế.
- Cấu hình, rule, log và kiểm thử compensating controls.
- Phê duyệt, management response và điều kiện release.
- Ticket remediation, milestone và kết quả kiểm thử bản vá.
- Cảnh báo hết hạn, gia hạn, thu hồi và quyết định liên quan.
- Kết quả xác minh sau remediation và hồ sơ đóng.

### 15.1. Chất lượng bằng chứng

Bằng chứng cần xác định nguồn, thời điểm, môi trường, người tạo, phạm vi và tính toàn vẹn. Ảnh chụp màn hình có thể minh họa một trạng thái nhưng thường không đủ để chứng minh toàn bộ population hoặc hoạt động trong cả kỳ. Khi có thể, dùng export, log, truy vấn có thể tái lập, artifact digest và ticket liên kết.

### 15.2. Audit trail của quyết định

Hệ thống cần lưu ai tạo request, ai sửa risk rating, ai phê duyệt, điều kiện nào được thêm, khi nào mitigation được xác nhận và khi nào exception hết hiệu lực. Không cho phép sửa trực tiếp ngày hết hạn hoặc trạng thái mà không lưu lịch sử và thẩm quyền.

### 15.3. Bảo vệ thông tin nhạy cảm

Exception có thể tiết lộ lỗ hổng, kiến trúc, đường truy cập và điểm yếu của sản phẩm. Cần phân quyền theo nhu cầu biết, lưu trong repository có kiểm soát, giới hạn chia sẻ và bảo vệ log. Khi gửi thông tin cho khách hàng hoặc nhà cung cấp, chỉ cung cấp phạm vi cần thiết theo hợp đồng và quy trình được phê duyệt.

## 16. Tích hợp với SBOM, dependency management và pipeline

Quản lý exception hiệu quả cần liên kết phát hiện với thành phần phần mềm thực tế. SBOM (Software Bill of Materials) và dependency inventory giúp nhận diện package, phiên bản và quan hệ phụ thuộc trong artifact.

### 16.1. Liên kết finding với artifact

Mỗi finding nên liên kết đến repository, commit, build, image digest, release và môi trường. Điều này giúp xác định artifact nào bị ảnh hưởng và tránh áp dụng exception rộng hơn cần thiết.

### 16.2. Theo dõi dependency thay đổi

Một dependency có thể được cập nhật hoặc loại bỏ trong build mới. Khi artifact thay đổi, cần xác định exception cũ còn áp dụng không. Nếu package đã bị loại bỏ và scan xác nhận không còn xuất hiện, có thể chuyển sang bước xác minh đóng. Nếu dependency bắc cầu vẫn tồn tại, exception có thể còn liên quan.

### 16.3. Policy as code và release evidence

Pipeline có thể thực thi quy tắc: finding vượt ngưỡng phải có exception ID hợp lệ; exception phải bao phủ đúng artifact; ngày hết hạn còn hiệu lực; điều kiện bắt buộc đã được xác nhận; và approver phù hợp. Kết quả policy check cần được lưu cùng release evidence. Nếu pipeline cho phép override, override phải có lý do, danh tính, thời điểm và quyết định theo đúng thẩm quyền.

### 16.4. Tránh exception áp dụng sai phiên bản

Exception gắn với một version hoặc digest không nên tự động bao phủ artifact mới. Khi build mới thay đổi dependency, cần chạy kiểm tra lại và cập nhật mapping. Không tái sử dụng mã exception cho một package, sản phẩm hoặc môi trường khác nếu chưa có đánh giá và phê duyệt tương ứng.

## 17. Theo dõi liên tục và trigger đánh giá lại

Trong thời hạn exception, tổ chức cần theo dõi những yếu tố có thể làm thay đổi rủi ro. Việc chỉ nhắc ngày hết hạn mà không theo dõi threat và control là chưa đủ.

Trigger đánh giá lại có thể gồm:

- Có exploit hoặc cảnh báo khai thác mới.
- Mức độ nghiêm trọng hoặc thông tin advisory thay đổi.
- Tài sản được đưa ra Internet hoặc mở rộng nhóm người dùng.
- Có thay đổi cấu hình, dependency, version hoặc kiến trúc.
- Compensating control thất bại hoặc không có bằng chứng vận hành.
- Phát hiện incident hoặc hành vi đáng ngờ liên quan.
- Sản phẩm được triển khai cho khách hàng hoặc tenant mới.
- Có thay đổi nghĩa vụ, hợp đồng hoặc chính sách.
- Remediation bị trễ hoặc kế hoạch phụ thuộc không còn khả thi.

### 17.1. Tần suất rà soát theo mức rủi ro

Tổ chức có thể xác định chu kỳ theo severity, exploitability và criticality. Exception rủi ro cao cần rà soát thường xuyên hơn; một số trường hợp cần theo dõi liên tục. Các mốc cụ thể phải được quy định trong chính sách và phù hợp với khả năng phản ứng.

### 17.2. Cảnh báo và escalation

Dashboard cần hiển thị exception sắp hết hạn, quá hạn, chưa có mitigation, mitigation thất bại, gia hạn nhiều lần và residual risk cao. GRC chuyển cấp theo ngưỡng đã định. Không nên chỉ báo cáo số lượng exception; cần thể hiện mức độ rủi ro và tài sản bị ảnh hưởng.

## 18. Chỉ số quản lý vulnerability exception

Chỉ số giúp đánh giá liệu exception process có đang được sử dụng đúng mục đích và có thúc đẩy remediation hay không.

| Chỉ số | Cách hiểu | Ý nghĩa quản trị |
|---|---|---|
| Open exceptions | Số exception đang có hiệu lực | Khối lượng rủi ro đang được chấp nhận tạm thời |
| High/Critical open exceptions | Số exception severity cao hoặc residual risk cao | Tập trung vào phơi nhiễm trọng yếu |
| Expired exception count | Số exception hết hạn nhưng lỗ hổng chưa được xử lý | Phát hiện sai lệch governance cần chuyển cấp |
| Exception age | Thời gian từ ngày phê duyệt đến hiện tại | Phát hiện exception kéo dài |
| Renewal rate | Tỷ lệ exception được gia hạn trong kỳ | Theo dõi phụ thuộc vào gia hạn; cần phân tích nguyên nhân |
| Repeat renewal rate | Tỷ lệ exception gia hạn nhiều lần | Phát hiện remediation không hiệu quả hoặc kế hoạch thiếu khả thi |
| Mitigation coverage | Tỷ lệ exception có compensating controls được triển khai và xác minh | Đo mức bảo vệ tạm thời |
| On-time remediation rate | Tỷ lệ lỗ hổng được khắc phục trước hoặc đúng hạn | Đo khả năng kết thúc ngoại lệ |
| Exception approval lead time | Thời gian từ request đến quyết định | Đánh giá hiệu quả workflow và khả năng ra quyết định |
| Release override count | Số lần release gate được override theo exception | Theo dõi mức độ phụ thuộc vào ngoại lệ |
| Reopened exception rate | Tỷ lệ hồ sơ phải mở lại do mitigation hoặc remediation không đạt | Đánh giá chất lượng xử lý |

Không nên đặt mục tiêu giảm số exception bằng mọi giá nếu điều đó khiến nhóm che giấu finding. Cần kết hợp chỉ số với chất lượng xác minh, mức residual risk, số lần gia hạn, tình trạng mitigation và tốc độ khắc phục.

### 18.1. Công thức minh họa

Giả sử trong một quý có 20 exception đến hạn remediation. Có 15 lỗ hổng được khắc phục và xác minh đúng hạn; 3 lỗ hổng khắc phục trễ; 2 hồ sơ vẫn mở quá hạn.

\[
\text{On-time remediation rate} = \frac{15}{20} \times 100\% = 75\%
\]

Tỷ lệ này cần được đọc cùng số exception có residual risk cao và số lần gia hạn. Một nhóm có tỷ lệ đúng hạn cao nhưng nhiều lỗ hổng critical được loại khỏi mẫu sẽ tạo ra kết luận sai.

## 19. Ví dụ thực tế: ngoại lệ lỗ hổng trong dependency của ứng dụng thanh toán

Một ứng dụng thanh toán sử dụng một thư viện bên thứ ba. Scanner phát hiện phiên bản đang dùng có lỗ hổng nghiêm trọng. Nhà cung cấp thư viện đã phát hành bản sửa nhưng thay đổi API có thể ảnh hưởng đến bước xác thực giao dịch. Nhóm phát triển cần kiểm thử tích hợp với đối tác thanh toán trước khi nâng cấp.

### 19.1. Xác minh phạm vi

Nhóm AppSec xác nhận package và version xuất hiện trong production artifact, liên kết với image digest và các release đang hoạt động. Nhóm kiểm tra advisory, điều kiện ảnh hưởng và cách thư viện được sử dụng. Kết quả cho thấy thành phần thuộc đường xử lý giao dịch, do đó tác động tiềm tàng đáng kể.

### 19.2. Đánh giá và phương án

Risk owner xem xét khả năng khai thác, mức phơi nhiễm, dữ liệu giao dịch, quyền truy cập và hậu quả. Nhóm kỹ thuật trình bày các phương án: nâng cấp ngay kèm rollback, thay thư viện, tắt chức năng liên quan hoặc trì hoãn ngắn hạn với biện pháp bù trừ. Mỗi phương án được đánh giá về rủi ro bảo mật và rủi ro vận hành.

### 19.3. Biện pháp bù trừ và điều kiện

Nếu exception được xem xét, điều kiện có thể gồm giới hạn luồng truy cập vào chức năng bị ảnh hưởng, tăng giám sát, kiểm tra giao dịch bất thường, bảo đảm rollback sẵn sàng và hoàn tất kiểm thử bản vá theo milestone. Mỗi biện pháp cần owner, bằng chứng và tiêu chí hiệu lực. Nếu không thể giảm residual risk xuống mức được phép, release phải bị giữ hoặc chức năng phải bị vô hiệu hóa.

### 19.4. Phê duyệt và theo dõi

Hồ sơ ghi finding ID, artifact digest, môi trường, risk assessment, mitigation, người phê duyệt và ngày hết hạn. Pipeline kiểm tra exception ID trước release. GRC gửi cảnh báo trước hạn; nhóm phát triển cập nhật kết quả kiểm thử và ngày triển khai bản sửa.

### 19.5. Xác minh và đóng

Sau nâng cấp, nhóm tạo artifact mới, chạy dependency scan và kiểm thử tích hợp. AppSec xác minh package đã chuyển sang phiên bản an toàn trên các release thuộc phạm vi. Service owner xác nhận chức năng hoạt động và không còn asset bị bỏ sót. Exception được đóng sau khi bằng chứng remediation đạt tiêu chí; risk register và control register được cập nhật.

## 20. Sai lầm thường gặp

- **Dùng exception để thay thế remediation:** lỗ hổng tồn tại kéo dài mà không có kế hoạch kết thúc.
- **Đánh đồng false positive và exception:** không xác minh finding trước khi quyết định.
- **Chỉ dựa vào CVSS:** bỏ qua exposure, exploit, asset criticality và tác động nghiệp vụ.
- **Phạm vi quá rộng:** một exception bao phủ nhiều sản phẩm hoặc version chưa được đánh giá.
- **Không có compensating control:** chấp nhận rủi ro nhưng không giảm phơi nhiễm trong thời gian chờ.
- **Mitigation chỉ tồn tại trên giấy:** không có bằng chứng triển khai hoặc kiểm thử.
- **Người đề nghị tự phê duyệt:** thiếu phân tách trách nhiệm và kiểm soát thẩm quyền.
- **Không gắn với artifact:** exception được dùng cho build hoặc môi trường ngoài phạm vi.
- **Gia hạn tự động:** không đánh giá lại threat, risk và hiệu lực control.
- **Không xử lý khi hết hạn:** tiếp tục release hoặc vận hành khi quyết định đã hết hiệu lực.
- **Đóng finding khi exception được duyệt:** báo cáo không còn phản ánh lỗ hổng đang tồn tại.
- **Không giữ audit trail:** không thể xác định ai đã thay đổi phạm vi, deadline hoặc risk rating.
- **Không theo dõi trigger mới:** threat thay đổi nhưng quyết định cũ vẫn được dùng.
- **Không đánh giá xu hướng:** nhiều exception lặp lại không dẫn đến cải tiến dependency management hoặc patching.

## 21. Tự kiểm tra chất lượng vulnerability exception

Trước khi trình hoặc phê duyệt một exception, hãy tự hỏi:

- Finding đã được xác minh là áp dụng cho đúng package, version và artifact chưa?
- Phạm vi sản phẩm, môi trường, khách hàng và release đã được xác định chưa?
- Lý do chưa remediation có bằng chứng và các phương án khác đã được xem xét chưa?
- Likelihood, impact, exposure, exploit context và asset criticality đã được đánh giá chưa?
- Residual risk có nằm trong appetite/tolerance và đúng thẩm quyền không?
- Compensating controls có xử lý đúng đường khai thác hoặc hậu quả không?
- Mitigation đã được triển khai và kiểm thử trước khi exception có hiệu lực chưa?
- Owner, operator, deadline, milestone và closure evidence đã rõ chưa?
- Exception có ngày hết hạn, ngày rà soát và trigger thu hồi không?
- Pipeline/release gate có kiểm tra đúng exception ID và artifact không?
- Có cảnh báo, escalation và phương án khi hết hạn không?
- Gia hạn có đánh giá lại risk và cần phê duyệt mới không?
- Lịch sử thay đổi và bằng chứng có được lưu đầy đủ không?
- Khi remediation hoàn tất, có scan/test xác minh trên toàn bộ phạm vi không?
- Các register và báo cáo có phân biệt exception với lỗ hổng đã khắc phục không?

## 22. Bài tập áp dụng

Một sản phẩm SaaS chuẩn bị phát hành phiên bản mới. Công cụ SCA phát hiện một dependency bắc cầu có lỗ hổng mức nghiêm trọng cao. Dependency xuất hiện trong image production nhưng nhóm phát triển cho rằng chức năng bị ảnh hưởng không được sử dụng trực tiếp. Nhà cung cấp chưa phát hành bản vá tương thích. Release dự kiến diễn ra trong hai tuần; sản phẩm xử lý dữ liệu khách hàng và có một số tenant dùng cấu hình riêng.

Hãy thực hiện:

1. Xác định thông tin cần thu thập để xác minh finding, dependency path và các artifact bị ảnh hưởng.
2. Phân biệt trường hợp not affected, false positive và vulnerability exception.
3. Xây dựng risk scenario và đánh giá likelihood/impact trong bối cảnh SaaS multi-tenant.
4. Đề xuất các phương án remediation hoặc mitigation và đánh giá giới hạn của từng phương án.
5. Xác định điều kiện tối thiểu để trình exception và các trường hợp phải giữ release gate.
6. Thiết kế exception record gồm scope, owner, approver, deadline, compensating controls và evidence.
7. Mô tả cách pipeline kiểm tra exception ID với image digest và ngày hết hạn.
8. Xác định trigger thu hồi sớm và lịch rà soát trong thời gian exception.
9. Nêu bằng chứng cần có để xác minh remediation và đóng exception.
10. Đề xuất chỉ số giúp phát hiện sản phẩm hoặc nhóm phát triển phụ thuộc quá nhiều vào exception.

Một phương án tốt cần xác minh điều kiện ảnh hưởng bằng bằng chứng, đánh giá từng tenant và artifact, không coi việc chức năng ít được sử dụng là bằng chứng đủ để bỏ qua rủi ro. Nếu ngoại lệ được đề xuất, phạm vi và thời hạn phải hẹp, mitigation phải kiểm chứng được và quyết định phải do đúng cấp có thẩm quyền đưa ra.

Vulnerability exception là cơ chế quản trị tạm thời để xử lý trường hợp chưa thể khắc phục lỗ hổng theo thời hạn thông thường. Ngoại lệ chỉ có ý nghĩa khi được xác minh đúng phạm vi, đánh giá theo bối cảnh rủi ro, gắn với biện pháp bù trừ có hiệu lực, phê duyệt đúng thẩm quyền và giới hạn bằng thời hạn cùng điều kiện rõ ràng. Trong Secure SDLC, việc liên kết exception với finding, dependency, artifact và release gate giúp tổ chức duy trì kỷ luật bảo mật mà vẫn có thể đưa ra quyết định có căn cứ khi phải cân bằng an toàn, chất lượng và tính liên tục của sản phẩm.
