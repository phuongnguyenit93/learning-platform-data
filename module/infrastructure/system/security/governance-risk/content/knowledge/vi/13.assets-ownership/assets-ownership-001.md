# Asset governance

Asset governance (quản trị tài sản) là hệ thống nguyên tắc, vai trò, quyết định và cơ chế giám sát giúp tổ chức biết mình đang có những tài sản nào, tài sản phục vụ mục tiêu gì, ai chịu trách nhiệm, cần bảo vệ ở mức nào và phải quản lý ra sao trong suốt vòng đời. Trong an toàn thông tin, tài sản không chỉ là máy chủ hay thiết bị mạng. Dữ liệu, phần mềm, dịch vụ, tài khoản, quy trình, nền tảng đám mây, thông tin xác thực và các phụ thuộc bên thứ ba đều có thể tạo ra giá trị hoặc rủi ro đối với tổ chức.

Trong chương trình SECURITY_GOVERNANCE_RISK, quản trị tài sản tạo nền tảng cho việc nhận diện rủi ro, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Nếu tổ chức không biết tài sản ở đâu, ai sở hữu, dữ liệu nào được xử lý hoặc dịch vụ nào phụ thuộc vào nhà cung cấp nào, việc đánh giá rủi ro và chứng minh hiệu lực kiểm soát sẽ thiếu cơ sở. Quản trị tài sản giúp liên kết tài sản với mục tiêu kinh doanh, chủ sở hữu, rủi ro, kiểm soát và bằng chứng.

## 1. Quản trị tài sản là gì?

Tài sản (asset) là bất cứ thứ gì có giá trị đối với tổ chức và cần được quản lý hoặc bảo vệ. Giá trị có thể đến từ việc tài sản hỗ trợ hoạt động, tạo doanh thu, lưu trữ thông tin, đáp ứng nghĩa vụ, duy trì dịch vụ hoặc tạo lợi thế cạnh tranh. Tài sản có thể hữu hình như máy chủ, máy tính, thiết bị mạng và phương tiện lưu trữ; hoặc vô hình như dữ liệu, phần mềm, thương hiệu, bí quyết, dịch vụ và quyền truy cập.

Quản trị tài sản không chỉ là lập danh sách. Nó bao gồm việc xác định tài sản, ghi nhận thông tin, phân loại, chỉ định chủ sở hữu, xác định yêu cầu bảo vệ, quản lý thay đổi, theo dõi tình trạng và xử lý khi tài sản được chuyển giao hoặc ngừng sử dụng.

### 1.1. Mục tiêu của asset governance

- **Biết tài sản đang tồn tại:** xác định tài sản, vị trí, môi trường, trạng thái và đơn vị đang sử dụng.
- **Xác định trách nhiệm:** chỉ định người chịu trách nhiệm về mục đích, giá trị, rủi ro và yêu cầu bảo vệ.
- **Bảo vệ tương xứng:** phân loại tài sản và lựa chọn kiểm soát dựa trên độ nhạy cảm, mức độ quan trọng và tác động nếu xảy ra sự cố.
- **Hỗ trợ quyết định:** cung cấp thông tin đáng tin cậy để ưu tiên đầu tư, xử lý rủi ro, thay thế hoặc duy trì tài sản.
- **Quản lý phụ thuộc:** hiểu tài sản nào hỗ trợ dịch vụ nào, dữ liệu đi qua đâu và nhà cung cấp nào tham gia.
- **Đáp ứng nghĩa vụ:** hỗ trợ yêu cầu pháp lý, hợp đồng, quyền riêng tư, lưu giữ hồ sơ và kiểm toán.
- **Quản lý vòng đời:** bảo đảm tài sản được mua sắm, tạo lập, sử dụng, thay đổi, chuyển giao và hủy bỏ theo quy trình.

Một danh mục tài sản tốt cho phép trả lời những câu hỏi thực tế: dữ liệu khách hàng nằm ở đâu, ai phê duyệt quyền truy cập, dịch vụ nào bị ảnh hưởng nếu một nền tảng ngừng hoạt động, máy chủ nào đã hết hỗ trợ và ai phải quyết định khi tài sản không còn đáp ứng tiêu chuẩn.

### 1.2. Quản trị tài sản và quản lý cấu hình

Hai hoạt động này liên quan nhưng có trọng tâm khác nhau:

| Hoạt động | Trọng tâm | Ví dụ |
|---|---|---|
| Asset governance | Giá trị, trách nhiệm, mức độ quan trọng, rủi ro, vòng đời và quyết định quản trị | Chỉ định chủ sở hữu dịch vụ CRM, phân loại dữ liệu khách hàng và phê duyệt kế hoạch thay thế hệ thống |
| Asset management | Theo dõi và quản lý tài sản trong hoạt động, gồm mua sắm, sử dụng, bảo trì và thanh lý | Theo dõi máy tính, giấy phép phần mềm, hợp đồng và tình trạng thiết bị |
| Configuration management | Ghi nhận cấu hình và quan hệ giữa các thành phần kỹ thuật để hỗ trợ vận hành và thay đổi | Quản lý máy chủ, phiên bản hệ điều hành, cấu hình mạng và quan hệ phụ thuộc trong CMDB |

Một hệ thống quản lý cấu hình (CMDB) có thể cung cấp dữ liệu quan trọng cho quản trị tài sản, nhưng không tự thay thế việc chỉ định chủ sở hữu nghiệp vụ, xác định giá trị, khẩu vị rủi ro hoặc thẩm quyền quyết định. Tổ chức cần liên kết các nguồn dữ liệu thay vì giả định một công cụ duy nhất chứa mọi thông tin cần thiết.

## 2. Phạm vi và các nhóm tài sản

Phạm vi asset governance nên bao gồm tài sản do tổ chức sở hữu, thuê, quản lý, kiểm soát hoặc sử dụng để cung cấp dịch vụ. Cần tính đến tài sản được lưu trữ tại chỗ, trên đám mây, tại nhà cung cấp, ở chi nhánh, trên thiết bị di động và trong môi trường phát triển hoặc thử nghiệm.

### 2.1. Các nhóm tài sản thường gặp

| Nhóm tài sản | Ví dụ | Nội dung cần quản trị |
|---|---|---|
| Dữ liệu và thông tin | Dữ liệu khách hàng, hồ sơ nhân sự, giao dịch, báo cáo, bí mật kinh doanh | Mục đích, chủ sở hữu dữ liệu, phân loại, nơi lưu, luồng chia sẻ và thời hạn lưu giữ |
| Phần cứng | Máy chủ, máy tính, thiết bị di động, thiết bị mạng, thiết bị lưu trữ | Định danh, vị trí, người sử dụng, cấu hình, bảo trì, bảo vệ vật lý và thanh lý |
| Phần mềm | Ứng dụng, hệ điều hành, cơ sở dữ liệu, thư viện, phần mềm thương mại | Chủ sở hữu, phiên bản, giấy phép, hỗ trợ, lỗ hổng và vòng đời phát hành |
| Dịch vụ công nghệ | Email, định danh, lưu trữ, nền tảng thanh toán, dịch vụ SaaS | Chủ sở hữu dịch vụ, mức dịch vụ, phụ thuộc, nhà cung cấp và khả năng phục hồi |
| Hạ tầng và môi trường | Trung tâm dữ liệu, mạng, tài khoản đám mây, vùng lưu trữ, môi trường cloud | Kiến trúc, cấu hình, ranh giới tin cậy, vị trí dữ liệu và quyền quản trị |
| Tài khoản và quyền truy cập | Tài khoản đặc quyền, khóa API, chứng thư, thông tin xác thực dịch vụ | Chủ sở hữu, mục đích, quyền, thời hạn, lưu trữ bí mật và thu hồi |
| Quy trình và tài liệu | Quy trình thanh toán, quy trình khôi phục, sơ đồ kiến trúc, hồ sơ kiểm soát | Chủ sở hữu quy trình, phiên bản, mức độ quan trọng và quyền truy cập |
| Tài sản trí tuệ | Mã nguồn, thuật toán, thiết kế, sáng chế, bí quyết | Quyền sở hữu hoặc quyền sử dụng, bảo mật, kiểm soát truy cập và nghĩa vụ hợp đồng |
| Dịch vụ và quan hệ bên thứ ba | Nhà cung cấp đám mây, đối tác xử lý dữ liệu, đơn vị thuê ngoài | Dữ liệu được chia sẻ, trách nhiệm, hợp đồng, rủi ro và phương án thoát |

Con người thường được xem là nguồn lực hoặc bên liên quan trong quản trị, không nên máy móc coi mỗi cá nhân là một tài sản thông tin. Tuy nhiên, vai trò, năng lực, quyền truy cập và phụ thuộc vào nhân sự chủ chốt cần được ghi nhận khi chúng ảnh hưởng đến tính liên tục hoặc an toàn của dịch vụ.

### 2.2. Xác định ranh giới tài sản

Một tài sản có thể gồm nhiều thành phần. Ví dụ, dịch vụ ngân hàng số có thể bao gồm ứng dụng di động, API, hệ thống định danh, cơ sở dữ liệu, hạ tầng đám mây, nhà cung cấp gửi thông báo và quy trình hỗ trợ khách hàng. Tổ chức cần xác định cấp độ ghi nhận phù hợp: ghi nhận dịch vụ như một tài sản cấp cao, đồng thời liên kết các thành phần kỹ thuật và dữ liệu bên dưới.

Nếu chỉ ghi một dịch vụ tổng thể mà không có thông tin thành phần, nhóm vận hành khó xác định hệ thống nào cần vá hoặc tài khoản nào cần thu hồi. Nếu ghi từng thành phần rời rạc mà không liên kết, lãnh đạo khó hiểu thành phần nào hỗ trợ mục tiêu kinh doanh nào. Mô hình phân cấp và liên kết tài sản giúp cân bằng hai nhu cầu.

## 3. Nguyên tắc quản trị tài sản

Một mô hình asset governance có hiệu lực thường dựa trên các nguyên tắc sau:

1. **Có định danh duy nhất:** mỗi tài sản hoặc nhóm tài sản cần có mã hoặc định danh đủ rõ để liên kết hồ sơ, kiểm soát và thay đổi.
2. **Có chủ sở hữu:** mỗi tài sản trọng yếu phải có một vai trò hoặc cá nhân chịu trách nhiệm cuối cùng về yêu cầu quản trị.
3. **Ghi nhận đúng thực tế:** thông tin về vị trí, trạng thái, cấu hình, dữ liệu và phụ thuộc phải được cập nhật từ nguồn đáng tin cậy.
4. **Phân loại theo giá trị và tác động:** mức bảo vệ dựa trên độ nhạy cảm, tầm quan trọng và hậu quả nếu tài sản bị lộ, sửa đổi, mất hoặc gián đoạn.
5. **Quản lý xuyên suốt vòng đời:** tài sản được kiểm soát từ lúc đề xuất đến khi hủy hoặc chấm dứt dịch vụ.
6. **Liên kết với rủi ro:** tài sản phải gắn với kịch bản rủi ro, kiểm soát, chủ sở hữu rủi ro và kế hoạch xử lý phù hợp.
7. **Tối thiểu hóa và hợp nhất:** tránh tạo bản ghi trùng lặp, thu thập trường dữ liệu không cần thiết hoặc duy trì tài sản không có mục đích.
8. **Có thể truy vết:** thay đổi, phê duyệt, bàn giao và hủy tài sản cần có lịch sử và bằng chứng.
9. **Tương xứng với mức độ trọng yếu:** tài sản quan trọng hoặc nhạy cảm cần được rà soát và giám sát thường xuyên hơn.
10. **Phối hợp liên đơn vị:** quản trị tài sản cần kết nối kinh doanh, công nghệ, an toàn thông tin, mua sắm, pháp chế và quản lý rủi ro.

Không phải mọi tài sản đều cần cùng một mức chi tiết hoặc tần suất rà soát. Tổ chức có thể áp dụng cách tiếp cận dựa trên rủi ro, nhưng không được bỏ sót tài sản chưa rõ chủ sở hữu hoặc tài sản nằm ngoài hệ thống quản lý tập trung.

## 4. Nhận diện, kiểm kê và ghi nhận tài sản

Quản trị bắt đầu từ việc xác định tài sản đang tồn tại và nguồn thông tin có thể dùng để kiểm chứng. Không nên chỉ dựa vào một bảng tính được cập nhật thủ công nếu tổ chức có nhiều hệ thống, môi trường và nhà cung cấp.

### 4.1. Nguồn nhận diện tài sản

Tổ chức có thể kết hợp nhiều nguồn:

- Hồ sơ mua sắm, hợp đồng, hóa đơn, đăng ký giấy phép và danh sách thiết bị.
- Công cụ quản lý cấu hình, hệ thống phát hiện thiết bị và nền tảng quản lý endpoint.
- Danh mục ứng dụng, dịch vụ, dự án và kiến trúc doanh nghiệp.
- Danh mục dữ liệu, hồ sơ hoạt động xử lý và sơ đồ luồng dữ liệu.
- Hệ thống quản lý danh tính, tài khoản đặc quyền và bí mật kỹ thuật.
- Hồ sơ nhà cung cấp, hợp đồng thuê ngoài và dịch vụ đám mây.
- Phỏng vấn chủ sở hữu quy trình, đơn vị kinh doanh và nhóm vận hành.
- Kết quả đánh giá rủi ro, kiểm toán, kiểm tra cấu hình và ứng phó sự cố.

Nguồn tự động giúp phát hiện tài sản chưa đăng ký hoặc trạng thái thay đổi, còn xác nhận của chủ sở hữu giúp xác định mục đích, mức độ quan trọng và trách nhiệm. Cần quy định cách xử lý khi các nguồn có dữ liệu mâu thuẫn.

### 4.2. Các bước kiểm kê

1. Xác định phạm vi tổ chức, địa điểm, môi trường và loại tài sản cần kiểm kê.
2. Thu thập bản ghi từ các nguồn hiện có và xác định nguồn dữ liệu chuẩn cho từng trường.
3. Chuẩn hóa tên, mã định danh, loại tài sản và trạng thái; loại bỏ hoặc liên kết bản ghi trùng lặp.
4. Xác nhận tài sản với đơn vị sở hữu hoặc vận hành, gồm vị trí và mục đích sử dụng.
5. Chỉ định chủ sở hữu và người quản lý; ghi nhận các phụ thuộc quan trọng.
6. Phân loại và xác định mức độ trọng yếu theo tiêu chí đã phê duyệt.
7. Liên kết tài sản với hệ thống, dịch vụ, dữ liệu, nhà cung cấp, rủi ro và kiểm soát.
8. Xác định khoảng trống thông tin, ngoại lệ và kế hoạch cập nhật.
9. Phê duyệt danh mục theo trách nhiệm và công bố cho các bên cần sử dụng.
10. Thiết lập chu kỳ rà soát và sự kiện kích hoạt cập nhật.

### 4.3. Trường thông tin trong sổ đăng ký tài sản

Sổ đăng ký tài sản (asset register) cần có cấu trúc phù hợp với loại tài sản và mục tiêu quản trị. Các trường tham khảo:

| Trường | Nội dung |
|---|---|
| Asset ID | Mã định danh duy nhất |
| Tên tài sản | Tên dễ nhận biết và nhất quán |
| Loại tài sản | Dữ liệu, phần mềm, phần cứng, dịch vụ, tài khoản, quy trình hoặc nhóm khác |
| Mô tả và mục đích | Tài sản dùng để làm gì, hỗ trợ hoạt động nào |
| Đơn vị sở hữu | Đơn vị chịu trách nhiệm về mục tiêu hoặc dịch vụ |
| Asset owner | Người hoặc vai trò chịu trách nhiệm cuối cùng |
| Custodian / operator | Đơn vị quản lý hoặc vận hành tài sản |
| Vị trí / môi trường | Địa điểm vật lý, vùng cloud, hệ thống hoặc môi trường triển khai |
| Phân loại | Mức nhạy cảm hoặc mức bảo vệ được phê duyệt |
| Mức độ trọng yếu | Tầm quan trọng đối với hoạt động và mục tiêu |
| Quan hệ phụ thuộc | Dịch vụ, dữ liệu, hệ thống và nhà cung cấp liên quan |
| Trạng thái vòng đời | Đề xuất, đang triển khai, hoạt động, tạm ngừng, thanh lý hoặc đã hủy |
| Rủi ro và kiểm soát | Rủi ro trọng yếu, kiểm soát và hồ sơ liên quan |
| Nhà cung cấp / hợp đồng | Bên cung cấp, mã hợp đồng, thời hạn và điều kiện dịch vụ nếu có |
| Ngày xác nhận gần nhất | Thời điểm chủ sở hữu xác nhận thông tin |
| Ngày rà soát tiếp theo | Mốc cần rà soát lại theo mức rủi ro |

Không cần ép mọi loại tài sản vào cùng một bộ trường. Tài sản dữ liệu cần thông tin về mục đích, phân loại, thời hạn lưu giữ và luồng chia sẻ; phần cứng cần số sê-ri, vị trí và người sử dụng; dịch vụ cần SLA, nhà cung cấp và phụ thuộc. Một định danh chung và các liên kết có cấu trúc giúp tổng hợp mà không làm mất thông tin đặc thù.

## 5. Phân loại và xác định giá trị tài sản

Phân loại tài sản giúp xác định mức độ ưu tiên và yêu cầu bảo vệ. Giá trị tài sản không chỉ là giá mua hoặc chi phí thay thế. Một tập dữ liệu có thể có giá trị tài chính trực tiếp thấp nhưng nếu bị tiết lộ sẽ gây tác động lớn đến cá nhân, uy tín và nghĩa vụ pháp lý. Một dịch vụ dùng chung có thể không tạo doanh thu trực tiếp nhưng sự gián đoạn sẽ ảnh hưởng nhiều đơn vị.

### 5.1. Các yếu tố đánh giá

Tổ chức nên xem xét kết hợp:

- **Tính bí mật (Confidentiality):** hậu quả nếu người không được phép truy cập hoặc tiết lộ tài sản.
- **Tính toàn vẹn (Integrity):** hậu quả nếu dữ liệu hoặc cấu hình bị sửa đổi, sai lệch hoặc phá hủy.
- **Tính sẵn sàng (Availability):** hậu quả nếu tài sản không thể sử dụng khi cần.
- **Tác động kinh doanh:** ảnh hưởng đến doanh thu, khách hàng, hoạt động, chuỗi cung ứng và mục tiêu chiến lược.
- **Tác động pháp lý và hợp đồng:** nghĩa vụ thông báo, xử phạt, tranh chấp hoặc vi phạm cam kết.
- **Tác động đến cá nhân:** quyền riêng tư, an toàn, tài chính và quyền lợi của người có dữ liệu được xử lý.
- **Khả năng thay thế và phục hồi:** thời gian, chi phí, dữ liệu có thể khôi phục và mức phụ thuộc vào chuyên gia hoặc nhà cung cấp.
- **Mức độ lan truyền:** số dịch vụ, đơn vị và đối tác bị ảnh hưởng nếu tài sản gặp sự cố.

### 5.2. Ví dụ thang phân loại trọng yếu

Tổ chức có thể dùng bốn mức minh họa:

| Mức | Đặc điểm | Ví dụ |
|---|---|---|
| Thấp | Có thể thay thế nhanh, tác động hạn chế và không xử lý dữ liệu nhạy cảm | Thiết bị trình chiếu dùng cho phòng họp thông thường |
| Trung bình | Hỗ trợ hoạt động của một đơn vị, gián đoạn có thể xử lý bằng phương án dự phòng | Ứng dụng quản lý công việc nội bộ |
| Cao | Xử lý dữ liệu quan trọng hoặc hỗ trợ quy trình thiết yếu, gián đoạn gây ảnh hưởng đáng kể | Hệ thống CRM hoặc hệ thống quản lý đơn hàng |
| Rất cao / trọng yếu | Là phụ thuộc thiết yếu, xử lý dữ liệu nhạy cảm quy mô lớn hoặc gián đoạn có thể gây hậu quả nghiêm trọng | Nền tảng thanh toán, định danh lõi hoặc hệ thống xử lý giao dịch trọng yếu |

Tên mức và tiêu chí cụ thể cần được phê duyệt trong phương pháp của tổ chức. Cần tránh gán mức trọng yếu chỉ theo giá trị tài sản hoặc cảm nhận của một cá nhân. Với dịch vụ quan trọng, nên sử dụng phân tích tác động kinh doanh (BIA) để xác định thời gian gián đoạn có thể chấp nhận, phụ thuộc và yêu cầu phục hồi.

### 5.3. Tách phân loại thông tin khỏi mức trọng yếu dịch vụ

Phân loại dữ liệu mô tả mức độ nhạy cảm và cách xử lý thông tin. Mức trọng yếu dịch vụ mô tả tác động nếu dịch vụ ngừng hoạt động hoặc không đạt yêu cầu. Hai thuộc tính có liên quan nhưng không đồng nhất.

Ví dụ, một dịch vụ công khai có thể xử lý dữ liệu không mật nhưng vẫn rất trọng yếu vì phải duy trì liên tục. Ngược lại, một kho dữ liệu mật có thể ít được truy cập thường xuyên nhưng yêu cầu bảo vệ bí mật rất cao. Sổ đăng ký cần giữ cả hai chiều khi chúng có ý nghĩa.

## 6. Chủ sở hữu tài sản và các vai trò liên quan

Mỗi tài sản cần có trách nhiệm rõ ràng. Asset owner không nhất thiết là người sở hữu quyền pháp lý hoặc người trực tiếp vận hành tài sản. Đây là vai trò quản trị được tổ chức giao để chịu trách nhiệm về mục tiêu, giá trị, yêu cầu bảo vệ và rủi ro của tài sản.

### 6.1. Phân biệt các vai trò

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Asset owner | Chịu trách nhiệm cuối cùng về mục đích, phân loại, yêu cầu bảo vệ, rủi ro và quyết định vòng đời của tài sản | Trưởng đơn vị nghiệp vụ sở hữu dịch vụ CRM |
| Data owner | Xác định mục đích xử lý, phân loại, chất lượng, quyền truy cập và thời hạn lưu giữ dữ liệu | Chủ sở hữu dữ liệu khách hàng |
| System / service owner | Chịu trách nhiệm về yêu cầu, kết quả và vòng đời của hệ thống hoặc dịch vụ | Giám đốc dịch vụ thanh toán |
| Custodian | Quản lý hoặc bảo quản tài sản theo yêu cầu của asset owner | Nhóm hạ tầng quản lý máy chủ và bản sao lưu |
| Operator / administrator | Thực hiện công việc vận hành, cấu hình, bảo trì hoặc hỗ trợ | Quản trị viên hệ điều hành |
| Risk owner | Chịu trách nhiệm cuối cùng về một rủi ro cụ thể có thể ảnh hưởng đến mục tiêu hoặc tài sản | Lãnh đạo đơn vị chịu rủi ro gián đoạn dịch vụ |
| Control owner | Bảo đảm kiểm soát cụ thể được thiết kế và vận hành | Quản lý IAM phụ trách rà soát quyền truy cập |
| User | Sử dụng tài sản theo mục đích và quyền được cấp | Nhân viên truy cập CRM để hỗ trợ khách hàng |

Một cá nhân có thể kiêm nhiều vai trò nếu phù hợp, nhưng trách nhiệm phải được ghi nhận rõ. Đặc biệt, không nên mặc định đội công nghệ là asset owner chỉ vì đội đó quản lý máy chủ. Đơn vị nghiệp vụ thường hiểu rõ giá trị và tác động của dịch vụ, còn đội công nghệ là custodian hoặc operator.

### 6.2. Trách nhiệm của asset owner

Asset owner thường chịu trách nhiệm:

- Xác nhận tài sản tồn tại, mục đích, phạm vi và đơn vị sử dụng.
- Chỉ định hoặc phối hợp xác định data owner, custodian và các vai trò cần thiết.
- Xác định giá trị, phân loại, mức độ trọng yếu và yêu cầu bảo vệ.
- Bảo đảm tài sản được liên kết với quy trình, dịch vụ và phụ thuộc quan trọng.
- Tham gia nhận diện và đánh giá rủi ro; xác nhận tác động nghiệp vụ.
- Phê duyệt hoặc trình phê duyệt quyền truy cập theo phân quyền.
- Xác định yêu cầu kiểm soát, lưu giữ, sao lưu, phục hồi và hủy bỏ.
- Theo dõi thay đổi, lỗ hổng, ngoại lệ và kế hoạch xử lý liên quan.
- Xác nhận thông tin tài sản định kỳ và khi có sự kiện thay đổi.
- Đề xuất nâng cấp, thay thế, chuyển giao hoặc ngừng tài sản.

### 6.3. Ma trận RACI tham khảo

| Hoạt động | Asset owner | Custodian / Operator | An toàn thông tin / GRC | Risk owner | Lãnh đạo có thẩm quyền |
|---|---|---|---|---|---|
| Xác định mục đích và phạm vi tài sản | A/R | C | C | I | I |
| Ghi nhận và cập nhật thông tin kỹ thuật | A | R | C | I | I |
| Phân loại và xác định mức trọng yếu | A/R | C | C | C | I |
| Xác định yêu cầu bảo vệ | A | R/C | R/C | C | I |
| Đánh giá rủi ro liên quan | C | C | C | A/R | I |
| Vận hành kiểm soát kỹ thuật | A | R | C | C | I |
| Phê duyệt chấp nhận rủi ro vượt thẩm quyền | R (trình) | C | C | R (đề xuất) | A |
| Rà soát vòng đời và đề xuất thanh lý | A/R | R | C | C | I hoặc A theo phân quyền |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Đây là ma trận minh họa; tổ chức cần điều chỉnh theo cơ cấu và phân quyền. Mỗi hoạt động cần một vai trò chịu trách nhiệm cuối cùng rõ ràng.

## 7. Quản lý tài sản theo vòng đời

Tài sản cần được quản lý từ khi có nhu cầu đến khi chấm dứt sử dụng. Mỗi giai đoạn có quyết định, kiểm soát và bằng chứng khác nhau.

```mermaid
flowchart TD
    A[Đề xuất nhu cầu hoặc tạo tài sản] --> B[Đánh giá mục đích, rủi ro và nguồn lực]
    B --> C[Phê duyệt mua sắm / phát triển / tiếp nhận]
    C --> D[Đăng ký, định danh và chỉ định owner]
    D --> E[Phân loại, cấu hình và triển khai kiểm soát]
    E --> F[Vận hành, giám sát và rà soát]
    F --> G{Có thay đổi hoặc hết nhu cầu?}
    G -->|Thay đổi| H[Đánh giá tác động và cập nhật hồ sơ]
    H --> F
    G -->|Hết nhu cầu| I[Chuyển giao hoặc ngừng sử dụng]
    I --> J[Thu hồi quyền, xóa dữ liệu và hủy an toàn]
    J --> K[Đóng hồ sơ và lưu bằng chứng]
```

### 7.1. Đề xuất và tiếp nhận

Trước khi mua, thuê hoặc phát triển tài sản, đơn vị cần xác định mục tiêu, chủ sở hữu dự kiến, dữ liệu sẽ xử lý, mức độ trọng yếu, yêu cầu kỹ thuật, phụ thuộc và nguồn lực vận hành. Đánh giá rủi ro cần xem xét từ giai đoạn lựa chọn giải pháp, đặc biệt khi tài sản xử lý dữ liệu nhạy cảm hoặc sử dụng nhà cung cấp bên ngoài.

Hồ sơ tiếp nhận có thể gồm hợp đồng, giấy phép, thông tin nhà cung cấp, yêu cầu bảo mật, tiêu chí nghiệm thu, cấu hình ban đầu và kết quả kiểm tra. Không đưa tài sản vào vận hành khi chưa có người chịu trách nhiệm hoặc chưa xác định các yêu cầu bảo vệ tối thiểu.

### 7.2. Đăng ký và đưa vào sử dụng

Trước khi vận hành, tài sản cần có định danh, chủ sở hữu, custodian, vị trí, trạng thái, phân loại và liên kết với dịch vụ hoặc quy trình. Đối với hệ thống công nghệ, cần ghi nhận cấu hình cơ sở, phiên bản, môi trường, tài khoản quản trị và các phụ thuộc. Đối với dữ liệu, cần ghi nhận mục đích, nguồn, nơi lưu, luồng chia sẻ và thời hạn lưu giữ.

Việc đưa vào sử dụng nên qua cổng phê duyệt phù hợp: kiểm tra bảo mật, xác nhận quyền truy cập, sao lưu, giám sát, khả năng phục hồi và tiêu chí vận hành. Những yêu cầu chưa đáp ứng cần được xử lý hoặc quản lý theo quy trình ngoại lệ được phê duyệt.

### 7.3. Vận hành và bảo trì

Trong giai đoạn vận hành, custodian và operator thực hiện bảo trì, vá lỗi, giám sát, sao lưu, quản lý cấu hình và xử lý sự cố. Asset owner theo dõi xem tài sản còn đáp ứng mục đích và yêu cầu bảo vệ không. Các thay đổi quan trọng phải cập nhật hồ sơ và đánh giá lại rủi ro khi cần.

Tổ chức cần theo dõi tình trạng hỗ trợ của nhà sản xuất, giấy phép, chứng thư, dung lượng, hiệu năng, lỗ hổng và khả năng phục hồi. Tài sản hết hỗ trợ hoặc không còn được vá có thể làm tăng rủi ro và cần kế hoạch thay thế hoặc kiểm soát bù trừ.

### 7.4. Thay đổi và chuyển giao

Khi tài sản đổi chủ sở hữu, vị trí, mục đích, cấu hình, môi trường hoặc nhà cung cấp, cần ghi nhận thay đổi và đánh giá tác động. Việc chuyển giao phải xác định người nhận trách nhiệm, dữ liệu và quyền truy cập liên quan, tài liệu vận hành, hợp đồng và các hành động còn mở.

Không nên chỉ đổi trường owner trong hệ thống mà không bàn giao bối cảnh rủi ro, ngoại lệ, lịch bảo trì, phụ thuộc và bằng chứng. Bên nhận cần xác nhận đã hiểu trách nhiệm và đủ thẩm quyền để tiếp nhận.

### 7.5. Ngừng sử dụng và thanh lý

Khi tài sản hết nhu cầu, asset owner phối hợp với công nghệ, an toàn thông tin, mua sắm và các chức năng liên quan để:

- Xác nhận tài sản không còn phục vụ quy trình hoặc phụ thuộc thiết yếu.
- Lập kế hoạch chuyển dịch vụ hoặc dữ liệu nếu cần.
- Thu hồi tài khoản, khóa, chứng thư, token và quyền truy cập.
- Xóa dữ liệu hoặc hủy phương tiện lưu trữ theo phương pháp phù hợp.
- Xử lý bản sao lưu, bản xuất, bản sao tại nhà cung cấp và dữ liệu lưu trữ dài hạn.
- Thu hồi giấy phép, chấm dứt hợp đồng và xử lý tài sản vật lý.
- Cập nhật sơ đồ kiến trúc, danh mục tài sản và sổ đăng ký rủi ro.
- Lưu bằng chứng hủy, bàn giao và phê duyệt đóng tài sản.

Nếu dữ liệu phải được giữ để đáp ứng nghĩa vụ hoặc bảo toàn chứng cứ, cần áp dụng lịch lưu giữ hoặc lệnh tạm dừng hủy theo quy trình. Việc xóa dữ liệu khỏi hệ thống chính nhưng để lại bản sao không được quản lý có thể khiến rủi ro tiếp tục tồn tại.

## 8. Liên kết tài sản với rủi ro và kiểm soát

Rủi ro an toàn thông tin luôn gắn với một mục tiêu, tài sản hoặc hoạt động có thể bị ảnh hưởng. Danh mục tài sản cần cho phép liên kết với các kịch bản rủi ro, kiểm soát và quyết định xử lý.

Ví dụ với một cơ sở dữ liệu khách hàng:

- **Tài sản:** cơ sở dữ liệu chứa thông tin định danh, liên hệ và lịch sử giao dịch.
- **Giá trị:** hỗ trợ cung cấp dịch vụ, chăm sóc khách hàng và thực hiện nghĩa vụ.
- **Threat:** đối tượng trái phép tìm cách truy cập hoặc nhân viên sử dụng sai quyền.
- **Vulnerability:** quyền truy cập quá rộng, tài khoản dùng chung hoặc thiếu giám sát tải dữ liệu.
- **Risk scenario:** tài khoản bị chiếm quyền dẫn đến dữ liệu khách hàng bị sao chép và tiết lộ.
- **Impact:** ảnh hưởng đến khách hàng, uy tín, hoạt động và nghĩa vụ pháp lý hoặc hợp đồng.
- **Controls:** phân quyền tối thiểu, MFA, mã hóa, ghi nhật ký, cảnh báo tải dữ liệu và rà soát quyền.
- **Evidence:** danh sách quyền, cấu hình, nhật ký, kết quả rà soát và hồ sơ xử lý cảnh báo.
- **Residual risk:** mức rủi ro còn lại sau khi xem xét kiểm soát đang vận hành.

Asset owner xác nhận giá trị và yêu cầu bảo vệ; risk owner chịu trách nhiệm về rủi ro cụ thể; control owner bảo đảm kiểm soát hoạt động; custodian thực hiện quản lý kỹ thuật. Các vai trò này cần được liên kết trong hồ sơ để người ra quyết định hiểu ai chịu trách nhiệm cho từng phần.

### 8.1. Bản đồ phụ thuộc và tác động lan truyền

Một tài sản có thể hỗ trợ nhiều dịch vụ, và một dịch vụ có thể phụ thuộc nhiều tài sản. Tổ chức cần ghi nhận các quan hệ như:

- Ứng dụng phụ thuộc vào cơ sở dữ liệu, dịch vụ định danh và mạng.
- Dịch vụ nghiệp vụ phụ thuộc vào nền tảng đám mây hoặc nhà cung cấp thanh toán.
- Dữ liệu được đồng bộ giữa hệ thống nội bộ và bên thứ ba.
- Một tài khoản dịch vụ có quyền truy cập nhiều môi trường.
- Một hạ tầng dùng chung phục vụ nhiều đơn vị kinh doanh.

Khi một thành phần dùng chung gặp sự cố, tác động có thể lan sang nhiều dịch vụ. Bản đồ phụ thuộc giúp tổ chức xác định phạm vi ảnh hưởng, ưu tiên khôi phục và tránh đánh giá thấp rủi ro tập trung.

```mermaid
flowchart TD
    A[Dịch vụ bán hàng trực tuyến] --> B[Ứng dụng thương mại điện tử]
    B --> C[Cơ sở dữ liệu khách hàng và đơn hàng]
    B --> D[Dịch vụ định danh]
    B --> E[Cổng thanh toán bên thứ ba]
    B --> F[Nền tảng đám mây]
    F --> C
    G[Đơn vị kinh doanh] --> A
    H[Đội công nghệ] --> B
    H --> D
    I[Nhà cung cấp] --> E
    I --> F
```

Sơ đồ chỉ là mô hình khái niệm. Trong thực tế, tổ chức cần ghi nhận định danh các thành phần, chủ sở hữu, giao diện và luồng dữ liệu trong công cụ hoặc hồ sơ có thể cập nhật.

## 9. Tài sản tại nhà cung cấp và môi trường đám mây

Tài sản không nhất thiết nằm trong cơ sở vật chất hoặc dưới quyền quản trị kỹ thuật trực tiếp của tổ chức. Dịch vụ SaaS, nền tảng đám mây, dịch vụ xử lý dữ liệu và thiết bị thuê có thể chứa hoặc tác động đến tài sản của tổ chức.

### 9.1. Quyền sở hữu, quyền kiểm soát và trách nhiệm

Khi sử dụng dịch vụ bên ngoài, cần phân biệt:

- Quyền sở hữu pháp lý đối với dữ liệu, phần mềm hoặc thiết bị.
- Quyền sử dụng theo hợp đồng hoặc giấy phép.
- Quyền cấu hình và vận hành kỹ thuật.
- Trách nhiệm bảo vệ dữ liệu và dịch vụ.
- Quyền kiểm tra, yêu cầu bằng chứng và chấm dứt dịch vụ.

Nhà cung cấp có thể vận hành hạ tầng nhưng tổ chức vẫn chịu trách nhiệm về mục đích sử dụng dữ liệu, lựa chọn nhà cung cấp, cấu hình thuộc phạm vi kiểm soát và quyết định rủi ro của mình. Hợp đồng cần xác định rõ vai trò, trách nhiệm, địa điểm xử lý, nhà thầu phụ, thông báo sự cố, lưu giữ, trả lại và xóa dữ liệu.

### 9.2. Shared responsibility trong đám mây

Mô hình trách nhiệm chia sẻ (shared responsibility model) phân định phần việc giữa nhà cung cấp dịch vụ đám mây và khách hàng. Phạm vi cụ thể tùy loại dịch vụ:

| Lớp | Trách nhiệm thường gặp của nhà cung cấp | Trách nhiệm thường gặp của khách hàng |
|---|---|---|
| Hạ tầng vật lý | Bảo vệ trung tâm dữ liệu, thiết bị và môi trường vật lý | Xem xét bảo đảm nhà cung cấp, lựa chọn vùng và cấu hình dịch vụ |
| Nền tảng và dịch vụ | Vận hành các thành phần nền tảng theo mô hình dịch vụ | Cấu hình, quản lý tài khoản, phân quyền và sử dụng dịch vụ an toàn theo phạm vi |
| Dữ liệu | Cung cấp cơ chế lưu trữ và bảo vệ theo hợp đồng | Xác định mục đích, phân loại, quyền truy cập, mã hóa và lưu giữ phù hợp |
| Danh tính và cấu hình | Cung cấp công cụ và cơ chế quản lý | Quản lý danh tính, bí mật, khóa, quyền và cấu hình do khách hàng kiểm soát |
| Ứng dụng | Có thể cung cấp nền tảng hoặc phần mềm | Quản lý mã, cấu hình ứng dụng, dữ liệu và quyền sử dụng tùy mô hình |

Bảng này chỉ mang tính khái quát; trách nhiệm thực tế phải căn cứ vào hợp đồng, kiến trúc và mô hình IaaS, PaaS hoặc SaaS cụ thể. Asset register nên ghi nhà cung cấp, dịch vụ, vùng triển khai, dữ liệu liên quan, owner nội bộ và trách nhiệm vận hành.

### 9.3. Rủi ro tập trung và phương án thoát

Nếu nhiều dịch vụ trọng yếu cùng phụ thuộc một nhà cung cấp, vùng đám mây hoặc nền tảng định danh, sự cố có thể gây tác động đồng thời. Tổ chức cần nhận diện rủi ro tập trung, đánh giá khả năng thay thế, tính di chuyển dữ liệu và phương án thoát (exit plan). Kế hoạch cần xem xét định dạng dữ liệu, thời gian chuyển đổi, chi phí, quyền truy cập trong giai đoạn chuyển tiếp và bằng chứng xóa dữ liệu sau khi chấm dứt.

## 10. Kiểm soát truy cập và sử dụng tài sản

Tài sản chỉ nên được sử dụng cho mục đích được phê duyệt và bởi người hoặc hệ thống có quyền phù hợp. Quản trị tài sản cần liên kết với quản trị danh tính và truy cập (IAM).

Các yêu cầu cơ bản gồm:

- Xác định chủ sở hữu phê duyệt quyền truy cập.
- Cấp quyền theo vai trò và nhu cầu công việc, áp dụng đặc quyền tối thiểu.
- Dùng tài khoản định danh riêng; hạn chế tài khoản dùng chung.
- Bảo vệ tài khoản đặc quyền, khóa API và thông tin xác thực dịch vụ.
- Rà soát quyền định kỳ và khi thay đổi vị trí, nhiệm vụ hoặc hợp đồng.
- Thu hồi quyền ngay khi không còn nhu cầu hoặc khi tài sản được chuyển giao.
- Ghi nhật ký và giám sát thao tác quan trọng.
- Phân tách nhiệm vụ đối với hoạt động nhạy cảm như phê duyệt, xuất dữ liệu và thay đổi cấu hình.

Quyền truy cập cần gắn với tài sản cụ thể và người phê duyệt có thẩm quyền. Việc nhân viên thuộc một phòng ban không tự động cho phép họ truy cập mọi tài sản của phòng ban đó.

## 11. Rà soát và duy trì chất lượng danh mục tài sản

Danh mục tài sản nhanh chóng mất giá trị nếu không được cập nhật. Tổ chức cần xác định chủ sở hữu dữ liệu, nguồn cập nhật, tần suất rà soát và sự kiện kích hoạt.

### 11.1. Sự kiện kích hoạt cập nhật

- Mua, thuê, phát triển hoặc triển khai tài sản mới.
- Thay đổi chủ sở hữu, đơn vị sử dụng hoặc vị trí.
- Thay đổi kiến trúc, cấu hình, môi trường hoặc phiên bản.
- Thêm luồng dữ liệu, tích hợp hoặc nhà cung cấp mới.
- Thay đổi mục đích, phân loại hoặc thời hạn lưu giữ dữ liệu.
- Phát sinh sự cố, phát hiện kiểm toán hoặc rủi ro mới.
- Tạm ngừng, chuyển giao, thay thế hoặc thanh lý tài sản.
- Thay đổi nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu kinh doanh.

### 11.2. Tần suất xác nhận

Tần suất rà soát nên dựa trên mức độ trọng yếu và tốc độ thay đổi. Tài sản trọng yếu, dữ liệu nhạy cảm và dịch vụ phụ thuộc nhiều bên có thể cần xác nhận thường xuyên hơn. Tài sản ít quan trọng có thể rà soát theo chu kỳ dài hơn nếu có nguồn tự động đáng tin cậy và không có thay đổi đáng kể.

Chủ sở hữu cần xác nhận thông tin quan trọng như mục đích, phân loại, owner, vị trí, phụ thuộc và trạng thái. Các bản ghi không được xác nhận, không có owner hoặc có thông tin mâu thuẫn cần được đưa vào danh sách xử lý thay vì mặc định là chính xác.

### 11.3. Quản lý chất lượng dữ liệu tài sản

Chất lượng asset register có thể được đánh giá theo:

- **Đầy đủ:** tỷ lệ tài sản trong phạm vi đã được ghi nhận.
- **Chính xác:** mức độ khớp giữa bản ghi và thực tế.
- **Duy nhất:** tỷ lệ bản ghi không bị trùng lặp.
- **Có trách nhiệm:** tỷ lệ tài sản trọng yếu có owner và custodian.
- **Cập nhật:** tỷ lệ bản ghi được xác nhận trong kỳ.
- **Có liên kết:** tỷ lệ tài sản trọng yếu liên kết được với dịch vụ, dữ liệu, rủi ro và kiểm soát.
- **Có thể truy vết:** khả năng xem lịch sử thay đổi và bằng chứng phê duyệt.

## 12. Đo lường hiệu quả asset governance

Chỉ số giúp lãnh đạo biết danh mục tài sản có đáng tin cậy và cơ chế quản trị có hoạt động hay không. Một số chỉ số tham khảo:

| Mục tiêu | Chỉ số | Ý nghĩa |
|---|---|---|
| Bao phủ tài sản | Tỷ lệ tài sản trong phạm vi đã được đăng ký | Đánh giá mức độ đầy đủ của danh mục |
| Trách nhiệm rõ ràng | Tỷ lệ tài sản trọng yếu có asset owner được xác nhận | Phát hiện tài sản không có người chịu trách nhiệm |
| Cập nhật đúng kỳ | Tỷ lệ bản ghi được owner xác nhận trong thời hạn | Đánh giá tính cập nhật của thông tin |
| Phân loại phù hợp | Tỷ lệ tài sản dữ liệu được phân loại theo tiêu chí | Hỗ trợ lựa chọn mức bảo vệ |
| Quản lý vòng đời | Tỷ lệ tài sản hết hỗ trợ có kế hoạch xử lý | Theo dõi rủi ro công nghệ lỗi thời |
| Kiểm soát truy cập | Tỷ lệ tài sản trọng yếu được rà soát quyền đúng kỳ | Đánh giá việc quản lý truy cập |
| Thanh lý an toàn | Tỷ lệ tài sản ngừng sử dụng có bằng chứng thu hồi quyền và xử lý dữ liệu | Giảm rủi ro tài sản tồn đọng |
| Quản lý phụ thuộc | Tỷ lệ dịch vụ trọng yếu có bản đồ phụ thuộc cập nhật | Hỗ trợ phân tích tác động và khôi phục |

Mỗi chỉ số cần có định nghĩa, công thức, phạm vi, nguồn dữ liệu, người chịu trách nhiệm, tần suất và ngưỡng cảnh báo. Ví dụ, tỷ lệ tài sản trọng yếu có owner được xác nhận phải xác định mẫu số là các tài sản nào và “được xác nhận” có nghĩa là owner đã kiểm tra những trường nào. Không nên chỉ tối ưu số lượng bản ghi vì có thể tạo danh mục lớn nhưng trùng lặp hoặc không phản ánh thực tế.

## 13. Ví dụ: quản trị tài sản cho dịch vụ CRM

Một doanh nghiệp sử dụng dịch vụ CRM trên nền tảng SaaS để lưu hồ sơ khách hàng, lịch sử giao dịch và yêu cầu hỗ trợ. Dịch vụ được tích hợp với hệ thống bán hàng, nền tảng gửi email và kho dữ liệu phân tích. Nhà cung cấp vận hành nền tảng, còn doanh nghiệp quản lý tài khoản, dữ liệu và cấu hình thuộc phạm vi khách hàng.

### 13.1. Nhận diện và phân công

Doanh nghiệp ghi nhận CRM là một dịch vụ trọng yếu, liên kết các tài sản thành phần: dữ liệu khách hàng, tài khoản người dùng, API tích hợp, cấu hình quy trình, hợp đồng SaaS và báo cáo xuất dữ liệu. Lãnh đạo đơn vị chăm sóc khách hàng được chỉ định làm service/asset owner; data owner phụ trách yêu cầu dữ liệu; đội công nghệ là custodian đối với cấu hình và tích hợp; bộ phận mua sắm quản lý hợp đồng; GRC hỗ trợ phương pháp và theo dõi rủi ro.

### 13.2. Phân loại và đánh giá

Dữ liệu khách hàng được phân loại theo chính sách dữ liệu. Dịch vụ được đánh giá mức độ trọng yếu dựa trên tác động nếu gián đoạn, số quy trình phụ thuộc và khả năng sử dụng kênh thay thế. Rủi ro được nhận diện gồm truy cập trái phép, xuất dữ liệu hàng loạt, cấu hình chia sẻ sai và gián đoạn do nhà cung cấp.

### 13.3. Kiểm soát và bằng chứng

- Quyền truy cập được cấp theo vai trò và phê duyệt bởi chủ sở hữu.
- Tài khoản quản trị sử dụng xác thực mạnh và được rà soát định kỳ.
- API key được lưu trong kho bí mật được phê duyệt và có lịch xoay vòng.
- Cấu hình chia sẻ và tích hợp được kiểm tra trước khi thay đổi.
- Nhật ký truy cập và xuất dữ liệu được giám sát.
- Hợp đồng quy định trách nhiệm bảo vệ, thông báo sự cố, hỗ trợ điều tra và xóa dữ liệu khi chấm dứt.
- Kế hoạch xuất và chuyển dữ liệu được kiểm tra để giảm phụ thuộc nhà cung cấp.

Bằng chứng gồm asset register, danh mục dữ liệu, phê duyệt quyền, cấu hình, nhật ký, kết quả rà soát, hồ sơ nhà cung cấp và kế hoạch thoát. Khi dịch vụ thay đổi hoặc nhà cung cấp gặp sự cố, owner có thể xác định các tài sản và quy trình bị ảnh hưởng để đánh giá rủi ro và đưa ra quyết định.

## 14. Những sai lầm thường gặp

- **Chỉ kiểm kê phần cứng:** bỏ sót dữ liệu, phần mềm, dịch vụ, tài khoản, API và phụ thuộc bên thứ ba.
- **Coi asset register là danh sách tĩnh:** không cập nhật khi triển khai, thay đổi hoặc thanh lý.
- **Không chỉ định owner:** không ai chịu trách nhiệm xác nhận giá trị, phân loại và yêu cầu bảo vệ.
- **Nhầm owner với operator:** đội kỹ thuật vận hành bị giao cả trách nhiệm quyết định nghiệp vụ mà không có quyền tương ứng.
- **Đánh giá giá trị chỉ theo chi phí mua:** bỏ qua tác động về dữ liệu, khách hàng, pháp lý và hoạt động liên tục.
- **Không liên kết tài sản với dịch vụ:** khó xác định tác động lan truyền khi một thành phần gặp sự cố.
- **Không quản lý tài sản đám mây và SaaS:** không biết dữ liệu ở đâu, ai cấu hình và nhà cung cấp chịu trách nhiệm phần nào.
- **Bỏ sót tài sản tạm thời:** môi trường thử nghiệm, bản sao dữ liệu, thiết bị thuê và tài khoản dự án không được quản lý.
- **Không thu hồi quyền khi thanh lý:** tài khoản, khóa hoặc bản sao dữ liệu vẫn còn hoạt động sau khi tài sản ngừng sử dụng.
- **Không có bằng chứng xác nhận:** danh mục ghi owner nhưng người đó chưa từng rà soát hoặc xác nhận thông tin.
- **Duy trì bản ghi trùng lặp:** nhiều nguồn dữ liệu mâu thuẫn làm sai lệch báo cáo và quyết định.

## 15. Tự kiểm tra mức độ trưởng thành của asset governance

Khi rà soát chương trình quản trị tài sản, hãy tự hỏi:

- Phạm vi có bao phủ dữ liệu, phần cứng, phần mềm, dịch vụ, tài khoản và tài sản tại bên thứ ba không?
- Mỗi tài sản trọng yếu có định danh duy nhất và mục đích rõ ràng không?
- Có asset owner và custodian được chỉ định, với trách nhiệm phân biệt rõ không?
- Tài sản có được phân loại theo độ nhạy cảm và mức độ trọng yếu không?
- Danh mục có liên kết tài sản với dịch vụ, dữ liệu, rủi ro, kiểm soát và nhà cung cấp không?
- Có nguồn dữ liệu và quy trình cập nhật khi tài sản thay đổi không?
- Quyền truy cập có được phê duyệt, rà soát và thu hồi theo vòng đời không?
- Tài sản hết hỗ trợ hoặc không còn nhu cầu có kế hoạch thay thế hoặc thanh lý không?
- Việc xóa dữ liệu, thu hồi quyền và chấm dứt dịch vụ có bằng chứng không?
- Chỉ số có phản ánh độ đầy đủ, chính xác, cập nhật và khả năng truy vết của danh mục không?

Asset governance tạo nền tảng để tổ chức hiểu rõ tài sản nào hỗ trợ mục tiêu, ai chịu trách nhiệm và mức bảo vệ nào cần thiết. Khi tài sản được định danh, phân loại, liên kết với rủi ro và quản lý xuyên suốt vòng đời, tổ chức có thể ưu tiên nguồn lực đúng chỗ, giảm khoảng trống trách nhiệm và cung cấp bằng chứng đáng tin cậy cho các quyết định quản trị cũng như kiểm toán.
