# Data inventory

Trong quản trị quyền riêng tư, tổ chức cần biết mình đang thu thập dữ liệu cá nhân nào, dữ liệu thuộc về ai, được dùng cho mục đích gì, đi qua những hệ thống nào, được chia sẻ với bên nào và được lưu giữ trong bao lâu. Nếu các thông tin này nằm rải rác trong tài liệu dự án, hợp đồng, bảng tính và cấu hình hệ thống, tổ chức khó chứng minh rằng hoạt động xử lý dữ liệu được kiểm soát phù hợp. Một yêu cầu truy cập hoặc xóa dữ liệu có thể bị bỏ sót; một nhà cung cấp mới có thể nhận dữ liệu mà chưa được đánh giá; một bản sao lưu có thể tiếp tục lưu dữ liệu quá thời hạn dự kiến.

Data inventory là danh mục có cấu trúc mô tả dữ liệu và hoạt động xử lý dữ liệu trong phạm vi tổ chức. Đối với quản trị quyền riêng tư, danh mục cần giúp tổ chức hiểu dữ liệu cá nhân được thu thập, sử dụng, lưu trữ, truy cập, chia sẻ, chuyển giao, lưu giữ và xóa như thế nào. Data inventory là nền tảng để xác định nghĩa vụ, đánh giá rủi ro quyền riêng tư, quản lý nhà cung cấp, xử lý yêu cầu của chủ thể dữ liệu và cung cấp bằng chứng cho kiểm toán.

Bài học này trình bày khái niệm và phạm vi của data inventory; cách phân biệt danh mục dữ liệu với danh mục tài sản, bản đồ luồng dữ liệu và hồ sơ hoạt động xử lý; các trường thông tin cần ghi nhận; phương pháp khám phá và xác minh dữ liệu; quy trình xây dựng, duy trì danh mục; cùng một ví dụ thực tế về dữ liệu khách hàng trong dịch vụ trực tuyến. Mức độ chi tiết và trường thông tin cụ thể cần được điều chỉnh theo mô hình hoạt động, loại dữ liệu và yêu cầu pháp lý áp dụng cho tổ chức.

## 1. Data inventory là gì?

Data inventory là bản ghi có tổ chức về dữ liệu mà tổ chức sở hữu, kiểm soát, xử lý hoặc có trách nhiệm quản lý. Trong phạm vi quyền riêng tư, trọng tâm là dữ liệu cá nhân và các hoạt động xử lý dữ liệu cá nhân. Danh mục cần cho biết dữ liệu được xử lý ở đâu, vì sao được xử lý, ai có quyền truy cập, được chia sẻ với ai, chịu sự điều chỉnh của yêu cầu nào và khi nào cần xem xét xóa hoặc ẩn danh.

Một mục trong danh mục có thể mô tả một tập dữ liệu, một nhóm dữ liệu trong hệ thống hoặc một hoạt động xử lý cụ thể. Ví dụ:

- Hồ sơ tài khoản khách hàng trong hệ thống quản lý khách hàng.
- Thông tin nhân viên trong hệ thống nhân sự.
- Dữ liệu giao dịch và thanh toán trong nền tảng thương mại điện tử.
- Dữ liệu nhật ký truy cập có thể liên kết với một cá nhân.
- Dữ liệu ứng viên được thu thập qua cổng tuyển dụng.

Một mục inventory tốt không chỉ ghi tên bảng dữ liệu hoặc tên hệ thống. Nó phải mô tả được ngữ cảnh xử lý: dữ liệu được thu thập từ đâu, nhằm mục đích nào, ai quyết định mục đích và phương tiện xử lý, bên nào nhận dữ liệu, thời hạn lưu giữ là bao lâu và biện pháp bảo vệ nào được áp dụng.

Data inventory có thể được tổ chức theo nhiều góc nhìn:

- **Theo hoạt động xử lý:** tuyển dụng, bán hàng, chăm sóc khách hàng, trả lương, tiếp thị, quản lý nhà cung cấp.
- **Theo hệ thống:** CRM, HRIS, ERP, nền tảng phân tích, kho dữ liệu, hệ thống quản lý danh tính.
- **Theo nhóm dữ liệu:** định danh, liên hệ, tài chính, giao dịch, vị trí, dữ liệu thiết bị, dữ liệu nhạy cảm.
- **Theo chủ thể dữ liệu:** khách hàng, nhân viên, ứng viên, người đại diện, người dùng website, nhà cung cấp là cá nhân.
- **Theo vòng đời:** thu thập, sử dụng, chia sẻ, lưu trữ, lưu giữ, lưu trữ dài hạn và xóa.

Tổ chức nên chọn một cấu trúc chính để quản lý, đồng thời cho phép liên kết đến các góc nhìn còn lại. Nếu mỗi đơn vị tự lập một danh sách độc lập mà không có mã định danh chung, dữ liệu dễ bị trùng lặp và khó tổng hợp.

## 2. Vì sao tổ chức cần data inventory?

**Hiểu phạm vi dữ liệu cá nhân.** Danh mục cho thấy tổ chức đang xử lý loại dữ liệu nào, về nhóm chủ thể nào và ở quy mô nào. Đây là cơ sở để nhận diện dữ liệu nhạy cảm, dữ liệu có rủi ro cao và các hoạt động cần xem xét kỹ hơn.

**Xác định nghĩa vụ và trách nhiệm.** Khi biết mục đích, vai trò, địa điểm, bên nhận và thời hạn lưu giữ, tổ chức có thể xác định yêu cầu pháp lý, hợp đồng và chính sách nội bộ cần áp dụng. Danh mục cũng giúp làm rõ đơn vị nghiệp vụ nào chịu trách nhiệm về từng hoạt động.

**Đánh giá rủi ro quyền riêng tư.** Inventory giúp phát hiện thu thập quá mức, sử dụng ngoài mục đích, chia sẻ không cần thiết, lưu giữ quá lâu, truy cập rộng hoặc chuyển dữ liệu qua nhiều bên mà chưa được quản lý.

**Thực hiện quyền của chủ thể dữ liệu.** Khi một cá nhân yêu cầu truy cập, sửa, xóa, hạn chế hoặc phản đối một hoạt động xử lý, tổ chức cần biết dữ liệu liên quan nằm ở hệ thống nào, được chia sẻ với ai và có bản sao nào cần xử lý.

**Quản lý nhà cung cấp và luồng dữ liệu.** Danh mục giúp nhận diện nhà cung cấp xử lý dữ liệu thay mặt tổ chức, bên nhận dữ liệu độc lập, dịch vụ phụ trợ và các luồng chuyển dữ liệu giữa hệ thống hoặc quốc gia.

**Quản lý lưu giữ và xóa dữ liệu.** Tổ chức có thể xác định dữ liệu nào đã hết mục đích, dữ liệu nào cần lưu vì nghĩa vụ hoặc tranh chấp, dữ liệu nào phải được xóa, ẩn danh hoặc đưa vào kho lưu trữ có kiểm soát.

**Chuẩn bị bằng chứng.** Danh mục cung cấp một điểm tham chiếu để kiểm toán, rà soát tuân thủ, đánh giá tác động và chứng minh tổ chức có hiểu biết về hoạt động xử lý dữ liệu.

## 3. Phân biệt data inventory với các hồ sơ liên quan

Data inventory thường liên kết với nhiều loại hồ sơ khác. Chúng có thể dùng chung dữ liệu nền nhưng trả lời những câu hỏi khác nhau.

| Hồ sơ | Câu hỏi chính | Ví dụ nội dung |
|---|---|---|
| Data inventory | Tổ chức có những tập dữ liệu nào, ở đâu, thuộc phạm vi nào và được quản lý ra sao? | Tập dữ liệu khách hàng, hệ thống lưu trữ, chủ sở hữu, phân loại, thời hạn lưu giữ |
| Data flow map | Dữ liệu đi từ đâu đến đâu, qua những thành phần và bên nào? | Website → API → CRM → nhà cung cấp gửi thư điện tử |
| Record of Processing Activities (RoPA) hoặc hồ sơ hoạt động xử lý | Tổ chức xử lý dữ liệu cá nhân cho mục đích nào, theo vai trò và điều kiện nào? | Mục đích, nhóm chủ thể, nhóm dữ liệu, bên nhận, chuyển dữ liệu, thời hạn, biện pháp bảo vệ |
| Asset inventory | Những tài sản công nghệ và thông tin nào cần quản lý? | Máy chủ, ứng dụng, cơ sở dữ liệu, thiết bị, dịch vụ đám mây |
| Data catalog | Dữ liệu có cấu trúc, định nghĩa, nguồn gốc và chất lượng như thế nào? | Tên trường, schema, định nghĩa nghiệp vụ, lineage, chất lượng |
| Privacy risk register | Rủi ro quyền riêng tư nào có thể ảnh hưởng mục tiêu hoặc quyền của cá nhân? | Thu thập quá mức, truy cập trái phép, sử dụng sai mục đích |
| Retention schedule | Dữ liệu được giữ trong bao lâu và khi nào phải xóa hoặc lưu trữ? | Thời hạn theo mục đích, nghĩa vụ lưu trữ, quy tắc xóa |

Các hồ sơ này không nhất thiết phải là những hệ thống riêng biệt. Tổ chức có thể duy trì một nền tảng chung với các góc nhìn hoặc bảng liên kết khác nhau. Điều quan trọng là không đánh đồng một bản ghi tài sản kỹ thuật với một hoạt động xử lý dữ liệu cá nhân. Một hệ thống có thể phục vụ nhiều mục đích xử lý; một mục đích có thể sử dụng dữ liệu từ nhiều hệ thống.

RoPA thường được yêu cầu hoặc khuyến nghị trong một số chế độ bảo vệ dữ liệu. Data inventory có thể cung cấp dữ liệu đầu vào cho RoPA, nhưng không tự động thay thế RoPA nếu pháp luật áp dụng yêu cầu các trường, cách ghi nhận hoặc trách nhiệm cụ thể.

## 4. Xác định phạm vi inventory

Trước khi thu thập, tổ chức cần xác định phạm vi rõ ràng. Nếu phạm vi quá hẹp, các bản sao, hệ thống phụ trợ và nhà cung cấp có thể bị bỏ sót. Nếu phạm vi quá rộng nhưng không có tiêu chí ưu tiên, nhóm triển khai dễ bị quá tải.

### 4.1. Phạm vi tổ chức và hoạt động

Xác định các pháp nhân, đơn vị, chi nhánh, địa điểm, thương hiệu và dịch vụ thuộc phạm vi. Làm rõ tổ chức đang hoạt động với vai trò nào trong từng luồng dữ liệu: bên quyết định mục đích và phương tiện xử lý, bên xử lý thay mặt đơn vị khác, bên đồng quyết định hoặc bên nhận dữ liệu độc lập theo cách phân loại của pháp luật áp dụng.

Liệt kê các hoạt động nghiệp vụ có thể xử lý dữ liệu cá nhân:

- Tiếp thị, bán hàng và quản lý khách hàng tiềm năng.
- Đăng ký tài khoản, xác thực và hỗ trợ người dùng.
- Giao hàng, thanh toán, hoàn tiền và xử lý khiếu nại.
- Tuyển dụng, quản lý nhân sự, chấm công và trả lương.
- Quản lý nhà cung cấp, đối tác và khách đến cơ sở.
- Phân tích hành vi, cá nhân hóa và đo lường hiệu quả.
- Giám sát an ninh, ghi nhật ký và điều tra sự cố.

### 4.2. Phạm vi dữ liệu

Xác định các nhóm dữ liệu cá nhân và dữ liệu có thể liên kết để nhận diện một cá nhân. Một trường dữ liệu riêng lẻ có thể không trực tiếp định danh, nhưng kết hợp với thông tin khác vẫn có thể nhận diện được người đó.

Các nhóm thường gặp:

- Thông tin định danh: họ tên, mã khách hàng, mã nhân viên, số giấy tờ định danh.
- Thông tin liên hệ: địa chỉ, số điện thoại, địa chỉ thư điện tử.
- Thông tin tài khoản: tên đăng nhập, mã định danh trực tuyến, thông tin xác thực.
- Thông tin giao dịch và tài chính: lịch sử mua hàng, hóa đơn, tài khoản thanh toán.
- Dữ liệu vị trí và thiết bị: vị trí, địa chỉ IP, mã thiết bị, cookie hoặc định danh trực tuyến.
- Dữ liệu hành vi: lịch sử truy cập, lựa chọn, tương tác và sở thích.
- Dữ liệu nhân sự: hồ sơ việc làm, đánh giá, chấm công và thông tin phúc lợi.
- Dữ liệu nhạy cảm hoặc có mức độ bảo vệ cao theo pháp luật áp dụng: có thể gồm dữ liệu sức khỏe, sinh trắc học, tài chính hoặc các loại dữ liệu khác được luật xác định.

Không nên chỉ dựa vào tên trường để kết luận dữ liệu có nhạy cảm hay không. Cần xem nội dung, khả năng liên kết, mục đích sử dụng, nhóm chủ thể và yêu cầu pháp luật áp dụng.

### 4.3. Phạm vi hệ thống và bên thứ ba

Bao gồm hệ thống chính, hệ thống tích hợp, môi trường thử nghiệm có dữ liệu thật, thiết bị đầu cuối, kho lưu trữ, bản sao lưu, công cụ phân tích, nền tảng hỗ trợ và dịch vụ thuê ngoài. Xác định cả luồng dữ liệu thủ công qua bảng tính, thư điện tử, tệp tải xuống và thiết bị di động nếu chúng nằm trong hoạt động xử lý.

Nhà cung cấp có thể xử lý dữ liệu thông qua dịch vụ lưu trữ, gửi tin nhắn, thanh toán, phân tích, tuyển dụng, hỗ trợ khách hàng hoặc sao lưu. Cần ghi nhận nhà cung cấp trực tiếp và các nhà thầu phụ quan trọng nếu có thông tin.

### 4.4. Phạm vi thời gian

Ghi rõ inventory phản ánh tình trạng tại thời điểm nào. Một bản ghi có thể được đánh dấu đang hoạt động, sắp triển khai, tạm dừng, đã ngừng hoặc đang trong giai đoạn xóa dữ liệu. Khi dịch vụ thay đổi, danh mục phải được cập nhật để phản ánh thời điểm hiệu lực.

## 5. Những trường thông tin nên có

Không có một mẫu duy nhất phù hợp với mọi tổ chức. Tuy nhiên, một data inventory phục vụ quyền riêng tư thường cần các nhóm trường sau:

| Nhóm trường | Trường thông tin gợi ý | Mục đích |
|---|---|---|
| Định danh | Mã bản ghi, tên tập dữ liệu hoặc hoạt động, mô tả, trạng thái, phiên bản | Tra cứu và quản lý thay đổi |
| Chủ thể dữ liệu | Khách hàng, nhân viên, ứng viên, người dùng, người đại diện | Xác định nhóm cá nhân liên quan |
| Loại dữ liệu | Danh mục trường, phân loại, mức nhạy cảm, khả năng định danh | Hiểu dữ liệu được xử lý |
| Mục đích | Mục đích cụ thể, kết quả nghiệp vụ, mục đích phụ | Kiểm tra tính cần thiết và giới hạn sử dụng |
| Cơ sở xử lý | Căn cứ pháp lý hoặc điều kiện xử lý áp dụng, hồ sơ chứng minh | Xác định tính hợp lệ của hoạt động |
| Nguồn dữ liệu | Cá nhân, đơn vị nội bộ, nguồn công khai, đối tác, hệ thống khác | Truy vết nguồn gốc và thông báo |
| Vòng đời | Thời điểm thu thập, sử dụng, cập nhật, lưu trữ, lưu giữ và xóa | Quản lý dữ liệu từ đầu đến cuối |
| Hệ thống và vị trí | Ứng dụng, cơ sở dữ liệu, vùng lưu trữ, môi trường, bản sao | Xác định nơi dữ liệu tồn tại |
| Luồng và bên nhận | Hệ thống nguồn/đích, bên nhận, nhà xử lý, nhà thầu phụ, mục đích chia sẻ | Kiểm soát chia sẻ và chuyển dữ liệu |
| Chuyển dữ liệu | Quốc gia hoặc vùng nhận, loại dữ liệu, cơ chế và điều kiện chuyển | Đánh giá yêu cầu chuyển dữ liệu |
| Trách nhiệm | Đơn vị nghiệp vụ, chủ sở hữu dữ liệu, người quản lý hệ thống, đầu mối quyền riêng tư | Xác định trách nhiệm cập nhật và phê duyệt |
| Bảo vệ | Kiểm soát truy cập, mã hóa, nhật ký, sao lưu, phân tách môi trường | Hiểu biện pháp bảo vệ |
| Nghĩa vụ và rủi ro | Yêu cầu áp dụng, đánh giá tác động, rủi ro liên quan, ngoại lệ | Liên kết với quản trị và tuân thủ |
| Bằng chứng | Hợp đồng, thông báo quyền riêng tư, cấu hình, biên bản rà soát, hồ sơ đánh giá | Hỗ trợ kiểm tra và kiểm toán |

### 5.1. Ghi mục đích xử lý đủ cụ thể

Mục đích nên mô tả kết quả mà tổ chức muốn đạt được, chẳng hạn “xử lý đơn hàng và giao sản phẩm” hoặc “quản lý hồ sơ ứng viên cho vị trí tuyển dụng”. Các mô tả như “phục vụ hoạt động kinh doanh”, “cải thiện dịch vụ” hoặc “quản lý dữ liệu” thường quá rộng để đánh giá tính cần thiết và giới hạn sử dụng.

Nếu một tập dữ liệu được dùng cho nhiều mục đích, hãy ghi từng mục đích và chỉ ra trường dữ liệu nào cần cho từng mục đích. Ví dụ, địa chỉ giao hàng cần cho việc giao sản phẩm; lịch sử mua hàng có thể được dùng cho phân tích, nhưng việc sử dụng để quảng cáo cá nhân hóa cần được đánh giá riêng.

### 5.2. Ghi cơ sở xử lý và thông tin minh bạch

Ghi lại cơ sở pháp lý hoặc điều kiện cho phép xử lý theo chế độ pháp luật áp dụng. Không mặc định mọi hoạt động đều dựa trên sự đồng ý. Tùy bối cảnh, cơ sở có thể liên quan đến thực hiện hợp đồng, nghĩa vụ pháp lý, lợi ích hợp pháp hoặc một căn cứ khác được luật công nhận.

Nếu sử dụng sự đồng ý, cần liên kết đến bằng chứng và cơ chế quản lý trạng thái đồng ý, phạm vi, mục đích, thời điểm, phiên bản thông báo và cách rút lại khi áp dụng. Nếu sử dụng căn cứ khác, cần lưu phân tích và bằng chứng phù hợp. Data inventory ghi nhận thông tin để truy vết; bộ phận pháp chế hoặc quyền riêng tư xác nhận cách áp dụng theo luật.

### 5.3. Ghi thời hạn lưu giữ

Thời hạn lưu giữ cần gắn với mục đích, nghĩa vụ lưu trữ, hợp đồng và nhu cầu vận hành. Tránh ghi “lưu vô thời hạn” hoặc “theo chính sách” nếu không có liên kết đến một quy tắc cụ thể.

Có thể ghi thời hạn theo một trong các cách:

- Khoảng thời gian kể từ một sự kiện, ví dụ 24 tháng kể từ khi tài khoản đóng.
- Khoảng thời gian sau khi hoàn thành mục đích, nếu không còn nghĩa vụ lưu giữ khác.
- Thời hạn theo luật, hợp đồng hoặc quy định nội bộ có tham chiếu cụ thể.
- Điều kiện rà soát khi thời hạn chưa thể xác định chính xác.

Phải xét cả bản sao, bản xuất, bản sao lưu, nhật ký và dữ liệu ở nhà cung cấp. Xóa khỏi hệ thống chính không đồng nghĩa dữ liệu đã biến mất khỏi toàn bộ môi trường.

## 6. Cách khám phá dữ liệu và thu thập thông tin

Data inventory cần kết hợp phỏng vấn, rà soát tài liệu, kiểm tra hệ thống và xác minh với các đơn vị chịu trách nhiệm. Chỉ dùng bảng hỏi thường không đủ vì người trả lời có thể không biết dữ liệu đang được sao chép hoặc xử lý trong dịch vụ phụ trợ.

### 6.1. Phỏng vấn đơn vị nghiệp vụ

Trao đổi với chủ quy trình và người trực tiếp vận hành để hiểu:

- Quy trình bắt đầu ở đâu và dữ liệu được thu thập khi nào.
- Cá nhân cung cấp dữ liệu trực tiếp hay dữ liệu đến từ nguồn khác.
- Dữ liệu nào là bắt buộc, dữ liệu nào là tùy chọn.
- Mục đích sử dụng chính và các mục đích phụ.
- Ai được truy cập, ai nhận dữ liệu và vì sao.
- Dữ liệu được xuất, tải xuống hoặc chia sẻ qua công cụ nào.
- Khi nào dữ liệu không còn cần thiết và cách xử lý sau đó.

### 6.2. Rà soát tài liệu và hợp đồng

Nguồn tham khảo có thể gồm biểu mẫu thu thập, thông báo quyền riêng tư, điều khoản dịch vụ, hợp đồng nhà cung cấp, thỏa thuận xử lý dữ liệu, quy trình nghiệp vụ, sơ đồ kiến trúc, hồ sơ đánh giá tác động và quy định lưu giữ. Tài liệu cho biết hoạt động dự kiến; cần đối chiếu với cách vận hành thực tế.

### 6.3. Khảo sát hệ thống và luồng dữ liệu

Làm việc với nhóm CNTT, kiến trúc, dữ liệu và an toàn thông tin để xác định:

- Cơ sở dữ liệu, bảng, bucket, kho tệp và ứng dụng có dữ liệu cá nhân.
- Tích hợp API, hàng đợi, pipeline dữ liệu và luồng đồng bộ.
- Bản sao môi trường kiểm thử, báo cáo, phân tích và kho dữ liệu.
- Bản sao lưu, nhật ký, dữ liệu tạm và tệp xuất.
- Vị trí lưu trữ, khu vực xử lý và quyền truy cập.
- Nhà cung cấp và nhà thầu phụ có thể truy cập hoặc lưu dữ liệu.

Công cụ khám phá dữ liệu có thể giúp nhận diện mẫu dữ liệu trong cơ sở dữ liệu hoặc kho tệp. Kết quả tự động cần được con người xác minh vì tên trường hoặc mẫu dữ liệu có thể gây nhận diện sai, đồng thời công cụ quét cũng có thể bỏ sót dữ liệu mã hóa, dữ liệu phi cấu trúc hoặc dữ liệu nằm trong tệp đính kèm.

### 6.4. Xác minh với bên liên quan

Gửi bản nháp cho chủ sở hữu quy trình, chủ sở hữu hệ thống, bộ phận quyền riêng tư, pháp chế và an toàn thông tin để xác nhận. Với hoạt động có nhà cung cấp, cần đối chiếu hợp đồng và tài liệu mô tả dịch vụ; khi cần, yêu cầu nhà cung cấp xác nhận vị trí, bên nhận phụ, thời hạn và quy trình xóa dữ liệu.

Mỗi trường nên có nguồn bằng chứng hoặc người xác nhận. Nếu thông tin chưa rõ, đánh dấu “chưa xác minh”, chỉ rõ người chịu trách nhiệm và thời hạn làm rõ. Không nên điền giá trị suy đoán để làm cho danh mục trông đầy đủ.

## 7. Quy trình xây dựng data inventory

Một quy trình triển khai có thể gồm các bước:

1. **Xác định mục tiêu:** Nêu lý do lập inventory, quyết định cần hỗ trợ và tiêu chí hoàn thành.
2. **Chốt phạm vi:** Xác định pháp nhân, đơn vị, quy trình, hệ thống, nhóm chủ thể và khoảng thời gian.
3. **Thiết kế mẫu và quy tắc:** Thống nhất định nghĩa trường, phân loại dữ liệu, trạng thái, mã định danh và cách ghi bằng chứng.
4. **Lập danh sách hoạt động xử lý:** Thu thập các quy trình có thể sử dụng dữ liệu cá nhân từ đơn vị nghiệp vụ.
5. **Khám phá hệ thống và luồng:** Đối chiếu tài liệu với kiến trúc, tích hợp, kho lưu trữ, bản sao và nhà cung cấp.
6. **Ghi nhận dữ liệu và mục đích:** Xác định nhóm dữ liệu, nguồn, chủ thể, mục đích, cơ sở xử lý và mức độ nhạy cảm.
7. **Ghi nhận bên nhận và vị trí:** Mô tả chia sẻ nội bộ, nhà xử lý, nhà thầu phụ và chuyển dữ liệu qua biên giới nếu có.
8. **Xác định vòng đời:** Ghi thời hạn lưu giữ, quy tắc rà soát, lưu trữ và xóa.
9. **Đánh giá bảo vệ và nghĩa vụ:** Liên kết kiểm soát, hợp đồng, thông báo, đánh giá tác động và yêu cầu áp dụng.
10. **Xác minh và phê duyệt:** Chủ sở hữu quy trình và các chức năng liên quan xác nhận nội dung.
11. **Xử lý khoảng trống:** Giao người phụ trách, thời hạn và hành động cho các trường chưa rõ hoặc phát hiện ngoài dự kiến.
12. **Công bố và duy trì:** Phát hành phiên bản, quản lý quyền truy cập, cập nhật khi thay đổi và rà soát định kỳ.

Không nhất thiết phải khảo sát mọi hệ thống cùng lúc. Có thể ưu tiên hoạt động xử lý dữ liệu nhạy cảm, quy mô lớn, liên quan trẻ em hoặc nhóm dễ bị tổn thương, có chuyển dữ liệu, sử dụng công nghệ mới, xử lý bởi nhiều nhà cung cấp hoặc có rủi ro cao đối với cá nhân.

## 8. Ví dụ: Data inventory cho dịch vụ bán hàng trực tuyến

Một doanh nghiệp bán hàng qua website và ứng dụng di động. Khách hàng tạo tài khoản, đặt hàng, thanh toán, nhận thông báo và liên hệ bộ phận hỗ trợ. Dữ liệu được lưu trong CRM, hệ thống đơn hàng, nền tảng thanh toán, dịch vụ giao hàng và công cụ gửi thư điện tử.

Một mục inventory có thể ghi như sau:

| Trường | Giá trị minh họa |
|---|---|
| Mã bản ghi | DI-CUS-001 |
| Hoạt động | Quản lý tài khoản và xử lý đơn hàng |
| Nhóm chủ thể | Khách hàng và người nhận hàng |
| Nhóm dữ liệu | Họ tên, số điện thoại, thư điện tử, địa chỉ giao hàng, mã khách hàng, lịch sử đơn hàng |
| Mục đích | Tạo tài khoản, xác nhận đơn, giao hàng, hỗ trợ khách hàng và xử lý đổi trả |
| Nguồn | Khách hàng nhập trên website hoặc ứng dụng |
| Hệ thống | Website/app, API, hệ thống đơn hàng, CRM, kho dữ liệu vận hành |
| Bên nhận | Đơn vị giao hàng, nhà cung cấp gửi thông báo và các đơn vị hỗ trợ có thẩm quyền |
| Vị trí xử lý | Ghi theo vùng lưu trữ thực tế của từng hệ thống và nhà cung cấp |
| Thời hạn lưu giữ | Theo mục đích, nghĩa vụ kế toán/hợp đồng và lịch lưu giữ được phê duyệt |
| Bảo vệ | Phân quyền theo vai trò, mã hóa khi truyền, nhật ký truy cập, rà soát quyền |
| Chủ sở hữu nghiệp vụ | Đơn vị thương mại điện tử |
| Chủ sở hữu hệ thống | Nhóm nền tảng số |
| Bằng chứng | Biểu mẫu đăng ký, thông báo quyền riêng tư, hợp đồng nhà cung cấp, cấu hình và lịch lưu giữ |

Một sơ đồ luồng dữ liệu đơn giản:

\`\`\`mermaid
flowchart LR
    A["Khách hàng"] --> B["Website / Ứng dụng"]
    B --> C["API và hệ thống đơn hàng"]
    C --> D["CRM"]
    C --> E["Nhà cung cấp thanh toán"]
    C --> F["Đơn vị giao hàng"]
    D --> G["Dịch vụ gửi thông báo"]
    C --> H["Kho dữ liệu vận hành"]
\`\`\`

Sơ đồ giúp nhìn thấy các điểm chuyển dữ liệu nhưng chưa thay thế inventory. Với từng mũi tên, tổ chức vẫn cần xác định loại dữ liệu, mục đích, bên chịu trách nhiệm, điều kiện chia sẻ, vị trí và thời hạn.

Khi rà soát ví dụ, nhóm có thể phát hiện rằng dữ liệu đơn hàng được sao chép sang kho phân tích để đo lường hành vi. Mục đích phân tích cần được ghi riêng, xác định trường dữ liệu thực sự cần thiết và đánh giá xem có thể dùng dữ liệu tổng hợp hoặc ẩn danh hay không. Nếu địa chỉ và số điện thoại không cần cho phân tích, chúng không nên được đưa vào tập dữ liệu chỉ vì thuận tiện.

Nhóm cũng cần kiểm tra dữ liệu ở môi trường thử nghiệm, tệp xuất cho chăm sóc khách hàng và bản sao lưu. Nếu có dữ liệu thật trong môi trường kiểm thử, inventory phải thể hiện việc xử lý đó và các biện pháp bảo vệ tương ứng.

## 9. Sử dụng inventory trong quản trị quyền riêng tư

### 9.1. Kiểm tra tính cần thiết và giảm thiểu dữ liệu

Với từng mục đích, xác định dữ liệu nào thực sự cần thiết. Nếu một trường không phục vụ mục đích đã xác định hoặc không có căn cứ xử lý phù hợp, tổ chức cần xem xét ngừng thu thập, loại bỏ trường, giảm độ chi tiết hoặc thay bằng dữ liệu tổng hợp.

Inventory cũng giúp nhận diện việc sử dụng lại dữ liệu. Một tập dữ liệu được thu thập để giao hàng không mặc nhiên có thể dùng cho quảng cáo, chấm điểm hoặc phân tích hành vi. Mục đích mới cần được đánh giá về tính tương thích, cơ sở xử lý, minh bạch và quyền của cá nhân theo luật áp dụng.

### 9.2. Hỗ trợ quản lý quyền của chủ thể dữ liệu

Khi nhận yêu cầu của cá nhân, tổ chức có thể dùng inventory để xác định:

- Hệ thống và tập dữ liệu có thể chứa thông tin của người đó.
- Đơn vị chịu trách nhiệm tìm kiếm và xác minh.
- Bên nhận hoặc nhà xử lý cần được thông báo hoặc phối hợp.
- Dữ liệu nào phải giữ lại theo nghĩa vụ hoặc căn cứ hợp lệ khác.
- Bằng chứng cần lưu về yêu cầu, xác minh, hành động và phản hồi.

Inventory không tự thực hiện việc truy xuất hoặc xóa. Nó cung cấp bản đồ phạm vi để quy trình xử lý yêu cầu có thể tìm đúng nơi và kiểm tra kết quả.

### 9.3. Hỗ trợ đánh giá tác động quyền riêng tư

Inventory cung cấp dữ liệu đầu vào để đánh giá rủi ro đối với cá nhân: loại dữ liệu, số lượng chủ thể, mục đích, công nghệ, mức độ liên kết, vị trí, bên nhận, thời hạn và kiểm soát. Hoạt động có dữ liệu nhạy cảm, quy mô lớn, giám sát có hệ thống, lập hồ sơ hoặc chia sẻ rộng có thể cần đánh giá sâu hơn theo tiêu chí của tổ chức và pháp luật áp dụng.

Khi đánh giá tác động hoàn tất, liên kết kết quả và hành động giảm thiểu về mục inventory tương ứng. Nếu quy trình hoặc hệ thống thay đổi, nhóm quyền riêng tư cần xem xét liệu đánh giá trước đây còn phù hợp không.

### 9.4. Quản lý nhà cung cấp và chuyển dữ liệu

Inventory giúp lập danh sách nhà cung cấp có quyền truy cập hoặc lưu dữ liệu cá nhân. Với mỗi bên, ghi loại dữ liệu, mục đích, vai trò, địa điểm xử lý, nhà thầu phụ, thời hạn, cơ chế bảo vệ, điều khoản hợp đồng và cách kết thúc dịch vụ.

Khi dữ liệu được chuyển qua biên giới, cần ghi nhận điểm xuất phát, nơi nhận, bên nhận, loại dữ liệu, mục đích, cơ chế hoặc điều kiện chuyển và bằng chứng đánh giá theo yêu cầu áp dụng. Không suy ra vị trí dữ liệu chỉ từ địa chỉ đăng ký của nhà cung cấp; cần xác minh vùng lưu trữ, vùng hỗ trợ và các dịch vụ phụ trợ.

### 9.5. Quản lý lưu giữ và xóa

Inventory liên kết dữ liệu với lịch lưu giữ. Khi hết thời hạn, tổ chức cần xác định cách xóa, ẩn danh hoặc hạn chế xử lý. Quy trình phải xét dữ liệu chính, bản sao, bản xuất, nhật ký, bản sao lưu và dữ liệu ở nhà cung cấp.

Nếu bản sao lưu không thể xóa riêng ngay lập tức, cần có quy tắc được phê duyệt về cách cô lập, hạn chế sử dụng, thời điểm ghi đè và xử lý khi khôi phục. Không nên mô tả một tập dữ liệu là “đã xóa” nếu bản sao vẫn có thể được truy cập và sử dụng như dữ liệu hoạt động.

## 10. Quản trị, vai trò và quyền truy cập

Data inventory là tài sản quản trị chung, nhưng từng trường thông tin cần có người chịu trách nhiệm. Có thể phân công như sau:

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu quy trình nghiệp vụ | Xác nhận mục đích, nhóm chủ thể, dữ liệu cần dùng, nguồn và bên nhận |
| Chủ sở hữu dữ liệu | Xác nhận phân loại, chất lượng, quyền sử dụng, thời hạn và cách quản lý |
| Chủ sở hữu hệ thống | Xác nhận vị trí, bản sao, tích hợp, quyền truy cập và biện pháp kỹ thuật |
| Bộ phận quyền riêng tư | Xây dựng phương pháp, hướng dẫn, rà soát tính đầy đủ và liên kết nghĩa vụ |
| Pháp chế/tuân thủ | Xác định yêu cầu pháp lý, hợp đồng và căn cứ xử lý phù hợp |
| An toàn thông tin | Tư vấn và xác minh kiểm soát bảo vệ, nhật ký, mã hóa và ứng phó sự cố |
| Quản trị dữ liệu | Duy trì chuẩn dữ liệu, mã định danh, chất lượng và tích hợp danh mục |
| Quản lý nhà cung cấp | Thu thập và theo dõi thông tin xử lý dữ liệu của bên thứ ba |
| Kiểm toán nội bộ | Đánh giá độc lập về quy trình, bằng chứng và hiệu quả quản trị |

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng cần ghi rõ trách nhiệm và thẩm quyền. Chủ sở hữu nghiệp vụ chịu trách nhiệm xác nhận mục đích; nhóm kỹ thuật xác nhận hệ thống và vị trí; bộ phận quyền riêng tư hướng dẫn phương pháp và kiểm tra tính phù hợp. Không nên để một nhóm tự khai báo rồi tự phê duyệt toàn bộ thông tin mà không có xác minh cần thiết.

Inventory có thể chứa thông tin nhạy cảm về kiến trúc, vị trí lưu trữ, nhà cung cấp và dữ liệu cá nhân. Vì vậy, cần áp dụng quyền truy cập theo vai trò, ghi nhật ký thay đổi, kiểm soát xuất dữ liệu và giới hạn người có thể xem chi tiết. Người cần báo cáo tổng hợp có thể chỉ cần xem nhóm dữ liệu và mức độ rủi ro, không nhất thiết được truy cập cấu trúc hệ thống chi tiết.

## 11. Duy trì và cập nhật inventory

Inventory không phải tài liệu lập một lần rồi để nguyên. Cần cập nhật khi có sự kiện làm thay đổi dữ liệu, mục đích, hệ thống, bên nhận hoặc nghĩa vụ.

Các sự kiện kích hoạt cập nhật gồm:

- Ra mắt sản phẩm, tính năng, ứng dụng hoặc quy trình mới.
- Thu thập thêm loại dữ liệu hoặc mở rộng nhóm chủ thể.
- Thay đổi mục đích, cơ sở xử lý hoặc thông báo quyền riêng tư.
- Tích hợp hệ thống, chuyển nền tảng hoặc thay đổi kiến trúc.
- Ký hợp đồng mới, thay đổi nhà cung cấp hoặc thêm nhà thầu phụ.
- Chuyển vùng lưu trữ hoặc thay đổi địa điểm xử lý.
- Thay đổi thời hạn lưu giữ, cơ chế xóa hoặc yêu cầu pháp lý.
- Sự cố quyền riêng tư, phát hiện kiểm toán hoặc yêu cầu của chủ thể dữ liệu.
- Mua bán, sáp nhập, tái cấu trúc hoặc đóng dịch vụ.

Một quy trình thay đổi có thể yêu cầu nhóm dự án hoàn thành đánh giá quyền riêng tư và cập nhật inventory trước khi đưa thay đổi vào vận hành. Với thay đổi khẩn cấp, bản ghi cần được cập nhật trong thời hạn nội bộ đã xác định và có người rà soát sau triển khai.

Nên duy trì:

- Mã định danh ổn định cho từng bản ghi.
- Người tạo, người sửa, người xác nhận và thời điểm cập nhật.
- Phiên bản và lịch sử thay đổi.
- Trạng thái xác minh của từng trường quan trọng.
- Liên kết đến nguồn bằng chứng.
- Ngày rà soát tiếp theo và sự kiện kích hoạt rà soát.
- Quy tắc lưu trữ hoặc ngừng sử dụng bản ghi khi hoạt động xử lý kết thúc.

## 12. Đo lường chất lượng data inventory

Một inventory có nhiều bản ghi chưa chắc đã đầy đủ hoặc chính xác. Tổ chức nên đo chất lượng dựa trên mức độ bao phủ, độ mới, tính nhất quán và khả năng truy vết.

| Chỉ số | Cách hiểu | Câu hỏi quản trị |
|---|---|---|
| Tỷ lệ đơn vị đã xác nhận | Số đơn vị xác nhận trên tổng số đơn vị thuộc phạm vi | Có đơn vị nào chưa tham gia? |
| Tỷ lệ hoạt động đã ghi nhận | Hoạt động xử lý đã có bản ghi trên tổng hoạt động được nhận diện | Có quy trình nào chưa được đưa vào danh mục? |
| Tỷ lệ trường bắt buộc đầy đủ | Bản ghi có đủ trường trọng yếu trên tổng bản ghi | Có thiếu mục đích, chủ thể, bên nhận hoặc thời hạn không? |
| Tỷ lệ bản ghi còn hiệu lực | Bản ghi được rà soát trong thời hạn quy định | Thông tin có còn phản ánh hiện trạng không? |
| Tỷ lệ bên thứ ba đã xác minh | Nhà cung cấp có thông tin xử lý được xác nhận trên tổng nhà cung cấp thuộc phạm vi | Có nhà cung cấp nào chưa rõ vị trí hoặc nhà thầu phụ? |
| Tỷ lệ mục đích có căn cứ và thông báo liên kết | Hoạt động có thông tin hỗ trợ trên tổng hoạt động | Có mục đích nào cần làm rõ tính hợp lệ hoặc minh bạch? |
| Tỷ lệ dữ liệu có thời hạn lưu giữ | Bản ghi có quy tắc lưu giữ cụ thể trên tổng bản ghi | Có dữ liệu nào đang lưu không thời hạn? |
| Tỷ lệ phát hiện chưa xử lý | Số khoảng trống quá hạn hoặc chưa có chủ sở hữu | Những vấn đề nào cần chuyển cấp? |

Nên phân tầng chất lượng theo mức độ rủi ro. Một hoạt động xử lý dữ liệu nhạy cảm hoặc chia sẻ cho nhiều bên cần được xác minh kỹ hơn một danh mục dữ liệu tổng hợp ít rủi ro. Không nên chỉ tối ưu tỷ lệ hoàn thành biểu mẫu mà bỏ qua chất lượng bằng chứng.

## 13. Những sai lầm thường gặp

- **Chỉ lập danh sách hệ thống:** Tên ứng dụng không cho biết dữ liệu nào được xử lý, vì sao và với ai.
- **Chỉ ghi dữ liệu chính:** Bỏ qua dữ liệu trong nhật ký, bản sao lưu, tệp xuất, môi trường thử nghiệm và công cụ phân tích.
- **Mô tả mục đích quá chung:** Không thể đánh giá tính cần thiết, giới hạn sử dụng hoặc tính minh bạch.
- **Mặc định mọi hoạt động dựa trên đồng ý:** Bỏ qua việc xác định căn cứ xử lý phù hợp theo từng hoạt động và luật áp dụng.
- **Không ghi bên nhận và nhà thầu phụ:** Luồng dữ liệu ra khỏi tổ chức không được nhìn thấy đầy đủ.
- **Không xác minh vị trí xử lý:** Dựa vào tên thương hiệu hoặc địa chỉ nhà cung cấp mà không kiểm tra vùng lưu trữ và hỗ trợ.
- **Không ghi thời hạn lưu giữ:** Dữ liệu tiếp tục tồn tại sau khi mục đích đã kết thúc.
- **Đồng nhất inventory với RoPA:** Bỏ qua các trường và yêu cầu riêng của hồ sơ hoạt động xử lý theo pháp luật áp dụng.
- **Không có chủ sở hữu bản ghi:** Khi dữ liệu thay đổi, không ai chịu trách nhiệm cập nhật.
- **Coi inventory là tài liệu tĩnh:** Bản ghi nhanh chóng lỗi thời khi có tính năng, tích hợp hoặc nhà cung cấp mới.
- **Thu thập quá nhiều chi tiết không cần thiết:** Danh mục trở nên khó duy trì và có thể tự tạo thêm rủi ro nếu chứa dữ liệu cá nhân thật không cần thiết.
- **Không bảo vệ chính inventory:** Người không có thẩm quyền có thể khai thác thông tin về hệ thống, luồng dữ liệu và nhà cung cấp.

## 14. Tự kiểm tra

Khi xây dựng hoặc rà soát data inventory, hãy tự hỏi:

1. Phạm vi pháp nhân, đơn vị, quy trình, hệ thống và nhóm chủ thể đã rõ chưa?
2. Các nhóm dữ liệu cá nhân và dữ liệu nhạy cảm đã được nhận diện dựa trên nội dung và bối cảnh chưa?
3. Mỗi hoạt động có mục đích cụ thể, nguồn dữ liệu và cơ sở xử lý được ghi nhận chưa?
4. Đã xác định hệ thống, bản sao, vị trí lưu trữ, tích hợp và môi trường thử nghiệm chưa?
5. Các bên nhận, nhà xử lý, nhà thầu phụ và luồng chuyển dữ liệu đã được xác minh chưa?
6. Thời hạn lưu giữ và cách xử lý dữ liệu khi hết mục đích đã rõ chưa?
7. Chủ sở hữu nghiệp vụ, chủ sở hữu hệ thống và đầu mối quyền riêng tư đã được phân công chưa?
8. Bằng chứng và trạng thái xác minh có thể truy vết không?
9. Có quy trình cập nhật khi ra mắt tính năng, đổi nhà cung cấp hoặc thay đổi mục đích không?
10. Inventory có được bảo vệ bằng quyền truy cập, nhật ký và kiểm soát thay đổi phù hợp không?

**Bài tập áp dụng:** Một công ty triển khai cổng tuyển dụng trực tuyến. Ứng viên gửi họ tên, thông tin liên hệ, CV, lịch sử học tập và kinh nghiệm làm việc. Bộ phận nhân sự sử dụng dữ liệu để tuyển dụng; nhà cung cấp nền tảng lưu trữ hồ sơ; một công cụ khác hỗ trợ lên lịch phỏng vấn; dữ liệu ứng viên không được tuyển có thể được giữ lại để xem xét cho vị trí tương lai.

Hãy lập một bản ghi data inventory cho hoạt động tuyển dụng. Xác định nhóm chủ thể, nhóm dữ liệu, mục đích chính và mục đích phụ, nguồn, hệ thống, bên nhận, vai trò của các nhà cung cấp, vị trí xử lý cần xác minh, thời hạn lưu giữ và bằng chứng cần có. Chỉ ra ít nhất ba câu hỏi cần hỏi bộ phận nhân sự hoặc nhà cung cấp trước khi xác nhận bản ghi. Cuối cùng, nêu cách cập nhật inventory khi công ty thay đổi nền tảng tuyển dụng hoặc quyết định sử dụng hồ sơ ứng viên cho một mục đích mới.

Data inventory có giá trị khi phản ánh được hoạt động xử lý thực tế, có người chịu trách nhiệm và được cập nhật cùng thay đổi của tổ chức. Khi danh mục được duy trì tốt, tổ chức có thể hiểu rõ dữ liệu cá nhân đang ở đâu, được dùng vì lý do gì, được chia sẻ với ai và cần được bảo vệ hoặc xóa như thế nào. Đây là nền tảng để quản trị quyền riêng tư có thể kiểm tra, giải thích và cải tiến liên tục.
