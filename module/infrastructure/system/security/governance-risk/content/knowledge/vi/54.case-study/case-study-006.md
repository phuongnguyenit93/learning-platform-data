# Case study: xây dựng chương trình tuân thủ an toàn thông tin

Chương trình tuân thủ (compliance program) giúp tổ chức xác định nghĩa vụ cần đáp ứng, chuyển nghĩa vụ thành chính sách và kiểm soát, phân công trách nhiệm, thu thập bằng chứng và theo dõi việc thực hiện. Trong quản trị rủi ro an toàn thông tin, tuân thủ không chỉ là chuẩn bị tài liệu để đánh giá. Chương trình cần gắn yêu cầu với hoạt động thực tế, nhận diện khoảng trống, xử lý rủi ro và giúp lãnh đạo biết tổ chức đang đáp ứng đến đâu.

Bài case study này mô phỏng một doanh nghiệp dịch vụ số xây dựng chương trình tuân thủ sau khi mở rộng hoạt động, xử lý nhiều dữ liệu khách hàng và sử dụng thêm nhà cung cấp đám mây. Tình huống minh họa cách thiết lập phạm vi, lập danh mục nghĩa vụ, đánh giá rủi ro, thiết kế kiểm soát, phân công vai trò, quản lý bằng chứng và báo cáo tiến độ. Tên tổ chức, số liệu, thời hạn và ngưỡng trong tình huống đều là giả định để phục vụ học tập.

## 1. Bối cảnh tổ chức

Công ty An Tín là doanh nghiệp cung cấp nền tảng quản lý đơn hàng và chăm sóc khách hàng cho các doanh nghiệp bán lẻ. Công ty có khoảng 420 nhân viên, văn phòng tại hai thành phố và đội kỹ thuật làm việc phân tán. Nền tảng được triển khai trên hạ tầng đám mây, tích hợp với cổng thanh toán, dịch vụ gửi email, hệ thống CRM và một số nhà cung cấp hỗ trợ vận hành.

Trong ba năm, công ty tăng nhanh số lượng khách hàng và mở rộng loại dữ liệu được xử lý. Nền tảng hiện lưu thông tin tài khoản, thông tin liên hệ, lịch sử giao dịch, yêu cầu hỗ trợ và một số tệp khách hàng tải lên. Các đơn vị nghiệp vụ sử dụng dữ liệu này để hỗ trợ đơn hàng, đối soát và báo cáo.

Trước đây, các hoạt động tuân thủ được thực hiện rời rạc. Nhóm an toàn thông tin duy trì chính sách truy cập và xử lý lỗ hổng; nhóm pháp chế theo dõi hợp đồng; nhóm vận hành quản lý sao lưu; nhóm nhân sự tổ chức đào tạo; mỗi đơn vị lưu bằng chứng ở một nơi. Khi khách hàng lớn yêu cầu chứng minh kiểm soát, công ty mất nhiều thời gian thu thập tài liệu và phát hiện rằng một số quy trình không có người chịu trách nhiệm rõ ràng.

Ban điều hành quyết định xây dựng chương trình tuân thủ thống nhất nhằm:

- Xác định nghĩa vụ pháp lý, hợp đồng và yêu cầu nội bộ có liên quan đến hoạt động.
- Biết hệ thống, dữ liệu, đơn vị và nhà cung cấp nào thuộc phạm vi.
- Đánh giá khoảng trống và ưu tiên khắc phục theo rủi ro.
- Phân công chủ sở hữu cho từng nghĩa vụ và kiểm soát.
- Tạo bằng chứng có thể truy vết, cập nhật và kiểm tra.
- Cung cấp báo cáo đáng tin cậy cho lãnh đạo, khách hàng và hoạt động kiểm toán.

## 2. Vấn đề ban đầu và các dấu hiệu cảnh báo

Trong buổi rà soát đầu tiên, nhóm dự án ghi nhận một số vấn đề:

| Dấu hiệu | Tình trạng ban đầu | Rủi ro quản trị |
|---|---|---|
| Nghĩa vụ chưa được tập trung | Các yêu cầu nằm trong hợp đồng, chính sách, bảng tính và email riêng lẻ. | Có thể bỏ sót nghĩa vụ hoặc áp dụng không nhất quán. |
| Phạm vi không rõ | Chưa có danh sách hệ thống và nhà cung cấp gắn với từng nghĩa vụ. | Khó biết kiểm soát nào cần áp dụng ở đâu. |
| Chủ sở hữu mơ hồ | Một số kiểm soát được ghi tên phòng ban nhưng không có người chịu trách nhiệm cuối cùng. | Công việc có thể bị trì hoãn hoặc không ai xác nhận kết quả. |
| Bằng chứng phân tán | Ảnh chụp, log, biên bản và chính sách lưu ở nhiều kho. | Khó chứng minh tính đầy đủ, phiên bản và thời điểm. |
| Kiểm soát chưa được kiểm tra | Có chính sách nhưng chưa xác minh việc thực hiện định kỳ. | Tổ chức có thể nhầm giữa thiết kế kiểm soát và hiệu lực thực tế. |
| Ngoại lệ kéo dài | Một số tài khoản dùng chung và thành phần cũ được chấp nhận qua nhiều kỳ. | Rủi ro còn lại không được xem xét lại đúng hạn. |
| Báo cáo thiếu nhất quán | Các đơn vị dùng định nghĩa khác nhau cho cùng một chỉ số. | Lãnh đạo khó so sánh và ưu tiên nguồn lực. |

Nhóm dự án nhận ra rằng chỉ tạo thêm một thư mục chính sách hoặc chuẩn bị tài liệu trước kỳ đánh giá sẽ không giải quyết được nguyên nhân. Chương trình cần bao quát từ nghĩa vụ đến kiểm soát, từ chủ sở hữu đến bằng chứng và từ phát hiện đến hành động khắc phục.

## 3. Thiết lập quản trị chương trình

Ban điều hành chỉ định một nhà tài trợ cấp cao và thành lập nhóm điều phối gồm đại diện an toàn thông tin, pháp chế, tuân thủ, công nghệ, vận hành, nhân sự, mua sắm và các chủ sở hữu nghiệp vụ. Nhóm thống nhất rằng mỗi nghĩa vụ phải có người chịu trách nhiệm, phạm vi áp dụng, kiểm soát tương ứng và bằng chứng cần lưu.

### 3.1. Cơ cấu vai trò

| Vai trò | Trách nhiệm trong chương trình |
|---|---|
| Nhà tài trợ chương trình | Bảo đảm định hướng, nguồn lực và xử lý xung đột ưu tiên; xem xét rủi ro trọng yếu. |
| Compliance program lead | Điều phối kế hoạch, duy trì danh mục nghĩa vụ, theo dõi tiến độ và tổng hợp báo cáo. |
| Pháp chế/tuân thủ | Diễn giải yêu cầu, xác định phạm vi áp dụng, rà soát thay đổi và tư vấn nghĩa vụ. |
| CISO hoặc security lead | Chuyển yêu cầu thành kiểm soát an toàn thông tin, theo dõi rủi ro và đánh giá hiệu lực. |
| Chủ sở hữu kiểm soát | Thực hiện kiểm soát, cung cấp bằng chứng và xử lý thiếu sót trong phạm vi được giao. |
| Chủ sở hữu nghiệp vụ/dữ liệu | Xác định mục đích, mức độ quan trọng, dữ liệu và tác động đến hoạt động. |
| Quản lý nhà cung cấp | Theo dõi nghĩa vụ của bên thứ ba, hợp đồng, đánh giá và bằng chứng. |
| Kiểm toán nội bộ | Đánh giá độc lập theo kế hoạch và báo cáo phát hiện; không thay thế trách nhiệm vận hành kiểm soát. |
| Ủy ban rủi ro | Xem xét trường hợp vượt ngưỡng, ngoại lệ trọng yếu và rủi ro còn lại. |

### 3.2. Phân biệt trách nhiệm thực hiện và xác nhận

Người vận hành kiểm soát có thể cung cấp bằng chứng về công việc đã làm, nhưng việc tự xác nhận hiệu lực mà không có kiểm tra phù hợp có thể tạo điểm mù. Công ty phân biệt:

- Người thiết kế kiểm soát: xác định mục tiêu, phương pháp và yêu cầu.
- Người vận hành kiểm soát: thực hiện hoạt động theo lịch hoặc theo sự kiện.
- Người sở hữu kiểm soát: chịu trách nhiệm cuối cùng về việc kiểm soát được thực hiện và có hiệu lực.
- Người kiểm tra: xác minh độc lập hoặc rà soát theo cơ chế được quy định.

Ở tổ chức nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng xung đột lợi ích và giới hạn xác minh cần được nhận diện. Những kiểm soát trọng yếu nên có cơ chế kiểm tra độc lập phù hợp.

## 4. Xác định phạm vi chương trình

Nhóm không bắt đầu bằng cách tuyên bố mọi hoạt động của công ty đều nằm trong cùng một phạm vi. Họ xác định phạm vi dựa trên dịch vụ, dữ liệu, nghĩa vụ và rủi ro.

### 4.1. Phạm vi dịch vụ và quy trình

Phạm vi ban đầu bao gồm:

- Nền tảng quản lý đơn hàng và cổng khách hàng.
- Dịch vụ xác thực, API và cơ sở dữ liệu sản xuất.
- Kho lưu trữ tệp và dịch vụ gửi thông báo.
- Quy trình hỗ trợ khách hàng, xử lý yêu cầu và đối soát giao dịch.
- Môi trường phát triển, kiểm thử, triển khai và vận hành.
- Nhân viên, nhà thầu và nhà cung cấp có quyền truy cập vào hệ thống hoặc dữ liệu trong phạm vi.

Các công cụ văn phòng không trực tiếp vận hành dịch vụ được ghi nhận như hệ thống hỗ trợ, sau đó xác định yêu cầu áp dụng phù hợp. Cách làm này giúp tránh bỏ sót các hệ thống phụ trợ mà vẫn giữ phạm vi có thể quản lý.

### 4.2. Phạm vi dữ liệu

Nhóm lập danh mục dữ liệu gồm thông tin tài khoản, thông tin liên hệ, lịch sử đơn hàng, nội dung hỗ trợ, tệp khách hàng và nhật ký hệ thống. Mỗi nhóm được gắn với chủ sở hữu, mục đích, phân loại, nơi lưu, bên nhận và thời hạn lưu giữ dự kiến.

### 4.3. Phạm vi nhà cung cấp

Các nhà cung cấp được phân loại theo quyền truy cập, loại dữ liệu, mức độ phụ thuộc và ảnh hưởng đến dịch vụ. Nhà cung cấp hạ tầng, xác thực và lưu trữ dữ liệu được ưu tiên đánh giá trước; dịch vụ ít quyền truy cập hoặc không xử lý dữ liệu khách hàng có thể được xem xét theo mức rủi ro thấp hơn.

### 4.4. Ghi nhận ngoài phạm vi

Mọi thành phần được loại khỏi phạm vi cần có lý do, người xác nhận và điều kiện xem xét lại. “Không liên quan” không phải lý do đủ rõ nếu chưa xác định thành phần đó không xử lý dữ liệu, không kết nối và không ảnh hưởng đến dịch vụ trong phạm vi.

## 5. Lập danh mục nghĩa vụ tuân thủ

Sau khi xác định phạm vi, nhóm lập **danh mục nghĩa vụ (obligations register)**. Đây là nơi tập hợp yêu cầu pháp lý, hợp đồng, tiêu chuẩn được lựa chọn và chính sách nội bộ mà công ty cam kết thực hiện.

### 5.1. Nguồn nghĩa vụ

Nhóm rà soát các nguồn:

- Quy định pháp luật áp dụng theo nơi hoạt động, loại dịch vụ và dữ liệu được xử lý.
- Hợp đồng với khách hàng, đối tác, nhà cung cấp và các cam kết dịch vụ.
- Yêu cầu bảo mật trong hồ sơ mời thầu hoặc thỏa thuận thương mại.
- Tiêu chuẩn hoặc khuôn khổ quản lý mà công ty tự nguyện áp dụng hoặc cam kết với khách hàng.
- Chính sách, quy trình và yêu cầu nội bộ đã được phê duyệt.
- Điều kiện bảo hiểm, yêu cầu của ngân hàng hoặc đối tác thanh toán nếu có.

Không phải mọi tiêu chuẩn đều tự động trở thành nghĩa vụ pháp lý. Nhóm ghi rõ nguồn, tính chất bắt buộc hoặc tự nguyện, phạm vi và người xác nhận. Với quy định pháp luật, pháp chế hoặc chuyên gia có thẩm quyền cần xác minh văn bản hiện hành, hiệu lực và cách áp dụng vào tình huống cụ thể.

### 5.2. Cấu trúc danh mục nghĩa vụ

| Trường | Mô tả |
|---|---|
| Obligation ID | Mã định danh duy nhất. |
| Nguồn yêu cầu | Quy định, hợp đồng, tiêu chuẩn hoặc chính sách. |
| Điều khoản/yêu cầu | Nội dung cần đáp ứng, diễn đạt ngắn gọn và có tham chiếu. |
| Tính chất | Pháp lý, hợp đồng, tiêu chuẩn tự nguyện hoặc nội bộ. |
| Phạm vi | Dịch vụ, dữ liệu, đơn vị, hệ thống và nhà cung cấp liên quan. |
| Chủ sở hữu | Người chịu trách nhiệm giải thích hoặc bảo đảm thực hiện. |
| Kiểm soát liên quan | Kiểm soát hiện có hoặc cần xây dựng. |
| Bằng chứng | Tài liệu hoặc dữ liệu chứng minh. |
| Tần suất | Liên tục, theo sự kiện, hàng tháng, quý hoặc năm. |
| Trạng thái | Chưa đánh giá, đạt, một phần, chưa đạt hoặc chưa đủ bằng chứng. |
| Ngày rà soát | Thời điểm kiểm tra gần nhất và lịch tiếp theo. |

### 5.3. Ví dụ nghĩa vụ minh họa

| ID | Nguồn giả định | Yêu cầu tóm tắt | Phạm vi chính |
|---|---|---|---|
| O-01 | Hợp đồng khách hàng A | Giới hạn truy cập dữ liệu khách hàng theo nhu cầu công việc và lưu bằng chứng rà soát quyền. | CRM, cổng khách hàng, nhân viên hỗ trợ. |
| O-02 | Chính sách nội bộ | Tài khoản đặc quyền phải được phê duyệt, bảo vệ và rà soát định kỳ. | Hệ thống sản xuất và hạ tầng. |
| O-03 | Thỏa thuận nhà cung cấp | Nhà cung cấp phải thông báo sự cố theo thời hạn hợp đồng và hỗ trợ điều tra. | Hạ tầng đám mây và dịch vụ xử lý dữ liệu. |
| O-04 | Yêu cầu quyền riêng tư áp dụng | Xử lý dữ liệu cá nhân theo mục đích đã xác định và có quy trình tiếp nhận yêu cầu của cá nhân. | Dữ liệu khách hàng và nhân viên. |
| O-05 | Chính sách liên tục kinh doanh | Dịch vụ trọng yếu phải có sao lưu và khả năng khôi phục được kiểm thử. | Nền tảng đơn hàng và cơ sở dữ liệu. |

Các dòng trên là ví dụ nội bộ, không trích dẫn hoặc thay thế một điều khoản pháp luật cụ thể. Trong thực tế, công ty phải ghi chính xác nguồn và nội dung nghĩa vụ đã được xác minh.

## 6. Chuyển nghĩa vụ thành kiểm soát

Một nghĩa vụ thường được hỗ trợ bởi nhiều kiểm soát; một kiểm soát cũng có thể hỗ trợ nhiều nghĩa vụ. Nhóm xây dựng **ma trận nghĩa vụ – kiểm soát (obligation-to-control mapping)** để thể hiện mối liên hệ này.

Ví dụ:

| Nghĩa vụ | Kiểm soát | Chủ sở hữu kiểm soát | Bằng chứng |
|---|---|---|---|
| O-01: giới hạn truy cập dữ liệu | AC-01: cấp quyền theo vai trò và nhu cầu công việc | Chủ sở hữu ứng dụng | Ma trận quyền, yêu cầu cấp quyền và phê duyệt. |
| O-01: rà soát quyền | AC-02: rà soát tài khoản theo chu kỳ | Quản lý hệ thống | Báo cáo rà soát, ngoại lệ và xác nhận thu hồi. |
| O-02: bảo vệ tài khoản đặc quyền | IAM-03: MFA và quản lý phiên đặc quyền | IAM lead | Cấu hình, báo cáo bao phủ và log xác thực. |
| O-03: thông báo sự cố nhà cung cấp | VRM-02: điều khoản thông báo và quy trình tiếp nhận | Vendor manager | Hợp đồng, danh bạ liên hệ và hồ sơ diễn tập. |
| O-04: xử lý yêu cầu cá nhân | PRIV-04: tiếp nhận, xác minh và theo dõi yêu cầu | Privacy lead | Sổ yêu cầu, thời điểm xử lý và kết quả. |
| O-05: khả năng khôi phục | BCM-05: sao lưu và diễn tập khôi phục | Chủ sở hữu dịch vụ | Chính sách sao lưu, log và biên bản diễn tập. |

### 6.1. Mô tả kiểm soát có thể kiểm tra

Mỗi kiểm soát nên có:

- Mục tiêu và rủi ro mà kiểm soát xử lý.
- Phạm vi hệ thống, dữ liệu và đơn vị áp dụng.
- Người thực hiện, người sở hữu và người kiểm tra.
- Cách thức thực hiện và tần suất.
- Điều kiện đạt, ngoại lệ và hành động khi thất bại.
- Bằng chứng cần lưu, thời hạn lưu và nơi lưu.

Ví dụ, “rà soát quyền định kỳ” chưa đủ cụ thể. Một mô tả tốt hơn là: “Mỗi quý, quản lý hệ thống xuất danh sách tài khoản và quyền trên các ứng dụng trong phạm vi, gửi chủ sở hữu nghiệp vụ xác nhận nhu cầu, ghi nhận tài khoản không còn cần, tạo yêu cầu thu hồi và lưu báo cáo cùng xác nhận hoàn tất.”

### 6.2. Kiểm soát thiết kế và kiểm soát vận hành

Kiểm soát thiết kế mô tả cách hoạt động cần diễn ra. Kiểm soát vận hành chứng minh hoạt động thực sự được thực hiện và đạt mục tiêu trong kỳ. Một chính sách yêu cầu rà soát quyền là bằng chứng về thiết kế; báo cáo rà soát, quyết định xử lý và xác nhận thu hồi mới cho thấy việc vận hành.

Chương trình cần đánh giá cả hai. Nếu kiểm soát được thiết kế hợp lý nhưng không có người thực hiện hoặc không lưu bằng chứng, khoảng trống vẫn tồn tại.

## 7. Đánh giá khoảng trống và rủi ro tuân thủ

Nhóm so sánh nghĩa vụ và kiểm soát yêu cầu với thực trạng. Trạng thái “đạt” chỉ được ghi khi có bằng chứng phù hợp, phạm vi đầy đủ và kết quả kiểm tra đáp ứng tiêu chí.

### 7.1. Phân loại trạng thái

| Trạng thái | Cách hiểu |
|---|---|
| Đạt (Compliant) | Yêu cầu được đáp ứng trong phạm vi và kỳ đánh giá; bằng chứng phù hợp. |
| Đạt một phần (Partially compliant) | Một phần phạm vi hoặc tiêu chí đã đạt nhưng còn khoảng trống xác định được. |
| Chưa đạt (Non-compliant) | Có bằng chứng cho thấy yêu cầu chưa được đáp ứng. |
| Chưa đủ bằng chứng (Insufficient evidence) | Chưa thể kết luận vì thiếu, không đầy đủ hoặc không đáng tin cậy về bằng chứng. |
| Chưa áp dụng (Not applicable) | Có lý do được xác minh rằng yêu cầu không áp dụng cho phạm vi cụ thể. |

Không nên dùng “chưa đủ bằng chứng” như một cách né kết luận. Trạng thái này phải có người bổ sung dữ liệu, thời hạn và cách xác minh.

### 7.2. Ví dụ khoảng trống

Rà soát ban đầu của An Tín cho thấy:

| Kiểm soát | Thực trạng | Khoảng trống |
|---|---|---|
| AC-01: cấp quyền theo vai trò | Có ma trận vai trò cho ứng dụng chính, nhưng hai công cụ hỗ trợ chưa áp dụng. | Phạm vi chưa đầy đủ; quyền tại công cụ hỗ trợ chưa được rà soát. |
| AC-02: rà soát quyền quý | Có báo cáo cho hai quý gần nhất; một số tài khoản dịch vụ chưa có chủ sở hữu xác nhận. | Chưa chứng minh được toàn bộ tài khoản có nhu cầu hợp lệ. |
| IAM-03: MFA cho tài khoản đặc quyền | Đã bật cho phần lớn quản trị viên; một tài khoản khẩn cấp có ngoại lệ. | Ngoại lệ chưa có thời hạn và biện pháp giám sát riêng. |
| VRM-02: thông báo sự cố nhà cung cấp | Hợp đồng có điều khoản nhưng danh bạ liên hệ chưa cập nhật. | Quy trình thực tế có thể không đáp ứng thời gian phối hợp. |
| BCM-05: khôi phục | Có sao lưu hằng ngày nhưng chưa diễn tập khôi phục toàn bộ dịch vụ. | Chưa chứng minh RTO/RPO có thể đạt. |

### 7.3. Đánh giá rủi ro

Khoảng trống tuân thủ có thể tạo rủi ro pháp lý, hợp đồng, vận hành, tài chính, quyền riêng tư hoặc uy tín. Nhóm không chỉ đếm số kiểm soát chưa đạt mà phải xác định kịch bản và hậu quả.

Ví dụ:

> Do tài khoản đặc quyền ngoại lệ chưa có thời hạn và chưa được giám sát tăng cường, tài khoản có thể tiếp tục được sử dụng ngoài nhu cầu, dẫn đến truy cập hoặc thay đổi trái phép dữ liệu khách hàng và khó truy vết trách nhiệm.

Đánh giá likelihood và impact theo phương pháp của tổ chức. Khi dùng thang điểm định tính, ghi kỳ đánh giá, bằng chứng, giả định và độ tin cậy. Với nghĩa vụ có hậu quả lớn, cần xem xét quy tắc escalation riêng ngay cả khi xác suất được đánh giá thấp.

## 8. Ưu tiên kế hoạch khắc phục

Không phải mọi khoảng trống đều có thể khắc phục cùng lúc. Nhóm xếp ưu tiên dựa trên:

- Mức độ và tính chất nghĩa vụ.
- Tác động đến khách hàng, dữ liệu cá nhân và dịch vụ thiết yếu.
- Khả năng xảy ra và mức rủi ro hiện tại.
- Thời hạn hợp đồng hoặc thời hạn pháp lý đã được xác minh.
- Mức độ phơi nhiễm và phạm vi hệ thống.
- Khả năng triển khai kiểm soát tạm thời.
- Chi phí, phụ thuộc và thời gian khắc phục.

### 8.1. Kế hoạch theo giai đoạn

An Tín chia công việc thành ba nhóm:

| Giai đoạn | Ưu tiên | Kết quả dự kiến |
|---|---|---|
| 0–30 ngày | Xác minh tài khoản đặc quyền, xử lý tài khoản không rõ chủ sở hữu, cập nhật đầu mối sự cố nhà cung cấp. | Giảm rủi ro truy cập và cải thiện khả năng phối hợp. |
| 31–60 ngày | Hoàn thiện phạm vi rà soát quyền, kiểm tra quy trình yêu cầu dữ liệu cá nhân, lập kế hoạch diễn tập khôi phục. | Mở rộng độ bao phủ và tạo bằng chứng vận hành. |
| 61–90 ngày | Diễn tập khôi phục, đánh giá lại nhà cung cấp, kiểm tra hiệu lực kiểm soát và cập nhật hồ sơ. | Xác nhận kiểm soát trọng yếu và đánh giá rủi ro còn lại. |

Mốc thời gian này là kế hoạch giả định cho tình huống. Trong thực tế, thời hạn phải dựa trên mức độ rủi ro, năng lực và nghĩa vụ đã xác minh.

### 8.2. Kế hoạch hành động

| ID | Hành động | Chủ sở hữu | Hạn giả định | Tiêu chí hoàn thành |
|---|---|---|---|---|
| A-01 | Xác định chủ sở hữu cho toàn bộ tài khoản đặc quyền và thu hồi tài khoản không còn cần. | IAM lead | Ngày 15 | 100% tài khoản trong phạm vi có chủ sở hữu hoặc đã bị vô hiệu hóa theo phê duyệt. |
| A-02 | Đặt thời hạn và biện pháp giám sát cho ngoại lệ MFA. | Security lead | Ngày 20 | Ngoại lệ có người phê duyệt, thời hạn, kiểm soát bù trừ và lịch xem xét. |
| A-03 | Cập nhật danh bạ và diễn tập quy trình thông báo sự cố nhà cung cấp. | Vendor manager | Ngày 30 | Đầu mối được xác minh và kết quả diễn tập được lưu. |
| A-04 | Hoàn thiện quy trình xử lý yêu cầu dữ liệu cá nhân. | Privacy lead | Ngày 45 | Có kênh tiếp nhận, người xử lý, theo dõi thời hạn và bằng chứng đóng yêu cầu. |
| A-05 | Diễn tập khôi phục dịch vụ trọng yếu. | Service owner | Ngày 75 | Kết quả đo RTO/RPO, vấn đề và hành động khắc phục được ghi nhận. |

Mỗi hành động cần được liên kết với nghĩa vụ, kiểm soát và rủi ro tương ứng. Nếu hạn thay đổi, chủ sở hữu phải nêu lý do, tác động và biện pháp tạm thời; không chỉ cập nhật ngày trong bảng.

## 9. Quản lý ngoại lệ và rủi ro còn lại

Có thể có trường hợp kiểm soát chưa thể triển khai ngay vì giới hạn kỹ thuật, phụ thuộc nhà cung cấp hoặc ảnh hưởng lớn đến hoạt động. Khi đó, tổ chức cần quản lý ngoại lệ theo quy trình chính thức.

Một hồ sơ ngoại lệ cần ghi:

- Yêu cầu hoặc kiểm soát chưa đáp ứng.
- Hệ thống, dữ liệu và phạm vi bị ảnh hưởng.
- Lý do và bằng chứng hỗ trợ việc xin ngoại lệ.
- Rủi ro hiện tại, hậu quả và giới hạn của đánh giá.
- Biện pháp bù trừ đang vận hành.
- Người sở hữu rủi ro và người có thẩm quyền phê duyệt.
- Ngày bắt đầu, ngày hết hạn và điều kiện xem xét lại.
- Kế hoạch khắc phục hoặc phương án thay thế.

Trong tình huống An Tín, một tài khoản khẩn cấp chưa thể bật MFA ngay do phụ thuộc kỹ thuật của hệ thống cũ. Công ty không ghi đơn giản “đã chấp nhận”. Nhóm yêu cầu tài khoản chỉ được kích hoạt theo quy trình có phê duyệt kép, lưu log, giám sát phiên và kiểm tra sau mỗi lần sử dụng; ngoại lệ có thời hạn ngắn và kế hoạch thay thế xác thực.

Rủi ro còn lại phải được đánh giá sau khi xem xét kiểm soát đang vận hành. Nếu vượt appetite hoặc tolerance, cần chuyển cấp đến người có thẩm quyền theo chính sách. Việc chấp nhận rủi ro không làm mất nghĩa vụ pháp lý hoặc hợp đồng; pháp chế cần xác định liệu ngoại lệ có được phép hay không.

## 10. Xây dựng kho bằng chứng

Chương trình tuân thủ cần bằng chứng cho thấy kiểm soát được thiết kế và vận hành. An Tín thiết lập kho bằng chứng có quyền truy cập theo vai trò, quy tắc đặt tên, phiên bản, thời hạn lưu và lịch rà soát.

### 10.1. Tiêu chí của bằng chứng tốt

Bằng chứng nên:

- Liên quan trực tiếp đến yêu cầu hoặc kiểm soát.
- Bao phủ đúng hệ thống, đơn vị, kỳ và mẫu được đánh giá.
- Có nguồn gốc, thời điểm tạo hoặc trích xuất và người xác nhận.
- Đầy đủ để người khác kiểm tra lại kết luận.
- Được bảo vệ khỏi sửa đổi hoặc truy cập không phù hợp.
- Có thể truy vết đến hành động, phê duyệt và kết quả.
- Được lưu theo thời hạn và quy định áp dụng.

### 10.2. Ví dụ bằng chứng theo kiểm soát

| Kiểm soát | Bằng chứng yếu | Bằng chứng phù hợp hơn |
|---|---|---|
| Rà soát quyền | Email nói “đã rà soát”. | Danh sách tài khoản tại thời điểm chốt, xác nhận chủ sở hữu, ngoại lệ, yêu cầu thu hồi và kết quả hoàn tất. |
| MFA | Ảnh chụp cấu hình của một tài khoản. | Báo cáo bao phủ toàn bộ tài khoản trong phạm vi, danh sách ngoại lệ và kiểm tra mẫu. |
| Sao lưu | Chính sách sao lưu. | Cấu hình, log tác vụ, cảnh báo lỗi, mẫu kiểm tra và biên bản khôi phục. |
| Đào tạo | Danh sách khóa học. | Danh sách người thuộc phạm vi, trạng thái hoàn thành, nội dung, kết quả đánh giá và xử lý người chưa hoàn thành. |
| Nhà cung cấp | Hợp đồng có điều khoản bảo mật. | Hợp đồng hiện hành, đánh giá rủi ro, báo cáo kiểm soát, vấn đề mở và xác nhận khắc phục. |
| Xử lý yêu cầu cá nhân | Mẫu biểu yêu cầu. | Sổ yêu cầu, ngày nhận, xác minh, quyết định, hành động và ngày trả lời. |

### 10.3. Quản lý vòng đời bằng chứng

Mỗi bằng chứng cần gắn với:

1. Mã nghĩa vụ và mã kiểm soát.
2. Hệ thống, đơn vị và kỳ áp dụng.
3. Người tạo, người xác nhận và thời điểm.
4. Phiên bản hoặc nguồn trích xuất.
5. Vị trí lưu và nhóm được phép truy cập.
6. Thời hạn lưu và cách xử lý khi hết hạn.

Không nên lưu ảnh chụp màn hình đơn lẻ nếu báo cáo gốc hoặc log có thể được truy xuất tốt hơn. Bằng chứng cần đủ để xác minh nhưng không nên thu thập quá mức dữ liệu cá nhân hoặc thông tin nhạy cảm không cần thiết.

## 11. Theo dõi hiệu lực kiểm soát

Một chương trình tuân thủ không thể chỉ dựa vào việc kiểm tra tài liệu. Nhóm cần xác định kiểm soát có được thực hiện đúng lịch, đúng phạm vi và đạt mục tiêu không.

### 11.1. Phương pháp kiểm tra

- **Phỏng vấn:** hỏi người thực hiện về cách vận hành, ngoại lệ và vấn đề.
- **Kiểm tra tài liệu:** xem chính sách, quy trình, hợp đồng, phê duyệt và biên bản.
- **Quan sát:** theo dõi hoạt động thực tế khi phù hợp.
- **Kiểm tra cấu hình:** xác minh trạng thái kỹ thuật và phạm vi áp dụng.
- **Lấy mẫu:** chọn giao dịch, tài khoản hoặc sự kiện theo phương pháp có căn cứ.
- **Tái thực hiện:** kiểm tra lại một bước kiểm soát hoặc kết quả được báo cáo.

Phương pháp cần phù hợp với loại kiểm soát. Phỏng vấn đơn thuần không đủ để chứng minh một cấu hình đang bật trên toàn bộ hệ thống; ảnh chụp cấu hình cũng không chứng minh quy trình được thực hiện liên tục.

### 11.2. Đánh giá mẫu

Giả sử kiểm soát rà soát quyền phải được thực hiện mỗi quý. Nhóm chọn mẫu tài khoản từ danh sách đầy đủ tại ngày chốt, kiểm tra xác nhận của chủ sở hữu, đối chiếu với quyền thực tế và xác nhận các tài khoản không còn cần đã được thu hồi.

Nếu mẫu phát hiện tài khoản đã được đánh dấu thu hồi nhưng vẫn hoạt động, nhóm cần mở rộng kiểm tra để xác định phạm vi. Không nên chỉ sửa tài khoản mẫu rồi đóng phát hiện nếu chưa biết nguyên nhân và ảnh hưởng đến các tài khoản khác.

## 12. Chỉ số quản trị chương trình

An Tín xây dựng chỉ số để theo dõi độ bao phủ, tình trạng kiểm soát và tiến độ khắc phục. Chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động.

| Chỉ số | Cách tính minh họa | Mục đích |
|---|---|---|
| Độ bao phủ nghĩa vụ | Số nghĩa vụ đã có chủ sở hữu và kiểm soát / tổng nghĩa vụ trong phạm vi. | Theo dõi mức độ hoàn thiện danh mục. |
| Độ bao phủ bằng chứng | Số kiểm soát có bằng chứng hợp lệ trong kỳ / tổng kiểm soát cần bằng chứng. | Phát hiện thiếu hồ sơ. |
| Tỷ lệ kiểm soát đạt | Số kiểm soát đạt / số kiểm soát đã được đánh giá. | Theo dõi tình trạng tuân thủ, cần đọc cùng phạm vi đánh giá. |
| Hành động quá hạn | Số hành động khắc phục đã quá hạn và chưa được phê duyệt gia hạn. | Nhận diện khoảng trống kéo dài. |
| Ngoại lệ sắp hết hạn | Số ngoại lệ cần quyết định lại trong kỳ tới. | Tránh ngoại lệ tồn tại vô thời hạn. |
| Thời gian xử lý phát hiện | Thời gian trung vị từ khi mở đến khi xác minh khắc phục. | Theo dõi khả năng xử lý. |
| Tỷ lệ nhà cung cấp được rà soát | Nhà cung cấp trọng yếu đã đánh giá / tổng nhà cung cấp trọng yếu. | Theo dõi rủi ro bên thứ ba. |
| Tỷ lệ kiểm soát trọng yếu được kiểm tra hiệu lực | Số kiểm soát trọng yếu đã được kiểm tra / tổng số kiểm soát trọng yếu cần kiểm tra. | Đo độ bao phủ assurance. |

Ví dụ, nếu 84 trong 100 kiểm soát cần bằng chứng có hồ sơ hợp lệ trong kỳ, độ bao phủ bằng chứng là 84%. Con số này không đồng nghĩa 84% nghĩa vụ đã được đáp ứng; cần xem chất lượng bằng chứng, trọng yếu kiểm soát và khoảng trống còn lại.

Không nên đặt mục tiêu 100% cho mọi chỉ số mà không xem xét bản chất. Một số chỉ số cần đạt toàn bộ vì là điều kiện bắt buộc; một số chỉ số phản ánh mức trưởng thành và cần lộ trình cải thiện. Ngưỡng phải được phê duyệt và liên kết với hành động cụ thể.

## 13. Báo cáo cho lãnh đạo

Ban điều hành không cần xem từng log hoặc mọi tài liệu kiểm soát. Họ cần biết chương trình có đang kiểm soát được nghĩa vụ trọng yếu, khoảng trống nào đe dọa mục tiêu và quyết định gì cần được đưa ra.

Báo cáo định kỳ cho lãnh đạo nên có:

- Tóm tắt phạm vi và thay đổi về nghĩa vụ.
- Trạng thái tổng thể, xu hướng và giới hạn dữ liệu.
- Các nghĩa vụ hoặc kiểm soát trọng yếu chưa đạt.
- Rủi ro vượt appetite, ngoại lệ và quyết định chấp nhận.
- Hành động khắc phục quá hạn, nguyên nhân và chủ sở hữu.
- Tình trạng bằng chứng và các vấn đề có thể ảnh hưởng đến đánh giá.
- Nhu cầu ngân sách, nhân lực hoặc chỉ đạo liên đơn vị.

### 13.1. Ví dụ thông điệp điều hành

> Chương trình đã xác định 100 nghĩa vụ thuộc phạm vi ban đầu và phân công chủ sở hữu cho 92 nghĩa vụ. Trong 60 kiểm soát trọng yếu đã được đánh giá, 48 đạt, 8 đạt một phần và 4 chưa đạt. Các khoảng trống ưu tiên liên quan đến quyền đặc quyền, thông báo sự cố nhà cung cấp và khả năng khôi phục dịch vụ. Hai hành động đã quá hạn do phụ thuộc kỹ thuật; chủ sở hữu đã đề xuất biện pháp tạm thời và ngày hoàn thành mới. Ban điều hành cần phê duyệt nguồn lực cho diễn tập khôi phục và yêu cầu các đơn vị hoàn tất xác nhận tài khoản trước kỳ rà soát tiếp theo.

Thông điệp này là ví dụ giả định. Báo cáo thực tế phải sử dụng số liệu đã chốt, nêu mẫu số và giải thích trạng thái theo định nghĩa được phê duyệt.

## 14. Kiểm toán và đánh giá độc lập

Kiểm toán giúp đánh giá độc lập xem chương trình có được thiết kế và vận hành theo tiêu chí đã chọn hay không. Kiểm toán không thay thế chủ sở hữu kiểm soát và không nên trở thành nơi thực hiện thay các hoạt động vận hành.

Trước một cuộc đánh giá, An Tín chuẩn bị:

- Phạm vi, tiêu chí, kỳ đánh giá và danh sách hệ thống.
- Danh mục nghĩa vụ và ma trận nghĩa vụ – kiểm soát.
- Chính sách, quy trình và phiên bản được phê duyệt.
- Bằng chứng vận hành, kết quả kiểm tra và mẫu đã chọn.
- Hồ sơ phát hiện, ngoại lệ, chấp nhận rủi ro và kế hoạch khắc phục.
- Bản ghi quyết định, người phê duyệt và lịch sử thay đổi.

Khi nhận phát hiện, đơn vị được đánh giá cần xác minh sự kiện, hiểu tiêu chí, đánh giá nguyên nhân và phạm vi, sau đó lập kế hoạch khắc phục. Nếu không đồng ý với kết luận, cần cung cấp bằng chứng và lập luận theo quy trình; không nên xóa hoặc thay đổi hồ sơ gốc để làm kết quả trông thuận lợi hơn.

### 14.1. Phân tích nguyên nhân gốc

Một phát hiện “không có bằng chứng rà soát quyền” có thể bắt nguồn từ:

- Không có quy trình hoặc lịch rà soát.
- Có quy trình nhưng không chỉ định người thực hiện.
- Có thực hiện nhưng không lưu bằng chứng.
- Danh sách tài khoản không đầy đủ.
- Hệ thống không hỗ trợ xuất dữ liệu cần thiết.
- Quản lý không xác nhận kết quả đúng hạn.

Mỗi nguyên nhân đòi hỏi biện pháp khác nhau. Đào tạo lại không giải quyết được vấn đề nếu hệ thống không có dữ liệu đầy đủ hoặc không ai được giao trách nhiệm.

## 15. Quản lý thay đổi nghĩa vụ và phạm vi

Nghĩa vụ tuân thủ có thể thay đổi khi công ty ra mắt dịch vụ mới, mở thị trường, xử lý loại dữ liệu mới, ký hợp đồng mới, thay nhà cung cấp hoặc có thay đổi về quy định. Chương trình cần có cơ chế phát hiện và đánh giá thay đổi.

Quy trình quản lý thay đổi có thể gồm:

1. Tiếp nhận thông tin thay đổi từ pháp chế, kinh doanh, mua sắm, sản phẩm hoặc nhà cung cấp.
2. Xác minh nguồn, ngày hiệu lực và phạm vi áp dụng.
3. Xác định nghĩa vụ, hệ thống, dữ liệu và đơn vị bị ảnh hưởng.
4. Đánh giá khoảng trống và rủi ro mới.
5. Cập nhật kiểm soát, hợp đồng, chính sách hoặc đào tạo.
6. Phân công người thực hiện, hạn và bằng chứng.
7. Kiểm tra việc áp dụng và báo cáo kết quả.

Không nên tự động coi mọi thay đổi của một tiêu chuẩn hoặc quy định là áp dụng cho mọi dịch vụ. Pháp chế và chủ sở hữu chương trình cần xác định phạm vi và thời điểm có hiệu lực, sau đó cập nhật hồ sơ có kiểm soát.

## 16. Bài học từ tình huống An Tín

Sau ba tháng triển khai giả định, An Tín đã có danh mục nghĩa vụ tập trung, phạm vi dịch vụ và dữ liệu được xác định, chủ sở hữu cho các kiểm soát trọng yếu và kho bằng chứng có kiểm soát. Các hành động khắc phục được liên kết với rủi ro và báo cáo theo một định nghĩa thống nhất.

Tình huống cho thấy một số bài học:

### 16.1. Bắt đầu từ nghĩa vụ và phạm vi thực tế

Nếu không biết yêu cầu nào áp dụng cho dịch vụ, dữ liệu và nhà cung cấp nào, tổ chức dễ xây kiểm soát thiếu hoặc thừa. Phạm vi cần có căn cứ và người xác nhận.

### 16.2. Giao trách nhiệm đến từng người sở hữu

Ghi tên phòng ban chưa đủ để bảo đảm công việc được thực hiện. Cần xác định người sở hữu, người vận hành, người kiểm tra và người phê duyệt rủi ro.

### 16.3. Chứng minh kiểm soát đang vận hành

Chính sách là điểm khởi đầu. Bằng chứng vận hành và kiểm tra hiệu lực mới cho thấy kiểm soát được thực hiện trong thực tế.

### 16.4. Ưu tiên theo rủi ro

Số lượng khoảng trống không phản ánh đầy đủ mức độ nghiêm trọng. Một ngoại lệ liên quan đến tài khoản đặc quyền có thể cần xử lý trước nhiều thiếu sót tài liệu ít ảnh hưởng hơn.

### 16.5. Duy trì ngoại lệ có thời hạn

Ngoại lệ cần lý do, kiểm soát bù trừ, người phê duyệt, thời hạn và điều kiện đánh giá lại. Nếu không, ngoại lệ tạm thời có thể trở thành trạng thái mặc định.

### 16.6. Dùng báo cáo để thúc đẩy quyết định

Báo cáo cần cho biết vấn đề, tác động, lựa chọn và hành động cần thiết. Một chỉ số đẹp không thay thế việc giải thích khoảng trống và rủi ro còn lại.

## 17. Mô hình vận hành chương trình sau khi thiết lập

Để chương trình không dừng lại sau lần đánh giá đầu tiên, An Tín xây dựng chu kỳ vận hành:

1. Theo dõi nguồn nghĩa vụ và thay đổi.
2. Cập nhật danh mục nghĩa vụ.
3. Ánh xạ phạm vi và kiểm soát.
4. Giao chủ sở hữu vận hành kiểm soát.
5. Thu thập và bảo vệ bằng chứng.
6. Kiểm tra hiệu lực và khoảng trống.
7. Đánh giá rủi ro và lập hành động.
8. Phê duyệt, xử lý hoặc chấp nhận rủi ro.
9. Báo cáo, theo dõi và quay lại bước rà soát nghĩa vụ.

Chu kỳ này cần được hỗ trợ bởi lịch rà soát, công cụ quản lý công việc, kho bằng chứng, quy trình quản lý ngoại lệ và cơ chế escalation. Mỗi bước phải có người chịu trách nhiệm và tiêu chí hoàn thành.

### 17.1. Nhịp vận hành minh họa

| Tần suất | Hoạt động |
|---|---|
| Hằng tháng | Cập nhật hành động khắc phục, ngoại lệ sắp hết hạn, chỉ số và sự kiện mới. |
| Hằng quý | Rà soát kiểm soát trọng yếu, quyền truy cập, bằng chứng và rủi ro vượt ngưỡng. |
| Hằng năm | Rà soát toàn bộ danh mục nghĩa vụ, phạm vi, chính sách và kế hoạch đánh giá độc lập. |
| Theo sự kiện | Đánh giá khi có dịch vụ mới, hợp đồng mới, thay đổi quy định, sự cố hoặc thay đổi nhà cung cấp trọng yếu. |

Tần suất thực tế cần phù hợp mức độ rủi ro, nghĩa vụ và tốc độ thay đổi. Một kiểm soát có rủi ro cao có thể cần theo dõi thường xuyên hơn lịch chung.

## 18. Những quyết định quản trị trong case study

Tình huống An Tín có thể được dùng để thảo luận các quyết định sau:

| Quyết định | Người phù hợp để quyết định | Căn cứ cần có |
|---|---|---|
| Phạm vi dịch vụ nào thuộc chương trình | Nhà tài trợ, chủ sở hữu dịch vụ và compliance lead | Danh mục dịch vụ, dữ liệu, hợp đồng và phụ thuộc. |
| Nghĩa vụ nào áp dụng | Pháp chế/tuân thủ cùng chủ sở hữu liên quan | Nguồn yêu cầu, phạm vi và ngày hiệu lực. |
| Khoảng trống nào cần ưu tiên | Risk owner, security lead và chủ nghiệp vụ | Kịch bản, likelihood, impact, appetite và bằng chứng. |
| Ngoại lệ có được chấp nhận không | Người có thẩm quyền theo chính sách | Rủi ro còn lại, kiểm soát bù trừ, thời hạn và nghĩa vụ. |
| Kiểm soát đã đạt chưa | Chủ sở hữu kiểm soát và người kiểm tra phù hợp | Tiêu chí, phạm vi, kết quả vận hành và bằng chứng. |
| Có cần tăng ngân sách không | Ban điều hành hoặc cấp được ủy quyền | Chi phí, lợi ích, rủi ro trì hoãn và phương án. |

Một quyết định tốt cần ghi rõ ai quyết định, dựa trên thông tin nào, chấp nhận điều gì, thời hạn bao lâu và điều kiện nào khiến quyết định phải được xem xét lại.

## 19. Những sai lầm thường gặp khi xây dựng compliance program

**Bắt đầu bằng việc mua công cụ.** Công cụ có thể hỗ trợ workflow và bằng chứng, nhưng không thay thế việc xác định nghĩa vụ, phạm vi và trách nhiệm.

**Đồng nhất tuân thủ với chứng nhận.** Chứng nhận hoặc đánh giá theo một tiêu chuẩn chỉ phản ánh phạm vi và tiêu chí cụ thể. Tổ chức vẫn cần quản lý các nghĩa vụ khác và duy trì kiểm soát trong vận hành.

**Sao chép danh sách kiểm soát mà không xét bối cảnh.** Một kiểm soát chỉ phù hợp khi gắn với nghĩa vụ, tài sản, rủi ro và cách vận hành thực tế.

**Không xác định chủ sở hữu.** Nếu chỉ ghi tên phòng ban, công việc có thể không được thực hiện hoặc không ai chịu trách nhiệm về ngoại lệ.

**Coi tài liệu là bằng chứng vận hành.** Chính sách chứng minh yêu cầu được thiết kế; log, biên bản, kết quả và xác nhận mới cho thấy hoạt động đã diễn ra.

**Đánh giá đạt khi thiếu dữ liệu.** Thiếu bằng chứng phải được ghi nhận và giao người xử lý; không được tự suy luận rằng kiểm soát đã hoạt động.

**Đếm số kiểm soát thay vì đánh giá rủi ro.** Nhiều kiểm soát có thể đã hoàn thành nhưng một rủi ro trọng yếu vẫn còn. Cần ưu tiên theo tác động và khả năng xảy ra.

**Để ngoại lệ không có hạn.** Ngoại lệ cần được rà soát và kết thúc khi điều kiện chấp nhận không còn phù hợp.

**Không cập nhật khi có thay đổi.** Nghĩa vụ, hợp đồng, dịch vụ và dữ liệu có thể thay đổi. Danh mục cũ có thể không còn phản ánh hoạt động thực tế.

**Chuẩn bị kiểm toán vào phút cuối.** Bằng chứng phải được tạo và lưu trong lúc kiểm soát vận hành, không nên dựng lại sau khi kỳ đánh giá đã qua.

## 20. Checklist xây dựng chương trình tuân thủ

### Quản trị và phạm vi

- [ ] Có nhà tài trợ, program lead và cơ chế điều phối.
- [ ] Phạm vi dịch vụ, hệ thống, dữ liệu, đơn vị và nhà cung cấp được xác định.
- [ ] Có tiêu chí đưa vào hoặc loại khỏi phạm vi và người xác nhận.
- [ ] Vai trò thực hiện, sở hữu, kiểm tra và phê duyệt được phân công.

### Nghĩa vụ và kiểm soát

- [ ] Nguồn nghĩa vụ được xác minh và ghi nhận tính chất.
- [ ] Nghĩa vụ có mã, phạm vi, chủ sở hữu và lịch rà soát.
- [ ] Nghĩa vụ được ánh xạ đến kiểm soát và bằng chứng.
- [ ] Kiểm soát có mục tiêu, tần suất, tiêu chí đạt và người vận hành.
- [ ] Khoảng trống được phân loại theo định nghĩa thống nhất.

### Rủi ro và khắc phục

- [ ] Khoảng trống được chuyển thành kịch bản rủi ro cụ thể.
- [ ] Likelihood, impact, appetite và tolerance được xem xét.
- [ ] Kế hoạch khắc phục có chủ sở hữu, thời hạn và tiêu chí hoàn thành.
- [ ] Ngoại lệ có phê duyệt, kiểm soát bù trừ và ngày hết hạn.
- [ ] Rủi ro còn lại được báo cáo đúng cấp.

### Bằng chứng và assurance

- [ ] Bằng chứng có nguồn, thời điểm, phạm vi và người xác nhận.
- [ ] Kho lưu trữ có phân quyền, phiên bản và thời hạn lưu.
- [ ] Kiểm soát được kiểm tra hiệu lực theo phương pháp phù hợp.
- [ ] Phát hiện kiểm toán có phân tích nguyên nhân và kế hoạch khắc phục.

### Báo cáo và cải tiến

- [ ] KPI/KRI có định nghĩa, nguồn, tần suất và ngưỡng hành động.
- [ ] Báo cáo nêu xu hướng, khoảng trống trọng yếu và quyết định cần có.
- [ ] Có cơ chế cập nhật nghĩa vụ và phạm vi khi có thay đổi.
- [ ] Chương trình được rà soát định kỳ và cải tiến theo kết quả.

## 21. Câu hỏi thảo luận và vận dụng

1. Vì sao An Tín cần xác định phạm vi dịch vụ và dữ liệu trước khi lập danh mục kiểm soát?
2. Một nghĩa vụ hợp đồng và một yêu cầu trong tiêu chuẩn tự nguyện khác nhau thế nào về nguồn và cách quản lý?
3. Khi nào một kiểm soát nên được ghi là “chưa đủ bằng chứng” thay vì “đạt một phần”?
4. Vì sao chính sách MFA không đủ để chứng minh tài khoản đặc quyền đang được bảo vệ?
5. Nếu nhà cung cấp chưa xác nhận đầu mối thông báo sự cố, công ty nên đánh giá và xử lý rủi ro ra sao?
6. Ai có thẩm quyền chấp nhận ngoại lệ cho tài khoản khẩn cấp và hồ sơ cần có những gì?
7. Chỉ số độ bao phủ bằng chứng 84% có thể và không thể cho biết điều gì?
8. Nếu một hành động khắc phục quá hạn vì phụ thuộc kỹ thuật, cần cập nhật những thông tin nào cho ủy ban rủi ro?
9. Làm thế nào để bảo đảm kiểm toán độc lập mà không chuyển trách nhiệm vận hành kiểm soát cho kiểm toán nội bộ?
10. Những sự kiện nào cần kích hoạt rà soát lại danh mục nghĩa vụ và phạm vi chương trình?

## 22. Kết luận của tình huống

Chương trình tuân thủ có hiệu quả khi nghĩa vụ được xác định chính xác, phạm vi áp dụng rõ, kiểm soát được giao cho chủ sở hữu, bằng chứng phản ánh hoạt động thực tế và khoảng trống được xử lý theo mức rủi ro. Một chương trình chỉ có danh sách chính sách hoặc bộ tài liệu phục vụ kiểm toán sẽ không giúp lãnh đạo biết rủi ro nào còn tồn tại.

Case study An Tín cho thấy chuỗi công việc cần duy trì: xác định nghĩa vụ, ánh xạ phạm vi, thiết kế và vận hành kiểm soát, lưu bằng chứng, kiểm tra hiệu lực, đánh giá rủi ro, khắc phục hoặc chấp nhận có thẩm quyền, rồi báo cáo và cập nhật khi có thay đổi. Khi chuỗi này hoạt động liên tục, tuân thủ trở thành một phần của quản trị rủi ro và hoạt động kinh doanh, hỗ trợ tổ chức bảo vệ dữ liệu, duy trì dịch vụ và chứng minh trách nhiệm giải trình.
