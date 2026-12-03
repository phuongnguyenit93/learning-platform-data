# Board reporting về continuity

Khả năng duy trì hoạt động khi xảy ra gián đoạn là một vấn đề quản trị cấp tổ chức. Sự cố an ninh mạng, mất điện, thiên tai, lỗi nền tảng cloud, nhà cung cấp ngừng dịch vụ, thiếu nhân sự chủ chốt hoặc lỗi dữ liệu đều có thể ảnh hưởng đến dịch vụ trọng yếu. Các nhóm vận hành có thể có kế hoạch kỹ thuật và quy trình ứng phó, nhưng hội đồng quản trị vẫn cần biết tổ chức có thể duy trì những hoạt động quan trọng đến đâu, rủi ro nào đang vượt khả năng chịu đựng và quyết định nào cần được đưa ra.

**Board reporting về continuity** là hoạt động cung cấp thông tin có cấu trúc, kịp thời và có thể kiểm chứng cho hội đồng quản trị hoặc ủy ban được ủy quyền về khả năng duy trì, ứng phó và phục hồi hoạt động của tổ chức. Báo cáo kết nối mục tiêu kinh doanh, phân tích tác động kinh doanh (BIA), kế hoạch liên tục kinh doanh (BCP), khôi phục thảm họa (DR), năng lực ứng phó, kết quả kiểm thử, rủi ro còn lại và nhu cầu đầu tư.

Trong SECURITY_GOVERNANCE_RISK, board reporting giúp lãnh đạo giám sát liệu tổ chức có đang bảo vệ các dịch vụ, tài sản, dữ liệu và nghĩa vụ quan trọng hay không. Báo cáo cần làm rõ trạng thái hiện tại, xu hướng, giới hạn năng lực, các điểm phụ thuộc, vấn đề chưa khắc phục và những quyết định cần hội đồng xem xét. Một dashboard có nhiều chỉ số nhưng không giải thích tác động và hành động cần thiết sẽ khó hỗ trợ quản trị.

## 1. Mục tiêu của board reporting về continuity

Board reporting cung cấp cho hội đồng cái nhìn tổng thể về khả năng chống chịu và phục hồi của tổ chức. Báo cáo cần hỗ trợ giám sát, thách thức giả định, phân bổ nguồn lực và xác nhận trách nhiệm.

- **Xác nhận mức sẵn sàng:** tổ chức có kế hoạch, người, công nghệ và nguồn lực cần thiết để ứng phó gián đoạn hay không.
- **Hiểu tác động kinh doanh:** dịch vụ nào bị ảnh hưởng, hậu quả ra sao và trong bao lâu.
- **Theo dõi mục tiêu phục hồi:** RTO, RPO và các giới hạn gián đoạn có thực tế và được kiểm thử không.
- **Nhận diện phụ thuộc trọng yếu:** nhà cung cấp, cloud, dữ liệu, địa điểm, nhân sự hoặc dịch vụ dùng chung có thể tạo điểm lỗi tập trung.
- **Theo dõi hiệu quả kế hoạch:** BCP/DR có được duy trì, diễn tập và cải tiến không.
- **Làm rõ rủi ro còn lại:** những điểm yếu nào chưa được xử lý và ai chấp nhận.
- **Ưu tiên đầu tư:** nguồn lực nào cần thiết để giảm rủi ro hoặc tăng năng lực phục hồi.
- **Hỗ trợ quyết định:** hội đồng cần phê duyệt, yêu cầu hoặc giám sát điều gì.
- **Tăng trách nhiệm giải trình:** xác định chủ sở hữu, thời hạn và bằng chứng cho hành động.

Mục tiêu không phải là chứng minh rằng gián đoạn sẽ không xảy ra. Báo cáo cần thể hiện liệu tổ chức đã hiểu các kịch bản quan trọng, chuẩn bị phương án phù hợp và có khả năng phục hồi trong giới hạn đã cam kết hay chưa.

## 2. Vai trò giám sát của hội đồng quản trị

Hội đồng quản trị chịu trách nhiệm giám sát định hướng, khẩu vị rủi ro và mức độ bảo đảm rằng tổ chức có năng lực duy trì hoạt động phù hợp với mục tiêu. Ban điều hành và các đơn vị vận hành chịu trách nhiệm thiết kế, triển khai và duy trì chương trình continuity.

### Hội đồng cần giám sát

- Mức độ phù hợp của chiến lược business continuity với mục tiêu và mô hình kinh doanh.
- Danh mục dịch vụ và quy trình trọng yếu.
- Các giả định chính trong BIA và mục tiêu phục hồi.
- Rủi ro gián đoạn vượt khẩu vị hoặc vượt thẩm quyền của ban điều hành.
- Khả năng phụ thuộc vào nhà cung cấp, nền tảng cloud và hạ tầng dùng chung.
- Nguồn lực, ngân sách và năng lực nhân sự cho continuity.
- Kết quả diễn tập, kiểm thử và sự cố thực tế.
- Tình trạng khắc phục các phát hiện nghiêm trọng.
- Khả năng đáp ứng nghĩa vụ pháp lý, hợp đồng và cam kết với khách hàng.
- Tính đầy đủ và độ tin cậy của báo cáo.

### Hội đồng không vận hành BCP thay ban điều hành

Hội đồng cần giám sát mục tiêu, mức rủi ro, hiệu quả và quyết định chiến lược. Ban điều hành, chủ sở hữu dịch vụ và các nhóm chuyên môn chịu trách nhiệm xây dựng kịch bản, duy trì kế hoạch, tổ chức diễn tập và xử lý gián đoạn. Việc phân định này giúp tránh tình trạng trách nhiệm vận hành không rõ hoặc hội đồng phải quyết định các chi tiết kỹ thuật thường ngày.

### Ủy ban chuyên trách

Tổ chức có thể giao một ủy ban rủi ro, kiểm toán hoặc công nghệ xem xét chi tiết hơn trước khi báo cáo toàn thể hội đồng. Điều lệ ủy ban cần xác định phạm vi, quyền yêu cầu thông tin, cơ chế chuyển cấp và nội dung phải báo cáo lại hội đồng.

## 3. Board reporting khác với báo cáo vận hành

Báo cáo vận hành và báo cáo hội đồng có thể dùng cùng nguồn dữ liệu nhưng cần trả lời những câu hỏi khác nhau.

| Báo cáo vận hành | Board reporting |
|---|---|
| Tập trung vào tác vụ, hệ thống và tiến độ khắc phục | Tập trung vào tác động kinh doanh, rủi ro và quyết định |
| Có thể trình bày nhiều log, ticket và chi tiết kỹ thuật | Tóm lược tín hiệu trọng yếu và cung cấp drill-down khi cần |
| Theo dõi từng hoạt động BCP/DR và kiểm thử | Đánh giá liệu năng lực tổng thể có đáp ứng mục tiêu |
| Giao việc cho đội thực hiện | Xác định trách nhiệm quản trị và yêu cầu ban điều hành |
| Có thể cập nhật hằng ngày hoặc theo sự kiện | Theo chu kỳ quản trị và báo cáo khẩn khi có trigger |
| Đo trạng thái tác vụ và hệ thống | Đánh giá xu hướng, mức độ chấp nhận và rủi ro còn lại |

Một báo cáo kỹ thuật có thể cho biết backup job chạy thành công. Báo cáo hội đồng cần trả lời liệu dữ liệu và dịch vụ có thể được khôi phục trong mục tiêu đã phê duyệt, kết quả đó đã được kiểm thử thực tế chưa và điểm yếu nào còn tồn tại.

## 4. Những câu hỏi mà báo cáo cần trả lời

Một báo cáo có ích cho hội đồng nên trả lời ngắn gọn các câu hỏi:

1. Những dịch vụ và quy trình nào quan trọng nhất đối với tổ chức?
2. Tổ chức đã xác định tác động và giới hạn gián đoạn của chúng chưa?
3. Mục tiêu RTO/RPO có được chủ sở hữu nghiệp vụ phê duyệt và có thể đạt được không?
4. Các kế hoạch BCP, DR và xử lý khủng hoảng có được duy trì không?
5. Kết quả kiểm thử cho thấy năng lực thực tế đáp ứng đến đâu?
6. Những phụ thuộc nào có thể làm gián đoạn nhiều dịch vụ cùng lúc?
7. Có rủi ro hoặc phát hiện nào vượt khẩu vị, quá hạn hoặc lặp lại không?
8. Khi xảy ra gián đoạn nghiêm trọng, ai có quyền quyết định và thông tin được chuyển đến ai?
9. Các hành động khắc phục có tiến triển và hiệu quả không?
10. Hội đồng cần đưa ra quyết định hoặc yêu cầu gì?

Nếu báo cáo không trả lời được các câu hỏi này, cần xem lại cấu trúc, nguồn dữ liệu và cách diễn giải.

## 5. Nội dung continuity cần được báo cáo

Phạm vi báo cáo phụ thuộc quy mô và mức độ trưởng thành của chương trình. Một bộ nội dung điển hình gồm:

- Chiến lược và phạm vi business continuity.
- BIA, danh mục dịch vụ trọng yếu và tác động gián đoạn.
- RTO, RPO, MTPD và các mục tiêu phục hồi đã phê duyệt.
- Trạng thái BCP, DR, crisis management và kế hoạch truyền thông.
- Khả năng phục hồi công nghệ, dữ liệu, địa điểm và nhân sự.
- Rủi ro phụ thuộc và tập trung nhà cung cấp.
- Kết quả kiểm thử, diễn tập và sự cố thực tế.
- Phát hiện, hành động khắc phục và ngoại lệ.
- Mức sẵn sàng của nhân sự, vai trò và liên lạc.
- Tuân thủ nghĩa vụ và cam kết dịch vụ.
- Ngân sách, nguồn lực và đầu tư cần thiết.
- Quyết định, vấn đề cần chuyển cấp và mức độ chấp nhận rủi ro.

Không nhất thiết mọi báo cáo phải có mọi chi tiết. Cần ưu tiên nội dung có tác động đến mục tiêu, khẩu vị và quyết định của hội đồng.

## 6. BIA và danh mục dịch vụ trọng yếu

Business Impact Analysis (BIA) xác định các hoạt động, sản phẩm, dịch vụ và nguồn lực mà tổ chức cần ưu tiên khi xảy ra gián đoạn. BIA là nền tảng để xác định mục tiêu phục hồi và phân bổ nguồn lực.

### Thông tin cần tổng hợp

- Dịch vụ hoặc quy trình nghiệp vụ.
- Chủ sở hữu nghiệp vụ.
- Khách hàng, đối tác và bên liên quan phụ thuộc.
- Hệ thống, dữ liệu, địa điểm và nhân sự hỗ trợ.
- Nhà cung cấp và dịch vụ bên ngoài.
- Tác động theo thời gian gián đoạn.
- Mức độ ưu tiên và thời điểm phục hồi cần thiết.
- RTO, RPO và MTPD được đề xuất/phê duyệt.
- Biện pháp thay thế hoặc vận hành thủ công.
- Giới hạn và giả định của phương án.

### Phân tích tác động theo thời gian

Tác động có thể tăng dần khi gián đoạn kéo dài. Một dịch vụ có thể duy trì tạm thời bằng quy trình thủ công trong vài giờ nhưng sau đó backlog, lỗi dữ liệu, vi phạm SLA hoặc ảnh hưởng khách hàng tăng mạnh. Báo cáo cần thể hiện mốc thời gian mà tác động trở nên nghiêm trọng.

### Board view

Hội đồng không nhất thiết cần xem toàn bộ biểu mẫu BIA. Nên trình bày số lượng dịch vụ trọng yếu, tỷ lệ đã có BIA cập nhật, các dịch vụ chưa xác định mục tiêu phục hồi, những phụ thuộc chưa được giải quyết và các tác động vượt giới hạn.

## 7. Giải thích RTO, RPO và MTPD

Các mục tiêu phục hồi thường bị hiểu nhầm hoặc báo cáo như những con số độc lập. Cần nêu rõ ý nghĩa và mối quan hệ của chúng.

- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để khôi phục một dịch vụ hoặc hoạt động sau gián đoạn đến mức đã xác định.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa theo thời gian mà tổ chức chấp nhận trong một kịch bản gián đoạn.
- **MTPD (Maximum Tolerable Period of Disruption):** khoảng thời gian gián đoạn tối đa mà tổ chức có thể chịu đựng trước khi tác động trở nên không thể chấp nhận.

### Mối quan hệ

RTO thường cần ngắn hơn MTPD để có khoảng đệm xử lý, xác minh và ổn định sau phục hồi. RPO xác định điểm dữ liệu có thể phải khôi phục, không phải thời gian dịch vụ hoạt động trở lại. Mục tiêu cần được xác định theo dịch vụ và kịch bản, không áp dụng một con số chung cho toàn tổ chức.

~~~text
Thời điểm gián đoạn
       |
       +------------------------------->
       |          Thời gian
       |
       |---- RTO ----|      MTPD
       |  Mục tiêu   |------------------|
       |  phục hồi   | Giới hạn gián đoạn

RPO: khoảng dữ liệu có thể mất tính theo thời gian
     so với điểm khôi phục khả dụng.
~~~

### Báo cáo mục tiêu và kết quả

| Dịch vụ | RTO mục tiêu | Kết quả kiểm thử gần nhất | RPO mục tiêu | Kết quả kiểm thử | Trạng thái |
|---|---:|---:|---:|---:|---|
| Thanh toán | 2 giờ | 3 giờ 10 phút | 15 phút | 20 phút | Không đạt mục tiêu |
| Cổng khách hàng | 4 giờ | 3 giờ 30 phút | 1 giờ | 45 phút | Đạt trong kịch bản kiểm thử |
| Báo cáo nội bộ | 1 ngày | 6 giờ | 4 giờ | 2 giờ | Đạt trong kịch bản kiểm thử |

Các số liệu trên chỉ là ví dụ minh họa. Báo cáo thực tế cần ghi rõ kịch bản, phạm vi, thời điểm, điều kiện kiểm thử và liệu kết quả có đại diện cho vận hành thực tế hay không.

## 8. Trạng thái BCP, DR và crisis management

Ba nhóm năng lực có liên quan nhưng khác mục tiêu.

- **Business Continuity Plan (BCP):** cách duy trì hoặc khôi phục hoạt động nghiệp vụ trong khi gián đoạn xảy ra.
- **Disaster Recovery (DR):** cách khôi phục hệ thống công nghệ, dữ liệu và hạ tầng hỗ trợ.
- **Crisis Management:** cách lãnh đạo điều phối tình huống khủng hoảng, quyết định ưu tiên và truyền thông với các bên liên quan.

### Nội dung cần báo cáo

- Kế hoạch nào đã được phê duyệt và ngày rà soát gần nhất.
- Dịch vụ nào chưa có kế hoạch hoặc kế hoạch không bao phủ phụ thuộc.
- Vai trò và người thay thế có được xác định không.
- Danh sách liên lạc và kênh truyền thông có được kiểm tra không.
- Quy trình kích hoạt và chuyển cấp có rõ không.
- Các kế hoạch có nhất quán với nhau không.
- Thay đổi tổ chức, hệ thống hoặc nhà cung cấp đã được phản ánh chưa.

### Kế hoạch tồn tại chưa đủ

Một tài liệu BCP được cập nhật không chứng minh tổ chức có thể thực hiện kế hoạch. Cần kiểm tra nhân sự có biết vai trò, quyền truy cập dự phòng có hoạt động, địa điểm thay thế có sẵn và nhà cung cấp có đáp ứng điều kiện phục hồi không.

## 9. Đánh giá khả năng phục hồi công nghệ

Năng lực DR cần được báo cáo theo dịch vụ và mục tiêu nghiệp vụ. Các thành phần thường được xem xét:

- Backup và khả năng restore.
- Replication và failover.
- Dự phòng vùng hoặc trung tâm dữ liệu.
- Khả năng phục hồi danh tính và quyền quản trị.
- Khôi phục network, DNS và kết nối.
- Phục hồi database và tính nhất quán dữ liệu.
- Khôi phục ứng dụng, cấu hình và secrets.
- Năng lực giám sát trong môi trường phục hồi.
- Phụ thuộc cloud provider và managed service.
- Runbook, người thực hiện và quyền truy cập khẩn cấp.

### Backup không đồng nghĩa với khả năng phục hồi

Backup job thành công chỉ cho thấy dữ liệu đã được sao lưu theo một quy trình nhất định. Cần kiểm thử restore, xác minh dữ liệu và ứng dụng, kiểm tra thời gian phục hồi và quyền truy cập. Báo cáo hội đồng nên phân biệt backup coverage với restore success.

### Khả năng phục hồi control plane

Các dịch vụ danh tính, quản trị cloud, DNS, logging và khóa mã hóa có thể là phụ thuộc nền tảng. Nếu những thành phần này không sẵn sàng, tổ chức có thể không khôi phục được workload dù dữ liệu đã có bản sao. Cần nêu rõ các phụ thuộc này trong đánh giá continuity.

## 10. Nhân sự, địa điểm và nguồn lực thay thế

Continuity không chỉ là vấn đề công nghệ. Một kế hoạch có thể thất bại nếu thiếu người có kỹ năng, quyền truy cập, địa điểm hoặc nguồn lực cần thiết.

### Nhân sự

- Vai trò trọng yếu và người thay thế.
- Phụ thuộc vào một cá nhân hoặc chuyên gia.
- Năng lực và đào tạo cho đội dự phòng.
- Khả năng làm việc từ xa khi địa điểm chính không sử dụng được.
- Trạng thái liên lạc và cơ chế huy động.

### Địa điểm

- Địa điểm làm việc thay thế.
- Khả năng truy cập an toàn và kết nối.
- Năng lực chỗ ngồi, thiết bị và điện.
- Rủi ro khu vực hoặc cùng vùng thiên tai.
- Phụ thuộc vào nhà cung cấp cơ sở vật chất.

### Nguồn lực

- Thiết bị, đường truyền và giấy phép.
- Hợp đồng hỗ trợ và dịch vụ khẩn cấp.
- Ngân sách phục hồi và quyền mua sắm.
- Khả năng tiếp cận tài liệu và thông tin liên lạc.
- Phương án vận hành thủ công.

### Board view

Hội đồng cần biết liệu phương án thay thế có đủ năng lực cho dịch vụ trọng yếu và có thể được kích hoạt đồng thời cho nhiều đơn vị hay không. Không nên giả định rằng một địa điểm hoặc một nhóm chuyên gia có thể hỗ trợ mọi kịch bản cùng lúc.

## 11. Rủi ro phụ thuộc và tập trung

Một dịch vụ có thể phụ thuộc vào nhiều nhà cung cấp và nền tảng. Các hợp đồng riêng lẻ có thể đáp ứng yêu cầu nhưng cùng phụ thuộc một hạ tầng hoặc nhà thầu phụ.

### Phụ thuộc cần xem xét

- Cloud provider hoặc vùng cloud.
- Nhà cung cấp identity, DNS, network và kết nối.
- Nhà cung cấp dữ liệu, thanh toán và dịch vụ bên ngoài.
- Managed service provider và nhà thầu phụ.
- Địa điểm, nguồn điện và viễn thông.
- Nhân sự chủ chốt và chuyên gia hiếm.
- Hệ thống dùng chung và dịch vụ tích hợp.

### Rủi ro tập trung

Nếu nhiều dịch vụ trọng yếu cùng phụ thuộc một nhà cung cấp, một sự cố có thể gây gián đoạn đồng thời. Báo cáo cần cho biết phạm vi dịch vụ bị ảnh hưởng, khả năng thay thế, thời gian chuyển đổi và các biện pháp giảm phụ thuộc.

### Câu hỏi cho hội đồng

- Có nhà cung cấp hoặc nền tảng nào là điểm lỗi đơn không?
- Có phương án thay thế thực tế hay chỉ tồn tại trên giấy?
- Dữ liệu có thể chuyển sang nền tảng khác trong thời gian chấp nhận được không?
- Hợp đồng có quyền hỗ trợ, truy xuất và chuyển giao cần thiết không?
- Có thể phục hồi nếu nhà cung cấp mất khả năng cung cấp dịch vụ không?

## 12. Kết quả kiểm thử và diễn tập

Kiểm thử và diễn tập cho thấy kế hoạch có thể được thực hiện trong điều kiện đã mô phỏng. Báo cáo cần nêu phạm vi, mục tiêu, kịch bản, kết quả và giới hạn của từng hoạt động.

### Các loại hoạt động

- **Tabletop exercise:** thảo luận kịch bản và quyết định giữa các vai trò.
- **Walkthrough:** đi qua từng bước kế hoạch và xác minh trách nhiệm, thông tin, tài nguyên.
- **Technical recovery test:** kiểm thử khôi phục hệ thống, dữ liệu hoặc hạ tầng.
- **Failover test:** chuyển dịch vụ sang thành phần dự phòng.
- **Call tree/contact test:** kiểm tra khả năng liên lạc và huy động.
- **Business process exercise:** thực hành quy trình nghiệp vụ thay thế.
- **Integrated exercise:** kết hợp nghiệp vụ, công nghệ, nhà cung cấp và crisis management.

### Nội dung báo cáo mỗi bài kiểm thử

- Mục tiêu và kịch bản.
- Dịch vụ, hệ thống và đơn vị tham gia.
- Phạm vi thực tế và phần không được kiểm thử.
- RTO/RPO mục tiêu và kết quả.
- Thời gian phát hiện, quyết định, kích hoạt và phục hồi.
- Vấn đề phát sinh và nguyên nhân.
- Các giả định hoặc phụ thuộc chưa được kiểm chứng.
- Hành động khắc phục, owner và hạn hoàn thành.
- Kết luận về mức độ tin cậy của kết quả.

### Phân biệt kiểm thử thành công và năng lực đã được chứng minh

Một bài diễn tập có thể đạt mục tiêu trong môi trường giới hạn nhưng chưa chứng minh khả năng phục hồi khi toàn bộ vùng cloud mất kết nối hoặc nhà cung cấp không sẵn sàng. Báo cáo cần ghi rõ điều kiện kiểm thử và tránh khái quát quá mức.

## 13. Theo dõi sự cố và sự kiện thực tế

Sự cố thực tế là bằng chứng quan trọng về năng lực continuity. Báo cáo cần tổng hợp cả tác động, phản ứng và bài học.

### Nội dung cần ghi nhận

- Sự kiện và thời điểm bắt đầu.
- Dịch vụ, khách hàng và khu vực bị ảnh hưởng.
- Thời gian phát hiện và kích hoạt kế hoạch.
- Quyết định quản trị và người chịu trách nhiệm.
- Mức gián đoạn và tác động tích lũy.
- Thời gian phục hồi so với mục tiêu.
- Mất dữ liệu hoặc độ trễ dữ liệu so với RPO.
- Truyền thông nội bộ, khách hàng và cơ quan có thẩm quyền khi áp dụng.
- Nhà cung cấp tham gia và hiệu quả phối hợp.
- Nguyên nhân, biện pháp khắc phục và hành động phòng ngừa.

### Sự cố nhỏ nhưng có xu hướng lặp lại

Một số sự cố riêng lẻ có thể không nghiêm trọng nhưng lặp lại trên cùng dịch vụ hoặc cùng phụ thuộc. Báo cáo xu hướng giúp nhận diện vấn đề cấu trúc mà báo cáo từng sự cố có thể bỏ sót.

### Sau sự cố

Hội đồng cần được thông tin khi sự cố vượt ngưỡng báo cáo đã xác định, ảnh hưởng dịch vụ trọng yếu, có nghĩa vụ thông báo hoặc làm thay đổi đáng kể mức rủi ro. Báo cáo ban đầu có thể nêu dữ kiện đã xác minh và phần còn đang điều tra; báo cáo cập nhật cần bổ sung nguyên nhân, tác động cuối cùng và bài học.

## 14. KPI và KRI cho continuity

Chỉ số cần đo cả mức sẵn sàng, kết quả phục hồi và rủi ro tồn đọng. Cần ghi rõ định nghĩa, nguồn dữ liệu, phạm vi, thời điểm cập nhật và ngưỡng.

### Chỉ số sẵn sàng

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ dịch vụ trọng yếu có BIA cập nhật | Mức bao phủ phân tích tác động |
| Tỷ lệ dịch vụ trọng yếu có BCP được phê duyệt | Mức bao phủ kế hoạch nghiệp vụ |
| Tỷ lệ hệ thống trọng yếu có DR plan | Mức bao phủ khôi phục công nghệ |
| Tỷ lệ kế hoạch được rà soát đúng hạn | Kỷ luật duy trì kế hoạch |
| Tỷ lệ vai trò trọng yếu có người thay thế | Mức sẵn sàng nhân sự |
| Tỷ lệ nhà cung cấp trọng yếu có phương án continuity được đánh giá | Mức giám sát bên thứ ba |
| Tỷ lệ restore test hoàn thành | Mức kiểm thử khôi phục |

### Chỉ số kết quả

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ bài kiểm thử đạt RTO | Khả năng phục hồi đúng thời gian |
| Tỷ lệ bài kiểm thử đạt RPO | Khả năng giới hạn mất dữ liệu |
| Thời gian phát hiện và kích hoạt | Khả năng nhận diện và điều phối |
| Thời gian phục hồi thực tế | Kết quả phục hồi |
| Số sự cố vượt MTPD hoặc ngưỡng nội bộ | Mức tác động nghiêm trọng |
| Số dịch vụ trọng yếu bị gián đoạn | Phạm vi ảnh hưởng |
| Số phát hiện continuity quá hạn | Rủi ro chưa xử lý |

### KRI

- Số dịch vụ trọng yếu chưa có phương án đã kiểm thử.
- Số mục tiêu RTO/RPO không đạt trong kỳ.
- Số phụ thuộc trọng yếu không có phương án thay thế.
- Số nhà cung cấp trọng yếu có sự cố hoặc kết quả kiểm thử không đạt.
- Số kế hoạch quá hạn rà soát.
- Số hành động khắc phục quá hạn.
- Số vai trò khẩn cấp chưa có người thay thế.
- Mức tập trung vào một nền tảng hoặc địa điểm.
- Số thay đổi trọng yếu chưa được phản ánh vào BIA/BCP/DR.

### Leading và lagging indicators

Leading indicators cảnh báo trước khi gián đoạn xảy ra, như kế hoạch quá hạn, thiếu người thay thế hoặc backup chưa được restore test. Lagging indicators phản ánh hậu quả đã xảy ra, như thời gian gián đoạn thực tế, số khách hàng bị ảnh hưởng hoặc không đạt RTO.

Không nên kết luận mức sẵn sàng chỉ từ tỷ lệ kế hoạch được cập nhật. Cần kết hợp kiểm thử, sự cố thực tế, chất lượng bằng chứng và mức phụ thuộc.

## 15. Dashboard continuity cho hội đồng

Dashboard nên tập trung vào trạng thái và xu hướng của dịch vụ trọng yếu, thay vì liệt kê mọi hệ thống và tác vụ.

### Các khu vực đề xuất

1. **Overall resilience posture:** trạng thái tổng thể, xu hướng và kết luận quản trị.
2. **Critical services:** số lượng dịch vụ trọng yếu, mức bao phủ BIA/BCP/DR.
3. **Recovery objectives:** tỷ lệ và số dịch vụ đạt/không đạt RTO/RPO trong kiểm thử.
4. **Exercise and incident outcomes:** kết quả diễn tập, sự cố và hành động sau sự kiện.
5. **Critical dependencies:** nhà cung cấp, cloud, địa điểm và phụ thuộc đơn điểm.
6. **Open risks and findings:** rủi ro cao, ngoại lệ và hành động quá hạn.
7. **Investment and decisions:** nhu cầu ngân sách, lựa chọn và quyết định cần hội đồng.

### Ví dụ dashboard tóm tắt

| Góc nhìn | Trạng thái minh họa | Thông điệp cần nêu |
|---|---|---|
| BIA/BCP coverage | 92% dịch vụ trọng yếu có BIA cập nhật | Còn 3 dịch vụ cần hoàn tất đánh giá |
| DR testing | 78% bài kiểm thử đạt RTO | Một dịch vụ thanh toán vượt mục tiêu |
| Restore validation | 85% hệ thống trọng yếu có restore test gần nhất | Cần kiểm thử bổ sung cho kho dữ liệu |
| Supplier continuity | 2 nhà cung cấp trọng yếu chưa cung cấp bằng chứng phù hợp | Phụ thuộc cần được chuyển cấp |
| Open actions | 4 hành động mức cao quá hạn | Hai hành động cần nguồn lực bổ sung |
| Concentration risk | Một nền tảng hỗ trợ nhiều dịch vụ trọng yếu | Cần xem xét phương án dự phòng độc lập |

Các con số trên chỉ minh họa cách trình bày. Không dùng chúng như kết quả thực tế của tổ chức.

### Màu trạng thái

Màu xanh/vàng/đỏ có thể giúp nhận biết nhanh, nhưng cần định nghĩa rõ tiêu chí. Ví dụ, “xanh” có thể nghĩa là các kiểm soát trọng yếu đạt tiêu chí trong phạm vi đã kiểm thử; không có nghĩa tổ chức không có rủi ro. Trạng thái “chưa đủ bằng chứng” cần hiển thị riêng thay vì mặc định đạt.

## 16. Báo cáo rủi ro còn lại và ngoại lệ

Không phải mọi khoảng trống continuity đều có thể khắc phục ngay. Hội đồng cần thấy phần rủi ro còn lại và cách tổ chức đang quản lý.

### Nội dung rủi ro còn lại

- Dịch vụ hoặc tài sản chịu ảnh hưởng.
- Kịch bản gián đoạn và hậu quả.
- RTO/RPO/MTPD hoặc giới hạn bị ảnh hưởng.
- Kiểm soát hiện có và điểm yếu.
- Biện pháp bù trừ.
- Khả năng và thời hạn khắc phục.
- Chủ sở hữu rủi ro.
- Cấp đã phê duyệt acceptance.
- Ngày hết hạn hoặc trigger xem xét lại.

### Ngoại lệ

Ngoại lệ có thể được áp dụng khi giải pháp mục tiêu chưa thể triển khai ngay. Cần có lý do, phạm vi, biện pháp bù trừ, người phê duyệt và thời hạn. Acceptance nội bộ không thể miễn trừ nghĩa vụ pháp lý hoặc hợp đồng.

### Khi nào cần chuyển cấp

- Rủi ro vượt khẩu vị hoặc thẩm quyền chấp nhận.
- Mục tiêu phục hồi của dịch vụ trọng yếu không đạt.
- Không có phương án thay thế cho phụ thuộc đơn điểm.
- Nhà cung cấp trọng yếu không đáp ứng nghĩa vụ.
- Phát hiện nghiêm trọng quá hạn hoặc lặp lại.
- Có sự cố thực tế làm thay đổi đánh giá rủi ro.
- Nguồn lực cần thiết vượt ngân sách hoặc thẩm quyền hiện tại.

## 17. Báo cáo đầu tư và ưu tiên nguồn lực

Continuity thường cần đầu tư vào dự phòng, backup, phục hồi, nhân sự, hợp đồng, kiểm thử và khả năng quan sát. Báo cáo cần trình bày mối liên hệ giữa khoản đầu tư, rủi ro giảm được và mục tiêu phục hồi.

### Cách trình bày đề xuất đầu tư

- Vấn đề hoặc khoảng trống hiện tại.
- Dịch vụ, khách hàng và nghĩa vụ bị ảnh hưởng.
- Kịch bản và mức tác động nếu không đầu tư.
- Các phương án đã xem xét.
- Chi phí đầu tư và chi phí vận hành.
- Lợi ích và mức giảm rủi ro dự kiến.
- Thời gian triển khai và phụ thuộc.
- Rủi ro còn lại sau đầu tư.
- Người chịu trách nhiệm và cách đo kết quả.

### Ưu tiên theo rủi ro

Có thể ưu tiên các khoản đầu tư theo:

- Mức trọng yếu của dịch vụ.
- Khoảng cách giữa RTO/RPO mục tiêu và kết quả thực tế.
- Mức phụ thuộc và khả năng thay thế.
- Tác động khách hàng và nghĩa vụ.
- Khả năng xảy ra và mức tác động.
- Thời gian cần thiết để triển khai giải pháp.
- Hiệu quả giảm rủi ro trên tổng chi phí.

### Tránh báo cáo chỉ bằng chi phí

Một phương án có chi phí thấp có thể không đạt mục tiêu phục hồi. Hội đồng cần thấy đánh đổi giữa chi phí, thời gian, phạm vi và rủi ro còn lại.

## 18. Nội dung quyết định cần trình hội đồng

Board report cần tách thông tin để biết với thông tin cần quyết định. Mỗi yêu cầu quyết định phải rõ ràng, có lựa chọn và hệ quả.

### Các quyết định có thể cần

- Phê duyệt chiến lược hoặc khẩu vị continuity.
- Chấp thuận mục tiêu phục hồi cho dịch vụ trọng yếu.
- Phê duyệt ngân sách đầu tư hoặc nguồn lực.
- Chấp nhận rủi ro còn lại trong phạm vi thẩm quyền.
- Yêu cầu ban điều hành xây dựng phương án thay thế.
- Yêu cầu tăng cường giám sát nhà cung cấp trọng yếu.
- Chỉ đạo khắc phục phát hiện nghiêm trọng.
- Yêu cầu kiểm thử bổ sung hoặc diễn tập liên đơn vị.
- Xem xét thay đổi mô hình vận hành hoặc mức phụ thuộc.

### Cấu trúc một đề xuất quyết định

1. **Quyết định cần đưa ra:** nêu cụ thể điều hội đồng cần phê duyệt hoặc chỉ đạo.
2. **Bối cảnh:** dịch vụ, rủi ro và lý do đưa lên cấp hội đồng.
3. **Các phương án:** lựa chọn khả thi và đánh đổi.
4. **Khuyến nghị:** phương án được đề xuất và căn cứ.
5. **Hệ quả nếu trì hoãn:** rủi ro, thời hạn và tác động.
6. **Nguồn lực:** ngân sách, nhân sự và phụ thuộc.
7. **Trách nhiệm:** người thực hiện, người giám sát và mốc báo cáo lại.

Không nên yêu cầu hội đồng “ghi nhận” một vấn đề nếu thực tế cần quyết định nguồn lực, chấp nhận rủi ro hoặc thay đổi ưu tiên.

## 19. Tần suất và trigger báo cáo

Tần suất cần cân bằng giữa nhu cầu giám sát và mức độ thay đổi của rủi ro.

### Báo cáo định kỳ

- Hàng quý: tổng quan trạng thái, KPI/KRI, kiểm thử, rủi ro và hành động trọng yếu.
- Hàng năm: đánh giá chiến lược, BIA, mục tiêu phục hồi, ngân sách và chương trình diễn tập.
- Theo chu kỳ ủy ban: rà soát chuyên sâu nhà cung cấp, phụ thuộc, DR và các phát hiện quan trọng.

Các chu kỳ trên chỉ là gợi ý. Tổ chức cần căn cứ quy chế quản trị, mức rủi ro và yêu cầu của hội đồng.

### Báo cáo theo sự kiện

Cần có cơ chế báo cáo khẩn khi:

- Dịch vụ trọng yếu gián đoạn vượt ngưỡng.
- RTO/RPO/MTPD bị vượt hoặc có nguy cơ không đạt.
- Sự cố ảnh hưởng nhiều khách hàng hoặc nghĩa vụ trọng yếu.
- Nhà cung cấp hoặc nền tảng dùng chung ngừng hoạt động nghiêm trọng.
- Địa điểm chính hoặc nguồn lực chủ chốt không sẵn sàng.
- Phát hiện rủi ro vượt khẩu vị hoặc không thể xử lý trong thẩm quyền.
- Kế hoạch continuity thất bại trong kiểm thử quan trọng.

### Nội dung báo cáo khẩn

Thông báo ban đầu nên nêu dữ kiện đã xác minh, dịch vụ bị ảnh hưởng, tác động hiện tại, quyết định đã thực hiện, hành động tiếp theo và thời điểm cập nhật. Không nên trì hoãn thông báo chỉ vì điều tra nguyên nhân chưa hoàn tất; cần phân biệt dữ kiện đã biết với giả thuyết.

## 20. Cấu trúc một board report

Một báo cáo có thể gồm các phần sau:

### 1. Executive summary

Nêu trạng thái tổng thể, thay đổi so với kỳ trước, ba vấn đề trọng yếu và quyết định cần hội đồng.

### 2. Business impact and critical services

Tóm tắt danh mục dịch vụ trọng yếu, thay đổi BIA, các dịch vụ chưa có kế hoạch đầy đủ và tác động nếu gián đoạn.

### 3. Recovery capability

Trình bày RTO/RPO mục tiêu so với kết quả kiểm thử; nêu dịch vụ chưa đạt và nguyên nhân.

### 4. Plan readiness

Trạng thái BCP, DR, crisis management, liên lạc, nhân sự, địa điểm và nhà cung cấp.

### 5. Exercises and incidents

Kết quả diễn tập, sự cố thực tế, bài học và hành động sau sự kiện.

### 6. Critical dependencies

Nhà cung cấp, cloud, hạ tầng, dữ liệu và nhân sự có thể gây tác động tập trung.

### 7. Risk and remediation

Rủi ro cao, ngoại lệ, phát hiện quá hạn, chủ sở hữu và thời hạn.

### 8. Investment and decisions

Đề xuất đầu tư, lựa chọn, quyết định cần phê duyệt và mốc báo cáo tiếp theo.

### 9. Appendix

Định nghĩa chỉ số, phạm vi dữ liệu, kết quả chi tiết và bằng chứng tham chiếu.

## 21. Ví dụ executive summary

Ví dụ dưới đây minh họa cách viết ngắn gọn cho hội đồng:

~~~text
TRẠNG THÁI: CẦN CHÚ Ý

Trong kỳ, tổ chức đã hoàn thành diễn tập phục hồi cho hai dịch vụ trọng yếu.
Một dịch vụ đạt RPO nhưng vượt RTO mục tiêu do thời gian xác minh dữ liệu
và khôi phục kết nối lâu hơn dự kiến.

RỦI RO CHÍNH:
- Dịch vụ thanh toán phụ thuộc vào một nền tảng cloud dùng chung.
- Một nhà cung cấp chưa chứng minh được kết quả restore test theo yêu cầu.
- Hai hành động khắc phục mức cao đã quá hạn.

HÀNH ĐỘNG:
- Ban điều hành đang triển khai phương án phục hồi bổ sung.
- Chủ sở hữu dịch vụ sẽ kiểm thử lại sau khi hoàn thành thay đổi.
- Quản lý nhà cung cấp yêu cầu bằng chứng và kế hoạch khắc phục.

QUYẾT ĐỊNH CẦN HỘI ĐỒNG:
- Xem xét ngân sách cho phương án dự phòng độc lập.
- Yêu cầu báo cáo tiến độ khắc phục trong kỳ tiếp theo.
~~~

Executive summary cần nêu đúng dữ kiện và mức độ chắc chắn. Không dùng trạng thái “đạt” nếu chỉ có kế hoạch mà chưa có kiểm thử hoặc bằng chứng.

## 22. Ví dụ board reporting sau diễn tập DR

### Bối cảnh

Tổ chức thực hiện diễn tập khôi phục cho hệ thống giao dịch và cổng khách hàng. Mục tiêu được phê duyệt lần lượt là RTO 2 giờ và 4 giờ.

### Kết quả

- Cổng khách hàng phục hồi trong 3 giờ 20 phút, đạt RTO.
- Hệ thống giao dịch phục hồi trong 2 giờ 45 phút, vượt RTO 45 phút.
- Dữ liệu hệ thống giao dịch đạt RPO trong kịch bản thử nghiệm.
- Thời gian khôi phục kết nối đến nhà cung cấp thanh toán dài hơn dự kiến.
- Runbook thiếu bước xác minh một số giao dịch đang xử lý.

### Diễn giải cho hội đồng

Không nên chỉ báo cáo rằng “diễn tập hoàn thành”. Cần nêu hệ thống giao dịch chưa đạt mục tiêu thời gian, phụ thuộc nhà cung cấp là nguyên nhân quan trọng và quy trình đối soát cần cải thiện. Tổ chức cần xác định liệu mức gián đoạn này có vượt giới hạn nghiệp vụ và nghĩa vụ với khách hàng hay không.

### Hành động

- Cập nhật runbook và tiêu chí xác minh giao dịch.
- Làm việc với nhà cung cấp để kiểm tra thời gian kết nối và khôi phục.
- Đánh giá phương án kết nối dự phòng.
- Kiểm thử lại sau khi hoàn thành.
- Báo cáo kết quả và rủi ro còn lại cho ủy ban rủi ro.

## 23. Ví dụ board reporting về sự cố nhà cung cấp cloud

### Bối cảnh

Một nhà cung cấp cloud gặp sự cố tại khu vực đang hỗ trợ nhiều ứng dụng trọng yếu. Một số workload bị gián đoạn và đội vận hành kích hoạt phương án phục hồi.

### Thông tin cần tổng hợp

- Dịch vụ và khách hàng bị ảnh hưởng.
- Thời điểm phát hiện và kích hoạt BCP/DR.
- Mức độ phụ thuộc vào khu vực hoặc dịch vụ dùng chung.
- Thời gian phục hồi từng dịch vụ.
- Mức mất dữ liệu hoặc độ trễ dữ liệu.
- Phản hồi và thông tin từ nhà cung cấp.
- Tác động đến SLA và nghĩa vụ thông báo.
- Khả năng chuyển vùng hoặc chuyển nhà cung cấp.
- Chi phí và nguồn lực ứng phó.

### Thông điệp cho hội đồng

Hội đồng cần biết sự cố đã cho thấy điểm yếu nào trong chiến lược đa vùng, backup, hợp đồng và khả năng chuyển đổi. Nếu tổ chức không thể chuyển vùng do phụ thuộc dữ liệu hoặc danh tính, đó là vấn đề chiến lược cần được đưa vào chương trình đầu tư và quản trị rủi ro.

## 24. Chất lượng dữ liệu và độ tin cậy của báo cáo

Board reporting chỉ hữu ích khi dữ liệu đầy đủ, nhất quán và có thể kiểm chứng.

### Nguồn dữ liệu

- BIA và danh mục dịch vụ.
- BCP, DR và crisis management plans.
- CMDB và inventory tài sản.
- Báo cáo backup, restore và failover.
- Kết quả diễn tập và kiểm thử.
- Incident management và problem management.
- SLA/KPI/KRI của nhà cung cấp.
- Risk register và issue/action tracker.
- Ngân sách, nguồn lực và kế hoạch đầu tư.
- Báo cáo tuân thủ và kiểm toán.

### Kiểm soát chất lượng

- Định nghĩa chỉ số thống nhất.
- Ghi rõ phạm vi, kỳ và nguồn.
- Kiểm tra dữ liệu thiếu, trùng hoặc lỗi thời.
- Đối chiếu giữa BIA, DR plan và kết quả kiểm thử.
- Xác nhận owner chịu trách nhiệm.
- Lưu phiên bản và lịch sử điều chỉnh.
- Tách dữ kiện, ước lượng và giả định.
- Công khai giới hạn và phần chưa được kiểm thử.

### Tránh số liệu gây hiểu nhầm

Tỷ lệ kế hoạch được cập nhật có thể cao nhưng kế hoạch chưa được diễn tập. Tỷ lệ backup thành công có thể tốt nhưng restore không đạt. Tỷ lệ nhà cung cấp có chứng nhận có thể cao nhưng chứng nhận không bao phủ dịch vụ đang sử dụng. Báo cáo cần kết hợp chỉ số đầu vào, kết quả và bằng chứng thực tế.

## 25. Định nghĩa trạng thái và ngưỡng cảnh báo

Hội đồng cần hiểu một trạng thái màu hoặc nhãn đang đại diện cho điều gì.

### Trạng thái minh họa

| Trạng thái | Ý nghĩa đề xuất | Cách phản hồi |
|---|---|---|
| Đạt | Các mục tiêu trọng yếu được đáp ứng trong phạm vi đã kiểm tra, không có vấn đề vượt ngưỡng đã xác định | Duy trì giám sát và cải tiến |
| Cần chú ý | Có khoảng trống, xu hướng xấu hoặc hành động có nguy cơ quá hạn | Ban điều hành lập kế hoạch và tăng theo dõi |
| Không đạt | Mục tiêu trọng yếu không được đáp ứng hoặc rủi ro vượt ngưỡng | Chuyển cấp, đánh giá tác động và quyết định xử lý |
| Chưa đủ bằng chứng | Phạm vi hoặc chất lượng dữ liệu không đủ để kết luận | Yêu cầu xác minh; không mặc định đạt |
| Chấp nhận có điều kiện | Rủi ro còn lại được chấp nhận đúng thẩm quyền với điều kiện và thời hạn | Theo dõi điều kiện, ngày hết hạn và trigger |

### Ngưỡng cần xác định

- Thời gian gián đoạn tối đa theo dịch vụ.
- Mức chênh lệch RTO/RPO cần chuyển cấp.
- Mức ảnh hưởng khách hàng hoặc giao dịch.
- Số lượng dịch vụ trọng yếu bị ảnh hưởng.
- Thời hạn xử lý phát hiện.
- Số lần diễn tập không đạt hoặc lặp lại.
- Mức phụ thuộc hoặc tập trung nhà cung cấp.
- Ngưỡng chi phí và nguồn lực khẩn cấp.

Ngưỡng phải được phê duyệt và gắn với mục tiêu, nghĩa vụ và khẩu vị rủi ro. Không nên thay đổi ngưỡng chỉ để làm dashboard hiển thị tốt hơn.

## 26. Rủi ro và giới hạn trong board reporting

Một số sai lầm có thể làm báo cáo tạo cảm giác an toàn giả hoặc không hỗ trợ quyết định.

- **Quá nhiều chi tiết kỹ thuật:** che khuất tác động và quyết định cần thiết.
- **Chỉ trình bày trạng thái màu:** không có định nghĩa, bằng chứng và xu hướng.
- **Chỉ báo cáo kế hoạch tồn tại:** không đánh giá khả năng thực thi.
- **Không so sánh RTO/RPO với kết quả:** không biết mục tiêu có thực tế không.
- **Bỏ qua phụ thuộc:** không nhận diện rủi ro tập trung và tác động đồng thời.
- **Không báo cáo sự cố nhỏ lặp lại:** bỏ sót dấu hiệu suy giảm năng lực.
- **Chỉ báo cáo số lượng diễn tập:** không đánh giá chất lượng và hành động sau diễn tập.
- **Không nêu giới hạn kiểm thử:** suy rộng kết quả ngoài phạm vi.
- **Không nêu rủi ro còn lại:** che giấu khoảng trống và quyết định acceptance.
- **Không có owner và deadline:** phát hiện không được chuyển thành hành động.
- **Không tách dữ kiện và giả định:** hội đồng có thể hiểu nhầm mức độ chắc chắn.
- **Không có yêu cầu quyết định:** báo cáo chỉ để thông tin, không tạo hành động.
- **Không cập nhật khi thay đổi:** BIA và kế hoạch không phản ánh kiến trúc hoặc nhà cung cấp hiện tại.
- **Tối ưu chỉ số:** cải thiện tỷ lệ báo cáo nhưng không cải thiện năng lực thực tế.

## 27. Quy trình chuẩn bị board report

Một quy trình có thể triển khai qua mười hai bước.

### Bước 1: Xác định kỳ và phạm vi

Chốt kỳ báo cáo, dịch vụ trọng yếu, đơn vị, nhà cung cấp và các sự kiện cần đưa vào.

### Bước 2: Thu thập dữ liệu

Lấy dữ liệu từ BIA, BCP, DR, kiểm thử, sự cố, nhà cung cấp, risk register và action tracker.

### Bước 3: Xác minh nguồn và chất lượng

Kiểm tra tính đầy đủ, kỳ thời gian, định nghĩa, nguồn và người chịu trách nhiệm.

### Bước 4: Đối chiếu mục tiêu

So sánh RTO/RPO, mức sẵn sàng và tiêu chí continuity với kết quả thực tế.

### Bước 5: Phân tích xu hướng

Xác định xu hướng xấu, vấn đề lặp lại, điểm tập trung và thay đổi so với kỳ trước.

### Bước 6: Đánh giá rủi ro còn lại

Ghi nhận khoảng trống, ngoại lệ, phát hiện và mức vượt khẩu vị.

### Bước 7: Xác định vấn đề trọng yếu

Chọn các vấn đề có tác động lớn hoặc cần quyết định cấp hội đồng.

### Bước 8: Xây dựng thông điệp điều hành

Tóm tắt trạng thái, nguyên nhân, tác động, xu hướng và mức độ chắc chắn.

### Bước 9: Đề xuất hành động và quyết định

Nêu phương án, nguồn lực, owner, deadline và hệ quả nếu trì hoãn.

### Bước 10: Rà soát nội bộ

Chủ sở hữu continuity, risk, finance, legal/compliance và ban điều hành rà soát theo phạm vi.

### Bước 11: Trình bày và ghi nhận quyết định

Ghi lại câu hỏi, quyết định, điều kiện, người chịu trách nhiệm và thời hạn báo cáo lại.

### Bước 12: Theo dõi sau cuộc họp

Cập nhật action tracker, theo dõi tiến độ và đưa vấn đề chưa giải quyết vào kỳ tiếp theo hoặc báo cáo khẩn.

### Luồng báo cáo

~~~text
Thu thập dữ liệu continuity
          |
          v
Xác minh nguồn, phạm vi và chất lượng
          |
          v
So sánh mục tiêu với năng lực thực tế
          |
          v
Phân tích xu hướng và rủi ro còn lại
          |
          v
Xác định vấn đề cần hội đồng giám sát
          |
          v
Đề xuất quyết định, nguồn lực và hành động
          |
          v
Trình bày và ghi nhận quyết định
          |
          v
Theo dõi hành động và báo cáo lại
~~~

## 28. Vai trò và trách nhiệm trong board reporting

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Hội đồng quản trị | Giám sát chiến lược, khẩu vị, rủi ro trọng yếu và quyết định thuộc thẩm quyền |
| Ủy ban rủi ro/kiểm toán/công nghệ | Xem xét chuyên sâu, thách thức thông tin và đề xuất nội dung cho hội đồng |
| CEO/Ban điều hành | Chịu trách nhiệm triển khai chương trình và phản hồi yêu cầu của hội đồng |
| Business continuity manager | Điều phối BIA, BCP, diễn tập, dữ liệu và báo cáo continuity |
| Chủ sở hữu dịch vụ | Xác nhận tác động, mục tiêu phục hồi và năng lực vận hành |
| CIO/CTO | Chịu trách nhiệm năng lực công nghệ và DR |
| CISO | Đánh giá rủi ro an ninh mạng, sự cố và khả năng phục hồi bảo mật |
| CRO/Risk management | Tổng hợp rủi ro, khẩu vị, ngoại lệ và chuyển cấp |
| Legal/Compliance | Xác định nghĩa vụ thông báo, hợp đồng và quy định |
| Procurement/Vendor management | Giám sát phụ thuộc và năng lực continuity của nhà cung cấp |
| Finance | Đánh giá ngân sách, chi phí và phương án đầu tư |
| Internal audit | Đánh giá độc lập thiết kế và hiệu quả của chương trình, báo cáo theo cơ chế độc lập |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | BC manager | Chủ sở hữu dịch vụ | CIO/CISO/CRO | Ban điều hành | Ủy ban/Hội đồng |
|---|---|---|---|---|---|
| Thu thập dữ liệu continuity | R | R | C | A | I |
| Xác nhận BIA và mục tiêu phục hồi | R | A | C | C | I |
| Tổng hợp kết quả diễn tập | R | R | C | A | I |
| Đánh giá rủi ro còn lại | C | R | R | A | I/C |
| Chuẩn bị board report | R | C | C | A | I |
| Phê duyệt ngân sách thuộc thẩm quyền hội đồng | C | C | C | R | A |
| Giám sát hành động sau cuộc họp | R | R | C | A | I |
| Đánh giá độc lập | I | I | C | I | Nhận báo cáo theo cơ chế độc lập |

Ma trận cần điều chỉnh theo điều lệ, quy chế và cơ cấu tổ chức. Kiểm toán nội bộ cần duy trì tính độc lập khi đưa ra đảm bảo.

## 29. Lưu trữ bằng chứng và truy vết quyết định

Board report cần có thể truy về dữ liệu gốc và quyết định quản trị. Hồ sơ cần đủ để kiểm tra vì sao một trạng thái được kết luận là đạt, cần chú ý hoặc không đạt.

### Hồ sơ cần lưu

- BIA và lịch sử phê duyệt.
- BCP, DR và crisis management plans.
- Kết quả kiểm thử, diễn tập và restore.
- Sự cố thực tế và post-incident review.
- Báo cáo SLA/KPI/KRI nhà cung cấp.
- Risk register và danh sách ngoại lệ.
- Action tracker và bằng chứng khắc phục.
- Dashboard và định nghĩa chỉ số.
- Board paper, slide và tài liệu trình bày.
- Biên bản, quyết định, điều kiện và người chịu trách nhiệm.
- Báo cáo tiến độ sau cuộc họp.

### Truy vết từ chỉ số đến nguồn

Mỗi chỉ số quan trọng nên liên kết với định nghĩa, nguồn dữ liệu, phạm vi, kỳ báo cáo và owner. Nếu một chỉ số thay đổi do điều chỉnh phương pháp, cần ghi lại để so sánh qua các kỳ không gây hiểu nhầm.

### Bảo mật hồ sơ

Tài liệu continuity có thể chứa sơ đồ kiến trúc, thông tin liên lạc khẩn cấp, vị trí backup, điểm yếu và phụ thuộc nhà cung cấp. Cần phân loại, giới hạn quyền truy cập và lưu giữ theo chính sách. Bản trình bày hội đồng nên chỉ chứa mức chi tiết cần thiết; phụ lục nhạy cảm cần được bảo vệ phù hợp.

## 30. Mẫu khung board report

Mẫu dưới đây có thể dùng làm cấu trúc cho một kỳ báo cáo.

~~~text
BOARD REPORT: BUSINESS CONTINUITY
Kỳ báo cáo:
Ngày trình:
Đơn vị chuẩn bị:
Người chịu trách nhiệm:

1. EXECUTIVE SUMMARY
- Trạng thái tổng thể:
- Thay đổi đáng chú ý so với kỳ trước:
- Ba rủi ro/vấn đề trọng yếu:
- Quyết định cần hội đồng:

2. CRITICAL SERVICES AND BIA
- Tổng số dịch vụ trọng yếu:
- Tỷ lệ BIA cập nhật:
- Dịch vụ chưa có mục tiêu phục hồi:
- Thay đổi về tác động hoặc ưu tiên:

3. RECOVERY CAPABILITY
- RTO/RPO mục tiêu:
- Kết quả kiểm thử:
- Dịch vụ chưa đạt:
- Khoảng trống và nguyên nhân:

4. PLAN READINESS
- BCP/DR/crisis plan coverage:
- Trạng thái liên lạc và nhân sự:
- Địa điểm và nguồn lực thay thế:
- Nhà cung cấp trọng yếu:

5. EXERCISES AND INCIDENTS
- Diễn tập đã thực hiện:
- Kết quả và phát hiện:
- Sự cố thực tế:
- Bài học và hành động:

6. DEPENDENCIES AND CONCENTRATION
- Nhà cung cấp/nền tảng trọng yếu:
- Điểm lỗi đơn:
- Khả năng thay thế:
- Kế hoạch giảm phụ thuộc:

7. RISKS AND REMEDIATION
- Rủi ro cao:
- Ngoại lệ/acceptance:
- Hành động quá hạn:
- Owner và deadline:

8. INVESTMENT AND DECISIONS
- Đề xuất đầu tư:
- Phương án:
- Chi phí và lợi ích:
- Quyết định cần hội đồng:

9. APPENDIX
- Định nghĩa KPI/KRI:
- Nguồn dữ liệu:
- Giới hạn và giả định:
- Tài liệu tham chiếu:
~~~

## 31. Câu hỏi thách thức dành cho hội đồng

Hội đồng có thể dùng các câu hỏi sau để đánh giá mức độ thực chất của chương trình:

- Những dịch vụ nào nếu gián đoạn sẽ gây tác động nghiêm trọng nhất?
- Có dịch vụ nào chưa xác định được MTPD hoặc chưa có RTO/RPO được phê duyệt không?
- Mục tiêu phục hồi đã được kiểm thử trong điều kiện đại diện chưa?
- Kết quả kiểm thử nào không đạt và vì sao chưa khắc phục?
- Tổ chức có thể phục hồi khi nhà cung cấp cloud hoặc identity chính không sẵn sàng không?
- Backup có được bảo vệ khỏi sự cố hoặc hành vi phá hoại ảnh hưởng hệ thống nguồn không?
- Có đủ người và quyền truy cập để thực hiện kế hoạch khi địa điểm chính không sử dụng được không?
- Các nhà cung cấp trọng yếu có được kiểm tra năng lực continuity thực tế không?
- Có phụ thuộc đơn điểm nào chưa có phương án thay thế?
- Những rủi ro nào đã được chấp nhận và ai có thẩm quyền chấp nhận?
- Hành động quá hạn nào làm tăng rủi ro đáng kể?
- Đầu tư nào sẽ giảm khoảng cách lớn nhất giữa mục tiêu và năng lực hiện tại?
- Khi nào hội đồng cần được thông báo khẩn?
- Báo cáo có dữ liệu nào chưa đủ tin cậy hoặc chưa được kiểm chứng?

Các câu hỏi nên dẫn đến yêu cầu thông tin, quyết định hoặc hành động cụ thể; không chỉ là phần thảo luận trong cuộc họp.

## 32. Sai lầm thường gặp

- **Báo cáo quá nhiều chỉ số:** không xác định vấn đề và quyết định cần thiết.
- **Chỉ trình bày kế hoạch:** không đánh giá khả năng thực hiện.
- **Đánh đồng backup với recovery:** bỏ qua restore test và tính nhất quán dữ liệu.
- **Không nêu RTO/RPO thực tế:** hội đồng không biết năng lực có đạt mục tiêu.
- **Không đưa BIA vào báo cáo:** không liên kết phục hồi với tác động kinh doanh.
- **Bỏ qua nhà cung cấp và phụ thuộc:** đánh giá thấp rủi ro tập trung.
- **Chỉ báo cáo sự cố lớn:** bỏ qua xu hướng sự cố nhỏ lặp lại.
- **Không nêu giới hạn diễn tập:** suy rộng kết quả ngoài phạm vi đã kiểm thử.
- **Không có chủ sở hữu hành động:** phát hiện không được giải quyết.
- **Không theo dõi rủi ro còn lại:** không rõ vấn đề nào đã được chấp nhận.
- **Không nêu nguồn dữ liệu:** khó xác minh độ tin cậy.
- **Không phân biệt dữ kiện và giả định:** tạo kết luận quá chắc chắn.
- **Không trình bày đánh đổi đầu tư:** khó đưa ra quyết định nguồn lực.
- **Không có trigger báo cáo khẩn:** hội đồng nhận thông tin muộn.
- **Không theo dõi quyết định sau họp:** chỉ đạo không chuyển thành kết quả.

## 33. Danh sách kiểm tra board reporting về continuity

Trước khi trình hội đồng, có thể xác nhận:

- Phạm vi và kỳ báo cáo được nêu rõ.
- Danh mục dịch vụ trọng yếu và BIA được cập nhật.
- RTO/RPO/MTPD được định nghĩa và phê duyệt.
- Kết quả kiểm thử được so sánh với mục tiêu.
- BCP, DR và crisis management readiness được đánh giá.
- Nhân sự, địa điểm và nguồn lực thay thế được xem xét.
- Nhà cung cấp và phụ thuộc trọng yếu được đưa vào báo cáo.
- Sự cố, diễn tập và bài học được tổng hợp.
- Rủi ro còn lại, ngoại lệ và hành động quá hạn được nêu.
- KPI/KRI có định nghĩa, nguồn và ngưỡng.
- Dữ kiện, ước lượng và giả định được phân biệt.
- Đề xuất đầu tư có phương án và đánh đổi.
- Quyết định cần hội đồng được nêu cụ thể.
- Mỗi hành động có owner và deadline.
- Trigger báo cáo khẩn được xác định.
- Hồ sơ và bằng chứng có thể truy xuất.
- Tài liệu nhạy cảm được bảo vệ phù hợp.

## 34. Kết luận

Board reporting về continuity là cơ chế để hội đồng quản trị giám sát khả năng duy trì và phục hồi hoạt động của tổ chức. Báo cáo cần kết nối BIA, danh mục dịch vụ trọng yếu, RTO/RPO/MTPD, BCP, DR, crisis management, phụ thuộc nhà cung cấp, kết quả diễn tập, sự cố và rủi ro còn lại.

Một báo cáo hiệu quả trình bày trạng thái và xu hướng bằng dữ liệu có thể kiểm chứng, giải thích tác động kinh doanh, chỉ ra giới hạn năng lực và nêu rõ quyết định cần hội đồng. Báo cáo cần phân biệt kế hoạch với năng lực đã kiểm thử, backup với khả năng restore, và trạng thái màu với kết luận dựa trên bằng chứng. Khi trách nhiệm, ngưỡng chuyển cấp, nguồn dữ liệu và hành động sau cuộc họp được xác định rõ, board reporting giúp tổ chức ưu tiên đầu tư, xử lý phụ thuộc và nâng cao khả năng chống chịu trước gián đoạn.
