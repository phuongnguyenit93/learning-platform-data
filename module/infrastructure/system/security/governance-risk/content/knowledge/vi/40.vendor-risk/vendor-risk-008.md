# Vendor exit plan

Vendor exit plan (kế hoạch thoát nhà cung cấp) là kế hoạch có kiểm soát để chuyển dịch vụ, dữ liệu, quy trình và trách nhiệm khỏi một nhà cung cấp khi tổ chức quyết định chấm dứt, thay thế hoặc phải ngừng sử dụng dịch vụ. Kế hoạch xác định điều kiện kích hoạt, người có thẩm quyền, phương án duy trì hoạt động, cách chuyển giao tài sản và dữ liệu, cách thu hồi quyền truy cập, cách xử lý nhà thầu phụ và cách xác minh các nghĩa vụ đã hoàn tất.

Trong module **SECURITY_GOVERNANCE_RISK**, vendor exit plan là một phần của quản trị rủi ro bên thứ ba và khả năng phục hồi. Một hợp đồng có điều khoản chấm dứt chưa đủ để bảo đảm tổ chức có thể rời nhà cung cấp an toàn. Tổ chức còn cần biết dữ liệu có thể xuất được không, hệ thống thay thế có sẵn sàng không, các tích hợp có thể chuyển đổi không, hoạt động có được duy trì trong giai đoạn chuyển tiếp không và bằng chứng xóa dữ liệu có thể xác minh được không.

Một kế hoạch tốt phải được xây dựng trước khi xảy ra khủng hoảng, gắn với mức độ trọng yếu của dịch vụ, được cập nhật khi kiến trúc hoặc hợp đồng thay đổi và được kiểm thử ở mức phù hợp. Khi cần thoát khẩn cấp, tổ chức có thể phải thực hiện trong điều kiện thiếu thời gian, dữ liệu chưa đầy đủ hoặc nhà cung cấp không hợp tác; những tình huống đó cần được dự liệu trong kế hoạch.

## 1. Vì sao cần vendor exit plan?

Tổ chức có thể cần rời nhà cung cấp vì nhiều lý do: hết hạn hợp đồng, thay đổi chiến lược, hợp nhất dịch vụ, chất lượng không đạt, chi phí tăng, sự cố an toàn thông tin, thay đổi pháp lý, nhà cung cấp mất khả năng hoạt động hoặc không còn đáp ứng yêu cầu nghiệp vụ.

Nếu không chuẩn bị, việc rời nhà cung cấp có thể gây:

- Gián đoạn dịch vụ và quy trình nghiệp vụ trọng yếu.
- Mất dữ liệu, thiếu metadata hoặc không thể khôi phục cấu trúc dữ liệu.
- Lộ dữ liệu trong quá trình xuất, truyền hoặc chuyển giao.
- Quyền truy cập của nhà cung cấp còn hiệu lực sau khi hợp đồng kết thúc.
- Tài khoản dịch vụ, API key, chứng thư hoặc khóa mã hóa không được thu hồi.
- Dữ liệu còn tồn tại trong bản sao, log, cache hoặc hệ thống của nhà thầu phụ.
- Không đáp ứng thời hạn lưu giữ, trả lại hoặc xóa dữ liệu.
- Mất tri thức vận hành, cấu hình, tài liệu hoặc lịch sử xử lý.
- Không thể chuyển sang nhà cung cấp thay thế trong thời gian yêu cầu.
- Phát sinh chi phí, tranh chấp hoặc nghĩa vụ hợp đồng chưa được giải quyết.

Exit plan giúp tổ chức chuẩn bị phương án thay thế, phân công trách nhiệm, kiểm soát rủi ro chuyển đổi và chứng minh việc kết thúc quan hệ đã được thực hiện đúng cách.

## 2. Phân biệt exit plan với chấm dứt hợp đồng và business continuity

Các khái niệm có liên quan nhưng không đồng nhất.

| Khái niệm | Trọng tâm | Câu hỏi chính |
|---|---|---|
| Contract termination | Chấm dứt quyền và nghĩa vụ theo hợp đồng | Hợp đồng kết thúc khi nào và theo điều kiện nào? |
| Vendor exit plan | Chuyển dịch vụ, dữ liệu, quyền và trách nhiệm khỏi nhà cung cấp | Làm thế nào rời nhà cung cấp an toàn và có kiểm soát? |
| Business continuity plan | Duy trì hoạt động khi có gián đoạn | Nghiệp vụ tiếp tục thế nào trong và sau sự cố? |
| Disaster recovery plan | Khôi phục hệ thống và dữ liệu sau sự cố | Khôi phục công nghệ trong RTO/RPO ra sao? |
| Transition plan | Chuyển từ mô hình hiện tại sang mô hình đích | Các bước chuyển giao và chạy song song là gì? |
| Data portability | Khả năng xuất và chuyển dữ liệu sang môi trường khác | Dữ liệu có thể di chuyển đầy đủ và sử dụng được không? |

Chấm dứt hợp đồng là một sự kiện pháp lý hoặc thương mại. Exit plan bao gồm các công việc kỹ thuật, nghiệp vụ, an toàn thông tin và quản trị cần thiết để kết thúc dịch vụ. Business continuity có thể được kích hoạt cùng lúc để duy trì nghiệp vụ trong quá trình thoát.

## 3. Phạm vi của một kế hoạch thoát

Phạm vi cần phản ánh dịch vụ thực tế và mọi tài sản, dữ liệu, quyền truy cập hoặc quy trình phụ thuộc vào nhà cung cấp.

Có thể bao gồm:

- Dịch vụ, sản phẩm, module và môi trường đang sử dụng.
- Pháp nhân cung cấp dịch vụ và các đơn vị liên quan.
- Dữ liệu đầu vào, dữ liệu phát sinh, dữ liệu dẫn xuất và metadata.
- Tài khoản người dùng, tài khoản dịch vụ, API, token và chứng thư.
- Tích hợp, luồng dữ liệu, kết nối mạng và hệ thống phụ thuộc.
- Cấu hình, quy tắc nghiệp vụ, workflow và mã tùy chỉnh.
- Log, báo cáo, ticket, hồ sơ kiểm toán và lịch sử giao dịch.
- Bản sao lưu, bản lưu trữ, cache và bản sao tại nhà thầu phụ.
- Thiết bị, tài sản vật lý, khóa, thẻ và tài liệu được cấp.
- Nhân sự, tri thức, hướng dẫn vận hành và đầu mối hỗ trợ.
- Hợp đồng, giấy phép, SLA, DPA và cam kết còn hiệu lực.
- Nghĩa vụ lưu giữ, trả lại, xóa và hỗ trợ sau chấm dứt.

Không nên giới hạn exit plan ở dữ liệu chính trong giao diện người dùng. Các bản sao dữ liệu, log, metadata, dữ liệu phân tích, tệp đính kèm và thông tin xác thực tích hợp cũng có thể cần chuyển giao hoặc xử lý.

## 4. Xác định dịch vụ và mức độ trọng yếu

Mức độ chi tiết của exit plan nên tương xứng với mức trọng yếu và rủi ro của dịch vụ. Một dịch vụ hỗ trợ ít quan trọng có thể cần kế hoạch đơn giản; một nhà cung cấp vận hành thanh toán, định danh, lưu trữ dữ liệu khách hàng hoặc SOC cần kế hoạch sâu hơn.

Cần xác định:

- Quy trình nghiệp vụ nào phụ thuộc dịch vụ?
- Dịch vụ có hỗ trợ hoạt động thiết yếu không?
- Bao nhiêu người dùng, khách hàng và giao dịch bị ảnh hưởng?
- Dữ liệu nào được xử lý và mức độ nhạy cảm?
- RTO, RPO và thời gian gián đoạn tối đa có thể chấp nhận?
- Có phương án thay thế hoặc vận hành thủ công không?
- Mức độ tích hợp và tùy biến ra sao?
- Có nhà thầu phụ hoặc phụ thuộc chung nào không?
- Có nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu lưu trữ đặc thù không?

Nên liên kết exit plan với BIA, danh mục dịch vụ, vendor register, risk register và kiến trúc hệ thống. Mọi thay đổi làm tăng mức trọng yếu hoặc mức phụ thuộc cần kích hoạt rà soát kế hoạch.

## 5. Các loại tình huống kích hoạt exit

Exit có thể được lập kế hoạch trước hoặc phải thực hiện khẩn cấp.

| Loại trigger | Ví dụ | Đặc điểm |
|---|---|---|
| Hết hạn hoặc không gia hạn | Hợp đồng đến hạn và tổ chức chọn nhà cung cấp khác | Có thời gian chuẩn bị nếu lịch trình được quản lý |
| Thay đổi chiến lược | Hợp nhất nền tảng hoặc chuyển dịch vụ về nội bộ | Cần lập kế hoạch chuyển đổi và nguồn lực |
| Hiệu suất không đạt | SLA liên tục không đạt hoặc chất lượng suy giảm | Có thể cần khắc phục trước khi chấm dứt |
| Rủi ro bảo mật | Sự cố nghiêm trọng hoặc kiểm soát không còn đáp ứng | Có thể cần cô lập, hạn chế quyền và thoát nhanh |
| Tuân thủ/pháp lý | Nhà cung cấp không đáp ứng nghĩa vụ hoặc điều kiện áp dụng thay đổi | Cần phối hợp pháp chế và tuân thủ |
| Rủi ro tài chính | Nhà cung cấp mất khả năng thanh toán hoặc ngừng hoạt động | Có thể thiếu thời gian và hỗ trợ |
| Thay đổi sở hữu | Mua bán, sáp nhập hoặc thay đổi quyền kiểm soát | Cần đánh giá lại rủi ro và điều khoản |
| Chấm dứt từ phía nhà cung cấp | Nhà cung cấp ngừng sản phẩm hoặc không gia hạn | Tổ chức cần bảo vệ quyền chuyển đổi |
| Sự cố diện rộng | Dịch vụ ngừng hoạt động kéo dài | Có thể kích hoạt exit khẩn cấp |

Kế hoạch nên xác định rõ trigger nào yêu cầu đánh giá, trigger nào yêu cầu chuẩn bị exit và trigger nào cho phép kích hoạt exit khẩn cấp theo thẩm quyền.

## 6. Phân biệt planned exit và emergency exit

**Planned exit** là quá trình rời nhà cung cấp có thời gian chuẩn bị, thường gắn với hết hạn hợp đồng, chuyển đổi chiến lược hoặc lựa chọn nhà cung cấp mới. Có thể thực hiện theo giai đoạn, kiểm thử song song và tối ưu chi phí.

**Emergency exit** xảy ra khi tổ chức phải rời hoặc cô lập nhà cung cấp nhanh chóng do sự cố bảo mật, gián đoạn nghiêm trọng, mất khả năng hoạt động hoặc nghĩa vụ không thể tiếp tục. Thời gian hạn chế có thể khiến việc chuyển dữ liệu, xác minh và bàn giao phức tạp hơn.

| Khía cạnh | Planned exit | Emergency exit |
|---|---|---|
| Thời gian | Có thể chuẩn bị theo lộ trình | Gấp, có thể bị rút ngắn |
| Dữ liệu | Có thể kiểm kê và xuất thử trước | Có thể cần ưu tiên dữ liệu trọng yếu |
| Dịch vụ thay thế | Có thể triển khai và chạy song song | Có thể cần phương án tạm thời |
| Nhà cung cấp | Thường có thời gian phối hợp | Có thể không hợp tác hoặc không sẵn sàng |
| Truy cập | Thu hồi theo lịch chuyển đổi | Có thể phải cô lập hoặc thu hồi ngay |
| Rủi ro | Chủ yếu là lỗi chuyển đổi và tồn đọng | Có thể bao gồm xâm phạm, mất dữ liệu và tranh chấp |
| Quyết định | Theo quy trình dự án | Theo cơ chế khẩn cấp và thẩm quyền |

Cả hai loại đều cần bảo toàn bằng chứng, bảo vệ dữ liệu và ghi nhận quyết định. Emergency exit không có nghĩa được bỏ qua nghĩa vụ pháp lý hoặc hợp đồng; cần kích hoạt cơ chế khẩn cấp phù hợp và ghi lại lý do cho mọi biện pháp ngoại lệ.

## 7. Xác định chiến lược thoát

Không phải mọi trường hợp đều cần chuyển toàn bộ dịch vụ sang một nhà cung cấp khác. Tổ chức có thể chọn nhiều chiến lược tùy mức độ phụ thuộc và khả năng nội bộ.

Các phương án thường gặp:

- **Replace:** thay nhà cung cấp bằng một bên khác cung cấp chức năng tương đương.
- **Repatriate:** chuyển dịch vụ về hạ tầng hoặc đội ngũ nội bộ.
- **Replatform:** chuyển workload sang nền tảng khác nhưng giữ phần lớn chức năng.
- **Refactor:** thay đổi ứng dụng hoặc quy trình để giảm phụ thuộc độc quyền.
- **Consolidate:** hợp nhất nhiều dịch vụ hoặc nhà cung cấp vào một mô hình khác.
- **Retire:** ngừng dịch vụ nếu không còn nhu cầu.
- **Temporary fallback:** dùng phương án tạm thời trong thời gian xây dựng giải pháp đích.

Cần đánh giá tính khả thi, chi phí, thời gian, kỹ năng, rủi ro chuyển đổi, tác động nghiệp vụ và nghĩa vụ dữ liệu. Phương án được chọn cần có lý do, người phê duyệt và tiêu chí thành công.

## 8. Xây dựng trigger, tiêu chí và thẩm quyền quyết định

Kế hoạch phải xác định ai có quyền quyết định bắt đầu exit, chuyển sang emergency exit hoặc tạm dừng hoạt động.

Các yếu tố cần quy định:

- Điều kiện kích hoạt và bằng chứng cần có.
- Ngưỡng SLA hoặc mức độ sự cố.
- Mức rủi ro vượt khẩu vị.
- Sự kiện pháp lý hoặc hợp đồng.
- Cấp có thẩm quyền phê duyệt.
- Người có quyền kích hoạt phương án khẩn cấp.
- Cơ chế thông báo lãnh đạo và các đơn vị liên quan.
- Cách ghi nhận lý do, thời điểm và quyết định.
- Điều kiện dừng hoặc quay lui trong quá trình chuyển đổi.

Có thể xây dựng ma trận quyết định:

| Điều kiện | Hành động gợi ý | Thẩm quyền |
|---|---|---|
| Hợp đồng sắp hết hạn, rủi ro trong giới hạn | Khởi động planned exit | Vendor owner và business owner |
| SLA không đạt kéo dài | Kích hoạt khắc phục và đánh giá exit | Service owner, procurement, risk |
| Sự cố nghiêm trọng ảnh hưởng dữ liệu | Cô lập, ứng phó sự cố và đánh giá emergency exit | Incident commander và cấp được ủy quyền |
| Nhà cung cấp mất khả năng hoạt động | Kích hoạt BCP và phương án thay thế | Lãnh đạo theo kế hoạch liên tục |
| Nghĩa vụ bắt buộc không thể đáp ứng | Hạn chế hoặc chấm dứt theo tư vấn pháp lý | Cấp có thẩm quyền và legal/compliance |

Ma trận cần phù hợp với chính sách nội bộ. Không nên tự đặt thẩm quyền hoặc ngưỡng chung cho mọi tổ chức.

## 9. Lập bản đồ phụ thuộc trước khi chuyển đổi

Chuyển dịch vụ có thể thất bại nếu tổ chức không biết hệ thống nào đang phụ thuộc nhà cung cấp.

Cần lập bản đồ:

- Ứng dụng và quy trình nghiệp vụ sử dụng dịch vụ.
- API, webhook, kết nối mạng và cơ chế xác thực.
- Luồng dữ liệu đến và đi.
- Tài khoản dịch vụ, khóa, token và chứng thư.
- Công việc tự động, lịch chạy và tích hợp.
- Báo cáo, dashboard và quy tắc cảnh báo.
- Nhà thầu phụ và dịch vụ nền tảng.
- Nhân sự và quy trình hỗ trợ.
- Hệ thống sao lưu, phục hồi và lưu trữ.
- Các hợp đồng hoặc giấy phép liên quan.

Sơ đồ nên thể hiện phụ thuộc trực tiếp và gián tiếp. Cần xác minh với chủ sở hữu hệ thống vì tài liệu kiến trúc có thể chưa phản ánh tích hợp phát sinh trong quá trình vận hành.

Một phụ thuộc bị bỏ sót có thể khiến ứng dụng mới hoạt động nhưng một quy trình nền, báo cáo hoặc luồng dữ liệu vẫn tiếp tục gọi dịch vụ cũ.

## 10. Lập danh mục dữ liệu cần chuyển

Dữ liệu là một trong những phần khó nhất khi thoát nhà cung cấp. Cần kiểm kê dữ liệu theo mục đích, nguồn, định dạng, chủ sở hữu và yêu cầu bảo vệ.

Danh mục có thể gồm:

- Dữ liệu nghiệp vụ chính.
- Dữ liệu chủ và dữ liệu tham chiếu.
- Lịch sử giao dịch và hồ sơ khách hàng.
- Tệp đính kèm, hình ảnh và tài liệu.
- Metadata, nhãn, phân loại và quan hệ.
- Cấu hình, workflow và quy tắc nghiệp vụ.
- Log, audit trail và lịch sử truy cập.
- Báo cáo, dashboard và dữ liệu phân tích.
- Dữ liệu sao lưu và bản lưu trữ.
- Dữ liệu dẫn xuất, cache và bản sao tạm.
- Khóa, chứng thư hoặc thông tin cần thiết để đọc dữ liệu, theo quy trình quản lý khóa được phê duyệt.

Không phải mọi loại dữ liệu đều cần chuyển sang hệ thống mới. Một số dữ liệu phải được giữ để đáp ứng nghĩa vụ lưu trữ; một số phải được xóa; một số cần lưu ở kho hồ sơ độc lập. Quyết định phải dựa trên mục đích, nghĩa vụ, chính sách lưu giữ và quyền của chủ thể dữ liệu khi áp dụng.

## 11. Đánh giá data portability và định dạng xuất

Data portability là khả năng trích xuất dữ liệu ở định dạng có thể sử dụng được trong hệ thống đích hoặc kho lưu trữ phù hợp.

Cần kiểm tra:

- Định dạng xuất có được tài liệu hóa không?
- Có thể xuất toàn bộ dữ liệu và metadata không?
- Quan hệ giữa bản ghi có được giữ nguyên không?
- Có giới hạn dung lượng, tốc độ hoặc số lần xuất không?
- Có API hoặc công cụ xuất hàng loạt không?
- Dữ liệu có mã hóa hoặc phụ thuộc định dạng độc quyền không?
- Có thể xác minh tính đầy đủ và toàn vẹn sau khi xuất không?
- Có cần nhà cung cấp hỗ trợ hoặc cấp quyền đặc biệt không?
- Chi phí xuất và hỗ trợ có được quy định trong hợp đồng không?

Một tệp CSV không nhất thiết là bản xuất đầy đủ nếu dữ liệu có quan hệ, tệp đính kèm, lịch sử, quyền và workflow. Cần định nghĩa rõ những gì phải được chuyển và cách xác minh.

Nên thử xuất dữ liệu mẫu trước khi ký hoặc trong giai đoạn vận hành, đặc biệt với dịch vụ trọng yếu. Không nên đợi đến ngày chấm dứt mới phát hiện dữ liệu không thể xuất đầy đủ.

## 12. Bảo vệ dữ liệu trong quá trình chuyển giao

Chuyển dữ liệu có thể tạo ra rủi ro lộ lọt, sửa đổi, mất mát hoặc truy cập ngoài thẩm quyền.

Biện pháp cần cân nhắc:

- Phê duyệt phạm vi dữ liệu và người nhận.
- Mã hóa khi truyền và khi lưu trữ.
- Dùng kênh truyền được phê duyệt.
- Xác thực người nhận và kiểm soát quyền truy cập.
- Giới hạn thời gian và phạm vi truy cập.
- Ghi log hoạt động xuất, truyền, tải xuống và nhập dữ liệu.
- Tính hash hoặc dùng cơ chế kiểm tra toàn vẹn phù hợp.
- Bảo vệ khóa và bí mật dùng để giải mã.
- Không gửi dữ liệu thật qua kênh thử nghiệm không được phép.
- Xóa bản trung gian sau khi xác minh theo chính sách.

Nếu dữ liệu chứa thông tin cá nhân hoặc dữ liệu nhạy cảm, cần đánh giá cơ sở, mục đích, nơi chuyển đến và yêu cầu áp dụng. Không nên chuyển toàn bộ dữ liệu sang hệ thống mới nếu chỉ một phần cần thiết cho hoạt động tiếp tục.

## 13. Kiểm tra tính đầy đủ và toàn vẹn dữ liệu

Sau khi xuất và nhập, cần xác minh dữ liệu có đầy đủ, nhất quán và sử dụng được.

Các kiểm tra có thể gồm:

- Đối chiếu số lượng bản ghi theo từng loại.
- So sánh tổng giá trị hoặc số liệu kiểm soát.
- Kiểm tra mẫu bản ghi và quan hệ dữ liệu.
- Xác minh tệp đính kèm và metadata.
- Kiểm tra encoding, múi giờ và định dạng ngày giờ.
- So sánh hash hoặc checksum của tệp.
- Kiểm tra tính nhất quán giữa nguồn và đích.
- Kiểm tra quyền truy cập và phân loại sau khi nhập.
- Đối chiếu giao dịch đang mở và trạng thái xử lý.
- Xác nhận người dùng nghiệp vụ có thể sử dụng dữ liệu.

Không nên chỉ xác nhận quá trình upload thành công. Dữ liệu có thể được chuyển đủ về số lượng nhưng mất quan hệ, quyền, lịch sử hoặc ý nghĩa nghiệp vụ.

Biên bản nghiệm thu cần ghi phạm vi, phương pháp, số lượng, sai lệch, người xác minh và cách xử lý dữ liệu không chuyển được.

## 14. Chuyển dịch vụ và duy trì hoạt động

Exit plan cần mô tả cách duy trì dịch vụ trong suốt quá trình chuyển đổi. Đối với quy trình trọng yếu, có thể cần chạy song song nhà cung cấp cũ và giải pháp mới trong một khoảng thời gian.

Các hoạt động thường gồm:

- Xác định hệ thống đích và tiêu chí sẵn sàng.
- Chuẩn bị hạ tầng, tài khoản và quyền truy cập.
- Cấu hình tích hợp và luồng dữ liệu.
- Di chuyển dữ liệu theo đợt hoặc theo thời điểm chốt.
- Kiểm thử chức năng, bảo mật và hiệu năng.
- Chạy song song khi cần.
- Xác định thời điểm chuyển đổi chính thức.
- Theo dõi lỗi và chỉ số sau chuyển đổi.
- Có kế hoạch quay lui nếu tiêu chí không đạt.
- Ngừng kết nối và dịch vụ cũ sau khi xác minh.

Cần xác định RTO/RPO và mức gián đoạn cho từng dịch vụ. Nếu không thể đáp ứng thời gian phục hồi, cần trình bày rõ tác động và quyết định có thẩm quyền trước khi thực hiện.

## 15. Kế hoạch cutover và rollback

Cutover là thời điểm chuyển hoạt động từ nhà cung cấp cũ sang giải pháp mới. Rollback là phương án quay lại trạng thái trước đó hoặc kích hoạt giải pháp thay thế nếu cutover thất bại.

Một kế hoạch cutover cần ghi:

- Thời gian và điều kiện bắt đầu.
- Người chỉ huy và nhóm tham gia.
- Trạng thái dữ liệu trước khi chuyển.
- Thời điểm dừng ghi hoặc đồng bộ dữ liệu.
- Trình tự chuyển DNS, API, kết nối và quyền.
- Kiểm tra chức năng sau chuyển.
- Tiêu chí go/no-go.
- Kênh liên lạc và escalation.
- Phương án quay lui và thời hạn quyết định.
- Điều kiện kết thúc cửa sổ chuyển đổi.

Rollback không phải lúc nào cũng đơn giản. Nếu hệ thống mới đã nhận giao dịch hoặc dữ liệu mới, quay về hệ thống cũ có thể gây mất hoặc trùng dữ liệu. Cần xác định cách đồng bộ ngược, xử lý giao dịch phát sinh và điều kiện không thể quay lại.

## 16. Quản lý danh tính và thu hồi quyền truy cập

Khi chấm dứt quan hệ, cần thu hồi toàn bộ quyền truy cập của nhà cung cấp và các bên liên quan. Việc này phải được phối hợp với cutover để tránh vừa thu hồi quá sớm gây gián đoạn, vừa để quyền tồn tại sau khi không còn cần thiết.

Danh mục cần kiểm tra:

- Tài khoản nhân viên nhà cung cấp.
- Tài khoản quản trị và tài khoản khẩn cấp.
- Service account và tài khoản tích hợp.
- API key, token, certificate và SSH key.
- VPN, bastion host và kết nối mạng riêng.
- Quyền truy cập cloud console, tenant và repository.
- Quyền hỗ trợ từ xa và quyền truy cập vật lý.
- Tài khoản dùng chung hoặc thông tin xác thực nhúng trong ứng dụng.
- Quyền của nhà thầu phụ và nhóm hỗ trợ.

Sau khi thu hồi, cần kiểm tra log và danh sách quyền để xác nhận không còn truy cập hợp lệ. Với bí mật có thể đã được nhà cung cấp biết, cần luân chuyển khóa, mật khẩu, token và chứng thư liên quan.

## 17. Xử lý tài sản, cấu hình và tri thức vận hành

Dịch vụ thường bao gồm nhiều tài sản phi dữ liệu cần được bàn giao hoặc thu hồi.

Có thể gồm:

- Thiết bị, máy chủ, thiết bị mạng và phương tiện lưu trữ.
- Tài khoản, giấy phép, chứng thư và khóa.
- Mã nguồn, script, cấu hình và template.
- Tài liệu kiến trúc, runbook và hướng dẫn vận hành.
- Sơ đồ tích hợp và danh sách phụ thuộc.
- Danh sách lỗi đã biết và backlog.
- Lịch sử thay đổi và quyết định thiết kế.
- Danh sách liên hệ, lịch trực và quy trình escalation.
- Tài sản trí tuệ hoặc tài liệu được tạo theo hợp đồng.

Cần xác định quyền sở hữu và quyền sử dụng đối với từng tài sản. Không phải mọi mã nguồn hoặc công cụ của nhà cung cấp đều được chuyển giao; cần căn cứ hợp đồng và giấy phép.

Bàn giao tri thức nên có phiên chuyển giao, tài liệu, buổi hướng dẫn và xác nhận đội tiếp nhận có thể vận hành. Việc nhận tệp tài liệu không chứng minh rằng tri thức đã được chuyển giao đầy đủ.

## 18. Quản lý nhà thầu phụ và chuỗi cung ứng khi exit

Nhà cung cấp trực tiếp có thể thuê nhà thầu phụ để lưu trữ, hỗ trợ, xử lý dữ liệu hoặc vận hành hạ tầng. Exit cần bao phủ cả các bên này.

Cần xác định:

- Nhà thầu phụ nào có dữ liệu hoặc quyền truy cập?
- Họ có bản sao dữ liệu hoặc log riêng không?
- Nhà cung cấp trực tiếp chịu trách nhiệm xác nhận thu hồi quyền ra sao?
- Dữ liệu được xóa ở từng tầng nào?
- Có nhà cung cấp phụ nào cần tiếp tục hỗ trợ sau ngày chấm dứt?
- Có tài khoản, chứng thư hoặc kết nối riêng với nhà thầu phụ không?
- Bằng chứng xóa và thu hồi quyền có thể được cung cấp không?

Không nên chỉ nhận xác nhận từ nhà cung cấp trực tiếp nếu hợp đồng hoặc mức rủi ro yêu cầu bằng chứng chi tiết hơn. Cần yêu cầu nhà cung cấp xác nhận đã điều phối và thu thập bằng chứng từ nhà thầu phụ phù hợp.

## 19. Trả lại và xóa dữ liệu

Kết thúc dịch vụ thường yêu cầu trả lại, lưu giữ hoặc xóa dữ liệu theo nghĩa vụ áp dụng. Không phải mọi dữ liệu đều được xóa ngay; một số hồ sơ có thể phải lưu theo luật, hợp đồng hoặc legal hold.

Cần xác định cho từng loại dữ liệu:

- Có phải trả lại cho tổ chức không?
- Có cần chuyển sang hệ thống mới hoặc kho lưu trữ không?
- Có nghĩa vụ lưu giữ sau khi hợp đồng kết thúc không?
- Có cần xóa khỏi hệ thống chính, bản sao, cache và môi trường thử nghiệm không?
- Nhà thầu phụ có lưu bản sao không?
- Phương pháp xóa có phù hợp với loại phương tiện và kiến trúc không?
- Bằng chứng xóa được cung cấp dưới dạng nào?
- Ai xác nhận và phê duyệt ngoại lệ lưu giữ?

Có thể cần xóa logic, crypto-erasure hoặc hủy phương tiện tùy loại lưu trữ và yêu cầu. Không nên tuyên bố dữ liệu đã bị xóa vật lý nếu phương pháp thực tế chỉ là xóa logic hoặc chờ chu kỳ hết hạn của bản sao lưu.

## 20. Bằng chứng xác nhận xóa và lưu giữ

Bằng chứng xóa cần mô tả phạm vi và phương pháp, không chỉ là một email xác nhận chung.

Hồ sơ nên có:

- Loại dữ liệu và hệ thống thuộc phạm vi.
- Ngày hoàn tất và múi giờ.
- Phương pháp xóa hoặc hủy.
- Môi trường, bản sao và nhà thầu phụ đã xử lý.
- Ngoại lệ còn lưu giữ và căn cứ.
- Người thực hiện và người xác nhận.
- Bằng chứng kỹ thuật hoặc chứng thư xóa khi có.
- Quy trình xử lý bản sao lưu chưa thể xóa ngay.
- Ngày dự kiến hoàn tất phần lưu trữ còn lại.

Nếu dữ liệu phải tiếp tục được lưu giữ vì nghĩa vụ, cần xác định mục đích, quyền truy cập, thời hạn và điều kiện xóa sau đó. Không nên giữ dữ liệu vô thời hạn chỉ vì không có quy trình xử lý khi kết thúc hợp đồng.

## 21. Bảo toàn bằng chứng và hồ sơ kiểm toán

Trong quá trình exit, tổ chức có thể cần giữ bằng chứng về hoạt động kiểm soát, giao dịch, sự cố, phê duyệt và thực hiện nghĩa vụ.

Cần xác định:

- Log và audit trail cần giữ lại.
- Ticket, phê duyệt và lịch sử thay đổi.
- Báo cáo dịch vụ và SLA.
- Bằng chứng sự cố và điều tra.
- Hồ sơ rà soát quyền.
- Hồ sơ xử lý dữ liệu và xóa dữ liệu.
- Báo cáo kiểm thử và nghiệm thu chuyển đổi.
- Biên bản bàn giao và xác nhận tài sản.
- Trao đổi và quyết định liên quan đến tranh chấp.

Bằng chứng cần có nguồn gốc, timestamp, quyền truy cập và thời hạn lưu giữ. Khi xuất log khỏi nhà cung cấp, cần bảo toàn metadata và kiểm tra tính toàn vẹn. Cần xem xét legal hold hoặc yêu cầu điều tra trước khi xóa dữ liệu.

## 22. Điều khoản hợp đồng hỗ trợ exit

Exit plan cần được hỗ trợ bởi hợp đồng. Nếu tổ chức chỉ đàm phán quyền xuất dữ liệu khi đã xảy ra tranh chấp, khả năng chuyển đổi có thể bị hạn chế.

Các điều khoản nên xem xét:

- Thời hạn thông báo và quyền chấm dứt.
- Điều kiện chấm dứt vì vi phạm, sự cố hoặc thay đổi dịch vụ.
- Hỗ trợ chuyển đổi và thời gian hỗ trợ sau chấm dứt.
- Định dạng, phạm vi và thời hạn xuất dữ liệu.
- Chi phí xuất, lưu trữ và hỗ trợ chuyển đổi.
- Quyền truy cập dữ liệu trong giai đoạn chuyển tiếp.
- Nghĩa vụ bảo mật và xử lý dữ liệu sau chấm dứt.
- Trả lại tài sản, tài liệu và thông tin xác thực.
- Xóa dữ liệu và xác nhận từ nhà thầu phụ.
- Quyền kiểm tra hoặc nhận bằng chứng.
- Xử lý dữ liệu phải lưu giữ theo nghĩa vụ.
- Trách nhiệm đối với giao dịch đang mở và tranh chấp.
- Điều kiện chuyển giao giấy phép hoặc quyền sử dụng.
- Hỗ trợ khi nhà cung cấp ngừng hoạt động.

Điều khoản cần được pháp chế, mua sắm, an toàn thông tin và chủ sở hữu nghiệp vụ rà soát. Cần phân biệt quyền theo hợp đồng với khả năng kỹ thuật thực tế; quyền xuất dữ liệu không đảm bảo dữ liệu có thể tái sử dụng.

## 23. Tổ chức dự án exit và ma trận trách nhiệm

Một exit có thể cần nhiều nhóm cùng tham gia. Cần có người chỉ huy, kế hoạch công việc, mốc thời gian và cơ chế xử lý vấn đề.

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Phê duyệt quyết định và nguồn lực |
| Business owner | Xác định yêu cầu nghiệp vụ và tiêu chí tiếp tục dịch vụ |
| Vendor owner | Điều phối nhà cung cấp và cam kết hợp đồng |
| Procurement | Quản lý thông báo, hợp đồng và thương mại |
| Legal/compliance | Rà soát nghĩa vụ, tranh chấp và lưu giữ |
| Information security | Quản lý rủi ro bảo mật, quyền và bằng chứng |
| Privacy/data protection | Giám sát chuyển, trả và xóa dữ liệu cá nhân |
| IT/architecture | Thiết kế chuyển đổi, tích hợp và kỹ thuật |
| Operations/service owner | Duy trì dịch vụ, cutover và hỗ trợ |
| Business continuity | Phương án tạm thời, RTO/RPO và diễn tập |
| Data owner | Xác nhận phạm vi, chất lượng và quyền dữ liệu |
| Internal audit/risk | Rà soát độc lập hoặc theo dõi rủi ro theo vai trò |

Có thể dùng RACI để chỉ rõ ai Responsible, Accountable, Consulted và Informed cho từng hoạt động. Một hoạt động trọng yếu cần có một vai trò Accountable rõ ràng, tránh tình trạng nhiều nhóm cùng nghĩ nhóm khác sẽ thực hiện.

## 24. Lập timeline, mốc kiểm soát và tiêu chí thành công

Timeline cần phản ánh thời hạn hợp đồng, độ phức tạp kỹ thuật và mức độ trọng yếu.

Các giai đoạn tham khảo:

1. Khởi động và phê duyệt quyết định.
2. Kiểm kê phạm vi và phụ thuộc.
3. Xác nhận nhà cung cấp thay thế hoặc phương án nội bộ.
4. Chuẩn bị dữ liệu, hạ tầng và quyền.
5. Kiểm thử xuất/nhập và chuyển đổi.
6. Chạy song song và nghiệm thu nghiệp vụ.
7. Cutover và giám sát tăng cường.
8. Thu hồi quyền và kết nối cũ.
9. Trả lại tài sản, xóa dữ liệu và xác nhận.
10. Đóng hợp đồng, lưu bằng chứng và rút kinh nghiệm.

Tiêu chí thành công cần đo được, ví dụ:

- Dịch vụ đích đáp ứng yêu cầu chức năng và bảo mật.
- Dữ liệu thuộc phạm vi được chuyển và đối chiếu.
- Không còn giao dịch hoặc tác vụ quan trọng bị bỏ sót.
- RTO/RPO và mức gián đoạn được đáp ứng hoặc có phê duyệt.
- Quyền truy cập cũ đã được thu hồi.
- Dữ liệu được trả lại, lưu giữ hoặc xóa theo yêu cầu.
- Tài sản và tài liệu đã bàn giao.
- Các nghĩa vụ hợp đồng đã được đóng hoặc chuyển sang đầu mối chịu trách nhiệm.

Không nên đóng dự án chỉ vì ngày chấm dứt hợp đồng đã đến. Cần xác minh các tiêu chí hoàn tất và xử lý các hạng mục còn tồn đọng.

## 25. Kiểm thử và diễn tập exit plan

Một kế hoạch chưa được kiểm thử có thể chứa giả định sai về dữ liệu, quyền, thời gian hoặc khả năng hỗ trợ của nhà cung cấp.

Các hình thức kiểm thử:

- Tabletop exercise với tình huống nhà cung cấp ngừng hoạt động.
- Thử xuất dữ liệu và kiểm tra khả năng nhập vào hệ thống đích.
- Diễn tập chuyển đổi một nhóm người dùng hoặc workload.
- Kiểm thử phục hồi từ bản sao lưu độc lập.
- Kiểm tra danh sách quyền và quy trình thu hồi.
- Diễn tập liên lạc khi nhà cung cấp không phản hồi.
- Kiểm tra quy trình xóa và xác nhận dữ liệu.
- Kiểm thử khả năng vận hành khi dịch vụ cũ bị cô lập.

Cần xác định mục tiêu, phạm vi, người tham gia, điều kiện an toàn, kết quả mong đợi và tiêu chí dừng. Không thực hiện thử nghiệm phá hủy hoặc gây gián đoạn trên môi trường sản xuất nếu chưa có phê duyệt và phương án bảo vệ.

Kết quả diễn tập phải tạo ra hành động khắc phục, chủ sở hữu và thời hạn. Kế hoạch cần được cập nhật sau mỗi lần kiểm thử hoặc sự cố thực tế.

## 26. Quản lý rủi ro trong giai đoạn chuyển tiếp

Giai đoạn chuyển tiếp có thể là thời điểm rủi ro cao vì hai môi trường cùng hoạt động, dữ liệu được sao chép và quyền truy cập được mở rộng cho nhóm triển khai.

Rủi ro có thể gồm:

- Dữ liệu bị lệch giữa hệ thống cũ và mới.
- Giao dịch bị xử lý hai lần hoặc bị bỏ sót.
- Quyền truy cập tạm thời không được thu hồi.
- Kênh truyền dữ liệu bị cấu hình sai.
- Bản sao dữ liệu tồn tại ngoài phạm vi.
- Nhà cung cấp cũ tiếp tục truy cập sau cutover.
- Đội vận hành không rõ hệ thống nào là nguồn dữ liệu chính.
- Quy trình khẩn cấp không hoạt động khi chuyển đổi thất bại.

Biện pháp quản lý:

- Xác định system of record ở từng giai đoạn.
- Giới hạn quyền tạm thời và đặt ngày hết hạn.
- Ghi log hoạt động chuyển đổi.
- Đối chiếu dữ liệu trước và sau mỗi đợt.
- Thiết lập cửa sổ cutover và tiêu chí go/no-go.
- Có người trực và cơ chế escalation.
- Giám sát tăng cường sau chuyển đổi.
- Thu hồi quyền và kết nối không còn cần thiết.

Cần đánh giá residual risk trong giai đoạn này riêng với rủi ro của môi trường đích sau khi ổn định.

## 27. Xử lý tình huống nhà cung cấp không hợp tác

Trong emergency exit hoặc tranh chấp, nhà cung cấp có thể không cung cấp dữ liệu, chậm bàn giao hoặc hạn chế quyền truy cập. Kế hoạch cần xác định phương án dự phòng dựa trên quyền hợp đồng và khả năng kỹ thuật.

Các biện pháp chuẩn bị:

- Duy trì bản sao dữ liệu hoặc cấu hình theo chính sách.
- Lưu trữ độc lập các log và bằng chứng trọng yếu.
- Kiểm tra định kỳ khả năng xuất dữ liệu.
- Giữ bản sao tài liệu vận hành và sơ đồ tích hợp.
- Xác định quyền truy cập khẩn cấp hợp pháp.
- Quy định hỗ trợ chuyển đổi trong hợp đồng.
- Xác định đầu mối pháp lý và quy trình tranh chấp.
- Chuẩn bị nhà cung cấp hoặc phương án thay thế.
- Xác định dữ liệu nào cần ưu tiên bảo toàn.

Không được truy cập trái phép hệ thống của nhà cung cấp hoặc tự ý lấy dữ liệu ngoài phạm vi quyền. Khi quyền truy cập bị tranh chấp, cần phối hợp pháp chế và sử dụng cơ chế hợp đồng, pháp lý phù hợp.

## 28. Đóng quan hệ và xác nhận hoàn tất

Sau khi dịch vụ đã chuyển đổi, tổ chức cần xác nhận mọi nghĩa vụ kết thúc đã được thực hiện hoặc có người chịu trách nhiệm xử lý phần còn lại.

Danh sách đóng quan hệ có thể gồm:

- Dịch vụ cũ đã ngừng hoặc được giới hạn theo kế hoạch.
- Người dùng và tài khoản nhà cung cấp đã bị thu hồi.
- API key, token, chứng thư và khóa liên quan đã được xử lý.
- Kết nối mạng, VPN và tích hợp đã được đóng.
- Dữ liệu đã được trả lại, lưu giữ hoặc xóa.
- Nhà thầu phụ đã xác nhận xử lý dữ liệu và quyền truy cập.
- Thiết bị, thẻ và tài sản đã được trả.
- Giấy phép và quyền sử dụng đã được kết thúc hoặc chuyển giao.
- Log, bằng chứng và hồ sơ cần lưu đã được bảo toàn.
- Hóa đơn, phí chấm dứt và nghĩa vụ thương mại đã được đối soát.
- Phát hiện và hành động tồn đọng có chủ sở hữu.
- Risk register, vendor register và CMDB đã được cập nhật.

Việc đóng quan hệ cần có người xác nhận độc lập phù hợp với mức trọng yếu. Nếu còn ngoại lệ, cần ghi rõ phạm vi, lý do, thời hạn và cấp phê duyệt.

## 29. Quản lý dữ liệu còn phải lưu giữ

Một số dữ liệu không thể xóa ngay sau khi kết thúc dịch vụ vì nghĩa vụ pháp lý, thuế, hợp đồng, điều tra hoặc legal hold. Việc lưu giữ cần có kiểm soát.

Cần ghi:

- Loại dữ liệu và căn cứ lưu giữ.
- Chủ sở hữu và người có quyền truy cập.
- Mục đích lưu giữ và thời hạn.
- Vị trí lưu trữ và bên đang giữ dữ liệu.
- Biện pháp bảo vệ và ghi log.
- Điều kiện giải phóng legal hold.
- Ngày đánh giá lại và thời điểm xóa.
- Bằng chứng xóa sau khi hết nghĩa vụ.

Không nên để dữ liệu lưu trữ trong tài khoản dịch vụ đang hoạt động hoặc quyền truy cập rộng của nhà cung cấp cũ. Dữ liệu cần được chuyển vào môi trường có chủ sở hữu và kiểm soát phù hợp.

## 30. Bằng chứng và hồ sơ exit

Hồ sơ exit cần cho phép người rà soát hiểu vì sao quyết định thoát được đưa ra, công việc nào đã thực hiện và các nghĩa vụ đã được xử lý thế nào.

Bằng chứng có thể gồm:

| Nhóm | Ví dụ |
|---|---|
| Quyết định | Biên bản phê duyệt, trigger, đánh giá rủi ro |
| Phạm vi | Danh mục dịch vụ, dữ liệu, tài sản và phụ thuộc |
| Hợp đồng | Thông báo chấm dứt, điều khoản hỗ trợ, đối soát |
| Chuyển dữ liệu | Báo cáo export/import, checksum, đối chiếu |
| Chuyển dịch vụ | Kết quả kiểm thử, cutover, rollback và nghiệm thu |
| Truy cập | Danh sách tài khoản, log thu hồi, xác nhận luân chuyển bí mật |
| Tài sản | Biên bản trả thiết bị, tài liệu và giấy phép |
| Xóa dữ liệu | Chứng thư hoặc xác nhận xóa, ngoại lệ lưu giữ |
| Nhà thầu phụ | Xác nhận xử lý dữ liệu và thu hồi quyền |
| Đóng quan hệ | Checklist, biên bản đóng, hành động còn lại |

Mỗi bằng chứng nên có Evidence ID, nguồn, timestamp, người thu thập, phạm vi, vị trí lưu và quyền truy cập. Cần bảo vệ bằng chứng khỏi sửa đổi trái phép và lưu theo thời hạn áp dụng.

## 31. Chỉ số đánh giá mức sẵn sàng exit

Có thể theo dõi mức độ sẵn sàng trước khi xảy ra sự kiện thoát.

| Chỉ số | Ý nghĩa |
|---|---|
| Exit plan coverage | Tỷ lệ nhà cung cấp trọng yếu có kế hoạch exit được phê duyệt |
| Exit plan review currency | Tỷ lệ kế hoạch còn được rà soát đúng hạn |
| Data export test success | Tỷ lệ thử xuất dữ liệu đạt yêu cầu |
| Data portability coverage | Tỷ lệ dữ liệu trọng yếu có định dạng và phương án chuyển |
| Tested exit time | Thời gian thoát đã được kiểm thử |
| Alternative readiness | Mức sẵn sàng của phương án thay thế |
| Access revocation completion | Tỷ lệ quyền cũ được thu hồi và xác minh |
| Data deletion evidence coverage | Tỷ lệ phạm vi dữ liệu có bằng chứng xử lý |
| Open exit dependencies | Số phụ thuộc chưa có phương án |
| Exit action overdue | Số hành động exit quá hạn |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng và hành động. Không nên đánh giá sẵn sàng chỉ bằng tỷ lệ tài liệu đã có; cần tính đến kết quả thử nghiệm thực tế.

## 32. Quy trình quản lý vendor exit plan

Một quy trình có thể triển khai theo các bước:

1. Xác định nhà cung cấp, dịch vụ và mức độ trọng yếu.
2. Xác định trigger, mục tiêu và thẩm quyền quyết định.
3. Lập bản đồ dữ liệu, tài sản, quyền và phụ thuộc.
4. Chọn chiến lược thoát và phương án thay thế.
5. Xác định yêu cầu hợp đồng, pháp lý, quyền riêng tư và lưu giữ.
6. Lập kế hoạch chuyển dữ liệu, dịch vụ và tri thức.
7. Thiết kế cutover, rollback và phương án duy trì nghiệp vụ.
8. Kiểm thử khả năng xuất dữ liệu, phục hồi và chuyển đổi.
9. Thực hiện chuyển đổi, giám sát và nghiệm thu.
10. Thu hồi quyền, kết nối và tài sản.
11. Trả lại, lưu giữ hoặc xóa dữ liệu và thu thập bằng chứng.
12. Đóng hợp đồng, cập nhật hồ sơ và rút kinh nghiệm.

~~~mermaid
flowchart TD
    A[Trigger exit] --> B[Phê duyệt và xác định phạm vi]
    B --> C[Lập bản đồ dịch vụ, dữ liệu và phụ thuộc]
    C --> D[Chọn chiến lược và phương án thay thế]
    D --> E[Chuẩn bị dữ liệu, hệ thống và hợp đồng]
    E --> F[Kiểm thử và diễn tập]
    F --> G{Đạt tiêu chí go/no-go?}
    G -->|Không| H[Khắc phục hoặc kích hoạt phương án dự phòng]
    H --> F
    G -->|Có| I[Cutover và duy trì dịch vụ]
    I --> J[Đối chiếu dữ liệu và nghiệm thu]
    J --> K[Thu hồi quyền và kết nối cũ]
    K --> L[Trả lại, lưu giữ hoặc xóa dữ liệu]
    L --> M[Đóng hợp đồng và lưu bằng chứng]
~~~

Quy trình cần có checkpoint rõ ràng. Không chuyển sang bước tiếp theo nếu dữ liệu chưa được đối chiếu, hệ thống đích chưa đạt tiêu chí hoặc quyền truy cập cũ chưa có phương án kiểm soát.

## 33. Ví dụ thực hành: Thoát nhà cung cấp SaaS CRM

Một tổ chức quyết định chuyển CRM sang nền tảng khác khi hợp đồng hiện tại hết hạn. CRM lưu dữ liệu khách hàng, lịch sử tương tác, tệp đính kèm, workflow và tích hợp với hệ thống bán hàng.

**Phạm vi:** kiểm kê bản ghi khách hàng, lịch sử giao dịch, tệp, metadata, quyền, API, workflow, báo cáo, log và nhà thầu phụ.

**Chuẩn bị:** xác định hệ thống CRM mới, định dạng xuất, mapping trường dữ liệu, quyền truy cập và thời gian chạy song song. Thử xuất một tập dữ liệu mẫu và kiểm tra quan hệ bản ghi, tệp đính kèm, múi giờ và quyền.

**Chuyển đổi:** chốt thời điểm đồng bộ, xuất dữ liệu cuối, nhập vào hệ thống mới, đối chiếu số lượng và giá trị kiểm soát, kiểm thử workflow và tích hợp. Người dùng nghiệp vụ xác nhận các chức năng trọng yếu.

**Cutover:** chuyển người dùng và tích hợp sang hệ thống mới. Theo dõi lỗi đăng nhập, giao dịch, báo cáo và đồng bộ. Giữ phương án rollback trong khoảng thời gian được phê duyệt.

**Đóng:** thu hồi tài khoản nhà cung cấp, API key và kết nối; yêu cầu trả lại hoặc xóa dữ liệu; xác minh bản sao tại nhà thầu phụ; lưu bằng chứng và đóng hợp đồng.

Nếu một phần dữ liệu phải lưu vì nghĩa vụ, tổ chức chuyển phần đó vào kho lưu trữ có quyền truy cập hạn chế và thời hạn rõ ràng.

## 34. Ví dụ thực hành: Thoát SOC thuê ngoài sau sự cố nghiêm trọng

Một tổ chức cần rời nhà cung cấp SOC sau khi phát hiện quyền truy cập của nhà cung cấp bị xâm phạm. SOC đang có quyền truy cập SIEM, EDR, hệ thống ticket và một số công cụ phản ứng.

**Ưu tiên khẩn cấp:**

1. Kích hoạt chỉ huy sự cố và cơ chế quyết định khẩn cấp.
2. Cô lập hoặc giới hạn quyền truy cập của nhà cung cấp theo phương án đã phê duyệt.
3. Bảo toàn log, ticket, phiên truy cập và bằng chứng điều tra.
4. Xoay vòng thông tin xác thực, token, chứng thư và khóa có nguy cơ bị lộ.
5. Chuyển giám sát sang đội nội bộ hoặc nhà cung cấp dự phòng.
6. Xác minh các nguồn log và cảnh báo vẫn hoạt động.
7. Thu hồi quyền của nhân viên và nhà thầu phụ cũ.
8. Đánh giá dữ liệu điều tra, bản sao và hồ sơ cần lưu giữ.
9. Thực hiện điều khoản thông báo, phối hợp và chấm dứt phù hợp.
10. Rà soát residual risk và kiểm thử hoạt động của SOC thay thế.

Không nên xóa log hoặc tài khoản trước khi bảo toàn bằng chứng và xác định cách duy trì giám sát. Thứ tự hành động cần được điều phối bởi incident commander và các vai trò có thẩm quyền.

## 35. Những sai lầm thường gặp

- Chỉ ghi ngày hết hạn hợp đồng mà không có kế hoạch chuyển đổi.
- Chờ đến khi xảy ra sự cố mới kiểm tra khả năng xuất dữ liệu.
- Không lập bản đồ API, tài khoản dịch vụ và tích hợp.
- Chỉ chuyển dữ liệu chính mà bỏ metadata, log và tệp đính kèm.
- Coi upload thành công là bằng chứng dữ liệu đã đầy đủ.
- Không xác định RTO/RPO và tiêu chí go/no-go.
- Không có phương án rollback hoặc xử lý giao dịch phát sinh.
- Thu hồi quyền quá sớm gây gián đoạn hoặc quá muộn tạo truy cập tồn dư.
- Quên tài khoản dịch vụ, API key, chứng thư và quyền nhà thầu phụ.
- Chỉ nhận xác nhận xóa chung mà không xác định phạm vi và ngoại lệ.
- Xóa dữ liệu khi đang có legal hold hoặc nghĩa vụ lưu giữ.
- Không kiểm thử exit plan và phương án dự phòng.
- Không có người chịu trách nhiệm cho phần việc còn tồn đọng.
- Đóng hợp đồng trước khi xác minh tài sản, dữ liệu và quyền đã xử lý.

## 36. Danh sách tự rà soát vendor exit plan

| Câu hỏi | Bằng chứng hoặc hành động cần có |
|---|---|
| Dịch vụ và mức trọng yếu đã được xác định chưa? | Vendor register, BIA và Service ID |
| Trigger và thẩm quyền quyết định có rõ không? | Ma trận trigger, approval và escalation |
| Phụ thuộc trực tiếp/gián tiếp đã được lập bản đồ chưa? | Kiến trúc, API, dữ liệu và subcontractor map |
| Có chiến lược và phương án thay thế không? | Exit strategy, vendor thay thế hoặc phương án nội bộ |
| Dữ liệu cần chuyển, lưu giữ hoặc xóa đã được kiểm kê chưa? | Data inventory và retention requirements |
| Đã thử xuất và nhập dữ liệu chưa? | Kết quả portability test và đối chiếu |
| Có kế hoạch cutover và rollback không? | Runbook, go/no-go và điều kiện quay lui |
| RTO/RPO và mức gián đoạn có được xác định không? | BIA, SLA và tiêu chí nghiệm thu |
| Quyền truy cập và bí mật có kế hoạch thu hồi không? | Access inventory, rotation và revocation checklist |
| Nhà thầu phụ có nằm trong phạm vi không? | Subcontractor register và xác nhận xử lý |
| Trả lại và xóa dữ liệu có bằng chứng không? | Certificate, log, ngoại lệ và legal hold |
| Tài sản và tri thức đã được bàn giao chưa? | Biên bản bàn giao, tài liệu và đào tạo |
| Hợp đồng có hỗ trợ exit không? | Điều khoản thông báo, portability và transition assistance |
| Exit plan đã được kiểm thử chưa? | Tabletop, migration test hoặc failover exercise |
| Có hồ sơ đóng và người chịu trách nhiệm không? | Closure checklist, residual risk và sign-off |

## 37. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích vai trò của vendor exit plan trong quản trị rủi ro bên thứ ba.
2. Phân biệt exit plan với chấm dứt hợp đồng, business continuity và disaster recovery.
3. Xác định phạm vi, trigger và thẩm quyền quyết định exit.
4. Phân biệt planned exit và emergency exit.
5. Lập bản đồ dịch vụ, dữ liệu, tài sản, quyền và phụ thuộc.
6. Đánh giá data portability, tính đầy đủ và toàn vẹn khi chuyển dữ liệu.
7. Thiết kế cutover, rollback và phương án duy trì hoạt động.
8. Thu hồi quyền truy cập, tài khoản dịch vụ và thông tin xác thực.
9. Quản lý nhà thầu phụ, trả lại, lưu giữ và xóa dữ liệu.
10. Xây dựng bằng chứng đóng quan hệ và theo dõi residual risk.
11. Kiểm thử mức sẵn sàng exit và cải thiện kế hoạch theo kết quả.

Vendor exit plan giúp tổ chức duy trì quyền kiểm soát khi quan hệ với nhà cung cấp thay đổi hoặc kết thúc. Khi trigger, thẩm quyền, dữ liệu, phụ thuộc, chuyển đổi, thu hồi quyền và nghĩa vụ sau chấm dứt được chuẩn bị rõ ràng, tổ chức có thể giảm gián đoạn, bảo vệ tài sản và chứng minh việc rời nhà cung cấp đã được thực hiện có trách nhiệm.
