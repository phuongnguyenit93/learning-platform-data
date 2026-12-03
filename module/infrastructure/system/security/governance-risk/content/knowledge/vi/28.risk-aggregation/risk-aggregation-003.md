# Concentration risk

Concentration risk (rủi ro tập trung) là nguy cơ tổ chức chịu tổn thất lớn hoặc gián đoạn diện rộng vì nhiều tài sản, quy trình, dịch vụ hoặc hoạt động cùng phụ thuộc vào một nguồn, một nhà cung cấp, một công nghệ, một địa điểm, một nhóm nhân sự hoặc một biện pháp kiểm soát. Khi điểm phụ thuộc chung gặp sự cố, nhiều phần của tổ chức có thể bị ảnh hưởng đồng thời.

Trong module **SECURITY_GOVERNANCE_RISK**, rủi ro tập trung cần được xem xét khi tổng hợp các hồ sơ rủi ro và đánh giá mức phụ thuộc giữa tài sản, nhà cung cấp, nền tảng công nghệ, dữ liệu và kiểm soát. Một rủi ro riêng lẻ có thể được đánh giá thấp hoặc trung bình, nhưng tổng mức phơi lộ có thể trở nên nghiêm trọng khi nhiều dịch vụ trọng yếu cùng dựa vào một thành phần. Mục tiêu là nhận diện điểm tập trung, hiểu kịch bản tác động đồng thời, xác lập ngưỡng và giảm sự phụ thuộc đến mức phù hợp với khẩu vị rủi ro.

## 1. Hiểu đúng rủi ro tập trung

Rủi ro tập trung xuất hiện khi tổ chức tích lũy nhiều mức phơi lộ tại một điểm hoặc một nhóm yếu tố có khả năng cùng thất bại. Điểm tập trung có thể là nhà cung cấp, vùng địa lý, nền tảng đám mây, dịch vụ định danh, đường truyền, công nghệ, dữ liệu, nhân sự chủ chốt hoặc một kiểm soát dùng chung.

Ví dụ, một doanh nghiệp có nhiều ứng dụng nghiệp vụ nhưng tất cả đều dùng chung một dịch vụ định danh. Nếu dịch vụ này ngừng hoạt động hoặc bị chiếm quyền, nhiều ứng dụng có thể đồng thời không thể đăng nhập hoặc bị truy cập trái phép. Mỗi ứng dụng có thể có đánh giá rủi ro riêng, nhưng sự phụ thuộc chung tạo ra rủi ro tập trung ở cấp tổ chức.

Rủi ro tập trung không chỉ liên quan đến số lượng. Tổ chức có thể có nhiều nhà cung cấp nhưng vẫn tập trung nếu phần lớn dịch vụ quan trọng nằm ở một nhà cung cấp duy nhất. Ngược lại, một nhà cung cấp nhỏ có thể không tạo ra rủi ro tập trung đáng kể nếu dịch vụ không trọng yếu, có phương án thay thế khả thi và không có phụ thuộc dây chuyền.

Câu hỏi trọng tâm là: **Nếu một nguồn hoặc thành phần chung gặp sự cố, bao nhiêu tài sản, quy trình và mục tiêu của tổ chức có thể bị ảnh hưởng cùng lúc?**

## 2. Phân biệt concentration risk với risk aggregation

Risk aggregation (tổng hợp rủi ro) là hoạt động kết hợp thông tin từ nhiều hồ sơ để hiểu mức rủi ro ở cấp danh mục, đơn vị hoặc toàn tổ chức. Concentration risk là một dạng phơi lộ trong đó các rủi ro hoặc tài sản có mức phụ thuộc chung, có thể khiến tổn thất tập trung hoặc xảy ra đồng thời.

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Risk aggregation | Tổng hợp nhiều hồ sơ rủi ro để có góc nhìn cấp cao | Tổng hợp rủi ro theo đơn vị, tài sản hoặc nhóm tác động |
| Concentration risk | Nhiều mức phơi lộ tập trung vào một nguồn hoặc phụ thuộc chung | Nhiều hệ thống trọng yếu cùng phụ thuộc một nhà cung cấp đám mây |
| Correlated risk | Các rủi ro có xu hướng tăng hoặc xảy ra cùng nhau | Sự cố tại một nền tảng định danh làm tăng nguy cơ gián đoạn nhiều ứng dụng |
| Single point of failure | Một thành phần mà khi lỗi có thể làm mất chức năng quan trọng | Một đường truyền duy nhất kết nối trung tâm dữ liệu |
| Systemic risk | Sự cố có khả năng lan rộng và ảnh hưởng nhiều tổ chức hoặc hệ thống trong một hệ sinh thái | Sự cố diện rộng tại nhà cung cấp hạ tầng dùng chung |

Tổng hợp rủi ro giúp nhìn thấy quy mô và cấu trúc danh mục. Phân tích tập trung giúp phát hiện phần danh mục dễ bị ảnh hưởng bởi cùng một cú sốc. Hai hoạt động cần được thực hiện cùng nhau nhưng không nên dùng thay thế cho nhau.

## 3. Vì sao rủi ro tập trung quan trọng trong an toàn thông tin?

Hệ thống hiện đại thường sử dụng nền tảng dùng chung để giảm chi phí và đơn giản hóa vận hành. Một nhà cung cấp có thể hỗ trợ lưu trữ, định danh, giám sát, sao lưu và xử lý dữ liệu cho nhiều dịch vụ. Việc dùng chung tạo ra hiệu quả, nhưng cũng có thể làm tăng mức ảnh hưởng khi thành phần chung gặp sự cố.

Rủi ro tập trung có thể làm:

- Nhiều dịch vụ ngừng hoạt động cùng lúc.
- Một tài khoản hoặc điểm quản trị có thể mở rộng phạm vi truy cập đến nhiều hệ thống.
- Một lỗi cấu hình lan rộng qua nhiều môi trường.
- Một nhà cung cấp không thể đáp ứng yêu cầu phục hồi cho nhiều khách hàng hoặc dịch vụ cùng lúc.
- Một sự cố tại một khu vực địa lý ảnh hưởng đồng thời hạ tầng chính và dự phòng.
- Một nhóm chuyên gia hoặc người phê duyệt trở thành nút thắt trong ứng phó và phục hồi.
- Nhiều kiểm soát cùng mất hiệu lực vì phụ thuộc vào một nền tảng hoặc nguồn dữ liệu chung.

Rủi ro có thể xuất hiện cả trong thiết kế kiến trúc lẫn mô hình vận hành. Vì vậy, chỉ kiểm kê số lượng nhà cung cấp hoặc hệ thống là chưa đủ; cần hiểu phụ thuộc, quyền kiểm soát, khả năng thay thế và mức độ ảnh hưởng.

## 4. Các chiều tập trung thường gặp

Rủi ro tập trung có thể xuất hiện theo nhiều chiều. Một hồ sơ thường có nhiều chiều cùng lúc.

| Chiều tập trung | Dấu hiệu | Ví dụ |
|---|---|---|
| Nhà cung cấp | Nhiều dịch vụ hoặc dữ liệu phụ thuộc một bên | Phần lớn ứng dụng nghiệp vụ chạy trên cùng một nhà cung cấp SaaS |
| Nền tảng/công nghệ | Nhiều hệ thống dùng chung một công nghệ hoặc phiên bản | Nhiều máy chủ cùng sử dụng một thành phần phần mềm có lỗ hổng |
| Hạ tầng/địa lý | Dự phòng cùng nằm trong vùng hoặc địa điểm có chung rủi ro | Trung tâm chính và dự phòng cùng chịu ảnh hưởng bởi một khu vực thiên tai |
| Danh tính và quyền quản trị | Nhiều hệ thống phụ thuộc một dịch vụ định danh hoặc tài khoản quản trị | Một tài khoản đặc quyền có quyền trên nhiều môi trường |
| Dữ liệu và lưu trữ | Nhiều bản dữ liệu hoặc dịch vụ cùng nằm trên một nền tảng | Bản sao lưu và dữ liệu sản xuất cùng chịu quyền xóa của một tài khoản |
| Mạng và kết nối | Nhiều dịch vụ dùng chung một đường truyền hoặc điểm kết nối | Một tuyến WAN duy nhất phục vụ nhiều chi nhánh |
| Nhân sự và tri thức | Một người hoặc nhóm nhỏ nắm kiến thức không thể thay thế | Chỉ một quản trị viên hiểu cách phục hồi hệ thống trọng yếu |
| Kiểm soát | Nhiều rủi ro phụ thuộc cùng một kiểm soát | Nhiều hệ thống chỉ dựa vào một công cụ giám sát hoặc một quy trình phê duyệt |
| Quy trình nghiệp vụ | Nhiều hoạt động dựa vào cùng một quy trình hoặc trung tâm xử lý | Nhiều kênh bán hàng phụ thuộc một hệ thống thanh toán |

Tổ chức nên xác định các chiều quan trọng theo kiến trúc và mục tiêu của mình. Không cần tạo một nhóm taxonomy mới cho mọi chi tiết; có thể lưu các thuộc tính và quan hệ để lọc, phân tích và báo cáo.

## 5. Nhận diện điểm phụ thuộc chung

Điểm phụ thuộc chung là thành phần hoặc nguồn lực mà nhiều tài sản, dịch vụ hay quy trình cùng cần để hoạt động. Điểm phụ thuộc có thể là kỹ thuật, tổ chức, hợp đồng hoặc địa lý.

Các nguồn thông tin hữu ích:

- Sơ đồ kiến trúc ứng dụng và hạ tầng.
- Danh mục tài sản, dịch vụ và nhà cung cấp.
- Sơ đồ luồng dữ liệu và tích hợp.
- Danh sách dịch vụ định danh, DNS, mạng, lưu trữ và giám sát.
- Danh sách tài khoản đặc quyền và quan hệ tin cậy.
- Hồ sơ BIA và các quy trình trọng yếu.
- Hợp đồng, SLA, thỏa thuận xử lý dữ liệu và danh sách nhà thầu phụ.
- Kết quả diễn tập khôi phục, kiểm thử dự phòng và báo cáo sự cố.
- Hồ sơ nhân sự chủ chốt, lịch trực và kế hoạch thay thế.

Khi lập bản đồ, cần xác định cả phụ thuộc trực tiếp và gián tiếp. Một ứng dụng có thể không kết nối trực tiếp với nhà cung cấp DNS nhưng vẫn cần DNS để người dùng truy cập. Một hệ thống dự phòng có thể dùng tài khoản quản trị riêng nhưng vẫn phụ thuộc cùng dịch vụ định danh để xác thực.

Không nên chỉ dựa vào sơ đồ kiến trúc cũ. Cần xác minh với nhóm vận hành, chủ sở hữu hệ thống và nhà cung cấp để biết cấu hình thực tế, các ngoại lệ và thay đổi chưa cập nhật.

## 6. Xây dựng bản đồ phụ thuộc

Bản đồ phụ thuộc thể hiện các quan hệ giữa dịch vụ nghiệp vụ, hệ thống, tài sản, nhà cung cấp và thành phần dùng chung. Bản đồ giúp trả lời thành phần nào là điểm tập trung và hậu quả có thể lan đến đâu.

Một cách mô hình hóa đơn giản:

~~~mermaid
flowchart TD
    A[Quy trình bán hàng] --> B[Ứng dụng thương mại điện tử]
    C[Quy trình chăm sóc khách hàng] --> D[CRM]
    E[Quy trình thanh toán] --> F[Cổng thanh toán]
    B --> G[Dịch vụ định danh chung]
    D --> G
    F --> H[Nền tảng tích hợp]
    B --> H
    D --> H
    G --> I[Nhà cung cấp Identity SaaS]
    H --> J[Nhà cung cấp Cloud]
    B --> J
    D --> J
    F --> K[Nhà cung cấp thanh toán]
~~~

Sơ đồ cho thấy một nhà cung cấp định danh hoặc nền tảng đám mây có thể ảnh hưởng nhiều dịch vụ. Khi đánh giá, cần bổ sung thông tin về mức độ trọng yếu, phương án dự phòng, thời gian phục hồi và khả năng chuyển đổi.

Một bản đồ tốt nên ghi:

- Thành phần hoặc nhà cung cấp.
- Dịch vụ và quy trình phụ thuộc.
- Mức độ quan trọng của từng dịch vụ.
- Quan hệ trực tiếp và gián tiếp.
- Vùng địa lý và môi trường triển khai.
- Quyền quản trị và cơ chế xác thực.
- Phương án dự phòng và tính độc lập.
- Chủ sở hữu, người cập nhật và ngày xác minh.

## 7. Đánh giá mức độ tập trung theo nhà cung cấp

Rủi ro nhà cung cấp tập trung xuất hiện khi nhiều dịch vụ trọng yếu, dữ liệu hoặc chức năng phụ thuộc vào một nhà cung cấp hoặc một nhóm nhà cung cấp có cùng điểm yếu.

Cần xem xét:

- Tỷ lệ dịch vụ trọng yếu do từng nhà cung cấp hỗ trợ.
- Tỷ lệ dữ liệu nhạy cảm được xử lý hoặc lưu trữ tại từng bên.
- Số lượng quy trình nghiệp vụ bị ảnh hưởng nếu nhà cung cấp ngừng hoạt động.
- Mức độ khó khăn khi chuyển sang nhà cung cấp khác.
- Thời gian và chi phí thoát khỏi dịch vụ.
- Mức độ phụ thuộc vào nhà thầu phụ hoặc nền tảng hạ tầng phía sau.
- Khả năng nhà cung cấp hỗ trợ nhiều khách hàng trong sự cố diện rộng.
- Khả năng truy xuất và lấy lại dữ liệu khi hợp đồng kết thúc.

Một nhà cung cấp có thị phần lớn không tự động là rủi ro không thể chấp nhận. Cần đánh giá khả năng phục hồi, năng lực tài chính, bảo đảm dịch vụ, kiến trúc dự phòng, minh bạch về nhà thầu phụ và kế hoạch thoát dịch vụ.

Đa dạng hóa nhà cung cấp cũng có chi phí. Việc sử dụng nhiều nền tảng có thể tăng độ phức tạp, tạo thêm bề mặt tấn công, làm khó tích hợp và tăng yêu cầu kỹ năng. Mục tiêu là giảm mức phụ thuộc nguy hiểm, không phải tăng số lượng nhà cung cấp bằng mọi giá.

## 8. Đánh giá tập trung công nghệ và nền tảng

Nhiều hệ thống có thể cùng phụ thuộc một công nghệ, thư viện, hệ điều hành, nền tảng container, dịch vụ định danh hoặc công cụ bảo mật. Một lỗ hổng hoặc lỗi trong thành phần chung có thể ảnh hưởng nhiều tài sản cùng lúc.

Các câu hỏi cần đặt ra:

- Có bao nhiêu hệ thống dùng chung thành phần hoặc phiên bản?
- Thành phần có được cập nhật và hỗ trợ không?
- Có cơ chế kiểm kê và theo dõi lỗ hổng xuyên suốt không?
- Một lỗi cấu hình có thể lan qua nhiều môi trường không?
- Có thể cô lập hoặc nâng cấp theo từng giai đoạn không?
- Có phương án tương thích hoặc thay thế khi thành phần bị khai tử không?
- Các hệ thống dự phòng có cùng công nghệ và cùng điểm yếu không?

Ví dụ, nhiều ứng dụng cùng sử dụng một thư viện xác thực. Nếu thư viện có lỗ hổng nghiêm trọng, tổ chức có thể phải xử lý đồng thời nhiều ứng dụng. Việc có nhiều ứng dụng riêng biệt không tạo ra đa dạng thực chất nếu chúng dùng cùng một thành phần dễ bị tổn thương.

## 9. Tập trung danh tính và quyền quản trị

Dịch vụ định danh tập trung giúp quản lý truy cập nhất quán nhưng có thể trở thành điểm tập trung rủi ro. Nếu tài khoản quản trị hoặc nền tảng định danh bị xâm phạm, phạm vi ảnh hưởng có thể vượt xa một ứng dụng.

Cần đánh giá:

- Số lượng hệ thống liên kết với một nhà cung cấp danh tính.
- Phạm vi quyền của tài khoản quản trị và tài khoản khẩn cấp.
- Cách bảo vệ khóa, token, chứng thư và thông tin xác thực.
- Mức độ phân tách giữa môi trường sản xuất, thử nghiệm và quản trị.
- Khả năng đăng nhập khi dịch vụ định danh chính không sẵn sàng.
- Quy trình thu hồi quyền và xử lý tài khoản bị xâm phạm.
- Khả năng giám sát hoạt động đặc quyền độc lập với nền tảng định danh.

Các biện pháp giảm tập trung có thể gồm tài khoản khẩn cấp được bảo vệ độc lập, phân tách quyền quản trị, xác thực tăng cường, giới hạn phạm vi tin cậy và diễn tập tình huống mất dịch vụ định danh. Tài khoản khẩn cấp cần được quản lý nghiêm ngặt, ghi nhật ký và kiểm tra sau khi sử dụng.

## 10. Tập trung địa lý và hạ tầng

Nhiều hệ thống có thể được triển khai ở các vùng hoặc trung tâm dữ liệu khác nhau nhưng vẫn có rủi ro địa lý chung. Ví dụ, hai địa điểm có thể cùng phụ thuộc một tuyến điện, một nhà mạng, một vùng thiên tai hoặc một khu vực pháp lý.

Khi đánh giá, cần xem xét:

- Khoảng cách và vùng rủi ro môi trường giữa địa điểm chính và dự phòng.
- Nguồn điện, mạng, nhà cung cấp viễn thông và tuyến kết nối.
- Rủi ro khí hậu, thiên tai, địa chính trị hoặc gián đoạn hạ tầng.
- Quy định về nơi lưu trữ và xử lý dữ liệu.
- Khả năng nhân sự tiếp cận địa điểm dự phòng.
- Công suất và khả năng phục hồi khi nhiều khách hàng cùng chuyển vùng.
- Mức độ độc lập của bản sao lưu, khóa và hệ thống quản trị.

Một trung tâm dữ liệu dự phòng cùng khu vực có thể hữu ích với lỗi phần cứng cục bộ nhưng không đủ bảo vệ trước sự cố diện rộng. Cần xác định kịch bản mà phương án dự phòng được thiết kế để xử lý, và những kịch bản vẫn nằm ngoài phạm vi.

## 11. Tập trung dữ liệu và sao lưu

Dữ liệu có thể tập trung tại một kho, một vùng lưu trữ hoặc một nền tảng quản trị. Điều này giúp quản lý nhất quán nhưng cũng có thể làm tăng hậu quả khi tài khoản, khóa hoặc nhà cung cấp bị xâm phạm.

Rủi ro tập trung dữ liệu có thể xuất hiện khi:

- Nhiều hệ thống gửi dữ liệu nhạy cảm về cùng một kho.
- Dữ liệu sản xuất và bản sao lưu cùng chịu một quyền quản trị.
- Các bản sao nằm cùng vùng hoặc cùng tài khoản.
- Khóa mã hóa được quản lý tập trung nhưng không có phương án khôi phục độc lập.
- Một nhà cung cấp có thể truy cập hoặc xóa nhiều bộ dữ liệu.
- Việc xuất dữ liệu hàng loạt không được giới hạn hoặc giám sát.

Cần đánh giá mức tập trung theo độ nhạy cảm, khả năng khôi phục, quyền truy cập, vị trí lưu trữ và phụ thuộc. Không nên coi số lượng bản sao là chỉ báo đủ về khả năng phục hồi; phải kiểm tra tính độc lập và khả năng khôi phục thực tế.

## 12. Tập trung nhân sự và tri thức

Một tổ chức có thể phụ thuộc quá nhiều vào một người hoặc nhóm nhỏ để vận hành hệ thống, phê duyệt thay đổi, quản lý khóa hoặc phục hồi sau sự cố. Khi người đó vắng mặt, rời tổ chức hoặc không thể tham gia, hoạt động có thể bị đình trệ.

Dấu hiệu tập trung nhân sự:

- Chỉ một người nắm quyền truy cập hoặc kiến thức quan trọng.
- Không có người thay thế đủ năng lực.
- Tài liệu vận hành thiếu hoặc lỗi thời.
- Quyền quản trị và phê duyệt tập trung ở một cá nhân.
- Các nhiệm vụ quan trọng không có phân tách hoặc rà soát độc lập.
- Nhà cung cấp chỉ có một đầu mối kỹ thuật hỗ trợ.

Biện pháp giảm thiểu có thể gồm đào tạo chéo, luân phiên nhiệm vụ, tài liệu hóa, quy trình bàn giao, quản lý tài khoản đặc quyền, người thay thế và diễn tập. Không nên giải quyết bằng cách chia sẻ tài khoản hoặc mật khẩu; cần cấp quyền riêng, ghi nhận hoạt động và bảo đảm truy xuất trách nhiệm.

## 13. Tập trung kiểm soát và điểm lỗi chung

Nhiều rủi ro có thể được giảm bằng cùng một kiểm soát. Nếu kiểm soát đó thất bại, nhiều hồ sơ rủi ro cùng tăng mức. Đây là rủi ro tập trung ở lớp bảo vệ.

Ví dụ:

- Nhiều ứng dụng dựa vào cùng một công cụ EDR.
- Nhiều hệ thống dùng chung một nền tảng SIEM hoặc dịch vụ thu thập log.
- Nhiều quy trình cần cùng một nhóm phê duyệt truy cập.
- Nhiều bản sao lưu phụ thuộc một tài khoản quản trị.
- Nhiều dịch vụ cùng dùng một dịch vụ DNS hoặc quản lý khóa.

Cần xem xét liệu các kiểm soát có độc lập hay cùng dựa trên một thành phần. Một tổ chức có nhiều lớp kiểm soát nhưng tất cả đều dựa vào cùng nguồn định danh hoặc cùng kênh giám sát vẫn có thể gặp lỗi chung.

Khi đánh giá hiệu lực kiểm soát, nên kiểm tra cả khả năng vận hành khi thành phần phụ thuộc không sẵn sàng. Ví dụ, quy trình ứng phó có thể cần hoạt động ngoại tuyến khi SIEM hoặc hệ thống email gặp sự cố.

## 14. Phân tích tương quan và sự cố đồng thời

Tương quan thể hiện xu hướng các rủi ro thay đổi hoặc xảy ra cùng nhau. Trong quản lý an toàn thông tin, tương quan có thể xuất phát từ một nguyên nhân chung, một nhà cung cấp, một lỗ hổng, một vùng địa lý hoặc một chiến dịch tấn công.

Ví dụ, một lỗ hổng trong thư viện dùng chung có thể khiến nhiều ứng dụng cùng dễ bị khai thác. Một sự cố tại nhà cung cấp đám mây có thể làm nhiều dịch vụ cùng ngừng hoạt động. Một tài khoản quản trị bị chiếm quyền có thể ảnh hưởng nhiều môi trường.

Cần phân biệt:

- **Tương quan do nguyên nhân chung:** cùng một sự kiện hoặc điểm yếu tác động nhiều tài sản.
- **Tương quan do phụ thuộc:** một thành phần bị lỗi khiến các dịch vụ phụ thuộc cùng gặp vấn đề.
- **Tương quan theo thời gian:** rủi ro tăng cùng lúc do chiến dịch tấn công, thay đổi môi trường hoặc sự kiện bên ngoài.
- **Tương quan do kiểm soát chung:** nhiều rủi ro cùng dựa vào một biện pháp bảo vệ.

Không nên kết luận hai rủi ro độc lập chỉ vì chúng thuộc hai nhóm taxonomy khác nhau. Cũng không nên giả định mọi rủi ro cùng nhà cung cấp sẽ xảy ra đồng thời; cần xây dựng kịch bản và căn cứ phù hợp.

## 15. Tổng hợp rủi ro mà không đếm trùng

Khi tổng hợp danh mục, tổ chức cần xác định liệu các hồ sơ có mô tả các sự kiện độc lập hay nhiều khía cạnh của cùng một sự kiện. Nếu cùng một sự cố có thể gây nhiều hậu quả, cộng toàn bộ giá trị tổn thất của từng hồ sơ có thể đếm trùng.

Ví dụ, một sự cố tại nhà cung cấp cloud có thể làm gián đoạn CRM, cổng thanh toán và hệ thống báo cáo. Nếu mỗi hồ sơ đều tính toàn bộ chi phí ứng phó chung, tổng tổn thất danh mục sẽ bị phóng đại.

Ngược lại, nếu chỉ giữ một hồ sơ cấp nhà cung cấp và bỏ qua tác động riêng của từng quy trình, tổ chức có thể đánh giá thiếu mức ảnh hưởng đến khách hàng, nghĩa vụ và hoạt động.

Cách làm phù hợp:

1. Xác định sự kiện gốc và các kịch bản con.
2. Phân biệt chi phí hoặc hậu quả chung với hậu quả riêng.
3. Liên kết các hồ sơ bằng quan hệ nguyên nhân, phụ thuộc hoặc sự kiện chung.
4. Xác định phạm vi cộng gộp và quy tắc loại trừ trùng lặp.
5. Báo cáo cả rủi ro cấp thành phần và tác động cấp tổ chức.
6. Ghi giả định, giới hạn và người xác nhận phương pháp.

Đối với tổn thất kỳ vọng, có thể cộng kỳ vọng của các khoản tổn thất riêng nếu các khoản được định nghĩa không trùng lặp. Sự phụ thuộc và tương quan vẫn rất quan trọng khi đánh giá khả năng nhiều tổn thất xảy ra cùng lúc, phân phối tổn thất tổng thể và các tình huống cực đoan. Không nên dùng tổng ALE như thể nó mô tả đầy đủ rủi ro đuôi hoặc tổn thất tối đa.

## 16. Đo lường mức độ tập trung

Có thể sử dụng nhiều chỉ báo định lượng và định tính. Không có một chỉ số duy nhất phù hợp cho mọi loại tập trung.

### Tỷ trọng phơi lộ

Tỷ trọng của một nhà cung cấp hoặc thành phần có thể được tính:

\[
\text{Tỷ trọng}_i =
\frac{\text{Phơi lộ tại thành phần } i}
{\text{Tổng phơi lộ trong phạm vi}}
\times 100\%
\]

Ví dụ, nếu 70 trong 100 dịch vụ trọng yếu phụ thuộc một nhà cung cấp, tỷ trọng theo số dịch vụ là 70%. Chỉ số này cần được diễn giải cùng mức độ quan trọng; 70% dịch vụ ít quan trọng không tương đương 70% quy trình trọng yếu.

### Tỷ trọng nhóm lớn nhất

Có thể theo dõi phần phơi lộ nằm ở nhà cung cấp lớn nhất hoặc nhóm thành phần lớn nhất. Chỉ số này dễ hiểu nhưng không phản ánh toàn bộ phân bố của phần còn lại.

### Chỉ số Herfindahl-Hirschman (HHI)

HHI là tổng bình phương tỷ trọng của từng nhóm trong một phạm vi:

\[
HHI = \sum_{i=1}^{n} s_i^2
\]

Trong đó \(s_i\) là tỷ trọng của nhóm \(i\), biểu diễn dưới dạng số thập phân. Nếu các nhóm có tỷ trọng bằng nhau, HHI thấp hơn; nếu một nhóm chiếm phần lớn, HHI cao hơn.

Ví dụ, bốn nhà cung cấp có tỷ trọng 40%, 30%, 20% và 10%:

\[
HHI = 0,4^2 + 0,3^2 + 0,2^2 + 0,1^2 = 0,30
\]

HHI chỉ là chỉ báo phân bố, không tự cho biết rủi ro có thể chấp nhận hay không. Tổ chức cần xác định phạm vi đo, đơn vị phơi lộ và ngưỡng nội bộ. Không nên áp dụng ngưỡng của ngành khác một cách máy móc.

### Số lượng phụ thuộc trọng yếu

Đếm số quy trình hoặc dịch vụ trọng yếu phụ thuộc vào một thành phần giúp xác định phạm vi ảnh hưởng. Có thể kết hợp trọng số theo mức độ quan trọng hoặc tác động BIA để tránh coi mọi dịch vụ như nhau.

## 17. Chọn đơn vị đo phù hợp

Tỷ trọng tập trung phụ thuộc vào đơn vị đo. Cùng một nhà cung cấp có thể chiếm 80% số ứng dụng nhưng chỉ xử lý 20% dữ liệu nhạy cảm; hoặc ngược lại.

Các đơn vị đo có thể gồm:

- Số lượng dịch vụ hoặc ứng dụng.
- Tỷ lệ quy trình nghiệp vụ trọng yếu.
- Khối lượng hoặc độ nhạy cảm của dữ liệu.
- Tỷ lệ giao dịch hoặc doanh thu phụ thuộc.
- Số tài sản và tài khoản quản trị.
- Tỷ lệ workload hoặc dung lượng hạ tầng.
- Số lượng kiểm soát dựa vào cùng một nền tảng.
- Thời gian và chi phí cần thiết để chuyển đổi nhà cung cấp.

Nên đo theo nhiều đơn vị khi rủi ro có nhiều khía cạnh. Cần ghi rõ mẫu số, phạm vi, thời điểm và cách tính để các kỳ báo cáo có thể so sánh.

Không nên dùng số lượng tài sản đơn thuần để đại diện cho mức độ rủi ro nếu các tài sản có mức quan trọng rất khác nhau. Có thể phân tầng trọng yếu hoặc sử dụng trọng số đã được phê duyệt, nhưng phải nêu rõ phương pháp.

## 18. Thiết lập ngưỡng và khẩu vị đối với rủi ro tập trung

Khẩu vị rủi ro tập trung thể hiện mức phụ thuộc mà tổ chức sẵn sàng duy trì. Ngưỡng có thể được đặt theo tỷ trọng, số lượng dịch vụ trọng yếu, thời gian chuyển đổi, mức phụ thuộc hoặc khả năng phục hồi.

Ví dụ về các giới hạn cần cân nhắc:

- Tỷ lệ dịch vụ trọng yếu tối đa được phụ thuộc một nhà cung cấp.
- Số quy trình thiết yếu có thể cùng phụ thuộc một vùng địa lý.
- Tỷ lệ dữ liệu nhạy cảm được lưu trữ trong một môi trường.
- Số tài khoản đặc quyền có quyền trên nhiều hệ thống.
- Thời gian tối đa để chuyển đổi khỏi một dịch vụ quan trọng.
- Số kiểm soát trọng yếu cùng phụ thuộc một nền tảng.
- Mức tồn tại của điểm lỗi đơn trong dịch vụ trọng yếu.

Các ngưỡng cần được xây dựng dựa trên BIA, năng lực phục hồi, chiến lược công nghệ, hợp đồng và khả năng thay thế. Không nên sao chép một tỷ lệ chung cho mọi tổ chức.

Khi vượt ngưỡng, cần xác định người nhận báo cáo, thời hạn đánh giá, biện pháp tạm thời và cấp có thẩm quyền quyết định. Nếu phụ thuộc liên quan nghĩa vụ bắt buộc hoặc an toàn con người, cần áp dụng quy tắc leo thang tương ứng.

## 19. Xây dựng kịch bản concentration risk

Kịch bản cần mô tả điểm tập trung, sự kiện kích hoạt, các thành phần bị ảnh hưởng và hậu quả ở cấp tổ chức.

Cấu trúc gợi ý:

**Điểm phụ thuộc chung → sự kiện hoặc nguyên nhân → dịch vụ/tài sản cùng bị ảnh hưởng → hậu quả dây chuyền → mục tiêu tổ chức bị tác động.**

Ví dụ:

> Nhiều ứng dụng trọng yếu cùng sử dụng một nhà cung cấp định danh. Nếu nhà cung cấp gặp sự cố diện rộng hoặc tài khoản quản trị bị chiếm quyền, người dùng có thể không truy cập được nhiều dịch vụ hoặc kẻ tấn công có thể mở rộng phạm vi truy cập, dẫn đến gián đoạn hoạt động và nguy cơ lộ dữ liệu trên nhiều quy trình.

Kịch bản cần ghi:

- Điểm tập trung và lý do nó quan trọng.
- Tài sản, quy trình và dịch vụ phụ thuộc.
- Sự kiện có thể kích hoạt.
- Phạm vi ảnh hưởng và mức độ lan truyền.
- Khả năng thay thế hoặc cô lập.
- Thời gian phục hồi và tổn thất có thể phát sinh.
- Kiểm soát hiện hữu và giới hạn.
- Chủ sở hữu rủi ro và các bên phối hợp.

Tránh mô tả chung như “phụ thuộc quá nhiều vào cloud”. Cần chỉ ra phụ thuộc nào, dịch vụ nào, hậu quả nào và kịch bản nào có thể làm phụ thuộc đó trở thành rủi ro.

## 20. Stress testing và phân tích kịch bản

Stress testing là việc kiểm tra khả năng chịu đựng của tổ chức trước một tình huống bất lợi nghiêm trọng. Với concentration risk, mục tiêu là hiểu điều gì xảy ra nếu điểm phụ thuộc lớn nhất hoặc nhiều thành phần liên quan cùng gặp sự cố.

Các kịch bản có thể gồm:

- Nhà cung cấp cloud chính ngừng hoạt động trên diện rộng.
- Dịch vụ định danh hoặc DNS dùng chung không sẵn sàng.
- Nhà cung cấp bị ransomware hoặc sự cố an toàn thông tin nghiêm trọng.
- Một vùng địa lý mất điện, mạng hoặc bị ảnh hưởng bởi thiên tai.
- Một lỗ hổng trong công nghệ dùng chung buộc tổ chức phải cô lập nhiều hệ thống.
- Nhân sự chủ chốt và người thay thế cùng không sẵn sàng.
- Nhà cung cấp bị mua lại, thay đổi điều khoản hoặc ngừng một dịch vụ quan trọng.
- Tổ chức cần chuyển dịch vụ trong thời gian ngắn hơn thời gian thoát dịch vụ thông thường.

Mỗi kịch bản nên xác định mức độ nghiêm trọng, thời gian, phạm vi, giả định và tiêu chí thành công. Kết quả cần chỉ ra điểm nào không đáp ứng, nguồn lực nào thiếu, phụ thuộc nào chưa có phương án và hành động nào cần ưu tiên.

Stress test không cần giả định mọi thứ cùng hỏng một cách tùy tiện. Kịch bản phải đủ nghiêm trọng nhưng có logic dựa trên phụ thuộc và điều kiện thực tế.

## 21. Chiến lược giảm rủi ro tập trung

Có nhiều cách giảm concentration risk. Lựa chọn cần cân bằng giữa khả năng phục hồi, độ phức tạp, chi phí và rủi ro mới.

| Phương án | Mục đích | Điều kiện cần xem xét |
|---|---|---|
| Đa dạng hóa nhà cung cấp | Giảm phụ thuộc vào một bên | Khả năng tương thích, kỹ năng, chi phí và trách nhiệm |
| Multi-region hoặc multi-site | Giảm phụ thuộc một địa điểm | Tính độc lập về điện, mạng, danh tính và vận hành |
| Dự phòng độc lập | Bảo đảm có phương án khi thành phần chính lỗi | Kiểm thử chuyển đổi và khả năng chịu tải |
| Phân tách quyền quản trị | Giới hạn phạm vi khi tài khoản bị chiếm | Quản lý khóa, tài khoản khẩn cấp và giám sát |
| Tách dữ liệu và bản sao | Giảm nguy cơ sự cố ảnh hưởng đồng thời | Tài khoản, vùng lưu trữ và quyền xóa độc lập |
| Chuẩn hóa khả năng di chuyển | Giảm thời gian thoát khỏi nhà cung cấp | Định dạng dữ liệu, API, tài liệu và kỹ năng |
| Đào tạo chéo và tài liệu hóa | Giảm phụ thuộc nhân sự chủ chốt | Thực hành, bàn giao và kiểm tra năng lực |
| Tăng giám sát và cảnh báo | Phát hiện sớm sự cố tại điểm tập trung | Nguồn log độc lập và người trực |
| Giới hạn phạm vi phụ thuộc | Giảm số dịch vụ bị ảnh hưởng | Phân đoạn, kiến trúc và quy tắc kết nối |

Đa dạng hóa cần thực chất. Nếu hai nhà cung cấp cùng dùng một hạ tầng phía sau hoặc cùng phụ thuộc một dịch vụ định danh, rủi ro chung vẫn còn. Cần xác minh chuỗi phụ thuộc và nhà thầu phụ, không chỉ nhìn tên thương mại của nhà cung cấp.

## 22. Đánh giá trade-off khi đa dạng hóa

Sử dụng nhiều nhà cung cấp hoặc công nghệ có thể giảm tập trung nhưng tạo ra chi phí và rủi ro vận hành mới.

Các trade-off thường gặp:

- Nhiều nền tảng làm tăng độ phức tạp tích hợp và giám sát.
- Nhân sự cần năng lực trên nhiều công nghệ.
- Cấu hình bảo mật có thể không nhất quán.
- Quy trình ứng phó và phục hồi phức tạp hơn.
- Chi phí cấp phép, hỗ trợ và vận hành tăng.
- Dữ liệu có thể phân tán, khó quản trị và đáp ứng yêu cầu lưu trữ.
- Khả năng quan sát và kiểm soát đầu cuối có thể suy giảm.

Vì vậy, mục tiêu không nhất thiết là chia đều mọi workload. Tổ chức có thể duy trì nhà cung cấp chính nhưng tăng khả năng thoát dịch vụ, bảo vệ bản sao độc lập, giới hạn quyền quản trị và có phương án phục hồi được kiểm thử.

Một quyết định tốt cần giải thích mức tập trung nào được giữ lại, vì sao nó phù hợp, điều kiện kiểm soát và thời điểm đánh giá lại.

## 23. Quản lý concentration risk trong chuỗi cung ứng

Rủi ro có thể nằm sâu trong chuỗi cung ứng. Nhà cung cấp trực tiếp có thể thuê một nhà cung cấp phụ cho lưu trữ, định danh, hỗ trợ hoặc giám sát. Nhiều nhà cung cấp trực tiếp khác nhau cũng có thể cùng dựa vào một hạ tầng phía sau.

Tổ chức nên yêu cầu và đánh giá:

- Danh sách nhà thầu phụ trọng yếu và chức năng họ thực hiện.
- Các thay đổi quan trọng trong chuỗi cung ứng.
- Vị trí xử lý và lưu trữ dữ liệu.
- Phụ thuộc vào cloud, mạng, định danh và dịch vụ nền tảng.
- Quyền kiểm tra, báo cáo sự cố và bằng chứng bảo đảm.
- Khả năng chuyển đổi hoặc thay thế nhà thầu phụ.
- Kế hoạch liên tục và phục hồi của nhà cung cấp.
- Cơ chế thông báo khi có thay đổi hoặc sự cố ảnh hưởng dịch vụ.

Không phải lúc nào tổ chức cũng có thể nhìn thấy toàn bộ chuỗi cung ứng. Khi thiếu thông tin, cần ghi rõ mức bất định, yêu cầu minh bạch phù hợp và đánh giá rủi ro còn lại. Không nên mặc định các nhà cung cấp trực tiếp độc lập nếu chưa hiểu các phụ thuộc quan trọng phía sau.

## 24. Liên kết concentration risk với risk register

Rủi ro tập trung có thể được quản lý như một hồ sơ cấp tổ chức, đồng thời liên kết với các hồ sơ rủi ro thành phần. Cách thiết kế phụ thuộc vào mục đích báo cáo và trách nhiệm xử lý.

Các trường thông tin có thể gồm:

| Trường | Mục đích |
|---|---|
| Concentration ID/Risk ID | Định danh hồ sơ tập trung |
| Concentration type | Nhà cung cấp, công nghệ, địa lý, danh tính, nhân sự hoặc kiểm soát |
| Common dependency | Thành phần hoặc nguồn phụ thuộc chung |
| Related risk IDs | Các rủi ro thành phần liên quan |
| Critical services/assets | Dịch vụ và tài sản chịu ảnh hưởng |
| Exposure measure | Đơn vị và tỷ trọng phơi lộ |
| Common-cause scenario | Kịch bản sự cố chung |
| Correlation/dependency notes | Quan hệ phụ thuộc và giả định |
| Existing mitigations | Kiểm soát và phương án dự phòng |
| Concentration threshold | Ngưỡng hoặc khẩu vị áp dụng |
| Risk owner | Người chịu trách nhiệm |
| Treatment actions | Hành động giảm tập trung |
| Residual concentration | Mức tập trung còn lại |
| Review trigger/date | Sự kiện và ngày rà soát |

Không nên tạo một hồ sơ mới cho mỗi biểu đồ hoặc mỗi lần báo cáo. Giữ ID ổn định và cập nhật thông tin theo thời gian giúp theo dõi xu hướng và lịch sử quyết định.

## 25. Ví dụ thực hành: Tập trung vào một nhà cung cấp cloud

Một doanh nghiệp sử dụng cùng một nhà cung cấp cloud cho website, CRM, hệ thống phân tích dữ liệu và cổng dịch vụ nội bộ. Một số bản sao lưu cũng được lưu trên nền tảng đó.

**Nhận diện phơi lộ:** nhóm quản lý tài sản lập danh sách dịch vụ, dữ liệu, vùng triển khai, tài khoản quản trị và phụ thuộc. Kết quả cho thấy nhiều quy trình trọng yếu cùng dựa vào nhà cung cấp này.

**Xây dựng kịch bản:** sự cố diện rộng tại nhà cung cấp làm nhiều dịch vụ không sẵn sàng; một sự cố quản trị có thể ảnh hưởng cả dữ liệu sản xuất và bản sao lưu.

**Đánh giá tác động:** chủ sở hữu nghiệp vụ xác định quy trình nào bị gián đoạn, MTPD/RTO, lượng giao dịch bị ảnh hưởng, nghĩa vụ hợp đồng và khả năng chuyển sang phương án khác.

**Đánh giá phụ thuộc:** nhóm kỹ thuật kiểm tra vùng dự phòng, mạng, dịch vụ định danh, quyền quản trị, nhà thầu phụ và khả năng xuất dữ liệu. Việc có hai vùng triển khai chưa đủ nếu cả hai vẫn phụ thuộc cùng dịch vụ định danh hoặc cùng tài khoản quản trị.

**Xử lý:** tổ chức có thể tăng bản sao lưu độc lập, tách quyền quản trị, kiểm thử phục hồi ngoài nền tảng chính, chuẩn hóa định dạng dữ liệu và lập kế hoạch chuyển dịch vụ cho một số chức năng trọng yếu.

**Theo dõi:** chỉ số có thể gồm tỷ lệ quy trình trọng yếu phụ thuộc nhà cung cấp, thời gian thoát dịch vụ, kết quả kiểm thử khôi phục và số điểm phụ thuộc chung chưa có phương án.

Quyết định giữ nhà cung cấp chính cần ghi rõ lý do, lợi ích, residual risk, ngưỡng và cấp phê duyệt.

## 26. Ví dụ thực hành: Tập trung dịch vụ định danh

Một tổ chức có hàng chục ứng dụng dùng chung một dịch vụ định danh đám mây. Dịch vụ này hỗ trợ đăng nhập nhân viên, quản trị hệ thống và truy cập của một số nhà cung cấp.

Kịch bản tập trung gồm hai hướng:

- Nếu dịch vụ định danh không sẵn sàng, nhiều ứng dụng không thể xác thực người dùng.
- Nếu tài khoản quản trị định danh bị chiếm quyền, kẻ tấn công có thể tác động đến nhiều hệ thống liên kết.

Các biện pháp có thể gồm phân tách tài khoản quản trị, giới hạn quyền liên kết, bảo vệ tài khoản khẩn cấp, giám sát đăng nhập độc lập, duy trì quy trình truy cập khẩn cấp có kiểm soát và diễn tập tình huống mất dịch vụ định danh.

Cần xác minh các ứng dụng nào thực sự phụ thuộc, quyền nào có thể lan rộng, quy trình nào có thể vận hành khi dịch vụ chính không sẵn sàng và cách thu hồi quyền sau sự cố. Tài khoản khẩn cấp không được trở thành đường truy cập không kiểm soát; mọi lần sử dụng phải được phê duyệt, ghi nhận và rà soát.

## 27. Chỉ số theo dõi concentration risk

Chỉ số cần phản ánh mức phơi lộ, mức phụ thuộc, khả năng thay thế và hiệu lực phương án dự phòng.

| Chỉ số | Cách hiểu | Lưu ý |
|---|---|---|
| Tỷ trọng dịch vụ trọng yếu theo nhà cung cấp | Phần dịch vụ trọng yếu phụ thuộc từng bên | Cần trọng số theo mức độ quan trọng |
| Tỷ trọng dữ liệu nhạy cảm theo nền tảng/vùng | Mức tập trung dữ liệu theo nơi xử lý | Phân biệt dữ liệu lưu trữ và dữ liệu được xử lý |
| Top-one exposure | Phần phơi lộ lớn nhất tại một thành phần | Dễ hiểu nhưng không mô tả toàn bộ phân bố |
| HHI | Chỉ số tập trung dựa trên bình phương tỷ trọng | Phải định nghĩa đơn vị đo và phạm vi |
| Số điểm lỗi đơn | Thành phần không có phương án thay thế phù hợp | Cần xác minh bằng kiến trúc và thử nghiệm |
| Tỷ lệ phụ thuộc có phương án dự phòng độc lập | Phần phụ thuộc trọng yếu được bảo vệ bằng phương án độc lập | “Có tài liệu” chưa đủ, cần kiểm thử |
| Thời gian thoát/chuyển đổi | Thời gian cần để chuyển khỏi nhà cung cấp hoặc công nghệ | Bao gồm dữ liệu, tích hợp và vận hành |
| Tỷ lệ kiểm soát dùng chung | Số kiểm soát trọng yếu cùng phụ thuộc một nền tảng | Cần đánh giá tác động khi nền tảng lỗi |
| Số rủi ro có chung nguyên nhân | Các hồ sơ có thể tăng cùng lúc | Cần rà soát quan hệ nguyên nhân thực tế |

Mỗi chỉ số cần có định nghĩa, công thức, nguồn dữ liệu, chủ sở hữu, tần suất, ngưỡng và hành động khi vượt ngưỡng. Không nên dùng một chỉ số riêng lẻ để kết luận mức tập trung có thể chấp nhận.

## 28. Quản trị, báo cáo và leo thang

Rủi ro tập trung thường vượt phạm vi một hệ thống hoặc đơn vị, do đó cần có cơ chế quản trị cấp tổ chức.

Vai trò có thể gồm:

- **Risk owner:** chịu trách nhiệm về hồ sơ tập trung và kế hoạch xử lý.
- **Asset/System owner:** cung cấp bản đồ phụ thuộc và thông tin tài sản.
- **Vendor owner/procurement:** quản lý hợp đồng, nhà cung cấp và chuỗi cung ứng.
- **CISO/an toàn thông tin:** đánh giá tác động an toàn thông tin, kiểm soát và kịch bản chung.
- **Business continuity/IT operations:** xác định năng lực duy trì, dự phòng và phục hồi.
- **Risk management:** tổng hợp, theo dõi ngưỡng và báo cáo.
- **Lãnh đạo/cấp quản trị:** phê duyệt khẩu vị, ngoại lệ và nguồn lực cho hành động trọng yếu.
- **Internal audit:** đánh giá độc lập về quản trị và bằng chứng.

Báo cáo nên nêu điểm tập trung lớn nhất, dịch vụ bị ảnh hưởng, kịch bản chung, mức vượt ngưỡng, phương án dự phòng, thời gian thoát dịch vụ và quyết định cần lãnh đạo đưa ra.

Khi vượt ngưỡng, có sự cố tại nhà cung cấp hoặc phương án dự phòng không đạt thử nghiệm, cần kích hoạt cơ chế leo thang theo chính sách. Không nên chờ đến kỳ báo cáo định kỳ nếu đã xuất hiện dấu hiệu làm thay đổi đáng kể mức phơi lộ.

## 29. Những sai lầm thường gặp

- Chỉ đếm số lượng nhà cung cấp mà không đo mức độ phụ thuộc.
- Coi hai nhà cung cấp thương mại khác nhau là độc lập dù cùng dùng hạ tầng phía sau.
- Đánh giá dự phòng theo số vùng mà không kiểm tra phụ thuộc chung.
- Không đưa nhà thầu phụ vào bản đồ chuỗi cung ứng.
- Dùng số lượng ứng dụng làm đại diện cho mức độ quan trọng.
- Không xem xét tập trung danh tính, quyền quản trị và khóa mã hóa.
- Coi nhiều lớp kiểm soát là độc lập dù cùng dựa vào một nền tảng.
- Cộng tổn thất nhiều hồ sơ mà không xử lý phần trùng lặp.
- Giả định các rủi ro độc lập khi có nguyên nhân chung.
- Dùng HHI hoặc tỷ trọng mà không định nghĩa mẫu số và phạm vi.
- Đa dạng hóa quá mức, tạo phức tạp và rủi ro vận hành mới.
- Không kiểm thử phương án thoát dịch vụ hoặc phục hồi độc lập.
- Không có Risk owner và ngưỡng leo thang cho phụ thuộc cấp tổ chức.
- Không cập nhật bản đồ sau thay đổi kiến trúc hoặc nhà cung cấp.

## 30. Danh sách tự rà soát concentration risk

| Câu hỏi | Bằng chứng hoặc hành động gợi ý |
|---|---|
| Đã xác định các điểm phụ thuộc chung chưa? | Bản đồ kiến trúc, tài sản, dịch vụ và nhà cung cấp |
| Phạm vi dịch vụ và quy trình bị ảnh hưởng đã rõ chưa? | BIA, danh mục dịch vụ trọng yếu và dependency map |
| Có tập trung nhà cung cấp hoặc nhà thầu phụ không? | Hồ sơ hợp đồng và chuỗi cung ứng |
| Có tập trung nền tảng, công nghệ hoặc phiên bản không? | CMDB, SBOM, danh mục công nghệ và lỗ hổng |
| Dịch vụ định danh và quyền quản trị có điểm tập trung không? | Sơ đồ trust, danh sách đặc quyền và kiểm soát khẩn cấp |
| Dữ liệu và bản sao lưu có độc lập không? | Vị trí, tài khoản, khóa và kết quả restore |
| Dự phòng có độc lập về địa lý và hạ tầng không? | Sơ đồ vùng, điện, mạng và kiểm thử chuyển đổi |
| Có tập trung nhân sự hoặc tri thức không? | Ma trận kỹ năng, lịch trực, tài liệu và kế hoạch thay thế |
| Tương quan và sự kiện chung đã được phân tích chưa? | Kịch bản common-cause và stress test |
| Đơn vị đo và ngưỡng tập trung có rõ không? | Công thức, mẫu số, khẩu vị và giới hạn |
| Có tránh đếm trùng khi tổng hợp không? | Quy tắc hợp nhất tổn thất và liên kết risk ID |
| Phương án giảm tập trung có thực chất không? | Kiểm thử độc lập, kế hoạch thoát và bằng chứng phục hồi |
| Có chủ sở hữu và cơ chế leo thang không? | Risk owner, phê duyệt và báo cáo vượt ngưỡng |

## 31. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích concentration risk và phân biệt với risk aggregation, correlated risk và single point of failure.
2. Nhận diện các chiều tập trung theo nhà cung cấp, công nghệ, địa lý, danh tính, dữ liệu, nhân sự và kiểm soát.
3. Lập bản đồ phụ thuộc giữa quy trình, dịch vụ, tài sản và nhà cung cấp.
4. Xây dựng kịch bản common-cause và phân tích tác động dây chuyền.
5. Phân biệt các đơn vị đo tập trung và sử dụng tỷ trọng hoặc HHI có giới hạn rõ ràng.
6. Phân tích tương quan và sự cố đồng thời mà không giả định độc lập thiếu căn cứ.
7. Tổng hợp hồ sơ rủi ro mà tránh đếm trùng tổn thất.
8. Thiết lập khẩu vị, ngưỡng và cơ chế leo thang cho mức phụ thuộc.
9. Lựa chọn biện pháp giảm tập trung và đánh giá trade-off.
10. Sử dụng stress testing, chỉ số và bằng chứng để theo dõi residual concentration risk.

Rủi ro tập trung cho thấy một danh mục có nhiều hồ sơ riêng lẻ ở mức chấp nhận được vẫn có thể dễ tổn thương khi các hồ sơ cùng phụ thuộc một nguồn hoặc cùng chịu một sự kiện. Khi tổ chức lập bản đồ phụ thuộc, đo mức phơi lộ theo đơn vị phù hợp, kiểm tra khả năng thay thế và thử nghiệm kịch bản chung, lãnh đạo có cơ sở để quyết định mức tập trung nào có thể duy trì và hành động nào cần ưu tiên.
