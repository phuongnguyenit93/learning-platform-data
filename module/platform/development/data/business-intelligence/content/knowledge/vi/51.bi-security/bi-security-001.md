# Phân loại dữ liệu nhạy cảm và xác định yêu cầu bảo vệ

Một dashboard có thể chỉ hiển thị vài con số, nhưng phía sau nó là dữ liệu khách hàng, giao dịch, lương, hợp đồng hoặc hoạt động nội bộ. Nếu tất cả dữ liệu được chia sẻ cùng một cách, tổ chức có thể vô tình để lộ thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu vận hành quan trọng. Ngược lại, nếu mọi thứ đều bị xếp vào mức cao nhất, người cần dữ liệu để làm việc sẽ khó tiếp cận và chi phí quản trị tăng lên.

Phân loại dữ liệu giúp xác định mức độ nhạy cảm và yêu cầu bảo vệ tương ứng. Trong BI, việc phân loại phải đi xuyên suốt từ bảng nguồn, cột dữ liệu, semantic model, dashboard, file Excel cho tới bản xuất và lịch gửi báo cáo. Một trường dữ liệu không trở nên an toàn chỉ vì nó được đặt trong một workspace riêng hoặc ẩn khỏi biểu đồ.

Bài học thuộc chương **Bảo mật** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn nhận diện dữ liệu nhạy cảm, gán cấp phân loại, đánh giá tác động khi lộ hoặc bị sửa sai, và chuyển cấp phân loại thành yêu cầu bảo vệ cụ thể trong quy trình xây dựng, sử dụng và phân phối báo cáo.

Sau khi hoàn thành, người học có thể:

1. Giải thích mục tiêu và nguyên tắc phân loại dữ liệu.
2. Phân biệt độ nhạy cảm với mức độ quan trọng về tính toàn vẹn và tính sẵn sàng.
3. Nhận diện thông tin định danh, dữ liệu cá nhân, dữ liệu nhạy cảm và bí mật kinh doanh.
4. Áp dụng một hệ thống phân loại nhiều cấp cho trường, bản ghi, bảng và báo cáo.
5. Đánh giá rủi ro từ việc lộ dữ liệu, sửa sai dữ liệu hoặc mất khả năng truy cập.
6. Xác định quyền truy cập, mã hóa, masking, logging, export và retention theo từng cấp.
7. Bảo vệ dữ liệu trong semantic model, dashboard, file tải xuống và môi trường phát triển.
8. Lập hồ sơ phân loại và checklist nghiệm thu bảo mật cho một tài sản BI.

## 1. Vì sao cần phân loại dữ liệu?

### 1.1. Phân loại là cơ sở để chọn biện pháp bảo vệ

Không phải dữ liệu nào cũng cần cùng một mức kiểm soát. Tên sản phẩm đã công bố có thể được chia sẻ rộng rãi; doanh thu theo khách hàng có thể chỉ dành cho nhóm kinh doanh; bảng lương cá nhân cần giới hạn chặt chẽ; thông tin đăng nhập hoặc khóa bí mật cần được bảo vệ đặc biệt.

Phân loại tạo ra một cách thống nhất để trả lời:

- Ai được xem dữ liệu?
- Ai được sửa, tải xuống hoặc chia sẻ dữ liệu?
- Dữ liệu được lưu ở đâu?
- Có cần mã hóa, masking hoặc giới hạn theo dòng/cột không?
- Có được dùng trong môi trường phát triển hoặc dữ liệu thử nghiệm không?
- Lưu trong bao lâu và xử lý thế nào khi hết mục đích sử dụng?

Nếu không có phân loại, mỗi nhóm có thể tự quyết định cách chia sẻ và lưu trữ. Khi đó, cùng một dữ liệu có thể được một phòng ban coi là nội bộ nhưng phòng ban khác gửi ra ngoài mà không có đánh giá.

### 1.2. Phân loại áp dụng cho cả dữ liệu và sản phẩm BI

Các đối tượng cần được xem xét gồm:

- Bảng nguồn, file trích xuất và bản sao dữ liệu.
- Cột hoặc trường có thông tin nhạy cảm.
- Bản ghi của cá nhân, khách hàng, nhân viên hoặc đối tác.
- Data warehouse, data mart và semantic model.
- Dashboard, report, Explore và workbook.
- Bản tải xuống CSV/XLSX/PDF, ảnh chụp và bản gửi qua email.
- Log, cache, bản backup và môi trường kiểm thử có chứa dữ liệu thật.

Một dashboard tổng hợp vẫn cần đánh giá. Dữ liệu tổng hợp có thể tiết lộ thông tin cá nhân hoặc bí mật kinh doanh nếu nhóm quá nhỏ, có thể suy ngược hoặc được kết hợp với nguồn khác.

### 1.3. Phân loại không phải là nhãn trang trí

Nhãn Public, Internal, Confidential hoặc Restricted chỉ có ý nghĩa khi gắn với các quy tắc thực thi. Ví dụ, nếu một file có nhãn Confidential nhưng bất kỳ ai có link đều tải được, nhãn đó không bảo vệ dữ liệu.

Mỗi cấp cần ánh xạ tới:

- Đối tượng được phép truy cập.
- Mục đích sử dụng hợp lệ.
- Nơi lưu trữ được chấp thuận.
- Cách truyền và chia sẻ.
- Quy tắc export và in ấn.
- Yêu cầu ghi log và rà soát.
- Thời hạn lưu và cách xóa.

## 2. Phân biệt bảo mật, toàn vẹn và sẵn sàng

### 2.1. Bộ ba CIA

Khi đánh giá tác động, thường xem ba thuộc tính:

| Thuộc tính | Câu hỏi | Ví dụ trong BI |
|---|---|---|
| Confidentiality — Tính bảo mật | Người không được phép có thể xem dữ liệu không? | Lộ bảng lương hoặc doanh thu theo khách hàng |
| Integrity — Tính toàn vẹn | Dữ liệu có thể bị sửa, xóa hoặc tính sai không? | Thay đổi doanh thu làm sai quyết định ngân sách |
| Availability — Tính sẵn sàng | Người có quyền có thể truy cập khi cần không? | Dashboard điều hành ngừng hoạt động trong kỳ chốt |

Phân loại nhạy cảm thường tập trung vào hậu quả khi dữ liệu bị tiết lộ. Tuy nhiên, yêu cầu bảo vệ đầy đủ phải xét cả ba thuộc tính. Một báo cáo công khai có thể có mức nhạy cảm thấp nhưng vẫn cần tính toàn vẹn cao nếu được dùng để công bố kết quả chính thức.

### 2.2. Hai trục có thể khác nhau

Ví dụ:

- Danh mục sản phẩm đã công bố: Confidentiality thấp, Integrity trung bình hoặc cao.
- Bảng lương cá nhân: Confidentiality cao, Integrity cao.
- Dashboard theo dõi tình trạng vận hành: Confidentiality có thể Internal, Availability cao.
- Bảng dữ liệu thử nghiệm tổng hợp: có thể ít nhạy cảm, nhưng nếu dùng để kiểm thử pipeline sản xuất thì Integrity vẫn cần kiểm soát.

Không gộp mọi yêu cầu vào một nhãn duy nhất. Có thể dùng nhãn phân loại để xác định độ nhạy cảm và thêm thuộc tính criticality/SLA cho tính toàn vẹn, sẵn sàng.

### 2.3. Đánh giá hậu quả, không chỉ nhìn tên cột

Tên cột amount không nói lên mức nhạy cảm. Đó có thể là giá niêm yết công khai, doanh thu tổng hợp, giá mua nội bộ hoặc số tiền lương. Phải hiểu ngữ cảnh nghiệp vụ, người liên quan, khả năng kết hợp và hậu quả khi lộ.

## 3. Nhận diện các loại dữ liệu cần chú ý

### 3.1. Thông tin định danh trực tiếp

Có thể nhận diện một cá nhân hoặc tổ chức ngay từ trường dữ liệu, ví dụ:

- Họ tên đầy đủ.
- Số điện thoại, email cá nhân.
- Địa chỉ nhà.
- Mã định danh do tổ chức hoặc cơ quan cấp.
- Số tài khoản hoặc thông tin thanh toán.
- Mã nhân viên gắn trực tiếp với hồ sơ nhân sự.

Một mã nội bộ vẫn có thể là dữ liệu định danh nếu tổ chức có bảng ánh xạ tới cá nhân.

### 3.2. Thông tin định danh gián tiếp

Một trường riêng lẻ có thể không xác định được cá nhân, nhưng kết hợp nhiều trường có thể nhận diện:

- Ngày sinh và giới tính.
- Mã bưu chính hoặc khu vực cư trú nhỏ.
- Chức danh và đơn vị.
- Thời điểm giao dịch rất cụ thể.
- Tổ hợp sản phẩm, vị trí và thời gian hiếm gặp.

Các trường này thường được gọi là quasi-identifiers. Khi kết hợp với nguồn khác, chúng có thể làm lộ danh tính hoặc hành vi của một người.

### 3.3. Dữ liệu cá nhân và dữ liệu nhạy cảm

Tùy quy định pháp luật áp dụng và chính sách tổ chức, dữ liệu cá nhân có thể bao gồm thông tin nhận diện trực tiếp hoặc gián tiếp. Một số nhóm dữ liệu có thể cần bảo vệ nghiêm ngặt hơn, ví dụ thông tin sức khỏe, sinh trắc học, tài chính cá nhân, vị trí chi tiết hoặc các thuộc tính riêng tư khác.

Không tự kết luận một dữ liệu có được phép thu thập, xử lý hoặc chia sẻ chỉ dựa vào cấp phân loại nội bộ. Cần phối hợp với bộ phận pháp chế, privacy hoặc compliance để xác định căn cứ xử lý, mục đích, thời hạn và quyền của chủ thể dữ liệu theo quy định hiện hành.

### 3.4. Bí mật kinh doanh và thông tin tổ chức

Trong BI, các loại thông tin sau có thể gây thiệt hại cạnh tranh hoặc tài chính nếu bị lộ:

- Doanh thu, lợi nhuận và biên lợi nhuận chưa công bố.
- Giá mua, chiết khấu và điều khoản hợp đồng.
- Danh sách khách hàng và giá trị vòng đời khách hàng.
- Dự báo bán hàng, pipeline và kế hoạch kinh doanh.
- Chiến lược giá, kế hoạch ra mắt sản phẩm.
- Hiệu suất cá nhân, bảng lương và quyết định nhân sự.
- Sản lượng, tồn kho, năng lực và điểm yếu vận hành.

### 3.5. Bí mật xác thực và thông tin kỹ thuật

Các dữ liệu như mật khẩu, API key, access token, private key, connection string có thông tin xác thực hoặc secret phải được quản lý trong kho bí mật phù hợp. Không đưa chúng vào dashboard, workbook, metadata catalog, log hoặc file xuất.

Thông tin hạ tầng, sơ đồ hệ thống, địa chỉ dịch vụ nội bộ và cấu hình bảo mật cũng có thể cần hạn chế chia sẻ tùy mức độ rủi ro.

## 4. Hệ thống phân loại dữ liệu nhiều cấp

Một tổ chức có thể dùng bốn cấp cơ bản dưới đây. Tên gọi và yêu cầu cụ thể cần được phê duyệt trong chính sách nội bộ.

### 4.1. Public — Công khai

Dữ liệu đã được tổ chức cho phép công bố cho công chúng.

Ví dụ:

- Báo cáo thường niên đã công bố.
- Danh mục sản phẩm và giá niêm yết công khai.
- Chỉ số tổng hợp đã được duyệt để đăng trên website.
- Tài liệu hướng dẫn không chứa thông tin nội bộ.

Yêu cầu điển hình:

- Có người hoặc quy trình phê duyệt công bố.
- Kiểm tra tính chính xác và bản quyền trước phát hành.
- Không kèm dữ liệu ẩn, metadata hoặc sheet phụ chưa được duyệt.
- Duy trì phiên bản chính thức và ngày công bố.

Public không có nghĩa là có thể sửa tùy ý. Tính toàn vẹn và tính xác thực vẫn quan trọng.

### 4.2. Internal — Nội bộ

Dữ liệu chỉ dành cho nhân viên hoặc nhóm được tổ chức cho phép sử dụng trong công việc.

Ví dụ:

- Dashboard vận hành tổng hợp.
- Báo cáo tiến độ dự án nội bộ.
- Chỉ số hiệu suất cấp phòng ban không chứa thông tin cá nhân nhạy cảm.
- Tài liệu quy trình chưa công bố ra bên ngoài.

Yêu cầu điển hình:

- Chỉ chia sẻ qua workspace, drive hoặc nền tảng được tổ chức phê duyệt.
- Xác thực tài khoản tổ chức.
- Không chia sẻ công khai hoặc chuyển tới tài khoản cá nhân nếu chưa được phép.
- Rà soát thành viên và link chia sẻ.
- Kiểm soát export theo nhu cầu công việc.

### 4.3. Confidential — Mật

Dữ liệu có thể gây thiệt hại đáng kể cho cá nhân hoặc tổ chức nếu bị tiết lộ trái phép.

Ví dụ:

- Doanh thu và lợi nhuận chưa công bố.
- Giá vốn, chính sách chiết khấu hoặc hợp đồng.
- Danh sách khách hàng có thông tin liên hệ.
- Báo cáo hiệu suất cá nhân.
- Kế hoạch kinh doanh và dự báo chưa công bố.
- Dữ liệu giao dịch có thể liên kết tới khách hàng.

Yêu cầu điển hình:

- Chỉ cấp cho nhóm có nhu cầu nghiệp vụ được xác nhận.
- Dùng group/role và least privilege.
- Bật MFA theo chính sách nền tảng.
- Mã hóa khi truyền và lưu theo tiêu chuẩn tổ chức.
- Rà soát quyền định kỳ và ghi log truy cập.
- Hạn chế export, download, in và chia sẻ bên ngoài.
- Mask hoặc giảm chi tiết khi người dùng không cần dữ liệu đầy đủ.

### 4.4. Restricted — Hạn chế đặc biệt

Dữ liệu có hậu quả nghiêm trọng nếu bị tiết lộ, thay đổi hoặc sử dụng sai; chỉ một số vai trò được chỉ định mới có quyền truy cập.

Ví dụ có thể gồm:

- Thông tin xác thực, secret hoặc khóa mã hóa.
- Hồ sơ nhân sự hoặc dữ liệu cá nhân nhạy cảm.
- Dữ liệu tài chính cá nhân có mức chi tiết cao.
- Hồ sơ điều tra, sự cố hoặc nội dung pháp lý nhạy cảm.
- Dữ liệu khách hàng/đối tác bị giới hạn theo hợp đồng hoặc yêu cầu đặc biệt.

Yêu cầu điển hình:

- Phê duyệt rõ ràng theo từng nhóm hoặc mục đích truy cập.
- Giới hạn số người và thời gian cấp quyền khi phù hợp.
- Mã hóa và quản lý khóa theo chính sách bảo mật.
- Masking/tokenization hoặc truy cập qua môi trường kiểm soát.
- Logging và monitoring tăng cường.
- Hạn chế hoặc cấm export/download cục bộ.
- Có quy trình xử lý sự cố và rà soát truy cập riêng.
- Không dùng dữ liệu thật trong môi trường phát triển nếu chưa có phê duyệt và biện pháp bảo vệ phù hợp.

Restricted không phải nhãn thay thế cho đánh giá pháp lý. Một loại dữ liệu có thể có nghĩa vụ xử lý riêng theo luật hoặc hợp đồng dù tên cấp nội bộ khác nhau.

### 4.5. Bảng tóm tắt cấp phân loại

| Cấp | Đối tượng truy cập | Chia sẻ bên ngoài | Kiểm soát chính |
|---|---|---|---|
| Public | Công chúng sau phê duyệt | Được phép theo phạm vi công bố | Review, accuracy, version |
| Internal | Nhân viên/nhóm được phép | Không, trừ khi được duyệt | SSO, group access, approved storage |
| Confidential | Nhóm có nhu cầu nghiệp vụ | Chỉ phê duyệt cụ thể | Least privilege, encryption, audit, export control |
| Restricted | Vai trò được chỉ định | Mặc định không; ngoại lệ phải phê duyệt | Strong authentication, limited access, masking, enhanced monitoring |

## 5. Phân loại ở cấp trường, bản ghi, bảng và báo cáo

### 5.1. Cấp trường dữ liệu

Mỗi cột có thể có mức nhạy cảm khác nhau. Ví dụ bảng nhân sự:

| Trường | Ví dụ | Phân loại gợi ý | Lý do |
|---|---|---|---|
| Employee ID | E1024 | Confidential | Có thể ánh xạ tới hồ sơ cá nhân |
| Full Name | Nguyễn A | Confidential | Định danh trực tiếp |
| Department | Finance | Internal | Thông tin tổ chức |
| Job Grade | G7 | Confidential | Có thể tiết lộ thông tin nhân sự |
| Salary | 45.000.000 | Restricted | Thông tin lương cá nhân |
| Hire Month | 2024-03 | Internal/Confidential | Phụ thuộc khả năng kết hợp |
| Headcount by Department | 25 | Internal | Tổng hợp, cần xem quy mô nhóm |

Đây là ví dụ gợi ý; tổ chức phải áp dụng chính sách và quy định thực tế.

### 5.2. Cấp bản ghi

Một bảng có thể chứa các bản ghi với mức nhạy cảm khác nhau. Ví dụ một bảng ticket hỗ trợ có ticket thông thường và ticket chứa thông tin tài chính hoặc sức khỏe.

Có thể phân loại ở cấp bản ghi hoặc tạo các view/tập dữ liệu tách biệt. Nếu hệ thống chỉ hỗ trợ nhãn ở cấp bảng, hãy gán theo mức cao nhất trong tập dữ liệu hoặc thiết kế lại để tách vùng dữ liệu nhạy cảm.

### 5.3. Cấp bảng hoặc dataset

Khi một bảng chứa nhiều trường, cấp của bảng phải phản ánh nội dung nhạy cảm nhất có thể truy cập trong bảng, trừ khi có cơ chế kiểm soát cấp trường đáng tin cậy và đã được kiểm chứng.

Ví dụ bảng Customer chứa tên, email, số điện thoại và giá trị mua hàng. Nếu email/số điện thoại là Confidential, không gắn toàn bảng là Internal chỉ vì phần lớn cột còn lại ít nhạy cảm.

### 5.4. Cấp báo cáo và dashboard

Nhãn của report phải xét:

- Các field mà report sử dụng.
- Mức chi tiết có thể drill down.
- Filter và parameter cho phép người xem mở rộng phạm vi.
- Nội dung ẩn, tooltip và dữ liệu trong biểu đồ.
- Export, download hoặc underlying data.
- Kết quả tổng hợp có thể suy ngược tới cá nhân hay không.

Nếu một dashboard chứa cả KPI nội bộ và bảng chi tiết lương Restricted, toàn bộ dashboard có thể cần mức Restricted hoặc phải tách thành hai tài sản với audience riêng.

### 5.5. Nguyên tắc lấy cấp cao nhất

Khi kết hợp nhiều nguồn, cấp dữ liệu đầu ra ít nhất phải phản ánh mức nhạy cảm cao nhất của thành phần còn có thể suy ra hoặc truy cập được.

Không tự động hạ cấp dữ liệu vì đã:

- Bỏ tên nhưng còn mã có thể ánh xạ.
- Tổng hợp theo nhóm nhỏ.
- Ẩn cột khỏi visual.
- Chuyển sang PDF hoặc ảnh.
- Đưa dữ liệu vào một semantic model khác.

Chỉ xem xét hạ cấp khi đã đánh giá khả năng tái nhận diện, nội dung còn lại, mục đích sử dụng và được người có thẩm quyền phê duyệt.

## 6. Đánh giá tác động và rủi ro

### 6.1. Các câu hỏi đánh giá

Khi phân loại, đánh giá hậu quả nếu dữ liệu:

1. Bị xem bởi người không có quyền.
2. Bị sửa hoặc xóa ngoài ý muốn.
3. Không thể truy cập trong thời điểm cần ra quyết định.
4. Bị kết hợp với nguồn khác để suy ra thông tin.
5. Bị tải xuống và lưu ngoài hệ thống kiểm soát.
6. Bị lưu lâu hơn mục đích hoặc thời hạn được phép.

Xem xét ảnh hưởng đến cá nhân, khách hàng, đối tác, tài chính, cạnh tranh, hoạt động và uy tín tổ chức.

### 6.2. Ma trận tác động tham khảo

| Mức tác động | Bảo mật | Toàn vẹn | Sẵn sàng |
|---|---|---|---|
| Thấp | Tiết lộ ít ảnh hưởng, dữ liệu đã công bố hoặc ít nhạy cảm | Sai lệch dễ phát hiện, ít ảnh hưởng | Gián đoạn ngắn, có cách thay thế |
| Trung bình | Lộ thông tin nội bộ hoặc dữ liệu nhóm nhỏ | Sai KPI của một nhóm/quy trình | Ảnh hưởng một bộ phận hoặc một kỳ |
| Cao | Lộ dữ liệu cá nhân, khách hàng hoặc bí mật kinh doanh | Sai số liệu ảnh hưởng quyết định tài chính/vận hành | Gián đoạn báo cáo trọng yếu |
| Nghiêm trọng | Lộ dữ liệu Restricted, gây hậu quả lớn hoặc nghĩa vụ xử lý đặc biệt | Sửa sai dữ liệu trọng yếu hoặc làm sai báo cáo chính thức | Mất hệ thống báo cáo quan trọng trong thời gian không chấp nhận được |

Ma trận chỉ là hướng dẫn. Tổ chức cần định nghĩa ngưỡng, tiêu chí và người phê duyệt phù hợp với hoạt động của mình.

### 6.3. Khả năng kết hợp làm tăng rủi ro

Một báo cáo chỉ hiển thị số nhân viên theo phòng ban có thể ít nhạy cảm khi mỗi phòng có hàng trăm người. Nhưng nếu filter cho phép chọn một nhóm chỉ có một người, người xem có thể suy ra thông tin của cá nhân đó.

Các yếu tố làm tăng rủi ro:

- Nhóm có số lượng rất nhỏ.
- Nhiều filter cho phép tách nhóm liên tiếp.
- Có thể so sánh hai báo cáo chỉ khác một cá nhân.
- Có dữ liệu phụ trợ công khai hoặc người xem đã biết một phần thông tin.
- Có thể drill down tới bản ghi chi tiết.

Cần xem xét suppression ngưỡng nhỏ, gộp nhóm, giới hạn filter hoặc kiểm soát truy vấn theo chính sách. Một ngưỡng cụ thể phải do tổ chức xác định theo rủi ro; không có một con số dùng đúng cho mọi trường hợp.

## 7. Quy trình phân loại dữ liệu

### 7.1. Bước 1 — Lập danh mục tài sản

Ghi nhận:

- Tên dataset, bảng, file hoặc report.
- Hệ thống nguồn và nơi lưu.
- Owner và Steward.
- Mục đích sử dụng.
- Nhóm người dùng.
- Các trường và loại dữ liệu có trong tài sản.
- Các tài sản hạ nguồn phụ thuộc.

Không chỉ lập danh sách dashboard. Cần truy ngược tới semantic model, data source và bảng nguồn.

### 7.2. Bước 2 — Xác định loại dữ liệu

Kiểm tra:

- Có thông tin định danh trực tiếp không?
- Có thông tin định danh gián tiếp không?
- Có dữ liệu cá nhân hoặc nhóm nhạy cảm không?
- Có bí mật kinh doanh, tài chính hoặc hợp đồng không?
- Có credential, token hoặc secret không?
- Có dữ liệu được nhận từ bên thứ ba với giới hạn sử dụng không?

Nếu chưa rõ, không tự gán mức thấp. Đánh dấu cần đánh giá và tham vấn Data Owner, Privacy, Legal hoặc Security.

### 7.3. Bước 3 — Xác định hậu quả

Đánh giá ảnh hưởng khi bị lộ, sửa sai, mất hoặc dùng sai mục đích. Xem xét cả cá nhân và tổ chức, nghĩa vụ hợp đồng, quy định áp dụng và khả năng tái nhận diện.

### 7.4. Bước 4 — Gán cấp và ghi lý do

Gán nhãn theo chính sách, ghi rõ:

- Cấp phân loại.
- Căn cứ và ví dụ dữ liệu.
- Mục đích được phép.
- Audience.
- Người phê duyệt.
- Ngày phân loại và ngày rà soát tiếp theo.

Nếu một tập dữ liệu có nhiều loại trường, ghi nhãn cấp bảng theo quy tắc tổ chức và duy trì nhãn trường khi nền tảng hỗ trợ.

### 7.5. Bước 5 — Ánh xạ sang kiểm soát

Không dừng ở nhãn. Chuyển cấp phân loại thành yêu cầu cụ thể cho:

- Xác thực và phân quyền.
- Lưu trữ và mã hóa.
- Mạng và truyền dữ liệu.
- Row-level/column-level security.
- Masking và pseudonymization.
- Export và chia sẻ.
- Logging và monitoring.
- Retention và deletion.
- Môi trường phát triển và thử nghiệm.

### 7.6. Bước 6 — Rà soát khi thay đổi

Phân loại lại khi:

- Thêm trường hoặc nguồn mới.
- Kết hợp dữ liệu làm tăng khả năng nhận diện.
- Report mở rộng audience.
- Dữ liệu chuyển từ nội bộ sang công bố.
- Mục đích sử dụng hoặc hợp đồng thay đổi.
- Chính sách hoặc quy định có thay đổi.
- Có sự cố hoặc phát hiện rủi ro mới.

## 8. Ma trận yêu cầu bảo vệ theo cấp

Bảng sau là baseline tham khảo. Chính sách của tổ chức, hợp đồng và quy định pháp luật có thể yêu cầu mức chặt hơn.

| Kiểm soát | Public | Internal | Confidential | Restricted |
|---|---|---|---|---|
| Xác thực | Theo kênh công bố | Tài khoản tổ chức | Tài khoản tổ chức, MFA theo chính sách | MFA mạnh và kiểm soát bổ sung |
| Quyền truy cập | Công khai sau duyệt | Nhóm nội bộ | Need-to-know, least privilege | Danh sách vai trò/người được phê duyệt |
| Lưu trữ | Kênh công bố chuẩn | Nền tảng tổ chức | Kho được phê duyệt, kiểm soát chia sẻ | Kho chuyên biệt/được phê duyệt |
| Mã hóa khi truyền | Theo tiêu chuẩn nền tảng | TLS/biện pháp tổ chức | Bắt buộc theo chuẩn tổ chức | Bắt buộc, quản lý khóa tăng cường |
| Mã hóa khi lưu | Theo nền tảng/chính sách | Theo baseline | Bắt buộc theo chuẩn tổ chức | Bắt buộc và kiểm soát khóa chặt |
| Row/column security | Không thường cần | Theo nhu cầu | Khi có dữ liệu theo đối tượng | Bắt buộc nếu phạm vi truy cập khác nhau |
| Masking | Không thường cần | Khi phù hợp | Thường áp dụng với trường định danh | Ưu tiên masking/tokenization |
| Export/download | Theo chính sách công bố | Theo vai trò | Hạn chế, ghi nhận hoặc phê duyệt | Mặc định hạn chế/cấm, ngoại lệ có kiểm soát |
| Audit log | Log phát hành | Log truy cập/quản trị phù hợp | Ghi log và rà soát | Monitoring tăng cường, cảnh báo |
| Chia sẻ ngoài | Theo nội dung đã duyệt | Phải phê duyệt | Phê duyệt cụ thể và giới hạn | Mặc định không; cần phê duyệt đặc biệt |
| Retention/deletion | Theo lịch công bố | Theo lịch tổ chức | Theo mục đích và chính sách | Theo lịch nghiêm ngặt và quy trình xác nhận |

Không nên hiểu bảng là yêu cầu kỹ thuật cố định cho mọi sản phẩm. Xác minh khả năng của connector, BI platform, database và tenant trước khi áp dụng.

## 9. Kiểm soát truy cập trong hệ thống BI

### 9.1. RBAC và ABAC

RBAC (Role-Based Access Control) cấp quyền theo vai trò, ví dụ:

- Executive Viewer.
- Sales Manager.
- Finance Analyst.
- BI Developer.
- Data Steward.
- Security Administrator.

ABAC (Attribute-Based Access Control) dùng thuộc tính như khu vực, đơn vị, loại dữ liệu, mục đích hoặc thời gian để quyết định quyền.

Một hệ thống có thể kết hợp cả hai: người dùng có vai trò Sales Manager và thuộc tính Region = North chỉ được xem các bản ghi North.

### 9.2. Least privilege và need-to-know

Chỉ cấp quyền tối thiểu cần thiết và chỉ cho người có nhu cầu công việc hợp lệ. Một người có quyền xem dashboard không nhất thiết cần quyền tải dữ liệu chi tiết hoặc mở semantic model.

Tách quyền:

- Xem report.
- Chỉnh sửa report.
- Build hoặc tạo nội dung từ semantic model.
- Xem underlying data.
- Export dữ liệu.
- Quản trị workspace và quyền.
- Truy cập trực tiếp database.

Không cấp tất cả quyền này cùng lúc chỉ để người dùng “đỡ gặp lỗi”.

### 9.3. Row-level security

RLS giới hạn các dòng dữ liệu mà người dùng được phép truy cập. Ví dụ, Sales Manager North chỉ được xem dòng có RegionKey tương ứng với North.

RLS cần được thực thi trong semantic model, data source hoặc database ở tầng có thể kiểm soát truy cập. Cấu hình phải gắn với danh tính đã xác thực và được kiểm thử bằng tài khoản đại diện.

Filter đặt trên dashboard chỉ thay đổi truy vấn hoặc cách hiển thị. Nếu người xem có thể xóa hoặc đổi filter, filter đó không phải biện pháp bảo mật.

### 9.4. Object/column-level security

OLS hoặc column-level security giới hạn việc người dùng nhìn thấy một bảng, field hoặc cột nhất định. Ví dụ, nhóm quản lý có thể xem tổng chi phí nhân sự nhưng không được xem Salary theo từng cá nhân.

Ẩn field trong danh sách chọn không nhất thiết là kiểm soát truy cập. Phải xác minh nền tảng ngăn được cả query trực tiếp, export và các đường truy cập khác.

### 9.5. Tách nhiệm vụ

Không để một người tự tạo, tự duyệt và tự cấp quyền cho tài sản Restricted mà không có kiểm soát bổ sung. Với dữ liệu nhạy cảm, nên tách trách nhiệm giữa:

- Data Owner phê duyệt mục đích và audience.
- BI Developer triển khai model/report.
- Security/Platform Admin cấu hình kiểm soát.
- Reviewer kiểm tra và xác nhận trước phát hành.

Nhóm nhỏ có thể kiêm nhiệm, nhưng cần cơ chế review độc lập cho thay đổi rủi ro cao.

## 10. Giảm nhạy cảm bằng kỹ thuật dữ liệu

### 10.1. Data minimization

Chỉ đưa vào report và model các trường thực sự cần cho câu hỏi nghiệp vụ. Nếu người xem chỉ cần doanh thu theo tháng và khu vực, không cần đưa email, số điện thoại hoặc địa chỉ khách hàng vào dataset phục vụ dashboard.

Giảm dữ liệu ngay từ nguồn hoặc semantic model sẽ giảm bề mặt rủi ro ở các tầng sau.

### 10.2. Masking

Masking che một phần giá trị, ví dụ hiển thị ***-***-1234 thay cho toàn bộ số điện thoại. Masking phù hợp khi người dùng cần nhận biết một phần dữ liệu nhưng không cần giá trị đầy đủ.

Masking phải được áp dụng ở tầng kiểm soát phù hợp. Che bằng công thức hoặc text trong một visual không bảo vệ dữ liệu nếu người dùng vẫn có thể truy cập underlying data.

### 10.3. Pseudonymization và tokenization

Pseudonymization thay thông tin trực tiếp bằng mã giả, nhưng vẫn có thể khôi phục danh tính thông qua bảng ánh xạ được giữ riêng. Tokenization thay giá trị nhạy cảm bằng token và lưu mapping trong hệ thống được kiểm soát.

Hai kỹ thuật này giảm việc hiển thị định danh trực tiếp, nhưng dữ liệu vẫn có thể là dữ liệu cá nhân nếu còn khả năng liên kết trở lại. Bảng mapping phải được bảo vệ ở mức phù hợp, thường cao hơn dữ liệu đã thay mã.

### 10.4. Anonymization

Anonymization hướng tới làm cho cá nhân không thể được nhận diện lại bằng các phương tiện hợp lý trong bối cảnh sử dụng. Đây là yêu cầu khó hơn xóa tên hoặc thay ID.

Một tập dữ liệu chỉ được xem là đã ẩn danh khi đã đánh giá cả quasi-identifiers, dữ liệu phụ trợ, nhóm nhỏ và khả năng liên kết. Nếu còn bảng mapping hoặc có thể tái nhận diện, không nên gọi là anonymized.

### 10.5. Aggregation và suppression

Tổng hợp theo nhóm có thể giảm mức chi tiết, nhưng nhóm nhỏ có thể tiết lộ thông tin. Có thể:

- Ẩn nhóm có số quan sát dưới ngưỡng.
- Gộp nhóm nhỏ vào nhóm khác.
- Giảm độ chi tiết thời gian hoặc địa lý.
- Giới hạn số tổ hợp filter.
- Kiểm soát truy vấn chênh lệch giữa các phiên bản báo cáo.

Ngưỡng suppression phải dựa trên đánh giá rủi ro và được phê duyệt. Không dùng một ngưỡng cố định cho mọi loại dữ liệu.

### 10.6. Mã hóa và quản lý secret

Mã hóa khi truyền và khi lưu giúp giảm rủi ro khi dữ liệu bị chặn hoặc truy cập trái phép vào thiết bị lưu trữ. Tuy nhiên, mã hóa không thay thế quyền truy cập, quản lý khóa hoặc bảo vệ endpoint.

Mật khẩu, API key và token phải nằm trong secret manager hoặc cơ chế quản lý bí mật được phê duyệt. Không lưu trong:

- SQL query hoặc notebook được chia sẻ.
- File Excel/Sheets.
- Dashboard description.
- Git repository.
- Log và ảnh chụp màn hình.
- Catalog metadata.

## 11. Bảo vệ dữ liệu qua vòng đời BI

### 11.1. Thu thập và nạp dữ liệu

- Xác định mục đích và nguồn hợp lệ.
- Chỉ thu thập trường cần thiết.
- Gắn classification metadata ngay từ ingestion nếu có thể.
- Bảo vệ file trung gian và landing zone.
- Kiểm soát service account và credentials.
- Ghi nhận nguồn, thời điểm và lineage.

### 11.2. Phát triển và kiểm thử

Không mặc định dữ liệu thật có thể dùng trong Development hoặc UAT.

Ưu tiên:

- Dữ liệu tổng hợp (synthetic data).
- Dữ liệu đã được anonymize phù hợp.
- Bản sao đã masking.
- Tập con đã được phê duyệt và giới hạn truy cập.

Nếu bắt buộc dùng dữ liệu thật, phải có mục đích, phê duyệt, thời hạn, môi trường được bảo vệ và quy trình xóa sau kiểm thử.

### 11.3. Semantic model và dashboard

- Ghi nhãn sensitivity trong metadata.
- Chỉ đưa field cần thiết vào model.
- Cấu hình RLS/OLS hoặc policy tương ứng.
- Kiểm tra drill-through, tooltip, hidden page và underlying data.
- Không nhúng secret vào công thức hoặc connection string.
- Kiểm tra quyền Build, Analyze, Download và Export.

### 11.4. Phân phối và sử dụng

- Chia sẻ qua workspace, group và link được phê duyệt.
- Xác định Owner's credentials hay Viewer's credentials khi connector hỗ trợ.
- Kiểm soát export và scheduled delivery.
- Xác minh người nhận và audience trước khi gửi.
- Tránh gửi file Restricted qua email hoặc link không được quản lý.
- Kiểm tra bản tải xuống và bản cache nếu nền tảng hỗ trợ.

### 11.5. Lưu trữ và xóa

- Xác định thời hạn theo mục đích, hợp đồng và quy định áp dụng.
- Xóa hoặc ẩn danh dữ liệu khi không còn cần, theo quy trình được duyệt.
- Xem xét bản sao trong backup, export, cache và file cá nhân.
- Lưu bằng chứng xóa hoặc archive theo yêu cầu kiểm toán.
- Thu hồi quyền khi người dùng đổi vai trò hoặc rời tổ chức.

Xóa một bảng nguồn không đảm bảo mọi bản xuất hoặc bản sao đã biến mất. Cần kiểm kê các bản sao và nơi dữ liệu đã được phân phối.

## 12. Áp dụng theo nền tảng BI và bảng tính

### 12.1. Power BI

Có thể sử dụng workspace roles, semantic model permissions, Row-Level Security và Object-Level Security tùy kiến trúc và license. Phải kiểm tra quyền ở workspace, app, semantic model, report và nguồn dữ liệu.

Không giả định ẩn visual hoặc ẩn field là OLS. Kiểm thử bằng tài khoản có vai trò thực tế, đặc biệt với quyền Build, export và truy cập underlying data.

### 12.2. Tableau

Quản lý site/project/workbook/view permissions và các chính sách row-level phù hợp. User filters hoặc data policies cần được thiết kế, quản trị và kiểm thử theo danh tính người dùng.

Không dựa vào một filter hiển thị mặc định nếu người dùng có thể mở view khác hoặc truy cập nguồn đã publish với quyền rộng hơn.

### 12.3. Looker

Có thể kết hợp model access, group/role/permission sets, access_filter, access_grant và các cơ chế giới hạn dữ liệu theo người dùng. Xác minh đúng danh tính và thuộc tính người dùng được truyền vào policy.

Một filter trên dashboard không thay thế access_filter hoặc kiểm soát ở database. Kiểm tra cả Explore, Look, dashboard và khả năng truy vấn qua model.

### 12.4. Looker Studio

Phân biệt quyền xem report với quyền truy vấn data source. Kiểm tra Owner's credentials và Viewer's credentials, quyền của chủ sở hữu nguồn, quyền của từng viewer và khả năng truy cập của connector.

Nếu dùng Owner's credentials, người xem có thể nhận dữ liệu theo quyền của chủ sở hữu nguồn. Không dùng filter giao diện để giới hạn dữ liệu nhạy cảm theo người xem.

### 12.5. Excel và Google Sheets

File bảng tính thường dễ bị sao chép, gửi qua email, tải xuống và lưu trên thiết bị cá nhân. Vì vậy:

- Lưu file trong SharePoint/OneDrive/Google Drive được quản lý.
- Hạn chế link chia sẻ công khai.
- Bảo vệ sheet/workbook chỉ là biện pháp hỗ trợ, không thay thế phân quyền file và nguồn.
- Loại bỏ sheet ẩn, cột phụ, comment và metadata không cần trước khi gửi.
- Kiểm tra công thức, query connection và dữ liệu cache.
- Không lưu mật khẩu hoặc token trong cell.
- Quản lý lịch sử phiên bản và quyền tải xuống nếu nền tảng hỗ trợ.

### 12.6. Không coi cùng một tính năng là cùng một mức bảo vệ

Tên tính năng có thể khác nhau giữa phiên bản và nền tảng. Trước khi phát hành, kiểm tra hành vi thực tế của tài khoản Viewer, Editor, Build hoặc Download. Đừng suy ra mức bảo mật chỉ từ tên role hay nhãn hiển thị.

## 13. Xử lý sự cố và vi phạm phân loại

### 13.1. Dấu hiệu cần báo cáo

- Dashboard hoặc file chứa dữ liệu nhạy cảm được chia sẻ sai audience.
- Người dùng nhìn thấy dòng hoặc cột ngoài quyền.
- Link công khai dẫn tới nội dung Confidential/Restricted.
- File tải xuống bị gửi nhầm người.
- Secret xuất hiện trong query, log hoặc workbook.
- Dữ liệu bị sửa, xóa hoặc mất tính toàn vẹn.
- Credentials hoặc token bị lộ.
- Bản sao dữ liệu không được xóa sau khi hết mục đích.

### 13.2. Các bước phản ứng ban đầu

1. Báo ngay theo kênh incident response của tổ chức.
2. Hạn chế tiếp tục truy cập hoặc chia sẻ theo hướng dẫn của Security/Incident Lead.
3. Thu hồi link, quyền hoặc credentials bị ảnh hưởng khi được phép.
4. Bảo toàn log và bằng chứng; không tự xóa dấu vết.
5. Xác định loại dữ liệu, cấp phân loại, người nhận và khoảng thời gian ảnh hưởng.
6. Ghi nhận các bản sao, export và hệ thống hạ nguồn có thể bị tác động.
7. Phối hợp Data Owner, Security, Privacy/Legal và bộ phận liên quan.
8. Chỉ thông báo ra ngoài hoặc cho chủ thể dữ liệu theo quy trình và người có thẩm quyền.

Không tự ý kết luận sự cố đã khép lại chỉ vì link đã bị tắt. Cần xác định phạm vi ảnh hưởng và thực hiện các nghĩa vụ báo cáo theo quy định áp dụng.

### 13.3. Bài học sau sự cố

Sau khi xử lý:

- Xác định nguyên nhân gốc.
- Cập nhật nhãn và ma trận kiểm soát nếu cần.
- Rà soát các report hoặc file có cùng cấu hình.
- Điều chỉnh quyền mặc định và quy trình phê duyệt.
- Kiểm tra hiệu lực biện pháp khắc phục.
- Ghi lại bài học và người chịu trách nhiệm.

## 14. Checklist nghiệm thu phân loại và bảo vệ

### 14.1. Phân loại

- [ ] Đã xác định owner, steward, mục đích và nguồn.
- [ ] Đã nhận diện dữ liệu định danh trực tiếp và gián tiếp.
- [ ] Đã nhận diện dữ liệu cá nhân, dữ liệu nhạy cảm và bí mật kinh doanh.
- [ ] Đã đánh giá tác động bảo mật, toàn vẹn và sẵn sàng.
- [ ] Đã xem xét rủi ro kết hợp dữ liệu và nhóm nhỏ.
- [ ] Đã gán nhãn cấp bảng, trường và report phù hợp.
- [ ] Có lý do, người phê duyệt và ngày rà soát.

### 14.2. Quyền và kiểm soát

- [ ] Audience và mục đích sử dụng được xác định.
- [ ] Least privilege và need-to-know được áp dụng.
- [ ] RLS/OLS hoặc policy ở nguồn được kiểm thử.
- [ ] Filter giao diện không được dùng làm ranh giới bảo mật.
- [ ] Mã hóa và quản lý secret phù hợp.
- [ ] Export, download, print và sharing được xem xét.
- [ ] Logging và monitoring đáp ứng cấp dữ liệu.

### 14.3. Vòng đời

- [ ] Development/UAT dùng dữ liệu synthetic hoặc đã được bảo vệ khi phù hợp.
- [ ] Report có metadata sensitivity.
- [ ] Các nguồn và bản sao hạ nguồn đã được xác định.
- [ ] Retention và deletion có thời hạn và người chịu trách nhiệm.
- [ ] Có quy trình xử lý incident.
- [ ] Có lịch rà soát quyền và phân loại.

## 15. Bài tập thực hành

Một doanh nghiệp xây dựng hệ thống BI cho Finance, Sales và HR. Các tài sản sau được đề xuất đưa vào dashboard:

- A. Danh mục sản phẩm và giá niêm yết đã công bố.
- B. Doanh thu tổng hợp theo tháng và khu vực, chưa công bố ra ngoài.
- C. Danh sách khách hàng có họ tên, email và doanh thu từng khách.
- D. Bảng lương theo mã nhân viên và số tiền lương.
- E. Dashboard headcount theo phòng ban, trong đó có một phòng chỉ có một nhân viên.
- F. API token dùng để kết nối nguồn dữ liệu.
- G. Dashboard SLA vận hành nội bộ được dùng để điều phối hoạt động hằng ngày.

Giả định chính sách nội bộ sử dụng bốn cấp Public, Internal, Confidential và Restricted như mục 4. Hãy giải các bài độc lập.

### Bài 1 — Gán cấp phân loại

Đề xuất cấp cho A đến G. Giải thích lý do và nêu trường hợp nào cần tham vấn Data Owner hoặc Privacy/Legal.

### Bài 2 — Phân loại ở nhiều cấp

Bảng Customer chứa Customer ID, Name, Email, Region và Net Sales. Đề xuất nhãn cho từng trường và cấp tối thiểu của bảng. Giải thích vì sao bỏ Name nhưng giữ Customer ID chưa chắc đã ẩn danh.

### Bài 3 — Đánh giá dashboard nhóm nhỏ

Dashboard E hiển thị headcount theo phòng ban và có filter theo chức danh, địa điểm và tháng tuyển dụng. Nêu cách người xem có thể suy ra danh tính của nhân viên duy nhất và các biện pháp giảm rủi ro.

### Bài 4 — Chuyển cấp phân loại thành kiểm soát

Với dữ liệu C và D, đề xuất yêu cầu về audience, RLS/OLS, masking, export, logging và môi trường thử nghiệm.

### Bài 5 — Phân biệt quyền báo cáo và quyền nguồn

Một nhân viên có quyền Viewer trên dashboard HR nhưng không có quyền mở bảng HR trong database. Nêu những lớp quyền cần kiểm tra và vì sao không thể dựa vào filter trên dashboard để bảo vệ lương.

### Bài 6 — Hạ cấp dữ liệu

Một nhóm bỏ tên và email, thay bằng mã giả rồi tổng hợp doanh thu theo tháng. Họ muốn chuyển dữ liệu từ Confidential xuống Internal.

1. Những câu hỏi nào cần đánh giá trước?
2. Khi nào mã giả vẫn có thể liên kết tới cá nhân?
3. Ai cần phê duyệt việc hạ cấp?

### Bài 7 — Sự cố chia sẻ nhầm

Một file Excel chứa dữ liệu lương Restricted bị chia sẻ bằng link “Anyone with the link”. Nêu các bước phản ứng ban đầu, bằng chứng cần bảo toàn và các nhóm cần phối hợp.

### Bài 8 — Lập hồ sơ phân loại

Chọn một dashboard doanh thu hoặc nhân sự. Lập hồ sơ gồm asset, owner, source, field nhạy cảm, classification, audience, purpose, controls, export policy, retention và review date.

## 16. Gợi ý tự đối chiếu

### Bài 1

Một phương án tham khảo:

| Mục | Cấp gợi ý | Lý do |
|---|---|---|
| A | Public | Đã được duyệt công bố |
| B | Confidential hoặc Internal theo chính sách | Doanh thu chưa công bố có thể ảnh hưởng cạnh tranh |
| C | Confidential | Định danh khách hàng và giá trị giao dịch |
| D | Restricted | Lương cá nhân cần giới hạn chặt |
| E | Internal/Confidential tùy khả năng suy luận | Nhóm một người và nhiều filter có thể tiết lộ thông tin cá nhân |
| F | Restricted | Token là bí mật xác thực |
| G | Internal | Dữ liệu vận hành nội bộ; Availability có thể cao dù Confidentiality không cao |

B và E cần đánh giá mục đích, audience, mức công bố, quy mô nhóm và chính sách tổ chức. C và D cần tham vấn Data Owner/Privacy hoặc HR/Legal khi xác định mục đích và phạm vi xử lý dữ liệu cá nhân.

### Bài 2

- Customer ID: Confidential nếu có thể ánh xạ tới khách hàng.
- Name: Confidential.
- Email: Confidential, có thể cần kiểm soát cao hơn theo chính sách.
- Region: Internal hoặc Confidential tùy mức chi tiết và khả năng kết hợp.
- Net Sales theo khách hàng: Confidential vì tiết lộ hành vi và giá trị thương mại.
- Bảng: ít nhất Confidential.

Bỏ tên và email nhưng giữ Customer ID không làm dữ liệu ẩn danh nếu tổ chức hoặc bên khác có thể tra bảng ánh xạ. Đây có thể chỉ là pseudonymization.

### Bài 3

Người xem có thể lọc tới một phòng ban, chức danh, địa điểm và tháng tuyển dụng chỉ có một người. Khi đó headcount bằng 1 có thể tiết lộ sự hiện diện hoặc thông tin của người đó.

Biện pháp: suppression nhóm nhỏ, gộp địa điểm/chức danh, giảm độ chi tiết, giới hạn tổ hợp filter, kiểm tra truy vấn chênh lệch và đánh giá khả năng suy luận trước khi công bố.

### Bài 4

Với C và D:

- Audience: chỉ nhóm có nhu cầu nghiệp vụ; HR được phân quyền riêng cho D.
- RLS: giới hạn khách hàng/đơn vị theo danh tính khi cần.
- OLS/column security: ẩn trường định danh hoặc lương khỏi vai trò không được phép.
- Masking: che email hoặc định danh trong dashboard dùng cho hỗ trợ.
- Export: hạn chế tải xuống, yêu cầu phê duyệt hoặc cấm với Restricted.
- Logging: ghi truy cập, thay đổi quyền, export và chia sẻ.
- Development: dùng dữ liệu synthetic hoặc masked; không sao chép bảng lương thật nếu chưa có phê duyệt.

### Bài 5

Kiểm tra quyền workspace/report, semantic model, data source, database và danh tính credentials. Xác nhận RLS/OLS hoặc policy ở tầng thực thi dữ liệu. Filter trên dashboard chỉ là điều khiển truy vấn; người dùng có thể thay đổi filter hoặc truy cập nội dung khác nếu quyền model/source cho phép.

### Bài 6

Cần đánh giá:

- Mã giả có bảng ánh xạ hay không.
- Có thể liên kết với dữ liệu khác để nhận diện không.
- Nhóm theo tháng có đủ lớn không.
- Có thể suy luận qua nhiều filter hoặc chênh lệch không.
- Mục đích và audience có thay đổi không.
- Chính sách và người có thẩm quyền có cho phép hạ cấp không.

Nếu mã giả vẫn ánh xạ được về cá nhân, dữ liệu vẫn có thể là dữ liệu cá nhân đã pseudonymize. Data Owner và người có thẩm quyền về Privacy/Security phải phê duyệt theo chính sách.

### Bài 7

- Báo sự cố ngay theo kênh incident response.
- Thu hồi link và quyền chia sẻ, ngăn truy cập tiếp theo theo hướng dẫn.
- Không tự xóa file/log trước khi bảo toàn bằng chứng.
- Ghi nhận link, thời gian, người có thể truy cập, bản tải xuống và các bản sao đã gửi.
- Phối hợp Security, HR/Data Owner, Privacy/Legal, IT/Platform Admin và Incident Lead.
- Xác định phạm vi dữ liệu, người nhận và nghĩa vụ thông báo theo quy trình.
- Đổi/thu hồi credentials nếu secret cũng bị lộ.
- Ghi nguyên nhân gốc và biện pháp khắc phục.

### Bài 8

Hồ sơ cần tối thiểu:

| Trường | Ví dụ |
|---|---|
| Asset | HR - Headcount Dashboard |
| Owner | HR Analytics Lead |
| Source | HR Curated Dataset |
| Sensitive fields | Employee ID, Department, Hire Month |
| Classification | Confidential |
| Audience | HR Leadership |
| Purpose | Theo dõi headcount và kế hoạch nhân sự |
| Controls | Group access, RLS, small-cell suppression |
| Export policy | Hạn chế download, phê duyệt theo vai trò |
| Retention | Theo lịch lưu trữ HR đã phê duyệt |
| Review date | Ngày rà soát tiếp theo |

Đây chỉ là mẫu; cấp và controls phải được xác định theo dữ liệu thật, chính sách và quy định áp dụng.

**Ghi nhớ:** Phân loại dữ liệu dựa trên hậu quả khi bị lộ, sửa sai hoặc mất khả năng truy cập. Gán cấp cho trường, bản ghi, bảng và tài sản BI; xem xét khả năng kết hợp và tái nhận diện; sau đó ánh xạ nhãn thành quyền, mã hóa, masking, logging, export và retention cụ thể. Nhãn chỉ có giá trị khi kiểm soát được thực thi và được rà soát trong suốt vòng đời dữ liệu.

