# Asset classification

Tổ chức không thể quản trị rủi ro an toàn thông tin nếu không biết mình đang bảo vệ những gì và mức độ quan trọng của từng tài sản. Một cơ sở dữ liệu khách hàng, dịch vụ định danh dùng chung, máy tính của nhân viên, mã nguồn, khóa mã hóa và hợp đồng với nhà cung cấp đều có thể tạo ra rủi ro, nhưng chúng cần cách bảo vệ khác nhau. Phân loại tài sản giúp tổ chức hiểu đặc tính của tài sản, xác định mức bảo vệ phù hợp và ưu tiên nguồn lực theo tác động đến mục tiêu.

**Asset classification (phân loại tài sản)** là quá trình nhận diện và gán nhóm hoặc mức phân loại cho tài sản dựa trên các đặc điểm có ý nghĩa đối với quản trị, chẳng hạn loại tài sản, chủ sở hữu, độ nhạy cảm của thông tin, yêu cầu bảo mật, toàn vẹn, sẵn sàng, mức độ trọng yếu đối với hoạt động và nghĩa vụ liên quan. Kết quả phân loại được dùng để lựa chọn kiểm soát, xác định trách nhiệm, đặt yêu cầu xử lý và hỗ trợ đánh giá rủi ro.

Trong SECURITY_GOVERNANCE_RISK, phân loại tài sản kết nối việc nhận diện tài sản với đánh giá tác động, khẩu vị rủi ro, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Một phân loại có giá trị phải có chủ sở hữu, căn cứ, bằng chứng và cơ chế xem xét lại khi tài sản hoặc bối cảnh thay đổi.

## 1. Tài sản trong an toàn thông tin là gì?

Tài sản là đối tượng có giá trị đối với tổ chức và cần được quản lý để hỗ trợ mục tiêu hoặc hoạt động. Giá trị không chỉ là giá mua hay chi phí thay thế. Một thành phần có giá trị trực tiếp thấp vẫn có thể quan trọng vì nó lưu dữ liệu nhạy cảm, cấp quyền truy cập, hỗ trợ dịch vụ thiết yếu hoặc là điểm phụ thuộc của nhiều hệ thống.

Các nhóm tài sản thường gặp gồm:

| Nhóm tài sản | Ví dụ | Khía cạnh cần quản lý |
|---|---|---|
| Thông tin và dữ liệu | Hồ sơ khách hàng, dữ liệu nhân sự, dữ liệu tài chính, bí mật kinh doanh, nhật ký | Độ nhạy cảm, quyền truy cập, tính chính xác, lưu giữ và chia sẻ |
| Phần mềm và ứng dụng | Ứng dụng web, API, mã nguồn, thư viện, hệ quản trị cơ sở dữ liệu | Vòng đời, lỗ hổng, cấu hình, quyền phát triển và triển khai |
| Phần cứng và thiết bị | Máy chủ, máy trạm, thiết bị di động, thiết bị mạng, thiết bị lưu trữ | Vị trí, người sử dụng, cấu hình, bảo trì và thanh lý |
| Dịch vụ và nền tảng | Dịch vụ định danh, nền tảng đám mây, email, thanh toán, sao lưu | Mức trọng yếu, SLA, phụ thuộc và khả năng phục hồi |
| Tài khoản và thông tin xác thực | Tài khoản đặc quyền, khóa API, chứng thư số, khóa mã hóa | Chủ sở hữu, quyền hạn, thời hạn và cơ chế thu hồi |
| Con người và tri thức | Nhân sự có chuyên môn đặc biệt, quy trình nghiệp vụ, tài liệu thiết kế | Trách nhiệm, tính sẵn có, chuyển giao tri thức và quyền truy cập |
| Cơ sở và môi trường | Trung tâm dữ liệu, phòng thiết bị, văn phòng, hệ thống điện và làm mát | Kiểm soát vật lý, môi trường và phương án dự phòng |
| Nhà cung cấp và quan hệ bên ngoài | Đối tác xử lý dữ liệu, nhà cung cấp hạ tầng, dịch vụ hỗ trợ | Phạm vi dịch vụ, dữ liệu được xử lý, quyền truy cập và nghĩa vụ hợp đồng |

Một dịch vụ có thể bao gồm nhiều tài sản thành phần. Ví dụ, dịch vụ bán hàng trực tuyến có ứng dụng, API, cơ sở dữ liệu, hệ thống định danh, nền tảng đám mây, nhân sự vận hành và nhà cung cấp thanh toán. Phân loại chỉ ứng dụng mà bỏ qua dữ liệu, danh tính và phụ thuộc có thể khiến tổ chức đánh giá thiếu phạm vi rủi ro.

## 2. Phân biệt phân loại tài sản, phân loại thông tin và mức độ trọng yếu

Các khái niệm này liên quan nhưng trả lời những câu hỏi khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Phân loại tài sản | Đối tượng thuộc nhóm nào và cần quản lý theo cách nào? | Cơ sở dữ liệu, dịch vụ định danh, máy trạm, nhà cung cấp |
| Phân loại thông tin | Thông tin nhạy cảm đến đâu và ai được phép xử lý? | Công khai, nội bộ, mật, hạn chế |
| Mức độ trọng yếu của tài sản/dịch vụ | Sự cố hoặc mất tài sản ảnh hưởng mục tiêu và hoạt động ở mức nào? | Dịch vụ thanh toán có thể là trọng yếu do ảnh hưởng giao dịch và khách hàng |
| Đánh giá rủi ro | Điều gì có thể xảy ra, khả năng và tác động ra sao? | Tài khoản đặc quyền bị chiếm đoạt có thể làm lộ dữ liệu |
| Phân loại kiểm soát | Những yêu cầu bảo vệ nào cần áp dụng? | Mã hóa, xác thực mạnh, sao lưu, giám sát và rà soát quyền |

Ví dụ, một máy chủ có thể được phân loại là tài sản hạ tầng, có mức trọng yếu cao vì nhiều dịch vụ phụ thuộc, đồng thời lưu dữ liệu nội bộ và một phần dữ liệu mật. Mỗi chiều phân loại dẫn đến yêu cầu khác nhau. Không nên dùng một nhãn duy nhất để thay thế mọi thông tin về tài sản.

### Phân loại tài sản không phải là chấm điểm rủi ro

Phân loại mô tả đặc điểm và yêu cầu quản trị của tài sản. Đánh giá rủi ro xem xét kịch bản cụ thể, nguyên nhân, khả năng xảy ra, tác động và hiệu quả kiểm soát. Tài sản trọng yếu thường cần đánh giá sâu hơn, nhưng nhãn trọng yếu không tự nói lên mọi rủi ro của tài sản.

Một tài sản có mức trọng yếu thấp vẫn có thể là đường xâm nhập để tấn công tài sản trọng yếu. Ngược lại, một tài sản trọng yếu có kiểm soát tốt vẫn cần giám sát và đánh giá rủi ro còn lại.

## 3. Vì sao cần phân loại tài sản?

Phân loại tài sản giúp tổ chức thống nhất cách hiểu về giá trị, mức bảo vệ và trách nhiệm. Nếu không có phân loại, các nhóm có thể dùng tiêu chí khác nhau, dẫn đến tài sản quan trọng bị bỏ sót, dữ liệu nhạy cảm bị xử lý sai hoặc nguồn lực bảo mật được phân bổ thiếu hợp lý.

Các mục đích chính gồm:

- Xác định tài sản nào cần bảo vệ và ai chịu trách nhiệm.
- Áp dụng yêu cầu bảo mật, toàn vẹn và sẵn sàng tương xứng.
- Ưu tiên đánh giá rủi ro và xử lý điểm yếu theo tác động.
- Xác định cách lưu trữ, truyền, chia sẻ, sao lưu và hủy dữ liệu.
- Hỗ trợ quản lý truy cập, thay đổi, nhà cung cấp và vòng đời tài sản.
- Xác định yêu cầu phục hồi và mức dịch vụ có thể chấp nhận.
- Làm rõ phụ thuộc giữa tài sản, quy trình và dịch vụ.
- Cung cấp căn cứ cho quyết định đầu tư, chấp nhận rủi ro và kiểm toán.

Phân loại tốt còn giúp giảm chi phí. Dữ liệu công khai không cần cùng mức bảo vệ với dữ liệu hạn chế, trong khi dữ liệu nhạy cảm và dịch vụ trọng yếu cần kiểm soát tăng cường. Việc phân biệt rõ giúp tránh bảo vệ đồng đều một cách lãng phí hoặc bảo vệ thiếu ở nơi cần thiết.

## 4. Các chiều phân loại quan trọng

Không có một hệ thống phân loại duy nhất phù hợp với mọi tổ chức. Thông thường, cần kết hợp nhiều chiều để mô tả đầy đủ tài sản và xác định yêu cầu xử lý.

### 4.1. Phân loại theo loại tài sản

Xác định tài sản là dữ liệu, phần mềm, phần cứng, dịch vụ, tài khoản, con người, cơ sở hay quan hệ bên ngoài. Loại tài sản giúp xác định trường dữ liệu cần thu thập và nhóm kiểm soát phù hợp.

Ví dụ, với dữ liệu cần ghi nhận chủ sở hữu, nguồn, định dạng, vị trí, mục đích xử lý và thời hạn lưu giữ. Với thiết bị cần ghi nhận mã tài sản, số sê-ri, người dùng, vị trí, trạng thái cấu hình và vòng đời. Với nhà cung cấp cần ghi nhận dịch vụ, dữ liệu được xử lý, quyền truy cập, địa điểm và điều khoản hợp đồng.

### 4.2. Phân loại thông tin theo độ nhạy cảm

Một mô hình tham khảo có thể gồm bốn mức:

| Mức | Tên minh họa | Đặc điểm | Ví dụ |
|---|---|---|---|
| 1 | Công khai | Được phép công bố; việc tiết lộ không gây tác động bất lợi đáng kể | Thông tin sản phẩm đã công bố, thông cáo báo chí |
| 2 | Nội bộ | Dùng trong tổ chức; tiết lộ không đúng đối tượng có thể gây bất tiện hoặc ảnh hưởng hoạt động | Quy trình nội bộ, danh bạ nhân viên không nhạy cảm |
| 3 | Mật | Chỉ chia sẻ với nhóm có nhu cầu công việc; tiết lộ có thể gây tổn thất hoặc vi phạm cam kết | Kế hoạch kinh doanh, dữ liệu khách hàng, báo cáo tài chính chưa công bố |
| 4 | Hạn chế cao | Cần kiểm soát rất chặt do hậu quả nghiêm trọng nếu lộ hoặc sử dụng sai | Thông tin xác thực, khóa bí mật, dữ liệu cá nhân nhạy cảm, bí mật chiến lược |

Tên mức và tiêu chí phải được tổ chức phê duyệt. Không nên mặc định mọi dữ liệu cá nhân đều có cùng mức nhạy cảm; cần xét loại dữ liệu, mục đích xử lý, khả năng nhận diện, nghĩa vụ và tác động nếu bị lộ hoặc sử dụng sai.

### 4.3. Phân loại theo yêu cầu bảo mật, toàn vẹn và sẵn sàng

Ba thuộc tính CIA cung cấp góc nhìn về hậu quả khi tài sản bị xâm phạm:

- **Bảo mật (Confidentiality):** thông tin chỉ được truy cập hoặc tiết lộ cho đối tượng được phép.
- **Toàn vẹn (Integrity):** thông tin và hệ thống được bảo vệ khỏi sửa đổi, phá hủy hoặc sai lệch trái phép.
- **Sẵn sàng (Availability):** tài sản và dịch vụ có thể được sử dụng khi cần.

Một tài sản có thể cần mức bảo vệ khác nhau theo từng thuộc tính. Ví dụ, một trang thông tin công khai có thể không yêu cầu bảo mật cao đối với nội dung đã công bố, nhưng tính toàn vẹn và sẵn sàng lại rất quan trọng. Ngược lại, một kho khóa mã hóa cần bảo mật và toàn vẹn rất cao.

Tổ chức có thể dùng thang thấp, trung bình, cao hoặc các mức chi tiết hơn. Cần định nghĩa tác động tương ứng cho từng mức để người đánh giá áp dụng nhất quán.

### 4.4. Phân loại theo mức độ trọng yếu đối với hoạt động

Mức trọng yếu phản ánh hậu quả nếu tài sản hoặc dịch vụ không thể hoạt động, bị sai lệch hoặc bị xâm phạm. Tiêu chí có thể gồm:

- Ảnh hưởng đến dịch vụ thiết yếu, khách hàng và quy trình tạo doanh thu.
- Thời gian gián đoạn có thể chấp nhận.
- Số lượng người dùng, đơn vị hoặc đối tác phụ thuộc.
- Tác động tài chính, uy tín và nghĩa vụ pháp lý.
- Khả năng thay thế hoặc vận hành thủ công.
- Thời gian và độ phức tạp để khôi phục.

Ví dụ về bốn mức trọng yếu:

| Mức | Đặc điểm | Ví dụ |
|---|---|---|
| Trọng yếu | Sự cố có thể làm gián đoạn hoạt động thiết yếu hoặc gây tác động nghiêm trọng, diện rộng | Hệ thống thanh toán lõi, định danh dùng chung, cơ sở dữ liệu giao dịch |
| Cao | Ảnh hưởng đáng kể đến một số dịch vụ hoặc nhóm khách hàng; phương án thay thế hạn chế | CRM chính, hệ thống xử lý hồ sơ, nền tảng tích hợp quan trọng |
| Trung bình | Ảnh hưởng giới hạn, có phương án thay thế hoặc khôi phục phù hợp | Ứng dụng hỗ trợ một đơn vị, công cụ báo cáo vận hành |
| Thấp | Tác động nhỏ, phạm vi hẹp, dễ thay thế hoặc tái tạo | Môi trường thử nghiệm không chứa dữ liệu thật, tiện ích nội bộ ít quan trọng |

Mức trọng yếu cần được xác nhận bởi chủ sở hữu nghiệp vụ dựa trên phân tích tác động kinh doanh (BIA) hoặc bằng chứng phù hợp. Không nên suy ra mức trọng yếu chỉ từ chi phí mua thiết bị hoặc đánh giá chủ quan của nhóm kỹ thuật.

### 4.5. Phân loại theo nghĩa vụ và yêu cầu bên ngoài

Tài sản có thể chịu yêu cầu từ pháp luật, quy định ngành, hợp đồng, cam kết dịch vụ hoặc yêu cầu của khách hàng. Cần ghi nhận nghĩa vụ áp dụng, chủ sở hữu nghĩa vụ, phạm vi dữ liệu và thời hạn liên quan.

Một hệ thống nhỏ vẫn có thể cần kiểm soát chặt nếu xử lý dữ liệu thuộc phạm vi nghĩa vụ đặc thù. Các yêu cầu bắt buộc không được loại bỏ chỉ vì tài sản có mức trọng yếu hoạt động thấp.

### 4.6. Phân loại theo mức phơi lộ và phụ thuộc

Đánh giá tài sản có kết nối Internet, truy cập từ xa, chia sẻ với bên thứ ba, dùng tài khoản đặc quyền hoặc phụ thuộc vào nền tảng dùng chung hay không. Mức phơi lộ ảnh hưởng đến kịch bản rủi ro; mức phụ thuộc cho biết sự cố ở tài sản có thể lan sang các dịch vụ nào.

Một dịch vụ định danh có thể không lưu nhiều dữ liệu nghiệp vụ nhưng lại là thành phần phụ thuộc của nhiều ứng dụng. Vì vậy, cần ghi nhận cả phụ thuộc trực tiếp và phụ thuộc gián tiếp.

## 5. Nguyên tắc kết hợp các chiều phân loại

Các chiều phân loại có thể cho kết quả khác nhau. Một hệ thống có mức trọng yếu hoạt động trung bình nhưng lưu dữ liệu hạn chế cao. Một dịch vụ không chứa dữ liệu nhạy cảm nhưng có vai trò xác thực cho nhiều dịch vụ trọng yếu. Không nên lấy trung bình các mức để hạ yêu cầu.

Một số nguyên tắc kết hợp:

1. Giữ riêng nhãn loại tài sản, độ nhạy cảm thông tin, mức CIA và mức trọng yếu để không làm mất ý nghĩa từng chiều.
2. Áp dụng yêu cầu bảo vệ dữ liệu theo mức nhạy cảm của dữ liệu được xử lý.
3. Áp dụng yêu cầu liên tục và phục hồi theo mức trọng yếu của dịch vụ.
4. Xem xét phụ thuộc và mức phơi lộ khi đánh giá rủi ro và thiết kế kiểm soát.
5. Áp dụng nghĩa vụ pháp lý hoặc hợp đồng bất kể điểm tổng hợp.
6. Khi một tiêu chí có hậu quả nghiêm trọng, dùng tiêu chí đó làm điều kiện nâng yêu cầu hoặc chuyển cấp.

Ví dụ, nếu một ứng dụng có mức trọng yếu trung bình nhưng xử lý dữ liệu hạn chế cao, tổ chức cần bảo vệ dữ liệu ở mức tương ứng và vẫn đánh giá tính sẵn sàng theo nhu cầu nghiệp vụ. Không được hạ yêu cầu mã hóa hoặc kiểm soát truy cập chỉ vì ứng dụng không phải dịch vụ trọng yếu.

## 6. Quy trình phân loại tài sản

Quy trình cần được chuẩn hóa để các đơn vị phân loại nhất quán và kết quả có thể kiểm tra. Một luồng điển hình gồm tám bước.

### Bước 1: Xác định phạm vi và mục đích

Xác định đơn vị, quy trình, hệ thống, địa điểm và dịch vụ thuộc phạm vi. Làm rõ mục tiêu phân loại: xây danh mục tài sản, bảo vệ dữ liệu, đánh giá tác động, triển khai kiểm soát hay đáp ứng yêu cầu kiểm toán.

Phạm vi cần xem xét cả tài sản nội bộ và tài sản do bên thứ ba quản lý nhưng hỗ trợ dịch vụ hoặc xử lý dữ liệu của tổ chức.

### Bước 2: Nhận diện và ghi nhận tài sản

Thu thập thông tin từ chủ sở hữu nghiệp vụ, đội kỹ thuật, hệ thống quản lý cấu hình, danh mục dữ liệu, mua sắm và quản lý nhà cung cấp. Gán mã định danh duy nhất và ghi nhận các thuộc tính cần thiết.

Không nên chỉ dựa vào bảng tính thủ công nếu tổ chức có nhiều hệ thống thay đổi thường xuyên. Có thể kết hợp công cụ phát hiện tự động với xác nhận của chủ sở hữu để giảm tài sản bị bỏ sót.

### Bước 3: Xác định chủ sở hữu và người quản lý

Gán chủ sở hữu nghiệp vụ hoặc dữ liệu chịu trách nhiệm về giá trị, mục đích sử dụng và quyết định rủi ro. Xác định người quản lý kỹ thuật hoặc đơn vị vận hành chịu trách nhiệm bảo trì, cấu hình và kiểm soát hằng ngày.

Nếu chưa xác định được chủ sở hữu, ghi nhận đó là khoảng trống governance và giao người có thẩm quyền xử lý. Không nên coi đội vận hành mặc nhiên là chủ sở hữu rủi ro chỉ vì họ quản trị hệ thống.

### Bước 4: Đánh giá độ nhạy cảm và CIA

Xác định loại dữ liệu, mức độ nhạy cảm, yêu cầu bảo mật, toàn vẹn và sẵn sàng. Xem xét tác động nếu thông tin bị lộ, sửa đổi, mất hoặc không thể truy cập.

Với dữ liệu hỗn hợp, cần áp dụng cách xử lý phù hợp với thành phần nhạy cảm nhất hoặc tách dữ liệu theo vùng và quyền truy cập nếu có thể. Không nên gán nhãn thấp cho toàn bộ kho chỉ vì phần lớn dữ liệu là công khai.

### Bước 5: Đánh giá mức trọng yếu và phụ thuộc

Xác định dịch vụ, quy trình và nhóm người dùng phụ thuộc; đánh giá thời gian gián đoạn có thể chấp nhận, phương án thay thế và yêu cầu phục hồi. Lập bản đồ các thành phần hỗ trợ như mạng, định danh, DNS, lưu trữ, khóa mã hóa và nhà cung cấp.

### Bước 6: Gán mức phân loại và xác nhận

Áp dụng tiêu chí đã được phê duyệt. Ghi rõ căn cứ, nguồn dữ liệu, giả định, người đánh giá và người xác nhận. Nếu các chiều có xung đột hoặc dữ liệu chưa đủ, chuyển cấp hoặc yêu cầu xác minh thêm; không tự chọn mức thấp để đơn giản hóa quản lý.

### Bước 7: Xác định yêu cầu xử lý

Liên kết kết quả phân loại với yêu cầu kiểm soát: quyền truy cập, mã hóa, lưu trữ, truyền dữ liệu, sao lưu, giám sát, quản lý thay đổi, đánh giá nhà cung cấp, lưu giữ và hủy bỏ. Mỗi yêu cầu cần có chủ sở hữu và cách xác minh.

### Bước 8: Ghi nhận, rà soát và cập nhật

Lưu kết quả vào danh mục tài sản hoặc hệ thống quản lý tài sản. Xác định lịch rà soát và sự kiện kích hoạt đánh giá lại. Khi tài sản thay đổi, phải cập nhật phân loại và kiểm soát liên quan.

## 7. Thông tin cần có trong hồ sơ tài sản

Một hồ sơ tài sản nên cung cấp đủ thông tin để hiểu đối tượng, giá trị, trách nhiệm và cách bảo vệ. Tùy loại tài sản, có thể sử dụng các trường sau:

| Trường thông tin | Nội dung |
|---|---|
| Mã tài sản | Định danh duy nhất, ổn định |
| Tên và mô tả | Tên dịch vụ, hệ thống, dữ liệu hoặc thành phần |
| Loại tài sản | Thông tin, phần mềm, phần cứng, dịch vụ, tài khoản, cơ sở hoặc bên thứ ba |
| Mục đích sử dụng | Quy trình hoặc mục tiêu mà tài sản hỗ trợ |
| Chủ sở hữu | Cá nhân hoặc vai trò chịu trách nhiệm về giá trị và quyết định |
| Người quản lý/custodian | Đơn vị vận hành hoặc bảo trì |
| Vị trí và môi trường | Trung tâm dữ liệu, cloud, thiết bị, môi trường production/test |
| Dữ liệu liên quan | Loại dữ liệu, nguồn, người dùng và mục đích xử lý |
| Phân loại thông tin | Mức công khai, nội bộ, mật hoặc hạn chế theo chính sách |
| Mức CIA | Yêu cầu bảo mật, toàn vẹn và sẵn sàng |
| Mức trọng yếu | Tác động đến dịch vụ và hoạt động |
| Nghĩa vụ | Pháp lý, hợp đồng, quy định hoặc cam kết áp dụng |
| Phụ thuộc | Hệ thống, dịch vụ và nhà cung cấp liên quan |
| Truy cập và phơi lộ | Kết nối, quyền đặc quyền, truy cập từ xa và bên ngoài |
| Kiểm soát chính | Kiểm soát bảo vệ, giám sát và phục hồi |
| Vòng đời | Đang đề xuất, hoạt động, tạm ngừng, thanh lý hoặc lưu trữ |
| Ngày rà soát | Ngày phân loại gần nhất và lịch xem xét tiếp theo |

Không phải mọi trường đều phù hợp cho mọi loại tài sản. Cần xác định tập trường bắt buộc theo từng nhóm và bảo đảm danh mục không chứa dữ liệu nhạy cảm vượt quá nhu cầu quản lý.

## 8. Liên kết phân loại với yêu cầu bảo vệ

Phân loại chỉ tạo ra giá trị khi kết quả dẫn đến hành động. Tổ chức cần xây dựng ma trận yêu cầu bảo vệ, trong đó nêu mức kiểm soát tối thiểu và yêu cầu tăng cường theo dữ liệu, CIA, trọng yếu và nghĩa vụ.

### Ví dụ ma trận xử lý thông tin

| Yêu cầu | Công khai | Nội bộ | Mật | Hạn chế cao |
|---|---|---|---|---|
| Truy cập | Có thể công bố theo phê duyệt nội dung | Nhân viên hoặc nhóm được phép | Chỉ người có nhu cầu công việc | Cấp quyền chặt, phê duyệt rõ và rà soát thường xuyên |
| Lưu trữ | Kho công bố được quản lý | Kho nội bộ được kiểm soát | Kho có kiểm soát truy cập và nhật ký | Kho chuyên biệt, mã hóa và kiểm soát đặc quyền |
| Truyền dữ liệu | Kênh công bố phù hợp | Kênh nội bộ được phê duyệt | Kênh bảo vệ, xác thực người nhận | Mã hóa mạnh, giới hạn người nhận và kiểm soát bổ sung |
| Chia sẻ bên ngoài | Theo quy trình công bố | Cần mục đích và phê duyệt | Có căn cứ, hợp đồng và giới hạn phạm vi | Phê duyệt đặc biệt, đánh giá rủi ro và theo dõi |
| Sao lưu | Theo nhu cầu công bố | Theo yêu cầu vận hành | Bảo vệ bản sao và quyền truy cập | Mã hóa, kiểm soát khóa và kiểm thử khôi phục |
| Hủy bỏ | Theo quy trình lưu trữ | Hủy theo lịch | Hủy an toàn và ghi nhận | Hủy có kiểm soát, xác nhận và bằng chứng |

Đây là ma trận minh họa. Tổ chức cần điều chỉnh theo công nghệ, nghĩa vụ và chính sách nội bộ. Một số yêu cầu như mã hóa, xác thực mạnh hoặc ghi nhật ký có thể áp dụng rộng hơn tùy rủi ro.

### Yêu cầu theo mức trọng yếu

Đối với dịch vụ trọng yếu, tổ chức có thể yêu cầu:

- Chủ sở hữu nghiệp vụ được chỉ định và có tuyến báo cáo.
- Đánh giá rủi ro trước thay đổi lớn và định kỳ.
- Mục tiêu phục hồi được phê duyệt, sao lưu được bảo vệ và kiểm thử.
- Giám sát ưu tiên và quy trình ứng phó có đầu mối rõ ràng.
- Quản lý quyền đặc quyền, xác thực mạnh và rà soát quyền thường xuyên.
- Thẩm định nhà cung cấp và đánh giá phụ thuộc.
- Bằng chứng kiểm soát có thể truy xuất và được rà soát độc lập khi phù hợp.

Với tài sản ít trọng yếu, vẫn phải đáp ứng yêu cầu tối thiểu, chính sách và nghĩa vụ áp dụng. Mức thấp không có nghĩa là miễn kiểm soát.

## 9. Vai trò và trách nhiệm

Phân loại tài sản cần sự phối hợp giữa nghiệp vụ, dữ liệu, công nghệ và quản trị rủi ro.

| Vai trò | Trách nhiệm |
|---|---|
| Lãnh đạo hoặc hội đồng quản trị | Phê duyệt nguyên tắc, khẩu vị rủi ro và cơ chế giám sát tài sản trọng yếu |
| Chủ sở hữu tài sản | Chịu trách nhiệm về giá trị, mục đích, phân loại, quyền truy cập và rủi ro của tài sản |
| Chủ sở hữu dữ liệu | Xác định độ nhạy cảm, mục đích xử lý, yêu cầu chia sẻ, lưu giữ và hủy dữ liệu |
| Chủ sở hữu nghiệp vụ/dịch vụ | Xác nhận mức trọng yếu, tác động gián đoạn và nhu cầu phục hồi |
| Người quản lý/custodian | Duy trì hồ sơ kỹ thuật, cấu hình, vị trí, vận hành và kiểm soát hằng ngày |
| An toàn thông tin | Định nghĩa phương pháp, tư vấn kiểm soát, rà soát tính nhất quán và hỗ trợ đánh giá rủi ro |
| Quản trị rủi ro | Liên kết phân loại với tiêu chí, khẩu vị, sổ rủi ro và báo cáo |
| Pháp chế/tuân thủ/quyền riêng tư | Xác định nghĩa vụ và yêu cầu liên quan đến dữ liệu, dịch vụ và hợp đồng |
| Mua sắm/quản lý nhà cung cấp | Duy trì thông tin dịch vụ bên ngoài, điều khoản và bằng chứng thẩm định |
| Kiểm toán nội bộ | Đánh giá độc lập tính đầy đủ, chính xác và hiệu quả của quy trình phân loại |

Chủ sở hữu tài sản chịu trách nhiệm xác nhận phân loại trong phạm vi được giao; bộ phận an toàn thông tin hướng dẫn phương pháp và kiểm tra tính nhất quán. Người quản lý kỹ thuật không tự động thay thế chủ sở hữu nghiệp vụ hoặc chủ sở hữu dữ liệu.

## 10. Quản lý tài sản bên thứ ba và tài sản dùng chung

Tài sản không nhất thiết nằm trong cơ sở của tổ chức. Dữ liệu có thể được lưu trên nền tảng đám mây, ứng dụng có thể do nhà cung cấp vận hành và dịch vụ trọng yếu có thể phụ thuộc vào một nhà cung cấp duy nhất.

### Tài sản bên thứ ba

Hồ sơ nhà cung cấp cần ghi nhận:

- Dịch vụ và quy trình được hỗ trợ.
- Loại dữ liệu nhà cung cấp xử lý hoặc có thể truy cập.
- Vị trí lưu trữ và phạm vi xử lý nếu có liên quan.
- Quyền truy cập, tài khoản hỗ trợ và cơ chế xác thực.
- Phụ thuộc kỹ thuật và nhà cung cấp phụ.
- Nghĩa vụ bảo mật, thông báo sự cố, lưu giữ và hủy dữ liệu.
- Kết quả thẩm định, kiểm toán hoặc bảo đảm.
- Kế hoạch thoát dịch vụ và khả năng thay thế.

Việc nhà cung cấp quản lý hạ tầng không loại bỏ trách nhiệm của tổ chức đối với dữ liệu, dịch vụ và rủi ro thuộc phạm vi của mình. Tổ chức cần phân loại theo tác động đối với hoạt động và thông tin mà nhà cung cấp xử lý.

### Tài sản dùng chung

Một nền tảng như dịch vụ định danh, mạng lõi, DNS, quản lý khóa hoặc hệ thống nhật ký có thể phục vụ nhiều đơn vị. Mức trọng yếu cần xét tổng tác động khi thành phần dùng chung gặp sự cố. Cần có một chủ sở hữu chịu trách nhiệm tổng thể và các đơn vị tiêu thụ xác nhận yêu cầu phụ thuộc.

## 11. Nhãn, nhận diện và xử lý tài sản

Nhãn phân loại giúp người dùng và hệ thống nhận biết cách xử lý. Nhãn có thể xuất hiện trên tài liệu, email, bản ghi dữ liệu, kho lưu trữ hoặc trong metadata của hệ thống.

### Nguyên tắc gắn nhãn

- Dùng tên mức phân loại và màu sắc nhất quán theo chính sách.
- Đặt nhãn ở vị trí dễ nhận biết nhưng không làm lộ thông tin nhạy cảm không cần thiết.
- Bảo đảm nhãn gắn với nội dung hoặc metadata thực tế.
- Xác định ai có quyền thay đổi nhãn và cách xử lý khi phân loại sai.
- Với dữ liệu tổng hợp, xem xét độ nhạy cảm của từng thành phần và khả năng suy luận từ dữ liệu kết hợp.
- Tự động kế thừa nhãn khi sao chép hoặc xuất dữ liệu nếu hệ thống hỗ trợ.

Nhãn không thay thế kiểm soát kỹ thuật. Một tệp ghi “Hạn chế cao” nhưng ai cũng có quyền đọc vẫn chưa được bảo vệ. Cần kết hợp nhãn với quyền truy cập, mã hóa, giám sát và quy trình chia sẻ.

### Xử lý trong vòng đời

| Giai đoạn | Yêu cầu cần xem xét |
|---|---|
| Tạo hoặc thu thập | Xác định mục đích, chủ sở hữu, loại dữ liệu và mức phân loại ban đầu |
| Lưu trữ | Chọn vị trí, quyền truy cập, mã hóa và thời hạn lưu giữ |
| Sử dụng | Giới hạn theo nhu cầu công việc, ghi nhận thao tác nhạy cảm |
| Chia sẻ/truyền | Xác minh người nhận, mục đích, kênh và phê duyệt |
| Sao lưu | Bảo vệ bản sao, quyền truy cập, khóa và khả năng khôi phục |
| Thay đổi | Rà soát phân loại khi thay đổi dữ liệu, mục đích hoặc phạm vi sử dụng |
| Lưu trữ dài hạn | Duy trì tính toàn vẹn, quyền truy cập và khả năng truy xuất |
| Hủy bỏ/thanh lý | Xóa hoặc hủy an toàn, thu hồi quyền và lưu bằng chứng khi cần |

## 12. Rà soát và cập nhật phân loại

Phân loại tài sản không phải quyết định một lần. Mức độ quan trọng hoặc độ nhạy cảm có thể thay đổi khi dịch vụ mở rộng, dữ liệu mới được đưa vào, nhà cung cấp thay đổi hoặc yêu cầu bên ngoài được cập nhật.

Các sự kiện nên kích hoạt đánh giá lại gồm:

- Tài sản mới được tạo, mua, thuê hoặc đưa vào vận hành.
- Dữ liệu mới được thu thập hoặc mục đích xử lý thay đổi.
- Dịch vụ trở thành phụ thuộc của hệ thống hoặc đơn vị khác.
- Thay đổi kiến trúc, môi trường, vị trí hoặc kết nối.
- Mở quyền truy cập cho nhà cung cấp hoặc nhóm người dùng mới.
- Có sự cố, lỗ hổng hoặc phát hiện kiểm toán cho thấy phân loại chưa đúng.
- Thay đổi nghĩa vụ pháp lý, hợp đồng hoặc mục tiêu kinh doanh.
- Tài sản ngừng sử dụng, chuyển giao hoặc thanh lý.

Tần suất rà soát có thể khác nhau theo mức độ trọng yếu và nhạy cảm. Tài sản trọng yếu hoặc dữ liệu hạn chế nên được rà soát thường xuyên hơn. Dù theo chu kỳ nào, cần có chủ sở hữu xác nhận và lưu kết quả, kể cả khi quyết định giữ nguyên phân loại.

## 13. Bằng chứng và kiểm toán phân loại tài sản

Để chứng minh phân loại được thực hiện có kiểm soát, tổ chức cần lưu:

1. Chính sách và tiêu chí phân loại được phê duyệt.
2. Danh mục tài sản với mã định danh, chủ sở hữu và trạng thái.
3. Kết quả đánh giá độ nhạy cảm, CIA, mức trọng yếu và nghĩa vụ.
4. Căn cứ và nguồn dữ liệu hỗ trợ từng mức phân loại.
5. Xác nhận của chủ sở hữu và phê duyệt khi cần.
6. Bản đồ phụ thuộc, nhà cung cấp và luồng dữ liệu.
7. Yêu cầu kiểm soát được gắn với từng mức.
8. Lịch sử thay đổi, kết quả rà soát và lý do nâng/hạ mức.
9. Hồ sơ ngoại lệ và biện pháp bù trừ.
10. Bằng chứng xử lý, lưu giữ và hủy tài sản.

Hồ sơ phải có người cập nhật, thời điểm, phiên bản và quyền truy cập phù hợp. Bằng chứng tự động từ công cụ phát hiện tài sản nên được đối chiếu với xác nhận của chủ sở hữu khi cần. Một danh mục có nhiều bản ghi nhưng thiếu chủ sở hữu hoặc đã lỗi thời không chứng minh tổ chức đang kiểm soát tốt tài sản.

### Mẫu bản ghi phân loại

| Trường | Nội dung minh họa |
|---|---|
| Mã tài sản | APP-CUST-01 |
| Tên | Cổng dịch vụ khách hàng |
| Loại | Ứng dụng và dịch vụ |
| Chủ sở hữu | Giám đốc dịch vụ khách hàng |
| Người quản lý | Đội nền tảng số |
| Dữ liệu | Hồ sơ khách hàng, thông tin giao dịch |
| Độ nhạy cảm | Mật |
| CIA | Bảo mật: cao; toàn vẹn: cao; sẵn sàng: cao |
| Trọng yếu | Trọng yếu |
| Phụ thuộc | IAM, API gateway, cơ sở dữ liệu, nền tảng đám mây |
| Nhà cung cấp | Nhà cung cấp hạ tầng và dịch vụ gửi thông báo |
| Kiểm soát chính | MFA, quyền tối thiểu, mã hóa, nhật ký, sao lưu, giám sát |
| Ngày rà soát | Ngày đánh giá gần nhất theo hồ sơ thực tế |

Thông tin trong bảng chỉ là ví dụ minh họa, không phải bản ghi tài sản thật.

## 14. Chỉ số theo dõi chất lượng phân loại

Một số chỉ số có thể giúp đánh giá mức độ đầy đủ và hiệu quả:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ tài sản có chủ sở hữu | Đo mức độ rõ ràng về trách nhiệm |
| Tỷ lệ tài sản trọng yếu đã được xác nhận | Cho biết phạm vi quan trọng đã được rà soát |
| Tỷ lệ dữ liệu có nhãn phân loại | Đánh giá độ bao phủ phân loại thông tin |
| Tỷ lệ tài sản có phân loại còn hiệu lực | Đo mức cập nhật của danh mục |
| Số tài sản không rõ nguồn hoặc không có chủ sở hữu | Phát hiện khoảng trống kiểm kê và governance |
| Số phụ thuộc trọng yếu chưa được ghi nhận | Phát hiện thiếu sót trong bản đồ dịch vụ |
| Tỷ lệ tài sản bên thứ ba đã được đánh giá | Theo dõi phạm vi quản lý nhà cung cấp |
| Số ngoại lệ phân loại quá hạn | Nhận diện quyết định tạm thời chưa được xử lý |
| Tỷ lệ tài sản được rà soát sau thay đổi lớn | Đo khả năng duy trì phân loại theo vòng đời |

Chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, người chịu trách nhiệm và chu kỳ báo cáo. Không nên chỉ tối ưu tỷ lệ hoàn thành bằng cách gán mức mặc định cho mọi tài sản. Cần kiểm tra chất lượng phân loại bằng mẫu và so sánh với bằng chứng thực tế.

## 15. Ví dụ thực tế: phân loại nền tảng dịch vụ khách hàng

Một tổ chức cung cấp dịch vụ số có cổng khách hàng cho phép đăng nhập, tra cứu hồ sơ, gửi yêu cầu hỗ trợ và nhận thông báo. Nền tảng phụ thuộc vào dịch vụ định danh dùng chung, cơ sở dữ liệu khách hàng, API gateway, dịch vụ gửi thư và nhà cung cấp đám mây.

### Nhận diện tài sản

Danh mục gồm cổng web, API, cơ sở dữ liệu, dịch vụ định danh, hệ thống gửi thông báo, nền tảng đám mây, tài khoản quản trị, khóa API, nhật ký và đội vận hành. Mỗi thành phần có mã định danh và chủ sở hữu.

### Đánh giá và phân loại

| Tài sản | Loại | Độ nhạy cảm dữ liệu | Trọng yếu | Lý do |
|---|---|---|---|---|
| Cổng khách hàng | Ứng dụng/dịch vụ | Mật | Trọng yếu | Kênh giao dịch chính, ảnh hưởng nhiều khách hàng |
| Cơ sở dữ liệu khách hàng | Dữ liệu/hệ thống | Mật hoặc hạn chế tùy trường dữ liệu | Trọng yếu | Chứa thông tin nhận diện và lịch sử giao dịch |
| Dịch vụ định danh | Dịch vụ dùng chung | Có thể xử lý thông tin xác thực hạn chế cao | Trọng yếu | Nhiều ứng dụng phụ thuộc, ảnh hưởng rộng khi gián đoạn |
| Dịch vụ gửi thông báo | Dịch vụ bên ngoài | Nội bộ hoặc mật tùy nội dung | Cao | Ảnh hưởng việc nhận thông tin, có thể có kênh thay thế |
| Công cụ báo cáo nội bộ | Phần mềm | Nội bộ hoặc mật tùy dữ liệu | Trung bình | Phục vụ phân tích, có thể trì hoãn trong thời gian ngắn |
| Môi trường thử nghiệm không dùng dữ liệu thật | Môi trường/phần mềm | Nội bộ | Thấp | Phạm vi hẹp, có thể tái tạo |

Mức cụ thể cần được xác nhận bằng phân loại dữ liệu, BIA, yêu cầu hợp đồng và kiến trúc thực tế. Nếu môi trường thử nghiệm dùng bản sao dữ liệu khách hàng thật, yêu cầu bảo vệ dữ liệu tương ứng vẫn phải áp dụng dù mức trọng yếu hoạt động của môi trường thấp.

### Liên kết với kiểm soát

Với cơ sở dữ liệu và dịch vụ định danh, tổ chức áp dụng quyền tối thiểu, xác thực mạnh, quản lý tài khoản đặc quyền, mã hóa, nhật ký và giám sát. Cổng khách hàng cần kiểm soát thay đổi, kiểm thử bảo mật, bảo vệ API và kế hoạch phục hồi. Nhà cung cấp đám mây được đánh giá theo dữ liệu xử lý, quyền truy cập, phụ thuộc và nghĩa vụ hợp đồng. Môi trường thử nghiệm vẫn phải ngăn truy cập trái phép và kiểm soát cấu hình.

### Rà soát

Khi cổng khách hàng bắt đầu xử lý thêm dữ liệu nhạy cảm, dịch vụ định danh được dùng cho nhiều ứng dụng mới hoặc nhà cung cấp thay đổi vùng lưu trữ, chủ sở hữu phải đánh giá lại phân loại và yêu cầu kiểm soát. Mọi thay đổi được ghi nhận trong danh mục và có bằng chứng xác nhận.

## 16. Sai lầm thường gặp

- **Chỉ kiểm kê phần cứng:** bỏ sót dữ liệu, phần mềm, tài khoản, dịch vụ và nhà cung cấp.
- **Đồng nhất phân loại tài sản với phân loại dữ liệu:** không nhận diện mức trọng yếu, phụ thuộc và yêu cầu phục hồi.
- **Chỉ dựa vào giá trị thay thế:** bỏ qua tác động đến khách hàng, hoạt động và nghĩa vụ.
- **Dùng một nhãn cho mọi chiều:** làm mất thông tin về độ nhạy cảm, CIA và trọng yếu.
- **Lấy trung bình để hạ mức:** che khuất dữ liệu nhạy cảm hoặc một hậu quả nghiêm trọng.
- **Không xác định chủ sở hữu:** không ai chịu trách nhiệm xác nhận và cập nhật phân loại.
- **Bỏ qua tài sản dùng chung:** đánh giá thấp tác động lan rộng của định danh, mạng hoặc nền tảng lõi.
- **Không xem xét nhà cung cấp:** bỏ sót dữ liệu và quyền truy cập nằm ngoài tổ chức.
- **Coi nhãn là kiểm soát:** gắn nhãn nhưng không có quyền truy cập, mã hóa hoặc giám sát tương ứng.
- **Không cập nhật theo vòng đời:** tài sản và dữ liệu thay đổi nhưng phân loại giữ nguyên.
- **Không có bằng chứng:** không thể giải thích vì sao tài sản được gán mức cụ thể.
- **Gán mức thấp khi thiếu dữ liệu:** biến sự không chắc chắn thành cảm giác rủi ro thấp.

## 17. Danh sách kiểm tra phân loại tài sản

Khi hoàn thành một lần phân loại, chủ sở hữu hoặc người đánh giá có thể xác nhận:

- Tài sản đã có mã định danh và mô tả rõ ràng.
- Loại tài sản và mục đích sử dụng đã được xác định.
- Chủ sở hữu và người quản lý đã được chỉ định.
- Dữ liệu, độ nhạy cảm và nghĩa vụ liên quan đã được nhận diện.
- Yêu cầu bảo mật, toàn vẹn và sẵn sàng đã được đánh giá.
- Mức trọng yếu và tác động gián đoạn có căn cứ.
- Phụ thuộc, kết nối và nhà cung cấp đã được ghi nhận.
- Mức phân loại được gán theo tiêu chí thống nhất.
- Yêu cầu kiểm soát tương ứng đã được xác định.
- Kết quả và căn cứ được lưu để truy vết.
- Lịch rà soát và sự kiện kích hoạt cập nhật đã được đặt.

## 18. Kết luận

Asset classification giúp tổ chức hiểu tài sản nào đang tồn tại, tài sản có giá trị và mức nhạy cảm ra sao, hoạt động phụ thuộc vào đâu và cần áp dụng yêu cầu bảo vệ nào. Một phương pháp tốt phân biệt loại tài sản, độ nhạy cảm thông tin, yêu cầu CIA, mức trọng yếu, nghĩa vụ và phụ thuộc; sau đó kết hợp các chiều này để xác định kiểm soát phù hợp.

Phân loại cần có chủ sở hữu, căn cứ, bằng chứng và được cập nhật trong suốt vòng đời tài sản. Khi kết quả được liên kết với đánh giá rủi ro, khẩu vị, kế hoạch xử lý và giám sát, tổ chức có thể ưu tiên nguồn lực, giải trình quyết định và chứng minh việc bảo vệ tài sản trong hoạt động quản trị rủi ro an toàn thông tin.
